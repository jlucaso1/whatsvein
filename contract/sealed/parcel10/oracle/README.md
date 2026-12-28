# Oracle provenance

`seal.py` regenerates `../fixtures/*.json`, `../checks.json`,
`../checks.md`, `MANIFEST.json`, and `MANIFEST.sha256`.

Tables and rules were transcribed from whatsapp-rust at
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`: `wacore/src/types/jid.rs`,
`lid_pn.rs`, `presence.rs`, `wire_enums.rs`, `message_secret.rs`,
`wacore/src/store/error.rs`, `cache.rs`, the pure models in
`store/traits.rs`, and `wacore/binary/src/jid.rs`. Expected values are
computed in Python from those tables, independently of the Blood
candidate. The Rust oracle was read, not executed, for this slice.

```sh
python3 contract/sealed/parcel10/oracle/seal.py
```

Slice 10b: `seal10b.py` appends the store-effects fixtures and
checks and reseals the manifest. Run `seal.py` first, then
`seal10b.py`. Tables transcribed from `store/traits.rs`,
`store/device.rs`, `store/commands.rs`, `store/persistence.rs`,
`store/in_memory.rs`, and `store/signal_cache.rs` at the same pin;
the oracle was read, not executed.
Slice 10c adds `send_fixture.py`, transcribed from `wacore/src/send.rs`
and `send/{classify,dm,group,peer,status}.rs`, `wacore/src/messages.rs`
(participant hash), `wacore/src/protocol/{retry,nack}.rs`,
`wacore/src/types/message.rs` (addressing mode, message category),
`src/receipt.rs`, `src/retry.rs` (audience envelope, group retry
authorization), and `src/client/node_io.rs` (ack settlement). Same
pin, read not executed.

Slice 10d tables live in `seal_10d.py` (mobile environment,
registration, session and binding models, history-sync models,
media models), transcribed from the same pin; `seal.py` imports it
so one command regenerates every slice.

Slice 10e tables live in `seal_10e.py`, transcribed from
`send/classify.rs`, `send/encrypt.rs`, `send/resolved_devices.rs`,
stanza assembly in `send/{dm,group,peer,status}.rs`,
`store/ab_props.rs`, `client_profile.rs`, client-payload assembly in
`store/device.rs`, and `types/message.rs` edit/envelope models at the
same pin; expected protobuf and MD5 values computed in Python.
`seal_10e.py` runs after `seal.py` and `seal10b.py` and appends only
`10e.` / `invariant.10e.` checks, preserving earlier checks exactly.

Slice 10f: `seal_10f.py` appends the mobile token, primary,
registration-wire and history inflate/extraction fixtures and
checks after slice 10e and reseals the manifest. Run
`seal.py`, then `seal10b.py`, then `seal_10e.py`, then
`seal_10f.py`. Tables
transcribed from `mobile/token.rs`, `mobile/primary/*`,
`mobile/registration_wire/*` and `history_sync.rs` at the same
pin; the oracle was read, not executed.

Slice 10g tables live in `seal_10g.py` (media HTTP/crypto pure
models, signal-cache flush engine, session and sync engine state
models), transcribed from the same pin; run it last, after
`seal.py`, `seal10b.py`, `seal_10e.py` and `seal_10f.py`. It
appends the 10g checks and reseals the manifest.

Slice 10h: `seal_10h.py` appends the libsignal cipher operations,
prekey bundle processing, reporting token and plaintext padding
fixtures and checks after slice 10g and reseals the manifest. Run
`seal.py`, then `seal10b.py`, then `seal_10e.py`, then
`seal_10f.py`, then `seal_10g.py`, then `seal_10h.py`. Tables and
rules transcribed from `wacore/libsignal/src/protocol/`,
`wacore/src/prekeys.rs`, `wacore/src/reporting_token.rs` and
`wacore/src/messages.rs` padding at the same pin; the oracle was
read, not executed. Expected values are computed in Python
independently of the candidate.

Slice 10i: `seal_10i.py` appends the device resolution, proto
decode, ADV signing, DH/AEAD exchange and envelope encryption
fixtures and checks after slice 10g and reseals the manifest. Run
`seal.py`, then `seal10b.py`, then `seal_10e.py`, then
`seal_10f.py`, then `seal_10g.py`, then `seal_10i.py`. Tables and
rules transcribed from `wacore/src/adv.rs`,
`mobile/primary/{identity,pair_code,exchange}.rs`,
`mobile/registration_wire/envelope.rs`, `pair_code.rs` utilities,
`messages.rs` plaintext decode, `usync.rs`, the client context
resolver, `src/client/device_registry.rs` pure decisions, and the
Message and ADV schemas in `waproto/src/whatsapp.proto` at the same
pin; the oracle was read, not executed. X25519 and XEdDSA expected
values are computed in Python from RFC 7748 and the XEdDSA
specification, AES reuses the slice 10g fixture implementation, and
GCM/HKDF/PBKDF2 are computed from hashlib primitives, independently
of the candidate.

Slice 10j: `seal_10j.py` (with `seal_10j_history.py` and
`seal_10j_state.py`) appends the response JSON parsing, typed
history-sync decode, mediaconn refresh and signal-cache
checkout/eviction fixtures and checks after slice 10i and reseals
the manifest. Run `seal.py`, then `seal10b.py`, then
`seal_10e.py`, then `seal_10f.py`, then `seal_10g.py`, then
`seal_10h.py`, then `seal_10i.py`, then `seal_10j.py`. Tables and
rules transcribed from `mobile/registration_wire/response.rs`,
`src/upload.rs` response parsing, `history_sync.rs`,
`src/mediaconn.rs` and `wacore/src/store/signal_cache.rs` at the
same pin; the oracle was read, not executed.

Slice 10l: `seal_10l.py` appends the client orchestration core
fixtures and checks after P10-2911 and reseals the manifest. Run
the earlier seal scripts in order, then `seal_10l.py`. Tables and
rules transcribed from `src/client/lifecycle.rs`, `builder.rs`,
`session_state.rs`, `subsystem.rs`, `connection_scope.rs`,
`notification_scope.rs`, `interceptor.rs` and `adapters.rs` at the
same pin; the oracle was read, not executed.
Slice 10an: `seal_10an.py` appends the single-owner
client fixtures and checks after P10-4950 and reseals
the manifest, recording Blood 0.0.25. Rules transcribed
from `src/client/` ownership, `handle_success`
admission and login-counter gating in
`src/client/node_io.rs`, and the post-pairing 515
expected-disconnect lifecycle in
`src/client/lifecycle.rs` at the same pin; the oracle
was read, not executed. The fake-peer scenarios pin the
production regime the earlier bounded pumps missed:
repeated one-frame pumps, closed/timeout preservation,
error partial reports, success idempotence and the
uncapped driver re-running paired.
