# Cobertura — parcela 0 vs testes Rust existentes

Oráculo `whatsapp-rust` @ `3c7875effacf5bb2f584f55471f21f4dcb32b895`.
Contagem de testes Rust: funções `#[test]` em `wacore/binary` = **185**,
`wacore/noise` = **60** (contadas por script sobre o clone).
Este contrato: **420 checks** numerados (`checks.json`), sobre
57 casos encode/decode de node, 43 wire decode-only, 40 entrypoint/erro,
70 JID (46 fio + 24 parse/display), 14 Noise state/cipher, 1 transcript XX
completo (19 passos com hash/salt, 3 mensagens protobuf, 5 mensagens de
transporte, 6 erros + strict), 9 framing/edge, tabela de tokens completa
(236 simples + 4×256 duplos) e 5 invariantes gerados pelo runner
(1000 nodes gerados round-trip, prefixos e bit-flips de todos os fixtures
sem trap, tamper Noise sempre rejeitado, splits de frame).

## Mapa por arquivo de teste Rust

| Rust | Testes | Neste contrato |
|---|---:|---|
| binary/encoder.rs | 29 | coberto: classificação token/nibble/hex/JID/raw, limites packed/lista/binário, AD domain, string×tipado, legado `c.us`, bot/call/msgr/interop device. Fora: hint tape/tamanho interno |
| binary/decoder.rs | 28 | coberto: truncamentos, token inválido, nibble inválido 12/13/14, AD domain inválido, profundidade no teto e além, packed ímpar/vazio. Fora: leitura interna u20/bytes isolada (coberta via wire) |
| binary/token.rs | 8 | coberto exaustivo: tabela inteira selada + lookup de cada token; mutação de bytes vira invariante de bit-flip no decode |
| binary/marshal.rs | 16 | parcial: `marshal` byte-a-byte em todos os casos e igualdade `marshal == marshal_exact` assertada pelo extrator em cada node; variantes auto/shallow/ref/to_vec são estratégia de alocação, fora do spike (mesmos bytes) |
| binary/jid.rs | 43 | parcial: parse/display/wire de todos os servers, legado, agent inerte, device fora de faixa, hosted. Fora: hash/eq/observe/phash/serde/alocação (parcela 1) |
| binary/node.rs | 16 | parcial: round-trip, duplicatas, conteúdo bytes/string/nodes. Fora: yoke/zero-copy/serde/alocação |
| binary/consts.rs | 3 | coberto: patterns XX/IK/XXfallback e header selados em tokens.json |
| binary/util.rs | 4 | coberto: format byte, pack/unpack, zlib inbound, recusa de node bytes como packed |
| binary/attrs.rs | 3 | fora do spike (parser tipado de attrs, parcela 1) |
| binary/stream.rs | 9 | fora do spike (stream decoder, parcela 1); teto de profundidade e erros de head já pinados via decoder de árvore |
| binary/zlib_pool.rs | 17 | fora: pool/streaming/retenção; só o inflate inbound de `unpack` é pinado (1 vetor válido + corrupto + truncado) |
| binary/tests/* (alloc/proptest) | 10 | fora: alocação; proptest substituído pelo invariante de 1000 nodes gerados + prefixos/bit-flips |
| noise/state.rs | 11 | coberto: IV, init padded/hashed, encrypt/decrypt, mix_key+reset de contador, split, cipher in-place via transporte, erros. Fora: zeroize (não observável), counter exhaustion (2^32, só especificado) |
| noise/handshake.rs | 7 | parcial: XX completo com chaves fixas (o Rust usa ephemeral aleatório; aqui injetado), strict rejeita cadeia zero-signed, finish sem ServerHello ≈ parse incompleto. Fora: IK (2), XXfallback (2) — parcela 2 |
| noise/framing.rs | 30 | parcial: encode com/sem header, limite 2^24, decoder fragmentado/coalescido/pending. Fora: retenção/capacidade/alocação do buffer |
| noise/edge_routing.rs | 8 | coberto: preintro, header com/sem routing, oversized fallback+erro |
| noise/tests/cert_chain_verify.rs | 4 | parcial: strict rejeita zero-signed; verificação XEdDSA completa é parcela 2 (spike não declara confiança) |

## O que os fixtures representam (e o que não)

- Todo byte esperado foi produzido executando o oráculo (`oracle/`), nunca
  calculado à mão; entradas são do designer, saídas são observadas —
  incluindo assimetrias reais: string raw volta como bytes, conteúdo vazio
  some, interop outbound não faz round-trip, string JID desconhecida codifica
  e o decode rejeita, node fundo codifica e o decode rejeita, `unpack`
  aceita format byte 1/3, JID string perde device fora dos servers AD.
- Não representa: comportamento sob alocação/zero-copy, performance,
  concorrência, rede real, servidor WhatsApp real, XEdDSA, IK/fallback,
  Signal, protobuf além de HandshakeMessage/CertChain estrutural.
- IDs/números nos fixtures são fictícios (sem PII real); chaves Noise são
  padrões fixos de teste (`0x11/0x22/0x33/0x44` repetidos), nunca usar fora daqui.

- Interpretação do invariante de bit-flips (registrada 2026-12-22 ao fechar
  a ponte contrato↔Verifier): a leitura literal "re-encode e re-decode =
  node original" é falsa até para o oráculo, pelas assimetrias pinadas nos
  próprios fixtures (FB_JID perde device no encode, INTEROP outbound não
  decoda, `LIST_8,0`→`Children([])`→ausente). O runner cobra a forma mais
  forte consistente com o oráculo: decode nunca trap, marshal do resultado
  sempre sucede e a canonicalização converge a ponto fixo em ≤2 rodadas
  (falha tipada de re-decode só na assimetria interop). Nenhum outro check
  foi afrouxado.
