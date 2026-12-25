#!/usr/bin/env python3
"""Seal-prep for parcel 11 slice 11ab: MLow CELP
LPC analysis front end (smpl_lpc.rs remainder).

Numbering is assigned at integration, after the 11x seal,
so by default this only writes the fixture with
provisional ids (P11-11ab-NN) and touches nothing else.
Integration, once the prefix is known:

    python3 seal_11ab.py --apply --prefix <checks before 11ab> \\
        --slices 11a+...+11ab \\
        --counts "445 in 11a, ..., 14 in 11ab"

which appends to checks.json/checks.md append-only after
the prefix and regenerates MANIFEST.json/MANIFEST.sha256.
Then wire run_11ab.py into checks/run_checks.py (dispatch
list, total assert, summary line), append the coverage,
contract README, parcel README and DECISIONS sealed
entries with the assigned range, and rerun the parcel
verifier. Cases are computed by models_11ab.py
independently of the candidate.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

from models_11v import fft_scratch_new
from models_11x import signal
from models_11ab import (
    PIN, a2nlsf_16, brute_dct, buf_fixture,
    build_dct_tables, bwe_expand, gen_cos_row,
    gen_cos_win, gen_sin_win, lpc_analyze_with_f2,
    lpc_interpol, lpc_interpol_idx, lpc_is_stable,
    lpc_stabilize, lsf_fixture, window_lpc20,
)

ROOT = Path(__file__).resolve().parents[4]
CONTRACT = ROOT / "contract" / "sealed" / "parcel11"
CASES = []


def add(kind, desc, **kw):
    CASES.append({"kind": kind, "desc": desc, **kw})


SPOTS = (0, 1, 2, 100, 263, 264, 383, 384, 415, 447)


def analyze_case(kind, desc, long_win, scale):
    buf = [x * scale for x in buf_fixture()]
    windowed = window_lpc20(buf, long_win)
    a, f2 = lpc_analyze_with_f2(
        windowed, fft_scratch_new(512))
    add(kind, desc, long=long_win, scale=scale, a=a,
        f2=[f2[s] for s in (0, 1, 2, 64, 128, 255, 256)],
        nlsf=a2nlsf_16(a))


def build_cases() -> None:
    CASES.clear()
    for kind, desc, long_win in (
            ("window_long", "mlow lpc window long", True),
            ("window_short", "mlow lpc window short",
             False)):
        out = window_lpc20(buf_fixture(), long_win)
        add(kind, desc, long=long_win, spots=list(SPOTS),
            vals=[out[s] for s in SPOTS])
    add("gen_windows", "mlow lpc gen sin cos windows",
        sin=[gen_sin_win(264)[s] for s in (0, 100, 263)],
        cos=[gen_cos_win(64)[s] for s in (0, 32, 63)],
        cos_short=[gen_cos_win(32)[s] for s in (0, 31)])
    t = build_dct_tables()
    add("dct_tables", "mlow lpc dct cos tables",
        row=[gen_cos_row(0.01, 0.5)[s]
             for s in (0, 1, 64, 127)],
        cdif=[t["cdif"][j][k] for j, k in
              ((0, 0), (0, 127), (7, 64))],
        csumdiff=[t["csumdiff"][j][k] for j, k in
                  ((0, 1), (3, 127))],
        csumsum=[t["csumsum"][j][k] for j, k in
                 ((0, 1), (3, 127))])
    f2 = [abs(x) for x in signal(257)]
    add("brute_dct", "mlow lpc brute dct",
        r=brute_dct(t, f2, 16))
    add("bwe", "mlow lpc bwe expand",
        a=bwe_expand([1.0] + signal(16), 16, 0.9985),
        a2=bwe_expand([1.0] + signal(16), 16, 0.5))
    analyze_case("analyze_long", "mlow lpc analyze long",
                 True, 1.0)
    analyze_case("analyze_short",
                 "mlow lpc analyze short quiet",
                 False, 0.01)
    analyze_case("analyze_loud", "mlow lpc analyze loud",
                 True, 100.0)
    add("a2nlsf_flat", "mlow lpc a2nlsf flat",
        nlsf=a2nlsf_16([1.0] + [0.0] * 16))
    add("a2nlsf_pred", "mlow lpc a2nlsf predcoef",
        nlsf=a2nlsf_16(
            [1.0] + [(-0.5) ** (i + 1) / (i + 1)
                     for i in range(16)]))
    pc, ilsf = lpc_interpol(lsf_fixture(), [])
    add("interpol0", "mlow lpc interpol idx0 reset",
        pc0=pc[0], pc3=pc[3], ilsf=ilsf)
    prev = [x * 0.9 for x in lsf_fixture()]
    pc, ilsf = lpc_interpol_idx(lsf_fixture(), prev, 1)
    add("interpol1", "mlow lpc interpol idx1 prev",
        pc0=pc[0], pc1=pc[1], ilsf=ilsf)
    unstable = [1.0] + [0.0] * 15 + [2.0]
    stable = lpc_stabilize(unstable)
    passthrough = [1.0] + [0.0] * 16
    add("stabilize", "mlow lpc stabilize",
        stable=stable,
        is_stable=lpc_is_stable(stable),
        passthrough=lpc_stabilize(passthrough))


def fixture_doc(prefix: int | None) -> dict:
    build_cases()
    cases = []
    for n, case in enumerate(CASES, 1):
        case = dict(case)
        case["n"] = n
        case["id"] = f"P11-{prefix + n:04d}" if prefix \
            else f"P11-11ab-{n:02d}"
        cases.append(case)
    return {"contract": "parcel11", "slice": "11ab",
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
    (CONTRACT / "fixtures" / "voip11ab.json").write_text(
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
    if "## Slice 11ab" in lines:
        lines = lines[:lines.index("## Slice 11ab")]
    while lines and lines[-1] == "":
        lines.pop()
    lines[0] = f"# Parcel 11 slices {slices} sealed checks"
    lines[2] = f"{len(checks)} checks ({counts})."
    lines += ["", "## Slice 11ab", "",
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
                    help="checks sealed before 11ab")
    ap.add_argument("--slices", default=None,
                    help="slice list, e.g. 11a+...+11ab")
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
    (CONTRACT / "fixtures" / "voip11ab.json").write_text(
        json.dumps(doc, indent=1, sort_keys=True) + "\n")
    print(f"fixture only: {len(doc['cases'])} cases, "
          f"ids {doc['cases'][0]['id']}.."
          f"{doc['cases'][-1]['id']}; checks.json, "
          f"MANIFEST and run_checks untouched")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
