"""Independent model for parcel 11 slice 11z: MLow CELP
gain quantization (smpl_celp.rs tiers 5 and 7).

Transcribed from the oracle pin, read not executed.
Float paths ride in f64 where the oracle uses f32;
indices, pulse positions and survivor counts are exact.
Leaf helpers and tables reuse the sealed 11w model; the
encoder shape reuses the sealed 11x/11y models.
"""
from __future__ import annotations

import math

from models_11w import (
    N_GAIN_STEPS, SMPL_ACBG_M, SMPL_ACBG_N,
    SMPL_CB_ACBGAINS_HR_Q14, SMPL_CB_ACBGAINS_LR_Q14,
    SMPL_FCB_SRV_MAX, add_scale_vec, add_scale_vec_inplace,
    dot_prod, mult_symtoepl2, tables_build,
)
from models_11x import (
    SMPL_CELP_IDX_MAIN, SMPL_MAX_SF_LEN, phi_fixture,
    signal,
)

PIN = "162a04aa152007cdb9f7fe817dfd8aa6381cc9d2"
CELP_TOL = 1e-9

SMPL_V_GAIN_MIN_DB = -100.0
SMPL_V_GAIN_MAX_DB = 0.0
SMPL_V_GAIN_STEP_DB = 3.0
SMPL_UV_GAIN_MIN_DB = -90.0
SMPL_UV_GAIN_MAX_DB = 0.0
SMPL_UV_GAIN_STEP_DB = 1.0


def rust_round(x):
    return math.floor(x + 0.5) if x >= 0 else math.ceil(x - 0.5)


def trunc_div(a, b):
    q = abs(a) // abs(b)
    return q if (a < 0) == (b < 0) else -q


def wnrg2(c, x):
    return (x[0] * (c[0] * x[0] + c[1] * x[1])
            + x[1] * (c[2] * x[0] + c[3] * x[1]))


def wnrg3(c, x):
    return (x[0] * (c[0] * x[0] + c[1] * x[1] + c[2] * x[2])
            + x[1] * (c[3] * x[0] + c[4] * x[1] + c[5] * x[2])
            + x[2] * (c[6] * x[0] + c[7] * x[1] + c[8] * x[2]))


def quant_gain_uv(gain_from_search):
    gain_db = 20.0 * math.log10(gain_from_search + 1.0e-16)
    gain_db = max(SMPL_UV_GAIN_MIN_DB,
                  min(SMPL_UV_GAIN_MAX_DB, gain_db))
    return rust_round((gain_db - SMPL_UV_GAIN_MIN_DB)
                      / SMPL_UV_GAIN_STEP_DB)


def fcb_synthesize(fcb_subfrlen, pulses, n_pulses):
    fcb = [0.0] * fcb_subfrlen
    for n in range(n_pulses):
        sign = 1 if pulses[n] >= 0 else -1
        pos = pulses[n] * sign - 1
        fcb[pos] += float(sign)
    return fcb


class Encoder:
    """The encoder fields tiers 5/7 read, over the phi
    fixture sealed in 11x."""

    def __init__(self, low_rate, perc_resp_len,
                 fcb_subfrlen, prev_acb_idx, prev_fcb_idx):
        self.low_rate = low_rate
        self.perc_resp_len = perc_resp_len
        self.fcb_subfrlen = fcb_subfrlen
        self.prev_acb_idx = list(prev_acb_idx)
        self.prev_fcb_idx = list(prev_fcb_idx)
        self.phi, self.phi_flip = phi_fixture()


def acbg_default(fcb_subfrlen):
    return {"werr_in": 0.0,
            "phi_acb": [0.0] * (SMPL_ACBG_M * SMPL_ACBG_M),
            "d_acb_lpc": [0.0] * SMPL_ACBG_M,
            "acb_basis_phi": [0.0] * (SMPL_ACBG_M
                                      * fcb_subfrlen)}


def calc_acb_gain(enc, tbl, l_resp, acb_basis, d_lpc,
                  acbg_in):
    fcb_subfrlen = enc.fcb_subfrlen
    acbg = {"werr_in": acbg_in["werr_in"],
            "phi_acb": list(acbg_in["phi_acb"]),
            "d_acb_lpc": list(acbg_in["d_acb_lpc"]),
            "acb_basis_phi": [0.0] * (SMPL_ACBG_M
                                      * fcb_subfrlen)}
    for m in range(SMPL_ACBG_M):
        c_off = SMPL_MAX_SF_LEN - l_resp + 1
        tmp = mult_symtoepl2(enc.phi_flip[c_off:], l_resp,
                             acb_basis[m * fcb_subfrlen:],
                             fcb_subfrlen)
        acbg["acb_basis_phi"][m * fcb_subfrlen:
                              (m + 1) * fcb_subfrlen] = tmp
        for i in range(SMPL_ACBG_M):
            acbg["phi_acb"][m * SMPL_ACBG_M + i] = dot_prod(
                acb_basis, i * fcb_subfrlen,
                acbg["acb_basis_phi"], m * fcb_subfrlen,
                fcb_subfrlen)
        acbg["d_acb_lpc"][m] = dot_prod(
            acb_basis, m * fcb_subfrlen, d_lpc, 0,
            fcb_subfrlen)
    best_rd = 1e30
    best_acbg_idx = 0
    transition_idx = (0 if enc.prev_acb_idx[SMPL_CELP_IDX_MAIN] == -1
                      else enc.prev_acb_idx[SMPL_CELP_IDX_MAIN] + 1)
    inv_full = (tbl["acbg_inv_prob_lr"] if enc.low_rate
                else tbl["acbg_inv_prob_hr"])
    acbg_inv_prob = inv_full[transition_idx * SMPL_ACBG_N:]
    cb = (SMPL_CB_ACBGAINS_LR_Q14 if enc.low_rate
          else SMPL_CB_ACBGAINS_HR_Q14)
    sc_q14 = 1.0 / (1 << 14)
    for n in range(SMPL_ACBG_N):
        acb_gains = [cb[n * SMPL_ACBG_M + m] * sc_q14
                     for m in range(SMPL_ACBG_M)]
        werr_out = (acbg["werr_in"]
                    + wnrg2(acbg["phi_acb"], acb_gains)
                    - 2.0 * (acbg["d_acb_lpc"][0] * acb_gains[0]
                             + acbg["d_acb_lpc"][1]
                             * acb_gains[1]))
        rd = werr_out * acbg_inv_prob[n]
        if rd < best_rd:
            best_rd = rd
            best_acbg_idx = n
    g0 = -cb[best_acbg_idx * SMPL_ACBG_M] * sc_q14
    d_ltp = add_scale_vec(d_lpc, acbg["acb_basis_phi"],
                          fcb_subfrlen, g0)
    g1 = -cb[best_acbg_idx * SMPL_ACBG_M + 1] * sc_q14
    d_ltp = add_scale_vec_inplace(
        acbg["acb_basis_phi"][fcb_subfrlen:], d_ltp,
        fcb_subfrlen, g1)
    return {"idx": best_acbg_idx, "acbg": acbg,
            "d_ltp": d_ltp}


def calc_gains_v(enc, tbl, fcb_wnrg, gain_from_search,
                 exc_fcb, d_lpc, acbg, rate_idx,
                 acb_idx_in, fcb_idx_in):
    fcb_subfrlen = enc.fcb_subfrlen
    acb_idx = list(acb_idx_in)
    fcb_idx = list(fcb_idx_in)
    fcbgain = max(gain_from_search, 0.0)
    gain_db = 20.0 * math.log10(fcbgain + 1.0e-16)
    gain_db = max(SMPL_V_GAIN_MIN_DB,
                  min(SMPL_V_GAIN_MAX_DB, gain_db))
    max_gain_idx = rust_round(
        (SMPL_V_GAIN_MAX_DB - SMPL_V_GAIN_MIN_DB)
        / SMPL_V_GAIN_STEP_DB)
    best_acbg_idx = 0
    best_fcbg_idx = 0
    acb_fcb = [dot_prod(acbg["acb_basis_phi"],
                        i * fcb_subfrlen, exc_fcb, 0,
                        fcb_subfrlen)
               for i in range(SMPL_ACBG_M)]
    stride = SMPL_ACBG_M + 1
    phi_all = [0.0] * (stride * stride)
    for i in range(SMPL_ACBG_M):
        for j in range(SMPL_ACBG_M):
            phi_all[i * stride + j] = \
                acbg["phi_acb"][i * SMPL_ACBG_M + j]
    for i in range(SMPL_ACBG_M):
        phi_all[i * stride + SMPL_ACBG_M] = acb_fcb[i]
        phi_all[SMPL_ACBG_M * stride + i] = acb_fcb[i]
    phi_all[SMPL_ACBG_M * stride + SMPL_ACBG_M] = fcb_wnrg
    dall = list(acbg["d_acb_lpc"]) + [
        dot_prod(d_lpc, 0, exc_fcb, 0, fcb_subfrlen)]
    gain_idxs = [0] * N_GAIN_STEPS
    fcbgains = [0.0] * N_GAIN_STEPS
    fcbg_inv_prob = [0.0] * N_GAIN_STEPS
    first_gain_idx = max(
        math.floor((gain_db - SMPL_V_GAIN_MIN_DB)
                   / SMPL_V_GAIN_STEP_DB)
        - (N_GAIN_STEPS - 1) // 2, 0)
    first_gain_idx = min(first_gain_idx, max_gain_idx - 1)
    offset = math.floor((SMPL_V_GAIN_MIN_DB
                         - SMPL_V_GAIN_MAX_DB)
                        / SMPL_V_GAIN_STEP_DB)
    for i in range(N_GAIN_STEPS):
        gain_idxs[i] = first_gain_idx + i
        fcbgains[i] = tbl["fcbgains_v"][gain_idxs[i]]
        if enc.prev_fcb_idx[rate_idx] == -1:
            fcbg_inv_prob[i] = \
                tbl["fcbg_v_inv_prob"][gain_idxs[i]]
        else:
            delta = enc.prev_fcb_idx[rate_idx] - gain_idxs[i]
            fcbg_inv_prob[i] = \
                tbl["fcbg_v_delta_inv_prob"][delta - offset]
    best_rd = 1e30
    transition_idx = (0 if enc.prev_acb_idx[rate_idx] == -1
                      else enc.prev_acb_idx[rate_idx] + 1)
    cb = (SMPL_CB_ACBGAINS_LR_Q14 if enc.low_rate
          else SMPL_CB_ACBGAINS_HR_Q14)
    inv_full = (tbl["acbg_inv_prob_lr"] if enc.low_rate
                else tbl["acbg_inv_prob_hr"])
    acbg_inv_prob = inv_full[transition_idx * SMPL_ACBG_N:]
    sc_q14 = 1.0 / (1 << 14)
    for n in range(SMPL_ACBG_N):
        gains = [cb[n * SMPL_ACBG_M + m] * sc_q14
                 for m in range(SMPL_ACBG_M)] + [0.0]
        for i in range(N_GAIN_STEPS):
            gains[SMPL_ACBG_M] = fcbgains[i]
            werr_out = (acbg["werr_in"]
                        + wnrg3(phi_all, gains)
                        - 2.0 * (dall[0] * gains[0]
                                 + dall[1] * gains[1]
                                 + dall[2] * gains[2]))
            rd = werr_out * fcbg_inv_prob[i] * acbg_inv_prob[n]
            if rd < best_rd:
                best_rd = rd
                best_acbg_idx = n
                best_fcbg_idx = gain_idxs[i]
    acb_idx[rate_idx] = best_acbg_idx
    fcb_idx[rate_idx] = max(0, min(max_gain_idx, best_fcbg_idx))
    return {"fcbgain": tbl["fcbgains_v"][fcb_idx[rate_idx]],
            "acb_idx": acb_idx, "fcb_idx": fcb_idx}


def distribute_fcb_surv(numsurv_in, max_pulses, tot_surv):
    numsurv = list(numsurv_in)
    if max_pulses <= 1:
        numsurv[0] = 1
        return numsurv
    for i in range(max_pulses):
        numsurv[i] = 1
    sum_surv = max_pulses
    extra_surv = tot_surv - max_pulses
    extra = min(trunc_div(extra_surv, max_pulses - 1),
                SMPL_FCB_SRV_MAX - 1)
    for i in range(max_pulses - 1):
        numsurv[i] += extra
    sum_surv += extra * (max_pulses - 1)
    ix = max_pulses - 2
    while sum_surv < tot_surv:
        if numsurv[ix] < SMPL_FCB_SRV_MAX:
            numsurv[ix] += 1
            sum_surv += 1
        ix -= 1
        if ix < 0:
            break
    return numsurv


def basis_fixture(fcb_subfrlen):
    """ACB basis fixture: signal and its shifted twin,
    padded to the pooled scratch length."""
    basis = [0.0] * (2 * SMPL_MAX_SF_LEN)
    sig = signal(fcb_subfrlen)
    for i in range(fcb_subfrlen):
        basis[i] = sig[i]
        basis[fcb_subfrlen + i] = sig[(i + 7) % fcb_subfrlen]
    return basis
