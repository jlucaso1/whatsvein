#!/usr/bin/env python3
"""Independent models for parcel 11 slice 11h.

P-256, ECDSA (RFC 6979, low-s), self-signed certificate DER
and the DTLS 1.2 flight exchange, transcribed from the RFCs
(6090/6979/5280/6347/5246/5764) without reading the
candidate. PRF and AES-128-GCM come from the slice 11d
models, validated there against the NIST GCM vector.
"""
from __future__ import annotations

import hashlib
import hmac as hmac_mod
import struct

from seal_11d_models import dtls_protect, dtls_record, prf

PIN = "162a04aa152007cdb9f7fe817dfd8aa6381cc9d2"
CASES: list[dict] = []


def add(kind: str, desc: str, **kw) -> None:
    CASES.append({"kind": kind, "desc": desc, **kw})


P = 0xFFFFFFFF00000001000000000000000000000000FFFFFFFFFFFFFFFFFFFFFFFF
A = P - 3
B = 0x5AC635D8AA3A93E7B3EBBD55769886BC651D06B0CC53B0F63BCE3C3E27D2604B
GX = 0x6B17D1F2E12C4247F8BCE6E563A440F277037D812DEB33A0F4A13945D898C296
GY = 0x4FE342E2FE1A7F9B8EE7EB4A7C0F9E162BCE33576B315ECECBB6406837BF51F5
N = 0xFFFFFFFF00000000FFFFFFFFFFFFFFFFBCE6FAADA7179E84F3B9CAC2FC632551
G = (GX, GY)


def _add(p1, p2):
    if p1 is None:
        return p2
    if p2 is None:
        return p1
    x1, y1 = p1
    x2, y2 = p2
    if x1 == x2 and (y1 + y2) % P == 0:
        return None
    if p1 == p2:
        m = (3 * x1 * x1 + A) * pow(2 * y1, -1, P) % P
    else:
        m = (y2 - y1) * pow(x2 - x1, -1, P) % P
    x3 = (m * m - x1 - x2) % P
    return x3, (m * (x1 - x3) - y1) % P


def _mult(k: int, point=G):
    result = None
    addend = point
    while k:
        if k & 1:
            result = _add(result, addend)
        addend = _add(addend, addend)
        k >>= 1
    return result


def _encode(point) -> bytes:
    if point is None:
        return b"\x00"
    return b"\x04" + point[0].to_bytes(32, "big") \
        + point[1].to_bytes(32, "big")


def _decode(data: bytes):
    if data == b"\x00":
        return None
    assert len(data) == 65 and data[0] == 4
    x = int.from_bytes(data[1:33], "big")
    y = int.from_bytes(data[33:65], "big")
    assert (y * y - (x * x * x + A * x + B)) % P == 0
    return x, y


def public_key(private_key: bytes) -> bytes:
    return _encode(_mult(int.from_bytes(private_key, "big") % N))


def ecdh(private_key: bytes, peer_public: bytes) -> bytes:
    point = _mult(int.from_bytes(private_key, "big") % N,
                  _decode(peer_public))
    return point[0].to_bytes(32, "big")


def _der_int(value: int) -> bytes:
    body = value.to_bytes(max(1, (value.bit_length() + 7) // 8),
                          "big")
    if body[0] >= 128:
        body = b"\x00" + body
    return b"\x02" + bytes([len(body)]) + body


def _rfc6979_k(private_key: bytes, digest: bytes) -> int:
    z = int.from_bytes(digest, "big") % N
    h1 = z.to_bytes(32, "big")
    v = b"\x01" * 32
    k_state = b"\x00" * 32
    k_state = hmac_mod.new(
        k_state, v + b"\x00" + private_key + h1,
        hashlib.sha256).digest()
    v = hmac_mod.new(k_state, v, hashlib.sha256).digest()
    k_state = hmac_mod.new(
        k_state, v + b"\x01" + private_key + h1,
        hashlib.sha256).digest()
    v = hmac_mod.new(k_state, v, hashlib.sha256).digest()
    while True:
        v = hmac_mod.new(k_state, v, hashlib.sha256).digest()
        candidate = int.from_bytes(v, "big")
        if 1 <= candidate < N:
            return candidate
        k_state = hmac_mod.new(
            k_state, v + b"\x00", hashlib.sha256).digest()
        v = hmac_mod.new(k_state, v, hashlib.sha256).digest()


def sign(private_key: bytes, message: bytes) -> bytes:
    digest = hashlib.sha256(message).digest()
    z = int.from_bytes(digest, "big")
    d = int.from_bytes(private_key, "big")
    k = _rfc6979_k(private_key, digest)
    r = _mult(k)[0] % N
    s = pow(k, -1, N) * (z + r * d) % N
    if s > N // 2:
        s = N - s
    body = _der_int(r) + _der_int(s)
    return b"\x30" + bytes([len(body)]) + body


def _tlv(tag: int, body: bytes) -> bytes:
    if len(body) < 128:
        length = bytes([len(body)])
    elif len(body) < 256:
        length = b"\x81" + bytes([len(body)])
    else:
        length = b"\x82" + struct.pack(">H", len(body))
    return bytes([tag]) + length + body


def _oid(body: bytes) -> bytes:
    return _tlv(6, body)


def _alg_ecdsa_sha256() -> bytes:
    return _tlv(48, _oid(bytes([42, 134, 72, 206, 61, 4, 3, 2])))


def _name(common_name: str) -> bytes:
    attr = _oid(bytes([85, 4, 3])) + _tlv(
        12, common_name.encode())
    return _tlv(48, _tlv(49, _tlv(48, attr)))


def certificate_tbs(private_key: bytes, common_name: str,
                    serial: int, not_before: str,
                    not_after: str) -> bytes:
    body = bytes([160, 3, 2, 1, 2])
    body += _der_int(serial)
    body += _alg_ecdsa_sha256()
    name = _name(common_name)
    body += name
    validity = _tlv(23, not_before.encode()) + _tlv(
        23, not_after.encode())
    body += _tlv(48, validity)
    body += name
    spki_alg = _tlv(
        48,
        _oid(bytes([42, 134, 72, 206, 61, 2, 1]))
        + _oid(bytes([42, 134, 72, 206, 61, 3, 1, 7])))
    spki = spki_alg + _tlv(3, b"\x00" + public_key(private_key))
    body += _tlv(48, spki)
    return _tlv(48, body)


def certificate(private_key: bytes, common_name: str,
                serial: int, not_before: str,
                not_after: str) -> bytes:
    tbs = certificate_tbs(private_key, common_name, serial,
                          not_before, not_after)
    body = tbs + _alg_ecdsa_sha256() + _tlv(
        3, b"\x00" + sign(private_key, tbs))
    return _tlv(48, body)


VERSION = 0xFEFD
SUITE = 49195


def _ext(ext_type: int, body: bytes) -> bytes:
    return struct.pack(">HH", ext_type, len(body)) + body


def _client_extensions() -> bytes:
    return (_ext(65281, b"\x01\x00")
            + _ext(10, struct.pack(">HH", 2, 23))
            + _ext(11, b"\x01\x00")
            + _ext(13, struct.pack(">HH", 2, 0x0403))
            + _ext(14, struct.pack(">HHB", 2, 1, 0)))


def _server_extensions() -> bytes:
    return (_ext(65281, b"\x01\x00")
            + _ext(11, b"\x01\x00")
            + _ext(14, struct.pack(">HHB", 2, 1, 0)))


def _handshake(msg_type: int, seq: int, body: bytes) -> bytes:
    return (bytes([msg_type])
            + len(body).to_bytes(3, "big")
            + struct.pack(">H", seq)
            + (0).to_bytes(3, "big")
            + len(body).to_bytes(3, "big") + body)


def _client_hello(random: bytes, cookie: bytes) -> bytes:
    ext = _client_extensions()
    return (struct.pack(">H", VERSION) + random
            + b"\x00" + bytes([len(cookie)]) + cookie
            + struct.pack(">HH", 2, SUITE)
            + b"\x01\x00"
            + struct.pack(">H", len(ext)) + ext)


def _cert_body(cert_der: bytes) -> bytes:
    inner = len(cert_der).to_bytes(3, "big") + cert_der
    return len(inner).to_bytes(3, "big") + inner


def cookie(secret: bytes, client_random: bytes) -> bytes:
    return hmac_mod.new(secret, b"dtls-cookie" + client_random,
                        hashlib.sha256).digest()[:16]


def scenario(client_key: bytes, server_key: bytes,
             client_eph: bytes, server_eph: bytes,
             client_random: bytes, server_random: bytes,
             cookie_secret: bytes) -> dict:
    client_cert = certificate(client_key, "wa-voip", 1,
                              "260101000000Z", "360101000000Z")
    server_cert = certificate(server_key, "wa-voip", 2,
                              "260101000000Z", "360101000000Z")
    flights = []
    transcript = []
    # ClientHello, HelloVerifyRequest, ClientHello+cookie.
    ch1 = _handshake(1, 0, _client_hello(client_random, b""))
    flights.append(dtls_record(22, VERSION, 0, 0, ch1))
    ck = cookie(cookie_secret, client_random)
    hvr_body = struct.pack(">H", VERSION) \
        + bytes([len(ck)]) + ck
    hvr = _handshake(3, 0, hvr_body)
    flights.append(dtls_record(22, VERSION, 0, 0, hvr))
    ch2 = _handshake(1, 1, _client_hello(client_random, ck))
    transcript.append(ch2)
    flights.append(dtls_record(22, VERSION, 0, 1, ch2))
    # Server flight, message seq 1..5, record seq 1..5.
    sh_body = (struct.pack(">H", VERSION) + server_random
               + b"\x00" + struct.pack(">H", SUITE) + b"\x00"
               + struct.pack(">H", len(_server_extensions()))
               + _server_extensions())
    server_msgs = [_handshake(2, 1, sh_body),
                   _handshake(11, 2, _cert_body(server_cert))]
    params = bytes([3, 0, 23, 65]) + public_key(server_eph)
    signature = sign(server_key,
                     client_random + server_random + params)
    ske_body = params + struct.pack(">HH", 0x0403,
                                    len(signature)) + signature
    server_msgs.append(_handshake(12, 3, ske_body))
    server_msgs.append(_handshake(
        13, 4, bytes([1, 64, 0, 2, 4, 3, 0, 0])))
    server_msgs.append(_handshake(14, 5, b""))
    transcript.extend(server_msgs)
    flights.append(b"".join(
        dtls_record(22, VERSION, 0, 1 + i, msg)
        for i, msg in enumerate(server_msgs)))
    # Client flight, message seq 2..5, record seq 2..6.
    client_msgs = [
        _handshake(11, 2, _cert_body(client_cert)),
        _handshake(16, 3, bytes([65]) + public_key(client_eph))]
    transcript.extend(client_msgs)
    cv_sig = sign(client_key, b"".join(transcript))
    cv_body = struct.pack(">HH", 0x0403, len(cv_sig)) + cv_sig
    client_msgs.append(_handshake(15, 4, cv_body))
    transcript.append(client_msgs[-1])
    premaster = ecdh(client_eph, public_key(server_eph))
    master = prf(premaster, b"master secret",
                 client_random + server_random, 48)
    block = prf(master, b"key expansion",
                server_random + client_random, 40)
    client_write_key, server_write_key = block[0:16], block[16:32]
    client_iv, server_iv = block[32:36], block[36:40]
    verify = prf(master, b"client finished",
                 hashlib.sha256(b"".join(transcript)).digest(),
                 12)
    finished = _handshake(20, 5, verify)
    transcript.append(finished)
    client_flight = b"".join(
        dtls_record(22, VERSION, 0, 2 + i, msg)
        for i, msg in enumerate(client_msgs))
    client_flight += dtls_record(20, VERSION, 0, 5, b"\x01")
    client_flight += dtls_protect(
        client_write_key, client_iv, 1, 0, 22, finished)
    flights.append(client_flight)
    # Server ChangeCipherSpec + Finished, message seq 6.
    verify = prf(master, b"server finished",
                 hashlib.sha256(b"".join(transcript)).digest(),
                 12)
    server_finished = _handshake(20, 6, verify)
    flights.append(
        dtls_record(20, VERSION, 0, 6, b"\x01")
        + dtls_protect(server_write_key, server_iv, 1, 0, 22,
                       server_finished))
    srtp = prf(master, b"EXTRACTOR-dtls_srtp",
               client_random + server_random, 60)
    return {
        "client_cert": client_cert.hex(),
        "server_cert": server_cert.hex(),
        "flights": [f.hex() for f in flights],
        "master_secret": master.hex(),
        "client_key": client_write_key.hex(),
        "server_key": server_write_key.hex(),
        "client_iv": client_iv.hex(),
        "server_iv": server_iv.hex(),
        "srtp_client_key": srtp[0:16].hex(),
        "srtp_server_key": srtp[16:32].hex(),
        "srtp_client_salt": srtp[32:46].hex(),
        "srtp_server_salt": srtp[46:60].hex(),
        "app_client": dtls_protect(
            client_write_key, client_iv, 1, 1, 23,
            b"hello dtls").hex(),
        "app_server": dtls_protect(
            server_write_key, server_iv, 1, 1, 23,
            b"hello back").hex(),
    }
