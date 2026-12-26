#!/usr/bin/env python3
"""Harness generation for parcel 10 slice 10v checks.

Imported by run_checks.py; kinds are prefixed `10v.`.
Fixture data is fixtures/sqlite_lid_base.json.
"""

from __future__ import annotations

P = "parcel10_core"

HEAD = [
    "provide { std.sys.Host } {",
    "    let dir = std.r#test.TempDir.with_prefix(\"p10v\")?",
    "    defer std.r#test.TempDir.close_quiet(move dir)",
    "    let path = \"${dir.path()}/store.db\"",
    f"    let cfg = {P}.sqlite_config_default(path.clone())",
]


def entry(lid, phone, created, source, updated):
    return (f"{P}.LidPnMappingEntry {{ lid: \"{lid}\", "
            f"phone_number: \"{phone}\", "
            f"created_at: {created}, updated_at: {updated}, "
            f"learning_source: \"{source}\" }}")


def live(fx, case: int) -> list[str]:
    lines = list(HEAD)
    if case == 0:
        lines += [
            f"    {P}.sqlite_ensure_device_row(cfg.clone())?",
            f"    {P}.sqlite_put_lid_mappings(cfg.clone(), [])?",
            f"    assert {P}.sqlite_get_lid_mapping("
            "cfg.clone(), \"111@lid\")?.is_none()",
            f"    {P}.sqlite_put_lid_mappings(cfg.clone(), [",
            f"        {entry('111@lid', '222', 10, 'usync', 20)},",
            f"        {entry('333@lid', '222', 11, 'history', 30)},",
            "    ])?",
            f"    match {P}.sqlite_get_pn_mapping("
            "cfg.clone(), \"222\")? {",
            "        Option.Some(value) =>"
            " assert value.lid == \"333@lid\",",
            "        Option.None => assert false,",
            "    }",
            f"    {P}.sqlite_put_lid_mapping(cfg.clone(),",
            f"        {entry('111@lid', '999', 77, 'pairing', 40)})?",
            f"    match {P}.sqlite_get_lid_mapping("
            "cfg.clone(), \"111@lid\")? {",
            "        Option.Some(value) => {",
            "            assert value.phone_number == \"999\"",
            "            assert value.created_at == 10",
            "            assert value.learning_source"
            " == \"pairing\"",
            "            assert value.updated_at == 40",
            "        },",
            "        Option.None => assert false,",
            "    }",
            f"    let all = {P}.sqlite_get_all_lid_mappings(cfg)?",
            "    assert all.len() == 2",
            "    assert all[0].lid == \"111@lid\"",
            "    assert all[1].lid == \"333@lid\"",
        ]
    elif case == 1:
        a = "a@s.whatsapp.net"
        lines += [
            f"    assert !{P}.sqlite_has_same_base_key("
            f"cfg.clone(), \"{a}\", \"m1\", [1])?",
            f"    {P}.sqlite_save_base_key(cfg.clone(), \"{a}\","
            " \"m1\", [1], 100)?",
            f"    assert {P}.sqlite_has_same_base_key("
            f"cfg.clone(), \"{a}\", \"m1\", [1])?",
            f"    {P}.sqlite_save_base_key(cfg.clone(), \"{a}\","
            " \"m1\", [2], 500)?",
            f"    assert {P}.sqlite_has_same_base_key("
            f"cfg.clone(), \"{a}\", \"m1\", [2])?",
            f"    {P}.sqlite_save_base_key(cfg.clone(), \"{a}\","
            " \"m2\", [3], 200)?",
            f"    assert {P}.sqlite_delete_expired_base_keys("
            "cfg.clone(), 100)? == 0",
            f"    assert {P}.sqlite_delete_expired_base_keys("
            "cfg.clone(), 101)? == 1",
            f"    assert !{P}.sqlite_has_same_base_key("
            f"cfg.clone(), \"{a}\", \"m1\", [2])?",
            f"    {P}.sqlite_delete_base_key(cfg.clone(), \"{a}\","
            " \"m2\")?",
            f"    assert !{P}.sqlite_has_same_base_key("
            f"cfg, \"{a}\", \"m2\", [3])?",
        ]
    else:
        lines += [
            f"    let cfg2 = {P}.sqlite_config_default("
            "path.clone())",
            "    cfg2.device_id = 2",
            f"    {P}.sqlite_ensure_device_row(cfg.clone())?",
            f"    {P}.sqlite_put_lid_mapping(cfg.clone(),",
            f"        {entry('111@lid', '222', 10, 'usync', 20)})?",
            f"    assert {P}.sqlite_get_lid_mapping("
            "cfg2.clone(), \"111@lid\")?.is_none()",
            f"    assert {P}.sqlite_get_all_lid_mappings("
            "cfg2.clone())?.is_empty()",
            f"    {P}.sqlite_save_base_key(cfg.clone(),"
            " \"a@s.whatsapp.net\", \"m1\", [1], 100)?",
            f"    assert !{P}.sqlite_has_same_base_key("
            "cfg2.clone(), \"a@s.whatsapp.net\", \"m1\", [1])?",
            f"    assert {P}.sqlite_delete_expired_base_keys("
            "cfg2, 100000)? == 0",
            f"    assert {P}.sqlite_has_same_base_key("
            "cfg, \"a@s.whatsapp.net\", \"m1\", [1])?",
        ]
    lines.append("}")
    return lines


def gen_10v(fx, check):
    kind, case = check["kind"], check["case"]
    if kind == "10v.live":
        return live(fx, case)
    if kind == "invariant.10v.cutoff_wrap":
        return [
            f"assert {P}.sqlite_base_key_cutoff_sql({c['in']})"
            f" == {c['out']}" for c in fx["cutoff_wrap"]
        ]
    raise AssertionError(kind)
