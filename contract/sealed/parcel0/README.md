# Contrato selado — parcela 0 (spike codec binário + Noise XX)

Test designer: só leu o Rust oráculo (`oxidezap/whatsapp-rust` @
`3c7875effacf5bb2f584f55471f21f4dcb32b895`, crates `wacore/binary` +
`wacore/noise`) e os relatórios `blood-port-*.md`. Não leu código Blood do port.
Author não lê este diretório; recebe só `PUBLIC_SPEC.md` + tabela de tokens,
via Controller. Verifier (código puro) é quem declara veredito.

## Arquivos

- `PUBLIC_SPEC.md` — especificação entregável ao Author (sem vetores).
- `fixtures/tokens.json` — tabela completa de tokens + constantes (dado de
  protocolo; cópia selada é a referência, a entregue ao Author tem de bater).
- `fixtures/binary_nodes.json` — encode+decode de nodes (entrada → packed
  byte-a-byte, node decodificado, re-encode do decodificado).
- `fixtures/binary_decode_only.json` — wire não-canônico/assimétrico → decode
  + re-encode canônico.
- `fixtures/binary_errors.json` — entradas inválidas/limites por entrypoint
  (`unmarshal_ref`, `unmarshal_packed_ref`, `unpack`, `check_plain_payload`,
  `marshal`) → erro tipado ou sucesso pinado.
- `fixtures/jids.json` — JID tipado/string no fio + parse/display de texto.
- `fixtures/noise_state.json` — IV, X25519, init de patterns, trace
  authenticate/encrypt/mix_key/split, cipher de transporte, erros.
- `fixtures/noise_xx.json` — handshake XX completo cliente+servidor com chaves
  fixas: passos com hash/salt após cada operação, mensagens protobuf
  (ClientHello/ServerHello/ClientFinish), cadeia de certificados plaintext
  (zero-signed, fixture do oráculo), mensagens de transporte cifradas nos
  dois sentidos (contadores 0..), frames, e erros (tamper/parse/strict).
- `fixtures/framing.json` — encode de frame, decoder fragmentado/coalescido,
  edge routing/header.
- `checks.json` / `checks.md` — lista numerada de checks (entrada → saída
  esperada) referenciando os fixtures; `checks.md` é gerado de `checks.json`.
- `checks/run_checks.py` — runner selado: gera um harness Blood com 1 teste
  por check (420) a partir dos fixtures e executa contra o candidato no
  overlay do Verifier (`CONTRACT_DIR`/`OVERLAY_DIR`/`BLOOD_BIN`).
- `coverage.md` — contagens, mapa contra os testes Rust existentes, fora de escopo.
- `oracle/` — extrator Rust que gerou os fixtures executando o oráculo
  (proveniência/reprodutibilidade; não é código do port).
- `MANIFEST.json` + `MANIFEST.sha256` — selo: hash de **todos** os arquivos
  deste diretório (recursivo), exceto os dois manifestos (auto-referência).
  Arquivo presente e não listado, listado e ausente, ou hash divergente =
  contrato violado, Verifier reprova antes de rodar qualquer check.

## Formato neutro (runner não precisa conhecer Rust)

- Bytes: `{"hex": "...", "len": n, "sha256": "..."}` quando ≤4096 bytes;
  maiores: `{"len", "sha256", "prefix_hex"(64B), "suffix_hex"(64B)}` — o
  runner compara comprimento+sha256 (e prefixo/sufixo) da saída do candidato.
- Node: `{"tag": str, "attrs": [[chave, {"str": v} | {"jid": {...}}], ...],
  "content": null | {"str": v} | {"bytes_hex": hex} |
  {"bytes_repeat": {"byte": b, "len": n, "all_same": true}} |
  {"nodes": [...]} | {"nodes_repeat": {"node": {...}, "count": n}}}`.
  Attrs são lista ordenada (duplicatas preservadas). JID:
  `{"user","server","agent","device","integrator","display"}`.
- Erro codec: `{"code": "InvalidToken", "token": n}` etc. (ver PUBLIC_SPEC).
  Erro Noise/handshake/framing: string da mensagem do oráculo; o runner cobra
  categoria equivalente e, onde registrado, a mensagem.
- `packed` = format byte + node bytes (saída de marshal). `node_bytes` = sem
  format byte (entrada do decoder). Não confundir: é o erro clássico pinado
  em `err.packed_with_format_byte_as_node_bytes`.

## Como o Verifier consome

1. Verificar o selo: `sha256sum -c MANIFEST.sha256` neste diretório e conferir
   que o conjunto de arquivos recursivo == conjunto listado (+ os 2 manifestos).
2. Ler `checks.json` em ordem; cada check tem `id` (`P0-001`…), `kind`,
   `fixture` (arquivo + id do caso, quando aplicável) e `assert` (o que cobrar).
   Executar contra o candidato Blood via harness do Verifier (entrada do
   fixture → saída comparada byte-a-byte / erro comparado por código).
3. Checks `invariant.*` não têm fixture: o runner gera as entradas como
   descrito no próprio check (gerador determinístico/mutações) e cobra o
   invariante. Trap/panic do candidato em qualquer entrada = falha do check.
4. Veredito da parcela: 100% dos checks verdes. Sem exceção, sem "quase".
   Coverage/bench/tamanho são gates separados do Controller (relatórios),
   não deste contrato.

## Reproduzir os fixtures (só designer/verifier, nunca Author)

```sh
export PATH=$HOME/.cargo/bin:$PATH
export CARGO_TARGET_DIR=$HOME/workspace/whatsapp-blood/.oracle-target
export ORACLE_COMMIT=$(git -C ~/workspace/whatsapp-rust rev-parse HEAD)
cd oracle   # Cargo.lock selado pina as versões do oráculo
cargo run --offline -j 2 -- ../fixtures
```

`oracle/Cargo.lock` faz parte do selo (pin de versões). Regenerar fixtures
exige re-selar (novos hashes) e registrar o porquê em `coverage.md`.
