# Baseline Rust — codec `wacore/binary` (oráculo)

Números de referência para o A/B do port: o Blood da parcela 1 (binary) e o
spike da parcela 0 comparam contra isto, mesmas formas de payload, sem
regressão >5% no caminho quente (critério do README da raiz).

## Como reproduzir

```bash
cd ~/workspace/whatsapp-blood
python3 bench/run_baseline.py                 # bench completo + LOC/tokens
python3 bench/run_baseline.py --filter unmarshal   # subconjunto (regex divan)
python3 bench/run_baseline.py --loc-only      # só LOC/tokens, sem cargo
```

Saídas: `baseline.json` (dados), `baseline.md` (tabela), `raw-divan-run*.txt`
(saída crua do divan, uma por execução). O script põe `~/.cargo/bin` no PATH (cargo não está
no PATH default desta VM) e roda no oráculo `~/workspace/whatsapp-rust`:

```
cargo bench -p wacore-binary --bench binary_benchmark
```

É o bench que o próprio oráculo mantém
(`wacore/binary/benches/binary_benchmark.rs`, divan), não um harness novo:
as formas de payload (small/ack/fanout/large/long-string/huge-bytes/
many-children/props-catalog, marshal/unmarshal/roundtrip/unpack/attr-parser)
são as que o projeto já considera representativas. Perfil `bench` do workspace
(herda release: opt-level 3, codegen-units 1, panic abort; LTO thin,
debug 1). A primeira compilação é lenta nesta VM compartilhada; depois
o cache segura.

## Como ler

- Benches pequenos agrupam 256 chamadas por iteração (`BATCH` no fonte) e
  reportam throughput `ItemsCount`; `per_item_median_ns = 1e9 / items/s`
  mediano é o custo por operação. Benches sem contador rodam 1 op/iteração
  e o tempo mediano já é por operação. **Comparar Blood contra per-item.**
- Mediana, não fastest: VM compartilhada (4 vCPUs AMD EPYC, outras frentes
  rodando) tem ruído; fastest subestima, mean pega outliers de scheduling.
  Para decisão de regressão ≤5%, rerodar os dois lados na mesma janela e
  comparar medianas de ≥2 execuções — um número só, desta máquina, não
  prova 5%.
- LOC/tokens vêm do contador do verifier (`verifier/metrics.py`), mesmas
  definições para Rust e Blood. `src` total inclui
  `token_maps.generated.rs`; a linha handwritten é a comparável com código
  Blood escrito à mão (a tabela de tokens em Blood também será dado
  gerado). Só `.rs` conta; `tokens.json` fica fora.

## Escopo

Só `binary_benchmark`. `jid_benchmark` e `group_fanout_benchmark` existem
no mesmo crate e entram quando a parcela 1 fechar o JID/fanout — rodar com
`cargo bench -p wacore-binary --bench jid_benchmark` no oráculo se precisar
antes. Noise/crypto (parcela 0/2) não têm bench aqui: baseline deles é
outra medição, quando o spike definir as formas.
