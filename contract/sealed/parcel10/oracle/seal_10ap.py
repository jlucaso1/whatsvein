#!/usr/bin/env python3
"""Append sealed parcel 10 slice 10ap fixtures and checks, then reseal.

Provenance: persistent retry/PDO queues and the
post-auth driver transcribed from the whatsapp-rust
oracle at 162a04aa152007cdb9f7fe817dfd8aa6381cc9d2,
read not executed. Queue durability in SQLite is a
declared port divergence for restart safety; the
oracle keeps these queues in memory. Append-only
after the 10ao seal and idempotent (10ap checks are
stripped and re-added). Blood 0.0.25.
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
    ("queue records roundtrip refuse corruption",
     "queue-codec", [], [], []),
    ("queue store persists receipt clear load",
     "queue-store", [], [], []),
    ("post auth driver nodes oracle shapes",
     "driver-nodes", [], [], []),
    ("queues survive restart receipt clears",
     "restart",
     ["retry=|<message", 'id="WV-1"'], [],
     ["QueuesRestored", "retry=0", "pdo=2"]),
    ("pdo bundle answer applies rejects resends",
     "pdo-response", ["resent="], [],
     ["PdoBundleApplied", "PdoBundleRejected",
      "pdo=1"]),
    ("post auth driver oracle order answers",
     "post-auth",
     ["unified_session", 'xmlns="encrypt"',
      'xmlns="abt"', 'xmlns="blocklist"',
      'xmlns="privacy"', "<digest",
      'xmlns="usync"', "presence"], [],
     ["connected=true"]),
    ("initial app state sync gates connected",
     "initial-sync",
     ["w:sync:app:state", "critical_block"], [],
     ["PostAuthQueryDone:initial_app_state_sync",
      "connected=true"]),
    ("offline wait timeout advances driver",
     "offline-timeout", ['xmlns="abt"'], [],
     ["WaitOfflineDelivery:Timeout",
      "connected=true"]),
]


def fixture():
    return {"cases": [
        {"desc": desc, "mode": mode,
         "server_contains": server,
         "server_excludes": excludes,
         "client_contains": client}
        for desc, mode, server, excludes, client
        in CASES]}


def build_checks(fx):
    return [{"kind": "10ap.body", "case": i,
             "desc": entry["desc"]}
            for i, entry in enumerate(fx["cases"])]


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, sort_keys=True)
                    + "\n", encoding="utf-8")


def main() -> int:
    fx = fixture()
    write_json(CONTRACT / "fixtures" / "queue_post_auth.json", fx)
    data = json.loads((CONTRACT / "checks.json").read_text())
    base = [c for c in data["checks"]
            if not c["kind"].startswith(("10ap.",))]
    new = build_checks(fx)
    checks = base + new
    for i, c in enumerate(checks):
        c["id"] = f"P10-{i + 1:03d}"
    slice_name = data.get("slice", "10a")
    if "10ap" not in slice_name:
        slice_name = slice_name + "+10ap"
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
          f"{len(checks)} checks ({len(new)} in 10ap), "
          f"{len(entries)} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
