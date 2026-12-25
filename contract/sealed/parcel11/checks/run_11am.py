#!/usr/bin/env python3
"""Sealed-check runner for parcel 11 slice 11am.

Generates one Blood harness with exactly one test per
appended check in the sealed fixture, executing the
candidate in the verifier overlay, then runs `blood test`
on it. Shell TOC expectations are the oracle silence
records. Until integration assigns the prefix,
fixture ids are provisional (P11-11am-NN); the runner does
not depend on them.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

P = "parcel11_voip"
PRELUDE = """namespace parcel11_voip.sealed11am

priv fn hexval(c: u8) -> u64 {
    if c >= 48 && c <= 57 {
        return (c - 48).to_u64()
    }
    (c - 87).to_u64()
}

priv fn unhex(s: str) -> Vec<u8> {
    let b = std.bytes.of_str(s)
    let out: Vec<u8> = []
    let i: u64 = 0
    while i + 1 < b.len() {
        out.push((hexval(b[i]) * 16
            + hexval(b[i + 1])).to_u8())
        i += 2
    }
    out
}

priv fn pulse_tables(
    cc: parcel11_voip.SmplCcTables)
    -> parcel11_voip.SmplCcPulseTables {
    let runlen_max: Vec<i64> = []
    let runlen_cmfs: Vec<Vec<Vec<u64>>> = []
    for r in cc.runlen.clone() {
        runlen_max.push(r.max_samples)
        runlen_cmfs.push(r.cmfs.clone())
    }
    parcel11_voip.SmplCcPulseTables {
        n_pulse: cc.n_pulse_cmfs.clone(),
        split: cc.split_cmfs.clone(),
        runlen_max: runlen_max,
        runlen_cmfs: runlen_cmfs,
    }
}"""


def pcm_gen(scale):
    return (
        "    let pcm: Vec<f64> = []\n"
        "    for i in 0..960 {\n"
        f"        pcm.push({scale} * std.f64.sin(\n"
        "            i.to_f64() * 6.283185307179586"
        " * 220.0 / 16000.0))\n"
        "    }\n")


def enc_gen(scale, toc=None):
    out = (
        "    let shell = parcel11_voip."
        "mlow_encoder_shell_new()?\n" + pcm_gen(scale) +
        "    let encoded = parcel11_voip."
        "mlow_encoder_shell_encode(mut shell, pcm)\n"
        "    assert encoded.error == \"\"\n"
        "    assert encoded.bytes.len() > 1\n")
    if toc is not None:
        out += f"    assert encoded.bytes[0] == {toc}\n"
    return out


def dec_gen(frame):
    return (
        "    let shell = parcel11_voip."
        "mlow_decoder_shell_new()?\n"
        "    let out = parcel11_voip."
        "mlow_decoder_shell_decode(\n"
        f"        mut shell, unhex(\"{frame}\"))\n"
        "    assert out.len() == 960\n"
        "    assert shell.dec.report.decoded == 3\n"
        "    let energy: f64 = 0.0\n"
        "    for v in out { energy += v * v }\n"
        "    assert energy > 0.0\n")


def gen(case) -> str:
    kind = case["kind"]
    if kind == "constants11am":
        return (
            "    let a: u64 = %d\n    assert a == 18\n" % case["silence_first"] +
            "    let b: u64 = %d\n    assert b == 16\n" % case["silence_settled"] +
            "    let c: u64 = %d\n    assert c == 80\n" % case["tone"])
    if kind in ("enc_shell", "enc_shell_repeat"):
        return (
            "    let shell = parcel11_voip."
            "mlow_encoder_shell_new()?\n"
            "    assert shell.tables.cc.fcbgains_v.len()"
            " == 35\n")
    if kind in ("dec_shell", "dec_shell_repeat"):
        return (
            "    let shell = parcel11_voip."
            "mlow_decoder_shell_new()?\n"
            "    assert shell.tables.pitch.num_contours"
            " == 217\n")
    if kind in ("enc_tone", "enc_tone_repeat"):
        return enc_gen("0.3", 80)
    if kind == "enc_silence_first":
        return enc_gen("0.0", 18)
    if kind in ("enc_quiet", "enc_quiet_repeat"):
        return enc_gen("0.01")
    if kind in ("dec_captured", "dec_captured_repeat"):
        return dec_gen(case["frame"])
    if kind == "roundtrip":
        return (
            "    let enc = parcel11_voip."
            "mlow_encoder_shell_new()?\n"
            "    let dec = parcel11_voip."
            "mlow_decoder_shell_new()?\n" + pcm_gen("0.3") +
            "    let encoded = parcel11_voip."
            "mlow_encoder_shell_encode(mut enc, pcm)\n"
            "    assert encoded.error == \"\"\n"
            "    let out = parcel11_voip."
            "mlow_decoder_shell_decode(\n"
            "        mut dec, encoded.bytes.clone())\n"
            "    assert out.len() == 960\n"
            "    assert dec.dec.report.decoded == 3\n")
    if kind == "enc_reset":
        return (
            "    let shell = parcel11_voip."
            "mlow_encoder_shell_new()?\n"
            "    parcel11_voip.mlow_encoder_shell_reset"
            "(mut shell)\n"
            "    assert shell.tables.cc.fcbgains_v.len()"
            " == 35\n")
    if kind == "dec_reset":
        return (
            "    let shell = parcel11_voip."
            "mlow_decoder_shell_new()?\n"
            "    parcel11_voip.mlow_decoder_shell_reset"
            "(mut shell)\n"
            "    assert shell.dec.report.decoded == 0\n")
    if kind == "silence_sequence":
        return (
            "    let shell = parcel11_voip."
            "mlow_encoder_shell_new()?\n" + pcm_gen("0.0") +
            "    let first = parcel11_voip."
            "mlow_encoder_shell_encode(\n"
            "        mut shell, pcm.clone())\n"
            "    assert first.error == \"\"\n"
            "    let second = parcel11_voip."
            "mlow_encoder_shell_encode(mut shell, pcm)\n"
            "    assert second.error == \"\"\n"
            "    assert second.bytes[0] == 16\n")
    if kind == "speech_after_silence":
        return (
            "    let enc = parcel11_voip."
            "mlow_encoder_shell_new()?\n"
            "    let dec = parcel11_voip."
            "mlow_decoder_shell_new()?\n" + pcm_gen("0.0") +
            "    let quiet = parcel11_voip."
            "mlow_encoder_shell_encode(mut enc, pcm)\n"
            "    let _ = parcel11_voip."
            "mlow_decoder_shell_decode(\n"
            "        mut dec, quiet.bytes.clone())\n"
            + pcm_gen("0.3").replace("pcm", "tone_pcm") +
            "    let tone = parcel11_voip."
            "mlow_encoder_shell_encode(mut enc, tone_pcm)\n"
            "    assert tone.error == \"\"\n"
            "    let out = parcel11_voip."
            "mlow_decoder_shell_decode(\n"
            "        mut dec, tone.bytes.clone())\n"
            "    assert out.len() == 960\n"
            "    assert dec.dec.report.decoded == 3\n")
    raise ValueError(kind)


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
        (contract / "fixtures" / "voip11am.json").read_text())
    cases = fixture["cases"]
    parts = []
    for case in cases:
        parts.append(
            f'test "{case["id"]} {case["kind"]}" {{\n'
            f"{gen(case)}}}\n")
    env = dict(os.environ)
    env["BLOOD_NO_VERDICT_CACHE"] = "1"
    env["NO_COLOR"] = "1"
    name = "sealed_11am_tests_0.blood"
    (overlay / name).write_text(
        "\n".join([PRELUDE] + parts))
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
    print(f"sealed parcel11 11am: {len(cases)} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
