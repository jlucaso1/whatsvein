# Coverage - parcel 3 vs oracle tests

Oracle `whatsapp-rust` at the commit pinned in `MANIFEST.json`, crate
`wacore/libsignal`. Scope sealed here: the synchronous engine
(`engine::pairwise`, `engine::sender`, `engine::wire`, `engine::state`
runtime values, `engine::rustcrypto` provider, `engine::crypto` traits)
plus `core::keys`. This contract: **153 checks** (`checks.json`):
constants 1, errors 16, keys 23 (generate 5, batch 1, identity 5,
prepared verifying 8, prepared signing 3, agreement error 1), crypto 37
(sha256 3, hmac 5, chain_step 4, hkdf 5+1 zero-salt, root_step 3,
message_expand 2, sender_expand 1, CBC 8, CBC decrypt errors 5), x3dh 6,
pairwise 18 cases (16 checks: 5 transcripts, future gap, reservation,
version gate, 2 prekey establishments, 8 prekey errors), sender 7,
wire 34, plus 10 runner-generated invariants. Fixtures: 143 cases across
8 files, every expected value produced by executing the oracle
(`oracle/` extractor), with the replicas listed below cross-validated
(case-by-case equality assertions abort extraction on divergence).

Status per oracle test: **C** covered (behaviour pinned by fixture or
invariant), **P** partial (functional behaviour pinned; internal
allocation/persistence property declared out), **F** out of scope as
declared. Summary over the in-scope test files:
`engine/tests.rs` 23 tests: 12 C, 8 P, 3 F; `engine/rustcrypto.rs` 14:
11 C, 3 P, 0 F (3 already sealed in parcel 2 glue, cross-referenced);
`core/keys.rs` 11: 7 C, 2 P, 2 F (serde encodings belong to the storage
layer, sealed JSON shapes already exercised by parcel 2 key encodings);
`engine/wire.rs` 7: 5 C, 2 P; `engine/state.rs` 7: 0 C, 3 P, 4 F
(deque/archive allocation bookkeeping); `engine/pairwise.rs` 1: 1 C.
Files wholly out of scope: `engine/codec.rs` + `engine/encode.rs`
(storage protobuf, parcels 5-6), `engine/kem.rs` + `tests/pqxdh.rs`
(PQXDH note only), `protocol/*` (async adapters and stores, parcels
5-6), `curve/*` internals (parcel 2 sealed the ordinary-key surface;
prepared-key acceptance is behaviourally re-pinned here).

## Named mapping (in-scope files)

### engine/tests.rs (23)

- [C] `x3dh_double_ratchet_roundtrip_and_reordering` - pairwise
  in-order/out-of-order transcripts.
- [C] `sender_key_reordering_signature_rejection_and_replay` - sender
  out-of-order, duplicate, tamper.
- [C] `forged_pairwise_message_never_consumes_state`,
  `mac_failures_leave_ciphertext_preparation_and_reservation_burn_unpublished`
  - duplicate/tamper transcript pins state unchanged on failure.
- [C] `prekey_wrapper_errors_follow_provider_errors_and_never_publish_state`
  - prekey error matrix, responder record stays empty.
- [C] `responder_initialization_requires_a_canonical_prime_order_base_key`
  - x3dh non-canonical base cases.
- [C] `reservations_gate_and_burn_without_reusing_counters` (gate and
  prepare errors pinned; burn/materialize is storage-layer, see P items)
  and `reservation_parser_rejects_bad_ceilings...` - reservation fixture.
- [C] `kyber_fields_must_match_the_loaded_key` (field-presence matching
  only; KEM out) - prekey kyber-fields error.
- [C] `v4_session_accepts_messages_framed_as_version_3` - wire version
  cases plus version gate (session version 3 decrypting version-4-framed
  bytes is decode-level here).
- [P] `direct_cbc_envelopes_match_selected_provider_bytes_and_persisted_state`,
  `malformed_selected_cbc_lengths_do_not_advance_*`,
  `oversized_ciphertexts_do_not_publish_*`,
  `compact_skipped_keys_survive_persistence`,
  `alternating_ratchets_survive_every_turn_reload`,
  `delayed_key_consumption_preserves_duplicate_selection_and_sibling_state`,
  `existing_prekey_selector_matches_*_archived_states`,
  `warm_ratchets_keep_exactly_five_receiver_slots` - byte behaviour and
  selection pinned; the persisted-state half belongs to the storage
  codec (parcels 5-6). Receiver cap of 5 is specified and covered by
  invariant-adjacent transcript pinning of chain snapshots.
- [F] `closed_receiver_keeps_skipped_keys...` (exhausted-chain flag on
  stored chains - storage materialization), `existing_prekey_session_does_not_need_consumed_one_time_key`
  (prekey store lookup - async layer), `fresh_dh_cannot_publish_with_the_previous_chain_commitment`
  and `unauthenticated_ratchet_does_not_require_or_consume_randomness`
  (provider-selection/atomicity internals; the functional rule
  "authenticate before drawing randomness" is pinned indirectly: failed
  decrypts in transcripts leave snapshots byte-identical, including
  after a new-ratchet message).

### engine/rustcrypto.rs (14)

- [C] `rfc7748_alice_bob`, `rfc5869_case_one`, `rfc4231_hmac_and_sha256`,
  `nist_sp800_38a_aes256_cbc_first_block`, `cbc_padding_boundaries`,
  `paired_chain_hmac_matches_independent_messages`,
  `zero_salt_hkdf_matches_rfc5869_and_generic_boundaries`,
  `batch_agreement_matches_individual_agreements` (via keys batch),
  `public_key_and_agreement_matches_separate_operations` (functional
  equality; the shared-work optimization is internal).
- [P] `rfc7748_low_order_aliases...`, `signatures_and_rejections`,
  `rfc8032_signature_with_montgomery_public_key` - sealed in parcel 2
  (ordinary keys); prepared-key re-pinning here is C for the prepared
  surface only.
- [P] `cbc_append_preserves_prefix_allocation...`,
  `public_zero_salt_prefixes_match_the_hash_state_format` - allocation
  and internal hash-state format, functional bytes pinned in crypto.

### core/keys.rs (11)

- [C] `batch_generation_matches_single_key_generation`,
  `ordinary_and_prepared_reject_noncanonical_and_low_order_public_keys`
  (prepared half), `prepared_verification_matches_ordinary_verification`,
  `signing_preparation_preserves_public_keys_and_signature_bytes`,
  `binary_key_bytes_decode_tagged_public_and_raw_private`,
  `key_encodings_and_cached_signatures` (encodings; the signature cache
  is an internal memo, output bytes pinned).
- [P] `ordinary_and_prepared_signature_boundaries_preserve_xeddsa_unreduced_s`
  (ordinary half sealed in parcel 2), `retained_private_keys_match_uncached_signing...`
  (memoization behaviour pinned functionally by prepared signing).
- [F] `historical_key_json_encodings_and_field_names`,
  `serde_rejects_invalid_key_lengths_tags_and_hex` - serde/storage
  encodings, parcels 5-6.

### engine/wire.rs (7) and engine/state.rs (7)

- [C] `wire_serialization_contract_across_varint_boundaries` (via wire
  encode cases incl. crafted non-canonical varint),
  `pairwise_version_four_preserves_original_version_byte`,
  `borrowed_prekey_validates_and_borrows_nested_message`,
  `borrowed_authentication_bytes_include_unknown_fields` (crafted
  decode case), `streamed_prekey_matches_nested_encoding...` (byte
  equality pinned by prekey transcripts).
- [P] `varint_fast_path_preserves...` (internal fast path; values and
  errors pinned), `sender_distribution_debug_hides_chain_secret`
  (secret-redaction property specified, not fixture-charged).
- state.rs deque/archive tests are allocation bookkeeping: [P/F] as
  declared above; the functional caps (2000 skipped, 5 receivers,
  5 sender states, 40 archives) are constants plus invariants.

### Adjacent and out-of-scope files

- `engine/pairwise.rs` `x3dh_rejects_zero_output_from_batch_override`
  [C]: zero DH outputs reject (agreement error cases).
- `engine/codec.rs`/`encode.rs` (18 tests): storage protobuf codecs -
  parcels 5-6 [F for this parcel; declared, not silently dropped].
- `engine/kem.rs` (5), `tests/pqxdh.rs`, `vectors/pqxdh-wa.json`: PQXDH
  and ML-KEM-1024 [F, noted: info string, version 4, wrapper fields 7/8,
  id limit are sealed as constants/wire].
- `protocol/tests.rs` (48), `protocol/group_crypto.rs` (10),
  `crypto.rs` provider traits (11), `core/address.rs` (8): async store
  adapters, group-crypto caches, address formatting - parcels 5-6 and
  the client layer [F]. The pure distribution/encrypt/decrypt behaviour
  they wrap is the engine behaviour sealed here.
- `curve/*` unit tests: field/Edwards internals; behaviour sealed in
  parcel 2 (ordinary) and here (prepared acceptance) [P].

## Public surface vs contract

| Module | Surface | Contract |
|---|---|---|
| core keys | PublicKey/PrivateKey/KeyPair/IdentityKey, prepared keys | keys.json (generation, batch, identity, prepared matrix) |
| provider | CryptoProvider semantics (agreement, sign/verify, sha256, hmac, chain_step, hkdf, CBC) | crypto.json + parcel 2 ordinary XEdDSA |
| engine pairwise | X3DH init, encrypt/decrypt, decrypt_pre_key, reservations | x3dh.json, pairwise.json |
| engine sender | distribution create/process, encrypt/decrypt | sender.json |
| engine wire | SignalMessage, PreKeySignalMessage, SenderKeyDistribution, SenderKeyMessage, tagged keys | wire.json |
| engine state | constants, chain/session values | constants.json + snapshots in transcripts |
| errors | engine Error, CurveError | errors.json + per-case errors |

## Pinned asymmetries (contract, not port bugs)

- Prepared verifying keys reject at prepare time (non-canonical u,
  twist, small order); ordinary verify returns `false` for the same
  inputs instead of erroring, and DH accepts non-canonical u by field
  reduction (parcel 2). Three different answers to the same malformed
  key, by entry point.
- Sender seed expansion splits `iv || cipher`; message-key expansion
  splits `cipher || mac || iv`. Swapping either breaks wire compat.
- Message authentication covers the version byte and the exact received
  protobuf bytes (unknown fields included); re-encoding a decoded
  message for verification is a bug the transcripts must catch.
- `decrypt_pre_key` version handling: a classic (non-Kyber) establishment
  adopts the wrapper's version byte; sessions accept wire versions 3
  and 4 regardless of stored version, while sender keys demand 0x33
  exactly.
- Distribution reprocessing with the same id and signing key retains
  the recipient state even over a newer advertised iteration;
  same id with a different signing key discards it.
- Creating a distribution on a receiving-only record installs a fresh
  sending state (it does not error).
- Encrypt reservation precedence: empty record is `MissingKey`, but a
  receiving-only state reports `ReservationRequired` before
  `MissingKey` when unwaived.
- Failed decrypts never consume randomness or skipped keys: snapshots
  after failures in the transcripts are byte-identical, including for
  new-ratchet messages that fail authentication.
- X3DH transcript prefix is 32 bytes of 0xFF before DH1; DH4 and any
  future KEM secret append in order. The HKDF salt is all-zero (32
  bytes), not the transcript.
- Chain stepping uses HMAC constants 0x01 (seed) and 0x02 (next key);
  the same constants drive pairwise chains and sender chains.
- Wire decode: previous_counter defaults to 0 when absent; duplicate
  fields last-wins; unknown fields ignored but still MAC-covered.

## Declared gaps

- PQXDH/ML-KEM-1024: no encapsulate/decapsulate, no Kyber prekey
  generation or signed Kyber prekey records. Constants, wrapper fields,
  and id limits are sealed; the session version 4 path remains for a
  later parcel.
- Storage codecs (`engine::codec`, `encode`), archived-session
  promotion across persistence, reservation materialization/burn on
  archive, stored (expanded) message-key material and its seed
  validation, historical keys: parcels 5-6.
- Async protocol layer (stores, checkout, identity-change handling,
  retry receipts), legacy protobuf session interop, address/JID
  formatting: client parcels.
- Allocation, zeroize observability, constant-time properties, and
  provider internals (batch DH sharing work, CBC append, zero-salt
  prefix states): specified, not fixture-charged.
- The self-chat future limit (25000) is boundary-charged only by
  invariant; fixture transcripts exercise the peer limit (2000/2001)
  with real messages.
- Oracle `#[cfg(test)]` helper providers (failing/panicking CBC
  backends) are not contract: candidate-visible behaviour is the typed
  `Crypto`/`InvalidCiphertext` surface.

## Replicas cross-validated (extractor honesty)

- X3DH initial secrets and the initiator fresh root step are replicated
  in the extractor from DH + HKDF primitives and asserted equal to the
  real engine session root, sender chain key, and ratchet public key
  for both with/without one-time-prekey cases. Mismatch aborts.
- Root step, message-key expansion, and sender-key expansion are
  replicated as HKDF calls and asserted against live engine output
  (session snapshots and sender transcripts). Mismatch aborts.
- Zero-salt HKDF equality with generic all-zero-salt HKDF is asserted
  in the extractor (the oracle's prefix optimization is internal).
- Prepared signing equality with provider signing under the same
  injected fill is asserted. Mismatch aborts.
- Every other expected value is direct oracle output; inputs are
  designer-chosen, outputs observed, asymmetries included.

## What the fixtures do not represent

Real WhatsApp sessions, server bundles, stored records, or captured
traffic; ML-KEM material; timing/allocation behaviour. All keys and
ids are fictional fixed patterns.
