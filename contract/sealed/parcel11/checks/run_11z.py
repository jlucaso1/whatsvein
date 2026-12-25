#!/usr/bin/env python3
"""Sealed-check runner for parcel 11 slice 11z.

Generates one Blood harness with exactly one test per
appended check in the sealed fixture, executing the
candidate in the verifier overlay, then runs `blood test`
on it. Synthetic signals, the phi impulse response and
the ACB basis fixture regenerate from the same formulas
the seal script used. Float checks use the named
tolerance CELP_TOL (1e-9); indices and survivor counts
are exact. Until integration assigns the prefix, fixture
ids are provisional (P11-11z-NN); the runner does not
depend on them.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

P = "parcel11_voip"
TOL = "0.000000001"

PRELUDE = f"""namespace {P}.sealed11z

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

priv fn scaled(n: u64, scale: f64) -> Vec<f64> {{
    let out = signal(n)
    for i in 0..n {{
        out[i] = out[i] * scale
    }}
    out
}}

priv fn encoder(low: bool, perc: u64, sub: u64)
    -> {P}.SmplCelpEncoder {{
    let enc = {P}.smpl_celp_encoder_new(
        low, perc, sub, 4)
    for i in 0..160 {{
        enc.phi[i] = std.f64.pow(0.9, i.to_f64())
    }}
    for i in 0..320 {{
        let k = i.to_i64() - 160
        if k < 0 {{
            k = -k
        }}
        enc.phi_flip[i] = std.f64.pow(0.9, k.to_f64())
    }}
    enc
}}

priv fn basis(sub: u64) -> Vec<f64> {{
    let out: Vec<f64> = []
    for _i in 0..320 {{
        out.push(0.0)
    }}
    let sig = signal(sub)
    for i in 0..sub {{
        out[i] = sig[i]
        out[sub + i] = sig[(i + 7) % sub]
    }}
    out
}}

priv fn filled(n: u64, v: i64) -> Vec<i64> {{
    let out: Vec<i64> = []
    for _i in 0..n {{
        out.push(v)
    }}
    out
}}

"""


def close_spots(expr, indices, values):
    return [f"    assert close({expr}[{i}], {v!r})\n"
            for i, v in zip(indices, values)]


def exact_all(expr, values):
    return [f"    assert {expr}[{i}] == {v}\n"
            for i, v in enumerate(values)]


def gen(case) -> str:
    kind = case["kind"]
    lines = []
    if kind == "wnrg_forms":
        lines.append(
            f"    assert close({P}.smpl_celp_wnrg2("
            "[1.0, 2.0, 3.0, 4.0], [0.5, -1.0]), "
            f"{case['w2'][0]!r})\n"
            f"    assert close({P}.smpl_celp_wnrg2("
            "signal(4), signal(2)), "
            f"{case['w2'][1]!r})\n"
            f"    assert close({P}.smpl_celp_wnrg3("
            "[1.0, 0.0, 0.0, 0.0, 2.0, 0.0, 0.0, 0.0, "
            "3.0], [1.0, 2.0, 3.0]), "
            f"{case['w3'][0]!r})\n"
            f"    assert close({P}.smpl_celp_wnrg3("
            "signal(9), [0.25, -0.5, 0.75]), "
            f"{case['w3'][1]!r})\n")
    elif kind == "quant_uv":
        for g, idx in zip(case["gains"], case["idx"]):
            lines.append(
                f"    assert {P}.smpl_celp_quant_gain_uv("
                f"{g!r}) == {idx}\n")
    elif kind == "fcb_synth":
        lines.append(
            f"    let exc = {P}.smpl_celp_fcb_synthesize("
            "80, [1, -34, 31, 1, -1], 5)\n")
        lines += close_spots("exc", case["spots"],
                             case["vals"])
    elif kind.startswith("acb_"):
        low = "true" if case["low"] else "false"
        lines.append(
            f"    let enc = encoder({low}, "
            f"{case['perc']}, {case['sub']})\n"
            f"    enc.prev_acb_idx[1] = "
            f"{case['prev_acb']}\n"
            f"    let tbl = {P}.smpl_celp_tables_build()\n"
            f"    let acbg = {P}.smpl_acbg_params_default()\n"
            f"    acbg.werr_in = {case['werr']!r}\n"
            f"    let out = {P}.smpl_celp_calc_acb_gain("
            f"enc, tbl, {case['perc']}, "
            f"basis({case['sub']}), "
            f"scaled({case['sub']}, {case['scale']!r}), "
            "acbg)\n"
            f"    assert out.idx == {case['idx']}\n")
        lines += close_spots("out.acbg.phi_acb",
                             range(4), case["phi_acb"])
        lines += close_spots("out.acbg.d_acb_lpc",
                             range(2), case["d_acb_lpc"])
        lines += close_spots("out.d_ltp", case["spots"],
                             case["d_ltp"])
        lines += close_spots("out.acbg.acb_basis_phi",
                             case["spots"],
                             case["basis_phi"])
    elif kind.startswith("gains_"):
        low = "true" if case["low"] else "false"
        lines.append(
            f"    let enc = encoder({low}, 32, 80)\n"
            f"    enc.prev_acb_idx[{case['rate']}] = "
            f"{case['prev_acb']}\n"
            f"    enc.prev_fcb_idx[{case['rate']}] = "
            f"{case['prev_fcb']}\n"
            f"    let tbl = {P}.smpl_celp_tables_build()\n"
            f"    let acbg = {P}.smpl_acbg_params_default()\n"
            "    acbg.werr_in = 1.0\n"
            f"    let acb = {P}.smpl_celp_calc_acb_gain("
            "enc.clone(), tbl.clone(), 32, basis(80), "
            "signal(80), acbg)\n"
            f"    let exc = {P}.smpl_celp_fcb_synthesize("
            "80, [1, -34, 31], 3)\n"
            f"    let out = {P}.smpl_celp_calc_gains_v("
            f"enc, tbl, {case['fcb_wnrg']!r}, "
            f"{case['gfs']!r}, exc, signal(80), "
            f"acb.acbg, {case['rate']}, [-1, -1], "
            "[-1, -1])\n"
            f"    assert close(out.fcbgain, "
            f"{case['fcbgain']!r})\n")
        lines += exact_all("out.acb_idx", case["acb_idx"])
        lines += exact_all("out.fcb_idx", case["fcb_idx"])
    elif kind.startswith("distribute"):
        fill = 9 if kind == "distribute_edge" else 0
        for n, ((m, t), out) in enumerate(
                zip(case["dist"], case["outs"])):
            lines.append(
                f"    let out{n} = {P}."
                "smpl_celp_distribute_fcb_surv("
                f"filled(48, {fill}), {m}, {t})\n")
            lines += exact_all(f"out{n}", out)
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
        (contract / "fixtures" / "voip11z.json").read_text())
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
        name = f"sealed_11z_tests_{start // chunk}.blood"
        chunk_prelude = PRELUDE.replace(
            "namespace parcel11_voip.sealed11z",
            f"namespace parcel11_voip.sealed11z{start // chunk}")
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
    print(f"sealed parcel11 11z: {len(cases)} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
