#!/usr/bin/env python3
"""Seal-prep for parcel 11 slice 11ac: MLow CELP
analysis shapes and leaf helpers (analysis.rs tier 1).

Numbering is assigned at integration, after the 11x seal,
so by default this only writes the fixture with
provisional ids (P11-11ac-NN) and touches nothing else.
Integration, once the prefix is known:

    python3 seal_11ac.py --apply --prefix <checks before 11ac> \\
        --slices 11a+...+11ac \\
        --counts "445 in 11a, ..., 14 in 11ac"

which appends to checks.json/checks.md append-only after
the prefix and regenerates MANIFEST.json/MANIFEST.sha256.
Then wire run_11ac.py into checks/run_checks.py (dispatch
list, total assert, summary line), append the coverage,
contract README, parcel README and DECISIONS sealed
entries with the assigned range, and rerun the parcel
verifier. Cases are computed by models_11ac.py
independently of the candidate.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

from models_11ab import lsf_fixture
from models_11x import signal
from models_11ac import (
    EMPH_UV, EMPH_V, INTF_LEN, PIN, analysis_residual_subfr,
    autocorr, build_pulse_params, cc_fixture, corrs_fixture,
    lsf_interpol_search, perc_corrs_to_wght, pulse_fixture,
    rate_control_gains, silent_internal,
)

ROOT = Path(__file__).resolve().parents[4]
CONTRACT = ROOT / "contract" / "sealed" / "parcel11"
CASES = []


def add(kind, desc, **kw):
    CASES.append({"kind": kind, "desc": desc, **kw})


def pulse_case(kind, desc, pulse):
    pp = build_pulse_params(pulse)
    add(kind, desc, total=pp["total"], subfr=pp["subfr"],
        mag_runs=pp["mag_runs"],
        syms=[s["sym"] for s in pp["sign_syms"]],
        nbits=[s["nbits"] for s in pp["sign_syms"]])


def build_cases() -> None:
    CASES.clear()
    pulse_case("pulse", "mlow analysis pulse params",
               pulse_fixture())
    pulse_case("pulse_empty",
               "mlow analysis pulse params empty",
               [0] * INTF_LEN)
    dense = [0] * INTF_LEN
    for i in range(20):
        dense[i] = 1 if i % 2 == 0 else -1
    pulse_case("pulse_dense",
               "mlow analysis pulse sign batches", dense)
    big = [0] * INTF_LEN
    big[100] = -9
    pulse_case("pulse_big",
               "mlow analysis pulse magnitude runs", big)
    add("autocorr", "mlow analysis autocorr",
        r=autocorr(signal(80), 16))
    cc = cc_fixture()
    for kind, desc, target in (
            ("rate_zero", "mlow analysis rate gains zero",
             0.0),
            ("rate_small", "mlow analysis rate gains small",
             0.01),
            ("rate_one", "mlow analysis rate gains one",
             1.0)):
        gm, gd, gq = rate_control_gains(cc, target)
        add(kind, desc, target=target, gm=gm, gd=gd, gq=gq)
    for kind, desc, lens in (
            ("silent", "mlow analysis silent internal",
             [8] * 16),
            ("silent_varied",
             "mlow analysis silent varied lens",
             [2 * (i + 1) for i in range(16)])):
        cand = silent_internal(lens, cc)
        add(kind, desc, lens=lens, qsym=cand["qsym"],
            gm=cand["ip"]["gains"]["gain_main"],
            gd=cand["ip"]["gains"]["gain_delta"],
            nrg=cand["ip"]["gains"]["nrg_res"])
    predcoef = [1.0] + [(-0.5) ** (i + 1) / (i + 1)
                        for i in range(16)]
    add("residual", "mlow analysis residual subfr",
        res=analysis_residual_subfr(
            predcoef, signal(336), 2))
    pc, res, idx = lsf_interpol_search(
        lsf_fixture(), [], signal(336), True)
    pc2, res2, idx2 = lsf_interpol_search(
        lsf_fixture(), [x * 0.9 for x in lsf_fixture()],
        signal(336), False)
    add("interpol_search",
        "mlow analysis lsf interpol search",
        idx=idx, res=res[:8], pc0=pc[0][:4],
        idx2=idx2, res2=res2[:8], pc02=pc2[0][:4])
    wght = perc_corrs_to_wght(
        corrs_fixture(), EMPH_UV, 32)
    wght_v = perc_corrs_to_wght(
        corrs_fixture(), EMPH_V, 10)
    add("perc_wght", "mlow analysis perc corrs wght",
        uv=[wght[0][i] for i in (0, 1, 2, 31)],
        v=[wght_v[3][i] for i in (0, 1, 9, 10, 31)])
    add("shapes", "mlow analysis shapes constants",
        order=16, intf=320, subfr=80, count=4)


def fixture_doc(prefix: int | None) -> dict:
    build_cases()
    cases = []
    for n, case in enumerate(CASES, 1):
        case = dict(case)
        case["n"] = n
        case["id"] = f"P11-{prefix + n:04d}" if prefix \
            else f"P11-11ac-{n:02d}"
        cases.append(case)
    return {"contract": "parcel11", "slice": "11ac",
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
    (CONTRACT / "fixtures" / "voip11ac.json").write_text(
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
    if "## Slice 11ac" in lines:
        lines = lines[:lines.index("## Slice 11ac")]
    while lines and lines[-1] == "":
        lines.pop()
    lines[0] = f"# Parcel 11 slices {slices} sealed checks"
    lines[2] = f"{len(checks)} checks ({counts})."
    lines += ["", "## Slice 11ac", "",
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
                    help="checks sealed before 11ac")
    ap.add_argument("--slices", default=None,
                    help="slice list, e.g. 11a+...+11ac")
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
    (CONTRACT / "fixtures" / "voip11ac.json").write_text(
        json.dumps(doc, indent=1, sort_keys=True) + "\n")
    print(f"fixture only: {len(doc['cases'])} cases, "
          f"ids {doc['cases'][0]['id']}.."
          f"{doc['cases'][-1]['id']}; checks.json, "
          f"MANIFEST and run_checks untouched")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
