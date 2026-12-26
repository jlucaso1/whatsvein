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
