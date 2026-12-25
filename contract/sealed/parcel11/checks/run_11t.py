#!/usr/bin/env python3
"""Sealed-check runner for parcel 11 slice 11t.

Generates Blood harnesses with exactly one test per appended
check in the sealed fixture, executing the candidate in the
verifier overlay, then runs `blood test` on them. Synthetic
inputs regenerate from the same formulas the seal script
used; float checks use a 1e-9 tolerance.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

P = "parcel11_voip"

PRELUDE = f"""namespace {P}.sealed11t

priv fn approx(got: f64, expected: f64) -> bool {{
    std.f64.abs(got - expected)
        <= 0.000000001 + 0.000000001 * std.f64.abs(expected)
}}

priv fn sum_vec(x: Vec<f64>) -> f64 {{
    let total: f64 = 0.0
    for v in x {{
        total += v
    }}
    total
}}

priv fn zeros_f(n: u64) -> Vec<f64> {{
    let out: Vec<f64> = []
    for _i in 0..n {{
        out.push(0.0)
    }}
    out
}}

priv fn cb(scale: i64) -> Vec<i64> {{
    let out: Vec<i64> = []
    for i in 0..32 {{
        out.push(scale * (i.to_i64() + 1))
    }}
    out
}}

priv fn nlsf(which: u64) -> Vec<f64> {{
    let out: Vec<f64> = []
    for i in 0..16 {{
        if which == 0 {{
            out.push(0.15 + 0.17 * i.to_f64())
        }} else {{
            out.push(0.08 + 0.13 * i.to_f64()
                + if i % 3 == 0 {{ 0.02 }} else {{ 0.0 }})
        }}
    }}
    out
}}

priv fn pulses() -> Vec<i64> {{
    let out: Vec<i64> = []
    for i in 0..320 {{
        if i % 17 == 0 {{
            out.push(if i % 34 == 0 {{ 1 }} else {{ -1 }})
        }} else if i % 41 == 0 {{
            out.push(2)
        }} else {{
            out.push(0)
        }}
    }}
    out
}}

priv fn basis() -> Vec<f64> {{
    let out: Vec<f64> = []
    for i in 0..160 {{
        out.push(((i.to_i64() % 23) - 11).to_f64() * 0.01)
    }}
    out
}}

priv fn sharp_in() -> Vec<f64> {{
    let out: Vec<f64> = []
    for i in 0..80 {{
        out.push(((i.to_i64() % 19) - 9).to_f64() * 0.02)
    }}
    out
}}

priv fn filt_x() -> Vec<f64> {{
    let out: Vec<f64> = []
    for i in 0..80 {{
        out.push(((i.to_i64() % 29) - 14).to_f64() * 0.005)
    }}
    out
}}

priv fn filt_y() -> Vec<f64> {{
    let out: Vec<f64> = []
    for i in 0..96 {{
        out.push(((i.to_i64() % 13) - 6).to_f64() * 0.001)
    }}
    out
}}

priv fn ltp_state() -> Vec<f64> {{
    let out: Vec<f64> = []
    for i in 0..808 {{
        out.push(((i.to_i64() % 29) - 14).to_f64() * 0.001
            + ((i.to_i64() % 7) - 3).to_f64() * 0.0002)
    }}
    out
}}
"""


def arr(values) -> str:
    return "[" + ", ".join(repr(v) for v in values) + "]"


def assert_vec(expr: str, values) -> str:
    lines = [f"    assert {expr}.len() == {len(values)}\n"]
    for k, v in enumerate(values):
        lines.append(f"    assert approx({expr}[{k}], {v!r})\n")
    return "".join(lines)


def assert_state(expr: str, snap: dict) -> str:
    lines = []
    lines.append(
        f"    assert {expr}.acb_state_len == "
        f"{snap['acb_state_len']}\n")
    lines.append(
        f"    assert approx(sum_vec({expr}.acb_state.clone()), "
        f"{snap['acb_state_sum']!r})\n")
    for idx, v in zip(
            (0, 100, 300, 500, 647, 648, 700, 807),
            snap["acb_state_samples"]):
        lines.append(
            f"    assert approx({expr}.acb_state[{idx}], {v!r})\n")
    lines.append(assert_vec(f"{expr}.lpc_synth_mem",
                            snap["lpc_synth_mem"]))
    lines.append(assert_vec(f"{expr}.lsf_prev", snap["lsf_prev"]))
    lines.append(
        f"    assert approx({expr}.prev_nrgres, "
        f"{snap['prev_nrgres']!r})\n")
    lines.append(
        f"    assert approx({expr}.lr_tilt, "
        f"{snap['lr_tilt']!r})\n")
    noise = snap["noise"]
    for field in ("env_smth", "env_last"):
        lines.append(
            f"    assert approx({expr}.noise.{field}, "
            f"{noise[field]!r})\n")
    for field in ("out_state_uv", "out_state_v", "corr_smth",
                  "shape_state"):
        lines.append(assert_vec(f"{expr}.noise.{field}",
                                noise[field]))
    lines.append(
        f"    assert {expr}.noise.prev_voiced == "
        f"{'true' if noise['prev_voiced'] else 'false'}\n")
    lines.append(
        f"    assert {expr}.noise.since_unvoiced == "
        f"{noise['since_unvoiced']}\n")
    lines.append(
        f"    assert {expr}.noise.rand_seed == "
        f"{noise['rand_seed']}\n")
    hp = snap["hp"]
    for field in ("state_lo_emph1", "state_lo_emph2", "lag_old"):
        lines.append(
            f"    assert approx({expr}.hp.{field}, "
            f"{hp[field]!r})\n")
    for field in ("state_hp", "coef_ma", "coef_ar"):
        lines.append(assert_vec(f"{expr}.hp.{field}", hp[field]))
    for idx, v in zip((0, 1, 159, 318, 319),
                      hp["x_old_samples"]):
        lines.append(
            f"    assert approx({expr}.hp.x_old[{idx}], {v!r})\n")
    return "".join(lines)


def params_expr(spec: dict) -> str:
    return (
        f"{P}.SmplCelpDecParams {{\n"
        f"        voiced: "
        f"{'true' if spec['voiced'] else 'false'},\n"
        f"        sf_pulses: [5, 4, 6, 3],\n"
        f"        fcbg_idx: {arr(spec['fcbg_idx'])},\n"
        f"        nrgres_dbq_q14: [0, 8192, -8192, 16384],\n"
        f"        acbg_idx: [3, 5, 2, 7],\n"
        f"        block_lags: {arr(spec['block_lags'])},\n"
        f"        total_pulses: {spec['total_pulses']},\n"
        f"    }}")


def synth_call(state_expr: str, spec: dict) -> str:
    return (
        f"{P}.smpl_celp_synth_frame(\n"
        f"        {state_expr}, cb(1000), cb(500), "
        f"nlsf({spec['nlsf']}), {spec['interpol_idx']},\n"
        f"        pulses(), {params_expr(spec)},\n"
        f"        {'true' if spec['low_rate'] else 'false'}, "
        f"320, {spec['subframes']})")


def gen(case: dict) -> str:
    kind = case["kind"]
    lines = []
    if kind == "constants11t":
        lines.append(
            f"    assert {P}.SMPL_CELPDEC_SUBFR_LEN == 80\n"
            f"    assert {P}.SMPL_CELPDEC_FRAME_LEN == 320\n"
            f"    assert {P}.SMPL_CELPDEC_LAG_SUBFRLEN == 40\n"
            f"    let gains = {P}.smpl_fcb_gains()\n")
        lines.append(assert_vec("gains.uv", case["gains_uv"]))
        lines.append(assert_vec("gains.v", case["gains_v"]))
    elif kind == "nlsf_interpol":
        lines.append(
            f"    let a = {P}.smpl_celpdec_nlsf2a(nlsf(0))\n")
        lines.append(assert_vec("a", case["a"]))
        lines.append(
            f"    let interp = {P}.smpl_celpdec_lpc_interpol(\n"
            f"        nlsf(0), nlsf(1),\n"
            f"        [0.550000011920929, 0.8799999952316284, "
            f"1.0, 1.0])\n")
        for j, row in enumerate(case["interpol_a"]):
            lines.append(assert_vec(f"interp.a[{j}]", row))
        for j, row in enumerate(case["interpol_lsfs"]):
            lines.append(assert_vec(f"interp.lsfs[{j}]", row))
        lines.append(assert_vec("interp.prev_lsf",
                                case["interpol_prev"]))
    elif kind == "acb_sharp_filt":
        lines.append(
            f"    let deq_hr = {P}.smpl_acb_dequant(cb(1000), 3)\n"
            f"    let deq_lr = {P}.smpl_acb_dequant(cb(500), 7)\n"
            f"    let acb = {P}.smpl_acb_synthesize(\n"
            f"        80, basis(), [0.42, -0.18], 0.27)\n"
            f"    let sharp = {P}.smpl_pitch_sharp(\n"
            f"        sharp_in(), 17, 80)\n"
            f"    let filt = {P}.smpl_filt_ar16(\n"
            f"        filt_x(), {P}.smpl_celpdec_nlsf2a(nlsf(0)),\n"
            f"        filt_y(), 16, 80)\n")
        lines.append(assert_vec("deq_hr", case["dequant_hr"]))
        lines.append(assert_vec("deq_lr", case["dequant_lr"]))
        lines.append(assert_vec("acb", case["acb"]))
        lines.append(assert_vec("sharp", case["sharp"]))
        lines.append(assert_vec("filt", case["filt"]))
    elif kind == "ltp_basis":
        lines.append(
            f"    let built = {P}.smpl_syn_ltp_basis(\n"
            f"        {arr(case['lags'])}, 2, ltp_state(), 728, "
            f"zeros_f(160))\n")
        lines.append(assert_vec("built.basis", case["basis"]))
        lines.append(
            f"    assert approx(sum_vec(built.state.clone()), "
            f"{case['state_sum']!r})\n")
        for idx, v in zip(
                (0, 100, 300, 500, 647, 648, 687, 727, 728, 807),
                case["state_samples"]):
            lines.append(
                f"    assert approx(built.state[{idx}], {v!r})\n")
    elif kind == "synth":
        lines.append(
            f"    let r = {synth_call(f'{P}.smpl_celp_dec_default()', case['spec'])}\n")
        lines.append(assert_vec("r.out", case["expected"]))
        lines.append(assert_state("r.state", case["state"]))
    elif kind == "synth_carry":
        lines.append(
            f"    let r1 = {synth_call(f'{P}.smpl_celp_dec_default()', case['specs'][0])}\n")
        lines.append(assert_vec("r1.out", case["expected"][0]))
        lines.append(
            f"    let r2 = {synth_call('move r1.state', case['specs'][1])}\n")
        lines.append(assert_vec("r2.out", case["expected"][1]))
        lines.append(assert_state("r2.state", case["state"]))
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
        (contract / "fixtures" / "voip11t.json").read_text())
    cases = fixture["cases"]
    parts = []
    for case in cases:
        parts.append(
            f'test "{case["id"]} {case["kind"]}" {{\n'
            f"{gen(case)}}}\n")
    env = dict(os.environ)
    env["BLOOD_NO_VERDICT_CACHE"] = "1"
    env["NO_COLOR"] = "1"
    chunk = 3
    total_passed = 0
    for start in range(0, len(cases), chunk):
        name = f"sealed_11t_tests_{start // chunk}.blood"
        prelude = PRELUDE.replace(
            "namespace parcel11_voip.sealed11t",
            f"namespace parcel11_voip.sealed11t{start // chunk}")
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
    print(f"sealed parcel11 11t: {len(cases)} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
