#!/usr/bin/env python3
"""Harness generation for parcel 10 slice 10o checks.

Imported by run_checks.py; kinds are prefixed `10o.`.
Fixture data is fixtures/sqlite_prekeys.json.
"""

from __future__ import annotations

P = "parcel10_core"


def q(s) -> str:
    return '"' + str(s).replace("\\", "\\\\").replace(
        '"', '\\"').replace("$", "\\$") + '"'


def b(v) -> str:
    return "true" if v else "false"


def bytes_lit(hexs: str) -> str:
    data = bytes.fromhex(hexs) if hexs else b""
    return "[" + ", ".join(str(x) for x in data) + "]"


def pairs_lit(pairs) -> str:
    return "[" + ", ".join(
        f"({i}, {bytes_lit(rec)})" for i, rec in pairs) + "]"


def ids_lit(ids) -> str:
    return "[" + ", ".join(str(i) for i in ids) + "]"


def config_lit(device: int) -> list[str]:
    if device == 1:
        return [f"let cfg{device} = {P}.sqlite_config_default("
                "path.clone())"]
    return [f"let cfg{device} = {P}.sqlite_config_default("
            "path.clone())",
            f"cfg{device}.device_id = {device}"]


def live_case(c) -> list[str]:
    lines = [
        "provide { std.sys.Host } {",
        "    let dir = std.r#test.TempDir.with_prefix(\"p10o\")?",
        "    defer std.r#test.TempDir.close_quiet(move dir)",
        "    let path = \"${dir.path()}/store.db\"",
    ]
    devices = sorted({op[1] for op in c["ops"]} |
                     {c["load"][0], c["max"][0],
                      c["signed_all"][0]})
    for device in devices:
        lines += ["    " + line for line in config_lit(device)]
    for op in c["ops"]:
        cfg = f"cfg{op[1]}.clone()"
        if op[0] == "store":
            lines.append(
                f"    {P}.sqlite_store_prekeys_batch({cfg}, "
                f"{pairs_lit(op[2])}, {b(op[3])})?")
        elif op[0] == "mark":
            lines.append(
                f"    {P}.sqlite_mark_prekeys_uploaded({cfg}, "
                f"{ids_lit(op[2])})?")
        elif op[0] == "remove":
            lines.append(
                f"    {P}.sqlite_remove_prekeys_batch({cfg}, "
                f"{ids_lit(op[2])})?")
        elif op[0] == "signed":
            lines.append(
                f"    {P}.sqlite_store_signed_prekey({cfg}, "
                f"{op[2]}, {bytes_lit(op[3])})?")
        elif op[0] == "signed_remove":
            lines.append(
                f"    {P}.sqlite_remove_signed_prekey({cfg}, "
                f"{op[2]})?")
    device, ids = c["load"]
    lines.append(
        f"    assert {P}.sqlite_load_prekeys_batch("
        f"cfg{device}.clone(), {ids_lit(ids)})? == "
        f"{pairs_lit(c['expect_load'])}")
    if "load2" in c:
        device, ids = c["load2"]
        lines.append(
            f"    assert {P}.sqlite_load_prekeys_batch("
            f"cfg{device}.clone(), {ids_lit(ids)})? == "
            f"{pairs_lit(c['expect_load2'])}")
    device = c["load"][0]
    for key_id, uploaded in c["expect_uploaded"]:
        expect = ("Option.None" if uploaded is None
                  else f"Option.Some({b(uploaded)})")
        lines.append(
            f"    assert {P}.sqlite_prekey_uploaded("
            f"cfg{device}.clone(), {key_id})? == {expect}")
    lines.append(
        f"    assert {P}.sqlite_max_prekey_id("
        f"cfg{c['max'][0]}.clone())? == {c['expect_max']}")
    if "max2" in c:
        lines.append(
            f"    assert {P}.sqlite_max_prekey_id("
            f"cfg{c['max2'][0]}.clone())? == {c['expect_max2']}")
    lines.append(
        f"    assert {P}.sqlite_load_all_signed_prekeys("
        f"cfg{c['signed_all'][0]}.clone())? == "
        f"{pairs_lit(c['expect_signed_all'])}")
    if "signed_all2" in c:
        lines.append(
            f"    assert {P}.sqlite_load_all_signed_prekeys("
            f"cfg{c['signed_all2'][0]}.clone())? == "
            f"{pairs_lit(c['expect_signed_all2'])}")
    if "signed_load" in c:
        device = c["signed_load"][0]
        for key_id, record in c["expect_signed_load"]:
            expect = ("Option.None" if record is None
                      else f"Option.Some({bytes_lit(record)})")
            lines.append(
                f"    assert {P}.sqlite_load_signed_prekey("
                f"cfg{device}.clone(), {key_id})? == {expect}")
    lines.append("}")
    return lines


def gen_10o(fx, check):
    kind, case = check["kind"], check["case"]
    if kind == "10o.wrap":
        c = fx["wrap"][case]
        return [
            f"assert {P}.sqlite_prekey_sql_id({c['id']}) "
            f"== {c['sql']}",
            f"assert {P}.sqlite_prekey_id_from_sql({c['sql']}) "
            f"== {c['back']}",
        ]
    if kind == "10o.schema":
        return [
            f"assert {P}.sqlite_schema_statements()"
            f".contains({q(fx['schema'][case])})",
        ]
    if kind == "10o.live_case":
        return live_case(fx["cases"][case])
    if kind == "invariant.10o.wrap_roundtrip":
        return [
            "let ids: Vec<u32> = [0, 1, 2147483647, 2147483648,"
            " 3000000000, 4294967295]",
            "for id in ids {",
            f"    assert {P}.sqlite_prekey_id_from_sql("
            f"{P}.sqlite_prekey_sql_id(id)) == id",
            "}",
        ]
    if kind == "invariant.10o.mark_never_resurrects":
        return live_case({
            "ops": [["store", 1, [[4, "04"]], False],
                    ["remove", 1, [4]], ["mark", 1, [4, 4]]],
            "load": [1, [4]], "expect_load": [],
            "expect_uploaded": [[4, None]],
            "max": [1], "expect_max": 0,
            "signed_all": [1], "expect_signed_all": [],
        })
    if kind == "invariant.10o.device_isolation":
        return live_case({
            "ops": [["store", 1, [[6, "06"]], False],
                    ["remove", 2, [6]], ["mark", 2, [6]]],
            "load": [1, [6]], "expect_load": [[6, "06"]],
            "expect_uploaded": [[6, False]],
            "max": [1], "expect_max": 6,
            "signed_all": [1], "expect_signed_all": [],
        })
    raise KeyError(kind)
