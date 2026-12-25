#!/usr/bin/env python3
"""Sealed-check runner for parcel 11 slice 11s.

Generates one Blood harness with exactly one test per appended
check in the sealed fixture, executing the candidate in the
verifier overlay, then runs `blood test` on it. The synthetic
codebook regenerates from the same formulas the seal script
used; float checks use a 1e-9 tolerance.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

P = "parcel11_voip"

PRELUDE = f"""namespace {P}.sealed11s

priv fn approx(got: f64, expected: f64) -> bool {{
    std.f64.abs(got - expected)
        <= 0.000000001 + 0.000000001 * std.f64.abs(expected)
}}

priv fn test_a() -> Vec<f64> {{
    let a: Vec<f64> = [1.0, -0.5, 0.25]
    for _i in 0..14 {{
        a.push(0.0)
    }}
    a
}}

priv fn synth_cb() -> {P}.SmplLsfCbBuilt {{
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
"""



def arr(values) -> str:
    return "[" + ", ".join(repr(v) for v in values) + "]"


def gen(case: dict) -> str:
    kind = case["kind"]
    lines = []
    if kind == "constants11s":
        lines.append(
            f"    assert {P}.SMPL_LSF_ORDER == 16\n"
            f"    assert {P}.SMPL_LSF_CENTROIDS == 16\n")
    elif kind == "primitives11s":
        lines.append(
            f"    let idx = {P}.smpl_lsf_get_maxi_k("
            f"{arr(case['maxi_in'])}, {case['maxi_k']})\n")
        for k, v in enumerate(case["maxi_out"]):
            lines.append(f"    assert idx[{k}] == {v}\n")
        nlsf = [0.15 + 0.17 * i for i in range(16)]
        lines.append(
            f"    let spec = {P}.smpl_lsf_weights_spectral("
            f"test_a(), {arr(nlsf)})\n"
            f"    let lar = {P}.smpl_lsf_weights_laroia("
            f"{arr(nlsf)})\n")
        for k, v in enumerate(case["spectral_out"]):
            lines.append(
                f"    assert approx(spec[{k}], {v!r})\n")
        for k, v in enumerate(case["laroia_out"]):
            lines.append(
                f"    assert approx(lar[{k}], {v!r})\n")
        lines.append(
            f"    let tight = {P}.smpl_lsf_min_dist("
            f"{arr(case['tight_in'])}, "
            f"{arr([0.05] * 17)})\n")
        for k, v in enumerate(case["tight_out"]):
            lines.append(
                f"    assert approx(tight[{k}], {v!r})\n")
    elif kind in ("quant", "quant_cond"):
        if kind == "quant":
            call = (f"{P}.smpl_lsf_quant(synth_cb(), test_a(), "
                    f"{arr(case['nlsf'])}, {case['voiced']}, "
                    f"{case['low_rate']}, "
                    f"{case['rd_w_adj']!r}, {case['surv']})")
        else:
            call = (f"{P}.smpl_lsf_quant_cond(synth_cb(), "
                    f"test_a(), {arr(case['nlsf'])}, "
                    f"{arr(case['prev'])}, {case['voiced']}, "
                    f"{case['low_rate']}, "
                    f"{case['rd_w_adj']!r}, {case['surv']})")
        lines.append(f"    let r = {call}\n")
        for k, v in enumerate(case["expected"]["qi"]):
            lines.append(f"    assert r.qi[{k}] == {v}\n")
        for k, v in enumerate(case["expected"]["qlsf"]):
            lines.append(
                f"    assert approx(r.qlsf[{k}], {v!r})\n")
    else:
        raise ValueError(kind)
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
        (contract / "fixtures" / "voip11s.json").read_text())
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
        name = f"sealed_11s_tests_{start // chunk}.blood"
        prelude = PRELUDE.replace(
            "namespace parcel11_voip.sealed11s",
            f"namespace parcel11_voip.sealed11s{start // chunk}")
        body = [prelude] + parts[start:start + chunk]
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
    print(f"sealed parcel11 11s: {len(cases)} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
