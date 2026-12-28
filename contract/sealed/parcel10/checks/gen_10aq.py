#!/usr/bin/env python3
"""Harness generation for parcel 10 slice 10aq checks.

Imported by run_checks.py; kinds are prefixed `10aq.`.
Fixture data is fixtures/prekey_signal_retry.json.
The fx_aq_* helpers come from the run_checks prelude:
a fake peer over a real socket and Noise session
driving prekey upload, signed rotation, durable
Signal restart and retry receipts. No real account
or endpoint.
"""

from __future__ import annotations

P = "parcel10_core"


def q(s) -> str:
    return '"' + str(s).replace("\\", "\\\\").replace(
        '"', '\\"').replace("$", "\\$") + '"'


def body(case, fx):
    entry = fx["cases"][case]
    mode = entry["mode"]
    if mode == "batch-actions":
        return [
            f"assert {P}.prekey_batch_size(0) == 1",
            f"assert {P}.prekey_batch_size(812) == 812",
            f"assert {P}.prekey_batch_size(5000) == 812",
            f"assert {P}.PreKeyUploadAction.code("
            f"{P}.prekey_upload_action(false, Option.None))"
            ' == "Confirmed"',
            f"assert {P}.PreKeyUploadAction.code("
            f'{P}.prekey_upload_action(false, Option.Some("500")))'
            ' == "Abandon"',
            f"assert {P}.PreKeyUploadAction.code("
            f'{P}.prekey_upload_action(true, Option.Some("406")))'
            ' == "RotationRefused"',
            f"assert {P}.PreKeyUploadAction.code("
            f'{P}.prekey_upload_action(true, Option.Some("409")))'
            ' == "RotationRefused"',
            f"assert {P}.PreKeyUploadAction.code("
            f'{P}.prekey_upload_action(true, Option.Some("503")))'
            ' == "RotationDeferred"',
            f"assert {P}.encrypt_count_forces_upload(811)",
            f"assert !{P}.encrypt_count_forces_upload(812)",
        ]
    if mode == "rotation-decisions":
        return [
            "let device = fx_an_device(true)?",
            "device.server_has_prekeys = true",
            "device.last_signed_pre_key_rotation_ms = 1000",
            f"assert !{P}.signed_rotation_due(device.clone(),"
            f" 1000 + {P}.SIGNED_PREKEY_ROTATION_MS - 1)",
            f"assert {P}.signed_rotation_due(device.clone(),"
            f" 1000 + {P}.SIGNED_PREKEY_ROTATION_MS)",
            "device.last_signed_pre_key_rotation_ms = 0",
            f"assert {P}.signed_rotation_due(device.clone(), 5000)",
            "device.server_has_prekeys = false",
            f"assert !{P}.signed_rotation_due(device.clone(), 5000)",
            f"let retained: Vec<(u64, {P}.CurveKeyPair)> = []",
            "for id in 1..6 {",
            "    retained.push((id, fx_wa_kp(id.to_u8())))",
            "}",
            f"let pruned = {P}.signed_retention_prune(retained)",
            "assert pruned.0.len() == 3",
            "assert pruned.1 == [4, 5]",
        ]
    if mode == "encrypt-digest-parse":
        return [
            f'let note = {P}.stanza_node("notification", [',
            '    fx_aj_attr("type", "encrypt"),',
            '    fx_aj_attr("id", "n1"),',
            f'], [{P}.stanza_bytes_node("count", [],'
            f' {P}.bytes_of_str("7"))])',
            f"assert {P}.encrypt_notification_count(note)"
            " == Option.Some(7)",
            f'let other = {P}.stanza_node("notification", [',
            '    fx_aj_attr("type", "devices"), ], [])',
            f"assert {P}.encrypt_notification_count(other).is_none()",
            f'let digest = {P}.stanza_node("iq", [',
            '    fx_aj_attr("type", "result"),',
            f'], [{P}.stanza_bytes_node("digest", [],'
            " [1, 2, 3, 4])])",
            f"assert {P}.digest_answer_hash_len(digest)"
            " == Option.Some(4)",
        ]
    if mode == "signal-codec":
        return [
            "provide { std.sys.Host } {",
            "    let alice = fx_al_party(51, 2222, 68, 85)",
            "    defer std.sync.Shared.release_mutex(move alice)",
            "    let bob = fx_al_party(17, 1111, 102, 119)",
            "    defer std.sync.Shared.release_mutex(move bob)",
            "    let bundle = fx_al_bundle(bob.share(), 2)?",
            "    let _change = fx_al_process_bundle("
            "alice.share(), FX_AN_PEER, bundle)?",
            '    let sealed = fx_al_encrypt(alice.share(),'
            ' FX_AN_PEER, "ping")?',
            "    assert sealed.bytes.len() > 0",
            "    let record = alice.with_mutex { mut state =>",
            "        state.sessions[0].1.clone() }",
            f"    let decoded = {P}.wa_signal_session_decode("
            f"{P}.wa_signal_session_encode(record.clone()))?",
            "    assert decoded == record",
            "    let corrupt = try {",
            f"        let _bad = {P}.wa_signal_session_decode([1, 9, 9])?",
            '        "ok"',
            '    } catch { _ => "store-error" }',
            '    assert corrupt == "store-error"',
            f"    let signed = {P}.WaSignedPreKeyRecord {{",
            "        id: 9, pair: fx_wa_kp(77),",
            "        signature: fx_al_fill64(3).to_vec(),",
            "        created_ms: 1234, state: 1, }",
            f"    let signed_decoded = {P}.wa_signal_signed_decode("
            f"{P}.wa_signal_signed_encode(signed.clone()))?",
            "    assert signed_decoded.id == 9",
            "    assert signed_decoded.state == 1",
            f"    let pair = {P}.wa_signal_prekey_decode("
            f"{P}.wa_signal_prekey_encode(fx_wa_kp(78)))?",
            "    assert pair.public == fx_wa_kp(78).public",
            "}",
        ]
    if mode == "signal-store-restart":
        return [
            "provide { std.sys.Host } {",
            '    let dir = std.r#test.TempDir.with_prefix("p10aq-store")?',
            "    defer std.r#test.TempDir.close_quiet(move dir)",
            f'    let config = {P}.sqlite_config_default("${{dir.path()}}/store.db")',
            "    let alice = fx_al_party(51, 2222, 68, 85)",
            "    defer std.sync.Shared.release_mutex(move alice)",
            "    let bob = fx_al_party(17, 1111, 102, 119)",
            "    defer std.sync.Shared.release_mutex(move bob)",
            "    let bundle = fx_al_bundle(bob.share(), 2)?",
            "    let _change = fx_al_process_bundle("
            "alice.share(), FX_AN_PEER, bundle)?",
            '    let first = fx_al_encrypt(alice.share(),'
            ' FX_AN_PEER, "one")?',
            "    assert fx_al_text(fx_al_decrypt("
            'bob.share(), FX_AK_OWN, first)?) == "one"',
            "    let distribution = provide {",
            f"        {P}.SignalCipher.Real(alice.share())",
            "    } {",
            f"        {P}.signal_cipher_create_distribution("
            '"group-1")?',
            "    }",
            "    let _processed = provide {",
            f"        {P}.SignalCipher.Real(bob.share())",
            "    } {",
            f"        {P}.signal_cipher_process_distribution("
            '"group-1", distribution.clone())?',
            "    }",
            f"    {P}.wa_signal_flush(config.clone(), alice.share(),"
            " fx_al_fill64(4).to_vec(), FX_AN_MS)?",
            "    let alice2 = fx_al_party(51, 2222, 68, 85)",
            "    defer std.sync.Shared.release_mutex(move alice2)",
            f"    let restored = {P}.wa_signal_restore("
            "config.clone(), alice2.share())?",
            "    assert restored.0.is_some()",
            f"    assert {P}.signal_real_has_session("
            "alice2.share(), FX_AN_PEER)",
            '    let second = fx_al_encrypt(alice2.share(),'
            ' FX_AN_PEER, "two")?',
            "    assert fx_al_text(fx_al_decrypt("
            'bob.share(), FX_AK_OWN, second)?) == "two"',
            "    let group = provide {",
            f"        {P}.SignalCipher.Real(alice2.share())",
            "    } {",
            f"        {P}.signal_cipher_group_encrypt("
            '"group-1", fx_am_padded("group-ping"))?',
            "    }",
            "    let opened = provide {",
            f"        {P}.SignalCipher.Real(bob.share())",
            "    } {",
            f"        {P}.signal_cipher_group_decrypt("
            '"group-1", group.bytes.clone())?',
            "    }",
            '    assert opened == fx_am_padded("group-ping")',
            "    let mallory = fx_al_party(99, 1111, 102, 119)",
            "    defer std.sync.Shared.release_mutex(move mallory)",
            "    let bad_bundle = fx_al_bundle(mallory.share(), 2)?",
            "    let refused = try {",
            "        let _change2 = fx_al_process_bundle("
            "alice2.share(), FX_AN_PEER, bad_bundle)?",
            '        "ok"',
            '    } catch { _ => "refused" }',
            '    assert refused == "refused"',
            "}",
        ]
    if mode == "consumed-prekey":
        return [
            "provide { std.sys.Host } {",
            '    let dir = std.r#test.TempDir.with_prefix("p10aq-consumed")?',
            "    defer std.r#test.TempDir.close_quiet(move dir)",
            f'    let config = {P}.sqlite_config_default("${{dir.path()}}/store.db")',
            "    let bot = fx_al_party(51, 2222, 68, 85)",
            "    defer std.sync.Shared.release_mutex(move bot)",
            "    let peer = fx_al_party(17, 1111, 102, 119)",
            "    defer std.sync.Shared.release_mutex(move peer)",
            f"    {P}.wa_signal_flush(config.clone(), bot.share(),"
            " fx_al_fill64(4).to_vec(), FX_AN_MS)?",
            f"    assert {P}.sqlite_load_all_prekeys(config.clone())?"
            ".len() == 1",
            "    let bundle = fx_al_bundle(bot.share(), 4)?",
            "    let _change = fx_al_process_bundle("
            "peer.share(), FX_AK_OWN, bundle)?",
            '    let sealed = fx_al_encrypt(peer.share(),'
            ' FX_AK_OWN, "ping")?',
            "    let opened = fx_al_decrypt("
            "bot.share(), FX_AN_PEER, sealed)?",
            '    assert fx_al_text(opened) == "ping"',
            "    assert opened.consumed_prekey_id == Option.Some(9)",
            f"    assert {P}.signal_real_one_time_count(bot.share()) == 0",
            f'    let bad = {P}.sqlite_config_default("${{dir.path()}}/store.db/missing.db")',
            "    let failed = try {",
            f"        {P}.wa_signal_flush(bad, bot.share(),"
            " fx_al_fill64(4).to_vec(), FX_AN_MS)?",
            '        "ok"',
            '    } catch { _ => "store-error" }',
            '    assert failed == "store-error"',
            f"    assert {P}.sqlite_load_all_prekeys(config.clone())?"
            ".len() == 1",
            f'    assert {P}.sqlite_list_batch(config.clone(), "sessions")?'
            ".is_empty()",
            f"    {P}.wa_signal_flush(config.clone(), bot.share(),"
            " fx_al_fill64(4).to_vec(), FX_AN_MS)?",
            f"    assert {P}.sqlite_load_all_prekeys(config.clone())?"
            ".is_empty()",
            f'    assert {P}.sqlite_list_batch(config.clone(), "sessions")?'
            ".len() == 1",
            "    let bot2 = fx_al_party(51, 2222, 68, 85)",
            "    defer std.sync.Shared.release_mutex(move bot2)",
            f"    let _restored = {P}.wa_signal_restore("
            "config.clone(), bot2.share())?",
            f"    assert {P}.signal_real_one_time_count(bot2.share()) == 0",
            f"    assert {P}.signal_real_has_session(bot2.share(), FX_AN_PEER)",
            "}",
        ]
    if mode == "store-migration":
        return [
            "provide { std.sys.Host } {",
            '    let dir = std.r#test.TempDir.with_prefix("p10aq-migrate")?',
            "    defer std.r#test.TempDir.close_quiet(move dir)",
            f'    let config = {P}.sqlite_config_default("${{dir.path()}}/store.db")',
            "    let device = fx_an_device(true)?",
            f"    {P}.sqlite_save_device(config.clone(), device.clone())?",
            f"    {P}.wa_signal_store_migrate(config.clone())?",
            f"    let loaded = {P}.wa_signal_store_load(config.clone(),"
            " device.identity_key.public_key,"
            " device.registration_id.to_u64())?",
            "    assert loaded.is_none()",
            "    let bot = fx_al_party(51, 2222, 68, 85)",
            "    defer std.sync.Shared.release_mutex(move bot)",
            f"    {P}.wa_signal_flush(config.clone(), bot.share(),"
            " fx_al_fill64(4).to_vec(), FX_AN_MS)?",
            f"    let identity = {P}.curve_key_pair_from_secret(fx_fill32(51))",
            f"    let reloaded = {P}.wa_signal_store_load(config.clone(),"
            " identity.public, 2222)?",
            "    assert reloaded.is_some()",
            f"    let foreign_id = {P}.curve_key_pair_from_secret(fx_fill32(52))",
            f"    let foreign = {P}.wa_signal_store_load(config.clone(),"
            " foreign_id.public, 2222)?",
            "    assert foreign.is_none()",
            "}",
        ]
    if mode == "retry-gates":
        return [
            f"let store = {P}.wa_sent_store_new()",
            f"{P}.wa_sent_store_put(mut store, {P}.WaSentRecord {{",
            "    chat: fx_am_jid(FX_AN_CHAT),",
            '    id: "WV-1", padded: [1, 2], sent_ms: 1000,',
            "}, 1000)",
            f"assert {P}.wa_sent_store_get(mut store,"
            f' fx_am_jid(FX_AN_CHAT), "WV-1",'
            f" 1000 + {P}.SENT_STORE_TTL_MS).is_some()",
            f"assert {P}.wa_sent_store_get(mut store,"
            f' fx_am_jid(FX_AN_CHAT), "WV-1",'
            f" 1001 + {P}.SENT_STORE_TTL_MS).is_none()",
            'for pair in [("1", true), ("4", true),'
            ' ("5", false), ("x", false)] {',
            f'    let node = {P}.stanza_node("receipt", [',
            '        fx_aj_attr("from", FX_AN_PEER),',
            '        fx_aj_attr("id", "WV-1"),',
            '        fx_aj_attr("type", "retry"),',
            f'    ], [{P}.stanza_node("retry", [',
            '        fx_aj_attr("count", pair.0.clone()),',
            '        fx_aj_attr("id", "WV-1"),',
            "    ], [])])",
            f"    let parsed = {P}.wa_retry_receipt_parse(node)",
            "    match parsed {",
            "        Option.Some(found) =>",
            "            assert found.admitted == pair.1,",
            "        Option.None => assert false,",
            "    }",
            "}",
            "let device = fx_an_device(true)?",
            f"let first = {P}.stanza_render({P}.wa_retry_receipt_node("
            "device.clone(), fx_am_jid(FX_AN_CHAT),"
            ' "M1", 1, FX_AN_SECS))',
            'assert first.contains("type=\\"retry\\"")',
            'assert !first.contains("<identity>")',
            f"let second = {P}.stanza_render({P}.wa_retry_receipt_node("
            "device.clone(), fx_am_jid(FX_AN_CHAT),"
            ' "M1", 2, FX_AN_SECS))',
            'assert second.contains("<identity>")',
            'assert second.contains("<skey>")',
            f"let counts = {P}.wa_retry_counts_new()",
            f'assert {P}.wa_retry_counts_next(mut counts, "chat:M1")'
            " == Option.Some(1)",
            f'assert {P}.wa_retry_counts_next(mut counts, "chat:M1")'
            " == Option.Some(2)",
            f'assert {P}.wa_retry_counts_next(mut counts, "chat:M1")'
            " == Option.Some(3)",
            f'assert {P}.wa_retry_counts_next(mut counts, "chat:M1")'
            " == Option.Some(4)",
            f'assert {P}.wa_retry_counts_next(mut counts, "chat:M1")'
            ".is_none()",
            f"assert {P}.pdo_placeholder_gate("
            "Option.Some(FX_AN_SECS - 14 * 24 * 60 * 60),"
            " FX_AN_SECS, false)",
            f"assert !{P}.pdo_placeholder_gate("
            "Option.Some(FX_AN_SECS - 14 * 24 * 60 * 60 - 1),"
            " FX_AN_SECS, false)",
            f"assert {P}.pdo_placeholder_gate("
            "Option.Some(FX_AN_SECS - 24 * 60 * 60),"
            " FX_AN_SECS, true)",
            f"assert !{P}.pdo_placeholder_gate("
            "Option.Some(FX_AN_SECS - 24 * 60 * 60 - 1),"
            " FX_AN_SECS, true)",
            f"assert {P}.pdo_placeholder_gate("
            "Option.None, FX_AN_SECS, true)",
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


def gen_10aq(fx, check):
    if check["kind"] != "10aq.body":
        raise AssertionError(check["kind"])
    return body(check["case"], fx)
