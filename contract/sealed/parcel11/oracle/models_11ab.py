"""Independent model for parcel 11 slice 11ab: MLow LPC
analysis front end (smpl_lpc.rs remainder).

Transcribed from the oracle pin, read not executed.
Float paths ride in f64 where the oracle uses f32; the
Q15 NLSF inside a2nlsf_16 is exact. FFT, ac2rc/rc2a,
silk A2NLSF and NLSF-to-A reuse the sealed
11f/11m/11v models.
"""
from __future__ import annotations

import math

from models_11f import a2nlsf, interpol_lsf
from models_11m import nlsf2a
from models_11v import ac2rc_dbl, rc2a, rfft_forward_sc
from models_11x import signal

PIN = "162a04aa152007cdb9f7fe817dfd8aa6381cc9d2"
LPC_TOL = 1e-9

SMPL_PI = 3.1415926535897
ORDER = 16
NFFT = 512
BUF_LEN = 448
F_LEN = NFFT // 2 + 1
REG = 5e-7
BWE = 0.9985
WIN1_LEN = 264
WIN3_LONG = 64
WIN3_SHORT = 32
NFFT4 = NFFT // 4


def rust_round(x):
    return math.floor(x + 0.5) if x >= 0 else math.ceil(x - 0.5)


def gen_sin_win(n):
    return [math.sin((i + 1) / (n + 1) * SMPL_PI / 2.0)
            for i in range(n)]


def gen_cos_win(n):
    return [math.cos((i + 1) / (n + 1) * SMPL_PI / 2.0)
            for i in range(n)]


def window_lpc20(inp, use_long_win):
    win1 = gen_sin_win(WIN1_LEN)
    win3 = gen_cos_win(WIN3_LONG if use_long_win
                       else WIN3_SHORT)
    out = [0.0] * BUF_LEN
    for i in range(WIN1_LEN):
        out[i] = inp[i] * win1[i]
    mid = BUF_LEN - WIN1_LEN - WIN3_LONG
    for i in range(mid):
        out[WIN1_LEN + i] = inp[WIN1_LEN + i]
    base = BUF_LEN - WIN3_LONG
    for i in range(len(win3)):
        out[base + i] = inp[base + i] * win3[i]
    return out


def gen_cos_row(domega, scale):
    row = []
    omega = 0.0
    two_pi = 2.0 * SMPL_PI
    for _ in range(NFFT4):
        row.append(math.cos(omega) * scale)
        omega = (omega + domega) % two_pi
    return row


def build_dct_tables():
    two_pi = 2.0 * SMPL_PI
    return {
        "cdif": [gen_cos_row((1 + j * 2) * two_pi / NFFT,
                             2.0 / NFFT)
                 for j in range(ORDER // 2)],
        "csumdiff": [gen_cos_row((2 + j * 4) * two_pi / NFFT,
                                 1.0 / NFFT)
                     for j in range(ORDER // 4)],
        "csumsum": [gen_cos_row((4 + j * 4) * two_pi / NFFT,
                                1.0 / NFFT)
                    for j in range(ORDER // 4)],
    }


def brute_dct(t, f2, order):
    half = NFFT // 2
    f2sum = 0.0
    f2_dif = [0.0] * NFFT4
    f2_sumsum = [0.0] * NFFT4
    f2_sumdif = [0.0] * NFFT4
    for n in range(NFFT4):
        f2sum += f2[n] + f2[NFFT4 + n]
        f2_dif[n] = f2[n] - f2[half - n]
        f2_sumsum[n] = (f2[n] + f2[half - n]
                        + f2[NFFT4 + n] + f2[NFFT4 - n])
        f2_sumdif[n] = (f2[n] + f2[half - n]
                        - f2[NFFT4 + n] - f2[NFFT4 - n])
    f2_dif[0] *= 0.5
    r = [0.0] * (order + 1)
    r[0] = (2.0 * f2sum - f2[0] + f2[half]) / NFFT
    for j in range(order // 2):
        r[1 + j * 2] = sum(t["cdif"][j][k] * f2_dif[k]
                           for k in range(NFFT4))
    for j in range(order // 4):
        r[2 + j * 4] = sum(t["csumdiff"][j][k] * f2_sumdif[k]
                           for k in range(NFFT4))
    for j in range(order // 4):
        r[4 + j * 4] = sum(t["csumsum"][j][k] * f2_sumsum[k]
                           for k in range(NFFT4))
    return r


def bwe_expand(a, order, bwe):
    a = list(a)
    c = bwe
    for i in range(1, order + 1):
        a[i] *= c
        c *= bwe
    return a


def lpc_analyze_with_f2(windowed, fft_scratch):
    xbuf = list(windowed) + [0.0] * (NFFT - BUF_LEN)
    f = rfft_forward_sc(xbuf, fft_scratch)
    f2 = [0.0] * F_LEN
    f2[0] = f[0] * f[0]
    f2[NFFT // 2] = f[1] * f[1]
    for i in range(1, NFFT // 2):
        f2[i] = f[2 * i] * f[2 * i] + f[2 * i + 1] * f[2 * i + 1]
    r = brute_dct(build_dct_tables(), f2, ORDER)
    rc = ac2rc_dbl(r, ORDER, REG)
    a = rc2a(rc, ORDER)
    a = bwe_expand(a, ORDER, BWE)
    return a, f2


def lpc_is_stable(a):
    order = ORDER
    if a[order] * a[order] > 0.9995:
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
        if a1[m - 1] * a1[m - 1] > 0.9995:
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
        if a0[m - 1] * a0[m - 1] > 0.9995:
            return False
        if m == 1:
            return True
        m -= 1


def lpc_stabilize(a):
    a = list(a)
    if lpc_is_stable(a):
        return a
    it = 0
    while True:
        it += 1
        a = bwe_expand(a, ORDER, 1.0 - it * 0.001)
        if lpc_is_stable(a):
            return a


def lpc_interpol_idx(lsf, prev_lsf, interpol_idx):
    ilsfs = interpol_lsf(lsf, prev_lsf, min(interpol_idx, 1))
    predcoefs = []
    for ilsf in ilsfs:
        a = nlsf2a(ilsf)
        pc = list(a[:ORDER + 1])
        pc[0] = 1.0
        pc = lpc_stabilize(pc)
        predcoefs.append(pc)
    return predcoefs, ilsfs[-1]


def lpc_interpol(lsf, prev_lsf):
    return lpc_interpol_idx(lsf, prev_lsf, 0)


def a2nlsf_16(a):
    a_q16 = [rust_round(-a[i + 1] * 65536.0)
             for i in range(ORDER)]
    lsf_q15 = a2nlsf(a_q16)
    return [q / 32768.0 * SMPL_PI for q in lsf_q15]


def lsf_fixture():
    return [(i + 1) * SMPL_PI / 17.0 for i in range(16)]


def buf_fixture():
    return signal(BUF_LEN)
