#!/usr/bin/env python3
"""Harness generation for parcel 10 slice 10s checks.

Imported by run_checks.py; kinds are prefixed `10s.`.
Fixture data is fixtures/sqlite_kyber.json.
"""

from __future__ import annotations

P = "parcel10_core"

HEAD = [
    "provide { std.sys.Host } {",
    "    let dir = std.r#test.TempDir.with_prefix(\"p10s\")?",
    "    defer std.r#test.TempDir.close_quiet(move dir)",
    "    let path = \"${dir.path()}/store.db\"",
    f"    let cfg = {P}.sqlite_config_default(path.clone())",
]

ROW = (
    f"{P}.KyberPreKeyRow {{ id: %d, record: %s, "
    "last_resort: %s, uploaded: true, created_at_ms: %d }")


def row(i, record, last, created):
    return ROW % (i, record, "true" if last else "false",
                  created)


def live(case: int) -> list[str]:
    lines = list(HEAD)
    if case == 0:
        lines += [
            f"    {P}.sqlite_store_kyber_prekeys(cfg.clone(), [",
            f"        {row(1, '[1, 2]', False, 100)},",
            f"        {row(2, '[3]', True, 200)},",
            "    ])?",
            f"    match {P}.sqlite_load_kyber_prekey("
            "cfg.clone(), 1)? {",
            "        Option.Some(value) => {",
            "            assert value.record == [1, 2]",
            "            assert !value.last_resort",
            "            assert !value.uploaded",
            "            assert value.created_at_ms == 100",
            "        },",
            "        Option.None => assert false,",
            "    }",
            f"    {P}.sqlite_mark_kyber_prekeys_uploaded("
            "cfg.clone(), [1])?",
            f"    match {P}.sqlite_load_kyber_prekey("
            "cfg.clone(), 1)? {",
            "        Option.Some(value) => assert value.uploaded,",
            "        Option.None => assert false,",
            "    }",
            f"    {P}.sqlite_remove_kyber_prekeys("
            "cfg.clone(), [1, 2])?",
            f"    assert {P}.sqlite_load_kyber_prekey(cfg, 1)?"
            ".is_none()",
        ]
    elif case == 1:
        lines += [
            f"    {P}.sqlite_store_kyber_prekeys(cfg.clone(), [",
            f"        {row(1, '[1]', False, 100)},",
            "    ])?",
            f"    {P}.sqlite_store_kyber_prekeys(cfg.clone(), [",
            f"        {row(1, '[1]', True, 999)},",
            "    ])?",
            f"    match {P}.sqlite_load_kyber_prekey("
            "cfg.clone(), 1)? {",
            "        Option.Some(value) => {",
            "            assert !value.last_resort",
            "            assert value.created_at_ms == 100",
            "        },",
            "        Option.None => assert false,",
            "    }",
            "    let refused = try {",
            f"        {P}.sqlite_store_kyber_prekeys("
            "cfg.clone(), [",
            f"            {row(2, '[2]', False, 100)},",
            f"            {row(1, '[9]', False, 100)},",
            "        ])?",
            "        false",
            "    } catch {",
            f"        e => {P}.StoreError.code(e) "
            "== \"InvalidConfig\"",
            "    }",
            "    assert refused",
            f"    assert {P}.sqlite_load_kyber_prekey(cfg, 2)?"
            ".is_none()",
        ]
    elif case == 2:
        lines += [
            f"    {P}.sqlite_store_kyber_prekeys(cfg.clone(), [",
            f"        {row(1, '[1]', True, 100)},",
            f"        {row(2, '[2]', True, 300)},",
            f"        {row(3, '[3]', True, 300)},",
            f"        {row(4, '[4]', False, 999)},",
            "    ])?",
            f"    match {P}.sqlite_load_latest_kyber_last_resort("
            "cfg.clone(), false)? {",
            "        Option.Some(value) => assert value.id == 3,",
            "        Option.None => assert false,",
            "    }",
            f"    {P}.sqlite_mark_kyber_prekeys_uploaded("
            "cfg.clone(), [3])?",
            f"    match {P}.sqlite_load_latest_kyber_last_resort("
            "cfg.clone(), true)? {",
            "        Option.Some(value) => assert value.id == 3,",
            "        Option.None => assert false,",
            "    }",
            f"    match {P}.sqlite_load_latest_kyber_last_resort("
            "cfg, false)? {",
            "        Option.Some(value) => assert value.id == 2,",
            "        Option.None => assert false,",
            "    }",
        ]
    elif case == 3:
        lines += [
            f"    assert !{P}.sqlite_load_pq_migrated("
            "cfg.clone())?",
            f"    assert {P}.sqlite_reserve_kyber_prekey_ids("
            "cfg.clone(), 10)? == 1",
            f"    assert {P}.sqlite_reserve_kyber_prekey_ids("
            "cfg.clone(), 5)? == 11",
            f"    {P}.sqlite_set_kyber_set_plan(cfg.clone(),",
            f"        Option.Some({P}.KyberSetPlan {{",
            "            start: 11, max_keys: 100, batch: 10,",
            "        }))?",
            f"    match {P}.sqlite_load_kyber_set_plan("
            "cfg.clone())? {",
            "        Option.Some(plan) => {",
            "            assert plan.start == 11",
            "            assert plan.max_keys == 100",
            "            assert plan.batch == 10",
            "        },",
            "        Option.None => assert false,",
            "    }",
            f"    {P}.sqlite_set_pq_migrated(cfg.clone(), true)?",
            f"    assert {P}.sqlite_load_pq_migrated("
            "cfg.clone())?",
            f"    assert {P}.sqlite_load_kyber_set_plan("
            "cfg.clone())?.is_none()",
            f"    {P}.sqlite_set_pq_migrated(cfg.clone(), false)?",
            f"    assert !{P}.sqlite_load_pq_migrated("
            "cfg.clone())?",
            f"    assert {P}.sqlite_reserve_kyber_prekey_ids("
            "cfg, 1)? == 16",
        ]
    elif case == 4:
        lines += [
            f"    assert {P}.sqlite_reserve_kyber_prekey_ids("
            "cfg.clone(), 16777213)? == 1",
            f"    assert {P}.sqlite_reserve_kyber_prekey_ids("
            "cfg.clone(), 2)? == 16777214",
            f"    assert {P}.sqlite_reserve_kyber_prekey_ids("
            "cfg.clone(), 1)? == 1",
            "    for bad in [0u32, 16777215] {",
            "        let refused = try {",
            f"            let _ = {P}."
            "sqlite_reserve_kyber_prekey_ids(cfg.clone(), bad)?",
            "            false",
            "        } catch {",
            f"            e => {P}.StoreError.code(e) "
            "== \"InvalidConfig\"",
            "        }",
            "        assert refused",
            "    }",
        ]
    else:
        lines += [
            f"    {P}.sqlite_set_kyber_set_plan(cfg.clone(), "
            "Option.None)?",
            "    let refused = try {",
            f"        {P}.sqlite_set_kyber_set_plan(cfg.clone(),",
            f"            Option.Some({P}.KyberSetPlan {{",
            "                start: 1, max_keys: 10, batch: 2,",
            "            }))?",
            "        false",
            "    } catch {",
            f"        e => {P}.StoreError.code(e) "
            "== \"Database\"",
            "    }",
            "    assert refused",
            f"    {P}.sqlite_set_pq_migrated(cfg.clone(), true)?",
            f"    assert {P}.sqlite_reserve_kyber_prekey_ids("
            "cfg, 3)? == 1",
        ]
    lines.append("}")
    return lines


def gen_10s(fx, check):
    kind, case = check["kind"], check["case"]
    if kind == "10s.live":
        return live(case)
    if kind == "invariant.10s.supports_kyber":
        return [f"assert {P}.sqlite_supports_kyber_prekeys()"]
    raise AssertionError(kind)
