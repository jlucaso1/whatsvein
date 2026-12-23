use serde_json::{json, Value};
use std::str::FromStr;
use wacore::iq::chatstate::ChatstateParseError;
use wacore::iq::mediaconn::MediaConnParseError;
use wacore::iq::node::IqParseError;
use wacore::iq::dirty::DirtyBit;
use wacore::request::IqError;
use wacore_binary::Jid;

fn tax(id: &str, construct: &str, code: &str, message: String, debug: String) -> Value {
    json!({"id": id, "construct": construct, "code": code, "message": message, "debug": debug})
}

pub fn gen(dir: &std::path::Path, checks: &mut crate::common::Checks) {
    let mut cases: Vec<Value> = Vec::new();

    // JidError from real parses
    if let Err(e) = Jid::from_str("x@zzz") {
        cases.push(tax("errors.jid_invalid_format", "JidError.InvalidFormat(unknown_server_3)", "InvalidFormat", e.to_string(), format!("{:?}", e)));
        checks.reg("errors.taxonomy", "errors.json", Some("errors.jid_invalid_format"), "JID error strings match oracle");
    }
    if let Err(e) = Jid::from_str("1:99999@unknown.test") {
        cases.push(tax("errors.jid_parse_overflow", "JidError.Parse(PosOverflow)", "Parse", e.to_string(), format!("{:?}", e)));
        checks.reg("errors.taxonomy", "errors.json", Some("errors.jid_parse_overflow"), "JID error strings match oracle");
    }
    if let Err(e) = Jid::from_str("1:@unknown.test") {
        cases.push(tax("errors.jid_parse_empty", "JidError.Parse(Empty)", "Parse", e.to_string(), format!("{:?}", e)));
        checks.reg("errors.taxonomy", "errors.json", Some("errors.jid_parse_empty"), "JID error strings match oracle");
    }

    // IqParseError direct constructs (oracle enum values formatted here)
    let mc = IqParseError::MissingChild { tag: "passive".to_string() };
    cases.push(tax("errors.iq_missing_child", "IqParseError.MissingChild(passive)", "MissingChild", mc.to_string(), format!("{:?}", mc)));
    checks.reg("errors.taxonomy", "errors.json", Some("errors.iq_missing_child"), "IQ parse error strings match oracle");
    let ma = IqParseError::MissingAttribute { name: "jid".to_string() };
    cases.push(tax("errors.iq_missing_attr", "IqParseError.MissingAttribute(jid)", "MissingAttribute", ma.to_string(), format!("{:?}", ma)));
    checks.reg("errors.taxonomy", "errors.json", Some("errors.iq_missing_attr"), "IQ parse error strings match oracle");

    // IqError variants
    for (id, construct, e) in [
        ("errors.iq_timeout", "IqError.Timeout", IqError::Timeout),
        ("errors.iq_not_connected", "IqError.NotConnected", IqError::NotConnected),
        ("errors.iq_internal_closed", "IqError.InternalChannelClosed", IqError::InternalChannelClosed),
        ("errors.iq_unexpected", "IqError.UnexpectedResponseType(Some(get))", IqError::UnexpectedResponseType { got: Some("get".into()) }),
        ("errors.iq_unexpected_none", "IqError.UnexpectedResponseType(None)", IqError::UnexpectedResponseType { got: None }),
        ("errors.iq_server_error", "IqError.ServerErrorFull", IqError::ServerError { code: 403, text: "forbidden".into(), error_type: Some("cancel".into()), backoff: Some(5) }),
        ("errors.iq_server_error_bare", "IqError.ServerErrorBare", IqError::ServerError { code: 0, text: "Malformed error response".into(), error_type: None, backoff: None }),
    ] {
        let code = construct.split('.').nth(1).unwrap().split('(').next().unwrap();
        let code = if construct.contains("ServerError") { "ServerError" } else if construct.contains("Unexpected") { "UnexpectedResponseType" } else { code };
        cases.push(tax(id, construct, code, e.to_string(), format!("{:?}", e)));
        checks.reg("errors.taxonomy", "errors.json", Some(id), "IQ error strings match oracle");
    }

    // Chatstate errors
    for (id, construct, e) in [
        ("errors.chatstate_wrong_tag", "ChatstateParseError.WrongTag(message)", ChatstateParseError::WrongTag("message".into())),
        ("errors.chatstate_self_echo", "ChatstateParseError.SelfEcho", ChatstateParseError::SelfEcho),
        ("errors.chatstate_missing_from", "ChatstateParseError.MissingFrom", ChatstateParseError::MissingFrom),
    ] {
        let code = match &e {
            ChatstateParseError::WrongTag(_) => "WrongTag",
            ChatstateParseError::SelfEcho => "SelfEcho",
            ChatstateParseError::MissingFrom => "MissingFrom",
            _ => "Other",
        };
        cases.push(tax(id, construct, code, e.to_string(), format!("{:?}", e)));
        checks.reg("errors.taxonomy", "errors.json", Some(id), "chatstate error strings match oracle");
    }

    // Media conn errors
    for (id, construct, e) in [
        ("errors.mediaconn_unexpected", "MediaConnParseError.UnexpectedTag(host,notahost)", MediaConnParseError::UnexpectedTag { expected: "host", actual: "notahost".into() }),
        ("errors.mediaconn_missing_hostname", "MediaConnParseError.MissingHostname", MediaConnParseError::MissingHostname),
        ("errors.mediaconn_missing_auth", "MediaConnParseError.MissingAuth", MediaConnParseError::MissingAuth),
        ("errors.mediaconn_missing_node", "MediaConnParseError.MissingResponseNode", MediaConnParseError::MissingResponseNode),
        ("errors.mediaconn_missing_response_auth", "MediaConnParseError.MissingResponseAuth", MediaConnParseError::MissingResponseAuth),
    ] {
        let code = match &e {
            MediaConnParseError::UnexpectedTag { .. } => "UnexpectedTag",
            MediaConnParseError::MissingHostname => "MissingHostname",
            MediaConnParseError::MissingAuth => "MissingAuth",
            MediaConnParseError::MissingResponseNode => "MissingResponseNode",
            MediaConnParseError::MissingResponseAuth => "MissingResponseAuth",
            _ => "Other",
        };
        cases.push(tax(id, construct, code, e.to_string(), format!("{:?}", e)));
        checks.reg("errors.taxonomy", "errors.json", Some(id), "media conn error strings match oracle");
    }

    // Dirty timestamp error from a real parse
    if let Err(e) = DirtyBit::from_raw("groups", Some("not_a_number")) {
        cases.push(tax("errors.dirty_invalid_ts", "DirtyBitParseError.InvalidTimestamp(not_a_number,InvalidDigit)", "InvalidTimestamp", e.to_string(), format!("{:?}", e)));
        checks.reg("errors.taxonomy", "errors.json", Some("errors.dirty_invalid_ts"), "dirty timestamp error strings match oracle");
    }
    if let Err(e) = DirtyBit::from_raw("groups", Some("")) {
        cases.push(tax("errors.dirty_empty_ts", "DirtyBitParseError.InvalidTimestamp(,Empty)", "InvalidTimestamp", e.to_string(), format!("{:?}", e)));
        checks.reg("errors.taxonomy", "errors.json", Some("errors.dirty_empty_ts"), "dirty timestamp error strings match oracle");
    }

    crate::common::write_fixture(dir, "errors.json", &json!({"cases": cases}));
}
