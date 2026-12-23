#!/usr/bin/env python3
"""Generate sealed parcel 6 fixtures, checks list, and manifest.

KEM vectors come from the Rust oracle in this directory (libcrux-ml-kem
0.0.12, the whatsapp-rust PQXDH backend, cross-checked against RustCrypto
ml-kem 0.3.7 and the NIST ACVP ML-KEM-keyGen-FIPS203 vector). PQXDH,
record, wire, node, and gate vectors are computed here from the
whatsapp-rust wacore-libsignal and wacore iq/prekeys constants and
codecs, with HKDF-SHA256 implemented over hmac/hashlib.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import struct
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONTRACT = HERE.parent
ROOT = CONTRACT.parents[2]
SKIP_DIRS = {"target", ".oracle-target", "__pycache__", ".blood", ".git"}


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n", encoding="utf-8")


def run_oracle() -> dict:
    env = dict(os.environ)
    env["CARGO_TARGET_DIR"] = os.environ.get("CARGO_TARGET_DIR", str(ROOT / ".oracle-target"))
    env["CARGO_HOME"] = os.environ.get("CARGO_HOME", str(ROOT / ".cargo-home"))
    proc = subprocess.run(
        ["cargo", "run", "--release", "--quiet"],
        cwd=str(HERE), env=env, capture_output=True, text=True, timeout=1200,
    )
    if proc.returncode != 0:
        sys.stderr.write(proc.stdout[-2000:] + proc.stderr[-2000:])
        raise SystemExit("oracle cargo run failed")
    return json.loads(proc.stdout.strip().splitlines()[-1])


def hkdf64(ikm: bytes, info: bytes) -> bytes:
    prk = hmac.new(bytes(32), ikm, hashlib.sha256).digest()
    out = b""
    t = b""
    c = 1
    while len(out) < 64:
        t = hmac.new(prk, t + info + bytes([c]), hashlib.sha256).digest()
        out += t
        c += 1
    return out[:64]


def varint(out: bytearray, v: int) -> None:
    while v >= 128:
        out.append((v & 127) | 128)
        v >>= 7
    out.append(v)


def uintf(out: bytearray, n: int, v: int) -> None:
    varint(out, n << 3)
    varint(out, v)


def bytesf(out: bytearray, n: int, b: bytes) -> None:
    varint(out, (n << 3) | 2)
    varint(out, len(b))
    out += b


def fixed64f(out: bytearray, n: int, v: int) -> None:
    varint(out, (n << 3) | 1)
    out += struct.pack("<Q", v)


def kem_fixture(oracle: dict) -> dict:
    nist = oracle["keygen"][0]
    return {
        "nist": {
            "source": "NIST ACVP-Server c719d09ba78c58c8a2083f0967c23fafb2e088bc "
                      "ML-KEM-keyGen-FIPS203 group 3 case 51",
            "seed": nist["seed"],
            "ek": nist["ek"],
            "ek_sha256": hashlib.sha256(bytes.fromhex(nist["ek"])).hexdigest(),
        },
        "keygen": oracle["keygen"][1:],
        "encaps": oracle["encaps"],
        "decaps_tamper": oracle["decaps_tamper"],
    }


def pqxdh_fixture() -> dict:
    dh = {f"dh{i}": bytes([i] * 32) for i in (1, 2, 3, 4)}
    kem = bytes([9] * 32)
    prefix = b"\xff" * 32
    cases = []
    for name, parts, has_kem in [
        ("classic3", ["dh1", "dh2", "dh3"], False),
        ("classic4", ["dh1", "dh2", "dh3", "dh4"], False),
        ("pq3", ["dh1", "dh2", "dh3"], True),
        ("pq4", ["dh1", "dh2", "dh3", "dh4"], True),
    ]:
        transcript = prefix + b"".join(dh[p] for p in parts)
        if has_kem:
            transcript += kem
        info = b"WhisperText_X25519_SHA-256_CRYSTALS-KYBER-1024" if has_kem else b"WhisperText"
        okm = hkdf64(transcript, info)
        cases.append({
            "case": name,
            "dh1": dh["dh1"].hex(), "dh2": dh["dh2"].hex(), "dh3": dh["dh3"].hex(),
            "dh4": dh["dh4"].hex() if "dh4" in parts else None,
            "kem": kem.hex() if has_kem else None,
            "root": okm[:32].hex(), "chain": okm[32:].hex(),
            "version": 4 if has_kem else 3,
        })
    return {"cases": cases, "zero_dh_case": "zero_dh1"}


def record_fixture() -> dict:
    seed = bytes([7] * 64)
    sig = bytes([8] * 64)
    enc = bytearray()
    uintf(enc, 1, 66051)
    bytesf(enc, 2, seed)
    bytesf(enc, 3, sig)
    fixed64f(enc, 4, 1700000000000)
    uintf(enc, 5, 1)
    bad_id = bytearray()
    uintf(bad_id, 1, 16777215)
    bytesf(bad_id, 2, seed)
    bytesf(bad_id, 3, sig)
    bad_ts = bytearray()
    uintf(bad_ts, 1, 66051)
    bytesf(bad_ts, 2, seed)
    bytesf(bad_ts, 3, sig)
    uintf(bad_ts, 4, 5)
    short_seed = bytearray()
    uintf(short_seed, 1, 66051)
    bytesf(short_seed, 2, seed[:63])
    bytesf(short_seed, 3, sig)
    return {
        "record": {
            "id": 66051, "seed": seed.hex(), "signature": sig.hex(),
            "timestamp": 1700000000000, "last_resort": True,
            "encoded": bytes(enc).hex(),
        },
        "errors": [
            {"case": "record.id_limit", "input": bytes(bad_id).hex(),
             "error": "invalid encoding: kyber prekey id out of range"},
            {"case": "record.missing_seed", "input": "08838404",
             "error": "invalid encoding: missing required field"},
            {"case": "record.bad_timestamp", "input": bytes(bad_ts).hex(),
             "error": "invalid encoding: timestamp must be fixed64"},
            {"case": "record.short_seed", "input": bytes(short_seed).hex(),
             "error": "invalid encoding: invalid byte length"},
        ],
    }


def wire_fixture() -> dict:
    suf = bytearray()
    uintf(suf, 7, 7)
    bytesf(suf, 8, b"\x01\x02\x03")
    body = bytearray()
    uintf(body, 5, 42)
    uintf(body, 6, 3)
    uintf(body, 7, 16777214)
    bytesf(body, 8, b"\xaa\xbb\xcc")
    id_only = bytearray()
    uintf(id_only, 7, 16777214)
    ct_only = bytearray()
    bytesf(ct_only, 8, b"\xaa\xbb\xcc")
    id_limit = bytearray()
    uintf(id_limit, 7, 16777215)
    bytesf(id_limit, 8, b"\xaa\xbb\xcc")
    id_bytes = bytearray()
    bytesf(id_bytes, 7, b"\x01")
    bytesf(id_bytes, 8, b"\xaa")
    return {
        "suffix": {"id": 7, "ciphertext": "010203", "encoded": bytes(suf).hex()},
        "fields_case": {"case": "wire.fields.valid", "body": bytes(body).hex(),
                        "id": 16777214, "ciphertext": "aabbcc"},
        "errors": [
            {"case": "wire.fields.incomplete_id", "input": bytes(id_only).hex(),
             "error": "invalid encoding: incomplete kyber prekey fields"},
            {"case": "wire.fields.incomplete_ct", "input": bytes(ct_only).hex(),
             "error": "invalid encoding: incomplete kyber prekey fields"},
            {"case": "wire.fields.id_limit", "input": bytes(id_limit).hex(),
             "error": "invalid encoding: kyber prekey id out of range"},
            {"case": "wire.fields.id_wrong_type", "input": bytes(id_bytes).hex(),
             "error": "invalid encoding: expected varint"},
        ],
        "version_cases": [
            {"byte": 68, "pairwise": True, "pqxdh": True},
            {"byte": 51, "pairwise": True, "pqxdh": False},
            {"byte": 34, "pairwise": False, "pqxdh": False},
        ],
    }


def node_fixture() -> dict:
    return {
        "valid": {"id": 66051, "id_bytes": "010203", "value_len": 1568, "value_byte": 3,
                  "signature_byte": 8},
        "malformed": [
            {"case": "node.id_limit", "id_bytes": "ffffff", "value_len": 1568,
             "value_byte": 3, "signature_len": 64},
            {"case": "node.id_short", "id_bytes": "0102", "value_len": 1568,
             "value_byte": 3, "signature_len": 64},
            {"case": "node.value_short", "id_bytes": "010203", "value_len": 1567,
             "value_byte": 3, "signature_len": 64},
            {"case": "node.signature_short", "id_bytes": "010203", "value_len": 1568,
             "value_byte": 3, "signature_len": 63},
        ],
    }


def gates_fixture() -> dict:
    return {
        "props_cases": [
            {"case": 1, "keys_upload": True, "one_to_one_flag": True, "batch": 0,
             "max_keys": -5, "expect": {"batch": 10, "max_keys": 200, "one_to_one": True}},
            {"case": 2, "keys_upload": True, "one_to_one_flag": False,
             "batch": 9223372036854775807, "max_keys": 9223372036854775807,
             "expect": {"batch": 256, "max_keys": 4096, "one_to_one": False}},
            {"case": 3, "keys_upload": False, "one_to_one_flag": True, "batch": 10,
             "max_keys": 200, "expect": {"batch": 10, "max_keys": 200, "one_to_one": False}},
            {"case": 4, "keys_upload": True, "one_to_one_flag": True, "batch": 10,
             "max_keys": 4, "expect": {"batch": 4, "max_keys": 4, "one_to_one": True}},
        ],
        "id_at_cases": [
            {"start": 5, "offset": 3, "expect": 8},
            {"start": 16777214, "offset": 1, "expect": 0},
            {"start": 16777214, "offset": 3, "expect": 2},
        ],
        "request_error_cases": [
            {"code": 400, "expect": True}, {"code": 499, "expect": True},
            {"code": 500, "expect": False}, {"code": 399, "expect": False},
            {"code": 503, "expect": False},
        ],
    }


def errors_fixture() -> dict:
    return {
        "cases": [
            {"case": "kem.encapsulate_short_public", "op": "encapsulate",
             "public_len": 1567, "public_byte": 0,
             "error": "invalid encoding: kyber public key length"},
            {"case": "kem.encapsulate_modulus", "op": "encapsulate",
             "public_len": 1568, "public_byte": 255,
             "error": "invalid encoding: invalid kyber public key"},
            {"case": "kem.encapsulate_empty_public", "op": "encapsulate",
             "public_len": 0, "public_byte": 0,
             "error": "invalid encoding: kyber public key length"},
            {"case": "kem.decapsulate_short_ct", "op": "decapsulate",
             "ct_len": 1567, "error": "invalid encoding: kyber ciphertext length"},
            {"case": "kem.decapsulate_empty_ct", "op": "decapsulate",
             "ct_len": 0, "error": "invalid encoding: kyber ciphertext length"},
        ],
    }


def constants_fixture() -> dict:
    return {
        "q": 3329, "n": 256, "k": 4,
        "public_key_size": 1568, "ciphertext_size": 1568,
        "seed_size": 64, "shared_secret_size": 32,
        "kyber_pre_key_id_limit": 16777215,
        "pqxdh_version": 4,
        "pqxdh_info": "WhisperText_X25519_SHA-256_CRYSTALS-KYBER-1024",
        "default_batch": 10, "default_max_keys": 200,
        "max_batch": 256, "max_keys_limit": 4096,
    }


def build_checks(fx: dict) -> list:
    checks = []

    def add(kind, case, fixture, assertion):
        checks.append({
            "id": f"P6-{len(checks) + 1:03d}", "kind": kind, "case": case,
            "fixture": fixture, "assert": assertion,
        })

    add("constants.table", "constants.all", "constants.json",
        "sizes, limits, version, info string, and error messages match the oracle constants")
    add("kem.keygen", "kem.keygen.nist", "kem.json",
        "public_key(nist seed) equals the NIST ACVP encapsulation key byte for byte")
    for c in fx["kem"]["keygen"]:
        add("kem.keygen", f"kem.keygen.case{c['case']}", "kem.json",
            "public_key(seed) equals the oracle encapsulation key byte for byte")
    for c in fx["kem"]["encaps"]:
        add("kem.encapsulate", f"kem.encapsulate.case{c['case']}", "kem.json",
            "encapsulate(ek, m) ciphertext hash and shared secret match the oracle")
    for c in fx["kem"]["decaps_tamper"]:
        add("kem.decapsulate_tamper", f"kem.decapsulate_tamper.case{c['case']}", "kem.json",
            "decapsulate(seed, tampered ct) equals the implicit rejection secret")
    add("kem.decapsulate_roundtrip", "kem.decapsulate.roundtrip", "kem.json",
        "decapsulate(seed, encapsulate(ek, m).ct) returns the encapsulated secret")
    for e in fx["errors"]["cases"]:
        add("kem.errors", e["case"], "errors.json",
            "malformed input fails with the oracle error message")
    for c in fx["pqxdh"]["cases"]:
        add("pqxdh.transcript", f"pqxdh.{c['case']}", "pqxdh.json",
            "initial_secrets returns the oracle root, chain key, and version")
    add("pqxdh.errors", "pqxdh.zero_dh1", "pqxdh.json",
        "an all-zero DH output fails with the crypto error message")
    add("record.encode", "record.encode.valid", "record.json",
        "encode_kyber_record emits the oracle storage bytes")
    add("record.decode", "record.decode.valid", "record.json",
        "decode_kyber_record returns the oracle record")
    for e in fx["record"]["errors"]:
        add("record.errors", e["case"], "record.json",
            "malformed record fails with the oracle error message")
    add("wire.suffix", "wire.suffix.valid", "wire.json",
        "encode_kyber_suffix emits fields 7 and 8 in oracle form")
    add("wire.fields", "wire.fields.valid", "wire.json",
        "decode_kyber_fields returns the oracle id and ciphertext")
    for e in fx["wire"]["errors"]:
        add("wire.errors", e["case"], "wire.json",
            "malformed wrapper fields fail with the oracle error message")
    add("wire.version", "wire.version.cases", "wire.json",
        "version byte helpers match the oracle framing")
    add("node.valid", "node.valid", "node.json",
        "parse_kyber_node accepts the oracle node shape")
    for m in fx["node"]["malformed"]:
        add("node.malformed", m["case"], "node.json",
            "parse_kyber_node returns none for the malformed entry")
    add("node.id_bytes", "node.id_bytes", "node.json",
        "kyber_node_id_bytes truncates to 3-byte big-endian like the oracle")
    for c in fx["gates"]["props_cases"]:
        add("gates.props", f"gates.props.case{c['case']}", "gates.json",
            "pq_gates_from_props clamps like the oracle")
    add("gates.id_at", "gates.id_at.cases", "gates.json",
        "kyber_id_at wraps below the limit like the oracle")
    add("gates.request_error", "gates.request_error.cases", "gates.json",
        "upload rejection classification matches the oracle")
    add("invariant.kem_roundtrip", "invariant.kem_roundtrip", "kem.json",
        "encapsulate then decapsulate returns the secret for deterministic seeds, "
        "and a flipped ciphertext byte changes the secret")
    add("invariant.record_roundtrip", "invariant.record_roundtrip", "record.json",
        "decode(encode(record)) returns the record for deterministic records")
    return checks


def seal_manifest() -> None:
    entries = []
    for path in sorted(CONTRACT.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(CONTRACT)
        if rel.parts[0] in SKIP_DIRS or any(p in SKIP_DIRS for p in rel.parts):
            continue
        if path.name in ("MANIFEST.json", "MANIFEST.sha256"):
            continue
        data = path.read_bytes()
        entries.append({
            "path": rel.as_posix(), "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
        })
    manifest = {
        "parcel": "parcel6",
        "blood": "0.0.19",
        "oracle": {
            "repo": "oxidezap/whatsapp-rust",
            "crate": "wacore/libsignal (engine/kem.rs, engine/pairwise.rs, "
                     "engine/codec.rs, engine/wire.rs) + wacore iq/prekeys.rs",
            "kem_backend": "libcrux-ml-kem 0.0.12 mlkem1024, cross-checked "
                           "against RustCrypto ml-kem 0.3.7",
            "nist": "ACVP-Server c719d09ba78c58c8a2083f0967c23fafb2e088bc "
                    "ML-KEM-keyGen-FIPS203 group 3 case 51",
        },
        "rule": "every file under this directory recursively is listed here, "
                "except MANIFEST.json and MANIFEST.sha256 themselves; an "
                "unlisted file, a missing file, or a hash mismatch fails "
                "verification before any check runs",
        "file_count": len(entries),
        "checks": ["checks/run_checks.py"],
        "files": entries,
    }
    mp = CONTRACT / "MANIFEST.json"
    mp.write_text(json.dumps(manifest, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    lines = []
    for e in entries:
        lines.append(f"{e['sha256']}  {e['path']}")
    lines.append(f"{hashlib.sha256(mp.read_bytes()).hexdigest()}  MANIFEST.json")
    (CONTRACT / "MANIFEST.sha256").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    oracle = run_oracle()
    fx = {
        "kem": kem_fixture(oracle),
        "pqxdh": pqxdh_fixture(),
        "record": record_fixture(),
        "wire": wire_fixture(),
        "node": node_fixture(),
        "gates": gates_fixture(),
        "errors": errors_fixture(),
        "constants": constants_fixture(),
    }
    fixtures_dir = CONTRACT / "fixtures"
    for name in ("kem", "pqxdh", "record", "wire", "node", "gates", "errors", "constants"):
        write_json(fixtures_dir / f"{name}.json", fx[name])
    checks = build_checks(fx)
    write_json(CONTRACT / "checks.json", {"checks": checks})
    md = ["# Parcel 6 sealed checks", ""]
    md += ["| ID | Kind | Case | Fixture | Assert |", "|---|---|---|---|---|"]
    for c in checks:
        md.append(f"| {c['id']} | {c['kind']} | {c['case']} | {c['fixture']} | {c['assert']} |")
    (CONTRACT / "checks.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    seal_manifest()
    print(f"sealed parcel6: {len(checks)} checks")
    return 0


if __name__ == "__main__":
    sys.exit(main())
