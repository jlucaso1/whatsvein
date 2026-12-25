#!/usr/bin/env python3
"""Sealed-check runner for parcel 11 slice 11aj.

Generates one Blood harness with exactly one test per
appended check in the sealed fixture, executing the
candidate in the verifier overlay, then runs `blood test`
on it. The distinct full synth fixture regenerates from
the same formulas the seal script used. Float checks carry
a 1e-9 tolerance. Until integration assigns the prefix,
fixture ids are provisional (P11-11aj-NN); the runner does
not depend on them.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

P = "parcel11_voip"

PRELUDE = """namespace parcel11_voip.sealed11aj

priv fn close(a: f64, b: f64) -> bool {
    std.f64.abs(a - b) <= 0.000000001
}

priv fn full_fixture() -> parcel11_voip.SmplLsfSynthBuilt {
    let valtables: Vec<Vec<Vec<Vec<Vec<f64>>>>> = []
    for stage1 in 0..2 {
        let vt_stage: Vec<Vec<Vec<Vec<f64>>>> = []
        for config in 0..2 {
            let vt_cfg: Vec<Vec<Vec<f64>>> = []
            for grid in 0..17 {
                let vt: Vec<Vec<f64>> = []
                for k in 0..16 {
                    let row: Vec<f64> = []
                    for s in 0..8 {
                        row.push(
                            (s.to_f64() - 3.5) * 0.01
                                * (k + 1).to_f64() / 16.0
                                + stage1.to_f64() * 0.001
                                + config.to_f64() * 0.0005
                                + grid.to_f64() * 0.00025)
                    }
                    vt.push(row)
                }
                vt_cfg.push(vt)
            }
            vt_stage.push(vt_cfg)
        }
        valtables.push(vt_stage)
    }
    let centroids: Vec<Vec<Vec<f64>>> = []
    let matrices: Vec<Vec<Vec<Vec<f64>>>> = []
    for stage1 in 0..2 {
        let cent_stage: Vec<Vec<f64>> = []
        let mat_stage: Vec<Vec<Vec<f64>>> = []
        for grid in 0..16 {
            let cent: Vec<f64> = []
            for k in 0..16 {
                cent.push(
                    (k + 1).to_f64()
                        * 3.141592653589793 / 34.0
                        + stage1.to_f64() * 0.01
                        + grid.to_f64() * 0.001)
            }
            cent_stage.push(cent)
            let mat: Vec<Vec<f64>> = []
            for c in 0..16 {
                let row: Vec<f64> = []
                for r in 0..16 {
                    row.push(
                        (if c == r { 0.5 } else { 0.01 })
                            + stage1.to_f64() * 0.001
                            + grid.to_f64() * 0.0005)
                }
                mat.push(row)
            }
            mat_stage.push(mat)
        }
        centroids.push(cent_stage)
        matrices.push(mat_stage)
    }
    let min_spacing: Vec<Vec<f64>> = []
    let grid16_w: Vec<Vec<f64>> = []
    let grid16_matrices: Vec<Vec<Vec<f64>>> = []
    for stage1 in 0..2 {
        let spacing: Vec<f64> = []
        for _i in 0..17 {
            spacing.push(0.01 + stage1.to_f64() * 0.001)
        }
        min_spacing.push(spacing)
        let w: Vec<f64> = []
        for k in 0..16 {
            w.push(
                (k + 1).to_f64() * 3.141592653589793
                    / 17.0 + stage1.to_f64() * 0.02)
        }
        grid16_w.push(w)
        let mats: Vec<Vec<f64>> = []
        for config in 0..2 {
            let flat: Vec<f64> = []
            for i in 0..256 {
                flat.push(
                    (if i % 17 == 0 { 0.5 } else { 0.001 })
                        + stage1.to_f64() * 0.001
                        + config.to_f64() * 0.0005)
            }
            mats.push(flat)
        }
        grid16_matrices.push(mats)
    }
    parcel11_voip.SmplLsfSynthBuilt {
        valtables: valtables,
        centroids: centroids,
        matrices: matrices,
        min_spacing: min_spacing,
        grid16_w: grid16_w,
        grid16_alpha: [0.25, 0.5],
        grid16_matrices: grid16_matrices,
    }
}"""


def close_assert(expr, value):
    if value is None:
        return ""
    return f"    assert close({expr}, {value!r})\n"


def gen(case) -> str:
    kind = case["kind"]
    if kind == "constants11aj":
        return ("    let sel = parcel11_voip."
                "smpl_synth_select(full_fixture(), 0, 0, 0)\n"
                "    assert sel.val.len() == 16\n"
                "    assert sel.min_spacing.len() == 17\n")
    if kind == "wrap":
        return ("    let sel = parcel11_voip."
                "smpl_synth_select(full_fixture(), 1, 1, 3)\n"
                "    let wrapped = parcel11_voip."
                "smpl_synth_full_from_selected(sel)\n"
                "    let again = parcel11_voip."
                "smpl_synth_select(wrapped, 0, 0, 16)\n"
                "    assert again.val[0][0] == sel.val[0][0]\n"
                "    assert again.centroid.is_empty()\n"
                "    assert again.grid16_alpha == 0.5\n"
                "    assert again.grid16_w_other[0] "
                "== sel.grid16_w_other[0]\n")
    if kind == "select":
        lines = [
            "    let sel = parcel11_voip."
            "smpl_synth_select(full_fixture(), "
            f"{case['stage1']}, {case['config']}, "
            f"{case['grid']})\n"]
        if case["val00"] is None:
            lines.append(
                "    assert sel.val.is_empty()\n"
                "    assert sel.centroid.is_empty()\n"
                "    assert sel.grid16_alpha == 0.0\n")
            return "".join(lines)
        lines.append(close_assert("sel.val[0][0]",
                                  case["val00"]))
        lines.append(close_assert("sel.val[15][7]",
                                  case["val157"]))
        if case["cent0"] is None:
            lines.append(
                "    assert sel.centroid.is_empty()\n"
                "    assert sel.matrix.is_empty()\n")
        else:
            lines.append(close_assert(
                "sel.centroid[0]", case["cent0"]))
            lines.append(close_assert(
                "sel.centroid[15]", case["cent15"]))
            lines.append(close_assert(
                "sel.matrix[0][0]", case["mat00"]))
            lines.append(close_assert(
                "sel.matrix[15][15]", case["mat1515"]))
        lines.append(close_assert(
            "sel.min_spacing[0]", case["spacing0"]))
        lines.append(close_assert(
            "sel.grid16_w_other[0]", case["w0"]))
        lines.append(close_assert(
            "sel.grid16_alpha", case["alpha"]))
        lines.append(close_assert(
            "sel.grid16_matrix[0]", case["gmat0"]))
        lines.append(close_assert(
            "sel.grid16_matrix[255]", case["gmat255"]))
        return "".join(lines)
    if kind == "reconstruct":
        stage2 = ", ".join(str(v) for v in case["stage2"])
        prev = ", ".join(repr(v) for v in case["prev"])
        lines = [
            "    let sel = parcel11_voip."
            "smpl_synth_select(full_fixture(), "
            f"{case['stage1']}, {case['config']}, "
            f"{case['grid']})\n",
            "    let out = parcel11_voip."
            "smpl_reconstruct_nlsf(sel, "
            f"{case['grid']}, [{stage2}], [{prev}])\n",
            "    assert out.len() == 16\n",
        ]
        for i, v in enumerate(case["out"]):
            lines.append(close_assert(f"out[{i}]", v))
        return "".join(lines)
    raise ValueError(kind)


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
        (contract / "fixtures" / "voip11aj.json").read_text())
    cases = fixture["cases"]
    parts = []
    for case in cases:
        parts.append(
            f'test "{case["id"]} {case["kind"]}" {{\n'
            f"{gen(case)}}}\n")
    env = dict(os.environ)
    env["BLOOD_NO_VERDICT_CACHE"] = "1"
    env["NO_COLOR"] = "1"
    name = "sealed_11aj_tests_0.blood"
    (overlay / name).write_text(
        "\n".join([PRELUDE] + parts))
    result = subprocess.run(
        [blood, "test", name], cwd=overlay, env=env,
        capture_output=True, text=True, timeout=900)
    sys.stdout.write(result.stdout)
    sys.stderr.write(result.stderr)
    if result.returncode != 0:
        return 1
    if f"passed={len(cases)}" not in result.stdout:
        print(f"expected {len(cases)} passed in {name}",
              file=sys.stderr)
        return 1
    print(f"sealed parcel11 11aj: {len(cases)} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
