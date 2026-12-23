# Parcel 1 binary

The `wacore/binary` codec in Blood, from `contract/sealed/parcel1/PUBLIC_SPEC.md`. Std only.

```bash
blood check
blood test
```

Sources: `node`, `jid`, `encode`, `decode`, `attrs_parser`, `stream`, `zlib`, `diagnostics`, `serde`, `errors`, and the token table in `tokens.blood`.

Ref types hold owned copies. Blood has no lifetimes here, so the behavior matches the borrowed Rust types.
