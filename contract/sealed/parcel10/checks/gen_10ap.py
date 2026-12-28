#!/usr/bin/env python3
"""Harness generation for parcel 10 slice 10ap checks.

Imported by run_checks.py; kinds are prefixed `10ap.`.
Fixture data is fixtures/queue_post_auth.json. The
fx_ap_* helpers come from the run_checks prelude: a
fake peer over a real socket and Noise session
driving persistent queues, PDO answers and the
post-auth driver on the single-owner WaClient. No
real account or endpoint.
"""

from __future__ import annotations

P = "parcel10_core"


def q(s) -> str:
    return '"' + str(s).replace("\\", "\\\\").replace(
        '"', '\\"').replace("$", "\\$") + '"'


def body(case, fx):
    entry = fx["cases"][case]
    mode = entry["mode"]
    if mode == "queue-codec":
        return [
            f"let retry = {P}.dm_retry_enqueue("
            f"{P}.dm_retry_queue_new(), {P}.DmPendingReply {{",
            "    chat: fx_am_jid(FX_AN_CHAT),",
            '    reply_id: "WV-9", padded: [1, 2, 3],',
            "    recipient_devices: [fx_am_jid(FX_AN_PEER)],",
            "    own_devices: [fx_am_jid(FX_AO_OWN5)],",
            "    attempts: 2, last_sent_ms: 12345, })",
            f"let decoded = {P}.wa_retry_queue_decode("
            f"{P}.wa_retry_queue_encode(retry))?",
            "assert decoded.pending.len() == 1",
            'assert decoded.pending[0].reply_id == "WV-9"',
            "assert decoded.pending[0].attempts == 2",
            "assert decoded.pending[0].padded == [1, 2, 3]",
            f"let (pdo, queued) = {P}.pdo_request_placeholder("
            f"{P}.pdo_queue_new(), fx_am_jid(FX_AN_PRIMARY),"
            ' fx_am_jid(FX_AN_CHAT), "BAD1")',
            "assert queued",
            f"let (decoded_pdo, sent_keys) = {P}.wa_pdo_queue_decode("
            f'{P}.wa_pdo_queue_encode(pdo, ["fetch-key"]))?',
            "assert decoded_pdo.ops.len() == 1",
            "assert decoded_pdo.requested.len() == 1",
            'assert sent_keys == ["fetch-key"]',
            "let corrupt = try {",
            f"    let _bad = {P}.wa_retry_queue_decode([9, 1, 2])?",
            '    "ok"',
            '} catch { _ => "store-error" }',
            'assert corrupt == "store-error"',
            "let truncated = try {",
            f"    let _bad = {P}.wa_pdo_queue_decode([1, 5])?",
            '    "ok"',
            '} catch { _ => "store-error" }',
            'assert truncated == "store-error"',
        ]
    if mode == "queue-store":
        return [
            "provide { std.sys.Host } {",
            '    let dir = std.r#test.TempDir.with_prefix("p10ap-store")?',
            "    defer std.r#test.TempDir.close_quiet(move dir)",
            f'    let config = {P}.sqlite_config_default("${{dir.path()}}/store.db")',
            f"    assert {P}.wa_queue_store_load(config.clone())?.is_none()",
            f"    let retry = {P}.dm_retry_enqueue("
            f"{P}.dm_retry_queue_new(), {P}.DmPendingReply {{",
            "        chat: fx_am_jid(FX_AN_CHAT),",
            '        reply_id: "WV-1", padded: [7],',
            "        recipient_devices: [fx_am_jid(FX_AN_PEER)],",
            "        own_devices: [], attempts: 1,",
            "        last_sent_ms: 1000, })",
            f"    {P}.wa_queue_store_save(config.clone(), retry,"
            f" {P}.pdo_queue_new(), [])?",
            f"    let loaded = {P}.wa_queue_store_load(config.clone())?",
            "    match loaded {",
            "        Option.Some(found) =>",
            "            assert found.0.pending.len() == 1,",
            "        Option.None => assert false,",
            "    }",
            f'    let (cleared, was) = {P}.dm_retry_receipt(retry, "WV-1")',
            "    assert was",
            f"    {P}.wa_queue_store_save(config.clone(), cleared,"
            f" {P}.pdo_queue_new(), [])?",
            f"    let reloaded = {P}.wa_queue_store_load(config)?",
            "    match reloaded {",
            "        Option.Some(found) =>",
            "            assert found.0.pending.is_empty(),",
            "        Option.None => assert false,",
            "    }",
            "}",
        ]
    if mode == "driver-nodes":
        return [
            f'let upload = {P}.upload_prekeys_node("WV-upload",'
            " fx_ap_upload_request())",
            f"let rendered = {P}.stanza_render(upload)",
            'assert rendered.contains("xmlns=\\"encrypt\\"")',
            'assert rendered.contains("type=\\"set\\"")',
            'assert rendered.contains("<registration>")',
            'assert rendered.contains("<skey>")',
            f"assert {P}.post_auth_background_queries() =="
            ' ["props", "blocklist", "privacy", "digest",'
            ' "own_device_list", "tc_token_prune"]',
            f'let props = {P}.post_auth_background_node("props",'
            ' "WV-bg-props", Option.None, Option.None,'
            " Option.None)",
            "match props {",
            f"    Option.Some(node) => assert {P}.stanza_render(node)"
            '.contains("xmlns=\\"abt\\""),',
            "    Option.None => assert false,",
            "}",
            f'let sync = {P}.post_auth_initial_sync_node("WV-initial-sync",'
            f" {P}.post_auth_critical_collections())",
            f"let sync_rendered = {P}.stanza_render(sync)",
            'assert sync_rendered.contains("xmlns=\\"w:sync:app:state\\"")',
            'assert sync_rendered.contains("critical_block")',
            'assert sync_rendered.contains("critical_unblock_low")',
            'assert sync_rendered.contains("return_snapshot=\\"true\\"")',
        ]
    lines = [
        "provide { std.sys.Host, std.tasks.PoolTasks } {",
        f"    let outcome = fx_ap_run({q(mode)})?",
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


def gen_10ap(fx, check):
    if check["kind"] != "10ap.body":
        raise AssertionError(check["kind"])
    return body(check["case"], fx)
