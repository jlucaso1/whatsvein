#!/usr/bin/env python3
"""Seal parcel 11 slice 11l, append-only after P11-3489.

Cases are computed by models_11l.py independently of the
candidate. The first 3489 checks must stay byte-identical
in id/kind/desc; this script refuses to seal over a
different prefix.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from models_11l import (CASES, LP_FILTERS, PIN, HarmState, add,
                        harm_postfilter, lag_to_filt_ix)

ROOT = Path(__file__).resolve().parents[4]
CONTRACT = ROOT / "contract" / "sealed" / "parcel11"
PREFIX = 3489
SLICES = "11a+11b+11c+11d+11e+11f+11g+11h+11i+11j+11k+11l"
SAMPLE_IX = [0, 1, 7, 8, 15, 16, 47, 48, 100, 319, 320, 500, 959]


add("constants11l", "mlow harm postfilter constants")
for lag in (0, 31, 32, 40, 50, 80, 100, 160, 250, 320, 321):
    add("lag_to_filt_ix", f"lag to filt ix {lag}", a=lag,
        expected=lag_to_filt_ix(lag))
for ix in (0, 5, 12, 20, 24):
    add("lp_filter_row", f"lp filter row {ix}", a=ix,
        expected=LP_FILTERS[ix])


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


def packet_case(desc, sequence):
    """sequence: list of (kind, seed, lag, nbr) per 960 packet."""
    st = HarmState()
    expected = []
    for kind, seed, lag, nbr in sequence:
        x = make_x(kind, seed, 960)
        out = harm_postfilter(st, x, [lag] * 24, nbr)
        expected.append({
            "samples": [out[i] for i in SAMPLE_IX],
            "sum": sum(out),
        })
    add("harm_packets", desc,
        sequence=[list(x) for x in sequence],
        sample_ix=SAMPLE_IX, expected=expected,
        final_state=st.snapshot())


packet_case("harm unvoiced packets",
            [("impulse", 0, 0.0, 0.5), ("impulse", 0, 0.0, 0.5)])
packet_case("harm voiced lag 40",
            [("impulse", 0, 40.0, 0.5)] * 3)
packet_case("harm voiced lag 100 noise",
            [("lcg", 7, 100.0, 0.8), ("lcg", 8, 100.0, 0.8)])
packet_case("harm lag sweep",
            [("lcg", 1, 32.0, 0.5), ("lcg", 2, 80.0, 0.5),
             ("lcg", 3, 160.0, 0.5), ("lcg", 4, 320.0, 0.5)])
packet_case("harm voiced then silence",
            [("alt", 0, 60.0, 0.5), ("silence", 0, 0.0, 0.5),
             ("silence", 0, 0.0, 0.5)])
packet_case("harm bitrate extremes",
            [("ramp", 0, 50.0, 0.0), ("ramp", 0, 50.0, 1.0),
             ("ramp", 0, 50.0, 2.0)])
packet_case("harm fractional lags round",
            [("impulse", 0, 40.4, 0.5), ("impulse", 0, 40.5, 0.5),
             ("impulse", 0, 41.5, 0.5)])

def main() -> int:
    checks_path = CONTRACT / "checks.json"
    existing = json.loads(checks_path.read_text())
    prefix = existing["checks"][:PREFIX]
    assert len(prefix) == PREFIX
    assert prefix[-1]["id"] == "P11-3489", prefix[-1]
    checks = list(prefix)
    for i, case in enumerate(CASES, PREFIX + 1):
        case = dict(case)
        case["id"] = f"P11-{i:04d}"
        checks.append(case)
    fixture = {"contract": "parcel11", "slice": "11l",
               "oracle_commit": PIN, "blood": "0.0.22",
               "cases": checks[PREFIX:]}
    (CONTRACT / "fixtures" / "voip11l.json").write_text(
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
    if "## Slice 11l" in lines:
        lines = lines[:lines.index("## Slice 11l")]
    while lines and lines[-1] == "":
        lines.pop()
    lines[0] = f"# Parcel 11 slices {SLICES} sealed checks"
    lines[2] = (f"{len(checks)} checks (445 in 11a, 544 in "
                f"11b, 511 in 11c, 429 in 11d, 403 in 11e, "
                f"253 in 11f, 578 in 11g, 67 in 11h, 83 in 11i, "
                f"140 in 11j, 36 in 11k, "
                f"{len(CASES)} in 11l).")
    lines += ["", "## Slice 11l", "",
              f"Total: {len(checks)} "
              f"(appended {len(CASES)} after P11-3489)", ""]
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
