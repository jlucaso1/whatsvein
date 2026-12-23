# Oracle extractor (provenance)

Rust program that generates `../fixtures/*.json` plus `../checks.json` and
`../checks.md` by executing the oracle in the sibling `whatsapp-rust` clone
at the commit pinned in `../MANIFEST.json`: `wacore-libsignal` engine
(`engine::pairwise`, `engine::sender`, `engine::wire`, `engine::state`,
`engine::rustcrypto`) and core keys (`core::keys`).

It is not port code. The author front must not read this directory; it
receives only `PUBLIC_SPEC.md`.

## Reproduce

```sh
export CARGO_TARGET_DIR=$PWD/.oracle-target
cd oracle
cargo run --release --offline -j 2 -- ../fixtures
cd .. && python3 oracle/seal.py .
```

`Cargo.lock` is sealed and pins the oracle dependency versions. The
extractor is deterministic: every random fill comes from a seeded source in
`src/common.rs`, and cross-validation replicas (X3DH initial secrets, root
step, message-key and sender-key expansions, zero-salt HKDF) abort the
extraction if they diverge from the real engine sessions.
