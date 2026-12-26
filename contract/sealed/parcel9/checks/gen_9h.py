"""Slice 9h sealed-check bodies: directory contents.
Append-only after P9-608.
"""

P = "parcel9_appstate"

PRELUDE_9H = f"""
priv fn bytes9h(text: str) -> Vec<u8> {{
    let out: Vec<u8> = []
    for i in 0..text.len() {{
        out.push(text.byte(i))
    }}
    out
}}
priv fn text9h(bytes: Vec<u8>) -> str {{
    try {{
        {P}.validate_utf8(bytes.clone())?
    }} catch {{
        _ => "invalid"
    }}
}}
priv fn agent9h(name: str, device: Option<i64>, deleted: bool)
    -> {P}.DirectoryAgent {{
    {P}.DirectoryAgent {{
        name: name.clone(), device_id: device, deleted,
    }}
}}
priv fn input9h(emit: bool) -> {P}.DirectoryApplyInput {{
    {P}.DirectoryApplyInput {{
        emit_present: emit,
        emit_full: false,
        alternate: Option.None,
        verified_alternate: Option.None,
        announce_alternates: [],
        push_name: "Me",
        own_device: Option.Some(0),
    }}
}}
priv fn chat9h(raw: str) -> {P}.LabelJid {{
    match {P}.label_parse_jid(raw.clone()) {{
        Option.Some(jid) => jid.clone(),
        Option.None => {P}.LabelJid {{
            user: "0", server: "s.whatsapp.net", device: 0, agent: 0,
        }},
    }}
}}
priv fn seq9h(directory: {P}.Directory, key: str) -> str {{
    match {P}.directory_entry(directory.clone(), key.clone()) {{
        Option.Some(entry) => "${{entry.agent}}@${{entry.sequence}}",
        Option.None => "none",
    }}
}}
priv fn opt9h(value: Option<str>) -> str {{
    match value {{
        Option.Some(text) => text.clone(),
        Option.None => "none",
    }}
}}
priv fn event9h(event: {P}.DirectoryEvent) -> str {{
    match event {{
        {P}.DirectoryEvent.DeviceAgent {{
            agent_id, agent, from_full_sync,
        }} => "agent:${{agent_id}}:${{match agent.clone() {{
            Option.Some(view) =>
                "${{view.name}}:${{bstr(view.is_me)}}:${{bstr(view.deleted)}}",
            Option.None => "none",
        }}}}:${{bstr(from_full_sync)}}",
        {P}.DirectoryEvent.ChatAssignment {{
            chat, agent_id, from_full_sync,
        }} => "chat:${{chat.render()}}:${{opt9h(agent_id)}}:${{bstr(from_full_sync)}}",
    }}
}}
priv fn events9h(events: Vec<{P}.DirectoryEvent>) -> str {{
    let out = ""
    for event in events {{
        if !out.is_empty() {{
            out.push("|")
        }}
        out.push(event9h(event.clone()))
    }}
    out
}}
priv fn sample9h() -> {P}.Directory {{
    let d = {P}.directory_empty()
    d = {P}.directory_insert_agent(
        d.clone(), "b", agent9h("Bee", Option.None, true))
    d = {P}.directory_insert_agent(
        d.clone(), "a", agent9h("Ana", Option.Some(0), false))
    d = {P}.directory_insert_entry(
        d.clone(), "2@s.whatsapp.net", "a", 5)
    d = {P}.directory_insert_entry(
        d.clone(), "1@lid", "",
        {P}.DIRECTORY_LIVE_ORDER_TAG | 3)
    d.sequence = 5
    let pending = {P}.directory_empty()
    pending.sequence = 1
    d.pending = [pending]
    d.previous = [{P}.directory_empty()]
    d
}}
"""


def gen_check_9h(case, expect):
    kind = case["kind"]
    if kind == "directory.json_shape":
        body = (
            f"let json = text9h({P}.directory_to_json_bytes("
            "sample9h()))\n"
            "    assert json == " + expect
        )
    elif kind == "directory.json_roundtrip":
        body = (
            f"let json = text9h({P}.directory_to_json_bytes("
            "sample9h()))\n"
            f"    let back = {P}.directory_from_json_bytes("
            "bytes9h(json.clone()))?\n"
            '    assert "${back.sequence}:${back.pending.len()}'
            ':${bstr(back.previous.is_empty())}'
            ':${bstr(text9h(' + P + ".directory_to_json_bytes("
            'back.clone())) == json)}" == ' + expect
        )
    elif kind == "directory.json_defaults":
        body = (
            f"let d = {P}.directory_from_json_bytes(bytes9h("
            '"{\\"chats\\":{\\"1@lid\\":\\"a\\",\\"1@lid\\":\\"b\\",'
            '\\"2@lid\\":\\"a\\"},\\"agents\\":{},'
            '\\"extra\\":[1,{\\"x\\":true}],'
            '\\"order\\":{\\"1@lid\\":7,\\"9@lid\\":3}}"))?\n'
            '    assert "${d.sequence}:'
            '${opt9h(' + P + '.directory_current(d.clone(), "1@lid", '
            "Option.None))}"
            ':${seq9h(d.clone(), "1@lid")}'
            ':${seq9h(d.clone(), "2@lid")}'
            ':${seq9h(d.clone(), "9@lid")}'
            ':${bstr(d.pending.is_empty())}" == ' + expect
        )
    elif kind == "directory.json_refusals":
        body = (
            "let refused = [\n"
            '        "{\\"agents\\":{}}",\n'
            '        "{\\"agents\\":{},\\"chats\\":{},\\"chats\\":{}}",\n'
            '        "{\\"agents\\":{\\"a\\":{\\"name\\":\\"A\\",'
            '\\"deleted\\":false}},\\"chats\\":{}}",\n'
            '        "{\\"agents\\":{\\"a\\":{\\"name\\":\\"A\\",'
            '\\"device_id\\":2147483648,\\"deleted\\":false}},'
            '\\"chats\\":{}}",\n'
            '        "{\\"agents\\":{},\\"chats\\":{},'
            '\\"sequence\\":-1}",\n'
            '        "{\\"agents\\":{},\\"chats\\":{},'
            '\\"sequence\\":1.0}",\n'
            '        "{\\"agents\\":{},\\"chats\\":{}} trailing",\n'
            '        "{\\"agents\\":[],\\"chats\\":{}}",\n'
            "    ]\n"
            '    let out = ""\n'
            "    for raw in refused {\n"
            "        let outcome = try {\n"
            f"            let parsed = {P}.directory_from_json_bytes("
            "bytes9h(raw.clone()))?\n"
            '            "ok"\n'
            "        } catch {\n"
            "            e => e.message()\n"
            "        }\n"
            '        if !out.is_empty() { out.push("|") }\n'
            "        out.push(outcome.clone())\n"
            "    }\n"
            "    assert out == " + expect
        )
    elif kind == "directory.merge_announced":
        body = (
            f"let obligation = {P}.directory_empty()\n"
            f"    obligation = {P}.directory_insert_agent("
            'obligation.clone(), "a", '
            'agent9h("Old", Option.Some(1), false))\n'
            f"    obligation = {P}.directory_insert_entry("
            'obligation.clone(), "1@lid", "a", 10)\n'
            f"    obligation = {P}.directory_insert_entry("
            'obligation.clone(), "2@lid", "a", '
            f"{P}.DIRECTORY_LIVE_ORDER_TAG | 4)\n"
            f"    obligation = {P}.directory_insert_entry("
            'obligation.clone(), "3@lid", "a", 6)\n'
            f"    let live = {P}.directory_empty()\n"
            f"    live = {P}.directory_insert_agent("
            'live.clone(), "a", agent9h("New", Option.Some(1), false))\n'
            f"    live = {P}.directory_insert_entry("
            'live.clone(), "1@lid", "", 1)\n'
            f"    live = {P}.directory_insert_entry("
            'live.clone(), "2@lid", "b", 2)\n'
            f"    live = {P}.directory_insert_entry("
            'live.clone(), "3@lid", "a", 3)\n'
            f"    live = {P}.directory_insert_entry("
            'live.clone(), "4@lid", "", 4)\n'
            f"    let merged = {P}.directory_merge_announced("
            'obligation.clone(), live.clone(), ["4@lid"])\n'
            '    assert "${seq9h(merged.clone(), "1@lid")}'
            ':${seq9h(merged.clone(), "2@lid")}'
            ':${seq9h(merged.clone(), "3@lid")}'
            ':${seq9h(merged.clone(), "4@lid")}'
            ':${merged.sequence}'
            ':${match ' + P + '.directory_agent(merged.clone(), "a") '
            "{ Option.Some(agent) => agent.name.clone(), "
            'Option.None => "none" }}" == ' + expect
        )
    elif kind == "directory.current_alias":
        body = (
            f"let d = {P}.directory_empty()\n"
            f"    d = {P}.directory_insert_entry("
            'd.clone(), "1@s.whatsapp.net", "a", 5)\n'
            f"    d = {P}.directory_insert_entry("
            'd.clone(), "9@lid", "b", 5)\n'
            '    assert "${opt9h(' + P + ".directory_current("
            'd.clone(), "1@s.whatsapp.net", Option.Some("9@lid")))}'
            ':${bstr(' + P + ".directory_is_current("
            'd.clone(), "1@s.whatsapp.net", Option.Some("9@lid")))}'
            ':${bstr(' + P + ".directory_is_current("
            'd.clone(), "1@s.whatsapp.net", Option.None))}'
            ':${bstr(' + P + ".directory_is_current("
            'd.clone(), "1@s.whatsapp.net", Option.Some("7@lid")))}'
            '" == ' + expect
        )
    elif kind == "directory.refresh_rank":
        body = (
            f"let d = {P}.directory_empty()\n"
            f"    let comparison = {P}.directory_empty()\n"
            f"    let with_entries = {P}.directory_insert_entry("
            'comparison.clone(), "1@lid", "a", 1)\n'
            f"    let with_entries = {P}.directory_insert_entry("
            'with_entries.clone(), "2@lid", "b", 2)\n'
            f"    let with_entries = {P}.directory_insert_entry("
            'with_entries.clone(), "3@lid", "", 3)\n'
            "    with_entries.sequence = 3\n"
            "    d.pending = [with_entries]\n"
            f"    let (next, moved) = {P}."
            "directory_refresh_announced_owner("
            'd.clone(), "1@lid", "c", Option.Some("2@lid"))\n'
            '    assert "${bstr(moved)}'
            ':${seq9h(next.pending[0].clone(), "1@lid")}'
            ':${seq9h(next.pending[0].clone(), "2@lid")}'
            ':${seq9h(next.pending[0].clone(), "3@lid")}'
            ':${next.pending[0].sequence}" == ' + expect
        )
    elif kind == "directory.parse_agent":
        body = (
            "let value: Vec<u8> = [218, 1, 9, 10, 3, 65, 110, 97, "
            "16, 2, 24, 1]\n"
            '    let out = ""\n'
            f'    match {P}.directory_parse_change('
            '["deviceAgent", "a1"], 0, value.clone()) {\n'
            f"        Option.Some({P}.DirectoryChange.Agent "
            "{ id, agent_present, agent }) => {\n"
            '            out = "${id}:${bstr(agent_present)}'
            ':${agent.name}:${match agent.device_id '
            '{ Option.Some(device) => "${device}", '
            'Option.None => "none" }}:${bstr(agent.deleted)}"\n'
            "        }\n"
            '        _ => out = "none",\n'
            "    }\n"
            f'    match {P}.directory_parse_change('
            '["deviceAgent", "a1"], 1, []) {\n'
            f"        Option.Some({P}.DirectoryChange.Agent "
            "{ agent_present, .. }) =>\n"
            '            out.push("|remove:${bstr(agent_present)}"),\n'
            '        _ => out.push("|none"),\n'
            "    }\n"
            f"    out.push(\":\")\n"
            f"    out.push(bstr({P}.directory_parse_change("
            '["deviceAgent", "a1"], 0, []).is_none()))\n'
            f"    out.push(\":\")\n"
            f"    out.push(bstr({P}.directory_parse_change("
            '["deviceAgent", ""], 1, []).is_none()))\n'
            f"    out.push(\":\")\n"
            f"    out.push(bstr({P}.directory_parse_change("
            '["deviceAgent", "a1", "x"], 1, []).is_none()))\n'
            "    assert out == " + expect
        )
    elif kind == "directory.parse_chat":
        body = (
            "let value: Vec<u8> = [154, 2, 4, 10, 2, 97, 49]\n"
            '    let out = ""\n'
            f"    match {P}.directory_parse_change("
            '["agentChatAssignment", '
            '"12025550111:3@s.whatsapp.net"], 0, value.clone()) {\n'
            f"        Option.Some({P}.DirectoryChange.Chat "
            "{ chat, agent_id }) => {\n"
            '            out = "${chat.render()}:${opt9h(agent_id)}"\n'
            "        }\n"
            '        _ => out = "none",\n'
            "    }\n"
            "    let clear: Vec<u8> = [154, 2, 2, 10, 0]\n"
            f"    match {P}.directory_parse_change("
            '["agentChatAssignment", "9@lid"], 0, clear.clone()) {\n'
            f"        Option.Some({P}.DirectoryChange.Chat "
            "{ agent_id, .. }) =>\n"
            '            out.push("|clear:${opt9h(agent_id)}"),\n'
            '        _ => out.push("|none"),\n'
            "    }\n"
            f"    out.push(\":\")\n"
            f"    out.push(bstr({P}.directory_parse_change("
            '["agentChatAssignment", "9@lid"], 1, '
            "value.clone()).is_none()))\n"
            f"    out.push(\":\")\n"
            f"    out.push(bstr({P}.directory_parse_change("
            '["agentChatAssignment", "9"], 0, '
            "value.clone()).is_none()))\n"
            f"    out.push(\":\")\n"
            f"    out.push(bstr({P}.directory_parse_change("
            '["agentChatAssignment", "@lid"], 0, '
            "value.clone()).is_none()))\n"
            "    assert out == " + expect
        )
    elif kind == "directory.apply_pending_announce":
        body = (
            f"let applied = {P}.directory_apply_change("
            f"{P}.directory_empty(), {P}.DirectoryChange.Chat "
            '{ chat: chat9h("12025550111@s.whatsapp.net"), '
            'agent_id: Option.Some("a1") }, input9h(true))\n'
            f"    let announced = {P}.directory_apply_change("
            f"applied.directory.clone(), {P}.DirectoryChange.Agent "
            '{ id: "a1", agent_present: true, '
            'agent: agent9h("Ana", Option.Some(0), false) }, '
            "input9h(true))\n"
            '    assert "${applied.outcome}'
            ':${applied.events.len()}'
            ':${bstr(applied.touch.delivered_clear)}'
            '|${announced.outcome}'
            '|${events9h(announced.events.clone())}" == ' + expect
        )
    elif kind == "directory.apply_remove":
        body = (
            f"let d = {P}.directory_empty()\n"
            f"    d = {P}.directory_insert_agent("
            'd.clone(), "a1", agent9h("Ana", Option.Some(1), false))\n'
            f"    d = {P}.directory_insert_entry("
            'd.clone(), "9@lid", "a1", 1)\n'
            f"    let comparison = {P}.directory_insert_agent("
            f'{P}.directory_empty(), "a1", '
            'agent9h("Ana", Option.Some(1), false))\n'
            "    d.pending = [comparison]\n"
            f"    let removed = {P}.directory_apply_change("
            f"d.clone(), {P}.DirectoryChange.Agent "
            '{ id: "a1", agent_present: false, '
            'agent: agent9h("", Option.None, false) }, '
            "input9h(true))\n"
            '    assert "${removed.outcome}'
            '|${events9h(removed.events.clone())}'
            ':${bstr(' + P + ".directory_agent("
            'removed.directory.clone(), "a1").is_none())}'
            ':${bstr(' + P + ".directory_agent("
            "removed.directory.pending[0].clone(), "
            '"a1").is_none())}'
            ':${seq9h(removed.directory.clone(), "9@lid")}" == '
            + expect
        )
    elif kind == "directory.apply_clear":
        body = (
            f"let d = {P}.directory_empty()\n"
            f"    d = {P}.directory_insert_agent("
            'd.clone(), "a1", agent9h("Ana", Option.Some(1), false))\n'
            f"    d = {P}.directory_insert_entry("
            'd.clone(), "9@lid", "a1", 1)\n'
            f"    let comparison = {P}.directory_insert_entry("
            f'{P}.directory_empty(), "9@lid", "a1", 1)\n'
            "    comparison.sequence = 1\n"
            "    d.pending = [comparison]\n"
            "    d.sequence = 1\n"
            f"    let applied = {P}.directory_apply_change("
            f"d.clone(), {P}.DirectoryChange.Chat "
            '{ chat: chat9h("9@lid"), agent_id: Option.None }, '
            "input9h(true))\n"
            '    assert "${applied.outcome}'
            ':${bstr(applied.touch.delivered_clear)}'
            ':${seq9h(applied.directory.clone(), "9@lid")}'
            ':${seq9h(applied.directory.pending[0].clone(), "9@lid")}'
            '|${events9h(applied.events.clone())}" == ' + expect
        )
    elif kind == "directory.apply_clear_alt_prep":
        body = (
            f"let d = {P}.directory_empty()\n"
            f"    d = {P}.directory_insert_agent("
            'd.clone(), "a1", agent9h("Ana", Option.Some(1), false))\n'
            f"    d = {P}.directory_insert_entry("
            'd.clone(), "9@lid", "a1", 1)\n'
            f"    let comparison = {P}.directory_insert_entry("
            f'{P}.directory_empty(), "9@lid", "a1", 1)\n'
            "    comparison.sequence = 1\n"
            "    d.pending = [comparison]\n"
            "    d.sequence = 1\n"
            "    let input = input9h(true)\n"
            '    input.alternate = Option.Some("12025550111'
            '@s.whatsapp.net")\n'
            f"    let with_alt = {P}.directory_apply_change("
            f"d.clone(), {P}.DirectoryChange.Chat "
            '{ chat: chat9h("9@lid"), agent_id: Option.None }, '
            "input.clone())\n"
            f"    let prepared = {P}.directory_apply_change("
            f"d.clone(), {P}.DirectoryChange.Chat "
            '{ chat: chat9h("9@lid"), agent_id: Option.None }, '
            "input9h(false))\n"
            '    assert "${bstr(with_alt.touch.delivered_clear)}'
            ':${seq9h(with_alt.directory.clone(), "9@lid")}'
            ':${seq9h(with_alt.directory.pending[0].clone(), "9@lid")}'
            '|${prepared.events.len()}'
            ':${seq9h(prepared.directory.pending[0].clone(), "9@lid")}'
            ':${seq9h(prepared.directory.clone(), "9@lid")}" == '
            + expect
        )
    elif kind == "directory.assign_mutation":
        body = (
            f"let mutation = {P}.directory_assign_mutation("
            'chat9h("12025550111:3@s.whatsapp.net"), "a1", '
            "1700000000000)?\n"
            '    assert "${mutation.collection.wire()}'
            ':${mutation.version}:${mutation.operation}'
            ':${mutation.index_parts[0]},${mutation.index_parts[1]},'
            ':${hex_of(mutation.index_bytes.clone())}'
            ':${hex_of(mutation.value_bytes.clone())}" == ' + expect
        )
    elif kind == "directory.unassign_blank":
        body = (
            f"let unassign = {P}.directory_unassign_mutation("
            'chat9h("9@lid"), 42)\n'
            '    let out = hex_of(unassign.value_bytes.clone())\n'
            '    for blank in ["", "  ", "\\t\\n"] {\n'
            "        let outcome = try {\n"
            f"            let written = {P}.directory_assign_mutation("
            'chat9h("9@lid"), blank.clone(), 42)?\n'
            "            written.index_parts[0].clone()\n"
            "        } catch {\n"
            "            e => e.message()\n"
            "        }\n"
            '        out.push("|${outcome}")\n'
            "    }\n"
            "    assert out == " + expect
        )
    elif kind == "directory.roster":
        body = (
            f"let d = {P}.directory_empty()\n"
            f"    d = {P}.directory_insert_agent("
            'd.clone(), "b", agent9h("Bee", Option.Some(2), true))\n'
            f"    d = {P}.directory_insert_agent("
            'd.clone(), "a", agent9h("Ana", Option.Some(0), false))\n'
            f"    d = {P}.directory_insert_entry("
            'd.clone(), "2@lid", "a", 3)\n'
            f"    let roster = {P}.directory_agents_view("
            'd.clone(), "Me", Option.Some(0))\n'
            '    let out = ""\n'
            "    for view in roster {\n"
            '        if !out.is_empty() { out.push("|") }\n'
            '        out.push("${view.id}:${view.name}'
            ':${match view.device_id '
            '{ Option.Some(device) => "${device}", '
            'Option.None => "none" }}'
            ':${bstr(view.deleted)}:${bstr(view.is_me)}")\n'
            "    }\n"
            f"    let assigned = {P}.directory_assigned_agent("
            'd.clone(), chat9h("2:4@lid"), Option.None, "Me", '
            "Option.Some(0))\n"
            '    out.push("|${match assigned.clone() '
            '{ Option.Some(view) => view.id.clone(), '
            'Option.None => "none" }}")\n'
            "    assert out == " + expect
        )
    elif kind == "directory.assigned_chats":
        body = (
            f"let d = {P}.directory_empty()\n"
            f"    d = {P}.directory_insert_agent("
            'd.clone(), "a", agent9h("Ana", Option.Some(0), false))\n'
            f"    d = {P}.directory_insert_entry("
            'd.clone(), "2@lid", "a", 3)\n'
            f"    d = {P}.directory_insert_entry("
            'd.clone(), "1@lid", "a", 2)\n'
            f"    d = {P}.directory_insert_entry("
            'd.clone(), "1@s.whatsapp.net", "b", 4)\n'
            f"    let chats = {P}.directory_assigned_chats("
            f'd.clone(), "a", [{P}.DirectoryAlternate '
            '{ key: "1@lid", '
            'alternate: Option.Some("1@s.whatsapp.net") }])\n'
            '    let out = ""\n'
            "    for chat in chats {\n"
            '        if !out.is_empty() { out.push(",") }\n'
            "        out.push(chat.render())\n"
            "    }\n"
            f"    out.push(\"|${{{P}.directory_assigned_chats("
            'd.clone(), "missing", []).len()}")\n'
            "    assert out == " + expect
        )
    elif kind == "directory.describe_variants":
        body = (
            f"let primary = {P}.directory_describe("
            '"a", agent9h("Ana", Option.Some(0), false), "", '
            "Option.Some(0))\n"
            f"    let other = {P}.directory_describe("
            '"b", agent9h("Bee", Option.Some(2), false), "Me", '
            "Option.None)\n"
            '    assert "${primary.name}:${bstr(primary.is_me)}'
            ':${other.name}:${bstr(other.is_me)}" == ' + expect
        )
    else:
        return None
    return body
