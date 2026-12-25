"""Independent model for parcel 11 slice 11x: MLow CELP
encoder state and greedy FCB search (smpl_celp.rs).

Transcribed from the oracle pin, read not executed.
Float paths ride in f64 where the oracle uses f32;
pulse positions, signs, counts and signatures are exact.
Leaf filters, the q quotient and argmax reuse the sealed
11w model.
"""
from __future__ import annotations

import math

from models_11w import celp_q, filt_ma, filt_ma9, get_maxi

PIN = "162a04aa152007cdb9f7fe817dfd8aa6381cc9d2"
CELP_TOL = 1e-9

SMPL_PI = 3.1415926535897
SMPL_MAX_SF_LEN = 160
SMPL_PERC_RESP_LEN = 32
SMPL_LPC_ORDER = 16
SMPL_LTP_INTERPOL_DELAY = 8
SMPL_MAXPITCH_LEN = 320
SMPL_MAX_PITCH_LAG = 320
SMPL_MAX_PULSES_PER_SF = 40
SMPL_CELP_IDX_FEC = 0
SMPL_CELP_IDX_MAIN = 1
SMPL_CELP_MAX_RATES = 2
SMPL_CELP_MAX_NUMSURV = 8

MASK64 = (1 << 64) - 1


def signal(n):
    return [(((i * 37) % 101) - 50) / 50.0 for i in range(n)]


def encoder_new(low_rate, perc_resp_len, fcb_subfrlen,
                subfr_per_packet):
    sgntrs = []
    s = 0x9E3779B97F4A7C15
    for _ in range(SMPL_MAX_SF_LEN):
        s = (s * 6364136223846793005
             + 1442695040888963407) & MASK64
        sgntrs.append(s)
    scale = 1.0 / (2 * SMPL_PERC_RESP_LEN + 1)
    hanning_win = [
        math.sin(SMPL_PI * (perc_resp_len + i + 1) * scale)
        for i in range(perc_resp_len)]
    return {
        "state_wght_len": SMPL_MAX_SF_LEN + SMPL_LPC_ORDER,
        "state_err_len": SMPL_LPC_ORDER,
        "hanning_win": hanning_win,
        "sgntrs": sgntrs,
        "acb_state_len_buf": (SMPL_MAX_PITCH_LAG
                              + SMPL_MAX_SF_LEN
                              + SMPL_LTP_INTERPOL_DELAY),
        "acb_state_len": (fcb_subfrlen + SMPL_MAXPITCH_LEN
                          + SMPL_LTP_INTERPOL_DELAY),
        "prev_acb_idx": [-1, -1],
        "prev_fcb_idx": [-1, -1],
        "subfr_cnt": 0,
        "subfr_per_packet": subfr_per_packet,
        "fcb_subfrlen": fcb_subfrlen,
        "perc_resp_len": perc_resp_len,
        "low_rate": low_rate,
        "ignore_zir": False,
        "fcbgain": 0.0,
        "use_ma9": perc_resp_len == 10,
        "imp_lpc_len": SMPL_MAX_SF_LEN + SMPL_LPC_ORDER,
        "phi_len": SMPL_MAX_SF_LEN,
        "phi_flip_len": 2 * SMPL_MAX_SF_LEN,
    }


def perc_filt_ma(use_ma9, x, x_base, n, coef, coef_len):
    if use_ma9:
        return filt_ma9(x, x_base, n, coef)
    return filt_ma(x, x_base, n, coef, coef_len)


def calc_d_abs_and_sign(d, length):
    d_abs, d_sign = [], []
    for i in range(length):
        if d[i] > 0.0:
            d_abs.append(d[i])
            d_sign.append(1.0)
        else:
            d_abs.append(-d[i])
            d_sign.append(-1.0)
    return d_abs, d_sign


def check_if_better(wnrg, nrg_thr, wnrg_per_pulse):
    nrg_thr += wnrg_per_pulse
    if wnrg > nrg_thr:
        return True, wnrg
    return False, nrg_thr


def phi_col_offset(col):
    return SMPL_MAX_SF_LEN - col


def non_zero_range(col, perc_resp_len, fcb_subfrlen):
    lo = max(col - perc_resp_len + 1, 0)
    hi = min(col + perc_resp_len, fcb_subfrlen)
    return lo, hi


def phi_fixture():
    phi = [0.9 ** i for i in range(SMPL_MAX_SF_LEN)]
    phi_flip = [0.9 ** abs(i - SMPL_MAX_SF_LEN)
                for i in range(2 * SMPL_MAX_SF_LEN)]
    return phi, phi_flip


def fcb_search(d, perc_resp_len, fcb_subfrlen, phi,
               phi_flip, wnrg_per_pulse, fcb_pulses_max,
               wnrg_in, gain_in, fcb_wnrg_in):
    pulses = [0] * (SMPL_CELP_MAX_RATES
                    * SMPL_MAX_PULSES_PER_SF)
    n_pulses = [0, 0]
    wnrg = list(wnrg_in)
    gain_from_search = list(gain_in)
    fcb_wnrg = list(fcb_wnrg_in)
    positions = [0] * SMPL_MAX_PULSES_PER_SF
    phi0 = phi[0]
    d_abs, d_sign = calc_d_abs_and_sign(d, fcb_subfrlen)
    den = [0.0] * SMPL_MAX_SF_LEN
    num = [0.0] * SMPL_MAX_SF_LEN
    q = [0.0] * SMPL_MAX_SF_LEN
    for i in range(fcb_subfrlen):
        den[i] = phi0 + 1e-16
        num[i] = d_abs[i]
    positions[0] = get_maxi(num, fcb_subfrlen)
    nrg_thr = [0.0, 0.0]
    p0 = positions[0]
    ratio = num[p0] / den[p0]
    wnrg_first = num[p0] * ratio
    better, nrg_thr[SMPL_CELP_IDX_MAIN] = check_if_better(
        wnrg_first, nrg_thr[SMPL_CELP_IDX_MAIN],
        wnrg_per_pulse[SMPL_CELP_IDX_MAIN])
    if better:
        n_pulses[SMPL_CELP_IDX_MAIN] = 1
        wnrg[SMPL_CELP_IDX_MAIN] = wnrg_first
        wnrg[SMPL_CELP_IDX_FEC] = wnrg_first
        gain_from_search[SMPL_CELP_IDX_MAIN] = ratio
        gain_from_search[SMPL_CELP_IDX_FEC] = ratio
        fcb_wnrg[SMPL_CELP_IDX_MAIN] = den[p0]
        fcb_wnrg[SMPL_CELP_IDX_FEC] = den[p0]
        if fcb_pulses_max[SMPL_CELP_IDX_FEC] > 0:
            n_pulses[SMPL_CELP_IDX_FEC] = \
                n_pulses[SMPL_CELP_IDX_MAIN]
            wnrg[SMPL_CELP_IDX_FEC] = \
                wnrg[SMPL_CELP_IDX_MAIN]
            gain_from_search[SMPL_CELP_IDX_FEC] = \
                gain_from_search[SMPL_CELP_IDX_MAIN]
            fcb_wnrg[SMPL_CELP_IDX_FEC] = \
                fcb_wnrg[SMPL_CELP_IDX_MAIN]
    for pulse_nr in range(
            1, fcb_pulses_max[SMPL_CELP_IDX_MAIN]):
        position = positions[pulse_nr - 1]
        sgn = d_sign[position]
        for i in range(fcb_subfrlen):
            num[i] += d_abs[position]
        nz0, nz1 = non_zero_range(
            position, perc_resp_len, fcb_subfrlen)
        col_off = phi_col_offset(position)
        d_den = 0.0
        for i in range(pulse_nr - 1):
            pi = positions[i]
            d_den += phi_flip[col_off + pi] * d_sign[pi]
        d_den *= 2.0 * sgn
        d_den += phi_flip[col_off + position]
        for i in range(fcb_subfrlen):
            den[i] += d_den
        for i in range(nz0, nz1):
            den[i] += (2.0 * sgn * d_sign[i]
                       * phi_flip[col_off + i])
        qv = celp_q(num, den, fcb_subfrlen)
        for i in range(fcb_subfrlen):
            q[i] = qv[i]
        positions[pulse_nr] = get_maxi(q, fcb_subfrlen)
        pp = positions[pulse_nr]
        better, nrg_thr[SMPL_CELP_IDX_MAIN] = \
            check_if_better(
                q[pp], nrg_thr[SMPL_CELP_IDX_MAIN],
                wnrg_per_pulse[SMPL_CELP_IDX_MAIN])
        if better:
            n_pulses[SMPL_CELP_IDX_MAIN] = pulse_nr + 1
            wnrg[SMPL_CELP_IDX_MAIN] = q[pp]
            gain_from_search[SMPL_CELP_IDX_MAIN] = \
                num[pp] / den[pp]
            fcb_wnrg[SMPL_CELP_IDX_MAIN] = den[pp]
        if fcb_pulses_max[SMPL_CELP_IDX_FEC] >= pulse_nr:
            better, nrg_thr[SMPL_CELP_IDX_FEC] = \
                check_if_better(
                    q[pp], nrg_thr[SMPL_CELP_IDX_FEC],
                    wnrg_per_pulse[SMPL_CELP_IDX_FEC])
            if better:
                n_pulses[SMPL_CELP_IDX_FEC] = pulse_nr + 1
                wnrg[SMPL_CELP_IDX_FEC] = q[pp]
                gain_from_search[SMPL_CELP_IDX_FEC] = \
                    num[pp] / den[pp]
                fcb_wnrg[SMPL_CELP_IDX_FEC] = den[pp]
    for r in range(SMPL_CELP_IDX_FEC,
                   SMPL_CELP_IDX_MAIN + 1):
        if nrg_thr[r] > 0.0:
            for i in range(n_pulses[r]):
                position = positions[i]
                pulses[r * SMPL_MAX_PULSES_PER_SF + i] = (
                    1 + position if d_sign[position] > 0.0
                    else -(1 + position))
        else:
            wnrg[r] = 0.0
            gain_from_search[r] = 0.0
            fcb_wnrg[r] = 0.0
            n_pulses[r] = 0
    return {
        "pulses": pulses,
        "n_pulses": n_pulses,
        "wnrg": wnrg,
        "gain_from_search": gain_from_search,
        "fcb_wnrg": fcb_wnrg,
    }
