#!/usr/bin/env python3
"""Append sealed parcel 10 slice 10ae fixtures and checks, then reseal.

Provenance: rules transcribed from the whatsapp-rust oracle at
162a04aa152007cdb9f7fe817dfd8aa6381cc9d2
(PendingInboundLease, PendingInboundPayload and
PendingInboundRecord in wacore/src/store/traits.rs;
is_retriable_sqlite_error, retry_delay, with_retry,
with_read_retry, await_barrier_hook, CommitBarrierError,
the barrier sites and supports_pending_insert_batch in
storages/sqlite-storage/src/sqlite_store.rs; SharedSqlite
run/read in storages/sqlite-storage/src/shared.rs). The
oracle was read, not executed. Expected values are computed
here from those rules, independently of the candidate.
Append-only after P10-4805 and idempotent (10ae checks are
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

MAX_RETRIES = 5
DELAYS = [10 << min(attempt, 4) for attempt in range(MAX_RETRIES)]

LEASE = [
    "lease clone retains charge, release frees last clone",
    "leased payload, record and owned mutation",
]
RETRY = [
    "retriable classification by kind and wording",
    "delay table, warn start and rendered warning",
    "exhaustion, checkout and fatal verdicts",
]
RUN = [
    "write retry succeeds, barrier once under permit",
    "barrier failure committed, read never barriers",
    "six busy attempts exhaust, syntax fails once",
    "checkout and join failures never retry",
    "cancellation during backoff, successor succeeds",
    "leased mutation retained per attempt",
]
BARRIER = [
    "barrier sites: writes await, readers never",
    "config builder, sharing, gates and error wrap",
]
LIVE = [
    "live barrier failure keeps row committed, read skips",
    "live barrier success exactly once, read skips",
    "live locked database retries then succeeds",
]


def fixture():
    return {
        "lease_debug": "PendingInboundLease { .. }",
        "operations": ["replace_pending_inbound_if",
                       "delete_pending_inbound_if"],
        "classification": [
            ["Unknown", "database is locked", True],
            ["Unknown", "DATABASE IS BUSY", True],
            ["Unknown", "syntax error", False],
            ["UniqueViolation", "database is locked", False],
            ["ForeignKeyViolation", "busy", False],
            ["ReadOnlyTransaction", "locked", False],
        ],
        "delays": DELAYS,
        "total_backoff_ms": sum(DELAYS),
        "max_retries": MAX_RETRIES,
        "max_attempts": MAX_RETRIES + 1,
        "warn": {
            "op": "op",
            "message": "database is busy",
            "attempt": 1,
            "delay": 20,
            "rendered": "op busy/locked, retry 2/6 in 20ms: "
                        "database is busy",
        },
        "warn_event": "warn:send_only_retry busy/locked, "
                      "retry 2/6 in 20ms: database is busy",
        "exhausted_message": "exhausted retries after 6 attempts",
        "barrier_message": "post-commit durability barrier failed",
        "sites": [
            ["BuildAfterMigrations", True],
            ["WriteRetry", True],
            ["ReadRetry", False],
            ["WriteBlocking", True],
            ["SharedRun", True],
            ["SharedRead", False],
            ["Snapshot", True],
        ],
        "lease": LEASE,
        "retry": RETRY,
        "run": RUN,
        "barrier": BARRIER,
        "live": LIVE,
    }


def build_checks(fx):
    checks = []

    def add(kind, case, desc):
        checks.append({"kind": kind, "case": case, "desc": desc})

    for i, desc in enumerate(fx["lease"]):
        add("10ae.lease", i, desc)
    for i, desc in enumerate(fx["retry"]):
        add("10ae.retry", i, desc)
    for i, desc in enumerate(fx["run"]):
        add("10ae.run", i, desc)
    for i, desc in enumerate(fx["barrier"]):
        add("10ae.barrier", i, desc)
    for i, desc in enumerate(fx["live"]):
        add("10ae.live", i, desc)
    add("invariant.10ae.delay_budget", None,
        "backoff budget is five delays totalling 310 ms")
    return checks


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, sort_keys=True)
                    + "\n", encoding="utf-8")



def main() -> int:
    fx = fixture()
    write_json(CONTRACT / "fixtures" / "sqlite_lease_retry.json",
               fx)
    data = json.loads((CONTRACT / "checks.json").read_text())
    base = [c for c in data["checks"]
            if not c["kind"].startswith(
                ("10ae.", "invariant.10ae."))]
    new = build_checks(fx)
    checks = base + new
    for i, c in enumerate(checks):
        c["id"] = f"P10-{i + 1:03d}"
    slice_name = data.get("slice", "10a")
    if "10ae" not in slice_name:
        slice_name = slice_name + "+10ae"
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
          f"{len(checks)} checks ({len(new)} in 10ae), "
          f"{len(entries)} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
