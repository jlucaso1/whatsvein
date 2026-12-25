#!/usr/bin/env python3
"""Seal parcel 11 slice 11j, append-only after P11-3313.

Cases are computed by models_11j.py independently of the
candidate. The first 3313 checks must stay byte-identical
in id/kind/desc; this script refuses to seal over a
different prefix.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from models_11j import (CASES, PIN, VadState, add, add_pos_sat32,
                        clz32, clz_frac, lin2log, ror32, sat16,
                        sigm_q15, smlabb, smlawb, smulbb, smulwb,
                        smulww, sqrt_approx)

ROOT = Path(__file__).resolve().parents[4]
CONTRACT = ROOT / "contract" / "sealed" / "parcel11"
PREFIX = 3313
SLICES = "11a+11b+11c+11d+11e+11f+11g+11h+11i+11j"

add("constants11j", "mlow vad constants")
for a in (0, 1, -1, 32767, 32768, -32768, -32769, 2147483647,
          -2147483648):
    add("sat16", f"sat16 {a}", a=a, expected=sat16(a))
for a, b in ((65536, 32767), (65536, -32768), (2147483647, 32767),
             (-2147483648, -32768), (123456789, 9876),
             (-987654321, -12345), (0, 32767), (100000, 70000)):
    add("smulwb", f"smulwb {a} {b}", a=a, b=b,
        expected=smulwb(a, b))
    add("smulww", f"smulww {a} {b}", a=a, b=b,
        expected=smulww(a, b))
    add("smulbb", f"smulbb {a} {b}", a=a, b=b,
        expected=smulbb(a, b))
for a, b, c in ((10, 300, 400), (-5, -32768, 32767),
                (2147483647, 32767, 32767), (0, 123456, -789),
                (1000000, -2000000, 30000)):
    add("smlabb", f"smlabb {a} {b} {c}", a=a, b=b, c=c,
        expected=smlabb(a, b, c))
    add("smlawb", f"smlawb {a} {b} {c}", a=a, b=b, c=c,
        expected=smlawb(a, b, c))
for a, b in ((0, 0), (2147483647, 1), (2000000000, 200000000),
             (1073741824, 1073741823), (5, 7)):
    add("add_pos_sat32", f"add pos sat32 {a} {b}", a=a, b=b,
        expected=add_pos_sat32(a, b))
for x in (0, 1, 2, 3, 255, 256, 65535, 2147483647, -1,
          -2147483648, 305419896):
    add("clz32", f"clz32 {x}", a=x, expected=clz32(x))
    lz, frac = clz_frac(x)
    add("clz_frac", f"clz frac {x}", a=x, expected=[lz, frac])
for a, r in ((1, 1), (1, 0), (1, 32), (-2147483648, 1),
             (305419896, 8), (305419896, -8), (-1, 13)):
    add("ror32", f"ror32 {a} {r}", a=a, b=r, expected=ror32(a, r))
for x in (0, 1, 2, 127, 128, 255, 256, 1000, 65536, 1048576,
          2147483647, -1):
    add("lin2log", f"lin2log {x}", a=x, expected=lin2log(x))
    add("sqrt_approx", f"sqrt approx {x}", a=x,
        expected=sqrt_approx(x))
for x in (-1000, -192, -191, -160, -128, -96, -64, -32, -1, 0, 1,
          31, 32, 63, 64, 100, 128, 160, 191, 192, 1000):
    add("sigm_q15", f"sigm q15 {x}", a=x, expected=sigm_q15(x))

add("vad_new", "vad initial state",
    expected=VadState().snapshot())


def make_pcm(kind: str, seed: int, amp: int, length: int):
    out = []
    s = seed & 0xFFFF_FFFF
    for i in range(length):
        if kind == "silence":
            out.append(0)
        elif kind == "alt":
            out.append(amp if i % 2 == 0 else -amp)
        elif kind == "ramp":
            v = ((i % 64) - 32) * amp
            out.append(v // 32 if v >= 0 else -((-v) // 32))
        elif kind == "impulse":
            out.append(amp if i % 80 == 0 else 0)
        elif kind == "steps":
            out.append(amp if (i // 160) % 2 == 0 else -(amp // 2))
        elif kind == "lcg":
            s = (s * 1664525 + 1013904223) & 0xFFFF_FFFF
            out.append(((s >> 16) % (2 * amp + 1)) - amp)
        elif kind == "quiet_lcg":
            s = (s * 1664525 + 1013904223) & 0xFFFF_FFFF
            out.append(((s >> 16) % 41) - 20)
        else:
            raise ValueError(kind)
    return out


def packet_case(desc, sequence, framelen=320, tuning=None):
    """sequence: list of (kind, seed, amp) per packet."""
    st = VadState()
    if tuning:
        for k, v in tuning.items():
            setattr(st, k, v)
    expected = []
    for kind, seed, amp in sequence:
        pcm = make_pcm(kind, seed, amp, 3 * framelen)
        r = st.process_packet(pcm, framelen)
        expected.append({
            "sa_q8": r["sa_q8"],
            "coded": r["coded_as_active_voice"],
            "speech": r["speech_detected"],
        })
    add("vad_packets", desc,
        sequence=[list(x) for x in sequence],
        framelen=framelen, tuning=tuning or {},
        expected=expected, final_state=st.snapshot())


packet_case("vad silence 4 packets",
            [("silence", 0, 0)] * 4)
packet_case("vad quiet noise settles",
            [("quiet_lcg", 7, 0)] * 6)
packet_case("vad loud onset after quiet",
            [("silence", 0, 0)] * 10
            + [("lcg", 99, 9000), ("lcg", 100, 9000)])
packet_case("vad alternating loud then hangover silence",
            [("alt", 0, 12000)] + [("silence", 0, 0)] * 4)
packet_case("vad ramp packets",
            [("ramp", 0, 8000)] * 3)
packet_case("vad impulse packets",
            [("impulse", 0, 20000)] * 3)
packet_case("vad steps packets",
            [("steps", 0, 6000)] * 3)
packet_case("vad lcg sustained adapts",
            [("lcg", 1000 + i, 7000) for i in range(8)])
packet_case("vad mixed levels",
            [("quiet_lcg", 3, 0), ("lcg", 4, 300),
             ("lcg", 5, 3000), ("lcg", 6, 15000),
             ("quiet_lcg", 7, 0), ("silence", 0, 0),
             ("silence", 0, 0), ("silence", 0, 0)])
packet_case("vad framelen 80",
            [("lcg", 42, 9000), ("silence", 0, 0)], framelen=80)
packet_case("vad framelen 160",
            [("alt", 0, 5000), ("ramp", 0, 5000)], framelen=160)
packet_case("vad tuning speed",
            [("lcg", 11, 8000)] * 3,
            tuning={"noise_lvl_update_speed": 50})
packet_case("vad tuning non binariness",
            [("lcg", 12, 8000)] * 3,
            tuning={"non_binariness": 75})
packet_case("vad tuning highpass sharpness",
            [("ramp", 0, 8000)] * 3,
            tuning={"highpass_sharpness": 50})
packet_case("vad hangover zero",
            [("alt", 0, 12000), ("silence", 0, 0),
             ("silence", 0, 0)],
            tuning={"remaining_dtx_hangover": 0, "hangover_ms": 0})
packet_case("vad full scale alternating",
            [("alt", 0, 32767)] * 2)


def main() -> int:
    checks_path = CONTRACT / "checks.json"
    existing = json.loads(checks_path.read_text())
    prefix = existing["checks"][:PREFIX]
    assert len(prefix) == PREFIX
    assert prefix[-1]["id"] == "P11-3313", prefix[-1]
    checks = list(prefix)
    for i, case in enumerate(CASES, PREFIX + 1):
        case = dict(case)
        case["id"] = f"P11-{i:04d}"
        checks.append(case)
    fixture = {"contract": "parcel11", "slice": "11j",
               "oracle_commit": PIN, "blood": "0.0.22",
               "cases": checks[PREFIX:]}
    (CONTRACT / "fixtures" / "voip11j.json").write_text(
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
    if "## Slice 11j" in lines:
        lines = lines[:lines.index("## Slice 11j")]
    while lines and lines[-1] == "":
        lines.pop()
    lines[0] = f"# Parcel 11 slices {SLICES} sealed checks"
    lines[2] = (f"{len(checks)} checks (445 in 11a, 544 in "
                f"11b, 511 in 11c, 429 in 11d, 403 in 11e, "
                f"253 in 11f, 578 in 11g, 67 in 11h, 83 in 11i, "
                f"{len(CASES)} in 11j).")
    lines += ["", "## Slice 11j", "",
              f"Total: {len(checks)} "
              f"(appended {len(CASES)} after P11-3313)", ""]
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
