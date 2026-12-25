#!/usr/bin/env python3
"""Seal-prep for parcel 11 slice 11u: MLow pitch encoder.

Numbering is assigned at integration, after the 11s and
11t seals, so by default this only writes the fixture
with provisional ids (P11-11u-NN) and touches nothing
else. Integration, once the prefix is known:

    python3 seal_11u.py --apply --prefix <checks before 11u> \
        --slices 11a+...+11u \
        --counts "445 in 11a, ..., 14 in 11u"

which appends to checks.json/checks.md append-only after
the prefix and regenerates MANIFEST.json/MANIFEST.sha256.
Then wire run_11u.py into checks/run_checks.py (dispatch
list, total assert, summary line), append the coverage,
contract README, parcel README and DECISIONS sealed
entries with the assigned range, and rerun the parcel
verifier. Cases are computed by models_11u.py
independently of the candidate; the real pitch seed
fields ride in the fixture from the sealed 11p fixture.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from models_11e import RangeEncoder
from models_11u import (
    CASES, PIN, add, calc_c_e2, calc_e1_extended,
    default_state, downsample, ec_encode_bits,
    encode_lags_bits, encode_lags_wire, get_maxi,
    get_maxi_k, hp_filter, lagind_cache_slot,
    lags_predictor_after, pitch, pitch_with_search,
    prev_lag_bias, real_tables, spectral_harm_cached,
    sumdeltas, synthetic_f2, synthetic_signal,
    synthetic_tables, upsamp_c_core, upsamp_c_fast,
    upsamp_e_core, upsamp_e_fast,
)
from models_11g import build_f2w

ROOT = Path(__file__).resolve().parents[4]
CONTRACT = ROOT / "contract" / "sealed" / "parcel11"


def real_seed() -> dict:
    fixture = json.loads(
        (CONTRACT / "fixtures" / "voip11p.json").read_text())
    for case in fixture["cases"]:
        if case["kind"] == "real_seed_build":
            return case["seed"]
    raise ValueError("real pitch seed not in 11p fixture")


def spots(values, indices):
    return [values[i] for i in indices]


def pitch_case(kind, desc, tab, period, state=None,
               search=None, coded=True):
    st = dict(state) if state else default_state()
    sig = synthetic_signal(period)
    f2 = synthetic_f2()
    if search:
        result = pitch_with_search(tab, st, sig, f2, coded,
                                   search)
    else:
        result = pitch(tab, st, sig, f2, coded)
    add(kind, desc, period=period, coded=coded,
        state=state, search=search, expected=result,
        state_after=st)
    return result


def build_cases() -> dict:
    CASES.clear()
    tab = synthetic_tables()
    sig = synthetic_signal(80)
    f2 = synthetic_f2()

    add("constants11u", "mlow pitch encoder constants")
    hp = hp_filter(sig)
    stage1 = [0.0] * (659 + 7 + 64)
    stage1[7:7 + 659] = hp
    ds = downsample(stage1, 666)
    add("helpers", "pitch hp downsample maxi slot deltas",
        hp_spots=spots(hp, (0, 1, 2, 100, 400, 658)),
        ds_len=len(ds),
        ds_spots=spots(ds, (0, 1, 50, 200, 325)),
        maxi=get_maxi([0.5, 2.0, 2.0, 1.0]),
        maxi_k=get_maxi_k([0.5, 2.0, 2.0, 1.0, -3.0], 4),
        slots=[lagind_cache_slot(*t) for t in
               [(0, 1, 0), (7, 4, 8), (0, 8, 0), (8, 1, 0),
                (0, 0, 0), (0, 1, 9)]],
        sumdeltas=sumdeltas([1, 4, 2, 2, 9], 5),
        ec_bits=[ec_encode_bits(*t) for t in
                 [(0, 50, 100), (50, 50, 100),
                  (10, 11, 32767), (0, 1, 64)]])
    e1 = calc_e1_extended(ds, len(ds), 8, 10, 166, 20)
    cbuf = [0.0] * (157 * 8)
    e2 = [0.0] * 8
    calc_c_e2(cbuf, e2, ds, len(ds), 8)
    add("e1_c_e2", "pitch stage1 e1 c e2",
        e1_len=len(e1),
        e1_spots=spots(e1, (0, 1, 100, 296)),
        c_spots=spots(cbuf, (0, 1, 156, 157, 700, 1255)),
        e2=e2)
    ebuf = [((i * 37) % 101 - 50) / 25.0
            for i in range(2 * 312 + 64)]
    ebuf_in = list(ebuf)
    mp_e, nl_e = upsamp_e_fast(ebuf, 2, 10, 157)
    cbuf2 = [((i * 53) % 97 - 48) / 24.0
             for i in range(2 * 312 + 64)]
    mp_c, nl_c = upsamp_c_fast(cbuf2, 2, 10, 157)
    core = [((i * 29) % 61 - 30) / 15.0 for i in range(128)]
    upsamp_e_core(core, 31, 63, 32)
    core_c = [((i * 31) % 59 - 29) / 14.0
              for i in range(128)]
    upsamp_c_core(core_c, 35, 71, 32)
    add("upsamp", "pitch upsamp e c fast and core",
        e_minpitch=mp_e, e_numlags=nl_e,
        e_spots=spots(ebuf, (0, 1, 100, 311, 400, 623)),
        c_minpitch=mp_c, c_numlags=nl_c,
        c_spots=spots(cbuf2, (0, 1, 100, 305, 400, 611)),
        core_e_spots=spots(core, (0, 1, 32, 62, 63)),
        core_c_spots=spots(core_c, (0, 8, 40, 70, 71)))
    laginds = [64, 64, 64, 64, 128, 128, 128, 128]
    add("lags_bits", "pitch encode lags bits synthetic",
        laginds=laginds,
        bits=[encode_lags_bits(tab, 1, laginds, -1, -1, 1),
              encode_lags_bits(tab, 1, laginds, 0, 10, 1),
              encode_lags_bits(tab, 1, laginds, 0, 10, 0),
              encode_lags_bits(tab, 2,
                               [128, 128, 192, 192, 256,
                                256, 256, 256], -1, -1, 2),
              encode_lags_bits(tab, 3,
                               [192, 192, 256, 256, 320, 320,
                                320, 320], 1, 70, 1)],
        calls=[[1, -1, -1, 1], [1, 0, 10, 1], [1, 0, 10, 0],
               [2, -1, -1, 2], [3, 1, 70, 1]],
        call_laginds=[laginds, laginds, laginds,
                      [128, 128, 192, 192, 256, 256,
                       256, 256],
                      [192, 192, 256, 256, 320, 320,
                       320, 320]])
    wire = []
    for bsx, prev_blk, prev_idx, mode in [(1, -1, -1, 1),
                                          (1, 0, 10, 1),
                                          (3, 1, 70, 0)]:
        enc = RangeEncoder(64)
        li = laginds if bsx == 1 else [192, 192, 256, 256,
                                       320, 320, 320, 320]
        encode_lags_wire(tab, enc, bsx, li, prev_blk,
                         prev_idx, mode)
        enc.done()
        wire.append({"bsx": bsx, "laginds": li,
                     "prev_lagblk": prev_blk,
                     "prev_lagidx": prev_idx, "mode": mode,
                     "bytes": enc.buf[:enc.consumed()],
                     "consumed": enc.consumed(),
                     "err": enc.err})
    add("lags_wire", "pitch encode lags wire synthetic",
        wire=wire)
    st = {"prev_lag": 80.0, "prev_pitch_corr": 0.9,
          "prev_lagblk": 1, "prev_lagidx": 96}
    f2w = build_f2w(f2)
    hs1, cache1 = spectral_harm_cached(80.0, f2w,
                                       [0.0] * 50, True)
    hs2, cache2 = spectral_harm_cached(80.0, f2w, cache1,
                                       False)
    add("predictor_bias_harm",
        "pitch predictor prev bias harm cache",
        predictor=lags_predictor_after(tab, 1, laginds),
        laginds=laginds,
        bias=[prev_lag_bias(st, lag, 0.7)
              for lag in (80.0, 84.0, 120.0, 40.0)],
        harm=[hs1, hs2],
        harm_cache_spots=spots(cache2, (0, 10, 20, 49)))
    pitch_case("pitch_synth", "pitch unvoiced synthetic",
               tab, 80, coded=False)
    pitch_case("pitch_synth", "pitch voiced synthetic 80",
               tab, 80)
    pitch_case("pitch_synth",
               "pitch voiced synthetic 53 prev state", tab,
               53, state={"prev_lag": 60.0,
                          "prev_pitch_corr": 0.5,
                          "prev_lagblk": 1,
                          "prev_lagidx": 70})
    pitch_case("pitch_synth_search",
               "pitch low complexity low rate synthetic",
               tab, 80,
               search={"survivors": 4,
                       "low_complexity": True,
                       "low_rate": True,
                       "previous_weight": 0.7,
                       "delta_weight": 0.3})
    seed = real_seed()
    rtab = real_tables(seed)
    pitch_case("pitch_real", "pitch voiced real tables 80",
               rtab, 80)
    result = pitch_case(
        "pitch_real_search",
        "pitch real tables 120 capture search", rtab, 120,
        state={"prev_lag": 100.0, "prev_pitch_corr": 0.8,
               "prev_lagblk": 2, "prev_lagidx": 150},
        search={"survivors": 24, "low_complexity": False,
                "low_rate": False,
                "previous_weight": 0.7981,
                "delta_weight": 0.1439})
    enc = RangeEncoder(64)
    encode_lags_wire(rtab, enc, result["blockseg_idx"],
                     result["laginds"], 2, 150, 1)
    enc.done()
    add("lags_wire_real",
        "pitch encode lags wire real contour",
        bsx=result["blockseg_idx"],
        laginds=result["laginds"], prev_lagblk=2,
        prev_lagidx=150, mode=1,
        bytes=enc.buf[:enc.consumed()],
        consumed=enc.consumed(), err=enc.err,
        bits=encode_lags_bits(rtab, result["blockseg_idx"],
                              result["laginds"], 2, 150, 1),
        predictor=lags_predictor_after(
            rtab, result["blockseg_idx"], result["laginds"]))
    return seed


def fixture_doc(prefix: int | None) -> dict:
    seed = build_cases()
    cases = []
    for n, case in enumerate(CASES, 1):
        case = dict(case)
        case["n"] = n
        case["id"] = f"P11-{prefix + n:04d}" if prefix \
            else f"P11-11u-{n:02d}"
        cases.append(case)
    return {"contract": "parcel11", "slice": "11u",
            "oracle_commit": PIN, "blood": "0.0.22",
            "prefix": prefix, "real_seed": seed,
            "cases": cases}


def apply_seal(prefix: int, slices: str, counts: str) -> int:
    doc_fixture = fixture_doc(prefix)
    cases = doc_fixture["cases"]
    checks_path = CONTRACT / "checks.json"
    existing = json.loads(checks_path.read_text())
    prefix_checks = existing["checks"][:prefix]
    assert len(prefix_checks) == prefix
    assert prefix_checks[-1]["id"] == f"P11-{prefix:04d}", \
        prefix_checks[-1]
    (CONTRACT / "fixtures" / "voip11u.json").write_text(
        json.dumps(doc_fixture, indent=1, sort_keys=True)
        + "\n")
    checks = prefix_checks + [
        {"id": c["id"], "kind": c["kind"], "desc": c["desc"]}
        for c in cases]
    doc = dict(existing)
    doc.update(slice=slices, total=len(checks),
               count=len(checks), checks=checks)
    assert doc["checks"][:prefix] == prefix_checks
    checks_path.write_text(
        json.dumps(doc, indent=1, sort_keys=True) + "\n")
    lines = (CONTRACT / "checks.md").read_text().splitlines()
    if "## Slice 11u" in lines:
        lines = lines[:lines.index("## Slice 11u")]
    while lines and lines[-1] == "":
        lines.pop()
    lines[0] = f"# Parcel 11 slices {slices} sealed checks"
    lines[2] = f"{len(checks)} checks ({counts})."
    lines += ["", "## Slice 11u", "",
              f"Total: {len(checks)} "
              f"(appended {len(cases)} after "
              f"P11-{prefix:04d})", ""]
    for case in cases:
        lines.append(
            f"- {case['id']} {case['kind']}: {case['desc']}")
    (CONTRACT / "checks.md").write_text("\n".join(lines) + "\n")
    files = []
    for path in sorted(CONTRACT.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(CONTRACT).as_posix()
        if rel in ("MANIFEST.json", "MANIFEST.sha256"):
            continue
        if "__pycache__" in rel:
            continue
        raw = path.read_bytes()
        files.append({"bytes": len(raw), "path": rel,
                      "sha256": hashlib.sha256(raw).hexdigest()})
    manifest = {"blood": "0.0.22",
                "checks": ["checks/run_checks.py"],
                "file_count": len(files), "files": files,
                "oracle_pin": PIN, "parcel": "parcel11",
                "slice": slices}
    manifest_path = CONTRACT / "MANIFEST.json"
    manifest_path.write_text(
        json.dumps(manifest, indent=1, sort_keys=True) + "\n")
    companion = {f["path"]: f["sha256"] for f in files}
    companion["MANIFEST.json"] = hashlib.sha256(
        manifest_path.read_bytes()).hexdigest()
    (CONTRACT / "MANIFEST.sha256").write_text(
        "".join(f"{digest}  {rel}\n"
                for rel, digest in sorted(companion.items())))
    print(f"sealed {len(checks)} checks "
          f"({len(cases)} appended), "
          f"{len(files)} manifest entries")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__.splitlines()[0])
    ap.add_argument("--prefix", type=int, default=None,
                    help="checks sealed before 11u")
    ap.add_argument("--slices", default=None,
                    help="slice list, e.g. 11a+...+11u")
    ap.add_argument("--counts", default=None,
                    help="per-slice counts for checks.md")
    ap.add_argument("--apply", action="store_true",
                    help="append to checks.json/checks.md and "
                         "regenerate the manifest")
    args = ap.parse_args()
    if args.apply:
        if args.prefix is None or not args.slices \
                or not args.counts:
            ap.error("--apply needs --prefix, --slices and "
                     "--counts")
        return apply_seal(args.prefix, args.slices,
                          args.counts)
    doc = fixture_doc(args.prefix)
    (CONTRACT / "fixtures" / "voip11u.json").write_text(
        json.dumps(doc, indent=1, sort_keys=True) + "\n")
    print(f"fixture only: {len(doc['cases'])} cases, "
          f"ids {doc['cases'][0]['id']}.."
          f"{doc['cases'][-1]['id']}; checks.json, "
          f"MANIFEST and run_checks untouched")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
