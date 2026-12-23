# Oracle extractor (provenance)

Rust program that generates `../fixtures/*.json` plus `../checks.json` and `../checks.md` by running the oracle from the `whatsapp-rust` clone sibling of `whatsapp-blood` at commit `162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`.
Crates used are `wacore` and `wacore-binary`.
This is not port code. The Author must not read it.

```sh
export PATH=$HOME/.cargo/bin:$PATH
export CARGO_TARGET_DIR=$PWD/.cache/oracle-target
export CARGO_HOME=$PWD/.cache/cargo
cargo run --release --offline -j 2 --manifest-path contract/sealed/parcel8/oracle/Cargo.toml -- contract/sealed/parcel8/fixtures
python3 contract/sealed/parcel8/oracle/seal.py contract/sealed/parcel8
```

`Cargo.lock` is sealed and starts from the parcel 7 lock base with the root package renamed. Regeneration needs a reseal and a note in `coverage.md`.
