#!/usr/bin/env python3
"""Append sealed parcel 10 slice 10am fixtures and checks, then reseal.

Provenance: fanout, retry and PDO rules transcribed
from the whatsapp-rust oracle at
162a04aa152007cdb9f7fe817dfd8aa6381cc9d2 (DM fanout
decision and participant assembly, retry cap, PDO
placeholder resend protocol message in src/pdo.rs and
waproto field numbers), read not executed. The
placeholder proto bytes below are encoded here
independently of the candidate. Append-only after
P10-4934 and idempotent (10am checks are stripped and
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

PEER = "5511999999999:2@s.whatsapp.net"
PEER3 = "5511999999999:3@s.whatsapp.net"
OWN = "5511000000000:4@s.whatsapp.net"
CHAT = "5511999999999@s.whatsapp.net"

CASES = [
    "fanout pong two recipient devices decrypt both",
    "fanout own other dedup skip own partial drop",
    "fanout unresolved and unkeyed send nothing",
    "retry receipt clears unknown noop replace slot",
    "retry missing receipt resend same id dedup",
    "retry send failure stays due then lands",
    "retry attempts cap drops exhausted",
    "pdo new device fetch once leave return requeue",
    "pdo flush fetch render apply bundle clears",
    "pdo placeholder proto exact encoding",
    "pdo placeholder once per message flush decrypt",
    "pipeline fanout ping pong duplicate ack only",
    "pipeline undecryptable queues placeholder once",
    "fake peer fanout pong over noise dedup",
    "pipeline reply send failure retry due resend",
    "fanout stanza participants pkmsg shape",
]


def varint(value):
    out = bytearray()
    while True:
        byte = value & 127
        value >>= 7
        if value:
            out.append(byte | 128)
        else:
            out.append(byte)
            return bytes(out)


def bytes_field(number, data):
    return varint((number << 3) | 2) + varint(len(data)) + data


def uint_field(number, value):
    return varint(number << 3) + varint(value)


def placeholder_proto(chat, message_id):
    # MessageKey: remoteJid 1, fromMe 2, id 3.
    key = (bytes_field(1, chat.encode())
           + uint_field(2, 0)
           + bytes_field(3, message_id.encode()))
    # PlaceholderMessageResendRequest: messageKey 1.
    resend = bytes_field(1, key)
    # PeerDataOperationRequestMessage: type 1 = 4
    # (PLACEHOLDER_MESSAGE_RESEND), resend request 5.
    request = uint_field(1, 4) + bytes_field(5, resend)
    # ProtocolMessage: type 2 = 16
    # (PEER_DATA_OPERATION_REQUEST_MESSAGE), request 16.
    protocol = uint_field(2, 16) + bytes_field(16, request)
    # Message: protocolMessage 12.
    return bytes_field(12, protocol)


def fixture():
    return {
        "fanout_sent_code": "Sent:R1:enc=2:drop=0:pk=true:",
        "fanout_partial_code":
            "Partial:R2:enc=2:drop=1:pk=true:SessionNotFound",
        "pdo_fetch_code": f"PreKeyFetch:{PEER}::0",
        "pdo_fetch_render":
            f'<user jid="{PEER3}" reason="identity"/>',
        "placeholder_proto":
            placeholder_proto(CHAT, "M1").hex(),
        "receipt_render":
            f'<receipt to="{PEER}" id="PING1"/>',
    }


def build_checks(fx):
    return [{"kind": "10am.body", "case": i, "desc": desc}
            for i, desc in enumerate(CASES)]


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, sort_keys=True)
                    + "\n", encoding="utf-8")


def main() -> int:
    fx = fixture()
    write_json(CONTRACT / "fixtures" / "dm_fanout.json", fx)
    data = json.loads((CONTRACT / "checks.json").read_text())
    base = [c for c in data["checks"]
            if not c["kind"].startswith(("10am.",))]
    new = build_checks(fx)
    checks = base + new
    for i, c in enumerate(checks):
        c["id"] = f"P10-{i + 1:03d}"
    slice_name = data.get("slice", "10a")
    if "10am" not in slice_name:
        slice_name = slice_name + "+10am"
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
          f"{len(checks)} checks ({len(new)} in 10am), "
          f"{len(entries)} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
