#!/usr/bin/env python3
"""Append sealed parcel 10 slice 10t fixtures and checks, then reseal.

Provenance: rules transcribed from the whatsapp-rust oracle at
162a04aa152007cdb9f7fe817dfd8aa6381cc9d2
(storages/sqlite-storage/src/sqlite_store.rs tc token
get/get-many/put/delete/all-jids/delete-expired/
store-received/touch-sender, and upsert_queries.rs
UpsertReceivedTcToken). The oracle was read, not executed.
Append-only after P10-4544 and idempotent (10t checks are
stripped and re-added).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONTRACT = HERE.parent
SKIP_DIRS = {"target", ".oracle-target", "__pycache__",
             ".blood", ".git"}
ORACLE_PIN = "162a04aa152007cdb9f7fe817dfd8aa6381cc9d2"


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, sort_keys=True)
                    + "\n", encoding="utf-8")






def fixture():
    # Delete-expired model: a row goes only when the token
    # is empty-or-before the token cutoff and the sender
    # bucket is null-or-before the sender cutoff.
    rows = [
        {"jid": "both@s.whatsapp.net", "token": [1],
         "token_timestamp": 10, "sender_timestamp": 10},
        {"jid": "sender@s.whatsapp.net", "token": [1],
         "token_timestamp": 10, "sender_timestamp": 900},
        {"jid": "token@s.whatsapp.net", "token": [1],
         "token_timestamp": 900, "sender_timestamp": 10},
        {"jid": "empty@s.whatsapp.net", "token": [],
         "token_timestamp": 900, "sender_timestamp": None},
        {"jid": "edge@s.whatsapp.net", "token": [1],
         "token_timestamp": 100, "sender_timestamp": 100},
    ]
    token_cutoff = sender_cutoff = 100
    kept = []
    deleted = 0
    for row in rows:
        stale_token = (not row["token"]
                       or row["token_timestamp"] < token_cutoff)
        stale_sender = (row["sender_timestamp"] is None
                        or row["sender_timestamp"] < sender_cutoff)
        if stale_token and stale_sender:
            deleted += 1
        else:
            kept.append(row["jid"])
    return {"expired_rows": rows,
            "token_cutoff": token_cutoff,
            "sender_cutoff": sender_cutoff,
            "deleted": deleted, "kept_jids": sorted(kept)}


def build_checks(fx):
    checks = []

    def add(kind, case, desc):
        checks.append({"kind": kind, "case": case, "desc": desc})

    add("10t.live", 0, "tc token put get many delete")
    add("10t.live", 1, "tc token received guard")
    add("10t.live", 2, "tc token touch sender advance only")
    add("10t.live", 3, "tc token delete expired")
    add("10t.live", 4, "tc token device scope")
    add("invariant.10t.empty_many", None,
        "tc token empty get many invariant")
    return checks


def main() -> int:
    fx = fixture()
    write_json(CONTRACT / "fixtures" / "sqlite_tc.json", fx)
    data = json.loads((CONTRACT / "checks.json").read_text())
    base = [c for c in data["checks"]
            if not c["kind"].startswith(
                ("10t.", "invariant.10t."))]
    new = build_checks(fx)
    checks = base + new
    for i, c in enumerate(checks):
        c["id"] = f"P10-{i + 1:03d}"
    slice_name = data.get("slice", "10a")
    if "10t" not in slice_name:
        slice_name = slice_name + "+10t"
    write_json(CONTRACT / "checks.json",
               {"parcel": "parcel10", "slice": slice_name,
                "oracle_pin": ORACLE_PIN, "blood": "0.0.22",
                "count": len(checks), "checks": checks})
    lines = [f"# Parcel 10 slices {slice_name} sealed checks",
             "", f"{len(checks)} checks. Oracle pin "
             f"`{ORACLE_PIN}`.", ""]
    lines += [f"- {c['id']} {c['kind']} {c['case']}: {c['desc']}"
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
    manifest = {"parcel": "parcel10", "slice": slice_name,
                "blood": "0.0.22", "oracle_pin": ORACLE_PIN,
                "checks": ["checks/run_checks.py"],
                "file_count": len(entries), "files": entries}
    write_json(CONTRACT / "MANIFEST.json", manifest)
    sha_lines = [f"{e['sha256']}  {e['path']}" for e in entries]
    sha_lines.append(
        f"{hashlib.sha256((CONTRACT / 'MANIFEST.json').read_bytes()).hexdigest()}"
        "  MANIFEST.json")
    (CONTRACT / "MANIFEST.sha256").write_text(
        "\n".join(sorted(
            sha_lines,
            key=lambda line: line.split("  ", 1)[1])) + "\n",
        encoding="utf-8")
    print(f"sealed parcel10 slices {slice_name}: "
          f"{len(checks)} checks ({len(new)} in 10t), "
          f"{len(entries)} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
