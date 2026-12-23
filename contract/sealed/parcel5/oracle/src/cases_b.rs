use crate::cases_a::*;
use crate::craft::*;
use crate::proj::*;
use crate::Reg;
use serde_json::{json, Value};
use wacore_libsignal::engine::codec;
use wacore_libsignal::engine::state::*;
use wacore_libsignal::engine::{CryptoProvider, Error, RustCrypto};
use wacore_libsignal::store::sender_key_name::SenderKeyName;

pub fn build(ctx: &Ctx, reg: &mut Reg) -> Vec<(String, Value)> {
    let mut files = Vec::new();
    files.push(("sessions.json".into(), sessions_file(ctx, reg)));
    files.push(("records.json".into(), session_records_file(ctx, reg)));
    files.push(("sender_records.json".into(), sender_records_file(ctx, reg)));
    files.push(("archive.json".into(), archive_file(ctx, reg)));
    files.push(("sender_names.json".into(), sender_names_file(reg)));
    files.push(("storage.json".into(), storage_file(ctx, reg)));
    files.push(("clock.json".into(), clock_file(reg)));
    files
}

fn full_state() -> SessionState {
    let mut state = base_state();
    state.version = 3;
    let mut sender = base_chain();
    sender.private = Some(fill(6));
    sender.index = 4;
    sender.key = fill(8);
    sender.skipped = vec![seed_key(1, 23)].into_iter().collect();
    state.sender = Some(sender);
    let mut receiver = base_chain();
    receiver.ratchet = fill(44);
    receiver.index = 2;
    receiver.key = fill(45);
    state.receivers = vec![receiver];
    state.previous_counter = 9;
    state.remote_registration = 777;
    state.local_registration = 555;
    state.needs_refresh = true;
    state.alice_base_key = Some(fill(46));
    state.alice_base_key_tagged = true;
    state.pending_key_exchange = Some(vec![8, 42]);
    state.pending_pre_key = Some(std::sync::Arc::new(PendingPreKey {
        pre_key_id: Some(31),
        signed_pre_key_id: Some(-2),
        base_key: fill(47),
        kyber_pre_key_id: Some(77),
        kyber_ciphertext: Some(vec![9, 9, 9]),
    }));
    state
}

fn sessions_file(ctx: &Ctx, reg: &mut Reg) -> Value {
    let mut cases: Vec<Value> = Vec::new();
    let mut add_encode = |reg: &mut Reg, id: &str, state: &SessionState, cases: &mut Vec<Value>| {
        cases.push(json!({"id": id, "action": "encode", "value": session_state_json(ctx, state),
            "expect": bytes_json(&codec::encode_session_state(state))}));
        reg.add("sessions.encode", "sessions.json", id, "session state encode matches oracle bytes");
    };
    let mut add_decode = |reg: &mut Reg, id: &str, wire: Vec<u8>, cases: &mut Vec<Value>| {
        match codec::decode_session_state(&wire) {
            Ok(state) => {
                // No Stored skipped keys appear in the session cases. Those
                // forms are pinned in message_keys.json and chains.json.
                let proj = session_state_json(ctx, &state);
                cases.push(json!({"id": id, "action": "decode", "input": bytes_json(&wire),
                    "expect": proj, "canonical": bytes_json(&codec::encode_session_state(&state))}));
                reg.add("sessions.decode", "sessions.json", id, "session state decode matches oracle fields and canonical re-encode");
            }
            Err(e) => {
                cases.push(json!({"id": id, "action": "decode", "input": bytes_json(&wire),
                    "expect": {"error": err_json(&e)}}));
                reg.add("sessions.decode_error", "sessions.json", id, "session state decode fails with the oracle typed error");
            }
        }
    };

    add_encode(reg, "session.encode_full", &full_state(), &mut cases);
    add_encode(reg, "session.encode_minimal", &base_state(), &mut cases);
    let mut raw_alice = base_state();
    raw_alice.alice_base_key = Some(fill(46));
    raw_alice.alice_base_key_tagged = false;
    add_encode(reg, "session.encode_alice_raw", &raw_alice, &mut cases);
    let mut no_sender = full_state();
    no_sender.sender = None;
    no_sender.pending_key_exchange = None;
    add_encode(reg, "session.encode_no_sender_no_exchange", &no_sender, &mut cases);

    add_decode(reg, "session.decode_minimal", minimal_state_wire(), &mut cases);
    // Full crafted wire: duplicates last wins, unknown dropped, noncanonical varint.
    {
        let mut wire = Vec::new();
        wire.extend_from_slice(&[0x88, 0x00, 0x02]); // field 1 varint, noncanonical tag, value 2 replaced below
        wire.clear();
        wire.push(0x88);
        wire.push(0x00);
        wire.push(0x04); // version 4 in a noncanonical tag
        bytes_field(&mut wire, 2, &tagged(&fill32(1)));
        bytes_field(&mut wire, 3, &tagged(&fill32(2)));
        bytes_field(&mut wire, 4, &fill::<32>(3));
        uint(&mut wire, 5, 12);
        uint(&mut wire, 10, 777);
        uint(&mut wire, 11, 555);
        uint(&mut wire, 12, 7);
        bytes_field(&mut wire, 99, b"dropped");
        uint(&mut wire, 1, 3); // duplicate version, last wins
        add_decode(reg, "session.decode_crafted_duplicates_unknown", wire, &mut cases);
    }
    // Alice raw form gives tagged false.
    {
        let mut wire = minimal_state_wire();
        bytes_field(&mut wire, 13, &fill::<32>(46));
        add_decode(reg, "session.decode_alice_raw_tagged_false", wire, &mut cases);
    }
    // Alice absent gives tagged true. Covered by decode_minimal projection.
    // Pending exchange valid opaque bytes are preserved.
    {
        let mut wire = minimal_state_wire();
        let mut exchange = Vec::new();
        uint(&mut exchange, 1, 42);
        bytes_field(&mut wire, 8, &exchange);
        add_decode(reg, "session.decode_pending_exchange_valid", wire, &mut cases);
    }
    // Pending exchange with invalid protobuf content fails.
    {
        let mut wire = minimal_state_wire();
        bytes_field(&mut wire, 8, &[0]);
        add_decode(reg, "session.decode_pending_exchange_invalid", wire, &mut cases);
    }
    // Pending prekey with negative signed id through a sign extended varint.
    {
        let mut wire = minimal_state_wire();
        let mut pending = Vec::new();
        uint(&mut pending, 1, 31);
        bytes_field(&mut pending, 2, &tagged(&fill32(47)));
        uint(&mut pending, 3, u64::MAX);
        uint(&mut pending, 4, 77);
        bytes_field(&mut pending, 5, &[9, 9, 9]);
        bytes_field(&mut wire, 9, &pending);
        add_decode(reg, "session.decode_pending_negative_signed_id", wire, &mut cases);
    }
    // Pending signed id with bytes wire fails.
    {
        let mut wire = minimal_state_wire();
        let mut pending = Vec::new();
        bytes_field(&mut pending, 2, &tagged(&fill32(47)));
        bytes_field(&mut pending, 3, &[1]);
        bytes_field(&mut wire, 9, &pending);
        add_decode(reg, "session.decode_pending_signed_id_wrong_wire", wire, &mut cases);
    }
    // Six historical receivers decode without a codec cap.
    {
        let mut wire = minimal_state_wire();
        for i in 0..6u8 {
            let mut chain = base_chain();
            chain.ratchet = fill(60 + i);
            chain.index = i as u32;
            let mut holder = base_state();
            holder.receivers = vec![chain];
            let encoded = codec::encode_session_state(&holder);
            bytes_field(&mut wire, 7, &submessage(&encoded, 7));
        }
        add_decode(reg, "session.decode_six_receivers", wire, &mut cases);
    }
    // Duplicate sender field keeps the last chain.
    {
        let mut wire = minimal_state_wire();
        let mut first = base_state();
        let mut c1 = base_chain();
        c1.index = 1;
        first.sender = Some(c1);
        let mut second = base_state();
        let mut c2 = base_chain();
        c2.index = 9;
        second.sender = Some(c2);
        bytes_field(&mut wire, 6, &submessage(&codec::encode_session_state(&first), 6));
        bytes_field(&mut wire, 6, &submessage(&codec::encode_session_state(&second), 6));
        add_decode(reg, "session.decode_duplicate_sender_last", wire, &mut cases);
    }

    // Error cases.
    let err_cases: Vec<(&str, Vec<u8>)> = vec![
        ("session.error_missing_local", {
            let mut wire = Vec::new();
            uint(&mut wire, 1, 3);
            bytes_field(&mut wire, 3, &tagged(&fill32(2)));
            bytes_field(&mut wire, 4, &fill::<32>(3));
            wire
        }),
        ("session.error_local_wrong_wire", {
            let mut wire = Vec::new();
            uint(&mut wire, 1, 3);
            uint(&mut wire, 2, 5);
            bytes_field(&mut wire, 3, &tagged(&fill32(2)));
            bytes_field(&mut wire, 4, &fill::<32>(3));
            wire
        }),
        ("session.error_root_short", {
            let mut wire = Vec::new();
            uint(&mut wire, 1, 3);
            bytes_field(&mut wire, 2, &tagged(&fill32(1)));
            bytes_field(&mut wire, 3, &tagged(&fill32(2)));
            bytes_field(&mut wire, 4, &fill::<31>(3));
            wire
        }),
        ("session.error_version_u32_overflow", {
            let mut wire = Vec::new();
            uint(&mut wire, 1, 4294967296);
            bytes_field(&mut wire, 2, &tagged(&fill32(1)));
            bytes_field(&mut wire, 3, &tagged(&fill32(2)));
            bytes_field(&mut wire, 4, &fill::<32>(3));
            wire
        }),
        ("session.error_field_zero", vec![0x00, 0x03]),
        ("session.error_wire_type_3", vec![0x0b, 0x00]),
        ("session.error_truncated_field", {
            let mut wire = Vec::new();
            varint(&mut wire, (2u64 << 3) | 2);
            varint(&mut wire, 33);
            wire.extend_from_slice(&tagged(&fill32(1)));
            wire
        }),
        ("session.error_varint_overflow", {
            let mut wire = vec![0x08];
            wire.extend_from_slice(&[0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0x02]);
            wire
        }),
        ("session.error_truncated_varint", vec![0x08, 0x80]),
    ];
    for (id, wire) in err_cases {
        add_decode(reg, id, wire, &mut cases);
    }
    // Field budget: 131073 tiny unknown fields.
    {
        let mut wire = Vec::new();
        for _ in 0..131073 {
            wire.extend_from_slice(&[0x78, 0x00]);
        }
        add_decode(reg, "session.error_field_budget", wire, &mut cases);
    }

    json!({"cases": cases})
}

pub fn engine_record(current: Option<&SessionState>, archives: &[Vec<u8>]) -> SessionRecord {
    let mut wire = Vec::new();
    if let Some(s) = current {
        bytes_field(&mut wire, 1, &codec::encode_session_state(s));
    }
    for a in archives {
        bytes_field(&mut wire, 2, a);
    }
    codec::decode_session_record(&RustCrypto, &wire).expect("designer record decodes")
}

pub fn trusted_replica(input: &[u8], live: Option<&[u8; 16]>) -> bool {
    let fields = match parse_fields(input) {
        Ok(f) => f,
        Err(_) => return false,
    };
    let mut incarnation: Option<[u8; 16]> = None;
    let mut token_count = 0u64;
    for (n, v) in &fields {
        if *n == 101 {
            token_count += 1;
            if let Val::Bytes(b) = v {
                incarnation = if b.len() == 16 {
                    let mut a = [0u8; 16];
                    a.copy_from_slice(b);
                    Some(a)
                } else {
                    None
                };
            }
        }
    }
    if token_count != 1 {
        incarnation = None;
    }
    match live {
        Some(expected) => incarnation.as_ref() == Some(expected),
        None => false,
    }
}

fn record_wire(current: Option<&SessionState>, archives: &[Vec<u8>], tail: &[u8]) -> Vec<u8> {
    let mut wire = Vec::new();
    if let Some(s) = current {
        bytes_field(&mut wire, 1, &codec::encode_session_state(s));
    }
    for a in archives {
        bytes_field(&mut wire, 2, a);
    }
    wire.extend_from_slice(tail);
    wire
}

fn session_records_file(ctx: &Ctx, reg: &mut Reg) -> Value {
    let mut cases: Vec<Value> = Vec::new();
    let token: [u8; 16] = fill(71);
    let sender_state = |index: u32, key_byte: u8, exhausted: bool| {
        let mut state = base_state();
        let mut chain = base_chain();
        chain.private = Some(fill(6));
        chain.index = index;
        chain.key = fill(key_byte);
        chain.exhausted = exhausted;
        state.sender = Some(chain);
        state
    };

    // Encode cases.
    let encode_defs: Vec<(&str, SessionRecord, Option<[u8; 16]>)> = {
        let archive_state = base_state();
        let archive_wire = codec::encode_session_state(&archive_state);
        let mut noncanonical_archive = vec![0x88, 0x00, 0x03];
        noncanonical_archive.extend_from_slice(&archive_wire[2..]);
        let rec1 = engine_record(Some(&full_state()), &[noncanonical_archive.clone(), archive_wire.clone()]);
        let mut rec2 = engine_record(None, &[archive_wire.clone()]);
        rec2.reservation.ceiling = Some(5);
        rec2.reservation.incarnation = Some(token);
        let mut rec3 = engine_record(Some(&sender_state(2, 8, false)), &[]);
        rec3.reservation.ceiling = Some(5);
        rec3.reservation.incarnation = Some(fill(72));
        let mut rec4 = engine_record(Some(&sender_state(2, 8, false)), &[]);
        rec4.reservation.ceiling = Some(0);
        rec4.reservation.incarnation = Some(token);
        vec![
            ("record.encode_verbatim_archives", rec1, None),
            ("record.encode_archive_only", rec2, None),
            ("record.encode_incarnation_override", rec3, Some(token)),
            ("record.encode_ceiling_zero_omitted", rec4, None),
        ]
    };
    for (id, record, live_arg) in &encode_defs {
        let expect = match live_arg {
            Some(t) => codec::encode_session_record_parts(record.current.as_ref(), &record.previous, &record.reservation, Some(t)),
            None => codec::encode_session_record(record),
        };
        cases.push(json!({"id": id, "action": "encode",
            "value": session_record_json(ctx, record, record.reservation.committed_or(ctx)),
            "incarnation": match live_arg { Some(t) => bytes_json(t), None => Value::Null },
            "expect": bytes_json(&expect)}));
        reg.add("records.encode", "records.json", id, "session record encode matches oracle bytes with archives verbatim");
    }
    // Empty record encode.
    cases.push(json!({"id": "record.encode_empty", "action": "encode",
        "value": {"current": Value::Null, "previous": [], "reservation": {"ceiling": Value::Null, "incarnation": Value::Null, "committed": false, "waived": false}},
        "incarnation": Value::Null, "expect": bytes_json(&[])}));
    reg.add("records.encode", "records.json", "record.encode_empty", "session record encode matches oracle bytes with archives verbatim");

    // Decode helper.
    let mut add_decode = |id: &str, wire: Vec<u8>, live: Option<[u8; 16]>, cases: &mut Vec<Value>| {
        let result = match live {
            Some(t) => codec::decode_session_record_live(&RustCrypto, &wire, &t),
            None => codec::decode_session_record(&RustCrypto, &wire),
        };
        match result {
            Ok(record) => {
                cases.push(json!({"id": id, "action": "decode", "input": bytes_json(&wire),
                    "live": match live { Some(t) => bytes_json(&t), None => Value::Null },
                    "expect": session_record_json(ctx, &record, trusted_replica(&wire, live.as_ref())),
                    "canonical": bytes_json(&codec::encode_session_record(&record))}));
                reg.add("records.decode", "records.json", id, "session record decode, burn and verbatim archives match the oracle");
            }
            Err(e) => {
                cases.push(json!({"id": id, "action": "decode", "input": bytes_json(&wire),
                    "live": match live { Some(t) => bytes_json(&t), None => Value::Null },
                    "expect": {"error": err_json(&e)}}));
                reg.add("records.decode_error", "records.json", id, "session record decode fails with the oracle typed error");
            }
        }
    };

    // Valid record with a noncanonical archive kept byte for byte.
    {
        let archive_wire = codec::encode_session_state(&base_state());
        let mut noncanonical = vec![0x88, 0x00, 0x03];
        noncanonical.extend_from_slice(&archive_wire[2..]);
        let wire = record_wire(Some(&full_state()), &[noncanonical, archive_wire], &[]);
        add_decode("record.decode_verbatim_archive", wire, None, &mut cases);
    }
    add_decode("record.decode_empty_input", Vec::new(), None, &mut cases);
    {
        let wire = record_wire(None, &[codec::encode_session_state(&base_state())], &[]);
        add_decode("record.decode_archive_only", wire, None, &mut cases);
    }
    // 40 archives retained, bad 41st ignored.
    {
        let mut wire = Vec::new();
        for reg_id in 0..40u64 {
            let mut s = base_state();
            s.remote_registration = reg_id as u32;
            bytes_field(&mut wire, 2, &codec::encode_session_state(&s));
        }
        bytes_field(&mut wire, 2, &[0]);
        add_decode("record.decode_40_archives_bad_41st_ignored", wire, None, &mut cases);
    }
    {
        let wire = record_wire(None, &[vec![0]], &[]);
        add_decode("record.decode_retained_bad_archive", wire, None, &mut cases);
    }
    // Burn cases.
    let burn_tail = |ceiling: u32, token_field: Option<&[u8]>| {
        let mut tail = Vec::new();
        uint(&mut tail, 100, ceiling as u64);
        if let Some(t) = token_field {
            bytes_field(&mut tail, 101, t);
        }
        tail
    };
    {
        let wire = record_wire(Some(&sender_state(2, 8, false)), &[], &burn_tail(5, None));
        add_decode("record.burn_untrusted_gap3", wire, None, &mut cases);
    }
    {
        let wire = record_wire(Some(&sender_state(2, 8, false)), &[], &burn_tail(5, Some(&token)));
        add_decode("record.live_token_no_burn", wire, Some(token), &mut cases);
    }
    {
        let wire = record_wire(Some(&sender_state(2, 8, false)), &[], &burn_tail(5, Some(&token)));
        add_decode("record.wrong_live_token_burns", wire, Some(fill(73)), &mut cases);
    }
    {
        let mut tail = burn_tail(2, Some(&token));
        bytes_field(&mut tail, 101, &token);
        let wire = record_wire(Some(&sender_state(2, 8, false)), &[], &tail);
        add_decode("record.two_tokens_untrusted", wire, Some(token), &mut cases);
    }
    {
        let wire = record_wire(Some(&sender_state(2, 8, false)), &[], &burn_tail(2, Some(&fill32(15))));
        add_decode("record.short_token_no_ceiling_progress", wire, None, &mut cases);
    }
    {
        let mut tail = Vec::new();
        uint(&mut tail, 100, 5);
        uint(&mut tail, 101, 9);
        let wire = record_wire(Some(&sender_state(2, 8, false)), &[], &tail);
        add_decode("record.varint_token_untrusted", wire, Some(token), &mut cases);
    }
    {
        let mut tail = Vec::new();
        uint(&mut tail, 100, 5);
        uint(&mut tail, 100, 6);
        let wire = record_wire(Some(&sender_state(2, 8, false)), &[], &tail);
        add_decode("record.duplicate_ceiling", wire, None, &mut cases);
    }
    {
        let wire = record_wire(Some(&sender_state(0, 8, false)), &[], &burn_tail(2001, None));
        add_decode("record.burn_gap_too_large", wire, None, &mut cases);
    }
    {
        let wire = record_wire(Some(&sender_state(0, 8, true)), &[], &burn_tail(5, None));
        add_decode("record.burn_exhausted_missing_key", wire, None, &mut cases);
    }
    {
        let wire = record_wire(Some(&sender_state(0, 8, true)), &[], &burn_tail(5, Some(&token)));
        add_decode("record.live_exhausted_no_burn", wire, Some(token), &mut cases);
    }
    {
        let wire = record_wire(Some(&sender_state(5, 8, false)), &[], &burn_tail(5, Some(&token)));
        add_decode("record.ceiling_at_index_clears_incarnation", wire, None, &mut cases);
    }
    {
        let wire = record_wire(None, &[], &burn_tail(5, Some(&token)));
        add_decode("record.no_sender_incarnation_kept", wire, Some(fill(74)), &mut cases);
    }
    {
        let mut tail = Vec::new();
        bytes_field(&mut tail, 100, &[1]);
        let wire = record_wire(Some(&sender_state(2, 8, false)), &[], &tail);
        add_decode("record.ceiling_wrong_wire", wire, None, &mut cases);
    }

    json!({"cases": cases})
}

trait CommittedOr {
    fn committed_or(&self, ctx: &Ctx) -> bool;
}
impl CommittedOr for Reservation {
    fn committed_or(&self, _ctx: &Ctx) -> bool {
        false
    }
}

fn sender_state_wire(id: u32, iteration: u32, chain_key_byte: u8, signing_byte: u8) -> Vec<u8> {
    let mut out = Vec::new();
    uint(&mut out, 1, id as u64);
    let mut pos = Vec::new();
    uint(&mut pos, 1, iteration as u64);
    bytes_field(&mut pos, 2, &fill32(chain_key_byte));
    bytes_field(&mut out, 2, &pos);
    let mut signing = Vec::new();
    bytes_field(&mut signing, 1, &tagged(&fill32(signing_byte)));
    bytes_field(&mut signing, 2, &fill32(90));
    bytes_field(&mut out, 3, &signing);
    out
}

fn sender_state_designer(id: u32, iteration: u32) -> SenderKeyState {
    SenderKeyState {
        id,
        iteration,
        chain_key: fill(80 + id as u8),
        signing_public: fill(90 + id as u8),
        signing_private: Some(fill(91)),
        skipped: vec![SenderMessageKey { iteration: iteration + 5, seed: fill(95) }].into_iter().collect(),
    }
}

fn sender_records_file(ctx: &Ctx, reg: &mut Reg) -> Value {
    let mut cases: Vec<Value> = Vec::new();
    let token: [u8; 16] = fill(71);

    // Encode.
    let mut rec = SenderKeyRecord {
        states: vec![sender_state_designer(1, 2), sender_state_designer(2, 3)],
        reservation: Reservation::default(),
        legacy_receiver_recovery_disabled: true,
    };
    rec.reservation.ceiling = Some(9);
    rec.reservation.incarnation = Some(token);
    cases.push(json!({"id": "sender.encode_two_states_legacy", "action": "encode",
        "value": sender_record_json(&rec, false), "incarnation": Value::Null,
        "expect": bytes_json(&codec::encode_sender_key_record(&rec))}));
    reg.add("sender_records.encode", "sender_records.json", "sender.encode_two_states_legacy", "sender record encode matches oracle bytes");
    let mut rec2 = SenderKeyRecord { states: vec![sender_state_designer(7, 0)], reservation: Reservation::default(), legacy_receiver_recovery_disabled: false };
    rec2.states[0].signing_private = None;
    rec2.states[0].skipped = Vec::new().into_iter().collect();
    cases.push(json!({"id": "sender.encode_no_private", "action": "encode",
        "value": sender_record_json(&rec2, false), "incarnation": bytes_json(&token),
        "expect": bytes_json(&codec::encode_sender_key_record_for_store(&rec2, &token))}));
    reg.add("sender_records.encode", "sender_records.json", "sender.encode_no_private", "sender record encode matches oracle bytes");

    // Decode helper.
    let mut add_decode = |id: &str, wire: Vec<u8>, live: Option<[u8; 16]>, cases: &mut Vec<Value>| {
        let result = match live {
            Some(t) => codec::decode_sender_key_record_live(&RustCrypto, &wire, &t),
            None => codec::decode_sender_key_record(&RustCrypto, &wire),
        };
        match result {
            Ok(record) => {
                cases.push(json!({"id": id, "action": "decode", "input": bytes_json(&wire),
                    "live": match live { Some(t) => bytes_json(&t), None => Value::Null },
                    "expect": sender_record_json(&record, trusted_replica(&wire, live.as_ref())),
                    "canonical": bytes_json(&codec::encode_sender_key_record(&record))}));
                reg.add("sender_records.decode", "sender_records.json", id, "sender record decode and burn match the oracle");
            }
            Err(e) => {
                cases.push(json!({"id": id, "action": "decode", "input": bytes_json(&wire),
                    "live": match live { Some(t) => bytes_json(&t), None => Value::Null },
                    "expect": {"error": err_json(&e)}}));
                reg.add("sender_records.decode_error", "sender_records.json", id, "sender record decode fails with the oracle typed error");
            }
        }
    };

    {
        let mut wire = Vec::new();
        bytes_field(&mut wire, 1, &sender_state_wire(1, 2, 81, 91));
        bytes_field(&mut wire, 1, &sender_state_wire(2, 3, 82, 92));
        add_decode("sender.decode_two_states", wire, None, &mut cases);
    }
    {
        let mut wire = Vec::new();
        for id in 0..5u32 {
            bytes_field(&mut wire, 1, &sender_state_wire(id, id, 80, 90));
        }
        bytes_field(&mut wire, 1, &[0]);
        add_decode("sender.decode_five_states_bad_sixth_ignored", wire, None, &mut cases);
    }
    {
        let wire = {
            let mut w = Vec::new();
            bytes_field(&mut w, 1, &[0]);
            w
        };
        add_decode("sender.decode_retained_bad_state", wire, None, &mut cases);
    }
    // Signing private short becomes none.
    {
        let mut state_wire = Vec::new();
        uint(&mut state_wire, 1, 4);
        let mut pos = Vec::new();
        uint(&mut pos, 1, 1);
        bytes_field(&mut pos, 2, &fill32(83));
        bytes_field(&mut state_wire, 2, &pos);
        let mut signing = Vec::new();
        bytes_field(&mut signing, 1, &tagged(&fill32(84)));
        bytes_field(&mut signing, 2, &fill::<31>(85));
        bytes_field(&mut state_wire, 3, &signing);
        let mut wire = Vec::new();
        bytes_field(&mut wire, 1, &state_wire);
        add_decode("sender.decode_signing_private_short_none", wire, None, &mut cases);
    }
    // Signing private varint becomes none.
    {
        let mut state_wire = Vec::new();
        uint(&mut state_wire, 1, 4);
        let mut pos = Vec::new();
        uint(&mut pos, 1, 1);
        bytes_field(&mut pos, 2, &fill32(83));
        bytes_field(&mut state_wire, 2, &pos);
        let mut signing = Vec::new();
        bytes_field(&mut signing, 1, &tagged(&fill32(84)));
        uint(&mut signing, 2, 7);
        bytes_field(&mut state_wire, 3, &signing);
        let mut wire = Vec::new();
        bytes_field(&mut wire, 1, &state_wire);
        add_decode("sender.decode_signing_private_varint_none", wire, None, &mut cases);
    }
    // Skipped sender keys.
    {
        let mut state_wire = sender_state_wire(8, 10, 86, 93);
        let mut skip = Vec::new();
        uint(&mut skip, 1, 12);
        bytes_field(&mut skip, 2, &fill32(96));
        bytes_field(&mut state_wire, 4, &skip);
        let mut wire = Vec::new();
        bytes_field(&mut wire, 1, &state_wire);
        add_decode("sender.decode_skipped_key", wire, None, &mut cases);
    }
    {
        let mut wire = Vec::new();
        bytes_field(&mut wire, 1, &sender_state_wire(1, 2, 81, 91));
        uint(&mut wire, 102, 0);
        add_decode("sender.decode_legacy_zero", wire, None, &mut cases);
    }
    {
        let mut wire = Vec::new();
        bytes_field(&mut wire, 1, &sender_state_wire(1, 2, 81, 91));
        uint(&mut wire, 102, 2);
        add_decode("sender.decode_legacy_invalid", wire, None, &mut cases);
    }
    {
        let mut wire = Vec::new();
        bytes_field(&mut wire, 1, &sender_state_wire(1, 2, 81, 91));
        uint(&mut wire, 102, 1);
        uint(&mut wire, 102, 1);
        add_decode("sender.decode_legacy_duplicate", wire, None, &mut cases);
    }
    // Burn first state only.
    {
        let mut wire = Vec::new();
        bytes_field(&mut wire, 1, &sender_state_wire(1, 2, 81, 91));
        bytes_field(&mut wire, 1, &sender_state_wire(2, 3, 82, 92));
        uint(&mut wire, 100, 5);
        add_decode("sender.burn_first_state_only", wire, None, &mut cases);
    }
    {
        let mut wire = Vec::new();
        bytes_field(&mut wire, 1, &sender_state_wire(1, 0, 81, 91));
        uint(&mut wire, 100, 2001);
        add_decode("sender.burn_gap_too_large", wire, None, &mut cases);
    }
    {
        let mut wire = Vec::new();
        bytes_field(&mut wire, 1, &sender_state_wire(1, 2, 81, 91));
        uint(&mut wire, 100, 5);
        bytes_field(&mut wire, 101, &token);
        add_decode("sender.live_token_no_burn", wire, Some(token), &mut cases);
    }
    {
        let mut wire = Vec::new();
        bytes_field(&mut wire, 1, &sender_state_wire(1, 2, 81, 91));
        uint(&mut wire, 100, 5);
        uint(&mut wire, 100, 6);
        add_decode("sender.duplicate_ceiling", wire, None, &mut cases);
    }
    let _ = ctx;
    json!({"cases": cases})
}

fn archive_file(ctx: &Ctx, reg: &mut Reg) -> Value {
    let mut cases: Vec<Value> = Vec::new();
    let token: [u8; 16] = fill(71);

    let expect_of = |record: &SessionRecord| {
        json!({
            "canonical": bytes_json(&codec::encode_session_record(record)),
            "previous": record.previous.iter().map(|a| bytes_json(a.encoded())).collect::<Vec<_>>(),
            "reservation": {
                "ceiling": match record.reservation.ceiling { Some(v) => json!(v), None => Value::Null },
                "incarnation": opt_bytes_json(&record.reservation.incarnation.as_ref().map(|p| p.to_vec())),
                "committed": false,
                "waived": record.reservation.is_waived(),
            },
            "current_tagged": match &record.current { Some(s) => json!(s.alice_base_key_tagged), None => Value::Null },
        })
    };

    // Install over a current state with a reservation set.
    {
        let old = full_state();
        let archive_wire = codec::encode_session_state(&base_state());
        let mut record = engine_record(Some(&old), &[archive_wire.clone()]);
        record.reservation.ceiling = Some(9);
        record.reservation.incarnation = Some(token);
        let new_state = {
            let mut s = base_state();
            s.version = 4;
            s
        };
        let mut oracle_record = record.clone();
        oracle_record.install(new_state.clone());
        cases.push(json!({"id": "archive.install_over_current", "action": "install",
            "record": session_record_json(ctx, &record, false), "state": session_state_json(ctx, &new_state),
            "expect": expect_of(&oracle_record)}));
        reg.add("archive.install", "archive.json", "archive.install_over_current", "install archives the old current at the front and resets the reservation chain");
    }
    // Install with no current state.
    {
        let archive_wire = codec::encode_session_state(&base_state());
        let record = engine_record(None, &[archive_wire]);
        let new_state = base_state();
        let mut oracle_record = record.clone();
        oracle_record.install(new_state.clone());
        cases.push(json!({"id": "archive.install_no_current", "action": "install",
            "record": session_record_json(ctx, &record, false), "state": session_state_json(ctx, &new_state),
            "expect": expect_of(&oracle_record)}));
        reg.add("archive.install", "archive.json", "archive.install_no_current", "install with no current state keeps the archive list");
    }
    // Install at the 40 archive cap drops the oldest.
    {
        let old = base_state();
        let archives: Vec<Vec<u8>> = (0..40u32).map(|i| {
            let mut s = base_state();
            s.remote_registration = i;
            codec::encode_session_state(&s)
        }).collect();
        let record = engine_record(Some(&old), &archives);
        let new_state = full_state();
        let mut oracle_record = record.clone();
        oracle_record.install(new_state.clone());
        cases.push(json!({"id": "archive.install_at_cap", "action": "install",
            "record": session_record_json(ctx, &record, false), "state": session_state_json(ctx, &new_state),
            "expect": expect_of(&oracle_record)}));
        reg.add("archive.install", "archive.json", "archive.install_at_cap", "install at 40 archives drops the oldest entry");
    }
    // Push latest replica cases, cross checked by the install cases above.
    {
        let previous: Vec<Vec<u8>> = (0..3u8).map(|i| vec![i + 1]).collect();
        let mut expect = previous.clone();
        expect.insert(0, vec![99]);
        cases.push(json!({"id": "archive.push_latest_short", "action": "push_latest",
            "previous": previous.iter().map(|b| bytes_json(b)).collect::<Vec<_>>(),
            "bytes": bytes_json(&[99u8]), "expect": expect.iter().map(|b| bytes_json(b)).collect::<Vec<_>>()}));
        reg.add("archive.push_latest", "archive.json", "archive.push_latest_short", "push_latest inserts at the front");
        let previous40: Vec<Vec<u8>> = (0..40u8).map(|i| vec![i]).collect();
        let mut expect40 = previous40[..39].to_vec();
        expect40.insert(0, vec![200]);
        cases.push(json!({"id": "archive.push_latest_full", "action": "push_latest",
            "previous": previous40.iter().map(|b| bytes_json(b)).collect::<Vec<_>>(),
            "bytes": bytes_json(&[200u8]), "expect": expect40.iter().map(|b| bytes_json(b)).collect::<Vec<_>>()}));
        reg.add("archive.push_latest", "archive.json", "archive.push_latest_full", "push_latest at 40 entries truncates to 39 then inserts");
    }

    // Materialize.
    let materialize_defs: Vec<(&str, SessionState, Option<u32>)> = {
        let mut gap3 = base_state();
        let mut c = base_chain();
        c.private = Some(fill(6));
        c.index = 2;
        c.key = fill(8);
        gap3.sender = Some(c);
        let mut exhausted = gap3.clone();
        exhausted.sender.as_mut().unwrap().exhausted = true;
        let mut no_sender = base_state();
        vec![
            ("archive.materialize_gap3", gap3, Some(5)),
            ("archive.materialize_exhausted_noop", exhausted, Some(5)),
            ("archive.materialize_no_ceiling", sender_with(2), None),
            ("archive.materialize_no_sender", no_sender.clone(), Some(5)),
        ]
    };
    for (id, current, ceiling) in &materialize_defs {
        let mut record = engine_record(Some(current), &[]);
        record.reservation.ceiling = *ceiling;
        let mut oracle_record = record.clone();
        match oracle_record.materialize_reservation(&RustCrypto) {
            Ok(()) => {
                cases.push(json!({"id": id, "action": "materialize",
                    "record": session_record_json(ctx, &record, false), "expect": expect_of(&oracle_record)}));
                reg.add("archive.materialize", "archive.json", id, "materialize burns the sender chain to the ceiling with next key steps only");
            }
            Err(e) => {
                cases.push(json!({"id": id, "action": "materialize",
                    "record": session_record_json(ctx, &record, false), "expect": {"error": err_json(&e)}}));
                reg.add("archive.materialize", "archive.json", id, "materialize burns the sender chain to the ceiling with next key steps only");
            }
        }
    }
    {
        let mut record = engine_record(Some(&sender_with(0)), &[]);
        record.reservation.ceiling = Some(2001);
        let err = record.materialize_reservation(&RustCrypto).err().expect("must be error");
        cases.push(json!({"id": "archive.materialize_gap_too_large", "action": "materialize",
            "record": session_record_json(ctx, &engine_record(Some(&sender_with(0)), &[]), false),
            "expect": {"error": err_json(&err)}}));
        // Fix the input record in the fixture to carry the ceiling.
        let mut with_ceiling = engine_record(Some(&sender_with(0)), &[]);
        with_ceiling.reservation.ceiling = Some(2001);
        cases.last_mut().unwrap()["record"] = session_record_json(ctx, &with_ceiling, false);
        reg.add("archive.materialize", "archive.json", "archive.materialize_gap_too_large", "materialize over a 2000 gap fails with the burn limit error");
    }

    // Promote replica: materialize, remove, install.
    let mut promote_case = |id: &str, record: &SessionRecord, index: usize, candidate: &SessionState, cases: &mut Vec<Value>| {
        let mut oracle_record = record.clone();
        let outcome = oracle_record.materialize_reservation(&RustCrypto).and_then(|()| {
            if index >= oracle_record.previous.len() {
                Err(Error::Encoding("archive index out of range"))
            } else {
                oracle_record.previous.remove(index);
                oracle_record.install(candidate.clone());
                Ok(())
            }
        });
        match outcome {
            Ok(()) => cases.push(json!({"id": id, "action": "promote",
                "record": session_record_json(ctx, record, false), "index": index,
                "candidate": session_state_json(ctx, candidate), "expect": expect_of(&oracle_record)})),
            Err(e) => cases.push(json!({"id": id, "action": "promote",
                "record": session_record_json(ctx, record, false), "index": index,
                "candidate": session_state_json(ctx, candidate), "expect": {"error": err_json(&e)}})),
        }
        reg.add("archive.promote", "archive.json", id, "promote materializes, removes the archive and installs the candidate");
    };
    {
        let mut current = base_state();
        let mut chain = base_chain();
        chain.private = Some(fill(6));
        chain.index = 2;
        chain.key = fill(8);
        current.sender = Some(chain);
        let mut archive_b = base_state();
        archive_b.remote_registration = 41;
        let mut archive_c = base_state();
        archive_c.remote_registration = 42;
        let mut record = engine_record(
            Some(&current),
            &[codec::encode_session_state(&archive_b), codec::encode_session_state(&archive_c)],
        );
        record.reservation.ceiling = Some(5);
        let candidate = full_state();
        promote_case("archive.promote_middle", &record, 0, &candidate, &mut cases);
    }
    {
        let mut archive_b = base_state();
        archive_b.remote_registration = 41;
        let record = engine_record(None, &[codec::encode_session_state(&archive_b)]);
        promote_case("archive.promote_no_current", &record, 0, &full_state(), &mut cases);
    }
    {
        let record = engine_record(Some(&sender_with(0)), &[codec::encode_session_state(&base_state())]);
        let mut with_ceiling = record.clone();
        with_ceiling.reservation.ceiling = Some(2001);
        promote_case("archive.promote_burn_error_first", &with_ceiling, 9, &full_state(), &mut cases);
    }
    {
        let record = engine_record(Some(&sender_with(0)), &[codec::encode_session_state(&base_state())]);
        promote_case("archive.promote_index_out_of_range", &record, 5, &full_state(), &mut cases);
    }

    // Matching and selection. Replica loops use oracle session decode on the
    // archive bytes. matching_session is cross checked with the protocol
    // has_session_state result in the extractor.
    let alice_state = |version: u32, alice_byte: u8, remote_byte: u8, registration: u32| {
        let mut s = base_state();
        s.version = version;
        s.alice_base_key = Some(fill(alice_byte));
        s.alice_base_key_tagged = true;
        s.remote_identity = fill(remote_byte);
        s.remote_registration = registration;
        s
    };
    let match_record = |current: Option<&SessionState>, archives: &[Vec<u8>]| engine_record(current, archives);

    let matching_defs: Vec<(&str, SessionRecord, u32, u8, Value)> = vec![];
    let _ = matching_defs;
    // Current hit.
    {
        let current = alice_state(3, 46, 2, 1);
        let record = match_record(Some(&current), &[codec::encode_session_state(&alice_state(3, 47, 2, 2))]);
        let expect = replica_matching(&record, 3, &fill32(46));
        assert_eq!(expect, json!({"match": "current"}));
        cases.push(json!({"id": "archive.matching_current", "action": "matching_session",
            "record": session_record_json(ctx, &record, false), "version": 3, "base_key": bytes_json(&fill32(46)),
            "expect": expect}));
        reg.add("archive.matching_session", "archive.json", "archive.matching_current", "matching_session returns the current state first");
        cross_check_has_session(&record, 3, &fill32(46), true);
    }
    // Archive hit at index 1.
    {
        let record = match_record(
            Some(&alice_state(3, 48, 2, 1)),
            &[codec::encode_session_state(&alice_state(3, 47, 2, 2)), codec::encode_session_state(&alice_state(4, 46, 2, 3))],
        );
        let expect = replica_matching(&record, 4, &fill32(46));
        assert_eq!(expect, json!({"match": {"archived": 1}}));
        cases.push(json!({"id": "archive.matching_archived_index1", "action": "matching_session",
            "record": session_record_json(ctx, &record, false), "version": 4, "base_key": bytes_json(&fill32(46)),
            "expect": expect}));
        reg.add("archive.matching_session", "archive.json", "archive.matching_archived_index1", "matching_session returns the first matching archive index");
        cross_check_has_session(&record, 4, &fill32(46), true);
    }
    // No match.
    {
        let record = match_record(Some(&alice_state(3, 48, 2, 1)), &[codec::encode_session_state(&alice_state(3, 47, 2, 2))]);
        let expect = replica_matching(&record, 3, &fill32(46));
        assert_eq!(expect, Value::Null);
        cases.push(json!({"id": "archive.matching_none", "action": "matching_session",
            "record": session_record_json(ctx, &record, false), "version": 3, "base_key": bytes_json(&fill32(46)),
            "expect": expect}));
        reg.add("archive.matching_session", "archive.json", "archive.matching_none", "matching_session returns none when no state matches");
        cross_check_has_session(&record, 3, &fill32(46), false);
    }
    // Decode error before a match. The Blood record carries the bad bytes;
    // the oracle error comes from decoding those bytes as a session state.
    {
        let err = codec::decode_session_state(&[0]).err().expect("must be error");
        let record_json = json!({
            "current": session_state_json(ctx, &alice_state(3, 48, 2, 1)),
            "previous": [bytes_json(&[0u8]), bytes_json(&codec::encode_session_state(&alice_state(3, 46, 2, 2)))],
            "reservation": {"ceiling": Value::Null, "incarnation": Value::Null, "committed": false, "waived": false},
        });
        cases.push(json!({"id": "archive.matching_decode_error_aborts", "action": "matching_session",
            "record": record_json, "version": 3, "base_key": bytes_json(&fill32(46)),
            "expect": {"error": err_json(&err)}}));
        reg.add("archive.matching_session", "archive.json", "archive.matching_decode_error_aborts", "matching_session fails on an archive decode error before any match");
    }
    // Prekey existing: current hit short circuits a bad archive.
    {
        let record_json = json!({
            "current": session_state_json(ctx, &alice_state(3, 46, 9, 1)),
            "previous": [bytes_json(&[0u8])],
            "reservation": {"ceiling": Value::Null, "incarnation": Value::Null, "committed": false, "waived": false},
        });
        cases.push(json!({"id": "archive.prekey_current_short_circuit", "action": "prekey_existing",
            "record": record_json, "version": 3, "base_key": bytes_json(&fill32(46)), "remote_identity": bytes_json(&fill32(9)),
            "expect": json!({"match": "current"})}));
        reg.add("archive.prekey_existing", "archive.json", "archive.prekey_current_short_circuit", "prekey_existing returns the current match without decoding archives");
    }
    // Prekey existing: archive hit after a remote mismatch.
    {
        let record = match_record(
            Some(&alice_state(3, 48, 2, 1)),
            &[codec::encode_session_state(&alice_state(3, 46, 8, 2)), codec::encode_session_state(&alice_state(3, 46, 9, 3))],
        );
        cases.push(json!({"id": "archive.prekey_archived_remote_match", "action": "prekey_existing",
            "record": session_record_json(ctx, &record, false), "version": 3, "base_key": bytes_json(&fill32(46)),
            "remote_identity": bytes_json(&fill32(9)), "expect": json!({"match": {"archived": 1}})}));
        reg.add("archive.prekey_existing", "archive.json", "archive.prekey_archived_remote_match", "prekey_existing needs version, base key and remote identity");
    }
    // Archive candidates with a selection, and with no selection.
    {
        let record = match_record(
            Some(&alice_state(3, 48, 2, 1)),
            &[
                codec::encode_session_state(&alice_state(3, 46, 2, 2)),
                codec::encode_session_state(&alice_state(4, 46, 2, 3)),
                codec::encode_session_state(&alice_state(3, 46, 2, 4)),
            ],
        );
        cases.push(json!({"id": "archive.candidates_with_selection", "action": "archive_candidates",
            "record": session_record_json(ctx, &record, false),
            "selection": {"version": 3, "base_key": bytes_json(&fill32(46))},
            "expect": [0, 2]}));
        reg.add("archive.archive_candidates", "archive.json", "archive.candidates_with_selection", "archive_candidates returns matching archive indexes in order");
        cases.push(json!({"id": "archive.candidates_no_selection", "action": "archive_candidates",
            "record": session_record_json(ctx, &record, false), "selection": Value::Null,
            "expect": [0, 1, 2]}));
        reg.add("archive.archive_candidates", "archive.json", "archive.candidates_no_selection", "archive_candidates with no selection returns every archive index");
    }
    // Matches selection basics.
    for (id, selection, expect) in [
        ("archive.selection_none_always_true", Value::Null, true),
        ("archive.selection_match", json!({"version": 3, "base_key": bytes_json(&fill32(46))}), true),
        ("archive.selection_version_mismatch", json!({"version": 4, "base_key": bytes_json(&fill32(46))}), false),
    ] {
        let state = alice_state(3, 46, 2, 1);
        cases.push(json!({"id": id, "action": "matches_selection",
            "state": session_state_json(ctx, &state), "selection": selection, "expect": expect}));
        reg.add("archive.matches_selection", "archive.json", id, "matches_selection follows the version and base key rule");
    }
    {
        let mut state = base_state();
        state.alice_base_key = None;
        cases.push(json!({"id": "archive.selection_absent_base_false", "action": "matches_selection",
            "state": session_state_json(ctx, &state),
            "selection": {"version": 3, "base_key": bytes_json(&fill32(46))}, "expect": false}));
        reg.add("archive.matches_selection", "archive.json", "archive.selection_absent_base_false", "matches_selection follows the version and base key rule");
    }

    json!({"cases": cases})
}

fn sender_with(index: u32) -> SessionState {
    let mut state = base_state();
    let mut chain = base_chain();
    chain.private = Some(fill(6));
    chain.index = index;
    chain.key = fill(8);
    state.sender = Some(chain);
    state
}

fn replica_matching(record: &SessionRecord, version: u32, base: &[u8; 32]) -> Value {
    if let Some(s) = &record.current {
        if s.version == version && s.alice_base_key.as_ref() == Some(base) {
            return json!({"match": "current"});
        }
    }
    for (i, archive) in record.previous.iter().enumerate() {
        let state = archive.decode().expect("valid archive");
        if state.version == version && state.alice_base_key.as_ref() == Some(base) {
            return json!({"match": {"archived": i}});
        }
    }
    Value::Null
}

fn cross_check_has_session(record: &SessionRecord, version: u32, base: &[u8; 32], expect: bool) {
    use wacore_libsignal::protocol::{PublicKey, SessionRecord as ProtocolRecord};
    let bytes = codec::encode_session_record(record);
    let protocol_record = ProtocolRecord::deserialize(&bytes).expect("protocol record");
    let public = PublicKey::from_djb_public_key_bytes(base).expect("public key");
    let got = protocol_record.has_session_state(version, &public).expect("has session");
    assert_eq!(got, expect, "has_session_state cross check");
}

fn sender_names_file(reg: &mut Reg) -> Value {
    let mut cases: Vec<Value> = Vec::new();
    for (id, group, sender) in [
        ("names.from_parts_basic", "group", "sender"),
        ("names.from_parts_empty", "", ""),
        ("names.from_parts_colon_in_sender", "g", "s:x"),
    ] {
        let name = SenderKeyName::from_parts(group, sender);
        cases.push(json!({"id": id, "action": "from_parts", "group": group, "sender": sender,
            "expect": {"cache_key": name.cache_key(), "group": name.group_id(), "sender": name.sender_id()}}));
        reg.add("sender_names.from_parts", "sender_names.json", id, "sender_key_name joins the group and sender with a colon");
    }
    for (id, key, group_len) in [
        ("names.split_valid", "group:sender", 5u64),
        ("names.split_wrong_byte", "group:sender", 4),
        ("names.split_past_end", "group:sender", 12),
        ("names.split_empty_group", ":s", 0),
        ("names.split_empty_sender", "g:", 1),
        ("names.split_no_colon", "nosep", 2),
        ("names.split_unicode_boundary", "é:x", 2),
        ("names.split_unicode_mid_char", "é:x", 1),
    ] {
        let got = SenderKeyName::try_from_buf(key.to_string(), group_len as usize);
        let expect = match &got {
            Some(name) => json!({"group": name.group_id(), "sender": name.sender_id()}),
            None => Value::Null,
        };
        cases.push(json!({"id": id, "action": "split_at", "key": key, "group_len": group_len, "expect": expect}));
        reg.add("sender_names.split_at", "sender_names.json", id, "sender_key_split_at validates the boundary and colon");
    }
    json!({"cases": cases})
}

fn storage_file(ctx: &Ctx, reg: &mut Reg) -> Value {
    let mut cases: Vec<Value> = Vec::new();
    let mut add = |case: Value, id: &str| {
        reg.add("storage.effect", "storage.json", id, "storage effect load and store helpers round trip through the memory layer");
        cases.push(case);
    };

    add(json!({"id": "storage.session_absent", "action": "session_absent", "address": "5511@s.whatsapp.net"}), "storage.session_absent");

    {
        let record = engine_record(Some(&full_state()), &[]);
        let stored = codec::encode_session_record(&record);
        add(json!({"id": "storage.session_store_load", "action": "session_store_load", "address": "5511@s.whatsapp.net",
            "record": session_record_json(ctx, &record, false), "stored": bytes_json(&stored), "expect_canonical": bytes_json(&stored)}),
            "storage.session_store_load");
    }
    {
        let token: [u8; 16] = fill(71);
        let mut record = engine_record(Some(&sender_with(2)), &[]);
        record.reservation.ceiling = Some(5);
        record.reservation.incarnation = Some(token);
        let stored_live = codec::encode_session_record_parts(record.current.as_ref(), &record.previous, &record.reservation, Some(&token));
        let plain = codec::decode_session_record(&RustCrypto, &stored_live).expect("plain decode");
        let live = codec::decode_session_record_live(&RustCrypto, &stored_live, &token).expect("live decode");
        add(json!({"id": "storage.session_live_vs_plain", "action": "session_live_vs_plain", "address": "5512@s.whatsapp.net",
            "record": session_record_json(ctx, &record, false), "token": bytes_json(&token),
            "stored_live": bytes_json(&stored_live),
            "plain_expect": session_record_json(ctx, &plain, false),
            "plain_canonical": bytes_json(&codec::encode_session_record(&plain)),
            "live_canonical": bytes_json(&codec::encode_session_record(&live))}),
            "storage.session_live_vs_plain");
    }
    {
        let rec = SenderKeyRecord {
            states: vec![sender_state_designer(1, 2)],
            reservation: Reservation::default(),
            legacy_receiver_recovery_disabled: false,
        };
        let stored = codec::encode_sender_key_record(&rec);
        add(json!({"id": "storage.sender_store_load", "action": "sender_store_load", "address": "5511@s.whatsapp.net",
            "record": sender_record_json(&rec, false), "stored": bytes_json(&stored), "expect_canonical": bytes_json(&stored)}),
            "storage.sender_store_load");
    }
    {
        let pre = PreKeyRecord { id: 42, key_pair: kp(11, 12) };
        add(json!({"id": "storage.prekey_load", "action": "prekey_load",
            "record": {"id": 42, "key_pair": keypair_json(&pre.key_pair)},
            "stored": bytes_json(&codec::encode_pre_key(&pre))}), "storage.prekey_load");
        add(json!({"id": "storage.prekey_absent", "action": "prekey_absent", "record_id": 999}), "storage.prekey_absent");
    }
    {
        let signed = SignedPreKeyRecord { id: 43, key_pair: kp(31, 32), signature: fill(33), timestamp: 123 };
        add(json!({"id": "storage.signed_load", "action": "signed_load",
            "record": {"id": 43, "key_pair": keypair_json(&signed.key_pair), "signature": bytes_json(&signed.signature), "timestamp": 123},
            "stored": bytes_json(&codec::encode_signed_pre_key(&signed))}), "storage.signed_load");
        add(json!({"id": "storage.signed_absent", "action": "signed_absent", "record_id": 999}), "storage.signed_absent");
    }
    {
        let pair = kp(51, 52);
        add(json!({"id": "storage.identity_load", "action": "identity_load",
            "record": {"key_pair": keypair_json(&pair)},
            "stored": bytes_json(&codec::encode_identity_key_pair(&pair))}), "storage.identity_load");
    }
    {
        let record = engine_record(Some(&base_state()), &[]);
        let stored = codec::encode_session_record(&record);
        add(json!({"id": "storage.delete_session", "action": "delete_session", "address": "5513@s.whatsapp.net",
            "record": session_record_json(ctx, &record, false), "stored": bytes_json(&stored)}), "storage.delete_session");
    }
    {
        let srecord = engine_record(Some(&base_state()), &[]);
        let grecord = SenderKeyRecord {
            states: vec![sender_state_designer(3, 1)],
            reservation: Reservation::default(),
            legacy_receiver_recovery_disabled: false,
        };
        add(json!({"id": "storage.kind_isolation", "action": "kind_isolation", "address": "5514@s.whatsapp.net",
            "session_record": session_record_json(ctx, &srecord, false),
            "session_canonical": bytes_json(&codec::encode_session_record(&srecord)),
            "sender_record": sender_record_json(&grecord, false),
            "sender_canonical": bytes_json(&codec::encode_sender_key_record(&grecord))}), "storage.kind_isolation");
    }
    json!({"cases": cases})
}

fn clock_file(reg: &mut Reg) -> Value {
    let mut cases: Vec<Value> = Vec::new();
    for (id, wall_ns, expect) in [
        ("clock.negative_small", -5i64, 0u64),
        ("clock.negative_seconds", -2000000000i64, 0),
        ("clock.zero", 0i64, 0),
        ("clock.sub_second", 999999999i64, 0),
        ("clock.one_and_half", 1500000000i64, 1),
        ("clock.epoch_example", 1700000000123456789i64, 1700000000),
    ] {
        cases.push(json!({"id": id, "wall_ns": wall_ns, "expect_seconds": expect}));
        reg.add("clock.timestamp_seconds", "clock.json", id, "signed_pre_key_timestamp_seconds clamps negatives and drops sub-second nanoseconds");
    }
    json!({"cases": cases})
}
