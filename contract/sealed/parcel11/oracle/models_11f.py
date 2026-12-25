#!/usr/bin/env python3
"""Independent models for parcel 11 slice 11f.

Transcribed from the oracle pin (smpl_lpc.rs silk_A2NLSF block,
silk_lsf_cos_tab.rs, smpl_gains.rs, params.rs) without reading
the candidate. Integer arithmetic emulates i32 wrapping exactly
where the oracle wraps.
"""
from __future__ import annotations

PIN = "162a04aa152007cdb9f7fe817dfd8aa6381cc9d2"
CASES: list[dict] = []


def add(kind: str, desc: str, **kw) -> None:
    CASES.append({"kind": kind, "desc": desc, **kw})


def w32(v: int) -> int:
    v &= 0xFFFFFFFF
    return v - 0x100000000 if v >= 0x80000000 else v


COS_TAB = [
    8192, 8190, 8182, 8170, 8152, 8130, 8104, 8072,
    8034, 7994, 7946, 7896, 7840, 7778, 7714, 7644,
    7568, 7490, 7406, 7318, 7226, 7128, 7026, 6922,
    6812, 6698, 6580, 6458, 6332, 6204, 6070, 5934,
    5792, 5648, 5502, 5352, 5198, 5040, 4880, 4718,
    4552, 4382, 4212, 4038, 3862, 3684, 3502, 3320,
    3136, 2948, 2760, 2570, 2378, 2186, 1990, 1794,
    1598, 1400, 1202, 1002, 802, 602, 402, 202,
    0, -202, -402, -602, -802, -1002, -1202, -1400,
    -1598, -1794, -1990, -2186, -2378, -2570, -2760, -2948,
    -3136, -3320, -3502, -3684, -3862, -4038, -4212, -4382,
    -4552, -4718, -4880, -5040, -5198, -5352, -5502, -5648,
    -5792, -5934, -6070, -6204, -6332, -6458, -6580, -6698,
    -6812, -6922, -7026, -7128, -7226, -7318, -7406, -7490,
    -7568, -7644, -7714, -7778, -7840, -7896, -7946, -7994,
    -8034, -8072, -8104, -8130, -8152, -8170, -8182, -8190,
    -8192,
]

LSF_COS_TAB_SZ_FIX = 128
BIN_DIV_STEPS = 3
MAX_ITERATIONS = 16
INT16_MAX = 32767


def rshift_round(a: int, shift: int) -> int:
    if shift == 1:
        return (a >> 1) + (a & 1)
    return ((a >> (shift - 1)) + 1) >> 1


def smlaww(a: int, b: int, c: int) -> int:
    return w32(a + ((b * c) >> 16))


def bwexpander_32(ar: list[int], chirp_q16: int) -> list[int]:
    ar = list(ar)
    d = len(ar)
    chirp = chirp_q16
    chirp_minus_one = chirp_q16 - 65536
    for i in range(d - 1):
        ar[i] = w32((chirp * ar[i]) >> 16)
        mul = w32(chirp * chirp_minus_one)
        chirp = w32(chirp + rshift_round(mul, 16))
    ar[d - 1] = w32((chirp * ar[d - 1]) >> 16)
    return ar


def trans_poly(p: list[int], dd: int) -> None:
    for k in range(2, dd + 1):
        for n in range(dd, k, -1):
            p[n - 2] = w32(p[n - 2] - p[n])
        p[k - 2] = w32(p[k - 2] - w32(p[k] << 1))


def eval_poly(p: list[int], x: int, dd: int) -> int:
    x_q16 = x << 4
    y = p[dd]
    for n in range(dd - 1, -1, -1):
        y = smlaww(p[n], y, x_q16)
    return y


def a2nlsf_init(a_q16: list[int], dd: int) -> tuple[list[int], list[int]]:
    p = [0] * (dd + 1)
    q = [0] * (dd + 1)
    p[dd] = 1 << 16
    q[dd] = 1 << 16
    for k in range(dd):
        p[k] = w32(-a_q16[dd - k - 1] - a_q16[dd + k])
        q[k] = w32(-a_q16[dd - k - 1] + a_q16[dd + k])
    for k in range(dd, 0, -1):
        p[k - 1] = w32(p[k - 1] - p[k])
        q[k - 1] = w32(q[k - 1] + q[k])
    trans_poly(p, dd)
    trans_poly(q, dd)
    return p, q


def _div(a: int, b: int) -> int:
    # Rust i32 division truncates toward zero.
    q = abs(a) // abs(b)
    return q if (a < 0) == (b < 0) else -q


def a2nlsf(a_q16_in: list[int]) -> list[int]:
    a_q16 = list(a_q16_in)
    d = len(a_q16)
    dd = d >> 1
    nlsf = [0] * d
    p, q = a2nlsf_init(a_q16, dd)
    use_q = False
    xlo = COS_TAB[0]
    ylo = eval_poly(q if use_q else p, xlo, dd)
    if ylo < 0:
        nlsf[0] = 0
        use_q = True
        ylo = eval_poly(q, xlo, dd)
        root_ix = 1
    else:
        root_ix = 0
    k = 1
    i = 0
    thr = 0
    while True:
        xhi = COS_TAB[k]
        yhi = eval_poly(q if use_q else p, xhi, dd)
        if (ylo <= 0 and yhi >= thr) or (ylo >= 0 and yhi <= -thr):
            thr = 1 if yhi == 0 else 0
            xlo_l, ylo_l, xhi_l = xlo, ylo, xhi
            ffrac = -256
            for m in range(BIN_DIV_STEPS):
                xmid = rshift_round(xlo_l + xhi_l, 1)
                ymid = eval_poly(q if use_q else p, xmid, dd)
                if (ylo_l <= 0 and ymid >= 0) or (ylo_l >= 0 and ymid <= 0):
                    xhi_l = xmid
                    yhi = ymid
                else:
                    xlo_l = xmid
                    ylo_l = ymid
                    ffrac += 128 >> m
            if abs(ylo_l) < 65536:
                den = ylo_l - yhi
                nom = w32((ylo_l << (8 - BIN_DIV_STEPS)) + (den >> 1))
                if den != 0:
                    ffrac += _div(nom, den)
            else:
                ffrac += _div(ylo_l, (ylo_l - yhi) >> (8 - BIN_DIV_STEPS))
            nlsf[root_ix] = min(w32((k << 8) + ffrac), INT16_MAX)
            root_ix += 1
            if root_ix >= d:
                break
            use_q = (root_ix & 1) != 0
            xlo = COS_TAB[k - 1]
            ylo = (1 - (root_ix & 2)) << 12
        else:
            k += 1
            xlo = xhi
            ylo = yhi
            thr = 0
            if k > LSF_COS_TAB_SZ_FIX:
                i += 1
                if i > MAX_ITERATIONS:
                    nlsf[0] = _div(1 << 15, d + 1)
                    for kk in range(1, d):
                        nlsf[kk] = nlsf[kk - 1] + nlsf[0]
                    return nlsf
                a_q16 = bwexpander_32(a_q16, 65536 - (1 << i))
                p, q = a2nlsf_init(a_q16, dd)
                use_q = False
                xlo = COS_TAB[0]
                ylo = eval_poly(p, xlo, dd)
                if ylo < 0:
                    nlsf[0] = 0
                    use_q = True
                    ylo = eval_poly(q, xlo, dd)
                    root_ix = 1
                else:
                    root_ix = 0
                k = 1
    return nlsf


# LPC stability (Schur), oracle runs it in f64 after f32 input.
MAX_RC_STABLE = 0.9995


def lpc_is_stable(a: list[float]) -> bool:
    order = 16
    if a[order] * a[order] > MAX_RC_STABLE:
        return False
    a0 = [a[i + 1] for i in range(order)]
    a1 = [0.0] * order
    m = order - 1
    while True:
        den = 1.0 - a0[m] * a0[m]
        if den == 0.0:
            return False
        inv = 1.0 / den
        for k in range(m):
            a1[k] = (a0[k] - a0[m] * a0[m - k - 1]) * inv
        if a1[m - 1] * a1[m - 1] > MAX_RC_STABLE:
            return False
        if m == 1:
            return True
        m -= 1
        den = 1.0 - a1[m] * a1[m]
        if den == 0.0:
            return False
        inv = 1.0 / den
        for k in range(m):
            a0[k] = (a1[k] - a1[m] * a1[m - k - 1]) * inv
        if a0[m - 1] * a0[m - 1] > MAX_RC_STABLE:
            return False
        if m == 1:
            return True
        m -= 1


INTERPOL_4 = [[0.55, 0.88, 1.0, 1.0], [0.3, 0.65, 0.95, 1.0]]


def interpol_lsf(lsf: list[float], prev: list[float], idx: int) -> list[list[float]]:
    weights = INTERPOL_4[min(idx, 1)]
    if len(prev) == 16 and prev[15] != 0.0:
        base = list(prev)
    else:
        base = list(lsf[:16])
    out = []
    for w in weights:
        if w == 1.0:
            out.append(list(lsf[:16]))
        else:
            out.append([(1.0 - w) * base[k] + w * lsf[k] for k in range(16)])
    return out


# Gains arithmetic (smpl_gains.rs).
GAIN_RECON_2 = [
    -9672, 9672, -4437, 4437, -907, 907, 3610, -3610, -2857, 2857,
    9345, -9345, -2220, 2220, 420, -420, -3565, 3565, -1577, 1577,
    -184, 184, 2973, -2973, 2389, -2389, 1774, -1774, -7315, 7315,
    4405, -4405, -5630, 5630, -12927, 12927, -17376, 17376, 1107,
    -1107, 7058, -7058, 5481, -5481, 0, 0,
]
NRG_STEPS = [16384, 19843, 16686]


def gain_q_2(gain_main: int, gain_delta: int) -> list[int]:
    step = NRG_STEPS[1]
    base = gain_main * step - 0x154000
    off = 2 * gain_delta
    out = []
    for sf in range(2):
        ix = sf + off
        cbv = GAIN_RECON_2[ix] if 0 <= ix < len(GAIN_RECON_2) else 0
        out.append(base + (cbv << 4))
    return out


def nrg_bucket(cnt: int) -> int:
    return 3 if cnt >= 30 else (cnt & 0xFFFF) // 10


def nrg_min_offset(gain_q: int) -> int:
    g = (gain_q + 8192) >> 14
    if g < -85:
        g = -85
    neg_part = (g >> 31) & g
    return -neg_part
