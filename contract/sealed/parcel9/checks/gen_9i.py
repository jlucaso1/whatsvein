"""Slice 9i sealed-check bodies: media-conn refresh and
snapshot recovery. Append-only after P9-626.
"""

P = "parcel9_appstate"

PRELUDE_9I = """
priv fn host9i(name: str, kind: @P@.MediaHostType)
    -> @P@.MediaConnHost {
    @P@.MediaConnHost {
        hostname: name.clone(),
        host_type: kind.clone(),
        fallback_hostname: Option.None,
    }
}
priv fn conn9i(auth: str, fetched: u64) -> @P@.MediaConn {
    @P@.MediaConn {
        auth: auth.clone(),
        ttl: 60,
        auth_ttl: Option.Some(30),
        hosts: [
            host9i("mmg.whatsapp.net", @P@.MediaHostType.Primary),
            host9i("mmg-fallback.whatsapp.net",
                @P@.MediaHostType.Fallback),
        ],
        fetched_at_ms: fetched,
    }
}
priv fn bytes9i(fill: u8, count: u64) -> Vec<u8> {
    let out: Vec<u8> = []
    for _i in 0..count {
        out.push(fill)
    }
    out
}
priv fn join9i(parts: Vec<str>) -> str {
    let out = ""
    for part in parts {
        if !out.is_empty() {
            out.push(",")
        }
        out.push(part.clone())
    }
    out
}
priv fn record9i(
    parts: Vec<str>,
    value_bytes: Vec<u8>,
    key_id: Vec<u8>,
    mac_fill: u8,
) -> @P@.SyncdPlainTextRecord {
    @P@.SyncdPlainTextRecord {
        value_present: true,
        value: @P@.SyncActionData {
            index: Option.Some(@P@.label_index_bytes(parts.clone())),
            value_present: true,
            value_bytes: Option.Some(value_bytes.clone()),
            timestamp: Option.Some(123),
            padding: Option.None,
            version: Option.Some(2),
        },
        key_id: Option.Some(key_id.clone()),
        mac: Option.Some(bytes9i(mac_fill, 32)),
    }
}
priv fn recovery9i(
    name: str,
    version: u64,
    records: Vec<@P@.SyncdPlainTextRecord>,
) -> @P@.SyncdSnapshotRecovery {
    @P@.SyncdSnapshotRecovery {
        version_present: true,
        version: Option.Some(version),
        collection_name: Option.Some(name.clone()),
        mutation_records: records.clone(),
        collection_lthash: Option.Some(bytes9i(9, 128)),
    }
}
priv fn keys9i() -> Vec<@P@.KeyEntry> {
    [
        @P@.KeyEntry {
            key_id: std.bytes.of_str("k1"),
            master_key: bytes9i(3, 32),
        },
        @P@.KeyEntry {
            key_id: std.bytes.of_str("k2"),
            master_key: bytes9i(4, 32),
        },
    ]
}
priv fn parse_code9i(node: @P@.Node) -> str {
    try {
        let _conn = @P@.media_conn_parse_response(node.clone(), 0)?
        "ok"
    } catch {
        e => e.code()
    }
}
priv fn parse_msg9i(node: @P@.Node) -> str {
    try {
        let _conn = @P@.media_conn_parse_response(node.clone(), 0)?
        "ok"
    } catch {
        e => e.message()
    }
}
""".replace("@P@", P)


BODIES = {
    "media.status_expiry": """
let conn = conn9i("secret-auth", 1000)
let debug = @P@.media_conn_debug(conn.clone())
assert "${bstr(@P@.is_media_auth_error(401))}:${bstr(@P@.is_media_auth_error(403))}:${bstr(@P@.media_should_refresh_route(401))}:${bstr(@P@.media_should_refresh_route(403))}:${bstr(@P@.is_media_throttle_status(429))}:${bstr(@P@.is_media_throttle_status(507))}:${conn.effective_ttl()}:${bstr(conn.is_expired_at(31000))}:${bstr(conn.is_expired_at(31001))}:${bstr(debug.contains("<redacted>") && !debug.contains("secret-auth"))}" == EXPECT
""",
    "media.parse_sort": """
let request = @P@.media_conn_request_node("req-1")
let node = @P@.media_conn_result_node("auth-1", 90, Option.Some(45), [
    host9i("fb.example", @P@.MediaHostType.Fallback),
    host9i("p1.example", @P@.MediaHostType.Primary),
    host9i("p2.example", @P@.MediaHostType.Other("edge")),
    host9i("p0.example", @P@.MediaHostType.Primary),
])
let conn = @P@.media_conn_parse_response(node.clone(), 5000)?
let auth_ttl = match conn.auth_ttl { Option.Some(v) => "${v}", Option.None => "none" }
assert "${conn.auth}:${conn.ttl}:${auth_ttl}:${join9i(@P@.media_conn_route_hosts(conn.clone()))}:${ostr(@P@.node_attr(request.clone(), "xmlns"))}:${ostr(@P@.node_attr(request.clone(), "type"))}:${@P@.node_children(request.clone())[0].tag}" == EXPECT
""",
    "media.parse_refusals": """
let empty = @P@.Node { tag: "iq", attrs: [], content: @P@.NodeContent.Empty }
let no_auth = @P@.Node {
    tag: "iq", attrs: [],
    content: @P@.NodeContent.Nodes([
        @P@.Node { tag: "media_conn", attrs: [],
            content: @P@.NodeContent.Nodes([
                @P@.Node { tag: "host", attrs: [],
                    content: @P@.NodeContent.Empty },
            ]) },
    ]),
}
let bare = @P@.media_conn_parse_response(@P@.Node {
    tag: "iq", attrs: [],
    content: @P@.NodeContent.Nodes([
        @P@.Node { tag: "media_conn",
            attrs: [@P@.Attr { key: "auth", value: "a" }],
            content: @P@.NodeContent.Empty },
    ]),
}, 0)?
assert "${parse_code9i(empty.clone())}|${parse_msg9i(no_auth.clone())}|${bare.ttl}:${bstr(bare.auth_ttl.is_none())}:${bare.hosts.len()}" == EXPECT
""",
    "media.begin_join_force": """
let state = @P@.media_conn_state_new(7)
state.cached = Option.Some(conn9i("warm", 0))
let cached = @P@.media_conn_refresh_begin(state.clone(), false, 7, 1000, 1)
let forced = @P@.media_conn_refresh_begin(state.clone(), true, 7, 1000, 1)
let joined = @P@.media_conn_refresh_begin(forced.state.clone(), true, 7, 1000, 2)
let waiters = match joined.state.flight.clone() {
    Option.Some(flight) => flight.waiters,
    Option.None => 99,
}
let retired = @P@.media_conn_refresh_begin(state.clone(), false, 8, 1000, 3)
assert "${cached.begin.code()}:${forced.begin.code()}:${joined.begin.code()}:${waiters}:${retired.begin.code()}" == EXPECT
""",
    "media.invalidate_fence": """
let state = @P@.media_conn_state_new(7)
state.cached = Option.Some(conn9i("warm", 0))
let forced = @P@.media_conn_refresh_begin(state.clone(), true, 7, 1000, 1)
let invalidated = @P@.media_conn_invalidate(forced.state.clone())
let again = @P@.media_conn_invalidate(invalidated.state.clone())
let route = @P@.media_conn_cached_route(state.clone(), 7, 1000)
let hosts = match route.route.clone() {
    Option.Some(value) => join9i(value.clone()),
    Option.None => "none",
}
assert "${bstr(invalidated.fenced)}:${bstr(invalidated.state.cached.is_none())}:${bstr(invalidated.state.flight.is_none())}:${bstr(again.fenced)}:${bstr(again.state.seq == invalidated.state.seq)}:${hosts}" == EXPECT
""",
    "media.publish_sequence": """
let state = @P@.media_conn_state_new(3)
let begun = @P@.media_conn_refresh_begin(state.clone(), false, 3, 0, 10)
let first = @P@.media_conn_fetch_begin(begun.state.clone())
let second = @P@.media_conn_fetch_begin(first.state.clone())
let older = @P@.media_conn_fetch_publish(second.state.clone(), 3, first.seq_token, conn9i("older", 0))
let newer = @P@.media_conn_fetch_publish(older.state.clone(), 3, second.seq_token, conn9i("newer", 0))
let cached_auth = match newer.state.cached.clone() {
    Option.Some(conn) => conn.auth.clone(),
    Option.None => "none",
}
let joined = @P@.media_conn_refresh_begin(begun.state.clone(), true, 3, 0, 11)
let finished = @P@.media_conn_finish(joined.state.clone(), 10, @P@.MediaFlightOutcome.Refreshed(conn9i("shared", 0)))
let waiter = match finished.waiter_outcome.clone() {
    Option.Some(outcome) => @P@.media_conn_waiter_decision(Option.Some(outcome.clone()), true).code(),
    Option.None => "none",
}
let takeover = @P@.media_conn_waiter_decision(Option.None, true)
assert "${bstr(older.published)}:${bstr(newer.published)}:${cached_auth}:${waiter}:${takeover.code()}" == EXPECT
""",
    "media.waiter_outcomes": """
let failed = @P@.media_conn_waiter_decision(
    Option.Some(@P@.MediaFlightOutcome.Failed(@P@.MediaFailureClass.Other("boom"))), true)
let detail = match failed {
    @P@.MediaWaiterDecision.Failed(error) => error.message(),
    _ => "none",
}
let refused = @P@.media_conn_waiter_decision(Option.None, false)
let timeout_class = @P@.media_failure_class_of(@P@.MediaConnError.TimedOut)
let gone_class = @P@.media_failure_class_of(@P@.MediaConnError.NotConnected)
let server = @P@.MediaFailureClass.Refused { code: 503, text: "later" }.into_error()
assert "${detail}:${refused.code()}:${timeout_class.code()}:${gone_class.code()}:${server.code()}" == EXPECT
""",
    "media.driver_refresh": """
let warm = @P@.media_conn_state_new(1)
warm.cached = Option.Some(conn9i("warm", 0))
let cell = @P@.media_script_cell([])
defer std.sync.Shared.release_mutex(move cell)
let cached_outcome = ""
let cached_calls: u64 = 99
provide { @P@.MediaConnFetch.Scripted(cell.share()) } {
    let report = @P@.media_conn_refresh_run(warm.clone(), false, 1, 1000, 1, "r1")
    cached_outcome = report.outcome.code()
    cached_calls = @P@.media_script_calls(cell.share())
}
let node = @P@.media_conn_result_node("fresh", 60, Option.None, [
    host9i("mmg.whatsapp.net", @P@.MediaHostType.Primary),
])
let cell2 = @P@.media_script_cell([@P@.media_step_node(node.clone())])
defer std.sync.Shared.release_mutex(move cell2)
let fresh_outcome = ""
let fresh_auth = ""
let fresh_at: u64 = 0
let fresh_calls: u64 = 0
let request_id = ""
provide { @P@.MediaConnFetch.Scripted(cell2.share()) } {
    let report = @P@.media_conn_refresh_run(@P@.media_conn_state_new(1), false, 1, 2000, 1, "r2")
    fresh_outcome = "${report.outcome.code()}:${bstr(report.fetched)}:${bstr(report.published)}"
    match report.conn.clone() {
        Option.Some(conn) => {
            fresh_auth = conn.auth.clone()
            fresh_at = conn.fetched_at_ms
        },
        Option.None => {},
    }
    let requests = @P@.media_script_requests(cell2.share())
    fresh_calls = requests.len()
    request_id = ostr(@P@.node_attr(requests[0].clone(), "id"))
}
assert "${cached_outcome}:${cached_calls}:${fresh_outcome}:${fresh_auth}:${fresh_at}:${fresh_calls}:${request_id}" == EXPECT
""",
    "media.driver_failure": """
let warm = @P@.media_conn_state_new(1)
warm.cached = Option.Some(conn9i("warm", 0))
let cell = @P@.media_script_cell([
    @P@.media_step_error(@P@.MediaConnError.ServerRefusal { code: 503, text: "later" }),
])
defer std.sync.Shared.release_mutex(move cell)
let outcome = ""
let error_code = ""
let cached_auth = ""
provide { @P@.MediaConnFetch.Scripted(cell.share()) } {
    let report = @P@.media_conn_refresh_run(warm.clone(), true, 1, 1000, 5, "r3")
    outcome = report.outcome.code()
    error_code = match report.error.clone() {
        Option.Some(error) => error.code(),
        Option.None => "none",
    }
    cached_auth = match report.state.cached.clone() {
        Option.Some(conn) => conn.auth.clone(),
        Option.None => "none",
    }
}
let begun = @P@.media_conn_refresh_begin(@P@.media_conn_state_new(1), false, 1, 0, 1)
let cell2 = @P@.media_script_cell([])
defer std.sync.Shared.release_mutex(move cell2)
let joined_outcome = ""
provide { @P@.MediaConnFetch.Scripted(cell2.share()) } {
    let report = @P@.media_conn_refresh_run(begun.state.clone(), true, 1, 0, 2, "r4")
    joined_outcome = "${report.outcome.code()}:${bstr(report.fetched)}"
}
assert "${outcome}:${error_code}:${cached_auth}:${joined_outcome}" == EXPECT
""",
    "media.blob_route_refresh": """
let media_key = bytes9i(7, 32)
let sealed = @P@.blob_seal_plaintext([5, 5, 5], media_key.clone())
let reference = @P@.ExternalBlobReference {
    media_key: Option.Some(media_key.clone()),
    direct_path: Option.Some("/v/blob.enc?ccb=11-4"),
    handle: Option.None,
    file_size_bytes: Option.Some(sealed.body.len()),
    file_sha256: Option.Some(sealed.file_sha256.clone()),
    file_enc_sha256: Option.Some(sealed.file_enc_sha256.clone()),
}
let route = @P@.media_conn_state_new(2)
route.cached = Option.Some(conn9i("stale", 0))
let node = @P@.media_conn_result_node("fresh", 60, Option.None, [
    host9i("cdn.example", @P@.MediaHostType.Primary),
])
let blob_cell = @P@.blob_script_cell([
    @P@.blob_step_status(401),
    @P@.blob_step_ok(sealed.body.clone()),
])
defer std.sync.Shared.release_mutex(move blob_cell)
let media_cell = @P@.media_script_cell([@P@.media_step_node(node.clone())])
defer std.sync.Shared.release_mutex(move media_cell)
let outcome = ""
let plain = ""
let refreshes: u64 = 0
let attempts: u64 = 0
let last_host = ""
let hit_outcome = ""
let hit_refreshes: u64 = 99
let media_calls: u64 = 0
provide {
    @P@.BlobFetch.Scripted(blob_cell.share()),
    @P@.MediaConnFetch.Scripted(media_cell.share()),
} {
    let report = @P@.blob_download_with_route_refresh(
        reference.clone(), route.clone(), @P@.blob_cache_new(),
        1000, Option.None, 2, 1, "route-1")
    outcome = report.download.outcome.code()
    plain = match report.download.plaintext.clone() {
        Option.Some(bytes) => "${bytes[0]},${bytes[1]},${bytes[2]}",
        Option.None => "none",
    }
    refreshes = report.refreshes
    attempts = report.download.attempts.len()
    last_host = report.download.attempts[1].host.clone()
    let hit = @P@.blob_download_with_route_refresh(
        reference.clone(), report.route.clone(),
        report.download.cache.clone(), 2000, Option.None, 2, 9, "route-2")
    hit_outcome = hit.download.outcome.code()
    hit_refreshes = hit.refreshes
    media_calls = @P@.media_script_calls(media_cell.share())
}
assert "${outcome}:${plain}:${refreshes}:${attempts}:${last_host}:${hit_outcome}:${hit_refreshes}:${media_calls}" == EXPECT
""",
    "media.blob_empty_route": """
let media_key = bytes9i(7, 32)
let sealed = @P@.blob_seal_plaintext([5, 5, 5], media_key.clone())
let reference = @P@.ExternalBlobReference {
    media_key: Option.Some(media_key.clone()),
    direct_path: Option.Some("/v/blob.enc?ccb=11-4"),
    handle: Option.None,
    file_size_bytes: Option.Some(sealed.body.len()),
    file_sha256: Option.Some(sealed.file_sha256.clone()),
    file_enc_sha256: Option.Some(sealed.file_enc_sha256.clone()),
}
let route = @P@.media_conn_state_new(2)
route.cached = Option.Some(conn9i("stale", 0))
let empty_node = @P@.media_conn_result_node("fresh", 60, Option.None, [])
let blob_cell = @P@.blob_script_cell([@P@.blob_step_status(401)])
defer std.sync.Shared.release_mutex(move blob_cell)
let media_cell = @P@.media_script_cell([@P@.media_step_node(empty_node.clone())])
defer std.sync.Shared.release_mutex(move media_cell)
let outcome = ""
let error_code = ""
let keeps = false
let refreshes: u64 = 0
provide {
    @P@.BlobFetch.Scripted(blob_cell.share()),
    @P@.MediaConnFetch.Scripted(media_cell.share()),
} {
    let report = @P@.blob_download_with_route_refresh(
        reference.clone(), route.clone(), @P@.blob_cache_new(),
        1000, Option.None, 2, 1, "route-3")
    outcome = report.download.outcome.code()
    refreshes = report.refreshes
    match report.route_error.clone() {
        Option.Some(error) => {
            error_code = error.code()
            keeps = error.message().contains("Download failed with status: 401")
        },
        Option.None => {},
    }
}
assert "${outcome}:${error_code}:${bstr(keeps)}:${refreshes}" == EXPECT
""",
    "recovery.proto_roundtrip": """
let recovery = recovery9i("regular_low", 42, [
    record9i(["archive", "1@s.whatsapp.net"], [8, 1], std.bytes.of_str("k1"), 6),
])
let encoded = @P@.encode_syncd_snapshot_recovery(recovery.clone())?
let back = @P@.decode_syncd_snapshot_recovery(encoded.clone())?
let version = match back.version { Option.Some(v) => "${v}", Option.None => "none" }
let key_hex = match back.mutation_records[0].key_id.clone() {
    Option.Some(bytes) => hex_of(bytes.clone()),
    Option.None => "none",
}
let bare = @P@.decode_syncd_snapshot_recovery([])?
assert "${version}:${ostr(back.collection_name.clone())}:${back.mutation_records.len()}:${key_hex}:${bstr(back.collection_lthash == Option.Some(bytes9i(9, 128)))}:${bstr(bare.version_present)}:${bstr(bare.collection_name.is_none())}" == EXPECT
""",
    "recovery.registry_windows": """
let registry = @P@.recovery_registry_new()
let first = @P@.recovery_mark_requested(registry.clone(), "regular_low", 7, Option.Some("req-7"), 0)
let duplicate = @P@.recovery_mark_requested(first.registry.clone(), "regular_low", 7, Option.Some("dup"), 1000)
let stale_sender = @P@.recovery_mark_requested(first.registry.clone(), "regular_low", 6, Option.Some("old"), @P@.RECOVERY_REQUEST_TTL_MS + 1)
let expired = @P@.recovery_mark_requested(first.registry.clone(), "regular_low", 7, Option.Some("req-8"), @P@.RECOVERY_REQUEST_TTL_MS)
assert "${bstr(first.marked)}:${bstr(duplicate.marked)}:${bstr(stale_sender.marked)}:${bstr(expired.marked)}:${bstr(@P@.recovery_has_request(expired.registry.clone(), "regular_low"))}" == EXPECT
""",
    "recovery.claim_end_take": """
let marked = @P@.recovery_mark_requested(@P@.recovery_registry_new(), "regular_low", 7, Option.Some("req-8"), 0)
let unrequested = @P@.recovery_claim_reply(marked.registry.clone(), "from-another-process", 2000)
let claimed = @P@.recovery_claim_reply(marked.registry.clone(), "req-8", 3000)
let generation = match claimed.generation { Option.Some(v) => "${v}", Option.None => "none" }
let repeat = @P@.recovery_claim_reply(claimed.registry.clone(), "req-8", 4000)
let wrong_end = @P@.recovery_end_answer(claimed.registry.clone(), "regular_low", Option.Some("other"))
let ended = @P@.recovery_end_answer(claimed.registry.clone(), "regular_low", Option.Some("req-8"))
let noted = @P@.recovery_note_request_id(
    @P@.recovery_mark_requested(@P@.recovery_registry_new(), "regular", 1, Option.None, 0).registry.clone(),
    "regular", "req-1")
let taken = @P@.recovery_take_by_id(noted.clone(), "req-1")
let taken_generation = match taken.generation { Option.Some(v) => "${v}", Option.None => "none" }
assert "${unrequested.claim.code()}:${claimed.claim.code()}:${generation}:${repeat.claim.code()}:${bstr(wrong_end.ended)}:${bstr(ended.ended)}:${@P@.recovery_outstanding(ended.registry.clone())}:${ostr(taken.collection.clone())}:${taken_generation}" == EXPECT
""",
    "recovery.apply_commit": """
let edit = @P@.LabelEditFields {
    name: Option.Some("Work"),
    color: Option.Some(2),
    predefined_id: Option.None,
    deleted: Option.Some(false),
    order_index: Option.None,
    is_active: Option.None,
    list_type: Option.None,
    is_immutable: Option.None,
    mute_end_time_ms: Option.None,
}
let recovery = recovery9i("regular", 10, [
    record9i(["label_edit", "5"], @P@.label_edit_value_bytes(edit.clone(), 123), std.bytes.of_str("k1"), 6),
    record9i(["archive", "1@s.whatsapp.net"], [8, 1], std.bytes.of_str("k1"), 7),
])
let cell = @P@.app_sync_memory_cell()
defer std.sync.Shared.release_mutex(move cell)
let outcome = ""
let mutations: u64 = 0
let index_join = ""
let macs: u64 = 0
let label_ops: u64 = 0
let state_version: u64 = 0
let stored_ok = false
let stale_code = ""
provide {
    @P@.AppStateKeys.Fixed(keys9i()),
    @P@.AppSyncStore.Memory(cell.share()),
} {
    let report = @P@.apply_snapshot_recovery(recovery.clone(), "regular", true, true)
    outcome = report.outcome.code()
    mutations = report.mutations.len()
    index_join = join9i(report.mutations[0].index.clone())
    macs = report.mutation_macs.len()
    label_ops = report.label_ops.len()
    match report.state.clone() {
        Option.Some(state) => {
            state_version = state.version
            stored_ok = state.hash == bytes9i(9, 128) && state.bootstrapped && !state.mac_mismatch_fatal
        },
        Option.None => {},
    }
    let stored = @P@.AppSyncStore.get_mutation_mac("regular", report.mutation_macs[0].index_mac.clone())?
    stored_ok = stored_ok && stored == Option.Some(bytes9i(6, 32))
    let stale = @P@.apply_snapshot_recovery(recovery.clone(), "regular", true, true)
    stale_code = stale.outcome.code()
}
assert "${outcome}:${mutations}:${index_join}:${macs}:${label_ops}:${state_version}:${bstr(stored_ok)}:${stale_code}" == EXPECT
""",
    "recovery.stale_first": """
let cell = @P@.app_sync_memory_cell()
defer std.sync.Shared.release_mutex(move cell)
let outcome = ""
let held: u64 = 0
let offered: u64 = 0
provide {
    @P@.AppStateKeys.Fixed(keys9i()),
    @P@.AppSyncStore.Memory(cell.share()),
} {
    let state = @P@.hash_state_new()
    state.version = 20
    state.bootstrapped = true
    @P@.AppSyncStore.set_version("regular_low", state.clone())?
    let bad_stale = recovery9i("regular_low", 20, [])
    bad_stale.collection_lthash = Option.None
    let stale = @P@.apply_snapshot_recovery(bad_stale.clone(), "regular_low", true, true)
    outcome = stale.outcome.code()
    match stale.outcome.clone() {
        @P@.RecoveryOutcome.Stale { held: h, offered: o } => {
            held = h
            offered = o
        },
        _ => {},
    }
}
assert "${outcome}:${held}:${offered}:${bstr(@P@.snapshot_is_stale(0, 0))}" == EXPECT
""",
    "recovery.refusals": """
let cell = @P@.app_sync_memory_cell()
defer std.sync.Shared.release_mutex(move cell)
let mismatch = ""
let no_name = ""
let no_version = ""
let short_hash = ""
let unknown_key = ""
provide {
    @P@.AppStateKeys.Fixed(keys9i()),
    @P@.AppSyncStore.Memory(cell.share()),
} {
    mismatch = ostr(@P@.apply_snapshot_recovery(recovery9i("regular", 30, []), "regular_low", true, true).error_code.clone())
    no_name = ostr(@P@.apply_snapshot_recovery(@P@.empty_snapshot_recovery(), "regular_low", true, true).error.clone())
    let missing_version = recovery9i("regular_low", 30, [])
    missing_version.version = Option.None
    no_version = ostr(@P@.apply_snapshot_recovery(missing_version.clone(), "regular_low", true, true).error_code.clone())
    let bad_hash = recovery9i("regular_low", 30, [])
    bad_hash.collection_lthash = Option.Some([1, 2, 3])
    short_hash = ostr(@P@.apply_snapshot_recovery(bad_hash.clone(), "regular_low", true, true).error.clone())
    let unknown = recovery9i("regular_low", 30, [
        record9i(["archive", "1@s.whatsapp.net"], [8, 1], std.bytes.of_str("zz"), 6),
    ])
    let refused = @P@.apply_snapshot_recovery(unknown.clone(), "regular_low", true, true)
    unknown_key = "${ostr(refused.error_code.clone())}:${ostr(refused.error.clone())}"
}
assert "${mismatch}|${no_name}|${no_version}|${short_hash}|${unknown_key}" == EXPECT
""",
    "recovery.winner_retired": """
let cell = @P@.app_sync_memory_cell()
defer std.sync.Shared.release_mutex(move cell)
let retired_code = ""
let nothing_written = false
let applied_code = ""
let mutations: u64 = 0
let first_mac: u64 = 0
let second_mac: u64 = 0
let empty_code = ""
let bad_code = ""
let late_code = ""
let held_version: u64 = 0
provide {
    @P@.AppStateKeys.Fixed(keys9i()),
    @P@.AppSyncStore.Memory(cell.share()),
} {
    let duplicate = recovery9i("regular_low", 5, [
        record9i(["archive", "1@s.whatsapp.net"], [8, 1], std.bytes.of_str("k1"), 6),
        record9i(["archive", "1@s.whatsapp.net"], [8, 2], std.bytes.of_str("k1"), 7),
        record9i(["archive", "1@s.whatsapp.net"], [8, 3], std.bytes.of_str("k2"), 8),
    ])
    let retired = @P@.apply_snapshot_recovery(duplicate.clone(), "regular_low", false, true)
    retired_code = retired.outcome.code()
    nothing_written = @P@.AppSyncStore.get_version("regular_low")?.is_none()
    let applied = @P@.apply_snapshot_recovery(duplicate.clone(), "regular_low", true, true)
    applied_code = applied.outcome.code()
    mutations = applied.mutations.len()
    first_mac = applied.mutations[0].value_mac[0].to_u64()
    second_mac = applied.mutations[1].value_mac[0].to_u64()
    let empty_index = record9i(["archive"], [8, 1], std.bytes.of_str("k1"), 6)
    empty_index.value.index = Option.Some(std.bytes.of_str("[]"))
    empty_code = ostr(@P@.apply_snapshot_recovery(recovery9i("regular_low", 6, [empty_index.clone()]), "regular_low", true, true).error_code.clone())
    let bad_index = record9i(["archive"], [8, 1], std.bytes.of_str("k1"), 6)
    bad_index.value.index = Option.Some(std.bytes.of_str("not json"))
    bad_code = ostr(@P@.apply_snapshot_recovery(recovery9i("regular_low", 6, [bad_index.clone()]), "regular_low", true, true).error_code.clone())
    let late = @P@.apply_snapshot_recovery(recovery9i("regular_low", 6, [
        record9i(["archive", "2@s.whatsapp.net"], [8, 1], std.bytes.of_str("k1"), 6),
    ]), "regular_low", true, false)
    late_code = late.outcome.code()
    match @P@.AppSyncStore.get_version("regular_low")? {
        Option.Some(state) => { held_version = state.version },
        Option.None => {},
    }
}
assert "${retired_code}:${bstr(nothing_written)}:${applied_code}:${mutations}:${first_mac}:${second_mac}:${empty_code}:${bad_code}:${late_code}:${held_version}" == EXPECT
""",
}


def gen_check_9i(case, expect):
    body = BODIES.get(case["kind"])
    if body is None:
        return None
    return body.strip().replace("@P@", P).replace("EXPECT", expect)
