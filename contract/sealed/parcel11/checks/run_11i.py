#!/usr/bin/env python3
"""Sealed-check runner for parcel 11 slice 11i.

Generates one Blood harness with exactly one test per
appended check in the sealed fixture, executing the
candidate in the verifier overlay, then runs `blood test`.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

P = "parcel11_voip"

PRELUDE = f"""namespace {P}.sealed11i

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

priv fn creds(
    username: str, password: str, realm: str, nonce: str,
) -> {P}.TurnCredentials {{
    {P}.TurnCredentials {{
        username: username.clone(),
        password: password.clone(),
        realm: realm.clone(), nonce: nonce.clone(),
    }}
}}

priv fn candidate(
    kind: str, ip: str, port: u64, component: u64,
    priority: u64, related_ip: str, related_port: u64,
) -> {P}.IceCandidate {{
    let parsed = match {P}.ice_candidate_type_from_code(kind) {{
        Option.Some(v) => v,
        Option.None => {P}.IceCandidateType.Host,
    }}
    {P}.IceCandidate {{
        foundation: "${{kind}}-${{ip}}-udp",
        component,
        transport: "udp",
        priority,
        ip: ip.clone(),
        port,
        kind: parsed,
        related_ip: related_ip.clone(),
        related_port,
    }}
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


def creds_expr(c) -> str:
    return (f"creds({b(c['username'])}, {b(c['password'])}, "
            f"{b(c['realm'])}, {b(c['nonce'])})")


def opt_hex(expr: str, expected) -> str:
    if expected is None:
        return f"    assert {expr}.is_none()\n"
    return (f"    match {expr} {{\n"
            f"        Option.Some(v) => assert bytes_hex(v) "
            f"== {b(expected)},\n"
            "        Option.None => assert false,\n"
            "    }\n")


def candidate_expr(c) -> str:
    return (f"candidate({b(c['kind'])}, {b(c['ip'])}, "
            f"{c['port']}, {c['component']}, {c['priority']}, "
            f"{b(c['related_ip'])}, {c['related_port']})")


def gen(case) -> str:
    kind = case["kind"]
    if kind == "constants11i":
        return (
            f"    assert {P}.TURN_MSG_ALLOCATE_REQUEST == 3\n"
            f"    assert {P}.TURN_MSG_CHANNEL_BIND_REQUEST == 9\n"
            f"    assert {P}.TURN_ATTR_XOR_RELAYED_ADDRESS == 22\n"
            f"    assert {P}.TURN_PERMISSION_LIFETIME_MS == 300000\n"
            f"    assert {P}.TURN_CHANNEL_LIFETIME_MS == 600000\n"
            f"    assert {P}.ICE_CHECK_PACING_MS == 50\n"
            f"    assert {P}.SCTP_RTO_INITIAL_MS == 3000\n"
            f"    assert {P}.SCTP_RTO_MIN_MS == 1000\n"
            f"    assert {P}.SCTP_RTO_MAX_MS == 60000\n"
            f"    assert {P}.SCTP_FAST_RETRANSMIT_MISSES == 4\n")
    if kind == "md5":
        return (
            f"    assert bytes_hex({P}.turn_md5("
            f"hex_bytes({b(case['data'])}))) "
            f"== {b(case['expected'])}\n")
    if kind == "long_term_key":
        return (
            f"    assert bytes_hex({P}.turn_long_term_key("
            f"creds({b(case['username'])}, "
            f"{b(case['password'])}, {b(case['realm'])}, "
            f"\"\"))) == {b(case['expected'])}\n")
    if kind == "xor_address":
        return opt_hex(
            f"{P}.turn_xor_address_value({b(case['ip'])}, "
            f"{case['port']}, hex_bytes({b(case['tx'])}))",
            case["expected"])
    if kind == "parse_xor_address":
        return (
            f"    match {P}.turn_parse_xor_address("
            f"hex_bytes({b(case['value'])}), "
            f"hex_bytes({b(case['tx'])})) {{\n"
            "        Option.Some(v) => {\n"
            f"            assert v.0 == {b(case['expected_ip'])}\n"
            f"            assert v.1 == {case['expected_port']}\n"
            "        },\n"
            "        Option.None => assert false,\n"
            "    }\n")
    if kind == "allocate_request":
        return (
            f"    assert bytes_hex({P}.turn_allocate_request("
            f"hex_bytes({b(case['tx'])}), "
            f"{creds_expr(case['credentials'])}, "
            f"{case['lifetime']}, {case['family']}, "
            f"{b(case['even_port'])})) "
            f"== {b(case['expected'])}\n")
    if kind == "refresh_request":
        return (
            f"    assert bytes_hex({P}.turn_refresh_request("
            f"hex_bytes({b(case['tx'])}), "
            f"{creds_expr(case['credentials'])}, "
            f"{case['lifetime']})) == {b(case['expected'])}\n")
    if kind == "create_permission_request":
        return opt_hex(
            f"{P}.turn_create_permission_request("
            f"hex_bytes({b(case['tx'])}), "
            f"{creds_expr(case['credentials'])}, "
            f"{b(case['peer_ip'])}, {case['peer_port']})",
            case["expected"])
    if kind == "channel_bind_request":
        return opt_hex(
            f"{P}.turn_channel_bind_request("
            f"hex_bytes({b(case['tx'])}), "
            f"{creds_expr(case['credentials'])}, "
            f"{case['channel']}, {b(case['peer_ip'])}, "
            f"{case['peer_port']})", case["expected"])
    if kind == "send_indication":
        return opt_hex(
            f"{P}.turn_send_indication("
            f"hex_bytes({b(case['tx'])}), "
            f"{b(case['peer_ip'])}, {case['peer_port']}, "
            f"hex_bytes({b(case['data'])}))",
            case["expected"])
    if kind == "allocate_response":
        e = case["expected"]
        lines = (
            f"    let allocation = {P}.turn_allocation_new("
            "creds(\"user\", \"pass\", \"\", \"\"))\n"
            f"    let outcome = {P}.turn_handle_allocate_response("
            f"allocation, hex_bytes({b(case['packet'])}), "
            f"{case['now_ms']})\n"
            f"    assert outcome.action == {b(e['action'])}\n"
            f"    assert outcome.error_code == {e['error_code']}\n"
            f"    assert outcome.allocation.phase "
            f"== {b(e['phase'])}\n")
        if "realm" in e and e["realm"]:
            lines += (
                "    assert outcome.allocation.credentials.realm "
                f"== {b(e['realm'])}\n"
                "    assert outcome.allocation.credentials.nonce "
                f"== {b(e['nonce'])}\n")
        if "relayed_ip" in e:
            lines += (
                "    assert outcome.allocation.relayed_ip "
                f"== {b(e['relayed_ip'])}\n"
                "    assert outcome.allocation.relayed_port "
                f"== {e['relayed_port']}\n"
                "    assert outcome.allocation.mapped_ip "
                f"== {b(e['mapped_ip'])}\n"
                "    assert outcome.allocation.mapped_port "
                f"== {e['mapped_port']}\n"
                "    assert outcome.allocation.lifetime_s "
                f"== {e['lifetime_s']}\n"
                "    assert outcome.allocation.expires_ms "
                f"== {e['expires_ms']}\n")
        return lines
    if kind == "refresh_response":
        return (
            f"    let allocation = {P}.turn_allocation_new("
            "creds(\"user\", \"pass\", \"example.org\", "
            "\"nonce1\"))\n"
            "    allocation.phase = \"allocated\"\n"
            "    allocation.lifetime_s = 600\n"
            "    allocation.expires_ms = 605000\n"
            f"    let outcome = {P}.turn_handle_refresh_response("
            f"allocation, hex_bytes({b(case['packet'])}), "
            f"{case['now_ms']})\n"
            f"    assert outcome.action "
            f"== {b(case['expected_action'])}\n"
            f"    assert outcome.allocation.phase "
            f"== {b(case['expected_phase'])}\n"
            f"    assert outcome.allocation.expires_ms "
            f"== {case['expected_expires']}\n"
            f"    assert outcome.allocation.lifetime_s "
            f"== {case['expected_lifetime']}\n")
    if kind == "permission_channel":
        return (
            f"    let allocation = {P}.turn_allocation_new("
            "creds(\"u\", \"p\", \"r\", \"n\"))\n"
            "    allocation.phase = \"allocated\"\n"
            "    allocation.expires_ms = 1000000\n"
            "    allocation.lifetime_s = 600\n"
            f"    allocation = {P}.turn_permission_installed("
            "allocation, \"198.51.100.3\", 1000)\n"
            f"    assert {P}.turn_permission_active("
            "allocation.clone(), \"198.51.100.3\", 300999)\n"
            f"    assert !{P}.turn_permission_active("
            "allocation.clone(), \"198.51.100.3\", 301000)\n"
            f"    assert !{P}.turn_permission_active("
            "allocation.clone(), \"198.51.100.4\", 2000)\n"
            f"    allocation = {P}.turn_channel_installed("
            "allocation, 16384, \"198.51.100.3\", 9000, 1000)\n"
            f"    assert {P}.turn_channel_active("
            "allocation.clone(), 16384, 600999)\n"
            f"    assert !{P}.turn_channel_active("
            "allocation.clone(), 16384, 601000)\n"
            f"    allocation = {P}.turn_permission_installed("
            "allocation, \"198.51.100.3\", 200000)\n"
            "    assert allocation.permissions.len() == 1\n"
            f"    assert {P}.turn_permission_active("
            "allocation.clone(), \"198.51.100.3\", 499999)\n")
    if kind == "refresh_due":
        return (
            f"    let allocation = {P}.turn_allocation_new("
            "creds(\"u\", \"p\", \"r\", \"n\"))\n"
            f"    assert {P}.turn_refresh_due_ms("
            "allocation.clone()) == 0\n"
            "    allocation.lifetime_s = 600\n"
            "    allocation.expires_ms = 602000\n"
            f"    assert {P}.turn_refresh_due_ms("
            "allocation.clone()) == 542000\n"
            "    allocation.lifetime_s = 60\n"
            "    allocation.expires_ms = 62000\n"
            f"    assert {P}.turn_refresh_due_ms("
            "allocation.clone()) == 32000\n"
            "    allocation.lifetime_s = 120\n"
            "    allocation.expires_ms = 122000\n"
            f"    assert {P}.turn_refresh_due_ms("
            "allocation.clone()) == 62000\n")
    if kind == "prune":
        return (
            f"    let allocation = {P}.turn_allocation_new("
            "creds(\"u\", \"p\", \"r\", \"n\"))\n"
            "    allocation.phase = \"allocated\"\n"
            "    allocation.expires_ms = 602000\n"
            "    allocation.lifetime_s = 600\n"
            f"    allocation = {P}.turn_permission_installed("
            "allocation, \"198.51.100.3\", 2000)\n"
            f"    allocation = {P}.turn_channel_installed("
            "allocation, 16384, \"198.51.100.3\", 9000, 2000)\n"
            f"    let pruned = {P}.turn_prune("
            "allocation.clone(), 301999)\n"
            "    assert pruned.phase == \"allocated\"\n"
            "    assert pruned.permissions.len() == 1\n"
            f"    let pruned = {P}.turn_prune("
            "allocation.clone(), 302000)\n"
            "    assert pruned.permissions.len() == 0\n"
            "    assert pruned.channels.len() == 1\n"
            f"    let pruned = {P}.turn_prune("
            "allocation.clone(), 602000)\n"
            "    assert pruned.phase == \"expired\"\n"
            "    assert pruned.channels.len() == 0\n")
    if kind == "channel_data":
        return (
            f"    let frame = {P}.turn_channel_data_encode("
            f"{case['channel']}, hex_bytes({b(case['data'])}))\n"
            f"    assert bytes_hex(frame.clone()) "
            f"== {b(case['expected'])}\n"
            f"    match {P}.turn_channel_data_parse(frame) {{\n"
            "        Option.Some(v) => {\n"
            f"            assert v.0 == {case['channel']}\n"
            f"            assert bytes_hex(v.1) "
            f"== {b(case['data'])}\n"
            "        },\n"
            "        Option.None => assert false,\n"
            "    }\n")
    if kind == "channel_data_bad":
        return (
            f"    assert {P}.turn_channel_data_parse("
            f"hex_bytes({b(case['packet'])})).is_none()\n")
    if kind == "data_indication":
        return (
            f"    match {P}.turn_data_indication_parse("
            f"hex_bytes({b(case['packet'])})) {{\n"
            "        Option.Some(v) => {\n"
            "            assert v.action == \"data\"\n"
            f"            assert v.peer_ip "
            f"== {b(case['expected_ip'])}\n"
            f"            assert v.peer_port "
            f"== {case['expected_port']}\n"
            f"            assert bytes_hex(v.data) "
            f"== {b(case['expected_data'])}\n"
            "        },\n"
            "        Option.None => assert false,\n"
            "    }\n")
    if kind == "gather":
        lines = (
            f"    let gatherer = {P}.ice_gatherer_new("
            f"{b(case['expect_srflx'])}, "
            f"{b(case['expect_relay'])})\n")
        for op in case["ops"]:
            if op[0] == "host":
                lines += (
                    f"    gatherer = {P}.ice_gather_host("
                    f"gatherer, {b(op[1])}, {op[2]}, {op[3]}, "
                    f"{op[4]})\n")
            elif op[0] == "host_done":
                lines += (f"    gatherer = "
                          f"{P}.ice_gather_host_done(gatherer)\n")
            elif op[0] == "srflx":
                lines += (
                    f"    let base = {P}.ice_candidate_new("
                    f"{P}.IceCandidateType.Host, {b(op[1])}, "
                    f"{op[2]}, 1, 65535)\n"
                    f"    gatherer = {P}.ice_gather_srflx("
                    f"gatherer, base, {b(op[3])}, {op[4]})\n")
            elif op[0] == "srflx_failed":
                lines += (f"    gatherer = "
                          f"{P}.ice_gather_srflx_failed(gatherer)\n")
            elif op[0] == "relay":
                lines += (
                    f"    gatherer = {P}.ice_gather_relay("
                    f"gatherer, {b(op[1])}, {op[2]}, {b(op[3])}, "
                    f"{op[4]}, {op[5]})\n")
            elif op[0] == "relay_failed":
                lines += (f"    gatherer = "
                          f"{P}.ice_gather_relay_failed(gatherer)\n")
        lines += (
            f"    assert gatherer.state "
            f"== {b(case['expected_state'])}\n"
            f"    assert gatherer.candidates.len() "
            f"== {len(case['expected_candidates'])}\n")
        for i, c in enumerate(case["expected_candidates"]):
            lines += (
                f"    assert {P}.IceCandidateType.code("
                f"gatherer.candidates[{i}].kind) "
                f"== {b(c['kind'])}\n"
                f"    assert gatherer.candidates[{i}].ip "
                f"== {b(c['ip'])}\n"
                f"    assert gatherer.candidates[{i}].port "
                f"== {c['port']}\n"
                f"    assert gatherer.candidates[{i}].priority "
                f"== {c['priority']}\n"
                f"    assert gatherer.candidates[{i}].related_ip "
                f"== {b(c['related_ip'])}\n"
                f"    assert gatherer.candidates[{i}].related_port "
                f"== {c['related_port']}\n")
        return lines
    if kind in ("agent_nomination", "agent_controlled",
                "agent_role_conflict", "agent_pair_failure"):
        local = ", ".join(candidate_expr(c)
                          for c in case["local"])
        remote = ", ".join(candidate_expr(c)
                           for c in case["remote"])
        lines = (
            f"    let local: Vec<{P}.IceCandidate> = [{local}]\n"
            f"    let remote: Vec<{P}.IceCandidate> = [{remote}]\n")
        if kind == "agent_nomination":
            lines += (
                f"    let agent = {P}.ice_agent_new("
                f"{P}.IceRole.Controlling, {case['tie_breaker']}, "
                "local.clone(), remote.clone())\n"
                f"    let out = {P}.ice_agent_next_check(agent, "
                "0, hex_bytes(\"0102030405060708090a0b0c\"), "
                "\"remote:local\", "
                "std.bytes.of_str(\"password\"))\n"
                "    assert out.action == \"check\"\n"
                "    assert out.pair_index == 0\n"
                "    assert out.request.len() > 20\n"
                f"    let paced = {P}.ice_agent_next_check("
                "out.agent.clone(), 10, "
                "hex_bytes(\"0102030405060708090a0b0c\"), "
                "\"remote:local\", "
                "std.bytes.of_str(\"password\"))\n"
                "    assert paced.action == \"paced\"\n"
                f"    let valid = {P}.ice_agent_check_succeeded("
                "out.agent.clone(), 0, false)\n"
                "    assert valid.action == \"valid_pair\"\n"
                f"    let nominate = {P}.ice_agent_next_check("
                "valid.agent.clone(), 100, "
                "hex_bytes(\"1112131415161718191a1b1c\"), "
                "\"remote:local\", "
                "std.bytes.of_str(\"password\"))\n"
                "    assert nominate.action == \"nominate\"\n"
                "    assert nominate.pair_index == 0\n"
                f"    let done = {P}.ice_agent_check_succeeded("
                "nominate.agent.clone(), 0, false)\n"
                "    assert done.action == \"completed\"\n"
                f"    match {P}.ice_agent_selected("
                "done.agent.clone()) {\n"
                "        Option.Some(pair) => {\n"
                "            assert pair.nominated\n"
                "            assert pair.local_index == 0\n"
                "            assert pair.remote_index == 0\n"
                "        },\n"
                "        Option.None => assert false,\n"
                "    }\n")
        elif kind == "agent_controlled":
            lines += (
                f"    let agent = {P}.ice_agent_new("
                f"{P}.IceRole.Controlled, {case['tie_breaker']}, "
                "local.clone(), remote.clone())\n"
                f"    let out = {P}.ice_agent_next_check(agent, "
                "0, hex_bytes(\"0102030405060708090a0b0c\"), "
                "\"remote:local\", "
                "std.bytes.of_str(\"password\"))\n"
                "    assert out.action == \"check\"\n"
                f"    let done = {P}.ice_agent_check_succeeded("
                "out.agent.clone(), out.pair_index, true)\n"
                "    assert done.action == \"completed\"\n"
                f"    match {P}.ice_agent_selected("
                "done.agent.clone()) {\n"
                "        Option.Some(pair) => "
                "assert pair.nominated,\n"
                "        Option.None => assert false,\n"
                "    }\n")
        elif kind == "agent_role_conflict":
            lines += (
                f"    let agent = {P}.ice_agent_new("
                f"{P}.IceRole.Controlling, 100, "
                "local.clone(), remote.clone())\n"
                f"    let out = {P}.ice_agent_next_check(agent, "
                "0, hex_bytes(\"0102030405060708090a0b0c\"), "
                "\"remote:local\", "
                "std.bytes.of_str(\"password\"))\n"
                f"    let switched = {P}.ice_agent_check_error("
                "out.agent.clone(), 0, 487, "
                f"{P}.IceRole.Controlling, 200)\n"
                "    assert switched.action "
                "== \"switched_role_retry\"\n"
                f"    assert {P}.IceRole.code(switched.agent.role) "
                "== \"controlled\"\n"
                f"    let kept = {P}.ice_agent_check_error("
                "out.agent.clone(), 0, 487, "
                f"{P}.IceRole.Controlling, 50)\n"
                "    assert kept.action == \"keep_role_retry\"\n"
                f"    assert {P}.IceRole.code(kept.agent.role) "
                "== \"controlling\"\n")
        else:
            lines += (
                f"    let agent = {P}.ice_agent_new("
                f"{P}.IceRole.Controlling, {case['tie_breaker']}, "
                "local.clone(), remote.clone())\n"
                f"    let out = {P}.ice_agent_next_check(agent, "
                "0, hex_bytes(\"0102030405060708090a0b0c\"), "
                "\"remote:local\", "
                "std.bytes.of_str(\"password\"))\n"
                "    assert out.action == \"check\"\n"
                f"    let failed = {P}.ice_agent_check_error("
                "out.agent.clone(), out.pair_index, 500, "
                f"{P}.IceRole.Controlled, 1)\n"
                "    assert failed.action == \"pair_failed\"\n"
                f"    let next = {P}.ice_agent_next_check("
                "failed.agent.clone(), 100, "
                "hex_bytes(\"1112131415161718191a1b1c\"), "
                "\"remote:local\", "
                "std.bytes.of_str(\"password\"))\n"
                "    assert next.action == \"check\"\n"
                "    assert next.pair_index != out.pair_index\n")
        return lines
    if kind == "congestion":
        lines = (
            f"    let congestion = {P}.sctp_congestion_new("
            f"{case['mtu']}, {case['peer_rwnd']})\n")
        for step, e in zip(case["steps"], case["expected"]):
            if step[0] == "send":
                lines += (
                    f"    congestion = {P}.sctp_congestion_on_send("
                    f"congestion, {step[1]}, {step[2]}, "
                    f"{step[3]})\n")
            elif step[0] == "sack":
                gaps = ", ".join(
                    f"({g[0]}, {g[1]})" for g in step[2])
                lines += (
                    f"    let outcome = "
                    f"{P}.sctp_congestion_on_sack(congestion, "
                    f"{step[1]}, [{gaps}], {step[3]}, "
                    f"{step[4]})\n"
                    "    congestion = outcome.congestion\n"
                    f"    assert outcome.action == {b(e['action'])}\n"
                    f"    assert outcome.bytes_acked "
                    f"== {e['bytes_acked']}\n"
                    f"    assert outcome.retransmit "
                    f"== {e['retransmit']}\n")
            elif step[0] == "timeout":
                lines += (
                    f"    let outcome = "
                    f"{P}.sctp_congestion_on_timeout_check("
                    f"congestion, {step[1]})\n"
                    "    congestion = outcome.congestion\n"
                    f"    assert outcome.action == {b(e['action'])}\n"
                    f"    assert outcome.retransmit "
                    f"== {e['retransmit']}\n")
            elif step[0] == "rtt":
                lines += (
                    f"    congestion = "
                    f"{P}.sctp_congestion_rtt_sample("
                    f"congestion, {step[1]})\n")
            elif step[0] == "can_send":
                want = "true" if e["action"] == "can_send" \
                    else "false"
                lines += (
                    f"    assert {P}.sctp_congestion_can_send("
                    f"congestion.clone(), {step[1]}) == {want}\n")
            lines += (
                f"    assert congestion.cwnd == {e['cwnd']}\n"
                f"    assert congestion.ssthresh "
                f"== {e['ssthresh']}\n"
                f"    assert congestion.partial_bytes_acked "
                f"== {e['partial']}\n"
                f"    assert congestion.flight_size "
                f"== {e['flight']}\n"
                f"    assert congestion.srtt_ms == {e['srtt']}\n"
                f"    assert congestion.rttvar_ms "
                f"== {e['rttvar']}\n"
                f"    assert congestion.rto_ms == {e['rto']}\n"
                f"    assert congestion.outstanding.len() "
                f"== {len(e['outstanding'])}\n")
        return lines
    raise ValueError(f"unknown kind {kind}")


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
    fixture = json.loads(
        (contract / "fixtures" / "voip11i.json").read_text())
    cases = fixture["cases"]
    parts = []
    for case in cases:
        parts.append(
            f'test "{case["id"]} {case["kind"]}" {{\n'
            f"{gen(case)}}}\n")
    env = dict(os.environ)
    env["BLOOD_NO_VERDICT_CACHE"] = "1"
    env["NO_COLOR"] = "1"
    chunk = 40
    total_passed = 0
    for start in range(0, len(cases), chunk):
        name = f"sealed_11i_tests_{start // chunk}.blood"
        prelude = PRELUDE.replace(
            "namespace parcel11_voip.sealed11i",
            f"namespace parcel11_voip.sealed11i{start // chunk}")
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
    print(f"sealed parcel11 11i: {len(cases)} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
