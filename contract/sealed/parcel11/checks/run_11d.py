#!/usr/bin/env python3
"""Sealed-check runner for parcel 11 slice 11d.

Generates one Blood harness with exactly one test per check
in the sealed fixture, executing the candidate in the
verifier overlay, then runs `blood test` on it. Exit 0 iff
all pass.

Env (set by verifier/verify.py): CONTRACT_DIR, OVERLAY_DIR,
BLOOD_BIN. Defaults allow running by hand from the repo root.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path


def main() -> int:
    root = Path(__file__).resolve().parents[4]
    contract = Path(os.environ.get(
        "CONTRACT_DIR", root / "contract" / "sealed" / "parcel11"))
    overlay = Path(os.environ.get(
        "OVERLAY_DIR", root / "parcels" / "parcel11-voip"))
    blood = os.environ.get(
        "BLOOD_BIN",
        str(root / "tools" / "blood-0.0.22" / "blood"))
    if not Path(blood).is_file():
        blood = str(Path.home() / "workspace" / "whatsvein-work"
                    / "tools" / "blood-0.0.22" / "blood")
    fixture = json.loads(
        (contract / "fixtures" / "voip11d.json").read_text())
    cases = fixture["cases"]
    env = dict(os.environ)
    env["BLOOD_NO_VERDICT_CACHE"] = "1"
    env["NO_COLOR"] = "1"
    # Chunked: one huge harness exceeds Blood resolve depth.
    chunk = 68
    total_passed = 0
    for start in range(0, len(cases), chunk):
        name = f"sealed_11d_tests_{start // chunk}.blood"
        parts = [f"namespace parcel11_voip.sealed11d{start // chunk}\n"]
        for case in cases[start:start + chunk]:
            body = "\n".join(
                "    " + line if line else line
                for line in case["body"])
            parts.append(
                f'test "{case["id"]} {case["kind"]}" {{\n'
                f"{body}\n}}\n")
        (overlay / name).write_text("\n".join(parts))
        result = subprocess.run(
            [blood, "test", name], cwd=overlay, env=env,
            capture_output=True, text=True, timeout=900)
        sys.stdout.write(result.stdout)
        sys.stderr.write(result.stderr)
        if result.returncode != 0:
            return 1
        want = min(chunk, len(cases) - start)
        if f"passed={want}" not in result.stdout:
            print(f"expected {want} passed in {name}",
                  file=sys.stderr)
            return 1
        total_passed += want
    if total_passed != len(cases):
        return 1
    print(f"sealed parcel11 11d: {len(cases)} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
