#!/usr/bin/env python3
"""Harness generation for parcel 10 slice 10ab checks.

Imported by run_checks.py; kinds are prefixed `10ab.`.
Fixture data is fixtures/sqlite_pending_cas.json.
"""

from __future__ import annotations

P = "parcel10_core"

HEAD = [
    "provide { std.sys.Host } {",
    "    let dir = std.r#test.TempDir.with_prefix(\"p10ab\")?",
    "    defer std.r#test.TempDir.close_quiet(move dir)",
    "    let path = \"${dir.path()}/store.db\"",
    f"    let cfg = {P}.sqlite_config_default(path.clone())",
]

CHAT = "chat@g.us"
SENDER = "200@lid"


def q(s) -> str:
    return '"' + str(s).replace("\\", "\\\\").replace(
        '"', '\\"').replace("$", "\\$") + '"'


def key(sender=SENDER, mid="m1", chat=CHAT) -> str:
    return (f"{P}.PendingInboundKey {{ chat: {q(chat)}, "
            f"sender: {q(sender)}, id: {q(mid)} }}")


def store(sender, mid, payload, at=100) -> str:
    return (f"    {P}.sqlite_store_pending_inbound("
            f"cfg.clone(), {q(CHAT)}, {q(sender)}, "
            f"{q(mid)}, {payload}, {at})?")


def get(mid, sender=SENDER) -> str:
    return (f"{P}.sqlite_get_pending_inbound(cfg.clone(), "
            f"{q(CHAT)}, {q(sender)}, {q(mid)})?")


def raw(sql: str) -> list[str]:
    return [
        "    {",
        "        let db = bsqlite.Database.open_rw("
        "path.clone())?",
        "        defer bsqlite.Database.close(move db)",
        f"        let _ = db.exec({q(sql)})?",
        "    }",
    ]


def refused(call_lines, code="Validation") -> list[str]:
    lines = ["    let refused = try {"]
    lines += ["    " + line for line in call_lines]
    lines += [
        "        false",
        "    } catch {",
        f"        e => {P}.StoreError.code(e) == {q(code)}",
        "    }",
        "    assert refused",
    ]
    return lines


def live(case: int, fx) -> list[str]:
    lines = list(HEAD)
    err = fx["errors"]
    if case == 0:
        lines += [
            f"    assert {P}.sqlite_read_pending_inbound_bounded("
            f"cfg.clone(), {key()}, 8)?.is_none()",
            store(SENDER, "m1", "[1, 2, 3, 4]"),
            f"    let record = {P}.sqlite_read_pending_inbound_bounded("
            f"cfg.clone(), {key()}, 4)?",
            "    assert record.clone().get()?.bytes == [1, 2, 3, 4]",
            f"    assert {P}.pending_revision_eq("
            "record.clone().get()?.revision.clone(), "
            f"{P}.pending_revision_for_bytes([1, 2, 3, 4]))",
            "    let oversized = try {",
            f"        let _ = {P}.sqlite_read_pending_inbound_bounded("
            f"cfg.clone(), {key()}, 3)?",
            '        ""',
            "    } catch {",
            f"        e => {P}.StoreError.message(e)",
            "    }",
            f"    assert oversized.contains({q(err['oversized'])})",
        ]
        lines += raw(
            "UPDATE pending_inbound_messages SET message = 'text'")
        lines += [
            "    let not_blob = try {",
            f"        let _ = {P}.sqlite_read_pending_inbound_bounded("
            f"cfg.clone(), {key()}, 8)?",
            '        ""',
            "    } catch {",
            f"        e => {P}.StoreError.message(e)",
            "    }",
            f"    assert not_blob.contains({q(err['not_blob'])})",
            f"    let other = {P}.sqlite_config_default(path.clone())",
            "    other.device_id = 2",
            f"    assert {P}.sqlite_read_pending_inbound_bounded("
            f"other, {key()}, 8)?.is_none()",
        ]
    elif case == 1:
        lines += [
            store("200:3@lid", "m1", "[9, 9]"),
            store("300@lid", "m1", "[7]"),
            f"    let found = {P}.sqlite_read_pending_inbound_group_bounded("
            f"cfg.clone(), {key()}, 8)?",
            '    assert found.clone().get()?.0 == "200:3@lid"',
            "    assert found.clone().get()?.1.bytes == [9, 9]",
            f"    assert {P}.sqlite_read_pending_inbound_group_bounded("
            f"cfg.clone(), {key('400@lid')}, 8)?.is_none()",
            store("200:4@lid", "m1", "[8]"),
        ]
        lines += refused([
            f"let _ = {P}.sqlite_read_pending_inbound_group_bounded("
            f"cfg.clone(), {key()}, 8)?"])
        lines += [
            '    let long_sender = ""',
            "    for _i in 0..129 {",
            '        long_sender.push("a")',
            "    }",
            "    let refused_long = try {",
            f"        let _ = {P}.sqlite_read_pending_inbound_group_bounded("
            f"cfg.clone(), {P}.PendingInboundKey {{ chat: {q(CHAT)}, "
            f"sender: long_sender, id: \"m1\" }}, 8)?",
            '        ""',
            "    } catch {",
            f"        e => {P}.StoreError.message(e)",
            "    }",
            f"    assert refused_long.contains({q(err['group_sender'])})",
        ]
    elif case == 2:
        def replace(expected, payload, at):
            return (f"{P}.sqlite_replace_pending_inbound_if("
                    f"cfg.clone(), {key()}, {expected}, "
                    f"{P}.pending_inbound_payload_new({payload}), "
                    f"8, {at})?")
        def delete(expected):
            return (f"{P}.sqlite_delete_pending_inbound_if("
                    f"cfg.clone(), {key()}, {expected}, 8)?")
        missing = f"{P}.pending_revision_missing()"
        rev12 = f"{P}.pending_revision_for_bytes([1, 2])"
        lines += [
            f"    assert {replace(missing, '[1, 2]', 100)}"
            f" == {P}.PendingInboundMutation.Applied",
            f"    assert {replace(missing, '[1, 2]', 101)}"
            f" == {P}.PendingInboundMutation.Applied",
            f"    assert {replace(f'{P}.pending_revision_for_bytes([5])', '[3]', 102)}"
            f" == {P}.PendingInboundMutation.Conflict",
            f"    assert {get('m1')} == Option.Some([1, 2])",
            f"    assert {replace(rev12, '[3, 4, 5]', 103)}"
            f" == {P}.PendingInboundMutation.Applied",
            "    let oversized = try {",
            f"        let _ = {replace(f'{P}.pending_revision_for_bytes([3, 4, 5])', '[1, 2, 3, 4, 5, 6, 7, 8, 9]', 104)}",
            '        ""',
            "    } catch {",
            f"        e => {P}.StoreError.message(e)",
            "    }",
            f"    assert oversized.contains({q(err['replacement'])})",
            f"    assert {delete(rev12)}"
            f" == {P}.PendingInboundMutation.Conflict",
            f"    assert {delete(f'{P}.pending_revision_for_bytes([3, 4, 5])')}"
            f" == {P}.PendingInboundMutation.Applied",
            f"    assert {get('m1')}.is_none()",
            f"    assert {delete(f'{P}.pending_revision_for_bytes([3, 4, 5])')}"
            f" == {P}.PendingInboundMutation.Conflict",
            f"    assert {delete(missing)}"
            f" == {P}.PendingInboundMutation.Applied",
        ]
    elif case == 3:
        lines += [store(SENDER, "m1", "[1, 2, 3, 4, 5]")]
        lines += refused([
            f"let _ = {P}.sqlite_delete_pending_inbound_if("
            f"cfg.clone(), {key()}, "
            f"{P}.pending_revision_for_bytes([1, 2, 3, 4, 5]), 4)?"])
        lines += [
            f"    assert {get('m1')} == Option.Some([1, 2, 3, 4, 5])",
        ]
    elif case == 4:
        def batch(rows, barrier="false"):
            return (f"{P}.sqlite_insert_pending_batch_if_missing("
                    f"cfg.clone(), {rows}, 8, 101, {barrier})?")
        def row(mid, payload):
            return (f"({key(mid=mid)}, "
                    f"{P}.pending_inbound_payload_new({payload}))")
        lines += [
            "    let barrier = try {",
            f"        let _ = {batch('[]', 'true')}",
            '        ""',
            "    } catch {",
            f"        e => {P}.StoreError.message(e)",
            "    }",
            f"    assert barrier.contains({q(err['batch_barrier'])})",
            f"    assert {batch('[]')}"
            f" == {P}.PendingInboundMutation.Applied",
            "    let oversized = try {",
            f"        let _ = {batch('[' + row('m1', '[1, 2, 3, 4, 5, 6, 7, 8, 9]') + ']')}",
            '        ""',
            "    } catch {",
            f"        e => {P}.StoreError.message(e)",
            "    }",
            f"    assert oversized.contains({q(err['batch_oversized'])})",
            store(SENDER, "m2", "[2]"),
            f"    assert {batch('[' + row('m1', '[1]') + ', ' + row('m2', '[2]') + ']')}"
            f" == {P}.PendingInboundMutation.Applied",
            f"    assert {batch('[' + row('m3', '[3]') + ', ' + row('m2', '[9]') + ']')}"
            f" == {P}.PendingInboundMutation.Conflict",
            f"    assert {get('m3')} == Option.Some([3])",
            f"    assert {get('m2')} == Option.Some([2])",
        ]
    elif case == 5:
        def batch(rows, barrier="false"):
            return (f"{P}.sqlite_delete_pending_inbound_batch_if("
                    f"cfg.clone(), {rows}, 8, {barrier})?")
        def row(mid, payload):
            return (f"({key(mid=mid)}, "
                    f"{P}.pending_revision_for_bytes({payload}))")
        lines += [
            store(SENDER, "m1", "[1]"),
            store(SENDER, "m2", "[2]"),
            store(SENDER, "m3", "[3]"),
            f"    assert {batch('[' + row('m1', '[1]') + ']')}.is_none()",
            f"    assert {batch('[' + row('m1', '[1]') + ', ' + row('m2', '[2]') + ']', 'true')}.is_none()",
            f"    assert {batch('[' + row('m1', '[1]') + ', ' + row('m2', '[9]') + ', ' + row('m3', '[3]') + ']')}"
            f" == Option.Some({P}.PendingInboundMutation.Conflict)",
            f"    assert {get('m1')}.is_none()",
            f"    assert {get('m2')} == Option.Some([2])",
            f"    assert {get('m3')}.is_none()",
            store(SENDER, "m4", "[4]"),
            f"    assert {batch('[' + row('m2', '[2]') + ', ' + row('m4', '[4]') + ']')}"
            f" == Option.Some({P}.PendingInboundMutation.Applied)",
            f"    assert {get('m2')}.is_none()",
        ]
    elif case == 6:
        lines += [
            store(SENDER, "m1", "[]"),
            f"    let record = {P}.sqlite_read_pending_inbound_bounded("
            f"cfg.clone(), {key()}, 0)?",
            "    assert record.clone().get()?.bytes.is_empty()",
            f"    assert {P}.pending_revision_eq("
            "record.clone().get()?.revision.clone(), "
            f"{P}.pending_revision_for_bytes([]))",
        ]
    elif case == 7:
        lines += [store("200:3@lid", "m1", "[1, 2, 3, 4, 5]")]
        lines += refused([
            f"let _ = {P}.sqlite_read_pending_inbound_group_bounded("
            f"cfg.clone(), {key()}, 4)?"])
    elif case == 8:
        lines += [
            store(SENDER, "m1", "[1]", at=100),
            f"    assert {P}.sqlite_replace_pending_inbound_if("
            f"cfg.clone(), {key()}, "
            f"{P}.pending_revision_for_bytes([1]), "
            f"{P}.pending_inbound_payload_new([2]), 8, 200)?"
            f" == {P}.PendingInboundMutation.Applied",
            f"    assert {P}.sqlite_delete_expired_pending_inbound("
            "cfg.clone(), 150)? == 0",
            f"    assert {P}.sqlite_delete_expired_pending_inbound("
            "cfg.clone(), 201)? == 1",
        ]
    elif case == 9:
        def batch(rows):
            return (f"{P}.sqlite_insert_pending_batch_if_missing("
                    f"cfg.clone(), {rows}, 8, 101, false)?")
        def row(mid, payload):
            return (f"({key(mid=mid)}, "
                    f"{P}.pending_inbound_payload_new({payload}))")
        lines += [
            f"    assert {batch('[' + row('m1', '[1]') + ', ' + row('m1', '[1]') + ']')}"
            f" == {P}.PendingInboundMutation.Applied",
            f"    assert {batch('[' + row('m2', '[2]') + ', ' + row('m2', '[9]') + ']')}"
            f" == {P}.PendingInboundMutation.Conflict",
            f"    assert {get('m2')} == Option.Some([2])",
        ]
    elif case == 10:
        def batch(rows):
            return (f"{P}.sqlite_delete_pending_inbound_batch_if("
                    f"cfg.clone(), {rows}, 8, false)?")
        def row(mid, payload):
            return (f"({key(mid=mid)}, "
                    f"{P}.pending_revision_for_bytes({payload}))")
        missing_row = (f"({key(mid='m9')}, "
                       f"{P}.pending_revision_missing())")
        lines += [
            store(SENDER, "m1", "[1]"),
            f"    assert {batch('[' + row('m1', '[1]') + ', ' + row('m1', '[1]') + ']')}"
            f" == Option.Some({P}.PendingInboundMutation.Conflict)",
            f"    assert {get('m1')}.is_none()",
            f"    assert {batch('[' + missing_row + ', ' + missing_row + ']')}"
            f" == Option.Some({P}.PendingInboundMutation.Applied)",
        ]
    elif case == 11:
        lines += [
            "    let seed: Vec<(str, str, str, Vec<u8>)> = []",
            "    for i in 0..400 {",
            f"        seed.push(({q(CHAT)}, \"s${{i}}@lid\", "
            '"m1", [1]))',
            "    }",
            f"    {P}.sqlite_store_pending_inbound_batch("
            "cfg.clone(), seed.clone(), 100)?",
            f"    assert {P}.sqlite_read_pending_inbound_group_bounded("
            f"cfg.clone(), {key()}, 8)?.is_none()",
            store("s400@lid", "m1", "[1]"),
        ]
        lines += refused([
            f"let _ = {P}.sqlite_read_pending_inbound_group_bounded("
            f"cfg.clone(), {key()}, 8)?"])
    elif case == 12:
        lines += [store(SENDER, "m1", "[1]")]
        lines += raw(
            "UPDATE pending_inbound_messages SET message = 42")
        lines += [
            "    let not_blob = try {",
            f"        let _ = {P}.sqlite_read_pending_inbound_bounded("
            f"cfg.clone(), {key()}, 8)?",
            '        ""',
            "    } catch {",
            f"        e => {P}.StoreError.message(e)",
            "    }",
            f"    assert not_blob.contains({q(err['not_blob'])})",
        ]
    lines.append("}")
    return lines


def gen_10ab(fx, check):
    kind, case = check["kind"], check["case"]
    if kind == "10ab.sql":
        consts = ["SQLITE_PENDING_BOUNDED_SQL",
                  "SQLITE_PENDING_SENDERS_SQL",
                  "SQLITE_PENDING_INSERT_MISSING_SQL"]
        return [f"assert {P}.{consts[case]} == {q(fx['sql'][case])}"]
    if kind == "10ab.live":
        return live(case, fx)
    if kind == "invariant.10ab.supports_batch":
        return [
            f"assert {P}.sqlite_supports_pending_insert_batch(false)",
            f"assert !{P}.sqlite_supports_pending_insert_batch(true)",
        ]
    raise AssertionError(kind)
