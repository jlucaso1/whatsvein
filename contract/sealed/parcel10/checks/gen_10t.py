#!/usr/bin/env python3
"""Harness generation for parcel 10 slice 10t checks.

Imported by run_checks.py; kinds are prefixed `10t.`.
Fixture data is fixtures/sqlite_tc.json.
"""

from __future__ import annotations

P = "parcel10_core"
A = "a@s.whatsapp.net"
B = "b@s.whatsapp.net"

HEAD = [
    "provide { std.sys.Host } {",
    "    let dir = std.r#test.TempDir.with_prefix(\"p10t\")?",
    "    defer std.r#test.TempDir.close_quiet(move dir)",
    "    let path = \"${dir.path()}/store.db\"",
    f"    let cfg = {P}.sqlite_config_default(path.clone())",
]

ENTRY = (f"{P}.TcTokenEntry {{ token: %s, "
         "token_timestamp: %d, sender_timestamp: %s }")


def entry(token, stamp, sender):
    opt = "Option.None" if sender is None \
        else f"Option.Some({sender})"
    return ENTRY % (token, stamp, opt)


def get(jid, cfg="cfg.clone()"):
    return f"{P}.sqlite_get_tc_token({cfg}, \"{jid}\")?"


def live(fx, case: int) -> list[str]:
    lines = list(HEAD)
    if case == 0:
        lines += [
            f"    assert {get(A)}.is_none()",
            f"    {P}.sqlite_put_tc_token(cfg.clone(), \"{A}\",",
            f"        {entry('[1, 2]', 100, 90)}, 1000)?",
            f"    {P}.sqlite_put_tc_token(cfg.clone(), \"{B}\",",
            f"        {entry('[3]', 200, None)}, 1000)?",
            f"    match {get(A)} {{",
            "        Option.Some(value) => {",
            "            assert value.token == [1, 2]",
            "            assert value.token_timestamp == 100",
            "            assert value.sender_timestamp"
            " == Option.Some(90)",
            "        },",
            "        Option.None => assert false,",
            "    }",
            f"    {P}.sqlite_put_tc_token(cfg.clone(), \"{A}\",",
            f"        {entry('[9]', 300, None)}, 1001)?",
            f"    match {get(A)} {{",
            "        Option.Some(value) => {",
            "            assert value.token == [9]",
            "            assert value.sender_timestamp.is_none()",
            "        },",
            "        Option.None => assert false,",
            "    }",
            f"    let many = {P}.sqlite_get_tc_tokens("
            "cfg.clone(), [",
            f"        \"{B}\", \"missing@s.whatsapp.net\", \"{B}\",",
            "    ])?",
            "    assert many.len() == 3",
            "    assert many[0].is_some()",
            "    assert many[1].is_none()",
            "    assert many[2].is_some()",
            f"    assert {P}.sqlite_all_tc_token_jids("
            "cfg.clone())?",
            f"        == [\"{A}\", \"{B}\"]",
            f"    {P}.sqlite_delete_tc_token(cfg.clone(), \"{A}\")?",
            f"    assert {get(A, 'cfg')}.is_none()",
        ]
    elif case == 1:
        lines += [
            f"    {P}.sqlite_touch_tc_token_sender_timestamp("
            f"cfg.clone(), \"{A}\", 500, 1000)?",
            f"    {P}.sqlite_store_received_tc_token("
            f"cfg.clone(), \"{A}\", [1], 100, 1001)?",
            f"    match {get(A)} {{",
            "        Option.Some(value) => {",
            "            assert value.token == [1]",
            "            assert value.token_timestamp == 100",
            "            assert value.sender_timestamp"
            " == Option.Some(500)",
            "        },",
            "        Option.None => assert false,",
            "    }",
            f"    {P}.sqlite_store_received_tc_token("
            f"cfg.clone(), \"{A}\", [2], 99, 1002)?",
            f"    match {get(A)} {{",
            "        Option.Some(value) =>"
            " assert value.token == [1],",
            "        Option.None => assert false,",
            "    }",
            f"    {P}.sqlite_store_received_tc_token("
            f"cfg.clone(), \"{A}\", [3], 100, 1003)?",
            f"    match {get(A, 'cfg')} {{",
            "        Option.Some(value) =>"
            " assert value.token == [3],",
            "        Option.None => assert false,",
            "    }",
        ]
    elif case == 2:
        lines += [
            f"    {P}.sqlite_put_tc_token(cfg.clone(), \"{A}\",",
            f"        {entry('[1]', 100, 500)}, 1000)?",
            f"    {P}.sqlite_touch_tc_token_sender_timestamp("
            f"cfg.clone(), \"{A}\", 400, 1001)?",
            f"    match {get(A)} {{",
            "        Option.Some(value) => {",
            "            assert value.token == [1]",
            "            assert value.sender_timestamp"
            " == Option.Some(500)",
            "        },",
            "        Option.None => assert false,",
            "    }",
            f"    {P}.sqlite_touch_tc_token_sender_timestamp("
            f"cfg.clone(), \"{A}\", 600, 1002)?",
            f"    {P}.sqlite_touch_tc_token_sender_timestamp("
            f"cfg.clone(), \"{B}\", 700, 1003)?",
            f"    match {get(B)} {{",
            "        Option.Some(value) => {",
            "            assert value.token.is_empty()",
            "            assert value.token_timestamp == 700",
            "            assert value.sender_timestamp"
            " == Option.Some(700)",
            "        },",
            "        Option.None => assert false,",
            "    }",
            f"    match {get(A, 'cfg')} {{",
            "        Option.Some(value) =>"
            " assert value.sender_timestamp"
            " == Option.Some(600),",
            "        Option.None => assert false,",
            "    }",
        ]
    elif case == 3:
        for row in fx["expired_rows"]:
            token = "[" + ", ".join(
                str(b) for b in row["token"]) + "]"
            lines += [
                f"    {P}.sqlite_put_tc_token(cfg.clone(),"
                f" \"{row['jid']}\",",
                f"        {entry(token, row['token_timestamp'], row['sender_timestamp'])}, 1000)?",
            ]
        kept = ", ".join(f"\"{j}\"" for j in fx["kept_jids"])
        lines += [
            f"    assert {P}.sqlite_delete_expired_tc_tokens("
            f"cfg.clone(), {fx['token_cutoff']},"
            f" {fx['sender_cutoff']})?"
            f" == {fx['deleted']}",
            f"    assert {P}.sqlite_all_tc_token_jids(cfg)?"
            f" == [{kept}]",
        ]
    else:
        lines += [
            f"    let cfg2 = {P}.sqlite_config_default("
            "path.clone())",
            "    cfg2.device_id = 2",
            f"    {P}.sqlite_put_tc_token(cfg.clone(), \"{A}\",",
            f"        {entry('[1]', 100, None)}, 1000)?",
            f"    assert {get(A, 'cfg2.clone()')}.is_none()",
            f"    {P}.sqlite_put_tc_token(cfg2.clone(), \"{A}\",",
            f"        {entry('[2]', 200, None)}, 1000)?",
            f"    {P}.sqlite_delete_tc_token(cfg.clone(), \"{A}\")?",
            f"    match {get(A, 'cfg2')} {{",
            "        Option.Some(value) =>"
            " assert value.token == [2],",
            "        Option.None => assert false,",
            "    }",
            f"    assert {P}.sqlite_all_tc_token_jids(cfg)?"
            ".is_empty()",
        ]
    lines.append("}")
    return lines


def gen_10t(fx, check):
    kind, case = check["kind"], check["case"]
    if kind == "10t.live":
        return live(fx, case)
    if kind == "invariant.10t.empty_many":
        return list(HEAD) + [
            f"    assert {P}.sqlite_get_tc_tokens(cfg, [])?"
            ".is_empty()",
            "}",
        ]
    raise AssertionError(kind)
