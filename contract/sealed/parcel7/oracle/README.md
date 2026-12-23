# Oracle extractor (provenance)

Rust program that generates `../fixtures/*.json` plus `../checks.json` and `../checks.md` by running the oracle from the `whatsapp-rust` clone sibling of `whatsapp-blood`.
Crates used are `wacore` and `wacore-binary`, plus `wacore-libsignal` types through the `wacore` re-export. The enc selection walk from top crate `src/message.rs` is reimplemented in the extractor over oracle nodes. It cross-checks against `categorize_enc_nodes` and against the oracle selection test shape, and aborts on disagreement.
This is not port code. The Author must not read it.

```sh
export PATH=$HOME/.cargo/bin:$PATH
export CARGO_TARGET_DIR=$PWD/.cache/oracle-target
export CARGO_HOME=$PWD/.cache/cargo
cargo run --release --offline -j 2 --manifest-path contract/sealed/parcel7/oracle/Cargo.toml -- contract/sealed/parcel7/fixtures
python3 contract/sealed/parcel7/oracle/seal.py contract/sealed/parcel7
```

`Cargo.lock` is sealed. Regeneration needs a reseal and a note in `coverage.md`.
