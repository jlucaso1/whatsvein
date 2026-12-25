#!/usr/bin/env python3
"""Sealed-check runner for parcel 11 slice 11f.

Generates one Blood harness with exactly one test per appended
check in the sealed fixture, executing the candidate in the
verifier overlay, then runs `blood test` on it.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

P = "parcel11_voip"

PRELUDE = f"""namespace {P}.sealed11f

priv fn join_i64(items: Vec<i64>) -> str {{
    let out = ""
    for i in 0..items.len() {{
        if i > 0 {{
            out = "${{out}},"
        }}
        out = "${{out}}${{items[i]}}"
    }}
    out
}}
"""


def b(value) -> str:
    if value is True:
        return "true"
    if value is False:
        return "false"
    if isinstance(value, str):
        return json.dumps(value)
    if isinstance(value, list):
        return "[" + ", ".join(b(v) for v in value) + "]"
    if isinstance(value, float):
        return repr(value)
    return str(value)


def joined(values) -> str:
    return ",".join(str(v) for v in values)


def gen(case) -> str:
    kind = case["kind"]
    if kind == "constants11f":
        return (f"    assert {P}.SMPL_LPC_ORDER == 16\n"
                f"    assert {P}.SMPL_LPC_NFFT == 512\n"
                f"    assert {P}.SMPL_LPC_BUF_LEN == 448\n"
                f"    assert {P}.SMPL_F_LEN == 257\n")
    if kind == "cos_tab":
        return (f"    assert {P}.silk_lsf_cos_tab()"
                f"[{case['index']}] == {case['expected']}\n")
    if kind == "rshift_round":
        return (f"    assert {P}.silk_rshift_round({case['a']}, "
                f"{case['shift']}) == {case['expected']}\n")
    if kind == "smlaww":
        return (f"    assert {P}.silk_smlaww({case['a']}, "
                f"{case['b']}, {case['c']}) == {case['expected']}\n")
    if kind == "bwexpander":
        return (f"    let got = {P}.silk_bwexpander_32("
                f"{b(case['ar'])}, {case['chirp']})\n"
                f"    assert join_i64(got) == "
                f"{b(joined(case['expected']))}\n")
    if kind == "a2nlsf":
        return (f"    let got = {P}.silk_a2nlsf({b(case['a'])})\n"
                f"    assert join_i64(got) == "
                f"{b(joined(case['expected']))}\n")
    if kind == "lpc_stable":
        return (f"    assert {P}.smpl_lpc_is_stable("
                f"{b(case['a'])}) == {b(case['expected'])}\n")
    if kind == "interpol_weights":
        asserts = "".join(
            f"    assert {P}.smpl_lsf_interpol_weights("
            f"{case['idx']})[{i}] == {repr(v)}\n"
            for i, v in enumerate(case["expected"]))
        return asserts
    if kind == "interpol_lsf":
        lines = [f"    let rows = {P}.smpl_interpol_lsf("
                 f"{b(case['lsf'])}, {b(case['prev'])}, "
                 f"{case['idx']})\n",
                 "    assert rows.len() == 4\n"]
        for j, row in enumerate(case["expected"]):
            for kk, v in enumerate(row):
                lines.append(f"    assert rows[{j}][{kk}] == "
                             f"{repr(v)}\n")
        return "".join(lines)
    if kind == "gain_recon":
        return (f"    assert {P}.smpl_gain_recon_2()"
                f"[{case['index']}] == {case['expected']}\n")
    if kind == "nrg_step":
        return (f"    assert {P}.smpl_nrg_steps()"
                f"[{case['index']}] == {case['expected']}\n")
    if kind == "gain_q_2":
        return (f"    let got = {P}.smpl_gain_q_2({case['main']}, "
                f"{case['delta']})\n"
                f"    assert join_i64(got) == "
                f"{b(joined(case['expected']))}\n")
    if kind == "gain_q_4":
        return (f"    let got = {P}.smpl_gain_q_4({case['main']}, "
                f"{case['step']}, {b(case['cbv'])})\n"
                f"    assert join_i64(got) == "
                f"{b(joined(case['expected']))}\n")
    if kind == "nrg_bucket":
        return (f"    assert {P}.smpl_nrg_bucket({case['cnt']}) "
                f"== {case['expected']}\n")
    if kind == "nrg_min_offset":
        return (f"    assert {P}.smpl_nrg_min_offset("
                f"{case['gain_q']}) == {case['expected']}\n")
    if kind == "params_default":
        return (
            f"    let frame = {P}.smpl_frame_params_default(80)\n"
            "    assert frame.toc == 80\n"
            "    assert frame.config == 0\n"
            "    assert !frame.coded_as_active_voice\n"
            "    assert frame.internal.len() == 3\n"
            "    assert frame.internal[0].lsf.stage2.len() == 16\n"
            "    assert frame.internal[1].pulses.subfr.len() == 4\n"
            "    assert frame.internal[2].pitch.laginds.len() == 8\n"
            "    assert frame.internal[0].gains.nrg_res.len() == 4\n"
            "    assert frame.internal[0].lsf.stage1 == 0\n"
            "    assert frame.internal[0].pitch.blockseg_idx == 0\n")
    raise ValueError(f"unknown kind {kind}")


def main() -> int:
    root = Path(__file__).resolve().parents[4]
    contract = Path(os.environ.get(
        "CONTRACT_DIR", root / "contract" / "sealed" / "parcel11"))
    overlay = Path(os.environ.get(
        "OVERLAY_DIR", root / "parcels" / "parcel11-voip"))
    blood = os.environ.get(
        "BLOOD_BIN", str(root / "tools" / "blood-0.0.22" / "blood"))
    if not Path(blood).is_file():
        blood = "/tmp/blood022/blood"
    fixture = json.loads(
        (contract / "fixtures" / "voip11f.json").read_text())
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
        name = f"sealed_11f_tests_{start // chunk}.blood"
        prelude = PRELUDE.replace(
            "namespace parcel11_voip.sealed11f",
            f"namespace parcel11_voip.sealed11f{start // chunk}")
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
    print(f"sealed parcel11 11f: {len(cases)} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
