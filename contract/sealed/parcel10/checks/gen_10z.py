#!/usr/bin/env python3
"""Harness generation for parcel 10 slice 10z checks.

Imported by run_checks.py; kinds are prefixed `10z.`.
Fixture data is fixtures/sqlite_down.json.
"""

from __future__ import annotations

P = "parcel10_core"

HEAD = [
    "provide { std.sys.Host } {",
    "    let dir = std.r#test.TempDir.with_prefix(\"p10z\")?",
    "    defer std.r#test.TempDir.close_quiet(move dir)",
    "    let path = \"${dir.path()}/store.db\"",
    f"    let cfg = {P}.sqlite_config_default(path.clone())",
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


def live(case: int) -> list[str]:
    lines = list(HEAD)
    if case == 0:
        lines += [
            f"    assert {P}.sqlite_revert_last_migration("
            "cfg.clone())?.is_none()",
            f"    assert {P}.sqlite_run_pending_migrations("
            "cfg.clone())? == 42",
            f"    assert {P}.sqlite_revert_last_migration("
            "cfg.clone())? == Option.Some(\"20261220000000\")",
            f"    assert {P}.sqlite_applied_migrations("
            "cfg.clone())?.len() == 41",
            f"    assert !{P}.sqlite_revert_migration("
            "cfg.clone(), \"20261220000000\")?",
            "    let unknown = try {",
            f"        let _ = {P}.sqlite_revert_migration("
            "cfg.clone(), \"20990101000000\")?",
            "        false",
            "    } catch {",
            f"        e => {P}.StoreError.code(e)"
            " == \"Migration\"",
            "    }",
            "    assert unknown",
            f"    assert {P}.sqlite_revert_down_to("
            "cfg.clone(), \"20261205000000\")? == 4",
            f"    assert {P}.sqlite_revert_down_to("
            "cfg.clone(), \"20261205000000\")? == 0",
            f"    assert {P}.sqlite_run_pending_migrations("
            "cfg.clone())? == 5",
            f"    assert {P}.sqlite_applied_migrations(cfg)?"
            ".len() == 42",
        ]
    elif case == 1:
        lines += [
            f"    assert {P}.sqlite_run_pending_migrations("
            "cfg.clone())? == 42",
            f"    assert {P}.sqlite_revert_down_to("
            "cfg.clone(), \"\")? == 42",
            f"    assert {P}.sqlite_applied_migrations("
            "cfg.clone())?.is_empty()",
            f"    assert {P}.sqlite_revert_last_migration("
            "cfg.clone())?.is_none()",
            f"    assert {P}.sqlite_revert_down_to("
            "cfg.clone(), \"\")? == 0",
            f"    assert {P}.sqlite_run_pending_migrations("
            "cfg)? == 42",
        ]
    elif case == 2:
        lines += [
            f"    {P}.sqlite_ensure_device_row(cfg.clone())?",
        ]
        lines += raw(
            "UPDATE device SET mobile_session_binding = X'00'")
        lines += [
            "    let refused = try {",
            f"        let _ = {P}.sqlite_revert_down_to("
            "cfg.clone(), \"20260929000000\")?",
            "        false",
            "    } catch {",
            f"        e => {P}.StoreError.code(e)"
            " == \"Migration\"",
            "    }",
            "    assert refused",
            f"    assert {P}.sqlite_applied_migrations("
            "cfg.clone())?[0] == \"20261105000000\"",
        ]
        lines += raw(
            "UPDATE device SET mobile_session_binding = NULL")
        lines += [
            f"    assert {P}.sqlite_revert_down_to("
            "cfg.clone(), \"20260929000000\")? == 1",
            f"    assert {P}.sqlite_applied_migrations(cfg)?[0]"
            " == \"20260929000000\"",
        ]
    elif case == 3:
        lines += [
            f"    assert {P}.sqlite_run_pending_migrations("
            "cfg.clone())? == 42",
        ]
        lines += raw(
            "INSERT INTO __diesel_schema_migrations "
            "(version) VALUES ('20990101000000')")
        lines += [
            "    let refused = try {",
            f"        let _ = {P}.sqlite_revert_down_to("
            "cfg.clone(), \"\")?",
            "        false",
            "    } catch {",
            f"        e => {P}.StoreError.code(e)"
            " == \"Migration\"",
            "    }",
            "    assert refused",
            f"    assert {P}.sqlite_applied_migrations("
            "cfg.clone())?.len() == 43",
        ]
        lines += raw(
            "DELETE FROM __diesel_schema_migrations "
            "WHERE version = '20990101000000'")
        lines += [
            f"    assert {P}.sqlite_revert_last_migration("
            "cfg)? == Option.Some(\"20261220000000\")",
        ]
    elif case == 4:
        lines += [
            f"    {P}.sqlite_ensure_device_row(cfg.clone())?",
            f"    assert {P}.sqlite_get_wasa_root("
            "cfg.clone(), \"1@bot\")?.is_none()",
            f"    {P}.sqlite_put_wasa_root(cfg.clone(),",
            f"        {P}.SqliteWasaRootRow {{",
            "            bot_jid: \"1@bot\",",
            "            root_id: Option.Some(\"root-1\"),",
            "            sender_jid: Option.Some("
            "\"2@s.whatsapp.net\"),",
            "            epoch: Option.Some(3),",
            "            live_ts: Option.Some(100),",
            "            root_history: "
            "\"{\\\"known\\\":{},\\\"retired\\\":[]}\",",
            "        })?",
            f"    match {P}.sqlite_get_wasa_root("
            "cfg.clone(), \"1@bot\")? {",
            "        Option.Some(found) => {",
            "            assert found.root_id"
            " == Option.Some(\"root-1\")",
            "            assert found.epoch == Option.Some(3)",
            "            assert found.live_ts"
            " == Option.Some(100)",
            "        },",
            "        Option.None => assert false,",
            "    }",
        ]
        lines += raw(
            "UPDATE wasa_active_roots SET sender_jid = NULL")
        lines += [
            "    let partial = try {",
            f"        let _ = {P}.sqlite_get_wasa_root("
            "cfg.clone(), \"1@bot\")?",
            "        false",
            "    } catch {",
            f"        e => {P}.StoreError.code(e)"
            " == \"Serialization\"",
            "    }",
            "    assert partial",
            f"    {P}.sqlite_delete_wasa_root("
            "cfg.clone(), \"1@bot\")?",
            f"    assert {P}.sqlite_get_wasa_root(cfg, "
            "\"1@bot\")?.is_none()",
        ]
    else:
        lines += [
            f"    assert !{P}.sqlite_chat_label_entries_exist("
            "cfg.clone())?",
            f"    assert {P}.sqlite_chat_label_entries("
            "cfg.clone())?.is_empty()",
            f"    assert !{P}.sqlite_clear_chat_labels("
            "cfg.clone())?",
            f"    {P}.sqlite_put_chat_label(cfg.clone(),",
            f"        {P}.SqliteChatLabelEntry {{",
            "            label_id: \"10\",",
            "            chat_jid: \"\",",
            "            name: Option.Some(\"Customers\"),",
            "            color: Option.Some(2),",
            "            predefined_id: Option.None,",
            "            order_index: Option.Some(7),",
            "            is_active: Option.Some(true),",
            "            list_type: Option.Some(5),",
            "            is_immutable: Option.Some(false),",
            "            mute_end_time_ms: Option.None,",
            "            action_timestamp_ms: Option.Some(1000),",
            "        })?",
            f"    {P}.sqlite_put_chat_label_membership("
            "cfg.clone(), \"10\", \"2@s.whatsapp.net\", "
            "Option.Some(1001))?",
            f"    let entries = {P}.sqlite_chat_label_entries("
            "cfg.clone())?",
            "    assert entries.len() == 2",
            "    assert entries[0].name"
            " == Option.Some(\"Customers\")",
            "    assert entries[0].order_index"
            " == Option.Some(7)",
            "    assert entries[0].is_active"
            " == Option.Some(true)",
            "    assert entries[1].name.is_none()",
            f"    {P}.sqlite_put_chat_label(cfg.clone(),",
            f"        {P}.SqliteChatLabelEntry {{",
            "            label_id: \"10\",",
            "            chat_jid: \"\",",
            "            name: Option.Some(\"Clients\"),",
            "            color: Option.None,",
            "            predefined_id: Option.None,",
            "            order_index: Option.None,",
            "            is_active: Option.None,",
            "            list_type: Option.Some(5),",
            "            is_immutable: Option.None,",
            "            mute_end_time_ms: Option.None,",
            "            action_timestamp_ms: Option.Some(1002),",
            "        })?",
            f"    let updated = {P}.sqlite_chat_label_entries("
            "cfg.clone())?",
            "    assert updated[0].name"
            " == Option.Some(\"Clients\")",
            "    assert updated[0].order_index"
            " == Option.Some(7)",
            "    assert updated[0].color.is_none()",
            f"    {P}.sqlite_set_app_state_version("
            "cfg.clone(), \"regular\", [1, 2, 3])?",
            f"    {P}.sqlite_set_label_projection("
            "cfg.clone(), \"regular\", Option.Some(12), "
            "Option.Some(1))?",
            f"    assert {P}.sqlite_get_label_projection("
            "cfg.clone(), \"regular\")? == Option.Some("
            "(Option.Some(12), Option.Some(1)))",
            f"    {P}.sqlite_delete_label_projection("
            "cfg.clone(), \"regular\")?",
            f"    assert {P}.sqlite_chat_label_entries("
            "cfg.clone())?.is_empty()",
            f"    assert {P}.sqlite_get_label_projection("
            "cfg, \"regular\")? == Option.Some("
            "(Option.None, Option.None))",
        ]
    lines.append("}")
    return lines


def gen_10z(fx, check):
    kind, case = check["kind"], check["case"]
    if kind == "10z.down_bodies":
        return [
            f"let bodies = {P}.sqlite_migration_down_statements()",
            f"assert bodies.len() == {len(fx['counts'])}",
            f"assert bodies[{case}].len() "
            f"== {fx['counts'][case]}",
        ]
    if kind == "10z.down_statement":
        c = fx["statements"][case]
        return [
            f"let bodies = {P}.sqlite_migration_down_statements()",
            f"assert bodies[{c['migration']}][{c['index']}] "
            f"== {q(c['sql'])}",
        ]
    if kind == "10z.down_exec":
        c = fx["exec"][case]
        lines = [
            f"let expanded = {P}.sqlite_down_exec_statements("
            f"{q(c['input'])})",
            f"assert expanded.len() == {len(c['output'])}",
        ]
        for i, stmt in enumerate(c["output"]):
            lines.append(
                f"assert expanded[{i}] == {q(stmt)}")
        return lines
    if kind == "10z.label_ddl":
        return [
            f"assert {P}.SQLITE_CHAT_LABEL_ENTRIES_DDL "
            f"== {q(fx['label_ddl'])}",
        ]
    if kind == "10z.live":
        return live(case)
    if kind == "invariant.10z.down_align_registry":
        return [
            f"let registry = {P}.sqlite_migrations()",
            f"let bodies = {P}.sqlite_migration_down_statements()",
            "assert bodies.len() == registry.len()",
            "let total: u64 = 0",
            "for body in bodies {",
            "    assert !body.is_empty()",
            "    total = total + body.len()",
            "}",
            f"assert total == {fx['total_statements']}",
        ]
    raise AssertionError(kind)
