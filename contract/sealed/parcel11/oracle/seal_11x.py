#!/usr/bin/env python3
"""Seal-prep for parcel 11 slice 11x: MLow CELP encoder
state and greedy FCB search (smpl_celp.rs).

Numbering is assigned at integration, after the 11w seal,
so by default this only writes the fixture with
provisional ids (P11-11x-NN) and touches nothing else.
Integration, once the prefix is known:

    python3 seal_11x.py --apply --prefix <checks before 11x> \\
        --slices 11a+...+11x \\
        --counts "445 in 11a, ..., 14 in 11x"

which appends to checks.json/checks.md append-only after
the prefix and regenerates MANIFEST.json/MANIFEST.sha256.
Then wire run_11x.py into checks/run_checks.py (dispatch
list, total assert, summary line), append the coverage,
contract README, parcel README and DECISIONS sealed
entries with the assigned range, and rerun the parcel
verifier. Cases are computed by models_11x.py
independently of the candidate.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

from models_11x import (
    PIN, calc_d_abs_and_sign, check_if_better, encoder_new,
    fcb_search, non_zero_range, perc_filt_ma, phi_col_offset,
    phi_fixture, signal,
)

ROOT = Path(__file__).resolve().parents[4]
CONTRACT = ROOT / "contract" / "sealed" / "parcel11"
CASES = []


def add(kind, desc, **kw):
    CASES.append({"kind": kind, "desc": desc, **kw})


def spots(values, indices):
    return [values[i] for i in indices]


def greedy_case(kind, desc, d, perc, sub, wpp, mx,
                prior=None):
    phi, phi_flip = phi_fixture()
    prior = prior or ([0.0, 0.0], [0.0, 0.0], [0.0, 0.0])
    out = fcb_search(d, perc, sub, phi, phi_flip, wpp, mx,
                     *prior)
    add(kind, desc, perc=perc, sub=sub, wpp=wpp, mx=mx,
        prior=[list(p) for p in prior],
        pulses=out["pulses"], n_pulses=out["n_pulses"],
        wnrg=out["wnrg"], gain=out["gain_from_search"],
        fcb_wnrg=out["fcb_wnrg"])


def build_cases() -> None:
    CASES.clear()
    add("constants11x", "mlow celp encoder constants")
    enc = encoder_new(False, 32, 80, 4)
    add("encoder_new_32", "mlow celp encoder new 32 80",
        hanning=spots(enc["hanning_win"], (0, 1, 16, 31)),
        sgntrs=spots(enc["sgntrs"], (0, 1, 2, 159)),
        acb_state_len=enc["acb_state_len"])
    enc10 = encoder_new(True, 10, 40, 2)
    add("encoder_new_10", "mlow celp encoder new ma9",
        hanning=enc10["hanning_win"],
        acb_state_len=enc10["acb_state_len"])
    add("scratch_shapes", "mlow celp scratch shapes")
    add("scratch_ops", "mlow celp search scratch ops")
    d_abs, d_sign = calc_d_abs_and_sign(
        [0.5, 0.0, -0.25, 2.0, -0.0], 5)
    seq = []
    thr = 0.0
    for wnrg, wpp in ((1.0, 0.5), (1.2, 0.5), (3.0, 0.5),
                      (3.0, 0.0), (2.0, -1.0)):
        better, thr = check_if_better(wnrg, thr, wpp)
        seq.append([better, thr])
    add("leaf_helpers", "mlow celp search leaf helpers",
        d_abs=d_abs, d_sign=d_sign, seq=seq,
        offsets=[phi_col_offset(c) for c in (0, 1, 79, 159)],
        ranges=[list(non_zero_range(c, p, s)) for c, p, s in
                ((0, 32, 80), (79, 32, 80), (40, 32, 80),
                 (0, 10, 40), (39, 10, 40), (20, 10, 40))])
    x = signal(128)
    coef = [1.0] + [0.01 * i for i in range(1, 17)]
    coef9 = [0.05 * (i + 1) for i in range(10)]
    add("perc_filt_ma", "mlow celp perc ma dispatch",
        ma=spots(perc_filt_ma(False, x, 32, 32, coef, 17),
                 (0, 1, 31)),
        ma9=spots(perc_filt_ma(True, x, 32, 32, coef9, 10),
                  (0, 1, 31)))
    greedy_case("greedy_main", "mlow celp greedy search",
                signal(80), 32, 80, [0.001, 0.001], [4, 12])
    greedy_case("greedy_fec_capped",
                "mlow celp greedy fec capped",
                signal(80), 32, 80, [0.01, 0.001], [2, 12])
    greedy_case("greedy_zero_zeroed",
                "mlow celp greedy zero target zeroed",
                [0.0] * 80, 32, 80, [0.0, 0.0], [4, 12],
                prior=([7.0, 7.0], [7.0, 7.0], [7.0, 7.0]))
    greedy_case("greedy_prior_kept",
                "mlow celp greedy prior values kept",
                [0.0] * 80, 32, 80, [0.001, 0.001], [4, 12],
                prior=([7.0, 7.0], [7.0, 7.0], [7.0, 7.0]))
    greedy_case("greedy_no_budget",
                "mlow celp greedy first pulse no budget",
                signal(80), 32, 80, [0.001, 0.001], [0, 0])
    greedy_case("greedy_subfr40",
                "mlow celp greedy subframe 40 perc 10",
                signal(40), 10, 40, [0.001, 0.001], [3, 8])
    greedy_case("greedy_never_clears",
                "mlow celp greedy threshold never clears",
                signal(80), 32, 80, [20.0, 20.0], [4, 12])


def fixture_doc(prefix: int | None) -> dict:
    build_cases()
    cases = []
    for n, case in enumerate(CASES, 1):
        case = dict(case)
        case["n"] = n
        case["id"] = f"P11-{prefix + n:04d}" if prefix \
            else f"P11-11x-{n:02d}"
        cases.append(case)
    return {"contract": "parcel11", "slice": "11x",
            "oracle_commit": PIN, "blood": "0.0.22",
            "prefix": prefix, "cases": cases}


def apply_seal(prefix: int, slices: str, counts: str) -> int:
    doc_fixture = fixture_doc(prefix)
    cases = doc_fixture["cases"]
    checks_path = CONTRACT / "checks.json"
    existing = json.loads(checks_path.read_text())
    prefix_checks = existing["checks"][:prefix]
    assert len(prefix_checks) == prefix
    assert prefix_checks[-1]["id"] == f"P11-{prefix:04d}", \
        prefix_checks[-1]
    (CONTRACT / "fixtures" / "voip11x.json").write_text(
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
    if "## Slice 11x" in lines:
        lines = lines[:lines.index("## Slice 11x")]
    while lines and lines[-1] == "":
        lines.pop()
    lines[0] = f"# Parcel 11 slices {slices} sealed checks"
    lines[2] = f"{len(checks)} checks ({counts})."
    lines += ["", "## Slice 11x", "",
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
                    help="checks sealed before 11x")
    ap.add_argument("--slices", default=None,
                    help="slice list, e.g. 11a+...+11x")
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
    (CONTRACT / "fixtures" / "voip11x.json").write_text(
        json.dumps(doc, indent=1, sort_keys=True) + "\n")
    print(f"fixture only: {len(doc['cases'])} cases, "
          f"ids {doc['cases'][0]['id']}.."
          f"{doc['cases'][-1]['id']}; checks.json, "
          f"MANIFEST and run_checks untouched")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
