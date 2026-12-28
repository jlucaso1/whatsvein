#!/usr/bin/env python3
"""Append sealed parcel 10 slice 10ao fixtures and checks, then reseal.

Provenance: device resolution and bundle fetch rules
transcribed from the whatsapp-rust oracle at
162a04aa152007cdb9f7fe817dfd8aa6381cc9d2, read not
executed: cache-first resolution with a one-hour
device registry cache (src/cache_config.rs,
get_user_devices_cached_first in src/usync.rs), the
usync devices-v2 IQ with device_hash/ts hints
(DeviceListSpec in wacore/src/iq/usync.rs), bundle
fetch through the encrypt IQ with pq_support false
by default (PreKeyFetchSpec in
wacore/src/iq/prekeys.rs), invalidation on a devices
notification (invalidate_device_cache), and the
Kyber verdict: PqSignalPolicy defaults to Disabled,
PQ sessions are opt-in FollowServer plus AB props
(src/pq_signal.rs), and the classic fanout strips a
Kyber key the server sent anyway
(wacore/src/send/encrypt.rs,
install_classic_prekey_bundle), so classic session
establishment without requesting pqsupport is the
compatible refusal of PQ, not of the session. The
pre-10ao tree had no resolution transport, answered
only configured or sender targets, and refused a
Kyber bundle outright. Append-only after P10-4966
and idempotent (10ao checks are stripped and
re-added). Blood 0.0.25.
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
    ("device cache ttl stale hint refresh",
     "cache-ttl", [], [], []),
    ("device cache lru eviction invalidation",
     "cache-lru", [], [], []),
    ("usync bundle iq shapes no pqsupport",
     "iq-shapes", [], [], []),
    ("kyber bundle strips to classic session",
     "kyber-classic", [], [], []),
    ("bundle adv companion valid invalid",
     "adv-inputs", [], [], []),
    ("resolve usync bundles fanout five devices",
     "resolve",
     ["xmlns=\"usync\"", "<devices version=\"2\"/>",
      "xmlns=\"encrypt\"", "encs=5", "pong0=pong",
      "pong2=pong", "pong3=pong", "own0=pong",
      "own5=pong"],
     ["pqsupport"],
     ["cache=2", "counter=3"]),
    ("resolve cache hit then invalidate reresolve",
     "resolve",
     ["usync2=", "third=", "pong3=-"],
     ["pqsupport"],
     ["counter=3"]),
    ("resolve omitted user fallback sender",
     "resolve-omit", ["encs=1", "pong2=pong"], [],
     ["ResolutionFallback"]),
    ("resolve query error fallback sender",
     "resolve-error", ["encs=1", "pong2=pong"], [],
     ["ResolutionFallback"]),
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
    return [{"kind": "10ao.body", "case": i,
             "desc": entry["desc"]}
            for i, entry in enumerate(fx["cases"])]


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, sort_keys=True)
                    + "\n", encoding="utf-8")


def main() -> int:
    fx = fixture()
    write_json(CONTRACT / "fixtures" / "device_resolution.json", fx)
    data = json.loads((CONTRACT / "checks.json").read_text())
    base = [c for c in data["checks"]
            if not c["kind"].startswith(("10ao.",))]
    # The 10al Kyber-refusal check is superseded by
    # this slice's verdict; rename it in place.
    for c in base:
        if c["kind"] == "10al.body" and c["case"] == 6:
            c["desc"] = "kyber bundle strips to classic"
    new = build_checks(fx)
    checks = base + new
    for i, c in enumerate(checks):
        c["id"] = f"P10-{i + 1:03d}"
    slice_name = data.get("slice", "10a")
    if "10ao" not in slice_name:
        slice_name = slice_name + "+10ao"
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
          f"{len(checks)} checks ({len(new)} in 10ao), "
          f"{len(entries)} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
