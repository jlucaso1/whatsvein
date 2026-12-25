#!/usr/bin/env python3
"""Sealed-check runner for parcel 11 slice 11o.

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

PRELUDE = f"""namespace {P}.sealed11o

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

priv fn pitch_cdf(n: u64, step: u64) -> Vec<u64> {{
    let out: Vec<u64> = []
    for i in 0..n + 1 {{
        out.push(i * step)
    }}
    out
}}

priv fn pitch_test_tables() -> parcel11_voip.SmplPitchTables {{
    let delta_cmfs: Vec<Vec<u64>> = []
    for _i in 0..201 {{
        delta_cmfs.push(pitch_cdf(9, 3276))
    }}
    let delta_bounds: Vec<Vec<i64>> = []
    for di in 0..10 {{
        delta_bounds.push([di.to_i64(), di.to_i64() + 8])
    }}
    let contour_map: Vec<i64> = []
    for i in 0..217 {{
        contour_map.push((i % 16).to_i64() + 1)
    }}
    let contours: Vec<parcel11_voip.SmplContour> = []
    for c in 0..16 {{
        let lags: Vec<i64> = []
        for s in 0..8 {{
            lags.push(40 + c.to_i64() + 2 * s.to_i64())
        }}
        contours.push(parcel11_voip.SmplContour {{
            lags: lags,
            seglens: [2, 2, 2, 2, 0, 0, 0, 0],
            seg_count: 4,
        }})
    }}
    let frac: Vec<Vec<u64>> = []
    for _s in 0..3 {{
        frac.push(pitch_cdf(8191, 4))
    }}
    parcel11_voip.SmplPitchTables {{
        num_contours: 16,
        lag_cdf: pitch_cdf(16, 2048),
        delta_cmfs: delta_cmfs,
        delta_bounds: delta_bounds,
        contour_map: contour_map,
        contours: contours,
        frac: frac,
    }}
}}

priv fn cc_gain_test_tables() -> parcel11_voip.SmplCcGainTables {{
    let rows_hr: Vec<Vec<u64>> = []
    let rows_lr: Vec<Vec<u64>> = []
    for _i in 0..17 {{
        rows_hr.push(pitch_cdf(16, 2048))
        rows_lr.push(pitch_cdf(16, 1024))
    }}
    let weights_hr: Vec<Vec<i64>> = []
    let weights_lr: Vec<Vec<i64>> = []
    for gi in 0..17 {{
        weights_hr.push([gi.to_i64() * 1000, gi.to_i64() * 500])
        weights_lr.push([gi.to_i64() * 100, gi.to_i64() * 50])
    }}
    parcel11_voip.SmplCcGainTables {{
        acbgain_hr: rows_hr,
        acbgain_lr: rows_lr,
        weights_hr: weights_hr,
        weights_lr: weights_lr,
        fcbgain_v: pitch_cdf(34, 512),
        fcbgain_v_delta: pitch_cdf(127, 256),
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
        f"    assert {var}.prev_gain_idx"
        f" == {snap['prev_gain_idx']}\n"
        f"    assert {var}.prev_filt_idx"
        f" == {snap['prev_filt_idx']}\n"
        f"    assert {var}.prev_lag == {snap['prev_lag']}\n"
        f"    assert {var}.prev_frac_lag"
        f" == {snap['prev_frac_lag']}\n"]


def gen(case: dict) -> str:
    kind = case["kind"]
    lines = []
    if kind == "constants11o":
        lines.append(
            "    let t = pitch_test_tables()\n"
            "    assert t.num_contours == 16\n"
            "    assert t.contour_map.len() == 217\n")
    elif kind == "pitch_decode":
        lines.append(
            f"    let dec = {P}.range_decoder_new("
            f"make_frame({case['seed']}))\n"
            f"    let st = {P}.smpl_lsf_state_default()\n"
            "    st.prev_gain_idx = -1\n"
            "    st.prev_filt_idx = -1\n"
            "    st.prev_lag = -1\n"
            "    st.prev_frac_lag = -1\n")
        for (p6, counts), exp in zip(case["frames"],
                                     case["expected"]):
            counts_s = "[" + ", ".join(str(c) for c in counts) + "]"
            lines.append(
                f"    let r = {P}.smpl_decode_pitch(mut dec,"
                f" pitch_test_tables(), cc_gain_test_tables(),"
                f" move st, 4, {p6}, {counts_s})\n"
                f"    st = r.state\n"
                f"    assert r.lag == {exp['lag']}\n"
                f"    assert r.contour == {exp['contour']}\n"
                f"    assert r.num_seg == {exp['num_seg']}\n"
                f"    assert r.num_subfr == {exp['num_subfr']}\n"
                f"    assert dec.err == {exp['err']}\n")
            for field in ("gain_idx", "filt_idx", "int_lag_q6",
                          "block_lags", "sample_lag_q6"):
                for k, v in enumerate(exp[field]):
                    lines.append(
                        f"    assert r.{field}[{k}] == {v}\n")
            lines += state_asserts("st", exp["state"])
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
        (contract / "fixtures" / "voip11o.json").read_text())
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
        name = f"sealed_11o_tests_{start // chunk}.blood"
        prelude = PRELUDE.replace(
            "namespace parcel11_voip.sealed11o",
            f"namespace parcel11_voip.sealed11o{start // chunk}")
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
    print(f"sealed parcel11 11o: {len(cases)} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
