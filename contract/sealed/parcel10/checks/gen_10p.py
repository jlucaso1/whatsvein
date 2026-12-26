#!/usr/bin/env python3
"""Harness generation for parcel 10 slice 10p checks.

Imported by run_checks.py; kinds are prefixed `10p.`.
Fixture data is fixtures/sqlite_wal.json.
"""

from __future__ import annotations

P = "parcel10_core"


def q(s) -> str:
    return '"' + str(s).replace("\\", "\\\\").replace(
        '"', '\\"').replace("$", "\\$") + '"'


def b(v) -> str:
    return "true" if v else "false"


def strs_lit(values) -> str:
    return "[" + ", ".join(q(v) for v in values) + "]"


def wal_live(case: int) -> list[str]:
    lines = [
        "provide { std.sys.Host } {",
        "    let dir = std.r#test.TempDir.with_prefix(\"p10p\")?",
        "    defer std.r#test.TempDir.close_quiet(move dir)",
        "    let path = \"${dir.path()}/store.db\"",
        f"    let cfg = {P}.sqlite_config_default(path.clone())",
        f"    assert {P}.sqlite_journal_mode(cfg.clone())?"
        ".lower() == \"wal\"",
    ]
    if case == 1:
        lines += [
            f"    let rows = {P}.sqlite_backend_roundtrip("
            "cfg.clone(), \"identities\","
            " [(\"alice\", [1, 2, 3])], [\"alice\"])?",
            "    assert rows.len() == 1",
            "    assert rows[0].1 == [1, 2, 3]",
            f"    assert {P}.sqlite_journal_mode(cfg)?"
            ".lower() == \"wal\"",
        ]
    lines.append("}")
    return lines


def gen_10p(fx, check):
    kind, case = check["kind"], check["case"]
    if kind == "10p.pragma":
        return [
            f"let cfg = {P}.sqlite_config_default(\"store.db\")",
            f"let pragmas = {P}.sqlite_pragma_statements(cfg)",
            "assert pragmas.len() == 6",
            f"assert pragmas[{case}] == {q(fx['pragmas'][case])}",
        ]
    if kind == "10p.wal_live":
        return wal_live(case)
    if kind == "10p.decline":
        c = fx["decline"][case]
        expect = ("Option.None" if c["expect"] is None
                  else f"Option.Some({q(c['expect'])})")
        return [
            f"assert {P}.sqlite_reader_decline({q(c['mode'])}, "
            f"{q(c['url'])}, {c['size']}) == {expect}",
        ]
    if kind == "10p.shared_cache":
        c = fx["shared"][case]
        return [
            f"assert {P}.sqlite_is_shared_cache({q(c['url'])}) "
            f"== {b(c['expect'])}",
        ]
    if kind == "10p.registry":
        migs = fx["migrations"]
        if case == 0:
            return [f"assert {P}.sqlite_migrations().len() "
                    f"== {len(migs)}"]
        entry = migs[0] if case == 1 else migs[-1]
        idx = 0 if case == 1 else len(migs) - 1
        return [
            f"let all = {P}.sqlite_migrations()",
            f"assert all[{idx}].0 == {q(entry[0])}",
            f"assert all[{idx}].1 == {q(entry[1])}",
        ]
    if kind == "10p.pending":
        c = fx["pending"][case]
        lines = [
            f"let pending = {P}.sqlite_pending_migrations("
            f"{strs_lit(c['applied'])})",
            f"assert pending.len() == {c['expect_len']}",
        ]
        if c["expect_first"] is not None:
            lines.append(
                f"assert pending[0].0 == {q(c['expect_first'])}")
            lines.append(
                f"assert pending[pending.len() - 1].0 "
                f"== {q(c['expect_last'])}")
        return lines
    if kind == "invariant.10p.pending_partition":
        return [
            f"let all = {P}.sqlite_migrations()",
            "let applied: Vec<str> = []",
            "for i in 0..21 {",
            "    applied.push(all[i].0.clone())",
            "}",
            f"let pending = {P}.sqlite_pending_migrations(applied)",
            "assert pending.len() + 21 == all.len()",
            "assert pending[0].0 == all[21].0",
        ]
    if kind == "invariant.10p.decline_only_without_wal":
        return [
            "for mode in [\"wal\", \"WAL\", \"Wal\"] {",
            f"    assert {P}.sqlite_reader_decline(mode, "
            "\"store.db\", 1) == Option.None",
            "}",
            "for mode in [\"delete\", \"truncate\", \"memory\"] {",
            f"    assert {P}.sqlite_reader_decline(mode, "
            "\"store.db\", 1).is_some()",
            "}",
        ]
    raise KeyError(kind)
