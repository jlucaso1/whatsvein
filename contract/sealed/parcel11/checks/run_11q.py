#!/usr/bin/env python3
"""Sealed-check runner for parcel 11 slice 11q.

Generates one Blood harness with exactly one test per appended
check in the sealed fixture, executing the candidate in the
verifier overlay, then runs `blood test` on it. The real CC
seed fields and LR constants ride in the fixture; synthetic
seeds regenerate from the same LCG the seal script used.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

P = "parcel11_voip"

PRELUDE = f"""namespace {P}.sealed11q

priv fn seed_bytes(seed: u64, n: u64) -> Vec<u8> {{
    let out: Vec<u8> = []
    let s = seed
    for _i in 0..n {{
        s = (s * 1664525 + 1013904223) & 4294967295
        out.push(((s >> 16) & 255).to_u8())
    }}
    out
}}

priv fn synthetic_tables(seed: u64) -> {P}.SmplCcTables {{
    let cb: Vec<i64> = []
    for i in 0..32 {{
        cb.push(i.to_i64() * 100 - 1000)
    }}
    let lr_cb: Vec<i64> = []
    for i in 0..32 {{
        lr_cb.push(2000 - i.to_i64() * 50)
    }}
    {P}.smpl_cc_seed_build({P}.SmplCcSeed {{
        nrgres_gain4_dcmf: seed_bytes(seed, 84),
        nrgres_shape4_dcmf: seed_bytes(seed + 4, 98),
        fcbg_offset_dcmf: seed_bytes(seed + 6, 2112),
        acbgains_hr_dcmf: seed_bytes(seed + 10, 272),
        fcbgains_v_dcmf: seed_bytes(seed + 12, 34),
        fcbgains_v_delta_dcmf: seed_bytes(seed + 16, 67),
        acbgains_cb_hr_q14: cb,
        gain_recon_base: 996832,
        gain_recon: seed_bytes(seed + 22, 3616),
        n_pulses_dcmf_bgn: seed_bytes(seed + 24, 17),
        n_pulses_dcmf_uv: seed_bytes(seed + 30, 33),
        n_pulses_dcmf_v: seed_bytes(seed + 34, 33),
    }}, seed_bytes(seed + 36, 272), lr_cb)
}}

"""


def arr(values) -> str:
    return "[" + ", ".join(str(v) for v in values) + "]"


def real_tables_expr(case: dict) -> str:
    seed = case["seed"]
    fields = []
    for key in ("nrgres_gain4_dcmf", "nrgres_shape4_dcmf",
                "fcbg_offset_dcmf", "acbgains_hr_dcmf",
                "fcbgains_v_dcmf", "fcbgains_v_delta_dcmf",
                "acbgains_cb_hr_q14", "gain_recon",
                "n_pulses_dcmf_bgn", "n_pulses_dcmf_uv",
                "n_pulses_dcmf_v"):
        fields.append(f"        {key}: {arr(seed[key])},\n")
    fields.append(
        f"        gain_recon_base: {seed['gain_recon_base']},\n")
    return (f"    let t = {P}.smpl_cc_seed_build("
            f"{P}.SmplCcSeed {{\n" + "".join(fields)
            + f"    }}, {arr(case['lr_dcmf'])},"
            f" {arr(case['lr_cb'])})\n")


def spots(expr: str, indices, values) -> list:
    return [f"    assert {expr}[{i}] == {v}\n"
            for i, v in zip(indices, values)]


def build_asserts(exp: dict) -> list:
    lens = exp["lens"]
    lines = [
        f"    assert t.nrgres_gain4.len() == {lens['gain4']}\n"
        f"    assert t.nrgres_gain2.len() == {lens['gain2']}\n"
        f"    assert t.nrgres_shape2.len()"
        f" == {lens['shape2']}\n"
        f"    assert t.nrgres_shape4.len()"
        f" == {lens['shape4']}\n"
        f"    assert t.fcbg_offset.len()"
        f" == {lens['fcbg_rows']}\n"
        f"    assert t.fcbg_offset[0].len()"
        f" == {lens['fcbg_row_len']}\n"
        f"    assert t.acbgains_hr.len() == {lens['hr']}\n"
        f"    assert t.acbgains_lr.len() == {lens['lr']}\n"
        f"    assert t.fcbgains_v.len() == {lens['fcbg_v']}\n"
        f"    assert t.fcbgains_v_delta.len()"
        f" == {lens['fcbg_v_delta']}\n"
        f"    assert t.gain_recon.len()"
        f" == {lens['gain_recon']}\n"
        f"    assert t.split_cmfs.len() == {lens['split']}\n"
        f"    assert t.runlen.len() == {lens['runlen']}\n"]
    lines += spots("t.nrgres_gain4", (0, 1, 42, 84),
                   exp["gain4_spots"])
    lines += spots("t.nrgres_gain2", (0, 1, 71),
                   exp["gain2_spots"])
    lines += spots("t.nrgres_shape2", (0, 1, 22),
                   exp["shape2_spots"])
    lines += spots("t.nrgres_shape4", (0, 1, 98),
                   exp["shape4_spots"])
    lines.append(
        f"    let off = {P}.smpl_cc_fcbg_offset("
        f"t.clone(), 2, 3, 85)\n"
        f"    assert off.len() == 92\n")
    lines += spots("off", (0, 17, 34, 51, 68, 85),
                   exp["fcbg_offset_window"])
    for name, call, values in [
            ("row_m1", f"{P}.smpl_cc_acbgain_row(t.clone(), -1)",
             exp["acbgain_row_m1"]),
            ("row_15", f"{P}.smpl_cc_acbgain_row(t.clone(), 15)",
             exp["acbgain_row_15"]),
            ("row_lr", f"{P}.smpl_cc_acbgain_row_lr(t.clone(), 0)",
             exp["acbgain_row_lr_0"])]:
        lines.append(f"    let {name} = {call}\n")
        lines += spots(name, (0, 4, 8, 12, 16), values)
    for k, gi in enumerate((0, 7, 15)):
        lines.append(
            f"    let whr = {P}.smpl_cc_acbgain_weights("
            f"t.clone(), {gi})\n"
            f"    assert whr[0] == {exp['weights_hr'][k][0]}\n"
            f"    assert whr[1] == {exp['weights_hr'][k][1]}\n"
            f"    let wlr = {P}.smpl_cc_acbgain_weights_lr("
            f"t.clone(), {gi})\n"
            f"    assert wlr[0] == {exp['weights_lr'][k][0]}\n"
            f"    assert wlr[1] == {exp['weights_lr'][k][1]}\n")
    lines += spots("t.fcbgains_v", (0, 1, 34),
                   exp["fcbg_v_spots"])
    for name, prev, values in [
            ("vd0", 0, exp["fcbg_v_delta_0"]),
            ("vd33", 33, exp["fcbg_v_delta_33"])]:
        lines.append(
            f"    let {name} = {P}.smpl_cc_fcbgain_v_delta("
            f"t.clone(), {prev})\n")
        lines += spots(name, (0, 7, 14, 21, 28), values)
    for cfg in range(3):
        lines.append(
            f"    assert {P}.smpl_cc_nrg_step(t.clone(), {cfg})"
            f" == {exp['nrg_step'][cfg]}\n")
    for k, i in enumerate((0, 100, 399, 900)):
        lines.append(
            f"    assert {P}.smpl_cc_gain_recon("
            f"t.clone(), true, {i})"
            f" == {exp['gain_recon_p4'][k]}\n")
    for k, i in enumerate((0, 100, 399)):
        lines.append(
            f"    assert {P}.smpl_cc_gain_recon("
            f"t.clone(), false, {i})"
            f" == {exp['gain_recon_np4'][k]}\n")
    for idx in range(3):
        lines.append(
            f"    let pulse = {P}.smpl_cc_n_pulse_count("
            f"t.clone(), {idx})\n"
            f"    assert pulse.len()"
            f" == {exp['pulse_lens'][idx]}\n"
            f"    assert pulse[1]"
            f" == {exp['pulse_spots'][idx][0]}\n"
            f"    assert pulse[pulse.len() - 1]"
            f" == {exp['pulse_spots'][idx][1]}\n")
    for k, total in enumerate((1, 40, 80, 81, 159, 160)):
        lines.append(
            f"    assert {P}.smpl_cc_split_cmf("
            f"t.clone(), {total}).len()"
            f" == {exp['split_lens'][k]}\n")
    lines.append(
        f"    let split80 = {P}.smpl_cc_split_cmf(t.clone(), 80)\n")
    lines += spots("split80", (0, 1, 40, 81),
                   exp["split_spots"])
    for k, i in enumerate((0, 9, 19)):
        lines.append(
            f"    assert t.runlen[{i}].max_samples"
            f" == {exp['runlen_max'][k]}\n")
    lines.append(
        f"    let bucket = {P}.smpl_cc_runlen(t.clone(), 20)\n"
        f"    let rl = {P}.smpl_cc_runlen_cmf(bucket, 40)\n"
        f"    assert rl.len() == 161\n")
    lines += spots("rl", (0, 1, 80, 160), exp["runlen_spots"])
    lines.append(
        f"    let small = {P}.smpl_cc_runlen_cmf("
        f"{P}.smpl_cc_runlen(t, 1), 1)\n"
        f"    assert small.len() == {len(exp['runlen_small'])}\n")
    lines += spots("small", range(len(exp["runlen_small"])),
                   exp["runlen_small"])
    return lines


def gen(case: dict) -> str:
    kind = case["kind"]
    lines = []
    if kind == "constants11q":
        lines.append(
            f"    assert {P}.SMPL_MAX_PULSES_PER_SF == 40\n"
            f"    assert {P}.SMPL_RUNLENGTH_STEP == 8\n"
            f"    assert {P}.SMPL_NUM_RUNLEN_CMFS == 20\n"
            f"    assert {P}.SMPL_SPLIT_NUM_TABLES == 159\n")
    elif kind == "primitives":
        for fn, ins, outs in [
                ("smpl_lin2log", case["lin2log_in"],
                 case["lin2log_out"]),
                ("smpl_log2lin", case["log2lin_in"],
                 case["log2lin_out"]),
                ("smpl_sigm_q15", case["sigm_in"],
                 case["sigm_out"]),
                ("smpl_stirling", case["stirling_in"],
                 case["stirling_out"])]:
            for x, want in zip(ins, outs):
                lines.append(
                    f"    assert {P}.{fn}({x}) == {want}\n")
        for (k, n), want in zip(case["prob_in"],
                                case["prob_out"]):
            lines.append(
                f"    assert {P}.smpl_prob_split_fast({k}, {n})"
                f" == {want}\n")
    elif kind == "pdf_cmf":
        lines.append(
            f"    let cmf = {P}.smpl_pdf_to_cmf("
            f"{arr(case['pdf'])})\n"
            f"    assert cmf.len() == {len(case['expected'])}\n")
        lines += spots("cmf", range(len(case["expected"])),
                       case["expected"])
    elif kind == "real_cc_build":
        lines.append(real_tables_expr(case))
        lines += build_asserts(case["expected"])
    elif kind == "synthetic_cc_build":
        lines.append(
            f"    let t = synthetic_tables({case['seed']})\n")
        lines += build_asserts(case["expected"])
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
        (contract / "fixtures" / "voip11q.json").read_text())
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
        name = f"sealed_11q_tests_{start // chunk}.blood"
        prelude = PRELUDE.replace(
            "namespace parcel11_voip.sealed11q",
            f"namespace parcel11_voip.sealed11q{start // chunk}")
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
    print(f"sealed parcel11 11q: {len(cases)} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
