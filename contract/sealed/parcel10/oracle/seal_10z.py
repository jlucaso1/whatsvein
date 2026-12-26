#!/usr/bin/env python3
"""Append sealed parcel 10 slice 10z fixtures and checks, then reseal.

Provenance: rules transcribed from the whatsapp-rust oracle at
162a04aa152007cdb9f7fe817dfd8aa6381cc9d2
(storages/sqlite-storage migrations/*/down.sql bodies, the
Diesel harness revert shape the oracle retains for tests in
migrations.rs, wasa_active_roots row queries in
upsert_queries.rs, chat_label_entries.sql and the label
upserts and projection columns in sqlite_store.rs). The
oracle was read, not executed. Expected values are computed
here from those rules, independently of the candidate:
statement counts and sampled statements transcribed from the
down.sql bodies, whitespace collapsed, line comments
dropped, plus the two engine-limit execution translations
(pkg/bsqlite rejects CREATE TEMP TABLE and CREATE TABLE
... AS SELECT). Append-only after P10-4582 and idempotent
(10z checks are stripped and re-added).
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

# Statement count per down migration, registry order.
COUNTS = [13, 44, 2, 6, 3, 5, 1, 5, 1, 5, 7, 8, 1, 1, 1, 2,
          4, 1, 1, 2, 1, 1, 1, 1, 1, 4, 3, 1, 5, 1, 1, 2,
          1, 4, 3, 3, 3, 1, 1, 5, 3, 1]

STATEMENTS = [
    {"migration": 0, "index": 0,
     "sql": "DROP TABLE signed_prekeys;"},
    {"migration": 33, "index": 0,
     "sql": "CREATE TEMP TABLE "
            "__whatsapp_mobile_rollback_guard ( "
            "bindings_remaining INTEGER NOT NULL CONSTRAINT "
            "mobile_session_bindings_must_be_cleared CHECK "
            "(bindings_remaining = 0) );"},
    {"migration": 39, "index": 0,
     "sql": "CREATE TABLE device_registry_backup AS SELECT "
            "user_id, devices_json, timestamp, phash, "
            "device_id, updated_at, raw_id FROM "
            "device_registry;"},
    {"migration": 41, "index": 0,
     "sql": "DROP TABLE IF EXISTS link_preview_settings;"},
]

# Engine-limit execution translation, modeled here: temp
# tables become plain tables dropped inside the same
# transaction, CTAS backups become a typeless table filled
# by INSERT ... SELECT, everything else passes through.
EXEC = [
    {"input": STATEMENTS[1]["sql"],
     "output": ["CREATE TABLE "
                "__whatsapp_mobile_rollback_guard ( "
                "bindings_remaining INTEGER NOT NULL "
                "CONSTRAINT "
                "mobile_session_bindings_must_be_cleared "
                "CHECK (bindings_remaining = 0) );"]},
    {"input": STATEMENTS[2]["sql"],
     "output": [
         "CREATE TABLE device_registry_backup (user_id, "
         "devices_json, timestamp, phash, device_id, "
         "updated_at, raw_id);",
         "INSERT INTO device_registry_backup SELECT "
         "user_id, devices_json, timestamp, phash, "
         "device_id, updated_at, raw_id FROM "
         "device_registry;"]},
    {"input": STATEMENTS[0]["sql"],
     "output": [STATEMENTS[0]["sql"]]},
]

LABEL_DDL = (
    "CREATE TABLE IF NOT EXISTS chat_label_entries ( "
    "device_id INTEGER NOT NULL, label_id TEXT NOT NULL, "
    "chat_jid TEXT NOT NULL, name TEXT, color INTEGER, "
    "predefined_id INTEGER, order_index INTEGER, "
    "is_active BOOLEAN, list_type INTEGER, "
    "is_immutable BOOLEAN, mute_end_time_ms BIGINT, "
    "action_timestamp_ms BIGINT, PRIMARY KEY (device_id, "
    "label_id, chat_jid), CHECK ((chat_jid = '') = "
    "(name IS NOT NULL)) ) WITHOUT ROWID;")


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, sort_keys=True)
                    + "\n", encoding="utf-8")



def fixture():
    return {"counts": COUNTS,
            "total_statements": sum(COUNTS),
            "statements": STATEMENTS,
            "exec": EXEC,
            "label_ddl": LABEL_DDL}


def build_checks(fx):
    checks = []

    def add(kind, case, desc):
        checks.append({"kind": kind, "case": case, "desc": desc})

    for i in range(len(fx["counts"])):
        add("10z.down_bodies", i,
            "down migration statement count")
    for i in range(len(fx["statements"])):
        add("10z.down_statement", i,
            "down migration statement verbatim")
    for i in range(len(fx["exec"])):
        add("10z.down_exec", i,
            "down execution translation")
    add("10z.label_ddl", None, "chat label entries ddl")
    add("10z.live", 0, "revert last down-to and reapply")
    add("10z.live", 1, "revert all and rebuild")
    add("10z.live", 2, "revert failure rolls back")
    add("10z.live", 3, "unknown applied fails before walk")
    add("10z.live", 4, "wasa root row roundtrip")
    add("10z.live", 5, "chat label entries and projection")
    add("invariant.10z.down_align_registry", None,
        "down bodies align registry invariant")
    return checks


def main() -> int:
    fx = fixture()
    write_json(CONTRACT / "fixtures" / "sqlite_down.json", fx)
    data = json.loads((CONTRACT / "checks.json").read_text())
    base = [c for c in data["checks"]
            if not c["kind"].startswith(
                ("10z.", "invariant.10z."))]
    new = build_checks(fx)
    checks = base + new
    for i, c in enumerate(checks):
        c["id"] = f"P10-{i + 1:03d}"
    slice_name = data.get("slice", "10a")
    if "10z" not in slice_name:
        slice_name = slice_name + "+10z"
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
          f"{len(checks)} checks ({len(new)} in 10z), "
          f"{len(entries)} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
