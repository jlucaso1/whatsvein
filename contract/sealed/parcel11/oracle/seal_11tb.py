#!/usr/bin/env python3
"""Seal-prep for parcel 11 slice 11tb: MLow tables
blob load (smpl_tables_blob.rs + tables.proto).

Numbering is assigned at integration, after the 11ac
seal, so by default this only writes the fixture with
provisional ids (P11-11tb-NN) and touches nothing else.
Integration, once the prefix is known:

    python3 seal_11tb.py --apply --prefix <checks before 11tb> \\
        --slices 11a+...+11ac+11tb \\
        --counts "445 in 11a, ..., 14 in 11tb"

which appends to checks.json/checks.md append-only after
the prefix and regenerates MANIFEST.json/MANIFEST.sha256.
Then wire run_11tb.py into checks/run_checks.py (dispatch
list, total assert, summary line), append the coverage,
contract README, parcel README and DECISIONS sealed
entries with the assigned range, and rerun the parcel
verifier. Cases are computed by models_11tb.py
independently of the candidate.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
from pathlib import Path

from models_11tb import (
    CC_BYTES, LSF_BYTES, LSF_F32, LSF_U32, PIN,
    PITCH_BYTES, BlobError, bytes_field, decode_cc,
    decode_heap, decode_lsf, decode_pitch, inflate,
    make_blob, packed_float, packed_sint32,
    packed_uint32, pattern, tag, uint32_field, varint,
)

ROOT = Path(__file__).resolve().parents[4]
CONTRACT = ROOT / "contract" / "sealed" / "parcel11"
CASES = []


def add(kind, desc, **kw):
    CASES.append({"kind": kind, "desc": desc, **kw})


def spots(data: bytes):
    if not data:
        return {"len": 0, "spots": [], "vals": []}
    idx = sorted({0, 1, len(data) // 2, len(data) - 1})
    return {"len": len(data), "spots": idx,
            "vals": [data[i] for i in idx]}


def bytes_case(kind, desc, msg, decoded, names):
    add(kind, desc, msg=msg.hex(),
        fields={name: spots(decoded[name])
                for name in names})


def build_cases() -> None:
    CASES.clear()
    msg = b"".join(
        bytes_field(i + 1, pattern(20 + i * 7, i * 11))
        for i in range(6))
    bytes_case("lsf_bytes", "mlow blob lsf seed bytes",
               msg, decode_lsf(msg), LSF_BYTES)
    msg = b"".join(
        packed_uint32(7 + i, [0, 1, 300 + i, 65535,
                              4294967295])
        for i in range(6))
    msg += tag(9, 0) + varint(777)
    dec = decode_lsf(msg)
    add("lsf_packed_u32", "mlow blob lsf packed uint32",
        msg=msg.hex(),
        fields={name: dec[name] for name in LSF_U32})
    floats = [1.5, -2.25, 0.1, -0.0,
              struct.unpack("<f", struct.pack(
                  "<I", 1))[0],
              struct.unpack("<f", struct.pack(
                  "<I", 0x7F7FFFFF))[0]]
    msg = b"".join(packed_float(13 + i, floats)
                   for i in range(4))
    msg += tag(13, 5) + struct.pack("<f", 3.25)
    dec = decode_lsf(msg)
    add("lsf_floats", "mlow blob lsf packed float",
        msg=msg.hex(),
        fields={name: dec[name] for name in LSF_F32})
    msg = b"".join(
        bytes_field(i + 1, pattern(9 + i * 13, i * 5))
        for i in range(7))
    bytes_case("pitch_bytes", "mlow blob pitch seed bytes",
               msg, decode_pitch(msg), PITCH_BYTES)
    msg = b"".join(
        bytes_field(f, pattern(12 + f, f * 3))
        for f in sorted(CC_BYTES))
    msg += uint32_field(8, 0xF35E0)
    dec = decode_cc(msg)
    add("cc_bytes", "mlow blob cc seed bytes",
        msg=msg.hex(), gain_recon_base=dec[
            "gain_recon_base"],
        fields={name: spots(dec[name])
                for name in CC_BYTES.values()})
    vals = [0, -1, 1, -16384, 16383, -2147483648,
            2147483647]
    msg = packed_sint32(7, vals)
    msg += tag(7, 0) + varint((42 << 1) & 0xFFFFFFFF)
    dec = decode_cc(msg)
    add("cc_sint32", "mlow blob cc packed sint32",
        msg=msg.hex(), vals=dec["acbgains_cb_hr_q14"])
    region = lambda base, data: bytes_field(
        1, uint32_field(1, base) + bytes_field(2, data))
    msg = region(0x1000, pattern(40, 7))
    msg += region(0x8000, b"")
    msg += uint32_field(2, 0x2000)
    msg += uint32_field(3, 0x3000)
    msg += uint32_field(4, 0x4000)
    msg += uint32_field(5, 0x5000)
    dec = decode_heap(msg)
    add("heap_window", "mlow blob heap window",
        msg=msg.hex(),
        regions=[{"base": r["base"],
                  **spots(r["data"])}
                 for r in dec["regions"]],
        g_cc=dec["g_cc"], g_nrg=dec["g_nrg"],
        g_pitch=dec["g_pitch"], g_clk=dec["g_clk"])
    msg = tag(40, 0) + varint(123456)
    msg += tag(41, 1) + pattern(8, 1)
    msg += bytes_field(42, pattern(5, 2))
    msg += tag(43, 5) + pattern(4, 3)
    msg += bytes_field(1, pattern(10, 4))
    dec = decode_pitch(msg)
    add("unknown_skip", "mlow blob unknown fields skip",
        msg=msg.hex(),
        first=spots(dec["blocksegs_bitstream"]))
    msg = bytes_field(1, pattern(6, 1))
    msg += bytes_field(1, pattern(4, 2))
    msg += packed_uint32(7, [1, 2])
    msg += packed_uint32(7, [3])
    dec = decode_lsf(msg)
    add("repeated_fields", "mlow blob repeated fields",
        msg=msg.hex(), rot_8=spots(dec["rot_8"]),
        cb_16=dec["cb_16"])
    add("empty_defaults", "mlow blob empty defaults",
        msg="")
    truncated = [
        (bytes_field(1, pattern(3, 1))[:-1]),
        b"\x0a\x05\x01",
        b"\x80",
        tag(1, 1) + b"\x01\x02",
    ]
    codes = []
    for raw in truncated:
        try:
            decode_pitch(raw)
            codes.append("ok")
        except BlobError as e:
            codes.append(e.code)
    add("truncated", "mlow blob truncated rejection",
        msgs=[m.hex() for m in truncated], codes=codes)
    malformed = [
        b"\x00",
        tag(1, 3),
        tag(1, 0) + varint(1),
        bytes_field(13, b"\x00\x00\x00"),
        b"\xff" * 10 + b"\x01",
    ]
    codes = []
    for raw in malformed:
        try:
            decode_lsf(raw)
            codes.append("ok")
        except BlobError as e:
            codes.append(e.code)
    add("malformed", "mlow blob malformed rejection",
        msgs=[m.hex() for m in malformed], codes=codes)
    inner = bytes_field(1, pattern(84, 3))
    inner += packed_sint32(7, [0, -1, 1, -16384, 16383])
    inner += uint32_field(8, 0xF35E0)
    blob = make_blob(inner)
    dec = decode_cc(inflate(blob))
    add("zlib_load", "mlow blob zlib cc load",
        blob=blob.hex(),
        first=spots(dec["nrgres_gain4_dcmf"]),
        vals=dec["acbgains_cb_hr_q14"],
        gain_recon_base=dec["gain_recon_base"])
    over = make_blob(bytes(4 * 1024 * 1024 + 1))
    bad = [b"\x01\x02\x03", blob[:-3], blob + b"\x00",
           over]
    codes = []
    for raw in bad:
        try:
            inflate(raw)
            codes.append("ok")
        except BlobError as e:
            codes.append(e.code)
    add("zlib_reject", "mlow blob zlib rejection and cap",
        blobs=[b.hex() for b in bad], codes=codes)


def fixture_doc(prefix: int | None) -> dict:
    build_cases()
    cases = []
    for n, case in enumerate(CASES, 1):
        case = dict(case)
        case["n"] = n
        case["id"] = f"P11-{prefix + n:04d}" if prefix \
            else f"P11-11tb-{n:02d}"
        cases.append(case)
    return {"contract": "parcel11", "slice": "11tb",
            "oracle_commit": PIN, "blood": "0.0.22",
            "prefix": prefix, "cases": cases}


def apply_seal(prefix: int, slices: str, counts: str) -> int:
    doc_fixture = fixture_doc(prefix)
    cases = doc_fixture["cases"]
    checks_path = CONTRACT / "checks.json"
    existing = json.loads(checks_path.read_text())
    prefix_checks = existing["checks"][:prefix]
    assert len(prefix_checks) == prefix
    assert prefix_checks[-1]["id"] == f"P11-{prefix:04d}", \
        prefix_checks[-1]
    (CONTRACT / "fixtures" / "voip11tb.json").write_text(
        json.dumps(doc_fixture, indent=1, sort_keys=True)
        + "\n")
    checks = prefix_checks + [
        {"id": c["id"], "kind": c["kind"], "desc": c["desc"]}
        for c in cases]
    doc = dict(existing)
    doc.update(slice=slices, total=len(checks),
               count=len(checks), checks=checks)
    assert doc["checks"][:prefix] == prefix_checks
    checks_path.write_text(
        json.dumps(doc, indent=1, sort_keys=True) + "\n")
    lines = (CONTRACT / "checks.md").read_text().splitlines()
    if "## Slice 11tb" in lines:
        lines = lines[:lines.index("## Slice 11tb")]
    while lines and lines[-1] == "":
        lines.pop()
    lines[0] = f"# Parcel 11 slices {slices} sealed checks"
    lines[2] = f"{len(checks)} checks ({counts})."
    lines += ["", "## Slice 11tb", "",
              f"Total: {len(checks)} "
              f"(appended {len(cases)} after "
              f"P11-{prefix:04d})", ""]
    for case in cases:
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
                "slice": slices}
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
          f"({len(cases)} appended), "
          f"{len(files)} manifest entries")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__.splitlines()[0])
    ap.add_argument("--prefix", type=int, default=None,
                    help="checks sealed before 11tb")
    ap.add_argument("--slices", default=None,
                    help="slice list, e.g. 11a+...+11tb")
    ap.add_argument("--counts", default=None,
                    help="per-slice counts for checks.md")
    ap.add_argument("--apply", action="store_true",
                    help="append to checks.json/checks.md and "
                         "regenerate the manifest")
    args = ap.parse_args()
    if args.apply:
        if args.prefix is None or not args.slices \
                or not args.counts:
            ap.error("--apply needs --prefix, --slices and "
                     "--counts")
        return apply_seal(args.prefix, args.slices,
                          args.counts)
    doc = fixture_doc(args.prefix)
    (CONTRACT / "fixtures" / "voip11tb.json").write_text(
        json.dumps(doc, indent=1, sort_keys=True) + "\n")
    print(f"fixture only: {len(doc['cases'])} cases, "
          f"ids {doc['cases'][0]['id']}.."
          f"{doc['cases'][-1]['id']}; checks.json, "
          f"MANIFEST and run_checks untouched")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
