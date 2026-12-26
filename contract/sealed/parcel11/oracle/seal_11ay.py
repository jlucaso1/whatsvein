#!/usr/bin/env python3
"""Seal-prep for parcel 11 slice 11ay: live SCTP
association against the independent stack oracle.

Numbering is assigned at integration, after the 11ax seal,
so by default this only writes the fixture with
provisional ids (P11-11ay-NN) and touches nothing else.
Integration, once the prefix is known:

    python3 seal_11ay.py --apply --prefix <checks before 11ay> \\
        --slices 11a+...+11ay \\
        --counts "445 in 11a, ..., 14 in 11ay"

which appends to checks.json/checks.md append-only after
the prefix and regenerates MANIFEST.json/MANIFEST.sha256.
Then wire run_11ay.py into checks/run_checks.py (dispatch
list, total assert, summary line), append the coverage,
contract README, parcel README and DECISIONS sealed
entries with the assigned range, and rerun the parcel
verifier. Cases are computed by models_11ay.py
independently of the candidate.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

from models_11ay import (COOKIE_LEN, FRAGMENT,
    LARGE_PAYLOAD_LEN, MAX_RETRANSMITS, NEGOTIATED_STREAMS,
    PAYLOAD, PEER_INITIAL_TSN, PEER_TAG, PIN, PORT, RTO_MS,
    STREAMS)

ROOT = Path(__file__).resolve().parents[4]
CONTRACT = ROOT / "contract" / "sealed" / "parcel11"
CASES = []


def add(kind, desc, **kw):
    CASES.append({"kind": kind, "desc": desc, **kw})









def build_cases() -> None:
    add("constants11ay", "live sctp constants",
        port=PORT, rto_ms=RTO_MS,
        max_retransmits=MAX_RETRANSMITS,
        fragment=FRAGMENT, streams=STREAMS)
    add("handshake_established",
        "sctp four way handshake established",
        peer_tag=PEER_TAG,
        peer_initial_tsn=PEER_INITIAL_TSN,
        negotiated=NEGOTIATED_STREAMS,
        cookie_len=COOKIE_LEN)
    add("data_echo_exact", "sctp data echo and sack exact",
        payload=PAYLOAD)
    add("dcep_open_ack", "sctp dcep open ack")
    add("string_and_empty", "sctp string and empty ppi echo")
    add("pipelined_ordered",
        "sctp pipelined ordered messages")
    add("multi_stream", "sctp multiple streams echo")
    add("unordered_delivery", "sctp unordered delivery")
    add("large_fragmented",
        "sctp large message fragmented both ways",
        length=LARGE_PAYLOAD_LEN)
    add("heartbeat_ack", "sctp heartbeat ack exact info")
    add("shutdown_client",
        "sctp graceful shutdown by client")
    add("shutdown_server",
        "sctp graceful shutdown by server")
    add("retransmit_init", "sctp dropped init retransmitted")
    add("retransmit_cookie",
        "sctp dropped cookie echo retransmitted")
    add("retransmit_data", "sctp dropped data retransmitted")
    add("duplicate_echo_dedup",
        "sctp duplicate echo deduped and reported")
    add("reorder_gap_sack",
        "sctp reordered echo gap sack ordered delivery")
    add("bad_checksum_rejected",
        "sctp bad crc init ack rejected and recovered")
    add("wrong_vtag_abort",
        "sctp wrong verification tag abort reflected")
    add("bad_cookie_abort",
        "sctp tampered state cookie refused with abort")
    add("forward_tsn_skip",
        "sctp forward tsn skips dropped data")


def fixture_doc(prefix: int | None) -> dict:
    build_cases()
    cases = []
    for n, case in enumerate(CASES, 1):
        case = dict(case)
        case["n"] = n
        case["id"] = f"P11-{prefix + n:04d}" if prefix \
            else f"P11-11ay-{n:02d}"
        cases.append(case)
    return {"contract": "parcel11", "slice": "11ay",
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
    (CONTRACT / "fixtures" / "voip11ay.json").write_text(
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
    if "## Slice 11ay" in lines:
        lines = lines[:lines.index("## Slice 11ay")]
    while lines and lines[-1] == "":
        lines.pop()
    lines[0] = f"# Parcel 11 slices {slices} sealed checks"
    lines[2] = f"{len(checks)} checks ({counts})."
    lines += ["", "## Slice 11ay", "",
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
                    help="checks sealed before 11ay")
    ap.add_argument("--slices", default=None,
                    help="slice list, e.g. 11a+...+11ay")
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
    (CONTRACT / "fixtures" / "voip11ay.json").write_text(
        json.dumps(doc, indent=1, sort_keys=True) + "\n")
    print(f"fixture only: {len(doc['cases'])} cases, "
          f"ids {doc['cases'][0]['id']}.."
          f"{doc['cases'][-1]['id']}; checks.json, "
          f"MANIFEST and run_checks untouched")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
