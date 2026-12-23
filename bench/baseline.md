# Baseline Rust — codec binary (oráculo)

- Oráculo: `/home/hatch/workspace/whatsapp-rust` @ `3c7875effacf5bb2f584f55471f21f4dcb32b895`
- Toolchain: cargo 1.100.0 (3acc79c0c 2026-11-05) / rustc 1.100.0 (0ef1bc386 2026-11-09)
- Máquina: AMD EPYC 9D25 126-Core Processor, 4 CPUs, Linux-7.0.0-58-generic-x86_64-with-glibc2.39
- Perfil: bench (inherits release: opt-level=3, codegen-units=1, panic=abort; lto=thin, debug=1)

## LOC/tokens (contador do verifier, mesmas definições p/ Blood)

| escopo | arquivos | linhas | LOC | tokens | bytes |
|---|---:|---:|---:|---:|---:|
| src (total) | 16 | 13890 | 10994 | 115779 | 544660 |
| src handwritten (sem *.generated.rs) | 15 | 11592 | 8699 | 70402 | 420427 |
| src generated | 1 | 2298 | 2295 | 45377 | 124233 |
| tests | 7 | 942 | 640 | 4936 | 36547 |
| benches | 3 | 1065 | 786 | 5835 | 40021 |

Só `.rs` conta; `src/tokens.json` fica fora. LOC = linhas com código fora de comentário; tokens = tokens lexicais (ver `verifier/README.md`).

## Bench (divan, median)

Comando: `cargo bench -p wacore-binary --bench binary_benchmark --` (cwd = oráculo), 3 execuções, menor mediana por bench (contenção só infla). `per-item` = 1e9 / throughput mediano quando o bench agrupa 256 chamadas/iteração; senão é o tempo mediano da iteração. Comparar Blood contra `per-item`.

| bench | per-item median | median (iteração) | mean (iteração) | items/s median |
|---|---:|---:|---:|---:|
| bench_attr_parser | 425.2 ns | 108.80 µs | 1.64 ms | 2,352,000 |
| bench_get_children_by_tag | 681.2 ns | 174.30 µs | 919.20 µs | 1,468,000 |
| bench_jid_to_owned_access | 896.1 ns | 229.20 µs | 1.10 ms | 1,116,000 |
| bench_marshal_auto_huge_bytes | 167.70 µs | 167.70 µs | 1.03 ms | — |
| bench_marshal_auto_large | 1.56 µs | 398.30 µs | 2.93 ms | 642,600 |
| bench_marshal_auto_long_string | 249.4 ns | 63.83 µs | 943.90 µs | 4,010,000 |
| bench_marshal_auto_many_children | 253.60 µs | 253.60 µs | 1.11 ms | — |
| bench_marshal_auto_small | 166.0 ns | 42.48 µs | 575.60 µs | 6,025,000 |
| bench_marshal_exact_large | 2.44 µs | 625.10 µs | 3.19 ms | 409,400 |
| bench_marshal_exact_many_children | 366.90 µs | 366.90 µs | 1.06 ms | — |
| bench_marshal_plain_large | 1.53 µs | 392.90 µs | 2.04 ms | 651,500 |
| bench_marshal_shallow_large | 1.79 µs | 457.90 µs | 1.81 ms | 558,900 |
| bench_marshal_shallow_many_children | 255.00 µs | 255.00 µs | 1.77 ms | — |
| bench_marshal_to_reused_buffer_large | 1.58 µs | 403.60 µs | 1.46 ms | 634,200 |
| bench_props_catalog_stream | 687.30 µs | 687.30 µs | 4.35 ms | — |
| bench_props_catalog_tree | 643.70 µs | 643.70 µs | 3.97 ms | — |
| bench_roundtrip_auto_large | 4.63 µs | 1.19 ms | 3.95 ms | 215,900 |
| bench_roundtrip_auto_small | 323.1 ns | 82.70 µs | 186.00 µs | 3,095,000 |
| bench_roundtrip_exact_large | 5.40 µs | 1.38 ms | 5.76 ms | 185,100 |
| bench_roundtrip_exact_small | 389.3 ns | 99.63 µs | 184.30 µs | 2,569,000 |
| bench_roundtrip_large | 4.41 µs | 1.13 ms | 4.66 ms | 226,700 |
| bench_roundtrip_small | 307.4 ns | 78.67 µs | 177.20 µs | 3,253,000 |
| bench_unmarshal_ack | 208.5 ns | 53.36 µs | 77.92 µs | 4,797,000 |
| bench_unmarshal_fanout | 2.51 µs | 643.50 µs | 2.84 ms | 397,700 |
| bench_unmarshal_large | 2.94 µs | 752.30 µs | 3.07 ms | 340,200 |
| bench_unmarshal_small | 189.1 ns | 48.40 µs | 49.66 µs | 5,288,000 |
| bench_unpack_compressed | 4.12 µs | 1.05 ms | 3.83 ms | 242,600 |
| bench_unpack_uncompressed | 2.1 ns | 8.55 µs | 8.79 µs | 478,900,000 |

Método e ressalvas: `bench/README.md`. Saídas cruas: `bench/raw-divan-run*.txt`. Dados: `bench/baseline.json`.
