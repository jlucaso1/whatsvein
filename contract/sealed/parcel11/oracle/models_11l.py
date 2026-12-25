"""Independent models for parcel 11 slice 11l: MLow harmonic postfilter.

Written from the oracle file smpl_harm_postfilter.rs at the
pin, read not executed. Float paths are f64 where the oracle
uses f32.
"""
from __future__ import annotations

import math

PIN = "162a04aa152007cdb9f7fe817dfd8aa6381cc9d2"
CASES: list[dict] = []

FRAME_LEN = 320
MIN_PITCH_LAG = 32
MAX_PITCH_LAG = 320
FB_DELAY = 8
LAG_SUBFR_LEN = 40
HARM_DELAY = 40
FEEDBACK = 0.4
STRENGTH = 0.713
CUTOFF_HZ = 4000.0
NHARM_CUTOFF = 6.3
REDUCTION_FAC = 0.0579
PI = math.pi
STATE_COMB_LEN = 320 + 320 * 6 + HARM_DELAY
LP_FILT_RES = 2500
NUM_LP_FILT = (LP_FILT_RES // 80) - LP_FILT_RES // MAX_PITCH_LAG + 1


def add(kind: str, desc: str, **kw) -> None:
    CASES.append({"kind": kind, "desc": desc, **kw})


def lag_to_filt_ix(lag: int) -> int:
    return LP_FILT_RES // max(lag + 30, 80) - LP_FILT_RES // MAX_PITCH_LAG


def create_lp_filter(omega0, filt_win):
    blp = [0.0] * 17
    omega_c = min(omega0 * NHARM_CUTOFF, CUTOFF_HZ / 16000.0 * PI)
    sum_b = 0.0
    omega_c_sum = omega_c
    for i in range(FB_DELAY):
        b = filt_win[i] * math.sin(omega_c_sum)
        omega_c_sum += omega_c
        blp[FB_DELAY + i + 1] = b
        blp[FB_DELAY - i - 1] = b
        sum_b += 2.0 * b
    blp[FB_DELAY] = omega_c
    sum_b += omega_c
    sc = 1.0 / sum_b
    return [v * sc for v in blp]


def lp_filters():
    filt_win = [0.0] * FB_DELAY
    d_omega = (0.5 * PI) / (FB_DELAY + 1.0)
    omega = d_omega
    for i in range(FB_DELAY):
        filt_win[i] = math.cos(omega) / (i + 1.0)
        omega += d_omega
    lp = [[0.0] * 17 for _ in range(NUM_LP_FILT)]
    ix_prev = -1
    for lag in range(MIN_PITCH_LAG, MAX_PITCH_LAG + 1):
        ix = lag_to_filt_ix(lag)
        if ix != ix_prev:
            lp[ix] = create_lp_filter(2.0 * PI / lag, filt_win)
            ix_prev = ix
    return lp


LP_FILTERS = lp_filters()


def dot_prod(a, b, length):
    r = 0.0
    for i in range(length):
        r += a[i] * b[i]
    return r


def nrg(x, n):
    r = 0.0
    for i in range(n):
        r += x[i] * x[i]
    return r


def filt_ma16_sym(buf, x_base, n, coef):
    out = [0.0] * n
    for nn in range(n):
        c = x_base + nn
        res = buf[c - 8] * coef[8]
        for i in range(8):
            res += coef[i] * (buf[c - i] + buf[c - 16 + i])
        out[nn] = res
    return out


class HarmState:
    def __init__(self):
        self.state1 = [0.0] * 16
        self.lpcoefs = [0.0] * 17
        self.state_comb = [0.0] * STATE_COMB_LEN
        self.prev_lag = 0
        self.prev_did_filter = 0

    def snapshot(self):
        return {
            "state1": list(self.state1),
            "lpcoefs": list(self.lpcoefs),
            "comb_head": list(self.state_comb[:8]),
            "comb_mid": list(self.state_comb[352:360]),
            "comb_tail": list(self.state_comb[-8:]),
            "prev_lag": self.prev_lag,
            "prev_did_filter": self.prev_did_filter,
        }


def harm_core(st, comb_x, future_samples, lag, diff, diff_base,
              out, out_off, length, fb_strength):
    xy = 0.0
    if lag > 0:
        lookforward = length + lag - future_samples
        if lookforward > 0:
            l2 = max(length - lookforward, 0)
            for i in range(l2):
                out[out_off + i] = (st.state_comb[comb_x + i - lag]
                                    + st.state_comb[comb_x + i + lag])
            for i in range(length - l2):
                out[out_off + l2 + i] = (
                    st.state_comb[comb_x + l2 + i - lag]
                    + st.state_comb[comb_x + l2 + i])
        else:
            for i in range(length):
                out[out_off + i] = (st.state_comb[comb_x + i - lag]
                                    + st.state_comb[comb_x + i + lag])
        xy = dot_prod(st.state_comb[comb_x:], out[out_off:], length)
    if lag > 0 and xy > 0.0:
        xx = nrg(st.state_comb[comb_x:], length)
        yy = 0.25 * nrg(out[out_off:], length)
        strength = 0.5 * xy / max(yy, xx)
        reduction = 1.0 - REDUCTION_FAC * (
            (lag - MIN_PITCH_LAG) / (MAX_PITCH_LAG - MIN_PITCH_LAG))
        strength = strength * reduction * STRENGTH
        for i in range(length):
            out[out_off + i] *= 0.5 * strength
        for i in range(length):
            diff[diff_base + i] = (out[out_off + i]
                                   + (-strength)
                                   * st.state_comb[comb_x + i])
        kernel = LP_FILTERS[lag_to_filt_ix(lag)]
        st.lpcoefs = [k * fb_strength for k in kernel]
        yh = filt_ma16_sym(diff, diff_base, length, st.lpcoefs)
        for i in range(length):
            out[out_off + i] = yh[i] + st.state_comb[comb_x - FB_DELAY + i]
        st.prev_did_filter = 1
    else:
        for i in range(LAG_SUBFR_LEN):
            diff[diff_base + i] = 0.0
        if st.prev_did_filter != 0:
            yh = filt_ma16_sym(diff, diff_base, 2 * FB_DELAY,
                               st.lpcoefs)
            for i in range(2 * FB_DELAY):
                out[out_off + i] = (yh[i]
                                    + st.state_comb[comb_x - FB_DELAY + i])
            for i in range(2 * FB_DELAY, length):
                out[out_off + i] = st.state_comb[comb_x + FB_DELAY + i
                                                 - 2 * FB_DELAY]
        else:
            for i in range(length):
                out[out_off + i] = st.state_comb[comb_x - FB_DELAY + i]
        st.prev_did_filter = 0


def harm_postfilter(st: HarmState, x_in, lags, normalized_bitrate):
    x = list(x_in)
    x_len = len(x)
    n_lags = len(lags)
    diff = [0.0] * (FRAME_LEN + 16)
    lag = st.prev_lag
    comb_cur = MAX_PITCH_LAG + HARM_DELAY
    st.state_comb[comb_cur:comb_cur + x_len] = x[:x_len]
    fb_strength = 1.0 - FEEDBACK * normalized_bitrate
    offset1 = 0
    lag_ctr = 0
    while lag_ctr < n_lags:
        offset2 = 0
        diff[0:16] = st.state1
        lag_ctr_end = min(lag_ctr + 8, n_lags)
        while lag_ctr < lag_ctr_end:
            comb_x = MAX_PITCH_LAG + offset1
            future_samples = HARM_DELAY + x_len - offset1
            harm_core(st, comb_x, future_samples, lag, diff,
                      16 + offset2, x, offset1, LAG_SUBFR_LEN,
                      fb_strength)
            offset1 += LAG_SUBFR_LEN
            offset2 += LAG_SUBFR_LEN
            lag = int(math.floor(lags[lag_ctr] + 0.5)) \
                if lags[lag_ctr] >= 0 else \
                -int(math.floor(-lags[lag_ctr] + 0.5))
            lag_ctr += 1
        st.state1 = diff[16 + offset2 - 16:16 + offset2]
    st.prev_lag = lag
    st.state_comb[:comb_cur] = st.state_comb[x_len:x_len + comb_cur]
    return x
