#!/usr/bin/env python3
"""Harness generation for parcel 10 slice 10ai checks.

Imported by run_checks.py; kinds are prefixed `10ai.`.
Fixture data is fixtures/label_commit.json.
"""

from __future__ import annotations

P = "parcel10_core"
CHAT = "12025550111@s.whatsapp.net"
CHAT2 = "12025550112@s.whatsapp.net"

HEAD = [
    "provide { std.sys.Host } {",
    "    let dir = std.r#test.TempDir.with_prefix(\"p10ai\")?",
    "    defer std.r#test.TempDir.close_quiet(move dir)",
    "    let path = \"${dir.path()}/store.db\"",
    f"    let cfg = {P}.sqlite_config_default(path.clone())",
]
TAIL = ["}"]


def q(s) -> str:
    return '"' + str(s).replace("\\", "\\\\").replace(
        '"', '\\"').replace("$", "\\$") + '"'


def state(version, fill, bootstrapped="true", fatal="false"):
    return (
        f"{P}.HashState {{ version: {version}, "
        f"hash: fx_repeat({fill}, 128), "
        "index_value_map: [], "
        f"mac_mismatch_fatal: {fatal}, "
        f"bootstrapped: {bootstrapped} }}")


def label(label_id, name, order="Option.None",
          list_type="Option.Some(5)",
          predefined="Option.None"):
    return (
        f"{P}.ChatLabel {{ id: {q(label_id)}, "
        f"name: {q(name)}, color: Option.None, "
        f"predefined_id: {predefined}, "
        f"order_index: {order}, is_active: Option.Some(true), "
        f"list_type: {list_type}, is_immutable: Option.None, "
        "mute_end_time_ms: Option.None, "
        "action_timestamp_ms: Option.None }")


def upsert(label_expr):
    return (f"{P}.LabelMutationOp.UpsertLabel "
            f"{{ label: {label_expr} }}")


def membership(label_id, chat, ts):
    return (
        f"{P}.LabelMutationOp.UpsertMembership "
        f"{{ membership: {P}.ChatLabelMembership "
        f"{{ label_id: {q(label_id)}, "
        f"chat_jid: {P}.parse_jid({q(chat)})?, "
        f"action_timestamp_ms: Option.Some({ts}) }} }}")


def commit(replace, ops):
    return (f"Option.Some({P}.LabelCommit "
            f"{{ replace: {replace}, ops: [{ops}] }})")


def snapshot(version, fill, macs, label_commit,
             name="regular", bootstrapped="true"):
    return (
        f"    {P}.sqlite_commit_snapshot_with_labels("
        f"cfg.clone(), {q(name)}, "
        f"{state(version, fill, bootstrapped)}, "
        f"{macs}, {label_commit})?")


def patch(version, fill, removed, added, label_commit,
          bootstrapped="true"):
    return (
        f"    {P}.sqlite_commit_patch_with_labels("
        f"cfg.clone(), \"regular\", "
        f"{state(version, fill, bootstrapped)}, "
        f"{removed}, {added}, {label_commit})?")


def view_code(fn="sqlite_read_chat_labels"):
    return (f"{P}.{fn}(cfg.clone())?"
            ".sync_state.code()")


def ids_of(var):
    return [
        "    let ids = \"\"",
        f"    for entry in {var}.labels {{",
        "        if !ids.is_empty() { ids.push(\",\") }",
        "        ids.push(entry.id.clone())",
        "    }",
    ]


def seed_snapshot():
    ops = ", ".join([
        upsert(label("5", "Work", "Option.Some(1)")),
        upsert(label("3", "Favorites", "Option.Some(0)",
                     "Option.Some(3)")),
        membership("5", CHAT, 10),
        membership("3", CHAT2, 20),
    ])
    return [snapshot(9, 3, "[([1], [10]), ([2], [20])]",
                     commit("true", ops))]


def body(case, fx):
    if case == 0:
        return [
            f"let custom = {P}.chat_label_custom(\"42\", \"Work\")",
            "assert custom.is_custom()",
            "assert custom.list_type == Option.Some(5)",
            "assert custom.is_active == Option.Some(true)",
            f"assert {P}.chat_label_new(\"7\", \"Legacy\")"
            ".is_custom()",
            f"assert {label('8', 'None', list_type='Option.Some(0)')}"
            ".is_custom()",
            f"assert !{label('1', 'New', list_type='Option.None', predefined='Option.Some(1)')}"
            ".is_custom()",
            f"assert !{label('3', 'Fav', list_type='Option.Some(3)')}"
            ".is_custom()",
            f"assert !{P}.chat_label_new("
            "\"__meta_ai_list__\", \"Meta AI\").is_custom()",
            f"assert {label('9', 'Typed', predefined='Option.Some(2)')}"
            ".is_custom()",
        ]
    if case == 1:
        labels = ", ".join([
            label("1a", "Alpha", "Option.Some(1)"),
            label("10", "Ten", "Option.Some(1)"),
            label("2", "Two", "Option.Some(1)"),
            label("5", "First", "Option.Some(0)"),
            label("3", "Last"),
            label("-4", "Neg", "Option.Some(1)"),
            label("100000", "Big", "Option.Some(1)"),
        ])
        lines = [
            f"let labels: Vec<{P}.ChatLabel> = [{labels}]",
            f"let sorted = {P}.sort_chat_labels(labels.clone())",
            "let ids = \"\"",
            "for entry in sorted {",
            "    if !ids.is_empty() { ids.push(\",\") }",
            "    ids.push(entry.id.clone())",
            "}",
            f"assert ids == {q(fx['ids_order'])}",
        ]
        return lines
    if case == 2:
        return [
            f"let view = {P}.build_all_chat_labels_view(",
            f"    Option.Some({state(7, 1)}),",
            "    Option.Some((7, true)),",
            f"    [{P}.chat_label_custom(\"2\", \"Two\")],",
            "    [(\"2\", \"12025550111@lid\", Option.Some(3)),",
            f"     (\"2\", {q(CHAT)}, Option.Some(1)),",
            "     (\"2\", \"12025550110@g.us\", Option.Some(2)),",
            "     (\"2\", \"not a jid@@@\", Option.Some(4))])",
            "assert view.memberships.len() == 3",
            "assert view.memberships[0].chat_jid.render()",
            "    == \"12025550110@g.us\"",
            "assert view.memberships[1].chat_jid.render()",
            f"    == {q(CHAT)}",
            "assert view.memberships[2].chat_jid.render()",
            "    == \"12025550111@lid\"",
        ]
    if case == 3:
        raw = f"[{P}.chat_label_custom(\"2\", \"Two\")]"
        return [
            f"let raw: Vec<{P}.ChatLabel> = {raw}",
            f"assert {P}.build_chat_labels_view(Option.None,",
            "    Option.Some((7, true)), raw.clone(), [])",
            "    .sync_state.code() == \"Uninitialized\"",
            f"assert {P}.build_chat_labels_view(",
            f"    Option.Some({state(7, 1)}), Option.None,",
            "    raw.clone(), []).sync_state.code()",
            "    == \"Uninitialized\"",
            f"assert {P}.build_chat_labels_view(",
            f"    Option.Some({state(7, 1)}),",
            "    Option.Some((6, true)), raw.clone(), [])",
            "    .sync_state.code() == \"Uninitialized\"",
        ]
    if case == 4:
        raw = f"[{P}.chat_label_custom(\"2\", \"Two\")]"
        return [
            f"let raw: Vec<{P}.ChatLabel> = {raw}",
            f"let synced = {P}.build_chat_labels_view(",
            f"    Option.Some({state(7, 1)}),",
            "    Option.Some((7, true)), raw.clone(), [])",
            "assert synced.sync_state.code() == \"Synced:7\"",
            "assert synced.verified_version() == Option.Some(7)",
            "assert !synced.is_complete_empty()",
            f"assert {P}.build_chat_labels_view(",
            f"    Option.Some({state(7, 1, fatal='true')}),",
            "    Option.Some((7, true)), raw.clone(), [])",
            "    .sync_state.code() == \"Partial:7\"",
            f"assert {P}.build_chat_labels_view(",
            f"    Option.Some({state(7, 1, bootstrapped='false')}),",
            "    Option.Some((7, true)), raw.clone(), [])",
            "    .sync_state.code() == \"Partial:7\"",
            f"assert {P}.build_chat_labels_view(",
            f"    Option.Some({state(7, 1)}),",
            "    Option.Some((7, false)), raw.clone(), [])",
            "    .sync_state.code() == \"Partial:7\"",
            f"let empty = {P}.build_chat_labels_view(",
            f"    Option.Some({state(0, 0)}),",
            "    Option.Some((0, true)), [], [])",
            "assert empty.is_complete_empty()",
            "assert empty.version() == Option.Some(0)",
        ]
    if case == 5:
        return [
            f"let state = {state(42, 7, fatal='true')}",
            "state.index_value_map = [",
            "    (\"bb\", [2, 2]), (\"aa\", [1]), (\"bb\", [3])]",
            f"let encoded = {P}.hash_state_encode(state.clone())",
            f"match {P}.hash_state_decode(encoded.clone()) {{",
            "    Option.Some(value) => {",
            "        assert value.version == 42",
            "        assert value.hash.len() == 128",
            "        assert value.hash[0] == 7",
            "        assert value.mac_mismatch_fatal",
            "        assert value.bootstrapped",
            "        assert value.index_value_map.len() == 2",
            "        assert value.index_value_map[0].0 == \"aa\"",
            "        assert value.index_value_map[1].1 == [3]",
            f"        assert {P}.hash_state_encode(value.clone())",
            "            == encoded",
            "    },",
            "    Option.None => assert false,",
            "}",
        ]
    if case == 6:
        return [
            f"let encoded = {P}.hash_state_encode(",
            f"    {P}.hash_state_default())",
            f"assert encoded.len() == {fx['default_wire_len']}",
            "assert encoded[0] == 18",
            f"match {P}.hash_state_decode(encoded.clone()) {{",
            "    Option.Some(value) => {",
            "        assert value.version == 0",
            "        assert value.is_zero_baseline()",
            "        assert !value.bootstrapped",
            "        assert !value.mac_mismatch_fatal",
            "    },",
            "    Option.None => assert false,",
            "}",
            f"assert {P}.hash_state_decode([]).is_none()",
            f"assert {P}.hash_state_decode([255, 255]).is_none()",
            f"let short = {state(1, 1, bootstrapped='false')}",
            "short.hash = [1, 2, 3]",
            f"assert {P}.hash_state_decode(",
            f"    {P}.hash_state_encode(short.clone())).is_none()",
            f"let wrong = {P}.proto_join([",
            f"    {P}.proto_encode_bytes_field(1, [1]),",
            f"    {P}.proto_encode_bytes_field(2, fx_repeat(0, 128))])",
            f"assert {P}.hash_state_decode(wrong.clone()).is_none()",
        ]
    lines = list(HEAD)
    if case == 7:
        lines += [
            f"    assert {view_code()} == \"Uninitialized\"",
        ] + seed_snapshot() + [
            f"    let custom = {P}.sqlite_read_chat_labels("
            "cfg.clone())?",
            "    assert custom.sync_state.code() == \"Synced:9\"",
        ] + ids_of("custom") + [
            f"    assert ids == {q(fx['custom_ids'])}",
            "    assert custom.memberships.len() == 1",
            "    assert custom.chats_for_label(\"5\").len() == 1",
            f"    assert custom.labels_for_chat({P}.parse_jid("
            f"{q(CHAT)})?).len() == 1",
            f"    let all = {P}.sqlite_read_all_chat_labels("
            "cfg.clone())?",
        ] + ids_of("all") + [
            f"    assert ids == {q(fx['all_ids'])}",
            "    assert all.memberships.len() == 2",
            f"    assert {P}.sqlite_get_label_projection("
            "cfg.clone(), \"regular\")?",
            "        == Option.Some((Option.Some(9),",
            "            Option.Some(3)))",
            f"    assert {P}.sqlite_get_mutation_mac("
            "cfg.clone(), \"regular\", [1])?",
            "        == Option.Some([10])",
        ]
    elif case == 8:
        ops = ", ".join([
            upsert(label("5", "Job")),
            f"{P}.LabelMutationOp.DeleteLabel "
            "{ label_id: \"3\" }",
            f"{P}.LabelMutationOp.RemoveMembership "
            f"{{ label_id: \"5\", chat_jid: {P}.parse_jid("
            f"{q(CHAT)})? }}",
        ])
        lines += seed_snapshot() + [
            patch(10, 4, "[[1]]", "[([3], [30])]",
                  commit("false", ops)),
            f"    let view = {P}.sqlite_read_chat_labels("
            "cfg.clone())?",
            "    assert view.sync_state.code() == \"Synced:10\"",
        ] + ids_of("view") + [
            "    assert ids == \"5\"",
            "    assert view.labels[0].name == \"Job\"",
            "    assert view.memberships.is_empty()",
            f"    assert {P}.sqlite_get_mutation_mac("
            "cfg.clone(), \"regular\", [1])?.is_none()",
            f"    assert {P}.sqlite_get_mutation_mac("
            "cfg.clone(), \"regular\", [2])?",
            "        == Option.Some([20])",
            f"    assert {P}.sqlite_get_mutation_mac("
            "cfg.clone(), \"regular\", [3])?",
            "        == Option.Some([30])",
            f"    assert {P}.sqlite_get_label_projection("
            "cfg.clone(), \"regular\")?",
            "        == Option.Some((Option.Some(10),",
            "            Option.Some(3)))",
        ]
    elif case == 9:
        delete = (f"{P}.LabelMutationOp.DeleteLabel "
                  "{ label_id: \"5\" }")
        lines += [
            snapshot(4, 1, "[]", commit("true", delete)),
            f"    assert !{P}.sqlite_chat_label_entries_exist("
            "cfg.clone())?",
            f"    assert {P}.sqlite_get_label_projection("
            "cfg.clone(), \"regular\")?",
            "        == Option.Some((Option.Some(4),",
            "            Option.Some(1)))",
            f"    assert {P}.sqlite_read_chat_labels("
            "cfg.clone())?.is_complete_empty()",
            patch(5, 2, "[]", "[]",
                  commit("false", upsert(label("5", "Work"))),
                  bootstrapped="false"),
            f"    assert {P}.sqlite_chat_label_entries_exist("
            "cfg.clone())?",
            f"    assert {P}.sqlite_get_label_projection("
            "cfg.clone(), \"regular\")?",
            "        == Option.Some((Option.Some(5),",
            "            Option.Some(2)))",
            f"    assert {view_code()} == \"Partial:5\"",
        ]
    elif case == 10:
        lines += seed_snapshot() + [
            f"    {P}.sqlite_set_label_projection("
            "cfg.clone(), \"regular\",",
            "        Option.Some(8), Option.Some(3))?",
            patch(10, 4, "[]", "[([9], [90])]",
                  commit("false", upsert(label("6", "Home")))),
            f"    assert {P}.sqlite_chat_label_entries("
            "cfg.clone())?.is_empty()",
            f"    assert {P}.sqlite_get_label_projection("
            "cfg.clone(), \"regular\")?",
            "        == Option.Some((Option.None, Option.None))",
            f"    assert {view_code()} == \"Uninitialized\"",
            f"    assert {P}.sqlite_get_mutation_mac("
            "cfg.clone(), \"regular\", [9])?",
            "        == Option.Some([90])",
        ]
    elif case == 11:
        lines += [
            f"    {P}.sqlite_set_app_state_version("
            "cfg.clone(), \"regular\",",
            f"        {P}.hash_state_encode("
            f"{P}.hash_state_default()))?",
            f"    {P}.sqlite_set_label_projection("
            "cfg.clone(), \"regular\",",
            "        Option.Some(0), Option.Some(2))?",
            f"    {P}.sqlite_put_chat_label(cfg.clone(),",
            f"        {P}.SqliteChatLabelEntry {{",
            "            label_id: \"5\", chat_jid: \"\",",
            "            name: Option.Some(\"Stale\"),",
            "            color: Option.None,",
            "            predefined_id: Option.None,",
            "            order_index: Option.None,",
            "            is_active: Option.Some(true),",
            "            list_type: Option.Some(5),",
            "            is_immutable: Option.None,",
            "            mute_end_time_ms: Option.None,",
            "            action_timestamp_ms: Option.None })?",
            patch(1, 1, "[]", "[]",
                  commit("false", upsert(label("6", "Home")))),
            f"    let view = {P}.sqlite_read_chat_labels("
            "cfg.clone())?",
        ] + ids_of("view") + [
            "    assert ids == \"6\"",
            "    assert view.sync_state.code() == \"Synced:1\"",
        ]
    elif case == 12:
        lines += seed_snapshot() + [
            patch(10, 4, "[]", "[]", "Option.None"),
            f"    assert {P}.sqlite_get_label_projection("
            "cfg.clone(), \"regular\")?",
            "        == Option.Some((Option.Some(9),",
            "            Option.Some(3)))",
            f"    assert {view_code()} == \"Uninitialized\"",
            f"    assert {P}.sqlite_chat_label_entries("
            "cfg.clone())?.len() == 4",
        ]
    elif case == 13:
        lines += seed_snapshot() + [
            snapshot(11, 5, "[]", "Option.None"),
            f"    assert {P}.sqlite_chat_label_entries("
            "cfg.clone())?.is_empty()",
            f"    assert {P}.sqlite_get_label_projection("
            "cfg.clone(), \"regular\")?",
            "        == Option.Some((Option.None, Option.None))",
            snapshot(2, 1, "[]",
                     commit("true", upsert(label("7", "Nope"))),
                     name="critical_block"),
            f"    assert {P}.sqlite_chat_label_entries("
            "cfg.clone())?.is_empty()",
            f"    assert {P}.sqlite_get_label_projection("
            "cfg.clone(), \"critical_block\")?",
            "        == Option.Some((Option.None, Option.None))",
        ]
    elif case in (14, 15):
        call = [
            f"        {P}.sqlite_commit_app_state_with_labels(",
            "            cfg.clone(), \"regular\",",
            f"            {state(9, 3)},",
            f"            {P}.AppStateMacBatch.Snapshot "
            "{ macs: [] },",
            "            " + commit(
                "true", upsert(label("5", "Work"))) + ",",
            "            Option.Some([1, 2, 3]))?",
        ]
        if case == 14:
            lines += [
                "    let refused = try {",
            ] + call + [
                "        false",
                "    } catch {",
                f"        e => {P}.store_error_detail(e)",
                "            .contains(\"business directory\")",
                "    }",
                "    assert refused",
                f"    assert {P}.sqlite_get_app_state_version("
                "cfg.clone(), \"regular\")?.is_none()",
                f"    assert {P}.sqlite_chat_label_entries("
                "cfg.clone())?.is_empty()",
            ]
        else:
            lines += [
                f"    {P}.sqlite_ensure_device_row(cfg.clone())?",
            ] + [line[4:] if line.startswith("        ")
                 else line for line in call] + [
                f"    assert {P}.sqlite_read_business_directory("
                "cfg.clone())? == Option.Some([1, 2, 3])",
                f"    let view = {P}.sqlite_read_chat_labels("
                "cfg.clone())?",
            ] + ids_of("view") + [
                "    assert ids == \"5\"",
            ]
    elif case == 16:
        lines += seed_snapshot() + [
            f"    {P}.sqlite_delete_app_state_version_"
            "clearing_labels(cfg.clone(), \"critical_block\")?",
            f"    assert {P}.sqlite_chat_label_entries("
            "cfg.clone())?.len() == 4",
            f"    {P}.sqlite_delete_app_state_version_"
            "clearing_labels(cfg.clone(), \"regular\")?",
            f"    assert {P}.sqlite_chat_label_entries("
            "cfg.clone())?.is_empty()",
            f"    assert {P}.sqlite_get_app_state_version("
            "cfg.clone(), \"regular\")?.is_none()",
            f"    assert {view_code()} == \"Uninitialized\"",
        ]
    elif case == 17:
        lines += seed_snapshot() + [
            f"    {P}.sqlite_set_label_projection("
            "cfg.clone(), \"regular\",",
            "        Option.Some(9), Option.Some(9))?",
            f"    assert {view_code()} == \"Uninitialized\"",
            f"    {P}.sqlite_set_label_projection("
            "cfg.clone(), \"regular\",",
            "        Option.Some(9), Option.Some(1))?",
            f"    assert {P}.sqlite_read_chat_labels("
            "cfg.clone())?.is_complete_empty()",
            f"    assert {P}.sqlite_chat_label_entries("
            "cfg.clone())?.len() == 4",
            f"    {P}.sqlite_set_label_projection("
            "cfg.clone(), \"regular\",",
            "        Option.Some(9), Option.Some(3))?",
            "    {",
            "        let db = bsqlite.Database.open_rw("
            "path.clone())?",
            "        defer bsqlite.Database.close(move db)",
            "        let _ = db.exec(\"UPDATE app_state_versions"
            " SET state_data = X'FFFF' WHERE name ="
            " 'regular'\")?",
            "    }",
            f"    assert {view_code()} == \"Uninitialized\"",
        ]
    else:
        raise AssertionError(case)
    return lines + TAIL


def gen_10ai(fx, check):
    if check["kind"] != "10ai.body":
        raise AssertionError(check["kind"])
    return body(check["case"], fx)
