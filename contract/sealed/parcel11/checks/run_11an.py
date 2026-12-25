#!/usr/bin/env python3
"""Sealed-check runner for parcel 11 slice 11an.

Generates one Blood harness with exactly one test per
appended check in the sealed fixture, executing the
candidate in the verifier overlay, then runs `blood test`
on it. Shell TOC expectations are the oracle silence
records. Until integration assigns the prefix,
fixture ids are provisional (P11-11an-NN); the runner does
not depend on them.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

P = "parcel11_voip"
PRELUDE = """namespace parcel11_voip.sealed11an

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


def ref_gen(ref):
    vals = ", ".join(str(v) for v in ref)
    return (
        "    let raw: Vec<i64> = [" + vals + "]\n"
        "    let refp: Vec<f64> = []\n"
        "    for v in raw { refp.push(v.to_f64() / 32768.0) }\n")


def quality_gen(case, corr=True, rms=True):
    out = (
        "    let shell = parcel11_voip."
        "mlow_decoder_shell_new()?\n"
        "    let out = parcel11_voip."
        "mlow_decoder_shell_decode(\n"
        f"        mut shell, unhex(\"{case['frame']}\"))\n"
        "    assert out.len() == 960\n" + ref_gen(case["ref"]))
    if corr:
        out += (
            "    let best = parcel11_voip."
            "mlow_pcm_best_delay_corr(\n"
            "        refp.clone(), out.clone(), 64)\n"
            "    assert best.corr > 0.55\n")
    if rms:
        out += (
            "    let ref_rms = parcel11_voip."
            "mlow_pcm_rms(refp)\n"
            "    let our_rms = parcel11_voip."
            "mlow_pcm_rms(out)\n"
            "    assert our_rms > ref_rms * 0.4\n"
            "    assert our_rms < ref_rms * 2.2\n")
    return out


X = ("[0.1, -0.2, 0.3, -0.4, 0.5, -0.6, 0.7, -0.8, "
     "0.9, -1.0, 0.2, -0.3, 0.4, -0.5, 0.6, -0.7, "
     "0.8, -0.9]")


def gen(case) -> str:
    kind = case["kind"]
    if kind == "constants11an":
        return (
            "    let a: f64 = %s\n    assert a > 0.5\n"
            "    let b: f64 = %s\n    assert b < 1.0\n"
            "    let c: f64 = %s\n    assert c > 2.0\n"
            % (case["corr_min"], case["rms_lo"],
               case["rms_hi"]))
    if kind in ("quality_frame0", "quality_repeat"):
        return quality_gen(case)
    if kind == "quality_rms_only":
        return quality_gen(case, corr=False)
    if kind == "quality_corr_only":
        return quality_gen(case, rms=False)
    if kind in ("metrics_identity",
                "metrics_identity_repeat"):
        return (
            f"    let x: Vec<f64> = {X}\n"
            "    let best = parcel11_voip."
            "mlow_pcm_best_delay_corr(x.clone(), x, 4)\n"
            "    assert best.lag == 0\n"
            "    assert best.corr > 0.999\n")
    if kind == "metrics_rms_zero":
        return (
            "    let x: Vec<f64> = [0.0, 0.0, 0.0]\n"
            "    assert parcel11_voip.mlow_pcm_rms(x)"
            " == 0.0\n")
    if kind == "metrics_rms_const":
        return (
            "    let x: Vec<f64> = [0.5, -0.5, 0.5, -0.5]\n"
            "    let r = parcel11_voip.mlow_pcm_rms(x)\n"
            "    assert r > 0.499 && r < 0.501\n")
    if kind == "metrics_corr_neg":
        return (
            f"    let x: Vec<f64> = {X}\n"
            "    let y: Vec<f64> = []\n"
            "    for v in x.clone() { y.push(0.0 - v) }\n"
            "    let c = parcel11_voip."
            "mlow_pcm_corr_at_lag(x, y, 0)\n"
            "    assert c < -0.999\n")
    if kind == "metrics_corr_short":
        return (
            "    let x: Vec<f64> = [0.1, 0.2]\n"
            "    assert parcel11_voip."
            "mlow_pcm_corr_at_lag(x.clone(), x, 0)"
            " == 0.0\n")
    if kind == "metrics_best_lag":
        return (
            f"    let x: Vec<f64> = {X}\n"
            "    let shifted: Vec<f64> = [0.0, 0.0]\n"
            "    for v in x.clone() { shifted.push(v) }\n"
            "    let best = parcel11_voip."
            "mlow_pcm_best_delay_corr(shifted, x, 4)\n"
            "    assert best.lag == 2\n"
            "    assert best.corr > 0.999\n")
    if kind == "metrics_rms_tone":
        return (
            "    let x: Vec<f64> = []\n"
            "    for i in 0..960 { x.push(0.3 * "
            "std.f64.sin(i.to_f64() * 6.283185307179586"
            " * 220.0 / 16000.0)) }\n"
            "    let r = parcel11_voip.mlow_pcm_rms(x)\n"
            "    assert r > 0.2 && r < 0.22\n")
    if kind == "metrics_corr_zero":
        return (
            f"    let x: Vec<f64> = {X}\n"
            "    let z: Vec<f64> = []\n"
            "    for _v in x.clone() { z.push(0.0) }\n"
            "    assert parcel11_voip."
            "mlow_pcm_corr_at_lag(x, z, 0) == 0.0\n")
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
        (contract / "fixtures" / "voip11an.json").read_text())
    cases = fixture["cases"]
    parts = []
    for case in cases:
        parts.append(
            f'test "{case["id"]} {case["kind"]}" {{\n'
            f"{gen(case)}}}\n")
    env = dict(os.environ)
    env["BLOOD_NO_VERDICT_CACHE"] = "1"
    env["NO_COLOR"] = "1"
    name = "sealed_11an_tests_0.blood"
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
    print(f"sealed parcel11 11an: {len(cases)} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
