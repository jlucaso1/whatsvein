#!/usr/bin/env python3
"""Prove the verifier harness with synthetic inputs it creates itself.

Cases (each runs verify.py as a subprocess against a fresh tree):
  A synthetic contract + candidate that satisfies it  -> PASS (exit 0)
  B empty candidate                                   -> FAIL (exit 1)
  C fixture tampered after sealing                    -> FAIL, sealed checks
                                                         refused (skipped)
  D contract missing entirely                         -> FAIL, clearly named
  E candidate whose own blood test fails              -> FAIL

Work lives under verifier/.work-selftest on the workspace disk (not /tmp).
Exit 0 only if every case matches its expected verdict.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
WORK = HERE / ".work-selftest"

CANDIDATE_LIB = """namespace demo

pub fn greet() -> str {
    "hello from demo\\n"
}

test "greets" {
    assert greet() == "hello from demo\\n"
}
"""

FAILING_LIB = """namespace demo

pub fn greet() -> str {
    "hello from demo\\n"
}

test "greets wrong" {
    assert greet() == "goodbye\\n"
}
"""

SEALED_BLOOD_CHECK = """namespace sealed_check_greet

test "sealed greet matches contract" {
    assert demo.greet() == "hello from demo\\n"
}
"""

SEALED_PY_CHECK = """import os, pathlib, sys
fixture = pathlib.Path(os.environ["FIXTURES_DIR"]) / "expected.txt"
candidate = pathlib.Path(os.environ["CANDIDATE_DIR"]) / "package.blood"
ok = fixture.read_text().strip() == "hello from demo" and candidate.is_file()
print("fixture+ candidate ok" if ok else "mismatch")
sys.exit(0 if ok else 1)
"""


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def seal(contract: Path) -> None:
    entries = {}
    for path in sorted(contract.rglob("*")):
        if path.is_file() and path.name != "MANIFEST.json":
            rel = path.relative_to(contract).as_posix()
            entries[rel] = hashlib.sha256(path.read_bytes()).hexdigest()
    write(contract / "MANIFEST.json", json.dumps(
        {"parcel": "parcel0-selftest", "files": entries,
         "gates": {"max_loc": 1000, "max_tokens": 10000}}, indent=2) + "\n")


def make_tree(name: str, lib: str | None, tamper: bool = False,
              contract: bool = True, companion: bool = False,
              tamper_companion: bool = False) -> tuple[Path, Path]:
    base = WORK / name
    shutil.rmtree(base, ignore_errors=True)
    candidate = base / "candidate"
    sealed = base / "contract"
    if lib is not None:
        write(candidate / "package.blood",
              'Package {\n    name: "demo"\n    version: "0.1.0"\n}\n')
        write(candidate / "lib.blood", lib)
    else:
        candidate.mkdir(parents=True)
    if contract:
        write(sealed / "fixtures" / "expected.txt", "hello from demo\n")
        write(sealed / "checks" / "check_greet.blood", SEALED_BLOOD_CHECK)
        write(sealed / "checks" / "check_fixture.py", SEALED_PY_CHECK)
        seal(sealed)
        if companion:
            lines = []
            for path in sorted(sealed.rglob("*")):
                if path.is_file():
                    rel = path.relative_to(sealed).as_posix()
                    lines.append(
                        f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {rel}")
            write(sealed / "MANIFEST.sha256", "\n".join(lines) + "\n")
            if tamper_companion:
                write(sealed / "MANIFEST.sha256",
                      "\n".join(lines[:-1]) + "\n")
        if tamper:
            write(sealed / "fixtures" / "expected.txt", "tampered\n")
    return sealed, candidate


def run_case(name: str, sealed: Path, candidate: Path,
             expect_verdict: str, expect_exit: int,
             expect_check: tuple[str, str] | None = None) -> bool:
    out = WORK / f"{name}-verdict.json"
    proc = subprocess.run(
        [sys.executable, str(HERE / "verify.py"),
         "--root", str(ROOT), "--contract", str(sealed),
         "--candidate", str(candidate), "--out", str(out),
         "--text-out", str(WORK / f"{name}-verdict.txt")],
        capture_output=True, text=True)
    print(f"--- case {name}: exit={proc.returncode} (expected {expect_exit})")
    print(proc.stdout.strip())
    if proc.stderr.strip():
        print("stderr:", proc.stderr.strip()[-1000:])
    ok = proc.returncode == expect_exit
    try:
        report = json.loads(out.read_text(encoding="utf-8"))
        ok = ok and report["verdict"] == expect_verdict
        if expect_check:
            check_id, status = expect_check
            got = {c["id"]: c["status"] for c in report["checks"]}.get(check_id)
            ok = ok and got == status
            if got != status:
                print(f"    !! {check_id}: got {got}, expected {status}")
    except (OSError, ValueError, KeyError) as exc:
        ok = False
        print(f"    !! verdict JSON unreadable: {exc}")
    print(f"--- case {name}: {'OK' if ok else 'MISMATCH'}")
    return ok


def main() -> int:
    shutil.rmtree(WORK, ignore_errors=True)
    WORK.mkdir(parents=True)
    results = []

    sealed, candidate = make_tree("a-pass", CANDIDATE_LIB)
    results.append(run_case("a-pass", sealed, candidate, "PASS", 0,
                            ("sealed.checks/check_greet.blood", "pass")))

    sealed, candidate = make_tree("b-empty", None)
    results.append(run_case("b-empty-candidate", sealed, candidate, "FAIL", 1,
                            ("candidate.present", "fail")))

    sealed, candidate = make_tree("c-tamper", CANDIDATE_LIB, tamper=True)
    results.append(run_case("c-tampered-fixture", sealed, candidate, "FAIL", 1,
                            ("contract.manifest_hashes", "fail")))

    sealed, candidate = make_tree("d-nocontract", CANDIDATE_LIB, contract=False)
    results.append(run_case("d-missing-contract", sealed, candidate, "FAIL", 1,
                            ("contract.present", "fail")))

    sealed, candidate = make_tree("e-failing", FAILING_LIB)
    results.append(run_case("e-failing-candidate-test", sealed, candidate,
                            "FAIL", 1, ("candidate.blood_test", "fail")))

    sealed, candidate = make_tree("f-companion", CANDIDATE_LIB, companion=True)
    results.append(run_case("f-companion-manifest", sealed, candidate,
                            "PASS", 0, ("contract.manifest_hashes", "pass")))

    sealed, candidate = make_tree("g-companion-tamper", CANDIDATE_LIB,
                                  companion=True, tamper_companion=True)
    results.append(run_case("g-companion-tampered", sealed, candidate,
                            "FAIL", 1, ("contract.manifest_hashes", "fail")))

    print(f"SELFTEST {'PASS' if all(results) else 'FAIL'}: "
          f"{sum(results)}/{len(results)} cases as expected")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
