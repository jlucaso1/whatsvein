use serde_json::{json, Value};
use wacore::iq::blocklist::{
    BlocklistAction, BlocklistEntry, BlocklistItemRequest, BlocklistResponse,
    BlocklistResponseError, GetBlocklistConditionalSpec, GetBlocklistOutcome, GetBlocklistSpec,
    UpdateBlocklistSpec,
};
use wacore::iq::spec::IqSpec;
use wacore::protocol::{ProtocolNode, ProtocolNodeError};
use wacore_binary::Node;
use crate::common::{jid, nd, node_json, opt_jid, Checks, C};
use crate::specs::query_json;

fn err_code(e: &ProtocolNodeError) -> &'static str {
    match e {
        ProtocolNodeError::UnexpectedTag { .. } => "UnexpectedTag",
        ProtocolNodeError::MissingAttribute { .. } => "MissingAttribute",
        ProtocolNodeError::AttributeOverflow { .. } => "AttributeOverflow",
        ProtocolNodeError::UnknownWireValue(_) => "UnknownWireValue",
        ProtocolNodeError::Binary(_) => "Binary",
        _ => "Other",
    }
}
fn perr_json(e: &ProtocolNodeError) -> Value {
    json!({"ok": false, "error": {"code": err_code(e), "message": e.to_string(), "debug": format!("{:?}", e)}})
}
fn cb_code(e: &BlocklistResponseError) -> &'static str {
    match e {
        BlocklistResponseError::MissingList => "MissingList",
        BlocklistResponseError::Malformed(_) => "Malformed",
        BlocklistResponseError::IncompleteList { .. } => "IncompleteList",
        _ => "Other",
    }
}
fn cberr_json(e: &BlocklistResponseError) -> Value {
    json!({"ok": false, "error": {"code": cb_code(e), "message": e.to_string(), "debug": format!("{:?}", e)}})
}
fn ok_key(k: String) -> Value { json!({"ok": true, "key": k}) }
fn onull<T: std::fmt::Display>(o: &Option<T>) -> String {
    match o { Some(v) => v.to_string(), None => "null".into() }
}

fn item_req_key(r: &BlocklistItemRequest) -> String {
    format!("{}|{}|{}", r.jid, r.action.as_str(), onull(&r.pn_jid))
}
fn entry_key(e: &BlocklistEntry) -> String {
    format!("{}|{}|{}", e.jid, onull(&e.timestamp), onull(&e.username))
}
fn entries_key(entries: &[BlocklistEntry]) -> String {
    let parts: Vec<String> = entries.iter().map(entry_key).collect();
    format!("[{}]", parts.join(";"))
}
fn outcome_key(o: &GetBlocklistOutcome) -> String {
    match o {
        GetBlocklistOutcome::Match => "Match".into(),
        GetBlocklistOutcome::Mismatch(m) => format!("Mismatch|{}|{}", onull(&m.dhash), entries_key(&m.entries)),
    }
}

fn item(attrs: &[(&'static str, &str)]) -> Node { nd("item", attrs, C::None) }
fn list_node(attrs: &[(&'static str, &str)], children: Vec<Node>) -> Node {
    nd("list", attrs, C::Nodes(children))
}
fn iq(children: Vec<Node>) -> Node { nd("iq", &[("type", "result")], C::Nodes(children)) }

pub fn gen(dir: &std::path::Path, checks: &mut Checks) {
    let mut cases: Vec<Value> = Vec::new();

    // action wire table
    let mut rows: Vec<Value> = Vec::new();
    for s in ["block", "unblock", "bogus", "", "BLOCK", "block "] {
        match BlocklistAction::try_from(s) {
            Ok(a) => rows.push(json!({"input": s, "wire": a.as_str(), "debug": format!("{:?}", a)})),
            Err(_) => rows.push(json!({"input": s, "wire": null, "debug": null})),
        }
    }
    cases.push(json!({"id": "blocklist.action_wire_table", "op": "action_wire", "table": rows}));
    checks.reg("blocklist.action_wire", "blocklist.json", Some("blocklist.action_wire_table"), "blocklist action wire mapping matches oracle");

    // item request build
    let lid = jid("12345678901234@lid");
    let pn = jid("5511999999999@s.whatsapp.net");
    let item_builds: Vec<(String, BlocklistItemRequest)> = vec![
        ("block".into(), BlocklistItemRequest::block(&jid("1234567890@s.whatsapp.net"))),
        ("unblock".into(), BlocklistItemRequest::unblock(&jid("1234567890@s.whatsapp.net"))),
        ("new_unblock".into(), BlocklistItemRequest::new(&jid("15551234567@s.whatsapp.net"), BlocklistAction::Unblock)),
        ("block_with_pn".into(), BlocklistItemRequest::block_with_pn(&lid, &pn)),
    ];
    for (name, req) in item_builds {
        let built = req.clone().into_node();
        let id = format!("blocklist.item_build_{name}");
        cases.push(json!({"id": id, "op": "item_build",
            "input": {"jid": req.jid.to_string(), "action": req.action.as_str(), "pn_jid": opt_jid(&req.pn_jid)},
            "expect": node_json(&built)}));
        checks.reg("blocklist.item_build", "blocklist.json", Some(&format!("blocklist.item_build_{name}")), "blocklist item request build matches oracle");
    }

    // item request parse
    let item_cases: Vec<(String, Node)> = vec![
        ("block".into(), item(&[("jid", "1234567890@s.whatsapp.net"), ("action", "block")])),
        ("unblock_with_pn".into(), item(&[("jid", "12345678901234@lid"), ("action", "unblock"), ("pn_jid", "5511999999999@s.whatsapp.net")])),
        ("bad_pn_jid".into(), item(&[("jid", "12345678901234@lid"), ("action", "block"), ("pn_jid", "notajid")])),
        ("missing_jid".into(), item(&[("action", "block")])),
        ("bad_jid".into(), item(&[("jid", "notajid"), ("action", "block")])),
        ("missing_action".into(), item(&[("jid", "1234567890@s.whatsapp.net")])),
        ("unknown_action".into(), item(&[("jid", "1234567890@s.whatsapp.net"), ("action", "freeze")])),
        ("empty_action".into(), item(&[("jid", "1234567890@s.whatsapp.net"), ("action", "")])),
        ("missing_jid_and_bad_action".into(), item(&[("action", "freeze")])),
        ("bad_jid_and_missing_action".into(), item(&[("jid", "notajid")])),
        ("wrong_tag".into(), nd("entry", &[("jid", "1234567890@s.whatsapp.net"), ("action", "block")], C::None)),
        ("extra_attrs".into(), item(&[("jid", "1234567890@s.whatsapp.net"), ("action", "block"), ("active", "true")])),
        ("empty_jid".into(), item(&[("jid", ""), ("action", "block")])),
        ("unknown_server_jid".into(), item(&[("jid", "111@unknownserver"), ("action", "block")])),
    ];
    for (name, node) in item_cases {
        let expect = match BlocklistItemRequest::try_from_node_ref(&node.as_node_ref()) {
            Ok(v) => ok_key(item_req_key(&v)),
            Err(e) => perr_json(&e),
        };
        let id = format!("blocklist.item_parse_{name}");
        cases.push(json!({"id": id, "op": "item_parse", "node": node_json(&node), "expect": expect}));
        checks.reg("blocklist.item_parse", "blocklist.json", Some(&format!("blocklist.item_parse_{name}")), "blocklist item request parse matches oracle");
    }

    // entry build
    let entry_builds: Vec<(String, BlocklistEntry)> = vec![
        ("with_t".into(), BlocklistEntry { jid: jid("1234567890@s.whatsapp.net"), timestamp: Some(1234567890), username: None }),
        ("no_t".into(), BlocklistEntry { jid: jid("1234567890@s.whatsapp.net"), timestamp: None, username: None }),
        ("with_username".into(), BlocklistEntry { jid: jid("100000000000002@lid"), timestamp: Some(1234567890), username: Some("synthetic.user".into()) }),
        ("zero_t_empty_user".into(), BlocklistEntry { jid: jid("111@s.whatsapp.net"), timestamp: Some(0), username: Some("".into()) }),
    ];
    for (name, entry) in entry_builds {
        let built = entry.clone().into_node();
        let id = format!("blocklist.entry_build_{name}");
        cases.push(json!({"id": id, "op": "entry_build",
            "input": {"jid": entry.jid.to_string(), "timestamp": entry.timestamp, "username": entry.username.as_ref().map(|s| s.to_string())},
            "expect": node_json(&built)}));
        checks.reg("blocklist.entry_build", "blocklist.json", Some(&format!("blocklist.entry_build_{name}")), "blocklist entry build matches oracle");
    }

    // entry parse
    let entry_cases: Vec<(String, Node)> = vec![
        ("plain".into(), item(&[("jid", "1234567890@s.whatsapp.net"), ("t", "1234567890")])),
        ("no_t".into(), item(&[("jid", "1234567890@s.whatsapp.net")])),
        ("zero_t".into(), item(&[("jid", "111@s.whatsapp.net"), ("t", "0")])),
        ("plus_t".into(), item(&[("jid", "111@s.whatsapp.net"), ("t", "+42")])),
        ("bad_t".into(), item(&[("jid", "111@s.whatsapp.net"), ("t", "bogus")])),
        ("empty_t".into(), item(&[("jid", "111@s.whatsapp.net"), ("t", "")])),
        ("overflow_t".into(), item(&[("jid", "111@s.whatsapp.net"), ("t", "99999999999999999999999")])),
        ("username".into(), item(&[("jid", "100000000000002@lid"), ("username", "synthetic.user"), ("t", "1234567890")])),
        ("username_no_t".into(), item(&[("jid", "100000000000002@lid")])),
        ("missing_jid".into(), item(&[("t", "123")])),
        ("bad_jid".into(), item(&[("jid", "notajid"), ("t", "123")])),
        ("wrong_tag".into(), nd("entry", &[("jid", "111@s.whatsapp.net")], C::None)),
        ("extra_attrs".into(), item(&[("jid", "111@s.whatsapp.net"), ("t", "7"), ("active", "true"), ("display_name", "Ada")])),
        ("lid_with_device".into(), item(&[("jid", "100000000000001:3@lid"), ("t", "9")])),
    ];
    for (name, node) in entry_cases {
        let expect = match BlocklistEntry::try_from_node_ref(&node.as_node_ref()) {
            Ok(v) => ok_key(entry_key(&v)),
            Err(e) => perr_json(&e),
        };
        let id = format!("blocklist.entry_parse_{name}");
        cases.push(json!({"id": id, "op": "entry_parse", "node": node_json(&node), "expect": expect}));
        checks.reg("blocklist.entry_parse", "blocklist.json", Some(&format!("blocklist.entry_parse_{name}")), "blocklist entry parse matches oracle");
    }

    // response parse and get parse share shapes, called through both oracle forms
    let good1 = item(&[("jid", "111@s.whatsapp.net")]);
    let good2 = item(&[("jid", "222@s.whatsapp.net"), ("t", "42")]);
    let bad = item(&[]);
    let bad_t = item(&[("jid", "333@s.whatsapp.net"), ("t", "bogus")]);
    let resp_cases: Vec<(String, Node)> = vec![
        ("list_wrapper".into(), nd("response", &[], C::Nodes(vec![list_node(&[], vec![good1.clone(), good2.clone()])]))),
        ("direct_items".into(), nd("response", &[], C::Nodes(vec![good1.clone(), good2.clone()]))),
        ("list_empty".into(), nd("response", &[], C::Nodes(vec![list_node(&[], vec![])]))),
        ("direct_empty".into(), nd("response", &[], C::Nodes(vec![]))),
        ("bare_no_content".into(), nd("response", &[], C::None)),
        ("bad_entry_skipped".into(), nd("response", &[], C::Nodes(vec![list_node(&[], vec![good1.clone(), bad.clone(), good2.clone()])]))),
        ("bad_t_kept".into(), nd("response", &[], C::Nodes(vec![list_node(&[], vec![bad_t.clone()])]))),
        ("list_wins_over_direct".into(), nd("response", &[], C::Nodes(vec![
            item(&[("jid", "999@s.whatsapp.net")]),
            list_node(&[], vec![good1.clone()]),
        ]))),
        ("first_list_wins".into(), nd("response", &[], C::Nodes(vec![
            list_node(&[], vec![good1.clone()]),
            list_node(&[], vec![good2.clone()]),
        ]))),
        ("bytes_response".into(), nd("response", &[], C::Bytes(vec![1]))),
    ];
    for (name, node) in resp_cases {
        let resp = BlocklistResponse::try_from_node_ref(&node.as_node_ref()).unwrap();
        let id = format!("blocklist.response_parse_{name}");
        cases.push(json!({"id": id, "op": "response_parse", "node": node_json(&node), "expect": ok_key(entries_key(&resp.entries))}));
        checks.reg("blocklist.response_parse", "blocklist.json", Some(&format!("blocklist.response_parse_{name}")), "blocklist response parse matches oracle");
        // response build for the list wrapper case
        if name == "list_wrapper" {
            let built = resp.clone().into_node();
            cases.push(json!({"id": "blocklist.response_build_list", "op": "response_build",
                "input": resp.entries.iter().map(|e| json!({"jid": e.jid.to_string(), "timestamp": e.timestamp, "username": e.username.as_ref().map(|s| s.to_string())})).collect::<Vec<_>>(),
                "expect": node_json(&built)}));
            checks.reg("blocklist.response_build", "blocklist.json", Some("blocklist.response_build_list"), "blocklist response build matches oracle");
        }
    }

    // get spec build
    {
        let spec = GetBlocklistSpec;
        let iq = spec.build_iq();
        cases.push(json!({"id": "blocklist.get_build_plain", "op": "get_build", "query": query_json(&iq)}));
        checks.reg("blocklist.get_build", "blocklist.json", Some("blocklist.get_build_plain"), "get blocklist InfoQuery matches oracle");
    }
    // get spec parse
    let get_cases: Vec<(String, Node)> = vec![
        ("list_wrapper".into(), iq(vec![list_node(&[], vec![good1.clone(), good2.clone()])])),
        ("direct_items".into(), iq(vec![good1.clone(), good2.clone()])),
        ("bad_entry_skipped".into(), iq(vec![bad.clone(), good1.clone()])),
        ("bad_t_kept".into(), iq(vec![bad_t.clone()])),
        ("empty".into(), nd("iq", &[("type", "result")], C::None)),
    ];
    for (name, node) in get_cases {
        let spec = GetBlocklistSpec;
        let entries = spec.parse_response(&node.as_node_ref()).unwrap();
        let id = format!("blocklist.get_parse_{name}");
        cases.push(json!({"id": id, "op": "get_parse", "node": node_json(&node), "expect": ok_key(entries_key(&entries))}));
        checks.reg("blocklist.get_parse", "blocklist.json", Some(&format!("blocklist.get_parse_{name}")), "get blocklist parse matches oracle");
    }

    // conditional build
    let cond_builds: Vec<(String, GetBlocklistConditionalSpec, Value)> = vec![
        ("unconditional".into(), GetBlocklistConditionalSpec::unconditional(), Value::Null),
        ("empty_hash".into(), GetBlocklistConditionalSpec::new(Some(Box::from(""))), json!("")),
        ("hash".into(), GetBlocklistConditionalSpec::new(Some(Box::from("2:hash1"))), json!("2:hash1")),
        ("none_input".into(), GetBlocklistConditionalSpec::new(None), Value::Null),
    ];
    for (name, spec, dhash_input) in cond_builds {
        let iq = spec.build_iq();
        let id = format!("blocklist.conditional_build_{name}");
        cases.push(json!({"id": id, "op": "conditional_build", "dhash_input": dhash_input, "query": query_json(&iq)}));
        checks.reg("blocklist.conditional_build", "blocklist.json", Some(&format!("blocklist.conditional_build_{name}")), "conditional blocklist InfoQuery matches oracle");
    }

    // conditional parse
    let bare = nd("iq", &[("type", "result")], C::None);
    let cond_cases: Vec<(String, Option<&str>, Node)> = vec![
        ("bare_with_hash_match".into(), Some("2:hash1"), bare.clone()),
        ("bare_without_hash_missing".into(), None, bare.clone()),
        ("bare_empty_hash_missing".into(), Some(""), bare.clone()),
        ("bare_with_child".into(), Some("2:hash1"), iq(vec![nd("foo", &[], C::None)])),
        ("bare_bytes".into(), Some("2:hash1"), nd("iq", &[("type", "result")], C::Bytes(vec![1, 2, 3]))),
        ("bare_string".into(), Some("2:hash1"), nd("iq", &[("type", "result")], C::Str("x".into()))),
        ("bare_nodes_empty_with_hash".into(), Some("2:hash1"), nd("iq", &[("type", "result")], C::Nodes(vec![]))),
        ("mismatch_list".into(), None, iq(vec![list_node(&[("dhash", "2:hash1")], vec![item(&[("jid", "111@s.whatsapp.net")])])])),
        ("mismatch_empty_dhash".into(), None, iq(vec![list_node(&[("dhash", "2:empty")], vec![])])),
        ("mismatch_no_dhash_attr".into(), Some("2:stale"), iq(vec![list_node(&[], vec![good1.clone()])])),
        ("mismatch_empty_string_dhash".into(), None, iq(vec![list_node(&[("dhash", "")], vec![good1.clone()])])),
        ("two_lists".into(), Some("2:hash1"), iq(vec![
            list_node(&[("dhash", "2:a")], vec![]),
            list_node(&[("dhash", "2:b")], vec![]),
        ])),
        ("list_beside_item".into(), Some("2:hash1"), iq(vec![
            list_node(&[("dhash", "2:a")], vec![]),
            item(&[("jid", "111@s.whatsapp.net")]),
        ])),
        ("list_beside_foo".into(), Some("2:hash1"), iq(vec![
            list_node(&[("dhash", "2:a")], vec![]),
            nd("foo", &[], C::None),
        ])),
        ("list_bytes".into(), Some("2:hash1"), iq(vec![nd("list", &[("dhash", "2:a")], C::Bytes(vec![9]))])),
        ("list_string".into(), Some("2:hash1"), iq(vec![nd("list", &[("dhash", "2:a")], C::Str("t".into()))])),
        ("list_unknown_child".into(), Some("2:hash1"), iq(vec![list_node(&[("dhash", "2:a")], vec![nd("foo", &[], C::None)])])),
        ("list_item_plus_unknown".into(), Some("2:hash1"), iq(vec![list_node(&[], vec![good1.clone(), nd("foo", &[], C::None)])])),
        ("list_bad_mode".into(), Some("2:hash1"), iq(vec![list_node(&[("dhash", "2:a"), ("addressing_mode", "carrier-pigeon")], vec![good1.clone()])])),
        ("list_lid_mode_extra_attrs".into(), None, iq(vec![list_node(&[("dhash", "2:hash1"), ("addressing_mode", "lid")], vec![
            item(&[("jid", "100000000000001@lid"), ("pn_jid", "15555550100@s.whatsapp.net"), ("active", "true"), ("display_name", "Ada")]),
        ])])),
        ("list_pn_mode".into(), None, iq(vec![list_node(&[("addressing_mode", "pn")], vec![good1.clone()])])),
        ("list_bad_item_incomplete".into(), None, iq(vec![list_node(&[("dhash", "2:hash1")], vec![good1.clone(), bad.clone()])])),
        ("list_only_bad_item".into(), Some("2:hash1"), iq(vec![list_node(&[], vec![bad.clone()])])),
        ("list_bad_t_incomplete".into(), None, iq(vec![list_node(&[], vec![bad_t.clone()])])),
        ("list_empty_t_incomplete".into(), None, iq(vec![list_node(&[], vec![item(&[("jid", "111@s.whatsapp.net"), ("t", "")])])])),
        ("list_overflow_t_incomplete".into(), None, iq(vec![list_node(&[], vec![item(&[("jid", "111@s.whatsapp.net"), ("t", "99999999999999999999999")])])])),
        ("list_missing_t_ok".into(), None, iq(vec![list_node(&[], vec![item(&[("jid", "111@s.whatsapp.net")])])])),
        ("list_zero_t_ok".into(), None, iq(vec![list_node(&[], vec![item(&[("jid", "111@s.whatsapp.net"), ("t", "0")])])])),
        ("list_valid_t_ok".into(), None, iq(vec![list_node(&[], vec![item(&[("jid", "111@s.whatsapp.net"), ("t", "123")])])])),
        ("direct_items_ok".into(), None, iq(vec![item(&[("jid", "111@s.whatsapp.net"), ("t", "123")])])),
        ("direct_bad_t_incomplete".into(), None, iq(vec![bad_t.clone()])),
        ("direct_mixed_child".into(), Some("2:hash1"), iq(vec![good1.clone(), nd("foo", &[], C::None)])),
        ("direct_bad_item_incomplete".into(), Some("2:hash1"), iq(vec![bad.clone()])),
    ];
    for (name, dhash, node) in cond_cases {
        let spec = match dhash {
            Some(h) => GetBlocklistConditionalSpec::new(Some(Box::from(h))),
            None => GetBlocklistConditionalSpec::unconditional(),
        };
        let expect = match spec.parse_response(&node.as_node_ref()) {
            Ok(v) => ok_key(outcome_key(&v)),
            Err(e) => cberr_json(&e),
        };
        let id = format!("blocklist.conditional_parse_{name}");
        cases.push(json!({"id": id, "op": "conditional_parse", "dhash_input": dhash, "node": node_json(&node), "expect": expect}));
        checks.reg("blocklist.conditional_parse", "blocklist.json", Some(&format!("blocklist.conditional_parse_{name}")), "conditional blocklist parse matches oracle");
    }

    // update build, parse always ok
    let update_cases: Vec<(String, UpdateBlocklistSpec)> = vec![
        ("block".into(), UpdateBlocklistSpec::block(&jid("1234567890@s.whatsapp.net"))),
        ("unblock".into(), UpdateBlocklistSpec::unblock(&lid)),
        ("new_block".into(), UpdateBlocklistSpec::new(&jid("15551234567@s.whatsapp.net"), BlocklistAction::Block)),
        ("block_with_pn".into(), UpdateBlocklistSpec::block_with_pn(&lid, &pn)),
    ];
    for (name, spec) in update_cases {
        let iq = spec.build_iq();
        assert!(spec.parse_response(&nd("iq", &[], C::None).as_node_ref()).is_ok());
        let id = format!("blocklist.update_build_{name}");
        cases.push(json!({"id": id, "op": "update_build", "query": query_json(&iq)}));
        checks.reg("blocklist.update_build", "blocklist.json", Some(&format!("blocklist.update_build_{name}")), "update blocklist InfoQuery matches oracle");
    }

    crate::common::write_fixture(dir, "blocklist.json", &json!({"cases": cases}));
}
