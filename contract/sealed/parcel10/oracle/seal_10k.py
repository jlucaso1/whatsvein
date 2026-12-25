#!/usr/bin/env python3
"""Append sealed parcel 10 slice 10k fixtures and checks, then reseal.

Provenance: rules transcribed from the whatsapp-rust oracle at
162a04aa152007cdb9f7fe817dfd8aa6381cc9d2 (wacore/src/net.rs
HttpClient contract and http_clients/ureq-client/src/lib.rs:
GET/POST only, upload POST with explicit content-length,
redirects never followed, non-2xx returned as responses, 2 GiB
success body cap, 64 KiB best-effort error body, 10 s connect
budget, timeout taxonomy). The oracle was read, not executed.
Expected values are computed here from those rules and HTTP/1.1
framing, independently of the candidate. Run after seal.py,
seal10b.py, seal_10e.py, seal_10f.py, seal_10g.py, seal_10h.py,
seal_10i.py and seal_10j.py; idempotent (10k checks are stripped
and re-added).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONTRACT = HERE.parent
SKIP_DIRS = {"target", ".oracle-target", "__pycache__", ".blood", ".git"}
ORACLE_PIN = "162a04aa152007cdb9f7fe817dfd8aa6381cc9d2"


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n",
                    encoding="utf-8")


def url_fixture():
    ok = [
        ("https://web.whatsapp.com/ws/chat", True, "web.whatsapp.com",
         443, "/ws/chat", "web.whatsapp.com"),
        ("http://127.0.0.1:8080/a?b=c#frag", False, "127.0.0.1",
         8080, "/a?b=c", "127.0.0.1:8080"),
        ("https://Example.COM:8443/", True, "example.com",
         8443, "/", "example.com:8443"),
        ("http://example.com", False, "example.com", 80, "/",
         "example.com"),
        ("http://[::1]:8080/x", False, "::1", 8080, "/x", "[::1]:8080"),
        ("https://[2001:db8::1]/y?z", True, "2001:db8::1", 443,
         "/y?z", "[2001:db8::1]"),
        ("http://example.com:80/a", False, "example.com", 80, "/a",
         "example.com"),
        ("https://example.com/a%20b?x=%2F", True, "example.com", 443,
         "/a%20b?x=%2F", "example.com"),
    ]
    errors = [
        ("ftp://example.com/", "unsupported URL scheme: ftp"),
        ("example.com/path", "URL has no scheme: example.com/path"),
        ("https:///path", "URL has no host: https:///path"),
        ("https://user@example.com/", "URL userinfo is not supported"),
        ("http://example.com:0/", "invalid URL port: http://example.com:0/"),
        ("http://example.com:99999/",
         "invalid URL port: http://example.com:99999/"),
        ("http://example.com:abc/",
         "invalid URL port: http://example.com:abc/"),
        ("http://[::1", "invalid URL host: http://[::1"),
        ("http://exa mple.com/", "invalid URL: http://exa mple.com/"),
    ]
    return {
        "ok": [{"input": u, "tls": t, "host": h, "port": p,
                "target": target, "host_header": hh}
               for u, t, h, p, target, hh in ok],
        "errors": [{"input": u, "want": w} for u, w in errors],
    }


def encode_fixture():
    cases = [
        # method, url, headers, body, upload, upload_length, want
        ("GET", "http://example.com/a?b=c", [], None, None, 0,
         "GET /a?b=c HTTP/1.1\r\nhost: example.com\r\n"
         "connection: close\r\n\r\n"),
        ("GET", "https://web.whatsapp.com/media",
         [["Origin", "https://web.whatsapp.com"]], "ignored", None, 0,
         "GET /media HTTP/1.1\r\nhost: web.whatsapp.com\r\n"
         "Origin: https://web.whatsapp.com\r\nconnection: close\r\n\r\n"),
        ("POST", "https://example.com/reg", [["Content-Type", "text/plain"]],
         "a=1", None, 0,
         "POST /reg HTTP/1.1\r\nhost: example.com\r\n"
         "Content-Type: text/plain\r\ncontent-length: 3\r\n"
         "connection: close\r\n\r\n" "a=1"),
        ("POST", "http://example.com/empty", [], None, None, 0,
         "POST /empty HTTP/1.1\r\nhost: example.com\r\n"
         "content-length: 0\r\nconnection: close\r\n\r\n"),
        ("POST", "http://example.com/up",
         [["content-length", "999"], ["Host", "evil.example"],
          ["Connection", "keep-alive"]],
         "request-body-ignored", "payload", 7,
         "POST /up HTTP/1.1\r\nhost: example.com\r\n"
         "content-length: 7\r\nconnection: close\r\n\r\npayload"),
        ("PATCH", "http://example.com/", [], None, None, 0,
         "error:Unsupported HTTP method: PATCH"),
        ("GET", "http://example.com/", [], None, "x", 1,
         "error:Upload streaming only supports POST, got: GET"),
        ("POST", "http://example.com/", [], None, "abc", 7,
         "error:upload body length 3 does not match declared 7"),
        ("GET", "http://example.com/", [["bad header", "v"]], None,
         None, 0, "error:invalid header name: bad header"),
        ("GET", "http://example.com/", [["X-Test", "a\r\nInjected: 1"]],
         None, None, 0, "error:invalid header value for: X-Test"),
    ]
    return [{"method": m, "url": u, "headers": h, "body": b,
             "upload": up, "upload_length": n, "want": w}
            for m, u, h, b, up, n, w in cases]


def head_fixture():
    ok = [
        ("HTTP/1.1 200 OK\r\nContent-Length: 5\r\nX-A: 1\r\n\r\nhello",
         200, [["Content-Length", "5"], ["X-A", "1"]], 46),
        ("HTTP/1.0 404 Not Found\r\n\r\n", 404, [], 26),
        ("HTTP/1.1 302 Found\r\nLocation: https://other.example/\r\n"
         "Content-Length: 0\r\n\r\n",
         302, [["Location", "https://other.example/"],
               ["Content-Length", "0"]], 75),
        ("HTTP/1.1 200 OK\r\nX-Padded:   spaced \t \r\n\r\n",
         200, [["X-Padded", "spaced"]], 42),
    ]
    need_more = [
        "",
        "HTTP/1.1 200 OK\r\nContent-Length: 5\r\n",
        "HTTP/1.1 200 OK\r\nContent-Length: 5\r\n\r",
    ]
    errors = [
        ("HELLO\r\n\r\n",
         "malformed response status line: HELLO"),
        ("HTTP/2 200 OK\r\n\r\n",
         "unsupported HTTP version: HTTP/2 200 OK"),
        ("HTTP/1.1 20X OK\r\n\r\n",
         "malformed response status line: HTTP/1.1 20X OK"),
        ("HTTP/1.1 200 OK\r\nnot-a-header\r\n\r\n",
         "malformed response header: not-a-header"),
        ("HTTP/1.1 200 OK\r\nBad Name: v\r\n\r\n",
         "malformed response header: Bad Name: v"),
    ]
    return {
        "ok": [{"input": i, "status": s, "headers": h, "consumed": c}
               for i, s, h, c in ok],
        "need_more": need_more,
        "errors": [{"input": i, "want": w} for i, w in errors],
    }


def framing_fixture():
    cases = [
        (200, [["Content-Length", "5"]], "Length:5"),
        (200, [["Transfer-Encoding", "chunked"]], "Chunked"),
        (200, [["Transfer-Encoding", "gzip, chunked"],
               ["Content-Length", "5"]], "Chunked"),
        (200, [], "Close"),
        (204, [["Content-Length", "5"]], "NoBody"),
        (304, [["Content-Length", "5"]], "NoBody"),
        (100, [], "NoBody"),
        (200, [["Content-Length", "5"], ["Content-Length", "5"]],
         "Length:5"),
        (200, [["Content-Length", "5, 5"]], "Length:5"),
        (200, [["Content-Length", "5"], ["Content-Length", "6"]],
         "error:conflicting content-length headers"),
        (200, [["Content-Length", "abc"]],
         "error:invalid content-length: abc"),
        (200, [["Content-Length", ""]],
         "error:invalid content-length: "),
        (404, [["Content-Length", "0"]], "Length:0"),
    ]
    return [{"status": s, "headers": h, "want": w} for s, h, w in cases]


def exchange_fixture():
    # chunks, eof, max_body, error_cap, want (status:body or error:)
    cases = [
        (["HTTP/1.1 200 OK\r\nContent-Length: 5\r\n\r\nhello"],
         False, 0, 0, "200:hello"),
        (["HTTP/1.1 200 OK\r\nContent-", "Length: 5\r\n\r\nhe", "llo"],
         False, 0, 0, "200:hello"),
        (["HTTP/1.1 100 Continue\r\n\r\n",
          "HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\nok"],
         False, 0, 0, "200:ok"),
        (["HTTP/1.1 302 Found\r\nLocation: https://other.example/\r\n"
          "Content-Length: 2\r\n\r\ngo"],
         False, 0, 0, "302:go"),
        (["HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n"
          "5\r\nhello\r\n6;ext=1\r\n world\r\n0\r\nX-T: 1\r\n\r\n"],
         False, 0, 0, "200:hello world"),
        (["HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n"
          "5\r\nhel", "lo\r", "\n0\r\n\r\n"],
         False, 0, 0, "200:hello"),
        (["HTTP/1.0 200 OK\r\n\r\nstreamed"], True, 0, 0,
         "200:streamed"),
        (["HTTP/1.1 404 Not Found\r\nContent-Length: 4\r\n\r\nnope"],
         False, 0, 0, "404:nope"),
        (["HTTP/1.1 500 Broken\r\nContent-Length: 10\r\n\r\n0123456789"],
         False, 4, 65536, "500:0123"),
        (["HTTP/1.1 500 Broken\r\nContent-Length: 10\r\n\r\n0123"],
         True, 0, 0, "500:0123"),
        (["HTTP/1.1 200 OK\r\nContent-Length: 5\r\n\r\nhello"],
         False, 4, 65536, "error:response body exceeds 4 bytes"),
        (["HTTP/1.1 200 OK\r\nContent-Length: 5\r\n\r\nhel"],
         True, 0, 0,
         "error:response body truncated by end of stream"),
        (["HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n"
          "zz\r\nhello\r\n"],
         False, 0, 0, "error:invalid chunk size: zz"),
        (["HTTP/1.1 204 No Content\r\nContent-Length: 5\r\n\r\n"],
         False, 0, 0, "204:"),
        ([], True, 0, 0,
         "error:connection closed before response head"),
        (["HTTP/1.1 200 OK\r\nContent-Length: 0\r\n\r\n"],
         False, 0, 0, "200:"),
        (["HTTP/1.1 401 Unauthorized\r\nTransfer-Encoding: chunked\r\n"
          "\r\na\r\n0123456789\r\n0\r\n\r\n"],
         False, 0, 4, "401:0123"),
    ]
    return [{"chunks": c, "eof": e, "max_body": m, "error_cap": cap,
             "want": w} for c, e, m, cap, w in cases]


def fixture():
    return {
        "url": url_fixture(),
        "encode": encode_fixture(),
        "head": head_fixture(),
        "framing": framing_fixture(),
        "exchange": exchange_fixture(),
    }


def build_checks(fx):
    checks = []

    def add(kind, case, desc):
        checks.append({"kind": kind, "case": case, "desc": desc})

    add("10k.constants", None, "http transport constants and config")
    for i in range(len(fx["url"]["ok"])):
        add("10k.url", i, "http url parse")
    for i in range(len(fx["url"]["errors"])):
        add("10k.url_error", i, "http url parse error")
    for i in range(len(fx["encode"])):
        add("10k.encode", i, "http wire request encode")
    for i in range(len(fx["head"]["ok"])):
        add("10k.head", i, "http response head parse")
    for i in range(len(fx["head"]["need_more"])):
        add("10k.head_need_more", i, "http response head incomplete")
    for i in range(len(fx["head"]["errors"])):
        add("10k.head_error", i, "http response head error")
    for i in range(len(fx["framing"])):
        add("10k.framing", i, "http body framing decision")
    for i in range(len(fx["exchange"])):
        add("10k.exchange", i, "http exchange state machine")
    add("invariant.10k.chunked_bytewise", None,
        "chunked exchange fed one byte at a time")
    add("10k.error_taxonomy", None, "http error timeout taxonomy")
    add("10k.live_loopback", None, "live http transport loopback")
    add("10k.live_upload", None, "live http upload loopback")
    return checks


def main() -> int:
    fx = fixture()
    write_json(CONTRACT / "fixtures" / "http_transport.json", fx)
    data = json.loads((CONTRACT / "checks.json").read_text())
    base = [c for c in data["checks"]
            if not c["kind"].startswith(("10k.", "invariant.10k."))]
    new = build_checks(fx)
    checks = base + new
    for i, c in enumerate(checks):
        c["id"] = f"P10-{i + 1:03d}"
    slice_name = data.get("slice", "10a+10b+10c+10d")
    if "10k" not in slice_name:
        slice_name = slice_name + "+10k"
    write_json(CONTRACT / "checks.json",
               {"parcel": "parcel10", "slice": slice_name,
                "oracle_pin": ORACLE_PIN, "blood": "0.0.22",
                "count": len(checks), "checks": checks})
    lines = [f"# Parcel 10 slices {slice_name} sealed checks", "",
             f"{len(checks)} checks. Oracle pin `{ORACLE_PIN}`.", ""]
    lines += [f"- {c['id']} {c['kind']} {c['case']}: {c['desc']}"
              for c in checks]
    (CONTRACT / "checks.md").write_text("\n".join(lines) + "\n",
                                        encoding="utf-8")
    entries = []
    for path in sorted(CONTRACT.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(CONTRACT)
        if any(part in SKIP_DIRS for part in rel.parts):
            continue
        if rel.as_posix() in ("MANIFEST.json", "MANIFEST.sha256"):
            continue
        entries.append({"path": rel.as_posix(),
                        "bytes": path.stat().st_size,
                        "sha256": hashlib.sha256(
                            path.read_bytes()).hexdigest()})
    manifest = {"parcel": "parcel10", "slice": slice_name,
                "blood": "0.0.22", "oracle_pin": ORACLE_PIN,
                "checks": ["checks/run_checks.py"],
                "file_count": len(entries), "files": entries}
    write_json(CONTRACT / "MANIFEST.json", manifest)
    sha_lines = [f"{e['sha256']}  {e['path']}" for e in entries]
    sha_lines.append(
        f"{hashlib.sha256((CONTRACT / 'MANIFEST.json').read_bytes()).hexdigest()}"
        "  MANIFEST.json")
    (CONTRACT / "MANIFEST.sha256").write_text(
        "\n".join(sorted(sha_lines,
                         key=lambda line: line.split("  ", 1)[1])) + "\n",
        encoding="utf-8")
    print(f"sealed parcel10 slices {slice_name}: {len(checks)} checks "
          f"({len(new)} in 10k), {len(entries)} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
