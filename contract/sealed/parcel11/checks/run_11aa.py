#!/usr/bin/env python3
"""Sealed-check runner for parcel 11 slice 11aa.

Generates one Blood harness with exactly one test per
appended check in the sealed fixture, executing the
candidate in the verifier overlay, then runs `blood test`
on it. Synthetic signals, predictor, perceptual response
and seeded state regenerate from the same formulas the
seal script used. Float checks use the named tolerance
CELP_TOL (1e-9); pulse positions, signs, counts and
indices are exact. Until integration assigns the prefix,
fixture ids are provisional (P11-11aa-NN); the runner
does not depend on them.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

P = "parcel11_voip"
TOL = "0.000000001"

PRELUDE = f"""namespace {P}.sealed11aa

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

priv fn predcoef() -> Vec<f64> {{
    let out: Vec<f64> = [1.0]
    for i in 0..16 {{
        out.push(std.f64.pow(-0.5, (i + 1).to_f64())
            / (i + 1).to_f64())
    }}
    out
}}

priv fn perc_resp(n: u64) -> Vec<f64> {{
    let out = signal(n)
    for i in 0..n {{
        out[i] = out[i] * 0.5
    }}
    out
}}

priv fn seed(mut enc: {P}.SmplCelpEncoder) {{
    let sig = signal(enc.acb_state.len())
    for i in 0..enc.acb_state.len() {{
        enc.acb_state[i] = 0.25 * sig[i]
    }}
    let wght = signal(enc.state_wght_buf.len())
    for i in 0..enc.state_wght_buf.len() {{
        enc.state_wght_buf[i] = 0.1 * wght[i]
    }}
    let err = signal(16)
    for i in 0..16 {{
        enc.state_err_lpc_syn[i] = 0.1 * err[i]
    }}
}}

priv fn surv(n: i64) -> Vec<i64> {{
    let out: Vec<i64> = []
    for _i in 0..16 {{
        out.push(n)
    }}
    out
}}

"""


def close_spots(expr, indices, values):
    return [f"    assert close({expr}[{i}], {v!r})\n"
            for i, v in zip(indices, values)]


def exact_all(expr, values):
    return [f"    assert {expr}[{i}] == {v}\n"
            for i, v in enumerate(values)]


def gen(case) -> str:
    low = "true" if case["low"] else "false"
    lines = [
        f"    let enc = {P}.smpl_celp_encoder_new("
        f"{low}, {case['perc']}, {case['sub']}, "
        f"{case['per_packet']})\n"]
    if case["seed"]:
        lines.append("    seed(mut enc)\n")
    if case["ignore"]:
        lines.append("    enc.ignore_zir = true\n")
    lines.append(
        f"    let tbl = {P}.smpl_celp_tables_build()\n")
    for _ in range(case["repeats"]):
        lines.append(
            f"    let out = {P}.smpl_celp_encode_subframe("
            f"mut enc, tbl.clone(), signal({case['sub']}), "
            f"predcoef(), perc_resp({case['perc']}), "
            f"[{case['lags'][0]!r}, {case['lags'][1]!r}], "
            f"[{case['imp']!r}, {case['imp']!r}], "
            f"[{case['mx'][0]}, {case['mx'][1]}], "
            f"surv({case['surv']}))\n")
    lines += exact_all("out.pulses", case["pulses"])
    lines += exact_all("out.n_pulses", case["n_pulses"])
    lines += exact_all("out.acb_idx", case["acb_idx"])
    lines += exact_all("out.gain_idx", case["gain_idx"])
    lines += close_spots("out.exc_lpc", case["spots"],
                         case["exc"])
    lines += exact_all("enc.prev_acb_idx",
                       case["prev_acb"])
    lines += exact_all("enc.prev_fcb_idx",
                       case["prev_fcb"])
    lines.append(
        f"    assert enc.subfr_cnt == "
        f"{case['subfr_cnt']}\n"
        f"    assert close(enc.fcbgain, "
        f"{case['fcbgain']!r})\n")
    lines += close_spots("enc.acb_state",
                         (0, 100, 200, 300),
                         case["acb_state"])
    lines += close_spots("enc.state_wght_buf",
                         (0, 16, 80, 95),
                         case["state_wght"])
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
        (contract / "fixtures" / "voip11aa.json").read_text())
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
        name = f"sealed_11aa_tests_{start // chunk}.blood"
        chunk_prelude = PRELUDE.replace(
            "namespace parcel11_voip.sealed11aa",
            f"namespace parcel11_voip.sealed11aa{start // chunk}")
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
    print(f"sealed parcel11 11aa: {len(cases)} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
