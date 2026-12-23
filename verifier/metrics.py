"""LOC and token counter shared by verifier and bench.
Lines are physical. LOC is code lines outside comments. Tokens are lexical tokens outside comments and whitespace. Each punctuation character is one token, so Rust lifetimes count as two.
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
        code_lines.add(line)
        m = re.match(r'(?:br|r)(#+)"', text[i:])
        if m:
            closer = '"' + m.group(1)
            j = text.find(closer, i + m.end())
            advance_to(n if j == -1 else j + len(closer))
            tokens += 1
            continue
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
        if c == "'":
            m = re.match(r"'(?:\\.|[^'\\\n])'", text[i:])
            if m:
                advance_to(i + m.end())
                tokens += 1
                continue
            tokens += 1  # Lifetime quote. The name counts next round.
            i += 1
            continue
        if _IDENT_START.match(c):
            j = i + 1
            while j < n and _IDENT_CHAR.match(text[j]):
                j += 1
            advance_to(j)
            tokens += 1
            continue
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
