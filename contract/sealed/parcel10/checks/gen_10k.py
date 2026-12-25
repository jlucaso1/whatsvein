#!/usr/bin/env python3
"""Harness generation for parcel 10 slice 10k checks.

Imported by run_checks.py; kinds are prefixed `10k.`. Fixture data
is fixtures/http_transport.json. The fx_http_* loopback helpers
come from the run_checks prelude in the same harness.
"""

from __future__ import annotations

P = "parcel10_core"


def esc(s: str) -> str:
    return (s.replace("\\", "\\\\").replace('"', '\\"')
             .replace("$", "\\$").replace("\n", "\\n")
             .replace("\t", "\\t").replace("\r", "\\r"))


def q(s) -> str:
    return f'"{esc(str(s))}"'


def b(v) -> str:
    return "true" if v else "false"


def headers_lit(headers) -> str:
    items = ", ".join(
        f"{P}.HttpHeader {{ name: {q(name)}, value: {q(value)} }}"
        for name, value in headers)
    return f"[{items}]"


def opt_bytes_lit(text) -> str:
    if text is None:
        return "Option.None"
    return f"Option.Some({P}.bytes_of_str({q(text)}))"


def gen_10k(fx, check):
    kind, case = check["kind"], check["case"]
    if kind == "10k.constants":
        return [
            f"assert {P}.HTTP_DEFAULT_MAX_BODY_BYTES == 2147483648",
            f"assert {P}.HTTP_ERROR_BODY_CAP == 65536",
            f"assert {P}.HTTP_CONNECT_TIMEOUT_MS == 10000",
            f"let config = {P}.http_transport_config_default()",
            "assert config.max_body_bytes == 2147483648",
            "assert config.error_body_cap == 65536",
            "assert config.connect_timeout_ms == 10000",
            "assert config.io_timeout_ms == 0",
        ]
    if kind == "10k.url":
        c = fx["url"]["ok"][case]
        return [
            f"let url = {P}.http_url_parse({q(c['input'])})?",
            f"assert url.tls == {b(c['tls'])}",
            f"assert url.host == {q(c['host'])}",
            f"assert url.port == {c['port']}",
            f"assert url.target == {q(c['target'])}",
            f"assert url.host_header == {q(c['host_header'])}",
        ]
    if kind == "10k.url_error":
        c = fx["url"]["errors"][case]
        return [
            f"let outcome = try {{ let _u = {P}.http_url_parse({q(c['input'])})?; \"ok\" }} catch {{ e => {P}.HttpError.message(e) }}",
            f"assert outcome == {q(c['want'])}",
        ]
    if kind == "10k.encode":
        c = fx["encode"][case]
        request = (
            f"{P}.HttpRequest {{ url: {q(c['url'])}, "
            f"method: {q(c['method'])}, "
            f"headers: {headers_lit(c['headers'])}, "
            f"body: {opt_bytes_lit(c['body'])} }}")
        encode = (f"{P}.http_wire_encode({request}, "
                  f"{opt_bytes_lit(c['upload'])}, {c['upload_length']})")
        if c["want"].startswith("error:"):
            return [
                f"let outcome = try {{ let _w = {encode}?; \"ok\" }} "
                f"catch {{ e => {P}.HttpError.message(e) }}",
                f"assert outcome == {q(c['want'][6:])}",
            ]
        return [
            f"let wire = {encode}?",
            f"assert std.text.from_utf8_slice(wire)? == {q(c['want'])}",
        ]
    if kind == "10k.head":
        c = fx["head"]["ok"][case]
        lines = [
            f"let outcome = {P}.http_response_head_parse({P}.bytes_of_str({q(c['input'])}))?",
            "match outcome {",
            "    " + f"{P}.HttpHeadOutcome.Head {{ head, consumed }} => {{",
            f"        assert head.status_code == {c['status']}",
            f"        assert consumed == {c['consumed']}",
            f"        assert head.headers.len() == {len(c['headers'])}",
        ]
        for i, (name, value) in enumerate(c["headers"]):
            lines.append(
                f"        assert head.headers[{i}].name == {q(name)}")
            lines.append(
                f"        assert head.headers[{i}].value == {q(value)}")
        lines += [
            "    },",
            f"    {P}.HttpHeadOutcome.NeedMore => assert false,",
            "}",
        ]
        return lines
    if kind == "10k.head_need_more":
        c = fx["head"]["need_more"][case]
        return [
            f"let outcome = {P}.http_response_head_parse({P}.bytes_of_str({q(c)}))?",
            "match outcome {",
            f"    {P}.HttpHeadOutcome.NeedMore => {{}},",
            f"    {P}.HttpHeadOutcome.Head {{ .. }} => assert false,",
            "}",
        ]
    if kind == "10k.head_error":
        c = fx["head"]["errors"][case]
        return [
            f"let outcome = try {{ let _o = {P}.http_response_head_parse({P}.bytes_of_str({q(c['input'])}))?; \"ok\" }} catch {{ e => {P}.HttpError.message(e) }}",
            f"assert outcome == {q(c['want'])}",
        ]
    if kind == "10k.framing":
        c = fx["framing"][case]
        head = (f"{P}.HttpResponseHead {{ status_code: {c['status']}, "
                f"headers: {headers_lit(c['headers'])} }}")
        if c["want"].startswith("error:"):
            return [
                f"let outcome = try {{ let _f = {P}.http_body_framing({head})?; \"ok\" }} catch {{ e => {P}.HttpError.message(e) }}",
                f"assert outcome == {q(c['want'][6:])}",
            ]
        return [
            f"let framing = {P}.http_body_framing({head})?",
            "let rendered = match framing {",
            f"    {P}.HttpBodyFraming.NoBody => \"NoBody\",",
            f"    {P}.HttpBodyFraming.Length(value) => \"Length:${{value}}\",",
            f"    {P}.HttpBodyFraming.Chunked => \"Chunked\",",
            f"    {P}.HttpBodyFraming.Close => \"Close\",",
            "}",
            f"assert rendered == {q(c['want'])}",
        ]
    if kind == "10k.exchange":
        c = fx["exchange"][case]
        max_body = c["max_body"] or 2147483648
        error_cap = c["error_cap"] or 65536
        lines = [
            f"let config = {P}.HttpTransportConfig {{ max_body_bytes: {max_body}, error_body_cap: {error_cap}, connect_timeout_ms: 10000, io_timeout_ms: 0, trust_roots_der: [] }}",
            f"let exchange = {P}.http_exchange_new({P}.http_request_get(\"http://example.com/\"), Option.None, 0, config)?",
            "let outcome = try {",
        ]
        for chunk in c["chunks"]:
            lines.append(
                f"    {P}.http_exchange_feed(mut exchange, "
                f"{P}.bytes_of_str({q(chunk)}))?")
        if c["eof"]:
            lines.append(f"    {P}.http_exchange_eof(mut exchange)?")
        lines += [
            "    match exchange.response {",
            "        Option.Some(response) => {",
            "            let body_text = std.text.from_utf8_slice(response.body) ?? \"<binary>\"",
            "            \"${response.status_code}:${body_text}\"",
            "        },",
            "        Option.None => \"<none>\",",
            "    }",
            f"}} catch {{ e => \"error:${{{P}.HttpError.message(e)}}\" }}",
            f"assert outcome == {q(c['want'])}",
        ]
        return lines
    if kind == "invariant.10k.chunked_bytewise":
        wire = ("HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n"
                "\r\n5\r\nhello\r\n6\r\n world\r\n0\r\n\r\n")
        return [
            f"let config = {P}.http_transport_config_default()",
            f"let exchange = {P}.http_exchange_new({P}.http_request_get(\"http://example.com/\"), Option.None, 0, config)?",
            f"let wire = {P}.bytes_of_str({q(wire)})",
            "for i in 0..wire.len() {",
            f"    {P}.http_exchange_feed(mut exchange, wire.slice(i, i + 1))?",
            "}",
            "match exchange.response {",
            "    Option.Some(response) => {",
            "        assert response.status_code == 200",
            "        assert std.text.from_utf8_slice(response.body)? "
            "== \"hello world\"",
            "    },",
            "    Option.None => assert false,",
            "}",
        ]
    if kind == "10k.error_taxonomy":
        return [
            f"let timeout = {P}.http_error_from_io_kind(\"TimedOut\", \"slow\")",
            f"assert {P}.http_error_is_timeout(timeout)",
            f"assert {P}.HttpError.code(timeout) == \"Timeout\"",
            f"assert {P}.HttpError.message(timeout) == "
            "\"HTTP request timed out: slow\"",
            f"let refused = {P}.http_error_from_io_kind(\"ConnectionRefused\", \"no\")",
            f"assert !{P}.http_error_is_timeout(refused)",
            f"assert {P}.HttpError.code(refused) == \"Adapter\"",
            f"assert {P}.http_status_is_success(200)",
            f"assert {P}.http_status_is_success(299)",
            f"assert !{P}.http_status_is_success(300)",
            f"assert {P}.http_status_is_interim(100)",
            f"assert !{P}.http_status_is_interim(101)",
        ]
    if kind == "10k.live_loopback":
        return [
            "provide { std.sys.Host, std.tasks.PoolTasks, "
            f"{P}.HttpClient.Live({P}.HttpTransportConfig {{ max_body_bytes: 2147483648, error_body_cap: 65536, connect_timeout_ms: 10000, io_timeout_ms: 10000, trust_roots_der: [] }}) }} {{",
            f"    assert {P}.http_supports_upload_streaming()",
            f"    assert !{P}.http_supports_streaming()",
            "    let outcome = fx_http_loopback("
            "\"HTTP/1.1 200 OK\\r\\nTransfer-Encoding: chunked\\r\\n"
            "\\r\\n5\\r\\nhello\\r\\n0\\r\\n\\r\\n\", \"/media?a=b\")?",
            "    assert outcome.0.status_code == 200",
            "    assert std.text.from_utf8_slice(outcome.0.body)? "
            "== \"hello\"",
            "    assert outcome.1.starts_with("
            "\"GET /media?a=b HTTP/1.1\\r\\n\")",
            "    let missing = fx_http_loopback("
            "\"HTTP/1.1 404 Not Found\\r\\nContent-Length: 4\\r\\n"
            "\\r\\nnope\", \"/gone\")?",
            "    assert missing.0.status_code == 404",
            "    assert std.text.from_utf8_slice(missing.0.body)? "
            "== \"nope\"",
            "}",
        ]
    if kind == "10k.live_upload":
        return [
            "provide { std.sys.Host, std.tasks.PoolTasks, "
            f"{P}.HttpClient.Live({P}.HttpTransportConfig {{ max_body_bytes: 2147483648, error_body_cap: 65536, connect_timeout_ms: 10000, io_timeout_ms: 10000, trust_roots_der: [] }}) }} {{",
            "    let outcome = fx_http_loopback_upload()?",
            "    assert outcome.0.status_code == 200",
            "    assert outcome.1.contains(\"content-length: 7\\r\\n\")",
            "    assert outcome.1.ends_with(\"payload\")",
            f"    assert !{P}.http_ascii_lower(outcome.1)"
            ".contains(\"transfer-encoding\")",
            "}",
        ]
    return None
