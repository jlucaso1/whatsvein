use serde_json::{json, Value};
use wacore::stanza::receipt::{collect_simple_message_ids, downgrade_for_feature_incapable, parse_participants, should_send_delivery_receipt};
use wacore::types::message::{MessageCategory, MessageInfo, MessageSource};
use wacore::types::presence::ReceiptType;
use wacore_binary::{JidExt, MessageId};
use crate::common::{jid, nd, node_json, C};

fn user_json(u: &wacore::stanza::receipt::ReceiptUser) -> Value {
    json!({
        "jid": u.jid.to_string(),
        "timestamp": u.timestamp,
        "type": u.r#type.as_ref().map(|v| v.to_string()),
        "participant_pn": u.participant_pn.as_ref().map(|j| j.to_string()),
        "participant_username": u.participant_username.as_ref().map(|v| v.to_string()),
    })
}

pub fn gen(dir: &std::path::Path, checks: &mut crate::common::Checks) {
    let mut cases: Vec<Value> = Vec::new();

    // participants parse
    let parses: Vec<(String, wacore_binary::Node)> = vec![
        ("by_message".into(), nd("participants", &[("message_id", "REAL-MSG-ID")], C::Nodes(vec![
            nd("user", &[("jid", "11111@s.whatsapp.net"), ("t", "1700000001"), ("type", "delivery")], C::None),
            nd("user", &[("jid", "22222@s.whatsapp.net"), ("type", "read"), ("participant_pn", "33333@s.whatsapp.net"), ("participant_username", "ann")], C::None),
            nd("user", &[("t", "5")], C::None),
            nd("notuser", &[("jid", "44444@s.whatsapp.net")], C::None),
        ]))),
        ("by_type".into(), nd("participants", &[("key", "AGG-KEY")], C::Nodes(vec![
            nd("user", &[("jid", "11111@s.whatsapp.net"), ("t", "1700000002")], C::None),
        ]))),
        ("bytes_content".into(), nd("participants", &[("message_id", "M1")], C::Bytes(vec![1, 2]))),
        ("bad_pn".into(), nd("participants", &[], C::Nodes(vec![
            nd("user", &[("jid", "11111@lid"), ("participant_pn", "notajid")], C::None),
        ]))),
        ("empty".into(), nd("participants", &[], C::None)),
    ];
    for (name, node) in parses {
        let node_ref = node.as_node_ref();
        let (message_id, key, users) = parse_participants(&node_ref);
        cases.push(json!({"id": format!("receipt.participants_{name}"), "op": "participants", "node": node_json(&node),
            "expect": {"message_id": message_id.as_ref().map(|v| v.to_string()), "key": key.as_ref().map(|v| v.to_string()),
                       "users": users.iter().map(user_json).collect::<Vec<_>>()}}));
        checks.reg("receipt.participants", "receipt.json", Some(&format!("receipt.participants_{name}")), "receipt participants parse matches oracle");
    }

    // simple message ids
    let id_cases: Vec<(String, wacore_binary::Node, &str, bool)> = vec![
        ("with_list".into(), nd("receipt", &[], C::Nodes(vec![nd("list", &[], C::Nodes(vec![
            nd("item", &[("id", "MSG-A")], C::None),
            nd("item", &[("id", "MSG-B")], C::None),
            nd("item", &[], C::None),
            nd("other", &[("id", "MSG-X")], C::None),
        ]))])), "STANZA-Z", false),
        ("without_list".into(), nd("receipt", &[], C::None), "SOLO", false),
        ("view_server_ids".into(), nd("receipt", &[], C::Nodes(vec![nd("list", &[], C::Nodes(vec![
            nd("item", &[("server_id", "100"), ("id", "IGNORED")], C::None),
            nd("item", &[("server_id", "101")], C::None),
        ]))])), "STANZA-V", true),
        ("view_no_server_ids".into(), nd("receipt", &[], C::Nodes(vec![nd("list", &[], C::Nodes(vec![
            nd("item", &[("id", "5")], C::None),
        ]))])), "STANZA-V", true),
    ];
    for (name, node, stanza_id, is_view) in id_cases {
        let ids = collect_simple_message_ids(&node.as_node_ref(), MessageId::from(stanza_id), is_view);
        cases.push(json!({"id": format!("receipt.simple_ids_{name}"), "op": "simple_ids", "node": node_json(&node),
            "stanza_id": stanza_id, "is_view": is_view,
            "expect": ids.iter().map(|i| i.as_str().to_string()).collect::<Vec<_>>() }));
        checks.reg("receipt.simple_ids", "receipt.json", Some(&format!("receipt.simple_ids_{name}")), "simple receipt message ids match oracle");
    }

    // should_send_delivery_receipt: candidate-formula cross-check in extractor
    let info_case = |name: &str, id: &str, chat: &str, category_peer: bool, is_from_me: bool, recipient_present: bool, is_group: bool| -> Value {
        let chat_jid = jid(chat);
        let info = MessageInfo {
            id: MessageId::from(id),
            source: MessageSource {
                chat: chat_jid.clone(),
                sender: jid("12345@s.whatsapp.net"),
                is_from_me,
                is_group,
                recipient: if recipient_present { Some(jid("1666@s.whatsapp.net")) } else { None },
                ..Default::default()
            },
            category: if category_peer { MessageCategory::Peer } else { MessageCategory::Empty },
            ..Default::default()
        };
        let expect = should_send_delivery_receipt(&info);
        let self_fanout = is_from_me && recipient_present && !is_group && !chat_jid.is_group() && !chat_jid.is_status_broadcast() && !chat_jid.is_newsletter();
        let formula = !(id.is_empty() || chat_jid.user.as_str() == "status" || chat_jid.is_newsletter())
            && (category_peer || !is_from_me || self_fanout);
        assert_eq!(expect, formula, "candidate formula must cross-check oracle for case {name}");
        json!({"id": format!("receipt.should_send_{name}"), "op": "should_send",
            "input": {"id": id, "chat": chat, "category_peer": category_peer, "is_from_me": is_from_me,
                      "recipient_present": recipient_present, "is_group": is_group},
            "expect": expect})
    };
    let mut send_cases: Vec<Value> = Vec::new();
    send_cases.push(info_case("empty_id", "", "12345@s.whatsapp.net", false, false, false, false));
    send_cases.push(info_case("status_broadcast", "MSG1", "status@broadcast", false, false, false, true));
    send_cases.push(info_case("newsletter", "NL1", "120363173003902460@newsletter", false, false, false, false));
    send_cases.push(info_case("own_non_peer", "OWN1", "12345@s.whatsapp.net", false, true, false, false));
    send_cases.push(info_case("peer_self_synced", "OWN2", "12345@s.whatsapp.net", true, true, false, false));
    send_cases.push(info_case("self_fanout", "OWN3", "1666@s.whatsapp.net", false, true, true, false));
    send_cases.push(info_case("own_status_recipient", "OWN4", "status@broadcast", false, true, true, false));
    send_cases.push(info_case("own_group_recipient", "OWN5", "120363000000000001@g.us", false, true, true, true));
    send_cases.push(info_case("incoming_dm", "IN1", "12345@s.whatsapp.net", false, false, false, false));
    send_cases.push(info_case("incoming_group", "IN2", "120363000000000001@g.us", false, false, false, true));
    send_cases.push(info_case("fanout_newsletter_chat", "OWN6", "120363173003902460@newsletter", false, true, true, false));
    cases.extend(send_cases);
    for case in &cases {
        if case["op"] == "should_send" {
            checks.reg("receipt.should_send", "receipt.json", Some(case["id"].as_str().unwrap()), "delivery receipt decision matches oracle");
        }
    }

    // downgrade table: every variant against matching error node and plain node
    let err_node = nd("receipt", &[], C::Nodes(vec![nd("error", &[("reason", "lid"), ("type", "feature-incapable")], C::None)]));
    let plain_node = nd("receipt", &[], C::None);
    let variants = [
        ReceiptType::Delivered, ReceiptType::Sent, ReceiptType::Sender, ReceiptType::Retry,
        ReceiptType::EncRekeyRetry, ReceiptType::Read, ReceiptType::ReadSelf, ReceiptType::Played,
        ReceiptType::PlayedSelf, ReceiptType::ServerError, ReceiptType::Inactive, ReceiptType::PeerMsg,
        ReceiptType::HistorySync, ReceiptType::Other("something-new".into()),
    ];
    let mut downgrades: Vec<Value> = Vec::new();
    for v in &variants {
        let with_err = downgrade_for_feature_incapable(&err_node.as_node_ref(), v.clone());
        let plain = downgrade_for_feature_incapable(&plain_node.as_node_ref(), v.clone());
        downgrades.push(json!({"parsed_wire": v.as_wire_str(), "parsed_debug": format!("{:?}", v),
            "with_error_wire": with_err.as_wire_str(), "with_error_debug": format!("{:?}", with_err),
            "plain_wire": plain.as_wire_str()}));
    }
    cases.push(json!({"id": "receipt.downgrade_table", "op": "downgrade",
        "error_node": node_json(&err_node), "plain_node": node_json(&plain_node), "table": downgrades}));
    checks.reg("receipt.downgrade", "receipt.json", Some("receipt.downgrade_table"), "feature-incapable downgrade matches oracle");

    // receipt type wire table
    let mut wires: Vec<Value> = Vec::new();
    for s in ["", "delivery", "sent", "sender", "retry", "enc_rekey_retry", "read", "read-self", "played", "played-self", "server-error", "inactive", "peer_msg", "hist_sync", "bogus", "DELIVERY"] {
        let t = ReceiptType::parse(s);
        wires.push(json!({"input": s, "wire": t.as_wire_str(), "debug": format!("{:?}", t)}));
    }
    let other_delivery = ReceiptType::Other("delivery".into());
    wires.push(json!({"input": "<other_delivery>", "wire": other_delivery.as_wire_str(), "debug": format!("{:?}", other_delivery)}));
    cases.push(json!({"id": "receipt.type_wire_table", "op": "type_wire", "table": wires}));
    checks.reg("receipt.type_wire", "receipt.json", Some("receipt.type_wire_table"), "receipt type wire mapping matches oracle");

    crate::common::write_fixture(dir, "receipt.json", &json!({"cases": cases}));
}
