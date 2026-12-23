use crate::common::*;
use serde_json::{json, Value};
use wacore_libsignal::engine::state::{KeyPair as EngineKeyPair, SessionRecord};
use wacore_libsignal::engine::wire::{PreKeySignalMessage, SignalMessage};
use wacore_libsignal::engine::{
    CryptoProvider, Engine, InitiatorParameters, ResponderParameters, RustCrypto,
};

static CRYPTO: RustCrypto = RustCrypto;

fn initiator_params(p: &Parties, with_opk: bool) -> InitiatorParameters {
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
        remote_signed_pre_key_signature: p.bob_signed_signature,
        remote_one_time_pre_key: if with_opk { Some((9, p.bob_opk_pub)) } else { None },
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

struct Pair {
    parties: Parties,
    alice_random: SeqRandom,
    bob_random: SeqRandom,
    alice: SessionRecord,
    bob: SessionRecord,
}

impl Pair {
    fn new(with_opk: bool, alice_seed: u64, bob_seed: u64) -> Self {
        let parties = Parties::new();
        let mut alice_random = SeqRandom::new(alice_seed);
        let mut alice_state = Engine::new(&CRYPTO, &mut alice_random)
            .initialize_initiator(&initiator_params(&parties, with_opk))
            .expect("initiator");
        // Pure ratchet transcripts start after the prekey wrapper exchange
        // (covered separately below), so the initiator has no pending wrapper.
        alice_state.pending_pre_key = None;
        let mut bob_random = SeqRandom::new(bob_seed);
        let bob_state = Engine::new(&CRYPTO, &mut bob_random)
            .initialize_responder(&responder_params(&parties, with_opk))
            .expect("responder");
        let mut alice = SessionRecord::default();
        alice.current = Some(alice_state);
        alice.reservation.waive();
        let mut bob = SessionRecord::default();
        bob.current = Some(bob_state);
        bob.reservation.waive();
        Self {
            parties,
            alice_random,
            bob_random,
            alice,
            bob,
        }
    }

    fn encrypt_alice(&mut self, plaintext: &[u8]) -> Result<Vec<u8>, wacore_libsignal::engine::Error> {
        Engine::new(&CRYPTO, &mut self.alice_random).encrypt(&mut self.alice, plaintext)
    }

    fn encrypt_bob(&mut self, plaintext: &[u8]) -> Result<Vec<u8>, wacore_libsignal::engine::Error> {
        Engine::new(&CRYPTO, &mut self.bob_random).encrypt(&mut self.bob, plaintext)
    }

    fn decrypt_bob(&mut self, input: &[u8]) -> Result<Vec<u8>, wacore_libsignal::engine::Error> {
        Engine::new(&CRYPTO, &mut self.bob_random).decrypt(&mut self.bob, input)
    }

    fn decrypt_alice(&mut self, input: &[u8]) -> Result<Vec<u8>, wacore_libsignal::engine::Error> {
        Engine::new(&CRYPTO, &mut self.alice_random).decrypt(&mut self.alice, input)
    }

    fn alice_snap(&self) -> Value {
        self.alice.current.as_ref().map(session_json).unwrap_or(Value::Null)
    }

    fn bob_snap(&self) -> Value {
        self.bob.current.as_ref().map(session_json).unwrap_or(Value::Null)
    }
}

fn enc_step(actor: &str, plaintext: &[u8], output: &Result<Vec<u8>, wacore_libsignal::engine::Error>, snap: Value) -> Value {
    match output {
        Ok(bytes) => json!({"op": "encrypt", "actor": actor, "plaintext": hx(plaintext), "output": hx(bytes), "state": snap}),
        Err(e) => json!({"op": "encrypt", "actor": actor, "plaintext": hx(plaintext), "output": null, "error": engine_error(e), "state": snap}),
    }
}

fn dec_step(actor: &str, input: &[u8], result: &Result<Vec<u8>, wacore_libsignal::engine::Error>, snap: Value) -> Value {
    match result {
        Ok(pt) => json!({"op": "decrypt", "actor": actor, "input": hx(input), "plaintext": hx(pt), "state": snap}),
        Err(e) => json!({"op": "decrypt", "actor": actor, "input": hx(input), "plaintext": null, "error": engine_error(e), "state": snap}),
    }
}

pub fn build(checks: &mut Vec<CheckRaw>) -> Value {
    let mut cases: Vec<Value> = Vec::new();

    // In-order exchange.
    {
        let mut pair = Pair::new(true, 1001, 2002);
        let mut steps = Vec::new();
        for m in ["one", "two", "three"] {
            let pt = format!("pairwise in-order message {m}");
            let ct = pair.encrypt_alice(pt.as_bytes());
            steps.push(enc_step("alice", pt.as_bytes(), &ct, pair.alice_snap()));
            let ct_bytes = ct.expect("encrypt");
            let dec = pair.decrypt_bob(&ct_bytes);
            assert_eq!(dec.as_ref().ok().map(|v| v.as_slice()), Some(pt.as_bytes()));
            steps.push(dec_step("bob", &ct_bytes, &dec, pair.bob_snap()));
        }
        cases.push(json!({"id": "pairwise.in_order", "keys": pair.parties.keys_json(), "steps": steps}));
        checks.push(check(
            "pairwise.transcript",
            "pairwise.json",
            "pairwise.in_order",
            "replay: initiator encrypts three messages, responder decrypts in order; every ciphertext, plaintext, error and post-step session snapshot matches exactly",
        ));
    }

    // Reply ratchet step both directions.
    {
        let mut pair = Pair::new(true, 1001, 2002);
        let mut steps = Vec::new();
        let a0 = pair.encrypt_alice(b"alice first");
        steps.push(enc_step("alice", b"alice first", &a0, pair.alice_snap()));
        let a0b = a0.expect("a0");
        let d = pair.decrypt_bob(&a0b);
        steps.push(dec_step("bob", &a0b, &d, pair.bob_snap()));
        for pt in ["bob reply zero", "bob reply one"] {
            let ct = pair.encrypt_bob(pt.as_bytes());
            steps.push(enc_step("bob", pt.as_bytes(), &ct, pair.bob_snap()));
            let ctb = ct.expect("bob encrypt");
            let dec = pair.decrypt_alice(&ctb);
            assert_eq!(dec.as_ref().ok().map(|v| v.as_slice()), Some(pt.as_bytes()));
            steps.push(dec_step("alice", &ctb, &dec, pair.alice_snap()));
        }
        let a1 = pair.encrypt_alice(b"alice again");
        steps.push(enc_step("alice", b"alice again", &a1, pair.alice_snap()));
        let a1b = a1.expect("a1");
        let d = pair.decrypt_bob(&a1b);
        steps.push(dec_step("bob", &a1b, &d, pair.bob_snap()));
        cases.push(json!({"id": "pairwise.reply_ratchet", "keys": pair.parties.keys_json(), "steps": steps}));
        checks.push(check(
            "pairwise.transcript",
            "pairwise.json",
            "pairwise.reply_ratchet",
            "replay: DH ratchet steps on each direction change (new ratchet keys from injected randomness, previous_counter tracking, root evolution) match step by step",
        ));
    }

    // Out-of-order delivery with skipped keys.
    {
        let mut pair = Pair::new(true, 3003, 4004);
        let mut steps = Vec::new();
        let mut cts: Vec<Vec<u8>> = Vec::new();
        for i in 0..5 {
            let pt = format!("out of order {i}");
            let ct = pair.encrypt_alice(pt.as_bytes()).expect("encrypt");
            steps.push(enc_step("alice", pt.as_bytes(), &Ok(ct.clone()), pair.alice_snap()));
            cts.push(ct);
        }
        for &idx in &[2usize, 0, 4, 1, 3] {
            let dec = pair.decrypt_bob(&cts[idx]);
            assert_eq!(dec.as_ref().ok().map(|v| v.as_slice()), Some(format!("out of order {idx}").as_bytes()));
            steps.push(dec_step("bob", &cts[idx], &dec, pair.bob_snap()));
        }
        cases.push(json!({"id": "pairwise.out_of_order", "keys": pair.parties.keys_json(), "steps": steps}));
        checks.push(check(
            "pairwise.transcript",
            "pairwise.json",
            "pairwise.out_of_order",
            "replay: five messages delivered in order 2,0,4,1,3 decrypt via skipped message keys; snapshots pin skipped-key retention and consumption",
        ));
    }

    // Duplicate, tamper, and state-unchanged-on-failure.
    {
        let mut pair = Pair::new(true, 1001, 2002);
        let mut steps = Vec::new();
        let m0 = pair.encrypt_alice(b"dup zero").expect("m0");
        let m1 = pair.encrypt_alice(b"dup one").expect("m1");
        let m2 = pair.encrypt_alice(b"dup two").expect("m2");
        let d = pair.decrypt_bob(&m0);
        steps.push(dec_step("bob", &m0, &d, pair.bob_snap()));
        let before = pair.bob_snap();
        let d = pair.decrypt_bob(&m0);
        assert!(d.is_err());
        steps.push(dec_step("bob", &m0, &d, pair.bob_snap()));
        assert_eq!(pair.bob_snap(), before, "duplicate changed state");

        let tampered = {
            let mut msg = SignalMessage::decode(&m1).expect("decode m1");
            msg.ciphertext[0] ^= 0xFF;
            msg.encode()
        };
        let d = pair.decrypt_bob(&tampered);
        steps.push(dec_step("bob", &tampered, &d, pair.bob_snap()));
        assert_eq!(pair.bob_snap(), before, "ciphertext tamper changed state");

        let bad_mac = {
            let mut msg = SignalMessage::decode(&m1).expect("decode m1");
            msg.mac[0] ^= 0xFF;
            msg.encode()
        };
        let d = pair.decrypt_bob(&bad_mac);
        steps.push(dec_step("bob", &bad_mac, &d, pair.bob_snap()));
        assert_eq!(pair.bob_snap(), before, "mac tamper changed state");

        let bad_version = {
            let mut bytes = m1.clone();
            bytes[0] = 0x23;
            bytes
        };
        let d = pair.decrypt_bob(&bad_version);
        steps.push(dec_step("bob", &bad_version, &d, pair.bob_snap()));
        assert_eq!(pair.bob_snap(), before, "version tamper changed state");

        let d = pair.decrypt_bob(&m1);
        assert_eq!(d.as_ref().ok().map(|v| v.as_slice()), Some(&b"dup one"[..]));
        steps.push(dec_step("bob", &m1, &d, pair.bob_snap()));
        let d = pair.decrypt_bob(&m2);
        steps.push(dec_step("bob", &m2, &d, pair.bob_snap()));
        cases.push(json!({"id": "pairwise.duplicate_and_tamper", "keys": pair.parties.keys_json(), "steps": steps}));
        checks.push(check(
            "pairwise.transcript",
            "pairwise.json",
            "pairwise.duplicate_and_tamper",
            "replay: duplicate delivery is Duplicate, ciphertext/MAC/version tampering fails with the fixture errors, failed decrypts leave the session snapshot unchanged, later valid messages still decrypt",
        ));
    }

    // Future gap beyond the peer limit.
    {
        let mut pair = Pair::new(true, 1001, 2002);
        let mut first: Option<Vec<u8>> = None;
        let mut last: Option<Vec<u8>> = None;
        for i in 0..2002 {
            let ct = pair.encrypt_alice(b"gap").expect("gap encrypt");
            if i == 0 {
                first = Some(ct.clone());
            }
            last = Some(ct);
        }
        let first = first.unwrap();
        let last = last.unwrap();
        let alice_after = pair.alice_snap();
        let d = pair.decrypt_bob(&last);
        assert!(matches!(d, Err(wacore_libsignal::engine::Error::FutureMessage)));
        let bob_after_fail = pair.bob_snap();
        let d0 = pair.decrypt_bob(&first);
        assert_eq!(d0.as_ref().ok().map(|v| v.as_slice()), Some(&b"gap"[..]));
        cases.push(json!({
            "id": "pairwise.future_gap",
            "keys": pair.parties.keys_json(),
            "advance": {"count": 2001, "plaintext": hx(b"gap"), "note": "initiator encrypts 2001 further copies of the same plaintext after first_ciphertext to reach last_ciphertext at counter 2001"},
            "first_ciphertext": hx(&first),
            "last_ciphertext": hx(&last),
            "alice_after": alice_after,
            "decrypt_last": {"result": {"ok": false, "error": engine_error(&d.unwrap_err())}, "bob_state": bob_after_fail},
            "decrypt_first": {"plaintext": hx(b"gap"), "bob_state": pair.bob_snap()},
        }));
        checks.push(check(
            "pairwise.future_gap",
            "pairwise.json",
            "pairwise.future_gap",
            "replay: same-plaintext gap of 2001 (> PEER_FUTURE_LIMIT 2000) is FutureMessage with responder state unchanged; the first message still decrypts afterwards",
        ));
    }

    // Empty and large plaintexts.
    {
        let mut pair = Pair::new(false, 5005, 6006);
        let mut steps = Vec::new();
        let large: Vec<u8> = (0..10000).map(|i| ((i * 31 + 7) % 256) as u8).collect();
        for pt in [vec![], b"pairwise unicode \xE2\x9C\x93 payload".to_vec(), large.clone()] {
            let ct = pair.encrypt_alice(&pt).expect("encrypt");
            steps.push(enc_step("alice", &pt, &Ok(ct.clone()), pair.alice_snap()));
            let dec = pair.decrypt_bob(&ct);
            assert_eq!(dec.as_ref().ok().map(|v| v.as_slice()), Some(pt.as_slice()));
            steps.push(dec_step("bob", &ct, &dec, pair.bob_snap()));
        }
        cases.push(json!({"id": "pairwise.empty_and_large", "keys": pair.parties.keys_json(), "steps": steps}));
        checks.push(check(
            "pairwise.transcript",
            "pairwise.json",
            "pairwise.empty_and_large",
            "replay: empty, non-ASCII and 10000-byte plaintexts round-trip with byte-exact ciphertexts (no one-time prekey session)",
        ));
    }

    // Reservation gate.
    {
        let parties = Parties::new();
        let mut random = SeqRandom::new(1001);
        let state = Engine::new(&CRYPTO, &mut random)
            .initialize_initiator(&initiator_params(&parties, true))
            .expect("init");
        let mut record = SessionRecord::default();
        record.current = Some(state);
        let mut steps = Vec::new();
        let r = Engine::new(&CRYPTO, &mut random).encrypt(&mut record, b"reserved zero");
        steps.push(enc_step("alice", b"reserved zero", &r, session_json(record.current.as_ref().unwrap())));
        let ceiling = record.reservation.prepare(0, 2, [0xAB; 16]);
        steps.push(json!({"op": "reservation_prepare", "next_counter": 0, "count": 2, "incarnation": hex(&[0xAB; 16]), "ceiling": ceiling.ok()}));
        let r = Engine::new(&CRYPTO, &mut random).encrypt(&mut record, b"reserved zero");
        steps.push(enc_step("alice", b"reserved zero", &r, session_json(record.current.as_ref().unwrap())));
        record.reservation.mark_committed();
        steps.push(json!({"op": "reservation_mark_committed"}));
        let r0 = Engine::new(&CRYPTO, &mut random).encrypt(&mut record, b"reserved zero");
        steps.push(enc_step("alice", b"reserved zero", &r0, session_json(record.current.as_ref().unwrap())));
        let r1 = Engine::new(&CRYPTO, &mut random).encrypt(&mut record, b"reserved one");
        steps.push(enc_step("alice", b"reserved one", &r1, session_json(record.current.as_ref().unwrap())));
        let r2 = Engine::new(&CRYPTO, &mut random).encrypt(&mut record, b"reserved two");
        steps.push(enc_step("alice", b"reserved two", &r2, session_json(record.current.as_ref().unwrap())));
        let prepare_err0 = record.reservation.prepare(0, 0, [0xAB; 16]);
        let prepare_decrease = record.reservation.prepare(0, 2, [0xAB; 16]);
        let prepare_overflow = record.reservation.prepare(u32::MAX, 1, [0xAB; 16]);
        let fmt_prepare = |r: &Result<u32, wacore_libsignal::engine::Error>| match r {
            Ok(c) => json!({"ok": true, "ceiling": c}),
            Err(e) => json!({"ok": false, "error": engine_error(e)}),
        };
        cases.push(json!({
            "id": "pairwise.reservation_gate",
            "keys": parties.keys_json(),
            "steps": steps,
            "prepare_count_zero": fmt_prepare(&prepare_err0),
            "prepare_decrease_after_ceiling_2": fmt_prepare(&prepare_decrease),
            "prepare_overflow": fmt_prepare(&prepare_overflow),
        }));
        checks.push(check(
            "pairwise.reservation",
            "pairwise.json",
            "pairwise.reservation_gate",
            "encrypt requires a committed reservation covering the counter (prepare alone is not enough); prepare size/decrease/overflow errors exactly as fixture",
        ));
    }

    // Session version gate and counter tamper.
    {
        let mut pair = Pair::new(true, 1001, 2002);
        let ct = pair.encrypt_alice(b"version probe").expect("encrypt");
        let tampered_counter = {
            let mut msg = SignalMessage::decode(&ct).expect("decode");
            msg.counter += 5;
            msg.encode()
        };
        let before = pair.bob_snap();
        let d = pair.decrypt_bob(&tampered_counter);
        assert!(d.is_err());
        assert_eq!(pair.bob_snap(), before);
        let d_ok = pair.decrypt_bob(&ct);
        assert_eq!(d_ok.as_ref().ok().map(|v| v.as_slice()), Some(&b"version probe"[..]));

        let mut pair2 = Pair::new(true, 1001, 2002);
        {
            let state = pair2.alice.current.as_mut().unwrap();
            std::sync::Arc::make_mut(&mut state.metadata).version = 2;
        }
        let r = pair2.encrypt_alice(b"old version");
        cases.push(json!({
            "id": "pairwise.version_and_counter_tamper",
            "keys": pair.parties.keys_json(),
            "counter_tamper": {
                "valid": hx(&ct),
                "tampered": hx(&tampered_counter),
                "error": engine_error(&d.unwrap_err()),
                "bob_state_unchanged": true,
                "then_valid_plaintext": hx(b"version probe"),
            },
            "session_version_2_encrypt": {"result": {"ok": false, "error": engine_error(&r.unwrap_err())}},
        }));
        checks.push(check(
            "pairwise.version_gate",
            "pairwise.json",
            "pairwise.version_and_counter_tamper",
            "counter tamper inside the future limit fails authentication with state unchanged and the valid message still decrypts; encrypting under session version 2 is a Version error",
        ));
    }

    json!({"cases": cases})
}

pub fn build_prekey(checks: &mut Vec<CheckRaw>) -> Value {
    let mut cases: Vec<Value> = Vec::new();

    // Successful prekey-message establishment, with and without one-time prekey.
    for (id, with_opk) in [("prekey.with_opk", true), ("prekey.without_opk", false)] {
        let parties = Parties::new();
        let mut alice_random = SeqRandom::new(1001);
        let alice_state = Engine::new(&CRYPTO, &mut alice_random)
            .initialize_initiator(&initiator_params(&parties, with_opk))
            .expect("init alice");
        let mut alice = SessionRecord::default();
        alice.current = Some(alice_state);
        alice.reservation.waive();
        let wrapper = Engine::new(&CRYPTO, &mut alice_random)
            .encrypt(&mut alice, b"prekey hello")
            .expect("encrypt wrapper");
        let second = Engine::new(&CRYPTO, &mut alice_random)
            .encrypt(&mut alice, b"prekey second")
            .expect("encrypt second");

        let mut bob_random = SeqRandom::new(2002);
        let mut bob = SessionRecord::default();
        bob.reservation.waive();
        let mut params = responder_params(&parties, with_opk);
        let decrypted = Engine::new(&CRYPTO, &mut bob_random).decrypt_pre_key(&mut bob, &wrapper, &params);
        assert_eq!(decrypted.as_ref().ok().map(|v| v.as_slice()), Some(&b"prekey hello"[..]));
        let bob_after = bob.current.as_ref().map(session_json).unwrap_or(Value::Null);

        // Bob can now encrypt a reply on the established session. The
        // install inside decrypt_pre_key reset the reservation, so waive again.
        bob.reservation.waive();
        let reply = Engine::new(&CRYPTO, &mut bob_random).encrypt(&mut bob, b"bob reply");
        let decrypted_reply = match &reply {
            Ok(ct) => {
                let dec = Engine::new(&CRYPTO, &mut alice_random).decrypt(&mut alice, ct);
                Some(dec)
            }
            Err(_) => None,
        };
        params.local_kyber_pre_key = None;
        let bob_reply_json: Value = reply.as_ref().map(|ct| hx(ct)).unwrap_or(Value::Null);
        let reply_decrypted_json: Value = match &decrypted_reply {
            None => Value::Null,
            Some(Ok(pt)) => hx(pt),
            Some(Err(e)) => json!({"error": engine_error(e)}),
        };
        cases.push(json!({
            "id": id,
            "keys": parties.keys_json(),
            "wrapper": hx(&wrapper),
            "second_alice_message": hx(&second),
            "plaintext": hx(b"prekey hello"),
            "bob_session": bob_after,
            "bob_reply": bob_reply_json,
            "bob_reply_decrypted_by_alice": reply_decrypted_json,
            "alice_session_after_reply": alice.current.as_ref().map(session_json),
        }));
        checks.push(check(
            "pairwise.prekey_message",
            "pairwise.json",
            id,
            "replay: first initiator message is a prekey wrapper; responder decrypt_pre_key establishes the session, oracles snapshots and the reply round-trip match exactly",
        ));
    }

    // Prekey establishment errors against a valid with-opk wrapper.
    {
        let parties = Parties::new();
        let mut alice_random = SeqRandom::new(1001);
        let alice_state = Engine::new(&CRYPTO, &mut alice_random)
            .initialize_initiator(&initiator_params(&parties, true))
            .expect("init alice");
        let mut alice = SessionRecord::default();
        alice.current = Some(alice_state);
        alice.reservation.waive();
        let wrapper = Engine::new(&CRYPTO, &mut alice_random)
            .encrypt(&mut alice, b"prekey hello")
            .expect("encrypt wrapper");

        let mut run_case = |id: &str, params: ResponderParameters, input: &[u8]| {
            let mut bob_random = SeqRandom::new(2002);
            let mut bob = SessionRecord::default();
            let result = Engine::new(&CRYPTO, &mut bob_random).decrypt_pre_key(&mut bob, input, &params);
            let mut case = json!({"id": id, "wrapper": hx(input), "bob_still_empty": bob.current.is_none()});
            match &result {
                Ok(pt) => case["result"] = json!({"ok": true, "plaintext": hx(pt)}),
                Err(e) => case["result"] = json!({"ok": false, "error": engine_error(e)}),
            }
            cases.push(case);
            checks.push(check(
                "pairwise.prekey_error",
                "pairwise.json",
                id,
                "decrypt_pre_key mismatch result/error exactly as fixture; failed establishment leaves the responder record empty",
            ));
        };

        let mut p1 = responder_params(&parties, true);
        p1.remote_identity = CRYPTO.public_key(&arr32(0x99)).unwrap();
        run_case("prekey_err.identity_mismatch", p1, &wrapper);

        let mut p2 = responder_params(&parties, true);
        p2.remote_base_key = CRYPTO.public_key(&arr32(0x88)).unwrap();
        run_case("prekey_err.base_key_mismatch", p2, &wrapper);

        let mut p3 = responder_params(&parties, true);
        p3.remote_registration += 1;
        run_case("prekey_err.registration_mismatch", p3, &wrapper);

        let p4 = responder_params(&parties, false);
        run_case("prekey_err.opk_missing_in_params", p4, &wrapper);

        // Wrapper carrying Kyber fields but no local Kyber prekey.
        {
            let decoded = PreKeySignalMessage::decode(&wrapper).expect("decode wrapper");
            let kyber_wrapper = PreKeySignalMessage {
                kyber_pre_key_id: Some(3),
                kyber_ciphertext: Some(vec![0xEE; 32]),
                ..decoded
            };
            let bytes = kyber_wrapper.encode();
            let p5 = responder_params(&parties, true);
            run_case("prekey_err.kyber_fields_without_local", p5, &bytes);
        }

        // Non-canonical base key in a crafted wrapper.
        {
            let inner = SignalMessage {
                ratchet: arr32(0x11),
                counter: 0,
                previous_counter: 0,
                ciphertext: vec![0xAA; 16],
                mac: [0xBB; 8],
            }
            .encode();
            let p_exact: [u8; 32] = { let mut a = [0xFFu8; 32]; a[0] = 0xED; a[31] = 0x7F; a };
            let crafted = PreKeySignalMessage {
                registration: 1111,
                pre_key_id: Some(9),
                signed_pre_key_id: 7,
                base_key: p_exact,
                identity: parties.alice_identity_pub,
                message: inner,
                kyber_pre_key_id: None,
                kyber_ciphertext: None,
            }
            .encode();
            let mut p6 = responder_params(&parties, true);
            p6.remote_base_key = p_exact;
            run_case("prekey_err.noncanonical_base_key", p6, &crafted);
        }

        // Tampered inner ciphertext: establishment derivation succeeds but
        // authentication of the inner message fails; record stays empty.
        {
            let decoded = PreKeySignalMessage::decode(&wrapper).expect("decode wrapper");
            let mut inner = SignalMessage::decode(&decoded.message).expect("decode inner");
            inner.ciphertext[0] ^= 0xFF;
            let tampered = PreKeySignalMessage {
                message: inner.encode(),
                ..decoded
            }
            .encode();
            let p7 = responder_params(&parties, true);
            run_case("prekey_err.tampered_inner", p7, &tampered);
        }
    }

    // Wrapper without one-time prekey id but params carry one.
    {
        let parties = Parties::new();
        let mut alice_random = SeqRandom::new(1001);
        let alice_state = Engine::new(&CRYPTO, &mut alice_random)
            .initialize_initiator(&initiator_params(&parties, false))
            .expect("init alice");
        let mut alice = SessionRecord::default();
        alice.current = Some(alice_state);
        alice.reservation.waive();
        let wrapper = Engine::new(&CRYPTO, &mut alice_random)
            .encrypt(&mut alice, b"prekey hello")
            .expect("encrypt wrapper");
        let mut bob_random = SeqRandom::new(2002);
        let mut bob = SessionRecord::default();
        let params = responder_params(&parties, true);
        let result = Engine::new(&CRYPTO, &mut bob_random).decrypt_pre_key(&mut bob, &wrapper, &params);
        let mut case = json!({"id": "prekey_err.opk_unexpected_in_params", "wrapper": hx(&wrapper), "bob_still_empty": bob.current.is_none()});
        match &result {
            Ok(pt) => case["result"] = json!({"ok": true, "plaintext": hx(pt)}),
            Err(e) => case["result"] = json!({"ok": false, "error": engine_error(e)}),
        }
        cases.push(case);
        checks.push(check(
            "pairwise.prekey_error",
            "pairwise.json",
            "prekey_err.opk_unexpected_in_params",
            "decrypt_pre_key mismatch result/error exactly as fixture; failed establishment leaves the responder record empty",
        ));
    }

    json!({"cases": cases})
}

