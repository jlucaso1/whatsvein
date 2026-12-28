#!/usr/bin/env python3
"""Harness generation for parcel 10 slice 10ar checks.

Imported by run_checks.py; kinds are prefixed `10ar.`.
Fixture data is fixtures/durable_owner.json. Live
modes reuse the fx_aq_* fake peer: restart proves a
retry receipt for a pre-restart reply is answered
from the durable sent store, and digest-empty proves
an empty digest answer forces a fresh prekey upload.
No real account or endpoint.
"""

from __future__ import annotations

P = "parcel10_core"


def q(s) -> str:
    return '"' + str(s).replace("\\", "\\\\").replace(
        '"', '\\"').replace("$", "\\$") + '"'


def body(case, fx):
    entry = fx["cases"][case]
    mode = entry["mode"]
    if mode == "sent-codec":
        return [
            f"let store = {P}.wa_sent_store_new()",
            f"{P}.wa_sent_store_put(mut store, {P}.WaSentRecord {{",
            "    chat: fx_am_jid(FX_AN_CHAT),",
            '    id: "MSG-1", padded: [1, 2, 3, 4],',
            "    sent_ms: 1700000000000,",
            "}, 1700000000000)",
            f"let decoded = {P}.wa_sent_store_decode("
            f"{P}.wa_sent_store_encode(store.clone()))?",
            "assert decoded.records.len() == 1",
            'assert decoded.records[0].id == "MSG-1"',
            "assert decoded.records[0].padded == [1, 2, 3, 4]",
            "let corrupt = try {",
            f"    let _bad = {P}.wa_sent_store_decode([1, 9, 9])?",
            '    "ok"',
            '} catch { _ => "store-error" }',
            'assert corrupt == "store-error"',
            "let foreign = try {",
            f"    let _bad = {P}.wa_sent_store_decode([99, 0])?",
            '    "ok"',
            '} catch { _ => "store-error" }',
            'assert foreign == "store-error"',
        ]
    if mode == "sent-blocklist-restart":
        return [
            "provide { std.sys.Host } {",
            '    let dir = std.r#test.TempDir.with_prefix("p10ar-store")?',
            "    defer std.r#test.TempDir.close_quiet(move dir)",
            f'    let config = {P}.sqlite_config_default("${{dir.path()}}/store.db")',
            f"    let store = {P}.wa_sent_store_new()",
            f"    {P}.wa_sent_store_put(mut store, {P}.WaSentRecord {{",
            "        chat: fx_am_jid(FX_AN_CHAT),",
            '        id: "MSG-9",',
            f"        padded: {P}.bytes_of_str(\"padded-pong\"),",
            "        sent_ms: 1700000000000,",
            "    }, 1700000000000)",
            f"    {P}.wa_owner_store_save(config.clone(),"
            f" {P}.dm_retry_queue_new(), {P}.pdo_queue_new(),"
            " [], store.clone())?",
            f"    {P}.wa_blocklist_save(config.clone(), [",
            '        "5511000000002@s.whatsapp.net",',
            '        "5511000000003@s.whatsapp.net",',
            "    ])?",
            f"    let loaded = {P}.wa_sent_store_load(config.clone())?",
            "    match loaded {",
            "        Option.Some(found) => {",
            "            assert found.records.len() == 1",
            '            assert found.records[0].id == "MSG-9"',
            "        },",
            "        Option.None => assert false,",
            "    }",
            f"    assert {P}.wa_blocklist_load(config.clone())? == [",
            '        "5511000000002@s.whatsapp.net",',
            '        "5511000000003@s.whatsapp.net",',
            "    ]",
            f"    {P}.wa_blocklist_save(config.clone(), [",
            '        "5511000000003@s.whatsapp.net",',
            "    ])?",
            f"    assert {P}.wa_blocklist_load(config.clone())? == [",
            '        "5511000000003@s.whatsapp.net",',
            "    ]",
            f"    {P}.wa_blocklist_save(config.clone(), [])?",
            f"    assert {P}.wa_blocklist_load(config)?.is_empty()",
            "}",
        ]
    if mode == "atomic-rollback":
        return [
            "provide { std.sys.Host } {",
            '    let dir = std.r#test.TempDir.with_prefix("p10ar-atomic")?',
            "    defer std.r#test.TempDir.close_quiet(move dir)",
            f'    let config = {P}.sqlite_config_default("${{dir.path()}}/store.db")',
            f"    {P}.wa_blocklist_save(config.clone(), [",
            '        "5511000000002@s.whatsapp.net",',
            "    ])?",
            "    let failed = try {",
            f"        {P}.sqlite_write_statements(config.clone(), [",
            '            ("DELETE FROM blocklist WHERE device_id = ?",',
            "                [[bsqlite.OwnedVal.Int(config.device_id)]]),",
            '            ("INSERT INTO no_such_table (x) VALUES (?)",',
            "                [[bsqlite.OwnedVal.Int(1)]]),",
            "        ])?",
            '        "ok"',
            '    } catch { _ => "store-error" }',
            '    assert failed == "store-error"',
            f"    assert {P}.wa_blocklist_load(config)? == [",
            '        "5511000000002@s.whatsapp.net",',
            "    ]",
            "}",
        ]
    lines = [
        "provide { std.sys.Host, std.tasks.PoolTasks } {",
        f"    let outcome = fx_aq_run({q(mode)})?",
    ]
    for marker in entry["server_contains"]:
        lines.append(
            f"    assert outcome.0.contains({q(marker)})")
    for marker in entry["server_excludes"]:
        lines.append(
            f"    assert !outcome.0.contains({q(marker)})")
    for marker in entry["client_contains"]:
        lines.append(
            f"    assert outcome.1.contains({q(marker)})")
    lines.append("}")
    return lines


def gen_10ar(fx, check):
    if check["kind"] != "10ar.body":
        raise AssertionError(check["kind"])
    return body(check["case"], fx)
