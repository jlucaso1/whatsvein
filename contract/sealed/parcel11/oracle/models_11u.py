"""Independent models for parcel 11 slice 11u: MLow pitch
encoder.

Written from the oracle file smpl_pitch_enc.rs at the pin,
read not executed. The pitch tables built in 11p are an
explicit input; blob load and the test-only JSON parser
stay out. Float paths ride in f64 where the oracle uses
f32, with the oracle constants carried at f32 precision.
Lag indices and wire bytes are exact; float outputs seal
under the named tolerance PITCH_ENC_TOL.
"""
from __future__ import annotations

import math
import struct

from models_11e import RangeEncoder
from models_11g import build_f2w, harm_strength_at
from models_11g import spectral_harmonicity
from models_11p import build_pitch_tables

PIN = "162a04aa152007cdb9f7fe817dfd8aa6381cc9d2"
CASES: list[dict] = []

PITCH_ENC_TOL = 1e-9
NUM_SUBFRAMES = 8
MAX_LTP_BUF_LEN = 659
F_LEN = 257


def f32(x: float) -> float:
    return struct.unpack("<f", struct.pack("<f", x))[0]


DELTAWGHT = f32(0.3)
SHORTWGHT1 = f32(0.04)
SPEC_HARM_BIAS = 2.5
PREVWGHT = f32(0.7)
PREVWGHT_SPAN = f32(0.15)
RATEWGHT_HR = f32(0.022)
RATEWGHT_LR = f32(0.028)
EPS_E = f32(1e-9)
EPS_SQRT = f32(1e-30)


def add(kind: str, desc: str, **kw) -> None:
    CASES.append({"kind": kind, "desc": desc, **kw})


def hp_filter(x):
    n = len(x)
    out = [0.0] * n
    state_ma = 0.0
    for i in range(n):
        out[i] = x[i] - state_ma
        state_ma = x[i]
    ar1 = f32(0.96)
    ar1_2 = ar1 * ar1
    ar1_3 = ar1 * ar1_2
    ar1_4 = ar1 * ar1_3
    ar1_5 = ar1 * ar1_4
    ytmp = 0.0
    idx = 0
    while idx + 4 < n:
        x0, x1, x2, x3, x4 = out[idx:idx + 5]
        out[idx + 4] = x4 + ar1 * x3 + ar1_2 * x2 \
            + ar1_3 * x1 + ar1_4 * x0 + ar1_5 * ytmp
        out[idx] = x0 + ar1 * ytmp
        out[idx + 1] = x1 + ar1 * x0 + ar1_2 * ytmp
        out[idx + 2] = x2 + ar1 * x1 + ar1_2 * x0 \
            + ar1_3 * ytmp
        out[idx + 3] = x3 + ar1 * x2 + ar1_2 * x1 \
            + ar1_3 * x0 + ar1_4 * ytmp
        ytmp = out[idx + 4]
        idx += 5
    while idx < n:
        ytmp = out[idx] + ytmp * ar1
        out[idx] = ytmp
        idx += 1
    return out


DOWNSAMP_FILT = [f32(v) for v in (
    -0.045472838, 0.0, 0.06366198, 0.0, -0.10610329, 0.0,
    0.31830987, 0.5, 0.31830987, 0.0, -0.10610329, 0.0,
    0.06366198, 0.0, -0.045472838)]
INTERPOL_FILT_C = [f32(v) for v in (
    -0.0024414062, 0.023925781, -0.119628906, 0.59814453,
    0.59814453, -0.119628906, 0.023925783, -0.0024414062)]


def downsample(ptr_in, l):
    d = 7
    n = (l - 2 * d) // 2
    out = []
    for j in range(n):
        tmp = ptr_in[2 * j + d] * DOWNSAMP_FILT[d]
        i = 0
        while i < d:
            tmp += (ptr_in[2 * j + i]
                    + ptr_in[2 * j + 2 * d - i]) \
                * DOWNSAMP_FILT[i]
            i += 2
        out.append(tmp)
    return out


def upsamp_e_core(buf, x_end, y_end, length):
    xi, yi = x_end, y_end
    for _ in range(length):
        buf[yi] = (buf[xi] + buf[xi + 1]) * 0.5
        yi -= 1
        buf[yi] = buf[xi]
        yi -= 1
        xi -= 1


def upsamp_c_core(buf, x_end, y_end, length):
    xi, yi = x_end, y_end
    for _ in range(length):
        tmp = 0.0
        for j in range(4):
            a = buf[xi + j - 3]
            b = buf[xi + 4 - j]
            tmp += (a + b) * INTERPOL_FILT_C[j]
        buf[yi] = tmp
        yi -= 1
        buf[yi] = buf[xi]
        yi -= 1
        xi -= 1


def nrg(x):
    s = 0.0
    for v in x:
        s += v * v
    return s


def get_maxi(x):
    bi = 0
    best = x[0]
    for n in range(1, len(x)):
        if x[n] > best:
            best = x[n]
            bi = n
    return bi


def get_maxi_k(x, k):
    taken = [False] * len(x)
    out = []
    for _ in range(k):
        bi = -1
        best = f32(-3.4028235e38)
        for n in range(len(x)):
            if not taken[n] and (bi < 0 or x[n] > best):
                best = x[n]
                bi = n
        if bi < 0:
            break
        taken[bi] = True
        out.append(bi)
    return out


def dot_at(a, ao, b, bo, n):
    r = 0.0
    for i in range(n):
        r += a[ao + i] * b[bo + i]
    return r


def calc_e1_inner(ltpbuf, t, minpitch, maxpitch, lag_subfrlen):
    numlags = maxpitch - minpitch + 1
    reg0 = t - minpitch
    e1 = [max(nrg(ltpbuf[reg0:reg0 + lag_subfrlen]), EPS_E)]
    for i in range(1, numlags):
        rm = ltpbuf[reg0 - i]
        rs = ltpbuf[reg0 + lag_subfrlen - i]
        e1.append(max(e1[i - 1] + rm * rm - rs * rs, EPS_E))
    return e1


def calc_e1_extended(ltpbuf, ltpbuf_len, numsubfrs,
                     minpitch, maxpitch, lag_subfrlen):
    maxpitch_ext = maxpitch + (numsubfrs - 1) * lag_subfrlen
    return calc_e1_inner(ltpbuf, ltpbuf_len - lag_subfrlen,
                         minpitch, maxpitch_ext, lag_subfrlen)


def calc_c_e2(c, e2, ltpbuf, ltpbuf_len, numsubfrs):
    t = ltpbuf_len - 20 * numsubfrs
    for sf in range(numsubfrs):
        reg0 = t - 10
        for i in range(157):
            c[sf * 157 + i] = dot_at(ltpbuf, t, ltpbuf,
                                     reg0 - i, 20)
        e2[sf] = max(dot_at(ltpbuf, t, ltpbuf, t, 20), EPS_E)
        t += 20


def upsamp_e_fast(buf, numsubfrs, minpitch, numlags):
    nin = numlags
    nout = (nin - 1) * 2
    for sf in range(numsubfrs - 1, -1, -1):
        upsamp_e_core(buf, sf * nin + nin - 2,
                      sf * nout + nout - 1, nin - 1)
    return minpitch * 2, nout


def upsamp_c_fast(buf, numsubfrs, minpitch, numlags):
    nin = numlags
    nout = (nin - 4) * 2
    for sf in range(numsubfrs - 1, -1, -1):
        upsamp_c_core(buf, sf * nin + nin - 1 - 4,
                      sf * nout + nout - 1, nin - 7)
    return minpitch * 2, nout


def lagind_cache_slot(start_sf, seglen, block):
    if start_sf >= 8 or seglen == 0 or seglen > 4 \
            or block >= 9:
        return -1
    return (start_sf * 4 + (seglen - 1)) * 9 + block


def sumdeltas(laginds, numsubfrs):
    return sum(abs(laginds[i] - laginds[i - 1])
               for i in range(1, numsubfrs))


def ec_encode_bits(fl, fh, ft):
    p = (fh - fl) / ft
    return 0.0 if p <= 0.0 else -math.log2(p)


def _lags_walk(tab, blocksegs_ix, laginds, prev_lagblk,
               prev_lagidx):
    """Shared selector/first-lag/delta symbol sequence:
    (fl, fh, ft) triples in wire order, uniform first lag
    included as its own triple."""
    syms = []
    ix_julia = tab["blocksegs2idx"][blocksegs_ix]
    blocksize = 64
    seg = tab["blocksegs"][blocksegs_ix]
    if prev_lagblk < 0:
        cmf = tab["blockseg_idx_cmf"]
        syms.append((cmf[ix_julia - 1], cmf[ix_julia],
                     cmf[len(tab["blocksegs"])], False))
    else:
        cmf = tab["block_transition_cmf"][prev_lagblk]
        b0 = seg["blocks"][0]
        syms.append((cmf[b0], cmf[b0 + 1], cmf[9], False))
        start_ix = tab["firstblock_range"][b0][0]
        cmf_len = tab["firstblock_range"][b0][1] \
            - tab["firstblock_range"][b0][0] + 1
        full = tab["blockseg_idx_cmf"]
        base = full[start_ix]
        syms.append((full[start_ix + ix_julia - start_ix - 1]
                     - base,
                     full[start_ix + ix_julia - start_ix]
                     - base,
                     full[start_ix + cmf_len] - base, False))
    blk = seg["blocks"][0]
    delta_blk = blk - prev_lagblk
    start_seg = 0
    laginds_ix = 0
    if not (prev_lagblk > -1 and -1 <= delta_blk <= 2):
        idx_mod = laginds[laginds_ix] - blk * blocksize
        syms.append((idx_mod, idx_mod + 1, blocksize, True))
        prev_lagblk = blk
        prev_lagidx = laginds[laginds_ix]
        laginds_ix += seg["seglens"][0]
        start_seg = 1
    return syms, seg, start_seg, laginds_ix, \
        prev_lagblk, prev_lagidx


def encode_lags_bits(tab, blocksegs_ix, laginds,
                     prev_lagblk, prev_lagidx, mode):
    syms, seg, start_seg, laginds_ix, prev_lagblk, \
        prev_lagidx = _lags_walk(tab, blocksegs_ix, laginds,
                                 prev_lagblk, prev_lagidx)
    n_bits = 0.0
    for fl, fh, ft, uniform in syms:
        if uniform:
            n_bits += 6.0
        else:
            n_bits += ec_encode_bits(fl, fh, ft)
    delta_cmf = tab["delta_lag_cmfs"][mode]
    for k in range(start_seg, seg["nblocks"]):
        blk = seg["blocks"][k]
        idx = laginds[laginds_ix]
        laginds_ix += seg["seglens"][k]
        delta_blk = blk - prev_lagblk
        delta_idx = idx - prev_lagidx
        prev_mod = prev_lagidx - prev_lagblk * 64
        range_start = -prev_mod + delta_blk * 64
        cmf_base = range_start + 127
        ix = delta_idx - range_start
        p0 = delta_cmf[cmf_base]
        n_bits += ec_encode_bits(
            delta_cmf[cmf_base + ix] - p0,
            delta_cmf[cmf_base + ix + 1] - p0,
            delta_cmf[cmf_base + 64] - p0)
        prev_lagblk = blk
        prev_lagidx = idx
    return n_bits


def encode_lags_wire(tab, enc, blocksegs_ix, laginds,
                     prev_lagblk, prev_lagidx, mode):
    syms, seg, start_seg, laginds_ix, prev_lagblk, \
        prev_lagidx = _lags_walk(tab, blocksegs_ix, laginds,
                                 prev_lagblk, prev_lagidx)
    for fl, fh, ft, _uniform in syms:
        enc.encode(fl, fh, ft)
    delta_cmf = tab["delta_lag_cmfs"][mode]
    for k in range(start_seg, seg["nblocks"]):
        blk = seg["blocks"][k]
        idx = laginds[laginds_ix]
        laginds_ix += seg["seglens"][k]
        delta_blk = blk - prev_lagblk
        delta_idx = idx - prev_lagidx
        prev_mod = prev_lagidx - prev_lagblk * 64
        range_start = -prev_mod + delta_blk * 64
        cmf_base = range_start + 127
        ix = delta_idx - range_start
        p0 = delta_cmf[cmf_base]
        enc.encode(delta_cmf[cmf_base + ix] - p0,
                   delta_cmf[cmf_base + ix + 1] - p0,
                   delta_cmf[cmf_base + 64] - p0)
        prev_lagblk = blk
        prev_lagidx = idx


def lags_predictor_after(tab, blocksegs_ix, laginds):
    seg = tab["blocksegs"][blocksegs_ix]
    return [seg["blocks"][seg["nblocks"] - 1], laginds[7]]


def maximum(x):
    m = x[0]
    for v in x[1:]:
        if v > m:
            m = v
    return m


def prev_lag_bias(st, lag, previous_weight):
    lag_diff = abs(lag - st["prev_lag"])
    diff_thres = PREVWGHT_SPAN * st["prev_lag"]
    if lag_diff < diff_thres:
        return st["prev_pitch_corr"] \
            * (1.0 - lag_diff / diff_thres) * previous_weight
    return 0.0


def spectral_harm_cached(avg_lag, f2w, cache, reset):
    inv_step = 2.0 * 256.0 / 16000.0
    harm_hz = 16000.0 / avg_lag
    harm_ix = math.floor(harm_hz * 2.0 * inv_step + 0.5) \
        if harm_hz >= 0 else math.ceil(
            harm_hz * 2.0 * inv_step - 0.5)
    if harm_ix < 0:
        out = [-10000.0] * len(cache) if reset else list(cache)
        return harm_strength_at(avg_lag, f2w), out
    return spectral_harmonicity(avg_lag, f2w, cache, reset)


def default_state():
    return {"prev_lag": 0.0, "prev_pitch_corr": 0.0,
            "prev_lagblk": -1, "prev_lagidx": -1}


def pitch_with_search(tab, st, ltp_buf, f2, coded, search):
    numsubfrs = NUM_SUBFRAMES
    l = MAX_LTP_BUF_LEN
    look = 7
    if not coded:
        st["prev_lag"] = 0.0
        st["prev_pitch_corr"] = 0.0
        st["prev_lagblk"] = -1
        st["prev_lagidx"] = -1
        return {"pitchcorr": 0.0, "lags": [32.0] * 8,
                "laginds": [0] * 8, "avg_lag": 32.0,
                "harm_strength": 0.0, "blockseg_idx": 0}
    offset = 7
    stage1 = [0.0] * (l + offset + 64)
    hp = hp_filter(ltp_buf[:l])
    stage1[offset:offset + l] = hp
    hp_len = l - look
    ltp_buf_hp = stage1[offset:offset + hp_len]
    stage1_ds = downsample(stage1, l + offset)
    stage1_len = len(stage1_ds)
    numlags0 = 157
    e1 = calc_e1_extended(stage1_ds, stage1_len, numsubfrs,
                          10, 166, 20)
    e2 = [0.0] * 8
    cap = 4 * 157 * numsubfrs + 64
    c = [0.0] * cap
    e = [0.0] * cap
    calc_c_e2(c, e2, stage1_ds, stage1_len, numsubfrs)
    numlags = numlags0
    for sf in range(numsubfrs):
        sqrt_e2 = math.sqrt(e2[sf] + EPS_SQRT)
        e1_off = (numsubfrs - 1 - sf) * 20
        for i in range(numlags):
            sqrt_e1 = math.sqrt(e1[e1_off + i] + EPS_SQRT)
            tmp = 0.5 * (sqrt_e1 + sqrt_e2)
            e[sf * numlags + i] = tmp * tmp
    minpitch_c, numlags_c = 10, numlags
    minpitch_e, numlags_e = 10, numlags
    if search["low_complexity"]:
        minpitch_c, numlags_c = upsamp_e_fast(
            c, numsubfrs, minpitch_c, numlags_c)
    else:
        minpitch_c, numlags_c = upsamp_c_fast(
            c, numsubfrs, minpitch_c, numlags_c)
    minpitch_e, numlags_e = upsamp_e_fast(
        e, numsubfrs, minpitch_e, numlags_e)
    numlags_coarse = 288
    offset_c0 = 32 - minpitch_c
    offset_e0 = 32 - minpitch_e
    h = [0.0] * (numlags_coarse * numsubfrs * 2 + 64)
    for sf in range(numsubfrs):
        for i in range(numlags_coarse):
            h[sf * numlags_coarse + i] = \
                c[sf * numlags_c + offset_c0 + i] \
                / e[sf * numlags_e + offset_e0 + i]
    hblk = [[maximum(h[sf * numlags_coarse + block * 32:
                       sf * numlags_coarse + block * 32 + 32])
             for block in range(9)]
            for sf in range(numsubfrs)]
    pitch_deltawght = search["delta_weight"] / 64.0
    sum_e2 = 0.0
    for sf in range(numsubfrs):
        sum_e2 += e2[sf]
    sf_wght = [e2[sf] / sum_e2 for sf in range(numsubfrs)]
    utils = []
    for bt in tab["blocktracks"]:
        corr = 0.0
        for sf in range(numsubfrs):
            corr += hblk[sf][bt["track"][sf]] * sf_wght[sf]
        shortlagbias1 = (320.0
                         / ((bt["meanblock"] + 1.5) * 32.0)
                         - 1.0) * SHORTWGHT1
        utils.append(1.0 / (f32(1.1) - corr)
                     - PREVWGHT * 32.0 * pitch_deltawght
                     * bt["trackdeltas"] + shortlagbias1)
    track_idx = get_maxi_k(utils, search["survivors"])
    e1_fs = calc_e1_extended(ltp_buf_hp, l - look, numsubfrs,
                             minpitch_e,
                             minpitch_e + numlags_e - 1, 40)
    uniqueblocks = [0] * 8
    for ti in track_idx:
        track = tab["blocktracks"][ti]["track"]
        for sf in range(numsubfrs):
            uniqueblocks[sf] |= 1 << track[sf]
    h_thres = 0.0 if search["low_complexity"] else 0.25
    offset_c = 32 - minpitch_c
    offset_e = 32 - minpitch_e
    for sf in range(numsubfrs):
        mask = 1
        c_ptr = offset_c + sf * numlags_c
        e_ptr = offset_e + sf * numlags_e
        e1_ptr = offset_e + (numsubfrs - 1 - sf) * 40
        h_ptr = sf * 288
        ltp_off = (l - look) + (sf - numsubfrs) * 40
        e2_sf = max(dot_at(ltp_buf_hp, ltp_off,
                           ltp_buf_hp, ltp_off, 40), EPS_E)
        e2[sf] = e2_sf
        sqrt_e2 = math.sqrt(e2_sf + EPS_SQRT)
        for block in range(9):
            if uniqueblocks[sf] & mask:
                sqrt_e1 = [math.sqrt(
                    e1_fs[e1_ptr + block * 32 + i] + EPS_SQRT)
                    for i in range(33)]
                for i in range(33):
                    tmp = 0.5 * (sqrt_e1[i] + sqrt_e2)
                    e[e_ptr + block * 32 + i] = 0.5 * tmp * tmp
                for i in range(32):
                    if h[h_ptr + block * 32 + i] > h_thres:
                        lag = 32 + block * 32 + i
                        c[c_ptr + block * 32 + i] = 0.5 * dot_at(
                            ltp_buf_hp, ltp_off,
                            ltp_buf_hp, ltp_off - lag, 40)
            mask <<= 1
    stride_c = 576 + offset_c
    stride_e = 576 + offset_e
    for sf in range(numsubfrs - 1, -1, -1):
        c_ptr = offset_c + sf * numlags_c
        c_ptr_frac = offset_c + sf * stride_c
        e_ptr = offset_e + sf * numlags_e
        e_ptr_frac = offset_e + sf * stride_e
        h_ptr = sf * 576
        mask = 1 << 8
        for block in range(8, -1, -1):
            if uniqueblocks[sf] & mask:
                ein = e_ptr + block * 32
                eout = e_ptr_frac + block * 64
                upsamp_e_core(e, ein + 31, eout + 63, 32)
                cin = c_ptr + block * 32
                cout = c_ptr_frac + block * 64
                if search["low_complexity"]:
                    upsamp_e_core(c, cin + 31, cout + 63, 32)
                else:
                    upsamp_c_core(c, cin + 31, cout + 63, 32)
                for i in range(64):
                    h[h_ptr + block * 64 + i] = \
                        c[cout + i] / e[eout + i]
            mask >>= 1
    laginds_surv = []
    blocksegs_ix_list = []
    lagind_cache = [-1] * 288
    for idx in track_idx:
        rng = tab["blocksegs_ix"][idx]
        for j in range(rng[1]):
            bsx = rng[0] + j
            seg = tab["blocksegs"][bsx]
            laginds_row = [0] * 8
            start_sf = 0
            for n in range(seg["nblocks"]):
                seglen = seg["seglens"][n]
                block = seg["blocks"][n]
                slot = lagind_cache_slot(start_sf, seglen,
                                         block)
                if slot >= 0 and lagind_cache[slot] >= 0:
                    best_i = lagind_cache[slot]
                else:
                    h_comb = [0.0] * 64
                    for sf in range(start_sf,
                                    start_sf + seglen):
                        h_ptr = sf * 576 + block * 64
                        for i in range(64):
                            h_comb[i] += h[h_ptr + i] * e2[sf]
                    best_i = get_maxi(h_comb)
                    if slot >= 0:
                        lagind_cache[slot] = best_i
                for sf in range(start_sf, start_sf + seglen):
                    laginds_row[sf] = best_i + block * 64
                start_sf += seglen
            laginds_surv.append(laginds_row)
            blocksegs_ix_list.append(bsx)
    pitch_ratewght = RATEWGHT_LR if search["low_rate"] \
        else RATEWGHT_HR
    f2w = build_f2w(f2)
    max_ix = get_maxi(sf_wght)
    spectral_cache = [0.0] * 50
    best_util = 0.0
    best_pitchcorr = 0.0
    best_surv = 0
    for surv in range(len(laginds_surv)):
        sum_c = 0.0
        sum_e = 0.0
        for sf in range(numsubfrs):
            li = laginds_surv[surv][sf]
            sum_c += c[offset_c + sf * stride_c + li]
            sum_e += e[offset_e + sf * stride_e + li]
        rate_bias = encode_lags_bits(
            tab, blocksegs_ix_list[surv], laginds_surv[surv],
            st["prev_lagblk"], st["prev_lagidx"], 1) \
            * pitch_ratewght
        mean_lag = laginds_surv[surv][max_ix] * 0.5 + 32.0
        pitchcorr = sum_c / sum_e
        first_lag = 0.5 * laginds_surv[surv][0] + 32.0
        prev_bias = prev_lag_bias(
            st, first_lag, search["previous_weight"])
        hs, spectral_cache = spectral_harm_cached(
            mean_lag, f2w, spectral_cache, surv == 0)
        util = 1.0 / (f32(1.1) - pitchcorr) \
            - pitch_deltawght \
            * sumdeltas(laginds_surv[surv], numsubfrs) \
            + SPEC_HARM_BIAS * hs + prev_bias - rate_bias
        if surv == 0 or util > best_util:
            best_util = util
            best_surv = surv
        if surv == 0 or pitchcorr > best_pitchcorr:
            best_pitchcorr = pitchcorr
    lags = [laginds_surv[best_surv][sf] * 0.5 + 32.0
            for sf in range(numsubfrs)]
    avg_lag = laginds_surv[best_surv][max_ix] * 0.5 + 32.0
    harm, _ = spectral_harm_cached(avg_lag, f2w,
                                   spectral_cache, False)
    st["prev_lag"] = lags[7]
    st["prev_pitch_corr"] = best_pitchcorr
    st["prev_lagidx"] = laginds_surv[best_surv][7]
    st["prev_lagblk"] = st["prev_lagidx"] // 64
    return {"pitchcorr": best_pitchcorr, "lags": lags,
            "laginds": list(laginds_surv[best_surv]),
            "avg_lag": avg_lag, "harm_strength": harm,
            "blockseg_idx": blocksegs_ix_list[best_surv]}


def pitch(tab, st, ltp_buf, f2, coded):
    return pitch_with_search(tab, st, ltp_buf, f2, coded, {
        "survivors": 24, "low_complexity": False,
        "low_rate": False, "previous_weight": PREVWGHT,
        "delta_weight": DELTAWGHT})


def synthetic_tables():
    """Formula tables; the runner rebuilds them in Blood.
    Block steps stay in -1..2, the ROM invariant the delta
    CMF indexing relies on."""
    blocksegs = []
    for s in range(36):
        b = s % 7
        if s % 4 == 0:
            blocksegs.append({"nblocks": 1, "blocks": [b],
                              "seglens": [8]})
        elif s % 4 == 1:
            blocksegs.append({"nblocks": 2,
                              "blocks": [b, b + 1],
                              "seglens": [4, 4]})
        elif s % 4 == 2:
            blocksegs.append({"nblocks": 4,
                              "blocks": [b, b + 1, b + 2,
                                         b + 2],
                              "seglens": [2, 2, 2, 2]})
        else:
            blocksegs.append({"nblocks": 8,
                              "blocks": [b, b, b + 1, b + 1,
                                         b + 2, b + 2, b + 2,
                                         b + 2],
                              "seglens": [1] * 8})
    return {
        "blocksegs": blocksegs,
        "blocktracks": [{
            "track": [(t + sf) % 9 for sf in range(8)],
            "meanblock": (t % 9) + 3.5,
            "trackdeltas": (t % 5) * 0.5,
        } for t in range(24)],
        "blocksegs2idx": [s + 1 for s in range(36)],
        "blockseg_idx_cmf": [i * 100 for i in range(37)],
        "delta_lag_cmfs": [[i * (10 + mode)
                            for i in range(320)]
                           for mode in range(3)],
        "blocksegs_ix": [[(t % 18) * 2, 2]
                         for t in range(24)],
        "firstblock_range": [[0, 35] for _ in range(9)],
        "block_transition_cmf": [[i * 100 + b
                                  for i in range(10)]
                                 for b in range(9)],
    }


def synthetic_signal(period):
    out = []
    for n in range(MAX_LTP_BUF_LEN):
        phase = n % period
        a = ((phase * 29) % 89) - 44
        b = ((n * 13) % 31) - 15
        out.append(a / 44.0 + 0.3 * b / 15.0)
    return out


def synthetic_f2():
    return [1.0 + ((i * 7) % 13) / 10.0
            for i in range(F_LEN)]


def real_tables(seed):
    return build_pitch_tables(seed)
