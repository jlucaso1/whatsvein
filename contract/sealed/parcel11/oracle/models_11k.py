"""Independent models for parcel 11 slice 11k: MLow HP postfilter.

Written from the oracle file smpl_harmcomb.rs at the pin, read
not executed. Float paths are f64 where the oracle uses f32.
"""
from __future__ import annotations

import math

PIN = "162a04aa152007cdb9f7fe817dfd8aa6381cc9d2"
CASES: list[dict] = []

LO_EMPH = [1.0, -0.995]
HP_PITCH_MAF = 0.1
HP_PITCH_ARF = [0.608057355, 0.070939485]
HP_PITCH_ARR = [-2.187380512, 2.291030664]
HP_DEF_MAF = 0.1
HP_DEF_ARF = [0.728508218, 0.476039848]
HP_DEF_ARR = [-4.363803713, 8.441854006]
HP_DEF_FCORNER_HZ = 50.0
SMPL_PI = 3.1415927410125
LAG_CHANGE_THRESHOLD = 1.25
FRAME_LEN = 320


def add(kind: str, desc: str, **kw) -> None:
    CASES.append({"kind": kind, "desc": desc, **kw})


def cos_approx(x: float) -> float:
    return 1.0 - 0.5 * x * x


def pf_fir3(inp, n, coef, state):
    xm1, xm2 = state[0], state[1]
    out = [0.0] * n
    for i in range(n):
        p1 = inp[i - 1] if i >= 1 else xm1
        if i >= 2:
            p2 = inp[i - 2]
        elif i == 1:
            p2 = xm1
        else:
            p2 = xm2
        out[i] = coef[0] * inp[i] + coef[1] * p1 + coef[2] * p2
    st = list(state)
    if n >= 2:
        st[0] = inp[n - 1]
        st[1] = inp[n - 2]
    elif n == 1:
        st[1] = xm1
        st[0] = inp[0]
    return out, st


def filt_ar2(inp, n, c1, c2, state):
    ytmp0, ytmp1 = state[1], state[0]
    ar1, ar2 = -c1, -c2
    ar1_2 = ar1 * ar1
    ar1_3 = ar1 * ar1_2
    ar1_4 = ar1 * ar1_3
    imp1 = ar1
    imp2 = ar1_2 + ar2
    imp3 = ar1_3 + 2.0 * ar1 * ar2
    imp4 = ar1_4 + ar2 * ar2 + 3.0 * ar1_2 * ar2
    ymp1 = ar2
    ymp2 = ar2 * imp1
    ymp3 = ar2 * imp2
    ymp4 = ar2 * imp3
    out = [0.0] * n
    nn = 0
    while nn + 3 < n:
        x0, x1, x2, x3 = inp[nn], inp[nn + 1], inp[nn + 2], inp[nn + 3]
        out[nn + 2] = x2 + imp1 * x1 + imp2 * x0 + imp3 * ytmp1 + ymp3 * ytmp0
        out[nn + 3] = (x3 + imp1 * x2 + imp2 * x1 + imp3 * x0
                       + imp4 * ytmp1 + ymp4 * ytmp0)
        out[nn] = x0 + imp1 * ytmp1 + ymp1 * ytmp0
        out[nn + 1] = x1 + imp1 * x0 + imp2 * ytmp1 + ymp2 * ytmp0
        ytmp0 = out[nn + 2]
        ytmp1 = out[nn + 3]
        nn += 4
    while nn < n:
        out[nn] = inp[nn] + ar1 * ytmp1 + ar2 * ytmp0
        ytmp0 = ytmp1
        ytmp1 = out[nn]
        nn += 1
    return out, [ytmp1, ytmp0]


def filt_ar1(inp, n, c1, state):
    ar1 = -c1
    ar1_2 = ar1 * ar1
    ar1_3 = ar1 * ar1_2
    ar1_4 = ar1 * ar1_3
    ar1_5 = ar1 * ar1_4
    ytmp = state
    out = [0.0] * n
    nn = 0
    while nn + 4 < n:
        x0, x1, x2, x3, x4 = (inp[nn], inp[nn + 1], inp[nn + 2],
                               inp[nn + 3], inp[nn + 4])
        out[nn + 4] = (x4 + ar1 * x3 + ar1_2 * x2 + ar1_3 * x1
                       + ar1_4 * x0 + ar1_5 * ytmp)
        out[nn] = x0 + ar1 * ytmp
        out[nn + 1] = x1 + ar1 * x0 + ar1_2 * ytmp
        out[nn + 2] = x2 + ar1 * x1 + ar1_2 * x0 + ar1_3 * ytmp
        out[nn + 3] = (x3 + ar1 * x2 + ar1_2 * x1 + ar1_3 * x0
                       + ar1_4 * ytmp)
        ytmp = out[nn + 4]
        nn += 5
    while nn < n:
        ytmp = inp[nn] + ytmp * ar1
        out[nn] = ytmp
        nn += 1
    return out, ytmp


def filt_ma1(inp, n, c1, state):
    out = [0.0] * n
    for i in range(n - 1, 0, -1):
        out[i] = inp[i] + c1 * inp[i - 1]
    st = state
    if n > 0:
        out[0] = inp[0] + c1 * state
        st = inp[n - 1]
    return out, st


def calc_hp_coefs(maf, arf, arr, f):
    coef_ma = [1.0, -2.0 * cos_approx(2.0 * SMPL_PI * maf * f), 1.0]
    far = arf[0] * f + arf[1] * f * f
    rar = arr[0] * f + arr[1] * f * f
    coef_ar = [1.0,
               -2.0 * cos_approx(2.0 * SMPL_PI * far) * (1.0 + rar),
               1.0 + (2.0 * rar + rar * rar)]
    sc = (1.0 - coef_ar[1] + coef_ar[2]) / (1.0 - coef_ma[1] + coef_ma[2])
    coef_ma = [c * sc for c in coef_ma]
    return coef_ma, coef_ar


def get_hp_coefs(fcorner_hz):
    fc = max(5.0, min(1500.0, fcorner_hz))
    return calc_hp_coefs(HP_DEF_MAF, HP_DEF_ARF, HP_DEF_ARR, fc / 16000.0)


def filt_arma2(inp, n, coef_ma, coef_ar, state):
    tmp, ma_st = pf_fir3(inp, n, coef_ma, [state[0], state[1]])
    out, ar_st = filt_ar2(tmp, n, coef_ar[1], coef_ar[2],
                          [state[2], state[3]])
    return out, [ma_st[0], ma_st[1], ar_st[0], ar_st[1]]


def new_coefs(lag):
    if lag > 0.0:
        return calc_hp_coefs(HP_PITCH_MAF, HP_PITCH_ARF,
                             HP_PITCH_ARR, 1.0 / lag)
    fc = max(5.0, min(1500.0, HP_DEF_FCORNER_HZ))
    return calc_hp_coefs(HP_DEF_MAF, HP_DEF_ARF, HP_DEF_ARR,
                         fc / 16000.0)


def ramp_dn():
    d_omega = SMPL_PI / (2.0 * (FRAME_LEN + 1.0))
    omega = d_omega
    v = []
    for _ in range(FRAME_LEN):
        v.append(math.cos(omega) ** 2.0)
        omega += d_omega
    return v


class HpState:
    def __init__(self):
        self.state_lo_emph1 = 0.0
        self.state_lo_emph2 = 0.0
        self.state_hp = [0.0] * 4
        self.lag_old = -1.0
        self.x_old = [0.0] * FRAME_LEN
        self.coef_ma = [0.0] * 3
        self.coef_ar = [0.0] * 3

    def snapshot(self):
        return {
            "state_lo_emph1": self.state_lo_emph1,
            "state_lo_emph2": self.state_lo_emph2,
            "state_hp": list(self.state_hp),
            "lag_old": self.lag_old,
            "x_old_head": list(self.x_old[:8]),
            "x_old_tail": list(self.x_old[-8:]),
            "coef_ma": list(self.coef_ma),
            "coef_ar": list(self.coef_ar),
        }


def hp_postfilter(st: HpState, x_in, n, lag):
    scratch_x, st.state_lo_emph1 = filt_ar1(
        x_in, n, LO_EMPH[1], st.state_lo_emph1)
    overlap = False
    y_old = None
    if st.lag_old < 0.0:
        st.coef_ma, st.coef_ar = new_coefs(lag)
        st.lag_old = lag
    elif lag > LAG_CHANGE_THRESHOLD * st.lag_old or \
            LAG_CHANGE_THRESHOLD * lag < st.lag_old:
        overlap = True
        y_old, st.state_hp = filt_arma2(
            scratch_x, n, st.coef_ma, st.coef_ar, st.state_hp)
        st.coef_ma, st.coef_ar = new_coefs(lag)
        st.lag_old = lag
        _, st.state_hp = filt_arma2(
            st.x_old[:n], n, st.coef_ma, st.coef_ar, st.state_hp)
    elif lag != st.lag_old:
        st.coef_ma, st.coef_ar = new_coefs(lag)
        st.lag_old = lag
    st.x_old[:n] = scratch_x[:n]
    y_tmp, st.state_hp = filt_arma2(
        scratch_x, n, st.coef_ma, st.coef_ar, st.state_hp)
    if overlap:
        ramp = ramp_dn()
        for i in range(n):
            y_tmp[i] += (y_old[i] - y_tmp[i]) * ramp[i]
    out, st.state_lo_emph2 = filt_ma1(y_tmp, n, LO_EMPH[1],
                                      st.state_lo_emph2)
    return out
