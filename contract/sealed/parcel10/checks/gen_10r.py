#!/usr/bin/env python3
"""Harness generation for parcel 10 slice 10r checks.

Imported by run_checks.py; kinds are prefixed `10r.`.
Fixture data is fixtures/sqlite_packed.json.
"""

from __future__ import annotations

P = "parcel10_core"


def bytes_lit(values) -> str:
    return "[" + ", ".join(str(v) for v in values) + "]"


def live_packed(c) -> list[str]:
    lines = [
        "provide { std.sys.Host } {",
        "    let dir = std.r#test.TempDir.with_prefix(\"p10r\")?",
        "    defer std.r#test.TempDir.close_quiet(move dir)",
        "    let path = \"${dir.path()}/store.db\"",
        f"    let cfg = {P}.sqlite_config_default(path.clone())",
        f"    let batch = {P}.packed_pre_keys_new({c['first']}, "
        f"{bytes_lit(c['bytes'])}, {bytes_lit(c['ends'])})?",
    ]
    if c["removed"] is not None:
        lines.append(
            f"    let batch = {P}.packed_remove(batch, "
            f"{c['removed']}).0")
    uploaded = "true" if c["uploaded"] else "false"
    lines.append(
        f"    {P}.sqlite_store_packed_prekeys(cfg.clone(), "
        f"batch, {uploaded})?")
    for load in c["loads"]:
        if load["expect"] is None:
            expect = "Option.None"
        else:
            expect = f"Option.Some({bytes_lit(load['expect'])})"
        lines.append(
            f"    assert {P}.sqlite_load_prekey(cfg.clone(), "
            f"{load['id']})? == {expect}")
    lines += [
        f"    assert {P}.sqlite_max_prekey_id(cfg)? "
        f"== {c['max_id']}",
        "}",
    ]
    return lines


def live_singular(case: int) -> list[str]:
    lines = [
        "provide { std.sys.Host } {",
        "    let dir = std.r#test.TempDir.with_prefix(\"p10r\")?",
        "    defer std.r#test.TempDir.close_quiet(move dir)",
        "    let path = \"${dir.path()}/store.db\"",
        f"    let cfg = {P}.sqlite_config_default(path.clone())",
    ]
    if case == 0:
        lines += [
            f"    {P}.sqlite_store_prekey(cfg.clone(), 5, "
            "[4, 4], false)?",
            f"    assert {P}.sqlite_load_prekey(cfg.clone(), 5)?"
            " == Option.Some([4, 4])",
            f"    {P}.sqlite_store_prekey(cfg.clone(), 5, "
            "[6], true)?",
            f"    assert {P}.sqlite_load_prekey(cfg.clone(), 5)?"
            " == Option.Some([6])",
            f"    assert {P}.sqlite_prekey_uploaded("
            "cfg.clone(), 5)? == Option.Some(true)",
            f"    {P}.sqlite_remove_prekey(cfg.clone(), 5)?",
            f"    assert {P}.sqlite_load_prekey(cfg, 5)?"
            " == Option.None",
        ]
    else:
        lines += [
            f"    {P}.sqlite_remove_prekey(cfg.clone(), 99)?",
            f"    assert {P}.sqlite_load_prekey(cfg, 99)?"
            " == Option.None",
        ]
    lines.append("}")
    return lines


def gen_10r(fx, check):
    kind, case = check["kind"], check["case"]
    if kind == "10r.packed":
        return live_packed(fx["packed"][case])
    if kind == "10r.singular":
        return live_singular(case)
    if kind == "invariant.10r.packed_records_roundtrip":
        return [
            "provide { std.sys.Host } {",
            "    let dir = std.r#test.TempDir.with_prefix("
            "\"p10r\")?",
            "    defer std.r#test.TempDir.close_quiet(move dir)",
            "    let path = \"${dir.path()}/store.db\"",
            f"    let cfg = {P}.sqlite_config_default("
            "path.clone())",
            f"    let batch = {P}.packed_pre_keys_new(100, "
            "[1, 2, 3, 4, 5, 6], [3, 4, 6])?",
            f"    let records = {P}.packed_records(batch.clone())",
            f"    {P}.sqlite_store_packed_prekeys(cfg.clone(), "
            "batch, false)?",
            "    for record in records {",
            f"        assert {P}.sqlite_load_prekey(cfg.clone(), "
            "record.0)? == Option.Some(record.1.clone())",
            "    }",
            "}",
        ]
    raise AssertionError(kind)
