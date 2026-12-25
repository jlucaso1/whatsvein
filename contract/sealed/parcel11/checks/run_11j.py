#!/usr/bin/env python3
"""Sealed-check runner for parcel 11 slice 11j.

Generates one Blood harness with exactly one test per appended
check in the sealed fixture, executing the candidate in the
verifier overlay, then runs `blood test` on it. All checks are
exact integer or boolean comparisons.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

P = "parcel11_voip"

PRELUDE = f"""namespace {P}.sealed11j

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

priv fn make_pcm(
    kind: str, seed: i64, amp: i64, length: u64,
) -> Vec<i64> {{
    let out: Vec<i64> = []
    let s = seed & 4294967295
    for i in 0..length {{
        if kind == "silence" {{
            out.push(0)
        }} else if kind == "alt" {{
            out.push(if i % 2 == 0 {{ amp }} else {{ -amp }})
        }} else if kind == "ramp" {{
            out.push(((i % 64).to_i64() - 32) * amp / 32)
        }} else if kind == "impulse" {{
            out.push(if i % 80 == 0 {{ amp }} else {{ 0 }})
        }} else if kind == "steps" {{
            out.push(if (i / 160) % 2 == 0 {{ amp }} else {{ -(amp / 2) }})
        }} else if kind == "lcg" {{
            s = (s * 1664525 + 1013904223) & 4294967295
            out.push((s >> 16) % (2 * amp + 1) - amp)
        }} else {{
            s = (s * 1664525 + 1013904223) & 4294967295
            out.push((s >> 16) % 41 - 20)
        }}
    }}
    out
}}

priv fn state_join(st: {P}.SmplVadState) -> str {{
    let parts: Vec<i64> = []
    for v in st.ana_state {{ parts.push(v) }}
    for v in st.ana_state1 {{ parts.push(v) }}
    for v in st.ana_state2 {{ parts.push(v) }}
    for v in st.xnrg_subfr {{ parts.push(v) }}
    for v in st.nl {{ parts.push(v) }}
    for v in st.inv_nl {{ parts.push(v) }}
    for v in st.noise_level_bias {{ parts.push(v) }}
    parts.push(st.counter)
    parts.push(st.hp_state)
    parts.push(st.remaining_dtx_hangover)
    parts.push(st.hangover_ms)
    join_i64(parts)
}}
"""


def state_expected(snap: dict) -> str:
    parts = []
    for key in ("ana_state", "ana_state1", "ana_state2",
                "xnrg_subfr", "nl", "inv_nl", "noise_level_bias"):
        parts += [str(v) for v in snap[key]]
    parts += [str(snap[k]) for k in (
        "counter", "hp_state", "remaining_dtx_hangover",
        "hangover_ms")]
    return ",".join(parts)


def gen(case: dict) -> str:
    kind = case["kind"]
    lines = []
    if kind == "constants11j":
        lines.append(
            f"    assert {P}.SMPL_VAD_N_BANDS == 4\n"
            f"    assert {P}.SMPL_VAD_DTX_THRES_Q8 == 12\n"
            f"    assert {P}.SMPL_VAD_HANGOVER_MS == 60\n")
    elif kind in ("sat16", "clz32", "lin2log", "sqrt_approx",
                  "sigm_q15"):
        fn = {"sat16": "silk_sat16", "clz32": "silk_clz32",
              "lin2log": "silk_lin2log",
              "sqrt_approx": "silk_sqrt_approx",
              "sigm_q15": "silk_sigm_q15"}[kind]
        lines.append(
            f"    assert {P}.{fn}({case['a']}) == {case['expected']}\n")
    elif kind in ("smulwb", "smulww", "smulbb", "add_pos_sat32",
                  "ror32"):
        fn = {"smulwb": "silk_smulwb", "smulww": "silk_smulww",
              "smulbb": "silk_smulbb",
              "add_pos_sat32": "silk_add_pos_sat32",
              "ror32": "silk_ror32"}[kind]
        lines.append(
            f"    assert {P}.{fn}({case['a']}, {case['b']})"
            f" == {case['expected']}\n")
    elif kind in ("smlabb", "smlawb"):
        fn = "silk_smlabb" if kind == "smlabb" else "silk_smlawb"
        lines.append(
            f"    assert {P}.{fn}({case['a']}, {case['b']},"
            f" {case['c']}) == {case['expected']}\n")
    elif kind == "clz_frac":
        lines.append(
            f"    let cf = {P}.silk_clz_frac({case['a']})\n"
            f"    assert cf.lz == {case['expected'][0]}\n"
            f"    assert cf.frac_q7 == {case['expected'][1]}\n")
    elif kind == "vad_new":
        lines.append(
            f"    assert state_join({P}.smpl_vad_new())"
            f" == \"{state_expected(case['expected'])}\"\n")
    elif kind == "vad_packets":
        lines.append(f"    let st = {P}.smpl_vad_new()\n")
        for key, value in case["tuning"].items():
            lines.append(f"    st.{key} = {value}\n")
        framelen = case["framelen"]
        for (pk, seed, amp), exp in zip(case["sequence"],
                                        case["expected"]):
            sa = ",".join(str(v) for v in exp["sa_q8"])
            lines.append(
                f"    let pcm = make_pcm(\"{pk}\", {seed}, {amp},"
                f" {3 * framelen})\n"
                f"    let out = {P}.smpl_vad_process_packet("
                f"move st, pcm, {framelen})\n"
                f"    st = out.state\n"
                f"    assert join_i64(out.sa_q8) == \"{sa}\"\n"
                f"    assert out.coded_as_active_voice"
                f" == {str(exp['coded']).lower()}\n"
                f"    assert out.speech_detected"
                f" == {str(exp['speech']).lower()}\n")
        lines.append(
            f"    assert state_join(st)"
            f" == \"{state_expected(case['final_state'])}\"\n")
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
        (contract / "fixtures" / "voip11j.json").read_text())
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
        name = f"sealed_11j_tests_{start // chunk}.blood"
        prelude = PRELUDE.replace(
            "namespace parcel11_voip.sealed11j",
            f"namespace parcel11_voip.sealed11j{start // chunk}")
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
    print(f"sealed parcel11 11j: {len(cases)} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
