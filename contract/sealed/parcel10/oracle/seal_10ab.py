#!/usr/bin/env python3
"""Append sealed parcel 10 slice 10ab fixtures and checks, then reseal.

Provenance: rules transcribed from the whatsapp-rust oracle at
162a04aa152007cdb9f7fe817dfd8aa6381cc9d2
(storages/sqlite-storage/src/bounded_pending_query.rs bounded
payload and sender queries, read_pending_inbound_payload,
read_pending_inbound_group_bounded, mutate_pending_inbound_owned,
replace/delete/insert-batch/delete-batch pending surface and
InsertMissingPending in upsert_queries.rs, pending_group_sender
in wacore/src/store/traits.rs). The oracle was read, not
executed. Expected values are computed here from those rules,
independently of the candidate. Append-only after P10-4711 and
idempotent (10ab checks are stripped and re-added).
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

# Oracle query shapes, whitespace collapsed, binds as ?.
SQL = [
    "SELECT CASE WHEN typeof(message) = 'blob' THEN "
    "length(message) ELSE NULL END AS byte_len, CASE WHEN "
    "typeof(message) = 'blob' THEN CASE WHEN "
    "length(message) <= ? THEN message ELSE NULL END ELSE "
    "NULL END AS payload FROM pending_inbound_messages "
    "WHERE device_id = ? AND chat = ? AND sender = ? AND "
    "id = ?",
    "SELECT CASE WHEN length(CAST(sender AS BLOB)) <= 128 "
    "THEN sender ELSE NULL END AS sender FROM "
    "pending_inbound_messages WHERE device_id = ? AND "
    "chat = ? AND id = ? LIMIT 401",
    "INSERT INTO pending_inbound_messages (chat, sender, "
    "id, message, device_id, inserted_at) VALUES "
    "(?, ?, ?, ?, ?, ?) ON CONFLICT (chat, sender, id, "
    "device_id) DO NOTHING",
]

# Oracle validation wording, including the Debug-formatted
# Option length in the oversized message.
ERRORS = {
    "not_blob": "pending inbound payload is not a BLOB",
    "oversized": "pending inbound payload length Some(4) "
                 "exceeds limit 3",
    "replacement": "pending inbound replacement length 9 "
                   "exceeds limit 8",
    "batch_oversized": "pending insert batch contains an "
                       "oversized row",
    "batch_barrier": "pending insert batch requires "
                     "local commit",
    "group_sender": "group pending sender exceeds bound",
}

LIVE = [
    "bounded read limits blob gate device scope",
    "group bounded alias discovery and ambiguity",
    "replace and delete if cas sequence",
    "oversized current row errors not conflicts",
    "insert batch if missing gates and partial commit",
    "delete batch if declined mixed applied",
    "bounded empty blob at zero limit",
    "group bounded oversized payload errors",
    "replace updates insertion time for expiry",
    "insert batch duplicate rows in one batch",
    "delete batch duplicate and missing rows",
    "group sender scan cap boundary",
    "bounded integer payload is not a blob",
]


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, sort_keys=True)
                    + "\n", encoding="utf-8")


def fixture():
    return {"sql": SQL, "errors": ERRORS, "live": LIVE}


def build_checks(fx):
    checks = []

    def add(kind, case, desc):
        checks.append({"kind": kind, "case": case, "desc": desc})

    for i in range(len(fx["sql"])):
        add("10ab.sql", i, "pending bounded query shape")
    for i, desc in enumerate(fx["live"]):
        add("10ab.live", i, desc)
    add("invariant.10ab.supports_batch", None,
        "insert batch support follows commit barrier")
    return checks


def main() -> int:
    fx = fixture()
    write_json(CONTRACT / "fixtures" / "sqlite_pending_cas.json",
               fx)
    data = json.loads((CONTRACT / "checks.json").read_text())
    base = [c for c in data["checks"]
            if not c["kind"].startswith(
                ("10ab.", "invariant.10ab."))]
    new = build_checks(fx)
    checks = base + new
    for i, c in enumerate(checks):
        c["id"] = f"P10-{i + 1:03d}"
    slice_name = data.get("slice", "10a")
    if "10ab" not in slice_name:
        slice_name = slice_name + "+10ab"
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
          f"{len(checks)} checks ({len(new)} in 10ab), "
          f"{len(entries)} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
