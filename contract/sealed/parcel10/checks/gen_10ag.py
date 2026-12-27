#!/usr/bin/env python3
"""Harness generation for parcel 10 slice 10ag checks.

Imported by run_checks.py; kinds are prefixed `10ag.`.
Fixture data is fixtures/wa_live.json. The fx_wa_*
loopback helpers come from the run_checks prelude in
the same harness: an in-process WebSocket + Noise
responder over a real socket. No real account or
endpoint is touched.
"""

from __future__ import annotations

P = "parcel10_core"


def live_case(mode, server_wants, client_wants):
    lines = [
        "provide { std.sys.Host, std.tasks.PoolTasks } {",
        f'    let (server, client) = '
        f'fx_wa_live_exchange("{mode}")?',
    ]
    for want in server_wants:
        lines.append(
            f'    assert server.contains("{want}")')
    for want in client_wants:
        lines.append(
            f'    assert client.contains("{want}")')
    lines.append("}")
    return lines


def gen_10ag(fx, check):
    kind, case = check["kind"], check["case"]
    if kind == "10ag.invariant":
        return [
            f"let config = {P}.wa_session_config_default()",
            f'assert config.urls[0] == "{fx["primary_url"]}"',
            f'assert config.urls[1] == "{fx["fallback_url"]}"',
            f"assert config.origin == "
            f'Option.Some("{fx["origin"]}")',
            f"assert config.handshake_timeout_ms "
            f"== {fx['handshake_timeout_ms']}",
            f"assert {P}.WA_FRAME_MAX_SIZE "
            f"== {fx['frame_max']}",
            f"assert {P}.WA_IK_FAILURE_THRESHOLD "
            f"== {fx['ik_threshold']}",
            f"assert {P}.WA_CONNECTION_HEADER "
            f"== [87, 65, 6, 3]",
        ]
    if kind == "10ag.ws" and case == 0:
        return [
            f'assert {P}.wa_ws_accept_key('
            f'"{fx["accept_key"]}") '
            f'== "{fx["accept_value"]}"',
            f'let key16 = {P}.bytes_of_str('
            f'"0123456789abcdef")',
            f"let request = std.text.from_utf8_slice("
            f"{P}.wa_ws_upgrade_request("
            f'"/ws/chat?ED=abc", "web.whatsapp.com", '
            f"Option.Some({P}.WA_WEB_ORIGIN), key16))?",
            'assert request.starts_with('
            '"GET /ws/chat?ED=abc HTTP/1.1\\r\\n")',
            'assert request.contains('
            '"host: web.whatsapp.com\\r\\n")',
            'assert request.contains('
            f'"origin: {fx["origin"]}\\r\\n")',
            'assert request.contains('
            '"sec-websocket-version: 13")',
            f"let accept = {P}.wa_ws_accept_key("
            f"{P}.base64_standard_encode(key16))",
            'let head_text = "HTTP/1.1 101 Switching '
            'Protocols\\r\\nUpgrade: websocket\\r\\n'
            'Connection: Upgrade\\r\\n'
            'Sec-WebSocket-Accept: ${accept}\\r\\n\\r\\n"',
            f"let outcome = {P}.http_response_head_parse("
            f"{P}.bytes_of_str(head_text))?",
            "match outcome {",
            f"    {P}.HttpHeadOutcome.Head "
            f"{{ head, consumed }} => {{",
            "        assert consumed == head_text.len()",
            f"        {P}.wa_ws_upgrade_validate("
            f"head.clone(), key16)?",
            "    },",
            f"    {P}.HttpHeadOutcome.NeedMore => "
            f"assert false,",
            "}",
            'let bad_text = "HTTP/1.1 101 Switching '
            'Protocols\\r\\nUpgrade: websocket\\r\\n'
            'Connection: Upgrade\\r\\n'
            'Sec-WebSocket-Accept: bogus\\r\\n\\r\\n"',
            f"let bad = {P}.http_response_head_parse("
            f"{P}.bytes_of_str(bad_text))?",
            "match bad {",
            f"    {P}.HttpHeadOutcome.Head "
            f"{{ head, .. }} => {{",
            "        let refused = try {",
            f"            {P}.wa_ws_upgrade_validate("
            f"head.clone(), key16)?",
            '            "ok"',
            "        } catch {",
            f"            error => {P}.WaWsError"
            f".code(error)",
            "        }",
            '        assert refused == "Protocol"',
            "    },",
            f"    {P}.HttpHeadOutcome.NeedMore => "
            f"assert false,",
            "}",
            'let refused_text = '
            '"HTTP/1.1 403 Forbidden\\r\\n\\r\\n"',
            f"let refused_head = "
            f"{P}.http_response_head_parse("
            f"{P}.bytes_of_str(refused_text))?",
            "match refused_head {",
            f"    {P}.HttpHeadOutcome.Head "
            f"{{ head, .. }} => {{",
            "        let refused = try {",
            f"            {P}.wa_ws_upgrade_validate("
            f"head.clone(), key16)?",
            '            "ok"',
            "        } catch {",
            f"            error => {P}.WaWsError"
            f".message(error)",
            "        }",
            '        assert refused.contains("403")',
            "    },",
            f"    {P}.HttpHeadOutcome.NeedMore => "
            f"assert false,",
            "}",
        ]
    if kind == "10ag.ws" and case == 1:
        return [
            f"let decoder = {P}.wa_ws_decoder_new()",
            f"let wire = fx_wa_server_frame("
            f"{P}.WA_WS_OP_BINARY, "
            f"{P}.bytes_of_str(\"hel\"), false)",
            f"for byte in fx_wa_server_frame("
            f"{P}.WA_WS_OP_PING, "
            f"{P}.bytes_of_str(\"hb\"), true) {{",
            "    wire.push(byte)",
            "}",
            f"for byte in fx_wa_server_frame("
            f"{P}.WA_WS_OP_CONTINUATION, "
            f"{P}.bytes_of_str(\"lo\"), true) {{",
            "    wire.push(byte)",
            "}",
            "decoder.feed(wire.slice(0, 3))",
            "assert decoder.next_event()?.is_none()",
            "decoder.feed(wire.slice(3, wire.len()))",
            "match decoder.next_event()? {",
            f"    Option.Some({P}.WaWsEvent.Ping("
            f"payload)) => assert std.text"
            f".from_utf8_slice(payload)? == \"hb\",",
            "    _ => assert false,",
            "}",
            "match decoder.next_event()? {",
            f"    Option.Some({P}.WaWsEvent.Message("
            f"opcode, payload)) => {{",
            f"        assert opcode == "
            f"{P}.WA_WS_OP_BINARY",
            "        assert std.text.from_utf8_slice"
            "(payload)? == \"hello\"",
            "    },",
            "    _ => assert false,",
            "}",
            f"let close_decoder = "
            f"{P}.wa_ws_decoder_new()",
            "close_decoder.feed(fx_wa_server_frame(",
            f"    {P}.WA_WS_OP_CLOSE,",
            f"    {P}.curve_concat([[3, 232], "
            f"{P}.bytes_of_str(\"bye\")]), true))",
            "match close_decoder.next_event()? {",
            f"    Option.Some({P}.WaWsEvent.Close("
            f"code, reason)) => {{",
            "        assert code == Option.Some(1000)",
            '        assert reason == "bye"',
            "    },",
            "    _ => assert false,",
            "}",
        ]
    if kind == "10ag.ws" and case == 2:
        lines = []
        for name, feed in [
            ("masked",
             f"let masked = {P}.wa_ws_frame_encode("
             f"{P}.WA_WS_OP_BINARY, "
             f"{P}.bytes_of_str(\"x\"), [1, 2, 3, 4])\n"
             f"masked_decoder.feed(masked)"),
            ("rsv", "rsv_decoder.feed([194, 0])"),
            ("stray",
             "stray_decoder.feed(fx_wa_server_frame("
             f"{P}.WA_WS_OP_CONTINUATION, "
             f"{P}.bytes_of_str(\"x\"), true))"),
        ]:
            lines += [
                f"let {name}_decoder = "
                f"{P}.wa_ws_decoder_new()",
            ] + feed.split("\n") + [
                f"let refused_{name} = try {{",
                f"    let _event = {name}_decoder"
                f".next_event()?",
                '    "ok"',
                "} catch {",
                f"    error => {P}.WaWsError.code(error)",
                "}",
                f'assert refused_{name} == "Protocol"',
            ]
        lines += [
            f"let encoded = {P}.wa_ws_frame_encode("
            f"{P}.WA_WS_OP_BINARY, "
            f"{P}.bytes_of_str(\"ping\"), [9, 8, 7, 6])",
            "assert encoded[0] == 130",
            "assert encoded[1] == 132",
            "let mask: [u8; 4] = [9, 8, 7, 6]",
            "for i in 0..4 {",
            f"    assert encoded[6 + i] == "
            f"({P}.bytes_of_str(\"ping\")[i] ^ mask[i])",
            "}",
        ]
        return lines
    if kind == "10ag.noise" and case == 0:
        return [
            "let chain = fx_wa_cert_chain()",
            f"let client = {P}.wa_xx_client_new_with_root("
            f"fx_wa_device_kp(177), "
            f"{P}.bytes_of_str(\"client-payload\"), "
            f"fx_fill32(193), {P}.NoiseCertPolicy.Strict, "
            f"fx_wa_kp(161).public)",
            f"let responder = {P}.wa_xx_responder_new("
            f"fx_wa_device_kp(163), chain.clone(), "
            f"fx_fill32(194))",
            f"let hello = {P}.wa_xx_client_build_hello("
            f"mut client)",
            f"let server_hello = "
            f"{P}.wa_xx_responder_respond("
            f"mut responder, hello)?",
            f"let (done, finish) = "
            f"{P}.wa_xx_client_finish("
            f"mut client, server_hello)?",
            f"let peer = {P}.wa_xx_responder_finish("
            f"mut responder, finish)?",
            "assert done.peer_static == fx_wa_kp(163).public",
            "assert peer.peer_static == fx_wa_kp(177).public",
            "assert std.text.from_utf8_slice"
            "(peer.peer_payload)? == \"client-payload\"",
            "match done.server_cert_chain {",
            "    Option.Some(verified) => {",
            "        assert verified.signature_verified",
            "        assert verified.leaf.key "
            "== fx_wa_kp(163).public",
            "        assert verified.intermediate.key "
            "== fx_wa_kp(162).public",
            "    },",
            "    Option.None => assert false,",
            "}",
            f"let sealed = done.write.seal("
            f"{P}.bytes_of_str(\"ping\"))?",
            "assert done.write.counter() == 1",
            "assert std.text.from_utf8_slice("
            "peer.read.open(sealed)?)? == \"ping\"",
            f"let reply = peer.write.seal("
            f"{P}.bytes_of_str(\"pong\"))?",
            "assert std.text.from_utf8_slice("
            "done.read.open(reply)?)? == \"pong\"",
            f"let sealed2 = done.write.seal("
            f"{P}.bytes_of_str(\"x\"))?",
            "sealed2[0] = sealed2[0] ^ 1",
            "let refused = try {",
            "    let _plain = peer.read.open(sealed2)?",
            '    "ok"',
            "} catch {",
            f"    error => {P}.WaNoiseError.code(error)",
            "}",
            'assert refused == "Decrypt"',
        ]
    if kind == "10ag.noise" and case == 1:
        return [
            f"let client = {P}.wa_ik_client_new_with_root("
            f"fx_wa_device_kp(177), "
            f"{P}.bytes_of_str(\"login-payload\"), "
            f"fx_fill32(195), fx_wa_kp(163).public, "
            f"{P}.NoiseCertPolicy.Strict, "
            f"fx_wa_kp(161).public)",
            f"let responder = {P}.wa_ik_responder_new("
            f"fx_wa_device_kp(163), "
            f"{P}.bytes_of_str(\"\"), fx_fill32(196))",
            f"let hello = {P}.wa_ik_client_build_hello("
            f"mut client)?",
            f"let server_hello = "
            f"{P}.wa_ik_responder_respond("
            f"mut responder, hello)?",
            f"match {P}.wa_ik_client_finish("
            f"mut client, server_hello)? {{",
            f"    {P}.WaIkOutcome.Continue(done) => {{",
            f"        let peer = "
            f"{P}.wa_ik_responder_finish(mut responder)?",
            "        assert std.text.from_utf8_slice"
            "(peer.peer_payload)? == \"login-payload\"",
            f"        let sealed = done.write.seal("
            f"{P}.bytes_of_str(\"ik-ping\"))?",
            "        assert std.text.from_utf8_slice"
            "(peer.read.open(sealed)?)? == \"ik-ping\"",
            "    },",
            f"    {P}.WaIkOutcome.Fallback(_) => "
            f"assert false,",
            "}",
        ]
    if kind == "10ag.noise" and case == 2:
        return [
            "let chain = fx_wa_cert_chain()",
            f"let client = {P}.wa_ik_client_new_with_root("
            f"fx_wa_device_kp(177), "
            f"{P}.bytes_of_str(\"login-payload\"), "
            f"fx_fill32(197), fx_wa_kp(163).public, "
            f"{P}.NoiseCertPolicy.Strict, "
            f"fx_wa_kp(161).public)",
            f"let responder = "
            f"{P}.wa_xxfallback_responder_new("
            f"fx_wa_device_kp(163), chain.clone(), "
            f"fx_fill32(198))",
            f"let hello = {P}.wa_ik_client_build_hello("
            f"mut client)?",
            f"let server_hello = "
            f"{P}.wa_xx_responder_respond("
            f"mut responder, hello)?",
            f"match {P}.wa_ik_client_finish("
            f"mut client, server_hello)? {{",
            f"    {P}.WaIkOutcome.Fallback(fallback) => {{",
            f"        let xx = "
            f"{P}.wa_ik_fallback_into_xx_client(fallback)",
            f"        let (done, finish) = "
            f"{P}.wa_xx_client_finish("
            f"mut xx, server_hello)?",
            f"        let peer = "
            f"{P}.wa_xx_responder_finish("
            f"mut responder, finish)?",
            "        assert done.server_cert_chain"
            ".is_some()",
            f"        let sealed = done.write.seal("
            f"{P}.bytes_of_str(\"fb-ping\"))?",
            "        assert std.text.from_utf8_slice"
            "(peer.read.open(sealed)?)? == \"fb-ping\"",
            "    },",
            f"    {P}.WaIkOutcome.Continue(_) => "
            f"assert false,",
            "}",
        ]
    if kind == "10ag.noise" and case == 3:
        return [
            "let registered = fx_wa_device(true)?",
            f"assert {P}.wa_select_pattern("
            f"registered.clone(), 0, 1000, "
            f"{P}.NoiseCertPolicy.Strict) == "
            f"{P}.WaHandshakePattern.Ik("
            f"fx_wa_kp(163).public)",
            f"assert {P}.wa_select_pattern("
            f"registered.clone(), 1, 1000, "
            f"{P}.NoiseCertPolicy.Strict) == "
            f"{P}.WaHandshakePattern.Xx",
            f"assert {P}.wa_select_pattern("
            f"registered.clone(), 0, 4102444800, "
            f"{P}.NoiseCertPolicy.Strict) == "
            f"{P}.WaHandshakePattern.Xx",
            f"assert {P}.wa_select_pattern("
            f"registered.clone(), 0, 1000, "
            f"{P}.NoiseCertPolicy"
            f".DangerSkipCertChainVerify) == "
            f"{P}.WaHandshakePattern.Xx",
            "let fresh = fx_wa_device(false)?",
            f"assert {P}.wa_select_pattern("
            f"fresh, 0, 1000, {P}.NoiseCertPolicy.Strict) "
            f"== {P}.WaHandshakePattern.Xx",
            f"let (header, used) = "
            f"{P}.wa_handshake_header("
            f"Option.Some([1, 2, 3]))",
            "assert used",
            "assert header == [69, 68, 0, 1, 0, 0, 3, "
            "1, 2, 3, 87, 65, 6, 3]",
            f"let (bare, bare_used) = "
            f"{P}.wa_handshake_header(Option.None)",
            "assert !bare_used",
            "assert bare == [87, 65, 6, 3]",
            f"assert {P}.wa_edge_routing_param("
            f"{P}.WA_WS_URL, Option.Some([1, 2, 3])) == "
            f'"{fx["primary_url"]}?ED=AQID"',
            f"assert {P}.wa_edge_routing_param("
            f'"wss://h/ws?x=1#frag", '
            f"Option.Some([1, 2, 3])) == "
            f'"wss://h/ws?x=1&ED=AQID#frag"',
            f"assert {P}.wa_edge_routing_param("
            f"{P}.WA_WS_URL, Option.None) == {P}.WA_WS_URL",
            f"let decoder = {P}.wa_frame_decoder_new()",
            f"let wire = {P}.wa_frame_encode("
            f"{P}.bytes_of_str(\"one\"), Option.None)?",
            f"for byte in {P}.wa_frame_encode("
            f"{P}.bytes_of_str(\"two\"), Option.None)? {{",
            "    wire.push(byte)",
            "}",
            "wire.push(0)",
            "decoder.feed(wire)",
            "assert std.text.from_utf8_slice("
            "decoder.next_frame() ?? [])? == \"one\"",
            "assert std.text.from_utf8_slice("
            "decoder.next_frame() ?? [])? == \"two\"",
            "assert decoder.next_frame().is_none()",
            "assert decoder.buffered_len() == 1",
            f"assert {P}.wa_noise_is_transient("
            f"{P}.WaNoiseError.Timeout)",
            f"assert {P}.wa_noise_is_crypto_fatal("
            f"{P}.WaNoiseError.Decrypt)",
            f"assert !{P}.wa_noise_is_transient("
            f"{P}.WaNoiseError.Decrypt)",
            f"assert {P}.wa_noise_is_timeout("
            f"{P}.WaNoiseError.Timeout)",
        ]
    if kind == "10ag.live" and case == 0:
        return live_case(
            "xx",
            ["origin=true", "pong_op=10", "pong=hb",
             "plain=ping"],
            ["pattern=Xx", "fallback=false",
             "registered=false", "cert=true",
             "reply=pong:ping"])
    if kind == "10ag.live" and case == 1:
        return live_case(
            "ik",
            ["plain=ping"],
            ["pattern=Ik", "fallback=false",
             "registered=true", "cert=false",
             "reply=pong:ping"])
    if kind == "10ag.live" and case == 2:
        return live_case(
            "fallback",
            ["plain=ping"],
            ["pattern=Ik", "fallback=true",
             "cert=true", "reply=pong:ping"])
    if kind == "10ag.live" and case == 3:
        return live_case(
            "endpoint",
            ["plain=ping"],
            ["pattern=Xx", "reply=pong:ping"])
    if kind == "10ag.live" and case == 4:
        return [
            "provide { std.sys.Host, "
            "std.tasks.PoolTasks } {",
            f"    let cell = {P}.host_handler_memory([",
            f"        {P}.HostAction.Reply("
            f"{P}.bytes_of_str(\"pong\")),",
            f"        {P}.HostAction.Continue,",
            "    ])",
            "    defer std.sync.Shared"
            ".release_mutex(move cell)",
            "    let channel = "
            "std.sync.Channel.new<str>(2)",
            "    defer std.sync.Channel.release"
            "(move channel)",
            "    let outcome = provide {",
            f"        {P}.HostHandler.Memory"
            f"(cell.share())",
            "    } {",
            "        scope {",
            "            all {",
            '                fx_wa_server("keepalive", '
            "channel)?,",
            "                fx_wa_keepalive_client"
            "(channel)?,",
            "            }",
            "        }",
            "    }",
            '    assert outcome.0.contains("reply=pong")',
            '    assert outcome.0.contains'
            '("ping=ping-iq")',
            '    assert outcome.1.contains("frames=2")',
            '    assert outcome.1.contains("replies=1")',
            '    assert outcome.1.contains("pings=1")',
            f"    let seen = {P}.host_handler_seen(cell)",
            "    assert seen.len() == 2",
            "    assert std.text.from_utf8_slice"
            '(seen[0])? == "hello"',
            "    assert std.text.from_utf8_slice"
            '(seen[1])? == "alive"',
            "}",
        ]
    if kind == "10ag.live" and case == 5:
        return [
            "provide { std.sys.Host } {",
            f"    let config = "
            f"{P}.wa_session_config_default()",
            '    config.urls = '
            '["ws://127.0.0.1:1/ws/chat"]',
            "    config.connect_budget_ms = 2000",
            "    config.handshake_timeout_ms = 2000",
            "    let device = fx_wa_device(false)?",
            "    let started = "
            "std.sys.Clock.now() / 1000000",
            "    let refused = try {",
            "        let (session, _outcome) =",
            f"            {P}.wa_session_connect_reconnect("
            f"config, device, 0, 2, [0])?",
            f"        {P}.wa_session_close(move session)",
            '        "ok"',
            "    } catch {",
            f"        error => {P}.WaNoiseError"
            f".code(error)",
            "    }",
            "    let elapsed = "
            "std.sys.Clock.now() / 1000000 - started",
            '    assert refused == "Transport"',
            "    assert elapsed >= 850 "
            "&& elapsed < 8000",
            "}",
        ]
    raise ValueError(f"unknown 10ag check {kind} {case}")
