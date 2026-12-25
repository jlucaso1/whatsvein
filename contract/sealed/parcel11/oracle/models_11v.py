"""Independent models for parcel 11 slice 11v: MLow
perceptual model.

Written from the oracle file smpl_perc.rs at the pin, read
not executed. Float paths ride in f64 where the oracle
uses f32, with the oracle constants carried at f32
precision. Pulse budgets and indices are exact; float
outputs seal under the named tolerance PERC_TOL.
"""
from __future__ import annotations

import math
import struct

PIN = "162a04aa152007cdb9f7fe817dfd8aa6381cc9d2"
CASES: list[dict] = []

PERC_TOL = 1e-9
PERCW_NFFT = 576
MAX_L_RESP = 33
PERC_RESP_LEN = 32


def f32(x: float) -> float:
    return struct.unpack("<f", struct.pack("<f", x))[0]


SMPL_PI = f32(3.1415926535897)
PERCW_FS_KHZ = 16.0
PERC_MASK_SMTH = f32(0.1158)
PERC_MEL_FC_HZ = 320.0
WINNEXT_WB_LEN = 32
WINNEXT_WB_LONG_LEN = 64
WIN3_SHORT_LEN = 32
WIN3_LONG_LEN = 64
WINPREV_PERC_LEN = 192
PERC_WIN1_10MS_LEN = 192
PERC_WIN1_20MS_LEN = 352
MAX_SF_LEN = 160
PERC_REG = f32(1e-3)
PERC_EMPH_V = [f32(-0.72), f32(-0.77)]
PERC_EMPH_UV = [f32(-0.55), f32(-0.6)]
MAX_PULSES_PER_SF = 40
RATE_CONT_SCALE = 26.0
SMPL_E = f32(2.7182818284590)
MAX_PULSES_PER_FRAME = [[80, 160, 160], [16, 32, 32]]
RATE_CONTROL_THRS = [[7500, 10000], [4500, 5750],
                     [4000, 5000], [4000, 4750]]
# [framelenidx * 2 + lowrate_idx][8], f32 precision.
RATE_CONTROL_MODEL = [
    [5.166876792907715, -8.98169994354248, 0.07280811667442322, 0.13011963665485382, -0.015976805239915848, 1.760146975517273, -3.816119432449341, 0.30386292934417725],
    [-71.7123031616211, 14.197572708129883, -0.9863629937171936, 0.03212489187717438, -0.00035384116927161813, 1.8037052754160676e-11, 10.0, 1.245466709136963],
    [32.5371208190918, -41.270233154296875, 10.490270614624023, -1.1021212339401245, 0.03848319128155708, 3.4053268432617188, -5.102658271789551, 0.21419352293014526],
    [-177.1048583984375, 43.952327728271484, -3.7049734592437744, 0.1423977166414261, -0.0019199639791622758, 7.953695785545278e-06, 5.2203168869018555, 0.643536388874054],
    [-79.26631927490234, 45.00981903076172, -10.063311576843262, 1.231153130531311, -0.06023558974266052, 0.05920478701591492, 3.033961534500122, 1.0111383199691772],
    [-122.04862213134766, 31.62096405029297, -2.613237142562866, 0.1005043312907219, -0.0013233008794486523, 2.148594404616233e-07, 1.9077790975570679, 0.7059420347213745],
    [-182.64254760742188, 122.90780639648438, -31.30879020690918, 3.7850563526153564, -0.1750480681657791, 0.05399618297815323, 3.009451150894165, 1.12433660030365],
    [-132.45654296875, 34.361297607421875, -2.795654535293579, 0.10428149253129959, -0.0013226679293438792, 2.6787474780576304e-06, 6.994020938873291, 0.7551243901252747],
]


def add(kind: str, desc: str, **kw) -> None:
    CASES.append({"kind": kind, "desc": desc, **kw})


def rust_round(x: float) -> int:
    if x >= 0:
        return math.floor(x + 0.5)
    return math.ceil(x - 0.5)


# Leaf helpers.

def nrg(x):
    total = 0.0
    for v in x:
        total += v * v
    return total


def mul_vec(inp, win, length):
    return [win[i] * inp[i] for i in range(length)]


def scale_vec(x, length, g):
    return [x[i] * g for i in range(length)]


def add_scale_vec(x0, x1, length, g):
    return [x0[i] + g * x1[i] for i in range(length)]


def sigmoid(x):
    if x > 80.0:
        return 1.0
    if x < -80.0:
        return 0.0
    return 1.0 / (1.0 + math.exp(-x))


def filt_ma2(x, n, coef, state):
    y = [0.0] * n
    if coef[0] == 1.0:
        for i in range(n - 1):
            y[1 + i] = x[1 + i] + coef[1] * x[i]
    else:
        for i in range(n):
            y[i] = x[i] * coef[0]
        for i in range(n - 1):
            y[1 + i] += coef[1] * x[i]
    for i in range(n - 2):
        y[2 + i] += coef[2] * x[i]
    y[0] = coef[0] * x[0] + coef[1] * state[0] \
        + coef[2] * state[1]
    y[1] += coef[2] * state[0]
    return y


def ac2rc_dbl(corr, order, reg):
    c0 = [0.0] * MAX_L_RESP
    c1 = [0.0] * MAX_L_RESP
    for i in range(order + 1):
        c0[i] = corr[i]
    c0[0] *= 1.0 + reg
    for i in range(order + 1):
        c1[i] = c0[i]
    rc = [0.0] * order
    for k in range(order):
        if c0[k + 1] > c1[0]:
            rc[k] = -1.0
            break
        if c0[k + 1] < -c1[0]:
            rc[k] = 1.0
            break
        if c1[0] == 0.0:
            break
        rc_tmp = -c0[k + 1] / c1[0]
        rc[k] = rc_tmp
        for n in range(order - k):
            ctmp1 = c0[n + k + 1]
            ctmp2 = c1[n]
            c0[n + k + 1] = ctmp1 + ctmp2 * rc_tmp
            c1[n] = ctmp2 + ctmp1 * rc_tmp
    return rc


def ac2rc(corr, order, reg):
    return ac2rc_dbl(list(corr[:order + 1]), order, reg)


def rc2a(rc, order):
    a = [0.0] * (order + 1)
    a[0] = 1.0
    for k in range(order):
        rc_tmp = rc[k]
        for n in range((k + 1) // 2):
            tmp1 = a[n + 1]
            tmp2 = a[k - n]
            a[n + 1] = tmp1 + tmp2 * rc_tmp
            a[k - n] = tmp2 + tmp1 * rc_tmp
        a[k + 1] = rc_tmp
    return a


# Mixed-radix FFT. Complex values are (re, im) tuples.

def cpx_add(a, b):
    return (a[0] + b[0], a[1] + b[1])


def cpx_mul(a, b):
    return (a[0] * b[0] - a[1] * b[1],
            a[0] * b[1] + a[1] * b[0])


def smallest_factor(n):
    if n % 2 == 0:
        return 2
    p = 3
    while p * p <= n:
        if n % p == 0:
            return p
        p += 2
    return n


def combine_twiddle(n, k, q, sign):
    ang = sign * 2.0 * SMPL_PI * k * q / n
    return (math.cos(ang), math.sin(ang))


def base_twiddle(n, k, j, sign):
    ang_k = sign * 2.0 * SMPL_PI * k / n
    ang = ang_k * j
    return (math.cos(ang), math.sin(ang))


def fft_twiddles_new(top, sign):
    levels = []
    n = top
    base_n, base = 1, []
    while n > 1:
        p = smallest_factor(n)
        if p == n:
            base_n = n
            base = [base_twiddle(n, k, j, sign)
                    for k in range(n) for j in range(n)]
            break
        tw = [combine_twiddle(n, k, q, sign)
              for k in range(n) for q in range(p)]
        levels.append({"n": n, "p": p, "m": n // p, "tw": tw})
        n //= p
    return {"levels": levels, "base_n": base_n, "base": base}


def fft_arena_len(n):
    if n <= 1:
        return 0
    p = smallest_factor(n)
    if p == n:
        return 0
    return n + fft_arena_len(n // p)


def fft_rec(x, off, stride, depth, tw):
    if depth >= len(tw["levels"]):
        n = tw["base_n"]
        if n <= 1:
            return [x[off]]
        out = []
        for k in range(n):
            acc = (0.0, 0.0)
            for j in range(n):
                acc = cpx_add(acc, cpx_mul(
                    x[off + j * stride], tw["base"][k * n + j]))
            out.append(acc)
        return out
    lvl = tw["levels"][depth]
    n, p, m = lvl["n"], lvl["p"], lvl["m"]
    sub = []
    for q in range(p):
        sub.extend(fft_rec(x, off + q * stride, stride * p,
                           depth + 1, tw))
    out = []
    for k in range(n):
        kmod = k % m
        acc = (0.0, 0.0)
        for q in range(p):
            acc = cpx_add(acc, cpx_mul(
                sub[q * m + kmod], lvl["tw"][k * p + q]))
        out.append(acc)
    return out


def cfft(inp, tw):
    return fft_rec(list(inp), 0, 1, 0, tw)


def fft_scratch_new(n):
    m = n // 2
    return {
        "wn": [combine_twiddle(n, k, 1, -1.0)
               for k in range(m)],
        "tw_fwd": fft_twiddles_new(m, -1.0),
        "tw_bwd": fft_twiddles_new(m, 1.0),
        "arena_len": fft_arena_len(m),
        "z": [(0.0, 0.0)] * m,
        "zt": [(0.0, 0.0)] * m,
    }


def ref_scratch_new(n):
    return {
        "arena_len": fft_arena_len(n),
        "tw_fwd": fft_twiddles_new(n, -1.0),
        "tw_bwd": fft_twiddles_new(n, 1.0),
    }


def rfft_forward_sc(time, sc):
    n = len(time)
    m = n // 2
    z = [(time[2 * j], time[2 * j + 1]) for j in range(m)]
    zt = fft_rec(z, 0, 1, 0, sc["tw_fwd"])
    sc["z"], sc["zt"] = z, zt
    f = [0.0] * n
    z0 = zt[0]
    f[0] = z0[0] + z0[1]
    f[1] = z0[0] - z0[1]
    for k in range(1, m):
        a, b = zt[k], zt[m - k]
        e_re = 0.5 * (a[0] + b[0])
        e_im = 0.5 * (a[1] - b[1])
        o_re = 0.5 * (a[1] + b[1])
        o_im = 0.5 * (b[0] - a[0])
        w = sc["wn"][k]
        f[2 * k] = e_re + (o_re * w[0] - o_im * w[1])
        f[2 * k + 1] = e_im + (o_re * w[1] + o_im * w[0])
    return f


def rfft_backward_sc(f, sc):
    n = len(f)
    m = n // 2
    z = [(0.0, 0.0)] * m
    z[0] = (0.5 * (f[0] + f[1]), 0.5 * (f[0] - f[1]))
    for k in range(1, m):
        a_re, a_im = f[2 * k], f[2 * k + 1]
        c_re, c_im = f[2 * (m - k)], -f[2 * (m - k) + 1]
        e_re = 0.5 * (a_re + c_re)
        e_im = 0.5 * (a_im + c_im)
        d_re = 0.5 * (a_re - c_re)
        d_im = 0.5 * (a_im - c_im)
        w = sc["wn"][k]
        o_re = d_re * w[0] + d_im * w[1]
        o_im = d_im * w[0] - d_re * w[1]
        z[k] = (e_re - o_im, e_im + o_re)
    zt = fft_rec(z, 0, 1, 0, sc["tw_bwd"])
    sc["z"], sc["zt"] = z, zt
    time = [0.0] * n
    for j in range(m):
        time[2 * j] = 2.0 * zt[j][0]
        time[2 * j + 1] = 2.0 * zt[j][1]
    return time


def rfft_forward(time):
    return rfft_forward_sc(time, fft_scratch_new(len(time)))


def rfft_backward(f):
    return rfft_backward_sc(f, fft_scratch_new(len(f)))


def rfft_forward_ref_sc(time, sc):
    n = len(time)
    spec = cfft([(v, 0.0) for v in time], sc["tw_fwd"])
    f = [0.0] * n
    f[0] = spec[0][0]
    f[1] = spec[n // 2][0]
    for i in range(1, n // 2):
        f[2 * i] = spec[i][0]
        f[2 * i + 1] = spec[i][1]
    return f


def rfft_backward_ref_sc(f, sc):
    n = len(f)
    spec = [(0.0, 0.0)] * n
    spec[0] = (f[0], 0.0)
    spec[n // 2] = (f[1], 0.0)
    for i in range(1, n // 2):
        spec[i] = (f[2 * i], f[2 * i + 1])
        spec[n - i] = (f[2 * i], -f[2 * i + 1])
    tout = cfft(spec, sc["tw_bwd"])
    return [tout[i][0] for i in range(n)]


# Perceptual model.

def gen_sin_win(n):
    return [math.sin((i + 1.0) / (n + 1.0) * SMPL_PI / 2.0)
            for i in range(n)]


def gen_cos_win(n):
    return [math.cos((i + 1.0) / (n + 1.0) * SMPL_PI / 2.0)
            for i in range(n)]


def perc_windows_new():
    return {
        "perc_win1_10ms": gen_sin_win(PERC_WIN1_10MS_LEN),
        "perc_win1_20ms": gen_sin_win(PERC_WIN1_20MS_LEN),
        "win3_short": gen_cos_win(WIN3_SHORT_LEN),
        "win3_long": gen_cos_win(WIN3_LONG_LEN),
    }


def window_perc(win, inp, length, frame_ms, use_long_win):
    if frame_ms == 10:
        win1len, win1 = PERC_WIN1_10MS_LEN, \
            win["perc_win1_10ms"]
    else:
        win1len, win1 = PERC_WIN1_20MS_LEN, \
            win["perc_win1_20ms"]
    if use_long_win:
        win3len, win3 = WIN3_LONG_LEN, win["win3_long"]
    else:
        win3len, win3 = WIN3_SHORT_LEN, win["win3_short"]
    out = [0.0] * length
    for i in range(win1len):
        out[i] = win1[i] * inp[i]
    mid = length - win1len - WIN3_LONG_LEN
    for i in range(mid):
        out[win1len + i] = inp[win1len + i]
    tail = length - WIN3_LONG_LEN
    for i in range(win3len):
        out[tail + i] = win3[i] * inp[tail + i]
    if not use_long_win:
        for i in range(tail + WIN3_SHORT_LEN, length):
            out[i] = 0.0
    return out


def smth_filt(f, smthcoef):
    f = list(f)
    half = PERCW_NFFT // 2
    f2smth = f[0]
    for i in range(1, half):
        f2new = f[2 * i]
        f2smth = f2new + smthcoef[i] * (f2smth - f2new)
        f[2 * i] = f2smth
    f[1] = f[1] + smthcoef[half] * (f2smth - f[1])
    f2smth = f[1]
    i = half - 1
    while i > 0:
        f2new = f[2 * i]
        f2smth = f2new + smthcoef[i] * (f2smth - f2new)
        f[2 * i] = f2smth
        i -= 1
    f[0] = f[0] + smthcoef[0] * (f2smth - f[0])
    return f


def perc_model_state_new():
    fs_step = (PERCW_FS_KHZ * 1000.0) / PERCW_NFFT
    smthcoef = []
    for i in range(PERCW_NFFT // 2 + 1):
        width = PERC_MASK_SMTH * (fs_step * i
                                  + PERC_MEL_FC_HZ) / fs_step
        smthcoef.append(width / (width + 1.0))
    return {
        "buf": [0.0] * PERCW_NFFT,
        "smthcoef": smthcoef,
        "windows": perc_windows_new(),
        "fft": fft_scratch_new(PERCW_NFFT),
        "buf_win": [0.0] * PERCW_NFFT,
        "f": [0.0] * PERCW_NFFT,
    }


def perc_model(state, xsubfr, xsubfr_len, frame_ms,
               is_last_subfr, len_r):
    src_off = xsubfr_len - (WINNEXT_WB_LONG_LEN
                            - WINNEXT_WB_LEN)
    keep = PERCW_NFFT - xsubfr_len
    buf = list(state["buf"])
    segment = buf[src_off:src_off + keep]
    buf[:keep] = segment
    buf[keep:keep + xsubfr_len] = xsubfr[:xsubfr_len]
    state["buf"] = buf
    winlen = WINPREV_PERC_LEN + frame_ms * 16 + WIN3_LONG_LEN
    skip = PERCW_NFFT - winlen
    buf_win = [0.0] * PERCW_NFFT
    windowed = window_perc(state["windows"], buf[skip:],
                           winlen, frame_ms,
                           is_last_subfr == 0)
    buf_win[skip:skip + winlen] = windowed
    state["buf_win"] = buf_win
    f = rfft_forward_sc(buf_win, state["fft"])
    f[0] = f[0] * f[0]
    f[1] = f[1] * f[1]
    for i in range(1, PERCW_NFFT // 2):
        f[2 * i] = f[2 * i] * f[2 * i] \
            + f[2 * i + 1] * f[2 * i + 1]
        f[2 * i + 1] = 0.0
    f = smth_filt(f, state["smthcoef"])
    state["f"] = f
    back = rfft_backward_sc(f, state["fft"])
    state["buf_win"] = back
    return scale_vec(back, len_r, 1.0 / PERCW_NFFT)


def perc_ac2a_into(r, len_r, perc_emph, perc_resp_len, reg,
                   a):
    b = [perc_emph, 1.0 + perc_emph * perc_emph, perc_emph]
    state = [r[0], r[1]]
    r_ = filt_ma2(r[1:], perc_resp_len, b, state)
    rc = ac2rc(r_, perc_resp_len - 1, reg)
    coeffs = rc2a(rc, perc_resp_len - 1)
    for i in range(perc_resp_len):
        a[i] = coeffs[i]
    return a


def perc_ac2a(r, len_r, perc_emph, perc_resp_len, reg):
    a = [0.0] * perc_resp_len
    return perc_ac2a_into(r, len_r, perc_emph, perc_resp_len,
                          reg, a)


# Bitrate controller.

def bitrate2pulses(rate_kbps, coeff):
    return coeff[0] \
        + coeff[1] * rate_kbps \
        + coeff[2] * rate_kbps * rate_kbps \
        + coeff[3] * math.pow(rate_kbps, 3.0) \
        + coeff[4] * math.pow(rate_kbps, 4.0) \
        + coeff[5] * math.pow(
            SMPL_E, (rate_kbps - coeff[6]) * coeff[7])


def bitrate2pulses_hr_fec(rate_kbps, coeff,
                          one_pulse_rate_bps):
    thres = 9.0
    if rate_kbps >= thres:
        return bitrate2pulses(rate_kbps, coeff)
    if one_pulse_rate_bps >= thres * 1000.0:
        return 1.0
    pulses_thres = bitrate2pulses(thres, coeff)
    sc = (thres - rate_kbps) \
        / (thres - one_pulse_rate_bps / 1000.0)
    return pulses_thres - sc * (pulses_thres - 1.0)


def controller_new():
    return {
        "prev_voiced": 0,
        "rate_cont_wnrg_smth": 0.0,
        "rate_cont_bitrate_scale": [0.0, 0.0],
        "bitrate_delta_smth": [0.0, 0.0],
        "rate_cont_bitrate": [0.0, 0.0],
        "adjustment_factor": [1.0, 1.0],
    }


def controller_control(state, enc, dtx_sid_frame,
                       coded_as_active_voice, sp_act_prob,
                       nonflatness, voicing_strength, voiced,
                       wnrg, wnrg_next, low_rate, framelen,
                       subfrlen):
    bwe_bitrate = 0
    if enc["internal_sample_rate"] > 16000:
        bwe_bitrate += 450 if low_rate != 0 else 750
        bwe_bitrate += 450 if enc["payload_size_ms"] == 10 \
            else 0
    state["rate_cont_wnrg_smth"] += f32(0.6) * (
        wnrg - state["rate_cont_wnrg_smth"])
    if enc["payload_size_ms"] == 10:
        framelen_idx = 0
    elif enc["payload_size_ms"] == 20:
        framelen_idx = 1
    elif enc["payload_size_ms"] == 60:
        framelen_idx = 2
    else:
        framelen_idx = 3
    max_pulses_per_subfr = [0, 0]
    subfr_importance = [0.0, 0.0]
    start_r = 1 if ((0 + (1 if enc["fec_bit_rate"] == 0
                          else 0)) != 0
                    or enc["fec_bit_rate"]
                    == enc["main_bit_rate"]) else 0
    lr_idx = 0 if low_rate != 0 else 1
    for r in range(start_r, 2):
        bit_rate = float(enc["fec_bit_rate"] if r == 0
                         else enc["main_bit_rate"])
        bit_rate = min(bit_rate, 30000.0)
        rate_kbps = (bit_rate - bwe_bitrate) / 1000.0
        if low_rate == 0:
            rate_kbps *= {
                1: f32(0.9900990), 2: f32(0.9900990),
                3: f32(1.0101010), 4: f32(1.0101010),
            }.get(enc["complexity"], 1.0)
        thrs = float(RATE_CONTROL_THRS[framelen_idx][lr_idx])
        if bit_rate - bwe_bitrate < thrs:
            pulses_target = 1.0
        else:
            coeff = RATE_CONTROL_MODEL[framelen_idx * 2
                                       + lr_idx]
            if r == 0 and low_rate == 0 \
                    and enc["use_fec_rate_compensation"] != 0:
                pulses_target = max(bitrate2pulses_hr_fec(
                    rate_kbps, coeff, thrs), 1.0)
            else:
                pulses_target = max(
                    bitrate2pulses(rate_kbps, coeff), 1.0)
        rel_pulserate = pulses_target / 16.0 \
            * (320.0 / framelen)
        rel_log = math.log(rel_pulserate)
        if state["rate_cont_bitrate"][r] != bit_rate:
            state["rate_cont_bitrate_scale"][r] = \
                RATE_CONT_SCALE * rel_pulserate * (
                    1.0 + f32(0.4) * rel_log * rel_log)
            state["rate_cont_bitrate"][r] = bit_rate
        numsubfrs = framelen // subfrlen
        mpps = 1 + rust_round(
            pulses_target * (1.0 + 0.5) / numsubfrs)
        if enc["use_dtx"] != 0 and dtx_sid_frame != 0:
            mpps = 0
        else:
            mpps = rust_round(mpps * (0.5 + 0.5 * math.sqrt(
                sp_act_prob + f32(1e-12))))
            if coded_as_active_voice == 0:
                frame_type = 0
            elif voiced == 1:
                frame_type = 2
            else:
                frame_type = 1
            max_pulses = MAX_PULSES_PER_FRAME[low_rate][
                frame_type] * framelen // 320
            mpps = min(mpps, max_pulses // numsubfrs)
        max_pulses_per_subfr[r] = mpps
        imp = (wnrg + f32(0.01) * wnrg_next) / (
            state["rate_cont_wnrg_smth"]
            + f32(0.02) * wnrg_next + f32(1e-12))
        if voiced != 0:
            if bit_rate <= 9000.0:
                imp = math.sqrt(imp + f32(1e-12))
        else:
            imp *= f32(0.9) + f32(0.3) * sigmoid(
                nonflatness - 2.0)
            imp *= f32(0.8)
        if voiced != state["prev_voiced"]:
            imp *= f32(1.1)
        imp *= f32(0.9) + f32(0.3) * 1.0 / (
            1.0 + 25.0 * voicing_strength
            * voicing_strength)
        imp_factor = enc["sub_frame_importance_factor"]
        if imp_factor <= 1.0:
            imp *= (1.0 - imp_factor) + imp_factor \
                * math.sqrt(sp_act_prob + f32(1e-12))
        elif imp_factor <= 2.0:
            imp_factor -= 1.0
            imp *= (1.0 - imp_factor) \
                + imp_factor * sp_act_prob
        else:
            imp_factor -= 2.0
            imp *= (1.0 - imp_factor) + imp_factor \
                * sp_act_prob * sp_act_prob
        imp *= state["adjustment_factor"][r] \
            * state["rate_cont_bitrate_scale"][r]
        subfr_importance[r] = imp
        state["prev_voiced"] = voiced
    return max_pulses_per_subfr, subfr_importance


def synthetic_signal(n, period):
    out = []
    for i in range(n):
        phase = i % period
        a = ((phase * 29) % 89) - 44
        b = ((i * 13) % 31) - 15
        out.append(a / 44.0 + 0.3 * b / 15.0)
    return out


def synthetic_corr(n):
    return [0.8 ** i for i in range(n)]
