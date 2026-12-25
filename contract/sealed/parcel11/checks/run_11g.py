#!/usr/bin/env python3
"""Sealed-check runner for parcel 11 slice 11g.

Generates one Blood harness with exactly one test per appended
check in the sealed fixture, executing the candidate in the
verifier overlay, then runs `blood test` on it. Float checks
use a 1e-9 absolute-plus-relative tolerance because the oracle
is f32 and the candidate and model are f64; integer and index
checks are exact.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

P = "parcel11_voip"

PRELUDE = f"""namespace {P}.sealed11g

priv fn join_i64(items: Vec<i64>) -> str {{
    let out = ""
    for i in 0..items.len() {{
        if i > 0 {{
            out = "${{out}},"
        }}
        out = "${{out}}${{items[i]}}"
    }}
    out
}}

priv fn approx(got: f64, expected: f64) -> bool {{
    std.f64.abs(got - expected)
        <= 0.000000001 + 0.000000001 * std.f64.abs(expected)
}}

priv fn make_f2(code: u64) -> Vec<f64> {{
    let out: Vec<f64> = []
    for i in 0..257 {{
        if code == 0 {{
            out.push(if i < 40 {{ 1.0 }} else {{ 0.001 }})
        }} else if code == 1 {{
            out.push(0.01)
        }} else if code == 2 {{
            out.push((i + 1).to_f64() * 0.001)
        }} else if code == 3 {{
            out.push(if i >= 170 {{ 1.0 }} else {{ 0.001 }})
        }} else if code == 4 {{
            out.push(0.0)
        }} else {{
            out.push(if i % 16 == 0 {{ 1.0 }} else {{ 0.001 }})
        }}
    }}
    out
}}

priv fn make_exc(code: u64, length: u64) -> Vec<f64> {{
    let out: Vec<f64> = []
    for i in 0..length {{
        if code == 0 {{
            out.push(if i % 8 == 0 {{ 0.5 }} else {{ 0.0 }})
        }} else if code == 1 {{
            out.push(0.1)
        }} else if code == 2 {{
            out.push((i % 16).to_f64() * 0.05 - 0.4)
        }} else if code == 3 {{
            out.push(0.0)
        }} else if i % 3 == 0 {{
            out.push(if i % 2 == 0 {{ 0.7 }} else {{ -0.7 }})
        }} else {{
            out.push(0.0)
        }}
    }}
    out
}}

priv fn make_gains() -> Vec<f64> {{
    let out: Vec<f64> = []
    for ix in 0..91 {{
        out.push(std.f64.pow(
            10.0, 0.05 * (ix.to_f64() - 90.0)))
    }}
    out
}}
"""


def b(value) -> str:
    if value is True:
        return "true"
    if value is False:
        return "false"
    if value is None:
        return "0.0"
    if isinstance(value, str):
        return json.dumps(value)
    if isinstance(value, list):
        return "[" + ", ".join(b(v) for v in value) + "]"
    if isinstance(value, float):
        return repr(value)
    return str(value)


def joined(values) -> str:
    return ",".join(str(v) for v in values)


def approx_vec(name: str, expected) -> str:
    lines = [f"    assert {name}.len() == {len(expected)}\n"]
    for i, v in enumerate(expected):
        lines.append(f"    assert approx({name}[{i}], "
                     f"{repr(v)})\n")
    return "".join(lines)


def ng_literal(ng) -> str:
    return (
        f"{P}.SmplNoiseGenerator {{ "
        f"env_smth: {b(ng['env_smth'])}, "
        f"env_last: {b(ng['env_last'])}, "
        f"out_state_uv: {b(ng['out_state_uv'])}, "
        f"out_state_v: {b(ng['out_state_v'])}, "
        f"corr_smth: {b(ng['corr_smth'])}, "
        f"shape_state: {b(ng['shape_state'])}, "
        f"prev_voiced: {b(ng['prev_voiced'])}, "
        f"since_unvoiced: {ng['since_unvoiced']}, "
        f"rand_seed: {ng['rand_seed']} }}")


def ng_asserts(prefix: str, ng) -> str:
    lines = [
        f"    assert approx({prefix}.env_smth, "
        f"{b(ng['env_smth'])})\n",
        f"    assert approx({prefix}.env_last, "
        f"{b(ng['env_last'])})\n",
    ]
    for field in ("out_state_uv", "out_state_v", "corr_smth",
                  "shape_state"):
        for i, v in enumerate(ng[field]):
            lines.append(
                f"    assert approx({prefix}.{field}[{i}], "
                f"{repr(v)})\n")
    lines.append(
        f"    assert {prefix}.prev_voiced == "
        f"{b(ng['prev_voiced'])}\n")
    lines.append(
        f"    assert {prefix}.since_unvoiced == "
        f"{ng['since_unvoiced']}\n")
    lines.append(
        f"    assert {prefix}.rand_seed == {ng['rand_seed']}\n")
    return "".join(lines)


def gen(case) -> str:
    kind = case["kind"]
    if kind == "constants11g":
        return (
            f"    assert {P}.SMPL_NRG_STEP_DB_Q14_4 == 16686\n"
            f"    assert {P}.SMPL_RES_NRG_SHAPE_CB_N_4 == 98\n"
            f"    assert {P}.SMPL_VUV_TRANSITION_IX == 85\n"
            f"    assert {P}.SMPL_MAX_SF_LEN == 160\n"
            f"    assert approx({P}.SMPL_VUV_BIAS, -0.13)\n")
    if kind == "shape_cb":
        return (f"    assert {P}.smpl_nrgres_shape_cb_4_q10()"
                f"[{case['index']}] == {case['expected']}\n")
    if kind == "dbq_indices":
        return (
            f"    let got = {P}.smpl_nrgres_dbq_from_indices("
            f"{case['frame_qi']}, {case['shape_qi']})\n"
            f"    assert join_i64(got) == "
            f"{b(joined(case['expected']))}\n")
    if kind == "quant_nrg_res":
        exp = case["expected"]
        return (
            f"    let got = {P}.smpl_quant_nrg_res_4("
            f"{b(case['nrgres'])})\n"
            f"    assert got.frame_qi == {exp['frame_qi']}\n"
            f"    assert got.shape_qi == {exp['shape_qi']}\n"
            f"    assert join_i64(got.dbq_q14) == "
            f"{b(joined(exp['dbq_q14']))}\n")
    if kind == "sigmoid":
        return (f"    assert approx({P}.smpl_sigmoid("
                f"{b(case['x'])}), {b(case['expected'])})\n")
    if kind == "inv_sigmoid":
        return (f"    assert approx({P}.smpl_inv_sigmoid("
                f"{b(case['x'])}), {b(case['expected'])})\n")
    if kind == "dot_sum":
        return (
            f"    assert approx({P}.smpl_dot_prod("
            f"{b(case['a'])}, {b(case['b'])}, {case['l']}), "
            f"{b(case['expected_dot'])})\n"
            f"    assert approx({P}.smpl_sum_vec("
            f"{b(case['a'])}, {case['l']}), "
            f"{b(case['expected_sum'])})\n")
    if kind == "vuv_weight":
        return (f"    assert {P}.smpl_vuv_weights()"
                f"[{case['index']}] == {b(case['expected'])}\n")
    if kind == "f2w":
        return (
            f"    let f2w = {P}.smpl_build_f2w("
            f"make_f2({case['f2_kind']}))\n"
            f"    assert approx(f2w[{case['index']}], "
            f"{b(case['expected'])})\n")
    if kind == "harm_strength":
        return (
            f"    let f2w = {P}.smpl_build_f2w("
            f"make_f2({case['f2_kind']}))\n"
            f"    assert approx({P}.smpl_harm_strength_at("
            f"{b(case['avg_lag'])}, f2w), "
            f"{b(case['expected'])})\n")
    if kind == "harmonicity_cache":
        return (
            f"    let f2w = {P}.smpl_build_f2w("
            f"make_f2({case['f2_kind']}))\n"
            f"    let got = {P}.smpl_spectral_harmonicity("
            f"{b(case['avg_lag'])}, f2w, {b(case['cache'])}, "
            f"{b(case['reset'])})\n"
            f"    assert approx(got.value, "
            f"{b(case['expected'])})\n"
            + approx_vec("got.cache", case["expected_cache"]))
    if kind == "signal_mode":
        vuv = case["vuv"]
        vuv_lit = (
            f"{P}.SmplVuvMode {{ "
            f"nrg_lo_bgn: {b(vuv['nrg_lo_bgn'])}, "
            f"nrg_hi_bgn: {b(vuv['nrg_hi_bgn'])}, "
            f"voicing_prev: {b(vuv['voicing_prev'])}, "
            f"last_lag_prev: {b(vuv['last_lag_prev'])} }}")
        if case["bias"] is None:
            call = (f"{P}.smpl_get_signal_mode("
                    f"{b(case['pitchcorr'])}, {b(case['lags'])}, "
                    f"{b(case['avg_lag'])}, {b(case['harm'])}, "
                    f"make_f2({case['f2_kind']}), "
                    f"{b(case['sp'])}, move {vuv_lit})")
        else:
            call = (f"{P}.smpl_get_signal_mode_with_bias("
                    f"{b(case['pitchcorr'])}, {b(case['lags'])}, "
                    f"{b(case['avg_lag'])}, {b(case['harm'])}, "
                    f"make_f2({case['f2_kind']}), "
                    f"{b(case['sp'])}, move {vuv_lit}, "
                    f"{b(case['bias'])})")
        exp = case["expected_vuv"]
        return (
            f"    let got = {call}\n"
            f"    assert approx(got.voicing_strength, "
            f"{b(case['expected'])})\n"
            f"    assert approx(got.vuv.nrg_lo_bgn, "
            f"{b(exp['nrg_lo_bgn'])})\n"
            f"    assert approx(got.vuv.nrg_hi_bgn, "
            f"{b(exp['nrg_hi_bgn'])})\n"
            f"    assert approx(got.vuv.voicing_prev, "
            f"{b(exp['voicing_prev'])})\n"
            f"    assert approx(got.vuv.last_lag_prev, "
            f"{b(exp['last_lag_prev'])})\n")
    if kind == "rand":
        return (f"    assert {P}.smpl_rand({case['seed']}) "
                f"== {case['expected']}\n")
    if kind == "rand_chain":
        lines = [f"    let seed = {case['seed']}\n"]
        for v in case["expected"]:
            lines.append(f"    seed = {P}.smpl_rand(seed)\n")
            lines.append(f"    assert seed == {v}\n")
        return "".join(lines)
    if kind == "rand_pulses":
        return (
            f"    let got = {P}.smpl_gen_rand_pulses("
            f"{case['length']}, {case['seed']})\n"
            f"    assert got.seed == {case['expected_seed']}\n"
            + approx_vec("got.noise", case["expected"]))
    if kind == "get_env":
        return (
            f"    let got = {P}.smpl_get_env("
            f"make_exc({case['exc_kind']}, {case['length']}), "
            f"{case['length']}, {b(case['coef'])}, "
            f"{b(case['state'])})\n"
            f"    assert approx(got.state, "
            f"{b(case['expected_state'])})\n"
            + approx_vec("got.env", case["expected"]))
    if kind == "get_env0":
        return (
            f"    let got = {P}.smpl_get_env0("
            f"{case['length']}, {b(case['coef'])}, "
            f"{b(case['state'])})\n"
            f"    assert approx(got.state, "
            f"{b(case['expected_state'])})\n"
            + approx_vec("got.env", case["expected"]))
    if kind in ("filt_ma1", "filt_ar1", "filt_ma2"):
        return (
            f"    let got = {P}.smpl_{kind}({b(case['x'])}, "
            f"{case['n']}, {b(case['coef'])}, "
            f"{b(case['state'])})\n"
            + approx_vec("got.y", case["expected"])
            + approx_vec("got.state", case["expected_state"]))
    if kind == "filt_arma1":
        return (
            f"    let got = {P}.smpl_filt_arma1({b(case['x'])}, "
            f"{case['n']}, {b(case['coef_ma'])}, "
            f"{b(case['coef_ar'])}, {b(case['state'])})\n"
            + approx_vec("got.y", case["expected"])
            + approx_vec("got.state", case["expected_state"]))
    if kind == "spec_fact2":
        return (
            f"    let got = {P}.smpl_spec_fact2("
            f"{b(case['c'])})\n"
            + approx_vec("got", case["expected"]))
    if kind == "noise_dct":
        return (
            f"    assert approx({P}.smpl_noise_dct()"
            f"[{case['row']}][{case['index']}], "
            f"{b(case['expected'])})\n")
    if kind == "matrix_transp":
        return (
            f"    let got = {P}.smpl_matrix_mult_transp_16("
            f"{P}.smpl_noise_dct(), {b(case['x'])}, "
            f"{case['len_x']})\n"
            + approx_vec("got", case["expected"]))
    if kind == "matrix_mult":
        return (
            f"    let got = {P}.smpl_matrix_mult("
            f"{P}.smpl_noise_dct(), {b(case['x'])})\n"
            + approx_vec("got", case["expected"]))
    if kind == "normalized_bitrate":
        return (
            f"    assert approx("
            f"{P}.smpl_get_normalized_bitrate("
            f"{case['num_pulses']}, "
            f"{case['frame_length_16']}), "
            f"{b(case['expected'])})\n")
    if kind == "decode_resnrg":
        return (
            f"    assert approx({P}.smpl_decode_resnrg("
            f"{case['dbq_q14']}, {case['fcb_subfrlen']}), "
            f"{b(case['expected'])})\n")
    if kind == "add_noise_uv":
        zeros = "[" + ", ".join(["0.0"] * case["length"]) + "]"
        return (
            f"    let got = {P}.smpl_add_noise_uv("
            f"move {ng_literal(case['ng'])}, "
            f"make_exc({case['exc_kind']}, {case['length']}), "
            f"{case['length']}, {b(case['lsf'])}, "
            f"{b(case['nrg_ratio'])}, {zeros})\n"
            + approx_vec("got.noise", case["expected"])
            + approx_vec("got.exc_noise_uv", case["expected_exc"])
            + ng_asserts("got.ng", case["expected_ng"]))
    if kind == "celp_gen_noise":
        return (
            f"    let got = {P}.smpl_celp_gen_noise("
            f"move {ng_literal(case['ng'])}, "
            f"make_exc({case['exc_kind']}, {case['length']}), "
            f"{case['length']}, {b(case['voiced'])}, "
            f"{case['num_pulses']}, {b(case['nrgres'])}, "
            f"{case['fcbg_idx']}, {b(case['lsf'])}, "
            f"{b(case['normalized_bitrate'])}, make_gains())\n"
            + approx_vec("got.noise", case["expected"])
            + ng_asserts("got.ng", case["expected_ng"]))
    raise ValueError(f"unknown kind {kind}")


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
        (contract / "fixtures" / "voip11g.json").read_text())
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
        name = f"sealed_11g_tests_{start // chunk}.blood"
        prelude = PRELUDE.replace(
            "namespace parcel11_voip.sealed11g",
            f"namespace parcel11_voip.sealed11g{start // chunk}")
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
    print(f"sealed parcel11 11g: {len(cases)} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
