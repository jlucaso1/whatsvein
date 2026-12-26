#!/usr/bin/env python3
"""Append sealed parcel 10 slice 10p fixtures and checks, then reseal.

Provenance: rules transcribed from the whatsapp-rust oracle at
162a04aa152007cdb9f7fe817dfd8aa6381cc9d2
(storages/sqlite-storage/src/sqlite_store.rs pragma set and
order, journal_mode WAL setup, reader-pool decline, and
migrations.rs registry). The oracle was read, not executed.
Expected values are computed here from those rules,
independently of the candidate. Append-only after P10-4448
and idempotent (10p checks are stripped and re-added).
Engine limit: pkg/bsqlite rejects temp_store and
journal_size_limit; the applied pragma set skips exactly
those two, the oracle list stays sealed as the model.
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

MIGRATIONS = [
    ["20250814035031", "2025-08-14-035031_initial"],
    ["202509230322320000", "2025-09-23-032232-0000_add_multi_account_support"],
    ["20251204000000", "2025-12-04-000000_add_skdm_recipients"],
    ["20251211000000", "2025-12-11-000000_add_lid_pn_mapping"],
    ["20251224000000", "2025-12-24-000000_add_whatsapp_web_alignment"],
    ["20260205000000", "2026-02-05-000000_add_props_hash"],
    ["20260212000000", "2026-02-12-000000_add_tc_tokens"],
    ["20260312000000", "2026-03-12-000000_add_next_pre_key_id"],
    ["20260315000000", "2026-03-15-000000_add_sent_messages"],
    ["20260323000000", "2026-03-23-000000_add_nct_salt"],
    ["20260326000000", "2026-03-26-000000_unified_sender_key_devices"],
    ["20260331000000", "2026-03-31-000000_add_device_registry_raw_id"],
    ["20260406171140", "2026-04-06-171140_add_server_has_prekeys"],
    ["20260426000000", "2026-04-26-000000_add_server_cert_chain"],
    ["20260513000000", "2026-05-13-000000_add_login_counter"],
    ["20260528000000", "2026-05-28-000000_add_msg_secrets"],
    ["20260531000000", "2026-05-31-000000_msg_secret_expires_at"],
    ["20260601000000", "2026-06-01-000000_add_group_metadata"],
    ["20260610000000", "2026-06-10-000000_add_first_unupload_pk_id"],
    ["20260626000000", "2026-06-26-000000_add_pending_inbound_messages"],
    ["20260702000000", "2026-07-02-000000_add_lid_migrated"],
    ["20260703000000", "2026-07-03-000000_add_signed_prekey_rotation"],
    ["20260703000001", "2026-07-03-000001_add_read_receipts_privacy"],
    ["20260816000000", "2026-08-16-000000_add_client_expiration"],
    ["20260831000000", "2026-08-31-000000_normalize_legacy_user_server"],
    ["20260903000000", "2026-09-03-000000_drop_redundant_device_id_indexes"],
    ["20260903000001", "2026-09-03-000001_drop_dead_device_registry_indexes"],
    ["20260904000000", "2026-09-04-000000_index_base_keys_created_at"],
    ["20260904000001", "2026-09-04-000001_drop_remaining_device_id_indexes"],
    ["20260904000002", "2026-09-04-000002_index_sender_key_devices_by_device_jid"],
    ["20260916000000", "2026-09-16-000000_drop_msg_secrets_created_at"],
    ["20260916000001", "2026-09-16-000001_msg_secrets_partial_expiry_index"],
    ["20260929000000", "2026-09-29-000000_add_status_privacy"],
    ["20261105000000", "2026-11-05-000000_add_mobile_session_binding"],
    ["20261129000000", "2026-11-29-000000_add_chat_labels"],
    ["20261204000000", "2026-12-04-000000_add_kyber_prekeys"],
    ["20261205000000", "2026-12-05-000000_add_kyber_set_plan"],
    ["20261206000000", "2026-12-06-000000_add_wasa_active_roots"],
    ["20261212000000", "2026-12-12-000000_business_directory"],
    ["20261213000000", "2026-12-13-000000_add_device_registry_adv_account_type"],
    ["20261214000000", "2026-12-14-000000_business_directory_column"],
    ["20261220000000", "2026-12-20-000000_add_link_preview_settings"],
]


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, sort_keys=True)
                    + "\n", encoding="utf-8")


def is_shared_cache(url: str) -> bool:
    if not url.startswith("file:") or "?" not in url:
        return False
    query = url.split("?", 1)[1].split("#", 1)[0]
    for param in query.split("&"):
        if "=" in param:
            key, value = param.split("=", 1)
            if key == "cache" and value.lower() == "shared":
                return True
    return False


def reader_decline(mode: str, url: str, size: int):
    if size == 0:
        return None
    if mode.lower() != "wal":
        return f"journal_mode is '{mode}', not WAL"
    if is_shared_cache(url):
        return ("the URI opts into shared cache, whose "
                "table locks block the writer")
    return None


def fixture():
    pragmas = [
        "PRAGMA busy_timeout = 30000",
        "PRAGMA synchronous = NORMAL",
        "PRAGMA cache_size = -512",
        "PRAGMA temp_store = memory",
        "PRAGMA foreign_keys = ON",
        "PRAGMA journal_size_limit = 33554432",
    ]
    decline_raw = [
        ["wal", "store.db", 1],
        ["WAL", "store.db", 2],
        ["delete", "store.db", 0],
        ["delete", "store.db", 1],
        ["memory", "file:memdb?mode=memory&cache=shared", 1],
        ["wal", "file:store.db?mode=memory&cache=shared", 1],
        ["wal", "file:store.db?cache=private", 1],
    ]
    decline = [{"mode": m, "url": u, "size": s,
                "expect": reader_decline(m, u, s)}
               for m, u, s in decline_raw]
    shared_raw = [
        "file:store.db?cache=SHARED#frag",
        "file:store.db?cache=private",
        "store.db?cache=shared",
        "file:store.db",
        "file:store.db?mode=memory&cache=shared",
        "file:store.db?xcache=shared",
    ]
    shared = [{"url": u, "expect": is_shared_cache(u)}
              for u in shared_raw]
    versions = [v for v, _ in MIGRATIONS]
    pending_raw = [
        [],
        versions,
        ["20250814035031", "99999999999999"],
        versions[:20],
        versions[20:],
    ]
    pending = []
    for applied in pending_raw:
        rest = [[v, n] for v, n in MIGRATIONS
                if v not in set(applied)]
        pending.append({"applied": applied,
                        "expect_len": len(rest),
                        "expect_first": rest[0][0] if rest else None,
                        "expect_last": rest[-1][0] if rest else None})
    return {"pragmas": pragmas, "decline": decline,
            "shared": shared, "migrations": MIGRATIONS,
            "pending": pending}


def build_checks(fx):
    checks = []

    def add(kind, case, desc):
        checks.append({"kind": kind, "case": case, "desc": desc})

    for i in range(len(fx["pragmas"])):
        add("10p.pragma", i, "sqlite pragma oracle order")
    add("10p.wal_live", 0, "journal mode wal on real file")
    add("10p.wal_live", 1, "wal persists across reopen")
    for i in range(len(fx["decline"])):
        add("10p.decline", i, "reader pool decline decision")
    for i in range(len(fx["shared"])):
        add("10p.shared_cache", i, "shared cache detection")
    add("10p.registry", 0, "migration registry count")
    add("10p.registry", 1, "migration registry first")
    add("10p.registry", 2, "migration registry last")
    for i in range(len(fx["pending"])):
        add("10p.pending", i, "pending migrations filter")
    add("invariant.10p.pending_partition", None,
        "pending partitions the registry invariant")
    add("invariant.10p.decline_only_without_wal", None,
        "readers decline only without wal invariant")
    return checks


def main() -> int:
    fx = fixture()
    write_json(CONTRACT / "fixtures" / "sqlite_wal.json", fx)
    data = json.loads((CONTRACT / "checks.json").read_text())
    base = [c for c in data["checks"]
            if not c["kind"].startswith(
                ("10p.", "invariant.10p."))]
    new = build_checks(fx)
    checks = base + new
    for i, c in enumerate(checks):
        c["id"] = f"P10-{i + 1:03d}"
    slice_name = data.get("slice", "10a")
    if "10p" not in slice_name:
        slice_name = slice_name + "+10p"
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
          f"{len(checks)} checks ({len(new)} in 10p), "
          f"{len(entries)} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
