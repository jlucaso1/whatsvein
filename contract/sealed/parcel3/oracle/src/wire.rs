use crate::common::*;
use serde_json::{json, Value};
use wacore_libsignal::engine::wire::{
    decode_public, tagged_key, PreKeySignalMessage, SenderKeyDistribution, SenderKeyMessage,
    SignalMessage,
};

fn varint(out: &mut Vec<u8>, mut value: u64) {
    while value >= 128 {
        out.push((value as u8 & 127) | 128);
        value >>= 7;
    }
    out.push(value as u8);
}

fn field_uint(out: &mut Vec<u8>, number: u32, value: u64) {
    varint(out, (number as u64) << 3);
    varint(out, value);
}

fn field_bytes(out: &mut Vec<u8>, number: u32, bytes: &[u8]) {
    varint(out, ((number as u64) << 3) | 2);
    varint(out, bytes.len() as u64);
    out.extend_from_slice(bytes);
}

fn signal_case(id: &str, msg: &SignalMessage, encode: Vec<u8>) -> Value {
    let decoded = SignalMessage::decode(&encode).expect("decode own encoding");
    assert_eq!(&decoded, msg);
    json!({
        "id": id,
        "encoded": hx(&encode),
        "decoded": {
            "ratchet": hex(&decoded.ratchet),
            "counter": decoded.counter,
            "previous_counter": decoded.previous_counter,
            "ciphertext": hx(&decoded.ciphertext),
            "mac": hex(&decoded.mac),
        },
    })
}

pub fn build(checks: &mut Vec<CheckRaw>) -> Value {
    let mut cases: Vec<Value> = Vec::new();

    // SignalMessage encodings.
    {
        let msg = SignalMessage {
            ratchet: arr32(0x11),
            counter: 5,
            previous_counter: 2,
            ciphertext: (0..48).map(|i| ((i * 31 + 7) % 256) as u8).collect(),
            mac: [0xAB; 8],
        };
        cases.push(signal_case("wire.signal_encode_v3", &msg, msg.encode()));
        checks.push(check(
            "wire.signal_message",
            "wire.json",
            "wire.signal_encode_v3",
            "SignalMessage encode (version byte 0x33, tagged ratchet field 1, counters 2/3, ciphertext field 4, 8-byte MAC trailer) byte-exact and decode round-trips",
        ));
        cases.push(signal_case("wire.signal_encode_v4", &msg, msg.encode_with_version(4)));
        checks.push(check(
            "wire.signal_message",
            "wire.json",
            "wire.signal_encode_v4",
            "SignalMessage encode_with_version(4) differs only in the version byte 0x44 and decodes to the same fields",
        ));
        let zero_counters = SignalMessage {
            ratchet: arr32(0x22),
            counter: 0,
            previous_counter: 0,
            ciphertext: vec![],
            mac: [0; 8],
        };
        cases.push(signal_case("wire.signal_zero_counters_empty_ct", &zero_counters, zero_counters.encode()));
        checks.push(check(
            "wire.signal_message",
            "wire.json",
            "wire.signal_zero_counters_empty_ct",
            "zero counters and empty ciphertext still encode every field explicitly",
        ));
    }

    // Hand-crafted decode: duplicate field last-wins, unknown ignored,
    // non-canonical varint accepted, absent previous_counter defaults to 0.
    {
        let mut body: Vec<u8> = vec![0x33];
        field_bytes(&mut body, 1, &tagged_key(&arr32(0x33)));
        field_uint(&mut body, 2, 1);
        // Non-canonical varint for counter value 9: 0x89 0x00.
        varint(&mut body, (2u64) << 3);
        body.extend_from_slice(&[0x89, 0x00]);
        field_uint(&mut body, 99, 12345);
        field_bytes(&mut body, 4, &[0xDE, 0xAD, 0xBE, 0xEF]);
        body.extend_from_slice(&[0x01; 8]);
        let decoded = SignalMessage::decode(&body).expect("decode crafted");
        assert_eq!(decoded.counter, 9);
        assert_eq!(decoded.previous_counter, 0);
        cases.push(json!({
            "id": "wire.signal_decode_crafted",
            "input": hx(&body),
            "decoded": {
                "ratchet": hex(&decoded.ratchet),
                "counter": decoded.counter,
                "previous_counter": decoded.previous_counter,
                "ciphertext": hx(&decoded.ciphertext),
                "mac": hex(&decoded.mac),
            },
        }));
        checks.push(check(
            "wire.signal_decode",
            "wire.json",
            "wire.signal_decode_crafted",
            "SignalMessage decode: duplicate counter last-wins, unknown field ignored, non-canonical varint accepted, absent previous_counter is 0",
        ));
    }

    // SignalMessage decode errors.
    {
        let mac = [0x5A; 8];
        let mut only_counter: Vec<u8> = vec![0x33];
        field_uint(&mut only_counter, 2, 3);
        only_counter.extend_from_slice(&mac);
        let mut only_ratchet: Vec<u8> = vec![0x33];
        field_bytes(&mut only_ratchet, 1, &tagged_key(&arr32(0x11)));
        only_ratchet.extend_from_slice(&mac);
        let mut ratchet_counter: Vec<u8> = vec![0x33];
        field_bytes(&mut ratchet_counter, 1, &tagged_key(&arr32(0x11)));
        field_uint(&mut ratchet_counter, 2, 3);
        ratchet_counter.extend_from_slice(&mac);
        let mut wrong_wire: Vec<u8> = vec![0x33];
        field_uint(&mut wrong_wire, 1, 7);
        field_uint(&mut wrong_wire, 2, 3);
        field_bytes(&mut wrong_wire, 4, &[1, 2, 3]);
        wrong_wire.extend_from_slice(&mac);
        let mut short_ratchet: Vec<u8> = vec![0x33];
        field_bytes(&mut short_ratchet, 1, &arr32(0x11)[..31]);
        field_uint(&mut short_ratchet, 2, 3);
        field_bytes(&mut short_ratchet, 4, &[1]);
        short_ratchet.extend_from_slice(&mac);
        let mut field_zero: Vec<u8> = vec![0x33, 0x00, 0x01];
        field_zero.extend_from_slice(&mac);
        let mut truncated: Vec<u8> = vec![0x33];
        field_bytes(&mut truncated, 1, &tagged_key(&arr32(0x11)));
        field_uint(&mut truncated, 2, 3);
        varint(&mut truncated, (4u64 << 3) | 2);
        varint(&mut truncated, 100);
        truncated.extend_from_slice(&[1, 2, 3]);
        truncated.extend_from_slice(&mac);
        let oversize = {
            let mut v = vec![0x33u8];
            v.resize(16 * 1024 * 1024 + 9, 0);
            v
        };
        let error_inputs: Vec<(&str, Vec<u8>)> = vec![
            ("wire_err.signal_empty", vec![]),
            ("wire_err.signal_version2", vec![0x23]),
            ("wire_err.signal_version_only", vec![0x33]),
            ("wire_err.signal_missing_ratchet", only_counter),
            ("wire_err.signal_missing_counter", only_ratchet),
            ("wire_err.signal_missing_ciphertext", ratchet_counter),
            ("wire_err.signal_ratchet_wrong_wire_type", wrong_wire),
            ("wire_err.signal_ratchet_len_31", short_ratchet),
            ("wire_err.signal_field_number_zero", field_zero),
            ("wire_err.signal_truncated_ciphertext", truncated),
            ("wire_err.signal_oversize_16mib", oversize),
        ];
        for (id, input) in error_inputs {
            let result = SignalMessage::decode(&input);
            let mut case = json!({"id": id, "input": hx(&input)});
            match &result {
                Ok(_) => case["result"] = json!({"ok": true}),
                Err(e) => case["result"] = json!({"ok": false, "error": engine_error(e)}),
            }
            cases.push(case);
            checks.push(check(
                "wire.signal_decode_error",
                "wire.json",
                id,
                "SignalMessage decode error exactly as fixture",
            ));
        }
    }

    // PreKeySignalMessage encodings (Kyber fields round-trip as data only).
    {
        let inner = SignalMessage {
            ratchet: arr32(0x44),
            counter: 0,
            previous_counter: 0,
            ciphertext: vec![0x77; 32],
            mac: [0x66; 8],
        }
        .encode();
        let base = PreKeySignalMessage {
            registration: 1111,
            pre_key_id: Some(9),
            signed_pre_key_id: 7,
            base_key: arr32(0x22),
            identity: arr32(0x11),
            message: inner.clone(),
            kyber_pre_key_id: None,
            kyber_ciphertext: None,
        };
        let encoded = base.encode();
        let decoded = PreKeySignalMessage::decode(&encoded).expect("decode wrapper");
        assert_eq!(decoded, base);
        cases.push(json!({
            "id": "wire.prekey_encode_with_opk",
            "encoded": hx(&encoded),
            "inner_message": hx(&inner),
        }));
        checks.push(check(
            "wire.prekey_message",
            "wire.json",
            "wire.prekey_encode_with_opk",
            "PreKeySignalMessage encode field order 1?/2/3/4...5/6 byte-exact and decode round-trips",
        ));

        let no_opk = PreKeySignalMessage {
            pre_key_id: None,
            ..base.clone()
        };
        let encoded2 = no_opk.encode();
        let decoded2 = PreKeySignalMessage::decode(&encoded2).expect("decode no-opk wrapper");
        assert_eq!(decoded2, no_opk);
        cases.push(json!({
            "id": "wire.prekey_encode_without_opk",
            "encoded": hx(&encoded2),
            "inner_message": hx(&inner),
        }));
        checks.push(check(
            "wire.prekey_message",
            "wire.json",
            "wire.prekey_encode_without_opk",
            "PreKeySignalMessage without a one-time prekey id omits field 1 and round-trips with pre_key_id absent",
        ));

        let kyber = PreKeySignalMessage {
            kyber_pre_key_id: Some(3),
            kyber_ciphertext: Some(vec![0xEE; 48]),
            ..base.clone()
        };
        let encoded3 = kyber.encode();
        let decoded3 = PreKeySignalMessage::decode(&encoded3).expect("decode kyber wrapper");
        assert_eq!(decoded3, kyber);
        cases.push(json!({
            "id": "wire.prekey_encode_with_kyber_fields",
            "encoded": hx(&encoded3),
            "inner_message": hx(&inner),
            "kyber_ciphertext": hx(&kyber.kyber_ciphertext.clone().unwrap()),
        }));
        checks.push(check(
            "wire.prekey_message",
            "wire.json",
            "wire.prekey_encode_with_kyber_fields",
            "PQXDH wrapper fields 7/8 encode and decode as opaque data (KEM itself is out of scope for this parcel)",
        ));
    }

    // PreKeySignalMessage decode errors.
    {
        let inner = SignalMessage {
            ratchet: arr32(0x44),
            counter: 0,
            previous_counter: 0,
            ciphertext: vec![0x77; 16],
            mac: [0x66; 8],
        }
        .encode();
        let valid = PreKeySignalMessage {
            registration: 1111,
            pre_key_id: Some(9),
            signed_pre_key_id: 7,
            base_key: arr32(0x22),
            identity: arr32(0x11),
            message: inner.clone(),
            kyber_pre_key_id: None,
            kyber_ciphertext: None,
        };
        let valid_bytes = valid.encode();

        let mut missing_message: Vec<u8> = vec![0x33];
        field_uint(&mut missing_message, 1, 9);
        field_bytes(&mut missing_message, 2, &tagged_key(&arr32(0x22)));
        field_bytes(&mut missing_message, 3, &tagged_key(&arr32(0x11)));
        field_uint(&mut missing_message, 5, 1111);
        field_uint(&mut missing_message, 6, 7);

        let kyber_id_only = PreKeySignalMessage {
            kyber_pre_key_id: Some(3),
            ..valid.clone()
        }
        .encode();
        let kyber_id_at_limit = PreKeySignalMessage {
            kyber_pre_key_id: Some(16_777_215),
            kyber_ciphertext: Some(vec![0xEE; 8]),
            ..valid.clone()
        }
        .encode();
        let bad_inner = {
            let mut b = inner.clone();
            b[0] = 0x23;
            PreKeySignalMessage {
                message: b,
                ..valid.clone()
            }
            .encode()
        };
        let mut missing_signed: Vec<u8> = vec![0x33];
        field_uint(&mut missing_signed, 1, 9);
        field_bytes(&mut missing_signed, 2, &tagged_key(&arr32(0x22)));
        field_bytes(&mut missing_signed, 3, &tagged_key(&arr32(0x11)));
        field_bytes(&mut missing_signed, 4, &inner);
        field_uint(&mut missing_signed, 5, 1111);
        let mut missing_base: Vec<u8> = vec![0x33];
        field_bytes(&mut missing_base, 3, &tagged_key(&arr32(0x11)));
        field_bytes(&mut missing_base, 4, &inner);
        field_uint(&mut missing_base, 5, 1111);
        field_uint(&mut missing_base, 6, 7);

        let error_inputs: Vec<(&str, Vec<u8>)> = vec![
            ("wire_err.prekey_missing_message", missing_message),
            ("wire_err.prekey_kyber_id_without_ciphertext", kyber_id_only),
            ("wire_err.prekey_kyber_id_at_limit", kyber_id_at_limit),
            ("wire_err.prekey_inner_version2", bad_inner),
            ("wire_err.prekey_missing_signed_prekey_id", missing_signed),
            ("wire_err.prekey_missing_base_key", missing_base),
            ("wire_err.prekey_valid_control_not_error", valid_bytes),
        ];
        for (id, input) in error_inputs {
            let result = PreKeySignalMessage::decode(&input);
            let mut case = json!({"id": id, "input": hx(&input)});
            match &result {
                Ok(_) => case["result"] = json!({"ok": true}),
                Err(e) => case["result"] = json!({"ok": false, "error": engine_error(e)}),
            }
            cases.push(case);
            checks.push(check(
                "wire.prekey_decode_error",
                "wire.json",
                id,
                "PreKeySignalMessage decode result/error exactly as fixture (inner message is validated during decode)",
            ));
        }
    }

    // SenderKeyDistribution and SenderKeyMessage.
    {
        let dist = SenderKeyDistribution {
            id: 0x1234_567,
            iteration: 41,
            chain_key: arr32(0x5C),
            signing_key: arr32(0x33),
        };
        let encoded = dist.encode();
        let decoded = SenderKeyDistribution::decode(&encoded).expect("decode dist");
        assert_eq!(decoded, dist);
        cases.push(json!({"id": "wire.distribution_encode", "encoded": hx(&encoded)}));
        checks.push(check(
            "wire.sender_distribution",
            "wire.json",
            "wire.distribution_encode",
            "SenderKeyDistribution encode (version 0x33, fields 1-4) byte-exact and decode round-trips",
        ));

        let msg = SenderKeyMessage {
            id: 0x1234_567,
            iteration: 41,
            ciphertext: vec![0x99; 48],
            signature: [0x77; 64],
        };
        let encoded_msg = msg.encode();
        let decoded_msg = SenderKeyMessage::decode(&encoded_msg).expect("decode sender msg");
        assert_eq!(decoded_msg, msg);
        cases.push(json!({"id": "wire.sender_message_encode", "encoded": hx(&encoded_msg)}));
        checks.push(check(
            "wire.sender_message",
            "wire.json",
            "wire.sender_message_encode",
            "SenderKeyMessage encode (version 0x33, fields 1-3, 64-byte signature trailer) byte-exact and decode round-trips",
        ));
    }

    // Sender decode errors.
    {
        let mut dist_missing_signing: Vec<u8> = vec![0x33];
        field_uint(&mut dist_missing_signing, 1, 5);
        field_uint(&mut dist_missing_signing, 2, 0);
        field_bytes(&mut dist_missing_signing, 3, &arr32(0x5C));
        let mut dist_short_chain: Vec<u8> = vec![0x33];
        field_uint(&mut dist_short_chain, 1, 5);
        field_uint(&mut dist_short_chain, 2, 0);
        field_bytes(&mut dist_short_chain, 3, &arr32(0x5C)[..31]);
        field_bytes(&mut dist_short_chain, 4, &tagged_key(&arr32(0x33)));
        let mut dist_v4 = SenderKeyDistribution {
            id: 5,
            iteration: 0,
            chain_key: arr32(0x5C),
            signing_key: arr32(0x33),
        }
        .encode();
        dist_v4[0] = 0x44;
        let mut sender_missing_iteration: Vec<u8> = vec![0x33];
        field_uint(&mut sender_missing_iteration, 1, 5);
        field_bytes(&mut sender_missing_iteration, 3, &[1, 2, 3]);
        sender_missing_iteration.extend_from_slice(&[0x77; 64]);
        let mut sender_v4 = SenderKeyMessage {
            id: 5,
            iteration: 0,
            ciphertext: vec![1, 2, 3],
            signature: [0x77; 64],
        }
        .encode();
        sender_v4[0] = 0x44;

        let macro_cases: Vec<(&str, Vec<u8>, &str)> = vec![
            ("wire_err.distribution_version_only", vec![0x33], "distribution"),
            ("wire_err.distribution_version4", dist_v4, "distribution"),
            ("wire_err.distribution_missing_signing_key", dist_missing_signing, "distribution"),
            ("wire_err.distribution_chain_key_len_31", dist_short_chain, "distribution"),
            ("wire_err.sender_message_short_trailer", vec![0x33, 1, 2, 3], "sender"),
            ("wire_err.sender_message_missing_iteration", sender_missing_iteration, "sender"),
            ("wire_err.sender_message_version4", sender_v4, "sender"),
        ];
        for (id, input, which) in macro_cases {
            let result = if which == "distribution" {
                SenderKeyDistribution::decode(&input).map(|_| ())
            } else {
                SenderKeyMessage::decode(&input).map(|_| ())
            };
            let mut case = json!({"id": id, "input": hx(&input)});
            match &result {
                Ok(()) => case["result"] = json!({"ok": true}),
                Err(e) => case["result"] = json!({"ok": false, "error": engine_error(e)}),
            }
            cases.push(case);
            checks.push(check(
                "wire.sender_decode_error",
                "wire.json",
                id,
                "sender-key wire decode error exactly as fixture (sender messages require version 3 exactly)",
            ));
        }
    }

    // tagged_key / decode_public.
    {
        let raw = arr32(0x11);
        let tagged = tagged_key(&raw);
        let from_tagged = decode_public(&tagged).expect("decode tagged");
        assert_eq!(from_tagged, raw);
        let from_raw = decode_public(&raw).expect("decode raw");
        assert_eq!(from_raw, raw);
        let mut wrong_prefix = tagged;
        wrong_prefix[0] = 4;
        let e1 = decode_public(&wrong_prefix).unwrap_err();
        let e2 = decode_public(&[]).unwrap_err();
        let e3 = decode_public(&raw[..31]).unwrap_err();
        cases.push(json!({
            "id": "wire.tagged_key",
            "raw": hex(&raw),
            "tagged": hex(&tagged),
            "decode_tagged": hex(&from_tagged),
            "decode_raw32": hex(&from_raw),
            "decode_wrong_prefix_error": engine_error(&e1),
            "decode_empty_error": engine_error(&e2),
            "decode_len31_error": engine_error(&e3),
        }));
        checks.push(check(
            "wire.tagged_key",
            "wire.json",
            "wire.tagged_key",
            "tagged_key is 0x05||raw; decode_public accepts tagged and raw 32-byte forms and rejects wrong-prefix, empty and short inputs with the fixture errors",
        ));
    }

    json!({"cases": cases})
}
