#!/usr/bin/env python3
"""Generate Blood schema tables for parcel4 core messages from whatsapp.proto.

Usage: python3 codegen.py <path-to-whatsapp.proto> <out-dir>

Reads the oracle proto at the pinned whatsapp-rust commit, follows the
message/enum closure of the parcel4 roots, and emits schema_N.blood files
in out-dir. Deterministic: roots and fields keep proto order, types are
emitted sorted by full name, chunked at most CHUNK types per file.
"""
import re
import sys
from pathlib import Path

ROOTS = [
    "ClientPayload",
    "SyncdPatch",
    "SyncdSnapshot",
    "SyncdMutations",
    "SyncActionData",
    "ADVKeyIndexList",
    "QP.FilterClause",
    "Point",
    "EphemeralSetting",
    "SignedPreKeyRecordStructure",
    "RecentEmojiWeight",
    "PaymentBackground",
    "Citation",
]
CHUNK = 40

SCALARS = {
    "bool": "Bool",
    "int32": "Int32",
    "int64": "Int64",
    "sint32": "Sint32",
    "sint64": "Sint64",
    "uint32": "Uint32",
    "uint64": "Uint64",
    "sfixed32": "Sfixed32",
    "sfixed64": "Sfixed64",
    "fixed32": "Fixed32",
    "fixed64": "Fixed64",
    "float": "Float",
    "double": "Double",
    "string": "Str",
    "bytes": "Bytes",
}
OPEN_ENUMS = {
    "SyncdMutation.SyncdOperation",
    "SyncActionValue.StatusPrivacyAction.StatusDistributionMode",
}


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    text = re.sub(r"//[^\n]*", "", text)
    return text


def tokenize(text):
    # Strings first so braces inside them do not affect nesting.
    tokens = []
    i = 0
    while i < len(text):
        c = text[i]
        if c == '"':
            j = i + 1
            while j < len(text) and text[j] != '"':
                j += 2 if text[j] == "\\" else 1
            tokens.append(text[i : j + 1])
            i = j + 1
        elif c in "{};=<>[],":
            tokens.append(c)
            i += 1
        elif c.isspace():
            i += 1
        else:
            j = i
            while j < len(text) and not text[j].isspace() and text[j] not in '{};=<>[],"':
                j += 1
            tokens.append(text[i:j])
            i = j
    return tokens


class Parser:
    def __init__(self, tokens):
        self.toks = tokens
        self.pos = 0
        self.types = {}  # full name -> ("message"|"enum", fields|values)

    def peek(self):
        return self.toks[self.pos] if self.pos < len(self.toks) else None

    def next(self):
        tok = self.toks[self.pos]
        self.pos += 1
        return tok

    def parse_block(self, scope):
        fields = []
        while True:
            tok = self.peek()
            if tok is None or tok == "}":
                return fields
            if tok in ("message", "enum"):
                kind = self.next()
                name = self.next()
                full = f"{scope}.{name}" if scope else name
                assert self.next() == "{", (kind, name)
                if kind == "enum":
                    values = self.parse_enum_body()
                    self.types[full] = ("enum", values)
                else:
                    sub = self.parse_block(full)
                    self.types[full] = ("message", sub)
                assert self.next() == "}", (kind, name)
            elif tok == "oneof":
                self.next()
                self.next()  # oneof name
                assert self.next() == "{"
                fields.extend(self.parse_block(scope))
                assert self.next() == "}"
            elif tok in ("optional", "repeated", "required"):
                label = self.next()
                field = self.parse_field(label, scope)
                if field is not None:
                    fields.append(field)
            elif tok == "map":
                self.next()
                assert self.next() == "<"
                key = self.next()
                assert self.next() == ","
                val = self.next()
                assert self.next() == ">"
                name = self.next()
                assert self.next() == "="
                num = int(self.next())
                self.skip_options()
                assert self.next() == ";"
                fields.append({
                    "label": "repeated", "type": f"map<{key},{val}>",
                    "name": name, "num": num, "packed": False,
                })
            elif tok == "extensions":
                while self.next() != ";":
                    pass
            elif tok == "reserved":
                while self.next() != ";":
                    pass
            elif tok == "extend":
                raise SystemExit("extend blocks are not supported by parcel4 codegen")
            else:
                # syntax/package/option and other top-level statements.
                while self.next() not in (";", "{", "}"):
                    pass
                if self.toks[self.pos - 1] == "{":
                    depth = 1
                    while depth:
                        t = self.next()
                        if t == "{":
                            depth += 1
                        elif t == "}":
                            depth -= 1
                    if self.peek() == ";":
                        self.next()
                    # Anonymous block at top level: scope was the block owner.
                    # Re-parse is not needed for whatsapp.proto shapes used here.

    def parse_enum_body(self):
        values = []
        while self.peek() != "}":
            if self.peek() == ";":
                self.next()
                continue
            self.next()  # value name
            assert self.next() == "="
            num = int(self.next())
            if self.peek() == "[":
                self.skip_brackets()
            assert self.next() == ";"
            values.append(num)
        return values

    def skip_brackets(self):
        assert self.next() == "["
        depth = 1
        while depth:
            t = self.next()
            if t == "[":
                depth += 1
            elif t == "]":
                depth -= 1

    def skip_options(self):
        if self.peek() == "[":
            self.skip_brackets()

    def parse_field(self, label, scope):
        typ = self.next()
        name = self.next()
        if self.peek() != "=":
            # Group fields and other shapes codegen does not emit.
            return None
        self.next()
        num = int(self.next())
        packed = False
        if self.peek() == "[":
            start = self.pos
            self.skip_brackets()
            opts = " ".join(self.toks[start : self.pos])
            packed = "packed=true" in opts.replace(" ", "")
        assert self.next() == ";"
        return {
            "label": label, "type": typ, "name": name, "num": num,
            "packed": packed,
        }


def resolve(types, typ, ctx):
    parts = ctx.split(".") if ctx else []
    for k in range(len(parts), -1, -1):
        cand = ".".join(parts[:k] + [typ]) if k else typ
        if cand in types:
            return cand
    for name in types:
        if name == typ or name.endswith("." + typ):
            return name
    return None


def closure(types, roots):
    seen = set()
    work = list(roots)
    while work:
        name = work.pop()
        if name in seen:
            continue
        seen.add(name)
        kind, body = types[name]
        if kind != "message":
            continue
        for f in body:
            typ = f["type"]
            if typ.startswith("map<"):
                inner = typ[4:-1].split(",")[1]
                if inner in SCALARS:
                    continue
                typ = inner
            if typ in SCALARS:
                continue
            target = resolve(types, typ, name)
            if target is None:
                raise SystemExit(f"unresolved type {typ} in {name}")
            work.append(target)
    return seen


def blood_str(s):
    out = s.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{out}"'


def emit(types, names, out_dir):
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("schema_*.blood"):
        old.unlink()
    chunks = [names[i : i + CHUNK] for i in range(0, len(names), CHUNK)]
    for ci, chunk in enumerate(chunks):
        lines = [
            "// Generated by codegen.py from whatsapp.proto. Do not edit.",
            "namespace parcel4_waproto",
            "",
            f"pub fn schema_chunk_{ci}() -> Vec<MessageSpec> {{",
            "    let out: Vec<MessageSpec> = []",
        ]
        for name in chunk:
            kind, fields = types[name]
            if kind != "message":
                continue
            specs = []
            extra_specs = []
            for f in fields:
                typ = f["type"]
                is_map = "false"
                if typ.startswith("map<"):
                    is_map = "true"
                    key_kind, val = typ[4:-1].split(",", 1)
                    entry_name = f"{name}.{f['name']}~entry"
                    if val in SCALARS:
                        vk, vmsg = SCALARS[val], blood_str("")
                        vopen, vvals = "false", "[]"
                    else:
                        target = resolve(types, val, name)
                        if types[target][0] == "enum":
                            vk, vmsg = "Enum", ""
                            vopen = "true" if target in OPEN_ENUMS else "false"
                            vvals = "[" + ",".join(str(v) for v in types[target][1]) + "]"
                        else:
                            vk, vmsg, vopen, vvals = "Msg", blood_str(target), "false", "[]"
                    extra_specs.append(
                        "MessageSpec { name: %s, fields: ["
                        "field_spec(1, .%s, \"\", false, false, false, false, [], false), "
                        "field_spec(2, .%s, %s, false, false, false, %s, %s, false)] }"
                        % (blood_str(entry_name), SCALARS[key_kind], vk, vmsg, vopen, vvals)
                    )
                    specs.append(
                        "field_spec(%d, .Msg, %s, true, false, false, false, [], %s)"
                        % (f["num"], blood_str(entry_name), is_map)
                    )
                    continue
                if typ in SCALARS:
                    k = SCALARS[typ]
                    msg_name = blood_str("")
                    open_enum = "false"
                    enum_values = "[]"
                else:
                    target = resolve(types, typ, name)
                    tkind, tbody = types[target]
                    if tkind == "enum":
                        k = "Enum"
                        msg_name = blood_str("")
                        open_enum = "true" if target in OPEN_ENUMS else "false"
                        vals = ",".join(str(v) for v in tbody)
                        enum_values = f"[{vals}]"
                    else:
                        k = "Msg"
                        msg_name = blood_str(target)
                        open_enum = "false"
                        enum_values = "[]"
                specs.append(
                    "field_spec(%d, .%s, %s, %s, %s, %s, %s, %s, %s)"
                    % (
                        f["num"],
                        k,
                        msg_name,
                        "true" if f["label"] == "repeated" else "false",
                        "true" if f["packed"] else "false",
                        "true" if f["label"] == "required" else "false",
                        open_enum,
                        enum_values,
                        is_map,
                    )
                )
            joined = ", ".join(specs)
            lines.append(
                f"    out.push(MessageSpec {{ name: {blood_str(name)}, fields: [{joined}] }})"
            )
            for extra in extra_specs:
                lines.append(f"    out.push({extra})")
        lines.append("    out")
        lines.append("}")
        lines.append("")
        (out_dir / f"schema_{ci}.blood").write_text("\n".join(lines))
    idx = [
        "// Generated by codegen.py from whatsapp.proto. Do not edit.",
        "namespace parcel4_waproto",
        "",
        "pub fn builtin_schemas() -> Vec<MessageSpec> {",
        "    let out: Vec<MessageSpec> = []",
    ]
    for ci in range(len(chunks)):
        idx.append(f"    for s in schema_chunk_{ci}() {{")
        idx.append("        out.push(s.clone())")
        idx.append("    }")
    idx.append("    out")
    idx.append("}")
    idx.append("")
    (out_dir / "schema_registry.blood").write_text("\n".join(idx))
    return len(chunks)


def main():
    proto = Path(sys.argv[1])
    out_dir = Path(sys.argv[2])
    parser = Parser(tokenize(strip_comments(proto.read_text())))
    parser.parse_block("")
    types = parser.types
    for root in ROOTS:
        if root not in types:
            raise SystemExit(f"root type {root} not found")
    names = sorted(n for n in closure(types, ROOTS) if types[n][0] == "message")
    nfiles = emit(types, names, out_dir)
    nfields = sum(len(types[n][1]) for n in names)
    print(f"generated {len(names)} messages, {nfields} fields, {nfiles} chunk files")
    for n in names:
        print(n)


if __name__ == "__main__":
    main()
