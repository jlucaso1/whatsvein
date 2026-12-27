#!/usr/bin/env python3
"""Harness generation for parcel 10 slice 10aj checks.

Imported by run_checks.py; kinds are prefixed `10aj.`.
Fixture data is fixtures/binary_host.json. The fx_aj_*
fake-peer helpers come from the run_checks prelude: an
in-process WebSocket + Noise responder sending binary
DM stanzas with the declared loopback fake cipher. No
real account or endpoint is touched.
"""

from __future__ import annotations

P = "parcel10_core"
PEER = "5511999999999:2@s.whatsapp.net"


def q(s) -> str:
    return '"' + str(s).replace("\\", "\\\\").replace(
        '"', '\\"').replace("$", "\\$") + '"'


def attr(key, value):
    return (f"{P}.StanzaAttr {{ key: {q(key)}, "
            f"value: {q(value)} }}")


def live(mode, server_wants, client_wants):
    lines = [
        "provide { std.sys.Host, std.tasks.PoolTasks } {",
        f'    let (server, client) = '
        f'fx_aj_exchange("{mode}")?',
    ]
    for want in server_wants:
        lines.append(
            f"    assert server.contains({q(want)})")
    for want in client_wants:
        lines.append(
            f"    assert client.contains({q(want)})")
    lines.append("}")
    return lines


def refusal(expr, want):
    return [
        "let refused = try {",
        f"    let _ = {expr}?",
        '    "ok"',
        "} catch {",
        f"    error => {P}.WaBinaryError.code(error)",
        "}",
        f"assert refused == {q(want)}",
    ]


def body(case, fx):
    if case == 0:
        return [
            f"let node = {P}.stanza_node(\"message\", ["
            f"{attr('from', PEER)}, {attr('id', 'M1')}, "
            f"{attr('type', 'text')}, "
            f"{attr('t', '1700000000')}], ["
            f"{P}.stanza_bytes_node(\"enc\", ["
            f"{attr('v', '2')}, {attr('type', 'msg')}], "
            "[9, 8, 7])])",
            f"let packed = {P}.wa_binary_pack_node(node.clone())?",
            "assert packed[0] == 0",
            f"let decoded = {P}.wa_binary_unpack_node(packed)?",
            f"assert {P}.stanza_render(decoded) == {q(fx['message_render'])}",
            f"let bytes = {P}.wa_binary_encode_node(node.clone())?",
            "let seen_ad = false",
            "for byte in bytes {",
            f"    if byte == {P}.WA_BIN_AD_JID {{ seen_ad = true }}",
            "}",
            "assert seen_ad",
        ]
    if case == 1:
        return [
            f"let ping = {P}.wa_binary_ping_iq(\"P1\")",
            f"let decoded = {P}.wa_binary_unpack_node("
            f"{P}.wa_binary_pack_node(ping.clone())?)?",
            f"assert {P}.stanza_render(decoded) == {q(fx['ping_render'])}",
            f"assert {P}.stanza_attr(decoded.clone(), \"xmlns\")"
            " == Option.Some(\"urn:xmpp:ping\")",
            f"let payload = {P}.wa_binary_ping_payload(\"P1\")?",
            "assert payload[0] == 0",
            f"assert {P}.stanza_render("
            f"{P}.wa_binary_unpack_node(payload)?)"
            f" == {q(fx['ping_render'])}",
        ]
    if case == 2:
        return [
            f"let node = {P}.stanza_node(\"iq\", ["
            f"{attr('id', '123-456.7')}, "
            f"{attr('xmlns', 'w:gp2')}], [])",
            f"let round = {P}.wa_binary_decode_node("
            f"{P}.wa_binary_encode_node(node.clone())?)?",
            f"assert {P}.stanza_render(round) == {q(fx['iq_render'])}",
            f"let hex_node = {P}.stanza_node(\"iq\", ["
            f"{attr('id', 'ABCDEF0123')}], [])",
            f"let hex_round = {P}.wa_binary_decode_node("
            f"{P}.wa_binary_encode_node(hex_node.clone())?)?",
            f"assert {P}.stanza_render(hex_round)"
            f" == {q(fx['hex_render'])}",
        ]
    if case == 3:
        return [
            "let big: Vec<u8> = []",
            "for i in 0..300 { big.push((i % 251).to_u8()) }",
            f"let node = {P}.stanza_bytes_node(\"enc\", ["
            f"{attr('v', '2')}], big.clone())",
            f"let bytes = {P}.wa_binary_encode_node(node.clone())?",
            f"let seen_20 = false",
            "for byte in bytes {",
            f"    if byte == {P}.WA_BIN_BINARY_20 "
            "{ seen_20 = true }",
            "}",
            "assert seen_20",
            f"let decoded = {P}.wa_binary_decode_node(bytes)?",
            "match decoded.content {",
            f"    {P}.StanzaContent.Bytes(found) => "
            "assert found == big,",
            "    _ => assert false,",
            "}",
        ]
    if case == 4:
        return [
            f"let group = {P}.stanza_node(\"message\", ["
            f"{attr('from', '120363000000000000@g.us')}, "
            f"{attr('participant', PEER)}, "
            f"{attr('id', 'G1')}], [])",
            f"let round = {P}.wa_binary_decode_node("
            f"{P}.wa_binary_encode_node(group.clone())?)?",
            f"assert {P}.stanza_render(round)"
            f" == {q(fx['group_render'])}",
            f"let lid = {P}.stanza_node(\"message\", ["
            f"{attr('from', '123456789012345:3@lid')}, "
            f"{attr('id', 'L1')}], [])",
            f"let lid_round = {P}.wa_binary_decode_node("
            f"{P}.wa_binary_encode_node(lid.clone())?)?",
            f"assert {P}.stanza_render(lid_round)"
            f" == {q(fx['lid_render'])}",
        ]
    if case == 5:
        return [
            f"let node = {P}.wa_binary_ping_iq(\"P2\")",
            f"let plain = {P}.wa_binary_encode_node(node.clone())?",
            "let compressed: Vec<u8> = [2]",
            "for byte in std.compress.deflate.deflate_zlib(plain) {",
            "    compressed.push(byte)",
            "}",
            f"let decoded = {P}.wa_binary_unpack_node(compressed)?",
            f"assert {P}.stanza_render(decoded)"
            f" == {q(fx['ping2_render'])}",
        ]
    if case == 6:
        lines = []
        lines += refusal(f"{P}.wa_binary_unpack_node([])",
                         "EmptyData")
        lines += refusal(
            f"{P}.wa_binary_unpack_node([9, 248, 1, 19])",
            "UnexpectedFormatByte:9")
        lines += refusal(
            f"{P}.wa_binary_decode_node([248, 3, 19])",
            "UnexpectedEof")
        lines += refusal(
            f"{P}.wa_binary_decode_node([248, 1, 240])",
            "InvalidToken:240")
        lines += [
            f"let bytes = {P}.wa_binary_encode_node("
            f"{P}.wa_binary_ping_iq(\"P3\"))?",
            "bytes.push(0)",
        ]
        lines += refusal(
            f"{P}.wa_binary_decode_node(bytes)",
            "LeftoverData:1")
        return lines
    if case == 7:
        lines = []
        lines += refusal(
            f"{P}.wa_binary_decode_node([0])",
            "InvalidNode")
        # Attr key in list form is a non-string key.
        lines += refusal(
            f"{P}.wa_binary_decode_node("
            "[248, 3, 25, 248, 1, 86])",
            "NonStringKey")
        return lines
    if case == 8:
        return live("presence", [
            "pong=pong",
            fx["receipt_render"],
            fx["ack_render"],
            'id="R1"',
        ], [
            "frames=2", "messages=1", "non_message=1",
            "decode_failures=0", "sent=3",
            "outcomes=Replied",
        ])
    if case == 9:
        return live("dup", [
            "pong=pong",
            fx["receipt_render"],
            fx["ack_render"],
            "dup_ack=" + fx["ack_render"],
        ], [
            "frames=2", "messages=2", "sent=4",
            "outcomes=Replied,Duplicate",
        ])
    if case == 10:
        return live("garbage", [
            "pong=pong",
            fx["receipt_render"],
            fx["ack_render"],
        ], [
            "frames=2", "messages=1",
            "decode_failures=1", "sent=3",
            "outcomes=Replied",
        ])
    if case == 11:
        return [
            f"let node = {P}.stanza_node(\"message\", ["
            f"{attr('to', '5511999999999@s.whatsapp.net')}, "
            f"{attr('id', 'R1')}, {attr('type', 'text')}], ["
            f"{P}.stanza_node(\"participants\", [], ["
            f"{P}.stanza_node(\"to\", "
            f"[{attr('jid', PEER)}], ["
            f"{P}.stanza_bytes_node(\"enc\", ["
            f"{attr('v', '2')}, {attr('type', 'msg')}], "
            "[1, 2, 3])])])])",
            f"let round = {P}.wa_binary_decode_node("
            f"{P}.wa_binary_encode_node(node.clone())?)?",
            f"assert {P}.stanza_render(round)"
            f" == {q(fx['reply_render'])}",
        ]
    if case == 12:
        return [
            f"let node = {P}.stanza_node(\"ack\", ["
            f"{attr('class', 'message')}, "
            f"{attr('id', 'M9')}, {attr('to', PEER)}, "
            f"{attr('from', '5511000000000:4@s.whatsapp.net')}, "
            f"{attr('type', 'text')}], [])",
            f"let round = {P}.wa_binary_decode_node("
            f"{P}.wa_binary_encode_node(node.clone())?)?",
            f"assert {P}.stanza_render(round)"
            f" == {q(fx['ack9_render'])}",
        ]
    if case == 13:
        return [
            f"let node = {P}.stanza_node(\"receipt\", ["
            f"{attr('to', PEER)}, "
            f"{attr('type', 'inactive')}, "
            f"{attr('id', 'M9')}], [])",
            f"let round = {P}.wa_binary_decode_node("
            f"{P}.wa_binary_encode_node(node.clone())?)?",
            f"assert {P}.stanza_render(round)"
            f" == {q(fx['receipt9_render'])}",
        ]
    raise AssertionError(case)


def gen_10aj(fx, check):
    if check["kind"] != "10aj.body":
        raise AssertionError(check["kind"])
    return body(check["case"], fx)
