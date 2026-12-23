# parcel5-storage

Storage record codecs, reservation burn on reload, archived session
lookup and promotion, and a storage effect with an in-memory layer.
Behaviour follows the sealed parcel 5 contract
(`contract/sealed/parcel5/PUBLIC_SPEC.md`); divergences from the Rust
oracle, including its asymmetries, are bugs here.

Std and official Blood packages only. No third-party dependencies.

## Files

- `errors.blood` - error taxonomy and limits.
- `wire.blood` - storage protobuf reader and writers.
- `state.blood` - record types, message key forms, reservation helpers.
- `codec.blood` - session state, chain, pending prekey and message key codecs.
- `codec_records.blood` - session and sender record codecs with the reload burn.
- `codec_keys.blood` - prekey, signed prekey and identity pair codecs.
- `archive.blood` - archive ordering, install, materialize, promote and lookup.
- `store.blood` - `Storage` service, memory layer, load and store helpers, clock helper.

```bash
blood check
blood test
```
