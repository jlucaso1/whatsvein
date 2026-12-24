#!/usr/bin/env python3
"""Append sealed parcel 10 slice 10b fixtures and checks, then reseal.

Provenance: rules transcribed from the whatsapp-rust oracle at
162a04aa152007cdb9f7fe817dfd8aa6381cc9d2 (wacore/src/store/traits.rs,
device.rs, commands.rs, persistence.rs, in_memory.rs,
signal_cache.rs). The oracle was read, not executed. Expected values
are computed here from those rules, independently of the candidate.
Run after seal.py; idempotent (10b checks are stripped and re-added).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONTRACT = HERE.parent
SKIP_DIRS = {"target", ".oracle-target", "__pycache__", ".blood", ".git"}
ORACLE_PIN = "162a04aa152007cdb9f7fe817dfd8aa6381cc9d2"
MIN_NOTICE = 3 * 86_400
KYBER_LIMIT = (1 << 24) - 1


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n",
                    encoding="utf-8")


def decide(current, t, now, version):
    held = current if current and current["version"] == version else None
    if t is None:
        return {"code": "Clear", "expires_at": None}
    if held and t >= held["expires_at"]:
        return {"code": "Unchanged", "expires_at": None}
    return {"code": "Set", "expires_at": max(t, now + MIN_NOTICE)}


def summary(d):
    def opt(v):
        return "none" if v is None else str(v)
    return (
        f"pn={opt(d['pn'])} lid={opt(d['lid'])} reg={d['reg']} "
        f"push={d['push']} app={d['app'][0]}.{d['app'][1]}.{d['app'][2]} "
        f"fetched={d['fetched']} next={d['next']} first={d['first']} "
        f"server_prekeys={str(d['server_prekeys']).lower()} "
        f"login={d['login']} lid_migrated={str(d['lid_migrated']).lower()} "
        f"rotation={d['rotation']} "
        f"read_receipts_disabled={str(d['rrd']).lower()} "
        f"salt={opt(d['salt'])} salt_seen={str(d['salt_seen']).lower()} "
        f"props_hash={opt(d['props_hash'])} profile={d['profile']} "
        f"signed_id={d['signed_id']} account={opt(d['account'])} "
        f"mobile={str(d['mobile']).lower()} cert={str(d['cert']).lower()} "
        f"expiration={opt(d['expiration'])} "
        f"status_privacy={opt(d['status_privacy'])} edge={opt(d['edge'])}")


def default_device():
    return {"pn": None, "lid": None, "reg": 424242, "push": "",
            "app": [2, 3000, 1054751086], "fetched": 0, "next": 1,
            "first": 0, "server_prekeys": False, "login": 0,
            "lid_migrated": False, "rotation": 1000, "rrd": False,
            "salt": None, "salt_seen": False, "props_hash": None,
            "profile": "web", "signed_id": 1, "account": None,
            "mobile": False, "cert": False, "expiration": None,
            "status_privacy": None, "edge": None}


def commands():
    # name, params, debug, mutation of default device at now=5000
    rows = [
        ("SetId", {"jid": "15550000001:33@s.whatsapp.net"},
         "SetId(15550000001:33@s.whatsapp.net)", {"pn": "15550000001:33@s.whatsapp.net"}),
        ("SetIdNone", {}, "SetId(None)", {}),
        ("SetMobileSessionBinding", {}, "SetMobileSessionBinding([REDACTED])",
         {"mobile": True}),
        ("CompleteMobileRegistration", {},
         "CompleteMobileRegistration([REDACTED])",
         {"mobile": True, "pn": "15550000001@s.whatsapp.net",
          "lid": "123456789@lid"}),
        ("SetLid", {"jid": "123456789:2@lid"}, "SetLid(123456789:2@lid)",
         {"lid": "123456789:2@lid"}),
        ("SetPushName", {"value": "Ada"}, 'SetPushName("Ada")', {"push": "Ada"}),
        ("SetAccount", {}, "SetAccount(Some([1, 2, 3]))", {"account": 3}),
        ("SetAppVersion", {}, "SetAppVersion(2.3000.99)",
         {"app": [2, 3000, 99], "fetched": 5000}),
        ("SetDeviceProps", {}, "SetDeviceProps(os=Some(\"linux\"))", {}),
        ("SetClientProfile", {"value": "desktop"},
         'SetClientProfile("desktop")', {"profile": "desktop"}),
        ("SetPropsHash", {"value": "abc123"}, 'SetPropsHash(Some("abc123"))',
         {"props_hash": "abc123"}),
        ("SetPreKeyWatermarks", {}, "SetPreKeyWatermarks { next_pre_key_id: 40, first_unupload_pre_key_id: 17 }",
         {"next": 40, "first": 17}),
        ("SetAdvSecretKey", {}, "SetAdvSecretKey(..)", {}),
        ("SetNctSalt", {}, "SetNctSalt(Some([9, 8]))",
         {"salt": 2, "salt_seen": True}),
        ("SetNctSaltNone", {}, "SetNctSalt(None)", {"salt_seen": True}),
        ("SetNctSaltFromHistorySync", {}, "SetNctSaltFromHistorySync([7, 7, 7])",
         {"salt": 3}),
        ("SetNctSaltFromHistorySyncEmpty", {}, "SetNctSaltFromHistorySync([])", {}),
        ("SetStatusPrivacy", {}, "SetStatusPrivacy(..)", {"status_privacy": 2}),
        ("SetServerCertChain", {}, "SetServerCertChain(verified=true)",
         {"cert": True}),
        ("ClearServerCertChain", {}, "ClearServerCertChain", {}),
        ("IncrementLoginCounter", {}, "IncrementLoginCounter", {"login": 1}),
        ("SetLidMigrated", {}, "SetLidMigrated(true)", {"lid_migrated": True}),
        ("SetServerClientExpiration", {},
         "SetServerClientExpiration(Some(1900000000))",
         {"expiration": 1900000000}),
        ("SetSignedPreKey", {},
         "SetSignedPreKey { id: 9, rotation_ms: 777, .. }",
         {"signed_id": 9, "rotation": 777}),
        ("SetSignedPreKeyRotationBaseline", {},
         "SetSignedPreKeyRotationBaseline(555)", {"rotation": 555}),
        ("SetReadReceiptsDisabled", {}, "SetReadReceiptsDisabled(true)",
         {"rrd": True}),
    ]
    out = []
    for name, params, debug, mutation in rows:
        d = default_device()
        d.update(mutation)
        out.append({"name": name, "params": params, "debug": debug,
                    "summary": summary(d)})
    return out


def fixture():
    exp_cases = [
        (None, None, 1000, [2, 3000, 1]),
        (None, 2000, 1000, [2, 3000, 1]),
        (None, 1000 + MIN_NOTICE + 5, 1000, [2, 3000, 1]),
        ({"expires_at": 500000, "version": [2, 3000, 1]}, 500000, 1000, [2, 3000, 1]),
        ({"expires_at": 500000, "version": [2, 3000, 1]}, 600000, 1000, [2, 3000, 1]),
        ({"expires_at": 500000, "version": [2, 3000, 1]}, 400000, 1000, [2, 3000, 1]),
        ({"expires_at": 500000, "version": [2, 3000, 0]}, 600000, 1000, [2, 3000, 1]),
        ({"expires_at": 500000, "version": [2, 3000, 1]}, None, 1000, [2, 3000, 1]),
        ({"expires_at": 1000 + MIN_NOTICE, "version": [2, 3000, 1]}, 2000, 3000, [2, 3000, 1]),
        (None, -5, 1000, [1, 0, 0]),
    ]
    identity_pub = bytes([0x11]) * 32
    noise_pub = bytes([0x22]) * 32
    digest = hashlib.sha256(
        b"whatsapp-rust/mobile-registration-identity/v1"
        + identity_pub + noise_pub).hexdigest()
    return {
        "constants": {
            "wa_web_version": [2, 3000, 1054751086],
            "min_notice_secs": MIN_NOTICE,
            "kyber_limit": KYBER_LIMIT,
            "max_sent_messages": 4096,
            "max_msg_secrets": 8192,
            "cache_max_entries": 2000,
            "cache_recent_removals": 64,
            "cache_cold_attempts": 2,
            "cache_slack_divisor": 8,
            "cache_slack_floor": 16,
            "bootstrap_batch": 100,
            "identity_change_capacity": 1024,
        },
        "expiration": [
            {"current": c, "t": t, "now": now, "version": v,
             "expect": decide(c, t, now, v)}
            for c, t, now, v in exp_cases],
        "watermark": [
            {"max": m, "expect": m + max(m // 8, 16)}
            for m in [0, 1, 16, 128, 129, 2000, 100000]],
        "user_of": [
            {"address": a, "expect": e} for a, e in [
                ("1555@c.us", "1555"), ("1555:33@c.us", "1555"),
                ("123@lid", "123"), ("123:2@lid_pq", "123"),
                ("123@lid_status", "123"), ("plain", "plain"),
                ("a:b@c", "a"), ("@lid", "")]],
        "matches_user": [
            {"address": a, "user": u, "expect": e} for a, u, e in [
                ("1555@c.us", "1555", True), ("1555:3@c.us", "1555", True),
                ("15555@c.us", "1555", False), ("1555", "1555", False),
                ("1555@c.us", "155", False), ("x@lid", "x", True)]],
        "companion": [
            {"address": a, "device_id": d, "expect": e} for a, d, e in [
                ("1555@c.us", 0, False), ("1555@c.us", 3, True),
                ("123@lid_pq", 0, True), ("123:2@lid", 0, True),
                ("123@lid", 0, False), ("120@g.us", 0, False)]],
        "device_default_summary": summary(default_device()),
        "identity_hash": digest,
        "companion_data": {
            "e_regid": (424242).to_bytes(4, "big").hex(),
            "e_skey_id": (1).to_bytes(4, "big")[1:].hex(),
        },
        "commands": commands(),
        "kyber_reserve": {
            "sequence": [10, 5],
            "starts": [1, 11],
            "wrap_count": KYBER_LIMIT - 16,
            "wrap_start": 16,
            "after_wrap_start": 1,
        },
        "defaults_errors": [
            {"kind": "kyber_store", "code": "Io",
             "detail": "backend does not store Kyber prekeys"},
            {"kind": "kyber_reserve", "code": "Io",
             "detail": "backend does not store Kyber prekeys"},
            {"kind": "enumerate", "code": "Io",
             "detail": "backend cannot enumerate orphaned device state for hosted identity recovery"},
            {"kind": "retirement_put", "code": "Io",
             "detail": "group retirement intent unsupported"},
            {"kind": "retirement_get", "code": "Io",
             "detail": "group retirement intent unsupported"},
            {"kind": "retirement_clear", "code": "Io",
             "detail": "group retirement intent unsupported"},
            {"kind": "pending_store", "code": "Validation",
             "detail": "backend does not support the pending inbound buffer required by the durability hook"},
            {"kind": "pending_get", "code": "Validation",
             "detail": "backend does not support the pending inbound buffer required by the durability hook"},
            {"kind": "mobile_init", "code": "InvalidConfig",
             "detail": "atomic mobile initialization is unsupported by this backend"},
            {"kind": "link_save", "code": "InvalidConfig",
             "detail": "link preview settings storage is unsupported by this backend"},
            {"kind": "sent_read", "code": "Io",
             "detail": "backend does not support non-consuming sent-message reads"},
            {"kind": "wasa_get", "code": "Validation",
             "detail": "backend does not support persisting active WASA root secrets"},
            {"kind": "account_types_mismatch", "code": "Validation",
             "detail": "device list and account type counts differ (records: 2, updates: 1)"},
        ],
        "trim": [
            {"len": n, "target": (3072 if n >= 4096 else None)}
            for n in [0, 4095, 4096, 5000]],
    }


def build_checks(fx):
    checks = []

    def add(kind, case, desc):
        checks.append({"kind": kind, "case": case, "desc": desc})

    add("b_constants", None, "slice 10b constants")
    add("b_device_defaults", None, "device defaults and registration")
    add("b_props", None, "device props override builders and apply")
    add("b_history_config", None, "default history sync config")
    add("b_cert_chain", None, "cached cert chain verified and legacy")
    add("b_identity_hash", None, "mobile identity hash")
    add("b_companion_data", None, "companion registration data fields")
    add("b_key_pair_serde", None, "key pair serde bytes roundtrip")
    for i in range(len(fx["expiration"])):
        add("b_expiration", i, "client expiration decision")
    for i, c in enumerate(fx["commands"]):
        add("b_command", i, f"command {c['name']} apply and debug")
    add("b_command_salt_guards", None, "history sync salt guards")
    add("b_command_login_saturate", None, "login counter saturates")
    for i in range(len(fx["defaults_errors"])):
        add("b_default_error", i, "trait default fail-closed error")
    add("b_defaults_benign", None, "trait defaults benign values")
    add("b_backend_signal", None, "in-memory signal store roundtrip")
    add("b_backend_batches", None, "derived batch helpers over memory layer")
    add("b_backend_kyber", None, "in-memory kyber rows and plan")
    add("b_backend_kyber_reserve", None, "kyber id reservation wrap")
    add("b_backend_atomic_retire", None, "atomic session and kyber retirement")
    add("b_backend_protocol", None, "in-memory protocol store roundtrip")
    add("b_backend_lid_pn", None, "lid pn reverse index")
    add("b_backend_device_list", None, "device list account types")
    add("b_backend_group_meta", None, "group metadata and retirement intent")
    add("b_backend_tc", None, "tc token merges and expiry")
    add("b_backend_sent", None, "sent message store and expiry")
    add("b_backend_pending", None, "pending inbound conditional mutations")
    add("b_backend_pending_group", None, "pending inbound bounded group read")
    add("b_backend_msg_secret", None, "message secret merge and expiry")
    add("b_backend_device", None, "device store create save load")
    add("b_backend_mobile_init", None, "mobile initialize empty namespace")
    add("b_persistence", None, "persistence decisions and dirty state")
    for i in range(len(fx["watermark"])):
        add("b_watermark", i, "signal cache high watermark")
    for i in range(len(fx["user_of"])):
        add("b_user_of", i, "user of protocol address")
    for i in range(len(fx["matches_user"])):
        add("b_matches_user", i, "protocol address matches user")
    for i in range(len(fx["companion"])):
        add("b_companion", i, "companion identity address")
    add("b_user_cache", None, "user indexed cache superset and removals")
    add("b_wire_gate", None, "pending wire gate set")
    add("b_byte_cache", None, "byte cache dirty deleted flush plan")
    add("b_byte_cache_evict", None, "byte cache clean eviction")
    add("b_cache_errors", None, "signal cache error models")
    for i in range(len(fx["trim"])):
        add("b_trim", i, "sent message trim target")
    add("invariant.b_expiration_forward_only", None,
        "expiration never extends")
    add("invariant.b_command_idempotent_salt", None,
        "history salt does not resurrect")
    return checks


def main() -> int:
    fx = fixture()
    write_json(CONTRACT / "fixtures" / "store10b.json", fx)
    data = json.loads((CONTRACT / "checks.json").read_text())
    base = [c for c in data["checks"]
            if not c["kind"].startswith(("b_", "invariant.b_"))]
    new = build_checks(fx)
    checks = base + new
    for i, c in enumerate(checks):
        c["id"] = f"P10-{i + 1:03d}"
    write_json(CONTRACT / "checks.json",
               {"parcel": "parcel10", "slice": "10a+10b+10c+10d",
                "oracle_pin": ORACLE_PIN, "blood": "0.0.22",
                "count": len(checks), "checks": checks})
    lines = ["# Parcel 10 slices 10a, 10b, 10c and 10d sealed checks", "",
             f"{len(checks)} checks. Oracle pin `{ORACLE_PIN}`.", ""]
    lines += [f"- {c['id']} {c['kind']} {c['case']}: {c['desc']}"
              for c in checks]
    (CONTRACT / "checks.md").write_text("\n".join(lines) + "\n",
                                        encoding="utf-8")
    entries = []
    for path in sorted(CONTRACT.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(CONTRACT)
        if any(part in SKIP_DIRS for part in rel.parts):
            continue
        if rel.as_posix() in ("MANIFEST.json", "MANIFEST.sha256"):
            continue
        entries.append({"path": rel.as_posix(),
                        "bytes": path.stat().st_size,
                        "sha256": hashlib.sha256(
                            path.read_bytes()).hexdigest()})
    manifest = {"parcel": "parcel10", "slice": "10a+10b+10c+10d",
                "blood": "0.0.22", "oracle_pin": ORACLE_PIN,
                "checks": ["checks/run_checks.py"],
                "file_count": len(entries), "files": entries}
    write_json(CONTRACT / "MANIFEST.json", manifest)
    sha_lines = [f"{e['sha256']}  {e['path']}" for e in entries]
    sha_lines.append(
        f"{hashlib.sha256((CONTRACT / 'MANIFEST.json').read_bytes()).hexdigest()}"
        "  MANIFEST.json")
    (CONTRACT / "MANIFEST.sha256").write_text(
        "\n".join(sorted(sha_lines,
                         key=lambda line: line.split("  ", 1)[1])) + "\n",
        encoding="utf-8")
    print(f"sealed parcel10 slices 10a+10b+10c+10d: {len(checks)} checks "
          f"({len(new)} in 10b), {len(entries)} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
