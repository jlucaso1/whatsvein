#!/usr/bin/env python3
"""Harness generation for parcel 10 slice 10y checks.

Imported by run_checks.py; kinds are prefixed `10y.`.
Fixture data is fixtures/http_stream_live.json. The
fx10y_* loopback helpers come from the run_checks
prelude in the same harness.
"""

from __future__ import annotations

P = "parcel10_core"

OK2 = "HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\nok"

CASES = {
    1: (["HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked"
         "\r\n\r\n5\r\nhello\r\n6\r\n world\r\n0\r\n\r\n",
         OK2],
        "one", "stream_then_get", "4,4,3:hello world|200", 1),
    2: ([OK2,
         "HTTP/1.1 200 OK\r\nContent-Length: 11\r\n\r\n"
         "hello world"],
        "one", "get_then_stream", "200|4,4,3:hello world", 1),
    4: (["HTTP/1.1 500 Broken\r\nContent-Length: 10"
         "\r\n\r\n0123456789", OK2],
        "each", "stream_then_get", "4:0123|200", 1),
    5: (["HTTP/1.1 200 OK\r\n\r\nstreamed", OK2],
        "each", "stream_then_get", "4,4:streamed|200", 1),
    6: ([OK2,
         "HTTP/1.1 200 OK\r\nContent-Length: 5\r\n\r\nhello"],
        "each", "get_then_stream", "200|4,1:hello", 1),
    7: (["HTTP/1.1 100 Continue\r\n\r\n"
         "HTTP/1.1 200 OK\r\nContent-Length: 5\r\n\r\nhello",
         OK2],
        "one", "stream_then_get", "4,1:hello|200", 1),
}


def esc(s: str) -> str:
    return (s.replace("\\", "\\\\").replace('"', '\\"')
             .replace("$", "\\$").replace("\r", "\\r")
             .replace("\n", "\\n"))


def q(s) -> str:
    return f'"{esc(str(s))}"'


def live(case: int) -> list[str]:
    if case == 3:
        return [
            f"let config = {P}.http_transport_config_default()",
            "config.io_timeout_ms = 5000",
            "config.max_body_bytes = 4",
            "provide { std.sys.Host, std.tasks.PoolTasks } {",
            "    let (_seen, result, idle) = fx10y_run(["
            + q("HTTP/1.1 200 OK\r\nContent-Length: 100"
                "\r\n\r\n0123456789")
            + "], \"cap\", \"stream_only\", config)",
            "    assert result == \"4:0123\"",
            "    assert idle == 0",
            "}",
        ]
    if case == 8:
        return [
            "let cell = "
            f"{P}.http_pool_live_new()",
            "provide {",
            "    std.sys.Host,",
            f"    {P}.HttpStream.Live("
            f"{P}.http_transport_config_default(),"
            " cell.share()),",
            "} {",
            "    let refused = try {",
            f"        let _chunks = {P}.http_stream_download(",
            f"            {P}.http_request_post("
            "\"http://127.0.0.1:1/x\"), 4)?",
            "        \"ok\"",
            "    } catch {",
            f"        e => {P}.HttpError.message(e)",
            "    }",
            "    assert refused == \"Streaming only "
            "supports GET, got: POST\"",
            f"    {P}.http_pool_live_release(move cell)",
            "}",
        ]
    responses, serve, client, result, idle = CASES[case]
    lines = [
        f"let config = {P}.http_transport_config_default()",
        "config.io_timeout_ms = 5000",
    ]
    if case == 4:
        lines.append("config.error_body_cap = 4")
    lines += [
        "provide { std.sys.Host, std.tasks.PoolTasks } {",
        "    let (seen, result, idle) = fx10y_run(["
        + ", ".join(q(r) for r in responses)
        + f"], \"{serve}\", \"{client}\", config)",
        f"    assert result == {q(result)}",
        f"    assert idle == {idle}",
    ]
    if case == 1:
        lines += [
            f"    assert !{P}.http_ascii_lower(seen)"
            ".contains(\"connection: close\")",
        ]
    lines.append("}")
    return lines


def pure(fx) -> list[str]:
    lines = [
        f"assert {P}.HTTP_INPUT_BUFFER_BYTES"
        f" == {fx['buffer_bytes']}",
        f"assert {P}.http_streaming_method_gate(\"GET\")"
        " == \"Ok\"",
        f"assert {P}.http_streaming_method_gate(\"POST\")"
        " == \"StreamingUnsupportedMethod:POST\"",
        f"assert {P}.http_streaming_error_message(\"POST\")"
        " == \"Streaming only supports GET, got: POST\"",
    ]
    for minor, headers, reusable in fx["reusable"]:
        header_lit = ", ".join(
            f"{P}.HttpHeader {{ name: {q(name)},"
            f" value: {q(value)} }}"
            for name, value in headers)
        lines += [
            f"let head = {P}.HttpResponseHead {{",
            "    status_code: 200,",
            f"    headers: [{header_lit}],",
            "}",
            f"assert {P}.http_head_reusable(head, {minor})"
            f" == {'true' if reusable else 'false'}",
        ]
    return lines


def gen_10y(fx, check):
    kind, case = check["kind"], check["case"]
    if kind == "10y.pure":
        return pure(fx)
    if kind == "10y.live":
        return live(case)
    if kind == "invariant.10y.supports_streaming":
        return [
            f"assert {P}.http_pooled_supports_streaming()",
            f"assert {P}.http_pooled_supports_upload_streaming()",
        ]
    raise AssertionError(kind)
