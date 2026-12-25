#!/usr/bin/env python3
"""Seal parcel 11 slice 11i, append-only after P11-3230.

Cases are computed by models_11i.py independently of the
candidate. The first 3230 checks must stay byte-identical
in id/kind/desc; this script refuses to seal over a
different prefix.
"""
from __future__ import annotations

import hashlib
import json
import struct
from pathlib import Path

from models_11i import (CASES, PIN, Congestion, Gatherer, add,
                        allocate_request,
                        channel_bind_request,
                        channel_data_encode,
                        create_permission_request,
                        handle_allocate, long_term_key,
                        make_candidate, parse_xor_address,
                        refresh_request, send_indication,
                        xor_address_value)
from seal_11d_models import encode_stun, stun_attr

ROOT = Path(__file__).resolve().parents[4]
CONTRACT = ROOT / "contract" / "sealed" / "parcel11"
PREFIX = 3230


def hx(data: bytes | None) -> str | None:
    return None if data is None else data.hex()


def tx(seed: int) -> bytes:
    return bytes((seed + i) & 255 for i in range(12))


add("constants11i", "turn ice sctp congestion constants")
for n, message in enumerate((b"", b"abc", b"a" * 55,
                             b"a" * 56, b"a" * 64,
                             bytes(range(256)))):
    add("md5", f"md5 {n}", data=message.hex(),
        expected=hashlib.md5(message).hexdigest())
for user, realm, password in (
        ("user", "example.org", "pass"),
        ("u", "r", "p"), ("", "realm", ""),
        ("longusername", "whatsapp.net", "s3cret")):
    add("long_term_key", f"long term key {user} {realm}",
        username=user, realm=realm, password=password,
        expected=long_term_key(user, realm, password).hex())

for ip, port in (("203.0.113.7", 50000), ("192.0.2.9", 40000),
                 ("0.0.0.0", 0), ("255.255.255.255", 65535),
                 ("2001:db8::1", 3478), ("::1", 9),
                 ("fe80::abcd:1234", 5060),
                 ("2001:db8:0:0:1:0:0:1", 1000)):
    value = xor_address_value(ip, port, tx(3))
    add("xor_address", f"xor address {ip} {port}", ip=ip,
        port=port, tx=tx(3).hex(), expected=hx(value))
    parsed = parse_xor_address(value, tx(3))
    add("parse_xor_address", f"parse xor address {ip} {port}",
        value=value.hex(), tx=tx(3).hex(),
        expected_ip=parsed[0], expected_port=parsed[1])
for ip in ("999.1.1.1", "not-an-ip", "1.2.3", "2001:::1"):
    add("xor_address", f"xor address invalid {ip}", ip=ip,
        port=1000, tx=tx(3).hex(), expected=None)

CREDS = {"username": "user", "password": "pass",
         "realm": "example.org", "nonce": "nonce1"}
NO_CREDS = {"username": "user", "password": "pass",
            "realm": "", "nonce": ""}
for n, (creds, lifetime, family, even) in enumerate((
        (NO_CREDS, 600, 1, False), (CREDS, 600, 1, False),
        (CREDS, 0, 0, False), (CREDS, 3600, 2, True),
        (NO_CREDS, 0, 0, True))):
    add("allocate_request", f"allocate request {n}",
        tx=tx(n + 1).hex(), credentials=creds,
        lifetime=lifetime, family=family, even_port=even,
        expected=allocate_request(
            tx(n + 1), creds["username"], creds["password"],
            creds["realm"], creds["nonce"], lifetime, family,
            even).hex())
for n, lifetime in enumerate((600, 0, 60)):
    add("refresh_request", f"refresh request {n}",
        tx=tx(10 + n).hex(), credentials=CREDS,
        lifetime=lifetime,
        expected=refresh_request(
            tx(10 + n), CREDS["username"], CREDS["password"],
            CREDS["realm"], CREDS["nonce"], lifetime).hex())
for n, (ip, port) in enumerate((("198.51.100.3", 9000),
                                ("2001:db8::5", 5060))):
    add("create_permission_request",
        f"create permission request {n}", tx=tx(20 + n).hex(),
        credentials=CREDS, peer_ip=ip, peer_port=port,
        expected=hx(create_permission_request(
            tx(20 + n), CREDS["username"], CREDS["password"],
            CREDS["realm"], CREDS["nonce"], ip, port)))
    add("channel_bind_request", f"channel bind request {n}",
        tx=tx(30 + n).hex(), credentials=CREDS,
        channel=16384 + n, peer_ip=ip, peer_port=port,
        expected=hx(channel_bind_request(
            tx(30 + n), CREDS["username"], CREDS["password"],
            CREDS["realm"], CREDS["nonce"], 16384 + n, ip,
            port)))
add("channel_bind_request", "channel bind bad channel",
    tx=tx(39).hex(), credentials=CREDS, channel=100,
    peer_ip="198.51.100.3", peer_port=9000, expected=None)
for n, data in enumerate((b"ping", b"", bytes(range(64)))):
    add("send_indication", f"send indication {n}",
        tx=tx(40 + n).hex(), peer_ip="198.51.100.3",
        peer_port=9000, data=data.hex(),
        expected=hx(send_indication(
            tx(40 + n), "198.51.100.3", 9000, data)))

# Allocate responses built by the model.
def error_packet(code: int, realm: str, nonce: str,
                 seed: int) -> bytes:
    attrs = stun_attr(9, bytes([0, 0, code // 100,
                                code % 100]))
    if realm:
        attrs += stun_attr(20, realm.encode())
    if nonce:
        attrs += stun_attr(21, nonce.encode())
    return encode_stun(275, tx(seed), attrs, None, True)


for n, (code, realm, nonce) in enumerate((
        (401, "example.org", "nonce1"),
        (438, "example.org", "nonce2"),
        (403, "", ""), (486, "example.org", "n"))):
    packet = error_packet(code, realm, nonce, 50 + n)
    add("allocate_response", f"allocate error {code}",
        packet=packet.hex(), now_ms=1000,
        expected=handle_allocate("new", packet, 1000))
for n, (relayed, mapped, lifetime) in enumerate((
        (("203.0.113.7", 50000), ("192.0.2.9", 40000), 600),
        (("2001:db8::7", 50001), ("2001:db8::9", 40001), 3600),
        (("203.0.113.8", 50002), None, None))):
    seed = 60 + n
    attrs = stun_attr(22, xor_address_value(
        relayed[0], relayed[1], tx(seed)))
    if mapped:
        attrs += stun_attr(32, xor_address_value(
            mapped[0], mapped[1], tx(seed)))
    if lifetime is not None:
        attrs += stun_attr(13, struct.pack(">I", lifetime))
    packet = encode_stun(259, tx(seed), attrs, None, True)
    add("allocate_response", f"allocate success {n}",
        packet=packet.hex(), now_ms=2000,
        expected=handle_allocate("new", packet, 2000))

for n, lifetime in enumerate((600, 0, 120)):
    attrs = stun_attr(13, struct.pack(">I", lifetime))
    packet = encode_stun(260, tx(70 + n), attrs, None, True)
    add("refresh_response", f"refresh response {n}",
        packet=packet.hex(), now_ms=5000,
        expected_phase="deleted" if lifetime == 0
        else "allocated",
        expected_action="deleted" if lifetime == 0
        else "refreshed",
        expected_expires=5000 + lifetime * 1000,
        expected_lifetime=lifetime)

add("permission_channel", "permission and channel expiry")
add("refresh_due", "allocation refresh due times")
add("prune", "prune expired allocation state")
for n, (channel, data) in enumerate((
        (16384, b"hello"), (32767, b""),
        (20000, bytes(range(100))))):
    add("channel_data", f"channel data {n}", channel=channel,
        data=data.hex(),
        expected=channel_data_encode(channel, data).hex())
add("channel_data_bad", "channel data rejects low number",
    packet=struct.pack(">HH", 100, 2).hex() + "aabb")
add("channel_data_bad", "channel data rejects truncated",
    packet=struct.pack(">HH", 16384, 10).hex() + "aabb")

for n, data in enumerate((b"pong", b"")):
    attrs = stun_attr(18, xor_address_value(
        "198.51.100.3", 9000, tx(80 + n)))
    attrs += stun_attr(19, data)
    packet = encode_stun(23, tx(80 + n), attrs, None, True)
    add("data_indication", f"data indication {n}",
        packet=packet.hex(), expected_ip="198.51.100.3",
        expected_port=9000, expected_data=data.hex())

# Gathering scenarios.
def gather_case(desc: str, expect_srflx: bool,
                expect_relay: bool, ops: list) -> None:
    gatherer = Gatherer(expect_srflx, expect_relay)
    for op in ops:
        kind = op[0]
        if kind == "host":
            gatherer.host(op[1], op[2], op[3], op[4])
        elif kind == "host_done":
            gatherer.host_done_fn()
        elif kind == "srflx":
            base = make_candidate("host", op[1], op[2], 1,
                                  65535)
            gatherer.srflx(base, op[3], op[4])
        elif kind == "srflx_failed":
            gatherer.srflx_failed()
        elif kind == "relay":
            gatherer.relay(op[1], op[2], op[3], op[4], op[5])
        elif kind == "relay_failed":
            gatherer.relay_failed()
    add("gather", desc, expect_srflx=expect_srflx,
        expect_relay=expect_relay, ops=ops,
        expected_state=gatherer.state,
        expected_candidates=gatherer.candidates)


gather_case("gather host only", False, False, [
    ["host", "192.168.1.2", 5000, 1, 65535],
    ["host", "10.0.0.2", 5000, 1, 60000],
    ["host_done"]])
gather_case("gather full with dedupe", True, True, [
    ["host", "192.168.1.2", 5000, 1, 65535],
    ["host", "192.168.1.2", 5000, 1, 65535],
    ["host_done"],
    ["srflx", "192.168.1.2", 5000, "203.0.113.7", 40000],
    ["relay", "198.51.100.9", 50000, "203.0.113.7",
     40000, 1]])
gather_case("gather failures complete", True, True, [
    ["host", "192.168.1.2", 5000, 1, 65535],
    ["host_done"], ["srflx_failed"], ["relay_failed"]])
gather_case("gather incomplete relay pending", True, True, [
    ["host", "192.168.1.2", 5000, 1, 65535],
    ["host_done"],
    ["srflx", "192.168.1.2", 5000, "203.0.113.7", 40000]])
gather_case("gather relay without mapped", False, True, [
    ["host", "192.168.1.2", 5000, 1, 65535],
    ["host_done"],
    ["relay", "198.51.100.9", 50000, "", 0, 1]])

# Agent nomination scenarios: expected actions are the
# RFC 8445 flow transcribed in the model documentation;
# request bytes come from the 11d binding model shape via
# the candidate-independent encode in run generation.
LOCAL = [make_candidate("host", "192.168.1.2", 5000, 1, 65535),
         make_candidate("relay", "198.51.100.9", 50000, 1,
                        65535, "203.0.113.7", 40000)]
REMOTE = [make_candidate("host", "10.0.0.5", 6000, 1, 65535),
          make_candidate("srflx", "203.0.113.20", 40000, 1,
                         65535, "10.0.0.5", 6000)]
add("agent_nomination", "agent regular nomination",
    local=LOCAL, remote=REMOTE, role="controlling",
    tie_breaker=12345)
add("agent_controlled", "agent controlled use-candidate",
    local=LOCAL, remote=REMOTE, role="controlled",
    tie_breaker=999)
add("agent_role_conflict", "agent 487 switch and keep",
    local=LOCAL, remote=REMOTE)
add("agent_pair_failure", "agent pair failure then next",
    local=LOCAL, remote=REMOTE, role="controlling",
    tie_breaker=7)

# Congestion scenarios computed by the model.
def congestion_case(desc: str, mtu: int, rwnd: int,
                    steps: list) -> None:
    model = Congestion(mtu, rwnd)
    expected = []
    for step in steps:
        kind = step[0]
        if kind == "send":
            model.send(step[1], step[2], step[3])
            outcome = {"action": "sent", "retransmit": [],
                       "bytes_acked": 0}
        elif kind == "sack":
            outcome = model.on_sack(
                step[1], [tuple(g) for g in step[2]],
                step[3], step[4])
        elif kind == "timeout":
            outcome = model.on_timeout(step[1])
        elif kind == "rtt":
            model.rtt_sample(step[1])
            outcome = {"action": "rtt", "retransmit": [],
                       "bytes_acked": 0}
        elif kind == "can_send":
            window = min(model.cwnd, model.peer_rwnd)
            can = model.flight + step[1] <= window \
                or model.flight == 0
            outcome = {"action": "can_send" if can
                       else "cannot_send",
                       "retransmit": [], "bytes_acked": 0}
        expected.append({**outcome, **model.snapshot()})
    add("congestion", desc, mtu=mtu, peer_rwnd=rwnd,
        steps=steps, expected=expected)


congestion_case("congestion slow start growth", 1200, 65535, [
    ["send", 100, 1200, 0], ["send", 101, 1200, 0],
    ["send", 102, 1200, 0],
    ["sack", 100, [], 65535, 100],
    ["sack", 102, [], 65535, 200]])
congestion_case("congestion gap fast retransmit", 1200,
                65535,
                [["send", 100 + i, 1200, 0]
                 for i in range(10)]
                + [["sack", 103, [[2, 6]], 65535, 100],
                   ["sack", 103, [[2, 6]], 65535, 200],
                   ["sack", 103, [[2, 6]], 65535, 300],
                   ["sack", 103, [[2, 6]], 65535, 400],
                   ["sack", 109, [], 65535, 500]])
congestion_case("congestion timeout collapse", 1200, 65535, [
    ["send", 200, 1200, 0], ["timeout", 2999],
    ["timeout", 3000], ["timeout", 8999],
    ["timeout", 9000]])
congestion_case("congestion rto estimator", 1200, 65535, [
    ["rtt", 200], ["rtt", 300], ["rtt", 100],
    ["rtt", 5000], ["rtt", 10]])
congestion_case("congestion avoidance partial bytes", 1000,
                5000,
                [["send", 300 + i, 1000, 0]
                 for i in range(5)]
                + [["sack", 304, [], 5000, 50]]
                + [["send", 305 + i, 1000, 50]
                   for i in range(5)]
                + [["sack", 306, [], 5000, 100],
                   ["sack", 309, [], 5000, 150]])
congestion_case("congestion can send window", 1200, 3000, [
    ["can_send", 3000], ["send", 400, 3000, 0],
    ["can_send", 1], ["sack", 400, [], 3000, 80],
    ["can_send", 3000]])
congestion_case("congestion duplicate sack no ack", 1200,
                65535, [
    ["send", 500, 1200, 0],
    ["sack", 499, [], 65535, 100],
    ["sack", 499, [], 65535, 200]])


def main() -> int:
    checks_path = CONTRACT / "checks.json"
    existing = json.loads(checks_path.read_text())
    prefix = existing["checks"][:PREFIX]
    assert len(prefix) == PREFIX
    assert prefix[-1]["id"] == "P11-3230", prefix[-1]
    checks = list(prefix)
    for i, case in enumerate(CASES, PREFIX + 1):
        case = dict(case)
        case["id"] = f"P11-{i:04d}"
        checks.append(case)
    fixture = {"contract": "parcel11", "slice": "11i",
               "oracle_commit": PIN, "blood": "0.0.22",
               "cases": checks[PREFIX:]}
    (CONTRACT / "fixtures" / "voip11i.json").write_text(
        json.dumps(fixture, indent=1, sort_keys=True) + "\n")
    doc = dict(existing)
    doc.update(
        slice="11a+11b+11c+11d+11e+11f+11g+11h+11i",
        total=len(checks), count=len(checks),
        checks=prefix + [
            {"id": c["id"], "kind": c["kind"],
             "desc": c["desc"]} for c in checks[PREFIX:]])
    assert doc["checks"][:PREFIX] == prefix
    checks_path.write_text(
        json.dumps(doc, indent=1, sort_keys=True) + "\n")
    lines = (CONTRACT / "checks.md").read_text().splitlines()
    if "## Slice 11i" in lines:
        lines = lines[:lines.index("## Slice 11i")]
    while lines and lines[-1] == "":
        lines.pop()
    lines[0] = ("# Parcel 11 slices "
                "11a+11b+11c+11d+11e+11f+11g+11h+11i "
                "sealed checks")
    lines[2] = (f"{len(checks)} checks (445 in 11a, 544 in "
                f"11b, 511 in 11c, 429 in 11d, 403 in 11e, "
                f"253 in 11f, 578 in 11g, 67 in 11h, "
                f"{len(CASES)} in 11i).")
    lines += ["", "## Slice 11i", "",
              f"Total: {len(checks)} "
              f"(appended {len(CASES)} after P11-3230)", ""]
    for case in checks[PREFIX:]:
        lines.append(
            f"- {case['id']} {case['kind']}: {case['desc']}")
    (CONTRACT / "checks.md").write_text("\n".join(lines) + "\n")
    files = []
    for path in sorted(CONTRACT.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(CONTRACT).as_posix()
        if rel in ("MANIFEST.json", "MANIFEST.sha256"):
            continue
        if "__pycache__" in rel:
            continue
        raw = path.read_bytes()
        files.append({"bytes": len(raw), "path": rel,
                      "sha256": hashlib.sha256(raw).hexdigest()})
    manifest = {"blood": "0.0.22",
                "checks": ["checks/run_checks.py"],
                "file_count": len(files), "files": files,
                "oracle_pin": PIN, "parcel": "parcel11",
                "slice": "11a+11b+11c+11d+11e+11f+11g+11h+11i"}
    manifest_path = CONTRACT / "MANIFEST.json"
    manifest_path.write_text(
        json.dumps(manifest, indent=1, sort_keys=True) + "\n")
    companion = {f["path"]: f["sha256"] for f in files}
    companion["MANIFEST.json"] = hashlib.sha256(
        manifest_path.read_bytes()).hexdigest()
    (CONTRACT / "MANIFEST.sha256").write_text(
        "".join(f"{digest}  {rel}\n"
                for rel, digest in sorted(companion.items())))
    print(f"sealed {len(checks)} checks "
          f"({len(CASES)} appended), "
          f"{len(files)} manifest entries")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
