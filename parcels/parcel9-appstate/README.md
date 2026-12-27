# parcel9-appstate

Appstate sync actions, validation and patch processing in Blood, from
`contract/sealed/parcel9/PUBLIC_SPEC.md`. Std only.

```bash
blood check
blood test
```

Sources: `schemas` (collections, patch names, scopes, index parts,
lookups, sanitize), `schemas_registry*` (generated registry, regenerate
with `codegen_schemas.py`), `schemas_unlisted` (`label_message`),
`model` and `proto` (Syncd shapes and wire codec), `wire` (protobuf
framing), `validation` (presence and batch validation, diagnostic
effects), `crypto`, `aes` and `record` (keys, MACs, LTHash, record
encode/decode), `processor` (snapshot and patch processing, key-id
collection, mutation summary), `node` and `patch_decode` (patch-list
node parsing).
Slice 9d adds `sync_store` (`AppSyncStore` effect and oracle
defaults), `sync_memory` (atomic in-memory backend),
`sync_engine` (scope, outcome, retry budget/backoff,
disposition, recovery gates) and `sync_dispatch` (ordered
dispatch queue, ack, ordered multi-collection run).
Slice 9f adds `wasa_root` (WASA root selection and
ordering transitions, entry validation, ordered revisions),
`wasa_manager` (per-bot cache, resync claim, pending replay,
resolution refusals) and `labels` (label_edit/label_jid
extraction, commit application, ordering, view assembly).
Slice 9e adds `blob_download` (validated external blob plan,
signed pinned URLs, integrity before plaintext), `blob_fetch`
(verified-plaintext cache, budgeted host-walking driver,
scripted loopback fetch) and `key_request` (typed IQ
construction, peer finalization, dedup, correlation, timeout,
delivery, rotation, scripted loopback peer).
Slice 9g adds `label_write` (label write-back mutations with
exact index and SyncActionValue bytes, guarded batch,
guard/confirmation verdicts, inbound label dispatch).
Slice 9h adds `directory` (business directory model,
announced merge, mutation parse, roster reads),
`directory_apply` (change application verdicts, events,
assignment write mutation) and `directory_json` (durable
JSON shape, strict decode).
Slice 9i adds `media_conn_refresh` (typed connection,
expiry, request/response, single-flight refresh state,
invalidation and publication fences), `media_conn_driver`
(fetch effect, scripted loopback, blob download through
the refreshed route) and `snapshot_recovery` plus
`snapshot_recovery_apply` (recovery proto, refusal
vocabulary, outstanding-ask registry, apply with stale
discard, winner selection and atomic baseline commit).
