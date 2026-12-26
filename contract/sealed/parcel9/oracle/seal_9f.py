"""Append sealed parcel 9 slice 9f fixtures and checks, then reseal.

Provenance: rules transcribed from the whatsapp-rust oracle at
162a04aa152007cdb9f7fe817dfd8aa6381cc9d2
(WasaRootState::apply_transition, entry validation, ordered
revisions, root manager, extract_label_ops, in-memory label
commit, types/labels view assembly and ordering). The oracle
was read, not executed. Append-only after P9-576 and
idempotent (9f checks are stripped and re-added).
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
        ("wasa.select",
         "true:a:99:a=123@lid,b=123@lid,c=123@lid,:3"),
        ("wasa.replay_stale", "false:false:true"),
        ("wasa.retire", "none:b,:2:5:a=999@lid,"),
        ("wasa.live", "true:false:true:1:1@lid:false"),
        ("wasa.live_refusals", "false:false:0"),
        ("wasa.entries_ordered",
         "1:0:true:2:7@bot:0:0:0:5:5:true:false"),
        ("wasa.manager", "true:false:true:1:true:true:1:0:1:1"),
        ("wasa.resolve",
         "WasaRootNotSynced:WasaRootNotSynced:BackendError:1:a:true"),
        ("label.extract",
         "4|upsert:Work:42;"
         "add:5:12025550111@s.whatsapp.net;"
         "remove:5:12025550111@s.whatsapp.net;delete:5;"),
        ("label.commit", "1:1:7:true:3:0:0"),
        ("label.commit_mismatch", "0:false:1:1:8:true"),
        ("label.view_custom", "true:9:5,:1:1"),
        ("label.view_all",
         "3,1,2,5,__meta_ai_list__,:2:2:true"),
        ("label.view_states",
         "uninitialized:partial:9:false:9:true:0"),
        ("label.ordering", "2,10,1a,1,:true:true:false:false"),
        ("label.jid_parse",
         "12025550111:3@s.whatsapp.net;123.4@lid;7:2@bot;"
         "9@s.whatsapp.net;none;none;"
         "12025550111@s.whatsapp.net;"),
    ]
    return [{"kind": kind, "input": None, "expect": expect}
            for kind, expect in raw]


def main() -> int:
    fx = cases()
    write_json(CONTRACT / "fixtures" / "materialization.json",
               {"cases": fx})
    data = json.loads((CONTRACT / "checks.json").read_text())
    base = [c for c in data["checks"]
            if c["fixture"] != "materialization"]
    assert len(base) == 576, len(base)
    checks = base + [
        {"fixture": "materialization", "id": f"P9-{577 + i}",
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
                     "AppSyncStore; slice 9f external blob "
                     "download, key-request IQ transport; "
                     "slice 9f label and WASA materialization",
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
          f"({len(fx)} in 9f), {len(entries)} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
