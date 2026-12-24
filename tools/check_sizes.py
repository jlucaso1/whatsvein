#!/usr/bin/env python3
"""File size guard. Fails when a source file passes 800 lines.

Files over the limit stay legal only through tools/size_baseline.txt, at the
listed count or below. Contract files and downloaded tools are not scanned.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

LIMIT = 800
SUFFIXES = (".blood", ".py", ".sh")
ROOTS = ("parcels", "verifier", "tools", "bench")
SKIP_DIRS = frozenset({".git", ".blood", "target", "__pycache__",
                       ".oracle-target", ".work", ".work-selftest"})
SKIP_PATHS = (Path("tools") / "blood-0.0.22",)


def scan(root: Path) -> dict[str, int]:
    sys.path.insert(0, str(root / "verifier"))
    import metrics

    found: dict[str, int] = {}
    for base in ROOTS:
        start = root / base
        if not start.is_dir():
            continue
        for path in sorted(start.rglob("*")):
            if not path.is_file() or path.suffix not in SUFFIXES:
                continue
            rel = path.relative_to(root)
            if any(part in SKIP_DIRS for part in rel.parts):
                continue
            if any(rel == skip or skip in rel.parents for skip in SKIP_PATHS):
                continue
            found[rel.as_posix()] = metrics.count_file(path)["lines"]
    return found


def load_baseline(path: Path) -> dict[str, int]:
    entries: dict[str, int] = {}
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.split("#", 1)[0].strip()
            if line:
                rel, count = line.split()
                entries[rel] = int(count)
    return entries


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent)
    ap.add_argument("--write-baseline", action="store_true",
                    help="rewrite tools/size_baseline.txt with current over-limit files")
    args = ap.parse_args()

    root = args.root.resolve()
    baseline_path = root / "tools" / "size_baseline.txt"
    sizes = scan(root)
    over = {rel: n for rel, n in sorted(sizes.items()) if n > LIMIT}

    if args.write_baseline:
        lines = ["# path max_lines. A file over 800 lines must stay at or below its count."]
        lines += [f"{rel} {n}" for rel, n in over.items()]
        baseline_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"wrote {baseline_path}: {len(over)} file(s) over {LIMIT} lines")
        return 0

    baseline = load_baseline(baseline_path)
    failed = []
    for rel, n in over.items():
        allowed = baseline.get(rel)
        if allowed is not None and n <= allowed:
            print(f"over limit (baseline {allowed}): {rel} has {n} lines")
        else:
            failed.append(rel)
            note = f"baseline allows {allowed}" if allowed is not None else "not in baseline"
            print(f"FAIL {rel} has {n} lines, limit {LIMIT} ({note})")
    for rel, allowed in sorted(baseline.items()):
        current = sizes.get(rel)
        if current is None:
            print(f"note baseline entry has no file: {rel}")
        elif current <= LIMIT:
            print(f"note baseline entry no longer needed: {rel} has {current} lines")
    print(f"scanned {len(sizes)} source files, {len(over)} over {LIMIT} lines")
    if failed:
        print(f"SIZE GUARD FAIL: {len(failed)} file(s)")
        return 1
    print("SIZE GUARD PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
