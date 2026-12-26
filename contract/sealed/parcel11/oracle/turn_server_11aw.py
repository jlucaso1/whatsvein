"""Independent minimal TURN/STUN server for slice 11aw.

RFC 5389 Binding and RFC 8656 Allocate / Refresh /
CreatePermission / ChannelBind / Send+Data indications /
ChannelData over UDP loopback, written from the RFCs with
the Python standard library only. This is a test oracle:
it verifies long-term credentials and MESSAGE-INTEGRITY,
drops peer data that arrives before a permission exists,
relays indication and channel data to a separate peer
socket and back, and enforces allocation lifetime. It is
never a repo dependency of the candidate.
"""
from __future__ import annotations

import binascii
import hashlib
import hmac
import select
import socket
import struct
import threading
import time

MAGIC = 0x2112A442
USERNAME = "wa-user"
PASSWORD = "wa-pass"
REALM = "example.org"
NONCE = "nonce-11aw-1"
NONCE_STALE = "nonce-11aw-2"

BINDING_REQ = 0x001
ALLOCATE_REQ = 0x003
REFRESH_REQ = 0x004
PERMISSION_REQ = 0x008
CHANNEL_BIND_REQ = 0x009
SEND_IND = 0x016
DATA_IND = 0x017
BINDING_OK = 0x101
ALLOCATE_OK = 0x103
REFRESH_OK = 0x104
PERMISSION_OK = 0x108
CHANNEL_BIND_OK = 0x109
BINDING_ERR = 0x111
ALLOCATE_ERR = 0x113
REFRESH_ERR = 0x114
PERMISSION_ERR = 0x118
CHANNEL_BIND_ERR = 0x119

ATTR_USERNAME = 0x006
ATTR_MI = 0x008
ATTR_ERROR = 0x009
ATTR_CHANNEL = 0x00C
ATTR_LIFETIME = 0x00D
ATTR_XOR_PEER = 0x012
ATTR_DATA = 0x013
ATTR_REALM = 0x014
ATTR_NONCE = 0x015
ATTR_XOR_RELAYED = 0x016
ATTR_XOR_MAPPED = 0x020
ATTR_FINGERPRINT = 0x8028


def _attr(kind: int, value: bytes) -> bytes:
    pad = (4 - len(value) % 4) % 4
    return struct.pack(">HH", kind, len(value)) + value \
        + b"\x00" * pad


def _xor_addr(ip: str, port: int) -> bytes:
    raw = socket.inet_aton(ip)
    xored = bytes(b ^ m for b, m in
                  zip(raw, struct.pack(">I", MAGIC)))
    return struct.pack(">HH", 0x0001, port ^ (MAGIC >> 16)) \
        + xored


def _parse_xor_addr(value: bytes) -> tuple[str, int]:
    port = struct.unpack(">H", value[2:4])[0] ^ (MAGIC >> 16)
    raw = bytes(b ^ m for b, m in
                zip(value[4:8], struct.pack(">I", MAGIC)))
    return socket.inet_ntoa(raw), port


def _error_value(code: int, reason: str) -> bytes:
    return struct.pack(">HBB", 0, code // 100, code % 100) \
        + reason.encode()


def _key() -> bytes:
    return hashlib.md5(
        f"{USERNAME}:{REALM}:{PASSWORD}".encode()).digest()


def _encode(kind: int, tx: bytes, attrs: list[bytes],
            integrity: bool) -> bytes:
    body = b"".join(attrs)
    if integrity:
        header = struct.pack(">HHI", kind, len(body) + 24,
                             MAGIC) + tx
        mac = hmac.new(_key(), header + body,
                       hashlib.sha1).digest()
        body += _attr(ATTR_MI, mac)
    header = struct.pack(">HHI", kind, len(body) + 8,
                         MAGIC) + tx
    crc = binascii.crc32(header + body) ^ 0x5354554E
    body += _attr(ATTR_FINGERPRINT,
                  struct.pack(">I", crc & 0xFFFFFFFF))
    return struct.pack(">HHI", kind, len(body), MAGIC) \
        + tx + body


def _parse(packet: bytes):
    if len(packet) < 20:
        return None
    kind, length, magic = struct.unpack(">HHI", packet[:8])
    if magic != MAGIC or 20 + length > len(packet):
        return None
    tx = packet[8:20]
    attrs = {}
    order = []
    off = 20
    end = 20 + length
    while off + 4 <= end:
        atype, alen = struct.unpack(
            ">HH", packet[off:off + 4])
        value = packet[off + 4:off + 4 + alen]
        attrs.setdefault(atype, []).append(value)
        order.append((atype, off))
        off += 4 + alen + (4 - alen % 4) % 4
    return kind, tx, attrs, order


def _verify_mi(packet: bytes, order) -> bool:
    for atype, off in order:
        if atype == ATTR_MI:
            kind = struct.unpack(">H", packet[:2])[0]
            header = struct.pack(
                ">HHI", kind, (off - 20) + 24, MAGIC) \
                + packet[8:20]
            mac = hmac.new(_key(), header + packet[20:off],
                           hashlib.sha1).digest()
            return hmac.compare_digest(
                mac, packet[off + 4:off + 24])
    return False


class TurnOracleServer:
    """One TURN server plus echo peer on 127.0.0.1."""

    def __init__(self, mode: str = "normal",
                 lifetime_cap: int = 3600):
        self.mode = mode
        self.lifetime_cap = lifetime_cap
        self.sock = socket.socket(
            socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind(("127.0.0.1", 0))
        self.peer = socket.socket(
            socket.AF_INET, socket.SOCK_DGRAM)
        self.peer.bind(("127.0.0.1", 0))
        self.port = self.sock.getsockname()[1]
        self.peer_port = self.peer.getsockname()[1]
        self.relay = None
        self.client = None
        self.expires = 0.0
        self.permissions: set[str] = set()
        self.channels: dict[int, tuple[str, int]] = {}
        self.stale_done = False
        self.stats = {
            "dropped_early": 0,
            "dropped_no_permission": 0,
            "relayed_indications": 0,
            "relayed_channel": 0,
            "peer_echoes": 0,
            "challenges": 0,
        }
        self._connected: dict[int, tuple] = {}
        self.error = ""
        self._stop = threading.Event()
        self._thread = threading.Thread(
            target=self._run, daemon=True)

    def _send(self, sock, data, addr):
        # Connected send: one client and one peer per
        # server, so connecting each socket to its sole
        # correspondent is exact, and it also works where
        # unconnected sendto is unavailable.
        if self._connected.get(id(sock)) != addr:
            sock.connect(addr)
            self._connected[id(sock)] = addr
        sock.send(data)

    def start(self):
        self._thread.start()
        return self

    def stop(self):
        self._stop.set()
        self._thread.join(timeout=5)
        for sock in (self.sock, self.peer, self.relay):
            if sock is not None:
                sock.close()

    # -- allocation state ---------------------------------
    def _live_allocation(self) -> bool:
        if self.relay is None:
            return False
        if time.time() >= self.expires:
            self._delete()
            return False
        return True

    def _delete(self):
        if self.relay is not None:
            self.relay.close()
        self.relay = None
        self.permissions = set()
        self.channels = {}

    def _auth(self, packet, attrs, order):
        """None when authenticated, else (code, nonce)."""
        if ATTR_USERNAME not in attrs:
            return 401, NONCE
        nonce = attrs.get(ATTR_NONCE, [b""])[0].decode(
            errors="replace")
        if self.mode == "stale" and not self.stale_done \
                and nonce == NONCE:
            self.stale_done = True
            return 438, NONCE_STALE
        expected = NONCE_STALE if (
            self.mode == "stale" and self.stale_done) else NONCE
        if nonce != expected or not _verify_mi(packet, order):
            return 401, expected
        return None

    def _challenge(self, kind, tx, code, nonce):
        self.stats["challenges"] += 1
        reason = "Unauthorized" if code == 401 \
            else "Stale Nonce"
        return _encode(kind, tx, [
            _attr(ATTR_ERROR, _error_value(code, reason)),
            _attr(ATTR_REALM, REALM.encode()),
            _attr(ATTR_NONCE, nonce.encode()),
        ], integrity=False)

    def _error(self, kind, tx, code, reason, integrity=True):
        return _encode(kind, tx, [
            _attr(ATTR_ERROR, _error_value(code, reason)),
        ], integrity=integrity)

    # -- request handlers ---------------------------------
    def _on_binding(self, tx, addr):
        return _encode(BINDING_OK, tx, [
            _attr(ATTR_XOR_MAPPED, _xor_addr(*addr)),
        ], integrity=False)

    def _on_allocate(self, packet, tx, attrs, order, addr):
        auth = self._auth(packet, attrs, order)
        if auth is not None:
            return self._challenge(
                ALLOCATE_ERR, tx, auth[0], auth[1])
        requested = 600
        if ATTR_LIFETIME in attrs:
            requested = struct.unpack(
                ">I", attrs[ATTR_LIFETIME][0][:4])[0]
        granted = min(requested, self.lifetime_cap)
        if self.relay is None:
            self.relay = socket.socket(
                socket.AF_INET, socket.SOCK_DGRAM)
            self.relay.bind(("127.0.0.1", 0))
        self.client = addr
        self.expires = time.time() + granted
        relayed = self.relay.getsockname()
        reply = _encode(ALLOCATE_OK, tx, [
            _attr(ATTR_XOR_RELAYED, _xor_addr(*relayed)),
            _attr(ATTR_XOR_MAPPED, _xor_addr(*addr)),
            _attr(ATTR_LIFETIME,
                  struct.pack(">I", granted)),
        ], integrity=True)
        if self.mode == "tamper_mi":
            # Corrupt MESSAGE-INTEGRITY, keep FINGERPRINT
            # valid so only the integrity check can catch it.
            reply = reply[:-12] + bytes(
                [reply[-12] ^ 1]) + reply[-11:]
            crc = binascii.crc32(reply[:-8]) ^ 0x5354554E
            reply = reply[:-8] + _attr(
                ATTR_FINGERPRINT,
                struct.pack(">I", crc & 0xFFFFFFFF))
        self._send(self.sock, reply, addr)
        if self.mode == "early":
            # Peer data before any permission: the relay
            # must drop it, never forward to the client.
            self._send(self.peer, b"early-peer-data", relayed)
            ready, _, _ = select.select(
                [self.relay], [], [], 0.5)
            if ready:
                self.relay.recvfrom(8192)
                self.stats["dropped_early"] += 1
        return None

    def _on_refresh(self, packet, tx, attrs, order, addr):
        auth = self._auth(packet, attrs, order)
        if auth is not None:
            return self._challenge(
                REFRESH_ERR, tx, auth[0], auth[1])
        if not self._live_allocation():
            return self._error(
                REFRESH_ERR, tx, 437, "Allocation Mismatch")
        requested = struct.unpack(
            ">I", attrs[ATTR_LIFETIME][0][:4])[0] \
            if ATTR_LIFETIME in attrs else 600
        if requested == 0:
            self._delete()
            granted = 0
        else:
            granted = min(requested, self.lifetime_cap)
            self.expires = time.time() + granted
        return _encode(REFRESH_OK, tx, [
            _attr(ATTR_LIFETIME,
                  struct.pack(">I", granted)),
        ], integrity=True)

    def _on_permission(self, packet, tx, attrs, order, addr):
        auth = self._auth(packet, attrs, order)
        if auth is not None:
            return self._challenge(
                PERMISSION_ERR, tx, auth[0], auth[1])
        if not self._live_allocation():
            return self._error(
                PERMISSION_ERR, tx, 437,
                "Allocation Mismatch")
        peer_ip, _ = _parse_xor_addr(attrs[ATTR_XOR_PEER][0])
        self.permissions.add(peer_ip)
        return _encode(PERMISSION_OK, tx, [], integrity=True)

    def _on_channel_bind(self, packet, tx, attrs, order,
                         addr):
        auth = self._auth(packet, attrs, order)
        if auth is not None:
            return self._challenge(
                CHANNEL_BIND_ERR, tx, auth[0], auth[1])
        if not self._live_allocation():
            return self._error(
                CHANNEL_BIND_ERR, tx, 437,
                "Allocation Mismatch")
        number = struct.unpack(
            ">H", attrs[ATTR_CHANNEL][0][:2])[0]
        peer = _parse_xor_addr(attrs[ATTR_XOR_PEER][0])
        self.channels[number] = peer
        self.permissions.add(peer[0])
        return _encode(
            CHANNEL_BIND_OK, tx, [], integrity=True)

    def _on_send_indication(self, tx, attrs, addr):
        if not self._live_allocation():
            return
        peer = _parse_xor_addr(attrs[ATTR_XOR_PEER][0])
        if peer[0] not in self.permissions:
            self.stats["dropped_no_permission"] += 1
            return
        self._send(self.relay, attrs[ATTR_DATA][0], peer)
        self.stats["relayed_indications"] += 1

    def _on_client(self, packet, addr):
        if len(packet) >= 4:
            number = struct.unpack(">H", packet[:2])[0]
            if 0x4000 <= number <= 0x7FFF:
                length = struct.unpack(
                    ">H", packet[2:4])[0]
                if self._live_allocation() \
                        and number in self.channels:
                    self._send(
                        self.relay, packet[4:4 + length],
                        self.channels[number])
                    self.stats["relayed_channel"] += 1
                return
        parsed = _parse(packet)
        if parsed is None:
            return
        kind, tx, attrs, order = parsed
        reply = None
        if kind == BINDING_REQ:
            reply = self._on_binding(tx, addr)
            if self.mode == "tamper_fp":
                reply = reply[:-1] + bytes([reply[-1] ^ 1])
        elif kind == ALLOCATE_REQ:
            reply = self._on_allocate(
                packet, tx, attrs, order, addr)
        elif kind == REFRESH_REQ:
            reply = self._on_refresh(
                packet, tx, attrs, order, addr)
        elif kind == PERMISSION_REQ:
            reply = self._on_permission(
                packet, tx, attrs, order, addr)
        elif kind == CHANNEL_BIND_REQ:
            reply = self._on_channel_bind(
                packet, tx, attrs, order, addr)
        elif kind == SEND_IND:
            self._on_send_indication(tx, attrs, addr)
        if reply is not None:
            self._send(self.sock, reply, addr)

    def _on_relay(self, packet, addr):
        if not self._live_allocation() or self.client is None:
            return
        for number, peer in self.channels.items():
            if peer == addr:
                pad = (4 - len(packet) % 4) % 4
                framed = struct.pack(
                    ">HH", number, len(packet)) + packet \
                    + b"\x00" * pad
                self._send(self.sock, framed, self.client)
                return
        if addr[0] in self.permissions:
            tx = bytes(range(12))
            self._send(self.sock, _encode(DATA_IND, tx, [
                _attr(ATTR_XOR_PEER, _xor_addr(*addr)),
                _attr(ATTR_DATA, packet),
            ], integrity=False), self.client)
        else:
            self.stats["dropped_no_permission"] += 1

    def _run(self):
        while not self._stop.is_set():
            socks = [self.sock, self.peer]
            if self.relay is not None:
                socks.append(self.relay)
            ready, _, _ = select.select(socks, [], [], 0.1)
            for sock in ready:
                try:
                    packet, addr = sock.recvfrom(8192)
                except OSError:
                    continue
                try:
                    if sock is self.sock:
                        self._on_client(packet, addr)
                    elif sock is self.peer:
                        self.stats["peer_echoes"] += 1
                        self._send(self.peer, packet, addr)
                    else:
                        self._on_relay(packet, addr)
                except Exception as exc:
                    self.error = f"{type(exc).__name__}: {exc}"
                    return
