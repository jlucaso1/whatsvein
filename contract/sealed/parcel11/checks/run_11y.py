#!/usr/bin/env python3
"""Sealed-check runner for parcel 11 slice 11y.

Generates one Blood harness with exactly one test per
appended check in the sealed fixture, executing the
candidate in the verifier overlay, then runs `blood test`
on it. Synthetic signals and the phi impulse-response
fixture regenerate from the same formulas the seal script
used. Float checks use the named tolerance CELP_TOL
(1e-9); pulse positions, signs and counts are exact.
Until integration assigns the prefix, fixture ids are
provisional (P11-11y-NN); the runner does not depend on
them.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

P = "parcel11_voip"
TOL = "0.000000001"

PRELUDE = f"""namespace {P}.sealed11y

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

priv fn zeros(n: u64) -> Vec<f64> {{
    let out: Vec<f64> = []
    for _i in 0..n {{
        out.push(0.0)
    }}
    out
}}

priv fn encoder(perc: u64, sub: u64)
    -> {P}.SmplCelpEncoder {{
    let enc = {P}.smpl_celp_encoder_new(
        false, perc, sub, 4)
    for i in 0..160 {{
        enc.phi[i] = std.f64.pow(0.9, i.to_f64())
    }}
    for i in 0..320 {{
        let k = i.to_i64() - 160
        if k < 0 {{
            k = -k
        }}
        enc.phi_flip[i] = std.f64.pow(0.9, k.to_f64())
    }}
    enc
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
    kind = case["kind"]
    lines = []
    if kind.startswith("deldec_"):
        d_expr = (f"zeros({case['sub']})" if case["zero"]
                  else f"signal({case['sub']})")
        lines.append(
            f"    let enc = encoder({case['perc']}, "
            f"{case['sub']})\n"
            f"    let out = {P}.smpl_celp_fcb_search_deldec("
            f"mut enc, {d_expr}, {case['sharp']!r}, "
            f"{case['lag']}, "
            f"[{case['wpp'][0]!r}, {case['wpp'][1]!r}], "
            f"[{case['mx'][0]}, {case['mx'][1]}], "
            f"surv({case['surv']}))\n")
        lines += exact_all("out.n_pulses",
                           case["n_pulses"])
        lines += exact_all("out.pulses", case["pulses"])
        lines += close_spots("out.wnrg", (0, 1),
                             case["wnrg"])
        lines += close_spots("out.gain_from_search",
                             (0, 1), case["gain"])
        lines += close_spots("out.fcb_wnrg", (0, 1),
                             case["fcb_wnrg"])
    elif kind == "check_pair":
        lines.append(
            "    let enc = encoder(32, 80)\n"
            "    enc.fcb_search.fcbs[0].wnrg = 5.0\n"
            "    enc.fcb_search.fcbs[0].n_pulses = 2\n"
            "    enc.fcb_search.fcbs[0].pos_new = 3\n"
            "    enc.fcb_search.fcbs[0].sign_new = 1.0\n"
            "    enc.fcb_search.fcbs[0].sgntr = 42\n"
            "    enc.fcb_search.states_read[0]"
            ".pulse_positions[0] = 7\n"
            "    enc.fcb_search.states_read[0].num[3]"
            " = 2.5\n"
            f"    let best = {P}.smpl_fcb_default()\n"
            f"    let best_state = {P}.smpl_fcb_state_new()\n"
            f"    let thr1 = {P}."
            "smpl_celp_check_if_better_deldec("
            "enc.clone(), 0, mut best, mut best_state,"
            " 0.0, 1.0)\n"
            f"    assert close(thr1, {case['thr'][0]!r})\n"
            "    assert close(best.wnrg, "
            f"{case['best1_wnrg']!r})\n"
            f"    assert best.pos_new == {case['best1_pos']}\n"
            f"    assert best.n_pulses == {case['best1_n']}\n"
            "    assert best_state.pulse_positions[0] == "
            f"{case['state_pos']}\n"
            f"    let thr2 = {P}."
            "smpl_celp_check_if_better_deldec("
            "enc.clone(), 0, mut best, mut best_state,"
            " thr1, 1.0)\n"
            f"    assert close(thr2, {case['thr'][1]!r})\n"
            "    enc.fcb_search.fcb_candidates[0].wnrg"
            " = 9.0\n"
            "    enc.fcb_search.fcb_candidates[0].n_pulses"
            " = 3\n"
            "    enc.fcb_search.fcb_candidates[0].pos_new"
            " = 4\n"
            "    enc.fcb_search.fcb_candidates[0].sign_new"
            " = -1.0\n"
            "    enc.fcb_search.fcb_candidates[0].sgntr"
            " = 43\n"
            f"    let thr3 = {P}."
            "smpl_celp_check_if_better_deldec_cand("
            "enc.clone(), 0, mut best, mut best_state,"
            " thr2, 1.0)\n"
            f"    assert close(thr3, {case['thr'][2]!r})\n"
            f"    assert best.pos_new == {case['best_pos']}\n"
            f"    assert best.n_pulses == {case['best_n']}\n"
            "    assert close(best.sign_new, "
            f"{case['best_sign']!r})\n")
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
        (contract / "fixtures" / "voip11y.json").read_text())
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
        name = f"sealed_11y_tests_{start // chunk}.blood"
        chunk_prelude = PRELUDE.replace(
            "namespace parcel11_voip.sealed11y",
            f"namespace parcel11_voip.sealed11y{start // chunk}")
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
    print(f"sealed parcel11 11y: {len(cases)} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
