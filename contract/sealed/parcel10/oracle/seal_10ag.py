#!/usr/bin/env python3
"""Append sealed parcel 10 slice 10ag fixtures and checks, then reseal.

Provenance: rules transcribed from the whatsapp-rust oracle at
162a04aa152007cdb9f7fe817dfd8aa6381cc9d2 (transport endpoints,
connection header, edge routing, Noise XX/IK/XXfallback runner,
cert chain verification, pattern selection, framing and error
classification) and RFC 6455 (accept key vector, upgrade,
masking, fragmentation, close). The oracle was read, not
executed. Expected values are computed here from those rules,
independently of the candidate. Append-only after P10-4838 and
idempotent (10ag checks are stripped and re-added). Live checks
run against an in-process loopback responder; no real account
or endpoint is touched.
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


def fixture():
    return {
        # Oracle transport endpoints and web origin.
        "primary_url": "wss://web.whatsapp.com/ws/chat",
        "fallback_url":
            "wss://web.whatsapp.com:5222/ws/chat",
        "origin": "https://web.whatsapp.com",
        # Oracle handshake budget, frame cap and IK
        # failure threshold.
        "handshake_timeout_ms": 20000,
        "frame_max": 16777216,
        "ik_threshold": 1,
        # RFC 6455 section 1.3 accept vector.
        "accept_key": "dGhlIHNhbXBsZSBub25jZQ==",
        "accept_value": "s3pPLMBiTxaQ9kYGzzhZRbK+xOo=",
    }


CHECKS = [
    ("10ag.invariant", 0,
     "endpoint defaults origin budgets header"),
    ("10ag.ws", 0,
     "websocket accept vector upgrade validation"),
    ("10ag.ws", 1,
     "websocket decoder fragmentation ping close"),
    ("10ag.ws", 2,
     "websocket decoder refusals client masking"),
    ("10ag.noise", 0,
     "noise xx strict handshake transport tamper"),
    ("10ag.noise", 1,
     "noise ik continue handshake transport"),
    ("10ag.noise", 2,
     "noise ik fallback xxfallback handshake"),
    ("10ag.noise", 3,
     "pattern selection edge routing framing errors"),
    ("10ag.live", 0,
     "live xx session loopback echo ws ping pong"),
    ("10ag.live", 1,
     "live ik session loopback echo"),
    ("10ag.live", 2,
     "live ik fallback session loopback echo"),
    ("10ag.live", 3,
     "live endpoint fallback dials second url"),
    ("10ag.live", 4,
     "live keepalive pump loopback"),
    ("10ag.live", 5,
     "live reconnect bounded refusal backoff"),
]


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, sort_keys=True)
                    + "\n", encoding="utf-8")


def main() -> int:
    fx = fixture()
    write_json(CONTRACT / "fixtures" / "wa_live.json", fx)
    data = json.loads((CONTRACT / "checks.json").read_text())
    base = [c for c in data["checks"]
            if not c["kind"].startswith(("10ag.",))]
    new = [{"kind": kind, "case": case, "desc": desc}
           for kind, case, desc in CHECKS]
    checks = base + new
    for i, c in enumerate(checks):
        c["id"] = f"P10-{i + 1:03d}"
    slice_name = data.get("slice", "10a")
    if "10ag" not in slice_name:
        slice_name = slice_name + "+10ag"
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
          f"{len(checks)} checks ({len(new)} in 10ag), "
          f"{len(entries)} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
