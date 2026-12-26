#!/usr/bin/env python3
"""Append sealed parcel 10 slice 10ad fixtures and checks, then reseal.

Provenance: rules transcribed from the whatsapp-rust oracle at
162a04aa152007cdb9f7fe817dfd8aa6381cc9d2
(wacore/src/stanza/ib.rs bulletin vocabulary,
wacore/src/iq/dirty.rs dirty types, bits and clean spec,
src/handlers/ib.rs bulletin body, dirty batch, warn-once
unsupported children and client expiration, and the sync
scope admission in wacore/src/sync_engine/app_state.rs).
The oracle was read, not executed. Expected values are
computed here from those rules, independently of the
candidate. Append-only and idempotent (10ad checks are
stripped and re-added); numbering follows the latest
parcel 10 total already in checks.json.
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

CONSTANTS = {
    "dirty_namespace": "urn:xmpp:whatsapp:dirty",
    "offline_flush_delay_ms": 2000,
    "warned_tos": 1,
    "warned_recovery_nonce": 2,
}

# Bulletin child vocabulary; anything else is Unknown.
VOCABULARY = [
    {"tag": "dirty", "code": "Dirty"},
    {"tag": "edge_routing", "code": "EdgeRouting"},
    {"tag": "offline", "code": "Offline"},
    {"tag": "offline_preview", "code": "OfflinePreview"},
    {"tag": "tos", "code": "Tos"},
    {"tag": "thread_metadata", "code": "ThreadMetadata"},
    {"tag": "client_expiration", "code": "ClientExpiration"},
    {"tag": "priority_offline_complete",
     "code": "PriorityOfflineComplete"},
    {"tag": "recovery_nonce", "code": "RecoveryNonce"},
    {"tag": "unknown", "code": "Unknown"},
    {"tag": "future_kind", "code": "Unknown"},
    {"tag": "", "code": "Unknown"},
]

# Dirty type table: wire, code, waits for offline delivery.
DIRTY_TYPES = [
    {"wire": "account_sync", "code": "AccountSync",
     "waits": False},
    {"wire": "groups", "code": "Groups", "waits": True},
    {"wire": "syncd_app_state", "code": "SyncdAppState",
     "waits": False},
    {"wire": "newsletter_metadata",
     "code": "NewsletterMetadata", "waits": True},
    {"wire": "future_bit", "code": "Other:future_bit",
     "waits": False},
]

# Timestamp parse: Rust u64 rules, typed refusal kinds.
TIMESTAMPS = [
    {"value": "0", "ok": 0},
    {"value": "+42", "ok": 42},
    {"value": "18446744073709551615",
     "ok": 18446744073709551615},
    {"value": "", "error":
     "cannot parse integer from empty string"},
    {"value": "bad", "error":
     "invalid digit found in string"},
    {"value": "-1", "error":
     "invalid digit found in string"},
    {"value": "18446744073709551616", "error":
     "number too large to fit in target type"},
]

# Offline counts narrow wrapping u64 -> i32, absent or
# unparseable reads zero.
COUNTS = [
    {"value": None, "count": 0},
    {"value": "0", "count": 0},
    {"value": "5", "count": 5},
    {"value": "2147483647", "count": 2147483647},
    {"value": "2147483648", "count": -2147483648},
    {"value": "4294967295", "count": -1},
    {"value": "4294967296", "count": 0},
    {"value": "4294967297", "count": 1},
    {"value": "bad", "count": 0},
]

COLLECTIONS = [
    "CriticalBlock", "CriticalUnblockLow", "RegularLow",
    "RegularHigh", "Regular",
]

SCENARIOS = [
    "dirty split by barrier with skips",
    "dirty event gated on handler presence",
    "offline preview wrap and first batch gate",
    "offline complete and flush decision",
    "edge routing store gate",
    "warn once unsupported and unknown children",
    "client expiration set",
    "client expiration unusable never clears",
    "client expiration clear applied",
    "client expiration clear other build silent",
    "client expiration clear nothing held",
    "clean dirty node grouped and empty",
    "dirty batch admission gates",
    "dirty batch refresh withholds groups",
    "dirty batch timed out split",
    "dirty batch completion wait stop",
    "dirty batch clean warning and resync owed",
    "resync retention decisions",
    "typed dispatch and host effect",
    "live framed clean exchange socket reuse",
    "live clean reply timeout is failure",
]


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, sort_keys=True)
                    + "\n", encoding="utf-8")


def fixture():
    return {
        "constants": CONSTANTS,
        "vocabulary": VOCABULARY,
        "dirty_types": DIRTY_TYPES,
        "timestamps": TIMESTAMPS,
        "counts": COUNTS,
        "collections": COLLECTIONS,
        "scenarios": SCENARIOS,
    }


def build_checks(fx):
    checks = []

    def add(kind, case, desc):
        checks.append({"kind": kind, "case": case,
                       "desc": desc})

    add("10ad.constants", None, "ib constants")
    for i in range(len(fx["vocabulary"])):
        add("10ad.vocabulary", i, "bulletin vocabulary")
    for i in range(len(fx["dirty_types"])):
        add("10ad.dirty_type", i, "dirty type table")
    for i in range(len(fx["timestamps"])):
        add("10ad.timestamp", i, "dirty timestamp parse")
    for i in range(len(fx["counts"])):
        add("10ad.count", i, "offline count narrowing")
    for i, desc in enumerate(fx["scenarios"]):
        add("10ad.scenario", i, desc)
    add("invariant.10ad.collections", None,
        "resync collections invariant")
    add("invariant.10ad.barrier", None,
        "dirty barrier invariant")
    return checks


def main() -> int:
    fx = fixture()
    write_json(CONTRACT / "fixtures" / "ib_handler.json", fx)
    data = json.loads((CONTRACT / "checks.json").read_text())
    base = [c for c in data["checks"]
            if not c["kind"].startswith(
                ("10ad.", "invariant.10ad."))]
    new = build_checks(fx)
    checks = base + new
    for i, c in enumerate(checks):
        c["id"] = f"P10-{i + 1:03d}"
    slice_name = data.get("slice", "10a")
    if "10ad" not in slice_name:
        slice_name = slice_name + "+10ad"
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
          f"{len(checks)} checks ({len(new)} in 10ad), "
          f"{len(entries)} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
