#!/usr/bin/env python3
"""Sealed-check dispatcher for parcel 11 slices 11a, 11b, 11c, 11d, 11e, 11f, 11g, 11h, 11i, 11j, 11k, 11l, 11m, 11n, 11o, 11p, 11q, 11r, 11s, 11t, 11u, 11v and 11w.

11a checks are the first 445 entries of checks.json; its runner
reads checks.json, so it gets a filtered contract view. The 11b, 11c,
11d, 11e, 11f, 11g, 11h, 11i, 11j, 11k, 11l, 11m, 11n, 11o, 11p, 11q, 11r, 11s, 11t, 11u, 11v and 11w runners read their fixtures directly. Exit 0 iff all pass.
"""
from __future__ import annotations
import json, os, shutil, subprocess, sys, tempfile
from pathlib import Path

def main() -> int:
    here = Path(__file__).resolve().parent
    contract = Path(os.environ.get("CONTRACT_DIR", here.parent))
    data = json.loads((contract / "checks.json").read_text())
    checks = data["checks"]
    assert len(checks) == 4106, len(checks)
    with tempfile.TemporaryDirectory() as tmp:
        view = Path(tmp) / "parcel11"
        shutil.copytree(contract, view)
        sub = dict(data, count=445, total=445, checks=checks[:445])
        (view / "checks.json").write_text(json.dumps(sub, indent=1, sort_keys=True) + "\n")
        env = dict(os.environ, CONTRACT_DIR=str(view))
        r = subprocess.run([sys.executable, str(here / "run_11a.py")], env=env)
        if r.returncode != 0:
            return r.returncode
    for runner in ("run_11b.py", "run_11c.py", "run_11d.py", "run_11e.py", "run_11f.py", "run_11g.py", "run_11h.py", "run_11i.py", "run_11j.py", "run_11k.py", "run_11l.py", "run_11m.py", "run_11n.py", "run_11o.py", "run_11p.py", "run_11q.py", "run_11r.py", "run_11s.py", "run_11t.py", "run_11u.py", "run_11v.py", "run_11w.py", "run_11x.py", "run_11y.py", "run_11z.py", "run_11aa.py", "run_11ab.py", "run_11ac.py", "run_11ad.py", "run_11ae.py", "run_11af.py", "run_11tb.py", "run_11ag.py", "run_11ah.py", "run_11ai.py", "run_11aj.py", "run_11ak.py", "run_11al.py", "run_11am.py", "run_11an.py", "run_11ao.py", "run_11ap.py", "run_11aq.py", "run_11ar.py", "run_11as.py", "run_11at.py", "run_11au.py", "run_11av.py", "run_11aw.py", "run_11ax.py", "run_11ay.py"):
        r = subprocess.run([sys.executable, str(here / runner)], env=dict(os.environ))
        if r.returncode != 0:
            return r.returncode
    print("sealed parcel11 11a+11b+11c+11d+11e+11f+11g+11h+11i+11j+11k+11l+11m+11n+11o+11p+11q+11r+11s+11t+11u+11v+11w+11x+11y+11z+11aa+11ab+11ac+11ad+11ae+11af+11tb+11ag+11ah+11ai+11aj+11ak+11al+11am+11an+11ao+11ap+11aq+11ar+11as+11at+11au+11av+11aw+11ax+11ay: 4106 checks passed")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
