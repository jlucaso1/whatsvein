#!/usr/bin/env python3
"""Harness generation for parcel 10 slice 10aa checks.

Imported by run_checks.py; kinds are prefixed `10aa.`.
Fixture data is fixtures/keepalive_handlers.json.
"""

from __future__ import annotations

P = "parcel10_core"


def q(s) -> str:
    return '"' + str(s).replace("\\", "\\\\").replace(
        '"', '\\"').replace("$", "\\$") + '"'


def b(v) -> str:
    return "true" if v else "false"


def opt_u64(v) -> str:
    return "Option.None" if v is None else f"Option.Some({v})"


def node(tag, attrs, children=()) -> str:
    attr_lit = ", ".join(
        f"{P}.StanzaAttr {{ key: {q(k)}, value: {q(v)} }}"
        for k, v in attrs)
    child_lit = ", ".join(children)
    return (f"{P}.stanza_node({q(tag)}, [{attr_lit}], "
            f"[{child_lit}])")


def scenario(case: int) -> list[str]:
    if case == 0:
        # Activity arming: first send anchors, later sends
        # do not push it out, receive cancels, stale re-arms.
        return [
            f"let a = {P}.keepalive_activity_new()",
            f"let a = {P}.keepalive_record_frame_sent(a, 10, 1000)",
            "assert a.first_send_ms == Option.Some(1000)",
            f"let a = {P}.keepalive_record_frame_sent(a, 10, 9000)",
            "assert a.first_send_ms == Option.Some(1000)",
            "assert a.frames_sent == 2 && a.bytes_sent == 20",
            f"let a = {P}.keepalive_mark_received(a, 9500)",
            "assert a.first_send_ms.is_none()",
            f"let a = {P}.keepalive_record_frame_sent(a, 10, 9600)",
            "assert a.first_send_ms == Option.Some(9600)",
            "let stale = a.clone()",
            "stale.first_send_ms = Option.Some(9500)",
            f"let stale = {P}.keepalive_arm_deadline(stale, 9900)",
            "assert stale.first_send_ms == Option.Some(9900)",
        ]
    if case == 1:
        # Unauthenticated and single-frame batches never
        # refresh receive time; authenticated multi-frame do.
        return [
            f"let a = {P}.keepalive_mark_received("
            f"{P}.keepalive_activity_new(), 1000)",
            f"let a = {P}.keepalive_record_frame_sent(a, 10, 2000)",
            f"let a = {P}.keepalive_record_recv_batch("
            "a, 50, 3, false, 9000)",
            "assert a.last_received_ms == Option.Some(1000)",
            "assert a.first_send_ms == Option.Some(2000)",
            f"let a = {P}.keepalive_record_recv_batch("
            "a, 50, 1, true, 9500)",
            "assert a.last_received_ms == Option.Some(1000)",
            f"let a = {P}.keepalive_record_recv_batch("
            "a, 50, 2, true, 9900)",
            "assert a.last_received_ms == Option.Some(9900)",
            "assert a.first_send_ms.is_none()",
            "assert a.frames_received == 6",
        ]
    if case == 2:
        # Health: failed probe authorizes watchdog reconnect
        # only for the same unanswered anchor; recent
        # activity skips and restores.
        return [
            f"let h = {P}.connection_health_new()",
            f"let done = {P}.connection_health_probe_completed("
            f"h, {P}.KeepaliveProbeOutcome.TransientFailure, "
            "10000, Option.None, Option.None, Option.Some(1000))",
            "assert done.0.failures == 1",
            f"assert done.1 == {P}.KeepaliveHealthAction.Skip",
            f"let before = {P}.connection_health_before_probe("
            "done.0.clone(), 21000, Option.None, "
            "Option.Some(1000))",
            f"assert before.1 == {P}.KeepaliveHealthAction.Probe",
            f"let before = {P}.connection_health_before_probe("
            "done.0.clone(), 21001, Option.None, "
            "Option.Some(1000))",
            "assert before.1 == "
            f"{P}.KeepaliveHealthAction.Reconnect",
            f"let before = {P}.connection_health_before_probe("
            "done.0.clone(), 99000, Option.None, "
            "Option.Some(50000))",
            f"assert before.1 == {P}.KeepaliveHealthAction.Probe",
            f"let before = {P}.connection_health_before_probe("
            "done.0.clone(), 30000, Option.Some(25000), "
            "Option.Some(26000))",
            f"assert before.1 == {P}.KeepaliveHealthAction.Skip",
            "assert before.0.failures == 0",
        ]
    if case == 3:
        # Three transient failures terminal; skipped and
        # fatal settle without counting; answered error
        # keeps no anchor.
        return [
            f"let h = {P}.connection_health_new()",
            f"let done = {P}.connection_health_probe_completed("
            f"h.clone(), {P}.KeepaliveProbeOutcome.Skipped, "
            "999999, Option.None, Option.None, Option.Some(1))",
            f"assert done.1 == {P}.KeepaliveHealthAction.Skip",
            "assert done.0.failures == 0",
            f"let done = {P}.connection_health_probe_completed("
            f"h.clone(), {P}.KeepaliveProbeOutcome.FatalFailure, "
            "999999, Option.None, Option.None, Option.Some(1))",
            f"assert done.1 == {P}.KeepaliveHealthAction.Stop",
            f"let done = {P}.connection_health_probe_completed("
            f"h.clone(), "
            f"{P}.KeepaliveProbeOutcome.TransientFailure, "
            "30000, Option.None, Option.Some(29000), "
            "Option.Some(1000))",
            "assert done.0.failed_probe_deadline_ms.is_none()",
            "let state = h.clone()",
            "for i in 1..4 {",
            f"    let step = {P}.connection_health_probe_completed("
            "state.clone(), "
            f"{P}.KeepaliveProbeOutcome.TransientFailure, "
            "i * 30000, Option.None, Option.None, Option.None)",
            "    state = step.0",
            "    if i < 3 {",
            f"        assert step.1 == {P}.KeepaliveHealthAction.Skip",
            "    } else {",
            "        assert step.1 == "
            f"{P}.KeepaliveHealthAction.Reconnect",
            "    }",
            "}",
        ]
    if case == 4:
        # Maintenance cadence over 120 ticks.
        return [
            f"let schedule = {P}.maintenance_schedule_new()",
            "for tick in 1..121 {",
            f"    let done = {P}.maintenance_schedule_tick("
            "schedule.clone(), 30, 20)",
            "    schedule = done.0",
            "    assert done.1.retention == (tick % 12 == 0)",
            "    assert done.1.session == (tick % 30 == 0)",
            "    assert done.1.engine == (tick % 20 == 0)",
            "}",
            f"assert {P}.keepalive_maintenance_ticks() == 981",
            f"assert {P}.keepalive_engine_ticks() == 163",
        ]
    if case == 5:
        # Probe gate: pending defers, watchdog and silence
        # probe, not-connected is fatal.
        return [
            f"let a = {P}.keepalive_mark_received("
            f"{P}.keepalive_activity_new(), 100000)",
            f"assert {P}.keepalive_probe_gate("
            "false, false, a.clone(), 100000) == "
            f"{P}.KeepaliveProbeGate.FatalNotConnected",
            f"assert {P}.keepalive_probe_gate("
            "true, true, a.clone(), 110000) == "
            f"{P}.KeepaliveProbeGate.SkippedPending",
            f"assert {P}.keepalive_probe_gate("
            "true, true, a.clone(), 130000) == "
            f"{P}.KeepaliveProbeGate.Probe",
            f"let armed = {P}.keepalive_record_frame_sent("
            "a.clone(), 10, 101000)",
            f"assert {P}.keepalive_probe_gate("
            "true, true, armed.clone(), 121001) == "
            f"{P}.KeepaliveProbeGate.Probe",
            f"assert {P}.keepalive_probe_gate("
            f"true, true, {P}.keepalive_activity_new(), 1000) "
            f"== {P}.KeepaliveProbeGate.Probe",
        ]
    if case == 6:
        # Ping spec and RTT-midpoint server-time offset.
        return [
            f"let ping = {P}.keepalive_ping_default()",
            'assert ping.xmlns == "w:p"',
            'assert ping.query_type == "get"',
            'assert ping.to == "s.whatsapp.net"',
            "assert ping.timeout_ms == Option.Some(20000)",
            "assert !ping.has_content",
            f"assert {P}.keepalive_server_time_offset_ms("
            'Option.Some("102"), 100000, 2000) '
            "== Option.Some(1000)",
            f"assert {P}.keepalive_server_time_offset_ms("
            "Option.None, 100000, 2000).is_none()",
            f"assert {P}.keepalive_server_time_offset_ms("
            'Option.Some("0"), 100000, 2000).is_none()',
            f"assert {P}.keepalive_server_time_offset_ms("
            'Option.Some("9999999999999999"), 0, 0).is_none()',
        ]
    if case == 7:
        # Loop tick begin: exits before maintenance,
        # maintenance and sweep before the probe decision.
        return [
            f"let loop_state = {P}.keepalive_loop_new(7, 3600)",
            f"let a = {P}.keepalive_activity_new()",
            f"let begun = {P}.keepalive_tick_begin("
            "loop_state.clone(), true, true, 7, 100000, "
            "a.clone())",
            "assert begun.1.action == "
            f"{P}.KeepaliveTickAction.ExitShutdown",
            "assert !begun.1.drop_expired_ack_waiters",
            f"let begun = {P}.keepalive_tick_begin("
            "loop_state.clone(), false, false, 7, 100000, "
            "a.clone())",
            "assert begun.1.action == "
            f"{P}.KeepaliveTickAction.ExitNotConnected",
            f"let begun = {P}.keepalive_tick_begin("
            "loop_state.clone(), false, true, 8, 100000, "
            "a.clone())",
            "assert begun.1.action == "
            f"{P}.KeepaliveTickAction.ExitGenerationRetired",
            "assert begun.0.maintenance.retention == 0",
            f"let begun = {P}.keepalive_tick_begin("
            "loop_state.clone(), false, true, 7, 100000, "
            "a.clone())",
            f"assert begun.1.action == {P}.KeepaliveTickAction.Probe",
            "assert begun.1.drop_expired_ack_waiters",
            "assert begun.0.maintenance.retention == 1",
        ]
    if case == 8:
        # Loop tick complete: watchdog recycle names the
        # loop generation; skipped skips the watchdog check.
        return [
            f"let loop_state = {P}.keepalive_loop_new(7, 3600)",
            f"let a = {P}.keepalive_record_frame_sent("
            f"{P}.keepalive_activity_new(), 10, 1000)",
            f"let done = {P}.keepalive_tick_complete("
            f"loop_state.clone(), {P}.KeepaliveProbeOutcome.Ok, "
            "30000, Option.None, a.clone())",
            "assert done.1.action == "
            f"{P}.KeepaliveLoopAction.ReconnectWatchdog",
            "assert done.1.recycle_generation == Option.Some(7)",
            f"let done = {P}.keepalive_tick_complete("
            f"loop_state.clone(), "
            f"{P}.KeepaliveProbeOutcome.Skipped, "
            "30000, Option.None, a.clone())",
            "assert done.1.action == "
            f"{P}.KeepaliveLoopAction.ContinueSkipped",
            "assert done.1.recycle_generation.is_none()",
            f"let done = {P}.keepalive_tick_complete("
            f"loop_state.clone(), "
            f"{P}.KeepaliveProbeOutcome.FatalFailure, "
            "30000, Option.None, a.clone())",
            "assert done.1.action == "
            f"{P}.KeepaliveLoopAction.ExitFatal",
        ]
    if case == 9:
        # Retention cutoffs, startup subset, session gate.
        return [
            f"let plan = {P}.keepalive_retention_plan("
            "1000000, 3600, true, true)",
            "assert plan.sent_cutoff_secs == Option.Some(996400)",
            "assert plan.pending_cutoff_secs "
            "== Option.Some(395200)",
            "assert plan.base_key_cutoff_secs == 996400",
            "assert plan.msg_secret_cutoff_secs "
            "== Option.Some(1000000)",
            f"let startup = {P}.keepalive_retention_plan("
            "1000000, 0, false, false)",
            "assert startup.sent_cutoff_secs.is_none()",
            "assert startup.pending_cutoff_secs.is_none()",
            f"let session = {P}.keepalive_session_maintenance("
            "3, 4, false)",
            "assert !session.rotate_signed_prekey",
            "assert session.prune_tc_tokens",
            "assert session.report_errors",
            f"assert {P}.keepalive_cache_sweep_order(false)"
            ".len() == 10",
            f"assert {P}.keepalive_cache_sweep_order(true)"
            ".len() == 11",
        ]
    if case == 10:
        presence = node("presence", [
            ("from", "12025550100@s.whatsapp.net"),
            ("type", "unavailable"),
            ("last", "1700000000")])
        future = node("presence", [
            ("from", "12025550100@s.whatsapp.net"),
            ("type", "future-value"),
            ("last", "soon")])
        missing = node("presence", [])
        return [
            f"let outcome = {P}.handle_presence_stanza({presence})",
            "match outcome {",
            f"    {P}.PresenceOutcome.Dispatched(event) => {{",
            f"        assert event.status == "
            f"{P}.PresenceStatus.Unavailable",
            "        assert event.last_seen_secs "
            "== Option.Some(1700000000)",
            "    },",
            f"    {P}.PresenceOutcome.DroppedMissingFrom => "
            "assert false,",
            "}",
            f"assert {P}.handle_presence_stanza({future}).code() "
            '== "Presence:12025550100@s.whatsapp.net:available"',
            f"assert {P}.handle_presence_stanza({missing}).code() "
            '== "Presence:DroppedMissingFrom"',
            f"let required = {P}.stanza_require_from("
            f'{missing}, "Presence")',
            "assert required.warning == Option.Some("
            '"Presence missing required \'from\' attribute")',
        ]
    if case == 11:
        group = node("chatstate", [
            ("from", "123456789-1234567890@g.us"),
            ("participant", "12025550100@s.whatsapp.net")],
            [node("composing", [("media", "audio")])])
        echo = node("chatstate", [
            ("to", "12025550100@s.whatsapp.net")],
            [node("composing", [])])
        missing = node("chatstate", [])
        wrong = node("message", [
            ("from", "12025550100@s.whatsapp.net")])
        return [
            f"assert {P}.handle_chatstate_stanza({group}, true)"
            ".code() == "
            '"ChatPresence:123456789-1234567890@g.us'
            ':recording_audio"',
            f"let stanza = {P}.parse_chatstate_stanza({group})?",
            f"let dispatch = {P}.chatstate_dispatch(stanza, true)",
            "assert dispatch.is_group && dispatch.dispatched",
            'assert dispatch.sender.render() '
            '== "12025550100@s.whatsapp.net"',
            f"assert {P}.handle_chatstate_stanza({echo}, true)"
            '.code() == "Chatstate:IgnoredSelfEcho"',
            f"assert {P}.handle_chatstate_stanza({missing}, true)"
            ".code() == "
            '"Chatstate:ParseFailed:missing required '
            'attribute \'from\'"',
            f"assert {P}.handle_chatstate_stanza({wrong}, true)"
            ".code() == "
            '"Chatstate:ParseFailed:expected <chatstate>, '
            'got <message>"',
            f"assert {P}.stanza_render("
            f"{P}.chat_activity_child_node("
            f"{P}.ChatActivity.RecordingAudio)) "
            '== "<composing media=\\"audio\\"/>"',
        ]
    if case == 12:
        ping = node("iq", [
            ("from", "s.whatsapp.net"), ("id", "ping-1"),
            ("type", "get"), ("xmlns", "urn:xmpp:ping")])
        result = node("iq", [("type", "result")])
        return [
            f"let handled = {P}.handle_iq_stanza("
            f"{ping}, false, false, true)",
            f"assert handled.outcome == {P}.IqOutcome.PongSent",
            "assert handled.handled",
            "match handled.pong.clone() {",
            f"    Option.Some(pong) => assert {P}.stanza_render"
            "(pong) == "
            '"<iq to=\\"s.whatsapp.net\\" type=\\"result\\" '
            'id=\\"ping-1\\"/>",',
            "    Option.None => assert false,",
            "}",
            f"assert {P}.handle_iq_stanza({ping}, true, false, "
            f"true).outcome == {P}.IqOutcome.ShutdownSettled",
            f"let handled = {P}.handle_iq_stanza("
            f"{result}, false, false, true)",
            f"assert handled.outcome == {P}.IqOutcome.LateResult",
            "assert !handled.handled",
            f"assert {P}.handle_iq_stanza({result}, false, true, "
            f"true).outcome == {P}.IqOutcome.DelegatedHandled",
        ]
    if case == 13:
        banned = node("failure", [
            ("reason", "402"), ("code", "101"),
            ("expire", "21600"), ("message", "banned")])
        incomplete = node("failure", [("reason", "402")])
        unavailable = node("failure", [("reason", "503")])
        unknown = node("failure", [
            ("reason", "600"),
            ("logout_message_locale", "en")])
        missing = node("failure", [])
        return [
            f"let handled = {P}.handle_failure_stanza({banned})",
            f"assert handled.event == {P}.FailureEvent.TemporaryBan",
            "assert handled.stop_reconnect",
            "assert handled.temp_ban_expire_secs "
            "== Option.Some(21600)",
            f"assert {P}.handle_failure_stanza({incomplete})"
            f".event == {P}.FailureEvent.ConnectFailure",
            f"let handled = {P}.handle_failure_stanza("
            f"{unavailable})",
            "assert handled.clear_expected_disconnect",
            "assert !handled.stop_reconnect",
            f"let handled = {P}.handle_failure_stanza({unknown})",
            'assert handled.reason.code() == "Unknown:600"',
            "assert handled.logout_message.is_none()",
            f"assert {P}.handle_failure_stanza({missing})"
            '.reason.code() == "Unknown:0"',
        ]
    if case == 14:
        conflict = node("stream:error", [], [
            node("conflict", [("type", "replaced")])])
        ack = node("stream:error", [], [node("ack", [])])
        success = node("success", [
            ("lid", "10000000001@lid"),
            ("t", "1700000100")])
        return [
            f"let decision = {P}.handle_stream_error_stanza("
            f"{conflict})",
            'assert decision.event == "StreamReplaced"',
            "assert decision.stop_reconnect",
            f"assert {P}.handle_stream_error_stanza({ack})"
            '.event == "StreamError:ack-owed"',
            f"let handled = {P}.handle_success_stanza("
            f"{success}, false, Option.Some(9), 1700000000)",
            f"assert handled.action == {P}.SuccessAction.Admitted",
            "assert handled.spawn_keepalive_generation "
            "== Option.Some(9)",
            "assert handled.server_time_offset_ms "
            "== Option.Some(100000)",
            "assert !handled.lid_warning",
            f"assert {P}.handle_success_stanza({success}, true, "
            "Option.Some(9), 0).action == "
            f"{P}.SuccessAction.IgnoredExpectedDisconnect",
            f"assert {P}.handle_success_stanza({success}, false, "
            "Option.None, 0).action == "
            f"{P}.SuccessAction.IgnoredUnauthenticated",
        ]
    # Typed dispatch through the sink effect.
    presence = node("presence", [
        ("from", "12025550100@s.whatsapp.net")])
    message = node("message", [
        ("from", "12025550100@s.whatsapp.net"),
        ("id", "m1")])
    unknown = node("future-tag", [
        ("from", "12025550100@s.whatsapp.net"),
        ("id", "x1")])
    return [
        f"let cell = {P}.stanza_event_sink_memory()",
        "defer std.sync.Shared.release_mutex(move cell)",
        f"let inputs = {P}.stanza_dispatch_inputs_default()",
        f"provide {{ {P}.StanzaEventSink.Memory(cell.share()) }} {{",
        f"    let outcome = {P}.stanza_dispatch("
        f"{presence}, inputs.clone())",
        "    assert outcome.handled",
        f"    assert outcome.handler == "
        f"Option.Some({P}.HandlerKind.Presence)",
        f"    let outcome = {P}.stanza_dispatch("
        f"{message}, inputs.clone())",
        '    assert outcome.summary == "Delegated:Message"',
        "    assert outcome.event.is_none()",
        f"    let outcome = {P}.stanza_dispatch("
        f"{unknown}, inputs.clone())",
        "    assert !outcome.handled && outcome.nack",
        "    assert outcome.handler.is_none()",
        "}",
        f"assert {P}.stanza_event_sink_calls(cell) == ["
        '"Presence:12025550100@s.whatsapp.net:available"]',
    ]


def gen_10aa(fx, check):
    kind, case = check["kind"], check["case"]
    if kind == "10aa.constants":
        c = fx["constants"]
        return [
            f"assert {P}.KEEPALIVE_INTERVAL_MIN_MS "
            f"== {c['interval_min_ms']}",
            f"assert {P}.KEEPALIVE_INTERVAL_MAX_MS "
            f"== {c['interval_max_ms']}",
            f"assert {P}.KEEPALIVE_RESPONSE_DEADLINE_MS "
            f"== {c['deadline_ms']}",
            f"assert {P}.DEAD_SOCKET_TIME_MS "
            f"== {c['dead_socket_ms']}",
            f"assert {P}.KEEPALIVE_TERMINAL_FAILURES "
            f"== {c['terminal_failures']}",
            f"assert {P}.KEEPALIVE_RETENTION_TICKS "
            f"== {c['retention_ticks']}",
        ]
    if kind == "10aa.interval":
        c = fx["intervals"][case]
        return [f"assert {P}.keepalive_interval_ms({c['draw']}) "
                f"== {c['ms']}"]
    if kind == "10aa.dead_socket":
        c = fx["dead_socket"][case]
        return [
            f"assert {P}.keepalive_is_dead_socket("
            f"{opt_u64(c['armed'])}, {opt_u64(c['received'])}, "
            f"{c['now']}) == {b(c['dead'])}"]
    if kind == "10aa.elapsed":
        c = fx["elapsed"][case]
        return [
            f"assert {P}.keepalive_elapsed_since("
            f"{opt_u64(c['anchor'])}, {c['now']}) "
            f"== {opt_u64(c['elapsed'])}"]
    if kind == "10aa.classify":
        c = fx["classify"][case]
        return [
            f"assert {P}.keepalive_classify_error("
            f"{P}.KeepaliveIqError.{c['error']}).code() "
            f"== {q(c['outcome'])}",
            f"assert {P}.keepalive_is_benign_teardown("
            f"{P}.KeepaliveIqError.{c['error']}) "
            f"== {b(c['benign'])}",
        ]
    if kind == "10aa.reason":
        c = fx["reasons"][case]
        return [
            f"let reason = {P}.connect_failure_reason_from_code("
            f"{c['wire']})",
            f"assert reason.code() == {q(c['code'])}",
            f"assert reason.wire() == {c['wire']}",
            f"assert reason.is_logged_out() "
            f"== {b(c['logged_out'])}",
            f"assert reason.should_reconnect() "
            f"== {b(c['reconnect'])}",
        ]
    if kind == "10aa.temp_ban":
        c = fx["temp_bans"][case]
        return [
            f"let reason = {P}.temp_ban_reason_from_code("
            f"{c['wire']})",
            f"assert reason.code() == {q(c['code'])}",
            f"assert reason.wire() == {c['wire']}",
            f"assert reason.message() == {q(c['message'])}",
        ]
    if kind == "10aa.scenario":
        return scenario(case)
    if kind == "invariant.10aa.router":
        lines = []
        for row in fx["router"]:
            tag = (f"Option.Some({P}.StanzaTag.{row['tag']})"
                   if row["tag"] else "Option.None")
            handler = (f"Option.Some({P}.HandlerKind"
                       f".{row['handler']})"
                       if row["handler"] else "Option.None")
            fallback = (f"Option.Some({P}.HandlerKind"
                        f".{row['fallback']})"
                        if row["fallback"] else "Option.None")
            lines.append(
                f"assert {P}.stanza_handler_for({tag}) "
                f"== {handler}")
            lines.append(
                f"assert {P}.stanza_fallback_handler({tag}) "
                f"== {fallback}")
            lines.append(
                f"assert {P}.stanza_tag_modeled({tag}) "
                f"== {b(row['modeled'])}")
        return lines
    if kind == "invariant.10aa.interval_range":
        return [
            "let draw: u64 = 0",
            "while draw < 100000 {",
            f"    let ms = {P}.keepalive_interval_ms(draw)",
            "    assert ms >= 15000 && ms <= 30000",
            "    draw = draw + 977",
            "}",
            f"assert {P}.keepalive_interval_ms(0) == 15000",
            f"assert {P}.keepalive_interval_ms(15000) == 30000",
        ]
    raise AssertionError(kind)
