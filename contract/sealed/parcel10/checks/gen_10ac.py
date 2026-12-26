#!/usr/bin/env python3
"""Harness generation for parcel 10 slice 10ac checks.

Imported by run_checks.py; kinds are prefixed `10ac.`.
Fixture data is fixtures/sqlite_wasa.json.
"""

from __future__ import annotations

P = "parcel10_core"
BOT = "1@bot"
S2 = "2@s.whatsapp.net"
S3 = "3@s.whatsapp.net"

HEAD = [
    "provide { std.sys.Host } {",
    "    let dir = std.r#test.TempDir.with_prefix(\"p10ac\")?",
    "    defer std.r#test.TempDir.close_quiet(move dir)",
    "    let path = \"${dir.path()}/store.db\"",
    f"    let cfg = {P}.sqlite_config_default(path.clone())",
    f"    {P}.sqlite_ensure_device_row(cfg.clone())?",
]


def q(s) -> str:
    return '"' + str(s).replace("\\", "\\\\").replace(
        '"', '\\"').replace("$", "\\$") + '"'


def secret(fill: int) -> str:
    return (f"{P}.message_secret_from_bytes("
            f"[{', '.join([str(fill)] * 32)}])")


def entry(root: str, fill: int, epoch: int,
          active: bool) -> str:
    return (f"{P}.WasaAppStateRootEntry {{ id: {q(root)}, "
            f"secret: {secret(fill)}, epoch: {epoch}, "
            f"is_active: {str(active).lower()} }}")


def appstate(revision: str, sender: str,
             entries: list[str]) -> str:
    return (f"{P}.WasaRootUpdate.AppState {{ revision: "
            f"{revision}, sender_jid: {q(sender)}, "
            f"entries: [{', '.join(entries)}] }}")


def complete(version: int) -> str:
    return f"{P}.wasa_revision_complete({version})"


def mutation(version: int, index: int) -> str:
    return f"{P}.wasa_revision_mutation({version}, {index})"


def live_update(root: str, sender: str, fill: int,
                ts: int) -> str:
    return (f"{P}.WasaRootUpdate.Live {{ root_id: {q(root)}, "
            f"sender_jid: {q(sender)}, "
            f"secret: {secret(fill)}, live_ts: {ts} }}")


def apply(update: str, now: int, cfg: str = "cfg") -> str:
    return (f"{P}.sqlite_apply_wasa_root_update("
            f"{cfg}.clone(), {q(BOT)}, {update}, {now})?")


def hydrate(cfg: str = "cfg") -> str:
    return (f"{P}.sqlite_get_wasa_active_root_with_secret("
            f"{cfg}.clone(), {q(BOT)})?")


def stored(sender: str, root: str, cfg: str = "cfg") -> str:
    return (f"{P}.sqlite_get_stored_msg_secret("
            f"{cfg}.clone(), {q(BOT)}, {q(sender)}, "
            f"{q(root)})?")


def raw(sql: str) -> list[str]:
    return [
        "    {",
        "        let db = bsqlite.Database.open_rw("
        "path.clone())?",
        "        defer bsqlite.Database.close(move db)",
        f"        let _ = db.exec({q(sql)})?",
        "    }",
    ]


def error_contains(call: str, needle: str) -> list[str]:
    return [
        "    let refused = try {",
        f"        let _ = {call}",
        '        ""',
        "    } catch {",
        f"        e => {P}.store_error_detail(e)",
        "    }",
        f"    assert refused.contains({q(needle)})",
    ]


def json_case(case: int, fx) -> list[str]:
    err = fx["errors"]["history"]
    if case == 0:
        return [
            f"let history = {P}.WasaRootHistory {{ "
            f"known: [(\"b\", {q(S2)}), (\"a\", {q(S2)})], "
            "retired: [\"z\", \"y\", \"z\"], "
            f"last_app_state: Option.Some({mutation(5, 2)}) }}",
            f"assert {P}.wasa_history_to_json(history.clone())"
            f" == {q(fx['json']['mutation'])}",
            f"let decoded = {P}.wasa_history_from_json("
            f"{P}.wasa_history_to_json(history.clone()))?",
            f"assert {P}.wasa_history_eq(decoded.clone(), "
            f"{P}.WasaRootHistory {{ known: "
            f"[(\"a\", {q(S2)}), (\"b\", {q(S2)})], "
            "retired: [\"y\", \"z\"], "
            f"last_app_state: Option.Some({mutation(5, 2)}) "
            "})",
        ]
    if case == 1:
        return [
            f"assert {P}.wasa_history_to_json("
            f"{P}.wasa_history_default())"
            f" == {q(fx['json']['empty'])}",
            f"let decoded = {P}.wasa_history_from_json("
            f"{q(fx['json']['complete_in'])})?",
            f"assert {P}.wasa_history_to_json(decoded.clone())"
            f" == {q(fx['json']['complete_out'])}",
        ]
    if case == 2:
        return [
            f"let decoded = {P}.wasa_history_from_json("
            f"{q(fx['json']['lenient_in'])})?",
            "assert decoded.known.len() == 1",
            'assert decoded.known[0].1 == "new"',
            'assert decoded.retired == ["r"]',
            "assert decoded.last_app_state.is_none()",
        ]
    if case == 3:
        lines = [f"let bad: Vec<str> = "
                 f"[{', '.join(q(x) for x in fx['json']['bad'])}]",
                 "for text in bad {"]
        lines += ["    " + line for line in error_contains(
            f"{P}.wasa_history_from_json(text.clone())?",
            err)]
        lines.append("}")
        return lines
    if case == 4:
        pairs = [
            (mutation(5, 0), mutation(5, 1), -1),
            (mutation(5, 9), complete(5), -1),
            (complete(5), mutation(6, 0), -1),
            (complete(5), complete(5), 0),
            (complete(6), mutation(5, 0), 1),
            (mutation(5, 1), mutation(5, 1), 0),
        ]
        return [
            f"assert {P}.wasa_revision_cmp({a}, {b}) == {want}"
            for a, b, want in pairs
        ]
    if case == 5:
        return [
            f"let decoded = {P}.wasa_history_from_json("
            f"{q(fx['json']['escaped_in'])})?",
            f"assert {P}.wasa_history_to_json(decoded.clone())"
            f" == {q(fx['json']['escaped_out'])}",
        ]
    raise AssertionError(case)


def live(case: int, fx) -> list[str]:
    lines = list(HEAD)
    if case == 0:
        update = appstate(complete(1), S2, [
            entry("root-b", 2, 3, False),
            entry("root-a", 1, 5, True),
            entry("", 9, 99, True),
            entry("root-a", 8, 6, True),
        ])
        lines += [
            f"    assert {hydrate()}.is_none()",
            f"    let applied = {apply(update, 100)}",
            "    assert applied.accepted",
            "    assert applied.hydrated.state.active"
            ".clone().get()?.root_id == \"root-a\"",
            "    assert applied.hydrated.state.epoch"
            " == Option.Some(6)",
            f"    assert {P}.secret_eq(applied.hydrated"
            f".active_secret.clone().get()?, {secret(1)})",
            f"    let row = {P}.sqlite_get_wasa_root("
            f"cfg.clone(), {q(BOT)})?.get()?",
            f"    assert row.root_history"
            f" == {q(fx['json']['applied_row'])}",
            f"    let inactive = {stored(S2, 'root-b')}"
            ".get()?",
            f"    assert {P}.secret_eq(inactive.secret"
            f".clone(), {secret(2)})",
            "    assert inactive.message_ts"
            " == Option.Some(100)",
            f"    let hydrated = {hydrate()}.get()?",
            f"    assert {P}.wasa_root_state_eq("
            "hydrated.state.clone(), "
            "applied.hydrated.state.clone())",
        ]
    elif case == 1:
        update = appstate(complete(2), S2, [
            entry("root-a", 1, 5, True)])
        lines += [
            f"    assert {apply(update, 100)}.accepted",
            f"    let replay = {apply(update, 200)}",
            "    assert !replay.accepted",
            f"    assert {P}.secret_eq(replay.hydrated"
            f".active_secret.clone().get()?, {secret(1)})",
            f"    assert {stored(S2, 'root-a')}.get()?"
            ".message_ts == Option.Some(100)",
            "    let stale = "
            + apply(appstate(complete(3), S2, [
                entry("root-b", 2, 4, True)]), 210),
            "    assert !stale.accepted",
            "    assert stale.hydrated.state.active.clone()"
            ".get()?.root_id == \"root-a\"",
            f"    assert {stored(S2, 'root-b')}.is_none()",
        ]
    elif case == 2:
        lines += [
            "    assert " + apply(appstate(complete(1), S2, [
                entry("root-a", 1, 1, True),
                entry("root-b", 2, 1, False)]), 100)
            + ".accepted",
            "    let second = "
            + apply(appstate(complete(2), S3, [
                entry("root-b", 7, 2, True)]), 110),
            "    assert second.accepted",
            "    assert second.hydrated.state.history"
            ".retired == [\"root-a\"]",
            f"    assert {stored(S2, 'root-a')}.is_none()",
            f"    assert {stored(S2, 'root-b')}.is_none()",
            f"    assert {P}.secret_eq({stored(S3, 'root-b')}"
            f".get()?.secret.clone(), {secret(7)})",
            "    let revoked = "
            + apply(live_update("root-a", S2, 1, 500), 120),
            "    assert !revoked.accepted",
            "    assert revoked.hydrated.state.active"
            ".clone().get()?.root_id == \"root-b\"",
        ]
    elif case == 3:
        lines += [
            "    let empty = "
            + apply(live_update("", S2, 1, 10), 100),
            "    assert !empty.accepted",
            "    assert empty.hydrated.state.active.is_none()",
            f"    assert {P}.sqlite_get_wasa_root("
            f"cfg.clone(), {q(BOT)})?.is_none()",
            "    assert " + apply(appstate(complete(1), S2, [
                entry("root-a", 1, 1, True),
                entry("root-b", 2, 1, False)]), 100)
            + ".accepted",
            "    let known_inactive = "
            + apply(live_update("root-b", S2, 2, 10), 110),
            "    assert !known_inactive.accepted",
            "    let moved = "
            + apply(live_update("root-a", S3, 3, 11), 50),
            "    assert moved.accepted",
            f"    assert {stored(S2, 'root-a')}.is_none()",
            f"    assert {stored(S3, 'root-a')}.get()?"
            ".message_ts == Option.Some(50)",
            "    let stale = "
            + apply(live_update("root-c", S3, 4, 11), 60),
            "    assert !stale.accepted",
        ]
    elif case == 4:
        lines += [
            f"    {P}.sqlite_put_msg_secrets(cfg.clone(), ["
            f"{P}.MsgSecretEntry {{ chat: {q(BOT)}, "
            f"sender: {q(S2)}, msg_id: \"root-a\", "
            f"secret: {secret(9)}.bytes, "
            "expires_at: 999, message_ts: 300 }])?",
            "    assert "
            + apply(live_update("root-a", S2, 1, 10), 100)
            + ".accepted",
            f"    let row = {stored(S2, 'root-a')}.get()?",
            f"    assert {P}.secret_eq(row.secret.clone(), "
            f"{secret(1)})",
            "    assert row.message_ts == Option.Some(300)",
            f"    assert {P}.sqlite_delete_expired_msg_secrets"
            "(cfg.clone(), 2000)? == 0",
        ]
    elif case == 5:
        lines += [
            f"    {P}.sqlite_put_wasa_root(cfg.clone(), "
            f"{P}.SqliteWasaRootRow {{ bot_jid: {q(BOT)}, "
            "root_id: Option.Some(\"root-a\"), "
            f"sender_jid: Option.Some({q(S2)}), "
            "epoch: Option.Some(1), "
            "live_ts: Option.None, "
            f"root_history: {q(fx['json']['seed_row'])} "
            "})?",
            f"    assert {hydrate()}.get()?"
            ".active_secret.is_none()",
        ]
        lines += raw(
            "INSERT INTO msg_secrets (device_id, chat, "
            "sender, msg_id, secret, expires_at, "
            "message_ts) VALUES (1, '1@bot', "
            "'2@s.whatsapp.net', 'root-a', X'0102', 0, 5)")
        lines += error_contains(
            hydrate(), fx["errors"]["bad_secret"])
        lines += raw(
            "UPDATE wasa_active_roots SET "
            "root_history = 'broken'")
        lines += error_contains(
            hydrate(), fx["errors"]["history"])
        lines += error_contains(
            apply(live_update("root-b", S2, 2, 10), 100),
            fx["errors"]["history"])
        lines += raw(
            "UPDATE wasa_active_roots SET root_history = "
            "'{\"known\":{},\"retired\":[]}', "
            "sender_jid = NULL")
        lines += error_contains(
            hydrate(), fx["errors"]["partial"])
    elif case == 6:
        lines += [
            "    assert "
            + apply(live_update("root-live", S2, 4, 42), 100)
            + ".accepted",
            "    let cleared = "
            + apply(appstate(mutation(3, 0), S2, []), 110),
            "    assert cleared.accepted",
            "    assert cleared.hydrated.state.active"
            ".is_none()",
            "    assert cleared.hydrated.active_secret"
            ".is_none()",
            "    assert cleared.hydrated.state.live_ts"
            " == Option.Some(42)",
            "    assert cleared.hydrated.state.history"
            ".retired == [\"root-live\"]",
            f"    assert {stored(S2, 'root-live')}.is_none()",
            "    let replay = "
            + apply(appstate(mutation(3, 0), S2, []), 120),
            "    assert !replay.accepted",
            "    let finished = "
            + apply(appstate(complete(3), S2, [
                entry("root-a", 1, 1, True)]), 130),
            "    assert finished.accepted",
            "    let late_mutation = "
            + apply(appstate(mutation(3, 7), S2, [
                entry("root-b", 2, 2, True)]), 140),
            "    assert !late_mutation.accepted",
        ]
    elif case == 7:
        lines += [
            "    let other = "
            f"{P}.sqlite_config_default(path.clone())",
            "    other.device_id = 2",
            f"    {P}.sqlite_ensure_device_row(other.clone())?",
            "    let inactive_only = "
            + apply(appstate(complete(1), S2, [
                entry("root-a", 1, 3, False),
                entry("root-b", 2, 3, True),
                entry("root-c", 3, 3, True)]), 100),
            "    assert inactive_only.accepted",
            "    assert inactive_only.hydrated.state.active"
            ".clone().get()?.root_id == \"root-b\"",
            f"    assert {hydrate('other')}.is_none()",
            "    assert "
            + apply(live_update("root-a", S3, 9, 5), 100,
                    cfg="other")
            + ".accepted",
            f"    assert {hydrate()}.get()?.state.active"
            ".clone().get()?.root_id == \"root-b\"",
            f"    assert {hydrate('other')}.get()?.state"
            ".active.clone().get()?.root_id == \"root-a\"",
        ]
    else:
        raise AssertionError(case)
    lines.append("}")
    return lines


def gen_10ac(fx, check):
    kind, case = check["kind"], check["case"]
    if kind == "10ac.sql":
        consts = ["SQLITE_WASA_LOAD_SQL",
                  "SQLITE_WASA_UPSERT_SQL",
                  "SQLITE_WASA_SECRET_UPSERT_SQL",
                  "SQLITE_WASA_SECRET_DELETE_SQL",
                  "SQLITE_WASA_SECRET_LOAD_SQL"]
        return [f"assert {P}.{consts[case]}"
                f" == {q(fx['sql'][case])}"]
    if kind == "10ac.json":
        return json_case(case, fx)
    if kind == "10ac.live":
        return live(case, fx)
    if kind == "invariant.10ac.supports":
        return [
            f"assert {P}.sqlite_supports_wasa_active_root()",
            f"assert !{P}."
            "msg_secret_default_supports_wasa_active_root()",
        ]
    raise AssertionError(kind)
