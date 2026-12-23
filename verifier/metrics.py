"""Deterministic LOC / token counting, shared by the verifier and the bench.

One counter for Blood and Rust so numbers are comparable across the port.

Definitions (fixed; change them only with a schema bump in the verdict):
- lines:   physical lines (a final line without newline still counts).
- loc:     lines that contain code after stripping comments and whitespace.
- tokens:  lexical tokens outside comments and whitespace. Identifiers and
           keywords are one token, numbers are one, a string or char literal
           is one, and every punctuation character is one (so `->` is two).
           Rust lifetimes therefore count as two tokens (`'` + name); this is
           an approximation, applied identically to every file.
- bytes:   raw file size.

The scanner is a small state machine (normal / string / raw-string / char /
line-comment / block-comment). Block comments do not nest.
"""

from __future__ import annotations

import re
from pathlib import Path

_IDENT_START = re.compile(r"[A-Za-z_]")
_IDENT_CHAR = re.compile(r"[A-Za-z0-9_]")
_NUMBER_CHAR = re.compile(r"[A-Za-z0-9_.]")


def count_text(text: str) -> dict:
    lines = text.count("\n") + (1 if text and not text.endswith("\n") else 0)
    tokens = 0
    code_lines: set[int] = set()
    i, n = 0, len(text)
    line = 1

    def advance_to(j: int) -> None:
        nonlocal i, line
        line += text.count("\n", i, j)
        i = j

    while i < n:
        c = text[i]
        if c == "\n":
            line += 1
            i += 1
            continue
        if c in " \t\r":
            i += 1
            continue
        # Comments.
        if text.startswith("//", i):
            j = text.find("\n", i)
            advance_to(n if j == -1 else j)
            continue
        if text.startswith("/*", i):
            j = text.find("*/", i + 2)
            advance_to(n if j == -1 else j + 2)
            continue
        if text.startswith("///", i) or text.startswith("//!", i):
            j = text.find("\n", i)
            advance_to(n if j == -1 else j)
            continue
        # From here on, this line contains code.
        code_lines.add(line)
        # Rust raw string: r"..." or r#"..."# (also br#"..."#).
        m = re.match(r'(?:br|r)(#+)"', text[i:])
        if m:
            closer = '"' + m.group(1)
            j = text.find(closer, i + m.end())
            advance_to(n if j == -1 else j + len(closer))
            tokens += 1
            continue
        # String literal (also Blood interpolated strings; escapes honoured).
        if c == '"':
            j = i + 1
            while j < n:
                if text[j] == "\\":
                    j += 2
                    continue
                if text[j] == '"':
                    j += 1
                    break
                if text[j] == "\n":
                    break
                j += 1
            advance_to(min(j, n))
            tokens += 1
            continue
        # Char literal 'x' / '\n' / '\'' — but not a Rust lifetime 'a.
        if c == "'":
            m = re.match(r"'(?:\\.|[^'\\\n])'", text[i:])
            if m:
                advance_to(i + m.end())
                tokens += 1
                continue
            tokens += 1  # lifetime quote; the name is counted next round
            i += 1
            continue
        # Identifier / keyword.
        if _IDENT_START.match(c):
            j = i + 1
            while j < n and _IDENT_CHAR.match(text[j]):
                j += 1
            advance_to(j)
            tokens += 1
            continue
        # Number (suffixes and separators stay inside: 1_000u64, 0xAB, 1.5).
        if c.isdigit():
            j = i + 1
            while j < n and _NUMBER_CHAR.match(text[j]):
                # Stop a trailing '.' from swallowing a method call: 1.foo()
                if text[j] == "." and j + 1 < n and not text[j + 1].isdigit():
                    break
                j += 1
            advance_to(j)
            tokens += 1
            continue
        # Any other single punctuation character.
        tokens += 1
        i += 1

    return {"lines": lines, "loc": len(code_lines), "tokens": tokens}


def count_file(path: Path) -> dict:
    data = path.read_bytes()
    text = data.decode("utf-8", errors="replace")
    result = count_text(text)
    result["bytes"] = len(data)
    return result


def count_tree(root: Path, suffixes: tuple[str, ...],
               exclude_dirs: frozenset[str] = frozenset({".blood", ".git", "target"})) -> dict:
    """Per-file counts for files under root with the given suffixes, plus totals."""
    files: dict[str, dict] = {}
    if root.is_dir():
        for path in sorted(root.rglob("*")):
            if not path.is_file() or path.suffix not in suffixes:
                continue
            rel = path.relative_to(root)
            if any(part in exclude_dirs for part in rel.parts):
                continue
            files[rel.as_posix()] = count_file(path)
    totals = {"files": len(files), "lines": 0, "loc": 0, "tokens": 0, "bytes": 0}
    for entry in files.values():
        for key in ("lines", "loc", "tokens", "bytes"):
            totals[key] += entry[key]
    return {"totals": totals, "files": files}
