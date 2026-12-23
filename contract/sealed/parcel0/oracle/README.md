# Extrator oráculo (proveniência)

Programa Rust que gera `../fixtures/*.json` executando as crates do oráculo
(`wacore-binary`, `wacore-noise` com `test-util`, `wacore-libsignal`,
`waproto`) do clone `whatsapp-rust` irmão de `whatsapp-blood`.
Não é código do port Blood e o Author não deve lê-lo (contém os casos selados).

Reproduzir (ver também `../README.md`):

```sh
export PATH=$HOME/.cargo/bin:$PATH
export CARGO_TARGET_DIR=$HOME/workspace/whatsapp-blood/.oracle-target
export ORACLE_COMMIT=$(git -C ~/workspace/whatsapp-rust rev-parse HEAD)
cargo run --offline -j 2 -- ../fixtures
```

`Cargo.lock` selado pina as versões (resolução offline). O transcript XX é
montado com `NoiseHandshake` + chaves fixas espelhando
`process_xx_server_hello_into` e o responder dos testes do oráculo, porque
`XxHandshakeState` gera o ephemeral com RNG interno e não aceita injeção;
o candidato Blood deve aceitar ephemeral injetado por efeito.
