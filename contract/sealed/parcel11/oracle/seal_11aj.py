#!/usr/bin/env python3
"""Seal-prep for parcel 11 slice 11aj: MLow synth
selection over the full LSF-seed synth build.

Numbering is assigned at integration, after the 11x seal,
so by default this only writes the fixture with
provisional ids (P11-11aj-NN) and touches nothing else.
Integration, once the prefix is known:

    python3 seal_11aj.py --apply --prefix <checks before 11aj> \\
        --slices 11a+...+11aj \\
        --counts "445 in 11a, ..., 14 in 11aj"

which appends to checks.json/checks.md append-only after
the prefix and regenerates MANIFEST.json/MANIFEST.sha256.
Then wire run_11aj.py into checks/run_checks.py (dispatch
list, total assert, summary line), append the coverage,
contract README, parcel README and DECISIONS sealed
entries with the assigned range, and rerun the parcel
verifier. Cases are computed by models_11aj.py
independently of the candidate.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

from models_11aj import PIN, full_fixture, reconstruct, select

ROOT = Path(__file__).resolve().parents[4]
CONTRACT = ROOT / "contract" / "sealed" / "parcel11"
CASES = []


def add(kind, desc, **kw):
    CASES.append({"kind": kind, "desc": desc, **kw})





def select_case(desc, stage1, config, grid):
    sel = select(full_fixture(), stage1, config, grid)
    add("select", desc, stage1=stage1, config=config,
        grid=grid,
        val00=sel["val"][0][0] if sel["val"] else None,
        val157=sel["val"][15][7] if sel["val"] else None,
        cent0=sel["centroid"][0] if sel["centroid"] else None,
        cent15=sel["centroid"][15]
        if sel["centroid"] else None,
        mat00=sel["matrix"][0][0] if sel["matrix"] else None,
        mat1515=sel["matrix"][15][15]
        if sel["matrix"] else None,
        spacing0=sel["min_spacing"][0]
        if sel["min_spacing"] else None,
        w0=sel["grid16_w_other"][0]
        if sel["grid16_w_other"] else None,
        alpha=sel["grid16_alpha"],
        gmat0=sel["grid16_matrix"][0]
        if sel["grid16_matrix"] else None,
        gmat255=sel["grid16_matrix"][255]
        if sel["grid16_matrix"] else None)


def reconstruct_case(desc, stage1, config, grid):
    stage2 = [k % 8 for k in range(16)]
    prev = [(k + 1) * 3.141592653589793 / 17.0
            for k in range(16)]
    out = reconstruct(full_fixture(), stage1, config,
                      grid, stage2, prev)
    add("reconstruct", desc, stage1=stage1, config=config,
        grid=grid, stage2=stage2, prev=prev, out=out)


def build_cases() -> None:
    add("constants11aj", "mlow synth selection constants")
    select_case("select uv cfg0 grid0", 0, 0, 0)
    select_case("select v cfg0 grid3", 1, 0, 3)
    select_case("select uv cfg1 grid15", 0, 1, 15)
    select_case("select v cfg1 grid16", 1, 1, 16)
    select_case("select uv cfg0 grid16", 0, 0, 16)
    select_case("select out of range", 2, 0, 0)
    reconstruct_case("reconstruct uv grid0", 0, 0, 0)
    reconstruct_case("reconstruct v grid3", 1, 0, 3)
    reconstruct_case("reconstruct uv cfg1 grid15", 0, 1, 15)
    reconstruct_case("reconstruct v grid16", 1, 0, 16)
    reconstruct_case("reconstruct uv cfg1 grid16", 0, 1, 16)
    add("wrap", "wrap selected replicates")
    select_case("select v cfg1 grid0", 1, 1, 0)


def fixture_doc(prefix: int | None) -> dict:
    build_cases()
    cases = []
    for n, case in enumerate(CASES, 1):
        case = dict(case)
        case["n"] = n
        case["id"] = f"P11-{prefix + n:04d}" if prefix \
            else f"P11-11aj-{n:02d}"
        cases.append(case)
    return {"contract": "parcel11", "slice": "11aj",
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
    (CONTRACT / "fixtures" / "voip11aj.json").write_text(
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
    if "## Slice 11aj" in lines:
        lines = lines[:lines.index("## Slice 11aj")]
    while lines and lines[-1] == "":
        lines.pop()
    lines[0] = f"# Parcel 11 slices {slices} sealed checks"
    lines[2] = f"{len(checks)} checks ({counts})."
    lines += ["", "## Slice 11aj", "",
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
                    help="checks sealed before 11aj")
    ap.add_argument("--slices", default=None,
                    help="slice list, e.g. 11a+...+11aj")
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
    (CONTRACT / "fixtures" / "voip11aj.json").write_text(
        json.dumps(doc, indent=1, sort_keys=True) + "\n")
    print(f"fixture only: {len(doc['cases'])} cases, "
          f"ids {doc['cases'][0]['id']}.."
          f"{doc['cases'][-1]['id']}; checks.json, "
          f"MANIFEST and run_checks untouched")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
