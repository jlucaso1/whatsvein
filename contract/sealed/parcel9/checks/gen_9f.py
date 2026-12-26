"""Slice 9f sealed-check bodies: label and WASA
materialization. Append-only after P9-576.
"""

P = "parcel9_appstate"

PRELUDE_9F = f"""
priv fn secret9f(byte: u8) -> Vec<u8> {{
    let out: Vec<u8> = []
    for i in 0..32 {{
        out.push(byte)
    }}
    out
}}
priv fn entry9f(id: str, epoch: i64, active: bool) -> {P}.WasaEntry {{
    {P}.WasaEntry {{ id: id.clone(), secret: secret9f(7), epoch,
        is_active: active }}
}}
priv fn state9f(outcome: {P}.WasaOutcome) -> {P}.WasaRootState {{
    match outcome.new_state {{
        Option.Some(value) => value.clone(),
        Option.None => {P}.wasa_state_empty(),
    }}
}}
priv fn active9f(state: {P}.WasaRootState) -> str {{
    match state.active {{
        Option.Some(active) => active.root_id.clone(),
        Option.None => "none",
    }}
}}
priv fn known9f(state: {P}.WasaRootState) -> str {{
    let out = ""
    for entry in state.history.known {{
        out.push("${{entry.id}}=${{entry.sender}},")
    }}
    out
}}
priv fn edit9f(deleted: bool, order: Option<i64>) -> {P}.LabelEditFields {{
    {P}.LabelEditFields {{
        name: Option.Some("Work"), color: Option.Some(2),
        predefined_id: Option.None, deleted: Option.Some(deleted),
        order_index: order, is_active: Option.Some(true),
        list_type: Option.Some(5), is_immutable: Option.None,
        mute_end_time_ms: Option.None,
    }}
}}
priv fn opt_i64_9f(value: Option<i64>) -> str {{
    match value {{
        Option.Some(v) => "${{v}}",
        Option.None => "none",
    }}
}}
priv fn opt_u64_9f(value: Option<u64>) -> str {{
    match value {{
        Option.Some(v) => "${{v}}",
        Option.None => "none",
    }}
}}
priv fn sync9f(value: Option<(u64, bool)>) -> str {{
    match value {{
        Option.Some(pair) => "${{pair.0}}:${{bstr(pair.1)}}",
        Option.None => "none",
    }}
}}
priv fn label_ids9f(labels: Vec<{P}.ChatLabel>) -> str {{
    let out = ""
    for label in labels {{
        out.push("${{label.id}},")
    }}
    out
}}
"""


def gen_check_9f(case, expect):
    kind = case["kind"]
    if kind == "wasa.select":
        body = (
            f"let outcome = {P}.wasa_apply_transition(Option.None,\n"
            f"        {P}.WasaUpdate.AppState {{\n"
            f"            revision: {P}.wasa_revision_complete(3),\n"
            '            sender_jid: "123@lid",\n'
            "            entries: [entry9f(\"a\", 5, true),"
            " entry9f(\"b\", 5, true),\n"
            "                entry9f(\"c\", 9, false),"
            " entry9f(\"\", 99, true),\n"
            "                entry9f(\"a\", 99, true)],\n"
            "        })\n"
            "    let state = state9f(outcome.clone())\n"
            '    assert "${bstr(outcome.accepted)}:${active9f(state.clone())}'
            ':${opt_i64_9f(state.epoch)}:${known9f(state.clone())}'
            ':${outcome.upserts.len()}" == ' + expect
        )
    elif kind == "wasa.replay_stale":
        body = (
            f"let first = {P}.wasa_apply_transition(Option.None,\n"
            f"        {P}.WasaUpdate.AppState {{\n"
            f"            revision: {P}.wasa_revision_mutation(3, 1),\n"
            '            sender_jid: "123@lid",\n'
            "            entries: [entry9f(\"a\", 5, true),"
            " entry9f(\"b\", 4, false)],\n"
            "        })\n"
            "    let state = state9f(first.clone())\n"
            f"    let replay = {P}.wasa_apply_transition("
            "Option.Some(state.clone()),\n"
            f"        {P}.WasaUpdate.AppState {{\n"
            f"            revision: {P}.wasa_revision_mutation(3, 1),\n"
            '            sender_jid: "123@lid",\n'
            "            entries: [entry9f(\"a\", 5, true)],\n"
            "        })\n"
            f"    let stale = {P}.wasa_apply_transition("
            "Option.Some(state.clone()),\n"
            f"        {P}.WasaUpdate.AppState {{\n"
            f"            revision: {P}.wasa_revision_complete(4),\n"
            '            sender_jid: "123@lid",\n'
            "            entries: [entry9f(\"a\", 4, true)],\n"
            "        })\n"
            f"    let complete = {P}.wasa_apply_transition("
            "Option.Some(state.clone()),\n"
            f"        {P}.WasaUpdate.AppState {{\n"
            f"            revision: {P}.wasa_revision_complete(3),\n"
            '            sender_jid: "123@lid",\n'
            "            entries: [entry9f(\"a\", 5, true),"
            " entry9f(\"b\", 4, false)],\n"
            "        })\n"
            '    assert "${bstr(replay.accepted)}:${bstr(stale.accepted)}'
            ':${bstr(complete.accepted)}" == ' + expect
        )
    elif kind == "wasa.retire":
        body = (
            f"let first = {P}.wasa_apply_transition(Option.None,\n"
            f"        {P}.WasaUpdate.AppState {{\n"
            f"            revision: {P}.wasa_revision_complete(3),\n"
            '            sender_jid: "123@lid",\n'
            "            entries: [entry9f(\"a\", 5, true),"
            " entry9f(\"b\", 4, false)],\n"
            "        })\n"
            "    let state = state9f(first.clone())\n"
            f"    let next = {P}.wasa_apply_transition("
            "Option.Some(state.clone()),\n"
            f"        {P}.WasaUpdate.AppState {{\n"
            f"            revision: {P}.wasa_revision_complete(4),\n"
            '            sender_jid: "999@lid",\n'
            "            entries: [entry9f(\"a\", 5, false)],\n"
            "        })\n"
            "    let next_state = state9f(next.clone())\n"
            '    let retired = ""\n'
            "    for id in next_state.history.retired {\n"
            '        retired.push("${id},")\n'
            "    }\n"
            '    assert "${active9f(next_state.clone())}:${retired}'
            ':${next.retires.len()}:${opt_i64_9f(next_state.epoch)}'
            ':${known9f(next_state.clone())}" == ' + expect
        )
    elif kind == "wasa.live":
        body = (
            f"let live = {P}.wasa_apply_transition(Option.None,\n"
            f"        {P}.WasaUpdate.Live {{ root_id: \"a\","
            ' sender_jid: "1@lid",\n'
            "            secret: secret9f(1), live_ts: 10 })\n"
            "    let state = state9f(live.clone())\n"
            f"    let older = {P}.wasa_apply_transition("
            "Option.Some(state.clone()),\n"
            f"        {P}.WasaUpdate.Live {{ root_id: \"b\","
            ' sender_jid: "1@lid",\n'
            "            secret: secret9f(2), live_ts: 10 })\n"
            f"    let again = {P}.wasa_apply_transition("
            "Option.Some(state.clone()),\n"
            f"        {P}.WasaUpdate.Live {{ root_id: \"a\","
            ' sender_jid: "2@lid",\n'
            "            secret: secret9f(3), live_ts: 11 })\n"
            f"    let empty = {P}.wasa_apply_transition(Option.None,\n"
            f"        {P}.WasaUpdate.Live {{ root_id: \"\","
            ' sender_jid: "1@lid",\n'
            "            secret: secret9f(1), live_ts: 1 })\n"
            '    assert "${bstr(live.accepted)}:${bstr(older.accepted)}'
            ':${bstr(again.accepted)}:${again.retires.len()}'
            ':${again.retires[0].sender_jid}:${bstr(empty.accepted)}"'
            " == " + expect
        )
    elif kind == "wasa.live_refusals":
        body = (
            f"let first = {P}.wasa_apply_transition(Option.None,\n"
            f"        {P}.WasaUpdate.AppState {{\n"
            f"            revision: {P}.wasa_revision_complete(3),\n"
            '            sender_jid: "123@lid",\n'
            "            entries: [entry9f(\"a\", 5, true),"
            " entry9f(\"b\", 4, false)],\n"
            "        })\n"
            "    let state = state9f(first.clone())\n"
            f"    let inactive = {P}.wasa_apply_transition("
            "Option.Some(state.clone()),\n"
            f"        {P}.WasaUpdate.Live {{ root_id: \"b\","
            ' sender_jid: "1@lid",\n'
            "            secret: secret9f(2), live_ts: 10 })\n"
            f"    let omitted = {P}.wasa_apply_transition("
            "Option.Some(state.clone()),\n"
            f"        {P}.WasaUpdate.AppState {{\n"
            f"            revision: {P}.wasa_revision_complete(4),\n"
            '            sender_jid: "123@lid",\n'
            "            entries: [entry9f(\"a\", 5, true)],\n"
            "        })\n"
            "    let omitted_state = state9f(omitted.clone())\n"
            f"    let retired = {P}.wasa_apply_transition("
            "Option.Some(omitted_state.clone()),\n"
            f"        {P}.WasaUpdate.Live {{ root_id: \"b\","
            ' sender_jid: "1@lid",\n'
            "            secret: secret9f(2), live_ts: 10 })\n"
            f"    let relisted = {P}.wasa_apply_transition("
            "Option.Some(omitted_state.clone()),\n"
            f"        {P}.WasaUpdate.AppState {{\n"
            f"            revision: {P}.wasa_revision_complete(5),\n"
            '            sender_jid: "123@lid",\n'
            "            entries: [entry9f(\"a\", 5, true),"
            " entry9f(\"b\", 6, false)],\n"
            "        })\n"
            "    let relisted_state = state9f(relisted.clone())\n"
            '    assert "${bstr(inactive.accepted)}'
            ':${bstr(retired.accepted)}'
            ':${relisted_state.history.retired.len()}" == ' + expect
        )
    elif kind == "wasa.entries_ordered":
        body = (
            f"let entries = {P}.wasa_entries_from_action([\n"
            f"        {P}.WasaRawEntry {{ id: Option.Some(\"a\"),\n"
            "            secret: Option.Some(secret9f(1)),"
            " epoch: Option.None,\n"
            "            status: Option.Some(1) },\n"
            f"        {P}.WasaRawEntry {{ id: Option.Some(\"\"),\n"
            "            secret: Option.Some(secret9f(1)),"
            " epoch: Option.Some(2),\n"
            "            status: Option.Some(1) },\n"
            f"        {P}.WasaRawEntry {{ id: Option.Some(\"b\"),\n"
            "            secret: Option.Some([1, 2]),"
            " epoch: Option.Some(2),\n"
            "            status: Option.Some(1) },\n"
            f"        {P}.WasaRawEntry {{ id: Option.None,\n"
            "            secret: Option.Some(secret9f(1)),"
            " epoch: Option.None,\n"
            "            status: Option.None },\n"
            "    ])\n"
            f"    let ordered = {P}.wasa_ordered_mutations([\n"
            f"        {P}.WasaMutationRef {{"
            ' index: ["wasa_root_secret", "7:2@bot"],\n'
            "            operation_set: true, action_present: true },\n"
            f"        {P}.WasaMutationRef {{ index: [\"other\", \"7@bot\"],\n"
            "            operation_set: true, action_present: true },\n"
            f"        {P}.WasaMutationRef {{"
            ' index: ["wasa_root_secret", "7@bot"],\n'
            "            operation_set: true, action_present: true },\n"
            f"        {P}.WasaMutationRef {{"
            ' index: ["wasa_root_secret", "8@s.whatsapp.net"],\n'
            "            operation_set: true, action_present: true },\n"
            "    ], 9)\n"
            '    assert "${entries.len()}:${entries[0].epoch}'
            ':${bstr(entries[0].is_active)}:${ordered.len()}'
            ':${ordered[0].bot}'
            f':${{{P}.wasa_revision_cmp(ordered[0].revision.clone(),'
            f" {P}.wasa_revision_mutation(9, 0))}}"
            f':${{{P}.wasa_revision_cmp(ordered[1].revision.clone(),'
            f" {P}.wasa_revision_complete(9))}}"
            f':${{{P}.merge_msg_secret_expiry(0, 5)}}'
            f':${{{P}.merge_msg_secret_expiry(3, 5)}}'
            f':${{{P}.merge_msg_secret_message_ts(0, 5)}}'
            f':${{bstr({P}.is_muse_bot_jid({P}.MUSE_BOT_USER, "bot"))}}'
            f':${{bstr({P}.is_muse_bot_jid({P}.MUSE_BOT_USER,'
            ' "s.whatsapp.net"))}" == ' + expect
        )
    elif kind == "wasa.manager":
        body = (
            f"let manager = {P}.wasa_manager_new()\n"
            f"    let claimed = {P}.wasa_claim_resync(manager.clone())\n"
            f"    let second = {P}.wasa_claim_resync(claimed.0.clone())\n"
            f"    let released = {P}.wasa_release_resync(second.0.clone())\n"
            f"    let update = {P}.WasaUpdate.Live {{ root_id: \"a\","
            ' sender_jid: "1@lid",\n'
            "        secret: secret9f(1), live_ts: 10 }\n"
            f"    let failed = {P}.wasa_manager_apply(manager.clone(),"
            ' "7@bot",\n'
            "        update.clone(), 10, true, true, false,"
            " Option.None, Option.None)\n"
            f"    let newer = {P}.WasaUpdate.Live {{ root_id: \"b\","
            ' sender_jid: "1@lid",\n'
            "        secret: secret9f(2), live_ts: 11 }\n"
            f"    let replayed = {P}.wasa_manager_apply(failed.0.clone(),"
            ' "7@bot",\n'
            "        newer.clone(), 11, true, true, true,"
            " Option.None, Option.None)\n"
            f"    let counts = {P}.wasa_memory_counts(replayed.0.clone(), 1)\n"
            '    assert "${bstr(claimed.1)}:${bstr(second.1)}'
            f':${{bstr({P}.wasa_claim_resync(released.clone()).1)}}'
            ':${failed.0.db_failures}'
            f':${{bstr({P}.wasa_cached(failed.0.clone(),'
            ' "7@bot").is_none())}'
            f':${{bstr({P}.wasa_cached(replayed.0.clone(),'
            ' "7@bot").is_some())}'
            ':${counts.0}:${counts.1}:${counts.2}:${counts.3}" == '
            + expect
        )
    elif kind == "wasa.resolve":
        body = (
            f"let manager = {P}.wasa_manager_new()\n"
            f"    let absent = {P}.wasa_resolve_for_send(manager.clone(),"
            ' "7@bot", true, Option.None, false)\n'
            f"    let unsupported = {P}.wasa_resolve_for_send("
            'manager.clone(), "7@bot", false, Option.None, false)\n'
            f"    let backend_error = {P}.wasa_resolve_for_send("
            'manager.clone(), "7@bot", true, Option.None, true)\n'
            f"    let update = {P}.WasaUpdate.Live {{ root_id: \"a\","
            ' sender_jid: "1@lid",\n'
            "        secret: secret9f(1), live_ts: 10 }\n"
            f"    let cache_only = {P}.wasa_manager_apply(manager.clone(),"
            ' "7@bot", update.clone(), 10, false, true, true,'
            " Option.None, Option.None)\n"
            f"    let resolved = {P}.wasa_resolve_for_send("
            'cache_only.0.clone(), "7@bot", true, Option.None, false)\n'
            '    let absent_code = match absent.error {\n'
            "        Option.Some(e) => e.code(),\n"
            '        Option.None => "ok",\n'
            "    }\n"
            '    let unsupported_code = match unsupported.error {\n'
            "        Option.Some(e) => e.code(),\n"
            '        Option.None => "ok",\n'
            "    }\n"
            '    let error_code = match backend_error.error {\n'
            "        Option.Some(e) => e.code(),\n"
            '        Option.None => "ok",\n'
            "    }\n"
            '    let root_id = match resolved.root {\n'
            "        Option.Some(root) => root.root_id.clone(),\n"
            '        Option.None => "none",\n'
            "    }\n"
            '    assert "${absent_code}:${unsupported_code}:${error_code}'
            ':${backend_error.manager.db_failures}:${root_id}'
            ':${bstr(resolved.error.is_none())}" == ' + expect
        )
    elif kind == "label.extract":
        body = (
            f"let ops = {P}.extract_label_ops([\n"
            f"        {P}.LabelMutationRef {{ index: [\"label_edit\", \"5\"],\n"
            "            operation_set: true,"
            " timestamp_ms: Option.Some(42),\n"
            "            edit: Option.Some(edit9f(false, Option.Some(1))),\n"
            "            labeled: Option.None, association_present: false },\n"
            f"        {P}.LabelMutationRef {{ index: [\"label_jid\", \"5\",\n"
            '            "12025550111@s.whatsapp.net"],\n'
            "            operation_set: true,"
            " timestamp_ms: Option.Some(43),\n"
            "            edit: Option.None, labeled: Option.Some(true),\n"
            "            association_present: true },\n"
            f"        {P}.LabelMutationRef {{ index: [\"label_jid\", \"5\","
            ' "bad@nope"],\n'
            "            operation_set: true, timestamp_ms: Option.None,\n"
            "            edit: Option.None, labeled: Option.Some(true),\n"
            "            association_present: true },\n"
            f"        {P}.LabelMutationRef {{ index: [\"label_edit\", \"6\"],\n"
            "            operation_set: false, timestamp_ms: Option.None,\n"
            "            edit: Option.Some(edit9f(false, Option.None)),\n"
            "            labeled: Option.None, association_present: false },\n"
            f"        {P}.LabelMutationRef {{ index: [\"label_jid\", \"5\",\n"
            '            "12025550111@s.whatsapp.net"],\n'
            "            operation_set: true, timestamp_ms: Option.None,\n"
            "            edit: Option.None, labeled: Option.None,\n"
            "            association_present: true },\n"
            f"        {P}.LabelMutationRef {{ index: [\"label_edit\", \"5\"],\n"
            "            operation_set: true, timestamp_ms: Option.None,\n"
            "            edit: Option.Some(edit9f(true, Option.None)),\n"
            "            labeled: Option.None, association_present: false },\n"
            "    ])\n"
            '    let kinds = ""\n'
            "    for op in ops {\n"
            "        match op {\n"
            f'            {P}.LabelMutationOp.UpsertLabel {{ label }} =>'
            ' kinds.push("upsert:${label.name}:${opt_i64_9f(label.action_timestamp_ms)};"),\n'
            f"            {P}.LabelMutationOp.DeleteLabel {{ label_id }} =>"
            ' kinds.push("delete:${label_id};"),\n'
            f"            {P}.LabelMutationOp.UpsertMembership"
            " { membership } =>\n"
            '                kinds.push("add:${membership.label_id}'
            ':${membership.chat_jid.render()};"),\n'
            f"            {P}.LabelMutationOp.RemoveMembership"
            " { label_id, chat_jid } =>\n"
            '                kinds.push("remove:${label_id}'
            ':${chat_jid.render()};"),\n'
            "        }\n"
            "    }\n"
            '    assert "${ops.len()}|${kinds}" == ' + expect
        )
    elif kind == "label.commit":
        body = (
            f"let hash = {P}.LabelHashState {{ version: 7,"
            " bootstrapped: true,\n"
            "        mac_mismatch_fatal: false, genesis: false }\n"
            f"    let ops = {P}.extract_label_ops([\n"
            f"        {P}.LabelMutationRef {{ index: [\"label_edit\", \"5\"],\n"
            "            operation_set: true, timestamp_ms: Option.None,\n"
            "            edit: Option.Some(edit9f(false, Option.Some(3))),\n"
            "            labeled: Option.None, association_present: false },\n"
            f"        {P}.LabelMutationRef {{ index: [\"label_jid\", \"5\",\n"
            '            "12025550111@s.whatsapp.net"],\n'
            "            operation_set: true, timestamp_ms: Option.None,\n"
            "            edit: Option.None, labeled: Option.Some(true),\n"
            "            association_present: true },\n"
            "    ])\n"
            f"    let proj = {P}.label_apply_commit("
            f"{P}.label_projection_empty(), \"regular\",\n"
            "        true, ops.clone(), hash.clone(), Option.None, false)\n"
            f"    let rename = {P}.extract_label_ops([\n"
            f"        {P}.LabelMutationRef {{ index: [\"label_edit\", \"5\"],\n"
            "            operation_set: true, timestamp_ms: Option.None,\n"
            "            edit: Option.Some(edit9f(false, Option.None)),\n"
            "            labeled: Option.None, association_present: false },\n"
            "    ])\n"
            f"    let hash8 = {P}.LabelHashState {{ version: 8,"
            " bootstrapped: true,\n"
            "        mac_mismatch_fatal: false, genesis: false }\n"
            f"    let proj2 = {P}.label_apply_commit(proj.clone(),"
            ' "regular", false,\n'
            "        rename.clone(), hash8.clone(), Option.Some(7), false)\n"
            f"    let deleted = {P}.label_apply_commit(proj.clone(),"
            ' "regular", false,\n'
            f"        [{P}.LabelMutationOp.DeleteLabel {{ label_id: \"5\" }}],\n"
            "        hash8.clone(), Option.Some(7), false)\n"
            '    assert "${proj.labels.len()}:${proj.memberships.len()}'
            ':${sync9f(proj.sync_state)}:${opt_i64_9f(proj2.labels[0].order_index)}'
            ':${deleted.labels.len()}:${deleted.memberships.len()}"'
            " == " + expect
        )
    elif kind == "label.commit_mismatch":
        body = (
            f"let hash = {P}.LabelHashState {{ version: 7,"
            " bootstrapped: true,\n"
            "        mac_mismatch_fatal: false, genesis: false }\n"
            f"    let ops = {P}.extract_label_ops([\n"
            f"        {P}.LabelMutationRef {{ index: [\"label_edit\", \"5\"],\n"
            "            operation_set: true, timestamp_ms: Option.None,\n"
            "            edit: Option.Some(edit9f(false, Option.Some(3))),\n"
            "            labeled: Option.None, association_present: false },\n"
            "    ])\n"
            f"    let proj = {P}.label_apply_commit("
            f"{P}.label_projection_empty(), \"regular\",\n"
            "        true, ops.clone(), hash.clone(), Option.None, false)\n"
            f"    let hash8 = {P}.LabelHashState {{ version: 8,"
            " bootstrapped: true,\n"
            "        mac_mismatch_fatal: false, genesis: false }\n"
            f"    let mismatch = {P}.label_apply_commit(proj.clone(),"
            ' "regular", false,\n'
            "        ops.clone(), hash8.clone(), Option.Some(6), false)\n"
            f"    let other = {P}.label_apply_commit(proj.clone(),"
            ' "regular_high", true,\n'
            "        [], hash8.clone(), Option.Some(7), false)\n"
            f"    let genesis = {P}.label_apply_commit(proj.clone(),"
            ' "regular", false,\n'
            "        ops.clone(), hash8.clone(), Option.Some(0), true)\n"
            '    assert "${mismatch.labels.len()}'
            ':${bstr(mismatch.present)}:${other.labels.len()}'
            ':${genesis.labels.len()}:${sync9f(genesis.sync_state)}" == '
            + expect
        )
    elif kind in ("label.view_custom", "label.view_all",
                  "label.view_states"):
        setup = (
            f"let custom = {P}.chat_label_custom(\"5\", \"Work\")\n"
            "    custom.order_index = Option.Some(3)\n"
            f"    let predefined = {P}.chat_label_new(\"1\", \"New\")\n"
            "    predefined.predefined_id = Option.Some(1)\n"
            "    predefined.list_type = Option.Some(2)\n"
            "    predefined.order_index = Option.Some(1)\n"
            f"    let legacy = {P}.chat_label_new(\"2\", \"Pending\")\n"
            "    legacy.predefined_id = Option.Some(2)\n"
            "    legacy.order_index = Option.Some(2)\n"
            f"    let favorites = {P}.chat_label_new(\"3\", \"Favorites\")\n"
            "    favorites.list_type = Option.Some(3)\n"
            "    favorites.order_index = Option.Some(0)\n"
            f"    let meta = {P}.chat_label_new({P}.META_AI_LIST_ID,"
            ' "Meta AI")\n'
            f"    let hash = {P}.LabelHashState {{ version: 9,"
            " bootstrapped: true,\n"
            "        mac_mismatch_fatal: false, genesis: false }\n"
            f"    let rows: Vec<{P}.LabelMembershipRow> = [\n"
            f"        {P}.LabelMembershipRow {{ label_id: \"5\",\n"
            '            chat_jid: "12025550111@s.whatsapp.net",\n'
            "            action_timestamp_ms: Option.Some(10) },\n"
            f"        {P}.LabelMembershipRow {{ label_id: \"1\",\n"
            '            chat_jid: "12025550111@s.whatsapp.net",\n'
            "            action_timestamp_ms: Option.Some(20) },\n"
            f"        {P}.LabelMembershipRow {{ label_id: \"99\",\n"
            '            chat_jid: "bad@nope",'
            " action_timestamp_ms: Option.None },\n"
            "    ]\n"
            f"    let labels: Vec<{P}.ChatLabel> = [custom.clone(),"
            " predefined.clone(), legacy.clone(),\n"
            "        favorites.clone(), meta.clone()]\n"
        )
        if kind == "label.view_custom":
            body = setup + (
                f"    let view = {P}.build_chat_labels_view("
                "Option.Some(hash.clone()),\n"
                "        Option.Some((9, true)), labels.clone(),"
                " rows.clone())\n"
                '    assert "${bstr(view.is_synced())}'
                ':${opt_u64_9f(view.verified_version())}'
                ':${label_ids9f(view.labels.clone())}'
                ':${view.memberships.len()}'
                ':${view.chats_for_label("5").len()}" == ' + expect
            )
        elif kind == "label.view_all":
            body = setup + (
                f"    let all = {P}.build_all_chat_labels_view("
                "Option.Some(hash.clone()),\n"
                "        Option.Some((9, true)), labels.clone(),"
                " rows.clone())\n"
                f"    let chat = {P}.label_parse_jid("
                '"12025550111@s.whatsapp.net")\n'
                "    let for_chat = match chat {\n"
                "        Option.Some(jid) =>"
                " all.labels_for_chat(jid.clone()).len(),\n"
                "        Option.None => 99,\n"
                "    }\n"
                '    assert "${label_ids9f(all.labels.clone())}'
                ':${all.memberships.len()}:${for_chat}'
                ':${bstr(all.label("3").is_some())}" == ' + expect
            )
        else:
            body = setup + (
                f"    let mismatch = {P}.build_all_chat_labels_view("
                "Option.Some(hash.clone()),\n"
                "        Option.Some((8, true)), labels.clone(),"
                " rows.clone())\n"
                f"    let fatal = {P}.LabelHashState {{ version: 9,"
                " bootstrapped: true,\n"
                "        mac_mismatch_fatal: true, genesis: false }\n"
                f"    let partial = {P}.build_chat_labels_view("
                "Option.Some(fatal.clone()),\n"
                "        Option.Some((9, true)), labels.clone(),"
                " rows.clone())\n"
                f"    let empty = {P}.build_chat_labels_view("
                "Option.Some(hash.clone()),\n"
                "        Option.Some((9, true)), [], [])\n"
                f"    let missing = {P}.build_chat_labels_view(Option.None,\n"
                "        Option.Some((9, true)), labels.clone(),"
                " rows.clone())\n"
                '    let mismatch_state = match mismatch.sync_state {\n'
                f"        {P}.ChatLabelsSyncState.Uninitialized =>"
                ' "uninitialized",\n'
                f"        {P}.ChatLabelsSyncState.Partial {{ version }} =>"
                ' "partial",\n'
                f"        {P}.ChatLabelsSyncState.Synced {{ version }} =>"
                ' "synced",\n'
                "    }\n"
                '    let partial_state = match partial.sync_state {\n'
                f"        {P}.ChatLabelsSyncState.Uninitialized =>"
                ' "uninitialized",\n'
                f"        {P}.ChatLabelsSyncState.Partial {{ version }} =>"
                ' "partial:${version}",\n'
                f"        {P}.ChatLabelsSyncState.Synced {{ version }} =>"
                ' "synced",\n'
                "    }\n"
                '    assert "${mismatch_state}:${partial_state}'
                ':${bstr(partial.is_synced())}:${opt_u64_9f(partial.version())}'
                ':${bstr(empty.is_complete_empty())}'
                ':${missing.labels.len()}" == ' + expect
            )
    elif kind == "label.ordering":
        body = (
            f"let two = {P}.chat_label_custom(\"2\", \"Two\")\n"
            "    two.order_index = Option.Some(1)\n"
            f"    let ten = {P}.chat_label_custom(\"10\", \"Ten\")\n"
            "    ten.order_index = Option.Some(1)\n"
            f"    let alpha = {P}.chat_label_custom(\"1a\", \"Alpha\")\n"
            "    alpha.order_index = Option.Some(1)\n"
            f"    let unordered = {P}.chat_label_custom(\"1\", \"First\")\n"
            f"    let sorted = {P}.sort_chat_labels(\n"
            "        [alpha.clone(), unordered.clone(), ten.clone(),"
            " two.clone()])\n"
            f"    let legacy = {P}.chat_label_new(\"7\", \"Legacy\")\n"
            "    let legacy_custom = legacy.is_custom()\n"
            "    legacy.predefined_id = Option.Some(1)\n"
            '    assert "${label_ids9f(sorted.clone())}'
            f':${{bstr({P}.chat_label_custom("42", "Work").is_custom())}}'
            ':${bstr(legacy_custom)}:${bstr(legacy.is_custom())}'
            f':${{bstr({P}.chat_label_new({P}.META_AI_LIST_ID,'
            ' "Meta AI").is_custom())}" == ' + expect
        )
    elif kind == "label.jid_parse":
        body = (
            "let rendered = \"\"\n"
            '    for raw in ["12025550111:3@s.whatsapp.net",'
            ' "123.4@lid",\n'
            '            "7:2@bot", "9@c.us", "bad@nope",'
            ' "1.300@g.us",\n'
            '            "12025550111@s.whatsapp.net"] {\n'
            f"        match {P}.label_parse_jid(raw.clone()) {{\n"
            '            Option.Some(jid) => rendered.push("${jid.render()};"),\n'
            '            Option.None => rendered.push("none;"),\n'
            "        }\n"
            "    }\n"
            '    assert rendered == ' + expect
        )
    else:
        return None
    return body
