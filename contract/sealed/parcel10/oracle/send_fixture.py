#!/usr/bin/env python3
"""Slice 10c send-path fixture and checks, computed from oracle rules.

Transcribed from whatsapp-rust at the parcel 10 pin: wacore send
constants and models, protocol retry and nack, receipt models, ack
settlement, and the group audience envelope. The oracle was read, not
executed; expected values are computed here independently of the
Blood candidate.
"""

from __future__ import annotations

import base64
import hashlib

WIRE_OF = {"Pn": "s.whatsapp.net", "Lid": "lid", "Group": "g.us",
           "Broadcast": "broadcast", "Newsletter": "newsletter",
           "Hosted": "hosted", "HostedLid": "hosted.lid",
           "Messenger": "msgr", "Interop": "interop", "Bot": "bot",
           "Call": "call"}
RENDERS_AGENT = {"Group", "Broadcast", "Newsletter", "Messenger",
                 "Interop", "Bot", "Call"}


def jid(user, server="Pn", agent=0, device=0, integrator=0):
    return {"user": user, "server": server, "agent": agent,
            "device": device, "integrator": integrator}


def render(j):
    if not j["user"]:
        return WIRE_OF[j["server"]]
    out = j["user"]
    if j["agent"] > 0 and j["server"] in RENDERS_AGENT:
        out += f".{j['agent']}"
    if j["device"] > 0:
        out += f":{j['device']}"
    return out + "@" + WIRE_OF[j["server"]]


def phash_form(j):
    if not j["user"]:
        return WIRE_OF[j["server"]]
    return f"{j['user']}.0:{j['device']}@{WIRE_OF[j['server']]}"


def is_hosted(j):
    return j["device"] == 99 or j["server"] in ("Hosted", "HostedLid")


def participant_hash(devices):
    forms = sorted(phash_form(d) for d in devices)
    digest = hashlib.sha256("".join(forms).encode()).digest()
    return "2:" + base64.b64encode(digest[:6]).decode()


def same_user(a, b):
    return a["user"] == b["user"]


def partition(devices, own, own_lid):
    devs = [dict(d) for d in devices]
    recipient_count = 0
    i = 0
    while i < len(devs):
        d = devs[i]
        exact = (same_user(d, own) and d["device"] == own["device"]) or (
            own_lid is not None and same_user(d, own_lid)
            and d["device"] == own_lid["device"])
        if exact:
            devs[i] = devs[-1]
            devs.pop()
            continue
        if not (same_user(d, own)
                or (own_lid is not None and same_user(d, own_lid))):
            devs[i], devs[recipient_count] = devs[recipient_count], devs[i]
            recipient_count += 1
        i += 1
    return devs, recipient_count


def dedup_device(devices):
    seen = {}
    order = ["Pn", "Lid", "Group", "Broadcast", "Newsletter", "Hosted",
             "HostedLid", "Messenger", "Interop", "Bot", "Call"]
    for d in devices:
        agent = d["agent"] if d["server"] in RENDERS_AGENT else 0
        key = (d["user"], d["server"], d["device"], d["integrator"], agent)
        seen.setdefault(key, d)
    return sorted(seen.values(),
                  key=lambda d: (d["user"], order.index(d["server"]),
                                 d["device"], d["integrator"],
                                 d["agent"] if d["server"] in RENDERS_AGENT
                                 else 0))


def group_phash_set(devices, own):
    out = [d for d in devices if not is_hosted(d)]
    if not any(d["user"] == own["user"] and d["device"] == own["device"]
               for d in out):
        out.append(own)
    return dedup_device(out)


JS_WS = set("\t\n\v\f\r \u00a0\u1680\u2000\u2001\u2002\u2003\u2004"
            "\u2005\u2006\u2007\u2008\u2009\u200a\u2028\u2029\u202f"
            "\u205f\u3000\ufeff")


def parse_declared(raw):
    s = raw.lstrip("".join(JS_WS))
    negative = False
    if s.startswith("-"):
        negative, s = True, s[1:]
    elif s.startswith("+"):
        s = s[1:]
    if not s or not s[0].isdigit() or not s[0].isascii():
        return None
    if negative:
        return ("Admitted", 0)
    count = 0
    for ch in s:
        if not (ch.isascii() and ch.isdigit()):
            break
        count = count * 10 + int(ch)
        if count >= 5:
            return ("Refused", None)
    return ("Admitted", count)


def retry_count(raw):
    if raw is None:
        return ("Admitted", 0)
    return parse_declared(raw) or ("Refused", None)


def sender_count(raw):
    if raw is None:
        return 0
    parsed = parse_declared(raw)
    if parsed is None:
        return 0
    return parsed[1] if parsed[0] == "Admitted" else 5


def bucket(raw):
    if raw is None:
        return "Absent"
    parsed = parse_declared(raw)
    if parsed is None:
        return "Malformed"
    if parsed[0] == "Refused":
        return "AtOrAboveCap"
    return ["Zero", "One", "Two", "Three", "Four"][parsed[1]]


def session_recreation(count, has_session, last, now):
    if not has_session:
        return "Missing"
    if count < 2 or (last is not None and now - last < 3600):
        return None
    return "Expired"


def wrap_audience(payload_hex, devices):
    unique = []
    for d in devices:
        if render(d) not in [render(u) for u in unique]:
            unique.append(d)
    out = bytearray([0, 6]) + len(unique).to_bytes(4, "big")
    for d in unique:
        text = render(d).encode()
        if len(text) > 255:
            return None
        out.append(len(text))
        out += text
    return (bytes(out) + bytes.fromhex(payload_hex)).hex()


def ack_decision(c):
    code = c["code"] if c["code"] is not None else c["error"]
    rejected = code in ("420", "421")
    decision = {"verdict": "Nothing", "confirm_skdm": False,
                "pend_cleanup": False, "rollback_waiting": False}
    if c["scheduled_dm"] or c["scheduled"]:
        # check_scheduled_phash entry: generation gate first.
        if not c["generation_matches"]:
            if not c["scheduled_dm"] and rejected:
                decision.update(verdict="RollbackUnconfirmed",
                                pend_cleanup=True)
            return decision
        if c["scheduled_dm"]:
            if (c["has_id"] and c["phash"] is not None
                    and c["phash"] != c["expected"]):
                decision["verdict"] = "RepairScheduledDm"
            return decision
    if rejected and (c["scheduled"] or c["group"]):
        if not c["group"] or not c["generation_matches"]:
            decision.update(verdict="RollbackUnconfirmed",
                            pend_cleanup=c["group"])
            return decision
        decision.update(verdict="RollbackGroup",
                        rollback_waiting=c["scheduled"])
        return decision
    if c["phash"] is None:
        return decision
    if c["group"] and c["code"] is None and c["error"] is None:
        decision["confirm_skdm"] = True
    if c["phash"] == c["expected"]:
        if (c["group"] and c["code"] is None and c["error"] is None
                and c["has_id"]):
            decision["verdict"] = "BindAudience"
        return decision
    if not c["generation_matches"]:
        return decision
    if c["group"] and c["has_id"]:
        decision["verdict"] = "RepairGroup"
    elif not c["group"] and c["dm_devices"] and c["has_id"]:
        decision["verdict"] = "RepairDm"
    else:
        decision["verdict"] = "HandleMismatch"
    return decision


OWN = jid("10003", "Pn", device=1)
OWN_LID = jid("100000000000003", "Lid", device=1)
PEER = jid("10001", "Pn")
GROUP = jid("120363000000000001", "Group")


def send_fixture():
    stanza = [("Text", "text"), ("Media", "media"),
              ("Reaction", "reaction"), ("Poll", "poll"),
              ("Event", "event"), ("Pay", "pay")]
    ciphertext = [("Whisper", "msg", False), ("PreKey", "pkmsg", True),
                  ("SenderKey", None, None), ("Plaintext", None, None)]
    addressing = [("Pn", "pn"), ("Lid", "lid")]
    category = [("Empty", ""), ("Peer", "peer")]
    fanout = [(0, 0, False, False), (3, 3, False, False),
              (3, 2, True, False), (2, 0, True, True), (1, 2, False, True)]
    errors = [
        ("NoRecipientDeviceError", "EncryptionFailed", [3, "no session"],
         "encryption failed for all 3 recipient device(s)"),
        ("NoRecipientDeviceError", "Unresolved", [],
         "no device resolved for the recipient"),
        ("DmStanzaError", "DeviceIdentity", ["bad identity"],
         "bad identity"),
        ("DmStanzaError", "SessionSetup", ["setup failed"],
         "setup failed"),
        ("DmStanzaError", "NoRecipientEncryptionFailed", [2, "gone"],
         "encryption failed for all 2 recipient device(s)"),
        ("DmStanzaError", "NoRecipientUnresolved", [],
         "no device resolved for the recipient"),
        ("DmStanzaError", "NoOwnDevice", [4],
         "encryption failed for all 4 own device(s)"),
        ("SessionPreflightError", "Load", ["load failed"], "load failed"),
        ("SessionPreflightError", "Restore", ["ignored"],
         "restoring checked-out session after pairwise retry pre-flight"),
        ("PeerStanzaError", "DeviceIdentity", ["bad identity"],
         "bad identity"),
        ("PeerStanzaError", "PreflightLoad", ["load failed"],
         "load failed"),
        ("PeerStanzaError", "PreflightRestore", ["ignored"],
         "restoring checked-out session after pairwise retry pre-flight"),
        ("PeerStanzaError", "Signal", ["signal failed"], "signal failed"),
        ("PeerStanzaError", "MissingDeviceIdentity", [],
         "peer pkmsg requires <device-identity> (account is None); "
         "refusing before message_encrypt to avoid advancing the "
         "sender chain"),
        ("PeerStanzaError", "UnexpectedCiphertext", [],
         "unexpected peer encryption message type"),
        ("GroupStanzaError", "DeviceIdentity", ["bad identity"],
         "bad identity"),
        ("GroupStanzaError", "Resolver", ["no route"], "no route"),
        ("GroupStanzaError", "MissingDistributionTargets", [],
         "required sender-key distribution has no targets"),
        ("GroupStanzaError", "MissingResolvedAddress", [],
         "a pre-resolved group encryption address is missing"),
        ("GroupStanzaError", "SessionSetup", ["setup failed"],
         "required sender-key session setup failed"),
        ("GroupStanzaError", "RequiredDistribution", ["incomplete"],
         "required sender-key distribution failed"),
        ("GroupStanzaError", "SenderKeyCreation", ["create failed"],
         "create failed"),
        ("GroupStanzaError", "GroupEncrypt", ["encrypt failed"],
         "group encrypt failed: encrypt failed"),
        ("RequiredDistributionCause", "Device", ["device failed"],
         "device failed"),
        ("RequiredDistributionCause", "Incomplete", [2, 5],
         "sender-key distribution encrypted 2 of 5 required targets"),
        ("RequiredDistributionCause", "PrimaryIncomplete", [1, 3],
         "sender-key distribution encrypted 1 of 3 primary targets;"
         "          a primary without the key cannot decrypt the "
         "message"),
        ("RequiredDistributionCause", "SessionSetup", ["setup failed"],
         "required sender-key session setup failed"),
        ("PairwiseRetryError", "InvalidEncryptionTarget", [],
         "pairwise retry encryption target must be a user device JID"),
        ("PairwiseRetryError", "InvalidDirectDestination", [],
         "direct retry destination must be a user JID"),
        ("PairwiseRetryError", "InvalidDirectRecipient", [],
         "direct retry recipient must be a user JID"),
        ("PairwiseRetryError", "InvalidParticipant", [],
         "participant retry target must be a user device JID"),
        ("PairwiseRetryError", "MissingAddressingMode", [],
         "group retry requires an addressing mode"),
        ("PairwiseRetryError", "UnexpectedAddressingMode", [],
         "broadcast retry must not carry a group addressing mode"),
        ("PairwiseRetryError", "InvalidParticipantDestination", [],
         "participant retry destination must be a group or broadcast "
         "list"),
        ("PairwiseRetryError", "MissingMessageId", [],
         "retry message ID must not be empty"),
        ("PairwiseRetryError", "InvalidRetryCount", [5],
         "retry count 5 must be below 5"),
        ("PairwiseRetryError", "MissingDeviceIdentity", [],
         "pairwise retry pkmsg requires <device-identity> (account is "
         "None); refusing before message_encrypt to avoid advancing "
         "the sender chain"),
        ("PairwiseRetryError", "UnexpectedCiphertext", [],
         "Unexpected encryption message type for pairwise retry"),
        ("PairwiseRetryError", "DeviceIdentity", ["bad identity"],
         "bad identity"),
        ("PairwiseRetryError", "PreflightLoad", ["load failed"],
         "load failed"),
        ("PairwiseRetryError", "PreflightRestore", ["ignored"],
         "restoring checked-out session after pairwise retry pre-flight"),
        ("PairwiseRetryError", "Signal", ["signal failed"],
         "signal failed"),
    ]
    partitions = []
    for devices, own_lid in [
        ([jid("10001", device=0), jid("10001", device=2),
          jid("10003", device=1), jid("10003", device=2)], None),
        ([jid("10003", device=2),
          jid("100000000000003", "Lid", device=1),
          jid("100000000000003", "Lid", device=4),
          jid("10001", device=0)], OWN_LID),
        ([], None),
        ([jid("10003", device=1)], None),
        ([jid("10001", device=2), jid("10002", device=0),
          jid("10003", device=3), jid("10001", device=0)], None),
    ]:
        devs, count = partition(devices, OWN, own_lid)
        partitions.append({
            "devices": devices, "own": OWN, "own_lid": own_lid,
            "valid": [render(d) for d in devs],
            "recipients": [render(d) for d in devs[:count]],
            "own_other": [render(d) for d in devs[count:]]})
    phash_sets = []
    for devices, own in [
        ([jid("10001", device=0), jid("10001", device=2),
          jid("10002", device=0)], OWN),
        ([jid("10001", device=99), jid("10002", "Hosted", device=0),
          jid("10001", device=0)], OWN),
        ([OWN, jid("10001", device=0)], OWN),
        ([], OWN),
        ([jid("100000000000001", "Lid", device=3),
          jid("100000000000002", "Lid", device=0)], OWN_LID),
    ]:
        phash_sets.append({
            "devices": devices, "own": own,
            "set": [render(d) for d in group_phash_set(devices, own)],
            "phash": participant_hash(group_phash_set(devices, own))})
    hashes = []
    for devices in [[], [PEER], [jid("10001", device=2), PEER],
                    [jid("10002", device=1), jid("10001", device=2), PEER],
                    [jid("100000000000001", "Lid", device=3)]]:
        hashes.append({"devices": devices,
                       "phash": participant_hash(devices)})
    retry_inputs = [None, "", "0", "1", "4", "5", "256", "999999999999",
                    "-1", "-99", "+3", " 2", "\t\n3abc", "1.5", "5abc",
                    "abc", "+", "-", "  ", "\u00a02", "\u00852",
                    "\ufeff2", "04", "  +4x", "3 "]
    reasons = [("UnknownError", 0, "unknown"), ("NoSession", 1, "no_session"),
               ("InvalidKey", 2, "invalid_key"),
               ("InvalidKeyId", 3, "invalid_key_id"),
               ("InvalidMessage", 4, "invalid_message"),
               ("InvalidSignature", 5, "invalid_signature"),
               ("FutureMessage", 6, "future_message"),
               ("BadMac", 7, "bad_mac"),
               ("InvalidSession", 8, "invalid_session"),
               ("InvalidMsgKey", 9, "invalid_msg_key"),
               ("BadBroadcastEphemeralSetting", 10,
                "bad_broadcast_ephemeral"),
               ("UnknownCompanionNoPrekey", 11, "unknown_companion"),
               ("AdvFailure", 12, "adv_failure"),
               ("StatusRevokeDelay", 13, "status_revoke_delay")]
    nacks = [("UnsupportedMessage", 415),
             ("StaleGroupAddressingMode", 421),
             ("NewChatMessagesCapped", 475), ("ParsingError", 487),
             ("UnrecognizedStanza", 488), ("UnrecognizedStanzaClass", 489),
             ("UnrecognizedStanzaType", 490), ("InvalidProtobuf", 491),
             ("InvalidHostedCompanionStanza", 493),
             ("MissingMessageSecret", 495),
             ("SignalErrorOldCounter", 496),
             ("MessageDeletedOnPeer", 499), ("UnhandledError", 500),
             ("UnsupportedAdminRevoke", 550),
             ("UnsupportedLIDGroup", 551), ("DBOperationFailed", 552)]
    ack_cases = []
    base = {"code": None, "error": None, "phash": "2:expected",
            "expected": "2:expected", "group": True, "scheduled": False,
            "scheduled_dm": False, "generation_matches": True,
            "has_id": True, "dm_devices": False}
    for patch in [
        {}, {"phash": None}, {"phash": "2:other"},
        {"error": "421"}, {"error": "420"}, {"code": "421"},
        {"code": "500", "error": "421"},
        {"code": "421", "error": "500"},
        {"error": "421", "generation_matches": False},
        {"error": "421", "scheduled": True},
        {"error": "421", "scheduled": True, "group": False},
        {"error": "421", "group": False},
        {"error": "500"}, {"error": "500", "phash": "2:other"},
        {"has_id": False}, {"has_id": False, "phash": "2:other"},
        {"group": False}, {"group": False, "phash": "2:other"},
        {"group": False, "phash": "2:other", "dm_devices": True},
        {"group": False, "phash": None, "dm_devices": True},
        {"phash": "2:other", "generation_matches": False},
        {"scheduled": True}, {"scheduled": True, "phash": "2:other"},
        {"scheduled_dm": True, "group": False, "phash": "2:other"},
        {"scheduled_dm": True, "group": False},
        {"scheduled_dm": True, "group": False, "phash": None},
        {"scheduled_dm": True, "group": False, "error": "421",
         "generation_matches": False},
        {"scheduled": True, "error": "421",
         "generation_matches": False},
        {"phash": "2:other", "error": "421"},
    ]:
        case = dict(base, **patch)
        case["decision"] = ack_decision(case)
        ack_cases.append(case)
    return {
        "stanza_types": [{"variant": v, "wire": w} for v, w in stanza],
        "ciphertext": [{"variant": v, "enc": e, "prekey": p}
                       for v, e, p in ciphertext],
        "addressing": [{"variant": v, "wire": w} for v, w in addressing],
        "category": [{"variant": v, "wire": w} for v, w in category],
        "fanout": [{"addressed": a, "encrypted": e,
                    "skipped_primary": s, "had_unregistered": u,
                    "partial": e < a} for a, e, s, u in fanout],
        "errors": [{"enum": e, "variant": v, "args": args,
                    "message": m} for e, v, args, m in errors],
        "partitions": partitions,
        "phash_sets": phash_sets,
        "hashes": hashes,
        "retry_counts": [{"input": raw,
                          "retry": list(retry_count(raw)),
                          "sender": sender_count(raw),
                          "bucket": bucket(raw)}
                         for raw in retry_inputs],
        "retry_reasons": [{"variant": v, "code": c, "label": label}
                          for v, c, label in reasons],
        "nacks": [{"variant": v, "code": c} for v, c in nacks],
        "ack_cases": ack_cases,
    }


def add_send_checks(add, send):
    add("send_constants", None, "send stanza and retry constants")
    for i, c in enumerate(send["stanza_types"]):
        add("stanza_type", i, f"stanza type {c['variant']}")
    for i, c in enumerate(send["ciphertext"]):
        add("ciphertext_kind", i, f"ciphertext kind {c['variant']}")
    for i, c in enumerate(send["addressing"]):
        add("addressing_mode", i, f"addressing mode {c['variant']}")
    for i, c in enumerate(send["category"]):
        add("message_category", i, f"message category {c['variant']}")
    add("message_category_other", None, "message category fallback")
    for i in range(len(send["fanout"])):
        add("recipient_fanout", i, "recipient fanout partial")
    for i, c in enumerate(send["errors"]):
        add("send_error", i, f"{c['enum']} {c['variant']}")
    add("primary_rejected", None, "primary device rejected message")
    add("distribution_policy", None, "sender key distribution policy")
    for i in range(len(send["partitions"])):
        add("dm_partition", i, "dm device partition")
    add("skdm_retain", None, "skdm distribution target retention")
    add("reportable_retain", None, "reportable sender key retention")
    for i in range(len(send["phash_sets"])):
        add("group_phash_set", i, "group phash set and hash")
    for i in range(len(send["hashes"])):
        add("participant_hash", i, "participant list hash")
    add("bcl_hash", None, "broadcast contact list hash validation")
    add("group_delta", None, "group repair device delta")
    add("stale_users", None, "stale device user selection")
    add("status_participants", None, "status participant assembly")
    add("pairwise_route", None, "pairwise retry route validation")
    add("pairwise_request", None, "pairwise retry request validation")
    for i, c in enumerate(send["retry_counts"]):
        add("retry_count", i, f"retry count {c['input']!r}")
    for i, c in enumerate(send["retry_reasons"]):
        add("retry_reason", i, f"retry reason {c['variant']}")
    add("retry_reason_unknown", None, "retry reason unknown code")
    add("session_recreation", None, "session recreation policy")
    add("registration", None, "registration mismatch and id parse")
    add("base_key_action", None, "base key action thresholds")
    add("include_keys", None, "retry key inclusion policy")
    add("receipt_meta_mode", None, "receipt meta mode gate")
    add("audience_envelope", None, "group audience envelope roundtrip")
    add("audience_envelope_bad", None, "group audience envelope rejects")
    add("group_retry_authorized", None, "group retry authorization")
    add("receipt_visibility", None, "receipt visibility self only")
    add("receipt_chunks", None, "receipt aggregate chunk sizes")
    add("receipt_addressing", None, "simple receipt addressing")
    add("delivery_receipt", None, "delivery receipt model")
    for i, c in enumerate(send["nacks"]):
        add("nack_reason", i, f"nack reason {c['variant']}")
    add("nack_unknown", None, "nack reason unknown code")
    add("nack_gates", None, "nack class and failure reason gates")
    for i in range(len(send["ack_cases"])):
        add("ack_decision", i, "ack phash bind and 421 decision")
    add("settlement_effect", None, "ack settlement service effect")
    add("invariant.phash_order", None, "participant hash order free")
    add("invariant.retry_cap", None, "retry count cap never wraps")
