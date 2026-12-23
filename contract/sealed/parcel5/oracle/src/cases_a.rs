use crate::craft::*;
use crate::proj::*;
use crate::Reg;
use serde_json::{json, Value};
use std::sync::Arc;
use wacore_libsignal::engine::codec;
use wacore_libsignal::engine::state::*;
use wacore_libsignal::engine::{CryptoProvider, Error};

pub fn kp(pub_byte: u8, priv_byte: u8) -> KeyPair {
    KeyPair { public: fill(pub_byte), private: fill(priv_byte) }
}

pub fn base_chain() -> Chain {
    Chain {
        ratchet: fill(4),
        private: None,
        index: 0,
        key: fill(5),
        exhausted: false,
        skipped: Vec::new().into_iter().collect(),
        message_key_limit: None,
    }
}

pub fn base_state() -> SessionState {
    SessionState {
        metadata: Arc::new(SessionMetadata {
            version: 3,
            local_identity: fill(1),
            remote_identity: fill(2),
            root: fill(3),
            previous_counter: 0,
            local_registration: 0,
            remote_registration: 0,
            needs_refresh: false,
            alice_base_key: None,
            alice_base_key_tagged: true,
            pending_key_exchange: None,
        }),
        sender: None,
        receivers: Vec::new(),
        pending_pre_key: None,
    }
}

pub fn seed_key(index: u32, seed_byte: u8) -> MessageKey {
    MessageKey::Seed { index, seed: fill(seed_byte) }
}

pub fn derived_key(index: u32, cipher: u8, mac: u8, iv: u8) -> MessageKey {
    MessageKey::Derived {
        index,
        material: Box::new(DerivedMessageKey { cipher: fill(cipher), mac: fill(mac), iv: fill(iv) }),
    }
}

pub fn minimal_state_wire() -> Vec<u8> {
    let mut out = Vec::new();
    uint(&mut out, 1, 3);
    bytes_field(&mut out, 2, &tagged(&fill32(1)));
    bytes_field(&mut out, 3, &tagged(&fill32(2)));
    bytes_field(&mut out, 4, &fill::<32>(3));
    out
}

pub fn wrap_chain_state(chain_wire: &[u8], sender: bool) -> Vec<u8> {
    let mut out = minimal_state_wire();
    bytes_field(&mut out, if sender { 6 } else { 7 }, chain_wire);
    out
}

pub fn chain_wire_designer(
    ratchet: &[u8; 32],
    private_field: Option<&[u8]>,
    position: Option<(u32, Option<Vec<u8>>)>,
    skips: &[Vec<u8>],
    limit: Option<u32>,
) -> Vec<u8> {
    let mut out = Vec::new();
    bytes_field(&mut out, 1, &tagged(ratchet));
    if let Some(p) = private_field {
        bytes_field(&mut out, 2, p);
    }
    if let Some((index, key)) = position {
        let mut pos = Vec::new();
        uint(&mut pos, 1, index as u64);
        if let Some(key) = key {
            bytes_field(&mut pos, 2, &key);
        }
        bytes_field(&mut out, 3, &pos);
    }
    for skip in skips {
        bytes_field(&mut out, 4, skip);
    }
    if let Some(limit) = limit {
        uint(&mut out, 100, limit as u64);
    }
    out
}

pub fn expect_error<T>(result: &wacore_libsignal::engine::Result<T>) -> Value {
    err_json(result.as_ref().err().expect("must be error"))
}

pub fn build(ctx: &Ctx, reg: &mut Reg) -> Vec<(String, Value)> {
    let mut files = Vec::new();
    files.push(("constants.json".into(), constants_file(ctx, reg)));
    files.push(("errors.json".into(), errors_file(reg)));
    files.push(("keys.json".into(), keys_file(reg)));
    files.push(("message_keys.json".into(), message_keys_file(ctx, reg)));
    files.push(("chains.json".into(), chains_file(ctx, reg)));
    files
}

fn constants_file(_ctx: &Ctx, reg: &mut Reg) -> Value {
    reg.add("constants.table", "constants.json", "constants.table", "candidate constants equal the sealed table");
    json!({"values": {
        "MAX_STORAGE_SIZE": 134217728,
        "MAX_STORED_FIELDS": 131072,
        "MAX_SKIPPED": 2000,
        "MAX_RECEIVER_CHAINS": 5,
        "MAX_ARCHIVED_SESSIONS": 40,
        "MAX_SENDER_STATES": 5,
        "PEER_FUTURE_LIMIT": 2000,
        "SELF_FUTURE_LIMIT": 25000,
    }})
}

fn errors_file(reg: &mut Reg) -> Value {
    let variants = [
        ("error.encoding", Error::Encoding("stored protobuf size limit")),
        ("error.crypto", Error::Crypto),
        ("error.counter_exhausted", Error::CounterExhausted),
        ("error.missing_key", Error::MissingKey),
    ];
    let mut cases = Vec::new();
    for (id, err) in &variants {
        reg.add("errors.taxonomy", "errors.json", id, "candidate StorageError code and message match the oracle strings");
        cases.push(json!({"id": id, "expect": err_json(err)}));
    }
    json!({"cases": cases})
}

fn keys_file(reg: &mut Reg) -> Value {
    let mut cases: Vec<Value> = Vec::new();
    let mut add = |case: Value, kind: &str| {
        reg.add(kind, "keys.json", case["id"].as_str().unwrap(), "key record codec matches oracle bytes or typed error");
        cases.push(case);
    };

    // PreKey encode and decode.
    let pre = PreKeyRecord { id: 7, key_pair: kp(11, 12) };
    add(json!({"id": "prekey.encode", "record": "prekey", "action": "encode",
        "value": {"id": 7, "key_pair": keypair_json(&pre.key_pair)},
        "expect": bytes_json(&codec::encode_pre_key(&pre))}), "keys.prekey_encode");
    let pre_bytes = codec::encode_pre_key(&pre);
    add(json!({"id": "prekey.decode", "record": "prekey", "action": "decode",
        "input": bytes_json(&pre_bytes),
        "expect": {"id": 7, "key_pair": keypair_json(&pre.key_pair)}}), "keys.prekey_decode");
    // Tagged public form parses on decode.
    let mut tagged_wire = Vec::new();
    uint(&mut tagged_wire, 1, 9);
    bytes_field(&mut tagged_wire, 2, &tagged(&fill32(21)));
    bytes_field(&mut tagged_wire, 3, &fill::<32>(22));
    add(json!({"id": "prekey.decode_tagged_public", "record": "prekey", "action": "decode",
        "input": bytes_json(&tagged_wire),
        "expect": {"id": 9, "key_pair": keypair_json(&kp(21, 22))}}), "keys.prekey_decode");
    // Missing private.
    let mut missing = Vec::new();
    uint(&mut missing, 1, 9);
    bytes_field(&mut missing, 2, &fill::<32>(21));
    let err = codec::decode_pre_key(&missing).err().expect("must be error");
    add(json!({"id": "prekey.decode_missing_private", "record": "prekey", "action": "decode",
        "input": bytes_json(&missing), "expect": {"error": err_json(&err)}}), "keys.prekey_decode_error");
    // Short public.
    let mut short = Vec::new();
    uint(&mut short, 1, 9);
    bytes_field(&mut short, 2, &fill::<31>(21));
    bytes_field(&mut short, 3, &fill::<32>(22));
    let err = codec::decode_pre_key(&short).err().expect("must be error");
    add(json!({"id": "prekey.decode_short_public", "record": "prekey", "action": "decode",
        "input": bytes_json(&short), "expect": {"error": err_json(&err)}}), "keys.prekey_decode_error");

    // Signed prekey.
    let signed = SignedPreKeyRecord {
        id: 3,
        key_pair: kp(31, 32),
        signature: fill(33),
        timestamp: 1700000000,
    };
    add(json!({"id": "signed.encode", "record": "signed_prekey", "action": "encode",
        "value": {"id": 3, "key_pair": keypair_json(&signed.key_pair),
            "signature": bytes_json(&signed.signature), "timestamp": 1700000000},
        "expect": bytes_json(&codec::encode_signed_pre_key(&signed))}), "keys.signed_encode");
    let zero_ts = SignedPreKeyRecord { timestamp: 0, ..SignedPreKeyRecord { id: 4, key_pair: kp(34, 35), signature: fill(36), timestamp: 0 } };
    add(json!({"id": "signed.encode_zero_timestamp", "record": "signed_prekey", "action": "encode",
        "value": {"id": 4, "key_pair": keypair_json(&zero_ts.key_pair),
            "signature": bytes_json(&zero_ts.signature), "timestamp": 0},
        "expect": bytes_json(&codec::encode_signed_pre_key(&zero_ts))}), "keys.signed_encode");
    let signed_bytes = codec::encode_signed_pre_key(&signed);
    add(json!({"id": "signed.decode", "record": "signed_prekey", "action": "decode",
        "input": bytes_json(&signed_bytes),
        "expect": {"id": 3, "key_pair": keypair_json(&signed.key_pair),
            "signature": bytes_json(&signed.signature), "timestamp": 1700000000}}), "keys.signed_decode");
    // Absent timestamp decodes to 0.
    let mut no_ts = Vec::new();
    uint(&mut no_ts, 1, 5);
    bytes_field(&mut no_ts, 2, &fill::<32>(41));
    bytes_field(&mut no_ts, 3, &fill::<32>(42));
    bytes_field(&mut no_ts, 4, &fill::<64>(43));
    add(json!({"id": "signed.decode_no_timestamp", "record": "signed_prekey", "action": "decode",
        "input": bytes_json(&no_ts),
        "expect": {"id": 5, "key_pair": keypair_json(&kp(41, 42)),
            "signature": bytes_json(&fill::<64>(43)), "timestamp": 0}}), "keys.signed_decode");
    // Varint timestamp fails.
    let mut var_ts = no_ts.clone();
    uint(&mut var_ts, 5, 123);
    let err = codec::decode_signed_pre_key(&var_ts).err().expect("must be error");
    add(json!({"id": "signed.decode_varint_timestamp", "record": "signed_prekey", "action": "decode",
        "input": bytes_json(&var_ts), "expect": {"error": err_json(&err)}}), "keys.signed_decode_error");
    // Short signature.
    let mut short_sig = Vec::new();
    uint(&mut short_sig, 1, 5);
    bytes_field(&mut short_sig, 2, &fill::<32>(41));
    bytes_field(&mut short_sig, 3, &fill::<32>(42));
    bytes_field(&mut short_sig, 4, &fill::<63>(43));
    fixed64_field(&mut short_sig, 5, 9);
    let err = codec::decode_signed_pre_key(&short_sig).err().expect("must be error");
    add(json!({"id": "signed.decode_short_signature", "record": "signed_prekey", "action": "decode",
        "input": bytes_json(&short_sig), "expect": {"error": err_json(&err)}}), "keys.signed_decode_error");

    // Identity pair.
    let identity = kp(51, 52);
    add(json!({"id": "identity.encode", "record": "identity", "action": "encode",
        "value": {"key_pair": keypair_json(&identity)},
        "expect": bytes_json(&codec::encode_identity_key_pair(&identity))}), "keys.identity_encode");
    let id_bytes = codec::encode_identity_key_pair(&identity);
    add(json!({"id": "identity.decode", "record": "identity", "action": "decode",
        "input": bytes_json(&id_bytes),
        "expect": {"key_pair": keypair_json(&identity)}}), "keys.identity_decode");
    let mut raw_id = Vec::new();
    bytes_field(&mut raw_id, 1, &fill::<32>(53));
    bytes_field(&mut raw_id, 2, &fill::<32>(54));
    add(json!({"id": "identity.decode_raw_public", "record": "identity", "action": "decode",
        "input": bytes_json(&raw_id),
        "expect": {"key_pair": keypair_json(&kp(53, 54))}}), "keys.identity_decode");
    let mut bad_id = Vec::new();
    bytes_field(&mut bad_id, 1, &fill::<33>(55));
    bytes_field(&mut bad_id, 2, &fill::<32>(54));
    let err = codec::decode_identity_key_pair(&bad_id).err().expect("must be error");
    add(json!({"id": "identity.decode_33_wrong_prefix", "record": "identity", "action": "decode",
        "input": bytes_json(&bad_id), "expect": {"error": err_json(&err)}}), "keys.identity_decode_error");

    json!({"cases": cases})
}

fn message_keys_file(ctx: &Ctx, reg: &mut Reg) -> Value {
    let mut cases: Vec<Value> = Vec::new();
    let mut add = |case: Value, kind: &str| {
        reg.add(kind, "message_keys.json", case["id"].as_str().unwrap(), "message key decode, expand, retained seed and equality match the oracle");
        cases.push(case);
    };

    let decode_case = |id: &str, wire: &[u8], kind: &str, cases: &mut Vec<Value>| {
        match message_key_from_known_result(ctx, wire) {
            Ok((_, proj)) => {
                let value = strip_extras(&proj);
                cases.push(json!({"id": id, "action": "decode", "input": bytes_json(wire), "expect": proj, "value": value}));
            }
            Err(err) => {
                cases.push(json!({"id": id, "action": "decode", "input": bytes_json(wire), "expect": {"error": err}}));
            }
        }
        let _ = kind;
    };

    // Seed form.
    decode_case("mk.seed", &canonical_seed_key(9, &fill32(23)), "decode", &mut cases);
    // Derived form.
    decode_case("mk.derived", &canonical_message_key(5, &fill32(17), &fill32(18), &fill32(19), None), "decode", &mut cases);
    // Stored with a seed that expands to the material.
    let (cipher, mac, iv) = expanded_material(ctx, &fill32(17));
    decode_case("mk.stored_valid_seed", &canonical_message_key(5, &cipher, &mac, &iv, Some(&fill32(17))), "decode", &mut cases);
    // Stored with tampered material fields.
    for (id, which) in [("mk.stored_bad_cipher", 0), ("mk.stored_bad_mac", 1), ("mk.stored_bad_iv", 2)] {
        let (mut c, mut m, mut v) = (cipher, mac, iv);
        match which {
            0 => c[0] ^= 1,
            1 => m[0] ^= 1,
            _ => v[0] ^= 1,
        }
        decode_case(id, &canonical_message_key(5, &c, &m, &v, Some(&fill32(17))), "decode", &mut cases);
    }
    // Stored with tampered seed bytes.
    let mut bad_seed = fill32(17);
    bad_seed[0] ^= 1;
    decode_case("mk.stored_bad_seed", &canonical_message_key(5, &cipher, &mac, &iv, Some(&bad_seed)), "decode", &mut cases);
    // Stored with short seed falls back to Derived.
    decode_case("mk.stored_short_seed_is_derived", &canonical_message_key(5, &cipher, &mac, &iv, Some(&fill::<31>(17))), "decode", &mut cases);
    // Stored with varint seed field falls back to Derived.
    let mut var_seed_wire = Vec::new();
    uint(&mut var_seed_wire, 1, 5);
    bytes_field(&mut var_seed_wire, 2, &cipher);
    bytes_field(&mut var_seed_wire, 3, &mac);
    bytes_field(&mut var_seed_wire, 4, &iv);
    uint(&mut var_seed_wire, 100, 1);
    decode_case("mk.stored_varint_seed_is_derived", &var_seed_wire, "decode", &mut cases);
    // Wrong length material falls through to the seed rule and fails without a seed.
    let mut wrong_len = Vec::new();
    uint(&mut wrong_len, 1, 5);
    bytes_field(&mut wrong_len, 2, &fill::<31>(17));
    bytes_field(&mut wrong_len, 3, &mac);
    bytes_field(&mut wrong_len, 4, &iv);
    decode_case("mk.wrong_length_material_no_seed", &wrong_len, "decode", &mut cases);
    // Wrong length material with a seed decodes as Seed.
    let mut wrong_len_seed = wrong_len.clone();
    bytes_field(&mut wrong_len_seed, 100, &fill32(23));
    decode_case("mk.wrong_length_material_with_seed", &wrong_len_seed, "decode", &mut cases);
    // Missing seed.
    let mut missing_seed = Vec::new();
    uint(&mut missing_seed, 1, 9);
    decode_case("mk.missing_seed", &missing_seed, "decode", &mut cases);
    // Short seed.
    decode_case("mk.short_seed", &canonical_seed_key(9, &fill::<31>(23)), "decode", &mut cases);
    // Duplicate fields keep the last value, including a wire type change on field 100.
    let mut dup = Vec::new();
    bytes_field(&mut dup, 1, &fill32(1));
    uint(&mut dup, 100, 1);
    uint(&mut dup, 1, 9);
    bytes_field(&mut dup, 100, &fill32(23));
    decode_case("mk.duplicate_fields_last_wins", &dup, "decode", &mut cases);
    // Unknown fields are ignored.
    let mut unknown = canonical_seed_key(9, &fill32(23));
    uint(&mut unknown, 101, 0);
    bytes_field(&mut unknown, 999, b"ignored");
    decode_case("mk.unknown_fields_ignored", &unknown, "decode", &mut cases);
    // Index defaults to 0.
    let mut no_index = Vec::new();
    bytes_field(&mut no_index, 100, &fill32(23));
    decode_case("mk.index_default", &no_index, "decode", &mut cases);
    // Non-bytes material fails before the seed rule.
    let mut bad_type = Vec::new();
    uint(&mut bad_type, 1, 5);
    uint(&mut bad_type, 2, 7);
    bytes_field(&mut bad_type, 100, &fill32(23));
    decode_case("mk.material_wrong_wire_type", &bad_type, "decode", &mut cases);

    // Encode cases from constructed oracle keys, canonical bytes extracted
    // through a wrapper session encode.
    for (id, key) in [
        ("mk.encode_seed", seed_key(9, 23)),
        ("mk.encode_derived", derived_key(5, 17, 18, 19)),
    ] {
        let proj = message_key_full_json(ctx, &key, None);
        let wire = proj["canonical"].clone();
        cases.push(json!({"id": id, "action": "encode", "value": strip_extras(&proj),
            "expect": wire, "expanded": proj["expanded"].clone(), "retained_seed": proj["retained_seed"].clone()}));
        reg.add("message_keys.encode", "message_keys.json", id, "message key encode from a constructed value matches the oracle canonical bytes");
    }
    // Stored encode: value comes from the oracle decode of the valid stored wire.
    let valid_wire = canonical_message_key(5, &cipher, &mac, &iv, Some(&fill32(17)));
    let (_, proj) = message_key_from_known(ctx, &valid_wire);
    cases.push(json!({"id": "mk.encode_stored", "action": "encode", "value": strip_extras(&proj),
        "expect": proj["canonical"].clone(), "expanded": proj["expanded"].clone(),
        "retained_seed": proj["retained_seed"].clone()}));
    reg.add("message_keys.encode", "message_keys.json", "mk.encode_stored", "message key encode from a constructed value matches the oracle canonical bytes");

    // Equality cases. Oracle PartialEq is the expected result.
    let eq_cases: Vec<(&str, MessageKey, Option<Vec<u8>>)> = vec![];
    let _ = eq_cases;
    let seed_a = seed_key(5, 17);
    let derived_from_seed = {
        let (c, m, v) = expanded_material(ctx, &fill32(17));
        MessageKey::Derived { index: 5, material: Box::new(DerivedMessageKey { cipher: c, mac: m, iv: v }) }
    };
    let stored_valid_wire = canonical_message_key(5, &cipher, &mac, &iv, Some(&fill32(17)));
    let (stored_valid, stored_valid_proj) = message_key_from_known(ctx, &stored_valid_wire);
    let mut bad_cipher = cipher;
    bad_cipher[0] ^= 1;
    let stored_bad_wire = canonical_message_key(5, &bad_cipher, &mac, &iv, Some(&fill32(17)));
    let (stored_bad, stored_bad_proj) = message_key_from_known(ctx, &stored_bad_wire);
    let eq_defs: Vec<(&str, Value, Value, bool)> = vec![
        ("mk.eq_seed_derived_expanded",
            strip_extras(&message_key_full_json(ctx, &seed_a, None)),
            strip_extras(&message_key_full_json(ctx, &derived_from_seed, None)),
            seed_a == derived_from_seed),
        ("mk.eq_seed_stored_valid",
            strip_extras(&message_key_full_json(ctx, &seed_a, None)),
            strip_extras(&stored_valid_proj),
            seed_a == stored_valid),
        ("mk.eq_derived_stored_bad_seed_material",
            strip_extras(&message_key_full_json(ctx, &derived_key(5, 99, 98, 97), None)),
            strip_extras(&stored_bad_proj),
            derived_key(5, 99, 98, 97) == stored_bad),
        ("mk.eq_seed_different_index",
            strip_extras(&message_key_full_json(ctx, &seed_key(6, 17), None)),
            strip_extras(&message_key_full_json(ctx, &seed_a, None)),
            seed_key(6, 17) == seed_a),
    ];
    for (id, a, b, expect) in eq_defs {
        cases.push(json!({"id": id, "action": "eq", "a": a, "b": b, "expect": expect}));
        reg.add("message_keys.eq", "message_keys.json", id, "message_key_eq follows canonical material equality");
    }

    json!({"cases": cases})
}

pub fn strip_extras(proj: &Value) -> Value {
    let mut out = proj.clone();
    if let Some(obj) = out.as_object_mut() {
        obj.remove("canonical");
        obj.remove("expanded");
        obj.remove("retained_seed");
    }
    out
}

pub fn message_key_from_known_result(ctx: &Ctx, wire: &[u8]) -> Result<(MessageKey, Value), Value> {
    let state_wire = wrap_chain_state(
        &chain_wire_designer(&fill32(4), None, Some((0, Some(fill32(5).to_vec()))), &[wire.to_vec()], None),
        false,
    );
    match codec::decode_session_state(&state_wire) {
        Ok(state) => {
            let key = state.receivers[0].skipped[0].clone();
            let known = {
                let fields = parse_fields(wire).unwrap_or_default();
                let get = |n: u32| -> Vec<u8> {
                    fields.iter().rev().find_map(|(num, v)| {
                        if *num == n {
                            if let Val::Bytes(b) = v { Some(b.clone()) } else { None }
                        } else {
                            None
                        }
                    }).unwrap_or_default()
                };
                json!({
                    "cipher": bytes_json(&get(2)), "mac": bytes_json(&get(3)),
                    "iv": bytes_json(&get(4)), "seed": bytes_json(&get(100))
                })
            };
            Ok((key.clone(), message_key_full_json(ctx, &key, Some(known))))
        }
        Err(e) => Err(err_json(&e)),
    }
}

fn chains_file(ctx: &Ctx, reg: &mut Reg) -> Value {
    let mut cases: Vec<Value> = Vec::new();

    // Encode sender and receiver chains through a wrapper session encode.
    let encode_defs: Vec<(&str, bool, Chain)> = vec![
        ("chain.encode_sender", true, {
            let mut c = base_chain();
            c.private = Some(fill(6));
            c.index = 7;
            c.key = fill(8);
            c.skipped = vec![seed_key(3, 23), derived_key(4, 17, 18, 19)].into_iter().collect();
            c.message_key_limit = Some(10000);
            c
        }),
        ("chain.encode_receiver", false, {
            let mut c = base_chain();
            c.index = 2;
            c.key = fill(9);
            c
        }),
        ("chain.encode_exhausted", true, {
            let mut c = base_chain();
            c.exhausted = true;
            c.index = 11;
            c
        }),
    ];
    for (id, sender, chain) in &encode_defs {
        let mut state = base_state();
        if *sender {
            state.sender = Some(chain.clone());
        } else {
            state.receivers = vec![chain.clone()];
        }
        let encoded = codec::encode_session_state(&state);
        let wire = submessage(&encoded, if *sender { 6 } else { 7 });
        let proj = chain_json(ctx, chain, &[]);
        cases.push(json!({"id": id, "action": "encode", "role": if *sender { "sender" } else { "receiver" },
            "value": proj, "expect": bytes_json(&wire)}));
        reg.add("chains.encode", "chains.json", id, "chain encode matches oracle submessage bytes");
    }

    // Decode quirks.
    let mut add_decode = |id: &str, sender: bool, wire: Vec<u8>, cases: &mut Vec<Value>| {
        let state_wire = wrap_chain_state(&wire, sender);
        match codec::decode_session_state(&state_wire) {
            Ok(state) => {
                let chain = if sender { state.sender.expect("sender") } else { state.receivers[0].clone() };
                let known = chain_skip_known_from_wire(&wire);
                cases.push(json!({"id": id, "action": "decode", "role": if sender { "sender" } else { "receiver" },
                    "input": bytes_json(&wire), "expect": chain_json(ctx, &chain, &known)}));
            }
            Err(e) => {
                cases.push(json!({"id": id, "action": "decode", "role": if sender { "sender" } else { "receiver" },
                    "input": bytes_json(&wire), "expect": {"error": err_json(&e)}}));
            }
        }
        reg.add(if cases.last().unwrap()["expect"].get("error").is_some() { "chains.decode_error" } else { "chains.decode" },
            "chains.json", id, "chain decode matches oracle interpretation or typed error");
    };

    // Position submessage keeps the last values.
    let mut pos = Vec::new();
    bytes_field(&mut pos, 1, &fill32(1));
    uint(&mut pos, 2, 1);
    uint(&mut pos, 1, 13);
    bytes_field(&mut pos, 2, &fill32(9));
    let mut wire = Vec::new();
    bytes_field(&mut wire, 1, &tagged(&fill32(4)));
    bytes_field(&mut wire, 3, &pos);
    add_decode("chain.decode_position_last_values", false, wire, &mut cases);
    // Bad chain key length in position.
    let mut pos2 = Vec::new();
    uint(&mut pos2, 1, 3);
    bytes_field(&mut pos2, 2, &fill::<2>(9));
    let mut wire2 = Vec::new();
    bytes_field(&mut wire2, 1, &tagged(&fill32(4)));
    bytes_field(&mut wire2, 3, &pos2);
    add_decode("chain.decode_position_bad_key", false, wire2, &mut cases);
    // No position means exhausted with a zero key.
    let mut wire3 = Vec::new();
    bytes_field(&mut wire3, 1, &tagged(&fill32(4)));
    add_decode("chain.decode_no_position", false, wire3, &mut cases);
    // Index only position means exhausted.
    let mut pos4 = Vec::new();
    uint(&mut pos4, 1, 17);
    let mut wire4 = Vec::new();
    bytes_field(&mut wire4, 1, &tagged(&fill32(4)));
    bytes_field(&mut wire4, 3, &pos4);
    add_decode("chain.decode_index_only_position", true, wire4, &mut cases);
    // Earlier position messages are ignored in full.
    let mut wire5 = Vec::new();
    bytes_field(&mut wire5, 1, &tagged(&fill32(4)));
    bytes_field(&mut wire5, 3, &[0]);
    let mut pos5 = Vec::new();
    uint(&mut pos5, 1, 21);
    bytes_field(&mut pos5, 2, &fill32(8));
    bytes_field(&mut wire5, 3, &pos5);
    add_decode("chain.decode_last_position_only", false, wire5, &mut cases);
    // Sender private empty bytes become none.
    let wire6 = chain_wire_designer(&fill32(4), Some(&[]), Some((1, Some(fill32(5).to_vec()))), &[], None);
    add_decode("chain.decode_sender_private_empty", true, wire6, &mut cases);
    // Sender private short fails.
    let wire7 = chain_wire_designer(&fill32(4), Some(&fill::<31>(6)), Some((1, Some(fill32(5).to_vec()))), &[], None);
    add_decode("chain.decode_sender_private_short", true, wire7, &mut cases);
    // Receiver private is ignored even when short.
    let wire8 = chain_wire_designer(&fill32(4), Some(&fill::<31>(6)), Some((1, Some(fill32(5).to_vec()))), &[], None);
    add_decode("chain.decode_receiver_private_ignored", false, wire8, &mut cases);
    // Skipped keys and message key limit.
    let wire9 = chain_wire_designer(
        &fill32(4), None, Some((2, Some(fill32(5).to_vec()))),
        &[canonical_seed_key(0, &fill32(23)), canonical_seed_key(1, &fill32(24))], Some(10000),
    );
    add_decode("chain.decode_skipped_and_limit", false, wire9, &mut cases);

    // Step chain replica, cross checked against the untrusted burn below in
    // extractor comments. The burn observable lives in records.json.
    let step_chain = base_chain();
    let (seed, next) = ctx.crypto.chain_step(&step_chain.key).expect("chain step");
    let step_expect = message_key_full_json(
        ctx,
        &MessageKey::Seed { index: step_chain.index, seed },
        None,
    );
    let mut step_value_chain = step_chain.clone();
    step_value_chain.skipped = Vec::new().into_iter().collect();
    cases.push(json!({"id": "chain.step", "action": "step_chain",
        "value": chain_json(ctx, &step_value_chain, &[]),
        "expect": {"key": step_expect, "index": 1, "chain_key": bytes_json(&next)}}));
    reg.add("chains.step", "chains.json", "chain.step", "step_chain returns the seed form and advances key and index");
    // Exhausted step fails with MissingKey (oracle step rule).
    let mut exhausted = base_chain();
    exhausted.exhausted = true;
    cases.push(json!({"id": "chain.step_exhausted", "action": "step_chain",
        "value": chain_json(ctx, &exhausted, &[]),
        "expect": {"error": {"code": "MissingKey", "message": "required session or key is missing"}}}));
    reg.add("chains.step", "chains.json", "chain.step_exhausted", "step_chain on an exhausted chain fails with MissingKey");
    // Counter exhaustion.
    let mut at_max = base_chain();
    at_max.index = u32::MAX;
    cases.push(json!({"id": "chain.step_counter_exhausted", "action": "step_chain",
        "value": chain_json(ctx, &at_max, &[]),
        "expect": {"error": {"code": "CounterExhausted", "message": "counter exhausted"}}}));
    reg.add("chains.step", "chains.json", "chain.step_counter_exhausted", "step_chain at u32 max fails with CounterExhausted");

    json!({"cases": cases})
}
