#!/usr/bin/env python3
"""Run blood check, blood test, and the verifier for each parcel.

Exit 1 only for a failure that tools/known_failures.txt does not list. Test
counts and verifier metrics go to stdout and to $GITHUB_STEP_SUMMARY when set.
Blood 0.0.22 has no coverage report, so counts and metrics are the report.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

TEST_SUMMARY = re.compile(r"passed=(\d+) failed=(\d+) skipped=(\d+) refused=(\d+)")
SEALED_NAME = re.compile(r"^(parcel\d+)(?:-|$)")
OUTPUT_TAIL = 3000


def parcel_dirs(root: Path) -> list[Path]:
    base = root / "parcels"
    if not base.is_dir():
        return []
    return [p for p in sorted(base.iterdir())
            if p.is_dir() and (p / "package.blood").is_file()]


def sealed_name(parcel: str) -> str | None:
    m = SEALED_NAME.match(parcel)
    return m.group(1) if m else None


def load_known_failures(path: Path) -> set[tuple[str, str]]:
    known: set[tuple[str, str]] = set()
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.split("#", 1)[0].strip()
            if line:
                parcel, stage = line.split()
                known.add((parcel, stage))
    return known


def run(argv: list[str], cwd: Path, timeout: float) -> dict:
    env = dict(os.environ)
    env["BLOOD_NO_VERDICT_CACHE"] = "1"
    env["NO_COLOR"] = "1"
    try:
        proc = subprocess.run(argv, cwd=str(cwd), env=env, capture_output=True,
                              text=True, timeout=timeout)
        return {"exit": proc.returncode, "output": proc.stdout + proc.stderr}
    except subprocess.TimeoutExpired as exc:
        out = exc.stdout.decode() if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        return {"exit": None, "output": out + "\ntimeout"}
    except OSError as exc:
        return {"exit": None, "output": f"cannot start {argv[0]}: {exc}"}


def tail(text: str) -> str:
    text = text.strip()
    return text if len(text) <= OUTPUT_TAIL else "..." + text[-OUTPUT_TAIL:]


def blood_test_stage(blood: Path, parcel_dir: Path, timeout: float) -> dict:
    result = run([str(blood), "test"], parcel_dir, timeout)
    m = TEST_SUMMARY.search(result["output"])
    counts = None
    if m:
        counts = {"passed": int(m.group(1)), "failed": int(m.group(2)),
                  "skipped": int(m.group(3)), "refused": int(m.group(4))}
    ok = result["exit"] == 0 and counts is not None \
        and counts["failed"] == 0 and counts["refused"] == 0
    return {"ok": ok, "exit": result["exit"], "counts": counts,
            "output": result["output"]}


def verifier_stage(root: Path, blood: Path, parcel_dir: Path,
                   timeout: float) -> dict:
    name = sealed_name(parcel_dir.name)
    contract = root / "contract" / "sealed" / name if name else None
    if contract is None or not contract.is_dir():
        return {"ok": True, "skipped": True, "detail": "no sealed contract"}
    work = root / "verifier" / ".work"
    work.mkdir(parents=True, exist_ok=True)
    out_json = work / f"ci-{parcel_dir.name}.json"
    out_text = work / f"ci-{parcel_dir.name}.txt"
    argv = [sys.executable, str(root / "verifier" / "verify.py"),
            "--root", str(root), "--contract", str(contract),
            "--candidate", str(parcel_dir), "--parcel", name,
            "--blood", str(blood), "--timeout", str(int(timeout)),
            "--out", str(out_json), "--text-out", str(out_text)]
    result = run(argv, root, timeout + 120)
    metrics = None
    if out_json.is_file():
        try:
            report = json.loads(out_json.read_text(encoding="utf-8"))
            metrics = report.get("metrics", {}).get("candidate_blood", {}).get("totals")
        except (ValueError, KeyError):
            metrics = None
    return {"ok": result["exit"] == 0, "skipped": False,
            "exit": result["exit"], "metrics": metrics, "output": result["output"]}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    here = Path(__file__).resolve().parent
    ap.add_argument("--root", type=Path, default=here.parent)
    ap.add_argument("--parcel", default=None, help="one parcel dir name (default: all)")
    ap.add_argument("--blood", type=Path, default=None)
    ap.add_argument("--timeout", type=float, default=600,
                    help="per-command timeout in seconds (default 600)")
    args = ap.parse_args()

    root = args.root.resolve()
    blood = args.blood or root / "tools" / "blood-0.0.22" / "blood"
    if not blood.is_file():
        found = shutil.which("blood")
        blood = Path(found) if found else blood
    if not blood.is_file():
        print(f"blood binary not found: {blood}", file=sys.stderr)
        return 2

    parcels = parcel_dirs(root)
    if args.parcel:
        parcels = [p for p in parcels if p.name == args.parcel]
    if not parcels:
        print("no parcels found", file=sys.stderr)
        return 2

    known = load_known_failures(root / "tools" / "known_failures.txt")
    rows: list[str] = []
    notes: list[str] = []
    hard_failures: list[str] = []

    for parcel_dir in parcels:
        stages: dict[str, dict] = {}
        if (parcel_dir / "package.lock").is_file():
            # Official Blood packages pinned by package.lock need a
            # fetch into the package cache before check can load
            # them on a cold cache.
            fetch = run([str(blood), "pkg", "fetch"], parcel_dir,
                        args.timeout)
            stages["pkg_fetch"] = {
                "ok": fetch["exit"] == 0, "exit": fetch["exit"],
                "output": fetch["output"]}
        check = run([str(blood), "check"], parcel_dir, args.timeout)
        stages["check"] = {"ok": check["exit"] == 0, "exit": check["exit"],
                           "output": check["output"]}
        stages["test"] = blood_test_stage(blood, parcel_dir, args.timeout)
        stages["verifier"] = verifier_stage(root, blood, parcel_dir, args.timeout)

        for stage, info in stages.items():
            label = f"{parcel_dir.name} {stage}"
            if info.get("skipped"):
                notes.append(f"{label}: skipped ({info['detail']})")
                continue
            if info["ok"]:
                if (parcel_dir.name, stage) in known:
                    notes.append(f"{label}: now passes, remove it from tools/known_failures.txt")
                continue
            if (parcel_dir.name, stage) in known:
                notes.append(f"{label}: known failure, still run (see tools/known_failures.txt)")
            else:
                hard_failures.append(label)
            print(f"--- {label} failed, exit={info.get('exit')}")
            print(tail(info.get("output", "")))

        test_counts = stages["test"].get("counts") or {}
        totals = stages["verifier"].get("metrics") or {}
        rows.append(
            f"| {parcel_dir.name} "
            f"| {'pass' if stages['check']['ok'] else 'fail'} "
            f"| passed={test_counts.get('passed', '?')} failed={test_counts.get('failed', '?')} "
            f"refused={test_counts.get('refused', '?')} "
            f"| {'skipped' if stages['verifier'].get('skipped') else 'pass' if stages['verifier']['ok'] else 'fail'} "
            f"| files={totals.get('files', '?')} lines={totals.get('lines', '?')} "
            f"loc={totals.get('loc', '?')} tokens={totals.get('tokens', '?')} |")

    for note in notes:
        print(f"NOTE {note}")
    for label in hard_failures:
        print(f"FAIL {label}")

    table = "\n".join(
        ["| Parcel | blood check | blood test | verifier | candidate .blood metrics |",
         "|---|---|---|---|---|"] + rows)
    print(table)
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as fh:
            fh.write(table + "\n\n")
            for note in notes:
                fh.write(f"{note}\n")

    if hard_failures:
        print(f"CI PARCELS FAIL: {', '.join(hard_failures)}")
        return 1
    print("CI PARCELS PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
