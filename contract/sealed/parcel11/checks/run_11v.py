#!/usr/bin/env python3
"""Sealed-check runner for parcel 11 slice 11v.

Generates one Blood harness with exactly one test per
appended check in the sealed fixture, executing the
candidate in the verifier overlay, then runs `blood test`
on it. Synthetic signals regenerate from the same
formulas the seal script used. Float checks use the
named tolerance PERC_TOL (1e-9); pulse budgets and
indices are exact. Until integration assigns the prefix,
fixture ids are provisional (P11-11v-NN); the runner does
not depend on them.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

P = "parcel11_voip"
TOL = "0.000000001"

PRELUDE = f"""namespace {P}.sealed11v

priv fn close(a: f64, b: f64) -> bool {{
    std.f64.abs(a - b) <= {TOL}
}}

priv fn signal(n: u64, period: u64) -> Vec<f64> {{
    let out: Vec<f64> = []
    for i in 0..n {{
        let phase = i % period
        let a = ((phase * 29) % 89).to_i64() - 44
        let b = ((i * 13) % 31).to_i64() - 15
        out.push(a.to_f64() / 44.0
            + 0.3 * b.to_f64() / 15.0)
    }}
    out
}}

priv fn zeros(n: u64) -> Vec<f64> {{
    let out: Vec<f64> = []
    for _i in 0..n {{
        out.push(0.0)
    }}
    out
}}

priv fn corr() -> Vec<f64> {{
    let out: Vec<f64> = []
    for i in 0..33 {{
        out.push(std.f64.pow(0.8, i.to_f64()))
    }}
    out
}}

"""


def arr(values) -> str:
    return "[" + ", ".join(repr(v) for v in values) + "]"


def close_asserts(expr, indices, values):
    return [f"    assert close({expr}[{i}], {v!r})\n"
            for i, v in zip(indices, values)]


def close_all(expr, values):
    return close_asserts(expr, range(len(values)), values)


def enc_expr(enc) -> str:
    return (f"{P}.SmplBitrateControllerInputs {{"
            f" internal_sample_rate: "
            f"{enc['internal_sample_rate']},"
            f" payload_size_ms: {enc['payload_size_ms']},"
            f" fec_bit_rate: {enc['fec_bit_rate']},"
            f" main_bit_rate: {enc['main_bit_rate']},"
            f" complexity: {enc['complexity']},"
            f" use_fec_rate_compensation: "
            f"{enc['use_fec_rate_compensation']},"
            f" use_dtx: {enc['use_dtx']},"
            f" sub_frame_importance_factor: "
            f"{enc['sub_frame_importance_factor']!r} }}")


def gen(case: dict) -> str:
    kind = case["kind"]
    lines = []
    if kind == "constants11v":
        lines.append(
            f"    assert {P}.PERCW_NFFT == 576\n"
            f"    assert {P}.SMPL_PERC_RESP_LEN == 32\n"
            f"    assert {P}.SMPL_MAX_L_RESP == 33\n"
            f"    assert {P}.SMPL_WINPREV_PERC_LEN == 192\n"
            f"    assert {P}.SMPL_CELP_MAX_RATES == 2\n"
            f"    assert close({P}.SMPL_PERC_PI, "
            f"3.1415927410125732)\n"
            f"    assert close({P}.SMPL_PERC_REG, "
            f"0.0010000000474974513)\n"
            f"    assert close({P}.smpl_perc_emph_v(0), "
            f"-0.7200000286102295)\n"
            f"    assert close({P}.smpl_perc_emph_v(1), "
            f"-0.7699999809265137)\n"
            f"    assert close({P}.smpl_perc_emph_uv(0), "
            f"-0.550000011920929)\n"
            f"    assert close({P}.smpl_perc_emph_uv(1), "
            f"-0.6000000238418579)\n"
            f"    assert {P}.smpl_max_pulses_per_frame(0, 0)"
            f" == 80\n"
            f"    assert {P}.smpl_max_pulses_per_frame(0, 2)"
            f" == 160\n"
            f"    assert {P}.smpl_max_pulses_per_frame(1, 1)"
            f" == 32\n"
            f"    assert {P}.smpl_rate_control_thrs(1, 1)"
            f" == 5750\n")
    elif kind == "leaf_helpers":
        x = "[1.0, -2.0, 3.5, 0.25, -0.75]"
        win = "[0.5, 0.25, 1.0, 2.0, -1.0]"
        lines.append(
            f"    assert close({P}.smpl_perc_nrg({x}), "
            f"{case['nrg']!r})\n"
            f"    let mul = {P}.smpl_perc_mul_vec({x}, "
            f"{win}, 5)\n")
        lines += close_all("mul", case["mul"])
        lines.append(
            f"    let scale = {P}.smpl_perc_scale_vec({x}, "
            f"5, -1.5)\n")
        lines += close_all("scale", case["scale"])
        lines.append(
            f"    let add_scale = "
            f"{P}.smpl_perc_add_scale_vec({x}, {win}, 5, "
            f"0.75)\n")
        lines += close_all("add_scale", case["add_scale"])
        for v, want in zip((-100.0, -2.0, 0.0, 1.5, 100.0),
                           case["sigmoid"]):
            lines.append(
                f"    assert close({P}.smpl_perc_sigmoid"
                f"({v!r}), {want!r})\n")
        lines.append(
            f"    let ma2m = {P}.smpl_perc_filt_ma2("
            f"[1.0, 2.0, 3.0, 4.0], 4, [1.0, -0.5, 0.25], "
            f"[0.5, -0.25])\n")
        lines += close_all("ma2m", case["ma2_monic"])
        lines.append(
            f"    let ma2n = {P}.smpl_perc_filt_ma2("
            f"[1.0, 2.0, 3.0, 4.0], 4, [0.5, 1.25, 0.5], "
            f"[0.25, 0.125])\n")
        lines += close_all("ma2n", case["ma2_nonmonic"])
    elif kind == "ac2rc_rc2a":
        lines.append(
            f"    let rc = {P}.smpl_perc_ac2rc(corr(), 16, "
            f"{P}.SMPL_PERC_REG)\n")
        lines += close_all("rc", case["rc"])
        lines.append(
            f"    let a = {P}.smpl_perc_rc2a(rc, 16)\n")
        lines += close_all("a", case["a"])
        for name, corr_in in (
                ("rc_neg", "[1.0, 2.0, 0.5, 0.25]"),
                ("rc_pos", "[1.0, -2.0, 0.5, 0.25]"),
                ("rc_zero", "[0.0, 0.0, 0.0, 0.0]")):
            lines.append(
                f"    let {name} = {P}.smpl_perc_ac2rc("
                f"{corr_in}, 3, {P}.SMPL_PERC_REG)\n")
            lines += close_all(name, case[name])
        lines.append(
            f"    let rc0 = {P}.smpl_perc_ac2rc(corr(), 8, "
            f"0.0)\n")
        lines += close_all("rc0", case["rc_reg0"])
    elif kind == "fft_plan":
        for n, want in zip((576, 288, 9, 7, 2, 1, 45),
                           case["factors"]):
            lines.append(
                f"    assert {P}.smpl_fft_smallest_factor"
                f"({n}) == {want}\n")
        for n, want in zip((576, 512, 288, 256, 7, 1),
                           case["arena"]):
            lines.append(
                f"    assert {P}.smpl_fft_arena_len({n}) "
                f"== {want}\n")
        for (n, k, q, sign), want in zip(
                [(288, 5, 1, -1.0), (288, 100, 2, 1.0),
                 (576, 17, 1, -1.0)], case["combine"]):
            lines.append(
                f"    let tw = {P}.smpl_fft_combine_twiddle"
                f"({n}, {k}, {q}, {sign!r})\n"
                f"    assert close(tw.re, {want[0]!r})\n"
                f"    assert close(tw.im, {want[1]!r})\n")
        for (n, k, j, sign), want in zip(
                [(3, 1, 2, -1.0), (3, 2, 1, 1.0),
                 (7, 3, 5, -1.0)], case["base"]):
            lines.append(
                f"    let tw = {P}.smpl_fft_base_twiddle"
                f"({n}, {k}, {j}, {sign!r})\n"
                f"    assert close(tw.re, {want[0]!r})\n"
                f"    assert close(tw.im, {want[1]!r})\n")
        for top, sign, levels, base_n in (
                (288, -1.0, case["levels288"],
                 case["base_n288"]),
                (256, 1.0, case["levels256"],
                 case["base_n256"])):
            lines.append(
                f"    let plan = {P}.smpl_fft_twiddles_new"
                f"({top}, {sign!r})\n"
                f"    assert plan.base_n == {base_n}\n"
                f"    assert plan.levels.len() == "
                f"{len(levels)}\n")
            for i, (n, p, m) in enumerate(levels):
                lines.append(
                    f"    assert plan.levels[{i}].n == {n}\n"
                    f"    assert plan.levels[{i}].p == {p}\n"
                    f"    assert plan.levels[{i}].m == {m}\n")
        lines.append(
            f"    let sc = {P}.smpl_fft_scratch_new(576)\n"
            f"    assert {P}.smpl_fft_sp_len_matches(sc.clone(), 288)\n")
        for i, want in zip((0, 1, 100, 287),
                           case["wn_spots"]):
            lines.append(
                f"    assert close(sc.wn[{i}].re, "
                f"{want[0]!r})\n"
                f"    assert close(sc.wn[{i}].im, "
                f"{want[1]!r})\n")
    elif kind == "rfft_576":
        lines.append(
            f"    let x = signal(576, 80)\n"
            f"    let f = {P}.smpl_rfft_forward_ordered"
            f"(x.clone())\n")
        lines += close_asserts(
            "f", (0, 1, 2, 3, 100, 287, 574, 575),
            case["f_spots"])
        lines.append(
            f"    let back = {P}.smpl_rfft_backward_ordered"
            f"(f.clone())\n")
        lines += close_asserts(
            "back", (0, 1, 100, 300, 575),
            case["back_spots"])
        lines.append(
            f"    let sc = {P}.smpl_ref_fft_scratch_new(576)\n"
            f"    let f_ref = "
            f"{P}.smpl_rfft_forward_ordered_ref_sc(x, mut sc)\n")
        lines += close_asserts(
            "f_ref", (0, 1, 2, 100, 574),
            case["f_ref_spots"])
        lines.append(
            f"    let back_ref = "
            f"{P}.smpl_rfft_backward_ordered_ref_sc"
            f"(f_ref, mut sc)\n")
        lines += close_asserts(
            "back_ref", (0, 100, 575),
            case["back_ref_spots"])
    elif kind == "rfft_512_small":
        lines.append(
            f"    let f = {P}.smpl_rfft_forward_ordered"
            f"(signal(512, 53))\n")
        lines += close_asserts(
            "f", (0, 1, 2, 200, 510, 511), case["f_spots"])
        lines.append(
            f"    let back = {P}.smpl_rfft_backward_ordered"
            f"(f)\n")
        lines += close_asserts(
            "back", (0, 77, 511), case["back_spots"])
        lines.append(
            f"    let f2 = {P}.smpl_rfft_forward_ordered"
            f"([1.0, -0.5])\n")
        lines += close_all("f2", case["f2"])
        lines.append(
            f"    let back2 = {P}.smpl_rfft_backward_ordered"
            f"([0.5, 1.5])\n")
        lines += close_all("back2", case["back2"])
        lines.append(
            f"    let one = {P}.smpl_cfft("
            f"[{P}.SmplCpx {{ re: 0.25, im: -0.5 }}], "
            f"{P}.smpl_fft_twiddles_new(1, -1.0))\n"
            f"    assert close(one[0].re, "
            f"{case['cfft1'][0][0]!r})\n"
            f"    assert close(one[0].im, "
            f"{case['cfft1'][0][1]!r})\n"
            f"    let three = {P}.smpl_cfft("
            f"[{P}.SmplCpx {{ re: 1.0, im: 0.0 }}, "
            f"{P}.SmplCpx {{ re: 0.0, im: 1.0 }}, "
            f"{P}.SmplCpx {{ re: -1.0, im: 0.5 }}], "
            f"{P}.smpl_fft_twiddles_new(3, -1.0))\n")
        for i, want in enumerate(case["cfft3"]):
            lines.append(
                f"    assert close(three[{i}].re, "
                f"{want[0]!r})\n"
                f"    assert close(three[{i}].im, "
                f"{want[1]!r})\n")
    elif kind == "windows":
        lines.append(
            f"    let win = {P}.smpl_perc_windows_new()\n")
        lines += close_asserts(
            "win.perc_win1_10ms", (0, 1, 96, 191),
            case["sin192"])
        lines += close_asserts(
            "win.perc_win1_20ms", (0, 176, 351),
            case["sin352"])
        lines += close_asserts(
            "win.win3_short", (0, 16, 31), case["cos32"])
        lines += close_asserts(
            "win.win3_long", (0, 32, 63), case["cos64"])
        lines.append(
            f"    let gs = {P}.smpl_perc_gen_sin_win(8)\n")
        lines += close_asserts("gs", (0, 7), case["gen_sin"])
        lines.append(
            f"    let gc = {P}.smpl_perc_gen_cos_win(8)\n")
        lines += close_asserts("gc", (0, 7), case["gen_cos"])
        lines.append(
            f"    let w20l = {P}.smpl_perc_window("
            f"win.clone(), signal(576, 80), 576, 20, true)\n")
        lines += close_asserts(
            "w20l", (0, 100, 351, 352, 511, 512, 575),
            case["win20_long"])
        lines.append(
            f"    let w20s = {P}.smpl_perc_window("
            f"win.clone(), signal(576, 80), 576, 20, false)\n")
        lines += close_asserts(
            "w20s", (0, 511, 512, 543, 544, 575),
            case["win20_short"])
        lines.append(
            f"    let w10l = {P}.smpl_perc_window("
            f"win, signal(416, 53), 416, 10, true)\n")
        lines += close_asserts(
            "w10l", (0, 191, 192, 351, 415),
            case["win10_long"])
    elif kind == "smth_filt":
        lines.append(
            f"    let st = {P}.smpl_perc_model_state_new()\n")
        lines += close_asserts(
            "st.smthcoef", (0, 1, 100, 288),
            case["coef_spots"])
        lines.append(
            "    let power = zeros(576)\n"
            "    for i in 0..576 {\n"
            "        power[i] = ((i * 37) % 101).to_f64()"
            " / 10.0\n"
            "    }\n"
            f"    let smoothed = {P}.smpl_perc_smth_filt("
            f"power, st.smthcoef.clone())\n")
        lines += close_asserts(
            "smoothed", (0, 1, 2, 100, 400, 574, 575),
            case["smoothed_spots"])
    elif kind == "perc_model_20ms":
        lines.append(
            f"    let st = {P}.smpl_perc_model_state_new()\n"
            f"    let r_zero = {P}.smpl_perc_model("
            f"mut st, zeros(320), 320, 20, {P}.SMPL_FALSE, "
            f"33)\n")
        lines += close_asserts(
            "r_zero", (0, 1, 32), case["r_zero_spots"])
        lines.append(
            "    let dc = zeros(320)\n"
            "    for i in 0..320 { dc[i] = 1.0 }\n"
            f"    let r_dc = {P}.smpl_perc_model("
            f"mut st, dc, 320, 20, {P}.SMPL_TRUE, 33)\n")
        lines += close_all("r_dc", case["r_dc"])
        lines.append(
            f"    let r_sig = {P}.smpl_perc_model("
            f"mut st, signal(320, 80), 320, 20, "
            f"{P}.SMPL_FALSE, 33)\n")
        lines += close_all("r_sig", case["r_sig"])
        lines += close_asserts(
            "st.buf", (0, 100, 255, 256, 575),
            case["buf_spots"])
        lines.append(
            f"    let a_dc = {P}.smpl_perc_ac2a(r_dc, 33, "
            f"{P}.smpl_perc_emph_v(0), 32, {P}.SMPL_PERC_REG)\n")
        lines += close_all("a_dc", case["a_dc"])
    elif kind == "perc_model_10ms":
        lines.append(
            f"    let st = {P}.smpl_perc_model_state_new()\n"
            f"    let r_a = {P}.smpl_perc_model("
            f"mut st, signal(160, 53), 160, 10, "
            f"{P}.SMPL_FALSE, 33)\n")
        lines += close_all("r_a", case["r_a"])
        lines.append(
            f"    let r_b = {P}.smpl_perc_model("
            f"mut st, signal(160, 80), 160, 10, "
            f"{P}.SMPL_TRUE, 17)\n")
        lines += close_all("r_b", case["r_b"])
        lines += close_asserts(
            "st.buf", (0, 200, 415, 416, 575),
            case["buf_spots"])
    elif kind == "perc_ac2a":
        for name, emph, resp, reg in (
                ("a_v0", f"{P}.smpl_perc_emph_v(0)", 32,
                 f"{P}.SMPL_PERC_REG"),
                ("a_v1", f"{P}.smpl_perc_emph_v(1)", 32,
                 f"{P}.SMPL_PERC_REG"),
                ("a_uv0", f"{P}.smpl_perc_emph_uv(0)", 32,
                 f"{P}.SMPL_PERC_REG"),
                ("a_uv1", f"{P}.smpl_perc_emph_uv(1)", 17,
                 f"{P}.SMPL_PERC_REG"),
                ("a_reg", f"{P}.smpl_perc_emph_v(0)", 32,
                 "0.01")):
            lines.append(
                f"    let {name} = {P}.smpl_perc_ac2a("
                f"corr(), 33, {emph}, {resp}, {reg})\n")
            lines += close_all(name, case[name])
        lines.append(
            "    let reused = zeros(33)\n"
            "    for i in 0..33 { reused[i] = 9.0 }\n"
            f"    {P}.smpl_perc_ac2a_into(corr(), 33, "
            f"{P}.smpl_perc_emph_v(0), 17, {P}.SMPL_PERC_REG, "
            f"mut reused)\n")
        lines += close_all("reused", case["reused"])
    elif kind == "bitrate_pulses":
        for (rate, fi, lr), want in zip(case["pulses_calls"],
                                        case["pulses"]):
            lines.append(
                f"    assert close({P}.smpl_bitrate2pulses"
                f"({rate!r}, {P}.smpl_rate_control_model"
                f"({fi}, {lr})), {want!r})\n")
        for (rate, fi, lr, thrs), want in zip(
                case["hr_calls"], case["hr_fec"]):
            lines.append(
                f"    assert close("
                f"{P}.smpl_bitrate2pulses_hr_fec({rate!r}, "
                f"{P}.smpl_rate_control_model({fi}, {lr}), "
                f"{thrs!r}), {want!r})\n")
    elif kind in ("controller_main", "controller_fec"):
        lines.append(
            f"    let bc = {P}.smpl_bitrate_controller_new()\n")
        for call, result in zip(case["calls"],
                                case["results"]):
            lines.append(
                f"    let res = "
                f"{P}.smpl_bitrate_controller_control(mut bc, "
                f"{enc_expr(call['enc'])}, "
                f"{call['dtx_sid_frame']}, "
                f"{call['coded_as_active_voice']}, "
                f"{call['sp_act_prob']!r}, "
                f"{call['nonflatness']!r}, "
                f"{call['voicing_strength']!r}, "
                f"{call['voiced']}, {call['wnrg']!r}, "
                f"{call['wnrg_next']!r}, {call['low_rate']}, "
                f"{call['framelen']}, {call['subfrlen']})\n")
            for i, want in enumerate(result["max_pulses"]):
                lines.append(
                    f"    assert res.max_pulses_per_subfr[{i}]"
                    f" == {want}\n")
            lines += close_all("res.subfr_importance",
                               result["importance"])
        after = case["state_after"]
        lines.append(
            f"    assert bc.prev_voiced == "
            f"{after['prev_voiced']}\n"
            f"    assert close(bc.rate_cont_wnrg_smth, "
            f"{after['rate_cont_wnrg_smth']!r})\n")
        lines += close_all("bc.rate_cont_bitrate_scale",
                           after["rate_cont_bitrate_scale"])
        lines += close_all("bc.rate_cont_bitrate",
                           after["rate_cont_bitrate"])
        lines += close_all("bc.adjustment_factor",
                           after["adjustment_factor"])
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
        (contract / "fixtures" / "voip11v.json").read_text())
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
        name = f"sealed_11v_tests_{start // chunk}.blood"
        chunk_prelude = PRELUDE.replace(
            "namespace parcel11_voip.sealed11v",
            f"namespace parcel11_voip.sealed11v{start // chunk}")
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
    print(f"sealed parcel11 11v: {len(cases)} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
