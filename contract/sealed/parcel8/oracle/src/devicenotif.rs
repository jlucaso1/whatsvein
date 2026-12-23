use serde_json::{json, Value};
use std::str::FromStr;
use wacore::protocol::ProtocolNode;
use wacore::stanza::devices::{
    DeviceElement, DeviceNotification, DeviceNotificationError, DeviceNotificationType,
    DeviceOperation, KeyIndexInfo,
};
use wacore_binary::{Jid, Node};
use crate::common::{hex, nd, node_json, Checks, C};

fn ostr(o: &Option<String>) -> String {
    match o { Some(s) => s.clone(), None => "null".into() }
}
fn oj(o: &Option<Jid>) -> String {
    match o { Some(j) => j.to_string(), None => "null".into() }
}
fn obytes(o: &Option<Vec<u8>>) -> String {
    match o { Some(b) => hex(b), None => "null".into() }
}
fn ou32o(o: &Option<u32>) -> String {
    match o { Some(n) => n.to_string(), None => "null".into() }
}

fn err_code(e: &DeviceNotificationError) -> &'static str {
    match e {
        DeviceNotificationError::Structure(_) => "Structure",
        DeviceNotificationError::UnexpectedTag { .. } => "UnexpectedTag",
        DeviceNotificationError::MissingKeyIndexTimestamp => "MissingKeyIndexTimestamp",
        DeviceNotificationError::KeyIndexTimestampOverflow(_) => "KeyIndexTimestampOverflow",
        DeviceNotificationError::MissingDeviceJid => "MissingDeviceJid",
        DeviceNotificationError::KeyIndexOverflow(_) => "KeyIndexOverflow",
        DeviceNotificationError::DeviceIdMismatch { .. } => "DeviceIdMismatch",
        DeviceNotificationError::UnknownOperation(_) => "UnknownOperation",
        DeviceNotificationError::MissingRemoveTimestamp => "MissingRemoveTimestamp",
        DeviceNotificationError::WrongType => "WrongType",
        DeviceNotificationError::MissingFrom => "MissingFrom",
        DeviceNotificationError::TimestampOverflow(_) => "TimestampOverflow",
        DeviceNotificationError::MissingOperation => "MissingOperation",
        _ => "Other",
    }
}
fn err_json(e: &DeviceNotificationError) -> Value {
    json!({"ok": false, "error": {"code": err_code(e), "message": e.to_string(), "debug": format!("{:?}", e)}})
}
fn ok_key(k: String) -> Value { json!({"ok": true, "key": k}) }

fn kil_key(k: &KeyIndexInfo) -> String {
    format!("{}|{}", k.timestamp, obytes(&k.signed_bytes))
}
fn device_key(d: &DeviceElement) -> String {
    format!("{}|{}|{}|{}", d.jid, ou32o(&d.key_index), oj(&d.lid), d.device_id())
}
fn op_key(op: &DeviceOperation) -> String {
    let devices = op.devices.iter().map(device_key).collect::<Vec<_>>().join(";");
    let ids = op.device_ids().iter().map(|n| n.to_string()).collect::<Vec<_>>().join(",");
    let kil = match &op.key_index { Some(k) => kil_key(k), None => "null".into() };
    format!("{}|{}|[{}]|{}|[{}]", op.operation_type.as_str(), ostr(&op.contact_hash), devices, kil, ids)
}
fn notif_key(n: &DeviceNotification) -> String {
    let mapping = match n.lid_pn_mapping() {
        Some((lid, pn)) => format!("{}|{}", lid, pn),
        None => "null".into(),
    };
    format!("{}|{}|{}|{}|{}|{}|{}", n.from, oj(&n.lid_user), n.stanza_id, n.timestamp, op_key(&n.operation), n.user(), mapping)
}

fn kil_node(ts: Option<&str>, content: C) -> Node {
    let mut attrs: Vec<(&'static str, &str)> = Vec::new();
    if let Some(v) = ts { attrs.push(("ts", v)); }
    nd("key-index-list", &attrs, content)
}
fn dev_node(attrs: &[(&'static str, &str)]) -> Node { nd("device", attrs, C::None) }
fn op_node(tag: &'static str, attrs: &[(&'static str, &str)], children: Vec<Node>) -> Node {
    nd(tag, attrs, C::Nodes(children))
}
fn notif_node(attrs: &[(&'static str, &str)], children: Vec<Node>) -> Node {
    nd("notification", attrs, C::Nodes(children))
}

pub fn gen(dir: &std::path::Path, checks: &mut Checks) {
    let mut cases: Vec<Value> = Vec::new();

    // type wire table
    let mut wires: Vec<Value> = Vec::new();
    for s in ["add", "remove", "update", "invalid", "", "ADD", "add "] {
        match DeviceNotificationType::try_from(s) {
            Ok(t) => wires.push(json!({"input": s, "wire": t.as_str(), "debug": format!("{:?}", t)})),
            Err(_) => wires.push(json!({"input": s, "wire": null, "debug": null})),
        }
    }
    cases.push(json!({"id": "devicenotif.type_wire_table", "op": "type_wire", "table": wires}));
    checks.reg("devicenotif.type_wire", "devicenotif.json", Some("devicenotif.type_wire_table"), "device notification type wire mapping matches oracle");

    // key index parse
    let kil_cases: Vec<(String, Node)> = vec![
        ("bytes".into(), kil_node(Some("1769296600"), C::Bytes(vec![1, 2, 3]))),
        ("no_content".into(), kil_node(Some("999"), C::None)),
        ("empty_bytes".into(), kil_node(Some("999"), C::Bytes(vec![]))),
        ("string_content".into(), kil_node(Some("999"), C::Str("signed".into()))),
        ("nodes_content".into(), kil_node(Some("999"), C::Nodes(vec![nd("x", &[], C::None)]))),
        ("plus_ts".into(), kil_node(Some("+42"), C::None)),
        ("zero_ts".into(), kil_node(Some("0"), C::None)),
        ("max_i64".into(), kil_node(Some("9223372036854775807"), C::None)),
        ("over_i64".into(), kil_node(Some("9223372036854775808"), C::None)),
        ("missing_ts".into(), kil_node(None, C::None)),
        ("bad_ts".into(), kil_node(Some("abc"), C::None)),
        ("empty_ts".into(), kil_node(Some(""), C::None)),
        ("negative_ts".into(), kil_node(Some("-1"), C::None)),
        ("over_u64_ts".into(), kil_node(Some("18446744073709551616"), C::None)),
        ("wrong_tag".into(), nd("key-index", &[("ts", "1")], C::None)),
    ];
    for (name, node) in kil_cases {
        let expect = match KeyIndexInfo::try_from_node_ref(&node.as_node_ref()) {
            Ok(v) => ok_key(kil_key(&v)),
            Err(e) => err_json(&e),
        };
        let id = format!("devicenotif.key_index_{name}");
        cases.push(json!({"id": id, "op": "key_index_parse", "node": node_json(&node), "expect": expect}));
        checks.reg("devicenotif.key_index_parse", "devicenotif.json", Some(&format!("devicenotif.key_index_{name}")), "key index list parse matches oracle");
    }

    // key index build
    let kil_builds: Vec<(String, i64, Option<Vec<u8>>)> = vec![
        ("none_bytes".into(), 1769296600, None),
        ("bytes".into(), 999, Some(vec![1, 2, 3])),
        ("empty_bytes".into(), 999, Some(vec![])),
        ("zero_ts".into(), 0, None),
        ("negative_ts".into(), -5, Some(vec![1, 2])),
        ("max_i64".into(), 9223372036854775807, None),
    ];
    for (name, ts, bytes) in kil_builds {
        let info = KeyIndexInfo { timestamp: ts, signed_bytes: bytes.clone() };
        let built = info.into_node();
        let id = format!("devicenotif.key_index_build_{name}");
        cases.push(json!({"id": id, "op": "key_index_build",
            "input": {"timestamp": ts, "signed_bytes_hex": bytes.as_ref().map(|b| hex(b))},
            "expect": node_json(&built)}));
        checks.reg("devicenotif.key_index_build", "devicenotif.json", Some(&format!("devicenotif.key_index_build_{name}")), "key index list build matches oracle");
    }

    // device element parse
    let dev_cases: Vec<(String, Node)> = vec![
        ("plain".into(), dev_node(&[("jid", "185169143189667:75@lid")])),
        ("all_fields".into(), dev_node(&[("jid", "15551234567:64@s.whatsapp.net"), ("key-index", "5"), ("lid", "100000000000001:64@lid")])),
        ("key_index_zero".into(), dev_node(&[("jid", "15551234567:64@s.whatsapp.net"), ("key-index", "0")])),
        ("key_index_bad".into(), dev_node(&[("jid", "15551234567:64@s.whatsapp.net"), ("key-index", "abc")])),
        ("key_index_plus".into(), dev_node(&[("jid", "15551234567:64@s.whatsapp.net"), ("key-index", "+7")])),
        ("key_index_max".into(), dev_node(&[("jid", "15551234567:64@s.whatsapp.net"), ("key-index", "4294967295")])),
        ("key_index_over_u32".into(), dev_node(&[("jid", "15551234567:64@s.whatsapp.net"), ("key-index", "4294967296")])),
        ("key_index_over_u64".into(), dev_node(&[("jid", "15551234567:64@s.whatsapp.net"), ("key-index", "99999999999999999999999")])),
        ("lid_bad".into(), dev_node(&[("jid", "15551234567:64@s.whatsapp.net"), ("lid", "notajid")])),
        ("lid_no_device".into(), dev_node(&[("jid", "15551234567:64@s.whatsapp.net"), ("lid", "100000000000001@lid")])),
        ("mismatch".into(), dev_node(&[("jid", "15551234567:64@s.whatsapp.net"), ("lid", "100000000000001:99@lid")])),
        ("missing_jid".into(), dev_node(&[("key-index", "1")])),
        ("bad_jid".into(), dev_node(&[("jid", "notajid")])),
        ("unknown_server_jid".into(), dev_node(&[("jid", "111@unknownserver")])),
        ("wrong_tag".into(), nd("devicex", &[("jid", "11111@lid")], C::None)),
        ("overflow_before_mismatch".into(), dev_node(&[("jid", "15551234567:64@s.whatsapp.net"), ("key-index", "4294967296"), ("lid", "100000000000001:99@lid")])),
        ("jid_no_device".into(), dev_node(&[("jid", "11111@lid")])),
    ];
    for (name, node) in dev_cases {
        let expect = match DeviceElement::try_from_node_ref(&node.as_node_ref()) {
            Ok(v) => ok_key(device_key(&v)),
            Err(e) => err_json(&e),
        };
        let id = format!("devicenotif.device_{name}");
        cases.push(json!({"id": id, "op": "device_parse", "node": node_json(&node), "expect": expect}));
        checks.reg("devicenotif.device_parse", "devicenotif.json", Some(&format!("devicenotif.device_{name}")), "device element parse matches oracle");
    }

    // device element build
    let dev_builds: Vec<(String, &str, Option<u32>, Option<&str>)> = vec![
        ("minimal".into(), "185169143189667:75@lid", None, None),
        ("all_fields".into(), "15551234567:64@s.whatsapp.net", Some(5), Some("100000000000001:64@lid")),
        ("key_only".into(), "15551234567:64@s.whatsapp.net", Some(0), None),
        ("lid_only".into(), "185169143189667:75@lid", None, Some("100000000000002:75@lid")),
    ];
    for (name, jid_s, key_index, lid_s) in dev_builds {
        let el = DeviceElement {
            jid: Jid::from_str(jid_s).unwrap(),
            key_index,
            lid: lid_s.map(|s| Jid::from_str(s).unwrap()),
        };
        let built = el.into_node();
        let id = format!("devicenotif.device_build_{name}");
        cases.push(json!({"id": id, "op": "device_build",
            "input": {"jid": jid_s, "key_index": key_index, "lid": lid_s},
            "expect": node_json(&built)}));
        checks.reg("devicenotif.device_build", "devicenotif.json", Some(&format!("devicenotif.device_build_{name}")), "device element build matches oracle");
    }

    // operation parse
    let good_dev = || dev_node(&[("jid", "15551234567:64@s.whatsapp.net")]);
    let op_cases: Vec<(String, Node)> = vec![
        ("add_ok".into(), op_node("add", &[], vec![good_dev(), kil_node(Some("999"), C::Bytes(vec![1, 2, 3]))])),
        ("remove_ok".into(), op_node("remove", &[], vec![dev_node(&[("jid", "185169143189667:75@lid")]), kil_node(Some("1769296600"), C::None)])),
        ("add_ts_zero".into(), op_node("add", &[], vec![good_dev(), kil_node(Some("0"), C::None)])),
        ("update_ok".into(), op_node("update", &[("hash", "contact_hash_value")], vec![])),
        ("update_empty_hash".into(), op_node("update", &[("hash", "")], vec![])),
        ("add_hash_ignored".into(), op_node("add", &[("hash", "IGNORED")], vec![good_dev(), kil_node(Some("999"), C::None)])),
        ("unknown_tag".into(), op_node("rename", &[], vec![])),
        ("add_missing_kil".into(), op_node("add", &[], vec![good_dev()])),
        ("add_empty".into(), op_node("add", &[], vec![])),
        ("remove_ts_zero".into(), op_node("remove", &[], vec![good_dev(), kil_node(Some("0"), C::None)])),
        ("remove_ts_zero_no_device".into(), op_node("remove", &[], vec![kil_node(Some("0"), C::None)])),
        ("add_missing_device".into(), op_node("add", &[], vec![kil_node(Some("999"), C::None)])),
        ("add_kil_missing_ts".into(), op_node("add", &[], vec![good_dev(), kil_node(None, C::None)])),
        ("add_kil_over_i64".into(), op_node("add", &[], vec![good_dev(), kil_node(Some("9223372036854775808"), C::None)])),
        ("remove_device_bad".into(), op_node("remove", &[], vec![dev_node(&[("key-index", "1")]), kil_node(Some("5"), C::None)])),
        ("update_missing_hash".into(), op_node("update", &[], vec![])),
        ("bytes_content".into(), nd("add", &[], C::Bytes(vec![9]))),
    ];
    for (name, node) in op_cases {
        let expect = match DeviceOperation::try_from_child(&node.as_node_ref()) {
            Ok(v) => ok_key(op_key(&v)),
            Err(e) => err_json(&e),
        };
        let id = format!("devicenotif.operation_{name}");
        cases.push(json!({"id": id, "op": "operation_parse", "node": node_json(&node), "expect": expect}));
        checks.reg("devicenotif.operation_parse", "devicenotif.json", Some(&format!("devicenotif.operation_{name}")), "device operation parse matches oracle");
    }

    // notification parse
    let upd = || op_node("update", &[("hash", "H1")], vec![]);
    let add_node = |device_jid: &'static str, ts: &'static str| {
        op_node("add", &[], vec![dev_node(&[("jid", device_jid)]), kil_node(Some(ts), C::None)])
    };
    let remove_node = |device_jid: &'static str, ts: &'static str| {
        op_node("remove", &[], vec![dev_node(&[("jid", device_jid)]), kil_node(Some(ts), C::None)])
    };
    let notif_cases: Vec<(String, Node)> = vec![
        ("remove_ok".into(), notif_node(&[("type", "devices"), ("from", "185169143189667@lid"), ("id", "511477682"), ("t", "1769296817")],
            vec![remove_node("185169143189667:75@lid", "1769296600")])),
        ("add_ok".into(), notif_node(&[("type", "devices"), ("from", "15551234567@s.whatsapp.net"), ("lid", "100000000000001@lid"), ("id", "123"), ("t", "1000")],
            vec![op_node("add", &[], vec![
                dev_node(&[("jid", "15551234567:64@s.whatsapp.net"), ("key-index", "5")]),
                kil_node(Some("999"), C::Bytes(vec![1, 2, 3])),
            ])])),
        ("update_ok".into(), notif_node(&[("type", "devices"), ("from", "15551234567@s.whatsapp.net"), ("id", "456"), ("t", "2000")], vec![upd()])),
        ("wrong_tag".into(), nd("message", &[("type", "devices"), ("from", "15551234567@s.whatsapp.net")], C::Nodes(vec![upd()]))),
        ("wrong_type_absent".into(), notif_node(&[("from", "15551234567@s.whatsapp.net")], vec![upd()])),
        ("wrong_type_other".into(), notif_node(&[("type", "business"), ("from", "15551234567@s.whatsapp.net")], vec![upd()])),
        ("missing_from".into(), notif_node(&[("type", "devices")], vec![upd()])),
        ("bad_from".into(), notif_node(&[("type", "devices"), ("from", "notajid")], vec![upd()])),
        ("bad_lid_attr".into(), notif_node(&[("type", "devices"), ("from", "15551234567@s.whatsapp.net"), ("lid", "notajid"), ("id", "1"), ("t", "7")], vec![upd()])),
        ("no_id".into(), notif_node(&[("type", "devices"), ("from", "15551234567@s.whatsapp.net"), ("t", "1000")], vec![upd()])),
        ("no_t".into(), notif_node(&[("type", "devices"), ("from", "15551234567@s.whatsapp.net"), ("id", "1")], vec![upd()])),
        ("bad_t".into(), notif_node(&[("type", "devices"), ("from", "15551234567@s.whatsapp.net"), ("id", "1"), ("t", "abc")], vec![upd()])),
        ("plus_t".into(), notif_node(&[("type", "devices"), ("from", "15551234567@s.whatsapp.net"), ("id", "1"), ("t", "+1000")], vec![upd()])),
        ("t_over_i64".into(), notif_node(&[("type", "devices"), ("from", "15551234567@s.whatsapp.net"), ("id", "1"), ("t", "9223372036854775808")], vec![upd()])),
        ("t_over_u64".into(), notif_node(&[("type", "devices"), ("from", "15551234567@s.whatsapp.net"), ("id", "1"), ("t", "18446744073709551616")], vec![upd()])),
        ("no_operation".into(), notif_node(&[("type", "devices"), ("from", "15551234567@s.whatsapp.net"), ("id", "123"), ("t", "1000")], vec![])),
        ("unknown_child_only".into(), notif_node(&[("type", "devices"), ("from", "15551234567@s.whatsapp.net")], vec![nd("foo", &[], C::None)])),
        ("string_content".into(), nd("notification", &[("type", "devices"), ("from", "15551234567@s.whatsapp.net")], C::Str("x".into()))),
        ("priority_remove".into(), notif_node(&[("type", "devices"), ("from", "15551234567@s.whatsapp.net"), ("id", "9"), ("t", "9")],
            vec![add_node("15551234567:64@s.whatsapp.net", "999"), remove_node("15551234567:75@s.whatsapp.net", "888")])),
        ("priority_add_over_update".into(), notif_node(&[("type", "devices"), ("from", "15551234567@s.whatsapp.net"), ("id", "9"), ("t", "9")],
            vec![upd(), add_node("15551234567:64@s.whatsapp.net", "999")])),
        ("priority_all_three".into(), notif_node(&[("type", "devices"), ("from", "15551234567@s.whatsapp.net"), ("id", "9"), ("t", "9")],
            vec![upd(), add_node("15551234567:64@s.whatsapp.net", "999"), remove_node("15551234567:75@s.whatsapp.net", "888")])),
        ("remove_invalid_no_fallthrough".into(), notif_node(&[("type", "devices"), ("from", "15551234567@s.whatsapp.net"), ("id", "9"), ("t", "9")],
            vec![op_node("remove", &[], vec![dev_node(&[("jid", "15551234567:75@s.whatsapp.net")])]), add_node("15551234567:64@s.whatsapp.net", "999")])),
        ("first_remove_wins".into(), notif_node(&[("type", "devices"), ("from", "15551234567@s.whatsapp.net"), ("id", "9"), ("t", "9")],
            vec![remove_node("15551234567:71@s.whatsapp.net", "111"), remove_node("15551234567:72@s.whatsapp.net", "222")])),
        ("mapping_from_lid".into(), notif_node(&[("type", "devices"), ("from", "185169143189667@lid"), ("lid", "185169143189667@lid"), ("id", "1"), ("t", "1")], vec![upd()])),
        ("mapping_lid_user_pn".into(), notif_node(&[("type", "devices"), ("from", "15551234567@s.whatsapp.net"), ("lid", "1666000000000000@s.whatsapp.net"), ("id", "1"), ("t", "1")], vec![upd()])),
        ("mapping_hosted_from".into(), notif_node(&[("type", "devices"), ("from", "15551234567@hosted"), ("lid", "100000000000001@lid"), ("id", "1"), ("t", "1")], vec![upd()])),
        ("mapping_hosted_lid_from".into(), notif_node(&[("type", "devices"), ("from", "100000000000001@hosted.lid"), ("lid", "100000000000001@lid"), ("id", "1"), ("t", "1")], vec![upd()])),
        ("mapping_hosted_lid_attr".into(), notif_node(&[("type", "devices"), ("from", "15551234567@s.whatsapp.net"), ("lid", "100000000000001@hosted.lid"), ("id", "1"), ("t", "1")], vec![upd()])),
    ];
    for (name, node) in notif_cases {
        let expect = match DeviceNotification::try_parse(&node.as_node_ref()) {
            Ok(v) => ok_key(notif_key(&v)),
            Err(e) => err_json(&e),
        };
        let id = format!("devicenotif.notification_{name}");
        cases.push(json!({"id": id, "op": "notification_parse", "node": node_json(&node), "expect": expect}));
        checks.reg("devicenotif.notification_parse", "devicenotif.json", Some(&format!("devicenotif.notification_{name}")), "device notification parse matches oracle");
    }

    crate::common::write_fixture(dir, "devicenotif.json", &json!({"cases": cases}));
}
