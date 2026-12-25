#!/usr/bin/env python3
"""Harness generation for parcel 10 slice 10m checks.

Imported by run_checks.py; kinds are prefixed `10m.`. Fixture
data is fixtures/registry_journal_backend.json.
"""

from __future__ import annotations

P = "parcel10_core"


def esc(s: str) -> str:
    return (s.replace("\\", "\\\\").replace('"', '\\"')
             .replace("$", "\\$").replace("\n", "\\n")
             .replace("\t", "\\t").replace("\r", "\\r"))


def q(s) -> str:
    return f'"{esc(str(s))}"'


def b(v) -> str:
    return "true" if v else "false"


def u64_list(values) -> str:
    if not values:
        return "[]"
    return "[" + ", ".join(str(v) for v in values) + "]"


def str_list(values) -> str:
    if not values:
        return "[]"
    return "[" + ", ".join(q(v) for v in values) + "]"


def opt_u64(v) -> str:
    return "Option.None" if v is None else f"Option.Some({v})"


def opt_str(v) -> str:
    return "Option.None" if v is None else f"Option.Some({q(v)})"


def member_lit(values) -> str:
    return f"{P}.member_index_from_fingerprints({u64_list(values)})"


def record_lit(user, count) -> str:
    devices = ", ".join(
        f"{P}.device_info_new({i}, Option.None)" for i in range(count))
    return (f"{P}.DeviceListRecord {{ user: {q(user)}, "
            f"devices: [{devices}], timestamp: 1, "
            f"phash: Option.None, raw_id: Option.None }}")


def topology_lines(ops, capacity=4096, var="topo"):
    lines = [f"let {var} = {P}.device_topology_with_capacity({capacity})"]
    for op in ops:
        if op[0] == "global":
            lines.append(
                f"{var} = {P}.device_topology_record_global({var})")
        else:
            touch = "Forget" if op[0] == "forget" else "Data"
            lines.append(
                f"{var} = {P}.device_topology_record({var}, "
                f"{member_lit(op[1])}, {P}.TopologyTouch.{touch})")
    return lines


def gen_10m(fx, check):
    kind, case = check["kind"], check["case"]
    if kind == "10m.constants":
        return [
            f"assert {P}.TOPOLOGY_LOG_CAPACITY == 4096",
            f"assert {P}.MEMBER_FILTER_MIN == 64",
            f"assert {P}.IDENTITY_JOURNAL_CAPACITY == 1024",
            f"assert {P}.IDENTITY_PRIMARY_CHANGE == 9223372036854775808",
            f"assert {P}.backend_flush_order() == "
            f'["Sessions", "Identities", "SenderKeys", '
            f'"PrekeyRetirement"]',
            f"assert {P}.memo_store_admitted(true)",
            f"assert !{P}.memo_store_admitted(false)",
        ]
    if kind == "10m.member":
        c = fx["member"][case]
        return [
            f"let index = {member_lit(c['input'])}",
            'let summary = "len=${' + P + '.member_index_len(index.clone())}"',
            f'summary.push(";contains=${{{P}.member_index_contains(index.clone(), {c["probe"]})}}")',
            f'summary.push(";intersects=${{{P}.member_index_intersects(index.clone(), {member_lit(c["other"])})}}")',
            f'summary.push(";heap=${{{P}.member_index_heap_bytes(index)}}")',
            f"assert summary == {q(c['want'])}",
        ]
    if kind == "10m.changed":
        c = fx["changed"][case]
        return [
            f"let changed = {P}.changed_members_new({member_lit(c['members'])})",
            'let summary = "large=${' + P + '.changed_members_is_large(changed.clone())}"',
            f'summary.push(";len=${{{P}.changed_members_len(changed.clone())}}")',
            f'summary.push(";intersects=${{{P}.changed_members_intersects(changed, {member_lit(c["probe"])})}}")',
            f"assert summary == {q(c['want'])}",
        ]
    if kind == "10m.topology":
        c = fx["topology"][case]
        lines = topology_lines(c["ops"], c["capacity"])
        lines.append(f"assert {P}.device_topology_summary(topo.clone()) == {q(c['want'])}")
        for (since, members), want in zip(c["queries"],
                                          c["query_wants"]):
            lines += [
                'let summary = "unchanged=${' + P +
                f".device_topology_unchanged_for(topo.clone(), {since}, {member_lit(members)})}}\"",
                f"let touched = {P}.device_topology_touched_since(topo.clone(), {since}, [{member_lit(members)}, {member_lit([999999])}])",
                'summary.push(";touched=")',
                'match touched { Option.Some(flags) => { for i in 0..flags.len() { if i != 0 { summary.push(",") }; summary.push("${flags[i]}") } }, Option.None => summary.push("<none>") }',
                f"let count = {P}.device_topology_touch_count_since(topo.clone(), {since}, {member_lit(members)})",
                'summary.push(";count=")',
                'match count { Option.Some(v) => summary.push("${v}"), Option.None => summary.push("<none>") }',
                f"assert summary == {q(want)}",
            ]
        return lines
    if kind == "10m.memo":
        c = fx["memo"][case]
        lines = topology_lines(c["ops"])
        if c["kind"] == "group":
            lines.append(
                f"let decision = {P}.group_memo_decide({b(c['enabled'])}, "
                f"{b(c['present'])}, {b(c['same'])}, {c['memo_gen']}, "
                f"topo, {member_lit(c['members'])})")
            lines.append(
                f'assert "${{{P}.GroupMemoOutcome.code(decision.outcome)}}:${{decision.stamp}}" == {q(c["want"])}')
        else:
            lines.append(
                f"let decision = {P}.dm_memo_decide({b(c['refresh'])}, "
                f"{b(c['enabled'])}, {b(c['present'])}, {b(c['same'])}, "
                f"{c['memo_gen']}, topo, {member_lit(c['members'])})")
            lines.append(
                f'assert "${{{P}.DmMemoOutcome.code(decision.outcome)}}:${{decision.stamp}}" == {q(c["want"])}')
        return lines
    if kind == "10m.registry":
        c = fx["registry"][case]
        lines = [f"let cache = {P}.registry_cache_new(false)",
                 "let confirmed: Vec<bool> = []"]
        for op in c["ops"]:
            if op[0] == "insert":
                lines += [
                    f"let outcome = {P}.registry_cache_try_insert(cache, {q(op[1])}, {record_lit(op[1], op[2])}, {member_lit(op[3])}, {b(op[4])})",
                    "cache = outcome.cache",
                    "confirmed.push(outcome.confirmed)",
                ]
            elif op[0] == "publish":
                lines += [
                    f"let outcome = {P}.registry_cache_insert_published(cache, {q(op[1])}, {record_lit(op[1], op[2])}, {member_lit(op[3])}, {b(op[4])}, {b(op[5])})",
                    "cache = outcome.cache",
                    "confirmed.push(outcome.confirmed)",
                ]
            elif op[0] == "invalidate":
                lines += [
                    f"let outcome = {P}.registry_cache_try_invalidate(cache, {q(op[1])}, {member_lit(op[2])}, {b(op[3])})",
                    "cache = outcome.cache",
                    "confirmed.push(outcome.confirmed)",
                ]
            elif op[0] == "evict":
                lines += [
                    f"let outcome = {P}.registry_cache_try_evict(cache, {q(op[1])}, {b(op[2])})",
                    "cache = outcome.cache",
                    "confirmed.push(outcome.confirmed)",
                ]
            elif op[0] == "promote":
                lines.append(
                    f"cache = {P}.registry_cache_promote(cache, {q(op[1])}, {record_lit(op[1], op[2])})")
            elif op[0] == "batch":
                records = ", ".join(
                    f"({q(k)}, {record_lit(k, n)})" for k, n in op[1])
                confirmed_lit = "[" + ", ".join(
                    b(v) for v in op[2]) + "]"
                lines += [
                    f"let outcome = {P}.registry_cache_try_insert_batch(cache, [{records}], {confirmed_lit})",
                    "cache = outcome.cache",
                    "confirmed.push(outcome.failed.is_empty())",
                ]
            elif op[0] == "invalidate_batch":
                lines.append(
                    f"cache = {P}.registry_cache_invalidate_batch(cache, {str_list(op[1])}, {member_lit(op[2])})")
            elif op[0] == "record_invalidation":
                lines.append(
                    f"cache = {P}.registry_cache_record_invalidation(cache, {member_lit(op[1])})")
            elif op[0] == "invalidate_published":
                lines += [
                    f"let outcome = {P}.registry_cache_invalidate_published(cache, {q(op[1])}, {member_lit(op[2])}, {b(op[3])})",
                    "cache = outcome.cache",
                    "confirmed.push(outcome.confirmed)",
                ]
        lines += [
            f"let summary = {P}.registry_cache_summary(cache)",
            'summary.push(";confirmed=")',
            'for i in 0..confirmed.len() { if i != 0 { summary.push(",") }; summary.push("${confirmed[i]}") }',
            f"assert summary == {q(c['want'])}",
        ]
        return lines
    if kind == "10m.durable":
        c = fx["durable"][case]
        answers = []
        for ans in c["answers"]:
            if ans[0] == "Row":
                answers.append(
                    f"{P}.DurableRowAnswer.Row({record_lit(ans[1], ans[2])})")
            elif ans[0] == "Absent":
                answers.append(f"{P}.DurableRowAnswer.Absent")
            else:
                answers.append(
                    f"{P}.DurableRowAnswer.Failed({q(ans[1])})")
        if c["kind"] == "Batch":
            kind_lit = f"{P}.RegistryReadKind.Batch"
        else:
            kind_lit = (f"{P}.RegistryReadKind.Single("
                        f"{b(c['include_empty'])}, {b(c['checked'])})")
        return [
            f"let outcome = {P}.durable_read_select([{', '.join(answers)}], {kind_lit}, {b(c['fill'])})",
            'let summary = "records="',
            'for i in 0..outcome.records.len() { if i != 0 { summary.push(",") }; summary.push(outcome.records[i].user.clone()) }',
            'summary.push(";promoted=")',
            'for i in 0..outcome.promoted.len() { if i != 0 { summary.push(",") }; summary.push(outcome.promoted[i].clone()) }',
            'summary.push(";error=")',
            'match outcome.error.clone() { Option.Some(v) => summary.push(v.clone()), Option.None => summary.push("<none>") }',
            'summary.push(";warnings=")',
            'for i in 0..outcome.warnings.len() { if i != 0 { summary.push(",") }; summary.push(outcome.warnings[i].clone()) }',
            f"assert summary == {q(c['want'])}",
        ]
    if kind == "10m.classification":
        c = fx["classification"][case]
        payloads = {
            "Io": 'StoreError.Io("x")',
            "Serialization": 'StoreError.Serialization("x")',
            "Validation": 'StoreError.Validation("x")',
            "InvalidMessageSecret": "StoreError.InvalidMessageSecret(3)",
            "Connection": 'StoreError.Connection("x")',
            "Database": 'StoreError.Database("x")',
            "RetriesExhausted": 'StoreError.RetriesExhausted("op", 2, "x")',
            "Migration": 'StoreError.Migration("x")',
            "InvalidConfig": 'StoreError.InvalidConfig("x")',
            "DeviceNotFound": "StoreError.DeviceNotFound(7)",
        }
        return [
            f"assert {P}.store_error_classification({P}.{payloads[c['variant']]}, {opt_str(c['io_kind'])}) == {q(c['want'])}",
        ]
    if kind == "10m.has_device":
        c = fx["has_device"][case]
        record = ("Option.None" if c["count"] is None else
                  f"Option.Some({record_lit('100', c['count'])})")
        return [
            f'assert "${{{P}.registry_has_device({record}, {c["device"]})}}" == {q(c["want"])}',
        ]
    if kind == "10m.journal":
        c = fx["journal"][case]
        lines = [
            f"let journal = {P}.identity_journal_with_capacity({c['capacity']})",
            "let accepted: Vec<bool> = []",
        ]
        guard_count = 0
        for op in c["ops"]:
            if op[0] == "change":
                lines += [
                    f"let opened = {P}.identity_journal_changing(journal, {u64_list(op[1])}, {b(op[2])})",
                    "journal = opened.0",
                    f"let guard{guard_count} = opened.1",
                ]
                guard_count += 1
            elif op[0] == "drop":
                lines.append(
                    f"journal = {P}.identity_journal_drop_guard(journal, guard{op[1]})")
            elif op[0] == "checked":
                lines += [
                    f"let checked = {P}.identity_journal_checked_primary_change(journal, {opt_u64(op[1])}, {u64_list(op[2])}, {u64_list(op[3])})",
                    "journal = checked.journal",
                    "accepted.push(checked.accepted)",
                    f"let guard{guard_count} = match checked.guard {{ Option.Some(g) => g, Option.None => {P}.IdentityChangeGuard {{ primary_generation: Option.None }} }}",
                ]
                guard_count += 1
        lines += [
            f"let summary = {P}.identity_journal_summary(journal.clone())",
            'summary.push(";snap=")',
            f'match {P}.identity_journal_snapshot(journal.clone()) {{ Option.Some(v) => summary.push("${{v}}"), Option.None => summary.push("<none>") }}',
            'summary.push(";psnap=")',
            f'match {P}.identity_journal_primary_snapshot(journal.clone()) {{ Option.Some(v) => summary.push("${{v}}"), Option.None => summary.push("<none>") }}',
            f'summary.push(";pfloor=${{{P}.identity_journal_primary_floor_value(journal.clone())}}")',
            'summary.push(";accepted=")',
            'for i in 0..accepted.len() { if i != 0 { summary.push(",") }; summary.push("${accepted[i]}") }',
            'summary.push(";queries=")',
        ]
        for i, (since, fps, primary) in enumerate(c["queries"]):
            if i:
                lines.append('summary.push(",")')
            lines.append(
                f'summary.push("${{{P}.identity_journal_unchanged(journal.clone(), {opt_u64(since)}, {u64_list(fps)}, {b(primary)})}}")')
        lines.append(f"assert summary == {q(c['want'])}")
        return lines
    if kind == "10m.fingerprint":
        c = fx["fingerprints"][case]
        return [f"assert {P}.continuity_fingerprint({c['input']}) == {c['want']}"]
    if kind == "10m.bootstrap":
        c = fx["bootstrap"][case]
        return [
            f"let opened = {P}.identity_journal_changing({P}.identity_journal_new(), [10], true)",
            f"let journal = {P}.identity_journal_drop_guard(opened.0, opened.1)",
            f"let write = {P}.BootstrapIdentityEpoch {{ address: {c['address']}, alias: {opt_u64(c['alias'])}, epoch: {opt_u64(c['epoch'])} }}",
            f'assert "${{{P}.bootstrap_identity_epoch_unchanged(journal, write)}}" == {q(c["want"])}',
        ]
    if kind == "10m.backend":
        return gen_backend(fx["backend"][case])
    if kind == "10m.chaos":
        c = fx["chaos"][case]
        return [
            f"let action = {P}.chaos_action_for_draw({c['draw']}, {b(c['newest'])})",
            'let summary = ' + P + '.ChaosAction.code(action.clone())',
            'match action { ' + P + '.ChaosAction.DmSend(f) => summary.push(":${f}"), '
            + P + '.ChaosAction.GroupSend(f) => summary.push(":${f}"), '
            + P + '.ChaosAction.DeliverGroup(n) => summary.push(":${n}"), _ => {} }',
            f"assert summary == {q(c['want'])}",
        ]
    if kind == "10m.chaos_failure":
        c = fx["failures"][case]
        return [
            f"assert {P}.FlushFailureKind.code({P}.chaos_failure_for_pending_gate({P}.FlushFailureKind.{c['preferred']}, {b(c['session'])}, {b(c['sender'])})) == {q(c['want'])}",
            f"assert {P}.FlushFailureKind.code({P}.chaos_fail_pending_flush_choice({b(c['session'])}, {b(c['sender'])})) == {q('Session' if c['session'] else ('SenderKey' if c['sender'] else 'None'))}",
        ]
    if kind == "10m.splitmix":
        c = fx["splitmix"][case]
        return [
            f"let step = {P}.chaos_splitmix_next({c['seed']})",
            f'assert "${{step.0}}:${{step.1}}" == {q(c["want"])}',
        ]
    if kind == "10m.registry_effect":
        return [
            f"let cell = {P}.registry_store_memory([{record_lit('200', 1)}, {record_lit('300', 0)}], Option.None)",
            "defer std.sync.Shared.release_mutex(move cell)",
            f"provide {{ {P}.RegistryStore.Memory(cell.share()) }} {{",
            f"    let result = {P}.registry_read_rows_run({P}.registry_cache_new(false), [\"300\", \"200\"], {P}.RegistryReadKind.Single(false, true))?",
            "    assert result.1.len() == 1",
            f'    assert {P}.registry_cache_get(result.0, "200").is_some()',
            "}",
            f'assert {P}.registry_store_calls(cell) == ["get:300", "get:200"]',
        ]
    if kind == "10m.backend_effect":
        return [
            f"let cell = {P}.backend_io_memory({P}.backend_state_new(), {P}.BackendBatchMode.Transactional, Option.Some(1))",
            "defer std.sync.Shared.release_mutex(move cell)",
            f"provide {{ {P}.BackendIo.Memory(cell.share()) }} {{",
            f'    let outcome = try {{ let _rows = {P}.backend_io_roundtrip("sessions", [("a", [1]), ("b", [2])], ["a"])?; "ok" }} catch {{ e => {P}.StoreError.code(e) }}',
            '    assert outcome == "Database"',
            "}",
            f"assert {P}.backend_io_state(cell).sessions.is_empty()",
            f'assert {P}.backend_io_calls(cell) == ["put:sessions:2"]',
        ]
    if kind == "invariant.10m.topology_restamp":
        return topology_lines([["data", [1]], ["forget", [2]]]) + [
            f"assert {P}.device_topology_unchanged_for(topo.clone(), 0, {member_lit([3])})",
            f"assert !{P}.device_topology_unchanged_for(topo.clone(), 0, {member_lit([2])})",
            f"let decision = {P}.group_memo_decide(true, true, true, 0, topo, {member_lit([3])})",
            f'assert {P}.GroupMemoOutcome.code(decision.outcome) == "Restamp"',
            "assert decision.stamp == 2",
        ]
    if kind == "invariant.10m.journal_replay":
        return [
            f"let opened = {P}.identity_journal_changing({P}.identity_journal_new(), [10], true)",
            f"let journal = {P}.identity_journal_drop_guard(opened.0, opened.1)",
            f"assert !{P}.identity_journal_unchanged_primary_for(journal.clone(), Option.Some(0), [10])",
            f"assert {P}.identity_journal_unchanged_primary_for(journal.clone(), Option.Some(1), [10])",
            f"assert {P}.identity_journal_snapshot({P}.identity_journal_unavailable()).is_none()",
        ]
    if kind == "invariant.10m.backend_roundtrip":
        return [
            f"let outcome = {P}.backend_put_batch({P}.backend_state_new(), \"sessions\", [(\"a\", [1]), (\"b\", [2])], {P}.BackendBatchMode.DefaultLoop, Option.None)",
            f"assert {P}.backend_get_batch(outcome.state.clone(), \"sessions\", [\"b\", \"x\", \"a\"]).len() == 2",
            f"assert {P}.GateRelease.code({P}.backend_gate_release(false)) == \"Held\"",
            f"assert {P}.backend_flush_phase_admitted(2, [true, true, false])",
            f"assert !{P}.backend_flush_phase_admitted(2, [true, false, true])",
        ]
    raise AssertionError(f"unknown 10m check kind {kind}")


def bytes_lit(hexs):
    data = bytes.fromhex(hexs) if hexs else b""
    return "[" + ", ".join(str(x) for x in data) + "]"


def update_lit(update):
    if update == "Preserve":
        return f"{P}.DeviceAccountTypeUpdate.Preserve"
    if update == "Clear":
        return f"{P}.DeviceAccountTypeUpdate.Clear"
    kind = update.split(":", 1)[1]
    return f"{P}.DeviceAccountTypeUpdate.Store({P}.AdvEncryptionType.{kind})"


def gen_backend(c):
    lines = [
        f"let state = {P}.backend_state_new()",
        f"state.supports_account_types = {b(c['supports_types'])}",
        "let results: Vec<str> = []",
    ]
    for op in c["ops"]:
        if op[0] == "put":
            items = ", ".join(
                f"({q(k)}, {bytes_lit(v)})" for k, v in op[2])
            lines += [
                f"let outcome = {P}.backend_put_batch(state, {q(op[1])}, [{items}], {P}.BackendBatchMode.{op[3]}, {opt_u64(op[4])})",
                "state = outcome.state",
                'let text = "applied=${outcome.applied};error="',
                'match outcome.error.clone() { Option.Some(v) => text.push(v.clone()), Option.None => text.push("<none>") }',
                "results.push(text)",
            ]
        elif op[0] == "delete":
            lines += [
                f"let outcome = {P}.backend_delete_batch(state, {q(op[1])}, {str_list(op[2])}, {P}.BackendBatchMode.{op[3]}, {opt_u64(op[4])})",
                "state = outcome.state",
                'let text = "applied=${outcome.applied};error="',
                'match outcome.error.clone() { Option.Some(v) => text.push(v.clone()), Option.None => text.push("<none>") }',
                "results.push(text)",
            ]
        elif op[0] == "get":
            lines += [
                f"let rows = {P}.backend_get_batch(state.clone(), {q(op[1])}, {str_list(op[2])})",
                'let text = ""',
                'for i in 0..rows.len() { if i != 0 { text.push(",") }; text.push(rows[i].0.clone()); text.push(":"); text.push(fx_vec_hex(rows[i].1.clone())) }',
                'if text.is_empty() { text = "<empty>" }',
                "results.push(text)",
            ]
        elif op[0] == "aligned":
            lines += [
                f"let rows = {P}.backend_get_batch_aligned(state.clone(), {q(op[1])}, {str_list(op[2])})",
                'let text = ""',
                'for i in 0..rows.len() { if i != 0 { text.push(",") }; match rows[i].clone() { Option.Some(v) => text.push(fx_vec_hex(v)), Option.None => text.push("<none>") } }',
                "results.push(text)",
            ]
        elif op[0] == "prekeys":
            items = ", ".join(
                f"({k}, {bytes_lit(v)})" for k, v in op[1])
            lines += [
                f"let outcome = {P}.backend_store_prekeys_batch(state, [{items}], {b(op[2])}, {P}.BackendBatchMode.{op[3]}, {opt_u64(op[4])})",
                "state = outcome.state",
                'let text = "applied=${outcome.applied};error="',
                'match outcome.error.clone() { Option.Some(v) => text.push(v.clone()), Option.None => text.push("<none>") }',
                "results.push(text)",
            ]
        elif op[0] == "mark":
            lines += [
                f"state = {P}.backend_mark_prekeys_uploaded(state, {u64_list(op[1])})",
                'results.push("marked")',
            ]
        elif op[0] == "remove_prekeys":
            lines += [
                f"state = {P}.backend_remove_prekeys_batch(state, {u64_list(op[1])})",
                'results.push("removed")',
            ]
        elif op[0] == "devices":
            records = ", ".join(
                record_lit(user, count) for user, count in op[1])
            updates = ", ".join(update_lit(u) for u in op[2])
            lines += [
                f"let outcome = {P}.backend_update_device_lists_typed(state, [{records}], [{updates}], {P}.BackendBatchMode.{op[3]}, {opt_u64(op[4])})",
                "state = outcome.state",
                'let text = "applied=${outcome.applied};error="',
                'match outcome.error.clone() { Option.Some(v) => text.push(v.clone()), Option.None => text.push("<none>") }',
                "results.push(text)",
            ]
        elif op[0] == "delete_devices":
            lines += [
                f"state = {P}.backend_delete_devices(state, {q(op[1])})",
                'results.push("deleted")',
            ]
        elif op[0] == "account_type":
            lines += [
                f"let kind = {P}.backend_get_account_type(state.clone(), {q(op[1])})",
                'let text = match kind { Option.Some(' + P + '.AdvEncryptionType.E2ee) => "E2ee", Option.Some(' + P + '.AdvEncryptionType.Hosted) => "Hosted", Option.Some(' + P + '.AdvEncryptionType.NonE2ee) => "NonE2ee", Option.None => "<none>" }',
                "results.push(text)",
            ]
    lines += [
        f"let summary = {P}.backend_state_summary(state)",
        'summary.push(";results=")',
        'for i in 0..results.len() { if i != 0 { summary.push("|") }; summary.push(results[i].clone()) }',
        f"assert summary == {q(c['want'])}",
    ]
    return lines
