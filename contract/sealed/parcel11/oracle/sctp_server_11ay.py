"""Independent SCTP stack for parcel 11 slice 11ay.

RFC 4960 association (INIT/INIT-ACK with an HMAC state
cookie, COOKIE-ECHO/COOKIE-ACK, DATA/SACK with gap blocks
and duplicate reporting, HEARTBEAT, SHUTDOWN from either
side, ABORT, FORWARD-TSN) plus the RFC 8831/8832
DataChannel PPIs and DCEP open/ack, over UDP loopback,
written from the RFCs with the Python standard library
only. This is a test oracle: an independent implementation
the candidate must interoperate with, not usrsctp or a
kernel stack (neither is reachable here). It is never a
repo dependency of the candidate. Modes inject one wire
fault each (dropped INIT/COOKIE-ECHO/DATA, tampered
INIT-ACK checksum, duplicate or reordered echo, wrong
verification tag, server-initiated shutdown, permanently
dropped DATA for FORWARD-TSN) so the candidate's recovery
is proven, not assumed.
"""
from __future__ import annotations

import hashlib
import hmac
import select
import socket
import struct
import threading

PORT = 5000
SERVER_TAG = 0x5EED0001
SERVER_INITIAL_TSN = 7000
SERVER_STREAMS = 8
A_RWND = 1048576
FRAGMENT = 1000
SECRET = b"sctp-oracle-11ay-secret"

DATA = 0
INIT = 1
INIT_ACK = 2
SACK = 3
HEARTBEAT = 4
HEARTBEAT_ACK = 5
ABORT = 6
SHUTDOWN = 7
SHUTDOWN_ACK = 8
ERROR = 9
COOKIE_ECHO = 10
COOKIE_ACK = 11
SHUTDOWN_COMPLETE = 14
FORWARD_TSN = 192

PARAM_COOKIE = 7
PARAM_SUPPORTED_EXTENSIONS = 32776
PPI_DCEP = 50

_CRC_TABLE = []
for _i in range(256):
    _crc = _i
    for _ in range(8):
        _crc = (_crc >> 1) ^ (
            0x82F63B78 if _crc & 1 else 0)
    _CRC_TABLE.append(_crc)


def crc32c(data: bytes) -> int:
    crc = 0xFFFFFFFF
    for byte in data:
        crc = _CRC_TABLE[(crc ^ byte) & 0xFF] ^ (crc >> 8)
    return crc ^ 0xFFFFFFFF


def _chunk(kind: int, flags: int, value: bytes) -> bytes:
    raw = struct.pack(">BBH", kind, flags, len(value) + 4)
    raw += value
    return raw + b"\x00" * ((4 - len(raw) % 4) % 4)


def _param(kind: int, value: bytes) -> bytes:
    raw = struct.pack(">HH", kind, len(value) + 4) + value
    return raw + b"\x00" * ((4 - len(raw) % 4) % 4)


def _packet(vtag: int, chunks: list[bytes]) -> bytes:
    raw = struct.pack(">HHII", PORT, PORT, vtag, 0)
    raw += b"".join(chunks)
    crc = crc32c(raw)
    return raw[:8] + struct.pack("<I", crc) + raw[12:]


def _parse(packet: bytes):
    if len(packet) < 16:
        return None
    sport, dport, vtag, stored = struct.unpack(
        ">HHI I".replace(" ", ""), packet[:12])
    zeroed = packet[:8] + b"\x00\x00\x00\x00" + packet[12:]
    if crc32c(zeroed) != struct.unpack("<I", packet[8:12])[0]:
        return None
    chunks = []
    offset = 12
    while offset + 4 <= len(packet):
        kind, flags, length = struct.unpack(
            ">BBH", packet[offset:offset + 4])
        if length < 4 or offset + length > len(packet):
            return None
        chunks.append((kind, flags,
                       packet[offset + 4:offset + length]))
        offset += length + ((4 - length % 4) % 4)
    if not chunks:
        return None
    return sport, dport, vtag, chunks


def _params(value: bytes):
    params = []
    offset = 0
    while offset + 4 <= len(value):
        kind, length = struct.unpack(
            ">HH", value[offset:offset + 4])
        if length < 4 or offset + length > len(value):
            break
        params.append((kind, value[offset + 4:offset + length]))
        offset += length + ((4 - length % 4) % 4)
    return params


class SctpOracleServer:
    def __init__(self, mode: str = "normal"):
        self.mode = mode
        self.sock = socket.socket(
            socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind(("127.0.0.1", 0))
        self.port = self.sock.getsockname()[1]
        self.stats = {key: 0 for key in (
            "init_seen", "init_ack_sent", "dropped_init",
            "cookie_seen", "dropped_cookie",
            "bad_cookie_aborts", "established", "data_seen",
            "dropped_data", "dup_data_seen", "echoes_sent",
            "sack_seen", "gap_blocks_seen", "dup_tsns_seen",
            "heartbeat_seen", "shutdown_seen",
            "shutdown_complete_seen", "abort_received",
            "abort_t_bit", "abort_vtag", "wrong_vtag_sent",
            "forward_tsn_seen", "bad_crc_dropped",
            "dcep_open_seen", "extensions_seen")}
        self.error = ""
        self._stop = threading.Event()
        self._thread = threading.Thread(
            target=self._serve, daemon=True)
        self.client_addr = None
        self.client_tag = 0
        self.client_initial_tsn = 0
        self.cum = 0
        self.received: set[int] = set()
        self.dup_pending: list[int] = []
        self.next_tsn = SERVER_INITIAL_TSN
        self.stream_seq: dict[int, int] = {}
        self.expected_seq: dict[int, int] = {}
        self.held: list[tuple] = []
        self.reassembly = b""
        self.reasm_meta = None
        self.is_established = False
        self.held_echo: list[bytes] = []
        self._seen_init = 0
        self._seen_cookie = 0
        self._seen_data_packet = 0

    def start(self):
        self._thread.start()
        return self

    def stop(self):
        self._stop.set()
        self._thread.join(timeout=5)
        self.sock.close()

    def _send(self, vtag: int, chunks: list[bytes]):
        # Connected socket: send, not sendto (the local
        # sandbox refuses unconnected UDP sends).
        self.sock.send(_packet(vtag, chunks))

    def _sack_chunk(self) -> bytes:
        gaps = []
        beyond = sorted(
            t for t in self.received if t > self.cum)
        start = prev = None
        for tsn in beyond:
            if start is None:
                start = prev = tsn
            elif tsn == prev + 1:
                prev = tsn
            else:
                gaps.append((start - self.cum,
                             prev - self.cum))
                start = prev = tsn
        if start is not None:
            gaps.append((start - self.cum, prev - self.cum))
        value = struct.pack(
            ">IIHH", self.cum, A_RWND, len(gaps),
            len(self.dup_pending))
        for gap in gaps:
            value += struct.pack(">HH", *gap)
        for tsn in self.dup_pending:
            value += struct.pack(">I", tsn)
        self.dup_pending = []
        return _chunk(SACK, 0, value)

    def _cookie(self, client_tag, client_tsn,
                client_out, client_in) -> bytes:
        body = struct.pack(
            ">IIIIHH", client_tag, client_tsn, SERVER_TAG,
            SERVER_INITIAL_TSN, client_out, client_in)
        mac = hmac.new(SECRET, body, hashlib.sha256)
        return body + mac.digest()[:16]

    def _serve(self):
        try:
            while not self._stop.is_set():
                ready, _, _ = select.select(
                    [self.sock], [], [], 0.1)
                if not ready:
                    continue
                packet, addr = self.sock.recvfrom(65536)
                if self.client_addr is None:
                    self.client_addr = addr
                    self.sock.connect(addr)
                parsed = _parse(packet)
                if parsed is None:
                    self.stats["bad_crc_dropped"] += 1
                    continue
                sport, dport, vtag, chunks = parsed
                if sport != PORT or dport != PORT:
                    continue
                for kind, flags, value in chunks:
                    self._chunk(vtag, kind, flags, value)
        except Exception as exc:  # oracle must not skip
            self.error = f"{type(exc).__name__}: {exc}"

    def _chunk(self, vtag, kind, flags, value):
        if kind == INIT:
            self._on_init(vtag, value)
        elif kind == COOKIE_ECHO:
            self._on_cookie(vtag, value)
        elif kind == DATA:
            self._on_data_packet(vtag, flags, value)
        elif kind == SACK:
            cum, _rwnd, ngaps, ndups = struct.unpack(
                ">IIHH", value[:12])
            self.stats["sack_seen"] += 1
            self.stats["gap_blocks_seen"] += ngaps
            self.stats["dup_tsns_seen"] += ndups
            self.stats["last_sack_cum"] = cum
        elif kind == HEARTBEAT:
            self.stats["heartbeat_seen"] += 1
            self._send(self.client_tag,
                       [_chunk(HEARTBEAT_ACK, 0, value)])
        elif kind == SHUTDOWN:
            self.stats["shutdown_seen"] += 1
            self._send(self.client_tag,
                       [_chunk(SHUTDOWN_ACK, 0, b"")])
        elif kind == SHUTDOWN_ACK:
            self.stats["shutdown_seen"] += 1
            self._send(self.client_tag,
                       [_chunk(SHUTDOWN_COMPLETE, 0, b"")])
        elif kind == SHUTDOWN_COMPLETE:
            self.stats["shutdown_complete_seen"] += 1
        elif kind == ABORT:
            self.stats["abort_received"] += 1
            self.stats["abort_t_bit"] = flags & 1
            self.stats["abort_vtag"] = vtag
        elif kind == FORWARD_TSN:
            self._on_forward(value)

    def _on_init(self, vtag, value):
        self.stats["init_seen"] += 1
        self._seen_init += 1
        if self.mode == "drop_first_init" \
                and self._seen_init == 1:
            self.stats["dropped_init"] += 1
            return
        if vtag != 0 or len(value) < 16:
            return
        tag, _rwnd, out_streams, in_streams, tsn = \
            struct.unpack(">IIHHI", value[:16])
        for pkind, pvalue in _params(value[16:]):
            if pkind == PARAM_SUPPORTED_EXTENSIONS:
                self.stats["extensions_seen"] = len(pvalue)
        self.client_tag = tag
        self.client_initial_tsn = tsn
        cookie = self._cookie(tag, tsn, out_streams,
                              in_streams)
        init = struct.pack(
            ">IIHHI", SERVER_TAG, A_RWND, SERVER_STREAMS,
            SERVER_STREAMS, SERVER_INITIAL_TSN)
        init += _param(PARAM_COOKIE, cookie)
        init += _param(PARAM_SUPPORTED_EXTENSIONS,
                       bytes([FORWARD_TSN, 130]))
        packet = _packet(tag, [_chunk(INIT_ACK, 0, init)])
        if self.mode == "tamper_first_init_ack" \
                and self._seen_init == 1:
            packet = packet[:-1] + bytes([packet[-1] ^ 0xFF])
        self.stats["init_ack_sent"] += 1
        self.sock.send(packet)

    def _on_cookie(self, vtag, value):
        self.stats["cookie_seen"] += 1
        self._seen_cookie += 1
        body, mac = value[:20], value[20:]
        expect = hmac.new(
            SECRET, body, hashlib.sha256).digest()[:16]
        if vtag != SERVER_TAG or not hmac.compare_digest(
                mac, expect):
            self.stats["bad_cookie_aborts"] += 1
            cause = _param(13, b"bad cookie")
            self._send(self.client_tag,
                       [_chunk(ABORT, 0, cause)])
            return
        if self.mode == "drop_first_cookie" \
                and self._seen_cookie == 1:
            self.stats["dropped_cookie"] += 1
            return
        tag, tsn, _stag, _stsn, _out, _in = struct.unpack(
            ">IIIIHH", body)
        if not self.is_established:
            self.is_established = True
            self.client_tag = tag
            self.client_initial_tsn = tsn
            self.cum = tsn - 1
            self.stats["established"] += 1
        self._send(self.client_tag,
                   [_chunk(COOKIE_ACK, 0, b"")])

    def _on_forward(self, value):
        new_cum = struct.unpack(">I", value[:4])[0]
        self.stats["forward_tsn_seen"] += 1
        if new_cum > self.cum:
            self.cum = new_cum
        offset = 4
        while offset + 4 <= len(value):
            stream, seq = struct.unpack(
                ">HH", value[offset:offset + 4])
            if self.expected_seq.get(stream, 0) == seq:
                self.expected_seq[stream] = (seq + 1) & 0xFFFF
            offset += 4
        self._drain_held()
        self._send(self.client_tag, [self._sack_chunk()])

    def _on_data_packet(self, vtag, flags, value):
        self._seen_data_packet += 1
        if self.mode in ("drop_first_data", "forward") \
                and self._seen_data_packet == 1:
            self.stats["dropped_data"] += 1
            return
        if not self.is_established or vtag != SERVER_TAG:
            return
        self.stats["data_seen"] += 1
        tsn, stream, seq, ppi = struct.unpack(
            ">IHHI", value[:12])
        payload = value[12:]
        if self.mode == "wrong_vtag" \
                and self.stats["wrong_vtag_sent"] == 0:
            self.stats["wrong_vtag_sent"] += 1
            chunk = self._data_chunk(
                stream, ppi, False, b"wrong-tag")
            self._send(self.client_tag + 1, [chunk])
            return
        if tsn <= self.cum or tsn in self.received:
            self.stats["dup_data_seen"] += 1
            self.dup_pending.append(tsn)
            self._send(self.client_tag, [self._sack_chunk()])
            return
        self.received.add(tsn)
        while self.cum + 1 in self.received:
            self.cum += 1
        unordered = bool(flags & 4)
        beginning = bool(flags & 2)
        ending = bool(flags & 1)
        if beginning:
            self.reassembly = b""
            self.reasm_meta = (stream, seq, ppi, unordered)
        self.reassembly += payload
        if not ending:
            self._send(self.client_tag, [self._sack_chunk()])
            return
        message = (self.reasm_meta, self.reassembly)
        self.reassembly = b""
        self._deliver(message)

    def _deliver(self, message):
        (stream, seq, ppi, unordered), payload = message
        expected = self.expected_seq.get(stream, 0)
        if not unordered and seq != expected:
            self.held.append(message)
            self._send(self.client_tag, [self._sack_chunk()])
            return
        if seq == expected:
            self.expected_seq[stream] = (seq + 1) & 0xFFFF
        self._echo(stream, ppi, unordered, payload)
        self._drain_held()

    def _drain_held(self):
        progress = True
        while progress:
            progress = False
            for message in list(self.held):
                (stream, seq, ppi, unordered), payload = message
                if seq == self.expected_seq.get(stream, 0):
                    self.held.remove(message)
                    self.expected_seq[stream] = \
                        (seq + 1) & 0xFFFF
                    self._echo(stream, ppi, unordered, payload)
                    progress = True

    def _data_chunk(self, stream, ppi, unordered, payload,
                    beginning=True, ending=True):
        seq = self.stream_seq.get(stream, 0)
        if beginning:
            self.stream_seq[stream] = (seq + 1) & 0xFFFF
            self._echo_seq = seq
        flags = (4 if unordered else 0) \
            | (2 if beginning else 0) | (1 if ending else 0)
        value = struct.pack(
            ">IHHI", self.next_tsn, stream,
            getattr(self, "_echo_seq", seq), ppi) + payload
        self.next_tsn += 1
        return _chunk(DATA, flags, value)

    def _echo(self, stream, ppi, unordered, payload):
        if ppi == PPI_DCEP and payload[:1] == b"\x03":
            self.stats["dcep_open_seen"] += 1
            payload = b"\x02"
            unordered = False
        fragments = [payload[i:i + FRAGMENT]
                     for i in range(0, len(payload), FRAGMENT)]
        if not fragments:
            fragments = [b""]
        packets = []
        data_chunks = []
        for index, fragment in enumerate(fragments):
            chunk = self._data_chunk(
                stream, ppi, unordered, fragment,
                beginning=index == 0,
                ending=index == len(fragments) - 1)
            data_chunks.append(chunk)
            chunks = [chunk]
            if index == 0:
                chunks = [self._sack_chunk(), chunk]
            packets.append(_packet(self.client_tag, chunks))
        self.stats["echoes_sent"] += 1
        if self.mode == "reorder_echo" and not self.held_echo:
            # SACK now, DATA after the next echo: the client
            # sees a TSN gap and must SACK it, then deliver
            # both messages in stream order.
            sack_only = _packet(
                self.client_tag, [self._sack_chunk()])
            self.sock.send(sack_only)
            self.held_echo = packets
            return
        for packet in packets:
            self.sock.send(packet)
        if self.held_echo:
            for packet in self.held_echo:
                self.sock.send(packet)
            self.held_echo = []
        if self.mode == "duplicate_echo":
            # Same TSN again, DATA only: dedup + dup SACK.
            self._send(self.client_tag, data_chunks)
        if self.mode == "server_shutdown":
            shutdown = _chunk(
                SHUTDOWN, 0, struct.pack(">I", self.cum))
            self._send(self.client_tag, [shutdown])
