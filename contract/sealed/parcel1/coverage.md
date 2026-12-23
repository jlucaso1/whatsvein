# Cobertura — parcela 1 vs testes Rust existentes

Oráculo `whatsapp-rust` @ `3c7875effacf5bb2f584f55471f21f4dcb32b895`,
crate `wacore/binary` inteira (src 13.890 linhas/16 arquivos incl. gerado;
tests 942; benches 1.065; fuzz 2 targets — baseline em `bench/`).
Testes Rust: **185** funções `#[test]` (contadas por script sobre o clone).
Este contrato: **938 checks** numerados (`checks.json`):
attrs.parser_owned 3, attrs.parser_ref 2, binary.decode 86, binary.decode_error 6, binary.decode_wire 39, binary.decode_wire_error 72, binary.encode 92, binary.encode_error 3, binary.entrypoint_error 54, binary.entrypoint_ok 32, binary.reencode 86, binary.reencode_wire 39, diagnostics.node_summary 10, diagnostics.observe_jid 1, diagnostics.observe_str 1, diagnostics.observed_id 1, diagnostics.protocol_text 1, encoder.direct 18, error.taxonomy 18, invariant.attrs_parser_never_trap 1, invariant.decode_bitflips_never_trap 1, invariant.decode_prefixes_never_trap 1, invariant.decode_random_never_trap 1, invariant.jid_constructed_roundtrip 1, invariant.jid_parse_never_trap 1, invariant.marshal_variants_equivalence 1, invariant.roundtrip_generated 1, invariant.roundtrip_lossless_subset 1, invariant.serde_roundtrip_generated 1, invariant.stream_tree_equivalence 1, invariant.token_lookup_mutation 1, invariant.zlib_mutation_never_trap 1, jid.conversions 1, jid.ctor 9, jid.identity 8, jid.long_user 1, jid.server_matrix 1, jid.text 91, jid.transform 8, jid.wire 99, marshal.failing_writer 4, marshal.variants 11, node.api 14, serde.components 1, serde.deserialize 15, serde.node 7, stream.depth 1, stream.fanout 2, stream.into_inflated 4, stream.malformed 13, stream.walk 31, tokens.consts 1, tokens.lookups 1, tokens.table 1, zlib.pool 2, zlib.pooled 16, zlib.pooled_corrupt 8, zlib.read_to_end 5, zlib.reader 6.
Casos de fixture por arquivo e invariantes gerados pelo runner estão em
`checks.md`. Status por teste Rust: **C** coberto (comportamento pinado por
fixture/invariante), **P** parcial (comportamento coberto, propriedade
interna/fora declarada), **F** fora de escopo declarado (alocação, inline,
zero-copy, retenção — não observável no candidato Blood; o comportamento
funcional do mesmo caminho é coberto pelos checks vizinhos).
Resumo: **169 C, 4 P, 12 F** de 185.
Nenhum teste funcional ficou sem cobertura ou declaração.

## Mapa por arquivo (todos os 185 testes nomeados)


### src/attrs.rs — 3 testes (3C/0P/0F)

- [C] `rejected_values_do_not_become_nested_error_payloads`
- [C] `required_getters_keep_reporting_missing_and_invalid_separately`
- [C] `coerce_protocol_bool_accepts_wire_forms`

### src/consts.rs — 3 testes (3C/0P/0F)

- [C] `xx_is_padded_to_hashlen`
- [C] `ik_is_padded_to_hashlen`
- [C] `xxfallback_is_unpadded_36_bytes`

### src/decoder.rs — 28 testes (28C/0P/0F)

- [C] `test_decode_node`
- [C] `test_decode_nibble_packing`
- [C] `test_invalid_nibble_rejection`
- [C] `test_empty_input`
- [C] `test_truncated_u16`
- [C] `test_truncated_u20`
- [C] `test_truncated_u32`
- [C] `test_binary8_length_exceeds_buffer`
- [C] `test_binary20_length_exceeds_buffer`
- [C] `test_list8_size_exceeds_data`
- [C] `malformed_attribute_lists_keep_their_errors`
- [C] `test_invalid_token`
- [C] `test_ad_jid_rejects_invalid_domain_type`
- [C] `test_read_bytes_exact_length`
- [C] `test_read_bytes_exceeding_length`
- [C] `test_u20_encoding`
- [C] `test_bytes_left`
- [C] `test_hex_packed_decoding`
- [C] `packed_scratch_handles_short_long_and_odd_values`
- [C] `test_nibble_packed_odd_length`
- [C] `test_empty_packed_string`
- [C] `test_invalid_nibble_value_12`
- [C] `test_invalid_nibble_value_13`
- [C] `test_invalid_nibble_value_14`
- [C] `test_nested_nodes`
- [C] `deeply_nested_at_cap_decodes`
- [C] `deeply_nested_one_past_cap_is_rejected`
- [C] `deeply_nested_far_past_cap_is_rejected`

### src/encoder.rs — 29 testes (27C/1P/1F)

- [P] `encode_tables_match_the_ladders_they_replaced` — via classificação exaustiva de strings; tabela interna fora
- [F] `the_hint_tape_stays_five_bytes_wide` — largura interna da hint tape
- [C] `the_legacy_spelling_never_reaches_the_wire`
- [C] `test_encode_node`
- [C] `test_nibble_packing`
- [C] `test_list_size_list8_boundary`
- [C] `test_list_size_list16_boundary`
- [C] `test_list_size_empty`
- [C] `test_hex_validation`
- [C] `test_nibble_validation`
- [C] `test_binary_length_boundaries`
- [C] `test_node_with_255_children`
- [C] `test_node_with_256_children`
- [C] `test_packed_max_boundary`
- [C] `test_empty_string_encoding`
- [C] `test_empty_string_roundtrip`
- [C] `test_jid_length_heuristic`
- [C] `test_jid_parser_preserves_non_numeric_device_suffix`
- [C] `test_jid_parser_preserves_non_numeric_agent_suffix`
- [C] `test_ad_jid_domain_type_lid`
- [C] `test_ad_jid_domain_type_whatsapp`
- [C] `test_ad_jid_domain_type_whatsapp_ignores_hidden_agent`
- [C] `test_jid_string_vs_direct_encoding_matches`
- [C] `test_direct_constructed_hosted_encodes_correct_domain_type`
- [C] `test_long_string_skips_classification`
- [C] `test_bot_jid_with_device_round_trips_via_jid_pair`
- [C] `test_call_jid_round_trips_via_jid_pair`
- [C] `ad_jid_device_is_one_byte_wide_unlike_interop`
- [C] `test_typed_non_ad_jid_with_device_round_trips_via_jid_pair`

### src/jid.rs — 43 testes (41C/2P/0F)

- [P] `packed_identity_preserves_owned_borrowed_hashes_and_field_distinctions` — eq/hash_equal cobertos; valor exato do hash fora
- [P] `observation_hash_requires_a_secret_key_and_fails_closed_without_entropy` — forma/estabilidade cobertas; chave secreta e wasm fora
- [C] `the_two_spellings_agree_when_the_agent_is_not_zero`
- [C] `a_dotted_number_on_a_phone_user_is_the_inert_agent`
- [C] `every_input_direction_collapses_the_legacy_spelling`
- [C] `serde_collapses_the_legacy_spelling_too`
- [C] `the_two_spellings_share_every_derived_key`
- [C] `is_psa_matches_system_jid_in_both_user_namespaces`
- [C] `is_psa_rejects_regular_and_non_pn_jids`
- [C] `display_reads_back_every_stack_buffer_shape`
- [C] `phash_form_writes_the_agent_position_as_zero_like_wa_web`
- [C] `inert_agent_stays_out_of_identity`
- [C] `display_eq_matches_owned_and_borrowed_jids_without_normalizing`
- [C] `display_eq_jid_uses_only_rendered_components`
- [C] `owned_and_borrowed_jids_compare_without_conversion`
- [C] `server_deserializes_borrowed_and_owned_strings`
- [C] `observe_redacts_phone_but_not_lid_or_group`
- [C] `borrowed_parser_matches_owned_fast_path_and_bot_classification`
- [C] `decimal_fast_path_matches_u16_from_str`
- [C] `fast_parse_pins_the_separator_rules_per_server`
- [C] `test_jid_parsing_and_display_roundtrip`
- [C] `test_special_from_str_parsing`
- [C] `test_manual_jid_formatting_edge_cases`
- [C] `test_invalid_jids_should_fail_to_parse`
- [C] `out_of_range_device_parses_as_no_device`
- [C] `test_is_hosted_device_detection`
- [C] `is_same_chat_as_matches_rendered_chat_identity`
- [C] `test_hosted_device_filtering_for_groups`
- [C] `test_jid_pn_factory`
- [C] `test_jid_lid_factory`
- [C] `test_jid_group_factory`
- [C] `test_jid_pn_device_factory`
- [C] `test_jid_lid_device_factory`
- [C] `test_to_user_jid_maps_hosted_to_account_server`
- [C] `with_device_hosting_preserves_addressing_family`
- [C] `server_with_hosting_matrix`
- [C] `test_status_broadcast_jid`
- [C] `test_jid_to_non_ad_preserves_user_server`
- [C] `test_to_non_ad_string_matches_to_non_ad_to_string`
- [C] `to_non_ad_arc_str_matches_to_non_ad_string`
- [C] `test_into_non_ad_matches_to_non_ad`
- [C] `test_jid_factories_with_string_types`
- [C] `test_jid_format_parity`

### src/marshal.rs — 16 testes (16C/0P/0F)

- [C] `interop_jid_carries_its_integrator_onto_the_wire`
- [C] `ad_jid_round_trips_equal_through_the_wire_and_through_text`
- [C] `test_marshaled_node_size_matches_output`
- [C] `test_exact_matches_plain_for_all_string_shapes`
- [C] `test_marshaled_node_ref_size_matches_output`
- [C] `test_marshal_matches_marshal_to_bytes`
- [C] `test_marshal_ref_matches_marshal_ref_to_bytes`
- [C] `test_marshal_to_vec_matches_marshal_to`
- [C] `test_marshal_ref_to_vec_matches_marshal_ref_to`
- [C] `test_marshal_exact_matches_marshal_to_bytes`
- [C] `exact_paths_match_the_streaming_writer_on_a_large_payload`
- [C] `test_marshal_ref_exact_matches_marshal_ref_to_bytes`
- [C] `test_marshal_auto_matches_marshal_to_bytes`
- [C] `test_marshal_ref_auto_matches_marshal_ref_to_bytes`
- [C] `test_marshal_auto_large_binary_matches_marshal_to_bytes`
- [C] `test_marshal_ref_auto_large_binary_matches_marshal_ref_to_bytes`

### src/node.rs — 16 testes (12C/0P/4F)

- [C] `node_ref_tag_accessor_handles_borrowed_and_owned_tags`
- [C] `every_attribute_count_survives_a_round_trip`
- [F] `the_inline_boundary_is_where_the_declaration_says_it_is` — capacidade inline
- [C] `comparing_a_jid_value_matches_comparing_its_rendered_form`
- [F] `borrowed_payloads_survive_moving_the_cart` — zero-copy/yoke
- [F] `yoked_attrs_ref_survives_make_transform_and_mutation` — zero-copy/yoke
- [C] `slice_bytes_views_the_backing_buffer_without_copying`
- [C] `backing_bytes_returns_what_was_decoded_verbatim`
- [F] `backing_bytes_shares_the_allocation_rather_than_copying` — identidade de alocação (bytes cobertos)
- [C] `value_ref_compares_string_and_jid_display_without_conversion`
- [C] `node_ref_serializes_same_as_node`
- [C] `nested_nodes_serialize_same`
- [C] `bytes_content_serializes_same`
- [C] `value_ref_matches_node_value`
- [C] `owned_node_ref_serializes_same_as_owned`
- [C] `slice_bytes_empty_slice_returns_empty_bytes`

### src/stream.rs — 9 testes (9C/0P/0F)

- [C] `walks_children_one_at_a_time_in_both_forms`
- [C] `close_skips_unread_children_and_continues_with_siblings`
- [C] `scalar_content_and_empty_nodes_open_without_children`
- [C] `finish_rejects_leftover_bytes_and_a_truncated_stream`
- [C] `into_inflated_after_peeking_the_root_matches_unpack`
- [C] `depth_is_capped_like_the_tree_decoder`
- [C] `empty_payload_is_refused`
- [C] `skipping_a_malformed_child_fails_like_the_tree_decoder`
- [C] `skipping_a_child_with_no_tag_or_a_non_string_key_fails_like_the_tree_decoder`

### src/token.rs — 8 testes (8C/0P/0F)

- [C] `test_single_byte_token_roundtrip`
- [C] `test_double_byte_token_roundtrip`
- [C] `test_unknown_string_returns_none`
- [C] `test_empty_string_returns_none`
- [C] `test_token_boundary_indices`
- [C] `test_almost_matching_strings`
- [C] `test_out_of_bounds_dictionary`
- [C] `lookup_matches_reference_under_byte_mutation` — invariant.token_lookup_mutation

### src/util.rs — 4 testes (4C/0P/0F)

- [C] `a_decoded_stanza_packs_back_to_the_bytes_it_arrived_as`
- [C] `unpack_bytes_strips_the_same_byte_as_unpack`
- [C] `the_format_byte_is_uncompressed_and_the_decoder_never_reads_it`
- [C] `node_bytes_are_refused_where_a_packed_payload_belongs`

### src/zlib_pool.rs — 17 testes (14C/1P/2F)

- [C] `pooled_roundtrip_small_input`
- [C] `inflate_reader_roundtrip_across_chunks`
- [C] `inflate_reader_ensure_larger_than_chunk`
- [F] `inflate_reader_keeps_one_window_for_smaller_records` — retenção de janela
- [C] `inflate_reader_enforces_max`
- [C] `pooled_high_ratio_stream_roundtrips`
- [C] `pooled_oneshot_matches_streaming`
- [C] `inflate_reader_reuses_pool_state_correctly`
- [C] `inflate_reader_reuse_after_error`
- [F] `oversized_window_is_not_retained_for_the_thread` — retenção
- [C] `truncated_stream_reports_missing_terminator`
- [C] `corrupt_stream_errors_without_poisoning_the_pool`
- [C] `one_shot_and_streaming_inflate_share_one_parked_state`
- [C] `retention_zero_parks_nothing`
- [C] `read_to_end_after_a_peek_matches_the_one_shot_result`
- [C] `read_to_end_rejects_a_truncated_stream_and_the_max`
- [P] `a_small_chunk_keeps_small_records_within_the_chunk` — trace cobre chunk pequeno; teto de memória fora

### tests/attrs_inline_alloc.rs — 1 testes (0C/0P/1F)

- [F] `attrs_inline_and_spill_behavior` — alocação/inline

### tests/jid_identity_alloc.rs — 1 testes (0C/0P/1F)

- [F] `per_message_identities_stay_off_the_heap` — alocação

### tests/jid_non_ad_arc_alloc.rs — 1 testes (0C/0P/1F)

- [F] `to_non_ad_arc_str_costs_one_allocation` — alocação (valor coberto)

### tests/marshal_exact_hint_alloc.rs — 1 testes (0C/0P/1F)

- [F] `marshal_exact_allocates_only_the_output_buffer` — alocação (bytes cobertos)

### tests/marshal_shallow.rs — 2 testes (1C/0P/1F)

- [C] `shallow_encodes_every_send_shape_exactly_as_the_exact_path_did`
- [F] `shallow_reserves_enough_to_allocate_once` — alocação/reserva (bytes cobertos)

### tests/packed_equivalence.rs — 2 testes (2C/0P/0F)

- [C] `packed_values_round_trip_across_the_simd_boundary` — packed 127/128 + invariantes
- [C] `an_invalid_nibble_is_still_rejected`

### tests/roundtrip_proptest.rs — 1 testes (1C/0P/0F)

- [C] `marshal_unmarshal_roundtrip` — invariant.roundtrip_lossless_subset + generated

## Superfície pública × contrato

| Módulo | Superfície | Contrato |
|---|---|---|
| token | constantes, TokenKind, index_of_token, get_single/double | tabela exaustiva + probes + invariante de mutação |
| consts | patterns XX/IK/XXfallback, WA_MAGIC, WA_CONN_HEADER | tokens.json consts |
| encoder | ByteWriter, VecByteWriter, EncodeNode, Encoder::new_vec/write_* | encoder direto + variantes; `Encoder::new` inutilizável fora da crate (tipo privado) — comportamento via marshal_to |
| decoder | OpenContent (re-exportado); Decoder é pub(crate) | via unmarshal/stream; OpenContent nos traces de stream |
| marshal | 11 marshal* + unmarshal_ref/packed_ref | variantes × formas + entrypoints/erros |
| util | FORMAT_*, check_plain_payload, pack, unpack, unpack_bytes | matriz entrypoint × entrada + teto 16 MiB |
| jid | Server, Jid/JidRef/JidExt/DeviceKey, parse fast/ref/texto, observe, constantes | matriz servers/fio/texto/identidade/transformações |
| node | Node/NodeRef/OwnedNodeRef, Attrs/AttrsRef, NodeValue/ValueRef, NodeStr, conteúdos | node_api + nodes + serde |
| attrs | AttrParser/AttrParserRef (ref sem campo attrs público; owned com) | traces completos dos dois |
| builder | NodeBuilder | node_api builder |
| stream | NodeStream/OpenNode | traces plain/comprimido/malformado/profundidade/fanout |
| zlib_pool | pool retention/warm/drain/parked, InflateReader, decompress_zlib_pooled | traces + pool sequence + corrupção |
| diagnostics | ObservedId/ProtocolText/NodeSummary | exato/normalizado por forma |
| error | BinaryError/Result, JidError | taxonomia display/debug/clone/source |
| serde (feature) | Serialize/Deserialize dos tipos acima | shapes + deserialize válido/inválido |
| lib | re-exports + CompactString | via tipos; CompactString é tipo de terceiro (string) |

## Fora de escopo declarado (gaps)

- Alocação/zero-copy/inline/retenção de janela/identidade de ponteiro:
  12 testes F acima + propriedades P. Bench/tamanho são gates do Controller.
- Valor exato de hash (Jid/NodeStr/DeviceKey) e de token observado
  (chave por processo): só igualdade/forma/estabilidade/distinção.
- `tracing-pii` ligada (redação desligada) e alvos wasm32/ESP32
  (observe_token sem entropia, tamanhos inline 32-bit).
- Panics do oráculo não viram contrato: `InflateReader::consume(n)` com n
  perto de `usize::MAX` (overflow), `OwnedNodeRef::slice_bytes` fora do
  buffer, `write_packed_bytes` interno com string inválida (inalcançável
  pela classificação). Candidato não deve trapar; invariantes cobrem o resto.
- Framing/Noise: crate vizinha, parcela 2 (só constantes aqui).
- Benches (3 arquivos) e fuzz targets (2): comportamento equivalente coberto
  por invariantes (roundtrip, decode aleatório, parse JID); performance é
  baseline em `bench/`, não check.
- Serde de formatos binários (bincode/postcard): só JSON pinado; a forma
  newtype de AttrsRef é observável no JSON igual à de Attrs.

## O que os fixtures representam (e o que não)

- Todo valor esperado foi produzido executando o oráculo (`oracle/`),
  nunca calculado à mão; entradas são do designer, saídas observadas —
  incluindo assimetrias: string raw volta como bytes, conteúdo vazio some,
  interop outbound não faz round-trip, string JID desconhecida codifica e o
  decode rejeita, node fundo codifica e o decode rejeita, `unpack` aceita
  format 1/3/255, device some fora dos servers AD, agent inerte em server
  AD, clone de erro JID degrada e acumula prefixo, lixo após zlib ignorado,
  erro de stream consome o slot.
- IDs/números fictícios (sem PII real). Tokens observados são por processo.

