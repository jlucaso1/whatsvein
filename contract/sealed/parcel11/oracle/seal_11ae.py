#!/usr/bin/env python3
"""Seal-prep for parcel 11 slice 11ae: MLow CELP
analysis candidates (analysis.rs tier 3).

Numbering is assigned at integration, after the 11x seal,
so by default this only writes the fixture with
provisional ids (P11-11ae-NN) and touches nothing else.
Integration, once the prefix is known:

    python3 seal_11ae.py --apply --prefix <checks before 11ae> \\
        --slices 11a+...+11ae \\
        --counts "445 in 11a, ..., 14 in 11ae"

which appends to checks.json/checks.md append-only after
the prefix and regenerates MANIFEST.json/MANIFEST.sha256.
Then wire run_11ae.py into checks/run_checks.py (dispatch
list, total assert, summary line), append the coverage,
contract README, parcel README and DECISIONS sealed
entries with the assigned range, and rerun the parcel
verifier. Cases are computed by models_11ae.py
independently of the candidate.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

from models_11ab import lsf_fixture
from models_11ad import (
    CelpFrameCtx, compute_perc_corrs, hp_fixture,
    predcoef_fixture, voiced_decision_for_lag,
)
from models_11x import signal
from models_11ae import (
    PIN, unvoiced_candidate, voiced_candidate,
)

ROOT = Path(__file__).resolve().parents[4]
CONTRACT = ROOT / "contract" / "sealed" / "parcel11"
CASES = []


def add(kind, desc, **kw):
    CASES.append({"kind": kind, "desc": desc, **kw})


def fe_fixture(prev=False, intf=0):
    return {"a": predcoef_fixture(),
            "nlsf": lsf_fixture(),
            "prev_lsfq": [x * 0.95
                          for x in lsf_fixture()]
            if prev else [],
            "prev_voiced": prev, "intf": intf}


def cand_case(kind, desc, cand):
    add(kind, desc, stage1=cand["stage1"],
        grid=cand["grid"], qsym=cand["qsym"],
        silent=cand["silent"],
        total=cand["ip"]["pulses"]["total"],
        subfr=cand["ip"]["pulses"]["subfr"],
        mag_runs=cand["ip"]["pulses"]["mag_runs"],
        extra=cand["ip"]["lsf"]["extra"],
        gains=cand["ip"]["gains"],
        gain_q=cand["gain_q"],
        pitch_gain=cand["ip"]["pitch"]["gain_idx"],
        pitch_filt=cand["ip"]["pitch"]["filt_idx"],
        pulse_sum=sum(cand["pulse_vec"]))


def uv_case(kind, desc, scale, prev=False, intf=0,
            coded=True):
    cs = CelpFrameCtx(hp_fixture(), intf=intf,
                      coded=coded)
    cs.perc_corrs = compute_perc_corrs(cs)
    win = [x * scale for x in signal(336)]
    cand = unvoiced_candidate(
        win, win, lsf_fixture(),
        fe_fixture(prev, intf), cs)
    cand_case(kind, desc, cand)
    CASES[-1]["scale"] = scale
    CASES[-1]["prev"] = prev
    CASES[-1]["intf"] = intf
    CASES[-1]["coded"] = coded


def v_case(kind, desc, laginds, scale, prev=False,
           intf=0):
    cs = CelpFrameCtx(hp_fixture(), intf=intf)
    cs.perc_corrs = compute_perc_corrs(cs)
    vd = voiced_decision_for_lag(0, laginds, cs)
    win = [x * scale for x in signal(336)]
    cand = voiced_candidate(
        win, lsf_fixture(), fe_fixture(prev, intf),
        cs, vd)
    cand_case(kind, desc, cand)
    CASES[-1]["laginds"] = laginds
    CASES[-1]["scale"] = scale
    CASES[-1]["prev"] = prev
    CASES[-1]["intf"] = intf


def build_cases() -> None:
    CASES.clear()
    uv_case("uv", "mlow analysis unvoiced candidate", 1.0)
    uv_case("uv_quiet",
            "mlow analysis unvoiced quiet", 0.01)
    uv_case("uv_loud", "mlow analysis unvoiced loud", 10.0)
    uv_case("uv_silent",
            "mlow analysis unvoiced silent", 0.0)
    uv_case("uv_prev", "mlow analysis unvoiced prev",
            1.0, prev=True, intf=1)
    uv_case("uv_inactive",
            "mlow analysis unvoiced inactive", 1.0,
            coded=False)
    uv_case("uv_intf2", "mlow analysis unvoiced intf2",
            1.0, intf=2)
    v_case("v", "mlow analysis voiced candidate",
           [10, 20, 30, 40, 50, 60, 70, 80], 1.0)
    v_case("v_flat", "mlow analysis voiced flat lag",
           [40] * 8, 1.0)
    v_case("v_quiet", "mlow analysis voiced quiet",
           [10, 20, 30, 40, 50, 60, 70, 80], 0.01)
    v_case("v_loud", "mlow analysis voiced loud",
           [10, 20, 30, 40, 50, 60, 70, 80], 10.0)
    v_case("v_prev", "mlow analysis voiced prev",
           [10, 20, 30, 40, 50, 60, 70, 80], 1.0,
           prev=True, intf=1)
    v_case("v_long", "mlow analysis voiced long lag",
           [200] * 8, 1.0)
    v_case("v_short", "mlow analysis voiced short lag",
           [0] * 8, 1.0)


def fixture_doc(prefix: int | None) -> dict:
    build_cases()
    cases = []
    for n, case in enumerate(CASES, 1):
        case = dict(case)
        case["n"] = n
        case["id"] = f"P11-{prefix + n:04d}" if prefix \
            else f"P11-11ae-{n:02d}"
        cases.append(case)
    return {"contract": "parcel11", "slice": "11ae",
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
    (CONTRACT / "fixtures" / "voip11ae.json").write_text(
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
    if "## Slice 11ae" in lines:
        lines = lines[:lines.index("## Slice 11ae")]
    while lines and lines[-1] == "":
        lines.pop()
    lines[0] = f"# Parcel 11 slices {slices} sealed checks"
    lines[2] = f"{len(checks)} checks ({counts})."
    lines += ["", "## Slice 11ae", "",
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
                    help="checks sealed before 11ae")
    ap.add_argument("--slices", default=None,
                    help="slice list, e.g. 11a+...+11ae")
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
    (CONTRACT / "fixtures" / "voip11ae.json").write_text(
        json.dumps(doc, indent=1, sort_keys=True) + "\n")
    print(f"fixture only: {len(doc['cases'])} cases, "
          f"ids {doc['cases'][0]['id']}.."
          f"{doc['cases'][-1]['id']}; checks.json, "
          f"MANIFEST and run_checks untouched")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
