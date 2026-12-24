#!/usr/bin/env python3
"""Append sealed parcel 10 slice 10e fixtures and checks, then reseal.

Provenance: rules and tables transcribed from the whatsapp-rust oracle
at 162a04aa152007cdb9f7fe817dfd8aa6381cc9d2 (wacore/src/send/
classify.rs, encrypt.rs, resolved_devices.rs, dm.rs, group.rs,
peer.rs, status.rs, chat_theme.rs, wacore/src/types/message.rs,
wacore/src/store/ab_props.rs, wacore/src/client_profile.rs, and
client-payload assembly in wacore/src/store/device.rs with the
ClientPayload and DeviceProps field numbers from
waproto/src/whatsapp.proto). The oracle was read, not executed.
Expected values are computed here from those rules, independently of
the Blood candidate. Run after seal.py and seal10b.py; idempotent
(10e checks are stripped and re-added after the earlier slices, whose
check entries stay byte-identical).
"""

from __future__ import annotations

import hashlib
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


CLASSIFIED = [
    "ephemeral_message", "view_once_message", "view_once_message_v2",
    "view_once_message_v2_extension", "document_with_caption_message",
    "group_mentioned_message", "bot_invoke_message",
    "associated_child_message", "poll_creation_option_image_message",
    "event_cover_image", "group_status_message",
    "group_status_message_v2", "group_status_mention_message",
    "status_add_yours", "status_mention_message", "question_message",
    "question_reply_message", "spoiler_message",
    "lottie_sticker_message", "audio_sticker_message",
    "limit_sharing_message", "newsletter_admin_profile_message",
    "newsletter_admin_profile_message_v2", "poll_creation_message_v4",
    "bot_forwarded_message",
]
HISTORY = CLASSIFIED + [
    "edited_message", "bot_task_message",
    "newsletter_admin_profile_status_message",
    "bot_platform_registration_success_message",
    "device_sent_message", "comment_message",
]


def proto(fields=(), wrappers=(), **slots):
    out = {"fields": list(fields),
           "wrappers": [[f, inner] for f, inner in wrappers]}
    out.update(slots)
    return out


def stanza_cases():
    text_fields = [
        "conversation", "protocol_message", "keep_in_chat_message",
        "edited_message", "pin_in_chat_message", "interactive_message",
        "template_button_reply_message", "request_phone_number_message",
        "enc_comment_message", "newsletter_admin_invite_message",
        "newsletter_follower_invite_message_v2",
        "message_history_notice", "album_message",
        "rich_response_message", "request_payment_message",
        "send_payment_message", "payment_invite_message",
        "decline_payment_request_message",
        "cancel_payment_request_message",
        "poll_result_snapshot_message", "poll_result_snapshot_message_v3",
    ]
    cases = [
        (proto(["reaction_message"]), "reaction"),
        (proto(["enc_reaction_message"]), "reaction"),
        (proto(["event_message"]), "event"),
        (proto(["enc_event_response_message"]), "event"),
        (proto(["poll_creation_message"]), "poll"),
        (proto(["poll_creation_message_v2"]), "poll"),
        (proto(["poll_creation_message_v3"]), "poll"),
        (proto(["poll_creation_message_v5"]), "poll"),
        (proto(["poll_update_message"]), "poll"),
        (proto(["image_message"]), "media"),
        (proto([]), "media"),
        (proto(["extended_text_message"]), "text"),
        (proto(["extended_text_message"], matched_text="https://x.test"),
         "media"),
        (proto(["extended_text_message"], matched_text="   "), "text"),
        (proto(["protocol_message"], protocol_type="ChatThemeSetting"),
         "media"),
        (proto(["secret_encrypted_message"],
               secret_enc_type="EventEdit"), "event"),
        (proto(["secret_encrypted_message"],
               secret_enc_type="MessageEdit"), "text"),
        (proto(["secret_encrypted_message"],
               secret_enc_type="PollEdit"), "poll"),
        (proto(["secret_encrypted_message"],
               secret_enc_type="PollAddOption"), "poll"),
        (proto(["secret_encrypted_message"],
               secret_enc_type="UnknownKind"), "media"),
        # Reaction wins over poll and text; event wins over poll.
        (proto(["reaction_message", "poll_creation_message",
                "conversation"]), "reaction"),
        (proto(["event_message", "poll_creation_message"]), "event"),
        (proto(["poll_creation_message", "conversation"]), "poll"),
        # Wrapped content decides, including bot-forwarded.
        (proto(wrappers=[("ephemeral_message",
                          proto(["reaction_message"]))]), "reaction"),
        (proto(wrappers=[("bot_forwarded_message",
                          proto(["image_message"]))]), "media"),
        (proto(wrappers=[("bot_forwarded_message",
                          proto(["conversation"]))]), "text"),
        (proto(wrappers=[("device_sent_message",
                          proto(["poll_creation_message"]))]), "poll"),
        # An empty bot-forwarded wrapper stays and answers text.
        (proto(wrappers=[("bot_forwarded_message", None)]), "text"),
        # Edited is not unwrapped; the wrapper itself is text.
        (proto(wrappers=[("edited_message",
                          proto(["image_message"]))]), "text"),
    ]
    cases += [(proto([f]), "text") for f in text_fields]
    return [{"msg": m, "expect": e} for m, e in cases]


def media_cases():
    cases = [
        (proto(["image_message"]), "image"),
        (proto(["video_message"]), "video"),
        (proto(["video_message"], video_gif_playback=True), "gif"),
        (proto(["video_message"], video_gif_playback=False), "video"),
        (proto(["ptv_message"]), "ptv"),
        (proto(["audio_message"]), "audio"),
        (proto(["audio_message"], audio_ptt=True), "ptt"),
        (proto(["document_message"]), "document"),
        (proto(["sticker_message"]), "sticker"),
        (proto(["sticker_pack_message"]), "sticker_pack"),
        (proto(["location_message"]), "location"),
        (proto(["location_message"], location_is_live=True),
         "livelocation"),
        (proto(["live_location_message"]), "livelocation"),
        (proto(["contact_message"]), "vcard"),
        (proto(["contacts_array_message"]), "contact_array"),
        (proto(["extended_text_message"], matched_text="x.test"), "url"),
        (proto(["extended_text_message"], matched_text="  "), None),
        (proto(["group_invite_message"]), "url"),
        (proto(["list_message"]), "list"),
        (proto(["list_response_message"]), "list_response"),
        (proto(["buttons_response_message"]), "buttons_response"),
        (proto(["order_message"]), "order"),
        (proto(["product_message"]), "product"),
        (proto(["interactive_response_message"]), "native_flow_response"),
        (proto(["message_history_bundle"]), "group_history"),
        (proto(["buttons_message"]), None),
        (proto(["conversation"]), None),
        (proto(["protocol_message"], protocol_type="ChatThemeSetting"),
         "chat_theme"),
        # Lottie is terminal before unwrap, also behind bot-forwarded.
        (proto(wrappers=[("lottie_sticker_message",
                          proto(["image_message"]))]), "sticker"),
        (proto(wrappers=[("bot_forwarded_message", proto(
            wrappers=[("lottie_sticker_message",
                       proto(["image_message"]))]))]), "sticker"),
        (proto(wrappers=[("ephemeral_message",
                          proto(["video_message"],
                                video_gif_playback=True))]), "gif"),
        # Image wins over video.
        (proto(["image_message", "video_message"]), "image"),
    ]
    return [{"msg": m, "expect": e} for m, e in cases]


def meta_cases():
    cases = [
        (proto(["poll_creation_message"]),
         '<meta polltype="creation"/>'),
        (proto(["poll_creation_message_v3"]),
         '<meta polltype="creation"/>'),
        # v5 creation carries no polltype meta in the oracle list.
        (proto(["poll_creation_message_v5"]), None),
        (proto(["poll_update_message"], poll_update_vote=True),
         '<meta polltype="vote"/>'),
        (proto(["poll_update_message"]), None),
        (proto(["event_message"]), '<meta event_type="creation"/>'),
        (proto(["enc_event_response_message"]),
         '<meta event_type="response"/>'),
        (proto(["secret_encrypted_message"],
               secret_enc_type="EventEdit"),
         '<meta event_type="edit"/>'),
        (proto(["secret_encrypted_message"],
               secret_enc_type="PollEdit"), None),
        (proto(["protocol_message"], member_label_set=True,
               member_label="crew"),
         '<meta appdata="member_tag" tag_reason="user_update"/>'),
        (proto(["protocol_message"], member_label_set=True,
               member_label=""),
         '<meta appdata="member_tag" tag_reason="user_delete"/>'),
        (proto(["protocol_message"], member_label_set=True),
         '<meta appdata="member_tag" tag_reason="user_delete"/>'),
        (proto(["image_message"], image_view_once=True),
         '<meta view_once="true"/>'),
        (proto(["image_message"], image_view_once=False), None),
        (proto(wrappers=[("view_once_message",
                          proto(["video_message"]))]),
         '<meta view_once="true"/>'),
        # A view-once wrapper without a media leaf is no meta.
        (proto(wrappers=[("view_once_message",
                          proto(["conversation"]))]), None),
        (proto(wrappers=[("view_once_message_v2_extension",
                          proto(["ptv_message"]))]),
         '<meta view_once="true"/>'),
        # Inline precedence: image false beats video true.
        (proto(["image_message", "video_message"],
               image_view_once=False, video_view_once=True), None),
        # Video present without the flag beats audio true.
        (proto(["video_message", "audio_message"],
               audio_view_once=True), None),
        (proto(["audio_message"], audio_view_once=True),
         '<meta view_once="true"/>'),
        (proto(["conversation"]), None),
        (proto([]), None),
        # First unwrapped decides primary; leaf decides media.
        (proto(wrappers=[("ephemeral_message", proto(
            ["poll_creation_message"],
            wrappers=[("view_once_message",
                       proto(["image_message"]))]))]),
         '<meta polltype="creation" view_once="true"/>'),
        # An empty wrapper yields no metadata at all.
        (proto(wrappers=[("ephemeral_message", None)]), None),
        (proto(wrappers=[("device_sent_message", None)]), None),
    ]
    return [{"msg": m, "expect": e} for m, e in cases]


def hide_cases():
    yes = [
        proto(["reaction_message"]), proto(["enc_reaction_message"]),
        proto(["pin_in_chat_message"]), proto(["keep_in_chat_message"]),
        proto(["enc_event_response_message"]),
        proto(["poll_update_message"], poll_update_vote=True),
        proto(["message_history_notice"]),
        proto(["conditional_reveal_message"]),
        proto(["secret_encrypted_message"], secret_enc_type="EventEdit"),
        proto(["secret_encrypted_message"], secret_enc_type="PollEdit"),
        proto(["secret_encrypted_message"],
              secret_enc_type="PollAddOption"),
        proto(["protocol_message"],
              protocol_type="EphemeralSyncResponse"),
        proto(["protocol_message"],
              protocol_type="GroupMemberLabelChange"),
        proto(["protocol_message"], protocol_type="ChatThemeSetting"),
        proto(["protocol_message"], protocol_type="MessageUnschedule"),
        proto(["protocol_message"], protocol_edited_message=True),
        proto(wrappers=[("edited_message", proto(["conversation"]))]),
        proto(wrappers=[("ephemeral_message",
                          proto(["reaction_message"]))]),
    ]
    no = [
        proto(["conversation"]), proto(["image_message"]),
        proto(["poll_update_message"]),
        proto(["secret_encrypted_message"],
              secret_enc_type="MessageEdit"),
        proto(["protocol_message"], protocol_type="Revoke"),
        proto([]),
    ]
    return ([{"msg": m, "expect": True} for m in yes]
            + [{"msg": m, "expect": False} for m in no])


def edit_infer_cases():
    cases = [
        (proto(["pin_in_chat_message"]), "2"),
        (proto(wrappers=[("edited_message", proto(["conversation"]))]),
         "1"),
        (proto(["protocol_message"],
               protocol_type="MessageUnschedule"), "7"),
        (proto(["protocol_message"], protocol_type="Revoke",
               protocol_key_from_me=True), "7"),
        (proto(["protocol_message"], protocol_type="Revoke",
               protocol_key_from_me=False), "8"),
        (proto(["protocol_message"], protocol_type="Revoke"), "8"),
        (proto(["protocol_message"], protocol_type="MessageEdit"), "1"),
        (proto(["protocol_message"], protocol_edited_message=True), "1"),
        (proto(["secret_encrypted_message"],
               secret_enc_type="MessageEdit"), "1"),
        (proto(["secret_encrypted_message"],
               secret_enc_type="EventEdit"), "1"),
        (proto(["secret_encrypted_message"],
               secret_enc_type="PollEdit"), None),
        (proto(["reaction_message"], reaction_text=""), "7"),
        (proto(["reaction_message"], reaction_text="x"), None),
        (proto(["keep_in_chat_message"], keep_key_from_me=True,
               keep_undo=True), "7"),
        (proto(["keep_in_chat_message"], keep_key_from_me=False,
               keep_undo=True), None),
        (proto(["conversation"]), None),
        # Pin wins over edited.
        (proto(["pin_in_chat_message"],
               wrappers=[("edited_message", proto(["conversation"]))]),
         "2"),
    ]
    return [{"msg": m, "expect": e} for m, e in cases]


# name, code, type, default kind, default value: WATCHED in
# iq/props.rs over iq/abprops.rs web plus the two stale props.
WATCHED = [
    ("status_infra_1_1_session_split", 25034, "Int", "Int", 0),
    ("lid_one_on_one_migration_enabled", 9435, "Bool", "Bool", False),
    ("scheduled_messages_sender_enabled", 23845, "Bool", "Bool", False),
    ("scheduled_messages_photo_video_sender_enabled", 32553, "Bool",
     "Bool", False),
    ("scheduled_messages_window_duration_min_seconds", 26348, "Int",
     "Int", 600),
    ("scheduled_messages_window_duration_max_seconds", 26347, "Int",
     "Int", 1209600),
    ("privacy_token_sending_on_all_1_on_1_messages", 10518, "Bool",
     "Bool", False),
    ("privacy_token_sending_on_group_create", 11261, "Bool", "Bool",
     False),
    ("privacy_token_sending_on_group_participant_add", 11262, "Bool",
     "Bool", False),
    ("lid_trusted_token_issue_to_lid", 14303, "Bool", "Bool", False),
    ("tctoken_duration", 865, "Int", "Int", 604800),
    ("tctoken_duration_sender", 996, "Int", "Int", 604800),
    ("tctoken_num_buckets", 909, "Int", "Int", 4),
    ("tctoken_num_buckets_sender", 997, "Int", "Int", 4),
    ("wa_nct_token_send_enabled", 24941, "Bool", "Bool", False),
    ("receipt_mode_bitmask_enabled", 30084, "Bool", "Bool", False),
    ("web_send_hid_failed_decrypt_in_receipts_enabled", 31113, "Bool",
     "Bool", False),
    ("web_e2e_backfill_expire_time", 3234, "Int", "Int", 5),
    ("enable_spam_report_iq_with_privacy_token", 4991, "Bool", "Bool",
     False),
    ("profile_scraping_privacy_token_in_about_usync", 20798, "Bool",
     "Bool", False),
    ("enable_peer_snapshot_recovery", 16329, "Bool", "Bool", False),
    ("snapshot_recovery_max_mutations_count_allowed", 18786, "Int",
     "Int", 2000),
    ("username_contact_display", 4746, "Bool", "Bool", True),
    ("enable_calling_phone_number_privacy", 17731, "Bool", "Bool",
     False),
    ("group_history_message_count_limit", 18405, "Int", "Int", 100),
    ("group_history_messages_time_limit_secs", 18406, "Int", "Int",
     2592000),
    ("group_history_new_user_threshold_secs", 30333, "Int", "Int",
     2592000),
    ("group_history_send", 15313, "Bool", "Bool", False),
    ("pq_keys_upload", 21198, "Bool", "Bool", False),
    ("pq_1on1_message_enabled", 24160, "Bool", "Bool", False),
    ("pq_batch_upload_size", 21201, "Int", "Int", 10),
    ("pq_max_keys_on_server", 21200, "Int", "Int", 200),
    ("group_history_send_after_join", 26451, "Bool", "Bool", False),
    ("history_sync_on_demand_timeout_ms", 3882, "Int", "Int", 10000),
    ("message_edit_window_duration_seconds", 2983, "Int", "Int", 1200),
    ("message_yourself_edit_window_is_forever_enabled", 37948, "Bool",
     "Bool", False),
    ("ai_hatch_integration_bot_profile", 26190, "Str", "Str", ""),
    ("link_preview_wait_time", 2566, "Int", "Int", 7),
    ("privacy_token_only_check_lid", 15491, "Bool", "Bool", False),
    ("profile_pic_privacy_token", 9666, "Bool", "Bool", True),
]
PQ_CODES = [21198, 24160, 21201, 21200]

PLATFORM = [
    ("ANDROID", 0), ("IOS", 1), ("WINDOWS_PHONE", 2), ("BLACKBERRY", 3),
    ("BLACKBERRYX", 4), ("S40", 5), ("S60", 6), ("PYTHON_CLIENT", 7),
    ("TIZEN", 8), ("ENTERPRISE", 9), ("SMB_ANDROID", 10), ("KAIOS", 11),
    ("SMB_IOS", 12), ("WINDOWS", 13), ("WEB", 14), ("PORTAL", 15),
    ("GREEN_ANDROID", 16), ("GREEN_IPHONE", 17), ("BLUE_ANDROID", 18),
    ("BLUE_IPHONE", 19), ("FBLITE_ANDROID", 20), ("MLITE_ANDROID", 21),
    ("IGLITE_ANDROID", 22), ("PAGE", 23), ("MACOS", 24),
    ("OCULUS_MSG", 25), ("OCULUS_CALL", 26), ("MILAN", 27), ("CAPI", 28),
    ("WEAROS", 29), ("ARDEVICE", 30), ("VRDEVICE", 31), ("BLUE_WEB", 32),
    ("IPAD", 33), ("TEST", 34), ("SMART_GLASSES", 35), ("BLUE_VR", 36),
    ("AR_WRIST", 37), ("WAIL", 38), ("WORK_ANDROID", 39),
    ("WORK_IOS", 40), ("AUTOMOTIVE", 41),
]
WEB_SUB = [("WEB_BROWSER", 0), ("APP_STORE", 1), ("WIN_STORE", 2),
           ("DARWIN", 3), ("WIN32", 4), ("WIN_HYBRID", 5)]
RELEASE = [("RELEASE", 0), ("BETA", 1), ("ALPHA", 2), ("DEBUG", 3)]
CONNECT_TYPE = [
    ("CELLULAR_UNKNOWN", 0), ("WIFI_UNKNOWN", 1), ("CELLULAR_EDGE", 100),
    ("CELLULAR_IDEN", 101), ("CELLULAR_UMTS", 102),
    ("CELLULAR_EVDO", 103), ("CELLULAR_GPRS", 104),
    ("CELLULAR_HSDPA", 105), ("CELLULAR_HSUPA", 106),
    ("CELLULAR_HSPA", 107), ("CELLULAR_CDMA", 108),
    ("CELLULAR_1XRTT", 109), ("CELLULAR_EHRPD", 110),
    ("CELLULAR_LTE", 111), ("CELLULAR_HSPAP", 112),
]
CONNECT_REASON = [
    ("PUSH", 0), ("USER_ACTIVATED", 1), ("SCHEDULED", 2),
    ("ERROR_RECONNECT", 3), ("NETWORK_SWITCH", 4), ("PING_RECONNECT", 5),
    ("UNKNOWN", 6),
]
PROPS_PLATFORM = [
    ("UNKNOWN", 0), ("CHROME", 1), ("FIREFOX", 2), ("IE", 3),
    ("OPERA", 4), ("SAFARI", 5), ("EDGE", 6), ("DESKTOP", 7),
    ("IPAD", 8), ("ANDROID_TABLET", 9), ("OHANA", 10), ("ALOHA", 11),
    ("CATALINA", 12), ("TCL_TV", 13), ("IOS_PHONE", 14),
    ("IOS_CATALYST", 15), ("ANDROID_PHONE", 16),
    ("ANDROID_AMBIGUOUS", 17), ("WEAR_OS", 18), ("AR_WRIST", 19),
    ("AR_DEVICE", 20), ("UWP", 21), ("VR", 22), ("CLOUD_API", 23),
    ("SMARTGLASSES", 24), ("WAIL", 25), ("WASS", 26),
    ("BUSINESS_BACK_OFFICE", 27), ("WAIL_WAI", 28), ("WAIL_ALEXA", 29),
    ("AUTOMOTIVE", 30),
]

SERVER_DISC = {"Pn": 0, "Lid": 1, "Group": 2, "Broadcast": 3,
               "Newsletter": 4, "Hosted": 5, "HostedLid": 6,
               "Messenger": 7, "Interop": 8, "Bot": 9, "Call": 11}


def fingerprint(devices):
    h = 0xCBF29CE484222325
    prime = 0x100000001B3
    mask = (1 << 64) - 1
    for user, server, device in devices:
        for byte in user.encode():
            h = ((h ^ byte) * prime) & mask
        h = ((h ^ SERVER_DISC[server]) * prime) & mask
        h = ((h ^ device) * prime) & mask
    return h


def varint(value):
    out = bytearray()
    value &= (1 << 64) - 1
    while True:
        byte = value & 0x7F
        value >>= 7
        if value:
            out.append(byte | 0x80)
        else:
            out.append(byte)
            return bytes(out)


def field_varint(number, value):
    return varint((number << 3) | 0) + varint(value)


def field_bytes(number, data):
    if isinstance(data, str):
        data = data.encode()
    return varint((number << 3) | 2) + varint(len(data)) + data


def app_version_bytes(version):
    return b"".join(field_varint(i + 1, v)
                    for i, v in enumerate(version))


HISTORY_FIELDS = [
    ("inline_initial_payload_in_e2_ee_msg", 4),
    ("support_call_log_history", 6),
    ("support_bot_user_agent_chat_history", 7),
    ("support_cag_reactions_and_polls", 8),
    ("support_biz_hosted_msg", 9),
    ("support_recent_sync_chunk_message_count_tuning", 10),
    ("support_hosted_group_msg", 11),
    ("support_fbid_bot_chat_history", 12),
    ("support_message_association", 14),
    ("support_group_history", 15),
    ("support_manus_history", 21),
    ("support_hatch_history", 22),
]


def device_props_bytes(os_name="rust", version=(0, 1, 0), platform=0,
                       full_sync=False, history=True):
    out = b""
    if os_name is not None:
        out += field_bytes(1, os_name)
    if version is not None:
        out += field_bytes(2, app_version_bytes(version))
    if platform is not None:
        out += field_varint(3, platform)
    if full_sync is not None:
        out += field_varint(4, 1 if full_sync else 0)
    if history:
        hist = b"".join(field_varint(n, 1) for _, n in HISTORY_FIELDS)
        out += field_bytes(5, hist)
    return out


def user_agent_bytes(platform, version, os_version, manufacturer, device,
                     phone_id=None, language="en", country="US"):
    out = field_varint(1, platform)
    out += field_bytes(2, app_version_bytes(version))
    out += field_bytes(3, "000")
    out += field_bytes(4, "000")
    out += field_bytes(5, os_version)
    out += field_bytes(6, manufacturer)
    out += field_bytes(7, device)
    out += field_bytes(8, os_version)
    if phone_id is not None:
        out += field_bytes(9, phone_id)
    out += field_varint(10, 0)
    out += field_bytes(11, language)
    out += field_bytes(12, country)
    return out


def payload_bytes(username=None, passive=None, ua=b"", web_sub=None,
                  push_name=None, device=None, pairing=None, lc=None,
                  pull=None, lid_migrated=None):
    out = b""
    if username is not None:
        out += field_varint(1, username)
    if passive is not None:
        out += field_varint(3, 1 if passive else 0)
    out += field_bytes(5, ua)
    if web_sub is not None:
        out += field_bytes(6, field_varint(4, web_sub))
    if push_name is not None:
        out += field_bytes(7, push_name)
    out += field_varint(12, 1)   # WIFI_UNKNOWN
    out += field_varint(13, 1)   # USER_ACTIVATED
    if device is not None:
        out += field_varint(18, device)
    if pairing is not None:
        out += field_bytes(19, pairing)
    if lc is not None:
        out += field_varint(24, lc)
    if pull is not None:
        out += field_varint(33, 1 if pull else 0)
    if lid_migrated is not None:
        out += field_varint(41, 1 if lid_migrated else 0)
    return out


def pairing_bytes(reg_id, ident_byte, skey_id, skey_byte, sig_byte,
                  build_hash, props):
    parts = [
        reg_id.to_bytes(4, "big"), bytes([5]), bytes([ident_byte]) * 32,
        skey_id.to_bytes(4, "big")[1:], bytes([skey_byte]) * 32,
        bytes([sig_byte]) * 64, build_hash, props,
    ]
    return b"".join(field_bytes(i + 1, p) for i, p in enumerate(parts))


def fixture():
    version = (2, 3000, 1054751086)
    build_hash = hashlib.md5(b"2.3000.1054751086").digest()
    props = device_props_bytes()
    pairing = pairing_bytes(424242, 0x11, 1, 0x33, 0x5A, build_hash,
                            props)
    web_ua = user_agent_bytes(14, version, "0.1.0", "", "Desktop")
    login = payload_bytes(username=15550000001, passive=False, ua=web_ua,
                          web_sub=0, device=33, lc=0, pull=True,
                          lid_migrated=False)
    registration = payload_bytes(passive=False, ua=web_ua, web_sub=0,
                                 pairing=pairing, pull=False)
    android_ua = user_agent_bytes(0, version, "13", "", "Smartphone")
    android_login = payload_bytes(username=15550000001, passive=True,
                                  ua=android_ua, device=0, lc=7,
                                  pull=True, lid_migrated=False)
    fp_lists = [
        [],
        [["100000000000001", "Lid", 5]],
        [["100000000000001", "Lid", 5], ["100000000000002", "Lid", 0]],
        [["100000000000001", "Lid", 5], ["100000000000003", "Lid", 0]],
        [["15550000001", "Pn", 0], ["123", "Call", 2],
         ["status", "Broadcast", 0]],
    ]
    return {
        "classified_wrappers": CLASSIFIED,
        "history_wrappers": HISTORY,
        "stanza_cases": stanza_cases(),
        "media_cases": media_cases(),
        "meta_cases": meta_cases(),
        "hide_cases": hide_cases(),
        "edit_infer_cases": edit_infer_cases(),
        "peer_options": [
            [None, "high", None],
            ["HistorySyncOnDemand", "high_force", "1"],
            ["GenerateLinkPreview", "high_force", None],
            ["PlaceholderMessageResend", "high_force", None],
            ["CompanionCanonicalUserNonceFetch", "high_force", None],
            ["SomethingElse", "high", None],
        ],
        "envelope": [
            ["reaction", None, "hide", True],
            ["poll", "vote", "hide", True],
            ["poll", "creation", "hide", False],
            ["text", None, "hide", False],
            ["text", None, "show", True],
            ["media", None, "show", True],
            ["medianotify", None, "show", True],
            ["poll", None, "show", True],
            ["reaction", None, "show", False],
            ["pay", None, "show", False],
            ["event", None, "hide", False],
            [None, None, "show", False],
            ["unknown-thing", None, "show", False],
        ],
        "fingerprints": [
            {"devices": d, "expect": fingerprint(
                [(u, s, dev) for u, s, dev in d])} for d in fp_lists],
        "watched": [
            {"name": n, "code": c, "type": t, "default_kind": k,
             "default": v} for n, c, t, k, v in WATCHED],
        "pq_codes": PQ_CODES,
        "platform": PLATFORM,
        "web_sub": WEB_SUB,
        "release": RELEASE,
        "connect_type": CONNECT_TYPE,
        "connect_reason": CONNECT_REASON,
        "props_platform": PROPS_PLATFORM,
        "md5": [[s, hashlib.md5(s.encode()).hexdigest()] for s in [
            "", "a", "abc", "message digest",
            "abcdefghijklmnopqrstuvwxyz",
            "2.3000.1054751086",
            "1234567890123456789012345678901234567890"
            "123456789012345678901234567890"]],
        "build_hash_hex": build_hash.hex(),
        "device_props_hex": props.hex(),
        "device_props_override_hex": device_props_bytes(
            os_name="linux", version=(1, 2, 3), platform=21,
            full_sync=True).hex(),
        "device_props_empty_hex": device_props_bytes(
            os_name=None, version=None, platform=None, full_sync=None,
            history=False).hex(),
        "login_hex": login.hex(),
        "registration_hex": registration.hex(),
        "android_login_hex": android_login.hex(),
        "username_parse": [
            ["15550000001", 15550000001], ["0", 0], ["+42", 42],
            ["", None], ["12a", None], [" 12", None], ["-1", None],
            ["18446744073709551615", 18446744073709551615],
            ["18446744073709551616", None],
        ],
        "ab_bool_values": [
            ["1", True], ["true", True], ["TRUE", True],
            ["Enabled", True], ["0", False], ["false", False],
            ["DISABLED", False], ["yes", None], ["", None],
            ["2", None], [" true", None],
        ],
        "ab_int_values": [
            ["42", 42], ["-7", -7], ["+8", 8], ["0", 0],
            ["", None], ["4.5", None], [" 42", None], ["42 ", None],
            ["9223372036854775807", 9223372036854775807],
            ["9223372036854775808", None],
            ["-9223372036854775808", -9223372036854775808],
        ],
    }


def build_checks(fx):
    checks = []

    def add(kind, case, desc):
        checks.append({"id": "", "kind": kind, "case": case,
                       "desc": desc})

    add("10e.wrapper_tables", None, "classified and history wrapper tables")
    for i, name in enumerate(fx["history_wrappers"]):
        add("10e.history_wrapper", i, f"history payload through {name}")
    add("10e.history_direct", None, "history bundle and notice direct")
    for i, name in enumerate(fx["classified_wrappers"]):
        add("10e.unwrap_wrapper", i, f"unwrap {name}")
    add("10e.unwrap_rules", None, "unwrap order empty and edited rules")
    for i in range(len(fx["stanza_cases"])):
        add("10e.stanza_type", i, "stanza type from proto message")
    for i in range(len(fx["media_cases"])):
        add("10e.media_type", i, "media type from proto message")
    for i in range(len(fx["meta_cases"])):
        add("10e.meta", i, "message meta node")
    add("10e.meta_recursion", None, "meta recursion limit chain")
    for i in range(len(fx["hide_cases"])):
        add("10e.hide", i, "decrypt fail hiding")
    add("10e.hide_edit", None, "decrypt fail hiding edit attribute")
    for i in range(len(fx["peer_options"])):
        add("10e.peer_options", i, "peer options from proto message")
    add("10e.edit_wire", None, "edit attribute wire table")
    for i in range(len(fx["edit_infer_cases"])):
        add("10e.edit_infer", i, "edit attribute inference")
    for i in range(len(fx["envelope"])):
        add("10e.envelope", i, "envelope coherence")
    add("10e.bot_welcome", None, "bot request welcome forms")
    add("10e.status_meta", None, "status privacy meta and revoke target")
    add("10e.builders", None, "member label and chat theme builders")
    add("10e.node_render", None, "stanza node render and lookup")
    add("10e.encrypt_constants", None, "encrypt constants")
    add("10e.encrypt_errors", None, "encrypt error taxonomies")
    add("10e.identity_role", None, "sender identity role decision")
    add("10e.recorded_errors", None, "recorded error split")
    add("10e.encrypt_fold", None, "raw encrypt fan-out fold")
    add("10e.participant_node", None, "participant enc node shape")
    add("10e.fanout_summary", None, "encrypt fan-out summary")
    for i in range(len(fx["fingerprints"])):
        add("10e.fingerprint", i, "device list fingerprint")
    add("10e.session_plan_model", None, "session plan overrides memo")
    add("10e.addressing_modes", None, "session addressing modes")
    add("10e.plan_lookup", None, "session planning lookup and lid first")
    add("10e.plan_pq", None, "session planning pq scope")
    add("10e.plan_frozen", None, "session planning frozen addresses")
    add("10e.plan_parallel", None, "session planning parallel addresses")
    add("10e.fetch_named", None, "prekey fetch named rejections")
    add("10e.fetch_batch", None, "prekey fetch batch refusal")
    add("10e.fetch_failed", None, "prekey fetch other failure")
    add("10e.chunks", None, "encrypt chunk bounds and inline")
    add("10e.resolved_group", None, "resolved group devices and phash")
    add("10e.resolved_dm", None, "resolved dm devices memo and phash")
    add("10e.dm_node", None, "dm stanza node assembly")
    add("10e.dm_decisions", None, "dm fan-out and memo decisions")
    add("10e.group_node", None, "group stanza node assembly")
    add("10e.group_decisions", None, "group distribution decisions")
    add("10e.group_required", None, "group required distribution gates")
    add("10e.peer_node", None, "peer stanza node and preflight")
    add("10e.status_participants", None, "status participants insertion")
    add("10e.ab_watched", None, "ab watched interest table")
    add("10e.ab_interest", None, "ab watch and interest set")
    add("10e.ab_apply", None, "ab apply full delta and generation")
    add("10e.ab_seed", None, "ab seed revision and pq interest")
    for i in range(len(fx["ab_bool_values"])):
        add("10e.ab_bool", i, "ab snapshot and cache bool reads")
    for i in range(len(fx["ab_int_values"])):
        add("10e.ab_int", i, "ab snapshot and cache int reads")
    add("10e.ab_defaults", None, "ab default fallbacks")
    add("10e.ab_service", None, "ab props service effect memory layer")
    add("10e.payload_tables", None, "client payload enum tables")
    add("10e.profiles", None, "client profile constructors")
    add("10e.payload_base", None, "base client payload assembly")
    add("10e.payload_login", None, "login client payload assembly")
    add("10e.payload_registration", None,
        "registration client payload assembly")
    add("10e.payload_choice", None, "payload choice by registration")
    for i in range(len(fx["md5"])):
        add("10e.md5", i, "md5 digest vector")
    add("10e.props_encode", None, "device props protobuf encoding")
    add("10e.payload_encode", None, "client payload protobuf encoding")
    for i in range(len(fx["username_parse"])):
        add("10e.username", i, "login username u64 parse")
    add("invariant.10e.classify_wrapped", None,
        "wrapped classification follows inner message")
    add("invariant.10e.ab_delta_keeps", None,
        "ab delta never clears retained props")
    add("invariant.10e.payload_deterministic", None,
        "client payload assembly is deterministic")
    return checks


def main() -> int:
    fx = fixture()
    write_json(CONTRACT / "fixtures" / "encrypt_stanza_ab_payload.json",
               fx)
    data = json.loads((CONTRACT / "checks.json").read_text())
    base = [c for c in data["checks"]
            if not c["kind"].startswith(("10e.", "invariant.10e."))]
    new = build_checks(fx)
    checks = base + new
    for i, c in enumerate(checks):
        c["id"] = f"P10-{i + 1:03d}"
    slice_name = data.get("slice", "10a+10b+10c+10d")
    if "10e" not in slice_name:
        slice_name = slice_name + "+10e"
    write_json(CONTRACT / "checks.json",
               {"parcel": "parcel10",
                "slice": slice_name,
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
          f"checks ({len(new)} in 10e), {len(entries)} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
