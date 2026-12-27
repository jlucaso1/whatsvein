#!/usr/bin/env python3
"""Harness generation for parcel 10 slice 10ah checks.

Imported by run_checks.py; kinds are prefixed `10ah.`.
Fixture data is fixtures/dm_pipeline.json.
"""

from __future__ import annotations

P = "parcel10_core"
PEER = "5511999999999:2@s.whatsapp.net"
PEER_CHAT = "5511999999999@s.whatsapp.net"
OWN = "5511000000000:4@s.whatsapp.net"
KEY = "loopback-sealed-key-0123456789"


def q(s) -> str:
    return '"' + str(s).replace("\\", "\\\\").replace(
        '"', '\\"').replace("$", "\\$") + '"'


def attr(key, value):
    return (f"{P}.StanzaAttr {{ key: {q(key)}, "
            f"value: {q(value)} }}")


def enc(enc_type, expr):
    return (f"{P}.stanza_bytes_node(\"enc\", "
            f"[{attr('v', '2')}, "
            f"{attr('type', enc_type)}], {expr})")


def message(from_jid, mid, enc_expr):
    return (f"{P}.stanza_node(\"message\", "
            f"[{attr('from', from_jid)}, "
            f"{attr('id', mid)}, "
            f"{attr('type', 'text')}, "
            f"{attr('t', '1700000000')}], [{enc_expr}])")


def config(active="true"):
    return (f"{P}.DmPipelineConfig {{ own_pn: "
            f"{P}.parse_jid({q(OWN)})?, "
            f"active: {active}, pad: 7 }}")


def peer_setup():
    return [
        f"let peer = {P}.loopback_cipher_memory("
        f"std.bytes.of_str({q(KEY)}))",
        "defer std.sync.Shared.release_mutex(move peer)",
        f"let bot = {P}.loopback_cipher_memory("
        f"std.bytes.of_str({q(KEY)}))",
        "defer std.sync.Shared.release_mutex(move bot)",
    ]


def peer_encrypt(var, text):
    return [
        f"let {var}: Vec<u8> = []",
        f"provide {{ {P}.SignalCipher.Loopback("
        "peer.share()) } {",
        f"    let sealed = {P}."
        "signal_cipher_encrypt_pairwise("
        f"{q(OWN)}, {P}.pad_message_v2_with_pad("
        f"{P}.conversation_proto({q(text)}), 5))?",
        f"    for byte in sealed.bytes {{ "
        f"{var}.push(byte) }}",
        "}",
    ]


def run_pipeline(lines, window="window"):
    return [
        f"provide {{ {P}.SignalCipher.Loopback("
        "bot.share()) } {",
        f"    provide {{ {P}.DmOutbound.Memory("
        "outbound.share()) } {",
    ] + ["        " + line for line in lines] + [
        "    }",
        "}",
    ]


def outbound(fail=0):
    return [
        f"let outbound = {P}.dm_outbound_memory({fail})",
        "defer std.sync.Shared.release_mutex("
        "move outbound)",
    ]


def body(case, fx):
    if case == 0:
        return [
            f"let node = {message(PEER, 'M1', enc('msg', '[9, 8]'))}",
            f"let outcome = {P}.handle_message_stanza(node)",
            f"assert {P}.MessageOutcome.code(outcome) == "
            f"{q(fx['dm_code'])}",
            "match outcome {",
            f"    {P}.MessageOutcome.Parsed(msg) => {{",
            f"        assert msg.chat.render() == {q(PEER_CHAT)}",
            f"        assert msg.sender.render() == {q(PEER)}",
            "        assert msg.timestamp == 1700000000",
            "        assert msg.encs[0].ciphertext == [9, 8]",
            "    },",
            f"    {P}.MessageOutcome.DroppedMissingFrom => "
            "assert false,",
            "}",
        ]
    if case == 1:
        group = (
            f"{P}.stanza_node(\"message\", "
            f"[{attr('from', '120363000000000000@g.us')}, "
            f"{attr('id', 'G1')}, "
            f"{attr('participant', PEER)}, "
            f"{attr('offline', '1')}], "
            f"[{enc('skmsg', '[1]')}, "
            f"{P}.stanza_node(\"participants\", [], ["
            f"{P}.stanza_node(\"to\", "
            f"[{attr('jid', OWN)}], "
            f"[{enc('msg', '[2]')}])])])")
        return [
            f"let outcome = {P}.handle_message_stanza({group})",
            f"assert {P}.MessageOutcome.code(outcome) == "
            f"{q(fx['group_code'])}",
            "match outcome {",
            f"    {P}.MessageOutcome.Parsed(msg) => {{",
            "        assert msg.offline",
            "        assert msg.encs[0].enc_type == \"skmsg\"",
            "        assert msg.encs[1].enc_type == \"msg\"",
            f"        assert {P}.inbound_pairwise_enc("
            "msg.clone()).is_some()",
            "    },",
            f"    {P}.MessageOutcome.DroppedMissingFrom => "
            "assert false,",
            "}",
        ]
    if case == 2:
        lines = [
            f"let no_from = {P}.stanza_node(\"message\", "
            f"[{attr('id', 'X1')}], [])",
            f"assert {P}.MessageOutcome.code("
            f"{P}.handle_message_stanza(no_from)) == "
            f"{q('Message:DroppedMissingFrom')}",
        ]
        for jid, code in fx["classes"]:
            lines.append(
                f"assert {P}.ChatClass.code({P}.chat_class("
                f"{P}.parse_jid({q(jid)})?)) == {q(code)}")
        return lines
    if case == 3:
        return [
            f"let node = {message(PEER, 'M1', enc('msg', '[9]'))}",
            f"let own = {P}.parse_jid({q(OWN)})?",
            f"match {P}.transport_ack_node(node.clone(), "
            "Option.Some(own.clone())) {",
            f"    Option.Some(ack) => assert {P}."
            f"stanza_render(ack) == {q(fx['ack_message'])},",
            "    Option.None => assert false,",
            "}",
            f"assert {P}.transport_ack_node(node, "
            "Option.None).is_none()",
        ]
    if case == 4:
        notif = (
            f"{P}.stanza_node(\"notification\", "
            f"[{attr('from', 's.whatsapp.net')}, "
            f"{attr('id', 'N1')}, "
            f"{attr('type', 'encrypt')}], [])")
        return [
            f"match {P}.transport_ack_node({notif}, "
            "Option.None) {",
            f"    Option.Some(ack) => assert {P}."
            f"stanza_render(ack) == {q(fx['ack_encrypt'])},",
            "    Option.None => assert false,",
            "}",
        ]
    if case == 5:
        return [
            f"let node = {message(PEER, 'M1', enc('msg', '[9]'))}",
            f"match {P}.handle_message_stanza(node) {{",
            f"    {P}.MessageOutcome.Parsed(msg) => {{",
            f"        assert {P}.delivery_receipt_eligible("
            "msg.clone(), false, false)",
            f"        assert !{P}.delivery_receipt_eligible("
            "msg.clone(), true, false)",
            f"        assert {P}.stanza_render("
            f"{P}.delivery_receipt_node(msg.clone(), "
            f"false, true)) == {q(fx['receipt_active'])}",
            f"        assert {P}.stanza_render("
            f"{P}.delivery_receipt_node(msg.clone(), "
            f"false, false)) == "
            f"{q(fx['receipt_inactive'])}",
            "    },",
            f"    {P}.MessageOutcome.DroppedMissingFrom => "
            "assert false,",
            "}",
        ]
    if case == 6:
        lines = []
        for wire, code in fx["routes"]:
            arg = "Option.None" if wire is None else (
                f"Option.Some({q(wire)})")
            lines.append(
                f"assert {P}.NotificationRoute.code("
                f"{P}.notification_route({arg})) == "
                f"{q(code)}")
        return lines
    if case == 7:
        node = (
            f"{P}.stanza_node(\"notification\", "
            f"[{attr('from', 's.whatsapp.net')}, "
            f"{attr('id', 'N2')}, "
            f"{attr('type', 'devices')}], [])")
        raw = (
            f"{P}.stanza_node(\"notification\", "
            f"[{attr('from', 's.whatsapp.net')}, "
            f"{attr('id', 'N3')}, "
            f"{attr('type', 'mystery')}], [])")
        return [
            f"let refused = {P}."
            "notification_inputs_default()",
            "refused.devices_refused = true",
            f"let outcome = {P}."
            f"handle_notification_stanza({node}, refused, "
            "Option.None)",
            f"assert {P}.NotificationOutcome.code(outcome)"
            f" == {q('Notification:Devices:false:false')}",
            "assert outcome.ack.is_none()",
            f"let raw = {P}.handle_notification_stanza("
            f"{raw}, {P}.notification_inputs_default(), "
            "Option.None)",
            "assert raw.handled",
            "assert raw.raw_event",
            "assert raw.ack.is_some()",
        ]
    if case == 8:
        return [
            f"assert {P}.message_text_from_proto("
            f"{P}.conversation_proto(\"ping\"))? == "
            "Option.Some(\"ping\")",
            f"let extended = {P}.proto_encode_bytes_field(6, "
            f"{P}.proto_encode_bytes_field(1, "
            "std.bytes.of_str(\"hello\")))",
            f"assert {P}.message_text_from_proto(extended)?"
            " == Option.Some(\"hello\")",
            f"let wrapped = {P}.proto_encode_bytes_field(40, "
            f"{P}.proto_encode_bytes_field(1, "
            f"{P}.conversation_proto(\"wrapped\")))",
            f"assert {P}.message_text_from_proto(wrapped)?"
            " == Option.Some(\"wrapped\")",
            f"assert {P}.message_text_from_proto("
            f"{P}.proto_encode_bytes_field(3, [1, 2]))?"
            ".is_none()",
            f"assert {P}.is_ping_text(\" Ping \")",
            f"assert !{P}.is_ping_text(\"ping!\")",
        ]
    if case == 9:
        return [
            f"let window = {P}.dedup_window_new(2)",
            f"window = {P}.dedup_commit(window, \"a:1\")",
            f"window = {P}.dedup_commit(window, \"a:2\")",
            f"window = {P}.dedup_commit(window, \"a:3\")",
            f"assert !{P}.dedup_seen(window.clone(), \"a:1\")",
            f"assert {P}.dedup_seen(window.clone(), \"a:3\")",
            f"assert {P}.dedup_key({P}.parse_jid("
            f"{q(PEER_CHAT)})?, \"M1\") == "
            f"{q(PEER_CHAT + ':M1')}",
        ]
    if case == 10:
        lines = peer_setup() + outbound()
        lines += peer_encrypt("ciphertext", "ping")
        lines += [
            "assert ciphertext[0] == 51",
            f"let node = {message(PEER, 'PING1', enc('msg', 'ciphertext'))}",
            f"let window = {P}.dedup_window_new(16)",
        ]
        lines += run_pipeline([
            f"let run = {P}.dm_ping_pong(window.clone(), "
            f"{config()}, node.clone(), \"PONG1\")",
            "window = run.0",
            f"assert {P}.DmOutcome.code(run.1) == "
            f"{q('Replied:PING1:ping:')}",
        ])
        lines += [
            f"let nodes = {P}.dm_outbound_nodes(outbound)",
            "assert nodes.len() == 3",
            "assert nodes[0].tag == \"message\"",
            "assert nodes[1].tag == \"receipt\"",
            "assert nodes[2].tag == \"ack\"",
            f"assert {P}.stanza_attr(nodes[0].clone(), "
            f"\"to\") == Option.Some({q(PEER_CHAT)})",
            f"let reply_encs = {P}.message_enc_payloads("
            "nodes[0].clone())",
            "assert reply_encs.len() == 1",
            "let reply_text = \"\"",
            f"provide {{ {P}.SignalCipher.Loopback("
            "peer.share()) } {",
            f"    let result = {P}."
            "signal_cipher_decrypt_pairwise("
            f"{q(PEER)}, {P}.CiphertextMessageType."
            "Whisper, reply_encs[0].ciphertext.clone())?",
            f"    let plain = {P}.unpad_message("
            "result.plaintext.clone(), 2)?",
            f"    match {P}.message_text_from_proto(plain)?"
            " {",
            "        Option.Some(text) => "
            "reply_text.push(text.clone()),",
            "        Option.None => assert false,",
            "    }",
            "}",
            "assert reply_text == \"pong\"",
        ]
        return lines
    if case == 11:
        lines = peer_setup() + outbound()
        lines += peer_encrypt("ciphertext", "ping")
        lines += [
            f"let node = {message(PEER, 'PING1', enc('msg', 'ciphertext'))}",
            f"let window = {P}.dedup_window_new(16)",
        ]
        lines += run_pipeline([
            f"let run = {P}.dm_ping_pong(window.clone(), "
            f"{config()}, node.clone(), \"PONG1\")",
            "window = run.0",
            "assert run.1.kind == "
            f"{P}.DmOutcomeKind.Replied",
            f"let again = {P}.dm_ping_pong(window.clone(), "
            f"{config()}, node.clone(), \"PONG2\")",
            "assert again.1.kind == "
            f"{P}.DmOutcomeKind.Duplicate",
        ])
        lines += [
            f"let nodes = {P}.dm_outbound_nodes(outbound)",
            "assert nodes.len() == 4",
            "assert nodes[3].tag == \"ack\"",
        ]
        return lines
    if case == 12:
        lines = peer_setup() + outbound()
        lines += peer_encrypt("ciphertext", "hello")
        lines += [f"let window = {P}.dedup_window_new(16)"]
        lines += run_pipeline([
            f"let run = {P}.dm_ping_pong(window.clone(), "
            f"{config()}, "
            f"{message(PEER, 'H1', enc('msg', 'ciphertext'))},"
            " \"R1\")",
            "assert run.1.kind == "
            f"{P}.DmOutcomeKind.NotPing",
        ])
        lines += [
            f"let nodes = {P}.dm_outbound_nodes(outbound)",
            "assert nodes.len() == 2",
            "assert nodes[0].tag == \"receipt\"",
            "assert nodes[1].tag == \"ack\"",
        ]
        return lines
    if case == 13:
        lines = peer_setup() + outbound()
        lines += [f"let window = {P}.dedup_window_new(16)"]
        lines += run_pipeline([
            f"let group = {P}.dm_ping_pong(window.clone(), "
            f"{config()}, "
            f"{message('120363000000000000@g.us', 'G9', enc('skmsg', '[1, 2]'))},"
            " \"R2\")",
            "assert group.1.kind == "
            f"{P}.DmOutcomeKind.IgnoredNotDm",
            f"let skdm = {P}.dm_ping_pong(window.clone(), "
            f"{config()}, "
            f"{message(PEER, 'S1', enc('skmsg', '[1, 2]'))},"
            " \"R3\")",
            "assert skdm.1.kind == "
            f"{P}.DmOutcomeKind.Undecryptable",
            "assert skdm.1.detail == \"skmsg\"",
        ])
        lines += [
            f"assert {P}.dm_outbound_nodes(outbound)"
            ".len() == 0",
        ]
        return lines
    if case == 14:
        lines = peer_setup() + outbound()
        lines += peer_encrypt("ciphertext", "ping")
        lines += [
            "ciphertext[12] = ciphertext[12] ^ 255",
            f"let window = {P}.dedup_window_new(16)",
        ]
        lines += run_pipeline([
            f"let run = {P}.dm_ping_pong(window.clone(), "
            f"{config()}, "
            f"{message(PEER, 'T1', enc('msg', 'ciphertext'))},"
            " \"R4\")",
            "assert run.1.kind == "
            f"{P}.DmOutcomeKind.DecryptFailed",
            f"assert !{P}.dedup_seen(run.0.clone(), "
            f"{q(PEER_CHAT + ':T1')})",
        ])
        lines += [
            f"assert {P}.dm_outbound_nodes(outbound)"
            ".len() == 0",
        ]
        return lines
    if case == 15:
        lines = peer_setup() + outbound(fail=1)
        lines += peer_encrypt("ciphertext", "ping")
        lines += run_pipeline([
            f"let run = {P}.dm_ping_pong("
            f"{P}.dedup_window_new(16), {config()}, "
            f"{message(PEER, 'F1', enc('msg', 'ciphertext'))},"
            " \"RF1\")",
            "assert run.1.kind == "
            f"{P}.DmOutcomeKind.SendFailed",
            "assert run.1.detail == \"reply\"",
            f"assert !{P}.dedup_seen(run.0.clone(), "
            f"{q(PEER_CHAT + ':F1')})",
        ])
        lines += [
            f"assert {P}.dm_outbound_nodes(outbound)"
            ".len() == 0",
        ]
        return lines
    if case == 16:
        lines = peer_setup() + outbound()
        lines += peer_encrypt("ciphertext", "PING")
        lines += run_pipeline([
            f"let run = {P}.dm_ping_pong("
            f"{P}.dedup_window_new(16), {config()}, "
            f"{message(PEER, 'PK1', enc('pkmsg', 'ciphertext'))},"
            " \"RPK1\")",
            "assert run.1.kind == "
            f"{P}.DmOutcomeKind.Replied",
        ])
        lines += [
            f"let nodes = {P}.dm_outbound_nodes(outbound)",
            "assert nodes.len() == 3",
            f"let reply_encs = {P}.message_enc_payloads("
            "nodes[0].clone())",
            "assert reply_encs[0].enc_type == \"msg\"",
        ]
        return lines
    if case == 17:
        lines = peer_setup() + outbound()
        lines += peer_encrypt("ciphertext", "ping")
        lines += run_pipeline([
            f"let run = {P}.dm_ping_pong("
            f"{P}.dedup_window_new(16), "
            f"{config(active='false')}, "
            f"{message(PEER, 'PING9', enc('msg', 'ciphertext'))},"
            " \"PONG9\")",
            "assert run.1.kind == "
            f"{P}.DmOutcomeKind.Replied",
        ])
        lines += [
            f"let renders = {P}.dm_outbound_renders(outbound)",
            "assert renders.len() == 3",
            f"assert renders[1] == "
            f"{q(fx['receipt_inactive_pipeline'])}",
            f"assert renders[2] == "
            f"{q(fx['ack_pipeline'])}",
        ]
        return lines
    raise AssertionError(case)


def gen_10ah(fx, check):
    if check["kind"] != "10ah.body":
        raise AssertionError(check["kind"])
    return body(check["case"], fx)
