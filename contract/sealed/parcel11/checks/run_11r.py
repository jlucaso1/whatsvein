#!/usr/bin/env python3
"""Sealed-check runner for parcel 11 slice 11r.

Generates one Blood harness with exactly one test per appended
check in the sealed fixture, executing the candidate in the
verifier overlay, then runs `blood test` on it. The real LSF
seed fields ride in the fixture and are pushed in chunks;
float checks use a 1e-9 absolute-plus-relative tolerance
because the oracle is f32 and the candidate and model are f64.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

P = "parcel11_voip"

PRELUDE = f"""namespace {P}.sealed11r

priv fn approx(got: f64, expected: f64) -> bool {{
    std.f64.abs(got - expected)
        <= 0.000000001 + 0.000000001 * std.f64.abs(expected)
}}

priv fn seed_bytes(seed: u64, n: u64) -> Vec<u8> {{
    let out: Vec<u8> = []
    let s = seed
    for _i in 0..n {{
        s = (s * 1664525 + 1013904223) & 4294967295
        out.push(((s >> 16) & 255).to_u8())
    }}
    out
}}

priv fn seed_u64s(seed: u64, n: u64) -> Vec<u64> {{
    let out: Vec<u64> = []
    for b in seed_bytes(seed, n) {{
        out.push(b.to_u64() * 257)
    }}
    out
}}

priv fn synthetic_seed() -> {P}.SmplLsfSeed {{
    let mean: Vec<f64> = []
    for i in 0..32 {{
        mean.push(0.05 + i.to_f64() * 0.09)
    }}
    let min_dist: Vec<f64> = []
    for _i in 0..34 {{
        min_dist.push(0.01)
    }}
    let cmf: Vec<u64> = []
    for i in 0..34 {{
        cmf.push((i % 17) * 1900)
    }}
    let cmf_cond: Vec<u64> = []
    for i in 0..36 {{
        cmf_cond.push((i % 18) * 1800)
    }}
    let min_qi: Vec<u8> = []
    let max_qi: Vec<u8> = []
    for _i in 0..1088 {{
        min_qi.push(254)
        max_qi.push(3)
    }}
    {P}.SmplLsfSeed {{
        rot_8: seed_bytes(7, 8192),
        rot_cond_8: seed_bytes(11, 1024),
        st2_all_qlvls_8: seed_bytes(13, 9593),
        st2_all_qlvl_dcmfs: seed_bytes(17, 9593),
        st2_min_qi: min_qi,
        st2_max_qi: max_qi,
        cb_16: seed_u64s(19, 512),
        cinv_16: seed_u64s(23, 272),
        cmf: cmf,
        cmf_cond: cmf_cond,
        lsf_sel: [0, 1000, 2000, 0, 1000, 2000,
            0, 1000, 2000],
        lsf_extra: [0, 16000, 32767],
        mean: mean,
        min_dist: min_dist,
        reg_cond: [0.5, 0.25],
        qstep: [0.1, 0.2, 0.15, 0.25],
    }}
}}

"""


def chunked_fn(name: str, values, elem: str) -> str:
    lines = [f"priv fn {name}() -> Vec<{elem}> {{\n"
             f"    let out: Vec<{elem}> = []\n"]
    for start in range(0, len(values), 512):
        chunk = ", ".join(repr(v) + elem
                          for v in values[start:start + 512])
        lines.append(f"    for v in [{chunk}] {{\n"
                     "        out.push(v)\n    }\n")
    lines.append("    out\n}\n\n")
    return "".join(lines)


def real_seed_prelude(seed: dict) -> str:
    parts = []
    kinds = {
        "rot_8": "u8", "rot_cond_8": "u8",
        "st2_all_qlvls_8": "u8", "st2_all_qlvl_dcmfs": "u8",
        "st2_min_qi": "u8", "st2_max_qi": "u8",
        "cb_16": "u64", "cinv_16": "u64", "cmf": "u64",
        "cmf_cond": "u64", "lsf_sel": "u64",
        "lsf_extra": "u64", "mean": "f64", "min_dist": "f64",
        "reg_cond": "f64", "qstep": "f64",
    }
    for key, elem in kinds.items():
        parts.append(chunked_fn(f"real_{key}", seed[key], elem))
    fields = "".join(f"        {key}: real_{key}(),\n"
                     for key in kinds)
    parts.append(
        f"priv fn real_seed() -> {P}.SmplLsfSeed {{\n"
        f"    {P}.SmplLsfSeed {{\n{fields}    }}\n}}\n\n")
    return "".join(parts)


def approx_assert(expr: str, value) -> str:
    return f"    assert approx({expr}, {value!r})\n"


def build_asserts(exp: dict, part: str) -> list:
    lines = []
    if part in ("st1", "all"):
        lines.append(
            f"    assert built.cb.st1.len() == 2\n"
            f"    assert built.cb.st1[1].cbhalf.len() == 16\n")
        for expr, value in [
                ("built.cb.st1[1].cbhalf[0][0]",
                 exp["cbhalf_spots"][0]),
                ("built.cb.st1[1].cbhalf[15][15]",
                 exp["cbhalf_spots"][1]),
                ("built.cb.st1[0].cbhalf[3][7]",
                 exp["cbhalf_spots"][2]),
                ("built.cb.st1[1].c_inv[0][0]",
                 exp["c_inv_spots"][0]),
                ("built.cb.st1[1].c_inv[15][15]",
                 exp["c_inv_spots"][1]),
                ("built.cb.st1[0].c_inv[5][2]",
                 exp["c_inv_spots"][2]),
                ("built.cb.st1[1].we[0][0][0]", exp["we_spot"]),
                ("built.cb.st1[1].wie[0][0][0]", exp["wie_spot"]),
                ("built.cb.st1[1].bits[0]", exp["bits_spots"][0]),
                ("built.cb.st1[0].bits[15]", exp["bits_spots"][1]),
                ("built.cb.st1[1].bits_cond[16]",
                 exp["bits_cond_spot"]),
                ("built.cb.st1[1].rotcond[1][15][15]",
                 exp["rotcond_spot"]),
                ("built.cb.st1[1].cb_cinv[0][0]",
                 exp["cb_cinv_spot"])]:
            lines.append(approx_assert(expr, value))
    if part in ("st2", "all"):
        lines.append(
            f"    assert built.consumed[0]"
            f" == {exp['consumed'][0]}\n"
            f"    assert built.consumed[1]"
            f" == {exp['consumed'][1]}\n"
            f"    assert built.consumed[2]"
            f" == {exp['consumed'][2]}\n"
            f"    assert built.cb.st2[1][0][0].num_qlvls[0]"
            f" == {exp['num_qlvls_spots'][0]}\n"
            f"    assert built.cb.st2[0][1][16].num_qlvls[15]"
            f" == {exp['num_qlvls_spots'][1]}\n")
        for expr, value in [
                ("built.cb.st2[1][0][0].qlvls[0][0]",
                 exp["qlvls_spots"][0]),
                ("built.cb.st2[1][0][0].num_bits[0][0]",
                 exp["num_bits_spot"])]:
            lines.append(approx_assert(expr, value))
        lines.append(
            f"    let qrow = built.cb.st2[1][0][0].qlvls[0]\n")
        lines.append(approx_assert(
            "qrow[qrow.len() - 1]", exp["qlvls_spots"][1]))
    if part in ("synth", "all"):
        lines.append(
            f"    assert built.synth.valtables[1][0][0][0].len()"
            f" == {exp['valtables_len']}\n"
            f"    assert built.synth.grid16_matrices[0][0].len()"
            f" == {exp['grid16_matrix_len']}\n")
        for expr, value in [
                ("built.synth.centroids[1][0][0]",
                 exp["centroid_spot"]),
                ("built.synth.matrices[1][0][0][0]",
                 exp["matrix_spot"]),
                ("built.synth.min_spacing[0][0]",
                 exp["min_spacing_spots"][0]),
                ("built.synth.min_spacing[1][16]",
                 exp["min_spacing_spots"][1]),
                ("built.synth.grid16_w[0][0]",
                 exp["grid16_w_spots"][0]),
                ("built.synth.grid16_w[1][15]",
                 exp["grid16_w_spots"][1]),
                ("built.synth.grid16_alpha[0]",
                 exp["grid16_alpha"][0]),
                ("built.synth.grid16_alpha[1]",
                 exp["grid16_alpha"][1]),
                ("built.synth.grid16_matrices[1][1][255]",
                 exp["grid16_matrix_spot"])]:
            lines.append(approx_assert(expr, value))
    if part in ("tables", "all"):
        for k, v in enumerate(exp["stage2_row"]):
            lines.append(
                f"    assert built.tables.lsf_stage2[1][0][0][0]"
                f"[{k}] == {v}\n")
        for k, v in enumerate(exp["stage2_last"]):
            lines.append(
                f"    assert built.tables.lsf_stage2[0][1][16]"
                f"[15][{k}] == {v}\n")
        for i in range(3):
            for j in range(3):
                lines.append(
                    f"    assert built.tables.lsf_sel[{i}][{j}]"
                    f" == {exp['lsf_sel'][i][j]}\n")
        for k, v in enumerate(exp["lsf_extra"]):
            lines.append(
                f"    assert built.tables.lsf_extra[{k}] == {v}\n")
        lines.append(
            f"    assert built.tables.match1[17]"
            f" == {exp['match_spots'][0]}\n"
            f"    assert built.tables.match0[16]"
            f" == {exp['match_spots'][1]}\n"
            f"    assert built.cb.min_qi[1][1][16][15]"
            f" == {exp['min_qi_spot']}\n"
            f"    assert built.cb.max_qi[1][1][16][15]"
            f" == {exp['max_qi_spot']}\n")
        for expr, value in [
                ("built.cb.mean_v[0]", exp["mean_spots"][0]),
                ("built.cb.mean_uv[15]", exp["mean_spots"][1]),
                ("built.cb.qstep[0][0]", exp["qstep"][0][0]),
                ("built.cb.qstep[1][1]", exp["qstep"][1][1])]:
            lines.append(approx_assert(expr, value))
    return lines


def gen(case: dict) -> str:
    kind = case["kind"]
    lines = []
    if kind == "constants11r":
        lines.append(
            f"    assert {P}.SMPL_LSF_ORDER == 16\n"
            f"    assert {P}.SMPL_LSF_CENTROIDS == 16\n"
            f"    assert {P}.SMPL_LSF_ST2_LEN == 9593\n")
    elif kind == "primitives11r":
        ins = ", ".join(repr(v) for v in case["laroia_in"])
        lines.append(
            f"    let w = {P}.smpl_lsf_laroia([{ins}])\n"
            f"    assert w.len() == 16\n")
        for k, v in enumerate(case["laroia_out"]):
            lines.append(approx_assert(f"w[{k}]", v))
        ins = ", ".join(str(v) for v in case["bits_in"])
        lines.append(
            f"    let bits = {P}.smpl_lsf_cmf_to_bits([{ins}])\n")
        for k, v in enumerate(case["bits_out"]):
            lines.append(approx_assert(f"bits[{k}]", v))
    elif kind == "real_lsf_build":
        lines.append(
            f"    let built = {P}.smpl_lsf_seed_build"
            f"(real_seed())\n")
        lines += build_asserts(case["expected"], case["part"])
    elif kind == "synthetic_lsf_build":
        lines.append(
            f"    let built = {P}.smpl_lsf_seed_build"
            f"(synthetic_seed())\n")
        lines += build_asserts(case["expected"], "all")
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
        (contract / "fixtures" / "voip11r.json").read_text())
    cases = fixture["cases"]
    real_seed = next(c["seed"] for c in cases
                     if c["kind"] == "real_lsf_build")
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
        name = f"sealed_11r_tests_{start // chunk}.blood"
        prelude = (PRELUDE + real_seed_prelude(real_seed)).replace(
            "namespace parcel11_voip.sealed11r",
            f"namespace parcel11_voip.sealed11r{start // chunk}")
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
    print(f"sealed parcel11 11r: {len(cases)} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
