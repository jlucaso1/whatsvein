# Parcela 0 — spike codec binário + Noise XX (Blood 0.0.19, só std)

Pacote Blood puro (zero deps; nenhum pkg oficial foi necessário nesta parcela —
decisão 2026-12-22 permite std + pkg oficiais pinados, e o framing protobuf
mínimo daqui é candidato a `pkg/proto` na parcela 4).

```sh
export PATH=$HOME/workspace/whatsapp-blood/tools/blood-0.0.19:$PATH
blood test            # 20 testes
blood test -k property --seeds 0:200 codec_tests.blood
blood check && blood lint
blood build -o spike-bin && ./spike-bin
blood bench
```

## O que foi provado

- **Codec** (`codec.blood`, `tokens.blood`): node/token/JID encode+decode
  compatível com `wacore/binary` do Rust (oráculo lido, não copiado):
  dicionário v3 completo (236 single + 4×256 double, gerado de `tokens.json`),
  classificação de string na ordem do oráculo (token → nibble → hex → JID →
  binário), JID_PAIR/AD_JID/INTEROP_JID/FB_JID (decode), canonicalização
  `c.us`→`s.whatsapp.net` e queda de agent `.n`/`_n` no fio, agent modelado
  no JID tipado (parse/display do oráculo), LIST_8/16 (`LIST_8,0`→
  `Children([])`), BINARY_8/20/32, entrypoints `marshal`/`unmarshal_ref`/
  `unmarshal_packed_ref`/`check_plain_payload`/`unpack` (zlib inbound via
  std, teto 16 MiB), profundidade 128 só no decode, taxonomia de erros do
  oráculo (`CodecError`) sem trap em input malformado.
  Vetor conhecido do teste do oráculo (`<success>`) decodifica e
  re-encoda byte-idêntico; os 1259 tokens resolvem pela tabela hash;
  property round-trip (nós gerados por seed, 200 seeds × 50 nós) com
  encoding como ponto fixo.
- **Noise XX** (`noise.blood`): estado Noise genérico (pattern qualquer,
  authenticate/mix_key/encrypt/decrypt/decrypt_into/split), XX
  `Noise_XX_25519_AESGCM_SHA256`, prologue `WA\x06\x03`, cliente e
  responder com estados tipados (`XxAwaiting`/`XxServerAwaiting` →
  `XxDone`), MixHash/MixKey HKDF-SHA256, AES-256-GCM com AAD=hash e
  IV=contador (contador só avança em sucesso; 2^32 esgota), split e
  transporte com contador explícito. Framing `HandshakeMessage` (protobuf
  mínimo, unknown fields pulados, erros IncompleteResponse/InvalidLength/
  ProtoDecode), framing de 3 bytes com decoder incremental e edge routing
  (preintro + header com fallback). Cert chain: parse estrutural +
  leaf.key, strict falha fechado (XEdDSA é parcela 2). Tamper e prologue
  errado falham fechado.
- **Effects**: `xx_client_over_wire` declara
  `needs { Wire, std.sys.Random, std.sys.Clock }`; `Wire` é serviço próprio
  com layers determinísticas `Wire.Scripted` (replay) e `Wire.Peer`
  (responder XX em processo + echo selado). Teste e2e com
  `Random.Fixed`+`Clock.Fixed` é determinístico (2 rodadas idênticas,
  `handshake_ns == 0`).

## Números (esta máquina, medianas `blood bench`, -O3)

Nó de exemplo: stanza `message` de 126 bytes (5 attrs, filho `enc` 64 B).

| bench | antes (scan linear) | depois (hash gerada) |
|---|---|---|
| encode_node | 12.888 ns | 488 ns |
| decode_node | 1.172 ns | 525 ns |
| roundtrip_node | 12.694 ns | 2.131 ns |
| token_lookup_miss | 2.713 ns | 65 ns |

p95 é ruidoso nesta máquina (ordens de magnitude acima da mediana);
tratar medianas como ordem de grandeza, não baseline de gate.
Binário demo: 684.624 B. LOC: codec 785 + noise 595 + main 132
(à mão), testes 419, `tokens.blood` 806 gerado (tabelas + hash).

## Melhorias aplicadas (mandato "vá sempre melhorando")

1. Lookup de token: scan linear (1259) → tabela hash open-addressing
   gerada (FNV-1a, 2048 slots) com teste exaustivo dos 1259 tokens.
   Encode 26×, miss 42× (tabela acima).
2. `silent_catch` do lint eliminado em bench/main/teste (`??` e catch
   nomeando o erro); restam 3 `unwired_export` (API de biblioteca
   testada: `encode_str`/`decode_str`/`scripted_inbox`) e 1 advice
   `unmarked_copy` recusado de propósito em `Transport` (nonce).

## Limites declarados

- Sem verificação de cert chain (XEdDSA) — payload do servidor volta
  opaco em `XxDone.peer_payload` e o strict falha fechado (parcela 2).
  Sem IK/XXfallback (só as constantes de pattern).
- Sem streaming/zero-copy (decode aloca árvore owned; parcela 1 decide),
  sem socket real (`Wire` é só o efeito; parcela 5).
- Fidelidade herdada do oráculo, não "corrigida": conteúdo Text cru
  decoda como Bytes; `Children([])` decoda como `None`; JID interop
  com integrator não round-tripa (assimetria de direção do WA);
  device fora de servidor AD é descartado no encode; string JID com
  servidor desconhecido encoda mas não decoda.
- `Jid.parse` aceita `+` inicial no device como o Rust; agent é campo do
  JID tipado, renderizado só fora de Pn/Lid/Hosted/HostedLid.

## Contorções que a linguagem exigiu (dado do gate)

1. Sem type alias puro (`type X = T` exige `where`): o tipo
   `Shared<Mutex<Vec<Vec<u8>>>>` é repetido por extenso.
2. Layer stateful: `let` step no layer é `unsupported construct`;
   estado mutável exige o chamador construir `Shared<Mutex<…>>` e
   passar `move`. E `provide` desse layer dentro de fn helper (não
   root) falha `linear_not_consumed` — só test/main root auto-libera.
3. `priv` é privado ao namespace, não ao pacote: helpers entre
   namespaces do mesmo pacote precisam ser `pub` (e o lint cobra
   `unwired_export` deles).
4. `mut pos` aninhado na mesma chamada (`read_text(data, mut pos,
   read_u8(data, mut pos)?)`) é recusado (`live_view`): exige `let`
   intermediário em cada arm.
5. Inferência de `.None`/`Option.None` falha em vários contextos
   (match aninhado, `?? Option.None`): anotações `Option<T>` e
   `?? { return .None }` como workaround.
6. Catch de erro enum não aceita `Enum { .. }` (só struct): ou nomeia
   variante, ou `_`, que o lint marca `silent_catch` — mapear erro
   de std.crypto para o próprio erro exige `_ => fail …`.
7. Sem const hashmap: tabela de lookup precisa ser gerada como arrays
   const + algoritmo replicado no gerador (funciona, mas é codegen).
8. Iteração de compilação lenta: `blood test`/`bench` levam
   ~10–100 s por rodada nesta máquina (store sync + build nativo),
   bem acima do "segundos até o veredito" prometido.
