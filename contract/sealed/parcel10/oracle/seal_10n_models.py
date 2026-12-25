#!/usr/bin/env python3
"""Oracle rule models for parcel 10 slice 10n fixtures.

Transcribed from the whatsapp-rust oracle pin
162a04aa152007cdb9f7fe817dfd8aa6381cc9d2 (src/client/
node_io.rs, app_state.rs, lid_pn.rs, messaging.rs,
extension_lifecycle.rs, http_clients/ureq-client,
storages/sqlite-storage). Read, not executed.
"""

from __future__ import annotations

import hashlib
import hmac

TAGS = [
    ("Ack", "ack"), ("Call", "call"), ("ChatState", "chatstate"),
    ("ErrorStanza", "error"), ("Failure", "failure"),
    ("InfoBanner", "ib"), ("Iq", "iq"), ("Message", "message"),
    ("Notification", "notification"), ("Presence", "presence"),
    ("Receipt", "receipt"), ("Status", "status"),
    ("StreamError", "stream:error"), ("Success", "success"),
    ("XmlStreamEnd", "xmlstreamend"),
]
TAG_WIRE = dict(TAGS)
WIRE_TAG = {wire: name for name, wire in TAGS}


def is_ping(iq_type, has_child, xmlns):
    type_ok = iq_type is None or iq_type == "get"
    return type_ok and (has_child or xmlns == "urn:xmpp:ping")


def is_critical(tag, ping):
    if tag in ("Success", "Failure", "StreamError", "Ack"):
        return True
    return tag == "Iq" and ping


def reaches_handler(tag, sender):
    if tag == "Message":
        return True
    return tag == "Status" and sender != "Newsletter"


def queues_group(hook, tag, ntype, has_from):
    return bool(hook and tag == "Notification"
                and ntype == "w:gp2" and has_from)


def processes_inline(tag, sender, queues, sync_ack, raw,
                     receipt_handler, ack_handler):
    if tag in ("Success", "Failure", "StreamError", "Message",
               "InfoBanner"):
        return True
    if tag == "Status":
        return sender != "Newsletter"
    if tag == "Notification":
        return queues
    if tag == "Receipt":
        return not sync_ack and not raw and not receipt_handler
    if tag == "Ack":
        return not raw and not ack_handler
    return False


def dispatch_route(tag, sender, fallback):
    if tag in ("Iq", "Notification", "Ack", "Receipt",
               "Message", "Presence"):
        return tag
    if tag == "Status" and sender != "Newsletter":
        return "Message"
    return "Fallback" if fallback else "Unhandled"


def cancels_ack(tag, sender):
    if tag == "Message":
        return sender in ("StatusBroadcast", "Newsletter")
    if tag == "Status":
        return sender != "Newsletter"
    return False


def should_ack(tag, sender, has_id, has_from):
    if tag in ("Receipt", "Notification", "Call"):
        needs = True
    elif tag == "Message":
        needs = sender in ("Newsletter", "StatusBroadcast")
    elif tag == "Status":
        needs = sender != "Newsletter"
    else:
        needs = False
    return needs and has_id and has_from


def claim_settlement(deferred, modeled, has_id, has_from):
    if deferred:
        return "DeferredAck"
    if not modeled and has_id and has_from:
        return "ClaimAck"
    return "None"


def decrypt_streak(outcomes):
    failures = 0
    trips = []
    for outcome in outcomes:
        if outcome == "Failed":
            failures += 1
            trips.append(failures >= 5)
        else:
            failures = 0
            trips.append(False)
    return failures, trips


def stream_error(code, conflict, xml_bad, ack_child):
    base = dict(disconnect=False, expected=False, stop=False,
                invalidate=False, unexpected=False, penalty=0,
                terminal="none", event="StreamError")
    if conflict:
        base.update(disconnect=True, expected=True, stop=True,
                    invalidate=True)
        base["terminal"] = {
            "replaced": "Conflict:Replaced",
            "device_removed": "Conflict:DeviceRemoved",
        }.get(conflict, "Conflict:Unknown")
        base["event"] = ("StreamReplaced" if conflict == "replaced"
                         else "LoggedOut")
        return base
    if code == "515":
        base.update(disconnect=True, expected=True,
                    invalidate=True, event="none")
    elif code in ("516", "401"):
        base.update(disconnect=True, expected=True, stop=True,
                    invalidate=True,
                    terminal=f"StreamErrorCode:{code}",
                    event="LoggedOut")
    elif code == "409":
        base.update(disconnect=True, expected=True, stop=True,
                    invalidate=True,
                    terminal="StreamErrorCode:409",
                    event="StreamReplaced")
    elif code == "429":
        base.update(disconnect=True, invalidate=True,
                    unexpected=True, penalty=5)
    elif code == "503":
        base.update(disconnect=True, invalidate=True,
                    unexpected=True, event="none")
    else:
        numeric = int(code) if code.isdigit() else None
        if (numeric is not None and 500 <= numeric < 600) or xml_bad:
            base.update(disconnect=True, invalidate=True,
                        unexpected=True)
        elif ack_child:
            base["event"] = "StreamError:ack-owed"
    return base


def stream_summary(d):
    b = lambda v: "true" if v else "false"  # noqa: E731
    return (f"disconnect={b(d['disconnect'])};expected={b(d['expected'])};"
            f"stop={b(d['stop'])};invalidate={b(d['invalidate'])};"
            f"unexpected={b(d['unexpected'])};penalty={d['penalty']};"
            f"terminal={d['terminal']};event={d['event']}")


def group_repair_left(ack_at, now, minutes):
    effective = minutes if minutes > 0 else 5
    return max(0, ack_at + effective * 60000 - now)


# --- App state ---

PATCH_RANK = {
    "CriticalBlock": 0, "CriticalUnblockLow": 1, "Regular": 2,
    "RegularHigh": 3, "RegularLow": 4, "Unknown": 5,
}


def collection_bits(names):
    bits = 0
    for name in names:
        bits |= 1 << PATCH_RANK[name]
    return bits


def collection_names(bits):
    return [name for name, rank in sorted(
        PATCH_RANK.items(), key=lambda kv: kv[1])
        if bits & (1 << rank)]


def global_iq(direct, code, backoff_secs):
    if not direct or code is None:
        return "none"
    if code in (400, 404, 405, 406):
        return "Fatal"
    floor = 0
    if backoff_secs is not None:
        floor = min(backoff_secs * 1000, 3600000)
    return f"RetryAfter:{floor}"


def key_classify(peers, failures, timed_out):
    total = failures + timed_out
    if total == 0:
        return "AllPeers"
    if total >= peers:
        return f"KeyRequestFailedAll:{peers}"
    return "SomePeers"


def finalize_peers(devices, current, primary):
    kept = sorted({d for d in devices if d != current})
    if not kept and current != primary:
        kept = [primary]
    return kept or None


def fingerprint(key_byte, ident):
    digest = hmac.new(bytes([key_byte]) * 32, ident.encode(),
                      hashlib.sha256).digest()
    return "id#" + digest[:8].hex()


INDEX_SHAPES = {
    "star": ["Jid", "Opaque", "Flag", "Jid"],
    "deleteMessageForMe": ["Jid", "Opaque", "Flag", "Jid"],
    "label_message": ["Opaque", "Jid", "Opaque", "Flag", "Jid"],
    "label_jid": ["Opaque", "Jid"],
    "call_log": ["Jid", "Opaque", "Flag"],
    "deleteChat": ["Jid", "Flag"],
    "clearChat": ["Jid", "Flag", "Flag"],
    "mute": ["Jid"], "pin": ["Jid"], "pin_v1": ["Jid"],
    "archive": ["Jid"], "contact": ["Jid"],
    "mark_chat_as_read": ["Jid"], "markChatAsRead": ["Jid"],
    "lock": ["Jid"], "userStatusMute": ["Jid"],
    "quick_reply": ["Opaque"], "note_edit": ["Opaque"],
    "label_edit": ["Opaque"], "nct_salt_sync": ["Opaque"],
    "setting_pushName": ["Opaque"],
    "setting_disableLinkPreviews": ["Opaque"],
    "setting_unarchiveChats": ["Opaque"],
    "favoriteSticker": ["Opaque"],
    "removeRecentSticker": ["Opaque"],
}


# --- LID-PN ---

SOURCES = [
    "Usync", "PeerPnMessage", "PeerLidMessage",
    "RecipientLatestLid", "MigrationSyncLatest",
    "MigrationSyncOld", "BlocklistActive", "BlocklistInactive",
    "Pairing", "DeviceNotification", "Other",
]


def write_policy(source, unseen, exact):
    mismatch = not unseen and not exact
    if source == "Usync":
        return (unseen or mismatch, False)
    if source in ("PeerPnMessage", "PeerLidMessage"):
        return (unseen, False)
    if source in ("RecipientLatestLid", "MigrationSyncLatest",
                  "MigrationSyncOld", "BlocklistActive",
                  "BlocklistInactive"):
        return (not exact, False)
    return (unseen, mismatch)


def stale_source(source):
    return source in ("MigrationSyncOld", "BlocklistInactive")


def record_decide(source, can_skip, current, reverse, lid, phone,
                  persisted, pending, has_entry, now):
    if can_skip:
        return ("Skipped", "None", 0, False)
    exact = current == lid
    forward_evicted = current is None and reverse == phone
    if exact or forward_evicted:
        if not has_entry:
            return ("Skipped", "None", 0, False)
        if persisted == "Unpersisted":
            work = "Full"
        elif persisted == "RegistryPending":
            work = "RegistryOnly"
        elif exact and pending:
            work = "Full"
        else:
            work = "None"
        return ("Written", work, 0, work != "None")
    write, needs_usync = write_policy(
        source, reverse is None, exact)
    if write:
        fresh = current is None
        return ("Written", "Full" if fresh else "None",
                0 if stale_source(source) else now, fresh)
    if needs_usync:
        return ("NeedsUsync", "None", 0, False)
    return ("Skipped", "None", 0, False)


def batch_dedup(mappings):
    kept = {}
    for position, (lid, phone) in enumerate(mappings):
        kept[phone] = (position, lid)
    ordered = sorted(kept.items(), key=lambda kv: kv[1][0])
    return [(lid, phone) for phone, (_, lid) in ordered]


def pair_current(forward, reverse, pn, lid, durable):
    if forward is not None and forward != lid:
        return False
    if reverse is not None and reverse != pn:
        return False
    if forward is not None and reverse is not None:
        return True
    return durable


# --- Messaging ---

def check_payload(data):
    if not data:
        return "EmptyData"
    if data[0] != 0:
        return f"UnexpectedFormatByte:{data[0]}"
    if len(data) == 1:
        return "EmptyData"
    return "Ok"


def burst_results(frames, fail_at, send_ok):
    out = []
    failed = False
    for i in range(frames):
        if failed or i == fail_at:
            failed = True
            out.append("ChannelClosed")
        elif i < len(send_ok) and send_ok[i]:
            out.append("Sent")
        else:
            out.append("SendFailed")
    return out


def edit_route(chat_ok, own_ok, has_secret, creator_valid,
               community):
    if not chat_ok:
        return "RejectNotChatOperation"
    if not own_ok:
        return "RejectNotOwn"
    if has_secret:
        return ("EncryptedEdit" if creator_valid
                else "InvalidRequest:invalid original creator")
    if community:
        return ("InvalidRequest:community announcement group "
                "edits require EditRequest::with_secret and the "
                "original message secret")
    return "PlainEdit"


# --- Extension lifecycle ---

def scope_transition(state, op):
    value = {"Open": 0, "Ready": 1, "Cancelled": 2,
             "Closed": 3}[state]
    if op == "ready":
        return ("Ready", True) if state == "Open" else (state, False)
    if op == "cancel":
        return (("Cancelled", True) if value < 2
                else (state, False))
    return ("Closed", value < 2)


def queue_push(pending, overflowed, callback):
    pending = list(pending)
    overflowed = overflowed or len(pending) >= 64
    dropped = 0
    if overflowed and callback == "Ready":
        dropped = pending.count("Ready")
        pending = [c for c in pending if c != "Ready"]
    pending.append(callback)
    return pending, overflowed, dropped


def queue_finish(pending, shutdown, drain, overflowed, no_open):
    pending = list(pending)
    dropped = 0
    if shutdown == "Requested" and overflowed:
        shutdown = "Compacted"
        dropped = pending.count("Ready")
        pending = [c for c in pending if c != "Ready"]
    if no_open and shutdown in ("Requested", "Compacted"):
        shutdown = "Enqueued"
        pending.append("Shutdown")
    spawn = bool(pending) and not drain
    return pending, shutdown, drain or spawn, dropped, spawn


# --- HTTP pool / streaming ---

def close_token(values):
    for value in values:
        for element in value.split(","):
            if element.strip().lower() == "close":
                return True
    return False


def pool_report(default_agent, requested):
    if not default_agent:
        return "connections=<none>;buffers=<none>"
    if not requested:
        return "connections=0;buffers=0"
    return "connections=3;buffers=98304"


def pool_expire(idle, now):
    kept = [(h, t) for h, t in idle if now - t <= 15000]
    return kept, len(idle) - len(kept)


def pool_checkout(idle, host, now):
    kept, _ = pool_expire(idle, now)
    reused = False
    out = []
    for entry in kept:
        if entry[0] == host and not reused:
            reused = True
        else:
            out.append(entry)
    return out, reused


def pool_checkin(idle, host, now, close, truncated):
    if close:
        return idle, "DroppedClose"
    if truncated:
        return idle, "DroppedTruncated"
    kept, _ = pool_expire(idle, now)
    if sum(1 for h, _ in kept if h == host) >= 2:
        return kept, "DroppedPerHostCap"
    if len(kept) >= 3:
        return kept, "DroppedPoolCap"
    return kept + [(host, now)], "Pooled"


def stream_read(delivered, cap, available, want, finished):
    if finished:
        return delivered, 0, False, True
    room = max(0, cap - delivered)
    take = min(available, want)
    truncated = take > room
    take = min(take, room)
    return delivered + take, take, truncated, take == 0


def chunk_plan(body_len, chunk_size, cap):
    if chunk_size == 0:
        return []
    total = min(body_len, cap)
    out = []
    sent = 0
    while sent < total:
        take = min(chunk_size, total - sent)
        out.append(take)
        sent += take
    return out
