#!/usr/bin/env python3
"""Append sealed parcel 10 slice 10q fixtures and checks, then reseal.

Provenance: rules transcribed from the whatsapp-rust oracle at
162a04aa152007cdb9f7fe817dfd8aa6381cc9d2
(storages/sqlite-storage/src/migrations.rs run_pending, ledger
setup and read, and the 42 migrations/*/up.sql bodies). The
oracle was read, not executed. Expected values are computed
here from those rules, independently of the candidate:
statement counts and sampled statements transcribed from the
up.sql bodies, whitespace collapsed, line comments dropped.
Append-only after P10-4479 and idempotent (10q checks are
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

# Statement count per migration, registry order.
COUNTS = [9, 44, 2, 3, 8, 1, 2, 1, 2, 1, 6, 1, 1, 1, 1, 2,
          5, 1, 1, 2, 1, 1, 1, 1, 17, 4, 3, 1, 5, 1, 1, 2,
          1, 1, 2, 3, 3, 1, 1, 1, 3, 1]

LEDGER_DDL = (
    "CREATE TABLE IF NOT EXISTS __diesel_schema_migrations "
    "(version VARCHAR(50) PRIMARY KEY NOT NULL, "
    "run_on TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP)")

STATEMENTS = [
    {"migration": 0, "index": 0,
     "sql": "CREATE TABLE identities ( address TEXT PRIMARY "
            "KEY NOT NULL, key BLOB NOT NULL );"},
    {"migration": 41, "index": 0,
     "sql": "CREATE TABLE link_preview_settings ( device_id "
            "INTEGER PRIMARY KEY REFERENCES device(id) ON "
            "DELETE CASCADE, disabled BOOL, disabled_at_ms "
            "BIGINT NOT NULL DEFAULT 0, flags INTEGER NOT "
            "NULL DEFAULT 0, flags_at_ms BIGINT NOT NULL "
            "DEFAULT 0 );"},
]


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, sort_keys=True)
                    + "\n", encoding="utf-8")



def fixture():
    return {"counts": COUNTS,
            "total_statements": sum(COUNTS),
            "ledger_ddl": LEDGER_DDL,
            "statements": STATEMENTS}


def build_checks(fx):
    checks = []

    def add(kind, case, desc):
        checks.append({"kind": kind, "case": case, "desc": desc})

    for i in range(len(fx["counts"])):
        add("10q.bodies", i, "migration statement count")
    for i in range(len(fx["statements"])):
        add("10q.statement", i, "migration statement verbatim")
    add("10q.ledger_ddl", None, "migration ledger ddl")
    add("10q.live", 0, "run pending fresh file ledger")
    add("10q.live", 1, "run pending reopen applies nothing")
    add("10q.live", 2, "store open migrates and roundtrips")
    add("invariant.10q.bodies_align_registry", None,
        "migration bodies align registry invariant")
    return checks


def main() -> int:
    fx = fixture()
    write_json(CONTRACT / "fixtures" / "sqlite_migrate.json", fx)
    data = json.loads((CONTRACT / "checks.json").read_text())
    base = [c for c in data["checks"]
            if not c["kind"].startswith(
                ("10q.", "invariant.10q."))]
    new = build_checks(fx)
    checks = base + new
    for i, c in enumerate(checks):
        c["id"] = f"P10-{i + 1:03d}"
    slice_name = data.get("slice", "10a")
    if "10q" not in slice_name:
        slice_name = slice_name + "+10q"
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
          f"{len(checks)} checks ({len(new)} in 10q), "
          f"{len(entries)} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
