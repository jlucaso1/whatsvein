#!/usr/bin/env python3
"""Append sealed parcel 10 slice 10x fixtures and checks, then reseal.

Provenance: rules transcribed from the whatsapp-rust oracle at
162a04aa152007cdb9f7fe817dfd8aa6381cc9d2
(http_clients/ureq-client keep-alive pooling bounds and
stale-socket redial, src/client node_io frame dispatch to
host handlers over the 3-byte transport framing). The
oracle was read, not executed. Append-only after the
slice current at integration and
idempotent (10x checks are stripped and re-added).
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
    ok = "HTTP/1.1 200 OK\r\nContent-Length: 3\r\n\r\n"
    return {
        "frame_max": 16777216,
        "max_idle": 3,
        "max_idle_per_host": 2,
        "max_idle_age_ms": 15000,
        "reuse": {
            "responses": [ok + "one", ok + "two"],
            "bodies": "one;two;idle=1", "accepts": 1},
        "close": {
            "responses": [
                "HTTP/1.1 200 OK\r\nContent-Length: 3\r\n"
                "connection: close\r\n\r\none", ok + "two"],
            "bodies": "one;two;idle=1", "accepts": 2},
        "stale": {
            "responses": [ok + "one", "", ok + "two"],
            "bodies": "one;two;idle=1", "accepts": 2},
    }


def build_checks(fx):
    checks = []

    def add(kind, case, desc):
        checks.append({"kind": kind, "case": case, "desc": desc})

    add("10x.wire", None, "keep-alive wire and reusable decision")
    add("10x.pool_reuse", None, "pooled reuse over one socket")
    add("10x.pool_close", None, "pooled drops connection close")
    add("10x.pool_stale", None, "pooled redials stale socket")
    add("10x.pump", None, "host pump dispatches frames")
    add("10x.frame", None, "host frame encode bounds")
    add("invariant.10x.pool_bounds", None,
        "pool bounds invariant")
    return checks


def main() -> int:
    fx = fixture()
    write_json(CONTRACT / "fixtures" / "host_orchestration.json", fx)
    data = json.loads((CONTRACT / "checks.json").read_text())
    base = [c for c in data["checks"]
            if not c["kind"].startswith(
                ("10x.", "invariant.10x."))]
    new = build_checks(fx)
    checks = base + new
    for i, c in enumerate(checks):
        c["id"] = f"P10-{i + 1:03d}"
    slice_name = data.get("slice", "10a")
    if "10x" not in slice_name:
        slice_name = slice_name + "+10x"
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
          f"{len(checks)} checks ({len(new)} in 10x), "
          f"{len(entries)} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
