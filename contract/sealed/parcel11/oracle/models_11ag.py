"""Independent model for parcel 11 slice 11ag: MLow
encoder entropy and shell (encode.rs).

Transcribed from the oracle pin, read not executed.
Bytes and indices are exact. Range encoder, CC split/
runlen tables, pitch lags wire and analysis reuse the
sealed 11e/11q/11u/11af models.
"""
from __future__ import annotations

import math

from models_11ac import cc_fixture
from models_11ad import replay_pitch_state
from models_11af import EncoderState, analyze_frame_st
from models_11af import lsf_state_default
from models_11e import RangeEncoder
from models_11q import (
    cc_acbgain_row, cc_acbgain_weights, cc_fcbg_offset,
    cc_fcbgain_v_delta, cc_gain_recon, cc_nrg_step,
    cc_runlen_cmf, cc_split_cmf, create_runlen_table,
    create_split_cmfs,
)
from models_11u import encode_lags_wire, synthetic_tables
from models_11x import signal

PIN = "162a04aa152007cdb9f7fe817dfd8aa6381cc9d2"
ENCODE_BUF_BYTES = 512
OPUS_FRAME_SAMPS = 960


def cdf(n):
    return [i * 32767 // (n - 1) for i in range(n)]


def lsf_tables_fixture():
    return {
        "lsf_sel": [cdf(3) for _ in range(3)],
        "match1": cdf(18), "match1_alt": cdf(18),
        "match0": cdf(18), "match0_alt": cdf(18),
        "stage2": [[[[cdf(8) for _ in range(16)]
                     for _ in range(18)]
                    for _ in range(1)]
                   for _ in range(2)],
        "extra": cdf(3),
    }


def cc_tables_fixture():
    cc = cc_fixture()
    cc.update({
        "nrgres_gain4": cdf(128),
        "nrgres_gain2": cdf(128),
        "nrgres_shape2": cdf(128),
        "nrgres_shape4": cdf(128),
        "fcbg_offset": [cdf(200) for _ in range(16)],
        "acbgains_hr": [v for _ in range(18)
                        for v in cdf(17)],
        "acbgains_lr": [v for _ in range(18)
                        for v in cdf(17)],
        "fcbgains_v": cdf(36),
        "fcbgains_v_delta": cdf(100),
        "acbgains_cb_hr_q14": [1000 * (i % 16)
                               for i in range(32)],
        "acbgains_cb_lr_q14": [1000 * (i % 16)
                               for i in range(32)],
        "n_pulse_cmfs": [cdf(162) for _ in range(3)],
        "split_cmfs": create_split_cmfs(),
        "runlen": [create_runlen_table(octave * 8)
                   for octave in range(1, 11)],
    })
    return cc


def cdf_window(enc, sym, base, start, n):
    window = [base[start + i] if start + i < len(base)
              else 0 for i in range(n)]
    enc.cdf(sym, window)


def mem8_static(addr):
    table = [80, 160, 160, 16, 32, 32, 0, 0]
    if 0xE8990 <= addr < 0xE8998:
        return table[addr - 0xE8990]
    return 0


def encode_smpl_lsf(enc, t, st, config, intf, lsf,
                    coded):
    sel = 0 if intf == 0 else 2 if st["prev_stage1"] \
        else 1
    stage1 = lsf["stage1"]
    if coded:
        enc.cdf(stage1, t["lsf_sel"][sel])
    m = intf != 0 and stage1 == st["prev_stage1"]
    if not m:
        st["prev_gain_idx"] = -1
        st["prev_filt_idx"] = -1
        st["prev_lag"] = -1
        st["prev_frac_lag"] = -1
        st["prev_lagblk"] = -1
        st["prev_lagidx"] = -1
    st["prev_stage1"] = stage1
    if m:
        grid_cdf = t["match1"] if stage1 \
            else t["match1_alt"]
    else:
        grid_cdf = t["match0_alt"] if stage1 \
            else t["match0"]
    enc.cdf(lsf["grid"], grid_cdf)
    st["prev_match"] = m
    st["have_prev"] = True
    st2 = t["stage2"][stage1][config][lsf["grid"]]
    for k in range(16):
        enc.cdf(lsf["stage2"][k], st2[k])
    if coded:
        enc.cdf(lsf["extra"], t["extra"])


def encode_split_3537(enc, cc, count, granularity, s0):
    lo = min(count, granularity)
    min_split = max(count - granularity, 0)
    if lo < min_split or min_split == lo:
        return
    n = (lo - min_split) + 2
    cdf_window(enc, s0 - min_split, cc_split_cmf(cc, count),
                   min_split, n)


def encode_smpl_pulses(enc, cc, p2, p3, p4, p6, s1, pp):
    idx = p4 + s1
    b_byte = mem8_static((0xE8990 + (p6 * 3 + idx))
                         & 0xFFFFFFFF)
    frame_len4k = b_byte * p2 // 320
    subfr_len16 = frame_len4k // p3
    total = pp["total"]
    length = frame_len4k & 0xFFFFFFFF

    def tri_t(k):
        a = ((k + 2) * (length + 1)) & 0xFFFFFFFF
        b = (((k - 1) & 0xFFFFFFFF)
             * ((k + 131070) & 0xFFFFFFFF) >> 1) \
            & 0xFFFFFFFF
        return (a - b) & 0xFFFF

    ft = tri_t(length) or 1
    fl = tri_t(total - 1) if total > 0 else 0
    fh = tri_t(total)
    enc.encode(fl, fh, ft)
    if total == 0:
        return
    final_sum = pp["subfr"][0] + pp["subfr"][1]
    init_sum = max(total - subfr_len16 * 2, 0)
    lo = max(total - 80, 0)
    if init_sum < lo:
        return
    hi_bound = total - lo
    if init_sum < hi_bound:
        n = (hi_bound - init_sum) + 2
        cdf_window(enc, final_sum - init_sum,
                       cc_split_cmf(cc, total),
                       init_sum - lo, n)
    if final_sum > 0:
        encode_split_3537(enc, cc, final_sum,
                          subfr_len16, pp["subfr"][0])
    if final_sum < total:
        encode_split_3537(enc, cc, total - final_sum,
                          subfr_len16, pp["subfr"][2])
    pos_per = p2 // p3
    mag_idx = 0
    for subfr in range(p3):
        cnt = pp["subfr"][subfr]
        if cnt <= 0:
            continue
        pos = pos_per
        c = cnt
        for k in range(cnt):
            octv = (pos + 7) // 8
            bucket = cc["runlen"][octv - 1]
            start = bucket["max_samples"] - pos
            m = pp["mag_runs"][mag_idx]
            mag_idx += 1
            cdf_window(enc, m, cc_runlen_cmf(cc, octv, c),
                           start, pos + 1)
            if m > 0 or k == 0:
                pos -= m
            c -= 1
    for rs in pp["sign_syms"]:
        enc.raw_symbol(rs["sym"], rs["nbits"])


def encode_smpl_gains(enc, cc, p3, subfr_counts, gp):
    enc.cdf(gp["gain_main"], cc["nrgres_gain4"])
    enc.cdf(gp["gain_delta"], cc["nrgres_shape4"])
    cfg_sel = 2
    off6 = p3 * gp["gain_delta"]
    base7 = gp["gain_main"] * cc_nrg_step(cc, cfg_sel) \
        - 0x154000
    gain_q = []
    for sf in range(p3):
        cbv = cc_gain_recon(cc, p3 == 4, sf + off6)
        gain_q.append(base7 + (cbv << 4))
    for sf in range(p3):
        cnt = subfr_counts[sf]
        if cnt <= 0:
            continue
        bucket = 3 if cnt >= 30 else (cnt & 0xFFFF) // 10
        g = (gain_q[sf] + 8192) >> 14
        if g < -85:
            g = -85
        neg_part = (g >> 31) & g
        min_offset = -neg_part
        enc.cdf(gp["nrg_res"][sf],
                cc_fcbg_offset(cc, cfg_sel, bucket,
                               min_offset))


def encode_smpl_pitch(enc, cc, st, p3, subfr_counts, pp):
    gain_accum = 0
    for sf in range(min(p3, 4)):
        gi = pp["gain_idx"][sf]
        enc.cdf(gi, cc_acbgain_row(cc, st["prev_gain_idx"]))
        st["prev_gain_idx"] = gi
        w0, w2 = cc_acbgain_weights(cc, gi)
        gain_accum += w0 + 2 * w2
        if subfr_counts[sf] > 0:
            fi = pp["filt_idx"][sf]
            if st["prev_filt_idx"] == -1:
                enc.cdf(fi, cc["fcbgains_v"])
            else:
                enc.cdf(fi, cc_fcbgain_v_delta(
                    cc, st["prev_filt_idx"]))
            st["prev_filt_idx"] = fi
    avg_gain = gain_accum // p3
    mode = 0 if avg_gain < 10007 else 1 \
        if avg_gain < 14085 else 2
    tab = synthetic_tables()
    encode_lags_wire(tab, enc, pp["blockseg_idx"],
                     pp["laginds"], st["prev_lagblk"],
                     st["prev_lagidx"], mode)
    replay_pitch_state(st, 0, [0] * 4, pp, tab)


def encode_smpl_frame(fp):
    enc = RangeEncoder(1 + ENCODE_BUF_BYTES)
    t = lsf_tables_fixture()
    cc = cc_tables_fixture()
    p2, p3 = 320, 4
    p4 = 1 if fp["coded_as_active_voice"] else 0
    p6 = fp["config"]
    st = lsf_state_default()
    for f in range(3):
        ip = fp["internal"][f]
        encode_smpl_lsf(enc, t, st, fp["config"], f,
                        ip["lsf"],
                        fp["coded_as_active_voice"])
        encode_smpl_pulses(enc, cc, p2, p3, p4, p6,
                           ip["lsf"]["stage1"],
                           ip["pulses"])
        if ip["lsf"]["stage1"] == 1:
            encode_smpl_pitch(enc, cc, st, p3,
                              ip["pulses"]["subfr"],
                              ip["pitch"])
        else:
            encode_smpl_gains(enc, cc, p3,
                              ip["pulses"]["subfr"],
                              ip["gains"])
    enc.done()
    if enc.err != 0:
        return None
    return [fp["toc"]] + enc.buf[:enc.consumed()]


class MlowEncoder:
    def __init__(self):
        self.state = EncoderState()

    def reset(self):
        self.state = EncoderState()

    def encode(self, pcm):
        if len(pcm) != OPUS_FRAME_SAMPS:
            return {"error": "frame_length",
                    "expected": OPUS_FRAME_SAMPS,
                    "got": len(pcm)}
        clean = [0.0 if math.isnan(s)
                 else max(-1.0, min(1.0, s)) for s in pcm]
        fp = analyze_frame_st(self.state, clean)
        out = encode_smpl_frame(fp)
        if out is None:
            return {"error": "buffer_overflow"}
        return {"bytes": out}

    def encode_i16(self, pcm):
        if len(pcm) != OPUS_FRAME_SAMPS:
            return {"error": "frame_length",
                    "expected": OPUS_FRAME_SAMPS,
                    "got": len(pcm)}
        return self.encode([s / 32768.0 for s in pcm])
