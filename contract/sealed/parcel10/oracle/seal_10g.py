#!/usr/bin/env python3
"""Append sealed parcel 10 slice 10g fixtures and checks, then reseal.

Provenance: rules transcribed from the whatsapp-rust oracle at
162a04aa152007cdb9f7fe817dfd8aa6381cc9d2 (wacore/src/download.rs,
upload.rs, net.rs, store/signal_cache.rs, session_engine/,
sync_engine/app_state.rs, protocol/reconnect.rs, session.rs;
src/download.rs, upload.rs, mediaconn.rs, http.rs, signal_flush.rs).
The oracle was read, not executed. Expected values are computed here
from those rules, independently of the candidate. Run after seal.py
and seal10b.py; idempotent (10g checks are stripped and re-added).
"""

from __future__ import annotations

import base64
import hashlib
import hmac as hmac_mod
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONTRACT = HERE.parent
SKIP_DIRS = {"target", ".oracle-target", "__pycache__", ".blood", ".git"}
ORACLE_PIN = "162a04aa152007cdb9f7fe817dfd8aa6381cc9d2"

APP_INFO = {
    "Image": "WhatsApp Image Keys", "Video": "WhatsApp Video Keys",
    "Gif": "WhatsApp Video Keys", "Audio": "WhatsApp Audio Keys",
    "Ptt": "WhatsApp Audio Keys", "Document": "WhatsApp Document Keys",
    "History": "WhatsApp History Keys", "GroupHistory": "Group History",
    "AppState": "WhatsApp App State Keys", "Sticker": "WhatsApp Image Keys",
    "MusicArtwork": "WhatsApp Music Artwork Keys",
    "NewsletterMusicArtwork": "WhatsApp Music Artwork Keys",
}


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n",
                    encoding="utf-8")


# --- AES-256 (FIPS 197), computed S-box, for fixture generation only ---

def _gf_mul(a, b):
    r = 0
    while b:
        if b & 1:
            r ^= a
        a = ((a << 1) ^ (0x1B if a & 0x80 else 0)) & 0xFF
        b >>= 1
    return r


def _sbox(x):
    inv = 0
    if x:
        inv = 1
        base, exp = x, 254
        while exp:
            if exp & 1:
                inv = _gf_mul(inv, base)
            base = _gf_mul(base, base)
            exp >>= 1
    s = inv
    for shift in (1, 2, 3, 4):
        s ^= ((inv << shift) | (inv >> (8 - shift))) & 0xFF
    return (s ^ 0x63) & 0xFF


SBOX = [_sbox(i) for i in range(256)]
INV_SBOX = [SBOX.index(i) for i in range(256)]


def _expand(key):
    w = list(key)
    rcon = [1, 2, 4, 8, 16, 32, 64, 128]
    word = 8
    while word < 60:
        t = w[(word - 1) * 4:word * 4]
        if word % 8 == 0:
            t = [SBOX[t[1]] ^ rcon[word // 8 - 1], SBOX[t[2]],
                 SBOX[t[3]], SBOX[t[0]]]
        elif word % 8 == 4:
            t = [SBOX[b] for b in t]
        w += [w[(word - 8) * 4 + i] ^ t[i] for i in range(4)]
        word += 1
    return w


def _shift_rows(s, inverse=False):
    out = [0] * 16
    for r in range(4):
        for c in range(4):
            src = (c - r) % 4 if inverse else (c + r) % 4
            out[c * 4 + r] = s[src * 4 + r]
    return out


def _mix(s, inverse=False):
    out = [0] * 16
    for c in range(4):
        a = s[c * 4:c * 4 + 4]
        if inverse:
            m = [(14, 11, 13, 9), (9, 14, 11, 13),
                 (13, 9, 14, 11), (11, 13, 9, 14)]
        else:
            m = [(2, 3, 1, 1), (1, 2, 3, 1), (1, 1, 2, 3), (3, 1, 1, 2)]
        for r in range(4):
            v = 0
            for i in range(4):
                v ^= _gf_mul(a[i], m[r][i])
            out[c * 4 + r] = v
    return out


def aes_block(key, block, decrypt=False):
    w = _expand(key)

    def ark(s, rnd):
        return [s[i] ^ w[rnd * 16 + i] for i in range(16)]

    s = ark(list(block), 14 if decrypt else 0)
    if decrypt:
        for rnd in range(13, 0, -1):
            s = _shift_rows(s, True)
            s = [INV_SBOX[b] for b in s]
            s = ark(s, rnd)
            s = _mix(s, True)
        s = _shift_rows(s, True)
        s = [INV_SBOX[b] for b in s]
        s = ark(s, 0)
    else:
        for rnd in range(1, 14):
            s = [SBOX[b] for b in s]
            s = _shift_rows(s)
            s = _mix(s)
            s = ark(s, rnd)
        s = [SBOX[b] for b in s]
        s = _shift_rows(s)
        s = ark(s, 14)
    return bytes(s)


def cbc_encrypt_raw(key, iv, data):
    out, prev = b"", iv
    for off in range(0, len(data), 16):
        block = bytes(a ^ b for a, b in zip(data[off:off + 16], prev))
        prev = aes_block(key, block)
        out += prev
    return out


def hkdf(ikm, info, length=112):
    prk = hmac_mod.new(bytes(32), ikm, hashlib.sha256).digest()
    out, prev, counter = b"", b"", 1
    while len(out) < length:
        prev = hmac_mod.new(prk, prev + info + bytes([counter]),
                            hashlib.sha256).digest()
        out += prev
        counter += 1
    return out[:length]


def media_keys(key, media_type):
    expanded = hkdf(key, APP_INFO[media_type].encode())
    return expanded, expanded[:16], expanded[16:48], expanded[48:80]


def sidecar(mac_key, iv, blob):
    out, overlap, pos = b"", iv, 0
    while pos < len(blob):
        window = blob[pos:pos + 65536]
        mac = hmac_mod.new(mac_key, overlap + window, hashlib.sha256).digest()
        out += mac[:10]
        overlap = (overlap + window)[-16:]
        pos += len(window)
    return out


SIDECAR_TYPES = {"Audio", "Ptt", "Video", "Gif"}


def encrypt(plaintext, media_type, key, override=None):
    _, iv, cipher_key, mac_key = media_keys(key, media_type)
    pad = 16 - len(plaintext) % 16
    ciphertext = cbc_encrypt_raw(cipher_key, iv,
                                 plaintext + bytes([pad]) * pad)
    mac = hmac_mod.new(mac_key, iv + ciphertext, hashlib.sha256).digest()[:10]
    blob = ciphertext + mac
    want = media_type in SIDECAR_TYPES if override is None else override
    return {
        "data": blob.hex(),
        "sha": hashlib.sha256(plaintext).hexdigest(),
        "enc_sha": hashlib.sha256(blob).hexdigest(),
        "sidecar": sidecar(mac_key, iv, blob).hex() if want else None,
        "mac": mac.hex(), "iv": iv.hex(),
    }


def token(digest_hex):
    return base64.urlsafe_b64encode(bytes.fromhex(digest_hex)).rstrip(b"=").decode()


def pattern(n, seed=0):
    return bytes((i * 7 + seed) % 256 for i in range(n))


def fixture():
    fx = {}
    fx["constants"] = {
        "aes_block": 16, "sha_block": 64, "chunk": 8192, "withheld": 26,
        "expanded": 112, "sidecar_chunk": 65536, "sidecar_mac": 10,
        "sidecar_overlap": 16, "encrypt_batch": 128, "write_flush": 8192,
        "session_batch": 50, "manual_attempt": 4,
        "generation_max": (1 << 62) - 1, "stable_ms": 30000,
        "max_backoff_attempts": 64, "flush_window_ms": 25,
        "flush_ceiling_ms": 5000, "flush_running": 1, "flush_dirty": 2,
        "auth_refresh_attempts": 1, "resumable_threshold": 5 * 1024 * 1024,
        "web_origin": "https://web.whatsapp.com",
        "sync_backoff_min_ms": 1000, "sync_backoff_max_ms": 3600000,
        "sync_max_attempts": 8, "sync_max_rounds": 32, "max_sync_pages": 500,
    }
    fx["media_keys"] = []
    for key, media_type in [(bytes(range(32)), "MusicArtwork"),
                            (bytes([7] * 32), "Image"),
                            (b"abc", "Audio"), (b"", "GroupHistory"),
                            (bytes([255] * 32), "History")]:
        expanded, iv, cipher, mac = media_keys(key, media_type)
        fx["media_keys"].append({
            "key": key.hex(), "type": media_type,
            "expanded": expanded.hex(), "iv": iv.hex(),
            "cipher": cipher.hex(), "mac": mac.hex()})
    fx["aes_block"] = [
        {"key": bytes(range(32)).hex(),
         "block": bytes.fromhex("00112233445566778899aabbccddeeff").hex(),
         "cipher": aes_block(bytes(range(32)),
                             bytes.fromhex("00112233445566778899aabbccddeeff")).hex()},
        {"key": bytes(32).hex(), "block": bytes(16).hex(),
         "cipher": aes_block(bytes(32), bytes(16)).hex()},
    ]
    fx["encrypt"] = []
    for plaintext, media_type, key_byte, override in [
            (b"", "Image", 7, None), (b"a", "Image", 7, None),
            (pattern(15), "Document", 3, None),
            (pattern(16), "Audio", 9, None),
            (pattern(17), "Video", 9, None),
            (pattern(100, 5), "Image", 41, True),
            (pattern(100, 5), "Audio", 41, False),
            (b"same plaintext, key and crypto context", "Ptt", 41, None),
            (b"same plaintext, key and crypto context", "Audio", 41, None)]:
        enc = encrypt(plaintext, media_type, bytes([key_byte] * 32), override)
        fx["encrypt"].append({
            "pt": plaintext.hex(), "type": media_type, "key_byte": key_byte,
            "override": override, **enc})
    # Incremental encryptor: chunk sizes and emitted lengths.
    pt = pattern(100, 11)
    enc = encrypt(pt, "Video", bytes([13] * 32))
    fx["encrypt_stream"] = {
        "pt": pt.hex(), "type": "Video", "key_byte": 13,
        "chunks": [3, 13, 16, 1, 67], "emitted": [0, 16, 16, 0, 64],
        **enc}
    # Decrypt success with hash combinations.
    pt = b"synthetic music artwork"
    enc = encrypt(pt, "MusicArtwork", bytes([7] * 32))
    fx["decrypt_ok"] = [
        {"payload": enc["data"], "type": "MusicArtwork", "key_byte": 7,
         "enc_hash": None, "plain_hash": None, "pt": pt.hex()},
        {"payload": enc["data"], "type": "MusicArtwork", "key_byte": 7,
         "enc_hash": enc["enc_sha"], "plain_hash": enc["sha"],
         "pt": pt.hex()},
        {"payload": enc["data"], "type": "MusicArtwork", "key_byte": 7,
         "enc_hash": enc["enc_sha"], "plain_hash": None, "pt": pt.hex()},
    ]
    # Decrypt errors, each with a valid MAC where the oracle checks it first.
    key = bytes([7] * 32)
    _, iv, cipher_key, mac_key = media_keys(key, "Image")

    def with_mac(ciphertext):
        mac = hmac_mod.new(mac_key, iv + ciphertext,
                           hashlib.sha256).digest()[:10]
        return (ciphertext + mac).hex()

    bad_pad_zero = cbc_encrypt_raw(cipher_key, iv, pattern(15) + b"\x00")
    bad_pad_bytes = cbc_encrypt_raw(cipher_key, iv, pattern(13) + b"\x03\x03\x02")
    good = encrypt(b"hello media", "Image", key)
    flipped = bytearray(bytes.fromhex(good["data"]))
    flipped[0] ^= 1
    fx["decrypt_err"] = [
        {"payload": bytes(10).hex(), "code": "PayloadTooShort", "detail": ""},
        {"payload": bytes(flipped).hex(), "code": "InvalidMac", "detail": ""},
        {"payload": with_mac(pattern(15)), "code": "Decryption",
         "detail": "invalid ciphertext length"},
        {"payload": with_mac(b""), "code": "PayloadTooShort", "detail": ""},
        {"payload": with_mac(bad_pad_zero), "code": "Decryption",
         "detail": "invalid PKCS#7 padding"},
        {"payload": with_mac(bad_pad_bytes), "code": "Decryption",
         "detail": "invalid PKCS#7 padding"},
        {"payload": good["data"], "code": "EncryptedSha256Mismatch",
         "detail": "", "enc_hash": bytes(32).hex()},
        {"payload": good["data"], "code": "PlaintextSha256Mismatch",
         "detail": "", "plain_hash": bytes(32).hex()},
    ]
    for row in fx["decrypt_err"]:
        row.setdefault("enc_hash", None)
        row.setdefault("plain_hash", None)
        row["type"] = "Image"
        row["key_byte"] = 7
    fx["plaintext_hash"] = [
        {"data": b"synthetic newsletter artwork".hex(),
         "expected": hashlib.sha256(b"synthetic newsletter artwork").hexdigest(),
         "ok": True},
        {"data": b"synthetic newsletter artwork".hex(),
         "expected": bytes(32).hex(), "ok": False,
         "got": hashlib.sha256(b"synthetic newsletter artwork").hexdigest()},
    ]
    # Incremental decryptor over a 200-byte plaintext (218 blob bytes).
    pt = pattern(200, 3)
    enc = encrypt(pt, "Image", bytes([21] * 32))
    blob = bytes.fromhex(enc["data"])
    chunks = [10, 80, 64, 64]
    totals, emitted = [], []
    total = 0
    for chunk in chunks:
        total += chunk
        totals.append(total)
        emitted.append(max(0, (total - 26) // 64 * 64) if total > 26 else 0)
    fx["decrypt_stream"] = {
        "payload": enc["data"], "type": "Image", "key_byte": 21,
        "chunks": chunks, "emitted_total": emitted,
        "pt": pt.hex(), "enc_sha": enc["enc_sha"], "sha": enc["sha"]}
    stream_err_pt = pattern(40, 9)
    stream_enc = encrypt(stream_err_pt, "Image", bytes([21] * 32))
    _, s_iv, s_cipher, s_mac = media_keys(bytes([21] * 32), "Image")

    def s_with_mac(ciphertext):
        mac = hmac_mod.new(s_mac, s_iv + ciphertext,
                           hashlib.sha256).digest()[:10]
        return (ciphertext + mac).hex()

    fx["decrypt_stream_err"] = [
        {"payload": bytes(25).hex(), "code": "InvalidFinalMediaSize"},
        {"payload": bytes(27).hex(), "code": "InvalidFinalMediaSize"},
        {"payload": s_with_mac(cbc_encrypt_raw(
            s_cipher, s_iv, pattern(31) + b"\x00")),
         "code": "InvalidPkcs7Padding"},
        {"payload": s_with_mac(cbc_encrypt_raw(
            s_cipher, s_iv, pattern(29) + b"\x03\x03\x02")),
         "code": "BadPkcs7PaddingBytes"},
        {"payload": stream_enc["data"], "code": "EncryptedSha256Mismatch",
         "enc_hash": bytes(32).hex()},
        {"payload": stream_enc["data"], "code": "PlaintextSha256Mismatch",
         "plain_hash": bytes(32).hex()},
    ]
    for row in fx["decrypt_stream_err"]:
        row.setdefault("enc_hash", None)
        row.setdefault("plain_hash", None)
        row["type"] = "Image"
        row["key_byte"] = 21
    # Sidecar windows over pattern blobs (byte i % 251 in the harness).
    fx["sidecar"] = []
    for length in (0, 10, 65536, 65537, 131077):
        blob = bytes(i % 251 for i in range(length))
        fx["sidecar"].append({
            "length": length, "key_byte": 5,
            "sidecar": sidecar(bytes([5] * 32), bytes(range(16)), blob).hex()})
    fx["http"] = http_fixture()
    fx["flush"] = flush_fixture()
    fx["session"] = session_fixture()
    fx["sync"] = sync_fixture()
    return fx


def meta(**kw):
    base = {"direct_path": "/mms/image/abc", "static_url": None,
            "media_key": bytes([7] * 32).hex(),
            "enc_hash": bytes([2] * 32).hex(),
            "plain_hash": bytes([1] * 32).hex(), "file_length": 123,
            "type": "Image", "requires_encrypted_hash": True}
    base.update(kw)
    return base


def http_fixture():
    fx = {}
    fx["metadata"] = [
        (meta(), "ok"),
        (meta(type="ProductCatalogImage"), "RequiresPlaintext"),
        (meta(type="NewsletterMusicArtwork"), "RequiresPlaintext"),
        (meta(type="MusicArtwork", media_key=None), "MissingMediaKey"),
        (meta(type="NewsletterMusicArtwork", media_key=None), "ok"),
        (meta(media_key=None, plain_hash=None), "MissingPlaintextHash"),
        (meta(media_key=None), "ok"),
        (meta(plain_hash=bytes(31).hex()), "InvalidPlaintextHashLength"),
        (meta(enc_hash=bytes(33).hex()), "InvalidEncryptedHashLength"),
        (meta(direct_path=None), "MissingDirectPath"),
        (meta(enc_hash=None), "MissingEncryptedHash"),
        (meta(enc_hash=None, requires_encrypted_hash=False), "ok"),
        (meta(direct_path=None, static_url="https://mmg.whatsapp.net/x",
              enc_hash=None), "ok"),
        (meta(type="MusicArtwork", enc_hash=None), "MissingEncryptedHash"),
    ]
    fx["metadata"] = [{"meta": m, "want": w} for m, w in fx["metadata"]]
    enc_tok = token(bytes([2] * 32).hex())
    plain_tok = token(bytes([1] * 32).hex())
    hosts = ["mmg.whatsapp.net", "mmg-fallback.whatsapp.net"]
    fx["prepare"] = [
        {"meta": meta(), "hosts": hosts, "want": [
            f"https://mmg.whatsapp.net/mms/image/abc?token={enc_tok}",
            f"https://mmg-fallback.whatsapp.net/mms/image/abc?token={enc_tok}"],
         "encrypted": True},
        {"meta": meta(media_key=None, type="NewsletterMusicArtwork"),
         "hosts": hosts[:1], "want": [
             f"https://mmg.whatsapp.net/mms/image/abc?token={plain_tok}"],
         "encrypted": False},
        {"meta": meta(direct_path="/mms/image/abc?auth=xyz&x=1"),
         "hosts": hosts[:1], "want": [
             f"https://mmg.whatsapp.net/mms/image/abc?auth=xyz&x=1&token={enc_tok}"],
         "encrypted": True},
        {"meta": meta(direct_path="/mms/image/abc#frag"),
         "hosts": hosts[:1], "want": [
             f"https://mmg.whatsapp.net/mms/image/abc?token={enc_tok}#frag"],
         "encrypted": True},
        {"meta": meta(enc_hash=None, requires_encrypted_hash=False),
         "hosts": hosts[:1],
         "want": ["https://mmg.whatsapp.net/mms/image/abc"],
         "encrypted": True},
        {"meta": meta(), "hosts": [], "want": [], "encrypted": True},
        {"meta": meta(), "hosts": ["bad host!", "mmg.whatsapp.net"],
         "want": [f"https://mmg.whatsapp.net/mms/image/abc?token={enc_tok}"],
         "encrypted": True},
        {"meta": meta(), "hosts": ["bad host!"],
         "error": "InvalidRouteHost"},
        {"meta": meta(), "hosts": ["mmg.whatsapp.net:99999"],
         "error": "InvalidRoutePort"},
        {"meta": meta(), "hosts": ["mmg.whatsapp.net:8443"],
         "want": [f"https://mmg.whatsapp.net:8443/mms/image/abc?token={enc_tok}"],
         "encrypted": True},
        {"meta": meta(direct_path="//evil.example/x"), "hosts": hosts[:1],
         "error": "OriginChanged"},
        {"meta": meta(direct_path="https://mmg.whatsapp.net/other"),
         "hosts": hosts[:1],
         "want": [f"https://mmg.whatsapp.net/other?token={enc_tok}"],
         "encrypted": True},
        {"meta": meta(direct_path="https://evil.example/other"),
         "hosts": hosts[:1], "error": "OriginChanged"},
        {"meta": meta(direct_path="/mms/image/a b"), "hosts": hosts[:1],
         "error": "InvalidDirectPath"},
        {"meta": meta(direct_path="relative/path"), "hosts": hosts[:1],
         "want": [f"https://mmg.whatsapp.net/relative/path?token={enc_tok}"],
         "encrypted": True},
        {"meta": meta(direct_path="../up"), "hosts": hosts[:1],
         "want": [f"https://mmg.whatsapp.net/up?token={enc_tok}"],
         "encrypted": True},
        {"meta": meta(static_url="https://mmg.whatsapp.net/static/x?y=1"),
         "hosts": [], "want": ["https://mmg.whatsapp.net/static/x?y=1"],
         "encrypted": True},
        {"meta": meta(static_url="https://whatsapp.net/x"),
         "hosts": [], "want": ["https://whatsapp.net/x"],
         "encrypted": True},
        {"meta": meta(static_url="https://cdn.example.com/x"),
         "hosts": ["cdn.example.com"],
         "want": ["https://cdn.example.com/x"], "encrypted": True},
        {"meta": meta(static_url="https://cdn.example.com:8443/x"),
         "hosts": ["cdn.example.com:8443"],
         "want": ["https://cdn.example.com:8443/x"], "encrypted": True},
        {"meta": meta(static_url="https://cdn.example.com/x"),
         "hosts": hosts, "error": "UntrustedStaticUrl"},
        {"meta": meta(static_url="http://mmg.whatsapp.net/x"),
         "hosts": hosts, "error": "UntrustedStaticUrl"},
        {"meta": meta(static_url="https://user@mmg.whatsapp.net/x"),
         "hosts": hosts, "error": "UntrustedStaticUrl"},
        {"meta": meta(static_url="https://mmg.whatsapp.net:8443/x"),
         "hosts": [], "error": "UntrustedStaticUrl"},
        {"meta": meta(static_url="https://evilwhatsapp.net/x"),
         "hosts": [], "error": "UntrustedStaticUrl"},
        {"meta": meta(static_url="https://MMG.WHATSAPP.NET/x"),
         "hosts": [], "want": ["https://MMG.WHATSAPP.NET/x"],
         "encrypted": True},
        {"meta": meta(), "hosts": ["[::1]:8443"],
         "want": [f"https://[::1]:8443/mms/image/abc?token={enc_tok}"],
         "encrypted": True},
        {"meta": meta(direct_path="https://[0:0:0:0:0:0:0:1]/x"),
         "hosts": ["[::1]"],
         "want": [f"https://[0:0:0:0:0:0:0:1]/x?token={enc_tok}"],
         "encrypted": True},
    ]
    fx["same_host"] = [
        ("mmg.whatsapp.net", "MMG.WHATSAPP.NET", True),
        ("[::1]", "[0:0:0:0:0:0:0:1]", True),
        ("[::1]", "[::2]", False),
        ("::1", "[::1]", False),
        ("a.example", "b.example", False),
        ("[::ffff:1.2.3.4]", "[::ffff:102:304]", True),
    ]
    fx["same_host"] = [{"a": a, "b": b, "want": w}
                       for a, b, w in fx["same_host"]]
    fx["profile"] = [
        {"ua": "WhatsApp/synthetic A", "origin": None, "routes": [],
         "want": "ok"},
        {"ua": "", "origin": None, "routes": [], "want": "InvalidProfile"},
        {"ua": "   ", "origin": None, "routes": [], "want": "InvalidProfile"},
        {"ua": "test\r\nOrigin: injected", "origin": None, "routes": [],
         "want": "InvalidProfile"},
        {"ua": "x" * 1025, "origin": None, "routes": [],
         "want": "InvalidProfile"},
        {"ua": "x" * 1024, "origin": None, "routes": [], "want": "ok"},
        {"ua": "test", "origin": "https://adapted.invalid", "routes": [],
         "want": "ok"},
        {"ua": "test", "origin": "http://example.com", "routes": [],
         "want": "InvalidOrigin"},
        {"ua": "test", "origin": "https://user@example.com", "routes": [],
         "want": "InvalidOrigin"},
        {"ua": "test", "origin": "https://example.com/path", "routes": [],
         "want": "InvalidOrigin"},
        {"ua": "test", "origin": "https://example.com/", "routes": [],
         "want": "InvalidOrigin"},
        {"ua": "test", "origin": "https://example.com?x=1", "routes": [],
         "want": "InvalidOrigin"},
        {"ua": "test", "origin": "https://example.com:8443", "routes": [],
         "want": "ok"},
        {"ua": "test", "origin": "https://example.com:99999", "routes": [],
         "want": "InvalidOrigin"},
        {"ua": "test", "origin": None,
         "routes": [["Image", "/mms/custom"]], "want": "ok"},
        {"ua": "test", "origin": None,
         "routes": [["Image", "//host/path"]], "want": "InvalidUploadRoute"},
        {"ua": "test", "origin": None,
         "routes": [["Image", "/mms/../image"]],
         "want": "InvalidUploadRoute"},
        {"ua": "test", "origin": None,
         "routes": [["Image", "/mms/image?x=1"]],
         "want": "InvalidUploadRoute"},
        {"ua": "test", "origin": None,
         "routes": [["Image", "/mms/%2fimage"]],
         "want": "InvalidUploadRoute"},
        {"ua": "test", "origin": None,
         "routes": [["Image", "/a"], ["Image", "/b"]],
         "want": "InvalidUploadRoute"},
        {"ua": "test", "origin": None,
         "routes": [["Image", "/mms/image/"]], "want": "InvalidUploadRoute"},
        {"ua": "test", "origin": None,
         "routes": [["Image", "mms/image"]], "want": "InvalidUploadRoute"},
    ]
    fx["progress"] = [
        (200, '{"url":"https://h/u","direct_path":"/d","resume":"complete"}',
         1000, "Complete", "https://h/u", "/d", 0),
        (200, '{"resume":"complete"}', 1000, "NotFound", "", "", 0),
        (200, '{"url":"https://h/u","resume":"complete"}', 1000,
         "NotFound", "", "", 0),
        (200, '{"resume":"500"}', 1000, "Resume", "", "", 500),
        (200, '{"resume":"0"}', 1000, "NotFound", "", "", 0),
        (200, '{"resume":"1000"}', 1000, "NotFound", "", "", 0),
        (200, '{"resume":"1001"}', 1000, "NotFound", "", "", 0),
        (200, '{"resume":"-5"}', 1000, "NotFound", "", "", 0),
        (200, '{"resume":"abc"}', 1000, "NotFound", "", "", 0),
        (200, '{}', 1000, "NotFound", "", "", 0),
        (200, 'not json', 1000, "NotFound", "", "", 0),
        (404, '{"resume":"500"}', 1000, "NotFound", "", "", 0),
        (399, '{"resume":"500"}', 1000, "Resume", "", "", 500),
        (200, '{"resume":500}', 1000, "NotFound", "", "", 0),
    ]
    fx["progress"] = [{"status": s, "body": b, "total": t, "code": c,
                       "url": u, "path": p, "offset": o}
                      for s, b, t, c, u, p, o in fx["progress"]]
    threshold = 5 * 1024 * 1024
    fx["resume_plan"] = [
        {"len": threshold - 1, "result": "Complete", "want": "FromStart"},
        {"len": threshold, "result": "Complete", "want": "Complete"},
        {"len": threshold, "result": "Resume", "offset": 100,
         "want": "ResumeAt"},
        {"len": threshold, "result": "Resume", "offset": threshold,
         "want": "FromStart"},
        {"len": threshold - 1, "result": "Resume", "offset": 100,
         "want": "FromStart"},
        {"len": threshold + 5, "result": "NotFound", "want": "FromStart"},
    ]
    for row in fx["resume_plan"]:
        row.setdefault("offset", 0)
    fx["status"] = []
    for status in (200, 204, 299, 300, 401, 403, 404, 410, 429, 500, 507):
        if status < 300:
            cls, message = "Ok", ""
        elif status in (401, 403):
            cls = "Auth"
            message = f"Download failed with status: {status}"
        elif status in (404, 410):
            cls = "NotFound"
            message = f"Download media not found/expired with status: {status}"
        else:
            cls = "Refused"
            message = f"Download failed with status: {status}"
        fx["status"].append({
            "status": status, "auth": status in (401, 403),
            "throttle": status in (429, 507), "class": cls,
            "message": message, "refresh": status == 401})
    fx["download_decision"] = [
        {"kind": "Status", "status": 401, "attempt": 0, "max": 1,
         "want": "RefreshRoute"},
        {"kind": "Status", "status": 401, "attempt": 1, "max": 1,
         "want": "Stop"},
        {"kind": "Status", "status": 401, "attempt": 0, "max": 0,
         "want": "Stop"},
        {"kind": "Status", "status": 403, "attempt": 0, "max": 1,
         "want": "Stop"},
        {"kind": "Status", "status": 404, "attempt": 0, "max": 1,
         "want": "Stop"},
        {"kind": "Status", "status": 410, "attempt": 0, "max": 1,
         "want": "Stop"},
        {"kind": "Status", "status": 429, "attempt": 0, "max": 1,
         "want": "Stop"},
        {"kind": "Status", "status": 507, "attempt": 0, "max": 1,
         "want": "Stop"},
        {"kind": "Status", "status": 500, "attempt": 0, "max": 1,
         "want": "NextHost"},
        {"kind": "Status", "status": 300, "attempt": 0, "max": 1,
         "want": "NextHost"},
        {"kind": "Transport", "status": 0, "attempt": 0, "max": 1,
         "want": "NextHost"},
        {"kind": "WriterIo", "status": 0, "attempt": 0, "max": 1,
         "want": "Stop"},
        {"kind": "ResourcePolicy", "status": 0, "attempt": 0, "max": 1,
         "want": "Stop"},
    ]
    fx["upload_decision"] = [
        {"status": 200, "attempt": 0, "want": "Success"},
        {"status": 302, "attempt": 0, "want": "Success"},
        {"status": 399, "attempt": 0, "want": "Success"},
        {"status": 429, "attempt": 0, "want": "StopThrottle"},
        {"status": 507, "attempt": 1, "want": "StopThrottle"},
        {"status": 401, "attempt": 0, "want": "RefreshAuth"},
        {"status": 403, "attempt": 0, "want": "RefreshAuth"},
        {"status": 401, "attempt": 1, "want": "StopAuth"},
        {"status": 500, "attempt": 0, "want": "NextHost"},
        {"status": 404, "attempt": 0, "want": "NextHost"},
    ]
    return fx


def record(address, entry="Present", version=1, dirty=False, deleted=False,
           gate=False, reservation=False, wire=False):
    return {"address": address, "entry": entry, "version": version,
            "dirty": dirty, "deleted": deleted, "gate": gate,
            "reservation": reservation, "wire": wire}


def summary(records):
    if not records:
        return "-"
    parts = []
    for r in records:
        parts.append(
            f"{r['address']}:{r['entry']}:v{r['version']}:"
            f"d{int(r['dirty'])}x{int(r['deleted'])}g{int(r['gate'])}"
            f"r{int(r['reservation'])}w{int(r['wire'])}")
    return ";".join(parts)


def flush_fixture():
    fx = {}
    fx["collect"] = [
        {"phase": "Sessions", "records": [
            record("a", dirty=True, reservation=True),
            record("b", entry="CheckedOut", dirty=True, wire=True,
                   reservation=True),
            record("c", entry="CheckedOut", dirty=True),
            record("d", entry="Absent", deleted=True, reservation=True),
            record("e", dirty=False)],
         "writes": "a:1,b:1", "deletes": "d"},
        {"phase": "Identities", "records": [
            record("a", dirty=True),
            record("b", entry="Absent", deleted=True, dirty=True),
            record("c", entry="Missing", dirty=True)],
         "writes": "a:1", "deletes": "b"},
        {"phase": "SenderKeys", "records": [
            record("a", dirty=True, gate=True),
            record("b", entry="Absent", dirty=True, gate=True),
            record("c", entry="Absent", dirty=False, gate=True),
            record("d", entry="Missing", dirty=True)],
         "writes": "a:1", "deletes": "b"},
    ]
    fx["apply"] = [
        # Sessions write lands, version match clears dirty+reservation.
        {"phase": "Sessions", "op": "writes", "success": True,
         "records": [record("a", version=2, dirty=True, reservation=True),
                     record("b", version=1, dirty=True, reservation=True)],
         "batch": [["a", 2], ["b", 9]], "deletes": [],
         "want": summary([record("a", version=2),
                          record("b", dirty=True, reservation=True)]),
         "acked": ""},
        # Sessions write fails: nothing clears.
        {"phase": "Sessions", "op": "writes", "success": False,
         "records": [record("a", dirty=True, reservation=True)],
         "batch": [["a", 1]], "deletes": [],
         "want": summary([record("a", dirty=True, reservation=True)]),
         "acked": ""},
        # Checked-out wire snapshot clears on landed write.
        {"phase": "Sessions", "op": "writes", "success": True,
         "records": [record("a", entry="CheckedOut", dirty=True, wire=True,
                            reservation=True)],
         "batch": [["a", 1]], "deletes": [],
         "want": summary([record("a", entry="CheckedOut")]), "acked": ""},
        # Sessions deletion ack only while absent.
        {"phase": "Sessions", "op": "deletes", "success": True,
         "records": [record("a", entry="Absent", deleted=True,
                            reservation=True),
                     record("b", deleted=True, reservation=True)],
         "batch": [], "deletes": ["a", "b"],
         "want": summary([record("a", entry="Absent"),
                          record("b", deleted=True, reservation=True)]),
         "acked": "a"},
        # Identities deletion clears deleted+dirty.
        {"phase": "Identities", "op": "deletes", "success": True,
         "records": [record("a", entry="Absent", deleted=True, dirty=True)],
         "batch": [], "deletes": ["a"],
         "want": summary([record("a", entry="Absent")]), "acked": "a"},
        # Sender write clears dirty+gate on version match only.
        {"phase": "SenderKeys", "op": "writes", "success": True,
         "records": [record("a", dirty=True, gate=True),
                     record("b", version=3, dirty=True, gate=True)],
         "batch": [["a", 1], ["b", 2]], "deletes": [],
         "want": summary([record("a"),
                          record("b", version=3, dirty=True, gate=True)]),
         "acked": ""},
        # Sender deletion clears dirty+gate while absent.
        {"phase": "SenderKeys", "op": "deletes", "success": True,
         "records": [record("a", entry="Absent", dirty=True, gate=True),
                     record("b", dirty=True, gate=True)],
         "batch": [], "deletes": ["a", "b"],
         "want": summary([record("a", entry="Absent"),
                          record("b", dirty=True, gate=True)]),
         "acked": "a"},
        # Identities write clears dirty only.
        {"phase": "Identities", "op": "writes", "success": True,
         "records": [record("a", dirty=True, gate=True, reservation=True)],
         "batch": [["a", 1]], "deletes": [],
         "want": summary([record("a", gate=True, reservation=True)]),
         "acked": ""},
    ]
    fx["probe"] = [
        # intent_current, dirty, deleted, entry, want
        (True, False, False, "Present", "Durable"),
        (True, False, False, "CheckedOut", "Deferred"),
        (True, False, False, "Absent", "Needed"),
        (True, False, False, "Missing", "Needed"),
        (False, False, False, "Present", "Deferred"),
        (True, True, False, "Present", "Deferred"),
        (True, False, True, "Absent", "Deferred"),
    ]
    fx["probe"] = [{"intent": i, "dirty": d, "deleted": x, "entry": e,
                    "want": w} for i, d, x, e, w in fx["probe"]]
    fx["probe_backend"] = [
        ("Needed", True, True, False, "Durable"),
        ("Needed", True, False, True, "Deferred"),
        ("Needed", False, False, True, "Durable"),
        ("Needed", False, False, False, "Deferred"),
        ("Durable", False, False, False, "Durable"),
        ("Deferred", True, True, True, "Deferred"),
    ]
    fx["probe_backend"] = [{"probe": p, "row": r, "decodes": d,
                            "absent": a, "want": w}
                           for p, r, d, a, w in fx["probe_backend"]]
    fx["retire"] = [
        ("Durable", "Deferred", True), ("Deferred", "Durable", False),
        ("Needed", "Durable", True), ("Needed", "Deferred", False),
        ("Needed", "Needed", False),
    ]
    fx["retire"] = [{"live": l, "snapshot": s, "want": w}
                    for l, s, w in fx["retire"]]
    fx["engine"] = engine_scenarios()
    fx["scheduler"] = [
        {"word": 0, "lane": 0, "live": 0, "want": "Arm", "next": 1},
        {"word": 1, "lane": 0, "live": 0, "want": "MarkDirty", "next": 3},
        {"word": 3, "lane": 0, "live": 0, "want": "MarkDirty", "next": 3},
        {"word": 0, "lane": 1, "live": 2, "want": "NoOp", "next": 0},
        {"word": 9, "lane": 1, "live": 1, "want": "NoOp", "next": 9},
        {"word": 5, "lane": 2, "live": 2, "want": "Arm", "next": 9},
        {"word": 8, "lane": 2, "live": 2, "want": "Arm", "next": 9},
        {"word": 10, "lane": 2, "live": 2, "want": "Arm", "next": 9},
    ]
    fx["settle"] = [
        {"word": 1, "generation": 0, "want": "Exit", "next": 0},
        {"word": 3, "generation": 0, "want": "RunAgain", "next": 1},
        {"word": 9, "generation": 1, "want": "StandDown", "next": 9},
        {"word": 11, "generation": 2, "want": "RunAgain", "next": 9},
        {"word": 8, "generation": 2, "want": "Exit", "next": 8},
    ]
    fx["backoff"] = [{"current": c, "want": min(c * 2, 5000)}
                     for c in (25, 50, 100, 1600, 3200, 5000, 9000)]
    fx["gate"] = [
        {"session": True, "sender": False, "pending": False,
         "try": "true", "required": True},
        {"session": False, "sender": True, "pending": True,
         "try": "true", "required": True},
        {"session": False, "sender": False, "pending": True,
         "try": "none", "required": False},
        {"session": False, "sender": False, "pending": False,
         "try": "false", "required": False},
    ]
    return fx


def engine_scenarios():
    def scenario(name, sessions, identities, sender, prekeys, failures,
                  rows, want_sessions, want_identities, want_sender,
                  acked, retired_classic, retired_kyber, remaining,
                  calls, error):
        return {"name": name, "sessions": sessions,
                "identities": identities, "sender": sender,
                "prekeys": prekeys, "failures": failures, "rows": rows,
                "want_sessions": summary(want_sessions),
                "want_identities": summary(want_identities),
                "want_sender": summary(want_sender), "acked": acked,
                "retired_classic": retired_classic,
                "retired_kyber": retired_kyber, "remaining": remaining,
                "calls": calls, "error": error}

    def prekey(kind, ident, address, current=True):
        return {"kind": kind, "id": ident, "address": address,
                "current": current}

    happy_sessions = [record("s1", dirty=True, reservation=True),
                      record("s2", entry="Absent", deleted=True,
                             reservation=True)]
    happy_identities = [record("i1", dirty=True),
                        record("i2", entry="Absent", deleted=True,
                               dirty=True)]
    happy_sender = [record("g1", dirty=True, gate=True),
                    record("g2", entry="Absent", dirty=True, gate=True)]
    return [
        scenario(
            "happy", happy_sessions, happy_identities, happy_sender,
            [prekey("Classic", 11, "s1")], [], [],
            [record("s1"), record("s2", entry="Absent")],
            [record("i1"), record("i2", entry="Absent")],
            [record("g1"), record("g2", entry="Absent")],
            "s2", "11", "", "",
            "put_sessions,delete_sessions,remove_classic_prekeys,"
            "put_identities,delete_identities,put_sender_keys,"
            "delete_sender_keys", ""),
        scenario(
            "sessions_write_fails", happy_sessions, happy_identities,
            happy_sender, [], ["put_sessions"], [],
            happy_sessions, happy_identities, happy_sender,
            "", "", "", "", "put_sessions", "backend down"),
        scenario(
            "sender_write_fails_delete_runs", [], [], happy_sender, [],
            ["put_sender_keys", "delete_sender_keys"], [],
            [], [], [record("g1", dirty=True, gate=True),
                     record("g2", entry="Absent", dirty=True, gate=True)],
            "", "", "", "", "put_sender_keys,delete_sender_keys",
            "backend down"),
        scenario(
            "sender_delete_fails_wrapped", [], [], happy_sender, [],
            ["delete_sender_keys"], [],
            [], [], [record("g1"),
                     record("g2", entry="Absent", dirty=True, gate=True)],
            "", "", "", "", "put_sender_keys,delete_sender_keys",
            "sender-key deletion failed: backend down"),
        scenario(
            "identities_delete_fails_stops_sender", [],
            happy_identities, happy_sender, [], ["delete_identities"], [],
            [], [record("i1"),
                 record("i2", entry="Absent", deleted=True, dirty=True)],
            happy_sender, "", "", "", "",
            "put_identities,delete_identities", "backend down"),
        scenario(
            "kyber_retires_with_batch",
            [record("s1", dirty=True, reservation=True)], [], [],
            [prekey("Kyber", 21, "s1"), prekey("Kyber", 22, "gone"),
             prekey("Classic", 23, "s1")], [], [],
            [record("s1")], [], [],
            "", "23", "21", "Kyber:22:gone",
            "put_sessions,get_session_row:gone,remove_classic_prekeys",
            ""),
        scenario(
            "probe_row_decodes", [], [], [],
            [prekey("Classic", 31, "peer")], [],
            [{"address": "peer", "decodes": True}],
            [], [], [], "", "31", "", "",
            "get_session_row:peer,remove_classic_prekeys", ""),
        scenario(
            "probe_no_row_absent_acked",
            [record("peer", entry="Absent", deleted=True)], [], [],
            [prekey("Classic", 32, "peer")], [], [],
            [record("peer", entry="Absent")], [], [],
            "peer", "32", "", "",
            "delete_sessions,get_session_row:peer,remove_classic_prekeys",
            ""),
        scenario(
            "deferred_restores_marker",
            [record("peer", entry="Absent", deleted=True)], [], [],
            [prekey("Classic", 33, "peer")], [],
            [{"address": "peer", "decodes": False}],
            [record("peer", entry="Absent", deleted=True)], [], [],
            "peer", "", "", "Classic:33:peer",
            "delete_sessions,get_session_row:peer", ""),
        scenario(
            "prekey_error_restores_marker",
            [record("peer", entry="Absent", deleted=True)], [], [],
            [prekey("Classic", 34, "peer")], ["get_session_row"], [],
            [record("peer", entry="Absent", deleted=True)], [], [],
            "peer", "", "", "Classic:34:peer",
            "delete_sessions,get_session_row:peer", "backend down"),
        scenario(
            "empty_flush_no_calls", [record("s1")], [record("i1")],
            [record("g1")], [], [], [],
            [record("s1")], [record("i1")], [record("g1")],
            "", "", "", "", "", ""),
        scenario(
            "stale_intent_defers", [record("s1")], [], [],
            [prekey("Classic", 41, "s1", current=False)], [], [],
            [record("s1")], [], [], "", "", "",
            "Classic:41:s1", "", ""),
    ]


def fib_millis(attempt):
    a, b = 1000, 1000
    for _ in range(attempt):
        if a >= 900000:
            break
        a, b = b, min(a + b, 900000)
    return min(a, 900000)


def session_fixture():
    fx = {}
    fx["fib"] = [{"attempt": a, "want": fib_millis(a)}
                 for a in (0, 1, 2, 3, 4, 5, 10, 14, 15, 16, 64, 1000000)]
    fx["delay"] = []
    for base, sample in [(1000, 0), (1000, 200), (1000, 201), (5000, 500),
                         (900000, 180000), (900001, 0), (999, 199),
                         (999, 200)]:
        spread = base // 10
        want = None
        if base <= 900000 and sample <= spread * 2:
            want = base - spread + sample
        fx["delay"].append({"base": base, "sample": sample, "want": want,
                            "sample_max": spread * 2})
    fx["reset"] = [
        {"connected_at": None, "now": 100000, "penalty": False,
         "want": False},
        {"connected_at": 10000, "now": 39999, "penalty": False,
         "want": False},
        {"connected_at": 10000, "now": 40000, "penalty": False,
         "want": True},
        {"connected_at": 10000, "now": 41000, "penalty": True,
         "want": False},
        {"connected_at": 10000, "now": 5000, "penalty": False,
         "want": False},
    ]
    fx["next_attempt"] = [{"previous": p, "want": min(p + 1, 64)}
                          for p in (0, 1, 63, 64, 100, 4294967295)]
    fx["action"] = [
        {"stopping": True, "expected": True, "want": "Stop"},
        {"stopping": True, "expected": False, "want": "Stop"},
        {"stopping": False, "expected": True, "want": "Immediate"},
        {"stopping": False, "expected": False, "want": "Backoff"},
    ]
    fx["generation"] = [
        {"value": 0, "ok": True}, {"value": (1 << 62) - 1, "ok": True},
        {"value": 1 << 62, "ok": False},
        {"value": (1 << 64) - 1, "ok": False},
    ]
    fx["errors"] = [
        ("Shutdown", "session is shut down"),
        ("Paused", "session is paused"),
        ("AlreadyDriving", "session already has a driver"),
        ("AlreadyConnecting", "connection attempt already in progress"),
        ("AlreadyConnected", "transport is already established"),
        ("CleanupRequired", "cancelled reader requires connection cleanup"),
        ("AlreadyCleaning", "connection cleanup is already in progress"),
        ("StaleCompletion", "completion belongs to a retired operation"),
        ("InvalidTransition", "transition is invalid in the current phase"),
        ("GenerationExhausted", "session generation is exhausted"),
        ("InvalidBackoffSample", "backoff sample is outside its requested range"),
    ]
    fx["errors"] = [{"code": c, "message": m} for c, m in fx["errors"]]
    fx["lifecycle"] = lifecycle_scenarios()
    fx["retry_route"] = []
    for route in ("Direct", "Group", "Status", "BroadcastList"):
        sender_key = route in ("Group", "Status")
        fx["retry_route"].append({
            "route": route, "sender_key": sender_key,
            "operator_own": False, "operator_other": sender_key,
            "install_missing": route != "Direct",
            "repair_missing": sender_key,
            "repair_history": False,
            "refresh": sender_key, "refresh_history": False,
            "rotate": route == "Group"})
    return fx


def snap(transport="Absent", auth="LoggedOut", drive="Idle",
         desired="Active", policy="Enabled", intent="Unexpected",
         gen=0, pause_gen=0, attempt=False, pause_exit=False, backoff=0,
         penalty=False, ready=False, cleanup=False, close="Unmarked",
         connected=False, logged_in=False, paused=False, shutdown=False,
         can_reach=False):
    def b(v):
        return str(v).lower()
    return (f"transport={transport} auth={auth} drive={drive} "
            f"desired={desired} policy={policy} intent={intent} gen={gen} "
            f"pause_gen={pause_gen} attempt={b(attempt)} "
            f"pause_exit={b(pause_exit)} backoff={backoff} "
            f"penalty={b(penalty)} ready={b(ready)} cleanup={b(cleanup)} "
            f"close={close} connected={b(connected)} "
            f"logged_in={b(logged_in)} paused={b(paused)} "
            f"shutdown={b(shutdown)} can_reach={b(can_reach)}")


CONNECTED = ["drive_sup", "begin_attempt", "transport_opened",
             "handshake", "finish_attempt", "claim", "admit:0"]


def lifecycle_scenarios():
    connected_snap = snap(
        transport="Established", auth="Admitted(1)",
        drive="Supervisor(1,Reading)", gen=1, connected=True,
        logged_in=True, can_reach=True)
    return [
        {"name": "default", "steps": [], "summary": snap(), "last": ""},
        {"name": "connected_ready",
         "steps": CONNECTED + ["ready"],
         "summary": snap(transport="Established", auth="Ready(1)",
                         drive="Supervisor(1,Reading)", gen=1, ready=True,
                         connected=True, logged_in=True, can_reach=True),
         "last": "true"},
        {"name": "second_driver_refused",
         "steps": ["drive_sup", "err:drive_direct:AlreadyDriving"],
         "summary": snap(drive="Supervisor(1,Connecting)"), "last": ""},
        {"name": "attempt_twice_refused",
         "steps": ["begin_attempt", "err:begin_attempt:AlreadyConnecting"],
         "summary": snap(transport="Opening", attempt=True), "last": ""},
        {"name": "pause_resume_stale_handshake",
         "steps": ["begin_attempt", "pause", "resume",
                   "err:handshake:StaleCompletion"],
         "summary": snap(transport="Opening", pause_gen=1, attempt=True,
                         pause_exit=True),
         "last": "true"},
        {"name": "pause_connected_parks",
         "steps": CONNECTED + ["pause", "transport_lost", "next:0"],
         "summary": snap(drive="Supervisor(1,Parked)", desired="Paused",
                         intent="Intentional", gen=1,
                         pause_gen=1, paused=True),
         "last": "Park"},
        {"name": "pause_teardown_immediate_resume",
         "steps": CONNECTED + ["pause", "transport_lost", "resume",
                               "next:0"],
         "summary": snap(drive="Supervisor(1,Reading)",
                         intent="Intentional", gen=1,
                         pause_gen=1),
         "last": "Connect"},
        {"name": "shutdown_not_undone",
         "steps": CONNECTED + ["pause", "shutdown", "resume", "ready",
                               "next:0"],
         "summary": snap(transport="Retiring", auth="Admitted(1)",
                         desired="Shutdown(false)", intent="Expected",
                         gen=1, pause_gen=1, pause_exit=True,
                         connected=True, logged_in=True, shutdown=True),
         "last": "Stop(Shutdown)"},
        {"name": "forbidden_keeps_can_reach",
         "steps": CONNECTED + ["forbid", "set_reconnect:1",
                               "err:begin_attempt:Shutdown"],
         "summary": snap(transport="Established", auth="Admitted(1)",
                         drive="Supervisor(1,Reading)", policy="Forbidden",
                         gen=1, connected=True, logged_in=True,
                         can_reach=True),
         "last": "false"},
        {"name": "released_lease_cannot_stop_new",
         "steps": ["drive_direct", "release", "drive_sup", "release_old"],
         "summary": snap(drive="Supervisor(2,Connecting)"),
         "last": "false"},
        {"name": "cancelled_reader_cleanup",
         "steps": CONNECTED + ["cancel_drive",
                               "err:begin_attempt:CleanupRequired",
                               "begin_cleanup", "transport_lost",
                               "complete_cleanup", "begin_attempt"],
         "summary": snap(transport="Opening", intent="Unexpected",
                         gen=1, attempt=True),
         "last": ""},
        {"name": "backoff_sample_bounded",
         "steps": ["drive_sup", "next:0", "err:sample:201:InvalidBackoffSample",
                   "sample:0", "err:sample:0:StaleCompletion"],
         "summary": snap(drive="Supervisor(1,Backoff)", backoff=1),
         "last": "900"},
        {"name": "backoff_grows_and_resets_after_stable",
         "steps": CONNECTED + ["transport_lost", "next:31000",
                               "sample:0", "begin_attempt", "handshake",
                               "finish_attempt", "claim", "admit:31000",
                               "transport_lost", "next:62000"],
         "summary": snap(drive="Supervisor(1,Reading)", gen=2,
                         backoff=1),
         "last": "SampleBackoff(attempt=0,base=1000,sample_max=200)"},
        {"name": "watchdog_forfeits_stability",
         "steps": CONNECTED + ["penalty:3", "forfeit", "transport_lost",
                               "next:40000"],
         "summary": snap(drive="Supervisor(1,Reading)", gen=1,
                         backoff=4, penalty=True),
         "last": "SampleBackoff(attempt=3,base=3000,sample_max=600)"},
        {"name": "rate_limit_pays_once_per_attempt",
         "steps": CONNECTED + ["penalty:5", "penalty:5",
                               "transport_lost", "begin_attempt",
                               "penalty:5"],
         "summary": snap(transport="Opening", drive="Supervisor(1,Connecting)",
                         gen=1, attempt=True, backoff=10, penalty=True),
         "last": ""},
        {"name": "manual_reconnect_preserves_paid_penalty",
         "steps": CONNECTED + ["penalty:5", "request_reconnect:0",
                               "penalty:5"],
         "summary": snap(transport="Retiring", auth="Admitted(1)",
                         drive="Supervisor(1,Reading)",
                         intent="Intentional", gen=1, backoff=4,
                         penalty=True, connected=True, logged_in=True,
                         can_reach=True),
         "last": ""},
        {"name": "manual_reconnect_attempt_four",
         "steps": CONNECTED + ["request_reconnect:0", "transport_lost",
                               "next:0"],
         "summary": snap(drive="Supervisor(1,Reading)",
                         intent="Intentional", gen=1, backoff=5,
                         penalty=True),
         "last": "SampleBackoff(attempt=4,base=5000,sample_max=1000)"},
        {"name": "expected_disconnect_connects",
         "steps": CONNECTED + ["request_reconnect:1", "transport_lost",
                               "next:0"],
         "summary": snap(drive="Supervisor(1,Reading)",
                         intent="Expected", gen=1),
         "last": "Connect"},
        {"name": "no_driver_stops_and_resets",
         "steps": ["penalty:3", "next:0"],
         "summary": snap(penalty=True), "last": "Stop(NoDriver)"},
        {"name": "disabled_policy_stops_without_reset",
         "steps": ["drive_sup", "set_reconnect:0", "penalty:3", "next:0"],
         "summary": snap(drive="Supervisor(1,Connecting)",
                         policy="Disabled", backoff=3, penalty=True),
         "last": "Stop(ReconnectDisabled)"},
        {"name": "intent_composition",
         "steps": ["expect", "intentional", "consume_intentional",
                   "clear_expect"],
         "summary": snap(), "last": ""},
        {"name": "close_cause_consumed_once",
         "steps": ["mark_unexpected", "take_close", "take_close"],
         "summary": snap(), "last": "Unmarked"},
        {"name": "stale_transport_ignored",
         "steps": CONNECTED + ["transport_lost", "begin_attempt",
                               "handshake", "finish_attempt",
                               "transport_lost_old", "ready_old"],
         "summary": snap(transport="Established",
                         drive="Supervisor(1,Reading)", gen=1,
                         connected=True),
         "last": "false"},
        {"name": "cleanup_cancel_retry",
         "steps": CONNECTED + ["begin_cleanup", "cancel_cleanup",
                               "begin_cleanup", "complete_cleanup_old",
                               "transport_lost", "complete_cleanup"],
         "summary": snap(drive="Supervisor(1,Reading)",
                         intent="Expected", gen=1),
         "last": "true"},
        {"name": "claim_requires_established",
         "steps": ["err:claim:InvalidTransition"],
         "summary": snap(), "last": ""},
        {"name": "abort_authentication",
         "steps": ["drive_sup", "begin_attempt", "handshake",
                   "finish_attempt", "claim", "abort"],
         "summary": snap(transport="Established",
                         drive="Supervisor(1,Reading)", gen=1,
                         connected=True),
         "last": "true"},
        {"name": "advance_generation",
         "steps": ["advance_gen", "advance_gen"],
         "summary": snap(gen=2), "last": "1"},
        {"name": "pause_refused_when_forbidden",
         "steps": ["forbid", "pause"],
         "summary": snap(policy="Forbidden"), "last": "false"},
        {"name": "direct_reader_cleanup_required",
         "steps": CONNECTED + ["cancel_drive",
                               "err:drive_direct:CleanupRequired"],
         "summary": snap(transport="Established", auth="Admitted(1)",
                         intent="Expected", gen=1, cleanup=True,
                         connected=True, logged_in=True),
         "last": "true"},
    ]


def sync_fixture():
    fx = {}
    fx["patch_names"] = [
        ("CriticalBlock", "critical_block", 0),
        ("CriticalUnblockLow", "critical_unblock_low", 1),
        ("Regular", "regular", 2),
        ("RegularHigh", "regular_high", 3),
        ("RegularLow", "regular_low", 4),
        ("Unknown", "unknown", 5),
    ]
    fx["patch_names"] = [{"name": n, "wire": w, "rank": r}
                         for n, w, r in fx["patch_names"]]
    fx["scope"] = [
        {"generation": 3, "deadline": None, "at": 3, "now": 999999,
         "want": "ok", "remaining": None, "bootstrap": False},
        {"generation": 3, "deadline": 1000, "at": 3, "now": 999,
         "want": "ok", "remaining": 1, "bootstrap": True},
        {"generation": 3, "deadline": 1000, "at": 3, "now": 1000,
         "want": "Expired", "remaining": 0, "bootstrap": True},
        {"generation": 3, "deadline": 1000, "at": 4, "now": 2000,
         "want": "Retired", "remaining": 0, "bootstrap": True},
        {"generation": 3, "deadline": 1000, "at": 4, "now": 500,
         "want": "Retired", "remaining": 500, "bootstrap": True},
    ]
    fx["reservation"] = []
    for wait in ("SkipBehindSync", "Always", "TryOnce"):
        for holder in ("Sync", "PatchSend"):
            if wait == "SkipBehindSync" and holder == "Sync":
                want = "EquivalentSyncInFlight"
            elif wait == "TryOnce":
                want = "WaitTimedOut"
            else:
                want = None
            fx["reservation"].append({"wait": wait, "holder": holder,
                                      "want": want})
    fx["outcome"] = [
        {"synced": ["Regular"], "fatal": [], "retryable": [],
         "skipped": [], "reached": True, "unsynced": [],
         "all_synced": True, "plan_retry": [], "stranded": False,
         "outstanding": False},
        {"synced": [], "fatal": ["Regular"], "retryable": ["RegularHigh"],
         "skipped": ["RegularLow"], "reached": False,
         "unsynced": ["Regular", "RegularHigh", "RegularLow"],
         "all_synced": False, "plan_retry": ["RegularHigh", "RegularLow"],
         "stranded": True, "outstanding": True},
        {"synced": [], "fatal": [], "retryable": [], "skipped": ["Regular"],
         "reached": False, "unsynced": ["Regular"], "all_synced": False,
         "plan_retry": ["Regular"], "stranded": False,
         "outstanding": True},
    ]
    fx["backoff"] = [{"attempts": a,
                      "want": min(1000 * (2 ** a), 3600000)}
                     for a in (0, 1, 2, 8, 11, 12, 100)]
    fx["budget"] = [
        {"delays": [1000, 1000, 1000], "attempts_after": 0,
         "record_each": False, "rounds": 3},
        {"delays": [1000, 2000, 4000, 8000, 16000, 32000, 64000, 128000],
         "attempts_after": 8, "record_each": True, "rounds": 8},
    ]
    fx["unaccounted"] = [
        {"responded": True, "answered": True, "want": None},
        {"responded": False, "answered": True, "want": None},
        {"responded": True, "answered": False, "want": "NotApplied"},
        {"responded": False, "answered": False, "want": "Omitted"},
    ]
    fx["key_retry"] = [
        {"timeout": 0, "initial": 1}, {"timeout": 1, "initial": 1},
        {"timeout": 100, "initial": 50}, {"timeout": 20000, "initial": 10000},
        {"timeout": 30000, "initial": 10000},
    ]
    fx["key_retry_next"] = [
        {"previous": 1, "want": 2}, {"previous": 30000, "want": 60000},
        {"previous": 40000, "want": 60000},
        {"previous": 60000, "want": 60000},
    ]
    fx["bootstrap"] = [
        {"word": 0, "armed": False}, {"word": 1, "armed": True},
        {"word": 7, "armed": True}, {"word": 8, "armed": False},
    ]
    fx["bootstrap_arm"] = [
        {"word": 0, "current": 0, "want": 3},
        {"word": 1, "current": 5, "want": 13},
        {"word": 11, "current": 2, "want": 13},
        {"word": 10, "current": 9, "want": 21},
    ]
    fx["bootstrap_settle"] = [
        {"word": 11, "generation": 5, "outstanding": False, "want": 10},
        {"word": 11, "generation": 4, "outstanding": False, "want": None},
        {"word": 1, "generation": 3, "outstanding": True, "want": 7},
        {"word": 0, "generation": 0, "outstanding": False, "want": 0},
    ]
    fx["disposition"] = [
        {"kind": "Conflict", "has_more": True, "baseline": False,
         "want": "Refetch"},
        {"kind": "Conflict", "has_more": True, "baseline": True,
         "want": "Refetch"},
        {"kind": "Conflict", "has_more": False, "baseline": True,
         "want": "Synced"},
        {"kind": "Conflict", "has_more": False, "baseline": False,
         "want": "Retryable"},
        {"kind": "Retry", "has_more": False, "baseline": True,
         "want": "Retryable"},
        {"kind": "Fatal", "has_more": False, "baseline": True,
         "want": "Fatal"},
    ]
    fx["recovery_admit"] = [
        {"name": "Unknown", "want": "UnknownCollection"},
        {"name": "CriticalBlock", "want": "BlockList"},
        {"name": "Regular", "want": "ok"},
        {"name": "CriticalUnblockLow", "want": "ok"},
    ]
    fx["recovery_records"] = [
        {"count": 10, "allowed": 10, "want": "ok"},
        {"count": 11, "allowed": 10, "want": "TooManyRecords"},
        {"count": 100, "allowed": 0, "want": "ok"},
        {"count": 100, "allowed": -1, "want": "ok"},
    ]
    fx["recovery_request"] = [
        {"name": "Regular", "error": "SnapshotMacMismatch",
         "want": "Eligible"},
        {"name": "Regular", "error": "SnapshotMacMissing",
         "want": "Eligible"},
        {"name": "CriticalBlock", "error": "SnapshotMacMismatch",
         "want": "BlockList"},
        {"name": "Regular", "error": "Other", "want": "NotNeeded"},
        {"name": "Regular", "error": None, "want": "NotNeeded"},
        {"name": "Unknown", "error": "SnapshotMacMismatch",
         "want": "Eligible"},
    ]
    fx["rollout"] = [
        {"value": None, "want": True}, {"value": "0", "want": False},
        {"value": "false", "want": False}, {"value": "FALSE", "want": False},
        {"value": "False", "want": False}, {"value": "1", "want": True},
        {"value": "true", "want": True}, {"value": "", "want": True},
        {"value": "00", "want": True},
    ]
    return fx


def build_checks(fx):
    checks = []

    def add(kind, case, desc):
        checks.append({"kind": kind, "case": case, "desc": desc})

    add("10g.constants", None, "media flush session sync constants")
    for i in range(len(fx["media_keys"])):
        add("10g.media_keys", i, "hkdf media key expansion")
    for i in range(len(fx["aes_block"])):
        add("10g.aes_block", i, "aes256 block vector")
    for i in range(len(fx["encrypt"])):
        add("10g.encrypt", i, "buffered media encrypt")
    add("10g.encrypt_stream", None, "incremental encryptor emission")
    add("10g.encrypt_live", None, "live encryptor needs random")
    for i in range(len(fx["decrypt_ok"])):
        add("10g.decrypt_ok", i, "verify and decrypt")
    for i in range(len(fx["decrypt_err"])):
        add("10g.decrypt_err", i, "decrypt error order")
    for i in range(len(fx["plaintext_hash"])):
        add("10g.plaintext_hash", i, "plaintext sha256 validation")
    add("10g.decrypt_stream", None, "incremental decryptor emission")
    for i in range(len(fx["decrypt_stream_err"])):
        add("10g.decrypt_stream_err", i, "stream decrypt finish errors")
    for i in range(len(fx["sidecar"])):
        add("10g.sidecar", i, "streaming sidecar windows")
    add("invariant.10g.encrypt_decrypt_roundtrip", None,
        "encrypt decrypt roundtrip invariant")
    add("10g.http_models", None, "http request response error models")
    add("10g.http_client_effect", None, "http client memory layer")
    for i in range(len(fx["http"]["metadata"])):
        add("10g.metadata", i, "download metadata validation")
    for i in range(len(fx["http"]["prepare"])):
        add("10g.prepare", i, "download request preparation")
    for i in range(len(fx["http"]["same_host"])):
        add("10g.same_host", i, "media host comparison")
    for i in range(len(fx["http"]["profile"])):
        add("10g.profile", i, "mobile media http profile validation")
    add("10g.profile_native_apply", None, "native profile routes and headers")
    add("10g.upload_requests", None, "upload and resume request building")
    for i in range(len(fx["http"]["progress"])):
        add("10g.progress", i, "upload progress parsing")
    for i in range(len(fx["http"]["resume_plan"])):
        add("10g.resume_plan", i, "upload resume plan")
    for i in range(len(fx["http"]["status"])):
        add("10g.status", i, "media status classification")
    for i in range(len(fx["http"]["download_decision"])):
        add("10g.download_decision", i, "download retry decision")
    for i in range(len(fx["http"]["upload_decision"])):
        add("10g.upload_decision", i, "upload retry decision")
    add("10g.upload_source", None, "upload source offset model")
    add("10g.flush_order", None, "flush phase order")
    for i in range(len(fx["flush"]["collect"])):
        add("10g.flush_collect", i, "flush collection per phase")
    for i in range(len(fx["flush"]["apply"])):
        add("10g.flush_apply", i, "flush outcome application")
    for i in range(len(fx["flush"]["probe"])):
        add("10g.prekey_probe", i, "consumed prekey probe")
    for i in range(len(fx["flush"]["probe_backend"])):
        add("10g.prekey_probe_backend", i, "prekey backend probe")
    for i in range(len(fx["flush"]["retire"])):
        add("10g.prekey_retire", i, "prekey retirement decision")
    for i, scenario in enumerate(fx["flush"]["engine"]):
        add("10g.flush_engine", i, f"flush engine {scenario['name']}")
    for i in range(len(fx["flush"]["scheduler"])):
        add("10g.flush_scheduler", i, "coalesced flush schedule")
    for i in range(len(fx["flush"]["settle"])):
        add("10g.flush_settle", i, "coalesced flush settle")
    for i in range(len(fx["flush"]["backoff"])):
        add("10g.flush_backoff", i, "coalesced flush retry backoff")
    for i in range(len(fx["flush"]["gate"])):
        add("10g.flush_gate", i, "pre-wire flush gate")
    for i in range(len(fx["session"]["fib"])):
        add("10g.fib", i, "fibonacci backoff base")
    for i in range(len(fx["session"]["delay"])):
        add("10g.backoff_delay", i, "backoff delay sample")
    for i in range(len(fx["session"]["reset"])):
        add("10g.backoff_reset", i, "backoff stability reset")
    for i in range(len(fx["session"]["next_attempt"])):
        add("10g.next_attempt", i, "backoff attempt saturation")
    for i in range(len(fx["session"]["action"])):
        add("10g.reconnect_action", i, "reconnect action")
    for i in range(len(fx["session"]["generation"])):
        add("10g.generation", i, "worker generation bound")
    for i in range(len(fx["session"]["errors"])):
        add("10g.lifecycle_error", i, "lifecycle error message")
    for i, scenario in enumerate(fx["session"]["lifecycle"]):
        add("10g.lifecycle", i, f"lifecycle {scenario['name']}")
    add("10g.exchange", None, "exchange typestate")
    add("10g.publication", None, "publication typestate")
    for i in range(len(fx["session"]["retry_route"])):
        add("10g.retry_route", i, "retry route stages")
    add("10g.retry_admission", None, "retry unknown device admission")
    for i in range(len(fx["sync"]["patch_names"])):
        add("10g.patch_name", i, "sync collection name and rank")
    for i in range(len(fx["sync"]["scope"])):
        add("10g.sync_scope", i, "sync scope admission")
    add("10g.sync_scope_rebind", None, "sync scope rebind")
    for i in range(len(fx["sync"]["reservation"])):
        add("10g.reservation", i, "reservation wait")
    for i in range(len(fx["sync"]["outcome"])):
        add("10g.sync_outcome", i, "batched sync outcome and plan")
    add("10g.sync_all_retryable", None, "all retryable outcome")
    for i in range(len(fx["sync"]["backoff"])):
        add("10g.sync_backoff", i, "sync retry backoff")
    for i in range(len(fx["sync"]["budget"])):
        add("10g.sync_budget", i, "sync retry budget")
    for i in range(len(fx["sync"]["unaccounted"])):
        add("10g.unaccounted", i, "unaccounted collection")
    for i in range(len(fx["sync"]["key_retry"])):
        add("10g.key_retry", i, "initial key retry")
    for i in range(len(fx["sync"]["key_retry_next"])):
        add("10g.key_retry_next", i, "next key retry")
    for i in range(len(fx["sync"]["bootstrap"])):
        add("10g.bootstrap", i, "bootstrap state word")
    for i in range(len(fx["sync"]["bootstrap_arm"])):
        add("10g.bootstrap_arm", i, "bootstrap arm for pairing")
    for i in range(len(fx["sync"]["bootstrap_settle"])):
        add("10g.bootstrap_settle", i, "bootstrap settle")
    add("10g.collection_retry", None, "collection retry state")
    for i in range(len(fx["sync"]["disposition"])):
        add("10g.disposition", i, "collection disposition")
    for i in range(len(fx["sync"]["recovery_admit"])):
        add("10g.recovery_admit", i, "snapshot recovery admission")
    for i in range(len(fx["sync"]["recovery_records"])):
        add("10g.recovery_records", i, "snapshot recovery record cap")
    for i in range(len(fx["sync"]["recovery_request"])):
        add("10g.recovery_request", i, "snapshot recovery request")
    for i in range(len(fx["sync"]["rollout"])):
        add("10g.rollout", i, "recovery rollout gate")
    add("10g.pagination", None, "sync pagination bound")
    return checks


def main() -> int:
    fx = fixture()
    write_json(CONTRACT / "fixtures" / "media_flush_engines.json", fx)
    data = json.loads((CONTRACT / "checks.json").read_text())
    base = [c for c in data["checks"]
            if not c["kind"].startswith(("10g.", "invariant.10g."))]
    new = build_checks(fx)
    checks = base + new
    for i, c in enumerate(checks):
        c["id"] = f"P10-{i + 1:03d}"
    slice_name = data.get("slice", "10a+10b+10c+10d")
    if "10g" not in slice_name:
        slice_name = slice_name + "+10g"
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
          f"({len(new)} in 10g), {len(entries)} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
