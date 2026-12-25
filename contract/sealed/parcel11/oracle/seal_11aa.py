#!/usr/bin/env python3
"""Seal-prep for parcel 11 slice 11aa: MLow CELP
encode_subframe (smpl_celp.rs tier 6).

Numbering is assigned at integration, after the 11x seal,
so by default this only writes the fixture with
provisional ids (P11-11aa-NN) and touches nothing else.
Integration, once the prefix is known:

    python3 seal_11aa.py --apply --prefix <checks before 11aa> \\
        --slices 11a+...+11aa \\
        --counts "445 in 11a, ..., 14 in 11aa"

which appends to checks.json/checks.md append-only after
the prefix and regenerates MANIFEST.json/MANIFEST.sha256.
Then wire run_11aa.py into checks/run_checks.py (dispatch
list, total assert, summary line), append the coverage,
contract README, parcel README and DECISIONS sealed
entries with the assigned range, and rerun the parcel
verifier. Cases are computed by models_11aa.py
independently of the candidate.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

from models_11w import tables_build
from models_11aa import (
    PIN, Encoder, encode_subframe, perc_resp_fixture,
    predcoef_fixture, res_fixture,
)

ROOT = Path(__file__).resolve().parents[4]
CONTRACT = ROOT / "contract" / "sealed" / "parcel11"
CASES = []


def add(kind, desc, **kw):
    CASES.append({"kind": kind, "desc": desc, **kw})


TBL = tables_build()


def enc_case(kind, desc, low=False, perc=32, sub=80,
             seed=True, ignore=False, lags=(40.0, 40.0),
             imp=100.0, mx=(4, 12), surv_n=4,
             repeats=1, per_packet=4):
    enc = Encoder(low, perc, sub, per_packet)
    if seed:
        enc.seed_state()
    enc.ignore_zir = ignore
    out = None
    for _ in range(repeats):
        out = encode_subframe(
            enc, TBL, res_fixture(sub),
            predcoef_fixture(), perc_resp_fixture(perc),
            list(lags), [imp, imp], list(mx),
            [surv_n] * 16)
    spots = [s for s in (0, 1, 2, 39, 79) if s < sub]
    add(kind, desc, low=low, perc=perc, sub=sub,
        seed=seed, ignore=ignore, lags=list(lags),
        imp=imp, mx=list(mx), surv=surv_n,
        repeats=repeats, per_packet=per_packet,
        pulses=out["pulses"], n_pulses=out["n_pulses"],
        acb_idx=out["acb_idx"], gain_idx=out["gain_idx"],
        spots=spots,
        exc=[out["exc_lpc"][s] for s in spots],
        prev_acb=enc.prev_acb_idx,
        prev_fcb=enc.prev_fcb_idx,
        subfr_cnt=enc.subfr_cnt, fcbgain=enc.fcbgain,
        acb_state=[enc.acb_state[s]
                   for s in (0, 100, 200, 300)],
        state_wght=[enc.state_wght_buf[s]
                    for s in (0, 16, 80, 95)])


def build_cases() -> None:
    CASES.clear()
    enc_case("voiced_deldec",
             "mlow celp encode voiced deldec")
    enc_case("voiced_greedy",
             "mlow celp encode voiced greedy", surv_n=1)
    enc_case("unvoiced", "mlow celp encode unvoiced",
             seed=False, lags=(0.0, 0.0))
    enc_case("voiced_low", "mlow celp encode voiced low",
             low=True)
    enc_case("ignore_zir", "mlow celp encode ignore zir",
             ignore=True)
    enc_case("sub40", "mlow celp encode sub40 perc10",
             perc=10, sub=40, lags=(20.0, 20.0),
             mx=(3, 8))
    enc_case("frac_lag", "mlow celp encode fractional lag",
             lags=(40.5, 40.5))
    enc_case("lag20", "mlow celp encode lag 20",
             lags=(20.0, 20.0))
    enc_case("zero_budget", "mlow celp encode zero budget",
             mx=(0, 0))
    enc_case("fec_zero", "mlow celp encode fec zero",
             mx=(0, 12))
    enc_case("second_call", "mlow celp encode second call",
             repeats=2)
    enc_case("packet_boundary",
             "mlow celp encode packet boundary",
             repeats=2, per_packet=2)
    enc_case("unvoiced_low",
             "mlow celp encode unvoiced low", low=True,
             seed=False, lags=(0.0, 0.0))
    enc_case("low_importance",
             "mlow celp encode low importance", imp=10.0)


def fixture_doc(prefix: int | None) -> dict:
    build_cases()
    cases = []
    for n, case in enumerate(CASES, 1):
        case = dict(case)
        case["n"] = n
        case["id"] = f"P11-{prefix + n:04d}" if prefix \
            else f"P11-11aa-{n:02d}"
        cases.append(case)
    return {"contract": "parcel11", "slice": "11aa",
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
    (CONTRACT / "fixtures" / "voip11aa.json").write_text(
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
    if "## Slice 11aa" in lines:
        lines = lines[:lines.index("## Slice 11aa")]
    while lines and lines[-1] == "":
        lines.pop()
    lines[0] = f"# Parcel 11 slices {slices} sealed checks"
    lines[2] = f"{len(checks)} checks ({counts})."
    lines += ["", "## Slice 11aa", "",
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
                    help="checks sealed before 11aa")
    ap.add_argument("--slices", default=None,
                    help="slice list, e.g. 11a+...+11aa")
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
    (CONTRACT / "fixtures" / "voip11aa.json").write_text(
        json.dumps(doc, indent=1, sort_keys=True) + "\n")
    print(f"fixture only: {len(doc['cases'])} cases, "
          f"ids {doc['cases'][0]['id']}.."
          f"{doc['cases'][-1]['id']}; checks.json, "
          f"MANIFEST and run_checks untouched")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
