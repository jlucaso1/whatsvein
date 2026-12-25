#!/usr/bin/env python3
"""Sealed-check runner for parcel 11 slice 11b.

Generates one Blood harness with exactly one test per check in
the sealed fixture, executing the candidate in the verifier
overlay, then runs `blood test` on it. Exit 0 iff all pass.

Env (set by verifier/verify.py): CONTRACT_DIR, OVERLAY_DIR,
BLOOD_BIN. Defaults allow running by hand from the repo root.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

P = "parcel11_voip"

PRELUDE = f"""namespace {P}.sealed

priv fn opt_u64(v: Option<u64>) -> str {{
    match v {{
        Option.Some(n) => "${{n}}",
        Option.None => "None",
    }}
}}

priv fn opt_str(v: Option<str>) -> str {{
    match v {{
        Option.Some(s) => s.clone(),
        Option.None => "None",
    }}
}}

priv fn join_strs(items: Vec<str>) -> str {{
    let out = ""
    for i in 0..items.len() {{
        if i > 0 {{
            out = "${{out}},"
        }}
        out = "${{out}}${{items[i]}}"
    }}
    out
}}

priv fn queue_kinds(queue: {P}.EventQueue) -> Vec<str> {{
    let out: Vec<str> = []
    for item in queue.items {{
        out.push({P}.CallEventKind.code(item.kind))
    }}
    out
}}

priv fn registry_summary(r: {P}.CallRegistry) -> str {{
    let entries: Vec<str> = []
    for e in r.entries {{
        entries.push(
            "${{e.session.call_id}}:${{e.generation}}:${{{P}.CallPhase.code(e.session.phase)}}")
    }}
    let ringing: Vec<str> = []
    for s in r.ringing {{
        ringing.push(
            "${{s.call_id}}:${{{P}.RingingState.code(s.state)}}:${{s.token}}")
    }}
    let closed: Vec<str> = []
    for c in r.closed {{
        closed.push(
            "${{c.call_id}}:${{c.generation}}:${{{P}.CloseReason.code(c.reason)}}")
    }}
    "entries[${{join_strs(entries)}}] ringing[${{join_strs(ringing)}}] closed[${{join_strs(closed)}}] next=${{r.next_gen}}"
}}

priv fn engine_summary(e: {P}.EngineCore) -> str {{
    "started=${{e.started}} term=${{e.terminated}} alloc=${{e.allocated}} pending=${{e.allocate_pending}} notified=${{e.media_connected_notified}} outbox[${{join_strs(e.outbox.clone())}}]"
}}

priv fn driver_summary(q: {P}.SendQueue) -> str {{
    let batches: Vec<str> = []
    for b in q.batches {{
        let sizes: Vec<str> = []
        for s in b.packet_sizes {{
            sizes.push("${{s}}")
        }}
        let started: u64 = if b.started {{ 1 }} else {{ 0 }}
        let kf: u64 = if b.video_keyframe {{ 1 }} else {{ 0 }}
        let rep: u64 = if b.repairable {{ 1 }} else {{ 0 }}
        batches.push(
            "${{{P}.SendBatchKind.code(b.kind)}}:${{join_strs(sizes)}}:${{started}}${{kf}}${{rep}}")
    }}
    let pending: Vec<str> = []
    for s in q.pending_video {{
        pending.push("${{s}}")
    }}
    "batches[${{join_strs(batches)}}] pending[${{join_strs(pending)}}] gate=${{q.gate.awaiting}}:${{q.gate.raised}}"
}}
"""


def b(value) -> str:
    if value is True:
        return "true"
    if value is False:
        return "false"
    if value is None:
        return "Option.None"
    if isinstance(value, str):
        return json.dumps(value)
    if isinstance(value, list):
        inner = ", ".join(b(v) for v in value)
        return f"[{inner}]"
    return str(value)


def opt_str(value) -> str:
    return "Option.None" if value is None else \
        f"Option.Some({b(value)})"

def transcript_assert(transcript) -> str:
    expected = ", ".join(b(t) for t in transcript)
    return f"    assert t == [{expected}]\n"
def gen_queue(case) -> str:
    lines = [f"    let q = {P}.event_queue_new({case['capacity']})",
             "    let t: Vec<str> = []",
             "    let pending_mc = false",
             "    let outstanding = false"]
    for op in case["ops"]:
        name = op[0]
        if name == "try":
            lines.append(
                f"    let r = {P}.event_queue_try_send(q, "
                f"{P}.queued_event({P}.CallEventKind.{op[1]}, 0))")
            lines.append("    q = r.queue")
            lines.append('    t.push("try:${r.ok}")')
        elif name == "force":
            lines.append(
                f"    let r = {P}.event_queue_force_send(q, "
                f"{P}.queued_event({P}.CallEventKind.{op[1]}, 0))")
            lines.append("    q = r.queue")
            lines.append('    t.push("force:${r.ok}")')
        elif name == "publish":
            lines.append(
                f"    let ev = {P}.QueuedEvent {{ kind: "
                f"{P}.CallEventKind.{op[1]}, heap_bytes: {op[2]}, "
                f"inline_bytes: {op[3]} }}")
            lines.append(
                f"    let r = {P}.event_queue_publish(q, ev)")
            lines.append("    q = r.queue")
            lines.append('    t.push("publish:${r.ok}")')
        elif name == "recv":
            lines.append(f"    let r = {P}.event_queue_try_recv(q)")
            lines.append("    q = r.queue")
            lines.append(
                '    let got = match r.kind { Option.Some(k) => '
                f"{P}.CallEventKind.code(k), Option.None => "
                f"{P}.RecvOutcome.code(r.outcome) }}")
            lines.append('    t.push("recv:${got}")')
        elif name == "close":
            lines.append(f"    q = {P}.event_queue_close(q)")
            lines.append('    t.push("close")')
        elif name == "pending_mc":
            lines.append("    pending_mc = true")
            lines.append('    t.push("pending_mc")')
        elif name == "retry_mc":
            lines.append(
                f"    let r = {P}.retry_media_connected("
                "q, pending_mc)")
            lines.append("    q = r.queue")
            lines.append("    pending_mc = r.pending")
            lines.append('    t.push("retry_mc:${pending_mc}")')
        elif name == "outstanding":
            lines.append("    outstanding = true")
            lines.append('    t.push("outstanding")')
        elif name == "retry_kf":
            lines.append(
                f"    let r = {P}.retry_keyframe_request("
                f"q, outstanding, {b(op[1])})")
            lines.append("    q = r.queue")
            lines.append("    outstanding = r.pending")
            lines.append('    t.push("retry_kf:${outstanding}")')
    lines.append(transcript_assert(case["transcript"]).rstrip())
    items = ", ".join(b(i) for i in case["items"])
    lines.append(f"    assert queue_kinds(q) == [{items}]")
    return "\n".join(lines) + "\n"
def session_expr(cid, direction):
    fn = "call_session_outgoing" if direction == "Outgoing" \
        else "call_session_incoming"
    return f'{P}.{fn}({b(cid)}, "2@lid", "1@lid")'
def gen_registry(case) -> str:
    lines = [f"    let r = {P}.call_registry_new()",
             "    let t: Vec<str> = []"]
    for op in case["ops"]:
        name = op[0]
        if name in ("admit", "admit_inactive", "try_mark"):
            fn = {"admit": "registry_admit_offer",
                  "admit_inactive":
                      "registry_admit_offer_if_inactive",
                  "try_mark": "registry_try_mark_ringing"}[name]
            lines.append(
                f"    let o = {P}.{fn}(r, {b(op[1])})")
            lines.append("    r = o.registry")
            lines.append(
                f'    t.push("{name}:${{opt_u64(o.token)}}")')
        elif name == "insert":
            lines.append(
                f"    let o = {P}.registry_insert(r, "
                f"{session_expr(op[1], op[2])})")
            lines.append("    r = o.registry")
            lines.append(
                '    t.push("insert:${o.generation}:'
                '${o.superseded}")')
        elif name in ("insert_group", "insert_link",
                      "insert_ringing_group"):
            fn = {"insert_group": "registry_insert_group",
                  "insert_link": "registry_insert_call_link",
                  "insert_ringing_group":
                      "registry_insert_ringing_group"}[name]
            direction = "Outgoing" if name == "insert_link" \
                else "Incoming"
            lines.append(
                f"    let s = {session_expr(op[1], direction)}")
            if name == "insert_link":
                lines.append(
                    f"    s.phase = {P}.CallPhase.WaitingRoom")
            lines.append(f"    let o = {P}.{fn}(r, s)")
            lines.append("    r = o.registry")
            lines.append(
                f'    t.push("{name}:${{o.generation}}:'
                '${o.superseded}")')
        elif name == "insert_full":
            lines.append(
                f"    let s = {session_expr(op[1], 'Outgoing')}")
            lines.append(f"    s.phase = {P}.CallPhase.Calling")
            devices = ", ".join(b(d) for d in op[2])
            lines.append(f"    s.ring_devices = [{devices}]")
            if op[3] is not None:
                lines.append(
                    f"    s.answering_device = "
                    f"Option.Some({b(op[3])})")
            lines.append(f"    s.has_group = {b(op[4])}")
            lines.append(
                f"    let o = {P}.registry_insert(r, s)")
            lines.append("    r = o.registry")
            lines.append(
                '    t.push("insert_full:${o.generation}:'
                '${o.superseded}")')
        elif name in ("accept", "reject", "remove_current",
                      "media_connected"):
            fn = {"accept":
                      "registry_accept_ringing_if_current",
                  "reject":
                      "registry_reject_ringing_if_current",
                  "remove_current": "registry_remove_if_current",
                  "media_connected":
                      "registry_direct_media_connected"}[name]
            lines.append(
                f"    let o = {P}.{fn}(r, {b(op[1])}, {op[2]})")
            lines.append("    r = o.registry")
            lines.append(f'    t.push("{name}:${{o.ok}}")')
        elif name == "transition":
            lines.append(
                f"    let o = {P}.registry_transition(r, "
                f"{b(op[1])}, {P}.CallPhase.{op[2]})")
            lines.append("    r = o.registry")
            lines.append('    t.push("transition:${o.ok}")')
        elif name == "take_ringing":
            lines.append(
                f"    let o = {P}.registry_take_ringing(r, "
                f"{b(op[1])})")
            lines.append("    r = o.registry")
            lines.append('    t.push("take_ringing:${o.ok}")')
        elif name in ("take_current", "terminal", "settle"):
            fn = {"take_current":
                      "registry_take_current_ringing_offer",
                  "terminal": "registry_take_for_terminal",
                  "settle": "registry_settle_terminal"}[name]
            lines.append(
                f"    let o = {P}.{fn}(r, {b(op[1])}, {op[2]})")
            lines.append("    r = o.registry")
            lines.append(f'    t.push("{name}:${{o.ok}}")')
        elif name == "remove":
            lines.append(
                f"    let o = {P}.registry_remove(r, {b(op[1])})")
            lines.append("    r = o.registry")
            lines.append('    t.push("remove:${o.ok}")')
        elif name == "end_phase":
            lines.append(
                f"    let o = {P}.registry_end_if_current_in_phase"
                f"(r, {b(op[1])}, {op[2]}, {P}.CallPhase.{op[3]})")
            lines.append("    r = o.registry")
            lines.append('    t.push("end_phase:${o.ok}")')
        elif name == "abort":
            lines.append(f"    let o = {P}.registry_abort_all(r)")
            lines.append("    r = o.registry")
            lines.append('    t.push("abort:${o.cleared}")')
        elif name == "dismiss":
            lines.append(
                f"    let o = {P}.registry_take_dismiss_targets"
                f"(r, {b(op[1])}, Option.None)")
            lines.append("    r = o.registry")
            lines.append(
                '    let got = match o.creator { '
                'Option.Some(c) => "dismiss:${c}:${join_strs(o.devices)}", '
                'Option.None => "dismiss:None" }')
            lines.append("    t.push(got)")
        elif name == "targets":
            lines.append(
                f"    let o = {P}.registry_terminate_targets"
                f"(r, {b(op[1])}, {op[2]})")
            lines.append(
                '    let got = match o { Option.Some(x) => '
                '"targets:${join_strs(x.targets)}:${x.creator}", '
                'Option.None => "targets:None" }')
            lines.append("    t.push(got)")
        elif name == "set_answering":
            lines.append(
                f"    r = {P}.registry_set_answering_device"
                f"(r, {b(op[1])}, {b(op[2])})")
            lines.append(
                f"    let got = {P}."
                "registry_answering_device_if_current"
                f"(r.clone(), {b(op[1])}, "
                f"{P}.registry_generation_of(r.clone(), "
                f"{b(op[1])}) ?? 999)")
            lines.append(
                '    t.push("answering:${opt_str(got)}")')
        elif name == "set_close":
            lines.append(
                f"    r = {P}.registry_set_close_reason(r, "
                f"{b(op[1])}, {op[2]}, {P}.CloseReason.{op[3]}, "
                '"detail")')
            lines.append('    t.push("set_close")')
        elif name == "direct_for_offer":
            lines.append(
                f"    let o = {P}.registry_insert_direct_for_offer"
                f"(r, {session_expr(op[1], 'Incoming')}, {op[2]})")
            lines.append("    r = o.registry")
            lines.append(
                '    t.push("direct_for_offer:'
                '${opt_u64(o.generation)}")')
    lines.append(transcript_assert(case["transcript"]).rstrip())
    lines.append(
        f"    assert registry_summary(r) == {b(case['summary'])}")
    return "\n".join(lines) + "\n"
def gen_engine(case) -> str:
    direction, media, pcm, group, video = case["init"]
    lines = [
        f"    let e = {P}.engine_core_new("
        f"{P}.CallDirection.{direction}, {b(media)}, {b(pcm)}, "
        f"{b(group)}, {b(video)})",
        "    let t: Vec<str> = []"]
    for op in case["ops"]:
        name = op[0]
        if name == "start":
            lines.append(f"    e = {P}.engine_start(e, {op[1]})")
            lines.append('    t.push("start")')
        elif name == "alloc_ok":
            lines.append(
                f"    e = {P}.engine_allocate_succeeded(e, {op[1]})")
            lines.append('    t.push("alloc_ok")')
        elif name == "alloc_fail":
            lines.append(
                f"    e = {P}.engine_allocate_failed(e, {op[1]})")
            lines.append('    t.push("alloc_fail")')
        elif name == "timeout":
            lines.append(
                f"    e = {P}.engine_on_timeout(e, {op[1]})")
            lines.append('    t.push("timeout")')
        elif name == "poll_timeout":
            lines.append(
                f"    let v = {P}.engine_poll_timeout(e.clone(), [])")
            lines.append('    t.push("poll_timeout:${opt_u64(v)}")')
        elif name == "poll_output":
            lines.append(f"    let o = {P}.engine_poll_output(e)")
            lines.append("    e = o.core")
            lines.append('    t.push("poll_output:${o.output}")')
        elif name == "peer_answered":
            lines.append(
                f"    e = {P}.engine_peer_answered(e, {op[1]})")
            lines.append('    t.push("peer_answered")')
        elif name == "rekey":
            lines.append(
                f"    let o = {P}.engine_rekey_recv(e, {b(op[1])})")
            lines.append("    e = o.core")
            lines.append('    t.push("rekey:${o.ok}")')
        elif name == "accept_answer":
            lines.append(
                f"    let o = {P}.engine_accept_peer_answer"
                f"(e, {op[1]}, {b(op[2])})")
            lines.append("    e = o.core")
            lines.append('    t.push("accept_answer:${o.ok}")')
        elif name == "reconnect":
            lines.append(
                f"    e = {P}.engine_relay_reconnected(e, {op[1]})")
            lines.append('    t.push("reconnect")')
        elif name == "enable_video":
            lines.append(
                f"    let o = {P}.engine_enable_video"
                f"(e, {b(op[1])}, {b(op[2])})")
            lines.append("    e = o.core")
            lines.append('    t.push("enable_video:${o.ok}")')
        elif name == "gate_video":
            lines.append(
                f"    e = {P}.engine_gate_video_outbound(e)")
            lines.append('    t.push("gate_video")')
        elif name == "disable_video":
            lines.append(f"    e = {P}.engine_disable_video(e)")
            lines.append('    t.push("disable_video")')
        elif name == "require_kf":
            lines.append(
                f"    e = {P}.engine_require_video_keyframe(e)")
            lines.append('    t.push("require_kf")')
        elif name == "request_kf":
            stream = "Option.None" if op[3] is None else \
                f"Option.Some({op[3]})"
            lines.append(
                f"    let o = {P}.engine_request_peer_keyframe"
                f"(e, {op[1]}, {P}.KeyframeUrgency.{op[2]}, "
                f"{stream}, {b(op[4])})")
            lines.append("    e = o.core")
            lines.append('    t.push("request_kf:${o.sent}")')
        elif name == "input":
            lines.append(
                f"    e = {P}.engine_handle_input(e, 0, "
                f"{P}.EngineInputKind.{op[1]}, {op[2]})")
            lines.append('    t.push("input")')
    lines.append(transcript_assert(case["transcript"]).rstrip())
    lines.append(
        f"    assert engine_summary(e) == {b(case['summary'])}")
    return "\n".join(lines) + "\n"
def gen_driver(case) -> str:
    lines = [f"    let q = {P}.send_queue_new()",
             f"    q.batch_cap = {case['caps'][0]}",
             f"    q.byte_cap = {case['caps'][1]}",
             "    let t: Vec<str> = []"]
    for op in case["ops"]:
        name = op[0]
        if name == "enqueue":
            sizes = ", ".join(str(s) for s in op[2])
            if op[1] == "Video":
                batch = (f"{P}.send_batch_video([{sizes}], "
                         f"{b(op[3])})")
            elif op[1] == "VideoRetransmission":
                batch = f"{P}.send_batch_retransmit({op[2][0]})"
            else:
                stun = "true" if op[1] == "Control" else "false"
                batch = f"{P}.send_batch_packet({op[2][0]}, {stun})"
            lines.append(
                f"    let o = {P}.send_queue_enqueue(q, {batch})")
            lines.append("    q = o.queue")
            lines.append(
                '    t.push("enqueue:'
                '${o.dropped.video_access_units}:'
                '${o.dropped.packets}")')
        elif name == "transmit":
            lines.append(
                f"    let o = {P}.send_queue_transmit(q, "
                f"{P}.TransmitInput {{ size: {op[1]}, "
                f"is_stun: {b(op[2])}, is_video_fec: {b(op[3])}, "
                f"is_h264: {b(op[4])}, marker: {b(op[5])}, "
                f"first_is_keyframe: {b(op[6])} }})")
            lines.append("    q = o.queue")
            lines.append(
                '    t.push("transmit:'
                '${o.dropped.video_access_units}:'
                '${o.dropped.packets}")')
        elif name == "pop":
            lines.append(
                f"    let o = {P}.send_queue_pop(q, {b(op[1])})")
            lines.append("    q = o.queue")
            lines.append(
                '    let got = match o.kind { Option.Some(k) => '
                f'"pop:${{{P}.SendBatchKind.code(k)}}:${{opt_u64(o.size)}}", '
                'Option.None => "pop:None" }')
            lines.append("    t.push(got)")
        elif name == "purge":
            lines.append(
                f"    let o = {P}.send_queue_purge"
                f"(q, {b(op[1])}, {b(op[2])})")
            lines.append("    q = o.queue")
            lines.append(
                '    t.push("purge:'
                '${o.dropped.video_access_units}:'
                '${o.dropped.packets}")')
        elif name == "congestion":
            lines.append(
                f"    let o = {P}.send_queue_shed_congestion(q)")
            lines.append("    q = o.queue")
            lines.append(
                '    t.push("congestion:'
                '${o.dropped.video_access_units}:'
                '${o.dropped.packets}")')
        elif name == "reconnect":
            lines.append(
                f"    q = {P}.send_queue_prepare_reconnect(q)")
            lines.append('    t.push("reconnect")')
        elif name == "raise":
            lines.append(
                f"    q.gate = {P}.keyframe_gate_raise(q.gate.clone())")
            lines.append('    t.push("raise:${q.gate.raised}")')
    lines.append(transcript_assert(case["transcript"]).rstrip())
    lines.append(
        f"    assert driver_summary(q) == {b(case['summary'])}")
    return "\n".join(lines) + "\n"
def gen_simple(case) -> str:
    kind = case["kind"]
    if kind == "transition":
        return (f"    assert {P}.call_transition_legal("
                f"{P}.CallDirection.{case['direction']}, "
                f"{P}.CallPhase.{case['from']}, "
                f"{P}.CallPhase.{case['to']}) "
                f"== {b(case['expected'])}\n")
    if kind == "phase_rank":
        return (f"    assert {P}.call_phase_rank("
                f"{P}.CallPhase.{case['phase']}) "
                f"== {case['expected']}\n")
    if kind == "action_wire":
        return (f"    assert {P}.CallActionKind.wire("
                f"{P}.CallActionKind.{case['action']}) "
                f"== {b(case['wire'])}\n"
                f"    assert {P}.call_action_from_wire("
                f"{b(case['wire'])}) == Option.Some("
                f"{P}.CallActionKind.{case['action']})\n")
    if kind == "action_unknown":
        return (f"    assert {P}.call_action_from_wire("
                f"{b(case['wire'])}).is_none()\n")
    if kind == "video_state":
        return (f"    assert {P}.video_state_wire("
                f"{b(case['code'])}) == {case['wire']}\n"
                f"    assert {P}.video_state_from_wire("
                f"{case['wire']}) == {b(case['code'])}\n"
                f"    assert {P}.video_state_inactive("
                f"{b(case['code'])}) == {b(case['inactive'])}\n"
                f"    assert {P}.video_state_is_upgrade_request("
                f"{b(case['code'])}) == {b(case['upgrade'])}\n")
    if kind == "video_unknown":
        return (f"    assert {P}.video_state_from_wire("
                f"{case['wire']}) == \"Unknown\"\n")
    if kind == "offer_route":
        return (f"    assert {P}.OfferRoute.code("
                f"{P}.offer_route({b(case['call_ended'])}, "
                f"{opt_str(case['queued']) if False else ('Option.None' if case['queued'] is None else 'Option.Some(' + str(case['queued']) + ')')}, "
                f"{opt_str(case['reason'])})) "
                f"== {b(case['expected'])}\n")
    if kind == "terminate":
        return (f"    assert {P}.TerminateOutcome.code("
                f"{P}.terminate_outcome({b(case['ringing'])}, "
                f"{opt_str(case['reason'])})) "
                f"== {b(case['expected'])}\n")
    if kind == "reject":
        return (f"    assert {P}.RejectOutcome.code("
                f"{P}.reject_outcome({opt_str(case['reason'])})) "
                f"== {b(case['outcome'])}\n"
                f"    assert {P}.reject_keeps_ringing("
                f"{opt_str(case['reason'])}) == {b(case['keeps'])}\n")
    if kind == "constant":
        return (f"    assert {P}.{case['fn']}() "
                f"== {case['expected']}\n")
    if kind == "constant_str":
        return (f"    assert {P}.{case['fn']}() "
                f"== {b(case['expected'])}\n")
    if kind == "event_kind":
        return (f"    assert {P}.CallEventKind.code("
                f"{P}.CallEventKind.{case['event']}) "
                f"== {b(case['event'])}\n"
                f"    assert {P}.call_event_terminal("
                f"{P}.CallEventKind.{case['event']}) "
                f"== {b(case['terminal'])}\n"
                f"    assert {P}.call_event_force_sent("
                f"{P}.CallEventKind.{case['event']}) "
                f"== {b(case['forced'])}\n")
    if kind == "event_heap":
        parts = case["parts"]
        fields = ", ".join(f"{k}: {v}" for k, v in parts.items())
        return (f"    let parts = {P}.EventParts {{ {fields} }}\n"
                f"    assert {P}.event_heap_bytes("
                f"{P}.CallEventKind.{case['event']}, parts, "
                f"{P}.CloseReason.{case['close']}, "
                f"{case['inline']}) == {case['expected']}\n")
    if kind == "ringing_admits":
        lines = [f"    let r = {P}.call_registry_new()"]
        for i, length in enumerate(case["existing"]):
            cid = "x" * length
            lines.append(
                f"    r.ringing.push({P}.RingingSlot {{ "
                f"call_id: {b(cid)}, state: "
                f"{P}.RingingState.Ringing, token: {i} }})")
        cid = "y" * case["id_len"]
        lines.append(
            f"    assert {P}.ringing_admits(r, {b(cid)}) "
            f"== {b(case['expected'])}")
        return "\n".join(lines) + "\n"
    if kind == "relay_setup":
        inp = case["input"]
        warp = "Option.None" if inp["warp"] is None else \
            f"Option.Some({inp['warp']})"
        error = "Option.None" if case["error"] is None else \
            f"Option.Some({P}.SetupError.{case['error']})"
        return (
            f"    let o = {P}.relay_setup_decide("
            f"{P}.RelaySetupInput {{ has_endpoint: "
            f"{b(inp['endpoint'])}, has_ipv4: {b(inp['ipv4'])}, "
            f"has_port: {b(inp['port'])}, token_present: "
            f"{b(inp['token'])}, token_id: 0, integrity_present: "
            f"{b(inp['integrity'])}, warp_mi_tag_len: {warp}, "
            f"group: {b(inp['group'])} }})\n"
            f"    assert o.error == {error}\n"
            f"    assert o.warp_mi_tag_len == {case['warp']}\n"
            f"    assert o.enable_media\n"
            f"    assert !o.enable_video\n"
            f"    assert o.enable_sframe == {b(case['sframe'])}\n")
    if kind == "engine_config":
        inp = case["input"]
        error = "Option.None" if case["error"] is None else \
            f"Option.Some({P}.EngineError.{case['error']})"
        return (
            f"    assert {P}.engine_config_decide("
            f"{P}.EngineConfigInput {{ enable_media: "
            f"{b(inp['media'])}, audio_format_valid: "
            f"{b(inp['valid'])}, pcm_io: {b(inp['pcm'])}, "
            f"format_is_mlow_pair: {b(inp['mlow_pair'])}, "
            f"format_is_opus_pair: {b(inp['opus_pair'])}, "
            f"format_codec_mlow: {b(inp['codec_mlow'])}, "
            f"mlow_available: {b(inp['mlow_avail'])}, "
            f"endpoint_valid: {b(inp['endpoint'])}, "
            f"call_key_len: {inp['key_len']}, payload_type_ok: "
            f"{b(inp['payload_ok'])}, enable_video: "
            f"{b(inp['video'])} }}) == {error}\n")
    if kind == "auth_token":
        tokens = ", ".join(
            "[" + ", ".join(str(x) for x in t) + "]"
            for t in case["tokens"])
        expected = ", ".join(str(x) for x in case["expected"])
        return (f"    assert {P}.select_auth_token([{tokens}], "
                f"{case['index']}) == [{expected}]\n")
    if kind == "tx_ids":
        lines = [f"    let s = {P}.sequential_tx_ids_new()",
                 f"    s.counter = {case['start']}"]
        for expected in case["expected"]:
            lines.append(
                f"    let o = {P}.sequential_next_tx_id(s)")
            lines.append("    s = o.source")
            lines.append(
                "    assert o.id == ["
                + ", ".join(str(x) for x in expected) + "]")
        return "\n".join(lines) + "\n"
    if kind == "next_tick":
        return (f"    assert {P}.next_tick({case['deadline']}, "
                f"{case['now']}, {case['interval']}) "
                f"== {case['expected']}\n")
    if kind == "mic_frame":
        return (f"    assert {P}.mic_frame_admitted("
                f"{case['samples']}) == {b(case['expected'])}\n")
    if kind == "playout_bounds":
        return (f"    let o = {P}.playout_bounds({case['packet']})\n"
                f"    assert o.target == {case['target']}\n"
                f"    assert o.cap == {case['cap']}\n")
    if kind == "playout_cap":
        return (f"    assert {P}.effective_playout_cap("
                f"{case['current']}, {case['packet']}, "
                f"{case['queued']}) == {case['expected']}\n")
    if kind == "playout_drain":
        queued, priming, ticks, packet, cap = case["state"]
        return (
            f"    let o = {P}.drain_playout({P}.PlayoutState "
            f"{{ queued: {queued}, priming: {b(priming)}, "
            f"priming_ticks: {ticks}, packet_samps: {packet}, "
            f"cap: {cap} }})\n"
            f"    assert o.state.queued == {case['queued']}\n"
            f"    assert o.state.priming == {b(case['priming'])}\n"
            f"    assert o.state.priming_ticks == {case['ticks']}\n"
            f"    assert o.drained == {case['drained']}\n"
            f"    assert o.silence == {case['silence']}\n"
            f"    assert o.trimmed == {case['trimmed']}\n")
    if kind == "cancel_in_flight":
        batch = "Option.None" if case["batch_kind"] is None \
            else f"Option.Some({P}.SendBatchKind.{case['batch_kind']})"
        return (f"    let o = {P}.cancel_in_flight({batch}, "
                f"{b(case['epoch'])}, {b(case['audio_only'])})\n"
                f"    assert o.video_access_units "
                f"== {case['units']}\n"
                f"    assert o.packets == {case['packets']}\n")
    if kind == "fatal":
        return (f"    assert {P}.group_update_error_fatal("
                f"{b(case['is_group'])}, {b(case['removed'])}) "
                f"== {b(case['expected'])}\n")
    if kind == "pacer":
        lines = [f"    let p = {P}.video_pacer_new()"]
        for step in case["steps"]:
            lines.append(
                f"    p = {P}.video_pacer_sent(p, {step['now']}, "
                f"{step['bytes']})")
            lines.append(
                f"    assert {P}.video_pacer_rate_bps(p.clone()) "
                f"== {step['rate']}")
            lines.append(
                f"    assert {P}.video_pacer_ready_at(p.clone()) "
                f"== {step['ready_at']}")
            lines.append(
                f"    assert {P}.video_pacer_ready(p.clone(), "
                f"{step['now']}) == {b(step['ready_now'])}")
        return "\n".join(lines) + "\n"
    if kind == "transport_choice":
        return (
            f"    let s = {P}.voip_state_new({b(case['native'])})\n"
            f"    s.relay_provider_installed = "
            f"{b(case['provider'])}\n"
            f"    s.relay_dialer_installed = {b(case['dialer'])}\n"
            f"    assert {P}.RelayTransportChoice.code("
            f"{P}.relay_transport_choice(s)) "
            f"== {b(case['expected'])}\n")
    if kind == "silence_reason":
        return (f"    assert {P}.silence_reason_code("
                f"{case['index']}) == {b(case['expected'])}\n")
    if kind == "codec_source":
        return (f"    assert {P}.codec_decision_source_code("
                f"{case['index']}) == {b(case['expected'])}\n")
    if kind == "group_control_kind":
        return (f"    assert {P}.GroupControlKind.code("
                f"{P}.GroupControlKind.{case['name']}) "
                f"== {b(case['name'])}\n")
    if kind == "close_reason":
        return (f"    assert {P}.CloseReason.code("
                f"{P}.CloseReason.{case['reason']}) "
                f"== {b(case['reason'])}\n")
    if kind == "input_kind":
        return (f"    assert {P}.EngineInputKind.code("
                f"{P}.EngineInputKind.{case['name']}) "
                f"== {b(case['name'])}\n")
    if kind == "output_kind":
        return (f"    assert {P}.EngineOutputKind.code("
                f"{P}.EngineOutputKind.{case['name']}) "
                f"== {b(case['name'])}\n")
    if kind == "codec_switch_error":
        return (f"    assert {P}.CodecSwitchError.code("
                f"{P}.CodecSwitchError.{case['error']}) "
                f"== {b(case['error'])}\n")
    if kind == "engine_error":
        return (f"    assert {P}.EngineError.code("
                f"{P}.EngineError.{case['error']}) "
                f"== {b(case['error'])}\n"
                f"    assert {P}.EngineError.message("
                f"{P}.EngineError.{case['error']}) "
                f"== {b(case['message'])}\n")
    raise ValueError(f"unknown kind {kind}")
GENERATORS = {"queue": gen_queue, "registry": gen_registry,
              "engine": gen_engine, "driver": gen_driver}
def main() -> int:
    root = Path(__file__).resolve().parents[4]
    contract = Path(os.environ.get(
        "CONTRACT_DIR", root / "contract" / "sealed" / "parcel11"))
    overlay = Path(os.environ.get(
        "OVERLAY_DIR", root / "parcels" / "parcel11-voip"))
    blood = os.environ.get(
        "BLOOD_BIN",
        str(root / "tools" / "blood-0.0.22" / "blood"))
    if not Path(blood).is_file():
        blood = str(Path.home() / "workspace" / "whatsvein-wave2"
                    / "tools" / "blood-0.0.22" / "blood")
    fixture = json.loads(
        (contract / "fixtures" / "voip11b.json").read_text())
    cases = fixture["cases"]
    parts = [PRELUDE]
    for case in cases:
        gen = GENERATORS.get(case["kind"], gen_simple)
        body = gen(case)
        parts.append(
            f'test "{case["id"]} {case["kind"]}" {{\n{body}}}\n')
    env = dict(os.environ)
    env["BLOOD_NO_VERDICT_CACHE"] = "1"
    env["NO_COLOR"] = "1"
    # Chunked: one huge harness exceeds Blood resolve depth.
    chunk = 68
    total_passed = 0
    for start in range(0, len(cases), chunk):
        name = f"sealed_11b_tests_{start // chunk}.blood"
        prelude = PRELUDE.replace("namespace parcel11_voip.sealed", f"namespace parcel11_voip.sealed{start // chunk}")
        body = [prelude] + parts[1 + start:1 + start + chunk]
        (overlay / name).write_text("\n".join(body))
        result = subprocess.run(
            [blood, "test", name], cwd=overlay, env=env,
            capture_output=True, text=True, timeout=900)
        sys.stdout.write(result.stdout)
        sys.stderr.write(result.stderr)
        if result.returncode != 0:
            return 1
        want = min(chunk, len(cases) - start)
        if f"passed={want}" not in result.stdout:
            print(f"expected {want} passed in {name}",
                  file=sys.stderr)
            return 1
        total_passed += want
    if total_passed != len(cases):
        return 1
    print(f"sealed parcel11 11b: {len(cases)} checks passed")
    return 0
if __name__ == "__main__":
    raise SystemExit(main())
