#!/usr/bin/env python3
"""Sealed-check runner for parcel 11 slice 11n.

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

PRELUDE = f"""namespace {P}.sealed11n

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

priv fn cdf_uniform(n: u64, step: u64) -> Vec<u64> {{
    let out: Vec<u64> = []
    for i in 0..n + 1 {{
        out.push(i * step)
    }}
    out
}}

priv fn lsf_test_tables() -> parcel11_voip.SmplLsfTables {{
    let stage2: Vec<Vec<Vec<Vec<Vec<u64>>>>> = []
    for _s1 in 0..2 {{
        let by_config: Vec<Vec<Vec<Vec<u64>>>> = []
        for _cfg in 0..2 {{
            let by_grid: Vec<Vec<Vec<u64>>> = []
            for _g in 0..17 {{
                let by_coeff: Vec<Vec<u64>> = []
                for _k in 0..16 {{
                    by_coeff.push(cdf_uniform(8, 4096))
                }}
                by_grid.push(by_coeff)
            }}
            by_config.push(by_grid)
        }}
        stage2.push(by_config)
    }}
    parcel11_voip.SmplLsfTables {{
        lsf_sel: [
            cdf_uniform(2, 16384),
            cdf_uniform(2, 8192),
            cdf_uniform(2, 24576),
        ],
        match1: cdf_uniform(16, 2048),
        match1_alt: cdf_uniform(16, 1024),
        match0: cdf_uniform(16, 4096),
        match0_alt: cdf_uniform(16, 512),
        stage2: stage2,
        extra: cdf_uniform(4, 8192),
    }}
}}

priv fn cc_test_tables() -> parcel11_voip.SmplCcPulseTables {{
    let split: Vec<Vec<u64>> = []
    for total in 1..81 {{
        split.push(cdf_uniform(total + 1, 256))
    }}
    let runlen_max: Vec<i64> = []
    let runlen_cmfs: Vec<Vec<Vec<u64>>> = []
    for oct in 1..11 {{
        let max_samples = oct * 8
        runlen_max.push(max_samples.to_i64())
        let by_c: Vec<Vec<u64>> = []
        for _c in 0..80 {{
            by_c.push(cdf_uniform(max_samples, 64))
        }}
        runlen_cmfs.push(by_c)
    }}
    parcel11_voip.SmplCcPulseTables {{
        n_pulse: [
            cdf_uniform(40, 512),
            cdf_uniform(40, 256),
            cdf_uniform(40, 1024),
        ],
        split: split,
        runlen_max: runlen_max,
        runlen_cmfs: runlen_cmfs,
    }}
}}

priv fn make_frame(seed: u64) -> Vec<u8> {{
    let out: Vec<u8> = []
    let s = seed
    for _i in 0..64 {{
        s = (s * 1664525 + 1013904223) & 4294967295
        out.push(((s >> 16) & 255).to_u8())
    }}
    out
}}

"""

def state_asserts(var: str, snap: dict) -> list:
    return [
        f"    assert {var}.prev_stage1 == {snap['prev_stage1']}\n"
        f"    assert {var}.prev_match"
        f" == {str(snap['prev_match']).lower()}\n"
        f"    assert {var}.have_prev"
        f" == {str(snap['have_prev']).lower()}\n"
        f"    assert {var}.prev_gain_idx"
        f" == {snap['prev_gain_idx']}\n"
        f"    assert {var}.prev_filt_idx"
        f" == {snap['prev_filt_idx']}\n"
        f"    assert {var}.prev_lag == {snap['prev_lag']}\n"
        f"    assert {var}.prev_frac_lag"
        f" == {snap['prev_frac_lag']}\n"
        f"    assert {var}.prev_lagblk == {snap['prev_lagblk']}\n"
        f"    assert {var}.prev_lagidx == {snap['prev_lagidx']}\n"]


def gen(case: dict) -> str:
    kind = case["kind"]
    lines = []
    if kind == "constants11n":
        lines.append(
            f"    assert {P}.smpl_mem8_static(0xe8990) == 80\n")
    elif kind == "mem8_static":
        lines.append(
            f"    assert {P}.smpl_mem8_static({case['a']})"
            f" == {case['expected']}\n")
    elif kind == "advance_lsf":
        lines.append(
            f"    let st = {P}.smpl_lsf_state_default()\n"
            "    st.prev_gain_idx = 5\n"
            "    st.prev_lag = 40\n")
        for (intf, stage1), exp in zip(case["sequence"],
                                       case["expected"]):
            lines.append(
                f"    st = {P}.smpl_advance_lsf_state("
                f"move st, {intf}, {stage1})\n")
            lines += state_asserts("st", exp)
    elif kind == "lsf_decode":
        lines.append(
            f"    let dec = {P}.range_decoder_new("
            f"make_frame({case['seed']}))\n"
            f"    let st = {P}.smpl_lsf_state_default()\n")
        for (intf, active), exp in zip(case["frames"],
                                       case["expected"]):
            lines.append(
                f"    let idx = {P}.smpl_decode_lsf(mut dec,"
                f" lsf_test_tables(), move st, {case['config']},"
                f" {intf}, {str(active).lower()})\n"
                f"    st = idx.state\n"
                f"    assert idx.stage1 == {exp['stage1']}\n"
                f"    assert idx.grid == {exp['grid']}\n"
                f"    assert idx.extra == {exp['extra']}\n")
            for k, v in enumerate(exp["stage2"]):
                lines.append(
                    f"    assert idx.stage2[{k}] == {v}\n")
            lines += state_asserts("st", exp["state"])
            lines.append(f"    assert dec.err == {exp['err']}\n")
    elif kind == "pulse_decode":
        exp = case["expected"]
        lines.append(
            f"    let dec = {P}.range_decoder_new("
            f"make_frame({case['seed']}))\n"
            f"    let r = {P}.smpl_decode_pulses(mut dec,"
            f" cc_test_tables(), {case['p2']}, {case['p3']},"
            f" {case['p4']}, {case['p6']}, {case['s1']})\n"
            f"    assert r.total == {exp['total']}\n"
            f"    assert dec.err == {exp['err']}\n")
        for k, v in enumerate(exp["subfr"]):
            lines.append(f"    assert r.subfr[{k}] == {v}\n")
        lines.append(
            "    let nz: i64 = 0\n"
            "    for v in r.pulses { if v != 0 { nz = nz + 1 } }\n"
            f"    assert nz == {len(exp['sparse'])}\n")
        for pos, v in exp["sparse"]:
            lines.append(f"    assert r.pulses[{pos}] == {v}\n")
    elif kind == "split_3537":
        lines.append(
            f"    let dec = {P}.range_decoder_new(make_frame(17))\n"
            f"    assert {P}.smpl_split_3537(mut dec,"
            f" cc_test_tables(), {case['count']},"
            f" {case['granularity']}) == {case['expected']}\n")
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
        (contract / "fixtures" / "voip11n.json").read_text())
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
        name = f"sealed_11n_tests_{start // chunk}.blood"
        prelude = PRELUDE.replace(
            "namespace parcel11_voip.sealed11n",
            f"namespace parcel11_voip.sealed11n{start // chunk}")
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
    print(f"sealed parcel11 11n: {len(cases)} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
