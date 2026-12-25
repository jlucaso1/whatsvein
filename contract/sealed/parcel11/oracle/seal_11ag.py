#!/usr/bin/env python3
"""Seal-prep for parcel 11 slice 11ag: MLow CELP
encoder entropy and shell (encode.rs).

Numbering is assigned at integration, after the 11x seal,
so by default this only writes the fixture with
provisional ids (P11-11ag-NN) and touches nothing else.
Integration, once the prefix is known:

    python3 seal_11ag.py --apply --prefix <checks before 11ag> \\
        --slices 11a+...+11ag \\
        --counts "445 in 11a, ..., 14 in 11ag"

which appends to checks.json/checks.md append-only after
the prefix and regenerates MANIFEST.json/MANIFEST.sha256.
Then wire run_11ag.py into checks/run_checks.py (dispatch
list, total assert, summary line), append the coverage,
contract README, parcel README and DECISIONS sealed
entries with the assigned range, and rerun the parcel
verifier. Cases are computed by models_11ag.py
independently of the candidate.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

from models_11x import signal
from models_11ag import MlowEncoder, PIN

ROOT = Path(__file__).resolve().parents[4]
CONTRACT = ROOT / "contract" / "sealed" / "parcel11"
CASES = []


def add(kind, desc, **kw):
    CASES.append({"kind": kind, "desc": desc, **kw})


def enc_case(kind, desc, scales, i16=False):
    enc = MlowEncoder()
    out = None
    for scale in scales:
        if i16:
            pcm = [int(x * scale * 32768)
                   for x in signal(960)]
            out = enc.encode_i16(pcm)
        else:
            out = enc.encode(
                [x * scale for x in signal(960)])
    add(kind, desc, scales=scales, i16=i16,
        error=out.get("error", ""),
        bytes=out.get("bytes", []))


def build_cases() -> None:
    CASES.clear()
    enc_case("encode", "mlow encoder encode", [1.0])
    enc_case("encode_quiet",
             "mlow encoder quiet", [0.01])
    enc_case("encode_loud", "mlow encoder loud", [10.0])
    enc_case("encode_silent",
             "mlow encoder silent", [0.0])
    enc_case("encode_second",
             "mlow encoder second", [1.0, 1.0])
    enc_case("encode_then_silent",
             "mlow encoder then silent", [1.0, 0.0])
    enc_case("encode_i16", "mlow encoder i16", [1.0],
             i16=True)
    enc_case("encode_i16_quiet",
             "mlow encoder i16 quiet", [0.01], i16=True)
    enc_case("encode_mid", "mlow encoder mid", [0.5])
    enc_case("encode_neg", "mlow encoder negative",
             [-1.0])
    enc_case("encode_tiny", "mlow encoder tiny",
             [0.0001])
    enc_case("encode_third",
             "mlow encoder third", [1.0, 1.0, 1.0])
    enc = MlowEncoder()
    out = enc.encode(signal(10))
    add("encode_length", "mlow encoder frame length",
        scales=[], i16=False, error=out["error"],
        bytes=[], expected=out["expected"],
        got=out["got"])
    enc2 = MlowEncoder()
    enc2.encode(signal(960))
    enc2.reset()
    out2 = enc2.encode(signal(960))
    add("encode_reset", "mlow encoder reset",
        scales=[1.0], i16=False, reset=True,
        error=out2.get("error", ""),
        bytes=out2.get("bytes", []))


def fixture_doc(prefix: int | None) -> dict:
    build_cases()
    cases = []
    for n, case in enumerate(CASES, 1):
        case = dict(case)
        case["n"] = n
        case["id"] = f"P11-{prefix + n:04d}" if prefix \
            else f"P11-11ag-{n:02d}"
        cases.append(case)
    return {"contract": "parcel11", "slice": "11ag",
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
    (CONTRACT / "fixtures" / "voip11ag.json").write_text(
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
    if "## Slice 11ag" in lines:
        lines = lines[:lines.index("## Slice 11ag")]
    while lines and lines[-1] == "":
        lines.pop()
    lines[0] = f"# Parcel 11 slices {slices} sealed checks"
    lines[2] = f"{len(checks)} checks ({counts})."
    lines += ["", "## Slice 11ag", "",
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
                    help="checks sealed before 11ag")
    ap.add_argument("--slices", default=None,
                    help="slice list, e.g. 11a+...+11ag")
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
    (CONTRACT / "fixtures" / "voip11ag.json").write_text(
        json.dumps(doc, indent=1, sort_keys=True) + "\n")
    print(f"fixture only: {len(doc['cases'])} cases, "
          f"ids {doc['cases'][0]['id']}.."
          f"{doc['cases'][-1]['id']}; checks.json, "
          f"MANIFEST and run_checks untouched")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
