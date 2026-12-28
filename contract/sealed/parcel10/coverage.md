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

## Slice 10h covered

| Oracle file | Status |
|---|---|
| `wacore/libsignal/src/protocol/operations.rs` | P: process-bundle, pairwise encrypt, decrypt dispatch/owned, signal and prekey decrypt, sender-key distribution, group encrypt/decrypt as admission and selection plans over explicit state and engine outcomes, plus the `SignalCipher` service effect with a scripted memory layer. Engine cryptography stays parcels 3 and 6. |
| `wacore/libsignal/src/protocol/messages.rs`, `error.rs`, `protocol.rs` | P: ciphertext types, serialized version/trailer validation over explicit decode outcomes, error taxonomy and messages, engine-error mapping, identity change, direction, PQ-ratchet and reservation constants. Wire view decode stays parcel 3. |
| `wacore/src/send/encrypt.rs` | P: encrypt-one enc-type classification and group entry expectation. Fan-out preparation landed in slice 10e. |
| `wacore/src/prekeys.rs` | P: bundle digests (SHA-1 and PQ SHA-256), prekey-record public-key extraction, fetch/upload node building, fetch-response parse with rejected devices, `:device` normalization, primary identity pre-pass and companion device-identity requirement. Signed-prekey signature verification and ADV certificate validation are explicit outcomes; the account key extracted from the blob is an explicit input. |
| `wacore/libsignal/src/protocol/records.rs` bundle | P: bundle record validation, Kyber attach/without, account identity, identity snapshot. |
| `wacore/src/iq/prekeys.rs` Kyber node | P: Kyber node build/parse and `<pqkey>`/`<pq>` bundle lookup. IQ specs landed in parcel 8. |
| `wacore/src/reporting_token.rs` | C over encoded message bytes: whitelist tree, HKDF info/key, extraction with stable order and recursion limit, should-include over the proto field-presence model, token calculate/generate, reporting node, context splice, secret extraction. Live secret generation needs `std.sys.Random`; the explicit form takes a fallback secret. |
| `wacore/src/messages.rs` padding | P: pad/unpad with version-3 bypass, encode-and-pad over pre-encoded content, SKDM wrapper, context splice padding, DM recipient/own-device pair, own-device wire framing. Typed proto encode/decode stays out. |

Slice 10h divergences: engine, signature-verification and ADV
outcomes are explicit inputs where the oracle calls parcels 3/6 and
the ADV validator; bundles and rejected devices keep input order
where the oracle collects a hash map (duplicate bundle JIDs replace
in place); the memory cipher layer replays scripted outcomes and
records calls; plaintext dispatch returns a route name where the
oracle has no plaintext ciphertext variant; reporting secret
extraction merges repeated context fields over encoded bytes where
the oracle reads the decoded proto.

## Slice 10i covered

| Oracle file | Status |
|---|---|
| `wacore/src/usync.rs`, `src/client/device_registry.rs` pure decisions | P: usync device-list projection over the stanza node model (grouped lists with phash and key-index bytes, flat device JIDs, hosted bit, require-complete error), LID mapping projection, user lookup keys (LID/PN/unknown/PN-only, canonical key, signal namespaces), chunk resolution against explicit LID-PN mappings, device-list containment and identity alias, cleanup merge/union and record equality, signed-timestamp migration preference, successful positions, group device normalization for LID/PN addressing modes, and the send-context resolver as a service effect with a memory layer. Registry storage, memoization, guards, topology and client orchestration stay out. |
| `wacore/src/messages.rs` plaintext decode, `waproto/src/whatsapp.proto` Message schema | P: padding removal with the oracle error taxonomy, protobuf wire reading (varint, tag, length-delimited, fixed, group skipping, unknown fields, recursion bound, wire-type validation, packed uint32), and Message decode into the slice 10e field-presence model: field names by number, FutureProof/DeviceSent/Comment wrappers decoded recursively, extracted scalars classification reads, and classification integration (stanza/media type, hide rule). Typed decode of every submessage stays parcel 4. |
| `wacore/src/adv.rs`, `wacore/src/mobile/primary/identity.rs` | C for the pure core: account/device/key-index signature prefixes and messages, ADV protobuf encode/decode, `validate_adv_with_identity_key` (Valid/Invalid/NoAccountKey, hosted prefixes, trusted-key pinning, empty in-blob key), key-index list decode and verification (ordinary, hosted, typed), device filtering by key index, effective account type and account-type change predicates, building signed companion identity and signed key-index list with explicit signing randomness, companion proof verification, and primary self-identity validation under both profiles. XEdDSA sign/verify over the parcel 3 curve model; X25519 and AES-GCM from Blood std. |
| `wacore/src/mobile/primary/pair_code.rs`, `exchange.rs`, `wacore/src/pair_code.rs` utilities | C for the pure core: pair-code PBKDF2-HMAC-SHA256 derivation, AES-256-CTR ephemeral wrap/unwrap, primary hello preparation (code normalization, companion ephemeral DH with low-order rejection), bundle completion (HKDF bundle key, AES-256-GCM open, identity binding, ADV secret derivation), companion-side bundle sealing, and acknowledged-companion proof exchange decisions (reference/device binding, primary identity pinning, target selection, ambiguity, rejection, malformed and size-budget outcomes over explicit prekey-response records). IQ stanza building stays parcel 8; entropy, salt and IV are explicit inputs. |
| `wacore/src/mobile/registration_wire/envelope.rs` | C: ephemeral X25519 registration envelope seal with form-limit, invalid server key and all-zero agreement rejection, zero-nonce AES-256-GCM under the raw shared secret, URL-safe padded base64 wire form, plus inverse open/decode helpers for hosts. HTTP transport and body attestation stay out. |

Slice 10i divergences: proto decode lands in the slice 10e
field-presence model with classification scalars, not full typed
decode of every submessage (parcel 4 owns the typed schema); device
resolution is pure decisions over explicit mappings, records and
response records, with registry storage, memoization, guards and
orchestration host-side; chunk resolution returns chunk order where
the oracle collects a hash set; companion proof response parsing
takes explicit prekey-response records (IQ stanza building stays
parcel 8 and bundle parsing is not duplicated); signing randomness,
pair-code salt/IV and envelope secret are explicit inputs, with live
Random forms only where implemented; registration envelope
open/decode are inverse host helpers where the oracle surface only
seals; pair-code unwrap of a wrong-length blob maps to
`Authentication` instead of exposing the oracle
`PairCodeError::InvalidWrappedData` taxonomy; the primary hello
normalized code is recomputed from the input because the existing
pairing-code model's normalized form is private; the ADV builder
produces regular E2EE/omitted types while hosted prefixes live in
validation and message construction; envelope and exchange secrets
are values, not linear consumed types, so callers must not reuse
ephemeral material. No real HTTP, socket, timer, task, registry or
transport behavior is modeled.

Slice 10i out, declared: libsignal cipher operations, prekey bundle
processing, reporting tokens, plaintext padding generation, response
JSON parsing, typed history-sync decode, real HTTP transport,
mediaconn refresh, signal-cache checkout and eviction, and client
orchestration.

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

## Slice 10k covered

| Oracle file | Status |
|---|---|
| `wacore/src/net.rs` HttpClient contract | C: GET/POST `execute`, POST-only `execute_upload` with explicit content-length, redirects never followed (3xx returned), non-2xx returned as responses, timeout taxonomy (`Timeout` vs `Adapter`). A live `HttpClient.Live` layer carries the effect over non-blocking std sockets with poll deadlines; the memory layer stays. |
| `http_clients/ureq-client/src/lib.rs` | P: 2 GiB default success body cap, 64 KiB best-effort non-2xx body truncation keeping the status after truncation or read failure, 10 s connection budget including TLS divided across resolved addresses, no global/read timeout by default, unsupported-method and streaming-method refusals with oracle messages, upload content-length never chunked. Wire encoding, response head parsing and content-length/chunked/close framing are pure models; HTTPS runs through the official `pkg/tls.io` with the system trust store and ALPN `http/1.1`. Loopback tests and sealed checks cover the live plain-HTTP path including upload. |
| `src/http.rs` | C: status constants and `HTTP status {status}` message already landed in slice 10g; the live layer returns statuses for the caller to classify. |

Slice 10k divergences: no connection pooling or reuse (one
connection per request, `connection: close`, where the oracle
pools up to 3 idle connections); no streaming download body (the
effect model has no streaming operation, so `supports_streaming`
is false where the oracle adapter reports true; upload streaming
is real); caller `host`, `content-length`, `connection` and
`transfer-encoding` headers are replaced by transport-owned
values; URL parsing reuses the stricter media URI gate and
refuses userinfo; response heads are capped at 64 KiB and 256
headers; interim 1xx heads are skipped and 101 is final;
`execute_upload` takes the whole body as bytes and refuses a
declared length that differs from it, where the oracle streams a
reader; TLS trust roots load per HTTPS request; Blood TLS
(`pkg/tls.io`, pinned in `package.lock`) is early pre-alpha and
unaudited, and a cold package cache needs `blood pkg fetch`
before check. Live HTTPS against a public endpoint, proxies,
HTTP/2, content decoding and client orchestration stay out.

## Slice 10l covered
| `src/client/lifecycle.rs` | P: shutdown/logout reports and cleanliness, deregistration gate, run completion and protocol terminal reasons, conflict classification, connect refusal and admission, run-loop post-attempt and backoff-wait decisions, connection-end unexpected classification, reachability and terminal/shutting-down predicates, ordered shutdown/reconnect/pause/connect/cleanup step plans, watchdog recycle and pause fencing decisions, connect error chain rendering. Sockets, tasks, timers, keepalive and the read loop stay host-side. |
| `src/client/builder.rs` | P: client options and defaults, ack queue limits, presence/noise-cert/PQ policies, offline drain permit resolution, extension registry with last-wins and accumulating setters, clock alignment and persisted-role validation, build validation in oracle order with the assembly step plan, construction guard and build consumption. Assembly, service startup, plugin/extension-lifecycle installation and durability-probe execution stay host-side; only the probe admission decision is modeled. |
| `src/client/session_state.rs` | P: driver claim/release/cancel over the sealed lifecycle engine with direct-reader pause-exit consumption, cleanup ownership, terminal verdict, backoff release/penalty, pause/resume, expected/intentional disconnect, authentication claim/admit, generation advance and lifecycle-to-connect error mapping. Atomics, locks and notifiers are explicit state. |
| `src/client/subsystem.rs` | P: notification type wire table, claim overlap detection, first-match dispatch, hook order and memory rows, attachment lookup. Subsystem state payloads and async handlers stay with their subsystems. |
| `src/client/connection_scope.rs` | P: bound connection capture, currency check, account binding match/current and retirement decision over explicit socket ids and generations. |
| `src/client/notification_scope.rs` | P: scope currency and admission run decision (cancelled/completed/pending). |
| `src/client/interceptor.rs` | P: interception decision and scope, offer classification for connection-critical tags and server ping, acknowledgement class, registry with handle-removal ids and first-handled chain walk over scripted decisions. |
| `src/client/adapters.rs` | P: signal maintenance currency and begin-loop decisions, migration hook scope, companion account lock decision, batch-safe flush routing, pre-wire gate including sender-key deletion tolerance, adapter part lists, per-key lock registry, flush service effect with memory layer. Semaphore waits and storage I/O stay host-side. |
Slice 10l divergences: host objects (runtime, transport, socket,
hooks, handlers, subsystems) are presence flags and ids; shutdown
signals, generations, lock availability and clock readings are
explicit inputs where the oracle reads atomics and clocks;
durations are milliseconds; error payloads keep a detail string
where the oracle keeps typed sources; the interceptor chain walk
takes scripted per-id decisions; assembly and teardown are ordered
step plans the host executes. Declared out: `node_io`,
`app_state`, `device_registry`, `lid_pn`, `voip`, `messaging`,
real sockets/tasks/timers, plugin and extension-lifecycle
installation, and durability-probe execution.

## Slice 10m covered
| `src/client/device_topology.rs`, `src/client/member_index.rs` | P: topology generation and bounded fingerprint log with floor eviction, data and forget entries, global poison and oversized-change poison, `unchanged_for`, `touched_since` (data only), `touch_count_since`, member index sorted deduplication and intersection, large-change filter with exact verification, registry cache write decisions (guarded insert, batch insert failed positions, invalidate, evict with suppression, unguarded publish and invalidate-published, batch invalidate as one change, promote without topology). Registry mutex leases, sender-key pending state and host cache callbacks stay out. |
| `src/client/device_registry.rs` storage and memoization | P: group and DM memo validity (bypass, hit, restamp with fetch-max, miss absent/group-info/identity/topology, complete-only store admission, member-set construction in both namespaces), durable row reads (single first usable row, checked propagation, unchecked warn-and-continue, include-empty, batch filtering, cache promotion), durable row selection over aliases, backend error classification for logs, primary-device existence, `RegistryStore` service effect with memory layer. Guarded-write publication phases, patch add/remove orchestration and migration stay with client orchestration (slice 10l). |
| `wacore/src/store/signal_cache.rs` identity continuity | C for the journal core: changing and changing-primary append, snapshot pinning during active mutations, primary snapshot, unchanged and unchanged-primary replay, compaction at capacity with floor and primary-floor metadata, active-primary survival, unscoped reset, guard drop, checked primary change, unavailable continuity, bootstrap epoch check. Fingerprints are explicit inputs; the process-local hash seed stays host-side. Identity persistence workers and batch bootstrap storage stay with backend I/O below. |
| `wacore/src/store/traits.rs` backend batch defaults | P: load/save/delete batch semantics over explicit backend state (present-only loads in request order, aligned loads, default-loop failure keeps earlier writes, transactional all-or-nothing override model, duplicate keys last-wins, absent deletes are not errors), prekey batch store/mark-uploaded update-only/remove/max-id, atomic Kyber retirement refusal on the default backend, device-list batch reads, typed device-list batch count validation before any write, account-type preserve/store/clear beside the row with unknown never read as E2EE, delete clearing the type, conservative signal-state default and fail-closed enumeration default, `BackendIo` service effect with memory layer and scripted failure points. |
| `wacore/src/store/signal_cache.rs` flush order, `signal_cache_durability_chaos.rs` | P: flush phase order with prekey retirement after sessions durable, phase admission, gate release only after a successful pre-wire flush, crash reload keeping durable rows only, busy retry decision, chaos action table over SplitMix64 draws, failure selection for a pending gate, pending-flush failure choice, chaos publish rule. The chaos harness itself (real cache, backend and ratchets) stays out. |
Slice 10m divergences: fingerprints are explicit inputs where
the oracle hashes with a process-local seed, so collision
behavior is modeled by equal inputs rather than reproduced;
registry key fingerprinting is a stable model hash for the
single-key record path; journal and topology capacities are
explicit state fields defaulting to the oracle constants so
compaction is checkable at small bounds; journal heap bytes
charge live entries where the oracle charges vector capacity;
member-index probes scan where the oracle binary-searches, with
identical answers; batch failure points and cache-write
confirmations are explicit inputs where the oracle calls host
backends; the backend state is one explicit record where the
oracle spreads tables across trait implementations; chaos
outcomes are decision models, not a running harness. No real
SQLite, socket, timer, task or file I/O is modeled.
Slice 10m out, declared: real SQLite and every other real
backend, client orchestration (slice 10l), real HTTP transport
(slice 10k).

## Slice 10n covered
| Oracle file | Status |
|---|---|
| `src/client/node_io.rs` | P: stanza tag vocabulary, ping and connection-critical classification, message-handler reach, group-notification queue gate, inline-processing decision, dispatch route and generic-ack cancellation, transport-ack and nack gates, interceptor-claim settlement, frame routing, decrypt outcome with the five-failure desync streak, idle buffer gap, permit pools and suspension verdict, ack burst cap, outbound-teardown and deferred-ack admission, read-loop exit/error taxonomy, stream-error decision table, group-repair window, critical-collection plan constants, server-time offset. Read loop, sockets, tasks and handler bodies stay host-side. |
| `src/client/app_state.rs` | P: collection set algebra over reservation ranks, refused-retryable projection, sync failure taxonomy with stale projection and processing-error routing, global IQ refusal classification with one-hour backoff cap, sync-still-owed, authoritative snapshot discard, unserved snapshot marking, key-request classification, peer finalization, dedup window, missing-key filtering, patch-send decision, sync query plan, dispatch outcome, log fingerprint/redaction/index shapes with the eight-part cap. Workers, IQs, timers and storage stay host-side; the fingerprint key is explicit. |
| `src/client/lid_pn.rs` | P: learning-source write policy, stale-source timestamp, record decision with migration work, batch dedup last-LID-wins in input order, migration-pending clearing, warm-up pending classification and chunk bound, migration sweep completion, identity step and device range, learning error taxonomy, migration-mapping filter, encryption/DM-wire/recipient resolution, namespace swap, pair currency, shared identity, `LidPnStore` service effect with memory layer. Cache, locks, usync and migration workers stay host-side. |
| `src/client/messaging.rs` | P: plain payload gate and packing, scoped-send and account-bound admission, send-scope capture, accepted point, burst plan and result alignment, burst gate, sent-node observation, unified-session decision, waiter registry (guarded insert, phash replace, generation-scoped removal, take), protocol receipt and server reaction plans, chatstate dispatch and mailbox bound, receipts-active tri-state, edit routing/creator/secret classification, stanza-send service effect with memory layer. Noise socket, sender task and encryption stay host-side. |
| `src/client/extension_lifecycle.rs` | P: connection scope state machine with notification rules, construction activation/wait, install outcome taxonomy, scope registry begin/find/close, ready publication admission, callback queue pressure policy and shutdown compaction, callback timeout outcome, dropped-callback warning, `ClientLifecycle` service effect with memory layer. Handlers, tasks and timers stay host-side. |
| `http_clients/ureq-client`, `wacore/src/net.rs` | P: pool bounds (3 idle, 2 per host, 16 KiB buffers, lazy 15 s expiry), Connection-close token rule, dispatchable latch, resource report, checkout/checkin decisions with close/truncation drops, streaming GET gate, cap-bounded streaming reader with EOF-at-cap, chunk plan, `HttpStream` service effect with memory layer. Socket reuse stays with the host transport; the sealed 10k live layer keeps one connection per request and `supports_streaming` false. |
| `storages/sqlite-storage` | P+C: real `BackendIo.Sqlite` layer over official `pkg/bsqlite` (single official dependency, pinned in `package.lock`) carrying the 10m batch semantics transactionally on oracle-shaped identities/sessions/sender_keys/group_metadata tables with device-id scoping, oracle connection defaults as pragmas, table whitelist SQL shapes, engine-to-store error mapping with busy wording. Full multi-table store, migrations, reader pool and WAL management stay out. |
Slice 10n divergences: host objects (sockets, tasks, timers,
handlers, caches) are presence flags, ids and explicit
millisecond inputs; the log fingerprint key is an explicit
input where the oracle generates a process-local secret;
missing-key filtering keeps request order where the oracle
swap-removes; pool reuse order and expiry are decision
models, not a socket pool; the streaming reader models
EOF-at-cap over explicit reads; SQLite opens per operation
with schema creation instead of pooled connections and
migrations, and omits the device foreign key.
Slice 10n out, declared: real sockets/tasks/timers for
client orchestration, handler bodies, VoIP (parcel 11),
the full SQLite store surface, proxies, HTTP/2.

## Slice 10o covered
| Oracle file | Status |
|---|---|
| `storages/sqlite-storage` | P+C: real `prekeys` and `signed_prekeys` tables in the `BackendIo.Sqlite` file over official `pkg/bsqlite`, oracle-shaped DDL, transactional batch store with uploaded flag, present-only batch load, update-only mark-uploaded, batch remove, wrapped-i32 max id, signed store/load/load-all/remove, all device-scoped. Remaining store tables, migrations, reader pool, WAL and packed prekeys stay out. |
Slice 10o divergences: batch load keeps request order with
duplicates where the oracle `IN` query leaves order
unspecified; load-all orders by the stored wrapped id where
the oracle leaves order unspecified; the uploaded flag gains
a support reader the oracle does not expose for regular
prekeys; SQLite still opens per operation with schema
creation instead of pooled connections and migrations.
Slice 10o out, declared: remaining SQLite store tables,
historical-database migrations, reader pool, WAL
management, packed prekeys, live socket reuse and client
orchestration tasks.

## Slice 10p covered
| Oracle file | Status |
|---|---|
| `storages/sqlite-storage` | P+C: pragma set and order, journal_mode WAL on open read back from a real file, reader-pool decline decision with oracle reasons, 42-migration registry with pending filter. Applying migration SQL, remaining tables and a real reader pool stay out. |
Slice 10p divergences: pkg/bsqlite rejects temp_store and
journal_size_limit as unsupported, so the applied pragma
set skips exactly those two while the oracle list stays
sealed as the model; SQLite still opens per operation
instead of pooled connections.
Slice 10p out, declared: applying migration SQL bodies
over historical databases, remaining SQLite store tables,
real reader pool, packed prekeys, live socket reuse and
client orchestration tasks.

## Slice 10q covered
| Oracle file | Status |
|---|---|
| `storages/sqlite-storage` | P+C: 42 up.sql bodies embedded verbatim as statement lists, ledger setup/read in oracle shape, run_pending applying pending migrations in registry order each in its own transaction with ledger insert, store open running pending after pragmas and WAL. Down migrations and a real reader pool stay out. |
Slice 10q divergences: statement whitespace collapsed and
line comments dropped, so stored DDL text differs from the
oracle only in comments; candidate files written before
this slice without a ledger are not upgraded, where the
oracle only ever opens ledgered files; SQLite still opens
per operation instead of pooled connections.
Slice 10q out, declared: down migrations, real reader
pool, packed prekeys, live socket reuse and client
orchestration tasks.

## Slice 10r covered
| Oracle file | Status |
|---|---|
| `storages/sqlite-storage` | P+C: store_packed_prekeys expanding present records at their ids (removed slots skipped) into the transactional upsert with uploaded flag, singular store_prekey/remove_prekey device-scoped with wrapped-i32 ids. |
Slice 10r out, declared: down migrations, real reader
pool, kyber prekey rows, live socket reuse and client
orchestration tasks.

## Slice 10s covered
| Oracle file | Status |
|---|---|
| `storages/sqlite-storage` | P+C: kyber row store insert-or-nothing with identical-resend no-op and different-record InvalidConfig rollback, load, mark uploaded, remove, latest last-resort order, id reservation wrapping at 2^24-1, set plan and pq-migrated over kyber_state. |
Slice 10s divergences: set-plan without a state row
surfaces as a Database store error where the oracle
propagates diesel NotFound.
Slice 10s out, declared: down migrations, real reader
pool, live socket reuse and client orchestration tasks.

## Slice 10t covered
| Oracle file | Status |
|---|---|
| `storages/sqlite-storage` | P+C: tc_tokens get, get-many in request order, put upsert, delete, all jids, delete-expired with both-buckets-stale rule and count, store-received placeholder/timestamp guard, touch sender advance-only with placeholder insert, all device-scoped. |
Slice 10t divergences: updated_at wall-clock stamps are
explicit inputs; get-many queries per jid on one open
instead of chunked IN lists, same answers; all-jids is
ordered by jid where the oracle leaves order unspecified.
Slice 10t out, declared: down migrations, real reader
pool, remaining store tables, live socket reuse and
client orchestration tasks.

## Slice 10u covered
| Oracle file | Status |
|---|---|
| `storages/sqlite-storage` | P+C: msg_secrets batch put with stored count and conflict merge (secret replaces, zero expiry forever, later deadline wins, message_ts advance-only), get stored with message_ts 0 as absent, delete-expired with count, device-scoped. |
Slice 10u divergences: duplicate keys in one batch apply
in order per row where the oracle writes one multi-row
statement per chunk; same merged result.
Slice 10u out, declared: down migrations, real reader
pool, remaining store tables, live socket reuse and
client orchestration tasks.

## Slice 10v covered
| Oracle file | Status |
|---|---|
| `storages/sqlite-storage` | P+C: lid_pn_mapping batch put with created_at preserved on conflict, get by lid, get by phone newest first, get all; base_keys save with created_at preserved, has-same, delete, delete-expired with i32 cutoff wrap and count, device-scoped. |
Slice 10v divergences: ensure-device-row inserts the
fresh empty device row the lid foreign key needs, where
the oracle creates it through the full device save;
get-all is ordered by lid where the oracle leaves order
unspecified; base-key created_at stamp is an explicit
input.
Slice 10v out, declared: down migrations, real reader
pool, remaining store tables, live socket reuse and
client orchestration tasks.

## Slice 10w covered
| Oracle file | Status |
|---|---|
| `storages/sqlite-storage` | P+C: reader pool with decline, bounded round-robin checkouts and writer fallback; sender_key_devices, group_retirement_intents, device_registry with typed account types, sent_messages, pending_inbound_messages, app_state_keys/versions/mutation_macs at blob level, link_preview_settings and business directory replace-if-match. |
Slice 10w divergences: reader connections open per
checkout and an exhausted pool refuses where the oracle
waits on its semaphore; pkg/bsqlite rejects PRAGMA
query_only, so write refusal is enforced at the reader
API layer before any SQL runs; latest sync key id does
not skip undecodable blobs; timestamps arrive as
explicit inputs.
Slice 10w out, declared: wasa_active_roots, chat label
entries, device provisioning/serialization, pending
bounded/CAS, app-state wire decode and label commit
coupling, down migrations, live socket reuse and client
orchestration tasks.

## Slice 10x covered
| Oracle file | Status |
|---|---|
| `http_clients/ureq-client`, `wacore/src/net.rs` | C: live socket reuse in the pooled `HttpClient` layer over plain and TLS connections, keep-alive wire mode, reuse only after clean framing without `connection: close`, pool bounds 3 idle / 2 per host / lazy 15 s expiry, one fresh redial when a reused socket fails before any response byte. |
| `src/client/node_io.rs` host dispatch | P+C: `HostHandler` capability and bounded frame pump over a live socket with 3-byte transport framing, reply frames, stop, clean EOF, partial-frame and deadline outcomes. Handler bodies stay host-side. |
Slice 10x divergences: the pump dispatches whole
transport frames; noise decryption and stanza routing
stay with the session engine and host handlers. Pool
eviction drops the oldest idle connection; a request
carrying `connection: close` bypasses the pool.
Slice 10x out, declared: noise handshake and session
engines, stanza handler bodies, keepalive ping
scheduling, down migrations, wasa roots, chat labels.

## Slice 10y covered
| Oracle file | Status |
|---|---|
| `wacore/src/net.rs`, `http_clients/ureq-client` | P+C: live streaming download over the slice 10x pooled transport, sharing its idle pool cell: GET-only gate, decoder drain in bounded chunks as bytes arrive, shared cap reading as EOF with truncation, checkin only after fully consumed framing with no close token, truncation, leftover or EOF completion, stale pooled retry once. The pooled layer reports streaming support. |
Slice 10y divergences: the streaming effect returns the
chunk list, so incremental delivery is observable through
chunk bounds and cap-as-EOF, not a callback; a mid-body
read failure surfaces as an error instead of partial
chunks; streaming checkin is stricter than pooled
execute on leftover bytes and HTTP/1.0 persistence.
Slice 10y out, declared: down migrations, wasa roots,
chat labels, keepalive ping scheduling and stanza
handler bodies.

## Slice 10z covered
| Oracle file | Status |
|---|---|
| `storages/sqlite-storage` down migrations, wasa roots, chat labels | P+C: down bodies verbatim with revert last/one/down-to, wasa root rows, chat label entries and projection columns. Device row, pending CAS, wasa transitions and label views stay out. |

## Slice 10aa covered
| Oracle file | Status |
|---|---|
| `wacore/src/protocol/keepalive.rs`, `wacore/src/protocol/health.rs`, `wacore/src/iq/keepalive.rs`, `src/keepalive.rs`, `wacore/src/stats.rs` watchdog anchors | P: interval draw, dead-socket predicate and arming, connection health, maintenance cadence, probe gate, IQ error classification and benign teardown, ping spec, RTT-midpoint server-time offset, loop tick begin/complete as typed state, retention cutoff plan, session-maintenance gate, cache sweep order. Sockets, tasks, timers and entropy stay host-side; readings and the draw are explicit inputs. |
| `src/handlers/router.rs`, `basic.rs`, `iq.rs`, `presence.rs`, `chatstate.rs`, `wacore/src/iq/chatstate.rs`, `wacore/src/stanza/connect_failure.rs`, stream-error and success admission in `src/client/node_io.rs` | P: router fallback and modeled tags, presence and chatstate bodies with typed parse errors, iq shutdown/ping/pong/delegation, connect-failure parse and reason/temp-ban tables with event choice, stream-error extraction into the sealed decision table, success admission gates, typed dispatch effect with memory layer. Message, notification, call and ib bodies stay delegated; pair IQ handling and post-authentication orchestration stay out. |
Slice 10aa divergences: monotonic readings are explicit
milliseconds; the interval draw is an explicit uniform
input; presence `last` keeps parsed seconds without the
oracle timestamp range drop; chatstate registration count
saturates at zero; dispatch events are summary strings
through the sink effect.
Slice 10aa out, declared: message, notification, call and
ib handler bodies, pair IQ handling, success
post-authentication orchestration, device row, pending
CAS, wasa transitions and label views.

## Slice 10ab covered
| Oracle file | Status |
|---|---|
| `storages/sqlite-storage/src/bounded_pending_query.rs`, pending surface in `sqlite_store.rs`, `InsertMissingPending` in `upsert_queries.rs`, `pending_group_sender` in `wacore/src/store/traits.rs` | P+C: bounded read with the CASE shape (non-BLOB distinct from oversized, inclusive limit), group bounded alias discovery in one transaction, replace-if/delete-if immediate-transaction CAS with the already-replaced shortcut, insert-batch-if-missing with local-commit gate and partial commit on conflict, delete-batch-if declined under barrier or below two rows with continue-past-conflict. Insertion timestamps and commit-barrier state are explicit inputs; leases and retry machinery stay host-side. |
Slice 10ab divergences: the hashed current revision is
computed from the bounded payload in Blood instead of in
the Diesel value buffer, so an in-limit payload
materializes where the oracle hashes in place; the
oversized and non-BLOB refusal is identical. Insert
timestamps are always written explicitly.
Slice 10ab out, declared: device row provisioning and
serialization, wasa transitions and history JSON merge,
chat label views and app-state coupling, message,
notification, call and ib handler bodies.

## Slice 10ac covered
| Oracle file | Status |
|---|---|
| `wacore/src/store/traits.rs` wasa state, `storages/sqlite-storage` wasa surface | P+C: history JSON at the oracle serde shape with strict decode, apply in one immediate transaction (decode, transition, retire, secret upsert with zero expiry and caller timestamp under the msg-secret merge, root row upsert), rejection writes nothing and hydrates existing state, hydration with validated active secret, sqlite wasa support over the trait default. |
Slice 10ac divergences: history decode error reasons are
candidate wording after the oracle prefix, not serde
messages; secret upserts run per row instead of chunked
multi-row statements, same merged result; the caller
timestamp is an explicit input.
Slice 10ac out, declared: chat label views and app-state
commit coupling, device row provisioning and
serialization, message, notification, call and ib
handler bodies.
## Slice 10ad covered
| Oracle file | Status |
|---|---|
| `wacore/src/stanza/ib.rs`, `wacore/src/iq/dirty.rs`, `src/handlers/ib.rs` | P+C: bulletin vocabulary with unknown fallback, dirty bit parse and grouped clean IQ, bulletin body as typed actions (dirty barrier split, handler-gated event, edge routing gate, offline preview wrapping counts and first-batch gate, offline completion and flush decision, client expiration set/clear/silent rules, warn-once tos and recovery-nonce without payload, unknown skip), dirty-batch decision core (scope admission, timed-out newsletter split, groups refresh withholding, bound clean warning, syncd resync retention), `IbHost` effect with memory layer, typed dispatch routing ib to the body, and a live framed clean exchange over loopback with socket reuse, empty batch sending nothing, and reply timeout as failure. |
Slice 10ad divergences: scope, shutdown, handler
presence, held expiration, version, wall time and batch
observations are explicit inputs; warn-once assumes WARN
logging enabled; the live reply check is over the
rendered node, the binary stanza codec stays parcel 1.
Slice 10ad out, declared: message, notification and
call handler bodies, pair IQ and post-authentication
orchestration, real server or account proof, app-state
resync execution (parcel 9).

## Slice 10ae covered
| Oracle file | Status |
|---|---|
| `wacore/src/store/traits.rs` pending lease, `storages/sqlite-storage/src/sqlite_store.rs` retry/barrier, `storages/sqlite-storage/src/shared.rs` | P+C: lease keepalive identity and charge with clone-without-reacquire and last-clone freeing, leased payload/record and owned mutation operation/lease extraction, retriable only for unknown kind with locked/busy wording, checkout as connection error, five retries (six attempts, 10/20/40/80/160 ms, warn from second failure) with exhaustion carrying op/count/last cause, permit dropped before backoff and cancellation during backoff, barrier awaited after write commit under the permit (build after migrations, write retry/blocking, shared run, snapshot) and never on reads, barrier failure wrapped post-commit with the row committed live, config builder, sibling/shared preservation and local-commit gates, and a real locked database classifying retriable then succeeding. |
Slice 10ae divergences: the lease owner is an explicit
ledger identity and charge where the oracle holds an
opaque keepalive; permit, cancellation and attempt
outcomes are explicit state where the oracle runs async
workers under a semaphore; the barrier wrapper detail
carries the source text after the oracle message where
the oracle nests it as a source chain.
Slice 10ae out, declared: async runtime and
blocking-worker plumbing, connection-init hooks, device
row provisioning and serialization, message, notification
and call handler bodies, real server or account proof.
## Slice 10af covered
| Oracle file | Status |
|---|---|
| `storages/sqlite-storage/src/database.rs`, `sqlite_store.rs` device surface, `upsert_queries.rs` DeviceWrite/LoadDevice, `bounded_mobile_binding.rs`, `wire.rs` cert chain | P+C: fresh-row layout, provision exact id, AUTOINCREMENT create, exists, list summaries, full save upsert and load with oracle degradations and length validation, guarded 1 MiB mobile binding projection, cert chain wire codec, client expiration JSON, status privacy mode admission, reset/remove with account-scoped purge including conditional label and retirement tables. |
Slice 10af divergences: the fresh device is an explicit
input (entropy host-side); the sealed Device carries the
mobile binding as opaque text, so admission is a JSON
object and binding field validation against keys stays
with the mobile slices; key-pair decode checks length
only, not curve-point validity; status privacy admission
checks proto shape and mode presence, not nested fields.
Slice 10af out, declared: wasa transitions and history JSON merge, chat
label views, message, notification, call and ib handler
bodies.
## Slice 10ag covered
| Oracle file | Status |
|---|---|
| transport endpoints, connection header, edge routing, Noise runner, cert chain, pattern selection, framing | P+C: XX/IK/XXfallback client and responder with strict cert verification, transport ciphers, coalescing framing, edge-routing pre-intro and ED parameter, pattern selection over the device, transient/timeout/crypto-fatal classification, RFC 6455 upgrade and decoder with fragmentation and refusals, live session over a real socket (XX, IK, fallback, endpoint fallback), keepalive pump and bounded reconnect, all against an in-process loopback responder. |
Slice 10ag divergences: endpoints dial sequentially
where the oracle races them; no TLS session resumption
across dials; no PQ handshake patterns; the keepalive
ping payload is caller-supplied plaintext because the
binary stanza codec is parcel 1.
Slice 10ag out, declared: pair IQ, stanza and message
handler bodies, cert chain persistence by the caller,
real account or endpoint proof.

## Slice 10ah covered
| Oracle file | Status |
|---|---|
| `src/handlers/message.rs`, `src/handlers/notification/mod.rs`, `src/client.rs` ack encoding, `src/receipt.rs` delivery receipt | P+C: message body parse with non-AD chat, device-keeping sender, participant/recipient/type/category/timestamp/offline/push-name, enc extraction direct-then-participants, chat classification, missing-from drop; notification route table with devices refusal, raw-event fallback and subsystem claim; transport ack node (class/id/to, own-PN from only message/status, participant/recipient echo, type echo except encrypt notification); delivery receipt eligibility and node; conversation/extended/wrapper text extraction and conversation encoding; bounded FIFO dedup; DM ping-pong pipeline over SignalCipher and DmOutbound effects with reply, receipt, ack order, duplicate re-ack, and unacked failure paths; loopback fake-peer harness proving ping to pong locally. |
Slice 10ah divergences: the loopback cipher is a declared
harness fake (HMAC keystream, sequence, tag), not Signal;
the pipeline answers one pairwise device copy, where the
oracle fans out to every recipient and own device; ping
matching is exact after trim, case-insensitive, a bot
rule with no oracle counterpart; dedup commits only after
reply, receipt and ack land, where the oracle durability
machinery is subsystem-scale.
Slice 10ah out, declared: real session engine wiring
behind SignalCipher, binary node encoding, host socket,
pair IQ, VoIP, group/status/newsletter/peer processing,
retry receipts, PDO, read receipts, dispatch rewiring,
real account proof.

## Slice 10ai covered
| Oracle file | Status |
|---|---|
| `wacore/src/types/labels.rs`, `storages/sqlite-storage/src/sqlite_store.rs` label surface, `storages/sqlite-storage/src/wire.rs` HashStateWire | P+C: label model with custom predicate, ordering and view assembly with consistency gates, hash state proto wire with 128-byte hash refusal, label commit application (replace, zero baseline, matching projection, stale projection deletion, empty tableless projection, ordered ops), fused commit transaction (version row, label stamp flags, directory blob with missing-device error, patch and snapshot MAC batches, label-less regular snapshot projection deletion), regular version delete clearing entries, and custom/all view reads with stamp and blob gates, all live over real SQLite. |
Slice 10ai divergences: hash state map entries encode
in key order where the oracle iterates a hash map, same
decoded state; the view read holds one deferred
transaction snapshot where the oracle reads one compound
select; membership ordering ranks servers by the parcel
10 enum order.
Slice 10ai out, declared: sync engine label extraction
and write-back (parcel 9), guarded labels rebuild,
alias cache resolution, directory preparation inside
the recovery commit, pair IQ, VoIP, real account proof.

## Slice 10aj covered
| Oracle file | Status |
|---|---|
| `wacore/binary` token dictionaries, node codec, format pack/unpack (parcel 1 sealed surface) | P+C: single/double/sorted token tables restated standalone, list/binary/packed string forms, JID pair, AD/interop/FB JID forms, StanzaNode encode/decode with depth, leftover, invalid-token and truncation refusals, plain format pack, compressed format unpack through bounded inflate, keepalive ping iq node and payload. |
| `src/client/node_io.rs` session frame to stanza dispatch, DM slice of it | P+C: decrypted Noise frames decode to binary stanzas, message stanzas run the sealed DM pipeline, outbound reply/receipt/ack binary-encoded back over the same session in order, non-message counted, decode failure counted and unacked, dedup window returned for reconnect; fake-peer loopback proof over a real socket with the declared loopback cipher (presence counted, duplicate acked not re-answered, garbage counted). |
Slice 10aj divergences: StanzaNode attr values are
strings, so JID-shaped values encode through the oracle
string-to-JID form and decode to their render; the
oracle NodeValue JID/string distinction is not carried.
Empty children collapse to empty content on decode, as
in the parcel 1 surface.
Slice 10aj out, declared: real Signal behind
SignalCipher, fanout, retry/PDO, device/chain
persistence, pair/post-auth, VoIP, group/status/
newsletter/peer processing, real account proof.

## Slice 10ak covered
| Oracle file | Status |
|---|---|
| `wacore/src/pair.rs`, `src/pair.rs` | P+C: QR data make/parse, pair-device refs with 60s/20s rotation and exhaustion decision, ack/error nodes, pair-success extraction (device-identity, jid/lid, biz, platform, client-props lid-migrated), pair crypto (ADV HMAC hosted prefix, account signature, companion device signature), pair-device-sign response, device apply. |
| `wacore/src/pair_code.rs`, `src/pair_code.rs` | P+C: Crockford encode/validate, companion_hello/finish IQ builders, hello ref parse, primary_hello parse, stage-two bundle with new ADV secret, typed flow state with validity, attempt cap and timeouts. |
| `src/client/node_io.rs` handle_success, `wacore/src/iq/passive.rs`, `src/features/presence.rs`, `wacore/src/ib.rs` | P+C: post-auth plan in oracle order (lid, login counter when paired, unified, prekey gate, active, offline wait, background queries, initial sync gate, connected), passive/active, presence and unified session nodes, device apply. |
| `src/pair.rs` host flow over 10ag session and 10aj codec | P+C: bounded pump routing pair-device/pair-success/success/message, device row persisted in SQLite before the sign response, success persistence, identity/session chain records scoped in SQLite; fake-peer loopback proof pair to post-auth to DM ping with the declared loopback cipher. |
Slice 10ak divergences: signing and bundle randomness
are explicit inputs where the oracle draws entropy;
background query and initial app-state sync execution
stay with their engines, named in the plan; the DM
cipher is the declared loopback fake.
Slice 10ak out, declared: real Signal, fanout,
retry/PDO, mobile primary pairing, passkey/shortcake,
VoIP, real account proof. The pairing example is
prepared and owner-gated, never run here against a
real account.

## Slice 10al covered
| Oracle file | Status |
|---|---|
| `wacore/libsignal` engine (parcel 3 sealed surface) | P+C: HKDF/HMAC chain, root, message and sender expansions, AES-256-CBC over the sealed media block, Signal/prekey/sender-key wire messages, classic X3DH initiator/responder with signed-prekey verification, Double Ratchet with skipped keys, receiver cap, future limits, duplicate/tamper refusal with state unchanged, reservation gate, prekey establishment, Sender Keys distribution/encrypt/decrypt, restated standalone for parcel 10. |
| `wacore/libsignal/src/protocol/operations.rs` adapter surface | P+C: `SignalCipher.Real` layer over explicit in-memory state: bundle processing with first-use identity pinning and replacement refusal, kyber refusal, prekey-wrapped encrypt until the peer answers, responder establishment consuming the one-time prekey with consumed-id reporting, group sender-key operations, live entropy through `std.sys.Random`. Fake-peer ping to pong over Noise with real Signal on both ends (pkmsg in, msg reply). |
Slice 10al divergences: sessions and sender-key records
live in layer state, not yet in the sealed SQLite store;
identity trust is first-use pinning with replacement
refused. The responder wire vector is computed
independently in the seal script (X25519, HKDF, HMAC,
AES-256-CBC, proto framing).
Slice 10al out, declared: archived-session search,
PQXDH/kyber sessions, fanout, retry/PDO, VoIP, real
account proof.

## Slice 10am covered
| Oracle file | Status |
|---|---|
| DM send fanout (`dm_fanout_decision`, participant assembly, encrypt-per-device) | P+C: pong encrypts once per recipient and own-other device in one stanza through the real SignalCipher, bundle targets establish sessions, unkeyed targets drop partial, unresolved or recipient-less fanout sends nothing. |
| Retry (`MAX_RETRY_COUNT`, receipt settlement) | P+C: reply pending under its stanza id until receipt, missing receipt resends under the same id with receiver dedup answering once, send failure stays due, attempts cap drops exhausted. |
| `src/pdo.rs` placeholder resend, prekey fetch | P+C: one pending prekey fetch per newly observed device flushed as the fetch-prekeys request and cleared on bundle apply; one placeholder-resend peer-data-operation per undecryptable message, exact oracle protocol-message encoding, encrypted to the own primary. |
Slice 10am divergences: fanout targets, retry and PDO
queues are explicit in-memory state, not yet in the
sealed SQLite store; device resolution and bundle
fetch transport stay with their sealed models and the
host. The placeholder proto vector is encoded
independently in the seal script.
Slice 10am out, declared: PDO response handling,
history sync, store persistence of sessions and
queues, PQXDH/kyber sessions, VoIP, real account
proof. The pairing example runs the real Signal layer
and stays owner-gated, never run here against a real
account.

## Slice 10an covered
| Oracle file | Status |
|---|---|
| `src/client/` Client ownership, `src/client/node_io.rs` handle_success, `src/client/lifecycle.rs` post-pairing 515 | P+C: one WaClient owns device, pair-code, generation, expect-disconnect/authenticated latches, dedup, fanout retry/PDO, Signal, keepalive and reply counter; one-frame pumps pair by code and QR to the latch, success under the latch or repeated is ignored without a login bump, closed/timeout and store errors preserve processed state with a partial report, retry/PDO drain after frames and on expiry, receipts clear retry, the continuous driver runs past 64 frames and re-runs paired on a second connection to connected ping-pong. |
Slice 10an divergences: clock readings are injected per
pump where the oracle reads its runtime clock; fanout
targets stay explicit config; PDO fetch ops drain once
until bundle apply. The checks were written against
this target API before the owner landed and fail on the
pre-10an tree by the missing WaClient names.
Slice 10an out, declared: app-state initial sync
execution, background query execution beyond the plan,
device resolution and bundle fetch transport, PDO
response handling, store persistence of sessions and
queues, kyber bundles, VoIP, real account proof.
