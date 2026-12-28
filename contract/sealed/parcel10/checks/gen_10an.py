#!/usr/bin/env python3
"""Harness generation for parcel 10 slice 10an checks.

Imported by run_checks.py; kinds are prefixed `10an.`.
Fixture data is fixtures/client_owner.json. The fx_an_*
helpers come from the run_checks prelude: a fake peer
over a real socket and Noise session driving the
single-owner WaClient in repeated one-frame pumps, with
real Signal on both ends. No real account or endpoint.
"""

from __future__ import annotations

P = "parcel10_core"


def q(s) -> str:
    return '"' + str(s).replace("\\", "\\\\").replace(
        '"', '\\"').replace("$", "\\$") + '"'


def body(case, fx):
    entry = fx["cases"][case]
    if entry["mode"] == "config-defaults":
        return [
            "let config = "
            f"{P}.wa_client_config_default(",
            f"    {P}.sqlite_config_default(\"unused.db\"),",
            f"    {P}.DmPipelineConfig {{",
            "        own_pn: fx_am_jid("
            "\"5511000000000:4@s.whatsapp.net\"),",
            "        active: true, pad: 7,",
            "    },",
            f"    {P}.DmFanoutContext {{",
            "        chat: fx_am_jid("
            "\"5511999999999@s.whatsapp.net\"),",
            "        recipient_targets: [],",
            "        own_targets: [],",
            "        own_lid: Option.None, now_ms: 0,",
            "    }, fx_wa_fill64(22))",
            # QR payloads are pairing secrets: never
            # surfaced unless the owner opts in.
            "assert !config.show_qr_payload",
            "assert config.reply_id_prefix == \"WV-\"",
            "assert config.retry_timeout_ms == 30000",
            "assert config.keepalive.is_none()",
            "assert config.pair_code_phone == \"\"",
        ]
    if entry["mode"] == "report-summary":
        return [
            f"let report = {P}.WaClientReport {{",
            "    frames: 2, qr_refs: 2,",
            "    qr_codes: "
            "[\"ref-alpha,noise,identity,secret,1\"],",
            "    paired: false,",
            "    pair_code_flow: \"WaitingPrimaryHello\",",
            "    pair_errors: 0,",
            "    expect_disconnect: false,",
            "    post_auth: \"\", connected: false,",
            "    success_ignored: 0, messages: 0,",
            "    outcomes: [], other: 0,",
            "    decode_failures: 0, sent: 1,",
            "    closed: false, timed_out: false,",
            "    retry_pending: 0, pdo_pending: 0,",
            "    retry_sent: 0, pdo_sent: 0, pings: 0,",
            "}",
            "let summary = report.summary()",
            "assert summary.contains(\"qr=2\")",
            "assert !summary.contains(\"ref-alpha\")",
            "assert !summary.contains(\"secret\")",
            "assert !summary.contains(\"ABCD2345\")",
        ]
    lines = [
        "provide { std.sys.Host, std.tasks.PoolTasks } {",
        f"    let outcome = fx_an_run({q(entry['mode'])})?",
    ]
    for marker in entry["server_contains"]:
        lines.append(
            f"    assert outcome.0.contains({q(marker)})")
    for marker in entry["client_contains"]:
        lines.append(
            f"    assert outcome.1.contains({q(marker)})")
    for marker in entry["client_excludes"]:
        lines.append(
            f"    assert !outcome.1.contains({q(marker)})")
    lines.append("}")
    return lines


def gen_10an(fx, check):
    if check["kind"] != "10an.body":
        raise AssertionError(check["kind"])
    return body(check["case"], fx)
