use crate::common::Checks;
use serde_json::{json, Value};
use std::str::FromStr;
use wacore::messages::{MessageInfoError, PaddingError};
use wacore_binary::jid::JidError;
use wacore_binary::{BinaryError, Jid};

fn push(cases: &mut Vec<Value>, id: &str, family: &str, code: &str, message: String, debug: String, construct: &'static str) {
    cases.push(json!({
        "id": id,
        "family": family,
        "code": code,
        "message": message,
        "debug": debug,
        "construct": construct,
    }));
}

pub fn gen(out: &std::path::Path, checks: &mut Checks) {
    let mut cases: Vec<Value> = Vec::new();
    for (id, construct, err) in [
        ("error.padding_empty", "PaddingError.Empty", PaddingError::Empty),
        (
            "error.padding_invalid_length",
            "PaddingError.InvalidLength(7)",
            PaddingError::InvalidLength(7),
        ),
        (
            "error.padding_invalid_bytes",
            "PaddingError.InvalidBytes",
            PaddingError::InvalidBytes,
        ),
    ] {
        let code = match &err {
            PaddingError::Empty => "Empty",
            PaddingError::InvalidLength(_) => "InvalidLength",
            _ => "InvalidBytes",
        };
        push(
            &mut cases,
            id,
            "padding",
            code,
            err.to_string(),
            format!("{err:?}"),
            construct,
        );
    }
    let info_cases: Vec<(&str, &str, MessageInfoError)> = vec![
        ("error.info_empty_id", "InfoError.EmptyId", MessageInfoError::EmptyId),
        (
            "error.info_missing_attr",
            "InfoError.Attribute(BinaryError.MissingAttr(\"from\"))",
            MessageInfoError::Attribute(BinaryError::MissingAttr("from".into())),
        ),
        (
            "error.info_attr_parse",
            "InfoError.Attribute(BinaryError.AttrParse(\"Required attribute 't' not found\"))",
            MessageInfoError::Attribute(BinaryError::AttrParse(
                "Required attribute 't' not found".into(),
            )),
        ),
        (
            "error.info_invalid_jid",
            "InfoError.Attribute(BinaryError.InvalidJid(JidError.InvalidFormat(\"unknown server (3 bytes)\")))",
            MessageInfoError::Attribute(BinaryError::Jid(JidError::InvalidFormat(
                "unknown server (3 bytes)".into(),
            ))),
        ),
    ];
    for (id, construct, err) in &info_cases {
        let code = match err {
            MessageInfoError::EmptyId => "EmptyId",
            _ => "Attribute",
        };
        push(
            &mut cases,
            id,
            "info",
            code,
            err.to_string(),
            format!("{err:?}"),
            construct,
        );
    }
    let binary_cases: Vec<(&str, &str, BinaryError)> = vec![
        (
            "error.binary_missing_attr",
            "BinaryError.MissingAttr(\"from\")",
            BinaryError::MissingAttr("from".into()),
        ),
        (
            "error.binary_attr_parse",
            "BinaryError.AttrParse(\"Required attribute 't' not found\")",
            BinaryError::AttrParse("Required attribute 't' not found".into()),
        ),
        (
            "error.binary_invalid_jid",
            "BinaryError.InvalidJid(JidError.InvalidFormat(\"unknown server (3 bytes)\"))",
            BinaryError::Jid(JidError::InvalidFormat(
                "unknown server (3 bytes)".into(),
            )),
        ),
    ];
    for (id, construct, err) in &binary_cases {
        let code = match err {
            BinaryError::MissingAttr(_) => "MissingAttr",
            BinaryError::AttrParse(_) => "AttrParse",
            _ => "InvalidJid",
        };
        push(
            &mut cases,
            id,
            "binary",
            code,
            err.to_string(),
            format!("{err:?}"),
            construct,
        );
    }
    let jid_errcases: Vec<(&str, &str, JidError)> = vec![
        (
            "error.jid_invalid_format",
            "JidError.InvalidFormat(\"unknown server (3 bytes)\")",
            JidError::InvalidFormat("unknown server (3 bytes)".into()),
        ),
        (
            "error.jid_parse_int",
            "JidError.ParseKind(\"InvalidDigit\")",
            Jid::from_str("1:abc@unknown.test").unwrap_err(),
        ),
    ];
    for (id, construct, err) in &jid_errcases {
        let code = match err {
            JidError::InvalidFormat(_) => "InvalidFormat",
            JidError::Parse(_) => "Parse",
        };
        push(
            &mut cases,
            id,
            "jid",
            code,
            err.to_string(),
            format!("{err:?}"),
            construct,
        );
    }
    let doc = json!({"oracle": crate::common::oracle_info(), "cases": cases});
    crate::common::write_fixture(out, "errors.json", &doc);
    for c in &cases {
        checks.reg(
            "errors.taxonomy",
            "errors.json",
            Some(c["id"].as_str().unwrap()),
            "candidate error code/message/debug match oracle error taxonomy",
        );
    }

    let constants = json!({
        "oracle": crate::common::oracle_info(),
        "max_retry_count": wacore::protocol::retry::MAX_RETRY_COUNT,
        "server_id_min": 99,
        "server_id_max": 2147476647,
        "timestamp_min_ms": wacore::Timestamp::MIN_MILLIS,
        "timestamp_max_ms": wacore::Timestamp::MAX_MILLIS,
    });
    crate::common::write_fixture(out, "constants.json", &constants);
    checks.reg(
        "constants.table",
        "constants.json",
        None,
        "candidate constants match oracle constants",
    );
}
