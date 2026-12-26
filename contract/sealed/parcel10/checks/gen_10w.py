#!/usr/bin/env python3
"""Harness generation for parcel 10 slice 10w checks.

Imported by run_checks.py; kinds are prefixed `10w.`.
Fixture data is fixtures/sqlite_tables.json.
"""

from __future__ import annotations

P = "parcel10_core"

HEAD = [
    "provide { std.sys.Host } {",
    "    let dir = std.r#test.TempDir.with_prefix(\"p10w\")?",
    "    defer std.r#test.TempDir.close_quiet(move dir)",
    "    let path = \"${dir.path()}/store.db\"",
    f"    let cfg = {P}.sqlite_config_default(path.clone())",
]


def live(case: int) -> list[str]:
    lines = list(HEAD)
    if case == 0:
        lines += [
            f"    let written = {P}.sqlite_backend_roundtrip("
            "cfg.clone(), \"identities\", "
            "[(\"a@s.whatsapp.net\", [1, 2])], "
            "[\"a@s.whatsapp.net\"])?",
            "    assert written.len() == 1",
            f"    let pool = {P}.sqlite_reader_pool_open("
            "cfg.clone(), 2)?",
            f"    assert {P}.sqlite_reader_pool_size("
            "pool.clone()) == 2",
            "    assert pool.declined.is_none()",
            f"    let read = {P}.sqlite_reader_get_batch("
            "pool.clone(), \"identities\", "
            "[\"a@s.whatsapp.net\", \"missing\"])?",
            "    assert read.len() == 1",
            "    assert read[0].1 == [1, 2]",
            f"    assert {P}.sqlite_reader_table_count("
            "pool.clone(), \"identities\")? == 1",
            f"    assert {P}.sqlite_reader_write_refused("
            "pool.clone())?",
            f"    let first = {P}.sqlite_reader_acquire("
            "mut pool)?",
            f"    let second = {P}.sqlite_reader_acquire("
            "mut pool)?",
            "    assert first != second",
            "    let refused = try {",
            f"        let _ = {P}.sqlite_reader_acquire("
            "mut pool)?",
            "        false",
            "    } catch {",
            f"        e => {P}.StoreError.code(e) "
            "== \"Validation\"",
            "    }",
            "    assert refused",
            f"    {P}.sqlite_reader_release(mut pool)",
            f"    let _ = {P}.sqlite_reader_acquire("
            "mut pool)?",
            f"    let declined = {P}.sqlite_reader_pool_open("
            "cfg.clone(), 0)?",
            f"    assert {P}.sqlite_reader_pool_size("
            "declined.clone()) == 0",
            f"    let fallback = {P}.sqlite_reader_get_batch("
            "declined.clone(), \"identities\", "
            "[\"a@s.whatsapp.net\"])?",
            "    assert fallback.len() == 1",
            f"    assert !{P}.sqlite_reader_write_refused("
            "declined)?",
        ]
    elif case == 1:
        lines += [
            f"    {P}.sqlite_ensure_device_row(cfg.clone())?",
            f"    assert {P}.sqlite_group_retirement_intent("
            "cfg.clone(), \"g@g.us\")?.is_none()",
            f"    {P}.sqlite_set_sender_key_status("
            "cfg.clone(), \"g@g.us\", "
            "[(\"a\", true), (\"b\", false), (\"a\", false)],"
            " 50)?",
            f"    let devices = {P}."
            "sqlite_get_sender_key_devices("
            "cfg.clone(), \"g@g.us\")?",
            "    assert devices.len() == 2",
            "    assert devices[0].0 == \"a\" && !devices[0].1",
            f"    {P}.sqlite_delete_sender_key_device_rows("
            "cfg.clone(), [\"b\"])?",
            f"    assert {P}.sqlite_get_sender_key_devices("
            "cfg.clone(), \"g@g.us\")?.len() == 1",
            f"    {P}.sqlite_clear_sender_key_devices("
            "cfg.clone(), \"g@g.us\")?",
            f"    assert {P}.sqlite_get_sender_key_devices("
            "cfg.clone(), \"g@g.us\")?.is_empty()",
            "    let token: Vec<u8> = [1, 2, 3, 4, 5, 6, 7,"
            " 8, 9, 10, 11, 12, 13, 14, 15, 16]",
            f"    {P}.sqlite_put_group_retirement_intent("
            "cfg.clone(), \"g@g.us\", token.clone())?",
            f"    match {P}.sqlite_group_retirement_intent("
            "cfg.clone(), \"g@g.us\")? {",
            "        Option.Some(value) =>"
            " assert value == token,",
            "        Option.None => assert false,",
            "    }",
            f"    assert !{P}."
            "sqlite_clear_group_retirement_intent("
            "cfg.clone(), \"g@g.us\", [0])?",
            f"    assert {P}."
            "sqlite_clear_group_retirement_intent("
            "cfg, \"g@g.us\", token)?",
        ]
    elif case == 2:
        lines += [
            f"    let record = {P}.DeviceListRecord {{",
            "        user: \"222@s.whatsapp.net\",",
            "        devices: [",
            f"            {P}.device_info_new(0, Option.None),",
            f"            {P}.device_info_new(3,"
            " Option.Some(9)).with_hosting(true),",
            "        ],",
            "        timestamp: 123,",
            "        phash: Option.Some(\"2:abc\"),",
            "        raw_id: Option.Some(77),",
            "    }",
            f"    {P}.sqlite_update_device_list("
            "cfg.clone(), record.clone(), "
            f"{P}.DeviceAccountTypeUpdate.Store("
            f"{P}.AdvEncryptionType.Hosted), 200)?",
            f"    match {P}.sqlite_get_devices("
            "cfg.clone(), \"222@s.whatsapp.net\")? {",
            "        Option.Some(got) => {",
            "            assert got.devices.len() == 2",
            "            assert got.devices[1].id == 3",
            "            assert got.devices[1].key_index()"
            " == Option.Some(9)",
            "            assert got.devices[1].is_hosted()",
            "            assert got.timestamp == 123",
            "            assert got.raw_id == Option.Some(77)",
            "        },",
            "        Option.None => assert false,",
            "    }",
            f"    let types = {P}."
            "sqlite_get_device_account_types("
            "cfg.clone(), [\"222@s.whatsapp.net\","
            " \"missing\"])?",
            f"    assert types[0] == Option.Some("
            f"{P}.AdvEncryptionType.Hosted)",
            "    assert types[1].is_none()",
            f"    {P}.sqlite_update_device_list("
            "cfg.clone(), record.clone(), "
            f"{P}.DeviceAccountTypeUpdate.Preserve, 201)?",
            f"    assert {P}.sqlite_get_device_account_types("
            "cfg.clone(), [\"222@s.whatsapp.net\"])?[0] "
            f"== Option.Some({P}.AdvEncryptionType.Hosted)",
            f"    {P}.sqlite_update_device_list("
            "cfg.clone(), record.clone(), "
            f"{P}.DeviceAccountTypeUpdate.Clear, 202)?",
            f"    assert {P}.sqlite_get_device_account_types("
            "cfg.clone(), [\"222@s.whatsapp.net\"])?[0]"
            ".is_none()",
            f"    assert {P}.sqlite_get_devices_batch("
            "cfg.clone(), [\"missing\","
            " \"222@s.whatsapp.net\"])?.len() == 1",
            f"    {P}.sqlite_delete_devices("
            "cfg.clone(), \"222@s.whatsapp.net\")?",
            f"    assert {P}.sqlite_get_devices("
            "cfg, \"222@s.whatsapp.net\")?.is_none()",
        ]
    elif case == 3:
        lines += [
            f"    {P}.sqlite_store_sent_message("
            "cfg.clone(), \"c\", \"m1\", [1], 100)?",
            f"    {P}.sqlite_store_scheduled_sent_message("
            "cfg.clone(), \"c\", \"m2\", [2], 500, 100)?",
            f"    assert {P}."
            "sqlite_delete_expired_sent_messages("
            "cfg.clone(), 150)? == 1",
            f"    match {P}.sqlite_take_sent_message("
            "cfg.clone(), \"c\", \"m2\")? {",
            "        Option.Some(value) =>"
            " assert value == [2],",
            "        Option.None => assert false,",
            "    }",
            f"    assert {P}.sqlite_take_sent_message("
            "cfg.clone(), \"c\", \"m2\")?.is_none()",
            f"    {P}.sqlite_store_pending_inbound_batch("
            "cfg.clone(), [(\"c\", \"s\", \"i1\", [3]),"
            " (\"c\", \"s\", \"i2\", [4])], 100)?",
            f"    match {P}.sqlite_get_pending_inbound("
            "cfg.clone(), \"c\", \"s\", \"i1\")? {",
            "        Option.Some(value) =>"
            " assert value == [3],",
            "        Option.None => assert false,",
            "    }",
            f"    {P}.sqlite_delete_pending_inbound_batch("
            "cfg.clone(), [(\"c\", \"s\", \"i1\")])?",
            f"    assert {P}."
            "sqlite_delete_expired_pending_inbound("
            "cfg.clone(), 150)? == 1",
            f"    assert {P}.sqlite_get_pending_inbound("
            "cfg, \"c\", \"s\", \"i2\")?.is_none()",
        ]
    else:
        lines += [
            f"    {P}.sqlite_set_app_state_sync_key("
            "cfg.clone(), [1], [10])?",
            f"    {P}.sqlite_set_app_state_sync_key("
            "cfg.clone(), [2], [20])?",
            f"    match {P}."
            "sqlite_latest_app_state_sync_key_id("
            "cfg.clone())? {",
            "        Option.Some(value) =>"
            " assert value == [2],",
            "        Option.None => assert false,",
            "    }",
            f"    {P}.sqlite_set_app_state_version("
            "cfg.clone(), \"regular\", [5])?",
            f"    match {P}.sqlite_get_app_state_version("
            "cfg.clone(), \"regular\")? {",
            "        Option.Some(value) =>"
            " assert value == [5],",
            "        Option.None => assert false,",
            "    }",
            f"    {P}.sqlite_put_mutation_macs("
            "cfg.clone(), \"regular\", 7,"
            " [([1], [11]), ([2], [22])])?",
            f"    let macs = {P}.sqlite_get_mutation_macs("
            "cfg.clone(), \"regular\", [[2], [9], [1]])?",
            "    assert macs.len() == 2",
            "    assert macs[0].1 == [22]",
            f"    {P}.sqlite_delete_mutation_macs("
            "cfg.clone(), \"regular\", [[1]])?",
            f"    assert {P}.sqlite_get_mutation_mac("
            "cfg.clone(), \"regular\", [1])?.is_none()",
            f"    {P}.sqlite_clear_mutation_macs("
            "cfg.clone(), \"regular\")?",
            f"    assert {P}.sqlite_get_mutation_mac("
            "cfg.clone(), \"regular\", [2])?.is_none()",
            f"    {P}.sqlite_delete_app_state_version("
            "cfg.clone(), \"regular\")?",
            f"    assert {P}.sqlite_get_app_state_version("
            "cfg.clone(), \"regular\")?.is_none()",
            f"    assert {P}."
            "sqlite_load_link_preview_settings("
            "cfg.clone())?.is_none()",
            "    let refused = try {",
            f"        {P}.sqlite_store_business_directory("
            "cfg.clone(), [1])?",
            "        false",
            "    } catch {",
            f"        e => {P}.StoreError.code(e) "
            "== \"Database\"",
            "    }",
            "    assert refused",
            f"    {P}.sqlite_ensure_device_row(cfg.clone())?",
            f"    {P}.sqlite_save_link_preview_settings("
            f"cfg.clone(), {P}.StoredLinkPreviewSettings {{"
            " disabled: Option.Some(true),"
            " disabled_at_ms: 42, flags: 9,"
            " flags_at_ms: 43 })?",
            f"    match {P}."
            "sqlite_load_link_preview_settings("
            "cfg.clone())? {",
            "        Option.Some(value) => {",
            "            assert value.disabled"
            " == Option.Some(true)",
            "            assert value.flags == 9",
            "        },",
            "        Option.None => assert false,",
            "    }",
            f"    {P}.sqlite_store_business_directory("
            "cfg.clone(), [1, 2])?",
            f"    assert {P}."
            "sqlite_replace_business_directory_if_match("
            "cfg.clone(), [9], [3])? == false",
            f"    assert {P}."
            "sqlite_replace_business_directory_if_match("
            "cfg.clone(), [1, 2], [3])?",
            f"    match {P}.sqlite_read_business_directory("
            "cfg)? {",
            "        Option.Some(value) =>"
            " assert value == [3],",
            "        Option.None => assert false,",
            "    }",
        ]
    lines.append("}")
    return lines


def gen_10w(fx, check):
    kind, case = check["kind"], check["case"]
    if kind == "10w.live":
        return live(case)
    if kind == "invariant.10w.devices_json":
        return [
            f"assert {P}.sqlite_devices_json(["
            f"{P}.device_info_new(0, Option.None), "
            f"{P}.device_info_new(3, Option.Some(9))"
            ".with_hosting(true)]) == "
            '"' + fx['devices_json'].replace('"', '\\"') + '"',
        ]
    raise AssertionError(kind)
