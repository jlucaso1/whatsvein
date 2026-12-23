# Coverage parcel 5 vs Rust tests

Oracle is `oxidezap/whatsapp-rust` at `3c7875effacf5bb2f584f55471f21f4dcb32b895`.
Counts below come from counting `#[test]` in the pinned tree.

## Sealed checks

163 checks in `checks.json`. 157 come from fixtures. 6 are runner invariants.

| Kind | Count |
|---|---:|
| constants.table | 1 |
| errors.taxonomy | 4 |
| keys (encode, decode, decode_error) | 15 |
| message_keys (decode, decode_error, encode, eq) | 24 |
| chains (encode, decode, decode_error, step) | 15 |
| sessions (encode, decode, decode_error) | 23 |
| records (encode, decode, decode_error) | 23 |
| sender_records (encode, decode, decode_error) | 15 |
| archive (install, push_latest, materialize, promote, matching, prekey, candidates, selection) | 26 |
| sender_names | 11 |
| storage.effect | 11 |
| clock.timestamp_seconds | 6 |
| invariant.* | 6 |

Every expected byte string and error was produced by running the oracle extractor. Designer inputs are the case shapes in the extractor. Cross checks inside the extractor abort extraction on disagreement. The cross checks are listed under Replicas below.

## Rust test mapping

Status C means the behavior is pinned by a fixture or invariant. P means the core behavior is pinned and a named part is declared out. F means declared out for this parcel.

### engine/codec.rs (9 tests)

| Test | Status |
|---|---|
| `stored_chain_key_uses_the_last_values` | C. Chain position last values and bad key length cases. |
| `tiny_unknown_fields_reject_at_a_finite_table_budget` | C. The field budget error is pinned by the 131073 field session case. The 8 MiB table size assertion measures Rust allocation and is out. |
| `archives_outside_retained_prefix_are_not_decoded` | C. 40 archives retained and a bad 41st ignored, plus a bad retained archive fails. |
| `sender_states_outside_retained_prefix_are_not_decoded` | C. 5 states retained and a bad 6th ignored, plus a bad retained state fails. |
| `extended_receiver_history_still_validates_each_nested_payload` | C. Six receivers decode, seven pointed by the same shape in the spec text, and a bad nested payload fails. The count at the receiver cap itself is in the decode cases. |
| `field_budget_does_not_reduce_historical_skipped_key_retention_to_default` | P. Historical skipped counts decode through session cases. The 4096 key count is not pinned byte for byte. The message key limit field is pinned. |
| `skipped_key_fields_keep_the_last_value_including_wire_type` | C. Duplicate fields last wins case. |
| `skipped_key_budget_counts_unknown_fields` | P. Unknown fields decode case. The exact budget boundary inside one key is stated in the spec and covered by the session field budget case. |
| `redundant_seed_requires_all_expanded_fields_to_match` | C. Stored valid, bad cipher, bad mac, bad iv, bad seed, short seed and varint seed variants. |

### engine/encode.rs (10 tests)

| Test | Status |
|---|---|
| `key_lengths_match_encoded_bytes_at_every_counter_boundary` | C. Encoded lengths follow from byte exact encode cases at small and large counters. The exact u32 max boundary values are in the step cases. |
| `varint_sinks_match_the_schema_reference_at_all_boundaries` | C. Canonical varints in every encode case. |
| `session_snapshots_share_metadata_until_a_ratchet_field_changes` | F. Snapshot sharing is a Rust allocation property. |
| `pending_prekey_snapshots_share_metadata_and_isolate_changes` | F. Same reason. |
| `direct_state_encoding_matches_count_and_preserves_all_supported_data` | C. Full session encode case plus `session_state_size` definition in the spec. |
| `zero_ceiling_omits_all_reservation_fields_and_override_wins` | C. Ceiling zero encode case and incarnation override case. |
| `session_parts_append_archives_verbatim_in_order` | C. Verbatim archive encode and decode cases. |
| `session_parts_fresh_and_reused_buffers_match_direct_encoding` | F. Buffer reuse is a Rust allocation property. The bytes match the direct encode cases. |
| `sender_record_direct_nested_encoding_preserves_positions_and_keys` | C. Sender encode cases. |
| arena and buffer accounting tests in the same file | F. Allocation accounting. |

### engine/state.rs (7 tests)

| Test | Status |
|---|---|
| `stored_key_equality_preserves_canonical_material_and_counter` | C. Equality cases. |
| `archived_clone_shares_immutable_encoded_storage` | F. Arc sharing is a Rust allocation property. The bytes are pinned. |
| `full_archive_reuses_the_oldest_slot_without_changing_the_snapshot` | C. Push latest at cap and install at cap cases. |
| `archive_snapshots_detach_only_when_the_ordered_history_changes` | F. Copy on write detach is a Rust allocation property. Order and content are pinned. |
| deque clone and backing storage tests (3) | F. Allocation bookkeeping. |

### engine/tests.rs (19 tests, storage parts)

| Area | Status |
|---|---|
| `existing_prekey_selector_matches_*_archived_states` and the delayed key consumption tests | P. The selector and promotion primitives are pinned. The decrypt attempt itself is parcel 3. |
| Persisted state round trips in the CBC and ratchet survival tests | P. The codec bytes are pinned here. The transitions are parcel 3. |
| Reservation gate and burn tests | C for the gate formulas and the burn. Publication pending state is protocol internal and out. |

### store.rs (2 tests)

| Test | Status |
|---|---|
| `checked_offsets_require_a_character_boundary_and_separator` | C. Split cases include the unicode boundary and mid character cases. |
| `prekey_record_encoder_appends_without_replacing_the_prefix` | P. Prekey encode bytes are pinned. Append to a reused buffer is a Rust allocation property. |

### protocol files

`protocol/records.rs` and `protocol/stores.rs` have no direct unit tests at the pin. The session matching result is cross checked against `has_session_state` in `protocol/records.rs` during extraction. The async store traits, checkout and the protocol level `archive_current_state` and `materialize_sender_reservation` variants are out. The engine level install, materialize and promote in this parcel are the sealed forms.

## Pinned asymmetries

- Archive bytes stay verbatim. The codec validates a retained archive and stores the input bytes, not a re-encode.
- Archives past the first 40 and sender states past the first 5 are not decoded at all. A bad value there does not fail the record decode.
- Receivers have no codec cap. Historical records decode with more than 5 receiver chains.
- A receiver chain private key is ignored in full. A sender chain private key of length 0 becomes none. A sender signing private key of length 0 does not appear in sender states. A sender signing private key with a non-bytes wire type fails with `expected bytes`, and a wrong length bytes value becomes none.
- The chain position reads only the last field 3 message. Earlier position messages are not scanned.
- A chain with no position key is exhausted and its key reads as 32 zero bytes.
- Stored message keys keep their material as the authority. A redundant seed only decides seed retention. `expanded()` on a stored key returns the stored material even when the seed is wrong.
- A stored key with a wrong type or wrong length seed field decodes as derived, not stored.
- Reservation trust needs exactly one token field and a 16 byte token equal to the live incarnation. Two tokens, a short token and a varint token all clear the incarnation.
- An untrusted burn needs both a ceiling and a sender chain or first sender state. With neither, the decoded incarnation stays in place with `committed` false.
- Ceiling 0 encodes nothing, token included. Decoding a ceiling of 0 still gives a present ceiling.
- The session burn steps the full chain step and can fail with `MissingKey` on an exhausted chain. `materialize_reservation` instead skips an exhausted chain. The two paths differ on purpose.
- `prekey_existing_match` returns a current match without decoding any archive. A bad archive before a later match still fails the search.
- `matching_session` and archive candidate scans fail on the first archive decode error. They do not skip ahead.
- The alice base key tagged flag defaults to true when the field is absent. A raw 32 byte field sets it to false.

## Replicas cross-validated (extractor honesty)

- Message key expansion for seed forms uses the oracle provider HKDF with zero salt. Stored retention compares that expansion against the designer material fields. Stored material fields are crate private in the oracle, so the extractor takes them from its own crafted wire and cross checks the oracle re-encode against the canonical designer encoding. Mismatch aborts extraction.
- Reservation trust on decode is replicated from `decode_reservation` token counting. The replica decides the expected `committed` flag, which is crate private. The burn observable in the chain position cross checks the trust outcome on every burn case.
- Chain standalone encode bytes are extracted as submessages from oracle session encodes. Chain standalone decode expectations come from wrapping the crafted chain in an oracle session decode.
- Archive promotion is replicated as materialize, remove, install, the composition in `pairwise.rs`. Install and materialize are public oracle calls. The composition has no public oracle entry point.
- Session matching is replicated from the version and base key rule. The extractor cross checks every valid matching case against the protocol `has_session_state` result. Mismatch aborts extraction.
- Push latest at the cap is a replica of truncate plus insert. Install at the cap cross checks it through the public install path.

## Declared gaps

- Async protocol stores, session checkout, pending reservation publication and the protocol level archive and materialize variants.
- Legacy v1 session interop.
- PQXDH and ML-KEM material.
- Allocation, zeroize observability, Arc sharing and buffer reuse properties.
- Component size accounting helpers from `codec.rs`. Encoded lengths follow from the encode functions.
- The `Crypto` error variant has no trigger through the codec paths with the RustCrypto provider. Its strings are pinned by the taxonomy check.
- The stored protobuf size limit needs a 128 MiB input. The error string is pinned by the taxonomy check and the size rule is stated in the spec.
- Counter exhaustion in the burn loops is unreachable, since the ceiling is a u32 and the index stays below it. The step function exhaustion cases are pinned stand alone.
- Oracle panics. Archive removal at a bad index panics in Rust. The candidate contract returns `Encoding("archive index out of range")` after the materialize step, as the spec states.
