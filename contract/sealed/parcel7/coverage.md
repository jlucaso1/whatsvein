# Coverage parcel 7 vs Rust tests

Oracle is `oxidezap/whatsapp-rust` at `3c7875effacf5bb2f584f55471f21f4dcb32b895`.
Counts below come from counting `#[test]` in the pinned tree.

## Sealed checks

165 checks in `checks.json`.

| Kind | Count |
|---|---:|
| constants.table | 1 |
| jid.parse | 33 |
| jid.parse_error | 10 |
| jid.eq | 6 |
| info.parse | 46 |
| enc.classify | 17 |
| padding.unpad | 13 |
| phash.hash | 6 |
| phash.validate | 3 |
| status.ensure | 7 |
| status.assemble | 5 |
| retry_keys.build | 3 |
| errors.taxonomy | 12 |
| invariant.phash_order_independent | 1 |
| invariant.unpad_never_traps | 1 |
| invariant.jid_render_reparses | 1 |

Fixtures hold cases plus the constants table. Every expected value was produced by running the oracle extractor. Designer inputs are the case shapes in the extractor. Cross checks inside the extractor abort extraction on disagreement. The enc cross check compares the selection walk plus annotation reads against `categorize_enc_nodes` on buckets, unknown types, retry max, hide mode, and ordering. The selection cross check pins the oracle test shape with retry counts 1 and 2.

## Rust test mapping

Status C means the behavior is pinned by a fixture or invariant. P means the core behavior is pinned and a named part is declared out. F means declared out for this parcel.

### wacore/src/messages.rs (51 tests)

| Area | Tests | Status |
|---|---:|---|
| `parse_message_info_tests` routing, enrichment, meta, reporting, bot | part of 51 | C for the fields in the spec. P for the `<verified_name>` cert child, declared out. |
| `plaintext_view_tests` padding errors | part of 51 | C for `unpadded_message_len` and `unpad_message`. F for proto decode views. |
| phash vectors and bcl capture | part of 51 | C. |
| wrap, splice, history sync, skdm-only scans | rest | F. Needs the full `wa.Message` schema. |

### wacore/src/message_processing.rs (22 tests)

| Area | Tests | Status |
|---|---:|---|
| `categorize_enc_nodes` and `EncType` | most of 22 | C, plus per-device selection, annotations, and media type from the receive loop. |
| `process_decrypted_plaintext` | rest | F. Needs the full `wa.Message` schema. |

### wacore/binary/src/jid.rs (43 tests)

| Area | Tests | Status |
|---|---:|---|
| parse, render, display equality | part of 43 | C for the scan and fallback rules in the spec. |
| AD wire codec, serde, interop integrator construction | rest | F. Parcel 1 territory. Integrator stays 0 in this parcel. |

### wacore/src/types/message.rs (19 tests) and wire enums

| Area | Tests | Status |
|---|---:|---|
| envelope coherence | part | F. It drives no parse output. |
| stanza type, poll type, media type, category, edit vocab | generated | C by wire table cases. |

### wacore/src/send/status.rs and send tests (90 tests in file)

| Area | Tests | Status |
|---|---:|---|
| `ensure_status_participants` | part | C. |
| `assemble_status_participants` | part | C, including the over 64 dedup case. |
| privacy meta and revoke target on `wa.Message` | part | F. Needs the full `wa.Message` schema. |

### wacore/src/protocol/retry.rs (22 tests)

| Area | Tests | Status |
|---|---:|---|
| `build_retry_keys_node_with_device_identity` | part | C. |
| retry parse helpers, session recreation, receipt send paths | rest | F. Receive pipeline is deferred. |

### whatsapp-rust `src/message` (5 tests in `src/message.rs`, 34 in `src/message/tests.rs`, over 16000 lines more in receive, dispatch, durability and commit files)

| Area | Status |
|---|---|
| enc selection for one device (`message_enc_nodes_for_device`) | C. Rule reimplemented in the extractor and cross-checked. |
| classify loop buckets, hide mode, retry max, media type | C through `categorize_enc_nodes` plus the media read. |
| decrypt, SKDM store, custom handlers, ack and nack, retry receipts, LID learning, durability, commit batch, dispatch gates | F. Async client state. Next fronts. |
| send pipeline (DM, group, status, newsletter encrypt and fanout) | F. Next front. |

## Pinned asymmetries

- A bad optional JID or number drops to absent. `parse_message_info` still succeeds. The dropped error list is built and discarded in the oracle.
- A bad `recipient` JID in the own branch fails the parse. Other bad JID attributes do not.
- Group sender alt reads only in a known addressing mode. No mode means no alt, even with both participant attrs present.
- Newsletter server id keeps the raw value when the chat is a newsletter. The plain server id filters to 99..=2147476647.
- Empty `type` is `Unknown("")`, not absent. Empty `category` and empty `edit` are the default variants.
- Poll type reads only on a `Poll` envelope.
- Unknown enc types with no bytes content never reach the unknown list. The content check runs first. Missing type tags skip silently too.
- Padding version is the `v` attribute cast to `u8` with wrap. Version 300 reads as 44.
- Retry count clamps at 5 and the max counts skipped nodes.
- Phash keeps duplicates and sorts the phash forms. The agent never enters the form.
- Status ensure replaces a bytes stanza and a bytes participants content when additions exist. Duplicates in the recipient list stay.
- Assemble dedups by user across servers. An own LID user already present stops the anchor append.
- Prekey ids in the retry bundle keep only the low 3 bytes. The oracle debug-asserts the range in debug builds only.
- JID fast scan turns a bad device part into 0 and an agent part over 255 into user text. The fallback errors on both. Which path runs depends on the server being known and the `@` position.

## Declared gaps

- Send pipeline, encrypt fanout, reporting tokens, message secrets.
- Decrypt pipeline, SKDM handling, custom enc handlers, ack and nack, retry receipt sending, dispatch, durability, storage.
- `wa.Message` proto decode and encode, device-sent unwrap, history sync, protocol messages.
- `<verified_name>` cert child decode. The serial attribute is in scope.
- String node content and JID valued attributes.
- Out of range timestamps and the `t` now fallback.
- Envelope coherence helper. It changes no parse output.
- Scheduled reveal key use beyond parsing the meta fields. The key bytes parse is in scope.
- Oracle panics. None are pinned. Candidate functions take the fixture shapes only.

## First slice status

The candidate in `parcels/parcel7-message` passes all 165 sealed checks through `checks/run_checks.py`, plus its own 7 tests.
