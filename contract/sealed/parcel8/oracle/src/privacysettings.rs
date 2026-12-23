use serde_json::{json, Value};
use wacore::iq::privacy::{
    DisallowedListAction, DisallowedListUpdate, DisallowedListUserEntry, PrivacyCategory,
    PrivacySettingsParseError, PrivacySettingsResponse, PrivacySettingsSpec, PrivacySetting,
    PrivacyValue, SetDefaultDisappearingModeSpec, SetPrivacySettingSpec,
};
use wacore::iq::spec::IqSpec;
use wacore_binary::Node;
use crate::common::{jid, nd, node_json, opt_jid, opt_str, Checks, C};
use crate::specs::query_json;

fn err_code(e: &PrivacySettingsParseError) -> &'static str {
    match e {
        PrivacySettingsParseError::Node(_) => "Node",
        PrivacySettingsParseError::MissingCategoryName => "MissingCategoryName",
        PrivacySettingsParseError::MissingCategoryValue => "MissingCategoryValue",
        _ => "Other",
    }
}
fn err_json(e: &PrivacySettingsParseError) -> Value {
    json!({"ok": false, "error": {"code": err_code(e), "message": e.to_string(), "debug": format!("{:?}", e)}})
}
fn ok_key(k: String) -> Value { json!({"ok": true, "key": k}) }

fn setting_key(s: &PrivacySetting) -> String {
    format!("{}={}", s.category.as_str(), s.value.as_str())
}
fn settings_key(r: &PrivacySettingsResponse) -> String {
    let parts: Vec<String> = r.settings.iter().map(setting_key).collect();
    format!("[{}]", parts.join(";"))
}

fn cat_node(name: Option<&str>, value: Option<&str>) -> Node {
    let mut attrs: Vec<(&'static str, &str)> = Vec::new();
    if let Some(n) = name { attrs.push(("name", n)); }
    if let Some(v) = value { attrs.push(("value", v)); }
    nd("category", &attrs, C::None)
}
fn iq_with(children: Vec<Node>) -> Node {
    nd("iq", &[("type", "result")], C::Nodes(children))
}
fn privacy_iq(children: Vec<Node>) -> Node {
    iq_with(vec![nd("privacy", &[], C::Nodes(children))])
}

pub fn gen(dir: &std::path::Path, checks: &mut Checks) {
    let mut cases: Vec<Value> = Vec::new();

    // category wire table
    let mut rows: Vec<Value> = Vec::new();
    for s in ["last", "online", "profile", "status", "groupadd", "readreceipts", "calladd", "messages", "defense", "unknown", "", "LAST", "last "] {
        let c = PrivacyCategory::from(s);
        rows.push(json!({"input": s, "wire": c.as_str(), "debug": format!("{:?}", c)}));
    }
    cases.push(json!({"id": "privacy.category_wire_table", "op": "category_wire", "table": rows}));
    checks.reg("privacy.category_wire", "privacy.json", Some("privacy.category_wire_table"), "privacy category wire mapping matches oracle");

    // value wire table
    let mut rows: Vec<Value> = Vec::new();
    for s in ["all", "contacts", "none", "contact_blacklist", "match_last_seen", "known", "off", "on_standard", "unknown", "", "ALL", "all "] {
        let v = PrivacyValue::from(s);
        rows.push(json!({"input": s, "wire": v.as_str(), "debug": format!("{:?}", v)}));
    }
    cases.push(json!({"id": "privacy.value_wire_table", "op": "value_wire", "table": rows}));
    checks.reg("privacy.value_wire", "privacy.json", Some("privacy.value_wire_table"), "privacy value wire mapping matches oracle");

    // disallowed list action wire table
    let mut rows: Vec<Value> = Vec::new();
    for s in ["add", "remove", "bogus", "", "ADD", "add "] {
        match DisallowedListAction::try_from(s) {
            Ok(a) => rows.push(json!({"input": s, "wire": a.as_str(), "debug": format!("{:?}", a)})),
            Err(_) => rows.push(json!({"input": s, "wire": null, "debug": null})),
        }
    }
    cases.push(json!({"id": "privacy.disallowed_action_wire_table", "op": "disallowed_action_wire", "table": rows, "default_wire": DisallowedListAction::default().as_str()}));
    checks.reg("privacy.disallowed_action_wire", "privacy.json", Some("privacy.disallowed_action_wire_table"), "disallowed list action wire mapping matches oracle");

    // category value validation table
    let cats = [
        PrivacyCategory::Last, PrivacyCategory::Online, PrivacyCategory::Profile,
        PrivacyCategory::Status, PrivacyCategory::GroupAdd, PrivacyCategory::ReadReceipts,
        PrivacyCategory::CallAdd, PrivacyCategory::Messages, PrivacyCategory::DefenseMode,
        PrivacyCategory::Other("future_cat".into()),
    ];
    let vals = [
        PrivacyValue::All, PrivacyValue::Contacts, PrivacyValue::None,
        PrivacyValue::ContactBlacklist, PrivacyValue::MatchLastSeen, PrivacyValue::Known,
        PrivacyValue::Off, PrivacyValue::OnStandard, PrivacyValue::Other("future_val".into()),
    ];
    let mut rows: Vec<Value> = Vec::new();
    for c in &cats {
        for v in &vals {
            rows.push(json!({"category": c.as_str(), "value": v.as_str(), "expect": c.is_valid_value(v)}));
        }
    }
    cases.push(json!({"id": "privacy.category_valid_table", "op": "category_valid", "table": rows}));
    checks.reg("privacy.category_valid", "privacy.json", Some("privacy.category_valid_table"), "privacy category value validation matches oracle");

    // supports disallowed list table
    let mut rows: Vec<Value> = Vec::new();
    for c in &cats {
        rows.push(json!({"input": c.as_str(), "expect": c.supports_disallowed_list()}));
    }
    cases.push(json!({"id": "privacy.supports_disallowed_table", "op": "supports_disallowed", "table": rows}));
    checks.reg("privacy.supports_disallowed", "privacy.json", Some("privacy.supports_disallowed_table"), "privacy disallowed list support matches oracle");

    // settings fetch build
    {
        let spec = PrivacySettingsSpec::new();
        let iq = spec.build_iq();
        cases.push(json!({"id": "privacy.settings_build_plain", "op": "settings_build", "query": query_json(&iq)}));
        checks.reg("privacy.settings_build", "privacy.json", Some("privacy.settings_build_plain"), "privacy settings fetch InfoQuery matches oracle");
    }

    // settings fetch parse
    let parse_cases: Vec<(String, Node)> = vec![
        ("three".into(), privacy_iq(vec![
            cat_node(Some("last"), Some("all")),
            cat_node(Some("profile"), Some("contacts")),
            cat_node(Some("status"), Some("none")),
        ])),
        ("all_nine".into(), privacy_iq(vec![
            cat_node(Some("last"), Some("all")),
            cat_node(Some("online"), Some("match_last_seen")),
            cat_node(Some("profile"), Some("contact_blacklist")),
            cat_node(Some("status"), Some("contacts")),
            cat_node(Some("groupadd"), Some("contacts")),
            cat_node(Some("readreceipts"), Some("none")),
            cat_node(Some("calladd"), Some("known")),
            cat_node(Some("messages"), Some("contacts")),
            cat_node(Some("defense"), Some("off")),
        ])),
        ("missing_privacy".into(), nd("iq", &[("type", "result")], C::None)),
        ("empty_privacy_no_content".into(), iq_with(vec![nd("privacy", &[], C::None)])),
        ("empty_privacy_nodes".into(), privacy_iq(vec![])),
        ("unknown_child_ignored".into(), privacy_iq(vec![
            nd("unexpected", &[], C::None),
            cat_node(Some("last"), Some("all")),
        ])),
        ("unknown_name_value".into(), privacy_iq(vec![
            cat_node(Some("brand_new"), Some("brand_new_value")),
        ])),
        ("empty_name_value".into(), privacy_iq(vec![
            cat_node(Some(""), Some("")),
        ])),
        ("missing_name".into(), privacy_iq(vec![cat_node(None, Some("all"))])),
        ("missing_value".into(), privacy_iq(vec![cat_node(Some("last"), None)])),
        ("good_then_bad".into(), privacy_iq(vec![
            cat_node(Some("last"), Some("all")),
            cat_node(Some("status"), None),
        ])),
        ("second_bad_name_first".into(), privacy_iq(vec![
            cat_node(Some("last"), Some("all")),
            cat_node(None, Some("none")),
        ])),
        ("privacy_bytes_content".into(), iq_with(vec![nd("privacy", &[], C::Bytes(vec![1, 2]))])),
        ("privacy_string_content".into(), iq_with(vec![nd("privacy", &[], C::Str("x".into()))])),
        ("duplicate_categories".into(), privacy_iq(vec![
            cat_node(Some("last"), Some("all")),
            cat_node(Some("last"), Some("none")),
        ])),
        ("bytes_response".into(), nd("iq", &[("type", "result")], C::Bytes(vec![9]))),
    ];
    for (name, node) in parse_cases {
        let spec = PrivacySettingsSpec::new();
        let expect = match spec.parse_response(&node.as_node_ref()) {
            Ok(v) => ok_key(settings_key(&v)),
            Err(e) => err_json(&e),
        };
        let id = format!("privacy.settings_parse_{name}");
        cases.push(json!({"id": id, "op": "settings_parse", "node": node_json(&node), "expect": expect}));
        checks.reg("privacy.settings_parse", "privacy.json", Some(&format!("privacy.settings_parse_{name}")), "privacy settings parse matches oracle");
    }

    // settings get helpers
    let get_cases: Vec<(String, Vec<(&str, &str)>, &str)> = vec![
        ("first_match".into(), vec![("last", "all"), ("profile", "contacts")], "last"),
        ("second_match".into(), vec![("last", "all"), ("profile", "contacts")], "profile"),
        ("absent_named".into(), vec![("last", "all")], "online"),
        ("absent_empty".into(), vec![], "last"),
        ("duplicate_first".into(), vec![("last", "all"), ("last", "none")], "last"),
        ("other_match".into(), vec![("future_cat", "future_val")], "future_cat"),
        ("other_absent".into(), vec![("future_cat", "future_val")], "other_cat"),
        ("cross_other".into(), vec![("last", "future_val")], "last"),
    ];
    for (name, pairs, query_wire) in get_cases {
        let resp = PrivacySettingsResponse {
            settings: pairs.iter().map(|(c, v)| PrivacySetting {
                category: PrivacyCategory::from(*c),
                value: PrivacyValue::from(*v),
            }).collect(),
        };
        let q = PrivacyCategory::from(query_wire);
        let got = resp.get(&q).map(setting_key);
        let val = resp.get_value(&q).map(|v| v.as_str().to_string());
        let id = format!("privacy.settings_get_{name}");
        cases.push(json!({
            "id": id, "op": "settings_get",
            "settings": pairs.iter().map(|(c, v)| json!([c, v])).collect::<Vec<_>>(),
            "query": query_wire,
            "expect_setting": got,
            "expect_value": val,
        }));
        checks.reg("privacy.settings_get", "privacy.json", Some(&format!("privacy.settings_get_{name}")), "privacy settings get matches oracle");
    }

    // set privacy build
    let entry = |action: DisallowedListAction, j: &str, pn: Option<&str>| DisallowedListUserEntry {
        action, jid: jid(j), pn_jid: pn.map(jid),
    };
    let set_cases: Vec<(String, SetPrivacySettingSpec)> = vec![
        ("simple".into(), SetPrivacySettingSpec::new(PrivacyCategory::Last, PrivacyValue::Contacts)),
        ("online_match".into(), SetPrivacySettingSpec::new(PrivacyCategory::Online, PrivacyValue::MatchLastSeen)),
        ("force_blacklist_pair".into(), SetPrivacySettingSpec::new(PrivacyCategory::Other("custom".into()), PrivacyValue::Other("custom_val".into()))),
        ("invalid_pair_kept".into(), SetPrivacySettingSpec::new(PrivacyCategory::ReadReceipts, PrivacyValue::Contacts)),
        ("with_list".into(), SetPrivacySettingSpec::with_disallowed_list(PrivacyCategory::Profile, DisallowedListUpdate {
            dhash: "abc123".into(),
            users: vec![
                entry(DisallowedListAction::Add, "100000000000001@lid", Some("15550001111@s.whatsapp.net")),
                entry(DisallowedListAction::Remove, "100000000000002@lid", None),
            ],
        })),
        ("with_list_empty_users".into(), SetPrivacySettingSpec::with_disallowed_list(PrivacyCategory::Last, DisallowedListUpdate {
            dhash: "emptyhash".into(), users: vec![],
        })),
        ("with_list_unsupported_kept".into(), SetPrivacySettingSpec::with_disallowed_list(PrivacyCategory::ReadReceipts, DisallowedListUpdate {
            dhash: "h".into(),
            users: vec![entry(DisallowedListAction::Add, "100000000000003@lid", None)],
        })),
        ("with_list_empty_dhash".into(), SetPrivacySettingSpec::with_disallowed_list(PrivacyCategory::Status, DisallowedListUpdate {
            dhash: "".into(),
            users: vec![entry(DisallowedListAction::Remove, "100000000000004@lid", Some("15550002222@s.whatsapp.net"))],
        })),
    ];
    for (name, spec) in set_cases {
        let iq = spec.build_iq();
        let input = json!({
            "category": spec.category.as_str(),
            "value": spec.value.as_str(),
            "disallowed": spec.disallowed_list.as_ref().map(|u| json!({
                "dhash": u.dhash,
                "users": u.users.iter().map(|e| json!({
                    "action": e.action.as_str(),
                    "jid": e.jid.to_string(),
                    "pn_jid": opt_jid(&e.pn_jid),
                })).collect::<Vec<_>>(),
            })),
            "via_with_list": spec.disallowed_list.is_some(),
        });
        let id = format!("privacy.set_build_{name}");
        cases.push(json!({"id": id, "op": "set_build", "input": input, "query": query_json(&iq)}));
        checks.reg("privacy.set_build", "privacy.json", Some(&format!("privacy.set_build_{name}")), "set privacy InfoQuery matches oracle");
    }

    // set privacy parse
    let set_parse_cases: Vec<(String, Node)> = vec![
        ("with_dhash".into(), privacy_iq(vec![
            nd("category", &[("name", "last"), ("value", "contact_blacklist"), ("dhash", "updated_hash_456")], C::None),
        ])),
        ("without_dhash".into(), privacy_iq(vec![
            cat_node(Some("online"), Some("match_last_seen")),
        ])),
        ("bare_iq".into(), nd("iq", &[("type", "result")], C::None)),
        ("empty_privacy".into(), iq_with(vec![nd("privacy", &[], C::None)])),
        ("category_no_attrs".into(), privacy_iq(vec![nd("category", &[], C::None)])),
        ("second_category_ignored".into(), privacy_iq(vec![
            nd("category", &[("dhash", "first_hash")], C::None),
            nd("category", &[("dhash", "second_hash")], C::None),
        ])),
        ("empty_dhash".into(), privacy_iq(vec![
            nd("category", &[("dhash", "")], C::None),
        ])),
        ("bytes_response".into(), nd("iq", &[("type", "result")], C::Bytes(vec![3]))),
    ];
    for (name, node) in set_parse_cases {
        let spec = SetPrivacySettingSpec::new(PrivacyCategory::Last, PrivacyValue::All);
        let res = spec.parse_response(&node.as_node_ref()).unwrap();
        let id = format!("privacy.set_parse_{name}");
        cases.push(json!({"id": id, "op": "set_parse", "node": node_json(&node), "expect": {"dhash": opt_str(&res.dhash)}}));
        checks.reg("privacy.set_parse", "privacy.json", Some(&format!("privacy.set_parse_{name}")), "set privacy parse matches oracle");
    }

    // default disappearing mode build
    for (name, duration) in [("zero", 0u32), ("week", 604800u32), ("max", u32::MAX)] {
        let spec = SetDefaultDisappearingModeSpec::new(duration);
        let iq = spec.build_iq();
        assert!(spec.parse_response(&nd("iq", &[], C::None).as_node_ref()).is_ok());
        let id = format!("privacy.disappearing_build_{name}");
        cases.push(json!({"id": id, "op": "disappearing_build", "duration": duration, "query": query_json(&iq)}));
        checks.reg("privacy.disappearing_build", "privacy.json", Some(&format!("privacy.disappearing_build_{name}")), "default disappearing mode InfoQuery matches oracle");
    }

    crate::common::write_fixture(dir, "privacy.json", &json!({"cases": cases}));
}
