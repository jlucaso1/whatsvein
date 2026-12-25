#!/usr/bin/env python3
"""Sealed-check runner for parcel 11 slice 11tb.

Generates one Blood harness with exactly one test per
appended check in the sealed fixture, executing the
candidate in the verifier overlay, then runs `blood test`
on it. Messages ride as hex in the fixture. Byte, integer
and widened-float values are exact. Until integration
assigns the prefix, fixture ids are provisional
(P11-11tb-NN); the runner does not depend on them.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

P = "parcel11_voip"

PRELUDE = f"""namespace {P}.sealed11tb

priv fn hexval(c: u8) -> u64 {{
    if c >= 48 && c <= 57 {{
        return (c - 48).to_u64()
    }}
    (c - 87).to_u64()
}}

priv fn unhex(s: str) -> Vec<u8> {{
    let b = std.bytes.of_str(s)
    let out: Vec<u8> = []
    let i: u64 = 0
    while i + 1 < b.len() {{
        out.push((hexval(b[i]) * 16
            + hexval(b[i + 1])).to_u8())
        i += 2
    }}
    out
}}

priv fn spots_ok(data: Vec<u8>, len: u64,
    idx: Vec<u64>, vals: Vec<u64>) -> bool {{
    if data.len() != len {{
        return false
    }}
    for i in 0..idx.len() {{
        if data[idx[i]].to_u64() != vals[i] {{
            return false
        }}
    }}
    true
}}

"""


def spots_assert(expr, spec):
    idx = ", ".join(str(i) for i in spec["spots"])
    vals = ", ".join(str(v) for v in spec["vals"])
    return (f"    assert spots_ok({expr}, {spec['len']}, "
            f"[{idx}], [{vals}])\n")


def fields_asserts(var, fields):
    lines = []
    for name, spec in fields.items():
        lines.append(spots_assert(f"{var}.{name}", spec))
    return lines


def gen(case) -> str:
    kind = case["kind"]
    lines = []
    if kind == "lsf_bytes":
        lines.append(
            f"    let seed = {P}.smpl_lsf_seed_decode("
            f"move unhex(\"{case['msg']}\"))?\n")
        lines += fields_asserts("seed", case["fields"])
    elif kind == "lsf_packed_u32":
        lines.append(
            f"    let seed = {P}.smpl_lsf_seed_decode("
            f"move unhex(\"{case['msg']}\"))?\n")
        for name, vals in case["fields"].items():
            lit = ", ".join(str(v) for v in vals)
            lines.append(
                f"    assert seed.{name} == [{lit}]\n")
    elif kind == "lsf_floats":
        lines.append(
            f"    let seed = {P}.smpl_lsf_seed_decode("
            f"move unhex(\"{case['msg']}\"))?\n")
        for name, vals in case["fields"].items():
            lines.append(
                f"    assert seed.{name}.len() "
                f"== {len(vals)}\n")
            for i, v in enumerate(vals):
                lines.append(
                    f"    assert seed.{name}[{i}] "
                    f"== {v!r}\n")
    elif kind == "pitch_bytes":
        lines.append(
            f"    let seed = {P}.smpl_pitch_seed_decode("
            f"move unhex(\"{case['msg']}\"))?\n")
        lines += fields_asserts("seed", case["fields"])
    elif kind == "cc_bytes":
        lines.append(
            f"    let seed = {P}.smpl_cc_seed_decode("
            f"move unhex(\"{case['msg']}\"))?\n")
        lines += fields_asserts("seed", case["fields"])
        lines.append(
            "    assert seed.gain_recon_base == "
            f"{case['gain_recon_base']}\n")
    elif kind == "cc_sint32":
        lit = ", ".join(str(v) for v in case["vals"])
        lines.append(
            f"    let seed = {P}.smpl_cc_seed_decode("
            f"move unhex(\"{case['msg']}\"))?\n"
            f"    assert seed.acbgains_cb_hr_q14 "
            f"== [{lit}]\n")
    elif kind == "heap_window":
        lines.append(
            f"    let win = {P}.smpl_heap_window_decode("
            f"move unhex(\"{case['msg']}\"))?\n"
            f"    assert win.regions.len() "
            f"== {len(case['regions'])}\n")
        for i, reg in enumerate(case["regions"]):
            lines.append(
                f"    assert win.regions[{i}].base "
                f"== {reg['base']}\n")
            lines.append(spots_assert(
                f"win.regions[{i}].data", reg))
        for name in ("g_cc", "g_nrg", "g_pitch", "g_clk"):
            lines.append(
                f"    assert win.{name} == {case[name]}\n")
    elif kind == "unknown_skip":
        lines.append(
            f"    let seed = {P}.smpl_pitch_seed_decode("
            f"move unhex(\"{case['msg']}\"))?\n")
        lines.append(spots_assert(
            "seed.blocksegs_bitstream", case["first"]))
        lines.append(
            "    assert seed.blocksegs2idx.is_empty()\n")
    elif kind == "repeated_fields":
        lit = ", ".join(str(v) for v in case["cb_16"])
        lines.append(
            f"    let seed = {P}.smpl_lsf_seed_decode("
            f"move unhex(\"{case['msg']}\"))?\n")
        lines.append(spots_assert("seed.rot_8",
                                  case["rot_8"]))
        lines.append(
            f"    assert seed.cb_16 == [{lit}]\n")
    elif kind == "empty_defaults":
        lines.append(
            f"    let lsf = {P}.smpl_lsf_seed_decode([])?\n"
            f"    let pitch = "
            f"{P}.smpl_pitch_seed_decode([])?\n"
            f"    let cc = {P}.smpl_cc_seed_decode([])?\n"
            f"    let win = "
            f"{P}.smpl_heap_window_decode([])?\n"
            "    assert lsf.rot_8.is_empty() "
            "&& lsf.mean.is_empty()\n"
            "    assert pitch.delta_lag_dcmfs.is_empty()\n"
            "    assert cc.gain_recon_base == 0 "
            "&& cc.acbgains_cb_hr_q14.is_empty()\n"
            "    assert win.regions.is_empty() "
            "&& win.g_cc == 0 && win.g_clk == 0\n")
    elif kind in ("truncated", "malformed"):
        fn = ("smpl_pitch_seed_decode"
              if kind == "truncated"
              else "smpl_lsf_seed_decode")
        for msg, code in zip(case["msgs"], case["codes"]):
            lines.append(
                "    let outcome = try {\n"
                f"        {P}.{fn}(move unhex(\"{msg}\"))?\n"
                "        \"ok\"\n"
                "    } catch {\n"
                "        e => e.code(),\n"
                "    }\n"
                f"    assert outcome == \"{code}\"\n")
    elif kind == "zlib_load":
        lit = ", ".join(str(v) for v in case["vals"])
        lines.append(
            f"    let seed = {P}.smpl_cc_seed_load("
            f"unhex(\"{case['blob']}\"))?\n")
        lines.append(spots_assert(
            "seed.nrgres_gain4_dcmf", case["first"]))
        lines.append(
            f"    assert seed.acbgains_cb_hr_q14 "
            f"== [{lit}]\n"
            "    assert seed.gain_recon_base == "
            f"{case['gain_recon_base']}\n")
    elif kind == "zlib_reject":
        for blob, code in zip(case["blobs"],
                              case["codes"]):
            lines.append(
                "    let outcome = try {\n"
                f"        {P}.smpl_tables_inflate("
                f"unhex(\"{blob}\"))?\n"
                "        \"ok\"\n"
                "    } catch {\n"
                "        e => e.code(),\n"
                "    }\n"
                f"    assert outcome == \"{code}\"\n")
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
        (contract / "fixtures" / "voip11tb.json").read_text())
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
        name = f"sealed_11tb_tests_{start // chunk}.blood"
        chunk_prelude = PRELUDE.replace(
            "namespace parcel11_voip.sealed11tb",
            f"namespace parcel11_voip.sealed11tb{start // chunk}")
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
    print(f"sealed parcel11 11tb: {len(cases)} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
