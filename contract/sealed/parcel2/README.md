# Contrato selado — parcela 2 (Noise completo + XEdDSA + framing/transporte)

Test designer: só leu o Rust oráculo (`oxidezap/whatsapp-rust` @
`3c7875effacf5bb2f584f55471f21f4dcb32b895`, crate `wacore/noise` inteira +
glue de chaves/XEdDSA de `wacore/libsignal`, mensagens de handshake/cert de
`waproto`, `select_pattern`/`FrameEncoder` de `wacore`), o inventário e os
contratos das parcelas 0–1 como modelo de formato. Não leu código Blood do
port. Author não lê este diretório; recebe só `PUBLIC_SPEC.md` via Controller.
Verifier (código puro) declara o veredito; o runner executável é frente ponte
posterior — este contrato é o formato neutro que ela consome, igual às
parcelas 0–1.

## Fronteira da parcela 2 (sem sobrepor 0–1, sem adiantar 3+)

Dentro: tudo que a parcela 0 declarou fora do spike no eixo Noise — IK,
XXfallback, verificação XEdDSA da cadeia (strict/bypass), handshake WA
completo nos três padrões — mais o restante da crate `wacore/noise`
(NoiseState/NoiseCipher completos, framing completo, edge routing), o glue
Curve25519/XEdDSA que o handshake consome, as mensagens protobuf de
handshake/cert, a disciplina de contadores de transporte (escrita/leitura/
poison/exaustão; **não há rekey** — chave nova só via reconnect) e a decisão
pura `select_pattern`. Fora: codec binário (parcelas 0–1, fechadas), Signal
além do glue (parcela 3), waproto além das mensagens citadas e ClientPayload
(parcela 4), socket assíncrono/TLS-WS/orquestração/persistência de
cache/timeouts (parcelas 5–6), handshake mobile nativo (#2177), alocação/
retenção/zero-copy como propriedade observável, provedor AEAD alternativo.

## Arquivos

- `PUBLIC_SPEC.md` — especificação entregável ao Author (sem vetores).
- `fixtures/constants.json` — patterns, header WA, raiz do certificado,
  limites de frame/edge, limiar IK.
- `fixtures/crypto_keys.json` — derivação de pública (clamp), parse de
  chaves, DH incl. ordem pequena/não-canônico/zero-shared.
- `fixtures/xeddsa.json` — sign determinístico com randomness injetada e
  matriz de verify (s+l, sign bit, u não-canônico/twist/ordem pequena,
  comprimentos).
- `fixtures/noise_state.json` — traces de NoiseState (init pad/hash, ops com
  hash/salt após cada passo, disciplina de contador em falha, split) +
  `generate_iv`.
- `fixtures/transport_cipher.json` — NoiseCipher por contador explícito,
  in-place, erros de decrypt.
- `fixtures/handshake_messages.json` — builders protobuf e matriz de parse
  de ServerHello (body × forma XX).
- `fixtures/cert_chain.json` — matriz de verificação da cadeia (estrutural ×
  política × raiz teste/WA) + superfície da política.
- `fixtures/handshake_xx.json` — transcripts XX byte-a-byte (strict raiz de
  teste, bypass, rejeições, tamper, prologue edge routing) + misuse da
  máquina de estados real.
- `fixtures/handshake_ik.json` — transcript IK aceito, sinais de fallback,
  erros de Continue, cache errado, misuse.
- `fixtures/handshake_fallback.json` — IK→XXfallback completo, pattern
  errado, misuse.
- `fixtures/framing.json` — encode (tamanhos/header/oversize/into/append/
  header-only), traces do decoder, orçamento de recv.
- `fixtures/edge_routing.json` — preintro por comprimento + header com
  fallback silencioso.
- `fixtures/transport_counters.json` — FrameEncoder (sequência/poison/
  oversize) e matriz `select_pattern`.
- `fixtures/errors.json` — taxonomia Noise/Handshake/EdgeRouting/send.
- `checks.json` / `checks.md` — lista numerada de checks referenciando os
  fixtures; `checks.md` é gerado de `checks.json` pelo extrator.
- `coverage.md` — contagens, mapa contra os testes Rust nomeados, fora de
  escopo, assimetrias e panics fora do contrato.
- `oracle/` — extrator Rust que gerou fixtures+checks executando o oráculo
  (proveniência; não é código do port) + `seal.py` que gera os manifestos.
- `MANIFEST.json` + `MANIFEST.sha256` — selo: hash de **todos** os arquivos
  deste diretório (recursivo), exceto os dois manifestos no JSON;
  `MANIFEST.sha256` inclui `MANIFEST.json` e exclui a si mesmo (padrão das
  parcelas 0–1). Arquivo presente e não listado, listado e ausente, ou hash
  divergente = contrato violado, Verifier reprova antes de rodar check.

## Formato neutro (runner não precisa conhecer Rust)

- Bytes esperados: `{"hex","len","sha256"}` quando ≤4096 bytes; maiores:
  `{"len","sha256","prefix_hex"(64B),"suffix_hex"(64B)}` — compara
  comprimento+sha256 (e prefixo/sufixo). Bytes de entrada: `hex` explícito,
  ou `{"repeat":{"byte","len"}}` / `{"pattern":{"len","rule":"byte i =
  (i*31+7) mod 256"}}` quando grandes, sempre com `sha256` de conferência.
- Chaves dos transcripts são padrões fixos de teste (privadas `0x11/0x22/
  0x33/0xA1/0xB2/0xC3/0xD4` repetidos) — fictícias, nunca usar fora daqui.
  O candidato é dirigido com ephemeral/static/root **injetados** (ver
  PUBLIC_SPEC); produção gera ephemeral e usa a raiz WA pinada.
- Erro: `{"code","message",...}` com campos estruturados quando o oráculo os
  tem (`max/got`, `name/expected/got`, `source`, `noise` aninhado). Mensagem
  exata é cobrada onde o fixture a registra — nesta parcela, em todo erro
  registrado.
- Traces (`noise_state`, decoder): lista de ops com resultado/erro e estado
  após cada op; o runner replaya na ordem sobre uma instância nova.
- Transcripts de handshake registram mensagens dos dois lados, hash/salt por
  passo, resultado (cadeia presente/ausente ou erro exato) e ciphertexts de
  transporte nos dois sentidos com contadores 0,1,2.

## Como o Verifier consome

1. Verificar o selo: `sha256sum -c MANIFEST.sha256` neste diretório e
   conferir conjunto recursivo de arquivos == listado (+ os 2 manifestos).
2. Ler `checks.json` em ordem; cada check tem `id` (`P2-001`…), `kind`,
   `fixture` (arquivo + id do caso, quando aplicável) e `assert`. Executar
   contra o candidato Blood via harness da frente ponte (entrada do fixture
   → saída comparada byte-a-byte / erro por código+mensagem / trace replay /
   transcript com chaves injetadas).
3. Checks `invariant.*` não têm fixture: o runner gera as entradas como
   descrito no próprio check e cobra o invariante. Trap/panic do candidato
   em qualquer entrada = falha.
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

`oracle/Cargo.lock` faz parte do selo (base reaproveitada do lock da parcela
1 porque `serde_derive 1.0.229` está yanked e resolução nova offline falha).
Regenerar exige re-selar e registrar o porquê em `coverage.md`. A extração
aborta se qualquer cross-validação divergir (réplica de `verify_chain` ×
`verify_server_cert` real em todos os casos; transcripts manuais × máquinas
de estado reais em aceite/rejeição e mensagens de erro).
