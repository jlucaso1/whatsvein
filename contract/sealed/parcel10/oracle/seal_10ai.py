#!/usr/bin/env python3
"""Append sealed parcel 10 slice 10ai fixtures and checks, then reseal.

Provenance: rules transcribed from the whatsapp-rust oracle at
162a04aa152007cdb9f7fe817dfd8aa6381cc9d2
(wacore/src/types/labels.rs view assembly and ordering,
storages/sqlite-storage/src/sqlite_store.rs label commit
application, fused app-state commit and label view reads,
storages/sqlite-storage/src/wire.rs HashStateWire). The
oracle was read, not executed. Expected values are computed
here from those rules, independently of the candidate.
Append-only after P10-4870 and idempotent (10ai checks are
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

CASES = [
    "chat label custom predicate and constructors",
    "chat label ordering order index numeric lexical",
    "membership ordering and unparseable jid drop",
    "view gates absent hash label state mismatch",
    "view synced partial complete empty",
    "hash state wire roundtrip map sorted dedup",
    "hash state wire default and refusals",
    "snapshot replace custom all views stamp macs",
    "patch keeps projection ops and mac batch",
    "empty projection tableless then upsert partial",
    "stale projection deleted on patch commit",
    "zero baseline patch clears stale entries",
    "labelless patch leaves stamp untouched",
    "labelless snapshot deletes projection nonregular ignored",
    "directory commit rollback without device row",
    "directory commit atomic with device row",
    "delete regular version clears labels only",
    "label read stamp and blob gates",
]


def fixture():
    # Label order: order_index 0 first, then the index-1
    # group numeric before non-numeric, none last.
    return {
        "ids_order": "5,-4,2,10,100000,1a,3",
        "custom_ids": "5",
        "all_ids": "3,5",
        # Default hash state: only the 128-byte zero hash
        # field encodes (tag, two-byte length, payload).
        "default_wire_len": 131,
    }


def build_checks(fx):
    return [{"kind": "10ai.body", "case": i, "desc": desc}
            for i, desc in enumerate(CASES)]


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, sort_keys=True)
                    + "\n", encoding="utf-8")


def main() -> int:
    fx = fixture()
    write_json(CONTRACT / "fixtures" / "label_commit.json",
               fx)
    data = json.loads((CONTRACT / "checks.json").read_text())
    base = [c for c in data["checks"]
            if not c["kind"].startswith(
                ("10ai.",))]
    new = build_checks(fx)
    checks = base + new
    for i, c in enumerate(checks):
        c["id"] = f"P10-{i + 1:03d}"
    slice_name = data.get("slice", "10a")
    if "10ai" not in slice_name:
        slice_name = slice_name + "+10ai"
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
          f"{len(checks)} checks ({len(new)} in 10ai), "
          f"{len(entries)} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
