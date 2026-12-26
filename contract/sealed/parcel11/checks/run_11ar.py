#!/usr/bin/env python3
"""Sealed-check runner for parcel 11 slice 11ar.

Generates one Blood harness with exactly one test per
appended check in the sealed fixture, executing the
candidate in the verifier overlay, then runs `blood test`
on it. Thresholds are the oracle stream tests: low-rate
and rate-switch correlation above 0.999 with level in
0.97..1.03, 120 ms correlation above 0.95. Until
integration assigns the prefix, fixture ids are
provisional (P11-11ar-NN); the runner does not depend
on them.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

FX = {}


def capture_fn(name, frames):
    hexes = ",\n        ".join(f'"{f}"' for f in frames)
    return f"""priv fn {name}() -> Vec<Vec<u8>> {{
    let hexes: Vec<str> = [
        {hexes},
    ]
    let out: Vec<Vec<u8>> = []
    for hex in hexes {{
        out.push(unhex(hex))
    }}
    out
}}
"""


def prelude():
    return f"""namespace parcel11_voip.sealed11ar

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

{capture_fn("low_capture", FX["low_frames"])}
{capture_fn("ms120_capture", FX["ms120_frames"])}
{capture_fn("switch_capture", FX["switch_frames"])}
priv fn low_ref() -> Vec<f64> {{
    parcel11_voip.mlow_pcm_from_s16le(
        unhex("{FX["low_ref"]}"))
}}

priv fn ms120_ref() -> Vec<f64> {{
    parcel11_voip.mlow_pcm_from_s16le(
        unhex("{FX["ms120_ref"]}"))
}}

priv fn switch_ref() -> Vec<f64> {{
    parcel11_voip.mlow_pcm_from_s16le(
        unhex("{FX["switch_ref"]}"))
}}

priv fn decode(frames: Vec<Vec<u8>>) -> Vec<f64>
    fails {{ parcel11_voip.SmplBlobError }} {{
    let shell = parcel11_voip.\
        mlow_decoder_shell_new()?
    parcel11_voip.mlow_decode_capture(
        mut shell, frames)
}}
"""


def metric(stream, ref, lo, hi, corr, level=True):
    out = f"""    let out = decode({stream}_capture())?
    let refp = {ref}_ref()
    assert out.len() == refp.len()
    let m = parcel11_voip.\
        mlow_pcm_window_corr_level(
            refp, out, {lo}, {hi})
    assert m.corr > {corr}
"""
    if level:
        out += """    assert m.level > 0.97
    assert m.level < 1.03
"""
    return out


def gen(case) -> str:
    kind = case["kind"]
    if kind == "constants11ar":
        return (f"    let a: u64 = {case['low']}\n"
                "    assert a == 110\n"
                f"    let b: u64 = {case['ms120']}\n"
                "    assert b == 8\n"
                f"    let c: u64 = {case['switch']}\n"
                "    assert c == 110\n")
    if kind == "low_len":
        return """    let out = decode(low_capture())?
    assert out.len() == 105600
"""
    if kind == "low_corr":
        return metric("low", "low", 0, 105600, "0.999",
                      level=False)
    if kind == "low_level":
        return metric("low", "low", 0, 105600, "0.9")
    if kind == "ms120_corr":
        return metric("ms120", "ms120", 0, 15360, "0.95",
                      level=False)
    if kind == "ms120_level":
        return metric("ms120", "ms120", 0, 15360, "0.9")
    if kind == "switch_len":
        return """    let out = decode(switch_capture())?
    assert out.len() == 105600
"""
    if kind == "switch_corr":
        return metric("switch", "switch", 0, 105600,
                      "0.999", level=False)
    if kind == "switch_level":
        return metric("switch", "switch", 0, 105600, "0.9")
    if kind == "switch_window_hl":
        return metric("switch", "switch", 27 * 960,
                      34 * 960, "0.999")
    if kind == "switch_window_lh":
        return metric("switch", "switch", 77 * 960,
                      84 * 960, "0.999")
    if kind == "low_toc":
        return """    for frame in low_capture() {
        assert frame[0] & 4 != 0
    }
"""
    if kind == "ms120_toc":
        return """    for frame in ms120_capture() {
        assert frame[0] == 88
    }
"""
    if kind == "switch_toc":
        return """    let frames = switch_capture()
    for k in 0..frames.len() {
        let low = frames[k][0] & 4 != 0
        assert low == (k >= 30 && k < 80)
    }
"""
    raise ValueError(kind)


def main() -> int:
    global FX
    root = Path(__file__).resolve().parents[4]
    contract = Path(os.environ.get(
        "CONTRACT_DIR", root / "contract" / "sealed" / "parcel11"))
    overlay = Path(os.environ.get(
        "OVERLAY_DIR", root / "parcels" / "parcel11-voip"))
    blood = os.environ.get(
        "BLOOD_BIN", str(root / "tools" / "blood-0.0.22" / "blood"))
    if not Path(blood).is_file():
        blood = str(Path.home() / "workspace" / ".tools" / "blood")
    FX = json.loads(
        (contract / "fixtures" / "voip11ar.json").read_text())
    cases = FX["cases"]
    parts = []
    for case in cases:
        parts.append(
            f'test "{case["id"]} {case["kind"]}" {{\n'
            f"{gen(case)}}}\n")
    env = dict(os.environ)
    env["BLOOD_NO_VERDICT_CACHE"] = "1"
    env["NO_COLOR"] = "1"
    name = "sealed_11ar_tests_0.blood"
    (overlay / name).write_text(
        "\n".join([prelude()] + parts))
    result = subprocess.run(
        [blood, "test", name], cwd=overlay, env=env,
        capture_output=True, text=True, timeout=900)
    sys.stdout.write(result.stdout)
    sys.stderr.write(result.stderr)
    if result.returncode != 0:
        return 1
    if f"passed={len(cases)}" not in result.stdout:
        print(f"expected {len(cases)} passed in {name}",
              file=sys.stderr)
        return 1
    print(f"sealed parcel11 11ar: {len(cases)} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
