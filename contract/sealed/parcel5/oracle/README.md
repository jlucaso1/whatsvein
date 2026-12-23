# Oracle extractor (provenance)

Rust program that generates `../fixtures/*.json` plus `../checks.json` and `../checks.md` by running the oracle from the `whatsapp-rust-55e9b981` clone sibling of `whatsvein`.
Crates used are `wacore-libsignal` only.
This is not port code. The Author must not read it.

```sh
export PATH=$HOME/.cargo/bin:$PATH
export CARGO_TARGET_DIR=$PWD/.cache/oracle-target
export CARGO_HOME=$PWD/.cache/cargo
cargo run --release --offline -j 2 --manifest-path contract/sealed/parcel5/oracle/Cargo.toml -- contract/sealed/parcel5/fixtures
python3 contract/sealed/parcel5/oracle/seal.py contract/sealed/parcel5
```

`Cargo.lock` is sealed. Regeneration needs a reseal and a note in `coverage.md`.
Cross checks inside the extractor abort on disagreement between replicas and live oracle output. The replicas cover stored message key expansion and seed retention, reservation trust on decode, archive promotion by composition of materialize, remove and install, and session matching against the protocol `has_session_state` result.
