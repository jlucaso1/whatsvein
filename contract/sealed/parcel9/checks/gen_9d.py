"""Slice 9d sealed-check bodies: async sync, persistence,
ordered dispatch, retry and ack. Append-only after P9-546.
"""

P = "parcel9_appstate"

MAC = (
    f"priv fn mac9d(index: u8, value: u8) -> {P}.AppStateMutationMAC {{\n"
    f"    {P}.AppStateMutationMAC {{ index_mac: [index], value_mac: [value] }}\n"
    "}\n"
    f"priv fn state9d(version: u64) -> {P}.HashState {{\n"
    f"    let state = {P}.hash_state_new()\n"
    "    state.version = version\n"
    "    state.bootstrapped = true\n"
    "    state\n"
    "}\n"
    f"priv fn mutation9d(index: str) -> {P}.DecodedMutation {{\n"
    f"    {P}.DecodedMutation {{\n"
    "        operation: 0, index: [index.clone()], index_bytes: Option.None,\n"
    "        value_present: true, value_bytes: Option.None,\n"
    "        timestamp: Option.None, padding: Option.None,\n"
    "        version: Option.None, index_mac: [], value_mac: [],\n"
    "    }\n"
    "}\n"
)

PRELUDE_9D = MAC


def gen_check_9d(case, expect):
    kind = case["kind"]
    if kind == "sync.backoff":
        body = (
            f'assert "${{{P}.retry_backoff_ms(0)}},${{{P}.retry_backoff_ms(1)}},'
            f'${{{P}.retry_backoff_ms(11)}},${{{P}.retry_backoff_ms(12)}},'
            f'${{{P}.retry_backoff_ms(100)}},${{{P}.initial_key_retry_ms(0)}},'
            f'${{{P}.initial_key_retry_ms(10000)}},${{{P}.initial_key_retry_ms(100000)}},'
            f'${{{P}.next_key_retry_ms(10000)}},${{{P}.next_key_retry_ms(40000)}}" == {expect}'
        )
    elif kind == "sync.budget":
        body = (
            f"let budget = {P}.retry_budget_new()\n"
            "    let first = budget.next_delay()\n"
            f"    let spent = {P}.RetryBudget {{ attempts: 8, rounds_remaining: 32 }}\n"
            f"    let rounds = {P}.RetryBudget {{ attempts: 0, rounds_remaining: 0 }}\n"
            '    assert "${first.delay_ms.is_some()}:${first.budget.rounds_remaining}'
            ':${first.budget.attempts}:${spent.next_delay().delay_ms.is_none()}'
            f':${{rounds.next_delay().delay_ms.is_none()}}" == {expect}'
        )
    elif kind == "sync.scope":
        body = (
            f"let scope = {P}.SyncScope {{ generation: 3, deadline_ms: Option.Some(100) }}\n"
            '    assert "${scope.admits(3, 99).is_none()}:${scope.admits(4, 0).is_some()}'
            ':${scope.admits(3, 100).is_some()}:${scope.is_bootstrap()}" == '
            + expect
        )
    elif kind == "sync.outcome":
        body = (
            f"let outcome = {P}.BatchedSyncOutcome {{\n"
            f"        synced: [{P}.WAPatchName.Regular],\n"
            f"        fatal: [{P}.WAPatchName.CriticalBlock],\n"
            f"        retryable: [{P}.WAPatchName.RegularLow],\n"
            f"        skipped: [{P}.WAPatchName.RegularHigh],\n"
            "        reached_server: true,\n"
            "    }\n"
            f"    let plan = {P}.critical_sync_plan_from_outcome(outcome.clone())\n"
            '    assert "${outcome.all_synced()}:${outcome.unsynced().len()}'
            ':${plan.stranded}:${plan.retry.len()}:${plan.outstanding()}" == '
            + expect
        )
    elif kind == "sync.disposition":
        body = (
            f"let a = {P}.collection_disposition_from_error("
            f"{P}.CollectionSyncError.Conflict {{ has_more: true }}, false)\n"
            f"    let b = {P}.collection_disposition_from_error("
            f"{P}.CollectionSyncError.Conflict {{ has_more: false }}, true)\n"
            f"    let c = {P}.collection_disposition_from_error("
            f"{P}.CollectionSyncError.Conflict {{ has_more: false }}, false)\n"
            f"    let d = {P}.collection_disposition_from_error("
            f'{P}.CollectionSyncError.Fatal {{ code: 1, text: "x" }}, true)\n'
            f'    assert "${{a == {P}.CollectionDisposition.Refetch}}'
            f':${{b == {P}.CollectionDisposition.Synced}}'
            f':${{c == {P}.CollectionDisposition.Retryable}}'
            f':${{d == {P}.CollectionDisposition.Fatal}}" == {expect}'
        )
    elif kind == "sync.recovery":
        body = (
            f"assert \"${{{P}.recovery_collection_admit({P}.WAPatchName.Unknown).refusal.is_some()}}"
            f":${{{P}.recovery_collection_admit({P}.WAPatchName.CriticalBlock).refusal.is_some()}}"
            f":${{{P}.recovery_collection_admit({P}.WAPatchName.Regular).admitted.is_some()}}"
            f":${{{P}.recovery_allowed_by_rollout(Option.None)}}"
            f':${{{P}.recovery_allowed_by_rollout(Option.Some("False"))}}'
            f':${{{P}.recovery_allowed_by_rollout(Option.Some("1"))}}" == {expect}'
        )
    elif kind == "sync.bootstrap_retry":
        body = (
            f"let boot = {P}.bootstrap_state_new(true)\n"
            "    let armed = boot.arm_for_pairing(5)\n"
            f"    let state = {P}.collection_retry_state_new({P}.SyncSettles.InitialSync, false)\n"
            f"    let scope = {P}.SyncScope {{ generation: 1, deadline_ms: Option.None }}\n"
            "    let rebound = state.rebind(scope, 2)\n"
            '    assert "${boot.word}:${armed.word}:${armed.settle(5, false).is_none()}'
            ':${rebound.moved}:${rebound.state.settles == '
            f'{P}.SyncSettles.JustTheCollections}}" == {expect}'
        )
    elif kind == "store.bootstrap":
        body = (
            f"let cell = {P}.app_sync_memory_cell()\n"
            "    defer std.sync.Shared.release_mutex(move cell)\n"
            f"    provide {{ {P}.AppSyncStore.Memory(cell.share()) }} {{\n"
            f'        assert {P}.collection_is_bootstrap("regular")?\n'
            f'        {P}.AppSyncStore.set_version("regular", {P}.hash_state_new())?\n'
            f'        assert !{P}.collection_is_bootstrap("regular")?\n'
            f'        {P}.AppSyncStore.delete_version("regular")?\n'
            f'        assert {P}.collection_is_bootstrap("regular")?\n'
            "    }\n"
            f"    assert \"ok\" == {expect}"
        )
    elif kind == "store.commit":
        body = (
            f"let cell = {P}.app_sync_memory_cell()\n"
            "    defer std.sync.Shared.release_mutex(move cell)\n"
            f"    provide {{ {P}.AppSyncStore.Memory(cell.share()) }} {{\n"
            f'        {P}.AppSyncStore.commit_snapshot("regular", state9d(1), [mac9d(1, 10), mac9d(2, 20)])?\n'
            f'        {P}.AppSyncStore.commit_patch("regular", state9d(2), [[1]], [mac9d(1, 11), mac9d(3, 30)])?\n'
            f'        assert {P}.AppSyncStore.get_mutation_mac("regular", [1])? == Option.Some([11])\n'
            f'        {P}.AppSyncStore.commit_snapshot("regular", state9d(3), [mac9d(9, 90)])?\n'
            f'        assert {P}.AppSyncStore.get_mutation_mac("regular", [1])?.is_none()\n'
            f'        let batch = {P}.get_mutation_macs_batch("regular", [[9], [7], [9]])?\n'
            "        assert batch.len() == 1\n"
            "    }\n"
            f"    assert \"ok\" == {expect}"
        )
    elif kind == "store.keys_directory":
        body = (
            f"let cell = {P}.app_sync_memory_cell()\n"
            "    defer std.sync.Shared.release_mutex(move cell)\n"
            f"    provide {{ {P}.AppSyncStore.Memory(cell.share()) }} {{\n"
            f"        let key = {P}.app_state_sync_key_default()\n"
            f"        {P}.AppSyncStore.set_sync_key([7], key.clone())?\n"
            f"        {P}.AppSyncStore.set_sync_key([8], key.clone())?\n"
            f"        assert {P}.AppSyncStore.get_latest_sync_key_id()? == Option.Some([8])\n"
            f"        {P}.AppSyncStore.commit_with_directory(\"regular\", state9d(4), "
            f"{P}.AppStateCommit.Version, Option.Some([5, 6]))?\n"
            f"        assert !{P}.AppSyncStore.replace_business_directory_if_match([0], [9])?\n"
            f"        assert {P}.AppSyncStore.replace_business_directory_if_match([5, 6], [9])?\n"
            "    }\n"
            f"    assert \"ok\" == {expect}"
        )
    elif kind == "dispatch.ack_order":
        body = (
            f"let queue = {P}.dispatch_queue_new()\n"
            f'    let one = queue.enqueue({P}.WAPatchName.Regular, 1, [mutation9d("a")])\n'
            f'    let two = one.queue.enqueue({P}.WAPatchName.RegularLow, 2, [mutation9d("b")])\n'
            "    let refused = two.queue.ack(2)\n"
            '    assert "${one.seq}:${two.seq}:${refused.queue.pending.len()}'
            f':${{refused.outcome == {P}.AckOutcome.OutOfOrder {{ expected: 1, got: 2 }}}}'
            f':${{{P}.dispatch_queue_new().ack(1).outcome == {P}.AckOutcome.EmptyQueue}}" == {expect}'
        )
    elif kind == "dispatch.flaky":
        body = (
            f"let queue = {P}.dispatch_queue_new()\n"
            f'    let one = queue.enqueue({P}.WAPatchName.Regular, 1, [mutation9d("a")])\n'
            f'    let two = one.queue.enqueue({P}.WAPatchName.RegularLow, 2, '
            '[mutation9d("b"), mutation9d("c")])\n'
            f"    let cell = {P}.flaky_dispatch_cell(1)\n"
            "    defer std.sync.Shared.release_mutex(move cell)\n"
            f"    provide {{ {P}.MutationDispatch.Flaky(cell.share()) }} {{\n"
            f"        let failed = {P}.dispatch_drain(two.queue.clone())\n"
            "        assert failed.dispatched == 0 && failed.owed == 2\n"
            f"        let drained = {P}.dispatch_drain(failed.queue.clone())\n"
            "        assert drained.dispatched == 2 && drained.owed == 0\n"
            "        let log = cell.with_mutex { mut s => s.log.clone() }\n"
            "        assert log.seqs == [1, 2] && log.mutation_counts == [1, 2]\n"
            "    }\n"
            f"    assert \"ok\" == {expect}"
        )
    elif kind in ("run.ordered", "run.failing"):
        segments = (
            f"let segments: Vec<{P}.SyncSegmentInput> = [\n"
            f"        {P}.SyncSegmentInput {{\n"
            f"            collection: {P}.WAPatchName.Regular, state: state9d(1),\n"
            f"            commit: {P}.AppStateCommit.Snapshot {{ mutation_macs: [mac9d(1, 10)] }},\n"
            '            mutations: [mutation9d("a")], error: Option.None,\n'
            "        },\n"
            f"        {P}.SyncSegmentInput {{\n"
            f"            collection: {P}.WAPatchName.RegularLow, state: state9d(1),\n"
            f"            commit: {P}.AppStateCommit.Version, mutations: [],\n"
            f'            error: Option.Some({P}.CollectionSyncError.Retry {{ code: 0, text: "later" }}),\n'
            "        },\n"
            f"        {P}.SyncSegmentInput {{\n"
            f"            collection: {P}.WAPatchName.RegularHigh, state: state9d(2),\n"
            f"            commit: {P}.AppStateCommit.Patch {{ removed_index_macs: [], added: [mac9d(2, 20)] }},\n"
            '            mutations: [mutation9d("b")], error: Option.None,\n'
            "        },\n"
            "    ]"
        )
        if kind == "run.ordered":
            body = (
                f"let cell = {P}.app_sync_memory_cell()\n"
                "    defer std.sync.Shared.release_mutex(move cell)\n"
                "    " + segments + "\n"
                f"    provide {{ {P}.AppSyncStore.Memory(cell.share()) }} {{\n"
                f"        let report = {P}.sync_run_ordered({P}.dispatch_queue_new(), segments.clone())\n"
                '        assert "${report.committed}:${report.results.len()}'
                ':${report.owed_dispatch}:${report.failure.is_none()}" == '
                + expect
                + "\n    }"
            )
        else:
            body = (
                segments
                + f"\n    provide {{ {P}.AppSyncStore.Failing(\"store down\") }} {{\n"
                f"        let report = {P}.sync_run_ordered({P}.dispatch_queue_new(), segments.clone())\n"
                '        assert "${report.committed}:${report.owed_dispatch}'
                ':${report.failure.is_some()}" == '
                + expect
                + "\n    }"
            )
    else:
        return None
    return body


if __name__ == "__main__":
    print("gen_9d: slice 9d check bodies (imported by run_checks)")
