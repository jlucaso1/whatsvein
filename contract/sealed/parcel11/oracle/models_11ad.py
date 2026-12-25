"""Independent model for parcel 11 slice 11ad: MLow
analysis frame context (analysis.rs tier 2).

Transcribed from the oracle pin, read not executed.
Float paths ride in f64 where the oracle uses f32;
indices, counts and symbols are exact. CELP encode,
perc model, bitrate controller, LSF quantization and
synth reuse the sealed 11aa/11v/11s/11m models.
"""
from __future__ import annotations

from models_11aa import Encoder, encode_subframe
from models_11ac import (
    EMPH_UV, EMPH_V, INTF_LEN, PERC_R_LEN, SUBFR_COUNT,
    SUBFR_LEN, perc_corrs_to_wght, unvoiced_pitch,
)
from models_11m import FrameSynth, nlsf2a, reconstruct_nlsf
from models_11m import synth_internal_frame
from models_11s import lsf_quant, lsf_quant_cond, synthetic_cb
from models_11v import controller_control, perc_model
from models_11w import tables_build
from models_11x import signal
from models_11z import distribute_fcb_surv

PIN = "162a04aa152007cdb9f7fe817dfd8aa6381cc9d2"
ANALYSIS_TOL = 1e-9

PERC_RESP_LEN = 32
FCB_SUBFRLEN = 80
FCB_TOT_SURV_20MS_MAX = 100
MAX_PULSES_PER_SF = 40
MAIN_BIT_RATE = 20000
COMPLEXITY = 8
LSF_SURV = 6
LSF_RDW_ADJ = 1.1952286
PERC_EMPH_PITCH = -0.82
PITCH_PERC_RESP_LEN = 17
PITCH_LAG_MAX = 320
MAX_LTP_BUF_LEN = 659
PITCH_LOOKAHEAD = 7
WINNEXT_WB_LEN = 32

PI_SYNTH = 3.1415927410125
SYNTH_VAL = [[(s - 3.5) * 0.01 * (k + 1) / 16.0
              for s in range(8)] for k in range(16)]
SYNTH_CENTROID = [(k + 1) * PI_SYNTH / 34.0
                  for k in range(16)]
SYNTH_MATRIX = [[0.5 if c == r else 0.01
                 for r in range(16)] for c in range(16)]
SYNTH_MIN_SPACING = [0.01] * 17
SYNTH_GRID16_W = [(k + 1) * PI_SYNTH / 17.0
                  for k in range(16)]
SYNTH_GRID16_ALPHA = 0.25
SYNTH_GRID16_MATRIX = [0.5 if i % 17 == 0 else 0.001
                       for i in range(256)]


def synth_args():
    return (SYNTH_VAL, SYNTH_CENTROID, SYNTH_MATRIX,
            SYNTH_MIN_SPACING, SYNTH_GRID16_W,
            SYNTH_GRID16_ALPHA, SYNTH_GRID16_MATRIX)


def predcoef_fixture():
    return [1.0] + [(-0.5) ** (i + 1) / (i + 1)
                    for i in range(16)]


class CelpFrameCtx:
    def __init__(self, hp_n, intf=0, sp_act_prob=0.9,
                 coded=True, voicing_strength=-1.0):
        from models_11v import controller_new
        from models_11v import perc_model_state_new
        self.celp = Encoder(False, PERC_RESP_LEN,
                            FCB_SUBFRLEN, 12)
        self.perc = perc_model_state_new()
        self.perc_prev = []
        self.bitrate = controller_new()
        self.hp_n = hp_n
        self.intf = intf
        self.sp_act_prob = sp_act_prob
        self.coded_as_active_voice = coded
        self.f2 = [0.0] * 257
        self.voicing_strength = voicing_strength
        self.vuv = {"nrg_lo_bgn": 0.0, "nrg_hi_bgn": 0.0,
                    "voicing_prev": 0.0,
                    "last_lag_prev": 0.0}
        self.hp_pitch_hist = []
        self.ltp_buf = [0.0] * MAX_LTP_BUF_LEN
        self.pitch_est = {"prev_lag": 0.0,
                          "prev_pitch_corr": 0.0,
                          "prev_lagblk": -1,
                          "prev_lagidx": -1}
        self.perc_corrs = []
        self.block_lags = [[0.0, 0.0]] * SUBFR_COUNT


def run_celp_subframes(cs, predcoefs, res_lpc, block_lags,
                       perc_corrs, emph, voiced):
    perc_wght = perc_corrs_to_wght(
        perc_corrs, emph, PERC_RESP_LEN)
    wnrgs = []
    for sf in range(SUBFR_COUNT):
        res = res_lpc[sf * SUBFR_LEN:(sf + 1) * SUBFR_LEN]
        wnrgs.append(sum((v * 32768.0) ** 2 for v in res))
    enc = {"internal_sample_rate": 16000,
           "payload_size_ms": 60, "fec_bit_rate": 0,
           "main_bit_rate": MAIN_BIT_RATE,
           "complexity": COMPLEXITY,
           "use_fec_rate_compensation": 0, "use_dtx": 0,
           "sub_frame_importance_factor": 1.0}
    outs = []
    tbl = tables_build()
    for sf in range(SUBFR_COUNT):
        wnrg = wnrgs[sf]
        wnrg_next = wnrgs[sf + 1] \
            if sf + 1 < SUBFR_COUNT else wnrgs[sf]
        nonflatness = 0.0 if voiced != 0 else 2.0
        max_pulses, importance = controller_control(
            cs.bitrate, enc, 0,
            1 if cs.coded_as_active_voice else 0,
            cs.sp_act_prob, nonflatness,
            cs.voicing_strength, voiced, wnrg, wnrg_next,
            0, 320, 80)
        numsurv = [1] * MAX_PULSES_PER_SF
        tot_surv = 1000 * (FCB_TOT_SURV_20MS_MAX
                           * FCB_SUBFRLEN) // (20 * 16000)
        numsurv = distribute_fcb_surv(
            numsurv, max_pulses[1], tot_surv)
        lags = [block_lags[sf][0], block_lags[sf][1],
                block_lags[sf][1]]
        res = res_lpc[sf * SUBFR_LEN:(sf + 1) * SUBFR_LEN]
        outs.append(encode_subframe(
            cs.celp, tbl, res, predcoefs[sf],
            perc_wght[sf], lags, importance, max_pulses,
            numsurv))
    return outs


def compute_perc_corrs(cs):
    frame_ms = 20
    shorter = 32
    corrs = [None] * SUBFR_COUNT
    sf = 1
    while sf < SUBFR_COUNT:
        start = cs.intf * INTF_LEN + (sf - 1) * SUBFR_LEN
        xlen = 2 * SUBFR_LEN + shorter
        xsubfr = [cs.hp_n[start + i]
                  if start + i < len(cs.hp_n) else 0.0
                  for i in range(xlen)]
        is_last = 1 if (cs.intf == 2
                        and sf == SUBFR_COUNT - 1) else 0
        r = perc_model(cs.perc, xsubfr, xlen, frame_ms,
                       is_last, PERC_R_LEN)
        even = [0.5 * (r[i] + (cs.perc_prev[i]
                               if i < len(cs.perc_prev)
                               else 0.0))
                for i in range(PERC_R_LEN)]
        corrs[sf - 1] = even
        cs.perc_prev = list(r)
        corrs[sf] = r
        sf += 2
    return corrs


def build_ltp_buf(cs, perc_corrs):
    resp_pitch = perc_corrs_to_wght(
        perc_corrs, [PERC_EMPH_PITCH, PERC_EMPH_PITCH],
        PITCH_PERC_RESP_LEN)
    max_len = MAX_LTP_BUF_LEN
    look = PITCH_LOOKAHEAD
    framelen = INTF_LEN
    keep = max_len - framelen - look
    cs.ltp_buf[:keep] = cs.ltp_buf[framelen:
                                   framelen + keep]
    frame_start = cs.intf * INTF_LEN - WINNEXT_WB_LEN
    hist = PITCH_LAG_MAX

    def sample(rel):
        idx = frame_start + rel
        if idx >= 0:
            return cs.hp_n[idx] \
                if idx < len(cs.hp_n) else 0.0
        if len(cs.hp_pitch_hist) == hist:
            k = idx + hist
            return cs.hp_pitch_hist[k] if k >= 0 else 0.0
        return 0.0

    w_origin = max_len - SUBFR_COUNT * SUBFR_LEN - look
    for i in range(SUBFR_COUNT):
        coef = resp_pitch[i]
        for n in range(SUBFR_LEN):
            pos = i * SUBFR_LEN + n
            res = sample(pos)
            for j in range(1, PITCH_PERC_RESP_LEN):
                res += coef[j] * sample(pos - j)
            cs.ltp_buf[w_origin + i * SUBFR_LEN + n] = res
    coef = resp_pitch[SUBFR_COUNT - 1]
    for n in range(look):
        pos = framelen + n
        res = sample(pos)
        for j in range(1, PITCH_PERC_RESP_LEN):
            res += coef[j] * sample(pos - j)
        cs.ltp_buf[max_len - look + n] = res


def voiced_decision_for_lag(blockseg_idx, laginds, cs):
    block_lags8 = [min(laginds[b] * 0.5 + 32.0, 320.0)
                   for b in range(8)]
    for sf in range(SUBFR_COUNT):
        cs.block_lags[sf] = [block_lags8[2 * sf],
                             block_lags8[2 * sf + 1]]
    mean_lag = sum(block_lags8) / 8.0
    pp = {"gain_idx": [5] * 4, "filt_idx": [0] * 4,
          "blockseg_idx": blockseg_idx,
          "laginds": list(laginds)}
    pitch = {"voiced": True,
             "lag_subfr": [mean_lag] * 4,
             "norm_gain": 1.0}
    return {"pp": pp, "pitch": pitch,
            "lags8": block_lags8}


def pitch_tables_fixture():
    return {"blocksegs": [{"nblocks": 2,
                           "blocks": [3, 7],
                           "seglens": [4, 4]}]}


def replay_pitch_state(st, p3, subfr_counts, pp, tab):
    for sf in range(min(p3, 4)):
        st["prev_gain_idx"] = pp["gain_idx"][sf]
        if subfr_counts[sf] > 0:
            st["prev_filt_idx"] = pp["filt_idx"][sf]
    seg = tab["blocksegs"][pp["blockseg_idx"]]
    st["prev_lagblk"] = seg["blocks"][seg["nblocks"] - 1]
    st["prev_lagidx"] = pp["laginds"][7]
    return st


def front_end_quantize(fe, voiced, prev_nlsf):
    cb = synthetic_cb()
    cond = (fe["prev_voiced"] == (voiced != 0)) \
        and fe["intf"] > 0
    if cond and len(fe["prev_lsfq"]) == 16:
        res = lsf_quant_cond(
            cb, fe["a"], fe["nlsf"], fe["prev_lsfq"],
            voiced, 0, LSF_RDW_ADJ, LSF_SURV)
    else:
        res = lsf_quant(cb, fe["a"], fe["nlsf"], voiced,
                        0, LSF_RDW_ADJ, LSF_SURV)
    grid = res["qi"][0]
    stage2 = res["qi"][1:17]
    committed = reconstruct_nlsf(
        grid, stage2, prev_nlsf, *synth_args())
    predcoef = nlsf2a(committed)
    predcoef[0] = 1.0
    return grid, stage2, committed, predcoef


def commit_candidate(st, cand, prev_nlsf):
    if cand["silent"]:
        nlsf = reconstruct_nlsf(
            cand["ip"]["lsf"]["grid"],
            cand["ip"]["lsf"]["stage2"], prev_nlsf,
            *synth_args())
        synth_internal_frame(
            st, cand["ip"]["lsf"]["grid"],
            cand["ip"]["lsf"]["stage2"], prev_nlsf,
            [0] * INTF_LEN, cand["gain_q"], False,
            [0.0] * 4, 0.0, *synth_args())
        return nlsf
    _out, nlsf = synth_internal_frame(
        st, cand["grid"], cand["qsym"], prev_nlsf,
        cand["pulse_vec"], cand["gain_q"],
        cand["pitch"]["voiced"],
        cand["pitch"]["lag_subfr"],
        cand["pitch"]["norm_gain"], *synth_args())
    return nlsf


def hp_fixture():
    return signal(960)
