# Parcel 4 waproto + appstate

Protobuf wire codec, schema-driven messages, and app-state crypto core in Blood, from `contract/sealed/parcel4/PUBLIC_SPEC.md`. Std only.

```bash
blood check
blood test
```

Sources: `wire` (errors, options, raw fields), `schema` (generic codec), `schema_*` (generated tables), `aes` (AES-256-CBC), `appstate` (keys, LTHash, MACs, hash state), `record` (record encode/decode).
