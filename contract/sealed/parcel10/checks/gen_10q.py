#!/usr/bin/env python3
"""Harness generation for parcel 10 slice 10q checks.

Imported by run_checks.py; kinds are prefixed `10q.`.
Fixture data is fixtures/sqlite_migrate.json.
"""

from __future__ import annotations

P = "parcel10_core"


def q(s) -> str:
    return '"' + str(s).replace("\\", "\\\\").replace(
        '"', '\\"').replace("$", "\\$") + '"'


def live(case: int) -> list[str]:
    lines = [
        "provide { std.sys.Host } {",
        "    let dir = std.r#test.TempDir.with_prefix(\"p10q\")?",
        "    defer std.r#test.TempDir.close_quiet(move dir)",
        "    let path = \"${dir.path()}/store.db\"",
        f"    let cfg = {P}.sqlite_config_default(path.clone())",
    ]
    if case == 0:
        lines += [
            f"    assert {P}.sqlite_applied_migrations("
            "cfg.clone())?.is_empty()",
            f"    assert {P}.sqlite_run_pending_migrations("
            "cfg.clone())? == 42",
            f"    let applied = {P}.sqlite_applied_migrations("
            "cfg)?",
            "    assert applied.len() == 42",
            "    assert applied[0] == \"20261220000000\"",
            "    assert applied[41] == \"20250814035031\"",
        ]
    elif case == 1:
        lines += [
            f"    assert {P}.sqlite_run_pending_migrations("
            "cfg.clone())? == 42",
            f"    assert {P}.sqlite_run_pending_migrations("
            "cfg.clone())? == 0",
            f"    assert {P}.sqlite_applied_migrations(cfg)?"
            ".len() == 42",
        ]
    else:
        lines += [
            f"    let rows = {P}.sqlite_backend_roundtrip("
            "cfg.clone(), \"identities\","
            " [(\"alice\", [1, 2, 3])], [\"alice\"])?",
            "    assert rows.len() == 1",
            "    assert rows[0].1 == [1, 2, 3]",
            f"    assert {P}.sqlite_applied_migrations("
            "cfg.clone())?.len() == 42",
            f"    assert {P}.sqlite_journal_mode(cfg)?"
            ".lower() == \"wal\"",
        ]
    lines.append("}")
    return lines


def gen_10q(fx, check):
    kind, case = check["kind"], check["case"]
    if kind == "10q.bodies":
        return [
            f"let bodies = {P}.sqlite_migration_statements()",
            f"assert bodies.len() == {len(fx['counts'])}",
            f"assert bodies[{case}].len() "
            f"== {fx['counts'][case]}",
        ]
    if kind == "10q.statement":
        c = fx["statements"][case]
        return [
            f"let bodies = {P}.sqlite_migration_statements()",
            f"assert bodies[{c['migration']}][{c['index']}] "
            f"== {q(c['sql'])}",
        ]
    if kind == "10q.ledger_ddl":
        return [
            f"assert {P}.SQLITE_LEDGER_DDL "
            f"== {q(fx['ledger_ddl'])}",
        ]
    if kind == "10q.live":
        return live(case)
    if kind == "invariant.10q.bodies_align_registry":
        return [
            f"let registry = {P}.sqlite_migrations()",
            f"let bodies = {P}.sqlite_migration_statements()",
            "assert bodies.len() == registry.len()",
            "let total: u64 = 0",
            "for body in bodies {",
            "    assert !body.is_empty()",
            "    total = total + body.len()",
            "}",
            f"assert total == {fx['total_statements']}",
        ]
    raise AssertionError(kind)
