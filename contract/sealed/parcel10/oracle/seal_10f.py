#!/usr/bin/env python3
"""Append sealed parcel 10 slice 10f fixtures and checks, then reseal.

Provenance: rules transcribed from the whatsapp-rust oracle at
162a04aa152007cdb9f7fe817dfd8aa6381cc9d2 (wacore/src/mobile/token.rs,
mobile/primary/*, mobile/registration_wire/*, history_sync.rs inflate
and extraction). The oracle was read, not executed. Expected values are
computed here from those rules, independently of the candidate.
Run after seal.py and seal10b.py; idempotent (10f checks are stripped
and re-added). Earlier checks stay byte-identical: they are re-emitted
unchanged and in order, 10f checks append after them.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONTRACT = HERE.parent
SKIP_DIRS = {"target", ".oracle-target", "__pycache__", ".blood", ".git"}
ORACLE_PIN = "162a04aa152007cdb9f7fe817dfd8aa6381cc9d2"


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n",
                    encoding="utf-8")


def hkdf_sha256(ikm: bytes, salt: bytes, info: bytes, length: int) -> bytes:
    prk = hmac.new(salt, ikm, hashlib.sha256).digest()
    out, block, counter = b"", b"", 1
    while len(out) < length:
        block = hmac.new(prk, block + info + bytes([counter]),
                         hashlib.sha256).digest()
        out += block
        counter += 1
    return out[:length]


def varint(value: int) -> bytes:
    out = bytearray()
    while True:
        byte = value & 0x7F
        value >>= 7
        if value:
            out.append(byte | 0x80)
        else:
            out.append(byte)
            return bytes(out)


def field_bytes(number: int, payload: bytes) -> bytes:
    return varint((number << 3) | 2) + varint(len(payload)) + payload


def field_varint(number: int, value: int) -> bytes:
    return varint(number << 3) + varint(value)


def field_str(number: int, text: str) -> bytes:
    return field_bytes(number, text.encode())


def pushname_entry(id_: str, name: str) -> bytes:
    return field_str(1, id_) + field_str(2, name)


def lid_entry(pn: str, lid: str) -> bytes:
    return field_str(1, pn) + field_str(2, lid)


def conversation(chat_id, tc=None, tc_ts=None, tc_sender=None,
                 pn=None, lid=None, messages=0, extra=b""):
    out = field_str(1, chat_id)
    for _ in range(messages):
        out += field_bytes(2, field_bytes(1, b"\x08\x01"))
    if tc is not None:
        out += field_bytes(21, tc)
    if tc_ts is not None:
        out += field_varint(22, tc_ts)
    if tc_sender is not None:
        out += field_varint(28, tc_sender)
    if pn is not None:
        out += field_str(39, pn)
    if lid is not None:
        out += field_str(42, lid)
    return out + extra


def history_blob() -> bytes:
    conv1 = conversation("15550000001@s.whatsapp.net", tc=b"\x07\x08\x09",
                         tc_ts=1700000000, tc_sender=1699999000,
                         lid="1001@lid", messages=2)
    conv2 = conversation("120363000000000000@g.us", tc=b"\x01",
                         tc_ts=1700000001)
    conv3 = conversation("1002@lid", pn="15550000002@s.whatsapp.net",
                         tc=b"\x02\x03", tc_ts=1700000002)
    blob = b"".join([
        field_varint(1, 0),
        field_bytes(2, conv1),
        field_bytes(7, pushname_entry("15550000002@s.whatsapp.net", "Other")),
        field_bytes(7, pushname_entry("15550000001@s.whatsapp.net", "Own Name")),
        field_bytes(13, b"\x08\x01"),
        field_bytes(13, b"\x08\x02"),
        field_bytes(15, lid_entry("15550000003@s.whatsapp.net", "1003@lid")),
        field_bytes(15, lid_entry("15550000001@s.whatsapp.net", "1001@lid")),
        field_bytes(2, conv2),
        field_bytes(2, conv3),
        field_bytes(19, b"\xaa\xbb\xcc"),
        field_bytes(19, b""),
        field_str(16, "nonce"),
    ])
    return blob


def form_expected_common(padding_padded=True, fdid_upper=False,
                         include_token=False, business=False):
    def b64(data):
        enc = base64.urlsafe_b64encode(data).decode()
        return enc if padding_padded else enc.rstrip("=")
    fields = [
        ("cc", "55"), ("in", "15550000001"), ("rc", "0"), ("lg", "en"),
        ("lc", "US"), ("authkey", b64(bytes([1]) * 32)),
    ]
    if business:
        fields.append(("vname", "cert-value"))
    fields += [
        ("e_regid", b64((424242).to_bytes(4, "big"))),
        ("e_keytype", b64(b"\x05")),
        ("e_ident", b64(bytes([2]) * 32)),
        ("e_skey_id", b64((7).to_bytes(4, "big")[1:])),
        ("e_skey_val", b64(bytes([3]) * 32)),
        ("e_skey_sig", b64(bytes([4]) * 64)),
        ("fdid", "12345678-1234-1234-1234-123456789ABC" if fdid_upper
         else "12345678-1234-1234-1234-123456789abc"),
        ("expid", b64(bytes([5]) * 16)),
        ("id", "%69%64%2D%31"),
        ("access_session_id", "session-1"),
    ]
    if include_token:
        fields.append(("token", "tok%2Bvalue"))
    return "&".join(f"{k}={v}" for k, v in fields)


def fingerprint_expected():
    h = hashlib.sha256()
    h.update(b"whatsapp-rust/mobile-registration-context/v1")

    def field(data: bytes):
        h.update(len(data).to_bytes(8, "big"))
        h.update(data)

    field(b"Android")
    field(b"WhatsApp/2.24.1.5 Android/14 Device/Acme-Phone")
    h.update((1).to_bytes(8, "big"))
    field(b"X-Test")
    field(b"v1")
    h.update(bytes([1, 0, 0]))
    for order in ([], []):
        h.update(len(order).to_bytes(8, "big"))
    for value in (b"55", b"15550000001", b"en", b"US",
                  b"12345678-1234-1234-1234-123456789abc", b"session-1"):
        field(value)
    h.update((0).to_bytes(4, "big"))
    h.update(bytes([1]))
    field(b"tok%2Bvalue")
    h.update(bytes([0]))
    h.update((424242).to_bytes(4, "big"))
    h.update((7).to_bytes(4, "big"))
    for value in (bytes([1]) * 32, bytes([2]) * 32, bytes([3]) * 32,
                  bytes([4]) * 64, bytes([5]) * 16, b"id-1"):
        field(value)
    field(b"")
    return h.hexdigest()


def fixture():
    secret = hashlib.pbkdf2_hmac("sha1", b"com.whatsapp" + bytes([0, 255, 7]),
                                 bytes([9, 0, 2]), 128, 64)
    mac = hmac.new(secret, b"\x01\x02" + bytes([3]) * 16 + b"01234",
                   hashlib.sha1).digest()
    token_b64 = base64.b64encode(mac).decode()
    blob = history_blob()
    call_blob = b"".join(field_bytes(13, b"\x08\x01") for _ in range(1025))
    call_bytes_blob = field_bytes(13, bytes(128 * 1024 + 1))
    qr_noise = bytes([11]) * 32
    qr_identity = bytes([12]) * 32
    qr_secret = bytes([7]) * 32
    qr = ",".join(["synthetic,reference",
                   base64.b64encode(qr_noise).decode(),
                   base64.urlsafe_b64encode(qr_identity).decode().rstrip("="),
                   base64.b64encode(qr_secret).decode(), "1"])
    return {
        "sha1": [[d.hex(), hashlib.sha1(d).hexdigest()] for d in
                 (b"", b"abc", b"abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq",
                  bytes(range(256)) * 3)],
        "md5": [[d.hex(), hashlib.md5(d).hexdigest()] for d in
                (b"", b"abc", b"message digest",
                 b"abcdefghijklmnopqrstuvwxyz" * 4)],
        "hmac_sha1": [
            [bytes([0x0B]) * 20, b"Hi There"],
            [b"Jefe", b"what do ya want for nothing?"],
            [bytes([0xAA]) * 80, b"Test Using Larger Than Block-Size Key - Hash Key First"],
        ],
        "pbkdf2": [
            ["password", "salt", 1, 20,
             "0c60c80f961f0e71f3a9b524af6012062fe037a6"],
            ["password", "salt", 2, 20,
             "ea6c014dc72d6f8ccd1ed92ace1d41f0d8de8957"],
            ["password", "salt", 4096, 20,
             "4b007901b765489abead49d926f721d065a429c1"],
        ],
        "derive_secret_hex": secret.hex(),
        "token_base64": token_b64,
        "token_form": token_b64.replace("+", "%2B").replace("/", "%2F")
        .replace("=", "%3D"),
        "ios_token": "a767d4d0a67308a3122bbb255c77fc37",
        "base64": [[d.hex(), base64.b64encode(d).decode(),
                    base64.urlsafe_b64encode(d).decode(),
                    base64.urlsafe_b64encode(d).decode().rstrip("=")]
                   for d in (b"", b"f", b"fo", b"foo", b"\xfb\xff\xfe",
                             bytes(range(32)))],
        "base64_decode": [
            ["Zm9v", "666f6f"], ["Zm9vYg==", "666f6f62"],
            ["Zm9vYg", "666f6f62"], ["-_8=", "fbff"], ["-_8", "fbff"],
            ["+/8=", "fbff"], ["", ""], ["Zg==", "66"], ["Zg", "66"],
            ["not base64!", None], ["Z", None], ["Zm9vYg=", None],
            ["Zm9v====", None], ["Zm=v", None],
        ],
        "primary_errors": [
            ["ApprovalContinuationRequired",
             "pair-device approval requires a continuation"],
            ["UnsupportedPairingChallenge", "unsupported pairing challenge"],
            ["Authentication",
             "primary linking cryptographic authentication failed"],
            ["KeyDerivation", "primary linking key derivation failed"],
        ],
        "pairing_methods": [["QrCode", "qr-code"],
                            ["ShortcakeWithPasskeys",
                             "shortcake-with-passkeys"]],
        "challenge_kinds": [["PasskeyCreate", "passkey-create", 1],
                            ["Friction", "friction", 2]],
        "locations": [[0, 0, True], [90, 180, True], [-90, -180, True],
                      [90.5, 0, False], [0, 180.5, False], [-91, 0, False]],
        "timestamps": [[100, 100, True], [86500, 100, True],
                       [86501, 100, False], [0, 100, False],
                       [50, 100, True]],
        "qr": qr,
        "qr_bad": ["a,b,c", ",a,b,c,1",
                   "r,not_base64,not_base64,private-secret,1",
                   "x" * 8193],
        "pairing_codes": [["1234-5678", True], ["abcd-efgh", True],
                          ["ABCD1234", True], ["1234567", False],
                          ["123456789", False], ["ABCD123O", False],
                          ["ABCD123I", False], ["ABCD123U", False],
                          ["ABCD-123", False], ["", False]],
        "crockford": [[bytes([0, 0, 0, 0, 0]).hex(), "11111111"],
                      [bytes([255] * 5).hex(), "ZZZZZZZZ"],
                      [bytes([0x12, 0x34, 0x56, 0x78, 0x9A]).hex(),
                       None]],
        "pem_key_hex": hkdf_sha256(bytes([7]) * 32, bytes([8]) * 32,
                                   b"Canonical Ent Companion Nonce Encrypt",
                                   32).hex(),
        "next_index": [[0, [], 1], [4, [0, 4], 5], [2, [9, 1], 10],
                       [4294967295, [], None], [0, [4294967295], None]],
        "accounts": [
            [["15550000001@s.whatsapp.net"], True],
            [["15550000001@s.whatsapp.net", "1001@lid"], True],
            [[], False],
            [["15550000001@s.whatsapp.net", "15550000002@s.whatsapp.net"],
             False],
            [["15550000001:3@s.whatsapp.net"], False],
            [["120363000000000000@g.us"], False],
            [["15550000001@hosted"], False],
        ],
        "companions": [
            ["15550000001:3@s.whatsapp.net",
             ["15550000001@s.whatsapp.net"], True],
            ["1001:3@lid", ["15550000001@s.whatsapp.net", "1001@lid"], True],
            ["15550000001@s.whatsapp.net",
             ["15550000001@s.whatsapp.net"], False],
            ["15550000002:3@s.whatsapp.net",
             ["15550000001@s.whatsapp.net"], False],
            ["15550000001:3@hosted", ["15550000001@s.whatsapp.net"], False],
        ],
        "endpoint_paths": [["Exist", "/exist"], ["Code", "/code"],
                           ["Register", "/register"],
                           ["Challenge", "/challenge"],
                           ["Security", "/security"],
                           ["Consent", "/consent"]],
        "wire_errors": [
            ["SizeLimit", "registration data exceeds its byte or field budget"],
            ["DuplicateField", "duplicate registration field"],
            ["Crypto", "registration cryptographic provider failed"],
            ["InvalidServerKey",
             "registration peer key produces an all-zero agreement"],
            ["InvalidJson", "malformed registration JSON response"],
            ["InvalidChallenge", "malformed registration challenge encoding"],
        ],
        "age_statuses": [["Verified", "verified"], ["Declared", "declared"],
                         ["Supervised", "supervised"],
                         ["SupervisedApprovalPending",
                          "supervised_approval_pending"],
                         ["SupervisedApprovalDenied",
                          "supervised_approval_denied"],
                         ["Unknown", "unknown"]],
        "birth_dates": [[2024, 2, 29, True], [2023, 2, 29, False],
                        [2000, 2, 29, True], [1900, 2, 29, False],
                        [2024, 4, 31, False], [2024, 13, 1, False],
                        [2024, 0, 1, False], [2024, 1, 0, False],
                        [0, 1, 1, False], [10000, 1, 1, False],
                        [9999, 12, 31, True]],
        "methods": [["Sms", "sms"], ["Voice", "voice"],
                    ["WhatsApp", "wa_old"], ["Flash", "flash"],
                    ["Email", "email_otp"]],
        "platforms": [["Android", "Android", True, False],
                      ["AndroidBusiness", "SMBA", True, True],
                      ["Ios", "iOS", False, False],
                      ["IosBusiness", "SMB iOS", False, True]],
        "app_versions": [[[2, 24, 1], "2.24.1"],
                         [[2, 24, 1, 5], "2.24.1.5"],
                         [[2, 24], None], [[0, 24, 1], None],
                         [[2, 24, 1, 5, 9], None]],
        "common_form": form_expected_common(),
        "common_form_unpadded": form_expected_common(False),
        "common_form_ios": form_expected_common(True, True),
        "common_form_token": form_expected_common(True, False, True),
        "fingerprint_hex": fingerprint_expected(),
        "flash": [
            ["+1 (555) 010-1234", 6, None, "101234"],
            ["15550101234", 4, "(.*)555(.*)", "1234"],
            ["15550101234", 6, "(.*)999(.*)", "101234"],
            ["abc", 6, None, None],
            ["12345", 0, None, None],
            ["12345", 33, None, None],
            ["12345", 3, "bad-filter", None],
            ["123", 6, None, "123"],
        ],
        "wait_text": [["9", 9], ["-3", -3], ["0", 0], ["", None],
                      ["-", None], ["9x", None], ["+9", None],
                      ["99999999999999999999", None]],
        "statuses": [["ok", "Ok"], ["sent", "Sent"],
                     ["verified", "Verified"], ["fail", "Fail"],
                     ["future", "Unknown"]],
        "decisions": [
            # endpoint, status, reason, pending, blocked, challenge,
            # login, paa, expected code
            ["Code", "sent", "", None, False, False, True, None, "CodeSent"],
            ["Register", "ok", "", None, False, False, True, None,
             "Registered"],
            ["Challenge", "verified", "", None, False, False, False, None,
             "Registered"],
            ["Security", "sent", "", None, False, False, False, None,
             "Registered"],
            ["Exist", "ok", "", None, False, False, True, None,
             "AccountRecognized"],
            ["Exist", "sent", "", None, False, False, True, None, "Unknown"],
            ["Exist", "fail", "incorrect", None, False, False, False, None,
             "AccountKeysDiffer"],
            ["Consent", "ok", "", None, False, False, True, None,
             "Registered"],
            ["Consent", "ok", "", None, False, False, False, None,
             "Unknown"],
            ["Register", "fail", "", None, False, True, False, None,
             "ChallengeRequired"],
            ["Register", "fail", "two_factor_required", None, False, False,
             False, None, "PinRequired"],
            ["Register", "fail", "2FA_REQUIRED", None, False, False, False,
             None, "PinRequired"],
            ["Code", "fail", "too_recent", None, False, False, False, None,
             "RateLimited"],
            ["Code", "too_many", "", None, False, False, False, None,
             "RateLimited"],
            ["Code", "fail", "no_routes", None, False, False, False, None,
             "NoRoute"],
            ["Register", "ok", "new_rule", None, False, False, True, None,
             "Unknown"],
            ["Register", "future", "new_rule", None, False, False, False,
             None, "Unknown"],
            ["Register", "fail", "bad_code", None, False, False, False, None,
             "Rejected"],
            ["Register", None, "", None, False, False, False, None,
             "Unknown"],
            ["Register", "ok", "", None, True, False, True, None, "Blocked"],
            ["Consent", "fail", "blocked", None, False, False, False, None,
             "Blocked"],
            ["Register", "fail", "underage_blocked", None, False, False,
             False, None, "Blocked"],
            ["Register", "fail", "consent_minor", None, False, False, False,
             None, "ConsentRequired:ParentOrGuardian"],
            ["Register", "ok", "", "youth_consent", False, False, True,
             None, "ConsentRequired:ParentOrGuardian"],
            ["Register", "ok", "", "dob", False, False, True, None,
             "ConsentRequired:DateOfBirth"],
            ["Register", "ok", "", "app_store_age", False, False, True,
             None, "ConsentRequired:AppStoreAge"],
            ["Register", "ok", "consent", "other", False, False, True, None,
             "ConsentRequired:Unrecognized"],
            ["Register", "ok", "consent", None, False, False, True, None,
             "ConsentRequired:Unspecified"],
            ["Register", "ok", "", "other", False, False, True, None,
             "RequiredInput"],
            ["Consent", "ok", "", None, False, False, True, "wait",
             "RequiredInput"],
        ],
        "history_blob_hex": blob.hex(),
        "history_zlib_hex": zlib.compress(blob).hex(),
        "history_call_blob_hex": zlib.compress(call_blob).hex(),
        "history_call_bytes_hex": zlib.compress(call_bytes_blob).hex(),
        "varints": [
            ["00", 0, 1], ["7f", 127, 1], ["8001", 128, 2],
            ["ffffffff0f", 4294967295, 5],
            ["ffffffffffffffffff01", 18446744073709551615, 10],
            ["", None, None], ["80", None, None],
            ["ffffffffffffffffffff7f", None, None],
            ["8080808080808080808002", None, None],
        ],
        "tags": [[0, None], [8, [1, 0]], [10, [1, 2]], [4294967295,
                 [536870911, 7]], [4294967296, None]],
    }


def build_checks(fx):
    checks = []

    def add(kind, case, desc):
        checks.append({"kind": kind, "case": case, "desc": desc})

    for i in range(len(fx["sha1"])):
        add("10f.sha1", i, "sha1 digest vector")
    for i in range(len(fx["md5"])):
        add("10f.md5", i, "md5 digest vector")
    for i in range(len(fx["hmac_sha1"])):
        add("10f.hmac_sha1", i, "hmac sha1 vector")
    for i in range(len(fx["pbkdf2"])):
        add("10f.pbkdf2", i, "pbkdf2 hmac sha1 vector")
    add("10f.derive_secret", None, "android derive secret vector")
    add("10f.derive_secret_invalid", None, "android derive secret validation")
    add("10f.token_material", None, "android token material and token forms")
    add("10f.token_material_invalid", None, "android token material validation")
    add("10f.token_order", None, "android token certificate order")
    add("10f.ios_token", None, "ios registration token vector")
    add("10f.ios_token_invalid", None, "ios registration token validation")
    for i in range(len(fx["base64"])):
        add("10f.base64_encode", i, "base64 encode variants")
    for i in range(len(fx["base64_decode"])):
        add("10f.base64_decode", i, "base64 decode any engine")
    for i in range(len(fx["primary_errors"])):
        add("10f.primary_error", i, "primary link error taxonomy")
    add("10f.primary_error_payload", None, "primary link error payloads")
    for i in range(len(fx["pairing_methods"])):
        add("10f.pairing_method", i, "companion pairing method wire")
    for i in range(len(fx["challenge_kinds"])):
        add("10f.challenge_kind", i, "pairing challenge kind wire and bit")
    for i in range(len(fx["locations"])):
        add("10f.location", i, "pairing location validation")
    add("10f.challenge_models", None, "pairing challenge and completion models")
    add("10f.challenge_support", None, "pairing challenge support and response")
    add("10f.continuation", None, "pair-device continuation validation")
    for i in range(len(fx["timestamps"])):
        add("10f.pairing_timestamp", i, "pairing timestamp validation")
    add("10f.qr_parse", None, "companion qr parse")
    add("10f.qr_prefix", None, "companion qr deep link prefix")
    for i in range(len(fx["qr_bad"])):
        add("10f.qr_bad", i, "companion qr rejection")
    add("10f.qr_from_parts", None, "companion qr from parts")
    for i in range(len(fx["pairing_codes"])):
        add("10f.pairing_code", i, "companion pairing code parse")
    for i in range(len(fx["crockford"])):
        add("10f.crockford", i, "crockford code encoding")
    add("10f.pem", None, "pair device pem profile and key derivation")
    add("10f.identity_params", None, "primary identity parameter validation")
    for i in range(len(fx["next_index"])):
        add("10f.next_index", i, "next companion key index")
    for i in range(len(fx["accounts"])):
        add("10f.accounts", i, "primary account jid validation")
    for i in range(len(fx["companions"])):
        add("10f.companion_jid", i, "primary companion jid validation")
    add("10f.pending_companion", None, "pending and acknowledged companion")
    add("10f.remove_models", None, "primary remove companion models")
    add("10f.hello_model", None, "primary hello spec model")
    add("10f.code_notification_models", None, "companion code notification models")
    for i in range(len(fx["endpoint_paths"])):
        add("10f.endpoint_path", i, "registration endpoint path wire")
    for i in range(len(fx["wire_errors"])):
        add("10f.wire_error", i, "registration wire error taxonomy")
    add("10f.wire_error_payload", None, "registration wire error payloads")
    add("10f.form_encodings", None, "registration form byte encodings")
    add("10f.form_order", None, "registration form order and padding")
    add("10f.form_invalid", None, "registration form invalid fields")
    add("10f.form_limits", None, "registration form limits")
    for i in range(len(fx["birth_dates"])):
        add("10f.birth_date", i, "registration birth date validation")
    add("10f.birth_date_form", None, "registration birth date form")
    for i in range(len(fx["age_statuses"])):
        add("10f.age_status", i, "app store age status wire")
    add("10f.age_signal", None, "app store age signal form")
    add("10f.consent_answer", None, "registration consent answer fields")
    for i in range(len(fx["methods"])):
        add("10f.method", i, "verification method wire")
    for i in range(len(fx["platforms"])):
        add("10f.platform", i, "registration platform wire")
    for i in range(len(fx["app_versions"])):
        add("10f.app_version", i, "registration app version")
    add("10f.header_profile", None, "registration header profile")
    add("10f.header_profile_invalid", None, "registration header profile rejection")
    add("10f.request_headers", None, "registration request headers")
    add("10f.builder_validation", None, "registration builder validation")
    add("10f.common_form", None, "registration common form assembly")
    add("10f.common_form_variants", None, "registration common form variants")
    add("10f.context_fingerprint", None, "registration context fingerprint")
    add("10f.request_operations", None, "registration request operations")
    add("10f.request_consent", None, "registration consent operation")
    add("10f.http_finish", None, "registration http finish model")
    add("10f.material_policy", None, "registration material persistence policy")
    for i in range(len(fx["flash"])):
        add("10f.flash", i, "flash code from caller id")
    for i in range(len(fx["statuses"])):
        add("10f.response_status", i, "registration response status")
    add("10f.wait_hints", None, "registration wait hints")
    for i in range(len(fx["wait_text"])):
        add("10f.wait_text", i, "registration wait hint text parse")
    add("10f.delivery_hints", None, "registration delivery hints")
    add("10f.challenge_decode", None, "registration challenge decode")
    add("10f.wait_hint_seconds", None, "registration wait hint selection")
    for i in range(len(fx["decisions"])):
        add("10f.decision", i, "registration response decision")
    for i in range(len(fx["varints"])):
        add("10f.varint", i, "history protobuf varint")
    for i in range(len(fx["tags"])):
        add("10f.tag", i, "history protobuf tag")
    add("10f.skip_field", None, "history protobuf field skipping")
    add("10f.inflate", None, "history zlib inflate")
    add("10f.inflate_errors", None, "history inflate errors and ceiling")
    add("10f.extract_pushname", None, "history own pushname extraction")
    add("10f.extract_lid", None, "history lid mapping extraction")
    add("10f.extract_conversation", None, "history conversation extraction")
    add("10f.process_blob", None, "history process compressed blob")
    add("10f.process_retain", None, "history process retain blob")
    add("10f.process_call_budget", None, "history call record budget")
    add("10f.process_malformed", None, "history process malformed blob")
    add("10f.invariant.token_form", None, "token form encoding roundtrip shape")
    add("10f.invariant.form_encode_order", None, "form encode keeps declared order")
    add("10f.invariant.history_dedupe", None, "history extraction dedupes lid mappings")
    return checks


def main() -> int:
    fx = fixture()
    # Crockford expected for the third vector, computed from the alphabet.
    alphabet = "123456789ABCDEFGHJKLMNPQRSTVWXYZ"
    acc = int.from_bytes(bytes.fromhex(fx["crockford"][2][0]), "big")
    fx["crockford"][2][1] = "".join(
        alphabet[(acc >> (i * 5)) & 0x1F] for i in range(7, -1, -1))
    for row in fx["hmac_sha1"]:
        row.append(hmac.new(bytes(row[0]), row[1], hashlib.sha1).hexdigest())
        row[0] = bytes(row[0]).hex()
        row[1] = row[1].decode()
    write_json(CONTRACT / "fixtures" / "mobile_token_primary_wire_history.json",
               fx)
    data = json.loads((CONTRACT / "checks.json").read_text())
    base = [c for c in data["checks"] if not c["kind"].startswith("10f.")]
    new = build_checks(fx)
    checks = base + new
    for i, c in enumerate(checks):
        c["id"] = f"P10-{i + 1:03d}"
    slice_name = data.get("slice", "10a+10b+10c+10d")
    if "10f" not in slice_name:
        slice_name = slice_name + "+10f"
    write_json(CONTRACT / "checks.json",
               {"parcel": "parcel10", "slice": slice_name,
                "oracle_pin": ORACLE_PIN, "blood": "0.0.22",
                "count": len(checks), "checks": checks})
    lines = [f"# Parcel 10 slices {slice_name} sealed checks",
             "", f"{len(checks)} checks. Oracle pin `{ORACLE_PIN}`.", ""]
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
    print(f"sealed parcel10 slices {slice_name}: {len(checks)} "
          f"checks ({len(new)} in 10f), {len(entries)} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
