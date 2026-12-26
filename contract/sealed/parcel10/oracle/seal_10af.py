#!/usr/bin/env python3
"""Append sealed parcel 10 slice 10af fixtures and checks, then reseal.

Provenance: rules transcribed from the whatsapp-rust oracle at
162a04aa152007cdb9f7fe817dfd8aa6381cc9d2
(storages/sqlite-storage/src/database.rs account administration,
sqlite_store.rs DeviceRow, FreshDeviceRow, save/load/create/list/
reset/remove and purge list, upsert_queries.rs DeviceWrite and
LoadDevice, bounded_mobile_binding.rs guarded projection, wire.rs
server cert chain codec, wacore/src/store/device.rs account and
status privacy serde shapes). The oracle was read, not executed.
Expected values are computed here from those rules, independently
of the candidate. Append-only after P10-4822 and idempotent
(10af checks are stripped and re-added).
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


# Oracle device write/load/list query shapes, binds as ?.
SQL = ['INSERT INTO device (id, lid, pn, registration_id, noise_key, identity_key, signed_pre_key, signed_pre_key_id, signed_pre_key_signature, adv_secret_key, account, push_name, app_version_primary, app_version_secondary, app_version_tertiary, app_version_last_fetched_ms, edge_routing_info, props_hash, next_pre_key_id, first_unupload_pre_key_id, server_has_prekeys, nct_salt, mobile_session_binding, status_privacy, server_cert_chain, login_counter, lid_migrated, last_signed_pre_key_rotation_ms, read_receipts_disabled, server_client_expiration) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)', 'INSERT INTO device (id, lid, pn, registration_id, noise_key, identity_key, signed_pre_key, signed_pre_key_id, signed_pre_key_signature, adv_secret_key, account, push_name, app_version_primary, app_version_secondary, app_version_tertiary, app_version_last_fetched_ms, edge_routing_info, props_hash, next_pre_key_id, first_unupload_pre_key_id, server_has_prekeys, nct_salt, mobile_session_binding, status_privacy, server_cert_chain, login_counter, lid_migrated, last_signed_pre_key_rotation_ms, read_receipts_disabled, server_client_expiration) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT (id) DO UPDATE SET lid = excluded.lid, pn = excluded.pn, registration_id = excluded.registration_id, noise_key = excluded.noise_key, identity_key = excluded.identity_key, signed_pre_key = excluded.signed_pre_key, signed_pre_key_id = excluded.signed_pre_key_id, signed_pre_key_signature = excluded.signed_pre_key_signature, adv_secret_key = excluded.adv_secret_key, account = excluded.account, push_name = excluded.push_name, app_version_primary = excluded.app_version_primary, app_version_secondary = excluded.app_version_secondary, app_version_tertiary = excluded.app_version_tertiary, app_version_last_fetched_ms = excluded.app_version_last_fetched_ms, edge_routing_info = excluded.edge_routing_info, props_hash = excluded.props_hash, next_pre_key_id = excluded.next_pre_key_id, first_unupload_pre_key_id = excluded.first_unupload_pre_key_id, server_has_prekeys = excluded.server_has_prekeys, nct_salt = excluded.nct_salt, mobile_session_binding = excluded.mobile_session_binding, status_privacy = excluded.status_privacy, server_cert_chain = excluded.server_cert_chain, login_counter = excluded.login_counter, lid_migrated = excluded.lid_migrated, last_signed_pre_key_rotation_ms = excluded.last_signed_pre_key_rotation_ms, read_receipts_disabled = excluded.read_receipts_disabled, server_client_expiration = excluded.server_client_expiration', "SELECT id, lid, pn, registration_id, noise_key, identity_key, signed_pre_key, signed_pre_key_id, signed_pre_key_signature, adv_secret_key, account, push_name, app_version_primary, app_version_secondary, app_version_tertiary, app_version_last_fetched_ms, edge_routing_info, props_hash, next_pre_key_id, nct_salt, server_has_prekeys, server_cert_chain, login_counter, first_unupload_pre_key_id, lid_migrated, last_signed_pre_key_rotation_ms, read_receipts_disabled, server_client_expiration, status_privacy, CASE WHEN mobile_session_binding IS NULL THEN NULL WHEN typeof(mobile_session_binding) = 'blob' THEN CASE WHEN length(mobile_session_binding) <= ? THEN mobile_session_binding ELSE 0 END ELSE 0 END AS mobile_session_binding FROM device WHERE id = ? LIMIT 1", 'SELECT id, pn, lid, push_name FROM device ORDER BY id ASC']

# Oracle validation wording.
ERRORS = {
    "key_pair": "Invalid KeyPair length: 2",
    "signature": "Invalid signed_pre_key_signature length",
    "adv": "Invalid adv_secret_key length",
    "binding_oversized": "oversized mobile session binding",
    "binding_invalid":
        "invalid persisted mobile session binding",
    "not_found": "not found",
    "not_found_999": "device with ID 999 not found",
    "cert_leaf": "server_cert_chain.leaf missing",
    "cert_key":
        "noise_cert.key: expected 32 bytes, got 2",
}

# Cert chain wire bytes computed from the oracle proto:
# intermediate key 11x32, 100..200; leaf key 12x32,
# not_before default omitted, not_after 300; verified.
CERT_HEX = "0a270a200b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b0b106418c80112250a200c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c18ac021801"

EXPIRATION_JSON = (
    '{"expires_at":1893456000,'
    '"version":[2,3000,1054751086]}')

SCOPED = [
    "app_state_keys", "app_state_mutation_macs",
    "app_state_versions", "base_keys", "device_registry",
    "group_metadata", "identities", "kyber_prekeys",
    "kyber_state", "lid_pn_mapping",
    "link_preview_settings", "msg_secrets",
    "pending_inbound_messages", "prekeys",
    "sender_key_devices", "sender_keys", "sent_messages",
    "sessions", "signed_prekeys", "tc_tokens",
    "wasa_active_roots",
]

LIVE = [
    "provision fresh row blanks and exists",
    "create allocate list remove ids not reissued",
    "save load full roundtrip and upsert",
    "load degradations corrupt optional state",
    "load validation identity material lengths",
    "guarded mobile binding projection",
    "reset remove purge account scoped state",
    "integer wrap registration and tertiary",
]

CODEC = [
    "cert chain wire bytes and legacy verified",
    "cert chain missing leaf and bad key length",
    "client expiration json shape and corrupt rows",
    "status privacy binding admission scoped tables",
]


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, sort_keys=True)
                    + "\n", encoding="utf-8")


def fixture():
    return {"sql": SQL, "errors": ERRORS,
            "cert_hex": CERT_HEX,
            "expiration_json": EXPIRATION_JSON,
            "scoped": SCOPED, "live": LIVE,
            "codec": CODEC}


def build_checks(fx):
    checks = []

    def add(kind, case, desc):
        checks.append({"kind": kind, "case": case,
                        "desc": desc})

    for i in range(len(fx["sql"])):
        add("10af.sql", i, "device row query shape")
    for i, desc in enumerate(fx["live"]):
        add("10af.live", i, desc)
    for i, desc in enumerate(fx["codec"]):
        add("10af.codec", i, desc)
    return checks


def main() -> int:
    fx = fixture()
    write_json(CONTRACT / "fixtures" / "sqlite_device.json",
               fx)
    data = json.loads((CONTRACT / "checks.json").read_text())
    base = [c for c in data["checks"]
            if not c["kind"].startswith(
                ("10af.",))]
    new = build_checks(fx)
    checks = base + new
    for i, c in enumerate(checks):
        c["id"] = f"P10-{i + 1:03d}"
    slice_name = data.get("slice", "10a")
    if "10af" not in slice_name:
        slice_name = slice_name + "+10af"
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
          f"{len(checks)} checks ({len(new)} in 10af), "
          f"{len(entries)} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
