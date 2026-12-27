#!/usr/bin/env python3
"""Append sealed parcel 10 slice 10aj fixtures and checks, then reseal.

Provenance: binary stanza rules transcribed from the
whatsapp-rust oracle at
162a04aa152007cdb9f7fe817dfd8aa6381cc9d2 (wacore/binary
token dictionaries and node codec, format byte pack and
compressed unpack) as sealed standalone in parcel 1, and
the DM host stitching semantics declared for this slice
over the 10ag session and 10ah pipeline. The oracle was
read, not executed. Expected renders are computed here
from those rules, independently of the candidate. The
fake peer cipher is a declared harness fake, not Signal.
Append-only after P10-4888 and idempotent (10aj checks
are stripped and re-added).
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
OWN = "5511000000000:4@s.whatsapp.net"

CASES = [
    "binary message stanza ad jid round trip",
    "binary ping iq pack payload round trip",
    "binary double token nibble hex packed forms",
    "binary_20 long enc content round trip",
    "binary jid pair group and lid ad forms",
    "binary compressed format unpack",
    "binary refusals empty format eof token leftover",
    "binary invalid node and non-string key refusals",
    "fake peer ping pong over noise binary presence counted",
    "fake peer duplicate redelivery acked not re-answered",
    "fake peer garbage frame counted ping still answered",
    "binary reply participants to enc shape round trip",
    "binary ack shape round trip",
    "binary inactive receipt shape round trip",
]


def fixture():
    return {
        "message_render": (
            f'<message from="{PEER}" id="M1" type="text" '
            't="1700000000"><enc v="2" type="msg">'
            "090807</enc></message>"),
        "ping_render": (
            '<iq id="P1" to="s.whatsapp.net" type="get" '
            'xmlns="urn:xmpp:ping"><ping/></iq>'),
        "ping2_render": (
            '<iq id="P2" to="s.whatsapp.net" type="get" '
            'xmlns="urn:xmpp:ping"><ping/></iq>'),
        "iq_render": '<iq id="123-456.7" xmlns="w:gp2"/>',
        "hex_render": '<iq id="ABCDEF0123"/>',
        "group_render": (
            '<message from="120363000000000000@g.us" '
            f'participant="{PEER}" id="G1"/>'),
        "lid_render": (
            '<message from="123456789012345:3@lid" '
            'id="L1"/>'),
        "receipt_render":
            f'<receipt to="{PEER}" id="PING1"/>',
        "ack_render": (
            '<ack class="message" id="PING1" '
            f'to="{PEER}" from="{OWN}" type="text"/>'),
        "reply_render": (
            '<message to="5511999999999@s.whatsapp.net" '
            'id="R1" type="text"><participants>'
            f'<to jid="{PEER}"><enc v="2" type="msg">'
            "010203</enc></to></participants></message>"),
        "ack9_render": (
            '<ack class="message" id="M9" '
            f'to="{PEER}" from="{OWN}" type="text"/>'),
        "receipt9_render": (
            f'<receipt to="{PEER}" type="inactive" '
            'id="M9"/>'),
    }


def build_checks(fx):
    return [{"kind": "10aj.body", "case": i, "desc": desc}
            for i, desc in enumerate(CASES)]


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, sort_keys=True)
                    + "\n", encoding="utf-8")


def main() -> int:
    fx = fixture()
    write_json(CONTRACT / "fixtures" / "binary_host.json",
               fx)
    data = json.loads((CONTRACT / "checks.json").read_text())
    base = [c for c in data["checks"]
            if not c["kind"].startswith(
                ("10aj.",))]
    new = build_checks(fx)
    checks = base + new
    for i, c in enumerate(checks):
        c["id"] = f"P10-{i + 1:03d}"
    slice_name = data.get("slice", "10a").replace("+10ai+10ah", "+10ai")
    if "10aj" not in slice_name:
        slice_name = slice_name + "+10aj"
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
          f"{len(checks)} checks ({len(new)} in 10aj), "
          f"{len(entries)} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
