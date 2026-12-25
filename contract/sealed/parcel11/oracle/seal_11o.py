#!/usr/bin/env python3
"""Seal parcel 11 slice 11m, append-only after P11-3513.

Cases are computed by models_11o.py independently of the
candidate. The first 3513 checks must stay byte-identical
in id/kind/desc; this script refuses to seal over a
different prefix.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from models_11n import LsfState, RangeDecoder
from models_11o import CASES, PIN, add, decode_pitch

ROOT = Path(__file__).resolve().parents[4]
CONTRACT = ROOT / "contract" / "sealed" / "parcel11"
PREFIX = 3584
SLICES = "11a+11b+11c+11d+11e+11f+11g+11h+11i+11j+11k+11l+11m+11n+11o"





def cdf_uniform(n, step):
    return [i * step for i in range(n + 1)]


PITCH_TABLES = {
    "num_contours": 16,
    "lag_cdf": cdf_uniform(16, 2048),
    "delta_cmfs": [cdf_uniform(9, 3276) for _ in range(201)],
    "delta_bounds": [[di, di + 8] for di in range(10)],
    "contour_map": [(i % 16) + 1 for i in range(217)],
    "contours": [
        {"lags": [40 + c + 2 * s for s in range(8)],
         "seglens": [2, 2, 2, 2, 0, 0, 0, 0], "seg_count": 4}
        for c in range(16)],
    "frac": [cdf_uniform(8191, 4) for _ in range(3)],
}
CC_GAIN = {
    "acbgain_hr": [cdf_uniform(16, 2048) for _ in range(17)],
    "acbgain_lr": [cdf_uniform(16, 1024) for _ in range(17)],
    "weights_hr": [[gi * 1000, gi * 500] for gi in range(17)],
    "weights_lr": [[gi * 100, gi * 50] for gi in range(17)],
    "fcbgain_v": cdf_uniform(34, 512),
    "fcbgain_v_delta": cdf_uniform(127, 256),
}


def make_frame(seed):
    out = bytearray()
    s = seed & 0xFFFF_FFFF
    for _i in range(64):
        s = (s * 1664525 + 1013904223) & 0xFFFF_FFFF
        out.append((s >> 16) & 255)
    return bytes(out)


add("constants11o", "mlow pitch constants")


def pitch_case(desc, seed, frames):
    """frames: list of (p6, subfr_counts)."""
    dec = RangeDecoder(make_frame(seed))
    st = LsfState()
    st.prev_gain_idx = -1
    st.prev_filt_idx = -1
    st.prev_lag = -1
    st.prev_frac_lag = -1
    expected = []
    for p6, counts in frames:
        r = decode_pitch(dec, PITCH_TABLES, CC_GAIN, st, 4, p6,
                         counts)
        expected.append({**r, "state": st.snapshot(),
                         "err": dec.err})
    add("pitch_decode", desc, seed=seed,
        frames=[[p6, list(c)] for p6, c in frames],
        expected=expected)


pitch_case("pitch hr then lr", 7,
           [(0, [3, 0, 5, 2]), (1, [1, 1, 1, 1]),
            (0, [0, 0, 0, 0])])
pitch_case("pitch seed sweep", 4242,
           [(0, [2, 2, 2, 2]), (0, [2, 2, 2, 2])])
pitch_case("pitch lr only", 99,
           [(1, [4, 4, 4, 4]), (1, [4, 0, 4, 0])])
pitch_case("pitch zero counts", 5,
           [(0, [0, 0, 0, 0]), (0, [0, 0, 0, 0])])
for seed in (1, 2, 3, 17, 123, 777, 31337, 271828):
    pitch_case(f"pitch seed {seed}", seed,
               [(seed % 2, [seed % 5, 1, 0, 3]),
                (0, [2, 0, 2, 0]), (1, [1, 2, 3, 4])])

def main() -> int:
    checks_path = CONTRACT / "checks.json"
    existing = json.loads(checks_path.read_text())
    prefix = existing["checks"][:PREFIX]
    assert len(prefix) == PREFIX
    assert prefix[-1]["id"] == "P11-3584", prefix[-1]
    checks = list(prefix)
    for i, case in enumerate(CASES, PREFIX + 1):
        case = dict(case)
        case["id"] = f"P11-{i:04d}"
        checks.append(case)
    fixture = {"contract": "parcel11", "slice": "11o",
               "oracle_commit": PIN, "blood": "0.0.22",
               "cases": checks[PREFIX:]}
    (CONTRACT / "fixtures" / "voip11o.json").write_text(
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
    if "## Slice 11o" in lines:
        lines = lines[:lines.index("## Slice 11o")]
    while lines and lines[-1] == "":
        lines.pop()
    lines[0] = f"# Parcel 11 slices {SLICES} sealed checks"
    lines[2] = (f"{len(checks)} checks (445 in 11a, 544 in "
                f"11b, 511 in 11c, 429 in 11d, 403 in 11e, "
                f"253 in 11f, 578 in 11g, 67 in 11h, 83 in 11i, "
                f"140 in 11j, 36 in 11k, "
                f"26 in 11n, {len(CASES)} in 11o).")
    lines += ["", "## Slice 11o", "",
              f"Total: {len(checks)} "
              f"(appended {len(CASES)} after P11-3584)", ""]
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
