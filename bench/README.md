# Rust baseline

Reference numbers from the Rust oracle `wacore/binary` bench. Compare Blood results against the `per-item` median.

```bash
python3 bench/run_baseline.py
python3 bench/run_baseline.py --loc-only
python3 bench/run_baseline.py --filter unmarshal
```

The script runs `cargo bench -p wacore-binary --bench binary_benchmark` in the oracle checkout. Use `--oracle DIR` to set it.

It writes `baseline.json`, `baseline.md`, and `raw-divan-run*.txt`. LOC and token counts use `verifier/metrics.py`, the same counter as for Blood.

Use medians. On a shared machine, rerun both sides in the same window before judging a regression.
