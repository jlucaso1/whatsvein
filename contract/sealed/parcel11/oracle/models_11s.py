"""Independent models for parcel 11 slice 11s: MLow LSF
quantizer.

Written from the oracle file smpl_lsf_quant.rs at the pin,
read not executed. The codebook is an explicit input;
float paths ride in f64 where the oracle uses f32.
"""
from __future__ import annotations

import math

PIN = "162a04aa152007cdb9f7fe817dfd8aa6381cc9d2"
CASES: list[dict] = []
ORDER = 16
CENTROIDS = 16
PI = 3.1415927410125732


def add(kind: str, desc: str, **kw) -> None:
    CASES.append({"kind": kind, "desc": desc, **kw})


def sub_vec(y, z):
    return [y[i] - z[i] for i in range(ORDER)]


def dot_prod(a, b):
    s = 0.0
    for i in range(ORDER):
        s += a[i] * b[i]
    return s


def werr(x, y, w):
    s = 0.0
    for k in range(ORDER):
        e = x[k] - y[k]
        s += w[k] * e * e
    return s


def matrix_mult_transp_16(c, x, len_x=ORDER):
    y = [c[0][i] * x[0] for i in range(ORDER)]
    for j in range(1, len_x):
        for i in range(ORDER):
            y[i] += c[j][i] * x[j]
    return y


def get_maxi_k(x, k):
    used = [False] * len(x)
    idx = []
    for _ in range(k):
        best_i = -1
        best_v = -math.inf
        for i, v in enumerate(x):
            if used[i]:
                continue
            if v > best_v:
                best_v = v
                best_i = i
        if best_i < 0:
            idx.append(0)
        else:
            used[best_i] = True
            idx.append(best_i)
    return idx


def lsf_weights_spectral(a, lsf):
    lsfw = []
    for i in range(ORDER):
        e_re = math.cos(lsf[i])
        e_im = math.sin(lsf[i])
        acc_re = 1.0
        acc_im = 0.0
        ep_re, ep_im = e_re, e_im
        for j in range(1, ORDER):
            acc_re += ep_re * a[j]
            acc_im -= ep_im * a[j]
            ep_re, ep_im = (ep_re * e_re - ep_im * e_im,
                            ep_re * e_im + ep_im * e_re)
        acc_re += ep_re * a[ORDER]
        acc_im -= ep_im * a[ORDER]
        lsfw.append(acc_re * acc_re + acc_im * acc_im)
    scale = 1.0 / min(lsfw)
    return [1.0 / math.sqrt(v * scale) for v in lsfw]


def lsf_weights_laroia(lsf):
    inv = [0.0] * (ORDER + 1)
    inv[0] = 1.0 / max(lsf[0], 1e-3)
    for i in range(1, ORDER):
        inv[i] = 1.0 / max(lsf[i] - lsf[i - 1], 1e-3)
    inv[ORDER] = 1.0 / max(PI - lsf[ORDER - 1], 1e-3)
    return [inv[i] + inv[i + 1] for i in range(ORDER)]


def lsf_min_dist(lsfs, min_dist):
    lsfs = list(lsfs)
    n = ORDER
    d = [0.0] * (n + 1)
    d[0] = lsfs[0] - min_dist[0]
    for i in range(1, n):
        d[i] = (lsfs[i] - lsfs[i - 1]) - min_dist[i]
    d[n] = (PI - lsfs[n - 1]) - min_dist[n]

    def find_min():
        m, mi = d[0], 0
        for i in range(1, n + 1):
            if d[i] < m:
                m, mi = d[i], i
        return m, mi

    dm, min_ix = find_min()
    if dm > 0.0:
        return lsfs
    for k in range(1000):
        delta = k * 1.0e-6 - dm
        d[min_ix] += delta
        if min_ix == 0:
            d[1] -= delta
        elif min_ix == n:
            d[n - 1] -= delta
        else:
            delta *= 0.5
            d[min_ix - 1] -= delta
            d[min_ix + 1] -= delta
        dm, min_ix = find_min()
        if dm >= 0.0:
            lsfs[0] = d[0] + min_dist[0]
            for i in range(1, n):
                lsfs[i] = lsfs[i - 1] + (d[i] + min_dist[i])
            return lsfs
    return lsfs


def rot_apply_wght(rot, lsf):
    lsfw = [math.sqrt(v) for v in lsf_weights_laroia(lsf)]
    we = [[rot[i][j] * (1.0 / lsfw[j]) for j in range(ORDER)]
          for i in range(ORDER)]
    wie = [[0.0] * ORDER for _ in range(ORDER)]
    for i in range(ORDER):
        for j in range(ORDER):
            wie[j][i] = rot[i][j] * lsfw[j]
    return we, wie


def vq_temp(lsf, cbhalf, cb_cinv, cond, surv):
    err = []
    for s in range(CENTROIDS):
        err.append(-dot_prod(sub_vec(cbhalf[s], lsf),
                             cb_cinv[s]))
    if cond is not None:
        err.append(-dot_prod(
            sub_vec(cond["st1_cbhalf"], lsf),
            cond["st1_cb_cinv"]))
    return get_maxi_k(err, surv)


def sign(a):
    return 1 if a > 0 else (0 if a == 0 else -1)


def round_half_away(x):
    return math.floor(x + 0.5) if x >= 0 else math.ceil(x - 0.5)


def lsf_quant_core(cb, a, nlsf, voiced, low_rate, cond,
                   rd_w_adj, surv):
    st1 = cb["st1"][voiced]
    st2v = cb["st2"][voiced][low_rate]
    min_qi = cb["min_qi"][voiced][low_rate]
    max_qi = cb["max_qi"][voiced][low_rate]
    min_dist = cb["min_dist_v"] if voiced == 1 \
        else cb["min_dist_uv"]
    lsf = list(nlsf[:ORDER])
    wlsf = lsf_weights_spectral(a, lsf)
    qstep = cb["qstep"][voiced][low_rate]
    qstep_cond = qstep * 0.8999999761581421
    qim1 = vq_temp(lsf, st1["cbhalf"], st1["cb_cinv"], cond,
                   surv)
    rd_best = math.inf
    out_qi = [0] * (ORDER + 1)
    out_qlsf = [0.0] * ORDER
    for s1 in range(surv):
        qi1 = qim1[s1]
        is_cond = qi1 == CENTROIDS
        if is_cond:
            lsfq1 = [v * 2.0 for v in cond["st1_cbhalf"]]
            wie_ptr = cond["st1_wie"]
            we_ptr = cond["st1_we"]
        else:
            lsfq1 = [v * 2.0 for v in st1["cbhalf"][qi1]]
            wie_ptr = st1["wie"][qi1]
            we_ptr = st1["we"][qi1]
        qerr = matrix_mult_transp_16(
            wie_ptr, sub_vec(lsf, lsfq1))
        inv_qstep = 1.0 / (qstep_cond if is_cond else qstep)
        qerr = [q * inv_qstep for q in qerr]
        bits = st1["bits_cond"][qi1] if cond is not None \
            else st1["bits"][qi1]
        alt = [0] * ORDER
        abs_qerr = [0.0] * ORDER
        qres = [0.0] * ORDER
        qi2 = [0] * ORDER
        st2 = st2v[qi1]
        for i in range(ORDER):
            qi2_ = round_half_away(qerr[i])
            mn, mx = min_qi[qi1][i], max_qi[qi1][i]
            qi2_ = min(max(qi2_, mn), mx)
            qerr[i] -= qi2_
            alt[i] = sign(qerr[i])
            if (qi2_ == mx and alt[i] > 0) or \
                    (qi2_ == mn and alt[i] < 0):
                abs_qerr[i] = -1.0
            else:
                abs_qerr[i] = abs(qerr[i])
            qi2_ -= mn
            bits += st2["num_bits"][i][qi2_]
            qres[i] = st2["qlvls"][i][qi2_]
            qi2[i] = qi2_
        i_alt = get_maxi_k(abs_qerr, surv)
        lsfq = matrix_mult_transp_16(we_ptr, qres)
        lsfq = [lsfq[i] + lsfq1[i] for i in range(ORDER)]
        surv2 = surv - s1
        ind_chgd = -1
        bits_orig = bits
        lsfq_base = list(lsfq)
        cur_bits = bits
        for s2 in range(surv2):
            lsfq = lsf_min_dist(lsfq, min_dist)
            w = werr(lsf, lsfq, wlsf)
            rd = 0.5 * ORDER * math.log2(w) * rd_w_adj \
                + cur_bits if w > 0 else -math.inf
            if rd < rd_best:
                rd_best = rd
                out_qi = [qi1] + list(qi2)
                out_qlsf = list(lsfq)
            if s2 == surv2 - 1 or abs_qerr[i_alt[s2]] < 0.25:
                break
            if s2 > 0:
                qi2[ind_chgd] -= alt[ind_chgd]
            ind_chgd = i_alt[s2]
            ic = ind_chgd
            qi2_old = qi2[ic]
            qi2[ic] += alt[ic]
            qi2_new = qi2[ic]
            diff = st2["qlvls"][ic][qi2_new] \
                - st2["qlvls"][ic][qi2_old]
            lsfq = [lsfq_base[i] + diff * we_ptr[ic][i]
                    for i in range(ORDER)]
            cur_bits = bits_orig \
                + st2["num_bits"][ic][qi2_new] \
                - st2["num_bits"][ic][qi2_old]
    return {"qi": out_qi, "qlsf": out_qlsf}


def lsf_quant(cb, a, nlsf, voiced, low_rate, rd_w_adj, surv):
    return lsf_quant_core(cb, a, nlsf, voiced, low_rate, None,
                          rd_w_adj, surv)


def lsf_quant_cond(cb, a, nlsf, lsfq_prev, voiced, low_rate,
                   rd_w_adj, surv):
    st1 = cb["st1"][voiced]
    mean = cb["mean_v"] if voiced == 1 else cb["mean_uv"]
    reg = cb["reg_cond"][voiced]
    prev = [lsfq_prev[i] + reg * (mean[i] - lsfq_prev[i])
            for i in range(ORDER)]
    cond = {
        "st1_cbhalf": [0.5 * v for v in prev],
        "st1_cb_cinv": matrix_mult_transp_16(st1["c_inv"], prev),
    }
    we, wie = rot_apply_wght(st1["rotcond"][low_rate], prev)
    cond["st1_we"], cond["st1_wie"] = we, wie
    return lsf_quant_core(cb, a, nlsf, voiced, low_rate, cond,
                          rd_w_adj, surv)


def synthetic_cb():
    st1 = []
    for v in range(2):
        st1.append({
            "cbhalf": [[0.02 * (c + 1) + 0.09 * (i + 1)
                        + 0.01 * v for i in range(16)]
                       for c in range(16)],
            "c_inv": [[0.5 if i == j else 0.01 * (i - j)
                       for j in range(16)] for i in range(16)],
            "bits_cond": [1.0 + 0.1 * k for k in range(17)],
            "rotcond": [[[1.0 if i == j else 0.02 * (lr + 1)
                          for j in range(16)]
                         for i in range(16)] for lr in range(2)],
            "cb_cinv": [[0.03 * c - 0.01 * i for i in range(16)]
                        for c in range(16)],
            "we": [[[0.9 if i == j else 0.01 for j in range(16)]
                    for i in range(16)] for _ in range(16)],
            "bits": [2.0 + 0.05 * k for k in range(16)],
            "wie": [[[1.1 if i == j else 0.02 for j in range(16)]
                     for i in range(16)] for _ in range(16)],
        })
    st2 = [[[{"num_qlvls": [6] * 16,
              "qlvls": [[(k - 2) * 0.05 for k in range(6)]
                        for _ in range(16)],
              "num_bits": [[1.0 + 0.2 * k for k in range(6)]
                           for _ in range(16)]}
             for _c in range(17)]
            for _lr in range(2)] for _v in range(2)]
    return {
        "st1": st1,
        "st2": st2,
        "min_qi": [[[[-2] * 16 for _c in range(17)]
                    for _lr in range(2)] for _v in range(2)],
        "max_qi": [[[[3] * 16 for _c in range(17)]
                    for _lr in range(2)] for _v in range(2)],
        "qstep": [[0.1, 0.2], [0.15, 0.25]],
        "mean_v": [0.1 + 0.09 * i for i in range(16)],
        "mean_uv": [0.05 + 0.09 * i for i in range(16)],
        "reg_cond": [0.5, 0.25],
        "min_dist_v": [0.01] * 17,
        "min_dist_uv": [0.01] * 17,
    }
