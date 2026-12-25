#!/usr/bin/env python3
"""Sealed-check runner for parcel 11 slice 11w.

Generates one Blood harness with exactly one test per
appended check in the sealed fixture, executing the
candidate in the verifier overlay, then runs `blood test`
on it. Synthetic signals regenerate from the same
formulas the seal script used. Float checks use the
named tolerance CELP_TOL (1e-9); integer CMFs, tables
and indices are exact. Until integration assigns the
prefix, fixture ids are provisional (P11-11w-NN); the
runner does not depend on them.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

P = "parcel11_voip"
TOL = "0.000000001"

PRELUDE = f"""namespace {P}.sealed11w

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

priv fn coef() -> Vec<f64> {{
    let out: Vec<f64> = [1.0]
    for i in 1..17 {{
        out.push(0.01 * i.to_f64())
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
    if kind == "constants11w":
        lines.append(
            f"    assert close({P}.SMPL_CELP_PI, "
            "3.1415926535897)\n"
            f"    assert {P}.SMPL_CELP_MAX_L_RESP == 33\n"
            f"    assert {P}.SMPL_CELP_PERC_RESP_LEN == 32\n"
            f"    assert {P}.SMPL_CELP_LPC_ORDER == 16\n"
            f"    assert {P}.SMPL_CELP_ACBG_N == 16\n"
            f"    assert {P}.SMPL_CELP_FCBG_V_N == 34\n"
            f"    assert {P}.SMPL_CELP_FCBG_V_DELTA_N == 67\n"
            f"    assert {P}.SMPL_CELP_UV_GAIN_IDX_LEN == 90\n"
            f"    assert close({P}.SMPL_CELP_G_ACB_RD_MU, "
            "0.014999999664723873)\n"
            f"    assert {P}.SMPL_CELP_FCB_SRV_MAX == 4\n"
            f"    assert {P}.SMPL_CELP_MAX_NUMSURV == 8\n")
    elif kind == "raw_tables":
        lines.append(
            f"    let lr = {P}.smpl_celp_cb_acbgains_lr_q14()\n"
            f"    let hr = {P}.smpl_celp_cb_acbgains_hr_q14()\n"
            f"    let dlr = {P}.smpl_celp_acbgains_dcmf_lr()\n"
            f"    let dhr = {P}.smpl_celp_acbgains_dcmf_hr()\n"
            f"    let fv = {P}.smpl_celp_fcbg_v_dcmf()\n"
            f"    let fd = {P}.smpl_celp_fcbg_v_delta_dcmf()\n"
            f"    let kernel = {P}.smpl_celp_interpol_kernel()\n"
            "    assert lr.len() == 32 && hr.len() == 32\n"
            "    assert dlr.len() == 272 && dhr.len() == 272\n")
        lines += exact_all("lr", case["lr_q14"])
        lines += exact_all("hr", case["hr_q14"])
        lines += exact_all("fv", case["fcbg_v"])
        for i, v in zip((0, 17, 100, 271),
                        case["dcmf_lr_spots"]):
            lines.append(f"    assert dlr[{i}] == {v}\n")
        for i, v in zip((0, 17, 100, 271),
                        case["dcmf_hr_spots"]):
            lines.append(f"    assert dhr[{i}] == {v}\n")
        for i, v in zip((0, 33, 66), case["fcbg_delta_spots"]):
            lines.append(f"    assert fd[{i}] == {v}\n")
        lines += close_spots("kernel", range(16),
                             case["kernel"])
    elif kind == "leaf_vec":
        exprs = {
            "sub_in": f"{P}.smpl_celp_sub_vec_inplace(signal(128), signal(128), 80)",
            "sub": f"{P}.smpl_celp_sub_vec(signal(128), signal(128), 80)",
            "add_in": f"{P}.smpl_celp_add_vec_inplace(signal(128), signal(128), 80)",
            "scale_in": f"{P}.smpl_celp_scale_vec_inplace(signal(128), 80, 2.5)",
            "scale": f"{P}.smpl_celp_scale_vec(signal(128), 80, -0.5)",
            "add_scale_in": f"{P}.smpl_celp_add_scale_vec_inplace(signal(128), signal(128), 80, 0.25)",
            "add_scale": f"{P}.smpl_celp_add_scale_vec(signal(128), signal(128), 80, 0.25)",
            "mul_in": f"{P}.smpl_celp_mul_vec_inplace(signal(128), signal(128), 80)",
        }
        for name, expr in exprs.items():
            lines.append(f"    let {name} = {expr}\n")
            lines += close_spots(name, (0, 10, 79), case[name])
    elif kind == "leaf_scalar":
        lines.append(
            f"    assert close({P}.smpl_celp_dot_prod("
            f"signal(128), 3, signal(128), 5, 80), "
            f"{case['dot']!r})\n"
            f"    assert close({P}.smpl_celp_nrg("
            f"signal(128), 80), {case['nrg']!r})\n"
            f"    let rev = {P}.smpl_celp_reverse("
            "signal(128), 80)\n"
            f"    let twos = zeros(128)\n"
            "    for i in 0..128 { twos[i] = 2.0 }\n"
            f"    let q = {P}.smpl_celp_q(signal(128), twos, 80)\n")
        lines += close_spots("rev", (0, 1, 78, 79),
                             case["rev_spots"])
        lines += close_spots("q", (0, 10, 79), case["q_spots"])
    elif kind == "symtoepl2":
        lines.append(
            "    let c = zeros(64)\n"
            "    for i in 0..64 { c[i] = "
            "std.f64.pow(0.9, i.to_f64()) }\n"
            "    c[63] = 0.0\n"
            f"    let t = {P}.smpl_celp_mult_symtoepl2("
            "c, 32, signal(160), 96)\n")
        lines += close_spots(
            "t", (0, 1, 30, 31, 32, 63, 64, 95), case["spots"])
    elif kind == "filt_ar16":
        lines.append(
            f"    let y = {P}.smpl_celp_filt_ar16("
            "signal(128), 80, coef(), 16, zeros(128))\n")
        lines += close_spots("y", (16, 17, 40, 95),
                             case["spots"])
    elif kind == "filt_ma":
        lines.append(
            "    let coef_ma = zeros(17)\n"
            "    coef_ma[0] = 0.5\n"
            "    for i in 1..17 { coef_ma[i] = "
            "0.02 * i.to_f64() }\n"
            f"    let monic = {P}.smpl_celp_filt_ma("
            "signal(128), 32, 32, coef(), 17)\n"
            f"    let plain = {P}.smpl_celp_filt_ma("
            "signal(128), 32, 32, coef_ma, 17)\n")
        lines += close_spots("monic", (0, 1, 31),
                             case["monic"])
        lines += close_spots("plain", (0, 1, 31),
                             case["plain"])
    elif kind == "filt_ma9":
        lines.append(
            "    let coef9 = zeros(10)\n"
            "    for i in 0..10 { coef9[i] = "
            "0.05 * (i.to_f64() + 1.0) }\n"
            f"    let y = {P}.smpl_celp_filt_ma9("
            "signal(128), 32, 32, coef9)\n")
        lines += close_spots("y", (0, 1, 31), case["spots"])
    elif kind == "dcmf_cmf":
        lines.append(
            f"    let fv = {P}.smpl_celp_fcbg_v_dcmf()\n"
            "    let fv8: Vec<u8> = []\n"
            "    for v in fv { fv8.push(v.to_u8()) }\n"
            f"    let fcbg = {P}.smpl_dcmf_to_cmf(fv8)\n"
            f"    let dlr = {P}.smpl_celp_acbgains_dcmf_lr()\n"
            "    let row8: Vec<u8> = []\n"
            "    for i in 0..16 { row8.push(dlr[i].to_u8()) }\n"
            f"    let row_lr = {P}.smpl_dcmf_to_cmf(row8)\n"
            f"    let dhr = {P}.smpl_celp_acbgains_dcmf_hr()\n"
            "    let row8h: Vec<u8> = []\n"
            "    for i in 16..32 { row8h.push(dhr[i].to_u8()) }\n"
            f"    let row_hr = {P}.smpl_dcmf_to_cmf(row8h)\n")
        lines += exact_all("fcbg", case["fcbg_v"])
        lines += exact_all("row_lr", case["row_lr"])
        lines += exact_all("row_hr", case["row_hr"])
    elif kind == "cmf_bits":
        lines.append(
            f"    let fv = {P}.smpl_celp_fcbg_v_dcmf()\n"
            "    let fv8: Vec<u8> = []\n"
            "    for v in fv { fv8.push(v.to_u8()) }\n"
            f"    let bits = {P}.smpl_celp_cmf_to_bits("
            f"{P}.smpl_dcmf_to_cmf(fv8), 35)\n")
        lines += close_spots("bits", range(len(case["bits"])),
                             case["bits"])
    elif kind == "get_maxi":
        lines.append(
            f"    assert {P}.smpl_celp_get_maxi("
            f"signal(128), 80) == {case['plain']}\n"
            f"    assert {P}.smpl_celp_get_maxi("
            f"[1.0, 3.0, 3.0, 2.0], 4) == {case['tie']}\n"
            f"    assert {P}.smpl_celp_get_maxi("
            f"[7.0], 1) == {case['single']}\n")
    elif kind == "get_maxi_k":
        lines.append(
            f"    let top4 = {P}.smpl_celp_get_maxi_k("
            "signal(128), 80, 4)\n"
            f"    let ties = {P}.smpl_celp_get_maxi_k("
            "[3.0, 3.0, 1.0, 3.0], 4, 3)\n"
            f"    let exhaust = {P}.smpl_celp_get_maxi_k("
            "[2.0, 5.0], 2, 4)\n"
            "    let nan = 0.0 / 0.0\n"
            f"    let nan_scan = {P}.smpl_celp_get_maxi_k("
            "[nan, 1.0, 4.0], 3, 2)\n"
            f"    let k1 = {P}.smpl_celp_get_maxi_k("
            "signal(128), 80, 1)\n"
            f"    let k0 = {P}.smpl_celp_get_maxi_k("
            "signal(128), 80, 0)\n"
            "    assert k0.len() == 0\n")
        lines += exact_all("top4", case["top4"])
        lines += exact_all("ties", case["ties"])
        lines += exact_all("exhaust", case["exhaust"])
        lines += exact_all("nan_scan", case["nan_scan"])
        lines += exact_all("k1", case["k1"])
    elif kind in ("entropy_cmf", "entropy_gains"):
        lines.append(f"    let t = {P}.smpl_celp_tables_build()\n")
        if kind == "entropy_cmf":
            for i, v in zip((0, 16, 17, 100, 288),
                            case["cmf_lr_spots"]):
                lines.append(
                    f"    assert t.acbgains_cmf_lr[{i}] == {v}\n")
            for i, v in zip((0, 16, 17, 100, 288),
                            case["cmf_hr_spots"]):
                lines.append(
                    f"    assert t.acbgains_cmf_hr[{i}] == {v}\n")
            lines += exact_all("t.fcbgains_v_cmf",
                               case["fcbg_v_cmf"])
            for i, v in zip((0, 33, 67),
                            case["fcbg_delta_spots"]):
                lines.append(
                    f"    assert t.fcbgains_v_delta_cmf[{i}]"
                    f" == {v}\n")
        else:
            lines += close_spots("t.acbg_inv_prob_lr",
                                 (0, 15, 100, 271),
                                 case["inv_lr_spots"])
            lines += close_spots("t.acbg_inv_prob_hr",
                                 (0, 15, 100, 271),
                                 case["inv_hr_spots"])
            lines += close_spots("t.fcbgains_v", (0, 17, 33),
                                 case["fcbg_v_spots"])
            lines += close_spots("t.fcbgains_uv", (0, 45, 90),
                                 case["fcbg_uv_spots"])
            lines += close_spots("t.fcbg_v_inv_prob",
                                 (0, 17, 33),
                                 case["fcbg_inv_spots"])
            lines += close_spots("t.fcbg_v_delta_inv_prob",
                                 (0, 33, 66),
                                 case["delta_inv_spots"])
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
        (contract / "fixtures" / "voip11w.json").read_text())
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
        name = f"sealed_11w_tests_{start // chunk}.blood"
        chunk_prelude = PRELUDE.replace(
            "namespace parcel11_voip.sealed11w",
            f"namespace parcel11_voip.sealed11w{start // chunk}")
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
    print(f"sealed parcel11 11w: {len(cases)} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
