#!/usr/bin/env python3
"""Seal-prep for parcel 11 slice 11av: external DTLS
peer interop against OpenSSL.

Numbering is assigned at integration, after the 11au seal,
so by default this only writes the fixture with
provisional ids (P11-11av-NN) and touches nothing else.
Integration, once the prefix is known:

    python3 seal_11av.py --apply --prefix <checks before 11av> \\
        --slices 11a+...+11av \\
        --counts "445 in 11a, ..., 14 in 11av"

which appends to checks.json/checks.md append-only after
the prefix and regenerates MANIFEST.json/MANIFEST.sha256.
Then wire run_11av.py into checks/run_checks.py (dispatch
list, total assert, summary line), append the coverage,
contract README, parcel README and DECISIONS sealed
entries with the assigned range, and rerun the parcel
verifier. Cases are computed by models_11av.py
independently of the candidate.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

from models_11av import (CRC32C_CHECK, DATAGRAM_CAP,
    FLIGHT_CAP, MAPPED_IP, MAPPED_PORT, PIN, SRTP_PROFILE,
    STUN_PASSWORD, STUN_REQUEST, STUN_RESPONSE, SUITE)

ROOT = Path(__file__).resolve().parents[4]
CONTRACT = ROOT / "contract" / "sealed" / "parcel11"
CASES = []


def add(kind, desc, **kw):
    CASES.append({"kind": kind, "desc": desc, **kw})









def build_cases() -> None:
    add("constants11av", "external peer constants",
        cap=FLIGHT_CAP, datagrams=DATAGRAM_CAP, suite=SUITE,
        profile=SRTP_PROFILE, crc=CRC32C_CHECK)
    add("openssl_client_established",
        "dtls client vs openssl server")
    add("openssl_client_app",
        "dtls client app data vs openssl")
    add("openssl_client_no_cr",
        "dtls client vs openssl without cert request")
    add("openssl_server_established",
        "dtls server vs openssl client")
    add("openssl_server_app",
        "dtls server app data vs openssl")
    add("openssl_server_no_cert",
        "dtls server vs openssl without client cert")
    add("flight_split", "peer flight split over datagrams")
    add("flight_fragmented",
        "peer flight fragmented certificate")
    add("no_cr_shape",
        "server flight without certificate request")
    add("empty_cert_shape",
        "client flight with empty certificate")
    add("stun_rfc5769_request", "rfc5769 stun sample request",
        request=STUN_REQUEST, password=STUN_PASSWORD)
    add("stun_rfc5769_response",
        "rfc5769 stun sample ipv4 response",
        response=STUN_RESPONSE, password=STUN_PASSWORD,
        ip=MAPPED_IP, port=MAPPED_PORT)
    add("flight_cap_alert", "flight accumulator cap and alert")


def fixture_doc(prefix: int | None) -> dict:
    build_cases()
    cases = []
    for n, case in enumerate(CASES, 1):
        case = dict(case)
        case["n"] = n
        case["id"] = f"P11-{prefix + n:04d}" if prefix \
            else f"P11-11av-{n:02d}"
        cases.append(case)
    return {"contract": "parcel11", "slice": "11av",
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
    (CONTRACT / "fixtures" / "voip11av.json").write_text(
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
    if "## Slice 11av" in lines:
        lines = lines[:lines.index("## Slice 11av")]
    while lines and lines[-1] == "":
        lines.pop()
    lines[0] = f"# Parcel 11 slices {slices} sealed checks"
    lines[2] = f"{len(checks)} checks ({counts})."
    lines += ["", "## Slice 11av", "",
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
                    help="checks sealed before 11av")
    ap.add_argument("--slices", default=None,
                    help="slice list, e.g. 11a+...+11av")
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
    (CONTRACT / "fixtures" / "voip11av.json").write_text(
        json.dumps(doc, indent=1, sort_keys=True) + "\n")
    print(f"fixture only: {len(doc['cases'])} cases, "
          f"ids {doc['cases'][0]['id']}.."
          f"{doc['cases'][-1]['id']}; checks.json, "
          f"MANIFEST and run_checks untouched")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
