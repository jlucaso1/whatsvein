"""Independent model for parcel 11 slice 11ae: MLow
analysis candidates (analysis.rs tier 3).

Transcribed from the oracle pin, read not executed.
Float paths ride in f64 where the oracle uses f32;
pulse positions, counts and indices are exact.
"""
from __future__ import annotations

from models_11ab import lpc_interpol
from models_11ac import (
    EMPH_UV, EMPH_V, INTF_LEN, ORDER, SUBFR_COUNT,
    SUBFR_LEN, analysis_residual_subfr, autocorr,
    build_pulse_params, cc_fixture, lsf_interpol_search,
    silent_internal, unvoiced_pitch,
)
from models_11ad import (
    CelpFrameCtx, front_end_quantize, hp_fixture,
    predcoef_fixture, run_celp_subframes,
    voiced_decision_for_lag,
)
from models_11g import quant_nrg_res_4
from models_11x import signal

PIN = "162a04aa152007cdb9f7fe817dfd8aa6381cc9d2"
ANALYSIS_TOL = 1e-9
MAIN = 1


def unpack_pulses(celp_out):
    pulse_vec = [0] * INTF_LEN
    for sf in range(SUBFR_COUNT):
        out = celp_out[sf]
        for v in out["pulses"][:max(out["n_pulses"][MAIN],
                                     0)]:
            sign = 1 + 2 * (v >> 15)
            pos = v * sign - 1
            if 0 <= pos < SUBFR_LEN:
                pulse_vec[sf * SUBFR_LEN + pos] += sign
    return pulse_vec


def unvoiced_candidate(win, win_n, prev_nlsf, fe, cs):
    frame = win[ORDER:]
    r0 = autocorr(frame, 0)[0]
    if r0 <= 0.0:
        flat = [[1.0] + [0.0] * 16
                for _ in range(SUBFR_COUNT)]
        run_celp_subframes(
            cs, flat, [0.0] * INTF_LEN,
            [[0.0, 0.0]] * SUBFR_COUNT, cs.perc_corrs,
            EMPH_UV, 0)
        return silent_internal([8] * 16, cc_fixture())
    bgrid, bsym, brec, _pc = front_end_quantize(
        fe, 0, prev_nlsf)
    predcoefs, res_lpc, interpol_idx = \
        lsf_interpol_search(
            brec, fe["prev_lsfq"], win_n,
            cs.coded_as_active_voice)
    celp_out = run_celp_subframes(
        cs, predcoefs, res_lpc,
        [[0.0, 0.0]] * SUBFR_COUNT, cs.perc_corrs,
        EMPH_UV, 0)
    pulse_vec = unpack_pulses(celp_out)
    fcbg_idx = [celp_out[sf]["gain_idx"][MAIN]
                for sf in range(SUBFR_COUNT)]
    nrgres = []
    for sf in range(SUBFR_COUNT):
        res = res_lpc[sf * SUBFR_LEN:(sf + 1) * SUBFR_LEN]
        nrgres.append(sum(v * v for v in res) / SUBFR_LEN)
    nq = quant_nrg_res_4(nrgres)
    pp = build_pulse_params(pulse_vec)
    gains = {"gain_main": nq["frame_qi"],
             "gain_delta": nq["shape_qi"],
             "nrg_res": [fcbg_idx[sf]
                         if pp["subfr"][sf] > 0 else -1
                         for sf in range(4)]}
    return {
        "ip": {
            "lsf": {"stage1": 0, "grid": bgrid,
                    "stage2": bsym,
                    "extra": interpol_idx},
            "pulses": pp,
            "pitch": {"gain_idx": [0] * 4,
                      "filt_idx": [0] * 4,
                      "blockseg_idx": 0,
                      "laginds": [0] * 8},
            "gains": gains,
        },
        "stage1": 0, "grid": bgrid, "qsym": bsym,
        "pulse_vec": pulse_vec,
        "gain_q": nq["dbq_q14"],
        "pitch": unvoiced_pitch(), "silent": False,
    }


def voiced_candidate(win_n, prev_nlsf, fe, cs, vd):
    bgrid, bsym, brec, _pc = front_end_quantize(
        fe, 1, prev_nlsf)
    predcoefs, _ilsf = lpc_interpol(brec,
                                    fe["prev_lsfq"])
    res_lpc = [0.0] * INTF_LEN
    for sf in range(SUBFR_COUNT):
        r = analysis_residual_subfr(
            predcoefs[sf], win_n, sf)
        res_lpc[sf * SUBFR_LEN:(sf + 1) * SUBFR_LEN] = r
    celp_out = run_celp_subframes(
        cs, predcoefs, res_lpc, cs.block_lags,
        cs.perc_corrs, EMPH_V, 1)
    pulse_vec = unpack_pulses(celp_out)
    acbg = [min(max(celp_out[sf]["acb_idx"][MAIN], 0), 15)
            for sf in range(SUBFR_COUNT)]
    fcbg = [max(celp_out[sf]["gain_idx"][MAIN], 0)
            for sf in range(SUBFR_COUNT)]
    pp_pulses = build_pulse_params(pulse_vec)
    pp = dict(vd["pp"])
    pp["gain_idx"] = acbg
    pp["filt_idx"] = [fcbg[sf]
                      if pp_pulses["subfr"][sf] > 0
                      else -1 for sf in range(4)]
    return {
        "ip": {
            "lsf": {"stage1": 1, "grid": bgrid,
                    "stage2": bsym, "extra": 0},
            "pulses": pp_pulses,
            "pitch": pp,
            "gains": {"gain_main": 0, "gain_delta": 0,
                      "nrg_res": [0] * 4},
        },
        "stage1": 1, "grid": bgrid, "qsym": bsym,
        "pulse_vec": pulse_vec, "gain_q": [0] * 4,
        "pitch": vd["pitch"], "silent": False,
    }
