"""Independent models for parcel 11 slice 11r: MLow LSF
seed build.

Written from the oracle file smpl_lsf_seed.rs at the pin,
read not executed. Seed fields are explicit inputs; blob
load and the test-only JSON parser stay out. Float paths
ride in f64 where the oracle uses f32, with the oracle
constants carried at f32 precision.
"""
from __future__ import annotations

import math
import struct

from models_11p import dcmf_to_cmf

PIN = "162a04aa152007cdb9f7fe817dfd8aa6381cc9d2"
CASES: list[dict] = []

ORDER = 16
CENTROIDS = 16
ST2_LEN = 9593


def f32(x: float) -> float:
    return struct.unpack("<f", struct.pack("<f", x))[0]


CB_MIN = [f32(-0.5873778), f32(-0.24721986)]
CB_SCALE = [f32(1.3145164e-5), f32(7.226229e-6)]
CINV_MIN = [f32(-3.5960955e-5), f32(-2.778548e-5)]
CINV_SCALE = [f32(1.8589316e-9), f32(1.2180106e-9)]
ROT_MIN = [f32(-0.9124832), f32(-0.8455929)]
ROT_SCALE = [f32(0.006554049), f32(0.0069253775)]
ROT_COND_MIN = [f32(-0.67291605), f32(-0.8248211)]
ROT_COND_SCALE = [f32(0.0052386564), f32(0.0064186584)]
ST2_QLVLS_MIN = f32(-0.45)
ST2_QLVLS_SCALE = f32(0.0034478905)
QSTEP_COND_MULT = f32(0.9)
PI_F32 = f32(math.pi)


def add(kind: str, desc: str, **kw) -> None:
    CASES.append({"kind": kind, "desc": desc, **kw})


def rows(flat, outer, inner):
    return [list(flat[i * inner:(i + 1) * inner])
            for i in range(outer)]


def qi_4d(flat):
    out = []
    p = 0
    for _ in range(2):
        a = []
        for _ in range(2):
            b = []
            for _ in range(17):
                b.append([x - 256 if x >= 128 else x
                          for x in flat[p:p + ORDER]])
                p += ORDER
            a.append(b)
        out.append(a)
    return out


def reshape(seed: dict) -> dict:
    rot_8 = []
    p = 0
    for _ in range(2):
        centroids = []
        for _ in range(CENTROIDS):
            mat = []
            for _ in range(ORDER):
                mat.append(list(seed["rot_8"][p:p + ORDER]))
                p += ORDER
            centroids.append(mat)
        rot_8.append(centroids)
    rot_cond_8 = []
    p = 0
    for _ in range(2):
        lr = []
        for _ in range(2):
            mat = []
            for _ in range(ORDER):
                mat.append(
                    list(seed["rot_cond_8"][p:p + ORDER]))
                p += ORDER
            lr.append(mat)
        rot_cond_8.append(lr)
    cb_16 = []
    p = 0
    for _ in range(2):
        centroids = []
        for _ in range(CENTROIDS):
            centroids.append(
                [x & 0xFFFF
                 for x in seed["cb_16"][p:p + ORDER]])
            p += ORDER
        cb_16.append(centroids)
    return {
        "cb_16": cb_16,
        "cinv_16": rows([x & 0xFFFF for x in seed["cinv_16"]],
                        2, 136),
        "rot_8": rot_8,
        "rot_cond_8": rot_cond_8,
        "mean": rows(seed["mean"], 2, ORDER),
        "cmf": rows([x & 0xFFFF for x in seed["cmf"]], 2, 17),
        "cmf_cond": rows(
            [x & 0xFFFF for x in seed["cmf_cond"]], 2, 18),
        "min_dist": rows(seed["min_dist"], 2, 17),
        "reg_cond": list(seed["reg_cond"]),
        "st2_min_qi": qi_4d(seed["st2_min_qi"]),
        "st2_max_qi": qi_4d(seed["st2_max_qi"]),
        "qstep": rows(seed["qstep"], 2, 2),
        "st2_all_qlvls_8": list(seed["st2_all_qlvls_8"]),
        "st2_all_qlvl_dcmfs": list(seed["st2_all_qlvl_dcmfs"]),
        "lsf_sel": rows([x & 0xFFFF for x in seed["lsf_sel"]],
                        3, 3),
        "lsf_extra": [x & 0xFFFF for x in seed["lsf_extra"]],
    }


def matrix_mult_transp_16(c, x):
    y = [c[0][i] * x[0] for i in range(ORDER)]
    for j in range(1, ORDER):
        for i in range(ORDER):
            y[i] += c[j][i] * x[j]
    return y


def laroia(lsf):
    inv = [0.0] * (ORDER + 1)
    inv[0] = 1.0 / max(lsf[0], 1e-3)
    for i in range(1, ORDER):
        inv[i] = 1.0 / max(lsf[i] - lsf[i - 1], 1e-3)
    inv[ORDER] = 1.0 / max(PI_F32 - lsf[ORDER - 1], 1e-3)
    return [inv[i] + inv[i + 1] for i in range(ORDER)]


def rot_apply_wght(rot, lsf):
    lsfw = [math.sqrt(v) for v in laroia(lsf)]
    lsfw_inv = [1.0 / v for v in lsfw]
    we = [[rot[i][j] * lsfw_inv[j] for j in range(ORDER)]
          for i in range(ORDER)]
    wie = [[0.0] * ORDER for _ in range(ORDER)]
    for i in range(ORDER):
        for j in range(ORDER):
            wie[j][i] = rot[i][j] * lsfw[j]
    return we, wie


def cmf_to_bits(cmf):
    den = float(cmf[-1])
    return [-math.log2((cmf[i + 1] - cmf[i]) / den)
            for i in range(len(cmf) - 1)]


def unpack8_16x16(packed, scale, minimum):
    return [[minimum + packed[i][j] * scale
             for j in range(ORDER)] for i in range(ORDER)]


def build_lsf(seed: dict) -> dict:
    s = reshape(seed)
    st1 = []
    synth_centroids = [[], []]
    synth_matrices = [[], []]
    synth_grid16_matrices = [[], []]
    for voiced in range(2):
        c_inv = [[0.0] * ORDER for _ in range(ORDER)]
        p = 0
        for i in range(ORDER):
            for j in range(i + 1):
                v = CINV_MIN[voiced] + CINV_SCALE[voiced] \
                    * s["cinv_16"][voiced][p]
                c_inv[i][j] = v
                c_inv[j][i] = v
                p += 1
        cbhalf = [[0.0] * ORDER for _ in range(CENTROIDS)]
        cb_cinv = []
        we_all = []
        wie_all = []
        for c in range(CENTROIDS):
            lsf_cb = []
            for i in range(ORDER):
                v = CB_MIN[voiced] \
                    + s["cb_16"][voiced][c][i] * CB_SCALE[voiced] \
                    + s["mean"][voiced][i]
                lsf_cb.append(v)
                cbhalf[c][i] = v * 0.5
            cb_cinv.append(matrix_mult_transp_16(c_inv, lsf_cb))
            rot = unpack8_16x16(s["rot_8"][voiced][c],
                                 ROT_SCALE[voiced],
                                 ROT_MIN[voiced])
            we, wie = rot_apply_wght(rot, lsf_cb)
            we_all.append(we)
            wie_all.append(wie)
        rotcond = [unpack8_16x16(s["rot_cond_8"][voiced][lr],
                                 ROT_COND_SCALE[voiced],
                                 ROT_COND_MIN[voiced])
                   for lr in range(2)]
        st1.append({
            "cbhalf": cbhalf,
            "c_inv": c_inv,
            "bits_cond": cmf_to_bits(s["cmf_cond"][voiced]),
            "rotcond": rotcond,
            "cb_cinv": cb_cinv,
            "we": we_all,
            "bits": cmf_to_bits(s["cmf"][voiced]),
            "wie": wie_all,
        })
        synth_centroids[voiced] = [list(r) for r in cbhalf]
        synth_matrices[voiced] = we_all
        synth_grid16_matrices[voiced] = [
            [v for row in rotcond[lr] for v in row]
            for lr in range(2)]

    qlvls_flat = [0.0] * ST2_LEN
    numqlvls = []
    qoff = []
    cmf_slices = []
    numbits_slices = []
    q_ptr = 0
    q8_ptr = 0
    dcmf_ptr = 0
    for voiced in range(2):
        nq_v, qoff_v, cmf_v, nb_v = [], [], [], []
        for lr in range(2):
            nq_lr, qoff_lr, cmf_lr, nb_lr = [], [], [], []
            for c in range(CENTROIDS + 1):
                qstep = s["qstep"][voiced][lr]
                if c == CENTROIDS:
                    qstep = qstep * QSTEP_COND_MULT
                nq_c, qoff_c, cmf_c, nb_c = [], [], [], []
                for i in range(ORDER):
                    min_qi = s["st2_min_qi"][voiced][lr][c][i]
                    max_qi = s["st2_max_qi"][voiced][lr][c][i]
                    num_qlvls = max_qi - min_qi + 1
                    nq_c.append(num_qlvls)
                    qoff_c.append(q_ptr)
                    for lvl in range(num_qlvls):
                        q8 = s["st2_all_qlvls_8"][q8_ptr]
                        qlvls_flat[q_ptr] = (
                            ST2_QLVLS_MIN
                            + ST2_QLVLS_SCALE * q8
                            + lvl + min_qi) * qstep
                        q_ptr += 1
                        q8_ptr += 1
                    dcmf = s["st2_all_qlvl_dcmfs"][
                        dcmf_ptr:dcmf_ptr + num_qlvls]
                    cmf = dcmf_to_cmf(dcmf)
                    cmf_c.append(cmf)
                    nb_c.append(cmf_to_bits(cmf))
                    dcmf_ptr += num_qlvls
                nq_lr.append(nq_c)
                qoff_lr.append(qoff_c)
                cmf_lr.append(cmf_c)
                nb_lr.append(nb_c)
            nq_v.append(nq_lr)
            qoff_v.append(qoff_lr)
            cmf_v.append(cmf_lr)
            nb_v.append(nb_lr)
        numqlvls.append(nq_v)
        qoff.append(qoff_v)
        cmf_slices.append(cmf_v)
        numbits_slices.append(nb_v)

    st2 = []
    valtables = []
    lsf_stage2 = []
    for voiced in range(2):
        st2_v, vt_v, s2_v = [], [], []
        for lr in range(2):
            st2_lr, vt_lr, s2_lr = [], [], []
            for c in range(CENTROIDS + 1):
                qlvls = []
                for i in range(ORDER):
                    n = numqlvls[voiced][lr][c][i]
                    off = qoff[voiced][lr][c][i]
                    qlvls.append(qlvls_flat[off:off + n])
                st2_lr.append({
                    "num_qlvls": numqlvls[voiced][lr][c],
                    "qlvls": qlvls,
                    "num_bits": numbits_slices[voiced][lr][c],
                })
                vt_lr.append(qlvls)
                s2_lr.append(cmf_slices[voiced][lr][c])
            st2_v.append(st2_lr)
            vt_v.append(vt_lr)
            s2_v.append(s2_lr)
        st2.append(st2_v)
        valtables.append(vt_v)
        lsf_stage2.append(s2_v)

    return {
        "consumed": [q_ptr, q8_ptr, dcmf_ptr],
        "synth": {
            "valtables": valtables,
            "centroids": synth_centroids,
            "matrices": synth_matrices,
            "min_spacing": [s["min_dist"][1], s["min_dist"][0]],
            "grid16_w": [s["mean"][1], s["mean"][0]],
            "grid16_alpha": s["reg_cond"],
            "grid16_matrices": synth_grid16_matrices,
        },
        "tables": {
            "lsf_sel": s["lsf_sel"],
            "lsf_grid": {
                "match1": s["cmf_cond"][1],
                "match1_alt": s["cmf_cond"][0],
                "match0": s["cmf"][0],
                "match0_alt": s["cmf"][1],
            },
            "lsf_stage2": lsf_stage2,
            "lsf_extra": s["lsf_extra"],
        },
        "cb": {
            "st1": st1,
            "st2": st2,
            "min_qi": s["st2_min_qi"],
            "max_qi": s["st2_max_qi"],
            "qstep": s["qstep"],
            "mean_v": s["mean"][1],
            "mean_uv": s["mean"][0],
            "reg_cond": s["reg_cond"],
            "min_dist_v": s["min_dist"][1],
            "min_dist_uv": s["min_dist"][0],
        },
    }
