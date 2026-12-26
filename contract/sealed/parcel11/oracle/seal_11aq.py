#!/usr/bin/env python3
"""Seal-prep for parcel 11 slice 11aq: MLow capture
quality against the reference decode.

Numbering is assigned at integration, after the 11ap seal,
so by default this only writes the fixture with
provisional ids (P11-11aq-NN) and touches nothing else.
Integration, once the prefix is known:

    python3 seal_11aq.py --apply --prefix <checks before 11aq> \\
        --slices 11a+...+11aq \\
        --counts "445 in 11a, ..., 14 in 11aq"

which appends to checks.json/checks.md append-only after
the prefix and regenerates MANIFEST.json/MANIFEST.sha256.
Then wire run_11aq.py into checks/run_checks.py (dispatch
list, total assert, summary line), append the coverage,
contract README, parcel README and DECISIONS sealed
entries with the assigned range, and rerun the parcel
verifier. Cases are computed by models_11aq.py
independently of the candidate.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

from models_11aq import (FRAMES, PIN, REF_BAND,
    REF_LEN, REF_PACKET_RMS, REF_RMS)

ROOT = Path(__file__).resolve().parents[4]
CONTRACT = ROOT / "contract" / "sealed" / "parcel11"
CASES = []


def add(kind, desc, **kw):
    CASES.append({"kind": kind, "desc": desc, **kw})









def build_cases() -> None:
    add("constants11aq", "mlow capture constants",
        frames=len(FRAMES), ref_len=REF_LEN)
    add("capture_len", "capture decode length")
    add("capture_rms", "capture rms band")
    add("capture_gap", "capture gap fraction")
    add("capture_band_hi", "capture hi band ratio")
    add("capture_band_lo", "capture lo band ratio")
    add("capture_envelope", "capture envelope corr")
    add("capture_quiet", "capture quiet packets")
    add("metrics_gap_silence", "gap silence")
    add("metrics_gap_active", "gap active")
    add("metrics_goertzel", "goertzel tone")
    add("metrics_band", "band tone")
    add("metrics_packet_rms", "packet rms")
    add("capture_repeat", "capture repeat rms")


def fixture_doc(prefix: int | None) -> dict:
    build_cases()
    cases = []
    for n, case in enumerate(CASES, 1):
        case = dict(case)
        case["n"] = n
        case["id"] = f"P11-{prefix + n:04d}" if prefix \
            else f"P11-11aq-{n:02d}"
        cases.append(case)
    return {"contract": "parcel11", "slice": "11aq",
            "oracle_commit": PIN, "blood": "0.0.22",
            "prefix": prefix, "frames": FRAMES, "ref_rms": REF_RMS,
            "ref_band": REF_BAND,
            "ref_packet_rms": REF_PACKET_RMS, "cases": cases}


def apply_seal(prefix: int, slices: str, counts: str) -> int:
    doc_fixture = fixture_doc(prefix)
    cases = doc_fixture["cases"]
    checks_path = CONTRACT / "checks.json"
    existing = json.loads(checks_path.read_text())
    prefix_checks = existing["checks"][:prefix]
    assert len(prefix_checks) == prefix
    assert prefix_checks[-1]["id"] == f"P11-{prefix:04d}", \
        prefix_checks[-1]
    (CONTRACT / "fixtures" / "voip11aq.json").write_text(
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
    if "## Slice 11aq" in lines:
        lines = lines[:lines.index("## Slice 11aq")]
    while lines and lines[-1] == "":
        lines.pop()
    lines[0] = f"# Parcel 11 slices {slices} sealed checks"
    lines[2] = f"{len(checks)} checks ({counts})."
    lines += ["", "## Slice 11aq", "",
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
                    help="checks sealed before 11aq")
    ap.add_argument("--slices", default=None,
                    help="slice list, e.g. 11a+...+11aq")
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
    (CONTRACT / "fixtures" / "voip11aq.json").write_text(
        json.dumps(doc, indent=1, sort_keys=True) + "\n")
    print(f"fixture only: {len(doc['cases'])} cases, "
          f"ids {doc['cases'][0]['id']}.."
          f"{doc['cases'][-1]['id']}; checks.json, "
          f"MANIFEST and run_checks untouched")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
