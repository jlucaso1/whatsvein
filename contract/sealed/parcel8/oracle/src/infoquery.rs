use serde_json::{json, Value};
use wacore::iq::spec::IqSpec;
use wacore::iq::targets;
use wacore::request::{InfoQuery, IqError, RequestUtils};
use wacore_binary::builder::NodeBuilder;
use wacore_binary::{Jid, NodeContent, Server};
use crate::common::{jid, nd, node_json, C};
use crate::specs::query_json;

fn target_name(t: targets::IqTarget) -> &'static str {
    match t {
        targets::IqTarget::MainServer => "MainServer",
        targets::IqTarget::GroupServer => "GroupServer",
        targets::IqTarget::GroupJid => "GroupJid",
    }
}

fn node_content_of(c: &str) -> Option<NodeContent> {
    match c {
        "none" => None,
        "empty_nodes" => Some(NodeContent::Nodes(vec![])),
        "child" => Some(NodeContent::Nodes(vec![nd("ping", &[("x", "1")], C::None)])),
        other => panic!("unknown content {other}"),
    }
}

pub fn gen(dir: &std::path::Path, checks: &mut crate::common::Checks) {
    let mut cases: Vec<Value> = Vec::new();

    // targets table
    let table: Vec<Value> = [
        ("LEAVE_GROUP", targets::LEAVE_GROUP),
        ("GROUP_PARTICIPATING", targets::GROUP_PARTICIPATING),
        ("BATCH_GET_GROUP_INFO", targets::BATCH_GET_GROUP_INFO),
        ("GET_GROUP_INVITE_INFO", targets::GET_GROUP_INVITE_INFO),
        ("GROUP_QUERY", targets::GROUP_QUERY),
        ("SET_GROUP_SUBJECT", targets::SET_GROUP_SUBJECT),
        ("SET_GROUP_DESCRIPTION", targets::SET_GROUP_DESCRIPTION),
        ("SET_GROUP_LOCKED", targets::SET_GROUP_LOCKED),
        ("REPORT_GROUP_MESSAGES", targets::REPORT_GROUP_MESSAGES),
        ("GET_REPORTED_GROUP_MESSAGES", targets::GET_REPORTED_GROUP_MESSAGES),
        ("GET_MEMBERSHIP_REQUESTS", targets::GET_MEMBERSHIP_REQUESTS),
        ("MEMBERSHIP_REQUEST_ACTION", targets::MEMBERSHIP_REQUEST_ACTION),
    ]
    .iter()
    .map(|(n, t)| json!({"name": n, "target": target_name(*t)}))
    .collect();
    cases.push(json!({
        "id": "targets.table",
        "op": "targets",
        "table": table,
        "mapped": {
            "MainServer": Jid::new("", Server::Pn).to_string(),
            "GroupServer": Jid::new("", Server::Group).to_string(),
        },
    }));
    checks.reg("targets.table", "infoquery.json", Some("targets.table"), "IQ target constants and mapping match oracle");

    // envelope builds: query inputs are designer shapes, expectations from build_iq_node_with_id
    for (name, query, req_id) in [
        ("get_no_content", InfoQuery::get("w:p", Jid::new("", Server::Pn), None), "REQ1"),
        ("set_child", InfoQuery::set("w:m", Jid::new("", Server::Pn), Some(NodeContent::Nodes(vec![nd("media_conn", &[], C::None)]))), "REQ2"),
        ("with_target", InfoQuery::get("w:g2", Jid::new("", Server::Group), node_content_of("child")).with_target(jid("120363000000000001@g.us")), "REQ3"),
        ("empty_target_skipped", InfoQuery::get("w:g2", Jid::new("", Server::Group), None).with_target(Jid::new("", Server::Group)), "REQ4"),
        ("timeout_ignored", InfoQuery::set("passive", Jid::new("", Server::Pn), node_content_of("empty_nodes")).with_timeout(std::time::Duration::from_secs(30)), "REQ5"),
    ] {
        let expect_node = RequestUtils::build_iq_node_with_id(query.clone(), req_id.into());
        cases.push(json!({
            "id": format!("envelope.build_{name}"),
            "op": "envelope_build",
            "query": query_json(&query),
            "request_id": req_id,
            "expect": node_json(&expect_node),
        }));
        checks.reg("envelope.build", "infoquery.json", Some(&format!("envelope.build_{name}")), "IQ envelope node matches oracle build");
    }

    // response envelope checks
    let resp_cases: Vec<(String, wacore_binary::Node)> = vec![
        ("result".into(), nd("iq", &[("type", "result"), ("id", "REQ1")], C::None)),
        ("result_children".into(), nd("iq", &[("type", "result")], C::Nodes(vec![nd("x", &[], C::None)]))),
        ("error_full".into(), nd("iq", &[("type", "error")], C::Nodes(vec![nd("error", &[("code", "403"), ("text", "forbidden"), ("type", "cancel"), ("backoff", "5")], C::None)]))),
        ("error_minimal".into(), nd("iq", &[("type", "error")], C::Nodes(vec![nd("error", &[("code", "500")], C::None)]))),
        ("error_no_child".into(), nd("iq", &[("type", "error")], C::None)),
        ("error_code_wrap".into(), nd("iq", &[("type", "error")], C::Nodes(vec![nd("error", &[("code", "65537")], C::None)]))),
        ("error_code_bad".into(), nd("iq", &[("type", "error")], C::Nodes(vec![nd("error", &[("code", "abc"), ("backoff", "4294967296")], C::None)]))),
        ("error_dup_child".into(), nd("iq", &[("type", "error")], C::Nodes(vec![
            nd("error", &[("code", "401"), ("text", "first")], C::None),
            nd("error", &[("code", "402"), ("text", "second")], C::None),
        ]))),
        ("get_type".into(), nd("iq", &[("type", "get")], C::None)),
        ("no_type".into(), nd("iq", &[("id", "REQ1")], C::None)),
        ("empty_type".into(), nd("iq", &[("type", "")], C::None)),
        ("stream_error".into(), nd("stream:error", &[("code", "500")], C::None)),
        ("xmlstreamend".into(), nd("xmlstreamend", &[], C::None)),
    ];
    for (name, node) in resp_cases {
        let expect = match RequestUtils::parse_iq_response_node(&node.as_node_ref()) {
            Ok(()) => json!({"ok": true}),
            Err(e) => error_expect(&e),
        };
        cases.push(json!({
            "id": format!("envelope.parse_{name}"),
            "op": "envelope_parse",
            "node": node_json(&node),
            "expect": expect,
        }));
        checks.reg("envelope.parse", "infoquery.json", Some(&format!("envelope.parse_{name}")), "IQ response envelope check matches oracle");
    }

    // a couple of NodeBuilder sanity shapes recorded for the runner node model
    let _ = NodeBuilder::new("iq").build();

    // keep spec trait in scope usage honest: passive spec builds through InfoQuery only.
    let _ = wacore::iq::passive::PassiveModeSpec::passive().build_iq();

    crate::common::write_fixture(dir, "infoquery.json", &json!({"cases": cases}));
}

pub fn error_expect(e: &IqError) -> Value {
    match e {
        IqError::Timeout => json!({"ok": false, "error": {"kind": "Timeout"}}),
        IqError::NotConnected => json!({"ok": false, "error": {"kind": "NotConnected"}}),
        IqError::InternalChannelClosed => json!({"ok": false, "error": {"kind": "InternalChannelClosed"}}),
        IqError::Disconnected(node) => json!({"ok": false, "error": {"kind": "Disconnected", "tag": node.tag.to_string()}}),
        IqError::ServerError { code, text, error_type, backoff } => json!({"ok": false, "error": {"kind": "ServerError", "code": code, "text": text, "error_type": error_type, "backoff": backoff}}),
        IqError::UnexpectedResponseType { got } => json!({"ok": false, "error": {"kind": "UnexpectedResponseType", "got": got}}),
        _ => json!({"ok": false, "error": {"kind": "Other"}}),
    }
}
