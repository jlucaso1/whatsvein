#!/usr/bin/env python3
"""Append sealed parcel 9 slice 9e fixtures and checks, then reseal.

Provenance: rules transcribed from the whatsapp-rust oracle at
162a04aa152007cdb9f7fe817dfd8aa6381cc9d2 (external blob
reference validation, App State media keys and download
signature, key-request dedup/timeout/partial-retry constants
and peer finalization). The oracle was read, not executed.
Append-only after P9-560 and idempotent (9e checks are
stripped and re-added). Slice policy where the oracle host
layer is unspecified (blob cap, retry budget, cache bounds)
is declared in docs/DECISIONS.md.
"""

from __future__ import annotations

import base64
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONTRACT = HERE.parent
SKIP_DIRS = {"target", ".oracle-target", "__pycache__",
             ".blood", ".git"}


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, sort_keys=True)
                    + "\n", encoding="utf-8")


def cases():
    token = base64.urlsafe_b64encode(
        bytes([2]) * 32).decode().rstrip("=")
    plan_url = (
        "https://mmg.whatsapp.net/v/t62/blob.enc?ccb=11-4"
        f"&token={token}"
        "|https://mmg-fallback.whatsapp.net/v/t62/blob.enc"
        f"?ccb=11-4&token={token}|67108864")
    raw = [
        ("blob.plan_url", plan_url),
        ("blob.plan_refusals",
         "MissingMediaKey:InvalidFileSha256Length:"
         "DeclaredSizeOverCap:OriginChanged:InvalidDirectPath:"
         "InvalidDirectPath:InvalidDirectPath:OriginChanged"),
        ("blob.integrity",
         "EncryptedSha256Mismatch:PlaintextSha256Mismatch:"
         "DeclaredSizeMismatch"),
        ("blob.integrity_mac", "InvalidMac:PayloadTooShort"),
        ("blob.decode_forms", "7:1:0:DecodeFailed"),
        ("blob.download_walk",
         "Downloaded:3:mmg.whatsapp.net:"
         "mmg-fallback.whatsapp.net:1000:5000:true"),
        ("blob.download_stops",
         "RouteRefreshNeeded:1:Refused:1:Refused:1:"
         "Refused:1:Refused:1"),
        ("blob.budget_deadline",
         "BudgetExhausted:8:7:1000:64000:DeadlineExceeded:1"),
        ("blob.cache", "2:true:true:true:CacheHit:0:1"),
        ("key.peers_node",
         "iq:w:sync:app:state:set:5511:1@s.whatsapp.net:"
         "2:2:11000:EmptyKeyIds:NoPeerDevices"),
        ("key.dedup", "Admitted:Deduped:Admitted"),
        ("key.correlation",
         "Refused:UnknownId:Refused:WrongPeer:Refused:Late:"
         "Accepted:Refused:Duplicate:1"),
        ("key.rotation", "Superseded:1:Refused:SupersededId:2"),
        ("key.dispatch",
         "Accepted:PeerFailed:SomePeers:1:req-1:"
         "5511:2@s.whatsapp.net:2:10000"),
        ("key.delivery_expiry",
         "2:FailedAll:app-state key request failed for all "
         "2 peer device(s):PeerFailed"),
        ("key.partial_retry", "SomePeers:Deduped:Admitted:1"),
    ]
    return [{"kind": kind, "input": None, "expect": expect}
            for kind, expect in raw]


def main() -> int:
    fx = cases()
    write_json(CONTRACT / "fixtures" / "transport.json",
               {"cases": fx})
    data = json.loads((CONTRACT / "checks.json").read_text())
    base = [c for c in data["checks"]
            if c["fixture"] != "transport"]
    assert len(base) == 560, len(base)
    checks = base + [
        {"fixture": "transport", "id": f"P9-{561 + i}",
         "index": i, "kind": case["kind"]}
        for i, case in enumerate(fx)]
    ordered = [{"fixture": c["fixture"], "id": c["id"],
                "index": c["index"], "kind": c["kind"]}
               for c in checks]
    (CONTRACT / "checks.json").write_text(
        json.dumps({"checks": ordered}, indent=2) + "\n",
        encoding="utf-8")
    lines = ["# Checks parcel 9", ""]
    lines += [f"- {c['id']} {c['kind']} {c['fixture']}[{c['index']}]"
              for c in checks]
    (CONTRACT / "checks.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8")
    entries = []
    for path in sorted(CONTRACT.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(CONTRACT)
        if any(part in SKIP_DIRS for part in rel.parts):
            continue
        if rel.as_posix() in ("MANIFEST.json",
                              "MANIFEST.sha256"):
            continue
        entries.append({
            "path": rel.as_posix(),
            "bytes": path.stat().st_size,
            "sha256": hashlib.sha256(
                path.read_bytes()).hexdigest()})
    entries.sort(key=lambda e: e["path"])
    manifest = {
        "contract": "parcel9",
        "oracle": {
            "repo": "oxidezap/whatsapp-rust",
            "commit": "162a04aa152007cdb9f7fe817dfd8aa6381cc9d2",
            "crate": "wacore/appstate schemas, validation, "
                     "processor, patch_decode; slice 9d "
                     "appstate_sync, sync_engine/app_state, "
                     "AppSyncStore; slice 9e external blob "
                     "download, key-request IQ transport",
        },
        "blood": "0.0.22",
        "rule": "every file under this directory recursively "
                "is listed here, except MANIFEST.json and "
                "MANIFEST.sha256 themselves; an unlisted "
                "file, a missing file, or a hash mismatch "
                "fails verification before any check runs",
        "file_count": len(entries),
        "total_bytes": sum(e["bytes"] for e in entries),
        "files": entries,
    }
    (CONTRACT / "MANIFEST.json").write_text(
        json.dumps(manifest, indent=1) + "\n",
        encoding="utf-8")
    sha_lines = [f"{e['sha256']}  {e['path']}" for e in entries]
    sha_lines.append(
        f"{hashlib.sha256((CONTRACT / 'MANIFEST.json').read_bytes()).hexdigest()}"
        "  MANIFEST.json")
    (CONTRACT / "MANIFEST.sha256").write_text(
        "\n".join(sorted(
            sha_lines,
            key=lambda line: line.split("  ", 1)[1])) + "\n",
        encoding="utf-8")
    print(f"sealed parcel9: {len(checks)} checks "
          f"({len(fx)} in 9e), {len(entries)} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
