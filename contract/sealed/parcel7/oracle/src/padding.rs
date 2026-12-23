use crate::common::{Checks, hex, unhex};
use serde_json::{json, Value};
use wacore::messages::{MessageUtils, PaddingError};

fn err_json(e: &PaddingError) -> Value {
    let code = match e {
        PaddingError::Empty => "Empty",
        PaddingError::InvalidLength(_) => "InvalidLength",
        PaddingError::InvalidBytes => "InvalidBytes",
        _ => "Other",
    };
    json!({"code": code, "message": e.to_string(), "debug": format!("{e:?}")})
}

pub fn gen(out: &std::path::Path, checks: &mut Checks) {
    let raw_cases: Vec<(&str, &str, u64)> = vec![
        ("pad.empty_v2", "", 2),
        ("pad.zero_byte_v2", "00", 2),
        ("pad.bad_tail_v2", "0102", 2),
        ("pad.empty_v3", "", 3),
        ("pad.ok_v2", "68690202", 2),
        ("pad.ok_one_v2", "6801", 2),
        ("pad.all_padding_v2", "030303", 2),
        ("pad.mismatch_tail", "680203", 2),
        ("pad.version3_passthrough", "0505", 3),
        ("pad.version0_like_v2", "68690202", 0),
        ("pad.version99_like_v2", "68690202", 99),
        ("pad.pad_longer_than_data", "05", 2),
        ("pad.version3_empty_tail", "00", 3),
    ];
    let mut cases = Vec::new();
    for (id, input_hex, version) in &raw_cases {
        let data = unhex(input_hex);
        let expect = match MessageUtils::unpadded_message_len(&data, *version as u8) {
            Ok(len) => json!({"ok": true, "len": len, "out": hex(&data[..len])}),
            Err(e) => json!({"ok": false, "error": err_json(&e)}),
        };
        cases.push(json!({
            "id": id,
            "input": input_hex,
            "version": version,
            "expect": expect,
        }));
        checks.reg(
            "padding.unpad",
            "padding.json",
            Some(id),
            "unpadded_message_len/unpad_message match oracle padding rules",
        );
    }
    let doc = json!({"oracle": crate::common::oracle_info(), "cases": cases});
    crate::common::write_fixture(out, "padding.json", &doc);
}
