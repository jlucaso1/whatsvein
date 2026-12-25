#!/usr/bin/env python3
"""Seal-prep for parcel 11 slice 11v: MLow perceptual
model.

Numbering is assigned at integration, after the 11u seal,
so by default this only writes the fixture with
provisional ids (P11-11v-NN) and touches nothing else.
Integration, once the prefix is known:

    python3 seal_11v.py --apply --prefix <checks before 11v> \
        --slices 11a+...+11v \
        --counts "445 in 11a, ..., 14 in 11v"

which appends to checks.json/checks.md append-only after
the prefix and regenerates MANIFEST.json/MANIFEST.sha256.
Then wire run_11v.py into checks/run_checks.py (dispatch
list, total assert, summary line), append the coverage,
contract README, parcel README and DECISIONS sealed
entries with the assigned range, and rerun the parcel
verifier. Cases are computed by models_11v.py
independently of the candidate.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from models_11v import (
    CASES, PERC_EMPH_UV, PERC_EMPH_V, PERC_REG, PIN, ac2rc,
    add, add_scale_vec, base_twiddle, bitrate2pulses,
    bitrate2pulses_hr_fec, cfft, combine_twiddle,
    controller_control, controller_new, fft_arena_len,
    fft_scratch_new, fft_twiddles_new, filt_ma2,
    gen_cos_win, gen_sin_win, mul_vec, nrg, perc_ac2a,
    perc_ac2a_into, perc_model, perc_model_state_new,
    perc_windows_new, RATE_CONTROL_MODEL, rc2a, ref_scratch_new,
    rfft_backward, rfft_backward_ref_sc, rfft_forward,
    rfft_forward_ref_sc, scale_vec, sigmoid,
    smallest_factor, smth_filt, synthetic_corr,
    synthetic_signal, window_perc,
)

ROOT = Path(__file__).resolve().parents[4]
CONTRACT = ROOT / "contract" / "sealed" / "parcel11"


def spots(values, indices):
    return [values[i] for i in indices]


def enc(**kw):
    base = {
        "internal_sample_rate": 16000, "payload_size_ms": 20,
        "fec_bit_rate": 0, "main_bit_rate": 16000,
        "complexity": 5, "use_fec_rate_compensation": 0,
        "use_dtx": 0, "sub_frame_importance_factor": 1.0,
    }
    base.update(kw)
    return base


def controller_case(kind, desc, calls):
    state = controller_new()
    results = []
    for call in calls:
        mp, imp = controller_control(state, **call)
        results.append({"max_pulses": mp, "importance": imp})
    add(kind, desc, calls=calls, results=results,
        state_after=state)


def build_cases() -> None:
    CASES.clear()
    add("constants11v", "mlow perc constants")
    x = [1.0, -2.0, 3.5, 0.25, -0.75]
    win = [0.5, 0.25, 1.0, 2.0, -1.0]
    add("leaf_helpers", "perc leaf vec sigmoid ma2",
        nrg=nrg(x), mul=mul_vec(x, win, 5),
        scale=scale_vec(x, 5, -1.5),
        add_scale=add_scale_vec(x, win, 5, 0.75),
        sigmoid=[sigmoid(v) for v in
                 (-100.0, -2.0, 0.0, 1.5, 100.0)],
        ma2_monic=filt_ma2([1.0, 2.0, 3.0, 4.0], 4,
                           [1.0, -0.5, 0.25], [0.5, -0.25]),
        ma2_nonmonic=filt_ma2([1.0, 2.0, 3.0, 4.0], 4,
                              [0.5, 1.25, 0.5],
                              [0.25, 0.125]))
    corr = synthetic_corr(33)
    rc = ac2rc(corr, 16, PERC_REG)
    add("ac2rc_rc2a", "perc levinson rc and lpc",
        rc=rc, a=rc2a(rc, 16),
        rc_neg=ac2rc([1.0, 2.0, 0.5, 0.25], 3, PERC_REG),
        rc_pos=ac2rc([1.0, -2.0, 0.5, 0.25], 3, PERC_REG),
        rc_zero=ac2rc([0.0, 0.0, 0.0, 0.0], 3, PERC_REG),
        rc_reg0=ac2rc(corr, 8, 0.0))
    tw288 = fft_twiddles_new(288, -1.0)
    tw256 = fft_twiddles_new(256, 1.0)
    add("fft_plan", "perc fft factors arena twiddles",
        factors=[smallest_factor(n) for n in
                 (576, 288, 9, 7, 2, 1, 45)],
        arena=[fft_arena_len(n) for n in
               (576, 512, 288, 256, 7, 1)],
        combine=[list(combine_twiddle(*t)) for t in
                 [(288, 5, 1, -1.0), (288, 100, 2, 1.0),
                  (576, 17, 1, -1.0)]],
        base=[list(base_twiddle(*t)) for t in
              [(3, 1, 2, -1.0), (3, 2, 1, 1.0),
               (7, 3, 5, -1.0)]],
        levels288=[[lvl["n"], lvl["p"], lvl["m"]]
                   for lvl in tw288["levels"]],
        base_n288=tw288["base_n"],
        levels256=[[lvl["n"], lvl["p"], lvl["m"]]
                   for lvl in tw256["levels"]],
        base_n256=tw256["base_n"],
        wn_spots=[list(v) for v in spots(
            fft_scratch_new(576)["wn"], (0, 1, 100, 287))])
    sig576 = synthetic_signal(576, 80)
    f576 = rfft_forward(sig576)
    back576 = rfft_backward(f576)
    ref = ref_scratch_new(576)
    f_ref = rfft_forward_ref_sc(sig576, ref)
    back_ref = rfft_backward_ref_sc(f_ref, ref)
    add("rfft_576", "perc rfft 576 fwd bwd reference",
        f_spots=spots(f576, (0, 1, 2, 3, 100, 287, 574, 575)),
        back_spots=spots(back576, (0, 1, 100, 300, 575)),
        f_ref_spots=spots(f_ref, (0, 1, 2, 100, 574)),
        back_ref_spots=spots(back_ref, (0, 100, 575)))
    sig512 = synthetic_signal(512, 53)
    f512 = rfft_forward(sig512)
    add("rfft_512_small", "perc rfft 512 and small lengths",
        f_spots=spots(f512, (0, 1, 2, 200, 510, 511)),
        back_spots=spots(rfft_backward(f512), (0, 77, 511)),
        f2=rfft_forward([1.0, -0.5]),
        back2=rfft_backward([0.5, 1.5]),
        cfft1=[list(v) for v in cfft(
            [(0.25, -0.5)], fft_twiddles_new(1, -1.0))],
        cfft3=[list(v) for v in cfft(
            [(1.0, 0.0), (0.0, 1.0), (-1.0, 0.5)],
            fft_twiddles_new(3, -1.0))])
    windows = perc_windows_new()
    inp576 = synthetic_signal(576, 80)
    inp416 = synthetic_signal(416, 53)
    add("windows", "perc sin cos windows and windowing",
        sin192=spots(windows["perc_win1_10ms"],
                     (0, 1, 96, 191)),
        sin352=spots(windows["perc_win1_20ms"],
                     (0, 176, 351)),
        cos32=spots(windows["win3_short"], (0, 16, 31)),
        cos64=spots(windows["win3_long"], (0, 32, 63)),
        gen_sin=spots(gen_sin_win(8), (0, 7)),
        gen_cos=spots(gen_cos_win(8), (0, 7)),
        win20_long=spots(window_perc(
            windows, inp576, 576, 20, True),
            (0, 100, 351, 352, 511, 512, 575)),
        win20_short=spots(window_perc(
            windows, inp576, 576, 20, False),
            (0, 511, 512, 543, 544, 575)),
        win10_long=spots(window_perc(
            windows, inp416, 416, 10, True),
            (0, 191, 192, 351, 415)))
    state = perc_model_state_new()
    power = [((i * 37) % 101) / 10.0 for i in range(576)]
    smoothed = smth_filt(power, state["smthcoef"])
    add("smth_filt", "perc masking smooth and coefficients",
        coef_spots=spots(state["smthcoef"],
                         (0, 1, 100, 288)),
        smoothed_spots=spots(
            smoothed, (0, 1, 2, 100, 400, 574, 575)))
    state = perc_model_state_new()
    r_zero = perc_model(state, [0.0] * 320, 320, 20, 0, 33)
    r_dc = perc_model(state, [1.0] * 320, 320, 20, 1, 33)
    r_sig = perc_model(state, synthetic_signal(320, 80),
                       320, 20, 0, 33)
    add("perc_model_20ms", "perc model zero dc signal 20ms",
        r_zero_spots=spots(r_zero, (0, 1, 32)),
        r_dc=r_dc, r_sig=r_sig,
        buf_spots=spots(state["buf"], (0, 100, 255, 256, 575)),
        a_dc=perc_ac2a(r_dc, 33, PERC_EMPH_V[0], 32,
                       PERC_REG))
    state = perc_model_state_new()
    r10a = perc_model(state, synthetic_signal(160, 53),
                      160, 10, 0, 33)
    r10b = perc_model(state, synthetic_signal(160, 80),
                      160, 10, 1, 17)
    add("perc_model_10ms", "perc model 10ms subframes",
        r_a=r10a, r_b=r10b,
        buf_spots=spots(state["buf"], (0, 200, 415, 416, 575)))
    reused = [9.0] * 33
    perc_ac2a_into(corr, 33, PERC_EMPH_V[0], 17, PERC_REG,
                   reused)
    add("perc_ac2a", "perc ac2a emphasis lengths reuse",
        a_v0=perc_ac2a(corr, 33, PERC_EMPH_V[0], 32,
                       PERC_REG),
        a_v1=perc_ac2a(corr, 33, PERC_EMPH_V[1], 32,
                       PERC_REG),
        a_uv0=perc_ac2a(corr, 33, PERC_EMPH_UV[0], 32,
                        PERC_REG),
        a_uv1=perc_ac2a(corr, 33, PERC_EMPH_UV[1], 17,
                        PERC_REG),
        a_reg=perc_ac2a(corr, 33, PERC_EMPH_V[0], 32, 0.01),
        reused=reused)
    add("bitrate_pulses", "perc bitrate pulse models",
        pulses=[bitrate2pulses(rate, coeff) for rate, coeff
                in [(16.0, RATE_CONTROL_MODEL[3]),
                    (20.0, RATE_CONTROL_MODEL[5]),
                    (6.0, RATE_CONTROL_MODEL[1]),
                    (30.0, RATE_CONTROL_MODEL[6])]],
        pulses_calls=[[16.0, 1, 1], [20.0, 2, 1],
                      [6.0, 0, 1], [30.0, 3, 0]],
        hr_fec=[bitrate2pulses_hr_fec(*t) for t in
                [(12.0, RATE_CONTROL_MODEL[3], 5750.0),
                 (6.0, RATE_CONTROL_MODEL[3], 10000.0),
                 (6.0, RATE_CONTROL_MODEL[3], 5750.0),
                 (3.0, RATE_CONTROL_MODEL[1], 4500.0)]],
        hr_calls=[[12.0, 1, 1, 5750.0], [6.0, 1, 1, 10000.0],
                  [6.0, 1, 1, 5750.0], [3.0, 0, 1, 4500.0]])
    controller_case("controller_main",
                    "perc controller main rate sequence", [
        {"enc": enc(), "dtx_sid_frame": 0,
         "coded_as_active_voice": 1, "sp_act_prob": 0.9,
         "nonflatness": 1.5, "voicing_strength": 0.3,
         "voiced": 1, "wnrg": 100.0, "wnrg_next": 80.0,
         "low_rate": 0, "framelen": 320, "subfrlen": 80},
        {"enc": enc(payload_size_ms=60, main_bit_rate=20000,
                    complexity=8),
         "dtx_sid_frame": 0, "coded_as_active_voice": 1,
         "sp_act_prob": 0.9961, "nonflatness": 0.2,
         "voicing_strength": -0.18, "voiced": 0,
         "wnrg": 3e-5, "wnrg_next": 5e-5, "low_rate": 0,
         "framelen": 320, "subfrlen": 80},
        {"enc": enc(main_bit_rate=6000, complexity=3,
                    sub_frame_importance_factor=2.5),
         "dtx_sid_frame": 0, "coded_as_active_voice": 0,
         "sp_act_prob": 0.2, "nonflatness": 4.0,
         "voicing_strength": 0.0, "voiced": 0,
         "wnrg": 10.0, "wnrg_next": 20.0, "low_rate": 1,
         "framelen": 320, "subfrlen": 80},
        {"enc": enc(internal_sample_rate=32000,
                    payload_size_ms=10, main_bit_rate=12000,
                    complexity=1, use_dtx=1,
                    sub_frame_importance_factor=0.5),
         "dtx_sid_frame": 1, "coded_as_active_voice": 1,
         "sp_act_prob": 0.5, "nonflatness": 0.0,
         "voicing_strength": 1.0, "voiced": 1,
         "wnrg": 50.0, "wnrg_next": 10.0, "low_rate": 0,
         "framelen": 160, "subfrlen": 80},
    ])
    controller_case("controller_fec",
                    "perc controller fec and low rate", [
        {"enc": enc(fec_bit_rate=8000, main_bit_rate=16000,
                    use_fec_rate_compensation=1),
         "dtx_sid_frame": 0, "coded_as_active_voice": 1,
         "sp_act_prob": 0.8, "nonflatness": 1.0,
         "voicing_strength": 0.2, "voiced": 1,
         "wnrg": 80.0, "wnrg_next": 60.0, "low_rate": 0,
         "framelen": 320, "subfrlen": 80},
        {"enc": enc(fec_bit_rate=16000, main_bit_rate=16000),
         "dtx_sid_frame": 0, "coded_as_active_voice": 1,
         "sp_act_prob": 0.8, "nonflatness": 1.0,
         "voicing_strength": 0.2, "voiced": 0,
         "wnrg": 80.0, "wnrg_next": 60.0, "low_rate": 0,
         "framelen": 320, "subfrlen": 80},
        {"enc": enc(payload_size_ms=120, fec_bit_rate=4000,
                    main_bit_rate=8000,
                    sub_frame_importance_factor=1.5),
         "dtx_sid_frame": 0, "coded_as_active_voice": 1,
         "sp_act_prob": 0.6, "nonflatness": 2.5,
         "voicing_strength": 0.5, "voiced": 0,
         "wnrg": 30.0, "wnrg_next": 90.0, "low_rate": 1,
         "framelen": 320, "subfrlen": 40},
    ])


def fixture_doc(prefix: int | None) -> dict:
    build_cases()
    cases = []
    for n, case in enumerate(CASES, 1):
        case = dict(case)
        case["n"] = n
        case["id"] = f"P11-{prefix + n:04d}" if prefix \
            else f"P11-11v-{n:02d}"
        cases.append(case)
    return {"contract": "parcel11", "slice": "11v",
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
    (CONTRACT / "fixtures" / "voip11v.json").write_text(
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
    if "## Slice 11v" in lines:
        lines = lines[:lines.index("## Slice 11v")]
    while lines and lines[-1] == "":
        lines.pop()
    lines[0] = f"# Parcel 11 slices {slices} sealed checks"
    lines[2] = f"{len(checks)} checks ({counts})."
    lines += ["", "## Slice 11v", "",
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
                    help="checks sealed before 11v")
    ap.add_argument("--slices", default=None,
                    help="slice list, e.g. 11a+...+11v")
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
    (CONTRACT / "fixtures" / "voip11v.json").write_text(
        json.dumps(doc, indent=1, sort_keys=True) + "\n")
    print(f"fixture only: {len(doc['cases'])} cases, "
          f"ids {doc['cases'][0]['id']}.."
          f"{doc['cases'][-1]['id']}; checks.json, "
          f"MANIFEST and run_checks untouched")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
