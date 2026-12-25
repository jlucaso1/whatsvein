#!/usr/bin/env python3
"""Sealed-check runner for parcel 11 slice 11ad.

Generates one Blood harness with exactly one test per
appended check in the sealed fixture, executing the
candidate in the verifier overlay, then runs `blood test`
on it. Synthetic signals, LSF codebook and synth tables
regenerate from the same formulas the seal script used.
Float checks use the named tolerance ANALYSIS_TOL
(1e-9); indices, counts and symbols are exact. Until
integration assigns the prefix, fixture ids are
provisional (P11-11ad-NN); the runner does not depend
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

PRELUDE = f"""namespace {P}.sealed11ad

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


"""


def close_spots(expr, indices, values):
    return [f"    assert close({expr}[{i}], {v!r})\n"
            for i, v in zip(indices, values)]


def close_all(expr, values):
    return close_spots(expr, range(len(values)), values)


def exact_all(expr, values):
    return [f"    assert {expr}[{i}] == {v}\n"
            for i, v in enumerate(values)]


def gen(case) -> str:
    kind = case["kind"]
    lines = []
    if kind.startswith("perc_corrs"):
        lines.append(
            f"    let cs = {P}.smpl_celp_frame_ctx_new("
            f"signal(960), {case['intf']})\n"
            f"    let corrs = {P}.smpl_compute_perc_corrs("
            "mut cs)\n")
        for sf in range(4):
            lines += close_spots(
                f"corrs[{sf}]", (0, 1, 2, 32),
                case["rows"][sf])
    elif kind.startswith("ltp_buf"):
        lines.append(
            f"    let cs = {P}.smpl_celp_frame_ctx_new("
            f"signal(960), {case['intf']})\n")
        if case["hist"]:
            lines.append(
                "    cs.hp_pitch_hist = signal(320)\n")
        lines.append(
            f"    let corrs = {P}.smpl_compute_perc_corrs("
            "mut cs)\n"
            f"    {P}.smpl_build_ltp_buf(mut cs, corrs)\n")
        lines += close_spots(
            "cs.ltp_buf", (0, 100, 332, 364, 500, 651, 658),
            case["spots"])
    elif kind.startswith("run_celp"):
        emph = "[-0.72, -0.77]" if case["voiced"] \
            else "[-0.55, -0.6]"
        lags = ", ".join(
            f"[{a!r}, {b!r}]" for a, b in case["lags"])
        lines.append(
            f"    let cs = {P}.smpl_celp_frame_ctx_new("
            "signal(960), 0)\n"
            f"    let corrs = {P}.smpl_compute_perc_corrs("
            "mut cs)\n"
            "    let predcoefs: Vec<Vec<f64>> = ["
            "predcoef(), predcoef(), predcoef(), "
            "predcoef()]\n"
            f"    let outs = {P}.smpl_run_celp_subframes("
            "mut cs, "
            f"{P}.smpl_celp_tables_build(), predcoefs, "
            f"scaled(320, {case['scale']!r}), "
            f"[{lags}], corrs, {emph}, "
            f"{case['voiced']})\n")
        for sf in range(4):
            lines += exact_all(
                f"outs[{sf}].n_pulses",
                case["n_pulses"][sf])
            lines += exact_all(
                f"outs[{sf}].acb_idx", case["acb"][sf])
            lines += exact_all(
                f"outs[{sf}].gain_idx", case["gain"][sf])
            lines.append(
                f"    let s{sf}: i64 = 0\n"
                f"    for v in outs[{sf}].pulses.clone() "
                f"{{ s{sf} += v }}\n"
                f"    assert s{sf} == "
                f"{case['pulse_sum'][sf]}\n")
        for (sf, s), v in zip(((0, 0), (0, 40), (3, 79)),
                              case["exc"]):
            lines.append(
                f"    assert close(outs[{sf}].exc_lpc[{s}],"
                f" {v!r})\n")
    elif kind.startswith("voiced_"):
        laginds = "[10, 20, 30, 40, 50, 60, 70, 80]" \
            if kind == "voiced_decision" \
            else "[600, 600, 600, 600, 600, 600, 600, 600]"
        lines.append(
            f"    let cs = {P}.smpl_celp_frame_ctx_new("
            "signal(960), 0)\n"
            f"    let out = {P}.smpl_voiced_decision_for_lag("
            f"0, {laginds}, mut cs)\n"
            "    assert out.decision.pitch.voiced\n"
            "    assert close("
            "out.decision.pitch.lag_subfr[0], "
            f"{case['mean']!r})\n")
        lines += close_all("out.lags8", case["lags8"])
        if kind == "voiced_decision":
            for sf in range(4):
                lines += close_all(
                    f"cs.block_lags[{sf}]",
                    case["block"][sf])
    elif kind == "replay":
        lines.append(
            f"    let st = {P}.smpl_lsf_state_default()\n"
            f"    let tab = {P}.SmplPitchSeedTables {{\n"
            f"        blocksegs: [{P}.SmplBlockSeg {{\n"
            "            nblocks: 2,\n"
            "            blocks: [3, 7],\n"
            "            seglens: [4, 4],\n"
            "        }],\n"
            "        blocktracks: [],\n"
            "        blocksegs2idx: [],\n"
            "        blockseg_idx_cmf: [],\n"
            "        delta_lag_cmfs: [],\n"
            "        blocksegs_ix: [],\n"
            "        firstblock_range: [],\n"
            "        block_transition_cmf: [],\n"
            "    }\n"
            f"    let pp = {P}.SmplPitchParams {{\n"
            "        gain_idx: [1, 2, 3, 4],\n"
            "        filt_idx: [5, 6, 7, 8],\n"
            "        blockseg_idx: 0,\n"
            "        laginds: [0, 1, 2, 3, 4, 5, 6, 7],\n"
            "    }\n"
            f"    {P}.smpl_replay_pitch_state("
            "mut st, tab, 4, [1, 0, 2, 0], pp)\n")
        for field, v in case["st"].items():
            lines.append(
                f"    assert st.{field} == {v}\n")
    elif kind.startswith("quantize"):
        if kind == "quantize_uv":
            fe = (f"{P}.SmplFrontEndLsf {{\n"
                  "        a: predcoef(),\n"
                  "        nlsf: lsf(),\n"
                  "        prev_lsfq: [],\n"
                  "        prev_voiced: false,\n"
                  "        intf: 0,\n"
                  "    }")
            voiced = 0
        else:
            fe = (f"{P}.SmplFrontEndLsf {{\n"
                  "        a: predcoef(),\n"
                  "        nlsf: lsf(),\n"
                  "        prev_lsfq: scaled_lsf(),\n"
                  "        prev_voiced: true,\n"
                  "        intf: 1,\n"
                  "    }")
            voiced = 1
            lines.append(
                "    let scaled_lsf = lsf()\n")
        # scaled_lsf helper inline instead
        lines = [l for l in lines
                 if "scaled_lsf = lsf" not in l]
        if kind != "quantize_uv":
            lines.append(
                "    let prev = lsf()\n"
                "    for i in 0..16 { prev[i] *= 0.95 }\n")
            fe = fe.replace("scaled_lsf()", "prev")
        lines.append(
            f"    let fe = {fe}\n"
            f"    let q = {P}.smpl_front_end_quantize("
            f"cb(), {P}.smpl_synth_full_from_selected(synth()), fe, {voiced}, lsf())\n"
            f"    assert q.grid == {case['grid']}\n")
        lines += exact_all("q.stage2", case["stage2"])
        lines += close_all("q.committed",
                           case["committed"])
        lines += close_all("q.predcoef",
                           case["predcoef"])
    elif kind == "commit_silent":
        lines.append(
            "    let lens: Vec<u64> = []\n"
            "    for _i in 0..16 { lens.push(8) }\n"
            f"    let cand = {P}.smpl_silent_internal("
            "lens, cc())\n"
            f"    let out = {P}.smpl_commit_candidate("
            f"{P}.smpl_synth_full_from_selected(synth()), move {P}.smpl_frame_synth_default(),"
            " cand, lsf())\n")
        lines += close_all("out.nlsf", case["nlsf"])
    elif kind == "commit_voiced":
        lines.append(
            "    let pulse: Vec<i64> = []\n"
            "    for _i in 0..320 { pulse.push(0) }\n"
            "    pulse[0] = 1\n"
            "    pulse[100] = -1\n"
            f"    let cand = {P}.SmplCandidate {{\n"
            f"        ip: {P}.smpl_internal_params_default(),\n"
            "        stage1: 1,\n"
            "        grid: 3,\n"
            "        qsym: [4, 4, 4, 4, 4, 4, 4, 4, "
            "4, 4, 4, 4, 4, 4, 4, 4],\n"
            "        pulse_vec: pulse,\n"
            "        gain_q: [0, 0, 0, 0],\n"
            f"        pitch: {P}.SmplPitchSynth {{\n"
            "            voiced: true,\n"
            "            lag_subfr: [40.0, 40.0, 40.0, 40.0],\n"
            "            norm_gain: 1.0,\n"
            "        },\n"
            "        silent: false,\n"
            "    }\n"
            f"    let out = {P}.smpl_commit_candidate("
            f"{P}.smpl_synth_full_from_selected(synth()), move {P}.smpl_frame_synth_default(),"
            " cand, lsf())\n")
        lines += close_all("out.nlsf", case["nlsf"])
        lines.append(
            "    assert close(out.state.gst0, "
            f"{case['gst'][0]!r})\n"
            "    assert close(out.state.gst1, "
            f"{case['gst'][1]!r})\n")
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
        (contract / "fixtures" / "voip11ad.json").read_text())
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
        name = f"sealed_11ad_tests_{start // chunk}.blood"
        chunk_prelude = PRELUDE.replace(
            "namespace parcel11_voip.sealed11ad",
            f"namespace parcel11_voip.sealed11ad{start // chunk}")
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
    print(f"sealed parcel11 11ad: {len(cases)} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
