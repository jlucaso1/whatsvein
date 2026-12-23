# Parcel 5 storage public spec for the author

This file is the part of the contract the controller hands to the author.
It has no expected vectors. Those stay sealed.
Behavior oracle is `oxidezap/whatsapp-rust` at commit `3c7875effacf5bb2f584f55471f21f4dcb32b895`, crate `wacore/libsignal`, mainly `engine/codec.rs`, `engine/encode.rs`, `engine/state.rs`, `engine/wire.rs` and `store.rs`.
Blood 0.0.19. Std and official Blood packages only. Zero third-party deps.
A divergence between Blood and Rust is a port bug, including pinned oracle asymmetries.

This parcel closes the storage work parcel 3 deferred. Parcel 3 sealed the engine transitions. This parcel seals the bytes the engine writes to a store, the burn on reload, and the archived session search the decrypt path runs before it gives up.

## Scope

In scope:

- Storage protobuf codecs for session states, session records, sender key records, prekeys, signed prekeys, identity key pairs, chains and skipped message keys.
- Reservation fields inside session and sender records, with the reload burn for untrusted records.
- Stored message key forms and seed validation.
- Archive ordering, install, reservation materialization and promotion of an archived session after a successful decrypt attempt.
- Archived session lookup for pairwise decrypt and for prekey messages.
- Sender key name keys.
- A `Storage` service effect with an in-memory layer, plus load and store helpers for every record kind.
- Signed prekey creation time from the `std.sys.Clock` effect.

Out of scope:

- The Double Ratchet transitions and decrypt attempts from parcel 3. This parcel returns the candidate sessions in trial order and promotes a candidate the caller already decrypted.
- Async store traits, checkout and pending reservation publication from `protocol/`. The storage effect in section 11 is the candidate form of those traits.
- Legacy v1 session interop from `protocol/legacy.rs`.
- PQXDH and ML-KEM material.
- Component size accounting helpers. Encoded lengths follow from the encode functions.

## 1. Constants

- `MAX_STORAGE_SIZE = 134217728`, the 128 MiB storage input limit.
- `MAX_STORED_FIELDS = 131072`, the field count limit for one stored message scan.
- `MAX_SKIPPED = 2000`, `MAX_RECEIVER_CHAINS = 5`, `MAX_ARCHIVED_SESSIONS = 40`, `MAX_SENDER_STATES = 5`.
- `PEER_FUTURE_LIMIT = 2000`, `SELF_FUTURE_LIMIT = 25000`.
- Reservation burn gap limit is 2000 in both record kinds.

## 2. Errors

One error type `StorageError` with `code()` and `message()`:

- `Encoding(detail)` has code `Encoding` and message `invalid encoding: ` plus the detail.
- `Crypto` has code `Crypto` and message `cryptographic operation failed`.
- `CounterExhausted` has code `CounterExhausted` and message `counter exhausted`.
- `MissingKey` has code `MissingKey` and message `required session or key is missing`.

Exact detail strings are sealed in the fixtures. The main ones are `stored protobuf size limit`, `stored protobuf field budget exceeded`, `truncated varint`, `varint overflow`, `truncated field`, `field number overflow`, `invalid field number`, `unsupported wire type`, `length overflow`, `expected bytes`, `expected varint`, `u32 overflow`, `invalid byte length`, `invalid public key`, `missing required field`, `signed prekey id`, `timestamp must be fixed64`, `duplicate reservation ceiling`, `duplicate sender-key recovery policy`, `invalid sender-key recovery policy`, `reservation burn exceeds limit` and `sender reservation burn exceeds limit`.

No decoder traps on any input. Every failure is a typed `StorageError`.

## 3. Storage protobuf reader

Each stored message scan checks the input length once. An input over `MAX_STORAGE_SIZE` fails with `stored protobuf size limit` before any field is read.

Each scan counts every field it walks, known or unknown. The 131073rd field fails with `stored protobuf field budget exceeded`. A nested message starts a new count.

Varint decode accepts non-canonical forms. The 10th byte must be 0 or 1. Any other 10th byte fails with `varint overflow`. A varint that runs past the input fails with `truncated varint`.

Tag decode reads one varint. A tag value with bits above u32 fails with `field number overflow`. The field number is the tag shifted right by 3. Zero and values above 536870911 fail with `invalid field number`. Wire types 3, 4, 6 and 7 fail with `unsupported wire type`. Wire type 1 reads 8 bytes as a fixed64 value. Wire type 5 reads and drops 4 bytes. A short fixed or length delimited payload fails with `truncated field`.

Lookup helpers follow the oracle:

- A scalar or bytes lookup returns the last occurrence of the field.
- `as_u32` accepts only a varint value. A bytes, fixed64 or fixed32 value fails with `expected varint`. A varint above u32 max fails with `u32 overflow`.
- `as_bytes` accepts only a bytes value. Any other value fails with `expected bytes`.
- A fixed size read fails with `invalid byte length` when the length differs.
- A missing required field fails with `missing required field`.
- Public keys accept the raw 32 byte form and the tagged 33 byte form with first byte 5. Anything else fails with `invalid public key`.

Encoding writes canonical shortest varints.

## 4. Types

All types live in namespace `parcel5_storage`.

- `KeyPair` has `public` and `private`, 32 bytes each.
- `DerivedMessageKey` has `cipher` 32 bytes, `mac` 32 bytes and `iv` 16 bytes.
- `MessageKey` has three forms. `Seed` has `index` and `seed`. `Derived` has `index`, `cipher`, `mac` and `iv`. `Stored` has `index`, `cipher`, `mac`, `iv` and `seed`.
- `Chain` has `ratchet`, `private` as an option, `index`, `key`, `exhausted`, `skipped` as a list of `MessageKey`, and `message_key_limit` as an option.
- `PendingPreKey` has `pre_key_id` as an option, `signed_pre_key_id` as an option of i32, `base_key`, `kyber_pre_key_id` as an option and `kyber_ciphertext` as an option of bytes.
- `SessionState` has `version`, `local_identity`, `remote_identity`, `root`, `previous_counter`, `pending_key_exchange` as an option of bytes, `remote_registration`, `local_registration`, `needs_refresh`, `alice_base_key` as an option, `alice_base_key_tagged`, `sender` as an option of `Chain`, `receivers` as a list of `Chain` and `pending_pre_key` as an option.
- `Reservation` has `ceiling` as an option, `incarnation` as an option of 16 bytes, `committed` and `waived`.
- `SessionRecord` has `current` as an option of `SessionState`, `previous` as a list of archived session byte strings and `reservation`.
- `SenderMessageKey` has `iteration` and `seed`.
- `SenderKeyState` has `id`, `iteration`, `chain_key`, `signing_public`, `signing_private` as an option and `skipped` as a list of `SenderMessageKey`.
- `SenderKeyRecord` has `states`, `reservation` and `legacy_receiver_recovery_disabled`.
- `PreKeyRecord` has `id` and `key_pair`.
- `SignedPreKeyRecord` has `id`, `key_pair`, `signature` with 64 bytes and `timestamp`.

The archived byte strings in `previous` are the stored form. The codec keeps them byte for byte. It validates each retained archive by decoding it, then stores the input bytes, not a re-encode.

## 5. Message keys and chains

`expanded()` returns the material for every form. `Seed` expands with HKDF-SHA256, zero salt, info `WhisperMessageKeys`, output 80 bytes, split cipher 32, mac 32, iv 16. `Derived` and `Stored` return their stored material as is, even when a stored seed does not expand to that material.

`retained_seed()` returns the seed for `Seed`. For `Stored` it returns the seed only when the seed expansion equals the stored cipher, mac and iv, byte for byte. For `Derived` it returns none.

`message_key_eq(a, b)` compares index first. It then compares canonical material. The canonical material of a seed form is its seed. The canonical material of a derived form is its material. The canonical material of a stored form is its seed if `retained_seed()` succeeds, else its material. A seed form and a stored form with a valid seed and equal expanded material compare equal.

Decode of one skipped key message works in this order:

1. Scan all fields for the budget count. Keep only fields 1, 2, 3, 4 and 100. For each kept number the last occurrence wins, including a change of wire type.
2. Read field 1 as u32 with default 0.
3. Read fields 2, 3 and 4 as bytes when present. A present non-bytes value fails with `expected bytes` at this step.
4. When cipher, mac and iv are all present with lengths 32, 32 and 16, the key has stored material. When field 100 is a bytes value of length 32 the form is `Stored`. In every other case with full material the form is `Derived`, and field 100 is ignored even when present with a wrong type or length.
5. Otherwise the form is `Seed` and field 100 must be present bytes of length 32. The missing, type and length errors from section 3 apply.

Encode writes field 1 always. `Seed` then writes field 100. `Derived` writes fields 2, 3 and 4. `Stored` writes fields 2, 3, 4 and 100.

`chain_step(key)` returns the seed and next key for one chain step. The seed is HMAC-SHA256 with the chain key over the single byte 1. The next key is HMAC-SHA256 over the single byte 2.

`step_chain(chain)` fails with `MissingKey` on an exhausted chain. It fails with `CounterExhausted` when the index is u32 max. Otherwise it returns the seed form for the current index and advances the chain key and index by one step.

## 6. Session state codec

Encode writes fields in this order. Field 1 is version. Field 2 is the tagged local identity. Field 3 is the tagged remote identity. Field 4 is the root. Field 5 is the previous counter. Field 6 is the sender chain when present. Field 7 repeats per receiver chain. Field 8 is the pending key exchange bytes when present. Field 9 is the pending prekey when present. Field 10 is the remote registration. Field 11 is the local registration. Field 12 is needs refresh as 0 or 1. Field 13 is the alice base key when present, tagged when `alice_base_key_tagged` is true and raw when it is false.

Decode reads the metadata scalars with default 0 and needs refresh true for any nonzero value. Field 2, 3 and 4 are required. Field 6 uses the last occurrence. Each retained receiver decodes in wire order with no count cap in the codec. Historical records can hold more than 5 receivers.

Field 8 is optional. When present the codec scans it as a stored message and fails on any scan error. The bytes stay opaque.

Field 13 sets `alice_base_key_tagged` to true when the field is absent. When present the flag is true only for a 33 byte value. The key itself decodes through the public key rule in section 3, so a 33 byte value with a wrong prefix fails there first.

Pending prekey decode reads field 3 as a signed prekey id. A varint value truncates to i32. An absent field stays none. Any other wire type fails with `signed prekey id`. Field 2 is a required public key. Fields 1, 4 and 5 are optional.

Chain encode writes field 1 as the tagged ratchet key, field 2 as the private key when present, field 3 as a submessage with the index and the chain key when the chain is not exhausted, field 4 per skipped key and field 100 as the message key limit when present.

Chain decode reads field 1 as a required public key. The private key rule depends on the role. A sender chain reads field 2 as bytes, drops an empty value to none and requires 32 bytes otherwise. A receiver chain ignores field 2 in full, even a value with a wrong length or wire type.

The chain position reads the last field 3 occurrence only. Earlier position messages are not scanned. Inside that message, field 1 is the index and field 2 is the chain key, each with last occurrence wins. The index defaults to 0. The key defaults to 32 zero bytes. The chain is exhausted when the position message has no field 2, or when there is no position message.

Pending prekey encode writes field 1 when present, field 2 tagged, field 3 as a sign extended i64 varint when present, field 4 when present and field 5 when present.

## 7. Reservation fields and the reload burn

Reservation data rides at the top level of session and sender records. Field 100 is the ceiling. Field 101 is the incarnation token.

Encode writes the reservation only when the ceiling is present and above 0. It then writes field 100 and, when a token is available, field 101. The token comes from the encode function argument when given, else from the reservation. A ceiling of 0 writes nothing, token included.

Decode scans the top level fields in wire order. A second field 100 fails with `duplicate reservation ceiling` before the second value is read. Each field 101 counts as one token. A bytes token sets the incarnation when its length is 16 and clears it otherwise. A non-bytes token leaves the incarnation unchanged. After the scan, a token count other than 1 clears the incarnation.

A decode with a live incarnation argument trusts the record when the decoded incarnation equals the live value. A trusted reservation has `committed` true. Every decoded reservation has `waived` false.

An untrusted session record with a ceiling and a sender chain burns the chain forward. A gap above 2000 fails with `reservation burn exceeds limit`. The burn steps the chain once per counter up to the ceiling. Step failures from section 5 propagate, so an exhausted sender chain fails the whole decode with `MissingKey`. After the burn branch runs, the incarnation clears. The branch runs only when both a ceiling and a sender chain exist. With no ceiling, or with no sender chain, the decoded incarnation stays in place and `committed` stays false.

An untrusted sender record burns only the first state. A gap above 2000 fails with `sender reservation burn exceeds limit`. Each step replaces the chain key with HMAC-SHA256 over the single byte 2 and adds one to the iteration. The incarnation clears after this branch runs. Later states keep their position.

Trusted records never burn.

Reservation helpers follow the oracle. `permits` is true when waived, or when committed and the ceiling covers the index. `prepare` needs a count from 1 to 2000. It fails with `Encoding("invalid reservation size")` outside that range, with `CounterExhausted` on overflow and with `Encoding("reservation cannot decrease")` when the new ceiling is below the old one. A failed prepare leaves the reservation untouched. `waive` clears the ceiling and incarnation, clears committed and sets waived. `rebase` caps the ceiling at 64, clears committed and clears the incarnation. `reset_chain` clears the ceiling and incarnation and clears committed, and leaves waived unchanged.

## 8. Session record codec

Encode writes the current state as field 1 when present. It writes each archived byte string as field 2 in list order. It writes the reservation fields from section 7.

Decode reads the reservation first, then the current state from the last field 1. It retains at most the first 40 field 2 values. Each retained value must be bytes and must decode as a session state. Values past the retained count are not read at all, so a bad 41st archive does not fail the decode.

The burn from section 7 then runs on the current state.

## 9. Sender key record codec

Encode writes each state as field 1 in list order, then the reservation fields, then field 102 with value 1 only when `legacy_receiver_recovery_disabled` is true.

Decode walks the top level fields in wire order. It retains at most the first 5 field 1 values, decoding each retained one. Values past the retained count are not read. Field 102 sets the recovery flag. A second field 102 fails with `duplicate sender-key recovery policy`. Values other than 0 and 1 fail with `invalid sender-key recovery policy`.

One sender state has field 1 as the id, field 2 as a submessage with iteration and chain key, field 3 as a submessage with the signing public key and the signing private key, and field 4 per skipped key. The chain key submessage and the signing submessage are required. The signing public key is required and decodes as a public key. The signing private key reads as bytes first, so a present non-bytes value fails with `expected bytes`. A present bytes value gives a key only at length 32. Any other length gives none and does not fail.

The burn from section 7 then runs.

## 10. Prekey records

A prekey record encodes field 1 as the id, field 2 as the raw public key, and field 3 as the private key. Decode reads the id with default 0 and requires fields 2 and 3. Field 2 decodes as a public key, so the tagged form also parses.

A signed prekey record encodes field 1 as the id, field 2 as the raw public key, field 3 as the private key, field 4 as the 64 byte signature and field 5 as a fixed64 timestamp. Encode always writes field 5, even for 0. Decode requires fields 2, 3 and 4. Field 5 gives the timestamp when it is a fixed64 value, and 0 when absent. Any other wire type for field 5 fails with `timestamp must be fixed64`.

An identity key pair encodes field 1 as the tagged public key and field 2 as the private key. Decode requires both fields and decodes field 1 as a public key.

## 11. Archive behavior

`push_latest_archive(previous, bytes)` truncates the list to 39 entries, then inserts the new bytes at index 0. The newest archive sits at the front. The list never holds more than 40 entries after this call.

`install_session(record, state)` replaces the current state. When an old current state exists, the codec encodes it and pushes those bytes with `push_latest_archive`. It then resets the reservation chain with `reset_chain` rules and leaves the waived flag as it was.

`materialize_reservation(record)` burns the current sender chain to the ceiling without the decode step rules. It does nothing when there is no current state, no sender chain, an exhausted chain or an index at or past the target. The target is the ceiling, or 0 when no ceiling is set. A gap above 2000 fails with `reservation burn exceeds limit`. Each step applies only the next key half of `chain_step`. The chain position publishes only after every step succeeds.

`promote_archived(record, index, candidate)` runs `materialize_reservation` first. It then removes the archive at the index and installs the candidate state with `install_session` rules. An index past the end fails with `Encoding("archive index out of range")` after the materialize step. The candidate is a state the caller produced. Promotion does not decrypt.

`matches_selection(state, selection)` is true when the selection is none. With a selection it needs the version and the alice base key to match. An absent alice base key never matches a selection.

`archive_candidates(record, selection)` decodes the archives in list order. A decode failure stops the scan and fails the call. It returns the indexes of the archives that match the selection.

`matching_session(record, version, base_key)` checks the current state first. It matches when the version equals and the alice base key equals the given key. It then decodes the archives in order and returns the first match as `Archived(index)`. A decode failure before any match fails the call. No match gives none.

`prekey_existing_match(record, version, base_key, remote_identity)` uses the prekey wrapper identity. The current state matches when the version, the alice base key and the remote identity all match. Archives follow the same rule in order. A current match returns without decoding any archive.

## 12. Sender key names

`sender_key_name(group, sender)` joins the two parts with one colon.

`sender_key_split_at(key, group_len)` returns the group and sender parts. It returns none when `group_len` is not a char boundary in the key, when the byte at `group_len` is not a colon, or when `group_len` is past the end.

## 13. Storage effect and clock

The `Storage` service has four operations. `get(kind, key)` returns an option of bytes. `put(kind, key, value)` stores bytes. `delete(kind, key)` removes one entry. `contains(kind, key)` reports presence.

The candidate ships a `Storage.Memory` layer over a shared map. `memory_storage()` makes the shared state for the layer. Kinds stay separate inside the layer, so a session entry and a sender entry with the same key do not collide.

Load and store helpers use these kinds. Sessions use kind `session` with the caller address as key. Sender records use kind `sender` with the caller address as key. Prekeys use kind `prekey` with the decimal id as key. Signed prekeys use kind `signedprekey` with the decimal id as key. The identity pair uses kind `identity` with key `self`.

`load_session_record(address)` returns an empty record when the entry is absent. The empty record has no current state, no archives and a default reservation. `load_session_record_live` decodes with the live incarnation. Store helpers encode first, then put. The live variants take an incarnation option and pass it to the encoder. Sender helpers follow the same rules.

Prekey and signed prekey loads return an option. Absent entries give none. Contains helpers answer from presence. Deletes remove the entry.

`signed_pre_key_timestamp_seconds(wall_ns)` returns 0 for a negative input and the whole seconds part otherwise.

`new_signed_pre_key(id, key_pair, signature)` needs the `Clock` effect. It reads the wall time in nanoseconds, converts it with the rule above and returns the record.

`store_new_signed_pre_key(id, key_pair, signature)` needs `Storage` and `Clock`. It builds the record from the clock and stores it.

## 14. Candidate API

All types live in namespace `parcel5_storage`.

Errors and constants:

- `StorageError` with `code()` and `message()`.
- `MAX_STORAGE_SIZE`, `MAX_STORED_FIELDS`, `MAX_SKIPPED`, `MAX_RECEIVER_CHAINS`, `MAX_ARCHIVED_SESSIONS`, `MAX_SENDER_STATES`, `PEER_FUTURE_LIMIT`, `SELF_FUTURE_LIMIT`.

Keys and chains:

- `KeyPair`, `DerivedMessageKey`, `MessageKey` with `index()`, `expanded()` and `retained_seed()`.
- `message_key_eq(a, b)`, `chain_step(key)`, `step_chain(chain)`.
- `tagged_key(public)`, `decode_public(data)`.

Types:

- `Chain`, `PendingPreKey`, `SessionState`, `Reservation`, `SessionRecord`, `SessionMatch`.
- `SenderMessageKey`, `SenderKeyState`, `SenderKeyRecord`, `PreKeyRecord`, `SignedPreKeyRecord`.

Reservation helpers:

- `reservation_permits(r, index)`, `reservation_prepare(mut r, next_counter, count, incarnation) -> u32`, `reservation_mark_committed(mut r)`, `reservation_waive(mut r)`, `reservation_rebase(mut r)`, `reservation_reset_chain(mut r)`, `reservation_requires_durable_commit(r)`.

Codecs:

- `encode_session_state(state)`, `decode_session_state(input)`, `session_state_size(state)`.
- `encode_session_record(record)`, `encode_session_record_with_incarnation(record, incarnation)`, `decode_session_record(input)`, `decode_session_record_live(input, incarnation)`.
- `encode_sender_key_record(record)`, `encode_sender_key_record_with_incarnation(record, incarnation)`, `decode_sender_key_record(input)`, `decode_sender_key_record_live(input, incarnation)`.
- `encode_pre_key(record)`, `decode_pre_key(input)`.
- `encode_signed_pre_key(record)`, `decode_signed_pre_key(input)`.
- `encode_identity_key_pair(pair)`, `decode_identity_key_pair(input)`.
- `encode_message_key(key)`, `decode_message_key(input)`.
- `encode_chain(chain)`, `decode_chain_sender(input)`, `decode_chain_receiver(input)`.

Archive behavior:

- `push_latest_archive(previous, bytes)`, `install_session(record, state)`, `materialize_reservation(record)`, `promote_archived(record, index, candidate)`.
- `matches_selection(state, selection)`, `archive_candidates(record, selection)`, `matching_session(record, version, base_key)`, `prekey_existing_match(record, version, base_key, remote_identity)`.

Names, storage and clock:

- `sender_key_name(group, sender)`, `sender_key_split_at(key, group_len)`.
- `Storage` service with `get`, `put`, `delete` and `contains`, plus `Storage.Memory` layer and `memory_storage()`.
- `load_session_record(address)`, `load_session_record_live(address, incarnation)`, `store_session_record(address, record)`, `store_session_record_live(address, record, incarnation)`, `delete_session_record(address)`.
- `load_sender_key_record(address)`, `load_sender_key_record_live(address, incarnation)`, `store_sender_key_record(address, record)`, `store_sender_key_record_live(address, record, incarnation)`, `delete_sender_key_record(address)`.
- `load_pre_key(id)`, `store_pre_key(record)`, `delete_pre_key(id)`, `contains_pre_key(id)`.
- `load_signed_pre_key(id)`, `store_signed_pre_key(record)`, `delete_signed_pre_key(id)`, `contains_signed_pre_key(id)`.
- `load_identity_key_pair()`, `store_identity_key_pair(pair)`.
- `signed_pre_key_timestamp_seconds(wall_ns)`, `new_signed_pre_key(id, key_pair, signature)` needs `std.sys.Clock`, `store_new_signed_pre_key(id, key_pair, signature)` needs `Storage` and `Clock`.

## 15. Invariants

- Random and mutated stored bytes never trap any decoder. Each decode returns a value or a typed error.
- Encode then decode then encode reaches a fixed point for every record kind.
- `expanded()` on a seed form equals HKDF-SHA256 with zero salt, info `WhisperMessageKeys` and length 80, split cipher, mac, iv.
- The untrusted reload burn equals repeated `chain_step` on the sender chain.
- Archive lists hold at most 40 entries after install and push operations, newest first.
