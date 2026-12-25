#!/usr/bin/env python3
"""Seal-prep for parcel 11 slice 11ai: MLow LR pitch
heap-window encode (encode_smpl_pitch p6!=0).

Numbering is assigned at integration, after the 11x seal,
so by default this only writes the fixture with
provisional ids (P11-11ai-NN) and touches nothing else.
Integration, once the prefix is known:

    python3 seal_11ai.py --apply --prefix <checks before 11ai> \\
        --slices 11a+...+11ai \\
        --counts "445 in 11a, ..., 14 in 11ai"

which appends to checks.json/checks.md append-only after
the prefix and regenerates MANIFEST.json/MANIFEST.sha256.
Then wire run_11ai.py into checks/run_checks.py (dispatch
list, total assert, summary line), append the coverage,
contract README, parcel README and DECISIONS sealed
entries with the assigned range, and rerun the parcel
verifier. Cases are computed by models_11ai.py
independently of the candidate.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

from models_11ai import PIN, encode_smpl_pitch_lr, mem_fixture
from models_11e import RangeEncoder
from models_11n import LsfState

ROOT = Path(__file__).resolve().parents[4]
CONTRACT = ROOT / "contract" / "sealed" / "parcel11"
CASES = []


def add(kind, desc, **kw):
    CASES.append({"kind": kind, "desc": desc, **kw})




def pitch_case(desc, p3, counts, gain_idx, filt_idx,
               blockseg_idx=0, laginds=None,
               prev_gain=-1, prev_filt=-1):
    enc = RangeEncoder(513)
    st = LsfState()
    st.prev_gain_idx = prev_gain
    st.prev_filt_idx = prev_filt
    st.prev_lagblk = -1
    st.prev_lagidx = -1
    pp = {"gain_idx": gain_idx, "filt_idx": filt_idx,
          "blockseg_idx": blockseg_idx,
          "laginds": laginds or [0] * 8}
    mode = encode_smpl_pitch_lr(
        enc, mem_fixture(), st, p3, counts, pp)
    enc.done()
    add("pitch_lr", desc, p3=p3, counts=counts,
        gain_idx=gain_idx, filt_idx=filt_idx,
        blockseg_idx=blockseg_idx,
        laginds=pp["laginds"], prev_gain=prev_gain,
        prev_filt=prev_filt, mode=mode,
        bytes=list(enc.buf[:enc.offs]),
        err=enc.err, prev_gain_after=st.prev_gain_idx,
        prev_filt_after=st.prev_filt_idx,
        prev_lagblk=st.prev_lagblk,
        prev_lagidx=st.prev_lagidx)


def build_cases() -> None:
    add("constants11ai", "mlow lr pitch constants")
    pitch_case("lr basic", 4, [1, 1, 1, 1],
               [1, 2, 3, 4], [0, 1, 2, 3])
    pitch_case("lr zero counts", 4, [0, 0, 0, 0],
               [0, 0, 0, 0], [5, 5, 5, 5])
    pitch_case("lr high gains", 4, [2, 2, 2, 2],
               [15, 15, 15, 15], [33, 33, 33, 33])
    pitch_case("lr two subframes", 2, [1, 1, 0, 0],
               [3, 4, 0, 0], [2, 3, 0, 0])
    pitch_case("lr prev state", 4, [1, 0, 1, 0],
               [5, 6, 7, 8], [9, 10, 11, 12],
               prev_gain=7, prev_filt=9)
    pitch_case("lr blockseg 0b", 4, [1, 1, 1, 1],
               [2, 2, 2, 2], [1, 1, 1, 1],
               blockseg_idx=0, laginds=[0] * 8)
    pitch_case("lr blockseg 0c", 4, [3, 0, 0, 3],
               [9, 1, 1, 9], [20, 0, 0, 20],
               blockseg_idx=0,
               laginds=[0] * 8)
    pitch_case("lr mid gains", 4, [1, 1, 1, 1],
               [8, 8, 8, 8], [17, 17, 17, 17])
    pitch_case("lr single count", 4, [0, 0, 0, 1],
               [4, 4, 4, 4], [4, 4, 4, 4])
    pitch_case("lr descending", 4, [1, 1, 1, 1],
               [12, 9, 6, 3], [30, 20, 10, 0])
    pitch_case("lr prev filt zero", 4, [1, 1, 1, 1],
               [1, 1, 1, 1], [0, 0, 0, 0],
               prev_gain=0, prev_filt=0)
    pitch_case("lr blockseg 0d", 2, [1, 1, 0, 0],
               [15, 14, 0, 0], [33, 32, 0, 0],
               blockseg_idx=0, laginds=[0] * 8)
    pitch_case("lr repeat", 4, [1, 1, 1, 1],
               [1, 2, 3, 4], [0, 1, 2, 3])


def fixture_doc(prefix: int | None) -> dict:
    build_cases()
    cases = []
    for n, case in enumerate(CASES, 1):
        case = dict(case)
        case["n"] = n
        case["id"] = f"P11-{prefix + n:04d}" if prefix \
            else f"P11-11ai-{n:02d}"
        cases.append(case)
    return {"contract": "parcel11", "slice": "11ai",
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
    (CONTRACT / "fixtures" / "voip11ai.json").write_text(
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
    if "## Slice 11ai" in lines:
        lines = lines[:lines.index("## Slice 11ai")]
    while lines and lines[-1] == "":
        lines.pop()
    lines[0] = f"# Parcel 11 slices {slices} sealed checks"
    lines[2] = f"{len(checks)} checks ({counts})."
    lines += ["", "## Slice 11ai", "",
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
                    help="checks sealed before 11ai")
    ap.add_argument("--slices", default=None,
                    help="slice list, e.g. 11a+...+11ai")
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
    (CONTRACT / "fixtures" / "voip11ai.json").write_text(
        json.dumps(doc, indent=1, sort_keys=True) + "\n")
    print(f"fixture only: {len(doc['cases'])} cases, "
          f"ids {doc['cases'][0]['id']}.."
          f"{doc['cases'][-1]['id']}; checks.json, "
          f"MANIFEST and run_checks untouched")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
