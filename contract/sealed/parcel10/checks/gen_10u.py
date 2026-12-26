#!/usr/bin/env python3
"""Harness generation for parcel 10 slice 10u checks.

Imported by run_checks.py; kinds are prefixed `10u.`.
Fixture data is fixtures/sqlite_msg_secret.json.
"""

from __future__ import annotations

P = "parcel10_core"
CHAT = "chat@s.whatsapp.net"
SENDER = "sender@s.whatsapp.net"

HEAD = [
    "provide { std.sys.Host } {",
    "    let dir = std.r#test.TempDir.with_prefix(\"p10u\")?",
    "    defer std.r#test.TempDir.close_quiet(move dir)",
    "    let path = \"${dir.path()}/store.db\"",
    f"    let cfg = {P}.sqlite_config_default(path.clone())",
]


def entry(msg_id, byte, expires, message_ts,
          chat=CHAT, sender=SENDER):
    secret = "[" + ", ".join([str(byte)] * 32) + "]"
    return (f"{P}.MsgSecretEntry {{ chat: \"{chat}\", "
            f"sender: \"{sender}\", msg_id: \"{msg_id}\", "
            f"secret: {secret}, expires_at: {expires}, "
            f"message_ts: {message_ts} }}")


def put(entries, cfg="cfg.clone()"):
    lines = [f"    assert {P}.sqlite_put_msg_secrets({cfg}, ["]
    lines += [f"        {e}," for e in entries]
    lines.append(f"    ])? == {len(entries)}")
    return lines


def get_byte(msg_id, cfg="cfg.clone()", chat=CHAT,
             sender=SENDER):
    return [
        f"    match {P}.sqlite_get_stored_msg_secret("
        f"{cfg}, \"{chat}\", \"{sender}\", \"{msg_id}\")? {{",
        "        Option.Some(value) => %s,",
        "        Option.None => assert false,",
        "    }",
    ]


def live(fx, case: int) -> list[str]:
    lines = list(HEAD)
    if case == 0:
        lines += [
            f"    assert {P}.sqlite_get_stored_msg_secret("
            f"cfg.clone(), \"{CHAT}\", \"{SENDER}\", \"m1\")?"
            ".is_none()",
        ]
        lines += put([entry("m1", 1, 100, 50),
                      entry("m2", 2, 0, 0)])
        lines += [line % "assert value.secret.bytes[0] == 1"
                  for line in get_byte("m1")]
        lines += [
            f"    match {P}.sqlite_get_stored_msg_secret("
            f"cfg.clone(), \"{CHAT}\", \"{SENDER}\", \"m1\")? {{",
            "        Option.Some(value) => assert"
            " value.message_ts == Option.Some(50),",
            "        Option.None => assert false,",
            "    }",
            f"    match {P}.sqlite_get_stored_msg_secret("
            f"cfg.clone(), \"{CHAT}\", \"{SENDER}\", \"m2\")? {{",
            "        Option.Some(value) => assert"
            " value.message_ts.is_none(),",
            "        Option.None => assert false,",
            "    }",
        ]
        # Replay: secret replaces, expiry/message_ts advance
        # only, so the row survives cutoff 90 and goes at 100.
        lines += put([entry("m1", 9, 80, 40)])
        lines += [line % "assert value.secret.bytes[0] == 9"
                  for line in get_byte("m1")]
        lines += [
            f"    assert {P}.sqlite_delete_expired_msg_secrets("
            "cfg.clone(), 90)? == 0",
            f"    assert {P}.sqlite_delete_expired_msg_secrets("
            "cfg.clone(), 100)? == 1",
        ]
        lines += [line % "assert value.secret.bytes[0] == 2"
                  for line in get_byte("m2", cfg="cfg")]
    elif case == 1:
        lines += put([entry("m1", 1, 100, 50)])
        lines += put([entry("m1", 2, 0, 60)])
        lines += [
            f"    assert {P}.sqlite_delete_expired_msg_secrets("
            "cfg.clone(), 100000)? == 0",
        ]
        lines += put([entry("m1", 3, 100, 70)])
        lines += [
            f"    assert {P}.sqlite_delete_expired_msg_secrets("
            "cfg.clone(), 100000)? == 0",
        ]
        lines += [line % "assert value.secret.bytes[0] == 3"
                  for line in get_byte("m1", cfg="cfg")]
    elif case == 2:
        for row in fx["expired_rows"]:
            lines += put([entry(row["msg_id"], 1,
                                row["expires_at"], 50)])
        lines += [
            f"    assert {P}.sqlite_delete_expired_msg_secrets("
            f"cfg.clone(), {fx['cutoff']})?"
            f" == {fx['deleted']}",
        ]
        for msg_id in fx["kept_ids"]:
            lines += [line % "assert value.secret.bytes[0] == 1"
                      for line in get_byte(msg_id)]
        for msg_id in fx["gone_ids"]:
            lines += [
                f"    assert {P}.sqlite_get_stored_msg_secret("
                f"cfg.clone(), \"{CHAT}\", \"{SENDER}\","
                f" \"{msg_id}\")?.is_none()",
            ]
        lines[-1] = lines[-1].replace("cfg.clone()", "cfg")
    else:
        lines += [
            f"    let cfg2 = {P}.sqlite_config_default("
            "path.clone())",
            "    cfg2.device_id = 2",
        ]
        lines += put([entry("m1", 1, 100, 50)])
        lines += [
            f"    assert {P}.sqlite_get_stored_msg_secret("
            f"cfg2.clone(), \"{CHAT}\", \"{SENDER}\", \"m1\")?"
            ".is_none()",
            f"    assert {P}.sqlite_get_stored_msg_secret("
            f"cfg.clone(), \"{CHAT}\", \"other@s.whatsapp.net\","
            " \"m1\")?.is_none()",
            f"    assert {P}.sqlite_delete_expired_msg_secrets("
            "cfg2.clone(), 100000)? == 0",
        ]
        lines += [line % "assert value.secret.bytes[0] == 1"
                  for line in get_byte("m1", cfg="cfg")]
    lines.append("}")
    return lines


def gen_10u(fx, check):
    kind, case = check["kind"], check["case"]
    if kind == "10u.live":
        return live(fx, case)
    if kind == "invariant.10u.empty_batch":
        return list(HEAD) + [
            f"    assert {P}.sqlite_put_msg_secrets(cfg, [])?"
            " == 0",
            "}",
        ]
    raise AssertionError(kind)
