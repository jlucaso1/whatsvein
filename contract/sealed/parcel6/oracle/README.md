# Parcel 6 oracle

Provenance tool only. Not part of the Blood port.

`src/main.rs` runs libcrux-ml-kem 0.0.12 `mlkem1024` (the whatsapp-rust
PQXDH backend, `wacore/libsignal/src/engine/kem.rs`) and cross-checks
every output against RustCrypto ml-kem 0.3.7 (the oracle portable
fallback, `engine/kem/portable.rs`). It emits keygen, encapsulate, and
tamper-decapsulate cases as JSON on stdout. Case 0 is the NIST ACVP
ML-KEM-keyGen-FIPS203 seed from the whatsapp-rust kem test.

`seal.py` runs the binary, computes the PQXDH/record/wire/node/gate
vectors from the whatsapp-rust constants, writes `fixtures/*.json`,
`checks.json`, `checks.md`, and reseals `MANIFEST.json` and
`MANIFEST.sha256`.

Build artifacts go to the repo-root `.oracle-target` and `.cargo-home`
directories, never inside this contract directory.
