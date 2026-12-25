#!/usr/bin/env python3
"""Independent Python models for parcel 11 slice 11d.

Transcribed from oracle pin 162a04aa (read, not executed):
STUN wire and builders from `wacore/src/voip/stun.rs`, ICE
credentials from `voip_control/relay_parse.rs`, transport
decisions from `src/voip/transport/native.rs`. DTLS/SCTP/ICE
support models follow RFC 6347/5246/5288, RFC 4960/8832 and
RFC 8445/7675. Expected values are computed here, never by
consulting the Blood candidate.
"""
from __future__ import annotations

import binascii
import hashlib
import hmac as hmac_mod
import struct

PIN = "162a04aa152007cdb9f7fe817dfd8aa6381cc9d2"
MAGIC = 0x2112A442

CASES: list[dict] = []


def add(desc: str, body: list[str]) -> None:
    CASES.append({"kind": "transport11d", "desc": desc,
                  "body": body})


def blist(data: bytes | list[int]) -> str:
    return "[" + ", ".join(str(b) for b in data) + "]"


def bstr(text: str) -> str:
    return '"' + text.replace("\\", "\\\\").replace(
        '"', '\\"') + '"'


def bbool(value: bool) -> str:
    return "true" if value else "false"


# --- STUN model (oracle stun.rs) ---

def pad4(n: int) -> int:
    return (4 - n % 4) % 4


def stun_attr(attr_type: int, value: bytes) -> bytes:
    return struct.pack(">HH", attr_type, len(value)) + value \
        + b"\x00" * pad4(len(value))


def crc32(buf: bytes) -> int:
    return binascii.crc32(buf) & 0xFFFFFFFF


def pseudo_header(msg_type: int, msg_len: int, tx: bytes) -> bytes:
    return struct.pack(">HHI", msg_type, msg_len, MAGIC) + tx


def encode_stun(msg_type: int, tx: bytes, attrs: bytes,
                key: bytes | None, fingerprint: bool) -> bytes:
    body = attrs
    if key is not None:
        header = pseudo_header(msg_type, len(body) + 24, tx)
        mi = hmac_mod.new(key, header + body,
                          hashlib.sha1).digest()
        body += stun_attr(0x0008, mi)
    if fingerprint:
        header = pseudo_header(msg_type, len(body) + 8, tx)
        fp = crc32(header + body) ^ 0x5354554E
        body += stun_attr(0x8028, struct.pack(">I", fp))
    return pseudo_header(msg_type, len(body), tx) + body


def xor_endpoint(ip: str, port: int) -> bytes | None:
    parts = ip.split(".")
    if len(parts) != 4:
        return None
    octets = []
    for part in parts:
        if not part.isdigit() or len(part) > 3:
            return None
        value = int(part)
        if value > 255:
            return None
        octets.append(value)
    xor_addr = [0x21, 0x12, 0xA4, 0x42]
    return struct.pack(">H", port ^ 0x2112) + bytes(
        o ^ x for o, x in zip(octets, xor_addr))


def hkdf_sha256(salt: bytes, ikm: bytes, info: bytes,
                length: int) -> bytes:
    prk = hmac_mod.new(salt, ikm, hashlib.sha256).digest()
    out = b""
    block = b""
    counter = 1
    while len(out) < length:
        block = hmac_mod.new(
            prk, block + info + bytes([counter]),
            hashlib.sha256).digest()
        out += block
        counter += 1
    return out[:length]


def derive_ssrc(call_id: str, lid: str, slot: int) -> int:
    okm = hkdf_sha256(call_id.encode(), lid.encode(),
                      struct.pack("<I", slot), 4)
    return struct.unpack("<I", okm)[0]


def pb_varint(value: int) -> bytes:
    out = b""
    while True:
        byte = value & 0x7F
        value >>= 7
        if value == 0:
            return out + bytes([byte])
        out += bytes([byte | 0x80])


def pb_tag(field: int, wire: int) -> bytes:
    return pb_varint((field << 3) | wire)


def pb_len(field: int, data: bytes) -> bytes:
    return pb_tag(field, 2) + pb_varint(len(data)) + data


WASM_SLOTS = [(0, 0, 0), (0, 1, 1), (0, 2, 4), (1, 0, 2),
              (1, 1, 3), (1, 2, 5), (2, 0, 7), (2, 1, 8),
              (2, 2, 6)]


def wasm_descriptors(ssrcs: list[int],
                     hbh: list[int]) -> bytes:
    out = b""
    for (stream, sub, _slot), ssrc in zip(WASM_SLOTS, ssrcs):
        if ssrc == 0:
            continue
        d = b""
        if stream:
            d += pb_tag(1, 0) + pb_varint(stream)
        if sub:
            d += pb_tag(2, 0) + pb_varint(sub)
        d += pb_tag(3, 0) + pb_varint(ssrc)
        out += pb_len(1, d)
    for index, ssrc in enumerate(hbh):
        if ssrc == 0:
            continue
        d = pb_tag(1, 0) + pb_varint(index + 3)
        d += pb_tag(2, 0) + pb_varint(3)
        d += pb_tag(3, 0) + pb_varint(ssrc)
        out += pb_len(1, d)
    return out


def normalized(pids: list[int]) -> list[int]:
    return sorted(set(pids))


def wasm_sender_sub(ssrcs: list[int], pids: list[int],
                    video: bool) -> bytes:
    packed = b"".join(pb_varint(s) for s in ssrcs if s)
    subscription = pb_len(1, packed)
    for pid in pids:
        participant = pb_tag(1, 0) + pb_varint(pid)
        if video:
            participant += pb_tag(2, 0) + pb_varint(1)
        subscription += pb_len(2, participant)
    return pb_len(1, pb_len(1, subscription))


def wasm_group_sender(ssrcs: list[int], app: int,
                      pids: list[int]) -> bytes:
    pids = normalized(pids)
    return (wasm_sender_sub(ssrcs[3:6], pids, True)
            + wasm_sender_sub(ssrcs[6:9], [], False)
            + wasm_sender_sub(ssrcs[0:3], pids, False)
            + wasm_sender_sub([app], pids, False))


def wasm_group_receiver(pids: list[int]) -> bytes:
    out = b""
    for pid in normalized(pids):
        out += pb_len(2, pb_tag(1, 0) + pb_varint(pid))
    return out


def wasm_endpoint_attr(endpoint_xor: bytes) -> bytes:
    return struct.pack(">H", 1) + endpoint_xor


def wasm_group_allocate(tx: bytes, token: bytes,
                        endpoint_xor: bytes, key: bytes,
                        ssrcs: list[int], app: int,
                        hbh: list[int],
                        pids: list[int]) -> bytes:
    pids_n = normalized(pids)
    descriptors = wasm_descriptors(
        ssrcs, hbh if len(pids_n) > 1 else [0, 0])
    attrs = stun_attr(0x4000, token)
    if pids_n:
        attrs += stun_attr(
            0x4025, wasm_group_sender(ssrcs, app, pids_n))
        attrs += stun_attr(
            0x4021, wasm_group_receiver(pids_n))
    attrs += stun_attr(0x4024, descriptors)
    if pids_n:
        attrs += stun_attr(0x805A, pb_varint(len(pids_n)))
    attrs += stun_attr(
        0x0016, wasm_endpoint_attr(endpoint_xor))
    return encode_stun(0x0003, tx, attrs, key, False)


def wasm_allocate(tx: bytes, token: bytes,
                  endpoint_xor: bytes, key: bytes,
                  call_id: str, lid: str) -> bytes:
    ssrcs = [derive_ssrc(call_id, lid, slot)
             for _s, _t, slot in WASM_SLOTS]
    attrs = stun_attr(0x4000, token)
    attrs += stun_attr(0x4024, wasm_descriptors(ssrcs, [0, 0]))
    attrs += stun_attr(
        0x0016, wasm_endpoint_attr(endpoint_xor))
    return encode_stun(0x0003, tx, attrs, key, False)


def voip_sender_sub(ssrc: int) -> bytes:
    sender = pb_tag(3, 0) + pb_varint(ssrc)
    sender += pb_tag(5, 0) + pb_varint(0)
    sender += pb_tag(6, 0) + pb_varint(0)
    return pb_len(1, sender)


def apk_sender_sub(ssrc: int, pid: int | None) -> bytes:
    layers = pb_tag(1, 0) + pb_varint(ssrc * 2)
    if pid is not None:
        entry = pb_tag(1, 0) + pb_varint(pid * 2)
        entry += pb_len(2, b"audio")
        layers += pb_len(2, entry)
    return pb_len(1, pb_len(1, layers))


def apk_descriptors(ssrc: int) -> bytes:
    d = pb_len(1, b"audio") + pb_len(2, b"OPUS")
    d += pb_tag(3, 0) + pb_varint(ssrc * 2)
    d += pb_tag(4, 0) + pb_varint(0)
    return pb_len(1, d)


def android_allocate(tx: bytes, token: bytes, ssrc: int,
                     pid: int | None, key: bytes,
                     fingerprint: bool) -> bytes:
    attrs = stun_attr(0x4000, token)
    attrs += stun_attr(0x4025, apk_sender_sub(ssrc, pid))
    attrs += stun_attr(0x4024, apk_descriptors(ssrc))
    return encode_stun(0x0003, tx, attrs, key, fingerprint)


def is_complete(data: bytes) -> bool:
    if len(data) < 20 or data[0] & 0xC0:
        return False
    if data[4:8] != struct.pack(">I", MAGIC):
        return False
    body_len = struct.unpack(">H", data[2:4])[0]
    return body_len % 4 == 0 and len(data) >= 20 + body_len


def parse_attrs(data: bytes) -> list[tuple[int, bytes]]:
    if not is_complete(data):
        return []
    body_len = struct.unpack(">H", data[2:4])[0]
    body = data[20:20 + body_len]
    attrs = []
    off = 0
    while off + 4 <= len(body):
        attr_type, length = struct.unpack(
            ">HH", body[off:off + 4])
        if off + 4 + length > len(body):
            break
        attrs.append((attr_type, body[off + 4:off + 4 + length]))
        off += 4 + length + pad4(length)
    return attrs


def error_code(data: bytes) -> int | None:
    if not is_complete(data):
        return None
    msg_type = ((data[0] & 0x3F) << 8) | data[1]
    if msg_type not in (0x0113, 0x0111):
        return None
    body_len = struct.unpack(">H", data[2:4])[0]
    end = 20 + body_len
    off = 20
    while off + 4 <= end:
        attr_type, length = struct.unpack(
            ">HH", data[off:off + 4])
        if attr_type == 0x0009 and length >= 4 \
                and off + 4 + length <= end:
            cls = data[off + 6] & 0x07
            number = data[off + 7]
            if 3 <= cls <= 6 and number <= 99:
                return cls * 100 + number
            return None
        off += 4 + length + pad4(length)
    return None


# --- ICE model (RFC 8445) ---

TYPE_PREF = {"host": 126, "prflx": 110, "srflx": 100,
             "relay": 0}


def candidate_priority(kind: str, local: int,
                       component: int) -> int:
    local = min(local, 65535)
    component = max(1, min(component, 256))
    return (TYPE_PREF[kind] << 24) + (local << 8) \
        + (256 - component)


def pair_priority(controlling: int, controlled: int) -> int:
    return (min(controlling, controlled) << 32) \
        + max(controlling, controlled) * 2 \
        + (1 if controlling > controlled else 0)


def role_conflict(local: str, remote: str, local_tie: int,
                  remote_tie: int) -> str:
    if local != remote:
        return "None"
    if local == "controlling":
        return "KeepRoleReject487" if local_tie >= remote_tie \
            else "SwitchRole"
    return "SwitchRole" if local_tie >= remote_tie \
        else "KeepRoleReject487"


# --- DTLS model (RFC 6347/5246/5288) ---

def prf(secret: bytes, label: bytes, seed: bytes,
        length: int) -> bytes:
    label_seed = label + seed
    out = b""
    a = hmac_mod.new(secret, label_seed,
                     hashlib.sha256).digest()
    while len(out) < length:
        out += hmac_mod.new(secret, a + label_seed,
                            hashlib.sha256).digest()
        a = hmac_mod.new(secret, a, hashlib.sha256).digest()
    return out[:length]


def master_secret(pre: bytes, client_random: bytes,
                  server_random: bytes) -> bytes:
    return prf(pre, b"master secret",
               client_random + server_random, 48)


def key_block(master: bytes, server_random: bytes,
              client_random: bytes, length: int) -> bytes:
    return prf(master, b"key expansion",
               server_random + client_random, length)


# AES-128 (FIPS 197) and GCM (SP 800-38D), transcribed for
# record-protection expectations; validated in seal_11d.py
# against the NIST GCM test vector.

def _gf_mul(a: int, b: int) -> int:
    result = 0
    for _ in range(8):
        if b & 1:
            result ^= a
        carry = a & 0x80
        a = (a << 1) & 0xFF
        if carry:
            a ^= 0x1B
        b >>= 1
    return result


def _gf_pow(a: int, power: int) -> int:
    result = 1
    while power:
        if power & 1:
            result = _gf_mul(result, a)
        a = _gf_mul(a, a)
        power >>= 1
    return result


def _sbox(x: int) -> int:
    inv = 0 if x == 0 else _gf_pow(x, 254)
    s = inv
    for shift in (1, 2, 3, 4):
        s ^= ((inv << shift) | (inv >> (8 - shift))) & 0xFF
    return (s ^ 0x63) & 0xFF


SBOX = [_sbox(i) for i in range(256)]
RCON = [1, 2, 4, 8, 16, 32, 64, 128, 27, 54]


def aes128_encrypt(key: bytes, block: bytes) -> bytes:
    words = [list(key[i:i + 4]) for i in range(0, 16, 4)]
    for i in range(4, 44):
        temp = list(words[i - 1])
        if i % 4 == 0:
            temp = [SBOX[temp[1]] ^ RCON[i // 4 - 1],
                    SBOX[temp[2]], SBOX[temp[3]],
                    SBOX[temp[0]]]
        words.append([words[i - 4][j] ^ temp[j]
                      for j in range(4)])
    state = [[block[r + 4 * c] for c in range(4)]
             for r in range(4)]

    def add_round(round_index: int) -> None:
        for c in range(4):
            for r in range(4):
                state[r][c] ^= words[round_index * 4 + c][r]

    add_round(0)
    for round_index in range(1, 11):
        for r in range(4):
            for c in range(4):
                state[r][c] = SBOX[state[r][c]]
        for r in range(4):
            state[r] = state[r][r:] + state[r][:r]
        if round_index < 10:
            for c in range(4):
                col = [state[r][c] for r in range(4)]
                state[0][c] = _gf_mul(col[0], 2) \
                    ^ _gf_mul(col[1], 3) ^ col[2] ^ col[3]
                state[1][c] = col[0] ^ _gf_mul(col[1], 2) \
                    ^ _gf_mul(col[2], 3) ^ col[3]
                state[2][c] = col[0] ^ col[1] \
                    ^ _gf_mul(col[2], 2) ^ _gf_mul(col[3], 3)
                state[3][c] = _gf_mul(col[0], 3) ^ col[1] \
                    ^ col[2] ^ _gf_mul(col[3], 2)
        add_round(round_index)
    return bytes(state[r][c] for c in range(4) for r in range(4))


def _ghash(h: bytes, aad: bytes, ciphertext: bytes) -> bytes:
    def mul(x: int, y: int) -> int:
        result = 0
        for i in range(128):
            if (y >> (127 - i)) & 1:
                result ^= x
            if x & 1:
                x = (x >> 1) ^ (0xE1 << 120)
            else:
                x >>= 1
        return result

    h_int = int.from_bytes(h, "big")
    y = 0
    for data in (aad, ciphertext):
        for off in range(0, len(data), 16):
            chunk = data[off:off + 16].ljust(16, b"\x00")
            y = mul(y ^ int.from_bytes(chunk, "big"), h_int)
    lengths = struct.pack(">QQ", len(aad) * 8,
                          len(ciphertext) * 8)
    y = mul(y ^ int.from_bytes(lengths, "big"), h_int)
    return y.to_bytes(16, "big")


def aes128_gcm_seal(key: bytes, nonce: bytes, aad: bytes,
                    plaintext: bytes) -> bytes:
    h = aes128_encrypt(key, b"\x00" * 16)
    j0 = nonce + struct.pack(">I", 1)
    ciphertext = b""
    counter = 2
    for off in range(0, len(plaintext), 16):
        chunk = plaintext[off:off + 16]
        keystream = aes128_encrypt(
            key, nonce + struct.pack(">I", counter))
        counter += 1
        ciphertext += bytes(a ^ b for a, b in
                            zip(chunk, keystream))
    tag_mask = aes128_encrypt(key, j0)
    tag = bytes(a ^ b for a, b in zip(
        _ghash(h, aad, ciphertext), tag_mask))
    return ciphertext + tag


def dtls_record(content_type: int, version: int, epoch: int,
                sequence: int, fragment: bytes) -> bytes:
    return struct.pack(">BHH", content_type, version, epoch) \
        + sequence.to_bytes(6, "big") \
        + struct.pack(">H", len(fragment)) + fragment


def dtls_protect(key: bytes, salt: bytes, epoch: int,
                 sequence: int, content_type: int,
                 plaintext: bytes) -> bytes:
    explicit = struct.pack(">H", epoch) \
        + sequence.to_bytes(6, "big")
    nonce = salt + explicit
    aad = explicit + struct.pack(
        ">BHH", content_type, 0xFEFD, len(plaintext))
    sealed = aes128_gcm_seal(key, nonce, aad, plaintext)
    return dtls_record(content_type, 0xFEFD, epoch, sequence,
                       explicit + sealed)


# --- SCTP model (RFC 4960) ---

def crc32c(buf: bytes) -> int:
    crc = 0xFFFFFFFF
    for byte in buf:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ (0x82F63B78 if crc & 1 else 0)
    return crc ^ 0xFFFFFFFF


def sctp_chunk(chunk_type: int, flags: int,
               value: bytes) -> bytes:
    out = struct.pack(">BBH", chunk_type, flags,
                      len(value) + 4) + value
    return out + b"\x00" * pad4(len(out))


def sctp_packet(source: int, destination: int, vtag: int,
                chunks: list[bytes]) -> bytes:
    out = struct.pack(">HHII", source, destination, vtag, 0)
    out += b"".join(chunks)
    checksum = crc32c(out)
    return out[:8] + struct.pack("<I", checksum) + out[12:]


def data_value(tsn: int, stream: int, ssn: int, ppi: int,
               payload: bytes) -> bytes:
    return struct.pack(">IHHI", tsn, stream, ssn, ppi) + payload


def assoc_on_chunk(state: str, chunk_type: int) -> str | None:
    if chunk_type == 6 and state != "Closed":
        return "Closed"
    table = {
        ("Closed", 10): "Established",
        ("CookieWait", 2): "CookieEchoed",
        ("CookieEchoed", 11): "Established",
        ("Established", 7): "ShutdownReceived",
        ("ShutdownPending", 7): "ShutdownReceived",
        ("ShutdownSent", 8): "Closed",
        ("ShutdownSent", 7): "ShutdownAckSent",
        ("ShutdownAckSent", 14): "Closed",
    }
    return table.get((state, chunk_type))


# --- Dial race model (oracle native.rs) ---

def dial_decide(advertised_port: int,
                adv: tuple[int | None, bool],
                web: tuple[int | None, bool]
                ) -> tuple[int, str, str]:
    def done(result):
        at, _ok = result
        return at if at is not None and at <= 12000 else None

    adv_at, web_at = done(adv), done(web)
    if advertised_port == 3480:
        if adv_at is None:
            return (0, "", "Timeout")
        if adv[1]:
            return (advertised_port, "OnlyCandidate", "")
        return (0, "", "AllCandidatesFailed")
    web_first = (web_at is not None
                 and (adv_at is None or web_at <= adv_at))
    if web_first:
        if web[1]:
            return (3480, "WebClientFirst", "")
        if adv_at is None:
            return (0, "", "Timeout")
        if adv[1]:
            return (advertised_port, "WebClientFailed", "")
        return (0, "", "AllCandidatesFailed")
    if adv_at is None:
        return (0, "", "Timeout")
    if not adv[1]:
        if web_at is None:
            return (0, "", "Timeout")
        if web[1]:
            return (3480, "AdvertisedFailed", "")
        return (0, "", "AllCandidatesFailed")
    if adv_at >= 8000:
        return (advertised_port, "CutoffReached", "")
    left = 8000 - adv_at
    wait = min(left, 1500)
    if web_at is not None and web_at <= adv_at + wait:
        if web[1]:
            return (3480, "BothAnsweredPreferredWebClient", "")
        return (advertised_port, "WebClientFailed", "")
    if left < 1500:
        return (advertised_port, "CutoffReached", "")
    return (advertised_port, "GraceExpired", "")
