#!/usr/bin/env python3
"""Sealed-check runner for parcel 11 slice 11ac.

Generates one Blood harness with exactly one test per
appended check in the sealed fixture, executing the
candidate in the verifier overlay, then runs `blood test`
on it. Synthetic signals and the CC gain table regenerate
from the same formulas the seal script used. Float
checks use the named tolerance ANALYSIS_TOL (1e-9);
counts, runs, symbols and indices are exact. Until
integration assigns the prefix, fixture ids are
provisional (P11-11ac-NN); the runner does not depend
on them.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

P = "parcel11_voip"
TOL = "0.000000001"

PRELUDE = f"""namespace {P}.sealed11ac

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

priv fn cc() -> {P}.SmplCcTables {{
    let gain_recon: Vec<i64> = []
    for i in 0..512 {{
        gain_recon.push(((i * 37) % 2001).to_i64() - 1000)
    }}
    {P}.SmplCcTables {{
        nrgres_gain4: [],
        nrgres_gain2: [],
        nrgres_shape2: [],
        nrgres_shape4: [],
        fcbg_offset: [],
        acbgains_hr: [],
        acbgains_lr: [],
        fcbgains_v: [],
        fcbgains_v_delta: [],
        acbgains_cb_hr_q14: [],
        acbgains_cb_lr_q14: [],
        gain_recon: gain_recon,
        gain_recon_base: 996848,
        n_pulse_cmfs: [],
        split_cmfs: [],
        runlen: [],
    }}
}}

priv fn pulse_zero() -> Vec<i64> {{
    let out: Vec<i64> = []
    for _i in 0..320 {{
        out.push(0)
    }}
    out
}}

priv fn lsf() -> Vec<f64> {{
    let out: Vec<f64> = []
    for i in 0..16 {{
        out.push((i + 1).to_f64()
            * {P}.SMPL_LPC_PI / 17.0)
    }}
    out
}}

"""


def close_spots(expr, indices, values):
    return [f"    assert close({expr}[{i}], {v!r})\n"
            for i, v in zip(indices, values)]


def close_all(expr, values):
    return close_spots(expr, range(len(values)), values)


def exact_all(expr, values):
    return [f"    assert {expr}[{i}] == {v}\n"
            for i, v in enumerate(values)]


def gen(case) -> str:
    kind = case["kind"]
    lines = []
    if kind.startswith("pulse"):
        lines.append("    let pulse = pulse_zero()\n")
        if kind == "pulse":
            for pos, v in ((0, 1), (3, -2), (79, 1),
                           (80, -1), (160, 3),
                           (200, -1), (319, 1)):
                lines.append(
                    f"    pulse[{pos}] = {v}\n")
        elif kind == "pulse_dense":
            lines.append(
                "    for i in 0..20 {\n"
                "        pulse[i] = if i % 2 == 0 "
                "{ 1 } else { -1 }\n"
                "    }\n")
        elif kind == "pulse_big":
            lines.append("    pulse[100] = -9\n")
        lines.append(
            f"    let pp = {P}.smpl_build_pulse_params("
            "pulse)\n"
            f"    assert pp.total == {case['total']}\n"
            "    assert pp.mag_runs.len() == "
            f"{len(case['mag_runs'])}\n"
            "    assert pp.sign_syms.len() == "
            f"{len(case['syms'])}\n")
        lines += exact_all("pp.subfr", case["subfr"])
        lines += exact_all("pp.mag_runs", case["mag_runs"])
        for i, (s, n) in enumerate(
                zip(case["syms"], case["nbits"])):
            lines.append(
                f"    assert pp.sign_syms[{i}].sym == {s}\n"
                f"    assert pp.sign_syms[{i}].nbits "
                f"== {n}\n")
    elif kind == "autocorr":
        lines.append(
            f"    let r = {P}.smpl_analysis_autocorr("
            "signal(80), 16)\n")
        lines += close_all("r", case["r"])
    elif kind.startswith("rate_"):
        lines.append(
            f"    let g = {P}.smpl_rate_control_gains("
            f"cc(), {case['target']!r})\n"
            f"    assert g.gain_main == {case['gm']}\n"
            f"    assert g.gain_delta == {case['gd']}\n"
            f"    assert g.gain_q == {case['gq']}\n")
    elif kind.startswith("silent"):
        lens = ", ".join(str(x) for x in case["lens"])
        lines.append(
            f"    let cand = {P}.smpl_silent_internal("
            f"[{lens}], cc())\n"
            "    assert cand.silent\n"
            "    assert !cand.pitch.voiced\n"
            "    assert cand.ip.gains.gain_main "
            f"== {case['gm']}\n"
            "    assert cand.ip.gains.gain_delta "
            f"== {case['gd']}\n")
        lines += exact_all("cand.qsym", case["qsym"])
        lines += exact_all("cand.ip.gains.nrg_res",
                           case["nrg"])
    elif kind == "residual":
        lines.append(
            "    let a: Vec<f64> = [1.0]\n"
            "    for i in 0..16 {\n"
            "        a.push(std.f64.pow(-0.5, "
            "(i + 1).to_f64()) / (i + 1).to_f64())\n"
            "    }\n"
            f"    let res = {P}.smpl_analysis_residual_subfr("
            "a, signal(336), 2)\n")
        lines += close_all("res", case["res"])
    elif kind == "interpol_search":
        lines.append(
            f"    let out = {P}.smpl_lsf_interpol_search("
            "lsf(), [], signal(336), true)\n"
            "    let prev = lsf()\n"
            "    for i in 0..16 { prev[i] *= 0.9 }\n"
            f"    let out2 = {P}.smpl_lsf_interpol_search("
            "lsf(), prev, signal(336), false)\n"
            f"    assert out.interpol_idx == {case['idx']}\n"
            "    assert out2.interpol_idx "
            f"== {case['idx2']}\n")
        lines += close_all("out.res_lpc", case["res"])
        lines += close_all("out.predcoefs[0]", case["pc0"])
        lines += close_all("out2.res_lpc", case["res2"])
        lines += close_all("out2.predcoefs[0]",
                           case["pc02"])
    elif kind == "perc_wght":
        lines.append(
            "    let corrs: Vec<Vec<f64>> = []\n"
            "    for _sf in 0..4 {\n"
            "        let row = signal(33)\n"
            "        for i in 0..33 {\n"
            "            if row[i] < 0.0 { row[i] = -row[i] }\n"
            "            row[i] += 0.01\n"
            "        }\n"
            "        corrs.push(row)\n"
            "    }\n"
            f"    let wght = {P}.smpl_perc_corrs_to_wght("
            "corrs.clone(), [-0.55, -0.6], 32)\n"
            f"    let wght_v = {P}.smpl_perc_corrs_to_wght("
            "corrs, [-0.72, -0.77], 10)\n")
        lines += close_spots("wght[0]", (0, 1, 2, 31),
                             case["uv"])
        lines += close_spots("wght_v[3]",
                             (0, 1, 9, 10, 31), case["v"])
    elif kind == "shapes":
        lines.append(
            f"    assert {P}.SMPL_ANALYSIS_ORDER "
            f"== {case['order']}\n"
            f"    assert {P}.SMPL_ANALYSIS_INTF_LEN "
            f"== {case['intf']}\n"
            f"    assert {P}.SMPL_ANALYSIS_SUBFR_LEN "
            f"== {case['subfr']}\n"
            f"    assert {P}.SMPL_ANALYSIS_SUBFR_COUNT "
            f"== {case['count']}\n"
            f"    let p = {P}.smpl_unvoiced_pitch()\n"
            "    assert !p.voiced\n"
            "    assert p.norm_gain == 0.0\n")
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
        (contract / "fixtures" / "voip11ac.json").read_text())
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
        name = f"sealed_11ac_tests_{start // chunk}.blood"
        chunk_prelude = PRELUDE.replace(
            "namespace parcel11_voip.sealed11ac",
            f"namespace parcel11_voip.sealed11ac{start // chunk}")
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
    print(f"sealed parcel11 11ac: {len(cases)} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
