"""Independent model for parcel 11 slice 11w: MLow CELP
tables and leaf helpers (tiers 0-2 of smpl_celp.rs).

Transcribed from the oracle pin, read not executed.
Float paths ride in f64 where the oracle uses f32;
integer CMFs and indices are exact.
"""
from __future__ import annotations

import math

PIN = "162a04aa152007cdb9f7fe817dfd8aa6381cc9d2"
CELP_TOL = 1e-9

SMPL_PI = 3.1415926535897
SMPL_MAX_L_RESP = 33
SMPL_PERC_RESP_LEN = 32
SMPL_LPC_ORDER = 16
SMPL_LTP_INTERPOL_DELAY = 8
SMPL_LAG_SUBFRLEN = 40
SMPL_MAXPITCH_LEN = 320
SMPL_MAX_PITCH_LAG = 320
SMPL_MAX_PULSES_PER_SF = 40
SMPL_ACBG_N = 16
SMPL_ACBG_M = 2
SMPL_G_ACB_RD_MU = 0.014999999664723873
SMPL_FCBG_V_N = 34
SMPL_FCBG_V_DELTA_N = 67
SMPL_UV_GAIN_IDX_LEN = 90
SMPL_V_GAIN_MIN_DB = -100.0
SMPL_V_GAIN_STEP_DB = 3.0
SMPL_UV_GAIN_MIN_DB = -90.0
SMPL_UV_GAIN_STEP_DB = 1.0
SMPL_RATE_ACB_SCALE = 0.9
SMPL_PITCH_SHARPENING_COEF = 0.9881
SMPL_FCB_SRV_MAX = 4
SMPL_CELP_MAX_NUMSURV = 8
N_GAIN_STEPS = 2

SMPL_CB_ACBGAINS_LR_Q14 = [2812, 2484, 0, 0, -362, 2465, -337, 703, 3033, 1474, 13536, 220, -2630, 9226, 6032, 3499, -220, 441, 7661, 4243, 11521, 0, 1430, 779, 4495, 2724, 15535, 343, -779, 1559, 480, 481]
SMPL_CB_ACBGAINS_HR_Q14 = [16039, 91, 0, 0, 4310, 4930, -1431, 2862, 2893, 0, 8009, 4075, 2754, 4223, 8367, 354, 4640, 1254, -176, 2734, -1222, 5017, -476, 1506, 11351, 567, 1243, 0, 10601, 22, 14088, 108]
SMPL_ACBGAINS_DCMF_LR = [103, 70, 48, 3, 122, 135, 47, 192, 2, 255, 99, 96, 186, 194, 4, 28, 161, 90, 76, 3, 181, 60, 37, 219, 2, 132, 81, 146, 255, 43, 3, 36, 114, 222, 55, 6, 203, 34, 42, 154, 6, 255, 33, 209, 225, 78, 6, 45, 198, 161, 110, 8, 239, 26, 35, 162, 4, 117, 42, 214, 255, 33, 6, 72, 55, 255, 124, 55, 124, 55, 55, 55, 55, 78, 55, 215, 111, 55, 55, 167, 154, 136, 77, 4, 220, 33, 38, 166, 2, 144, 50, 196, 255, 43, 4, 41, 56, 21, 19, 3, 48, 255, 38, 220, 2, 225, 107, 31, 122, 227, 2, 11, 63, 38, 23, 4, 77, 85, 58, 190, 4, 255, 53, 53, 145, 138, 4, 14, 95, 47, 33, 2, 110, 146, 53, 255, 2, 219, 79, 73, 198, 122, 2, 15, 84, 255, 84, 84, 147, 84, 84, 84, 84, 120, 84, 120, 84, 84, 84, 84, 73, 58, 25, 1, 95, 99, 52, 175, 1, 255, 48, 69, 151, 184, 1, 15, 105, 32, 43, 2, 84, 225, 34, 255, 2, 156, 129, 49, 189, 124, 3, 19, 152, 230, 89, 6, 253, 28, 40, 153, 2, 195, 31, 255, 249, 58, 5, 61, 138, 84, 54, 3, 173, 96, 45, 247, 2, 176, 83, 128, 255, 69, 2, 26, 22, 17, 8, 1, 23, 106, 26, 88, 1, 182, 37, 18, 50, 255, 1, 6, 218, 174, 228, 65, 186, 65, 65, 92, 65, 65, 65, 255, 174, 65, 65, 174, 117, 255, 101, 16, 180, 20, 33, 94, 10, 131, 20, 222, 143, 38, 15, 105]
SMPL_ACBGAINS_DCMF_HR = [254, 105, 212, 26, 110, 255, 202, 93, 152, 121, 110, 43, 150, 20, 81, 176, 255, 28, 100, 5, 26, 184, 61, 29, 36, 26, 28, 9, 61, 4, 27, 116, 121, 255, 161, 39, 195, 215, 191, 75, 186, 178, 119, 82, 68, 41, 43, 56, 188, 65, 243, 15, 74, 255, 205, 79, 123, 84, 95, 26, 139, 13, 67, 154, 81, 219, 173, 70, 219, 165, 234, 102, 231, 255, 191, 119, 87, 60, 62, 59, 106, 255, 182, 49, 242, 196, 233, 95, 247, 228, 152, 96, 81, 45, 54, 61, 236, 55, 178, 10, 56, 255, 131, 54, 85, 58, 59, 18, 93, 9, 43, 133, 123, 95, 224, 24, 113, 202, 255, 105, 186, 134, 135, 38, 141, 18, 82, 111, 126, 97, 204, 34, 126, 186, 255, 141, 210, 147, 149, 46, 165, 22, 113, 122, 96, 156, 185, 42, 188, 178, 255, 116, 248, 199, 157, 66, 109, 29, 69, 75, 102, 207, 194, 57, 224, 193, 255, 107, 253, 242, 180, 95, 97, 44, 60, 64, 105, 119, 202, 39, 140, 189, 255, 110, 207, 173, 165, 54, 119, 24, 75, 85, 74, 255, 142, 59, 214, 150, 182, 76, 194, 215, 138, 122, 61, 56, 41, 45, 200, 53, 255, 17, 66, 238, 222, 109, 129, 78, 101, 21, 227, 11, 110, 243, 74, 255, 128, 50, 187, 149, 154, 63, 165, 184, 115, 101, 52, 47, 37, 34, 159, 66, 232, 26, 86, 196, 255, 146, 171, 113, 134, 31, 245, 16, 145, 190, 255, 29, 182, 7, 33, 235, 115, 55, 59, 37, 47, 11, 139, 6, 60, 234]
SMPL_FCBG_V_DCMF = [107, 12, 17, 25, 31, 41, 52, 65, 83, 103, 122, 146, 169, 191, 210, 227, 240, 249, 255, 253, 246, 229, 200, 161, 120, 82, 51, 29, 14, 6, 2, 2, 2, 2]
SMPL_FCBG_V_DELTA_DCMF = [1, 1, 1, 1, 1, 1, 1, 1, 2, 3, 4, 6, 8, 10, 12, 12, 12, 13, 14, 14, 14, 13, 12, 11, 10, 9, 8, 9, 15, 33, 65, 119, 196, 255, 220, 144, 90, 57, 36, 23, 17, 14, 12, 12, 12, 13, 12, 12, 12, 12, 12, 11, 11, 10, 9, 7, 6, 4, 3, 2, 1, 1, 1, 1, 1, 1, 1]
SMPL_INTERPOL_KERNEL = [-6.3925986e-6, 0.00011064114, -0.0009153038, 0.00484772, -0.018698348, 0.05759091, -0.15997477, 0.6170455, 0.61704546, -0.15997475, 0.057590906, -0.018698348, 0.00484772, -0.0009153038, 0.000110641144, -6.392598e-6]


def signal(n):
    return [(((i * 37) % 101) - 50) / 50.0 for i in range(n)]


def dot_prod(a, a_off, b, b_off, length):
    ret = 0.0
    for i in range(length):
        ret += a[a_off + i] * b[b_off + i]
    return ret


def nrg(x, n):
    total = 0.0
    for i in range(n):
        total += x[i] * x[i]
    return total


def reverse(x, length):
    x = list(x)
    for i in range(length // 2):
        x[i], x[length - i - 1] = x[length - i - 1], x[i]
    return x


def sub_vec_inplace(y, x, length):
    x = list(x)
    for i in range(length):
        x[i] -= y[i]
    return x


def sub_vec(y, z, length):
    return [y[i] - z[i] for i in range(length)]


def add_vec_inplace(y, x, length):
    x = list(x)
    for i in range(length):
        x[i] += y[i]
    return x


def scale_vec_inplace(x, length, g):
    x = list(x)
    for i in range(length):
        x[i] *= g
    return x


def scale_vec(x, length, g):
    return [x[i] * g for i in range(length)]


def add_scale_vec_inplace(x, y, length, g):
    y = list(y)
    for i in range(length):
        y[i] += g * x[i]
    return y


def add_scale_vec(x0, x1, length, g):
    return [x0[i] + g * x1[i] for i in range(length)]


def mul_vec_inplace(x, y, length):
    y = list(y)
    for i in range(length):
        y[i] *= x[i]
    return y


def celp_q(num, den, length):
    return [(num[i] * num[i]) / den[i] for i in range(length)]


def mult_symtoepl2(c, l_resp, x, n):
    y = [0.0] * n
    length = l_resp
    nn = 0
    while nn < l_resp - 1:
        y[nn] = dot_prod(c, l_resp - 1 - nn, x, 0, length)
        length += 1
        nn += 1
    length = 2 * l_resp
    while nn < n - l_resp:
        y[nn] = dot_prod(c, 0, x, nn + 1 - l_resp, length)
        nn += 1
    while nn < n:
        length -= 1
        y[nn] = dot_prod(c, 0, x, nn + 1 - l_resp, length)
        nn += 1
    return y


def filt_ar16(x, n, coef, y_base, y):
    y = list(y)
    for nn in range(n):
        res = x[nn]
        for i in range(16):
            res -= coef[16 - i] * y[y_base + nn - 16 + i]
        y[y_base + nn] = res
    return y


def filt_ma(x, x_base, n, coef, coef_len):
    y = [0.0] * n
    if coef[0] == 1.0:
        c1 = coef[1]
        for k in range(n):
            y[k] = x[x_base + k] + c1 * x[x_base - 1 + k]
        i = 2
    else:
        c0 = coef[0]
        for k in range(n):
            y[k] = c0 * x[x_base + k]
        i = 1
    while i < coef_len:
        ci = coef[i]
        for k in range(n):
            y[k] += ci * x[x_base - i + k]
        i += 1
    return y


def filt_ma9(x, x_base, n, coef):
    y = []
    for nn in range(n):
        res = 0.0
        for i in range(10):
            res += coef[i] * x[x_base + nn - i]
        y.append(res)
    return y


def dcmf_to_cmf(dcmf):
    dcmf_len = len(dcmf)
    cmf = [0] * (dcmf_len + 1)
    total = 0
    for n in range(dcmf_len):
        tmp = dcmf[n] + 1
        tmp *= tmp
        if tmp > 65535:
            tmp = 65535
        cmf[n + 1] = tmp
        total += tmp
    cmf[0] = 0
    for n in range(1, dcmf_len + 1):
        cmf[n] = cmf[n - 1] + (cmf[n] * (32767 - dcmf_len)) // total + 1
    return cmf


def cmf_to_bits(cmf, cmf_len):
    return [-math.log2((cmf[i + 1] - cmf[i]) / cmf[cmf_len - 1])
            for i in range(cmf_len - 1)]


def get_maxi(x, x_len):
    if x_len == 0:
        return 0
    i = 0
    maxtmp = x[0]
    for n in range(1, max(x_len, 1)):
        if x[n] > maxtmp:
            maxtmp = x[n]
            i = n
    return i


def _get_maxi_k_scan(x, x_len, k):
    taken = [False] * x_len
    idx = []
    for _ in range(k):
        best = -1.7976931348623157e308
        bi = 0
        found = False
        for n in range(x_len):
            if not taken[n] and (not found or x[n] > best):
                best = x[n]
                bi = n
                found = True
        taken[bi] = True
        idx.append(bi)
    return idx


def get_maxi_k(x, x_len, k):
    if k == 0:
        return []
    if k == 1:
        return [get_maxi(x, x_len)]
    if any(v != v for v in x[:x_len]):
        return _get_maxi_k_scan(x, x_len, k)
    limit = min(k, x_len)
    idx = [0] * k
    length = 0
    for i in range(x_len):
        v = x[i]
        if length == limit and v <= x[idx[limit - 1]]:
            continue
        pos = min(length, limit - 1)
        while pos > 0 and v > x[idx[pos - 1]]:
            idx[pos] = idx[pos - 1]
            pos -= 1
        idx[pos] = i
        length = min(length + 1, limit)
    return idx


def _inv_prob(cmf, cmf_len):
    return [2.0 ** (b * SMPL_G_ACB_RD_MU)
            for b in cmf_to_bits(cmf, cmf_len)]


def tables_build():
    cmf_lr, cmf_hr, inv_lr, inv_hr = [], [], [], []
    for i in range(SMPL_ACBG_N + 1):
        row_lr = dcmf_to_cmf(
            SMPL_ACBGAINS_DCMF_LR[i * 16:(i + 1) * 16])
        row_hr = dcmf_to_cmf(
            SMPL_ACBGAINS_DCMF_HR[i * 16:(i + 1) * 16])
        cmf_lr += row_lr
        cmf_hr += row_hr
        inv_lr += _inv_prob(row_lr, 17)
        inv_hr += _inv_prob(row_hr, 17)
    fcbgains_v_cmf = dcmf_to_cmf(SMPL_FCBG_V_DCMF)
    fcbgains_v_delta_cmf = dcmf_to_cmf(SMPL_FCBG_V_DELTA_DCMF)
    return {
        "acbgains_cmf_lr": cmf_lr,
        "acbgains_cmf_hr": cmf_hr,
        "acbg_inv_prob_lr": inv_lr,
        "acbg_inv_prob_hr": inv_hr,
        "fcbgains_v_cmf": fcbgains_v_cmf,
        "fcbgains_v_delta_cmf": fcbgains_v_delta_cmf,
        "fcbgains_v": [10.0 ** (0.05 * (ix * SMPL_V_GAIN_STEP_DB
                                         + SMPL_V_GAIN_MIN_DB))
                       for ix in range(SMPL_FCBG_V_N)],
        "fcbgains_uv": [10.0 ** (0.05 * (ix * SMPL_UV_GAIN_STEP_DB
                                          + SMPL_UV_GAIN_MIN_DB))
                        for ix in range(SMPL_UV_GAIN_IDX_LEN + 1)],
        "fcbg_v_inv_prob": _inv_prob(fcbgains_v_cmf, SMPL_FCBG_V_N + 1),
        "fcbg_v_delta_inv_prob": _inv_prob(
            fcbgains_v_delta_cmf, SMPL_FCBG_V_DELTA_N + 1),
    }
