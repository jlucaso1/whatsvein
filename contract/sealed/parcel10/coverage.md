# Parcel 10 slice 10a coverage

Oracle pin `162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`. Slice 10a is
the first slice of the core parcel; it does not close parcel 10.

## Covered

| Oracle file | Status |
|---|---|
| `wacore/src/types/jid.rs` | C for address rendering, scoped sessions, ADV account, lock order, dedup, sender-key names. Buffer-reuse forms collapse to the string forms. `observe_protocol_address` (keyed PII token) is out. |
| `wacore/binary/src/jid.rs` | P: server and JID model as parcel 8 sealed it, plus hosting, user server, identity agent, same-chat. Binary codec stays parcel 1. |
| `wacore/src/types/lid_pn.rs` | C. Live constructor needs `std.sys.Clock`. |
| `wacore/src/types/presence.rs` | C, wire and serde names kept apart. |
| `wacore/src/types/wire_enums.rs` | C, fallback, closed, and default arms per enum. |
| `wacore/src/types/message_secret.rs` | C. |
| `wacore/src/store/error.rs` | C over an explicit source chain; boxed sources become message strings. |
| `wacore/src/store/cache.rs` | C as a service effect with a memory layer; TTL seconds are explicit in the pure core. |
| `wacore/src/store/traits.rs` | P: pure models only (packed prekeys, Kyber row and plan, stored secret, LID-PN and TC-token entries, message-secret entry and merges, device info and list, ADV type update, pending-inbound revision, mutation and group sender, link preview settings). |

## Out, declared

Parcel 9 owns appstate: `AppSyncStore`, `AppStateSyncKey`, WASA
roots, labels. Later parcel 10 slices own the async store traits
(`SignalStore`, `ProtocolStore`, `DeviceStore`, `MsgSecretStore`,
`Backend`), `store/device.rs`, `store/commands.rs`,
`store/persistence.rs`, `store/in_memory.rs`,
`store/signal_cache.rs`, `store/ab_props.rs`,
`store/mobile_session.rs`, the remaining `types/` files (events,
message, call, group call, chat theme, labels, link preview,
message ref), send, mobile, history sync, media, and the session
and sync engines.

## Divergences

- `packed_get` out of range returns `None`; the oracle indexes and
  panics. No sealed check depends on the panic.
- `DeviceListRecord::edit_devices` takes a closure in the oracle;
  the candidate takes the replacement device list as data.
- Cache memory-layer semantics (expiry at `now >= expires_at`,
  namespace clear, live entry count) are defined here; the oracle
  trait leaves them to implementations.
- Fixtures are transcribed from the oracle pin by `oracle/seal.py`
  and computed independently of the candidate; the Rust oracle was
  not executed for this slice.

## Slice 10b coverage

| Oracle file | Status |
|---|---|
| `wacore/src/store/traits.rs` | P: `SignalStore`, `ProtocolStore`, `DeviceStore`, `MsgSecretStore` as service effects with oracle defaults as derived helpers. `AppSyncStore` and WASA root state stay parcel 9; only their fail-closed defaults are modeled. |
| `wacore/src/store/device.rs` | P: device model and defaults, props override, history config, cert chain, client expiration, identity hash, companion registration fields. Client-payload protobuf, serde JSON, live key generation, and mobile validation stay out. |
| `wacore/src/store/commands.rs` | C over the device model; mobile binding is an opaque token. |
| `wacore/src/store/persistence.rs` | P: init, dirty/notify, save, snapshot, and load decisions. Background saver and runtime stay out. |
| `wacore/src/store/in_memory.rs` | P: all four store services over shared state. Appstate tables, test gates, failure injection, packed-run representation, and resource byte accounting stay out; caps trim by the declared policy. |
| `wacore/src/store/signal_cache.rs` | P: constants, watermark, address helpers, user-indexed cache, wire gate, dirty/deleted byte-store core, error models. Async flush, checkout, identity continuity, and chaos stay out. |

Divergences: wall-clock reads become explicit `*_at` inputs with
live Clock forms; user fingerprints become exact user strings
(superset semantics preserved); pending leases are not modeled;
account, status privacy, client profile, and mobile binding are
opaque tokens or bytes until their slices.
## Slice 10c covered

| Oracle file | Status |
|---|---|
| `wacore/src/send.rs`, `send/dm.rs`, `send/group.rs`, `send/peer.rs`, `send/status.rs` | P: constants, fanout, error taxonomies, partition, retention, phash set, stale users, status assembly, pairwise route/request validation. Stanza preparation and encryption stay out. |
| `wacore/src/send/classify.rs` | P: ciphertext-kind extraction only. Proto classification stays with the message parcel. |
| `wacore/src/messages.rs` | P: participant list hash, BCL validation. |
| `wacore/src/protocol/retry.rs` | C for the pure core; key-bundle node building stays with stanza building. |
| `wacore/src/protocol/nack.rs` | C. |
| `src/receipt.rs` | P: visibility, chunking, addressing, delivery model, nack gates. Node building and transport stay out. |
| `src/retry.rs` | P: audience envelope, group retry authorization. Orchestration stays out. |
| `src/client/node_io.rs` ack settlement | P: decision model plus settlement effect. Cache invalidation, repair, and bind writes stay with the client slice. |

Slice 10c divergences: stale users return sorted where the oracle
collects a hash set; error sources are message strings; the
settlement effect records actions instead of performing them.

## Slice 10d covered

| Oracle file | Status |
|---|---|
| `mobile/environment.rs` | C for endpoints, portable host, trust, binding digest, bound check. Heap bytes use lengths, not capacities. |
| `mobile/registration.rs` | C pure workflow, checkpoint, restore, tokens. Serde forms are name tables only. |
| `mobile/session.rs` | P: error taxonomy, platform, version, device profile validation, login options, prologue, expiry policy. Payload encode, companion props, certificate verify, XX handshake out. Proto enum fields are name strings. |
| `store/mobile_session.rs` | P: stored platform/role, binding validate, PN validation. Device keys and serde byte guards out (bound checked in validate). |
| `history_sync.rs` | P: errors, ceiling, result shape (call records as count), lid dedupe, secret bytes, records, pushname rules, visitor effect. Inflate, extraction, streaming out. |
| `sync_engine/history.rs` | C. Closure predicates become explicit booleans. |
| `download.rs` | P: media type table, error taxonomies, decryption mode, hosts/route, downloadable rule. URL preparation, HTTP, decrypt streams out. |
| `upload.rs` | P: encryption errors, encrypted records, `encrypted_len`, sidecar selection. Encryptor and streams out. |
| `media_retry.rs` | P: errors, result, code/result mappings, stanza-id check. Crypto and node build/parse out. |

Slice 10d out, declared: `mobile/token.rs`, `mobile/primary/*`,
`mobile/registration_wire/*`, history inflate/extraction, media
HTTP and crypto, session/sync engines beyond history admission.

## Slice 10e covered

| Oracle file | Status |
|---|---|
| `send/classify.rs` | P: proto classification over a field-presence model (stanza/media type, meta, hide rule, peer options, bot welcome, status meta, member label, chat theme). Proto decode stays out. |
| `send/encrypt.rs` | P: preparation core (errors, sender identity, recorded errors, raw fan-out fold, participant node, summary, session plan/overrides/memo/fingerprint, addressing modes, probe-loop planning, prekey fetch decision, chunk bounds). Cipher operations and bundle processing out. |
| `send/resolved_devices.rs` | C for the pure model: frozen prune/sort/dedup, phash, DM signal addressing memo. |
| `send/dm.rs`, `send/group.rs`, `send/peer.rs`, `send/status.rs` stanza assembly | P: node assembly and preparation decisions over an explicit stanza node model. Engines and transport out. |
| `store/ab_props.rs` | C for the runtime model: watched table, PQ codes, cache/snapshot state, generation/seed/revision, typed reads, service effect. Catalog and props IQ stay in parcel 8. |
| `client_profile.rs`, `store/device.rs` payload assembly | P: profiles, base/login/registration payload, MD5 build hash, protobuf encoding of payload and device props. Handshake and transport out. |
| `types/message.rs` | P: edit attribute, push, envelope coherence, member label and chat theme shapes. |

Slice 10e divergences: proto messages are field-presence models, not
decoded protobuf; session existence is an explicit address set;
interest and stale-user sets return sorted; address lookup out of
range is absent where the oracle indexes; client profile is explicit
where the stored profile stays opaque; the stanza node model renders
canonically for checks, not as wire bytes.

Slice 10e out, declared: mobile, history, media, session/sync
engines, libsignal cipher operations, prekey bundle processing,
reporting tokens, plaintext padding/encoding, device resolution,
transport, handshake.

## Slice 10f covered

| Oracle file | Status |
|---|---|
| `mobile/token.rs` | C: material validation, PBKDF2-HMAC-SHA1 derivation, HMAC-SHA1 token (base64 and form-encoded), iOS MD5 registration token. SHA-1, MD5, HMAC and PBKDF2 are pure Blood. |
| `mobile/primary/*` | P: error taxonomy, pairing method/challenge vocabularies, challenge support/response validation, location, continuation/timestamp validation, companion QR and pairing-code parsing, account/companion JID validation, key-index allocation, identity-parameter validation, PEM profile validation and HKDF derivation, pending/acknowledged companion, remove/hello/publish/code-notification models. ADV signing, DH/AEAD exchange, notification node parsing and IQ stanza building stay out. |
| `mobile/registration_wire/*` | P: endpoint paths, wire errors, form encodings, consent birth date and app-store age signal, verification method/platform/app version, header profile and request-token validation, common-field/builder validation, common form assembly, token-use and code normalization, request operations, context fingerprint, flash code, HTTP finish/attestation model, material persistence policy, wait/delivery hints, challenge decode, response status and endpoint-scoped decision. Envelope encryption, material snapshot serde, HTTP transport and response JSON parsing stay out; response inputs are extracted fields. |
| `history_sync.rs` inflate/extraction | P: bounded zlib inflate, protobuf varint/tag/field skipping, top-level walk with conversation counting, own pushname, NCT salt, bulk LID mapping, call-record count/byte budget with whole-harvest suppression, conversation metadata (chat id, message count, TC-token candidate, PN/LID mapping). Streaming windows, typed HistorySync/CallLogRecord decode, message-secret fast extraction and visitor sink density reserve stay out; conversation messages are counted and secret records stay empty. |

Slice 10f divergences: extracted response fields replace JSON
parsing; call records are counted by framing and budget only;
conversation message secrets are not extracted.

## Slice 10g covered

| Oracle file | Status |
|---|---|
| `wacore/src/download.rs` | P: media key expansion, buffered and incremental decrypt with hash checks and oracle error order, metadata validation, request preparation with static-URL allowlist and origin pinning, mobile HTTP profile. Proto `Downloadable` impls stay with the message parcel; the metadata record is the model. |
| `wacore/src/upload.rs` | P: buffered and incremental encrypt, sidecar windows, upload source offset. Writer destinations collapse to returned bytes. |
| `wacore/src/net.rs` | P: HTTP request/response/error records, `HttpClient` service effect with memory layer. Transport, racing, and streaming bodies stay host-side. |
| `src/download.rs`, `src/upload.rs`, `src/mediaconn.rs`, `src/http.rs` | P: status classification, retry/failover/refresh decisions, upload and resume request building, progress parsing, resume plan. Client orchestration and mediaconn refresh stay out. |
| `wacore/src/store/signal_cache.rs` flush | P: ordered flush engine over explicit record states and a scripted backend effect, version-matched clearing, sender-key phase independence, consumed-prekey probe/retirement, deletion marker restore, pre-wire gate. Checkout, identity journal, eviction timing, and chaos stay out. |
| `src/signal_flush.rs` | P: scheduler state word, arm/dirty/settle, retry backoff. Worker task and lifecycle gate stay out. |
| `wacore/src/session_engine/` | P: lifecycle state machine over explicit milliseconds, exchange/publication/retry typestates with opaque payloads. Simulator stays out. |
| `wacore/src/protocol/reconnect.rs`, `wacore/src/session.rs` | C. |
| `wacore/src/sync_engine/app_state.rs` | C over restated collection names. History admission landed in slice 10d. |

Slice 10g divergences: flush batch order is input order where the
oracle iterates hash sets; incremental crypto models retain bytes
instead of hash state, with identical emission and error order;
the flush engine result carries the first error message with the
final states where the oracle returns `Err` after mutating;
typestate payloads are opaque `u64`/`Vec<u8>` models; HTTP headers
are an ordered list where the oracle uses a map (replacement by
exact name); upload progress JSON extraction reads the three
string fields only.

## Slice 10j covered

| Oracle file | Status |
|---|---|
| `mobile/registration_wire/response.rs` | C: size limit, unique top-level keys, status/reason/login extraction, challenge decode, wait keys, retry_after, delivery hints, blocked screen, unknown retention, endpoint decision over the parsed model. JSON value parsing is a pure Blood model with serde_json value semantics (sorted object keys, nested duplicates last-wins, surrogate pairs, strict numbers, depth limit). |
| `src/upload.rs` response parsing | C: raw upload response (serde struct semantics, duplicate known field fails, unknown ignored) and progress JSON (status gate, resume complete/offset with Rust u64 parsing, every failure is NotFound). HTTP transport stays out. |
| `history_sync.rs` typed decode | P: HistorySync, Conversation (all scalar/string/bytes fields), HistorySyncMsg framing, Pushname, PhoneNumberToLIDMapping, CallLogRecord with participants, enum name tables with unknown values retained numerically, compressed entry over the existing inflate, stream split/drain with lenient per-conversation skip and strict remainder, unread-conversation remainder error. Nested message payloads (WebMessageInfo, protocol messages, ephemeral settings, thread additions, call guest info) stay opaque bytes/counts; visitor sink and message-secret extraction stay out. |
| `src/mediaconn.rs` refresh | P: cached model with auth-redacting debug, effective TTL and expiry over explicit milliseconds, invalidate fencing, single-flight claim/join, leader recheck, fetch sequence publication guard, finish/drop lease, waiter outcome and takeover, failure classification and shared-attempt rebuild, source service effect with memory layer. IQ fetch, timers and client orchestration stay out. |
| `wacore/src/store/signal_cache.rs` checkout/eviction | P: session entry states, checkout token allocation (wrapping, never zero, busy allocates), wire snapshot retention, eviction candidate selection and byte-cache eviction, put/delete/clear/discard, loaded install/peek, restore/cancel validation with pending-restore drain, cold checkout decision, backend service effect with memory layer. Identity journal, chaos, flush (slice 10g) and real store I/O stay out. |

Slice 10j divergences: JSON numbers keep raw text and convert only
integer forms (fraction/exponent and -0 never convert, matching
serde_json as_i64/as_u64); the JSON depth limit is a declared model
bound where serde_json recurses; nested history payloads are opaque
where the oracle decodes typed protos; mediaconn flight identity is
an explicit id and waiter counts are explicit where the oracle uses
shared futures; signal entry iteration is input order where the
oracle iterates hash maps; the mediaconn refresh runner collapses a
fetch failure to the shared-attempt class without the original
message; lock availability and timestamps are explicit inputs where
the oracle reads mutexes and clocks.
