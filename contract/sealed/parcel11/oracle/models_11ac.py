"""Independent model for parcel 11 slice 11ac: MLow
analysis shapes and leaf helpers (analysis.rs tier 1).

Transcribed from the oracle pin, read not executed.
Float paths ride in f64 where the oracle uses f32;
pulse counts, runs, symbols and indices are exact.
CC gain reconstruction, gain_lin, LPC interpolation and
perc ac2a reuse the sealed 11m/11q/11ab/11v models.
"""
from __future__ import annotations

import math

from models_11ab import lpc_interpol_idx
from models_11m import gain_lin
from models_11q import cc_gain_recon_at, cc_nrg_step
from models_11v import perc_ac2a
from models_11x import signal

PIN = "162a04aa152007cdb9f7fe817dfd8aa6381cc9d2"
ANALYSIS_TOL = 1e-9

ORDER = 16
INTF_LEN = 320
SUBFR_LEN = 80
SUBFR_COUNT = 4
PERC_R_LEN = 33
PERC_REG = 0.0010000000474974513
EMPH_UV = [-0.55, -0.6]
EMPH_V = [-0.72, -0.77]
VOICED_NORM_GAIN = 1.0


def unvoiced_pitch():
    return {"voiced": False, "lag_subfr": [0.0] * 4,
            "norm_gain": 0.0}


def autocorr(x, order):
    n = len(x)
    r = []
    for lag in range(order + 1):
        s = 0.0
        for i in range(lag, n):
            s += x[i] * x[i - lag]
        r.append(s)
    return r


def build_pulse_params(pulse):
    pos_per = INTF_LEN // 4
    subfr = []
    for sf in range(4):
        subfr.append(sum(abs(pulse[n]) for n in range(
            sf * pos_per, (sf + 1) * pos_per)))
    mag_runs = []
    signs = []
    for sf in range(4):
        if subfr[sf] <= 0:
            continue
        base_pos = pos_per * sf
        run_pos = base_pos
        first = True
        for p in range(base_pos, base_pos + pos_per):
            magv = pulse[p]
            if magv == 0:
                continue
            mag = abs(magv)
            m = p - base_pos if first else p - run_pos
            mag_runs.append(m)
            run_pos = p
            if mag > 1:
                mag_runs.extend([0] * (mag - 1))
            signs.append(-1 if magv < 0 else 1)
            first = False
    sign_syms = []
    p = 0
    while p < len(signs):
        nbits = min(len(signs) - p, 15)
        sym = 0
        for q in range(nbits):
            bit = 1 if signs[p + q] > 0 else 0
            sym |= bit << (nbits - 1 - q)
        sign_syms.append({"sym": sym, "nbits": nbits})
        p += nbits
    return {"total": sum(subfr), "subfr": subfr,
            "mag_runs": mag_runs, "sign_syms": sign_syms}


def cc_gain_recon(t, p4, idx):
    base = 0xF35F0 if p4 else 0xF3970
    return cc_gain_recon_at(t, (base + idx * 2) & 0xFFFFFFFF)


def rate_control_gains(cc, target_linear):
    cb1 = cc_nrg_step(cc, 2)
    best_d = math.inf
    bgm = bgd = bgq = 0
    for gm in range(84):
        base7 = gm * cb1 - 0x154000
        for gd in range(98):
            cbv = cc_gain_recon(cc, True, 4 * gd)
            gq = base7 + (cbv << 4)
            d = abs(gain_lin(gq) - target_linear)
            if d < best_d:
                best_d = d
                bgm, bgd, bgq = gm, gd, gq
    return bgm, bgd, bgq


def silent_internal(synth_val_lens, cc):
    sym = [n // 2 for n in synth_val_lens]
    gm, gd, _ = rate_control_gains(cc, 0.0)
    return {
        "ip": {
            "lsf": {"stage1": 0, "grid": 0, "stage2": sym,
                    "extra": 0},
            "pulses": {"total": 0, "subfr": [0] * 4,
                       "mag_runs": [], "sign_syms": []},
            "pitch": {"gain_idx": [0] * 4,
                      "filt_idx": [0] * 4,
                      "blockseg_idx": 0,
                      "laginds": [0] * 8},
            "gains": {"gain_main": gm, "gain_delta": gd,
                      "nrg_res": [-1] * 4},
        },
        "stage1": 0, "grid": 0, "qsym": sym,
        "pulse_vec": [0] * INTF_LEN, "gain_q": [0] * 4,
        "pitch": unvoiced_pitch(), "silent": True,
    }


def analysis_residual_subfr(a_syn, win_n, sf):
    res = []
    for n in range(SUBFR_LEN):
        idx = ORDER + sf * SUBFR_LEN + n
        acc = win_n[idx]
        for j in range(1, ORDER + 1):
            acc += a_syn[j] * win_n[idx - j]
        res.append(acc)
    return res


def lsf_interpol_search(brec, prev_lsfq, win_n,
                        coded_as_active_voice):
    def residual_for(idx):
        predcoefs, _ = lpc_interpol_idx(
            brec, prev_lsfq, idx)
        res = [0.0] * INTF_LEN
        sum_rms = 0.0
        for sf in range(SUBFR_COUNT):
            r = analysis_residual_subfr(
                predcoefs[sf], win_n, sf)
            nrg = sum(v * v for v in r)
            sum_rms += math.sqrt(nrg + 1e-30)
            res[sf * SUBFR_LEN:(sf + 1) * SUBFR_LEN] = r
        return predcoefs, res, sum_rms

    pc0, res0, rms0 = residual_for(0)
    if not coded_as_active_voice:
        return pc0, res0, 0
    pc1, res1, rms1 = residual_for(1)
    if rms1 < rms0 * 0.998:
        return pc1, res1, 1
    return pc0, res0, 0


def perc_corrs_to_wght(corrs, emph, resp_len):
    out = []
    for sf in range(SUBFR_COUNT):
        response = [0.0] * 32
        vals = perc_ac2a(corrs[sf], PERC_R_LEN, emph[0],
                         resp_len, PERC_REG)
        for i in range(resp_len):
            response[i] = vals[i]
        out.append(response)
    return out


def cc_fixture():
    """Synthetic CC gain-reconstruction table shared with
    the sealed runner: base at the p4 table address."""
    gain_recon = []
    for i in range(512):
        gain_recon.append(((i * 37) % 2001) - 1000)
    return {"gain_recon": gain_recon,
            "gain_recon_base": 0xF35F0}


def pulse_fixture():
    pulse = [0] * INTF_LEN
    for pos, v in ((0, 1), (3, -2), (79, 1), (80, -1),
                   (160, 3), (200, -1), (319, 1)):
        pulse[pos] = v
    return pulse


def corrs_fixture():
    return [[abs(x) + 0.01 for x in signal(PERC_R_LEN)]
            for _ in range(SUBFR_COUNT)]
