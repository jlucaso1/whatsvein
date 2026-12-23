use crate::common::*;
use serde_json::{json, Value};
use wacore_libsignal::engine::{CryptoProvider, RustCrypto};

fn pattern(len: usize) -> Vec<u8> {
    (0..len).map(|i| ((i * 31 + 7) % 256) as u8).collect()
}

pub fn build(checks: &mut Vec<CheckRaw>) -> Value {
    let mut cases: Vec<Value> = Vec::new();

    // SHA-256 surface.
    for (id, input) in [
        ("sha256.empty", vec![]),
        ("sha256.abc", b"abc".to_vec()),
        ("sha256.pattern_1000", pattern(1000)),
    ] {
        cases.push(json!({
            "id": id,
            "input": hx(&input),
            "digest": hex(&RustCrypto.sha256(&input)),
        }));
        checks.push(check(
            "crypto.sha256",
            "crypto.json",
            id,
            "sha256(input) == digest byte-exact",
        ));
    }

    // HMAC-SHA-256, including two-part equivalence.
    let hmac_cases: Vec<(&str, Vec<u8>, Vec<u8>)> = vec![
        ("hmac.rfc4231_case1", vec![0x0b; 20], b"Hi There".to_vec()),
        ("hmac.rfc4231_case2", b"Jefe".to_vec(), b"what do ya want for nothing?".to_vec()),
        ("hmac.empty_key", vec![], b"empty key probe".to_vec()),
        ("hmac.long_key_131", vec![0xaa; 131], b"Test Using Larger Than Block-Size Key - Hash Key First".to_vec()),
        ("hmac.empty_message", arr32(0x42).to_vec(), vec![]),
    ];
    for (id, key, message) in hmac_cases {
        let tag = RustCrypto.hmac_sha256(&key, &[&message]).expect("hmac");
        let split = message.len() / 2;
        let two_part = RustCrypto
            .hmac_sha256(&key, &[&message[..split], &message[split..]])
            .expect("hmac two part");
        assert_eq!(tag, two_part, "{id}: two-part HMAC diverged");
        cases.push(json!({
            "id": id,
            "key": hx(&key),
            "message": hx(&message),
            "tag": hex(&tag),
        }));
        checks.push(check(
            "crypto.hmac_sha256",
            "crypto.json",
            id,
            "hmac_sha256(key, message) == tag byte-exact; splitting the message into two HMAC parts gives the same tag",
        ));
    }

    // Chain step: seed = HMAC(key, 0x01), next = HMAC(key, 0x02).
    for (id, key) in [
        ("chain_step.zero_key", [0u8; 32]),
        ("chain_step.pattern_11", arr32(0x11)),
        ("chain_step.pattern_ff", arr32(0xFF)),
        ("chain_step.seq_bytes", { let mut a = [0u8; 32]; for i in 0..32 { a[i] = i as u8; } a }),
    ] {
        let (seed, next) = RustCrypto.chain_step(&key).expect("chain step");
        // Independent replica through one-part HMAC.
        let seed2 = RustCrypto.hmac_sha256(&key, &[&[1u8]]).unwrap();
        let next2 = RustCrypto.hmac_sha256(&key, &[&[2u8]]).unwrap();
        assert_eq!((seed, next), (seed2, next2));
        cases.push(json!({
            "id": id,
            "key": hex(&key),
            "seed": hex(&seed),
            "next_key": hex(&next),
        }));
        checks.push(check(
            "crypto.chain_step",
            "crypto.json",
            id,
            "chain_step(key) == (HMAC(key,0x01), HMAC(key,0x02)) byte-exact",
        ));
    }

    // HKDF-SHA-256 generic and zero-salt.
    let hkdf_one = |id: &str, salt: &[u8], ikm: &[u8], info: &[u8], len: usize,
                    checks: &mut Vec<CheckRaw>, cases: &mut Vec<Value>| {
        let mut okm = vec![0u8; len];
        let result = RustCrypto.hkdf_sha256(salt, ikm, info, &mut okm);
        let mut case = json!({
            "id": id,
            "salt": hx(salt),
            "ikm": hx(ikm),
            "info": hx(info),
            "len": len,
        });
        match &result {
            Ok(()) => case["okm"] = hx(&okm),
            Err(e) => case["error"] = engine_error(e),
        }
        cases.push(case);
        checks.push(check(
            "crypto.hkdf_sha256",
            "crypto.json",
            id,
            "hkdf_sha256(salt, ikm, info, len) output/error exactly as fixture",
        ));
    };

    // RFC 5869 test case 1.
    hkdf_one(
        "hkdf.rfc5869_case1",
        &(0x00u8..=0x0C).collect::<Vec<_>>(),
        &vec![0x0b; 22],
        &(0xF0u8..=0xF9).collect::<Vec<_>>(),
        42,
        checks,
        &mut cases,
    );
    // Zero salt must equal an explicit all-zero salt (oracle optimization).
    {
        let ikm = pattern(64);
        let info = b"WhisperMessageKeys";
        let mut a = vec![0u8; 80];
        RustCrypto.hkdf_sha256_zero_salt(&ikm, info, &mut a).unwrap();
        let mut b = vec![0u8; 80];
        RustCrypto.hkdf_sha256(&[0u8; 32], &ikm, info, &mut b).unwrap();
        assert_eq!(a, b, "zero-salt HKDF diverged from generic zero salt");
        cases.push(json!({
            "id": "hkdf.zero_salt_80",
            "ikm": hx(&ikm),
            "info": hx(info),
            "len": 80,
            "okm": hx(&a),
        }));
        checks.push(check(
            "crypto.hkdf_sha256_zero_salt",
            "crypto.json",
            "hkdf.zero_salt_80",
            "hkdf_sha256_zero_salt(ikm, info, 80) == fixture; equals generic HKDF with a 32-byte zero salt (extractor cross-checked)",
        ));
    }
    hkdf_one("hkdf.empty_info_32", &arr32(0x00), &arr32(0x11), b"", 32, checks, &mut cases);
    hkdf_one("hkdf.sender_expand_shape_48", &arr32(0x00), &arr32(0x22), b"WhisperGroup", 48, checks, &mut cases);
    hkdf_one("hkdf.max_len_8160", &arr32(0x00), &arr32(0x33), b"max", 8160, checks, &mut cases);
    hkdf_one("hkdf.over_max_8161", &arr32(0x00), &arr32(0x33), b"max", 8161, checks, &mut cases);

    // Root step replica (HKDF salt=root, info WhisperRatchet, 64 bytes split).
    for (id, root, shared) in [
        ("root_step.fixed", arr32(0x11), arr32(0x77)),
        ("root_step.seq", { let mut a = [0u8; 32]; for i in 0..32 { a[i] = (255 - i) as u8; } a }, arr32(0x42)),
    ] {
        let mut material = [0u8; 64];
        RustCrypto.hkdf_sha256(&root, &shared, b"WhisperRatchet", &mut material).unwrap();
        cases.push(json!({
            "id": id,
            "root": hex(&root),
            "shared": hex(&shared),
            "next_root": hex(&material[..32]),
            "chain_key": hex(&material[32..]),
        }));
        checks.push(check(
            "crypto.root_step",
            "crypto.json",
            id,
            "root step == HKDF-SHA256(salt=root, ikm=shared, info=\"WhisperRatchet\", 64) split 32/32 (replica cross-validated against engine sessions in x3dh/pairwise fixtures)",
        ));
    }
    // Zero shared secret is rejected at the agreement layer.
    {
        let e = RustCrypto.agreement(&arr32(0x11), &[0u8; 32]).unwrap_err();
        cases.push(json!({
            "id": "root_step.zero_shared_rejected",
            "shared_inputs": {"private": hex(&arr32(0x11)), "public_all_zero": true},
            "error": engine_error(&e),
        }));
        checks.push(check(
            "crypto.root_step",
            "crypto.json",
            "root_step.zero_shared_rejected",
            "a zero shared secret never reaches the root step: agreement fails with this typed error",
        ));
    }

    // Seeded message-key expansion replica (WhisperMessageKeys, 80 bytes).
    for (id, seed) in [
        ("message_expand.pattern_11", arr32(0x11)),
        ("message_expand.seq", { let mut a = [0u8; 32]; for i in 0..32 { a[i] = (i * 7) as u8; } a }),
    ] {
        let mut material = vec![0u8; 80];
        RustCrypto.hkdf_sha256_zero_salt(&seed, b"WhisperMessageKeys", &mut material).unwrap();
        cases.push(json!({
            "id": id,
            "seed": hex(&seed),
            "cipher_key": hex(&material[..32]),
            "mac_key": hex(&material[32..64]),
            "iv": hex(&material[64..]),
        }));
        checks.push(check(
            "crypto.message_expand",
            "crypto.json",
            id,
            "seed expansion == HKDF zero-salt(seed, \"WhisperMessageKeys\", 80) split cipher32/mac32/iv16 (replica cross-validated against pairwise transcripts)",
        ));
    }

    // Sender-key expansion replica (WhisperGroup, 48 bytes: iv16 || cipher32).
    for (id, seed) in [("sender_expand.pattern_22", arr32(0x22))] {
        let mut material = vec![0u8; 48];
        RustCrypto.hkdf_sha256_zero_salt(&seed, b"WhisperGroup", &mut material).unwrap();
        cases.push(json!({
            "id": id,
            "seed": hex(&seed),
            "iv": hex(&material[..16]),
            "cipher_key": hex(&material[16..]),
        }));
        checks.push(check(
            "crypto.sender_expand",
            "crypto.json",
            id,
            "sender seed expansion == HKDF zero-salt(seed, \"WhisperGroup\", 48) split iv16 || cipher32 in that order (replica cross-validated against sender transcripts)",
        ));
    }

    // AES-256-CBC with PKCS#7 (provider surface).
    let cbc_key = arr32(0x2A);
    let cbc_iv: [u8; 16] = { let mut a = [0u8; 16]; for i in 0..16 { a[i] = i as u8; } a };
    for (id, pt) in [
        ("cbc.len_0", vec![]),
        ("cbc.len_1", vec![0x61]),
        ("cbc.len_15", pattern(15)),
        ("cbc.len_16", pattern(16)),
        ("cbc.len_17", pattern(17)),
        ("cbc.len_32", pattern(32)),
        ("cbc.pattern_100", pattern(100)),
    ] {
        let ct = RustCrypto.encrypt_cbc(&cbc_key, &cbc_iv, &pt).expect("cbc encrypt");
        let back = RustCrypto.decrypt_cbc(&cbc_key, &cbc_iv, &ct).expect("cbc decrypt");
        assert_eq!(back, pt);
        cases.push(json!({
            "id": id,
            "key": hex(&cbc_key),
            "iv": hex(&cbc_iv),
            "plaintext": hx(&pt),
            "ciphertext": hx(&ct),
        }));
        checks.push(check(
            "crypto.aes256_cbc",
            "crypto.json",
            id,
            "AES-256-CBC PKCS#7 encrypt == ciphertext byte-exact and decrypt round-trips",
        ));
    }
    // NIST SP 800-38A F.2.5 first block context (PKCS#7 adds a padding block).
    {
        let key: [u8; 32] = [
            0x60, 0x3d, 0xeb, 0x10, 0x15, 0xca, 0x71, 0xbe, 0x2b, 0x73, 0xae, 0xf0, 0x85, 0x7d, 0x77, 0x81,
            0x1f, 0x35, 0x2c, 0x07, 0x3b, 0x61, 0x08, 0xd7, 0x2d, 0x98, 0x10, 0xa3, 0x09, 0x14, 0xdf, 0xf4,
        ];
        let iv: [u8; 16] = [0x00, 0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x09, 0x0a, 0x0b, 0x0c, 0x0d, 0x0e, 0x0f];
        let pt: [u8; 16] = [0x6b, 0xc1, 0xbe, 0xe2, 0x2e, 0x40, 0x9f, 0x96, 0xe9, 0x3d, 0x7e, 0x11, 0x73, 0x93, 0x17, 0x2a];
        let ct = RustCrypto.encrypt_cbc(&key, &iv, &pt).unwrap();
        assert_eq!(&ct[..16], &[0xf5, 0x8c, 0x4c, 0x04, 0xd6, 0xe5, 0xf1, 0xba, 0x77, 0x9e, 0xab, 0xfb, 0x5f, 0x7b, 0xfb, 0xd6]);
        cases.push(json!({
            "id": "cbc.nist_sp800_38a_first_block",
            "key": hex(&key),
            "iv": hex(&iv),
            "plaintext": hx(&pt),
            "ciphertext": hx(&ct),
        }));
        checks.push(check(
            "crypto.aes256_cbc",
            "crypto.json",
            "cbc.nist_sp800_38a_first_block",
            "NIST SP 800-38A F.2.5 AES-256-CBC first block matches, followed by the PKCS#7 full padding block",
        ));
    }
    // CBC decrypt errors.
    {
        let pt = pattern(16);
        let ct = RustCrypto.encrypt_cbc(&cbc_key, &cbc_iv, &pt).unwrap();
        let mut tamper_last = ct.clone();
        let n = tamper_last.len();
        tamper_last[n - 1] ^= 0xFF;
        let mut tamper_first = ct.clone();
        tamper_first[0] ^= 0xFF;
        let error_cases: Vec<(&str, Vec<u8>)> = vec![
            ("cbc_decrypt_err.empty_ct", vec![]),
            ("cbc_decrypt_err.len_15", vec![0xAA; 15]),
            ("cbc_decrypt_err.len_17", vec![0xAA; 17]),
            ("cbc_decrypt_err.tamper_last_byte", tamper_last),
            ("cbc_decrypt_err.tamper_first_byte", tamper_first),
        ];
        for (id, input) in error_cases {
            let result = RustCrypto.decrypt_cbc(&cbc_key, &cbc_iv, &input);
            let mut case = json!({"id": id, "key": hex(&cbc_key), "iv": hex(&cbc_iv), "ciphertext": hx(&input)});
            match &result {
                Ok(back) => case["result"] = json!({"ok": true, "plaintext": hx(back)}),
                Err(e) => case["result"] = json!({"ok": false, "error": engine_error(e)}),
            }
            cases.push(case);
            checks.push(check(
                "crypto.aes256_cbc_decrypt_error",
                "crypto.json",
                id,
                "AES-256-CBC decrypt result/error exactly as fixture (padding failures are InvalidCiphertext; first-block tamper may still unpad)",
            ));
        }
    }

    json!({"cases": cases})
}
