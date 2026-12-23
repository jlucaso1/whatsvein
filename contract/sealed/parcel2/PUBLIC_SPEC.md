# Parcela 2 (Noise completo + crypto glue + XEdDSA + framing/transporte) — especificação pública para o Author

Entregável ao Author pelo Controller, **sem** os vetores esperados (selados).
Oráculo de comportamento: `oxidezap/whatsapp-rust` @
`3c7875effacf5bb2f584f55471f21f4dcb32b895`, crate `wacore/noise` inteira, mais
o glue que ela consome: chaves/DH/XEdDSA de `wacore/libsignal` (só isso —
Signal é parcela 3), mensagens protobuf de handshake/cert de `waproto` (só
essas — waproto é parcela 4), e a disciplina de contadores/seleção de padrão
de `wacore` (`socket/frame_encoder`, `handshake/runner::select_pattern`).
Divergência Blood×Rust = bug do port, inclusive assimetrias e bugs do oráculo
marcados abaixo. Blood 0.0.19, só std + pkg oficiais, zero deps de terceiros.

**Injeção obrigatória (determinismo):** ephemeral, aleatoriedade de assinatura
(64 bytes), relógio (`now_secs`) e raiz de certificado entram por parâmetro/
efeito — nada de RNG/clock escondido no caminho selado. Produção usa ephemeral
gerado, raiz `WA_CERT_PUB_KEY` e relógio real; os checks injetam valores fixos.
A raiz parametrizável existe porque a chave privada da raiz WA é desconhecida:
sem ela, nenhum sucesso strict é reproduzível em teste. O default de produção
é a constante pinada abaixo e **não** pode ser trocado por configuração.

Escopo: NoiseState genérico, NoiseCipher de transporte, handshake WA completo
XX + IK + XXfallback (cliente; o responder é o espelho especificado, usado
pelos checks como par), verificação XEdDSA da cadeia de certificados com
política strict/bypass, builders/parsers protobuf de `HandshakeMessage`/
`CertChain`, framing de 3 bytes + decoder incremental, edge routing,
contadores de transporte (escrita/leitura, poison, exaustão), seleção de
padrão IK×XX a partir da cadeia cacheada, taxonomia de erros, constantes.
Fora: Signal/libsignal além do glue (parcela 3), waproto além das mensagens
citadas e ClientPayload (parcela 4), socket assíncrono/transporte TLS-WS,
orquestração de conexão, persistência da cadeia, timeouts de rede e
invalidação de cache (parcelas 5–6; aqui só a decisão pura `select_pattern` e
os resultados que a alimentam), handshake mobile nativo (issue #2177, parcela
mobile — reusa este Noise XX com outro prologue/payload), alocação/zero-copy/
retenção de buffer como propriedade observável, performance (gate de bench),
provedor AEAD alternativo (`with_provider`), zeroize como propriedade
observável (mas segredos não podem vazar em debug/log).

## 1. Constantes

- Patterns: `Noise_XX_25519_AESGCM_SHA256` e `Noise_IK_25519_AESGCM_SHA256`,
  ambos zero-padded a 32 bytes; `Noise_XXfallback_25519_AESGCM_SHA256` com
  36 bytes, **sem** pad (é hasheado pela regra do §3). Trocar pad por hash ou
  vice-versa muda o transcript e quebra o fio.
- Header de conexão (prologue padrão): `WA` + magic `6` + dict version `3`
  (4 bytes). Com edge routing válido, o prologue é o header completo do §8
  (preintro + header WA) — o header inteiro entra no `authenticate` inicial.
- `WA_CERT_PUB_KEY` (raiz XEdDSA da cadeia, 32 bytes):
  `142375574d0a587166aae71ebe516437c4a28b73e3695c6ce1f7f9545da8ee6b`.
- `FRAME_LENGTH_SIZE=3`, `FRAME_MAX_SIZE=2^24` (payload `>= 2^24` é erro no
  encode; o maior frame no fio é `2^24-1`), `MAX_EDGE_ROUTING_LEN=0xFFFFFF`,
  tag AEAD = 16 bytes, `IK_FAILURE_THRESHOLD=1` (uma falha de IK por processo
  força XX no próximo connect — a contagem é da orquestração, o limiar e a
  decisão são daqui).

## 2. Chaves Curve25519 e DH (glue)

- Chave privada: 32 bytes crus; outro comprimento é erro
  `invalid Curve25519 key encoding`. Chave pública Djb: 32 bytes crus —
  **qualquer** 32 bytes parseiam (validação é no uso, não no parse). Forma
  serializada Signal: `0x05 || pub32` (33 bytes); parse exige prefixo `5` e
  33 bytes (vazio tem erro próprio `missing public key type identifier`).
- Clamp (aplicado dentro de pub-derivation, DH e assinatura; a entrada não
  precisa vir clampada): `k[0] &= 248; k[31] = (k[31] & 127) | 64`.
- `public_key(priv)` = X25519(clamp(priv), basepoint 9), u-coordinate
  little-endian. Geração de keypair: 32 bytes aleatórios clampados na
  geração (bits de clamp observáveis na privada gerada).
- `agreement(priv, pub)` = X25519(clamp(priv), u(pub)) onde u é interpretado
  como elemento de campo mod `p = 2^255-19` (encodings não-canônicos e bit
  255 são reduzidos/mascarados pelo campo — comportamento pinado nos
  vetores). Se o segredo compartilhado é **todo zero** (pub de ordem
  pequena), é erro `Curve25519 cryptographic operation failed`, nunca um
  segredo zero utilizável. No handshake isso vira `Crypto(<msg>)`.

## 3. NoiseState genérico (AES-256-GCM + SHA-256)

- `new(pattern, prologue)`: nome `<= 32` bytes é zero-padded a 32 (**não**
  hasheado); `> 32` vira `SHA256(nome)`. `h = salt = key = nome32`, contador
  0, depois `authenticate(prologue)`. Qualquer comprimento de pattern é
  aceito (inclusive vazio); `new` não falha por pattern.
- `authenticate(d)`: `h = SHA256(h || d)` (MixHash). `hash()`/`salt()`
  expõem o estado atual.
- `mix_key(ikm)`: contador zera **antes**; HKDF-SHA256(salt=salt atual,
  ikm) expand 64 bytes, info vazia → novo salt = 1ª metade, nova key = 2ª
  metade. Ikm vazio e ikm longo são aceitos.
- `encrypt(pt)`: AES-256-GCM(key, nonce=IV(contador), aad=h, pt) + tag 16;
  contador incrementa; `authenticate(ciphertext)`. `encrypt_into(pt, out)`
  anexa ao `out` existente (prefixo preservado) e autentica só o trecho
  anexado. `IV(c)` = 8 bytes zero + `c` u32 BE.
- `decrypt(ct)`: aad = h anterior, nonce = IV(contador), contador
  incrementa, em sucesso `authenticate(ct recebido)`. **Assimetrias
  pinadas:** falha de AEAD consome o contador mas **não** atualiza o hash;
  `decrypt` de ct com menos de 16 bytes é erro de decrypt (AEAD) e também
  consome contador; `decrypt_into` com menos de 16 bytes é
  `CiphertextTooShort` **antes** de consumir contador (o próximo nonce é o
  mesmo). `decrypt_into` anexa o plaintext ao `out`; em erro de AEAD o
  conteúdo do `out` é não-especificado (comprimento pinado nos vetores).
- Contador: u32; o valor `2^32-1` **nunca** é usado como nonce — ao tentar
  usar contador `u32::MAX`, erro `CounterExhausted` antes de cifrar/decifrar
  (nonce nunca reusa, nunca dá wrap). `mix_key` é o único reset.
- `split()`: HKDF-SHA256(salt, ikm vazio) expand 64 → write = 1ª metade,
  read = 2ª. Os dois lados derivam o mesmo par: iniciador escreve com a 1ª
  e lê com a 2ª; respondedor lê com a 1ª e escreve com a 2ª. **Não há
  rekey** no transporte Noise do WA: chave nova só com handshake novo
  (reconnect). Quem precisar de rekey está fora do protocolo.

## 4. XEdDSA (Signal, Curve25519)

Assinatura de 64 bytes `R(32) || s(32)` sobre mensagem arbitrária, com a
chave pública Montgomery (u-coordinate) como identidade. É o esquema da
cadeia de certificados (§6) e do glue Signal.

- **Sign(priv, msg, randomness64)**: clamp(priv) → escalar `a`; `A = a·B`
  (Edwards); se o bit de sinal de `A` é 1, `a = -a` e o bit é limpo
  (normalização: a pública Edwards canônica tem sinal 0 e corresponde ao
  mesmo u). Nonce: `r = SHA512(0xFE || 0xFF×31 || a_bytes || msg ||
  randomness64) mod l`. `R = r·B`. Desafio `h = SHA512(R_bytes ||
  A_bytes_com_sinal_0 || msg) mod l`. `s = r + h·a mod l`. Assinatura =
  `R_bytes || s_bytes`, com o bit de sinal original de `A` transportado no
  bit 511 (bit alto do último byte de `s`).
- **Verify(pub_u, msg, sig) → bool** (nunca erro, nunca trap; qualquer
  entrada malformada é `false`): sig precisa ter exatamente 64 bytes; pub
  exatamente 32. Rejeita u não-canônico (`u >= p`), u = -1, u cuja
  conversão Montgomery→Edwards não existe (ponto da twist) e ponto Edwards
  de ordem pequena. O bit de sinal do ponto Edwards vem do bit 511 da
  assinatura. `s` com bit de sinal mascarado precisa ser `< 2^253` (top 3
  bits zerados); `s` em `[l, 2^253)` é **aceito** e reduzido mod l
  (assimetria vs Ed25519 estrito — pinada). Equação: `[s]B == R + [h]A` com
  `h = SHA512(R_bytes || A_encoding_com_sinal || msg) mod l`, comparação do
  `R` recomputado byte-a-byte com os 32 primeiros bytes da assinatura (R
  não-canônico, portanto, rejeita).
- Constante-tempo onde o oráculo é: comparação final e seleção de sinal não
  vazam por timing de forma observável nos checks; não introduzir early-exit
  dependente de segredo no caminho de verify/sign.

## 5. Mensagens protobuf do handshake

Wire protobuf padrão, campos `bytes` (length-delimited), presença explícita
(campo presente vazio ≠ ausente — a distinção decide fallback no IK):

- `HandshakeMessage { clientHello=2, serverHello=3, clientFinish=4 }`
- `ClientHello { ephemeral=1, static=2, payload=3 }` (+ campos estendidos
  4–10 existem no schema e são ignorados no parse; nunca emitidos)
- `ServerHello { ephemeral=1, static=2, payload=3 }`
- `ClientFinish { static=1, payload=2 }` (+ estendidos ignorados)
- `CertChain { leaf=1, intermediate=2 }`,
  `NoiseCertificate { details=1, signature=2 }`,
  `Details { serial=1 u32, issuerSerial=2 u32, key=3 bytes,
  notBefore=4 u64, notAfter=5 u64 }`

Builders não validam (ephemeral de qualquer tamanho codifica; campo bytes
vazio presente é emitido). Parse: campos desconhecidos ignorados, campo
duplicado = último vence, varint não-canônico aceito, wire type errado/
truncamento/overrun/campo 0 = erro de decode protobuf tipado.
`parse_server_hello_body`: exige `serverHello` presente (senão
`IncompleteResponse`) e, **se** ephemeral presente, exige 32 bytes (senão
`InvalidLength{name="server ephemeral key", expected=32, got}`). Não exige
static/payload. `parse_server_hello` (forma XX): além disso exige os três
campos presentes (faltante = `IncompleteResponse`).

## 6. Cadeia de certificados e política

`verify_chain(chain_bytes, static_pub, policy, root_pub)` — estrutural sempre,
assinaturas conforme política:

1. Decode `CertChain` (erro protobuf propaga como `ProtoDecode`).
   Intermediate e leaf presentes, senão `CertVerification("Missing
   intermediate cert" / "Missing leaf cert")`.
2. Intermediate details presente e decodificável; `issuerSerial` ausente
   conta como 0; diferente de 0 → `CertVerification("Unexpected intermediate
   issuer serial: got {n}, expected 0")`. Key ausente/vazia →
   `"Intermediate details missing key"`; key ≠ 32 bytes →
   `"Intermediate details key is not 32 bytes"`.
3. Assinatura do intermediate: XEdDSA(root_pub, intermediate.details_bytes)
   — sobre os bytes **exatos** do campo details, não re-codificados.
4. Leaf details presente/decodificável; `leaf.issuerSerial` precisa ser
   igual a `intermediate.serial` como opcionais (ausente ≠ presente, mesmo
   com valor 0) → senão `"Leaf issuer serial mismatch: got {a:?}, expected
   {b:?}"`. `leaf.key` precisa ser byte-igual ao static decifrado (ausente
   conta como vazio) → senão `"Cert key does not match decrypted static
   key"`. Essa ligação estrutural roda **também** no bypass.
5. Assinatura do leaf: XEdDSA(intermediate_key, leaf.details_bytes).
6. Sucesso strict devolve a cadeia verificada `{intermediate_key,
   intermediate_not_before, intermediate_not_after, leaf_key (= static),
   leaf_not_before, leaf_not_after}` com ausentes = 0 e cast u64→i64 com
   wrap (valores ≥ 2^63 viram negativos — pinado). **Validade temporal não é
   conferida aqui** (cadeia expirada verifica; quem barra é o
   `select_pattern`). Seriais não fazem parte do resultado.

Passo de assinatura (`verify_cert_step`): sob bypass, retorna sucesso
imediatamente — **inclusive com assinatura ausente** (pinado). Sob strict:
assinatura ausente → `"Missing {intermediate|leaf} signature"`; issuer key
que não parseia como Djb → `"Invalid {label} issuer key (not
Djb/Curve25519)"` (inalcançável com 32 bytes, mas a mensagem existe); verify
falso → `"{label} signature failed XEdDSA verify"`. Tudo dentro de
`CertVerification(...)` com prefixo de display
`Server certificate verification failed: `.

Política é valor, não flag global: `Strict` (default) verifica as duas
assinaturas e permite reusar cadeia cacheada; `DangerSkipCertChainVerify`
(teste/mock apenas) pula só as duas assinaturas — framing, crypto,
estrutural e ligação leaf↔static continuam — e uma cadeia aceita sob bypass
**nunca** é lida nem escrita no cache confiável: o resultado do handshake
carrega `server_cert_chain = none` sob bypass, sempre. `verify_server_cert`
público é sempre strict com a raiz WA, sem variante bypass.

## 7. Handshakes WA (cliente)

Prologue = header de conexão (§1/§8). Payload do cliente é opaco aqui
(ClientPayload é parcela 4). Ephemeral injetado nos checks; em produção,
gerado por handshake e nunca reusado entre handshakes (exceto o reuso
deliberado do fallback).

### XX (primeiro connect/pairing)

```
init(pattern XX, prologue); authenticate(e_pub)
→ ClientHello{ephemeral=e_pub}
← ServerHello{ephemeral, static_ct, payload_ct}   (parse forma XX)
authenticate(server_e_pub); mix_key(DH(e_priv, server_e_pub))        [ee]
static_pub = decrypt(static_ct)   (≠32 bytes → InvalidKeyLength)
mix_key(DH(e_priv, static_pub))                                       [es]
cert_bytes = decrypt(payload_ct); verify_chain(cert_bytes, static_pub, policy, root)
encrypted_static = encrypt(s_pub)
mix_key(DH(s_priv, server_e_pub))                                     [se]
encrypted_payload = encrypt(payload)
→ ClientFinish{static=encrypted_static, payload=encrypted_payload}
split() → write/read; resultado carrega a cadeia só se strict verificou
```

Erros de parse do ServerHello são **embrulhados**:
`CertVerification("Error parsing server hello: {erro}")`; erros de
verificação idem: `CertVerification("Error verifying server cert: {erro}")`
(prefixo duplo no display — pinado). Erros de decrypt/DH propagam sem
embrulho. `finish()` antes do ServerHello = `IncompleteResponse` nas duas
políticas. `build_client_hello` é puro (repetir devolve os mesmos bytes);
ler o ServerHello duas vezes falha na segunda (transcript já avançou).
Respondedor espelha: `authenticate(client_e_pub)`, gera e_pub,
`authenticate(e_pub)`, `mix ee`, `encrypt(static_pub)`, `mix es`
(DH(s_priv, client_e_pub)), `encrypt(cert_chain)`, depois
`decrypt(client_static)`, `mix se` (DH(e_priv, client_static)),
`decrypt(payload)`, split invertido.

### IK (reconnect com static cacheado)

Pré-mensagem `<- s`: o static do servidor é conhecido antes de começar.

```
init(pattern IK, prologue)
authenticate(server_static_pub)                 [pré-mensagem]
authenticate(e_pub)                             [e]
mix_key(DH(e_priv, server_static_pub))          [es]
encrypted_static = encrypt(s_pub)               [s]
mix_key(DH(s_priv, server_static_pub))          [ss]
encrypted_payload = encrypt(payload)            [0-RTT]
→ ClientHello{ephemeral, static=encrypted_static, payload=encrypted_payload}
← ServerHello (parse body; erros NÃO embrulhados)
se static presente (mesmo vazio) → Fallback (carryover: ephemeral, static,
   payload e os bytes crus do ServerHello; nada é decifrado neste ramo)
senão: ephemeral e payload obrigatórios (faltante = IncompleteResponse)
authenticate(server_e_pub); mix ee; mix se (DH(s_priv, server_e_pub))
decrypt(payload)  — autentica o transcript; o plaintext (cert) é
   DESCARTADO sem parse nem verificação (qualquer plaintext AEAD-válido
   aceita — pinado); a cadeia cacheada continua autoritativa
split() → Continue(write, read)  (sem cadeia nova no resultado)
```

`build_client_hello` do IK **muta** o transcript: chamar duas vezes produz
bytes diferentes e invalida o handshake (assimetria vs XX — pinada; a forma
segura é o typestate que consome: construir uma vez, aguardar ServerHello).
Cache errado: o respondedor não decifra o ClientHello e o cliente não
decifra um ServerHello genuíno — erro AEAD dos dois lados.

### XXfallback (IK rejeitado)

O servidor respondeu ao IK com ServerHello em forma XX (`static` presente).
Re-init com pattern XXfallback e `authenticate(e_pub)` reusando o ephemeral
**já enviado** no ClientHello do IK; daí em diante é o fluxo XX a partir do
ServerHello (mesmos passos, mesmos embrulhos de erro, mesma política),
com o payload original do IK. ServerHello construído sob pattern XX (não
fallback) é rejeitado no decrypt — o nome do pattern está no transcript.
`finish()` antes do ClientFinish = `IncompleteResponse`.

### Seleção de padrão

`select_pattern(registered, cached_chain?, ik_failures, now_secs, policy)`:
IK (carregando `leaf.key` como static esperado) somente se **todas**:
política reusa cache (strict), device registrado, `ik_failures < 1`, cadeia
cacheada presente, `signature_verified` verdadeiro, e `now` em
`[not_before, not_after)` para leaf **e** intermediate. Qualquer outra
combinação é XX. Fronteiras pinadas: `now == not_before` aceita,
`now == not_after` rejeita.

## 8. Framing e edge routing

- Frame = `[header opcional] || len u24 BE || payload`. Payload
  `>= 2^24` → `FrameTooLarge{max=2^24, got=len}` antes de escrever qualquer
  byte. Formas: `encode_frame` (novo buffer), `encode_frame_into` (limpa o
  destino), `append_frame_into` (anexa, frames empilhados back-to-back),
  `append_frame_header_into(payload_len, header, out)` (só prefixo, para o
  chamador escrever/cifrar o payload no lugar; em erro de oversize o destino
  fica byte-idêntico).
- Decoder incremental: acumula fragmentos, `pending_frame_len()` expõe o
  comprimento declarado com ≥3 bytes sem consumir, `buffered_len()` é o
  acumulado, `decode_frame()` só entrega frame completo (vários coalescidos
  saem um a um, frame vazio é frame), `clear()` descarta parcial. O decoder
  confia no comprimento declarado: prefixo corrompido para cima retém o
  frame (nunca entrega curto nem empresta bytes do próximo), lixo de
  comprimento dessincroniza sem resync (comportamento pinado). Declarar
  16 MiB sem enviar não pode reservar 16 MiB (teto de reserva eager —
  propriedade de memória, declarada; o comportamento funcional é reter).
  `feed_owned`/`feed_owned_after_idle` são equivalentes funcionais a `feed`
  (adoção de buffer é propriedade de alocação, fora dos checks; resultado
  decodificado é idêntico, inclusive com frame parcial em andamento e após
  idle). Orçamento do chamador: `pending_frame_len() > max` →
  `FrameTooLarge{max, got=pending}` antes de remontar (handshake usa
  `max = 2^24-1`).
- Edge routing: preintro = `ED\0\1 || len u24 BE || dados`, máximo
  `0xFFFFFF` (acima → `RoutingInfoTooLarge`, mensagem exata nos vetores).
  Header de handshake: routing presente e válido (inclusive vazio) →
  preintro + header WA, `used=true`; ausente ou oversized → só header WA,
  `used=false`, **sem erro** (fallback silencioso; erro só no builder do
  preintro).

## 9. Transporte cifrado e contadores

- `NoiseCipher(key32)`: AES-256-GCM(key, IV(contador explícito), aad vazio)
  + tag 16. Formas allocating e in-place produzem bytes idênticos; decrypt
  in-place remove a tag. Contador é do chamador neste nível (inclusive
  `u32::MAX` cifra aqui — a disciplina de nunca usar MAX é da camada de
  contadores abaixo).
- Escrita (`FrameEncoder`): contador começa em 0, cada frame é
  `len_u24 || encrypt_with_counter(contador, plaintext)`, contador incrementa
  **só após** sucesso. Contador em `u32::MAX` → `CounterExhausted` antes de
  cifrar, frames já staged preservados (MAX nunca é nonce). `poison()` apos
  falha de transporte aposenta a chave para sempre: todo encode seguinte é
  erro kind `Poisoned` (`noise sender disabled after a transport failure;
  reconnect to rekey`), nada é escrito, contador não avança — a única
  recuperação é reconnect com handshake novo (rekey = handshake). Oversize
  de plaintext é erro kind `Framing` e preserva o staged.
- Leitura: contador começa em 0, decrypt in-place com o contador atual,
  incrementa **só após** sucesso (frame não-autenticado nunca dessincroniza
  o contador). Contador em `u32::MAX` → `CounterExhausted` antes de
  decifrar. Leituras concorrentes serializam contador+decrypt+incremento.
- Não há rekey, janela de replay nem contador negociado: os dois lados contam
  frames a partir de 0 em cada direção, independentes.

## 10. Erros (taxonomia que o Verifier cobra)

- `NoiseError`: `InvalidPatternLength{expected,got}` (existe no tipo, nenhum
  caminho atual produz), `Encrypt(provider)`, `Decrypt(provider)`,
  `CiphertextTooShort`, `HkdfExpandFailed`, `InvalidKeyLength{name,expected,
  got}` (idem, sem produtor atual no NoiseState), `CounterExhausted`,
  `FrameTooLarge{max,got}`. Displays exatos nos vetores; `Encrypt/Decrypt`
  carregam o erro do provedor como source (`AES-GCM authentication failed`
  no caminho de decrypt).
- `HandshakeError`: `ProtoDecode(decode)`, `IncompleteResponse`,
  `Crypto(msg)`, `CertVerification(msg)`, `InvalidLength{name,expected,got}`,
  `InvalidKeyLength`, `Noise(NoiseError)`. Displays com prefixos
  (`Protobuf decoding error: `, `Crypto operation failed: `, `Server
  certificate verification failed: `, `Unexpected data length: expected
  {e}, got {g} for {name}`, `Noise protocol error: `).
- `EdgeRoutingError::RoutingInfoTooLarge`; erros de envio com kind
  `Crypto|Framing|Transport|Join|ChannelClosed|Cancelled|Poisoned`, display
  `{kind}: {causa resumida}` (causa NoiseError passa inteira; causa interna
  de poison é redigida para `external error` no display, com a causa real
  acessível separadamente), `is_transport_unavailable` para
  Transport/ChannelClosed/Poisoned.
- Panics do oráculo não são contrato: entrada alguma dos parsers/decoders/
  verify pode trapar o candidato — erro tipado ou `false`, sempre.

## 11. Invariantes (runner gera)

DH simétrico e clamp na geração; sign→verify round-trip e bit-flip rejeita;
tamper em qualquer ciphertext rejeita sem trap; ops aleatórias de NoiseState
sem trap e round-trip espelhado; ServerHello aleatório/mutado nunca produz
cadeia confiável nem trap; mutação de cadeia nunca trap; splits de framing
equivalentes ao coalescido em todo ponto de corte; bytes aleatórios no
decoder nunca trap e frame só sai completo; disciplina de contadores
(incremento só em sucesso, MAX nunca é nonce, poison permanente); parse
protobuf aleatório sem trap; equivalência de init de pattern (pad ≤32, hash
>32).
