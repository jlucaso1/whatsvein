# parcel10-core

Core types and store pure models, slice 10a of the core parcel:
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
