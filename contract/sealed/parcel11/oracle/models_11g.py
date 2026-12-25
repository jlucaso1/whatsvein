#!/usr/bin/env python3
"""Independent models for parcel 11 slice 11g.

Transcribed from the oracle pin (smpl_nrgres.rs,
smpl_signal_mode.rs, smpl_gennoise.rs) without reading the
candidate. Float paths use Python f64 where the oracle uses
f32; integer and index outputs are exact.
"""
from __future__ import annotations

import math

PIN = "162a04aa152007cdb9f7fe817dfd8aa6381cc9d2"
CASES: list[dict] = []


def add(kind: str, desc: str, **kw) -> None:
    CASES.append({"kind": kind, "desc": desc, **kw})


RES_NRG_BIAS = 3.1622776e-9
RES_NRG_MIN_DB = -85.0
RES_NRG_MAX_DB = 0.0
NRG_STEP_DB_Q14_4 = 16686
SHAPE_CB_N_4 = 98
SHAPE_CB_4_Q10 = [
    -2515, -2238, 2632, 2121, 790, 3973, -2872, -1891,
    -533, 2847, 1453, -3767, -6174, -402, 2668, 3908,
    -1623, -1458, 153, 2928, -1254, 3197, -476, -1467,
    1803, -1086, 270, -987, 1952, -66, -1257, -629,
    161, 19, -85, -96, 4833, 3147, -105, -7875,
    -1320, 1377, -1156, 1099, 3398, -2247, 1485, -2637,
    -3031, 2756, 1841, -1566, -1487, 2202, -2668, 1954,
    5518, -5344, 522, -696, 8400, -3123, -6235, 958,
    5152, -2444, -2811, 102, 2513, -82, 1181, -3612,
    -561, -197, -1074, 1832, -294, -1250, -1839, 3383,
    5126, 522, -782, -4866, -7760, -5178, -1840, 14779,
    -1119, 6007, -1489, -3399, -4567, -2543, 1855, 5255,
    53, -1626, 67, 1506, -12256, -7706, -1982, 21943,
    3549, -969, -1096, -1484, -10824, 2981, 2204, 5639,
    -229, 1106, 945, -1821, -9237, 10157, 1616, -2537,
    4916, -199, -2177, -2540, 6673, 984, -3355, -4302,
    -7130, -4677, 8925, 2882, 445, 2762, -348, -2859,
    -196, -1859, 1761, 294, 2725, -2093, -966, 334,
    -3908, -308, 3675, 541, 735, 890, -2516, 891,
    504, 1631, -1157, -977, -17817, 2119, 7104, 8594,
    -2056, 1897, -198, 356, 292, -4544, -287, 4538,
    -1455, -304, 603, 1156, -18259, -12643, 15247, 15655,
    4177, 1778, -1815, -4140, 1425, 576, -294, -1707,
    -1301, 5132, 2838, -6669, -4727, -3148, -905, 8781,
    -650, 152, -4654, 5152, 13746, 2320, -6259, -9807,
    -1356, 396, 3789, -2829, 2337, 1947, -29, -4256,
    6033, 820, -5730, -1123, -1795, 1091, 1080, -377,
    2208, -1921, -3314, 3027, 9688, 5218, -3754, -11152,
    3814, -3941, -6183, 6310, -1017, -2391, 4393, -984,
    10944, -1182, -5011, -4751, -4640, 7201, -218, -2343,
    -1278, 4720, -4212, 770, 2777, 1333, -5944, 1833,
    -16066, 8107, 5165, 2795, 2530, -5020, 6073, -3582,
    -2111, -7534, 4575, 5070, -8702, -3762, 4050, 8414,
    1335, -997, -1567, 1229, 9348, 1534, -3959, -6922,
    2440, 1153, -2175, -1418, -2715, -4538, -4478, 11730,
    569, -885, 2032, -1716, 3529, -91, -3218, -219,
    2157, -4121, 191, 1772, -2123, -1968, -1355, 5446,
    1475, -354, 3651, -4772, 1654, -3521, 2726, -859,
    2393, 6820, -2958, -6255, -3861, 1365, 1177, 1319,
    7614, -1638, -2789, -3187, -3628, -2635, 6902, -639,
    1925, 2295, -1451, -2769, -3683, 4517, -981, 147,
    -1260, -529, 2339, -550, 3013, 639, -1050, -2602,
    3651, 1959, -3218, -2391, 6267, 3124, -2926, -6464,
    -8180, 3900, 4191, 89, -3372, -611, 1042, 2941,
    -2510, 856, -925, 2579, -11667, -8436, 10605, 9498,
    6427, -2733, 1887, -5581, 1581, -1722, -328, 469,
    2011, 1989, -3606, -394, -1014, 2197, -1200, 17,
    1544, -2555, 765, 247, 1188, -183, 1966, -2972,
    -6057, 3480, -2284, 4860, -25659, 8466, 8891, 8303,
]

VUV_WEIGHTS = [1.0, 0.5, 0.5, 0.7, 0.3]
VUV_BIAS = -0.13
VUV_HYST = 0.05
TRANSITION_IX = 85
HARMONICITY_UNDEF = -10000.0
F_LEN = 257

MAX_SF_LEN = 160
PI = 3.1415926535897
DEC_NOISE_V_GAIN = 0.35
DEC_NOISE_UV_GAIN = 0.8
DEC_NOISE_UV_FCORNER = 800.0
ENV_SMTH_V = 0.95
ENV_SMTH_UV = 0.995
ENV_SMTH_UV_V = 0.99


def _round_half_away(x: float) -> int:
    return math.floor(x + 0.5) if x >= 0 else math.ceil(x - 0.5)


def dbq_from_indices(frame_qi: int, shape_qi: int) -> list[int]:
    frame_dbq = frame_qi * NRG_STEP_DB_Q14_4 + int(RES_NRG_MIN_DB) * 16384
    return [frame_dbq + SHAPE_CB_4_Q10[shape_qi * 4 + sf] * 16
            for sf in range(4)]


def quant_nrg_res_4(nrgres: list[float]) -> dict:
    db = []
    frame_db = 0.0
    for i in range(4):
        v = min(10.0 * math.log10(nrgres[i] + RES_NRG_BIAS),
                RES_NRG_MAX_DB)
        db.append(v)
        frame_db += v
    frame_db /= 4.0
    sc_q14 = 1.0 / 16384.0
    frame_qi = _round_half_away(
        (frame_db - RES_NRG_MIN_DB) / (sc_q14 * NRG_STEP_DB_Q14_4))
    frame_dbq_q14 = frame_qi * NRG_STEP_DB_Q14_4 \
        + int(RES_NRG_MIN_DB) * 16384
    db = [v - frame_dbq_q14 * sc_q14 for v in db]
    sc_q10 = 1.0 / 1024.0
    best_rd = 1e30
    qi = 0
    for n in range(SHAPE_CB_N_4):
        rd = 0.0
        for i in range(4):
            d = db[i] - SHAPE_CB_4_Q10[n * 4 + i] * sc_q10
            rd += d * d
        if rd < best_rd:
            qi = n
            best_rd = rd
    return {"frame_qi": frame_qi, "shape_qi": qi,
            "dbq_q14": dbq_from_indices(frame_qi, qi)}


def sigmoid(x: float) -> float:
    if x > 80.0:
        return 1.0
    if x < -80.0:
        return 0.0
    return 1.0 / (1.0 + math.exp(-x))


def inv_sigmoid(x: float) -> float:
    return -math.log(1.0 / x - 1.0)


def dot_prod(a, b, l: int) -> float:
    s = 0.0
    for i in range(l):
        s += a[i] * b[i]
    return s


def sum_vec(x, l: int) -> float:
    s = 0.0
    for i in range(l):
        s += x[i]
    return s


def _recompute_harmonicity(harm_hz, inv_step, f2w) -> float:
    harm_width = harm_hz * inv_step
    harm_strength = 0.1
    if harm_width > 1.97:
        mags = [0.0] * 9
        for num_harm in range(9):
            ix_start = 0.5 * num_harm * harm_width
            ix_end = ix_start + harm_width
            idx_start = math.ceil(ix_start)
            idx_end = math.floor(ix_end)
            weights_len = max(idx_end - idx_start + 1, 0)
            weights = [0.0] * 20
            inv_w = 1.0 / harm_width
            for i in range(weights_len):
                tmp = (idx_start - ix_start + i) * inv_w
                tmp -= tmp * tmp
                weights[i] = tmp * tmp
            base = min(max(idx_start, 0), len(f2w))
            avail = min(len(f2w) - base, weights_len)
            dot = 0.0
            for i in range(avail):
                dot += f2w[base + i] * weights[i]
            nrg = dot / sum_vec(weights, weights_len)
            mags[num_harm] = math.sqrt(nrg + 1e-30)
        ratios = []
        mag_weights = []
        for num_harm in range(4):
            peak = (1.0 * mags[2 * num_harm]
                    + 10.0 * mags[2 * num_harm + 1]
                    + 1.0 * mags[2 * num_harm + 2])
            valley = (5.0 * mags[2 * num_harm]
                      + 2.0 * mags[2 * num_harm + 1]
                      + 5.0 * mags[2 * num_harm + 2])
            ratios.append(math.log(peak / valley))
            mag_weights.append(math.sqrt(peak + valley + 1e-30))
        harm_strength = dot_prod(mag_weights, ratios, 4) \
            / sum_vec(mag_weights, 4)
    return harm_strength


def spectral_harmonicity(avg_lag, f2w, cache, reset):
    cache = list(cache)
    if reset:
        cache = [HARMONICITY_UNDEF] * len(cache)
    inv_step = 2.0 * (F_LEN - 1) / 16000.0
    harm_hz = 16000.0 / avg_lag
    harm_ix = _round_half_away(harm_hz * 2.0 * inv_step)
    if harm_ix >= len(cache):
        return _recompute_harmonicity(harm_hz, inv_step, f2w), cache
    if cache[harm_ix] > HARMONICITY_UNDEF:
        return cache[harm_ix], cache
    hs = _recompute_harmonicity(harm_hz, inv_step, f2w)
    cache[harm_ix] = hs
    return hs, cache


def build_f2w(f2):
    out = [0.0] * F_LEN
    for i in range(2, F_LEN):
        out[i] = f2[i] * (i + 3)
    return out


def harm_strength_at(avg_lag, f2w):
    return spectral_harmonicity(avg_lag, f2w, [0.0] * 50, True)[0]


def signal_mode(pitchcorr, lags, avg_lag, harm, f2, sp, vuv,
                bias=VUV_BIAS):
    vuv = dict(vuv)
    corr_strength = inv_sigmoid(
        0.1 + 0.75 * min(max(pitchcorr, 0.0), 1.0))
    vad_strength = 0.04 * (1.0 - 1.04 / (sp + 0.04))
    nrg_lo = 0.0
    for i in range(2, TRANSITION_IX):
        nrg_lo += f2[i] * (i + 3) * (TRANSITION_IX - i)
    nrg_hi = 0.0
    for i in range(TRANSITION_IX, F_LEN):
        nrg_hi += f2[i] * (i + 3) * (i - TRANSITION_IX)
    if vad_strength < -0.1:
        smth = -0.5 * vad_strength
        vuv["nrg_lo_bgn"] += smth * (nrg_lo - vuv["nrg_lo_bgn"])
        vuv["nrg_hi_bgn"] += smth * (nrg_hi - vuv["nrg_hi_bgn"])
    tilt_lin = (max(nrg_lo - vuv["nrg_lo_bgn"], 0.0)
                - max(nrg_hi - vuv["nrg_hi_bgn"], 0.0)) \
        / (nrg_lo + nrg_hi + 1e-9)
    tilt_strength = tilt_lin * tilt_lin * tilt_lin
    lag_strength = -sigmoid(0.25 * (38.0 - avg_lag))
    strength = (VUV_WEIGHTS[0] * corr_strength
                + VUV_WEIGHTS[1] * vad_strength
                + VUV_WEIGHTS[2] * tilt_strength
                + VUV_WEIGHTS[3] * harm
                + VUV_WEIGHTS[4] * lag_strength) \
        / sum_vec(VUV_WEIGHTS, 5) + bias
    if vuv["last_lag_prev"] > 0.0:
        tmp = math.log2(lags[0] / vuv["last_lag_prev"])
        if tmp > 0.0:
            tmp *= 0.5
        vuv["voicing_prev"] /= 0.4 + tmp * tmp
    strength += vuv["voicing_prev"] * VUV_HYST
    vuv["voicing_prev"] = math.tanh(3.0 * strength)
    vuv["last_lag_prev"] = lags[-1]
    return strength, vuv


def w32(v: int) -> int:
    v &= 0xFFFFFFFF
    return v - 0x100000000 if v >= 0x80000000 else v


def smpl_rand(seed: int) -> int:
    return w32(907633515 + ((seed & 0xFFFFFFFF) * 196314165
                            & 0xFFFFFFFF))


def noise_nrg(x) -> float:
    nrg = 0.0
    for v in x:
        nrg += v * v
    return nrg


def noise_sum(x) -> float:
    s = 0.0
    for v in x:
        s += v
    return s


def noise_maximum(x) -> float:
    m = x[0]
    for v in x[1:]:
        if v > m:
            m = v
    return m


def gen_rand_pulses(l: int, seed: int):
    sc = 8.1e-10
    noise = [0.0] * l
    i = 0
    while i + 3 < l:
        seed = smpl_rand(seed)
        s = seed & 0xFFFFFFFF
        noise[i] = sc * seed
        noise[i + 1] = sc * w32(s << 8)
        noise[i + 2] = sc * w32(s << 16)
        noise[i + 3] = sc * w32(s << 24)
        i += 4
    while i < l:
        seed = smpl_rand(seed)
        noise[i] = sc * seed
        i += 1
    return noise, seed


def get_env(exc, length, smth_coef, smth_state):
    smth_coef = smth_coef * smth_coef
    state = smth_state + 1e-8
    state = state * state
    gain_coef = 1.0 - smth_coef
    smth_coef2 = smth_coef * smth_coef
    gain_smth_coef = gain_coef * smth_coef
    env = [0.0] * length
    i = 0
    while i + 3 < length:
        tmp0 = exc[i] * exc[i] + exc[i + 1] * exc[i + 1]
        tmp1 = exc[i + 2] * exc[i + 2] + exc[i + 3] * exc[i + 3]
        y1 = gain_coef * tmp1 + gain_smth_coef * tmp0 \
            + smth_coef2 * state
        y0 = gain_coef * tmp0 + smth_coef * state
        env[i] = math.sqrt(y0)
        env[i + 1] = env[i]
        env[i + 2] = math.sqrt(y1)
        env[i + 3] = env[i + 2]
        state = y1
        i += 4
    return env, env[length - 1]


def get_env0(length, smth_coef, smth_state):
    smth_coef2 = smth_coef * smth_coef
    env = [0.0] * length
    env[0] = (smth_state + 1e-8) * smth_coef
    env[1] = env[0]
    i = 2
    while i + 2 < length:
        env[i + 2] = env[i - 1] * smth_coef2
        env[i + 3] = env[i + 2]
        env[i] = env[i - 1] * smth_coef
        env[i + 1] = env[i]
        i += 4
    env[length - 2] = env[length - 3] * smth_coef
    env[length - 1] = env[length - 2]
    return env, env[length - 1]


def filt_ma1(x, n, coef, state):
    y = [0.0] * n
    if coef[0] == 1.0:
        for k in range(1, n):
            y[k] = x[k] + coef[1] * x[k - 1]
    else:
        for k in range(n):
            y[k] = coef[0] * x[k]
        for k in range(1, n):
            y[k] += coef[1] * x[k - 1]
    y[0] = coef[0] * x[0] + coef[1] * state[0]
    return y, [x[n - 1]]


def filt_ar1(x, n, coef, state):
    ar1 = -coef[1]
    ytmp = state[0]
    y = [0.0] * n
    for nn in range(n):
        ytmp = x[nn] + ytmp * ar1
        y[nn] = ytmp
    return y, [ytmp]


def filt_arma1(x, n, coef_ma, coef_ar, state):
    tmp, ma_state = filt_ma1(x, n, coef_ma, [state[0]])
    y, ar_state = filt_ar1(tmp, n, coef_ar, [state[1]])
    return y, [ma_state[0], ar_state[0]]


def filt_ma2(x, n, coef, state):
    y = [0.0] * n
    if coef[0] == 1.0:
        for i in range(1, n):
            y[i] = x[i] + coef[1] * x[i - 1]
    else:
        for i in range(n):
            y[i] = coef[0] * x[i]
        for i in range(1, n):
            y[i] += coef[1] * x[i - 1]
    for i in range(2, n):
        y[i] += coef[2] * x[i - 2]
    y[0] = coef[0] * x[0] + coef[1] * state[0] + coef[2] * state[1]
    y[1] += coef[2] * state[0]
    return y, [x[n - 1], x[n - 2]]


def spec_fact2(c_in):
    c = list(c_in)
    c[0] += 1e-30
    inv_c0 = 1.0 / c[0]
    r2 = c[2] * inv_c0
    r1 = c[1] / (c[0] * (1.0 + r2))
    for _ in range(2):
        v0 = 1.0 + r1 * r1 + r2 * r2
        v1 = r1 + r1 * r2
        s = -2.0 / v0
        da0 = s * r1
        da1 = s * r2
        s = v0 * inv_c0
        e1 = s * c[1] - v1
        e2 = s * c[2] - r2
        r0 = 2.0 * r1 + v0 * da0
        r3 = 2.0 * r2 + v0 * da1
        rr00 = r0 * r0
        rr01 = r0 * r3
        rr11 = r3 * r3
        rcap1 = 1.0 + r2 + v1 * da0
        r4 = r1 + v1 * da1
        rr00 += rcap1 * rcap1
        rr01 += rcap1 * r4
        rr11 += r4 * r4
        re0 = rcap1 * e1
        re1 = r4 * e1
        r2c = r2 * da0
        r5 = 1.0 + r2 * da1
        rr00 += r2c * r2c
        rr01 += r2c * r5
        rr11 += r5 * r5
        re0 += r2c * e2
        re1 += r5 * e2
        det = rr00 * rr11 - rr01 * rr01
        if det < 1e-4:
            break
        inv = 1.0 / det
        r1 += (rr11 * re0 - rr01 * re1) * inv
        r2 += (-rr01 * re0 + rr00 * re1) * inv
    sc = math.sqrt(c[0] / (1.0 + r1 * r1 + r2 * r2))
    return [sc, sc * r1, sc * r2]


def noise_dct():
    m = [[0.0] * 16 for _ in range(3)]
    sc = 1.0 / math.sqrt(16.0)
    for i in range(16):
        d_omega = (0.5 + i) * PI / 16.0
        omega = 0.0
        for j in range(3):
            m[j][i] = math.cos(omega) * sc
            omega += d_omega
    return m


def matrix_mult_transp_16(c, x, len_x):
    yt = [c[0][i] * x[0] for i in range(16)]
    for j in range(1, len_x):
        for i in range(16):
            yt[i] += c[j][i] * x[j]
    return yt


def matrix_mult(c, x):
    y = [0.0] * 3
    for i in range(3):
        acc = 0.0
        for k in range(16):
            acc += c[i][k] * x[k]
        y[i] = acc
    return y


def normalized_bitrate(num_pulses, frame_length_16):
    pulses_per_20ms = (num_pulses * frame_length_16) / (20.0 * 16.0)
    return sigmoid(1.4 * math.log2(pulses_per_20ms + 1.0) - 6.5)


def decode_resnrg(dbq_q14, fcb_subfrlen):
    exp = 0.1 * (dbq_q14 / 16384.0)
    resnrg = 10.0 ** exp - RES_NRG_BIAS
    if resnrg < 0.0:
        resnrg = 0.0
    return resnrg * fcb_subfrlen


def ng_default():
    return {"env_smth": 0.0, "env_last": 0.0,
            "out_state_uv": [0.0, 0.0], "out_state_v": [0.0, 0.0],
            "corr_smth": [0.0, 0.0, 0.0],
            "shape_state": [0.0, 0.0], "prev_voiced": False,
            "since_unvoiced": 0, "rand_seed": 0}


def add_noise_uv(ng, exc_noise_uv, l, lsf, nrg_ratio, noise):
    ng = {k: (list(v) if isinstance(v, list) else v)
          for k, v in ng.items()}
    exc = list(exc_noise_uv)
    noise = list(noise)
    lsf_hz = 16000.0 * (lsf[0] + lsf[1]) / (4.0 * PI)
    min_corner = lsf_hz * 3.0 * sigmoid(
        0.2 / (lsf[1] - lsf[0] + 1e-30) - 3.0)
    corner = DEC_NOISE_UV_FCORNER * min(0.6 + 0.4 * nrg_ratio, 1.0)
    corner = max(corner, min_corner)
    corner = min(corner, 1500.0)
    coef_tmp = 6.0 * corner / 16000.0
    coef_ma = [(1.0 - 0.5 * coef_tmp) * DEC_NOISE_UV_GAIN,
               -((1.0 - 0.5 * coef_tmp) * DEC_NOISE_UV_GAIN)]
    coef_ar = [1.0, -1.0 + coef_tmp]
    filtered, ng["out_state_uv"] = filt_arma1(
        exc, l, coef_ma, coef_ar, ng["out_state_uv"])
    for i in range(l):
        exc[i] = filtered[i]
        noise[i] += exc[i]
    return noise, exc, ng


def celp_gen_noise(ng, exc_lpc, l, voiced, num_pulses, nrgres,
                   fcbg_idx, lsf, norm_br, fcbgains_uv):
    ng = {k: (list(v) if isinstance(v, list) else v)
          for k, v in ng.items()}
    nrg_ratio = 1.0
    noise_uv = [0.0] * MAX_SF_LEN
    noise_v = [0.0] * MAX_SF_LEN
    noise_v2 = [0.0] * MAX_SF_LEN
    env = [0.0] * MAX_SF_LEN
    if voiced:
        corrs = [0.0] * 3
        for i in range(3):
            acc = 0.0
            for k in range(l - i):
                acc += exc_lpc[k] * exc_lpc[k + i]
            corrs[i] = acc
        corrs[0] += 1e-12
        coef = 0.4 if l == 160 else 0.16
        for i in range(3):
            ng["corr_smth"][i] += coef * (corrs[i]
                                          - ng["corr_smth"][i])
        scale = DEC_NOISE_V_GAIN * DEC_NOISE_V_GAIN * corrs[0] \
            / ng["corr_smth"][0]
        c = [ng["corr_smth"][i] * scale for i in range(3)]
        c[1] *= 2.0
        c[2] *= 2.0
        dct = noise_dct()
        f2 = matrix_mult_transp_16(dct, c, 3)
        m = noise_maximum(f2) * 1.5
        f2_tgt = [m - f2[i] for i in range(16)]
        ctgt = matrix_mult(dct, f2_tgt)
        pulses, ng["rand_seed"] = gen_rand_pulses(l, ng["rand_seed"])
        noise_v[:l] = pulses
        if not ng["prev_voiced"]:
            ng["env_smth"] = ng["env_last"]
        env_out, ng["env_smth"] = get_env(
            exc_lpc, l, ENV_SMTH_V, ng["env_smth"])
        env[:l] = env_out
        for i in range(l):
            noise_v[i] *= env[i]
        inv = 1.0 / (noise_nrg(noise_v[:l]) + 1e-12)
        ctgt = [v * inv for v in ctgt]
        coef_ma = spec_fact2(ctgt)
        shaped, ng["shape_state"] = filt_ma2(
            noise_v, l, coef_ma, ng["shape_state"])
        noise_v2[:l] = shaped
        if not ng["prev_voiced"]:
            uv, ng["rand_seed"] = gen_rand_pulses(
                l, ng["rand_seed"])
            noise_uv[:l] = uv
            env_val = ng["env_last"] * ENV_SMTH_UV_V
            i = 0
            while i < l:
                noise_uv[i] *= env_val
                noise_uv[i + 1] *= env_val * ENV_SMTH_UV_V
                env_val *= ENV_SMTH_UV_V * ENV_SMTH_UV_V
                i += 2
        elif ng["since_unvoiced"] < 2:
            for i in range(l):
                noise_uv[i] = 0.0
        ng["env_last"] = env[l - 1]
    else:
        ng["corr_smth"] = [0.0] * 3
        ng["shape_state"] = [0.0] * 2
        for i in range(l):
            noise_v2[i] = 0.0
        if num_pulses > 0:
            nrg_ratio = noise_nrg(exc_lpc[:l]) / (nrgres + 1e-20)
            hardness = 10.0 + 20.0 * norm_br
            nrg_tgt0 = nrgres * math.log(
                math.exp(hardness * (1.0 - nrg_ratio)) + 1.0) \
                / hardness
            env_out, ng["env_smth"] = get_env(
                exc_lpc, l, ENV_SMTH_UV, ng["env_smth"])
            env[:l] = env_out
        else:
            nrg_ratio = 0.0
            nrg_tgt0 = nrgres
            env_out, ng["env_smth"] = get_env0(
                l, ENV_SMTH_UV, ng["env_smth"])
            env[:l] = env_out
        scale = 1.0 / l
        nrg_tgt = nrg_tgt0 * scale + 1e-30
        nrg_env = noise_nrg(env[:l]) * scale
        f = math.sqrt(nrg_tgt)
        g = math.sqrt(nrg_tgt / nrg_env)
        ge = g * env[0]
        env_last = ng["env_last"]
        if env_last < min(f, ge):
            if f < ge:
                g = 0.0
            else:
                f = 0.0
        elif env_last > max(f, ge):
            if f > ge:
                g = 0.0
            else:
                f = 0.0
        else:
            sum_env = noise_sum(env[:l]) * scale
            a = nrg_env + env[0] * env[0] - 2.0 * sum_env * env[0]
            b = 2.0 * env_last * (sum_env - env[0])
            cc = env_last * env_last - nrg_tgt
            tmp = b * b - 4.0 * a * cc
            if tmp < 1e-35 or a < 1e-25:
                f = 0.0
                g = 0.0
            else:
                tmp = math.sqrt(tmp)
                sc = 0.5 / a
                g = (-b + tmp) * sc
                f = env_last - env[0] * g
                if f < 0.0:
                    g = (-b - tmp) * sc
                    f = env_last - env[0] * g
        uv, ng["rand_seed"] = gen_rand_pulses(l, ng["rand_seed"])
        noise_uv[:l] = uv
        if num_pulses > 0:
            max_val = fcbgains_uv[fcbg_idx] * 0.5
            for i in range(l):
                if exc_lpc[i] == 0.0:
                    noise_uv[i] *= min(f + g * env[i], max_val)
                else:
                    noise_uv[i] = 0.0
            ng["env_last"] = min(f + g * env[l - 1], max_val)
        else:
            for i in range(l):
                noise_uv[i] *= f + g * env[i]
            ng["env_last"] = f + g * env[l - 1]
    noise = [0.0] * l
    if ng["prev_voiced"] or voiced:
        out, ng["out_state_v"] = filt_ma2(
            noise_v2, l, [0.25, -0.496, 0.25], ng["out_state_v"])
        noise = out
    if ng["since_unvoiced"] < 2 or not voiced:
        noise, _exc, ng = add_noise_uv(
            ng, noise_uv, l, lsf, nrg_ratio, noise)
    else:
        ng["out_state_uv"] = [0.0, 0.0]
    ng["prev_voiced"] = voiced
    ng["since_unvoiced"] = ng["since_unvoiced"] + 1 if voiced else 0
    return noise, ng
