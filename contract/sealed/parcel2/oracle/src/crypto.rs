//! Curve25519 key/DH glue and XEdDSA sign/verify, as used by the Noise
//! handshake (libsignal protocol keys). The rest of libsignal is parcel 3.
use crate::*;
use serde_json::{json, Value};
use wacore_libsignal::protocol::{PrivateKey, PublicKey};

fn unhex(s: &str) -> Vec<u8> {
    (0..s.len())
        .step_by(2)
        .map(|i| u8::from_str_radix(&s[i..i + 2], 16).unwrap())
        .collect()
}

pub fn crypto_keys(checks: &mut Checks) -> Value {
    let mut cases: Vec<Value> = Vec::new();
    let mut case = |checks: &mut Checks, v: Value, kind: &str, assert: &str| {
        let id = v["id"].as_str().unwrap().to_string();
        checks.reg(kind, "crypto_keys.json", Some(&id), assert);
        cases.push(v);
    };

    // Public derivation: clamping is applied inside, input need not be clamped.
    let alice_priv = unhex("77076d0a7318a57d3c16c17251b26645df4c2f87ebc0992ab177fba51db92c2a");
    let bob_priv = unhex("5dab087ebb8a309a624da15aa4b4e8b6f2368fa1e0ea01d42ca14138e16a751f");
    let pub_inputs: Vec<(&str, Vec<u8>)> = vec![
        ("pub.zero_priv", vec![0u8; 32]),
        ("pub.ff_priv", vec![0xFFu8; 32]),
        ("pub.pattern_11", vec![CLIENT_STATIC; 32]),
        ("pub.pattern_a1", vec![ROOT; 32]),
        ("pub.rfc7748_alice", alice_priv.clone()),
        ("pub.rfc7748_bob", bob_priv.clone()),
        ("pub.unclamped_low_bits", {
            let mut k = vec![CLIENT_STATIC; 32];
            k[0] |= 0x07;
            k
        }),
        ("pub.unclamped_high_bits", {
            let mut k = vec![CLIENT_STATIC; 32];
            k[31] = 0xFF;
            k
        }),
        ("pub.clamped_form_of_11", {
            let mut k = vec![CLIENT_STATIC; 32];
            k[0] &= 248;
            k[31] = (k[31] & 127) | 64;
            k
        }),
    ];
    for (id, priv_bytes) in &pub_inputs {
        let pk = PrivateKey::deserialize(priv_bytes).unwrap();
        let public = pk.public_key().unwrap();
        case(
            checks,
            json!({"id": id, "op": "public_key",
                   "private": input_hex(priv_bytes),
                   "public": bytes_json(public.public_key_bytes()),
                   "serialized_public": bytes_json(&public.serialize())}),
            "crypto.public_key",
            "public_key(private) == public byte-a-byte (clamp applied inside); serialized form is 0x05||public",
        );
    }

    // Private/public parsing lengths and errors.
    for (id, bytes) in [
        ("parse.private_len_0", vec![]),
        ("parse.private_len_31", vec![1u8; 31]),
        ("parse.private_len_33", vec![1u8; 33]),
    ] {
        let err = PrivateKey::deserialize(&bytes).err().unwrap();
        case(
            checks,
            json!({"id": id, "op": "private_deserialize", "input": input_hex(&bytes),
                   "error": err.to_string()}),
            "crypto.key_parse_error",
            "private key deserialize rejects non-32-byte input with this error",
        );
    }
    for (id, bytes) in [
        ("parse.public_djb_len_0", vec![]),
        ("parse.public_djb_len_31", vec![1u8; 31]),
        ("parse.public_djb_len_33", vec![1u8; 33]),
        ("parse.public_serialized_empty", vec![]),
        ("parse.public_serialized_32", vec![5u8; 32]),
        ("parse.public_serialized_wrong_prefix", {
            let mut v = vec![4u8];
            v.extend_from_slice(&[1u8; 32]);
            v
        }),
        ("parse.public_serialized_ok", {
            let mut v = vec![5u8];
            v.extend_from_slice(&pub_bytes(CLIENT_STATIC));
            v
        }),
    ] {
        let op = if id.contains("serialized") {
            "public_deserialize"
        } else {
            "public_from_djb"
        };
        let result = if op == "public_deserialize" {
            PublicKey::deserialize(&bytes)
        } else {
            PublicKey::from_djb_public_key_bytes(&bytes)
        };
        let mut v = json!({"id": id, "op": op, "input": input_hex(&bytes)});
        match result {
            Ok(pk) => v["public"] = bytes_json(pk.public_key_bytes()),
            Err(e) => v["error"] = json!(e.to_string()),
        }
        case(
            checks,
            v,
            "crypto.key_parse",
            "public key parse result/error exactly as fixture (any 32 bytes are a valid Djb public key; serialized form needs 0x05 prefix + 32 bytes)",
        );
    }

    // DH agreement, including small-order / non-canonical public inputs.
    let p_minus_1 = {
        let mut v = vec![0xFFu8; 32];
        v[0] = 0xEC;
        v[31] = 0x7F;
        v
    };
    let p_exact = {
        let mut v = vec![0xFFu8; 32];
        v[0] = 0xED;
        v[31] = 0x7F;
        v
    };
    let valid_pub = pub_bytes(SERVER_STATIC);
    let mut high_bit_pub = valid_pub;
    high_bit_pub[31] |= 0x80;
    // valid_pub + p (non-canonical encoding of the same field element), if < 2^255.
    let noncanonical_pub = {
        let mut v = valid_pub;
        let mut carry = 0u16;
        let p = p_exact.clone();
        for i in 0..32 {
            let s = v[i] as u16 + p[i] as u16 + carry;
            v[i] = s as u8;
            carry = s >> 8;
        }
        v
    };
    let dh_cases: Vec<(&str, Vec<u8>, Vec<u8>)> = vec![
        ("dh.rfc7748_alice_bob", alice_priv.clone(), pub_bytes_from(&bob_priv)),
        ("dh.rfc7748_bob_alice", bob_priv.clone(), pub_bytes_from(&alice_priv)),
        ("dh.fixed_pair", vec![CLIENT_EPH; 32], valid_pub.to_vec()),
        ("dh.fixed_pair_reverse", vec![SERVER_STATIC; 32], pub_bytes(CLIENT_EPH).to_vec()),
        ("dh.self", vec![CLIENT_STATIC; 32], pub_bytes(CLIENT_STATIC).to_vec()),
        ("dh.zero_priv", vec![0u8; 32], valid_pub.to_vec()),
        ("dh.pub_zero", vec![CLIENT_EPH; 32], vec![0u8; 32]),
        ("dh.pub_one", vec![CLIENT_EPH; 32], {
            let mut v = vec![0u8; 32];
            v[0] = 1;
            v
        }),
        ("dh.pub_two", vec![CLIENT_EPH; 32], {
            let mut v = vec![0u8; 32];
            v[0] = 2;
            v
        }),
        ("dh.pub_p_minus_1", vec![CLIENT_EPH; 32], p_minus_1),
        ("dh.pub_p_exact", vec![CLIENT_EPH; 32], p_exact),
        ("dh.pub_p_plus_1", vec![CLIENT_EPH; 32], {
            let mut v = vec![0xFFu8; 32];
            v[0] = 0xEE;
            v[31] = 0x7F;
            v
        }),
        ("dh.pub_all_ff", vec![CLIENT_EPH; 32], vec![0xFFu8; 32]),
        ("dh.pub_high_bit_set", vec![CLIENT_EPH; 32], high_bit_pub.to_vec()),
        ("dh.pub_noncanonical_plus_p", vec![CLIENT_EPH; 32], noncanonical_pub.to_vec()),
        ("dh.pub_vector_e0", vec![CLIENT_EPH; 32], unhex(
            "e0eb7a7c3b41b8ae1656e3faf19fc46ada98c4c2f2e64b63f3e53d2db35d0b16")),
        ("dh.pub_vector_5f", vec![CLIENT_EPH; 32], unhex(
            "5f9c95bca3508c24b1d0b1559c83ef5b04455cc4581c8e86d8224eddd09f1157")),
    ];
    for (id, priv_bytes, pubkey) in &dh_cases {
        let pk = PrivateKey::deserialize(priv_bytes).unwrap();
        let public = PublicKey::from_djb_public_key_bytes(pubkey).unwrap();
        let mut v = json!({"id": id, "op": "agreement",
                           "private": input_hex(priv_bytes), "public": input_hex(pubkey)});
        match pk.calculate_agreement(&public) {
            Ok(shared) => v["shared"] = bytes_json(&shared),
            Err(e) => v["error"] = json!(e.to_string()),
        }
        case(
            checks,
            v,
            "crypto.agreement",
            "X25519 agreement (clamped scalar, u-coordinate as field element) == shared, or typed error when the shared secret is all-zero (small-order public)",
        );
    }

    json!({"oracle": oracle_meta(), "cases": cases})
}

fn pub_bytes_from(priv_bytes: &[u8]) -> Vec<u8> {
    PrivateKey::deserialize(priv_bytes)
        .unwrap()
        .public_key()
        .unwrap()
        .public_key_bytes()
        .to_vec()
}

pub fn xeddsa(checks: &mut Checks) -> Value {
    let mut cases: Vec<Value> = Vec::new();
    let mut case = |checks: &mut Checks, v: Value, kind: &str, assert: &str| {
        let id = v["id"].as_str().unwrap().to_string();
        checks.reg(kind, "xeddsa.json", Some(&id), assert);
        cases.push(v);
    };

    // Sign: deterministic given injected 64-byte randomness.
    let sign_cases: Vec<(&str, u8, Vec<u8>, [u8; 64])> = vec![
        ("sign.root_empty_msg", ROOT, vec![], sign_randomness()),
        ("sign.root_abc", ROOT, b"abc".to_vec(), sign_randomness()),
        ("sign.intermediate_details_like", INTERMEDIATE, pattern_bytes(120), sign_randomness()),
        ("sign.client_static_zero_randomness", CLIENT_STATIC, b"hello".to_vec(), [0u8; 64]),
        ("sign.server_static_ff_randomness", SERVER_STATIC, b"hello".to_vec(), [0xFFu8; 64]),
        ("sign.large_msg", ROOT, pattern_bytes(4096), sign_randomness()),
        ("sign.alt_key", SERVER_STATIC_ALT, b"abc".to_vec(), sign_randomness()),
        ("sign.eph_key", CLIENT_EPH, b"abc".to_vec(), sign_randomness()),
    ];
    let mut valid: Option<(Vec<u8>, Vec<u8>, [u8; 64])> = None;
    for (id, byte, msg, randomness) in &sign_cases {
        let sig = priv_key(*byte)
            .calculate_signature(msg, &mut FixedRng(*randomness, 0))
            .unwrap();
        let public = pub_bytes(*byte);
        assert!(verify_with(&public, msg, &sig), "oracle sign must verify: {id}");
        if *id == "sign.root_abc" {
            valid = Some((public.to_vec(), msg.clone(), sig));
        }
        case(
            checks,
            json!({"id": id, "op": "sign", "private": input_hex(&[*byte; 32]),
                   "public": bytes_json(&public), "message": input_desc(msg),
                   "randomness": input_hex(randomness),
                   "signature": bytes_json(&sig), "verify": true}),
            "xeddsa.sign",
            "XEdDSA sign(private, message, injected 64-byte randomness) == signature byte-a-byte, and verify(public, message, signature) is true",
        );
    }
    let (vpub, vmsg, vsig) = valid.unwrap();

    // Verify matrix around one valid signature.
    let l_bytes = unhex("edd3f55c1a631258d69cf7a2def9de1400000000000000000000000000000010");
    let add_l = |sig: &[u8; 64], times: u8| -> [u8; 64] {
        let mut out = *sig;
        let sign_bit = out[63] & 0x80;
        out[63] &= 0x7F;
        for _ in 0..times {
            let mut carry = 0u16;
            for i in 0..32 {
                let s = out[32 + i] as u16 + l_bytes[i] as u16 + carry;
                out[32 + i] = s as u8;
                carry = s >> 8;
            }
        }
        out[63] |= sign_bit;
        out
    };
    let mut tamper_r = vsig;
    tamper_r[0] ^= 1;
    let mut tamper_s = vsig;
    tamper_s[32] ^= 1;
    let mut flip_sign = vsig;
    flip_sign[63] ^= 0x80;
    let mut s_top_bits = vsig;
    s_top_bits[63] |= 0x70;
    let mut r_noncanonical = vsig;
    r_noncanonical[..32].copy_from_slice(&[0xFFu8; 32]);
    let mut r_small_order = vsig;
    r_small_order[..32].copy_from_slice(&[0u8; 32]);
    let verify_cases: Vec<(&str, Vec<u8>, Vec<u8>, Vec<u8>)> = vec![
        ("verify.valid", vpub.clone(), vmsg.clone(), vsig.to_vec()),
        ("verify.tampered_msg", vpub.clone(), b"abd".to_vec(), vsig.to_vec()),
        ("verify.empty_msg_vs_sig", vpub.clone(), vec![], vsig.to_vec()),
        ("verify.tampered_r", vpub.clone(), vmsg.clone(), tamper_r.to_vec()),
        ("verify.tampered_s", vpub.clone(), vmsg.clone(), tamper_s.to_vec()),
        ("verify.s_plus_l", vpub.clone(), vmsg.clone(), add_l(&vsig, 1).to_vec()),
        ("verify.s_plus_2l", vpub.clone(), vmsg.clone(), add_l(&vsig, 2).to_vec()),
        ("verify.sign_bit_flipped", vpub.clone(), vmsg.clone(), flip_sign.to_vec()),
        ("verify.s_top_bits_set", vpub.clone(), vmsg.clone(), s_top_bits.to_vec()),
        ("verify.r_noncanonical", vpub.clone(), vmsg.clone(), r_noncanonical.to_vec()),
        ("verify.r_small_order", vpub.clone(), vmsg.clone(), r_small_order.to_vec()),
        ("verify.sig_len_63", vpub.clone(), vmsg.clone(), vsig[..63].to_vec()),
        ("verify.sig_len_65", vpub.clone(), vmsg.clone(), {
            let mut v = vsig.to_vec();
            v.push(0);
            v
        }),
        ("verify.sig_len_0", vpub.clone(), vmsg.clone(), vec![]),
        ("verify.sig_all_zero", vpub.clone(), vmsg.clone(), vec![0u8; 64]),
        ("verify.wrong_pub", pub_bytes(INTERMEDIATE).to_vec(), vmsg.clone(), vsig.to_vec()),
        ("verify.pub_zero", vec![0u8; 32], vmsg.clone(), vsig.to_vec()),
        ("verify.pub_one", {
            let mut v = vec![0u8; 32];
            v[0] = 1;
            v
        }, vmsg.clone(), vsig.to_vec()),
        ("verify.pub_p_minus_1", {
            let mut v = vec![0xFFu8; 32];
            v[0] = 0xEC;
            v[31] = 0x7F;
            v
        }, vmsg.clone(), vsig.to_vec()),
        ("verify.pub_p_exact", {
            let mut v = vec![0xFFu8; 32];
            v[0] = 0xED;
            v[31] = 0x7F;
            v
        }, vmsg.clone(), vsig.to_vec()),
        ("verify.pub_all_ff", vec![0xFFu8; 32], vmsg.clone(), vsig.to_vec()),
        ("verify.pub_two_twist_or_curve", {
            let mut v = vec![0u8; 32];
            v[0] = 2;
            v
        }, vmsg.clone(), vsig.to_vec()),
        ("verify.pub_len_31", vpub[..31].to_vec(), vmsg.clone(), vsig.to_vec()),
        ("verify.pub_len_33", {
            let mut v = vpub.clone();
            v.push(0);
            v
        }, vmsg.clone(), vsig.to_vec()),
    ];
    for (id, public, msg, sig) in &verify_cases {
        let result = verify_with(public, msg, sig);
        case(
            checks,
            json!({"id": id, "op": "verify", "public": input_hex(public),
                   "message": input_desc(msg), "signature": input_hex(sig),
                   "verify": result}),
            "xeddsa.verify",
            "XEdDSA verify(public, message, signature) == fixture boolean (canonical-u, small-order, s-range and sign-bit rules as in PUBLIC_SPEC)",
        );
    }

    json!({"oracle": oracle_meta(), "cases": cases})
}
