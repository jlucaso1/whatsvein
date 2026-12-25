#!/usr/bin/env python3
"""Seal parcel 11 slice 11m, append-only after P11-3513.

Cases are computed by models_11n.py independently of the
candidate. The first 3513 checks must stay byte-identical
in id/kind/desc; this script refuses to seal over a
different prefix.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from models_11n import (CASES, LsfState, PIN, RangeDecoder,
                        add, advance_lsf_state, decode_lsf,
                        decode_pulses, mem8_static, split_3537)

ROOT = Path(__file__).resolve().parents[4]
CONTRACT = ROOT / "contract" / "sealed" / "parcel11"
PREFIX = 3558
SLICES = "11a+11b+11c+11d+11e+11f+11g+11h+11i+11j+11k+11l+11m+11n"




def cdf_uniform(n, step):
    return [i * step for i in range(n + 1)]


LSF_TABLES = {
    "lsf_sel": [cdf_uniform(2, 16384), cdf_uniform(2, 8192),
                cdf_uniform(2, 24576)],
    "match1": cdf_uniform(16, 2048),
    "match1_alt": cdf_uniform(16, 1024),
    "match0": cdf_uniform(16, 4096),
    "match0_alt": cdf_uniform(16, 512),
    "stage2": [[[[cdf_uniform(8, 4096) for _k in range(16)]
                 for _g in range(17)] for _c in range(2)]
               for _s in range(2)],
    "extra": cdf_uniform(4, 8192),
}
CC_TABLES = {
    "n_pulse": [cdf_uniform(40, 512), cdf_uniform(40, 256),
                cdf_uniform(40, 1024)],
    "split": [cdf_uniform(total + 1, 256)
              for total in range(1, 81)],
    "runlen_max": [octv * 8 for octv in range(1, 11)],
    "runlen_cmfs": [[cdf_uniform(octv * 8, 64) for _c in range(80)]
                    for octv in range(1, 11)],
}


def make_frame(seed):
    out = bytearray()
    s = seed & 0xFFFF_FFFF
    for _i in range(64):
        s = (s * 1664525 + 1013904223) & 0xFFFF_FFFF
        out.append((s >> 16) & 255)
    return bytes(out)


add("constants11n", "mlow decode constants")
for addr in (0, 0xE898F, 0xE8990, 0xE8991, 0xE8997, 0xE8998,
             0xFFFFFFFF):
    add("mem8_static", f"mem8 static {addr}", a=addr,
        expected=mem8_static(addr))
for seq in ([(0, 1), (1, 1), (2, 0), (0, 0)],
            [(0, 0), (1, 0), (2, 1)]):
    st = LsfState()
    st.prev_gain_idx = 5
    st.prev_lag = 40
    expected = []
    for intf, stage1 in seq:
        advance_lsf_state(st, intf, stage1)
        expected.append(st.snapshot())
    add("advance_lsf", f"advance lsf {seq}",
        sequence=[list(x) for x in seq], expected=expected)


def lsf_case(desc, seed, config, frames):
    dec = RangeDecoder(make_frame(seed))
    st = LsfState()
    expected = []
    for intf, active in frames:
        idx = decode_lsf(dec, LSF_TABLES, st, config, intf, active)
        expected.append({**idx, "state": st.snapshot(),
                         "err": dec.err})
    add("lsf_decode", desc, seed=seed, config=config,
        frames=[list(x) for x in frames], expected=expected)


lsf_case("lsf active packet config0", 7, 0,
         [(0, True), (1, True), (2, True)])
lsf_case("lsf active packet config1", 21, 1,
         [(0, True), (1, True), (2, True)])
lsf_case("lsf inactive frames", 9, 0,
         [(0, False), (1, False), (2, True)])
lsf_case("lsf seed sweep", 12345, 0,
         [(0, True), (1, True), (2, True), (0, True)])


def pulse_case(desc, seed, p2, p3, p4, p6, s1):
    dec = RangeDecoder(make_frame(seed))
    r = decode_pulses(dec, CC_TABLES, p2, p3, p4, p6, s1)
    sparse = [[i, v] for i, v in enumerate(r["pulses"]) if v != 0]
    add("pulse_decode", desc, seed=seed, p2=p2, p3=p3, p4=p4,
        p6=p6, s1=s1,
        expected={"subfr": r["subfr"], "total": r["total"],
                  "sparse": sparse, "err": dec.err})


pulse_case("pulses nb voiced", 11, 320, 4, 1, 0, 1)
pulse_case("pulses nb unvoiced", 12, 320, 4, 1, 0, 0)
pulse_case("pulses wb voiced", 13, 320, 4, 1, 1, 0)
pulse_case("pulses wb s1", 14, 320, 4, 1, 1, 1)
pulse_case("pulses two subframes", 15, 160, 2, 1, 0, 1)
pulse_case("pulses seed sweep", 999, 320, 4, 0, 0, 0)
for count, gran in ((10, 1), (0, 5), (5, 5), (20, 16), (40, 20),
                    (3, 80)):
    dec = RangeDecoder(make_frame(17))
    add("split_3537", f"split {count} {gran}", count=count,
        granularity=gran,
        expected=split_3537(dec, CC_TABLES, count, gran))

def main() -> int:
    checks_path = CONTRACT / "checks.json"
    existing = json.loads(checks_path.read_text())
    prefix = existing["checks"][:PREFIX]
    assert len(prefix) == PREFIX
    assert prefix[-1]["id"] == "P11-3558", prefix[-1]
    checks = list(prefix)
    for i, case in enumerate(CASES, PREFIX + 1):
        case = dict(case)
        case["id"] = f"P11-{i:04d}"
        checks.append(case)
    fixture = {"contract": "parcel11", "slice": "11n",
               "oracle_commit": PIN, "blood": "0.0.22",
               "cases": checks[PREFIX:]}
    (CONTRACT / "fixtures" / "voip11n.json").write_text(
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
    if "## Slice 11n" in lines:
        lines = lines[:lines.index("## Slice 11n")]
    while lines and lines[-1] == "":
        lines.pop()
    lines[0] = f"# Parcel 11 slices {SLICES} sealed checks"
    lines[2] = (f"{len(checks)} checks (445 in 11a, 544 in "
                f"11b, 511 in 11c, 429 in 11d, 403 in 11e, "
                f"253 in 11f, 578 in 11g, 67 in 11h, 83 in 11i, "
                f"140 in 11j, 36 in 11k, "
                f"45 in 11m, {len(CASES)} in 11n).")
    lines += ["", "## Slice 11n", "",
              f"Total: {len(checks)} "
              f"(appended {len(CASES)} after P11-3558)", ""]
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
