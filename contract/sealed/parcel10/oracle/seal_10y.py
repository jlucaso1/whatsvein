#!/usr/bin/env python3
"""Append sealed parcel 10 slice 10y fixtures and checks, then reseal.

Provenance: rules transcribed from the whatsapp-rust oracle at
162a04aa152007cdb9f7fe817dfd8aa6381cc9d2
(wacore/src/net.rs streaming download contract and
http_clients/ureq-client keep-alive pooling bounds, as
modeled in slice 10n and pooled live in slice 10x). The
oracle was read, not executed. Append-only after
P10-4572 and idempotent (10y checks are stripped and
re-added).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONTRACT = HERE.parent
SKIP_DIRS = {"target", ".oracle-target", "__pycache__",
             ".blood", ".git"}
ORACLE_PIN = "162a04aa152007cdb9f7fe817dfd8aa6381cc9d2"


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, sort_keys=True)
                    + "\n", encoding="utf-8")





def fixture():
    # Response persistence table: HTTP/1.1 persists
    # unless a close token arrives; HTTP/1.0 persists
    # only with keep-alive and no close token.
    def reusable(minor, headers):
        values = [value for name, value in headers
                  if name.lower() == "connection"]
        tokens = [token.strip().lower()
                  for value in values
                  for token in value.split(",")]
        if "close" in tokens:
            return False
        if minor >= 1:
            return True
        return "keep-alive" in tokens

    table = [[minor, headers, reusable(minor, headers)]
             for minor, headers in [
                 (1, []),
                 (1, [["Connection", "close"]]),
                 (1, [["Connection", "keep-alive, Close"]]),
                 (0, []),
                 (0, [["Connection", "keep-alive"]]),
                 (0, [["Connection", "keep-alive, close"]])]]
    return {"buffer_bytes": 16384, "reusable": table}


def build_checks(fx):
    checks = []

    def add(kind, case, desc):
        checks.append({"kind": kind, "case": case, "desc": desc})

    add("10y.pure", None,
        "streaming gate and reusable head table")
    add("10y.live", 1, "live streaming chunks and reuse")
    add("10y.live", 2, "live streaming reuses pooled")
    add("10y.live", 3, "live streaming cap reads as eof")
    add("10y.live", 4, "live streaming error truncation")
    add("10y.live", 5, "live streaming close delimited")
    add("10y.live", 6, "live streaming stale retry")
    add("10y.live", 7, "live streaming interim head")
    add("10y.live", 8, "live streaming method gate")
    add("invariant.10y.supports_streaming", None,
        "pooled streaming support invariant")
    return checks


def main() -> int:
    fx = fixture()
    write_json(CONTRACT / "fixtures" / "http_stream_live.json", fx)
    data = json.loads((CONTRACT / "checks.json").read_text())
    base = [c for c in data["checks"]
            if not c["kind"].startswith(
                ("10y.", "invariant.10y."))]
    new = build_checks(fx)
    checks = base + new
    for i, c in enumerate(checks):
        c["id"] = f"P10-{i + 1:03d}"
    slice_name = data.get("slice", "10a")
    if "10y" not in slice_name:
        slice_name = slice_name + "+10y"
    write_json(CONTRACT / "checks.json",
               {"parcel": "parcel10", "slice": slice_name,
                "oracle_pin": ORACLE_PIN, "blood": "0.0.22",
                "count": len(checks), "checks": checks})
    lines = [f"# Parcel 10 slices {slice_name} sealed checks",
             "", f"{len(checks)} checks. Oracle pin "
             f"`{ORACLE_PIN}`.", ""]
    lines += [f"- {c['id']} {c['kind']} {c['case']}: {c['desc']}"
              for c in checks]
    (CONTRACT / "checks.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8")
    entries = []
    for path in sorted(CONTRACT.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(CONTRACT)
        if any(part in SKIP_DIRS for part in rel.parts):
            continue
        if rel.as_posix() in ("MANIFEST.json",
                              "MANIFEST.sha256"):
            continue
        entries.append({
            "path": rel.as_posix(),
            "bytes": path.stat().st_size,
            "sha256": hashlib.sha256(
                path.read_bytes()).hexdigest()})
    manifest = {"parcel": "parcel10", "slice": slice_name,
                "blood": "0.0.22", "oracle_pin": ORACLE_PIN,
                "checks": ["checks/run_checks.py"],
                "file_count": len(entries), "files": entries}
    write_json(CONTRACT / "MANIFEST.json", manifest)
    sha_lines = [f"{e['sha256']}  {e['path']}" for e in entries]
    sha_lines.append(
        f"{hashlib.sha256((CONTRACT / 'MANIFEST.json').read_bytes()).hexdigest()}"
        "  MANIFEST.json")
    (CONTRACT / "MANIFEST.sha256").write_text(
        "\n".join(sorted(
            sha_lines,
            key=lambda line: line.split("  ", 1)[1])) + "\n",
        encoding="utf-8")
    print(f"sealed parcel10 slices {slice_name}: "
          f"{len(checks)} checks ({len(new)} in 10y), "
          f"{len(entries)} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
