#!/usr/bin/env python3
"""Seal-prep for parcel 11 slice 11af: MLow CELP
analysis entry points (analysis.rs completion).

Numbering is assigned at integration, after the 11x seal,
so by default this only writes the fixture with
provisional ids (P11-11af-NN) and touches nothing else.
Integration, once the prefix is known:

    python3 seal_11af.py --apply --prefix <checks before 11af> \\
        --slices 11a+...+11af \\
        --counts "445 in 11a, ..., 14 in 11af"

which appends to checks.json/checks.md append-only after
the prefix and regenerates MANIFEST.json/MANIFEST.sha256.
Then wire run_11af.py into checks/run_checks.py (dispatch
list, total assert, summary line), append the coverage,
contract README, parcel README and DECISIONS sealed
entries with the assigned range, and rerun the parcel
verifier. Cases are computed by models_11af.py
independently of the candidate.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

from models_11x import signal
from models_11af import (
    EncoderState, PIN, analyze_frame_st,
)

ROOT = Path(__file__).resolve().parents[4]
CONTRACT = ROOT / "contract" / "sealed" / "parcel11"
CASES = []


def add(kind, desc, **kw):
    CASES.append({"kind": kind, "desc": desc, **kw})


def frame_case(kind, desc, scales):
    es = EncoderState()
    outs = []
    for scale in scales:
        pcm = [x * scale for x in signal(960)]
        outs.append(analyze_frame_st(es, pcm))
    last = outs[-1]
    add(kind, desc, scales=scales, toc=last["toc"],
        coded=last["coded_as_active_voice"],
        stage1=[ip["lsf"]["stage1"]
                for ip in last["internal"]],
        grid=[ip["lsf"]["grid"]
              for ip in last["internal"]],
        extra=[ip["lsf"]["extra"]
               for ip in last["internal"]],
        total=[ip["pulses"]["total"]
               for ip in last["internal"]],
        subfr=[ip["pulses"]["subfr"]
               for ip in last["internal"]],
        gains=[ip["gains"] for ip in last["internal"]],
        pitch_gain=[ip["pitch"]["gain_idx"]
                    for ip in last["internal"]],
        pitch_filt=[ip["pitch"]["filt_idx"]
                    for ip in last["internal"]],
        laginds=[ip["pitch"]["laginds"]
                 for ip in last["internal"]])


def build_cases() -> None:
    CASES.clear()
    frame_case("frame", "mlow analysis frame", [1.0])
    frame_case("frame_quiet",
               "mlow analysis frame quiet", [0.01])
    frame_case("frame_loud",
               "mlow analysis frame loud", [10.0])
    frame_case("frame_silent",
               "mlow analysis frame silent", [0.0])
    frame_case("frame_tiny",
               "mlow analysis frame tiny", [0.0001])
    frame_case("frame_second",
               "mlow analysis frame second",
               [1.0, 1.0])
    frame_case("frame_then_silent",
               "mlow analysis frame then silent",
               [1.0, 0.0])
    frame_case("frame_silent_then",
               "mlow analysis silent then frame",
               [0.0, 1.0])
    frame_case("frame_third",
               "mlow analysis frame third",
               [1.0, 1.0, 1.0])
    frame_case("frame_decay",
               "mlow analysis frame decay",
               [1.0, 0.1, 0.01])
    frame_case("frame_grow",
               "mlow analysis frame grow",
               [0.01, 0.1, 1.0])
    frame_case("frame_mid",
               "mlow analysis frame mid", [0.5])
    frame_case("frame_neg",
               "mlow analysis frame negative", [-1.0])
    frame_case("frame_alt",
               "mlow analysis frame alternating",
               [1.0, -1.0])


def fixture_doc(prefix: int | None) -> dict:
    build_cases()
    cases = []
    for n, case in enumerate(CASES, 1):
        case = dict(case)
        case["n"] = n
        case["id"] = f"P11-{prefix + n:04d}" if prefix \
            else f"P11-11af-{n:02d}"
        cases.append(case)
    return {"contract": "parcel11", "slice": "11af",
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
    (CONTRACT / "fixtures" / "voip11af.json").write_text(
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
    if "## Slice 11af" in lines:
        lines = lines[:lines.index("## Slice 11af")]
    while lines and lines[-1] == "":
        lines.pop()
    lines[0] = f"# Parcel 11 slices {slices} sealed checks"
    lines[2] = f"{len(checks)} checks ({counts})."
    lines += ["", "## Slice 11af", "",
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
                    help="checks sealed before 11af")
    ap.add_argument("--slices", default=None,
                    help="slice list, e.g. 11a+...+11af")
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
    (CONTRACT / "fixtures" / "voip11af.json").write_text(
        json.dumps(doc, indent=1, sort_keys=True) + "\n")
    print(f"fixture only: {len(doc['cases'])} cases, "
          f"ids {doc['cases'][0]['id']}.."
          f"{doc['cases'][-1]['id']}; checks.json, "
          f"MANIFEST and run_checks untouched")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
