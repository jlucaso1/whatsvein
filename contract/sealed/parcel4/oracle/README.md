# Oracle extractor (provenance)

Rust program that generates `../fixtures/*.json` plus `../checks.json` and `../checks.md` by running the oracle from the `whatsapp-rust` clone sibling of `whatsapp-blood`.
Crates used are `waproto`, `wacore-appstate`, and `wacore-libsignal` for CBC record crafting.
This is not port code. The Author must not read it.

```sh
export PATH=$HOME/.cargo/bin:$PATH
export CARGO_TARGET_DIR=$PWD/.cache/oracle-target
export CARGO_HOME=$PWD/.cache/cargo
cargo run --release --offline -j 2 --manifest-path contract/sealed/parcel4/oracle/Cargo.toml -- contract/sealed/parcel4/fixtures
python3 contract/sealed/parcel4/oracle/seal.py contract/sealed/parcel4
```

`Cargo.lock` is sealed and starts from the parcel 1/2 lock base. Regeneration needs a reseal and a note in `coverage.md`.
Cross checks inside the extractor abort on disagreement between the generic group walker and generated message decode.
