# Parcela 0 (spike) — especificação pública para o Author

Este arquivo é a parte do contrato que o Controller pode entregar ao Author.
Ele descreve comportamento e formatos, **sem** os vetores esperados (selados).
Oráculo de comportamento: `oxidezap/whatsapp-rust` @ `3c7875effacf5bb2f584f55471f21f4dcb32b895`
(crates `wacore/binary`, `wacore/noise`). Divergência Blood×Rust = bug do port
nesta parcela, inclusive onde o Rust é assimétrico de propósito (marcado abaixo).
Blood 0.0.19, só std, zero deps. Chaves/aleatoriedade entram por efeito
injetável (teste usa chaves fixas); nada de RNG/clock escondido no caminho selado.

## Escopo do spike (e só isso)

1. Codec binário WA mínimo: encode/decode de node (tag, attrs ordenados com
   duplicatas, conteúdo `none|string|bytes|nodes`), tokens simples/duplos,
   strings packed (nibble/hex), JIDs (tipado e string), format byte,
   `unpack` plain/comprimido (zlib), erros tipados.
2. Noise XX (`Noise_XX_25519_AESGCM_SHA256`, prologue = header de conexão):
   estado Noise genérico (init/authenticate/mix_key/encrypt/decrypt/split),
   handshake XX cliente+servidor com mensagens protobuf `HandshakeMessage`,
   cipher de transporte com contador, framing de 3 bytes e header de conexão
   (com/sem edge routing).
3. Fora do spike (parcelas 1–2, não implementar nem "adiantar"): IK,
   XXfallback, verificação XEdDSA da cadeia de certificados (no spike a cadeia
   é decifrada e a ligação estrutural leaf↔static é conferida; **não** declarar
   confiança — assinatura é parcela 2), stream decoder, attrs parser tipado,
   zlib pool/streaming, serde, alocação/zero-copy, VoIP, Signal.

## Codec binário

Constantes: `DICT_VERSION=3`; header de conexão `WA` + magic `6` + dict version
(4 bytes). Tags especiais: `LIST_EMPTY=0`, `DICTIONARY_0..3=236..239`,
`INTEROP_JID=245`, `FB_JID=246`, `AD_JID=247`, `LIST_8=248`, `LIST_16=249`,
`JID_PAIR=250`, `HEX_8=251`, `BINARY_8=252`, `BINARY_20=253`, `BINARY_32=254`,
`NIBBLE_8=255`, `PACKED_MAX=127`. Tabela completa de tokens (236 simples,
4×256 duplos) é dado de protocolo: o Controller entrega `fixtures/tokens.json`
ao Author como tabela (não é vetor de teste). Bytes 240–244 não são token válido.

- Payload empacotado (`marshal`): 1 format byte (`0`=plain; bit `2`=zlib,
  só inbound) + node bytes. O decoder de node **não** consome format byte.
  `unpack`: vazio → `EmptyData`; bit 2 ligado → inflar zlib (teto 16 MiB
  descomprimido); senão devolve o resto (qualquer outro bit é ignorado).
  `check_plain_payload`: exige format `0` e ≥1 byte de node.
- Node no fio: lista de tamanho `1 + 2·attrs + (1 se conteúdo)`, depois tag,
  pares chave/valor, conteúdo. Tamanho de lista: `0`→`LIST_EMPTY` (inválido
  como node: sem tag), `<256`→`LIST_8`+u8, `≤65535`→`LIST_16`+u16 BE, maior →
  erro `InvalidNode` no encode. Profundidade máxima de aninhamento no decode: rejeitar
  `depth >= 128` (raiz = 0) com `MaxDepthExceeded`, antes de recursar
  (o encode do oráculo não impõe o teto: node fundo demais codifica e o
  próprio decode rejeita — assimetria pinada).
- String (tag/chave/valor/conteúdo-string) é classificada nesta ordem:
  vazia → `BINARY_8,0`; token da tabela (simples 1 byte, duplo
  `DICTIONARY_d`+índice); packed nibble (só `[0-9.-]`, ≤127); packed hex
  (só `[0-9A-F]` maiúsculo, ≤127); JID (contém `@`, ≤48 bytes); senão raw
  `BINARY_8/20/32` por comprimento (`<256`, `<2^20`, resto; comprimentos
  BE, 20 bits nos 3 bytes baixos). Dígitos puros são nibble, não hex;
  hex minúsculo é raw. Packed: tag + byte `(ceil(len/2) | 0x80 se ímpar)` +
  nibbles (alto primeiro; pad ímpar = `15`; nibble: dígito, `-`=10, `.`=11;
  hex: dígito/`A-F`=10–15).
- Conteúdo `bytes`: sempre `BINARY_8/20/32`+payload. Conteúdo `nodes`: lista
  (tamanho = nº de filhos) + filhos. Conteúdo `string`: como string acima —
  portanto string raw volta do decode como `bytes`, e string com cara de JID
  volta como string renderizada do JID. Essas assimetrias são contrato.
- Decode de valor: token simples/duplo → string; `BINARY_*` → string UTF-8
  validada em posição de string e bytes opacos em posição de conteúdo;
  packed → string (nibble 12/13/14 → `InvalidToken(nibble)`; pad 15 no meio
  decodifica como byte 0 na string); `LIST_EMPTY` → ausente (valor de attr
  vira `""`, chave → `NonStringKey`, tag → `InvalidNode`, conteúdo → `none`);
  formas JID abaixo → valor JID tipado em attr, string renderizada em
  conteúdo/chave/tag. Lista como conteúdo = filhos; `LIST_8,0`/vazia = `none`.
  Sobrar byte após o node → `LeftoverData(n)`. UTF-8 inválido → `InvalidUtf8`.
  Truncamento em qualquer leitura → `UnexpectedEof`.
- JID tipado `{user, server, agent, device, integrator}`, servers:
  `s.whatsapp.net`(Pn) `lid` `g.us` `broadcast` `newsletter` `hosted`
  `hosted.lid` `msgr` `interop` `bot` `call`; `c.us` é grafia legada de Pn e
  nunca é emitida. Display: `user[.agent][:device]@server` sem espaços;
  agent só renderiza fora de Pn/Lid/Hosted/HostedLid; user vazio → só server.
  Parse de texto: device após `:`, agent após último `.` (exceto `@lid`, onde
  ponto é do user), server desconhecido → erro; device fora de u16 e agent
  >255 têm comportamento próprio do oráculo (vetores selados).
- JID no fio: device>0 e server ∈ {Pn,Lid,Hosted,HostedLid} → `AD_JID` +
  domain byte (Pn 0, Lid 1, Hosted 128, HostedLid 129) + device u8 + user
  como string; device >255 nesse caminho → erro `AttrParse`. Interop com
  integrator≠0 → `INTEROP_JID` + user + device u16 BE + integrator u16 BE,
  **sem server** (assimetria deliberada: o decode inbound espera um server
  `interop` depois; a saída do encoder não faz round-trip pelo próprio
  decoder). Demais casos → `JID_PAIR` + user (vazio → `LIST_EMPTY`) + server
  como string. Decode: `AD_JID` domain 0/1/128/129 como acima, par com bit7
  (exceto 129) → Hosted, resto → `AttrParse`; `JID_PAIR` server desconhecido
  → `AttrParse`; `FB_JID` = user + device u16 + server, exige `msgr`;
  `INTEROP_JID` inbound exige server `interop`. Agent decodificado de
  `AD_JID` é 0 (domain byte é o server, não agent).
- String com cara de JID no encode segue o mesmo fio, com canonicalizações do
  oráculo: `c.us`→`s.whatsapp.net`, agent pontuado descartado em
  Pn/Hosted/HostedLid (não em Lid), device só vira `AD_JID` nos 4 servers
  AD (senão some no `JID_PAIR`), sufixo `_n` e device não-numérico têm
  tratamento próprio (vetores selados).

## Noise

- `NoiseState(pattern, prologue)`: nome ≤32 bytes é zero-padded a 32 (não
  hash); >32 → `SHA256(nome)`. `h=salt=key=nome32`; depois
  `authenticate(prologue)`. `authenticate(d)`: `h=SHA256(h||d)`.
  `mix_key(ikm)`: contador zera; HKDF-SHA256(salt=salt, ikm) expand 64 bytes
  info vazia → novo salt = 1ª metade, nova key = 2ª. `encrypt(pt)`:
  AES-256-GCM(key, nonce=IV(contador), aad=h, pt)+tag16, contador++,
  `authenticate(ciphertext)`. `decrypt` espelha (aad = h anterior,
  authenticate do ciphertext recebido). `split()`: HKDF(salt, ikm vazio)
  expand 64 → write=1ª metade, read=2ª (mesmo par dos dois lados; o
  responder usa a 1ª metade para ler e a 2ª para escrever). `IV(c)` = 8 bytes zero + u32 BE.
  Cipher de transporte: AES-256-GCM(key, IV(contador), aad vazio).
  Erros: ciphertext <16 em `decrypt_into` → `CiphertextTooShort`;
  falha AEAD → erro de decrypt; contador esgotado (2^32) → erro, nunca reusa nonce.
- XX: pattern `Noise_XX_25519_AESGCM_SHA256` zero-padded a 32, prologue =
  header de conexão (4 bytes, ou com preintro de edge routing). X25519 cru
  (32 bytes), DH = agreement. Fluxo cliente: `authenticate(e_pub)`, envia
  ClientHello{e_pub}; recebe ServerHello{e_pub, static_ct, payload_ct}:
  `authenticate(server_e_pub)`, `mix_key(DH(e, server_e_pub))`,
  `decrypt(static)`, `mix_key(DH(e, server_static_pub))`,
  `decrypt(cert_chain)`, confere leaf.key == server_static, `encrypt(s_pub)`,
  `mix_key(DH(s, server_e_pub))`, `encrypt(payload)`, envia
  ClientFinish{static_ct, payload_ct}, `split()` (write=cliente→servidor).
  Servidor espelha (ordem exata nos checks selados). Ephemeral é injetado.
- Protobuf mínimo (wire padrão, campos bytes): `HandshakeMessage`
  {clientHello=2, serverHello=3, clientFinish=4}; `ClientHello`
  {ephemeral=1, static=2, payload=3}; `ServerHello` {ephemeral=1, static=2,
  payload=3}; `ClientFinish` {static=1, payload=2}; `CertChain` {leaf=1,
  intermediate=2}; `NoiseCertificate` {details=1, signature=2};
  `Details` {serial=1 u32, issuerSerial=2 u32, key=3 bytes, notBefore=4 u64,
  notAfter=5 u64}. Parse de ServerHello XX exige os 3 campos e ephemeral de
  32 bytes; faltante → `IncompleteResponse`, tamanho errado → `InvalidLength`.
- Framing: frame = [header opcional] + comprimento u24 BE + payload;
  payload ≥ 2^24 → `FrameTooLarge`. Decoder acumula fragmentos, expõe
  comprimento pendente com ≥3 bytes, só entrega frame completo, vários
  frames coalescidos saem um a um. Edge routing: preintro `ED\0\1` +
  len u24 BE + dados (máx 0xFFFFFF); header de handshake com routing válido
  = preintro+header WA, inválido/ausente = só header WA (fallback silencioso
  no header; erro só no builder do preintro).

## Erros (taxonomia que o Verifier cobra)

Codec: `InvalidToken(token)`, `InvalidNode`, `NonStringKey`, `AttrParse(msg)`,
`InvalidUtf8`, `Zlib`, `UnexpectedEof`, `EmptyData`, `LeftoverData(n)`,
`MaxDepthExceeded`, `UnexpectedFormatByte(b)`. JID texto: erro de formato/
parse. Noise: decrypt AEAD, `CiphertextTooShort`, `CounterExhausted`,
`FrameTooLarge`, handshake `IncompleteResponse`/`InvalidLength`/proto decode.
Mensagem exata só é cobrada onde o fixture a registra; código/categoria sempre.
