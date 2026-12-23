use serde_json::{json, Value};
use wacore::stanza::business::{
    BusinessNotification, BusinessNotificationError, BusinessNotificationType,
    BusinessSubscription, VerifiedLevel, VerifiedName,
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
fn oi64(o: &Option<i64>) -> String {
    match o { Some(n) => n.to_string(), None => "null".into() }
}

fn err_code(e: &BusinessNotificationError) -> &'static str {
    match e {
        BusinessNotificationError::UnexpectedTag(_) => "UnexpectedTag",
        BusinessNotificationError::UnexpectedType => "UnexpectedType",
        BusinessNotificationError::MissingFrom => "MissingFrom",
        BusinessNotificationError::TimestampOutOfRange(_) => "TimestampOutOfRange",
        _ => "Other",
    }
}
fn err_json(e: &BusinessNotificationError) -> Value {
    json!({"ok": false, "error": {"code": err_code(e), "message": e.to_string(), "debug": format!("{:?}", e)}})
}
fn ok_key(k: String) -> Value { json!({"ok": true, "key": k}) }

fn level_key(o: &Option<VerifiedLevel>) -> String {
    match o { Some(l) => l.as_str().to_string(), None => "null".into() }
}
fn vn_key(v: &VerifiedName) -> String {
    format!("{}|{}|{}|{}|{}", ostr(&v.name), ostr(&v.serial), ostr(&v.issuer), level_key(&v.verified_level), obytes(&v.certificate))
}
fn vn_opt_key(o: &Option<VerifiedName>) -> String {
    match o { Some(v) => vn_key(v), None => "null".into() }
}
fn sub_key(s: &BusinessSubscription) -> String {
    format!("{}~{}~{}~{}", s.id, s.status, oi64(&s.expiration_date), oi64(&s.creation_time))
}
fn notif_key(n: &BusinessNotification) -> String {
    let subs = n.subscriptions.iter().map(sub_key).collect::<Vec<_>>().join(";");
    format!("{}|{}|{}|{}|{}|{}|{}|{}|[{}]|[{}]|[{}]|{}|{}|{}",
        n.from, n.stanza_id, n.timestamp, n.notification_type.as_str(),
        format!("{:?}", n.notification_type), oj(&n.jid), ostr(&n.hash),
        vn_opt_key(&n.verified_name), n.product_ids.join(","), n.collection_ids.join(","), subs,
        n.is_business_removed(), n.is_verified_name_update(), n.is_profile_update())
}

// Hand-encoded certificate protobuf inputs. The extractor records the oracle
// decoding result for each shape.
fn pvar(mut x: u64) -> Vec<u8> {
    let mut v = Vec::new();
    loop {
        let mut b = (x & 0x7f) as u8;
        x >>= 7;
        if x != 0 { b |= 0x80; }
        v.push(b);
        if x == 0 { break; }
    }
    v
}
fn ptag(field: u64, wire: u64) -> Vec<u8> { pvar((field << 3) | wire) }
fn pld(field: u64, payload: &[u8]) -> Vec<u8> {
    let mut v = ptag(field, 2);
    v.extend(pvar(payload.len() as u64));
    v.extend_from_slice(payload);
    v
}
fn pvf(field: u64, val: u64) -> Vec<u8> {
    let mut v = ptag(field, 0);
    v.extend(pvar(val));
    v
}
fn cert_of(details: &[u8]) -> Vec<u8> { pld(1, details) }
fn details_full() -> Vec<u8> {
    let mut d = pvf(1, 42);
    d.extend(pld(2, b"Iss"));
    d.extend(pld(4, b"Acme"));
    d
}

fn vn_node(attrs: &[(&'static str, &str)], content: C) -> Node {
    nd("verified_name", attrs, content)
}
fn notif_node(attrs: &[(&'static str, &str)], children: Vec<Node>) -> Node {
    nd("notification", attrs, C::Nodes(children))
}
fn base_attrs() -> Vec<(&'static str, &'static str)> {
    vec![("type", "business"), ("from", "15551234567@s.whatsapp.net"), ("id", "123456"), ("t", "1700000000")]
}

pub fn gen(dir: &std::path::Path, checks: &mut Checks) {
    let mut cases: Vec<Value> = Vec::new();

    // business notification type wire table
    let mut wires: Vec<Value> = Vec::new();
    for s in ["remove_jid", "remove_hash", "verified_name_jid", "verified_name_hash", "profile", "profile_hash", "product", "collection", "subscriptions", "unknown", "bogus", "", "REMOVE_JID", "remove_jid "] {
        match BusinessNotificationType::try_from(s) {
            Ok(t) => wires.push(json!({"input": s, "wire": t.as_str(), "debug": format!("{:?}", t)})),
            Err(_) => wires.push(json!({"input": s, "wire": null, "debug": null})),
        }
    }
    cases.push(json!({"id": "businessnotif.type_wire_table", "op": "type_wire", "table": wires}));
    checks.reg("businessnotif.type_wire", "businessnotif.json", Some("businessnotif.type_wire_table"), "business notification type wire mapping matches oracle");

    // verified level table
    let mut levels: Vec<Value> = Vec::new();
    for s in ["unknown", "low", "high", "premium", "", "LOW", "high "] {
        let l = VerifiedLevel::from(s);
        levels.push(json!({"input": s, "wire": l.as_str(), "debug": format!("{:?}", l)}));
    }
    cases.push(json!({"id": "businessnotif.verified_level_table", "op": "verified_level", "table": levels}));
    checks.reg("businessnotif.verified_level", "businessnotif.json", Some("businessnotif.verified_level_table"), "verified level wire mapping matches oracle");

    // verified name parse
    let name_child_str = nd("name", &[], C::Str("Child Name".into()));
    let name_child_bytes = nd("name", &[], C::Bytes(vec![65]));
    let vn_cases: Vec<(String, Node)> = vec![
        ("attrs_all".into(), vn_node(&[("name", "Attr Name"), ("serial", "7"), ("issuer", "Iss Co"), ("verified_level", "high")], C::None)),
        ("attrs_name_serial".into(), vn_node(&[("name", "Attr Name"), ("serial", "7")], C::None)),
        ("child_name_string".into(), vn_node(&[], C::Nodes(vec![name_child_str.clone()]))),
        ("child_name_bytes".into(), vn_node(&[], C::Nodes(vec![name_child_bytes.clone()]))),
        ("child_name_first_bytes_second_string".into(), vn_node(&[], C::Nodes(vec![name_child_bytes.clone(), name_child_str.clone()]))),
        ("attr_name_over_child".into(), vn_node(&[("name", "Attr Wins")], C::Nodes(vec![name_child_str.clone()]))),
        ("level_low".into(), vn_node(&[("verified_level", "low")], C::None)),
        ("level_unknown_wire".into(), vn_node(&[("verified_level", "unknown")], C::None)),
        ("level_premium".into(), vn_node(&[("verified_level", "premium")], C::None)),
        ("level_absent".into(), vn_node(&[("name", "Plain")], C::None)),
        ("cert_arbitrary_bytes".into(), vn_node(&[], C::Bytes(vec![1, 2, 3]))),
        ("cert_string_content".into(), vn_node(&[("name", "Str")], C::Str("x".into()))),
        ("cert_nodes_content".into(), vn_node(&[("name", "Nodes")], C::Nodes(vec![nd("x", &[], C::None)]))),
        ("cert_empty_bytes".into(), vn_node(&[], C::Bytes(vec![]))),
        ("cert_valid_fill".into(), vn_node(&[], C::Bytes(cert_of(&details_full())))),
        ("cert_attr_precedence".into(), vn_node(&[("name", "Attr"), ("serial", "7")], C::Bytes(cert_of(&details_full())))),
        ("cert_bad_byte".into(), vn_node(&[], C::Bytes(vec![0xff]))),
        ("cert_details_bad_utf8".into(), {
            let mut d = pld(2, &[0xff, 0xfe]);
            d.extend(pld(4, b"Nm"));
            vn_node(&[], C::Bytes(cert_of(&d)))
        }),
        ("cert_serial_wrong_wire".into(), {
            let mut d = pld(1, b"zz");
            d.extend(pld(4, b"Nm"));
            vn_node(&[], C::Bytes(cert_of(&d)))
        }),
        ("cert_localized_garbage".into(), {
            let mut d = pld(8, &[0xff]);
            d.extend(pld(4, b"Nm"));
            vn_node(&[], C::Bytes(cert_of(&d)))
        }),
        ("cert_localized_ok".into(), {
            let mut d = pld(8, &pld(1, b"en"));
            d.extend(pld(4, b"Nm"));
            vn_node(&[], C::Bytes(cert_of(&d)))
        }),
        ("cert_serial_max".into(), {
            let mut d = pvf(1, u64::MAX);
            d.extend(pld(4, b"Nm"));
            vn_node(&[], C::Bytes(cert_of(&d)))
        }),
        ("cert_dup_serial_last".into(), {
            let mut d = pvf(1, 1);
            d.extend(pvf(1, 2));
            d.extend(pld(4, b"Nm"));
            vn_node(&[], C::Bytes(cert_of(&d)))
        }),
        ("cert_dup_details_empty_last".into(), {
            let mut c = cert_of(&details_full());
            c.extend(cert_of(&[]));
            vn_node(&[], C::Bytes(c))
        }),
        ("cert_group_skip".into(), {
            let mut c = ptag(50, 3);
            c.extend(ptag(50, 4));
            c.extend(cert_of(&details_full()));
            vn_node(&[], C::Bytes(c))
        }),
        ("cert_trailing_zero_in_details".into(), {
            let mut d = pld(4, b"Nm");
            d.push(0x00);
            vn_node(&[], C::Bytes(cert_of(&d)))
        }),
        ("cert_no_details_sig_only".into(), vn_node(&[], C::Bytes(pld(2, b"sig")))),
    ];
    for (name, node) in vn_cases {
        let v = VerifiedName::from_node(&node.as_node_ref());
        let id = format!("businessnotif.verified_name_{name}");
        cases.push(json!({"id": id, "op": "verified_name_parse", "node": node_json(&node), "expect": ok_key(vn_key(&v))}));
        checks.reg("businessnotif.verified_name_parse", "businessnotif.json", Some(&format!("businessnotif.verified_name_{name}")), "verified name parse matches oracle");
    }

    // business notification parse
    let remove = |attrs: &[(&'static str, &str)]| nd("remove", attrs, C::None);
    let profile = |attrs: &[(&'static str, &str)]| nd("profile", attrs, C::None);
    let vn_child = |attrs: &[(&'static str, &str)]| nd("verified_name", attrs, C::None);
    let product = |id_content: C| nd("product", &[], C::Nodes(vec![nd("id", &[], id_content)]));
    let collection = |attrs: &[(&'static str, &str)]| nd("collection", attrs, C::None);
    let catalog = |children: Vec<Node>| nd("product_catalog", &[], C::Nodes(children));
    let subs = |children: Vec<Node>| nd("subscriptions", &[], C::Nodes(children));
    let subscription = |attrs: &[(&'static str, &str)]| nd("subscription", attrs, C::None);

    let good_sub = subscription(&[("id", "premium_123"), ("status", "active"), ("subscription_end_time", "1800000000"), ("subscription_creation_time", "1700000000")]);

    let notif_cases: Vec<(String, Node)> = vec![
        ("wrong_tag".into(), nd("message", &[("type", "business"), ("from", "15551234567@s.whatsapp.net")], C::Nodes(vec![profile(&[])]))),
        ("wrong_type_absent".into(), notif_node(&[("from", "15551234567@s.whatsapp.net")], vec![profile(&[])])),
        ("wrong_type_other".into(), notif_node(&[("type", "devices"), ("from", "15551234567@s.whatsapp.net")], vec![profile(&[])])),
        ("wrong_type_case".into(), notif_node(&[("type", "Business"), ("from", "15551234567@s.whatsapp.net")], vec![profile(&[])])),
        ("missing_from".into(), notif_node(&[("type", "business")], vec![profile(&[])])),
        ("bad_from".into(), notif_node(&[("type", "business"), ("from", "notajid")], vec![profile(&[])])),
        ("unknown_server_from".into(), notif_node(&[("type", "business"), ("from", "111@unknownserver")], vec![profile(&[])])),
        ("no_id_t".into(), notif_node(&[("type", "business"), ("from", "15551234567@s.whatsapp.net")], vec![nd("ctwa_suggestion", &[], C::None)])),
        ("bad_t".into(), notif_node(&[("type", "business"), ("from", "15551234567@s.whatsapp.net"), ("id", "1"), ("t", "abc")], vec![profile(&[])])),
        ("plus_t".into(), notif_node(&[("type", "business"), ("from", "15551234567@s.whatsapp.net"), ("id", "1"), ("t", "+1000")], vec![profile(&[])])),
        ("t_max_i64".into(), notif_node(&[("type", "business"), ("from", "15551234567@s.whatsapp.net"), ("id", "1"), ("t", "9223372036854775807")], vec![profile(&[])])),
        ("t_over_i64".into(), notif_node(&[("type", "business"), ("from", "15551234567@s.whatsapp.net"), ("id", "1"), ("t", "9223372036854775808")], vec![profile(&[])])),
        ("t_over_u64".into(), notif_node(&[("type", "business"), ("from", "15551234567@s.whatsapp.net"), ("id", "1"), ("t", "18446744073709551616")], vec![profile(&[])])),
        ("empty_id".into(), notif_node(&[("type", "business"), ("from", "15551234567@s.whatsapp.net"), ("id", ""), ("t", "5")], vec![profile(&[])])),
        ("no_children_unknown".into(), notif_node(&base_attrs(), vec![])),
        ("bytes_content".into(), nd("notification", &base_attrs(), C::Bytes(vec![9]))),
        ("string_content".into(), nd("notification", &base_attrs(), C::Str("x".into()))),
        ("remove_jid".into(), notif_node(&base_attrs(), vec![remove(&[("jid", "15551234567@s.whatsapp.net")])])),
        ("remove_hash".into(), notif_node(&base_attrs(), vec![remove(&[("hash", "abc123hash")])])),
        ("remove_both".into(), notif_node(&base_attrs(), vec![remove(&[("jid", "15551234567@s.whatsapp.net"), ("hash", "abc123hash")])])),
        ("remove_bad_jid_with_hash".into(), notif_node(&base_attrs(), vec![remove(&[("jid", "notajid"), ("hash", "abc123hash")])])),
        ("remove_empty_fallthrough_profile".into(), notif_node(&base_attrs(), vec![remove(&[]), profile(&[("hash", "ph")])])),
        ("remove_empty_alone_unknown".into(), notif_node(&base_attrs(), vec![remove(&[])])),
        ("priority_remove_over_profile_order".into(), notif_node(&base_attrs(), vec![profile(&[("hash", "ph")]), remove(&[("jid", "15551234567@s.whatsapp.net")])])),
        ("first_remove_empty_no_fallthrough_to_second".into(), notif_node(&base_attrs(), vec![remove(&[]), remove(&[("jid", "15551234567@s.whatsapp.net")])])),
        ("verified_name_jid".into(), notif_node(&base_attrs(), vec![vn_child(&[("jid", "15551234567@s.whatsapp.net"), ("name", "Test Business"), ("serial", "12345")])])),
        ("verified_name_hash".into(), notif_node(&base_attrs(), vec![vn_child(&[("hash", "vnhash"), ("name", "Test Business")])])),
        ("verified_name_both".into(), notif_node(&base_attrs(), vec![vn_child(&[("jid", "15551234567@s.whatsapp.net"), ("hash", "vnhash")])])),
        ("verified_name_bad_jid_hash".into(), notif_node(&base_attrs(), vec![vn_child(&[("jid", "notajid"), ("hash", "vnhash")])])),
        ("verified_name_neither_fallthrough_profile".into(), notif_node(&base_attrs(), vec![vn_child(&[("name", "Dropped")]), profile(&[])])),
        ("verified_name_neither_alone".into(), notif_node(&base_attrs(), vec![vn_child(&[("name", "Dropped")])])),
        ("verified_name_cert_fill".into(), notif_node(&base_attrs(), vec![nd("verified_name", &[("jid", "15551234567@s.whatsapp.net")], C::Bytes(cert_of(&details_full())))])),
        ("verified_name_after_remove_empty".into(), notif_node(&base_attrs(), vec![remove(&[]), vn_child(&[("hash", "vnhash")])])),
        ("profile_plain".into(), notif_node(&base_attrs(), vec![profile(&[])])),
        ("profile_hash".into(), notif_node(&base_attrs(), vec![profile(&[("hash", "profile_hash_123")])])),
        ("profile_hash_empty".into(), notif_node(&base_attrs(), vec![profile(&[("hash", "")])])),
        ("profile_wins_over_subscriptions".into(), notif_node(&base_attrs(), vec![profile(&[]), subs(vec![good_sub.clone()])])),
        ("product_two".into(), notif_node(&base_attrs(), vec![catalog(vec![
            product(C::Str("product_1".into())),
            product(C::Str("product_2".into())),
        ])])),
        ("collection_two".into(), notif_node(&base_attrs(), vec![catalog(vec![
            collection(&[("id", "coll_1")]),
            collection(&[("id", "coll_2")]),
        ])])),
        ("product_and_collection".into(), notif_node(&base_attrs(), vec![catalog(vec![
            collection(&[("id", "coll_1")]),
            product(C::Str("product_1".into())),
        ])])),
        ("product_missing_id_collection".into(), notif_node(&base_attrs(), vec![catalog(vec![
            nd("product", &[], C::Nodes(vec![])),
            collection(&[("id", "coll_1")]),
        ])])),
        ("product_id_bytes".into(), notif_node(&base_attrs(), vec![catalog(vec![
            product(C::Bytes(vec![65])),
        ])])),
        ("product_id_empty_string".into(), notif_node(&base_attrs(), vec![catalog(vec![
            product(C::Str("".into())),
        ])])),
        ("product_id_first_wins".into(), notif_node(&base_attrs(), vec![catalog(vec![
            nd("product", &[], C::Nodes(vec![nd("id", &[], C::Str("first".into())), nd("id", &[], C::Str("second".into()))])),
        ])])),
        ("catalog_neither_subscriptions".into(), notif_node(&base_attrs(), vec![
            catalog(vec![nd("foo", &[], C::None)]),
            subs(vec![good_sub.clone()]),
        ])),
        ("catalog_bytes_content".into(), notif_node(&base_attrs(), vec![
            nd("product_catalog", &[], C::Bytes(vec![1, 2])),
            subs(vec![good_sub.clone()]),
        ])),
        ("subscriptions_full".into(), notif_node(&base_attrs(), vec![subs(vec![good_sub.clone()])])),
        ("subscriptions_missing_status_skip".into(), notif_node(&base_attrs(), vec![subs(vec![
            subscription(&[("id", "bad_1")]),
            good_sub.clone(),
        ])])),
        ("subscriptions_bad_times".into(), notif_node(&base_attrs(), vec![subs(vec![
            subscription(&[("id", "s1"), ("status", "active"), ("subscription_end_time", "abc"), ("subscription_creation_time", "99999999999999999999")]),
        ])])),
        ("subscriptions_end_over_i64".into(), notif_node(&base_attrs(), vec![subs(vec![
            subscription(&[("id", "s1"), ("status", "active"), ("subscription_end_time", "9223372036854775808")]),
        ])])),
        ("subscriptions_plus_end".into(), notif_node(&base_attrs(), vec![subs(vec![
            subscription(&[("id", "s1"), ("status", "active"), ("subscription_end_time", "+1800000000"), ("subscription_creation_time", "1700000000")]),
        ])])),
        ("subscriptions_empty_fallthrough".into(), notif_node(&base_attrs(), vec![subs(vec![])])),
        ("subscriptions_invalid_children_only".into(), notif_node(&base_attrs(), vec![subs(vec![
            subscription(&[("status", "active")]),
        ])])),
    ];
    for (name, node) in notif_cases {
        let expect = match BusinessNotification::try_parse(&node.as_node_ref()) {
            Ok(v) => ok_key(notif_key(&v)),
            Err(e) => err_json(&e),
        };
        let id = format!("businessnotif.notification_{name}");
        cases.push(json!({"id": id, "op": "notification_parse", "node": node_json(&node), "expect": expect}));
        checks.reg("businessnotif.notification_parse", "businessnotif.json", Some(&format!("businessnotif.notification_{name}")), "business notification parse matches oracle");
    }

    crate::common::write_fixture(dir, "businessnotif.json", &json!({"cases": cases}));
}
