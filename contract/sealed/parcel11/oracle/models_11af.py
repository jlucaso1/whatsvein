"""Independent model for parcel 11 slice 11af: MLow
analysis entry points (analysis.rs completion).

Transcribed from the oracle pin, read not executed.
Float paths ride in f64 where the oracle uses f32;
indices, counts and symbols are exact.
"""
from __future__ import annotations

import math

from models_11ab import a2nlsf_16, lpc_analyze_with_f2
from models_11ab import window_lpc20
from models_11ac import INTF_LEN, ORDER, SUBFR_COUNT
from models_11ad import (
    CelpFrameCtx, build_ltp_buf, commit_candidate,
    compute_perc_corrs, replay_pitch_state,
    voiced_decision_for_lag,
)
from models_11ae import unvoiced_candidate, voiced_candidate
from models_11g import signal_mode
from models_11j import VadState
from models_11k import filt_arma2, get_hp_coefs
from models_11m import FrameSynth
from models_11u import pitch, synthetic_tables
from models_11v import fft_scratch_new
from models_11x import signal

PIN = "162a04aa152007cdb9f7fe817dfd8aa6381cc9d2"
ANALYSIS_TOL = 1e-9

LPC_HIST_LEN = 144
LPC_PRE = 96
WINNEXT_WB_LEN = 32
ENC_HP_FCORNER_HZ = 35.0
PITCH_LAG_MAX = 320
MAX_LTP_BUF_LEN = 659


def lsf_state_default():
    return {"prev_stage1": 0, "prev_match": False,
            "have_prev": False, "prev_gain_idx": 0,
            "prev_filt_idx": 0, "prev_lag": 0,
            "prev_frac_lag": 0, "prev_lag_samples": 0.0,
            "prev_lagblk": 0, "prev_lagidx": 0}


def advance_lsf_state(st, intf, stage1):
    st = dict(st)
    m = intf != 0 and stage1 == st["prev_stage1"]
    if not m:
        st["prev_gain_idx"] = -1
        st["prev_filt_idx"] = -1
        st["prev_lag"] = -1
        st["prev_frac_lag"] = -1
        st["prev_lagblk"] = -1
        st["prev_lagidx"] = -1
    st["prev_stage1"] = stage1
    st["prev_match"] = m
    st["have_prev"] = True
    return st


class EncoderState:
    def __init__(self):
        self.hist = []
        self.hp_coefs = None
        self.hp_state = [0.0] * 4
        self.celp = None
        self.perc = None
        self.perc_prev = []
        self.bitrate = None
        self.lpc_hist = []
        self.prev_lsfq = []
        self.prev_voiced = False
        self.vad = VadState()
        self.vuv = {"nrg_lo_bgn": 0.0, "nrg_hi_bgn": 0.0,
                    "voicing_prev": 0.0,
                    "last_lag_prev": 0.0}
        self.hp_pitch_hist = []
        self.ltp_buf = []
        self.pitch_est = {"prev_lag": 0.0,
                          "prev_pitch_corr": 0.0,
                          "prev_lagblk": -1,
                          "prev_lagidx": -1}
        self.lpc_fft = fft_scratch_new(512)


def analyze_internal(st, lstate, intf, win, win_n,
                     prev_nlsf, fe, cs):
    cs.perc_corrs = compute_perc_corrs(cs)
    build_ltp_buf(cs, cs.perc_corrs)
    pr = pitch(synthetic_tables(), cs.pitch_est,
               cs.ltp_buf, cs.f2,
               cs.coded_as_active_voice)
    lags8 = list(pr["lags"])
    lag_samples = pr["lags"][0]
    vstr, cs.vuv = signal_mode(
        pr["pitchcorr"], lags8, pr["avg_lag"],
        pr["harm_strength"], cs.f2, cs.sp_act_prob,
        cs.vuv)
    cs.voicing_strength = vstr
    is_voiced = vstr > 0.0 and cs.coded_as_active_voice
    lstate["prev_lag_samples"] = lag_samples \
        if is_voiced else 0.0
    if not is_voiced:
        cs.pitch_est["prev_lagblk"] = -1
        cs.pitch_est["prev_lagidx"] = -1
        lags8 = [0.0] * 8
    voiced_lstate = advance_lsf_state(
        dict(lstate), intf, 1)
    if is_voiced:
        vd = voiced_decision_for_lag(
            pr["blockseg_idx"], pr["laginds"], cs)
        chosen = voiced_candidate(
            win_n, prev_nlsf, fe, cs, vd)
        chosen_lstate = voiced_lstate
    else:
        chosen = unvoiced_candidate(
            win, win_n, prev_nlsf, fe, cs)
        chosen_lstate = None
    committed = commit_candidate(st, chosen, prev_nlsf)
    if chosen["stage1"] == 1:
        lstate.clear()
        lstate.update(chosen_lstate)
        replay_pitch_state(
            lstate, 4, chosen["ip"]["pulses"]["subfr"],
            chosen["ip"]["pitch"], synthetic_tables())
    else:
        adv = advance_lsf_state(lstate, intf,
                                chosen["stage1"])
        lstate.clear()
        lstate.update(adv)
    return chosen["ip"], committed, is_voiced


def analyze_frame_st(es, pcm):
    need = INTF_LEN * 3
    pcm = list(pcm[:need]) + [0.0] * max(
        0, need - len(pcm))
    vad_pcm = [max(-32768, min(32767, int(
        math.floor(s * 32768.0 + 0.5)
        if s >= 0 else math.ceil(s * 32768.0 - 0.5))))
        for s in pcm]
    vad = es.vad.process_packet(vad_pcm, INTF_LEN)
    sp_act_prob = vad["vad_results"]
    coded = vad["coded_as_active_voice"]
    speech = vad["speech_detected"]
    if es.hp_coefs is None:
        es.hp_coefs = get_hp_coefs(ENC_HP_FCORNER_HZ)
    hp_ma, hp_ar = es.hp_coefs
    hp, es.hp_state = filt_arma2(
        pcm, need, hp_ma, hp_ar, es.hp_state)
    x = [0.0] * (ORDER + need)
    if len(es.hist) >= ORDER:
        x[:ORDER] = es.hist[-ORDER:]
    for i in range(need):
        x[ORDER + i] = hp[i] * 32768.0
    shadow = FrameSynth()
    prev_nlsf = []
    lstate = lsf_state_default()
    if len(es.perc_prev) != 33:
        es.perc_prev = [0.0] * 33
    res_lead = ORDER + WINNEXT_WB_LEN
    xn = [0.0] * (res_lead + need)
    if len(es.hist) >= res_lead:
        for i in range(res_lead):
            xn[i] = es.hist[-res_lead + i] / 32768.0
    xn[res_lead:] = hp
    hp_full = [0.0] * (LPC_HIST_LEN + need
                       + WINNEXT_WB_LEN)
    if len(es.lpc_hist) == LPC_HIST_LEN:
        hp_full[:LPC_HIST_LEN] = es.lpc_hist
    hp_full[LPC_HIST_LEN:LPC_HIST_LEN + need] = hp
    hp_pitch_hist = list(es.hp_pitch_hist)
    if len(hp_pitch_hist) != PITCH_LAG_MAX:
        hp_pitch_hist = [0.0] * PITCH_LAG_MAX
    if len(es.ltp_buf) != MAX_LTP_BUF_LEN:
        es.ltp_buf = [0.0] * MAX_LTP_BUF_LEN
    prev_lsfq = list(es.prev_lsfq)
    prev_voiced = es.prev_voiced
    internal = []
    for f in range(3):
        base = ORDER + f * INTF_LEN
        win = x[base - ORDER:base + INTF_LEN]
        nbase = res_lead + f * INTF_LEN
        win_n = xn[nbase - res_lead:nbase + INTF_LEN]
        lpc_start = LPC_HIST_LEN - LPC_PRE + f * INTF_LEN
        lpcbuf = hp_full[lpc_start:lpc_start + 448]
        windowed = window_lpc20(lpcbuf, f < 2)
        a, f2 = lpc_analyze_with_f2(windowed, es.lpc_fft)
        nlsf = a2nlsf_16(a)
        cs = CelpFrameCtx(hp, intf=f,
                          sp_act_prob=sp_act_prob[f],
                          coded=coded)
        if es.celp is not None:
            cs.celp = es.celp
        if es.perc is not None:
            cs.perc = es.perc
        if es.bitrate is not None:
            cs.bitrate = es.bitrate
        cs.perc_prev = es.perc_prev
        cs.f2 = f2
        cs.vuv = es.vuv
        cs.hp_pitch_hist = hp_pitch_hist
        cs.ltp_buf = es.ltp_buf
        cs.pitch_est = es.pitch_est
        fe = {"a": a, "nlsf": nlsf,
              "prev_lsfq": prev_lsfq,
              "prev_voiced": prev_voiced, "intf": f}
        ip, nlsf_out, voiced_out = analyze_internal(
            shadow, lstate, f, win, win_n, prev_nlsf,
            fe, cs)
        es.celp = cs.celp
        es.perc = cs.perc
        es.bitrate = cs.bitrate
        es.perc_prev = cs.perc_prev
        es.vuv = cs.vuv
        es.ltp_buf = cs.ltp_buf
        es.pitch_est = cs.pitch_est
        prev_nlsf = list(nlsf_out)
        prev_lsfq = list(nlsf_out)
        prev_voiced = voiced_out
        internal.append(ip)
        if f == 2:
            es.pitch_est["prev_lagblk"] = -1
            es.pitch_est["prev_lagidx"] = -1
    es.hist = x[-(ORDER + WINNEXT_WB_LEN):]
    es.lpc_hist = hp[need - LPC_HIST_LEN:need]
    es.hp_pitch_hist = hp[need - PITCH_LAG_MAX:need]
    es.prev_lsfq = prev_lsfq
    es.prev_voiced = prev_voiced
    toc = 0x10 | (0x40 if speech else
                  0x02 if coded else 0)
    return {"toc": toc, "config": 0,
            "coded_as_active_voice": coded,
            "internal": internal}
