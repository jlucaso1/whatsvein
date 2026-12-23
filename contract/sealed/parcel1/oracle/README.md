# Extrator oráculo (proveniência)

Programa Rust que gera `../fixtures/*.json` + `../checks.json`/`checks.md`
executando a crate `wacore-binary` (feature `serde`) do clone
`whatsapp-rust` irmão de `whatsapp-blood`. Não é código do port Blood e o
Author não deve lê-lo (contém os casos selados).

Reproduzir (ver também `../README.md`):

```sh
export PATH=$HOME/.cargo/bin:$PATH
export CARGO_TARGET_DIR=$HOME/workspace/whatsapp-blood/.oracle-target
export ORACLE_COMMIT=$(git -C ~/workspace/whatsapp-rust rev-parse HEAD)
cargo run --offline -j 2 -- ../fixtures
cd .. && python3 oracle/seal.py .
```

`Cargo.lock` selado pina as versões (resolução offline; base reaproveitada
do lock da parcela 0 porque `serde_derive 1.0.229` está yanked e resolução
nova offline falha). `seal.py` regenera `MANIFEST.json`/`MANIFEST.sha256`
sobre todos os arquivos recursivos exceto os dois manifestos (o `.sha256`
inclui o `.json`, padrão da parcela 0). Tokens observados de diagnostics
são chaveados por processo: o extrator registra forma/estabilidade, nunca
o valor, então a saída é determinística entre execuções.
