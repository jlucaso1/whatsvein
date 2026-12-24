#!/usr/bin/env python3
"""Slice 10d fixtures and checks: mobile, history-sync, media models.

Tables and rules transcribed from the whatsapp-rust oracle at
162a04aa152007cdb9f7fe817dfd8aa6381cc9d2: mobile/environment.rs,
mobile/registration.rs, mobile/session.rs pure models,
store/mobile_session.rs pure models, history_sync.rs pure models,
sync_engine/history.rs, download.rs/upload.rs/media_retry.rs pure
models. Expected values are computed here, independently of the
Blood candidate. The Rust oracle was read, not executed.
"""

from __future__ import annotations

import hashlib


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def environment_binding(id_, url, host, port, reg_key, noise_root):
    h = hashlib.sha256()
    h.update(b"whatsapp-rust/mobile-environment/v1")
    for field in (id_.encode(), url.encode(), host.encode()):
        h.update(len(field).to_bytes(8, "big"))
        h.update(field)
    h.update(port.to_bytes(2, "big"))
    h.update(bytes([reg_key]) * 32)
    h.update(bytes([noise_root]) * 32)
    return h.hexdigest()


def dedupe_lid(mappings):
    # Transcription of dedupe_lid_mappings: bulk outranks conversation,
    # first wins within a source, conflicts on lid or phone collapse.
    by_lid, by_phone, drop = {}, {}, [False] * len(mappings)
    for i, m in enumerate(mappings):
        lid_match = by_lid.get(m["lid"])
        phone_match = by_phone.get(m["phone_number"])
        if phone_match == lid_match:
            phone_match = None
        conflicts = [c for c in (lid_match, phone_match) if c is not None]
        if any(m["source"] != "Bulk" or mappings[k]["source"] != "Conversation"
               for k in conflicts):
            drop[i] = True
            continue
        for k in conflicts:
            drop[k] = True
            by_lid.pop(mappings[k]["lid"], None)
            by_phone.pop(mappings[k]["phone_number"], None)
        by_lid[m["lid"]] = i
        by_phone[m["phone_number"]] = i
    return [m for i, m in enumerate(mappings) if not drop[i]]


MEDIA_TYPES = [
    # variant, app_info, mms_type, upload_path, encrypted, sidecar
    ("Image", "WhatsApp Image Keys", "image", "/mms/image", True, False),
    ("Video", "WhatsApp Video Keys", "video", "/mms/video", True, True),
    ("Audio", "WhatsApp Audio Keys", "audio", "/mms/audio", True, True),
    ("Document", "WhatsApp Document Keys", "document", "/mms/document", True, False),
    ("History", "WhatsApp History Keys", "md-msg-hist", "/mms/md-msg-hist", True, False),
    ("AppState", "WhatsApp App State Keys", "md-app-state", "/mms/md-app-state", True, False),
    ("Sticker", "WhatsApp Image Keys", "image", "/mms/image", True, False),
    ("StickerPack", "WhatsApp Sticker Pack Keys", "sticker-pack", "/mms/sticker-pack", True, False),
    ("StickerPackThumbnail", "WhatsApp Sticker Pack Thumbnail Keys", "thumbnail-sticker-pack", "/mms/thumbnail-sticker-pack", True, False),
    ("LinkThumbnail", "WhatsApp Link Thumbnail Keys", "thumbnail-link", "/mms/thumbnail-link", True, False),
    ("ProductCatalogImage", "WhatsApp Image Keys", "product-catalog-image", "/product/image", False, False),
    ("GroupHistory", "Group History", "group-history", "/mms/group-history", True, False),
    ("MusicArtwork", "WhatsApp Music Artwork Keys", "music-artwork", "/mms/music-artwork", True, False),
    ("NewsletterMusicArtwork", "WhatsApp Music Artwork Keys", "newsletter-music-artwork", "/mms/newsletter-music-artwork", False, False),
    ("Ptt", "WhatsApp Audio Keys", "audio", "/mms/audio", True, True),
    ("Gif", "WhatsApp Video Keys", "video", "/mms/video", True, True),
    ("ChatWallpaperImage", "WhatsApp Chat Wallpaper Keys", "chat-wallpaper-image", "/mms/chat-wallpaper-image", True, False),
]


def fixture_10d():
    env = {
        "id": "fixture",
        "url": "http://mock.test/v2",
        "host": "mock.test",
        "port": 4443,
        "reg_key_byte": 1,
        "noise_root_byte": 2,
    }
    env["binding_hex"] = environment_binding(
        env["id"], env["url"], env["host"], env["port"], 1, 2)
    env["binding_other_port_hex"] = environment_binding(
        env["id"], env["url"], env["host"], 4444, 1, 2)
    env["binding_other_key_hex"] = environment_binding(
        env["id"], env["url"], env["host"], 4443, 3, 2)
    lid_cases = [
        [{"phone_number": "15550000001", "lid": "1001", "source": "Conversation"},
         {"phone_number": "15550000002", "lid": "1001", "source": "Bulk"}],
        [{"phone_number": "15550000001", "lid": "1001", "source": "Bulk"},
         {"phone_number": "15550000002", "lid": "1001", "source": "Conversation"}],
        [{"phone_number": "15550000001", "lid": "1001", "source": "Bulk"},
         {"phone_number": "15550000001", "lid": "1002", "source": "Bulk"}],
        [{"phone_number": "15550000001", "lid": "1001", "source": "Conversation"},
         {"phone_number": "15550000001", "lid": "1002", "source": "Bulk"},
         {"phone_number": "15550000003", "lid": "1003", "source": "Conversation"}],
        [{"phone_number": "15550000001", "lid": "1001", "source": "Conversation"},
         {"phone_number": "15550000002", "lid": "1002", "source": "Conversation"},
         {"phone_number": "15550000003", "lid": "1001", "source": "Bulk"}],
        [],
    ]
    return {
        "config_errors": [
            ["InvalidEnvironment", "invalid mobile environment identifier"],
            ["InvalidRegistrationEndpoint", "invalid mobile registration endpoint"],
            ["InvalidTcpEndpoint", "invalid mobile TCP endpoint"],
            ["InvalidTrust", "mobile trust keys must not be all zero"],
            ["EnvironmentMismatch",
             "mobile session belongs to another environment or trust configuration"],
        ],
        "registration_endpoints": [
            # url, allow_http, ok
            ["https://registration.test/v2", False, True],
            ["http://mock.test/v2", False, False],
            ["http://mock.test/v2", True, True],
            ["http://barback:8080/v2", True, True],
            ["HTTPS://registration.test/v2", False, True],
            ["https://user:secret@host/v2", False, False],
            ["https://host/v2?token=secret", False, False],
            ["https://host/v2#fragment", False, False],
            ["https://host:0/v2", False, False],
            ["https://host:/v2", False, False],
            ["https://host:65536/v2", False, False],
            ["https://host:443/v2", False, True],
            ["relative/path", False, False],
            ["https:///v2", False, False],
            ["https://[v1.fixture]/v2", False, False],
            ["https://fixture%2etest/v2", False, False],
            ["https://fixture!name/v2", False, False],
            ["https://bartender_mobile/v2", False, True],
            ["https://fixture.test./v2", False, True],
            ["https://127.0.0.1/v2", False, True],
            ["https://[::1]/v2", False, True],
            ["https://[::1]:8443/v2", False, True],
            ["ftp://host/v2", True, False],
        ],
        "tcp_endpoints": [
            ["mock.test", 4443, True],
            ["barback", 443, True],
            ["bartender_mobile", 443, True],
            ["fixture.test.", 443, True],
            ["127.0.0.1", 443, True],
            ["[::1]", 443, True],
            ["", 443, False],
            ["host:443", 443, False],
            ["https://host", 443, False],
            ["host/path", 443, False],
            ["host\n", 443, False],
            ["[v1.fixture]", 443, False],
            ["fixture%2etest", 443, False],
            ["fixture!name", 443, False],
            ["mock.test", 0, False],
            ["mock.test", 65536, False],
        ],
        "environment": env,
        "environment_ids": [
            ["fixture", True], ["a-1_.x", True], ["", False],
            ["has space", False], ["slash/id", False],
            ["x" * 128, True], ["x" * 129, False],
        ],
        "registration_identity_hex": sha256_hex(
            b"whatsapp-rust/mobile-registration-identity/v1"
            + bytes([3]) * 32 + bytes([4]) * 32),
        "attempt_context_hex": sha256_hex(
            b"whatsapp-rust/mobile-registration-attempt/v2"
            + bytes.fromhex(env["binding_hex"])
            + bytes.fromhex(sha256_hex(
                b"whatsapp-rust/mobile-registration-identity/v1"
                + bytes([3]) * 32 + bytes([4]) * 32))
            + bytes([7]) * 32),
        "operations": ["CheckAccount", "RequestCode", "SubmitCode",
                       "SubmitChallenge", "SubmitPin", "SubmitConsent"],
        "consent": [
            ["DateOfBirth", "date_of_birth"],
            ["AppStoreAge", "app_store_age"],
            ["ParentOrGuardian", "parent_or_guardian"],
            ["Unspecified", "unspecified"],
            ["Unrecognized", "unrecognized"],
        ],
        "registration_errors": [
            ["InvalidPolicy", "invalid mobile registration policy"],
            ["InvalidCheckpoint", "invalid registration checkpoint"],
            ["EnvironmentMismatch",
             "registration checkpoint belongs to another environment"],
            ["IdentityMismatch",
             "registration checkpoint belongs to different identity keys"],
            ["InvalidTransition",
             "registration operation is not allowed in the current stage"],
            ["AttemptLimit", "registration attempt budget exhausted"],
            ["Cooldown", "registration cooldown has not elapsed"],
            ["StaleCompletion", "registration completion is stale"],
            ["TimestampOverflow", "registration timestamp overflow"],
            ["ClockMovedBackwards", "registration clock moved backwards"],
        ],
        "allows": [
            # stage code, operation, allowed (consent stage uses DateOfBirth)
            ["Ready", "CheckAccount", True],
            ["Ready", "RequestCode", True],
            ["Ready", "SubmitCode", False],
            ["AwaitingCode", "SubmitCode", True],
            ["AwaitingCode", "RequestCode", True],
            ["AwaitingCode", "CheckAccount", False],
            ["AwaitingChallenge", "SubmitChallenge", True],
            ["AwaitingChallenge", "SubmitPin", False],
            ["AwaitingPin", "SubmitPin", True],
            ["AwaitingConsent", "SubmitConsent", True],
            ["Verified", "CheckAccount", False],
            ["Registered", "RequestCode", False],
            ["Rejected", "RequestCode", False],
        ],
        "session_errors": [
            ["MissingClock", "mobile sessions require a host-supplied clock"],
            ["MalformedClock",
             "mobile session clock returned an invalid calendar reading"],
            ["InvalidVersion", "invalid mobile application version"],
            ["InvalidUsername", "invalid mobile primary account identifier"],
            ["InvalidDevice",
             "mobile device number does not match the selected session"],
            ["InvalidKeyMaterial", "invalid or reused Noise key material"],
            ["InvalidTrust", "invalid mobile Noise trust root"],
            ["SizeLimit", "mobile handshake input exceeds its size budget"],
            ["ExpiredCertificate", "mobile server certificate has expired"],
        ],
        "platforms": [
            ["Android", "ANDROID", "ANDROID_PHONE"],
            ["AndroidBusiness", "SMB_ANDROID", "ANDROID_PHONE"],
            ["Ios", "IOS", "IOS_PHONE"],
            ["IosBusiness", "SMB_IOS", "IOS_PHONE"],
        ],
        "app_versions": [
            ["2.24.1", [2, 24, 1]],
            ["2.24.1.5", [2, 24, 1, 5]],
            ["2.24.1.5.9", [2, 24, 1, 5, 9]],
            ["02.024.001", [2, 24, 1]],
            ["2.24", None],
            ["0.24.1", None],
            ["2.24.1.5.9.3", None],
            ["2..1", None],
            ["2.24.x", None],
            ["", None],
            ["2.24.4294967296", None],
            ["2.24." + "1" * 62, None],
        ],
        "companion_binding_hex": sha256_hex(
            b"whatsapp-rust/mobile-companion-installation/v1"
            + bytes([1]) + (8).to_bytes(8, "big") + b"phone-id"
            + bytes([0])),
        "stored_platforms": [
            ["Android", "android"], ["AndroidBusiness", "android_business"],
            ["Ios", "ios"], ["IosBusiness", "ios_business"],
        ],
        "stored_roles": [["Primary", "primary"], ["Companion", "companion"]],
        "primary_pn": [
            ["15550000001@s.whatsapp.net", True],
            ["15550000001:3@s.whatsapp.net", False],
            ["015550000001@s.whatsapp.net", False],
            ["1234567890123456@s.whatsapp.net", False],
            ["15550000001@lid", False],
            ["15550000001@hosted", False],
            ["abc@s.whatsapp.net", False],
        ],
        "companion_pn": [
            ["15550000001:3@s.whatsapp.net", True],
            ["15550000001:255@s.whatsapp.net", True],
            ["15550000001:256@s.whatsapp.net", False],
            ["15550000001@s.whatsapp.net", False],
            ["15550000001:99@s.whatsapp.net", False],
            ["15550000001:3@hosted", False],
            ["015550000001:3@s.whatsapp.net", False],
        ],
        "history_errors": [
            ["DecompressionError", "Failed to decompress history sync data: io-x"],
            ["ProtobufDecodeError", "Failed to decode HistorySync protobuf: pb-x"],
            ["MalformedProtobuf", "Malformed protobuf: bad-x"],
            ["UnreadConversations",
             "remainder() called with unread conversations still in the stream"],
        ],
        "lid_dedupe": [
            {"input": case, "expected": dedupe_lid(case)} for case in lid_cases
        ],
        "pushname_ids": [
            ["15550000001", "15550000001", True],
            ["15550000001@s.whatsapp.net", "15550000001", True],
            ["15550000001@c.us", "15550000001", True],
            ["15550000001@hosted", "15550000001", True],
            ["15550000001:3@s.whatsapp.net", "15550000001", True],
            ["15550000002@s.whatsapp.net", "15550000001", False],
            ["15550000001@lid", "15550000001", False],
            ["15550000002", "15550000001", False],
            ["not a jid@unknown.example", "15550000001", False],
        ],
        "media_types": [
            {"variant": v, "app_info": a, "mms_type": m, "upload_path": u,
             "encrypted": e, "sidecar": s}
            for v, a, m, u, e, s in MEDIA_TYPES
        ],
        "preparation_errors": [
            ["InvalidMediaKeyLength", "media_key must contain 32 bytes"],
            ["InvalidPlaintextHashLength", "file_sha256 must contain 32 bytes"],
            ["InvalidEncryptedHashLength", "file_enc_sha256 must contain 32 bytes"],
            ["RequiresPlaintext", "this media type requires plaintext metadata"],
            ["RequiresEncryption", "this media type requires encrypted metadata"],
            ["MissingMediaKey", "Missing media_key for encrypted media"],
            ["MissingPlaintextHash", "Missing file_sha256 for unencrypted media"],
            ["MissingEncryptedHash", "Missing file_enc_sha256"],
            ["MissingDirectPath", "Missing direct_path"],
            ["InvalidRouteHost", "Invalid media route host"],
            ["InvalidRoutePort", "Invalid media route port"],
            ["InvalidDirectPath", "Invalid media direct path"],
            ["InvalidDirectPathPort", "Invalid media direct path port"],
            ["OriginChanged", "Media direct path changes the route origin"],
            ["InvalidQuery", "Invalid media query"],
            ["InvalidUrl", "Invalid media download URL"],
            ["UntrustedStaticUrl",
             "Static media URL is outside the permitted HTTPS CDN origins"],
        ],
        "decryption_errors": [
            ["PayloadTooShort", "downloaded file is too short to contain MAC"],
            ["InvalidMac", "invalid MAC signature"],
            ["EncryptedSha256Mismatch",
             "SHA-256 mismatch for encrypted media bytes"],
            ["PlaintextSha256Mismatch",
             "SHA-256 mismatch for decrypted media bytes"],
            ["InvalidFinalMediaSize", "invalid final media size"],
            ["EmptyPlaintext", "empty plaintext after decrypt"],
            ["InvalidPkcs7Padding", "invalid PKCS7 padding"],
            ["BadPkcs7PaddingBytes", "bad PKCS7 padding bytes"],
            ["HmacInit", "failed to initialize HMAC"],
            ["PlaintextHashMismatch", "SHA-256 mismatch for plaintext media"],
        ],
        "retry_errors": [
            ["InvalidIv", "Invalid IV length"],
            ["MissingId", "notification missing 'id' attribute"],
            ["MissingEncrypt", "notification has neither <error> nor <encrypt> child"],
            ["MissingCiphertext", "missing enc_p in encrypt node"],
            ["MissingIv", "missing enc_iv in encrypt node"],
            ["MissingStanzaId",
             "encrypted media retry notification missing stanza ID"],
            ["MissingDirectPath", "SUCCESS result but no directPath"],
        ],
        "retry_codes": [[2, "NotFound"], [3, "DecryptionError"],
                        [0, "GeneralError"], [1, "GeneralError"],
                        [-1, "GeneralError"], [99, "GeneralError"]],
        "encrypted_len": [[0, 26], [1, 26], [15, 26], [16, 42],
                          [1000, 1018], [65536, 65562]],
    }


def checks_10d(fx, add):
    for i, c in enumerate(fx["config_errors"]):
        add("10d.config_error", i, f"mobile config error {c[0]}")
    for i, c in enumerate(fx["registration_endpoints"]):
        add("10d.registration_endpoint", i, f"registration endpoint {c[0]!r}")
    for i, c in enumerate(fx["tcp_endpoints"]):
        add("10d.tcp_endpoint", i, f"tcp endpoint {c[0]!r}:{c[1]}")
    add("10d.trust", None, "mobile trust zero key rejection")
    add("10d.environment_binding", None, "environment binding digest")
    add("10d.environment_bound", None, "bound value environment check")
    for i, c in enumerate(fx["environment_ids"]):
        add("10d.environment_id", i, f"environment id {c[0]!r}")
    add("10d.registration_identity", None, "registration identity digest")
    for i, c in enumerate(fx["operations"]):
        add("10d.operation", i, f"registration operation {c}")
    for i, c in enumerate(fx["consent"]):
        add("10d.consent", i, f"consent requirement {c[0]}")
    add("10d.policy", None, "registration policy validation")
    for i, c in enumerate(fx["registration_errors"]):
        add("10d.registration_error", i, f"registration error {c[0]}")
    for i, c in enumerate(fx["allows"]):
        add("10d.allows", i, f"allows {c[0]} {c[1]}")
    for name in ("happy", "retry_cooldown", "attempt_limit", "expire_unknown",
                 "abandon", "external_code", "consent_flow", "restore_inflight",
                 "restore_invalid", "stale_and_clock", "overflow",
                 "pending_consent_token"):
        add("10d.workflow", name, f"registration workflow {name}")
    for i, c in enumerate(fx["session_errors"]):
        add("10d.session_error", i, f"mobile session error {c[0]}")
    for i, c in enumerate(fx["platforms"]):
        add("10d.platform", i, f"mobile platform {c[0]}")
    for i, c in enumerate(fx["app_versions"]):
        add("10d.app_version", i, f"app version {c[0]!r}")
    add("10d.device_profile", None, "mobile device profile validation")
    add("10d.companion_binding", None, "companion installation binding")
    add("10d.login_options", None, "mobile login options validation")
    add("10d.prologue_trust_expiry", None, "noise prologue and cert expiry")
    for i, c in enumerate(fx["stored_platforms"]):
        add("10d.stored_platform", i, f"stored platform {c[0]}")
    for i, c in enumerate(fx["stored_roles"]):
        add("10d.stored_role", i, f"stored role {c[0]}")
    add("10d.session_binding", None, "mobile session binding validation")
    for i, c in enumerate(fx["primary_pn"]):
        add("10d.primary_pn", i, f"primary pn {c[0]}")
    for i, c in enumerate(fx["companion_pn"]):
        add("10d.companion_pn", i, f"companion pn {c[0]}")
    for i, c in enumerate(fx["history_errors"]):
        add("10d.history_error", i, f"history sync error {c[0]}")
    add("10d.history_constants", None, "history sync constants and result")
    for i in range(len(fx["lid_dedupe"])):
        add("10d.lid_dedupe", i, "lid mapping dedupe")
    add("10d.secret_bytes", None, "secret bytes inline and heap")
    add("10d.history_records", None, "history secret and tc token records")
    for i, c in enumerate(fx["pushname_ids"]):
        add("10d.pushname_id", i, f"pushname id {c[0]!r}")
    add("10d.pushname_sentinel", None, "pushname absent sentinel")
    add("10d.visitor_effect", None, "history visitor service effect")
    add("10d.history_admission", None, "history recovery admission publication")
    add("10d.history_activity", None, "history activity accounting")
    for i, c in enumerate(fx["media_types"]):
        add("10d.media_type", i, f"media type {c['variant']}")
    for i, c in enumerate(fx["preparation_errors"]):
        add("10d.preparation_error", i, f"download preparation error {c[0]}")
    for i, c in enumerate(fx["decryption_errors"]):
        add("10d.decryption_error", i, f"media decryption error {c[0]}")
    add("10d.media_decryption_mode", None, "media decryption mode debug")
    add("10d.media_route", None, "media hosts and route")
    for i, c in enumerate(fx["encrypted_len"]):
        add("10d.encrypted_len", i, f"encrypted len {c[0]}")
    add("10d.encrypted_records", None, "encrypted media records and errors")
    for i, c in enumerate(fx["retry_errors"]):
        add("10d.retry_error", i, f"media retry error {c[0]}")
    for i, c in enumerate(fx["retry_codes"]):
        add("10d.retry_code", i, f"media retry error code {c[0]}")
    add("10d.retry_result", None, "media retry result mapping and debug")
    add("10d.retry_stanza_id", None, "media retry stanza id binding")
    add("10d.invariant.media_paths", None, "media upload path matches mms type")
    add("10d.invariant.workflow_budget", None, "workflow budget never refunds")
