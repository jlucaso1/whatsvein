#!/usr/bin/env python3
"""Harness generation for parcel 10 slice 10n checks.

Imported by run_checks.py; kinds are prefixed `10n.`.
Fixture data is fixtures/orchestration_residues.json.
"""

from __future__ import annotations

P = "parcel10_core"


def esc(s: str) -> str:
    return (s.replace("\\", "\\\\").replace('"', '\\"')
             .replace("$", "\\$").replace("\n", "\\n")
             .replace("\t", "\\t").replace("\r", "\\r")
             .replace("…", "…"))


def q(s) -> str:
    return f'"{esc(str(s))}"'


def b(v) -> str:
    return "true" if v else "false"


def opt_str(v) -> str:
    return "Option.None" if v is None else f"Option.Some({q(v)})"


def opt_u64(v) -> str:
    return "Option.None" if v is None else f"Option.Some({v})"


def tag_lit(tag) -> str:
    if tag is None:
        return "Option.None"
    return f"Option.Some({P}.StanzaTag.{tag})"


def str_list(values) -> str:
    return "[" + ", ".join(q(v) for v in values) + "]"


def u64_list(values) -> str:
    return "[" + ", ".join(str(v) for v in values) + "]"


def bool_list(values) -> str:
    return "[" + ", ".join(b(v) for v in values) + "]"


def gen_10n(fx, check):
    kind, case = check["kind"], check["case"]
    if kind == "10n.constants":
        return [
            f"assert {P}.MESSAGE_LIVE_PERMITS == 64",
            f"assert {P}.MAX_CONSECUTIVE_DECRYPT_FAILURES == 5",
            f"assert {P}.IDLE_BUFFER_GAP_MS == 10000",
            f"assert {P}.MAX_ACK_BURST == 4",
            f"assert {P}.CRITICAL_SYNC_TIMEOUT_MS == 180000",
            f"assert {P}.KEY_SHARE_GRACE_MS == 10000",
            f"assert {P}.APP_STATE_KEY_REQUEST_DEDUP_MS == 86400000",
            f"assert {P}.APP_STATE_KEY_REQUEST_TIMEOUT_MS == 10000",
            f"assert {P}.APP_STATE_PATCH_SEND_ATTEMPTS == 5",
            f"assert {P}.app_state_reservation_wait_ms() == 450000",
            f"assert {P}.MAX_LOG_INDEX_PARTS == 8",
            f"assert {P}.MIGRATION_DEVICE_RANGE == 100",
            f"assert {P}.MAX_INLINE_BURST == 4",
            f"assert {P}.CHATSTATE_MAILBOX_CAPACITY == 256",
            f"assert {P}.CALLBACK_TIMEOUT_MS == 5000",
            f"assert {P}.CALLBACK_QUEUE_TARGET_CAPACITY == 64",
            f"assert {P}.HTTP_MAX_IDLE_CONNECTIONS == 3",
            f"assert {P}.HTTP_MAX_IDLE_PER_HOST == 2",
            f"assert {P}.HTTP_MAX_IDLE_AGE_MS == 15000",
            f"assert {P}.SQLITE_BUSY_TIMEOUT_MS == 30000",
            f"assert {P}.SQLITE_CACHE_SIZE_KIB == 512",
            f"assert {P}.http_pooled_supports_streaming()",
        ]
    if kind == "10n.tags":
        c = fx["tags"][case]
        if c["variant"] is None:
            return [f"assert {P}.stanza_tag_parse({q(c['wire'])}).is_none()"]
        return [
            f"assert {P}.StanzaTag.wire({P}.StanzaTag.{c['variant']}) == {q(c['wire'])}",
            f"assert {P}.stanza_tag_parse({q(c['wire'])}) == Option.Some({P}.StanzaTag.{c['variant']})",
        ]
    if kind == "10n.ping":
        c = fx["ping"][case]
        return [f"assert {P}.is_ping_request({opt_str(c['type'])}, {b(c['child'])}, {opt_str(c['xmlns'])}) == {c['want']}"]
    if kind == "10n.critical":
        c = fx["critical"][case]
        return [f"assert {P}.is_connection_critical({tag_lit(c['tag'])}, {b(c['ping'])}) == {c['want']}"]
    if kind == "10n.gates":
        c = fx["gates"][case]
        tag = tag_lit(c["tag"])
        sender = f"{P}.StanzaSender.{c['sender']}"
        return [
            f'let summary = "ack=${{{P}.should_ack_stanza({tag}, {sender}, {b(c["has_id"])}, {b(c["has_from"])})}}"',
            f'summary.push(";reaches=${{{P}.reaches_message_handler({tag}, {sender})}}")',
            f'summary.push(";cancels=${{{P}.dispatch_cancels_generic_ack({tag}, {sender})}}")',
            f'summary.push(";route=${{{P}.dispatch_route({tag}, {sender}, false)}}")',
            f'summary.push(";route_fb=${{{P}.dispatch_route({tag}, {sender}, true)}}")',
            f"assert summary == {q(c['want'])}",
        ]
    if kind == "10n.inline":
        c = fx["inline"][case]
        inputs = (
            f"{P}.InlineInputs {{ sender: {P}.StanzaSender.{c['sender']}, "
            f"queues_group: {b(c['queues'])}, "
            f"synchronous_ack: {b(c['sync_ack'])}, "
            f"raw_forwarding: {b(c['raw'])}, "
            f"receipt_handler: {b(c['receipt_handler'])}, "
            f"server_ack_handler: {b(c['ack_handler'])} }}")
        return [f"assert {P}.processes_inline({tag_lit(c['tag'])}, {inputs}) == {c['want']}"]
    if kind == "10n.claim":
        c = fx["claim"][case]
        return [f"assert {P}.claim_ack_settlement({b(c['deferred'])}, {b(c['modeled'])}, {b(c['has_id'])}, {b(c['has_from'])}) == {q(c['want'])}"]
    if kind == "10n.group_queues":
        c = fx["group_queues"][case]
        return [f"assert {P}.queues_group_notification({b(c['hook'])}, {tag_lit(c['tag'])}, {opt_str(c['type'])}, {b(c['has_from'])}) == {c['want']}"]
    if kind == "10n.streaks":
        c = fx["streaks"][case]
        lines = [f"let streak = {P}.decrypt_streak_new()",
                 'let trips = ""']
        for i, outcome in enumerate(c["outcomes"]):
            lines.append(
                f"let step{i} = {P}.decrypt_streak_apply(streak.clone(), {P}.DecryptOutcome.{outcome})")
            lines.append(f"streak = step{i}.0.clone()")
            lines.append(
                f'trips.push("${{step{i}.1}}")' if i == 0 else
                f'trips.push(",${{step{i}.1}}")')
        lines.append(
            f'assert "failures=${{streak.consecutive_failures}};trips=${{trips}}" == {q(c["want"])}')
        return lines
    if kind == "10n.stream":
        c = fx["stream"][case]
        return [f"assert {P}.stream_error_summary({P}.stream_error_decision({q(c['code'])}, {q(c['conflict'])}, {b(c['xml'])}, {b(c['ack'])})) == {q(c['want'])}"]
    if kind == "10n.repair":
        c = fx["repair"][case]
        return [f"assert {P}.group_repair_time_left_ms({c['ack_at']}, {c['now']}, {c['minutes']}) == {c['want']}"]
    if kind == "10n.sets":
        c = fx["sets"][case]
        names = "[" + ", ".join(
            f"{P}.WAPatchName.{n}" for n in c["names"]) + "]"
        return [f"assert {P}.collection_set_summary({P}.collection_set_from({names})) == {q(c['want'])}"]
    if kind == "10n.iq":
        c = fx["iq"][case]
        return [f"assert {P}.global_iq_outcome({b(c['direct'])}, {opt_u64(c['code'])}, {opt_u64(c['backoff'])}) == {q(c['want'])}"]
    if kind == "10n.keys":
        c = fx["keys"][case]
        return [f"assert {P}.classify_key_request_failures({c['peers']}, {c['failures']}, {c['timed_out']}) == {q(c['want'])}"]
    if kind == "10n.peers":
        c = fx["peers"][case]
        return [
            f"let result = {P}.finalize_key_request_peers({u64_list(c['devices'])}, {c['current']}, {c['primary']})",
            "let summary = match result { Option.Some(devices) => "
            f"{P}.u64_list_join(devices, \",\"), Option.None => \"<none>\" }}",
            f"assert summary == {q(c['want'])}",
        ]
    if kind == "10n.prints":
        c = fx["prints"][case]
        return [
            f"let key: Vec<u8> = []",
            "for _ in 0..32 { key.push(" + str(c["key"]) + ") }",
            f"assert {P}.fingerprint_id(key, {q(c['id'])}) == {q(c['want'])}",
        ]
    if kind == "10n.shapes":
        c = fx["shapes"][case]
        return [
            f"let kinds: Vec<str> = []",
            f"for kind in {P}.index_log_shape({q(c['command'])}) "
            "{ kinds.push(kind.code()) }",
            f"assert {P}.str_list_join(kinds, \",\") == {q(c['want'])}",
        ]
    if kind == "10n.policy":
        c = fx["policy"][case]
        return [
            f"let policy = {P}.lid_pn_write_policy({P}.LearningSource.{c['source']}, {b(c['unseen'])}, {b(c['exact'])})",
            f'assert "write=${{policy.0}};usync=${{policy.1}};stale=${{{P}.lid_pn_is_stale_source({P}.LearningSource.{c["source"]})}}" == {q(c["want"])}',
        ]
    if kind == "10n.records":
        c = fx["records"][case]
        return [
            f"let decision = {P}.lid_pn_record_decide({P}.LearningSource.{c['source']}, {b(c['skip'])}, {opt_str(c['current'])}, {opt_str(c['reverse'])}, \"111\", \"222\", {P}.PersistedPairState.{c['persisted']}, {b(c['pending'])}, {b(c['has_entry'])}, 50)",
            f'assert "outcome=${{decision.outcome}};work=${{decision.work.code()}};created=${{decision.created_at}};pending=${{decision.migration_pending}}" == {q(c["want"])}',
        ]
    if kind == "10n.dedup":
        c = fx["dedup"][case]
        mappings = "[" + ", ".join(
            f"({q(lid)}, {q(phone)})"
            for lid, phone in c["mappings"]) + "]"
        return [
            f"let parts: Vec<str> = []",
            f"for pair in {P}.lid_pn_batch_dedup({mappings}) "
            '{ parts.push("${pair.0}:${pair.1}") }',
            f"assert {P}.str_list_join(parts, \",\") == {q(c['want'])}",
        ]
    if kind == "10n.pairs":
        c = fx["pairs"][case]
        return [f"assert {P}.mapping_pair_is_current({opt_str(c['forward'])}, {opt_str(c['reverse'])}, \"222\", \"111\", {b(c['durable'])}) == {c['want']}"]
    if kind == "10n.payloads":
        c = fx["payloads"][case]
        return [f"assert {P}.check_plain_payload({u64_list(c['data'])}) == {q(c['want'])}"]
    if kind == "10n.bursts":
        c = fx["bursts"][case]
        return [f"assert {P}.str_list_join({P}.burst_results({c['frames']}, {opt_u64(c['fail_at'])}, {bool_list(c['send_ok'])}), \",\") == {q(c['want'])}"]
    if kind == "10n.edits":
        c = fx["edits"][case]
        args = ", ".join(b(v) for v in c["args"])
        return [f"assert {P}.edit_route_decision({args}) == {q(c['want'])}"]
    if kind == "10n.receipts":
        c = fx["receipts"][case]
        state = c["state"]
        return [
            f'assert "active=${{{P}.receipts_are_active({state})}};mark_active=${{{P}.receipts_mark_active_on_presence({state})}};mark_inactive=${{{P}.receipts_mark_inactive_on_presence({state})}}" == {q(c["want"])}']
    if kind == "10n.scopes":
        c = fx["scopes"][case]
        op = {"ready": "connection_scope_mark_ready",
              "cancel": "connection_scope_cancel",
              "close": "connection_scope_close"}[c["op"]]
        return [
            f"let scope = {P}.connection_scope_new(1)",
            f"scope.state = {P}.ConnectionScopeState.{c['state']}",
            f"let result = {P}.{op}(scope)",
            f'assert "${{result.0.state.code()}}:${{result.1}}" == {q(c["want"])}',
        ]
    if kind == "10n.cbqueues":
        c = fx["cbqueues"][case]
        pending = "[" + ", ".join(
            f"{P}.LifecycleCallbackKind.{k}"
            for k in c["pending"]) + "]"
        return [
            f"let queue = {P}.callback_queue_new()",
            f"queue.pending = {pending}",
            f"queue.overflowed = {b(c['overflowed'])}",
            f"let result = {P}.callback_queue_push(queue, {P}.LifecycleCallbackKind.{c['callback']})",
            "let ready: u64 = 0",
            "let closed: u64 = 0",
            "for callback in result.0.pending { "
            "if callback == " + P + ".LifecycleCallbackKind.Ready "
            "{ ready = ready + 1 } else { closed = closed + 1 } }",
            f'assert "len=${{result.0.pending.len()}};ready=${{ready}};closed=${{closed}};overflowed=${{result.0.overflowed}};dropped=${{result.1}}" == {q(c["want"])}',
        ]
    if kind == "10n.finishes":
        c = fx["finishes"][case]
        pending = "[" + ", ".join(
            f"{P}.LifecycleCallbackKind.{k}"
            for k in c["pending"]) + "]"
        return [
            f"let queue = {P}.callback_queue_new()",
            f"queue.pending = {pending}",
            f"queue.shutdown = {P}.QueueShutdown.{c['shutdown']}",
            f"queue.drain_scheduled = {b(c['drain'])}",
            f"queue.overflowed = {b(c['overflowed'])}",
            f"let result = {P}.callback_queue_finish(queue, {b(c['no_open'])})",
            "let kinds: Vec<str> = []",
            "for callback in result.0.pending { kinds.push(callback.code()) }",
            f'assert "pending=${{{P}.str_list_join(kinds, ",")}};shutdown=${{result.0.shutdown.code()}};drain=${{result.0.drain_scheduled}};dropped=${{result.2}};spawn=${{result.1}}" == {q(c["want"])}',
        ]
    if kind == "10n.tokens":
        c = fx["tokens"][case]
        return [f"assert {P}.http_connection_close_token({str_list(c['values'])}) == {c['want']}"]
    if kind == "10n.reports":
        c = fx["reports"][case]
        return [f"assert {P}.http_pool_report_summary({P}.http_pool_report({b(c['default_agent'])}, {b(c['requested'])})) == {q(c['want'])}"]
    if kind == "10n.checkins":
        c = fx["checkins"][case]
        idle = "[" + ", ".join(
            f"{P}.HttpPoolEntry {{ host: {q(h)}, idle_since_ms: {t} }}"
            for h, t in c["idle"]) + "]"
        return [
            f"let pool = {P}.http_pool_new()",
            f"pool.idle = {idle}",
            f"let result = {P}.http_pool_checkin(pool, {q(c['host'])}, {c['now']}, {b(c['close'])}, {b(c['truncated'])})",
            "let parts: Vec<str> = []",
            "for entry in result.0.idle { parts.push(\"${entry.host}@${entry.idle_since_ms}\") }",
            f'assert "${{result.1}};idle=${{{P}.str_list_join(parts, ",")}}" == {q(c["want"])}',
        ]
    if kind == "10n.checkouts":
        c = fx["checkouts"][case]
        idle = "[" + ", ".join(
            f"{P}.HttpPoolEntry {{ host: {q(h)}, idle_since_ms: {t} }}"
            for h, t in c["idle"]) + "]"
        return [
            f"let pool = {P}.http_pool_new()",
            f"pool.idle = {idle}",
            f"let result = {P}.http_pool_checkout(pool, {q(c['host'])}, {c['now']})",
            "let parts: Vec<str> = []",
            "for entry in result.0.idle { parts.push(\"${entry.host}@${entry.idle_since_ms}\") }",
            f'assert "reused=${{result.1}};idle=${{{P}.str_list_join(parts, ",")}}" == {q(c["want"])}',
        ]
    if kind == "10n.reads":
        c = fx["reads"][case]
        return [
            f"let reader = {P}.http_stream_reader_new(200, {c['cap']})",
            f"reader.delivered = {c['delivered']}",
            f"reader.finished = {b(c['finished'])}",
            f"let result = {P}.http_stream_read(reader, {c['available']}, {c['want_bytes']})",
            f'assert "delivered=${{result.0.delivered}};take=${{result.1}};truncated=${{result.0.truncated_at_cap}};finished=${{result.0.finished}}" == {q(c["want"])}',
        ]
    if kind == "10n.plans":
        c = fx["plans"][case]
        return [f"assert {P}.u64_list_join({P}.http_stream_chunk_plan({c['body']}, {c['chunk']}, {c['cap']}), \",\") == {q(c['want'])}"]
    if kind == "10n.lid_store_effect":
        return [
            f"let cell = {P}.lid_pn_store_memory([], false)",
            "defer std.sync.Shared.release_mutex(move cell)",
            f"provide {{ {P}.LidPnStore.Memory(cell.share()) }} {{",
            f"    let loaded = {P}.lid_pn_store_roundtrip(["
            f"{P}.lid_pn_entry_with_timestamp(\"111\", \"222\", 5, "
            f"{P}.LearningSource.Usync)])?",
            "    assert loaded.len() == 1",
            "}",
            f"assert {P}.lid_pn_store_calls(cell) == [\"persist:1\", \"load_all\"]",
        ]
    if kind == "10n.send_effect":
        return [
            f"let cell = {P}.stanza_send_memory(false)",
            "defer std.sync.Shared.release_mutex(move cell)",
            f"provide {{ {P}.StanzaSend.Memory(cell.share()) }} {{",
            f"    {P}.stanza_send_node(\"message\", \"m1\")?",
            "}",
            f"assert {P}.stanza_send_calls(cell) == [\"node:message:m1\"]",
        ]
    if kind == "10n.lifecycle_effect":
        return [
            f"let cell = {P}.client_lifecycle_memory(false)",
            "defer std.sync.Shared.release_mutex(move cell)",
            f"provide {{ {P}.ClientLifecycle.Memory(cell.share()) }} {{",
            f"    {P}.client_lifecycle_scope_run(2)?",
            "}",
            f"assert {P}.client_lifecycle_calls(cell) == [\"ready:2\", \"closed:2\"]",
        ]
    if kind == "10n.stream_effect":
        return [
            f"let cell = {P}.http_stream_memory(["
            f"{P}.http_response_new(200, [1, 2, 3, 4, 5])], 4)",
            "defer std.sync.Shared.release_mutex(move cell)",
            f"provide {{ {P}.HttpStream.Memory(cell.share()) }} {{",
            f"    let chunks = {P}.http_stream_download("
            f"{P}.http_request_get(\"https://cdn.example/x\"), 3)?",
            "    assert chunks == [[1, 2, 3], [4]]",
            "}",
        ]
    if kind == "10n.sqlite_live":
        return [
            "provide { std.sys.Host } {",
            "    let dir = std.r#test.TempDir.with_prefix(\"p10n\")?",
            "    defer std.r#test.TempDir.close_quiet(move dir)",
            "    let path = \"${dir.path()}/store.db\"",
            f"    let config = {P}.sqlite_config_default(path.clone())",
            f"    let loaded = {P}.sqlite_backend_roundtrip("
            "config.clone(), \"sessions\", "
            "[(\"a\", [1, 2]), (\"b\", [3]), (\"a\", [9])], "
            "[\"b\", \"x\", \"a\"])?",
            "    assert loaded == [(\"b\", [3]), (\"a\", [9])]",
            f"    provide {{ {P}.BackendIo.Sqlite(config.clone()) }} {{",
            f"        {P}.BackendIo.put_batch(\"identities\", [(\"id1\", [7, 8])])?",
            f"        let rows = {P}.BackendIo.get_batch(\"identities\", [\"id1\", \"missing\"])?",
            "        assert rows == [(\"id1\", [7, 8])]",
            f"        {P}.BackendIo.delete_batch(\"identities\", [\"id1\"])?",
            f"        let gone = {P}.BackendIo.get_batch(\"identities\", [\"id1\"])?",
            "        assert gone.is_empty()",
            "    }",
            "}",
        ]
    if kind == "invariant.10n.pool_caps":
        return [
            f"let pool = {P}.http_pool_new()",
            "for i in 0..10 {",
            f"    pool = {P}.http_pool_checkin(pool.clone(), \"h${{i}}\", 0, false, false).0",
            "    assert pool.idle.len() <= 3",
            "}",
            "for i in 0..10 {",
            f"    pool = {P}.http_pool_checkin(pool.clone(), \"same\", 0, false, false).0",
            "}",
            "let same: u64 = 0",
            "for entry in pool.idle { if entry.host == \"same\" { same = same + 1 } }",
            "assert same <= 2",
        ]
    if kind == "invariant.10n.queue_lossless_close":
        return [
            f"let queue = {P}.callback_queue_new()",
            "for _ in 0..100 {",
            f"    queue = {P}.callback_queue_push(queue.clone(), {P}.LifecycleCallbackKind.Closed).0",
            "}",
            "let closed: u64 = 0",
            "for callback in queue.pending {",
            f"    if callback == {P}.LifecycleCallbackKind.Closed {{ closed = closed + 1 }}",
            "}",
            "assert closed == 100",
        ]
    if kind == "invariant.10n.collection_algebra":
        return [
            f"let a = {P}.collection_set_from([{P}.WAPatchName.Regular, {P}.WAPatchName.CriticalBlock])",
            f"let b = {P}.collection_set_from([{P}.WAPatchName.Regular, {P}.WAPatchName.RegularLow])",
            f"assert {P}.collection_set_union(a.clone(), b.clone()).bits == 21",
            f"assert {P}.collection_set_intersection(a.clone(), b.clone()).bits == 4",
            f"assert {P}.collection_set_is_subset({P}.collection_set_intersection(a.clone(), b.clone()), a.clone())",
            f"assert {P}.collection_set_difference(a.clone(), b.clone()).bits == 1",
        ]
    raise KeyError(kind)
