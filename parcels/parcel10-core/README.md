# parcel10-core

Core types, store pure models, store effects, device, commands,
persistence, pure backends, the send path pure core, and mobile,
history-sync and media pure models, and encryption and stanza
preparation, AB props and client-payload assembly, slices 10a
through 10e
of the core parcel:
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
