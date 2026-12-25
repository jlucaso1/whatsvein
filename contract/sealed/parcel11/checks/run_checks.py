#!/usr/bin/env python3
"""Sealed-check dispatcher for parcel 11 slices 11a and 11b.

11a checks are the first 445 entries of checks.json; its runner
reads checks.json, so it gets a filtered contract view. The 11b
runner reads its fixture directly. Exit 0 iff both pass.
"""
from __future__ import annotations
import json, os, shutil, subprocess, sys, tempfile
from pathlib import Path

def main() -> int:
    here = Path(__file__).resolve().parent
    contract = Path(os.environ.get("CONTRACT_DIR", here.parent))
    data = json.loads((contract / "checks.json").read_text())
    checks = data["checks"]
    assert len(checks) == 989, len(checks)
    with tempfile.TemporaryDirectory() as tmp:
        view = Path(tmp) / "parcel11"
        shutil.copytree(contract, view)
        sub = dict(data, count=445, total=445, checks=checks[:445])
        (view / "checks.json").write_text(json.dumps(sub, indent=1, sort_keys=True) + "\n")
        env = dict(os.environ, CONTRACT_DIR=str(view))
        r = subprocess.run([sys.executable, str(here / "run_11a.py")], env=env)
        if r.returncode != 0:
            return r.returncode
    r = subprocess.run([sys.executable, str(here / "run_11b.py")], env=dict(os.environ))
    if r.returncode != 0:
        return r.returncode
    print("sealed parcel11 11a+11b: 989 checks passed")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
