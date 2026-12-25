#!/usr/bin/env python3
"""Append sealed parcel 10 slice 10i fixtures and checks, then reseal.

Provenance: rules transcribed from the whatsapp-rust oracle at
162a04aa152007cdb9f7fe817dfd8aa6381cc9d2 (wacore/src/adv.rs,
mobile/primary/{identity,pair_code,exchange}.rs,
mobile/registration_wire/envelope.rs, pair_code.rs utilities,
messages.rs plaintext decode, usync.rs, client/context.rs resolver,
src/client/device_registry.rs pure decisions, and the Message and
ADV schemas in waproto/src/whatsapp.proto). The oracle was read,
not executed. Expected values are computed here from those rules,
independently of the candidate: X25519 and XEdDSA are implemented
from RFC 7748 and the XEdDSA specification, AES reuses the slice
10g fixture implementation, and GCM/HKDF/PBKDF2 are computed from
hashlib primitives. Run after seal.py, seal10b.py, seal_10e.py,
seal_10f.py and seal_10g.py; idempotent (10i checks are stripped
and re-added).
"""

from __future__ import annotations

import base64
import hashlib
import hmac as hmac_mod
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONTRACT = HERE.parent
SKIP_DIRS = {"target", ".oracle-target", "__pycache__", ".blood", ".git"}
ORACLE_PIN = "162a04aa152007cdb9f7fe817dfd8aa6381cc9d2"

sys.path.insert(0, str(HERE))
from seal_10g import aes_block  # noqa: E402


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n",
                    encoding="utf-8")


def pattern(n, seed=0):
    return bytes((i * 7 + seed) % 256 for i in range(n))


def fill(byte, n=32):
    return bytes([byte]) * n


# --- X25519 (RFC 7748) and XEdDSA, fixture generation only ---

P_FIELD = 2 ** 255 - 19
L_ORDER = 2 ** 252 + 27742317777372353535851937790883648493
D_ED = (-121665 * pow(121666, P_FIELD - 2, P_FIELD)) % P_FIELD
I_ED = pow(2, (P_FIELD - 1) // 4, P_FIELD)


def clamp(secret: bytes) -> bytes:
    out = bytearray(secret)
    out[0] &= 248
    out[31] = (out[31] & 127) | 64
    return bytes(out)


def x25519(secret: bytes, u_bytes: bytes) -> bytes:
    scalar = int.from_bytes(clamp(secret), "little")
    u = int.from_bytes(u_bytes, "little") & (2 ** 255 - 1)
    x1, x2, z2, x3, z3, swap = u, 1, 0, u, 1, 0
    a24 = 121665
    for t in range(254, -1, -1):
        bit = (scalar >> t) & 1
        swap ^= bit
        if swap:
            x2, x3 = x3, x2
            z2, z3 = z3, z2
        swap = bit
        a = (x2 + z2) % P_FIELD
        aa = a * a % P_FIELD
        b = (x2 - z2) % P_FIELD
        bb = b * b % P_FIELD
        e = (aa - bb) % P_FIELD
        c = (x3 + z3) % P_FIELD
        d = (x3 - z3) % P_FIELD
        da = d * a % P_FIELD
        cb = c * b % P_FIELD
        x3 = (da + cb) ** 2 % P_FIELD
        z3 = x1 * (da - cb) ** 2 % P_FIELD
        x2 = aa * bb % P_FIELD
        z2 = e * (aa + a24 * e) % P_FIELD
    if swap:
        x2, x3 = x3, x2
        z2, z3 = z3, z2
    result = x2 * pow(z2, P_FIELD - 2, P_FIELD) % P_FIELD
    return result.to_bytes(32, "little")


def x25519_public(secret: bytes) -> bytes:
    return x25519(secret, (9).to_bytes(32, "little"))


def ed_add(p, q):
    x1, y1 = p
    x2, y2 = q
    t = D_ED * x1 * x2 * y1 * y2 % P_FIELD
    x = (x1 * y2 + x2 * y1) * pow(1 + t, P_FIELD - 2, P_FIELD) % P_FIELD
    y = (y1 * y2 + x1 * x2) * pow(1 - t, P_FIELD - 2, P_FIELD) % P_FIELD
    return x, y


def ed_mul(point, scalar):
    result = (0, 1)
    addend = point
    while scalar:
        if scalar & 1:
            result = ed_add(result, addend)
        addend = ed_add(addend, addend)
        scalar >>= 1
    return result


def ed_base():
    y = 4 * pow(5, P_FIELD - 2, P_FIELD) % P_FIELD
    x = pow((y * y - 1) * pow(D_ED * y * y + 1, P_FIELD - 2, P_FIELD)
            % P_FIELD, (P_FIELD + 3) // 8, P_FIELD)
    if (D_ED * x * x * y * y + x * x - y * y + 1) % P_FIELD != 0:
        x = x * I_ED % P_FIELD
    if x & 1:
        x = P_FIELD - x
    return x, y


def ed_encode(point) -> bytes:
    x, y = point
    out = bytearray(y.to_bytes(32, "little"))
    if x & 1:
        out[31] |= 128
    return bytes(out)


def xeddsa_sign(secret: bytes, message: bytes,
                randomness: bytes) -> bytes:
    reduced = int.from_bytes(clamp(secret), "little") % L_ORDER
    public = bytearray(ed_encode(ed_mul(ed_base(), reduced)))
    sign = public[31] >> 7
    scalar = (-reduced) % L_ORDER if sign else reduced
    public[31] &= 127
    domain = bytes([254]) + bytes([255]) * 31
    nonce = int.from_bytes(hashlib.sha512(
        domain + scalar.to_bytes(32, "little") + message
        + randomness).digest(), "little") % L_ORDER
    r_enc = ed_encode(ed_mul(ed_base(), nonce))
    challenge = int.from_bytes(hashlib.sha512(
        r_enc + bytes(public) + message).digest(),
        "little") % L_ORDER
    s = (nonce + challenge * scalar) % L_ORDER
    return r_enc + s.to_bytes(32, "little")


def key_pair(seed_byte):
    secret = clamp(fill(seed_byte))
    return secret, x25519_public(secret)


# --- AES-256-GCM and CTR over the slice 10g AES block ---

def _ghash(h, data):
    def mul(x, y):
        z, v = 0, y
        for i in range(128):
            if (x >> (127 - i)) & 1:
                z ^= v
            if v & 1:
                v = (v >> 1) ^ (0xE1000000000000000000000000000000)
            else:
                v >>= 1
        return z
    h_int = int.from_bytes(h, "big")
    y = 0
    for off in range(0, len(data), 16):
        block = data[off:off + 16].ljust(16, b"\0")
        y = mul(y ^ int.from_bytes(block, "big"), h_int)
    return y


def aes_gcm_seal(key, nonce, aad, plaintext):
    h = aes_block(key, bytes(16))
    j0 = nonce + (1).to_bytes(4, "big")
    ciphertext = aes_ctr(key, nonce + (2).to_bytes(4, "big"),
                         plaintext)
    lengths = (len(aad) * 8).to_bytes(8, "big") \
        + (len(ciphertext) * 8).to_bytes(8, "big")
    s = _ghash(h, aad.ljust((len(aad) + 15) // 16 * 16, b"\0")
               + ciphertext.ljust(
                   (len(ciphertext) + 15) // 16 * 16, b"\0")
               + lengths)
    tag = bytes(a ^ b for a, b in zip(
        s.to_bytes(16, "big"), aes_block(key, j0)))
    return ciphertext + tag


def aes_ctr(key, iv, data):
    out, counter = b"", int.from_bytes(iv, "big")
    for off in range(0, len(data), 16):
        stream = aes_block(key, counter.to_bytes(16, "big"))
        chunk = data[off:off + 16]
        out += bytes(a ^ b for a, b in zip(chunk, stream))
        counter = (counter + 1) % (1 << 128)
    return out


def hkdf(ikm, salt, info, length=32):
    if salt is None:
        salt = bytes(32)
    prk = hmac_mod.new(salt, ikm, hashlib.sha256).digest()
    out, prev, counter = b"", b"", 1
    while len(out) < length:
        prev = hmac_mod.new(prk, prev + info + bytes([counter]),
                            hashlib.sha256).digest()
        out += prev
        counter += 1
    return out[:length]


def hmac_sha256(key, *parts):
    mac = hmac_mod.new(key, digestmod=hashlib.sha256)
    for part in parts:
        mac.update(part)
    return mac.digest()


# --- protobuf encoding helpers ---

def varint(value):
    out = b""
    while True:
        byte = value & 127
        value >>= 7
        if not value:
            return out + bytes([byte])
        out += bytes([byte | 128])


def field_bytes(num, data):
    return varint((num << 3) | 2) + varint(len(data)) + data


def field_varint(num, value):
    return varint(num << 3) + varint(value)


def field_str(num, text):
    return field_bytes(num, text.encode())


# --- ADV construction, mirroring the oracle identity builder ---

def adv_details(raw_id=3, timestamp=100, key_index=1, account_type=None,
                device_type=None):
    out = field_varint(1, raw_id) + field_varint(2, timestamp) \
        + field_varint(3, key_index)
    if account_type is not None:
        out += field_varint(4, account_type)
    if device_type is not None:
        out += field_varint(5, device_type)
    return out


def adv_key_index_details(raw_id=3, timestamp=100, current=1,
                          valid=(0, 1), account_type=None):
    packed = b"".join(varint(v) for v in valid)
    out = field_varint(1, raw_id) + field_varint(2, timestamp) \
        + field_varint(3, current) + field_bytes(4, packed)
    if account_type is not None:
        out += field_varint(5, account_type)
    return out


def signed_key_index_list(primary_secret, randomness, **kw):
    details = adv_key_index_details(**kw)
    signature = xeddsa_sign(primary_secret, bytes([6, 2]) + details,
                            randomness)
    return field_bytes(1, details) + field_bytes(2, signature)


def signed_companion(primary, companion_public, adv_secret,
                     randomness, key_index_randomness, explicit=False,
                     raw_id=3, timestamp=100, key_index=1,
                     valid=(0, 1)):
    primary_secret, primary_public = primary
    enc = 0 if explicit else None
    details = adv_details(raw_id, timestamp, key_index, enc, enc)
    prefix = bytes([6, 5]) if enc == 1 else bytes([6, 0])
    signature = xeddsa_sign(primary_secret,
                            prefix + details + companion_public,
                            randomness)
    signed = field_bytes(1, details) \
        + field_bytes(2, primary_public) \
        + field_bytes(3, signature)
    wrapped = field_bytes(1, signed) + field_bytes(
        2, hmac_sha256(adv_secret, signed))
    if explicit:
        wrapped += field_varint(3, 0)
    return {
        "device_identity": wrapped,
        "key_index_list": signed_key_index_list(
            primary_secret, key_index_randomness, raw_id=raw_id,
            timestamp=timestamp, current=key_index, valid=valid,
            account_type=enc),
        "details": details,
        "signed": signed,
    }


def companion_proof(issued_signed, details, companion,
                    primary_public, randomness, hosted=False,
                    device_type=None):
    companion_secret, companion_public = companion
    prefix = bytes([6, 6]) if hosted else bytes([6, 1])
    message = prefix + details + companion_public + primary_public
    signature = xeddsa_sign(companion_secret, message, randomness)
    return issued_signed + field_bytes(4, signature)


def jid(user, server="Pn", device=0, agent=0, integrator=0):
    return {"user": user, "server": server, "device": device,
            "agent": agent, "integrator": integrator}


def fixture():
    fx = {}
    fx["constants"] = {
        "public_len": 32, "serialized_len": 33, "key_type": 5,
        "max_field": 536870911, "depth": 100,
        "pbkdf2_iterations": 131072, "salt_size": 32, "iv_size": 16,
        "wrapped_ephemeral": 80, "wrapped_bundle": 156,
        "proof_max": 16384, "form_limit": 131072,
        "signed_marker": ":signed-bound-v1",
    }
    # Curve keys and XEdDSA.
    fx["public_from_secret"] = []
    for seed in (1, 7, 21, 99, 200, 255):
        secret, public = key_pair(seed)
        fx["public_from_secret"].append(
            {"secret": secret.hex(), "public": public.hex()})
    # Unclamped secret: public derivation clamps inside.
    raw = pattern(32, 5)
    fx["public_from_secret"].append(
        {"secret": raw.hex(), "public": x25519_public(raw).hex()})
    fx["agreement"] = []
    for a, b in ((3, 4), (31, 32), (100, 101), (250, 251)):
        sa, pa = key_pair(a)
        sb, pb = key_pair(b)
        fx["agreement"].append({
            "secret": sa.hex(), "peer": pb.hex(),
            "shared": x25519(sa, pb).hex(),
            "reverse_secret": sb.hex(), "reverse_peer": pa.hex()})
    fx["agreement_low_order"] = []
    for peer in (bytes(32), bytes([1]) + bytes(31),
                 bytes.fromhex(
                     "5f9c95bca3508c24b1d0b1559c83ef5b"
                     "04445cc4581c8e86d8224eddd09f1157"),
                 bytes([0xEC]) + bytes([0xFF]) * 30
                 + bytes([0x7F])):
        secret, _ = key_pair(9)
        fx["agreement_low_order"].append(
            {"secret": secret.hex(), "peer": peer.hex(),
             "shared_zero": x25519(secret, peer) == bytes(32)})
    fx["clamp"] = []
    for seed in (0, 1, 128, 255):
        raw = fill(seed)
        fx["clamp"].append({"raw": raw.hex(),
                            "clamped": clamp(raw).hex()})
    fx["parse_public"] = [
        {"data": fill(5, 32).hex(), "want": "ok"},
        {"data": "", "want": "NoKeyTypeIdentifier"},
        {"data": (bytes([5]) + fill(5, 32)).hex(), "want": "serialized"},
        {"data": (bytes([4]) + fill(5, 32)).hex(), "want": "InvalidKey"},
        {"data": fill(5, 31).hex(), "want": "InvalidKey"},
        {"data": fill(5, 33).hex(), "want": "serialized_raw_invalid"},
    ]
    fx["sign_exact"] = []
    for seed, msg, rand in ((7, b"adv", 3), (21, b"", 5),
                            (33, pattern(100, 1), 8),
                            (200, b"hello world", 255)):
        secret, public = key_pair(seed)
        fx["sign_exact"].append({
            "secret": secret.hex(), "public": public.hex(),
            "message": msg.hex(), "randomness": fill(rand, 64).hex(),
            "signature": xeddsa_sign(secret, msg,
                                     fill(rand, 64)).hex()})
    fx["verify"] = []
    secret, public = key_pair(7)
    sig = xeddsa_sign(secret, b"adv", fill(3, 64))
    bad_sig = bytearray(sig)
    bad_sig[10] ^= 1
    _, other_public = key_pair(8)
    for name, pub, msg, signature, want in (
            ("valid", public, b"adv", sig, True),
            ("tamper_message", public, b"adw", sig, False),
            ("tamper_signature", public, b"adv", bytes(bad_sig), False),
            ("wrong_key", other_public, b"adv", sig, False),
            ("short_signature", public, b"adv", sig[:63], False),
            ("long_signature", public, b"adv", sig + b"\0", False),
            ("zero_key", bytes(32), b"adv", sig, False),
            ("empty_message", public, b"",
             xeddsa_sign(secret, b"", fill(4, 64)), True)):
        fx["verify"].append({"name": name, "public": pub.hex(),
                             "message": msg.hex(),
                             "signature": signature.hex(),
                             "want": want})
    fx["curve_errors"] = [
        {"name": "NoKeyTypeIdentifier",
         "message": "missing public key type identifier"},
        {"name": "InvalidKey",
         "message": "invalid Curve25519 key encoding"},
        {"name": "Crypto",
         "message": "Curve25519 cryptographic operation failed"},
    ]
    # AEAD / derivation helpers.
    fx["aes_gcm"] = []
    for key_b, nonce_b, aad, plain in (
            (1, 2, b"", b""),
            (3, 4, b"aad", b"hello"),
            (5, 6, pattern(20, 1), pattern(64, 2)),
            (7, 8, b"", pattern(17, 3))):
        key, nonce = fill(key_b), fill(nonce_b, 12)
        fx["aes_gcm"].append({
            "key": key.hex(), "nonce": nonce.hex(),
            "aad": aad.hex(), "plain": plain.hex(),
            "sealed": aes_gcm_seal(key, nonce, aad, plain).hex()})
    fx["aes_ctr"] = []
    for key_b, iv_b, data in ((1, 2, b""), (3, 4, b"hello"),
                              (5, 6, pattern(32, 1)),
                              (7, 255, pattern(40, 2))):
        key, iv = fill(key_b), fill(iv_b, 16)
        fx["aes_ctr"].append({
            "key": key.hex(), "iv": iv.hex(), "data": data.hex(),
            "out": aes_ctr(key, iv, data).hex()})
    fx["hkdf"] = []
    for ikm, salt, info, length in (
            (fill(7), None, b"adv_secret", 32),
            (fill(8), fill(9), b"info", 32),
            (pattern(96, 1), None, b"adv_secret", 32),
            (fill(10), fill(11), b"", 64)):
        fx["hkdf"].append({
            "ikm": ikm.hex(),
            "salt": salt.hex() if salt else None,
            "info": info.hex(), "length": length,
            "out": hkdf(ikm, salt, info, length).hex()})
    fx["hmac"] = []
    for key, first, second in ((fill(1), b"a", b"b"),
                               (fill(2), pattern(50, 1), b""),
                               (pattern(100, 3), b"x", pattern(10, 4))):
        fx["hmac"].append({
            "key": key.hex(), "first": first.hex(),
            "second": second.hex(),
            "out": hmac_sha256(key, first, second).hex()})
    fx.update(fixture_adv())
    fx.update(fixture_exchange())
    fx.update(fixture_proto())
    fx.update(fixture_device())
    return fx


def fixture_adv():
    fx = {}
    primary = key_pair(21)
    companion = key_pair(22)
    foreign = key_pair(23)
    issued = signed_companion(primary, companion[1], fill(7),
                              fill(5, 64), fill(6, 64))
    proof = companion_proof(issued["signed"], issued["details"],
                            companion, primary[1], fill(8, 64))
    fx["adv_prefixes"] = [
        {"device_type": None, "account": "0600", "device": "0601",
         "hosted_device": "0606"},
        {"device_type": "E2ee", "account": "0600", "device": "0601",
         "hosted_device": "0606"},
        {"device_type": "Hosted", "account": "0605", "device": "0601",
         "hosted_device": "0606"},
        {"device_type": "NonE2ee", "account": "0600",
         "device": "0601", "hosted_device": "0606"},
    ]
    fx["adv_types"] = [
        {"name": "E2ee", "code": "E2EE", "value": 0},
        {"name": "Hosted", "code": "HOSTED", "value": 1},
        {"name": "NonE2ee", "code": "NON_E2EE", "value": 2},
    ]
    # ADV proto encode/decode roundtrips with exact bytes.
    fx["adv_proto"] = []
    details = adv_details(7, 42, 2, 1, 2)
    fx["adv_proto"].append({
        "kind": "device_identity", "bytes": details.hex(),
        "summary": "raw=7 ts=42 key=2 acct=HOSTED dev=NON_E2EE"})
    fx["adv_proto"].append({
        "kind": "device_identity",
        "bytes": adv_details(0, 0, 0).hex(),
        "summary": "raw=0 ts=0 key=0 acct=- dev=-"})
    fx["adv_proto"].append({
        "kind": "key_index_list",
        "bytes": adv_key_index_details(7, 42, 2, (0, 1, 2), 1).hex(),
        "summary": "raw=7 ts=42 cur=2 valid=0,1,2 acct=HOSTED"})
    fx["adv_proto"].append({
        "kind": "key_index_list",
        "bytes": (field_varint(1, 1) + field_varint(2, 9)
                  + field_varint(4, 3) + field_varint(4, 4)).hex(),
        "summary": "raw=1 ts=9 cur=- valid=3,4 acct=-"})
    signed = field_bytes(1, details) + field_bytes(2, fill(1)) \
        + field_bytes(3, fill(2, 64))
    fx["adv_proto"].append({
        "kind": "signed_device_identity", "bytes": signed.hex(),
        "summary": f"details={len(details)} key=32 sig=64 devsig=-"})
    wrapped = field_bytes(1, signed) + field_bytes(2, fill(3)) \
        + field_varint(3, 1)
    fx["adv_proto"].append({
        "kind": "signed_hmac", "bytes": wrapped.hex(),
        "summary": f"details={len(signed)} hmac=32 acct=HOSTED"})
    # validate_adv scenarios.
    own = jid("99910000000", "Pn", 7)
    hosted_jid = jid("99910000000", "Hosted", 99)
    cases = []

    def add(name, blob, fetched, fallback, device, want):
        cases.append({"name": name, "bytes": blob.hex(),
                      "fetched": fetched.hex(),
                      "fallback": fallback.hex() if fallback else None,
                      "device": device, "want": want})

    add("valid", proof, companion[1], primary[1], own, "Valid")
    add("valid_no_fallback", proof, companion[1], None, own, "Valid")
    # Strip account key: fallback supplies it; without, NoAccountKey.
    no_key = field_bytes(1, issued["details"]) \
        + field_bytes(3, xeddsa_sign(
            primary[0], bytes([6, 0]) + issued["details"]
            + companion[1], fill(5, 64))) \
        + field_bytes(4, xeddsa_sign(
            companion[0], bytes([6, 1]) + issued["details"]
            + companion[1] + primary[1], fill(8, 64)))
    add("fallback_key", no_key, companion[1], primary[1], own,
        "Valid")
    add("no_account_key", no_key, companion[1], None, own,
        "NoAccountKey")
    empty_key = field_bytes(1, issued["details"]) \
        + field_bytes(2, b"") + no_key[len(field_bytes(
            1, issued["details"])):]
    add("empty_key_fallback", empty_key, companion[1], primary[1],
        own, "Valid")
    add("empty_key_no_fallback", empty_key, companion[1], None, own,
        "NoAccountKey")
    add("trusted_mismatch", proof, companion[1], foreign[1], own,
        "Invalid")
    add("wrong_fetched", proof, foreign[1], primary[1], own,
        "Invalid")
    tampered = bytearray(proof)
    tampered[-1] ^= 1
    add("tamper_device_sig", bytes(tampered), companion[1],
        primary[1], own, "Invalid")
    add("missing_device_sig", issued["signed"], companion[1],
        primary[1], own, "Invalid")
    add("malformed", b"\xff", companion[1], primary[1], own,
        "Invalid")
    add("empty", b"", companion[1], primary[1], own, "Invalid")
    short_sig = field_bytes(1, issued["details"]) \
        + field_bytes(2, primary[1]) + field_bytes(3, fill(1, 63)) \
        + field_bytes(4, fill(2, 64))
    add("short_account_sig", short_sig, companion[1], primary[1],
        own, "Invalid")
    # Hosted device signature prefix follows the JID hosting.
    hosted_proof = companion_proof(
        issued["signed"], issued["details"], companion, primary[1],
        fill(8, 64), hosted=True)
    add("hosted_device", hosted_proof, companion[1], primary[1],
        hosted_jid, "Valid")
    add("hosted_proof_regular_jid", hosted_proof, companion[1],
        primary[1], own, "Invalid")
    # Hosted device type in details flips the account prefix.
    hosted_details = adv_details(3, 100, 1, None, 1)
    hosted_signed = field_bytes(1, hosted_details) \
        + field_bytes(2, primary[1]) + field_bytes(3, xeddsa_sign(
            primary[0], bytes([6, 5]) + hosted_details
            + companion[1], fill(5, 64)))
    hosted_full = companion_proof(
        hosted_signed, hosted_details, companion, primary[1],
        fill(8, 64))
    add("hosted_device_type", hosted_full, companion[1], primary[1],
        own, "Valid")
    fx["validate_adv"] = cases
    # Key-index list verification.
    fx["key_index_verify"] = []
    good = signed_key_index_list(primary[0], fill(6, 64))
    hosted_list = field_bytes(1, adv_key_index_details()) \
        + field_bytes(2, xeddsa_sign(
            primary[0], bytes([6, 2]) + adv_key_index_details(),
            fill(6, 64))) + field_bytes(3, primary[1])
    foreign_key_list = field_bytes(1, adv_key_index_details()) \
        + field_bytes(2, xeddsa_sign(
            primary[0], bytes([6, 2]) + adv_key_index_details(),
            fill(6, 64))) + field_bytes(3, foreign[1])
    incomplete = signed_key_index_list(primary[0], fill(6, 64))
    no_ts_details = field_varint(1, 3) + field_varint(3, 1) \
        + field_bytes(4, varint(0) + varint(1))
    no_ts = field_bytes(1, no_ts_details) + field_bytes(
        2, xeddsa_sign(primary[0], bytes([6, 2]) + no_ts_details,
                       fill(6, 64)))
    typed = signed_key_index_list(primary[0], fill(6, 64),
                                  account_type=1)
    for name, blob, key, want, summary in (
            ("ordinary", good, primary[1], True,
             "raw=3 ts=100 cur=1 valid=0,1"),
            ("foreign_key", good, foreign[1], False, None),
            ("envelope_key_ignored", foreign_key_list, primary[1],
             True, "raw=3 ts=100 cur=1 valid=0,1"),
            ("envelope_key_not_trusted", foreign_key_list,
             foreign[1], False, None),
            ("missing_timestamp", no_ts, primary[1], False, None),
            ("typed_hosted", typed, primary[1], True,
             "raw=3 ts=100 cur=1 valid=0,1"),
            ("malformed", b"\xff", primary[1], False, None)):
        fx["key_index_verify"].append({
            "name": name, "bytes": blob.hex(), "key": key.hex(),
            "want": want, "summary": summary,
            "account_type": "HOSTED" if name == "typed_hosted"
            else None})
    fx["key_index_hosted"] = []
    for name, blob, want in (
            ("hosted_ok", hosted_list, True),
            ("hosted_no_key", good, False),
            ("hosted_foreign_envelope", foreign_key_list, False),
            ("hosted_malformed", b"\xff", False)):
        fx["key_index_hosted"].append({
            "name": name, "bytes": blob.hex(), "want": want,
            "key": primary[1].hex() if want else None,
            "summary": "raw=3 ts=100 cur=1 valid=0,1" if want
            else None})
    fx["decode_key_index"] = [
        {"bytes": good.hex(), "summary": "raw=3 ts=100 cur=1 valid=0,1"},
        {"bytes": no_ts.hex(), "summary": None},
        {"bytes": b"".hex(), "summary": None},
        {"bytes": field_bytes(1, adv_key_index_details()).hex(),
         "summary": "raw=3 ts=100 cur=1 valid=0,1"},
    ]
    # Filtering and account-type predicates.
    fx["filter_devices"] = [
        {"devices": [[0, None], [1, 1], [2, 2], [3, 9], [4, None]],
         "current": 2, "valid": [0, 1, 2], "want": [0, 1, 2, 3]},
        {"devices": [[0, 0], [5, 5]], "current": 4, "valid": [0],
         "want": [0, 5]},
        {"devices": [[1, 1]], "current": 1, "valid": [0, 1],
         "want": [1]},
        {"devices": [], "current": 0, "valid": [0], "want": []},
        {"devices": [[2, None], [0, None]], "current": 3,
         "valid": [0], "want": [0]},
    ]
    fx["key_index_valid"] = [
        {"index": None, "current": 2, "valid": [0, 1], "want": False},
        {"index": 1, "current": 2, "valid": [0, 1], "want": True},
        {"index": 2, "current": 2, "valid": [0, 1], "want": False},
        {"index": 3, "current": 2, "valid": [0, 1], "want": True},
        {"index": 0, "current": 0, "valid": [], "want": False},
    ]
    fx["account_type_changed"] = []
    for stored, incoming in ((None, None), (None, "E2ee"),
                            (None, "Hosted"), ("E2ee", "Hosted"),
                            ("Hosted", None), ("Hosted", "Hosted"),
                            ("NonE2ee", "E2ee"), ("E2ee", None)):
        eff = incoming or "E2ee"
        fx["account_type_changed"].append({
            "stored": stored, "incoming": incoming,
            "effective": eff,
            "notification": stored is not None and stored != eff,
            "usync": (stored is not None and stored != eff)
            or (eff == "Hosted" and stored != "Hosted")})
    # Building signed material, exact bytes.
    fx["build_key_index"] = []
    for explicit in (False, True):
        blob = signed_key_index_list(
            primary[0], fill(6, 64),
            account_type=0 if explicit else None)
        fx["build_key_index"].append({
            "primary_secret": primary[0].hex(),
            "primary_public": primary[1].hex(),
            "explicit": explicit, "randomness": fill(6, 64).hex(),
            "want": blob.hex()})
    fx["build_companion"] = []
    for explicit in (False, True):
        built = signed_companion(
            primary, companion[1], fill(7), fill(5, 64),
            fill(6, 64), explicit=explicit)
        fx["build_companion"].append({
            "primary_secret": primary[0].hex(),
            "primary_public": primary[1].hex(),
            "companion": companion[1].hex(),
            "adv_secret": fill(7).hex(), "explicit": explicit,
            "randomness": fill(5, 64).hex(),
            "key_index_randomness": fill(6, 64).hex(),
            "device_identity": built["device_identity"].hex(),
            "key_index_list": built["key_index_list"].hex()})
    fx["build_companion_errors"] = [
        {"name": "key_index_zero", "key_index": 0, "valid": [0, 1],
         "companion": companion[1].hex(), "mismatch": False,
         "want": "InvalidInput:companion key index"},
        {"name": "key_index_not_valid", "key_index": 5,
         "valid": [0, 1], "companion": companion[1].hex(),
         "mismatch": False,
         "want": "InvalidInput:companion key index"},
        {"name": "low_order_companion", "key_index": 1,
         "valid": [0, 1], "companion": bytes(32).hex(),
         "mismatch": False, "want": "Authentication"},
        {"name": "pair_mismatch", "key_index": 1, "valid": [0, 1],
         "companion": companion[1].hex(), "mismatch": True,
         "want": "InvalidInput:identity key-pair mismatch"},
    ]
    # Companion proof verification scenarios.
    fx["verify_proof"] = []
    own_account = jid("99910000000")
    device_jid = jid("99910000000", "Pn", 7)
    tampered_proof = bytearray(proof)
    tampered_proof[-1] ^= 1
    other_details = adv_details(3, 101, 1)
    other_signed = field_bytes(1, other_details) \
        + field_bytes(2, primary[1]) + field_bytes(3, xeddsa_sign(
            primary[0], bytes([6, 0]) + other_details
            + companion[1], fill(5, 64)))
    other_proof = companion_proof(other_signed, other_details,
                                  companion, primary[1], fill(8, 64))
    for name, blob, comp, device, want in (
            ("valid", proof, companion[1], device_jid, "ok"),
            ("tampered", bytes(tampered_proof), companion[1],
             device_jid, "Authentication"),
            ("other_details", other_proof, companion[1], device_jid,
             "Authentication"),
            ("wrong_companion", proof, foreign[1], device_jid,
             "Authentication"),
            ("primary_device", proof, companion[1], own_account,
             "InvalidInput:companion proof"),
            ("foreign_device", proof, companion[1],
             jid("99920000000", "Pn", 7), "Authentication"),
            ("oversized", fill(1, 16385), companion[1], device_jid,
             "InvalidInput:companion proof"),
            ("malformed", b"\xff", companion[1], device_jid,
             "Protobuf")):
        fx["verify_proof"].append({
            "name": name, "issued_device_identity":
            issued["device_identity"].hex(),
            "issued_key_index_list": issued["key_index_list"].hex(),
            "proof": blob.hex(), "companion": comp.hex(),
            "own": own_account, "device": device, "want": want})
    # Primary self-identity validation.
    fx["validate_primary"] = []
    self_details = adv_details(3, 100, 0)
    self_signed = field_bytes(1, self_details) \
        + field_bytes(2, primary[1]) + field_bytes(3, xeddsa_sign(
            primary[0], bytes([6, 0]) + self_details + primary[1],
            fill(5, 64)))
    self_full = self_signed + field_bytes(4, xeddsa_sign(
        primary[0], bytes([6, 1]) + self_details + primary[1]
        + primary[1], fill(8, 64)))
    companion_details_blob = proof
    for name, blob, profile, want in (
            ("require_device_ok", self_full, "RequireDeviceSignature",
             "ok"),
            ("require_device_missing", self_signed,
             "RequireDeviceSignature", "Authentication"),
            ("account_only_ok", self_signed, "AccountSignatureOnly",
             "ok"),
            ("account_only_with_device", self_full,
             "AccountSignatureOnly", "ok"),
            ("companion_cert", companion_details_blob,
             "AccountSignatureOnly", "Authentication"),
            ("empty", b"", "AccountSignatureOnly", "Authentication"),
            ("malformed", b"\xff", "AccountSignatureOnly",
             "Protobuf")):
        fx["validate_primary"].append({
            "name": name, "bytes": blob.hex(),
            "primary": primary[1].hex(), "own": own_account,
            "profile": profile, "want": want})
    return fx


def fixture_exchange():
    fx = {}
    # Pair-code derivation and wrapping (PBKDF2-HMAC-SHA256, 131072).
    fx["pair_derive"] = []
    for code, salt in (("12345678", fill(3)),
                       ("ABCDEFGH", fill(4)),
                       ("12345678", pattern(32, 9))):
        fx["pair_derive"].append({
            "code": code, "salt": salt.hex(),
            "key": hashlib.pbkdf2_hmac(
                "sha256", code.encode(), salt, 131072, 32).hex()})
    fx["pair_wrap"] = []
    companion_eph = key_pair(31)
    primary_eph = key_pair(32)
    for pub, code, salt, iv in (
            (companion_eph[1], "12345678", fill(3), fill(4, 16)),
            (primary_eph[1], "ABCDEFGH", fill(5), fill(6, 16))):
        key = hashlib.pbkdf2_hmac("sha256", code.encode(), salt,
                                  131072, 32)
        wrapped = salt + iv + aes_ctr(key, iv, pub)
        fx["pair_wrap"].append({
            "public": pub.hex(), "code": code, "salt": salt.hex(),
            "iv": iv.hex(), "wrapped": wrapped.hex()})
    fx["pair_unwrap_errors"] = [
        {"wrapped": fill(1, 79).hex(), "code": "12345678",
         "want": "Authentication"},
        {"wrapped": fill(1, 81).hex(), "code": "12345678",
         "want": "Authentication"},
        {"wrapped": b"".hex(), "code": "12345678",
         "want": "Authentication"},
    ]
    # Primary hello preparation.
    fx["prepare_hello"] = []
    wrapped_companion = fx["pair_wrap"][0]["wrapped"]
    shared = x25519(primary_eph[0], companion_eph[1])
    hello_wrapped_key = hashlib.pbkdf2_hmac(
        "sha256", b"12345678", fill(5), 131072, 32)
    hello_wrapped = fill(5) + fill(6, 16) + aes_ctr(
        hello_wrapped_key, fill(6, 16), primary_eph[1])
    fx["prepare_hello"].append({
        "name": "valid", "code": "1234-5678",
        "wrapped_companion": wrapped_companion,
        "primary_secret": primary_eph[0].hex(),
        "primary_public": primary_eph[1].hex(),
        "salt": fill(5).hex(), "iv": fill(6, 16).hex(),
        "want": "ok", "wrapped": hello_wrapped.hex(),
        "shared": shared.hex()})
    fx["prepare_hello"].append({
        "name": "lowercase_code", "code": "abcd-efgh",
        "wrapped_companion": fx["pair_wrap"][1]["wrapped"],
        "primary_secret": companion_eph[0].hex(),
        "primary_public": companion_eph[1].hex(),
        "salt": fill(7).hex(), "iv": fill(8, 16).hex(),
        "want": "ok", "wrapped": None,
        "shared": x25519(companion_eph[0], primary_eph[1]).hex()})
    fx["prepare_hello"].append({
        "name": "bad_code", "code": "1234-5670",
        "wrapped_companion": wrapped_companion,
        "primary_secret": primary_eph[0].hex(),
        "primary_public": primary_eph[1].hex(),
        "salt": fill(5).hex(), "iv": fill(6, 16).hex(),
        "want": "InvalidInput:pairing code", "wrapped": None,
        "shared": None})
    fx["prepare_hello"].append({
        "name": "pair_mismatch", "code": "12345678",
        "wrapped_companion": wrapped_companion,
        "primary_secret": primary_eph[0].hex(),
        "primary_public": companion_eph[1].hex(),
        "salt": fill(5).hex(), "iv": fill(6, 16).hex(),
        "want": "InvalidInput:ephemeral key-pair mismatch",
        "wrapped": None, "shared": None})
    low_order_wrapped_key = hashlib.pbkdf2_hmac(
        "sha256", b"12345678", fill(3), 131072, 32)
    low_order = bytes([1]) + bytes(31)
    fx["prepare_hello"].append({
        "name": "low_order_companion", "code": "12345678",
        "wrapped_companion": (fill(3) + fill(4, 16) + aes_ctr(
            low_order_wrapped_key, fill(4, 16), low_order)).hex(),
        "primary_secret": primary_eph[0].hex(),
        "primary_public": primary_eph[1].hex(),
        "salt": fill(5).hex(), "iv": fill(6, 16).hex(),
        "want": "Authentication", "wrapped": None, "shared": None})
    # Bundle completion.
    companion_id = key_pair(33)
    primary_id = key_pair(34)
    foreign_id = key_pair(35)

    def seal_bundle(shared_eph, salt, nonce, comp_pub, prim_pub,
                    material):
        key = hkdf(shared_eph, salt,
                   b"link_code_pairing_key_bundle_encryption_key")
        plain = comp_pub + prim_pub + material
        return salt + nonce + aes_gcm_seal(key, nonce, b"", plain)

    bundle = seal_bundle(shared, fill(7), fill(9, 12),
                         companion_id[1], primary_id[1], fill(8))
    identity_shared = x25519(primary_id[0], companion_id[1])
    adv_secret = hkdf(shared + identity_shared + fill(8), None,
                      b"adv_secret")
    fx["seal_bundle"] = [{
        "shared": shared.hex(), "salt": fill(7).hex(),
        "nonce": fill(9, 12).hex(),
        "companion": companion_id[1].hex(),
        "primary": primary_id[1].hex(), "material": fill(8).hex(),
        "bundle": bundle.hex()}]
    fx["complete_hello"] = []
    tampered = bytearray(bundle)
    tampered[-1] ^= 1
    wrong_identity_bundle = seal_bundle(
        shared, fill(7), fill(9, 12), foreign_id[1], primary_id[1],
        fill(8))
    low_order_bundle = seal_bundle(
        shared, fill(7), fill(9, 12), low_order, primary_id[1],
        fill(8))
    for name, blob, comp, want, secret in (
            ("valid", bundle, companion_id[1], "ok",
             adv_secret.hex()),
            ("tampered_tag", bytes(tampered), companion_id[1],
             "Aead", None),
            ("wrong_identity", wrong_identity_bundle,
             companion_id[1], "Authentication", None),
            ("short_bundle", bundle[:80], companion_id[1],
             "InvalidInput:wrapped key bundle length", None),
            ("low_order_identity", low_order_bundle, low_order,
             "Authentication", None),
            ("foreign_companion_arg", bundle, foreign_id[1],
             "Authentication", None)):
        fx["complete_hello"].append({
            "name": name, "shared": shared.hex(),
            "bundle": blob.hex(), "companion": comp.hex(),
            "primary_secret": primary_id[0].hex(),
            "primary_public": primary_id[1].hex(),
            "want": want, "secret": secret})
    # Acknowledged companion proof exchange.
    primary = key_pair(21)
    companion = key_pair(22)
    issued = signed_companion(primary, companion[1], fill(7),
                              fill(5, 64), fill(6, 64))
    proof = companion_proof(issued["signed"], issued["details"],
                            companion, primary[1], fill(8, 64))
    own = jid("99910000000")
    own_lid = jid("100000000000001", "Lid")
    device = jid("99910000000", "Pn", 7)
    device_lid = jid("100000000000001", "Lid", 7)
    base = {
        "reference": b"synthetic-reference".hex(),
        "own": [own, own_lid], "peer": companion[1].hex(),
        "issued_device_identity": issued["device_identity"].hex(),
        "issued_key_index_list": issued["key_index_list"].hex(),
        "device": device, "primary": primary[1].hex(),
        "proof": proof.hex(),
    }
    fx["proof_spec_new"] = []
    for name, reference, prim, want in (
            ("valid", b"synthetic-reference", primary[1], "ok"),
            ("wrong_reference", b"different-reference", primary[1],
             "Authentication"),
            ("wrong_primary", b"synthetic-reference", foreign_id[1],
             "Authentication")):
        case = dict(base)
        case.update({"name": name, "spec_reference":
                     reference.hex(), "spec_primary": prim.hex(),
                     "want": want})
        fx["proof_spec_new"].append(case)
    fx["acknowledged_verify"] = []
    tampered_proof = bytearray(proof)
    tampered_proof[-1] ^= 1
    for name, reference, dev, blob, want in (
            ("valid", b"synthetic-reference", device, proof, "ok"),
            ("wrong_reference", b"other", device, proof,
             "Authentication"),
            ("wrong_device", b"synthetic-reference", device_lid,
             proof, "Authentication"),
            ("tampered_proof", b"synthetic-reference", device,
             bytes(tampered_proof), "Authentication")):
        case = dict(base)
        case.update({"name": name, "verify_reference":
                     reference.hex(), "verify_device": dev,
                     "verify_proof": blob.hex(), "want": want})
        fx["acknowledged_verify"].append(case)

    def user(dev, error=None, identity=None, blob=None):
        return {"jid": dev, "error_code": error,
                "bundle_identity": identity.hex() if identity
                else None,
                "proof": blob.hex() if blob is not None else None}

    fx["proof_parse"] = []
    scenarios = [
        ("valid_pn", True, False,
         [user(device, identity=companion[1], blob=proof)], "ok"),
        ("valid_lid_alias", True, False,
         [user(device_lid, identity=companion[1], blob=proof)],
         "ok"),
        ("missing_list", False, False, [],
         "InvalidResponse:missing companion key list"),
        ("duplicate_target", True, False,
         [user(device, identity=companion[1], blob=proof),
          user(device_lid, identity=companion[1], blob=proof)],
         "InvalidResponse:ambiguous companion key result"),
        ("foreign_only", True, False,
         [user(jid("99920000000", "Pn", 7),
               identity=companion[1], blob=proof)],
         "CompanionKeyUnavailable:None"),
        ("rejected", True, False,
         [user(device, error=406)], "CompanionKeyUnavailable:406"),
        ("oversized_proof", True, False,
         [user(device, identity=companion[1],
               blob=fill(1, 16385))],
         "InvalidResponse:companion proof exceeds size budget"),
        ("malformed", True, True,
         [user(device, identity=companion[1], blob=proof)],
         "InvalidResponse:malformed companion key list"),
        ("identity_mismatch", True, False,
         [user(device, identity=foreign_id[1], blob=proof)],
         "Authentication"),
        ("no_bundle", True, False,
         [user(device, blob=proof)], "CompanionKeyUnavailable:None"),
        ("no_proof", True, False,
         [user(device, identity=companion[1])],
         "CompanionKeyUnavailable:None"),
        ("tampered_proof", True, False,
         [user(device, identity=companion[1],
               blob=bytes(tampered_proof))], "Authentication"),
    ]
    for name, has_list, malformed, users, want in scenarios:
        case = dict(base)
        case.update({"name": name, "has_list": has_list,
                     "malformed": malformed, "users": users,
                     "want": want})
        fx["proof_parse"].append(case)
    # Registration envelope.
    fx["envelope_seal"] = []
    alice_secret = bytes.fromhex(
        "77076d0a7318a57d3c16c17251b26645df4c2f87ebc0992ab177fba51db92c2a")
    bob_public = bytes.fromhex(
        "de9edb7d7b7dc1b4d35b61c2ece435373f8343c85b78674dadfc7e146f882b4f")
    for secret, server, plain in (
            (alice_secret, bob_public, b"cc=999&in=10000000"),
            (fill(3), x25519_public(fill(4)), b""),
            (fill(5), x25519_public(fill(6)), pattern(100, 1)),
            (pattern(32, 7), x25519_public(pattern(32, 8)),
             b"cc=1&in=2&lg=en")):
        shared_env = x25519(secret, server)
        wire = x25519_public(secret) + aes_gcm_seal(
            shared_env, bytes(12), b"", plain)
        fx["envelope_seal"].append({
            "secret": secret.hex(), "server": server.hex(),
            "plain": plain.hex(), "wire": wire.hex(),
            "encoded": base64.urlsafe_b64encode(wire).decode()})
    fx["envelope_errors"] = [
        {"name": "low_order_server", "secret": fill(3).hex(),
         "server": bytes(32).hex(), "plain_len": 6,
         "want": "InvalidServerKey"},
        {"name": "oversized", "secret": fill(3).hex(),
         "server": bob_public.hex(), "plain_len": 131073,
         "want": "SizeLimit"},
        {"name": "at_limit", "secret": fill(3).hex(),
         "server": bob_public.hex(), "plain_len": 131072,
         "want": "ok"},
    ]
    fx["envelope_open"] = []
    for secret, server_secret, plain in (
            (fill(4), fill(3), b"hello"),
            (fill(6), fill(5), pattern(50, 2))):
        server_public = x25519_public(secret)
        shared_env = x25519(server_secret, server_public)
        wire = x25519_public(server_secret) + aes_gcm_seal(
            shared_env, bytes(12), b"", plain)
        fx["envelope_open"].append({
            "recipient_secret": secret.hex(), "wire": wire.hex(),
            "plain": plain.hex(), "want": "ok"})
    fx["envelope_open"].append({
        "recipient_secret": fill(4).hex(),
        "wire": fill(1, 47).hex(), "plain": None, "want": "Crypto"})
    fx["envelope_decode_wire"] = [
        {"encoded": fx["envelope_seal"][0]["encoded"],
         "wire": fx["envelope_seal"][0]["wire"]},
        {"encoded": "!!!not-base64!!!", "wire": None},
        {"encoded": "", "wire": ""},
    ]
    return fx


def fixture_proto():
    fx = {}
    fx["wire_fields"] = []
    samples = [
        field_varint(1, 150),
        field_str(2, "testing"),
        field_bytes(3, b"\x01\x02") + field_varint(4, 0),
        varint((5 << 3) | 1) + (0x0102030405060708).to_bytes(
            8, "little"),
        varint((6 << 3) | 5) + (0x0A0B0C0D).to_bytes(4, "little"),
        b"",
        field_varint(536870911, 1),
        varint((7 << 3) | 3) + field_varint(1, 5)
        + varint((7 << 3) | 4),
        field_bytes(1, b"") + field_bytes(1, b"ab"),
    ]
    summaries = [
        "1:0:150", "2:2:len=7", "3:2:len=2;4:0:0",
        f"5:1:{0x0102030405060708}", f"6:5:{0x0A0B0C0D}", "",
        "536870911:0:1", "7:3:0", "1:2:len=0;1:2:len=2",
    ]
    for data, summary in zip(samples, summaries):
        fx["wire_fields"].append({"data": data.hex(),
                                  "summary": summary})
    fx["wire_errors"] = [
        {"data": b"\x08".hex(), "want": "UnexpectedEof"},
        {"data": b"\x00".hex(), "want": "InvalidFieldNumber"},
        {"data": bytes([(1 << 3) | 6]).hex(),
         "want": "InvalidWireType"},
        {"data": bytes([(1 << 3) | 7]).hex(),
         "want": "InvalidWireType"},
        {"data": (b"\x0a\x05ab").hex(), "want": "UnexpectedEof"},
        {"data": (bytes([0x80] * 11)).hex(),
         "want": "VarintTooLong"},
        {"data": varint((1 << 3) | 4).hex(),
         "want": "InvalidEndGroup"},
        {"data": (varint((7 << 3) | 3)
                  + varint((8 << 3) | 4)).hex(),
         "want": "InvalidEndGroup"},
        {"data": (varint((536870912 << 3))).hex(),
         "want": "InvalidFieldNumber"},
        {"data": (varint((2 << 3) | 1) + b"\x01\x02").hex(),
         "want": "UnexpectedEof"},
    ]
    fx["varint_encode"] = [
        {"value": v, "bytes": varint(v).hex()}
        for v in (0, 1, 127, 128, 300, 16384, 4294967295,
                  18446744073709551615)]
    fx["packed_u32"] = [
        {"data": field_bytes(4, varint(0) + varint(1)
                             + varint(300)).hex(),
         "num": 4, "want": [0, 1, 300]},
        {"data": (field_varint(4, 3) + field_varint(4, 4)).hex(),
         "num": 4, "want": [3, 4]},
        {"data": field_bytes(4, b"").hex(), "num": 4, "want": []},
        {"data": field_varint(5, 9).hex(), "num": 4, "want": []},
    ]
    fx["padding"] = [
        {"data": b"hello\x01".hex(), "version": 2, "want": "ok",
         "len": 5},
        {"data": b"hello\x03\x03\x03".hex(), "version": 1,
         "want": "ok", "len": 5},
        {"data": b"hello\x03\x03\x03".hex(), "version": 3,
         "want": "ok", "len": 8},
        {"data": b"".hex(), "version": 3, "want": "ok", "len": 0},
        {"data": b"".hex(), "version": 2, "want": "Empty",
         "len": None},
        {"data": b"hello\x00".hex(), "version": 2,
         "want": "InvalidLength:0", "len": None},
        {"data": b"hi\x05".hex(), "version": 2,
         "want": "InvalidLength:5", "len": None},
        {"data": b"hello\x02\x03".hex(), "version": 2,
         "want": "InvalidBytes", "len": None},
        {"data": b"\x01".hex(), "version": 2, "want": "ok",
         "len": 0},
        {"data": (b"x" * 16).hex(), "version": 2,
         "want": "InvalidLength:120", "len": None},
    ]
    fx["field_names"] = [
        {"num": 1, "name": "conversation"},
        {"num": 6, "name": "extended_text_message"},
        {"num": 12, "name": "protocol_message"},
        {"num": 31, "name": "device_sent_message"},
        {"num": 37, "name": "view_once_message"},
        {"num": 55, "name": "view_once_message_v2"},
        {"num": 66, "name": "ptv_message"},
        {"num": 82, "name": "secret_encrypted_message"},
        {"num": 141, "name": "payment_details_message"},
        {"num": 17, "name": None},
        {"num": 200, "name": None},
        {"num": 0, "name": None},
    ]
    fx["type_names"] = [
        {"kind": "protocol", "value": 0, "name": "Revoke"},
        {"kind": "protocol", "value": 14, "name": "MessageEdit"},
        {"kind": "protocol", "value": 34, "name": "ChatThemeSetting"},
        {"kind": "protocol", "value": 1, "name": None},
        {"kind": "secret", "value": 2, "name": "MessageEdit"},
        {"kind": "secret", "value": 9, "name": None},
        {"kind": "peer", "value": 3, "name": "HistorySyncOnDemand"},
        {"kind": "peer", "value": 99, "name": None},
    ]

    def summary(fields, wrappers="", pt="-", se="-", mt="-",
                rt="-", pr="-", kid="-"):
        return (f"{','.join(sorted(fields))}|w={wrappers}|pt={pt}"
                f"|se={se}|mt={mt}|rt={rt}|pr={pr}|kid={kid}")

    fx["decode_message"] = []
    cases = []
    cases.append(("conversation", field_str(1, "hello"),
                  summary(["conversation"])))
    cases.append(("empty", b"", summary([])))
    cases.append(("unknown_field",
                  field_str(1, "hi") + field_varint(200, 5),
                  summary(["conversation"])))
    ext = field_str(1, "text") + field_str(2, "https://x.invalid")
    cases.append(("extended_matched", field_bytes(6, ext),
                  summary(["extended_text_message"],
                          mt="https://x.invalid")))
    reaction = field_bytes(1, field_str(3, "ABC")
                           + field_varint(2, 1)) + field_str(2, "ok")
    cases.append(("reaction", field_bytes(46, reaction),
                  summary(["reaction_message"], rt="ok")))
    protocol = field_bytes(1, field_str(3, "MSG1")
                           + field_varint(2, 1)) \
        + field_varint(2, 0)
    cases.append(("protocol_revoke", field_bytes(12, protocol),
                  summary(["protocol_message"], pt="Revoke",
                          kid="MSG1")))
    secret = field_varint(4, 2)
    cases.append(("secret_edit", field_bytes(82, secret),
                  summary(["secret_encrypted_message"],
                          se="MessageEdit")))
    inner = field_str(1, "nested")
    wrapped = field_bytes(37, field_bytes(1, inner))
    cases.append(("view_once_wrapper", wrapped,
                  summary(["view_once_message"],
                          wrappers="view_once_message")))
    device_sent = field_bytes(
        31, field_str(1, "99910000000@s.whatsapp.net")
        + field_bytes(2, inner))
    cases.append(("device_sent", device_sent,
                  summary(["device_sent_message"],
                          wrappers="device_sent_message")))
    image = field_varint(25, 1)
    cases.append(("image_view_once", field_bytes(3, image),
                  summary(["image_message"])))
    peer = field_bytes(16, field_varint(1, 3))
    protocol_peer = field_varint(2, 16) + peer
    cases.append(("peer_request", field_bytes(12, protocol_peer),
                  summary(["protocol_message"],
                          pt="PeerDataOperationRequestMessage",
                          pr="HistorySyncOnDemand")))
    label = field_bytes(27, field_str(1, "admin")
                        + field_varint(2, 123))
    protocol_label = field_varint(2, 30) + label
    cases.append(("member_label", field_bytes(12, protocol_label),
                  summary(["protocol_message"],
                          pt="GroupMemberLabelChange")))
    theme = field_bytes(30, field_varint(1, 999)
                        + field_varint(2, 1)
                        + field_str(3, "blue"))
    protocol_theme = field_varint(2, 34) + theme
    cases.append(("chat_theme", field_bytes(12, protocol_theme),
                  summary(["protocol_message"],
                          pt="ChatThemeSetting")))
    cases.append(("repeated_conversation",
                  field_str(1, "a") + field_str(1, "b"),
                  summary(["conversation"])))
    cases.append(("multi_field",
                  field_str(1, "hi") + field_bytes(3, image)
                  + field_bytes(46, reaction),
                  summary(["conversation", "image_message",
                           "reaction_message"], rt="ok")))
    for name, data, want in cases:
        fx["decode_message"].append({"name": name,
                                     "data": data.hex(),
                                     "summary": want, "want": "ok"})
    fx["decode_message_errors"] = [
        {"name": "wire_mismatch", "data": field_varint(1, 5).hex(),
         "want": "WireTypeMismatch"},
        {"name": "truncated", "data": b"\x0a\x05ab".hex(),
         "want": "UnexpectedEof"},
        {"name": "invalid_utf8_matched",
         "data": field_bytes(6, field_bytes(2, b"\xff")).hex(),
         "want": "InvalidUtf8"},
        {"name": "bad_wrapper_inner",
         "data": field_bytes(37, b"\x00").hex(),
         "want": "InvalidFieldNumber"},
    ]
    fx["decode_plaintext"] = [
        {"name": "padded_conversation",
         "data": (field_str(1, "hello") + b"\x01").hex(),
         "version": 2, "want": "ok",
         "summary": summary(["conversation"])},
        {"name": "version3",
         "data": field_str(1, "hello").hex(), "version": 3,
         "want": "ok", "summary": summary(["conversation"])},
        {"name": "bad_padding", "data": b"hello\x02\x03".hex(),
         "version": 2, "want": "Padding:InvalidBytes",
         "summary": None},
        {"name": "bad_proto", "data": b"\x00".hex(),
         "version": 3, "want": "Decode:InvalidFieldNumber",
         "summary": None},
        {"name": "empty_v3", "data": b"".hex(), "version": 3,
         "want": "ok", "summary": summary([])},
    ]
    # Classification integration over decoded messages.
    fx["classify_decoded"] = []
    classify_cases = [
        ("conversation_text", field_str(1, "hi"), "text", None,
         False),
        ("reaction", field_bytes(46, reaction), "reaction", None,
         True),
        ("image", field_bytes(3, image), "media", "image", False),
        ("extended_url", field_bytes(6, ext), "media", "url",
         False),
        ("protocol_revoke", field_bytes(12, protocol), "text",
         None, False),
        ("secret_poll_edit",
         field_bytes(82, field_varint(4, 4)), "poll", None, True),
        ("view_once_image",
         field_bytes(37, field_bytes(
             1, field_bytes(3, image))), "media", "image", False),
        ("poll_update_vote",
         field_bytes(50, field_bytes(2, field_bytes(1, b"x"))),
         "poll", None, True),
    ]
    for name, data, stanza, media, hide in classify_cases:
        fx["classify_decoded"].append({
            "name": name, "data": data.hex(), "stanza": stanza,
            "media": media, "hide": hide})
    return fx


def fixture_device():
    fx = {}

    def node(tag, attrs=None, children=None, content=None):
        return {"tag": tag, "attrs": attrs or [],
                "children": children or [], "content": content}

    def user_node(jid_text, devices, phash=None, key_bytes=None,
                  with_devices=True, with_list=True):
        device_nodes = []
        for device_id, key_index, hosted in devices:
            attrs = [["id", str(device_id)]]
            if key_index is not None:
                attrs.append(["key-index", str(key_index)])
            if hosted:
                attrs.append(["is_hosted", "true"])
            device_nodes.append(node("device", attrs))
        list_attrs = [["hash", phash]] if phash else []
        children = []
        if with_list:
            children.append(node("device-list", list_attrs,
                                 device_nodes))
        if key_bytes is not None:
            children.append(node(
                "key-index-list", [["ts", "1000"]],
                content=key_bytes.hex()))
        kids = [node("devices", children=children)] \
            if with_devices else []
        return node("user", [["jid", jid_text]], kids)

    def response(users):
        return node("iq", children=[
            node("usync", children=[node("list", children=users)])])

    ki = signed_key_index_list(key_pair(21)[0], fill(6, 64))
    fx["usync_parse"] = []
    scenarios = [
        ("single", response([user_node(
            "1234567890@s.whatsapp.net",
            [(0, None, False), (1, 1, False), (2, 2, False)],
            "2:abcdef123456", ki)]), False,
         ["1234567890@s.whatsapp.net [0:-,1:1,2:2] "
          "phash=2:abcdef123456 ki=%d" % len(ki)]),
        ("multi", response([
            user_node("1111111111@s.whatsapp.net",
                      [(0, None, False), (1, 1, False)], "2:hash1",
                      ki),
            user_node("2222222222@s.whatsapp.net",
                      [(0, None, False)], "2:hash2"),
            user_node("3333333333@lid",
                      [(0, None, False), (5, 5, True)], None, ki)]),
         False,
         ["1111111111@s.whatsapp.net [0:-,1:1] phash=2:hash1 "
          "ki=%d" % len(ki),
          "2222222222@s.whatsapp.net [0:-] phash=2:hash2 ki=-",
          "3333333333@lid [0:-,5:5h] phash=- ki=%d" % len(ki)]),
        ("companion_no_key_bytes", response([user_node(
            "1234567890@s.whatsapp.net",
            [(0, None, False), (33, 33, False)], "2:hash")]),
         False,
         ["1234567890@s.whatsapp.net [0:-] phash=- ki=-"]),
        ("companion_no_primary_no_key", response([user_node(
            "1234567890@s.whatsapp.net", [(33, 33, False)],
            "2:hash")]), False, []),
        ("missing_devices", response([user_node(
            "1234567890@s.whatsapp.net", [], with_devices=False)]),
         False, []),
        ("missing_device_list", response([user_node(
            "1234567890@s.whatsapp.net", [], with_list=False)]),
         False, []),
        ("empty_key_bytes", response([user_node(
            "1234567890@s.whatsapp.net",
            [(0, None, False), (1, 1, False)], "2:hash", b"")]),
         False,
         ["1234567890@s.whatsapp.net [0:-] phash=- ki=-"]),
        ("device_jid_subject", response([user_node(
            "1234567890:4@s.whatsapp.net", [(0, None, False)],
            "2:hash")]), False,
         ["1234567890@s.whatsapp.net [0:-] phash=2:hash ki=-"]),
    ]
    for name, resp, require, want in scenarios:
        fx["usync_parse"].append({
            "name": name, "response": resp, "require": require,
            "want": want, "error": None})
    fx["usync_parse"].append({
        "name": "require_complete_unvalidated",
        "response": response([user_node(
            "1234567890@s.whatsapp.net",
            [(0, None, False), (1, 1, False)], "2:hash")]),
        "require": True, "want": None,
        "error": "Projection"})
    fx["usync_parse"].append({
        "name": "missing_usync", "response": node("iq"),
        "require": False, "want": None, "error": "Parse"})
    fx["usync_flat"] = [
        {"response": scenarios[1][1],
         "want": ["1111111111@s.whatsapp.net",
                  "1111111111:1@s.whatsapp.net",
                  "2222222222@s.whatsapp.net",
                  "3333333333@lid", "3333333333:5@hosted.lid"]},
        {"response": scenarios[0][1],
         "want": ["1234567890@s.whatsapp.net",
                  "1234567890:1@s.whatsapp.net",
                  "1234567890:2@s.whatsapp.net"]},
    ]
    fx["lid_mapping"] = [
        {"user": jid("100000000000001", "Lid"),
         "pn": jid("99910000000"), "lid": None,
         "want": ["99910000000", "100000000000001"]},
        {"user": jid("99910000000"), "pn": None,
         "lid": jid("100000000000001", "Lid"),
         "want": ["99910000000", "100000000000001"]},
        {"user": jid("99910000000"), "pn": None, "lid": None,
         "want": None},
        {"user": jid("123", "Group"), "pn": jid("99910000000"),
         "lid": jid("100000000000001", "Lid"), "want": None},
        {"user": jid("100000000000001", "HostedLid"),
         "pn": jid("99910000000", "Hosted"), "lid": None,
         "want": ["99910000000", "100000000000001"]},
    ]
    fx["lookup_keys"] = [
        {"user": "100000000000001", "pn_for_lid": "99910000000",
         "lid_for_pn": None, "code": "LidWithPn",
         "keys": ["100000000000001", "99910000000"],
         "canonical": "100000000000001", "namespaces": 4},
        {"user": "99910000000", "pn_for_lid": None,
         "lid_for_pn": "100000000000001", "code": "PnWithLid",
         "keys": ["100000000000001", "99910000000"],
         "canonical": "100000000000001", "namespaces": 4},
        {"user": "99910000000", "pn_for_lid": "888",
         "lid_for_pn": "100000000000001", "code": "LidWithPn",
         "keys": ["99910000000", "888"],
         "canonical": "99910000000", "namespaces": 4},
        {"user": "99910000000", "pn_for_lid": None,
         "lid_for_pn": None, "code": "Unknown",
         "keys": ["99910000000"], "canonical": "99910000000",
         "namespaces": 4},
    ]
    fx["lookup_keys_for_jid"] = [
        {"jid": jid("100000000000001", "Lid"),
         "pn_for_lid": "99910000000",
         "lid_for_pn": "555", "code": "LidWithPn"},
        {"jid": jid("100000000000001", "Lid"), "pn_for_lid": None,
         "lid_for_pn": "555", "code": "Unknown"},
        {"jid": jid("99910000000"), "pn_for_lid": "888",
         "lid_for_pn": "100000000000001", "code": "PnWithLid"},
        {"jid": jid("99910000000"), "pn_for_lid": "888",
         "lid_for_pn": None, "code": "Unknown"},
        {"jid": jid("123", "Group"), "pn_for_lid": "888",
         "lid_for_pn": None, "code": "LidWithPn"},
    ]
    mappings = [{"phone_number": "99910000000",
                 "lid": "100000000000001"}]
    fx["chunk_resolved"] = [
        {"chunk": [jid("99910000000"), jid("99920000000")],
         "devices": [jid("99910000000", "Pn", 3)],
         "mappings": mappings, "want": ["99910000000@s.whatsapp.net"]},
        {"chunk": [jid("99910000000"), jid("99920000000")],
         "devices": [jid("100000000000001", "Lid", 3)],
         "mappings": mappings, "want": ["99910000000@s.whatsapp.net"]},
        {"chunk": [jid("100000000000001", "Lid")],
         "devices": [jid("99910000000", "Pn", 2)],
         "mappings": mappings, "want": ["100000000000001@lid"]},
        {"chunk": [jid("99910000000")],
         "devices": [jid("99910000000", "Lid", 3)],
         "mappings": [], "want": []},
        {"chunk": [jid("99910000000", "Hosted")],
         "devices": [jid("99910000000", "Pn", 99)],
         "mappings": [], "want": ["99910000000@hosted"]},
        {"chunk": [], "devices": [jid("99910000000")],
         "mappings": mappings, "want": []},
        {"chunk": [jid("99910000000"), jid("100000000000001", "Lid")],
         "devices": [jid("100000000000001", "HostedLid", 5)],
         "mappings": mappings,
         "want": ["99910000000@s.whatsapp.net",
                  "100000000000001@lid"]},
    ]
    fx["contains_alias"] = [
        {"devices": [jid("99910000000", "Pn", 1)],
         "lookup": ["PnWithLid", "100000000000001", "99910000000"],
         "contains": True, "alias": "100000000000001@lid"},
        {"devices": [jid("100000000000001", "Lid", 1)],
         "lookup": ["LidWithPn", "100000000000001", "99910000000"],
         "contains": True, "alias": "99910000000@s.whatsapp.net"},
        {"devices": [jid("99920000000", "Pn", 1)],
         "lookup": ["Unknown", "99910000000", None],
         "contains": False, "alias": None},
        {"devices": [jid("99910000000", "Pn", 1)],
         "lookup": ["PnOnly", "99910000000", None],
         "contains": True, "alias": None},
    ]
    fx["cleanup_merge"] = [
        {"devices": [[0, None, False], [1, 1, False]],
         "extras": [[1, 9, False], [2, 2, True]],
         "want": [[0, None, False], [1, 1, False], [2, 2, True]]},
        {"devices": [], "extras": [[1, 1, False]],
         "want": [[1, 1, False]]},
        {"devices": [[1, 1, False]], "extras": [],
         "want": [[1, 1, False]]},
        {"devices": [[1, 1, False]],
         "extras": [[1, 1, False], [1, 2, False]],
         "want": [[1, 1, False]]},
    ]
    fx["same_record"] = [
        {"left": ["u", [[0, None, False]], 10, "2:x", 3],
         "right": ["u", [[0, None, False]], 10, "2:x", 3],
         "want": True},
        {"left": ["u", [[0, None, False]], 10, "2:x", 3],
         "right": ["u", [[0, None, False]], 11, "2:x", 3],
         "want": False},
        {"left": ["u", [[1, 1, False]], 10, None, None],
         "right": ["u", [[1, 2, False]], 10, None, None],
         "want": False},
        {"left": ["u", [], 10, None, None],
         "right": ["v", [], 10, None, None], "want": False},
    ]
    fx["signed_phash"] = [
        {"phash": None, "marked": ":signed-bound-v1",
         "unmarked": ""},
        {"phash": "2:abc", "marked": "2:abc:signed-bound-v1",
         "unmarked": "2:abc"},
        {"phash": "2:abc:signed-bound-v1",
         "marked": "2:abc:signed-bound-v1", "unmarked": "2:abc"},
        {"phash": "2:abc:signed-bound-v1:signed-bound-v1",
         "marked": "2:abc:signed-bound-v1", "unmarked": "2:abc"},
        {"phash": "", "marked": ":signed-bound-v1", "unmarked": ""},
    ]
    fx["migration_wins"] = [
        {"canonical": [100, "2:x:signed-bound-v1"],
         "pn": [200, "2:y:signed-bound-v1"], "want": False},
        {"canonical": [200, "2:x:signed-bound-v1"],
         "pn": [200, "2:y:signed-bound-v1"], "want": True},
        {"canonical": [50, "2:x:signed-bound-v1"],
         "pn": [999, "2:y"], "want": True},
        {"canonical": [999, "2:x"],
         "pn": [50, "2:y:signed-bound-v1"], "want": False},
        {"canonical": [100, None], "pn": [100, None], "want": True},
        {"canonical": [99, None], "pn": [100, None], "want": False},
    ]
    fx["successful_positions"] = [
        {"total": 5, "failed": [1, 3], "want": [0, 2, 4]},
        {"total": 3, "failed": [], "want": [0, 1, 2]},
        {"total": 3, "failed": [0, 1, 2], "want": []},
        {"total": 0, "failed": [], "want": []},
        {"total": 4, "failed": [0], "want": [1, 2, 3]},
    ]
    fx["normalize_group"] = [
        {"devices": [jid("99910000000", "Pn", 1),
                     jid("100000000000002", "Lid", 2)],
         "lid_mode": True, "mappings": mappings,
         "want": ["100000000000001:1@lid",
                  "100000000000002:2@lid"], "dropped": 0},
        {"devices": [jid("99910000000", "Pn", 1),
                     jid("99920000000", "Pn", 1)],
         "lid_mode": True, "mappings": mappings,
         "want": ["100000000000001:1@lid"], "dropped": 1},
        {"devices": [jid("100000000000001", "Lid", 1),
                     jid("99920000000", "Pn", 1)],
         "lid_mode": False, "mappings": mappings,
         "want": ["99910000000:1@s.whatsapp.net",
                  "99920000000:1@s.whatsapp.net"], "dropped": 0},
        {"devices": [jid("100000000000009", "Lid", 1)],
         "lid_mode": False, "mappings": mappings,
         "want": [], "dropped": 1},
        {"devices": [jid("99910000000", "Hosted", 99)],
         "lid_mode": True, "mappings": mappings,
         "want": ["100000000000001:99@hosted.lid"], "dropped": 0},
        {"devices": [jid("123", "Group", 1)],
         "lid_mode": True, "mappings": mappings,
         "want": [], "dropped": 1},
        {"devices": [jid("99910000000", "Pn", 1),
                     jid("99910000000", "Pn", 1)],
         "lid_mode": False, "mappings": mappings,
         "want": ["99910000000:1@s.whatsapp.net"], "dropped": 0},
    ]
    fx["send_context_errors"] = [
        {"kind": "Server", "value": 421, "code": "Server",
         "message": "421", "server": 421},
        {"kind": "Host", "value": "boom", "code": "Host",
         "message": "boom", "server": None},
    ]
    return fx


def build_checks(fx):
    checks = []

    def add(kind, case, desc):
        checks.append({"kind": kind, "case": case, "desc": desc})

    def many(key, desc):
        for i, case in enumerate(fx[key]):
            name = case.get("name") if isinstance(case, dict) else None
            add(f"10i.{key}", i, f"{desc} {name}" if name else desc)

    add("10i.constants", None, "curve proto exchange envelope constants")
    many("public_from_secret", "x25519 public from secret")
    many("agreement", "x25519 agreement both directions")
    many("agreement_low_order", "agreement rejects low order peer")
    many("clamp", "curve scalar clamp")
    many("parse_public", "public key parse and serialize")
    many("sign_exact", "xeddsa exact signature")
    many("verify", "xeddsa verify")
    many("curve_errors", "curve error code and message")
    many("aes_gcm", "aes256 gcm seal and open")
    many("aes_ctr", "aes256 ctr apply")
    many("hkdf", "hkdf sha256")
    many("hmac", "hmac sha256 two part")
    many("adv_prefixes", "adv signature prefixes")
    many("adv_types", "adv encryption type code and wire")
    many("adv_proto", "adv protobuf decode encode roundtrip")
    many("validate_adv", "validate adv with identity key")
    many("key_index_verify", "key index list verification")
    many("key_index_hosted", "hosted key index list verification")
    many("decode_key_index", "unauthenticated key index decode")
    many("filter_devices", "filter devices by key index")
    many("key_index_valid", "key index validity")
    many("account_type_changed", "adv account type change predicates")
    many("build_key_index", "build signed key index list exact")
    many("build_companion", "build signed companion identity exact")
    many("build_companion_errors", "build companion identity errors")
    many("verify_proof", "companion proof verification")
    many("validate_primary", "primary self identity validation")
    many("pair_derive", "pair code pbkdf2 derivation")
    many("pair_wrap", "pair code ephemeral wrap unwrap")
    many("pair_unwrap_errors", "pair code unwrap length errors")
    many("prepare_hello", "prepare primary hello")
    many("seal_bundle", "pair code seal bundle exact")
    many("complete_hello", "primary hello completion")
    many("proof_spec_new", "companion proof spec pinning")
    many("acknowledged_verify", "acknowledged companion verify")
    many("proof_parse", "companion proof response parsing")
    many("envelope_seal", "registration envelope seal exact")
    many("envelope_errors", "registration envelope errors")
    many("envelope_open", "registration envelope open")
    many("envelope_decode_wire", "registration envelope wire decode")
    many("wire_fields", "protobuf wire field reading")
    many("wire_errors", "protobuf wire decode errors")
    many("varint_encode", "protobuf varint encoding")
    many("packed_u32", "protobuf packed uint32 reading")
    many("padding", "plaintext padding removal")
    many("field_names", "message field names")
    many("type_names", "protocol secret peer type names")
    many("decode_message", "message proto decode")
    many("decode_message_errors", "message proto decode errors")
    many("decode_plaintext", "plaintext decode")
    many("classify_decoded", "classification over decoded message")
    many("usync_parse", "usync device list projection")
    many("usync_flat", "usync flat device jids")
    many("lid_mapping", "lid mapping projection")
    many("lookup_keys", "user lookup keys")
    many("lookup_keys_for_jid", "user lookup keys for jid")
    many("chunk_resolved", "chunk resolved users")
    many("contains_alias", "device list contains and alias")
    many("cleanup_merge", "cleanup device merge")
    many("same_record", "device record equality")
    many("signed_phash", "signed bound phash marking")
    many("migration_wins", "migration canonical preference")
    many("successful_positions", "successful positions")
    many("normalize_group", "group device normalization")
    many("send_context_errors", "send context error model")
    add("10i.device_resolver_effect", None,
        "device resolver memory layer effect")
    add("invariant.10i.sign_verify_roundtrip", None,
        "xeddsa sign verify roundtrip invariant")
    add("invariant.10i.envelope_roundtrip", None,
        "registration envelope seal open invariant")
    add("invariant.10i.proto_roundtrip", None,
        "proto encode decode invariant")
    add("invariant.10i.adv_filter_primary", None,
        "adv filter retains primary invariant")
    return checks


def main() -> int:
    fx = fixture()
    write_json(CONTRACT / "fixtures"
               / "device_proto_adv_exchange_envelope.json", fx)
    data = json.loads((CONTRACT / "checks.json").read_text())
    base = [c for c in data["checks"]
            if not c["kind"].startswith(("10i.", "invariant.10i."))]
    new = build_checks(fx)
    checks = base + new
    for i, c in enumerate(checks):
        c["id"] = f"P10-{i + 1:03d}"
    slice_name = data.get("slice", "10a+10b+10c+10d")
    if "10i" not in slice_name:
        slice_name = slice_name + "+10i"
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
          f"({len(new)} in 10i), {len(entries)} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
