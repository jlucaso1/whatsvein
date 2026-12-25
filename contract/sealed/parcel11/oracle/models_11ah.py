"""Independent model for parcel 11 slice 11ah: MLow
decoder orchestration (decoder.rs + gains decode).

Transcribed from the oracle pin, read not executed.
Float paths ride in f64 where the oracle uses f32;
counts and routing are exact.
"""
from __future__ import annotations

import copy

from models_11ag import cc_tables_fixture, cdf
from models_11ag import lsf_tables_fixture
from models_11ad import synth_args
from models_11l import HarmState, harm_postfilter
from models_11m import reconstruct_nlsf
from models_11n import LsfState, RangeDecoder, decode_lsf
from models_11n import decode_pulses
from models_11o import decode_pitch
from models_11q import cc_fcbg_offset, cc_gain_recon
from models_11q import cc_nrg_step
from models_11t import celp_dec_default, synth_frame

PIN = "162a04aa152007cdb9f7fe817dfd8aa6381cc9d2"
ANALYSIS_TOL = 1e-9
OPUS_FRAME_SAMPS = 960
MAX_PACKET_SAMPS = 1920
GAIN_RECON_2 = [
    -9672, 9672, -4437, 4437, -907, 907, 3610, -3610,
    -2857, 2857, 9345, -9345, -2220, 2220, 420, -420,
    -3565, 3565, -1577, 1577, -184, 184, 2973, -2973,
    2389, -2389, 1774, -1774, -7315, 7315, 4405, -4405,
    -5630, 5630, -12927, 12927, -17376, 17376, 1107,
    -1107, 7058, -7058, 5481, -5481, 0, 0,
]
NRG_STEPS = [16384, 19843, 16686]


def cdf_uniform(n, step):
    return [i * step for i in range(n + 1)]


def pitch_tables_fixture():
    return {
        "num_contours": 16,
        "lag_cdf": cdf_uniform(16, 2048),
        "delta_cmfs": [cdf_uniform(9, 3276)
                       for _ in range(201)],
        "delta_bounds": [[di, di + 8] for di in range(10)],
        "contour_map": [(i % 16) + 1 for i in range(217)],
        "contours": [
            {"lags": [40 + c + 2 * s for s in range(8)],
             "seglens": [2, 2, 2, 2, 0, 0, 0, 0],
             "seg_count": 4}
            for c in range(16)],
        "frac": [cdf_uniform(8191, 4) for _ in range(3)],
    }


def cc_gain_fixture():
    return {
        "acbgain_hr": [cdf_uniform(16, 2048)
                       for _ in range(17)],
        "acbgain_lr": [cdf_uniform(16, 1024)
                       for _ in range(17)],
        "weights_hr": [[gi * 1000, gi * 500]
                       for gi in range(17)],
        "weights_lr": [[gi * 100, gi * 50]
                       for gi in range(17)],
        "fcbgain_v": cdf_uniform(34, 512),
        "fcbgain_v_delta": cdf_uniform(127, 256),
    }


def decode_smpl_gains(dec, cc, p3, subfr_counts):
    gain_q = [0] * 4
    nrg_res = [0] * 4
    if p3 == 2:
        gain_main = dec.decode_cdf(cc["nrgres_gain2"])
        gain_delta = dec.decode_cdf(cc["nrgres_shape2"])
    else:
        gain_main = dec.decode_cdf(cc["nrgres_gain4"])
        gain_delta = dec.decode_cdf(cc["nrgres_shape4"])
    cfg_sel = 2
    off6 = p3 * gain_delta
    step = NRG_STEPS[1] if p3 == 2 else cc_nrg_step(
        cc, cfg_sel)
    base7 = gain_main * step - 0x154000
    for sf in range(min(p3, 4)):
        if p3 == 2:
            ix = sf + off6
            cbv = GAIN_RECON_2[ix] \
                if 0 <= ix < len(GAIN_RECON_2) else 0
        else:
            cbv = cc_gain_recon(cc, p3 == 4, sf + off6)
        gain_q[sf] = base7 + (cbv << 4)
    table_ix = 1 if p3 == 2 else cfg_sel
    for sf in range(min(p3, 4)):
        cnt = subfr_counts[sf]
        if cnt <= 0:
            continue
        bucket = 3 if cnt >= 30 else (cnt & 0xFFFF) // 10
        g = (gain_q[sf] + 8192) >> 14
        if g < -85:
            g = -85
        min_offset = -((g >> 31) & g)
        nrg_res[sf] = dec.decode_cdf(
            cc_fcbg_offset(cc, table_ix, bucket,
                           min_offset))
    return {"gain_q": gain_q, "nrg_res": nrg_res}


def parse_toc(b):
    if b & 0xC0 == 0xC0:
        durations = [3, 5, 10, 20]
        return {"std_opus": True, "sid": False,
                "vad": False, "sample_rate": 16000,
                "frame_ms": durations[(b >> 2) & 3],
                "fec": False, "active": False,
                "low_rate": False, "stereo": False}
    bit1 = (b >> 1) & 1 != 0
    vad = (b >> 6) & 1 != 0
    durations = [10, 20, 60, 120]
    return {"std_opus": False, "sid": b >> 7 != 0,
            "vad": vad,
            "sample_rate": 32000 if b & 32 else 16000,
            "frame_ms": durations[(b >> 3) & 3],
            "fec": vad and bit1, "active": vad or bit1,
            "low_rate": (b >> 2) & 1 != 0,
            "stereo": b & 1 != 0}


def silence_samps(declared):
    return max(1, min(MAX_PACKET_SAMPS, declared))


def internal_frames(frame_ms):
    return (frame_ms + 10) // 20 if frame_ms > 10 \
        else None


def endpoint_is_valid(storage, consumed):
    return storage <= consumed <= storage + 4


def is_multiframe(payload):
    return len(payload) >= 2 \
        and payload[0] & 192 != 192 \
        and payload[0] & 130 == 130


def split_multiframe(payload):
    if len(payload) < 2:
        return None
    frames = payload[1] & 63
    if frames == 0 or frames > 18:
        return None
    offset = 2
    sizes = []
    for _ in range(frames - 1):
        if offset >= len(payload):
            return None
        size = payload[offset]
        offset += 1
        if size == 255:
            if offset >= len(payload):
                return None
            size = 255 + payload[offset]
            offset += 1
        sizes.append(size)
    out = []
    for size in sizes:
        if offset + size > len(payload):
            return None
        out.append(payload[offset:offset + size])
        offset += size
    out.append(payload[offset:])
    return out


def depack_split_red(p):
    n = len(p)
    if n == 0:
        return None
    codes = []
    sizes = []
    cur = 0
    rem = n
    while True:
        if rem == 0:
            return None
        b0 = p[cur]
        if b0 & 0x80 == 0:
            codes.append(b0 & 0x7F)
            cur += 1
            rem -= 1
            break
        if rem < 3:
            return None
        codes.append(b0 & 0x7F)
        sizes.append(p[cur + 1])
        cur += 2
        rem -= 2
    frames = []
    for code, size in zip(codes, sizes):
        if rem < size:
            return None
        frames.append(p[cur:cur + size])
        cur += size
        rem -= size
    if rem == 0:
        return None
    frames.append(p[cur:])
    return frames


class DecoderState:
    def __init__(self):
        self.lstate = LsfState()
        self.celp = celp_dec_default()
        self.prev_nlsf = []
        self.harm = HarmState()


class MlowDecoder:
    def __init__(self):
        self.state = DecoderState()
        self.redundancy = 0
        self.had_error = False
        self.dropped_unsupported = 0
        self.malformed = 0
        self.report = {"decoded": 0, "concealed": 0,
                       "off_point": 0,
                       "inactive_or_sid": 0}
        self.last_packet_samps = OPUS_FRAME_SAMPS

    def reset(self):
        self.state = DecoderState()
        self.had_error = False

    def take_frame_report(self):
        report = self.report
        self.report = {"decoded": 0, "concealed": 0,
                       "off_point": 0,
                       "inactive_or_sid": 0}
        return report

    def decode(self, payload):
        self.report = {"decoded": 0, "concealed": 0,
                       "off_point": 0,
                       "inactive_or_sid": 0}
        if not payload:
            self.report["concealed"] += 1
            return [0.0] * OPUS_FRAME_SAMPS
        if self.redundancy > 0:
            frames = depack_split_red(payload)
            if frames is None:
                self.report["concealed"] += 1
                return [0.0] * OPUS_FRAME_SAMPS
            return self.decode_inner(frames[-1]) \
                if frames else self.decode_frame([])
        return self.decode_inner(payload)

    def decode_inner(self, payload):
        if is_multiframe(payload):
            return self.decode_multiframe(payload)
        return self.decode_frame(payload)

    def decode_multiframe(self, payload):
        frames = split_multiframe(payload)
        if frames is None:
            self.malformed += 1
            self.report["concealed"] += 1
            self.last_packet_samps = OPUS_FRAME_SAMPS
            return [0.0] * OPUS_FRAME_SAMPS
        declared = 0
        for frame in frames:
            ms = parse_toc(frame[0])["frame_ms"] \
                if frame else 0
            declared += silence_samps(16 * max(ms, 0))
        if declared == 0 or declared > MAX_PACKET_SAMPS:
            self.malformed += 1
            self.report["concealed"] += 1
            self.last_packet_samps = OPUS_FRAME_SAMPS
            return [0.0] * OPUS_FRAME_SAMPS
        out = []
        for frame in frames:
            out.extend(self.decode_frame(frame))
        self.last_packet_samps = declared
        return out

    def decode_frame(self, frame):
        if not frame:
            self.report["concealed"] += 1
            return [0.0] * OPUS_FRAME_SAMPS
        toc = parse_toc(frame[0])
        if toc["frame_ms"] > 0:
            self.last_packet_samps = 16 * toc["frame_ms"]
        if toc["std_opus"]:
            self.report["off_point"] += 1
            return [0.0] * silence_samps(
                16 * toc["frame_ms"])
        if toc["sid"]:
            self.report["inactive_or_sid"] += 1
            return [0.0] * silence_samps(
                self.last_packet_samps)
        frames = internal_frames(toc["frame_ms"])
        if toc["sample_rate"] != 16000 or frames is None:
            self.dropped_unsupported += 1
            self.report["off_point"] += 1
            return [0.0] * silence_samps(
                self.last_packet_samps)
        return self.decode_active_frame(
            frame, frames * 320, frames, toc["active"])

    def decode_active_frame(self, frame, out_len, frames,
                            coded):
        config = (frame[0] >> 2) & 1
        tbl = lsf_tables_fixture()
        cc = cc_tables_fixture()
        dec = RangeDecoder(bytes(frame[1:]))
        low_rate = (frame[0] >> 2) & 1 != 0
        subframes = 2 if low_rate else 4
        backup = copy.deepcopy(self.state)
        out = []
        packet_lags = []
        avg_norm_br = 0.0
        cc_pulse = {
            "n_pulse": cc["n_pulse_cmfs"],
            "split": cc["split_cmfs"],
            "runlen_max": [r["max_samples"]
                           for r in cc["runlen"]],
            "runlen_cmfs": [r["cmfs"]
                            for r in cc["runlen"]],
        }
        for f in range(frames):
            lsf = decode_lsf(dec, tbl, self.state.lstate,
                             config, f, coded)
            pulses = decode_pulses(
                dec, cc_pulse, 320, subframes,
                1 if coded else 0, config, lsf["stage1"])
            voiced = lsf["stage1"] == 1
            params = {
                "voiced": voiced,
                "sf_pulses": pulses["subfr"],
                "fcbg_idx": [0] * 4,
                "nrgres_dbq_q14": [0] * 4,
                "acbg_idx": [0] * 4,
                "block_lags": [0.0] * 8,
                "total_pulses": sum(pulses["subfr"]),
            }
            if voiced:
                pr = decode_pitch(
                    dec, pitch_tables_fixture(),
                    cc_gain_fixture(), self.state.lstate,
                    subframes, config, pulses["subfr"])
                for b in range(8):
                    params["block_lags"][b] = min(
                        pr["block_lags"][b] * 0.5 + 32.0,
                        320.0)
                for sf in range(4):
                    params["acbg_idx"][sf] = \
                        pr["gain_idx"][sf]
                    params["fcbg_idx"][sf] = max(
                        pr["filt_idx"][sf], 0)
            else:
                g = decode_smpl_gains(
                    dec, cc, subframes, pulses["subfr"])
                params["nrgres_dbq_q14"] = g["gain_q"]
                params["fcbg_idx"] = g["nrg_res"]
            packet_lags.extend(params["block_lags"])
            from models_11g import normalized_bitrate
            avg_norm_br += normalized_bitrate(
                params["total_pulses"], 320)
            nlsf = reconstruct_nlsf(
                lsf["grid"], lsf["stage2"],
                self.state.prev_nlsf, *synth_args())
            self.state.celp, sig = synth_frame(
                self.state.celp, [0] * 32, [0] * 32, nlsf,
                lsf["extra"], pulses["pulses"], params,
                low_rate, 320, subframes)
            self.state.prev_nlsf = nlsf
            out.extend(sig)
        consumed = (max(dec.nbits_total
                        - dec.rng.bit_length(), 0) + 7) // 8
        body = dec.storage
        if not endpoint_is_valid(body, consumed) \
                or dec.err != 0:
            if dec.err != 0:
                self.had_error = True
            harm = self.state.harm
            self.state = backup
            self.state.harm = harm
            self.malformed += 1
            self.report["concealed"] += 1
            return [0.0] * out_len
        self.report["decoded"] += frames
        out = harm_postfilter(
            self.state.harm, out, packet_lags,
            avg_norm_br / frames)
        out = [max(-1.0, min(1.0, v)) for v in out]
        if out_len > 0 and out_len != len(out):
            out = (out + [0.0] * out_len)[:out_len]
        if dec.err != 0:
            self.had_error = True
        return out
