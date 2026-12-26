#!/usr/bin/env python3
"""Seal-prep for parcel 11 slice 11at: transport
loopback interop over real UDP sockets.

Numbering is assigned at integration, after the 11aq seal,
so by default this only writes the fixture with
provisional ids (P11-11at-NN) and touches nothing else.
Integration, once the prefix is known:

    python3 seal_11at.py --apply --prefix <checks before 11at> \\
        --slices 11a+...+11at \\
        --counts "445 in 11a, ..., 14 in 11at"

which appends to checks.json/checks.md append-only after
the prefix and regenerates MANIFEST.json/MANIFEST.sha256.
Then wire run_11at.py into checks/run_checks.py (dispatch
list, total assert, summary line), append the coverage,
contract README, parcel README and DECISIONS sealed
entries with the assigned range, and rerun the parcel
verifier. Cases are computed by models_11at.py
independently of the candidate.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

from models_11at import (DTLS_FLIGHTS, PIN,
    RELAY_DATAGRAM_BUF, SCTP_VTAG, TURN_CHANNEL)

ROOT = Path(__file__).resolve().parents[4]
CONTRACT = ROOT / "contract" / "sealed" / "parcel11"
CASES = []


def add(kind, desc, **kw):
    CASES.append({"kind": kind, "desc": desc, **kw})









def build_cases() -> None:
    add("constants11at", "transport loopback constants",
        buf=RELAY_DATAGRAM_BUF, channel=TURN_CHANNEL,
        vtag=SCTP_VTAG, flights=DTLS_FLIGHTS)
    add("dtls_established", "dtls loopback established")
    add("dtls_flights", "dtls loopback flight count")
    add("dtls_srtp_keys", "dtls loopback srtp keys match")
    add("dtls_app_cs", "dtls app data client to server")
    add("dtls_app_sc", "dtls app data server to client")
    add("ice_request_echo", "ice binding request echo")
    add("ice_request_integrity", "ice request integrity")
    add("ice_success_mapped", "ice success xor mapped")
    add("turn_channel_echo", "turn channel data echo")
    add("turn_channel_parse", "turn channel data parse")
    add("sctp_echo_checksum", "sctp packet echo checksum")
    add("sctp_parse", "sctp packet parse after echo")
    add("udp_echo_large", "udp echo 4000 byte datagram")


def fixture_doc(prefix: int | None) -> dict:
    build_cases()
    cases = []
    for n, case in enumerate(CASES, 1):
        case = dict(case)
        case["n"] = n
        case["id"] = f"P11-{prefix + n:04d}" if prefix \
            else f"P11-11at-{n:02d}"
        cases.append(case)
    return {"contract": "parcel11", "slice": "11at",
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
    (CONTRACT / "fixtures" / "voip11at.json").write_text(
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
    if "## Slice 11at" in lines:
        lines = lines[:lines.index("## Slice 11at")]
    while lines and lines[-1] == "":
        lines.pop()
    lines[0] = f"# Parcel 11 slices {slices} sealed checks"
    lines[2] = f"{len(checks)} checks ({counts})."
    lines += ["", "## Slice 11at", "",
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
                    help="checks sealed before 11at")
    ap.add_argument("--slices", default=None,
                    help="slice list, e.g. 11a+...+11at")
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
    (CONTRACT / "fixtures" / "voip11at.json").write_text(
        json.dumps(doc, indent=1, sort_keys=True) + "\n")
    print(f"fixture only: {len(doc['cases'])} cases, "
          f"ids {doc['cases'][0]['id']}.."
          f"{doc['cases'][-1]['id']}; checks.json, "
          f"MANIFEST and run_checks untouched")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
