#!/usr/bin/env python3
"""Seal parcel 11 slice 11m, append-only after P11-3513.

Cases are computed by models_11m.py independently of the
candidate. The first 3513 checks must stay byte-identical
in id/kind/desc; this script refuses to seal over a
different prefix.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from models_11m import (CASES, FIR16, FrameSynth, PIN, add,
                        decorr, exc_gain_apply, floor_f32,
                        frac_ltp, gain_lin, laroia_weights,
                        lpc_synthesis, ltp_frac_gain, nlsf2a,
                        reconstruct_nlsf, stabilize,
                        synth_internal_frame)

ROOT = Path(__file__).resolve().parents[4]
CONTRACT = ROOT / "contract" / "sealed" / "parcel11"
PREFIX = 3513
SLICES = "11a+11b+11c+11d+11e+11f+11g+11h+11i+11j+11k+11l+11m"
SAMPLE_IX = [0, 1, 2, 5, 40, 79, 80, 160, 240, 319]



PI = 3.1415927410125
VAL = [[(s - 3.5) * 0.01 * (k + 1) / 16.0 for s in range(8)]
       for k in range(16)]
CENTROID = [(k + 1) * PI / 34.0 for k in range(16)]
MATRIX = [[0.5 if c == r else 0.01 for r in range(16)]
          for c in range(16)]
MIN_SPACING = [0.01] * 17
GRID16_W = [(k + 1) * PI / 17.0 for k in range(16)]
GRID16_ALPHA = 0.25
GRID16_MATRIX = [0.5 if i % 17 == 0 else 0.001 for i in range(256)]
PREV = [(k + 1) * 0.18 for k in range(16)]

add("constants11m", "mlow synth constants")
add("fir16", "fir16 table", expected=FIR16)
add("laroia", "laroia weights", nlsf=PREV,
    expected=laroia_weights(PREV))
tight = [0.001] + PREV[1:]
add("laroia_tight", "laroia weights tight gap", nlsf=tight,
    expected=laroia_weights(tight))
vec = [(i - 8) / 16.0 for i in range(16)]
add("decorr", "nlsf decorr", vec=vec,
    expected=decorr(GRID16_MATRIX, vec))
add("stabilize_ok", "stabilize ordered", nlsf=PREV,
    expected=stabilize(PREV, MIN_SPACING))
bad = list(PREV)
bad[3] = bad[2] - 0.05
bad[10] = bad[9]
bad[15] = PI - 0.001
add("stabilize_fix", "stabilize violated spacing", nlsf=bad,
    expected=stabilize(bad, MIN_SPACING))
for grid, stage2 in ((3, [4] * 16), (0, [0, 7] * 8),
                     (16, [4] * 16), (16, [7, 0] * 8),
                     (3, [-1, 99] * 8)):
    add("reconstruct", f"reconstruct grid {grid} {stage2[0]}",
        grid=grid, stage2=stage2,
        expected=reconstruct_nlsf(
            grid, stage2, PREV, VAL, CENTROID, MATRIX,
            MIN_SPACING, GRID16_W, GRID16_ALPHA, GRID16_MATRIX))
add("nlsf2a", "nlsf2a", nlsf=PREV, expected=nlsf2a(PREV))
ex = [((i * 37) % 11 - 5) / 10.0 for i in range(80)]
a = nlsf2a(PREV)
out, state = lpc_synthesis(ex, a, [0.01 * i for i in range(16)])
add("lpc_synthesis", "lpc synthesis", ex=ex, a=a,
    state=[0.01 * i for i in range(16)],
    expected={"samples": [out[i] for i in (0, 1, 2, 5, 40, 79)],
              "sum": sum(out), "state": state})
for gq in (-1000, -100, 0, 50, 100, 200, 500, 1000, 5000):
    add("gain_lin", f"gain lin {gq}", a=gq, expected=gain_lin(gq))
for x in (-2.5, -1.0, -0.5, 0.0, 0.5, 40.0, 40.5):
    add("floor_f32", f"floor {x}", a=x, expected=floor_f32(x))
sig = [((i * 53) % 17 - 8) / 16.0 for i in range(1112)]
for lag in (40.0, 40.5, 32.25, 100.0):
    sig_out, frac_out = frac_ltp([lag, lag], 2, sig, 728 - 648,
                                 728)
    add("frac_ltp", f"frac ltp lag {lag}", lag=lag,
        expected={"out": frac_out,
                  "sig_samples": [sig_out[i] for i in
                                  (0, 40, 80, 120, 200)]})
inp = [((i * 29) % 13 - 6) / 12.0 for i in range(160)]
for gain in (0.0, 0.18, -0.1, 1.0):
    out, s0, s1 = exc_gain_apply(80, inp, 0.3, -0.2, gain)
    add("exc_gain", f"exc gain {gain}", gain=gain,
        expected={"samples": [out[i] for i in (0, 1, 40, 79)],
                  "sum": sum(out), "s0": s0, "s1": s1})
for ng in (0.0, 0.5, 1.0, 2.0):
    add("ltp_frac_gain", f"ltp frac gain {ng}", a=ng,
        expected=ltp_frac_gain(ng))


def frame_case(desc, sequence):
    """sequence: (grid, voiced, lags, norm_gain, pulse_amp)."""
    st = FrameSynth()
    expected = []
    for grid, voiced, lags, norm_gain, amp in sequence:
        pulses = [amp if i % 40 == 0 else 0 for i in range(320)]
        out, nlsf = synth_internal_frame(
            st, grid, [4] * 16, PREV, pulses, [100, 110, 90, 100],
            voiced, lags, norm_gain, VAL, CENTROID, MATRIX,
            MIN_SPACING, GRID16_W, GRID16_ALPHA, GRID16_MATRIX)
        expected.append({
            "samples": [out[i] for i in SAMPLE_IX],
            "sum": sum(out), "nlsf": nlsf,
        })
    add("synth_frames", desc,
        sequence=[list(x) for x in sequence],
        sample_ix=SAMPLE_IX, expected=expected,
        final_state=st.snapshot())


frame_case("synth unvoiced then voiced",
           [(3, False, [0.0] * 4, 1.0, 10),
            (16, True, [40.0, 40.5, 50.0, 0.0], 0.8, 10),
            (3, True, [32.25, 60.0, 100.0, 33.0], 0.5, -7)])
frame_case("synth voiced steady",
           [(3, True, [40.0] * 4, 1.0, 5)] * 3)
frame_case("synth silence",
           [(16, False, [0.0] * 4, 1.0, 0),
            (16, True, [40.0] * 4, 1.0, 0)])

def main() -> int:
    checks_path = CONTRACT / "checks.json"
    existing = json.loads(checks_path.read_text())
    prefix = existing["checks"][:PREFIX]
    assert len(prefix) == PREFIX
    assert prefix[-1]["id"] == "P11-3513", prefix[-1]
    checks = list(prefix)
    for i, case in enumerate(CASES, PREFIX + 1):
        case = dict(case)
        case["id"] = f"P11-{i:04d}"
        checks.append(case)
    fixture = {"contract": "parcel11", "slice": "11m",
               "oracle_commit": PIN, "blood": "0.0.22",
               "cases": checks[PREFIX:]}
    (CONTRACT / "fixtures" / "voip11m.json").write_text(
        json.dumps(fixture, indent=1, sort_keys=True) + "\n")
    doc = dict(existing)
    doc.update(
        slice=SLICES, total=len(checks), count=len(checks),
        checks=prefix + [
            {"id": c["id"], "kind": c["kind"],
             "desc": c["desc"]} for c in checks[PREFIX:]])
    assert doc["checks"][:PREFIX] == prefix
    checks_path.write_text(
        json.dumps(doc, indent=1, sort_keys=True) + "\n")
    lines = (CONTRACT / "checks.md").read_text().splitlines()
    if "## Slice 11m" in lines:
        lines = lines[:lines.index("## Slice 11m")]
    while lines and lines[-1] == "":
        lines.pop()
    lines[0] = f"# Parcel 11 slices {SLICES} sealed checks"
    lines[2] = (f"{len(checks)} checks (445 in 11a, 544 in "
                f"11b, 511 in 11c, 429 in 11d, 403 in 11e, "
                f"253 in 11f, 578 in 11g, 67 in 11h, 83 in 11i, "
                f"140 in 11j, 36 in 11k, "
                f"24 in 11l, {len(CASES)} in 11m).")
    lines += ["", "## Slice 11m", "",
              f"Total: {len(checks)} "
              f"(appended {len(CASES)} after P11-3513)", ""]
    for case in checks[PREFIX:]:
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
                "slice": SLICES}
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
          f"({len(CASES)} appended), "
          f"{len(files)} manifest entries")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
