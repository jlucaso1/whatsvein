"""Independent model for parcel 11 slice 11y: MLow CELP
delayed-decision FCB search (smpl_celp.rs tier 4).

Transcribed from the oracle pin, read not executed.
Float paths ride in f64 where the oracle uses f32;
pulse positions, signs, counts and signatures are exact.
Leaf helpers reuse the sealed 11w/11x models.
"""
from __future__ import annotations

import copy

from models_11w import celp_q, get_maxi_k
from models_11x import (
    MASK64, SMPL_CELP_IDX_FEC, SMPL_CELP_IDX_MAIN,
    SMPL_CELP_MAX_RATES, SMPL_MAX_PULSES_PER_SF,
    SMPL_MAX_SF_LEN, calc_d_abs_and_sign, encoder_new,
    non_zero_range, phi_col_offset, phi_fixture, signal,
)

PIN = "162a04aa152007cdb9f7fe817dfd8aa6381cc9d2"
CELP_TOL = 1e-9
SMPL_CELP_MAX_NUMSURV = 8


def fcb_default():
    return {"wnrg": 0.0, "n_pulses": 0, "pos_new": 0,
            "sign_new": 0.0, "sgntr": 0, "fcb_state_idx": 0}


def fcb_state_new():
    return {"pulse_positions": [0] * SMPL_MAX_SF_LEN,
            "pulse_signs": [0.0] * SMPL_MAX_SF_LEN,
            "num": [0.0] * SMPL_MAX_SF_LEN,
            "den": [0.0] * SMPL_MAX_SF_LEN}


def scratch_new():
    return {
        "states_read": [fcb_state_new()
                        for _ in range(SMPL_CELP_MAX_NUMSURV)],
        "states_write": [fcb_state_new()
                         for _ in range(SMPL_CELP_MAX_NUMSURV)],
        "fcbs": [fcb_default()
                 for _ in range(SMPL_CELP_MAX_NUMSURV)],
        "fcbs_size": 0,
        "fcb_candidates": [fcb_default() for _ in range(
            SMPL_CELP_MAX_NUMSURV * SMPL_CELP_MAX_NUMSURV)],
        "fcb_candidates_size": 0,
        "unique_sgntr": [0] * (SMPL_CELP_MAX_NUMSURV
                               * SMPL_CELP_MAX_NUMSURV),
        "unique_sgntr_size": 0,
        "q": [0.0] * SMPL_MAX_SF_LEN,
        "dd_den": [0.0] * SMPL_MAX_SF_LEN,
        "d_new": [0.0] * SMPL_MAX_SF_LEN,
    }


class Encoder:
    def __init__(self, perc_resp_len, fcb_subfrlen):
        base = encoder_new(False, perc_resp_len,
                           fcb_subfrlen, 4)
        self.perc_resp_len = perc_resp_len
        self.fcb_subfrlen = fcb_subfrlen
        self.sgntrs = base["sgntrs"]
        self.phi, self.phi_flip = phi_fixture()
        self.sc = scratch_new()


def is_unique(sc, sgntr):
    return sgntr not in sc["unique_sgntr"][
        :sc["unique_sgntr_size"]]


def add_pulse(enc, fcb_idx_in, d_abs, d_sign, numsurv,
              idx, lag, pitch_sharp):
    sc = enc.sc
    n = enc.fcb_subfrlen
    fcb = sc["fcbs"][fcb_idx_in]
    fcb_pos_new = fcb["pos_new"]
    fcb_sign_new = fcb["sign_new"]
    fcb_n_pulses = fcb["n_pulses"]
    fcb_state_idx = fcb["fcb_state_idx"]
    fcb_sgntr_base = fcb["sgntr"]
    read_st = sc["states_read"][fcb_state_idx]
    write_st = sc["states_write"][idx]
    np = fcb_n_pulses
    add = d_abs[fcb_pos_new]
    for i in range(n):
        write_st["num"][i] = read_st["num"][i] + add
        write_st["den"][i] = read_st["den"][i]
    if pitch_sharp == 0.0:
        nz0, nz1 = non_zero_range(
            fcb_pos_new, enc.perc_resp_len, n)
        col_off = phi_col_offset(fcb_pos_new)
        d_den = 0.0
        for i in range(np):
            pos = read_st["pulse_positions"][i]
            sgn = read_st["pulse_signs"][i]
            d_den += enc.phi_flip[col_off + pos] * sgn
        d_den *= 2.0 * fcb_sign_new
        d_den += enc.phi_flip[col_off + fcb_pos_new]
        for i in range(n):
            write_st["den"][i] += d_den
        for i in range(nz0, nz1):
            write_st["den"][i] += (
                2.0 * fcb_sign_new * d_sign[i]
                * enc.phi_flip[col_off + i])
    else:
        d_den = 0.0
        g1 = 1.0
        pos = fcb_pos_new
        while pos < n:
            col_off = phi_col_offset(pos)
            for i in range(np):
                pulse_pos = read_st["pulse_positions"][i]
                pulse_sgn = read_st["pulse_signs"][i]
                g2 = g1
                pos2 = pulse_pos
                while pos2 < n:
                    d_den += (g2
                              * enc.phi_flip[col_off + pos2]
                              * pulse_sgn)
                    g2 *= pitch_sharp
                    pos2 += lag
            g1 *= pitch_sharp
            pos += lag
        d_den *= 2.0 * fcb_sign_new
        g1 = 1.0
        pos1 = fcb_pos_new
        while pos1 < n:
            col_off = phi_col_offset(pos1)
            g2 = g1
            pos2 = fcb_pos_new
            while pos2 < n:
                d_den += g2 * enc.phi_flip[col_off + pos2]
                g2 *= pitch_sharp
                pos2 += lag
            g1 *= pitch_sharp
            pos1 += lag
        for i in range(n):
            write_st["den"][i] += d_den
        for i in range(n):
            sc["dd_den"][i] = 0.0
        g1 = 1.0
        pos = fcb_pos_new
        while pos < n:
            nz0, nz1 = non_zero_range(
                pos, enc.perc_resp_len, n)
            col_off = phi_col_offset(pos)
            g2 = g1
            k = 0
            while k < n:
                start_i = max(nz0 - k, 0)
                end_i = min(n - k, nz1 - k)
                for i in range(start_i, end_i):
                    sc["dd_den"][i] += (
                        g2 * enc.phi_flip[col_off + i + k])
                g2 *= pitch_sharp
                k += lag
            g1 *= pitch_sharp
            pos += lag
        for i in range(n):
            write_st["den"][i] += (
                2.0 * fcb_sign_new * d_sign[i]
                * sc["dd_den"][i])
    for i in range(np):
        write_st["pulse_positions"][i] = \
            read_st["pulse_positions"][i]
        write_st["pulse_signs"][i] = \
            read_st["pulse_signs"][i]
    write_st["pulse_positions"][np] = fcb_pos_new
    write_st["pulse_signs"][np] = fcb_sign_new
    new_n_pulses = fcb_n_pulses + 1
    q = celp_q(write_st["num"], write_st["den"], n)
    for i in range(n):
        sc["q"][i] = q[i]
    sort_ix = get_maxi_k(sc["q"], n, numsurv)
    for i in range(numsurv):
        pos = sort_ix[i]
        sgntr = (fcb_sgntr_base + enc.sgntrs[pos]) & MASK64
        if is_unique(sc, sgntr):
            cand = {"wnrg": sc["q"][pos],
                    "n_pulses": new_n_pulses,
                    "pos_new": pos,
                    "sign_new": d_sign[pos],
                    "sgntr": sgntr,
                    "fcb_state_idx": idx}
            cs = sc["fcb_candidates_size"]
            sc["fcb_candidates"][cs] = cand
            sc["fcb_candidates_size"] += 1
            us = sc["unique_sgntr_size"]
            sc["unique_sgntr"][us] = sgntr
            sc["unique_sgntr_size"] += 1


def check_if_better_deldec(enc, fcbs_idx, best, nrg_thr,
                           wnrg_per_pulse):
    nrg_thr += wnrg_per_pulse
    fcb = enc.sc["fcbs"][fcbs_idx]
    if fcb["wnrg"] > nrg_thr:
        best[0] = copy.deepcopy(fcb)
        best[1] = copy.deepcopy(
            enc.sc["states_read"][fcb["fcb_state_idx"]])
        return fcb["wnrg"]
    return nrg_thr


def check_if_better_deldec_cand(enc, cand_idx, best,
                                nrg_thr, wnrg_per_pulse):
    nrg_thr += wnrg_per_pulse
    fcb = enc.sc["fcb_candidates"][cand_idx]
    if fcb["wnrg"] > nrg_thr:
        best[0] = copy.deepcopy(fcb)
        best[1] = copy.deepcopy(
            enc.sc["states_read"][fcb["fcb_state_idx"]])
        return fcb["wnrg"]
    return nrg_thr


def fcb_search_deldec(enc, d, pitch_sharp, lag,
                      wnrg_per_pulse, fcb_pulses_max, surv):
    sc = enc.sc
    n = enc.fcb_subfrlen
    sc["fcbs_size"] = 0
    sc["fcb_candidates_size"] = 0
    sc["unique_sgntr_size"] = 0
    d_abs = [0.0] * SMPL_MAX_SF_LEN
    d_sign = [0.0] * SMPL_MAX_SF_LEN
    phi0 = enc.phi[0]
    if pitch_sharp != 0.0 and 0 < lag < n:
        for i in range(n):
            sc["d_new"][i] = d[i]
        for j in range(n):
            g = pitch_sharp
            i = lag + j
            while i < n:
                sc["d_new"][j] += g * d[i]
                g *= pitch_sharp
                i += lag
        abs_v, sign_v = calc_d_abs_and_sign(sc["d_new"], n)
    else:
        abs_v, sign_v = calc_d_abs_and_sign(d, n)
        pitch_sharp = 0.0
    for i in range(n):
        d_abs[i] = abs_v[i]
        d_sign[i] = sign_v[i]
    best = [[fcb_default(), fcb_state_new()],
            [fcb_default(), fcb_state_new()]]
    nrg_thr = [0.0, 0.0]
    st = sc["states_write"][0]
    for i in range(n):
        st["num"][i] = d_abs[i]
    if pitch_sharp == 0.0:
        for i in range(n):
            st["den"][i] = phi0 + 1e-16
    else:
        offset = n - 1
        i = n - 1
        while i >= 0:
            res = 1e-16
            g_1 = 1.0
            j = i
            while j < n:
                col_off = phi_col_offset(j)
                g_2 = 1.0
                k = i
                while k < n:
                    res += (g_1 * g_2
                            * enc.phi_flip[col_off + k])
                    g_2 *= pitch_sharp
                    k += lag
                g_1 *= pitch_sharp
                j += lag
            length = min(lag, offset + 1)
            for jj in range(length):
                st["den"][offset - jj] = res
            offset -= length
            i -= lag
    sc["states_read"], sc["states_write"] = \
        sc["states_write"], sc["states_read"]
    if pitch_sharp == 0.0:
        for i in range(n):
            sc["q"][i] = sc["states_read"][0]["num"][i]
    else:
        q = celp_q(sc["states_read"][0]["num"],
                   sc["states_read"][0]["den"], n)
        for i in range(n):
            sc["q"][i] = q[i]
    sort_ix = get_maxi_k(sc["q"], n, surv[0])
    sc["fcbs_size"] = 0
    for i in range(surv[0]):
        pos = sort_ix[i]
        fcb = {
            "sgntr": enc.sgntrs[pos],
            "pos_new": pos,
            "sign_new": d_sign[pos],
            "wnrg": (sc["states_read"][0]["num"][pos]
                     * sc["states_read"][0]["num"][pos]
                     / sc["states_read"][0]["den"][pos]),
            "n_pulses": 0,
            "fcb_state_idx": 0,
        }
        sc["fcbs"][sc["fcbs_size"]] = fcb
        sc["fcbs_size"] += 1
    nrg_thr[SMPL_CELP_IDX_MAIN] = check_if_better_deldec(
        enc, 0, best[SMPL_CELP_IDX_MAIN],
        nrg_thr[SMPL_CELP_IDX_MAIN],
        wnrg_per_pulse[SMPL_CELP_IDX_MAIN])
    if fcb_pulses_max[SMPL_CELP_IDX_FEC] > 0:
        nrg_thr[SMPL_CELP_IDX_FEC] = \
            check_if_better_deldec(
                enc, 0, best[SMPL_CELP_IDX_FEC],
                nrg_thr[SMPL_CELP_IDX_FEC],
                wnrg_per_pulse[SMPL_CELP_IDX_FEC])
    if fcb_pulses_max[SMPL_CELP_IDX_MAIN] > 1:
        for pulse_nr in range(
                2, fcb_pulses_max[SMPL_CELP_IDX_MAIN]):
            sc["fcb_candidates_size"] = 0
            sc["unique_sgntr_size"] = 0
            fcbs_size = sc["fcbs_size"]
            for i in range(fcbs_size):
                add_pulse(enc, i, d_abs, d_sign,
                          surv[pulse_nr - 1], i, lag,
                          pitch_sharp)
            sc["states_read"], sc["states_write"] = \
                sc["states_write"], sc["states_read"]
            cand_size = sc["fcb_candidates_size"]
            for i in range(cand_size):
                sc["q"][i] = sc["fcb_candidates"][i]["wnrg"]
            sort_c = get_maxi_k(sc["q"], cand_size,
                                surv[pulse_nr - 1])
            sc["fcbs_size"] = 0
            for i in range(surv[pulse_nr - 1]):
                c = copy.deepcopy(
                    sc["fcb_candidates"][sort_c[i]])
                sc["fcbs"][sc["fcbs_size"]] = c
                sc["fcbs_size"] += 1
            nrg_thr[SMPL_CELP_IDX_MAIN] = \
                check_if_better_deldec(
                    enc, 0, best[SMPL_CELP_IDX_MAIN],
                    nrg_thr[SMPL_CELP_IDX_MAIN],
                    wnrg_per_pulse[SMPL_CELP_IDX_MAIN])
            if (fcb_pulses_max[SMPL_CELP_IDX_FEC]
                    >= pulse_nr):
                nrg_thr[SMPL_CELP_IDX_FEC] = \
                    check_if_better_deldec(
                        enc, 0, best[SMPL_CELP_IDX_FEC],
                        nrg_thr[SMPL_CELP_IDX_FEC],
                        wnrg_per_pulse[SMPL_CELP_IDX_FEC])
        sc["fcb_candidates_size"] = 0
        sc["unique_sgntr_size"] = 0
        fcbs_size = sc["fcbs_size"]
        for i in range(fcbs_size):
            add_pulse(enc, i, d_abs, d_sign, 1, i, lag,
                      pitch_sharp)
        sc["states_read"], sc["states_write"] = \
            sc["states_write"], sc["states_read"]
        best_idx = 0
        max_wnrg = sc["fcb_candidates"][0]["wnrg"]
        for i in range(1, sc["fcb_candidates_size"]):
            if sc["fcb_candidates"][i]["wnrg"] > max_wnrg:
                max_wnrg = sc["fcb_candidates"][i]["wnrg"]
                best_idx = i
        nrg_thr[SMPL_CELP_IDX_MAIN] = \
            check_if_better_deldec_cand(
                enc, best_idx, best[SMPL_CELP_IDX_MAIN],
                nrg_thr[SMPL_CELP_IDX_MAIN],
                wnrg_per_pulse[SMPL_CELP_IDX_MAIN])
    pulses = [0] * (SMPL_CELP_MAX_RATES
                    * SMPL_MAX_PULSES_PER_SF)
    n_pulses = [0, 0]
    wnrg = [0.0, 0.0]
    gain_from_search = [0.0, 0.0]
    fcb_wnrg = [0.0, 0.0]
    for r in range(SMPL_CELP_IDX_FEC,
                   SMPL_CELP_IDX_MAIN + 1):
        best_fcb, best_state = best[r]
        for i in range(best_fcb["n_pulses"]):
            position = best_state["pulse_positions"][i]
            pulses[r * SMPL_MAX_PULSES_PER_SF + i] = (
                1 + position
                if best_state["pulse_signs"][i] > 0.0
                else -(1 + position))
        pulses[r * SMPL_MAX_PULSES_PER_SF
               + best_fcb["n_pulses"]] = (
            1 + best_fcb["pos_new"]
            if best_fcb["sign_new"] > 0.0
            else -(1 + best_fcb["pos_new"]))
        if best_fcb["wnrg"] > 0.0:
            wnrg[r] = best_fcb["wnrg"]
            pn = best_fcb["pos_new"]
            gain_from_search[r] = (best_state["num"][pn]
                                   / best_state["den"][pn])
            fcb_wnrg[r] = best_state["den"][pn]
            n_pulses[r] = best_fcb["n_pulses"] + 1
        else:
            wnrg[r] = 0.0
            gain_from_search[r] = 0.0
            fcb_wnrg[r] = 0.0
            n_pulses[r] = 0
    return {"pulses": pulses, "n_pulses": n_pulses,
            "wnrg": wnrg,
            "gain_from_search": gain_from_search,
            "fcb_wnrg": fcb_wnrg}
