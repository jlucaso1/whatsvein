#!/usr/bin/env python3
"""Seal-prep for parcel 11 slice 11y: MLow CELP
delayed-decision FCB search (smpl_celp.rs tier 4).

Numbering is assigned at integration, after the 11x seal,
so by default this only writes the fixture with
provisional ids (P11-11y-NN) and touches nothing else.
Integration, once the prefix is known:

    python3 seal_11y.py --apply --prefix <checks before 11y> \\
        --slices 11a+...+11y \\
        --counts "445 in 11a, ..., 14 in 11y"

which appends to checks.json/checks.md append-only after
the prefix and regenerates MANIFEST.json/MANIFEST.sha256.
Then wire run_11y.py into checks/run_checks.py (dispatch
list, total assert, summary line), append the coverage,
contract README, parcel README and DECISIONS sealed
entries with the assigned range, and rerun the parcel
verifier. Cases are computed by models_11y.py
independently of the candidate.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

from models_11x import signal
from models_11y import (
    PIN, Encoder, check_if_better_deldec,
    check_if_better_deldec_cand, fcb_default,
    fcb_search_deldec, fcb_state_new,
)

ROOT = Path(__file__).resolve().parents[4]
CONTRACT = ROOT / "contract" / "sealed" / "parcel11"
CASES = []


def add(kind, desc, **kw):
    CASES.append({"kind": kind, "desc": desc, **kw})


def deldec_case(kind, desc, perc, sub, sharp, lag, wpp,
                mx, surv_n, zero=False):
    enc = Encoder(perc, sub)
    d = [0.0] * sub if zero else signal(sub)
    out = fcb_search_deldec(
        enc, d, sharp, lag, wpp, mx, [surv_n] * 16)
    add(kind, desc, perc=perc, sub=sub, sharp=sharp,
        lag=lag, wpp=wpp, mx=mx, surv=surv_n, zero=zero,
        pulses=out["pulses"], n_pulses=out["n_pulses"],
        wnrg=out["wnrg"], gain=out["gain_from_search"],
        fcb_wnrg=out["fcb_wnrg"])


def build_cases() -> None:
    CASES.clear()
    deldec_case("deldec_plain", "mlow celp deldec plain",
                32, 80, 0.0, 40, [0.001, 0.001], [4, 12], 4)
    deldec_case("deldec_sharp",
                "mlow celp deldec pitch sharpened",
                32, 80, 0.5, 40, [0.001, 0.001], [4, 12], 4)
    deldec_case("deldec_sharp_lag20",
                "mlow celp deldec sharpened lag 20",
                32, 80, 0.9881, 20, [0.001, 0.001],
                [4, 12], 4)
    deldec_case("deldec_zero", "mlow celp deldec zero",
                32, 80, 0.0, 40, [0.001, 0.001], [4, 12], 4,
                zero=True)
    deldec_case("deldec_max1",
                "mlow celp deldec single pulse budget",
                32, 80, 0.0, 40, [0.001, 0.001], [1, 1], 4)
    deldec_case("deldec_max2",
                "mlow celp deldec two pulse budget",
                32, 80, 0.0, 40, [0.001, 0.001], [2, 2], 4)
    deldec_case("deldec_fec0", "mlow celp deldec fec zero",
                32, 80, 0.0, 40, [0.001, 0.001], [0, 12], 4)
    deldec_case("deldec_sub40",
                "mlow celp deldec subframe 40 perc 10",
                10, 40, 0.0, 20, [0.001, 0.001], [3, 8], 4)
    deldec_case("deldec_sub40_sharp",
                "mlow celp deldec subframe 40 sharpened",
                10, 40, 0.5, 20, [0.001, 0.001], [3, 8], 4)
    deldec_case("deldec_penalty",
                "mlow celp deldec threshold never clears",
                32, 80, 0.0, 40, [20.0, 20.0], [4, 12], 4)
    deldec_case("deldec_surv1",
                "mlow celp deldec one survivor",
                32, 80, 0.0, 40, [0.001, 0.001], [4, 12], 1)
    deldec_case("deldec_surv8",
                "mlow celp deldec eight survivors",
                32, 80, 0.0, 40, [0.001, 0.001], [4, 12], 8)
    deldec_case("deldec_lag_invalid",
                "mlow celp deldec sharpening disabled lag",
                32, 80, 0.5, 80, [0.001, 0.001], [4, 12], 4)
    enc = Encoder(32, 80)
    enc.sc["fcbs"][0] = {
        "wnrg": 5.0, "n_pulses": 2, "pos_new": 3,
        "sign_new": 1.0, "sgntr": 42, "fcb_state_idx": 0}
    enc.sc["states_read"][0]["pulse_positions"][0] = 7
    enc.sc["states_read"][0]["num"][3] = 2.5
    best = [fcb_default(), fcb_state_new()]
    thr1 = check_if_better_deldec(enc, 0, best, 0.0, 1.0)
    best1 = dict(best[0])
    state_pos = best[1]["pulse_positions"][0]
    thr2 = check_if_better_deldec(enc, 0, best, thr1, 1.0)
    enc.sc["fcb_candidates"][0] = {
        "wnrg": 9.0, "n_pulses": 3, "pos_new": 4,
        "sign_new": -1.0, "sgntr": 43, "fcb_state_idx": 0}
    thr3 = check_if_better_deldec_cand(
        enc, 0, best, thr2, 1.0)
    add("check_pair", "mlow celp deldec threshold latch",
        thr=[thr1, thr2, thr3],
        best1_wnrg=best1["wnrg"],
        best1_pos=best1["pos_new"],
        best1_n=best1["n_pulses"],
        state_pos=state_pos,
        best_pos=best[0]["pos_new"],
        best_n=best[0]["n_pulses"],
        best_sign=best[0]["sign_new"])


def fixture_doc(prefix: int | None) -> dict:
    build_cases()
    cases = []
    for n, case in enumerate(CASES, 1):
        case = dict(case)
        case["n"] = n
        case["id"] = f"P11-{prefix + n:04d}" if prefix \
            else f"P11-11y-{n:02d}"
        cases.append(case)
    return {"contract": "parcel11", "slice": "11y",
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
    (CONTRACT / "fixtures" / "voip11y.json").write_text(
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
    if "## Slice 11y" in lines:
        lines = lines[:lines.index("## Slice 11y")]
    while lines and lines[-1] == "":
        lines.pop()
    lines[0] = f"# Parcel 11 slices {slices} sealed checks"
    lines[2] = f"{len(checks)} checks ({counts})."
    lines += ["", "## Slice 11y", "",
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
                    help="checks sealed before 11y")
    ap.add_argument("--slices", default=None,
                    help="slice list, e.g. 11a+...+11y")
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
    (CONTRACT / "fixtures" / "voip11y.json").write_text(
        json.dumps(doc, indent=1, sort_keys=True) + "\n")
    print(f"fixture only: {len(doc['cases'])} cases, "
          f"ids {doc['cases'][0]['id']}.."
          f"{doc['cases'][-1]['id']}; checks.json, "
          f"MANIFEST and run_checks untouched")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
