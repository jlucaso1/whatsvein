#!/usr/bin/env python3
"""Sealed-check runner for parcel 11 slice 11m.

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

PRELUDE = f"""namespace {P}.sealed11m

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

priv fn synth_tables() -> parcel11_voip.SmplSynthTables {{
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
    parcel11_voip.SmplSynthTables {{
        val: val,
        centroid: centroid,
        matrix: matrix,
        min_spacing: min_spacing,
        grid16_w_other: grid16_w,
        grid16_alpha: 0.25,
        grid16_matrix: grid16_matrix,
    }}
}}

priv fn prev_nlsf() -> Vec<f64> {{
    let out: Vec<f64> = []
    for k in 0..16 {{
        out.push((k + 1).to_f64() * 0.18)
    }}
    out
}}

priv fn make_sig(length: u64) -> Vec<f64> {{
    let out: Vec<f64> = []
    for i in 0..length {{
        out.push(((i * 53) % 17).to_f64() / 16.0 - 0.5)
    }}
    out
}}
"""


def flist(values) -> str:
    return "[" + ", ".join(repr(float(v)) for v in values) + "]"


def ilist(values) -> str:
    return "[" + ", ".join(str(int(v)) for v in values) + "]"


def gen(case: dict) -> str:
    kind = case["kind"]
    lines = []
    if kind == "constants11m":
        lines.append(
            f"    assert {P}.SMPL_SYNTH_ORDER == 16\n"
            f"    assert {P}.SMPL_SYNTH_SUBFR_LEN == 80\n"
            f"    assert {P}.SMPL_SYNTH_INTF_LEN == 320\n"
            f"    assert {P}.SMPL_SYNTH_LTP_HIST == 728\n")
    elif kind == "fir16":
        lines.append(
            f"    assert approx_vec({P}.smpl_fir16(),"
            f" {flist(case['expected'])})\n")
    elif kind in ("laroia", "laroia_tight"):
        lines.append(
            f"    assert approx_vec("
            f"{P}.smpl_nlsf_laroia_weights({flist(case['nlsf'])}),"
            f" {flist(case['expected'])})\n")
    elif kind == "decorr":
        lines.append(
            f"    let t = synth_tables()\n"
            f"    assert approx_vec({P}.smpl_nlsf_decorr("
            f"t.grid16_matrix, {flist(case['vec'])}),"
            f" {flist(case['expected'])})\n")
    elif kind in ("stabilize_ok", "stabilize_fix"):
        lines.append(
            f"    let t = synth_tables()\n"
            f"    assert approx_vec({P}.smpl_stabilize_nlsf("
            f"{flist(case['nlsf'])}, t.min_spacing),"
            f" {flist(case['expected'])})\n")
    elif kind == "reconstruct":
        lines.append(
            f"    assert approx_vec({P}.smpl_reconstruct_nlsf("
            f"synth_tables(), {case['grid']},"
            f" {ilist(case['stage2'])}, prev_nlsf()),"
            f" {flist(case['expected'])})\n")
    elif kind == "nlsf2a":
        lines.append(
            f"    assert approx_vec({P}.smpl_nlsf2a("
            f"{flist(case['nlsf'])}), {flist(case['expected'])})\n")
    elif kind == "lpc_synthesis":
        exp = case["expected"]
        lines.append(
            f"    let r = {P}.smpl_lpc_synthesis("
            f"{flist(case['ex'])}, {flist(case['a'])},"
            f" {flist(case['state'])})\n")
        for ix, v in zip((0, 1, 2, 5, 40, 79), exp["samples"]):
            lines.append(f"    assert approx(r.out[{ix}], {v!r})\n")
        lines.append(
            "    let total: f64 = 0.0\n"
            "    for v in r.out { total = total + v }\n"
            f"    assert approx(total, {exp['sum']!r})\n"
            f"    assert approx_vec(r.state, {flist(exp['state'])})\n")
    elif kind == "gain_lin":
        lines.append(
            f"    assert approx({P}.smpl_gain_lin({case['a']}),"
            f" {case['expected']!r})\n")
    elif kind == "floor_f32":
        lines.append(
            f"    assert {P}.smpl_floor_f32({case['a']!r})"
            f" == {case['expected']!r}\n")
    elif kind == "frac_ltp":
        exp = case["expected"]
        lines.append(
            f"    let r = {P}.smpl_frac_ltp("
            f"[{case['lag']!r}, {case['lag']!r}], 2,"
            f" make_sig(1112), 80, 728)\n"
            f"    assert approx_vec(r.out, {flist(exp['out'])})\n")
        for ix, v in zip((0, 40, 80, 120, 200),
                         exp["sig_samples"]):
            lines.append(f"    assert approx(r.sig[{ix}], {v!r})\n")
    elif kind == "exc_gain":
        exp = case["expected"]
        lines.append(
            "    let inp: Vec<f64> = []\n"
            "    for i in 0..160 {\n"
            "        inp.push(((i * 29) % 13).to_f64() / 12.0"
            " - 0.5)\n"
            "    }\n"
            f"    let r = {P}.smpl_exc_gain_apply(80, inp, 0.3,"
            f" -0.2, {case['gain']!r})\n")
        for ix, v in zip((0, 1, 40, 79), exp["samples"]):
            lines.append(f"    assert approx(r.out[{ix}], {v!r})\n")
        lines.append(
            "    let total: f64 = 0.0\n"
            "    for v in r.out { total = total + v }\n"
            f"    assert approx(total, {exp['sum']!r})\n"
            f"    assert approx(r.s0, {exp['s0']!r})\n"
            f"    assert approx(r.s1, {exp['s1']!r})\n")
    elif kind == "ltp_frac_gain":
        lines.append(
            f"    assert approx({P}.smpl_ltp_frac_gain("
            f"{case['a']!r}), {case['expected']!r})\n")
    elif kind == "synth_frames":
        lines.append(
            f"    let st = {P}.smpl_frame_synth_default()\n")
        for (grid, voiced, lags, norm_gain, amp), exp in zip(
                case["sequence"], case["expected"]):
            lines.append(
                "    let stage2: Vec<i64> = []\n"
                "    for _k in 0..16 { stage2.push(4) }\n"
                "    let pulses: Vec<i64> = []\n"
                "    for i in 0..320 {\n"
                f"        pulses.push(if i % 40 == 0"
                f" {{ {amp} }} else {{ 0 }})\n"
                "    }\n"
                f"    let out = {P}.smpl_synth_internal_frame("
                f"move st, synth_tables(), {grid}, stage2,"
                f" prev_nlsf(), pulses, [100, 110, 90, 100],"
                f" {str(voiced).lower()}, {flist(lags)},"
                f" {norm_gain!r})\n"
                f"    st = out.state\n")
            for ix, v in zip(case["sample_ix"], exp["samples"]):
                lines.append(
                    f"    assert approx(out.out[{ix}], {v!r})\n")
            lines.append(
                "    let total: f64 = 0.0\n"
                "    for v in out.out { total = total + v }\n"
                f"    assert approx(total, {exp['sum']!r})\n"
                f"    assert approx_vec(out.nlsf,"
                f" {flist(exp['nlsf'])})\n")
        fs = case["final_state"]
        lines.append(
            f"    assert approx_vec(st.lpc_state,"
            f" {flist(fs['lpc_state'])})\n"
            f"    assert approx(st.gst0, {fs['gst'][0]!r})\n"
            f"    assert approx(st.gst1, {fs['gst'][1]!r})\n")
        for i, v in enumerate(fs["hist_head"]):
            lines.append(
                f"    assert approx(st.ltp_hist[{i}], {v!r})\n")
        for j, v in enumerate(fs["hist_mid"]):
            lines.append(
                f"    assert approx(st.ltp_hist[{720 + j}],"
                f" {v!r})\n")
        for j, v in enumerate(fs["hist_tail"]):
            lines.append(
                f"    assert approx(st.ltp_hist[{1104 + j}],"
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
        (contract / "fixtures" / "voip11m.json").read_text())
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
        name = f"sealed_11m_tests_{start // chunk}.blood"
        prelude = PRELUDE.replace(
            "namespace parcel11_voip.sealed11m",
            f"namespace parcel11_voip.sealed11m{start // chunk}")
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
    print(f"sealed parcel11 11m: {len(cases)} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
