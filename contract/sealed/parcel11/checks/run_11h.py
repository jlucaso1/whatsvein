#!/usr/bin/env python3
"""Sealed-check runner for parcel 11 slice 11h.

Generates one Blood harness with exactly one test per appended
check in the sealed fixture, executing the candidate in the
verifier overlay, then runs `blood test` on it.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

P = "parcel11_voip"

PRELUDE = f"""namespace {P}.sealed11h

priv fn hex_val(c: u8) -> u64 {{
    if c >= 48 && c <= 57 {{
        (c - 48).to_u64()
    }} else {{
        (c - 97 + 10).to_u64()
    }}
}}

priv fn hex_bytes(s: str) -> Vec<u8> {{
    let out: Vec<u8> = []
    for i in 0..s.len() / 2 {{
        out.push((hex_val(s.byte(2 * i)) * 16
            + hex_val(s.byte(2 * i + 1))).to_u8())
    }}
    out
}}

priv fn bytes_hex(data: [u8]) -> str {{
    let digits = "0123456789abcdef"
    let out = ""
    for i in 0..data.len() {{
        let hi = data[i].to_u64() / 16
        let lo = data[i].to_u64() % 16
        out = "${{out}}${{digits[hi..hi + 1]}}${{digits[lo..lo + 1]}}"
    }}
    out
}}

priv struct HsRun {{
    pub flights: Vec<Vec<u8>>,
    pub client: {P}.DtlsEndpoint,
    pub server: {P}.DtlsEndpoint,
    pub errors: Vec<str>,
}}

priv fn make_client(
    client_key: str, client_eph: str, client_random: str,
) -> {P}.DtlsEndpoint {{
    let cert = {P}.dtls_certificate_self_signed(
        hex_bytes(client_key), "wa-voip", 1,
        "260101000000Z", "360101000000Z")
    {P}.dtls_endpoint_new(
        true, hex_bytes(client_random), hex_bytes(client_eph),
        hex_bytes(client_key), cert, [])
}}

priv fn make_server(
    server_key: str, server_eph: str, server_random: str,
    cookie_secret: str,
) -> {P}.DtlsEndpoint {{
    let cert = {P}.dtls_certificate_self_signed(
        hex_bytes(server_key), "wa-voip", 2,
        "260101000000Z", "360101000000Z")
    {P}.dtls_endpoint_new(
        false, hex_bytes(server_random), hex_bytes(server_eph),
        hex_bytes(server_key), cert, hex_bytes(cookie_secret))
}}

priv fn run_handshake(
    client_key: str, server_key: str, client_eph: str,
    server_eph: str, client_random: str, server_random: str,
    cookie_secret: str,
) -> HsRun {{
    let client = make_client(
        client_key, client_eph, client_random)
    let server = make_server(
        server_key, server_eph, server_random, cookie_secret)
    let flights: Vec<Vec<u8>> = []
    let errors: Vec<str> = []
    let out = {P}.dtls_client_start(move client, 0)
    errors.push(out.error.clone())
    flights.push(out.flight.clone())
    client = out.endpoint
    for _round in 0..5 {{
        let out = {P}.dtls_endpoint_handle(
            move server, flights[flights.len() - 1].clone(), 0)
        errors.push(out.error.clone())
        flights.push(out.flight.clone())
        server = out.endpoint
        if server.established {{
            break
        }}
        let out = {P}.dtls_endpoint_handle(
            move client, flights[flights.len() - 1].clone(), 0)
        errors.push(out.error.clone())
        flights.push(out.flight.clone())
        client = out.endpoint
    }}
    let out = {P}.dtls_endpoint_handle(
        move client, flights[flights.len() - 1].clone(), 0)
    errors.push(out.error.clone())
    client = out.endpoint
    HsRun {{ flights, client, server, errors }}
}}
"""


def b(value) -> str:
    if value is True:
        return "true"
    if value is False:
        return "false"
    if isinstance(value, str):
        return json.dumps(value)
    return str(value)


def scenario_call(scenario) -> str:
    args = ", ".join(b(scenario[k]) for k in (
        "client_key", "server_key", "client_eph", "server_eph",
        "client_random", "server_random", "cookie_secret"))
    return f"run_handshake({args})"


def gen(case) -> str:
    kind = case["kind"]
    if kind == "constants11h":
        return (
            f"    assert {P}.DTLS_SUITE_ECDHE_ECDSA_AES128_GCM_SHA256 == 49195\n"
            f"    assert {P}.DTLS_GROUP_SECP256R1 == 23\n"
            f"    assert {P}.DTLS_SIG_ECDSA_SECP256R1_SHA256 == 1027\n"
            f"    assert {P}.DTLS_SRTP_AES128_CM_SHA1_80 == 1\n")
    if kind == "p256_public":
        return (
            f"    assert bytes_hex({P}.p256_public_key("
            f"hex_bytes({b(case['key'])}))) "
            f"== {b(case['expected'])}\n")
    if kind == "p256_ecdh":
        return (
            f"    let shared = {P}.p256_ecdh("
            f"hex_bytes({b(case['key'])}), "
            f"hex_bytes({b(case['peer'])}))\n"
            "    match shared {\n"
            f"        Option.Some(x) => assert bytes_hex(x) "
            f"== {b(case['expected'])},\n"
            "        Option.None => assert false,\n"
            "    }\n")
    if kind == "p256_decode_bad":
        return (
            f"    assert {P}.p256_point_decode("
            f"hex_bytes({b(case['data'])})).is_none()\n")
    if kind == "ecdsa_sign":
        return (
            f"    assert bytes_hex({P}.ecdsa_p256_sign("
            f"hex_bytes({b(case['key'])}), "
            f"hex_bytes({b(case['message'])}))) "
            f"== {b(case['expected'])}\n")
    if kind == "ecdsa_verify":
        return (
            f"    assert {P}.ecdsa_p256_verify("
            f"hex_bytes({b(case['public'])}), "
            f"hex_bytes({b(case['message'])}), "
            f"hex_bytes({b(case['signature'])})) "
            f"== {b(case['expected'])}\n")
    if kind == "certificate":
        return (
            f"    let cert = {P}.dtls_certificate_self_signed("
            f"hex_bytes({b(case['key'])}), \"wa-voip\", "
            f"{case['serial']}, \"260101000000Z\", "
            f"\"360101000000Z\")\n"
            f"    assert bytes_hex(cert.clone()) "
            f"== {b(case['expected'])}\n"
            f"    let parsed = {P}.dtls_certificate_parse(cert)\n"
            "    match parsed {\n"
            "        Option.Some(c) => {\n"
            "            assert c.common_name == \"wa-voip\"\n"
            f"            assert bytes_hex(c.fingerprint) "
            f"== {b(case['fingerprint'])}\n"
            f"            assert bytes_hex(c.public_key) "
            f"== {b(case['public'])}\n"
            f"            assert {P}.dtls_certificate_self_signature_valid(c)\n"
            "        },\n"
            "        Option.None => assert false,\n"
            "    }\n")
    if kind == "cookie":
        return (
            f"    assert bytes_hex({P}.hs_cookie("
            f"hex_bytes({b(case['secret'])}), "
            f"hex_bytes({b(case['client_random'])}))) "
            f"== {b(case['expected'])}\n")
    if kind == "handshake_flight":
        return (
            f"    let run = {scenario_call(case['scenario'])}\n"
            "    for i in 0..run.errors.len() {\n"
            "        assert run.errors[i] == \"\"\n"
            "    }\n"
            f"    assert bytes_hex(run.flights[{case['index']}]) "
            f"== {b(case['expected'])}\n")
    if kind == "handshake_field":
        field = case["field"]
        if field in ("app_client", "app_server"):
            is_client = field == "app_client"
            text = "hello dtls" if is_client else "hello back"
            who = "run.client" if is_client else "run.server"
            return (
                f"    let run = "
                f"{scenario_call(case['scenario'])}\n"
                f"    let out = {P}.dtls_endpoint_send_app("
                f"move {who}, std.bytes.of_str(\"{text}\"))\n"
                "    assert out.error == \"\"\n"
                f"    assert bytes_hex(out.flight) "
                f"== {b(case['expected'])}\n")
        return (
            f"    let run = {scenario_call(case['scenario'])}\n"
            f"    assert bytes_hex(run.client.{field}) "
            f"== {b(case['expected'])}\n"
            f"    assert bytes_hex(run.server.{field}) "
            f"== {b(case['expected'])}\n")
    if kind == "handshake_established":
        return (
            f"    let run = {scenario_call(case['scenario'])}\n"
            "    assert run.client.established\n"
            "    assert run.server.established\n"
            "    assert run.client.peer_cert_der "
            "== run.server.cert_der\n"
            "    assert run.server.peer_cert_der "
            "== run.client.cert_der\n")
    if kind == "handshake_retransmit":
        s = case["scenario"]
        return (
            f"    let client = make_client({b(s['client_key'])}, "
            f"{b(s['client_eph'])}, {b(s['client_random'])})\n"
            f"    let out = {P}.dtls_client_start(move client, 1000)\n"
            "    let flight = out.flight.clone()\n"
            "    client = out.endpoint\n"
            f"    let out = {P}.dtls_endpoint_retransmit("
            "move client, 1999)\n"
            "    assert out.flight.is_empty()\n"
            "    client = out.endpoint\n"
            f"    let out = {P}.dtls_endpoint_retransmit("
            "move client, 2000)\n"
            "    assert out.flight == flight\n"
            "    assert out.endpoint.flight_attempt == 1\n"
            "    assert out.endpoint.flight_deadline_ms == 4000\n")
    if kind == "handshake_duplicate":
        return (
            f"    let run = {scenario_call(case['scenario'])}\n"
            "    let server = run.server\n"
            "    let client = run.client\n"
            f"    let out = {P}.dtls_endpoint_handle("
            "move server, run.flights[4].clone(), 0)\n"
            "    assert out.error == \"\"\n"
            "    assert out.flight == run.flights[5]\n"
            f"    let out = {P}.dtls_endpoint_handle("
            "move client, run.flights[3].clone(), 0)\n"
            "    assert out.error == \"\"\n"
            "    assert out.flight == run.flights[4]\n")
    if kind == "handshake_bad_finished":
        s = case["scenario"]
        return (
            f"    let run = {scenario_call(s)}\n"
            "    assert run.server.established\n"
            f"    let server = make_server({b(s['server_key'])}, "
            f"{b(s['server_eph'])}, {b(s['server_random'])}, "
            f"{b(s['cookie_secret'])})\n"
            f"    let out = {P}.dtls_endpoint_handle("
            "move server, run.flights[0].clone(), 0)\n"
            "    server = out.endpoint\n"
            f"    let out = {P}.dtls_endpoint_handle("
            "move server, run.flights[2].clone(), 0)\n"
            "    server = out.endpoint\n"
            "    let tampered = run.flights[4].clone()\n"
            "    tampered[tampered.len() - 1] = "
            "tampered[tampered.len() - 1] ^ 1\n"
            f"    let out = {P}.dtls_endpoint_handle("
            "move server, tampered, 0)\n"
            "    assert out.error == \"bad_finished\"\n"
            "    assert !out.endpoint.established\n")
    if kind == "handshake_app_replay":
        return (
            f"    let run = {scenario_call(case['scenario'])}\n"
            "    let client = run.client\n"
            "    let server = run.server\n"
            f"    let out = {P}.dtls_endpoint_send_app("
            "move client, std.bytes.of_str(\"hello dtls\"))\n"
            "    let flight = out.flight.clone()\n"
            f"    let out = {P}.dtls_endpoint_recv_app("
            "move server, flight.clone())\n"
            "    assert out.error == \"\"\n"
            "    assert out.app_data "
            "== std.bytes.of_str(\"hello dtls\")\n"
            "    server = out.endpoint\n"
            f"    let out = {P}.dtls_endpoint_recv_app("
            "move server, flight)\n"
            "    assert out.error == \"replay\"\n")
    if kind == "bad_cookie":
        s = case["scenario"]
        return (
            f"    let run = {scenario_call(s)}\n"
            f"    let server = make_server({b(s['server_key'])}, "
            f"{b(s['server_eph'])}, {b(s['server_random'])}, "
            f"{b(s['cookie_secret'])})\n"
            "    let tampered = run.flights[2].clone()\n"
            "    tampered[61] = tampered[61] ^ 1\n"
            f"    let out = {P}.dtls_endpoint_handle("
            "move server, tampered, 0)\n"
            "    assert out.error == \"bad_cookie\"\n"
            f"    assert bytes_hex(out.flight) "
            f"== {b(case['expected'])}\n")
    if kind == "peer_alert":
        s = case["scenario"]
        return (
            f"    let client = make_client({b(s['client_key'])}, "
            f"{b(s['client_eph'])}, {b(s['client_random'])})\n"
            f"    let out = {P}.dtls_client_start(move client, 0)\n"
            "    client = out.endpoint\n"
            "    let alert = hex_bytes("
            "\"15fefd00000000000000000002020a\")\n"
            f"    let out = {P}.dtls_endpoint_handle("
            "move client, alert, 0)\n"
            "    assert out.error == \"peer_alert\"\n"
            "    assert out.endpoint.phase == \"failed\"\n")
    raise ValueError(f"unknown kind {kind}")


def main() -> int:
    root = Path(__file__).resolve().parents[4]
    contract = Path(os.environ.get(
        "CONTRACT_DIR", root / "contract" / "sealed" / "parcel11"))
    overlay = Path(os.environ.get(
        "OVERLAY_DIR", root / "parcels" / "parcel11-voip"))
    blood = os.environ.get(
        "BLOOD_BIN", str(root / "tools" / "blood-0.0.22" / "blood"))
    if not Path(blood).is_file():
        blood = str(Path.home() / "workspace" / ".tools" / "blood")
    fixture = json.loads(
        (contract / "fixtures" / "voip11h.json").read_text())
    cases = fixture["cases"]
    parts = []
    for case in cases:
        parts.append(
            f'test "{case["id"]} {case["kind"]}" {{\n'
            f"{gen(case)}}}\n")
    env = dict(os.environ)
    env["BLOOD_NO_VERDICT_CACHE"] = "1"
    env["NO_COLOR"] = "1"
    chunk = 34
    total_passed = 0
    for start in range(0, len(cases), chunk):
        name = f"sealed_11h_tests_{start // chunk}.blood"
        prelude = PRELUDE.replace(
            "namespace parcel11_voip.sealed11h",
            f"namespace parcel11_voip.sealed11h{start // chunk}")
        body = [prelude] + parts[start:start + chunk]
        (overlay / name).write_text("\n".join(body))
        result = subprocess.run(
            [blood, "test", name], cwd=overlay, env=env,
            capture_output=True, text=True, timeout=900)
        sys.stdout.write(result.stdout)
        sys.stderr.write(result.stderr)
        if result.returncode != 0:
            return 1
        want = min(chunk, len(cases) - start)
        if f"passed={want}" not in result.stdout:
            print(f"expected {want} passed in {name}",
                  file=sys.stderr)
            return 1
        total_passed += want
    if total_passed != len(cases):
        return 1
    print(f"sealed parcel11 11h: {len(cases)} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
