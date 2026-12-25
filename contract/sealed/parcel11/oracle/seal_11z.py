#!/usr/bin/env python3
"""Seal-prep for parcel 11 slice 11z: MLow CELP
gain quantization (smpl_celp.rs tiers 5 and 7).

Numbering is assigned at integration, after the 11x seal,
so by default this only writes the fixture with
provisional ids (P11-11z-NN) and touches nothing else.
Integration, once the prefix is known:

    python3 seal_11z.py --apply --prefix <checks before 11z> \\
        --slices 11a+...+11z \\
        --counts "445 in 11a, ..., 14 in 11z"

which appends to checks.json/checks.md append-only after
the prefix and regenerates MANIFEST.json/MANIFEST.sha256.
Then wire run_11z.py into checks/run_checks.py (dispatch
list, total assert, summary line), append the coverage,
contract README, parcel README and DECISIONS sealed
entries with the assigned range, and rerun the parcel
verifier. Cases are computed by models_11z.py
independently of the candidate.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

from models_11w import tables_build
from models_11x import signal
from models_11z import (
    PIN, Encoder, acbg_default, basis_fixture,
    calc_acb_gain, calc_gains_v, distribute_fcb_surv,
    fcb_synthesize, quant_gain_uv, wnrg2, wnrg3,
)

ROOT = Path(__file__).resolve().parents[4]
CONTRACT = ROOT / "contract" / "sealed" / "parcel11"
CASES = []


def add(kind, desc, **kw):
    CASES.append({"kind": kind, "desc": desc, **kw})


TBL = tables_build()
SPOTS = (0, 1, 2, 39, 79)


def acb_case(kind, desc, low, perc, sub, prev_acb,
             werr, scale):
    enc = Encoder(low, perc, sub, [-1, prev_acb],
                  [-1, -1])
    acbg = acbg_default(sub)
    acbg["werr_in"] = werr
    d_lpc = [x * scale for x in signal(sub)]
    out = calc_acb_gain(enc, TBL, perc,
                        basis_fixture(sub), d_lpc, acbg)
    spots = [s for s in SPOTS if s < sub]
    add(kind, desc, low=low, perc=perc, sub=sub,
        prev_acb=prev_acb, werr=werr, scale=scale,
        idx=out["idx"], phi_acb=out["acbg"]["phi_acb"],
        d_acb_lpc=out["acbg"]["d_acb_lpc"], spots=spots,
        d_ltp=[out["d_ltp"][s] for s in spots],
        basis_phi=[out["acbg"]["acb_basis_phi"][s]
                   for s in spots])


def gains_case(kind, desc, low, prev_acb, prev_fcb,
               rate, gfs, fcb_wnrg):
    enc = Encoder(low, 32, 80, [-1, prev_acb],
                  [-1, prev_fcb])
    if rate == 0:
        enc.prev_acb_idx = [prev_acb, -1]
        enc.prev_fcb_idx = [prev_fcb, -1]
    acbg = acbg_default(80)
    acbg["werr_in"] = 1.0
    acb = calc_acb_gain(enc, TBL, 32, basis_fixture(80),
                        signal(80), acbg)
    exc = fcb_synthesize(80, [1, -34, 31], 3)
    out = calc_gains_v(enc, TBL, fcb_wnrg, gfs, exc,
                       signal(80), acb["acbg"], rate,
                       [-1, -1], [-1, -1])
    add(kind, desc, low=low, prev_acb=prev_acb,
        prev_fcb=prev_fcb, rate=rate, gfs=gfs,
        fcb_wnrg=fcb_wnrg, fcbgain=out["fcbgain"],
        acb_idx=out["acb_idx"], fcb_idx=out["fcb_idx"])


def build_cases() -> None:
    CASES.clear()
    add("wnrg_forms", "mlow celp wnrg2 wnrg3 forms",
        w2=[wnrg2([1.0, 2.0, 3.0, 4.0], [0.5, -1.0]),
            wnrg2(signal(4), signal(2))],
        w3=[wnrg3([1.0, 0.0, 0.0, 0.0, 2.0, 0.0,
                   0.0, 0.0, 3.0], [1.0, 2.0, 3.0]),
            wnrg3(signal(9), [0.25, -0.5, 0.75])])
    gains = [0.0, 1e-9, 0.001, 0.01, 0.1, 0.5, 1.0, 10.0]
    add("quant_uv", "mlow celp unvoiced gain quant",
        gains=gains,
        idx=[quant_gain_uv(g) for g in gains])
    exc = fcb_synthesize(80, [1, -34, 31, 1, -1], 5)
    add("fcb_synth", "mlow celp fcb synthesize",
        spots=[0, 1, 30, 33, 79],
        vals=[exc[s] for s in (0, 1, 30, 33, 79)])
    acb_case("acb_hr", "mlow celp calc acb gain hr",
             False, 32, 80, -1, 1.0, 1.0)
    acb_case("acb_lr", "mlow celp calc acb gain lr",
             True, 32, 80, -1, 1.0, 1.0)
    acb_case("acb_prev", "mlow celp calc acb gain prev",
             False, 32, 80, 15, 100.0, 0.01)
    acb_case("acb_sub40", "mlow celp calc acb gain sub40",
             False, 10, 40, -1, 1.0, 1.0)
    gains_case("gains_hr", "mlow celp calc gains v hr",
               False, -1, -1, 1, 0.01, 1.5)
    gains_case("gains_lr", "mlow celp calc gains v lr",
               True, -1, -1, 1, 0.01, 1.5)
    gains_case("gains_delta",
               "mlow celp calc gains v delta prev",
               False, 5, 20, 1, 0.01, 1.5)
    gains_case("gains_small",
               "mlow celp calc gains v small gain",
               False, -1, 0, 1, 1e-5, 1.5)
    gains_case("gains_fec",
               "mlow celp calc gains v fec large gain",
               False, -1, -1, 0, 0.5, 2.5)
    dist = [(12, 32), (4, 16), (40, 64), (2, 8)]
    add("distribute", "mlow celp distribute fcb surv",
        dist=[[m, t] for m, t in dist],
        outs=[distribute_fcb_surv([0] * 48, m, t)
              for m, t in dist])
    dist2 = [(1, 32), (0, 32), (12, 4), (4, 100)]
    add("distribute_edge",
        "mlow celp distribute fcb surv edges",
        dist=[[m, t] for m, t in dist2],
        outs=[distribute_fcb_surv([9] * 48, m, t)
              for m, t in dist2])


def fixture_doc(prefix: int | None) -> dict:
    build_cases()
    cases = []
    for n, case in enumerate(CASES, 1):
        case = dict(case)
        case["n"] = n
        case["id"] = f"P11-{prefix + n:04d}" if prefix \
            else f"P11-11z-{n:02d}"
        cases.append(case)
    return {"contract": "parcel11", "slice": "11z",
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
    (CONTRACT / "fixtures" / "voip11z.json").write_text(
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
    if "## Slice 11z" in lines:
        lines = lines[:lines.index("## Slice 11z")]
    while lines and lines[-1] == "":
        lines.pop()
    lines[0] = f"# Parcel 11 slices {slices} sealed checks"
    lines[2] = f"{len(checks)} checks ({counts})."
    lines += ["", "## Slice 11z", "",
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
                    help="checks sealed before 11z")
    ap.add_argument("--slices", default=None,
                    help="slice list, e.g. 11a+...+11z")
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
    (CONTRACT / "fixtures" / "voip11z.json").write_text(
        json.dumps(doc, indent=1, sort_keys=True) + "\n")
    print(f"fixture only: {len(doc['cases'])} cases, "
          f"ids {doc['cases'][0]['id']}.."
          f"{doc['cases'][-1]['id']}; checks.json, "
          f"MANIFEST and run_checks untouched")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
