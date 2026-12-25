#!/usr/bin/env python3
"""Seal parcel 11 slice 11b fixtures from independent models.

Rules transcribed from oracle pin 162a04aa (read, not executed):
signaling phase table, stale-offer route, event queue policy,
registry generations/ringing, engine deadlines/readiness,
driver queue shedding and pacer. Candidate code is not read.
"""
from __future__ import annotations

import hashlib
import itertools
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
CONTRACT = ROOT / "contract" / "sealed" / "parcel11"
PIN = "162a04aa152007cdb9f7fe817dfd8aa6381cc9d2"
NEVER = 2**64 - 1

CASES: list[dict] = []


def add(kind: str, desc: str, **fields) -> None:
    CASES.append({"kind": kind, "desc": desc, **fields})


# --- Session models ---

PHASES = ["Idle", "Calling", "Ringing", "WaitingRoom",
          "Connecting", "Active", "Ended"]
RANK = dict(zip(PHASES, [0, 1, 2, 2, 3, 4, 5]))


def transition(direction, frm, to):
    if frm == "Ended":
        return False
    if to == "Ended":
        return True
    if frm == to:
        return True
    if frm == "Idle":
        return to == "Calling" and direction == "Outgoing"
    return RANK[to] > RANK[frm]


for direction in ["Outgoing", "Incoming"]:
    for frm, to in itertools.product(PHASES, repeat=2):
        add("transition", f"{direction} {frm} to {to}",
            direction=direction, **{"from": frm, "to": to},
            expected=transition(direction, frm, to))
for phase in PHASES:
    add("phase_rank", f"rank {phase}", phase=phase,
        expected=RANK[phase])

ACTIONS = {
    "Offer": "offer", "OfferNotice": "offer_notice",
    "PreAccept": "preaccept", "Accept": "accept",
    "Reject": "reject", "Terminate": "terminate",
    "Transport": "transport", "RelayLatency": "relaylatency",
    "VideoState": "video", "GroupUpdate": "group_update",
    "EncRekey": "enc_rekey",
    "WaitingRoomUpdate": "waiting_room_update",
    "RaiseHand": "user_action", "ScreenShare": "screen_share",
    "MuteV2": "mute_v2",
}
for kind, wire in ACTIONS.items():
    add("action_wire", f"action {wire}", action=kind, wire=wire)
for wire in ["bogus", "", "OFFER", "offer-notice"]:
    add("action_unknown", f"unknown action {wire!r}", wire=wire)

VIDEO = {
    "Disabled": 0, "Enabled": 1, "Paused": 2,
    "UpgradeRequest": 3, "UpgradeAccept": 4,
    "UpgradeReject": 5, "Stopped": 6,
    "UpgradeRejectByTimeout": 7, "UpgradeCancel": 8,
    "UpgradeCancelByTimeout": 9, "UnknownPeer": 10,
    "UpgradeRequestV2": 11, "Error": 20,
}
INACTIVE = {"Disabled", "UpgradeReject", "Stopped",
            "UpgradeRejectByTimeout", "UpgradeCancel",
            "UpgradeCancelByTimeout", "Error"}
for code, wire in VIDEO.items():
    add("video_state", f"video {code}", code=code, wire=wire,
        inactive=code in INACTIVE,
        upgrade=code in ("UpgradeRequest", "UpgradeRequestV2"))
for wire in [-1, 12, 19, 21, 99]:
    add("video_unknown", f"video wire {wire}", wire=wire)


def offer_route(ended, queued, reason):
    if ended:
        if reason == "accepted_elsewhere":
            return "EndedElsewhereAccepted"
        if reason == "rejected_elsewhere":
            return "EndedElsewhereRejected"
        return "MissedEnded"
    if queued is not None and queued >= 30:
        return "MissedOffline"
    return "Ring"


for ended, queued, reason in itertools.product(
        [False, True], [None, 0, 2, 29, 30, 31, 3600],
        [None, "accepted_elsewhere", "rejected_elsewhere",
         "timeout", "group_call_ended", "busy"]):
    add("offer_route", f"offer ended={ended} queued={queued}",
        call_ended=ended, queued=queued, reason=reason,
        expected=offer_route(ended, queued, reason))


def terminate_outcome(ringing, reason):
    if reason == "accepted_elsewhere":
        return "EndedElsewhereAccepted"
    if reason == "rejected_elsewhere":
        return "EndedElsewhereRejected"
    return "MissedRemote" if ringing else "Ended"


for ringing, reason in itertools.product(
        [False, True],
        [None, "accepted_elsewhere", "rejected_elsewhere",
         "timeout", "group_call_ended", ""]):
    add("terminate", f"terminate ringing={ringing}",
        ringing=ringing, reason=reason,
        expected=terminate_outcome(ringing, reason))
for reason, outcome, keeps in [
        (None, "Declined", False), ("busy", "DeviceBusy", True),
        ("enc", "DeviceEnc", True), ("declined", "Other", False),
        ("", "Other", False)]:
    add("reject", f"reject {reason!r}", reason=reason,
        outcome=outcome, keeps=keeps)

# --- Constants ---

CONSTANTS = [
    ("never_ms", NEVER), ("keepalive_ms", 1000),
    ("rtcp_ms", 1500), ("min_peer_keyframe_interval_ms", 1000),
    ("min_immediate_peer_keyframe_interval_ms", 200),
    ("allocate_timeout_ms", 10000), ("playout_ms", 20),
    ("app_data_retransmit_ms", 50),
    ("app_data_retransmit_count", 10),
    ("max_pending_reactions", 64), ("playout_drain", 320),
    ("mic_frame_samples", 960), ("max_prime_ticks", 10),
    ("max_invalid_audio_warnings", 3),
    ("default_event_queue_capacity", 64),
    ("max_event_queue_bytes", 1048576),
    ("max_ringing_calls", 256),
    ("max_ringing_call_id_bytes", 65536),
    ("max_ringing_group_calls", 64),
    ("max_pending_initial_group_controls", 64),
    ("pending_initial_group_control_ttl_secs", 10),
    ("send_queue_batch_cap", 64),
    ("send_queue_byte_cap", 2097152),
    ("relay_reconnect_timeout_ms", 10000),
    ("transport_video_congestion_bytes", 15000),
    ("stale_offer_queued_secs", 30),
]
for fn, value in CONSTANTS:
    add("constant", f"constant {fn}", fn=fn, expected=value)
for fn, value in [
        ("voip_subsystem_name", "voip"),
        ("collection_pending_link_updates",
         "pending_link_updates"),
        ("collection_active_calls", "active_calls"),
        ("collection_pending_outgoing", "pending_outgoing")]:
    add("constant_str", f"constant {fn}", fn=fn, expected=value)

# --- Events ---

EVENTS = [
    "RelayAllocated", "MediaConnected", "ForeignAudio",
    "ForeignGroupAudio", "AudioFormatMismatch",
    "RelayAllocateFailed", "RelayAllocateTimedOut",
    "MediaSetupFailed", "RelayReconnectTimedOut",
    "PeerVideoStateChanged", "VideoKeyframeNeeded",
    "GroupUpdated", "WaitingRoomUpdated",
    "WaitingRoomHeartbeatFailed", "GroupControlRejected",
    "GroupRekeyFailed", "HandRaised", "ScreenShareChanged",
    "PeerMuteChanged", "Reaction", "RtcpReceived",
    "OutboundMediaDropped", "AudioSilent",
    "AudioCodecSwitched", "AudioCodecSourceIsFixed",
    "AudioReceptionStalled", "Closed",
]
TERMINAL = {"RelayAllocateFailed", "RelayAllocateTimedOut",
            "MediaSetupFailed", "Closed"}
FORCED = {"RelayAllocated", "RelayAllocateFailed",
          "RelayAllocateTimedOut", "RelayReconnectTimedOut",
          "AudioReceptionStalled", "AudioCodecSourceIsFixed"}
for kind in EVENTS:
    add("event_kind", f"event {kind}", event=kind,
        terminal=kind in TERMINAL, forced=kind in FORCED)


def event_heap(kind, p, close, inline):
    g = lambda k: p.get(k, 0)
    if kind == "ForeignAudio":
        return g("data_len")
    if kind == "ForeignGroupAudio":
        return g("data_len") + g("sender_heap") + g("device_heap")
    if kind == "AudioFormatMismatch":
        return g("rates_capacity") * 4
    if kind in ("GroupUpdated", "WaitingRoomUpdated"):
        return inline + g("snapshot_heap")
    if kind in ("HandRaised", "ScreenShareChanged",
                "PeerMuteChanged"):
        return g("participant_heap")
    if kind == "Reaction":
        return (g("participant_heap") + g("device_heap")
                + g("emoji_capacity"))
    if kind == "RtcpReceived":
        return (g("packet_types_capacity")
                + g("referenced_capacity") * 4
                + g("report_blocks_capacity") * 32
                + g("report_ext_bytes")
                + g("feedback_capacity") * 16
                + g("feedback_fci_bytes"))
    if kind == "MediaSetupFailed":
        return g("reason_capacity")
    if kind == "Closed":
        return g("reason_capacity") if close in (
            "SendFailed", "SetupFailed") else 0
    if kind == "PeerVideoStateChanged":
        return g("source_heap") + g("creator_heap")
    return 0


PARTS = {"data_len": 11, "sender_heap": 3, "device_heap": 5,
         "rates_capacity": 4, "snapshot_heap": 100,
         "participant_heap": 7, "emoji_capacity": 9,
         "reason_capacity": 13, "source_heap": 17,
         "creator_heap": 19, "packet_types_capacity": 2,
         "referenced_capacity": 3, "report_blocks_capacity": 2,
         "report_ext_bytes": 6, "feedback_capacity": 1,
         "feedback_fci_bytes": 8}
for kind in EVENTS:
    for close in ["Local", "SendFailed"]:
        add("event_heap", f"heap {kind} {close}", event=kind,
            parts=PARTS, close=close, inline=40,
            expected=event_heap(kind, PARTS, close, 40))


class EventQueue:
    def __init__(self, capacity):
        self.capacity = capacity
        self.closed = False
        self.items = []

    def try_send(self, kind):
        if self.closed or len(self.items) >= self.capacity:
            return False
        self.items.append(kind)
        return True

    def force_send(self, kind):
        if self.closed or self.capacity == 0:
            return False
        evicted = None
        if len(self.items) >= self.capacity:
            evicted = self.items.pop(0)
        self.items.append(kind)
        if evicted == "VideoKeyframeNeeded":
            if self.capacity <= 1:
                self.items = ["VideoKeyframeNeeded"]
                return False
            self.items.pop(0)
            self.items.append("VideoKeyframeNeeded")
        return True

    def publish(self, kind, heap, inline):
        eff = self.capacity or 1
        if inline + heap > 1048576 // eff:
            return False
        return self.force_send(kind)

    def recv(self):
        if not self.items:
            return "Closed" if self.closed else "Empty"
        return self.items.pop(0)


def queue_scenario(capacity, ops):
    q = EventQueue(capacity)
    pending_mc = False
    outstanding = False
    transcript = []
    for op in ops:
        name = op[0]
        if name == "try":
            transcript.append(f"try:{q.try_send(op[1])}")
        elif name == "force":
            transcript.append(f"force:{q.force_send(op[1])}")
        elif name == "publish":
            transcript.append(
                f"publish:{q.publish(op[1], op[2], op[3])}")
        elif name == "recv":
            transcript.append(f"recv:{q.recv()}")
        elif name == "close":
            q.closed = True
            transcript.append("close")
        elif name == "pending_mc":
            pending_mc = True
            transcript.append("pending_mc")
        elif name == "retry_mc":
            if pending_mc:
                if q.try_send("MediaConnected") or q.closed:
                    pending_mc = False
            transcript.append(f"retry_mc:{pending_mc}")
        elif name == "outstanding":
            outstanding = True
            transcript.append("outstanding")
        elif name == "retry_kf":
            if outstanding:
                if not op[1]:
                    outstanding = False
                elif q.try_send("VideoKeyframeNeeded"):
                    outstanding = False
            transcript.append(f"retry_kf:{outstanding}")
    return transcript, list(q.items)


QUEUE_SCENARIOS = [
    (2, [["try", "RelayAllocated"], ["try", "MediaConnected"],
         ["try", "Closed"], ["recv"], ["recv"], ["recv"]]),
    (1, [["try", "VideoKeyframeNeeded"],
         ["force", "RelayAllocated"], ["recv"], ["recv"]]),
    (2, [["try", "VideoKeyframeNeeded"], ["try", "Closed"],
         ["force", "RelayAllocated"], ["recv"], ["recv"],
         ["recv"]]),
    (3, [["try", "AudioSilent"], ["try", "AudioSilent"],
         ["try", "Closed"], ["force", "RelayAllocated"],
         ["recv"], ["recv"], ["recv"]]),
    (2, [["try", "RelayAllocated"], ["close"], ["recv"],
         ["try", "Closed"], ["force", "Closed"], ["recv"],
         ["recv"]]),
    (64, [["publish", "GroupUpdated", 20000, 0],
          ["publish", "GroupUpdated", 16384, 0],
          ["publish", "GroupUpdated", 16385, 0], ["recv"]]),
    (1, [["publish", "Closed", 1048576, 0],
          ["publish", "Closed", 1048577, 0], ["recv"]]),
    (0, [["try", "Closed"], ["force", "Closed"], ["recv"]]),
    (1, [["try", "RelayAllocated"], ["pending_mc"],
          ["retry_mc"], ["recv"], ["retry_mc"], ["recv"]]),
    (1, [["close"], ["pending_mc"], ["retry_mc"]]),
    (1, [["try", "Closed"], ["outstanding"],
          ["retry_kf", True], ["recv"], ["retry_kf", True],
          ["recv"]]),
    (1, [["try", "Closed"], ["outstanding"],
          ["retry_kf", False], ["recv"]]),
]
for i, (capacity, ops) in enumerate(QUEUE_SCENARIOS):
    transcript, items = queue_scenario(capacity, ops)
    add("queue", f"event queue scenario {i}", capacity=capacity,
        ops=ops, transcript=transcript, items=items)

# --- Registry model ---


class Registry:
    def __init__(self):
        self.entries = {}   # id -> dict
        self.order = []
        self.ringing = {}   # id -> [state, token]
        self.next_gen = 0
        self.closed = []
        self.pending = 0

    def take_ringing(self, cid):
        return self.ringing.pop(cid, None) is not None

    def insert(self, cid, direction, phase, group=False,
               link=False, consume=True, ring_devices=(),
               answering=None, has_group=False, peer="2@lid",
               creator="1@lid"):
        gen = self.next_gen
        self.next_gen += 1
        if consume:
            self.take_ringing(cid)
        superseded = cid in self.entries
        if superseded:
            old = self.entries.pop(cid)
            self.order.remove(cid)
            self.closed.append(
                f"{cid}:{old['gen']}:Local")
        self.entries[cid] = {
            "gen": gen, "direction": direction, "phase": phase,
            "group": group or has_group, "link": link,
            "has_group": has_group, "connected": False,
            "ring_devices": list(ring_devices),
            "answering": answering, "peer": peer,
            "creator": creator, "close": "Local",
        }
        self.order.append(cid)
        return gen, superseded

    def admits(self, cid):
        if cid in self.ringing:
            return True
        if len(self.ringing) >= 256 or len(cid) > 65536:
            return False
        total = sum(len(k) for k in self.ringing)
        return total <= 65536 - len(cid)

    def admit(self, cid, replace, refuse_active):
        slot = self.ringing.get(cid)
        if slot and slot[0] == "TerminalPending":
            return None
        if slot and not replace:
            return slot[1]
        if refuse_active and cid in self.entries:
            return None
        if not self.admits(cid):
            return None
        token = self.next_gen
        self.next_gen += 1
        self.ringing[cid] = ["Ringing", token]
        return token

    def summary(self):
        entries = ",".join(
            f"{cid}:{self.entries[cid]['gen']}:"
            f"{self.entries[cid]['phase']}"
            for cid in self.order)
        ringing = ",".join(
            f"{cid}:{s}:{t}" for cid, (s, t)
            in self.ringing.items())
        return (f"entries[{entries}] ringing[{ringing}] "
                f"closed[{','.join(self.closed)}] "
                f"next={self.next_gen}")


def registry_scenario(ops):
    r = Registry()
    transcript = []
    for op in ops:
        name = op[0]
        if name == "admit":
            transcript.append(f"admit:{r.admit(op[1], True, False)}")
        elif name == "admit_inactive":
            transcript.append(
                f"admit_inactive:{r.admit(op[1], True, True)}")
        elif name == "try_mark":
            transcript.append(
                f"try_mark:{r.admit(op[1], False, False)}")
        elif name == "insert":
            _, cid, direction = op[:3]
            phase = "Idle" if direction == "Outgoing" else "Ringing"
            gen, sup = r.insert(cid, direction, phase)
            transcript.append(f"insert:{gen}:{sup}")
        elif name == "insert_group":
            gen, sup = r.insert(op[1], "Incoming", "Ringing",
                                group=True)
            transcript.append(f"insert_group:{gen}:{sup}")
        elif name == "insert_link":
            gen, sup = r.insert(op[1], "Outgoing", "WaitingRoom",
                                group=True, link=True)
            transcript.append(f"insert_link:{gen}:{sup}")
        elif name == "insert_ringing_group":
            gen, sup = r.insert(op[1], "Incoming", "Ringing",
                                group=True, consume=False)
            transcript.append(f"insert_ringing_group:{gen}:{sup}")
        elif name == "insert_full":
            # id, ring_devices, answering, has_group
            gen, sup = r.insert(
                op[1], "Outgoing", "Calling",
                ring_devices=op[2], answering=op[3],
                has_group=op[4])
            transcript.append(f"insert_full:{gen}:{sup}")
        elif name == "accept":
            e = r.entries.get(op[1])
            ok = bool(e and e["gen"] == op[2] and transition(
                e["direction"], e["phase"], "Connecting"))
            if ok:
                e["phase"] = "Connecting"
                r.take_ringing(op[1])
            transcript.append(f"accept:{ok}")
        elif name == "reject":
            e = r.entries.get(op[1])
            ok = bool(e and e["gen"] == op[2]
                      and e["phase"] == "Ringing")
            if ok:
                r.closed.append(f"{op[1]}:{e['gen']}:{e['close']}")
                del r.entries[op[1]]
                r.order.remove(op[1])
                r.take_ringing(op[1])
            transcript.append(f"reject:{ok}")
        elif name == "transition":
            e = r.entries.get(op[1])
            ok = bool(e and transition(
                e["direction"], e["phase"], op[2]))
            if ok:
                e["phase"] = op[2]
            transcript.append(f"transition:{ok}")
        elif name == "take_ringing":
            transcript.append(
                f"take_ringing:{r.take_ringing(op[1])}")
        elif name == "take_current":
            slot = r.ringing.get(op[1])
            ok = bool(slot and slot == ["Ringing", op[2]])
            if ok:
                del r.ringing[op[1]]
            transcript.append(f"take_current:{ok}")
        elif name == "terminal":
            slot = r.ringing.get(op[1])
            ok = bool(slot and slot == ["Ringing", op[2]])
            if ok:
                slot[0] = "TerminalPending"
            transcript.append(f"terminal:{ok}")
        elif name == "settle":
            slot = r.ringing.get(op[1])
            ok = bool(slot and slot == ["TerminalPending", op[2]])
            if ok:
                del r.ringing[op[1]]
            transcript.append(f"settle:{ok}")
        elif name == "remove":
            e = r.entries.pop(op[1], None)
            if e:
                r.order.remove(op[1])
                r.closed.append(f"{op[1]}:{e['gen']}:{e['close']}")
            transcript.append(f"remove:{bool(e)}")
        elif name == "remove_current":
            e = r.entries.get(op[1])
            ok = bool(e and e["gen"] == op[2])
            if ok:
                r.closed.append(f"{op[1]}:{e['gen']}:{e['close']}")
                del r.entries[op[1]]
                r.order.remove(op[1])
            transcript.append(f"remove_current:{ok}")
        elif name == "end_phase":
            e = r.entries.get(op[1])
            ok = bool(e and e["gen"] == op[2]
                      and e["phase"] == op[3])
            if ok:
                r.closed.append(f"{op[1]}:{e['gen']}:{e['close']}")
                del r.entries[op[1]]
                r.order.remove(op[1])
            transcript.append(f"end_phase:{ok}")
        elif name == "abort":
            cleared = len(r.entries)
            for cid in r.order:
                e = r.entries[cid]
                r.closed.append(
                    f"{cid}:{e['gen']}:RelayDisconnected")
            r.entries, r.order, r.ringing, r.pending = {}, [], {}, 0
            transcript.append(f"abort:{cleared}")
        elif name == "dismiss":
            e = r.entries.get(op[1])
            if e and e["ring_devices"]:
                devices = e["ring_devices"]
                e["ring_devices"] = []
                transcript.append(
                    f"dismiss:{e['creator']}:{','.join(devices)}")
            else:
                transcript.append("dismiss:None")
        elif name == "targets":
            e = r.entries.get(op[1])
            if not e or e["gen"] != op[2]:
                transcript.append("targets:None")
            else:
                if e["group"] or e["has_group"]:
                    targets = [f"{op[1]}@call"]
                elif e["answering"]:
                    targets = [e["answering"]]
                elif e["ring_devices"]:
                    targets = e["ring_devices"]
                else:
                    targets = [e["peer"]]
                transcript.append(
                    f"targets:{','.join(targets)}:{e['creator']}")
        elif name == "media_connected":
            e = r.entries.get(op[1])
            ok = bool(e and e["gen"] == op[2] and not e["group"]
                      and not e["link"] and transition(
                          e["direction"], e["phase"], "Active"))
            if ok:
                e["phase"] = "Active"
                e["connected"] = True
            transcript.append(f"media_connected:{ok}")
        elif name == "set_answering":
            e = r.entries.get(op[1])
            if e and e["answering"] is None:
                e["answering"] = op[2]
            transcript.append(
                f"answering:{e['answering'] if e else None}")
        elif name == "set_close":
            e = r.entries.get(op[1])
            if e and e["gen"] == op[2]:
                e["close"] = op[3]
            transcript.append("set_close")
        elif name == "direct_for_offer":
            slot = r.ringing.get(op[1])
            if slot != ["Ringing", op[2]] or op[1] in r.entries:
                transcript.append("direct_for_offer:None")
            else:
                del r.ringing[op[1]]
                gen, _ = r.insert(op[1], "Incoming", "Ringing",
                                  consume=False)
                transcript.append(f"direct_for_offer:{gen}")
    return transcript, r.summary()


REGISTRY_SCENARIOS = [
    [["admit", "A"], ["insert", "A", "Incoming"],
     ["accept", "A", 1], ["media_connected", "A", 1],
     ["remove_current", "A", 0], ["remove_current", "A", 1]],
    [["insert", "A", "Outgoing"], ["insert", "A", "Outgoing"],
     ["transition", "A", "Calling"], ["transition", "A", "Idle"],
     ["abort"]],
    [["admit", "A"], ["admit", "A"], ["try_mark", "A"],
     ["take_current", "A", 0], ["take_current", "A", 1],
     ["take_ringing", "A"]],
    [["admit", "A"], ["terminal", "A", 0], ["admit", "A"],
     ["admit_inactive", "A"], ["settle", "A", 0],
     ["admit", "A"], ["take_ringing", "A"]],
    [["admit", "A"], ["terminal", "A", 0],
     ["take_ringing", "A"], ["admit", "A"]],
    [["insert_ringing_group", "G"], ["reject", "G", 0],
     ["insert", "B", "Incoming"], ["reject", "B", 1],
     ["accept", "B", 1]],
    [["insert_full", "A", ["2:1@lid", "2:2@lid"], None, False],
     ["targets", "A", 0], ["dismiss", "A"], ["dismiss", "A"],
     ["targets", "A", 0],
     ["set_answering", "A", "2:2@lid"],
     ["set_answering", "A", "2:1@lid"], ["targets", "A", 0]],
    [["insert_group", "G"], ["targets", "G", 0],
     ["media_connected", "G", 0],
     ["insert_link", "L"], ["media_connected", "L", 1],
     ["end_phase", "L", 1, "WaitingRoom"],
     ["end_phase", "L", 1, "Active"]],
    [["insert", "A", "Outgoing"],
     ["set_close", "A", 9, "SendFailed"],
     ["set_close", "A", 0, "SendFailed"], ["remove", "A"],
     ["remove", "A"]],
    [["admit", "A"], ["direct_for_offer", "A", 9],
     ["direct_for_offer", "A", 0], ["admit_inactive", "A"],
     ["abort"], ["admit_inactive", "A"]],
    [["insert", "A", "Incoming"], ["insert", "B", "Outgoing"],
     ["admit", "C"], ["abort"]],
]
for i, ops in enumerate(REGISTRY_SCENARIOS):
    transcript, summary = registry_scenario(ops)
    add("registry", f"registry scenario {i}", ops=ops,
        transcript=transcript, summary=summary)

# Ringing admission bounds, computed without a candidate.
for count, id_len in [(0, 10), (255, 10), (256, 10),
                      (0, 65536), (0, 65537), (1, 65526),
                      (1, 65527)]:
    r = Registry()
    for i in range(count):
        r.ringing[f"r{i}"] = ["Ringing", i]
    if count == 1:
        r.ringing = {"x" * 10: ["Ringing", 0]}
    add("ringing_admits", f"admits count={count} len={id_len}",
        existing=[len(k) for k in r.ringing], id_len=id_len,
        expected=r.admits("y" * id_len))

