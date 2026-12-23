# Extrator oráculo (proveniência)

Programa Rust que gera `../fixtures/*.json` + `../checks.json`/`checks.md`
executando o oráculo do clone `whatsapp-rust` irmão de `whatsapp-blood`:
`wacore-noise` (feature `test-util`), `wacore-binary`, `wacore-libsignal`
(chaves/XEdDSA), `waproto`, `wacore` (`select_pattern`, `FrameEncoder`).
Não é código do port Blood e o Author não deve lê-lo (contém os casos
selados).

Reproduzir (ver também `../README.md`):

```sh
export PATH=$HOME/.cargo/bin:$PATH
export CARGO_TARGET_DIR=$HOME/workspace/whatsapp-blood/.oracle-target
export ORACLE_COMMIT=$(git -C ~/workspace/whatsapp-rust rev-parse HEAD)
cargo run --offline -j 2 -- ../fixtures
cd .. && python3 oracle/seal.py .
```

`Cargo.lock` selado pina as versões (resolução offline; base reaproveitada
do lock da parcela 1 porque `serde_derive 1.0.229` está yanked e resolução
nova offline falha). `seal.py` regenera `MANIFEST.json`/`MANIFEST.sha256`
sobre todos os arquivos recursivos exceto os dois manifestos (o `.sha256`
inclui o `.json`, padrão das parcelas 0–1).

Duas réplicas cross-validadas (detalhe em `../coverage.md`): sucesso strict
da cadeia usa raiz de teste via réplica de `verify_chain` sobre primitivas
públicas, conferida caso a caso contra `verify_server_cert` real sob a raiz
WA; transcripts byte-a-byte dirigem `NoiseHandshake` com chaves fixas,
conferidos contra as máquinas de estado reais (aceite/rejeição + mensagens).
Divergência em qualquer conferência aborta a extração. A saída é
determinística: nenhuma aleatoriedade do oráculo entra nos fixtures (as
máquinas reais só participam das conferências relacionais).
