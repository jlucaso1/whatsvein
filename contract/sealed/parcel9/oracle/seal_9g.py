"""Append sealed parcel 9 slice 9g fixtures and checks, then reseal.

Provenance: rules transcribed from the whatsapp-rust oracle at
162a04aa152007cdb9f7fe817dfd8aa6381cc9d2
(features/labels.rs write path and inbound dispatch,
build_action_index, SyncActionValue label fields). The oracle
was read, not executed. Append-only after P9-592 and
idempotent (9g checks are stripped and re-added).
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
        ("label.write_create",
         "regular:3:0:label_edit,5,:"
         "5b226c6162656c5f65646974222c2235225d:"
         "0880d095ffbc31720a0a04576f726b10022000"),
        ("label.write_full",
         "082a72280a04576f726b100018ffffffffffffffffff012000"
         "280330013805400048fbffffffffffffffff01"
         ":true:true:false:false"),
        ("label.write_refusals",
         "invalid app-state request: label_id cannot be empty|"
         "invalid app-state request: label name cannot be empty|"
         "invalid app-state request: "
         "unknown label list_type cannot be encoded"),
        ("label.write_delete_assoc",
         "082a72022001:regular:3:0:"
         "label_jid,5,12025550111@s.whatsapp.net,:"
         "5b226c6162656c5f6a6964222c2235222c"
         "22313230323535353031313140732e77686174736170702e6e6574225d:"
         "082a7a020801:082a7a020800:true:0:"
         "08ffffffffffffffffff017a020801"),
        ("label.write_message",
         "regular:3:0:label_message,5,"
         "12025550111@s.whatsapp.net,3EB0MSGID,0,0,:"
         "5b226c6162656c5f6d657373616765222c2235222c"
         "22313230323535353031313140732e77686174736170702e6e6574222c"
         "22334542304d53474944222c2230222c2230225d:"
         "082a7a020801:082a7a020800:true"),
        ("label.index_build",
         "invalid app-state request: index args for action "
         "'label_message': expected 5, got 3|"
         "label_message,5,1@s.whatsapp.net,ID,0,0,|"
         "5b2278222c22615c22625c5c635c75303030315c75303031665c74"
         "5c6e7fc3a9225d"),
        ("label.batch",
         "2:082a7a020801:082a7a020800:"
         "5b226c6162656c5f6a6964222c2236222c"
         "22313230323535353031313140732e77686174736170702e6e6574225d|"
         "invalid app-state request: label batch cannot be empty|"
         "invalid app-state request: "
         "duplicate label association in batch|"
         "invalid app-state request: label_id cannot be empty"),
        ("label.guard_confirm",
         "current:stale:none|"
         "the connection bound to the app-state request has retired|"
         "synced,pending,pending,pending,pending,"),
        ("label.dispatch_edit",
         "edit:5:1700000000000:1700000000000:Work:false|"
         "malformed:LabelEditUpdate|skipped:missing-label-id"),
        ("label.dispatch_assoc",
         "assoc:5:12025550111@s.whatsapp.net:"
         "1700000000000:1700000000000:true|"
         "skipped:bad-chat-jid|malformed:LabelAssociationUpdate"),
        ("label.dispatch_message",
         "msg:5:12025550111@s.whatsapp.net:3EB0MSGID:"
         "1700000000000:1700000000000:true|"
         "skipped:missing-message-id|skipped:bad-chat-jid"),
        ("label.dispatch_unclaimed",
         "unclaimed:unclaimed:unclaimed:unclaimed"),
        ("label.dispatch_sublist",
         "sublist:3:12025550111@s.whatsapp.net:false:0:"
         "1700000000000|"
         "sublist:-2:12025550111@s.whatsapp.net:true:none:"
         "1700000000000|"
         "skipped:bad-predefined-id|malformed:LabelSublistUpdate|"
         "unclaimed"),
        ("label.dispatch_timestamps",
         "edit:5:0:none:Work:false|"
         "edit:5:1700000009999:none:Work:false|"
         "edit:5:-8334601228800000:-8334601228800000:Work:false"
         ":true:false"),
        ("label.write_roundtrip",
         "edit:5:1700000000000:1700000000000:Work:false|"
         "assoc:5:12025550111@s.whatsapp.net:42:42:true"),
        ("label.value_bytes",
         "0a001080808080f8ffffffff01:"
         "0800720d0a001080808080f8ffffffff01:0800"),
    ]
    return [{"kind": kind, "input": None, "expect": expect}
            for kind, expect in raw]


def main() -> int:
    fx = cases()
    write_json(CONTRACT / "fixtures" / "writeback.json",
               {"cases": fx})
    data = json.loads((CONTRACT / "checks.json").read_text())
    base = [c for c in data["checks"]
            if c["fixture"] != "writeback"]
    assert len(base) == 592, len(base)
    checks = base + [
        {"fixture": "writeback", "id": f"P9-{593 + i}",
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
                     "slice 9g label write-back and dispatch",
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
          f"({len(fx)} in 9g), {len(entries)} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
