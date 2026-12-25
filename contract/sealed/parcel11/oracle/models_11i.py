#!/usr/bin/env python3
"""Independent models for parcel 11 slice 11i.

TURN (RFC 8656), ICE gathering/nomination (RFC 8445) and
SCTP congestion control (RFC 4960), transcribed from the
RFCs without reading the candidate. STUN framing comes
from the slice 11d models.
"""
from __future__ import annotations

import hashlib
import ipaddress
import struct

from seal_11d_models import encode_stun, parse_attrs, stun_attr

PIN = "162a04aa152007cdb9f7fe817dfd8aa6381cc9d2"
CASES: list[dict] = []


def add(kind: str, desc: str, **kw) -> None:
    CASES.append({"kind": kind, "desc": desc, **kw})


MAGIC = bytes.fromhex("2112a442")


def long_term_key(username: str, realm: str,
                  password: str) -> bytes:
    return hashlib.md5(
        f"{username}:{realm}:{password}".encode()).digest()


def xor_address_value(ip: str, port: int,
                      tx: bytes) -> bytes | None:
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return None
    packed = addr.packed
    if addr.version == 4:
        mask = MAGIC
        family = 1
    else:
        mask = MAGIC + tx
        family = 2
    xored = bytes(a ^ b for a, b in zip(packed, mask))
    return (struct.pack(">BBH", 0, family, port ^ 0x2112)
            + xored)


def parse_xor_address(value: bytes,
                      tx: bytes) -> tuple[str, int] | None:
    if len(value) < 4:
        return None
    port = struct.unpack(">H", value[2:4])[0] ^ 0x2112
    if value[1] == 1 and len(value) >= 8:
        raw = bytes(a ^ b for a, b in zip(value[4:8], MAGIC))
        return str(ipaddress.IPv4Address(raw)), port
    if value[1] == 2 and len(value) >= 20:
        mask = MAGIC + tx
        raw = bytes(a ^ b for a, b in zip(value[4:20], mask))
        return str(ipaddress.IPv6Address(raw)), port
    return None


def credentials_attrs(username: str, realm: str,
                      nonce: str) -> bytes:
    if not realm:
        return b""
    return (stun_attr(6, username.encode())
            + stun_attr(20, realm.encode())
            + stun_attr(21, nonce.encode()))


def key_option(username: str, realm: str,
               password: str) -> bytes | None:
    if not realm:
        return None
    return long_term_key(username, realm, password)


def allocate_request(tx: bytes, username: str,
                     password: str, realm: str, nonce: str,
                     lifetime: int, family: int,
                     even_port: bool) -> bytes:
    attrs = stun_attr(25, bytes([17, 0, 0, 0]))
    if lifetime > 0:
        attrs += stun_attr(13, struct.pack(">I", lifetime))
    if family > 0:
        attrs += stun_attr(23, bytes([family, 0, 0, 0]))
    if even_port:
        attrs += stun_attr(24, bytes([0x80]))
    attrs += credentials_attrs(username, realm, nonce)
    return encode_stun(3, tx, attrs,
                       key_option(username, realm, password),
                       True)


def refresh_request(tx: bytes, username: str, password: str,
                    realm: str, nonce: str,
                    lifetime: int) -> bytes:
    attrs = stun_attr(13, struct.pack(">I", lifetime))
    attrs += credentials_attrs(username, realm, nonce)
    return encode_stun(4, tx, attrs,
                       key_option(username, realm, password),
                       True)


def create_permission_request(tx: bytes, username: str,
                              password: str, realm: str,
                              nonce: str, peer_ip: str,
                              peer_port: int) -> bytes | None:
    value = xor_address_value(peer_ip, peer_port, tx)
    if value is None:
        return None
    attrs = stun_attr(18, value)
    attrs += credentials_attrs(username, realm, nonce)
    return encode_stun(8, tx, attrs,
                       key_option(username, realm, password),
                       True)


def channel_bind_request(tx: bytes, username: str,
                         password: str, realm: str,
                         nonce: str, channel: int,
                         peer_ip: str,
                         peer_port: int) -> bytes | None:
    if channel < 0x4000 or channel > 0x7FFF:
        return None
    value = xor_address_value(peer_ip, peer_port, tx)
    if value is None:
        return None
    attrs = stun_attr(12, struct.pack(">HH", channel, 0))
    attrs += stun_attr(18, value)
    attrs += credentials_attrs(username, realm, nonce)
    return encode_stun(9, tx, attrs,
                       key_option(username, realm, password),
                       True)


def send_indication(tx: bytes, peer_ip: str, peer_port: int,
                    data: bytes) -> bytes | None:
    value = xor_address_value(peer_ip, peer_port, tx)
    if value is None:
        return None
    attrs = stun_attr(18, value) + stun_attr(19, data)
    return encode_stun(22, tx, attrs, None, True)


def error_code(packet: bytes) -> int:
    for attr_type, value in parse_attrs(packet):
        if attr_type == 9 and len(value) >= 4:
            klass = value[2] & 7
            number = value[3]
            if 3 <= klass <= 6 and number <= 99:
                return klass * 100 + number
            return 0
    return 0


def handle_allocate(phase: str, packet: bytes,
                    now_ms: int) -> dict:
    msg_type = struct.unpack(">H", packet[:2])[0]
    tx = packet[8:20]
    attrs = parse_attrs(packet)
    if msg_type == 275:
        code = error_code(packet)
        realm = nonce = ""
        for attr_type, value in attrs:
            if attr_type == 20:
                realm = value.decode()
            elif attr_type == 21:
                nonce = value.decode()
        return {"phase": "unauthenticated",
                "error_code": code,
                "action": ("retry_with_credentials"
                           if code in (401, 438) else "failed"),
                "realm": realm, "nonce": nonce}
    if msg_type != 259:
        return {"phase": phase, "error_code": 0,
                "action": "unexpected_message"}
    relayed = ("", 0)
    mapped = ("", 0)
    lifetime = 600
    for attr_type, value in attrs:
        if attr_type == 22:
            relayed = parse_xor_address(value, tx) or relayed
        elif attr_type == 32:
            mapped = parse_xor_address(value, tx) or mapped
        elif attr_type == 13 and len(value) >= 4:
            lifetime = struct.unpack(">I", value[:4])[0]
    return {"phase": "allocated", "error_code": 0,
            "action": "allocated",
            "relayed_ip": relayed[0],
            "relayed_port": relayed[1],
            "mapped_ip": mapped[0], "mapped_port": mapped[1],
            "lifetime_s": lifetime,
            "expires_ms": now_ms + lifetime * 1000}


def channel_data_encode(channel: int, data: bytes) -> bytes:
    out = struct.pack(">HH", channel, len(data)) + data
    while len(out) % 4:
        out += b"\x00"
    return out


# ICE gathering/nomination model.

TYPE_PREF = {"host": 126, "prflx": 110, "srflx": 100,
             "relay": 0}


def candidate_priority(kind: str, local: int,
                       component: int) -> int:
    local = min(local, 65535)
    component = max(1, min(component, 256))
    return (TYPE_PREF[kind] << 24) + (local << 8) \
        + (256 - component)


def make_candidate(kind: str, ip: str, port: int,
                   component: int, local: int,
                   related_ip: str = "",
                   related_port: int = 0) -> dict:
    return {"foundation": f"{kind}-{ip}-udp",
            "component": component, "transport": "udp",
            "priority": candidate_priority(kind, local,
                                           component),
            "ip": ip, "port": port, "kind": kind,
            "related_ip": related_ip,
            "related_port": related_port}


class Gatherer:
    def __init__(self, expect_srflx: bool,
                 expect_relay: bool):
        self.state = "new"
        self.host_done = False
        self.srflx_done = not expect_srflx
        self.relay_done = not expect_relay
        self.candidates: list[dict] = []

    def _add(self, candidate: dict) -> None:
        if self.state == "new":
            self.state = "gathering"
        for existing in self.candidates:
            if (existing["ip"] == candidate["ip"]
                    and existing["port"] == candidate["port"]
                    and existing["kind"] == candidate["kind"]
                    and existing["component"]
                    == candidate["component"]):
                return
        self.candidates.append(candidate)

    def _maybe_complete(self) -> None:
        if self.host_done and self.srflx_done \
                and self.relay_done:
            self.state = "complete"
            self.candidates = sorted(
                self.candidates,
                key=lambda c: -c["priority"])

    def host(self, ip: str, port: int, component: int,
             local: int) -> None:
        self._add(make_candidate("host", ip, port,
                                 component, local))

    def host_done_fn(self) -> None:
        self.host_done = True
        if self.state == "new":
            self.state = "gathering"
        self._maybe_complete()

    def srflx(self, base: dict, ip: str, port: int) -> None:
        self._add(make_candidate(
            "srflx", ip, port, base["component"], 65535,
            base["ip"], base["port"]))
        self.srflx_done = True
        self._maybe_complete()

    def srflx_failed(self) -> None:
        self.srflx_done = True
        if self.state == "new":
            self.state = "gathering"
        self._maybe_complete()

    def relay(self, ip: str, port: int, mapped_ip: str,
              mapped_port: int, component: int) -> None:
        self._add(make_candidate(
            "relay", ip, port, component, 65535,
            mapped_ip, mapped_port))
        self.relay_done = True
        self._maybe_complete()

    def relay_failed(self) -> None:
        self.relay_done = True
        if self.state == "new":
            self.state = "gathering"
        self._maybe_complete()


def pair_priority(controlling: int, controlled: int) -> int:
    return ((1 << 32) * min(controlling, controlled)
            + 2 * max(controlling, controlled)
            + (1 if controlling > controlled else 0))


# SCTP congestion model (RFC 4960), integer ms.

class Congestion:
    def __init__(self, mtu: int, peer_rwnd: int):
        self.mtu = mtu
        self.cwnd = min(4 * mtu, max(2 * mtu, 4380))
        self.ssthresh = peer_rwnd
        self.partial = 0
        self.flight = 0
        self.peer_rwnd = peer_rwnd
        self.srtt = 0
        self.rttvar = 0
        self.rto = 3000
        self.has_rtt = False
        self.outstanding: list[dict] = []

    def send(self, tsn: int, size: int, now: int) -> None:
        self.outstanding.append(
            {"tsn": tsn, "bytes": size, "sent": now,
             "miss": 0, "retransmitted": False})
        self.flight += size

    def rtt_sample(self, sample: int) -> None:
        if not self.has_rtt:
            self.srtt = sample
            self.rttvar = sample // 2
            self.has_rtt = True
        else:
            diff = abs(self.srtt - sample)
            self.rttvar = (3 * self.rttvar + diff) // 4
            self.srtt = (7 * self.srtt + sample) // 8
        self.rto = max(1000, min(60000,
                                 self.srtt + 4 * self.rttvar))

    def on_sack(self, cumulative: int,
                gaps: list[tuple[int, int]], peer_rwnd: int,
                now: int) -> dict:
        self.peer_rwnd = peer_rwnd

        def acked(tsn: int) -> bool:
            if tsn <= cumulative:
                return True
            return any(cumulative + s <= tsn
                       <= cumulative + e for s, e in gaps)

        bytes_acked = 0
        kept = []
        sample = None
        for chunk in self.outstanding:
            if acked(chunk["tsn"]):
                bytes_acked += chunk["bytes"]
                if not chunk["retransmitted"] \
                        and now >= chunk["sent"]:
                    sample = now - chunk["sent"]
            else:
                kept.append(chunk)
        self.outstanding = kept
        self.flight = max(0, self.flight - bytes_acked)
        highest_gap = cumulative
        for _, end in gaps:
            highest_gap = max(highest_gap, cumulative + end)
        if highest_gap != cumulative:
            for chunk in self.outstanding:
                if chunk["tsn"] < highest_gap:
                    chunk["miss"] += 1
        if bytes_acked > 0:
            if self.cwnd <= self.ssthresh:
                self.cwnd += min(bytes_acked, self.mtu)
            else:
                self.partial += bytes_acked
                if self.partial >= self.cwnd \
                        and self.flight >= self.cwnd:
                    self.partial -= self.cwnd
                    self.cwnd += self.mtu
        if sample is not None:
            self.rtt_sample(sample)
        retransmit = []
        for chunk in self.outstanding:
            if chunk["miss"] >= 4 \
                    and not chunk["retransmitted"]:
                retransmit.append(chunk["tsn"])
                chunk["retransmitted"] = True
                chunk["miss"] = 0
                chunk["sent"] = now
        if retransmit:
            self.ssthresh = max(self.cwnd // 2, 4 * self.mtu)
            self.cwnd = self.ssthresh
            self.partial = 0
            return {"action": "fast_retransmit",
                    "retransmit": retransmit,
                    "bytes_acked": bytes_acked}
        return {"action": "acked" if bytes_acked else
                "duplicate_sack",
                "retransmit": [], "bytes_acked": bytes_acked}

    def on_timeout(self, now: int) -> dict:
        if not self.outstanding:
            return {"action": "idle", "retransmit": [],
                    "bytes_acked": 0}
        oldest = self.outstanding[0]
        if now < oldest["sent"] + self.rto:
            return {"action": "waiting", "retransmit": [],
                    "bytes_acked": 0}
        self.ssthresh = max(self.cwnd // 2, 4 * self.mtu)
        self.cwnd = self.mtu
        self.partial = 0
        self.rto = max(1000, min(60000, self.rto * 2))
        oldest["retransmitted"] = True
        oldest["sent"] = now
        oldest["miss"] = 0
        return {"action": "timeout_retransmit",
                "retransmit": [oldest["tsn"]],
                "bytes_acked": 0}

    def snapshot(self) -> dict:
        return {"cwnd": self.cwnd, "ssthresh": self.ssthresh,
                "partial": self.partial,
                "flight": self.flight, "srtt": self.srtt,
                "rttvar": self.rttvar, "rto": self.rto,
                "outstanding": [c["tsn"]
                                for c in self.outstanding]}
