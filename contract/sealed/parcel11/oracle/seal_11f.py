#!/usr/bin/env python3
"""Seal parcel 11 slice 11f, append-only after P11-2332.

Cases are computed by models_11f.py, transcribed from the
oracle pin independently of the candidate. The first 2332
checks must stay byte-identical in id/kind/desc; this script
refuses to seal over a different prefix.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from models_11f import (CASES, COS_TAB, GAIN_RECON_2, NRG_STEPS,
                        PIN, a2nlsf, add, bwexpander_32, gain_q_2,
                        interpol_lsf, lpc_is_stable, nrg_bucket,
                        nrg_min_offset, rshift_round, smlaww)

ROOT = Path(__file__).resolve().parents[4]
CONTRACT = ROOT / "contract" / "sealed" / "parcel11"
PREFIX = 2332

add("constants11f", "lpc constants")
for i, v in enumerate(COS_TAB):
    add("cos_tab", f"lsf cos tab {i}", index=i, expected=v)
for a, shift in ((0, 1), (1, 1), (3, 1), (-1, 1), (-3, 1),
                 (100, 4), (-100, 4), (65535, 16), (-65535, 16),
                 (123456789, 16), (-123456789, 16), (7, 2),
                 (-7, 2)):
    add("rshift_round", f"rshift round {a} {shift}", a=a,
        shift=shift, expected=rshift_round(a, shift))
for a, b, c in ((0, 0, 0), (1000, 65536, 32768),
                (-5000, 123456, -22222), (2147483647, 65536, 65536),
                (-2147483648, -65536, 65536), (42, -100000, 100000)):
    add("smlaww", f"smlaww {a} {b} {c}", a=a, b=b, c=c,
        expected=smlaww(a, b, c))
for ar, chirp in (([0] * 16, 65534),
                  ([10000, -5000, 2000] + [0] * 13, 65530),
                  ([30000] * 16, 65472),
                  ([-32768, 32767] * 8, 65536 - 1024)):
    add("bwexpander", f"bwexpander {chirp}", ar=ar, chirp=chirp,
        expected=bwexpander_32(ar, chirp))

A_VECTORS = [
    [0] * 16,
    [10000, -5000, 2000] + [0] * 13,
    [30000, 15000, -8000, 4000] + [0] * 12,
    [60000] * 16,
    [-20000, 10000, -5000, 2500, -1250] + [0] * 11,
    [i * 1000 - 8000 for i in range(16)],
    [32768, 0, -16384, 0, 8192, 0, -4096, 0] + [0] * 8,
    [-45000, -30000, -10000, 5000, 12000, 8000, 3000, 0]
    + [0] * 8,
]
for n, a in enumerate(A_VECTORS):
    add("a2nlsf", f"a2nlsf vector {n}", a=a, expected=a2nlsf(a))

for n, a in enumerate((
        [1.0] + [0.0] * 16,
        [1.0] + [0.0] * 15 + [1.0],
        [1.0, -0.5, 0.25] + [0.0] * 14,
        [1.0, -1.9, 0.95] + [0.0] * 14,
        [1.0] + [0.1] * 16,
        [1.0] + [-0.9] + [0.0] * 15)):
    add("lpc_stable", f"lpc stable {n}", a=a,
        expected=lpc_is_stable(a))

for idx in (0, 1, 2, 99):
    add("interpol_weights", f"interpol weights {idx}", idx=idx,
        expected=[0.55, 0.88, 1.0, 1.0] if idx == 0
        else [0.3, 0.65, 0.95, 1.0])
LSF = [0.125 * (i + 1) for i in range(16)]
PREV = [0.25 * (i + 1) for i in range(16)]
for idx, prev in ((0, []), (1, PREV), (0, [0.0] * 16)):
    rows = interpol_lsf(LSF, prev, idx)
    add("interpol_lsf", f"interpol lsf {idx} prev{len(prev)}",
        lsf=LSF, prev=prev, idx=idx, expected=rows)

for i, v in enumerate(GAIN_RECON_2):
    add("gain_recon", f"gain recon {i}", index=i, expected=v)
for i, v in enumerate(NRG_STEPS):
    add("nrg_step", f"nrg step {i}", index=i, expected=v)
for main, delta in ((0, 0), (10, 3), (84, 22), (0, 22), (84, 98),
                    (42, 11), (1, 21)):
    add("gain_q_2", f"gain q2 {main} {delta}", main=main,
        delta=delta, expected=gain_q_2(main, delta))
for main, step, cbv in ((10, 16686, [100, -200, 300, -400]),
                        (0, 16384, [0, 0, 0, 0]),
                        (84, 19843, [9345, -9345, 420, -420])):
    base = main * step - 0x154000
    add("gain_q_4", f"gain q4 {main}", main=main, step=step,
        cbv=cbv, expected=[base + (c << 4) for c in cbv])
for cnt in (0, 1, 9, 10, 19, 20, 29, 30, 31, 100, 1000):
    add("nrg_bucket", f"nrg bucket {cnt}", cnt=cnt,
        expected=nrg_bucket(cnt))
for gq in (-2000000, -1400000, -8192, -8193, 0, 8192, 100000,
           274172):
    add("nrg_min_offset", f"nrg min offset {gq}", gain_q=gq,
        expected=nrg_min_offset(gq))
add("params_default", "params defaults")


def main() -> int:
    checks_path = CONTRACT / "checks.json"
    existing = json.loads(checks_path.read_text())
    prefix = existing["checks"][:PREFIX]
    assert len(prefix) == PREFIX
    assert prefix[-1]["id"] == "P11-2332", prefix[-1]
    checks = list(prefix)
    for i, case in enumerate(CASES, PREFIX + 1):
        case = dict(case)
        case["id"] = f"P11-{i:04d}"
        checks.append(case)
    fixture = {"contract": "parcel11", "slice": "11f",
               "oracle_commit": PIN, "blood": "0.0.22",
               "cases": checks[PREFIX:]}
    (CONTRACT / "fixtures" / "voip11f.json").write_text(
        json.dumps(fixture, indent=1, sort_keys=True) + "\n")
    doc = dict(existing)
    doc.update(slice="11a+11b+11c+11d+11e+11f", total=len(checks),
               count=len(checks),
               checks=prefix + [
                   {"id": c["id"], "kind": c["kind"],
                    "desc": c["desc"]} for c in checks[PREFIX:]])
    assert doc["checks"][:PREFIX] == prefix
    checks_path.write_text(
        json.dumps(doc, indent=1, sort_keys=True) + "\n")
    lines = (CONTRACT / "checks.md").read_text().splitlines()
    if "## Slice 11f" in lines:
        lines = lines[:lines.index("## Slice 11f")]
    while lines and lines[-1] == "":
        lines.pop()
    lines[0] = ("# Parcel 11 slices 11a+11b+11c+11d+11e+11f "
                "sealed checks")
    lines[2] = (f"{len(checks)} checks (445 in 11a, 544 in 11b, "
                f"511 in 11c, 429 in 11d, 403 in 11e, "
                f"{len(CASES)} in 11f).")
    lines += ["", "## Slice 11f", "",
              f"Total: {len(checks)} "
              f"(appended {len(CASES)} after P11-2332)", ""]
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
                "slice": "11a+11b+11c+11d+11e+11f"}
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
          f"({len(CASES)} appended), {len(files)} manifest entries")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
