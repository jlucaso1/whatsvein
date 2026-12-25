#!/usr/bin/env python3
"""Seal parcel 11 slice 11k, append-only after P11-3453.

Cases are computed by models_11k.py independently of the
candidate. The first 3453 checks must stay byte-identical
in id/kind/desc; this script refuses to seal over a
different prefix.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from models_11k import (CASES, PIN, HpState, add, cos_approx,
                        filt_arma2, get_hp_coefs, hp_postfilter,
                        pf_fir3, ramp_dn)

ROOT = Path(__file__).resolve().parents[4]
CONTRACT = ROOT / "contract" / "sealed" / "parcel11"
PREFIX = 3453
SLICES = "11a+11b+11c+11d+11e+11f+11g+11h+11i+11j+11k"
SAMPLE_IX = [0, 1, 2, 3, 4, 5, 10, 40, 100, 200, 319]

add("constants11k", "mlow hp postfilter constants")
for x in (0.0, 0.1, -0.1, 0.5, 1.0, 3.1415927410125):
    add("cos_approx", f"cos approx {x}", a=x,
        expected=cos_approx(x))
for fc in (1.0, 5.0, 50.0, 100.0, 400.0, 1500.0, 9000.0):
    ma, ar = get_hp_coefs(fc)
    add("hp_coefs", f"hp coefs {fc}", a=fc,
        expected={"coef_ma": ma, "coef_ar": ar})
ramp = ramp_dn()
add("hp_ramp", "hp ramp down",
    expected={"head": ramp[:8], "tail": ramp[-8:],
              "sum": sum(ramp)})
for n, coef, state in (
        (0, [1.0, 0.5, 0.25], [0.1, 0.2]),
        (1, [1.0, 0.5, 0.25], [0.1, 0.2]),
        (2, [2.0, -1.0, 0.5], [0.0, 0.0]),
        (8, [1.0, -0.995, 0.3], [0.4, -0.4])):
    inp = [((i * 37) % 11 - 5) / 10.0 for i in range(max(n, 1))]
    out, st = pf_fir3(inp, n, coef, state)
    add("pf_fir3", f"pf fir3 n={n}", input=inp, n=n, coef=coef,
        state=state, expected={"out": out, "state": st})
for n in (0, 1, 3, 4, 5, 9, 16):
    ma, ar = get_hp_coefs(50.0)
    inp = [((i * 53) % 13 - 6) / 20.0 for i in range(max(n, 1))]
    state = [0.1, -0.2, 0.3, -0.1]
    out, st = filt_arma2(inp, n, ma, ar, state)
    add("filt_arma2", f"filt arma2 n={n}", input=inp, n=n,
        coef_ma=ma, coef_ar=ar, state=state,
        expected={"out": out, "state": st})


def make_x(kind: str, seed: int, length: int):
    out = []
    s = seed & 0xFFFF_FFFF
    for i in range(length):
        if kind == "impulse":
            out.append(0.5 if i % 40 == 0 else 0.0)
        elif kind == "alt":
            out.append(0.25 if i % 2 == 0 else -0.25)
        elif kind == "ramp":
            out.append(((i % 64) - 32) / 64.0)
        elif kind == "lcg":
            s = (s * 1664525 + 1013904223) & 0xFFFF_FFFF
            out.append(((s >> 16) % 2000 - 1000) / 2000.0)
        elif kind == "silence":
            out.append(0.0)
        else:
            raise ValueError(kind)
    return out


def frame_case(desc, sequence):
    """sequence: list of (kind, seed, lag) per 320 frame."""
    st = HpState()
    expected = []
    for kind, seed, lag in sequence:
        x = make_x(kind, seed, 320)
        out = hp_postfilter(st, x, 320, lag)
        expected.append({
            "samples": [out[i] for i in SAMPLE_IX],
            "sum": sum(out),
        })
    add("hp_frames", desc,
        sequence=[list(x) for x in sequence],
        sample_ix=SAMPLE_IX, expected=expected,
        final_state=st.snapshot())


frame_case("hp unvoiced default curve",
           [("impulse", 0, 0.0), ("impulse", 0, 0.0)])
frame_case("hp voiced lag 40 steady",
           [("impulse", 0, 40.0)] * 3)
frame_case("hp voiced lag 100 noise",
           [("lcg", 7, 100.0), ("lcg", 8, 100.0)])
frame_case("hp lag change overlap up",
           [("lcg", 1, 40.0), ("lcg", 2, 100.0),
            ("lcg", 3, 100.0)])
frame_case("hp lag change overlap down",
           [("lcg", 4, 160.0), ("lcg", 5, 50.0),
            ("lcg", 6, 50.0)])
frame_case("hp small lag change no overlap",
           [("ramp", 0, 80.0), ("ramp", 0, 90.0),
            ("ramp", 0, 95.0)])
frame_case("hp voiced to unvoiced",
           [("alt", 0, 60.0), ("alt", 0, 0.0),
            ("silence", 0, 0.0)])
frame_case("hp unvoiced to voiced",
           [("lcg", 9, 0.0), ("lcg", 10, 32.0),
            ("lcg", 11, 32.0)])
frame_case("hp boundary lag ratio",
           [("impulse", 0, 80.0), ("impulse", 0, 100.0),
            ("impulse", 0, 125.0), ("impulse", 0, 126.0)])
add("hp_copy_state", "hp copy state from")


def main() -> int:
    checks_path = CONTRACT / "checks.json"
    existing = json.loads(checks_path.read_text())
    prefix = existing["checks"][:PREFIX]
    assert len(prefix) == PREFIX
    assert prefix[-1]["id"] == "P11-3453", prefix[-1]
    checks = list(prefix)
    for i, case in enumerate(CASES, PREFIX + 1):
        case = dict(case)
        case["id"] = f"P11-{i:04d}"
        checks.append(case)
    fixture = {"contract": "parcel11", "slice": "11k",
               "oracle_commit": PIN, "blood": "0.0.22",
               "cases": checks[PREFIX:]}
    (CONTRACT / "fixtures" / "voip11k.json").write_text(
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
    if "## Slice 11k" in lines:
        lines = lines[:lines.index("## Slice 11k")]
    while lines and lines[-1] == "":
        lines.pop()
    lines[0] = f"# Parcel 11 slices {SLICES} sealed checks"
    lines[2] = (f"{len(checks)} checks (445 in 11a, 544 in "
                f"11b, 511 in 11c, 429 in 11d, 403 in 11e, "
                f"253 in 11f, 578 in 11g, 67 in 11h, 83 in 11i, "
                f"140 in 11j, {len(CASES)} in 11k).")
    lines += ["", "## Slice 11k", "",
              f"Total: {len(checks)} "
              f"(appended {len(CASES)} after P11-3453)", ""]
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
