#!/usr/bin/env python3
"""Seal-prep for parcel 11 slice 11aw: live TURN/STUN
relay against the independent server oracle.

Numbering is assigned at integration, after the 11av seal,
so by default this only writes the fixture with
provisional ids (P11-11aw-NN) and touches nothing else.
Integration, once the prefix is known:

    python3 seal_11aw.py --apply --prefix <checks before 11aw> \\
        --slices 11a+...+11aw \\
        --counts "445 in 11a, ..., 14 in 11aw"

which appends to checks.json/checks.md append-only after
the prefix and regenerates MANIFEST.json/MANIFEST.sha256.
Then wire run_11aw.py into checks/run_checks.py (dispatch
list, total assert, summary line), append the coverage,
contract README, parcel README and DECISIONS sealed
entries with the assigned range, and rerun the parcel
verifier. Cases are computed by models_11aw.py
independently of the candidate.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

from models_11aw import (CHANNEL_BIND_ERROR, CHANNEL_NUMBER,
    LARGE_PAYLOAD_LEN, MAX_CHALLENGES, PAYLOAD,
    PERMISSION_ERROR, PIN, REFRESH_ERROR)

ROOT = Path(__file__).resolve().parents[4]
CONTRACT = ROOT / "contract" / "sealed" / "parcel11"
CASES = []


def add(kind, desc, **kw):
    CASES.append({"kind": kind, "desc": desc, **kw})









def build_cases() -> None:
    add("constants11aw", "live turn constants",
        refresh_error=REFRESH_ERROR,
        permission_error=PERMISSION_ERROR,
        channel_error=CHANNEL_BIND_ERROR,
        max_challenges=MAX_CHALLENGES)
    add("binding_live", "stun binding against live server")
    add("allocate_challenge",
        "turn allocate 401 challenge then granted")
    add("allocate_wrong_password",
        "turn allocate wrong password refused")
    add("allocate_stale_nonce",
        "turn allocate 438 stale nonce retry")
    add("allocate_lifetime_cap",
        "turn allocate lifetime capped by server")
    add("relay_indication",
        "turn send data indication relay echo")
    add("relay_channel", "turn channel data relay echo")
    add("relay_refresh_delete",
        "turn refresh delete then 437")
    add("consent_gate",
        "peer data before permission dropped")
    add("expiry_live",
        "turn allocation expiry then refresh 437")
    add("bad_channel_number",
        "turn channel bind bad number refused locally")
    add("tamper_integrity",
        "allocate success bad integrity rejected")
    add("tamper_fingerprint",
        "binding success bad fingerprint rejected")
    add("relay_large_payload",
        "turn relay 4000 byte payload both ways",
        length=LARGE_PAYLOAD_LEN)
    add("relay_payload_exact",
        "turn relay payload and peer exact",
        payload=PAYLOAD, channel=CHANNEL_NUMBER)


def fixture_doc(prefix: int | None) -> dict:
    build_cases()
    cases = []
    for n, case in enumerate(CASES, 1):
        case = dict(case)
        case["n"] = n
        case["id"] = f"P11-{prefix + n:04d}" if prefix \
            else f"P11-11aw-{n:02d}"
        cases.append(case)
    return {"contract": "parcel11", "slice": "11aw",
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
    (CONTRACT / "fixtures" / "voip11aw.json").write_text(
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
    if "## Slice 11aw" in lines:
        lines = lines[:lines.index("## Slice 11aw")]
    while lines and lines[-1] == "":
        lines.pop()
    lines[0] = f"# Parcel 11 slices {slices} sealed checks"
    lines[2] = f"{len(checks)} checks ({counts})."
    lines += ["", "## Slice 11aw", "",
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
                    help="checks sealed before 11aw")
    ap.add_argument("--slices", default=None,
                    help="slice list, e.g. 11a+...+11aw")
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
    (CONTRACT / "fixtures" / "voip11aw.json").write_text(
        json.dumps(doc, indent=1, sort_keys=True) + "\n")
    print(f"fixture only: {len(doc['cases'])} cases, "
          f"ids {doc['cases'][0]['id']}.."
          f"{doc['cases'][-1]['id']}; checks.json, "
          f"MANIFEST and run_checks untouched")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
