#!/usr/bin/env python3
"""Generate sealed parcel 10 slices 10a, 10c and 10d fixtures, checks, and manifest.

Provenance: tables and rules transcribed from the whatsapp-rust oracle at
162a04aa152007cdb9f7fe817dfd8aa6381cc9d2 (wacore/src/types/jid.rs,
lid_pn.rs, presence.rs, wire_enums.rs, message_secret.rs,
wacore/src/store/error.rs, cache.rs, traits.rs pure models, and
wacore/binary/src/jid.rs for the JID model). The oracle was read, not
executed: this front stays light and does not compile wacore. Expected
values below are computed by this script from those tables and rules,
independently of the Blood candidate.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from seal_10d import checks_10d, fixture_10d  # noqa: E402
from send_fixture import add_send_checks, send_fixture  # noqa: E402

HERE = Path(__file__).resolve().parent
CONTRACT = HERE.parent
SKIP_DIRS = {"target", ".oracle-target", "__pycache__", ".blood", ".git"}
ORACLE_PIN = "162a04aa152007cdb9f7fe817dfd8aa6381cc9d2"


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n",
                    encoding="utf-8")


SERVERS = [
    # variant, wire, renders_agent, pn_family, lid_family, user_server,
    # carries_phone_number
    ("Pn", "s.whatsapp.net", False, True, False, "Pn", True),
    ("Lid", "lid", False, False, True, "Lid", False),
    ("Group", "g.us", True, False, False, "Group", False),
    ("Broadcast", "broadcast", True, False, False, "Broadcast", False),
    ("Newsletter", "newsletter", True, False, False, "Newsletter", False),
    ("Hosted", "hosted", False, True, False, "Pn", True),
    ("HostedLid", "hosted.lid", False, False, True, "Lid", False),
    ("Messenger", "msgr", True, False, False, "Messenger", True),
    ("Interop", "interop", True, False, False, "Interop", True),
    ("Bot", "bot", True, False, False, "Bot", False),
    ("Call", "call", True, False, False, "Call", False),
]
WIRE_OF = {s[0]: s[1] for s in SERVERS}
RENDERS_AGENT = {s[0]: s[2] for s in SERVERS}


def jid(user, server, agent=0, device=0, integrator=0):
    return {"user": user, "server": server, "agent": agent,
            "device": device, "integrator": integrator}


def render(j):
    if not j["user"]:
        return WIRE_OF[j["server"]]
    out = j["user"]
    if j["agent"] > 0 and RENDERS_AGENT[j["server"]]:
        out += f".{j['agent']}"
    if j["device"] > 0:
        out += f":{j['device']}"
    return out + "@" + WIRE_OF[j["server"]]


def signal_address(j):
    server = WIRE_OF[j["server"]]
    if server == "s.whatsapp.net":
        server = "c.us"
    out = j["user"]
    if j["device"] != 0:
        out += f":{j['device']}"
    return out + "@" + server


def identity_agent(j):
    return j["agent"] if RENDERS_AGENT[j["server"]] else 0


def jid_eq(a, b):
    return (a["user"] == b["user"] and a["server"] == b["server"]
            and a["device"] == b["device"]
            and a["integrator"] == b["integrator"]
            and identity_agent(a) == identity_agent(b))


def with_hosting(server, hosted):
    if server in ("Pn", "Hosted"):
        return "Hosted" if hosted else "Pn"
    if server in ("Lid", "HostedLid"):
        return "HostedLid" if hosted else "Lid"
    return server


def adv_account(j):
    out = dict(j, device=0)
    out["server"] = with_hosting(j["server"], False)
    return out


def is_hosted(j):
    return j["device"] == 99 or j["server"] in ("Hosted", "HostedLid")


def is_bot(j):
    return (j["server"] == "Bot" or (j["server"] == "Pn"
            and j["device"] == 0
            and (j["user"].startswith("1313555")
                 or j["user"].startswith("131655500"))))


def mapped(server_wire):
    return "c.us" if server_wire == "s.whatsapp.net" else server_wire


def user_server(server):
    return {"Hosted": "Pn", "HostedLid": "Lid"}.get(server, server)


def lock_key(j):
    return (mapped(WIRE_OF[user_server(j["server"])]), j["user"],
            j["device"], mapped(WIRE_OF[j["server"]]))


def cmp_lock(a, b):
    ka, kb = lock_key(a), lock_key(b)
    return (ka > kb) - (ka < kb)


SERVER_RANK = {s[0]: i for i, s in enumerate(SERVERS)}


def dedup_user(jids):
    ordered = sorted(jids, key=lambda j: (j["user"], SERVER_RANK[j["server"]]))
    out = []
    for j in ordered:
        if not out or (out[-1]["user"], out[-1]["server"]) != \
                (j["user"], j["server"]):
            out.append(j)
    return out


def device_key(j):
    return (j["user"], SERVER_RANK[j["server"]], j["device"], j["integrator"],
            identity_agent(j))


def dedup_device(jids):
    ordered = sorted(jids, key=device_key)
    out = []
    for j in ordered:
        if not out or device_key(out[-1]) != device_key(j):
            out.append(j)
    return out


PARSE_CASES = [
    "15550000001@s.whatsapp.net", "15550000001@c.us",
    "15550000001:33@s.whatsapp.net", "15550000001.2:33@c.us",
    "123456789@lid", "123456789:33@lid", "100000000000001.1:75@lid",
    "120363000000000001@g.us", "999999999999999999@newsletter",
    "status@broadcast", "123@hosted", "123:99@hosted.lid",
    "123.4@bot", "123.4:5@interop", "123@msgr", "123@call",
    "s.whatsapp.net", "lid", "@lid",
]
# Expected parse results follow the parcel 8 sealed JID parse, which this
# parcel copies: c.us collapses to Pn, a dotted agent on Pn is kept in the
# field but inert, the LID branch drops the agent position entirely.
PARSE_EXPECT = {
    "15550000001@s.whatsapp.net": jid("15550000001", "Pn"),
    "15550000001@c.us": jid("15550000001", "Pn"),
    "15550000001:33@s.whatsapp.net": jid("15550000001", "Pn", device=33),
    "15550000001.2:33@c.us": jid("15550000001", "Pn", agent=2, device=33),
    "123456789@lid": jid("123456789", "Lid"),
    "123456789:33@lid": jid("123456789", "Lid", device=33),
    "100000000000001.1:75@lid": jid("100000000000001.1", "Lid", device=75),
    "120363000000000001@g.us": jid("120363000000000001", "Group"),
    "999999999999999999@newsletter": jid("999999999999999999", "Newsletter"),
    "status@broadcast": jid("status", "Broadcast"),
    "123@hosted": jid("123", "Hosted"),
    "123:99@hosted.lid": jid("123", "HostedLid", device=99),
    "123.4@bot": jid("123", "Bot", agent=4),
    "123.4:5@interop": jid("123", "Interop", agent=4, device=5),
    "123@msgr": jid("123", "Messenger"),
    "123@call": jid("123", "Call"),
    "s.whatsapp.net": jid("", "Pn"),
    "lid": jid("", "Lid"),
    "@lid": jid("", "Lid"),
}
PARSE_ERRORS = ["123@unknown.example", "1.999@unknown.test", "1:99999@unknown.test"]


def jid_fixture():
    servers = [{"variant": s[0], "wire": s[1], "renders_agent": s[2],
                "pn_family": s[3], "lid_family": s[4], "user_server": s[5],
                "carries_phone_number": s[6],
                "with_hosting_true": with_hosting(s[0], True),
                "with_hosting_false": with_hosting(s[0], False)}
               for s in SERVERS]
    parse = []
    for text in PARSE_CASES:
        j = PARSE_EXPECT[text]
        parse.append({"input": text, "jid": j, "render": render(j),
                      "signal": signal_address(j),
                      "protocol": signal_address(j) + ".0",
                      "phash": (WIRE_OF[j["server"]] if not j["user"] else
                                f"{j['user']}.0:{j['device']}@"
                                f"{WIRE_OF[j['server']]}"),
                      "len_hint": len(j["user"]) + len(WIRE_OF[j["server"]]) + 9,
                      "is_hosted": is_hosted(j), "is_bot": is_bot(j),
                      "identity_agent": identity_agent(j),
                      "adv": adv_account(j), "adv_render": render(adv_account(j)),
                      "non_ad": render(dict(j, agent=0, device=0)),
                      "user_jid": render(dict(
                          j, agent=0, device=0,
                          server=user_server(j["server"])))})
    scoped = []
    for name in ["100000000000180:3@lid", "12025550180:3@c.us",
                 "100000000000180:99@lid", "123@hosted", "123@hosted.lid",
                 "120363000000000001@g.us", "123@bot"]:
        status = None if name.endswith(("@hosted", "@hosted.lid")) \
            else name + "_status"
        pq = None
        if name.endswith("@lid"):
            device = name.rsplit(":", 1)[-1].split("@")[0] \
                if ":" in name else "0"
            if device != "99":
                pq = name + "_pq"
        scoped.append({"name": name, "status": status, "pq": pq,
                       "scoped": [x for x in (status, pq) if x]})
    base_names = []
    for name in ["100000000000180:3@lid_pq", "100000000000180:99@lid_pq",
                 "12025550180@c.us_pq", "12025550180@c.us_status",
                 "100000000000180@lid_status", "120363000000000001@g.us_status",
                 "123@bot_status", "plain", "123@unknown_status",
                 "100000000000180@lid_pq_status"]:
        base = None
        is_pq = False
        if name.endswith("_pq"):
            ordinary = name[:-3]
            if ordinary.endswith("@lid"):
                device = ordinary.rsplit(":", 1)[-1].split("@")[0] \
                    if ":" in ordinary else "0"
                if device != "99":
                    base, is_pq = ordinary, True
        elif name.endswith("_status"):
            ordinary = name[:-7]
            if ordinary.endswith(("@c.us", "@s.whatsapp.net", "@lid")):
                base = ordinary
        base_names.append({"name": name, "base": base, "is_pq": is_pq})
    pn = jid("12025550180", "Pn")
    lid = jid("100000000000180", "Lid")
    lock_pairs = []
    for user in (pn, lid):
        ordinary = dict(user, device=99)
        hosted = dict(user, device=99,
                      server=with_hosting(user["server"], True))
        for a, b in [(user, ordinary), (user, hosted), (ordinary, hosted),
                     (hosted, user), (ordinary, ordinary)]:
            lock_pairs.append({"a": a, "b": b, "cmp": cmp_lock(a, b)})
    lock_pairs.append({"a": jid("1", "Group"), "b": jid("1", "Pn"),
                       "cmp": cmp_lock(jid("1", "Group"), jid("1", "Pn"))})
    dedup_cases = [
        [jid("2", "Pn", device=1), jid("1", "Pn"), jid("2", "Pn", device=2),
         jid("1", "Lid"), jid("1", "Pn", device=9)],
        [jid("123456789012345", "Lid", device=33),
         jid("123456789012345", "Lid", agent=1, device=33),
         jid("123456789012345", "Lid", device=34)],
        [jid("123456789", "Bot", agent=1), jid("123456789", "Bot", agent=2),
         jid("123456789", "Interop", integrator=1),
         jid("123456789", "Interop", integrator=2)],
        [],
        [jid("5", "Group")],
    ]
    dedup = [{"input": case,
              "by_user": [render(j) for j in dedup_user(case)],
              "by_device": [render(j) for j in dedup_device(case)]}
             for case in dedup_cases]
    sender_keys = []
    group = jid("120363000000000001", "Group")
    for sender in [jid("15550000001", "Pn"), jid("15550000001", "Pn", device=33),
                   jid("123456789", "Lid"),
                   jid("100000000000001.1", "Lid", device=75)]:
        sender_keys.append({
            "group": group, "sender": sender,
            "name": render(group) + ":" + signal_address(sender) + ".0"})
    eq_pairs = [
        (jid("1", "Lid", agent=1, device=3), jid("1", "Lid", device=3)),
        (jid("1", "Bot", agent=1), jid("1", "Bot", agent=2)),
        (jid("1", "Pn", device=3), jid("1", "Pn", device=4)),
        (jid("1", "Interop", integrator=1), jid("1", "Interop", integrator=2)),
        (jid("1", "Pn"), jid("1", "Lid")),
    ]
    return {
        "constants": {"default_user_server": "s.whatsapp.net",
                      "legacy_user_server": "c.us",
                      "signal_address_capacity": 64,
                      "signal_device_id": 0},
        "servers": servers,
        "server_parse": [{"input": s[1], "variant": s[0]} for s in SERVERS]
        + [{"input": "c.us", "variant": "Pn"},
           {"input": "unknown.example", "variant": None},
           {"input": "", "variant": None}],
        "parse": parse,
        "parse_errors": PARSE_ERRORS,
        "scoped": scoped,
        "base_names": base_names,
        "lock_pairs": lock_pairs,
        "dedup": dedup,
        "sender_keys": sender_keys,
        "eq_pairs": [{"a": a, "b": b, "eq": jid_eq(a, b),
                      "same_chat": a["user"] == b["user"]
                      and a["server"] == b["server"]
                      and a["integrator"] == b["integrator"]
                      and identity_agent(a) == identity_agent(b)}
                     for a, b in eq_pairs],
        "pq_send": [
            {"jid": jid("100000000000180", "Lid", device=3),
             "name": "100000000000180:3@lid_pq"},
            {"jid": jid("12025550180", "Pn", device=3), "name": None},
            {"jid": jid("100000000000180", "HostedLid", device=99),
             "name": None},
            {"jid": jid("100000000000180", "Lid", device=99), "name": None},
            {"jid": jid("13135550001", "Pn"), "name": None},
        ],
    }


LEARNING = [("Usync", "usync"), ("PeerPnMessage", "peer_pn_message"),
            ("PeerLidMessage", "peer_lid_message"),
            ("RecipientLatestLid", "recipient_latest_lid"),
            ("MigrationSyncLatest", "migration_sync_latest"),
            ("MigrationSyncOld", "migration_sync_old"),
            ("BlocklistActive", "blocklist_active"),
            ("BlocklistInactive", "blocklist_inactive"),
            ("Pairing", "pairing"),
            ("DeviceNotification", "device_notification"),
            ("Other", "other")]
RECEIPT = [("Delivered", "delivery"), ("Sent", "sent"),
           ("Sender", "sender"), ("Retry", "retry"),
           ("EncRekeyRetry", "enc_rekey_retry"), ("Read", "read"),
           ("ReadSelf", "read-self"), ("Played", "played"),
           ("PlayedSelf", "played-self"), ("ServerError", "server-error"),
           ("Inactive", "inactive"), ("PeerMsg", "peer_msg"),
           ("HistorySync", "hist_sync")]
WIRE_ENUMS = {
    "StanzaMessageType": {
        "kind": "fallback",
        "variants": [("Text", "text"), ("Media", "media"),
                     ("MediaNotify", "medianotify"), ("Pay", "pay"),
                     ("Poll", "poll"), ("Reaction", "reaction"),
                     ("Event", "event")]},
    "PollType": {
        "kind": "closed",
        "variants": [("Creation", "creation"),
                     ("QuizCreation", "quiz_creation"), ("Vote", "vote"),
                     ("ResultSnapshot", "result_snapshot"),
                     ("Edit", "edit")]},
    "EncMediaType": {
        "kind": "fallback",
        "variants": [(v, w) for v, w in [
            ("Image", "image"), ("InstantImage", "instant_image"),
            ("Video", "video"), ("Ptv", "ptv"), ("Audio", "audio"),
            ("Ptt", "ptt"), ("Location", "location"), ("Vcard", "vcard"),
            ("Document", "document"), ("Url", "url"), ("Call", "call"),
            ("Gif", "gif"), ("Future", "future"),
            ("ContactArray", "contact_array"),
            ("LiveLocation", "livelocation"),
            ("ProfilePic", "profile_pic"), ("Sticker", "sticker"),
            ("StickerPack", "sticker_pack"), ("Hsm", "hsm"),
            ("ProductImage", "product_image"), ("Template", "template"),
            ("MdAppState", "md_app_state"),
            ("MdHistorySync", "md_history_sync"), ("List", "list"),
            ("ListResponse", "list_response"), ("Button", "button"),
            ("ButtonResponse", "button_response"), ("Order", "order"),
            ("Product", "product"),
            ("NativeFlowResponse", "native_flow_response"),
            ("GroupHistory", "group_history"), ("Music", "music"),
            ("Collection", "collection")]]},
    "DecryptFailMode": {"kind": "default", "default": "Show",
                        "variants": [("Hide", "hide"), ("Show", "show")]},
    "MemberAddMode": {"kind": "default", "default": "AdminAdd",
                      "variants": [("AdminAdd", "admin_add"),
                                   ("AllMemberAdd", "all_member_add")]},
    "MemberShareHistoryMode": {
        "kind": "default", "default": "AdminShare",
        "variants": [("AdminShare", "admin_share"),
                     ("AllMemberShare", "all_member_share")]},
    "DisallowedListAction": {"kind": "default", "default": "Add",
                             "variants": [("Add", "add"),
                                          ("Remove", "remove")]},
    "GroupParticipantType": {
        "kind": "default", "default": "Participant",
        "variants": [("SuperAdmin", "superadmin"), ("Admin", "admin"),
                     ("Participant", "participant")]},
}


def types_fixture():
    return {
        "learning_source": [{"variant": v, "wire": w} for v, w in LEARNING],
        "learning_parse": [{"input": w, "variant": v} for v, w in LEARNING]
        + [{"input": "unknown", "variant": "Other"},
           {"input": "", "variant": "Other"}],
        "lid_pn_entry": {"lid": "100000012345678",
                         "phone_number": "559980000001",
                         "created_at": 1234567890, "source": "Pairing",
                         "heap_bytes": len("100000012345678")
                         + len("559980000001")},
        "presence": [{"variant": "Available", "wire": "available"},
                     {"variant": "Unavailable", "wire": "unavailable"}],
        "chat_activity": [
            {"variant": "Typing", "serde": "typing", "tag": "composing",
             "media": None},
            {"variant": "RecordingAudio", "serde": "recording_audio",
             "tag": "composing", "media": "audio"},
            {"variant": "Idle", "serde": "idle", "tag": "paused",
             "media": None}],
        "receipt": [{"variant": v, "wire": w, "serde": v}
                    for v, w in RECEIPT],
        "receipt_parse": [{"input": "", "variant": "Delivered"},
                          {"input": "delivery", "variant": "Delivered"}]
        + [{"input": w, "variant": v} for v, w in RECEIPT[1:]]
        + [{"input": "custom-type", "variant": "Other",
            "payload": "custom-type"},
           {"input": "ReadSelf", "variant": "Other", "payload": "ReadSelf"}],
        "receipt_serde_other": ["custom-type", "", "ReadSelf", "Delivered",
                                "Other", "read-self", "delivery"],
        "wire_enums": {name: {"kind": spec["kind"],
                              "default": spec.get("default"),
                              "variants": [{"variant": v, "wire": w}
                                           for v, w in spec["variants"]]}
                       for name, spec in WIRE_ENUMS.items()},
        "receipt_mode_bits": {"orphan": 1, "no_checkmark_ux": 2,
                              "hid_failed_decrypt": 4},
        "message_secret": {"size": 32,
                           "debug": "MessageSecret([REDACTED])",
                           "bad_lengths": [0, 31, 33, 4096]},
    }


def store_fixture():
    errors = [
        {"construct": "Io", "arg": "disk gone", "code": "Io",
         "message": "I/O error"},
        {"construct": "Serialization", "arg": "bad blob",
         "code": "Serialization",
         "message": "serialization/deserialization error"},
        {"construct": "Validation", "arg": "Invalid foo length: 17",
         "code": "Validation",
         "message": "data validation failed: Invalid foo length: 17"},
        {"construct": "InvalidMessageSecret", "arg": 31,
         "code": "InvalidMessageSecret",
         "message": "invalid stored message secret: message secret "
                    "must be 32 bytes, got 31"},
        {"construct": "Connection", "arg": "refused", "code": "Connection",
         "message": "database connection error"},
        {"construct": "Database", "arg": "boom", "code": "Database",
         "message": "database operation error"},
        {"construct": "RetriesExhausted", "arg": ["put_session", 5, "locked"],
         "code": "RetriesExhausted",
         "message": "database operation 'put_session' exhausted retries "
                    "after 5 attempts"},
        {"construct": "Migration", "arg": "v9", "code": "Migration",
         "message": "migration error"},
        {"construct": "InvalidConfig", "arg": "no path",
         "code": "InvalidConfig",
         "message": "store configuration is invalid: no path"},
        {"construct": "DeviceNotFound", "arg": 7, "code": "DeviceNotFound",
         "message": "device with ID 7 not found"},
    ]
    chains = [
        ([{"kind": "RetriesExhausted"}], True),
        ([{"kind": "Database", "message": "database is locked"}], True),
        ([{"kind": "Database", "message": "permission denied"}], False),
        ([{"kind": "Database", "message": "SQLITE_BUSY: write contention"}],
         True),
        ([{"kind": "Connection", "message": "Busy"}], True),
        ([{"kind": "Database", "message": "wrap"},
          {"kind": "Opaque", "message": "database is LOCKED"}], True),
        ([{"kind": "Database", "message": "locked"},
          {"kind": "OtherStore", "message": "Validation"}], False),
        ([{"kind": "Opaque", "message": "locked"},
          {"kind": "OtherStore", "message": "Io"}], False),
        ([{"kind": "OtherStore", "message": "Validation"}], False),
        ([{"kind": "Opaque", "message": "all good"}], False),
        ([{"kind": "Opaque", "message": "busy"},
          {"kind": "Opaque", "message": "plain"}], True),
        ([], False),
    ]
    packed_bad = [
        {"first": 1, "bytes": "616263", "ends": []},
        {"first": 1, "bytes": "616263", "ends": [0, 3]},
        {"first": 1, "bytes": "616263", "ends": [1, 1, 3]},
        {"first": 1, "bytes": "616263", "ends": [2, 1, 3]},
        {"first": 1, "bytes": "616263", "ends": [2]},
        {"first": 4294967295, "bytes": "616263", "ends": [1, 3]},
    ]
    device_infos = []
    for device_id in (0, 1, 7, 65535):
        for key_index in (None, 0, 1, 4294967295):
            for hosted in (False, True):
                device_infos.append({"device_id": device_id,
                                     "key_index": key_index,
                                     "is_hosted": hosted})
    link = []
    # Each case: start flags/disabled, then one operation, expected state.
    link.append({"op": "record_disabled", "disabled": None,
                 "disabled_at_ms": 0, "flags": 0, "flags_at_ms": 0,
                 "value": True, "at_ms": 100, "applied": True,
                 "expect_disabled": True, "expect_disabled_at_ms": 100})
    link.append({"op": "record_disabled", "disabled": True,
                 "disabled_at_ms": 100, "flags": 0, "flags_at_ms": 0,
                 "value": False, "at_ms": 99, "applied": False,
                 "expect_disabled": True, "expect_disabled_at_ms": 100})
    link.append({"op": "record_disabled", "disabled": True,
                 "disabled_at_ms": 100, "flags": 0, "flags_at_ms": 0,
                 "value": False, "at_ms": 100, "applied": True,
                 "expect_disabled": False, "expect_disabled_at_ms": 100})
    link.append({"op": "record_flags", "disabled": None,
                 "disabled_at_ms": 0, "flags": 8, "flags_at_ms": 0,
                 "link_preview": True, "hq": False, "at_ms": 50,
                 "applied": True, "expect_flags": 8 | 1 | 2,
                 "expect_flags_at_ms": 50})
    link.append({"op": "record_flags", "disabled": None,
                 "disabled_at_ms": 0, "flags": 1 | 2 | 4, "flags_at_ms": 50,
                 "link_preview": False, "hq": False, "at_ms": 49,
                 "applied": False, "expect_flags": 1 | 2 | 4,
                 "expect_flags_at_ms": 50})
    link.append({"op": "record_flags", "disabled": None,
                 "disabled_at_ms": 0, "flags": 1 | 2 | 4, "flags_at_ms": 50,
                 "link_preview": False, "hq": True, "at_ms": 50,
                 "applied": True, "expect_flags": 1 | 4,
                 "expect_flags_at_ms": 50})
    pending = [
        {"senders": ["5511987650001:2@s.whatsapp.net"],
         "sender": "5511987650001@s.whatsapp.net",
         "expect": "5511987650001:2@s.whatsapp.net"},
        {"senders": ["5511987650002@s.whatsapp.net"],
         "sender": "5511987650001@s.whatsapp.net", "expect": None},
        {"senders": [None], "sender": "5511987650001@s.whatsapp.net",
         "error": "pending group sender metadata exceeds bound"},
        {"senders": ["5511987650001@s.whatsapp.net",
                     "5511987650001:2@s.whatsapp.net"],
         "sender": "5511987650001@s.whatsapp.net",
         "error": "ambiguous pending group sender aliases"},
        {"senders": ["not a jid!!"], "sender": "5511987650001@s.whatsapp.net",
         "error": "invalid pending group sender metadata"},
        {"senders": [], "sender": "x" * 129,
         "error": "group pending sender exceeds bound"},
        {"senders": ["5511987650001@s.whatsapp.net"] * 401,
         "sender": "5511987650002@s.whatsapp.net",
         "error": "pending group sender count exceeds bound"},
        {"senders": [], "sender": "not a jid!!",
         "error": "invalid group pending sender"},
    ]
    return {
        "errors": errors,
        "busy_chains": [{"layers": layers, "expect": expect}
                        for layers, expect in chains],
        "packed_bad": packed_bad,
        "packed_good": {"first": 4294967294, "bytes": "616263",
                        "ends": [1, 3],
                        "records": [[4294967294, "61"], [4294967295, "6263"]]},
        "packed_ops": {"first": 10, "bytes": "aabbccdd", "ends": [1, 3, 4],
                       "records": [[10, "aa"], [11, "bbcc"], [12, "dd"]]},
        "kyber_row": {"id": 7, "record_len": 4, "last_resort": True,
                      "uploaded": False, "created_at_ms": 1234,
                      "debug": "KyberPreKeyRow { id: 7, last_resort: true, "
                               "uploaded: false, created_at_ms: 1234, .. }"},
        "stored_secret_ts": [{"input": None, "expect": None},
                             {"input": 0, "expect": None},
                             {"input": 1700000000, "expect": 1700000000},
                             {"input": -5, "expect": -5}],
        "device_infos": device_infos,
        "device_list": {"user": "5511999999999", "timestamp": 1234,
                        "phash": "2:abcdef", "raw_id": 7,
                        "devices": [{"device_id": 0, "key_index": None,
                                     "is_hosted": False},
                                    {"device_id": 2, "key_index": 9,
                                     "is_hosted": False}],
                        "heap_bytes": len("5511999999999") + 2 * 8
                        + len("2:abcdef")},
        "adv_types": [{"variant": "E2ee", "wire": 0},
                      {"variant": "Hosted", "wire": 1},
                      {"variant": "NonE2ee", "wire": 2}],
        "merge_expiry": [[0, 0, 0], [0, 5, 0], [5, 0, 0], [5, 9, 9],
                         [9, 5, 9], [-1, 5, 5]],
        "merge_ts": [[0, 0, 0], [0, 5, 5], [5, 0, 5], [5, 9, 9],
                     [9, 5, 9]],
        "msg_secret_entry": [
            {"chat": "5511987650001@s.whatsapp.net",
             "sender": "5511987650001:33@s.whatsapp.net", "msg_id": "M1",
             "expect_chat": "5511987650001@s.whatsapp.net",
             "expect_sender": "5511987650001@s.whatsapp.net"},
            {"chat": "120363021033254949@g.us",
             "sender": "5511987650001:2@s.whatsapp.net", "msg_id": "M1",
             "expect_chat": "120363021033254949@g.us",
             "expect_sender": "5511987650001@s.whatsapp.net"},
            {"chat": "100000012345678@lid",
             "sender": "100000012345678@s.whatsapp.net", "msg_id": "",
             "expect_chat": "100000012345678@lid",
             "expect_sender": "100000012345678@s.whatsapp.net"}],
        "link_preview": link,
        "link_support": [{"flags": 0, "expect": None},
                         {"flags": 1, "expect": [False, False]},
                         {"flags": 1 | 2, "expect": [True, False]},
                         {"flags": 1 | 4, "expect": [False, True]},
                         {"flags": 1 | 2 | 4 | 8, "expect": [True, True]}],
        "pending_group_sender": pending,
        "pending_revision": [
            {"bytes": "", "sha256": hashlib.sha256(b"").hexdigest()},
            {"bytes": "00ff10",
             "sha256": hashlib.sha256(bytes.fromhex("00ff10")).hexdigest()}],
        "cache_ttl": [
            {"expires_at": None, "now": 1000, "expired": False},
            {"expires_at": 100, "now": 99, "expired": False},
            {"expires_at": 100, "now": 100, "expired": True},
            {"expires_at": 100, "now": 101, "expired": True}],
    }


def build_checks(fixtures):
    checks = []

    def add(kind, case, desc):
        checks.append({"id": f"P10-{len(checks) + 1:03d}", "kind": kind,
                       "case": case, "desc": desc})

    j = fixtures["jid"]
    add("constants", None, "jid and secret constants")
    for i, s in enumerate(j["servers"]):
        add("server", i, f"server {s['variant']} table")
    for i, c in enumerate(j["server_parse"]):
        add("server_parse", i, f"server parse {c['input']!r}")
    for i, c in enumerate(j["parse"]):
        add("jid_parse", i, f"jid parse and projections {c['input']}")
    for i, c in enumerate(j["parse_errors"]):
        add("jid_parse_error", i, f"jid parse rejects {c}")
    for i, c in enumerate(j["scoped"]):
        add("scoped", i, f"scoped session names {c['name']}")
    for i, c in enumerate(j["base_names"]):
        add("base_name", i, f"scoped base name {c['name']}")
    for i in range(len(j["lock_pairs"])):
        add("lock_pair", i, "lock order pair")
    for i in range(len(j["dedup"])):
        add("dedup", i, "sort dedup by user and device")
    for i in range(len(j["sender_keys"])):
        add("sender_key", i, "sender key name")
    for i in range(len(j["eq_pairs"])):
        add("jid_eq", i, "jid equality and same chat")
    for i in range(len(j["pq_send"])):
        add("pq_send", i, "pq send scope")
    t = fixtures["types"]
    for i, c in enumerate(t["learning_source"]):
        add("learning_wire", i, f"learning source {c['variant']}")
    for i, c in enumerate(t["learning_parse"]):
        add("learning_parse", i, f"learning parse {c['input']!r}")
    add("lid_pn_entry", None, "lid pn entry and heap bytes")
    for i, c in enumerate(t["presence"]):
        add("presence", i, f"presence {c['variant']}")
    for i, c in enumerate(t["chat_activity"]):
        add("chat_activity", i, f"chat activity {c['variant']}")
    add("chat_activity_default", None, "chat activity default and serde")
    for i, c in enumerate(t["receipt"]):
        add("receipt_wire", i, f"receipt {c['variant']} wire and serde")
    for i, c in enumerate(t["receipt_parse"]):
        add("receipt_parse", i, f"receipt parse {c['input']!r}")
    for i, c in enumerate(t["receipt_serde_other"]):
        add("receipt_serde_other", i, f"receipt serde other {c!r}")
    for name, spec in t["wire_enums"].items():
        for i, c in enumerate(spec["variants"]):
            add("wire_enum", f"{name}:{i}", f"{name} {c['variant']}")
        add("wire_enum_unknown", name, f"{name} unknown value")
    add("receipt_mode_bits", None, "receipt mode bits")
    add("message_secret", None, "message secret validation and debug")
    s = fixtures["store"]
    for i, c in enumerate(s["errors"]):
        add("store_error", i, f"store error {c['construct']}")
    for i in range(len(s["busy_chains"])):
        add("busy_chain", i, "busy or locked chain")
    for i in range(len(s["packed_bad"])):
        add("packed_bad", i, "packed prekeys reject")
    add("packed_good", None, "packed prekeys last id")
    add("packed_ops", None, "packed prekeys remove compact records")
    add("kyber_row", None, "kyber row debug redacts record")
    for i in range(len(s["stored_secret_ts"])):
        add("stored_secret_ts", i, "stored secret timestamp filter")
    add("stored_secret_bytes", None, "stored secret from bytes")
    for i in range(len(s["device_infos"])):
        add("device_info", i, "device info accessors")
    add("device_list", None, "device list record heap bytes")
    for i, c in enumerate(s["adv_types"]):
        add("adv_type", i, f"adv encryption type {c['variant']}")
    add("adv_type_unknown", None, "adv encryption type unknown")
    for i in range(len(s["merge_expiry"])):
        add("merge_expiry", i, "merge msg secret expiry")
    for i in range(len(s["merge_ts"])):
        add("merge_ts", i, "merge msg secret timestamp")
    for i in range(len(s["msg_secret_entry"])):
        add("msg_secret_entry", i, "msg secret entry identifiers")
    for i in range(len(s["link_preview"])):
        add("link_preview", i, "link preview settings transition")
    for i in range(len(s["link_support"])):
        add("link_support", i, "link preview support bits")
    add("link_bootstrap", None, "link preview bootstrap flag")
    for i in range(len(s["pending_group_sender"])):
        add("pending_group_sender", i, "pending group sender selection")
    for i in range(len(s["pending_revision"])):
        add("pending_revision", i, "pending inbound revision")
    add("pending_mutation", None, "pending inbound mutation codes")
    for i in range(len(s["cache_ttl"])):
        add("cache_ttl", i, "cache ttl expiry core")
    add("cache_memory", None, "cache memory layer roundtrip")
    add("invariant.receipt_roundtrip", None, "receipt wire roundtrip")
    add("invariant.wire_enum_roundtrip", None, "wire enum roundtrip")
    add("invariant.dedup_idempotent", None, "dedup idempotent")
    add("invariant.lock_order_total", None, "lock order antisymmetry")
    add_send_checks(add, fixtures["send"])
    checks_10d(fixtures["mobile_history_media"], add)
    return checks


def main() -> int:
    fixtures = {"jid": jid_fixture(), "types": types_fixture(),
                "store": store_fixture(), "send": send_fixture(),
                "mobile_history_media": fixture_10d()}
    for name, data in fixtures.items():
        write_json(CONTRACT / "fixtures" / f"{name}.json", data)
    checks = build_checks(fixtures)
    write_json(CONTRACT / "checks.json",
               {"parcel": "parcel10", "slice": "10a+10c+10d",
                "oracle_pin": ORACLE_PIN, "blood": "0.0.22",
                "count": len(checks), "checks": checks})
    lines = ["# Parcel 10 slices 10a, 10c and 10d sealed checks", "",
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
        entries.append({"path": rel.as_posix(), "bytes": path.stat().st_size,
                        "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
    manifest = {"parcel": "parcel10", "slice": "10a+10c+10d", "blood": "0.0.22",
                "oracle_pin": ORACLE_PIN, "checks": ["checks/run_checks.py"],
                "file_count": len(entries), "files": entries}
    write_json(CONTRACT / "MANIFEST.json", manifest)
    sha_lines = [f"{e['sha256']}  {e['path']}" for e in entries]
    sha_lines.append(
        f"{hashlib.sha256((CONTRACT / 'MANIFEST.json').read_bytes()).hexdigest()}"
        "  MANIFEST.json")
    (CONTRACT / "MANIFEST.sha256").write_text(
        "\n".join(sorted(sha_lines, key=lambda line: line.split("  ", 1)[1]))
        + "\n", encoding="utf-8")
    print(f"sealed parcel10 slices 10a+10c+10d: {len(checks)} checks, "
          f"{len(entries)} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
