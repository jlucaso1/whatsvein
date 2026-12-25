#!/usr/bin/env python3
"""Seal parcel 11 slice 11t, append-only after P11-3638.

Cases are computed by models_11t.py independently of the
candidate. The first 3638 checks must stay byte-identical
in id/kind/desc; this script refuses to seal over a
different prefix.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from models_11t import (
    CASES, PIN, acb_dequant, acb_synthesize, add,
    celp_dec_default, fcb_gains, filt_ar16, lpc_interpol,
    nlsf2a, pitch_sharp, syn_ltp_basis, synth_frame,
)

ROOT = Path(__file__).resolve().parents[4]
CONTRACT = ROOT / "contract" / "sealed" / "parcel11"
PREFIX = 3638
SLICES = ("11a+11b+11c+11d+11e+11f+11g+11h+11i+11j+11k"
          "+11l+11m+11n+11o+11p+11q+11r+11s+11t")

CB_HR = [1000 * (i + 1) for i in range(32)]
CB_LR = [500 * (i + 1) for i in range(32)]
NLSF = [0.15 + 0.17 * i for i in range(16)]
NLSF2 = [0.08 + 0.13 * i + (0.02 if i % 3 == 0 else 0.0)
         for i in range(16)]


def pulses():
    out = []
    for i in range(320):
        if i % 17 == 0:
            out.append(1 if i % 34 == 0 else -1)
        elif i % 41 == 0:
            out.append(2)
        else:
            out.append(0)
    return out


def params(voiced, fcbg, lags, total=20):
    return {
        "voiced": bool(voiced),
        "sf_pulses": [5, 4, 6, 3],
        "fcbg_idx": fcbg,
        "nrgres_dbq_q14": [0, 8192, -8192, 16384],
        "acbg_idx": [3, 5, 2, 7],
        "block_lags": lags,
        "total_pulses": total,
    }


def snapshot(state):
    noise = state["noise"]
    hp = state["hp"]
    return {
        "acb_state_len": state["acb_state_len"],
        "acb_state_sum": sum(state["acb_state"]),
        "acb_state_samples": [
            state["acb_state"][i]
            for i in (0, 100, 300, 500, 647, 648, 700, 807)],
        "lpc_synth_mem": state["lpc_synth_mem"],
        "lsf_prev": state["lsf_prev"],
        "prev_nrgres": state["prev_nrgres"],
        "lr_tilt": state["lr_tilt"],
        "noise": {
            "env_smth": noise["env_smth"],
            "env_last": noise["env_last"],
            "out_state_uv": noise["out_state_uv"],
            "out_state_v": noise["out_state_v"],
            "corr_smth": noise["corr_smth"],
            "shape_state": noise["shape_state"],
            "prev_voiced": int(noise["prev_voiced"]),
            "since_unvoiced": noise["since_unvoiced"],
            "rand_seed": noise["rand_seed"],
        },
        "hp": {
            "state_lo_emph1": hp.state_lo_emph1,
            "state_lo_emph2": hp.state_lo_emph2,
            "state_hp": hp.state_hp,
            "lag_old": hp.lag_old,
            "x_old_samples": [hp.x_old[i]
                              for i in (0, 1, 159, 318, 319)],
            "coef_ma": hp.coef_ma,
            "coef_ar": hp.coef_ar,
        },
    }


def synth_case(desc, spec, state=None):
    state = celp_dec_default() if state is None else state
    p = params(spec["voiced"], spec["fcbg_idx"],
               spec["block_lags"], spec["total_pulses"])
    state, out = synth_frame(
        state, CB_HR, CB_LR,
        NLSF if spec["nlsf"] == 0 else NLSF2,
        spec["interpol_idx"], pulses(), p,
        bool(spec["low_rate"]), 320, spec["subframes"])
    add("synth", desc, spec=spec, expected=out,
        state=snapshot(state))
    return state


gains_uv, gains_v = fcb_gains()
add("constants11t", "mlow celp decoder constants and fcb gains",
    gains_uv=gains_uv, gains_v=gains_v)

a_rows, lsf_rows, prev = lpc_interpol(
    NLSF, NLSF2,
    [0.550000011920929, 0.8799999952316284, 1.0, 1.0])
add("nlsf_interpol", "nlsf2a and repeated-factor lpc interpolation",
    nlsf=NLSF, prev_in=NLSF2, a=nlsf2a(NLSF),
    interpol_a=a_rows, interpol_lsfs=lsf_rows,
    interpol_prev=prev)

basis = [((i % 23) - 11) * 0.01 for i in range(160)]
sharp_in = [((i % 19) - 9) * 0.02 for i in range(80)]
filt_x = [((i % 29) - 14) * 0.005 for i in range(80)]
filt_y = [((i % 13) - 6) * 0.001 for i in range(96)]
add("acb_sharp_filt", "acb dequant synthesize pitch sharp ar16",
    dequant_hr=acb_dequant(CB_HR, 3),
    dequant_lr=acb_dequant(CB_LR, 7),
    acb=acb_synthesize(80, basis, [0.42, -0.18], 0.27),
    sharp=pitch_sharp(sharp_in, 17, 80),
    filt=filt_ar16(filt_x, nlsf2a(NLSF), filt_y, 16, 80))

ltp_state = [((i % 29) - 14) * 0.001
             + ((i % 7) - 3) * 0.0002 for i in range(808)]
for desc, lags in (("ltp basis integer lags", [40.0, 57.0]),
                   ("ltp basis fractional lags",
                    [40.5, 57.25])):
    state_out, basis_out = syn_ltp_basis(
        lags, 2, ltp_state, 728, [0.0] * 160)
    add("ltp_basis", desc, lags=lags, basis=basis_out,
        state_sum=sum(state_out),
        state_samples=[state_out[i] for i in
                       (0, 100, 300, 500, 647, 648, 687, 727,
                        728, 807)])

synth_case("synth voiced hr integer lags", {
    "voiced": 1, "fcbg_idx": [10, 12, 9, 14],
    "block_lags": [40.0] * 8, "total_pulses": 20,
    "nlsf": 0, "interpol_idx": 0, "low_rate": 0,
    "subframes": 4})
synth_case("synth voiced fractional lags", {
    "voiced": 1, "fcbg_idx": [18, 16, 20, 15],
    "block_lags": [40.5, 43.25, 47.75, 52.5,
                   57.25, 61.5, 66.75, 72.25],
    "total_pulses": 48, "nlsf": 1, "interpol_idx": 1,
    "low_rate": 0, "subframes": 4})
synth_case("synth unvoiced", {
    "voiced": 0, "fcbg_idx": [40, 45, 38, 50],
    "block_lags": [0.0] * 8, "total_pulses": 18,
    "nlsf": 0, "interpol_idx": 1, "low_rate": 0,
    "subframes": 4})
synth_case("synth low-rate voiced two subframes", {
    "voiced": 1, "fcbg_idx": [12, 11, 13, 10],
    "block_lags": [36.5, 38.25, 40.75, 42.5,
                   44.25, 46.5, 48.75, 50.25],
    "total_pulses": 24, "nlsf": 1, "interpol_idx": 0,
    "low_rate": 1, "subframes": 2})
synth_case("synth low-rate unvoiced two subframes", {
    "voiced": 0, "fcbg_idx": [55, 52, 58, 49],
    "block_lags": [0.0] * 8, "total_pulses": 12,
    "nlsf": 0, "interpol_idx": 1, "low_rate": 1,
    "subframes": 2})

carry_state = celp_dec_default()
carry_specs = [{
    "voiced": 1, "fcbg_idx": [10, 12, 9, 14],
    "block_lags": [44.5, 45.25, 46.75, 47.5,
                   48.25, 49.5, 50.75, 51.25],
    "total_pulses": 32, "nlsf": 0, "interpol_idx": 0,
    "low_rate": 0, "subframes": 4}, {
    "voiced": 0, "fcbg_idx": [42, 44, 39, 47],
    "block_lags": [0.0] * 8, "total_pulses": 16,
    "nlsf": 1, "interpol_idx": 1, "low_rate": 1,
    "subframes": 2}]
carry_out = []
for spec in carry_specs:
    p = params(spec["voiced"], spec["fcbg_idx"],
               spec["block_lags"], spec["total_pulses"])
    carry_state, out = synth_frame(
        carry_state, CB_HR, CB_LR,
        NLSF if spec["nlsf"] == 0 else NLSF2,
        spec["interpol_idx"], pulses(), p,
        bool(spec["low_rate"]), 320, spec["subframes"])
    carry_out.append(out)
add("synth_carry", "synth state carry voiced to unvoiced",
    specs=carry_specs, expected=carry_out,
    state=snapshot(carry_state))


def main() -> int:
    checks_path = CONTRACT / "checks.json"
    existing = json.loads(checks_path.read_text())
    prefix = existing["checks"][:PREFIX]
    assert len(prefix) == PREFIX
    assert prefix[-1]["id"] == "P11-3638", prefix[-1]
    checks = list(prefix)
    for i, case in enumerate(CASES, PREFIX + 1):
        case = dict(case)
        case["id"] = f"P11-{i:04d}"
        checks.append(case)
    fixture = {"contract": "parcel11", "slice": "11t",
               "oracle_commit": PIN, "blood": "0.0.22",
               "cases": checks[PREFIX:]}
    (CONTRACT / "fixtures" / "voip11t.json").write_text(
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
    if "## Slice 11t" in lines:
        lines = lines[:lines.index("## Slice 11t")]
    while lines and lines[-1] == "":
        lines.pop()
    lines[0] = f"# Parcel 11 slices {SLICES} sealed checks"
    lines[2] = (f"{len(checks)} checks (445 in 11a, 544 in "
                f"11b, 511 in 11c, 429 in 11d, 403 in 11e, "
                f"253 in 11f, 578 in 11g, 67 in 11h, 83 in 11i, "
                f"140 in 11j, 36 in 11k, 24 in 11l, 45 in 11m, "
                f"26 in 11n, 13 in 11o, 15 in 11p, "
                f"10 in 11q, 7 in 11r, 9 in 11s, "
                f"{len(CASES)} in 11t).")
    lines += ["", "## Slice 11t", "",
              f"Total: {len(checks)} "
              f"(appended {len(CASES)} after P11-3638)", ""]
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
