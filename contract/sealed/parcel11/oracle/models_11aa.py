"""Independent model for parcel 11 slice 11aa: MLow CELP
encode_subframe (smpl_celp.rs tier 6).

Transcribed from the oracle pin, read not executed.
Float paths ride in f64 where the oracle uses f32;
pulse positions, signs, counts and indices are exact.
Leaf helpers, tables, searches and gain quantization
reuse the sealed 11t/11w/11x/11y/11z models.
"""
from __future__ import annotations

from models_11t import (
    acb_dequant, acb_synthesize, pitch_sharp,
    syn_ltp_basis,
)
from models_11w import (
    SMPL_CB_ACBGAINS_HR_Q14, SMPL_CB_ACBGAINS_LR_Q14,
    dot_prod, filt_ar16, mult_symtoepl2, nrg, reverse,
    scale_vec_inplace, sub_vec,
)
from models_11x import (
    SMPL_CELP_IDX_FEC, SMPL_CELP_IDX_MAIN,
    SMPL_CELP_MAX_RATES, SMPL_LPC_ORDER,
    SMPL_MAX_PULSES_PER_SF, SMPL_MAX_SF_LEN, encoder_new,
    fcb_search, perc_filt_ma, signal,
)
from models_11y import fcb_search_deldec, scratch_new
from models_11z import (
    Encoder as GainEncoder, acbg_default, calc_acb_gain,
    calc_gains_v, fcb_synthesize, quant_gain_uv,
)

PIN = "162a04aa152007cdb9f7fe817dfd8aa6381cc9d2"
CELP_TOL = 1e-9

SMPL_MAX_L_RESP = 33
SMPL_LAG_SUBFRLEN = 40
SMPL_RATE_ACB_SCALE = 0.9
SMPL_PITCH_SHARPENING_COEF = 0.9881


class Encoder:
    """Persistent CelpEncoder state, explicit values."""

    def __init__(self, low_rate, perc_resp_len,
                 fcb_subfrlen, subfr_per_packet):
        base = encoder_new(low_rate, perc_resp_len,
                           fcb_subfrlen, subfr_per_packet)
        self.low_rate = low_rate
        self.perc_resp_len = perc_resp_len
        self.fcb_subfrlen = fcb_subfrlen
        self.subfr_per_packet = subfr_per_packet
        self.hanning_win = base["hanning_win"]
        self.sgntrs = base["sgntrs"]
        self.use_ma9 = base["use_ma9"]
        self.acb_state_len = base["acb_state_len"]
        self.state_wght_buf = [0.0] * (
            SMPL_MAX_SF_LEN + SMPL_LPC_ORDER)
        self.state_err_lpc_syn = [0.0] * SMPL_LPC_ORDER
        self.acb_state = [0.0] * base["acb_state_len_buf"]
        self.prev_acb_idx = [-1, -1]
        self.prev_fcb_idx = [-1, -1]
        self.subfr_cnt = 0
        self.ignore_zir = False
        self.fcbgain = 0.0
        self.imp_lpc_buf = [0.0] * (
            SMPL_MAX_SF_LEN + SMPL_LPC_ORDER)
        self.phi = [0.0] * SMPL_MAX_SF_LEN
        self.phi_flip = [0.0] * (2 * SMPL_MAX_SF_LEN)
        self.sc = scratch_new()

    def seed_state(self):
        """Deterministic non-zero ACB/ZIR history, shared
        with the sealed runner fixture."""
        sig = signal(len(self.acb_state))
        self.acb_state = [0.25 * x for x in sig]
        wght = signal(len(self.state_wght_buf))
        self.state_wght_buf = [0.1 * x for x in wght]
        err = signal(SMPL_LPC_ORDER)
        self.state_err_lpc_syn = [0.1 * x for x in err]


def _pad(x, n):
    return list(x) + [0.0] * (n - len(x))


def encode_subframe(enc, tbl, res_lpc, predcoef,
                    perc_wght_resp, lags,
                    subfr_importance, fcb_pulses_max,
                    surv):
    l_resp = enc.perc_resp_len
    fcb_subfrlen = enc.fcb_subfrlen
    voiced = lags[1] > 0.0

    enc.imp_lpc_buf = filt_ar16(
        perc_wght_resp, l_resp, predcoef, SMPL_LPC_ORDER,
        enc.imp_lpc_buf)
    for i in range(l_resp):
        enc.imp_lpc_buf[SMPL_LPC_ORDER + i] *= \
            enc.hanning_win[i]
    imp = enc.imp_lpc_buf[SMPL_LPC_ORDER:
                          SMPL_LPC_ORDER + l_resp]

    imp_lpc_rev = [0.0] * (2 * SMPL_MAX_L_RESP - 1)
    rev_base = SMPL_MAX_L_RESP - 1
    for i in range(l_resp):
        imp_lpc_rev[rev_base + i] = imp[l_resp - i - 1]
    phi = perc_filt_ma(enc.use_ma9, imp_lpc_rev, rev_base,
                       l_resp, imp, l_resp)
    phi = reverse(phi, l_resp)
    enc.phi = _pad(phi, SMPL_MAX_SF_LEN)
    enc.phi_flip = [0.0] * (2 * SMPL_MAX_SF_LEN)
    enc.phi_flip[SMPL_MAX_SF_LEN] = enc.phi[0]
    for i in range(l_resp + 1):
        enc.phi_flip[SMPL_MAX_SF_LEN - i] = enc.phi[i]
        enc.phi_flip[SMPL_MAX_SF_LEN + i] = enc.phi[i]

    res_lpc_pad = _pad(res_lpc[:fcb_subfrlen],
                       fcb_subfrlen + l_resp + 1)
    c_off = SMPL_MAX_SF_LEN - l_resp + 1
    d_lpc = _pad(mult_symtoepl2(enc.phi_flip[c_off:],
                                l_resp, res_lpc_pad,
                                fcb_subfrlen),
                 SMPL_MAX_SF_LEN)
    acbg = acbg_default(fcb_subfrlen)
    zir_lpc = [0.0] * SMPL_MAX_SF_LEN

    if not enc.ignore_zir:
        zir_tmp = [0.0] * (SMPL_MAX_SF_LEN
                           + SMPL_MAX_L_RESP - 1)
        zt = SMPL_MAX_L_RESP - 1
        ht_zir = [0.0] * (2 * SMPL_MAX_L_RESP - 1)
        ht = SMPL_MAX_L_RESP - 1
        state_len = max(SMPL_LPC_ORDER, l_resp - 1)
        for i in range(state_len):
            zir_tmp[zt - state_len + i] = enc.state_wght_buf[
                SMPL_LPC_ORDER
                + (fcb_subfrlen - state_len) + i]
        for nn in range(l_resp):
            res = zir_tmp[zt + nn]
            for i in range(16):
                res -= predcoef[16 - i] * \
                    zir_tmp[zt + nn - 16 + i]
            zir_tmp[zt + nn] = res
        zir = perc_filt_ma(enc.use_ma9, zir_tmp, zt,
                           l_resp, perc_wght_resp, l_resp)
        zir_lpc = _pad(zir, SMPL_MAX_SF_LEN)
        for i in range(l_resp):
            zir_tmp[zt + i] = zir_lpc[l_resp - i - 1]
        for i in range(l_resp - 1):
            zir_tmp[zt - (l_resp - 1) + i] = 0.0
        ht_vals = perc_filt_ma(enc.use_ma9, zir_tmp, zt,
                               l_resp, imp, l_resp)
        for i in range(l_resp):
            ht_zir[ht + i] = ht_vals[i]
        ht_rev = reverse(ht_zir[ht:ht + l_resp], l_resp)
        for i in range(l_resp):
            ht_zir[ht + i] = ht_rev[i]
        if voiced:
            acbg["werr_in"] = (
                dot_prod(d_lpc, 0, res_lpc, 0, fcb_subfrlen)
                + 2.0 * dot_prod(ht_zir, ht, res_lpc, 0,
                                 l_resp)
                + nrg(zir_lpc, l_resp))
        for i in range(l_resp):
            d_lpc[i] += ht_zir[ht + i]
    else:
        if voiced:
            acbg["werr_in"] = dot_prod(
                d_lpc, 0, res_lpc, 0, fcb_subfrlen)

    acb_basis = [0.0] * (SMPL_MAX_SF_LEN * 2)
    acb = [0.0] * SMPL_MAX_SF_LEN
    d_ltp = [0.0] * SMPL_MAX_SF_LEN
    acb_idx = [-1, -1]
    cb = (SMPL_CB_ACBGAINS_LR_Q14 if enc.low_rate
          else SMPL_CB_ACBGAINS_HR_Q14)

    if voiced:
        enc.acb_state, acb_basis = syn_ltp_basis(
            lags, fcb_subfrlen // SMPL_LAG_SUBFRLEN,
            enc.acb_state, enc.acb_state_len, acb_basis)
        gain_enc = GainEncoder(
            enc.low_rate, l_resp, fcb_subfrlen,
            enc.prev_acb_idx, enc.prev_fcb_idx)
        gain_enc.phi = enc.phi
        gain_enc.phi_flip = enc.phi_flip
        out = calc_acb_gain(gain_enc, tbl, l_resp,
                            acb_basis, d_lpc, acbg)
        acbg = out["acbg"]
        d_ltp = _pad(out["d_ltp"], SMPL_MAX_SF_LEN)
        acb_idx[SMPL_CELP_IDX_MAIN] = out["idx"]
        acb_gain = acb_dequant(
            cb, acb_idx[SMPL_CELP_IDX_MAIN])
        acb = _pad(acb_synthesize(fcb_subfrlen, acb_basis,
                                  acb_gain, 0.0),
                   SMPL_MAX_SF_LEN)
        acb_idx[SMPL_CELP_IDX_FEC] = \
            acb_idx[SMPL_CELP_IDX_MAIN]

    wtgt_tmp = [0.0] * (SMPL_MAX_SF_LEN
                        + 2 * SMPL_MAX_L_RESP - 1)
    wt = SMPL_MAX_L_RESP - 1
    for i in range(fcb_subfrlen):
        wtgt_tmp[wt + i] = res_lpc[i]
        if voiced:
            wtgt_tmp[wt + i] += -SMPL_RATE_ACB_SCALE * acb[i]
    wtgt = perc_filt_ma(enc.use_ma9, wtgt_tmp, wt,
                        fcb_subfrlen + l_resp, imp, l_resp)
    for i in range(l_resp):
        wtgt[i] += zir_lpc[i]
    nrg_wtgt = nrg(wtgt, fcb_subfrlen + l_resp)
    wnrg_per_pulse = [
        nrg_wtgt / (subfr_importance[r] + 1.0e-3)
        for r in range(SMPL_CELP_MAX_RATES)]
    i_lag = int(lags[(fcb_subfrlen // SMPL_LAG_SUBFRLEN)
                     - 1])

    n_pulses = [0, 0]
    gain_from_search = [0.0, 0.0]
    fcb_wnrg = [0.0, 0.0]
    pulses = [0] * (SMPL_CELP_MAX_RATES
                    * SMPL_MAX_PULSES_PER_SF)
    if fcb_pulses_max[SMPL_CELP_IDX_MAIN] > 0:
        target = d_ltp if voiced else d_lpc
        use_greedy = (
            fcb_pulses_max[SMPL_CELP_IDX_MAIN] - 1 > 0
            and surv[fcb_pulses_max[SMPL_CELP_IDX_MAIN]
                     - 2] == 1
            and not enc.low_rate)
        if use_greedy:
            out = fcb_search(
                target, l_resp, fcb_subfrlen, enc.phi,
                enc.phi_flip, wnrg_per_pulse,
                fcb_pulses_max, [0.0, 0.0], [0.0, 0.0],
                [0.0, 0.0])
        else:
            ps = SMPL_PITCH_SHARPENING_COEF * (
                1.0 if enc.low_rate else 0.0)
            out = fcb_search_deldec(
                enc, target, ps, i_lag, wnrg_per_pulse,
                fcb_pulses_max, surv)
        pulses = out["pulses"]
        n_pulses = out["n_pulses"]
        gain_from_search = out["gain_from_search"]
        fcb_wnrg = out["fcb_wnrg"]

    gain_idx = [-1, -1]
    fcbgain = 0.0
    exc_fcb = [0.0] * SMPL_MAX_SF_LEN
    for r in range(SMPL_CELP_MAX_RATES):
        raw = fcb_synthesize(
            fcb_subfrlen,
            pulses[r * SMPL_MAX_PULSES_PER_SF:
                   (r + 1) * SMPL_MAX_PULSES_PER_SF],
            n_pulses[r])
        exc_fcb = _pad(raw, SMPL_MAX_SF_LEN)
        if n_pulses[r] > 0:
            if voiced:
                if enc.low_rate:
                    exc_fcb = pitch_sharp(
                        exc_fcb, i_lag, fcb_subfrlen)
                gain_enc = GainEncoder(
                    enc.low_rate, l_resp, fcb_subfrlen,
                    enc.prev_acb_idx, enc.prev_fcb_idx)
                out = calc_gains_v(
                    gain_enc, tbl, fcb_wnrg[r],
                    gain_from_search[r], exc_fcb, d_lpc,
                    acbg, r, acb_idx, gain_idx)
                fcbgain = out["fcbgain"]
                acb_idx = out["acb_idx"]
                gain_idx = out["fcb_idx"]
            else:
                gain_idx[r] = quant_gain_uv(
                    gain_from_search[r])
                fcbgain = tbl["fcbgains_uv"][gain_idx[r]]
            exc_fcb = scale_vec_inplace(
                exc_fcb, fcb_subfrlen, fcbgain)

    exc_lpc = list(exc_fcb[:fcb_subfrlen])
    if voiced:
        acb_gain = acb_dequant(
            cb, acb_idx[SMPL_CELP_IDX_MAIN])
        acb = _pad(acb_synthesize(fcb_subfrlen, acb_basis,
                                  acb_gain, 0.0),
                   SMPL_MAX_SF_LEN)
        for i in range(fcb_subfrlen):
            exc_lpc[i] += acb[i]

    shifted = list(enc.acb_state)
    src = enc.acb_state[fcb_subfrlen:
                        enc.acb_state_len - fcb_subfrlen]
    shifted[:len(src)] = src
    write_off = enc.acb_state_len - 2 * fcb_subfrlen
    shifted[write_off:write_off + fcb_subfrlen] = exc_lpc
    enc.acb_state = shifted

    if not enc.ignore_zir:
        lpc_res_err = _pad(
            sub_vec(res_lpc, exc_lpc, fcb_subfrlen),
            SMPL_MAX_SF_LEN)
        for i in range(SMPL_LPC_ORDER):
            enc.state_wght_buf[i] = enc.state_err_lpc_syn[i]
        enc.state_wght_buf = filt_ar16(
            lpc_res_err, fcb_subfrlen, predcoef,
            SMPL_LPC_ORDER, enc.state_wght_buf)
        for i in range(SMPL_LPC_ORDER):
            enc.state_err_lpc_syn[i] = enc.state_wght_buf[
                SMPL_LPC_ORDER
                + (fcb_subfrlen - SMPL_LPC_ORDER) + i]

    enc.subfr_cnt += 1
    if enc.subfr_cnt == enc.subfr_per_packet:
        enc.prev_acb_idx = [-1, -1]
        enc.prev_fcb_idx = [-1, -1]
        enc.subfr_cnt = 0
    else:
        enc.prev_acb_idx = [
            acb_idx[r] if voiced else -1
            for r in range(SMPL_CELP_MAX_RATES)]
        enc.prev_fcb_idx = [
            gain_idx[r] if voiced else -1
            for r in range(SMPL_CELP_MAX_RATES)]
    enc.fcbgain = fcbgain

    return {"pulses": pulses, "n_pulses": n_pulses,
            "acb_idx": acb_idx, "gain_idx": gain_idx,
            "exc_lpc": exc_lpc}


def predcoef_fixture():
    return [1.0] + [(-0.5) ** (i + 1) / (i + 1)
                    for i in range(16)]


def perc_resp_fixture(l_resp):
    return [x * 0.5 for x in signal(l_resp)]


def res_fixture(fcb_subfrlen):
    return signal(fcb_subfrlen)
