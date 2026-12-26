#!/usr/bin/env python3
"""Sealed-check runner for parcel 11 slice 11ax.

Generates one Blood harness with exactly one test per
appended check in the sealed fixture, executing the
candidate in the verifier overlay, then runs `blood test`
on it. Bounds are the measured per-sample
error budget in s16 LSB with headroom after the
decoder HP lag mean and excitation tilt correction,
tighter than the 11au budget. Until
integration assigns the prefix, fixture ids are
provisional (P11-11ax-NN); the runner does not depend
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
    return f"""namespace parcel11_voip.sealed11ax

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


def diff(stream, field, op):
    return f"""    let out = decode({stream}_capture())?
    let refp = {stream}_ref()
    assert out.len() == refp.len()
    let d = parcel11_voip.mlow_pcm_diff_stats(
        refp, out)
    assert d.{field} {op} {{bound}}
"""


def gen(case) -> str:
    kind = case["kind"]
    if kind == "constants11ax":
        return (f"    let a: u64 = {case['low']}\n"
                "    assert a == 110\n"
                f"    let b: u64 = {case['ms120']}\n"
                "    assert b == 8\n"
                f"    let c: u64 = {case['switch']}\n"
                "    assert c == 110\n")
    if kind == "switch_lowseg_mean":
        return f"""    let out = decode(switch_capture())?
    let refp = switch_ref()
    assert out.len() == refp.len()
    let d = parcel11_voip.mlow_pcm_diff_window(
        refp, out, 28800, 76800)
    assert d.mean_abs_lsb < {case['bound']}
"""
    stream, _, what = kind.rpartition("_")
    field = {"max": "max_abs_lsb",
             "mean": "mean_abs_lsb",
             "rms": "rms_lsb",
             "exact": "exact_fraction",
             "within1": "within1_fraction"}[what]
    op = ">" if what in ("exact", "within1") else "<"
    return diff(stream, field, op).format(
        bound=case["bound"])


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
        (contract / "fixtures" / "voip11ax.json").read_text())
    cases = FX["cases"]
    parts = []
    for case in cases:
        parts.append(
            f'test "{case["id"]} {case["kind"]}" {{\n'
            f"{gen(case)}}}\n")
    env = dict(os.environ)
    env["BLOOD_NO_VERDICT_CACHE"] = "1"
    env["NO_COLOR"] = "1"
    name = "sealed_11ax_tests_0.blood"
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
    print(f"sealed parcel11 11ax: {len(cases)} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
