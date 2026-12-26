#!/usr/bin/env python3
"""Sealed-check runner for parcel 11 slice 11aq.

Generates one Blood harness with exactly one test per
appended check in the sealed fixture, executing the
candidate in the verifier overlay, then runs `blood test`
on it. Thresholds are the oracle quality harness bands
against the reference decode statistics in the fixture.
Until integration assigns the prefix, fixture ids are
provisional (P11-11aq-NN); the runner does not depend
on them.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

FX = {}


def prelude():
    hexes = ",\n        ".join(f'"{f}"' for f in FX["frames"])
    pkt = ", ".join(repr(v) for v in FX["ref_packet_rms"])
    return f"""namespace parcel11_voip.sealed11aq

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

priv fn capture() -> Vec<Vec<u8>> {{
    let hexes: Vec<str> = [
        {hexes},
    ]
    let out: Vec<Vec<u8>> = []
    for hex in hexes {{
        out.push(unhex(hex))
    }}
    out
}}

priv fn ref_packet_rms() -> Vec<f64> {{
    [{pkt}]
}}

priv fn decode_all() -> Vec<f64>
    fails {{ parcel11_voip.SmplBlobError }} {{
    let shell = parcel11_voip.\
        mlow_decoder_shell_new()?
    parcel11_voip.mlow_decode_capture(
        mut shell, capture())
}}
"""


def gen(case) -> str:
    kind = case["kind"]
    ref_rms = FX["ref_rms"]
    band = FX["ref_band"]
    if kind == "constants11aq":
        return (f"    let nf: u64 = {case['frames']}\n"
                "    assert nf == 110\n"
                f"    let nr: u64 = {case['ref_len']}\n"
                "    assert nr == 105600\n"
                "    assert capture().len() == 110\n")
    if kind == "capture_len":
        return """    let out = decode_all()?
    assert out.len() == 105600
"""
    if kind == "capture_rms":
        return f"""    let out = decode_all()?
    let r = parcel11_voip.mlow_pcm_rms(out)
    assert r > {ref_rms!r} * 0.4
    assert r < {ref_rms!r} * 2.2
"""
    if kind == "capture_gap":
        return """    let out = decode_all()?
    let gap = parcel11_voip.\
        mlow_pcm_near_zero_fraction(out)
    assert gap < 0.32
"""
    if kind == "capture_band_hi":
        return f"""    let out = decode_all()?
    let band = parcel11_voip.\
        mlow_pcm_band_energy(out)
    assert band.hi > {band[2]!r} * 0.35
    assert band.hi < {band[2]!r} * 3.0
"""
    if kind == "capture_band_lo":
        return f"""    let out = decode_all()?
    let band = parcel11_voip.\
        mlow_pcm_band_energy(out)
    assert band.lo < {band[0]!r} * 2.5
    assert band.lo > 0.0
"""
    if kind == "capture_envelope":
        return """    let out = decode_all()?
    let env = parcel11_voip.\
        mlow_pcm_packet_rms(out)
    assert env.len() == 110
    let best = parcel11_voip.\
        mlow_pcm_best_delay_corr(
            ref_packet_rms(), env, 0)
    assert best.corr > 0.8
"""
    if kind == "capture_quiet":
        return """    let out = decode_all()?
    let env = parcel11_voip.\
        mlow_pcm_packet_rms(out)
    assert env[62] < 0.01
    assert env[0] > 0.02
"""
    if kind == "metrics_gap_silence":
        return """    let x: Vec<f64> = []
    for _i in 0..960 {
        x.push(0.0)
    }
    assert parcel11_voip.\
        mlow_pcm_near_zero_fraction(x) == 0.0
"""
    if kind == "metrics_gap_active":
        return """    let x: Vec<f64> = []
    for i in 0..960 {
        if i % 2 == 0 {
            x.push(0.1)
        } else {
            x.push(0.0)
        }
    }
    let gap = parcel11_voip.\
        mlow_pcm_near_zero_fraction(x)
    assert gap > 0.49 && gap < 0.51
"""
    if kind == "metrics_goertzel":
        return """    let x: Vec<f64> = []
    for i in 0..960 {
        x.push(0.3 * std.f64.sin(
            i.to_f64() * 6.283185307179586
                * 220.0 / 16000.0))
    }
    assert parcel11_voip.mlow_pcm_goertzel(
        x.clone(), 220.0)
        > parcel11_voip.mlow_pcm_goertzel(x, 3000.0)
"""
    if kind == "metrics_band":
        return """    let x: Vec<f64> = []
    for i in 0..1920 {
        x.push(0.3 * std.f64.sin(
            i.to_f64() * 6.283185307179586
                * 220.0 / 16000.0))
    }
    let band = parcel11_voip.\
        mlow_pcm_band_energy(x)
    assert band.lo > band.hi
"""
    if kind == "metrics_packet_rms":
        return """    let x: Vec<f64> = []
    for _i in 0..1920 {
        x.push(0.5)
    }
    let env = parcel11_voip.mlow_pcm_packet_rms(x)
    assert env.len() == 2
    assert env[0] > 0.499 && env[0] < 0.501
    assert env[1] > 0.499 && env[1] < 0.501
"""
    if kind == "capture_repeat":
        return """    let a = decode_all()?
    let b = decode_all()?
    assert a.len() == b.len()
    let ra = parcel11_voip.mlow_pcm_rms(a)
    let rb = parcel11_voip.mlow_pcm_rms(b)
    let d = ra - rb
    assert d < 0.000000000001
    assert d > -0.000000000001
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
        (contract / "fixtures" / "voip11aq.json").read_text())
    cases = FX["cases"]
    parts = []
    for case in cases:
        parts.append(
            f'test "{case["id"]} {case["kind"]}" {{\n'
            f"{gen(case)}}}\n")
    env = dict(os.environ)
    env["BLOOD_NO_VERDICT_CACHE"] = "1"
    env["NO_COLOR"] = "1"
    name = "sealed_11aq_tests_0.blood"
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
    print(f"sealed parcel11 11aq: {len(cases)} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
