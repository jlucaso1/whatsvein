"""Independent models for parcel 11 slice 11t: MLow CELP
decoder synthesis.

Written from the oracle file smpl_celpdec.rs at the pin,
read not executed. ACB codebooks are explicit inputs;
gen-noise and HP postfilter reuse the sealed 11g/11k
models. Float paths ride in f64 where the oracle uses f32.
"""
from __future__ import annotations

import math

from models_11g import (
    celp_gen_noise, decode_resnrg, ng_default,
    normalized_bitrate,
)
from models_11k import HpState, hp_postfilter

PIN = "162a04aa152007cdb9f7fe817dfd8aa6381cc9d2"
CASES: list[dict] = []

ORDER = 16
SUBFR_LEN = 80
MAX_SF_LEN = 160
NUM_SUBFR = 4
FRAME_LEN = 320
LAG_SUBFRLEN = 40
LTP_DELAY = 8
MAX_PITCH_LAG = 320
ACBG_M = 2
SHARPENING = 0.988099992275238
FCBG_V_N = 34
UV_GAIN_IDX_LEN = 90
HIGH_BOOST = [0.3499999940395355, 0.18000000715255737]
INTERPOL_4 = [[0.550000011920929, 0.8799999952316284, 1.0, 1.0],
              [0.30000001192092896, 0.6499999761581421, 0.949999988079071, 1.0]]
INTERPOL_2 = [[0.75, 1.0], [0.4000000059604645, 0.949999988079071]]
LR_TILT = [0.8399999737739563, 0.1599999964237213]
KERNEL = [
    -6.392598606907995e-06, 0.00011064113641623408, -0.0009153038263320923, 0.0048477197997272015, -0.018698347732424736, 0.05759090930223465, -0.15997476875782013, 0.617045521736145, 0.6170454621315002, -0.15997475385665894, 0.05759090557694435, -0.018698347732424736, 0.0048477197997272015, -0.0009153038263320923, 0.00011064114369219169, -6.3925981521606445e-06,
]


def add(kind: str, desc: str, **kw) -> None:
    CASES.append({"kind": kind, "desc": desc, **kw})


def fcb_gains():
    uv = [10.0 ** (0.05 * (ix * 1.0 - 90.0))
          for ix in range(UV_GAIN_IDX_LEN + 1)]
    v = [10.0 ** (0.05 * (ix * 3.0 - 100.0))
         for ix in range(FCBG_V_N)]
    return uv, v


def dot_prod(a, b, length):
    r = 0.0
    for i in range(length):
        r += a[i] * b[i]
    return r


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
    half = ORDER // 2
    cosv = [math.cos(x) for x in nlsf]
    p = nlsf_poly(cosv, half, 0)
    q = nlsf_poly(cosv, half, 1)
    a = [0.0] * (ORDER + 1)
    a[0] = 1.0
    for k in range(half):
        pt = p[k + 1] + p[k]
        qt = q[k + 1] - q[k]
        a[k + 1] = 0.5 * (pt + qt)
        a[ORDER - k] = 0.5 * (pt - qt)
    return a


def lpc_interpol(lsf, prev_lsf, interpol):
    prev_lsf = list(prev_lsf)
    if prev_lsf[ORDER - 1] == 0.0:
        prev_lsf = list(lsf[:ORDER])
    a_out = [[0.0] * (ORDER + 1) for _ in range(NUM_SUBFR)]
    lsfs_out = [[0.0] * ORDER for _ in range(NUM_SUBFR)]
    ilsf = [0.0] * ORDER
    prev_factor = -1.0
    for j in range(len(interpol)):
        if interpol[j] == prev_factor:
            a_out[j] = list(a_out[j - 1])
        else:
            if interpol[j] == 1.0:
                ilsf = list(lsf[:ORDER])
            else:
                ilsf = [prev_lsf[k] * (1.0 - interpol[j])
                        + lsf[k] * interpol[j]
                        for k in range(ORDER)]
            a_out[j] = nlsf2a(ilsf)
        prev_factor = interpol[j]
        lsfs_out[j] = list(ilsf)
    return a_out, lsfs_out, list(ilsf)


def acb_dequant(cb, acb_idx):
    return [cb[acb_idx * ACBG_M + m] / 16384.0
            for m in range(ACBG_M)]


def acb_synthesize(subfrlen, basis, acb_g_in, high_boost):
    acb_g = list(acb_g_in)
    if high_boost != 0.0:
        f0 = acb_g[0] + 2.0 * acb_g[1]
        f1 = acb_g[0] - acb_g[1]
        abs_new = min(abs(f1) + high_boost, abs(f0))
        f1 = f1 * (abs_new / (abs(f1) + 1e-12))
        acb_g[0] = (f0 + 2.0 * f1) / 3.0
        acb_g[1] = (f0 - f1) / 3.0
    acb = [acb_g[0] * basis[i] for i in range(subfrlen)]
    for i in range(subfrlen):
        acb[i] += acb_g[1] * basis[subfrlen + i]
    return acb


def pitch_sharp(x, lag, length):
    x = list(x)
    for i in range(lag, length):
        x[i] += x[i - lag] * SHARPENING
    return x


def syn_ltp_basis(lags, n_lags, state, state_len, basis):
    state = list(state)
    basis = list(basis)
    p = state_len - n_lags * LAG_SUBFRLEN
    for subfr in range(n_lags):
        i_lag = math.floor(lags[subfr])
        if float(i_lag) == lags[subfr]:
            il = i_lag
            for i in range(LAG_SUBFRLEN):
                state[p + i] = state[p + i - il]
            for i in range(LAG_SUBFRLEN):
                basis[subfr * LAG_SUBFRLEN + i] = state[p + i]
            for i in range(LAG_SUBFRLEN):
                basis[(n_lags + subfr) * LAG_SUBFRLEN + i] = \
                    state[p + i - il - 1] + state[p + i - il + 1]
        else:
            il = i_lag
            base_first = p - 1 - il - LTP_DELAY
            first = dot_prod(state[base_first:], KERNEL, 16)
            src_base = p - il - LTP_DELAY
            for nn in range(LAG_SUBFRLEN):
                ret = 0.0
                for i in range(8):
                    s0 = state[src_base + nn + i]
                    s1 = state[src_base + nn + 15 - i]
                    ret += (s0 + s1) * KERNEL[i]
                state[p + nn] = ret
            base_last = p + LAG_SUBFRLEN - il - LTP_DELAY
            last = dot_prod(state[base_last:], KERNEL, 16)
            for i in range(LAG_SUBFRLEN):
                basis[subfr * LAG_SUBFRLEN + i] = state[p + i]
            b1 = (n_lags + subfr) * LAG_SUBFRLEN
            basis[b1] = first + state[p + 1]
            for i in range(LAG_SUBFRLEN - 2):
                basis[b1 + 1 + i] = state[p + i] + state[p + i + 2]
            basis[b1 + LAG_SUBFRLEN - 1] = \
                state[p + LAG_SUBFRLEN - 2] + last
        p += LAG_SUBFRLEN
    return state, basis


def celp_decode(state, cb_hr, cb_lr, voiced, acb_gain_idx,
                lags, num_lags, subfrlen, low_rate,
                norm_br, lpc_res):
    acb_state = state["acb_state"]
    acb_state_len = state["acb_state_len"]
    history = acb_state_len - 2 * SUBFR_LEN
    lpc_res = list(lpc_res)
    if voiced:
        high_boost = HIGH_BOOST[0] + \
            (HIGH_BOOST[1] - HIGH_BOOST[0]) * norm_br
        i_lag = int(lags[num_lags - 1])
        if low_rate:
            lpc_res = pitch_sharp(lpc_res, i_lag, subfrlen)
        basis = [0.0] * (subfrlen * ACBG_M)
        acb_state, basis = syn_ltp_basis(
            lags, num_lags, acb_state, history + subfrlen,
            basis)
        gain = acb_dequant(cb_lr if low_rate else cb_hr,
                           acb_gain_idx)
        acb = acb_synthesize(subfrlen, basis, gain, high_boost)
        for i in range(subfrlen):
            lpc_res[i] += acb[i]
    acb_state = acb_state[subfrlen:history] + \
        lpc_res[:subfrlen] + acb_state[history:]
    state = dict(state)
    state["acb_state"] = acb_state
    return state, lpc_res


def filt_ar16(x, a, ybuf, base, n):
    ybuf = list(ybuf)
    for nn in range(n):
        res = x[nn]
        for i in range(ORDER):
            res -= a[ORDER - i] * ybuf[base + nn - ORDER + i]
        ybuf[base + nn] = res
    return ybuf


def celp_dec_default():
    acb_state_len = 2 * SUBFR_LEN + 2 * MAX_PITCH_LAG + LTP_DELAY
    return {
        "noise": ng_default(),
        "acb_state": [0.0] * acb_state_len,
        "acb_state_len": acb_state_len,
        "lpc_synth_mem": [0.0] * ORDER,
        "lsf_prev": [0.0] * ORDER,
        "prev_nrgres": 0.0,
        "lr_tilt": 0.0,
        "hp": HpState(),
    }


def synth_frame(state, cb_hr, cb_lr, nlsf, interpol_idx,
                pulses, params, low_rate, frame_length_16,
                subframes):
    state = dict(state)
    gains_uv, gains_v = fcb_gains()
    subfr_len = FRAME_LEN // subframes
    interpol = (INTERPOL_2 if subframes == 2 else INTERPOL_4)[
        min(interpol_idx, 1)]
    a, lsfs, state["lsf_prev"] = lpc_interpol(
        nlsf, state["lsf_prev"], interpol)
    norm_br = normalized_bitrate(params["total_pulses"],
                                 frame_length_16)
    lpc_res = [0.0] * FRAME_LEN
    gain_tab = gains_v if params["voiced"] else gains_uv
    for pos in range(FRAME_LEN):
        if pulses[pos] != 0:
            sf = pos // subfr_len
            lpc_res[pos] = pulses[pos] * \
                gain_tab[params["fcbg_idx"][sf]]
    lags_per_subfr = subfr_len // LAG_SUBFRLEN
    ybuf = list(state["lpc_synth_mem"]) + [0.0] * FRAME_LEN
    for sf in range(subframes):
        base = sf * subfr_len
        first = base // LAG_SUBFRLEN
        state, seg = celp_decode(
            state, cb_hr, cb_lr, params["voiced"],
            params["acbg_idx"][sf],
            params["block_lags"][first:first + lags_per_subfr],
            lags_per_subfr, subfr_len, low_rate, norm_br,
            lpc_res[base:base + subfr_len])
        lpc_res[base:base + subfr_len] = seg
        nrgres = decode_resnrg(params["nrgres_dbq_q14"][sf],
                               subfr_len)
        if not params["voiced"]:
            state["prev_nrgres"] = nrgres
        noise, state["noise"] = celp_gen_noise(
            state["noise"], lpc_res[base:base + subfr_len],
            subfr_len, params["voiced"],
            params["sf_pulses"][sf], nrgres,
            params["fcbg_idx"][sf], lsfs[sf], norm_br, gains_uv)
        for i in range(subfr_len):
            lpc_res[base + i] += noise[i]
        if low_rate and params["voiced"]:
            for i in range(base, base + subfr_len):
                x = lpc_res[i]
                lpc_res[i] = LR_TILT[0] * x + \
                    LR_TILT[1] * state["lr_tilt"]
                state["lr_tilt"] = x
        else:
            state["lr_tilt"] = lpc_res[base + subfr_len - 1]
        ybuf = filt_ar16(lpc_res[base:base + subfr_len], a[sf],
                         ybuf, ORDER + base, subfr_len)
    out = ybuf[ORDER:]
    state["lpc_synth_mem"] = ybuf[ORDER + FRAME_LEN - ORDER:]
    if params["voiced"]:
        sl = sum(params["block_lags"])
        sll = sum(v * v for v in params["block_lags"])
        lag = sll / sl if sl > 0 else 0.0
    else:
        lag = 0.0
    out = hp_postfilter(state["hp"], out, FRAME_LEN, lag)
    return state, out
