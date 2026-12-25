#!/usr/bin/env python3
"""Append sealed parcel 10 slice 10o fixtures and checks, then reseal.

Provenance: rules transcribed from the whatsapp-rust oracle at
162a04aa152007cdb9f7fe817dfd8aa6381cc9d2
(storages/sqlite-storage/src/sqlite_store.rs prekey and signed
prekey operations, schema.rs, and the multi-account migration
DDL). The oracle was read, not executed. Expected values are
computed here from those rules, independently of the
candidate. Append-only after P10-4422 and idempotent (10o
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


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, sort_keys=True)
                    + "\n", encoding="utf-8")


def sql_id(key_id: int) -> int:
    """Oracle `id as i32` wrap."""
    return key_id - 2**32 if key_id > 2**31 - 1 else key_id


def from_sql(value: int) -> int:
    return value + 2**32 if value < 0 else value


class PrekeyModel:
    """Per-device prekey rows: id -> (record hex, uploaded)."""

    def __init__(self):
        self.rows = {}

    def store_batch(self, device, keys, uploaded):
        for key_id, record in keys:
            self.rows[(device, key_id)] = (record, uploaded)

    def load_batch(self, device, ids):
        return [[i, self.rows[(device, i)][0]] for i in ids
                if (device, i) in self.rows]

    def mark_uploaded(self, device, ids):
        for i in ids:
            if (device, i) in self.rows:
                record, _ = self.rows[(device, i)]
                self.rows[(device, i)] = (record, True)

    def remove_batch(self, device, ids):
        for i in ids:
            self.rows.pop((device, i), None)

    def uploaded(self, device, key_id):
        row = self.rows.get((device, key_id))
        return None if row is None else row[1]

    def max_id(self, device):
        stored = [sql_id(i) for (d, i) in self.rows if d == device]
        return from_sql(max(stored)) if stored else 0


def fixture():
    wrap_ids = [0, 1, 7, 65535, 2**31 - 1, 2**31, 3000000000,
                2**32 - 2, 2**32 - 1]
    wrap = [{"id": i, "sql": sql_id(i), "back": from_sql(sql_id(i))}
            for i in wrap_ids]

    schema = [
        "CREATE TABLE IF NOT EXISTS prekeys (id INTEGER NOT NULL, "
        "key BLOB NOT NULL, uploaded BOOLEAN NOT NULL DEFAULT FALSE, "
        "device_id INTEGER NOT NULL DEFAULT 1, "
        "PRIMARY KEY (id, device_id))",
        "CREATE TABLE IF NOT EXISTS signed_prekeys (id INTEGER NOT NULL, "
        "record BLOB NOT NULL, device_id INTEGER NOT NULL DEFAULT 1, "
        "PRIMARY KEY (id, device_id))",
    ]

    # Each case: ordered operations on a fresh file, then probes.
    # Ops: store(device, [[id, hex]...], uploaded), mark, remove,
    # signed(device, id, hex), signed_remove(device, id).
    raw_cases = [
        {"ops": [["store", 1, [[1, "0102"], [2, "03"]], False]],
         "load": [1, [2, 99, 1, 2]], "uploaded": [1, 2, 99],
         "max": [1], "signed_all": [1]},
        {"ops": [["store", 1, [[1, "aa"], [1, "bb"]], True]],
         "load": [1, [1]], "uploaded": [1], "max": [1],
         "signed_all": [1]},
        {"ops": [["store", 1, [[5, "05"], [9, "09"]], False],
                 ["mark", 1, [5, 77]]],
         "load": [1, [5, 9]], "uploaded": [5, 9, 77], "max": [1],
         "signed_all": [1]},
        {"ops": [["store", 1, [[5, "05"]], False],
                 ["remove", 1, [5]], ["mark", 1, [5]]],
         "load": [1, [5]], "uploaded": [5], "max": [1],
         "signed_all": [1]},
        {"ops": [["store", 1, [[7, "01"]], False],
                 ["store", 2, [[7, "03"], [8, "04"]], True]],
         "load": [1, [7, 8]], "load2": [2, [7, 8]],
         "uploaded": [7], "max": [1], "max2": [2],
         "signed_all": [2]},
        {"ops": [["store", 1, [[3000000000, "02"], [7, "01"]], False]],
         "load": [1, [3000000000, 7]], "uploaded": [3000000000],
         "max": [1], "signed_all": [1]},
        {"ops": [["store", 1, [[4294967295, "ff"]], False]],
         "load": [1, [4294967295]], "uploaded": [4294967295],
         "max": [1], "signed_all": [1]},
        {"ops": [["store", 1, [], False], ["mark", 1, []],
                 ["remove", 1, []]],
         "load": [1, []], "uploaded": [1], "max": [1],
         "signed_all": [1]},
        {"ops": [["signed", 1, 3, "0303"], ["signed", 1, 1, "01"],
                 ["signed", 1, 3, "09"]],
         "load": [1, [3]], "uploaded": [3], "max": [1],
         "signed_all": [1], "signed_load": [1, [3, 2, 1]]},
        {"ops": [["signed", 1, 1, "01"], ["signed", 2, 1, "02"],
                 ["signed_remove", 1, 1], ["signed_remove", 1, 1]],
         "load": [1, []], "uploaded": [], "max": [1],
         "signed_all": [1], "signed_all2": [2],
         "signed_load": [2, [1]]},
        {"ops": [["signed", 1, 3000000000, "0a"],
                 ["signed", 1, 2, "0b"]],
         "load": [1, []], "uploaded": [], "max": [1],
         "signed_all": [1], "signed_load": [1, [3000000000, 2]]},
        {"ops": [["store", 1, [[10, "0a"], [20, "14"], [30, "1e"]],
                  False],
                 ["remove", 1, [20, 99]],
                 ["store", 1, [[20, "99"]], True]],
         "load": [1, [10, 20, 30]], "uploaded": [10, 20, 30],
         "max": [1], "signed_all": [1]},
    ]

    cases = []
    for raw in raw_cases:
        model = PrekeyModel()
        signed = {}
        for op in raw["ops"]:
            if op[0] == "store":
                model.store_batch(op[1], op[2], op[3])
            elif op[0] == "mark":
                model.mark_uploaded(op[1], op[2])
            elif op[0] == "remove":
                model.remove_batch(op[1], op[2])
            elif op[0] == "signed":
                signed[(op[1], op[2])] = op[3]
            elif op[0] == "signed_remove":
                signed.pop((op[1], op[2]), None)
        case = dict(raw)
        device, ids = raw["load"]
        case["expect_load"] = model.load_batch(device, ids)
        if "load2" in raw:
            device, ids = raw["load2"]
            case["expect_load2"] = model.load_batch(device, ids)
        case["expect_uploaded"] = [
            [i, model.uploaded(raw["load"][0], i)]
            for i in raw["uploaded"]]
        case["expect_max"] = model.max_id(raw["max"][0])
        if "max2" in raw:
            case["expect_max2"] = model.max_id(raw["max2"][0])

        def signed_all(dev):
            rows = [(sql_id(i), i, rec) for (d, i), rec
                    in signed.items() if d == dev]
            return [[i, rec] for _, i, rec in sorted(rows)]

        case["expect_signed_all"] = signed_all(raw["signed_all"][0])
        if "signed_all2" in raw:
            case["expect_signed_all2"] = signed_all(
                raw["signed_all2"][0])
        if "signed_load" in raw:
            device, ids = raw["signed_load"]
            case["expect_signed_load"] = [
                [i, signed.get((device, i))] for i in ids]
        cases.append(case)

    return {"wrap": wrap, "schema": schema, "cases": cases}


def build_checks(fx):
    checks = []

    def add(kind, case, desc):
        checks.append({"kind": kind, "case": case, "desc": desc})

    for i in range(len(fx["wrap"])):
        add("10o.wrap", i, "prekey id i32 wrap")
    for i in range(len(fx["schema"])):
        add("10o.schema", i, "prekey table DDL")
    for i in range(len(fx["cases"])):
        add("10o.live_case", i, "real sqlite prekey store case")
    add("invariant.10o.wrap_roundtrip", None,
        "prekey id wrap roundtrip invariant")
    add("invariant.10o.mark_never_resurrects", None,
        "mark uploaded never resurrects invariant")
    add("invariant.10o.device_isolation", None,
        "prekey device isolation invariant")
    return checks


def main() -> int:
    fx = fixture()
    write_json(CONTRACT / "fixtures" / "sqlite_prekeys.json", fx)
    data = json.loads((CONTRACT / "checks.json").read_text())
    base = [c for c in data["checks"]
            if not c["kind"].startswith(
                ("10o.", "invariant.10o."))]
    new = build_checks(fx)
    checks = base + new
    for i, c in enumerate(checks):
        c["id"] = f"P10-{i + 1:03d}"
    slice_name = data.get("slice", "10a")
    if "10o" not in slice_name:
        slice_name = slice_name + "+10o"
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
          f"{len(checks)} checks ({len(new)} in 10o), "
          f"{len(entries)} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
