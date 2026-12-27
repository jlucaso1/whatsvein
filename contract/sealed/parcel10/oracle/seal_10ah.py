#!/usr/bin/env python3
"""Append sealed parcel 10 slice 10ah fixtures and checks, then reseal.

Provenance: rules transcribed from the whatsapp-rust oracle at
162a04aa152007cdb9f7fe817dfd8aa6381cc9d2
(src/handlers/message.rs admission and lane normalization,
src/handlers/notification/mod.rs dispatch table,
src/client.rs encode_ack_bytes, src/receipt.rs
DeliveryReceipt and should_send_delivery_receipt,
wacore MessageInfo shape). The oracle was read, not
executed. Expected values are computed here from those
rules, independently of the candidate. The ping-pong
pipeline and loopback harness are new surface over the
sealed SignalCipher service; their expected outcomes are
the declared slice semantics. Append-only after P10-4852
and idempotent (10ah checks are stripped and re-added).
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

PEER = "5511999999999:2@s.whatsapp.net"
PEER_CHAT = "5511999999999@s.whatsapp.net"
OWN = "5511000000000:4@s.whatsapp.net"

ROUTES = [
    ["encrypt", "Encrypt"],
    ["server_sync", "ServerSync"],
    ["account_sync", "AccountSync"],
    ["devices", "Devices"],
    ["link_code_companion_reg", "LinkCodeCompanionReg"],
    ["companion_reg_refresh", "CompanionRegRefresh"],
    ["business", "Business"],
    ["picture", "Picture"],
    ["privacy_token", "PrivacyToken"],
    ["status", "Status"],
    ["contacts", "Contacts"],
    ["w:gp2", "WGp2"],
    ["disappearing_mode", "DisappearingMode"],
    ["newsletter", "Newsletter"],
    ["mex", "Mex"],
    ["mediaretry", "MediaRetry"],
    ["mystery", "RawEvent"],
    [None, "RawEvent"],
]

CLASSES = [
    [PEER_CHAT, "Dm"],
    ["120363000000000000@g.us", "Group"],
    ["status@broadcast", "Status"],
    ["123@newsletter", "Newsletter"],
    ["123@broadcast", "Broadcast"],
]

CASES = [
    "message body parse dm chat sender enc",
    "message body group participant enc order offline",
    "message missing from and chat classes",
    "transport ack message shape own pn gate",
    "transport ack encrypt notification omits type",
    "delivery receipt eligibility and node shapes",
    "notification dispatch route table",
    "notification devices refused raw event ack",
    "text proto conversation extended wrapper",
    "dedup window fifo eviction key",
    "loopback ping pong end to end peer decrypts pong",
    "duplicate redelivery acked never re-answered",
    "non-ping receipt and ack without reply",
    "group ignored sender-key undecryptable",
    "tampered ciphertext decrypt fails unacked",
    "reply send failure dedup uncommitted",
    "pkmsg ping uppercase replied msg enc",
    "inactive receipt and ack renders in pipeline",
]


def fixture():
    return {
        "dm_code": f"Message:{PEER_CHAT}:M1:Dm:1",
        "group_code":
            "Message:120363000000000000@g.us:G1:Group:2",
        "classes": CLASSES,
        "routes": ROUTES,
        "ack_message": (
            f'<ack class="message" id="M1" to="{PEER}" '
            f'from="{OWN}" type="text"/>'),
        "ack_encrypt": (
            '<ack class="notification" id="N1" '
            'to="s.whatsapp.net"/>'),
        "receipt_active":
            f'<receipt to="{PEER}" id="M1"/>',
        "receipt_inactive": (
            f'<receipt to="{PEER}" type="inactive" '
            'id="M1"/>'),
        "receipt_inactive_pipeline": (
            f'<receipt to="{PEER}" type="inactive" '
            'id="PING9"/>'),
        "ack_pipeline": (
            f'<ack class="message" id="PING9" to="{PEER}" '
            f'from="{OWN}" type="text"/>'),
    }


def build_checks(fx):
    return [{"kind": "10ah.body", "case": i, "desc": desc}
            for i, desc in enumerate(CASES)]


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, sort_keys=True)
                    + "\n", encoding="utf-8")


def main() -> int:
    fx = fixture()
    write_json(CONTRACT / "fixtures" / "dm_pipeline.json",
               fx)
    data = json.loads((CONTRACT / "checks.json").read_text())
    base = [c for c in data["checks"]
            if not c["kind"].startswith(
                ("10ah.",))]
    new = build_checks(fx)
    checks = base + new
    for i, c in enumerate(checks):
        c["id"] = f"P10-{i + 1:03d}"
    slice_name = data.get("slice", "10a")
    if "10ah" not in slice_name:
        slice_name = slice_name + "+10ah"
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
          f"{len(checks)} checks ({len(new)} in 10ah), "
          f"{len(entries)} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
