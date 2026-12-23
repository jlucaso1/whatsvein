# Contrato selado — parcela 1 (wacore/binary completo)

Test designer: só leu o Rust oráculo (`oxidezap/whatsapp-rust` @
`3c7875effacf5bb2f584f55471f21f4dcb32b895`, crate `wacore/binary` inteira,
15,9k LOC com testes/benches/fuzz) e o contrato da parcela 0 como modelo de
formato. Não leu código Blood do port. Author não lê este diretório; recebe
só `PUBLIC_SPEC.md` + tabela de tokens, via Controller. Verifier (código
puro) declara o veredito; o runner executável (`checks/`) é frente ponte
posterior — este contrato é o formato neutro que ela consome, igual à
parcela 0.

## Arquivos

- `PUBLIC_SPEC.md` — especificação entregável ao Author (sem vetores).
- `fixtures/tokens.json` — tabela completa de tokens + constantes (dado de
  protocolo; cópia selada é a referência, a entregue ao Author tem de bater).
- `fixtures/nodes.json` — encode+decode de nodes (entrada → packed
  byte-a-byte, node decodificado, re-encode, erros de encode/decode).
- `fixtures/decode_only.json` — wire não-canônico/assimétrico/malformado →
  decode + re-encode canônico ou erro (incl. todo prefixo de uma stanza).
- `fixtures/errors.json` — entrypoints `unmarshal_ref`,
  `unmarshal_packed_ref`, `check_plain_payload`, `unpack`, `unpack_bytes`,
  `pack` × entradas inválidas/limites (incl. teto 16 MiB de inflate).
- `fixtures/jids.json` — matriz de servers, fio tipado (11 servers × formas
  agent/device/integrator + user vazio), parse/display/fast/ref de texto,
  construtores, transformações, identidade eq/hash, conversões.
- `fixtures/marshal_variants.json` — os 11 entrypoints de marshal por forma
  de node, writer falhando, encoder direto.
- `fixtures/attrs.json` — traces de `AttrParser`/`AttrParserRef` (op →
  resultado + erros acumulados + finish).
- `fixtures/node_api.json` — builder, Attrs/AttrsRef, NodeValue/ValueRef/
  NodeStr, navegação Node/NodeRef, OwnedNodeRef.
- `fixtures/stream.json` — traces de `NodeStream` (plain/node-bytes/
  comprimido, malformado, profundidade, into_inflated, fanout 1000).
- `fixtures/zlib.json` — `decompress_zlib_pooled`, `InflateReader` traces,
  `read_to_end`, pool retention, corrupção.
- `fixtures/diagnostics.json` — ProtocolText exato; ObservedId/observe por
  forma (token é chaveado por processo); NodeSummary normalizado.
- `fixtures/serde.json` — shapes JSON + deserialize válido/inválido.
- `fixtures/error_taxonomy.json` — variantes, display/debug/clone/source.
- `checks.json` / `checks.md` — lista numerada de checks referenciando os
  fixtures; `checks.md` é gerado de `checks.json` pelo extrator.
- `coverage.md` — contagens, mapa contra os 185 testes Rust, fora de escopo.
- `oracle/` — extrator Rust que gerou fixtures+checks executando o oráculo
  (proveniência; não é código do port) + `seal.py` que gera os manifestos.
- `MANIFEST.json` + `MANIFEST.sha256` — selo: hash de **todos** os arquivos
  deste diretório (recursivo), exceto os dois manifestos no JSON;
  `MANIFEST.sha256` inclui `MANIFEST.json` e exclui a si mesmo (padrão da
  parcela 0). Arquivo presente e não listado, listado e ausente, ou hash
  divergente = contrato violado, Verifier reprova antes de rodar check.

## Formato neutro (runner não precisa conhecer Rust)

- Bytes esperados: `{"hex","len","sha256"}` quando ≤4096 bytes; maiores:
  `{"len","sha256","prefix_hex"(64B),"suffix_hex"(64B)}` — compara
  comprimento+sha256 (e prefixo/sufixo). Bytes de entrada (`input`,
  `node_bytes`, `compressed`): sempre `hex` explícito.
- Node: `{"tag": str, "attrs": [[chave, {"str": v} | {"str_repeat":
  {"char","len"}} | {"jid": {...}}], ...] | {"attrs_repeat": {"pair",
  "count"}}, "content": null | {"str": v} | {"str_repeat": {...}} |
  {"bytes_hex": hex} | {"bytes_repeat": {"byte","len","all_same"}} |
  {"bytes_pattern": {"len","sha256","rule": "byte i = (i*31+7) mod 256"}} |
  {"nodes": [...]} | {"nodes_repeat": {"node","count"}}}`.
  Attrs são lista ordenada (duplicatas preservadas). JID:
  `{"user","server","agent","device","integrator","display"}`.
- Erro codec: `{"code": "InvalidToken", "token": n}` etc. (ver PUBLIC_SPEC
  §9). Erro io/zlib: `{"kind","message"}`. Mensagem exata é cobrada onde o
  fixture a registra.
- `packed` = format byte + node bytes (saída de marshal). `node_bytes` = sem
  format byte (entrada do decoder). Não confundir.
- Traces (`attrs`/`stream`/`zlib`): lista de ops com resultado/erro e estado
  após cada op; o runner replaya na ordem sobre uma instância nova.
- Diagnostics: `#<16 hex>` de token observado é normalizado para `#TOKEN`
  no fixture; o runner normaliza a saída do candidato igual e cobra forma,
  estabilidade e distinção, nunca o valor.

## Como o Verifier consome

1. Verificar o selo: `sha256sum -c MANIFEST.sha256` neste diretório e
   conferir conjunto recursivo de arquivos == listado (+ os 2 manifestos).
2. Ler `checks.json` em ordem; cada check tem `id` (`P1-001`…), `kind`,
   `fixture` (arquivo + id do caso, quando aplicável) e `assert`. Executar
   contra o candidato Blood via harness da frente ponte (entrada do fixture
   → saída comparada byte-a-byte / erro por código+payload / trace replay).
3. Checks `invariant.*` não têm fixture: o runner gera as entradas como
   descrito no próprio check (gerador determinístico/mutações) e cobra o
   invariante. Trap/panic do candidato em qualquer entrada = falha.
4. Veredito da parcela: 100% dos checks verdes. Coverage/bench/tamanho são
   gates separados do Controller, não deste contrato.

## Reproduzir os fixtures (só designer/verifier, nunca Author)

```sh
export PATH=$HOME/.cargo/bin:$PATH
export CARGO_TARGET_DIR=$HOME/workspace/whatsapp-blood/.oracle-target
export ORACLE_COMMIT=$(git -C ~/workspace/whatsapp-rust rev-parse HEAD)
cd oracle   # Cargo.lock selado pina as versões do oráculo
cargo run --offline -j 2 -- ../fixtures
cd .. && python3 oracle/seal.py .   # regenera MANIFEST.json + MANIFEST.sha256
```

Regenerar exige re-selar e registrar o porquê em `coverage.md`.
