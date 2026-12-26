#!/usr/bin/env python3
"""Sealed-check runner for parcel 11 slice 11ay.

Generates one Blood harness with exactly one test per
appended check in the sealed fixture, executing the
candidate in the verifier overlay, then runs `blood test`
on it. The independent peer is the SCTP stack in
oracle/sctp_server_11ay.py (RFC 4960/8831/8832, Python
stdlib) on 127.0.0.1: one server per live check, started
before the harness, each mode injecting one wire fault.
It is a test oracle only, never a repo dependency; if it
cannot start this runner fails rather than skipping.
Oracle-side stats are asserted after the harness so a
check cannot pass on candidate claims alone. Until
integration assigns the prefix, fixture ids are
provisional (P11-11ay-NN); the runner does not depend on
them.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

PRELUDE = """namespace parcel11_voip.sealed11ay

priv fn msg(payload: str)
    -> parcel11_voip.SctpLiveMessage {
    parcel11_voip.SctpLiveMessage {
        stream_id: 0,
        ppi: parcel11_voip.SCTP_PPI_BINARY,
        unordered: false,
        payload: std.bytes.of_str(payload.clone()),
    }
}

priv fn pattern(n: u64) -> Vec<u8> {
    let out: Vec<u8> = []
    for i in 0..n {
        out.push((i % 251).to_u8())
    }
    out
}

priv fn opts(heartbeat: bool, shutdown: bool)
    -> parcel11_voip.SctpLiveOptions {
    parcel11_voip.SctpLiveOptions {
        heartbeat, shutdown,
        bad_cookie: false, forward_skip_first: false,
    }
}
"""

SESSION = """        let done = parcel11_voip.sctp_live_session(
            "127.0.0.1:{port}", MESSAGES, OPTIONS, 11)?
"""

def body(messages: str, options: str, asserts: str) -> str:
    call = SESSION.replace("MESSAGES", messages).replace(
        "OPTIONS", options)
    return ("    provide {\n"
            "        std.sys.Net.Live, std.sys.Clock.Live,\n"
            "    } {\n" + call + asserts + "    }\n")

ONE = '[msg("sctp-payload-11ay")]'
FULL = "parcel11_voip.sctp_live_options()"

BODIES = {
    "handshake_established": body(
        ONE, "opts(false, false)", """        assert done.error == ""
        assert done.established
        assert done.state == "Established"
        assert done.peer_tag == 1592590337
        assert done.peer_initial_tsn == 7000
        assert done.outbound_streams == 8
        assert done.inbound_streams == 8
        assert done.cookie_len == 36
        assert done.received.len() == 1
"""),
    "data_echo_exact": body(ONE, FULL, """        assert done.error == ""
        assert done.received.len() == 1
        assert done.received[0].payload
            == std.bytes.of_str("sctp-payload-11ay")
        assert done.received[0].ppi
            == parcel11_voip.SCTP_PPI_BINARY
        assert done.received[0].stream_id == 0
        assert done.sack_cumulative
            == done.local_initial_tsn
        assert done.peer_cumulative == 7000
        assert done.datagrams == 7
        assert done.retransmits == 0
"""),
    "dcep_open_ack": body(
        """[parcel11_voip.SctpLiveMessage {
            stream_id: 0,
            ppi: parcel11_voip.SCTP_PPI_DCEP,
            unordered: false,
            payload: [3, 0, 0, 0, 0, 0, 0, 0,
                0, 5, 0, 0, 108, 97, 98, 101, 108],
        }]""", FULL, """        assert done.error == ""
        assert done.received.len() == 1
        assert done.received[0].ppi
            == parcel11_voip.SCTP_PPI_DCEP
        assert done.received[0].payload == [2]
"""),
    "string_and_empty": body(
        """[parcel11_voip.SctpLiveMessage {
            stream_id: 0,
            ppi: parcel11_voip.SCTP_PPI_STRING,
            unordered: false,
            payload: std.bytes.of_str("hello-11ay"),
        }, parcel11_voip.SctpLiveMessage {
            stream_id: 0,
            ppi: parcel11_voip.SCTP_PPI_BINARY_EMPTY,
            unordered: false, payload: [],
        }]""", FULL, """        assert done.error == ""
        assert done.received.len() == 2
        assert done.received[0].ppi
            == parcel11_voip.SCTP_PPI_STRING
        assert done.received[0].payload
            == std.bytes.of_str("hello-11ay")
        assert done.received[1].ppi
            == parcel11_voip.SCTP_PPI_BINARY_EMPTY
        assert done.received[1].payload.is_empty()
"""),
    "pipelined_ordered": body(
        '[msg("one-11ay"), msg("two-11ay"),'
        ' msg("three-11ay")]', FULL, """        assert done.error == ""
        assert done.received.len() == 3
        assert done.received[0].payload
            == std.bytes.of_str("one-11ay")
        assert done.received[1].payload
            == std.bytes.of_str("two-11ay")
        assert done.received[2].payload
            == std.bytes.of_str("three-11ay")
        assert done.sack_cumulative
            == done.local_initial_tsn + 2
"""),
    "multi_stream": body(
        """[msg("stream-zero"), parcel11_voip.SctpLiveMessage {
            stream_id: 1,
            ppi: parcel11_voip.SCTP_PPI_BINARY,
            unordered: false,
            payload: std.bytes.of_str("stream-one"),
        }, msg("stream-zero-again")]""",
        FULL, """        assert done.error == ""
        assert done.received.len() == 3
        assert done.received[0].stream_id == 0
        assert done.received[1].stream_id == 1
        assert done.received[1].payload
            == std.bytes.of_str("stream-one")
        assert done.received[2].stream_id == 0
        assert done.received[2].payload
            == std.bytes.of_str("stream-zero-again")
"""),
    "unordered_delivery": body(
        """[parcel11_voip.SctpLiveMessage {
            stream_id: 0,
            ppi: parcel11_voip.SCTP_PPI_BINARY,
            unordered: true,
            payload: std.bytes.of_str("unordered-11ay"),
        }]""", FULL, """        assert done.error == ""
        assert done.received.len() == 1
        assert done.received[0].unordered
        assert done.received[0].payload
            == std.bytes.of_str("unordered-11ay")
"""),
    "large_fragmented": body(
        """[parcel11_voip.SctpLiveMessage {
            stream_id: 0,
            ppi: parcel11_voip.SCTP_PPI_BINARY,
            unordered: false, payload: pattern(8000),
        }]""", FULL, """        assert done.error == ""
        assert done.received.len() == 1
        assert done.received[0].payload == pattern(8000)
        assert done.sack_cumulative
            == done.local_initial_tsn + 7
        assert done.peer_cumulative == 7007
"""),
    "heartbeat_ack": body(ONE, FULL, """        assert done.error == ""
        assert done.heartbeat_ok
        assert done.state == "Closed"
"""),
    "shutdown_client": body(ONE, FULL, """        assert done.error == ""
        assert done.shutdown_by == "client"
        assert done.state == "Closed"
"""),
    "shutdown_server": body(ONE, FULL, """        assert done.error == ""
        assert done.received.len() == 1
        assert done.shutdown_by == "server"
        assert done.state == "Closed"
        assert !done.heartbeat_ok
"""),
    "retransmit_init": body(ONE, FULL, """        assert done.error == ""
        assert done.established
        assert done.retransmits >= 1
        assert done.received.len() == 1
"""),
    "retransmit_cookie": body(ONE, FULL, """        assert done.error == ""
        assert done.established
        assert done.retransmits >= 1
        assert done.received.len() == 1
"""),
    "retransmit_data": body(ONE, FULL, """        assert done.error == ""
        assert done.retransmits >= 1
        assert done.received.len() == 1
        assert done.received[0].payload
            == std.bytes.of_str("sctp-payload-11ay")
"""),
    "duplicate_echo_dedup": body(ONE, FULL, """        assert done.error == ""
        assert done.received.len() == 1
        assert done.duplicates_seen == 1
"""),
    "reorder_gap_sack": body(
        '[msg("first-11ay"), msg("second-11ay")]',
        FULL, """        assert done.error == ""
        assert done.received.len() == 2
        assert done.received[0].payload
            == std.bytes.of_str("first-11ay")
        assert done.received[1].payload
            == std.bytes.of_str("second-11ay")
        assert done.gap_sacks_sent >= 1
"""),
    "bad_checksum_rejected": body(ONE, FULL, """        assert done.error == ""
        assert done.rejected_checksum >= 1
        assert done.established
        assert done.received.len() == 1
"""),
    "wrong_vtag_abort": body(ONE, FULL, """        assert done.error == "wrong_vtag"
        assert done.abort_sent
        assert done.state == "Closed"
        assert done.received.is_empty()
"""),
    "bad_cookie_abort": body(
        ONE,
        """parcel11_voip.SctpLiveOptions {
            heartbeat: true, shutdown: true,
            bad_cookie: true, forward_skip_first: false,
        }""", """        assert done.error == "aborted"
        assert done.aborted_by_peer
        assert !done.established
        assert done.state == "Closed"
"""),
    "forward_tsn_skip": body(
        '[msg("dropped-11ay"), msg("kept-11ay")]',
        """parcel11_voip.SctpLiveOptions {
            heartbeat: true, shutdown: true,
            bad_cookie: false, forward_skip_first: true,
        }""", """        assert done.error == ""
        assert done.received.len() == 1
        assert done.received[0].payload
            == std.bytes.of_str("kept-11ay")
        assert done.sack_cumulative
            == done.local_initial_tsn + 1
"""),
}

MODES = {
    "handshake_established": "normal",
    "data_echo_exact": "normal",
    "dcep_open_ack": "normal",
    "string_and_empty": "normal",
    "pipelined_ordered": "normal",
    "multi_stream": "normal",
    "unordered_delivery": "normal",
    "large_fragmented": "normal",
    "heartbeat_ack": "normal",
    "shutdown_client": "normal",
    "shutdown_server": "server_shutdown",
    "retransmit_init": "drop_first_init",
    "retransmit_cookie": "drop_first_cookie",
    "retransmit_data": "drop_first_data",
    "duplicate_echo_dedup": "duplicate_echo",
    "reorder_gap_sack": "reorder_echo",
    "bad_checksum_rejected": "tamper_first_init_ack",
    "wrong_vtag_abort": "wrong_vtag",
    "bad_cookie_abort": "normal",
    "forward_tsn_skip": "forward",
}

# kind -> (stat, minimum) oracle-side evidence
STATS = {
    "handshake_established": [("established", 1),
                              ("extensions_seen", 2)],
    "dcep_open_ack": [("dcep_open_seen", 1)],
    "heartbeat_ack": [("heartbeat_seen", 1)],
    "shutdown_client": [("shutdown_seen", 1),
                        ("shutdown_complete_seen", 1)],
    "shutdown_server": [("shutdown_seen", 1)],
    "retransmit_init": [("dropped_init", 1),
                        ("init_seen", 2)],
    "retransmit_cookie": [("dropped_cookie", 1),
                          ("cookie_seen", 2)],
    "retransmit_data": [("dropped_data", 1)],
    "duplicate_echo_dedup": [("dup_tsns_seen", 1)],
    "reorder_gap_sack": [("gap_blocks_seen", 1)],
    "bad_checksum_rejected": [("init_seen", 2)],
    "wrong_vtag_abort": [("wrong_vtag_sent", 1),
                         ("abort_received", 1),
                         ("abort_t_bit", 1)],
    "bad_cookie_abort": [("bad_cookie_aborts", 1)],
    "forward_tsn_skip": [("dropped_data", 1),
                         ("forward_tsn_seen", 1)],
}


def gen(case, server) -> str:
    kind = case["kind"]
    if kind == "constants11ay":
        return (
            f"    assert parcel11_voip.SCTP_LIVE_PORT"
            f" == {case['port']}\n"
            f"    assert parcel11_voip.SCTP_LIVE_RTO_MS"
            f" == {case['rto_ms']}\n"
            f"    assert parcel11_voip"
            f".SCTP_LIVE_MAX_RETRANSMITS"
            f" == {case['max_retransmits']}\n"
            f"    assert parcel11_voip.SCTP_LIVE_FRAGMENT"
            f" == {case['fragment']}\n"
            f"    assert parcel11_voip.SCTP_LIVE_STREAMS"
            f" == {case['streams']}\n")
    return BODIES[kind].replace("{port}", str(server.port))


def main() -> int:
    root = Path(__file__).resolve().parents[4]
    contract = Path(os.environ.get(
        "CONTRACT_DIR",
        root / "contract" / "sealed" / "parcel11"))
    overlay = Path(os.environ.get(
        "OVERLAY_DIR", root / "parcels" / "parcel11-voip"))
    blood = os.environ.get(
        "BLOOD_BIN",
        str(root / "tools" / "blood-0.0.22" / "blood"))
    if not Path(blood).is_file():
        blood = str(Path.home() / "workspace" / ".tools"
                    / "blood")
    sys.path.insert(0, str(contract / "oracle"))
    try:
        from sctp_server_11ay import SctpOracleServer
    except Exception as exc:  # oracle must not skip
        print(f"sctp oracle unavailable: {exc}",
              file=sys.stderr)
        return 1
    fx = json.loads(
        (contract / "fixtures" / "voip11ay.json").read_text())
    cases = fx["cases"]
    servers = {}
    try:
        for case in cases:
            kind = case["kind"]
            if kind in MODES and kind not in servers:
                servers[kind] = SctpOracleServer(
                    mode=MODES[kind]).start()
        parts = []
        for case in cases:
            parts.append(
                f'test "{case["id"]} {case["kind"]}" {{\n'
                f"{gen(case, servers.get(case['kind']))}}}\n")
        name = "sealed_11ay_tests_0.blood"
        (overlay / name).write_text(
            "\n".join([PRELUDE] + parts))
        env = dict(os.environ)
        env["BLOOD_NO_VERDICT_CACHE"] = "1"
        env["NO_COLOR"] = "1"
        proc = subprocess.run(
            [blood, "test", name, "--timeout", "120"],
            cwd=overlay, env=env, capture_output=True,
            text=True, timeout=1500)
        sys.stdout.write(proc.stdout[-1800:])
        sys.stderr.write(proc.stderr[-1800:])
        if proc.returncode != 0:
            return 1
        if f"passed={len(cases)}" not in proc.stdout:
            print(f"expected {len(cases)} passed in {name}",
                  file=sys.stderr)
            return 1
        time.sleep(0.3)
        for kind, server in servers.items():
            if server.error:
                print(f"oracle {kind} error {server.error}",
                      file=sys.stderr)
                return 1
        for kind, wants in STATS.items():
            stats = servers[kind].stats
            for stat, minimum in wants:
                if stats.get(stat, 0) < minimum:
                    print(f"oracle stats {kind} {stats}",
                          file=sys.stderr)
                    return 1
        wrong = servers["wrong_vtag_abort"].stats
        # Reflected tag: the wrong tag the oracle sent,
        # client tag for seed 11 plus one.
        if wrong["abort_vtag"] != 268435456 + 11 * 4099 + 1:
            print(f"abort vtag stats {wrong}",
                  file=sys.stderr)
            return 1
    finally:
        for server in servers.values():
            server.stop()
        harness = overlay / "sealed_11ay_tests_0.blood"
        if harness.is_file():
            harness.unlink()
    print(f"sealed parcel11 11ay: {len(cases)} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
