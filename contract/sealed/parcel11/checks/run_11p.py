#!/usr/bin/env python3
"""Sealed-check runner for parcel 11 slice 11p.

Generates one Blood harness with exactly one test per appended
check in the sealed fixture, executing the candidate in the
verifier overlay, then runs `blood test` on it. The real pitch
seed fields ride in the fixture; synthetic seeds regenerate
from the same LCG the seal script used.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

P = "parcel11_voip"

PRELUDE = f"""namespace {P}.sealed11p

priv fn seed_bytes(seed: u64, n: u64) -> Vec<u8> {{
    let out: Vec<u8> = []
    let s = seed
    for _i in 0..n {{
        s = (s * 1664525 + 1013904223) & 4294967295
        out.push(((s >> 16) & 255).to_u8())
    }}
    out
}}

priv fn synthetic_seed(
    seed: u64, ix_wide: bool) -> {P}.SmplPitchSeed {{
    let ix: Vec<u8> = []
    for i in 0..187 {{
        ix.push(if ix_wide {{ 255 }} else {{ (i % 217).to_u8() }})
        ix.push(0)
    }}
    {P}.SmplPitchSeed {{
        blocksegs_bitstream: seed_bytes(seed, 676),
        blocksegs2idx: seed_bytes(seed + 4, 217),
        blocksegs_ix: ix,
        firstblock_range: seed_bytes(seed + 6, 18),
        blockseg_idx_dcmf: seed_bytes(seed + 10, 217),
        delta_lag_dcmfs: seed_bytes(seed + 12, 957),
        block_transition_dcmf: seed_bytes(seed + 16, 81),
    }}
}}

"""


def real_seed_expr(seed: dict) -> str:
    fields = []
    for key in ("blocksegs_bitstream", "blocksegs2idx",
                "blocksegs_ix", "firstblock_range",
                "blockseg_idx_dcmf", "delta_lag_dcmfs",
                "block_transition_dcmf"):
        values = ", ".join(str(v) for v in seed[key])
        fields.append(f"        {key}: [{values}],\n")
    return (f"    let seed = {P}.SmplPitchSeed {{\n"
            + "".join(fields) + "    }\n")


def vec_asserts(expr: str, values) -> list:
    return [f"    assert {expr}[{k}] == {v}\n"
            for k, v in enumerate(values)]


def seg_asserts(expr: str, seg: dict) -> list:
    lines = [f"    assert {expr}.nblocks == {seg['nblocks']}\n"]
    lines += vec_asserts(f"{expr}.blocks", seg["blocks"])
    lines += vec_asserts(f"{expr}.seglens", seg["seglens"])
    return lines


def track_asserts(expr: str, track: dict) -> list:
    lines = vec_asserts(f"{expr}.track", track["track"])
    lines.append(
        f"    assert {expr}.meanblock == {track['meanblock']!r}\n"
        f"    assert {expr}.trackdeltas"
        f" == {track['trackdeltas']!r}\n")
    return lines


def build_asserts(exp: dict) -> list:
    lines = [
        f"    assert t.blocksegs.len()"
        f" == {exp['blocksegs_len']}\n"
        f"    assert t.blocktracks.len()"
        f" == {exp['blocktracks_len']}\n"
        f"    assert {P}.smpl_pitch_tables_checksum(t.clone())"
        f" == {exp['checksum']}\n"
        f"    assert t.blockseg_idx_cmf.len()"
        f" == {exp['cmf_len']}\n"]
    lines += seg_asserts("t.blocksegs[0]", exp["seg0"])
    lines += seg_asserts("t.blocksegs[216]", exp["seg216"])
    lines += track_asserts("t.blocktracks[0]", exp["track0"])
    lines += track_asserts("t.blocktracks[186]", exp["track186"])
    for k, i in enumerate((0, 1, 100, 217)):
        lines.append(
            f"    assert t.blockseg_idx_cmf[{i}]"
            f" == {exp['cmf_spots'][k]}\n")
    for k, v in enumerate(exp["delta_lens"]):
        lines.append(
            f"    assert t.delta_lag_cmfs[{k}].len() == {v}\n")
    lines.append(
        f"    assert t.delta_lag_cmfs[2][319]"
        f" == {exp['delta_spot']}\n")
    for k, v in enumerate(exp["trans_lens"]):
        lines.append(
            f"    assert t.block_transition_cmf[{k}].len()"
            f" == {v}\n")
    lines.append(
        f"    assert t.block_transition_cmf[8][9]"
        f" == {exp['trans_spot']}\n")
    lines += vec_asserts("t.blocksegs_ix[0]",
                         exp["ix_spots"][0])
    lines += vec_asserts("t.blocksegs_ix[186]",
                         exp["ix_spots"][1])
    lines += vec_asserts("t.firstblock_range[0]",
                         exp["range_spots"][0])
    lines += vec_asserts("t.firstblock_range[8]",
                         exp["range_spots"][1])
    lines.append(
        f"    assert t.blocksegs2idx[0]"
        f" == {exp['idx_spots'][0]}\n"
        f"    assert t.blocksegs2idx[216]"
        f" == {exp['idx_spots'][1]}\n")
    return lines


def gen(case: dict, real_seed: dict) -> str:
    kind = case["kind"]
    exp = case.get("expected", {})
    lines = []
    if kind == "constants11p":
        lines.append(
            f"    assert {P}.SMPL_NUM_BLOCKSEGS == 217\n"
            f"    assert {P}.SMPL_NUM_BLOCKTRACKS == 187\n"
            f"    assert {P}.SMPL_PITCH_NUM_BLOCKS == 9\n"
            f"    assert {P}.SMPL_NUM_CONTOURS == 217\n"
            f"    assert {P}.SMPL_PCFG"
            f" == {P}.SMPL_G_CLK + 22276\n")
    elif kind == "real_seed_build":
        lines.append(real_seed_expr(real_seed))
        lines.append(
            f"    let t = {P}.smpl_pitch_seed_build(seed)\n")
        lines += build_asserts(exp)
    elif kind == "synthetic_build":
        wide = "true" if case["ix_wide"] else "false"
        lines.append(
            f"    let t = {P}.smpl_pitch_seed_build("
            f"synthetic_seed({case['seed']}, {wide}))\n")
        lines += build_asserts(exp)
    elif kind == "real_seed_window":
        lines.append(real_seed_expr(real_seed))
        lines.append(
            f"    let w = {P}.smpl_pitch_seed_contour_window"
            f"(seed)\n"
            f"    assert w.records_lags.len()"
            f" == {exp['records_len']}\n")
        lines += vec_asserts("w.records_lags[0]", exp["lags0"])
        lines += vec_asserts("w.records_seglens[0]",
                             exp["seglens0"])
        lines += vec_asserts("w.records_lags[216]",
                             exp["lags216"])
        lines.append(
            f"    assert w.contour_map[0].to_i64()"
            f" == {exp['map_spots'][0]}\n"
            f"    assert w.contour_map[216].to_i64()"
            f" == {exp['map_spots'][1]}\n")
        for k, i in enumerate((0, 1, 100, 217)):
            lines.append(
                f"    assert w.lag_cdf[{i}]"
                f" == {exp['lag_cdf_spots'][k]}\n")
        for k, v in enumerate(exp["frac_lens"]):
            lines.append(
                f"    assert w.frac_cmfs[{k}].len() == {v}\n")
        lines.append(
            f"    assert w.frac_cmfs[1][319]"
            f" == {exp['frac_spot']}\n")
        for k, v in enumerate(exp["delta_lens"]):
            lines.append(
                f"    assert w.delta_cmfs[{k}].len() == {v}\n")
        lines.append(
            f"    assert w.delta_cmfs[8][9]"
            f" == {exp['delta_spot']}\n")
    elif kind in ("real_seed_mem", "synthetic_mem"):
        if kind == "real_seed_mem":
            lines.append(real_seed_expr(real_seed))
            lines.append(
                f"    let mem = {P}.smpl_build_mem(seed)\n")
        else:
            lines.append(
                f"    let mem = {P}.smpl_build_mem("
                f"synthetic_seed({case['seed']}, false))\n")
        lines.append(
            f"    assert mem.regions.len()"
            f" == {len(exp['regions'])}\n")
        for k, (base, length) in enumerate(exp["regions"]):
            lines.append(
                f"    assert mem.regions[{k}].base == {base}\n"
                f"    assert mem.regions[{k}].data.len()"
                f" == {length}\n")
        if kind == "synthetic_mem":
            lines.append(
                f"    assert {P}.smpl_mem_u32(mem.clone(),"
                f" {P}.SMPL_PCFG + 22240)"
                f" == {exp['hdr_num']}\n"
                f"    assert {P}.smpl_mem_u8(mem.clone(),"
                f" {P}.SMPL_DELTA_BOUNDS_ADDR + 18)"
                f" == {exp['bounds_pad'][0]}\n"
                f"    assert {P}.smpl_mem_u8(mem,"
                f" {P}.SMPL_DELTA_BOUNDS_ADDR + 19)"
                f" == {exp['bounds_pad'][1]}\n")
        else:
            lines.append(
                f"    assert mem.g_cc == {exp['g_cc']}\n"
                f"    assert mem.g_nrg == {exp['g_nrg']}\n"
                f"    assert mem.g_pitch == {exp['g_pitch']}\n"
                f"    assert mem.g_clk == {exp['g_clk']}\n")
            for k, off in enumerate(
                    (22240, 22244, 22248, 22252, 22256,
                     22260, 22264, 22268)):
                lines.append(
                    f"    assert {P}.smpl_mem_u32(mem.clone(),"
                    f" {P}.SMPL_PCFG + {off})"
                    f" == {exp['hdr'][k]}\n")
            lines.append(
                f"    assert {P}.smpl_mem_u32(mem.clone(),"
                f" {P}.SMPL_PCFG + 7480 + 217 * 68)"
                f" == {exp['gap187']}\n"
                f"    assert {P}.smpl_mem_i32(mem.clone(),"
                f" {P}.SMPL_PCFG + 7480)"
                f" == {exp['rec0_lag0']}\n"
                f"    assert {P}.smpl_mem_i32(mem.clone(),"
                f" {P}.SMPL_PCFG + 7480 + 32)"
                f" == {exp['rec0_seglen0']}\n"
                f"    assert {P}.smpl_mem_i32(mem.clone(),"
                f" {P}.SMPL_PCFG + 7480 + 64)"
                f" == {exp['rec0_count']}\n"
                f"    let cdf = {P}.smpl_mem_cdf_at("
                f"mem.clone(), {P}.SMPL_HDR_LAG_CDF, 218)\n")
            for k, i in enumerate((0, 73, 146, 219 - 1)):
                if k < len(exp["lag_cdf"]):
                    lines.append(
                        f"    assert cdf[{i}]"
                        f" == {exp['lag_cdf'][k]}\n")
            lines.append(
                f"    assert {P}.smpl_mem_u16(mem.clone(),"
                f" {P}.SMPL_HDR_FRAC_BASE + 640)"
                f" == {exp['frac_spot']}\n"
                f"    assert {P}.smpl_mem_u16(mem.clone(),"
                f" {P}.SMPL_HDR_DELTA_CDF + 178)"
                f" == {exp['delta_spot']}\n"
                f"    assert {P}.smpl_mem_u8(mem.clone(),"
                f" {P}.SMPL_HDR_CONTOUR_MAP)"
                f" == {exp['map_spots'][0]}\n"
                f"    assert {P}.smpl_mem_u8(mem.clone(),"
                f" {P}.SMPL_HDR_CONTOUR_MAP + 216)"
                f" == {exp['map_spots'][1]}\n")
            for k in range(5):
                lines.append(
                    f"    assert {P}.smpl_mem_u8(mem.clone(),"
                    f" {P}.SMPL_DELTA_BOUNDS_ADDR + {k if k < 2 else (17, 18, 19)[k - 2]})"
                    f" == {exp['bounds'][k]}\n")
            lines.append(
                f"    assert {P}.smpl_mem_u8(mem.clone(), 0)"
                f" == {exp['outside'][0]}\n"
                f"    assert {P}.smpl_mem_u16(mem.clone(), 4096)"
                f" == {exp['outside'][1]}\n"
                f"    assert {P}.smpl_mem_u32(mem.clone(),"
                f" 4294967280) == {exp['outside'][2]}\n"
                f"    assert {P}.smpl_mem_i16(mem.clone(), 0)"
                f" == {exp['outside'][3]}\n"
                f"    assert {P}.smpl_mem_i32(mem.clone(), 0)"
                f" == {exp['outside'][4]}\n"
                f"    let raw = {P}.smpl_mem_cdf_bytes("
                f"mem.clone(), {P}.SMPL_HDR_LAG_CDF, 218)\n"
                f"    assert raw.present\n"
                f"    assert raw.data.len()"
                f" == {exp['cdf_bytes_len']}\n"
                f"    assert !{P}.smpl_mem_cdf_bytes("
                f"mem.clone(), 0, 4).present\n"
                f"    assert !{P}.smpl_mem_cdf_bytes(mem,"
                f" {P}.SMPL_HDR_LAG_CDF + 434, 2).present\n")
    elif kind == "dcmf":
        values = ", ".join(str(v) for v in case["dcmf"])
        lines.append(
            f"    let cmf = {P}.smpl_dcmf_to_cmf([{values}])\n"
            f"    assert cmf.len() == {len(exp)}\n")
        lines += vec_asserts("cmf", exp)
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
        (contract / "fixtures" / "voip11p.json").read_text())
    cases = fixture["cases"]
    real_seed = next(c["seed"] for c in cases
                     if c["kind"] == "real_seed_build")
    parts = []
    for case in cases:
        parts.append(
            f'test "{case["id"]} {case["kind"]}" {{\n'
            f"{gen(case, real_seed)}}}\n")
    env = dict(os.environ)
    env["BLOOD_NO_VERDICT_CACHE"] = "1"
    env["NO_COLOR"] = "1"
    chunk = 68
    total_passed = 0
    for start in range(0, len(cases), chunk):
        name = f"sealed_11p_tests_{start // chunk}.blood"
        prelude = PRELUDE.replace(
            "namespace parcel11_voip.sealed11p",
            f"namespace parcel11_voip.sealed11p{start // chunk}")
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
    print(f"sealed parcel11 11p: {len(cases)} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
