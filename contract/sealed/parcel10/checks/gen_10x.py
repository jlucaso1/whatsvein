#!/usr/bin/env python3
"""Harness generation for parcel 10 slice 10x checks.

Imported by run_checks.py; kinds are prefixed `10x.`.
Fixture data is fixtures/host_orchestration.json. The
fx_host_* loopback helpers come from the run_checks
prelude in the same harness.
"""

from __future__ import annotations

P = "parcel10_core"
CFG = (f"{P}.HttpTransportConfig {{ max_body_bytes: 2147483648, "
       "error_body_cap: 65536, connect_timeout_ms: 10000, "
       "io_timeout_ms: 10000, trust_roots_der: [] }")


def pool_case(responses, bodies, accepts):
    items = ", ".join(
        '"' + r.replace("\\", "\\\\").replace('"', '\\"')
        .replace("\r", "\\r").replace("\n", "\\n") + '"'
        for r in responses)
    return [
        f"let cell = {P}.http_pool_live_new()",
        "provide { std.sys.Host, std.tasks.PoolTasks, "
        f"{P}.HttpClient.Pooled({CFG}, cell.share()) }} {{",
        "    defer std.sync.Shared.release_mutex_with(move cell) { move entries =>",
        f"        {P}.http_pool_live_close_entries(move entries)",
        "    }",
        f"    let outcome = fx_host_pool_exchange([{items}], 2, cell)?",
        f'    assert outcome.0 == "{bodies}"',
        f"    assert outcome.1 == {accepts}",
        "}",
    ]


def gen_10x(fx, check):
    kind, case = check["kind"], check["case"]
    if kind == "10x.wire":
        return [
            f"let config = {P}.http_transport_config_default()",
            f"let wire = {P}.http_wire_encode_mode("
            f"{P}.http_request_get(\"http://example.com/a\"), "
            "Option.None, 0, true)?",
            "assert std.text.from_utf8_slice(wire)? "
            "== \"GET /a HTTP/1.1\\r\\nhost: example.com\\r\\n\\r\\n\"",
            f"let framed = {P}.http_exchange_new_mode("
            f"{P}.http_request_get(\"http://example.com/\"), "
            "Option.None, 0, config, true)?",
            f"{P}.http_exchange_feed(mut framed, {P}.bytes_of_str("
            "\"HTTP/1.1 200 OK\\r\\nContent-Length: 2\\r\\n\\r\\nok\"))?",
            "assert framed.received_any && !framed.eof_completed",
            f"assert {P}.http_exchange_reusable(framed)",
            f"let closing = {P}.http_exchange_new_mode("
            f"{P}.http_request_get(\"http://example.com/\"), "
            "Option.None, 0, config, true)?",
            f"{P}.http_exchange_feed(mut closing, {P}.bytes_of_str("
            "\"HTTP/1.1 200 OK\\r\\nContent-Length: 2\\r\\n"
            "Connection: keep-alive, close\\r\\n\\r\\nok\"))?",
            f"assert !{P}.http_exchange_reusable(closing)",
            f"let streamed = {P}.http_exchange_new_mode("
            f"{P}.http_request_get(\"http://example.com/\"), "
            "Option.None, 0, config, true)?",
            f"{P}.http_exchange_feed(mut streamed, {P}.bytes_of_str("
            "\"HTTP/1.1 200 OK\\r\\n\\r\\nstreamed\"))?",
            f"{P}.http_exchange_eof(mut streamed)?",
            "assert streamed.eof_completed",
            f"assert !{P}.http_exchange_reusable(streamed)",
        ]
    if kind == "10x.pool_reuse":
        return pool_case(fx["reuse"]["responses"],
                         fx["reuse"]["bodies"],
                         fx["reuse"]["accepts"])
    if kind == "10x.pool_close":
        return pool_case(fx["close"]["responses"],
                         fx["close"]["bodies"],
                         fx["close"]["accepts"])
    if kind == "10x.pool_stale":
        return pool_case(fx["stale"]["responses"],
                         fx["stale"]["bodies"],
                         fx["stale"]["accepts"])
    if kind == "10x.pump":
        return [
            f"let cell = {P}.host_handler_memory(["
            f"{P}.HostAction.Reply({P}.bytes_of_str(\"pong\")), "
            f"{P}.HostAction.Continue, {P}.HostAction.Stop])",
            "defer std.sync.Shared.release_mutex(move cell)",
            "provide { std.sys.Host, std.tasks.PoolTasks, "
            f"{P}.HostHandler.Memory(cell.share()) }} {{",
            "    let channel = std.sync.Channel.new<str>(2)",
            "    defer std.sync.Channel.release(move channel)",
            "    let outcome = scope {",
            "        all {",
            "            fx_host_pump_peer(channel)?,",
            "            fx_host_pump_client(channel)?,",
            "        }",
            "    }",
            f"    assert {P}.host_pump_report_summary(outcome.1) "
            "== \"frames=3;replies=1;stopped=true;eof=false\"",
            "    assert outcome.0.len() == 7",
            f"    let seen = {P}.host_handler_seen(cell)",
            "    assert seen.len() == 3",
            "    assert std.text.from_utf8_slice(seen[0])? "
            "== \"ping\"",
            "    assert std.text.from_utf8_slice(seen[2])? "
            "== \"stop\"",
            "}",
        ]
    if kind == "10x.frame":
        return [
            f"assert {P}.HOST_FRAME_MAX_SIZE == {fx['frame_max']}",
            f"assert {P}.host_frame_encode({P}.bytes_of_str(\"hi\"))? "
            "== [0, 0, 2, 104, 105]",
            f"assert {P}.host_frame_encode([])? == [0, 0, 0]",
            "let refused = try {",
            f"    let _f = {P}.host_frame_encode("
            "std.bytes.Bytes.into_vec("
            "std.bytes.Bytes.zeroed(16777216)))?",
            "    \"ok\"",
            "} catch {",
            f"    e => {P}.HostError.code(e)",
            "}",
            "assert refused == \"FrameTooLarge\"",
        ]
    if kind == "invariant.10x.pool_bounds":
        return [
            f"assert {P}.HTTP_MAX_IDLE_CONNECTIONS "
            f"== {fx['max_idle']}",
            f"assert {P}.HTTP_MAX_IDLE_PER_HOST "
            f"== {fx['max_idle_per_host']}",
            f"assert {P}.HTTP_MAX_IDLE_AGE_MS "
            f"== {fx['max_idle_age_ms']}",
            "provide { std.sys.Host } {",
            f"    let cell = {P}.http_pool_live_new()",
            f"    assert {P}.http_pool_live_idle(cell) == 0",
            f"    {P}.http_pool_live_release(move cell)",
            "}",
        ]
    raise AssertionError(kind)
