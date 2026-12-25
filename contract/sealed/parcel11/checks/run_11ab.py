#!/usr/bin/env python3
"""Sealed-check runner for parcel 11 slice 11ab.

Generates one Blood harness with exactly one test per
appended check in the sealed fixture, executing the
candidate in the verifier overlay, then runs `blood test`
on it. Synthetic signals regenerate from the same
formulas the seal script used. Float checks use the
named tolerance LPC_TOL (1e-9). Until integration
assigns the prefix, fixture ids are provisional
(P11-11ab-NN); the runner does not depend on them.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

P = "parcel11_voip"
TOL = "0.000000001"

PRELUDE = f"""namespace {P}.sealed11ab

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

"""


def close_spots(expr, indices, values):
    return [f"    assert close({expr}[{i}], {v!r})\n"
            for i, v in zip(indices, values)]


def close_all(expr, values):
    return close_spots(expr, range(len(values)), values)


def gen(case) -> str:
    kind = case["kind"]
    lines = []
    if kind.startswith("window_"):
        long = "true" if case["long"] else "false"
        lines.append(
            f"    let out = {P}.smpl_window_lpc20("
            f"signal(448), {long})\n")
        lines += close_spots("out", case["spots"],
                             case["vals"])
    elif kind == "gen_windows":
        lines.append(
            f"    let sin = {P}.smpl_lpc_gen_sin_win(264)\n"
            f"    let cos = {P}.smpl_lpc_gen_cos_win(64)\n"
            f"    let coss = {P}.smpl_lpc_gen_cos_win(32)\n")
        lines += close_spots("sin", (0, 100, 263),
                             case["sin"])
        lines += close_spots("cos", (0, 32, 63),
                             case["cos"])
        lines += close_spots("coss", (0, 31),
                             case["cos_short"])
    elif kind == "dct_tables":
        lines.append(
            f"    let row = {P}.smpl_lpc_gen_cos_row("
            "0.01, 0.5)\n"
            f"    let t = {P}.smpl_lpc_dct_tables_build()\n")
        lines += close_spots("row", (0, 1, 64, 127),
                             case["row"])
        for expr, vals in (
                ("t.cdif[0][0]", case["cdif"][0]),
                ("t.cdif[0][127]", case["cdif"][1]),
                ("t.cdif[7][64]", case["cdif"][2]),
                ("t.csumdiff[0][1]", case["csumdiff"][0]),
                ("t.csumdiff[3][127]", case["csumdiff"][1]),
                ("t.csumsum[0][1]", case["csumsum"][0]),
                ("t.csumsum[3][127]", case["csumsum"][1])):
            lines.append(
                f"    assert close({expr}, {vals!r})\n")
    elif kind == "brute_dct":
        lines.append(
            "    let f2 = signal(257)\n"
            "    for i in 0..257 {\n"
            "        if f2[i] < 0.0 { f2[i] = -f2[i] }\n"
            "    }\n"
            f"    let r = {P}.smpl_lpc_brute_dct("
            f"{P}.smpl_lpc_dct_tables_build(), f2, 16)\n")
        lines += close_all("r", case["r"])
    elif kind == "bwe":
        lines.append(
            "    let a0: Vec<f64> = [1.0]\n"
            "    for v in signal(16) { a0.push(v) }\n"
            f"    let a = {P}.smpl_lpc_bwe_expand("
            "a0.clone(), 16, 0.9985)\n"
            f"    let a2 = {P}.smpl_lpc_bwe_expand("
            "a0, 16, 0.5)\n")
        lines += close_all("a", case["a"])
        lines += close_all("a2", case["a2"])
    elif kind.startswith("analyze_"):
        long = "true" if case["long"] else "false"
        lines.append(
            f"    let windowed = {P}.smpl_window_lpc20("
            f"scaled(448, {case['scale']!r}), {long})\n"
            f"    let fft = {P}.smpl_fft_scratch_new(512)\n"
            f"    let out = {P}.smpl_lpc_analyze_with_f2("
            "windowed, mut fft)\n"
            f"    let nlsf = {P}.smpl_a2nlsf_16(out.a)\n")
        lines += close_all("out.a", case["a"])
        lines += close_spots(
            "out.f2", (0, 1, 2, 64, 128, 255, 256),
            case["f2"])
        lines += close_all("nlsf", case["nlsf"])
    elif kind == "a2nlsf_flat":
        lines.append(
            "    let a: Vec<f64> = [1.0]\n"
            "    for _i in 0..16 { a.push(0.0) }\n"
            f"    let nlsf = {P}.smpl_a2nlsf_16(a)\n")
        lines += close_all("nlsf", case["nlsf"])
    elif kind == "a2nlsf_pred":
        lines.append(
            f"    let nlsf = {P}.smpl_a2nlsf_16("
            "predcoef())\n")
        lines += close_all("nlsf", case["nlsf"])
    elif kind == "interpol0":
        lines.append(
            f"    let out = {P}.smpl_lpc_interpol("
            "lsf(), [])\n")
        lines += close_all("out.predcoefs[0]", case["pc0"])
        lines += close_all("out.predcoefs[3]", case["pc3"])
        lines += close_all("out.ilsf", case["ilsf"])
    elif kind == "interpol1":
        lines.append(
            "    let prev = lsf()\n"
            "    for i in 0..16 { prev[i] *= 0.9 }\n"
            f"    let out = {P}.smpl_lpc_interpol_idx("
            "lsf(), prev, 1)\n")
        lines += close_all("out.predcoefs[0]", case["pc0"])
        lines += close_all("out.predcoefs[1]", case["pc1"])
        lines += close_all("out.ilsf", case["ilsf"])
    elif kind == "stabilize":
        lines.append(
            "    let a: Vec<f64> = [1.0]\n"
            "    for _i in 0..15 { a.push(0.0) }\n"
            "    a.push(2.0)\n"
            f"    let stable = {P}.smpl_lpc_stabilize(a)\n"
            "    let flat: Vec<f64> = [1.0]\n"
            "    for _i in 0..16 { flat.push(0.0) }\n"
            f"    let pass = {P}.smpl_lpc_stabilize(flat)\n"
            f"    assert {P}.smpl_lpc_is_stable(stable) == "
            f"{str(case['is_stable']).lower()}\n")
        lines += close_all("stable", case["stable"])
        lines += close_all("pass", case["passthrough"])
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
        (contract / "fixtures" / "voip11ab.json").read_text())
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
        name = f"sealed_11ab_tests_{start // chunk}.blood"
        chunk_prelude = PRELUDE.replace(
            "namespace parcel11_voip.sealed11ab",
            f"namespace parcel11_voip.sealed11ab{start // chunk}")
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
    print(f"sealed parcel11 11ab: {len(cases)} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
