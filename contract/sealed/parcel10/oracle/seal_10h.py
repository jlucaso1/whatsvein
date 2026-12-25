#!/usr/bin/env python3
"""Append sealed parcel 10 slice 10h fixtures and checks, then reseal.

Provenance: rules transcribed from the whatsapp-rust oracle at
162a04aa152007cdb9f7fe817dfd8aa6381cc9d2
(wacore/libsignal/src/protocol/operations.rs, messages.rs, error.rs,
records.rs; wacore/src/prekeys.rs, iq/prekeys.rs, reporting_token.rs,
messages.rs, send/encrypt.rs). The oracle was read, not executed.
Expected values are computed here from those rules, independently of
the candidate. Run after seal.py, seal10b.py, seal_10e.py, seal_10f.py
and seal_10g.py; idempotent (10h checks are stripped and re-added).
"""

from __future__ import annotations

import hashlib
import hmac as hmac_mod
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONTRACT = HERE.parent
SKIP_DIRS = {"target", ".oracle-target", "__pycache__", ".blood", ".git"}
ORACLE_PIN = "162a04aa152007cdb9f7fe817dfd8aa6381cc9d2"


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n",
                    encoding="utf-8")


def hx(data: bytes) -> str:
    return data.hex()


# --- protobuf framing -------------------------------------------------

def varint(value: int) -> bytes:
    value &= (1 << 64) - 1
    out = b""
    while True:
        byte = value & 0x7F
        value >>= 7
        if value:
            out += bytes([byte | 0x80])
        else:
            return out + bytes([byte])


def field_bytes(number: int, payload: bytes) -> bytes:
    return varint(number << 3 | 2) + varint(len(payload)) + payload


def field_varint(number: int, value: int) -> bytes:
    return varint(number << 3) + varint(value)


def field_fixed32(number: int, payload: bytes) -> bytes:
    return varint(number << 3 | 5) + payload


def field_fixed64(number: int, payload: bytes) -> bytes:
    return varint(number << 3 | 1) + payload


def decode_varint(data: bytes, pos: int):
    value = 0
    shift = 0
    i = 0
    while pos + i < len(data):
        byte = data[pos + i]
        if shift == 63 and byte > 1:
            return None
        value |= (byte & 0x7F) << shift
        if byte & 0x80 == 0:
            return value, i + 1
        shift += 7
        if shift > 63:
            return None
        i += 1
    return None


# --- plaintext padding ------------------------------------------------

def pad_with(content: bytes, pad: int) -> bytes:
    return content + bytes([pad]) * pad


def unpad(data: bytes, version: int):
    if version == 3:
        return data, None
    if not data:
        return None, "Empty"
    pad = data[-1]
    if pad == 0 or pad > len(data):
        return None, "InvalidLength"
    if data[len(data) - pad:] != bytes([pad]) * pad:
        return None, "InvalidBytes"
    return data[:len(data) - pad], None


def mci_bytes(secret, version) -> bytes:
    out = b""
    if secret is not None:
        out += field_bytes(3, secret)
    if version is not None:
        out += field_varint(8, version)
    return out


def splice(content: bytes, mci) -> bytes:
    if mci is None:
        return content
    return content + field_bytes(35, mci)


def own_wire(content: bytes, mci, destination: str) -> bytes:
    inner = field_bytes(1, destination.encode()) + field_bytes(2, content)
    return splice(field_bytes(31, inner), mci)


def padding_fixture():
    fx = {}
    fx["pad_len"] = [{"byte": b, "want": (b & 15) + 1}
                     for b in (0, 1, 14, 15, 16, 31, 47, 128, 240, 255)]
    contents = [b"", b"\x08\x01", b"hello", bytes(range(40)), b"\x0a\x02hi"]
    fx["pad_message"] = []
    for content in contents:
        for pad in (1, 16):
            fx["pad_message"].append(
                {"content": hx(content), "pad": pad,
                 "want": hx(pad_with(content, pad))})
    fx["pad_message"].append(
        {"content": hx(b"abc"), "pad": 3, "want": hx(pad_with(b"abc", 3))})
    fx["unpad"] = []
    for content, pad, version in [(b"hello", 1, 2), (b"hello", 16, 2),
                                  (b"", 1, 2), (b"\x08\x01", 4, 2),
                                  (b"abc\x03", 0, 3), (b"", 0, 3),
                                  (bytes(range(30)), 7, 1),
                                  (b"x", 2, 0)]:
        data = pad_with(content, pad) if pad else content
        want, err = unpad(data, version)
        fx["unpad"].append({"data": hx(data), "version": version,
                            "want": hx(want) if want is not None else None,
                            "error": err})
    for data, version in [(b"", 2), (b"\x00", 2), (b"ab\x03", 2),
                          (b"ab\x02\x03", 2), (b"\x05\x05", 2),
                          (b"hello\x00", 2), (b"\x01\x02", 2)]:
        want, err = unpad(data, version)
        fx["unpad"].append({"data": hx(data), "version": version,
                            "want": hx(want) if want is not None else None,
                            "error": err})
    fx["mci"] = []
    for secret, version in [(bytes([7] * 32), 2), (None, 2),
                            (bytes([1, 2]), None), (None, None),
                            (b"", 0), (bytes([9]), -1),
                            (bytes([9]), 300), (bytes(range(32)), 2)]:
        fx["mci"].append({
            "secret": hx(secret) if secret is not None else None,
            "version": version,
            "want": hx(mci_bytes(secret, version))})
    fx["splice"] = []
    for content, secret in [(b"\x0a\x02hi", bytes([7] * 32)),
                           (b"", bytes([1])),
                           (field_bytes(35, mci_bytes(b"old", 1)),
                            bytes([2] * 32))]:
        mci = mci_bytes(secret, 2)
        fx["splice"].append({"content": hx(content), "mci": hx(mci),
                             "want": hx(splice(content, mci))})
    fx["splice"].append({"content": hx(b"abc"), "mci": None,
                         "want": hx(b"abc")})
    fx["skdm"] = []
    for group, axolotl, pad in [("123@g.us", b"\x33\x01\x02", 1),
                                ("120363000000000000@g.us", bytes(range(60)), 16),
                                ("", b"", 5),
                                ("999@g.us", b"\xff" * 33, 3)]:
        inner = field_bytes(1, group.encode()) + field_bytes(2, axolotl)
        want = pad_with(field_bytes(2, inner), pad)
        fx["skdm"].append({"group": group, "axolotl": hx(axolotl),
                           "pad": pad, "want": hx(want)})
    fx["dm"] = []
    for content, secret, dest, rpad, opad in [
            (b"\x0a\x02hi", bytes([7] * 32), "123@s.whatsapp.net", 1, 2),
            (b"\x0a\x02hi", None, "123@s.whatsapp.net", 16, 16),
            (bytes(range(50)), bytes([3] * 32), "5511:2@lid", 4, 9),
            (b"", bytes([5]), "x@y", 3, 3)]:
        mci = mci_bytes(secret, 2) if secret is not None else None
        fx["dm"].append({
            "content": hx(content),
            "mci": hx(mci) if mci is not None else None,
            "destination": dest, "recipient_pad": rpad, "own_pad": opad,
            "recipient": hx(pad_with(splice(content, mci), rpad)),
            "own": hx(pad_with(own_wire(content, mci, dest), opad))})
    fx["own_wire"] = []
    for content, secret, dest in [(b"\x0a\x02hi", bytes([7] * 32), "123@s.whatsapp.net"),
                                  (b"abc", None, "9@lid"),
                                  (b"", b"s", "")]:
        mci = mci_bytes(secret, 2) if secret is not None else None
        fx["own_wire"].append({
            "content": hx(content),
            "mci": hx(mci) if mci is not None else None,
            "destination": dest,
            "want": hx(own_wire(content, mci, dest))})
    return fx


# --- reporting tokens -------------------------------------------------

CONTEXT = [(21, None, False), (22, None, False)]
FUTURE = [(1, None, True)]


def _sub(fields):
    return fields


REPORTING_FIELDS = [
    (1, None, False),
    (3, _sub([(2, None, False), (3, None, False), (8, None, False),
              (11, None, False), (17, CONTEXT, False), (25, None, False)]), False),
    (4, _sub([(1, None, False), (16, None, False),
              (17, CONTEXT, False)]), False),
    (5, _sub([(3, None, False), (4, None, False), (5, None, False),
              (16, None, False), (17, CONTEXT, False)]), False),
    (6, _sub([(1, None, False), (17, CONTEXT, False),
              (30, None, False)]), False),
    (7, _sub([(2, None, False), (7, None, False), (10, None, False),
              (17, CONTEXT, False), (20, None, False)]), False),
    (8, _sub([(2, None, False), (7, None, False), (9, None, False),
              (17, CONTEXT, False), (21, None, False)]), False),
    (9, _sub([(2, None, False), (6, None, False), (7, None, False),
              (13, None, False), (17, CONTEXT, False),
              (20, None, False)]), False),
    (12, _sub([(1, None, False), (2, None, False), (14, None, True),
               (15, None, False)]), False),
    (18, _sub([(6, None, False), (16, None, False),
               (17, CONTEXT, False)]), False),
    (26, _sub([(4, None, False), (5, None, False), (8, None, False),
               (13, None, False), (17, CONTEXT, False)]), False),
    (28, _sub([(1, None, False), (2, None, False), (4, None, False),
               (5, None, False), (6, None, False),
               (7, CONTEXT, False)]), False),
    (37, FUTURE, False),
    (49, _sub([(2, None, False),
               (3, [(1, None, False), (2, None, False)], False),
               (5, CONTEXT, False),
               (8, [(1, None, False), (2, None, False)], False)]), False),
    (53, FUTURE, False),
    (55, FUTURE, False),
    (58, FUTURE, False),
    (59, FUTURE, False),
    (60, None, False),  # placeholder replaced below
    (64, None, False),
    (66, None, False),
    (74, FUTURE, False),
    (87, FUTURE, False),
    (88, _sub([(1, None, False),
               (2, [(1, None, False)], False),
               (3, CONTEXT, False)]), False),
    (92, FUTURE, False),
    (93, FUTURE, False),
    (94, FUTURE, False),
]
_POLL = REPORTING_FIELDS[13][1]
_VIDEO = REPORTING_FIELDS[7][1]
REPORTING_FIELDS[18] = (60, _POLL, False)
REPORTING_FIELDS[19] = (64, _POLL, False)
REPORTING_FIELDS[20] = (66, _VIDEO, False)


def render_fields(fields) -> str:
    parts = []
    for number, subfields, is_message in fields:
        text = str(number)
        if is_message:
            text += "*"
        if subfields is not None:
            text += "(" + render_fields(subfields) + ")"
        parts.append(text)
    return ",".join(parts)


def count_fields(fields) -> int:
    total = 0
    for _, subfields, _ in fields:
        total += 1
        if subfields is not None:
            total += count_fields(subfields)
    return total


class InvalidWire(Exception):
    pass


def collect(data: bytes, whitelist, depth: int):
    extracted = []
    pos = 0
    while pos < len(data):
        decoded = decode_varint(data, pos)
        if decoded is None:
            raise InvalidWire
        tag, tag_len = decoded
        if tag > 0xFFFFFFFF:
            raise InvalidWire
        number = tag >> 3
        if number == 0:
            raise InvalidWire
        wire = tag & 7
        start = pos
        pos += tag_len
        entry = next((f for f in whitelist if f[0] == number), None)
        if wire == 0:
            decoded = decode_varint(data, pos)
            if decoded is None:
                raise InvalidWire
            pos += decoded[1]
            if entry is not None:
                extracted.append((number, data[start:pos]))
        elif wire == 1:
            if pos + 8 > len(data):
                raise InvalidWire
            pos += 8
            if entry is not None:
                extracted.append((number, data[start:pos]))
        elif wire == 5:
            if pos + 4 > len(data):
                raise InvalidWire
            pos += 4
            if entry is not None:
                extracted.append((number, data[start:pos]))
        elif wire == 2:
            decoded = decode_varint(data, pos)
            if decoded is None:
                raise InvalidWire
            length, len_size = decoded
            value_start = pos + len_size
            value_end = value_start + length
            if value_end > len(data):
                raise InvalidWire
            pos = value_end
            if entry is None:
                continue
            _, subfields, is_message = entry
            nested = REPORTING_FIELDS if is_message else subfields
            if nested is None:
                extracted.append((number, data[start:pos]))
                continue
            if depth == 0:
                raise InvalidWire
            inner = serialize(data[value_start:value_end], nested,
                              tag, depth - 1)
            if inner is not None:
                extracted.append((number, inner))
        else:
            raise InvalidWire
    extracted.sort(key=lambda piece: piece[0])  # stable
    return extracted


def serialize(data: bytes, whitelist, outer_tag, depth: int):
    pieces = collect(data, whitelist, depth)
    if not pieces:
        return None
    body = b"".join(piece for _, piece in pieces)
    if outer_tag is None:
        return body
    return varint(outer_tag) + varint(len(body)) + body


def extract_content(data: bytes, whitelist=REPORTING_FIELDS):
    try:
        return serialize(data, whitelist, None, 100)
    except InvalidWire:
        return None


def hkdf_key(secret: bytes, info: bytes) -> bytes:
    prk = hmac_mod.new(bytes(32), secret, hashlib.sha256).digest()
    return hmac_mod.new(prk, info + b"\x01", hashlib.sha256).digest()


def reporting_info(stanza: str, sender: str, remote: str) -> bytes:
    return (stanza.encode() + sender.encode() + remote.encode()
            + b"Report Token")


def reporting_fixture():
    fx = {}
    fx["whitelist_render"] = render_fields(REPORTING_FIELDS)
    fx["whitelist_count"] = count_fields(REPORTING_FIELDS)
    fx["info"] = []
    for stanza, sender, remote in [
            ("3EB0ABCDEF", "5511987650001@s.whatsapp.net",
             "5511987650002@s.whatsapp.net"),
            ("", "", ""),
            ("ABC", "123@lid", "456@g.us"),
            ("X" * 60, "1@s.whatsapp.net", "2@s.whatsapp.net")]:
        info = reporting_info(stanza, sender, remote)
        fx["info"].append({"stanza": stanza, "sender": sender,
                           "remote": remote, "want": hx(info),
                           "inline": len(info) <= 128})
    fx["derive"] = []
    for secret, stanza, sender, remote in [
            (bytes([1] * 32), "3EB0ABCDEF", "5511987650001@s.whatsapp.net",
             "5511987650002@s.whatsapp.net"),
            (bytes(range(32)), "ID1", "123@lid", "456@lid"),
            (bytes([0xAB] * 32), "", "", ""),
            (hashlib.sha256(b"secret").digest(), "Z" * 40,
             "9@s.whatsapp.net", "8@s.whatsapp.net")]:
        key = hkdf_key(secret, reporting_info(stanza, sender, remote))
        fx["derive"].append({"secret": hx(secret), "stanza": stanza,
                             "sender": sender, "remote": remote,
                             "want": hx(key)})
    fx["derive_err"] = [{"secret": hx(bytes(n)), "error": "InvalidSecretLength"}
                        for n in (0, 31, 33)]
    conv = field_bytes(1, b"hello")
    ext = field_bytes(6, field_bytes(1, b"hi")
                      + field_bytes(17, field_varint(21, 3)
                                    + field_varint(22, 1)
                                    + field_bytes(1, b"quoted"))
                      + field_varint(30, 2))
    image = field_bytes(3, field_bytes(2, b"image/jpeg")
                        + field_bytes(3, b"cap")
                        + field_bytes(1, b"https://x")
                        + field_varint(8, 100) + field_varint(11, 200)
                        + field_varint(25, 12345))
    future = field_bytes(37, field_bytes(1, conv))
    protocol = field_bytes(12, field_varint(2, 1)
                           + field_bytes(14, conv)
                           + field_varint(15, 1700000000000))
    poll = field_bytes(49, field_bytes(2, b"Q?")
                       + field_bytes(3, field_bytes(1, b"A")
                                     + field_bytes(2, b"v"))
                       + field_bytes(3, field_bytes(1, b"B")))
    cases = [
        conv,
        ext,
        image,
        future,
        protocol,
        poll,
        ext + conv,                       # sort by field number
        conv + conv,                      # ties keep wire order
        field_bytes(99, b"unknown") + conv,
        field_varint(99, 7),
        b"",
        field_bytes(6, field_bytes(99, b"x")),   # nested nothing
        field_bytes(6, b"\x0a\x05ab"),          # malformed nested
        b"\x0a\x05ab",                          # truncated
        b"\x00\x01",                            # field 0
        varint(1 << 32) + b"\x01",              # tag over u32
        field_bytes(1, b"a") + b"\x0b",         # group wire type
        field_fixed32(1, b"abcd"),
        field_fixed64(1, b"abcdefgh"),
        field_bytes(37, field_bytes(1, field_bytes(37, field_bytes(1, conv)))),
        field_bytes(88, field_varint(1, 2)
                    + field_bytes(2, field_bytes(1, b"opt")
                                  + field_varint(2, 5))),
        field_bytes(28, field_bytes(1, b"123@g.us")
                     + field_bytes(7, field_varint(22, 1))),
        field_bytes(26, field_bytes(4, b"image/webp")
                     + field_varint(13, 1)),
        b"\xff" * 10,                           # bad varint
        field_bytes(1, b"x" * 200),
        field_varint(3, 5),                     # whitelisted, wrong wire
        field_bytes(3, field_varint(2, 1)),     # nested wrong wire kept
    ]
    fx["extract"] = []
    for data in cases:
        want = extract_content(data)
        fx["extract"].append({"data": hx(data),
                              "want": hx(want) if want is not None else None})
    fx["should_include"] = [
        {"fields": fields, "want": want} for fields, want in [
            (["conversation"], True),
            (["reaction_message"], False),
            (["enc_reaction_message"], False),
            (["poll_update_message"], False),
            (["keep_in_chat_message"], False),
            (["conversation", "image_message"], True),
            ([], True),
            (["conversation", "keep_in_chat_message"], False)]]
    fx["calculate"] = []
    for key, content in [(bytes([2] * 32), conv),
                         (bytes(range(32)), b""),
                         (hashlib.sha256(b"k").digest(), ext)]:
        token = hmac_mod.new(key, content, hashlib.sha256).digest()[:16]
        fx["calculate"].append({"key": hx(key), "content": hx(content),
                                "want": hx(token)})
    fx["generate"] = []
    sender = "5511987650001@s.whatsapp.net"
    remote = "5511987650002@s.whatsapp.net"
    for fields, encoded, existing, fallback in [
            (["conversation"], conv, bytes([1] * 32), bytes([9] * 32)),
            (["extended_text_message"], ext, None, bytes([9] * 32)),
            (["conversation"], conv, bytes([1] * 31), bytes([9] * 32)),
            (["reaction_message"], conv, bytes([1] * 32), bytes([9] * 32)),
            (["conversation"], field_varint(99, 1), None, bytes([9] * 32)),
            (["image_message"], image, bytes(range(32)), bytes([9] * 32))]:
        content = extract_content(encoded)
        excluded = any(f in fields for f in
                       ("reaction_message", "enc_reaction_message",
                        "poll_update_message", "keep_in_chat_message"))
        if excluded or content is None:
            want = None
        else:
            secret = existing if existing is not None and len(existing) == 32 \
                else fallback
            key = hkdf_key(secret, reporting_info("3EB0ABCDEF", sender, remote))
            token = hmac_mod.new(key, content, hashlib.sha256).digest()[:16]
            want = {"secret": hx(secret), "token": hx(token), "version": 2}
        fx["generate"].append({
            "fields": fields, "encoded": hx(encoded),
            "stanza": "3EB0ABCDEF", "sender": sender, "remote": remote,
            "existing": hx(existing) if existing is not None else None,
            "fallback": hx(fallback), "want": want})
    fx["node"] = []
    for secret, token in [(bytes([1] * 32), bytes(range(16))),
                          (bytes([2] * 32), bytes([0xFF] * 16))]:
        fx["node"].append({
            "secret": hx(secret), "token": hx(token),
            "render": ('<reporting><reporting_token v="2">'
                       + token.hex() + "</reporting_token></reporting>"),
            "context": hx(mci_bytes(secret, 2))})
    fx["secret_extract"] = []
    for encoded in [
            conv + field_bytes(35, mci_bytes(bytes([7] * 32), 2)),
            conv,
            field_bytes(35, mci_bytes(b"first", 2))
            + field_bytes(35, mci_bytes(b"second", 2)),
            field_bytes(35, field_varint(8, 2)),
            b"\x0a\x05ab",
            field_bytes(35, b"\x1a\x03ab")]:
        want = None
        # mirror the candidate rule independently: last set secret in
        # a well-formed top-level walk
        pos = 0
        ok = True
        while pos < len(encoded):
            decoded = decode_varint(encoded, pos)
            if decoded is None:
                ok = False
                break
            tag, tag_len = decoded
            if tag > 0xFFFFFFFF or tag >> 3 == 0:
                ok = False
                break
            pos += tag_len
            wire = tag & 7
            if wire == 0:
                decoded = decode_varint(encoded, pos)
                if decoded is None:
                    ok = False
                    break
                pos += decoded[1]
            elif wire == 1:
                pos += 8
                if pos > len(encoded):
                    ok = False
                    break
            elif wire == 5:
                pos += 4
                if pos > len(encoded):
                    ok = False
                    break
            elif wire == 2:
                decoded = decode_varint(encoded, pos)
                if decoded is None:
                    ok = False
                    break
                length, len_size = decoded
                start = pos + len_size
                end = start + length
                if end > len(encoded):
                    ok = False
                    break
                if tag >> 3 == 35:
                    inner = encoded[start:end]
                    ipos = 0
                    inner_ok = True
                    found = None
                    while ipos < len(inner):
                        d2 = decode_varint(inner, ipos)
                        if d2 is None:
                            inner_ok = False
                            break
                        t2, l2 = d2
                        if t2 > 0xFFFFFFFF or t2 >> 3 == 0:
                            inner_ok = False
                            break
                        ipos += l2
                        w2 = t2 & 7
                        if w2 == 0:
                            d3 = decode_varint(inner, ipos)
                            if d3 is None:
                                inner_ok = False
                                break
                            ipos += d3[1]
                        elif w2 == 1:
                            ipos += 8
                            if ipos > len(inner):
                                inner_ok = False
                                break
                        elif w2 == 5:
                            ipos += 4
                            if ipos > len(inner):
                                inner_ok = False
                                break
                        elif w2 == 2:
                            d3 = decode_varint(inner, ipos)
                            if d3 is None:
                                inner_ok = False
                                break
                            s3 = ipos + d3[1]
                            e3 = s3 + d3[0]
                            if e3 > len(inner):
                                inner_ok = False
                                break
                            if t2 >> 3 == 3:
                                found = inner[s3:e3]
                            ipos = e3
                        else:
                            inner_ok = False
                            break
                    if inner_ok and found is not None:
                        want = found
                pos = end
            else:
                ok = False
                break
        if not ok:
            want = None
        fx["secret_extract"].append(
            {"encoded": hx(encoded),
             "want": hx(want) if want is not None else None})
    return fx


# --- prekey bundles ---------------------------------------------------

def node(tag, attrs=None, data=None, children=None):
    return {"tag": tag, "attrs": attrs or [],
            "bytes": hx(data) if data is not None else None,
            "children": children}


def key_node(tag, key_id, public, signature=None):
    children = [node("id", data=key_id.to_bytes(3, "big")[0:3]
                     if key_id < 1 << 24 else key_id.to_bytes(4, "big")[1:]),
                node("value", data=public)]
    if signature is not None:
        children.append(node("signature", data=signature))
    return node(tag, children=children)


def bundle_user(jid, registration=42, identity=None, pre_key=None,
                signed_id=9, signed_public=None, signature=None,
                kyber=None, device_identity=None, keys_wrap=False,
                extra=None):
    identity = identity if identity is not None else bytes([3] * 32)
    signed_public = signed_public if signed_public is not None \
        else bytes([4] * 32)
    signature = signature if signature is not None else bytes([5] * 64)
    inner = [node("identity", data=identity)]
    if pre_key is not None:
        inner.append(key_node("key", pre_key[0], pre_key[1]))
    inner.append(key_node("skey", signed_id, signed_public, signature))
    if kyber is not None:
        inner.append(kyber)
    children = [node("registration",
                     data=registration.to_bytes(4, "big"))]
    if keys_wrap:
        children.append(node("keys", children=inner))
    else:
        children += inner
    if device_identity is not None:
        children.append(node("device-identity", data=device_identity))
    if extra:
        children += extra
    return node("user", attrs=[["jid", jid]], children=children)


def kyber_node(tag="pqkey", key_id=7, public=None, signature=None):
    public = public if public is not None else bytes([6] * 1568)
    signature = signature if signature is not None else bytes([7] * 64)
    return node(tag, children=[
        node("id", data=key_id.to_bytes(3, "big")),
        node("value", data=public),
        node("signature", data=signature)])


def extract_public(record: bytes):
    result = None
    pos = 0
    expected = {1: 0, 2: 2, 3: 2}
    while pos < len(record):
        decoded = decode_varint(record, pos)
        if decoded is None:
            return None
        tag, consumed = decoded
        if tag > 0xFFFFFFFF:
            return None
        number = tag >> 3
        if number == 0:
            return None
        wire = tag & 7
        if number in expected and expected[number] != wire:
            return None
        pos += consumed
        if wire == 0:
            decoded = decode_varint(record, pos)
            if decoded is None:
                return None
            pos += decoded[1]
        elif wire == 2:
            decoded = decode_varint(record, pos)
            if decoded is None:
                return None
            length, len_size = decoded
            pos += len_size
            if pos + length > len(record):
                return None
            if number == 2:
                result = record[pos:pos + length]
            pos += length
        elif wire == 1:
            if pos + 8 > len(record):
                return None
            pos += 8
        elif wire == 5:
            if pos + 4 > len(record):
                return None
            pos += 4
        else:
            return None
    return result


def prekey_fixture():
    fx = {}
    identity = bytes([3] * 32)
    signed = bytes([4] * 32)
    signature = bytes([5] * 64)
    fx["bundle_new"] = []
    for sig_len, want in [(64, "ok"), (63, "InvalidArgument"),
                          (0, "InvalidArgument"), (65, "InvalidArgument")]:
        fx["bundle_new"].append({"signature_len": sig_len, "want": want})
    fx["bundle_kyber"] = []
    for key_id, public_len, sig_len, want in [
            (7, 1568, 64, "ok"),
            ((1 << 24) - 1, 1568, 64, "InvalidArgument"),
            ((1 << 24) - 2, 1568, 64, "ok"),
            (7, 1567, 64, "InvalidArgument"),
            (7, 1568, 63, "InvalidArgument"),
            (0, 1568, 64, "ok")]:
        fx["bundle_kyber"].append({"id": key_id, "public_len": public_len,
                                   "signature_len": sig_len, "want": want})
    fx["digest"] = []
    for prekeys in [[], [bytes([1] * 32)],
                    [bytes([1] * 32), bytes([2] * 32)]]:
        digest = hashlib.sha1(
            identity + signed + signature + b"".join(prekeys)).digest()
        fx["digest"].append({
            "identity": hx(identity), "signed": hx(signed),
            "signature": hx(signature),
            "prekeys": [hx(p) for p in prekeys], "want": hx(digest)})
    fx["pq_digest"] = []
    for prekeys, last_resort, kybers in [
            ([], None, []),
            ([bytes([1] * 32)], (bytes([6] * 1568), bytes([7] * 64)), []),
            ([], (bytes([6] * 1568), bytes([7] * 64)),
             [bytes([8] * 1568), bytes([9] * 1568)]),
            ([bytes([1] * 32)], None, [bytes([8] * 1568)])]:
        data = identity + signed + signature + b"".join(prekeys)
        if last_resort is not None:
            data += last_resort[0] + last_resort[1]
        data += b"".join(kybers)
        fx["pq_digest"].append({
            "identity": hx(identity), "signed": hx(signed),
            "signature": hx(signature),
            "prekeys": [hx(p) for p in prekeys],
            "last_resort": [hx(last_resort[0]), hx(last_resort[1])]
            if last_resort else None,
            "kybers": [hx(k) for k in kybers],
            "want": hx(hashlib.sha256(data).digest())})
    public = bytes([0x05] * 33)
    valid = field_varint(1, 1) + field_bytes(2, public) \
        + field_bytes(3, bytes([9] * 32))
    records = [
        valid,
        valid[:-1],
        field_bytes(2, public),
        field_bytes(2, b"first") + field_bytes(2, b"second"),
        field_varint(99, 42) + valid,
        field_bytes(99, b"\xaa") + valid,
        field_fixed64(99, bytes(8)) + valid,
        field_fixed32(99, bytes(4)) + valid,
        valid + b"\x0b",
        valid + field_varint(0, 0),
        b"\x12" + varint((1 << 64) - 1) + b"\x00",
        field_varint(2, 5),
        field_bytes(1, b"x"),
        b"",
        field_bytes(3, bytes([9] * 32)),
        valid + b"\x08" + b"\xff" * 10,
        varint((((1 << 32) | 2) << 3) | 2) + b"\x04\xaa\xaa\xaa\xaa",
    ]
    fx["extract_public"] = []
    for record in records:
        want = extract_public(record)
        fx["extract_public"].append(
            {"record": hx(record),
             "want": hx(want) if want is not None else None})
    fx["id_3bytes"] = [{"id": i, "want": hx(i.to_bytes(4, "big")[1:])}
                       for i in (0, 1, 255, 256, 65535, 1 << 23,
                                 (1 << 24) - 1)]
    fx["kyber_node"] = []
    for entry, want_id in [
            (kyber_node(), 7),
            (kyber_node(key_id=(1 << 24) - 2), (1 << 24) - 2),
            (kyber_node(key_id=(1 << 24) - 1), None),
            (kyber_node(public=bytes(1567)), None),
            (kyber_node(signature=bytes(63)), None),
            (node("pqkey", children=[node("id", data=b"\x01\x02"),
                                     node("value", data=bytes(1568)),
                                     node("signature", data=bytes(64))]),
             None),
            (node("pqkey", children=[node("value", data=bytes(1568))]),
             None)]:
        fx["kyber_node"].append({"node": entry, "want_id": want_id})
    fx["fetch_build"] = [
        {"jids": ["123@s.whatsapp.net"], "reason": None, "pq": False,
         "render": '<key><user jid="123@s.whatsapp.net"/></key>'},
        {"jids": ["123@s.whatsapp.net", "124:2@lid"], "reason": "identity",
         "pq": True,
         "render": ('<key pqsupport="true">'
                    '<user jid="123@s.whatsapp.net" reason="identity"/>'
                    '<user jid="124:2@lid" reason="identity"/></key>')},
        {"jids": [], "reason": None, "pq": True,
         "render": '<key pqsupport="true"></key>'}]
    fx["upload_build"] = [{
        "registration": 42, "identity": hx(identity), "signed_id": 9,
        "signed": hx(signed), "signature": hx(signature),
        "prekeys": [[7, hx(bytes([1] * 32))], [8, hx(bytes([2] * 32))]],
        "renders": [
            "<registration>0000002a</registration>",
            "<type>05</type>",
            "<identity>" + identity.hex() + "</identity>",
            ("<list><key><id>000007</id><value>" + bytes([1] * 32).hex()
             + "</value></key><key><id>000008</id><value>"
             + bytes([2] * 32).hex() + "</value></key></list>"),
            ("<skey><id>000009</id><value>" + signed.hex()
             + "</value><signature>" + signature.hex()
             + "</signature></skey>")]}]
    # node_to_pre_key_bundle cases: (jid, node, account, adv, adv_key,
    # expected error code or summary)
    def summary(registration=42, device=0, pre_key_id=None, signed_id=9,
                kyber_id=None, account=None):
        return {"registration": registration, "device": device,
                "pre_key_id": pre_key_id, "signed_id": signed_id,
                "kyber_id": kyber_id,
                "account": hx(account) if account else None}
    companion = "123:2@s.whatsapp.net"
    cases = [
        ("123@s.whatsapp.net", bundle_user("123@s.whatsapp.net"),
         None, None, None, summary()),
        ("123@s.whatsapp.net",
         bundle_user("123@s.whatsapp.net", pre_key=(7, bytes([1] * 32))),
         None, None, None, summary(pre_key_id=7)),
        ("123@s.whatsapp.net",
         bundle_user("123@s.whatsapp.net", keys_wrap=True),
         None, None, None, summary()),
        ("123@s.whatsapp.net",
         bundle_user("123@s.whatsapp.net", kyber=kyber_node()),
         None, None, None, summary(kyber_id=7)),
        ("123@s.whatsapp.net",
         bundle_user("123@s.whatsapp.net", kyber=kyber_node(tag="pq")),
         None, None, None, summary(kyber_id=7)),
        ("123@s.whatsapp.net",
         bundle_user("123@s.whatsapp.net",
                     kyber=kyber_node(public=bytes(10))),
         None, None, None, summary()),
        (companion,
         bundle_user(companion, device_identity=b"cert"),
         identity, "Valid", None, summary(device=2, account=identity)),
        (companion,
         bundle_user(companion, device_identity=b"cert"),
         None, "Valid", identity, summary(device=2, account=identity)),
        (companion,
         bundle_user(companion, device_identity=b"cert"),
         None, "Valid", None, "MissingAccountIdentity"),
        (companion,
         bundle_user(companion, device_identity=b"cert"),
         identity, "Invalid", None, "InvalidDeviceIdentity"),
        (companion,
         bundle_user(companion, device_identity=b"cert"),
         identity, "NoAccountKey", None, "MissingAccountIdentity"),
        (companion, bundle_user(companion),
         identity, "Valid", None, "MissingDeviceIdentity"),
        ("123@s.whatsapp.net",
         node("user", attrs=[["jid", "123@s.whatsapp.net"]],
              children=[node("error", attrs=[["code", "406"]])]),
         None, None, None, "Server"),
        ("123@s.whatsapp.net",
         node("user", children=[node("identity", data=identity)]),
         None, None, None, "ExpectedBytes"),
        ("123@s.whatsapp.net",
         bundle_user("123@s.whatsapp.net", registration=42,
                     extra=[]),
         None, None, None, summary()),
    ]
    # registration length / identity length / skey problems
    bad_reg = bundle_user("123@s.whatsapp.net")
    bad_reg["children"][0] = node("registration", data=b"\x01\x02")
    cases.append(("123@s.whatsapp.net", bad_reg, None, None, None,
                  "InvalidRegistrationLength"))
    bad_identity = bundle_user("123@s.whatsapp.net",
                               identity=bytes([3] * 31))
    cases.append(("123@s.whatsapp.net", bad_identity, None, None, None,
                  "InvalidIdentityLength"))
    no_skey = node("user", children=[
        node("registration", data=(42).to_bytes(4, "big")),
        node("identity", data=identity)])
    cases.append(("123@s.whatsapp.net", no_skey, None, None, None,
                  "MissingSignedPreKey"))
    bad_sig = bundle_user("123@s.whatsapp.net", signature=bytes(63))
    cases.append(("123@s.whatsapp.net", bad_sig, None, None, None,
                  "InvalidSignatureLength"))
    no_sig = bundle_user("123@s.whatsapp.net")
    no_sig["children"][-1]["children"] = \
        no_sig["children"][-1]["children"][:2]
    cases.append(("123@s.whatsapp.net", no_sig, None, None, None,
                  "MissingSignature"))
    hex_id = bundle_user("123@s.whatsapp.net")
    hex_id["children"].insert(2, node("key", children=[
        node("id", data=b" 1a "), node("value", data=bytes([1] * 32))]))
    cases.append(("123@s.whatsapp.net", hex_id, None, None, None,
                  summary(pre_key_id=26)))
    bad_value = bundle_user("123@s.whatsapp.net",
                            pre_key=(7, bytes([1] * 31)))
    cases.append(("123@s.whatsapp.net", bad_value, None, None, None,
                  "InvalidPreKeyLength"))
    fx["bundle_node"] = []
    for jid, entry, account, adv, adv_key, want in cases:
        fx["bundle_node"].append({
            "jid": jid, "node": entry,
            "account": hx(account) if account else None,
            "adv": adv,
            "adv_key": hx(adv_key) if adv_key else None,
            "want": want})
    fx["normalize"] = []
    for user, server, device, want_user, want_device in [
            ("123:2", "Pn", 0, "123", 2),
            ("123:2", "Lid", 0, "123", 2),
            ("123:2", "Group", 0, "123:2", 0),
            ("123:2", "Pn", 5, "123:2", 5),
            ("123:abc", "Pn", 0, "123:abc", 0),
            ("123:65536", "Pn", 0, "123:65536", 0),
            ("123", "Pn", 0, "123", 0),
            ("123:", "Pn", 0, "123:", 0)]:
        fx["normalize"].append({
            "user": user, "server": server, "device": device,
            "want_user": want_user, "want_device": want_device})
    fx["parse_response"] = []
    primary = bundle_user("123@s.whatsapp.net")
    comp = bundle_user(companion, device_identity=b"cert")
    rejected = node("user", attrs=[["jid", "124:2@s.whatsapp.net"]],
                    children=[node("error", attrs=[["code", "406"]])])
    rejected_big = node("user", attrs=[["jid", "125@s.whatsapp.net"]],
                        children=[node("error",
                                       attrs=[["code", "65942"]])])
    rejected_bad = node("user", attrs=[["jid", "126@s.whatsapp.net"]],
                        children=[node("error",
                                       attrs=[["code", "abc"]])])
    scenarios = [
        # (children, verified, adv outcomes, account identities,
        #  want bundles [(jid, registration, account)], want rejected)
        ([primary], [], [], [],
         [("123@s.whatsapp.net", 42, None)], []),
        ([primary, comp], ["123@s.whatsapp.net"],
         [[companion, "Valid"]], [],
         [("123@s.whatsapp.net", 42, None),
          (companion, 42, hx(identity))], []),
        ([primary, comp], [],
         [[companion, "Valid"]], [],
         [("123@s.whatsapp.net", 42, None)], []),
        ([comp], [], [[companion, "Valid"]],
         [[companion, hx(identity)]],
         [(companion, 42, hx(identity))], []),
        ([primary, rejected], [], [], [],
         [("123@s.whatsapp.net", 42, None)],
         [("124:2@s.whatsapp.net", 406)]),
        ([rejected_big, rejected_bad], [], [], [], [], []),
        ([node("group", attrs=[["jid", "1@g.us"]]), primary],
         [], [], [], [("123@s.whatsapp.net", 42, None)], []),
        ([node("user", children=[]), primary], [], [], [],
         [("123@s.whatsapp.net", 42, None)], []),
        ([primary, bundle_user("123@s.whatsapp.net", registration=43)],
         [], [], [], [("123@s.whatsapp.net", 43, None)], []),
    ]
    for children, verified, advs, accounts, bundles, rej in scenarios:
        fx["parse_response"].append({
            "response": node("iq", children=[
                node("list", children=children)]),
            "verified": verified, "adv": advs, "accounts": accounts,
            "adv_keys": [],
            "bundles": [{"jid": j, "registration": r, "account": a}
                        for j, r, a in bundles],
            "rejected": [{"jid": j, "code": c} for j, c in rej]})
    fx["parse_no_list"] = {"response": node("iq", children=[]),
                           "error": "MissingPreKeyList"}
    return fx


# --- cipher operations ------------------------------------------------

def cipher_fixture():
    fx = {}
    fx["constants"] = {
        "senderkey_version": 3, "ciphertext_version": 3,
        "reservation_batch": 64, "max_forward_jumps": 2000,
        "max_reservation_fast_forward": 2000,
        "reporting_version": 2, "secret_size": 32, "key_size": 32,
        "token_size": 16, "recursion_limit": 100,
        "inline_capacity": 128, "pad_max": 16,
        "kyber_public_size": 1568}
    fx["error_messages"] = [
        {"variant": "InvalidArgument", "args": ["x"],
         "message": "invalid argument"},
        {"variant": "InvalidState", "args": ["decrypt", "consumed"],
         "message": "invalid state in decrypt"},
        {"variant": "BackendError", "args": ["store", "io"],
         "message": "backend error in store"},
        {"variant": "InvalidProtobufEncoding", "args": [],
         "message": "invalid protobuf encoding"},
        {"variant": "InvalidSessionStructure", "args": ["bad"],
         "message": "invalid persisted session"},
        {"variant": "InvalidPreKeyId", "args": [],
         "message": "unknown prekey"},
        {"variant": "InvalidSignedPreKeyId", "args": [],
         "message": "unknown signed prekey"},
        {"variant": "InvalidKyberPreKeyId", "args": [],
         "message": "unknown kyber prekey"},
        {"variant": "SessionNotFound", "args": ["123.0"],
         "message": "no session for 123.0"},
        {"variant": "UntrustedIdentity", "args": ["123.0"],
         "message": "untrusted identity 123.0"},
        {"variant": "BadMac", "args": ["Whisper"],
         "message": "authentication failed for Whisper"},
        {"variant": "InvalidMessage", "args": ["PreKey", "bad padding"],
         "message": "invalid PreKey: bad padding"},
        {"variant": "DuplicatedMessage", "args": [2, 7],
         "message": "duplicate message, chain 2, counter 7"},
        {"variant": "NoSenderKeyState", "args": ["g"],
         "message": "sender key state missing"},
        {"variant": "InvalidSenderKeySession", "args": [],
         "message": "invalid sender key session"},
        {"variant": "SignatureValidationFailed", "args": [],
         "message": "invalid signature"},
        {"variant": "KeyAgreementFailed", "args": ["bad input"],
         "message": "key agreement failed: bad input"},
        {"variant": "CiphertextMessageTooShort", "args": [3],
         "message": "ciphertext too short: 3"},
        {"variant": "LegacyCiphertextVersion", "args": [2],
         "message": "legacy ciphertext version 2"},
        {"variant": "UnrecognizedCiphertextVersion", "args": [5],
         "message": "unrecognized ciphertext version 5"},
        {"variant": "UnrecognizedMessageVersion", "args": [5],
         "message": "unrecognized message version 5"},
        {"variant": "Curve", "args": ["invalid Curve25519 key encoding"],
         "message": "invalid Curve25519 key encoding"},
        {"variant": "Crypto", "args": ["cryptographic backend failed"],
         "message": "cryptographic backend failed"},
        {"variant": "FfiBindingError", "args": ["x"],
         "message": "ffi callback error"},
        {"variant": "InvalidSealedSenderMessage", "args": ["x"],
         "message": "invalid sealed sender message"},
        {"variant": "ApplicationCallbackError", "args": ["save", "io"],
         "message": "callback save failed"},
    ]
    fx["corruption"] = [
        {"reason": "bad record", "want": True},
        {"reason": "receiver chain is closed", "want": False}]
    engine_messages = {
        "Encoding": "invalid encoding: truncated",
        "Version": "unsupported protocol version",
        "Crypto": "cryptographic operation failed",
        "Authentication": "authentication failed",
        "InvalidCiphertext": "invalid ciphertext framing or padding",
        "Duplicate": "message key already consumed or unavailable",
        "ClosedChain": "receiver chain is closed",
        "FutureMessage": "message counter exceeds the permitted future gap",
        "CounterExhausted": "counter exhausted",
        "MissingKey": "required session or key is missing",
        "IdentityChanged": "identity key changed",
        "ReservationRequired": "durable counter reservation is required",
        "NonCanonicalBaseKey":
            "prekey message base key is not a canonical curve25519 point",
    }
    fx["engine_messages"] = [
        {"kind": kind, "detail": "truncated" if kind == "Encoding" else None,
         "message": message}
        for kind, message in engine_messages.items()]
    mapped = {
        "Authentication": "BadMac",
        "Duplicate": "DuplicatedMessage",
        "ClosedChain": "InvalidSessionStructure",
        "FutureMessage": "InvalidMessage",
        "InvalidCiphertext": "InvalidMessage",
        "Crypto": "Crypto",
        "Encoding": "InvalidProtobufEncoding",
        "Version": "UnrecognizedMessageVersion",
        "NonCanonicalBaseKey": "InvalidMessage",
        "MissingKey": "Engine",
        "CounterExhausted": "Engine",
        "IdentityChanged": "Engine",
        "ReservationRequired": "Engine",
    }
    fx["message_error"] = [
        {"kind": kind, "detail": "x" if kind == "Encoding" else None,
         "want": want} for kind, want in mapped.items()]
    fx["validate_version"] = []
    for data, group, trailer, want in [
            (bytes([0x33]) + bytes(20), False, 8, "ok"),
            (bytes([0x43]) + bytes(20), False, 8, "ok"),
            (bytes([0x43]) + bytes(20), True, 8,
             "UnrecognizedMessageVersion"),
            (bytes([0x53]) + bytes(20), False, 8,
             "UnrecognizedCiphertextVersion"),
            (bytes([0x23]) + bytes(20), False, 8,
             "LegacyCiphertextVersion"),
            (b"", False, 0, "CiphertextMessageTooShort"),
            (bytes([0x33]) + bytes(7), False, 8,
             "CiphertextMessageTooShort"),
            (bytes([0x33]) + bytes(9), False, 8, "ok"),
            (bytes([0x33]) + bytes(63), True, 64,
             "CiphertextMessageTooShort"),
            (bytes([0x33]) + bytes(65), True, 64, "ok")]:
        fx["validate_version"].append(
            {"data": hx(data), "group": group, "trailer": trailer,
             "want": want})
    fx["serialized_sender"] = []
    for data, decode_error, want in [
            (bytes([0x33]) + bytes(80), None, "SenderKey"),
            (bytes([0x33]) + bytes(80), "Authentication", "BadMac"),
            (bytes([0x33]) + bytes(10), None,
             "CiphertextMessageTooShort"),
            (bytes([0x43]) + bytes(80), None,
             "UnrecognizedMessageVersion")]:
        fx["serialized_sender"].append(
            {"data": hx(data), "decode_error": decode_error, "want": want})
    fx["serialized_pairwise"] = []
    inner = bytes([0x33]) + bytes(20)
    outer = bytes([0x33]) + b"\x0a\x02hi" + inner
    for data, prekey, start, outer_err, inner_err, want in [
            (inner, False, 0, None, None, "Whisper"),
            (outer, True, len(outer) - len(inner), None, None, "PreKey"),
            (outer, True, len(outer) - len(inner), "Encoding", None,
             "InvalidProtobufEncoding"),
            (inner, False, 0, None, "Duplicate", "DuplicatedMessage"),
            (bytes([0x23]) + bytes(20), False, 0, None, None,
             "LegacyCiphertextVersion"),
            (outer, True, len(outer), None, None,
             "CiphertextMessageTooShort")]:
        fx["serialized_pairwise"].append({
            "data": hx(data), "prekey": prekey, "inner_start": start,
            "outer_error": outer_err, "inner_error": inner_err,
            "want": want})
    fx["classify"] = [
        {"kind": "Whisper", "pq": False, "enc_type": "msg",
         "is_prekey": False},
        {"kind": "PreKey", "pq": True, "enc_type": "pkmsg",
         "is_prekey": True},
        {"kind": "SenderKey", "pq": False, "enc_type": None,
         "is_prekey": None},
        {"kind": "Plaintext", "pq": False, "enc_type": None,
         "is_prekey": None}]
    fx["process_bundle"] = []
    for pq, trusted, sig_len, kyber, tracker, engine, want in [
            ("No", True, 64, False, False, None,
             {"version": 3, "publication": False}),
            ("No", True, 64, True, True, None,
             {"version": 4, "publication": True}),
            ("Yes", True, 64, False, False, None, "InvalidArgument"),
            ("No", False, 64, False, False, None, "UntrustedIdentity"),
            ("No", True, 63, False, False, None,
             "SignatureValidationFailed"),
            ("No", True, 64, False, False, "Authentication",
             "SignatureValidationFailed"),
            ("No", True, 64, False, False, "Crypto", "Engine"),
            ("No", True, 64, True, False, None, "InvalidState")]:
        fx["process_bundle"].append({
            "pq": pq, "trusted": trusted, "signature_len": sig_len,
            "has_kyber": kyber, "tracker": tracker,
            "engine_error": engine, "want": want})
    fx["encrypt_plan"] = []
    for session, remote, trusted, guard, index, reserved, pending, \
            engine, want in [
            (True, True, True, None, 3, 10, False, None,
             {"prekey": False, "reserved": 10}),
            (True, True, True, None, 10, 10, True, None,
             {"prekey": True, "reserved": 10}),
            (True, True, True, None, 11, 10, False, None,
             {"prekey": False, "reserved": 11}),
            (False, True, True, None, 0, 0, False, None,
             "SessionNotFound"),
            (True, False, True, None, 0, 0, False, None,
             "SessionNotFound"),
            (True, True, False, None, 0, 0, False, None,
             "UntrustedIdentity"),
            (True, True, True, "InvalidState", 0, 0, False, None,
             "InvalidState"),
            (True, True, True, None, 0, 0, False, "Crypto", "Engine")]:
        fx["encrypt_plan"].append({
            "has_session": session, "has_remote": remote,
            "trusted": trusted, "guard": guard, "index": index,
            "reserved": reserved, "pending": pending,
            "engine_error": engine, "want": want})
    fx["dispatch"] = [
        {"kind": "Whisper", "pq": "No", "want": "signal"},
        {"kind": "PreKey", "pq": "No", "want": "prekey"},
        {"kind": "SenderKey", "pq": "No", "want": "InvalidArgument"},
        {"kind": "Whisper", "pq": "Yes", "want": "InvalidArgument"},
        {"kind": "Plaintext", "pq": "No", "want": "plaintext"}]
    fx["signal_decrypt"] = []
    for session, previous, current, archive, stored, pending, matches, \
            want in [
            (True, 0, None, None, "NewOrUnchanged", None, False,
             {"source": "current", "change": "NewOrUnchanged"}),
            (True, 1, "Authentication", None, "NewOrUnchanged", None,
             False, {"source": "archived", "change": "NewOrUnchanged"}),
            (True, 1, "Authentication", "Duplicate", "NewOrUnchanged",
             None, False, "DuplicatedMessage"),
            (True, 0, "Authentication", None, "NewOrUnchanged", None,
             False, "BadMac"),
            (False, 0, None, None, "NewOrUnchanged", None, False,
             "SessionNotFound"),
            (False, 2, "MissingKey", None, "ReplacedExisting", None,
             False, {"source": "archived", "change": "NewOrUnchanged"}),
            (True, 0, None, None, "NewOrUnchanged", "ReplacedExisting",
             True, {"source": "current", "change": "ReplacedExisting"}),
            (True, 0, None, None, "NewOrUnchanged", "ReplacedExisting",
             False, {"source": "current", "change": "NewOrUnchanged"}),
            (True, 0, None, None, "ReplacedExisting", "ReplacedExisting",
             True, {"source": "current", "change": "NewOrUnchanged"})]:
        fx["signal_decrypt"].append({
            "has_session": session, "previous": previous,
            "current_error": current, "archive_error": archive,
            "stored": stored, "pending": pending, "matches": matches,
            "want": want})
    fx["prekey_decrypt"] = []
    for existing, pre_key, kyber, store, matches_id, last_resort, \
            atomic, tracker, differs, engine, stored, pending, \
            pending_matches, want in [
            (True, 7, 9, True, True, False, True, True, False, None,
             "NewOrUnchanged", None, False,
             {"archive": False, "consumed": None, "used_kyber": None,
              "consumed_kyber": None, "change": "NewOrUnchanged"}),
            (False, 7, None, True, True, False, True, False, False, None,
             "ReplacedExisting", None, False,
             {"archive": False, "consumed": 7, "used_kyber": None,
              "consumed_kyber": None, "change": "ReplacedExisting"}),
            (False, None, 9, True, True, False, True, True, True, None,
             "NewOrUnchanged", None, False,
             {"archive": True, "consumed": None, "used_kyber": 9,
              "consumed_kyber": 9, "change": "NewOrUnchanged"}),
            (False, None, 9, True, True, True, False, True, False, None,
             "NewOrUnchanged", None, False,
             {"archive": False, "consumed": None, "used_kyber": 9,
              "consumed_kyber": None, "change": "NewOrUnchanged"}),
            (False, None, 9, True, True, False, False, True, False, None,
             "NewOrUnchanged", None, False, "InvalidState"),
            (False, None, 9, False, True, False, True, True, False, None,
             "NewOrUnchanged", None, False, "InvalidKyberPreKeyId"),
            (False, None, 9, True, False, False, True, True, False, None,
             "NewOrUnchanged", None, False, "InvalidKyberPreKeyId"),
            (False, None, 9, True, True, False, True, False, False, None,
             "NewOrUnchanged", None, False, "InvalidState"),
            (False, 7, None, True, True, False, True, False, False,
             "Authentication", "NewOrUnchanged", None, False, "BadMac"),
            (True, 7, 9, True, True, False, True, True, False, None,
             "ReplacedExisting", None, False,
             {"archive": False, "consumed": None, "used_kyber": None,
              "consumed_kyber": None, "change": "NewOrUnchanged"}),
            (True, 7, 9, True, True, False, True, True, False, None,
             "NewOrUnchanged", "ReplacedExisting", True,
             {"archive": False, "consumed": None, "used_kyber": None,
              "consumed_kyber": None, "change": "ReplacedExisting"})]:
        fx["prekey_decrypt"].append({
            "existing": existing, "pre_key_id": pre_key,
            "kyber_id": kyber, "store": store, "id_matches": matches_id,
            "last_resort": last_resort, "atomic": atomic,
            "tracker": tracker, "differs": differs,
            "engine_error": engine, "stored": stored,
            "pending": pending, "pending_matches": pending_matches,
            "want": want})
    fx["distribution"] = []
    for record, expected, sending, gated, engine, want in [
            (None, None, False, False, None,
             {"store": True, "warm": True, "mark": True}),
            ([5, "aa"], None, True, False, None,
             {"store": False, "warm": False, "mark": False}),
            ([5, "aa"], None, True, True, None,
             {"store": True, "warm": True, "mark": False}),
            ([5, "aa"], [5, "aa"], True, False, None,
             {"store": False, "warm": False, "mark": False}),
            ([5, "aa"], [6, "aa"], True, False, None,
             "NoSenderKeyState"),
            (None, [5, "aa"], False, False, None, "NoSenderKeyState"),
            (None, None, False, False, "Crypto", "Engine")]:
        fx["distribution"].append({
            "record": record, "expected": expected,
            "already_sending": sending, "wire_gated": gated,
            "engine_error": engine, "want": want})
    fx["group_encrypt"] = []
    for record, identity, expected, state, iteration, waived, ceiling, \
            engine, want in [
            (True, None, None, True, 0, False, None, None,
             {"ceiling": 64, "gated": True}),
            (True, None, None, True, 10, False, 64, None,
             {"ceiling": 64, "gated": False}),
            (True, None, None, True, 64, False, 64, None,
             {"ceiling": 128, "gated": True}),
            (True, None, None, True, 10, True, None, None,
             {"ceiling": None, "gated": False}),
            (False, None, None, True, 0, False, None, None,
             "NoSenderKeyState"),
            (True, [5, "aa"], [6, "aa"], True, 0, False, None, None,
             "NoSenderKeyState"),
            (True, None, None, False, 0, False, None, None,
             "InvalidSenderKeySession"),
            (True, None, None, True, (1 << 64) - 10, False, None, None,
             "Engine"),
            (True, None, None, True, 0, False, None, "Crypto",
             "Engine")]:
        fx["group_encrypt"].append({
            "has_record": record, "identity": identity,
            "expected": expected, "has_state": state,
            "iteration": iteration, "waived": waived,
            "ceiling": ceiling, "engine_error": engine, "want": want})
    fx["group_decrypt"] = []
    for record, chains, chain_id, engine, want in [
            (True, [5, 6], 6, None, {"index": 1}),
            (True, [5, 6], 5, None, {"index": 0}),
            (True, [5], 9, None, "NoSenderKeyState"),
            (False, [5], 5, None, "NoSenderKeyState"),
            (True, [5], 5, "Authentication",
             "SignatureValidationFailed"),
            (True, [5], 5, "MissingKey", "NoSenderKeyState"),
            (True, [5], 5, "Duplicate", "DuplicatedMessage")]:
        fx["group_decrypt"].append({
            "has_record": record, "chains": chains, "chain_id": chain_id,
            "engine_error": engine, "want": want})
    return fx


def fixture():
    return {
        "constants": cipher_fixture()["constants"],
        "padding": padding_fixture(),
        "reporting": reporting_fixture(),
        "prekey": prekey_fixture(),
        "cipher": cipher_fixture(),
    }


def build_checks(fx):
    checks = []

    def add(kind, case, desc):
        checks.append({"kind": kind, "case": case, "desc": desc})

    def add_all(kind, cases, desc):
        for i in range(len(cases)):
            add(kind, i, desc)

    add("10h.constants", None, "cipher reporting padding constants")
    pad = fx["padding"]
    add_all("10h.pad_len", pad["pad_len"], "pad length from random byte")
    add_all("10h.pad_message", pad["pad_message"], "pad message v2")
    add_all("10h.unpad", pad["unpad"], "unpad message versions and errors")
    add_all("10h.mci", pad["mci"], "message context info bytes")
    add_all("10h.splice", pad["splice"], "context splice")
    add_all("10h.skdm", pad["skdm"], "sender key distribution wrapper")
    add_all("10h.dm", pad["dm"], "dm plaintext pair")
    add_all("10h.own_wire", pad["own_wire"], "own device wire bytes")
    add("invariant.10h.pad_roundtrip", None, "pad unpad roundtrip")
    rep = fx["reporting"]
    add("10h.whitelist", None, "reporting field whitelist")
    add_all("10h.reporting_info", rep["info"], "reporting hkdf info")
    add_all("10h.reporting_derive", rep["derive"], "reporting key derive")
    add_all("10h.reporting_derive_err", rep["derive_err"],
            "reporting secret length")
    add_all("10h.reporting_extract", rep["extract"],
            "reporting content extraction")
    add_all("10h.should_include", rep["should_include"],
            "reporting inclusion rule")
    add_all("10h.reporting_calculate", rep["calculate"],
            "reporting token calculate")
    add_all("10h.reporting_generate", rep["generate"],
            "reporting token generate")
    add_all("10h.reporting_node", rep["node"], "reporting node and context")
    add_all("10h.secret_extract", rep["secret_extract"],
            "message secret extraction")
    add("invariant.10h.reporting_roundtrip", None,
        "reporting generate secret roundtrip")
    pre = fx["prekey"]
    add_all("10h.bundle_new", pre["bundle_new"], "bundle signature length")
    add_all("10h.bundle_kyber", pre["bundle_kyber"], "bundle kyber attach")
    add_all("10h.digest", pre["digest"], "key bundle digest")
    add_all("10h.pq_digest", pre["pq_digest"], "pq key bundle digest")
    add_all("10h.extract_public", pre["extract_public"],
            "prekey record public key extraction")
    add_all("10h.id_3bytes", pre["id_3bytes"], "prekey id three bytes")
    add_all("10h.kyber_node", pre["kyber_node"], "kyber node parse")
    add_all("10h.fetch_build", pre["fetch_build"], "fetch prekeys request")
    add_all("10h.upload_build", pre["upload_build"],
            "upload prekeys request")
    add_all("10h.bundle_node", pre["bundle_node"], "bundle node parse")
    add_all("10h.normalize", pre["normalize"], "prekey jid normalization")
    add_all("10h.parse_response", pre["parse_response"],
            "prekey fetch response parse")
    add("10h.parse_no_list", None, "prekey response missing list")
    cip = fx["cipher"]
    add_all("10h.error_message", cip["error_messages"],
            "signal protocol error message")
    add_all("10h.corruption", cip["corruption"],
            "stored session corruption")
    add_all("10h.engine_message", cip["engine_messages"],
            "engine error message")
    add_all("10h.message_error", cip["message_error"],
            "engine to protocol error mapping")
    add_all("10h.validate_version", cip["validate_version"],
            "ciphertext version validation")
    add_all("10h.serialized_sender", cip["serialized_sender"],
            "serialized sender key ciphertext")
    add_all("10h.serialized_pairwise", cip["serialized_pairwise"],
            "serialized pairwise ciphertext")
    add_all("10h.classify", cip["classify"], "encrypt one classification")
    add("10h.identity_change", None, "identity change model")
    add_all("10h.process_bundle", cip["process_bundle"],
            "process prekey bundle plan")
    add_all("10h.encrypt_plan", cip["encrypt_plan"],
            "pairwise encrypt plan")
    add_all("10h.dispatch", cip["dispatch"], "decrypt dispatch")
    add("10h.owned", None, "owned ciphertext consumption")
    add_all("10h.signal_decrypt", cip["signal_decrypt"],
            "signal decrypt plan")
    add_all("10h.prekey_decrypt", cip["prekey_decrypt"],
            "prekey decrypt plan")
    add_all("10h.distribution", cip["distribution"],
            "sender key distribution plan")
    add_all("10h.group_encrypt", cip["group_encrypt"],
            "group encrypt plan")
    add_all("10h.group_decrypt", cip["group_decrypt"],
            "group decrypt plan")
    add("10h.cipher_effect", None, "signal cipher memory layer")
    return checks


def main() -> int:
    fx = fixture()
    write_json(CONTRACT / "fixtures" / "cipher_prekey_reporting.json", fx)
    data = json.loads((CONTRACT / "checks.json").read_text())
    base = [c for c in data["checks"]
            if not c["kind"].startswith(("10h.", "invariant.10h."))]
    new = build_checks(fx)
    checks = base + new
    for i, c in enumerate(checks):
        c["id"] = f"P10-{i + 1:03d}"
    slice_name = data.get("slice", "10a+10b+10c+10d")
    if "10h" not in slice_name:
        slice_name = slice_name + "+10h"
    write_json(CONTRACT / "checks.json",
               {"parcel": "parcel10", "slice": slice_name,
                "oracle_pin": ORACLE_PIN, "blood": "0.0.22",
                "count": len(checks), "checks": checks})
    lines = [f"# Parcel 10 slices {slice_name} sealed checks", "",
             f"{len(checks)} checks. Oracle pin `{ORACLE_PIN}`.", ""]
    lines += [f"- {c['id']} {c['kind']} {c['case']}: {c['desc']}"
              for c in checks]
    (CONTRACT / "checks.md").write_text("\n".join(lines) + "\n",
                                        encoding="utf-8")
    entries = []
    for path in sorted(CONTRACT.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(CONTRACT)
        if any(part in SKIP_DIRS for part in rel.parts):
            continue
        if rel.as_posix() in ("MANIFEST.json", "MANIFEST.sha256"):
            continue
        entries.append({"path": rel.as_posix(),
                        "bytes": path.stat().st_size,
                        "sha256": hashlib.sha256(
                            path.read_bytes()).hexdigest()})
    manifest = {"parcel": "parcel10", "slice": slice_name,
                "blood": "0.0.22", "oracle_pin": ORACLE_PIN,
                "checks": ["checks/run_checks.py"],
                "file_count": len(entries), "files": entries}
    write_json(CONTRACT / "MANIFEST.json", manifest)
    sha_lines = [f"{e['sha256']}  {e['path']}" for e in entries]
    sha_lines.append(
        f"{hashlib.sha256((CONTRACT / 'MANIFEST.json').read_bytes()).hexdigest()}"
        "  MANIFEST.json")
    (CONTRACT / "MANIFEST.sha256").write_text(
        "\n".join(sorted(sha_lines,
                         key=lambda line: line.split("  ", 1)[1])) + "\n",
        encoding="utf-8")
    print(f"sealed parcel10 slices {slice_name}: {len(checks)} checks "
          f"({len(new)} in 10h), {len(entries)} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
