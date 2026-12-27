"""Append sealed parcel 9 slice 9i fixtures and checks, then reseal.

Provenance: rules transcribed from the whatsapp-rust oracle at
162a04aa152007cdb9f7fe817dfd8aa6381cc9d2
(src/mediaconn.rs refresh, wacore iq mediaconn parse,
src/download.rs 401 route refresh, wacore appstate_sync
recovery registry and apply_snapshot_recovery). The oracle
was read, not executed. Append-only after P9-626 and
idempotent (9i checks are stripped and re-added).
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
    raw = [
        ("media.status_expiry",
         "true:true:true:false:true:true:30:false:true:true"),
        ("media.parse_sort",
         "auth-1:90:45:p1.example,p0.example,fb.example,"
         "p2.example:w:m:set:media_conn"),
        ("media.parse_refusals",
         "MissingResponseNode|Missing 'auth' attribute in "
         "media_conn response|0:true:0"),
        ("media.begin_join_force",
         "Cached:Leader:Joined:1:Refused"),
        ("media.invalidate_fence",
         "true:true:true:false:true:"
         "mmg.whatsapp.net,mmg-fallback.whatsapp.net"),
        ("media.publish_sequence",
         "false:true:newer:Refreshed:TakeOver"),
        ("media.waiter_outcomes",
         "media_conn refresh failed on a shared attempt: "
         "boom:Refused:TimedOut:TransportGone:ServerRefusal"),
        ("media.driver_refresh",
         "Cached:0:Refreshed:true:true:fresh:2000:1:r2"),
        ("media.driver_failure",
         "Failed:ServerRefusal:warm:Joined:false"),
        ("media.blob_route_refresh",
         "Downloaded:5,5,5:1:2:cdn.example:CacheHit:0:1"),
        ("media.blob_empty_route",
         "Refused:NoHostsAfterRefresh:true:1"),
        ("recovery.proto_roundtrip",
         "42:regular_low:1:6b31:true:false:true"),
        ("recovery.registry_windows",
         "true:false:false:true:true"),
        ("recovery.claim_end_take",
         "Unrequested:Claimed:7:AlreadyAnswering:false:"
         "true:0:regular:1"),
        ("recovery.apply_commit",
         "Applied:2:label_edit,5:2:1:10:true:Stale"),
        ("recovery.stale_first", "Stale:20:20:false"),
        ("recovery.refusals",
         "CollectionMismatch|snapshot recovery names no "
         "collection|MissingVersion|snapshot recovery for "
         "regular_low carries a 3-byte ltHash, not 128|"
         "KeyNotFound:app state key not found: eno"),
        ("recovery.winner_retired",
         "Retired:true:Applied:2:7:8:EmptyRecordIndex:"
         "UnreadableRecordIndex:Retired:5"),
    ]
    return [{"kind": kind, "input": None, "expect": expect}
            for kind, expect in raw]

def main() -> int:
    fx = cases()
    write_json(CONTRACT / "fixtures" / "recovery.json",
               {"cases": fx})
    data = json.loads((CONTRACT / "checks.json").read_text())
    base = [c for c in data["checks"]
            if c["fixture"] != "recovery"]
    assert len(base) == 626, len(base)
    checks = base + [
        {"fixture": "recovery", "id": f"P9-{627 + i}",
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
                     "download, key-request IQ transport; "
                     "slice 9f label and WASA materialization; "
                     "slice 9g label write-back and dispatch; "
                     "slice 9h directory contents; "
                     "slice 9i media-conn refresh and "
                     "snapshot recovery",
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
          f"({len(fx)} in 9i), {len(entries)} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
