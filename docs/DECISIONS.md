# Decisions

- One sealed contract per parcel. `verifier/` decides pass or fail.
- Acceptance is 100% of sealed checks. No check is removed to shrink code.
- Dependencies are Blood std and official Blood packages only.
- Blood 0.0.25 is pinned. The archive SHA-256 is in `tools/SHA256SUMS.txt`.
- The Blood tarball has files at its root. Extract it without `--strip-components`.
- CI runs one job per parcel. `tools/ci_parcels.py` runs check, test, and verifier per parcel.
- A failure listed in `tools/known_failures.txt` still runs on CI. It does not fail CI. Remove the line when the parcel passes.
- Source files over 800 lines are listed in `tools/size_baseline.txt`. The size guard fails on a new file over the limit or growth past the listed count.
- Blood 0.0.25 has no coverage report. CI reports test counts and verifier metrics per parcel.

## 2026-12-23 effects audit of parcels 1 to 7

Baseline is commit 9d58e2e. LOC counts come from `verifier/metrics.py` over candidate `.blood` files.
The sealed contracts for parcels 1 to 7 did not change in this work.
The sealed check runners call the pure cores with fixture bytes, for example `contract/sealed/parcel6/checks/run_checks.py` line 200 and `contract/sealed/parcel2/checks/run_handshake.py` line 406.
Those signatures stay.
New live entry points draw from `std.sys.Random` or `std.sys.Clock` under `needs` and call the same cores under `fails`.

| Parcel | Lines before | Lines after | LOC before | LOC after |
|---|---|---|---|---|
| parcel1-binary | 5732 | 5732 | 5411 | 5411 |
| parcel2-noise | 4035 | 4120 | 3722 | 3794 |
| parcel3-libsignal | 3557 | 3641 | 3266 | 3340 |
| parcel4-waproto | 2876 | 2915 | 2715 | 2752 |
| parcel5-storage | 1847 | 1847 | 1703 | 1703 |
| parcel6-pqxdh | 1363 | 1390 | 1265 | 1289 |
| parcel7-message | 2018 | 2025 | 1888 | 1893 |

Parcel 1 is declared already correct. No file changed.
A source scan found no clock, random, store, or net parameters.
Public functions fail with typed errors, for example `unmarshal` at `parcels/parcel1-binary/decode.blood` line 262.
The one trait is `ByteWriter` at `parcels/parcel1-binary/encode.blood` line 33.
Encoders take it as a generic parameter, for example `enc_list_start` at line 68 of the same file.
Dispatch is compile time. The two writers are `VecWriter` at line 41 and `FailWriter` at line 57.

Parcel 2 was refactored.
`KeyPair.generate_live` at `parcels/parcel2-noise/keys.blood` line 97 needs `std.sys.Random`.
The XX, IK, and fallback constructors gained live forms at `parcels/parcel2-noise/handshake.blood` lines 104, 108, 244, 317, 321, and 398.
`IkResponder.respond_fallback_live` is at line 459 of the same file.
`select_pattern_live` at line 495 needs `std.sys.Clock` and computes seconds from `Clock.wall()`.
The sealed constructor at line 85 and the other cores did not change.

Parcel 3 was refactored.
`KeyPair.generate_live` is at `parcels/parcel3-libsignal/keys.blood` line 47.
`xeddsa_sign_live` is at `parcels/parcel3-libsignal/xeddsa.blood` line 84.
`initialize_initiator_live` is at `parcels/parcel3-libsignal/session.blood` line 358.
`session_decrypt_live` is at line 576 of the same file.
The sealed cores at lines 305 and 506 did not change.
Each live form needs `std.sys.Random` and fails with the core error plus `std.os.Errno`.

Parcel 4 was refactored in one place.
`encode_record_live` at `parcels/parcel4-waproto/record.blood` line 53 draws a 16 byte IV from `std.sys.Random`.
The sealed core `encode_record` at line 15 did not change.
The rest of the parcel is declared already correct.
Wire, schema, and appstate code are pure functions of their inputs and fail with `DecodeError`, `EncodeError`, or `AppStateError`.

Parcel 5 is declared already correct. No file changed.
`Storage` is a Blood service at `parcels/parcel5-storage/store.blood` line 3 with a memory layer at line 14.
Load and store helpers need `Storage`, starting at line 41.
`new_signed_pre_key` at line 150 needs `std.sys.Clock`.
The sealed runner provides `std.sys.Clock.Fixed` for that call.

Parcel 6 was refactored.
`encapsulate_live` at `parcels/parcel6-pqxdh/kem.blood` line 175 needs `std.sys.Random` and fails with `KemError` plus `std.os.Errno`.
The sealed core `encapsulate` at line 146 did not change.
Seed parameters elsewhere are key material, not ambient randomness.

Parcel 7 was refactored with a refinement type.
`BotTimestampMs` at `parcels/parcel7-message/constants.blood` line 9 bounds milliseconds by `TIMESTAMP_MIN_MS` and `TIMESTAMP_MAX_MS`.
The manual range test in `bot_timestamp_ms` became `BotTimestampMs.check` at `parcels/parcel7-message/parse_info.blood` line 372.
The rest of the parcel is declared already correct.
Parse, classify, padding, and hash code take all inputs as data and fail with typed errors.

A source scan of parcels 1 to 7 found no closure parameters and no `Result` return types in public functions.
Every parcel already used `fails` with a named error enum.
The gaps were ambient randomness and one ambient clock read in parcel 2, plus the manual range test in parcel 7.

Local blood test counts after the changes are parcel 1 passed 26, parcel 2 passed 47, parcel 3 passed 49, parcel 4 passed 14, parcel 5 passed 9, parcel 6 passed 14, and parcel 7 passed 8.
Local verifier results pass for parcels 3, 5, 6, and 7.
Parcel 1 code did not change from the baseline tree that CI passed.
Parcels 2 and 4 each hit one 30 second timeout in a sealed random invariant on this arm64 workbox.
The same timeouts reproduce on the unmodified 9d58e2e trees, with 260 of 261 parcel 4 checks passing.
CI on x86_64 is the oracle for those two invariants.
CI run for the code head c382258 is https://github.com/jlucaso1/whatsvein/actions/runs/51250755434.
That run passed every parcel job. This file is the only change after that head, so the parcel trees are unchanged.

## 2026-12-24 Blood 0.0.22 upgrade

Blood moved from 0.0.19 to 0.0.22. Release assets were verified against the
official SHA256SUMS.txt; the pinned hashes are in `tools/SHA256SUMS.txt`.
Sealed contracts were resealed with only the Blood version string changed.
No parcel source changed: no parcel uses `Mutex.with_try`, `derive_dispatch`,
`std.sys.Fs` layers, `Stat`, or `pkg/quic`, and no cross-package `priv`
field read or stricter ownership error appeared.
Local `tools/ci_parcels.py` passes check, test, and verifier for parcels 0
to 8, and `verifier/selftest.py` passes 7 of 7 cases.

## 2026-12-24 Parcel 8 closed, parcel 9 opened

Parcel 8 slices 10b, 10c and 10d seal the 1:1 call parse, the group call
builders and the group call parses with their `parse_call_stanza`
integration. Parcel 8 closes at 2785 sealed checks. Declared gaps stay:
the feature gated `voip-control` media offer capture, client dispatch,
call state machines, media, and the waiting room retained byte exact
accounting boundary.

Parcel 9 is appstate complete over the parcel 4 pure core, in slices:
9a patch list node parsing (`patch_decode.rs`), 9b processor snapshot
and patch dispatch with mutation application, sorting and duplicate
detection (`processor.rs`), 9c collection schema registry and mutation
validation (`schemas.rs`, `schemas_unlisted.rs`, `validation*.rs`).
Async sync, key lookup callbacks and persistence stay out until the
core parcel names their effects. Parcel 10 is the core parcel: types,
send path and store pure cores, then mobile, history sync and media,
and the session and sync engines.

## 2026-12-24 Parcel 10 slice 10a declared: core types and store models

Oracle pin: whatsapp-rust `162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`,
the same pin parcel 8 sealed against. Blood 0.0.22. Zero dependencies
beyond Blood std. Every source file stays under 800 lines.

Slice 10a is the pure core-types and store-models slice of parcel 10,
disjoint from parcel 9 appstate: no appstate sync, `AppSyncStore`,
`AppStateSyncKey`, WASA roots, or labels enter here. In scope, from
`wacore/src/types` and `wacore/src/store` at the pin:

- `types/jid.rs`: Signal and protocol address rendering (legacy `c.us`
  mapping), status and PQ scoped session names, ADV account JID, lock
  ordering, user and device sort-dedup, sender-key names. The JID and
  server model itself follows `wacore/binary/src/jid.rs` as parcel 8
  sealed it, plus `user_server`, hosting, and `identity_agent`.
- `types/lid_pn.rs`: `LearningSource` wire table with the `other`
  default, `LidPnEntry`, heap byte count. The live constructor needs
  `std.sys.Clock`; the timestamped core stays pure.
- `types/presence.rs`: `PresenceStatus`, `ChatActivity` serde names
  and default, `ReceiptType` wire and serde names kept apart, with the
  `Other` payload preserved verbatim.
- `types/wire_enums.rs`: `StanzaMessageType`, `PollType`,
  `EncMediaType`, `DecryptFailMode`, `MemberAddMode`,
  `MemberShareHistoryMode`, `DisallowedListAction`,
  `GroupParticipantType`, receipt mode bits. Fallback and default
  arms keep the oracle asymmetry per enum.
- `types/message_secret.rs`: 32 byte validated secret, redacted
  debug form, typed length error carrying only the length.
- `store/error.rs`: `StoreError` taxonomy and messages, and the
  busy-or-locked classification over an explicit source chain.
- `store/cache.rs`: `CacheStore` as a Blood service effect with an
  in-memory layer; TTL expiry is a pure core over explicit seconds,
  the live forms need `std.sys.Clock`.
- `store/traits.rs` pure models only: `PackedPreKeys`, Kyber prekey
  row and set plan, `StoredMessageSecret`, `LidPnMappingEntry`,
  `TcTokenEntry`, `MsgSecretEntry` with its expiry and timestamp
  merges, `DeviceInfo`, `DeviceListRecord`, `DeviceAccountTypeUpdate`,
  pending-inbound revision, mutation and group-sender selection, and
  `StoredLinkPreviewSettings`. The async store traits themselves,
  `Device`, commands, persistence, in-memory and signal-cache backends
  stay for later parcel 10 slices, as do send, mobile, history sync,
  media, and the session and sync engines.

Slice 10a is sealed at 347 checks and the verifier passes: candidate
`blood check` and `blood test` (11 tests) plus 347 of 347 sealed
checks, 10 Blood files, 2161 lines, every file under 800 lines.
Fixtures were transcribed from the oracle pin and computed in
`oracle/seal.py`; the Rust oracle was read, not executed, for this
slice. Declared divergences are in
`contract/sealed/parcel10/coverage.md`. Parcel 10 stays open: the
async store traits, device, commands, persistence, backends, send,
mobile, history sync, media, and the session and sync engines are
later slices.

## 2026-12-24 Parcel 9 closed, parcel 10 slice 10a integrated

Parcel 9 appstate lands complete over the parcel 4 pure core, in the
slices declared when parcel 8 closed: 9a sync action schemas and
registry (254 checks), 9b mutation validation and proto shapes (158
checks), 9c patch processing, patch-list node parsing, record
encode/decode restated standalone (134 checks). Parcel 9 closes at
546 sealed checks. Declared gaps and approximations stay in
`contract/sealed/parcel9/coverage.md`: async sync, key lookup
callbacks, persistence, downloads and event dispatch remain with the
core parcel.

Parcel 9 and parcel 10 slice 10a were developed in parallel on
disjoint trees and integrated onto the parcel 8 close head. The only
shared file is this log: the parcel 10 declaration appends after the
parcel 8 close entry, and this entry records the parcel 9 close.
Sealed checks across parcels 0 to 10 total 6149. Parcel 10 stays
open for its later slices.

## 2026-12-24 Parcel 10 slice 10b declared: store effects, device, commands, persistence, pure backends

Oracle pin: whatsapp-rust `162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`,
the same pin slices 10a and parcel 8 sealed against. Blood 0.0.22.
Zero dependencies beyond Blood std. Every source file stays under
800 lines. The oracle is read, not executed, for this slice.

Slice 10b is the store-effects and pure-backends slice of parcel 10,
disjoint from parcel 9 appstate: no `AppSyncStore`, `AppStateSyncKey`,
WASA roots, labels, or business directory enter here. In scope, from
`wacore/src/store` at the pin:

- `traits.rs` async store traits as Blood service effects with
  `needs`/`fails { StoreError }`: `SignalStore`, `ProtocolStore`,
  `DeviceStore`, and `MsgSecretStore`, with the oracle default
  behaviours as derived helpers (batch loops that stop on first
  error, conservative `has_signal_state_for_user`, fail-closed
  enumeration, Kyber and pending-inbound unsupported defaults,
  group-metadata and retirement-intent defaults, account-type
  defaults, link-preview and mobile-init refusals, sent-message
  read refusal). `Backend` is the composition of the four services;
  appstate stays parcel 9, so no `AppSyncStore` member.
- `device.rs` pure model: `Device` fields and defaults with explicit
  key material and clock inputs (live key generation stays out),
  `DevicePropsOverride` builders and application over a props model,
  default history-sync config and device props, cached noise cert
  and server cert chain, `ServerClientExpiration` decision,
  mobile identity hash, companion registration data fields.
  Client-payload protobuf assembly and mobile-session validation
  stay for later slices.
- `commands.rs`: every `DeviceCommand` variant, its redacted debug
  form, and `apply_command_to_device_at` as a pure transition with
  an explicit clock; the live form needs `std.sys.Clock`.
  Mobile-session binding commands carry an opaque binding token;
  mobile validation stays out.
- `persistence.rs` pure model: init decision over exists/load,
  dirty and notify state, command processing marking dirty, the
  save decision (dirty swap, restore on failure), and the snapshot
  decision. Background saver, runtime, and shutdown stay out.
- `in_memory.rs` pure backend: one in-memory layer per store
  service over shared state, with the oracle semantics for
  identities, sessions, prekeys (uploaded flag, packed batches),
  signed prekeys, sender keys, Kyber rows and ID reservation wrap,
  sender-key device tracking, LID-PN mappings with reverse index,
  base keys, device lists with account types, group metadata and
  retirement intent, TC tokens with atomic merges, sent messages,
  pending inbound with conditional mutations, message secrets with
  merge and expiry, device row, and link-preview settings.
  Appstate tables, test gates, and failure injection stay out.
- `signal_cache.rs` pure backend core: cache constants and high
  watermark, protocol-address user extraction and matching, the
  user-indexed cache with removal ring and opaque removals, the
  pending wire gate set, and a dirty/deleted byte-store state with
  flush plan and clean-entry eviction. The async flush engine,
  checkout, identity continuity journal, and durability chaos stay
  for later slices.

Send, mobile, history sync, media, AB props, and the session and
sync engines stay for later parcel 10 slices.

Slice 10b is sealed at 462 checks (115 new) and the verifier
passes: candidate `blood check` and `blood test` (16 tests) plus
462 of 462 sealed checks, 20 Blood files, 5258 lines, every file
under 800 lines. Fixtures were transcribed from the oracle pin and
computed in `oracle/seal10b.py`; the Rust oracle was read, not
executed, for this slice. Declared divergences are in
`contract/sealed/parcel10/coverage.md`. Parcel 10 stays open:
send, mobile, history sync, media, AB props, client-payload
assembly, the async signal-cache flush engine, and the session
and sync engines are later slices.
## 2026-12-24 Parcel 10 slice 10c declared: send path pure core

Oracle pin: whatsapp-rust `162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`,
the same pin slices 10a and 8 sealed against. Blood 0.0.22. Zero
dependencies beyond Blood std. Every source file stays under 800
lines. Slice 10c is the send-path pure core of parcel 10, disjoint
from slice 10a types/store models and from parcel 9 appstate: no
encryption, session stores, stanza node building over proto
messages, transport, or async orchestration enters here. In scope,
from the oracle pin:

- `wacore/src/send.rs` stanza constants and `StanzaType`;
  `send/classify.rs` ciphertext-kind to enc-type extraction only
  (proto classification stays with the message parcel);
  `send/dm.rs` device partition, recipient fanout, DM and pairwise
  retry error taxonomies, pairwise retry route validation;
  `send/group.rs` SKDM target retention, reportable-device
  retention, group phash set, stale-user selection, distribution
  policy and required-distribution causes; `send/peer.rs` and
  `send/status.rs` error model and status participant assembly;
  `messages.rs` participant list hash and BCL hash validation;
  `types/message.rs` addressing mode and message category wire
  models the send path branches on.
- `wacore/src/protocol/retry.rs` pure retry core: count admission
  and sender-count parsing, diagnostic buckets, session recreation
  policy, registration mismatch and id parsing, base-key action,
  retry reasons, key-inclusion policy, unknown-device drop, receipt
  meta mode. The live session-recreation form needs `std.sys.Clock`;
  the decision core takes explicit seconds.
- `wacore/src/protocol/nack.rs` nack reason codes, including 421
  stale group addressing mode, plus the nack class and
  failure-reason meta gates from `src/receipt.rs`.
- `src/receipt.rs` pure receipt models: visibility self-only
  decision, aggregate chunk bound, peer-thread and receipt-user
  predicates, sender alt, simple receipt addressing classification,
  delivery receipt type and addressing model.
- Ack settlement decision from `src/client/node_io.rs`
  (`check_phash_against_ack`, `check_scheduled_phash`) as a pure
  model over explicit ack attributes, with a settlement service
  effect and a memory layer. Two issue behaviours are pinned as
  sealed checks: the phash bind of #2498 (only an agreeing ack with
  no code or error and an id binds group audience evidence; a
  missing phash binds nothing, a mismatch repairs instead of
  binding) and the 421 of #2388 (420/421 group rejection rolls back
  SKDM marks and group metadata, binds and confirms nothing, and a
  stale connection generation pends the cleanup as unconfirmed).
  The group audience envelope and group retry authorization from
  `src/retry.rs` are the evidence half of that bind.

Later parcel 10 slices own encryption and stanza preparation over
proto messages, resolved-device memos, the async store traits,
device, commands, persistence, backends, mobile, history sync,
media, and the session and sync engines.

Slice 10c is sealed at 537 checks for slices 10a and 10c together
(190 new) and the verifier passes: candidate `blood check` and
`blood test` (14 tests) plus 537 of 537 sealed checks, 13 Blood
files, 3909 lines, every file under 800 lines. Fixtures were
transcribed from the oracle pin and computed in
`oracle/send_fixture.py`; the Rust oracle was read, not executed,
for this slice. Declared divergences are in
`contract/sealed/parcel10/coverage.md`. Parcel 10 stays open:
encryption and stanza preparation over proto messages, resolved
device memos, the async store traits, device, commands,
persistence, backends, mobile, history sync, media, and the
session and sync engines are later slices.

## 2026-12-24 Parcel 10 slices 10b and 10c integrated

Slices 10b (store effects and pure backends) and 10c (send path
pure core) were developed in parallel on the slice 10a head and
integrated here. The sealed contract is resealed by running
`oracle/seal.py` (slices 10a and 10c) and then `oracle/seal10b.py`,
which appends the slice 10b checks: 652 sealed checks in total
(347 from 10a, 115 from 10b, 190 from 10c). The verifier passes:
candidate `blood check` and `blood test` (19 tests) plus 652 of
652 sealed checks, 23 Blood files, 7006 lines, every file under
800 lines. Sealed checks across parcels 0 to 10 total 6454.
Parcel 10 stays open: encryption and stanza preparation, mobile,
history sync, media, AB props, client-payload assembly, the async
signal-cache flush engine, and the session and sync engines are
later slices.

## 2026-12-24 Parcel 10 slice 10d declared: mobile, history sync and media pure models

Oracle pin: whatsapp-rust `162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`,
the same pin slices 10a sealed against. Blood 0.0.22. Zero
dependencies beyond Blood std. Every source file stays under 800
lines. Slice 10d extends the parcel 10 sealed contract and the
`parcel10-core` package with pure models only; it is disjoint from
the send and store-trait slices.

In scope, from the oracle pin:

- `mobile/environment.rs`: configuration error taxonomy, validated
  registration and TCP endpoints with the portable-host rule, trust
  anchors, the SHA-256 environment binding, and bound-value checks.
- `mobile/registration.rs`: registration identity digest, operation
  and consent vocabularies, attempt and commit tokens, stage and
  outcome, policy, checkpoint, and the pure workflow state machine
  (begin, complete, expire, abandon, external code, persistence
  confirmation, restore) over caller-supplied milliseconds.
- `mobile/session.rs` pure models: session error taxonomy, platform
  mapping, app version parsing, device profile text validation,
  login options validation, Noise prologue, certificate expiry
  policy decision. Payload encoding, certificate signature
  verification, and the XX handshake stay out.
- `store/mobile_session.rs` pure models: stored platform and role
  serde names, session binding construction and validation, and
  primary/companion PN validation. Device keys stay out.
- `history_sync.rs` pure models: error taxonomy, decompressed-size
  ceiling, result record shape, LID mapping source and the
  bulk-over-conversation dedupe, inline-or-heap secret bytes,
  message-secret and TC-token records, own-pushname identity and
  absent-sentinel rules. Inflate, protobuf walk, and streaming stay
  out.
- `sync_engine/history.rs`: recovery, admission, publication
  receipt point, and activity accounting with generations.
- `download.rs` and `upload.rs` pure models: media type table
  (HKDF info, MMS type, upload path, encryption), preparation and
  decryption error taxonomies, decryption mode with redacted debug,
  media hosts and route, encrypted length, sidecar selection, and
  encrypted-media records. HTTP, key derivation, and cipher streams
  stay out.
- `media_retry.rs` pure models: error taxonomy, result with
  redacted debug, error-code and result-type mappings, HKDF info
  and IV size. Receipt encryption, node building, and notification
  decryption stay out; mediaconn remains parcel 8.

Declared out: `mobile/token.rs` (PBKDF2/HMAC-SHA1 token derivation),
`mobile/primary/*`, `mobile/registration_wire/*`, history inflate
and extraction, media HTTP and crypto streams, and the session and
sync engines beyond the history admission models above.

Slice 10d is sealed at 248 new checks (595 parcel 10 checks total
with 10a) and the verifier passes: candidate `blood check` and
`blood test` (16 tests) plus 595 of 595 sealed checks, 17 Blood
files, 4705 lines, every file under 800 lines. Fixtures were
transcribed from the oracle pin and computed in
`oracle/seal_10d.py`; the Rust oracle was read, not executed, for
this slice. Declared divergences are in
`contract/sealed/parcel10/coverage.md`. Parcel 10 stays open: send,
async store traits, device, persistence, mobile token/primary/
registration-wire, history extraction, media HTTP/crypto, and the
session and sync engines are later slices.

## 2026-12-24 Parcel 10 slice 10d integrated

Slice 10d (mobile, history-sync and media pure models) was
developed in parallel on the slice 10a head and integrated here
over slices 10b and 10c. The sealed contract is resealed by running
`oracle/seal.py` (slices 10a, 10c and 10d) and then
`oracle/seal10b.py`, which appends the slice 10b checks: 900 sealed
checks in total (347 from 10a, 115 from 10b, 190 from 10c, 248 from
10d). The verifier passes: candidate `blood check` and `blood test`
(24 tests) plus 900 of 900 sealed checks, 30 Blood files, 9550
lines, every file under 800 lines. Sealed checks across parcels 0
to 10 total 6702. Parcel 10 stays open: encryption and stanza
preparation, AB props, client-payload assembly, mobile token,
primary and registration-wire, history inflate and extraction,
media HTTP and crypto, the async signal-cache flush engine, and
the session and sync engines are later slices.

## 2026-12-24 Parcel 10 slice 10e declared: encryption and stanza preparation, AB props, client payload

Oracle pin: whatsapp-rust `162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`,
the same pin slices 10a to 10d sealed against. Blood 0.0.22. Zero
dependencies beyond Blood std. Every source file stays under 800
lines. Slice 10e extends the parcel 10 sealed contract append-only:
the 900 checks of slices 10a to 10d keep their ids, kinds, cases and
descriptions byte-identical, and the new checks follow them. It is
disjoint from mobile, history sync and media (slice 10d) and from
the session and sync engines (later slices).

In scope, from the oracle pin, as pure models and Blood effects:

- `send/classify.rs` over a proto-message field-presence model:
  classified and history wrapper tables, unwrap, group-history
  detection, stanza type, media type, message meta node, peer
  options, decrypt-fail hiding, bot welcome, status privacy meta
  and revoke target, plus `types/message.rs` edit attribute,
  push priority, privacy-sensitive and envelope coherence, and
  the member-label and chat-theme message shapes.
- `send/encrypt.rs` preparation core: error taxonomies, sender
  identity role and device-identity decision, recorded-error
  split, raw fan-out fold, participant node shape, fan-out
  summary, session plan model with overrides, effective-address
  memo and device-list fingerprint, session addressing modes,
  the probe-loop session planning decision (PQ, LID-first,
  frozen, prekey indices), prekey fetch outcome decision, and
  fan-out chunk bounds. Signal session establishment, pairwise
  and group cipher operations, spawn and locks stay out: they
  are the libsignal parcels and the engine slices.
- `send/resolved_devices.rs`, and the stanza assembly decisions
  of `send/dm.rs`, `send/group.rs`, `send/peer.rs` and
  `send/status.rs` over an explicit stanza node model: resolved
  group and DM device sets with phash, DM signal addressing
  memo, DM and group stanza shapes, fan-out and distribution
  policy decisions, peer stanza shape and preflight, status
  participant insertion. Reporting-token generation, plaintext
  padding and encoding, device resolution and transport stay
  out.
- `store/ab_props.rs`: the watched interest table and PQ codes,
  cache and snapshot state with generation, seed and interest
  revision rules, typed bool and int reads with their cache and
  snapshot asymmetries, and the cache as a Blood service effect
  with a memory layer. The AB catalog and props IQ stay parcel
  8; fetch serialization stays with the client slice.
- `client_profile.rs` and client-payload assembly from
  `store/device.rs`: profile constructors, user-agent and
  web-info models, base, login and registration payloads, the
  MD5 build hash, and protobuf encoding of the payload and of
  device props. The device model keeps its opaque profile name;
  the profile is an explicit input here until the device model
  carries it. Handshake transport stays out.

Declared out: mobile, history sync, media, the session and sync
engines, libsignal cipher operations, prekey bundle processing,
reporting tokens, and node transport.

## 2026-12-24 Parcel 10 slice 10e closed: 319 new checks, 1219 total

Slice 10e sealed append-only after the 900 checks of slices
10a-10d, which stayed byte-identical through every reseal
(`oracle/seal.py`, then `oracle/seal10b.py`, then
`oracle/seal_10e.py`). The candidate adds seven files, each
under 800 lines: `stanza_node.blood`, `proto_message.blood`,
`encrypt_prepare.blood`, `stanza_prepare.blood`,
`ab_props.blood`, `client_payload.blood`, and
`parcel10_10e_tests.blood`. Sealed checks pass 1219 of 1219;
candidate `blood check` and `blood test` pass; the size guard
passes. Four harness expectations were corrected against the
oracle before closing (classic cold-device LID upgrade, DM
partition order, AB snapshot enabled on invalid values, meta
view-once inline precedence), each resealed with the first 900
checks unchanged.

Declared gaps and divergences: proto messages are
field-presence models, not decoded protobuf; session existence
is an explicit address set; interest and stale-user sets return
sorted where the oracle collects hash sets; an address lookup
past the device list is absent where the oracle indexes; the
client profile is an explicit input while the device model
keeps its opaque profile name; the stanza node render is
canonical for checks, not wire bytes. Mobile, history, media,
the session and sync engines, libsignal cipher operations,
prekey bundle processing, reporting tokens, plaintext padding
and encoding, device resolution, transport and handshake stay
out, as declared.

## 2026-12-24 Parcel 10 slice 10f declared: mobile token, primary, registration wire, history inflate and extraction

Oracle pin: whatsapp-rust `162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`,
the same pin slices 10a to 10d sealed against. Blood 0.0.22. Zero
dependencies beyond Blood std. Every source file stays under 800
lines. Slice 10f extends the parcel 10 sealed contract append-only
(the 900 checks of slices 10a to 10d stay byte-identical, new checks
append after them) and the `parcel10-core` package with pure models
and effects only; it is disjoint from the encryption, stanza, AB
props, client-payload, media and engine slices.

In scope, from the oracle pin:

- `mobile/token.rs`: Android token material validation, PBKDF2-HMAC-SHA1
  secret derivation, HMAC-SHA1 token in base64 and form-encoded
  forms, and the iOS MD5 registration token. SHA-1 and MD5 are pure
  Blood; no production salt, package material or static token is
  assumed.
- `mobile/primary/*` pure models: link error taxonomy, pairing
  method and challenge vocabularies, challenge support and response
  validation, pairing location, continuation and timestamp
  validation, companion QR parsing, pairing-code parsing, account
  and companion JID validation, key-index allocation and identity
  parameter validation, PEM profile validation and key derivation,
  and the pending/acknowledged companion state models. ADV signing
  and verification, DH/AEAD exchange, notification node parsing and
  IQ stanza building stay out.
- `mobile/registration_wire/*` pure models: endpoint paths, wire
  error taxonomy, form encoding (wire, percent, RFC 3986, form text,
  URL-safe base64 padding), consent birth date and app-store age
  signal, verification method and platform vocabularies, app
  version, header profile and request-token validation, common-field
  and builder validation, common form assembly, token-use and
  code-normalization rules, flash code, wait hints, delivery hints,
  response status and the endpoint-scoped response decision.
  Envelope encryption, material snapshot serde and HTTP transport
  stay out.
- `history_sync.rs` inflate and extraction: bounded zlib inflate,
  protobuf varint/tag/field skipping, top-level field walk with
  conversation counting, own-pushname, NCT salt, bulk LID mapping
  and call-record budget extraction, plus conversation metadata
  (id, PN/LID JIDs, TC token and timestamps) extraction. Streaming
  windows, typed protobuf decode, message-secret fast extraction
  and the visitor sink density reserve stay out.

Declared out: encryption and stanza preparation, AB props,
client-payload assembly, media HTTP and crypto, and the session and
sync engines.

Slice 10f sealed and closed: 251 new checks, parcel10 at 1151
checks, earlier 900 checks byte-identical. Verifier PASS on the
sealed contract (1151 passed, 0 failed, 0 skipped, 0 refused);
`blood check` and `blood test` pass in `parcels/parcel10-core`.
Declared gaps stay as declared above: ADV signing, DH/AEAD primary
exchange, primary notification parsing and IQ building, registration
envelope encryption, material snapshot serde, HTTP transport,
response JSON parsing, history streaming windows, typed protobuf
decode, message-secret fast extraction and visitor sink density
reserve. Encryption/stanza, AB props, client-payload assembly, media
and engines remain with other fronts; parcel10 stays open.

## 2026-12-24 Parcel 10 slice 10g declared: media HTTP/crypto, signal-cache flush, session and sync engines

Oracle pin: whatsapp-rust `162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`,
the same pin slice 10a sealed against. Blood 0.0.22. Zero
dependencies beyond Blood std. Every source file stays under 800
lines. Slice 10g extends the parcel 10 sealed contract append-only
and the `parcel10-core` package with pure state models and effects;
no socket, timer, task, or file I/O enters here. The oracle is read,
not executed, for this slice.

In scope, from the oracle pin:

- Media crypto (`wacore/src/download.rs`, `wacore/src/upload.rs`):
  HKDF media-key expansion (IV, cipher key, MAC key slices of the
  112-byte output), AES-256-CBC with PKCS#7, truncated HMAC-SHA256,
  buffered encrypt with automatic or overridden streaming sidecar,
  verify-and-decrypt with encrypted/plaintext hash checks and the
  oracle error order, plaintext SHA-256 validation, and the
  incremental encryptor/decryptor state models (remainder, withheld
  tail, sidecar windows). Live key generation needs
  `std.sys.Random`; caller-supplied keys stay pure.
- Media HTTP pure models (`wacore/src/net.rs`,
  `wacore/src/download.rs`, `src/download.rs`, `src/upload.rs`,
  `src/mediaconn.rs`, `src/http.rs`): HTTP request/response/error
  records with an `HttpClient` service effect and a memory layer,
  download metadata validation, download request preparation
  (static-URL allowlist, route-host origin pinning, token query),
  the mobile media HTTP profile (validation, native routes, header
  application), upload/resume request building, upload progress
  parsing, status classification (auth, throttle, not-found,
  refresh and failover decisions), and the upload-source offset
  model. Real HTTP transport stays with the host adapter.
- Signal-cache flush engine (`wacore/src/store/signal_cache.rs`
  flush phases, `src/signal_flush.rs` scheduler): the ordered
  sessions, identities, sender-keys flush as a pure state model
  over explicit backend outcomes (batch and deletion phases,
  version-matched dirty/gate clearing, sender-key phase
  independence with first-error retention, consumed-prekey probe
  and retirement decisions, deletion-acknowledgment marker
  restore), the pre-wire flush gate decision, and the coalesced
  flush scheduler state word (generation packing, arm, dirty,
  settle, retry backoff). Checkout, identity continuity journal,
  and durability chaos stay out.
- Session engine (`wacore/src/session_engine/`,
  `wacore/src/protocol/reconnect.rs`, `wacore/src/session.rs`):
  the lifecycle state machine (drive leases, attempts, transport
  and authentication phases, pause/resume/shutdown, disconnect
  intent, backoff penalty and sampling, cleanup tickets) over
  explicit monotonic milliseconds, reconnect backoff helpers, and
  the exchange, publication, and retry typestate models.
- Sync engine (`wacore/src/sync_engine/app_state.rs`): sync scope
  admission, batched outcome and critical plan, retry budget and
  backoff, reservation waits, bootstrap state word, collection
  retry state, disposition, snapshot recovery admission, and
  pagination. History admission already landed in slice 10d;
  appstate patch processing stays parcel 9.

Declared out: real HTTP and socket transport, timers and tasks,
media retry receipt crypto and node building, mediaconn IQ
(parcel 8), client orchestration around these engines, and the
signal-cache checkout/journal internals.

Slice 10g is sealed at 413 new checks (1313 parcel 10 checks total
with 10a, 10b, 10c and 10d, append-only from the 900-check base) and
the verifier passes: candidate `blood check` and `blood test` (32
tests) plus 1313 of 1313 sealed checks, 40 Blood files, 14680
lines, every file under 800 lines. Fixtures were computed
independently in `oracle/seal_10g.py` (including a local AES-256
implementation); the Rust oracle was read, not executed, for this
slice. A few hand-transcribed expectations were corrected against
the oracle pin during authoring (lifecycle pause intent and
can-reach, no-driver penalty retention, sender-key deletion
failure retention, incremental encryptor emission lengths, and
the decryptor stream chunking); the candidate follows the oracle
in each case. Declared divergences are in
`contract/sealed/parcel10/coverage.md`: flush batch order is input
order where the oracle iterates hash sets, incremental crypto
models retain bytes instead of hash state with identical emission
and error order, the flush engine result carries the first error
message with the final states where the oracle returns `Err` after
mutating, typestate payloads are opaque models, HTTP headers are
an ordered list, and upload progress extraction reads only the
three string fields. Parcel 10 stays open: encryption and stanza
preparation, AB props, client-payload assembly, mobile token,
primary and registration-wire, history inflate and extraction,
real HTTP transport, and client orchestration around these engines
are later slices. This slice was developed in parallel with slices
10e and 10f on the 10d integrated base; integration reseals in
order `oracle/seal.py`, `oracle/seal10b.py`, then
`oracle/seal_10g.py`.

## 2026-12-24 Parcel 10 slices 10e, 10f and 10g integrated

Slices 10e (encryption and stanza preparation, AB props,
client-payload assembly), 10f (mobile token, primary,
registration-wire, history inflate and extraction) and 10g (media
HTTP/crypto, signal-cache flush, session and sync engines) were
developed in parallel on the slice 10d integrated base and are
integrated here. The sealed contract is resealed by running
`oracle/seal.py`, `oracle/seal10b.py`, `oracle/seal_10e.py`,
`oracle/seal_10f.py` and `oracle/seal_10g.py` in that order: 1883
sealed checks in total (900 from slices 10a to 10d, unchanged and
byte-identical, then 319 from 10e as P10-901 to P10-1219, 251 from
10f as P10-1220 to P10-1470, and 413 from 10g as P10-1471 to
P10-1883). The duplicate MD5 implementations from slices 10e and
10f are merged into one: `md5_digest` returns the 16-byte array and
slice 10f's vector form is `md5_digest_vec`. The verifier passes:
candidate `blood check` and `blood test` (42 tests) plus 1883 of
1883 sealed checks, 56 Blood files, 22229 lines, every file under
800 lines. Sealed checks across parcels 0 to 10 total 7685. Parcel
10 stays open: libsignal cipher operations, prekey bundle
processing, reporting tokens, plaintext padding, device
resolution, proto decode, ADV signing, DH/AEAD exchange, envelope
encryption, response JSON parsing, typed history-sync decode,
real HTTP transport, mediaconn refresh, signal-cache checkout and
eviction, and client orchestration around these engines are later
slices.

## 2026-12-24 Parcel 10 slice 10h declared: libsignal cipher operations, prekey bundle processing, reporting tokens, plaintext padding

Oracle pin: whatsapp-rust `162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`,
the same pin slice 10a sealed against. Blood 0.0.22. Zero
dependencies beyond Blood std. Every source file stays under 800
lines. Slice 10h extends the parcel 10 sealed contract append-only
after the 1883 checks of slices 10a to 10g and the `parcel10-core`
package with pure state models and effects; no socket, timer, task,
or file I/O enters here. The oracle is read, not executed, for this
slice. Parcel 3 (libsignal engine), parcel 6 (PQXDH/Kyber) and
parcel 7 (message parse/padding) are reused by boundary, not
duplicated: the ratchet, X3DH/PQXDH, sender-key chains, curve and
KEM stay in those parcels, and this slice models the protocol
adapter operations around them over explicit state and outcomes,
with a `SignalCipher` service effect and memory layer as the host
boundary.

In scope, from the oracle pin:

- Cipher operations (`wacore/libsignal/src/protocol/operations.rs`,
  `messages.rs`, `error.rs`, `protocol.rs` consts, and
  `wacore/src/send/encrypt.rs` encrypt-one/group entry points):
  ciphertext types and serialized-ciphertext version/trailer
  validation, the `SignalProtocolError` taxonomy with messages and
  the engine-error mapping, identity-change and direction models,
  process-prekey-bundle admission (PQ-ratchet refusal, trust,
  signature length, Kyber session version, PQ identity capture),
  pairwise encrypt admission (session and remote-identity presence,
  trust, guard, sender-chain reservation and restore on engine
  failure, prekey pending flag), decrypt dispatch and owned-message
  consumption, signal decrypt current/archive selection and pending
  identity-change surfacing, prekey decrypt existing/new session
  selection with consumed classic/Kyber prekey reporting, Kyber
  last-resort and atomic-retirement gates, sender-key distribution
  create/process decisions (expected chain identity, already-sending
  and wire-gate store decisions), group encrypt reservation ceiling
  and group decrypt chain selection with error mapping, and the
  encrypt-one enc-type classification. The engine cryptography
  itself stays parcel 3/6 behind the service effect.
- Prekey bundle processing (`wacore/src/prekeys.rs`, bundle record
  in `wacore/libsignal/src/protocol/records.rs`, Kyber node shape in
  `wacore/src/iq/prekeys.rs`): bundle record validation (signature,
  Kyber id/public/signature, account identity, identity snapshot,
  without-Kyber), SHA-1 key-bundle digest and SHA-256 PQ digest,
  prekey-record public-key extraction with full framing validation,
  fetch/upload request node building, and the fetch-response parse
  over the stanza node model (missing list, rejected devices with
  narrowed error codes, `:device` JID normalization, primary
  identity pre-pass from explicit signature-verification outcomes,
  companion device-identity requirement with explicit ADV validation
  outcomes and account-identity fallback, Kyber `<pqkey>`/`<pq>`
  attachment). Parcel 8 already sealed the IQ specs and node shapes;
  ADV certificate validation itself stays a later slice, so its
  outcome is an explicit input here, as is the signed-prekey
  signature verification parcel 3 owns.
- Reporting tokens (`wacore/src/reporting_token.rs`): error
  taxonomy, constants, the field whitelist tree, HKDF info and key
  derivation, varint framing, whitelisted-field extraction from
  encoded message bytes (stable field order, nested re-framing,
  recursion limit, malformed wire fails the whole extraction),
  should-include rule over the proto field-presence model, token
  calculation, generation from encoded bytes with explicit or live
  (`std.sys.Random`) message secret, the `<reporting>` node, the
  message-context-info splice bytes, and message-secret extraction
  from encoded bytes. Proto message encoding stays parcel 4/7; the
  encoded bytes are the input.
- Plaintext padding (`wacore/src/messages.rs`): padding error
  taxonomy, uniform 1..=16 pad length from an explicit random byte
  or live `std.sys.Random`, pad/unpad with version-3 bypass,
  encode-and-pad over pre-encoded content, sender-key distribution
  wrapper framing, message-context-info splice padding, DM
  recipient/own-device plaintext pair, and own-device
  DeviceSentMessage wire framing. Typed proto decode of the
  unpadded plaintext stays out.

Declared out: the libsignal engine and KEM internals (parcels 3
and 6), ADV signing and certificate validation, proto message
encode/decode (parcel 4), device resolution, DH/AEAD exchange,
envelope encryption, response JSON parsing, typed history-sync
decode, real HTTP transport, mediaconn refresh, signal-cache
checkout and eviction, and client orchestration around these
operations.

Slice 10h is sealed at 363 new checks (2246 parcel 10 checks total
with slices 10a to 10g, append-only after P10-1883; the first 1883
checks are unchanged) and the verifier passes: candidate
`blood check` and `blood test` (50 tests) plus 2246 of 2246 sealed
checks, 63 Blood files, 25046 lines, every file under 800 lines.
Fixtures were computed independently in `oracle/seal_10h.py`; the
Rust oracle was read, not executed, for this slice. A few
hand-transcribed expectations were corrected during sealing
(ciphertext trailer boundary lengths); the candidate follows the
oracle in each case. Declared divergences are in
`contract/sealed/parcel10/coverage.md`: engine, signature and ADV
outcomes are explicit inputs, bundle order is input order,
plaintext dispatch returns a route name, and reporting secret
extraction merges repeated context fields over encoded bytes.
Parcel 10 stays open: device resolution, proto decode, ADV
signing, DH/AEAD exchange, envelope encryption, response JSON
parsing, typed history-sync decode, real HTTP transport,
mediaconn refresh, signal-cache checkout and eviction, and
client orchestration around these operations are later slices.
Integration reseals in order `oracle/seal.py`, `oracle/seal10b.py`,
`oracle/seal_10e.py`, `oracle/seal_10f.py`, `oracle/seal_10g.py`,
then `oracle/seal_10h.py`.

## 2026-12-24 Parcel 10 slice 10i declared: device resolution, proto decode, ADV signing, DH/AEAD exchange, envelope encryption

Oracle pin: whatsapp-rust `162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`,
the same pin slices 10a to 10g sealed against. Blood 0.0.22. Zero
dependencies beyond Blood std. Every source file stays under 800
lines. Slice 10i extends the parcel 10 sealed contract append-only
(the 1883 checks of slices 10a to 10g stay byte-identical, new
checks append after them as P10-1884 onward) and the
`parcel10-core` package with pure models and effects only. The
oracle is read, not executed, for this slice. Curve field and
Edwards arithmetic reuse the parcel 3 libsignal model, X25519 and
AES-GCM come from Blood std, AES block reuse is slice 10g media
crypto, and the stanza node and proto field-presence models are
slices 10e; nothing is duplicated where a sealed model exists.

In scope, from the oracle pin:

- Device resolution (`wacore/src/usync.rs`, the pure decisions of
  `src/client/device_registry.rs`): usync device-list projection
  over the stanza node model (grouped lists with phash and
  key-index bytes, flat device JIDs, hosted bit), user lookup keys
  (LID/PN/unknown/PN-only, canonical key, signal namespaces),
  chunk resolution against explicit LID-PN mappings, device-list
  containment and identity alias, cleanup merge/union and record
  equality, signed-timestamp migration preference, successful
  positions, and group device normalization for LID/PN addressing
  modes over explicit reciprocal mappings. Registry storage,
  memoization, guards and client orchestration stay out.
- Proto decode (`wacore/src/messages.rs` plaintext decode,
  `waproto/src/whatsapp.proto` Message schema): padding removal
  with the oracle error taxonomy, protobuf wire reading (varint,
  tag, length-delimited, fixed, group skipping, unknown fields,
  recursion bound, wire-type validation), and decoding a Message
  into the slice 10e field-presence model: field names by number,
  FutureProof/DeviceSent wrappers decoded recursively, and the
  extracted scalars classification reads (protocol and secret-enc
  types, matched and reaction text, member label, protocol and
  keep keys, poll vote, view-once, gif, ptt and live flags, chat
  theme). Typed decode of every submessage stays parcel 4; this
  slice decodes what the core classification consumes.
- ADV signing (`wacore/src/adv.rs`,
  `wacore/src/mobile/primary/identity.rs`): account/device/key-index
  signature prefixes and messages, ADV protobuf encode/decode,
  `validate_adv_with_identity_key` (Valid/Invalid/NoAccountKey,
  hosted prefixes, trusted-key pinning), key-index list decode and
  verification (ordinary, hosted, typed), device filtering by key
  index, effective account type and account-type change predicates,
  building signed companion identity and signed key-index list with
  explicit signing randomness, companion proof verification, and
  primary self-identity validation under both profiles. XEdDSA
  signing and verification follow the libsignal key model.
- DH/AEAD exchange (`wacore/src/mobile/primary/pair_code.rs`,
  `exchange.rs`, `wacore/src/pair_code.rs` utilities): pair-code
  PBKDF2-HMAC-SHA256 key derivation, AES-256-CTR ephemeral wrapping
  and unwrapping, primary hello preparation (companion ephemeral
  DH with low-order rejection), bundle completion (HKDF bundle key,
  AES-256-GCM open, identity binding, ADV secret derivation), and
  the acknowledged-companion proof exchange decisions (reference
  and device binding, primary identity pinning, target selection,
  ambiguity, rejection and size-budget outcomes over explicit
  prekey-response records). IQ stanza building stays parcel 8;
  entropy, salt and IV are explicit inputs with live Random forms
  where the oracle generates them.
- Envelope encryption
  (`wacore/src/mobile/registration_wire/envelope.rs`): ephemeral
  X25519 registration envelope seal with form-limit, invalid server
  key and all-zero agreement rejection, zero-nonce AES-256-GCM
  under the raw shared secret, and URL-safe padded base64 wire
  form. HTTP transport and body attestation stay out.

Declared out: libsignal cipher operations and prekey bundle
processing, reporting tokens, plaintext padding generation,
response JSON parsing, typed history-sync decode, real HTTP
transport, mediaconn refresh, signal-cache checkout and eviction,
registry storage and client orchestration.

## 2026-12-24 Parcel 10 slice 10i closed: device resolution, proto decode, ADV signing, DH/AEAD exchange, envelope encryption

Slice 10i lands the declared scope: device resolution (usync
device-list projection, lookup keys, chunk resolution, cleanup
merging, signed-bound migration, group normalization, resolver
service effect), proto decode (padding removal, protobuf wire
reading, Message decode into the field-presence model with
classification scalars), ADV signing (prefixes and messages, ADV
protobuf models, validation, key-index verification and filtering,
signed companion identity building, companion proof and primary
self-identity validation, XEdDSA over the parcel 3 curve model),
DH/AEAD exchange (pair-code PBKDF2-HMAC-SHA256 and AES-256-CTR
wrapping, primary hello preparation and bundle completion with ADV
secret derivation, acknowledged companion proof decisions), and
envelope encryption (ephemeral X25519 registration envelope seal
with inverse open/decode helpers). The sealed contract is resealed
by running `oracle/seal.py`, `oracle/seal10b.py`,
`oracle/seal_10e.py`, `oracle/seal_10f.py`, `oracle/seal_10g.py`
and `oracle/seal_10i.py` in that order: 2244 sealed checks in total
(the 1883 checks of slices 10a to 10g unchanged and byte-identical,
then 361 from 10i as P10-1884 to P10-2244). Expected values are
computed in `oracle/seal_10i.py` independently of the candidate:
X25519 and XEdDSA from RFC 7748 and the XEdDSA specification, AES
from the slice 10g fixture implementation, GCM/HKDF/PBKDF2 from
hashlib primitives; the oracle was read, not executed. The verifier
passes: candidate `blood check` and `blood test` (50 tests) plus
2244 of 2244 sealed checks, 66 Blood files, 26376 lines, every file
under 800 lines; `tools/check_sizes.py` passes. Declared
divergences are in `contract/sealed/parcel10/coverage.md`: proto
decode lands in the field-presence model rather than full typed
decode (parcel 4), device resolution is pure decisions over
explicit mappings and records with registry storage and
orchestration host-side, chunk resolution returns chunk order where
the oracle collects a hash set, companion proof parsing takes
explicit prekey-response records, signing randomness, pair-code
salt/IV and envelope secret are explicit inputs, envelope
open/decode are inverse host helpers, pair-code unwrap length
errors map to `Authentication`, the normalized pairing code is
recomputed from the input, the ADV builder produces regular
E2EE/omitted types while hosted prefixes live in validation, and
ephemeral secrets are values the caller must not reuse. Parcel 10
stays open: libsignal cipher operations, prekey bundle processing,
reporting tokens, plaintext padding generation, response JSON
parsing, typed history-sync decode, real HTTP transport, mediaconn
refresh, signal-cache checkout and eviction, and client
orchestration are later slices.

## 2026-12-24 Parcel 10 slice 10j declared: response JSON parsing, typed history-sync decode, mediaconn refresh, signal-cache checkout and eviction

Oracle pin: whatsapp-rust `162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`,
the same pin slices 10a to 10g sealed against. Blood 0.0.22. Zero
dependencies beyond Blood std. Every source file stays under 800
lines. Slice 10j extends the parcel 10 sealed contract append-only
(the 1883 checks of slices 10a to 10g stay byte-identical, new
checks append after them as P10-1884 onward) and the
`parcel10-core` package with pure models and effects only; no
socket, timer, task, or file I/O enters here. The oracle is read,
not executed, for this slice.

In scope, from the oracle pin:

- Response JSON parsing (`mobile/registration_wire/response.rs`,
  `src/upload.rs`): a bounded JSON value parser with serde_json
  value semantics (unique top-level registration keys, nested
  duplicate keys last-wins, sorted object keys, integer number
  classification, string escapes including surrogate pairs, the
  128-deep recursion limit), the full `RegistrationResponse::parse`
  extraction into the slice 10f model (status, reason, pending,
  login, challenge blobs, wait hints, retry-after, delivery hints,
  blocked screen, unknown fields retained), upload progress
  parsing over real JSON (duplicate or mistyped fields fail the
  whole parse, unknown fields ignored), and the raw upload
  response (`url`/`direct_path` required). HTTP transport stays
  out.
- Typed history-sync decode (`history_sync.rs` stream and
  remainder, `waproto` HistorySync, Conversation, HistorySyncMsg,
  CallLogRecord, Pushname and PhoneNumberToLIDMapping shapes):
  strict typed decode of the top-level fields, conversation
  scalar/string/bytes fields, call-log records with participants,
  pushnames and LID mappings; enum values retained numerically
  with name tables; unknown fields skipped; wrong wire type,
  invalid UTF-8 and truncated framing are decode errors; singular
  fields last-wins. The stream model splits conversations from
  the remainder, skips and counts undecodable conversations, and
  refuses an early remainder with unread conversations. Nested
  message payloads (WebMessageInfo and friends) stay opaque raw
  bytes; streaming inflate windows and message-secret extraction
  stay out.
- Mediaconn refresh pure model (`src/mediaconn.rs`): connection
  expiry over explicit monotonic milliseconds (earlier of route
  and auth TTL, strict), cached route reads with the generation
  fence, invalidation fencing (sequence bump and flight retire
  only when a cache entry was present), single-flight claim/join,
  leader cache recheck, fetch sequence publication guard,
  finish/drop lease semantics with waiter outcomes, and the
  failure-class rebuild (timeout, transport gone, refused, other).
  The mediaconn IQ itself stays parcel 8; client orchestration
  and real transport stay out. A `MediaConnSource` service effect
  with a memory layer carries the fetch.
- Signal-cache checkout and eviction
  (`wacore/src/store/signal_cache.rs`): session entry states
  (present, absent, checked out with token and wire snapshot),
  checkout token allocation with wraparound, busy/missing/absent/
  present outcomes, cold-load install, peek, put/delete/clear/
  discard, restore and cancel with generation/token/had-session
  validation, the pending-restore queue and drain, and the
  eviction candidate algorithm (high watermark, dirty/deleted and
  checked-out entries pinned, negative entries first) for session,
  identity and sender-key caches, plus user-index compaction
  admission. Identity continuity journal, durability chaos and
  backend I/O stay out; a `SessionCheckoutBackend` service effect
  with a memory layer carries cold loads.

Declared out: real HTTP transport, client orchestration around
these models, libsignal cipher operations, prekey bundle
processing, reporting tokens, plaintext padding, device
resolution, proto decode beyond the history shapes above, ADV
signing and envelope encryption.

## 2026-12-24 Parcel 10 slice 10j sealed: 2187 checks

Slice 10j is sealed append-only after P10-1883: 304 new checks
(P10-1884..P10-2187), 2187 total, first 1883 byte-identical.
Verifier PASS (8/8, manifest 33 entries), blood check ok, blood
test 51 passed, check_sizes PASS. Eight new Blood files, all under
800 lines, zero dependencies, effects needs/fails for the mediaconn
source and signal checkout backend.

Delivered: pure JSON value model with serde_json semantics,
registration response parsing in oracle order, raw upload and
progress JSON parsing, typed history-sync decode with stream
split/drain/remainder, mediaconn refresh single-flight model, and
signal-cache checkout/restore/eviction model.

Divergences are recorded in the sealed coverage: raw-text JSON
numbers with integer-only conversion, a declared JSON depth bound,
opaque nested history payloads, explicit flight ids and waiter
counts, input-order entry iteration, collapsed fetch-failure detail
in the refresh runner, and explicit lock/timestamp inputs.

Remaining parcel 10 gaps: libsignal cipher operations, prekey
bundle processing, reporting tokens, plaintext padding, device
resolution, ADV signing, DH/AEAD exchange, envelope encryption,
real HTTP transport, and client orchestration.

## 2026-12-24 Parcel 10 slices 10h, 10i and 10j integrated

Slices 10h (libsignal cipher operations, prekey bundle processing,
reporting tokens, plaintext padding), 10i (device resolution, proto
decode, ADV signing, DH/AEAD exchange, envelope encryption) and 10j
(response JSON parsing, typed history-sync decode, mediaconn
refresh, signal-cache checkout and eviction) were developed in
parallel on the slices 10e-10g integrated base and are integrated
here. The sealed contract is resealed by running
`oracle/seal.py`, `oracle/seal10b.py`, `oracle/seal_10e.py`,
`oracle/seal_10f.py`, `oracle/seal_10g.py`, `oracle/seal_10h.py`,
`oracle/seal_10i.py` and `oracle/seal_10j.py` in that order: 2911
sealed checks in total (1883 from slices 10a to 10g, unchanged and
byte-identical, then 363 from 10h as P10-1884 to P10-2246, 361 from
10i as P10-2247 to P10-2607, and 304 from 10j as P10-2608 to
P10-2911). Duplicate definitions from slices 10h and 10i are merged
into one each: `AdvValidation` lives in `adv_identity.blood` (the
prekey fetch parse now takes the real validator outcome type),
`PaddingError`, `unpadded_message_len` and `unpad_message` live in
`plaintext_padding.blood`, and `PlaintextDecodeError` keeps the
`Wire` variant with a typed `Decode(ProtoDecodeError)` payload. The
verifier passes: candidate `blood check` and `blood test` (67
tests) plus 2911 of 2911 sealed checks, 81 Blood files, 32486
lines, every file under 800 lines; `tools/check_sizes.py` passes.
Sealed checks across parcels 0 to 10 total 8713. Parcel 10 stays
open: real HTTP transport and client orchestration around these
engines are later slices, with registry storage, the identity
continuity journal and backend I/O host-side as declared in
`contract/sealed/parcel10/coverage.md`.

## 2026-12-24 Parcel 10 slice 10k declared: real HTTP transport

Oracle pin: whatsapp-rust `162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`.
Blood 0.0.22. Every source file stays under 800 lines. Slice 10k
extends the parcel 10 sealed contract append-only after P10-2911
and gives the existing `HttpClient` effect a real transport,
following the oracle contract in `wacore/src/net.rs` and its
bundled adapter in `http_clients/ureq-client/src/lib.rs`: GET and
POST only for `execute`, POST only for `execute_upload` with an
explicit `Content-Length` (never chunked), redirects never
followed (`max_redirects(0)`; the 3xx response is returned),
non-2xx statuses returned as responses rather than errors, a
2 GiB default success-body cap, non-2xx bodies truncated at
64 KiB best-effort so the status survives a failed or over-cap
error body, a 10 s connection-establishment budget including
TLS divided across resolved addresses, no global or read timeout
by default, and timeout failures mapped to `HttpError.Timeout`
with everything else in `HttpError.Adapter`.

Transport choice, with evidence: `pkg/http` is the official HTTP
package but carries 187 files and about 138k lines plus
`Clock, Fs, Net, Process, Random, Scheduler` caps for a client
and server surface this parcel does not need, so it is rejected.
The wire layer is written here over Blood std (`std.sys.Net`,
`std.sys.Dns`, `std.sys.Poll`, `std.sys.Clock`): URL parsing,
request encoding, response head parsing, and content-length,
chunked and close-delimited body framing as pure models, plus a
live `HttpClient` layer driving them over non-blocking sockets
with poll deadlines. TLS comes from the official `pkg/tls.io`
(and its `pkg/tls` dependency, about 32k lines, caps `Fs, Net`),
pinned by `parcels/parcel10-core/package.lock` at the Blood
0.0.22 tag commit. A cold package cache needs `blood pkg fetch`
before `blood check`, so CI and the verifier fetch first when a
`package.lock` is present; that is a network fetch from the same
GitHub release source CI already downloads the compiler from.
Vendoring the TLS packages is rejected: it would copy about 32k
lines into the tree against the size guard and freeze an
early, unaudited TLS implementation without its provenance
receipts. Blood TLS is early pre-alpha and unaudited; that risk
is declared, and certificate verification uses the system trust
store with no skip-verify option.

Declared out: connection pooling and reuse (one connection per
request, `connection: close`), streaming download bodies (the
effect model has no streaming operation; upload streaming is
real), gzip or other content decoding (the oracle adapter builds
ureq without it), proxies, HTTP/2, client orchestration, and
registry storage. Loopback tests cover the live plain-HTTP path;
live HTTPS against a public endpoint is not part of CI.

## 2026-12-24 Parcel 10 slice 10k sealed: 2985 checks

Slice 10k is sealed append-only after P10-2911: 74 new checks
(P10-2912..P10-2985), 2985 total, first 2911 unchanged. The
reseal order is `oracle/seal.py`, `oracle/seal10b.py`,
`oracle/seal_10e.py`, `oracle/seal_10f.py`, `oracle/seal_10g.py`,
`oracle/seal_10h.py`, `oracle/seal_10i.py`, `oracle/seal_10j.py`
and `oracle/seal_10k.py`; expected values are computed in
`oracle/seal_10k.py` from the oracle contract and HTTP/1.1
framing, independently of the candidate. Verifier PASS (9/9,
manifest 42 entries, including the package fetch stage), blood
check ok, blood test 72 passed (including live loopback HTTP,
upload and HTTPS against a test CA), `tools/check_sizes.py`
PASS, 84 Blood files, every new file under 800 lines.

Delivered: `http_wire.blood` (URL parsing, request encoding,
response head parsing, content-length/chunked/close framing,
pure exchange state machine with interim 1xx skipping, body caps
and best-effort non-2xx truncation) and `http_live.blood` (the
`HttpClient.Live` layer over non-blocking std sockets with poll
deadlines, DNS with the connect budget divided across addresses,
HTTPS through the official `pkg/tls.io` pinned in
`package.lock`, system trust store or configured DER roots,
ALPN `http/1.1`). CI and the verifier run `blood pkg fetch`
before check when a `package.lock` is present.

Divergences are recorded in the sealed coverage: no connection
pooling, no streaming download body, transport-owned reserved
headers, stricter URL gate with userinfo refused, head caps,
whole-body upload with declared-length checking, trust roots
loaded per HTTPS request, and Blood TLS early and unaudited.
Live HTTPS against a public endpoint was not verified here (the
local egress requires a proxy, which stays out); the HTTPS path
is proven against a loopback TLS server with a test CA. Parcel
10 stays open: client orchestration around these engines is the
remaining slice, with registry storage, the identity continuity
journal and backend I/O host-side as declared in
`contract/sealed/parcel10/coverage.md`.

## 2026-12-24 Parcel 10 slice 10l declared: client orchestration core
Slice 10l ports the pure client-orchestration core of oracle
`src/client/lifecycle.rs`, `builder.rs`, `session_state.rs`,
`subsystem.rs`, `connection_scope.rs`, `notification_scope.rs`,
`interceptor.rs` and `adapters.rs` at pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, on the integrated
2911-check base. The contract is sealed append-only after P10-2911
by an independent `oracle/seal_10l.py`.
In scope as pure models plus service effects with memory layers,
reusing the sealed lifecycle, session-engine and sync-engine
models: the client state machine (connect checkpoints, pairing and
login publication, offline/online reachability, pause/resume,
reconnect and immediate reconnect, recycle, shutdown, logout gate,
run-loop step decisions), builder defaults, setters and validation
order, subsystem claims and dispatch order, connection and
notification scopes, the interceptor registry and claim/ack
classification, and the signal-maintenance adapter decisions
(quiescence generations, batch-safe flush routing, pre-wire gate,
per-session and per-group lock registries).
Declared out: `node_io`, `app_state`, `device_registry`, `lid_pn`,
`voip` and `messaging` (later slices), real sockets, tasks, timers
and storage I/O (host-side), plugin and extension-lifecycle
installation, and durability-probe execution (only its admission
decision is modeled). Host identity values (runtime, transport,
socket, hook and handler objects) are explicit presence flags and
ids; generation, shutdown and clock readings are explicit inputs
where the oracle reads atomics and clocks.
## 2026-12-24 Parcel 10 slice 10l sealed: 3332 checks
Slice 10l is sealed append-only after P10-2911: 421 new checks
(P10-2912..P10-3332), 3332 total, first 2911 unchanged. Verifier
PASS (8/8, manifest 42 entries), blood check ok, blood test 75
passed, check_sizes PASS. Five new Blood files plus tests, all
under 800 lines, zero dependencies, service effects with memory
layers for transport dialing and signal-cache flushing.
Delivered: client orchestration state machine over the sealed
lifecycle engine (connect checkpoints, login publication,
reachability, pause/resume, reconnect and backoff, shutdown,
logout gate, run-loop decisions, cleanup ownership, major-sync
queue), builder defaults/setters/validation order, subsystem
claims and dispatch, connection and notification scopes,
interceptor registry with claim/ack classification, and
signal-maintenance adapter decisions.
Divergences are recorded in the sealed coverage: host objects as
presence flags and ids, explicit generation/shutdown/clock
inputs, millisecond durations, detail-string error payloads,
scripted interceptor decisions, and ordered step plans for
assembly and teardown. Declared out: `node_io`, `app_state`,
`device_registry`, `lid_pn`, `voip`, `messaging`, real
sockets/tasks/timers, plugin and extension-lifecycle
installation, and durability-probe execution.

## 2026-12-24 Parcel 10 slice 10m declared: registry storage, identity continuity journal, backend I/O
Slice 10m closes the host-side gaps declared by slices 10i and
10j, on the integrated 10h/10i/10j base (main `485deb2`, 2911
sealed checks; new checks append after them as P10-2912 onward)
and the `parcel10-core` package with pure models and effects
only; no socket, timer, task, or file I/O enters here. The
oracle is read, not executed, for this slice. Real SQLite does
not fit the pure-model contract and stays out: the backend is a
model plus a store service effect with a memory layer, the same
shape as the existing store effects. No new dependency; std
only.
- Device registry storage (`src/client/device_registry.rs`,
  `src/client/device_topology.rs`, `src/client/member_index.rs`):
  the topology change log (generation, bounded fingerprint log,
  floor eviction, data and forget entries, global poison,
  `unchanged_for`, `touched_since`, `touch_count_since`), the
  member index (sorted deduplicated fingerprints, intersection,
  the large-change filter), registry cache write decisions
  (insert, batch insert, invalidate, evict, promote, publish
  outcomes with topology recorded only after confirmation), the
  group and DM memo validity decisions (bypass, hit, restamp,
  miss reasons, complete-only store admission, restamp fetch-max
  and member-set construction rules), durable row reads (single
  checked and unchecked, include-empty, batch filtering, cache
  promotion), durable row selection over aliases, the backend
  error classification for logs, and a `RegistryStore` service
  effect with a memory layer carrying the durable reads and
  writes. Client orchestration around these models stays out.
- Identity continuity journal (`wacore/src/store/signal_cache.rs`
  `IdentityContinuity`): append through the changing and
  changing-primary guards, snapshot and primary snapshot,
  unchanged and unchanged-primary replay over the journal,
  compaction at the capacity bound with floor and primary-floor
  metadata, the unscoped reset, guard drop, checked primary
  change, unavailable continuity, and the bootstrap epoch check.
  Fingerprints are explicit inputs; the process-local hash seed
  stays host-side.
- Backend I/O models (`wacore/src/store/traits.rs` batch
  defaults, the signal-cache flush order, and
  `signal_cache_durability_chaos.rs` outcomes): load, save and
  delete batch semantics over an explicit backend state (only
  present rows returned, request order, per-item failure stops
  the default loop with earlier writes kept, transactional
  all-or-nothing as the override model, typed device-list batch
  count validation before any write, account-type preserve,
  store and clear beside the row, delete clearing the type),
  durability and flush ordering decisions (phase order, gate
  release only after a successful pre-wire flush, crash reload
  keeping durable rows only), chaos outcomes as models (action
  classification, failure selection for a pending gate, pending
  flush failure choice), and a `BackendIo` service effect with a
  memory layer carrying batch operations with scripted failure
  points.
Declared out: real SQLite and every other real backend, client
orchestration (slice 10l), real HTTP transport (slice 10k),
sockets, timers and tasks.
## 2026-12-24 Parcel 10 slice 10m sealed: 3191 checks
Slice 10m is sealed append-only after P10-2911: 280 new checks
(P10-2912..P10-3191), 3191 total, first 2911 byte-identical.
Five new Blood files (`registry_topology.blood`,
`registry_storage.blood`, `identity_journal.blood`,
`backend_io.blood`, `backend_chaos.blood`), all under 800
lines, zero dependencies, effects needs/fails for the registry
store and backend I/O services. Candidate `blood test` passes
75 tests; the 280 slice checks pass against the sealed
fixtures computed by `oracle/seal_10m.py` independently of the
candidate.
Delivered: topology change log and member index with memo
validity, registry cache write decisions and durable row
reads, the identity continuity journal with compaction and
replay, backend load/save/delete batch semantics with typed
device-list batches and account types, flush ordering and
durability-chaos outcomes as models.
Divergences are recorded in the sealed coverage: explicit
fingerprints instead of the process-local hash seed, explicit
capacity fields defaulting to the oracle constants, live-entry
journal heap bytes, scanning member probes, explicit batch
failure points and cache confirmations, and chaos as decision
models rather than a running harness.
Remaining parcel 10 gaps: real HTTP transport (slice 10k),
client orchestration (slice 10l), and real SQLite or any other
real backend host-side.

## 2026-12-24 Parcel 10 slices 10k, 10l and 10m integrated

Slices 10k (real HTTP transport over std sockets with official
pkg/tls), 10l (client orchestration core) and 10m (registry
storage, identity continuity journal, backend I/O models) were
developed in parallel on the 10h-10j integrated base and are
integrated here in that order. Sealed checks renumber append-only:
2911 from slices 10a to 10j unchanged, then 74 from 10k, 421 from
10l and 280 from 10m, 3686 in total. Parcel 10 stays open:
node_io, app_state, lid_pn, messaging and extension lifecycle
orchestration, SQLite-backed storage, HTTP pooling and streaming
download are later slices; VoIP is the next parcel.

## 2026-12-24 Parcel 11 slice 11a: VoIP pure media core

Parcel 11 opens with slice 11a, the pure media core of
`wacore/src/voip/{demux,fec,fec_receive,e2e_srtp,audio,group_audio,codec_probe}.rs`
at the same oracle pin, plus named support models those files
depend on (Opus packet shape, audio format table, WARP MI tag,
RTP/RTCP classification helpers, `VideoFecConfig`). New parcel
`parcels/parcel11-voip` (`parcel11_voip`) and sealed contract
`contract/sealed/parcel11`, discovered automatically by
`tools/ci_parcels.py`. State is explicit values with transitions
returning the next state; the FEC mask is two u64 words (no u128
in Blood); PCM samples are i64 in i16 range with saturating mix;
SHA-1/HMAC-SHA1 and the AES-128 block are local (std has AES-GCM
and SHA-256 only), HKDF is `std.crypto`. Declared out:
DTLS/SCTP/ICE, sockets, Opus/MLow encode and decode, driver/engine
orchestration (slice 11b), and the client VoIP facade (slice 11c).
Slice 11a seals 445 checks; candidate `blood test` passes 11
tests. Remaining parcel 11 work: driver/engine orchestration
(11b) and the client VoIP facade (11c), plus the declared-out
transports and codecs.

## 2026-12-24 Parcel 11 slice 11b declared: VoIP engine, driver and state pure core
Slice 11b opens parcel 11 (`parcels/parcel11-voip/`, sealed contract
`contract/sealed/parcel11/`) on the integrated parcel 10 base
(3686 sealed checks), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not executed.
Blood 0.0.22, zero dependencies, std only. Pure models and service
effects with memory layers only; no socket, timer, task, or file
I/O enters here.
- Session and lifecycle (`src/voip/{state,session}.rs` re-exports
  over `wacore/src/voip_control/signaling.rs` and
  `wacore/src/types/call.rs`): call direction and phase with the
  validated forward-only transition table (skips allowed, `Ended`
  sink, `Idle` leaves only to outgoing `Calling` or `Ended`),
  session constructors and retained fields, ring devices and the
  set-once answering device, the call-action wire taxonomy,
  reject and terminate reason classification, video-state wire
  values and predicates, and the stale-offer ring decision
  (queued 30 s or more, or already ended, never rings; missed
  versus ended-elsewhere outcomes). The oracle has no ring timer:
  an unanswered ringing offer terminated by the peer is the
  missed-call decision, and a duplicate terminate is ended.
- Events (`src/voip/events.rs` over
  `wacore/src/voip_control/events.rs`): the call-event taxonomy,
  heap-byte accounting over explicit payload sizes, the bounded
  single-reader queue (try-send, force-send preserving a keyframe
  request, per-event byte budget, empty versus closed, drain
  after close), close reasons, and the media-connected and
  keyframe-request retry decisions.
- Registry (`src/voip/registry.rs` over
  `wacore/src/voip_control/registry.rs`): generations from one
  counter starting at 0, insert and supersession, ringing-offer
  admission bounds (256 calls, 64 KiB of call ids) with tokens,
  terminal-pending settle, accept and reject of the exact ringing
  generation, dismiss and terminate targets, media-connected
  commit, phase and snapshot reads, removal and abort-all close
  reasons, and the subsystem state collections and cleanup
  decision from `src/voip/state.rs`. Group roster, epoch, video
  negotiation and pending-control internals stay with their
  slices; group and call-link identity flags are retained.
- Engine (`wacore/src/voip/engine.rs`): timing constants,
  sequential transaction ids, auth-token selection, setup and
  engine error taxonomies with validation order, relay setup
  defaults, input and output taxonomies, and the sans-IO control
  core: start, allocate pending and deadline, keepalive, RTCP
  and playout ticks, poll timeout and output, terminal allocate
  timeout, peer-answer and rekey readiness for the one
  media-connected event, relay reconnect, peer keyframe
  throttling, video-plane gating and keyframe announcement, and
  playout bounds, ceiling and drain decisions over sample counts.
- Driver (`wacore/src/voip/driver.rs`, `src/voip/driver.rs`):
  send-batch kinds, the bounded send queue with shed victim
  order, keyframe gate, purge and congestion decisions, packet
  pop priority, the video pacer, event publication forcing,
  fatal group-update classification, and in-flight cancel
  decisions. The async loop itself stays host-side.
- Effects: transaction-id source and media backend as service
  effects with memory layers recording reserve, publish and
  close; host objects become presence flags, ids and explicit
  monotonic millisecond inputs.
Declared out: media crypto and FEC (slice 11a), transport
DTLS/SCTP/ICE, the facade client (slice 11c), group media and
roster internals, codecs, and real sockets, timers and tasks.
## 2026-12-24 Parcel 11 slice 11b sealed: 544 checks
Slice 11b is sealed as the first slice of parcel 11: 544
checks (P11-0001..P11-0544) computed by
`contract/sealed/parcel11/oracle/seal_11b.py` independently of
the candidate. Verifier PASS (8/8, manifest 11 entries),
blood check ok, blood test 8 passed, check_sizes PASS. Ten
new Blood files plus tests, all under 800 lines, zero
dependencies, service effects with memory layers for
transaction ids and the media backend seam.
Delivered: phase transition table and session model, call
action and video-state taxonomies, stale-offer and terminate
ring decisions, event taxonomy with bounded queue and
force-send preservation, registry generations and ringing
admission with accept/reject/dismiss/terminate targets,
subsystem state and transport precedence, engine setup and
control state machines with allocate/keepalive/readiness and
peer-keyframe throttle, playout decisions, and driver
send-queue shedding, pop priority and video pacer.
Divergences are recorded in the sealed coverage: host objects
as presence flags and ids, explicit millisecond and payload
size inputs, sample-count playout, explicit packet
classification, and close records for entry-drop effects.
Declared out: media crypto and FEC (11a), transport
DTLS/SCTP/ICE, facade client (11c), group roster and epoch
internals, codecs, sockets, timers and tasks.

## 2026-12-24 Parcel 11 slices 11a and 11b integrated

VoIP media core (11a, 445 checks) and engine/driver/state pure
core (11b, 544 checks) integrated: 989 sealed checks, renumbered
P11-0001 onward with 11a first. Remaining VoIP: client facade,
group control, transport (DTLS/SCTP/ICE), codecs and real sockets.

## 2026-12-24 Parcel 10 slice 10n declared: node I/O, app-state client, LID-PN client, messaging, extension lifecycle, HTTP pool/streaming, real SQLite

Slice 10n closes the orchestration residues declared out by
slices 10l and 10m, on the integrated base `a6d8042` (3686
sealed parcel 10 checks; new checks append after P10-3686).
The oracle pin is read, not executed. Pure decision models
with service effects and memory layers carry the client
orchestration, the same shape as slice 10l: host objects
(sockets, tasks, timers, handlers) become presence flags,
ids and explicit millisecond inputs, and assembly/teardown
stay ordered step plans the host executes. Two pieces are
real instead of modeled: HTTP pooling/streaming download
decisions over the slice 10k transport, and a real SQLite
backend layer over the official Blood `pkg/bsqlite`
package (single official dependency, no third-party
transitives, pinned in `package.lock` beside `pkg/tls.io`).

In scope, from the oracle pin:

- Node I/O (`src/client/node_io.rs`): stanza tag vocabulary,
  connection-critical and ping classification, message-handler
  reach, inline-processing decision, transport-ack gate,
  unrecognized-stanza nack gate, interceptor-claim ack
  settlement, dispatch route table, decrypt outcome and the
  consecutive-failure desync threshold, frame routing,
  permit pools (live 64, drain, suspension verdict), idle
  buffer gap, ack burst cap, outbound-teardown gate,
  read-loop exit/error taxonomy with disconnect-reason
  mapping, group-repair window, critical-collection sync
  plan constants, and server-time offset update.
- App-state client (`src/client/app_state.rs`): collection
  set algebra over reservation ranks, sync failure taxonomy
  with stale-connection and refused-retryable projections,
  global IQ refusal classification (fatal codes, backoff
  floor capped at one hour), key-request dedup/timeout/
  partial-retry schedule and peer finalization, patch-send
  attempt bound and reservation wait, sync-still-owed,
  authoritative snapshot discard, unserved snapshot marking,
  dispatch outcome, and log redaction (fingerprint, JID
  masking, index-part cap).
- LID-PN client (`src/client/lid_pn.rs`): learning-source
  write policy and stale-source timestamp rule, record and
  batch-record outcomes with migration work, warm-up pending
  classification, migration sweep completion, identity
  migration step, namespace swap and pair currency,
  encryption/DM-wire/recipient resolution decisions, and a
  mapping-store service effect with a memory layer.
- Messaging (`src/client/messaging.rs`): raw payload gate,
  scoped-send admission, burst planning with enqueue-failure
  alignment, inline burst cap, ack/phash/status-SKDM waiter
  registration decisions, protocol receipt node plan,
  chatstate dispatch projection and mailbox bound, receipts
  active tri-state with forced preservation, edit routing
  validation and secret-edit classification, unified-session
  send decision, and a stanza-send service effect with a
  memory layer.
- Extension lifecycle (`src/client/extension_lifecycle.rs`):
  connection scope state machine (open/ready/cancelled/
  closed with cancellation notification rules), construction
  states, callback queue pressure policy (ready callbacks
  shed under overflow, closures lossless), queue shutdown
  compaction and drain scheduling, callback timeout, and a
  client-lifecycle service effect with a memory layer.
- HTTP pooling and streaming download
  (`http_clients/ureq-client`, `wacore/src/net.rs`): pool
  bounds (3 idle total, 2 per host, 15 s idle age, 16 KiB
  buffers), dispatchable latch and resource report, pool
  admission/eviction/expiry decisions, streaming download
  reader state with the shared body cap, and
  `supports_streaming` for the live layer.
- Real SQLite (`storages/sqlite-storage`): a
  `BackendIo.Sqlite` layer over `pkg/bsqlite` carrying the
  slice 10m batch semantics transactionally on oracle-shaped
  tables (identities, sessions, sender_keys,
  group_metadata), with the oracle connection defaults
  (busy timeout 30 s, synchronous NORMAL, 512 KiB cache,
  foreign keys on) as explicit configuration. The full
  multi-table store, migrations and reader pool stay out.

Declared out: real sockets/tasks/timers for client
orchestration, handler bodies (message, notification, iq,
presence), device-registry guarded-write phases already
modeled in 10m, VoIP (parcel 11), the full SQLite store
surface beyond the backend batch tables, proxies and
HTTP/2.

- Parcel 10 slice 10n sealed: 4422 checks (736 appended
  after P10-3686; P10-3687 through P10-4422, prefix
  byte-identical), verifier PASS (9/9; manifest 53 files,
  candidate 104 .blood files, blood test 96 passed),
  size guard PASS. The first verifier run failed four
  checks (newsletter status dispatch fell back without a
  fallback handler; one collection-algebra expectation);
  both fixed and re-sealed before the passing run. Real
  SQLite runs through official pkg/bsqlite pinned in
  package.lock; socket reuse, handler bodies, the full
  SQLite store and live orchestration remain host-side.
## 2026-12-24 Parcel 11 slice 11c declared: client VoIP facade and group control

Slice 11c extends the parcel 11 sealed contract append-only after
P11-0989 (989 checks from slices 11a and 11b stay byte-identical)
and the `parcel11-voip` package with pure models and service
effects; no socket, timer, task, or file I/O enters here. The
oracle is read, not executed, for this slice. Blood 0.0.22, zero
dependencies, std only, every file under 800 lines.

In scope, from the oracle pin:

- Facade builders (`src/voip/facade.rs`, `src/client/voip.rs`):
  the `CallError` taxonomy and messages, audio endpoint kinds and
  their config/signaling rate, the five builders (accept,
  outgoing, outgoing group, group-bound, call-link) as explicit
  builder state with replace semantics and missing-audio refusal,
  start preflight validation order for direct accept, group
  accept, outgoing group roster bounds, and call-link media
  matching, negotiated audio plan and peer codec selection,
  offer/preaccept/accept capability blobs and answer signaling
  plan, hosted/pkmsg device filtering, group offer/link media
  and identity guards, and the epoch fan-out claim decision.
- Call handle controls: `CallTermination` classification, mute
  and reaction guards, group invite/ring capacity and target
  decisions, video orientation bounds, video upgrade timeout and
  channel caps, and reject/terminate/timeout guard decisions
  (`src/voip/direct_control.rs`).
- Group roster and epoch (`wacore/src/voip_control/group.rs`,
  `control.rs`): `GroupCallState` snapshot admission (strict and
  initial-offer-ack), transaction ordering, relay carry and
  independent relay transaction, PID inheritance and same-
  transaction completion, roster validation, waiting-room
  application, raised-hand and screen-share retention across
  rosters, owed/deferred/claimed rekey, group control kinds and
  normalization, raw epoch redaction, and the group-control
  mailbox force-send preserving the newest epoch.
- Video negotiation (`wacore/src/voip_control/registry.rs`):
  self/peer video states with request epochs, peer transition
  table, begin/re-request/rollback/complete/end/abort/resume/
  stop/reset local transitions, orientation retention and
  capability retention with the peer codec gate.
- Pending control: the pre-offer initial group control buffer
  (admission, dedupe, byte and count bounds with matching-only
  eviction, TTL expiry with enc-rekey discards, take and restore
  in wire order) over explicit millisecond inputs.
- Group control (`src/voip/group_control.rs`): waiting-room
  admin guard, approval/admit/deny/hand/screen-share guard
  order and replaced-generation outcomes, heartbeat failure
  counting, and the call-service request ACK race decision, with
  a call-host service effect and memory layer. Host, socket and
  timer stay effects or explicit inputs.

Declared out: transport DTLS/SCTP/ICE and relay sockets, codecs,
Signal encrypt/decrypt of call keys and epochs (host effect),
stanza node building and parsing (parcel 8), media engine and
driver internals (slices 11a and 11b), call ingress dispatch,
and real timers, tasks and sockets.

## 2026-12-24 Parcel 11 slice 11c sealed: 511 new checks, 1500 total

Slice 11c is sealed append-only after P11-0989: 511 new checks
(P11-0990..P11-1500), 1500 total, the first 989 checks
byte-identical. Seven new Blood files (`facade.blood`,
`facade_handle.blood`, `group_roster.blood`,
`group_state.blood`, `video_negotiation.blood`,
`pending_control.blood`, `group_control.blood`) plus tests, all
under 800 lines, zero dependencies, a `CallHost` service effect
with memory layer. Candidate `blood test` passes 27 tests; the
511 slice checks pass against fixtures computed by
`oracle/seal_11c.py` independently of the candidate.
Delivered: facade builders/start/accept/reject/end/video/link
decisions, negotiated audio and capability, group
roster/epoch/video negotiation/pending-control, waiting-room
and screen-share control, heartbeat and ACK race.
Declared gaps stay: transport DTLS/SCTP/ICE and relay sockets,
codecs, Signal encrypt/decrypt of call keys and epochs (host
effect), stanza building/parsing (parcel 8), call ingress
dispatch, SSRC collision derivation in roster validation, and
real timers, tasks and sockets. Remaining parcel 11 work:
transport and codecs, plus live call proof.

## 2026-12-24 Parcel 11 slice 11d declared: VoIP transport DTLS/SCTP/ICE

Slice 11d opens on the integrated 11a+11b+11c base (1500 sealed
checks, append-only after P11-1500), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not executed.
Blood 0.0.22, zero dependencies, std only; no pkg is vendored
for this parcel and none is added (`pkg/tls` is TLS 1.3 over
TCP, not DTLS, so it cannot carry this stack).

Oracle truth, which bounds the honest scope: the oracle has
no ICE agent and no DTLS or SCTP implementation of its own.
Native media dials one relay endpoint over UDP (advertised
port raced against web-client port 3480), handshakes DTLS as
client and SCTP inside it through the external `rtc-dtls`,
`rtc-sctp` and `rtc-datachannel` 0.21.1 crates, and opens the
pre-negotiated id=0 DataChannel. ICE exists only as
credentials for a browser synthetic SDP (`ice_ufrag` from the
auth token, else the relay token; `ice_pwd` the relay key).
What the oracle itself owns, and this slice ports, is:

- STUN wire (`wacore/src/voip/stun.rs`, unported until now):
  RFC 5389 header and TLV attributes, MESSAGE-INTEGRITY
  (HMAC-SHA1, reusing slice 11a) and FINGERPRINT (CRC-32),
  allocate builders (WASM, WASM group, Android), subscription
  and stream-descriptor protobuf attrs, XOR relay endpoint,
  WhatsApp ping, completeness and binding/allocate/pong
  predicates, attribute walk and error-code parse.
- Transport seam (`wacore/src/voip_control/transport.rs`):
  error kinds, disconnect reasons, events, endpoint params
  with redacted credentials, reconnect-unsupported rule.
- Native stack decisions (`src/voip/transport/native.rs`):
  constants (label, SCTP port 5000, stream 0, caps, timeouts,
  grace and cutoff), DTLS/SCTP config shape (client role,
  self-signed P-256 `wa-voip`, skip verify, SNI `localhost`,
  max message 65536), media channel reliability mapping,
  RelayStack sans-IO transitions over abstract DTLS/SCTP
  events, driver deliver/backpressure and tally decisions,
  dial candidates, port-choice race decisions and messages,
  and the native error taxonomy with oracle messages.

Support models, named as such because the oracle delegates
them to crates or to a browser, follow the wire standards
the oracle's configuration selects: ICE candidate, pair and
checklist models with RFC 8445 priorities, role conflict and
nomination, STUN binding with ICE attributes and short-term
credential integrity, XOR-MAPPED-ADDRESS, consent-freshness
timing; DTLS 1.2 record, alert and handshake-message wire,
flight retransmission timing, TLS PRF key schedule (master
secret, key block, Finished verify data) and AES-128-GCM
record protection through `std.crypto` AEAD; SCTP common
header with CRC-32c, chunk wire for the association the
oracle opens (INIT, INIT-ACK, COOKIE, DATA, SACK, HEARTBEAT,
ABORT, SHUTDOWN family, ERROR, FORWARD-TSN), association and
stream state models, TSN serial arithmetic, fragmentation
and reassembly under the 65536 cap. Sockets are a service
effect with a memory layer and a live UDP layer over
`std.sys.Net`, proven on loopback in candidate tests.

Declared gaps, precise: no real DTLS handshake runs here
(no ECDHE key exchange, certificate generation or parsing,
or Finished exchange against a peer; the key schedule and
record layer are models over explicit secrets), no SCTP
congestion control, retransmission timer estimation or
multihoming, no ICE gathering, TURN allocation or
connectivity checks against a peer, and no live relay or
real-account proof. ChaCha20-Poly1305 and CBC record suites
are named in the suite table only; AES-128-GCM is the one
record protection implemented, from std AEAD.

## 2026-12-24 Parcel 11 slice 11d sealed: 429 new checks, 1929 total

Slice 11d seals append-only after P11-1500: 429 new checks
(P11-1501..P11-1929), first 1500 byte-identical. Verifier
PASS (8/8, manifest 23 entries), candidate `blood test`
26 passed, check_sizes PASS, zero dependencies. Seven new
Blood files plus tests, all under 800 lines.
Delivered: STUN wire and allocate builders with MI and
fingerprint verification, ICE candidate/pair/checklist and
binding models with oracle credential derivation, DTLS
record/alert/handshake wire with PRF key schedule and
AES-128-GCM record protection from std AEAD, SCTP chunk/
association/stream models with CRC-32c, transport seam and
native stack/driver decisions with the dial race, and a
datagram service effect with memory and live UDP layers.
Divergences and gaps are recorded in the sealed coverage:
support models where the oracle delegates to `rtc-*` crates
or a browser, no real DTLS handshake, SCTP congestion
control or ICE gathering, loopback UDP blocked by this
workbox sandbox (EPERM, also for Python) and exchanged
where the host permits binding. Remaining parcel 11 work:
client facade (11c), group control, codecs, live relay
proof.

## 2026-12-24 Parcel 11 slice 11e declared: Opus/MLow codec core

Slice 11e appends to parcel 11 after the integrated 11a+11b+11c+11d seal
(1929 checks, P11-0001..P11-1929), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not executed.
Blood 0.0.22, zero dependencies, std only, every file under 800
lines. What the oracle actually uses: standard Opus is foreign
(libopus behind `ForeignAudioCodec`, configured in
`src/voip/audio.rs`); MLow is its own pure-Rust split-band CELP
codec (`wacore/src/voip/mlow/`, 24,288 lines including tests and
generated tables). Slice 11a already sealed the Opus packet
shape, the MLOW escape packetize/depacketize, audio formats and
the codec probe; none of that is duplicated here.

In scope, as a pure verifiable core with vectors computed
independently of the candidate:
- MLow TOC (`mlow/toc.rs`): the smpl TOC byte the 11a escape
  marker only tested the top bits of, including the CELT-escape
  duration reading, SID/VAD/FEC/active/low-rate/stereo fields.
- MLow framing (`mlow/red.rs`, `mlow/multiframe.rs`): SplitRed
  depacketization and the multiframe envelope split, with their
  typed errors, in decoder routing order (RED by payload type,
  envelope before TOC).
- Range coder (`mlow/rangecoder.rs`): the complete Opus/CELT
  `ec_enc`/`ec_dec` entropy coder MLow reuses verbatim, encoder
  and decoder as explicit state values, every primitive the
  oracle carries (CDF, icdf, raw symbol, 64-fine, bit_logp,
  uint, back-bits), bit-exact against independently computed
  vectors. This is the entropy layer both MLow directions and
  SILK/CELT framing stand on.
- Decoder/encoder state shell (`mlow/decoder.rs`,
  `mlow/encode.rs`): operating-point guard (16 kHz, 20-120 ms
  internal geometry), SID/DTX silence sizing, concealment
  (PLC) sample counts, endpoint validity, frame report
  accounting, redundancy selection, declared-sample tracking,
  reset semantics, encoder frame-length validation and error
  taxonomy, VAD/hangover TOC selection (0x50/0x12/0x10), PCM
  sanitize and i16 normalization decisions.
- Foreign Opus configuration (`src/voip/audio.rs`): the exact
  libopus setup the oracle requests (16 kHz mono, Voip versus
  LowDelay application, wideband cap for the escape, 24 kbit/s,
  complexity 5, DTX on, 960-sample frames, 1275-byte packets,
  1920-sample decode ceiling), frame-size validation, silence
  concealment, decoder-only encode refusal, and error mapping
  onto `ForeignCodecError`, as a service effect with a memory
  layer. libopus itself stays platform-supplied, as in the
  oracle; no Opus encode/decode is claimed.

Declared out, honestly: the MLow analysis/synthesis body
(LPC/LSF, pitch, CELP excitation, perceptual model, VAD
internals, harmonic postfilter, generated tables) and with it
bit-exact MLow encode/decode of real frames. That remainder is
the bulk of the 24,288 oracle lines; the sealed coverage names
it file by file with line counts. This slice is a real codec
core, not a complete codec, and does not close parcel 11.

## 2026-12-24 Parcel 11 slice 11e sealed: 403 checks appended

Slice 11e is sealed append-only after P11-1929: 403 checks
(P11-1930..P11-2332, parcel total 2332), computed by
`contract/sealed/parcel11/oracle/seal_11e.py` from
`models_11e.py` independently of the candidate; the first 1929
check entries are byte-identical to the integrated seal.
Delivered: MLow TOC for all 256 bytes, frame routing and
operating-point decisions, SplitRed and multiframe framing,
the complete range coder bit-exact on mixed scripts, decoder
state/concealment/report transcript, VAD hangover and encoder
TOC selection, and the foreign-Opus configuration seam as a
service effect with a memory layer. Seven new Blood files,
all under 800 lines, zero dependencies.
Declared out, not a complete codec: the MLow
analysis/synthesis body (bit-exact encode/decode of real
frames) and libopus, which is platform-supplied in the oracle
too. The sealed coverage names the remaining oracle lines by
file (MLow tree 24,288 lines including tests and generated
tables; the uncovered body is the bulk of it).

## 2026-12-25 Parcel 11 slice 11f declared: MLow LPC/LSF fixed-point, gains arithmetic, params

Slice 11f appends to parcel 11 after the integrated
11a+11b+11c+11d+11e seal (2332 checks, P11-0001..P11-2332),
against oracle pin `162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`,
read not executed. Blood 0.0.22, zero dependencies, std only,
every file under 800 lines. This starts the MLow
analysis/synthesis body declared out in 11e with its
integer-exact parts first, because Blood has f64 but no f32:
- Fixed-point A2NLSF (`smpl_lpc.rs` silk_A2NLSF block plus
  `silk_lsf_cos_tab.rs`): rshift-round, SMLAWW, bwexpander_32,
  trans/eval/init poly and the root search, bit-exact in i64
  with i32 wrapping emulated. The Q15 NLSF output is the
  sealed contract; the f32 radians scale stays a declared
  f64 divergence.
- LPC stability and LSF interpolation weights
  (`smpl_lpc.rs`): the Schur stability test (f64 inside in
  the oracle too) and the interpol_4 rows with per-subframe
  interpolated LSF. The FFT/autocorrelation analysis front
  end and nlsf2a stay out.
- Gains arithmetic (`smpl_gains.rs`): the two-subframe
  reconstruction codebook, energy steps, gain_q
  reconstruction, nrgres bucket and gain clamp/min-offset.
  The CDF tables it reads (`smpl_cc_tables.rs`) stay out;
  decoded symbols are explicit inputs.
- Frame parameter shapes (`params.rs`): LSF/pulse/pitch/gain
  parameter structs with zero defaults.

Declared out, honestly: the rest of the MLow body (CELP
excitation/synthesis, pitch estimation, perceptual model,
LSF quantization, generated tables, analysis front end) and
bit-exact MLow encode/decode of real frames. This slice does
not close parcel 11.

## 2026-12-25 Parcel 11 slice 11f sealed: 253 checks appended

Slice 11f is sealed append-only after P11-2332: 253 checks
(P11-2333..P11-2585, parcel total 2585), computed by
`contract/sealed/parcel11/oracle/seal_11f.py` from
`models_11f.py` independently of the candidate; the first
2332 check entries are byte-identical to the integrated seal.
Delivered: bit-exact fixed-point silk_A2NLSF with the Q12
cosine table, LPC Schur stability, LSF interpolation, gains
reconstruction/bucket/clamp arithmetic, and frame parameter
shapes. Three new Blood files plus tests, all under 800
lines, zero dependencies.
Declared out, not a complete codec: the rest of the MLow
analysis/synthesis body and bit-exact MLow encode/decode of
real frames, named in the sealed coverage.

## 2026-12-25 Parcel 11 slice 11g declared: MLow nrgres, signal mode, noise generator

Slice 11g appends to parcel 11 after the integrated
11a+11b+11c+11d+11e+11f seal (2585 checks,
P11-0001..P11-2585), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, zero dependencies, std only, every
file under 800 lines. This continues the MLow
analysis/synthesis body with three complete oracle files:
- Residual-energy quantizer (`smpl_nrgres.rs`, complete):
  the 98x4 shape codebook verbatim, frame/shape quantization
  and dbq reconstruction. Integer outputs are exact; the
  dB front end rides in f64 where the oracle uses f32.
- Voiced/unvoiced classifier (`smpl_signal_mode.rs`,
  complete): sigmoid/inv-sigmoid, spectral harmonicity with
  its cache, f2w build, and the five-strength classifier
  with tilt background and hysteresis state as an explicit
  value.
- CELP noise generator (`smpl_gennoise.rs`, complete):
  RAND LCG and random pulses, envelopes, MA/AR/ARMA
  filters, spectral factorization, noise DCT, normalized
  bitrate, residual-energy decode, and the full voiced and
  unvoiced `smpl_celp_gen_noise` over explicit generator
  state. The fcbgains_uv table is an explicit input, as in
  the oracle signature.

Declared out, honestly: the rest of the MLow body (CELP
excitation/synthesis, pitch estimation, perceptual model,
LSF quantization/seeding, generated tables, analysis front
end, harmonic postfilter) and bit-exact MLow encode/decode
of real frames. Float paths are f64 where the oracle is
f32, so sealed float checks carry a named tolerance instead
of bit equality; integer and index outputs stay exact.
This slice does not close parcel 11.

## 2026-12-25 Parcel 11 slice 11g sealed: 578 checks appended

Slice 11g is sealed append-only after P11-2585: 578 checks
(P11-2586..P11-3163, parcel total 3163), computed by
`contract/sealed/parcel11/oracle/seal_11g.py` from
`models_11g.py` independently of the candidate; the first
2585 check entries are byte-identical to the integrated
seal. Delivered: the complete residual-energy quantizer
with its 98x4 codebook, the complete voiced/unvoiced
classifier with spectral harmonicity and hysteresis, and
the complete CELP noise generator (voiced and unvoiced).
Three new Blood files plus tests, all under 800 lines,
zero dependencies. Float checks carry a named 1e-9
tolerance (f64 here, f32 in the oracle); integer, index
and seed outputs are exact.
Declared out, not a complete codec: the rest of the MLow
analysis/synthesis body and bit-exact MLow encode/decode
of real frames, named in the sealed coverage.

## 2026-12-25 Parcel 11 slice 11h declared: DTLS 1.2 handshake between two endpoints

Slice 11h appends to parcel 11 after the current seal (3817
checks, P11-0001..P11-3817), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, zero dependencies, std only, every
file under 800 lines. This closes the DTLS gap declared
out in 11d with a real handshake run between two Blood
endpoints over explicit datagram flights:
- P-256 arithmetic over `std.bigint`: field and point
  operations, ECDHE shared secret, and ECDSA sign/verify
  with RFC 6979 deterministic nonces, so sealed flights
  are byte-reproducible.
- Self-signed ECDSA P-256 certificate generation (the
  oracle's `wa-voip` name) as DER, plus certificate parse
  extracting the subject public key and fingerprint.
- The full flight exchange: ClientHello,
  HelloVerifyRequest with an HMAC cookie, second
  ClientHello, ServerHello, Certificate,
  ServerKeyExchange (signed ECDHE params),
  CertificateRequest, ServerHelloDone, client
  Certificate, ClientKeyExchange, CertificateVerify,
  ChangeCipherSpec and encrypted Finished on both sides,
  with use_srtp, supported_groups, signature_algorithms
  and ec_point_formats extensions, suite
  ECDHE_ECDSA_WITH_AES_128_GCM_SHA256.
- Endpoint state as explicit values: phase, transcript,
  message and record sequences, key material, SRTP key
  export material, flight retransmission timer, and
  application-data protect/unprotect after Finished.
  Randoms and private keys are explicit host inputs.

Declared out, honestly: interop proof against an external
DTLS peer (the handshake is proven endpoint-to-endpoint
here, not against rtc-dtls or a browser), other cipher
suites and curves, client-certificate chains beyond the
single self-signed certificate, session resumption,
renegotiation, and live relay or real-account proof. This
slice does not close parcel 11.

## 2026-12-25 Parcel 11 slice 11h sealed: 67 checks appended

Slice 11h is sealed append-only after P11-3163: 67 checks
(P11-3164..P11-3230, parcel total 3230), computed by
`contract/sealed/parcel11/oracle/seal_11h.py` from
`models_11h.py` independently of the candidate; the first
3163 check entries are byte-identical to the 11g seal.
Delivered: P-256 ECDHE and RFC 6979 ECDSA, self-signed
certificate DER build/parse, and the complete DTLS 1.2
handshake between two Blood endpoints with cookie
exchange, CertificateVerify, encrypted Finished both
sides, SRTP key export, retransmission, duplicate-flight
resend, alerts, and application data with replay
rejection. Sealed flights are byte-exact. Four new Blood
files plus tests, all under 800 lines, zero dependencies.
Declared out: interop proof against an external DTLS
peer, other suites/curves, certificate chains, session
resumption, renegotiation, and live relay proof, named in
the sealed coverage.

## 2026-12-25 Parcel 11 slice 11i declared: ICE gathering and TURN, SCTP congestion and RTO

Slice 11i appends to parcel 11 after the current seal (3817
checks, P11-0001..P11-3817), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, zero dependencies, std only, every
file under 800 lines. This closes the remaining transport
gaps declared out in 11d:
- TURN (RFC 8656): long-term credential key (local MD5),
  Allocate with the 401 realm/nonce retry, Refresh
  including lifetime-zero delete, CreatePermission,
  ChannelBind, Send/Data indications, ChannelData framing,
  XOR address codec for IPv4 and IPv6, and allocation,
  permission and channel expiry/refresh timing over
  explicit state.
- ICE gathering and nomination (RFC 8445): host, server-
  reflexive and relay candidate gathering with deduplication
  and priority ordering, gathering completion, connectivity
  check pacing over the existing checklist, regular
  nomination by the controlling agent, selected-pair
  completion, and 487 role-conflict handling on check
  errors.
- SCTP congestion control and retransmission (RFC 4960):
  initial window, slow start and congestion avoidance with
  partial bytes acked, SACK processing with gap blocks and
  miss indications, fast retransmit on four miss
  indications, RTO estimation with Karn's algorithm and
  clamping, and timeout retransmission with window
  collapse and RTO backoff, over explicit outstanding-data
  state.

Declared out, honestly: live TURN server, STUN server or
peer connectivity proof (wire and state machines are
sealed against independent models, not a third party),
multihoming and alternate-path retransmission, SCTP
bundling policy beyond the flight-size accounting here,
and any live relay or real-account proof. The oracle
delegates SCTP to `rtc-sctp` and has no ICE agent; these
are support models named as such. This slice does not
close parcel 11.

## 2026-12-25 Parcel 11 slice 11i sealed: 83 checks

Slice 11i sealed append-only after P11-3230: 83 checks
(P11-3231..P11-3313), parcel 11 total 3313, overall sealed
total 13537. TURN allocation/permission/channel state and
wire, ICE gathering and regular nomination with 487
handling, and SCTP congestion control, fast retransmit,
RTO estimation and timeout collapse are sealed against
independent RFC models in `oracle/models_11i.py`. Live
TURN/STUN/peer proof, multihoming and real-account proof
stay declared out. Parcel 11 remains open: the MLow
analysis/synthesis body and live-call proof are still out.

## 2026-12-25 Parcel 11 slice 11j declared: MLow SILK VAD

Slice 11j appends to parcel 11 after the current seal (3817
checks, P11-0001..P11-3817), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, zero dependencies, std only, every
file under 800 lines. This continues the MLow
analysis/synthesis body with one complete oracle file:
- SILK voice activity detector (`smpl_vad.rs`, complete):
  fixed-point primitives (SMULWB/SMLAWB/SMULWW/SMULBB/
  SMLABB, ADD_POS_SAT32, CLZ_FRAC, lin2log, SQRT_APPROX,
  sigm_Q15), the 2-band allpass filterbank applied three
  times, the ARMA highpass on the lowest band, per-band
  energies, noise-level tracking, SNR speech-activity
  probability SA_Q8, and the per-packet DTX hangover with
  `coded_as_active_voice` and `speech_detected` over
  explicit state. Integer arithmetic rides in i64 with i32
  wrapping emulated where the oracle wraps, so SA_Q8 is
  bit-exact; the f32 probability is SA_Q8/256 in f64.

Declared out, honestly: the rest of the MLow body (CELP
excitation/synthesis, pitch estimation, perceptual model,
LSF quantization/seeding, generated tables, analysis front
end, harmonic postfilter) and bit-exact MLow encode/decode
of real frames. This slice does not close parcel 11.

## 2026-12-25 Parcel 11 slice 11j sealed: 140 checks appended

Slice 11j sealed append-only after P11-3313: 140 checks
(P11-3314..P11-3453), parcel 11 total 3453, overall sealed
total 13677. The complete SILK VAD (`smpl_vad.rs`) is
sealed exact against the independent model in
`oracle/models_11j.py`, cross-checked against the oracle
testdata ground truth before sealing. The rest of the MLow
body and live-call proof stay declared out. Parcel 11
remains open.

## 2026-12-25 Parcel 11 slice 11k declared: MLow HP postfilter

Slice 11k appends to parcel 11 after the current seal (3817
checks, P11-0001..P11-3817), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, zero dependencies, std only, every
file under 800 lines. This continues the MLow
analysis/synthesis body with one complete oracle file:
- Harmonic/pitch postfilter (`smpl_harmcomb.rs`, complete):
  de-emphasis AR1, ARMA2 pitch comb with coefficients from
  the pitch lag (or the default 50 Hz corner), lag-change
  overlap-add with the cos^2 down-ramp, companion
  pre-emphasis MA1, the 3-tap FIR and AR1/AR2/MA1/ARMA2
  filter kernels with their unrolled forms, and the
  persistent state with copy-state semantics over explicit
  values. Float paths ride in f64 where the oracle uses
  f32, so sealed float checks carry a named tolerance.

Declared out, honestly: the rest of the MLow body (CELP
excitation/synthesis, pitch estimation, perceptual model,
LSF quantization/seeding, generated tables, analysis front
end, harmonic postfilter core) and bit-exact MLow
encode/decode of real frames. This slice does not close
parcel 11.

## 2026-12-25 Parcel 11 slice 11k sealed: 36 checks appended

Slice 11k sealed append-only after P11-3453: 36 checks
(P11-3454..P11-3489), parcel 11 total 3489, overall sealed
total 13713. The complete HP postfilter
(`smpl_harmcomb.rs`) is sealed against the independent
model in `oracle/models_11k.py` with a named 1e-9 float
tolerance. The rest of the MLow body and live-call proof
stay declared out. Parcel 11 remains open.

## 2026-12-25 Parcel 11 slice 11l declared: MLow harmonic postfilter

Slice 11l appends to parcel 11 after the current seal (3817
checks, P11-0001..P11-3817), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, zero dependencies, std only, every
file under 800 lines. This continues the MLow
analysis/synthesis body with one complete oracle file:
- Harmonic postfilter (`smpl_harm_postfilter.rs`, complete):
  the lag-dependent LP filter bank, the 17-tap symmetric MA,
  the per-40-block pitch comb core with strength estimate,
  high-lag reduction, shipped tuning, zero-input response
  after filtering stops, and the per-packet driver with
  StateComb history, prev-lag carry and 48-sample group
  delay over explicit state. Float paths ride in f64 where
  the oracle uses f32, so sealed float checks carry a named
  tolerance.

Declared out, honestly: the rest of the MLow body (CELP
excitation/synthesis, pitch estimation, perceptual model,
LSF quantization/seeding, generated tables, analysis front
end) and bit-exact MLow encode/decode of real frames. This
slice does not close parcel 11.

## 2026-12-25 Parcel 11 slice 11l sealed: 24 checks appended

Slice 11l sealed append-only after P11-3489: 24 checks
(P11-3490..P11-3513), parcel 11 total 3513, overall sealed
total 13737. The complete harmonic postfilter
(`smpl_harm_postfilter.rs`) is sealed against the
independent model in `oracle/models_11l.py` with a named
1e-9 float tolerance. The rest of the MLow body and
live-call proof stay declared out. Parcel 11 remains open.

## 2026-12-25 Parcel 11 slice 11m declared: MLow synthesis core

Slice 11m appends to parcel 11 after the current seal (3817
checks, P11-0001..P11-3817), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, zero dependencies, std only, every
file under 800 lines. This continues the MLow
analysis/synthesis body with the synthesis core of
`smpl_synth.rs`:
- NLSF reconstruction (matrix and grid-16 paths), Laroia
  weights, decorrelation apply and NLSF stabilization,
  with the generated tables as explicit inputs, as with
  the fcbgains table in 11g; the table generation itself
  (LSF seeding) stays for its own slice.
- NLSF2A, order-16 LPC synthesis, quantized gain to linear
  gain with the fast pow2 bit-cast emulated, FIR16
  fractional-delay interpolation, fractional LTP,
  excitation gain apply, LTP subframe prediction, and
  `synth_internal_frame` over explicit frame-synth state.
  Float paths ride in f64 where the oracle uses f32, so
  sealed float checks carry a named tolerance.

Declared out, honestly: LSF table generation/seeding, the
rest of the MLow body (CELP excitation/synthesis, pitch
estimation, perceptual model, LSF quantization, analysis
front end) and bit-exact MLow encode/decode of real
frames. This slice does not close parcel 11.

## 2026-12-25 Parcel 11 slice 11m sealed: 45 checks appended

Slice 11m sealed append-only after P11-3513: 45 checks
(P11-3514..P11-3558), parcel 11 total 3558, overall sealed
total 13782. The MLow synthesis core of `smpl_synth.rs` is
sealed against the independent model in
`oracle/models_11m.py` with a named 1e-9 float tolerance;
generated tables are explicit inputs. LSF table generation,
the rest of the MLow body and live-call proof stay declared
out. Parcel 11 remains open.

## 2026-12-25 Parcel 11 slice 11n declared: MLow LSF and pulse decode

Slice 11n appends to parcel 11 after the current seal (3817
checks, P11-0001..P11-3817), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, zero dependencies, std only, every
file under 800 lines. This continues the MLow
analysis/synthesis body with two complete oracle files:
- LSF parameter decode (`smpl_decode.rs`, complete):
  stage-1 selector rows, match/no-match predictor reset,
  grid CDF selection, 16 stage-2 residuals, interpolation
  extra, and the advance-state mirror, over explicit LSF
  state with CDF tables as explicit inputs.
- Pulse decode (`smpl_pulse.rs`, complete): pulse-count
  byte table, NB triangular prior and WB count CDF, split
  levels including corrupt-split zeroing, run-length
  magnitude positions and batched sign reads, over the
  sealed range decoder with CC tables as explicit inputs.
  Table generation/seeding stays for its own slice.

Declared out, honestly: CDF table generation/seeding, the
rest of the MLow body (CELP excitation/synthesis, pitch
estimation, perceptual model, LSF quantization, analysis
front end) and bit-exact MLow encode/decode of real
frames. This slice does not close parcel 11.

## 2026-12-25 Parcel 11 slice 11n sealed: 26 checks appended

Slice 11n sealed append-only after P11-3558: 26 checks
(P11-3559..P11-3584), parcel 11 total 3584, overall sealed
total 13808. LSF and pulse decode (`smpl_decode.rs`,
`smpl_pulse.rs`) are sealed exact against the independent
model in `oracle/models_11n.py`; CDF tables are explicit
inputs. Table generation, the rest of the MLow body and
live-call proof stay declared out. Parcel 11 remains open.

## 2026-12-25 Parcel 11 slice 11o declared: MLow pitch decode

Slice 11o appends to parcel 11 after the current seal (3817
checks, P11-0001..P11-3817), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, zero dependencies, std only, every
file under 800 lines. This continues the MLow
analysis/synthesis body with one complete oracle file:
- Pitch/LTP decode (`smpl_pitch.rs`, complete): per-
  subframe ACB gain and FCB filter indices with HR/LR
  variants, primary lag absolute and delta forms with
  malformed-interval return, contour-map search, optional
  64-symbol fine lag, and the fractional per-segment loop
  with gain-driven segment select, over explicit LSF state.
  The contour heap window and CC gain tables are explicit
  inputs in logical form; seed/window construction stays
  for its own slice.

Declared out, honestly: pitch seed and contour window
construction, CDF table generation, the rest of the MLow
body (CELP excitation/synthesis, pitch estimation,
perceptual model, LSF quantization, analysis front end)
and bit-exact MLow encode/decode of real frames. This
slice does not close parcel 11.

## 2026-12-25 Parcel 11 slice 11o sealed: 13 checks appended

Slice 11o sealed append-only after P11-3584: 13 checks
(P11-3585..P11-3597), parcel 11 total 3597, overall sealed
total 13821. Pitch decode (`smpl_pitch.rs`) is sealed exact
against the independent model in `oracle/models_11o.py`;
contour and gain tables are explicit inputs. Seed
construction, the rest of the MLow body and live-call proof
stay declared out. Parcel 11 remains open.

## 2026-12-25 Parcel 10 slice 10o declared: SQLite prekey store

Slice 10o appends to parcel 10 after the 10n seal (4422
checks, P10-001..P10-4422), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, std and official packages only,
every file under 800 lines. This closes one declared-out
piece of the full SQLite store: the prekey tables.
- Real `prekeys` and `signed_prekeys` tables in the
  `BackendIo.Sqlite` file, oracle-shaped DDL with
  `(id, device_id)` primary keys and the `uploaded`
  boolean defaulting false.
- Transactional prekey batch store with the uploaded
  flag, single and batch load, batch remove, update-only
  mark-uploaded (never resurrects a consumed row), and
  max prekey id, all device-scoped, mirroring
  `storages/sqlite-storage` at the pin including the
  `u32 as i32` id wrap.
- Signed prekey store, load, load-all and remove,
  device-scoped.
- A support reader for the uploaded flag, which the
  oracle writes but never reads back for regular
  prekeys, so the flag is observable and sealable.

Declared out, honestly: the remaining SQLite store
tables (app-state, device registry, lid-pn, kyber,
tc tokens, sent and pending messages, msg secrets,
chat labels, business directory, link preview
settings), migrations over historical databases,
reader pool and WAL management, packed prekeys, and
live socket reuse and client orchestration tasks.
This slice does not close parcel 10.

## 2026-12-25 Parcel 10 slice 10o sealed: 26 checks appended

Slice 10o is sealed append-only after P10-4422: 26 checks
(P10-4423..P10-4448, parcel total 4448), computed by
`contract/sealed/parcel10/oracle/seal_10o.py` from an
independent Python model of the oracle prekey store; the
first 4422 check entries are byte-identical to the 10n
seal. Delivered: real `prekeys` and `signed_prekeys`
tables in the SQLite backend file, transactional batch
store with the uploaded flag, present-only batch load,
update-only mark-uploaded, batch remove, wrapped-i32 max
id, signed store/load/load-all/remove, device scoping,
and a support reader for the uploaded flag, proven
against a real database file in the live sealed cases.
Declared out: remaining store tables, migrations, reader
pool, WAL, packed prekeys, live socket reuse and client
orchestration tasks, named in the sealed coverage.

## 2026-12-25 Parcel 11 slice 11p declared: MLow pitch seed and contour window

Slice 11p appends to parcel 11 after the current seal (3817
checks, P11-0001..P11-3817), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, zero dependencies, std only, every
file under 800 lines. This closes the seed construction
declared out in 11o with two complete oracle files:
- Pitch seed build (`smpl_pitch_seed.rs`, complete):
  blocksegs range-decode, per-track contour expansion,
  integer DCMF-to-CMF expansion, the full pitch tables
  and the contour-window parts, over the seed fields as
  explicit inputs. The FNV-1a table checksum from the
  oracle test is included as the seed-build tripwire.
- Contour heap window (`smpl_mem.rs`, complete): the
  window built at the fixed WASM addresses (records,
  header, lag/frac/delta CDF regions, contour map,
  delta-lag bounds) and the region readers (u8/u16/i16/
  u32/i32, CDF materialize and in-place bytes).
The real pitch seed fields seal the build against the
oracle golden checksum; synthetic seeds cover the edges.

Declared out, honestly: blob inflate/protobuf load and
the test-only JSON parsers, the rest of the MLow body
(CELP excitation/synthesis, pitch estimation, perceptual
model, LSF quantization/seeding, CC tables, analysis
front end) and bit-exact MLow encode/decode of real
frames. This slice does not close parcel 11.

## 2026-12-25 Parcel 11 slice 11p sealed: 15 checks appended

Slice 11p sealed append-only after P11-3597: 15 checks
(P11-3598..P11-3612), parcel 11 total 3612, overall sealed
total 13862. Pitch seed build and contour heap window
(`smpl_pitch_seed.rs`, `smpl_mem.rs`) are sealed exact
against the independent model in `oracle/models_11p.py`;
the real seed fields reproduce the oracle golden checksum
`0x21ce965d809c8048`. Blob load, the rest of the MLow body
and live-call proof stay declared out. Parcel 11 remains
open.

## 2026-12-25 Parcel 11 slice 11q declared: MLow CC tables

Slice 11q appends to parcel 11 after the current seal (3817
checks, P11-0001..P11-3817), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, zero dependencies, std only, every
file under 800 lines. This closes the CC table generation
declared out in 11n/11o with one complete oracle file:
- CC seed build (`smpl_cc_tables.rs`, complete): SILK
  fixed-point primitives, PDF-to-CMF, split and run-length
  pulse CDF generation, nrgres/fcbg/acbgain/fcbgain CDFs
  from the DCMF seed, gain-reconstruction rodata reads,
  and every logical accessor, over the seed fields as
  explicit inputs. The LR DCMF and weight constants from
  `smpl_celp.rs` are carried as explicit inputs too.
The real CC seed fields seal the build; synthetic seeds
and primitive sweeps cover the edges.

Declared out, honestly: blob inflate/protobuf load and
the test-only JSON parser, the rest of the MLow body
(CELP excitation/synthesis, pitch estimation, perceptual
model, LSF quantization/seeding, analysis front end) and
bit-exact MLow encode/decode of real frames. This slice
does not close parcel 11.

## 2026-12-25 Parcel 11 slice 11q sealed: 10 checks appended

Slice 11q sealed append-only after P11-3612: 10 checks
(P11-3613..P11-3622), parcel 11 total 3622, overall sealed
total 13872. CC tables (`smpl_cc_tables.rs`) are sealed
exact against the independent model in
`oracle/models_11q.py`; the real seed fields and LR
constants are explicit inputs. Blob load, the rest of the
MLow body and live-call proof stay declared out. Parcel
11 remains open.

## 2026-12-25 Parcel 11 slice 11r declared: MLow LSF seed build

Slice 11r appends to parcel 11 after the current seal (3817
checks, P11-0001..P11-3817), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, zero dependencies, std only, every
file under 800 lines. This closes the LSF table
generation declared out in 11m with one complete oracle
file:
- LSF seed build (`smpl_lsf_seed.rs`, complete): ROM
  reshape, stage-1 codebook expansion (cInv, cbhalf,
  cbCinv, weighted rotations, Rotcond, bit costs), the
  stage-2 flat Qlvls/CMF/numBits walk, and assembly of
  the synth tables, decode tables and codebook, over the
  seed fields as explicit inputs. Float paths ride in
  f64 where the oracle uses f32, so sealed float checks
  carry a named tolerance; integer tables are exact.
The real LSF seed fields seal the build, including the
oracle golden stage-2 row; synthetic seeds cover edges.

Declared out, honestly: blob inflate/protobuf load and
the test-only JSON parser, the rest of the MLow body
(CELP excitation/synthesis, pitch estimation, perceptual
model, LSF quantization, analysis front end) and
bit-exact MLow encode/decode of real frames. This slice
does not close parcel 11.

## 2026-12-25 Parcel 11 slice 11r sealed: 7 checks appended

Slice 11r sealed append-only after P11-3622: 7 checks
(P11-3623..P11-3629), parcel 11 total 3629, overall sealed
total 13879. LSF seed build (`smpl_lsf_seed.rs`) is sealed
against the independent model in `oracle/models_11r.py`
with a named 1e-9 float tolerance; the real seed fields
are explicit inputs and the stage-2 walk consumes exactly
9593 entries. Blob load, the rest of the MLow body and
live-call proof stay declared out. Parcel 11 remains
open.

## 2026-12-25 Parcel 11 slice 11s declared: MLow LSF quantizer

Slice 11s appends to parcel 11 after the current seal (3817
checks, P11-0001..P11-3817), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, zero dependencies, std only, every
file under 800 lines. This continues the MLow body with
one complete oracle file:
- LSF quantizer (`smpl_lsf_quant.rs`, complete): vector
  helpers, top-K selection, spectral and Laroia RD
  weights, min-distance push-apart, VQ_temp Mahalanobis
  shortlist, the RD beam with stage-2 clamps and
  alt-refinement, and the non-conditional and conditional
  entry points over the codebook built in 11r as an
  explicit input. Float paths ride in f64 where the
  oracle uses f32, so sealed float checks carry a named
  tolerance; quantized indices are exact.
Synthetic codebooks and NLSF/LPC inputs seal the beam;
the real codebook path is exercised through 11r.

Declared out, honestly: the rest of the MLow body (CELP
excitation/synthesis, pitch estimation, perceptual
model, analysis front end) and bit-exact MLow
encode/decode of real frames. This slice does not close
parcel 11.

## 2026-12-25 Parcel 11 slice 11s sealed: 9 checks appended

Slice 11s sealed append-only after P11-3629: 9 checks
(P11-3630..P11-3638), parcel 11 total 3638, overall sealed
total 13888. LSF quantizer (`smpl_lsf_quant.rs`) is sealed
against the independent model in `oracle/models_11s.py`
with a named 1e-9 float tolerance; quantized indices are
exact. The rest of the MLow body and live-call proof stay
declared out. Parcel 11 remains open.

## 2026-12-25 Parcel 11 slice 11t declared: MLow CELP decoder synthesis

Slice 11t appends to parcel 11 after the current seal (3817
checks, P11-0001..P11-3817), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, zero dependencies, std only, every
file under 800 lines. This continues the MLow body with
one complete oracle file:
- CELP decoder synthesis (`smpl_celpdec.rs`, complete):
  FCB gain tables, NLSF-to-LPC, LSF interpolation, ACB
  dequantize/synthesize with high-boost, pitch sharpening,
  LTP basis build, voiced CELP decode, AR(16) synthesis,
  and the per-frame subframe loop over explicit decoder
  state, reusing the sealed gen-noise (11g) and HP
  postfilter (11k). ACB codebooks are explicit inputs.
  Float paths ride in f64 where the oracle uses f32, so
  sealed float checks carry a named tolerance.
Synthetic frames seal voiced/unvoiced and low-rate paths.

Declared out, honestly: the rest of the MLow body (CELP
excitation search, pitch estimation, perceptual model,
analysis front end, decoder/encoder orchestration) and
bit-exact MLow encode/decode of real frames. This slice
does not close parcel 11.

## 2026-12-25 Parcel 11 slice 11t sealed: 11 checks appended

Slice 11t sealed append-only after P11-3638: 11 checks
(P11-3639..P11-3649), parcel 11 total 3649, overall sealed
total 13899. CELP decoder synthesis (`smpl_celpdec.rs`) is
sealed against the independent model in
`oracle/models_11t.py` with a named 1e-9 float tolerance;
integer state is exact. ACB codebooks are explicit inputs.
The rest of the MLow body and live-call proof stay declared
out. Parcel 11 remains open.
## 2026-12-25 Parcel 11 slice 11u declared: MLow pitch encoder

Slice 11u appends to parcel 11 after the current seal (3817
checks, P11-0001..P11-3817),
against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, zero dependencies, std only,
every file under 800 lines (the estimator splits across
two files). One complete oracle file:
- Pitch encoder (`smpl_pitch_enc.rs`, complete): HP
  filter, 2x downsample, E1/C/E2 stage-1 energies,
  coarse and half-sample upsampling, block-track survivor
  selection, fine search over blocksegs, the final
  utility search with rate, prev-lag and spectral
  harmonicity biases, and the lag wire encode with its
  bit-cost twin, over the pitch tables built in 11p as an
  explicit input. Float paths ride in f64 where the
  oracle uses f32, so sealed float checks carry a named
  tolerance; lag indices and wire bytes are exact.
A synthetic table set seals the search edges; the real
pitch seed tables seal integration. 
Declared out, honestly: blob inflate/protobuf load, the
test-only JSON parser and fixtures, the rest of the MLow
body (CELP excitation/synthesis, perceptual model,
analysis front end) and bit-exact MLow encode/decode of
real frames. This slice does not close parcel 11.

## 2026-12-25 Parcel 11 slice 11u sealed: 14 checks appended

Slice 11u sealed append-only after P11-3817: 14 checks
(P11-3818..P11-3831), parcel 11 total 3831, overall sealed
total 14081. Pitch encoder (`smpl_pitch_enc.rs`) is sealed
against the independent model in `oracle/models_11u.py`
with a named 1e-9 float tolerance; lag indices and wire
bytes are exact. Pitch tables are explicit inputs. The
rest of the MLow body and live-call proof stay declared
out. Parcel 11 remains open.
## 2026-12-25 Parcel 11 slice 11v declared: MLow perceptual model

Slice 11v appends to parcel 11 after the current seal (3817
checks, P11-0001..P11-3817), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, zero dependencies, std only, every
file under 800 lines (the file splits across three). One
complete oracle file:
- Perceptual model (`smpl_perc.rs`, complete): leaf vector
  helpers, MA2 filter, Levinson ac2rc/rc2a, the mixed-radix
  FFT with precomputed twiddle plans and half-length real
  forward/backward transforms in ordered layout (plus the
  full-length reference twin), sin/cos windows, perc
  windowing, bidirectional masking smooth, the stateful
  perceptual autocorrelation model, perc ac2a response, and
  the bitrate controller (rate model tables, FEC pulse
  compensation, pulse budget and subframe importance over
  explicit state). Float paths ride in f64 where the oracle
  uses f32, so sealed float checks carry a named tolerance;
  pulse budgets and indices are exact.
Synthetic signals seal the FFT, model and controller edges.

Declared out, honestly: the rest of the MLow body (CELP
excitation search, analysis front end, decoder/encoder
orchestration) and bit-exact MLow encode/decode of real
frames. This slice does not close parcel 11.

## 2026-12-25 Parcel 11 slice 11v sealed: 14 checks appended

Slice 11v sealed append-only after P11-3817: 14 checks
(P11-3818..P11-3831), parcel 11 total 3831, overall sealed
total 14081. Perceptual model (`smpl_perc.rs`) is sealed
against the independent model in `oracle/models_11v.py`
with a named float tolerance; pulse budgets and indices
are exact. The rest of the MLow body and live-call proof
stay declared out. Parcel 11 remains open.
## 2026-12-25 Parcel 11 slice 11w declared: MLow CELP tables and leaf helpers

Slice 11w appends to parcel 11 after the current seal (3817
checks, P11-0001..P11-3817), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, zero dependencies, std only, every
file under 800 lines. Scope is tiers 0-2 of
`smpl_celp.rs` (the CELP excitation encoder):
- Constants and raw tables: ACB gain codebooks (LR/HR
  Q14), ACB gain DCMFs, FCB voiced gain and delta DCMFs,
  and the LTP interpolation kernel, transcribed exact.
- Leaf helpers: dot product, energy, reverse, vector
  add/sub/scale/multiply forms, the q quotient, symmetric
  Toeplitz multiply, AR16 and MA/MA9 filters, integer
  DCMF-to-CMF with truncating division, CMF-to-bits,
  argmax and top-K selection including the NaN scan and
  index-zero repeat after exhaustion.
- Entropy/gain table builder: ACB gain CMFs and
  inv-probabilities (LR/HR), FCB voiced gain and delta
  CMFs and inv-probabilities, and voiced/unvoiced gain
  magnitude tables, built once over explicit state.
Where an earlier slice already sealed the identical
helper (LTP basis, pitch sharpening, ACB dequantize and
synthesize in 11t), 11w reuses it instead of duplicating.
Float paths ride in f64 where the oracle uses f32, so
sealed float checks carry a named tolerance; integer
CMFs and indices are exact.

Declared out, honestly: the FCB pulse search and
`CelpEncoder` subframe analysis (tiers 4+ of
`smpl_celp.rs`), the analysis front end, decoder/encoder
orchestration, and bit-exact MLow encode/decode of real
frames. This slice does not close parcel 11.
## 2026-12-25 Parcel 11 slice 11w sealed: 14 checks appended

Slice 11w sealed append-only after P11-3817: 14 checks
(P11-3818..P11-3831), parcel 11 total 3831, overall sealed
total 14081. CELP tables and leaf helpers (tiers 0-2 of
`smpl_celp.rs`) are sealed against the independent model
in `oracle/models_11w.py` with the named tolerance
CELP_TOL (1e-9); integer CMFs, tables and indices are
exact. The FCB pulse search, `CelpEncoder`, analysis
front end, orchestration and live-call proof stay
declared out. Parcel 11 remains open.
## 2026-12-25 Parcel 11 slice 11x declared: MLow CELP encoder state and greedy FCB search

Slice 11x appends to parcel 11 after the current seal (3817
checks, P11-0001..P11-3817), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, zero dependencies, std only, every
file under 800 lines. Scope is the next tier of
`smpl_celp.rs` (the CELP excitation encoder):
- Encoder state shapes: `Fcb`, `FcbState`, `AcbgParams`,
  `CelpSubframeOut`, the persistent `CelpEncoder` state,
  and the pooled subframe, greedy and delayed-decision
  search scratch, over explicit values.
- `CelpEncoder::new`: buffer sizing, the deterministic
  signature LCG, the Hanning window, the MA9 switch, and
  the perceptual MA filter dispatch.
- Search leaf helpers: `calc_d_abs_and_sign`,
  `check_if_better`, `phi_col_offset`, `non_zero_range`,
  and the search-scratch reset, swap and uniqueness.
- The greedy FCB pulse search (`smpl_fcb_search`)
  complete: first-pulse seeding, the num/den update over
  the non-zero Phi column range, the q quotient argmax,
  per-rate (FEC/main) thresholding through
  `check_if_better`, and signed pulse packing.
Float paths ride in f64 where the oracle uses f32, so
sealed float checks carry a named tolerance; pulse
positions, signs, counts and signatures are exact.

Declared out, honestly: the delayed-decision beam search
(`add_pulse`, `smpl_fcb_search_deldec`), ACB/FCB gain
quantization, `encode_subframe`, the analysis front end,
decoder/encoder orchestration, and bit-exact MLow
encode/decode of real frames. This slice does not close
parcel 11.
## 2026-12-25 Parcel 11 slice 11x sealed: 14 checks appended

Slice 11x sealed append-only after P11-3817: 14 checks
(P11-3818..P11-3831), parcel 11 total 3831, overall sealed
total 14081. CELP encoder state and greedy FCB search are
sealed against the independent model in
`oracle/models_11x.py` with the named tolerance CELP_TOL
(1e-9); pulse positions, signs, counts and signatures are
exact. The delayed-decision beam, gain quantization,
`encode_subframe`, analysis front end, orchestration and
live-call proof stay declared out. Parcel 11 remains open.
## 2026-12-25 Parcel 11 slice 11y declared: MLow CELP delayed-decision FCB search

Slice 11y appends to parcel 11 after the current seal (3817
checks, P11-0001..P11-3817), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, zero dependencies, std only, every
file under 800 lines. Scope is tier 4 of `smpl_celp.rs`
(the CELP excitation encoder):
- `add_pulse`: beam candidate expansion over the pooled
  search scratch, plain and pitch-sharpened cross/self
  terms, dd_den accumulation, q quotient, top-survivor
  selection with unique-signature dedup.
- `smpl_fcb_search_deldec`: pitch-sharpened target
  build, first-state num/den initialization (plain and
  sharpened), survivor seeding, per-pulse beam rounds,
  the last-pulse main-only round, and per-rate signed
  pulse packing with gain/wnrg latch.
- `check_if_better_deldec` and its candidate variant:
  threshold latch with best-state copy.
Float paths ride in f64 where the oracle uses f32, so
sealed float checks carry a named tolerance; pulse
positions, signs, counts and signatures are exact.

Declared out, honestly: ACB/FCB gain quantization
(tier 5), `encode_subframe`, the analysis front end,
decoder/encoder orchestration, and bit-exact MLow
encode/decode of real frames. This slice does not close
parcel 11.
## 2026-12-25 Parcel 11 slice 11y sealed: 14 checks appended

Slice 11y sealed append-only after P11-3817: 14 checks
(P11-3818..P11-3831), parcel 11 total 3831, overall sealed
total 14081. Delayed-decision FCB search is sealed against
the independent model in `oracle/models_11y.py` with the
named tolerance CELP_TOL (1e-9); pulse positions, signs,
counts and signatures are exact. Gain quantization,
`encode_subframe`, analysis front end, orchestration and
live-call proof stay declared out. Parcel 11 remains open.
## 2026-12-25 Parcel 11 slice 11z declared: MLow CELP gain quantization

Slice 11z appends to parcel 11 after the current seal (3817
checks, P11-0001..P11-3817), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, zero dependencies, std only, every
file under 800 lines. Scope is tiers 5 and 7 of
`smpl_celp.rs` (the CELP excitation encoder):
- `smpl_wnrg2`/`smpl_wnrg3` quadratic forms,
  `quant_gain_uv`, and `fcb_synthesize` signed-pulse
  expansion.
- `calc_acb_gain`: ACB basis Phi projection, phi_acb and
  d_acb_lpc build, rate-distortion codebook search over
  the LR/HR inv-probability transition row, and the FCB
  target `d_ltp` build.
- `calc_gains_v`: joint ACB/FCB voiced gain search over
  the 3x3 Phi form, gain-step window around the search
  gain, delta inv-probabilities from the previous FCB
  index, and the clamped FCB gain return.
- `smpl_distribute_fcb_surv`: survivor distribution over
  pulse counts. The ACB codebook accessors already exist
  as the raw tables sealed in 11w.
Float paths ride in f64 where the oracle uses f32, so
sealed float checks carry a named tolerance; indices,
pulse positions and survivor counts are exact.

Declared out, honestly: `encode_subframe` (tier 6), the
analysis front end, decoder/encoder orchestration, and
bit-exact MLow encode/decode of real frames. This slice
does not close parcel 11.
## 2026-12-25 Parcel 11 slice 11z sealed: 14 checks appended

Slice 11z sealed append-only after P11-3817: 14 checks
(P11-3818..P11-3831), parcel 11 total 3831, overall sealed
total 14081. CELP gain quantization (tiers 5 and 7) is
sealed against the independent model in
`oracle/models_11z.py` with the named tolerance CELP_TOL
(1e-9); indices and survivor counts are exact.
`encode_subframe`, analysis front end, orchestration and
live-call proof stay declared out. Parcel 11 remains open.
## 2026-12-25 Parcel 11 slice 11aa declared: MLow CELP encode_subframe

Slice 11aa appends to parcel 11 after the current seal (3817
checks, P11-0001..P11-3817), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, zero dependencies, std only, every
file under 800 lines. Scope is tier 6 of `smpl_celp.rs`,
the last unported tier of that file:
- `encode_subframe` complete: perceptual impulse
  response and Phi/PhiFlip build, d_lpc Toeplitz target,
  ZIR (zero-input response) state path and the
  ignore-zir branch, voiced ACB basis/gain/synthesis,
  weighted target and per-rate pulse thresholds, greedy
  vs delayed-decision FCB search dispatch (including
  low-rate pitch sharpening), per-rate gain quantization
  (voiced joint search, unvoiced quantize), excitation
  build, ACB state shift, ZIR state update, and the
  packet-boundary previous-index reset.
Float paths ride in f64 where the oracle uses f32, so
sealed float checks carry a named tolerance; pulse
positions, signs, counts and indices are exact.

Declared out, honestly: the analysis front end
(`analysis.rs`), decoder/encoder orchestration
(`decoder.rs`, `encode.rs`), the tables blob load, and
bit-exact MLow encode/decode of real frames. This slice
does not close parcel 11.
## 2026-12-25 Parcel 11 slice 11aa sealed: 14 checks appended

Slice 11aa sealed append-only after P11-3817: 14 checks
(P11-3818..P11-3831), parcel 11 total 3831, overall sealed
total 14081. `encode_subframe` (tier 6, completing
`smpl_celp.rs`) is sealed against the independent model
in `oracle/models_11aa.py` with the named tolerance
CELP_TOL (1e-9); pulse positions, signs, counts and
indices are exact. Analysis front end, orchestration,
blob load and live-call proof stay declared out. Parcel
11 remains open.
## 2026-12-25 Parcel 11 slice 11ab declared: MLow LPC analysis front end

Slice 11ab appends to parcel 11 after the current seal (3817
checks, P11-0001..P11-3817), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, zero dependencies, std only, every
file under 800 lines. Scope is the unported remainder of
`smpl_lpc.rs` (the silk A2NLSF core, stability check and
LSF interpolation weights were sealed in 11f):
- Window generation and `smpl_window_lpc20` long/short
  trailing taper.
- DCT cosine tables (`gen_cos_row` running-fmod form),
  `brute_dct` autocorrelation from the power spectrum,
  `ac2rc_dbl`, `rc2a` and bandwidth expansion.
- `smpl_lpc_analyze_with_f2`: 512-point real FFT over the
  sealed perc FFT, power spectrum, DCT, reflection
  coefficients, post-BWE LPC `A` and `F2`.
- `lpc_stabilize` and the full `smpl_lpc_interpol` /
  `smpl_lpc_interpol_idx` per-subframe predcoefs over
  the sealed NLSF-to-A, plus `smpl_a2nlsf_16` over the
  sealed fixed-point silk A2NLSF.
Float paths ride in f64 where the oracle uses f32, so
sealed float checks carry a named tolerance; the Q15
NLSF inside `smpl_a2nlsf_16` is exact.

Declared out, honestly: `analysis.rs` itself,
decoder/encoder orchestration, the tables blob load, and
bit-exact MLow encode/decode of real frames. This slice
does not close parcel 11.
## 2026-12-25 Parcel 11 slice 11ab sealed: 14 checks appended

Slice 11ab sealed append-only after P11-3817: 14 checks
(P11-3818..P11-3831), parcel 11 total 3831, overall sealed
total 14081. LPC analysis front end (completing
`smpl_lpc.rs`) is sealed against the independent model
in `oracle/models_11ab.py` with the named tolerance
LPC_TOL (1e-9); the Q15 NLSF is exact. `analysis.rs`,
orchestration, blob load and live-call proof stay
declared out. Parcel 11 remains open.
## 2026-12-25 Parcel 11 slice 11ac declared: MLow analysis shapes and leaf helpers

Slice 11ac appends to parcel 11 after the current seal (3817
checks, P11-0001..P11-3817), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, zero dependencies, std only, every
file under 800 lines. Scope is the first tier of
`analysis.rs`:
- Shapes: analysis constants, `Candidate`,
  `FrontEndLsf`, `VoicedDecision`, pitch-synth shape and
  the unvoiced pitch value, over the sealed params.
- Leaf helpers: `smpl_autocorr`,
  `smpl_build_pulse_params` (subframe counts, magnitude
  runs, sign raw symbols), `smpl_rate_control_gains`
  over explicit CC tables, `smpl_silent_internal` over
  explicit synth/CC tables,
  `smpl_analysis_residual_subfr`,
  `smpl_lsf_interpol_search`, and
  `perc_corrs_to_wght`.
Float paths ride in f64 where the oracle uses f32, so
sealed float checks carry a named tolerance; pulse
counts, runs, symbols and indices are exact.

Declared out, honestly: the CELP frame context and
subframe runner, voiced/unvoiced candidates,
`smpl_analyze_internal`, `smpl_analyze_frame_st`,
decoder/encoder orchestration, the tables blob load,
and bit-exact MLow encode/decode of real frames. This
slice does not close parcel 11.
## 2026-12-25 Parcel 11 slice 11ac sealed: 14 checks appended

Slice 11ac sealed append-only after P11-3817: 14 checks
(P11-3818..P11-3831), parcel 11 total 3831, overall sealed
total 14081. Analysis shapes and leaf helpers are sealed
against the independent model in `oracle/models_11ac.py`
with the named tolerance ANALYSIS_TOL (1e-9); counts,
runs, symbols and indices are exact. Frame context,
candidates, analyze entry points, orchestration, blob
load and live-call proof stay declared out. Parcel 11
remains open.
## 2026-12-25 Parcel 11 slice 11ad declared: MLow analysis frame context

Slice 11ad appends to parcel 11 after the current seal (3817
checks, P11-0001..P11-3817), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, zero dependencies, std only, every
file under 800 lines. Scope is the second tier of
`analysis.rs`:
- `CelpFrameCtx` shape over the sealed CELP encoder and
  the explicit table bundles (synth selection, LSF
  codebook, CC, CELP, pitch seed).
- `run_celp_subframes`: per-subframe CELP encode with
  pulse/gain/filt accumulation and importance update.
- `compute_perc_corrs` over explicit perc-model state,
  `build_ltp_buf`, `voiced_decision_for_lag`,
  `replay_pitch_state`.
- `FrontEndLsf::quantize` (plain and conditional LSF
  quantization plus interpolation search) and
  `commit_candidate` (synth commit, prev-LSF update).
Float paths ride in f64 where the oracle uses f32, so
sealed float checks carry a named tolerance; indices,
counts and symbols are exact.

Declared out, honestly: voiced/unvoiced candidates,
`smpl_analyze_internal`, `smpl_analyze_frame_st`,
decoder/encoder orchestration, the tables blob load,
and bit-exact MLow encode/decode of real frames. This
slice does not close parcel 11.
## 2026-12-25 Parcel 11 slice 11ad sealed: 14 checks appended

Slice 11ad sealed append-only after P11-3817: 14 checks
(P11-3818..P11-3831), parcel 11 total 3831, overall sealed
total 14081. Analysis frame context is sealed against
the independent model in `oracle/models_11ad.py` with
the named tolerance ANALYSIS_TOL (1e-9); indices, counts
and symbols are exact. Candidates, analyze entry points,
orchestration, blob load and live-call proof stay
declared out. Parcel 11 remains open.
## 2026-12-25 Parcel 11 slice 11ae declared: MLow analysis candidates

Slice 11ae appends to parcel 11 after the current seal (3817
checks, P11-0001..P11-3817), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, zero dependencies, std only, every
file under 800 lines. Scope is the third tier of
`analysis.rs`:
- `smpl_unvoiced_candidate`: silent-frame CELP advance,
  LSF quantize, interpolation search, CELP subframes,
  pulse unpack, nrgres level quantization, wire gains.
- `smpl_voiced_candidate`: voiced LSF quantize, LPC
  interpolation, residual, voiced CELP with block lags,
  ACB/FCB index mapping into pitch params.
Float paths ride in f64 where the oracle uses f32, so
sealed float checks carry a named tolerance; pulse
positions, counts and indices are exact.

Declared out, honestly: `smpl_analyze_internal`,
`smpl_analyze_frame_st`, decoder/encoder orchestration,
the tables blob load, and bit-exact MLow encode/decode
of real frames. This slice does not close parcel 11.
## 2026-12-25 Parcel 11 slice 11ae sealed: 14 checks appended

Slice 11ae sealed append-only after P11-3817: 14 checks
(P11-3818..P11-3831), parcel 11 total 3831, overall sealed
total 14081. Analysis candidates are sealed against the
independent model in `oracle/models_11ae.py`; indices,
counts and symbols are exact. Analyze entry points,
orchestration, blob load and live-call proof stay
declared out. Parcel 11 remains open.
## 2026-12-25 Parcel 11 slice 11af declared: MLow analysis entry points

Slice 11af appends to parcel 11 after the current seal (3817
checks, P11-0001..P11-3817), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, zero dependencies, std only, every
file under 800 lines. Scope completes `analysis.rs`
production code:
- `SmplEncoderState` shape over explicit persistent
  state (history, HP filter, CELP/perc/bitrate, VAD,
  VUV, pitch predictor, LPC FFT scratch).
- `smpl_analyze_internal`: perc corrs, ltp buf, pitch
  estimator, signal-mode classifier, voiced/unvoiced
  candidate choice, commit, predictor replay.
- `smpl_analyze_frame_st`: VAD, encoder HP filter,
  window/history assembly, LPC front end per internal
  frame, TOC/activity bits, cross-packet carry.
Table bundles (synth, LSF codebook, CC, CELP, pitch
seed) are explicit inputs. Float paths ride in f64
where the oracle uses f32, so sealed float checks carry
a named tolerance; indices, counts and symbols exact.

Declared out, honestly: decoder/encoder orchestration
beyond analysis, the tables blob load, and bit-exact
MLow encode/decode of real frames. This slice does not
close parcel 11.
## 2026-12-25 Parcel 11 slice 11af sealed: 14 checks appended

Slice 11af sealed append-only after P11-3817: 14 checks
(P11-3818..P11-3831), parcel 11 total 3831, overall sealed
total 14081. Analysis entry points (completing
`analysis.rs`) are sealed against the independent model
in `oracle/models_11af.py`; indices, counts and symbols
are exact. Orchestration, blob load and live-call proof
stay declared out. Parcel 11 remains open.
## 2026-12-25 Parcel 11 slice 11tb declared: MLow tables blob load

Slice 11tb appends to parcel 11 after the current seal (3817
checks, P11-0001..P11-3817), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, zero dependencies, std only, every
file under 800 lines. The label is non-sequential so this
front cannot collide with the analysis slices running in
parallel; numbering is assigned at integration. Scope is
`smpl_tables_blob.rs` plus the `tables.proto` wire shape:
- Zlib inflate of the embedded blob under the oracle
  4 MiB cap, through `std.compress.deflate`.
- Protobuf wire reader: varint, length-delimited, 32-bit
  and 64-bit fields, unknown-field skip, packed repeated
  uint32/sint32/float, truncated and malformed rejection.
- Decoders for `LsfSeed`, `PitchSeed`, `CcSeed` into the
  sealed seed structs, and `HeapWindow` regions plus the
  four table-base pointers.
Packed f32 widens to f64 exactly; byte, integer and
pointer fields are exact.

Declared out, honestly: the embedded `.bin` payloads
themselves (callers pass the compressed bytes), the
JSON-dump generator, `analysis.rs`, decoder/encoder
orchestration, and bit-exact MLow encode/decode of real
frames. This slice does not close parcel 11.
## 2026-12-25 Parcel 11 slice 11tb sealed: 14 checks appended

Slice 11tb sealed append-only after P11-3817: 14 checks
(P11-3818..P11-3831), parcel 11 total 3831, overall sealed
total 14081. Tables blob load (zlib inflate under the
4 MiB cap plus the tables.proto decoders for LsfSeed,
PitchSeed, CcSeed and HeapWindow) is sealed against the
independent model in `oracle/models_11tb.py`; byte,
integer and widened-float values are exact. Embedded
payloads, analysis candidates, orchestration and
live-call proof stay declared out. Parcel 11 remains open.
## 2026-12-25 Parcel 11 slice 11ag declared: MLow encoder entropy and shell

Slice 11ag appends to parcel 11 after the 11tb seal (3831
checks, P11-0001..P11-3831), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, zero dependencies, std only, every
file under 800 lines. Scope is `encode.rs` production
code:
- `encode_smpl_lsf`, `encode_smpl_pulses` with split
  recursion, `encode_smpl_gains`, `encode_smpl_pitch`
  (HR path; LR heap-window variant declared out).
- `encode_smpl_frame_into` over explicit table bundles.
- `MlowEncoder` shell: frame-length validation,
  sanitize/clamp, i16 normalization, reset.
Bytes and indices are exact.

Declared out, honestly: decoder orchestration, LR pitch
heap window, and bit-exact MLow encode/decode of real
frames. This slice does not close parcel 11.
## 2026-12-25 Parcel 11 slice 11ag sealed: 14 checks appended

Slice 11ag sealed append-only after P11-3831: 14 checks
(P11-3832..P11-3845), parcel 11 total 3845, overall sealed
total 14095. Encoder entropy and shell are sealed
against the independent model in `oracle/models_11ag.py`;
bytes are exact. Decoder orchestration and live-call
proof stay declared out. Parcel 11 remains open.
## 2026-12-25 Parcel 11 slice 11ah declared: MLow decoder orchestration

Slice 11ah appends to parcel 11 after the 11ag seal (3845
checks, P11-0001..P11-3845), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, zero dependencies, std only, every
file under 800 lines. Scope is `decoder.rs` production
code plus the gains decode it calls:
- `decode_smpl_gains` over explicit CC tables.
- `MlowDecoder`: RED strip, multiframe routing, TOC
  routing (std-opus escape, SID, operating-point guard),
  active-frame decode chaining LSF/pulses/pitch-or-gains/
  CELP synthesis, endpoint check with state rollback,
  harmonic postfilter, frame report and counters.
Table bundles are explicit inputs. Float paths ride in
f64 where the oracle uses f32, so sealed float checks
carry a named tolerance; counts and routing are exact.

Declared out, honestly: bit-exact MLow encode/decode of
real frames and live-call proof. This slice does not
close parcel 11.

Parcel 11 slice 11ah sealed at 14 appended checks
(P11-3846..P11-3859; parcel 11 total 3859). Decoder
orchestration: RED/multiframe/TOC routing, active-frame
decode chain, endpoint rollback, harmonic postfilter,
frame report. LR pitch heap window and bit-exact real
frames stay out.

Parcel 11 slice 11ai declared: LR pitch heap-window
encode (`encode_smpl_pitch` p6!=0 branch). Gain/filter
CDF rows and ACB weights read through the explicit
`SmplMem` heap window (`cdf_at`/`i16` at the oracle
addresses); lag wire unchanged. Oracle pin
162a04aa152007cdb9f7fe817dfd8aa6381cc9d2, read not
executed. Blood 0.0.22, zero dependencies, files under
800 lines. Bit-exact real frames stay out.

Parcel 11 slice 11ai sealed at 14 appended checks
(P11-3860..P11-3873; parcel 11 total 3873). LR pitch
heap-window encode through the explicit SmplMem window.
Bit-exact real frames stay out.

## 2026-12-25 Parcel 11 slice 11aj declared: MLow synth selection

Slice 11aj appends to parcel 11 after the 11ai seal (3873
checks, P11-0001..P11-3873), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, zero dependencies, std only, every
file under 800 lines. The synth bundle was collapsed to one
selection; this restores the oracle indexing:
- `smpl_synth_select` over the full LSF-seed synth build:
  valtables[stage1][config][grid], centroids and matrices
  [stage1][grid], min_spacing[stage1], grid16 base inverted
  by stage1, grid16 alpha[stage1], grid16 matrices
  [stage1][config].
- Analysis and decode bundles carry the full build;
  quantize, candidate commit and decoder select per
  internal frame. Silent lens read valtables[0][0][0].
- `smpl_synth_full_from_selected` replicates a selected
  view for synthetic fixtures, preserving sealed behavior.

Declared out, honestly: embedded table payloads and
bit-exact MLow encode/decode of real frames. This slice
does not close parcel 11.

Parcel 11 slice 11aj sealed at 14 appended checks
(P11-3874..P11-3887; parcel 11 total 3887). Synth
selection over the full LSF-seed build, per internal frame
in analysis and decode. Embedded payloads and bit-exact
real frames stay out.

## 2026-12-25 Parcel 11 slice 11ak declared: MLow embedded tables

Slice 11ak appends to parcel 11 after the 11aj seal (3887
checks, P11-0001..P11-3887), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, zero dependencies, std only, every
file under 800 lines. Scope is the embedded `.bin`
payloads plus real-table assembly:
- `lsf_seed.bin` (30359 B), `pitch_seed.bin` (2362 B) and
  `cc_seed.bin` (2150 B) embedded verbatim as byte chunks,
  with length and FNV-1a digest checks.
- Loaders inflate and decode each seed through the sealed
  blob path, then build LSF/CC/pitch tables, the contour
  window, heap window, encode bundle and decode bundle
  with the oracle indexing.

Declared out, honestly: bit-exact MLow encode/decode of
real frames and live-call proof. This slice does not
close parcel 11.

Parcel 11 slice 11ak sealed at 14 appended checks
(P11-3888..P11-3901; parcel 11 total 3901). Embedded
lsf/pitch/cc seed payloads and real encode/decode bundle
assembly. Bit-exact real frames stay out.

## 2026-12-25 Parcel 11 slice 11al declared: MLow real frames

Slice 11al appends to parcel 11 after the 11ak seal (3901
checks, P11-0001..P11-3901), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, zero dependencies, std only, every
file under 800 lines. Scope is real-frame proof over the
embedded tables:
- Captured active frames from the oracle pitch/LSF vectors
  decode internal frame 0 with exact stage1/grid/extra,
  gain/filt indices, lag and contour.
- The same frames decode end to end through the decoder
  orchestration: 960 samples, decoded report, nonzero RMS.
- Real-table encode of a tone frame round-trips through
  the real-table decoder with a decoded report.

Declared out, honestly: sample-exact PCM against the
reference decode and live-call proof. This slice does not
close parcel 11.

Parcel 11 slice 11al sealed at 14 appended checks
(P11-3902..P11-3915; parcel 11 total 3915). Captured
frames decode with exact LSF/pitch parameters over the
embedded tables; tone roundtrip decoded. Sample-exact PCM,
silence-encode performance and live proof stay out.

## 2026-12-25 Parcel 11 slice 11am declared: MLow codec shells

Slice 11am appends to parcel 11 after the 11al seal (3915
checks, P11-0001..P11-3915), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, zero dependencies, std only, every
file under 800 lines. Scope is the cached-table codec
shells mirroring the oracle encoder/decoder constructors:
- Encoder and decoder shells load the embedded tables once
  and reuse them across frames, with reset.
- Digital silence settles to the inactive TOC and speech
  after silence decodes without desync through the shells.

Declared out, honestly: sample-exact PCM against the
reference decode and live-call proof. This slice does not
close parcel 11.

Parcel 11 slice 11am sealed at 14 appended checks
(P11-3916..P11-3929; parcel 11 total 3929). Cached-table
encoder/decoder shells; silence settles inactive and
speech after silence decodes in candidate tests.
Sample-exact PCM and live proof stay out.

## 2026-12-25 Parcel 11 slice 11an declared: MLow PCM quality

Slice 11an appends to parcel 11 after the 11am seal (3929
checks, P11-0001..P11-3929), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, zero dependencies, std only, every
file under 800 lines. Scope is decoder PCM quality against
the oracle reference decode, with the oracle harness
thresholds:
- Captured frame decode correlates with the reference
  segment above 0.55 at the best small delay.
- RMS stays within the oracle 0.4..2.2 reference band.

Declared out, honestly: sample-exact PCM (the oracle
harness itself is correlation-based) and live-call proof.
This slice does not close parcel 11.

Parcel 11 slice 11an sealed at 14 appended checks
(P11-3930..P11-3943; parcel 11 total 3943). Captured-frame
PCM correlates with the reference decode above the oracle
threshold and RMS stays in band. Sample-exact PCM and
live proof stay out.

## 2026-12-25 Parcel 11 slice 11ao declared: MLow diag params

Slice 11ao appends to parcel 11 after the 11an seal (3943
checks, P11-0001..P11-3943), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, zero dependencies, std only, every
file under 800 lines. Scope is the oracle diagnostic
parameter decode over the inbound capture:
- Per-subframe snapshot keyed by packet/frame/subframe:
  voiced flag, nrgres_dbq_q14 and fcbg_idx, with LSF state
  threaded across packets and inactive/SID/std-Opus
  packets skipped.
- Exact match against the reference parameter dump under
  the oracle match rules: voiced always, unvoiced
  nrgres_dbq_q14 always, fcbg_idx where pulses exist.

Declared out, honestly: sample-exact PCM and live-call
proof. This slice does not close parcel 11.

Parcel 11 slice 11ao sealed at 14 appended checks
(P11-3944..P11-3957; parcel 11 total 3957). Diagnostic
parameter decode matches 144 reference dump records
exactly under the oracle rules; inactive packet 66 is
skipped as in the oracle. Sample-exact PCM and live
proof stay out.

## 2026-12-25 Parcel 11 slice 11ap declared: MLow wire params

Slice 11ap appends to parcel 11 after the 11ao seal (3957
checks, P11-0001..P11-3957), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, zero dependencies, std only, every
file under 800 lines. Scope is every wire parameter of
the shipped-wasm stream:
- All 110 packets decode three internal frames each with
  LSF state threaded, inactive packets included.
- LSF indices, interpolation, pulse positions and counts,
  ACB/FCB gain indices, energy Q14, pitch lags, contour
  and the full range-decoder state match the reference
  records exactly, FCB where pulses exist.

Declared out, honestly: sample-exact PCM and live-call
proof. This slice does not close parcel 11.

Parcel 11 slice 11ap sealed at 14 appended checks
(P11-3958..P11-3971; parcel 11 total 3971). All 330
internal frames match the shipped-wasm wire records
exactly under the oracle branch rules, range state
included. Sample-exact PCM and live proof stay out.

## 2026-12-25 Parcel 11 slice 11aq declared: MLow capture quality

Slice 11aq appends to parcel 11 after the 11ap seal (3971
checks, P11-0001..P11-3971), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, zero dependencies, std only, every
file under 800 lines. Scope is the full inbound capture
decoded as one sequence through the decoder shell:
- Output length matches the reference decode exactly.
- RMS, near-zero gap fraction and Goertzel band ratios
  stay inside the oracle quality thresholds.
- Per-packet RMS envelope tracks the reference envelope.

Declared out, honestly: sample-exact PCM and live-call
proof. This slice does not close parcel 11.

Parcel 11 slice 11aq sealed at 14 appended checks
(P11-3972..P11-3985; parcel 11 total 3985). Full
capture decodes as one sequence inside the oracle
quality bands with envelope correlation above 0.8.
Sample-exact PCM and live proof stay out.

## 2026-12-25 Parcel 11 slice 11ar declared: MLow stream quality

Slice 11ar appends to parcel 11 after the 11aq seal (3985
checks, P11-0001..P11-3985), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, zero dependencies, std only, every
file under 800 lines. Scope is the shipped-engine streams
decoded as sequences through one decoder shell:
- Low-rate stream: length exact, lag-0 correlation above
  0.999 and level inside 0.97..1.03 against its reference.
- 120 ms stream: length exact, correlation above 0.95.
- Rate-switch stream: whole-stream and both switch
  windows above 0.999 with level inside the band.

Declared out, honestly: sample-exact PCM and live-call
proof. This slice does not close parcel 11.

Parcel 11 slice 11ar sealed at 14 appended checks
(P11-3986..P11-3999; parcel 11 total 3999). Low-rate
and rate-switch streams correlate above 0.999 with
level in band; 120 ms above 0.95. Sample-exact PCM
and live proof stay out.

## 2026-12-25 Parcel 11 slice 11as declared: MLow PCM diff budget

Slice 11as appends to parcel 11 after the 11ar seal (3999
checks, P11-0001..P11-3999), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, zero dependencies, std only, every
file under 800 lines. Scope is the per-sample PCM error
budget against the shipped-engine reference decode, the
step from correlation bands toward sample-exact PCM:
- Low-rate, 120 ms and rate-switch streams decoded as
  sequences through one decoder shell.
- Max/mean/RMS absolute error in s16 LSB, plus the exact
  and within-1-LSB sample fractions after rounding the
  candidate output to s16, each sealed inside a measured
  bound with headroom.

Declared out, honestly: sample-exact PCM itself (the
candidate float path rides in f64 where the oracle uses
f32, so a nonzero LSB budget remains) and live-call
proof. This slice does not close parcel 11.

Parcel 11 slice 11as sealed at 14 appended checks
(P11-4000..P11-4013; parcel 11 total 4013). Per-sample
PCM error budget sealed in s16 LSB: mean error tens of
LSB, exact-sample fraction under a tenth. Sample-exact
PCM and live proof stay out.

## 2026-12-25 Parcel 11 slice 11at declared: transport loopback interop

Slice 11at appends to parcel 11 after the 11as seal (4013
checks, P11-0001..P11-4013), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, zero dependencies, std only, every
file under 800 lines. Scope is the transport stack over
real UDP loopback sockets on 127.0.0.1, one datagram per
flight, instead of in-memory byte passing:
- DTLS client/server handshake pumped flight by flight
  over a socket pair until both endpoints establish,
  then application data both ways over the same sockets.
- ICE binding request/success, TURN channel-data and an
  SCTP packet each round-tripped whole over UDP loopback
  and parsed back with integrity checks.

Declared out, honestly: interop against an external peer
(rtc-dtls, a browser, a live TURN/STUN server or relay)
and live-call proof. Loopback proves the candidate stack
against real sockets, not against a third party. This
slice does not close parcel 11.

Parcel 11 slice 11at sealed at 14 appended checks
(P11-4014..P11-4027; parcel 11 total 4027). DTLS
handshake and app data, ICE, TURN and SCTP over real
UDP loopback sockets; bind-refusing hosts report
blocked, CI runs the real path. External-peer interop
and live proof stay out.

## 2026-12-25 Parcel 10 slice 10p declared: SQLite WAL and migration registry

Slice 10p appends to parcel 10 after the 10o seal (4448
checks, P10-001..P10-4448), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, std and official packages only,
every file under 800 lines. Scope is the WAL and
migration-registry layer of the SQLite store:
- Per-connection pragmas in oracle order and set:
  busy_timeout, synchronous, cache_size, temp_store,
  foreign_keys, journal_size_limit 32 MiB.
- `PRAGMA journal_mode = WAL` on open, before schema,
  with the mode actually in effect readable back from a
  real database file.
- Reader-pool decline decision mirroring the oracle:
  readers only under WAL, never under shared cache,
  with the oracle decline reasons.
- The 42-migration registry (version and name, oracle
  order) with pending-migration computation against an
  applied-version set, the `run_pending` filter shape.

Declared out, honestly: applying the migration SQL
bodies over historical databases, the remaining store
tables, a real reader pool, packed prekeys, and live
socket reuse and client orchestration tasks. This slice
does not close parcel 10.

## 2026-12-25 Parcel 10 slice 10p sealed: 31 checks appended

Slice 10p is sealed append-only after P10-4448: 31 checks
(P10-4449..P10-4479, parcel total 4479), computed by
`contract/sealed/parcel10/oracle/seal_10p.py` from an
independent Python model of the oracle WAL setup and
migration registry. Delivered: oracle pragma order,
journal_mode WAL on open read back from a real file and
persisting across reopen, reader-pool decline decision,
shared-cache detection, 42-migration registry and pending
filter. Engine limit recorded: pkg/bsqlite rejects
temp_store and journal_size_limit, so the applied pragma
set skips exactly those two. Declared out: applying
migration SQL, remaining store tables, real reader pool,
packed prekeys, live socket reuse and client
orchestration tasks.

## 2026-12-26 Parcel 10 slice 10q declared: applying migrations

Slice 10q appends to parcel 10 after the 10p seal (4479
checks, P10-001..P10-4479), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, std and official packages only,
every file under 800 lines. Scope is applying the
migration SQL bodies, the step 10p declared out:
- The 42 oracle `up.sql` bodies embedded verbatim as
  statement lists, in registry order.
- Ledger setup and read in oracle shape:
  `__diesel_schema_migrations` created if absent,
  applied versions read back ordered by version desc.
- `run_pending`: pending migrations applied in registry
  order, each in its own transaction with its ledger
  insert, a failure rolling that migration back and
  surfacing as a migration store error naming it.
- Store open runs pending migrations after pragmas and
  WAL, like the oracle, so a fresh file lands on the
  full oracle schema and reopening applies nothing.

Declared out, honestly: down migrations, a real reader
pool, packed prekeys, live socket reuse and client
orchestration tasks, and upgrading candidate files
written before this slice without a ledger (the oracle
only ever opens ledgered files). This slice does not
close parcel 10.

Parcel 10 slice 10q sealed at 49 appended checks
(P10-4480..P10-4528; parcel 10 total 4528). Fresh file
applies all 42 migrations onto the full oracle schema,
reopen applies nothing, store open migrates and the
batch roundtrip still works under WAL. Down migrations,
reader pool and packed prekeys stay out.

## 2026-12-26 Parcel 10 slice 10r declared: packed prekeys in SQLite

Slice 10r appends to parcel 10 after the 10q seal (4528
checks, P10-001..P10-4528), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, std and official packages only,
every file under 800 lines. Scope is the packed-prekey
store path 10o/10p/10q declared out, plus the singular
prekey operations beside it:
- `store_packed_prekeys`: a packed batch expands to its
  present records at their ids (removed slots skipped)
  and upserts transactionally with the uploaded flag,
  the oracle `upsert_prekey_batch` shape.
- Singular `store_prekey` upsert and `remove_prekey`
  delete, device-scoped, wrapped-i32 ids as in 10o.

Declared out, honestly: down migrations, a real reader
pool, kyber prekey rows, live socket reuse and client
orchestration tasks. This slice does not close parcel 10.

Parcel 10 slice 10r sealed at 9 appended checks
(P10-4529..P10-4537; parcel 10 total 4537). Packed
batches persist present records at their ids with
removed slots skipped, singular store/remove beside
them. Down migrations, reader pool and kyber rows
stay out.

## 2026-12-26 Parcel 10 slice 10s declared: kyber prekeys in SQLite

Slice 10s appends to parcel 10 after the 10r seal (4537
checks, P10-001..P10-4537), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, std and official packages only,
every file under 800 lines. Scope is the kyber prekey
store surface over the migrated kyber tables:
- Store rows transactionally: insert-or-nothing, a resent
  identical record is a no-op, a different record under
  an in-use id fails InvalidConfig and rolls back, the
  uploaded flag always lands false.
- Load one row, mark uploaded and remove by id set,
  latest last-resort row by created_at desc, id desc
  filtered on uploaded.
- Reserve id ranges over kyber_state with the oracle
  wrap at the 2^24-1 limit and size validation, set-plan
  load/store, and the pq-migrated flag load/store with
  its classic-clear shape.

Declared out, honestly: down migrations, a real reader
pool, live socket reuse and client orchestration tasks.
This slice does not close parcel 10.

Parcel 10 slice 10s sealed at 7 appended checks
(P10-4538..P10-4544; parcel 10 total 4544). Kyber rows
and state over the migrated tables, reservation wrapping
at the id limit. Down migrations and reader pool stay
out.

## 2026-12-26 Parcel 10 slice 10t declared: tc tokens in SQLite

Slice 10t appends to parcel 10 after the 10s seal (4544
checks, P10-001..P10-4544), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, std and official packages only,
every file under 800 lines. Scope is the tc_tokens store
surface over the migrated table:
- Get one and get many in request order (absent and
  duplicate jids preserved), put upsert, delete, and all
  jids, device-scoped.
- Delete expired only when the received token is
  empty-or-expired and the sender bucket is
  null-or-expired, returning the deleted count.
- Store received with the oracle guard: a sender-only
  placeholder accepts the first real token at any
  timestamp, otherwise only a not-older timestamp
  replaces, and sender_timestamp is never touched.
- Touch sender timestamp advance-only, inserting the
  empty-token placeholder when absent.
Wall-clock stamps (updated_at) are explicit inputs, like
the kyber created_at stamps in 10s.

Declared out, honestly: down migrations, a real reader
pool, the remaining store tables, live socket reuse and
client orchestration tasks. This slice does not close
parcel 10.

Parcel 10 slice 10t sealed at 6 appended checks
(P10-4545..P10-4550; parcel 10 total 4550). Tc token
rows over the migrated table, received guard and
advance-only sender touch. Down migrations and reader
pool stay out.

## 2026-12-26 Parcel 10 slice 10u declared: msg secrets in SQLite

Slice 10u appends to parcel 10 after the 10t seal (4550
checks, P10-001..P10-4550), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, std and official packages only,
every file under 800 lines. Scope is the msg_secrets
store surface over the migrated table:
- Put a batch transactionally, returning the stored
  count; an empty batch stores nothing and returns 0.
  On conflict the secret replaces, expiry merges with
  zero meaning forever (either side zero stays zero,
  otherwise the later deadline wins), and message_ts
  only advances.
- Get the stored secret by chat, sender and message id,
  device-scoped: message_ts 0 reads as absent, a blob
  that is not 32 bytes fails InvalidMessageSecret.
- Delete expired rows (expires_at non-zero and at or
  before the cutoff), returning the deleted count.

Declared out, honestly: down migrations, a real reader
pool, the remaining store tables, live socket reuse and
client orchestration tasks. This slice does not close
parcel 10.

Parcel 10 slice 10u sealed at 5 appended checks
(P10-4551..P10-4555; parcel 10 total 4555). Msg secret
rows over the migrated table with forever-expiry merge.
Down migrations and reader pool stay out.

## 2026-12-26 Parcel 10 slice 10v declared: lid mappings and base keys in SQLite

Slice 10v appends to parcel 10 after the 10u seal (4555
checks, P10-001..P10-4555), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, std and official packages only,
every file under 800 lines. Scope is the lid_pn_mapping
and base_keys store surfaces over the migrated tables:
- Ensure the device row the lid table foreign-keys to
  (fresh empty row, conflict is a no-op); the full device
  save/load surface stays out.
- Put lid mappings transactionally (empty batch is a
  no-op); on conflict phone, learning source and
  updated_at replace while created_at is preserved.
- Get by lid, get by phone newest updated_at first, and
  get all, device-scoped.
- Save a base key (conflict replaces only the key,
  created_at preserved), has-same check, delete, and
  delete expired by created_at before the cutoff cast
  to i32, returning the deleted count. The created_at
  wall-clock stamp is an explicit input.

Declared out, honestly: down migrations, a real reader
pool, the remaining store tables, live socket reuse and
client orchestration tasks. This slice does not close
parcel 10.

Parcel 10 slice 10v sealed at 4 appended checks
(P10-4556..P10-4559; parcel 10 total 4559). Lid mapping
and base key rows over the migrated tables. Down
migrations and reader pool stay out.

## 2026-12-26 Parcel 10 slice 10v declared: live host orchestration

Slice 10v appends to parcel 10 after the 10u seal (4555
checks, P10-001..P10-4555), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, std and official packages only,
every file under 800 lines. Scope is the live host-side
orchestration earlier slices declared out:
- Live HTTP socket reuse: a pooled `HttpClient` layer
  over real plain and TLS connections, keep-alive wire
  mode, reuse only after a cleanly framed response with
  no `Connection: close`, the slice 10n pool bounds
  (3 idle, 2 per host, lazy 15 s expiry), and one fresh
  redial when a reused connection fails before any
  response byte arrives.
- Client orchestration task: a `HostHandler` capability
  (`needs`/`fails`) and a bounded frame pump over a live
  socket using the 3-byte big-endian transport framing,
  dispatching each frame to the handler and writing
  reply frames back, with stop, clean-EOF, partial-frame
  and deadline outcomes in a typed report.

Declared out, honestly: the noise handshake and session
engines, stanza handler bodies, keepalive ping
scheduling, down migrations, and a real reader pool.
This slice does not close parcel 10.

## 2026-12-26 Parcel 10 slice 10w declared: remaining store tables and reader pool

Slice 10w appends to parcel 10 after the 10v seal (4559
checks, P10-001..P10-4559), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, std and official packages only,
every file under 800 lines. Tc tokens (10t), msg secrets
(10u) and lid-pn/base keys (10v) landed in parallel;
this slice covers what remains of the store tables plus
the real reader pool:
- Reader pool: reader connections beside the writer
  under WAL, the 10p decline decision applied at open,
  bounded checkouts with round-robin slots, reads
  through readers, writes routed to readers refused,
  and the size-zero fallback to the writer path.
- Protocol tables: sender_key_devices get/set/clear/
  delete rows, group_retirement_intents put/get/
  token-clear, and device_registry update (preserve and
  typed account type), get, batch, account types and
  delete over the oracle devices_json shape.
- Message tables: sent_messages store, scheduled store,
  get, atomic take and expired sweep; pending_inbound
  store, get, delete, batch store/delete and expired
  sweep.
- App tables: app_state_keys, app_state_versions and
  app_state_mutation_macs at the blob level,
  link_preview_settings load/save, and the business
  directory blob on the device row with
  replace-if-match.

Declared out, honestly: wasa_active_roots, chat label
entries, the device row provisioning and serialization,
pending-inbound bounded/CAS reads, app-state wire
encode/decode and label/directory commit coupling, down
migrations, live socket reuse and client orchestration
tasks. Reader connections open per checkout like every
candidate store operation; they are not retained between
checkouts, and pkg/bsqlite rejects PRAGMA query_only, so
write refusal is enforced at the reader API layer. This
slice does not close parcel 10.

Parcel 10 slice 10w sealed at 6 appended checks
(P10-4560..P10-4565; parcel 10 total 4565). Reader pool
and the remaining protocol, message and app tables over
the migrated schema. Wasa roots, chat labels and down
migrations stay out.

## 2026-12-26 Parcel 11 slice 11au declared: MLow PCM diff reduction

Slice 11au appends to parcel 11 after the 11at seal (4027
checks, P11-0001..P11-4027), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed, and the shipped-engine reference PCM of slice
11as. Blood 0.0.22, zero dependencies, std only, every
file under 800 lines. Scope is reducing the per-sample
PCM error budget sealed in 11as, attacking its measured
cause instead of relaxing bounds:

- The error is rate-dependent: high-rate segments decode
  at level 1.000 with mean error ~27 s16 LSB, low-rate
  segments at level 1.017 with mean error 53.5 LSB. The
  low-rate-only pitch sharpening reuses the oracle
  encoder coefficient 0.9881 and over-sharpens against
  the shipped decoder; the coefficient measured on the
  reference streams is 0.945 (0.94 and 0.95 measure
  worse), taking low-rate level to 1.002 and mean error
  to 32.9 LSB, switch mean error 36.5 to 27.6 LSB.
- Rounding synthesis state to the f32 precision the
  oracle stores was measured first: alone it moves 57
  of 105600 low-rate samples by ~1 LSB, so
  f64-versus-f32 arithmetic is not the cause of the
  remaining budget. It is kept only at the decoder
  excitation and output boundary; internal f64 paths
  pinned by earlier sealed checks stay as sealed.
- The diff budget is resealed tighter than 11as on the
  streams the correction touches, plus the switch
  low-rate segment mean as its own check.

Declared out, honestly: sample-exact PCM itself (mean
error stays tens of LSB from excitation fine structure
the oracle algorithm does not reproduce against the
shipped engine; max error 3676 LSB on the low-rate
stream) and live-call proof. This slice does not close
parcel 11.

Parcel 11 slice 11au sealed at 14 appended checks
(P11-4028..P11-4041; parcel 11 total 4041). Low-rate
mean PCM error 53.5 to 32.9 s16 LSB and level 1.017 to
1.002 from the shipped-measured pitch-sharpening
coefficient; switch mean 36.5 to 27.6 LSB; 120 ms
unchanged. Sample-exact PCM and live proof stay out.

## 2026-12-26 Parcel 10 slice 10x declared: live host orchestration

Slice 10x appends to parcel 10 after the 10w seal (4565
checks, P10-001..P10-4565), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, std and official packages only,
every file under 800 lines. Scope is the live host-side
orchestration earlier slices declared out:
- Live HTTP socket reuse: a pooled `HttpClient` layer
  over real plain and TLS connections, keep-alive wire
  mode, reuse only after a cleanly framed response with
  no `Connection: close`, the slice 10n pool bounds
  (3 idle, 2 per host, lazy 15 s expiry), and one fresh
  redial when a reused connection fails before any
  response byte arrives.
- Client orchestration task: a `HostHandler` capability
  (`needs`/`fails`) and a bounded frame pump over a live
  socket using the 3-byte big-endian transport framing,
  dispatching each frame to the handler and writing
  reply frames back, with stop, clean-EOF, partial-frame
  and deadline outcomes in a typed report.

Declared out, honestly: the noise handshake and session
engines, stanza handler bodies, keepalive ping
scheduling, down migrations, wasa roots and chat labels.
This slice does not close parcel 10.

Parcel 10 slice 10x sealed at 7 appended checks
(P10-4566..P10-4572; parcel 10 total 4572). Pooled live
HTTP reuse with stale redial and the HostHandler frame
pump over loopback sockets. Noise session, stanza
handlers and keepalive scheduling stay out.

## 2026-12-26 Parcel 11 slice 11av declared: external DTLS peer interop

Slice 11av appends to parcel 11 after the 11au seal (4041
checks, P11-0001..P11-4041), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, zero dependencies in the repo, std
only, every file under 800 lines. Scope is DTLS interop
against an independent peer instead of Blood-to-Blood
loopback:
- A connected-UDP peer pump for the DTLS endpoint, client
  and server, accumulating datagrams into a flight and
  reassembling fragmented handshake messages before the
  endpoint sees them, with a flight size cap.
- Handshake shapes an external peer actually sends: a
  server flight without CertificateRequest, and a client
  flight with an empty Certificate and no
  CertificateVerify.
- The sealed runner drives OpenSSL `s_server`/`s_client`
  (DTLS 1.2, ECDHE-ECDSA-AES128-GCM-SHA256, use_srtp) as
  the independent peer oracle over 127.0.0.1. OpenSSL is a
  test oracle only, never a repo dependency; if it is
  absent the runner fails rather than skipping.
- RFC 5769 STUN sample request/response vectors and the
  CRC-32c check value as independent wire vectors.

Declared out, honestly: browser/rtc-dtls interop, a live
TURN/STUN server or relay, SCTP against an external stack,
and live-call proof. This slice does not close parcel 11.

Parcel 11 slice 11av sealed at 14 appended checks
(P11-4042..P11-4055; parcel 11 total 4055). External
DTLS peer interop against OpenSSL both ways, flight
accumulation and fragment reassembly, RFC 5769 STUN
vectors. The explicit-nonce AAD and renegotiation_info
shapes now match an external peer. Browser/rtc-dtls and
live relay stay out.

## 2026-12-26 Parcel 10 slice 10y declared: live streaming download

Slice 10y appends to parcel 10 after the 10x seal (4572
checks, P10-001..P10-4572), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, std and official packages only,
every file under 800 lines. Slice 10x landed live socket
reuse; this slice adds the live half of the slice 10n
streaming model over that pooled transport:

- A live streaming layer (`HttpStream.Live`) sharing the
  pooled transport's idle pool cell and configuration:
  GET only with the oracle refusal message, body bytes
  drained from the decoder as they arrive in bounded
  chunks, and the shared body cap reading as EOF with
  truncation instead of an error or an unbounded sink.
- Checkin under reuse rules at least as strict as the
  pooled layer: fully consumed length, chunked or
  no-body framing, no close token, HTTP/1.0 only with
  keep-alive, no truncation, no leftover bytes and no
  EOF completion; anything else closes the connection.
  A stale pooled connection that fails before any
  response head retries once on a fresh dial, like the
  pooled execute path.
- The pooled layer reports streaming support now that
  the live streaming layer exists over its pool.

Declared out, honestly: down migrations, wasa roots,
chat labels, keepalive ping scheduling and stanza
handler bodies. This slice does not close parcel 10.

Parcel 10 slice 10y sealed at 10 appended checks
(P10-4573..P10-4582; parcel 10 total 4582). Live
streaming chunks, pooled reuse both ways, cap-as-EOF,
error truncation, close-delimited, stale retry, interim
head and method gate over loopback; TLS streaming in
candidate tests. Down migrations stay out.

## 2026-12-26 Parcel 9 slice 9d declared: async sync, persistence, dispatch

Slice 9d appends to parcel 9 after the 9c seal (546 checks,
P9-001..P9-546), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, std only, every file under 800
lines. Scope is the layer `coverage.md` declared out of
parcel 9, disjoint from parcels 10 and 11:

- `AppSyncStore` as a Blood service effect (`needs` /
  `fails { SyncStoreError }`): sync keys with latest-id
  tracking, collection version as `Option` (absent means
  bootstrap, version 0 with a record means synced empty),
  mutation MAC put/get/batch/delete/clear, atomic
  `commit_patch` (removals before additions),
  `commit_snapshot` (clear then insert), version commits,
  and the oracle defaults as derived helpers (batch MAC
  lookup stopping on first error, directory commit
  delegating and dropping directory bytes for backends
  without directory storage, label-commit defaults
  delegating to the plain commits). Directory bytes are
  opaque here: read, compare-and-replace, and atomic
  write with the cursor commit.
- An in-memory backend layer over one shared mutex cell,
  so each commit is one atomic unit, mirroring the
  oracle in-memory semantics.
- The sync-engine state machines: scope admission
  (generation, deadline), batched outcome accounting,
  critical retry plan, retry backoff and budget
  (1s doubling to 1h, 8 attempts, 32 rounds), key-request
  retry timing, bootstrap word, collection retry state
  with rebind/absorb, collection disposition from sync
  errors, snapshot-recovery admission and rollout gate,
  pagination cap, reservation wait, unaccounted answers.
- Ordered dispatch: committed segments queue in commit
  order, dispatch drains head-first through a
  `MutationDispatch` effect, a segment is acked only
  after its dispatch succeeds, a failure stops the drain
  with the head still queued for retry (at-least-once,
  never reordered), and an ordered multi-collection run
  that fails after committing a prefix reports that
  prefix as still owed dispatch, mirroring
  `CommittedMutationsError` / `CommittedPatchListsError`.

Declared out, honestly: label and WASA materialization
and business-directory contents (parcel 10), external
blob downloads, key-request IQ transport, live sockets,
and snapshot recovery transport. Crypto patch processing
stays the sealed 9c processor; this slice persists and
dispatches its processed segments. This slice does not
close parcel 9's transport gaps.

Parcel 9 slice 9d sealed at 14 appended checks
(P9-547..P9-560; parcel 9 total 560). Ordered dispatch
with head-only ack and flaky redelivery, atomic in-memory
persistence, retry budget/backoff and scope/disposition
gates. Label/WASA contents, downloads and live transport
stay out.
## 2026-12-26 Parcel 11 slice 11aw declared: live TURN/STUN relay

Slice 11aw appends to parcel 11 after the 11av seal (4055
checks, P11-0001..P11-4055), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, zero dependencies in the repo, std
only, every file under 800 lines. Slice 11i landed the pure
TURN client codec and 11av the external DTLS peer; this
slice proves the TURN/STUN client live over UDP against an
independent server instead of Blood-to-Blood loopback:

- A live TURN client driver over a connected UDP socket:
  STUN Binding, Allocate with the 401 long-term-credential
  challenge and a 438 stale-nonce retry, CreatePermission,
  ChannelBind, Send/Data indications, ChannelData relay
  both ways, Refresh, Refresh(0) delete and the 437 after
  delete, verifying MESSAGE-INTEGRITY and FINGERPRINT on
  server responses.
- Allocation expiry over the wire: a one-second grant, a
  real wait, then Refresh answered 437.
- The sealed runner hosts a minimal independent TURN/STUN
  server (RFC 5389/8656, Python stdlib, test oracle only,
  never a repo dependency) with a separate peer socket:
  it checks long-term credentials and MESSAGE-INTEGRITY,
  drops peer data arriving before a permission exists
  (consent gate), relays indication and channel data to
  the peer and back, and enforces allocation lifetime.
  If the oracle cannot start the runner fails rather
  than skipping.

Declared out, honestly: SCTP against an external stack,
browser/rtc-dtls interop, PCM sample-exactness, Opus
foreign codec and live-call proof. This slice does not
close parcel 11.

Parcel 11 slice 11aw sealed at 16 appended checks
(P11-4056..P11-4071; parcel 11 total 4071). Live TURN/STUN
relay against the independent server oracle: Binding,
401/438 allocate challenge flow, permission and channel
relay both ways, consent gate, refresh/delete/expiry,
integrity and fingerprint rejection. SCTP against an
external stack, browser interop, PCM sample-exactness,
Opus foreign and live-call proof stay out.
## 2026-12-26 Parcel 10 slice 10z declared: down migrations, wasa roots and chat labels

Slice 10z appends to parcel 10 after the 10y seal (4582
checks, P10-001..P10-4582), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, std and official packages only,
every file under 800 lines. The oracle store only ever
applies upgrades; its down.sql bodies are retained by
the test-only Diesel harness, so this slice ports that
harness surface, plus the two store tables earlier
slices declared out that fit at row level:

- The 42 oracle `down.sql` bodies embedded verbatim as
  statement lists, aligned with the registry like the
  up bodies of slice 10q.
- Revert last, revert one version, and revert down to a
  target version (empty target reverts all), each
  migration in its own transaction with its ledger
  delete, newest first. A failing down rolls that
  migration back, leaves its ledger row, and surfaces
  as a migration store error naming it; migrations
  already reverted in the same call stay reverted, the
  Diesel harness shape. Reverting what is not applied
  is a no-op, and an applied version outside the
  registry fails before anything is reverted.
- wasa_active_roots at row level: load, upsert and
  delete the oracle columns device-scoped, with the
  partial active-root pair rejected on load like the
  oracle decode. Root state transitions, history JSON
  merge and secret hydration stay out.
- chat_label_entries at row level: the lazy oracle DDL,
  label and membership upserts with the oracle conflict
  rules, delete label, remove membership, exists-aware
  clear, entry listing, and the label_version /
  label_flags projection columns on app_state_versions.
  Label view building and app-state commit coupling
  stay out.

Declared out, honestly: the device row provisioning
and serialization, pending-inbound bounded and CAS
reads, wasa root state transitions and hydration,
chat label views and commit coupling, keepalive ping
scheduling and stanza handler bodies. This slice does
not close parcel 10.

Parcel 10 slice 10z sealed at 57 appended checks
(P10-4583..P10-4639; parcel 10 total 4639). Down bodies
verbatim, revert last/one/down-to with ledger deletes,
failure rollback at the mobile-binding guard, unknown
applied version refused before the walk, wasa root rows
and chat label entries with the projection columns.
Engine limit recorded: pkg/bsqlite rejects CREATE TEMP
TABLE and CREATE TABLE ... AS SELECT, so those two down
shapes translate at execution inside the same
transaction while the sealed bodies stay verbatim.
Device row, pending CAS, wasa transitions and label
views stay out.

## 2026-12-26 Parcel 10 slice 10aa declared: keepalive scheduling and stanza handler bodies

Slice 10aa appends to parcel 10 after the 10z seal (4639
checks, P10-001..P10-4639), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, std only, every file under 800
lines. Scope is the pair earlier slices declared out
together, as one typed state layer each:

- Keepalive ping scheduling whole: the WA Web interval
  (uniform 15-30 s, draw explicit), 20 s response deadline
  and dead-socket watchdog anchored on the first send
  since the last receive (continued sends never push it
  out, a receive at or after the anchor cancels, the
  deadline instant itself is not dead), activity arming
  with stale-anchor re-arm and unauthenticated batches
  never refreshing receive time, connection health
  (recent-activity skip restoring failures, failed-probe
  deadline authorizing watchdog reconnect only for the
  same unanswered anchor, three transient failures
  terminal), maintenance cadence (retention every 12
  ticks, session ~6 h and engine ~1 h at the interval
  midpoint), the pending-waiter probe gate, IQ error
  classification (fatal vs transient, benign teardown
  narrower than fatal), the `w:p` ping spec and pong
  acceptance, RTT-midpoint server-time offset with
  checked arithmetic, the loop tick as typed state
  (shutdown, not-connected and retired-generation exits
  before any maintenance, maintenance and ack-waiter
  sweep before the probe decision, outcome settlement
  with recycle on watchdog or terminal failures), the
  retention cutoff plan (startup subset leaves pending
  inbound alone) and the session-maintenance generation
  gate.
- Stanza handler bodies that are self-contained over the
  stanza node model, with typed dispatch: the router
  fallback table and modeled-tag set, presence (valid
  `from` required, unavailable only on the exact type,
  `last` parsed as seconds), chatstate (typed parse
  errors with self-echo distinguished, activity from the
  first child with the permissive idle fallback, user
  and group sources, event and dispatch projections,
  registration counting), iq (shutdown settles handled,
  server ping owes the exact pong node, late result vs
  unhandled classification), failure (connect-failure
  stanza parse with absence distinct from zero, reason
  taxonomy with logged-out and reconnect predicates,
  event choice including the temporary-ban fit gate),
  stream-error body extraction into the sealed decision
  table, success admission gates (expected disconnect
  and unauthenticated claim) with lid and server-time
  extraction, the required-`from` helper, and a dispatch
  effect with a memory layer recording dispatched events
  so every routed body runs end to end.

Declared out, honestly: message, notification, call and
ib handler bodies (subsystem-scale, their decision cores
sealed in earlier slices), pair IQ handling, success
post-authentication orchestration, sockets, tasks,
timers, entropy and the event bus itself. This slice
does not close parcel 10.

Parcel 10 slice 10aa sealed at 72 appended checks
(P10-4640..P10-4711; parcel 10 total 4711). Keepalive
scheduling whole (interval, watchdog arming and boundary,
health, maintenance cadence, probe gate, error
classification, loop tick settlement, retention plan) and
stanza handler bodies (router, presence, chatstate, iq
pong, connect failure, stream-error extraction, success
admission, typed dispatch through the sink effect).
Message, notification, call and ib bodies stay delegated.
## 2026-12-26 Parcel 11 slice 11ax declared: MLow PCM diff reduction II

Slice 11ax appends to parcel 11 after the 11aw seal (4071
checks, P11-0001..P11-4071), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed, and the shipped-engine reference PCM of slices
11as/11au. Blood 0.0.22, zero dependencies, std only, every
file under 800 lines. Scope is auditing the remaining
per-sample PCM error budget and correcting its measured
class, not relaxing bounds:

- Audit first, by sensitivity measurement on the sealed
  streams: f32 rounding inside the recursive synthesis
  (AR(16), ACB, NLSF-to-LPC) moves no s16 sample; scalar
  ACB/FCB/noise gains, ACB high-boost, harmonic strength
  0.713 and feedback 0.4, pitch sharpening 0.945, lag
  offset and LPC bandwidth all sit at sharp optima, so
  float width and scalar tuning are not the cause. The
  error is fundamental-dominated (150 Hz on the 120 ms
  stream) at ~1.3% relative, plus an unvoiced-onset first
  subframe overshoot that drives the max error.
- The decoder HP postfilter lag aggregation is the class
  that moves every stream: the oracle energy-weighted
  mean of the 8 block lags (sum of squares over sum)
  measures worse than the plain arithmetic mean on all
  three streams (mean error low 32.9 to 32.7, 120 ms
  48.1 to 47.5, switch 27.6 to 27.4 LSB).
- The low-rate voiced excitation tilt smoothing
  0.84/0.16 measures over-smoothed; 0.86/0.14 is better
  on low and switch. A measured high-rate sharpening
  tilt (x + 0.01*(x - prev), 120 ms mean 47.5 to 46.6
  LSB) is not adopted: it breaks the sealed 11ah exact
  decode totals (P11-3853..P11-3855). Both adopted
  corrections stay decoder-gated like the 11au pitch
  sharpening; the shared synthesis path keeps the
  oracle coefficients.
- Combined measured budget: low mean 32.9 to 32.2, rms
  62.2 to 61.1, exact 7.07% to 7.08%; 120 ms mean 48.1
  to 47.5, rms 59.9 to 59.4, exact 1.09% to 1.15%;
  switch mean 27.6 to 27.2, rms 43.7 to 43.1, exact
  8.63% to 8.66%, low segment mean 28.8 to 28.3 LSB.
  The diff budget is resealed tighter than 11au.

Declared out, honestly: sample-exact PCM itself (mean
error stays tens of LSB, exact under 9%, max 3678 LSB on
the low-rate stream from the unvoiced-onset first
subframe; the remaining budget is excitation fine
structure the oracle algorithm does not reproduce
against the shipped engine) and live-call proof. This
slice does not close parcel 11.

Parcel 11 slice 11ax sealed at 14 appended checks
(P11-4072..P11-4085; parcel 11 total 4085). Decoder HP
lag arithmetic mean and low-rate excitation tilt;
mean error low 32.2, 120 ms 47.5, switch 27.2 LSB,
exact under 9%, max 3678 LSB. Sample-exact PCM and
live-call proof stay out.
## 2026-12-26 Parcel 9 slice 9e declared: external blob download, key-request IQ

Slice 9e appends to parcel 9 after the 9d seal (560 checks,
P9-001..P9-560), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, std only, every file under 800
lines. Scope is the transport layer slice 9d declared out,
disjoint from parcels 10 and 11. The whole path is typed
state, not flags: a reference becomes a plan only after
validation, a fetch only through the plan's pinned URLs,
plaintext only after every integrity check, and a key
request only inside its correlation window.

- External blob plan: `ExternalBlobReference` validation
  (media key, direct path, both SHA-256 digests present,
  each key/digest exactly 32 bytes, declared size inside
  the cap) into a typed plan carrying the pinned route
  hosts (default `mmg.whatsapp.net` and
  `mmg-fallback.whatsapp.net`), one signed URL per host
  (direct path resolved against that host only, origin
  change, userinfo, fragment, whitespace and malformed
  escapes refused, `token` query is base64url without
  padding of `file_enc_sha256`, the media-download
  signature), the size cap (declared `file_size_bytes`
  when present, else the slice cap of 64 MiB; a declared
  size over the cap is refused before any fetch) and the
  digests. The plan debug form redacts key and token.
- Blob fetch as a `BlobFetch` service effect (`needs` /
  `fails { BlobTransportError }`): one GET per attempt
  with the plan cap handed to the transport, so an
  oversized body is refused at the transport boundary,
  never buffered whole and then judged. The driver walks
  hosts in plan order under one retry budget (8 attempts,
  backoff 1s doubling to 1h, the slice 9d budget shape;
  `Retry-After` is a floor, capped at 1h): transport
  failure and 5xx move to the next host, 401 refreshes
  the route once per budget then stops, 403/404/410 and
  429/507 stop, other statuses stop. Every attempt,
  delay and host is accounted in a typed report; no
  attempt is spent after the budget or the deadline.
- Integrity before plaintext, in order: body length
  against cap and declared size, `file_enc_sha256`
  constant-time, truncated HMAC-SHA256 MAC (10 bytes)
  over IV and ciphertext with the App State media keys
  (HKDF-SHA256, zero salt, info `WhatsApp App State
  Keys`, 112 bytes: IV, cipher key, MAC key), AES-256-CBC
  decrypt with PKCS#7, then `file_sha256`
  constant-time. Any mismatch is a typed refusal and no
  plaintext escapes. Decoded forms: snapshot plaintext
  as `SyncdSnapshot`, patch plaintext as the mutation
  list, both through the sealed proto decoders.
- Blob cache: keyed by `file_enc_sha256`, stores only
  verified plaintext, TTL expiry on read (expired is a
  miss and evicts), bounded entries and bytes with
  oldest-first eviction, a hit spends no fetch attempt.
  Cache state is one typed value the caller threads.
- Key-request IQ transport: typed request construction
  (IQ node, `w:sync:app:state` namespace, `set`, peer
  device JID, request id, one `key` child per missing
  key id in request order, duplicates collapsed, empty
  request refused), peer finalization (current device
  removed, sorted, deduped, primary fallback, primary
  itself with no peers refused), 24h dedup window, 10s
  per-peer timeout and 10s partial retry (the oracle
  constants), correlation by request id and peer: a
  response for another id or peer, a late response past
  the deadline, and a duplicate response are typed
  refusals that change nothing; error responses classify
  fatal (400/404/405/406) versus retryable with backoff
  floor capped at 1h. Delivery accounting: all peers,
  some peers, or failed-all with the oracle message;
  timed-out peers count as failures. Rotation: a newer
  key id supersedes the pending request (the old id can
  no longer correlate), and keys that arrived drop out
  of the missing set, so a re-request asks only for what
  is still missing.
- Loopback layers for both transports (scripted fetch
  and scripted IQ peer over shared cells) so sealed
  checks exercise the full driver without public network
  or a real account.

Declared out, honestly: live sockets and TLS (parcel 10
host transport), media-conn route refresh itself (the
401 decision is modeled, the refresh IQ is parcel 8/10),
peer-message encryption of the key share, label/WASA
materialization and directory contents (parcel 10), and
snapshot recovery transport. This slice does not close
parcel 9's live-transport gap.

Parcel 9 slice 9e sealed at 16 appended checks
(P9-561..P9-576; parcel 9 total 576). Signed pinned blob
URLs, plan/integrity refusals, budgeted host walk with
Retry-After floor, cache TTL/bounds, key-request node,
dedup, correlation refusals, rotation, dispatch, expiry
and partial retry over scripted loopback. Live sockets,
media-conn refresh and key-share encryption stay out.
## 2026-12-26 Parcel 11 slice 11ay declared: live SCTP association

Slice 11ay appends to parcel 11 after the 11ax seal (4085
checks, P11-0001..P11-4085), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, zero dependencies in the repo, std
only, every file under 800 lines. Slices 11d/11i modeled
the SCTP wire, association, streams and congestion, and
11at looped it back Blood-to-Blood; 11aw declared SCTP
against an external stack out. This slice attacks that
gap instead of PCM sample-exactness: the 11ax audit
measured the remaining PCM budget as excitation fine
structure (mean 27.2-47.5 LSB, exact under 9%), not float
width or scalar tuning, so no honest sample-exact claim
is available there. Kernel SCTP is not available in this
environment or on the CI runner (protocol not supported),
so, following the 11aw pattern, the external peer is an
independent SCTP stack written from RFC 4960/8831/8832
with the Python standard library, hosted by the sealed
runner as a test oracle only, never a repo dependency;
if it cannot start the runner fails rather than skipping.
That is an independent implementation, not usrsctp or a
kernel stack, and the coverage says so.

Scope: a live SCTP client driver over connected UDP (the
encapsulation the oracle's data channel payload rides in,
without the DTLS layer, which 11av already proved against
OpenSSL) driving the sealed wire models end to end:

- Four-way handshake: INIT with verification tag 0,
  INIT-ACK validation (CRC-32c, tag, ports, stream
  negotiation, state cookie), COOKIE-ECHO with the cookie
  verbatim, COOKIE-ACK, Established.
- DATA/SACK both ways with cumulative and gap-block SACKs,
  duplicate TSN reporting and dedup, ordered delivery
  across a reordered echo, unordered delivery, multiple
  streams, pipelined messages, fragmentation and
  reassembly of a large message, DCEP open/ack, string
  and empty PPIs.
- Retransmission on RTO: dropped INIT, COOKIE-ECHO and
  DATA each resent until the peer answers; a bad-CRC
  INIT-ACK rejected and recovered by retransmission.
- HEARTBEAT/HEARTBEAT-ACK with exact information echo,
  graceful shutdown initiated by either side
  (SHUTDOWN/SHUTDOWN-ACK/SHUTDOWN-COMPLETE), ABORT on a
  wrong verification tag (T bit, reflected tag), ABORT
  from the peer on a tampered state cookie, and
  FORWARD-TSN skipping a permanently dropped DATA under
  partial reliability.

Declared out, honestly: usrsctp/kernel/browser SCTP
interop (no such stack is reachable here), SCTP over the
live DTLS association in one flow, multihoming, live
congestion-window behavior (modeled in 11i), RECONFIG
stream reset, PCM sample-exactness, Opus foreign codec
and live-call proof. This slice does not close parcel 11.

Parcel 11 slice 11ay sealed at 21 appended checks
(P11-4086..P11-4106; parcel 11 total 4106). Live SCTP
association against the independent stack oracle:
handshake with HMAC state cookie, DATA/SACK/DCEP,
fragmentation, RTO retransmission, duplicate/reorder
handling, heartbeat, shutdown both ways, ABORT rules,
FORWARD-TSN. usrsctp/kernel/browser interop, PCM
sample-exactness and live-call proof stay out.

## 2026-12-26 Parcel 9 slice 9f declared: label and WASA materialization

Slice 9f appends to parcel 9 after the 9e seal (576
checks, P9-1..P9-576), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, zero dependencies, std only, every
file under 800 lines. Parcel 10 coverage assigns WASA
roots and labels to parcel 9; 10z sealed their sqlite
rows and left transitions and label views out. This slice
closes that materialization gap: the pure state the
`regular` and `regular_high` collections materialize into,
threaded as typed values the caller owns.

Scope:

- WASA root state (`WasaRootState::apply_transition`):
  AppState updates select only explicit ACTIVE entries,
  skip empty and duplicate ids (first wins), choose the
  highest epoch with first entry winning ties, retain
  inactive listed entries, retire omitted ids and
  sender-changed rows, keep retired ids revoked until
  relisted, and reject replayed revisions
  (mutation index before complete at one version) and
  stale epochs; live updates reject empty ids, non-newer
  timestamps, retired ids and known-but-inactive ids,
  and retire the previous sender row on sender change.
  AppState epoch and live timestamp order independently;
  removing the active selection retains ordering state.
  Entry validation from the wire action (missing id or
  secret, empty id, non-32-byte secret skipped; epoch
  defaults to 0; only status ACTIVE selects), ordered
  per-bot revision assignment (last mutation for a bot
  is complete, earlier aliases keep their mutation
  index), `wasa_root_secret` extraction (SET only, bot
  server, non-empty user, device stripped), Muse bot
  identity, message-secret expiry/timestamp merges, and
  the root manager: single resync claim with release on
  no progress, pending-write replay before newer updates,
  cache-only transition when the backend does not support
  durable roots, DB failure counting, and active-root
  resolution refusals (not synced, secret not found,
  missing secret).
- Chat labels (`types/labels.rs`, `extract_label_ops`,
  in-memory label commit): label_edit and label_jid
  extraction from validated SET mutations (deleted flag
  deletes, labeled flag adds or removes membership,
  missing actions and unparsable chat JIDs skipped,
  action timestamp carried), commit application
  (replace or fresh genesis clears, version mismatch
  clears and drops the commit, order_index preserved
  when an upsert omits it, delete cascades memberships),
  custom-label classification (CUSTOM type, legacy
  omission, predefined and Meta AI exclusions), label
  ordering (order_index with none last, numeric ids
  before non-numeric, lexical tie-break), membership
  ordering, and view assembly (uninitialized on missing
  or mismatched version, partial on mac mismatch,
  unbootstrapped or incomplete, synced otherwise;
  custom-only filtering of labels and memberships;
  unparsable membership JIDs dropped), plus view
  lookups (label by id, chats for label, labels for
  chat, synced/verified version, complete-empty).

Declared out, honestly: live sockets and TLS for
appstate sync (parcel 10 host transport), snapshot
recovery transport, media-conn refresh, peer-message
encryption of the key share, sqlite persistence of the
projection (parcel 10, sealed in 10z), the guarded
labels rebuild orchestration and label write-back
mutations (`features/labels.rs` send path), and
directory contents. This slice does not close parcel
9's live-transport gap.

Parcel 9 slice 9f sealed at 16 appended checks
(P9-577..P9-592; parcel 9 total 592). WASA selection,
replay/stale rejection, retirement, live refusals, entry
validation, ordered revisions, manager claim/pending/
resolve, label extraction, commit, mismatch, custom/all
views, view states, ordering and JID parsing. Live
sockets, snapshot recovery transport and label write-back
stay out.

## 2026-12-26 Parcel 10 slice 10ab declared: pending-inbound bounded and CAS in SQLite

Slice 10ab appends to parcel 10 after the 10aa seal (4711
checks, P10-001..P10-4711), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, std and official packages only,
every file under 800 lines. Scope is the pending-inbound
bounded and compare-and-swap surface earlier SQLite slices
declared out, on the oracle `pending_inbound_messages`
rows of slice 10w:

- Bounded read with the oracle CASE shape: length and
  payload from one row snapshot, an oversized blob never
  materializes, a non-BLOB payload is a validation error
  distinct from an oversized one, and the limit is
  inclusive. The record carries the sealed revision.
- Group bounded read: sender bound refused before any
  query, alias discovery over the bounded sender scan
  (128-byte sender cap in SQL, LIMIT 401) and payload
  read in one transaction, reusing the sealed
  `pending_group_sender` rules; the physical spelling is
  returned with the record.
- Replace-if and delete-if as one immediate transaction
  each: current revision read bounded (an oversized or
  non-BLOB current row errors, never conflicts),
  already-replaced is Applied even with a stale expected
  revision, delete has no such shortcut, a revision
  mismatch is Conflict with no write, and an oversized
  replacement is refused before the transaction.
- Insert-batch-if-missing: local-commit gate, oversized
  row refused up front, empty batch Applied, insert
  ON CONFLICT DO NOTHING per row in caller order, an
  existing row with the same revision is Applied, a
  different revision is Conflict, and rows already
  inserted in the batch stay inserted on Conflict (the
  oracle transaction commits).
- Delete-batch-if: declined (none) under a commit
  barrier or below two rows, otherwise one immediate
  transaction deleting only revision-matching rows,
  continuing past conflicts, outcome Conflict if any row
  mismatched, deletions already made stay made.

Insertion timestamps and the commit-barrier state are
explicit inputs, like earlier slices. Declared out,
honestly: the device row provisioning and serialization,
wasa root state transitions and history JSON merge, chat
label views and app-state commit coupling, message,
notification, call and ib handler bodies, leases and
retry/commit-barrier machinery itself. This slice does
not close parcel 10.

Parcel 10 slice 10ab sealed at 17 appended checks
(P10-4712..P10-4728; parcel 10 total 4728). Bounded and
group bounded pending reads, replace-if/delete-if CAS
with the already-replaced shortcut, insert-batch-if-
missing with partial commit on conflict, and
delete-batch-if declined/mixed/applied, all live against
real SQLite. Device row, wasa transitions, label views
and handler bodies stay out.

## 2026-12-26 Parcel 10 slice 10ac declared: wasa root transitions and history JSON in SQLite

Slice 10ac appends to parcel 10 after the 10ab seal (4728
checks, P10-001..P10-4728), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, std and official packages only,
every file under 800 lines. Scope is the wasa root state
transition and history JSON persistence earlier SQLite
slices declared out, on the oracle `wasa_active_roots`
rows of slice 10z. The pure transition and label
materialization sealed in parcel 9 slice 9f are not
re-sealed here; parcel 10 carries the store-side state
types its SQLite surface needs, and the checks pin the
persistence coupling:

- History JSON at the oracle serde shape: `known` map and
  `retired` set in sorted order, `last_app_state` omitted
  when absent, revision progress as `"Complete"` or
  `{"Mutation": index}`. Decode is strict where serde is:
  missing `known`/`retired`, duplicate struct fields,
  wrong value types and malformed JSON are serialization
  errors with the oracle prefix; unknown fields are
  ignored, duplicate map keys keep the last value, and
  retired duplicates collapse.
- Apply one update in one immediate transaction: load and
  decode the row (a partial active pair or bad history
  JSON fails before any write), run the shared transition,
  and on rejection write nothing and hydrate the existing
  state (default when no row) with its stored active
  secret. On acceptance, retire secret rows first, upsert
  listed secrets under the bot chat with zero expiry and
  the caller timestamp under the msg-secret merge rule,
  then upsert the root row with the encoded history.
- Hydrate the active root with its secret: no row reads
  as none, a selected root without a secret row hydrates
  with no secret, and a stored secret that is not 32
  bytes is the oracle serialization error. The SQLite
  backend reports wasa support, unlike the trait default.

Declared out, honestly: chat label views and app-state
commit coupling (the view read needs the hash-state wire
decode), device row provisioning and serialization,
message, notification, call and ib handler bodies, and
retry machinery itself. This slice does not close
parcel 10.

## 2026-12-26 Parcel 10 slice 10ad declared: ib handler body and dirty batch

Slice 10ad appends to parcel 10 after the 10ab seal (4728
checks, P10-001..P10-4728; check numbering taken from the
latest parcel 10 total at seal time, since slice 10ac was
claimed in parallel by the wasa and history front),
against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, std and official packages only,
every file under 800 lines. Scope is the `<ib>` handler
body earlier slices left delegated, plus the dirty-batch
decision core it spawns and a live loopback proof over
the slice 10x host pump framing:

- The info-bulletin child vocabulary with unknown
  fallback, dirty type and bit parsing (invalid timestamp
  refused, unknown types kept verbatim), and the clean
  dirty-bits IQ node (namespace, server address, one
  `clean` child per bit, timestamp only when present;
  an empty batch sends nothing).
- The bulletin body as a typed outcome: dirty children
  missing `type` or with an unusable timestamp are
  skipped with a warning, the dirty-state event is gated
  on a registered handler, groups and newsletter bits
  wait for offline delivery while the rest clean
  immediately, and both batches spawn after the child
  loop, immediate first.
- Edge routing stored only from a non-empty
  `routing_info` child; offline preview counts as
  wrapping i32 with absent or unparseable reading zero,
  the preview event always dispatched and the first
  offline batch spawned only for a positive total;
  offline completion with the two-second device-sync
  flush unless shutdown wins.
- Client expiration: absent `t` is a withdrawal, a
  present unusable `t` is ignored and never clears, the
  sealed decide rule drives command and event, a clear
  with nothing held is silent, and a clear of another
  build's record is silent too.
- Priority-offline-complete is a no-op, thread metadata
  is ignored, tos and recovery-nonce warn once per
  client lifetime through a warned bitmask (the nonce
  value never enters any outcome), unknown children
  warn and are skipped. The handler always claims the
  stanza.
- The dirty-batch decision core: admission on the
  captured sync scope and shutdown signal after the
  offline wait, the timed-out waiting split (newsletter
  cleans now, groups wait for actual completion), groups
  refresh withholding only groups bits on failure, the
  bound clean, and the syncd resync owed after the
  clean with scope rebind, quiet retention when the
  attempt connection retired, and no work for a terminal
  client. Host effects run through a typed `IbHost`
  service with a memory layer; typed dispatch routes
  `ib` to this body instead of delegating.
- Live proof: an independent loopback peer exchanges
  framed clean-dirty IQ and result frames with the
  candidate over a real socket; a peer that never
  answers is a failure, never a skip.

Scope, generation, shutdown, handler presence, held
expiration, version, wall time and batch observations
are explicit inputs, like earlier slices. Declared out,
honestly: message, notification and call handler bodies,
pair IQ and post-authentication orchestration, the
binary stanza codec (parcel 1) under the live frames,
real server or account proof, and the app-state resync
execution itself (parcel 9), whose owed collections and
retention decision are sealed here. This slice does not
close parcel 10.
## 2026-12-26 Parcel 9 slice 9g declared: label write-back and inbound dispatch

Slice 9g appends to parcel 9 after the 9f seal (592
checks, P9-1..P9-592), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, zero dependencies, std only, every
file under 800 lines. Slice 9f materialized the label
projection and left the send path out; this slice closes
the write-back surface of `features/labels.rs` as typed
values the caller owns, plus the inbound dispatch verdict
that hands label mutations to events.

Scope:

- Index construction (`build_action_index`): literal parts
  from the schema registry, caller args filling the
  non-literal parts in order, arg-count refusal naming the
  action, and the JSON array index bytes with serde_json
  string escaping (quotes, backslash, control characters
  as short escapes or \u00XX, non-ASCII kept raw).
- Write mutations, all SET on `regular` at schema version
  3: create/write label (empty id, empty name and unknown
  list_type refused before any encoding, in that order;
  deleted=false always present, optional fields keep
  presence, action timestamp replaced by the caller's
  clock), delete label (deleted=true alone), chat
  association add/remove (labeled flag, removal is the
  same index with labeled=false, never a syncd Remove),
  message association (index tail pinned to "0","0"),
  and the guarded batch (empty batch, empty label id and
  duplicate wire indexes refused in caller order; one
  timestamp for the whole batch; mutations in caller
  order). The SyncActionValue protobuf bytes are exact:
  timestamp field 1, labelEditAction field 14,
  labelAssociationAction field 15, proto2 presence for
  every optional field including zero values, negative
  int32/int64 as ten-byte varints.
- Guard verdicts as pure state: guard capture refusals
  (stale generation vs not connected), ensure-current,
  and write confirmation (Synced only when the follow-up
  sync completed, the guard is still current and the
  verified projection version advanced past the patch
  base version; a failed projection read is pending).
- Inbound dispatch (`dispatch_label_mutation_outcome`):
  label_sublist claimed before the operation gate
  (predefined id parsed as i32, chat JID at index 2,
  Remove deletes without an action, Set needs a present
  subListId including 0, other operations unclaimed),
  non-SET and empty index unclaimed, unknown kinds
  unclaimed, missing label id skipped, label_edit /
  label_jid / label_message event shapes with the legacy
  timestamp rules (absent action timestamp stays absent
  in the event and reads as epoch for the event time;
  unrepresentable values fall back to the dispatch clock;
  representable range is the oracle timestamp conversion),
  missing or empty message id skipped, malformed chat
  JID skipped, missing action malformed.

Declared out, honestly: live sockets and TLS for
appstate sync (parcel 10 host transport), snapshot
recovery transport, media-conn refresh, peer-message
encryption of the key share, the guarded labels rebuild
orchestration (resync transport), sqlite persistence of
the projection (parcel 10), and directory contents. The
patch send itself (encryption, node, ack) stays with the
sync engine and host; this slice proves the mutations
handed to it, not a live account write.

Parcel 9 slice 9g sealed at 16 appended checks
(P9-593..P9-608; parcel 9 total 608). Create/write/delete
and association mutation bytes, refusal order, index
building and escaping, guarded batch, guard/confirmation
verdicts, inbound dispatch for edit/association/message/
sublist, timestamp fallbacks and write-to-dispatch
round-trip. Live sockets, snapshot recovery transport,
guarded rebuild orchestration and directory contents stay
out.

Parcel 10 slice 10ac sealed at 20 appended checks
(P10-4729..P10-4748; parcel 10 total 4748). History JSON
serde shape with strict decode, wasa apply in one
immediate transaction with retire and secret merge,
rejection hydration, and active-secret hydration, live
against real SQLite. Chat label views, device row and
handler bodies stay out.
Parcel 10 slice 10ad sealed at 57 appended checks
(P10-4749..P10-4805; parcel 10 total 4805). Bulletin
vocabulary, dirty parse and clean node, bulletin body
actions, dirty-batch admission/split/withholding/resync
decisions, typed dispatch with host effect, and live
framed clean exchange over loopback with socket reuse
and timeout failure. Message, notification and call
bodies, pair IQ and post-authentication orchestration
stay out.

## 2026-12-26 Parcel 9 slice 9h declared: directory contents

Slice 9h appends to parcel 9 after the 9g seal (608
checks, P9-1..P9-608), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, zero dependencies, std only, every
file under 800 lines. Earlier slices carried the business
directory as opaque bytes through the store commit; this
slice closes the directory contents themselves, from
`features/assignments.rs`, as typed values the caller owns.

Scope:

- Directory model: agents, chat entries with sequence and
  the live-order tag, the sequence counter, the flat
  pending comparison and the never-serialized previous
  comparison. Sorted agents/chats, keys for an agent,
  current owner across an alias pair, forget, and
  announced-owner rank refresh with reciprocal-alias
  retirement.
- Announced merge (`merge_announced`): changed agents
  overlay, a live empty entry never displaces a comparison
  entry, same-owner positions stand, derived entries move
  after surviving comparison entries renumbered into one
  counter space with tags preserved, and a derived clear
  earns the delivery tag only for clears dispatched in
  this process.
- Durable JSON shape, byte-exact: `agents`, `chats`,
  `order`, `sequence`, `pending` in that order, sorted map
  keys, serde_json string escaping, previous never
  written. Strict decode: required `agents`/`chats`,
  defaulted `order`/`sequence`/`pending`, duplicate
  struct fields refused, unknown fields ignored, map
  duplicates last-wins, order rows without a chat dropped,
  chats without an order row at sequence 0, agent fields
  all required with `device_id` nullable, wrong types and
  trailing bytes refused.
- Mutation parse: exactly two index parts and a non-empty
  key; `deviceAgent` remove deletes without an action,
  other operations need a present agent action (name and
  deleted default, device id keeps presence); only SET
  `agentChatAssignment` with an `@` key that parses as a
  JID with a non-empty user, normalized to non-AD form,
  empty device agent id reads as a clear. Action fields
  decode from the SyncActionValue bytes (agent action
  field 27, chat assignment field 35).
- Change application as a pure verdict: agent insert and
  hard removal (comparisons lose the agent too), new-agent
  announcement of stored chats with currency and
  reciprocal-alias retirement, chat assignment and clear
  with verified-alternate retirement, dispatched-clear
  tagged tombstones in comparisons, stored-clear
  comparison forgetting, tombstone retention only for
  lid/pn-family chats without an alternate, sequence
  advance, pending-agent skip, rank refresh only on
  dispatched owner announcements, and the emitted
  DeviceAgentUpdate / ChatAssignmentUpdate events.
- Reads and write: describe (primary push name, is_me),
  sorted agent roster, assigned agent through the alias
  pair, assigned chats with currency, assign refusal for
  a blank agent id, and the exact write mutation (regular,
  version 7, SET, non-AD chat index, chat assignment
  action bytes with caller timestamp).

Declared out, honestly: live sockets and TLS for
appstate sync (parcel 10 host transport), snapshot
recovery transport, media-conn refresh, peer-message
encryption of the key share, the guarded labels rebuild
orchestration, sqlite persistence of the projection
(parcel 10), alias cache resolution itself (reciprocal
proofs are explicit inputs), preparation/publication/
finalization orchestration and leases, and readiness
gating over the live slot. This slice does not close
parcel 9.

Parcel 9 slice 9h sealed at 18 appended checks
(P9-609..P9-626; parcel 9 total 626). Directory JSON
shape and round-trip, strict decode defaults and
refusals, announced merge renumbering, alias currency,
rank refresh, agent/chat parse, pending-agent
announcement, removal, clear tombstones with alternate
and preparation variants, assign/unassign mutation
bytes and blank refusal, roster, assigned chats and
describe variants. Live sockets, snapshot recovery
transport, key-share encryption and preparation/
publication orchestration stay out.

## 2026-12-26 Parcel 10 slice 10ae declared: leases, retry and commit barrier

Slice 10ae appends to parcel 10 after the 10ad seal (4805
checks, P10-001..P10-4805), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, std and official packages only,
every file under 800 lines. Scope is the lease, retry and
commit-barrier machinery earlier SQLite slices declared
out (`PendingInboundLease` in `wacore/src/store/traits.rs`,
`retry_delay`/`with_retry`/`with_read_retry`/
`await_barrier_hook` and the barrier sites in
`storages/sqlite-storage/src/sqlite_store.rs`, and
`SharedSqlite` run/read in `shared.rs`):

- Leases: opaque keepalive identity with its byte-budget
  charge, clone without reacquiring or releasing, release
  freeing the owner only at the last clone, leased payload
  and record carrying bytes before the lease, and the
  owned pending mutation (replace/delete) with its
  operation name and lease extraction per retry attempt.
- Retry: retriable only for the unknown diesel kind whose
  message contains locked or busy (case-insensitive),
  checkout failure as a connection error with no retry,
  other failures as database errors, five retries after
  the first attempt (six attempts, delays 10/20/40/80/160
  ms, warn from the second failure), exhaustion carrying
  the operation, the total attempt count and the last
  cause, permit dropped before each backoff and reacquired
  per attempt, and cancellation during backoff stopping
  further attempts with the permit already released.
- Commit barrier: awaited after a successful write commit
  while the write permit is held (write retry, write
  blocking, shared run, snapshot, and store build after
  migrations), never on reads (read retry, shared read),
  failure wrapped as the post-commit durability barrier
  error inside a database error with the mutation already
  committed, the config builder and sibling/shared
  preservation, and the local-commit gates (insert batch
  support, delete-batch decline) reading the same state.
- Live proof over real SQLite: a barrier failure after a
  real pending-row write leaves the row committed and
  readable, a read never calls the barrier, and a real
  locked database classifies retriable and then succeeds
  after the lock clears. A peer that never answers is a
  failure, never a skip.

Declared out, honestly: the async runtime, semaphore and
blocking-worker plumbing itself (permit and cancellation
are explicit state), connection-init hooks, device row
provisioning and serialization, message, notification
and call handler bodies, and real server or account
proof. This slice does not close parcel 10.
## 2026-12-26 Parcel 9 slice 9i declared: media-conn refresh, snapshot recovery

Slice 9i appends to parcel 9 after the 9h seal (626
checks, P9-1..P9-626), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, zero dependencies, std only, every
file under 800 lines. Earlier slices modeled the 401
route-refresh decision (9e) and snapshot recovery
admission (9d) and declared both transports out; this
slice closes them in parcel 9. Parcel 10 keeps its own
client refresh state and parcel 8 the IQ vocabulary;
parcel 9 restates what it needs standalone, as before.

Scope:

- Media-conn refresh (`src/mediaconn.rs`,
  `wacore/src/iq/mediaconn.rs`, `src/download.rs` auth
  loop): typed connection (auth, route ttl, auth ttl,
  hosts primary-first, fetched-at), effective ttl is the
  earlier of route and auth ttl, expiry is strict
  greater-than, auth error is 401/403 while route refresh
  is 401 only (403/404/410 are terminal for a signed
  reference), throttle is 429/507, one refresh retry.
  Request node is the `w:m` set IQ with an empty
  `media_conn` child; response parse requires the
  `media_conn` child and its auth, ttl defaults to 0,
  unparsable hosts are skipped, hosts sort primary first
  stable. Refresh state is one typed value: a warm cache
  spends no fetch, force bypasses the cache but joins a
  running flight, one leader fetches, waiters take the
  flight outcome (refreshed, shared failure class, or
  cancelled takeover), invalidation fences the flight
  and sequence only when a cache entry was present so
  concurrent refusals share the replacement, an older
  fetch cannot publish over a newer sequence, and a
  retired generation is refused before any fetch. The
  fetch itself is a `MediaConnFetch` service effect with
  a scripted loopback layer recording calls.
- Blob route refresh: download through the cached or
  freshly refreshed route hosts; a 401 invalidates,
  force-refreshes once, re-plans on the new hosts and
  retries inside the same call; a second 401 stops, a
  refresh failure or an empty refreshed route keeps the
  original 401 rejection in the report, and a cache hit
  spends neither fetch nor refresh.
- Snapshot recovery (`wacore/src/appstate_sync.rs`
  recovery registry and `apply_snapshot_recovery`,
  `SyncdSnapshotRecovery` proto): exact proto decode and
  encode (version, collection name, plain-text records,
  collection ltHash), the refusal vocabulary with oracle
  messages, and the request registry as one typed value
  (120s ask window, 900s answer window from the claim,
  generation fence against older senders, claim by id,
  already-answering versus unrequested, end-answer
  releasing only what nothing else answers, take by id
  for undecodable replies).
- Recovery apply: name and version required, stale
  offered version discarded before the ltHash or any
  record is read (held 0 is never stale), ltHash exactly
  128 bytes as given, distinct key ids resolved first in
  record order, last record per (index, key id) wins,
  winner refusals in oracle order (value, action value,
  key id, MAC present and 32 bytes, index present,
  readable non-empty JSON string index), index MAC
  re-derived per record, every mutation SET, the
  still-current gate asked after preparation and again
  before the commit, and the baseline (version, ltHash,
  bootstrapped, not mac-fatal) committed atomically with
  the full MAC set through `AppSyncStore`. Label ops for
  `regular` are extracted and returned to the caller.

Declared out, honestly: live sockets and TLS (parcel 10
host transport), the peer message carrying the recovery
request and reply (encryption and stanza routing stay
with the host; the registry and apply are the transport
state), key-share encryption, guarded labels rebuild
orchestration, directory preparation/publication inside
the recovery commit (label ops are returned, directory
effects stay with the caller), alias cache resolution,
and a real account or CDN proof. This slice does not
close parcel 9.

Parcel 10 slice 10ae sealed at 17 appended checks
(P10-4806..P10-4822; parcel 10 total 4822). Lease
retention and last-clone freeing, retriable
classification, delay and exhaustion verdicts, retry
runner permit/backoff/cancellation events, barrier sites
and gates, and live barrier-failure-committed plus
locked-database retry over real SQLite. Async runtime
plumbing, device row and handler bodies stay out.
Parcel 9 slice 9i sealed at 18 appended checks
(P9-627..P9-644; parcel 9 total 644). Status classes and
effective-ttl expiry, response parse sorting and
refusals, refresh admission/join/force, invalidation and
publication fences, waiter outcomes, driver cache/fetch/
failure, blob 401 route refresh and empty refreshed
route, recovery proto round-trip, registry windows,
claim/end/take, apply commit with label ops, stale-first
discard, refusal messages and winner/retired gates. Live
sockets, the peer recovery message, key-share encryption
and directory preparation in the commit stay out.
## 2026-12-26 Parcel 10 slice 10af declared: device row provisioning and serialization in SQLite

Slice 10af appends to parcel 10 after the 10ae seal (4822
checks, P10-001..P10-4822), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, std and official packages only,
every file under 800 lines. Scope is the device row surface
earlier SQLite slices declared out, on the migrated
`device` table:

- Fresh-row layout (`FreshDeviceRow::from_device`):
  pn/lid blank, account, edge routing, props hash, nct
  salt, cert chain, expiration and status privacy null,
  login counter zero, lid-migrated and read-receipts
  false; registration, key pairs (private then public,
  64 bytes), signed pre-key, adv secret, push name, app
  version, pre-key watermarks, server-has-prekeys and
  rotation carried. The fresh device is an explicit
  input, like earlier slices: entropy and key generation
  stay host-side.
- Provision exactly one id (insert-only; an existing row
  is a database error, never a reset), create a sibling
  (AUTOINCREMENT allocation, insert and id read in one
  immediate transaction, removed ids not reissued),
  existence without provisioning, and list summaries
  ordered by id with linked from a parseable pn and lid
  absent when empty or unparseable.
- Save as the oracle upsert over every device column and
  load back: pn/lid empty or unparseable read as absent,
  key-pair and signature/adv lengths validate with the
  oracle wording, an undecodable account is a
  serialization error, the guarded mobile binding
  projection refuses a non-BLOB or over-1 MiB binding in
  SQL and invalid binding JSON on decode, and corrupt
  status privacy, cert chain and client expiration
  degrade to absent instead of blocking the load.
  Device props and client profile reset to the sealed
  defaults, nct-salt-seen reads false, and an
  out-of-u32 tertiary reads zero, all oracle shape.
- Serialization codecs at the row boundary: cert chain
  as the oracle wire protobuf (proto3 defaults omitted,
  absent verified flag reads false), client expiration
  as the oracle JSON object, account and status privacy
  as their stored proto bytes with mode admission for
  status privacy.
- Reset and remove in one immediate transaction each:
  missing id is DeviceNotFound, every account-scoped
  table purges (the oracle list, plus chat label entries
  and group retirement intents when those tables exist),
  reset recreates the fresh row under the same id,
  remove leaves the id unreissued.

Declared divergences, honestly: the sealed Blood Device
carries the mobile binding as opaque text, so binding
field validation against keys and identity stays with
the mobile slices; this slice proves the bounded
projection, JSON-object admission and byte round-trip.
Key-pair decode checks length only, not curve-point
validity. Leases, retry and commit-barrier machinery,
wasa transitions, chat label views and handler bodies
stay out. This slice does not close parcel 10.

Parcel 10 slice 10af sealed at 16 appended checks
(P10-4823..P10-4838; parcel 10 total 4838). Fresh-row
layout, provision/create/list, full save/load with
degradations and guarded binding, reset/remove purge,
integer wrap, and the cert/expiration/status codecs, all
live against real SQLite where the oracle uses a database.
Label views and handler bodies stay out.
## 2026-12-26 Parcel 10 slice 10ag declared: live host connection

Slice 10ag appends to parcel 10 after the 10af seal (4838
checks, P10-001..P10-4838), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, std and official packages only,
every file under 800 lines. Scope is the live host
connection earlier slices declared out: the socket, TLS,
WebSocket, Noise handshake, framing, keepalive and
reconnect path that carries a device to the authenticated
or pairable state. Pair IQ detail, message handler bodies
and any real account stay out; proof is loopback against
an in-process responder, never a real login.

- `wa_noise.blood`: Noise XX, IK and XXfallback client
  and responder over the parcel 10 curve, AES-GCM and
  XEdDSA pieces, handshake protobuf through `proto_wire`,
  server cert chain verification against the pinned root
  with the strict and danger-skip policies, transport
  ciphers with explicit counters, 3-byte framing with a
  coalescing decoder, edge-routing pre-intro header, and
  pattern selection over the device (registered, cached
  verified chain in window, IK failure threshold). Error
  classification mirrors the oracle runner: timeout,
  transient and crypto-fatal.
- `wa_ws.blood`: RFC 6455 client core (upgrade request
  with the web origin, 101 and accept validation, masked
  binary, ping, pong and close frames, incremental decode
  with fragmentation reassembly, server mask and RSV
  refusal, close code and reason) and the live byte pipe
  over a plain socket or the official `pkg/tls.io` stream,
  reusing the slice 10k dial and TLS drive.
- `wa_session.blood`: endpoint dial over the primary and
  fallback chat URLs with the ED edge-routing parameter,
  client payload from the device, first frame carrying
  the connection header, 20 second handshake budget,
  buffered bytes after ServerHello retained, encrypted
  send and receive over the transport ciphers, a pump
  over the existing `HostHandler` effect with keepalive
  ping scheduling and dead-socket failure, and a bounded
  reconnect driver over the sealed backoff table. The
  session reports pattern, fallback, verified chain for
  persistence and counters; persisting the chain, pair
  IQ and stanza handling stay with the caller.

Declared divergences, honestly: endpoints dial
sequentially, primary then fallback, where the oracle
races them concurrently; at most one socket reaches
Noise either way. TLS session resumption across dials
and the PQ handshake patterns stay out. The keepalive
ping payload is caller-supplied plaintext bytes because
the binary stanza codec is parcel 1. This slice does
not close parcel 10.

Parcel 10 slice 10ag sealed at 14 appended checks
(P10-4839..P10-4852; parcel 10 total 4852). WebSocket
upgrade and decoder, Noise XX/IK/XXfallback with strict
cert verification, pattern selection, edge routing and
framing, and live session, keepalive and reconnect
loopback proof over a real socket. Pair IQ, stanza
handling, chain persistence and real account proof stay
out.
## 2026-12-26 Parcel 10 slice 10ah declared: message and notification handler bodies, DM ping-pong pipeline

Slice 10ah appends to parcel 10 after the 10ag seal (4852
checks, P10-001..P10-4852), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, std and official packages only,
every file under 800 lines. Scope is the message and
notification handler bodies earlier slices declared
delegated, narrowed to what a direct-message text bot
needs, plus the receive-text reply pipeline over the
existing session abstraction:

- Message body (`src/handlers/message.rs`,
  `src/message/receive.rs` admission, `wacore` MessageInfo
  shape): parse a `<message>` stanza into a typed inbound
  value (id, chat normalized non-AD, sender with device,
  participant, recipient, type, category, timestamp,
  offline flag, push name), extract `<enc>` payloads in
  oracle order (direct children first, then
  `<participants><to>` copies), classify DM versus group,
  status, newsletter and broadcast, and refuse a missing
  `from` the way the oracle handler does. Group sender-key,
  newsletter, status and peer fan-out processing stay out.
- Notification body (`src/handlers/notification/mod.rs`):
  parse type/from/id/timestamp and route by the oracle
  dispatch table (encrypt, server_sync, account_sync,
  devices, link_code_companion_reg,
  companion_reg_refresh, business, picture, privacy_token,
  status, contacts, wgp2, disappearing_mode, newsletter,
  mex, mediaretry), unknown or missing types falling to
  the raw-event arm with a subsystem-claim input, and the
  devices arm able to refuse handling. The arm bodies
  themselves (device registry, group, privacy, profile)
  stay with their subsystems; this slice is the body that
  routes to them.
- Transport ack and delivery receipt nodes
  (`encode_ack_bytes`, `DeliveryReceipt`): ack class/id/to
  copied, own-device `from` only for message and status
  classes, participant and recipient echoed, `type` echoed
  except on encrypt notifications; delivery receipt from
  the sealed receipt model with oracle eligibility (no
  receipt for empty id or newsletter, peer and self-fanout
  exceptions) and the status class marker.
- Text proto: conversation and extended-text extraction
  through wrapper fields, conversation encoding, over the
  sealed padding and proto wire models.
- Bounded dedup window keyed by chat and message id, FIFO
  eviction at capacity; a duplicate is acked again and
  never reprocessed or re-answered.
- DM pipeline over effects: decrypt the pairwise `msg` or
  `pkmsg` payload through the existing `SignalCipher`
  service (the session engine stays behind it, parcels 3
  and 6), unpad and read the text, and on an exact `ping`
  (trimmed, case-insensitive) encrypt `pong`, build the DM
  stanza through the sealed stanza preparation, and send
  reply, delivery receipt and transport ack in that order
  through a `DmOutbound` service the host socket layer
  provides. Non-ping text is receipted and acked without a
  reply. Decrypt failure, undecryptable payloads and send
  failure leave the stanza unacked for server redelivery
  and do not consume the dedup slot.
- Loopback harness: a keyed fake-peer `SignalCipher`
  layer (HMAC-SHA256 keystream, sequence and tag checked)
  and a recording `DmOutbound` memory layer prove
  ping to pong end to end locally: the peer encrypts
  `ping`, the pipeline decrypts, replies, receipts and
  acks, and the peer decrypts `pong` from the reply stanza.
  The loopback cipher is a harness fake, explicitly not
  Signal and not wire-compatible.

Declared out, honestly: the real session engine wiring
behind `SignalCipher`, binary node encoding and the host
socket (other fronts), pair IQ, VoIP, group/status/
newsletter/peer message processing, retry receipts and
PDO, read receipts, stanza dispatch rewiring (the sealed
dispatch delegation is unchanged; the host calls these
bodies), and any real account proof, which needs the
account owner. This slice does not close parcel 10.

Parcel 10 slice 10ah sealed at 18 appended checks
(P10-4853..P10-4870; parcel 10 total 4870). Message and
notification bodies, ack and receipt nodes, text proto,
dedup, and the DM ping-pong pipeline with loopback
fake-peer proof. Real session wiring, binary encoding,
host socket and real account proof stay out.
## 2026-12-27 Parcel 10 slice 10ai declared: chat label views and app-state commit coupling in SQLite

Slice 10ai appends to parcel 10 after the 10ah seal (4870
checks, P10-001..P10-4870), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, std and official packages only,
every file under 800 lines. Scope is the label surface
earlier slices declared out (10z row level, 10ac/10af
label views, 10w commit coupling), narrowed to the
SQLite store body:

- Label model restated standalone for parcel 10
  (`wacore/src/types/labels.rs`): `ChatLabel` with
  new/custom constructors and the custom predicate
  (modern CUSTOM type, legacy omission of type and
  predefined id, Meta AI list never custom),
  memberships over the parcel 10 `Jid`, sync state
  (uninitialized, partial, synced) with verified-version
  and complete-empty readings, view lookups, label
  ordering (order_index, none last; numeric ids before
  non-numeric; lexical tie-break), membership ordering
  (label, user, server, agent, device), and the
  custom-only and all-labels view builders with the
  oracle consistency gates: absent hash state, absent
  label metadata, or a version mismatch reads
  uninitialized; synced only when bootstrapped, not
  mac-mismatch-fatal, and label-complete, else partial.
  Unparseable membership JIDs drop from the view.
- Hash state wire (`storages/sqlite-storage/src/wire.rs`
  HashStateWire): proto fields version, 128-byte hash,
  index/value map, mac-mismatch latch, bootstrapped;
  proto3 default omission on encode, strict 128-byte
  hash on decode, undecodable rows read as absent the
  way the oracle label path reads them. Map entries
  encode in key order where the oracle iterates a
  hash map; the decoded state is identical.
- Label commit application
  (`apply_sqlite_label_commit`): regular collection
  only, replace clears first, a missing or zero
  previous baseline clears, a matching previous
  projection keeps its storage kind, a stale or
  undecodable projection is deleted and the commit
  reports no storage, an empty projection with no
  upsert op stays empty without creating the entries
  table, upserts create the lazy table, and ops apply
  in order (label upsert with order_index coalesce,
  label delete with memberships, membership upsert,
  membership remove).
- Fused app-state commit (`write_app_state_for_device`
  and its patch, snapshot and set-version wrappers):
  one immediate transaction carries the label commit,
  the version row, the label_version/label_flags stamp
  (storage bit plus completeness bit from bootstrapped
  and not mac-mismatch-fatal), the optional business
  directory blob (missing device row is an error, never
  a silent drop), and the mutation MAC batch (patch
  delete-then-insert, snapshot clear-then-insert, and
  a label-less regular snapshot deletes the label
  projection). Deleting the regular version clears
  the label entries in the same transaction.
- Label view reads (`read_sqlite_chat_labels`): absent
  version row, absent or out-of-range projection flags
  read uninitialized; empty storage ignores any entry
  rows; entries storage hydrates definitions and
  memberships from the lazy table.

Declared out, honestly: the sync engine that produces
label commits (parcel 9 extraction and write-back stay
there), guarded labels rebuild orchestration, alias
cache resolution, directory preparation inside the
recovery commit, retry and reader-pool plumbing around
the store (sealed earlier as explicit state), pair IQ,
VoIP, and any real account proof. This slice does not
close parcel 10.

Parcel 10 slice 10ai sealed at 18 appended checks
(P10-4871..P10-4888; parcel 10 total 4888). Chat label
views, hash state wire, label commit application and
the fused app-state commit over real SQLite. Sync
engine extraction, guarded rebuild and real account
proof stay out.
## 2026-12-27 Parcel 10 slice 10aj declared: binary stanza codec and DM host stitching

Slice 10aj appends to parcel 10 after the 10ai seal (4888
checks, P10-001..P10-4888), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, std and official packages only,
every file under 800 lines. Scope is the stitching 10ag
and 10ah declared out: binary node encoding and the host
socket between the Noise session and the DM pipeline, so
a fake peer can drive ping to pong over a real socket
with the declared fake cipher. No real account, no pair
IQ, no VoIP.

- Binary stanza codec restated standalone for parcel 10
  from the sealed parcel 1 surface (`wacore/binary`):
  token dictionaries (single, double, sorted index),
  list/binary/packed string forms, JID pair, AD JID,
  interop and FB JID forms, node encode/decode over the
  parcel 10 `StanzaNode`, plain format byte pack, and
  compressed format unpack through the sealed bounded
  inflate. Depth, leftover, invalid token and truncation
  refusals are typed.
- DM host pump: decrypted session frames decode to
  stanzas; `message` stanzas run the sealed DM pipeline
  with outbound nodes collected, binary-encoded and sent
  back over the same Noise session in pipeline order
  (reply, receipt, ack); non-message stanzas are counted
  and left to their handlers; a decode failure is counted
  and never acked. Keepalive ping payload is the binary
  `iq` ping node (`urn:xmpp:ping`), closing the
  caller-supplied payload gap 10ag declared.
- Loopback proof: an in-process fake peer completes the
  Noise XX handshake over a real socket, sends a binary
  DM stanza carrying loopback-cipher `ping`, and reads
  back the binary reply, receipt and ack, decrypting
  `pong` with the fake cipher. The cipher stays a
  declared harness fake, not Signal.

Declared divergences, honestly: `StanzaNode` attr values
are strings, so a JID-shaped value encodes through the
oracle string-to-JID form and decodes back to its render;
the oracle `NodeValue` JID/string distinction is not
carried. Real Signal behind `SignalCipher`, fanout,
retry/PDO, device/chain persistence, pair/post-auth and
any real account proof stay out; pairing needs the
account owner present. This slice does not close
parcel 10.

Parcel 10 slice 10aj sealed at 14 appended checks
(P10-4889..P10-4902; parcel 10 total 4902). Binary
stanza codec round-trips and refusals, compressed
unpack, ping iq, and fake-peer ping to pong over Noise
with presence counted, duplicate acked not re-answered
and garbage counted. Real Signal, fanout, retry/PDO,
persistence, pair/post-auth and real account proof
stay out.
## 2026-12-27 Parcel 10 slice 10ak declared: pair IQ, post-auth and device/chain persistence

Slice 10ak appends to parcel 10 after the 10aj seal (4902
checks, P10-001..P10-4902), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, std and official packages only,
every file under 800 lines. Scope is the pair/post-auth
and persistence stitching 10ag-10aj declared out, so a
fake peer can drive pair-device to pair-success to
success to the DM pump, with the device row and the
identity/session chain records persisted in SQLite
through `pkg/bsqlite`. No real account is paired: the
example prepares pairing and stops before any real
endpoint unless the account owner runs it present.

- Pair IQ (`wacore/src/pair.rs`, `src/pair.rs`): QR data
  make/parse (five fields, legacy four accepted on
  parse), pair-device refs with the rotation budget
  (first ref 60 s, later refs 20 s, exhaustion keeps
  the socket when a pair-code flow is outstanding),
  ack and pair error nodes, pair-success extraction
  (device-identity, device jid/lid, biz, platform,
  client-props lid-migrated decision), pair crypto
  (ADV HMAC with hosted prefix, account signature
  verify, companion device signature), the
  pair-device-sign response, and applying pair-success
  to the device record (pn, lid, account,
  server_has_prekeys cleared, push name from biz,
  lid_migrated rule).
- Pair code (`wacore/src/pair_code.rs`,
  `src/pair_code.rs`): Crockford code encode/validate,
  companion_hello and companion_finish IQ builders,
  hello response ref parse, primary_hello parse
  (wrapped primary ephemeral, primary identity, ref),
  stage-two key bundle preparation over the sealed
  pair-code primitives (new ADV secret returned for
  persistence), and the typed flow state with code
  validity, primary_hello attempt cap and timeouts.
- Post-auth (`src/client/node_io.rs` handle_success):
  success admission outcome carried into a typed
  post-auth plan in oracle order (persist lid, login
  counter only when already paired, unified session,
  prekey upload gate, active IQ, offline wait,
  presence, background queries, initial sync gate on
  the pairing arm or empty push name, connected),
  with the passive/active, presence and unified
  session nodes built exactly.
- Host pump and persistence: decrypted session frames
  route iq pair-device/pair-success, success and
  message stanzas in one bounded pump per call, with
  device, dedup and pair-code state threaded back by
  the caller between pumps; pair-success persists the
  device row before the sign response is sent, success
  persists lid and login counter, and identity/session
  chain records round-trip through the SQLite backend
  tables scoped to the device. Loopback proof: an
  in-process fake peer completes Noise XX and, on that
  single connection in one four-frame pump, sends
  pair-device, a signed pair-success, success and a DM
  ping, reading ack, pair-device-sign, active,
  presence and pong; the persisted device row is
  loaded back from SQLite after the pump. It does not
  prove a second connection, repeated one-frame pumps
  or re-running paired. The DM cipher stays the
  declared loopback fake, not Signal.
- Example: a runnable pairing example that provisions
  or loads the device row, connects, prints the QR
  payload or pair code, and waits for pair-success;
  it is prepared and compile-checked only here, never
  run against a real account without the owner.

Declared out, honestly: real Signal behind
SignalCipher (another front), fanout, retry/PDO,
app-state initial sync execution (parcel 9 engine),
background query execution beyond the plan, mobile
primary pairing, passkey/shortcake, VoIP, and any
real account proof. This slice does not close
parcel 10.

Parcel 10 slice 10ak sealed at 16 appended checks
(P10-4903..P10-4918; parcel 10 total 4918). Pair IQ
QR/code, pair crypto and device apply, post-auth plan
and nodes, host pump persisting the device row before
the sign response, identity/session chain records in
SQLite, fake-peer pair to post-auth to DM ping, and
the owner-gated pairing example. Real Signal, fanout,
retry/PDO, initial sync execution and real account
proof stay out.
## 2026-12-27 Parcel 10 slice 10al declared: real Signal behind SignalCipher

Slice 10al appends to parcel 10 after the 10ak seal (4918
checks, P10-001..P10-4918), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, std and official packages only,
every file under 800 lines. Scope is the real Signal
session engine behind the existing `SignalCipher`
service, so the DM ping-pong pipeline and host pump run
on real X3DH and Double Ratchet sessions instead of the
declared loopback fake. No real account and no VoIP; pairing
needs the account owner present.

- Engine restated standalone for parcel 10 from the
  sealed parcel 3 surface (`wacore/libsignal`): HKDF and
  HMAC chain/root/message/sender expansions, AES-256-CBC
  over the sealed media block, the four engine wire
  messages (Signal, prekey Signal, sender-key
  distribution and message), classic X3DH initiator and
  responder setup with signed-prekey signature
  verification, Double Ratchet encrypt/decrypt with
  skipped keys, receiver-chain cap, future limits,
  duplicate and tamper refusal with state unchanged, the
  counter reservation gate, prekey-message session
  establishment, and Sender Keys distribution, encrypt
  and decrypt. Parcel 10 curve, XEdDSA and AES block
  primitives are reused, not restated.
- `SignalCipher.Real` layer over explicit in-memory
  state: local identity, registration, signed prekey and
  one-time prekeys, per-address sessions and identity
  trust, per-name sender-key records. Bundle processing
  verifies the signed-prekey signature, refuses kyber
  bundles and identity replacement, and builds the
  initiator session; pairwise encrypt wraps in a prekey
  message until the peer answers; pairwise decrypt
  establishes the responder session from a prekey
  message, consumes the one-time prekey, and reports
  the consumed ids; group operations run Sender Keys.
  Entropy is drawn live through `std.sys.Random`; the
  engine functions take explicit randomness like
  parcel 3.
- Proof: two real parties exchange prekey and whisper
  messages both ways with ratchet turns, out-of-order
  and duplicate handling, tamper refusal, sender-key
  group round trip, and a fake peer over a real socket
  driving ping to pong through Noise, binary stanzas
  and the DM pipeline with real Signal on both ends:
  the peer initiates with a prekey message, the reply
  decrypts as a whisper.

Declared divergences, honestly: sessions and sender-key
records live in the layer state, not yet in the sealed
SQLite store; archived-session search on decrypt,
PQXDH/kyber sessions, fanout, retry/PDO, device/chain
persistence, real account proof stays out. Identity trust is first-use pinning with
replacement refused, matching the oracle default the
adapter models. This slice does not close parcel 10.


Parcel 10 slice 10al sealed at 16 appended checks
(P10-4919..P10-4934; parcel 10 total 4934). Real X3DH
and Double Ratchet behind SignalCipher with sender-key
groups and fake-peer ping to pong over Noise with real
Signal on both ends. Store persistence, PQXDH, fanout,
retry/PDO and real account proof stay out.
## 2026-12-27 Parcel 10 slice 10am declared: DM fanout, retry and PDO

Slice 10am appends to parcel 10 after the 10al seal (4934
checks, P10-001..P10-4934), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, std and official packages only,
every file under 800 lines. Scope is multi-device DM
fanout, reply retry and PDO pending device operations
behind the existing DM pipeline and the real
`SignalCipher` layer, plus the owner-gated ping-pong
example on the real cipher. No real account and no VoIP;
pairing needs the account owner present.

- Fanout: a pong encrypts once per recipient device and
  once per own other device, each participant node
  carrying its own ciphertext, in one message stanza.
  A target with a supplied prekey bundle establishes its
  session first; a target that cannot encrypt is dropped
  and reported, and the sealed fanout decision still
  refuses to send when no recipient node survives or the
  device list is unresolved.
- Retry: a sent or send-failed reply stays pending under
  its stanza id until a receipt clears it. A missing
  receipt past the timeout resends under the same id, so
  a receiver dedup window answers at most once; attempts
  cap at the sealed retry maximum and then drop.
- PDO: observing a device list queues one pending
  prekey-fetch operation per newly seen device, flushed
  as the sealed fetch-prekeys request and cleared when
  its bundle is applied. An undecryptable DM queues one
  placeholder-resend peer-data-operation request per
  message, encoded as the oracle protocol message, sent
  to the own primary; a repeat for the same message
  queues nothing.
- Proof: a fake peer over a real socket driving ping to
  pong through Noise, binary stanzas and the DM pipeline
  with real Signal, the pong fanning out to two peer
  devices and decrypting on both, a redelivered ping
  acked without a second pong; retry and PDO proofs run
  in process over the same pipeline.
- Example: the pairing example runs the real
  `SignalCipher` layer over the device identity and
  signed prekey with fresh one-time prekeys; without
  `--present` it touches no endpoint, with `--present`
  it prints the pair code, and QR payloads stay hidden
  unless `--show-qr-payload` is given at the phone.

Declared divergences, honestly: fanout targets, retry
and PDO queues are explicit in-memory state, not yet in
the sealed SQLite store; device resolution and bundle
fetch transport stay with their sealed models and the
host, PDO response handling and history sync stay out,
sessions stay in memory, kyber bundles stay refused,
and real account proof stays out. This slice does not
close parcel 10.

Parcel 10 slice 10am sealed at 16 appended checks
(P10-4935..P10-4950; parcel 10 total 4950). DM fanout
to recipient and own-other devices, receipt-pending
retry under the same stanza id, PDO prekey fetch per
new device and placeholder resend per undecryptable
message, fake-peer ping to two-device pong over Noise
with redelivery dedup, and the owner-gated example on
the real Signal layer. Store persistence of queues and
sessions, PDO response handling and real account proof
stay out.

## 2026-12-27 Blood 0.0.25 upgrade

Blood moved from 0.0.22 to 0.0.25, the latest release.
Release assets were verified against the official
SHA256SUMS.txt and the release API digests; the pinned
hashes are in `tools/SHA256SUMS.txt`. The parcel 10
official packages (`bsqlite`, `tls`, `tls.io`) moved to
the v0.0.25 tag with `blood pkg update`.

Sealed contracts keep their historical Blood version
strings: manifests, fixtures, specs, and seal scripts
record the version each slice sealed against, and new
slices record 0.0.25. Only functional references moved:
sealed check runners now fall back to
`tools/blood-0.0.25/blood`, with manifest hashes
resealed for the changed runner files. Two harness
generators also changed without changing any check:
parcel 1 binds the opened node before cloning its tag
(Blood 0.0.25 refuses the clone out of a `??` temporary
as `view_escapes`), and parcel 11 slice 11at treats
`IoKind.NotPermitted` as a blocked UDP bind like
`IoKind.Denied` (EPERM maps to the new kind since
0.0.24). The same NotPermitted classification applies
to the parcel 11 candidate loopback tests, and parcel
10 names the new kind in `http_io_kind_name`. No check
was removed or weakened.

Local `tools/ci_parcels.py` passes check, test, and
verifier for parcels 0 to 10, `tools/check_sizes.py`
passes, and `verifier/selftest.py` passes 7 of 7 cases.
Parcel 11 passes check and all 178 candidate tests;
its sealed slices pass locally except the three 11av
OpenSSL client checks, which time out in this sandbox
on Blood 0.0.22 exactly as on 0.0.25 (UDP is refused
here, so those checks report blocked or time out
locally). CI is the oracle for the 11av client path.

## 2026-12-27 Parcel 10 slice 10an: single-owner WaClient

One `WaClient` owns the device record, pair-code flow,
connection generation, expect-disconnect, authenticated
and login-counted latches, dedup window, fanout retry
and PDO queues, real Signal state, keepalive state,
applied-bundle devices and the reply counter, in the
oracle `Client` shape. `pump` mutates the owner in
place over a caller session; repeated one-frame pumps,
closed and timeout returns preserve everything already
processed, and send or store failures fail as
`WaClientError.Transport` or `.Store` carrying the
partial report while the owner keeps the mutated state.
The old tuple-threaded DM and pair host pumps are
deleted; candidate fake-peer callers drive the owner.

Success is idempotent per generation: under the
expect-disconnect latch, or as a second success in one
generation, it is counted ignored and sends nothing;
an admitted success applies lid and the login bump
once, persists, then sends unified session, active and
presence. Pair-success persists before pair-device-sign
and sets the latch, so post-auth runs on the next
connection; a store error before the sign recovers on
redelivery after `wa_client_set_sqlite`, and a store
error during success preserves lid and login without
claiming authentication. PDO drains before retry after
each frame and on budget expiry; a PDO op sends once
until its bundle is applied, marked sent only after
every drain node lands, and a peer closing during
drain returns a closed report with queues preserved
for the next connection. A configured fanout bundle
establishes its session once; later replies strip it,
because reprocessing the same bundle resets the Signal
session. Reply ids are prefix plus the owned counter,
consumed only by a reply attempt. QR payloads are
hidden unless `show_qr_payload` is set; summaries
render counts and flags only.

`WaClient.run` is the continuous driver with no frame
or round cap until the peer closes; the pairing
example drives it, begins a new connection on the same
owner after pairing, reconnects with bounded backoff
and bounded consecutive failures, and exits honestly.
The example timeout bounds the reconnect and pairing
phase between connections, not a healthy connected
run, which Ctrl-C ends; pair-code material is drawn
once per process and the code is reissued per
unpaired connection. An empty configured fanout
targets the sender device until device resolution
lands. Injected time drives admission, post-auth,
fanout, retry and keepalive due checks; the socket
budget is real time, and `run` advances injected time
with real elapsed time across slices.

Declared out: app-state initial sync execution,
background query execution beyond the plan, prekey
upload, device resolution and bundle fetch transport,
PDO response handling, store persistence of Signal
sessions and queues, kyber bundles, VoIP and real
account proof. This slice does not close parcel 10.
## 2026-12-27 Parcel 10 slice 10an declared: single-owner client, sealer first

Slice 10an appends to parcel 10 after the 10am seal
(4950 checks, P10-001..P10-4950), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.25, std and official packages only,
every file under 800 lines. This entry is the sealer
contract written before the owner implementation
landed; the integrated owner now passes these checks
in the verifier overlay, with the pre-10an fake-peer
harness resealed onto the same `WaClient` owner.
No real account is paired and no real endpoint is
touched; pairing still needs the account owner present.

Scope is the production regime the bounded host pumps
missed. One `WaClient` owns the device, pair-code
flow, connection generation, expect-disconnect and
authenticated latches, dedup window, fanout retry/PDO
queues, real Signal state, keepalive and reply
counter, mirroring the oracle `Client` object.
`handle_success` admission is pinned as the oracle
has it: a success under the expect-disconnect latch
(the post-pairing 515 state) or a second success in
one generation is ignored with no post-auth nodes and
no login bump; the login counter bumps once per
generation and only for already-paired logins.

- Repeated one-frame pumps pair by code (hello,
  hello response, primary hello, finish, pair-success)
  and by QR (pair-device, pair-success) into the
  latch, with a wrong-ref primary hello not admitted.
  QR payloads are hidden by default in config, report
  and summary; only the ref count surfaces.
- Closed and timed-out pumps preserve retry, PDO,
  dedup, counter, flow and latches exactly as
  processed. The pre-10an fanout pump returned the
  original queues on closed/timeout; that class is
  pinned shut.
- Send/store errors after a mutation fail as
  `WaClientError` carrying the partial report, with
  the mutated owner state preserved. A store error on
  pair-success recovers on redelivery after repointing
  SQLite; a store error on success preserves the
  lid/login mutation and the repeated success completes
  post-auth without a second login bump.
- Retry and PDO drain after each frame and on budget
  expiry, PDO before retry, fetch ops once until
  bundle apply, placeholder once per message, due
  retry resent under its original id, receipts
  clearing the pending reply. Keepalive spawns bound
  to the admitting generation and pings when due.
- The continuous driver `WaClient.run` has no frame
  cap (proven past 64 frames to closed) and the same
  owner re-runs paired on a second connection to
  connected ping-pong, with reply counter, dedup and
  login counting carried across generations. The
  pairing example is to drive `run` with no 64-round
  cap and QR payload only under its explicit flag.

Declared out, honestly: app-state initial sync
execution, background query execution beyond the plan,
device resolution and bundle fetch transport, PDO
response handling, store persistence of sessions and
queues, kyber bundles, VoIP, and real account proof.
This slice does not close parcel 10. Parcel 10 slice
10an sealed at 16 appended checks
(P10-4951..P10-4966; parcel 10 total 4966).

## 2026-12-28 Parcel 10 slice 10ao declared: device resolution, bundle fetch, Kyber verdict

Slice 10ao appends to parcel 10 after the 10an seal
(4966 checks, P10-001..P10-4966), against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.25, std and official packages only,
every file under 800 lines. No real account is paired
and no real endpoint is touched.

With `device_resolution` on (the pairing example sets
it), a DM reply resolves its fanout targets instead of
using configured or sender-only targets: the device
cache answers fresh entries (one-hour TTL, bounded LRU,
oracle device registry cache), a miss or stale entry
sends one usync devices-v2 IQ for the chat and own
users with device_hash/ts hints and holds the reply
whole in the owner, the result fills the cache, an
omitted hinted user keeps its stale list refreshed, an
omitted unhinted user or a query error falls back to
the sender device, sessionless resolved devices get one
encrypt bundle-fetch IQ, fetched bundles establish
their sessions (companion ADV validated from the
response, PDO fetch ops cleared), and only then does
the held reply fan out to every resolved recipient and
own-other device. A devices notification invalidates
the sender's cached list. In-flight queries die with
their connection; the cache and held reply survive.

Kyber verdict, from the oracle: `PqSignalPolicy`
defaults to Disabled and PQXDH sessions are opt-in
FollowServer plus AB props (`src/pq_signal.rs`), bundle
fetch requests no `pqsupport` by default
(`PreKeyFetchSpec`), and the classic fanout strips a
Kyber key the server sent anyway and processes a
classic bundle (`wacore/src/send/encrypt.rs`,
`install_classic_prekey_bundle`). So this slice refuses
PQ compatibly: no pqsupport requested, a fetched Kyber
key is stripped and the classic session establishes,
where the pre-10ao tree refused the whole session.
Incoming PQ prekey messages still refuse, since no
Kyber keys are uploaded or stored. PQXDH itself (parcel
6 has the KEM) is not wired into sessions.

Declared out, honestly: signed key-index verification
of usync lists, durable device-list persistence,
LID/PN alias resolution beyond the chat user, group
fanout resolution, prekey upload, PQXDH sessions,
app-state initial sync execution, PDO response
handling beyond bundle apply, store persistence of
Signal sessions and queues, VoIP, and real account
proof. This slice does not close parcel 10.
Parcel 10 slice 10ao sealed at 9 appended checks
(P10-4967..P10-4975; parcel 10 total 4975). The 10al
Kyber-refusal check is superseded in place by the
strip-to-classic verdict.
## 2026-12-28 Parcel 10 slice 10ap: persistent queues, post-auth driver

Retry and PDO queues persist in SQLite (`retry_queue`
and `pdo_queue` records next to the device row,
versioned codec, corrupt records fail loud) and the
`WaClient` owner restores them on its first pump
against a store and persists after every frame,
timeout drain and error path that mutated them. A
restart resumes pending replies under their original
stanza ids, PDO fetches with their sent marks, known
devices and placeholder once-per-message slots; a
receipt clears the persisted reply. The oracle keeps
these queues in memory, so durability is a declared
port divergence for restart safety. PDO prekey-fetch
answers now process: bundles apply through the real
Signal layer and clear their fetch, rejected devices
record their code and lose the sent mark so the drain
resends, and malformed answers record a typed
outcome. ADV validation inputs stay with the
device-resolution host through `pdo_bundle_inputs`.

Post-auth executes the plan in oracle order with a
typed outcome per step and no silent skip: unified
session, prekey upload through the minimal
`UploadPreKeysRequest` contract the key-owning host
supplies, active IQ, the offline-delivery wait
parked until the ib offline bulletin or the 60 s
oracle timeout on injected time, background queries
(props, blocklist, privacy, digest, own device list;
tc-token prune recorded deferred until its store
couples in), then initial app-state sync of the
critical collections gating presence and Connected
on the fresh-pairing path, or presence and Connected
directly on the reconnect path. IQ answers route
back to the asking step or query. The driver is
opt-in (`post_auth_driver`, on in the pairing
example with an upload contract built from the
device row) until the sealed 10an harness reseals
onto it; with it off, unexecuted steps record
`PostAuth:<step>:Deferred` outcomes and the wire shape is
unchanged. Declared out: app-state patch application
beyond the critical sync request and answer, props
and privacy response application, digest validation
and repair, tc-token pruning, Signal session
persistence, kyber bundles, VoIP and real account
proof. This slice does not close parcel 10.

## 2026-12-28 Parcel 10 slice 10aq: prekey host, durable Signal, retry receipts

The queue/post-auth slice and the device-resolution
slice both arrived as 10ao; integration keeps device
resolution as 10ao and renumbers queue/post-auth to
10ap without dropping checks. Slice 10aq then wires
the key-owning host into the single-owner `WaClient`.
With `prekey_host` on (the pairing example sets it),
post-auth allocates one-time ids from the persisted
FIRST/NEXT watermarks, clamps the batch to 812,
persists the private keys and advanced NEXT watermark
before sending the encrypt IQ, and only confirms the
range after a result. An error, transport failure, or
unknown pending range at reconnect abandons those ids,
clears `server_has_prekeys`, deletes their private rows,
and never re-offers them. An encrypt notification count
below 812 forces another upload after offline-bulletin
deduplication; a digest 404 also forces re-upload.
Signed rotation is due after 27 days, stages and
persists the replacement before upload, promotes it
only on confirmation, retains at most three old signed
keys for decrypt, tombstones a 406/409-refused staged
id, and keeps the staged key for a 5xx retry.

Signal sessions (including ratchet and skipped-key
state), identities, sender keys, one-time prekeys, and
signed records persist in SQLite behind a versioned
codec. Restore is once per store and refuses to
overwrite a corrupt or foreign-identity store. Flush
order writes sessions before deleting consumed or
abandoned one-time rows, so a consumed key leaves only
with its durable session; reply and retry-resend paths
flush before sending and abort the send on flush
failure. This is table-ordered durability, not one
atomic transaction across every table. The pairing
example no longer regenerates one-time ids from NEXT on
each run. `signal_persistence` defaults on for a real
file-backed client; loopback and `:memory:` stores skip
it. `post_auth_driver` and `device_resolution` remain
opt-in in `WaClient` defaults because enabling them by
default would change the sealed 10an wire shape; the
example enables both plus `prekey_host`.

Post-auth answers now apply what the owner can apply:
props hash and privacy status persist on the device,
own-device lists enter the device cache, initial-sync
collection versions are recorded, and expired tc-token
rows are pruned with a declared seven-day bound.
Blocklist storage, digest repair, and app-state patch
application remain typed deferred outcomes. Retry
receipts are wired both ways: undecryptable inbound
messages emit a retry receipt with registration,
identity, and signed-key material from count two;
inbound retry counts 1..4 resend the original padded
message from a two-hour, 256-entry in-memory sent store,
and count five or malformed counts refuse. The sent
store survives reconnect in the owner but not process
restart. PDO placeholders are gated to 14 days, or 24
hours for a participant LID; a missing timestamp admits.
The PDO age gates and tc-token bound are declared port
interpretations, not independently executed oracle
proof. The sealed 10an undecryptable harness is updated
in place for the new retry-receipt node and outcome.

Declared out, honestly: app-state patch application,
blocklist persistence, digest repair, durable sent-store
restart, atomic multi-table Signal flush, PQXDH
sessions, VoIP, and real account or endpoint proof.
This slice does not close parcel 10. Parcel 10 slice
10ap sealed at 8 appended checks
(P10-4976..P10-4983) and slice 10aq at 13 appended
checks (P10-4984..P10-4996; parcel 10 total 4996).

## 2026-12-28 Parcel 10 slice 10ar: independent sealing, durable owner residues

Independent sealer pass over the 10ao-10aq
integration (base 5432379, 4996 checks, 313 tests),
against oracle pin
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.25, std and official packages
only, every file under 800 lines. No real account
is paired and no real endpoint is touched.

Declared 10aq residues closed for real:

- Sent store persists in SQLite (`sent_store`
  table, versioned codec, corrupt fails loud),
  restored on the owner's first pump and written
  with the retry/PDO queues in one transaction, so
  a process restart inside the two-hour window
  still answers a peer retry receipt. Proven live:
  a fresh owner answers a retry receipt for a
  pre-restart reply (`SentStoreRestored:1`,
  `RetryResent:1`); that check fails on the base.
- Signal flush is one `BEGIN IMMEDIATE`
  transaction across every table
  (`sqlite_write_statements`, pkg/bsqlite supports
  it): sessions, identities, sender keys, signed
  and one-time prekeys commit or roll back
  together. Queue/sent persistence uses the same
  primitive. A failing second statement rolls the
  first table back, proven in tests and checks.
- Blocklist persists replace-all in one
  transaction (`blocklist` table), lands in the
  owner (`WaClient.blocklist`), restores on first
  pump, and records `BlocklistStored:N` instead of
  the deferred count.
- Digest repair executes: an empty or missing
  digest answer forces a prekey re-upload exactly
  like a digest 404 (`DigestEmpty:Reupload` /
  `DigestAnswerEmpty:Reupload`, reason
  `digest-empty`); without the prekey host it
  records `DigestRepairDeferredNoPrekeyHost`.

Defects found in audit and fixed: PDO sent keys
cleared by substring (a device-render prefix could
clear another device's fetch; now exact
`PreKeyFetch:<device>:` prefix), a 406/409-refused
signed rotation tombstone only retained when the
store was file-backed (an in-memory owner could
re-offer the refused id; now retained in owner
state always), the Signal change digest omitted
the signed pair, retained pair keys, identity and
registration (a same-id pair change never flushed;
now included), and duplicate current signed rows
in the store loaded silently last-wins (now fail
loud as corrupt).

Still genuinely outside the ping-pong owner:
app-state patch application. Patches are encrypted
mutations needing the app-state key share and the
parcel 9 sync engine coupled into the owner; the
outcome stays typed and names the missing piece
(`AppStatePatchApplyDeferred:<n>:NeedsAppStateKeys`)
instead of pretending. PQXDH sessions, VoIP and
real account or endpoint proof also remain out.
This slice does not close parcel 10.
Parcel 10 slice 10ar sealed at 6 appended checks
(P10-4997..P10-5002; parcel 10 total 5002), with
318 parcel10 tests.
