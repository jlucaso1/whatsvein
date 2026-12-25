#!/usr/bin/env python3
"""Sealed-check runner for parcel 11 slice 11ae.

Generates one Blood harness with exactly one test per
appended check in the sealed fixture, executing the
candidate in the verifier overlay, then runs `blood test`
on it. Synthetic signals, LSF codebook and synth tables
regenerate from the same formulas the seal script used.
Indices, counts and symbols are exact. Until
integration assigns the prefix, fixture ids are
provisional (P11-11ae-NN); the runner does not depend
on them.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

P = "parcel11_voip"
TOL = "0.000000001"

PRELUDE = f"""namespace {P}.sealed11ae

priv fn close(a: f64, b: f64) -> bool {{
    std.f64.abs(a - b) <= {TOL}
}}

priv fn signal(n: u64) -> Vec<f64> {{
    let out: Vec<f64> = []
    for i in 0..n {{
        let a = ((i * 37) % 101).to_i64() - 50
        out.push(a.to_f64() / 50.0)
    }}
    out
}}

priv fn scaled(n: u64, scale: f64) -> Vec<f64> {{
    let out = signal(n)
    for i in 0..n {{
        out[i] = out[i] * scale
    }}
    out
}}

priv fn lsf() -> Vec<f64> {{
    let out: Vec<f64> = []
    for i in 0..16 {{
        out.push((i + 1).to_f64()
            * {P}.SMPL_LPC_PI / 17.0)
    }}
    out
}}

priv fn predcoef() -> Vec<f64> {{
    let out: Vec<f64> = [1.0]
    for i in 0..16 {{
        out.push(std.f64.pow(-0.5, (i + 1).to_f64())
            / (i + 1).to_f64())
    }}
    out
}}

priv fn cc() -> {P}.SmplCcTables {{
    let gain_recon: Vec<i64> = []
    for i in 0..512 {{
        gain_recon.push(((i * 37) % 2001).to_i64() - 1000)
    }}
    {P}.SmplCcTables {{
        nrgres_gain4: [],
        nrgres_gain2: [],
        nrgres_shape2: [],
        nrgres_shape4: [],
        fcbg_offset: [],
        acbgains_hr: [],
        acbgains_lr: [],
        fcbgains_v: [],
        fcbgains_v_delta: [],
        acbgains_cb_hr_q14: [],
        acbgains_cb_lr_q14: [],
        gain_recon: gain_recon,
        gain_recon_base: 996848,
        n_pulse_cmfs: [],
        split_cmfs: [],
        runlen: [],
    }}
}}

priv fn cb() -> {P}.SmplLsfCbBuilt {{
    let st1: Vec<{P}.SmplLsfSt1> = []
    for v in 0..2 {{
        let cbhalf: Vec<Vec<f64>> = []
        let cb_cinv: Vec<Vec<f64>> = []
        let we: Vec<Vec<Vec<f64>>> = []
        let wie: Vec<Vec<Vec<f64>>> = []
        for c in 0..16 {{
            let half: Vec<f64> = []
            let cinv_row: Vec<f64> = []
            for i in 0..16 {{
                half.push(0.005 * c.to_f64()
                    + 0.085 * (i + 1).to_f64()
                    + 0.01 * v.to_f64())
                cinv_row.push(0.03 * c.to_f64()
                    - 0.01 * i.to_f64())
            }}
            cbhalf.push(half)
            cb_cinv.push(cinv_row)
            let we_mat: Vec<Vec<f64>> = []
            let wie_mat: Vec<Vec<f64>> = []
            for i in 0..16 {{
                let we_row: Vec<f64> = []
                let wie_row: Vec<f64> = []
                for j in 0..16 {{
                    we_row.push(if i == j {{ 0.9 }} else {{ 0.01 }})
                    wie_row.push(if i == j {{ 0.5 }} else {{ 0.02 }})
                }}
                we_mat.push(we_row)
                wie_mat.push(wie_row)
            }}
            we.push(we_mat)
            wie.push(wie_mat)
        }}
        let c_inv: Vec<Vec<f64>> = []
        for i in 0..16 {{
            let row: Vec<f64> = []
            for j in 0..16 {{
                row.push(if i == j {{
                    0.5
                }} else {{
                    0.01 * (i.to_i64() - j.to_i64()).to_f64()
                }})
            }}
            c_inv.push(row)
        }}
        let rotcond: Vec<Vec<Vec<f64>>> = []
        for lr in 0..2 {{
            let mat: Vec<Vec<f64>> = []
            for i in 0..16 {{
                let row: Vec<f64> = []
                for j in 0..16 {{
                    row.push(if i == j {{
                        1.0
                    }} else {{
                        0.02 * (lr + 1).to_f64()
                    }})
                }}
                mat.push(row)
            }}
            rotcond.push(mat)
        }}
        let bits: Vec<f64> = []
        let bits_cond: Vec<f64> = []
        for k in 0..16 {{
            bits.push(2.0 + 0.05 * k.to_f64())
        }}
        for k in 0..17 {{
            bits_cond.push(1.0 + 0.1 * k.to_f64())
        }}
        st1.push({P}.SmplLsfSt1 {{
            cbhalf: cbhalf,
            c_inv: c_inv,
            bits_cond: bits_cond,
            rotcond: rotcond,
            cb_cinv: cb_cinv,
            we: we,
            bits: bits,
            wie: wie,
        }})
    }}
    let st2: Vec<Vec<Vec<{P}.SmplLsfSt2>>> = []
    let min_qi: Vec<Vec<Vec<Vec<i64>>>> = []
    let max_qi: Vec<Vec<Vec<Vec<i64>>>> = []
    for _v in 0..2 {{
        let st2_v: Vec<Vec<{P}.SmplLsfSt2>> = []
        let min_v: Vec<Vec<Vec<i64>>> = []
        let max_v: Vec<Vec<Vec<i64>>> = []
        for _lr in 0..2 {{
            let st2_lr: Vec<{P}.SmplLsfSt2> = []
            let min_lr: Vec<Vec<i64>> = []
            let max_lr: Vec<Vec<i64>> = []
            for _c in 0..17 {{
                let num_qlvls: Vec<i64> = []
                let qlvls: Vec<Vec<f64>> = []
                let num_bits: Vec<Vec<f64>> = []
                let min_row: Vec<i64> = []
                let max_row: Vec<i64> = []
                for _i in 0..16 {{
                    num_qlvls.push(6)
                    min_row.push(-2)
                    max_row.push(3)
                    let qrow: Vec<f64> = []
                    let brow: Vec<f64> = []
                    for k in 0..6 {{
                        qrow.push((k.to_i64() - 2).to_f64() * 0.05)
                        brow.push(1.0 + 0.2 * k.to_f64())
                    }}
                    qlvls.push(qrow)
                    num_bits.push(brow)
                }}
                st2_lr.push({P}.SmplLsfSt2 {{
                    num_qlvls: num_qlvls,
                    qlvls: qlvls,
                    num_bits: num_bits,
                }})
                min_lr.push(min_row)
                max_lr.push(max_row)
            }}
            st2_v.push(st2_lr)
            min_v.push(min_lr)
            max_v.push(max_lr)
        }}
        st2.push(st2_v)
        min_qi.push(min_v)
        max_qi.push(max_v)
    }}
    let mean_v: Vec<f64> = []
    let mean_uv: Vec<f64> = []
    let min_dist: Vec<f64> = []
    for i in 0..16 {{
        mean_v.push(0.1 + 0.09 * i.to_f64())
        mean_uv.push(0.05 + 0.09 * i.to_f64())
    }}
    for _i in 0..17 {{
        min_dist.push(0.01)
    }}
    {P}.SmplLsfCbBuilt {{
        st1: st1,
        st2: st2,
        min_qi: min_qi,
        max_qi: max_qi,
        qstep: [[0.1, 0.2], [0.15, 0.25]],
        mean_v: mean_v,
        mean_uv: mean_uv,
        reg_cond: [0.5, 0.25],
        min_dist_v: min_dist.clone(),
        min_dist_uv: min_dist,
    }}
}}

priv fn synth() -> {P}.SmplSynthTables {{
    let val: Vec<Vec<f64>> = []
    for k in 0..16 {{
        let row: Vec<f64> = []
        for s in 0..8 {{
            row.push((s.to_f64() - 3.5) * 0.01 * (k + 1).to_f64() / 16.0)
        }}
        val.push(row)
    }}
    let centroid: Vec<f64> = []
    for k in 0..16 {{
        centroid.push((k + 1).to_f64() * 3.1415927410125 / 34.0)
    }}
    let matrix: Vec<Vec<f64>> = []
    for c in 0..16 {{
        let row: Vec<f64> = []
        for r in 0..16 {{
            row.push(if c == r {{ 0.5 }} else {{ 0.01 }})
        }}
        matrix.push(row)
    }}
    let min_spacing: Vec<f64> = []
    for _i in 0..17 {{
        min_spacing.push(0.01)
    }}
    let grid16_w: Vec<f64> = []
    for k in 0..16 {{
        grid16_w.push((k + 1).to_f64() * 3.1415927410125 / 17.0)
    }}
    let grid16_matrix: Vec<f64> = []
    for i in 0..256 {{
        grid16_matrix.push(if i % 17 == 0 {{ 0.5 }} else {{ 0.001 }})
    }}
    {P}.SmplSynthTables {{
        val: val,
        centroid: centroid,
        matrix: matrix,
        min_spacing: min_spacing,
        grid16_w_other: grid16_w,
        grid16_alpha: 0.25,
        grid16_matrix: grid16_matrix,
    }}
}}


"""


def exact_all(expr, values):
    return [f"    assert {expr}[{i}] == {v}\n"
            for i, v in enumerate(values)]


def gen(case) -> str:
    kind = case["kind"]
    lines = []
    lines.append(
        f"    let cs = {P}.smpl_celp_frame_ctx_new("
        f"signal(960), {case['intf']})\n")
    if kind.startswith("uv") and not case["coded"]:
        lines.append(
            "    cs.coded_as_active_voice = false\n")
    lines.append(
        f"    cs.perc_corrs = "
        f"{P}.smpl_compute_perc_corrs(mut cs)\n")
    if case["prev"]:
        lines.append(
            "    let prev = lsf()\n"
            "    for i in 0..16 { prev[i] *= 0.95 }\n")
        prev_expr = "prev"
        prev_voiced = "true"
    else:
        prev_expr = "[]"
        prev_voiced = "false"
    lines.append(
        f"    let fe = {P}.SmplFrontEndLsf {{\n"
        "        a: predcoef(),\n"
        "        nlsf: lsf(),\n"
        f"        prev_lsfq: {prev_expr},\n"
        f"        prev_voiced: {prev_voiced},\n"
        f"        intf: {case['intf']},\n"
        "    }\n")
    if kind.startswith("uv"):
        lines.append(
            f"    let cand = {P}.smpl_unvoiced_candidate("
            f"cb(), {P}.smpl_synth_full_from_selected(synth()), cc(), "
            f"{P}.smpl_celp_tables_build(), "
            f"scaled(336, {case['scale']!r}), "
            f"scaled(336, {case['scale']!r}), "
            "lsf(), fe, mut cs)\n")
    else:
        laginds = "[" + ", ".join(
            str(x) for x in case["laginds"]) + "]"
        lines.append(
            f"    let dec = "
            f"{P}.smpl_voiced_decision_for_lag("
            f"0, {laginds}, mut cs)\n"
            f"    let cand = {P}.smpl_voiced_candidate("
            f"cb(), {P}.smpl_synth_full_from_selected(synth()), "
            f"{P}.smpl_celp_tables_build(), "
            f"scaled(336, {case['scale']!r}), "
            "lsf(), fe, mut cs, dec.decision)\n")
    lines.append(
        f"    assert cand.stage1 == {case['stage1']}\n"
        f"    assert cand.grid == {case['grid']}\n"
        "    assert cand.silent == "
        f"{str(case['silent']).lower()}\n"
        "    assert cand.ip.pulses.total == "
        f"{case['total']}\n"
        "    assert cand.ip.lsf.extra == "
        f"{case['extra']}\n"
        "    assert cand.ip.gains.gain_main == "
        f"{case['gains']['gain_main']}\n"
        "    assert cand.ip.gains.gain_delta == "
        f"{case['gains']['gain_delta']}\n"
        "    let psum: i64 = 0\n"
        "    for v in cand.pulse_vec.clone() { psum += v }\n"
        f"    assert psum == {case['pulse_sum']}\n")
    lines += exact_all("cand.qsym", case["qsym"])
    lines += exact_all("cand.ip.pulses.subfr",
                       case["subfr"])
    lines += exact_all("cand.ip.pulses.mag_runs",
                       case["mag_runs"])
    lines += exact_all("cand.ip.gains.nrg_res",
                       case["gains"]["nrg_res"])
    lines += exact_all("cand.gain_q", case["gain_q"])
    lines += exact_all("cand.ip.pitch.gain_idx",
                       case["pitch_gain"])
    lines += exact_all("cand.ip.pitch.filt_idx",
                       case["pitch_filt"])
    return "".join(lines)


def main() -> int:
    root = Path(__file__).resolve().parents[4]
    contract = Path(os.environ.get(
        "CONTRACT_DIR", root / "contract" / "sealed" / "parcel11"))
    overlay = Path(os.environ.get(
        "OVERLAY_DIR", root / "parcels" / "parcel11-voip"))
    blood = os.environ.get(
        "BLOOD_BIN", str(root / "tools" / "blood-0.0.22" / "blood"))
    if not Path(blood).is_file():
        blood = str(Path.home() / "workspace" / ".tools" / "blood")
    fixture = json.loads(
        (contract / "fixtures" / "voip11ae.json").read_text())
    cases = fixture["cases"]
    parts = []
    for case in cases:
        parts.append(
            f'test "{case["id"]} {case["kind"]}" {{\n'
            f"{gen(case)}}}\n")
    env = dict(os.environ)
    env["BLOOD_NO_VERDICT_CACHE"] = "1"
    env["NO_COLOR"] = "1"
    chunk = 68
    total_passed = 0
    for start in range(0, len(cases), chunk):
        name = f"sealed_11ae_tests_{start // chunk}.blood"
        chunk_prelude = PRELUDE.replace(
            "namespace parcel11_voip.sealed11ae",
            f"namespace parcel11_voip.sealed11ae{start // chunk}")
        body = [chunk_prelude] + parts[start:start + chunk]
        (overlay / name).write_text("\n".join(body))
        result = subprocess.run(
            [blood, "test", name], cwd=overlay, env=env,
            capture_output=True, text=True, timeout=900)
        sys.stdout.write(result.stdout)
        sys.stderr.write(result.stderr)
        if result.returncode != 0:
            return 1
        want = min(chunk, len(cases) - start)
        if f"passed={want}" not in result.stdout:
            print(f"expected {want} passed in {name}",
                  file=sys.stderr)
            return 1
        total_passed += want
    if total_passed != len(cases):
        return 1
    print(f"sealed parcel11 11ae: {len(cases)} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
