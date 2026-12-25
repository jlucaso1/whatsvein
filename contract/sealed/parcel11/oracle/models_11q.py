"""Independent models for parcel 11 slice 11q: MLow CC
tables.

Written from the oracle file smpl_cc_tables.rs at the pin,
read not executed. Seed fields and the LR constants from
smpl_celp.rs are explicit inputs; blob load and the
test-only JSON parser stay out. i32 wrapping arithmetic
mirrors the oracle exactly.
"""
from __future__ import annotations

from models_11p import dcmf_to_cmf

PIN = "162a04aa152007cdb9f7fe817dfd8aa6381cc9d2"
CASES: list[dict] = []

NRGRES_GAIN2_DCMF = [
    139, 194, 196, 200, 209, 225, 239, 243, 246, 246, 253,
    255, 253, 249, 244, 239, 233, 231, 230, 228, 219, 216,
    214, 214, 213, 211, 214, 215, 220, 223, 230, 234, 237,
    240, 242, 244, 245, 245, 246, 242, 237, 230, 220, 210,
    190, 170, 148, 125, 104, 83, 64, 49, 36, 22, 14, 8, 8,
    8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8,
]
NRGRES_SHAPE2_DCMF = [
    47, 52, 137, 58, 61, 21, 73, 240, 55, 95, 255, 68, 83,
    108, 48, 50, 49, 45, 35, 155, 31, 41,
]
MAX_PULSES_PER_SF = 40
RUNLENGTH_STEP = 8
NUM_RUNLEN_CMFS = 20
SPLIT_NUM_TABLES = MAX_PULSES_PER_SF * 4 - 1
ONE_Q31 = 1 << 31


def add(kind: str, desc: str, **kw) -> None:
    CASES.append({"kind": kind, "desc": desc, **kw})


def i32(v: int) -> int:
    v &= 0xFFFF_FFFF
    return v - 4294967296 if v >= 2147483648 else v


def i16(v: int) -> int:
    v &= 0xFFFF
    return v - 65536 if v >= 32768 else v


def smulbb(a: int, b: int) -> int:
    return i32(i16(a) * i16(b))


def smlawb(a: int, b: int, c: int) -> int:
    return i32(a + ((b * i16(c)) >> 16))


def clz_frac(inp: int):
    u = inp & 0xFFFF_FFFF
    lz = 32 - u.bit_length() if u else 32
    rot = (24 - lz) & 31
    rotated = ((u >> rot) | (u << ((32 - rot) & 31))) \
        & 0xFFFF_FFFF
    return lz, i32(rotated) & 0x7F


def lin2log(in_lin: int) -> int:
    lz, frac_q7 = clz_frac(in_lin)
    return i32(smlawb(frac_q7, i32(frac_q7 * (128 - frac_q7)),
                      179) + ((31 - lz) << 7))


def log2lin(in_log_q7: int) -> int:
    if in_log_q7 < 0:
        return 0
    if in_log_q7 >= 3967:
        return 2147483647
    out = i32(1 << (in_log_q7 >> 7))
    frac_q7 = in_log_q7 & 0x7F
    inner = smlawb(frac_q7, smulbb(frac_q7, 128 - frac_q7),
                   -174)
    if in_log_q7 < 2048:
        out = i32(out + (i32(out * inner) >> 7))
    else:
        out = i32(out + i32((out >> 7) * inner))
    return out


def sigm_q15(in_q5: int) -> int:
    slope = [237, 153, 73, 30, 12, 7]
    pos = [16384, 23955, 28861, 31213, 32178, 32548]
    neg = [16384, 8812, 3906, 1554, 589, 219]
    if in_q5 < 0:
        in_q5 = -in_q5
        if in_q5 >= 6 * 32:
            return 0
        ind = in_q5 >> 5
        return neg[ind] - smulbb(slope[ind], in_q5 & 0x1F)
    if in_q5 >= 6 * 32:
        return 32767
    ind = in_q5 >> 5
    return pos[ind] + smulbb(slope[ind], in_q5 & 0x1F)


def pdf_to_cmf(pdf) -> list:
    n = len(pdf)
    maxval = 32767
    sump = sum(pdf)
    cmf = [0] * (len(pdf) + 1)
    for i in range(len(pdf)):
        p = (pdf[i] * (maxval - n)) // sump + 1 \
            if sump != 0 else 1
        cmf[i + 1] = (i32(cmf[i] + i32(p))) & 0xFFFF
    return cmf


LOG2_EXP1_Q15 = 47274
LOG2_2PI_Q14 = 43442


def stirling(n: int) -> int:
    if n == 0:
        return 0
    ret = i32(((n << 1) + 1) * i32(lin2log(n) << 7))
    ret = i32(ret - i32(LOG2_EXP1_Q15 * n))
    ret = i32(ret + LOG2_2PI_Q14)
    return i32(ret + LOG2_EXP1_Q15 // (12 * n))


def prob_split_fast(k: int, n: int) -> int:
    tmp = i32(stirling(n) - stirling(k) - stirling(n - k)
              - i32(n * (1 << 15)))
    if tmp == 0:
        return 1 << 30
    ret = log2lin((-tmp) >> 8)
    return (1 << 30) // ret if ret != 0 else 0


def create_split_cmfs() -> list:
    out = []
    for num_pulses in range(1, SPLIT_NUM_TABLES + 1):
        min_split = max(num_pulses - MAX_PULSES_PER_SF * 2, 0)
        max_split = num_pulses - min_split
        p = [prob_split_fast(k, num_pulses)
             for k in range(min_split, max_split + 1)]
        out.append(pdf_to_cmf(p))
    return out


def create_runlen_table(max_samples: int) -> dict:
    ms = max_samples
    cmfs = []
    for nump in range(1, MAX_PULSES_PER_SF + 1):
        plonger_q31 = ONE_Q31
        p = [0] * ms
        for nums in range(1, ms + 1):
            tmp = ONE_Q31 - (ONE_Q31 // (ms - nums + 1))
            p1_q31 = tmp
            for _ in range(nump - 1):
                p1_q31 = (p1_q31 * tmp) >> 31
            p1_q31 = ONE_Q31 - p1_q31
            p1_q31 = min(p1_q31, 2147376274)
            if nump > ms:
                log_out_q7 = lin2log((nump << 10) // ms) \
                    - 10 * 128
            else:
                log_out_q7 = -(lin2log((ms << 10) // nump)
                               - 10 * 128)
            scale_fac_q15 = 36000 - (
                ((36000 - 26000)
                 * sigm_q15((log_out_q7 >> 2) + 146)) >> 15)
            p1_q31 = ONE_Q31 - log2lin(
                ((scale_fac_q15
                  * (lin2log(i32(ONE_Q31 - p1_q31))
                     - 31 * 128)) >> 15) + 31 * 128)
            p1_q31 = min(p1_q31, 2147376274)
            p[nums - 1] = i32((plonger_q31 * p1_q31) >> 31)
            plonger_q31 = (plonger_q31
                           * (ONE_Q31 - p1_q31)) >> 31
        cmfs.append(pdf_to_cmf(p))
    return {"max_samples": ms, "cmfs": cmfs}


def chunks(flat, size) -> list:
    return [list(flat[i:i + size])
            for i in range(0, len(flat) - size + 1, size)]


def build_cc_tables(seed: dict, lr_dcmf, lr_cb) -> dict:
    gain_recon = []
    raw = seed["gain_recon"]
    for i in range(0, len(raw) - 1, 2):
        gain_recon.append(i16(raw[i] | (raw[i + 1] << 8)))
    return {
        "nrgres_gain4": dcmf_to_cmf(seed["nrgres_gain4_dcmf"]),
        "nrgres_gain2": dcmf_to_cmf(NRGRES_GAIN2_DCMF),
        "nrgres_shape2": dcmf_to_cmf(NRGRES_SHAPE2_DCMF),
        "nrgres_shape4": dcmf_to_cmf(
            seed["nrgres_shape4_dcmf"]),
        "fcbg_offset": [dcmf_to_cmf(c) for c in
                        chunks(seed["fcbg_offset_dcmf"], 176)],
        "acbgains_hr": [v for c in
                        chunks(seed["acbgains_hr_dcmf"], 16)
                        for v in dcmf_to_cmf(c)],
        "acbgains_lr": [v for c in chunks(lr_dcmf, 16)
                        for v in dcmf_to_cmf(c)],
        "fcbgains_v": dcmf_to_cmf(seed["fcbgains_v_dcmf"]),
        "fcbgains_v_delta": dcmf_to_cmf(
            seed["fcbgains_v_delta_dcmf"]),
        "acbgains_cb_hr_q14": [i16(x) for x in
                               seed["acbgains_cb_hr_q14"]],
        "acbgains_cb_lr_q14": list(lr_cb),
        "gain_recon": gain_recon,
        "gain_recon_base": seed["gain_recon_base"],
        "n_pulse_cmfs": [
            dcmf_to_cmf(seed["n_pulses_dcmf_bgn"]),
            dcmf_to_cmf(seed["n_pulses_dcmf_uv"]),
            dcmf_to_cmf(seed["n_pulses_dcmf_v"])],
        "split_cmfs": create_split_cmfs(),
        "runlen": [create_runlen_table(octave * RUNLENGTH_STEP)
                   for octave in range(1, NUM_RUNLEN_CMFS + 1)],
    }


def cc_fcbg_offset(t, table_ix, bucket, min_offset):
    row = t["fcbg_offset"][table_ix * 4 + bucket]
    return row[min_offset:min_offset + 92]


def cc_acbgain_row(t, prev, lr=False):
    base = (prev + 1) * 17
    table = t["acbgains_lr"] if lr else t["acbgains_hr"]
    return table[base:base + 17]


def cc_acbgain_weights(t, gi, lr=False):
    table = t["acbgains_cb_lr_q14"] if lr \
        else t["acbgains_cb_hr_q14"]
    return [table[gi * 2], table[gi * 2 + 1]]


def cc_fcbgain_v_delta(t, prev_filt):
    start = 34 - 1 - prev_filt
    return t["fcbgains_v_delta"][start:start + 35]


def cc_gain_recon_at(t, addr):
    off = (addr - t["gain_recon_base"]) & 0xFFFF_FFFF
    if off // 2 < len(t["gain_recon"]) and off % 2 == 0:
        return t["gain_recon"][off // 2]
    return 0


def cc_nrg_step(t, cfg):
    return cc_gain_recon_at(
        t, (t["gain_recon_base"] + (cfg & 0xFFFF_FFFF) * 2)
        & 0xFFFF_FFFF)


def cc_gain_recon(t, p4, idx):
    base = 0xF35F0 if p4 else 0xF3970
    return cc_gain_recon_at(
        t, (base + (idx & 0xFFFF_FFFF) * 2) & 0xFFFF_FFFF)


def cc_split_cmf(t, total):
    i = total - 1
    if 0 <= i < len(t["split_cmfs"]):
        return t["split_cmfs"][i]
    return []


def cc_runlen_cmf(t, octave, c):
    return t["runlen"][octave - 1]["cmfs"][c - 1]
