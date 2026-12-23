use crate::common::*;
use serde_json::{json, Value};
use wacore_libsignal::engine::state::{SenderKeyRecord, SenderKeyState};
use wacore_libsignal::engine::wire::{SenderKeyDistribution, SenderKeyMessage};
use wacore_libsignal::engine::{Engine, Error as EngineError, RustCrypto};

static CRYPTO: RustCrypto = RustCrypto;

fn record_json(record: &SenderKeyRecord) -> Value {
    json!({
        "states": record.states.iter().map(|s| json!({
            "id": s.id,
            "iteration": s.iteration,
            "chain_key": hex(&s.chain_key),
            "signing_public": hex(&s.signing_public),
            "signing_private_present": s.signing_private.is_some(),
            "skipped": s.skipped.iter().map(|k| json!({
                "iteration": k.iteration,
                "seed": hex(&k.seed),
            })).collect::<Vec<_>>(),
        })).collect::<Vec<_>>(),
        "reservation_waived": record.reservation.is_waived(),
    })
}

fn enc_step(actor: &str, plaintext: &[u8], output: &Result<Vec<u8>, EngineError>, snap: Value) -> Value {
    match output {
        Ok(bytes) => json!({"op": "encrypt_sender_key", "actor": actor, "plaintext": hx(plaintext), "output": hx(bytes), "state": snap}),
        Err(e) => json!({"op": "encrypt_sender_key", "actor": actor, "plaintext": hx(plaintext), "output": null, "error": engine_error(e), "state": snap}),
    }
}

fn dec_step(actor: &str, input: &[u8], result: &Result<Vec<u8>, EngineError>, snap: Value) -> Value {
    match result {
        Ok(pt) => json!({"op": "decrypt_sender_key", "actor": actor, "input": hx(input), "plaintext": hx(pt), "state": snap}),
        Err(e) => json!({"op": "decrypt_sender_key", "actor": actor, "input": hx(input), "plaintext": null, "error": engine_error(e), "state": snap}),
    }
}

struct SenderPair {
    alice_random: SeqRandom,
    bob_random: SeqRandom,
    alice: SenderKeyRecord,
    bob: SenderKeyRecord,
}

impl SenderPair {
    fn new(seed: u64) -> Self {
        Self {
            alice_random: SeqRandom::new(seed),
            bob_random: SeqRandom::new(seed + 7000),
            alice: SenderKeyRecord::default(),
            bob: SenderKeyRecord::default(),
        }
    }

    fn create_dist(&mut self) -> Result<Vec<u8>, EngineError> {
        Engine::new(&CRYPTO, &mut self.alice_random).create_sender_distribution(&mut self.alice)
    }

    fn process_dist(&mut self, input: &[u8]) -> Result<(), EngineError> {
        Engine::new(&CRYPTO, &mut self.bob_random).process_sender_distribution(&mut self.bob, input)
    }

    fn encrypt(&mut self, plaintext: &[u8]) -> Result<Vec<u8>, EngineError> {
        Engine::new(&CRYPTO, &mut self.alice_random).encrypt_sender_key(&mut self.alice, plaintext)
    }

    fn decrypt(&mut self, input: &[u8]) -> Result<Vec<u8>, EngineError> {
        Engine::new(&CRYPTO, &mut self.bob_random).decrypt_sender_key(&mut self.bob, input)
    }

    fn setup(&mut self) -> Vec<u8> {
        let dist = self.create_dist().expect("create distribution");
        self.alice.reservation.waive();
        self.process_dist(&dist).expect("process distribution");
        dist
    }
}

pub fn build(checks: &mut Vec<CheckRaw>) -> Value {
    let mut cases: Vec<Value> = Vec::new();

    // Creation + in-order exchange.
    {
        let mut pair = SenderPair::new(9100);
        let dist = pair.create_dist().expect("create");
        let decoded = SenderKeyDistribution::decode(&dist).expect("decode own distribution");
        let alice_after_create = record_json(&pair.alice);
        pair.alice.reservation.waive();
        pair.process_dist(&dist).expect("process");
        let bob_after_process = record_json(&pair.bob);
        let mut steps = Vec::new();
        steps.push(json!({"op": "create_sender_distribution", "output": hx(&dist), "decoded": {
            "id": decoded.id,
            "iteration": decoded.iteration,
            "chain_key": hex(&decoded.chain_key),
            "signing_key": hex(&decoded.signing_key),
        }, "state": alice_after_create}));
        steps.push(json!({"op": "process_sender_distribution", "state": bob_after_process}));
        for pt in ["group zero", "group one", "group two"] {
            let ct = pair.encrypt(pt.as_bytes());
            steps.push(enc_step("alice", pt.as_bytes(), &ct, record_json(&pair.alice)));
            let ctb = ct.expect("encrypt");
            let dec = pair.decrypt(&ctb);
            assert_eq!(dec.as_ref().ok().map(|v| v.as_slice()), Some(pt.as_bytes()));
            steps.push(dec_step("bob", &ctb, &dec, record_json(&pair.bob)));
        }
        // Re-creating returns the current advanced distribution, no new state.
        let dist2 = pair.create_dist().expect("create again");
        cases.push(json!({"id": "sender.in_order", "steps": steps, "redistribute_after": hx(&dist2)}));
        checks.push(check(
            "sender.transcript",
            "sender.json",
            "sender.in_order",
            "replay: distribution creation with injected randomness (signing key, chain key, masked id), peer processing, and three in-order sender-key messages match outputs and snapshots; re-creation returns the current distribution",
        ));
        let _ = SenderKeyState {
            id: 0,
            iteration: 0,
            chain_key: [0; 32],
            signing_public: [0; 32],
            signing_private: None,
            skipped: Default::default(),
        };
    }

    // Out-of-order + duplicate.
    {
        let mut pair = SenderPair::new(9200);
        pair.setup();
        let mut steps = Vec::new();
        let mut cts: Vec<Vec<u8>> = Vec::new();
        for i in 0..6 {
            let pt = format!("group grief {i}");
            let ct = pair.encrypt(pt.as_bytes()).expect("encrypt");
            steps.push(enc_step("alice", pt.as_bytes(), &Ok(ct.clone()), record_json(&pair.alice)));
            cts.push(ct);
        }
        for &idx in &[2usize, 0, 4, 2, 1, 3, 5, 3] {
            let dec = pair.decrypt(&cts[idx]);
            steps.push(dec_step("bob", &cts[idx], &dec, record_json(&pair.bob)));
        }
        cases.push(json!({"id": "sender.out_of_order_duplicate", "steps": steps}));
        checks.push(check(
            "sender.transcript",
            "sender.json",
            "sender.out_of_order_duplicate",
            "replay: six sender messages delivered 2,0,4,2(duplicate),1,3,5,3(duplicate) with skipped-seed retention and Duplicate errors exactly as fixture",
        ));
    }

    // Reprocessing a distribution retains consumed position.
    {
        let mut pair = SenderPair::new(9300);
        pair.setup();
        let mut steps = Vec::new();
        let m0 = pair.encrypt(b"retain zero").expect("m0");
        let m1 = pair.encrypt(b"retain one").expect("m1");
        let d = pair.decrypt(&m0);
        steps.push(dec_step("bob", &m0, &d, record_json(&pair.bob)));
        let d = pair.decrypt(&m1);
        steps.push(dec_step("bob", &m1, &d, record_json(&pair.bob)));
        let m2 = pair.encrypt(b"retain two").expect("m2");
        steps.push(enc_step("alice", b"retain two", &Ok(m2.clone()), record_json(&pair.alice)));
        let dist2 = pair.create_dist().expect("redistribute");
        steps.push(json!({"op": "create_sender_distribution_again", "output": hx(&dist2), "state": record_json(&pair.alice)}));
        let r = pair.process_dist(&dist2);
        steps.push(json!({"op": "process_sender_distribution_again", "result": outcome(&r), "state": record_json(&pair.bob)}));
        let d = pair.decrypt(&m2);
        assert_eq!(d.as_ref().ok().map(|v| v.as_slice()), Some(&b"retain two"[..]));
        steps.push(dec_step("bob", &m2, &d, record_json(&pair.bob)));
        let d = pair.decrypt(&m1);
        steps.push(dec_step("bob", &m1, &d, record_json(&pair.bob)));
        cases.push(json!({"id": "sender.reprocess_retains_position", "steps": steps}));
        checks.push(check(
            "sender.transcript",
            "sender.json",
            "sender.reprocess_retains_position",
            "replay: reprocessing the same id+signing distribution after consuming messages retains the consumed position (newer advertised iteration does not rewind); the next message decrypts and the consumed one stays Duplicate",
        ));
    }

    // Missing-key and reservation precedence.
    {
        let mut pair = SenderPair::new(9400);
        let empty_encrypt = pair.encrypt(b"nobody");
        let mut case = json!({"id": "sender.missing_and_reservation"});
        match &empty_encrypt {
            Ok(_) => case["empty_record_encrypt"] = json!({"ok": true}),
            Err(e) => case["empty_record_encrypt"] = json!({"ok": false, "error": engine_error(e)}),
        }
        pair.setup();
        let ct = pair.encrypt(b"known group").expect("encrypt");
        // Bob encrypts on a receiving-only state: reservation error first.
        let bob_no_waive = Engine::new(&CRYPTO, &mut pair.bob_random)
            .encrypt_sender_key(&mut pair.bob, b"bob cannot");
        // setup() did not waive bob (only alice); process called reset_chain.
        let bob_waived = {
            pair.bob.reservation.waive();
            Engine::new(&CRYPTO, &mut pair.bob_random).encrypt_sender_key(&mut pair.bob, b"bob cannot")
        };
        let fmt = |r: &Result<Vec<u8>, EngineError>| match r {
            Ok(_) => json!({"ok": true}),
            Err(e) => json!({"ok": false, "error": engine_error(e)}),
        };
        case["receiving_only_no_reservation"] = fmt(&bob_no_waive);
        case["receiving_only_waived"] = fmt(&bob_waived);
        // Unknown distribution id on decrypt (checked before signature).
        let unknown = {
            let mut msg = SenderKeyMessage::decode(&ct).expect("decode");
            msg.id = msg.id.wrapping_add(77);
            msg.encode()
        };
        let dec_unknown = pair.decrypt(&unknown);
        case["unknown_id_message"] = hx(&unknown);
        case["unknown_id_decrypt"] = match &dec_unknown {
            Ok(_) => json!({"ok": true}),
            Err(e) => json!({"ok": false, "error": engine_error(e)}),
        };
        let dec_good = pair.decrypt(&ct);
        case["then_good_decrypts"] = json!(dec_good.is_ok());
        cases.push(case);
        checks.push(check(
            "sender.missing_key",
            "sender.json",
            "sender.missing_and_reservation",
            "encrypt on an empty record is MissingKey; on a receiving-only state the reservation gate fires before the missing signing key; decrypt under an unknown id is MissingKey before signature verification",
        ));
    }

    // Tamper evidence: signature covers ciphertext; failures do not advance.
    {
        let mut pair = SenderPair::new(9500);
        pair.setup();
        let ct = pair.encrypt(b"tamper target").expect("encrypt");
        let before = record_json(&pair.bob);
        let tamper_ct = {
            let mut msg = SenderKeyMessage::decode(&ct).expect("decode");
            msg.ciphertext[0] ^= 0xFF;
            msg.encode()
        };
        let d1 = pair.decrypt(&tamper_ct);
        assert_eq!(record_json(&pair.bob), before);
        let tamper_sig = {
            let mut msg = SenderKeyMessage::decode(&ct).expect("decode");
            msg.signature[0] ^= 0xFF;
            msg.encode()
        };
        let d2 = pair.decrypt(&tamper_sig);
        assert_eq!(record_json(&pair.bob), before);
        let d3 = pair.decrypt(&ct);
        assert_eq!(d3.as_ref().ok().map(|v| v.as_slice()), Some(&b"tamper target"[..]));
        cases.push(json!({
            "id": "sender.tamper",
            "valid": hx(&ct),
            "tamper_ciphertext": hx(&tamper_ct),
            "tamper_signature": hx(&tamper_sig),
            "decrypt_tamper_ciphertext": {"ok": false, "error": engine_error(&d1.unwrap_err())},
            "decrypt_tamper_signature": {"ok": false, "error": engine_error(&d2.unwrap_err())},
            "bob_state_unchanged_after_failures": true,
            "then_valid_plaintext": hx(b"tamper target"),
        }));
        checks.push(check(
            "sender.tamper",
            "sender.json",
            "sender.tamper",
            "ciphertext or signature tampering fails signature verification with the fixture error and leaves the recipient state unchanged; the valid message still decrypts",
        ));
    }

    // Future gap beyond the peer limit.
    {
        let mut pair = SenderPair::new(9600);
        pair.setup();
        let mut first: Option<Vec<u8>> = None;
        let mut last: Option<Vec<u8>> = None;
        for i in 0..2002 {
            let ct = pair.encrypt(b"group gap").expect("encrypt");
            if i == 0 {
                first = Some(ct.clone());
            }
            last = Some(ct);
        }
        let first = first.unwrap();
        let last = last.unwrap();
        let d = pair.decrypt(&last);
        assert!(matches!(d, Err(EngineError::FutureMessage)));
        let d0 = pair.decrypt(&first);
        assert_eq!(d0.as_ref().ok().map(|v| v.as_slice()), Some(&b"group gap"[..]));
        cases.push(json!({
            "id": "sender.future_gap",
            "advance": {"count": 2001, "plaintext": hx(b"group gap"), "note": "sender encrypts 2001 further copies of the same plaintext after first_ciphertext to reach last_ciphertext at iteration 2001"},
            "first_ciphertext": hx(&first),
            "last_ciphertext": hx(&last),
            "decrypt_last": {"ok": false, "error": engine_error(&d.unwrap_err())},
            "decrypt_first_plain": hx(b"group gap"),
        }));
        checks.push(check(
            "sender.future_gap",
            "sender.json",
            "sender.future_gap",
            "replay: sender iteration gap of 2001 (> PEER_FUTURE_LIMIT 2000) is FutureMessage; the first message still decrypts afterwards",
        ));
    }

    // Creating a distribution on a receiving-only record installs a fresh sending state.
    {
        let mut pair = SenderPair::new(9700);
        let dist = pair.create_dist().expect("create");
        pair.alice.reservation.waive();
        pair.process_dist(&dist).expect("process");
        let mut bob_random = SeqRandom::new(12321);
        let bob_dist = Engine::new(&CRYPTO, &mut bob_random)
            .create_sender_distribution(&mut pair.bob)
            .expect("bob create");
        let decoded = SenderKeyDistribution::decode(&bob_dist).expect("decode bob dist");
        cases.push(json!({
            "id": "sender.create_on_receiving_record",
            "alice_distribution": hx(&dist),
            "bob_distribution": hx(&bob_dist),
            "bob_decoded": {
                "id": decoded.id,
                "iteration": decoded.iteration,
                "chain_key": hex(&decoded.chain_key),
                "signing_key": hex(&decoded.signing_key),
            },
            "bob_record": record_json(&pair.bob),
        }));
        checks.push(check(
            "sender.create_on_receiving_record",
            "sender.json",
            "sender.create_on_receiving_record",
            "create_sender_distribution on a record whose first state cannot sign installs a fresh sending state at the front and returns its distribution",
        ));
    }

    json!({"cases": cases})
}
