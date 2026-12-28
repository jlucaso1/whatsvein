# parcel10-core

Core types, store pure models, store effects, device, commands,
persistence, pure backends, the send path pure core, and mobile,
history-sync and media pure models, encryption and stanza
preparation, AB props and client-payload assembly, mobile token,
primary and registration-wire, history extraction, media HTTP and
crypto, and the signal-flush, session and sync engines, slices 10a
through 10k of the core parcel:
Signal address and scoped session names over the JID model, LID-PN
learning sources, presence and receipt types, generated wire enums,
the validated message secret, store error taxonomy with busy-chain
classification, the cache service effect with a memory layer, and
the pure store models (packed prekeys, device info and list,
message-secret entries and merges, pending-inbound revision and
group sender, link preview settings). Behaviour follows the sealed
parcel 10 contract (`contract/sealed/parcel10/PUBLIC_SPEC.md`);
divergences from the Rust oracle, including its asymmetries, are
bugs here. Appstate is parcel 9 and stays out.

Std and official Blood packages only. No third-party dependencies.

## Files

- `jid.blood` - JID and server model, Signal addresses, scoped
  sessions, lock order, dedup, sender-key names.
- `lid_pn.blood` - learning source table, LID-PN entry.
- `presence.blood` - presence status, chat activity, receipt type.
- `wire_enums.blood` - generated protocol enums, receipt mode bits.
- `message_secret.blood` - 32 byte validated secret, redacted debug.
- `store_error.blood` - store error taxonomy, busy-chain rule.
- `cache.blood` - cache service effect, memory layer, TTL core.
- `store_models.blood` - packed prekeys and the pure store records.
- `device.blood` - device model, props override, cert chain, expiration.
- `device_command.blood` - device commands and pure transitions.
- `store_effects.blood` - store services as effects, batch helpers.
- `store_defaults.blood` - oracle trait defaults as derived helpers.
- `persistence.blood` - persistence init, dirty, save decisions.
- `in_memory_state.blood` - shared in-memory backend state.
- `in_memory_signal.blood` - in-memory signal store layer.
- `in_memory_protocol.blood` - in-memory protocol store layer.
- `in_memory_device.blood` - in-memory device and secret layers.
- `signal_cache.blood` - pure signal cache core and error models.
- `send_model.blood` - stanza constants and types, fanout and send
  error taxonomies, device partition and retention, participant
  hash, stale users, status assembly, pairwise retry validation.
- `send_retry.blood` - retry count admission, session recreation,
  retry reasons, key inclusion, audience envelope, group retry
  authorization.
- `send_receipt.blood` - receipt visibility and addressing, delivery
  model, nack reasons, ack settlement decision (phash bind, 421
  rollback) with its service effect and memory layer.

```bash
blood check
blood test
```

Slice 10d adds mobile, history-sync and media pure models:
`mobile_environment.blood` (endpoints, trust, binding digest),
`mobile_registration.blood` (pure registration workflow),
`mobile_session.blood` (platform, version, device profile, login
options, prologue, expiry policy), `mobile_binding.blood` (stored
session binding and PN validation), `history_models.blood` (lid
dedupe, secret bytes, records, visitor service effect, admission
and activity), and `media_models.blood` (media type table, error
taxonomies, route, encrypted length, media retry mapping). HTTP,
inflate, protobuf walks, cipher streams, token derivation and
handshakes stay out.

Slice 10e adds encryption and stanza preparation over proto
messages, AB props, and client-payload assembly:
`stanza_node.blood` (explicit stanza node model and canonical
render), `proto_message.blood` (field-presence proto model,
classification, meta, hide rule, edit inference, envelope
coherence), `encrypt_prepare.blood` (sender identity, recorded
errors, fan-out fold, session planning, prekey fetch decision,
chunk bounds), `stanza_prepare.blood` (resolved device sets,
DM/group/peer stanza assembly and policy decisions, status
participants), `ab_props.blood` (watched table, cache and
snapshot state, service effect with memory layer), and
`client_payload.blood` (profiles, base/login/registration
payloads, MD5 build hash, protobuf encoding). Cipher
operations, prekey bundle processing, reporting tokens,
plaintext padding, device resolution, transport and handshake
stay out.

Slice 10f adds mobile token, mobile primary, registration-wire and
history inflate/extraction pure models: `mobile_token.blood`
(pure SHA-1/MD5/HMAC-SHA1/PBKDF2, Android token, iOS registration
token), `mobile_primary.blood` and `mobile_primary_specs.blood`
(pairing vocabularies, QR and pairing-code parsing, identity
parameters, PEM profile, pending/acknowledged companion and
remove/hello/publish models), `registration_wire.blood`,
`registration_request.blood`, `registration_finish.blood` and
`registration_response.blood` (form encodings, consent, request
assembly, flash code, wait/delivery hints, response decision), and
`history_extract.blood` (bounded zlib inflate, protobuf field walk,
pushname, LID mapping, call-record budget and conversation metadata
extraction). ADV signing, DH/AEAD exchange, envelope encryption,
HTTP transport, typed protobuf decode and engines stay out.

Slice 10g adds media HTTP/crypto pure models, the signal-cache flush
engine, and session/sync engine state models: `media_crypto.blood`
(HKDF media keys, local AES-256-CBC, truncated HMAC, streaming
sidecar, incremental encryptor/decryptor), `media_http.blood`
(request/response/error records, HttpClient service effect with a
memory layer), `media_download.blood` (metadata validation, origin
pinned request preparation, static URL allowlist),
`media_upload.blood` (mobile media HTTP profile, upload/resume
requests and progress, status classification and retry decisions),
`signal_flush.blood` (ordered flush phases over explicit record
states, consumed-prekey probing and retirement, scheduler word),
`session_engine.blood` and `lifecycle.blood` (reconnect backoff and
the connection lifecycle state machine), `exchange_retry.blood`
(exchange, signal-publication and retransmission typestates), and
`sync_engine.blood` (app-state sync scope, reservation, outcome,
retry budget, bootstrap word, disposition, recovery, pagination).
Real HTTP transport, sockets, timers, and client orchestration stay
host-side.

Slice 10h adds libsignal cipher operations, prekey bundle
processing, reporting tokens and plaintext padding pure models:
`signal_error.blood` (protocol error taxonomy, identity change,
engine-error mapping), `signal_cipher.blood` (serialized
ciphertext validation, process-bundle/encrypt/decrypt/distribution
and group plans over explicit outcomes, `SignalCipher` service
effect with a scripted memory layer), `prekey_bundle.blood` and
`prekey_nodes.blood` (bundle record validation, digests, record
public-key extraction, fetch/upload nodes, fetch-response parse
with explicit signature and ADV outcomes), `reporting_token.blood`
(whitelist extraction, HKDF key, token generation, reporting
node), and `plaintext_padding.blood` (pad/unpad, SKDM wrapper,
context splice, DM plaintext pair). Engine cryptography stays in
parcels 3 and 6 behind the service effect; ADV validation, proto
decode and client orchestration stay out.

Slice 10i adds device resolution, proto decode, ADV signing,
DH/AEAD exchange and envelope encryption pure models:
`curve25519_core.blood` (parcel 3 curve arithmetic model),
`xeddsa_keys.blood` (Curve25519 key model, XEdDSA sign/verify,
AES-256-GCM/CTR, HKDF/HMAC helpers), `proto_wire.blood` (protobuf
wire reading/encoding and plaintext padding), `proto_decode.blood`
(Message decode into the field-presence model), `adv_identity.blood`
(ADV protobuf models, validation, key-index verification and
filtering), `adv_signing.blood` (signed companion identity building,
companion proof and primary self-identity validation),
`primary_exchange.blood` (pair-code PBKDF2/CTR wrapping, primary
hello DH/AEAD exchange, acknowledged companion proof decisions),
`registration_envelope.blood` (ephemeral X25519 registration
envelope seal/open), and `device_resolution.blood` (usync device
projection, lookup keys, chunk resolution, cleanup merging,
signed-bound migration, group normalization, resolver service effect
with memory layer). Libsignal cipher operations, prekey bundle
processing, reporting tokens, plaintext padding generation, response
JSON parsing, typed history-sync decode, real HTTP transport,
mediaconn refresh, signal-cache checkout/eviction, registry storage
and client orchestration stay out.

Slice 10j adds response JSON parsing, typed history-sync decode,
mediaconn refresh and signal-cache checkout/eviction pure models:
`json_value.blood` (JSON value model with serde_json semantics),
`response_json.blood` (registration response, upload progress and
raw upload response parsing), `history_typed_models.blood`,
`history_typed.blood` and `history_conversation_typed.blood`
(typed HistorySync/Conversation/call-log/pushname/LID-mapping
decode with stream split and remainder), `mediaconn_refresh.blood`
(expiry, invalidation fencing, single-flight refresh model with a
`MediaConnSource` service effect and memory layer), and
`signal_checkout.blood` (session checkout/restore/cancel, pending
restores, eviction candidates, `SessionCheckoutBackend` service
effect with memory layer). Real HTTP transport and client
orchestration stay out.

Slice 10k adds the real HTTP transport: `http_wire.blood` (URL
parsing, request encoding, response head parsing, content-length,
chunked and close-delimited body framing, and the pure exchange
state machine) and `http_live.blood` (the `HttpClient.Live` layer
over non-blocking std sockets with poll deadlines, HTTPS through
the official `pkg/tls.io` pinned in `package.lock`). Redirects
are never followed, non-2xx statuses return as responses, and
pooling, streaming download bodies and client orchestration stay
out.

Slice 10m adds registry storage, the identity continuity
journal and backend I/O pure models: `registry_topology.blood`
(member index, topology change log, group and DM memo validity),
`registry_storage.blood` (registry cache write decisions,
durable row reads and selection, error classification,
`RegistryStore` service effect with memory layer),
`identity_journal.blood` (append through changing guards,
snapshot, unchanged replay, compaction, checked primary change),
`backend_io.blood` (load/save/delete batch semantics, typed
device-list batches, account types, flush ordering,
`BackendIo` service effect with memory layer), and
`backend_chaos.blood` (chaos action table, failure selection,
gate release). Real SQLite, client orchestration and real HTTP
transport stay out.

Slice 10n closes the orchestration residues declared out
by 10l and 10m: `node_io_model.blood` (stanza
classification, dispatch routing, ack/nack gates, decrypt
desync, permit pools, stream-error table),
`app_state_client.blood` (collection set, failure
classification, key-request schedule, dispatch outcome,
log redaction), `lid_pn_client.blood` (write policy,
record outcomes, migration sweep, resolution, mapping
store effect), `messaging_model.blood` (payload gate,
burst planning, waiter registry, receipts tri-state, edit
routing, stanza-send effect), `extension_lifecycle.blood`
(scope state machine, construction, callback queue
pressure, lifecycle effect), `http_pool.blood` (pool
bounds and decisions, dispatchable latch, resource
report, streaming reader and effect), and
`sqlite_backend.blood` (real `BackendIo.Sqlite` layer over
the official `pkg/bsqlite`, oracle-shaped tables,
transactional batches). Sockets, tasks, timers, handler
bodies, the full SQLite store and socket reuse stay
host-side.

Slice 10o adds the real SQLite prekey store to
`sqlite_backend.blood`: oracle-shaped `prekeys` and
`signed_prekeys` tables, transactional batch store with the
uploaded flag, present-only batch load, update-only
mark-uploaded, batch remove, wrapped-i32 max id, and signed
prekey store/load/load-all/remove, all device-scoped. The
remaining store tables, migrations, reader pool and WAL
stay out.

Slice 10p adds SQLite WAL and the migration registry:
oracle pragma order, journal_mode WAL on open, reader-pool
decline decision, and the 42-migration registry with
pending computation in `sqlite_wal.blood`. Applying
migration SQL and a real reader pool stay out.

Slice 10q adds applying migrations: the 42 oracle up.sql
bodies embedded in `sqlite_migrations_sql.blood`, ledger
setup/read and transactional run_pending in
`sqlite_migrate.blood`, wired into store open. Down
migrations and a real reader pool stay out.

Slice 10r adds packed prekeys in SQLite and the singular
prekey store/remove in `sqlite_packed.blood`. Down
migrations, a real reader pool and kyber rows stay out.

Slice 10s adds kyber prekeys in SQLite: rows, latest
last-resort, id reservation, set plan and pq-migrated in
`sqlite_kyber.blood`. Down migrations and a real reader
pool stay out.

Slice 10t adds tc tokens in SQLite: get, get-many in
request order, put, delete, all jids, delete-expired,
store-received guard and touch-sender advance-only in
`sqlite_tc.blood`. Down migrations and a real reader
pool stay out.

Slice 10u adds msg secrets in SQLite: batch put with
conflict merge, get stored and delete-expired in
`sqlite_msg_secret.blood`. Down migrations and a real
reader pool stay out.

Slice 10v adds lid mappings and base keys in SQLite in
`sqlite_lid_base.blood`, plus the ensure-device-row
helper the lid foreign key needs. Down migrations and a
real reader pool stay out.

Slice 10w adds the remaining store tables and the real
reader pool: readers in `sqlite_reader.blood`,
sender-key-devices/retirement/device registry in
`sqlite_protocol_tables.blood`, sent and pending
messages in `sqlite_message_tables.blood`, and
app-state/link-preview/business-directory in
`sqlite_app_tables.blood`. Down migrations stay out.

Slice 10x adds live host orchestration: pooled HTTP
socket reuse in `http_pool_live.blood` and the
`HostHandler` frame pump in `host_orchestration.blood`.
Noise session, stanza handlers and keepalive scheduling
stay out.

Slice 10y adds live streaming download over the pooled
transport: bounded chunk drain, cap-as-EOF truncation
and strict checkin in `http_stream_live.blood`. Down
migrations stay out.

Slice 10z adds down migrations, wasa roots and chat
labels in `sqlite_migrations_down.blood` and
`sqlite_wasa_labels.blood`. Keepalive scheduling and
stanza handler bodies stay out.

Slice 10aa adds keepalive ping scheduling in
`keepalive.blood` and `keepalive_loop.blood`, and stanza
handler bodies with typed dispatch in
`stanza_handlers.blood`, `stanza_failure.blood` and
`stanza_dispatch.blood`. Message, notification, call and
ib bodies stay delegated.

Slice 10ab adds pending-inbound bounded and CAS in
SQLite in `sqlite_pending_cas.blood`: bounded and group
bounded reads, replace-if/delete-if, insert-batch-if-
missing and delete-batch-if. Device row, wasa
transitions and label views stay out.

Slice 10ac adds wasa root transitions and history JSON
in SQLite: `wasa_state.blood` (selection and ordering
state, the shared AppState/live transition, history
JSON encode/decode at the oracle serde shape) and
`sqlite_wasa_apply.blood` (apply in one immediate
transaction with retire and secret upsert merge,
rejection hydration, active-secret hydration). Chat
label views and app-state commit coupling stay out.
Slice 10ad adds the ib handler body in `ib_handler.blood`
(bulletin vocabulary, dirty bits and clean IQ, offline
preview and completion, edge routing, client expiration,
warn-once unsupported children) and the dirty-batch
decision core with the `IbHost` effect and live framed
clean exchange in `ib_dirty_batch.blood`. Message,
notification and call bodies stay delegated.

Slice 10ae adds leases, retry and the commit barrier in
`sqlite_lease_retry.blood`: pending-inbound lease ledger,
leased payload/record and owned mutation, retriable
classification and delay verdicts, the retry runner with
permit/backoff/cancellation events, the `CommitBarrier`
effect with site routing and local-commit gates, and live
barrier/locked-database proof over real SQLite. Message,
notification and call bodies stay delegated.
Slice 10af adds device row provisioning and
serialization in `sqlite_device.blood` and
`sqlite_device_codec.blood`: fresh-row layout, provision,
create, list, save, load, reset and remove with scoped
purge. Wasa transitions and label views stay out.
Slice 10ag adds the live host connection in
`wa_noise.blood`, `wa_handshake.blood`, `wa_ws.blood`,
`wa_ws_live.blood` and `wa_session.blood`: Noise XX, IK
and XXfallback with cert chain verification, RFC 6455
WebSocket client over plain or TLS sockets, endpoint
dial with edge routing, encrypted session send/receive,
keepalive pump over `HostHandler`, and bounded
reconnect. Pair IQ, stanza handling and chain
persistence stay with the caller.
Slice 10ah adds the message and notification handler
bodies in `message_handler.blood` and
`notification_handler.blood`, and the DM ping-pong
pipeline with its loopback fake-peer harness in
`dm_pipeline.blood`: pairwise decrypt through the
SignalCipher service, exact ping answered with pong,
delivery receipt and transport ack, bounded dedup.
Real session wiring, binary encoding and the host socket
stay out.
Slice 10ai adds chat label views and app-state commit
coupling in `chat_labels.blood` (label model, ordering,
view assembly, hash state wire) and
`sqlite_label_commit.blood` (label commit application
inside the fused version, directory and mutation MAC
transaction, custom and all-label view reads, regular
version delete clearing labels). The sync engine
producing label commits stays parcel 9.
Slice 10aj adds the binary stanza codec in
`wa_binary_tokens.blood`, `wa_binary_sorted.blood`,
`wa_binary.blood` and `wa_binary_decode.blood` (token
dictionaries, JID forms, plain pack, compressed unpack,
ping iq), and the DM host pump in `wa_dm_host.blood`
(session frames to binary stanzas to the DM pipeline and
back over the same Noise session). Real Signal, fanout,
retry/PDO, persistence and pair/post-auth stay out.
Slice 10ak adds pair IQ, post-auth and device/chain
persistence in `wa_pair.blood` (QR data, pair-device
refs and rotation, ack/error nodes, pair-success
extraction and crypto, sign response, device apply),
`wa_pair_code.blood` (Crockford code, companion
hello/finish IQs, primary_hello parse, stage-two
bundle, typed flow state), `wa_post_auth.blood`
(success plan in oracle order, passive/presence/
unified nodes, lid and login-counter apply),
`wa_pair_host.blood` (one bounded pump routing
pair-device, pair-success, success and message
stanzas, device row persisted in SQLite before the
sign response, identity/session chain records through
the SQLite backend), and `pair_example.blood`, a
runnable pairing example that only provisions the
local device row unless run with `--present` by the
account owner at the phone. Real Signal, fanout,
retry/PDO, initial app-state sync execution and real
account proof stay out.
Slice 10al adds the real Signal engine in
`signal_engine.blood`, `signal_session.blood` and
`signal_sender.blood` (X3DH, Double Ratchet, Sender
Keys, engine wire messages, restated from the sealed
parcel 3 surface) and the `SignalCipher.Real` layer in
`signal_real.blood` over explicit in-memory state, so
the DM pipeline and host pumps run real sessions. Store
persistence of session records, PQXDH, fanout and
retry/PDO stay out.
Slice 10am adds DM fanout, reply retry and PDO pending
device operations in `dm_fanout.blood` behind the DM
pipeline and host pump: per-device encrypt in one
stanza, receipt-pending retry under the same stanza
id, one prekey fetch per new device and one
placeholder resend per undecryptable message. The
pairing example now runs the real Signal layer.
Store persistence of queues and sessions, PDO
response handling and real account proof stay out.
Slice 10an adds the single-owner `WaClient` in
`wa_client.blood` and `wa_client_types.blood`: device,
pair-code flow, generation and latches, dedup, retry
and PDO queues, Signal state, keepalive and the reply
counter in one owner, with `pump`, continuous `run`
and `start_pair_code`; the tuple-threaded host pumps
are deleted and the pairing example drives `run`.
Store persistence of queues and sessions, PDO
response handling and real account proof stay out.
Slice 10ao resolves fanout devices in
`wa_device_host.blood` and `wa_dm_host.blood`: a
one-hour TTL device cache with LRU bounds, usync
devices-v2 queries with hash/ts hints, encrypt
bundle fetch for sessionless devices, companion ADV
validation from the response, and classic session
establishment with any Kyber key stripped (no
pqsupport requested). The pairing example enables
`device_resolution`.
Slice 10ap persists the retry and PDO queues in
SQLite (`wa_queue_store.blood`, restored on the
owner's first pump and written after every mutating
frame), processes PDO bundle answers, and executes
post-auth in oracle order through the opt-in driver
in `wa_post_auth_driver.blood` and
`wa_post_auth_exec.blood`: prekey upload contract,
offline-delivery wait, background queries and
initial app-state sync, each step recording a typed
outcome. The pairing example enables the driver.
Slice 10aq adds the prekey host and durable Signal
state: one-time prekey upload from the device
FIRST/NEXT watermarks (batch clamped to 812,
private keys persisted before the IQ, failed or
unknown ids abandoned and never re-offered),
encrypt-count forced upload with offline dedup,
digest 404 re-upload, signed rotation at 27 days
with stage/promote/prune and retention of three,
SQLite persistence of sessions, identities, sender
keys, prekeys and signed records with flush before
send, post-auth answer application (props hash,
privacy, own devices, initial sync versions,
tc-token prune), and retry receipts with a two-hour
sent store and PDO placeholder age gates. The
pairing example enables the prekey host; the
post-auth driver and device resolution stay opt-in
in `WaClient` defaults so the sealed wire shape
holds, and are on in the example.
Slice 10ar is the independent sealing pass:
`sqlite_atomic.blood` (one-transaction multi-table
writes), durable sent store and blocklist in
`wa_queue_store.blood` restored and persisted with
the queues, atomic Signal flush in
`wa_signal_store.blood`, digest-empty repair by
forced prekey re-upload, and audit fixes (exact PDO
sent-key clearing, rotation tombstone retention,
complete Signal change digest). App-state patch
application stays typed deferred: it needs the
app-state key share and the parcel 9 sync engine.
