#!/usr/bin/env python3
"""Append sealed parcel 10 slice 10r fixtures and checks, then reseal.

Provenance: rules transcribed from the whatsapp-rust oracle at
162a04aa152007cdb9f7fe817dfd8aa6381cc9d2
(storages/sqlite-storage/src/sqlite_store.rs store_prekey,
store_packed_prekeys via upsert_prekey_batch, remove_prekey).
The oracle was read, not executed. Expected values are
computed here from those rules, independently of the
candidate. Append-only after P10-4528 and idempotent (10r
checks are stripped and re-added).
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

# first, bytes, ends, removed index or None, uploaded
PACKED_RAW = [
    [10, [1, 1, 2, 2, 2, 3], [2, 5, 6], None, True],
    [20, [7, 8, 9], [1, 2, 3], 1, False],
    [1, [42], [1], None, False],
    [4294967294, [1, 2], [1, 2], None, True],
    [50, [5, 5, 5, 5], [4], 0, False],
    [7, [9, 9, 8, 8, 8, 7], [2, 5, 6], 2, True],
]


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, sort_keys=True)
                    + "\n", encoding="utf-8")




def fixture():
    packed = []
    for first, data, ends, removed, uploaded in PACKED_RAW:
        loads = []
        start = 0
        present = []
        for i, end in enumerate(ends):
            record = data[start:end]
            start = end
            if i == removed:
                loads.append({"id": (first + i) % 4294967296,
                              "expect": None})
            else:
                loads.append({"id": (first + i) % 4294967296,
                              "expect": record})
                present.append((first + i) % 4294967296)
        # max over the wrapped i32 column, oracle shape
        wrapped = [i - 4294967296 if i > 2147483647 else i
                   for i in present]
        max_id = (max(wrapped) % 4294967296) if wrapped else 0
        packed.append({"first": first, "bytes": data,
                       "ends": ends, "removed": removed,
                       "uploaded": uploaded, "loads": loads,
                       "max_id": max_id})
    return {"packed": packed}


def build_checks(fx):
    checks = []

    def add(kind, case, desc):
        checks.append({"kind": kind, "case": case, "desc": desc})

    for i in range(len(fx["packed"])):
        add("10r.packed", i, "packed prekeys persist at ids")
    add("10r.singular", 0, "singular prekey store remove")
    add("10r.singular", 1, "singular remove missing no-op")
    add("invariant.10r.packed_records_roundtrip", None,
        "packed records roundtrip invariant")
    return checks


def main() -> int:
    fx = fixture()
    write_json(CONTRACT / "fixtures" / "sqlite_packed.json", fx)
    data = json.loads((CONTRACT / "checks.json").read_text())
    base = [c for c in data["checks"]
            if not c["kind"].startswith(
                ("10r.", "invariant.10r."))]
    new = build_checks(fx)
    checks = base + new
    for i, c in enumerate(checks):
        c["id"] = f"P10-{i + 1:03d}"
    slice_name = data.get("slice", "10a")
    if "10r" not in slice_name:
        slice_name = slice_name + "+10r"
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
          f"{len(checks)} checks ({len(new)} in 10r), "
          f"{len(entries)} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
