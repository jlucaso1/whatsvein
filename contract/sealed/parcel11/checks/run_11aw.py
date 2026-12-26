#!/usr/bin/env python3
"""Sealed-check runner for parcel 11 slice 11aw.

Generates one Blood harness with exactly one test per
appended check in the sealed fixture, executing the
candidate in the verifier overlay, then runs `blood test`
on it. The independent peer is the minimal TURN/STUN
server in oracle/turn_server_11aw.py (RFC 5389/8656,
Python stdlib) on 127.0.0.1 with a separate echo peer
socket: one server per live check, started before the
harness. It is a test oracle only, never a repo
dependency; if it cannot start this runner fails rather
than skipping. Until integration assigns the prefix,
fixture ids are provisional (P11-11aw-NN); the runner
does not depend on them.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

PRELUDE = """namespace parcel11_voip.sealed11aw

priv fn creds(password: str)
    -> parcel11_voip.TurnCredentials {
    parcel11_voip.TurnCredentials {
        username: "wa-user", password: password.clone(),
        realm: "", nonce: "",
    }
}

priv fn pattern(n: u64) -> Vec<u8> {
    let out: Vec<u8> = []
    for i in 0..n {
        out.push((i % 251).to_u8())
    }
    out
}
"""

# Bodies keyed by check kind; {port} and {peer} are the
# oracle server and echo peer ports for that check.
RELAY_CALL = """        let done = parcel11_voip.turn_live_relay(
            "127.0.0.1:{port}", creds("wa-pass"),
            "127.0.0.1", {peer}, 16385,
            std.bytes.of_str("relay-payload-11aw"), 11)?
"""

BODIES = {
    "binding_live": """    provide { std.sys.Net.Live } {
        let done = parcel11_voip.stun_live_binding(
            "127.0.0.1:{port}", 5)?
        assert done.error == ""
        assert done.binding_ip == "127.0.0.1"
        assert done.binding_port > 0
        assert done.datagrams == 1
    }
""",
    "allocate_challenge": """    provide { std.sys.Net.Live } {
        let done = parcel11_voip.turn_live_allocate(
            "127.0.0.1:{port}", creds("wa-pass"), 600, 7)?
        assert done.error == ""
        assert done.challenge_code == 401
        assert done.allocation.phase == "allocated"
        assert done.allocation.relayed_ip == "127.0.0.1"
        assert done.allocation.relayed_port > 0
        assert done.allocation.mapped_ip == "127.0.0.1"
        assert done.allocation.mapped_port > 0
        assert done.allocation.lifetime_s == 600
        assert done.allocation.credentials.realm
            == "example.org"
    }
""",
    "allocate_wrong_password": """    provide { std.sys.Net.Live } {
        let done = parcel11_voip.turn_live_allocate(
            "127.0.0.1:{port}", creds("wrong-pass"), 600, 7)?
        assert done.error == "challenge_loop"
        assert done.challenge_code == 401
        assert done.allocation.phase == "unauthenticated"
        assert done.allocation.relayed_port == 0
    }
""",
    "allocate_stale_nonce": """    provide { std.sys.Net.Live } {
        let done = parcel11_voip.turn_live_allocate(
            "127.0.0.1:{port}", creds("wa-pass"), 600, 7)?
        assert done.error == ""
        assert done.challenge_code == 401
        assert done.stale_retries == 1
        assert done.allocation.phase == "allocated"
        assert done.allocation.credentials.nonce
            == "nonce-11aw-2"
    }
""",
    "allocate_lifetime_cap": """    provide { std.sys.Net.Live } {
        let done = parcel11_voip.turn_live_allocate(
            "127.0.0.1:{port}", creds("wa-pass"), 600, 7)?
        assert done.error == ""
        assert done.allocation.phase == "allocated"
        assert done.allocation.lifetime_s == 60
        assert done.allocation.expires_ms == 60000
    }
""",
    "relay_indication": """    provide { std.sys.Net.Live } {
""" + RELAY_CALL + """        assert done.error == ""
        assert done.permission_ok
        assert done.indication_peer_ip == "127.0.0.1"
        assert done.indication_peer_port == {peer}
        assert done.indication_data
            == std.bytes.of_str("relay-payload-11aw")
    }
""",
    "relay_channel": """    provide { std.sys.Net.Live } {
""" + RELAY_CALL + """        assert done.error == ""
        assert done.channel_ok
        assert done.channel_number == 16385
        assert done.channel_data
            == std.bytes.of_str("relay-payload-11aw")
    }
""",
    "relay_refresh_delete": """    provide { std.sys.Net.Live } {
""" + RELAY_CALL + """        assert done.error == ""
        assert done.refresh_lifetime_s == 120
        assert done.allocation.phase == "deleted"
        assert done.after_delete_code == 437
        assert done.allocation.permissions.is_empty()
        assert done.allocation.channels.is_empty()
    }
""",
    "consent_gate": """    provide { std.sys.Net.Live } {
""" + RELAY_CALL + """        assert done.error == ""
        assert done.permission_ok
        assert done.indication_data
            == std.bytes.of_str("relay-payload-11aw")
        assert done.channel_data
            == std.bytes.of_str("relay-payload-11aw")
    }
""",
    "expiry_live": """    provide {
        std.sys.Net.Live, std.sys.Clock.Live,
    } {
        let done = parcel11_voip.turn_live_expire(
            "127.0.0.1:{port}", creds("wa-pass"), 1300, 9)?
        assert done.error == ""
        assert done.challenge_code == 401
        assert done.allocation.lifetime_s == 1
        assert done.allocation.phase == "expired"
        assert done.after_delete_code == 437
    }
""",
    "bad_channel_number": """    provide { std.sys.Net.Live } {
        let done = parcel11_voip.turn_live_relay(
            "127.0.0.1:{port}", creds("wa-pass"),
            "127.0.0.1", {peer}, 100,
            std.bytes.of_str("relay-payload-11aw"), 11)?
        assert done.error == "bad_channel"
        assert done.permission_ok
        assert !done.channel_ok
        assert done.indication_data
            == std.bytes.of_str("relay-payload-11aw")
    }
""",
    "tamper_integrity": """    provide { std.sys.Net.Live } {
        let done = parcel11_voip.turn_live_allocate(
            "127.0.0.1:{port}", creds("wa-pass"), 600, 7)?
        assert done.error == "bad_integrity"
        assert done.allocation.phase != "allocated"
    }
""",
    "tamper_fingerprint": """    provide { std.sys.Net.Live } {
        let done = parcel11_voip.stun_live_binding(
            "127.0.0.1:{port}", 5)?
        assert done.error == "bad_fingerprint"
        assert done.binding_port == 0
    }
""",
    "relay_large_payload": """    provide { std.sys.Net.Live } {
        let payload = pattern(4000)
        let done = parcel11_voip.turn_live_relay(
            "127.0.0.1:{port}", creds("wa-pass"),
            "127.0.0.1", {peer}, 16385, payload.clone(), 11)?
        assert done.error == ""
        assert done.indication_data == payload
        assert done.channel_data == payload
    }
""",
    "relay_payload_exact": """    provide { std.sys.Net.Live } {
""" + RELAY_CALL + """        assert done.error == ""
        assert done.challenge_code == 401
        assert done.allocation.relayed_ip == "127.0.0.1"
        assert done.indication_data.len() == 18
        assert done.channel_data.len() == 18
        assert done.datagrams == 9
    }
""",
}

# kind -> (server mode, lifetime cap)
SERVERS = {
    "binding_live": ("normal", 3600),
    "allocate_challenge": ("normal", 3600),
    "allocate_wrong_password": ("normal", 3600),
    "allocate_stale_nonce": ("stale", 3600),
    "allocate_lifetime_cap": ("normal", 60),
    "relay_indication": ("normal", 3600),
    "relay_channel": ("normal", 3600),
    "relay_refresh_delete": ("normal", 3600),
    "consent_gate": ("early", 3600),
    "expiry_live": ("normal", 3600),
    "bad_channel_number": ("normal", 3600),
    "tamper_integrity": ("tamper_mi", 3600),
    "tamper_fingerprint": ("tamper_fp", 3600),
    "relay_large_payload": ("normal", 3600),
    "relay_payload_exact": ("normal", 3600),
}


def gen(case, server) -> str:
    kind = case["kind"]
    if kind == "constants11aw":
        return (
            f"    assert parcel11_voip"
            f".TURN_MSG_REFRESH_ERROR"
            f" == {case['refresh_error']}\n"
            f"    assert parcel11_voip"
            f".TURN_MSG_CREATE_PERMISSION_ERROR"
            f" == {case['permission_error']}\n"
            f"    assert parcel11_voip"
            f".TURN_MSG_CHANNEL_BIND_ERROR"
            f" == {case['channel_error']}\n"
            f"    assert parcel11_voip"
            f".TURN_LIVE_MAX_CHALLENGES"
            f" == {case['max_challenges']}\n")
    return BODIES[kind].replace(
        "{port}", str(server.port)).replace(
        "{peer}", str(server.peer_port))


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
        from turn_server_11aw import TurnOracleServer
    except Exception as exc:  # oracle must not skip
        print(f"turn oracle unavailable: {exc}",
              file=sys.stderr)
        return 1
    fx = json.loads(
        (contract / "fixtures" / "voip11aw.json").read_text())
    cases = fx["cases"]
    servers = {}
    try:
        for case in cases:
            kind = case["kind"]
            if kind in SERVERS and kind not in servers:
                mode, cap = SERVERS[kind]
                servers[kind] = TurnOracleServer(
                    mode=mode, lifetime_cap=cap).start()
        parts = []
        for case in cases:
            parts.append(
                f'test "{case["id"]} {case["kind"]}" {{\n'
                f"{gen(case, servers.get(case['kind']))}}}\n")
        name = "sealed_11aw_tests_0.blood"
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
        # Oracle-side evidence: the consent gate dropped
        # the early peer datagram, and relay checks really
        # transited the server both ways.
        for kind, server in servers.items():
            if server.error:
                print(f"oracle {kind} error {server.error}",
                      file=sys.stderr)
                return 1
        consent = servers["consent_gate"].stats
        if consent["dropped_early"] != 1:
            print(f"consent gate stats {consent}",
                  file=sys.stderr)
            return 1
        for kind in ("relay_indication", "relay_channel",
                     "relay_large_payload"):
            stats = servers[kind].stats
            if stats["relayed_indications"] < 1 \
                    or stats["relayed_channel"] < 1 \
                    or stats["peer_echoes"] < 2:
                print(f"relay stats {kind} {stats}",
                      file=sys.stderr)
                return 1
    finally:
        for server in servers.values():
            server.stop()
        harness = overlay / "sealed_11aw_tests_0.blood"
        if harness.is_file():
            harness.unlink()
    print(f"sealed parcel11 11aw: {len(cases)} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
