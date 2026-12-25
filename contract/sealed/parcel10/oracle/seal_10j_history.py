#!/usr/bin/env python3
"""Typed history-sync fixtures for slice 10j. Imported by seal_10j.py."""

from __future__ import annotations


def opt(value):
    return "<none>" if value is None else str(value)


# --- Typed history-sync model ---

def varint(value):
    value &= (1 << 64) - 1
    out = bytearray()
    while True:
        byte = value & 0x7F
        value >>= 7
        if value:
            out.append(byte | 0x80)
        else:
            out.append(byte)
            return bytes(out)


def f_var(field, value):
    return varint(field << 3) + varint(value)


def f_bytes(field, payload):
    return varint(field << 3 | 2) + varint(len(payload)) + payload


def f_str(field, text):
    return f_bytes(field, text.encode())


SYNC_NAMES = {0: "INITIAL_BOOTSTRAP", 1: "INITIAL_STATUS_V3", 2: "FULL",
              3: "RECENT", 4: "PUSH_NAME", 5: "NON_BLOCKING_DATA",
              6: "ON_DEMAND", 9: "RECENT_CONVERSATIONS_ON_DEMAND"}


def conversation_bytes(spec):
    out = f_str(1, spec["id"])
    for order in spec.get("orders", []):
        msg = f_bytes(1, b"\x08\x01")
        if order is not None:
            msg += f_var(2, order)
        out += f_bytes(2, msg)
    if "unread" in spec:
        out += f_var(6, spec["unread"])
    if "archived" in spec:
        out += f_var(16, 1 if spec["archived"] else 0)
    if "name" in spec:
        out += f_str(13, spec["name"])
    if "tc" in spec:
        out += f_bytes(21, bytes(spec["tc"]))
        out += f_var(22, spec["tc_ts"])
    if "pn" in spec:
        out += f_str(39, spec["pn"])
    if "lid" in spec:
        out += f_str(42, spec["lid"])
    if "pinned" in spec:
        out += f_var(24, spec["pinned"])
    if "ephemeral" in spec:
        out += f_var(9, spec["ephemeral"])
    if "last_ts" in spec:
        out += f_var(5, spec["last_ts"])
    if "unknown" in spec:
        out += f_var(200, spec["unknown"])
    return out


def conversation_summary(spec):
    return ";".join([
        f"id={spec['id']}",
        "orders=" + ",".join(opt(o) for o in spec.get("orders", [])),
        f"unread={opt(spec.get('unread'))}",
        f"archived={opt(str(spec['archived']).lower() if 'archived' in spec else None)}",
        f"name={opt(spec.get('name'))}",
        f"tc={opt(len(spec['tc']) if 'tc' in spec else None)}",
        f"tc_ts={opt(spec.get('tc_ts'))}",
        f"pn={opt(spec.get('pn'))}", f"lid={opt(spec.get('lid'))}",
        f"pinned={opt(spec.get('pinned'))}",
        f"ephemeral={opt(spec.get('ephemeral'))}",
        f"last_ts={opt(spec.get('last_ts'))}",
        f"unknown={1 if 'unknown' in spec else 0}",
    ])


CALL_RESULTS = ["CONNECTED", "REJECTED", "CANCELLED",
                "ACCEPTEDELSEWHERE", "MISSED", "INVALID",
                "UNAVAILABLE", "UPCOMING", "FAILED", "ABANDONED",
                "ONGOING"]


def call_bytes(spec):
    out = b""
    if "result" in spec:
        out += f_var(1, spec["result"])
    if "dnd" in spec:
        out += f_var(2, 1 if spec["dnd"] else 0)
    if "silence" in spec:
        out += f_var(3, spec["silence"])
    if "duration" in spec:
        out += f_var(4, spec["duration"])
    if "start" in spec:
        out += f_var(5, spec["start"])
    if "incoming" in spec:
        out += f_var(6, 1 if spec["incoming"] else 0)
    if "video" in spec:
        out += f_var(7, 1 if spec["video"] else 0)
    if "call_id" in spec:
        out += f_str(11, spec["call_id"])
    if "group" in spec:
        out += f_str(13, spec["group"])
    for user, result, guest in spec.get("participants", []):
        part = f_str(1, user)
        if result is not None:
            part += f_var(2, result)
        if guest is not None:
            part += f_bytes(3, f_str(1, guest))
        out += f_bytes(14, part)
    if "type" in spec:
        out += f_var(15, spec["type"])
    if "unknown" in spec:
        out += f_bytes(99, b"zz")
    return out


def call_summary(spec):
    result = spec.get("result")
    parts = ",".join(
        f"{user}:{opt(CALL_RESULTS[r] if r is not None and 0 <= r < len(CALL_RESULTS) else ('UNKNOWN' if r is not None else None))}:{opt(guest)}"
        for user, r, guest in spec.get("participants", []))
    return ";".join([
        "result=" + opt(CALL_RESULTS[result] if result is not None
                        and 0 <= result < len(CALL_RESULTS)
                        else ("UNKNOWN" if result is not None else None)),
        f"dnd={opt(str(spec['dnd']).lower() if 'dnd' in spec else None)}",
        f"duration={opt(spec.get('duration'))}",
        f"start={opt(spec.get('start'))}",
        f"incoming={opt(str(spec['incoming']).lower() if 'incoming' in spec else None)}",
        f"video={opt(str(spec['video']).lower() if 'video' in spec else None)}",
        f"call_id={opt(spec.get('call_id'))}",
        f"group={opt(spec.get('group'))}",
        f"participants={parts}",
        f"type={opt(spec.get('type'))}",
        f"unknown={1 if 'unknown' in spec else 0}",
    ])


def history_fixture():
    conversations = [
        {"id": "111@s.whatsapp.net", "orders": [1, 2], "unread": 3,
         "archived": True, "name": "Alice", "last_ts": 1700000000},
        {"id": "222@lid", "orders": [], "pn": "222@s.whatsapp.net",
         "lid": "222@lid", "tc": [1, 2, 3], "tc_ts": 99},
        {"id": "333@g.us", "orders": [None], "pinned": 2,
         "ephemeral": 86400, "unknown": 7},
        {"id": "", "orders": [5]},
        {"id": "444@s.whatsapp.net", "unread": 0, "archived": False},
    ]
    calls = [
        {"result": 0, "duration": 65, "start": 1700000000,
         "incoming": True, "video": False, "call_id": "ABC",
         "participants": [("111@s.whatsapp.net", 0, "Alice"),
                          ("222@s.whatsapp.net", 4, None)],
         "type": 0},
        {"result": 4, "incoming": False, "group": "333@g.us"},
        {"result": 99, "dnd": True, "silence": 2, "unknown": 1},
        {},
        {"result": 10, "duration": -5, "type": 2},
    ]
    typed_cases = []
    specs = [
        {"sync": 0, "convs": [0], "pushnames": [("111", "Alice")],
         "salt": [9, 8, 7], "chunk": 1, "progress": 50},
        {"sync": 3, "convs": [1, 2], "calls": [0],
         "mappings": [("111@s.whatsapp.net", "999@lid")]},
        {"sync": 6, "convs": [], "status": 2, "stickers": 1,
         "unknown": 5},
        {"sync": 42, "convs": [3]},
        {"sync": 4, "pushnames": [("111", "-"), ("222", "Bob")]},
        {"sync": 5, "calls": [1, 2], "inline": True, "nonce": "n1"},
    ]
    for spec in specs:
        data = f_var(1, spec["sync"])
        for index in spec.get("convs", []):
            data += f_bytes(2, conversation_bytes(conversations[index]))
        for _ in range(spec.get("status", 0)):
            data += f_bytes(3, b"\x08\x01")
        if "chunk" in spec:
            data += f_var(5, spec["chunk"])
        if "progress" in spec:
            data += f_var(6, spec["progress"])
        for pid, name in spec.get("pushnames", []):
            data += f_bytes(7, f_str(1, pid) + f_str(2, name))
        for _ in range(spec.get("stickers", 0)):
            data += f_bytes(11, b"\x08\x02")
        for index in spec.get("calls", []):
            data += f_bytes(13, call_bytes(calls[index]))
        for pn, lid in spec.get("mappings", []):
            data += f_bytes(15, f_str(1, pn) + f_str(2, lid))
        if "nonce" in spec:
            data += f_str(16, spec["nonce"])
        if "salt" in spec:
            data += f_bytes(19, bytes(spec["salt"]))
        if "inline" in spec:
            data += f_var(21, 1 if spec["inline"] else 0)
        if "unknown" in spec:
            data += f_var(100, spec["unknown"])
        want = ";".join([
            "sync=" + SYNC_NAMES.get(spec["sync"], "UNKNOWN"),
            f"sync_raw={spec['sync']}",
            "convs=" + ",".join(conversations[i]["id"]
                                 for i in spec.get("convs", [])),
            f"status={spec.get('status', 0)}",
            f"chunk={opt(spec.get('chunk'))}",
            f"progress={opt(spec.get('progress'))}",
            "pushnames=" + ",".join(
                f"{pid}:{name}" for pid, name in
                spec.get("pushnames", [])),
            f"stickers={spec.get('stickers', 0)}",
            f"calls={len(spec.get('calls', []))}",
            "mappings=" + ",".join(
                f"{pn}>{lid}" for pn, lid in spec.get("mappings", [])),
            f"nonce={opt(spec.get('nonce'))}",
            "salt=" + (bytes(spec["salt"]).hex()
                       if "salt" in spec else "<none>"),
            f"inline={opt(str(spec['inline']).lower() if 'inline' in spec else None)}",
            f"unknown={1 if 'unknown' in spec else 0}",
        ])
        typed_cases.append({"hex": data.hex(), "want": want})
    errors = [
        (b"\x08", "ProtobufDecodeError"),
        (b"\x00\x01", "ProtobufDecodeError"),
        (f_str(1, "x"), "ProtobufDecodeError"),
        (f_var(2, 5), "ProtobufDecodeError"),
        (f_bytes(2, b"\x0a\x05ab"), "ProtobufDecodeError"),
        (f_bytes(2, f_bytes(1, b"\xff\xfe")), "ProtobufDecodeError"),
        (varint(2 << 3 | 2) + varint(100) + b"ab",
         "ProtobufDecodeError"),
        (b"\x0b\x01", "ProtobufDecodeError"),
        (f_var(1, 3) + b"\x12\x03\x0a\x05a", "ProtobufDecodeError"),
    ]
    good = conversation_bytes(conversations[0])
    bad = f_bytes(1, b"\xff")
    stream_specs = [
        ("drain", f_var(1, 3) + f_bytes(2, good)
         + f_bytes(7, f_str(1, "111") + f_str(2, "Alice"))
         + f_bytes(2, conversation_bytes(conversations[1]))
         + f_bytes(19, b"\x01\x02"), 0,
         "convs=111@s.whatsapp.net,222@lid;skipped=0;sync=RECENT;"
         "pushnames=111:Alice;salt=0102"),
        ("drain", f_bytes(2, bad) + f_bytes(2, good) + f_var(1, 0), 0,
         "convs=111@s.whatsapp.net;skipped=1;"
         "sync=INITIAL_BOOTSTRAP;pushnames=;salt=<none>"),
        ("drain", f_var(1, 4)
         + f_bytes(7, f_str(1, "111") + f_str(2, "Alice")), 0,
         "convs=;skipped=0;sync=PUSH_NAME;pushnames=111:Alice;"
         "salt=<none>"),
        ("remainder", f_bytes(2, good) + f_var(1, 2), 1,
         "sync=FULL;convs=0;salt=<none>"),
        ("remainder", f_bytes(2, good) + f_var(1, 2), 0,
         "UnreadConversations"),
        ("remainder", f_var(1, 2) + f_bytes(19, b"\x05"), 0,
         "sync=FULL;convs=0;salt=05"),
    ]
    stream_cases = [{"hex": data.hex(), "mode": mode, "read": read,
                     "want": want}
                    for mode, data, read, want in stream_specs]
    return {
        "conversations": [
            {"hex": conversation_bytes(spec).hex(),
             "want": conversation_summary(spec)}
            for spec in conversations],
        "calls": [{"hex": call_bytes(spec).hex(),
                   "want": call_summary(spec)} for spec in calls],
        "typed": typed_cases,
        "errors": [{"hex": data.hex(), "want": want}
                   for data, want in errors],
        "stream": stream_cases,
        "names": [{"sync": value, "want": SYNC_NAMES.get(value, "UNKNOWN")}
                  for value in (0, 1, 2, 3, 4, 5, 6, 7, 9, -1)],
    }
