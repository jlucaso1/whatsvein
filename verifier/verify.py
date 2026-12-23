#!/usr/bin/env python3
"""Verifier for whatsapp-blood parcels. Pure deterministic code: no model
declares the verdict, this program does, from hashes + exit codes + counts.

Reads a sealed contract (default contract/sealed/parcel0/), verifies its
MANIFEST hashes, runs the candidate (default parcels/parcel0-spike/) against
the sealed checks plus `blood check` / `blood test`, measures LOC/tokens,
and emits a verdict as JSON + text. Exit 0 = PASS, 1 = FAIL, 2 = the
verifier itself could not run.

Contract format (see verifier/README.md for the full spec):
  contract/sealed/parcel0/
    MANIFEST.json | MANIFEST | manifest.json | SHA256SUMS[.txt]
    fixtures/          data for checks (hash-verified, copied to overlay)
    checks/            runnable checks: *.blood, *.py, *.sh, *.json
  A JSON manifest may also list "checks": [relpaths] explicitly and
  "gates": {"max_loc": N, "max_tokens": N}.

Sealed .blood checks run inside a throwaway copy (overlay) of the candidate
so they can reference the candidate's namespaces; the candidate and the
sealed tree are never mutated. The overlay lives under verifier/.work on
the workspace disk, not /tmp (small tmpfs; the Blood store does not fit).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import metrics  # noqa: E402

MANIFEST_NAMES = ("MANIFEST.json", "MANIFEST", "manifest.json", "SHA256SUMS.txt", "SHA256SUMS")
CHECK_SUFFIXES = (".blood", ".py", ".sh", ".json")
IGNORED_CHECK_SUFFIXES = (".md", ".txt")
EXCLUDE_DIRS = frozenset({".blood", ".git", "target", "__pycache__"})
OUTPUT_TAIL = 4000


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def tree_files(root: Path) -> list[Path]:
    if not root.is_dir():
        return []
    out = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(root)
        if any(part in EXCLUDE_DIRS for part in rel.parts):
            continue
        out.append(path)
    return out


def tree_hash(root: Path) -> str | None:
    files = tree_files(root)
    if not root.is_dir():
        return None
    h = hashlib.sha256()
    for path in files:
        rel = path.relative_to(root).as_posix()
        h.update(f"{rel}\0{sha256_file(path)}\n".encode())
    return h.hexdigest()


class Verdict:
    def __init__(self) -> None:
        self.checks: list[dict] = []

    def add(self, check_id: str, status: str, detail: str, **extra) -> bool:
        entry = {"id": check_id, "status": status, "detail": detail}
        entry.update(extra)
        self.checks.append(entry)
        return status == "pass"

    def passed(self, check_id: str) -> bool:
        return any(c["id"] == check_id and c["status"] == "pass" for c in self.checks)


def run_cmd(argv: list[str], cwd: Path, timeout: float,
            env_extra: dict[str, str] | None = None) -> dict:
    """Run a command in its own process group; kill the group on timeout."""
    env = dict(os.environ)
    env["BLOOD_NO_VERDICT_CACHE"] = "1"  # never accept a cached Blood verdict
    env["NO_COLOR"] = "1"
    if env_extra:
        env.update(env_extra)
    start = time.monotonic()
    try:
        proc = subprocess.Popen(
            argv, cwd=str(cwd), env=env, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, text=True, start_new_session=True)
    except OSError as exc:
        return {"exit": None, "output": f"cannot start {argv[0]}: {exc}",
                "duration_ms": 0, "timed_out": False}
    timed_out = False
    try:
        output, _ = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        output, _ = proc.communicate()
    return {"exit": proc.returncode, "output": output or "",
            "duration_ms": round((time.monotonic() - start) * 1000),
            "timed_out": timed_out}


def tail(text: str) -> str:
    text = text.strip()
    return text if len(text) <= OUTPUT_TAIL else "…" + text[-OUTPUT_TAIL:]


def parse_manifest(path: Path) -> tuple[dict[str, str], dict]:
    """Return ({relpath: sha256}, extra) from a JSON or sha256sum manifest."""
    raw = path.read_text(encoding="utf-8")
    if path.suffix == ".json" or raw.lstrip().startswith("{"):
        data = json.loads(raw)
        files = data.get("files", {})
        if isinstance(files, list):
            entries = {e["path"]: e["sha256"] for e in files}
        else:
            entries = dict(files)
        extra = {k: data[k] for k in ("parcel", "checks", "gates") if k in data}
        return entries, extra
    entries = {}
    for line in raw.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        m = re.match(r"^([0-9a-fA-F]{64})\s+\*?(.+)$", line)
        if not m:
            raise ValueError(f"unparseable manifest line: {line!r}")
        entries[m.group(2).strip()] = m.group(1).lower()
    return entries, {}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    here = Path(__file__).resolve().parent
    ap.add_argument("--root", type=Path, default=here.parent,
                    help="whatsapp-blood root (default: parent of verifier/)")
    ap.add_argument("--contract", type=Path, default=None,
                    help="sealed contract dir (default: <root>/contract/sealed/parcel0)")
    ap.add_argument("--candidate", type=Path, default=None,
                    help="candidate dir (default: <root>/parcels/parcel0-spike)")
    ap.add_argument("--blood", type=Path, default=None,
                    help="blood binary (default: <root>/tools/blood-0.0.19/blood)")
    ap.add_argument("--parcel", default="parcel0")
    ap.add_argument("--out", type=Path, default=None, help="verdict JSON path")
    ap.add_argument("--text-out", type=Path, default=None, help="verdict text path")
    ap.add_argument("--timeout", type=float, default=600,
                    help="per-command timeout in seconds (default 600)")
    ap.add_argument("--max-loc", type=int, default=None)
    ap.add_argument("--max-tokens", type=int, default=None)
    ap.add_argument("--allow-unlisted", action="store_true",
                    help="do not fail on sealed files missing from the manifest")
    ap.add_argument("--no-exec", action="store_true",
                    help="hashes + metrics only; exec checks are skipped and "
                         "the verdict cannot PASS")
    ap.add_argument("--keep-work", action="store_true", help="keep the overlay")
    args = ap.parse_args()

    root = args.root.resolve()
    contract = (args.contract or root / "contract" / "sealed" / "parcel0").resolve()
    candidate = (args.candidate or root / "parcels" / "parcel0-spike").resolve()
    blood = (args.blood or root / "tools" / "blood-0.0.19" / "blood").resolve()
    out_json = (args.out or here / "verdict.json").resolve()
    out_text = (args.text_out or here / "verdict.txt").resolve()

    v = Verdict()
    manifest_extra: dict = {}
    manifest_path: Path | None = None
    check_files: list[Path] = []

    # ---- contract presence + manifest hashes -------------------------------
    contract_ok = v.add(
        "contract.present",
        "pass" if contract.is_dir() else "fail",
        f"contract dir {contract}" + ("" if contract.is_dir() else " does not exist"))
    if contract_ok:
        for name in MANIFEST_NAMES:
            if (contract / name).is_file():
                manifest_path = contract / name
                break
        v.add("contract.manifest_present",
              "pass" if manifest_path else "fail",
              f"manifest {manifest_path.name}" if manifest_path
              else f"none of {', '.join(MANIFEST_NAMES)} in {contract}")
    else:
        v.add("contract.manifest_present", "skipped", "no contract dir")

    if manifest_path:
        try:
            entries, manifest_extra = parse_manifest(manifest_path)
            problems = []
            for rel, expected in sorted(entries.items()):
                if rel.startswith("/") or ".." in Path(rel).parts:
                    problems.append(f"{rel}: path escapes contract dir")
                    continue
                target = contract / rel
                if not target.is_file():
                    problems.append(f"{rel}: listed but missing")
                elif sha256_file(target) != expected.lower():
                    problems.append(f"{rel}: sha256 mismatch")
            # MANIFEST.sha256 is the companion seal: it lists every sealed
            # file plus MANIFEST.json itself (the JSON manifest cannot list
            # its own hash, nor the companion's). When present it is
            # verified line by line instead of counting as unsealed.
            companion = contract / "MANIFEST.sha256"
            sealed_names = {manifest_path.name}
            if companion.is_file() and companion != manifest_path:
                sealed_names.add(companion.name)
                try:
                    companion_entries, _ = parse_manifest(companion)
                except (ValueError, KeyError, json.JSONDecodeError) as exc:
                    problems.append(f"MANIFEST.sha256: unparseable: {exc}")
                    companion_entries = {}
                expected_companion = dict(entries)
                expected_companion[manifest_path.name] = sha256_file(manifest_path)
                for rel, expected in sorted(expected_companion.items()):
                    if companion_entries.get(rel) != expected.lower():
                        problems.append(
                            f"MANIFEST.sha256: {rel} missing or hash mismatch")
                for rel in sorted(set(companion_entries) - set(expected_companion)):
                    problems.append(f"MANIFEST.sha256: {rel} listed but not sealed")
            if not args.allow_unlisted:
                listed = set(entries) | sealed_names
                for path in tree_files(contract):
                    rel = path.relative_to(contract).as_posix()
                    if rel not in listed:
                        problems.append(f"{rel}: present but not in manifest (unsealed)")
            v.add("contract.manifest_hashes",
                  "pass" if not problems else "fail",
                  f"{len(entries)} entries verified" if not problems
                  else "; ".join(problems))
        except (ValueError, KeyError, json.JSONDecodeError) as exc:
            v.add("contract.manifest_hashes", "fail", f"manifest unparseable: {exc}")
    else:
        v.add("contract.manifest_hashes", "skipped", "no manifest to verify against")

    # ---- sealed checks discovery -------------------------------------------
    if contract_ok:
        listed_checks = manifest_extra.get("checks")
        if listed_checks:
            check_files = [contract / rel for rel in listed_checks]
        else:
            checks_dir = contract / "checks"
            if checks_dir.is_dir():
                check_files = [p for p in tree_files(checks_dir)
                               if p.suffix not in IGNORED_CHECK_SUFFIXES
                               and p.name != ".gitkeep"]
        runnable = [p for p in check_files if p.suffix in CHECK_SUFFIXES and p.is_file()]
        v.add("contract.checks_present",
              "pass" if runnable else "fail",
              f"{len(runnable)} runnable sealed check(s): "
              + ", ".join(p.relative_to(contract).as_posix() for p in runnable)
              if runnable else
              "no runnable checks (checks/*.blood|*.py|*.sh|*.json, or manifest \"checks\")")
    else:
        v.add("contract.checks_present", "skipped", "no contract dir")

    # ---- candidate presence + metrics --------------------------------------
    blood_sources = [p for p in tree_files(candidate) if p.suffix == ".blood"] \
        if candidate.is_dir() else []
    candidate_ok = candidate.is_dir() and (candidate / "package.blood").is_file() \
        and len(blood_sources) >= 1
    v.add("candidate.present",
          "pass" if candidate_ok else "fail",
          f"{candidate}: package.blood + {len(blood_sources)} .blood file(s)"
          if candidate_ok else
          f"{candidate}: missing dir, package.blood, or .blood sources "
          f"(dir={candidate.is_dir()}, sources={len(blood_sources)})")

    candidate_metrics = metrics.count_tree(candidate, (".blood",)) \
        if candidate.is_dir() else {"totals": {"files": 0, "lines": 0, "loc": 0,
                                               "tokens": 0, "bytes": 0}, "files": {}}
    totals = candidate_metrics["totals"]
    gates = dict(manifest_extra.get("gates") or {})
    if args.max_loc is not None:
        gates["max_loc"] = args.max_loc
    if args.max_tokens is not None:
        gates["max_tokens"] = args.max_tokens
    if "max_loc" in gates:
        v.add("metrics.loc_gate",
              "pass" if totals["loc"] <= gates["max_loc"] else "fail",
              f"loc={totals['loc']} max={gates['max_loc']}")
    if "max_tokens" in gates:
        v.add("metrics.tokens_gate",
              "pass" if totals["tokens"] <= gates["max_tokens"] else "fail",
              f"tokens={totals['tokens']} max={gates['max_tokens']}")

    # ---- execution ----------------------------------------------------------
    # Sealed checks only run on a contract whose hashes verified: running
    # tampered/unsealed checks would produce a meaningless verdict.
    sealed_ok = v.passed("contract.manifest_hashes") and v.passed("contract.checks_present")
    exec_ids = ["candidate.blood_check", "candidate.blood_test"] + \
        [f"sealed.{p.relative_to(contract).as_posix()}" for p in check_files] \
        if contract_ok else ["candidate.blood_check", "candidate.blood_test"]

    if args.no_exec:
        for check_id in exec_ids:
            v.add(check_id, "skipped", "--no-exec: not run, verdict cannot PASS")
    elif not candidate_ok:
        for check_id in exec_ids:
            v.add(check_id, "skipped", "candidate missing or empty")
    elif not blood.is_file():
        for check_id in exec_ids:
            v.add(check_id, "fail", f"blood binary not found: {blood}")
    else:
        work = here / ".work" / f"run-{os.getpid()}"
        overlay = work / "overlay"
        try:
            shutil.rmtree(work, ignore_errors=True)
            shutil.copytree(candidate, overlay,
                            ignore=shutil.ignore_patterns(*EXCLUDE_DIRS))

            result = run_cmd([str(blood), "check"], overlay, args.timeout)
            v.add("candidate.blood_check",
                  "pass" if result["exit"] == 0 and not result["timed_out"] else "fail",
                  f"blood check exit={result['exit']}"
                  + (" (timeout)" if result["timed_out"] else ""),
                  duration_ms=result["duration_ms"], output=tail(result["output"]))

            result = run_cmd([str(blood), "test"], overlay, args.timeout)
            m = re.search(r"passed=(\d+) failed=(\d+) skipped=(\d+) refused=(\d+)",
                          result["output"])
            test_ok = result["exit"] == 0 and not result["timed_out"] and m \
                and int(m.group(2)) == 0 and int(m.group(4)) == 0
            v.add("candidate.blood_test",
                  "pass" if test_ok else "fail",
                  f"blood test exit={result['exit']}"
                  + (f" passed={m.group(1)} failed={m.group(2)} "
                     f"skipped={m.group(3)} refused={m.group(4)}" if m
                     else " (no test summary in output)"),
                  duration_ms=result["duration_ms"], output=tail(result["output"]))

            if check_files and not sealed_ok:
                for path in check_files:
                    v.add(f"sealed.{path.relative_to(contract).as_posix()}", "skipped",
                          "contract hashes/checks not verified; refusing to run")
            elif check_files:
                fixtures = contract / "fixtures"
                if fixtures.is_dir():
                    shutil.copytree(fixtures, overlay / "sealed_fixtures",
                                    ignore=shutil.ignore_patterns(*EXCLUDE_DIRS))
                env = {"CANDIDATE_DIR": str(candidate), "CONTRACT_DIR": str(contract),
                       "FIXTURES_DIR": str(fixtures), "BLOOD_BIN": str(blood),
                       "OVERLAY_DIR": str(overlay)}
                for path in check_files:
                    rel = path.relative_to(contract).as_posix()
                    check_id = f"sealed.{rel}"
                    if not path.is_file():
                        v.add(check_id, "fail", "listed check file missing")
                        continue
                    if path.suffix == ".blood":
                        dest_name = rel.replace("/", "__")
                        dest = overlay / "sealed_checks" / dest_name
                        dest.parent.mkdir(exist_ok=True)
                        shutil.copyfile(path, dest)
                        result = run_cmd([str(blood), "test", f"sealed_checks/{dest_name}"],
                                         overlay, args.timeout, env)
                        m = re.search(
                            r"passed=(\d+) failed=(\d+) skipped=(\d+) refused=(\d+)",
                            result["output"])
                        ok = result["exit"] == 0 and not result["timed_out"] and m \
                            and int(m.group(1)) >= 1 and int(m.group(2)) == 0 \
                            and int(m.group(4)) == 0
                        detail = (f"blood test {rel} exit={result['exit']}"
                                  + (f" passed={m.group(1)} failed={m.group(2)} "
                                     f"refused={m.group(4)}" if m
                                     else " (no test summary; zero tests is a failure)"))
                    elif path.suffix in (".py", ".sh"):
                        argv = [sys.executable, str(path)] if path.suffix == ".py" \
                            else ["bash", str(path)]
                        result = run_cmd(argv, overlay, args.timeout, env)
                        ok = result["exit"] == 0 and not result["timed_out"]
                        detail = f"{argv[0]} {rel} exit={result['exit']}"
                    elif path.suffix == ".json":
                        try:
                            spec = json.loads(path.read_text(encoding="utf-8"))
                            subs = {"{candidate}": str(candidate),
                                    "{contract}": str(contract),
                                    "{fixtures}": str(fixtures),
                                    "{blood}": str(blood), "{overlay}": str(overlay)}
                            argv = [subs.get(a, a) for a in spec["argv"]]
                            result = run_cmd(argv, overlay,
                                             float(spec.get("timeout_s", args.timeout)), env)
                            ok = result["exit"] == int(spec.get("expect_exit", 0)) \
                                and not result["timed_out"]
                            needle = spec.get("expect_stdout_contains")
                            if needle and needle not in result["output"]:
                                ok = False
                            detail = f"{' '.join(argv)} exit={result['exit']}"
                        except (ValueError, KeyError, TypeError) as exc:
                            v.add(check_id, "fail", f"bad JSON check spec: {exc}")
                            continue
                    else:
                        v.add(check_id, "fail",
                              f"unsupported check type {path.suffix!r} "
                              f"(supported: {', '.join(CHECK_SUFFIXES)})")
                        continue
                    if result["timed_out"]:
                        detail += " (timeout)"
                    v.add(check_id, "pass" if ok else "fail", detail,
                          duration_ms=result["duration_ms"],
                          output=tail(result["output"]))
        finally:
            if not args.keep_work:
                shutil.rmtree(work, ignore_errors=True)

    # ---- verdict ------------------------------------------------------------
    summary = {status: sum(1 for c in v.checks if c["status"] == status)
               for status in ("pass", "fail", "skipped")}
    summary["total"] = len(v.checks)
    verdict = "PASS" if summary["fail"] == 0 and summary["skipped"] == 0 \
        and summary["pass"] > 0 else "FAIL"

    blood_version = None
    if blood.is_file():
        probe = run_cmd([str(blood), "-V"], root, 30)
        blood_version = (probe["output"].strip().splitlines() or [None])[0]

    report = {
        "schema": 1,
        "parcel": manifest_extra.get("parcel", args.parcel),
        "verdict": verdict,
        "summary": summary,
        "checks": v.checks,
        "metrics": {"candidate_blood": candidate_metrics},
        "inputs": {
            "contract_dir": str(contract),
            "candidate_dir": str(candidate),
            "contract_tree_sha256": tree_hash(contract),
            "candidate_tree_sha256": tree_hash(candidate),
            "manifest": manifest_path.name if manifest_path else None,
            "manifest_sha256": sha256_file(manifest_path) if manifest_path else None,
            "blood": str(blood),
            "blood_version": blood_version,
        },
    }

    lines = [f"VERDICT {verdict}  parcel={report['parcel']}  "
             f"pass={summary['pass']} fail={summary['fail']} "
             f"skipped={summary['skipped']} total={summary['total']}"]
    for check in v.checks:
        mark = {"pass": "PASS", "fail": "FAIL", "skipped": "SKIP"}[check["status"]]
        lines.append(f"[{mark}] {check['id']}: {check['detail']}")
    lines.append(f"metrics candidate .blood: files={totals['files']} "
                 f"lines={totals['lines']} loc={totals['loc']} "
                 f"tokens={totals['tokens']} bytes={totals['bytes']}")
    lines.append(f"inputs contract_tree={report['inputs']['contract_tree_sha256']} "
                 f"candidate_tree={report['inputs']['candidate_tree_sha256']} "
                 f"blood={blood_version}")
    text = "\n".join(lines) + "\n"

    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n",
                        encoding="utf-8")
    out_text.write_text(text, encoding="utf-8")
    sys.stdout.write(text)
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:  # verifier bug: distinct exit, never a PASS
        print(f"VERIFIER ERROR: {exc!r}", file=sys.stderr)
        sys.exit(2)
