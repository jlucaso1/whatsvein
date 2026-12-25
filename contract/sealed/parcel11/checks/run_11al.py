#!/usr/bin/env python3
"""Sealed-check runner for parcel 11 slice 11al.

Generates one Blood harness with exactly one test per
appended check in the sealed fixture, executing the
candidate in the verifier overlay, then runs `blood test`
on it. Captured-frame parameters are exact against the
oracle vectors. Until integration assigns the prefix,
fixture ids are provisional (P11-11al-NN); the runner does
not depend on them.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

P = "parcel11_voip"
PRELUDE = """namespace parcel11_voip.sealed11al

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


def lit(vals):
    return ", ".join(str(v) for v in vals)


def params_gen(case):
    return (
        "    let tbl = parcel11_voip."
        "smpl_load_decode_tables()?\n"
        f"    let frame = unhex(\"{case['frame']}\")\n"
        "    let body: Vec<u8> = []\n"
        "    for j in 1..frame.len() { body.push(frame[j]) }\n"
        "    let rd = parcel11_voip.range_decoder_new(body)\n"
        "    let lsf = parcel11_voip.smpl_decode_lsf(\n"
        "        mut rd, tbl.lsf.clone(),\n"
        "        move parcel11_voip."
        "smpl_lsf_state_default(), 0, 0, true)\n"
        f"    assert lsf.stage1 == {case['stage1']}\n"
        f"    assert lsf.grid == {case['grid']}\n"
        f"    assert lsf.extra == {case['extra']}\n"
        f"    assert lsf.stage2 == [{lit(case['stage2'])}]\n"
        "    let pulses = parcel11_voip."
        "smpl_decode_pulses(\n"
        "        mut rd, pulse_tables(tbl.cc.clone()),\n"
        "        320, 4, 1, 0, lsf.stage1)\n"
        "    let pr = parcel11_voip.smpl_decode_pitch(\n"
        "        mut rd, tbl.pitch.clone(),\n"
        "        tbl.cc_gain.clone(), move lsf.state,\n"
        "        4, 0, pulses.subfr.clone())\n"
        f"    assert pr.gain_idx == [{lit(case['gain_idx'])}]\n"
        f"    assert pr.filt_idx == [{lit(case['filt_idx'])}]\n"
        f"    assert pr.lag == {case['lag']}\n"
        f"    assert pr.contour == {case['contour']}\n"
        "    assert rd.err == 0\n")


def decode_gen(frame):
    return (
        "    let tbl = parcel11_voip."
        "smpl_load_decode_tables()?\n"
        "    let dec = parcel11_voip."
        "mlow_decoder_orch_new()\n"
        "    let out = parcel11_voip."
        "mlow_decoder_orch_decode(\n"
        f"        tbl, mut dec, unhex(\"{frame}\"))\n"
        "    assert out.len() == 960\n"
        "    assert dec.report.decoded == 3\n"
        "    let energy: f64 = 0.0\n"
        "    for v in out { energy += v * v }\n"
        "    assert energy > 0.0\n")


def roundtrip_gen(scale):
    return (
        "    let pcm: Vec<f64> = []\n"
        "    for i in 0..960 {\n"
        f"        pcm.push({scale} * std.f64.sin(\n"
        "            i.to_f64() * 6.283185307179586"
        " * 220.0 / 16000.0))\n"
        "    }\n"
        "    let enc = parcel11_voip.mlow_encoder_new()\n"
        "    let encoded = parcel11_voip."
        "mlow_encoder_encode(\n"
        "        parcel11_voip.smpl_load_encode_tables()?,"
        " mut enc, pcm)\n"
        "    assert encoded.error == \"\"\n"
        "    assert encoded.bytes.len() > 1\n"
        "    let dec = parcel11_voip."
        "mlow_decoder_orch_new()\n"
        "    let out = parcel11_voip."
        "mlow_decoder_orch_decode(\n"
        "        parcel11_voip.smpl_load_decode_tables()?,"
        " mut dec, encoded.bytes.clone())\n"
        "    assert out.len() == 960\n"
        "    assert dec.report.decoded == 3\n")


def gen(case) -> str:
    kind = case["kind"]
    if kind == "constants11al":
        return ("    assert parcel11_voip."
                "SMPL_ENCODE_FRAME_SAMPS == 960\n")
    if kind in ("params", "params_repeat"):
        return params_gen(case)
    if kind == "decode":
        return decode_gen(case["frame"])
    if kind == "decode_twice":
        return decode_gen(case["frame"])
    if kind == "roundtrip":
        return roundtrip_gen("0.3")
    if kind == "roundtrip_quiet":
        return roundtrip_gen("0.01")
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
        (contract / "fixtures" / "voip11al.json").read_text())
    cases = fixture["cases"]
    parts = []
    for case in cases:
        parts.append(
            f'test "{case["id"]} {case["kind"]}" {{\n'
            f"{gen(case)}}}\n")
    env = dict(os.environ)
    env["BLOOD_NO_VERDICT_CACHE"] = "1"
    env["NO_COLOR"] = "1"
    name = "sealed_11al_tests_0.blood"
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
    print(f"sealed parcel11 11al: {len(cases)} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
