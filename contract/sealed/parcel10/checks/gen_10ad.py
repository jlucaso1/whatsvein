#!/usr/bin/env python3
"""Harness generation for parcel 10 slice 10ad checks.

Imported by run_checks.py; kinds are prefixed `10ad.`.
Fixture data is fixtures/ib_handler.json. The fx10ad_*
loopback helpers come from the run_checks prelude: an
independent peer socket exchanges framed clean IQs with
the candidate; no answer is a failure, never a skip.
"""

from __future__ import annotations

P = "parcel10_core"


def q(s) -> str:
    return '"' + str(s).replace("\\", "\\\\").replace(
        '"', '\\"').replace("$", "\\$") + '"'


def b(v) -> str:
    return "true" if v else "false"


def attr(key, value) -> str:
    return (f"{P}.StanzaAttr {{ key: {q(key)}, "
            f"value: {q(value)} }}")


def child(tag, attrs=()) -> str:
    lit = ", ".join(attr(k, v) for k, v in attrs)
    return f"{P}.stanza_empty_node({q(tag)}, [{lit}])"


def ib(children) -> str:
    lit = ", ".join(children)
    return f"{P}.stanza_node(\"ib\", [], [{lit}])"


def scenario(case: int) -> list[str]:
    if case == 0:
        node = ib([
            child("dirty", [("type", "groups"),
                            ("timestamp", "7")]),
            child("dirty", [("type", "account_sync")]),
            child("dirty"),
            child("dirty", [("type", "syncd_app_state"),
                            ("timestamp", "bad")]),
            child("dirty",
                  [("type", "newsletter_metadata")]),
        ])
        return [
            f"let outcome = {P}.handle_ib_stanza({node}, "
            f"{P}.ib_inputs_default())",
            "assert outcome.handled",
            "assert outcome.summary() == "
            + q("DirtyState:groups@7;"
                "DirtyState:account_sync@-;"
                "Warn:Dirty notification missing 'type' "
                "attribute;"
                "Warn:Invalid dirty notification: invalid "
                "timestamp 'bad': invalid digit found in "
                "string;"
                "DirtyState:newsletter_metadata@-;"
                "SpawnDirtyBatch:wait=false:"
                "[account_sync@-];"
                "SpawnDirtyBatch:wait=true:"
                "[groups@7,newsletter_metadata@-]"),
            f"assert {P}.dirty_bits_code("
            "outcome.immediate_bits) == \"account_sync@-\"",
            f"assert {P}.dirty_bits_code("
            "outcome.waiting_bits) "
            "== \"groups@7,newsletter_metadata@-\"",
        ]
    if case == 1:
        node = ib([child("dirty",
                         [("type", "account_sync")])])
        return [
            f"let inputs = {P}.ib_inputs_default()",
            "inputs.has_dirty_handler = false",
            f"let outcome = {P}.handle_ib_stanza({node}, "
            "inputs)",
            "assert outcome.summary() == "
            + q("SpawnDirtyBatch:wait=false:"
                "[account_sync@-]"),
        ]
    if case == 2:
        node = ib([
            child("offline_preview", [
                ("count", "4294967297"),
                ("message", "2147483648"),
                ("notification", "bad"),
                ("status", "3"),
            ]),
            child("offline_preview", [("count", "0")]),
            child("offline_preview", [
                ("count", "2147483648")]),
        ])
        return [
            f"let outcome = {P}.handle_ib_stanza({node}, "
            f"{P}.ib_inputs_default())",
            "assert outcome.summary() == "
            + q("OfflinePreview:total=1,appdata=0,"
                "message=-2147483648,notification=0,"
                "receipt=0,call=0,status=3;"
                "SpawnFirstOfflineBatch:1;"
                "OfflinePreview:total=0,appdata=0,"
                "message=0,notification=0,receipt=0,"
                "call=0,status=0;"
                "OfflinePreview:total=-2147483648,"
                "appdata=0,message=0,notification=0,"
                "receipt=0,call=0,status=0"),
        ]
    if case == 3:
        node = ib([child("offline", [("count", "5")])])
        return [
            f"let outcome = {P}.handle_ib_stanza({node}, "
            f"{P}.ib_inputs_default())",
            "assert outcome.summary() == "
            + q("OfflineComplete:5;"
                "ScheduleDeviceSyncFlush:2000"),
            f"assert {P}.ib_device_sync_flush_due(true, false)",
            f"assert !{P}.ib_device_sync_flush_due(true, true)",
            f"assert !{P}.ib_device_sync_flush_due(false, false)",
        ]
    if case == 4:
        routing = (f"{P}.stanza_node(\"edge_routing\", [], "
                   f"[{P}.stanza_bytes_node("
                   "\"routing_info\", [], [9, 8, 7, 6])])")
        empty = (f"{P}.stanza_node(\"edge_routing\", [], "
                 f"[{P}.stanza_bytes_node("
                 "\"routing_info\", [], [])])")
        bare = child("edge_routing")
        node = ib([routing, empty, bare])
        return [
            f"let outcome = {P}.handle_ib_stanza({node}, "
            f"{P}.ib_inputs_default())",
            "assert outcome.summary() "
            "== \"StoreEdgeRouting:4\"",
        ]
    if case == 5:
        node = ib([
            child("tos"), child("tos"),
            child("recovery_nonce", [("nonce", "s3cr3t")]),
            child("priority_offline_complete"),
            child("thread_metadata"),
            child("future_kind"),
        ])
        return [
            f"let outcome = {P}.handle_ib_stanza({node}, "
            f"{P}.ib_inputs_default())",
            "assert outcome.warned == 3",
            "assert !outcome.summary()"
            ".contains(\"s3cr3t\")",
            "assert outcome.summary() == " + q(
                "Warn:Known ib child <tos>: local "
                "terms-of-service acceptance synchronization "
                "is not implemented;"
                "Debug:Known ib child <tos>: local "
                "terms-of-service acceptance synchronization "
                "is not implemented;"
                "Warn:Known ib child <recovery_nonce>: CTWA "
                "access-token nonce recovery is not "
                "implemented;"
                "Debug:Received thread metadata, ignoring "
                "for now.;"
                "Warn:Unhandled ib child: <future_kind>"),
            f"let inputs = {P}.ib_inputs_default()",
            "inputs.warned = outcome.warned",
            f"let again = {P}.handle_ib_stanza("
            f"{ib([child('tos')])}, inputs)",
            "assert again.summary()"
            ".starts_with(\"Debug:Known ib\")",
        ]
    if case in (6, 7, 8, 9, 10):
        setup = [
            f"let inputs = {P}.ib_inputs_default()",
            "inputs.now_secs = 1000",
            f"inputs.version = {P}.app_version(2, 3000, 1)",
        ]
        held = (
            "inputs.held_expiration = Option.Some("
            f"{P}.ServerClientExpiration {{ "
            "expires_at: 999999999, version: "
            f"{P}.app_version(2, 3000, {1 if case != 9 else 2})"
            " })")
        if case == 6:
            node = ib([child("client_expiration",
                             [("t", "999999999")])])
            expect = ("SetClientExpiration:999999999@2.3000.1;"
                      "ClientExpirationChanged:999999999"
                      "@2.3000.1:withdrawn=false")
            return setup + [
                f"let outcome = {P}.handle_ib_stanza({node}, "
                "inputs)",
                f"assert outcome.summary() == {q(expect)}",
            ]
        if case == 7:
            lines = setup + [held]
            for raw in ("-5", "soon", "99999999999999999999"):
                node = ib([child("client_expiration",
                                 [("t", raw)])])
                lines += [
                    f"let outcome = {P}.handle_ib_stanza("
                    f"{node}, inputs.clone())",
                    "assert outcome.summary() == " + q(
                        "Warn:client_expiration carried an "
                        f"unusable t={raw}; ignoring"),
                ]
            return lines
        node = ib([child("client_expiration")])
        if case == 8:
            expect = ("SetClientExpiration:none;"
                      "ClientExpirationChanged:none@2.3000.1"
                      ":withdrawn=true")
            return setup + [held,
                f"let outcome = {P}.handle_ib_stanza({node}, "
                "inputs)",
                f"assert outcome.summary() == {q(expect)}"]
        if case == 9:
            return setup + [held,
                f"let outcome = {P}.handle_ib_stanza({node}, "
                "inputs)",
                "assert outcome.summary() "
                "== \"SetClientExpiration:none\""]
        return setup + [
            f"let outcome = {P}.handle_ib_stanza({node}, "
            "inputs)",
            "assert outcome.summary() == \"none\"",
            "assert outcome.handled",
        ]
    if case == 11:
        return [
            f"assert {P}.clean_dirty_bits_node([], \"1\")"
            ".is_none()",
            f"let bits: Vec<{P}.DirtyBit> = ["
            f"{P}.dirty_bit_with_timestamp("
            f"{P}.DirtyType.Groups, 7), "
            f"{P}.dirty_bit_new({P}.DirtyType.SyncdAppState)]",
            f"let node = match {P}.clean_dirty_bits_node("
            "bits, \"42\") {",
            "    Option.Some(found) => found,",
            f"    Option.None => {P}.stanza_empty_node"
            "(\"none\", []),",
            "}",
            f"assert {P}.stanza_render(node) == " + q(
                "<iq id=\"42\" "
                "xmlns=\"urn:xmpp:whatsapp:dirty\" "
                "type=\"set\" to=\"s.whatsapp.net\">"
                "<clean type=\"groups\" timestamp=\"7\"/>"
                "<clean type=\"syncd_app_state\"/></iq>"),
        ]
    if case in (12, 13, 14, 15, 16):
        bits = (f"let bits: Vec<{P}.DirtyBit> = ["
                f"{P}.dirty_bit_new({P}.DirtyType.Groups), "
                f"{P}.dirty_bit_new("
                f"{P}.DirtyType.NewsletterMetadata), "
                f"{P}.dirty_bit_new("
                f"{P}.DirtyType.SyncdAppState)]")
        if case == 12:
            return [bits,
                f"let inputs = {P}.dirty_batch_inputs_default"
                "(bits.clone(), true)",
                "inputs.shutting_down = true",
                f"assert {P}.dirty_batch_decide(inputs).stage"
                " == \"StopShuttingDown\"",
                f"let inputs = {P}.dirty_batch_inputs_default"
                "(bits.clone(), true)",
                "inputs.generation = 9",
                f"assert {P}.dirty_batch_decide(inputs).stage"
                " == \"StopScopeLost:Retired\"",
                f"let inputs = {P}.dirty_batch_inputs_default"
                "(bits, true)",
                "inputs.scope.deadline_ms = Option.Some(10)",
                "inputs.now_ms = 10",
                f"assert {P}.dirty_batch_decide(inputs).stage"
                " == \"StopScopeLost:Expired\"",
            ]
        if case == 13:
            return [bits,
                f"let inputs = {P}.dirty_batch_inputs_default"
                "(bits, true)",
                "inputs.groups_refresh_ok = false",
                f"let outcome = {P}.dirty_batch_decide(inputs)",
                "assert outcome.withheld_groups",
                f"assert {P}.dirty_bits_code("
                "outcome.final_clean_bits) == "
                "\"newsletter_metadata@-,syncd_app_state@-\"",
                "assert outcome.resync.code() "
                "== \"Attempt:0\"",
            ]
        if case == 14:
            return [bits,
                f"let inputs = {P}.dirty_batch_inputs_default"
                "(bits, true)",
                "inputs.offline_completed = false",
                f"let outcome = {P}.dirty_batch_decide(inputs)",
                f"assert {P}.dirty_bits_code("
                "outcome.newsletter_clean_bits) == "
                "\"newsletter_metadata@-,syncd_app_state@-\"",
                f"assert {P}.dirty_bits_code("
                "outcome.final_clean_bits) == \"groups@-\"",
                "assert !outcome.newsletter_clean_warned",
            ]
        if case == 15:
            return [bits,
                f"let inputs = {P}.dirty_batch_inputs_default"
                "(bits, true)",
                "inputs.offline_completed = false",
                "inputs.completion_wait_ok = false",
                "inputs.newsletter_clean_ok = false",
                f"let outcome = {P}.dirty_batch_decide(inputs)",
                "assert outcome.stage "
                "== \"StopCompletionWait\"",
                "assert outcome.newsletter_clean_warned",
                "assert outcome.final_clean_bits.is_empty()",
            ]
        return [bits,
            f"let inputs = {P}.dirty_batch_inputs_default"
            "(bits, false)",
            "inputs.bound = false",
            "inputs.attempt_signal_fired = true",
            "inputs.generation_after_clean = 4",
            f"let outcome = {P}.dirty_batch_decide(inputs)",
            "assert outcome.stage == \"Cleaned\"",
            "assert outcome.final_clean_warned",
            "assert outcome.needs_resync",
            "assert outcome.resync.code() "
            "== \"RetainQuietly:4\"",
        ]
    if case == 17:
        scope = (f"{P}.SyncScope {{ generation: 3, "
                 "deadline_ms: Option.None }")
        return [
            f"let scope = {scope}",
            f"assert {P}.dirty_resync_decision(true, "
            "scope.clone(), 4, true, false, false).code() "
            "== \"RetainQuietly:4\"",
            f"assert {P}.dirty_resync_decision(true, "
            "scope.clone(), 4, true, false, true).code() "
            "== \"TerminalSkip\"",
            f"assert {P}.dirty_resync_decision(true, "
            "scope.clone(), 4, false, false, false).code() "
            "== \"Attempt:4\"",
            f"assert {P}.dirty_resync_decision(false, "
            "scope.clone(), 4, false, false, false).code() "
            "== \"NoResync\"",
            f"assert {P}.dirty_resync_settlement("
            "scope.clone(), 4, false, false).code() "
            "== \"RetainQuietly:4\"",
            f"assert {P}.dirty_resync_settlement("
            "scope.clone(), 3, true, false).code() "
            "== \"RetainQuietly:3\"",
            f"assert {P}.dirty_resync_settlement("
            "scope, 3, false, false).code() == \"Report:3\"",
        ]
    if case == 18:
        node = ib([child("dirty",
                         [("type", "account_sync")])])
        return [
            f"let sink = {P}.stanza_event_sink_memory()",
            "defer std.sync.Shared.release_mutex(move sink)",
            f"let host = {P}.ib_host_memory()",
            "defer std.sync.Shared.release_mutex(move host)",
            f"provide {{ {P}.StanzaEventSink.Memory"
            f"(sink.share()), {P}.IbHost.Memory"
            "(host.share()) } {",
            f"    let outcome = {P}.stanza_dispatch({node}, "
            f"{P}.stanza_dispatch_inputs_default())",
            "    assert outcome.handled && !outcome.nack",
            f"    assert outcome.handler == Option.Some("
            f"{P}.HandlerKind.InfoBanner)",
            "    assert outcome.summary.starts_with"
            "(\"Ib:DirtyState:\")",
            "    match outcome.ib.clone() {",
            f"        Option.Some(found) => "
            f"{P}.ib_apply_outcome(found),",
            "        Option.None => assert false,",
            "    }",
            "}",
            f"assert {P}.ib_host_summaries(host) == ["
            "\"DirtyState:account_sync@-\", "
            "\"SpawnDirtyBatch:wait=false:"
            "[account_sync@-]\"]",
            f"assert {P}.stanza_event_sink_calls(sink)"
            ".len() == 1",
        ]
    if case == 19:
        return [
            "provide { std.sys.Host, std.tasks.PoolTasks } {",
            "    let channel = std.sync.Channel.new<str>(2)",
            "    defer std.sync.Channel.release"
            "(move channel)",
            "    let outcome = scope {",
            "        all {",
            "            fx10ad_clean_peer(channel)?,",
            "            fx10ad_clean_client(channel)?,",
            "        }",
            "    }",
            "    assert outcome.0.contains("
            "\"xmlns=\\\"urn:xmpp:whatsapp:dirty\\\"\")",
            "    assert outcome.0.contains("
            "\"<clean type=\\\"groups\\\" "
            "timestamp=\\\"7\\\"/>\")",
            "    assert outcome.0.contains(\"clean-2\")",
            "    assert outcome.1 == "
            "\"accepted=true;empty=true;reused=true\"",
            "}",
        ]
    if case == 20:
        return [
            "provide { std.sys.Host, std.tasks.PoolTasks } {",
            "    let channel = std.sync.Channel.new<str>(2)",
            "    defer std.sync.Channel.release"
            "(move channel)",
            "    let outcome = scope {",
            "        all {",
            "            fx10ad_silent_peer(channel)?,",
            "            fx10ad_timeout_client(channel)?,",
            "        }",
            "    }",
            "    assert outcome.1 == \"Timeout\"",
            "    assert outcome.0.contains(\"clean-9\")",
            "}",
        ]
    raise AssertionError(case)


def gen_10ad(fx, check):
    kind, case = check["kind"], check["case"]
    if kind == "10ad.constants":
        c = fx["constants"]
        return [
            f"assert {P}.DIRTY_NAMESPACE "
            f"== {q(c['dirty_namespace'])}",
            f"assert {P}.IB_OFFLINE_FLUSH_DELAY_MS "
            f"== {c['offline_flush_delay_ms']}",
            f"assert {P}.IB_WARNED_TOS == {c['warned_tos']}",
            f"assert {P}.IB_WARNED_RECOVERY_NONCE "
            f"== {c['warned_recovery_nonce']}",
        ]
    if kind == "10ad.vocabulary":
        c = fx["vocabulary"][case]
        return [
            f"let kind = {P}.info_bulletin_type_parse"
            f"({q(c['tag'])})",
            f"assert kind.code() == {q(c['code'])}",
            f"assert {P}.info_bulletin_type_parse"
            "(kind.wire()) == kind",
        ]
    if kind == "10ad.dirty_type":
        c = fx["dirty_types"][case]
        return [
            f"let kind = {P}.dirty_type_from_wire"
            f"({q(c['wire'])})",
            f"assert kind.wire() == {q(c['wire'])}",
            f"assert kind.code() == {q(c['code'])}",
            f"assert kind.waits_for_offline() "
            f"== {b(c['waits'])}",
        ]
    if kind == "10ad.timestamp":
        c = fx["timestamps"][case]
        if "ok" in c:
            return [
                f"let bit = {P}.dirty_bit_from_raw("
                f"\"groups\", Option.Some({q(c['value'])}))?",
                f"assert bit.timestamp "
                f"== Option.Some({c['ok']})",
            ]
        return [
            "let refused = try {",
            f"    let _bit = {P}.dirty_bit_from_raw("
            f"\"groups\", Option.Some({q(c['value'])}))?",
            "    \"ok\"",
            "} catch {",
            "    e => e.message(),",
            "}",
            "assert refused == " + q(
                f"invalid timestamp '{c['value']}': "
                f"{c['error']}"),
        ]
    if kind == "10ad.count":
        c = fx["counts"][case]
        attrs = ([] if c["value"] is None
                 else [("count", c["value"])])
        node = ib([child("offline", attrs)])
        return [
            f"let outcome = {P}.handle_ib_stanza({node}, "
            f"{P}.ib_inputs_default())",
            "assert outcome.summary() == " + q(
                f"OfflineComplete:{c['count']};"
                "ScheduleDeviceSyncFlush:2000"),
        ]
    if kind == "10ad.scenario":
        return scenario(case)
    if kind == "invariant.10ad.collections":
        lines = [f"let names = {P}.dirty_resync_collections()",
                 f"assert names.len() == {len(fx['collections'])}"]
        for i, name in enumerate(fx["collections"]):
            lines.append(
                f"assert names[{i}].code() == {q(name)}")
        return lines
    if kind == "invariant.10ad.barrier":
        lines = []
        for row in fx["dirty_types"]:
            lines.append(
                f"assert {P}.dirty_type_from_wire"
                f"({q(row['wire'])}).waits_for_offline() "
                f"== {b(row['waits'])}")
        return lines
    raise AssertionError(kind)
