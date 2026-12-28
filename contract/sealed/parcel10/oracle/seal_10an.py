#!/usr/bin/env python3
"""Append sealed parcel 10 slice 10an fixtures and checks, then reseal.

Provenance: single-owner client rules transcribed from
the whatsapp-rust oracle at
162a04aa152007cdb9f7fe817dfd8aa6381cc9d2, read not
executed: the Client object owns device, pair-code,
generation, latches, dedup, retry/PDO and Signal state
(src/client/), handle_success ignores a success while
an expected disconnect is pending and claims
authentication once per connection
(src/client/node_io.rs handle_success), the login
counter bumps only for already-paired logins
(DeviceCommand::IncrementLoginCounter in the same
handler), and the post-pairing 515 ends a connection
with expected_disconnect set so the next connection
re-runs post-auth (src/client/lifecycle.rs). The
production regime pinned here is repeated one-frame
pumps against that owner, which the pre-10an host
pumps did not survive: fanout state returned the
original queues on closed/timeout, errors discarded
mutated state and the partial report, the expected
disconnect latch was hardcoded false at the success
call site, and the pairing example capped its driver
at 64 rounds. Append-only after P10-4950 and
idempotent (10an checks are stripped and re-added).
Blood 0.0.25.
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
BLOOD = "0.0.25"

CASES = [
    ("client config defaults hide qr payload",
     "config-defaults", [], [], []),
    ("pair code one frame pumps to paired latch",
     "paircode",
     ["companion_hello", "companion_finish",
      "pair-device-sign"],
     ["flow=Completed", "latch=true", "login=0"], []),
    ("pair code wrong ref hello not admitted",
     "paircode-wrong", ["companion_finish"],
     ["wrong=frames=1", "flow=Completed"], []),
    ("rerun paired second connection ping pong",
     "rerun", ["pong2=pong", 'id="WV-1"'],
     ["gen=2", "connected=true", "login=1"], []),
    ("qr one frame pumps payload hidden paired",
     "qr", ["pair-device-sign"],
     ["refs=frames=1;qr=2", "paired=true"],
     ["ref-alpha"]),
    ("fanout duplicate receipt counter dedup",
     "fanout", ["encs=2", "pong3=pong", 'id="WV-2"'],
     ["counter=2", "dedup=true"], []),
    ("closed after ping preserves retry pdo dedup",
     "closed", ["pong2=pong"],
     ["closed=true", "retry=1", "pdo=2",
      "counter=1"], []),
    ("timeout preserves then drains retry pdo",
     "timeout-drain", ["retry=<message", 'id="WV-1"'],
     ["timed_out=true", "retry=0"], []),
    ("success repeated idempotent login once",
     "success-repeat", ["pong2=pong"],
     ["login=4", "again=frames=1"], []),
    ("store error pair success preserves state",
     "store-pair", ["pair-device-sign"],
     ["err:Store", "paired=true"], []),
    ("store error success repeat login once",
     "store-success", ["unified_session"],
     ["err:Store", "login=4", "connected=true"], []),
    ("driver run beyond 64 frames to closed",
     "driver64", ["pong2=pong"],
     ["frames=72", "connected=true"], []),
    ("keepalive generation ping due inbound",
     "keepalive", ["urn:xmpp:ping"],
     ["pings=1", "connected=true"], []),
    ("undecryptable placeholder pdo once drain",
     "undecryptable", ["proto_ok=true"], ["pdo=1"], []),
    ("counter dedup login across connections",
     "counter", ['id="WV-2"'],
     ["gen=2", "login=5", "counter=2",
      "dedup=true"], []),
    ("report summary never leaks qr or code",
     "report-summary", [], [], []),
]


def fixture():
    return {"cases": [
        {"desc": desc, "mode": mode,
         "server_contains": server,
         "client_contains": client,
         "client_excludes": excludes}
        for desc, mode, server, client, excludes
        in CASES]}


def build_checks(fx):
    return [{"kind": "10an.body", "case": i,
             "desc": entry["desc"]}
            for i, entry in enumerate(fx["cases"])]


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, sort_keys=True)
                    + "\n", encoding="utf-8")


def main() -> int:
    fx = fixture()
    write_json(CONTRACT / "fixtures" / "client_owner.json", fx)
    data = json.loads((CONTRACT / "checks.json").read_text())
    base = [c for c in data["checks"]
            if not c["kind"].startswith(("10an.",))]
    new = build_checks(fx)
    checks = base + new
    for i, c in enumerate(checks):
        c["id"] = f"P10-{i + 1:03d}"
    slice_name = data.get("slice", "10a")
    if "10an" not in slice_name:
        slice_name = slice_name + "+10an"
    write_json(CONTRACT / "checks.json",
               {"parcel": "parcel10", "slice": slice_name,
                "oracle_pin": ORACLE_PIN, "blood": BLOOD,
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
                "blood": BLOOD, "oracle_pin": ORACLE_PIN,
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
          f"{len(checks)} checks ({len(new)} in 10an), "
          f"{len(entries)} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
