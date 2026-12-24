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
Slice 10f: `seal_10f.py` appends the mobile token, primary,
registration-wire and history inflate/extraction fixtures and
checks after slices 10a to 10d and reseals the manifest. Run
`seal.py`, then `seal10b.py`, then `seal_10f.py`. Tables
transcribed from `mobile/token.rs`, `mobile/primary/*`,
`mobile/registration_wire/*` and `history_sync.rs` at the same
pin; the oracle was read, not executed.
