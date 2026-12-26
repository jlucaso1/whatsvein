#!/usr/bin/env python3
"""Append sealed parcel 9 slice 9d fixtures and checks, then reseal.

Provenance: rules transcribed from the whatsapp-rust oracle at
162a04aa152007cdb9f7fe817dfd8aa6381cc9d2
(wacore/src/appstate_sync.rs, wacore/src/sync_engine/app_state.rs,
AppSyncStore in wacore/src/store/traits.rs and its in-memory
backend). The oracle was read, not executed. Append-only after
P9-546 and idempotent (9d checks are stripped and re-added).
"""

from __future__ import annotations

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
    # retry_backoff: 1s doubling, capped at 1h; key retry:
    # half the timeout in [1ms, 10s], then doubling to 60s.
    def backoff(attempts):
        return min(1000 * 2 ** attempts, 3600000)

    table = [backoff(n) for n in (0, 1, 11, 12, 100)]
    table += [max(1, min(0 // 2, 10000)), 5000, 10000, 20000, 60000]
    raw = [
        ("sync.backoff", ",".join(str(v) for v in table)),
        ("sync.budget", "true:31:0:true:true"),
        ("sync.scope", "true:true:true:true"),
        ("sync.outcome", "false:3:true:2:true"),
        ("sync.disposition", "true:true:true:true"),
        ("sync.recovery", "true:true:true:true:false:true"),
        ("sync.bootstrap_retry", "1:13:true:true:true"),
        ("store.bootstrap", "ok"),
        ("store.commit", "ok"),
        ("store.keys_directory", "ok"),
        ("dispatch.ack_order", "1:2:2:true:true"),
        ("dispatch.flaky", "ok"),
        ("run.ordered", "2:3:2:true"),
        ("run.failing", "0:0:true"),
    ]
    return [{"kind": kind, "input": None, "expect": expect}
            for kind, expect in raw]


def main() -> int:
    fx = cases()
    write_json(CONTRACT / "fixtures" / "sync.json",
               {"cases": fx})
    data = json.loads((CONTRACT / "checks.json").read_text())
    base = [c for c in data["checks"]
            if c["fixture"] != "sync"]
    assert len(base) == 546, len(base)
    checks = base + [
        {"fixture": "sync", "id": f"P9-{547 + i}",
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
                     "AppSyncStore",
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
          f"({len(fx)} in 9d), {len(entries)} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
