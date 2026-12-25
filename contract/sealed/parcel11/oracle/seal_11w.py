#!/usr/bin/env python3
"""Seal-prep for parcel 11 slice 11w: MLow CELP tables
and leaf helpers (tiers 0-2 of smpl_celp.rs).

Numbering is assigned at integration, after the 11v seal,
so by default this only writes the fixture with
provisional ids (P11-11w-NN) and touches nothing else.
Integration, once the prefix is known:

    python3 seal_11w.py --apply --prefix <checks before 11w> \\
        --slices 11a+...+11w \\
        --counts "445 in 11a, ..., 14 in 11w"

which appends to checks.json/checks.md append-only after
the prefix and regenerates MANIFEST.json/MANIFEST.sha256.
Then wire run_11w.py into checks/run_checks.py (dispatch
list, total assert, summary line), append the coverage,
contract README, parcel README and DECISIONS sealed
entries with the assigned range, and rerun the parcel
verifier. Cases are computed by models_11w.py
independently of the candidate.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

from models_11w import (
    PIN, SMPL_ACBGAINS_DCMF_HR, SMPL_ACBGAINS_DCMF_LR,
    SMPL_CB_ACBGAINS_HR_Q14, SMPL_CB_ACBGAINS_LR_Q14,
    SMPL_FCBG_V_DCMF, SMPL_FCBG_V_DELTA_DCMF,
    SMPL_INTERPOL_KERNEL, add_scale_vec,
    add_scale_vec_inplace, add_vec_inplace, celp_q,
    cmf_to_bits, dcmf_to_cmf, dot_prod, filt_ar16, filt_ma,
    filt_ma9, get_maxi, get_maxi_k, mul_vec_inplace,
    mult_symtoepl2, nrg, reverse, scale_vec,
    scale_vec_inplace, signal, sub_vec, sub_vec_inplace,
    tables_build,
)

ROOT = Path(__file__).resolve().parents[4]
CONTRACT = ROOT / "contract" / "sealed" / "parcel11"
CASES = []


def add(kind, desc, **kw):
    CASES.append({"kind": kind, "desc": desc, **kw})


def spots(values, indices):
    return [values[i] for i in indices]


def build_cases() -> None:
    CASES.clear()
    x = signal(128)
    y = signal(128)
    coef = [1.0] + [0.01 * i for i in range(1, 17)]
    coef_ma = [0.5] + [0.02 * i for i in range(1, 17)]
    coef9 = [0.05 * (i + 1) for i in range(10)]
    c = [0.9 ** i for i in range(64)]
    c[63] = 0.0
    t = tables_build()
    add("constants11w", "mlow celp constants")
    add("raw_tables", "mlow celp raw gain tables exact",
        lr_q14=SMPL_CB_ACBGAINS_LR_Q14,
        hr_q14=SMPL_CB_ACBGAINS_HR_Q14,
        dcmf_lr_spots=spots(SMPL_ACBGAINS_DCMF_LR,
                            (0, 17, 100, 271)),
        dcmf_hr_spots=spots(SMPL_ACBGAINS_DCMF_HR,
                            (0, 17, 100, 271)),
        fcbg_v=SMPL_FCBG_V_DCMF,
        fcbg_delta_spots=spots(SMPL_FCBG_V_DELTA_DCMF,
                               (0, 33, 66)),
        kernel=SMPL_INTERPOL_KERNEL)
    add("leaf_vec", "mlow celp leaf vector ops",
        sub_in=spots(sub_vec_inplace(y, x, 80), (0, 10, 79)),
        sub=spots(sub_vec(x, y, 80), (0, 10, 79)),
        add_in=spots(add_vec_inplace(y, x, 80), (0, 10, 79)),
        scale_in=spots(scale_vec_inplace(x, 80, 2.5),
                       (0, 10, 79)),
        scale=spots(scale_vec(x, 80, -0.5), (0, 10, 79)),
        add_scale_in=spots(
            add_scale_vec_inplace(x, y, 80, 0.25),
            (0, 10, 79)),
        add_scale=spots(add_scale_vec(x, y, 80, 0.25),
                        (0, 10, 79)),
        mul_in=spots(mul_vec_inplace(x, y, 80), (0, 10, 79)))
    add("leaf_scalar", "mlow celp dot nrg reverse q",
        dot=dot_prod(x, 3, y, 5, 80),
        nrg=nrg(x, 80),
        rev_spots=spots(reverse(x, 80), (0, 1, 78, 79)),
        q_spots=spots(celp_q(x, [2.0] * 128, 80),
                      (0, 10, 79)))
    add("symtoepl2", "mlow celp symmetric toeplitz",
        spots=spots(mult_symtoepl2(c, 32, signal(160), 96),
                    (0, 1, 30, 31, 32, 63, 64, 95)))
    add("filt_ar16", "mlow celp ar16 filter",
        spots=spots(filt_ar16(x, 80, coef, 16, [0.0] * 128),
                    (16, 17, 40, 95)))
    add("filt_ma", "mlow celp ma filter both branches",
        monic=spots(filt_ma(x, 32, 32, coef, 17),
                    (0, 1, 31)),
        plain=spots(filt_ma(x, 32, 32, coef_ma, 17),
                    (0, 1, 31)))
    add("filt_ma9", "mlow celp ma9 filter",
        spots=spots(filt_ma9(x, 32, 32, coef9), (0, 1, 31)))
    add("dcmf_cmf", "mlow celp dcmf to cmf exact",
        fcbg_v=dcmf_to_cmf(SMPL_FCBG_V_DCMF),
        row_lr=dcmf_to_cmf(SMPL_ACBGAINS_DCMF_LR[:16]),
        row_hr=dcmf_to_cmf(SMPL_ACBGAINS_DCMF_HR[16:32]))
    add("cmf_bits", "mlow celp cmf to bits",
        bits=cmf_to_bits(dcmf_to_cmf(SMPL_FCBG_V_DCMF), 35))
    add("get_maxi", "mlow celp argmax ties",
        plain=get_maxi(x, 80),
        tie=get_maxi([1.0, 3.0, 3.0, 2.0], 4),
        empty=get_maxi([], 0),
        single=get_maxi([7.0], 1))
    nan = float("nan")
    add("get_maxi_k", "mlow celp top k ties nan exhaust",
        top4=get_maxi_k(x, 80, 4),
        ties=get_maxi_k([3.0, 3.0, 1.0, 3.0], 4, 3),
        exhaust=get_maxi_k([2.0, 5.0], 2, 4),
        nan_scan=get_maxi_k([nan, 1.0, 4.0], 3, 2),
        k1=get_maxi_k(x, 80, 1),
        k0=get_maxi_k(x, 80, 0))
    add("entropy_cmf", "mlow celp entropy cmfs exact",
        cmf_lr_spots=spots(t["acbgains_cmf_lr"],
                           (0, 16, 17, 100, 288)),
        cmf_hr_spots=spots(t["acbgains_cmf_hr"],
                           (0, 16, 17, 100, 288)),
        fcbg_v_cmf=t["fcbgains_v_cmf"],
        fcbg_delta_spots=spots(t["fcbgains_v_delta_cmf"],
                               (0, 33, 67)))
    add("entropy_gains", "mlow celp inv prob and gains",
        inv_lr_spots=spots(t["acbg_inv_prob_lr"],
                           (0, 15, 100, 271)),
        inv_hr_spots=spots(t["acbg_inv_prob_hr"],
                           (0, 15, 100, 271)),
        fcbg_v_spots=spots(t["fcbgains_v"], (0, 17, 33)),
        fcbg_uv_spots=spots(t["fcbgains_uv"], (0, 45, 90)),
        fcbg_inv_spots=spots(t["fcbg_v_inv_prob"],
                             (0, 17, 33)),
        delta_inv_spots=spots(t["fcbg_v_delta_inv_prob"],
                              (0, 33, 66)))


def fixture_doc(prefix: int | None) -> dict:
    build_cases()
    cases = []
    for n, case in enumerate(CASES, 1):
        case = dict(case)
        case["n"] = n
        case["id"] = f"P11-{prefix + n:04d}" if prefix \
            else f"P11-11w-{n:02d}"
        cases.append(case)
    return {"contract": "parcel11", "slice": "11w",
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
    (CONTRACT / "fixtures" / "voip11w.json").write_text(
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
    if "## Slice 11w" in lines:
        lines = lines[:lines.index("## Slice 11w")]
    while lines and lines[-1] == "":
        lines.pop()
    lines[0] = f"# Parcel 11 slices {slices} sealed checks"
    lines[2] = f"{len(checks)} checks ({counts})."
    lines += ["", "## Slice 11w", "",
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
                    help="checks sealed before 11w")
    ap.add_argument("--slices", default=None,
                    help="slice list, e.g. 11a+...+11w")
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
    (CONTRACT / "fixtures" / "voip11w.json").write_text(
        json.dumps(doc, indent=1, sort_keys=True) + "\n")
    print(f"fixture only: {len(doc['cases'])} cases, "
          f"ids {doc['cases'][0]['id']}.."
          f"{doc['cases'][-1]['id']}; checks.json, "
          f"MANIFEST and run_checks untouched")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
