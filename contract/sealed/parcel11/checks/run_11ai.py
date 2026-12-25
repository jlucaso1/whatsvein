#!/usr/bin/env python3
"""Sealed-check runner for parcel 11 slice 11ai.

Generates one Blood harness with exactly one test per
appended check in the sealed fixture, executing the
candidate in the verifier overlay, then runs `blood test`
on it. Synthetic signals and table bundles regenerate
from the same formulas the seal script used. Bytes are
exact. Until integration assigns the prefix, fixture
ids are provisional (P11-11ai-NN); the runner does not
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

PRELUDE = f"""namespace {P}.sealed11ai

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

priv fn lsf() -> Vec<f64> {{
    let out: Vec<f64> = []
    for i in 0..16 {{
        out.push((i + 1).to_f64()
            * {P}.SMPL_LPC_PI / 17.0)
    }}
    out
}}

priv fn predcoef() -> Vec<f64> {{
    let out: Vec<f64> = [1.0]
    for i in 0..16 {{
        out.push(std.f64.pow(-0.5, (i + 1).to_f64())
            / (i + 1).to_f64())
    }}
    out
}}

priv fn cc() -> {P}.SmplCcTables {{
    let gain_recon: Vec<i64> = []
    for i in 0..512 {{
        gain_recon.push(((i * 37) % 2001).to_i64() - 1000)
    }}
    {P}.SmplCcTables {{
        nrgres_gain4: [],
        nrgres_gain2: [],
        nrgres_shape2: [],
        nrgres_shape4: [],
        fcbg_offset: [],
        acbgains_hr: [],
        acbgains_lr: [],
        fcbgains_v: [],
        fcbgains_v_delta: [],
        acbgains_cb_hr_q14: [],
        acbgains_cb_lr_q14: [],
        gain_recon: gain_recon,
        gain_recon_base: 996848,
        n_pulse_cmfs: [],
        split_cmfs: [],
        runlen: [],
    }}
}}

priv fn cb() -> {P}.SmplLsfCbBuilt {{
    let st1: Vec<{P}.SmplLsfSt1> = []
    for v in 0..2 {{
        let cbhalf: Vec<Vec<f64>> = []
        let cb_cinv: Vec<Vec<f64>> = []
        let we: Vec<Vec<Vec<f64>>> = []
        let wie: Vec<Vec<Vec<f64>>> = []
        for c in 0..16 {{
            let half: Vec<f64> = []
            let cinv_row: Vec<f64> = []
            for i in 0..16 {{
                half.push(0.005 * c.to_f64()
                    + 0.085 * (i + 1).to_f64()
                    + 0.01 * v.to_f64())
                cinv_row.push(0.03 * c.to_f64()
                    - 0.01 * i.to_f64())
            }}
            cbhalf.push(half)
            cb_cinv.push(cinv_row)
            let we_mat: Vec<Vec<f64>> = []
            let wie_mat: Vec<Vec<f64>> = []
            for i in 0..16 {{
                let we_row: Vec<f64> = []
                let wie_row: Vec<f64> = []
                for j in 0..16 {{
                    we_row.push(if i == j {{ 0.9 }} else {{ 0.01 }})
                    wie_row.push(if i == j {{ 0.5 }} else {{ 0.02 }})
                }}
                we_mat.push(we_row)
                wie_mat.push(wie_row)
            }}
            we.push(we_mat)
            wie.push(wie_mat)
        }}
        let c_inv: Vec<Vec<f64>> = []
        for i in 0..16 {{
            let row: Vec<f64> = []
            for j in 0..16 {{
                row.push(if i == j {{
                    0.5
                }} else {{
                    0.01 * (i.to_i64() - j.to_i64()).to_f64()
                }})
            }}
            c_inv.push(row)
        }}
        let rotcond: Vec<Vec<Vec<f64>>> = []
        for lr in 0..2 {{
            let mat: Vec<Vec<f64>> = []
            for i in 0..16 {{
                let row: Vec<f64> = []
                for j in 0..16 {{
                    row.push(if i == j {{
                        1.0
                    }} else {{
                        0.02 * (lr + 1).to_f64()
                    }})
                }}
                mat.push(row)
            }}
            rotcond.push(mat)
        }}
        let bits: Vec<f64> = []
        let bits_cond: Vec<f64> = []
        for k in 0..16 {{
            bits.push(2.0 + 0.05 * k.to_f64())
        }}
        for k in 0..17 {{
            bits_cond.push(1.0 + 0.1 * k.to_f64())
        }}
        st1.push({P}.SmplLsfSt1 {{
            cbhalf: cbhalf,
            c_inv: c_inv,
            bits_cond: bits_cond,
            rotcond: rotcond,
            cb_cinv: cb_cinv,
            we: we,
            bits: bits,
            wie: wie,
        }})
    }}
    let st2: Vec<Vec<Vec<{P}.SmplLsfSt2>>> = []
    let min_qi: Vec<Vec<Vec<Vec<i64>>>> = []
    let max_qi: Vec<Vec<Vec<Vec<i64>>>> = []
    for _v in 0..2 {{
        let st2_v: Vec<Vec<{P}.SmplLsfSt2>> = []
        let min_v: Vec<Vec<Vec<i64>>> = []
        let max_v: Vec<Vec<Vec<i64>>> = []
        for _lr in 0..2 {{
            let st2_lr: Vec<{P}.SmplLsfSt2> = []
            let min_lr: Vec<Vec<i64>> = []
            let max_lr: Vec<Vec<i64>> = []
            for _c in 0..17 {{
                let num_qlvls: Vec<i64> = []
                let qlvls: Vec<Vec<f64>> = []
                let num_bits: Vec<Vec<f64>> = []
                let min_row: Vec<i64> = []
                let max_row: Vec<i64> = []
                for _i in 0..16 {{
                    num_qlvls.push(6)
                    min_row.push(-2)
                    max_row.push(3)
                    let qrow: Vec<f64> = []
                    let brow: Vec<f64> = []
                    for k in 0..6 {{
                        qrow.push((k.to_i64() - 2).to_f64() * 0.05)
                        brow.push(1.0 + 0.2 * k.to_f64())
                    }}
                    qlvls.push(qrow)
                    num_bits.push(brow)
                }}
                st2_lr.push({P}.SmplLsfSt2 {{
                    num_qlvls: num_qlvls,
                    qlvls: qlvls,
                    num_bits: num_bits,
                }})
                min_lr.push(min_row)
                max_lr.push(max_row)
            }}
            st2_v.push(st2_lr)
            min_v.push(min_lr)
            max_v.push(max_lr)
        }}
        st2.push(st2_v)
        min_qi.push(min_v)
        max_qi.push(max_v)
    }}
    let mean_v: Vec<f64> = []
    let mean_uv: Vec<f64> = []
    let min_dist: Vec<f64> = []
    for i in 0..16 {{
        mean_v.push(0.1 + 0.09 * i.to_f64())
        mean_uv.push(0.05 + 0.09 * i.to_f64())
    }}
    for _i in 0..17 {{
        min_dist.push(0.01)
    }}
    {P}.SmplLsfCbBuilt {{
        st1: st1,
        st2: st2,
        min_qi: min_qi,
        max_qi: max_qi,
        qstep: [[0.1, 0.2], [0.15, 0.25]],
        mean_v: mean_v,
        mean_uv: mean_uv,
        reg_cond: [0.5, 0.25],
        min_dist_v: min_dist.clone(),
        min_dist_uv: min_dist,
    }}
}}

priv fn synth() -> {P}.SmplSynthTables {{
    let val: Vec<Vec<f64>> = []
    for k in 0..16 {{
        let row: Vec<f64> = []
        for s in 0..8 {{
            row.push((s.to_f64() - 3.5) * 0.01 * (k + 1).to_f64() / 16.0)
        }}
        val.push(row)
    }}
    let centroid: Vec<f64> = []
    for k in 0..16 {{
        centroid.push((k + 1).to_f64() * 3.1415927410125 / 34.0)
    }}
    let matrix: Vec<Vec<f64>> = []
    for c in 0..16 {{
        let row: Vec<f64> = []
        for r in 0..16 {{
            row.push(if c == r {{ 0.5 }} else {{ 0.01 }})
        }}
        matrix.push(row)
    }}
    let min_spacing: Vec<f64> = []
    for _i in 0..17 {{
        min_spacing.push(0.01)
    }}
    let grid16_w: Vec<f64> = []
    for k in 0..16 {{
        grid16_w.push((k + 1).to_f64() * 3.1415927410125 / 17.0)
    }}
    let grid16_matrix: Vec<f64> = []
    for i in 0..256 {{
        grid16_matrix.push(if i % 17 == 0 {{ 0.5 }} else {{ 0.001 }})
    }}
    {P}.SmplSynthTables {{
        val: val,
        centroid: centroid,
        matrix: matrix,
        min_spacing: min_spacing,
        grid16_w_other: grid16_w,
        grid16_alpha: 0.25,
        grid16_matrix: grid16_matrix,
    }}
}}


priv fn pitch_tables() -> {P}.SmplPitchSeedTables {{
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


priv fn tables() -> {P}.SmplAnalysisTables {{
    {P}.SmplAnalysisTables {{
        synth: {P}.smpl_synth_full_from_selected(synth()),
        cb: cb(),
        cc: cc(),
        celp: {P}.smpl_celp_tables_build(),
        pitch: pitch_tables(),
    }}
}}

priv fn cdf_fn(n: u64) -> Vec<u64> {{
    let out: Vec<u64> = []
    for i in 0..n {{
        out.push(i * 32767 / (n - 1))
    }}
    out
}}

priv fn lsf_tables() -> {P}.SmplLsfTables {{
    let stage2: Vec<Vec<Vec<Vec<Vec<u64>>>>> = []
    for _s in 0..2 {{
        let by_config: Vec<Vec<Vec<Vec<u64>>>> = []
        for _c in 0..1 {{
            let by_grid: Vec<Vec<Vec<u64>>> = []
            for _g in 0..18 {{
                let row: Vec<Vec<u64>> = []
                for _k in 0..16 {{
                    row.push(cdf_fn(8))
                }}
                by_grid.push(row)
            }}
            by_config.push(by_grid)
        }}
        stage2.push(by_config)
    }}
    {P}.SmplLsfTables {{
        lsf_sel: [cdf_fn(3), cdf_fn(3),
                  cdf_fn(3)],
        match1: cdf_fn(18),
        match1_alt: cdf_fn(18),
        match0: cdf_fn(18),
        match0_alt: cdf_fn(18),
        stage2: stage2,
        extra: cdf_fn(3),
    }}
}}

priv fn cc_full() -> {P}.SmplCcTables {{
    let base = cc()
    let fcbg_offset: Vec<Vec<u64>> = []
    for _i in 0..16 {{
        fcbg_offset.push(cdf_fn(200))
    }}
    let acbgains: Vec<u64> = []
    for _i in 0..18 {{
        for v in cdf_fn(17) {{
            acbgains.push(v)
        }}
    }}
    let weights: Vec<i64> = []
    for i in 0..32 {{
        weights.push(1000 * (i % 16).to_i64())
    }}
    let runlen: Vec<{P}.SmplRunlenCmfs> = []
    for octave in 1..11 {{
        runlen.push({P}.smpl_create_runlen_table(
            (octave * 8).to_i64()))
    }}
    {P}.SmplCcTables {{
        nrgres_gain4: cdf_fn(128),
        nrgres_gain2: cdf_fn(128),
        nrgres_shape2: cdf_fn(128),
        nrgres_shape4: cdf_fn(128),
        fcbg_offset: fcbg_offset,
        acbgains_hr: acbgains.clone(),
        acbgains_lr: acbgains,
        fcbgains_v: cdf_fn(36),
        fcbgains_v_delta: cdf_fn(100),
        acbgains_cb_hr_q14: weights.clone(),
        acbgains_cb_lr_q14: weights,
        gain_recon: base.gain_recon.clone(),
        gain_recon_base: base.gain_recon_base,
        n_pulse_cmfs: [cdf_fn(162),
                       cdf_fn(162),
                       cdf_fn(162)],
        split_cmfs: {P}.smpl_create_split_cmfs(),
        runlen: runlen,
    }}
}}

priv fn encode_tables() -> {P}.SmplEncodeTables {{
    {P}.SmplEncodeTables {{
        analysis: tables(),
        lsf: lsf_tables(),
        cc: cc_full(),
    }}
}}


priv fn cdf_uniform(n: u64, step: u64) -> Vec<u64> {{
    let out: Vec<u64> = []
    for i in 0..n + 1 {{
        out.push(i * step)
    }}
    out
}}

priv fn pitch_decode_tables() -> {P}.SmplPitchTables {{
    let delta_cmfs: Vec<Vec<u64>> = []
    for _i in 0..201 {{
        delta_cmfs.push(cdf_uniform(9, 3276))
    }}
    let delta_bounds: Vec<Vec<i64>> = []
    for di in 0..10 {{
        delta_bounds.push([di.to_i64(), di.to_i64() + 8])
    }}
    let contour_map: Vec<i64> = []
    for i in 0..217 {{
        contour_map.push((i % 16).to_i64() + 1)
    }}
    let contours: Vec<{P}.SmplContour> = []
    for c in 0..16 {{
        let lags: Vec<i64> = []
        for s in 0..8 {{
            lags.push(40 + c.to_i64() + 2 * s.to_i64())
        }}
        contours.push({P}.SmplContour {{
            lags: lags,
            seglens: [2, 2, 2, 2, 0, 0, 0, 0],
            seg_count: 4,
        }})
    }}
    let frac: Vec<Vec<u64>> = []
    for _i in 0..3 {{
        frac.push(cdf_uniform(8191, 4))
    }}
    {P}.SmplPitchTables {{
        num_contours: 16,
        lag_cdf: cdf_uniform(16, 2048),
        delta_cmfs: delta_cmfs,
        delta_bounds: delta_bounds,
        contour_map: contour_map,
        contours: contours,
        frac: frac,
    }}
}}

priv fn cc_gain() -> {P}.SmplCcGainTables {{
    let hr: Vec<Vec<u64>> = []
    let lr: Vec<Vec<u64>> = []
    let whr: Vec<Vec<i64>> = []
    let wlr: Vec<Vec<i64>> = []
    for gi in 0..17 {{
        hr.push(cdf_uniform(16, 2048))
        lr.push(cdf_uniform(16, 1024))
        whr.push([gi.to_i64() * 1000, gi.to_i64() * 500])
        wlr.push([gi.to_i64() * 100, gi.to_i64() * 50])
    }}
    {P}.SmplCcGainTables {{
        acbgain_hr: hr,
        acbgain_lr: lr,
        weights_hr: whr,
        weights_lr: wlr,
        fcbgain_v: cdf_uniform(34, 512),
        fcbgain_v_delta: cdf_uniform(127, 256),
    }}
}}

priv fn decode_tables() -> {P}.SmplDecodeTables {{
    let zeros: Vec<i64> = []
    for _i in 0..32 {{
        zeros.push(0)
    }}
    {P}.SmplDecodeTables {{
        lsf: lsf_tables(),
        synth: {P}.smpl_synth_full_from_selected(synth()),
        cc: cc_full(),
        pitch: pitch_decode_tables(),
        cc_gain: cc_gain(),
        cb_hr: zeros.clone(),
        cb_lr: zeros,
    }}
}}


priv fn cdf_bytes_into(
    mut buf: Vec<u8>, base: u64, n: u64, step: u64) {{
    for i in 0..n {{
        let v = i * step
        buf[base + i * 2] = (v & 255).to_u8()
        buf[base + i * 2 + 1] = ((v >> 8) & 255).to_u8()
    }}
}}

priv fn mem_fixture() -> {P}.SmplMem {{
    let buf: Vec<u8> = []
    for _i in 0..8192 {{
        buf.push(0)
    }}
    for r in 0..18 {{
        cdf_bytes_into(mut buf, 192 + r * 34, 17, 2048)
    }}
    for off in 0..103 {{
        let v = off * 512
        buf[3524 + off * 2] = (v & 255).to_u8()
        buf[3524 + off * 2 + 1] =
            ((v >> 8) & 255).to_u8()
    }}
    let weights: Vec<u8> = []
    for gi in 0..17 {{
        let w0 = gi * 100
        let w2 = gi * 50
        weights.push((w0 & 255).to_u8())
        weights.push(((w0 >> 8) & 255).to_u8())
        weights.push((w2 & 255).to_u8())
        weights.push(((w2 >> 8) & 255).to_u8())
    }}
    {P}.SmplMem {{
        regions: [
            {P}.SmplMemRegion {{
                base: 1048576,
                data: buf,
            }},
            {P}.SmplMemRegion {{
                base: 951648,
                data: weights,
            }},
        ],
        g_cc: 0,
        g_nrg: 0,
        g_pitch: 1048576,
        g_clk: 0,
    }}
}}

"""


def gen(case) -> str:
    if case["kind"] == "constants11ai":
        return (f"    assert {P}.smpl_mem_i16("
                "mem_fixture(), 951648 + 4) == 100\n"
                f"    assert {P}.smpl_mem_cdf_at("
                "mem_fixture(), 1048576 + 192, 17)[16]"
                " == 32768\n")

    def lst(v):
        return "[" + ", ".join(str(x) for x in v) + "]"

    lines = [
        f"    let enc = {P}.range_encoder_new(513)\n",
        f"    let st = {P}.smpl_lsf_state_default()\n",
        f"    st.prev_gain_idx = {case['prev_gain']}\n",
        f"    st.prev_filt_idx = {case['prev_filt']}\n",
        "    st.prev_lagblk = -1\n",
        "    st.prev_lagidx = -1\n",
        f"    let pp = {P}.SmplPitchParams {{\n",
        f"        gain_idx: {lst(case['gain_idx'])},\n",
        f"        filt_idx: {lst(case['filt_idx'])},\n",
        f"        blockseg_idx: {case['blockseg_idx']},\n",
        f"        laginds: {lst(case['laginds'])},\n",
        "    }\n",
        f"    {P}.smpl_encode_smpl_pitch_lr("
        "mut enc, mem_fixture(), pitch_tables(), "
        f"mut st, {case['p3']}, "
        f"{lst(case['counts'])}, pp)\n",
        f"    {P}.range_encoder_done(mut enc)\n",
        f"    assert enc.err == {case['err']}\n",
        f"    assert enc.offs == {len(case['bytes'])}\n",
    ]
    for i, byte in enumerate(case["bytes"]):
        lines.append(
            f"    assert enc.buf[{i}] == {byte}\n")
    lines.append(
        f"    assert st.prev_gain_idx == "
        f"{case['prev_gain_after']}\n"
        f"    assert st.prev_filt_idx == "
        f"{case['prev_filt_after']}\n"
        f"    assert st.prev_lagblk == "
        f"{case['prev_lagblk']}\n"
        f"    assert st.prev_lagidx == "
        f"{case['prev_lagidx']}\n")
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
        (contract / "fixtures" / "voip11ai.json").read_text())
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
        name = f"sealed_11ai_tests_{start // chunk}.blood"
        chunk_prelude = PRELUDE.replace(
            "namespace parcel11_voip.sealed11ai",
            f"namespace parcel11_voip.sealed11ai{start // chunk}")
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
    print(f"sealed parcel11 11ai: {len(cases)} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
