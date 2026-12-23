#!/usr/bin/env python3
"""Rust oracle baseline for the binary codec (wacore-binary), parcela 0/1.

Runs the oracle's own divan bench (wacore/binary/benches/binary_benchmark.rs)
in release, parses median time + item throughput, counts LOC/tokens with the
verifier's counter (same definitions as for Blood), and writes
bench/baseline.json + bench/baseline.md + bench/raw-divan.txt.

Usage:
  python3 bench/run_baseline.py                 # full binary_benchmark
  python3 bench/run_baseline.py --filter marshal_auto_small   # divan filter
  python3 bench/run_baseline.py --loc-only      # skip cargo, recount only

Per-op cost: benches that batch (256 calls per iteration) report an
ItemsCount throughput; per_item_ns = 1e9 / median_items_per_s. Benches
without a counter run one op per iteration, so median time is per-op.
Both numbers are recorded; compare Blood against per_item_ns (median).
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "verifier"))
import metrics  # noqa: E402

TIME_UNITS_NS = {"ps": 0.001, "ns": 1.0, "µs": 1e3, "us": 1e3, "ms": 1e6, "s": 1e9}
THROUGHPUT_MULT = {"": 1.0, "K": 1e3, "M": 1e6, "G": 1e9, "T": 1e12}
TIME_RE = re.compile(r"([\d]+(?:\.\d+)?)\s*(ps|ns|µs|us|ms|s)\b")
THROUGHPUT_RE = re.compile(r"([\d]+(?:\.\d+)?)\s*([KMGT]?)item/s")
NAME_RE = re.compile(r"^\s*[│├╰─\s]*(bench_[A-Za-z0-9_]+)\b")


def parse_divan(text: str) -> list[dict]:
    """Parse divan's table: name row (fastest|slowest|median|mean times),
    optionally followed by a throughput row in the same column order."""
    results: list[dict] = []
    current: dict | None = None
    for raw_line in text.splitlines():
        line = raw_line.replace("│", "|")
        name_match = NAME_RE.match(raw_line)
        times = TIME_RE.findall(line)
        throughputs = THROUGHPUT_RE.findall(line)
        if name_match and len(times) >= 4:
            cols = [float(v) * TIME_UNITS_NS[u] for v, u in times[:4]]
            current = {"name": name_match.group(1),
                       "fastest_ns": cols[0], "slowest_ns": cols[1],
                       "median_ns": cols[2], "mean_ns": cols[3],
                       "median_items_per_s": None,
                       "per_item_median_ns": cols[2]}
            results.append(current)
        elif current is not None and len(throughputs) >= 3 and not times:
            median_tput = float(throughputs[2][0]) * THROUGHPUT_MULT[throughputs[2][1]]
            current["median_items_per_s"] = median_tput
            if median_tput > 0:
                current["per_item_median_ns"] = 1e9 / median_tput
            current = None
    return results


def loc_report(oracle: Path) -> dict:
    binary = oracle / "wacore" / "binary"
    report = {}
    for sub in ("src", "tests", "benches"):
        report[sub] = metrics.count_tree(binary / sub, (".rs",))
    src = report["src"]
    generated = {k: v for k, v in src["files"].items() if ".generated." in k}
    handwritten_totals = dict(src["totals"])
    handwritten_totals["files"] -= len(generated)
    for entry in generated.values():
        for key in ("lines", "loc", "tokens", "bytes"):
            handwritten_totals[key] -= entry[key]
    report["src_handwritten"] = {"totals": handwritten_totals}
    report["src_generated"] = {
        "totals": {"files": len(generated),
                   **{key: sum(e[key] for e in generated.values())
                      for key in ("lines", "loc", "tokens", "bytes")}},
        "files": generated}
    return report


def git_head(repo: Path) -> str | None:
    proc = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"],
                          capture_output=True, text=True)
    return proc.stdout.strip() or None


def cpu_model() -> str:
    try:
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor() or "unknown"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--oracle", type=Path, default=Path.home() / "workspace" / "whatsapp-rust")
    ap.add_argument("--filter", default=None, help="divan bench name filter (regex)")
    ap.add_argument("--loc-only", action="store_true")
    ap.add_argument("--runs", type=int, default=3,
                    help="bench repetitions; per bench the smallest median "
                         "wins (shared VM: contention only inflates)")
    ap.add_argument("--extra", nargs=argparse.REMAINDER,
                    help="extra args passed to the divan binary after --")
    args = ap.parse_args()
    oracle = args.oracle.resolve()

    env = dict(os.environ)
    cargo_bin = str(Path.home() / ".cargo" / "bin")
    if cargo_bin not in env.get("PATH", ""):
        env["PATH"] = cargo_bin + os.pathsep + env.get("PATH", "")

    def tool_version(argv: list[str]) -> str | None:
        proc = subprocess.run(argv, capture_output=True, text=True, env=env,
                              cwd=str(oracle))
        lines = (proc.stdout or proc.stderr).strip().splitlines()
        return lines[0] if lines else None

    report: dict = {
        "schema": 1,
        "capability": "wacore/binary (wacore-binary codec)",
        "oracle_repo": str(oracle),
        "oracle_commit": git_head(oracle),
        "toolchain": {"cargo": tool_version(["cargo", "--version"]),
                      "rustc": tool_version(["rustc", "--version"])},
        "machine": {"cpu": cpu_model(), "cpus": os.cpu_count(),
                    "os": platform.platform()},
        "profile": "bench (inherits release: opt-level=3, codegen-units=1, panic=abort; lto=thin, debug=1)",
        "loc_tokens": loc_report(oracle),
        "bench": None,
    }

    if not args.loc_only:
        argv = ["cargo", "bench", "-p", "wacore-binary",
                "--bench", "binary_benchmark", "--"]
        if args.filter:
            argv.append(args.filter)
        if args.extra:
            argv.extend(args.extra)
        print("+", " ".join(argv), f"(cwd={oracle}) x{args.runs}", flush=True)
        per_run: list[list[dict]] = []
        for run in range(1, args.runs + 1):
            proc = subprocess.run(argv, cwd=str(oracle), env=env,
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                  text=True)
            (HERE / f"raw-divan-run{run}.txt").write_text(proc.stdout, encoding="utf-8")
            if proc.returncode != 0:
                print(proc.stdout[-3000:])
                print(f"cargo bench failed: exit {proc.returncode}; "
                      f"raw in bench/raw-divan-run{run}.txt", file=sys.stderr)
                return proc.returncode
            parsed = parse_divan(proc.stdout)
            if not parsed:
                print(f"no bench rows parsed in run {run}; "
                      f"see bench/raw-divan-run{run}.txt", file=sys.stderr)
                return 2
            print(f"run {run}: {len(parsed)} benches")
            per_run.append(parsed)
        # Contention on a shared VM only ever inflates timings, so the
        # smallest per-bench median across runs is the least-contended
        # estimate. Every run's median stays in the JSON for audit.
        by_name: dict[str, dict] = {}
        for run_idx, parsed in enumerate(per_run, start=1):
            for row in parsed:
                entry = by_name.setdefault(row["name"], {**row, "source_run": run_idx,
                                                         "per_item_median_ns_runs": []})
                entry["per_item_median_ns_runs"].append(row["per_item_median_ns"])
                if row["per_item_median_ns"] < entry["per_item_median_ns"]:
                    keep = entry["per_item_median_ns_runs"]
                    entry.update(row)
                    entry["source_run"] = run_idx
                    entry["per_item_median_ns_runs"] = keep
        results = [by_name[name] for name in sorted(by_name)]
        report["bench"] = {"command": " ".join(argv), "runs": args.runs,
                           "aggregation": "smallest per-bench median across runs",
                           "results": results}

    (HERE / "baseline.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (HERE / "baseline.md").write_text(render_md(report), encoding="utf-8")
    print(f"wrote {HERE / 'baseline.json'} and {HERE / 'baseline.md'}")
    return 0


def fmt_ns(ns: float) -> str:
    if ns < 1000:
        return f"{ns:.1f} ns"
    if ns < 1e6:
        return f"{ns / 1e3:.2f} µs"
    return f"{ns / 1e6:.2f} ms"


def render_md(report: dict) -> str:
    loc = report["loc_tokens"]
    lines = [
        "# Baseline Rust — codec binary (oráculo)",
        "",
        f"- Oráculo: `{report['oracle_repo']}` @ `{report['oracle_commit']}`",
        f"- Toolchain: {report['toolchain']['cargo']} / {report['toolchain']['rustc']}",
        f"- Máquina: {report['machine']['cpu']}, {report['machine']['cpus']} CPUs, "
        f"{report['machine']['os']}",
        f"- Perfil: {report['profile']}",
        "",
        "## LOC/tokens (contador do verifier, mesmas definições p/ Blood)",
        "",
        "| escopo | arquivos | linhas | LOC | tokens | bytes |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for label, key in (("src (total)", "src"),
                       ("src handwritten (sem *.generated.rs)", "src_handwritten"),
                       ("src generated", "src_generated"),
                       ("tests", "tests"), ("benches", "benches")):
        t = loc[key]["totals"]
        lines.append(f"| {label} | {t['files']} | {t['lines']} | {t['loc']} "
                     f"| {t['tokens']} | {t['bytes']} |")
    lines += ["", "Só `.rs` conta; `src/tokens.json` fica fora. LOC = linhas com "
              "código fora de comentário; tokens = tokens lexicais (ver "
              "`verifier/README.md`).", ""]
    bench = report.get("bench")
    if bench:
        lines += ["## Bench (divan, median)", "",
                  f"Comando: `{bench['command']}` (cwd = oráculo), {bench.get('runs', 1)} "
                  f"execuções, menor mediana por bench (contenção só infla). "
                  "`per-item` = 1e9 / throughput mediano quando o bench agrupa "
                  "256 chamadas/iteração; senão é o tempo mediano da iteração. "
                  "Comparar Blood contra `per-item`.", "",
                  "| bench | per-item median | median (iteração) | mean (iteração) | items/s median |",
                  "|---|---:|---:|---:|---:|"]
        for r in bench["results"]:
            tput = f"{r['median_items_per_s']:,.0f}" if r["median_items_per_s"] else "—"
            lines.append(f"| {r['name']} | {fmt_ns(r['per_item_median_ns'])} "
                         f"| {fmt_ns(r['median_ns'])} | {fmt_ns(r['mean_ns'])} | {tput} |")
        lines.append("")
    else:
        lines += ["## Bench", "", "Não rodado nesta geração (`--loc-only`).", ""]
    lines += ["Método e ressalvas: `bench/README.md`. Saídas cruas: `bench/raw-divan-run*.txt`. "
              "Dados: `bench/baseline.json`.", ""]
    return "\n".join(lines)


if __name__ == "__main__":
    sys.exit(main())
