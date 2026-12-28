#!/usr/bin/env python3
"""Append sealed parcel 10 slice 10aq fixtures and checks, then reseal.

Provenance: prekey upload, signed rotation, durable
Signal state and retry receipts transcribed from the
whatsapp-rust oracle at
162a04aa152007cdb9f7fe817dfd8aa6381cc9d2, read not
executed: batch upload with FIRST/NEXT watermarks
and server_has_prekeys, encrypt-count forced upload,
digest re-upload, 27-day signed rotation with
retention, retry receipt counts 1..4 admitted and 5
refused, sent-store TTL and the PDO placeholder
age gates. Append-only after the 10ap seal and
idempotent (10aq checks are stripped and re-added).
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
    ("prekey batch clamp upload actions",
     "batch-actions", [], [], []),
    ("signed rotation due retention prune",
     "rotation-decisions", [], [], []),
    ("encrypt notification digest parsing",
     "encrypt-digest-parse", [], [], []),
    ("signal codec roundtrip corruption",
     "signal-codec", [], [], []),
    ("signal store restart ratchet sender keys",
     "signal-store-restart", [], [], []),
    ("consumed one time prekey leaves with session",
     "consumed-prekey", [], [], []),
    ("signal store migration device only db",
     "store-migration", [], [], []),
    ("retry receipt sent store pdo gate",
     "retry-gates", [], [], []),
    ("prekey upload confirms post auth answers",
     "upload", ['xmlns="encrypt"'], [],
     ["PreKeysConfirmed", "PropsHashUpdated",
      "DigestOk:4"]),
    ("upload abandon digest 404 reuploads fresh",
     "abandon", ['id="WV-upload-prekeys-4"'], [],
     ["PreKeysAbandoned:1-4",
      "PreKeysUploadSent:4-7",
      "PreKeysConfirmed:4-7"]),
    ("signed rotation 409 then promotes fresh",
     "rotation", [], [],
     ["SignedRotationRefused:2:409",
      "SignedRotationStaged:3",
      "SignedRotationPromoted:3"]),
    ("signal restart resumes ping pong",
     "restart", ["pong2=pong"], [],
     ["SignalRestored"]),
    ("retry receipt resends cap refuses",
     "retry", ["text=pong"], [],
     ["RetryResent:1", "RetryRefused:5"]),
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
    return [{"kind": "10aq.body", "case": i,
             "desc": entry["desc"]}
            for i, entry in enumerate(fx["cases"])]


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, sort_keys=True)
                    + "\n", encoding="utf-8")


def main() -> int:
    fx = fixture()
    write_json(CONTRACT / "fixtures" / "prekey_signal_retry.json", fx)
    data = json.loads((CONTRACT / "checks.json").read_text())
    base = [c for c in data["checks"]
            if not c["kind"].startswith(("10aq.",))]
    new = build_checks(fx)
    checks = base + new
    for i, c in enumerate(checks):
        c["id"] = f"P10-{i + 1:03d}"
    slice_name = data.get("slice", "10a")
    if "10aq" not in slice_name:
        slice_name = slice_name + "+10aq"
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
          f"{len(checks)} checks ({len(new)} in 10aq), "
          f"{len(entries)} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
