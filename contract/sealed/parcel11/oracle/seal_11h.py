#!/usr/bin/env python3
"""Seal parcel 11 slice 11h, append-only after P11-3163.

Cases are computed by models_11h.py independently of the
candidate. The first 3163 checks must stay byte-identical
in id/kind/desc; this script refuses to seal over a
different prefix.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from models_11h import (CASES, PIN, add, certificate, cookie,
                        ecdh, public_key, scenario, sign)
from seal_11d_models import dtls_record

ROOT = Path(__file__).resolve().parents[4]
CONTRACT = ROOT / "contract" / "sealed" / "parcel11"
PREFIX = 3163


def hx(data: bytes) -> str:
    return data.hex()


add("constants11h", "dtls handshake constants")
for scalar in range(1, 21):
    key = scalar.to_bytes(32, "big")
    add("p256_public", f"p256 public {scalar}", key=hx(key),
        expected=hx(public_key(key)))
RFC_KEY = bytes.fromhex(
    "c9afa9d845ba75166b5c215767b1d6934e50c3db36e89b127b8a622b120f6721")
add("p256_public", "p256 public rfc6979 key", key=hx(RFC_KEY),
    expected=hx(public_key(RFC_KEY)))
for a, b in ((1, 2), (3, 7), (0x11, 0x22)):
    ka = bytes([a]) * 32 if a > 20 else a.to_bytes(32, "big")
    kb = bytes([b]) * 32 if b > 20 else b.to_bytes(32, "big")
    add("p256_ecdh", f"p256 ecdh {a} {b}", key=hx(ka),
        peer=hx(public_key(kb)), expected=hx(ecdh(
            ka, public_key(kb))))
add("p256_decode_bad", "p256 decode rejects off-curve",
    data=hx(b"\x04" + b"\x01" * 64))
add("p256_decode_bad", "p256 decode rejects short",
    data=hx(b"\x04" + b"\x01" * 10))
for n, message in enumerate((b"sample", b"", b"hello dtls",
                             bytes(range(256)))):
    add("ecdsa_sign", f"ecdsa sign {n}", key=hx(RFC_KEY),
        message=hx(message),
        expected=hx(sign(RFC_KEY, message)))
    add("ecdsa_verify", f"ecdsa verify {n}",
        public=hx(public_key(RFC_KEY)), message=hx(message),
        signature=hx(sign(RFC_KEY, message)), expected=True)
    add("ecdsa_verify", f"ecdsa verify tampered {n}",
        public=hx(public_key(RFC_KEY)),
        message=hx(message + b"!"),
        signature=hx(sign(RFC_KEY, message)), expected=False)

for n, (key, serial) in enumerate((
        (bytes([0x11]) * 32, 1), (bytes([0x22]) * 32, 2),
        (RFC_KEY, 0x0102030405))):
    cert = certificate(key, "wa-voip", serial,
                       "260101000000Z", "360101000000Z")
    add("certificate", f"certificate {n}", key=hx(key),
        serial=serial, expected=hx(cert),
        fingerprint=hashlib.sha256(cert).hexdigest(),
        public=hx(public_key(key)))

CLIENT_KEY = bytes([0x11]) * 32
SERVER_KEY = bytes([0x22]) * 32
CLIENT_EPH = bytes([0x33]) * 32
SERVER_EPH = bytes([0x44]) * 32
CLIENT_RANDOM = bytes(range(1, 33))
SERVER_RANDOM = bytes(range(101, 133))
COOKIE_SECRET = bytes([0x55]) * 32
SCENARIO_A = {
    "client_key": hx(CLIENT_KEY), "server_key": hx(SERVER_KEY),
    "client_eph": hx(CLIENT_EPH), "server_eph": hx(SERVER_EPH),
    "client_random": hx(CLIENT_RANDOM),
    "server_random": hx(SERVER_RANDOM),
    "cookie_secret": hx(COOKIE_SECRET),
}
result_a = scenario(CLIENT_KEY, SERVER_KEY, CLIENT_EPH,
                    SERVER_EPH, CLIENT_RANDOM, SERVER_RANDOM,
                    COOKIE_SECRET)
for i, flight in enumerate(result_a["flights"]):
    add("handshake_flight", f"handshake flight {i}",
        scenario=SCENARIO_A, index=i, expected=flight)
for field in ("master_secret", "srtp_client_key",
              "srtp_server_key", "srtp_client_salt",
              "srtp_server_salt", "app_client", "app_server"):
    add("handshake_field", f"handshake {field}",
        scenario=SCENARIO_A, field=field,
        expected=result_a[field])
add("handshake_established", "handshake established both",
    scenario=SCENARIO_A)
add("handshake_retransmit", "flight retransmission timing",
    scenario=SCENARIO_A)
add("handshake_duplicate", "duplicate flights resent",
    scenario=SCENARIO_A)
add("handshake_bad_finished", "tampered finished rejected",
    scenario=SCENARIO_A)
add("handshake_app_replay", "application replay rejected",
    scenario=SCENARIO_A)

SCENARIO_B = {
    "client_key": hx(bytes([0x66]) * 32),
    "server_key": hx(bytes([0x77]) * 32),
    "client_eph": hx(bytes([0x88]) * 32),
    "server_eph": hx(bytes([0x99]) * 32),
    "client_random": hx(bytes(range(200, 232))),
    "server_random": hx(bytes(range(50, 82))),
    "cookie_secret": hx(bytes([0xAA]) * 32),
}
result_b = scenario(
    bytes([0x66]) * 32, bytes([0x77]) * 32,
    bytes([0x88]) * 32, bytes([0x99]) * 32,
    bytes(range(200, 232)), bytes(range(50, 82)),
    bytes([0xAA]) * 32)
for i in (0, 3, 5):
    add("handshake_flight", f"handshake b flight {i}",
        scenario=SCENARIO_B, index=i,
        expected=result_b["flights"][i])
add("handshake_field", "handshake b master secret",
    scenario=SCENARIO_B, field="master_secret",
    expected=result_b["master_secret"])

add("cookie", "dtls cookie value", secret=hx(COOKIE_SECRET),
    client_random=hx(CLIENT_RANDOM),
    expected=hx(cookie(COOKIE_SECRET, CLIENT_RANDOM)))
alert = dtls_record(21, 0xFEFD, 0, 0, bytes([2, 20]))
add("bad_cookie", "bad cookie alert", scenario=SCENARIO_A,
    expected=hx(alert))
add("peer_alert", "peer alert surfaces", scenario=SCENARIO_A)


def main() -> int:
    checks_path = CONTRACT / "checks.json"
    existing = json.loads(checks_path.read_text())
    prefix = existing["checks"][:PREFIX]
    assert len(prefix) == PREFIX
    assert prefix[-1]["id"] == "P11-3163", prefix[-1]
    checks = list(prefix)
    for i, case in enumerate(CASES, PREFIX + 1):
        case = dict(case)
        case["id"] = f"P11-{i:04d}"
        checks.append(case)
    fixture = {"contract": "parcel11", "slice": "11h",
               "oracle_commit": PIN, "blood": "0.0.22",
               "cases": checks[PREFIX:]}
    (CONTRACT / "fixtures" / "voip11h.json").write_text(
        json.dumps(fixture, indent=1, sort_keys=True) + "\n")
    doc = dict(existing)
    doc.update(slice="11a+11b+11c+11d+11e+11f+11g+11h",
               total=len(checks), count=len(checks),
               checks=prefix + [
                   {"id": c["id"], "kind": c["kind"],
                    "desc": c["desc"]} for c in checks[PREFIX:]])
    assert doc["checks"][:PREFIX] == prefix
    checks_path.write_text(
        json.dumps(doc, indent=1, sort_keys=True) + "\n")
    lines = (CONTRACT / "checks.md").read_text().splitlines()
    if "## Slice 11h" in lines:
        lines = lines[:lines.index("## Slice 11h")]
    while lines and lines[-1] == "":
        lines.pop()
    lines[0] = ("# Parcel 11 slices "
                "11a+11b+11c+11d+11e+11f+11g+11h sealed checks")
    lines[2] = (f"{len(checks)} checks (445 in 11a, 544 in 11b, "
                f"511 in 11c, 429 in 11d, 403 in 11e, "
                f"253 in 11f, 578 in 11g, {len(CASES)} in 11h).")
    lines += ["", "## Slice 11h", "",
              f"Total: {len(checks)} "
              f"(appended {len(CASES)} after P11-3163)", ""]
    for case in checks[PREFIX:]:
        lines.append(
            f"- {case['id']} {case['kind']}: {case['desc']}")
    (CONTRACT / "checks.md").write_text("\n".join(lines) + "\n")
    files = []
    for path in sorted(CONTRACT.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(CONTRACT).as_posix()
        if rel in ("MANIFEST.json", "MANIFEST.sha256"):
            continue
        if "__pycache__" in rel:
            continue
        raw = path.read_bytes()
        files.append({"bytes": len(raw), "path": rel,
                      "sha256": hashlib.sha256(raw).hexdigest()})
    manifest = {"blood": "0.0.22",
                "checks": ["checks/run_checks.py"],
                "file_count": len(files), "files": files,
                "oracle_pin": PIN, "parcel": "parcel11",
                "slice": "11a+11b+11c+11d+11e+11f+11g+11h"}
    manifest_path = CONTRACT / "MANIFEST.json"
    manifest_path.write_text(
        json.dumps(manifest, indent=1, sort_keys=True) + "\n")
    companion = {f["path"]: f["sha256"] for f in files}
    companion["MANIFEST.json"] = hashlib.sha256(
        manifest_path.read_bytes()).hexdigest()
    (CONTRACT / "MANIFEST.sha256").write_text(
        "".join(f"{digest}  {rel}\n"
                for rel, digest in sorted(companion.items())))
    print(f"sealed {len(checks)} checks "
          f"({len(CASES)} appended), {len(files)} manifest entries")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
