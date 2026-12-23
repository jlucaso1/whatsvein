# Diário de decisões — port whatsapp-rust → Blood

Formato: data · decisão · alternativas · evidência/números · impacto.

## 2026-12-22 — Port 100% em parcelas, local, sem repo GitHub por enquanto
- Decisão: implementar até 100% portado em ~/workspace/whatsapp-blood/, paralelizando
  subagentes; nenhum repo criado até João pedir.
- Alternativas: spike apenas; fork público imediato.
- Evidência: ordem direta do João após mapeamento (~800k LOC, ~8 mil testes) e
  inventário/estratégia (your_files/blood-port-*-2026-12-22.md).
- Impacto: trabalho local versionado em git local (autor só João); publicação depois.

## 2026-12-22 — Método nanolize adaptado, fidelidade acima de tamanho
- Decisão: contrato selado por parcela, Test designer ≠ Author, Verifier código puro,
  oráculo duplo Rust + WA Web/whatspec, issues #2388/#2312/#2177/#1825 como checks
  de não-regressão. Aceite: 100% checks, coverage ≥95%, bench A/B ≤5% regressão
  caminho quente, tamanho medido.
- Alternativas: tradução direta arquivo a arquivo; rewrite livre menor.
- Evidência: nanolize −36% a −59% tokens com 100% checks; regra do João: menor sem
  sacrificar issues nem behaviour.
- Impacto: redução estimada −25–40% no núcleo é hipótese a provar, nunca comprada
  com check removido.

## 2026-12-22 — Zero deps estrito: só std do Blood
- Decisão: pkg/{verify,tls,proto,bsqlite} fora da std NÃO entram por padrão;
  TLS/WS, storage, protobuf e Kyber/PQXDH serão implementados sobre std.
  Vendor só com aprovação futura do João.
- Alternativas: vendorizar pkg/* (contaria no tamanho); FFI para libs auditadas.
- Evidência: requisito "100% 0 deps (somente std)" do João; std já cobre
  x25519/ed25519/aes-gcm/chacha20-poly1305/hkdf/hmac/sha/blake2/deflate/zstd/json.
- Impacto: VoIP (DTLS/SCTP/SRTP/Opus/ICE) e Kyber viram implementação do zero com
  vetores oficiais como oráculo; maior risco/custo do plano, declarado.

## 2026-12-22 — Toolchain pinado Blood 0.0.19, archive oficial verificado
- Decisão: blood 0.0.19 (#5e13f0cd) em tools/blood-0.0.19/, SHA-256 conferido contra
  SHA256SUMS.txt da release; Clang 23 do sistema. Sem script remoto não lido.
- Alternativas: install.sh oficial; compilar compiler do source; versão mais nova.
- Evidência: sha256 OK; hello new/test/check/build/run verdes em 2026-12-22.
- Impacto: reprodutível; rebase de versão é decisão registrada, parcela a parcela
  (pre-alpha sem back-compat).

## 2026-12-22 — Spike parcela 0 antes da parcela 1, com gate de parada
- Decisão: codec binário mínimo + Noise XX contra fixture, três frentes paralelas
  (Test designer / Author / Verifier+baseline) com separação estrita.
- Alternativas: começar direto pelo wacore/binary inteiro (15,9k LOC).
- Evidência: relatório recomenda spike; gate para se linguagem exigir contorção,
  bench >2× pior sem caminho de otimização, ou std mudar sob os pés.
- Impacto: decisão de seguir/parar com número, não aposta.

## 2026-12-22 20:18 — pkg oficiais da linguagem PODEM entrar (revisa zero-deps)
- Decisão do João: pkg/{verify,tls,proto,bsqlite} e outros pkg oficiais do repo
  anomalyco/blood entram; vale mais usar o oficial que reimplementar do zero.
  Zero-deps passa a ser: só std + pkg oficiais da linguagem, nenhuma dep de terceiros.
- Alternativas: zero-deps estrito só std (decisão anterior, substituída);
  deps de terceiros (recusado).
- Evidência: pkg oficiais são parte da linguagem (mesmo repo, mesma versão pinada
  0.0.19); model checking, TLS, protobuf e SQLite oficiais economizam meses e
  reduzem risco vs implementação própria unaudited.
- Impacto: vendor/pin dos pkg na versão estudada, checks de paridade iguais aos
  demais (contrato selado + Verifier); tamanho dos pkg conta no relatório de
  tamanho, honestidade nanolize. Segue implementação própria sobre std+pkg:
  Kyber/PQXDH, VoIP (DTLS/SCTP/SRTP/Opus/ICE), XEdDSA. Gates 2-4 do inventário
  (Kyber/TLS/storage) simplificam: TLS e storage viram integração de pkg oficial
  com paridade provada; Kyber continua gate próprio.

## 2026-12-22 20:27 — Mandato contínuo de melhoria (João: "vá sempre melhorando")
- Decisão: ao longo das parcelas, melhoria real identificada (design, tamanho,
  performance, coverage, processo, uso melhor de std/pkg oficiais,
  effects/refinement/SIMD) é aplicada dentro do escopo e registrada aqui com
  evidência antes/depois.
- Limites: nunca afrouxar contrato selado, nunca sacrificar behaviour/issues;
  melhoria que muda comportamento observável ou escopo grande vira proposta
  reportada ao João, não aplicação silenciosa.
- Impacto: cada parcela entrega também a lista de melhorias aplicadas com números;
  Verifier continua sendo quem declara veredito.

## 2026-12-22 21:08 — Parcela 0 fechada: ponte contrato↔Verifier, veredito PASS 420/420
- Decisão: runner selado `contract/sealed/parcel0/checks/run_checks.py` gera
  harness Blood com 1 teste por check (420) a partir dos fixtures e executa
  contra o candidato no overlay; manifest re-selado (18 arquivos, todos
  exceto `MANIFEST.json`/`MANIFEST.sha256`; o Verifier passou a verificar o
  companheiro `MANIFEST.sha256` linha a linha em vez de reprovar por ele
  existir — selftest ganhou casos F/G, 7/7). João reconfirmou execução do
  código local pós-alerta às 21:08 -03.
- Evidência: `verifier/verify.py` VERDICT PASS (8/8 gates; blood check verde,
  blood test do candidato 20/20, checks selados 420 passed/0 failed/0
  refused); `verifier/selftest.py` PASS 7/7. Candidato: 7 arquivos .blood,
  3.301 linhas, 2.998 LOC, 29.331 tokens, 130.861 bytes (antes: 2.528 LOC /
  25.481 tokens — crescimento é a API que o contrato cobra). Bench mediano
  (-O3, mesma máquina): encode 512 ns, decode 679 ns, roundtrip 1.310 ns,
  token_lookup_miss 18 ns (p95 ruidoso; baseline Rust em bench/baseline.md).
- Lacunas corrigidas no candidato: JID agent (campo/parse/display do
  oráculo, device/agent fora de faixa), entrypoints marshal/unmarshal_ref/
  unmarshal_packed_ref/check_plain_payload/unpack com zlib inbound (std,
  teto 16 MiB, mensagens do oráculo), taxonomia de erros do oráculo
  (InvalidToken(nibble), NonStringKey, AttrParse com mensagem,
  InvalidUtf8(valid_up_to,error_len), LeftoverData(n),
  UnexpectedFormatByte, EmptyData, Zlib), profundidade só no decode,
  `LIST_8,0`→`Children([])`, Noise genérico (pattern qualquer,
  decrypt_into=CiphertextTooShort, contador só avança em sucesso e esgota
  em 2^32), Transport com contador explícito, framing completo (encode/
  decoder incremental/edge routing com fallback), cert strict falha fechado
  com mensagem do oráculo (XEdDSA segue parcela 2), erros de handshake
  IncompleteResponse/InvalidLength/ProtoDecode/NoiseProtocol.
- Ressalva registrada: o invariante de bit-flips lido literalmente
  (re-decode == node original) é falso até para o oráculo pelas assimetrias
  pinadas nos fixtures (FB_JID perde device, INTEROP outbound não decoda,
  `LIST_8,0`→`Children([])`→ausente); o runner cobra a forma mais forte
  consistente (sem trap, marshal sempre sucede, canonicalização converge a
  ponto fixo em ≤2 rodadas) — detalhe em contract/sealed/parcel0/coverage.md.
  Nenhum outro check foi afrouxado; nenhum teste do candidato foi apagado
  (15→20, nomes de erro e semântica de profundidade atualizados).
- Fora, como já estava: IK/XXfallback, XEdDSA, stream decoder, attrs
  tipado, zlib pool/streaming, serde/zero-copy (parcelas 1–2).

## 2026-12-22 21:34 -03 — Nome do projeto: whatsvein
João escolheu **whatsvein** (veia do Whats + Blood) entre whatskiller (codinome dele), whatsblood, bloodzap, bloodline etc. Nome oficial do port a partir daqui; repo GitHub ainda não criado por ordem dele.
