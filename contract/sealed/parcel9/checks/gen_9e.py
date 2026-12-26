"""Slice 9e sealed-check bodies: external blob download and
key-request IQ transport. Append-only after P9-560.
"""

P = "parcel9_appstate"

PRELUDE_9E = f"""
priv fn key9e() -> Vec<u8> {{
    let key: Vec<u8> = []
    for i in 0..32 {{
        key.push((i + 1).to_u8())
    }}
    key
}}
priv fn ref9e(plaintext: Vec<u8>) -> ({P}.ExternalBlobReference, {P}.BlobSealed) {{
    let sealed = {P}.blob_seal_plaintext(plaintext.clone(), key9e())
    let reference = {P}.ExternalBlobReference {{
        media_key: Option.Some(key9e()),
        direct_path: Option.Some("/v/t62/blob.enc?ccb=11-4"),
        handle: Option.None,
        file_size_bytes: Option.Some(sealed.body.len()),
        file_sha256: Option.Some(sealed.file_sha256.clone()),
        file_enc_sha256: Option.Some(sealed.file_enc_sha256.clone()),
    }}
    (reference, sealed)
}}
priv fn plan_code9e(reference: {P}.ExternalBlobReference) -> str {{
    try {{
        let _plan = {P}.blob_plan_default(reference.clone())?
        "ok"
    }} catch {{
        e => e.code()
    }}
}}
priv fn verify_code9e(plan: {P}.BlobPlan, body: Vec<u8>) -> str {{
    try {{
        let _plain = {P}.blob_verify_and_decrypt(plan.clone(), body.clone())?
        "ok"
    }} catch {{
        e => e.code()
    }}
}}
"""


def gen_check_9e(case, expect):
    kind = case["kind"]
    if kind == "blob.plan_url":
        body = (
            f"let reference = {P}.ExternalBlobReference {{\n"
            "        media_key: Option.Some(key9e()),\n"
            '        direct_path: Option.Some("/v/t62/blob.enc?ccb=11-4"),\n'
            "        handle: Option.None, file_size_bytes: Option.None,\n"
            f"        file_sha256: Option.Some(hexv(\"{'01' * 32}\")),\n"
            f"        file_enc_sha256: Option.Some(hexv(\"{'02' * 32}\")),\n"
            "    }\n"
            f"    let plan = {P}.blob_plan_default(reference.clone())?\n"
            '    assert "${plan.urls[0]}|${plan.urls[1]}|${plan.cap}" == '
            + expect
        )
    elif kind == "blob.plan_refusals":
        body = (
            "    let pair = ref9e([1, 2, 3])\n"
            "    let missing = pair.0.clone()\n"
            "    missing.media_key = Option.None\n"
            "    let short = pair.0.clone()\n"
            "    short.file_sha256 = Option.Some([1])\n"
            "    let huge = pair.0.clone()\n"
            f"    huge.file_size_bytes = Option.Some({P}.BLOB_MAX_BYTES + 1)\n"
            "    let evil = pair.0.clone()\n"
            '    evil.direct_path = Option.Some("https://evil.example/x")\n'
            "    let frag = pair.0.clone()\n"
            '    frag.direct_path = Option.Some("/v/x#frag")\n'
            "    let token = pair.0.clone()\n"
            '    token.direct_path = Option.Some("/v/x?token=abc")\n'
            "    let dot = pair.0.clone()\n"
            '    dot.direct_path = Option.Some("/v/../x")\n'
            "    let plain_http = pair.0.clone()\n"
            '    plain_http.direct_path = '
            'Option.Some("http://mmg.whatsapp.net/v/x")\n'
            '    assert "${plan_code9e(missing)}:${plan_code9e(short)}'
            ':${plan_code9e(huge)}:${plan_code9e(evil)}'
            ':${plan_code9e(frag)}:${plan_code9e(token)}'
            ':${plan_code9e(dot)}:${plan_code9e(plain_http)}" == '
            + expect
        )
    elif kind == "blob.integrity":
        body = (
            "    let pair = ref9e([10, 20, 30, 40])\n"
            f"    let plan = {P}.blob_plan_default(pair.0.clone())?\n"
            f"    assert {P}.blob_verify_and_decrypt(plan.clone(), "
            "pair.1.body.clone())? == [10, 20, 30, 40]\n"
            "    let tampered = pair.1.body.clone()\n"
            "    tampered[0] = tampered[0] ^ 1\n"
            "    let wrong = pair.0.clone()\n"
            "    wrong.file_sha256 = "
            "Option.Some(std.crypto.sha256([0]).to_vec())\n"
            f"    let wrong_plan = {P}.blob_plan_default(wrong.clone())?\n"
            "    let sized = pair.0.clone()\n"
            "    sized.file_size_bytes = Option.Some(pair.1.body.len() + 1)\n"
            f"    let sized_plan = {P}.blob_plan_default(sized.clone())?\n"
            '    assert "${verify_code9e(plan.clone(), tampered.clone())}'
            ':${verify_code9e(wrong_plan.clone(), pair.1.body.clone())}'
            ':${verify_code9e(sized_plan.clone(), pair.1.body.clone())}" == '
            + expect
        )
    elif kind == "blob.integrity_mac":
        body = (
            "    let pair = ref9e([5, 6, 7])\n"
            "    let bad_mac = pair.1.body.clone()\n"
            "    bad_mac[bad_mac.len() - 1] = "
            "bad_mac[bad_mac.len() - 1] ^ 1\n"
            "    let reference = pair.0.clone()\n"
            "    reference.file_enc_sha256 = "
            "Option.Some(std.crypto.sha256(bad_mac.clone()).to_vec())\n"
            f"    let plan = {P}.blob_plan_default(reference.clone())?\n"
            "    let short_ref = pair.0.clone()\n"
            "    short_ref.file_size_bytes = Option.Some(3)\n"
            "    short_ref.file_enc_sha256 = "
            "Option.Some(std.crypto.sha256([1, 2, 3]).to_vec())\n"
            f"    let short_plan = {P}.blob_plan_default(short_ref.clone())?\n"
            '    assert "${verify_code9e(plan.clone(), bad_mac.clone())}'
            ':${verify_code9e(short_plan.clone(), [1, 2, 3])}" == '
            + expect
        )
    elif kind == "blob.decode_forms":
        body = (
            f"    let snapshot = {P}.empty_snapshot()\n"
            "    snapshot.version_present = true\n"
            "    snapshot.version = Option.Some(7)\n"
            "    snapshot.mac = Option.Some([1, 2, 3])\n"
            "    snapshot.key_id_present = true\n"
            "    snapshot.key_id = Option.Some([9])\n"
            f"    let snap_bytes = {P}.encode_syncd_snapshot(snapshot.clone())?\n"
            "    let snap_pair = ref9e(snap_bytes.clone())\n"
            f"    let snap_plan = {P}.blob_plan_default(snap_pair.0.clone())?\n"
            f"    let decoded_snap = {P}.blob_decode_snapshot("
            "snap_plan.clone(), snap_pair.1.body.clone())?\n"
            f"    let mutation = {P}.empty_mutation()\n"
            "    mutation.operation = Option.Some(0)\n"
            f"    let mut_bytes = {P}.encode_syncd_mutation(mutation.clone())?\n"
            "    let wrapped: Vec<u8> = [10, mut_bytes.len().to_u8()]\n"
            "    for byte in mut_bytes.clone() {\n"
            "        wrapped.push(byte)\n"
            "    }\n"
            "    let mut_pair = ref9e(wrapped.clone())\n"
            f"    let mut_plan = {P}.blob_plan_default(mut_pair.0.clone())?\n"
            f"    let decoded_muts = {P}.blob_decode_mutations("
            "mut_plan.clone(), mut_pair.1.body.clone())?\n"
            "    let bad_pair = ref9e([16, 1])\n"
            f"    let bad_plan = {P}.blob_plan_default(bad_pair.0.clone())?\n"
            "    let refused = try {\n"
            f"        let _m = {P}.blob_decode_mutations("
            "bad_plan.clone(), bad_pair.1.body.clone())?\n"
            '        "ok"\n'
            "    } catch {\n"
            "        e => e.code()\n"
            "    }\n"
            '    assert "${decoded_snap.version.clone() ?? 0}'
            ':${decoded_muts.len()}:${decoded_muts[0].operation.clone() ?? 9}'
            ':${refused}" == '
            + expect
        )
    elif kind == "blob.download_walk":
        body = (
            "    let pair = ref9e([7, 7, 7, 7])\n"
            f"    let plan = {P}.blob_plan_default(pair.0.clone())?\n"
            f"    let cell = {P}.blob_script_cell([\n"
            f'        {P}.blob_step_transport("down"),\n'
            f"        {P}.blob_step_status_retry_after(503, 5000),\n"
            f"        {P}.blob_step_ok(pair.1.body.clone()),\n"
            "    ])\n"
            "    defer std.sync.Shared.release_mutex(move cell)\n"
            f"    provide {{ {P}.BlobFetch.Scripted(cell.share()) }} {{\n"
            f"        let report = {P}.blob_download(plan.clone(), "
            f"{P}.blob_cache_new(), 1000, Option.None, false)\n"
            '        assert "${report.outcome.code()}'
            ':${report.attempts.len()}:${report.attempts[0].host}'
            ':${report.attempts[1].host}:${report.delays_ms[0]}'
            ':${report.delays_ms[1]}:${report.plaintext.is_some()}" == '
            + expect
            + "\n        let state = cell.with_mutex { mut s => s.clone() }\n"
            "        assert state.caps == [plan.cap, plan.cap, plan.cap]\n"
            "        assert state.urls[0] == plan.urls[0]\n"
            "        assert state.urls[1] == plan.urls[1]\n"
            "    }"
        )
    elif kind == "blob.download_stops":
        body = (
            "    let pair = ref9e([1, 1, 1])\n"
            f"    let plan = {P}.blob_plan_default(pair.0.clone())?\n"
            "    let outcomes: Vec<str> = []\n"
            f"    let steps = [{P}.blob_step_status(401), "
            f"{P}.blob_step_status(401), {P}.blob_step_status(404), "
            f"{P}.blob_step_status(429), {P}.blob_step_over_cap()]\n"
            "    for i in 0..steps.len() {\n"
            f"        let cell = {P}.blob_script_cell([steps[i].clone()])\n"
            f"        provide {{ {P}.BlobFetch.Scripted(cell.share()) }} {{\n"
            f"            let report = {P}.blob_download(plan.clone(), "
            f"{P}.blob_cache_new(), 0, Option.None, i == 1)\n"
            "            outcomes.push(report.outcome.code())\n"
            "            outcomes.push(\"${report.attempts.len()}\")\n"
            "        }\n"
            "        std.sync.Shared.release_mutex(move cell)\n"
            "    }\n"
            '    assert "${outcomes[0]}:${outcomes[1]}:${outcomes[2]}'
            ':${outcomes[3]}:${outcomes[4]}:${outcomes[5]}'
            ':${outcomes[6]}:${outcomes[7]}:${outcomes[8]}'
            ':${outcomes[9]}" == '
            + expect
        )
    elif kind == "blob.budget_deadline":
        body = (
            "    let pair = ref9e([2, 2])\n"
            f"    let plan = {P}.blob_plan_default(pair.0.clone())?\n"
            f"    let steps: Vec<{P}.BlobScriptStep> = []\n"
            "    for _i in 0..12 {\n"
            f"        steps.push({P}.blob_step_status(503))\n"
            "    }\n"
            f"    let cell = {P}.blob_script_cell(steps.clone())\n"
            "    defer std.sync.Shared.release_mutex(move cell)\n"
            f"    provide {{ {P}.BlobFetch.Scripted(cell.share()) }} {{\n"
            f"        let report = {P}.blob_download(plan.clone(), "
            f"{P}.blob_cache_new(), 0, Option.None, false)\n"
            f"        let cell2 = {P}.blob_script_cell(["
            f"{P}.blob_step_status(503), "
            f"{P}.blob_step_ok(pair.1.body.clone())])\n"
            f"        provide {{ {P}.BlobFetch.Scripted(cell2.share()) }} {{\n"
            f"            let cut = {P}.blob_download(plan.clone(), "
            f"{P}.blob_cache_new(), 0, Option.Some(500), false)\n"
            '            assert "${report.outcome.code()}'
            ':${report.attempts.len()}:${report.delays_ms.len()}'
            ':${report.delays_ms[0]}:${report.delays_ms[6]}'
            ':${cut.outcome.code()}:${cut.attempts.len()}" == '
            + expect
            + "\n        }\n"
            "        std.sync.Shared.release_mutex(move cell2)\n"
            "    }"
        )
    elif kind == "blob.cache":
        body = (
            f"    let cache = {P}.blob_cache_with_limits(2, 10, 1000)\n"
            "    let cache = cache.insert([1], [1, 1, 1], 0)\n"
            "    let cache = cache.insert([2], [2, 2, 2], 10)\n"
            "    let cache = cache.insert([3], [3, 3, 3], 20)\n"
            "    let pair = ref9e([4, 4, 4])\n"
            f"    let plan = {P}.blob_plan_default(pair.0.clone())?\n"
            f"    let cell = {P}.blob_script_cell(["
            f"{P}.blob_step_ok(pair.1.body.clone())])\n"
            "    defer std.sync.Shared.release_mutex(move cell)\n"
            f"    provide {{ {P}.BlobFetch.Scripted(cell.share()) }} {{\n"
            f"        let first = {P}.blob_download(plan.clone(), "
            f"{P}.blob_cache_new(), 0, Option.None, false)\n"
            f"        let hit = {P}.blob_download(plan.clone(), "
            "first.cache.clone(), 10, Option.None, false)\n"
            '        assert "${cache.entries.len()}'
            ':${cache.lookup([1], 30).plaintext.is_none()}'
            ':${cache.lookup([3], 30).plaintext.is_some()}'
            ':${cache.lookup([3], 2000).plaintext.is_none()}'
            ':${hit.outcome.code()}:${hit.attempts.len()}'
            ':${hit.cache.hits}" == '
            + expect
            + "\n    }"
        )
    elif kind == "key.peers_node":
        body = (
            f"    assert {P}.key_request_peer_devices([3, 1, 3, 2], 2, 0)"
            " == Option.Some([1, 3])\n"
            f"    let request = {P}.key_request_new("
            '"req-1", "5511", [2, 1], 0, 0, [[7], [8], [7]], 1000)?\n'
            f"    let node = {P}.key_request_node("
            "request.clone(), request.peers[0].clone())\n"
            "    let empty = try {\n"
            f'        let _r = {P}.key_request_new("r", "5511", [1], 0, 0, [], 0)?\n'
            '        "ok"\n'
            "    } catch {\n"
            "        e => e.code()\n"
            "    }\n"
            "    let no_peers = try {\n"
            f'        let _r = {P}.key_request_new("r", "5511", [], 0, 0, [[7]], 0)?\n'
            '        "ok"\n'
            "    } catch {\n"
            "        e => e.code()\n"
            "    }\n"
            '    assert "${node.tag}:${parcel9_appstate.node_attr(node.clone(), "xmlns") ?? ""}'
            ':${parcel9_appstate.node_attr(node.clone(), "type") ?? ""}'
            ':${parcel9_appstate.node_attr(node.clone(), "to") ?? ""}'
            ':${parcel9_appstate.node_children(node.clone()).len()}'
            ':${request.key_ids.len()}:${request.deadline_ms}'
            ':${empty}:${no_peers}" == '
            + expect
        )
    elif kind == "key.dedup":
        body = (
            f"    let request = {P}.key_request_new("
            '"req-1", "5511", [1], 0, 0, [[7]], 1000)?\n'
            f"    let admitted = {P}.key_request_admit("
            f"{P}.key_request_state_new(), request.clone(), 1000)\n"
            f"    let again = {P}.key_request_admit("
            "admitted.state.clone(), request.clone(), 2000)\n"
            f"    let later_req = {P}.key_request_new("
            f'"req-2", "5511", [1], 0, 0, [[7]], '
            f"1000 + {P}.KEY_REQUEST_DEDUP_MS)?\n"
            f"    let later = {P}.key_request_admit("
            f"admitted.state.clone(), later_req.clone(), "
            f"1000 + {P}.KEY_REQUEST_DEDUP_MS)\n"
            '    assert "${admitted.admission.code()}'
            ':${again.admission.code()}:${later.admission.code()}" == '
            + expect
        )
    elif kind == "key.correlation":
        body = (
            f"    let request = {P}.key_request_new("
            '"req-1", "5511", [1, 2], 0, 0, [[7], [8]], 0)?\n'
            f"    let admitted = {P}.key_request_admit("
            f"{P}.key_request_state_new(), request.clone(), 0)\n"
            "    let peer1 = request.peers[0].clone()\n"
            f"    let wrong = {P}.key_request_correlate(admitted.state.clone(), "
            f'{P}.KeyResponse {{ id: "other", peer: peer1.clone(), '
            f"kind: {P}.KeyResponseKind.Keys([[7]]) }}, 10)\n"
            f"    let stranger = {P}.key_request_correlate("
            "admitted.state.clone(), "
            f'{P}.KeyResponse {{ id: "req-1", '
            f'peer: {P}.KeyPeer {{ user: "5511", device: 9 }}, '
            f"kind: {P}.KeyResponseKind.Keys([[7]]) }}, 10)\n"
            f"    let late = {P}.key_request_correlate(admitted.state.clone(), "
            f'{P}.KeyResponse {{ id: "req-1", peer: peer1.clone(), '
            f"kind: {P}.KeyResponseKind.Keys([[7]]) }}, "
            f"{P}.KEY_REQUEST_TIMEOUT_MS + 1)\n"
            f"    let first = {P}.key_request_correlate(admitted.state.clone(), "
            f'{P}.KeyResponse {{ id: "req-1", peer: peer1.clone(), '
            f"kind: {P}.KeyResponseKind.Keys([[7], [99]]) }}, 10)\n"
            f"    let duplicate = {P}.key_request_correlate(first.state.clone(), "
            f'{P}.KeyResponse {{ id: "req-1", peer: peer1.clone(), '
            f"kind: {P}.KeyResponseKind.Keys([[8]]) }}, 20)\n"
            '    assert "${wrong.outcome.code()}:${stranger.outcome.code()}'
            ':${late.outcome.code()}:${first.outcome.code()}'
            ':${duplicate.outcome.code()}'
            f':${{{P}.key_request_missing(first.state.clone(), '
            '[[7], [8]]).len()}" == '
            + expect
        )
    elif kind == "key.rotation":
        body = (
            f"    let request = {P}.key_request_new("
            '"req-1", "5511", [1, 2], 0, 0, [[7], [8]], 0)?\n'
            f"    let admitted = {P}.key_request_admit("
            f"{P}.key_request_state_new(), request.clone(), 0)\n"
            f"    let first = {P}.key_request_correlate(admitted.state.clone(), "
            f'{P}.KeyResponse {{ id: "req-1", '
            "peer: request.peers[0].clone(), "
            f"kind: {P}.KeyResponseKind.Keys([[7]]) }}, 10)\n"
            f"    let rotated = {P}.key_request_new("
            '"req-2", "5511", [1, 2], 0, 0, [[8], [9]], 30)?\n'
            f"    let superseded = {P}.key_request_admit("
            "first.state.clone(), rotated.clone(), 30)\n"
            f"    let stale = {P}.key_request_correlate("
            "superseded.state.clone(), "
            f'{P}.KeyResponse {{ id: "req-1", '
            "peer: request.peers[1].clone(), "
            f"kind: {P}.KeyResponseKind.Keys([[8]]) }}, 40)\n"
            '    assert "${superseded.admission.code()}'
            ':${superseded.state.generation}:${stale.outcome.code()}'
            f':${{{P}.key_request_missing(superseded.state.clone(), '
            '[[7], [8], [9]]).len()}" == '
            + expect
        )
    elif kind == "key.dispatch":
        body = (
            f"    let request = {P}.key_request_new("
            '"req-1", "5511", [1, 2], 0, 0, [[7], [8]], 0)?\n'
            f"    let cell = {P}.key_script_cell([\n"
            f'        {P}.key_step_keys("req-1", '
            "request.peers[0].clone(), [[7]]),\n"
            f'        {P}.key_step_transport("timeout"),\n'
            "    ])\n"
            "    defer std.sync.Shared.release_mutex(move cell)\n"
            f"    provide {{ {P}.KeyRequestIq.Scripted(cell.share()) }} {{\n"
            f"        let report = {P}.key_request_dispatch("
            f"{P}.key_request_state_new(), request.clone(), 0)\n"
            "        let sent = cell.with_mutex { mut s => s.clone() }\n"
            '        assert "${report.outcomes[0]}:${report.outcomes[1]}'
            ':${report.delivery.code()}:${report.missing.len()}'
            ':${sent.sent_ids[0]}:${sent.sent_tos[1]}'
            ':${sent.sent_key_counts[0]}:${sent.sent_timeouts[0]}" == '
            + expect
            + "\n    }"
        )
    elif kind == "key.delivery_expiry":
        body = (
            f"    let request = {P}.key_request_new("
            '"req-1", "5511", [1, 2], 0, 0, [[7]], 0)?\n'
            f"    let admitted = {P}.key_request_admit("
            f"{P}.key_request_state_new(), request.clone(), 0)\n"
            f"    let expired = {P}.key_request_expire("
            f"admitted.state.clone(), {P}.KEY_REQUEST_TIMEOUT_MS)\n"
            f"    let fatal = {P}.key_request_correlate("
            "admitted.state.clone(), "
            f'{P}.KeyResponse {{ id: "req-1", '
            "peer: request.peers[0].clone(), "
            f"kind: {P}.KeyResponseKind.Error {{ code: 404, "
            'text: "gone", backoff_ms: Option.Some(7200000) } }, 10)\n'
            '    assert "${expired.timed_out}'
            f':${{{P}.key_request_delivery(expired.state.clone()).code()}}'
            f':${{{P}.key_request_delivery(expired.state.clone()).message()}}'
            ':${fatal.outcome.code()}" == '
            + expect
        )
    elif kind == "key.partial_retry":
        body = (
            f"    let request = {P}.key_request_new("
            '"req-1", "5511", [1, 2], 0, 0, [[7], [8]], 0)?\n'
            f"    let cell = {P}.key_script_cell([\n"
            f'        {P}.key_step_keys("req-1", '
            "request.peers[0].clone(), [[7]]),\n"
            f'        {P}.key_step_error("req-1", '
            'request.peers[1].clone(), 500, "later"),\n'
            "    ])\n"
            "    defer std.sync.Shared.release_mutex(move cell)\n"
            f"    provide {{ {P}.KeyRequestIq.Scripted(cell.share()) }} {{\n"
            f"        let report = {P}.key_request_dispatch("
            f"{P}.key_request_state_new(), request.clone(), 0)\n"
            f"        let early = {P}.key_request_new("
            '"req-2", "5511", [1, 2], 0, 0, [[8]], 100)?\n'
            f"        let refused = {P}.key_request_admit_retry("
            "report.state.clone(), early.clone(), 100)\n"
            f"        let retry = {P}.key_request_new("
            f'"req-3", "5511", [1, 2], 0, 0, [[7], [8]], '
            f"{P}.KEY_REQUEST_PARTIAL_RETRY_MS)?\n"
            f"        let admitted = {P}.key_request_admit_retry("
            f"report.state.clone(), retry.clone(), "
            f"{P}.KEY_REQUEST_PARTIAL_RETRY_MS)\n"
            "        let pending_keys = match admitted.state.pending.clone() {\n"
            "            Option.Some(pending) => pending.key_ids.len(),\n"
            "            Option.None => 0,\n"
            "        }\n"
            '        assert "${report.delivery.code()}'
            ':${refused.admission.code()}:${admitted.admission.code()}'
            ':${pending_keys}" == '
            + expect
            + "\n    }"
        )
    else:
        return None
    return body


if __name__ == "__main__":
    print("gen_9e: slice 9e check bodies (imported by run_checks)")
