//! Generic NoiseState traces and the transport NoiseCipher.
use crate::*;
use serde_json::{json, Value};
use wacore_binary::consts::{NOISE_PATTERN_IK, NOISE_PATTERN_XX, NOISE_PATTERN_XXFALLBACK, WA_CONN_HEADER};
use wacore_noise::{generate_iv, NoiseCipher, NoiseState};

fn state_json(s: &NoiseState) -> Value {
    json!({"hash": hex(s.hash()), "salt": hex(s.salt())})
}

/// Replay one trace on the oracle, recording every op result + hash/salt.
fn trace(id: &str, pattern: &[u8], prologue: &[u8], ops: Vec<Value>) -> Value {
    let mut state = NoiseState::new(pattern, prologue).unwrap();
    let mut recorded = Vec::new();
    let mut split_keys = None;
    for op in &ops {
        let name = op["op"].as_str().unwrap();
        let input = op.get("input_hex").and_then(|v| v.as_str()).map(|h| {
            (0..h.len()).step_by(2).map(|i| u8::from_str_radix(&h[i..i + 2], 16).unwrap()).collect::<Vec<u8>>()
        });
        let mut rec = json!({"op": name});
        if let Some(i) = &input {
            rec["input"] = input_desc(i);
        }
        match name {
            "authenticate" => state.authenticate(input.as_ref().unwrap()),
            "mix_key" => match state.mix_key(input.as_ref().unwrap()) {
                Ok(()) => {}
                Err(e) => rec["error"] = noise_err_json(&e),
            },
            "encrypt" => match state.encrypt(input.as_ref().unwrap()) {
                Ok(ct) => rec["output"] = bytes_json(&ct),
                Err(e) => rec["error"] = noise_err_json(&e),
            },
            "encrypt_into" => {
                let prefix = op.get("prefix_hex").and_then(|v| v.as_str()).unwrap_or("");
                let mut out: Vec<u8> = (0..prefix.len())
                    .step_by(2)
                    .map(|i| u8::from_str_radix(&prefix[i..i + 2], 16).unwrap())
                    .collect();
                rec["prefix"] = input_hex(&out);
                match state.encrypt_into(input.as_ref().unwrap(), &mut out) {
                    Ok(()) => rec["output"] = bytes_json(&out),
                    Err(e) => rec["error"] = noise_err_json(&e),
                }
            }
            "decrypt" => match state.decrypt(input.as_ref().unwrap()) {
                Ok(pt) => rec["output"] = bytes_json(&pt),
                Err(e) => rec["error"] = noise_err_json(&e),
            },
            "decrypt_into" => {
                let prefix = op.get("prefix_hex").and_then(|v| v.as_str()).unwrap_or("");
                let mut out: Vec<u8> = (0..prefix.len())
                    .step_by(2)
                    .map(|i| u8::from_str_radix(&prefix[i..i + 2], 16).unwrap())
                    .collect();
                rec["prefix"] = input_hex(&out);
                match state.decrypt_into(input.as_ref().unwrap(), &mut out) {
                    Ok(()) => rec["output"] = bytes_json(&out),
                    Err(e) => {
                        rec["error"] = noise_err_json(&e);
                        rec["out_after_error"] = bytes_json(&out);
                    }
                }
            }
            "split" => {
                // split consumes; handled after loop via flag op ordering:
                // traces place split last.
                rec["note"] = json!("split is terminal; keys recorded in split_transport");
            }
            other => panic!("unknown op {other}"),
        }
        rec["state_after"] = state_json(&state);
        recorded.push(rec);
        if name == "split" {
            break;
        }
    }
    let mut v = json!({"id": id, "pattern": input_desc(pattern),
                       "prologue": input_desc(prologue),
                       "initial_state": {
                           "hash": recorded.first().map(|_| ()).map(|_| Value::Null).unwrap_or(Value::Null)
                       },
                       "ops": recorded});
    // Record initial state properly by re-initializing.
    let fresh = NoiseState::new(pattern, prologue).unwrap();
    v["initial_state"] = state_json(&fresh);
    if ops.iter().any(|o| o["op"] == "split") {
        let keys = state.split().unwrap();
        let mut transport = Vec::new();
        for (dir, cipher) in [("write", &keys.write), ("read", &keys.read)] {
            for counter in [0u32, 1] {
                let pt = format!("split-{dir}-{counter}");
                let ct = cipher.encrypt_with_counter(counter, pt.as_bytes()).unwrap();
                transport.push(json!({"direction": dir, "counter": counter,
                                      "plaintext": input_hex(pt.as_bytes()),
                                      "ciphertext": bytes_json(&ct)}));
            }
        }
        split_keys = Some(transport);
    }
    if let Some(t) = split_keys {
        v["split_transport"] = json!(t);
    }
    v
}

fn op(name: &str, input: &[u8]) -> Value {
    json!({"op": name, "input_hex": hex(input)})
}

pub fn noise_state(checks: &mut Checks) -> Value {
    let mut cases: Vec<Value> = Vec::new();
    let mut add = |checks: &mut Checks, v: Value| {
        let id = v["id"].as_str().unwrap().to_string();
        checks.reg(
            "noise.state_trace",
            "noise_state.json",
            Some(&id),
            "replay trace on a fresh NoiseState(pattern, prologue): initial hash/salt, every op output/error and hash/salt after each op, and split transport ciphertexts match exactly",
        );
        cases.push(v);
    };

    // Init shapes.
    for (id, pattern, prologue) in [
        ("init.empty_pattern_empty_prologue", &[][..], &[][..]),
        ("init.one_byte_pattern", &b"X"[..], &WA_CONN_HEADER[..]),
        ("init.xx_unpadded_28", &b"Noise_XX_25519_AESGCM_SHA256"[..], &WA_CONN_HEADER[..]),
        ("init.xx_padded_32", NOISE_PATTERN_XX.as_bytes(), &WA_CONN_HEADER[..]),
        ("init.ik_padded_32", NOISE_PATTERN_IK.as_bytes(), &WA_CONN_HEADER[..]),
        ("init.xxfallback_36_hashed", NOISE_PATTERN_XXFALLBACK.as_bytes(), &WA_CONN_HEADER[..]),
        ("init.pattern_33", &[0x41u8; 33][..], &b"prologue"[..]),
        ("init.pattern_100", &[0x42u8; 100][..], &[][..]),
        ("init.long_prologue", NOISE_PATTERN_XX.as_bytes(), &pattern_bytes(1000)[..]),
        ("init.empty_prologue", NOISE_PATTERN_XX.as_bytes(), &[][..]),
    ] {
        add(checks, trace(id, pattern, prologue, vec![op("authenticate", b"")]));
    }

    // XX-shaped op sequence (both directions mirrored by construction here:
    // encrypt side; decrypt side is the same trace with ciphertext inputs
    // taken from a first pass).
    let xx_ops = vec![
        op("authenticate", &pub_bytes(CLIENT_EPH)),
        op("authenticate", &pub_bytes(SERVER_EPH)),
        op("mix_key", &[0x51u8; 32]),
        op("encrypt", &pub_bytes(SERVER_STATIC)),
        op("mix_key", &[0x52u8; 32]),
        op("encrypt", b"cert-chain-bytes"),
        op("encrypt", &pub_bytes(CLIENT_STATIC)),
        op("mix_key", &[0x53u8; 32]),
        op("encrypt", b"client-payload"),
        json!({"op": "split"}),
    ];
    add(checks, trace("trace.xx_shape_encrypt_side", NOISE_PATTERN_XX.as_bytes(), &WA_CONN_HEADER, xx_ops));

    // Decrypt-side mirror: build ciphertexts first, then trace decrypts.
    let (ct_static, ct_cert) = {
        let mut s = NoiseState::new(NOISE_PATTERN_XX.as_bytes(), &WA_CONN_HEADER).unwrap();
        s.authenticate(&pub_bytes(CLIENT_EPH));
        s.authenticate(&pub_bytes(SERVER_EPH));
        s.mix_key(&[0x51u8; 32]).unwrap();
        let a = s.encrypt(&pub_bytes(SERVER_STATIC)).unwrap();
        s.mix_key(&[0x52u8; 32]).unwrap();
        let b = s.encrypt(b"cert-chain-bytes").unwrap();
        (a, b)
    };
    add(
        checks,
        trace(
            "trace.xx_shape_decrypt_side",
            NOISE_PATTERN_XX.as_bytes(),
            &WA_CONN_HEADER,
            vec![
                op("authenticate", &pub_bytes(CLIENT_EPH)),
                op("authenticate", &pub_bytes(SERVER_EPH)),
                op("mix_key", &[0x51u8; 32]),
                op("decrypt", &ct_static),
                op("mix_key", &[0x52u8; 32]),
                op("decrypt", &ct_cert),
                json!({"op": "split"}),
            ],
        ),
    );

    // Counter discipline inside NoiseState: failures consume or not.
    let good_ct = {
        let mut s = NoiseState::new(NOISE_PATTERN_XX.as_bytes(), &WA_CONN_HEADER).unwrap();
        s.mix_key(&[0x61u8; 32]).unwrap();
        s.encrypt(b"first").unwrap()
    };
    let mut bad_ct = good_ct.clone();
    *bad_ct.last_mut().unwrap() ^= 1;
    add(
        checks,
        trace(
            "trace.decrypt_failure_consumes_counter_not_hash",
            NOISE_PATTERN_XX.as_bytes(),
            &WA_CONN_HEADER,
            vec![
                op("mix_key", &[0x61u8; 32]),
                op("decrypt", &bad_ct),
                // Next encrypt proves which counter is used next (hash proves
                // the failed decrypt did not authenticate the ciphertext).
                op("encrypt", b"after-failure"),
            ],
        ),
    );
    add(
        checks,
        trace(
            "trace.decrypt_short_consumes_counter",
            NOISE_PATTERN_XX.as_bytes(),
            &WA_CONN_HEADER,
            vec![
                op("mix_key", &[0x61u8; 32]),
                op("decrypt", &[0u8; 15]),
                op("encrypt", b"after-short"),
            ],
        ),
    );
    add(
        checks,
        trace(
            "trace.decrypt_into_short_does_not_consume_counter",
            NOISE_PATTERN_XX.as_bytes(),
            &WA_CONN_HEADER,
            vec![
                op("mix_key", &[0x61u8; 32]),
                op("decrypt_into", &[0u8; 15]),
                op("encrypt", b"after-short-into"),
            ],
        ),
    );
    add(
        checks,
        trace(
            "trace.decrypt_into_tamper_consumes_counter",
            NOISE_PATTERN_XX.as_bytes(),
            &WA_CONN_HEADER,
            vec![
                op("mix_key", &[0x61u8; 32]),
                op("decrypt_into", &bad_ct),
                op("encrypt", b"after-tamper-into"),
            ],
        ),
    );
    add(
        checks,
        trace(
            "trace.encrypt_into_prefix_and_decrypt_into_prefix",
            NOISE_PATTERN_XX.as_bytes(),
            &WA_CONN_HEADER,
            vec![
                op("mix_key", &[0x62u8; 32]),
                json!({"op": "encrypt_into", "input_hex": hex(b"payload"),
                       "prefix_hex": hex(b"PREFIX-")}),
            ],
        ),
    );
    let ct_for_into = {
        let mut s = NoiseState::new(NOISE_PATTERN_XX.as_bytes(), &WA_CONN_HEADER).unwrap();
        s.mix_key(&[0x62u8; 32]).unwrap();
        s.encrypt(b"payload").unwrap()
    };
    add(
        checks,
        trace(
            "trace.decrypt_into_prefix",
            NOISE_PATTERN_XX.as_bytes(),
            &WA_CONN_HEADER,
            vec![
                op("mix_key", &[0x62u8; 32]),
                json!({"op": "decrypt_into", "input_hex": hex(&ct_for_into),
                       "prefix_hex": hex(b"PREFIX-")}),
            ],
        ),
    );
    add(
        checks,
        trace(
            "trace.mix_key_resets_counter_and_empty_ikm",
            NOISE_PATTERN_XX.as_bytes(),
            &WA_CONN_HEADER,
            vec![
                op("encrypt", b"before-mix"),
                op("encrypt", b"before-mix-2"),
                op("mix_key", &[]),
                op("encrypt", b"after-empty-mix"),
                op("mix_key", &pattern_bytes(100)),
                op("encrypt", b"after-long-mix"),
                json!({"op": "split"}),
            ],
        ),
    );
    add(
        checks,
        trace(
            "trace.encrypt_empty_and_large",
            NOISE_PATTERN_XX.as_bytes(),
            &WA_CONN_HEADER,
            vec![
                op("mix_key", &[0x63u8; 32]),
                op("encrypt", &[]),
                op("encrypt", &pattern_bytes(65536)),
                json!({"op": "split"}),
            ],
        ),
    );
    add(
        checks,
        trace(
            "trace.authenticate_empty_and_split_without_mix",
            NOISE_PATTERN_XXFALLBACK.as_bytes(),
            &WA_CONN_HEADER,
            vec![op("authenticate", &[]), op("authenticate", b"x"), json!({"op": "split"})],
        ),
    );
    add(
        checks,
        trace(
            "trace.ik_shape",
            NOISE_PATTERN_IK.as_bytes(),
            &WA_CONN_HEADER,
            vec![
                op("authenticate", &pub_bytes(SERVER_STATIC)),
                op("authenticate", &pub_bytes(CLIENT_EPH)),
                op("mix_key", &[0x71u8; 32]),
                op("encrypt", &pub_bytes(CLIENT_STATIC)),
                op("mix_key", &[0x72u8; 32]),
                op("encrypt", b"zero-rtt-payload"),
                op("authenticate", &pub_bytes(SERVER_EPH)),
                op("mix_key", &[0x73u8; 32]),
                op("mix_key", &[0x74u8; 32]),
                op("encrypt", b"cert-payload"),
                json!({"op": "split"}),
            ],
        ),
    );

    // generate_iv pins.
    let mut ivs = Vec::new();
    for counter in [0u32, 1, 2, 255, 256, 65535, 0x01020304, u32::MAX - 1, u32::MAX] {
        ivs.push(json!({"counter": counter, "iv": hex(&generate_iv(counter))}));
        checks.reg(
            "noise.generate_iv",
            "noise_state.json",
            Some(&format!("iv.{counter}")),
            "generate_iv(counter) == 8 zero bytes || counter u32 BE",
        );
    }

    json!({"oracle": oracle_meta(), "cases": cases, "generate_iv": ivs})
}

pub fn transport_cipher(checks: &mut Checks) -> Value {
    let mut cases: Vec<Value> = Vec::new();
    let key = [0x42u8; 32];
    let cipher = NoiseCipher::new(&key).unwrap();
    for (id, counter, pt) in [
        ("cipher.counter_0_empty", 0u32, &[][..]),
        ("cipher.counter_0", 0, &b"hello transport"[..]),
        ("cipher.counter_1", 1, &b"hello transport"[..]),
        ("cipher.counter_2", 2, &b"hello transport"[..]),
        ("cipher.counter_max_minus_1", u32::MAX - 1, &b"hello transport"[..]),
        ("cipher.counter_max", u32::MAX, &b"hello transport"[..]),
        ("cipher.large", 7, &pattern_bytes(65536)[..]),
    ] {
        let ct = cipher.encrypt_with_counter(counter, pt).unwrap();
        let mut buf = ct.clone();
        cipher.decrypt_in_place_with_counter(counter, &mut buf).unwrap();
        assert_eq!(buf, pt);
        let mut in_place = pt.to_vec();
        cipher.encrypt_in_place_with_counter(counter, &mut in_place).unwrap();
        assert_eq!(in_place, ct, "in-place must equal allocating form");
        cases.push(json!({"id": id, "key": input_hex(&key), "counter": counter,
                          "plaintext": input_desc(pt), "ciphertext": bytes_json(&ct)}));
        checks.reg(
            "transport.cipher",
            "transport_cipher.json",
            Some(id),
            "NoiseCipher AES-256-GCM(key, IV(counter), empty aad): encrypt == ciphertext, in-place encrypt identical, in-place decrypt round-trips",
        );
    }
    // Zero key.
    let zero = NoiseCipher::new(&[0u8; 32]).unwrap();
    let ct = zero.encrypt_with_counter(0, b"zero key").unwrap();
    cases.push(json!({"id": "cipher.zero_key", "key": input_hex(&[0u8; 32]), "counter": 0,
                      "plaintext": input_hex(b"zero key"), "ciphertext": bytes_json(&ct)}));
    checks.reg(
        "transport.cipher",
        "transport_cipher.json",
        Some("cipher.zero_key"),
        "NoiseCipher with all-zero key encrypts as fixture",
    );

    // Decrypt failures: tamper, wrong counter, short buffers.
    let good = cipher.encrypt_with_counter(3, b"authenticated").unwrap();
    let mut tampered = good.clone();
    tampered[0] ^= 1;
    for (id, counter, ct_in) in [
        ("cipher.decrypt_tampered", 3u32, tampered),
        ("cipher.decrypt_wrong_counter", 4, good.clone()),
        ("cipher.decrypt_short_15", 3, vec![0u8; 15]),
        ("cipher.decrypt_short_0", 3, vec![]),
        ("cipher.decrypt_tag_only_garbage", 3, vec![0u8; 16]),
    ] {
        let mut buf = ct_in.clone();
        let err = cipher.decrypt_in_place_with_counter(counter, &mut buf).err().unwrap();
        cases.push(json!({"id": id, "key": input_hex(&key), "counter": counter,
                          "ciphertext_in": input_hex(&ct_in),
                          "error": noise_err_json(&err),
                          "buffer_len_after_error": buf.len()}));
        checks.reg(
            "transport.cipher_decrypt_error",
            "transport_cipher.json",
            Some(id),
            "in-place decrypt failure is this typed error; buffer length after error as fixture (contents unspecified)",
        );
    }

    json!({"oracle": oracle_meta(), "cases": cases})
}
