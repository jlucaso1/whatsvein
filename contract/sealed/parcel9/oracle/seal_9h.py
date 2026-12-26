"""Append sealed parcel 9 slice 9h fixtures and checks, then reseal.

Provenance: rules transcribed from the whatsapp-rust oracle at
162a04aa152007cdb9f7fe817dfd8aa6381cc9d2
(features/assignments.rs directory model, merge,
parse, apply, roster, write; durable JSON shape). The oracle
was read, not executed. Append-only after P9-608 and
idempotent (9h checks are stripped and re-added).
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
    msg = "invalid app-state request: empty agent ID"
    raw = [
        ("directory.json_shape",
         "{\"agents\":{\"a\":{\"name\":\"Ana\","
         "\"device_id\":0,\"deleted\":false},"
         "\"b\":{\"name\":\"Bee\",\"device_id\":null,"
         "\"deleted\":true}},"
         "\"chats\":{\"1@lid\":\"\","
         "\"2@s.whatsapp.net\":\"a\"},"
         "\"order\":{\"1@lid\":9223372036854775811,"
         "\"2@s.whatsapp.net\":5},\"sequence\":5,"
         "\"pending\":{\"agents\":{},\"chats\":{},"
         "\"order\":{},\"sequence\":1,\"pending\":null}}"),
        ("directory.json_roundtrip", "5:1:true:true"),
        ("directory.json_defaults",
         "0:b:b@7:a@0:none:true"),
        ("directory.json_refusals",
         "missing field `chats`|duplicate field `chats`|"
         "missing field `device_id`|"
         "invalid type for field `device_id`|"
         "invalid type for field `sequence`|"
         "invalid type for field `sequence`|"
         "malformed directory JSON|"
         "invalid type for field `agents`"),
        ("directory.merge_announced",
         "a@2:b@3:a@1:@9223372036854775812:4:New"),
        ("directory.current_alias", "b:false:true:true"),
        ("directory.refresh_rank", "true:c@4:none:@3:4"),
        ("directory.parse_agent",
         "a1:true:Ana:2:true|remove:false:true:true:true"),
        ("directory.parse_chat",
         "12025550111@s.whatsapp.net:a1|clear:none:"
         "true:true:true"),
        ("directory.apply_pending_announce",
         "pending agent:0:false|DeviceAgentUpdate|"
         "agent:a1:Me:true:false:false|"
         "chat:12025550111@s.whatsapp.net:a1:false"),
        ("directory.apply_remove",
         "DeviceAgentUpdate|agent:a1:none:false:true:true:a1@1"),
        ("directory.apply_clear",
         "ChatAssignmentUpdate:true:@2:@9223372036854775810|"
         "chat:9@lid:none:false"),
        ("directory.apply_clear_alt_prep",
         "false:none:@9223372036854775810|0:none:@2"),
        ("directory.assign_mutation",
         "regular:7:0:agentChatAssignment,"
         "12025550111@s.whatsapp.net,:"
         "5b226167656e744368617441737369676e6d656e74222c223132"
         "30323535353031313140732e77686174736170702e6e6574225d:"
         "0880d095ffbc319a02040a026131"),
        ("directory.unassign_blank",
         "082a9a02020a00|" + msg + "|" + msg + "|" + msg),
        ("directory.roster",
         "a:Me:0:false:true|b:Bee:2:true:false|a"),
        ("directory.assigned_chats", "2@lid|0"),
        ("directory.describe_variants", "Ana:true:Bee:false"),
    ]
    return [{"kind": kind, "input": None, "expect": expect}
            for kind, expect in raw]


def main() -> int:
    fx = cases()
    write_json(CONTRACT / "fixtures" / "directory.json",
               {"cases": fx})
    data = json.loads((CONTRACT / "checks.json").read_text())
    base = [c for c in data["checks"]
            if c["fixture"] != "directory"]
    assert len(base) == 608, len(base)
    checks = base + [
        {"fixture": "directory", "id": f"P9-{609 + i}",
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
                     "slice 9h directory contents",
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
          f"({len(fx)} in 9h), {len(entries)} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
