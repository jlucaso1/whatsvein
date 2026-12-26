#!/usr/bin/env python3
"""Sealed-check runner for parcel 11 slice 11ao.

Generates one Blood harness with exactly one test per
appended check in the sealed fixture, executing the
candidate in the verifier overlay, then runs `blood test`
on it. The capture and reference dump ride in the
fixture; match rules mirror the oracle param-decode
match: voiced always, unvoiced nrgres_dbq_q14 always,
fcbg_idx where pulses exist. Packet 66 is inactive, so
the diagnostic skips it and 144 of 156 dump records
match. Until integration assigns the prefix, fixture
ids are provisional (P11-11ao-NN); the runner does not
depend on them.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path


def prelude(frames, dump):
    hexes = ",\n        ".join(f'"{f}"' for f in frames)
    rows = ",\n        ".join(
        "[" + ", ".join(str(v) for v in row) + "]"
        for row in dump)
    return f"""namespace parcel11_voip.sealed11ao

priv fn hexval(c: u8) -> u64 {{
    if c >= 48 && c <= 57 {{
        return (c - 48).to_u64()
    }}
    (c - 87).to_u64()
}}

priv fn unhex(s: str) -> Vec<u8> {{
    let b = std.bytes.of_str(s)
    let out: Vec<u8> = []
    let i: u64 = 0
    while i + 1 < b.len() {{
        out.push((hexval(b[i]) * 16
            + hexval(b[i + 1])).to_u8())
        i += 2
    }}
    out
}}

priv fn capture() -> Vec<Vec<u8>> {{
    let hexes: Vec<str> = [
        {hexes},
    ]
    let out: Vec<Vec<u8>> = []
    for hex in hexes {{
        out.push(unhex(hex))
    }}
    out
}}

priv fn dump() -> Vec<Vec<i64>> {{
    [
        {rows},
    ]
}}

priv fn find(
    params: Vec<parcel11_voip.MlowDiagParam>,
    packet: i64, frame: i64, sf: i64) -> i64 {{
    for i in 0..params.len() {{
        let p = params[i].clone()
        if p.packet.to_i64() == packet
            && p.frame.to_i64() == frame
            && p.sf.to_i64() == sf {{
            return i.to_i64()
        }}
    }}
    -1
}}
"""


DIAG = """    let tbl = parcel11_voip.\
        smpl_load_decode_tables()?
    let params = parcel11_voip.\
        mlow_diag_decode_params(tbl, capture())
"""

MATCH_LOOP = """    let matched: i64 = 0
    for row in dump() {
        let ix = find(params.clone(),
            row[0], row[1], row[2])
        if ix >= 0 {
            matched += 1
            let p = params[ix.to_u64()].clone()
            assert p.voiced == (row[3] == 1)
            if row[3] == 0 {
                assert p.nrgres_dbq_q14 == row[4]
            }
            if row[6] > 0 {
                assert p.fcbg_idx == row[5]
            }
        }
    }
"""


def gen(case) -> str:
    kind = case["kind"]
    if kind == "constants11ao":
        return (f"    let nf: u64 = {case['frames']}\n"
                "    assert nf == 110\n"
                f"    let nd: u64 = {case['dump']}\n"
                "    assert nd == 156\n"
                "    assert capture().len() == 110\n"
                "    assert dump().len() == 156\n")
    if kind == "diag_full_match":
        return DIAG + MATCH_LOOP + \
            "    assert matched == 144\n"
    if kind == "diag_counts":
        return DIAG + "    assert params.len() == 1164\n"
    if kind == "diag_voiced_match":
        return DIAG + """    let matched: i64 = 0
    for row in dump() {
        let ix = find(params.clone(),
            row[0], row[1], row[2])
        if ix >= 0 {
            matched += 1
            assert params[ix.to_u64()].voiced
                == (row[3] == 1)
        }
    }
    assert matched == 144
"""
    if kind == "diag_unvoiced_nrgres":
        return DIAG + """    let n: i64 = 0
    for row in dump() {
        if row[3] == 0 {
            let ix = find(params.clone(),
                row[0], row[1], row[2])
            if ix >= 0 {
                n += 1
                assert params[ix.to_u64()]
                    .nrgres_dbq_q14 == row[4]
            }
        }
    }
    assert n == 52
"""
    if kind == "diag_fcbg_pulses":
        return DIAG + """    let n: i64 = 0
    for row in dump() {
        if row[6] > 0 {
            let ix = find(params.clone(),
                row[0], row[1], row[2])
            if ix >= 0 {
                n += 1
                assert params[ix.to_u64()]
                    .fcbg_idx == row[5]
            }
        }
    }
    assert n == 144
"""
    if kind == "diag_first_packet":
        return DIAG + """    assert params[0].packet == 0
    assert params[0].voiced
    assert params[0].nrgres_dbq_q14 == 5
    assert params[0].fcbg_idx == 24
    assert params[1].nrgres_dbq_q14 == 6
    assert params[2].nrgres_dbq_q14 == 2
    assert params[3].nrgres_dbq_q14 == 6
    for sf in 0..12 {
        assert params[sf].packet == 0
        assert params[sf].fcbg_idx == dump()[sf][5]
    }
"""
    if kind == "diag_last_packet":
        return DIAG + """    let n: i64 = 0
    for row in dump() {
        if row[0] == 109 {
            let ix = find(params.clone(),
                row[0], row[1], row[2])
            assert ix >= 0
            n += 1
            let p = params[ix.to_u64()].clone()
            assert p.voiced == (row[3] == 1)
            assert p.fcbg_idx == row[5]
        }
    }
    assert n == 12
"""
    if kind == "diag_skips":
        return """    let tbl = parcel11_voip.\
        smpl_load_decode_tables()?
    let frames: Vec<Vec<u8>> = [
        [], [16, 1, 2], [144, 1, 2], [192, 1, 2],
    ]
    let params = parcel11_voip.\
        mlow_diag_decode_params(tbl, frames)
    assert params.len() == 0
"""
    if kind == "diag_empty":
        return """    let tbl = parcel11_voip.\
        smpl_load_decode_tables()?
    let frames: Vec<Vec<u8>> = []
    let params = parcel11_voip.\
        mlow_diag_decode_params(tbl, frames)
    assert params.len() == 0
"""
    if kind == "diag_repeat":
        return """    let tbl = parcel11_voip.\
        smpl_load_decode_tables()?
    let a = parcel11_voip.\
        mlow_diag_decode_params(
            tbl.clone(), capture())
    let b = parcel11_voip.\
        mlow_diag_decode_params(tbl, capture())
    assert a.len() == b.len()
    for i in 0..a.len() {
        assert a[i].packet == b[i].packet
        assert a[i].voiced == b[i].voiced
        assert a[i].nrgres_dbq_q14
            == b[i].nrgres_dbq_q14
        assert a[i].fcbg_idx == b[i].fcbg_idx
    }
"""
    if kind == "diag_keys":
        return DIAG + """    let prev: i64 = -1
    for p in params {
        let key = p.packet.to_i64() * 12
            + p.frame.to_i64() * 4 + p.sf.to_i64()
        assert key > prev
        prev = key
    }
"""
    if kind == "diag_voiced_count":
        return DIAG + """    let voiced: i64 = 0
    let unvoiced: i64 = 0
    for row in dump() {
        let ix = find(params.clone(),
            row[0], row[1], row[2])
        if ix >= 0 {
            if params[ix.to_u64()].voiced {
                voiced += 1
            } else {
                unvoiced += 1
            }
        }
    }
    assert voiced == 92
    assert unvoiced == 52
"""
    if kind == "diag_coverage":
        return DIAG + """    let packets: Vec<i64> = [
        0, 11, 20, 22, 33, 44, 55, 77, 88, 99, 100,
        109,
    ]
    for packet in packets {
        assert find(params.clone(), packet, 0, 0)
            >= 0
    }
    assert find(params.clone(), 66, 0, 0) == -1
"""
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
        (contract / "fixtures" / "voip11ao.json").read_text())
    cases = fixture["cases"]
    parts = []
    for case in cases:
        parts.append(
            f'test "{case["id"]} {case["kind"]}" {{\n'
            f"{gen(case)}}}\n")
    env = dict(os.environ)
    env["BLOOD_NO_VERDICT_CACHE"] = "1"
    env["NO_COLOR"] = "1"
    name = "sealed_11ao_tests_0.blood"
    (overlay / name).write_text(
        "\n".join([prelude(fixture["frames"],
                            fixture["dump"])] + parts))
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
    print(f"sealed parcel11 11ao: {len(cases)} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
