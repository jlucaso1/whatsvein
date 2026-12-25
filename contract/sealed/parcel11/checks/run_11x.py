#!/usr/bin/env python3
"""Sealed-check runner for parcel 11 slice 11x.

Generates one Blood harness with exactly one test per
appended check in the sealed fixture, executing the
candidate in the verifier overlay, then runs `blood test`
on it. Synthetic signals and the phi impulse-response
fixture regenerate from the same formulas the seal script
used. Float checks use the named tolerance CELP_TOL
(1e-9); pulse positions, signs, counts and signatures are
exact. Until integration assigns the prefix, fixture ids
are provisional (P11-11x-NN); the runner does not depend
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

PRELUDE = f"""namespace {P}.sealed11x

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

priv fn zeros(n: u64) -> Vec<f64> {{
    let out: Vec<f64> = []
    for _i in 0..n {{
        out.push(0.0)
    }}
    out
}}

priv fn encoder(perc: u64, sub: u64)
    -> {P}.SmplCelpEncoder {{
    let enc = {P}.smpl_celp_encoder_new(
        false, perc, sub, 4)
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
    if kind == "constants11x":
        lines.append(
            f"    assert {P}.SMPL_CELP_MAX_SF_LEN == 160\n"
            f"    assert {P}.SMPL_CELP_IDX_FEC == 0\n"
            f"    assert {P}.SMPL_CELP_IDX_MAIN == 1\n"
            f"    assert {P}.SMPL_CELP_MAX_RATES == 2\n"
            f"    assert {P}.SMPL_CELP_MAX_NUMSURV == 8\n"
            f"    assert {P}.SMPL_CELP_MAX_PULSES_PER_SF"
            " == 40\n")
    elif kind in ("encoder_new_32", "encoder_new_10"):
        if kind == "encoder_new_32":
            lines.append(
                f"    let enc = {P}.smpl_celp_encoder_new("
                "false, 32, 80, 4)\n"
                "    assert enc.state_wght_buf.len()"
                " == 176\n"
                "    assert enc.state_err_lpc_syn.len()"
                " == 16\n"
                "    assert enc.hanning_win.len() == 32\n"
                "    assert enc.sgntrs.len() == 160\n"
                "    assert enc.acb_state.len() == 488\n"
                "    assert enc.prev_acb_idx[0] == -1\n"
                "    assert enc.prev_acb_idx[1] == -1\n"
                "    assert enc.prev_fcb_idx[0] == -1\n"
                "    assert enc.subfr_cnt == 0\n"
                "    assert enc.subfr_per_packet == 4\n"
                "    assert enc.fcb_subfrlen == 80\n"
                "    assert enc.perc_resp_len == 32\n"
                "    assert !enc.low_rate\n"
                "    assert !enc.ignore_zir\n"
                "    assert enc.fcbgain == 0.0\n"
                "    assert !enc.use_ma9\n"
                "    assert enc.imp_lpc_buf.len() == 176\n"
                "    assert enc.phi.len() == 160\n"
                "    assert enc.phi_flip.len() == 320\n")
            lines += close_spots(
                "enc.hanning_win", (0, 1, 16, 31),
                case["hanning"])
            for i, v in zip((0, 1, 2, 159),
                            case["sgntrs"]):
                lines.append(
                    f"    assert enc.sgntrs[{i}] == {v}\n")
        else:
            lines.append(
                f"    let enc = {P}.smpl_celp_encoder_new("
                "true, 10, 40, 2)\n"
                "    assert enc.hanning_win.len() == 10\n"
                "    assert enc.low_rate\n"
                "    assert enc.use_ma9\n"
                "    assert enc.subfr_per_packet == 2\n"
                "    assert enc.fcb_subfrlen == 40\n"
                "    assert enc.perc_resp_len == 10\n")
            lines += close_spots(
                "enc.hanning_win", range(10),
                case["hanning"])
        lines.append(
            "    assert enc.acb_state_len == "
            f"{case['acb_state_len']}\n")
    elif kind == "scratch_shapes":
        lines.append(
            f"    let fcb = {P}.smpl_fcb_default()\n"
            "    assert fcb.wnrg == 0.0"
            " && fcb.n_pulses == 0\n"
            "    assert fcb.pos_new == 0"
            " && fcb.sign_new == 0.0\n"
            "    assert fcb.sgntr == 0"
            " && fcb.fcb_state_idx == 0\n"
            f"    let st = {P}.smpl_fcb_state_new()\n"
            "    assert st.pulse_positions.len() == 160\n"
            "    assert st.pulse_signs.len() == 160\n"
            "    assert st.num.len() == 160\n"
            "    assert st.den.len() == 160\n"
            f"    let out = "
            f"{P}.smpl_celp_subframe_out_default()\n"
            "    assert out.pulses.len() == 80\n"
            "    assert out.n_pulses.len() == 2\n"
            "    assert out.acb_idx.len() == 2\n"
            "    assert out.gain_idx.len() == 2\n"
            "    assert out.exc_lpc.len() == 0\n"
            f"    let ap = {P}.smpl_acbg_params_default()\n"
            "    assert ap.werr_in == 0.0\n"
            "    assert ap.phi_acb.len() == 4\n"
            "    assert ap.d_acb_lpc.len() == 2\n"
            "    assert ap.acb_basis_phi.len() == 0\n"
            f"    let sf = "
            f"{P}.smpl_subframe_scratch_default()\n"
            "    assert sf.imp_lpc_rev.len() == 0\n"
            "    assert sf.exc_fcb_raw.len() == 0\n"
            f"    assert {P}.smpl_subframe_scratch_zeroed(5)"
            ".len() == 5\n"
            f"    let gr = "
            f"{P}.smpl_fcb_greedy_scratch_default()\n"
            "    assert gr.d_abs.len() == 160\n"
            "    assert gr.d_sign.len() == 160\n"
            "    assert gr.num.len() == 160\n"
            "    assert gr.den.len() == 160\n"
            "    assert gr.q.len() == 160\n"
            f"    let empty = "
            f"{P}.smpl_fcb_search_scratch_default()\n"
            "    assert empty.states_read.len() == 0\n"
            "    assert empty.fcbs.len() == 0\n"
            f"    let sc = {P}.smpl_fcb_search_scratch_new()\n"
            "    assert sc.states_read.len() == 8\n"
            "    assert sc.states_write.len() == 8\n"
            "    assert sc.fcbs.len() == 8\n"
            "    assert sc.fcb_candidates.len() == 64\n"
            "    assert sc.unique_sgntr.len() == 64\n"
            "    assert sc.q.len() == 160\n"
            "    assert sc.dd_den.len() == 160\n"
            "    assert sc.d_new.len() == 160\n"
            "    assert sc.fcbs_size == 0\n")
    elif kind == "scratch_ops":
        lines.append(
            f"    let sc = {P}.smpl_fcb_search_scratch_new()\n"
            "    sc.fcbs_size = 3\n"
            "    sc.fcb_candidates_size = 2\n"
            "    sc.unique_sgntr[0] = 42\n"
            "    sc.unique_sgntr[1] = 43\n"
            "    sc.unique_sgntr_size = 2\n"
            f"    assert !{P}."
            "smpl_fcb_search_scratch_is_unique(sc, 42)\n"
            f"    assert {P}."
            "smpl_fcb_search_scratch_is_unique(sc, 44)\n"
            "    sc.states_read[0].pulse_positions[0] = 7\n"
            f"    {P}.smpl_fcb_search_scratch_swap_rw(mut sc)\n"
            "    assert sc.states_write[0]"
            ".pulse_positions[0] == 7\n"
            "    assert sc.states_read[0]"
            ".pulse_positions[0] == 0\n"
            f"    {P}.smpl_fcb_search_scratch_swap_rw(mut sc)\n"
            "    assert sc.states_read[0]"
            ".pulse_positions[0] == 7\n"
            f"    {P}.smpl_fcb_search_scratch_reset(mut sc)\n"
            "    assert sc.fcbs_size == 0\n"
            "    assert sc.fcb_candidates_size == 0\n"
            "    assert sc.unique_sgntr_size == 0\n"
            f"    assert {P}."
            "smpl_fcb_search_scratch_is_unique(sc, 42)\n")
    elif kind == "leaf_helpers":
        lines.append(
            "    let (d_abs, d_sign) = "
            f"{P}.smpl_celp_calc_d_abs_and_sign("
            "[0.5, 0.0, -0.25, 2.0, -0.0], 5)\n")
        lines += close_spots("d_abs", range(5),
                             case["d_abs"])
        lines += close_spots("d_sign", range(5),
                             case["d_sign"])
        lines.append("    let thr: f64 = 0.0\n")
        for (wnrg, wpp), (better, want_thr) in zip(
                ((1.0, 0.5), (1.2, 0.5), (3.0, 0.5),
                 (3.0, 0.0), (2.0, -1.0)), case["seq"]):
            lines.append(
                "    let (better, next) = "
                f"{P}.smpl_celp_check_if_better("
                f"{wnrg!r}, thr, {wpp!r})\n"
                f"    assert better == {str(better).lower()}\n"
                f"    assert close(next, {want_thr!r})\n"
                "    thr = next\n")
        for col, off in zip((0, 1, 79, 159),
                            case["offsets"]):
            lines.append(
                f"    assert {P}.smpl_celp_phi_col_offset({col})"
                f" == {off}\n")
        for (col, perc, sub), (lo, hi) in zip(
                ((0, 32, 80), (79, 32, 80), (40, 32, 80),
                 (0, 10, 40), (39, 10, 40), (20, 10, 40)),
                case["ranges"]):
            lines.append(
                "    let (lo, hi) = "
                f"{P}.smpl_celp_non_zero_range("
                f"{col}, {perc}, {sub})\n"
                f"    assert lo == {lo} && hi == {hi}\n")
    elif kind == "perc_filt_ma":
        lines.append(
            "    let coef: Vec<f64> = [1.0]\n"
            "    for i in 1..17 {"
            " coef.push(0.01 * i.to_f64()) }\n"
            "    let coef9: Vec<f64> = []\n"
            "    for i in 0..10 {"
            " coef9.push(0.05 * (i.to_f64() + 1.0)) }\n"
            f"    let enc = {P}.smpl_celp_encoder_new("
            "false, 32, 80, 4)\n"
            f"    let ma = {P}.smpl_celp_perc_filt_ma("
            "enc, signal(128), 32, 32, coef, 17)\n"
            f"    let enc10 = {P}.smpl_celp_encoder_new("
            "false, 10, 40, 4)\n"
            f"    let ma9 = {P}.smpl_celp_perc_filt_ma("
            "enc10, signal(128), 32, 32, coef9, 10)\n")
        lines += close_spots("ma", (0, 1, 31), case["ma"])
        lines += close_spots("ma9", (0, 1, 31),
                             case["ma9"])
    elif kind.startswith("greedy_"):
        d_expr = ("zeros(80)" if kind in (
            "greedy_zero_zeroed", "greedy_prior_kept")
            else f"signal({case['sub']})")
        prior = case["prior"]
        lines.append(
            f"    let enc = encoder({case['perc']}, "
            f"{case['sub']})\n"
            f"    let out = {P}.smpl_celp_fcb_search("
            f"mut enc, {d_expr}, "
            f"[{case['wpp'][0]!r}, {case['wpp'][1]!r}], "
            f"[{case['mx'][0]}, {case['mx'][1]}], "
            f"[{prior[0][0]!r}, {prior[0][1]!r}], "
            f"[{prior[1][0]!r}, {prior[1][1]!r}], "
            f"[{prior[2][0]!r}, {prior[2][1]!r}])\n")
        lines += exact_all("out.n_pulses",
                           case["n_pulses"])
        lines += exact_all("out.pulses", case["pulses"])
        lines += close_spots("out.wnrg", (0, 1),
                             case["wnrg"])
        lines += close_spots("out.gain_from_search",
                             (0, 1), case["gain"])
        lines += close_spots("out.fcb_wnrg", (0, 1),
                             case["fcb_wnrg"])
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
        (contract / "fixtures" / "voip11x.json").read_text())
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
        name = f"sealed_11x_tests_{start // chunk}.blood"
        chunk_prelude = PRELUDE.replace(
            "namespace parcel11_voip.sealed11x",
            f"namespace parcel11_voip.sealed11x{start // chunk}")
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
    print(f"sealed parcel11 11x: {len(cases)} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
