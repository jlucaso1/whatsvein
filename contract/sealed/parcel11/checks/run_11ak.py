#!/usr/bin/env python3
"""Sealed-check runner for parcel 11 slice 11ak.

Generates one Blood harness with exactly one test per
appended check in the sealed fixture, executing the
candidate in the verifier overlay, then runs `blood test`
on it. Blob lengths and FNV-1a digests are exact; table
dimensions follow the oracle seed shapes. Until
integration assigns the prefix, fixture ids are
provisional (P11-11ak-NN); the runner does not depend on
them.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

P = "parcel11_voip"
PRELUDE = "namespace parcel11_voip.sealed11ak\n"


def gen(case) -> str:
    kind = case["kind"]
    if kind == "constants11ak":
        return ("    assert parcel11_voip."
                "SMPL_NUM_CONTOURS == 217\n")
    if kind == "blob":
        fn = f"smpl_{case['name']}_seed_blob"
        return (f"    let blob = parcel11_voip.{fn}()\n"
                f"    assert blob.len() == {case['length']}\n"
                "    assert parcel11_voip."
                f"smpl_blob_fnv1a(blob) == {case['digest']}\n")
    if kind == "lsf_built":
        return ("    let built = parcel11_voip."
                "smpl_load_lsf_built()?\n"
                "    assert built.synth.valtables.len() == 2\n"
                "    assert built.cb.st1.len() == 2\n")
    if kind == "cc_tables":
        return ("    let cc = parcel11_voip."
                "smpl_load_cc_tables()?\n"
                "    assert cc.nrgres_gain4.len() == 85\n"
                "    assert cc.acbgains_hr.len() == 289\n"
                "    assert cc.acbgains_lr.len() == 289\n"
                "    assert cc.fcbgains_v.len() == 35\n"
                "    assert cc.fcbgains_v_delta.len() == 68\n")
    if kind == "pitch_tables":
        return ("    let pitch = parcel11_voip."
                "smpl_load_pitch_seed_tables()?\n"
                "    assert pitch.blocksegs.len() == 217\n"
                "    assert pitch.blocktracks.len() == 187\n"
                "    assert pitch.blockseg_idx_cmf.len() "
                "== 218\n"
                "    assert pitch.delta_lag_cmfs.len() == 3\n"
                "    assert pitch.delta_lag_cmfs[0].len() "
                "== 320\n")
    if kind == "mem":
        return ("    let mem = parcel11_voip."
                "smpl_load_mem()?\n"
                "    assert mem.regions.len() == 6\n"
                "    assert mem.g_pitch == parcel11_voip."
                "SMPL_G_PITCH\n"
                "    assert mem.g_clk == parcel11_voip."
                "SMPL_G_CLK\n")
    if kind == "encode_tables":
        return ("    let tbl = parcel11_voip."
                "smpl_load_encode_tables()?\n"
                "    assert tbl.analysis.synth.valtables"
                ".len() == 2\n"
                "    assert tbl.analysis.pitch.blocksegs"
                ".len() == 217\n"
                "    assert tbl.cc.nrgres_gain4.len() == 85\n")
    if kind == "decode_tables":
        return ("    let tbl = parcel11_voip."
                "smpl_load_decode_tables()?\n"
                "    assert tbl.pitch.num_contours == 217\n"
                "    assert tbl.pitch.contours.len() == 217\n"
                "    assert tbl.cb_hr.len() == 32\n"
                "    assert tbl.cb_lr.len() == 32\n")
    if kind == "pitch_window":
        return ("    let tbl = parcel11_voip."
                "smpl_load_decode_tables()?\n"
                "    assert tbl.pitch.lag_cdf.len() == 218\n"
                "    assert tbl.pitch.delta_cmfs.len() == 9\n"
                "    assert tbl.pitch.delta_cmfs[0].len() "
                "== 10\n"
                "    assert tbl.pitch.frac.len() == 3\n"
                "    assert tbl.pitch.frac[0].len() == 320\n"
                "    assert tbl.pitch.contour_map.len() "
                "== 217\n"
                "    assert tbl.pitch.delta_bounds.len() "
                "== 9\n")
    if kind == "cc_gain":
        return ("    let tbl = parcel11_voip."
                "smpl_load_decode_tables()?\n"
                "    assert tbl.cc_gain.acbgain_hr.len() "
                "== 17\n"
                "    assert tbl.cc_gain.acbgain_hr[0].len() "
                "== 17\n"
                "    assert tbl.cc_gain.weights_hr.len() "
                "== 16\n"
                "    assert tbl.cc_gain.fcbgain_v.len() "
                "== 35\n"
                "    assert tbl.cc_gain.fcbgain_v_delta"
                ".len() == 68\n")
    if kind == "synth_dims":
        return ("    let built = parcel11_voip."
                "smpl_load_lsf_built()?\n"
                "    assert built.synth.valtables[0][0]"
                ".len() == 17\n"
                "    assert built.synth.centroids[0].len() "
                "== 16\n"
                "    assert built.synth.matrices[1].len() "
                "== 16\n"
                "    assert built.synth.min_spacing[0].len() "
                "== 17\n"
                "    assert built.synth.grid16_alpha.len() "
                "== 2\n")
    if kind == "lsf_tables":
        return ("    let tbl = parcel11_voip."
                "smpl_load_encode_tables()?\n"
                "    assert tbl.lsf.lsf_sel.len() == 3\n"
                "    assert tbl.lsf.stage2.len() == 2\n"
                "    assert tbl.lsf.stage2[0][0].len() "
                "== 17\n"
                "    assert tbl.lsf.stage2[0][0][0].len() "
                "== 16\n")
    raise ValueError(kind)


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
        (contract / "fixtures" / "voip11ak.json").read_text())
    cases = fixture["cases"]
    parts = []
    for case in cases:
        parts.append(
            f'test "{case["id"]} {case["kind"]}" {{\n'
            f"{gen(case)}}}\n")
    env = dict(os.environ)
    env["BLOOD_NO_VERDICT_CACHE"] = "1"
    env["NO_COLOR"] = "1"
    name = "sealed_11ak_tests_0.blood"
    (overlay / name).write_text(
        "\n".join([PRELUDE] + parts))
    result = subprocess.run(
        [blood, "test", name], cwd=overlay, env=env,
        capture_output=True, text=True, timeout=900)
    sys.stdout.write(result.stdout)
    sys.stderr.write(result.stderr)
    if result.returncode != 0:
        return 1
    if f"passed={len(cases)}" not in result.stdout:
        print(f"expected {len(cases)} passed in {name}",
              file=sys.stderr)
        return 1
    print(f"sealed parcel11 11ak: {len(cases)} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
