# Parcel 6 sealed checks

| ID | Kind | Case | Fixture | Assert |
|---|---|---|---|---|
| P6-001 | constants.table | constants.all | constants.json | sizes, limits, version, info string, and error messages match the oracle constants |
| P6-002 | kem.keygen | kem.keygen.nist | kem.json | public_key(nist seed) equals the NIST ACVP encapsulation key byte for byte |
| P6-003 | kem.keygen | kem.keygen.case1 | kem.json | public_key(seed) equals the oracle encapsulation key byte for byte |
| P6-004 | kem.keygen | kem.keygen.case2 | kem.json | public_key(seed) equals the oracle encapsulation key byte for byte |
| P6-005 | kem.keygen | kem.keygen.case3 | kem.json | public_key(seed) equals the oracle encapsulation key byte for byte |
| P6-006 | kem.encapsulate | kem.encapsulate.case0 | kem.json | encapsulate(ek, m) ciphertext hash and shared secret match the oracle |
| P6-007 | kem.encapsulate | kem.encapsulate.case1 | kem.json | encapsulate(ek, m) ciphertext hash and shared secret match the oracle |
| P6-008 | kem.encapsulate | kem.encapsulate.case2 | kem.json | encapsulate(ek, m) ciphertext hash and shared secret match the oracle |
| P6-009 | kem.encapsulate | kem.encapsulate.case3 | kem.json | encapsulate(ek, m) ciphertext hash and shared secret match the oracle |
| P6-010 | kem.decapsulate_tamper | kem.decapsulate_tamper.case0 | kem.json | decapsulate(seed, tampered ct) equals the implicit rejection secret |
| P6-011 | kem.decapsulate_tamper | kem.decapsulate_tamper.case1 | kem.json | decapsulate(seed, tampered ct) equals the implicit rejection secret |
| P6-012 | kem.decapsulate_tamper | kem.decapsulate_tamper.case2 | kem.json | decapsulate(seed, tampered ct) equals the implicit rejection secret |
| P6-013 | kem.decapsulate_tamper | kem.decapsulate_tamper.case3 | kem.json | decapsulate(seed, tampered ct) equals the implicit rejection secret |
| P6-014 | kem.decapsulate_roundtrip | kem.decapsulate.roundtrip | kem.json | decapsulate(seed, encapsulate(ek, m).ct) returns the encapsulated secret |
| P6-015 | kem.errors | kem.encapsulate_short_public | errors.json | malformed input fails with the oracle error message |
| P6-016 | kem.errors | kem.encapsulate_modulus | errors.json | malformed input fails with the oracle error message |
| P6-017 | kem.errors | kem.encapsulate_empty_public | errors.json | malformed input fails with the oracle error message |
| P6-018 | kem.errors | kem.decapsulate_short_ct | errors.json | malformed input fails with the oracle error message |
| P6-019 | kem.errors | kem.decapsulate_empty_ct | errors.json | malformed input fails with the oracle error message |
| P6-020 | pqxdh.transcript | pqxdh.classic3 | pqxdh.json | initial_secrets returns the oracle root, chain key, and version |
| P6-021 | pqxdh.transcript | pqxdh.classic4 | pqxdh.json | initial_secrets returns the oracle root, chain key, and version |
| P6-022 | pqxdh.transcript | pqxdh.pq3 | pqxdh.json | initial_secrets returns the oracle root, chain key, and version |
| P6-023 | pqxdh.transcript | pqxdh.pq4 | pqxdh.json | initial_secrets returns the oracle root, chain key, and version |
| P6-024 | pqxdh.errors | pqxdh.zero_dh1 | pqxdh.json | an all-zero DH output fails with the crypto error message |
| P6-025 | record.encode | record.encode.valid | record.json | encode_kyber_record emits the oracle storage bytes |
| P6-026 | record.decode | record.decode.valid | record.json | decode_kyber_record returns the oracle record |
| P6-027 | record.errors | record.id_limit | record.json | malformed record fails with the oracle error message |
| P6-028 | record.errors | record.missing_seed | record.json | malformed record fails with the oracle error message |
| P6-029 | record.errors | record.bad_timestamp | record.json | malformed record fails with the oracle error message |
| P6-030 | record.errors | record.short_seed | record.json | malformed record fails with the oracle error message |
| P6-031 | wire.suffix | wire.suffix.valid | wire.json | encode_kyber_suffix emits fields 7 and 8 in oracle form |
| P6-032 | wire.fields | wire.fields.valid | wire.json | decode_kyber_fields returns the oracle id and ciphertext |
| P6-033 | wire.errors | wire.fields.incomplete_id | wire.json | malformed wrapper fields fail with the oracle error message |
| P6-034 | wire.errors | wire.fields.incomplete_ct | wire.json | malformed wrapper fields fail with the oracle error message |
| P6-035 | wire.errors | wire.fields.id_limit | wire.json | malformed wrapper fields fail with the oracle error message |
| P6-036 | wire.errors | wire.fields.id_wrong_type | wire.json | malformed wrapper fields fail with the oracle error message |
| P6-037 | wire.version | wire.version.cases | wire.json | version byte helpers match the oracle framing |
| P6-038 | node.valid | node.valid | node.json | parse_kyber_node accepts the oracle node shape |
| P6-039 | node.malformed | node.id_limit | node.json | parse_kyber_node returns none for the malformed entry |
| P6-040 | node.malformed | node.id_short | node.json | parse_kyber_node returns none for the malformed entry |
| P6-041 | node.malformed | node.value_short | node.json | parse_kyber_node returns none for the malformed entry |
| P6-042 | node.malformed | node.signature_short | node.json | parse_kyber_node returns none for the malformed entry |
| P6-043 | node.id_bytes | node.id_bytes | node.json | kyber_node_id_bytes truncates to 3-byte big-endian like the oracle |
| P6-044 | gates.props | gates.props.case1 | gates.json | pq_gates_from_props clamps like the oracle |
| P6-045 | gates.props | gates.props.case2 | gates.json | pq_gates_from_props clamps like the oracle |
| P6-046 | gates.props | gates.props.case3 | gates.json | pq_gates_from_props clamps like the oracle |
| P6-047 | gates.props | gates.props.case4 | gates.json | pq_gates_from_props clamps like the oracle |
| P6-048 | gates.id_at | gates.id_at.cases | gates.json | kyber_id_at wraps below the limit like the oracle |
| P6-049 | gates.request_error | gates.request_error.cases | gates.json | upload rejection classification matches the oracle |
| P6-050 | invariant.kem_roundtrip | invariant.kem_roundtrip | kem.json | encapsulate then decapsulate returns the secret for deterministic seeds, and a flipped ciphertext byte changes the secret |
| P6-051 | invariant.record_roundtrip | invariant.record_roundtrip | record.json | decode(encode(record)) returns the record for deterministic records |
