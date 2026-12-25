#!/usr/bin/env python3
"""Harness generation for parcel 10 slice 10j checks.

Imported by run_checks.py; kinds are prefixed `10j.`. Fixture data
is fixtures/response_history_mediaconn_checkout.json. fx_opt_str
and fx_vec_hex come from the run_checks prelude in the same
harness.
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


def bytes_lit(hexs) -> str:
    data = bytes.fromhex(hexs) if hexs else b""
    return "[" + ", ".join(str(x) for x in data) + "]"


def opt_u64_expr(expr) -> str:
    return (f'match {expr} {{ Option.Some(v) => "${{v}}", '
            f'Option.None => "<none>" }}')


def opt_i64_expr(expr) -> str:
    return (f'match {expr} {{ Option.Some(v) => "${{v}}", '
            f'Option.None => "<none>" }}')


def opt_bool_expr(expr) -> str:
    return (f'match {expr} {{ Option.Some(v) => "${{v}}", '
            f'Option.None => "<none>" }}')


def gen_json(fx, kind, case):
    j = fx["json"]
    if kind == "10j.json_render":
        c = j["render"][case]
        return [f"let value = {P}.json_parse({P}.bytes_of_str({q(c['input'])}))?",
                f"assert {P}.json_render(value) == {q(c['want'])}"]
    if kind == "10j.json_invalid":
        c = j["invalid"][case]
        return [f"let outcome = try {{ let _v = {P}.json_parse({P}.bytes_of_str({q(c)}))?; \"ok\" }} catch {{ e => {P}.ResponseJsonError.code(e) }}",
                'assert outcome == "InvalidJson"']
    if kind == "10j.json_number":
        c = j["numbers"][case]
        return [
            f"let value = {P}.JsonValue.Number({q(c['raw'])})",
            f"let summary = \"i64=\"",
            f"summary.push({opt_i64_expr(f'{P}.json_number_as_i64(value.clone())')})",
            'summary.push(" u64=")',
            f"summary.push({opt_u64_expr(f'{P}.json_number_as_u64(value)')})",
            f"assert summary == {q('i64=' + ('<none>' if c['i64'] is None else str(c['i64'])) + ' u64=' + ('<none>' if c['u64'] is None else str(c['u64'])))}",
        ]
    if kind == "invariant.10j.json_roundtrip":
        return [
            f"let value = {P}.json_parse({P}.bytes_of_str({q(chr(123)+chr(34)+'b'+chr(34)+':[1,'+chr(123)+chr(34)+'x'+chr(34)+':true'+chr(125)+'],'+chr(34)+'a'+chr(34)+':'+chr(34)+chr(92)+'u00e9'+chr(34)+chr(125))}))?",
            f"let rendered = {P}.json_render(value)",
            f"let again = {P}.json_parse({P}.bytes_of_str(rendered.clone()))?",
            f"assert {P}.json_render(again) == rendered",
        ]
    return None


def gen_registration(fx, kind, case):
    r = fx["registration"]
    if kind == "10j.reg_parse":
        c = r["parse"][case]
        lines = [
            f"let parsed = {P}.registration_response_parse({P}.bytes_of_str({q(c['input'])}))?",
            "let model = parsed.model.clone()",
            'let summary = "status="',
            f"summary.push(match model.status.clone() {{ Option.Some(s) => {P}.RegistrationResponseStatus.code(s), Option.None => \"<none>\" }})",
            'summary.push(";wire=")',
            f"summary.push(match model.status.clone() {{ Option.Some(s) => {P}.RegistrationResponseStatus.wire(s), Option.None => \"<none>\" }})",
            'summary.push(";reason=")',
            "summary.push(fx_opt_str(model.reason.clone()))",
            'summary.push(";login=")',
            "summary.push(fx_opt_str(model.login.clone()))",
            'summary.push(";img=")',
            'summary.push(match parsed.challenge_image.clone() { Option.Some(v) => "${v.len()}", Option.None => "<none>" })',
            'summary.push(";aud=")',
            'summary.push(match parsed.challenge_audio.clone() { Option.Some(v) => "${v.len()}", Option.None => "<none>" })',
            'summary.push(";waits=")',
            "for i in 0..model.waits.entries.len() {",
            "    if i != 0 { summary.push(\",\") }",
            "    summary.push(\"${model.waits.entries[i].0}:${model.waits.entries[i].1}\")",
            "}",
            'summary.push(";retry=")',
            f"summary.push({opt_i64_expr('model.retry_after')})",
            'summary.push(";hints=")',
            "let hint_text = match model.delivery_hints.clone() {",
            f"    Option.Some(h) => {{ let text = {opt_u64_expr('h.code_length')}; text.push(\",\"); text.push(fx_opt_str(h.flash_filter.clone())); text.push(\",\"); text.push(fx_opt_str(h.flash_prefix.clone())); text.push(\",\"); text.push(fx_opt_str(h.flash_country_code.clone())); text.push(\",\"); text.push({opt_u64_expr('h.flash_timeout_seconds')}); text }},",
            "    Option.None => \"<none>\",",
            "}",
            "summary.push(hint_text)",
            'summary.push(";blocked=${model.blocked}")',
            'summary.push(";unknown=")',
            "for i in 0..parsed.unknown.len() {",
            "    if i != 0 { summary.push(\",\") }",
            "    summary.push(parsed.unknown[i].0.clone())",
            "}",
            'summary.push(";paa=")',
            "summary.push(fx_opt_str(model.paa_pending.clone()))",
            'summary.push(";decision=")',
            f"summary.push({P}.RegistrationResponseDecision.code({P}.registration_response_decision(model.clone(), {P}.RegistrationEndpointPath.{c['endpoint']})))",
            'summary.push(";wait_hint=")',
            f"summary.push({opt_i64_expr(f'{P}.registration_response_wait_hint_seconds(model, Option.None)')})",
            f"assert summary == {q(c['want'])}",
        ]
        return lines
    if kind == "10j.reg_error":
        c = r["errors"][case]
        return [
            f"let outcome = try {{ let _v = {P}.registration_response_parse({P}.bytes_of_str({q(c['input'])}))?; \"ok\" }} catch {{ e => match e {{ {P}.RegistrationWireError.InvalidResponseField(field) => \"InvalidResponseField:${{field}}\", _ => {P}.RegistrationWireError.code(e) }} }}",
            f"assert outcome == {q(c['want'])}",
        ]
    return None


def gen_upload(fx, kind, case):
    u = fx["upload"]
    if kind == "10j.upload_raw":
        c = u["raw"][case]
        return [
            f"let raw = {P}.raw_upload_response_parse_strict({P}.bytes_of_str({q(c['input'])}))?",
            f"assert \"${{raw.url}}:${{raw.direct_path}}\" == {q(c['want'])}",
        ]
    if kind == "10j.upload_raw_error":
        c = u["raw_errors"][case]
        return [
            f"let outcome = try {{ let _v = {P}.raw_upload_response_parse_strict({P}.bytes_of_str({q(c['input'])}))?; \"ok\" }} catch {{ e => match e {{ {P}.ResponseJsonError.MissingField(field) => \"MissingField:${{field}}\", {P}.ResponseJsonError.DuplicateField(field) => \"DuplicateField:${{field}}\", {P}.ResponseJsonError.InvalidField(field) => \"InvalidField:${{field}}\", _ => {P}.ResponseJsonError.code(e) }} }}",
            f"assert outcome == {q(c['want'])}",
        ]
    if kind == "10j.upload_progress":
        c = u["progress"][case]
        return [
            f"let result = {P}.parse_upload_progress_json({c['status']}, {P}.bytes_of_str({q(c['input'])}), {c['total']})",
            f"let summary = match result {{ {P}.UploadExistsResult.Complete(url, path) => \"Complete:${{url}}:${{path}}\", {P}.UploadExistsResult.Resume(offset) => \"Resume:${{offset}}\", {P}.UploadExistsResult.NotFound => \"NotFound\" }}",
            f"assert summary == {q(c['want'])}",
        ]
    return None


def gen_history(fx, kind, case):
    h = fx["history"]
    if kind == "10j.history_conversation":
        c = h["conversations"][case]
        lines = [
            f"let conv = {P}.history_conversation_typed_decode({bytes_lit(c['hex'])})?",
            'let summary = "id=${conv.id};orders="',
            "for i in 0..conv.messages.len() {",
            "    if i != 0 { summary.push(\",\") }",
            f"    summary.push({opt_u64_expr('conv.messages[i].msg_order_id')})",
            "}",
            'summary.push(";unread=")',
            f"summary.push({opt_u64_expr('conv.unread_count')})",
            'summary.push(";archived=")',
            f"summary.push({opt_bool_expr('conv.archived')})",
            'summary.push(";name=")',
            "summary.push(fx_opt_str(conv.name.clone()))",
            'summary.push(";tc=")',
            'summary.push(match conv.tc_token.clone() { Option.Some(v) => "${v.len()}", Option.None => "<none>" })',
            'summary.push(";tc_ts=")',
            f"summary.push({opt_u64_expr('conv.tc_token_timestamp')})",
            'summary.push(";pn=")',
            "summary.push(fx_opt_str(conv.pn_jid.clone()))",
            'summary.push(";lid=")',
            "summary.push(fx_opt_str(conv.lid_jid.clone()))",
            'summary.push(";pinned=")',
            f"summary.push({opt_u64_expr('conv.pinned')})",
            'summary.push(";ephemeral=")',
            f"summary.push({opt_u64_expr('conv.ephemeral_expiration')})",
            'summary.push(";last_ts=")',
            f"summary.push({opt_u64_expr('conv.last_msg_timestamp')})",
            'summary.push(";unknown=${conv.unknown_fields}")',
            f"assert summary == {q(c['want'])}",
        ]
        return lines
    if kind == "10j.history_call":
        c = h["calls"][case]
        lines = [
            f"let call = {P}.history_call_log_typed_decode({bytes_lit(c['hex'])})?",
            'let summary = "result="',
            f"summary.push(match call.call_result {{ Option.Some(v) => {P}.history_call_result_name(v), Option.None => \"<none>\" }})",
            'summary.push(";dnd=")',
            f"summary.push({opt_bool_expr('call.is_dnd_mode')})",
            'summary.push(";duration=")',
            f"summary.push({opt_i64_expr('call.duration')})",
            'summary.push(";start=")',
            f"summary.push({opt_i64_expr('call.start_time')})",
            'summary.push(";incoming=")',
            f"summary.push({opt_bool_expr('call.is_incoming')})",
            'summary.push(";video=")',
            f"summary.push({opt_bool_expr('call.is_video')})",
            'summary.push(";call_id=")',
            "summary.push(fx_opt_str(call.call_id.clone()))",
            'summary.push(";group=")',
            "summary.push(fx_opt_str(call.group_jid.clone()))",
            'summary.push(";participants=")',
            "for i in 0..call.participants.len() {",
            "    if i != 0 { summary.push(\",\") }",
            "    summary.push(fx_opt_str(call.participants[i].user_jid.clone()))",
            "    summary.push(\":\")",
            f"    summary.push(match call.participants[i].call_result {{ Option.Some(v) => {P}.history_call_result_name(v), Option.None => \"<none>\" }})",
            "    summary.push(\":\")",
            "    summary.push(fx_opt_str(call.participants[i].guest_push_name.clone()))",
            "}",
            'summary.push(";type=")',
            f"summary.push({opt_i64_expr('call.call_type')})",
            'summary.push(";unknown=${call.unknown_fields}")',
            f"assert summary == {q(c['want'])}",
        ]
        return lines
    if kind == "10j.history_typed":
        c = h["typed"][case]
        lines = [
            f"let typed = {P}.history_typed_decode({bytes_lit(c['hex'])})?",
            f'let summary = "sync="',
            f"summary.push({P}.history_sync_type_name(typed.sync_type))",
            'summary.push(";sync_raw=${typed.sync_type};convs=")',
            "for i in 0..typed.conversations.len() {",
            "    if i != 0 { summary.push(\",\") }",
            "    summary.push(typed.conversations[i].id.clone())",
            "}",
            'summary.push(";status=${typed.status_v3_messages.len()};chunk=")',
            f"summary.push({opt_u64_expr('typed.chunk_order')})",
            'summary.push(";progress=")',
            f"summary.push({opt_u64_expr('typed.progress')})",
            'summary.push(";pushnames=")',
            "for i in 0..typed.pushnames.len() {",
            "    if i != 0 { summary.push(\",\") }",
            "    summary.push(fx_opt_str(typed.pushnames[i].id.clone()))",
            "    summary.push(\":\")",
            "    summary.push(fx_opt_str(typed.pushnames[i].pushname.clone()))",
            "}",
            'summary.push(";stickers=${typed.recent_stickers.len()};calls=${typed.call_log_records.len()};mappings=")',
            "for i in 0..typed.phone_number_to_lid_mappings.len() {",
            "    if i != 0 { summary.push(\",\") }",
            "    summary.push(fx_opt_str(typed.phone_number_to_lid_mappings[i].pn_jid.clone()))",
            "    summary.push(\">\")",
            "    summary.push(fx_opt_str(typed.phone_number_to_lid_mappings[i].lid_jid.clone()))",
            "}",
            'summary.push(";nonce=")',
            "summary.push(fx_opt_str(typed.companion_meta_nonce.clone()))",
            'summary.push(";salt=")',
            "summary.push(fx_opt_vec_hex(typed.nct_salt.clone()))",
            'summary.push(";inline=")',
            f"summary.push({opt_bool_expr('typed.inline_contacts_provided')})",
            'summary.push(";unknown=${typed.unknown_fields}")',
            f"assert summary == {q(c['want'])}",
        ]
        return lines
    if kind == "10j.history_error":
        c = h["errors"][case]
        return [
            f"let outcome = try {{ let _v = {P}.history_typed_decode({bytes_lit(c['hex'])})?; \"ok\" }} catch {{ e => {P}.HistorySyncError.code(e) }}",
            f"assert outcome == {q(c['want'])}",
        ]
    if kind == "10j.history_stream":
        c = h["stream"][case]
        if c["mode"] == "drain":
            lines = [
                f"let drained = {P}.history_stream_drain({bytes_lit(c['hex'])})?",
                'let summary = "convs="',
                "for i in 0..drained.conversations.len() {",
                "    if i != 0 { summary.push(\",\") }",
                "    summary.push(drained.conversations[i].id.clone())",
                "}",
                'summary.push(";skipped=${drained.skipped_conversations};sync=")',
                f"summary.push({P}.history_sync_type_name(drained.remainder.sync_type))",
                'summary.push(";pushnames=")',
                "for i in 0..drained.remainder.pushnames.len() {",
                "    if i != 0 { summary.push(\",\") }",
                "    summary.push(fx_opt_str(drained.remainder.pushnames[i].id.clone()))",
                "    summary.push(\":\")",
                "    summary.push(fx_opt_str(drained.remainder.pushnames[i].pushname.clone()))",
                "}",
                'summary.push(";salt=")',
                "summary.push(fx_opt_vec_hex(drained.remainder.nct_salt.clone()))",
                f"assert summary == {q(c['want'])}",
            ]
            return lines
        if c["want"] == "UnreadConversations":
            return [
                f"let outcome = try {{ let _v = {P}.history_stream_remainder_after({bytes_lit(c['hex'])}, {c['read']})?; \"ok\" }} catch {{ e => {P}.HistorySyncError.code(e) }}",
                'assert outcome == "UnreadConversations"',
            ]
        return [
            f"let remainder = {P}.history_stream_remainder_after({bytes_lit(c['hex'])}, {c['read']})?",
            f'let summary = "sync="',
            f"summary.push({P}.history_sync_type_name(remainder.sync_type))",
            'summary.push(";convs=${remainder.conversations.len()};salt=")',
            "summary.push(fx_opt_vec_hex(remainder.nct_salt.clone()))",
            f"assert summary == {q(c['want'])}",
        ]
    if kind == "10j.history_sync_name":
        c = h["names"][case]
        return [f"assert {P}.history_sync_type_name({c['sync']}) == {q(c['want'])}"]
    return None


def conn_lit(auth, ttl, auth_ttl, fetched):
    auth_ttl_lit = "Option.None" if auth_ttl is None else \
        f"Option.Some({auth_ttl})"
    return (f"{P}.MediaConnModel {{ auth: {q(auth)}, ttl: {ttl}, "
            f"auth_ttl: {auth_ttl_lit}, "
            f"hosts: [{P}.media_host_new(\"mmg.whatsapp.net\")], "
            f"fetched_at_ms: {fetched} }}")


def gen_mediaconn(fx, kind, case):
    m = fx["mediaconn"]
    if kind == "10j.mediaconn_expiry":
        c = m["expiry"][case]
        return [
            f"let conn = {conn_lit('a', c['ttl'], c['auth_ttl'], c['fetched'])}",
            f"assert {P}.media_conn_effective_ttl(conn.clone()) == {c['effective']}",
            f"assert {P}.media_conn_is_expired_at(conn, {c['now']}) == {b(c['expired'])}",
        ]
    if kind == "10j.mediaconn_failure":
        c = m["failures"][case]
        error_type = "Option.None" if c["error_type"] is None else \
            f"Option.Some({q(c['error_type'])})"
        backoff = "Option.None" if c["backoff"] is None else \
            f"Option.Some({c['backoff']})"
        return [
            f"let class = {P}.media_failure_class_of({q(c['kind'])}, {c['code']}, {q(c['text'])}, {error_type}, {backoff}, {q(c['response'])})",
            'let summary = "class="',
            f"summary.push({P}.MediaFailureClass.code(class.clone()))",
            'summary.push(";error=")',
            f"summary.push({P}.MediaConnRefreshError.code({P}.media_failure_class_error(class.clone())))",
            'summary.push(";message=")',
            f"summary.push({P}.MediaConnRefreshError.message({P}.media_failure_class_error(class.clone())))",
            f'summary.push(";timeout=${{{P}.media_failure_class_is_timeout(class.clone())}}")',
            f'summary.push(";gone=${{{P}.media_failure_class_is_transport_gone(class)}}")',
            f"assert summary == {q(c['want'])}",
        ]
    if kind == "10j.mediaconn_effect":
        return [
            f"let conn = {conn_lit('secret', 3600, None, 5000)}",
            f"let cell = {P}.media_conn_source_memory([conn], Option.None)",
            "defer std.sync.Shared.release_mutex(move cell)",
            f"provide {{ {P}.MediaConnSource.Memory(cell.share()) }} {{",
            f"    let run = {P}.media_conn_refresh_run({P}.media_conn_refresh_state_new(3), false, 3, 5000, 9)?",
            "    assert run.conn.is_some()",
            "    assert run.published",
            "    assert run.state.cached.is_some()",
            f"    let again = {P}.media_conn_refresh_run(run.state, false, 3, 6000, 10)?",
            f"    assert {P}.MediaConnRefreshBegin.code(again.begin) == \"Cached\"",
            "}",
            f"assert {P}.media_conn_source_calls(cell) == [3]",
        ]
    if kind == "10j.mediaconn_scenario":
        c = m["scenarios"][case]
        lines = [
            f"let state = {P}.media_conn_refresh_state_new({c['generation']})",
            'let log = ""',
        ]
        for step in c["steps"]:
            parts = step.split(":")
            op = parts[0]
            lines.append('if !log.is_empty() { log.push(",") }')
            if op == "seed":
                auth_ttl = None if parts[3] == "-1" else int(parts[3])
                lines.append(
                    f"let seed_conn = {conn_lit(parts[1], int(parts[2]), auth_ttl, int(parts[4]))}")
                lines.append("state.cached = Option.Some(seed_conn.clone())")
                lines.append('log.push("seeded")')
            elif op == "invalidate":
                lines.append(f"state = {P}.media_conn_invalidate(state)")
                lines.append('log.push("seq=${state.seq}")')
            elif op == "advance_gen":
                lines.append("state.connection_generation += 1")
                lines.append('log.push("gen=${state.connection_generation}")')
            elif op in ("begin", "claim"):
                if op == "begin":
                    call = (f"{P}.media_conn_refresh_begin(state.clone(), "
                            f"{b(parts[1] == '1')}, {parts[2]}, "
                            f"{parts[3]}, {parts[4]})")
                    render = (
                        f"match begun.1 {{ {P}.MediaConnRefreshBegin.Cached(conn) => \"Cached:${{conn.auth}}\", "
                        f"{P}.MediaConnRefreshBegin.Leader(id) => \"Leader:${{id}}\", "
                        f"{P}.MediaConnRefreshBegin.Joined(id, waiters) => \"Joined:${{id}}:${{waiters}}\" }}")
                else:
                    call = (f"{P}.media_conn_claim(state.clone(), "
                            f"{parts[1]}, {parts[2]})")
                    render = (
                        f"match begun.1 {{ {P}.MediaConnClaim.Leader(id) => \"Leader:${{id}}\", "
                        f"{P}.MediaConnClaim.Joined(id, waiters) => \"Joined:${{id}}:${{waiters}}\" }}")
                begun_type = "MediaConnRefreshBegin" if op == "begin" \
                    else "MediaConnClaim"
                lines += [
                    f"let begun: Option<({P}.MediaConnRefreshState, {P}.{begun_type})> = try {{ Option.Some({call}?) }} catch {{ _ => Option.None }}",
                    "match begun.clone() {",
                    "    Option.Some(pair) => {",
                    "        state = pair.0.clone()",
                    f"        let begun = pair",
                    f"        log.push({render})",
                    "    },",
                    "    Option.None => log.push(\"err:NotConnected\"),",
                    "}",
                ]
            elif op == "recheck":
                lines += [
                    f"let rechecked: Option<({P}.MediaConnRefreshState, Option<{P}.MediaConnModel>)> = try {{ Option.Some({P}.media_conn_leader_recheck(state.clone(), {parts[1]}, {b(parts[2] == '1')}, {parts[3]}, {parts[4]})?) }} catch {{ _ => Option.None }}",
                    "match rechecked.clone() {",
                    "    Option.Some(pair) => {",
                    "        state = pair.0.clone()",
                    "        log.push(match pair.1 { Option.Some(conn) => \"hit:${conn.auth}\", Option.None => \"miss\" })",
                    "    },",
                    "    Option.None => log.push(\"err:NotConnected\"),",
                    "}",
                ]
            elif op == "fetch_begin":
                lines += [
                    f"let fetched: Option<({P}.MediaConnRefreshState, u64)> = try {{ Option.Some({P}.media_conn_fetch_begin(state.clone(), {parts[1]})?) }} catch {{ _ => Option.None }}",
                    "match fetched.clone() {",
                    "    Option.Some(pair) => {",
                    "        state = pair.0.clone()",
                    "        log.push(\"seq_taken=${pair.1}\")",
                    "    },",
                    "    Option.None => log.push(\"err:NotConnected\"),",
                    "}",
                ]
            elif op == "publish":
                conn = conn_lit(parts[3], int(parts[4]), None,
                                int(parts[5]))
                lines += [
                    f"let published: Option<({P}.MediaConnRefreshState, bool, {P}.MediaConnModel)> = try {{ Option.Some({P}.media_conn_fetch_publish(state.clone(), {parts[1]}, {parts[2]}, {conn})?) }} catch {{ _ => Option.None }}",
                    "match published.clone() {",
                    "    Option.Some(triple) => {",
                    "        state = triple.0.clone()",
                    "        log.push(\"published=${triple.1}\")",
                    "    },",
                    "    Option.None => log.push(\"err:NotConnected\"),",
                    "}",
                ]
            elif op in ("finish_ok", "finish_fail"):
                if op == "finish_ok":
                    outcome = (f"{P}.MediaFlightOutcome.Refreshed("
                               f"{conn_lit(parts[2], 3600, None, 0)})")
                else:
                    outcome = (f"{P}.MediaFlightOutcome.Failed("
                               f"{P}.MediaFailureClass.TimedOut)")
                lines += [
                    f"let finished = {P}.media_conn_finish(state, {parts[1]}, {outcome})",
                    "state = finished.0",
                    f"log.push(match finished.1 {{ Option.Some(outcome) => \"waiter=${{{P}.MediaFlightOutcome.code(outcome)}}\", Option.None => \"waiter=<none>\" }})",
                ]
            elif op == "drop":
                lines.append(
                    f"state = {P}.media_conn_drop_lease(state, {parts[1]})")
                lines.append('log.push("dropped")')
            elif op == "route":
                lines += [
                    f"let route: Option<Option<Vec<{P}.MediaHost>>> = try {{ Option.Some({P}.media_conn_cached_download_route(state.clone(), {parts[1]}, {parts[2]})?) }} catch {{ _ => Option.None }}",
                    "match route.clone() {",
                    "    Option.Some(hosts) => {",
                    "        log.push(\"route=\")",
                    "        match hosts {",
                    "            Option.Some(list) => {",
                    "                for i in 0..list.len() {",
                    "                    if i != 0 { log.push(\",\") }",
                    "                    log.push(list[i].hostname.clone())",
                    "                }",
                    "            },",
                    "            Option.None => log.push(\"<none>\"),",
                    "        }",
                    "    },",
                    "    Option.None => log.push(\"err:NotConnected\"),",
                    "}",
                ]
        lines += [
            'log.push("|cached=")',
            "log.push(match state.cached.clone() { Option.Some(conn) => conn.auth.clone(), Option.None => \"<none>\" })",
            'log.push(";seq=${state.seq};flight=")',
            "log.push(match state.flight.clone() { Option.Some(flight) => \"${flight.id}:${flight.generation}:${flight.waiters}\", Option.None => \"<none>\" })",
            'log.push(";gen=${state.connection_generation}")',
            f"assert log == {q(c['want'])}",
        ]
        return lines
    return None


def gen_signal(fx, kind, case):
    s = fx["signal"]
    if kind == "10j.signal_scenario":
        c = s["scenarios"][case]
        lines = [
            f"let state = {P}.session_cache_state_new({c['max']})",
            'let log = ""',
            f"let last_addr = \"\"",
            f"let last_key = {P}.SessionCheckoutKeyModel {{ generation: 0, token: 0 }}",
        ]
        for step in c["steps"]:
            parts = step.split(":")
            op = parts[0]
            lines.append('if !log.is_empty() { log.push(",") }')
            if op == "put":
                lines.append(
                    f"state = {P}.session_cache_put(state, {q(parts[1])}, {bytes_lit(parts[2])}, {b(parts[3] == '1')})")
                lines.append('log.push("put")')
            elif op == "install":
                record = "Option.None" if parts[2] == "none" else \
                    f"Option.Some({bytes_lit(parts[2])})"
                lines.append(
                    f"state = {P}.session_cache_install_loaded(state, {q(parts[1])}, {record})")
                lines.append('log.push("installed")')
            elif op == "delete":
                lines.append(
                    f"state = {P}.session_cache_delete(state, {q(parts[1])})")
                lines.append('log.push("deleted")')
            elif op == "checkout":
                lines += [
                    f"last_addr = {q(parts[1])}",
                    f"let checked = {P}.session_cache_checkout(state, {q(parts[1])})",
                    "state = checked.0",
                    "log.push(match checked.1.clone() {",
                    f"    {P}.SessionCheckoutOutcome.Missing(key) => {{ last_key = key.clone(); \"Missing:${{key.generation}}:${{key.token}}\" }},",
                    f"    {P}.SessionCheckoutOutcome.Absent(key) => {{ last_key = key.clone(); \"Absent:${{key.generation}}:${{key.token}}\" }},",
                    f"    {P}.SessionCheckoutOutcome.Busy => \"Busy\",",
                    f"    {P}.SessionCheckoutOutcome.Present(record, key) => {{ last_key = key.clone(); \"Present:${{fx_vec_hex(record)}}:${{key.generation}}:${{key.token}}\" }},",
                    "})",
                ]
            elif op == "restore":
                lines += [
                    f"let restored = {P}.session_cache_restore(state, last_addr.clone(), {bytes_lit(parts[1])}, last_key.clone(), {b(parts[2] == '1')}, Option.None, Option.None, {b(parts[3] == '1')}, {b(parts[4] == '1')})",
                    "state = restored.0",
                    f"log.push({P}.SessionRestoreOutcome.code(restored.1))",
                ]
            elif op == "cancel":
                lines += [
                    f"let queued = state.pending_restores.len()",
                    f"state = {P}.session_cache_cancel(state, last_addr.clone(), last_key.clone(), {b(parts[1] == '1')})",
                    "log.push(if state.pending_restores.len() > queued { \"queued\" } else { \"cancelled\" })",
                ]
            elif op == "drain":
                lines += [
                    f"let drained = {P}.session_cache_drain_restores(state)",
                    "state = drained.0",
                    'log.push("drain=")',
                    "for i in 0..drained.1.len() {",
                    "    if i != 0 { log.push(\",\") }",
                    "    log.push(\"${drained.1[i]}\")",
                    "}",
                ]
            elif op == "peek":
                lines += [
                    f"log.push(match {P}.session_cache_peek(state.clone(), {q(parts[1])}) {{ Option.Some(Option.Some(record)) => \"peek=${{fx_vec_hex(record)}}\", Option.Some(Option.None) => \"peek=<none>\", Option.None => \"peek=unknown\" }})",
                ]
            elif op == "has":
                lines += [
                    f"log.push(match {P}.session_cache_try_has_session(state.clone(), {q(parts[1])}) {{ Option.Some(v) => \"has=${{v}}\", Option.None => \"has=unknown\" }})",
                ]
            elif op == "clear":
                lines.append(f"state = {P}.session_cache_clear(state)")
                lines.append('log.push("cleared")')
            elif op == "clear_clean":
                lines.append(
                    f"state = {P}.session_cache_clear_clean(state)")
                lines.append('log.push("cleared_clean")')
            elif op == "discard":
                lines.append(
                    f"state = {P}.session_cache_discard(state, {parts[1]}, {parts[2]})")
                lines.append('log.push("discarded")')
            elif op == "set_max":
                lines.append(f"state.max_entries = {parts[1]}")
                lines.append('log.push("max_set")')
            elif op == "set_token":
                lines.append(f"state.next_checkout_token = {parts[1]}")
                lines.append('log.push("token_set")')
            elif op == "evict":
                lines.append(f"state = {P}.session_cache_evict(state)")
                lines.append('log.push("evicted")')
        lines += [
            'log.push("|entries=")',
            "for i in 0..state.entries.len() {",
            "    if i != 0 { log.push(\",\") }",
            f"    log.push(\"${{state.entries[i].0}}:${{{P}.SessionEntryModel.code(state.entries[i].1.clone())}}\")",
            "}",
            'log.push(";dirty=")',
            "for i in 0..state.dirty.len() {",
            "    if i != 0 { log.push(\",\") }",
            "    log.push(state.dirty[i].clone())",
            "}",
            'log.push(";deleted=")',
            "for i in 0..state.deleted.len() {",
            "    if i != 0 { log.push(\",\") }",
            "    log.push(state.deleted[i].clone())",
            "}",
            'log.push(";reservation=")',
            "for i in 0..state.reservation_pending.len() {",
            "    if i != 0 { log.push(\",\") }",
            "    log.push(state.reservation_pending[i].clone())",
            "}",
            'log.push(";pending=${state.pending_restores.len()};next_token=${state.next_checkout_token}")',
            f"assert log == {q(c['want'])}",
        ]
        return lines
    if kind in ("10j.signal_eviction", "10j.signal_byte_evict"):
        c = s["eviction"][case]
        def cond(values):
            if not values:
                return "false"
            return " || ".join(f"i == {v}" for v in values)
        if kind == "10j.signal_eviction":
            lines = [
                f"let entries: Vec<{P}.EvictionEntryModel> = []",
                f"for i in 0..{c['count']} {{",
                f"    entries.push({P}.EvictionEntryModel {{ key: \"k${{i}}\", negative: {cond(c['negatives'])}, dirty: {cond(c['dirty'])}, deleted: {cond(c['deleted'])}, checked_out: {cond(c['checked'])} }})",
                "}",
                f"let evicted = {P}.eviction_candidates(entries, {c['max']}, true)",
                'let summary = ""',
                "for i in 0..evicted.len() {",
                "    if i != 0 { summary.push(\",\") }",
                "    summary.push(evicted[i].clone())",
                "}",
                f"assert summary == {q(c['want'])}",
            ]
            return lines
        lines = [
            "let entries: Vec<(str, Option<Vec<u8>>)> = []",
            "let dirty: Vec<str> = []",
            "let deleted: Vec<str> = []",
            f"for i in 0..{c['count']} {{",
            f"    entries.push((\"k${{i}}\", if {cond(c['negatives'])} {{ Option.None }} else {{ Option.Some([1]) }}))",
            f"    if {cond(c['dirty'])} {{ dirty.push(\"k${{i}}\") }}",
            f"    if {cond(c['deleted'])} {{ deleted.push(\"k${{i}}\") }}",
            "}",
            f"let kept = {P}.byte_cache_evict_model(entries, dirty, deleted, {c['max']})",
            'let summary = ""',
            "for i in 0..kept.len() {",
            "    if i != 0 { summary.push(\",\") }",
            "    summary.push(kept[i].0.clone())",
            "}",
            f"assert summary == {q(c['want_byte'])}",
        ]
        return lines
    if kind == "10j.signal_cold":
        c = s["cold"][case]
        return [f"assert {P}.ColdCheckoutDecision.code({P}.cold_checkout_decision({c['attempt']}, {b(c['same'])}, {b(c['removed'])})) == {q(c['want'])}"]
    if kind == "10j.signal_compact":
        c = s["compact"][case]
        return [f"assert {P}.signal_cache_compact_users_needed({c['users']}, {c['entries']}, {c['max']}) == {b(c['want'])}"]
    if kind == "10j.signal_effect":
        return [
            f"let cell = {P}.session_checkout_backend_memory([(\"b:2\", [9, 9])], Option.None)",
            "defer std.sync.Shared.release_mutex(move cell)",
            f"provide {{ {P}.SessionCheckoutBackend.Memory(cell.share()) }} {{",
            f"    let run = {P}.session_checkout_run({P}.session_cache_state_new(10), \"b:2\")?",
            "    assert run.record == Option.Some([9, 9])",
            f"    let again = {P}.session_cache_checkout(run.state, \"b:2\")",
            f"    assert {P}.SessionCheckoutOutcome.code(again.1) == \"Busy\"",
            "}",
            f"assert {P}.session_checkout_backend_calls(cell) == [\"b:2\"]",
        ]
    if kind == "invariant.10j.checkout_restore":
        return [
            f"let state = {P}.session_cache_put({P}.session_cache_state_new(10), \"a:1\", [1, 2, 3], false)",
            f"let checked = {P}.session_cache_checkout(state, \"a:1\")",
            f"let key = match checked.1.clone() {{ {P}.SessionCheckoutOutcome.Present(_, found) => found, _ => {P}.SessionCheckoutKeyModel {{ generation: 9, token: 9 }} }}",
            f"let restored = {P}.session_cache_restore(checked.0, \"a:1\", [1, 2, 3], key, true, Option.None, Option.None, true, false)",
            f"assert {P}.SessionRestoreOutcome.code(restored.1) == \"Stored\"",
            f"assert {P}.session_cache_peek(restored.0, \"a:1\") == Option.Some(Option.Some([1, 2, 3]))",
        ]
    return None


def gen_10j(fx, check):
    kind, case = check["kind"], check["case"]
    if kind == "10j.constants":
        return [
            f"assert {P}.JSON_MAX_DEPTH == 128",
            f"assert {P}.REGISTRATION_RESPONSE_LIMIT == 262144",
            f"assert {P}.MEDIA_AUTH_REFRESH_RETRY_ATTEMPTS == 1",
            f"assert {P}.SIGNAL_CACHE_DEFAULT_MAX_ENTRIES == 2000",
            f"assert {P}.SIGNAL_CACHE_UNLOCKED_COLD_READ_ATTEMPTS == 2",
            f"assert {P}.HISTORY_MAX_CALL_RECORDS == 1024",
        ]
    for gen in (gen_json, gen_registration, gen_upload, gen_history,
                gen_mediaconn, gen_signal):
        lines = gen(fx, kind, case)
        if lines is not None:
            return lines
    raise ValueError(f"unknown 10j kind {kind}")
