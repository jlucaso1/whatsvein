#!/usr/bin/env python3
"""Harness generation for parcel 10 slice 10af checks.

Imported by run_checks.py; kinds are prefixed `10af.`.
Fixture data is fixtures/sqlite_device.json.
"""

from __future__ import annotations

P = "parcel10_core"

HEAD = [
    "provide { std.sys.Host } {",
    "    let dir = std.r#test.TempDir.with_prefix(\"p10af\")?",
    "    defer std.r#test.TempDir.close_quiet(move dir)",
    "    let path = \"${dir.path()}/store.db\"",
    f"    let cfg = {P}.sqlite_config_default(path.clone())",
]

FULL = [
    "    let full = fx_device()",
    f"    full.pn = Option.Some({P}.parse_jid("
    "\"5511999999999:4@s.whatsapp.net\")?)",
    f"    full.lid = Option.Some({P}.parse_jid("
    "\"123456:4@lid\")?)",
    "    full.push_name = \"push\"",
    "    full.account = Option.Some([10, 2, 1, 2])",
    "    full.edge_routing_info = Option.Some([8, 8])",
    "    full.props_hash = Option.Some(\"hash\")",
    "    full.next_pre_key_id = 41",
    "    full.first_unupload_pre_key_id = 40",
    "    full.server_has_prekeys = true",
    "    full.nct_salt = Option.Some([6, 6, 6])",
    "    full.status_privacy = Option.Some([8, 1, 16, 7])",
    f"    full.server_cert_chain = Option.Some({P}."
    "CachedServerCertChain { intermediate: "
    f"{P}.CachedNoiseCert {{ key: fx_fill32(11), "
    "not_before: 100, not_after: 200 }, leaf: "
    f"{P}.CachedNoiseCert {{ key: fx_fill32(12), "
    "not_before: 0, not_after: 300 }, "
    "signature_verified: true })",
    "    full.login_counter = 5",
    "    full.lid_migrated = true",
    "    full.read_receipts_disabled = true",
    f"    full.server_client_expiration = Option.Some({P}."
    "ServerClientExpiration { expires_at: 1893456000, "
    f"version: {P}.app_version(2, 3000, 1054751086) }})",
    "    full.mobile_session = "
    "Option.Some(\"{\\\"schema_version\\\":1}\")",
    "    full.app_version_last_fetched_ms = 123456789",
]


def q(s) -> str:
    return '"' + str(s).replace("\\", "\\\\").replace(
        '"', '\\"').replace("$", "\\$") + '"'


def raw(sql: str) -> list[str]:
    return [
        "    {",
        "        let db = bsqlite.Database.open_rw("
        "path.clone())?",
        "        defer bsqlite.Database.close(move db)",
        f"        let _ = db.exec({q(sql)})?",
        "    }",
    ]


def refused_msg(call: str, needle: str) -> list[str]:
    return [
        "    let refused = try {",
        f"        let _ = {call}",
        '        ""',
        "    } catch {",
        f"        e => {P}.StoreError.message(e)",
        "    }",
        f"    assert refused.contains({q(needle)})",
    ]


def load() -> str:
    return f"{P}.sqlite_load_device(cfg.clone())?.get()?"


def live(case: int, fx) -> list[str]:
    lines = list(HEAD)
    err = fx["errors"]
    if case == 0:
        lines += FULL + [
            f"    assert !{P}.sqlite_device_exists("
            "cfg.clone(), 1)?",
            f"    assert {P}.sqlite_load_device("
            "cfg.clone())?.is_none()",
            f"    assert {P}.sqlite_provision_device("
            "cfg.clone(), full.clone())? == 1",
            f"    assert {P}.sqlite_device_exists("
            "cfg.clone(), 1)?",
            f"    let device = {load()}",
            "    assert device.pn.is_none()",
            "    assert device.lid.is_none()",
            "    assert device.account.is_none()",
            "    assert device.edge_routing_info.is_none()",
            "    assert device.props_hash.is_none()",
            "    assert device.nct_salt.is_none()",
            "    assert device.status_privacy.is_none()",
            "    assert device.server_cert_chain.is_none()",
            "    assert device.server_client_expiration"
            ".is_none()",
            "    assert device.login_counter == 0",
            "    assert !device.lid_migrated",
            "    assert !device.read_receipts_disabled",
            "    assert device.registration_id == 424242",
            "    assert device.push_name == \"push\"",
            "    assert device.next_pre_key_id == 41",
            "    assert device.first_unupload_pre_key_id"
            " == 40",
            "    assert device.server_has_prekeys",
            "    assert device.mobile_session == "
            "Option.Some(\"{\\\"schema_version\\\":1}\")",
            "    assert device.client_profile == \"web\"",
        ]
        lines += refused_msg(
            f"{P}.sqlite_provision_device(cfg.clone(), "
            "fx_device())?",
            "database operation error")
    elif case == 1:
        lines += FULL + [
            f"    let first = {P}.sqlite_create_device("
            "cfg.clone(), fx_device())?",
            f"    let second = {P}.sqlite_create_device("
            "cfg.clone(), fx_device())?",
            "    assert second == first + 1",
            f"    let linked = {P}.sqlite_config_default("
            "path.clone())",
            "    linked.device_id = second",
            f"    {P}.sqlite_save_device(linked, "
            "full.clone())?",
            f"    let listed = {P}.sqlite_list_devices("
            "cfg.clone())?",
            "    assert listed.len() == 2",
            "    assert listed[0].id == first",
            "    assert !listed[0].linked",
            "    assert listed[1].id == second",
            "    assert listed[1].linked",
            "    assert listed[1].push_name == \"push\"",
            "    assert listed[1].lid.is_some()",
            f"    {P}.sqlite_remove_device(cfg.clone(), "
            "second)?",
            f"    assert !{P}.sqlite_device_exists("
            "cfg.clone(), second)?",
            f"    let third = {P}.sqlite_create_device("
            "cfg.clone(), fx_device())?",
            "    assert third > second",
        ]
        lines += refused_msg(
            f"{P}.sqlite_remove_device(cfg.clone(), "
            "second)?",
            err["not_found"])
    elif case == 2:
        lines += FULL + [
            f"    {P}.sqlite_save_device(cfg.clone(), "
            "full.clone())?",
            f"    let device = {load()}",
            f"    assert {P}.device_summary(device.clone())"
            f" == {P}.device_summary(full.clone())",
            "    assert device.pn.clone().get()?.render()"
            " == \"5511999999999:4@s.whatsapp.net\"",
            "    assert device.lid.clone().get()?.render()"
            " == \"123456:4@lid\"",
            "    assert device.account == "
            "Option.Some([10, 2, 1, 2])",
            "    assert device.status_privacy == "
            "Option.Some([8, 1, 16, 7])",
            "    let chain = device.server_cert_chain"
            ".clone().get()?",
            "    assert chain.signature_verified",
            "    assert chain.intermediate.key == "
            "fx_fill32(11)",
            "    assert chain.leaf.not_before == 0",
            "    assert device.login_counter == 5",
            "    let renamed = full.clone()",
            "    renamed.push_name = \"renamed\"",
            "    renamed.pn = Option.None",
            f"    {P}.sqlite_save_device(cfg.clone(), "
            "renamed)?",
            f"    assert {load()}.push_name == \"renamed\"",
            f"    assert {P}.sqlite_list_devices("
            "cfg.clone())?.len() == 1",
            "    let bad = full.clone()",
            "    bad.mobile_session = "
            "Option.Some(\"not json\")",
        ]
        lines += refused_msg(
            f"{P}.sqlite_save_device(cfg.clone(), bad)?",
            err["binding_invalid"])
    elif case == 3:
        lines += FULL + [
            f"    {P}.sqlite_save_device(cfg.clone(), "
            "full.clone())?",
        ]
        lines += raw(
            "UPDATE device SET pn = 'junk', lid = '', "
            "status_privacy = X'10', "
            "server_cert_chain = X'FF', "
            "server_client_expiration = 'junk', "
            "app_version_tertiary = -5")
        lines += [
            f"    let device = {load()}",
            "    assert device.pn.is_none()",
            "    assert device.lid.is_none()",
            "    assert device.status_privacy.is_none()",
            "    assert device.server_cert_chain.is_none()",
            "    assert device.server_client_expiration"
            ".is_none()",
            "    assert device.app_version_tertiary == 0",
        ]
        lines += raw(
            "UPDATE device SET status_privacy = "
            "X'120161'")
        lines += [
            f"    assert {load()}.status_privacy.is_none()",
        ]
    elif case == 4:
        lines += FULL + [
            f"    {P}.sqlite_save_device(cfg.clone(), "
            "full.clone())?",
        ]
        lines += raw(
            "UPDATE device SET account = X'FF'")
        lines += [
            "    let account_error = try {",
            f"        let _ = {P}.sqlite_load_device("
            "cfg.clone())?",
            '        ""',
            "    } catch {",
            f"        e => {P}.StoreError.code(e)",
            "    }",
            "    assert account_error == \"Serialization\"",
        ]
        lines += raw(
            "UPDATE device SET account = NULL, "
            "noise_key = X'0102'")
        lines += refused_msg(
            f"{P}.sqlite_load_device(cfg.clone())?",
            err["key_pair"])
        lines += [
            f"    {P}.sqlite_save_device(cfg.clone(), "
            "full.clone())?",
        ]
        lines += raw(
            "UPDATE device SET "
            "signed_pre_key_signature = X'01'")
        lines += refused_msg(
            f"{P}.sqlite_load_device(cfg.clone())?",
            err["signature"])
        lines += [
            f"    {P}.sqlite_save_device(cfg.clone(), "
            "full.clone())?",
        ]
        lines += raw(
            "UPDATE device SET adv_secret_key = X'01'")
        lines += refused_msg(
            f"{P}.sqlite_load_device(cfg.clone())?",
            err["adv"])
    elif case == 5:
        lines += FULL + [
            f"    {P}.sqlite_save_device(cfg.clone(), "
            "full.clone())?",
        ]
        lines += raw(
            "UPDATE device SET "
            "mobile_session_binding = 'text'")
        lines += refused_msg(
            f"{P}.sqlite_load_device(cfg.clone())?",
            err["binding_oversized"])
        lines += raw(
            "UPDATE device SET "
            "mobile_session_binding = zeroblob(1048577)")
        lines += refused_msg(
            f"{P}.sqlite_load_device(cfg.clone())?",
            err["binding_oversized"])
        lines += raw(
            "UPDATE device SET "
            "mobile_session_binding = X'7B7D'")
        lines += [
            f"    assert {load()}.mobile_session == "
            "Option.Some(\"{}\")",
        ]
        lines += raw(
            "UPDATE device SET "
            "mobile_session_binding = X'5B5D'")
        lines += refused_msg(
            f"{P}.sqlite_load_device(cfg.clone())?",
            err["binding_invalid"])
        lines += raw(
            "UPDATE device SET "
            "mobile_session_binding = NULL")
        lines += [
            f"    assert {load()}.mobile_session.is_none()",
        ]
    elif case == 6:
        lines += FULL + [
            f"    let first = {P}.sqlite_create_device("
            "cfg.clone(), fx_device())?",
            f"    let second = {P}.sqlite_create_device("
            "cfg.clone(), fx_device())?",
            f"    {P}.sqlite_ensure_chat_label_entries("
            "cfg.clone())?",
            "    for id in [first, second] {",
            "        let db = bsqlite.Database.open_rw("
            "path.clone())?",
            "        defer bsqlite.Database.close(move db)",
            "        let _ = db.exec(\"INSERT INTO "
            "identities (address, key, device_id) "
            "VALUES ('a', X'01', ${id})\")?",
            "        let _ = db.exec(\"INSERT INTO "
            "sessions (address, record, device_id) "
            "VALUES ('a', X'01', ${id})\")?",
            "        let _ = db.exec(\"INSERT INTO "
            "app_state_keys (key_id, key_data, "
            "device_id) VALUES (X'01', X'02', ${id})\")?",
            "        let _ = db.exec(\"INSERT INTO "
            "chat_label_entries (device_id, label_id, "
            "chat_jid, name) VALUES (${id}, 'l', '', "
            "'n')\")?",
            "    }",
            f"    {P}.sqlite_store_pending_inbound("
            "cfg.clone(), \"chat@g.us\", \"200@lid\", "
            "\"m1\", [1], 100)?",
            f"    let other = {P}.sqlite_config_default("
            "path.clone())",
            "    other.device_id = second",
            f"    {P}.sqlite_store_pending_inbound("
            "other, \"chat@g.us\", \"200@lid\", \"m1\", "
            "[1], 100)?",
            f"    assert {P}.sqlite_reset_device("
            "cfg.clone(), first, full.clone())? == first",
            "    for table in [\"identities\", "
            "\"sessions\", \"app_state_keys\", "
            "\"chat_label_entries\", "
            "\"pending_inbound_messages\"] {",
            "        let db = bsqlite.Database.open_rw("
            "path.clone())?",
            "        defer bsqlite.Database.close(move db)",
            "        let gone = db.query_params("
            "\"SELECT COUNT(*) FROM ${table} WHERE "
            "device_id = ?\", "
            "[bsqlite.OwnedVal.Int(first)])?",
            "        assert gone.cell(0, 0).get()?"
            ".as_i64() == Option.Some(0)",
            "        let kept = db.query_params("
            "\"SELECT COUNT(*) FROM ${table} WHERE "
            "device_id = ?\", "
            "[bsqlite.OwnedVal.Int(second)])?",
            "        assert kept.cell(0, 0).get()?"
            ".as_i64() == Option.Some(1)",
            "    }",
            f"    let first_cfg = {P}."
            "sqlite_config_default(path.clone())",
            "    first_cfg.device_id = first",
            f"    let device = {P}.sqlite_load_device("
            "first_cfg)?.get()?",
            "    assert device.pn.is_none()",
            "    assert device.push_name == \"push\"",
        ]
        lines += refused_msg(
            f"{P}.sqlite_reset_device(cfg.clone(), 999, "
            "fx_device())?",
            err["not_found_999"])
        lines += [
            f"    {P}.sqlite_remove_device(cfg.clone(), "
            "second)?",
            f"    assert {P}.sqlite_device_exists("
            "cfg.clone(), first)?",
            f"    assert !{P}.sqlite_device_exists("
            "cfg.clone(), second)?",
        ]
    elif case == 7:
        lines += [
            "    let device = fx_device()",
            "    device.registration_id = 3000000000",
            "    device.app_version_tertiary = 4000000000",
            f"    {P}.sqlite_save_device(cfg.clone(), "
            "device)?",
            f"    let loaded = {load()}",
            "    assert loaded.registration_id == "
            "3000000000",
            "    assert loaded.app_version_tertiary == "
            "4000000000",
            "    let db = bsqlite.Database.open_rw("
            "path.clone())?",
            "    defer bsqlite.Database.close(move db)",
            "    let rows = db.query_params("
            "\"SELECT registration_id FROM device "
            "WHERE id = 1\", [])?",
            "    assert rows.cell(0, 0).get()?.as_i64() "
            "== Option.Some(-1294967296)",
        ]
    lines.append("}")
    return lines


def codec(case: int, fx) -> list[str]:
    if case == 0:
        return [
            f"    let chain = {P}.CachedServerCertChain {{"
            f" intermediate: {P}.CachedNoiseCert {{ "
            "key: fx_fill32(11), not_before: 100, "
            f"not_after: 200 }}, leaf: {P}."
            "CachedNoiseCert { key: fx_fill32(12), "
            "not_before: 0, not_after: 300 }, "
            "signature_verified: true }",
            f"    assert fx_vec_hex({P}."
            "sqlite_encode_server_cert_chain(chain.clone()))"
            f" == {q(fx['cert_hex'])}",
            f"    let decoded = {P}."
            "sqlite_decode_server_cert_chain("
            f"{P}.sqlite_encode_server_cert_chain("
            "chain.clone()))?",
            "    assert decoded.signature_verified",
            "    assert decoded.intermediate.not_before"
            " == 100",
            "    assert decoded.leaf.not_before == 0",
            "    let legacy = chain.clone()",
            "    legacy.signature_verified = false",
            f"    assert !{P}."
            "sqlite_decode_server_cert_chain("
            f"{P}.sqlite_encode_server_cert_chain("
            "legacy))?.signature_verified",
        ]
    if case == 1:
        return [
            "    let refused = try {",
            f"        let _ = {P}."
            "sqlite_decode_server_cert_chain([10, 0])?",
            '        ""',
            "    } catch {",
            f"        e => {P}.store_error_detail(e)",
            "    }",
            f"    assert refused.contains("
            f"{q(fx['errors']['cert_leaf'])})",
            "    let bad_key = try {",
            f"        let _ = {P}."
            "sqlite_decode_server_cert_chain("
            "[10, 4, 10, 2, 1, 2, 18, 0])?",
            '        ""',
            "    } catch {",
            f"        e => {P}.store_error_detail(e)",
            "    }",
            f"    assert bad_key.contains("
            f"{q(fx['errors']['cert_key'])})",
        ]
    if case == 2:
        return [
            f"    let expiration = {P}."
            "ServerClientExpiration { expires_at: "
            f"1893456000, version: {P}.app_version("
            "2, 3000, 1054751086) }",
            f"    assert {P}."
            "sqlite_encode_client_expiration(expiration)"
            f" == {q(fx['expiration_json'])}",
            f"    let roundtrip = {P}."
            "sqlite_decode_client_expiration("
            f"{P}.sqlite_encode_client_expiration("
            "expiration))",
            "    assert roundtrip.is_some()",
            "    assert roundtrip.get()?.expires_at == "
            "1893456000",
            f"    assert {P}."
            "sqlite_decode_client_expiration("
            "\"{\\\"expires_at\\\":1}\").is_none()",
            f"    assert {P}."
            "sqlite_decode_client_expiration("
            "\"{\\\"expires_at\\\":1,\\\"version\\\":"
            "[1,2]}\").is_none()",
            f"    assert {P}."
            "sqlite_decode_client_expiration("
            "\"{\\\"expires_at\\\":1.5,\\\"version\\\":"
            "[1,2,3]}\").is_none()",
        ]
    return [
        f"    assert {P}.sqlite_status_privacy_admitted("
        "[8, 1])",
        f"    assert !{P}."
        "sqlite_status_privacy_admitted([])",
        f"    assert !{P}."
        "sqlite_status_privacy_admitted([16, 1])",
        f"    assert {P}.sqlite_mobile_binding_admitted("
        "\"{}\")",
        f"    assert !{P}."
        "sqlite_mobile_binding_admitted(\"[]\")",
        f"    let tables = {P}."
        "sqlite_account_scoped_tables()",
        f"    assert tables.len() == {len(fx['scoped'])}",
    ] + [
        f"    assert tables[{i}] == {q(name)}"
        for i, name in enumerate(fx["scoped"])
    ]


def gen_10af(fx, check):
    kind, case = check["kind"], check["case"]
    if kind == "10af.sql":
        consts = ["SQLITE_DEVICE_INSERT_SQL",
                  "SQLITE_DEVICE_UPSERT_SQL",
                  "SQLITE_DEVICE_LOAD_SQL",
                  "SQLITE_DEVICE_LIST_SQL"]
        return [f"assert {P}.{consts[case]} == "
                f"{q(fx['sql'][case])}"]
    if kind == "10af.live":
        return live(case, fx)
    if kind == "10af.codec":
        return codec(case, fx)
    raise AssertionError(kind)
