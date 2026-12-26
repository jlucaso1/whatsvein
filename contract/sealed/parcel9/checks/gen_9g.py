"""Slice 9g sealed-check bodies: label write-back and
inbound dispatch. Append-only after P9-592.
"""

P = "parcel9_appstate"

PRELUDE_9G = f"""
priv fn hex9g(bytes: Vec<u8>) -> str {{
    let digits = "0123456789abcdef"
    let out = ""
    for byte in bytes {{
        out.push(digits[(byte >> 4).to_u64()..(byte >> 4).to_u64() + 1])
        out.push(digits[(byte & 15).to_u64()..(byte & 15).to_u64() + 1])
    }}
    out
}}
priv fn chat9g() -> {P}.LabelJid {{
    match {P}.label_parse_jid("12025550111@s.whatsapp.net") {{
        Option.Some(jid) => jid.clone(),
        Option.None => {P}.LabelJid {{
            user: "0", server: "s.whatsapp.net", device: 0, agent: 0,
        }},
    }}
}}
priv fn dummy9g(message: str) -> {P}.LabelWriteMutation {{
    let empty_bytes: Vec<u8> = []
    {P}.LabelWriteMutation {{
        collection: {P}.Collection.Regular,
        index_parts: [message.clone()],
        index_bytes: empty_bytes.clone(),
        value_bytes: empty_bytes.clone(),
        version: 0,
        operation: 0,
    }}
}}
priv fn mutation9g(mutation: {P}.LabelWriteMutation) -> str {{
    let parts = ""
    for part in mutation.index_parts.clone() {{
        parts.push("${{part}},")
    }}
    "${{mutation.collection.wire()}}:${{mutation.version}}:${{mutation.operation}}:${{parts}}:${{hex9g(mutation.index_bytes.clone())}}:${{hex9g(mutation.value_bytes.clone())}}"
}}
priv fn opt_ts9g(value: Option<i64>) -> str {{
    match value {{
        Option.Some(v) => "${{v}}",
        Option.None => "none",
    }}
}}
priv fn opt_bool9g(value: Option<bool>) -> str {{
    match value {{
        Option.Some(v) => bstr(v),
        Option.None => "none",
    }}
}}
priv fn dispatch9g(outcome: {P}.LabelDispatchOutcome) -> str {{
    match outcome {{
        {P}.LabelDispatchOutcome.Unclaimed => "unclaimed",
        {P}.LabelDispatchOutcome.Skipped {{ reason }} =>
            "skipped:${{reason}}",
        {P}.LabelDispatchOutcome.Malformed {{ event }} =>
            "malformed:${{event}}",
        {P}.LabelDispatchOutcome.LabelEdit {{
            label_id, time_ms, action_timestamp_ms, action,
        }} => "edit:${{label_id}}:${{time_ms}}:${{opt_ts9g(action_timestamp_ms)}}:${{match action.name.clone() {{ Option.Some(name) => name.clone(), Option.None => "none" }}}}:${{opt_bool9g(action.deleted)}}",
        {P}.LabelDispatchOutcome.LabelAssociation {{
            label_id, chat_jid, time_ms, action_timestamp_ms, labeled,
        }} => "assoc:${{label_id}}:${{chat_jid.render()}}:${{time_ms}}:${{opt_ts9g(action_timestamp_ms)}}:${{opt_bool9g(labeled)}}",
        {P}.LabelDispatchOutcome.MessageLabelAssociation {{
            label_id, chat_jid, message_id, time_ms,
            action_timestamp_ms, labeled,
        }} => "msg:${{label_id}}:${{chat_jid.render()}}:${{message_id}}:${{time_ms}}:${{opt_ts9g(action_timestamp_ms)}}:${{opt_bool9g(labeled)}}",
        {P}.LabelDispatchOutcome.LabelSublist {{
            predefined_id, chat_jid, removed, sub_list_id,
            action_timestamp_ms,
        }} => "sublist:${{predefined_id}}:${{chat_jid.render()}}:${{bstr(removed)}}:${{opt_ts9g(sub_list_id)}}:${{opt_ts9g(action_timestamp_ms)}}",
    }}
}}
priv fn input9g(index: Vec<str>, operation: i64)
    -> {P}.LabelDispatchInput {{
    {P}.LabelDispatchInput {{
        index: index.clone(),
        operation,
        timestamp_ms: Option.Some(1700000000000),
        edit_present: true,
        edit: {P}.LabelEditFields {{
            name: Option.Some("Work"),
            color: Option.Some(2),
            predefined_id: Option.None,
            deleted: Option.Some(false),
            order_index: Option.None,
            is_active: Option.None,
            list_type: Option.Some(5),
            is_immutable: Option.None,
            mute_end_time_ms: Option.None,
        }},
        association_present: true,
        labeled: Option.Some(true),
        sublist_present: true,
        sub_list_id: Option.Some(0),
        now_ms: 1700000009999,
    }}
}}
"""


def gen_check_9g(case, expect):
    kind = case["kind"]
    if kind == "label.write_create":
        body = (
            f"let mutation = {P}.label_create_mutation("
            '"5", "Work", 2, 1700000000000)?\n'
            "    assert mutation9g(mutation.clone()) == " + expect
        )
    elif kind == "label.write_full":
        body = (
            f'let label = {P}.chat_label_custom("5", "Work")\n'
            "    label.color = Option.Some(0)\n"
            "    label.predefined_id = Option.Some(-1)\n"
            "    label.order_index = Option.Some(3)\n"
            "    label.is_immutable = Option.Some(false)\n"
            "    label.mute_end_time_ms = Option.Some(-5)\n"
            "    label.action_timestamp_ms = Option.Some(999)\n"
            f"    let mutation = {P}.label_write_mutation("
            "label.clone(), 42)?\n"
            f"    assert \"${{hex9g(mutation.value_bytes.clone())}}"
            f":${{bstr({P}.label_list_type_known(0))}}"
            f":${{bstr({P}.label_list_type_known(20))}}"
            f":${{bstr({P}.label_list_type_known(21))}}"
            f":${{bstr({P}.label_list_type_known(-1))}}\" == " + expect
        )
    elif kind == "label.write_refusals":
        body = (
            "    let empty_id = try {\n"
            f"        let written = {P}.label_write_mutation("
            f'{P}.chat_label_custom("", "Work"), 42)?\n'
            "        written.index_parts[0].clone()\n"
            "    } catch {\n"
            "        e => e.message()\n"
            "    }\n"
            "    let empty_name = try {\n"
            f"        let written = {P}.label_write_mutation("
            f'{P}.chat_label_custom("5", ""), 42)?\n'
            "        written.index_parts[0].clone()\n"
            "    } catch {\n"
            "        e => e.message()\n"
            "    }\n"
            f'    let unknown = {P}.chat_label_custom("5", "Work")\n'
            "    unknown.list_type = Option.Some(12345)\n"
            "    let refused = try {\n"
            f"        let written = {P}.label_write_mutation("
            "unknown.clone(), 42)?\n"
            "        written.index_parts[0].clone()\n"
            "    } catch {\n"
            "        e => e.message()\n"
            "    }\n"
            '    assert "${empty_id}|${empty_name}|${refused}" == '
            + expect
        )
    elif kind == "label.write_delete_assoc":
        body = (
            f'let deleted = {P}.label_delete_mutation("5", 42)?\n'
            f"    let added = {P}.label_chat_association_mutation("
            '"5", chat9g(), true, 42)?\n'
            f"    let removed = {P}.label_chat_association_mutation("
            '"5", chat9g(), false, 42)?\n'
            f"    let negative = {P}.label_chat_association_mutation("
            '"5", chat9g(), true, -1)?\n'
            "    assert \"${hex9g(deleted.value_bytes.clone())}"
            ":${mutation9g(added.clone())}"
            ":${hex9g(removed.value_bytes.clone())}"
            ":${bstr(removed.index_bytes == added.index_bytes)}"
            ":${removed.operation}"
            ":${hex9g(negative.value_bytes.clone())}\" == " + expect
        )
    elif kind == "label.write_message":
        body = (
            f"let added = {P}.label_message_association_mutation("
            '"5", chat9g(), "3EB0MSGID", true, 42)?\n'
            f"    let removed = {P}.label_message_association_mutation("
            '"5", chat9g(), "3EB0MSGID", false, 42)?\n'
            "    assert \"${mutation9g(added.clone())}"
            ":${hex9g(removed.value_bytes.clone())}"
            ":${bstr(removed.index_bytes == added.index_bytes)}\" == "
            + expect
        )
    elif kind == "label.index_build":
        body = (
            f"let schema = {P}.label_message_schema()\n"
            "    let refused = try {\n"
            f"        {P}.build_label_index(schema.clone(), "
            '["5", "1@s.whatsapp.net", "ID"])?[0].clone()\n'
            "    } catch {\n"
            "        e => e.message()\n"
            "    }\n"
            f"    let parts = {P}.build_label_index(schema.clone(), "
            '["5", "1@s.whatsapp.net", "ID", "0", "0"])?\n'
            "    let joined = \"\"\n"
            "    for part in parts.clone() {\n"
            '        joined.push("${part},")\n'
            "    }\n"
            f"    let escaped = {P}.label_index_bytes("
            '["x", "a\\"b\\\\c\\u{1}\\u{1f}\\t\\n\\u{7f}é"])\n'
            '    assert "${refused}|${joined}|${hex9g(escaped.clone())}"'
            " == " + expect
        )
    elif kind == "label.batch":
        body = (
            f"let batch = {P}.label_batch_mutations([\n"
            f"        {P}.ChatLabelChange.Add "
            '{ label_id: "5", chat_jid: chat9g() },\n'
            f"        {P}.ChatLabelChange.Remove "
            '{ label_id: "6", chat_jid: chat9g() },\n'
            "    ], 42)?\n"
            f"    let no_changes: Vec<{P}.ChatLabelChange> = []\n"
            f"    let empty: Vec<{P}.LabelWriteMutation> = try {{\n"
            f"        {P}.label_batch_mutations(no_changes.clone(), 42)?\n"
            "    } catch {\n"
            "        e => [dummy9g(e.message())]\n"
            "    }\n"
            f"    let duplicate: Vec<{P}.LabelWriteMutation> = try {{\n"
            f"        {P}.label_batch_mutations([\n"
            f"            {P}.ChatLabelChange.Add "
            '{ label_id: "5", chat_jid: chat9g() },\n'
            f"            {P}.ChatLabelChange.Remove "
            '{ label_id: "5", chat_jid: chat9g() },\n'
            "        ], 42)?\n"
            "    } catch {\n"
            "        e => [dummy9g(e.message())]\n"
            "    }\n"
            f"    let empty_id: Vec<{P}.LabelWriteMutation> = try {{\n"
            f"        {P}.label_batch_mutations([\n"
            f"            {P}.ChatLabelChange.Add "
            '{ label_id: "", chat_jid: chat9g() },\n'
            "        ], 42)?\n"
            "    } catch {\n"
            "        e => [dummy9g(e.message())]\n"
            "    }\n"
            "    assert \"${batch.len()}"
            ":${hex9g(batch[0].value_bytes.clone())}"
            ":${hex9g(batch[1].value_bytes.clone())}"
            ":${hex9g(batch[1].index_bytes.clone())}"
            "|${empty[0].index_parts[0]}"
            "|${duplicate[0].index_parts[0]}"
            "|${empty_id[0].index_parts[0]}\" == " + expect
        )
    elif kind == "label.guard_confirm":
        body = (
            f"let current = match {P}.label_guard_capture(true, false) {{\n"
            f"        {P}.LabelGuardCapture.Current => \"current\",\n"
            f"        {P}.LabelGuardCapture.StaleConnection => \"stale\",\n"
            f"        {P}.LabelGuardCapture.NotConnected => \"none\",\n"
            "    }\n"
            f"    let stale = match {P}.label_guard_capture(false, true) {{\n"
            f"        {P}.LabelGuardCapture.Current => \"current\",\n"
            f"        {P}.LabelGuardCapture.StaleConnection => \"stale\",\n"
            f"        {P}.LabelGuardCapture.NotConnected => \"none\",\n"
            "    }\n"
            f"    let missing = match {P}.label_guard_capture(false, false) {{\n"
            f"        {P}.LabelGuardCapture.Current => \"current\",\n"
            f"        {P}.LabelGuardCapture.StaleConnection => \"stale\",\n"
            f"        {P}.LabelGuardCapture.NotConnected => \"none\",\n"
            "    }\n"
            "    let ensured = try {\n"
            f"        {P}.label_guard_ensure_current(false)?\n"
            '        "current"\n'
            "    } catch {\n"
            "        e => e.message()\n"
            "    }\n"
            "    let verdicts = \"\"\n"
            f"    for outcome in [{P}.label_confirm_write("
            "true, true, Option.Some(8), 7),\n"
            f"        {P}.label_confirm_write(true, true, "
            "Option.Some(7), 7),\n"
            f"        {P}.label_confirm_write(false, true, "
            "Option.Some(8), 7),\n"
            f"        {P}.label_confirm_write(true, false, "
            "Option.Some(8), 7),\n"
            f"        {P}.label_confirm_write(true, true, "
            "Option.None, 7)] {\n"
            "        verdicts.push(match outcome {\n"
            f"            {P}.LabelWriteOutcome.Synced => \"synced,\",\n"
            f"            {P}.LabelWriteOutcome.SyncPending => \"pending,\",\n"
            "        })\n"
            "    }\n"
            '    assert "${current}:${stale}:${missing}|${ensured}'
            '|${verdicts}" == ' + expect
        )
    elif kind == "label.dispatch_edit":
        body = (
            f"let event = {P}.label_dispatch("
            'input9g(["label_edit", "5"], 0))\n'
            '    let missing = input9g(["label_edit", "5"], 0)\n'
            "    missing.edit_present = false\n"
            f"    let malformed = {P}.label_dispatch(missing.clone())\n"
            f"    let skipped = {P}.label_dispatch("
            'input9g(["label_edit"], 0))\n'
            '    assert "${dispatch9g(event)}|${dispatch9g(malformed)}'
            '|${dispatch9g(skipped)}" == ' + expect
        )
    elif kind == "label.dispatch_assoc":
        body = (
            f"let event = {P}.label_dispatch(input9g("
            '["label_jid", "5", "12025550111@s.whatsapp.net"], 0))\n'
            f"    let bad = {P}.label_dispatch(input9g("
            '["label_jid", "5", "not a jid"], 0))\n'
            '    let missing = input9g(["label_jid", "5", '
            '"12025550111@s.whatsapp.net"], 0)\n'
            "    missing.association_present = false\n"
            f"    let malformed = {P}.label_dispatch(missing.clone())\n"
            '    assert "${dispatch9g(event)}|${dispatch9g(bad)}'
            '|${dispatch9g(malformed)}" == ' + expect
        )
    elif kind == "label.dispatch_message":
        body = (
            f"let event = {P}.label_dispatch(input9g("
            '["label_message", "5", "12025550111@s.whatsapp.net", '
            '"3EB0MSGID", "0", "0"], 0))\n'
            f"    let empty = {P}.label_dispatch(input9g("
            '["label_message", "5", "12025550111@s.whatsapp.net", '
            '"", "0", "0"], 0))\n'
            f"    let short = {P}.label_dispatch(input9g("
            '["label_message", "5"], 0))\n'
            '    assert "${dispatch9g(event)}|${dispatch9g(empty)}'
            '|${dispatch9g(short)}" == ' + expect
        )
    elif kind == "label.dispatch_unclaimed":
        body = (
            f"let mute = {P}.label_dispatch(input9g("
            '["mute", "12025550111@s.whatsapp.net"], 0))\n'
            f"    let remove = {P}.label_dispatch("
            'input9g(["label_edit", "5"], 1))\n'
            "    let no_index: Vec<str> = []\n"
            f"    let empty = {P}.label_dispatch("
            "input9g(no_index.clone(), 0))\n"
            f"    let other = {P}.label_dispatch("
            'input9g(["label_edit", "5"], 7))\n'
            '    assert "${dispatch9g(mute)}:${dispatch9g(remove)}'
            ':${dispatch9g(empty)}:${dispatch9g(other)}" == ' + expect
        )
    elif kind == "label.dispatch_sublist":
        body = (
            f"let upsert = {P}.label_dispatch(input9g("
            '["label_sublist", "3", "12025550111@s.whatsapp.net"], 0))\n'
            '    let removal = input9g(["label_sublist", "-2", '
            '"12025550111@s.whatsapp.net"], 1)\n'
            "    removal.sub_list_id = Option.None\n"
            f"    let removed = {P}.label_dispatch(removal.clone())\n"
            f"    let bad = {P}.label_dispatch(input9g("
            '["label_sublist", "x", "12025550111@s.whatsapp.net"], 0))\n'
            '    let missing = input9g(["label_sublist", "3", '
            '"12025550111@s.whatsapp.net"], 0)\n'
            "    missing.sub_list_id = Option.None\n"
            f"    let malformed = {P}.label_dispatch(missing.clone())\n"
            f"    let other = {P}.label_dispatch(input9g("
            '["label_sublist", "3", "12025550111@s.whatsapp.net"], 7))\n'
            '    assert "${dispatch9g(upsert)}|${dispatch9g(removed)}'
            '|${dispatch9g(bad)}|${dispatch9g(malformed)}'
            '|${dispatch9g(other)}" == ' + expect
        )
    elif kind == "label.dispatch_timestamps":
        body = (
            '    let absent = input9g(["label_edit", "5"], 0)\n'
            "    absent.timestamp_ms = Option.None\n"
            f"    let absent_event = {P}.label_dispatch(absent.clone())\n"
            '    let wild = input9g(["label_edit", "5"], 0)\n'
            "    wild.timestamp_ms = Option.Some(8210266876800000)\n"
            f"    let wild_event = {P}.label_dispatch(wild.clone())\n"
            '    let edge = input9g(["label_edit", "5"], 0)\n'
            "    edge.timestamp_ms = Option.Some(-8334601228800000)\n"
            f"    let edge_event = {P}.label_dispatch(edge.clone())\n"
            '    assert "${dispatch9g(absent_event)}'
            "|${dispatch9g(wild_event)}|${dispatch9g(edge_event)}"
            f":${{bstr({P}.label_timestamp_representable("
            "8210266876799999))}"
            f":${{bstr({P}.label_timestamp_representable("
            "-8334601228800001))}\" == " + expect
        )
    elif kind == "label.write_roundtrip":
        body = (
            f'let written = {P}.label_create_mutation("5", "Work", 2, '
            "1700000000000)?\n"
            "    let inbound = input9g(written.index_parts.clone(), "
            "written.operation)\n"
            "    inbound.timestamp_ms = Option.Some(1700000000000)\n"
            f"    let event = {P}.label_dispatch(inbound.clone())\n"
            f"    let assoc = {P}.label_chat_association_mutation("
            '"5", chat9g(), true, 42)?\n'
            "    let assoc_in = input9g(assoc.index_parts.clone(), "
            "assoc.operation)\n"
            "    assoc_in.timestamp_ms = Option.Some(42)\n"
            f"    let assoc_event = {P}.label_dispatch(assoc_in.clone())\n"
            '    assert "${dispatch9g(event)}|${dispatch9g(assoc_event)}"'
            " == " + expect
        )
    elif kind == "label.value_bytes":
        body = (
            f"let fields = {P}.LabelEditFields {{\n"
            '        name: Option.Some(""),\n'
            "        color: Option.Some(-2147483648),\n"
            "        predefined_id: Option.None,\n"
            "        deleted: Option.None,\n"
            "        order_index: Option.None,\n"
            "        is_active: Option.None,\n"
            "        list_type: Option.None,\n"
            "        is_immutable: Option.None,\n"
            "        mute_end_time_ms: Option.None,\n"
            "    }\n"
            "    assert \"${hex9g("
            f"{P}.label_edit_action_bytes(fields.clone()))}}"
            ":${hex9g("
            f"{P}.label_edit_value_bytes(fields.clone(), 0))}}"
            ":${hex9g("
            f"{P}.label_association_action_bytes(false))}}\" == "
            + expect
        )
    else:
        return None
    return body
