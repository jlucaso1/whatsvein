use crate::common::*;
use serde_json::{json, Value};
use wacore_libsignal::engine::state::{KeyPair as EngineKeyPair, SessionRecord};
use wacore_libsignal::engine::{
    CryptoProvider, Engine, InitiatorParameters, ResponderParameters, RustCrypto,
};

static CRYPTO: RustCrypto = RustCrypto;

fn initiator_params(p: &Parties, with_opk: bool, signature: [u8; 64]) -> InitiatorParameters {
    InitiatorParameters {
        local_identity: EngineKeyPair {
            public: p.alice_identity_pub,
            private: p.alice_identity_priv,
        },
        local_registration: 1111,
        remote_identity: p.bob_identity_pub,
        remote_registration: 2222,
        remote_signed_pre_key: p.bob_signed_pub,
        remote_signed_pre_key_id: 7,
        remote_signed_pre_key_signature: signature,
        remote_one_time_pre_key: if with_opk {
            Some((9, p.bob_opk_pub))
        } else {
            None
        },
        remote_kyber_pre_key: None,
        base_key: EngineKeyPair {
            public: p.alice_base_pub,
            private: p.alice_base_priv,
        },
    }
}

fn responder_params(p: &Parties, with_opk: bool) -> ResponderParameters {
    ResponderParameters {
        local_identity: EngineKeyPair {
            public: p.bob_identity_pub,
            private: p.bob_identity_priv,
        },
        local_registration: 2222,
        local_signed_pre_key: EngineKeyPair {
            public: p.bob_signed_pub,
            private: p.bob_signed_priv,
        },
        local_one_time_pre_key: if with_opk {
            Some(EngineKeyPair {
                public: p.bob_opk_pub,
                private: p.bob_opk_priv,
            })
        } else {
            None
        },
        remote_identity: p.alice_identity_pub,
        remote_base_key: p.alice_base_pub,
        remote_registration: 1111,
        local_kyber_pre_key: None,
    }
}

/// Replica of the X3DH initial-secret transcript, cross-validated against
/// the real engine sessions below; divergence aborts extraction.
fn replica_secrets(
    p: &Parties,
    with_opk: bool,
) -> ([u8; 32], [u8; 32], Vec<[u8; 32]>) {
    let dh1 = CRYPTO.agreement(&p.alice_identity_priv, &p.bob_signed_pub).unwrap();
    let dh2 = CRYPTO.agreement(&p.alice_base_priv, &p.bob_identity_pub).unwrap();
    let dh3 = CRYPTO.agreement(&p.alice_base_priv, &p.bob_signed_pub).unwrap();
    let mut secrets = vec![[0xFFu8; 32], dh1, dh2, dh3];
    if with_opk {
        secrets.push(CRYPTO.agreement(&p.alice_base_priv, &p.bob_opk_pub).unwrap());
    }
    let transcript: Vec<u8> = secrets.iter().flatten().copied().collect();
    let mut expanded = [0u8; 64];
    CRYPTO
        .hkdf_sha256_zero_salt(&transcript, b"WhisperText", &mut expanded)
        .unwrap();
    let mut root = [0u8; 32];
    let mut chain = [0u8; 32];
    root.copy_from_slice(&expanded[..32]);
    chain.copy_from_slice(&expanded[32..]);
    (root, chain, secrets)
}

fn replica_fresh_root(
    root0: &[u8; 32],
    remote_pub: &[u8; 32],
    seed: u64,
) -> ([u8; 32], [u8; 32], [u8; 32], [u8; 32]) {
    // Mirror Engine::generate_private_key fill order for the initiator.
    let mut random = SeqRandom::new(seed);
    let mut private = [0u8; 32];
    wacore_libsignal::engine::RandomSource::fill(&mut random, &mut private).unwrap();
    private[0] &= 248;
    private[31] = (private[31] & 127) | 64;
    let public = CRYPTO.public_key(&private).unwrap();
    let shared = CRYPTO.agreement(&private, remote_pub).unwrap();
    let mut material = [0u8; 64];
    CRYPTO.hkdf_sha256(root0, &shared, b"WhisperRatchet", &mut material).unwrap();
    let mut next_root = [0u8; 32];
    let mut sending = [0u8; 32];
    next_root.copy_from_slice(&material[..32]);
    sending.copy_from_slice(&material[32..]);
    (private, public, next_root, sending)
}

pub fn build(checks: &mut Vec<CheckRaw>) -> Value {
    let p = Parties::new();
    let mut cases: Vec<Value> = Vec::new();

    for (id, with_opk, seed) in [
        ("x3dh.with_opk", true, 1001u64),
        ("x3dh.without_opk", false, 1002u64),
    ] {
        // Initiator session.
        let mut alice_random = SeqRandom::new(seed);
        let mut alice_engine = Engine::new(&CRYPTO, &mut alice_random);
        let alice_state = alice_engine
            .initialize_initiator(&initiator_params(&p, with_opk, p.bob_signed_signature))
            .expect("initiator init");
        // Responder session.
        let mut bob_random = SeqRandom::new(seed + 1000);
        let mut bob_engine = Engine::new(&CRYPTO, &mut bob_random);
        let bob_state = bob_engine
            .initialize_responder(&responder_params(&p, with_opk))
            .expect("responder init");

        let (root0, chain0, secrets) = replica_secrets(&p, with_opk);
        assert_eq!(bob_state.metadata.root, root0, "{id}: responder root replica diverged");
        assert_eq!(
            bob_state.sender.as_ref().unwrap().key,
            chain0,
            "{id}: responder chain replica diverged"
        );
        let (_fresh_priv, fresh_pub, fresh_root, sending) =
            replica_fresh_root(&root0, &p.bob_signed_pub, seed);
        assert_eq!(alice_state.metadata.root, fresh_root, "{id}: initiator root replica diverged");
        assert_eq!(
            alice_state.sender.as_ref().unwrap().ratchet,
            fresh_pub,
            "{id}: initiator ratchet replica diverged"
        );
        assert_eq!(
            alice_state.sender.as_ref().unwrap().key,
            sending,
            "{id}: initiator sending chain replica diverged"
        );

        cases.push(json!({
            "id": id,
            "keys": p.keys_json(),
            "signed_pre_key_id": 7,
            "one_time_pre_key_id": if with_opk { json!(9) } else { Value::Null },
            "initial_secrets": {
                "prefix_ff": hex(&secrets[0]),
                "dh": secrets[1..].iter().map(|s| hex(s)).collect::<Vec<_>>(),
                "hkdf_info": "WhisperText",
                "root": hex(&root0),
                "chain": hex(&chain0),
            },
            "initiator_session": session_json(&alice_state),
            "initiator_record": json!({
                "current_is_initiator_session": true,
            }),
            "responder_session": session_json(&bob_state),
        }));
        let _ = SessionRecord::default();
        checks.push(check(
            "x3dh.initialize",
            "x3dh.json",
            id,
            "initiator and responder initialization with fixed keys: both session snapshots (version, identities, roots, sender/receiver chains, pending prekey) exactly as fixture; replica initial secrets cross-validated against the engine sessions",
        ));
    }

    // Bad signed-prekey signature: initiator rejects before deriving.
    {
        let mut bad_sig = p.bob_signed_signature;
        bad_sig[10] ^= 0x01;
        let mut random = SeqRandom::new(1001);
        let mut engine = Engine::new(&CRYPTO, &mut random);
        let result = engine.initialize_initiator(&initiator_params(&p, true, bad_sig));
        let mut case = json!({"id": "x3dh.bad_signed_prekey_signature", "keys": p.keys_json()});
        match &result {
            Ok(_) => case["result"] = json!({"ok": true}),
            Err(e) => case["result"] = json!({"ok": false, "error": engine_error(e)}),
        }
        cases.push(case);
        checks.push(check(
            "x3dh.initialize_error",
            "x3dh.json",
            "x3dh.bad_signed_prekey_signature",
            "initiator rejects a tampered signed-prekey XEdDSA signature with this typed error",
        ));
    }

    // Small-order signed prekey public key: signature verification fails.
    {
        let mut params = initiator_params(&p, true, p.bob_signed_signature);
        params.remote_signed_pre_key = [0u8; 32];
        let mut random = SeqRandom::new(1001);
        let mut engine = Engine::new(&CRYPTO, &mut random);
        let result = engine.initialize_initiator(&params);
        let mut case = json!({"id": "x3dh.small_order_signed_prekey", "keys": p.keys_json()});
        match &result {
            Ok(_) => case["result"] = json!({"ok": true}),
            Err(e) => case["result"] = json!({"ok": false, "error": engine_error(e)}),
        }
        cases.push(case);
        checks.push(check(
            "x3dh.initialize_error",
            "x3dh.json",
            "x3dh.small_order_signed_prekey",
            "initiator with an all-zero signed-prekey public key fails with this typed error",
        ));
    }

    // Responder rejects non-canonical remote base keys.
    for (id, base) in [
        (
            "x3dh.responder_base_p_exact",
            { let mut a = [0xFFu8; 32]; a[0] = 0xED; a[31] = 0x7F; a },
        ),
        ("x3dh.responder_base_all_ff", [0xFFu8; 32]),
    ] {
        let mut params = responder_params(&p, true);
        params.remote_base_key = base;
        let mut random = SeqRandom::new(2002);
        let mut engine = Engine::new(&CRYPTO, &mut random);
        let result = engine.initialize_responder(&params);
        let mut case = json!({
            "id": id,
            "keys": p.keys_json(),
            "remote_base_key": hex(&base),
        });
        match &result {
            Ok(_) => case["result"] = json!({"ok": true}),
            Err(e) => case["result"] = json!({"ok": false, "error": engine_error(e)}),
        }
        cases.push(case);
        checks.push(check(
            "x3dh.initialize_error",
            "x3dh.json",
            id,
            "responder rejects a non-canonical remote base key with NonCanonicalBaseKey before deriving secrets",
        ));
    }

    json!({"cases": cases})
}
