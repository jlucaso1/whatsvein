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

Slice 10d tables live in `seal_10d.py` (mobile environment,
registration, session and binding models, history-sync models,
media models), transcribed from the same pin; `seal.py` imports it
so one command regenerates every slice.
