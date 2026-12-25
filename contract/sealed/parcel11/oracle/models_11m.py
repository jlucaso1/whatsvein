"""Independent models for parcel 11 slice 11m: MLow synthesis core.

Written from the oracle file smpl_synth.rs at the pin, read not
executed. Float paths are f64 where the oracle uses f32; the
gain bit-cast is emulated at f32 precision. Generated tables
are explicit inputs.
"""
from __future__ import annotations

import math
import struct

PIN = "162a04aa152007cdb9f7fe817dfd8aa6381cc9d2"
CASES: list[dict] = []

ORDER = 16
SUBFR_LEN = 80
INTF_LEN = 320
SUBFR_COUNT = 4
LTP_HIST = 728
FRAC_STATE_LEN = 728
LTP_HIST_LEN = LTP_HIST + INTF_LEN + 64
W_MAX = 999.9999
W_EPS = 0.0009999999
PI_F32 = 3.1415927410125
STAB_MAX_LOOPS = 1000
STAB_EPS = 9.5367431640625e-07
FIR16 = [
    -0.000006392598606907995, 0.00011064113641623408,
    -0.0009153038263320923, 0.0048477197997272015,
    -0.018698347732424736, 0.05759090930223465,
    -0.15997476875782013, 0.617045521736145,
    0.6170454621315002, -0.15997475385665894,
    0.05759090557694435, -0.018698347732424736,
    0.0048477197997272015, -0.0009153038263320923,
    0.00011064114369219169, -0.0000063925981521606445,
]


def add(kind: str, desc: str, **kw) -> None:
    CASES.append({"kind": kind, "desc": desc, **kw})


def f32(x: float) -> float:
    return struct.unpack("<f", struct.pack("<f", x))[0]


def laroia_weights(nlsf):
    def clamp(gap):
        return 1.0 / gap if gap > W_EPS else W_MAX
    inv = [0.0] * (ORDER + 1)
    inv[0] = clamp(nlsf[0])
    prev = nlsf[0]
    for k in range(1, ORDER):
        inv[k] = clamp(nlsf[k] - prev)
        prev = nlsf[k]
    inv[ORDER] = clamp(PI_F32 - nlsf[ORDER - 1])
    return [inv[k] + inv[k + 1] for k in range(ORDER)]


def decorr(mat, vec):
    scr = [vec[0] * mat[r] for r in range(ORDER)]
    for c in range(1, ORDER):
        base = c * ORDER
        for r in range(ORDER):
            scr[r] += mat[base + r] * vec[c]
    return scr


def stabilize(nlsf_in, min_spacing):
    nlsf = list(nlsf_in)
    marg = [0.0] * (ORDER + 1)
    marg[0] = nlsf[0] - min_spacing[0]
    for i in range(1, ORDER):
        marg[i] = nlsf[i] - nlsf[i - 1] - min_spacing[i]
    marg[ORDER] = PI_F32 - nlsf[ORDER - 1] - min_spacing[ORDER]

    def argmin():
        m, idx = marg[0], 0
        for i in range(1, ORDER + 1):
            if marg[i] < m:
                m, idx = marg[i], i
        return m, idx

    minimum, sel = argmin()
    loop_n = 0
    while minimum < 0.0:
        d = loop_n * STAB_EPS - minimum
        if sel == 0:
            marg[0] += d
            marg[1] -= d
        elif sel == ORDER:
            marg[ORDER] += d
            marg[ORDER - 1] -= d
        else:
            marg[sel] += d
            half = d * 0.5
            marg[sel - 1] -= half
            marg[sel + 1] -= half
        minimum, sel = argmin()
        if minimum < 0.0:
            loop_n += 1
            if loop_n == STAB_MAX_LOOPS:
                break
    nlsf[0] = min_spacing[0] + marg[0]
    run = nlsf[0]
    for i in range(1, ORDER):
        run = run + marg[i] + min_spacing[i]
        nlsf[i] = run
    return nlsf


def reconstruct_nlsf(grid, stage2, prev_nlsf, val, centroid,
                     matrix, min_spacing, grid16_w_other,
                     grid16_alpha, grid16_matrix):
    resid = [0.0] * ORDER
    for k in range(ORDER):
        sym = stage2[k]
        if 0 <= sym < len(val[k]):
            resid[k] = val[k][sym]
    if grid == 16:
        base = [0.0] * ORDER
        for k in range(ORDER):
            pv = prev_nlsf[k] if k < len(prev_nlsf) else 0.0
            base[k] = pv + grid16_alpha * (grid16_w_other[k] - pv)
        w = [math.sqrt(v) for v in laroia_weights(base)]
        dec = decorr(grid16_matrix, resid)
        out = [base[k] + dec[k] / w[k] for k in range(ORDER)]
        return stabilize(out, min_spacing)
    out = [0.0] * ORDER
    for r in range(ORDER):
        acc = 2.0 * centroid[r]
        for c in range(ORDER):
            acc += matrix[c][r] * resid[c]
        out[r] = acc
    return stabilize(out, min_spacing)


def nlsf_poly(cosv, half, parity):
    out = [0.0] * (half + 1)
    out[0] = 1.0
    out[1] = -2.0 * cosv[parity]
    for k in range(1, half):
        c = -2.0 * cosv[2 * k + parity]
        out[k + 1] = 2.0 * out[k - 1] + c * out[k]
        n = k
        while n > 1:
            out[n] += out[n - 2] + c * out[n - 1]
            n -= 1
        out[1] += c
    return out


def nlsf2a(nlsf):
    order = len(nlsf)
    half = order // 2
    cosv = [math.cos(x) for x in nlsf]
    p = nlsf_poly(cosv, half, 0)
    q = nlsf_poly(cosv, half, 1)
    a = [0.0] * (order + 1)
    a[0] = 1.0
    for k in range(half):
        pt = p[k + 1] + p[k]
        qt = q[k + 1] - q[k]
        a[k + 1] = 0.5 * (pt + qt)
        a[order - k] = 0.5 * (pt - qt)
    return a


def lpc_synthesis(ex, a, state):
    out = [0.0] * len(ex)
    for n in range(len(ex)):
        acc = ex[n]
        for j in range(1, ORDER + 1):
            prev = out[n - j] if n >= j else state[ORDER + n - j]
            acc -= a[j] * prev
        out[n] = acc
    new_state = list(state)
    if len(out) >= ORDER:
        new_state[:ORDER] = out[len(out) - ORDER:]
    return out, new_state


def gain_lin(gain_q: int) -> float:
    y = f32(f32(f32(f32(gain_q) * f32(6.103515625e-05))
                * f32(0.10000000149011612)) * f32(27749388.0))
    y = f32(y + f32(1064866816.0))
    if -2147483648.0 < y < 2147483648.0:
        i = int(y)
    else:
        i = -2147483648
    f = f32(struct.unpack("<f", struct.pack("<i", i))[0]
            - f32(3.1622775509276835e-09))
    if f < 0.0:
        f = 0.0
    return f


def floor_f32(x: float) -> float:
    i = int(x)
    if i > x:
        i -= 1
    return float(i)


def fir8(sig, in_base, out_base, cnt):
    sig = list(sig)
    for jj in range(cnt):
        acc = 0.0
        for i in range(8):
            acc += (sig[in_base + jj + i]
                    + sig[in_base + jj + 15 - i]) * FIR16[i]
        sig[out_base + jj] = acc
    return sig


def frac_ltp(lags, num_subfr, sig_in, sig_end, state_len):
    sig = list(sig_in)
    out = [0.0] * (2 * num_subfr * 40)
    lb = sig_end - (40 * num_subfr - state_len)
    for sf in range(num_subfr):
        fl = floor_f32(lags[sf])
        int_lag = int(fl)
        if int_lag == lags[sf]:
            for k in range(40):
                sig[lb + k] = sig[lb + k - int_lag]
            for k in range(40):
                out[sf * 40 + k] = sig[lb + k]
                out[(num_subfr + sf) * 40 + k] = (
                    sig[lb + k - int_lag - 1]
                    + sig[lb + k - int_lag + 1])
        else:
            b = (num_subfr + sf) * 40
            for k in range(40):
                out[b + k] = (sig[lb - int_lag - 1 + k]
                              + sig[lb - int_lag + 1 + k])
            l10 = 0.0
            for j in range(16):
                l10 += sig[lb - 9 - int_lag + j] * FIR16[j]
            sig = fir8(sig, lb - int_lag - 8, lb, 40)
            l11 = 0.0
            for j in range(16):
                l11 += sig[lb + 32 - int_lag + j] * FIR16[j]
            for k in range(40):
                out[sf * 40 + k] = sig[lb + k]
            out[b] = l10 + sig[lb + 1]
            for k in range(38):
                out[b + 1 + k] = sig[lb + k] + sig[lb + 2 + k]
            out[b + 39] = l11 + sig[lb + 38]
        lb += 40
    return sig, out


def exc_gain_apply(sub_len, inp, s0, s1, gain):
    if gain != 0.0:
        s5 = s1
        s6 = (s5 + s5) + s0
        d = s0 - s5
        abs_d = abs(d)
        abs_s6 = abs(s6)
        mn = abs_d + gain
        if abs_s6 < mn:
            mn = abs_s6
        t = d * mn / (abs_d + 1e-12)
        s1 = (s6 - t) / 3.0
        s0 = (2.0 * t + s6) / 3.0
    out = [0.0] * sub_len
    if sub_len == 0:
        return out, s0, s1
    for n in range(sub_len):
        out[n] = s0 * inp[n]
    for n in range(sub_len):
        out[n] += s1 * inp[sub_len + n]
    return out, s0, s1


def ltp_frac_gain(norm_gain: float) -> float:
    return norm_gain * -0.16999998688697815 + 0.3499999940395355


def ltp_subframe_pred(hist, hist_pos, lag_f, gain_frac, s0, s1):
    hist, frac_out = frac_ltp([lag_f, lag_f], 2, hist,
                              hist_pos - 648, FRAC_STATE_LEN)
    pred, s0, s1 = exc_gain_apply(SUBFR_LEN, frac_out, s0, s1,
                                  gain_frac)
    return hist, pred, s0, s1


class FrameSynth:
    def __init__(self):
        self.lpc_state = [0.0] * ORDER
        self.ltp_hist = [0.0] * LTP_HIST_LEN
        self.gst0 = 0.0
        self.gst1 = 0.0

    def snapshot(self):
        return {
            "lpc_state": list(self.lpc_state),
            "hist_head": list(self.ltp_hist[:8]),
            "hist_mid": list(self.ltp_hist[720:728]),
            "hist_tail": list(self.ltp_hist[-8:]),
            "gst": [self.gst0, self.gst1],
        }


def synth_internal_frame(st, grid, stage2, prev_nlsf, pulses,
                         gain_q, voiced, lag_subfr, norm_gain,
                         val, centroid, matrix, min_spacing,
                         grid16_w_other, grid16_alpha,
                         grid16_matrix):
    nlsf = reconstruct_nlsf(grid, stage2, prev_nlsf, val,
                            centroid, matrix, min_spacing,
                            grid16_w_other, grid16_alpha,
                            grid16_matrix)
    a = nlsf2a(nlsf)

    def sub_gain(sf):
        gq = gain_q[sf] if sf < len(gain_q) else 0
        return gain_lin(gq) * SUBFR_LEN

    ex = [pulses[n] * sub_gain(n // SUBFR_LEN)
          for n in range(INTF_LEN)]
    hist = st.ltp_hist
    if voiced:
        g_ltp = 0.949999988079071
        gain_frac = ltp_frac_gain(norm_gain)
        st.gst0, st.gst1 = 0.0, 0.0
        for sf in range(SUBFR_COUNT):
            lag = lag_subfr[sf]
            int_lag = int(lag)
            if int_lag <= 0:
                frm = sf * SUBFR_LEN
                hist[LTP_HIST + frm:LTP_HIST + frm + SUBFR_LEN] = \
                    ex[frm:frm + SUBFR_LEN]
                continue
            ex_base = sf * SUBFR_LEN
            hist_pos = LTP_HIST + ex_base
            if 0 < int_lag < SUBFR_LEN:
                for n in range(int_lag, SUBFR_LEN):
                    ex[ex_base + n] += g_ltp * ex[ex_base + n - int_lag]
            hist, pred, st.gst0, st.gst1 = ltp_subframe_pred(
                hist, hist_pos, lag, gain_frac, st.gst0, st.gst1)
            for n in range(SUBFR_LEN):
                ex[ex_base + n] += pred[n]
            hist[hist_pos:hist_pos + SUBFR_LEN] = \
                ex[ex_base:ex_base + SUBFR_LEN]
    else:
        hist[LTP_HIST:LTP_HIST + INTF_LEN] = ex
    st.ltp_hist = hist
    out, st.lpc_state = lpc_synthesis(ex, a, st.lpc_state)
    hist[:LTP_HIST] = hist[INTF_LEN:LTP_HIST + INTF_LEN]
    for i in range(LTP_HIST + INTF_LEN, LTP_HIST_LEN):
        hist[i] = 0.0
    st.ltp_hist = hist
    return out, nlsf
