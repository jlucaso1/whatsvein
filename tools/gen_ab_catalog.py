#!/usr/bin/env python3
"""Generate the parcel8 AB props catalog Blood files from the Rust oracle.

Reads iq/abprops.rs and iq/props.rs from the sibling whatsapp-rust checkout
at the parcel8 pin and writes parcels/parcel8-iq-stanza/ab_catalog_*.blood.
Run twice. Output must be byte identical both times.
"""

from __future__ import annotations

import argparse
import hashlib
import re
import sys
from pathlib import Path

PIN = "162a04aa152007cdb9f7fe817dfd8aa6381cc9d2"
EXPECTED_SHA256 = {
    "abprops.rs": "284e890071d42cc87fb31542e9eac3bbdf3a2a78f882b8c836f02449b9549c0d",
    "props.rs": "51d6532d214f2d9775b454c7d6bda57782e90dfcaeaebb7453a43c58edff8220",
}
EXPECTED_COUNTS = {
    "web_all": 3025,
    "group_all": 17,
    "hybrid_all": 460,
    "web_historical": 47,
    "group_historical": 2,
    "hybrid_historical": 8,
    "stale": 90,
    "watched": 40,
}
CHUNK = 650

CONST_RE = re.compile(
    r'pub const (\w+): AbProp\s*=\s*AbProp \{\s*\n'
    r'\s*name: "((?:[^"\\]|\\.)*)",\s*\n'
    r'\s*code: ([\d_]+),\s*\n'
    r'\s*value_type: AbPropType::(\w+),\s*\n'
    r'\s*default: AbDefault::(?P<kind>Bool|Int|Float|Str)\('
    r'(?:(?P<bool>true|false)|(?P<int>-?[\d_]+)|'
    r'(?P<float>-?[\d_.]+(?:e[+-]?[\d_]+)?)|'
    r'\s*"(?P<str>(?:[^"\\]|\\.)*)"\s*,?\s*)\)',
    re.S,
)


def rust_unescape(raw: str) -> str:
    out: list[str] = []
    i = 0
    while i < len(raw):
        c = raw[i]
        if c != "\\":
            out.append(c)
            i += 1
            continue
        nxt = raw[i + 1]
        if nxt == "n":
            out.append("\n")
            i += 2
        elif nxt == "r":
            out.append("\r")
            i += 2
        elif nxt == "t":
            out.append("\t")
            i += 2
        elif nxt == "0":
            out.append("\0")
            i += 2
        elif nxt == "u":
            end = raw.index("}", i)
            out.append(chr(int(raw[i + 3 : end], 16)))
            i = end + 1
        else:
            out.append(nxt)
            i += 2
    return "".join(out)


def blood_str(value: str) -> str:
    out = []
    for c in value:
        if c == '"':
            out.append('\\"')
        elif c == "\\":
            out.append("\\\\")
        elif c == "\n":
            out.append("\\n")
        elif c == "\r":
            out.append("\\r")
        elif c == "\t":
            out.append("\\t")
        elif ord(c) < 32 or ord(c) == 127:
            out.append("\\u{%x}" % ord(c))
        else:
            out.append(c)
    result = '"' + "".join(out) + '"'
    if re.search(r'\$[\w{]', result):
        raise SystemExit(f"string would interpolate in Blood: {result}")
    return result


def parse_consts(body: str) -> list[dict]:
    entries = []
    for m in CONST_RE.finditer(body):
        const_name, raw_name, code, value_type = m.group(1), m.group(2), m.group(3), m.group(4)
        default_kind = m.group("kind")
        if value_type != default_kind:
            raise SystemExit(f"type/default mismatch for {const_name}")
        if default_kind == "Bool":
            default = f"AbPropDefault.Bool({m.group('bool')})"
        elif default_kind == "Int":
            default = f"AbPropDefault.Int({m.group('int').replace('_', '')})"
        elif default_kind == "Float":
            raw_float = m.group("float")
            if "_" in raw_float:
                raise SystemExit(f"underscored float default for {const_name}")
            default = f"AbPropDefault.Float({raw_float})"
        elif default_kind == "Str":
            default = f"AbPropDefault.Str({blood_str(rust_unescape(m.group('str')))})"
        else:
            raise SystemExit(f"unknown default kind {default_kind} for {const_name}")
        entries.append(
            {
                "const": const_name,
                "name": rust_unescape(raw_name),
                "code": code.replace("_", ""),
                "value_type": value_type,
                "default": default,
            }
        )
    return entries


def module_body(text: str, module: str, next_start: int) -> str:
    start = text.index(f"pub mod {module} {{")
    return text[start:next_start]


def split_modules(text: str) -> dict[str, str]:
    starts = [(m.group(1), m.start()) for m in re.finditer(r"pub mod (\w+) \{", text)]
    top = text.index("pub const ALL: &[&[AbProp]]")
    starts.append(("TOP", top))
    bodies: dict[str, str] = {}
    for i, (name, start) in enumerate(starts[:-1]):
        if name in ("web", "group", "hybrid"):
            bodies[name] = text[start : starts[i + 1][1]]
    return bodies


def all_list(body: str) -> list[str]:
    m = re.search(r"pub const ALL: &\[AbProp\] = &\[(.*?)\];", body, re.S)
    if not m:
        raise SystemExit("ALL list not found")
    return re.findall(r"[A-Z][A-Z0-9_]+", m.group(1))


def entry_line(registry: str, entry: dict) -> str:
    return (
        f'        AbCatalogEntry {{ registry: AbRegistry.{registry}, name: {blood_str(entry["name"])}, '
        f'code: {entry["code"]}, value_type: AbPropType.{entry["value_type"]}, default: {entry["default"]} }},'
    )


def write_file(path: Path, header: str, chunks: list[tuple[str, list[str]]]) -> None:
    lines = [header, "namespace parcel8_iq_stanza", ""]
    for fn_name, entry_lines in chunks:
        lines.append(f"pub fn {fn_name}() -> Vec<AbCatalogEntry> {{")
        lines.append("    [")
        lines.extend(entry_lines)
        lines.append("    ]")
        lines.append("}")
        lines.append("")
    text = "\n".join(lines)
    if len(text.splitlines()) > 800:
        raise SystemExit(f"{path.name} passes 800 lines")
    path.write_text(text)
    print(f"wrote {path} ({len(text.splitlines())} lines)")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--oracle-iq-dir", type=Path, default=None)
    ap.add_argument("--out-dir", type=Path, default=None)
    args = ap.parse_args()

    repo = Path(__file__).resolve().parent.parent
    iq_dir = args.oracle_iq_dir or (
        repo.parent / "whatsapp-rust" / "wacore" / "src" / "iq"
    )
    out_dir = args.out_dir or (repo / "parcels" / "parcel8-iq-stanza")

    abprops_path = iq_dir / "abprops.rs"
    props_path = iq_dir / "props.rs"
    if not abprops_path.is_file() or not props_path.is_file():
        print(f"oracle iq dir not found: {iq_dir}", file=sys.stderr)
        return 1
    abprops = abprops_path.read_text()
    props = props_path.read_text()
    for name, text in (("abprops.rs", abprops), ("props.rs", props)):
        digest = hashlib.sha256(text.encode()).hexdigest()
        if digest != EXPECTED_SHA256[name]:
            print(
                f"{name} sha256 {digest} does not match the parcel8 pin expectation",
                file=sys.stderr,
            )
            return 1

    bodies = split_modules(abprops)
    registries: dict[str, dict] = {}
    for module, registry in (("web", "Web"), ("group", "Group"), ("hybrid", "Hybrid")):
        body = bodies[module]
        consts = parse_consts(body)
        by_const = {e["const"]: e for e in consts}
        if len(by_const) != len(consts):
            print(f"{module} has duplicate const names", file=sys.stderr)
            return 1
        all_names = all_list(body)
        all_entries = []
        for const_name in all_names:
            if const_name not in by_const:
                print(f"{module} ALL names unknown const {const_name}", file=sys.stderr)
                return 1
            all_entries.append(by_const[const_name])
        historical = [e for e in consts if e["const"] not in set(all_names)]
        registries[module] = {
            "registry": registry,
            "all": all_entries,
            "historical": historical,
        }

    stale_body = props[props.index("pub mod stale") : props.index("/// AB props this client reads")]
    stale_entries = parse_consts(stale_body)
    stale_by_const = {e["const"]: e for e in stale_entries}

    watched_body = props[
        props.index("pub const WATCHED") : props.index("pub const PROPS_PROTOCOL_VERSION")
    ]
    watched_refs = re.findall(r"(?:abprops::web::|stale::)(\w+)", watched_body)
    web_by_const = {e["const"]: e for e in registries["web"]["all"]}
    web_hist_by_const = {e["const"]: e for e in registries["web"]["historical"]}
    watched_entries: list[tuple[str, dict]] = []
    for ref in watched_refs:
        if ref in stale_by_const:
            watched_entries.append(("Stale", stale_by_const[ref]))
        elif ref in web_by_const:
            watched_entries.append(("Web", web_by_const[ref]))
        elif ref in web_hist_by_const:
            watched_entries.append(("Web", web_hist_by_const[ref]))
        else:
            print(f"WATCHED ref not found: {ref}", file=sys.stderr)
            return 1

    counts = {
        "web_all": len(registries["web"]["all"]),
        "group_all": len(registries["group"]["all"]),
        "hybrid_all": len(registries["hybrid"]["all"]),
        "web_historical": len(registries["web"]["historical"]),
        "group_historical": len(registries["group"]["historical"]),
        "hybrid_historical": len(registries["hybrid"]["historical"]),
        "stale": len(stale_entries),
        "watched": len(watched_entries),
    }
    if counts != EXPECTED_COUNTS:
        print(f"counts {counts} do not match {EXPECTED_COUNTS}", file=sys.stderr)
        return 1

    header = (
        f"// Generated by tools/gen_ab_catalog.py from oxidezap/whatsapp-rust at {PIN}.\n"
        f"// Sources: iq/abprops.rs sha256 {EXPECTED_SHA256['abprops.rs']}, "
        f"iq/props.rs sha256 {EXPECTED_SHA256['props.rs']}. Do not edit by hand."
    )

    web_entries = registries["web"]["all"]
    web_chunks: list[tuple[str, list[str]]] = []
    for start in range(0, len(web_entries), CHUNK):
        index = start // CHUNK
        part = web_entries[start : start + CHUNK]
        web_chunks.append(
            (f"ab_catalog_web_chunk{index}", [entry_line("Web", e) for e in part])
        )
    # One file per chunk keeps every generated file under the size limit.
    chunk_files: list[list[tuple[str, list[str]]]] = [
        [chunk] for chunk in web_chunks
    ]
    for index, chunks in enumerate(chunk_files):
        write_file(out_dir / f"ab_catalog_web{index}.blood", header, chunks)

    write_file(
        out_dir / "ab_catalog_group.blood",
        header,
        [
            (
                "ab_catalog_group_chunk0",
                [entry_line("Group", e) for e in registries["group"]["all"]],
            )
        ],
    )
    write_file(
        out_dir / "ab_catalog_hybrid.blood",
        header,
        [
            (
                "ab_catalog_hybrid_chunk0",
                [entry_line("Hybrid", e) for e in registries["hybrid"]["all"]],
            )
        ],
    )
    write_file(
        out_dir / "ab_catalog_historical.blood",
        header,
        [
            (
                "ab_catalog_web_historical_chunk0",
                [
                    entry_line("Web", e)
                    for e in registries["web"]["historical"]
                ],
            ),
            (
                "ab_catalog_group_historical_chunk0",
                [
                    entry_line("Group", e)
                    for e in registries["group"]["historical"]
                ],
            ),
            (
                "ab_catalog_hybrid_historical_chunk0",
                [
                    entry_line("Hybrid", e)
                    for e in registries["hybrid"]["historical"]
                ],
            ),
        ],
    )
    write_file(
        out_dir / "ab_catalog_stale.blood",
        header,
        [
            (
                "ab_props_stale_chunk0",
                [entry_line("Stale", e) for e in stale_entries],
            ),
            (
                "ab_props_watched_chunk0",
                [entry_line(reg, e) for reg, e in watched_entries],
            ),
        ],
    )
    print(f"counts ok: {counts}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
