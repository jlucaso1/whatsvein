#!/usr/bin/env python3
"""Seal-prep for parcel 11 slice 11ad: MLow CELP
analysis frame context (analysis.rs tier 2).

Numbering is assigned at integration, after the 11x seal,
so by default this only writes the fixture with
provisional ids (P11-11ad-NN) and touches nothing else.
Integration, once the prefix is known:

    python3 seal_11ad.py --apply --prefix <checks before 11ad> \\
        --slices 11a+...+11ad \\
        --counts "445 in 11a, ..., 14 in 11ad"

which appends to checks.json/checks.md append-only after
the prefix and regenerates MANIFEST.json/MANIFEST.sha256.
Then wire run_11ad.py into checks/run_checks.py (dispatch
list, total assert, summary line), append the coverage,
contract README, parcel README and DECISIONS sealed
entries with the assigned range, and rerun the parcel
verifier. Cases are computed by models_11ad.py
independently of the candidate.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

from models_11ab import lsf_fixture
from models_11ac import EMPH_UV, EMPH_V, silent_internal
from models_11ac import cc_fixture
from models_11m import FrameSynth
from models_11x import signal
from models_11ad import (
    CelpFrameCtx, PIN, build_ltp_buf, commit_candidate,
    compute_perc_corrs, front_end_quantize, hp_fixture,
    pitch_tables_fixture, predcoef_fixture,
    replay_pitch_state, run_celp_subframes,
    voiced_decision_for_lag,
)

ROOT = Path(__file__).resolve().parents[4]
CONTRACT = ROOT / "contract" / "sealed" / "parcel11"
CASES = []


def add(kind, desc, **kw):
    CASES.append({"kind": kind, "desc": desc, **kw})


SPOTS = (0, 1, 2, 32)


def corrs_case(kind, desc, intf):
    cs = CelpFrameCtx(hp_fixture(), intf=intf)
    corrs = compute_perc_corrs(cs)
    add(kind, desc, intf=intf,
        rows=[[corrs[sf][s] for s in SPOTS]
              for sf in range(4)])


def ltp_case(kind, desc, intf, hist):
    cs = CelpFrameCtx(hp_fixture(), intf=intf)
    if hist:
        cs.hp_pitch_hist = signal(320)
    corrs = compute_perc_corrs(cs)
    build_ltp_buf(cs, corrs)
    add(kind, desc, intf=intf, hist=hist,
        spots=[cs.ltp_buf[s] for s in
               (0, 100, 332, 364, 500, 651, 658)])


def celp_case(kind, desc, voiced, lags, scale):
    cs = CelpFrameCtx(hp_fixture())
    corrs = compute_perc_corrs(cs)
    res = [x * scale for x in signal(320)]
    outs = run_celp_subframes(
        cs, [predcoef_fixture()] * 4, res, lags, corrs,
        EMPH_V if voiced else EMPH_UV, voiced)
    add(kind, desc, voiced=voiced, lags=lags, scale=scale,
        n_pulses=[o["n_pulses"] for o in outs],
        acb=[o["acb_idx"] for o in outs],
        gain=[o["gain_idx"] for o in outs],
        pulse_sum=[sum(o["pulses"]) for o in outs],
        exc=[outs[sf]["exc_lpc"][s] for sf, s in
             ((0, 0), (0, 40), (3, 79))])


def build_cases() -> None:
    CASES.clear()
    corrs_case("perc_corrs", "mlow analysis perc corrs", 0)
    corrs_case("perc_corrs_last",
               "mlow analysis perc corrs last", 2)
    ltp_case("ltp_buf", "mlow analysis ltp buf", 0, False)
    ltp_case("ltp_buf_hist",
             "mlow analysis ltp buf hist", 1, True)
    celp_case("run_celp_uv",
              "mlow analysis run celp unvoiced", 0,
              [[0.0, 0.0]] * 4, 1.0)
    celp_case("run_celp_v",
              "mlow analysis run celp voiced", 1,
              [[40.0, 41.0]] * 4, 1.0)
    celp_case("run_celp_quiet",
              "mlow analysis run celp quiet", 0,
              [[0.0, 0.0]] * 4, 0.0)
    cs = CelpFrameCtx(hp_fixture())
    dec = voiced_decision_for_lag(
        0, [10, 20, 30, 40, 50, 60, 70, 80], cs)
    add("voiced_decision",
        "mlow analysis voiced decision",
        lags8=dec["lags8"],
        mean=dec["pitch"]["lag_subfr"][0],
        block=cs.block_lags)
    dec2 = voiced_decision_for_lag(
        0, [600] * 8, CelpFrameCtx(hp_fixture()))
    add("voiced_clamp", "mlow analysis voiced clamp",
        lags8=dec2["lags8"],
        mean=dec2["pitch"]["lag_subfr"][0])
    st = {"prev_gain_idx": -1, "prev_filt_idx": -1,
          "prev_lagblk": -1, "prev_lagidx": -1}
    pp = {"gain_idx": [1, 2, 3, 4],
          "filt_idx": [5, 6, 7, 8], "blockseg_idx": 0,
          "laginds": [0, 1, 2, 3, 4, 5, 6, 7]}
    replay_pitch_state(st, 4, [1, 0, 2, 0], pp,
                       pitch_tables_fixture())
    add("replay", "mlow analysis replay pitch state",
        st=st)
    fe = {"a": predcoef_fixture(), "nlsf": lsf_fixture(),
          "prev_lsfq": [], "prev_voiced": False,
          "intf": 0}
    grid, stage2, committed, predcoef = \
        front_end_quantize(fe, 0, lsf_fixture())
    add("quantize_uv", "mlow analysis quantize uv",
        grid=grid, stage2=stage2, committed=committed,
        predcoef=predcoef[:4])
    fe2 = {"a": predcoef_fixture(),
           "nlsf": lsf_fixture(),
           "prev_lsfq": [x * 0.95
                         for x in lsf_fixture()],
           "prev_voiced": True, "intf": 1}
    grid, stage2, committed, predcoef = \
        front_end_quantize(fe2, 1, lsf_fixture())
    add("quantize_cond", "mlow analysis quantize cond",
        grid=grid, stage2=stage2, committed=committed,
        predcoef=predcoef[:4])
    cand = silent_internal([8] * 16, cc_fixture())
    nlsf = commit_candidate(FrameSynth(), cand,
                            lsf_fixture())
    add("commit_silent", "mlow analysis commit silent",
        nlsf=nlsf)
    pulse = [0] * 320
    pulse[0] = 1
    pulse[100] = -1
    cand2 = {"silent": False, "grid": 3,
             "qsym": [4] * 16, "pulse_vec": pulse,
             "gain_q": [0, 0, 0, 0],
             "pitch": {"voiced": True,
                       "lag_subfr": [40.0] * 4,
                       "norm_gain": 1.0}}
    st2 = FrameSynth()
    nlsf2 = commit_candidate(st2, cand2, lsf_fixture())
    add("commit_voiced", "mlow analysis commit voiced",
        nlsf=nlsf2, gst=[st2.gst0, st2.gst1])


def fixture_doc(prefix: int | None) -> dict:
    build_cases()
    cases = []
    for n, case in enumerate(CASES, 1):
        case = dict(case)
        case["n"] = n
        case["id"] = f"P11-{prefix + n:04d}" if prefix \
            else f"P11-11ad-{n:02d}"
        cases.append(case)
    return {"contract": "parcel11", "slice": "11ad",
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
    (CONTRACT / "fixtures" / "voip11ad.json").write_text(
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
    if "## Slice 11ad" in lines:
        lines = lines[:lines.index("## Slice 11ad")]
    while lines and lines[-1] == "":
        lines.pop()
    lines[0] = f"# Parcel 11 slices {slices} sealed checks"
    lines[2] = f"{len(checks)} checks ({counts})."
    lines += ["", "## Slice 11ad", "",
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
                    help="checks sealed before 11ad")
    ap.add_argument("--slices", default=None,
                    help="slice list, e.g. 11a+...+11ad")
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
    (CONTRACT / "fixtures" / "voip11ad.json").write_text(
        json.dumps(doc, indent=1, sort_keys=True) + "\n")
    print(f"fixture only: {len(doc['cases'])} cases, "
          f"ids {doc['cases'][0]['id']}.."
          f"{doc['cases'][-1]['id']}; checks.json, "
          f"MANIFEST and run_checks untouched")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
