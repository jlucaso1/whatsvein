#!/usr/bin/env python3
"""Sealed-check runner for parcel 11 slice 11k.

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

PRELUDE = f"""namespace {P}.sealed11k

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
    if kind == "constants11k":
        lines.append(
            f"    assert {P}.SMPL_HP_FRAME_LEN == 320\n"
            f"    assert {P}.SMPL_HP_LAG_CHANGE_THRESHOLD == 1.25\n")
    elif kind == "cos_approx":
        lines.append(
            f"    assert approx({P}.smpl_cos_approx({case['a']!r}),"
            f" {case['expected']!r})\n")
    elif kind == "hp_coefs":
        lines.append(
            f"    let c = {P}.smpl_get_hp_coefs({case['a']!r})\n"
            f"    assert approx_vec(c.coef_ma,"
            f" {flist(case['expected']['coef_ma'])})\n"
            f"    assert approx_vec(c.coef_ar,"
            f" {flist(case['expected']['coef_ar'])})\n")
    elif kind == "hp_ramp":
        exp = case["expected"]
        lines.append(
            f"    let ramp = {P}.smpl_hp_ramp_dn()\n"
            f"    assert ramp.len() == 320\n")
        for i, v in enumerate(exp["head"]):
            lines.append(f"    assert approx(ramp[{i}], {v!r})\n")
        for j, v in enumerate(exp["tail"]):
            lines.append(
                f"    assert approx(ramp[{312 + j}], {v!r})\n")
        lines.append(
            "    let total: f64 = 0.0\n"
            "    for v in ramp { total = total + v }\n"
            f"    assert approx(total, {exp['sum']!r})\n")
    elif kind == "pf_fir3":
        lines.append(
            f"    let r = {P}.smpl_pf_fir3({flist(case['input'])},"
            f" {case['n']}, {flist(case['coef'])},"
            f" {flist(case['state'])})\n"
            f"    assert approx_vec(r.out,"
            f" {flist(case['expected']['out'])})\n"
            f"    assert approx_vec(r.state,"
            f" {flist(case['expected']['state'])})\n")
    elif kind == "filt_arma2":
        lines.append(
            f"    let r = {P}.smpl_filt_arma2({flist(case['input'])},"
            f" {case['n']}, {flist(case['coef_ma'])},"
            f" {flist(case['coef_ar'])}, {flist(case['state'])})\n"
            f"    assert approx_vec(r.out,"
            f" {flist(case['expected']['out'])})\n"
            f"    assert approx_vec(r.state,"
            f" {flist(case['expected']['state'])})\n")
    elif kind == "hp_frames":
        lines.append(
            f"    let st = {P}.smpl_hp_postfilter_default()\n")
        for (xk, seed, lag), exp in zip(case["sequence"],
                                        case["expected"]):
            lines.append(
                f"    let x = make_x(\"{xk}\", {seed}, 320)\n"
                f"    let out = {P}.smpl_hp_postfilter("
                f"move st, x, 320, {lag!r})\n"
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
            f"    assert approx(st.state_lo_emph1,"
            f" {fs['state_lo_emph1']!r})\n"
            f"    assert approx(st.state_lo_emph2,"
            f" {fs['state_lo_emph2']!r})\n"
            f"    assert approx_vec(st.state_hp,"
            f" {flist(fs['state_hp'])})\n"
            f"    assert approx(st.lag_old, {fs['lag_old']!r})\n"
            f"    assert approx_vec(st.coef_ma,"
            f" {flist(fs['coef_ma'])})\n"
            f"    assert approx_vec(st.coef_ar,"
            f" {flist(fs['coef_ar'])})\n")
        for i, v in enumerate(fs["x_old_head"]):
            lines.append(f"    assert approx(st.x_old[{i}], {v!r})\n")
        for j, v in enumerate(fs["x_old_tail"]):
            lines.append(
                f"    assert approx(st.x_old[{312 + j}], {v!r})\n")
    elif kind == "hp_copy_state":
        lines.append(
            f"    let src = {P}.smpl_hp_postfilter_default()\n"
            "    src.lag_old = 42.0\n"
            "    src.state_lo_emph1 = 0.125\n"
            f"    let dst = {P}.smpl_hp_copy_state_from("
            f"{P}.smpl_hp_postfilter_default(), src)\n"
            "    assert dst.lag_old == 42.0\n"
            "    assert dst.state_lo_emph1 == 0.125\n"
            "    assert dst.x_old.len() == 320\n")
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
        (contract / "fixtures" / "voip11k.json").read_text())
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
        name = f"sealed_11k_tests_{start // chunk}.blood"
        prelude = PRELUDE.replace(
            "namespace parcel11_voip.sealed11k",
            f"namespace parcel11_voip.sealed11k{start // chunk}")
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
    print(f"sealed parcel11 11k: {len(cases)} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
