#!/usr/bin/env python3
"""Append sealed parcel 10 slice 10ak fixtures and checks, then reseal.

Provenance: pair, pair-code and post-auth rules
transcribed from the whatsapp-rust oracle at
162a04aa152007cdb9f7fe817dfd8aa6381cc9d2
(wacore/src/pair.rs, src/pair.rs, wacore/src/pair_code.rs,
src/pair_code.rs, src/client/node_io.rs handle_success,
wacore/src/iq/passive.rs, src/features/presence.rs,
wacore/src/ib.rs unified session), read not executed.
Expected renders are computed here from those rules,
independently of the candidate. The fake peer cipher is
a declared harness fake, not Signal. Append-only after
P10-4902 and idempotent (10ak checks are stripped and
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
OWN = "5511000000000:4@s.whatsapp.net"

CASES = [
    "pair qr data make parse five fields",
    "pair qr parse refusals too few and empty",
    "pair device refs rotation ack error nodes",
    "pair crypto verify sign apply success",
    "pair crypto forged adv hmac refused 401",
    "pair lid migrated decision and absent props",
    "pair code crockford encode validate",
    "pair code hello finish iq and ref parse",
    "pair code stage two bundle preparation",
    "pair code flow state admission",
    "post auth reconnect plan and apply",
    "post auth fresh pairing plan ignored success",
    "post auth passive presence unified nodes",
    "chain identity session sqlite round trip scoped",
    "fake peer pair success post auth dm ping persisted",
    "pair code primary hello parse and completion",
]


def fixture():
    return {
        "qr_ref": "the-ref",
        "qr_client_type": "1",
        "qr_too_few": "TooFewQrFields:3",
        "qr_empty": "EmptyQrField",
        "ref_one": "ref-one",
        "exhausted_keep": "KeepSocketPairCodeOutstanding",
        "exhausted_disconnect": "DisconnectForFreshRefs",
        "ack_render": (
            '<iq to="s.whatsapp.net" id="iq-1" '
            'type="result"></iq>'),
        "error_render": (
            '<iq to="s.whatsapp.net" type="error" '
            'id="iq-2"><error code="401" '
            'text="hmac-mismatch"></error></iq>'),
        "biz": "Biz Name",
        "sign_tag": "pair-device-sign",
        "hmac_mismatch": "Crypto:401:hmac-mismatch",
        "crockford_zero": "11111111",
        "crockford_max": "ZZZZZZZZ",
        "phone": "5511999999999",
        "hello_jid": 'jid="5511999999999@s.whatsapp.net"',
        "wrong_ref": "WrongRef",
        "admitted": "Admitted",
        "expired": "Expired",
        "lid": "123456789012345:4@lid",
        "presence_render": (
            '<presence type="available" '
            'name="Example"></presence>'),
        "unified_id": "259200000",
        "completed": "Completed",
        "live_server": [
            'id="pair-device-1" type="result"',
            "pair-device-sign",
            'key-index="7"',
            "unified_session",
            "<active/>",
            'type="available" name="Biz Name"',
            f'<receipt to="{PEER}" id="PING1"/>',
        ],
        "live_client": [
            "frames=4",
            "qr=2",
            "paired=true",
            "expect_disconnect=true",
            "connected=true",
            "messages=1",
            "qr0=ref-alpha,",
            "pn=true",
            f"pn={OWN}",
            "push=Biz Name",
            "login=1",
        ],
    }


def build_checks(fx):
    return [{"kind": "10ak.body", "case": i, "desc": desc}
            for i, desc in enumerate(CASES)]


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, sort_keys=True)
                    + "\n", encoding="utf-8")


def main() -> int:
    fx = fixture()
    write_json(CONTRACT / "fixtures" / "pair_host.json",
               fx)
    data = json.loads((CONTRACT / "checks.json").read_text())
    base = [c for c in data["checks"]
            if not c["kind"].startswith(
                ("10ak.",))]
    new = build_checks(fx)
    checks = base + new
    for i, c in enumerate(checks):
        c["id"] = f"P10-{i + 1:03d}"
    slice_name = data.get("slice", "10a")
    if "10ak" not in slice_name:
        slice_name = slice_name + "+10ak"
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
          f"{len(checks)} checks ({len(new)} in 10ak), "
          f"{len(entries)} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
