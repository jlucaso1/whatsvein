#!/usr/bin/env python3
"""Sealed-check runner for parcel 11 slice 11ap.

Generates one Blood harness with exactly one test per
appended check in the sealed fixture, executing the
candidate in the verifier overlay, then runs `blood test`
on it. Rows are [voiced, cav, interp, contour, lsf(17),
sf_pulses(4), acbg(4), energy_q14(4), fcbg(4), lags(8),
range(11), pulses(320)] in stream order. FCB indices
match where pulses exist, as in the oracle. Until
integration assigns the prefix, fixture ids are
provisional (P11-11ap-NN); the runner does not depend
on them.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

FRAMES = []
ROWS = []


def prelude():
    hexes = ",\n        ".join(f'"{f}"' for f in FRAMES)
    return f"""namespace parcel11_voip.sealed11ap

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
"""


WIRE = """    let tbl = parcel11_voip.\
        smpl_load_decode_tables()?
    let params = parcel11_voip.\
        mlow_wire_decode_params(tbl, capture())
"""


def lit(rows):
    return "[" + ", ".join(
        "[" + ", ".join(str(v) for v in row) + "]"
        for row in rows) + "]"


def field(rows, lo, hi):
    return lit([row[lo:hi] for row in rows])


def gen(case) -> str:
    kind = case["kind"]
    if kind == "constants11ap":
        return (f"    let nf: u64 = {case['frames']}\n"
                "    assert nf == 110\n"
                f"    let nr: u64 = {case['rows']}\n"
                "    assert nr == 330\n"
                "    assert capture().len() == 110\n")
    if kind == "wire_counts":
        return WIRE + """    assert params.len() == 330
    let voiced: i64 = 0
    let inactive: i64 = 0
    for p in params {
        if p.voiced {
            voiced += 1
        }
        if !p.active {
            inactive += 1
        }
    }
    assert voiced == 200
    assert inactive == 33
"""
    if kind == "wire_lsf":
        want = field(ROWS, 0, 21)
        return WIRE + f"""    let want: Vec<Vec<i64>> = {want}
    assert params.len() == want.len()
    for i in 0..want.len() {{
        assert params[i].voiced == (want[i][0] == 1)
        assert params[i].active == (want[i][1] == 1)
        assert params[i].interp == want[i][2]
        for j in 0..17 {{
            assert params[i].lsf[j] == want[i][4 + j]
        }}
    }}
"""
    if kind == "wire_pulses":
        want = field(ROWS, 21, 25)
        pulses = field(ROWS, 56, 376)
        return WIRE + f"""    let want_sf: Vec<Vec<i64>> = {want}
    let want: Vec<Vec<i64>> = {pulses}
    for i in 0..want.len() {{
        assert params[i].sf_pulses == want_sf[i]
        assert params[i].pulses == want[i]
    }}
"""
    if kind == "wire_acbg_lags":
        want = lit([[r[0], r[3]] + r[25:29] + r[37:45]
                    for r in ROWS])
        return WIRE + f"""    let want: Vec<Vec<i64>> = {want}
    let n: i64 = 0
    for i in 0..want.len() {{
        if want[i][0] == 1 {{
            n += 1
            assert params[i].contour == want[i][1]
            for j in 0..4 {{
                assert params[i].acbg[j]
                    == want[i][2 + j]
            }}
            for j in 0..8 {{
                assert params[i].lags[j]
                    == want[i][6 + j]
            }}
        }}
    }}
    assert n == 200
"""
    if kind == "wire_energy":
        want = lit([[r[0]] + r[29:33] for r in ROWS])
        return WIRE + f"""    let want: Vec<Vec<i64>> = {want}
    let n: i64 = 0
    for i in 0..want.len() {{
        if want[i][0] == 0 {{
            n += 1
            for sf in 0..4 {{
                assert params[i].energy_q14[sf]
                    == want[i][1 + sf]
            }}
        }}
    }}
    assert n == 130
"""
    if kind == "wire_fcbg":
        want = lit([r[21:25] + r[33:37] for r in ROWS])
        return WIRE + f"""    let want: Vec<Vec<i64>> = {want}
    let n: i64 = 0
    for i in 0..want.len() {{
        for sf in 0..4 {{
            if want[i][sf] > 0 {{
                n += 1
                assert params[i].fcbg[sf]
                    == want[i][4 + sf]
            }}
        }}
    }}
    assert n == 974
"""
    if kind == "wire_range":
        want = field(ROWS, 45, 56)
        return WIRE + f"""    let want: Vec<Vec<i64>> = {want}
    for i in 0..want.len() {{
        for j in 0..11 {{
            assert params[i].range_state[j].to_i64()
                == want[i][j]
        }}
    }}
"""
    if kind in ("wire_first", "wire_last"):
        ix = 0 if kind == "wire_first" else 329
        row = ROWS[ix]
        return WIRE + f"""    let p = params[{ix}].clone()
    assert p.voiced == {str(row[0]==1).lower()}
    assert p.active == {str(row[1]==1).lower()}
    assert p.interp == {row[2]}
    assert p.contour == {row[3]}
    assert p.lsf == {row[4:21]}
    assert p.sf_pulses == {row[21:25]}
    assert p.acbg == {row[25:29]}
    assert p.energy_q14 == {row[29:33]}
    assert p.lags == {row[37:45]}
"""
    if kind == "wire_inactive":
        return """    let tbl = parcel11_voip.\
        smpl_load_decode_tables()?
    let frames: Vec<Vec<u8>> = [[16, 1, 2, 3, 4, 5]]
    let params = parcel11_voip.\
        mlow_wire_decode_params(tbl, frames)
    assert params.len() == 3
    assert !params[0].active
"""
    if kind == "wire_empty":
        return """    let tbl = parcel11_voip.\
        smpl_load_decode_tables()?
    let frames: Vec<Vec<u8>> = []
    let params = parcel11_voip.\
        mlow_wire_decode_params(tbl, frames)
    assert params.len() == 0
"""
    if kind == "wire_repeat":
        return """    let tbl = parcel11_voip.\
        smpl_load_decode_tables()?
    let a = parcel11_voip.\
        mlow_wire_decode_params(
            tbl.clone(), capture())
    let b = parcel11_voip.\
        mlow_wire_decode_params(tbl, capture())
    assert a.len() == b.len()
    for i in 0..a.len() {
        assert a[i].lsf == b[i].lsf
        assert a[i].pulses == b[i].pulses
        assert a[i].range_state == b[i].range_state
    }
"""
    if kind == "wire_full":
        want = field(ROWS, 0, 56)
        return WIRE + f"""    let want: Vec<Vec<i64>> = {want}
    assert params.len() == 330
    for i in 0..want.len() {{
        let p = params[i].clone()
        assert p.voiced == (want[i][0] == 1)
        assert p.active == (want[i][1] == 1)
        assert p.interp == want[i][2]
        if p.voiced {{
            assert p.contour == want[i][3]
        }}
        for j in 0..17 {{
            assert p.lsf[j] == want[i][4 + j]
        }}
        for sf in 0..4 {{
            assert p.sf_pulses[sf] == want[i][21 + sf]
            if p.voiced {{
                assert p.acbg[sf] == want[i][25 + sf]
            }} else {{
                assert p.energy_q14[sf]
                    == want[i][29 + sf]
            }}
            if want[i][21 + sf] > 0 {{
                assert p.fcbg[sf] == want[i][33 + sf]
            }}
        }}
        if p.voiced {{
            for j in 0..8 {{
                assert p.lags[j] == want[i][37 + j]
            }}
        }}
        for j in 0..11 {{
            assert p.range_state[j].to_i64()
                == want[i][45 + j]
        }}
    }}
"""
    raise ValueError(kind)


def main() -> int:
    global FRAMES, ROWS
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
        (contract / "fixtures" / "voip11ap.json").read_text())
    FRAMES = fixture["frames"]
    ROWS = fixture["rows"]
    cases = fixture["cases"]
    parts = []
    for case in cases:
        parts.append(
            f'test "{case["id"]} {case["kind"]}" {{\n'
            f"{gen(case)}}}\n")
    env = dict(os.environ)
    env["BLOOD_NO_VERDICT_CACHE"] = "1"
    env["NO_COLOR"] = "1"
    name = "sealed_11ap_tests_0.blood"
    (overlay / name).write_text(
        "\n".join([prelude()] + parts))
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
    print(f"sealed parcel11 11ap: {len(cases)} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
