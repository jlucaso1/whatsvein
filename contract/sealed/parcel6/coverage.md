# Parcel 6 coverage

## Oracle sources

- KEM math: FIPS 203 ML-KEM-1024, anchored by the NIST ACVP
  ML-KEM-keyGen-FIPS203 vector (group 3 case 51) embedded in the
  whatsapp-rust `engine/kem.rs` test. Encapsulate and decapsulate
  vectors from libcrux-ml-kem 0.0.12 `mlkem1024` (the whatsapp-rust
  native backend), asserted equal to RustCrypto ml-kem 0.3.7 (the
  oracle portable fallback) in the oracle binary.
- PQXDH transcript, wire fields, record codec, node shape, gates:
  `wacore/libsignal/src/engine/{kem,pairwise,codec,wire,state}.rs`,
  `wacore/libsignal/src/protocol/records.rs`,
  `wacore/src/iq/prekeys.rs` at the pinned whatsapp-rust checkout.

## Check kinds

- `constants.table` - sizes, id limit, version, info string, gate
  defaults and ceilings, error renderings.
- `kem.keygen` - NIST anchor plus three deterministic seeds, full
  encapsulation key equality.
- `kem.encapsulate` - ciphertext hash and shared secret per case.
- `kem.decapsulate_tamper` - implicit rejection secrets.
- `kem.decapsulate_roundtrip` - decapsulation of oracle ciphertexts.
- `kem.errors` - short and empty keys, modulus-violating key, short
  and empty ciphertexts.
- `pqxdh.transcript` - classic and PQ, with and without one-time DH.
- `pqxdh.errors` - all-zero DH output.
- `record.encode` / `record.decode` / `record.errors` - storage codec
  bytes, round trip, id limit, missing field, bad timestamp, bad
  length.
- `wire.suffix` / `wire.fields` / `wire.errors` / `wire.version` -
  fields 7 and 8, completeness, id range, wrong types, version byte.
- `node.valid` / `node.malformed` / `node.id_bytes` - node parse rules.
- `gates.props` / `gates.id_at` / `gates.request_error` - clamping,
  wraparound, rejection classification.
- `invariant.kem_roundtrip` - deterministic seed loop with tamper.
- `invariant.record_roundtrip` - deterministic record loop.

## Not covered

- Double Ratchet behavior after establishment (parcel 3).
- Upload orchestration and server state (spec section 6 covers only
  the gate arithmetic).
- Timing side channels beyond the constant-time compare/select care
  in decapsulation; Blood has no timing harness.
