# Cobertura — parcela 2 vs testes Rust existentes

Oráculo `whatsapp-rust` @ `3c7875effacf5bb2f584f55471f21f4dcb32b895`.
Escopo: crate `wacore/noise` inteira (src 3.101 linhas/7 arquivos incl.
test_util; benches 1 arquivo) + glue Curve25519/XEdDSA de `wacore/libsignal`,
mensagens handshake/cert de `waproto`, `select_pattern`/`FrameEncoder` de
`wacore`. Testes Rust da crate: **60** funções `#[test]` (contadas por script
sobre o clone: state 11, handshake 7, framing 30, edge_routing 8,
cert_chain_verify 4). Este contrato: **320 checks** numerados
(`checks.json`): cert.policy 1, cert.verify_chain 40, constants.table 1,
crypto.agreement 17, crypto.key_parse 7, crypto.key_parse_error 3,
crypto.public_key 9, edge_routing.handshake_header 4,
edge_routing.preintro 8, edge_routing.preintro_error 1, errors.taxonomy 20,
framing.decoder_trace 14, framing.encode 12, framing.encode_error 2,
framing.encode_into 4, framing.recv_limit 3, handshake.build_message 7,
handshake.fallback_misuse 2, handshake.fallback_transcript 4,
handshake.ik_misuse 1, handshake.ik_outcome 11, handshake.ik_transcript 2,
handshake.parse_server_hello 24, handshake.xx_misuse 4,
handshake.xx_transcript 13, noise.generate_iv 9, noise.state_trace 22,
transport.cipher 8, transport.cipher_decrypt_error 5,
transport.frame_encoder 3, transport.select_pattern 16, xeddsa.sign 8,
xeddsa.verify 24, e 11 invariantes gerados pelo runner. Fixtures: 295 casos
+ 4 misuse XX + tabela de constantes, extraídos executando o oráculo
(`oracle/`), com duas réplicas cross-validadas (abaixo).
Status por teste Rust: **C** coberto (comportamento pinado por
fixture/invariante), **P** parcial (funcional coberto, propriedade
interna/fora declarada), **F** fora de escopo declarado (alocação, retenção,
async/orquestração — o comportamento funcional do mesmo caminho é coberto
pelos checks vizinhos).
Resumo crate `wacore/noise`: **43 C, 17 P, 0 F** de 60.
Adjacentes mapeados: frame_encoder 2C/2P de 4, noise_socket 0C/1P/2F de 3,
select_pattern+política 12C de 12, integração handshake 0C/9P/1F de 10,
glue libsignal nomeado abaixo. Nenhum teste funcional do escopo ficou sem
cobertura ou declaração.

## Mapa por arquivo (todos os 60 testes da crate nomeados)

### wacore/noise/src/state.rs — 11 testes (10C/1P/0F)

- [C] `test_generate_iv`
- [C] `test_noise_state_initialization`
- [C] `test_protocol_name_short_is_zero_padded`
- [C] `test_protocol_name_long_is_hashed`
- [C] `test_encrypt_decrypt_roundtrip`
- [C] `test_mix_key`
- [C] `test_encrypt_into_decrypt_into_roundtrip`
- [C] `test_encrypt_into_matches_encrypt`
- [C] `test_noise_cipher_in_place_roundtrip`
- [C] `test_counter_exhaustion` — via invariante de contadores + spec (o
  contador do NoiseState não é injetável no oráculo; exaustão é especificada
  e o runner a cobra na camada de transporte com contador injetado)
- [P] `test_noise_state_zeroize` — zeroize não é observável no candidato;
  spec exige não vazar segredo em debug/log

### wacore/noise/src/handshake.rs — 7 testes (7C/0P/0F)

- [C] `xx_handshake_round_trip_completes`
- [C] `xx_handshake_with_strict_policy_rejects_zero_signed_chain`
- [C] `finish_without_server_hello_is_incomplete_for_both_policies`
- [C] `fallback_finish_without_server_hello_is_incomplete_for_both_policies`
- [C] `ik_handshake_round_trip_continue`
- [C] `ik_to_xx_fallback_round_trip`
- [C] `ik_with_wrong_server_static_fails_at_decrypt`

### wacore/noise/src/framing.rs — 30 testes (14C/16P/0F)

Parcial = decode/encode funcional pinado; asserção de capacidade/ponteiro/
retenção fora (propriedade de alocação, gate de bench/tamanho do Controller).

- [C] `declared_length_tracks_fragmented_and_coalesced_frames_without_consuming`
- [P] `idle_burst_detaches_a_small_read_from_the_old_buffer`
- [C] `idle_burst_preserves_a_partial_frame`
- [P] `idle_burst_copies_shared_or_oversized_small_backings`
- [P] `idle_burst_does_not_retain_a_unique_small_suffix_of_a_large_allocation`
- [C] `test_encode_frame_no_header`
- [C] `test_encode_frame_with_header`
- [C] `test_frame_decoder`
- [C] `test_frame_decoder_multiple_frames`
- [P] `consecutive_frames_are_split_out_of_one_buffer`
- [P] `growing_the_buffer_claims_a_whole_chunk`
- [P] `frame_larger_than_a_chunk_round_trips`
- [C] `frame_exactly_one_chunk_long_round_trips`
- [C] `a_retained_frame_is_not_disturbed_by_later_frames`
- [P] `a_declared_frame_cannot_reserve_more_than_it_has_sent` — retenção do
  frame declarado é C; teto de reserva é propriedade de memória declarada
  na spec
- [P] `an_exactly_consumed_oversized_buffer_is_still_released`
- [P] `an_oversized_buffer_is_released_when_a_short_tail_remains`
- [P] `a_long_residue_is_not_copied_out_of_its_buffer`
- [P] `an_oversized_buffer_is_released_once_drained`
- [C] `a_split_frame_decrypts_in_place`
- [C] `a_frame_shorter_than_its_length_prefix_is_withheld`
- [C] `append_frame_header_writes_the_length_big_endian`
- [P] `append_frame_header_reserves_room_for_the_payload`
- [C] `append_frame_header_rejects_oversize_without_writing`
- [C] `test_encode_frame_too_large`
- [P] `test_encode_frame_into_reuses_buffer`
- [C] `test_encode_frame_into_with_header`
- [P] `a_unique_read_larger_than_a_chunk_is_adopted_without_a_copy`
- [P] `shared_or_mid_frame_reads_fall_back_to_a_copy`
- [P] `a_small_unique_read_still_shares_the_accumulation_buffer`

### wacore/noise/src/edge_routing.rs — 8 testes (8C/0P/0F)

- [C] `test_build_edge_routing_preintro_basic`
- [C] `test_build_edge_routing_preintro_empty`
- [C] `test_build_edge_routing_preintro_large_length`
- [C] `test_build_edge_routing_preintro_too_large`
- [C] `test_build_edge_routing_preintro_max_size`
- [C] `test_build_handshake_header_without_edge_routing`
- [C] `test_build_handshake_header_with_edge_routing`
- [C] `test_build_handshake_header_with_oversized_routing`

### wacore/noise/tests/cert_chain_verify.rs — 4 testes (4C/0P/0F)

- [C] `verify_server_cert_rejects_fixture_with_zero_signed_certs`
- [C] `verify_server_cert_default_is_strict_and_helper_stays_strict`
- [C] `verify_server_cert_rejects_when_leaf_key_does_not_match_static`
- [C] `verify_server_cert_rejects_unexpected_issuer_serial`

### Adjacentes no escopo declarado

- `wacore/src/socket/frame_encoder.rs` (4): [C]
  `consecutive_frames_match_explicit_nonce_encryption`, [C]
  `failed_write_permanently_retires_the_key`, [P]
  `exhausted_counter_preserves_prior_frames` (contador privado no oráculo;
  invariante + spec), [P] `offloaded_and_inline_encoding_are_identical`
  (caminho offload é async, parcela 5; equivalência de bytes especificada).
- `wacore/src/socket/noise_socket.rs` (3): [P]
  `decrypt_frame_errors_on_counter_exhaustion` (invariante + spec), [F]
  `flush_boundary_invalidates_a_later_frame_before_encryption`, [F]
  `sender_future_stays_within_baseline_budget` (sender assíncrono, parcela 5).
- `src/handshake.rs` seleção/política (12): [C] os 10 `select_pattern_*`,
  [C] `cert_policy_cache_gates`, [C] `cert_policy_default_is_strict`.
  Fora declarados: `should_persist_cert_chain_*` (2, persistência parcela
  5–6; a regra "só registrado persiste" está na spec como contexto),
  `handshake_error_classification` (invalidação de cache, parcela 5;
  taxonomia de erros é C aqui), `xx_and_ik_share_same_first_frame_prologue`
  [P] (prologue/header pinados nos transcripts e edge routing; montagem do
  primeiro frame é orquestração), testes `mobile_sdk_*`/`native_companion_*`
  (5, parcela mobile #2177).
- `tests/handshake_integration.rs` (10): [P] `cold_start_xx_then_cached_ik_reconnect`,
  `strict_xx_rejects_zero_signed_chain`, `legacy_unmarked_cache_forces_xx`,
  `bypass_leaves_nothing_for_strict_to_reuse`,
  `post_xxfallback_failure_does_not_invalidate_ik_cache`,
  `ik_continue_does_not_overwrite_cached_chain`,
  `xx_after_pair_success_under_bypass_leaves_cache_empty`,
  `ik_rejected_fallback_still_verifies_fresh_chain`,
  `ik_with_stale_cache_invalidates_and_increments_counter` — decisão e
  resultados do handshake pinados aqui; persistência/invalidação/orquestração
  são parcelas 5–6. [F] `unpaired_xx_does_not_persist_cert_chain`
  (persistência).
- `wacore/src/handshake/runner.rs` (1): [F]
  `web_runners_reject_mobile_bound_devices_before_io_with_mobile_feature_off_too`
  (fronteira mobile/orquestração).
- `wacore/src/socket/error.rs` (5): [P]
  `cipher_preserves_noise_source_through_socket_error`, [P]
  `crypto_preserves_the_noise_error_type`, [F] `send_error_is_one_pointer`
  (tamanho), [P] `crypto_from_an_untyped_source_still_carries_its_message`,
  [F] `marshal_preserves_binary_error_source` (codec, parcela 1).
- Glue `wacore/libsignal` nomeado: [C]
  `ordinary_and_prepared_reject_noncanonical_and_low_order_public_keys`
  (parte ordinary; prepared é parcela 3), [C]
  `ordinary_and_prepared_signature_boundaries_preserve_xeddsa_unreduced_s`
  (idem), [C] `key_encodings_and_cached_signatures` (encodings; cache de
  assinatura é propriedade interna), [C] `rfc7748_alice_bob`, [C]
  `rfc7748_low_order_aliases_reject_and_valid_high_bit_alias_agrees`, [C]
  `signatures_and_rejections`, [C]
  `rfc8032_signature_with_montgomery_public_key`. Fora (parcela 3):
  prepared verifying/signing keys, batch generation/agreement, serde de
  chaves, CBC/HKDF/HMAC do provider, restante do libsignal.

## Superfície pública × contrato

| Módulo | Superfície | Contrato |
|---|---|---|
| state | NoiseState, NoiseCipher, NoiseKeys, generate_iv | traces completos + cipher por contador + invariantes |
| handshake | NoiseHandshake, HandshakeUtils, Xx/Ik/XxFallback states, XxClientFinish, IkAwaitingServerHello, outcomes, NoiseCertPolicy, VerifiedServerCertChain, WA_CERT_PUB_KEY | transcripts byte-a-byte dos 3 padrões, matriz cert, builders/parsers, misuse |
| framing | encode_frame(_into), append_frame(_header)_into, FrameDecoder, FrameBuf | encode por tamanho/header, traces do decoder, recv limit; FrameBuf Vec/BytesMut é forma de buffer (bytes idênticos) |
| edge_routing | build_edge_routing_preintro, build_handshake_header, handshake_header, MAX_EDGE_ROUTING_LEN, EdgeRoutingError | comprimentos incl. máximo, fallback silencioso |
| error | NoiseError/Result | taxonomia display/debug/source |
| libsignal glue | PrivateKey/PublicKey/KeyPair (parse, pub, agreement, sign, verify) | crypto_keys + xeddsa; prepared/batch/serde fora |
| waproto msgs | HandshakeMessage/CertChain builders+decode | handshake_messages + cert_chain; campos estendidos ignorados |
| wacore adjacente | select_pattern, FrameEncoder, EncryptSendError (kind/display/cause) | matriz de seleção, sequência/poison/oversize, taxonomia |

## Assimetrias pinadas (contrato, não bug do port)

- Pattern ≤32 zero-padded, >32 hasheado; XXfallback (36) hasheado, XX/IK (32)
  padded — trocar quebra o transcript.
- `decrypt` curto/tamper consome contador sem atualizar hash;
  `decrypt_into` curto é `CiphertextTooShort` sem consumir contador.
- Contador `u32::MAX` nunca é nonce em NoiseState/transporte, mas
  `NoiseCipher` com contador explícito MAX cifra (disciplina é da camada
  acima).
- XEdDSA aceita `s ∈ [l, 2^253)` reduzido mod l; sign bit transportado no
  bit 511; u não-canônico/twist/ordem pequena rejeita no verify, mas DH
  reduz u mod p e só rejeita segredo todo-zero.
- Bypass pula assinatura ausente também; estrutural e leaf↔static rodam
  sempre; cadeia sob bypass nunca vira confiável (`server_cert_chain=none`).
- Validade temporal não é conferida na verificação (expirada verifica);
  `select_pattern` barra com janela `[not_before, not_after)` nos dois
  certs; cast u64→i64 com wrap nos campos da cadeia.
- `leaf.issuerSerial` × `intermediate.serial` comparam como opcionais
  (ausente ≠ 0 presente); `intermediate.issuerSerial` ausente conta 0.
- XX embrulha erro de parse/cert em `CertVerification` com prefixo duplo;
  IK não embrulha nada. IK: `static` presente mesmo vazio = fallback (antes
  de exigir ephemeral/payload, depois de validar comprimento do ephemeral
  presente); cert payload do IK é decifrado e descartado sem parse.
- `build_client_hello` XX é puro; IK muta o transcript (segunda chamada
  produz outros bytes).
- Builders protobuf não validam comprimento; campo bytes vazio presente é
  emitido e parseia como presente; duplicado = último vence; varint
  não-canônico aceito.
- Framing: payload `>= 2^24` erro no encode, decoder confia no comprimento
  declarado e não ressincroniza; edge routing oversized cai para header WA
  sem erro, routing vazio presente usa preintro de comprimento 0.
- Display de erro de envio resume a causa: causa NoiseError passa, causa
  interna de poison vira `external error` no display (causa real acessível
  separadamente).
- Não há rekey no transporte: poison/exaustão só se resolve com reconnect +
  handshake novo.

## Fora de escopo declarado (gaps)

- Alocação/retenção/capacidade/identidade de ponteiro do decoder e buffers
  (16 testes P de framing + propriedades vizinhas); reserva eager tem teto
  especificado, não medido por check. Bench (4 benches divan de framing/
  cipher) é gate do Controller, não check.
- Zeroize e tempo constante como propriedades observáveis: especificados,
  não cobrados por fixture.
- Provedor AEAD alternativo (`NoiseCipher::with_provider`,
  `TransportAeadFactory`): só o provedor padrão é contrato.
- Prepared verifying/signing keys, batch DH/geração, serde de chaves
  (parcela 3); ClientPayload e demais mensagens waproto (parcela 4).
- Socket assíncrono, sender offload, flush/batching, TLS/WS, orquestração
  de conexão, persistência/invalidação de cache, contagem de falhas IK por
  processo, timeout de 20s do handshake (constante registrada; enforcement
  é parcela 5), handshake mobile (#2177).
- Panics do oráculo não viram contrato: responder de teste do oráculo
  panica em decrypt inválido (harness de teste, não API); `unwrap` internos
  em campos protobuf já validados. Candidato não pode trapar em nenhuma
  entrada dos parsers/decoders/verify — invariantes cobrem.
- Issues abertas do inventário: nenhuma é dona desta parcela (#2388
  send/grupos, #2312 libsignal/retry, #2177 mobile, #1825 sem ação).
  Nenhuma foi sacrificada: IK/fallback/cert são o caminho que #2388/#2312
  atravessam, pinado byte-a-byte para o port não "consertar" por acidente.

## Réplicas cross-validadas (honestidade do extrator)

- **Sucesso strict da cadeia:** a privada da raiz WA é desconhecida, logo
  nenhum sucesso strict existe sob `WA_CERT_PUB_KEY`. Os casos de sucesso
  usam raiz de teste através de réplica linha-a-linha de `verify_chain`
  sobre primitivas públicas (decode waproto + `verify_signature`), com raiz
  e política parametrizadas — a mesma API que a PUBLIC_SPEC manda o
  candidato expor (default de produção = raiz WA pinada). Cross-validação:
  todos os 40 casos rodam também na réplica com raiz WA/strict e são
  comparados a `HandshakeUtils::verify_server_cert` real (código + mensagem
  exata); divergência aborta a extração. Não divergiu.
- **Transcripts byte-a-byte:** as máquinas de estado geram ephemeral
  internamente; os transcripts dirigem `NoiseHandshake` com chaves fixas
  replicando a ordem de passos das máquinas (inclusive embrulhos de erro).
  Cross-validação: cada cenário XX/IK/fallback aplicável roda também nas
  máquinas reais com respondedor montado do ClientHello da máquina;
  aceite/rejeição, presença de cadeia e mensagens de erro comparados;
  divergência aborta. Não divergiu. A API do candidato recebe ephemeral
  injetado (efeito), como a parcela 0 já mandava.
- Contadores de transporte em `u32::MAX`: privados no oráculo, não
  extraíveis por fixture; comportamento tirado dos testes nomeados do
  oráculo e cobrado por invariante com contador injetado no candidato.

## O que os fixtures representam (e o que não)

- Todo valor esperado foi produzido executando o oráculo (`oracle/`), nunca
  calculado à mão — exceto as duas réplicas acima, declaradas e
  cross-validadas. Entradas são do designer, saídas observadas, incluindo
  as assimetrias listadas.
- Não representa: rede/servidor WhatsApp real, cadeia real assinada pela
  raiz WA (indisponível), alocação/performance, concorrência do socket,
  comportamento sob provedor AEAD alternativo.
- Chaves/IDs fictícios (padrões repetidos); nenhuma PII, nenhum vetor de
  captura de produção.
