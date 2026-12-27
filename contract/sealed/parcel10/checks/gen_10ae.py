#!/usr/bin/env python3
"""Harness generation for parcel 10 slice 10ae checks.

Imported by run_checks.py; kinds are prefixed `10ae.`.
Fixture data is fixtures/sqlite_lease_retry.json.
"""

from __future__ import annotations

P = "parcel10_core"


def q(s) -> str:
    return '"' + str(s).replace("\\", "\\\\").replace(
        '"', '\\"').replace("$", "\\$") + '"'


def lease(case: int, fx) -> list[str]:
    if case == 0:
        return [
            f"let acquired = {P}.lease_acquire("
            f"{P}.lease_ledger_new(), 16)",
            "let ledger = acquired.0",
            "let lease = acquired.1",
            f"assert lease.debug() == {q(fx['lease_debug'])}",
            f"assert {P}.lease_live_charge(ledger.clone()) == 16",
            f"let cloned = {P}.lease_clone(ledger.clone(), lease.clone())",
            "assert cloned.1",
            "ledger = cloned.0",
            f"assert {P}.lease_clone_count(ledger.clone(), lease.clone()) == 2",
            f"assert {P}.lease_live_charge(ledger.clone()) == 16",
            f"let released = {P}.lease_release(ledger.clone(), lease.clone())",
            "assert !released.1",
            "ledger = released.0",
            f"assert {P}.lease_owner_alive(ledger.clone(), lease.clone())",
            f"let freed = {P}.lease_release(ledger.clone(), lease.clone())",
            "assert freed.1",
            "ledger = freed.0",
            f"assert !{P}.lease_owner_alive(ledger.clone(), lease.clone())",
            f"assert {P}.lease_live_charge(ledger.clone()) == 0",
            f"let unknown = {P}.lease_release(ledger.clone(), lease.clone())",
            "assert !unknown.1",
            f"let second = {P}.lease_acquire(ledger.clone(), 8)",
            "assert second.1.owner_id == 2",
            f"assert !{P}.pending_lease_same_owner(second.1, lease)",
        ]
    return [
        f"let lease = {P}.pending_lease_new(7, 4)",
        f"let payload = {P}.leased_pending_payload_new([1, 2], lease.clone())",
        "assert payload.bytes == [1, 2]",
        f"assert {P}.pending_revision_eq(payload.revision.clone(), "
        f"{P}.pending_revision_for_bytes([1, 2]))",
        f"assert {P}.leased_pending_payload_lease(payload.clone()).owner_id == 7",
        f"let record = {P}.leased_pending_record_new([3], lease.clone())",
        f"let taken = {P}.leased_pending_record_into_bytes(record)",
        "assert taken.0 == [3]",
        "assert taken.1.owner_id == 7",
        f"let replace = {P}.OwnedPendingMutation.Replace("
        "payload.clone(), payload.revision.clone())",
        f"assert replace.operation() == {q(fx['operations'][0])}",
        "assert replace.lease().owner_id == 7",
        f"let delete = {P}.OwnedPendingMutation.Delete(lease.clone())",
        f"assert delete.operation() == {q(fx['operations'][1])}",
        "assert delete.lease().charge_bytes == 4",
    ]


def retry(case: int, fx) -> list[str]:
    if case == 0:
        lines = []
        for kind, message, expected in fx["classification"]:
            lines.append(
                f"assert {P}.sqlite_retry_is_retriable("
                f"{P}.DieselErrorKind.{kind}, {q(message)})"
                f" == {str(expected).lower()}")
        return lines
    if case == 1:
        delays = "[" + ", ".join(str(d) for d in fx["delays"]) + "]"
        return [
            f"assert {P}.sqlite_retry_delay_table() == {delays}",
            f"assert {P}.sqlite_retry_total_backoff_ms() == {fx['total_backoff_ms']}",
            f"assert {P}.SQLITE_RETRY_MAX_RETRIES == {fx['max_retries']}",
            f"assert {P}.SQLITE_RETRY_MAX_ATTEMPTS == {fx['max_attempts']}",
            f"assert !{P}.sqlite_retry_warns(0)",
            f"assert {P}.sqlite_retry_warns(1)",
            f"assert {P}.sqlite_retry_warn_message("
            f"{q(fx['warn']['op'])}, {q(fx['warn']['message'])}, "
            f"{fx['warn']['attempt']}, {fx['warn']['delay']})"
            f" == {q(fx['warn']['rendered'])}",
            "for attempt in 0..5 {",
            f"    let delay = {P}.sqlite_retry_delay("
            f"{q('op')}, {P}.RetryQueryError.Diesel("
            f"{P}.DieselErrorKind.Unknown, "
            f"{q('database is busy')}), attempt)?",
            f"    assert delay == {P}.sqlite_retry_delay_table()[attempt]",
            "}",
        ]
    return [
        "let exhausted = try {",
        f"    let _ = {P}.sqlite_retry_delay("
        f"{q('bounded_retry')}, {P}.RetryQueryError.Diesel("
        f"{P}.DieselErrorKind.Unknown, "
        f"{q('database is busy, attempt 6')}), 5)?",
        '    ""',
        "} catch {",
        f"    e => \"${{{P}.StoreError.code(e)}}:${{{P}.StoreError.message(e)}}:${{{P}.store_error_detail(e)}}\"",
        "}",
        'assert exhausted.contains("RetriesExhausted")',
        f"assert exhausted.contains({q(fx['exhausted_message'])})",
        'assert exhausted.contains("attempt 6")',
        "let checkout = try {",
        f"    let _ = {P}.sqlite_retry_delay("
        f"{q('op')}, {P}.RetryQueryError.Checkout("
        f"{q('pool gone')}), 0)?",
        '    ""',
        "} catch {",
        f"    e => {P}.StoreError.code(e)",
        "}",
        'assert checkout == "Connection"',
        "let fatal = try {",
        f"    let _ = {P}.sqlite_retry_delay("
        f"{q('op')}, {P}.RetryQueryError.Diesel("
        f"{P}.DieselErrorKind.Unknown, {q('syntax error')}), 0)?",
        '    ""',
        "} catch {",
        f"    e => {P}.StoreError.code(e)",
        "}",
        'assert fatal == "Database"',
    ]


BUSY = (f"{P}.RetryAttemptOutcome.DieselError("
        f"{P}.DieselErrorKind.Unknown, \"database is busy\")")


def run(case: int, fx) -> list[str]:
    if case == 0:
        return [
            f"let busy = {BUSY}",
            f"let run = {P}.sqlite_retry_run("
            f"{q('send_only_retry')}, [busy.clone(), busy.clone(), "
            f"{P}.RetryAttemptOutcome.Success(\"42\")], "
            "true, Option.None, Option.None)",
            'assert run.outcome.code() == "Succeeded:42"',
            "assert run.attempts == 3",
            "assert run.delays == [10, 20]",
            "assert run.barrier_calls == 1",
            "assert run.committed",
            "assert !run.permit_held_at_end",
            'assert run.events.contains("barrier:await:permit-held")',
            f"assert run.events.contains({q(fx['warn_event'])})",
        ]
    if case == 1:
        return [
            f"let failed = {P}.sqlite_retry_run("
            f"{q('write_op')}, "
            f"[{P}.RetryAttemptOutcome.Success(\"v\")], true, "
            f"Option.Some({P}.StoreError.Io(\"disk gone\")), "
            "Option.None)",
            'assert failed.outcome.code() == "Failed:Database"',
            "assert failed.committed",
            "assert failed.barrier_calls == 1",
            f"let read = {P}.sqlite_retry_run("
            f"{q('read_op')}, "
            f"[{P}.RetryAttemptOutcome.Success(\"v\")], false, "
            f"Option.Some({P}.StoreError.Io(\"disk gone\")), "
            "Option.None)",
            'assert read.outcome.code() == "Succeeded:v"',
            "assert read.barrier_calls == 0",
            "assert !read.committed",
        ]
    if case == 2:
        return [
            f"let busy = {BUSY}",
            f"let exhausted = {P}.sqlite_retry_run("
            f"{q('bounded_retry')}, [busy.clone(), busy.clone(), "
            "busy.clone(), busy.clone(), busy.clone(), "
            "busy.clone()], true, Option.None, Option.None)",
            'assert exhausted.outcome.code() == "Failed:RetriesExhausted"',
            "assert exhausted.attempts == 6",
            "assert exhausted.delays == [10, 20, 40, 80, 160]",
            "assert exhausted.barrier_calls == 0",
            f"let syntax = {P}.sqlite_retry_run("
            f"{q('bounded_retry')}, "
            f"[{P}.RetryAttemptOutcome.DieselError("
            f"{P}.DieselErrorKind.Unknown, \"syntax error\")], "
            "true, Option.None, Option.None)",
            'assert syntax.outcome.code() == "Failed:Database"',
            "assert syntax.attempts == 1",
        ]
    if case == 3:
        return [
            f"let checkout = {P}.sqlite_retry_run("
            f"{q('op')}, [{P}.RetryAttemptOutcome.CheckoutError("
            '"pool gone")], true, Option.None, Option.None)',
            'assert checkout.outcome.code() == "Failed:Connection"',
            "assert checkout.attempts == 1",
            f"let join = {P}.sqlite_retry_run("
            f"{q('op')}, [{P}.RetryAttemptOutcome.JoinError("
            '"worker panicked")], true, Option.None, Option.None)',
            'assert join.outcome.code() == "Failed:Database"',
            "assert join.attempts == 1",
        ]
    if case == 4:
        return [
            f"let busy = {BUSY}",
            f"let cancelled = {P}.sqlite_retry_run("
            f"{q('cancelled_backoff')}, [busy.clone(), "
            f"{P}.RetryAttemptOutcome.Success(\"7\")], "
            "true, Option.None, Option.Some(0))",
            'assert cancelled.outcome.code() == "Cancelled"',
            "assert cancelled.attempts == 1",
            "assert cancelled.delays == [10]",
            "assert !cancelled.permit_held_at_end",
            'assert cancelled.events.contains("cancelled:during-backoff")',
            f"let successor = {P}.sqlite_retry_run("
            f"{q('successor')}, "
            f"[{P}.RetryAttemptOutcome.Success(\"7\")], "
            "true, Option.None, Option.None)",
            'assert successor.outcome.code() == "Succeeded:7"',
        ]
    return [
        f"let busy = {BUSY}",
        f"let lease = {P}.pending_lease_new(3, 16)",
        f"let mutation = {P}.OwnedPendingMutation.Delete(lease.clone())",
        f"let leased = {P}.sqlite_retry_run_leased("
        "mutation, [busy.clone(), "
        f"{P}.RetryAttemptOutcome.Success(\"done\")], "
        "true, Option.None, Option.None)",
        'assert leased.outcome.code() == "Succeeded:done"',
        'assert leased.events.contains("lease:retain:0:3")',
        'assert leased.events.contains("lease:retain:1:3")',
        'assert leased.events.contains("lease:release")',
    ]


def barrier(case: int, fx) -> list[str]:
    if case == 0:
        lines = []
        for site, awaits in fx["sites"]:
            lines.append(
                f"assert {P}.sqlite_barrier_awaits("
                f"{P}.BarrierSite.{site}, true)"
                f" == {str(awaits).lower()}")
            lines.append(
                f"assert !{P}.sqlite_barrier_awaits("
                f"{P}.BarrierSite.{site}, false)")
        return lines
    return [
        f"let config = {P}.sqlite_barrier_config_default()",
        f"assert {P}.sqlite_barrier_supports_insert_batch(config.clone())",
        f"let installed = {P}.sqlite_config_with_commit_barrier(config.clone())",
        "assert installed.hook_present",
        f"assert !{P}.sqlite_barrier_supports_insert_batch(installed.clone())",
        f"assert {P}.sqlite_barrier_share(installed.clone()).hook_present",
        f"assert {P}.sqlite_delete_batch_declined(true, 5)",
        f"assert {P}.sqlite_delete_batch_declined(false, 1)",
        f"assert !{P}.sqlite_delete_batch_declined(false, 2)",
        f"let wrapped = {P}.commit_barrier_error("
        f"{P}.StoreError.Io(\"disk gone\"))",
        f"assert {P}.StoreError.code(wrapped.clone()) == \"Database\"",
        f"assert {P}.commit_barrier_is_wrapped(wrapped.clone())",
        f"assert {P}.store_error_detail(wrapped.clone()).contains("
        f"{q(fx['barrier_message'])})",
        f"assert {P}.store_error_detail(wrapped).contains(\"disk gone\")",
        f"assert !{P}.commit_barrier_is_wrapped("
        f"{P}.StoreError.Database(\"database is locked\"))",
    ]


HEAD = [
    "provide { std.sys.Host } {",
    "    let dir = std.r#test.TempDir.with_prefix(\"p10ae\")?",
    "    defer std.r#test.TempDir.close_quiet(move dir)",
    "    let path = \"${dir.path()}/store.db\"",
    f"    let config = {P}.sqlite_config_default(path.clone())",
]


def live(case: int, fx) -> list[str]:
    lines = list(HEAD)
    if case == 0:
        lines += [
            f"    let cell = {P}.commit_barrier_memory("
            f"Option.Some({P}.StoreError.Io(\"backend gone\")))",
            "    defer std.sync.Shared.release_mutex(move cell)",
            f"    provide {{ {P}.CommitBarrier.Memory(cell.share()) }} {{",
            "        let refused = try {",
            f"            {P}.sqlite_write_pending_with_barrier("
            "config.clone(), \"chat@g.us\", \"200@lid\", "
            "\"m1\", [1, 2, 3], 100, true)?",
            '            ""',
            "        } catch {",
            f"            e => \"${{{P}.StoreError.code(e)}}:${{{P}.store_error_detail(e)}}\"",
            "        }",
            '        assert refused.contains("Database")',
            f"        assert refused.contains({q(fx['barrier_message'])})",
            '        assert refused.contains("backend gone")',
            f"        let got = {P}.sqlite_read_pending_with_barrier("
            "config.clone(), \"chat@g.us\", \"200@lid\", "
            "\"m1\", true)?",
            "        assert got == Option.Some([1, 2, 3])",
            f"        {P}.sqlite_write_pending_with_barrier("
            "config.clone(), \"chat@g.us\", \"200@lid\", "
            "\"m2\", [4], 101, false)?",
            "    }",
            f"    assert {P}.commit_barrier_calls(cell) == 1",
        ]
    elif case == 1:
        lines += [
            f"    let cell = {P}.commit_barrier_memory(Option.None)",
            "    defer std.sync.Shared.release_mutex(move cell)",
            f"    provide {{ {P}.CommitBarrier.Memory(cell.share()) }} {{",
            f"        {P}.sqlite_write_pending_with_barrier("
            "config.clone(), \"chat@g.us\", \"200@lid\", "
            "\"m3\", [5], 102, true)?",
            f"        let got = {P}.sqlite_read_pending_with_barrier("
            "config.clone(), \"chat@g.us\", \"200@lid\", "
            "\"m3\", true)?",
            "        assert got == Option.Some([5])",
            "    }",
            f"    assert {P}.commit_barrier_calls(cell) == 1",
        ]
    else:
        lines += [
            f"    {P}.sqlite_store_pending_inbound("
            "config.clone(), \"chat@g.us\", \"200@lid\", "
            "\"m1\", [1], 100)?",
            "    let locker = bsqlite.Database.open_rw(path.clone())?",
            "    defer bsqlite.Database.close(move locker)",
            "    let _ = locker.exec(\"BEGIN IMMEDIATE\")?",
            "    let _ = locker.exec("
            "\"UPDATE pending_inbound_messages "
            "SET inserted_at = 101\")?",
            f"    let impatient = {P}.sqlite_config_default(path.clone())",
            "    impatient.busy_timeout_ms = 0",
            "    let refused = try {",
            f"        {P}.sqlite_store_pending_inbound("
            "impatient.clone(), \"chat@g.us\", \"200@lid\", "
            "\"m2\", [2], 102)?",
            '        ""',
            "    } catch {",
            f"        e => {P}.store_error_detail(e)",
            "    }",
            "    assert refused.len() > 0",
            f"    assert {P}.sqlite_retry_is_retriable("
            f"{P}.DieselErrorKind.Unknown, refused.clone())",
            f"    let delay = {P}.sqlite_retry_delay("
            "\"store_pending_inbound\", "
            f"{P}.RetryQueryError.Diesel("
            f"{P}.DieselErrorKind.Unknown, refused.clone()), 0)?",
            "    assert delay == 10",
            "    let _ = locker.exec(\"ROLLBACK\")?",
            f"    {P}.sqlite_store_pending_inbound("
            "impatient.clone(), \"chat@g.us\", \"200@lid\", "
            "\"m2\", [2], 102)?",
            f"    assert {P}.sqlite_get_pending_inbound("
            "config.clone(), \"chat@g.us\", \"200@lid\", "
            "\"m2\")? == Option.Some([2])",
        ]
    lines.append("}")
    return lines


def gen_10ae(fx, check):
    kind, case = check["kind"], check["case"]
    if kind == "10ae.lease":
        return lease(case, fx)
    if kind == "10ae.retry":
        return retry(case, fx)
    if kind == "10ae.run":
        return run(case, fx)
    if kind == "10ae.barrier":
        return barrier(case, fx)
    if kind == "10ae.live":
        return live(case, fx)
    if kind == "invariant.10ae.delay_budget":
        return [
            f"assert {P}.sqlite_retry_total_backoff_ms() == "
            f"{fx['total_backoff_ms']}",
            f"assert {P}.sqlite_retry_delay_table().len() == "
            f"{fx['max_retries']}",
        ]
    raise AssertionError(kind)
