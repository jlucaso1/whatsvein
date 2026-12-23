use crate::common::*;
use serde_json::{json, Value};
use wacore_libsignal::core::{
    CurveError, IdentityKey, KeyPair as CoreKeyPair, PreparedSigningKey, PrivateKey, PublicKey,
};
use wacore_libsignal::engine::{CryptoProvider, Engine, RustCrypto};
use rand::{Rng, SeedableRng};
use rand::rngs::StdRng;

fn gen_case<R: wacore_libsignal::engine::RandomSource>(id: &str, random: &mut R) -> Value {
    let mut engine = Engine::new(&RustCrypto, random);
    let kp = engine.generate_key_pair().expect("generate");
    json!({
        "id": id,
        "private": hex(&kp.private),
        "public": hex(&kp.public),
    })
}

pub fn build(checks: &mut Vec<CheckRaw>) -> Value {
    let mut cases: Vec<Value> = Vec::new();

    // Engine key generation with injected fills. Clamp bits are observable
    // in the stored private key.
    let gen_cases: Vec<Value> = vec![
        gen_case("gen.zero_fill", &mut FixedRandom(0x00)),
        gen_case("gen.ff_fill", &mut FixedRandom(0xFF)),
        gen_case("gen.pattern_11_fill", &mut FixedRandom(0x11)),
        gen_case("gen.seq_seed_1", &mut SeqRandom::new(1)),
        gen_case("gen.seq_seed_2", &mut SeqRandom::new(0x5EED)),
    ];
    for case in gen_cases {
        let id = case["id"].as_str().unwrap().to_string();
        let id = &id;
        // Cross-check clamp invariants on the observed private key.
        let priv_bytes: Vec<u8> = (0..32)
            .map(|i| u8::from_str_radix(&case["private"].as_str().unwrap()[i * 2..i * 2 + 2], 16).unwrap())
            .collect();
        assert_eq!(priv_bytes[0] & 0x07, 0, "{id}: low clamp bits");
        assert_eq!(priv_bytes[31] & 0xC0, 0x40, "{id}: high clamp bits");
        cases.push(case);
        checks.push(check(
            "keys.generate",
            "keys.json",
            id,
            "generate_key_pair with injected randomness: private is the clamped fill (k[0]&=248; k[31]=(k[31]&127)|64) and public is public_key(private) byte-exact",
        ));
    }

    // Core batch generation: batch of 3 from a seeded StdRng equals three
    // sequential single generations from the same seed (oracle cross-check).
    {
        let mut batch_rng = StdRng::seed_from_u64(7);
        let batch = CoreKeyPair::generate_batch::<3>(&mut batch_rng);
        let mut seq_rng = StdRng::seed_from_u64(7);
        let sequential: Vec<_> = (0..3).map(|_| CoreKeyPair::generate(&mut seq_rng)).collect();
        for (b, s) in batch.iter().zip(sequential.iter()) {
            assert_eq!(b.public_key.public_key_bytes(), s.public_key.public_key_bytes());
            assert_eq!(b.private_key.serialize(), s.private_key.serialize());
        }
        let mut fill_check = [0u8; 32];
        let mut probe = StdRng::seed_from_u64(7);
        probe.fill_bytes(&mut fill_check);
        cases.push(json!({
            "id": "gen.batch3_stdng_seed7",
            "fill_check": hex(&fill_check),
            "keys": batch.iter().map(|k| json!({
                "private": hex(k.private_key.serialize()),
                "public": hex(k.public_key.public_key_bytes()),
            })).collect::<Vec<_>>(),
        }));
        checks.push(check(
            "keys.generate_batch",
            "keys.json",
            "gen.batch3_stdng_seed7",
            "generate_batch::<3> with StdRng seed 7: three clamped keypairs in RNG order, batch equals sequential singles from the same seed (extractor cross-checked)",
        ));
    }

    // IdentityKey serialize/decode surface.
    {
        let pub_bytes = arr32(0x11);
        let pubkey = PublicKey::from_djb_public_key_bytes(&pub_bytes).unwrap();
        let identity = IdentityKey::new(pubkey);
        let serialized = identity.serialize();
        assert_eq!(serialized[0], 5);
        let wrong_prefix = {
            let mut v = serialized;
            v[0] = 4;
            v.to_vec()
        };
        let short32 = serialized[..32].to_vec();
        let mut long34 = serialized.to_vec();
        long34.push(0);
        let cases_in: Vec<(&str, Vec<u8>)> = vec![
            ("identity.decode_ok", serialized.to_vec()),
            ("identity.decode_empty", vec![]),
            ("identity.decode_32_no_prefix", short32),
            ("identity.decode_wrong_prefix", wrong_prefix),
            ("identity.decode_34", long34),
        ];
        for (id, input) in cases_in {
            let result = IdentityKey::decode(&input);
            let mut case = json!({"id": id, "input": hx(&input)});
            match &result {
                Ok(k) => {
                    case["result"] = json!({"ok": true, "public": hex(k.public_key().public_key_bytes())});
                }
                Err(e) => {
                    case["result"] = json!({"ok": false, "error": curve_error(e)});
                }
            }
            cases.push(case);
            checks.push(check(
                "keys.identity_decode",
                "keys.json",
                id,
                "IdentityKey::decode result/error exactly as fixture (33 bytes, 0x05 prefix; empty input has its own error)",
            ));
        }
    }

    // Prepared verifying keys: acceptance matrix and verify behavior.
    {
        let valid_priv = arr32(0x11);
        let valid_pub = RustCrypto.public_key(&valid_priv).unwrap();
        let prepared = PreparedSigningKey::new(&PrivateKey::deserialize(&valid_priv).unwrap());
        let mut sig_random = FixedRandom(0x5A);
        let message = b"prepared verify probe";
        let signature = prepared
            .calculate_signature_with_random_source(message, &mut sig_random)
            .expect("prepared sign");
        // Cross-check: prepared sign equals provider sign with same fill.
        let provider_sig = RustCrypto
            .sign(&valid_priv, message, &mut FixedRandom(0x5A))
            .expect("provider sign");
        assert_eq!(signature, provider_sig, "prepared/provider sign diverged");

        let candidates: Vec<(&str, [u8; 32])> = vec![
            ("prepared.valid", valid_pub),
            ("prepared.pub_zero", [0; 32]),
            ("prepared.pub_one", { let mut a = [0u8; 32]; a[0] = 1; a }),
            ("prepared.pub_two", { let mut a = [0u8; 32]; a[0] = 2; a }),
            (
                "prepared.pub_p_minus_1",
                { let mut a = [0xFFu8; 32]; a[0] = 0xEC; a[31] = 0x7F; a },
            ),
            (
                "prepared.pub_p_exact",
                { let mut a = [0xFFu8; 32]; a[0] = 0xED; a[31] = 0x7F; a },
            ),
            ("prepared.pub_all_ff", [0xFF; 32]),
        ];
        for (id, pub_bytes) in candidates {
            let pubkey = PublicKey::from_djb_public_key_bytes(&pub_bytes).unwrap();
            let result = pubkey.prepare_verifying_key();
            let mut case = json!({"id": id, "public": hex(&pub_bytes)});
            match &result {
                Ok(prepared_key) => {
                    case["prepare"] = json!({"ok": true});
                    case["verify_valid"] = json!(prepared_key.verify_signature(message, &signature));
                    let mut tampered = message.to_vec();
                    tampered[0] ^= 1;
                    case["verify_tampered_msg"] = json!(prepared_key.verify_signature(&tampered, &signature));
                    case["verify_sig_len_63"] = json!(prepared_key.verify_signature(message, &signature[..63]));
                }
                Err(e) => {
                    case["prepare"] = json!({"ok": false, "error": curve_error(e)});
                }
            }
            cases.push(case);
            checks.push(check(
                "keys.prepared_verifying",
                "keys.json",
                id,
                "prepare_verifying_key acceptance/error and (when accepted) verify_signature on valid, tampered-message, and 63-byte-signature inputs exactly as fixture",
            ));
        }
        // Wrong-key prepared verify.
        let other_pub = RustCrypto.public_key(&arr32(0x22)).unwrap();
        let other = PublicKey::from_djb_public_key_bytes(&other_pub)
            .unwrap()
            .prepare_verifying_key()
            .expect("prepare other");
        cases.push(json!({
            "id": "prepared.wrong_key_verify",
            "public": hex(&other_pub),
            "message": hx(message),
            "signature": hx(&signature),
            "verify": other.verify_signature(message, &signature),
        }));
        checks.push(check(
            "keys.prepared_verifying",
            "keys.json",
            "prepared.wrong_key_verify",
            "prepared verifying key under a different valid public key rejects the signature",
        ));
    }

    // Prepared signing determinism.
    {
        let priv_bytes = arr32(0x77);
        let private = PrivateKey::deserialize(&priv_bytes).unwrap();
        let prepared = PreparedSigningKey::new(&private);
        let message = b"deterministic prepared signature probe";
        let fills: Vec<(&str, u8)> = vec![
            ("prepared_sign.zero_random", 0x00),
            ("prepared_sign.ff_random", 0xFF),
            ("prepared_sign.a5_random", 0xA5),
        ];
        for (id, fill) in fills {
            let sig = prepared
                .calculate_signature_with_random_source(message, &mut FixedRandom(fill))
                .expect("prepared sign");
            let pubkey = private.public_key().expect("public");
            let verify = pubkey.verify_signature(message, &sig);
            assert!(verify, "{id} must verify");
            cases.push(json!({
                "id": id,
                "private": hex(&priv_bytes),
                "public": hex(pubkey.public_key_bytes()),
                "message": hx(message),
                "random_fill": fill,
                "signature": hx(&sig),
            }));
            checks.push(check(
                "keys.prepared_signing",
                "keys.json",
                id,
                "PreparedSigningKey sign with injected random fill == signature byte-exact and ordinary PublicKey verify is true",
            ));
        }
        // Ordinary PrivateKey agreement errors.
        let small_order = PublicKey::from_djb_public_key_bytes(&[0u8; 32]).unwrap();
        let agreement = private.calculate_agreement(&small_order);
        let mut case = json!({"id": "agreement.small_order_public"});
        match &agreement {
            Ok(shared) => case["result"] = json!({"ok": true, "shared": hex(shared)}),
            Err(e) => case["result"] = json!({"ok": false, "error": curve_error(e)}),
        }
        cases.push(case);
        checks.push(check(
            "keys.agreement_error",
            "keys.json",
            "agreement.small_order_public",
            "calculate_agreement against an all-zero public key is the typed CurveError::Crypto, never a zero shared secret",
        ));
        let _: Option<CurveError> = None;
    }

    json!({"cases": cases})
}
