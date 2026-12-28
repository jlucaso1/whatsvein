#!/usr/bin/env python3
"""Harness generation for parcel 10 slice 10am checks.

Imported by run_checks.py; kinds are prefixed `10am.`.
Fixture data is fixtures/dm_fanout.json. The fx_am_*
helpers come from the run_checks prelude: real Signal
parties, fanout participant extraction, and an
in-process WebSocket + Noise responder driving ping to
a two-device pong. No real account or endpoint.
"""

from __future__ import annotations

P = "parcel10_core"
PEER = "5511999999999:2@s.whatsapp.net"
PEER3 = "5511999999999:3@s.whatsapp.net"
OWN = "5511000000000:4@s.whatsapp.net"
OWN5 = "5511000000000:5@s.whatsapp.net"
CHAT = "5511999999999@s.whatsapp.net"


def q(s) -> str:
    return '"' + str(s).replace("\\", "\\\\").replace(
        '"', '\\"').replace("$", "\\$") + '"'


def host(lines):
    return (["provide { std.sys.Host } {"] +
            ["    " + line for line in lines] + ["}"])


def parties():
    return [
        "let bot = fx_al_party(51, 2222, 68, 85)",
        "defer std.sync.Shared.release_mutex(move bot)",
        "let peer2 = fx_al_party(17, 1111, 102, 119)",
        "defer std.sync.Shared.release_mutex(move peer2)",
        "let peer3 = fx_al_party(34, 3333, 136, 153)",
        "defer std.sync.Shared.release_mutex(move peer3)",
    ]


def outbound(fail=0):
    return [
        f"let outbound = {P}.dm_outbound_memory({fail})",
        "defer std.sync.Shared.release_mutex("
        "move outbound)",
    ]


def body(case, fx):
    if case == 0:
        return host(parties() + [
            f"let _change = fx_al_process_bundle("
            f"peer2.share(), fx_am_addr({q(OWN)}), "
            "fx_al_bundle(bot.share(), 4)?)?",
            f"let ping = fx_al_encrypt(peer2.share(), "
            f"fx_am_addr({q(OWN)}), \"ping\")?",
            f"let _opened = fx_al_decrypt(bot.share(), "
            f"fx_am_addr({q(PEER)}), ping.clone())?",
        ] + outbound() + [
            "let report = provide {",
            f"    {P}.SignalCipher.Real(bot.share()),",
            f"    {P}.DmOutbound.Memory(outbound.share()),",
            "} {",
            f"    {P}.dm_fanout_send(",
            f"        fx_am_jid({q(CHAT)}), \"R1\", fx_am_padded(\"pong\"),",
            f"        [{P}.dm_fanout_target(fx_am_jid({q(PEER)})),",
            f"         {P}.dm_fanout_target_with_bundle(",
            f"             fx_am_jid({q(PEER3)}),",
            "             fx_al_bundle(peer3.share(), 3)?)],",
            f"        [], fx_am_jid({q(OWN)}), Option.None)",
            "}",
        ] + [
            f"assert report.code() == {q(fx['fanout_sent_code'])}",
            f"let nodes = {P}.dm_outbound_nodes(outbound)",
            "assert nodes.len() == 1",
            "let encs = fx_am_encs(nodes[0].clone())",
            "assert encs.len() == 2",
            f"let for2 = fx_am_enc_for(encs.clone(), {q(PEER)})",
            "assert for2.0 == \"msg\"",
            f"assert fx_am_decrypt_text(peer2.share(), "
            f"fx_am_addr({q(OWN)}), for2.0.clone(), "
            "for2.1.clone())? == \"pong\"",
            f"let for3 = fx_am_enc_for(encs.clone(), {q(PEER3)})",
            "assert for3.0 == \"pkmsg\"",
            f"assert fx_am_decrypt_text(peer3.share(), "
            f"fx_am_addr({q(OWN)}), for3.0.clone(), "
            "for3.1.clone())? == \"pong\"",
        ])
    if case == 1:
        return host(parties() + [
            "let own5 = fx_al_party(68, 4444, 85, 102)",
            "defer std.sync.Shared.release_mutex(move own5)",
        ] + outbound() + [
            "let report = provide {",
            f"    {P}.SignalCipher.Real(bot.share()),",
            f"    {P}.DmOutbound.Memory(outbound.share()),",
            "} {",
            f"    {P}.dm_fanout_send(",
            f"        fx_am_jid({q(CHAT)}), \"R2\", "
            "fx_am_padded(\"pong\"),",
            f"        [{P}.dm_fanout_target_with_bundle(",
            f"             fx_am_jid({q(PEER)}),",
            "             fx_al_bundle(peer2.share(), 2)?),",
            f"         {P}.dm_fanout_target(fx_am_jid({q(PEER)})),",
            f"         {P}.dm_fanout_target(fx_am_jid({q(PEER3)}))],",
            f"        [{P}.dm_fanout_target_with_bundle(",
            f"             fx_am_jid({q(OWN5)}),",
            "             fx_al_bundle(own5.share(), 5)?),",
            f"         {P}.dm_fanout_target(fx_am_jid({q(OWN)}))],",
            f"        fx_am_jid({q(OWN)}), Option.None)",
            "}",
            f"assert report.code() == {q(fx['fanout_partial_code'])}",
            f"let nodes = {P}.dm_outbound_nodes(outbound)",
            "let encs = fx_am_encs(nodes[0].clone())",
            "assert encs.len() == 2",
            f"let for5 = fx_am_enc_for(encs.clone(), {q(OWN5)})",
            f"assert fx_am_decrypt_text(own5.share(), "
            f"fx_am_addr({q(OWN)}), for5.0.clone(), "
            "for5.1.clone())? == \"pong\"",
        ])
    if case == 2:
        return host(parties() + outbound() + [
            "let report = provide {",
            f"    {P}.SignalCipher.Real(bot.share()),",
            f"    {P}.DmOutbound.Memory(outbound.share()),",
            "} {",
            f"    {P}.dm_fanout_send(fx_am_jid({q(CHAT)}), "
            "\"R3\", fx_am_padded(\"pong\"), [], [], "
            f"fx_am_jid({q(OWN)}), Option.None)",
            "}",
            f"assert report.kind == {P}.DmFanoutKind.Unresolved",
            f"assert {P}.dm_outbound_nodes(outbound).len() == 0",
            "let unkeyed = provide {",
            f"    {P}.SignalCipher.Real(bot.share()),",
            f"    {P}.DmOutbound.Memory(outbound.share()),",
            "} {",
            f"    {P}.dm_fanout_send(fx_am_jid({q(CHAT)}), "
            "\"R4\", fx_am_padded(\"pong\"), "
            f"[{P}.dm_fanout_target(fx_am_jid({q(PEER)}))], "
            f"[], fx_am_jid({q(OWN)}), Option.None)",
            "}",
            f"assert unkeyed.kind == "
            f"{P}.DmFanoutKind.EncryptionFailed",
            f"assert {P}.dm_outbound_nodes(outbound).len() == 0",
        ])
    if case == 3:
        return [
            f"let queue = {P}.dm_retry_enqueue(",
            f"    {P}.dm_retry_queue_new(), "
            "fx_am_pending(\"R1\", 1, 1000))",
            f"assert {P}.dm_retry_pending_count(queue.clone()) == 1",
            f"let cleared = {P}.dm_retry_receipt(queue.clone(), \"R1\")",
            "assert cleared.1",
            f"assert {P}.dm_retry_pending_count(cleared.0.clone()) == 0",
            f"let unknown = {P}.dm_retry_receipt(cleared.0.clone(), \"NOPE\")",
            "assert !unknown.1",
            # Re-enqueue same id keeps one slot.
            f"let again = {P}.dm_retry_enqueue(",
            f"    {P}.dm_retry_enqueue({P}.dm_retry_queue_new(), "
            "fx_am_pending(\"R1\", 1, 1000)),",
            "    fx_am_pending(\"R1\", 2, 2000))",
            f"assert {P}.dm_retry_pending_count(again.clone()) == 1",
            "assert again.pending[0].attempts == 2",
        ]
    if case == 4:
        return host(parties() + outbound() + [
            f"let _change = provide {{ {P}.SignalCipher.Real(bot.share()) }} {{",
            f"    {P}.signal_cipher_process_bundle(",
            f"        fx_am_addr({q(PEER)}), "
            "fx_al_bundle(peer2.share(), 2)?)?",
            "}",
            f"let queue = {P}.dm_retry_enqueue(",
            f"    {P}.dm_retry_queue_new(), "
            "fx_am_pending(\"R1\", 1, 1000))",
            f"assert {P}.dm_retry_due_count(queue.clone(), 1500, 1000) == 0",
            "let flushed = provide {",
            f"    {P}.SignalCipher.Real(bot.share()),",
            f"    {P}.DmOutbound.Memory(outbound.share()),",
            "} {",
            f"    {P}.dm_retry_flush(queue.clone(), "
            f"fx_am_jid({q(OWN)}), Option.None, 2000, 1000)",
            "}",
            "assert flushed.1.len() == 1",
            "assert flushed.1[0].reply_id == \"R1\"",
            f"assert flushed.1[0].kind == {P}.DmFanoutKind.Sent",
            f"let nodes = {P}.dm_outbound_nodes(outbound)",
            "assert nodes.len() == 1",
            f"assert {P}.stanza_attr(nodes[0].clone(), \"id\") "
            "== Option.Some(\"R1\")",
            f"let window = {P}.dedup_commit(",
            f"    {P}.dedup_window_new(16),",
            f"    {P}.dedup_key(fx_am_jid({q(CHAT)}), \"R1\"))",
            f"assert {P}.dedup_seen(window.clone(),",
            f"    {P}.dedup_key(fx_am_jid({q(CHAT)}), \"R1\"))",
        ])
    if case == 5:
        return host(parties() + outbound(1) + [
            f"let _change = provide {{ {P}.SignalCipher.Real(bot.share()) }} {{",
            f"    {P}.signal_cipher_process_bundle(",
            f"        fx_am_addr({q(PEER)}), "
            "fx_al_bundle(peer2.share(), 2)?)?",
            "}",
            f"let queue = {P}.dm_retry_enqueue(",
            f"    {P}.dm_retry_queue_new(), "
            "fx_am_pending(\"R9\", 0, 0))",
            "let failed = provide {",
            f"    {P}.SignalCipher.Real(bot.share()),",
            f"    {P}.DmOutbound.Memory(outbound.share()),",
            "} {",
            f"    {P}.dm_retry_flush(queue.clone(), "
            f"fx_am_jid({q(OWN)}), Option.None, 5000, 1000)",
            "}",
            f"assert failed.1[0].kind == {P}.DmFanoutKind.SendFailed",
            f"assert {P}.dm_outbound_nodes(outbound).len() == 0",
            "let landed = provide {",
            f"    {P}.SignalCipher.Real(bot.share()),",
            f"    {P}.DmOutbound.Memory(outbound.share()),",
            "} {",
            f"    {P}.dm_retry_flush(failed.0.clone(), "
            f"fx_am_jid({q(OWN)}), Option.None, 5001, 1000)",
            "}",
            f"assert landed.1[0].kind == {P}.DmFanoutKind.Sent",
            f"assert {P}.dm_outbound_nodes(outbound).len() == 1",
        ])
    if case == 6:
        return host(parties() + outbound() + [
            f"let queue = {P}.dm_retry_enqueue(",
            f"    {P}.dm_retry_queue_new(), "
            "fx_am_pending(\"R10\", 5, 0))",
            "let dropped = provide {",
            f"    {P}.SignalCipher.Real(bot.share()),",
            f"    {P}.DmOutbound.Memory(outbound.share()),",
            "} {",
            f"    {P}.dm_retry_flush(queue.clone(), "
            f"fx_am_jid({q(OWN)}), Option.None, 9000, 1000)",
            "}",
            "assert dropped.1.len() == 0",
            "assert dropped.0.dropped_exhausted == 1",
            f"assert {P}.dm_retry_pending_count(dropped.0.clone()) == 0",
            f"assert {P}.dm_outbound_nodes(outbound).len() == 0",
        ])
    if case == 7:
        return host(parties() + [
            f"let first = {P}.pdo_observe_devices(",
            f"    {P}.pdo_queue_new(), fx_am_jid({q(CHAT)}),",
            f"    [fx_am_jid({q(PEER)})])",
            "assert first.1.len() == 1",
            f"assert first.1[0].code() == {q(fx['pdo_fetch_code'])}",
            f"let again = {P}.pdo_observe_devices(",
            f"    first.0.clone(), fx_am_jid({q(CHAT)}),",
            f"    [fx_am_jid({q(PEER)})])",
            "assert again.1.len() == 0",
            f"let grown = {P}.pdo_observe_devices(",
            f"    again.0.clone(), fx_am_jid({q(CHAT)}),",
            f"    [fx_am_jid({q(PEER)}), fx_am_jid({q(PEER3)})])",
            "assert grown.1.len() == 1",
            f"assert grown.1[0].device.render() == {q(PEER3)}",
            f"let applied = provide {{ {P}.SignalCipher.Real(bot.share()) }} {{",
            f"    {P}.pdo_apply_bundle(grown.0.clone(),",
            f"        fx_am_jid({q(PEER3)}), "
            "fx_al_bundle(peer3.share(), 3)?)",
            "}",
            "assert applied.1",
            f"let left = {P}.pdo_observe_devices(",
            f"    applied.0.clone(), fx_am_jid({q(CHAT)}),",
            f"    [fx_am_jid({q(PEER)})])",
            f"let back = {P}.pdo_observe_devices(",
            f"    left.0.clone(), fx_am_jid({q(CHAT)}),",
            f"    [fx_am_jid({q(PEER)}), fx_am_jid({q(PEER3)})])",
            "assert back.1.len() == 1",
        ])
    if case == 8:
        return host(parties() + outbound() + [
            f"let grown = {P}.pdo_observe_devices(",
            f"    {P}.pdo_queue_new(), fx_am_jid({q(CHAT)}),",
            f"    [fx_am_jid({q(PEER)}), fx_am_jid({q(PEER3)})])",
            "let flushed = provide {",
            f"    {P}.SignalCipher.Real(bot.share()),",
            f"    {P}.DmOutbound.Memory(outbound.share()),",
            "} {",
            f"    {P}.pdo_flush(grown.0.clone(), "
            f"fx_am_jid({q(OWN)}), \"PDO-\")",
            "}",
            "assert flushed.1.len() == 2",
            f"let renders = {P}.dm_outbound_renders(outbound)",
            f"assert renders[1].contains({q(fx['pdo_fetch_render'])})",
            f"let applied = provide {{ {P}.SignalCipher.Real(bot.share()) }} {{",
            f"    {P}.pdo_apply_bundle(flushed.0.clone(),",
            f"        fx_am_jid({q(PEER3)}), "
            "fx_al_bundle(peer3.share(), 3)?)",
            "}",
            "assert applied.1",
            f"assert {P}.pdo_pending_count(applied.0.clone()) == 1",
            f"assert {P}.signal_real_has_session(",
            f"    bot.share(), fx_am_addr({q(PEER3)}))",
        ])
    if case == 9:
        return [
            f"let proto = {P}.pdo_placeholder_proto(",
            f"    fx_am_jid({q(CHAT)}), \"M1\")",
            f"assert fx_vec_hex(proto) == {q(fx['placeholder_proto'])}",
            "assert proto.len() == 49",
        ]
    if case == 10:
        return host(parties() + [
            "let primary = fx_al_party(85, 5555, 102, 119)",
            "defer std.sync.Shared.release_mutex(move primary)",
            "let own_primary = fx_am_jid("
            "\"5511000000000@s.whatsapp.net\")",
            f"let queued = {P}.pdo_request_placeholder(",
            f"    {P}.pdo_queue_new(), own_primary.clone(),",
            f"    fx_am_jid({q(CHAT)}), \"M1\")",
            "assert queued.1",
            f"let repeat = {P}.pdo_request_placeholder(",
            "    queued.0.clone(), own_primary.clone(),",
            f"    fx_am_jid({q(CHAT)}), \"M1\")",
            "assert !repeat.1",
            f"let _change = provide {{ {P}.SignalCipher.Real(bot.share()) }} {{",
            f"    {P}.signal_cipher_process_bundle(",
            "        own_primary.signal_address(),",
            "        fx_al_bundle(primary.share(), 0)?)?",
            "}",
        ] + outbound() + [
            "let flushed = provide {",
            f"    {P}.SignalCipher.Real(bot.share()),",
            f"    {P}.DmOutbound.Memory(outbound.share()),",
            "} {",
            f"    {P}.pdo_flush(repeat.0.clone(), "
            f"fx_am_jid({q(OWN)}), \"PDO-\")",
            "}",
            "assert flushed.1.len() == 1",
            f"assert {P}.pdo_pending_count(flushed.0.clone()) == 0",
            f"let nodes = {P}.dm_outbound_nodes(outbound)",
            "let encs = fx_am_encs(nodes[0].clone())",
            "let entry = fx_am_enc_for(encs.clone(), "
            "own_primary.render())",
            f"let opened = provide {{ {P}.SignalCipher.Real(primary.share()) }} {{",
            f"    let result = {P}.signal_cipher_decrypt_pairwise(",
            f"        fx_am_addr({q(OWN)}),",
            f"        {P}.CiphertextMessageType.PreKey,",
            "        entry.1.clone())?",
            f"    {P}.unpad_message(result.plaintext, 2)?",
            "}",
            f"assert fx_vec_hex(opened) == {q(fx['placeholder_proto'])}",
            f"let after = {P}.pdo_request_placeholder(",
            "    flushed.0.clone(), own_primary.clone(),",
            f"    fx_am_jid({q(CHAT)}), \"M1\")",
            "assert !after.1",
        ])
    if case == 11:
        return host(parties() + [
            f"let _change = fx_al_process_bundle("
            f"peer2.share(), fx_am_addr({q(OWN)}), "
            "fx_al_bundle(bot.share(), 4)?)?",
            f"let sealed = provide {{ {P}.SignalCipher.Real(peer2.share()) }} {{",
            f"    {P}.signal_cipher_encrypt_pairwise(",
            f"        fx_am_addr({q(OWN)}), fx_am_padded(\"ping\"))?",
            "}",
        ] + outbound() + [
            f"let context = {P}.DmFanoutContext {{",
            f"    chat: fx_am_jid({q(CHAT)}),",
            "    recipient_targets: [",
            f"        {P}.dm_fanout_target(fx_am_jid({q(PEER)})),",
            f"        {P}.dm_fanout_target_with_bundle(",
            f"            fx_am_jid({q(PEER3)}),",
            "            fx_al_bundle(peer3.share(), 3)?)],",
            "    own_targets: [], own_lid: Option.None,",
            "    now_ms: 10000,",
            "}",
            f"let config = {P}.DmPipelineConfig {{",
            f"    own_pn: fx_am_jid({q(OWN)}), active: true, pad: 7,",
            "}",
            "let result = provide {",
            f"    {P}.SignalCipher.Real(bot.share()),",
            f"    {P}.DmOutbound.Memory(outbound.share()),",
            "} {",
            f"    {P}.dm_ping_pong_fanout(",
            f"        {P}.dedup_window_new(16), config.clone(),",
            "        fx_am_ping_node(sealed.clone()), \"R1\",",
            f"        context.clone(), {P}.dm_retry_queue_new(),",
            f"        {P}.pdo_queue_new())",
            "}",
            f"assert result.1.kind == {P}.DmOutcomeKind.Replied",
            f"assert result.1.detail == {q(fx['fanout_sent_code'])}",
            f"assert {P}.dm_retry_pending_count(result.2.clone()) == 1",
            f"assert {P}.pdo_pending_count(result.3.clone()) == 2",
            f"let nodes = {P}.dm_outbound_nodes(outbound)",
            "assert nodes.len() == 3",
            "let encs = fx_am_encs(nodes[0].clone())",
            f"let for3 = fx_am_enc_for(encs.clone(), {q(PEER3)})",
            f"assert fx_am_decrypt_text(peer3.share(), "
            f"fx_am_addr({q(OWN)}), for3.0.clone(), "
            "for3.1.clone())? == \"pong\"",
            "let again = provide {",
            f"    {P}.SignalCipher.Real(bot.share()),",
            f"    {P}.DmOutbound.Memory(outbound.share()),",
            "} {",
            f"    {P}.dm_ping_pong_fanout(",
            "        result.0.clone(), config.clone(),",
            "        fx_am_ping_node(sealed.clone()), \"R2\",",
            "        context.clone(), result.2.clone(),",
            "        result.3.clone())",
            "}",
            f"assert again.1.kind == {P}.DmOutcomeKind.Duplicate",
            f"assert {P}.dm_outbound_nodes(outbound).len() == 4",
        ])
    if case == 12:
        return host(parties() + outbound() + [
            f"let context = {P}.DmFanoutContext {{",
            f"    chat: fx_am_jid({q(CHAT)}),",
            f"    recipient_targets: [{P}.dm_fanout_target("
            f"fx_am_jid({q(PEER)}))],",
            "    own_targets: [], own_lid: Option.None,",
            "    now_ms: 10000,",
            "}",
            f"let config = {P}.DmPipelineConfig {{",
            f"    own_pn: fx_am_jid({q(OWN)}), active: true, pad: 7,",
            "}",
            f"let node = {P}.stanza_node(\"message\", [",
            f"    fx_am_attr(\"from\", {q(PEER)}),",
            "    fx_am_attr(\"id\", \"BAD1\"),",
            "    fx_am_attr(\"type\", \"text\"),",
            f"], [{P}.stanza_bytes_node(\"enc\", [",
            "    fx_am_attr(\"v\", \"2\"), "
            "fx_am_attr(\"type\", \"msg\"),",
            "], [51, 1, 2, 3])])",
            "let result = provide {",
            f"    {P}.SignalCipher.Real(bot.share()),",
            f"    {P}.DmOutbound.Memory(outbound.share()),",
            "} {",
            f"    {P}.dm_ping_pong_fanout(",
            f"        {P}.dedup_window_new(16), config.clone(),",
            "        node.clone(), \"R1\", context.clone(),",
            f"        {P}.dm_retry_queue_new(), {P}.pdo_queue_new())",
            "}",
            f"assert result.1.kind == {P}.DmOutcomeKind.DecryptFailed",
            f"assert {P}.pdo_pending_count(result.3.clone()) == 2",
            f"assert {P}.dm_outbound_nodes(outbound).len() == 0",
            "let again = provide {",
            f"    {P}.SignalCipher.Real(bot.share()),",
            f"    {P}.DmOutbound.Memory(outbound.share()),",
            "} {",
            f"    {P}.dm_ping_pong_fanout(",
            "        result.0.clone(), config.clone(),",
            "        node.clone(), \"R2\", context.clone(),",
            "        result.2.clone(), result.3.clone())",
            "}",
            f"assert {P}.pdo_pending_count(again.3.clone()) == 2",
        ])
    if case == 13:
        return [
            "provide { std.sys.Host, std.tasks.PoolTasks } {",
            "    let outcome = fx_am_exchange()?",
            "    assert outcome.0.contains(\"encs=2\")",
            "    assert outcome.0.contains(\"enc2=msg\")",
            "    assert outcome.0.contains(\"enc3=pkmsg\")",
            "    assert outcome.0.contains(\"pong2=pong\")",
            "    assert outcome.0.contains(\"pong3=pong\")",
            f"    assert outcome.0.contains({q(fx['receipt_render'])})",
            "    assert outcome.0.contains("
            "\"dup=<ack class=\\\"message\\\" id=\\\"PING1\\\"\")",
            "    assert outcome.1.contains(\"frames=2\")",
            "    assert outcome.1.contains(\"sent=6\")",
            "    assert outcome.1.contains("
            "\"outcomes=2:Replied:Duplicate\")",
            "    assert outcome.1.contains(\"retry=1\")",
            "    assert outcome.1.contains(\"pdo=2\")",
            "}",
        ]
    if case == 14:
        return host(parties() + outbound(1) + [
            f"let _change = fx_al_process_bundle("
            f"peer2.share(), fx_am_addr({q(OWN)}), "
            "fx_al_bundle(bot.share(), 4)?)?",
            f"let sealed = provide {{ {P}.SignalCipher.Real(peer2.share()) }} {{",
            f"    {P}.signal_cipher_encrypt_pairwise(",
            f"        fx_am_addr({q(OWN)}), fx_am_padded(\"ping\"))?",
            "}",
            f"let context = {P}.DmFanoutContext {{",
            f"    chat: fx_am_jid({q(CHAT)}),",
            f"    recipient_targets: [{P}.dm_fanout_target("
            f"fx_am_jid({q(PEER)}))],",
            "    own_targets: [], own_lid: Option.None,",
            "    now_ms: 10000,",
            "}",
            f"let config = {P}.DmPipelineConfig {{",
            f"    own_pn: fx_am_jid({q(OWN)}), active: true, pad: 7,",
            "}",
            "let result = provide {",
            f"    {P}.SignalCipher.Real(bot.share()),",
            f"    {P}.DmOutbound.Memory(outbound.share()),",
            "} {",
            f"    {P}.dm_ping_pong_fanout(",
            f"        {P}.dedup_window_new(16), config.clone(),",
            "        fx_am_ping_node(sealed.clone()), \"R1\",",
            f"        context.clone(), {P}.dm_retry_queue_new(),",
            f"        {P}.pdo_queue_new())",
            "}",
            # Reply send failed: unacked, pending retry
            # queued due, dedup slot not consumed.
            f"assert result.1.kind == {P}.DmOutcomeKind.SendFailed",
            f"assert {P}.dm_retry_pending_count(result.2.clone()) == 1",
            f"assert {P}.dm_retry_due_count(result.2.clone(), "
            "10000, 1000) == 1",
            "let flushed = provide {",
            f"    {P}.SignalCipher.Real(bot.share()),",
            f"    {P}.DmOutbound.Memory(outbound.share()),",
            "} {",
            f"    {P}.dm_retry_flush(result.2.clone(),",
            f"        fx_am_jid({q(OWN)}), Option.None, 10000, 1000)",
            "}",
            f"assert flushed.1[0].kind == {P}.DmFanoutKind.Sent",
            f"assert flushed.1[0].reply_id == \"R1\"",
        ])
    if case == 15:
        return host(parties() + outbound() + [
            # Fanout stanza shape: one message, participants
            # wrapper, phash-free participant nodes.
            f"let report = provide {{ {P}.SignalCipher.Real(bot.share()), "
            f"{P}.DmOutbound.Memory(outbound.share()) }} {{",
            f"    {P}.dm_fanout_send(fx_am_jid({q(CHAT)}), \"R7\", "
            "fx_am_padded(\"pong\"),",
            f"        [{P}.dm_fanout_target_with_bundle("
            f"fx_am_jid({q(PEER)}), "
            "fx_al_bundle(peer2.share(), 2)?)],",
            f"        [], fx_am_jid({q(OWN)}), Option.None)",
            "}",
            "assert report.includes_prekey",
            f"let nodes = {P}.dm_outbound_nodes(outbound)",
            "assert nodes[0].tag == \"message\"",
            f"assert {P}.stanza_attr(nodes[0].clone(), \"to\") "
            f"== Option.Some({q(CHAT)})",
            f"let children = {P}.stanza_children(nodes[0].clone())",
            "assert children.len() == 1",
            "assert children[0].tag == \"participants\"",
            f"assert {P}.stanza_render(nodes[0].clone())"
            ".contains(\"type=\\\"pkmsg\\\"\")",
        ])
    raise AssertionError(case)


def gen_10am(fx, check):
    if check["kind"] != "10am.body":
        raise AssertionError(check["kind"])
    return body(check["case"], fx)
