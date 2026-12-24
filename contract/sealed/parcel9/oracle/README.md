# Oracle extractor (provenance)

Rust program that generates `../fixtures/*.json` plus `../checks.json`
and `../checks.md` by running the oracle `wacore/appstate` from the
whatsapp-rust checkout at commit
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2` (sibling directory
`whatsapp-rust-pin162a`). This is not port code. The Author must not
read it.

```sh
export PATH=$HOME/.cargo/bin:$PATH
export CARGO_TARGET_DIR=$PWD/.cache/oracle-target
cargo run --offline -j 1 --manifest-path contract/sealed/parcel9/oracle/Cargo.toml -- contract/sealed/parcel9/fixtures
python3 contract/sealed/parcel9/oracle/seal.py contract/sealed/parcel9
```

Regeneration needs a reseal and a note in `coverage.md`.
