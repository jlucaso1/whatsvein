#!/usr/bin/env python3
"""Sealed-check runner for parcel 11 slice 11u.

Generates one Blood harness with exactly one test per
appended check in the sealed fixture, executing the
candidate in the verifier overlay, then runs `blood test`
on it. Synthetic tables, signal and spectrum regenerate
from the same formulas the seal script used; the real
pitch seed fields ride in the fixture. Float checks use
the named tolerance PITCH_ENC_TOL (1e-9); lag indices and
wire bytes are exact. Until integration assigns the
prefix, fixture ids are provisional (P11-11u-NN); the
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

PRELUDE = f"""namespace {P}.sealed11u

priv fn close(a: f64, b: f64) -> bool {{
    std.f64.abs(a - b) <= {TOL}
}}

priv fn synthetic_tables() -> {P}.SmplPitchSeedTables {{
    let blocksegs: Vec<{P}.SmplBlockSeg> = []
    for s in 0..36 {{
        let b = (s % 7).to_i64()
        if s % 4 == 0 {{
            blocksegs.push({P}.SmplBlockSeg {{
                nblocks: 1, blocks: [b], seglens: [8],
            }})
        }} else if s % 4 == 1 {{
            blocksegs.push({P}.SmplBlockSeg {{
                nblocks: 2, blocks: [b, b + 1],
                seglens: [4, 4],
            }})
        }} else if s % 4 == 2 {{
            blocksegs.push({P}.SmplBlockSeg {{
                nblocks: 4, blocks: [b, b + 1, b + 2, b + 2],
                seglens: [2, 2, 2, 2],
            }})
        }} else {{
            blocksegs.push({P}.SmplBlockSeg {{
                nblocks: 8,
                blocks: [b, b, b + 1, b + 1,
                    b + 2, b + 2, b + 2, b + 2],
                seglens: [1, 1, 1, 1, 1, 1, 1, 1],
            }})
        }}
    }}
    let blocktracks: Vec<{P}.SmplBlockTrack> = []
    let blocksegs_ix: Vec<Vec<i64>> = []
    for t in 0..24 {{
        let track: Vec<i64> = []
        for sf in 0..8 {{
            track.push(((t + sf) % 9).to_i64())
        }}
        blocktracks.push({P}.SmplBlockTrack {{
            track: track,
            meanblock: (t % 9).to_f64() + 3.5,
            trackdeltas: (t % 5).to_f64() * 0.5,
        }})
        blocksegs_ix.push([((t % 18) * 2).to_i64(), 2])
    }}
    let blocksegs2idx: Vec<i64> = []
    for s in 0..36 {{
        blocksegs2idx.push(s.to_i64() + 1)
    }}
    let blockseg_idx_cmf: Vec<u64> = []
    for i in 0..37 {{
        blockseg_idx_cmf.push(i * 100)
    }}
    let delta_lag_cmfs: Vec<Vec<u64>> = []
    for mode in 0..3 {{
        let row: Vec<u64> = []
        for i in 0..320 {{
            row.push(i * (10 + mode))
        }}
        delta_lag_cmfs.push(row)
    }}
    let firstblock_range: Vec<Vec<i64>> = []
    let block_transition_cmf: Vec<Vec<u64>> = []
    for b in 0..9 {{
        firstblock_range.push([0, 35])
        let row: Vec<u64> = []
        for i in 0..10 {{
            row.push(i * 100 + b)
        }}
        block_transition_cmf.push(row)
    }}
    {P}.SmplPitchSeedTables {{
        blocksegs: blocksegs,
        blocktracks: blocktracks,
        blocksegs2idx: blocksegs2idx,
        blockseg_idx_cmf: blockseg_idx_cmf,
        delta_lag_cmfs: delta_lag_cmfs,
        blocksegs_ix: blocksegs_ix,
        firstblock_range: firstblock_range,
        block_transition_cmf: block_transition_cmf,
    }}
}}

priv fn signal(period: u64) -> Vec<f64> {{
    let out: Vec<f64> = []
    for n in 0..659 {{
        let phase = n % period
        let a = ((phase * 29) % 89).to_i64() - 44
        let b = ((n * 13) % 31).to_i64() - 15
        out.push(a.to_f64() / 44.0
            + 0.3 * b.to_f64() / 15.0)
    }}
    out
}}

priv fn f2() -> Vec<f64> {{
    let out: Vec<f64> = []
    for i in 0..257 {{
        out.push(1.0 + ((i * 7) % 13).to_f64() / 10.0)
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

priv fn stage1_ds() -> Vec<f64> {{
    let stage1 = zeros(730)
    let hp = {P}.smpl_pitch_hp_filter(signal(80))
    for i in 0..659 {{
        stage1[7 + i] = hp[i]
    }}
    {P}.smpl_pitch_downsample(stage1, 666)
}}

"""


def arr(values) -> str:
    return "[" + ", ".join(repr(v) for v in values) + "]"


def real_tables_fn(seed: dict) -> str:
    fields = []
    for key in ("blocksegs_bitstream", "blocksegs2idx",
                "blocksegs_ix", "firstblock_range",
                "blockseg_idx_dcmf", "delta_lag_dcmfs",
                "block_transition_dcmf"):
        fields.append(f"        {key}: {arr(seed[key])},\n")
    return (f"priv fn real_tables() -> {P}.SmplPitchSeedTables {{\n"
            f"    {P}.smpl_pitch_seed_build({P}.SmplPitchSeed {{\n"
            + "".join(fields) + "    })\n}\n\n")


def close_asserts(expr, indices, values):
    return [f"    assert close({expr}[{i}], {v!r})\n"
            for i, v in zip(indices, values)]


def state_expr(state) -> str:
    if not state:
        return f"{P}.smpl_pitch_est_state_default()"
    return (f"{P}.SmplPitchEstState {{"
            f" prev_lag: {state['prev_lag']!r},"
            f" prev_pitch_corr: {state['prev_pitch_corr']!r},"
            f" prev_lagblk: {state['prev_lagblk']},"
            f" prev_lagidx: {state['prev_lagidx']} }}")


def pitch_asserts(case) -> list:
    exp = case["expected"]
    after = case["state_after"]
    lines = [
        f"    assert close(res.pitchcorr, "
        f"{exp['pitchcorr']!r})\n",
        f"    assert close(res.avg_lag, {exp['avg_lag']!r})\n",
        f"    assert close(res.harm_strength, "
        f"{exp['harm_strength']!r})\n",
        f"    assert res.blockseg_idx == "
        f"{exp['blockseg_idx']}\n",
        f"    assert res.lags.len() == 8\n",
        f"    assert res.laginds.len() == 8\n",
    ]
    lines += close_asserts("res.lags", range(8), exp["lags"])
    lines += [f"    assert res.laginds[{i}] == {v}\n"
              for i, v in enumerate(exp["laginds"])]
    lines += [
        f"    assert close(st.prev_lag, "
        f"{after['prev_lag']!r})\n",
        f"    assert close(st.prev_pitch_corr, "
        f"{after['prev_pitch_corr']!r})\n",
        f"    assert st.prev_lagblk == {after['prev_lagblk']}\n",
        f"    assert st.prev_lagidx == {after['prev_lagidx']}\n",
    ]
    return lines


def gen(case: dict) -> str:
    kind = case["kind"]
    lines = []
    if kind == "constants11u":
        lines.append(
            f"    assert {P}.SMPL_PITCH_FS_KHZ == 16\n"
            f"    assert {P}.SMPL_PITCH_MINPITCH_LEN == 32\n"
            f"    assert {P}.SMPL_PITCH_MAXPITCH_LEN == 320\n"
            f"    assert {P}.SMPL_PITCH_MINPITCH_STAGE1 == 10\n"
            f"    assert {P}.SMPL_PITCH_MAXPITCH_STAGE1 == 166\n"
            f"    assert {P}.SMPL_PITCH_MAX_LTP_BUF_LEN == 659\n"
            f"    assert {P}.SMPL_PITCH_F_LEN == 257\n"
            f"    assert {P}.SMPL_PITCH_NUMSTATES1 == 24\n"
            f"    assert close({P}.SMPL_PITCH_DELTAWGHT, "
            f"0.30000001192092896)\n"
            f"    assert close({P}.SMPL_PITCH_PREVWGHT, "
            f"0.699999988079071)\n")
    elif kind == "helpers":
        lines.append(
            f"    let hp = {P}.smpl_pitch_hp_filter(signal(80))\n"
            f"    assert hp.len() == 659\n")
        lines += close_asserts(
            "hp", (0, 1, 2, 100, 400, 658), case["hp_spots"])
        lines.append(
            f"    let ds = stage1_ds()\n"
            f"    assert ds.len() == {case['ds_len']}\n")
        lines += close_asserts(
            "ds", (0, 1, 50, 200, 325), case["ds_spots"])
        lines.append(
            f"    assert {P}.smpl_pitch_get_maxi("
            f"[0.5, 2.0, 2.0, 1.0]) == {case['maxi']}\n"
            f"    let k = {P}.smpl_pitch_get_maxi_k("
            f"[0.5, 2.0, 2.0, 1.0, -3.0], 4)\n")
        lines += [f"    assert k[{i}] == {v}\n"
                  for i, v in enumerate(case["maxi_k"])]
        for (a, b, c), v in zip(
                [(0, 1, 0), (7, 4, 8), (0, 8, 0), (8, 1, 0),
                 (0, 0, 0), (0, 1, 9)], case["slots"]):
            lines.append(
                f"    assert {P}.smpl_pitch_lagind_cache_slot"
                f"({a}, {b}, {c}) == {v}\n")
        lines.append(
            f"    assert {P}.smpl_pitch_sumdeltas("
            f"[1, 4, 2, 2, 9], 5) == {case['sumdeltas']}\n")
        for (fl, fh, ft), v in zip(
                [(0, 50, 100), (50, 50, 100), (10, 11, 32767),
                 (0, 1, 64)], case["ec_bits"]):
            lines.append(
                f"    assert close({P}.smpl_pitch_ec_encode_bits"
                f"({fl}, {fh}, {ft}), {v!r})\n")
    elif kind == "e1_c_e2":
        lines.append(
            f"    let ds = stage1_ds()\n"
            f"    let e1 = {P}.smpl_pitch_calc_e1_extended("
            f"ds.clone(), ds.len(), 8, 10, 166, 20)\n"
            f"    assert e1.len() == {case['e1_len']}\n")
        lines += close_asserts(
            "e1", (0, 1, 100, 296), case["e1_spots"])
        lines.append(
            f"    let cbuf = zeros(1256)\n"
            f"    let e2 = zeros(8)\n"
            f"    {P}.smpl_pitch_calc_c_e2(mut cbuf, mut e2, "
            f"ds, 326, 8)\n")
        lines += close_asserts(
            "cbuf", (0, 1, 156, 157, 700, 1255),
            case["c_spots"])
        lines += close_asserts("e2", range(8), case["e2"])
    elif kind == "upsamp":
        lines.append(
            "    let ebuf = zeros(688)\n"
            "    for i in 0..688 {\n"
            "        ebuf[i] = (((i * 37) % 101).to_i64() - 50)"
            ".to_f64() / 25.0\n"
            "    }\n"
            f"    let up_e = {P}.smpl_pitch_upsamp_e_fast("
            "mut ebuf, 2, 10, 157)\n"
            f"    assert up_e.minpitch == {case['e_minpitch']}\n"
            f"    assert up_e.numlags == {case['e_numlags']}\n")
        lines += close_asserts(
            "ebuf", (0, 1, 100, 311, 400, 623),
            case["e_spots"])
        lines.append(
            "    let cbuf = zeros(688)\n"
            "    for i in 0..688 {\n"
            "        cbuf[i] = (((i * 53) % 97).to_i64() - 48)"
            ".to_f64() / 24.0\n"
            "    }\n"
            f"    let up_c = {P}.smpl_pitch_upsamp_c_fast("
            "mut cbuf, 2, 10, 157)\n"
            f"    assert up_c.minpitch == {case['c_minpitch']}\n"
            f"    assert up_c.numlags == {case['c_numlags']}\n")
        lines += close_asserts(
            "cbuf", (0, 1, 100, 305, 400, 611),
            case["c_spots"])
        lines.append(
            "    let core = zeros(128)\n"
            "    for i in 0..128 {\n"
            "        core[i] = (((i * 29) % 61).to_i64() - 30)"
            ".to_f64() / 15.0\n"
            "    }\n"
            f"    {P}.smpl_pitch_upsamp_e_core("
            "mut core, 31, 63, 32)\n")
        lines += close_asserts(
            "core", (0, 1, 32, 62, 63), case["core_e_spots"])
        lines.append(
            "    let core_c = zeros(128)\n"
            "    for i in 0..128 {\n"
            "        core_c[i] = (((i * 31) % 59).to_i64() - 29)"
            ".to_f64() / 14.0\n"
            "    }\n"
            f"    {P}.smpl_pitch_upsamp_c_core("
            "mut core_c, 35, 71, 32)\n")
        lines += close_asserts(
            "core_c", (0, 8, 40, 70, 71),
            case["core_c_spots"])
    elif kind == "lags_bits":
        lines.append("    let tab = synthetic_tables()\n")
        for (bsx, pb, pi, mode), li, want in zip(
                case["calls"], case["call_laginds"],
                case["bits"]):
            lines.append(
                f"    assert close({P}.smpl_pitch_encode_lags_bits"
                f"(tab.clone(), {bsx}, {arr(li)}, {pb}, {pi}, "
                f"{mode}), {want!r})\n")
    elif kind == "lags_wire":
        lines.append("    let tab = synthetic_tables()\n")
        for w in case["wire"]:
            lines.append(
                f"    let enc = {P}.range_encoder_new(64)\n"
                f"    {P}.smpl_pitch_encode_lags_wire("
                f"tab.clone(), mut enc, {w['bsx']}, "
                f"{arr(w['laginds'])}, {w['prev_lagblk']}, "
                f"{w['prev_lagidx']}, {w['mode']})\n"
                f"    {P}.range_encoder_done(mut enc)\n"
                f"    assert {P}.range_encoder_err(enc.clone())"
                f" == {w['err']}\n"
                f"    assert {P}.range_encoder_consumed_len("
                f"enc.clone()) == {w['consumed']}\n"
                f"    let bytes = {P}.range_encoder_bytes(enc)\n")
            lines += [f"    assert bytes[{i}] == {v}\n"
                      for i, v in enumerate(w["bytes"])]
    elif kind == "predictor_bias_harm":
        lines.append(
            "    let tab = synthetic_tables()\n"
            f"    let pred = {P}.smpl_pitch_lags_predictor_after"
            f"(tab, 1, {arr(case['laginds'])})\n"
            f"    assert pred[0] == {case['predictor'][0]}\n"
            f"    assert pred[1] == {case['predictor'][1]}\n"
            f"    let st = {P}.SmplPitchEstState {{"
            " prev_lag: 80.0, prev_pitch_corr: 0.9,"
            " prev_lagblk: 1, prev_lagidx: 96 }\n")
        for lag, want in zip((80.0, 84.0, 120.0, 40.0),
                             case["bias"]):
            lines.append(
                f"    assert close({P}.smpl_pitch_prev_lag_bias"
                f"(st.clone(), {lag!r}, 0.7), {want!r})\n")
        lines.append(
            f"    let f2w = {P}.smpl_build_f2w(f2())\n"
            f"    let out1 = {P}.smpl_pitch_spectral_harm_cached"
            f"(80.0, f2w.clone(), zeros(50), true)\n"
            f"    assert close(out1.value, "
            f"{case['harm'][0]!r})\n"
            f"    let out2 = {P}.smpl_pitch_spectral_harm_cached"
            f"(80.0, f2w, out1.cache.clone(), false)\n"
            f"    assert close(out2.value, "
            f"{case['harm'][1]!r})\n")
        lines += close_asserts(
            "out2.cache", (0, 10, 20, 49),
            case["harm_cache_spots"])
    elif kind in ("pitch_synth", "pitch_synth_search",
                  "pitch_real", "pitch_real_search"):
        tab = "real_tables()" if "real" in kind \
            else "synthetic_tables()"
        lines.append(f"    let tab = {tab}\n")
        lines.append(
            f"    let st = {state_expr(case['state'])}\n")
        coded = "true" if case["coded"] else "false"
        if case["search"]:
            s = case["search"]
            lines.append(
                f"    let res = {P}.smpl_pitch_with_search("
                f"tab, mut st, signal({case['period']}), "
                f"f2(), {coded}, {P}.SmplPitchSearch {{"
                f" survivors: {s['survivors']},"
                f" low_complexity: "
                f"{str(s['low_complexity']).lower()},"
                f" low_rate: {str(s['low_rate']).lower()},"
                f" previous_weight: {s['previous_weight']!r},"
                f" delta_weight: {s['delta_weight']!r} }})\n")
        else:
            lines.append(
                f"    let res = {P}.smpl_pitch(tab, mut st, "
                f"signal({case['period']}), f2(), {coded})\n")
        lines += pitch_asserts(case)
    elif kind == "lags_wire_real":
        lines.append(
            "    let tab = real_tables()\n"
            f"    assert close({P}.smpl_pitch_encode_lags_bits"
            f"(tab.clone(), {case['bsx']}, "
            f"{arr(case['laginds'])}, {case['prev_lagblk']}, "
            f"{case['prev_lagidx']}, {case['mode']}), "
            f"{case['bits']!r})\n"
            f"    let pred = {P}.smpl_pitch_lags_predictor_after"
            f"(tab.clone(), {case['bsx']}, "
            f"{arr(case['laginds'])})\n"
            f"    assert pred[0] == {case['predictor'][0]}\n"
            f"    assert pred[1] == {case['predictor'][1]}\n"
            f"    let enc = {P}.range_encoder_new(64)\n"
            f"    {P}.smpl_pitch_encode_lags_wire(tab, mut enc, "
            f"{case['bsx']}, {arr(case['laginds'])}, "
            f"{case['prev_lagblk']}, {case['prev_lagidx']}, "
            f"{case['mode']})\n"
            f"    {P}.range_encoder_done(mut enc)\n"
            f"    assert {P}.range_encoder_err(enc.clone())"
            f" == {case['err']}\n"
            f"    assert {P}.range_encoder_consumed_len("
            f"enc.clone()) == {case['consumed']}\n"
            f"    let bytes = {P}.range_encoder_bytes(enc)\n")
        lines += [f"    assert bytes[{i}] == {v}\n"
                  for i, v in enumerate(case["bytes"])]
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
        (contract / "fixtures" / "voip11u.json").read_text())
    cases = fixture["cases"]
    prelude = PRELUDE + real_tables_fn(fixture["real_seed"])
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
        name = f"sealed_11u_tests_{start // chunk}.blood"
        chunk_prelude = prelude.replace(
            "namespace parcel11_voip.sealed11u",
            f"namespace parcel11_voip.sealed11u{start // chunk}")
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
    print(f"sealed parcel11 11u: {len(cases)} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
