#!/usr/bin/env python3
"""Append sealed parcel 10 slice 10ac fixtures and checks, then reseal.

Provenance: rules transcribed from the whatsapp-rust oracle at
162a04aa152007cdb9f7fe817dfd8aa6381cc9d2 (WasaRootState
transition and WasaRootHistory serde shape in
wacore/src/store/traits.rs, get/apply wasa root surface and
decode_wasa_root_row in storages/sqlite-storage/src/
sqlite_store.rs, LoadWasaRoot/UpsertWasaRoot/DeleteMsgSecret
and the Wasa secret rows in upsert_queries.rs). The oracle
was read, not executed. Expected values are computed here
from those rules, independently of the candidate.
Append-only after P10-4728 and idempotent (10ac checks are
stripped and re-added).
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

# Oracle query shapes, whitespace collapsed, binds as ?.
SQL = [
    "SELECT root_id, sender_jid, epoch, live_ts, "
    "root_history FROM wasa_active_roots WHERE "
    "device_id = ? AND bot_jid = ?",
    "INSERT INTO wasa_active_roots (device_id, bot_jid, "
    "root_id, sender_jid, epoch, live_ts, root_history) "
    "VALUES (?, ?, ?, ?, ?, ?, ?) ON CONFLICT "
    "(device_id, bot_jid) DO UPDATE SET root_id = "
    "excluded.root_id, sender_jid = excluded.sender_jid, "
    "epoch = excluded.epoch, live_ts = excluded.live_ts, "
    "root_history = excluded.root_history",
    "INSERT INTO msg_secrets (device_id, chat, sender, "
    "msg_id, secret, expires_at, message_ts) VALUES "
    "(?, ?, ?, ?, ?, ?, ?) ON CONFLICT (chat, sender, "
    "msg_id, device_id) DO UPDATE SET secret = "
    "excluded.secret, expires_at = CASE WHEN "
    "msg_secrets.expires_at = 0 OR excluded.expires_at "
    "= 0 THEN 0 ELSE MAX(msg_secrets.expires_at, "
    "excluded.expires_at) END, message_ts = "
    "MAX(msg_secrets.message_ts, excluded.message_ts)",
    "DELETE FROM msg_secrets WHERE device_id = ? AND "
    "chat = ? AND sender = ? AND msg_id = ?",
    "SELECT secret, message_ts FROM msg_secrets WHERE "
    "chat = ? AND sender = ? AND msg_id = ? AND "
    "device_id = ?",
]

ERRORS = {
    "history": "invalid wasa_active_roots.root_history "
               "JSON:",
    "partial": "inconsistent partial active root columns "
               "in wasa_active_roots",
    "bad_secret": "invalid stored WASA messageSecret: "
                  "message secret must be 32 bytes, got 2",
}

JSON = {
    "mutation": "{\"known\":{\"a\":\"2@s.whatsapp.net\","
                "\"b\":\"2@s.whatsapp.net\"},\"retired\":"
                "[\"y\",\"z\"],\"last_app_state\":"
                "{\"version\":5,\"progress\":"
                "{\"Mutation\":2}}}",
    "empty": "{\"known\":{},\"retired\":[]}",
    "complete_in": "{\"retired\":[],\"known\":{},"
                   "\"extra\":true,\"last_app_state\":"
                   "{\"progress\":\"Complete\","
                   "\"version\":7}}",
    "complete_out": "{\"known\":{},\"retired\":[],"
                    "\"last_app_state\":{\"version\":7,"
                    "\"progress\":\"Complete\"}}",
    "lenient_in": "{\"known\":{\"a\":\"old\","
                  "\"a\":\"new\"},\"retired\":[\"r\",\"r\"],"
                  "\"last_app_state\":null}",
    "escaped_in": "{\"known\":{\"a\\u0062\":"
                  "\"x\\\"y\"},\"retired\":[]}",
    "escaped_out": "{\"known\":{\"ab\":\"x\\\"y\"},"
                   "\"retired\":[]}",
    "applied_row": "{\"known\":{\"root-a\":"
                   "\"2@s.whatsapp.net\",\"root-b\":"
                   "\"2@s.whatsapp.net\"},\"retired\":[],"
                   "\"last_app_state\":{\"version\":1,"
                   "\"progress\":\"Complete\"}}",
    "seed_row": "{\"known\":{\"root-a\":"
                "\"2@s.whatsapp.net\"},\"retired\":[]}",
    "bad": [
        "not json",
        "[]",
        "{\"retired\":[]}",
        "{\"known\":{}}",
        "{\"known\":{},\"known\":{},\"retired\":[]}",
        "{\"known\":{\"a\":1},\"retired\":[]}",
        "{\"known\":[],\"retired\":[]}",
        "{\"known\":{},\"retired\":[1]}",
        "{\"known\":{},\"retired\":{},"
        "\"last_app_state\":null}",
        "{\"known\":{},\"retired\":[],"
        "\"last_app_state\":{\"version\":-1,"
        "\"progress\":\"Complete\"}}",
        "{\"known\":{},\"retired\":[],"
        "\"last_app_state\":{\"version\":1.5,"
        "\"progress\":\"Complete\"}}",
        "{\"known\":{},\"retired\":[],"
        "\"last_app_state\":{\"version\":1,"
        "\"progress\":\"Done\"}}",
        "{\"known\":{},\"retired\":[],"
        "\"last_app_state\":{\"version\":1,"
        "\"progress\":{\"Mutation\":-2}}}",
        "{\"known\":{},\"retired\":[],"
        "\"last_app_state\":{\"version\":1}}",
        "{\"known\":{},\"retired\":[],"
        "\"last_app_state\":null,"
        "\"last_app_state\":null}",
    ],
}

JSON_CASES = [
    "history json sorted mutation shape",
    "history json empty omit and complete",
    "history json lenient decode rules",
    "history json strict decode errors",
    "revision ordering mutation before complete",
    "history json escaped strings canonical",
]

LIVE = [
    "appstate apply hydrate row and secrets",
    "replay and stale epoch rejected without writes",
    "omission retires sender change live revoked",
    "live ordering known inactive sender move",
    "secret merge zero expiry later message ts",
    "hydrate missing bad secret history partial",
    "clear selection keeps live state revision order",
    "device scope equal epoch first active wins",
]


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, sort_keys=True)
                    + "\n", encoding="utf-8")


def fixture():
    return {"sql": SQL, "errors": ERRORS, "json": JSON,
            "json_cases": JSON_CASES, "live": LIVE}


def build_checks(fx):
    checks = []

    def add(kind, case, desc):
        checks.append({"kind": kind, "case": case,
                       "desc": desc})

    for i in range(len(fx["sql"])):
        add("10ac.sql", i, "wasa store query shape")
    for i, desc in enumerate(fx["json_cases"]):
        add("10ac.json", i, desc)
    for i, desc in enumerate(fx["live"]):
        add("10ac.live", i, desc)
    add("invariant.10ac.supports", None,
        "sqlite wasa support over trait default")
    return checks


def main() -> int:
    fx = fixture()
    write_json(CONTRACT / "fixtures" / "sqlite_wasa.json",
               fx)
    data = json.loads((CONTRACT / "checks.json").read_text())
    base = [c for c in data["checks"]
            if not c["kind"].startswith(
                ("10ac.", "invariant.10ac."))]
    new = build_checks(fx)
    checks = base + new
    for i, c in enumerate(checks):
        c["id"] = f"P10-{i + 1:03d}"
    slice_name = data.get("slice", "10a")
    if "10ac" not in slice_name:
        slice_name = slice_name + "+10ac"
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
          f"{len(checks)} checks ({len(new)} in 10ac), "
          f"{len(entries)} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
