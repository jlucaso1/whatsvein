#!/usr/bin/env python3
"""Seal parcel 11 slice 11s, append-only after P11-3629.

Cases are computed by models_11s.py independently of the
candidate. The first 3629 checks must stay byte-identical
in id/kind/desc; this script refuses to seal over a
different prefix.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from models_11s import (
    CASES, PIN, add, get_maxi_k, lsf_min_dist, lsf_quant,
    lsf_quant_cond, lsf_weights_laroia,
    lsf_weights_spectral, synthetic_cb,
)

ROOT = Path(__file__).resolve().parents[4]
CONTRACT = ROOT / "contract" / "sealed" / "parcel11"
PREFIX = 3629
SLICES = ("11a+11b+11c+11d+11e+11f+11g+11h+11i+11j+11k"
          "+11l+11m+11n+11o+11p+11q+11r+11s")

CB = synthetic_cb()
A = [1.0, -0.5, 0.25] + [0.0] * 14
NLSF = [0.15 + 0.17 * i for i in range(16)]
NLSF2 = [0.08 + 0.13 * i + (0.02 if i % 3 == 0 else 0.0)
         for i in range(16)]

add("constants11s", "mlow lsf quantizer constants")
add("primitives11s", "lsf quantizer primitives",
    maxi_in=[0.5, 2.0, 2.0, -1.0, 0.5],
    maxi_k=4,
    maxi_out=get_maxi_k([0.5, 2.0, 2.0, -1.0, 0.5], 4),
    spectral_out=lsf_weights_spectral(A, NLSF),
    laroia_out=lsf_weights_laroia(NLSF),
    tight_in=[0.1, 0.105, 0.11] + [0.3 + 0.15 * i
                                   for i in range(13)],
    tight_out=lsf_min_dist(
        [0.1, 0.105, 0.11] + [0.3 + 0.15 * i
                              for i in range(13)],
        [0.05] * 17))
for desc, voiced, lr, rd, surv, nlsf in [
        ("quant voiced hr", 1, 0, 1.0, 4, NLSF),
        ("quant unvoiced lr", 0, 1, 0.5, 3, NLSF),
        ("quant voiced lr surv8", 1, 1, 2.0, 8, NLSF2),
        ("quant unvoiced hr surv1", 0, 0, 1.0, 1, NLSF2),
        ("quant rd zero", 1, 0, 0.0, 4, NLSF)]:
    add("quant", desc, voiced=voiced, low_rate=lr,
        rd_w_adj=rd, surv=surv, nlsf=nlsf,
        expected=lsf_quant(CB, A, nlsf, voiced, lr, rd, surv))
for desc, voiced, lr, rd, surv in [
        ("quant cond voiced", 1, 0, 1.0, 4),
        ("quant cond unvoiced lr", 0, 1, 1.5, 6)]:
    add("quant_cond", desc, voiced=voiced, low_rate=lr,
        rd_w_adj=rd, surv=surv, nlsf=NLSF, prev=NLSF2,
        expected=lsf_quant_cond(CB, A, NLSF, NLSF2, voiced,
                                lr, rd, surv))


def main() -> int:
    checks_path = CONTRACT / "checks.json"
    existing = json.loads(checks_path.read_text())
    prefix = existing["checks"][:PREFIX]
    assert len(prefix) == PREFIX
    assert prefix[-1]["id"] == "P11-3629", prefix[-1]
    checks = list(prefix)
    for i, case in enumerate(CASES, PREFIX + 1):
        case = dict(case)
        case["id"] = f"P11-{i:04d}"
        checks.append(case)
    fixture = {"contract": "parcel11", "slice": "11s",
               "oracle_commit": PIN, "blood": "0.0.22",
               "cases": checks[PREFIX:]}
    (CONTRACT / "fixtures" / "voip11s.json").write_text(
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
    if "## Slice 11s" in lines:
        lines = lines[:lines.index("## Slice 11s")]
    while lines and lines[-1] == "":
        lines.pop()
    lines[0] = f"# Parcel 11 slices {SLICES} sealed checks"
    lines[2] = (f"{len(checks)} checks (445 in 11a, 544 in "
                f"11b, 511 in 11c, 429 in 11d, 403 in 11e, "
                f"253 in 11f, 578 in 11g, 67 in 11h, 83 in 11i, "
                f"140 in 11j, 36 in 11k, 24 in 11l, 45 in 11m, "
                f"26 in 11n, 13 in 11o, 15 in 11p, "
                f"10 in 11q, 7 in 11r, {len(CASES)} in 11s).")
    lines += ["", "## Slice 11s", "",
              f"Total: {len(checks)} "
              f"(appended {len(CASES)} after P11-3629)", ""]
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
