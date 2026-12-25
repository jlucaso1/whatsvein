#!/usr/bin/env python3
"""Sealed-check runner for parcel 11 slice 11l.

Generates one Blood harness with exactly one test per appended
check in the sealed fixture, executing the candidate in the
verifier overlay, then runs `blood test` on it. Float checks
use a 1e-9 absolute-plus-relative tolerance because the oracle
is f32 and the candidate and model are f64.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

P = "parcel11_voip"

PRELUDE = f"""namespace {P}.sealed11l

priv fn approx(got: f64, expected: f64) -> bool {{
    std.f64.abs(got - expected)
        <= 0.000000001 + 0.000000001 * std.f64.abs(expected)
}}

priv fn approx_vec(got: Vec<f64>, expected: Vec<f64>) -> bool {{
    if got.len() != expected.len() {{
        return false
    }}
    for i in 0..got.len() {{
        if !approx(got[i], expected[i]) {{
            return false
        }}
    }}
    true
}}

priv fn make_x(kind: str, seed: i64, length: u64) -> Vec<f64> {{
    let out: Vec<f64> = []
    let s = seed & 4294967295
    for i in 0..length {{
        if kind == "impulse" {{
            out.push(if i % 40 == 0 {{ 0.5 }} else {{ 0.0 }})
        }} else if kind == "alt" {{
            out.push(if i % 2 == 0 {{ 0.25 }} else {{ -0.25 }})
        }} else if kind == "ramp" {{
            out.push(((i % 64).to_f64() - 32.0) / 64.0)
        }} else if kind == "lcg" {{
            s = (s * 1664525 + 1013904223) & 4294967295
            out.push(((s >> 16) % 2000 - 1000).to_f64() / 2000.0)
        }} else {{
            out.push(0.0)
        }}
    }}
    out
}}
"""


def flist(values) -> str:
    return "[" + ", ".join(repr(float(v)) for v in values) + "]"


def gen(case: dict) -> str:
    kind = case["kind"]
    lines = []
    if kind == "constants11l":
        lines.append(
            f"    assert {P}.SMPL_HARM_FB_DELAY == 8\n"
            f"    assert {P}.SMPL_HARM_LAG_SUBFR_LEN == 40\n"
            f"    assert {P}.SMPL_HARM_TOT_POSTFILT_DELAY == 48\n"
            f"    assert {P}.SMPL_HARM_MIN_PITCH_LAG == 32\n"
            f"    assert {P}.SMPL_HARM_MAX_PITCH_LAG == 320\n")
    elif kind == "lag_to_filt_ix":
        lines.append(
            f"    assert {P}.smpl_harm_lag_to_filt_ix({case['a']})"
            f" == {case['expected']}\n")
    elif kind == "lp_filter_row":
        lines.append(
            f"    let lp = {P}.smpl_harm_lp_filters()\n"
            f"    assert lp.len() == 25\n"
            f"    assert approx_vec(lp[{case['a']}],"
            f" {flist(case['expected'])})\n")
    elif kind == "harm_packets":
        lines.append(
            f"    let st = {P}.smpl_harm_postfilter_default()\n")
        for (xk, seed, lag, nbr), exp in zip(case["sequence"],
                                             case["expected"]):
            lines.append(
                f"    let x = make_x(\"{xk}\", {seed}, 960)\n"
                f"    let lags: Vec<f64> = []\n"
                f"    for _i in 0..24 {{ lags.push({lag!r}) }}\n"
                f"    let out = {P}.smpl_harm_postfilter("
                f"move st, x, lags, {nbr!r})\n"
                f"    st = out.state\n")
            for ix, v in zip(case["sample_ix"], exp["samples"]):
                lines.append(
                    f"    assert approx(out.out[{ix}], {v!r})\n")
            lines.append(
                "    let total: f64 = 0.0\n"
                "    for v in out.out { total = total + v }\n"
                f"    assert approx(total, {exp['sum']!r})\n")
        fs = case["final_state"]
        lines.append(
            f"    assert approx_vec(st.state1,"
            f" {flist(fs['state1'])})\n"
            f"    assert approx_vec(st.lpcoefs,"
            f" {flist(fs['lpcoefs'])})\n"
            f"    assert st.prev_lag == {fs['prev_lag']}\n"
            f"    assert st.prev_did_filter"
            f" == {fs['prev_did_filter']}\n")
        for i, v in enumerate(fs["comb_head"]):
            lines.append(
                f"    assert approx(st.state_comb[{i}], {v!r})\n")
        for j, v in enumerate(fs["comb_mid"]):
            lines.append(
                f"    assert approx(st.state_comb[{352 + j}],"
                f" {v!r})\n")
        for j, v in enumerate(fs["comb_tail"]):
            lines.append(
                f"    assert approx(st.state_comb[{2272 + j}],"
                f" {v!r})\n")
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
        (contract / "fixtures" / "voip11l.json").read_text())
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
        name = f"sealed_11l_tests_{start // chunk}.blood"
        prelude = PRELUDE.replace(
            "namespace parcel11_voip.sealed11l",
            f"namespace parcel11_voip.sealed11l{start // chunk}")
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
    print(f"sealed parcel11 11l: {len(cases)} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
