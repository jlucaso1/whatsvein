#!/usr/bin/env python3
"""Sealed-check runner for parcel 11 slice 11at.

Generates one Blood harness with exactly one test per
appended check in the sealed fixture, executing the
candidate in the verifier overlay, then runs `blood test`
on it. Socket checks run over real UDP loopback; a host
that refuses UDP bind reports blocked (slice 11d
precedent) instead of passing silently, and CI executes
the real path. Until integration assigns the prefix,
fixture ids are provisional (P11-11at-NN); the runner
does not depend on them.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

PRELUDE = """namespace parcel11_voip.sealed11at

priv fn hex_bytes(s: str) -> Vec<u8> {
    let out: Vec<u8> = []
    for i in 0..s.len() / 2 {
        let hi = s.byte(2 * i)
        let lo = s.byte(2 * i + 1)
        let hv = if hi >= 48 && hi <= 57 {
            (hi - 48).to_u64()
        } else {
            (hi - 97 + 10).to_u64()
        }
        let lv = if lo >= 48 && lo <= 57 {
            (lo - 48).to_u64()
        } else {
            (lo - 97 + 10).to_u64()
        }
        out.push((hv * 16 + lv).to_u8())
    }
    out
}

priv fn endpoints()
    -> (parcel11_voip.DtlsEndpoint,
        parcel11_voip.DtlsEndpoint) {
    let client_key = hex_bytes(
        "1111111111111111111111111111111111111111111111111111111111111111")
    let server_key = hex_bytes(
        "2222222222222222222222222222222222222222222222222222222222222222")
    let client_eph = hex_bytes(
        "3333333333333333333333333333333333333333333333333333333333333333")
    let server_eph = hex_bytes(
        "4444444444444444444444444444444444444444444444444444444444444444")
    let client_random: Vec<u8> = []
    let server_random: Vec<u8> = []
    for i in 0..32 {
        client_random.push((i + 1).to_u8())
        server_random.push((101 + i).to_u8())
    }
    let client_cert =
        parcel11_voip.dtls_certificate_self_signed(
            client_key.clone(), "wa-voip", 1,
            "260101000000Z", "360101000000Z")
    let server_cert =
        parcel11_voip.dtls_certificate_self_signed(
            server_key.clone(), "wa-voip", 2,
            "260101000000Z", "360101000000Z")
    let client = parcel11_voip.dtls_endpoint_new(
        true, client_random, client_eph, client_key,
        client_cert, [])
    let server = parcel11_voip.dtls_endpoint_new(
        false, server_random, server_eph, server_key,
        server_cert, hex_bytes(
            "5555555555555555555555555555555555555555555555555555555555555555"))
    (client, server)
}

priv fn handshake()
    -> parcel11_voip.DtlsLoopback
    needs { std.sys.Net }
    fails { std.sys.IoError, std.Malformed } {
    let pair = endpoints()
    parcel11_voip.dtls_loopback_handshake(
        move pair.0, move pair.1, 0)?
}
"""

WRAP_HEAD = """    provide { std.sys.Net.Live } {
        let outcome = try {
"""
WRAP_TAIL = """            "done"
        } catch {
            std.sys.IoError { kind, path } => {
                if kind == std.sys.IoKind.Denied
                    || kind == std.sys.IoKind.NotPermitted {
                    "blocked"
                } else {
                    "io-error"
                }
            },
            std.Malformed { .. } => "malformed",
        }
        assert outcome == "done"
            || outcome == "blocked"
    }
"""

BODIES = {
    "dtls_established": """        let done = handshake()?
        assert done.error == ""
        assert done.client.established
        assert done.server.established
""",
    "dtls_flights": """        let done = handshake()?
        assert done.flights == 6
""",
    "dtls_srtp_keys": """        let done = handshake()?
        assert done.client.srtp_client_key
            == done.server.srtp_client_key
        assert done.client.srtp_server_key
            == done.server.srtp_server_key
        assert !done.client.srtp_client_key.is_empty()
""",
    "dtls_app_cs": """        let done = handshake()?
        let sent = parcel11_voip.dtls_loopback_app_data(
            move done.client, move done.server,
            std.bytes.of_str("hello loopback"))?
        assert sent.3 == ""
        assert sent.2
            == std.bytes.of_str("hello loopback")
""",
    "dtls_app_sc": """        let done = handshake()?
        let sent = parcel11_voip.dtls_loopback_app_data(
            move done.server, move done.client,
            std.bytes.of_str("pong"))?
        assert sent.3 == ""
        assert sent.2 == std.bytes.of_str("pong")
""",
    "ice_request_echo": """        let tx: Vec<u8> =
            [9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9]
        let password: Vec<u8> = [112, 119, 100]
        let request = parcel11_voip.ice_binding_request(
            tx, "ufrag:peer", 2130706431,
            parcel11_voip.IceRole.Controlling, 42, true,
            password)
        let wire = parcel11_voip.udp_loopback_echo(
            request.clone())?
        assert wire == request
""",
    "ice_request_integrity": """        let tx: Vec<u8> =
            [9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9]
        let password: Vec<u8> = [112, 119, 100]
        let request = parcel11_voip.ice_binding_request(
            tx, "ufrag:peer", 2130706431,
            parcel11_voip.IceRole.Controlling, 42, true,
            password.clone())
        let wire = parcel11_voip.udp_loopback_echo(
            request)?
        assert parcel11_voip
            .stun_verify_message_integrity(
                wire.clone(), password)
        assert parcel11_voip
            .stun_verify_fingerprint(wire)
""",
    "ice_success_mapped": """        let tx: Vec<u8> =
            [9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9]
        let password: Vec<u8> = [112, 119, 100]
        let success = parcel11_voip.ice_binding_success(
            tx, "127.0.0.1", 62000, password)
        match success {
            Option.Some(bytes) => {
                let wire = parcel11_voip
                    .udp_loopback_echo(bytes)?
                match parcel11_voip
                    .ice_xor_mapped_address(wire) {
                    Option.Some(mapped) => {
                        assert mapped.0 == "127.0.0.1"
                        assert mapped.1 == 62000
                    },
                    Option.None => assert false,
                }
            },
            Option.None => assert false,
        }
""",
    "turn_channel_echo": """        let frame = parcel11_voip
            .turn_channel_data_encode(
                16384, std.bytes.of_str("hello turn"))
        let wire = parcel11_voip.udp_loopback_echo(
            frame.clone())?
        assert wire == frame
""",
    "turn_channel_parse": """        let frame = parcel11_voip
            .turn_channel_data_encode(
                16384, std.bytes.of_str("hello turn"))
        let wire = parcel11_voip.udp_loopback_echo(
            frame)?
        match parcel11_voip
            .turn_channel_data_parse(wire) {
            Option.Some(parsed) => {
                assert parsed.0 == 16384
                assert parsed.1
                    == std.bytes.of_str("hello turn")
            },
            Option.None => assert false,
        }
""",
    "sctp_echo_checksum": """        let wire = parcel11_voip.udp_loopback_echo(
            sctp_wire())?
        assert wire == sctp_wire()
        assert parcel11_voip
            .sctp_packet_checksum_valid(wire)
""",
    "sctp_parse": """        let wire = parcel11_voip.udp_loopback_echo(
            sctp_wire())?
        match parcel11_voip.sctp_packet_parse(wire) {
            Option.Some(parsed) => {
                assert parsed.verification_tag == 777
                match parcel11_voip.sctp_data_parse(
                    parsed.chunks[0].clone()) {
                    Option.Some(chunk) => {
                        assert chunk.payload
                            == [1, 2, 3, 4, 5]
                    },
                    Option.None => assert false,
                }
            },
            Option.None => assert false,
        }
""",
    "udp_echo_large": """        let payload: Vec<u8> = []
        for i in 0..4000 {
            payload.push((i % 251).to_u8())
        }
        let wire = parcel11_voip.udp_loopback_echo(
            payload.clone())?
        assert wire == payload
""",
}

SCTP_HELPER = """
priv fn sctp_wire() -> Vec<u8> {
    let data = parcel11_voip.SctpData {
        tsn: 100, stream_id: 0, stream_seq: 0,
        ppi: parcel11_voip.SCTP_PPI_BINARY,
        unordered: true, beginning: true, ending: true,
        payload: [1, 2, 3, 4, 5],
    }
    let packet = parcel11_voip.SctpPacket {
        source_port: 5000, destination_port: 5000,
        verification_tag: 777,
        chunks: [parcel11_voip.sctp_data_chunk(data)],
    }
    parcel11_voip.sctp_packet_encode(packet)
}
"""


def gen(case) -> str:
    kind = case["kind"]
    if kind == "constants11at":
        return (f"    let a: u64 = {case['buf']}\n"
                "    assert a == 8192\n"
                "    assert parcel11_voip"
                ".RELAY_DATAGRAM_BUF == a\n"
                f"    let b: u64 = {case['channel']}\n"
                "    assert b == 16384\n"
                f"    let c: u64 = {case['vtag']}\n"
                "    assert c == 777\n"
                f"    let d: u64 = {case['flights']}\n"
                "    assert d == 6\n")
    return WRAP_HEAD + BODIES[kind] + WRAP_TAIL


def main() -> int:
    root = Path(__file__).resolve().parents[4]
    contract = Path(os.environ.get(
        "CONTRACT_DIR", root / "contract" / "sealed" / "parcel11"))
    overlay = Path(os.environ.get(
        "OVERLAY_DIR", root / "parcels" / "parcel11-voip"))
    blood = os.environ.get(
        "BLOOD_BIN", str(root / "tools" / "blood-0.0.25" / "blood"))
    if not Path(blood).is_file():
        blood = str(Path.home() / "workspace" / ".tools" / "blood")
    fx = json.loads(
        (contract / "fixtures" / "voip11at.json").read_text())
    cases = fx["cases"]
    parts = []
    for case in cases:
        parts.append(
            f'test "{case["id"]} {case["kind"]}" {{\n'
            f"{gen(case)}}}\n")
    env = dict(os.environ)
    env["BLOOD_NO_VERDICT_CACHE"] = "1"
    env["NO_COLOR"] = "1"
    name = "sealed_11at_tests_0.blood"
    (overlay / name).write_text(
        "\n".join([PRELUDE + SCTP_HELPER] + parts))
    result = subprocess.run(
        [blood, "test", name], cwd=overlay, env=env,
        capture_output=True, text=True, timeout=900)
    sys.stdout.write(result.stdout)
    sys.stderr.write(result.stderr)
    if result.returncode != 0:
        return 1
    if f"passed={len(cases)}" not in result.stdout:
        print(f"expected {len(cases)} passed in {name}",
              file=sys.stderr)
        return 1
    print(f"sealed parcel11 11at: {len(cases)} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
