use serde_json::{json, Value};
use std::time::Duration;
use wacore::iq::contacts::{
    ProfilePictureError, ProfilePictureLookup, ProfilePictureSpec, ProfilePictureType,
    SetProfilePictureSpec,
};
use wacore::iq::spec::IqSpec;
use wacore::request::IqError;
use wacore_binary::Node;
use crate::common::{hex, jid, nd, node_json, opt_jid, opt_str, Checks, C};
use crate::specs::query_json;

fn onull<T: std::fmt::Display>(o: &Option<T>) -> String {
    match o { Some(v) => v.to_string(), None => "null".into() }
}
fn lookup_key(l: &ProfilePictureLookup) -> String {
    let main = match l {
        ProfilePictureLookup::Found(p) => format!("Found|{}|{}|{}|{}", p.id, p.url, onull(&p.direct_path), onull(&p.hash)),
        ProfilePictureLookup::Unchanged => "Unchanged".into(),
        ProfilePictureLookup::NotFound => "NotFound".into(),
        ProfilePictureLookup::NotAuthorized => "NotAuthorized".into(),
        _ => "Other".into(),
    };
    let found_id = l.found().map(|p| p.id.clone()).unwrap_or_else(|| "null".into());
    let into_id = l.clone().into_found().map(|p| p.id).unwrap_or_else(|| "null".into());
    format!("{}|{}|{}|{}|{}|{}|{}", main, l.is_found(), l.is_unchanged(), l.is_not_found(), l.is_not_authorized(), found_id, into_id)
}
fn pp_code(e: &ProfilePictureError) -> &'static str {
    match e {
        ProfilePictureError::Rejection(_) => "Rejection",
        ProfilePictureError::Remote { .. } => "Remote",
        ProfilePictureError::ServerError => "ServerError",
        ProfilePictureError::NotAllowed => "NotAllowed",
        ProfilePictureError::MissingPicture => "MissingPicture",
        ProfilePictureError::MissingId => "MissingId",
        _ => "Other",
    }
}
fn pp_err_key(e: &ProfilePictureError) -> String {
    match e {
        ProfilePictureError::Rejection(IqError::ServerError { code, text, error_type, backoff }) =>
            format!("ERR|Rejection|ServerError|{}|{}|{}|{}", code, text, onull(error_type), onull(backoff)),
        _ => format!("ERR|{}|{}|{:?}", pp_code(e), e.to_string(), e),
    }
}
fn ok_key(k: String) -> Value { json!({"ok": true, "key": k}) }
fn err_key(k: String) -> Value { json!({"ok": false, "error_key": k}) }

fn pic(attrs: &[(&'static str, &str)]) -> Node { nd("picture", attrs, C::None) }
fn err_child(attrs: &[(&'static str, &str)]) -> Node { nd("error", attrs, C::None) }
fn iq_pic(children: Vec<Node>) -> Node { nd("iq", &[("type", "result")], C::Nodes(children)) }
fn spec_input(s: &ProfilePictureSpec) -> Value {
    json!({
        "jid": s.jid.to_string(),
        "type": s.picture_type.as_str(),
        "tc_token_hex": s.tc_token.as_ref().map(|b| hex(b)),
        "existing_id": opt_str(&s.existing_id),
        "common_gid": opt_jid(&s.common_gid),
        "invite": opt_str(&s.invite),
        "persona_id": opt_str(&s.persona_id),
        "is_community": s.is_community,
        "timeout_ms": s.timeout.map(|d| d.as_millis() as u64),
    })
}

pub fn gen(dir: &std::path::Path, checks: &mut Checks) {
    let mut cases: Vec<Value> = Vec::new();
    let target = jid("1234567890@s.whatsapp.net");
    let group = jid("120363024567890123@g.us");

    // picture type wire table
    let mut rows: Vec<Value> = Vec::new();
    for s in ["preview", "image", "full", "bogus", "", "PREVIEW", "preview "] {
        match ProfilePictureType::try_from(s) {
            Ok(t) => rows.push(json!({"input": s, "wire": t.as_str(), "debug": format!("{:?}", t)})),
            Err(_) => rows.push(json!({"input": s, "wire": null, "debug": null})),
        }
    }
    cases.push(json!({"id": "contacts.picture_type_wire_table", "op": "picture_type_wire", "table": rows}));
    checks.reg("contacts.picture_type_wire", "contacts.json", Some("contacts.picture_type_wire_table"), "profile picture type wire mapping matches oracle");

    // get build
    let build_cases: Vec<(String, ProfilePictureSpec)> = vec![
        ("preview_plain".into(), ProfilePictureSpec::preview(&target)),
        ("full_plain".into(), ProfilePictureSpec::full(&target)),
        ("new_with_existing".into(), ProfilePictureSpec::new(&target, ProfilePictureType::Preview).with_existing_id("9999")),
        ("with_common_gid".into(), ProfilePictureSpec::preview(&target).with_common_gid(jid("120363000000000001@g.us"))),
        ("with_invite_persona".into(), ProfilePictureSpec::full(&target).with_invite("invite-code").with_persona_id("persona-7")),
        ("with_tc_token".into(), ProfilePictureSpec::preview(&target).with_tc_token(vec![0xCA, 0xFE, 0xBA, 0xBE])),
        ("with_all_extras".into(), ProfilePictureSpec::preview(&target)
            .with_existing_id("curr-photo-id")
            .with_common_gid(jid("120363000000000002@g.us"))
            .with_invite("code-1")
            .with_persona_id("persona-9")
            .with_tc_token(vec![1, 2, 3])),
        ("community_plain".into(), ProfilePictureSpec::community(&group, ProfilePictureType::Preview)),
        ("community_existing".into(), ProfilePictureSpec::community(&group, ProfilePictureType::Full).with_existing_id("curr-photo-id")),
        ("community_ignores_extras".into(), ProfilePictureSpec::community(&group, ProfilePictureType::Full)
            .with_existing_id("comm-1")
            .with_common_gid(target.clone())
            .with_invite("code-x")
            .with_persona_id("persona-x")
            .with_tc_token(vec![9, 9])),
        ("community_flag_on_new".into(), ProfilePictureSpec::new(&group, ProfilePictureType::Preview).with_community(true)),
        ("timeout_20s".into(), ProfilePictureSpec::preview(&target).with_timeout(Duration::from_secs(20))),
        ("timeout_1250ms".into(), ProfilePictureSpec::preview(&target).with_timeout(Duration::from_millis(1250))),
        ("timeout_zero".into(), ProfilePictureSpec::preview(&target).with_timeout(Duration::from_millis(0))),
        ("full_existing_token".into(), ProfilePictureSpec::full(&target).with_existing_id("old-id").with_tc_token(vec![0xFF])),
    ];
    for (name, spec) in build_cases {
        let iq = spec.build_iq();
        let id = format!("contacts.get_build_{name}");
        cases.push(json!({"id": id, "op": "get_build", "input": spec_input(&spec), "query": query_json(&iq)}));
        checks.reg("contacts.get_build", "contacts.json", Some(&format!("contacts.get_build_{name}")), "profile picture fetch InfoQuery matches oracle");
    }

    // get parse
    let bare = nd("iq", &[("type", "result")], C::None);
    let parse_cases: Vec<(String, Option<&str>, bool, Node)> = vec![
        ("found_full".into(), None, false, iq_pic(vec![pic(&[("id", "123456789"), ("url", "https://example.com/pic.jpg"), ("direct_path", "/v/pic.jpg"), ("hash", "abc123")])])),
        ("found_no_optional".into(), None, false, iq_pic(vec![pic(&[("id", "123456789"), ("url", "https://example.com/pic.jpg")])])),
        ("found_empty_direct_path".into(), None, false, iq_pic(vec![pic(&[("id", "1"), ("url", "u"), ("direct_path", "")])])),
        ("found_hash_only".into(), None, false, iq_pic(vec![pic(&[("id", "1"), ("url", "u"), ("hash", "h9")])])),
        ("no_picture_no_existing".into(), None, false, bare.clone()),
        ("no_picture_existing".into(), Some("9999"), false, bare.clone()),
        ("pictures_wrapper_found".into(), None, false, iq_pic(vec![nd("pictures", &[], C::Nodes(vec![
            pic(&[("parent_group_jid", "120363024567890123@g.us"), ("id", "comm-pic-1"), ("type", "image"), ("url", "https://example.com/comm.jpg"), ("direct_path", "/v/comm.jpg")]),
        ]))])),
        ("pictures_without_picture_existing".into(), Some("9999"), false, iq_pic(vec![nd("pictures", &[], C::Nodes(vec![]))])),
        ("pictures_without_picture_no_existing".into(), None, false, iq_pic(vec![nd("pictures", &[], C::Nodes(vec![]))])),
        ("pictures_wins_over_direct".into(), None, false, iq_pic(vec![
            pic(&[("id", "direct-id"), ("url", "https://example.com/direct.jpg")]),
            nd("pictures", &[], C::Nodes(vec![pic(&[("id", "wrapped-id"), ("url", "https://example.com/wrapped.jpg")])])),
        ])),
        ("community_flag_direct_picture".into(), None, true, iq_pic(vec![pic(&[("id", "d1"), ("url", "u1")])])),
        ("error_404".into(), None, false, iq_pic(vec![nd("picture", &[], C::Nodes(vec![err_child(&[("code", "404"), ("text", "item-not-found")])]))])),
        ("error_401".into(), None, false, iq_pic(vec![nd("picture", &[], C::Nodes(vec![err_child(&[("code", "401"), ("text", "not-authorized")])]))])),
        ("error_403".into(), None, false, iq_pic(vec![nd("picture", &[], C::Nodes(vec![err_child(&[("code", "403"), ("text", "forbidden")])]))])),
        ("error_429_full".into(), None, false, iq_pic(vec![nd("picture", &[], C::Nodes(vec![err_child(&[("code", "429"), ("text", "rate-overlimit"), ("type", "wait"), ("backoff", "73")])]))])),
        ("error_429_defaults".into(), None, false, iq_pic(vec![nd("picture", &[], C::Nodes(vec![err_child(&[("code", "429")])]))])),
        ("error_429_bad_backoff".into(), None, false, iq_pic(vec![nd("picture", &[], C::Nodes(vec![err_child(&[("code", "429"), ("text", "slow down"), ("backoff", "abc")])]))])),
        ("error_429_overflow_backoff".into(), None, false, iq_pic(vec![nd("picture", &[], C::Nodes(vec![err_child(&[("code", "429"), ("backoff", "99999999999999999999999")])]))])),
        ("error_429_plus_backoff".into(), None, false, iq_pic(vec![nd("picture", &[], C::Nodes(vec![err_child(&[("code", "429"), ("text", "rate"), ("backoff", "+73")])]))])),
        ("error_500_remote".into(), None, false, iq_pic(vec![nd("picture", &[], C::Nodes(vec![err_child(&[("code", "500"), ("text", "boom")])]))])),
        ("error_418_no_text".into(), None, false, iq_pic(vec![nd("picture", &[], C::Nodes(vec![err_child(&[("code", "418")])]))])),
        ("error_no_code".into(), None, false, iq_pic(vec![nd("picture", &[], C::Nodes(vec![err_child(&[])]))])),
        ("error_empty_code".into(), None, false, iq_pic(vec![nd("picture", &[], C::Nodes(vec![err_child(&[("code", ""), ("text", "odd")])]))])),
        ("status_304_existing".into(), Some("9999"), false, iq_pic(vec![pic(&[("status", "304")])])),
        ("status_304_no_existing".into(), None, false, iq_pic(vec![pic(&[("status", "304")])])),
        ("status_204".into(), None, false, iq_pic(vec![pic(&[("status", "204")])])),
        ("status_500".into(), None, false, iq_pic(vec![pic(&[("status", "500")])])),
        ("status_405".into(), None, false, iq_pic(vec![pic(&[("status", "405")])])),
        ("status_other_fallthrough".into(), None, false, iq_pic(vec![pic(&[("status", "418"), ("id", "x1"), ("url", "u1")])])),
        ("status_empty_fallthrough".into(), None, false, iq_pic(vec![pic(&[("status", ""), ("id", "x1"), ("url", "u1")])])),
        ("error_wins_over_status".into(), None, false, iq_pic(vec![nd("picture", &[("status", "304")], C::Nodes(vec![err_child(&[("code", "404")])]))])),
        ("error_wins_over_id_url".into(), None, false, iq_pic(vec![nd("picture", &[("id", "x1"), ("url", "u1")], C::Nodes(vec![err_child(&[("code", "401")])]))])),
        ("status_wins_over_id_url".into(), None, false, iq_pic(vec![pic(&[("status", "204"), ("id", "x1"), ("url", "u1")])])),
        ("missing_id_no_existing".into(), None, false, iq_pic(vec![pic(&[("url", "u1")])])),
        ("missing_id_existing".into(), Some("9999"), false, iq_pic(vec![pic(&[("url", "u1")])])),
        ("missing_url_no_existing".into(), None, false, iq_pic(vec![pic(&[("id", "9999")])])),
        ("missing_url_existing".into(), Some("9999"), false, iq_pic(vec![pic(&[("id", "9999")])])),
        ("empty_id_url_found".into(), None, false, iq_pic(vec![pic(&[("id", ""), ("url", "")])])),
        ("bytes_picture_found".into(), None, false, iq_pic(vec![nd("picture", &[("id", "b1"), ("url", "u1")], C::Bytes(vec![7]))])),
        ("first_picture_wins".into(), None, false, iq_pic(vec![
            nd("picture", &[], C::Nodes(vec![err_child(&[("code", "404")])])),
            pic(&[("id", "second"), ("url", "u2")]),
        ])),
        ("error_after_other_child".into(), None, false, iq_pic(vec![nd("picture", &[("id", "x1"), ("url", "u1")], C::Nodes(vec![
            nd("foo", &[], C::None),
            err_child(&[("code", "403")]),
        ]))])),
    ];
    for (name, existing, community, node) in parse_cases {
        let mut spec = if community {
            ProfilePictureSpec::community(&group, ProfilePictureType::Full)
        } else {
            ProfilePictureSpec::preview(&target)
        };
        if let Some(id) = existing { spec = spec.with_existing_id(id); }
        let expect = match spec.parse_response(&node.as_node_ref()) {
            Ok(v) => ok_key(lookup_key(&v)),
            Err(e) => err_key(pp_err_key(&e)),
        };
        let id = format!("contacts.get_parse_{name}");
        cases.push(json!({"id": id, "op": "get_parse",
            "input": {"jid": spec.jid.to_string(), "type": spec.picture_type.as_str(), "existing_id": opt_str(&spec.existing_id), "is_community": spec.is_community},
            "node": node_json(&node), "expect": expect}));
        checks.reg("contacts.get_parse", "contacts.json", Some(&format!("contacts.get_parse_{name}")), "profile picture parse matches oracle");
    }

    // set build
    // The new_empty_bytes_group case builds the oracle value by struct fields.
    // The set_own and set_group constructors panic on empty bytes.
    let set_builds: Vec<(String, &str, Option<String>, Option<Vec<u8>>, SetProfilePictureSpec)> = vec![
        ("new_own_bytes".into(), "new", None, Some(vec![0xFF, 0xD8, 0xFF]), SetProfilePictureSpec { target: None, image_data: Some(vec![0xFF, 0xD8, 0xFF]) }),
        ("new_group_bytes".into(), "new", Some("123456789@g.us".into()), Some(vec![0x89, 0x50, 0x4E]), SetProfilePictureSpec { target: Some(jid("123456789@g.us")), image_data: Some(vec![0x89, 0x50, 0x4E]) }),
        ("new_empty_bytes_group".into(), "new", Some("123456789@g.us".into()), Some(vec![]), SetProfilePictureSpec { target: Some(jid("123456789@g.us")), image_data: Some(vec![]) }),
        ("for_own_nonempty".into(), "for_own", None, Some(vec![1, 2, 3]), SetProfilePictureSpec::for_own(vec![1, 2, 3])),
        ("for_own_empty".into(), "for_own", None, Some(vec![]), SetProfilePictureSpec::for_own(vec![])),
        ("remove_own".into(), "remove_own", None, None, SetProfilePictureSpec::remove_own()),
        ("for_group_nonempty".into(), "for_group", Some("123456789@g.us".into()), Some(vec![1, 2, 3]), SetProfilePictureSpec::for_group(&jid("123456789@g.us"), vec![1, 2, 3])),
        ("for_group_empty".into(), "for_group", Some("123456789@g.us".into()), Some(vec![]), SetProfilePictureSpec::for_group(&jid("123456789@g.us"), vec![])),
        ("remove_group".into(), "remove_group", Some("123456789@g.us".into()), None, SetProfilePictureSpec::remove_group(&jid("123456789@g.us"))),
    ];
    for (name, via, target_s, image, spec) in set_builds {
        let iq = spec.build_iq();
        let id = format!("contacts.set_build_{name}");
        cases.push(json!({"id": id, "op": "set_build",
            "input": {"via": via, "target": target_s, "image_hex": image.as_ref().map(|b| hex(b))},
            "query": query_json(&iq)}));
        checks.reg("contacts.set_build", "contacts.json", Some(&format!("contacts.set_build_{name}")), "set profile picture InfoQuery matches oracle");
    }

    // set parse
    let set_parse_cases: Vec<(String, bool, Node)> = vec![
        ("set_ok".into(), true, iq_pic(vec![pic(&[("id", "987654321")])])),
        ("set_missing_picture".into(), true, bare.clone()),
        ("set_missing_id".into(), true, iq_pic(vec![pic(&[])])),
        ("set_empty_id".into(), true, iq_pic(vec![pic(&[("id", "")])])),
        ("remove_with_id".into(), false, iq_pic(vec![pic(&[("id", "removed-id")])])),
        ("remove_no_picture".into(), false, bare.clone()),
        ("remove_picture_no_id".into(), false, iq_pic(vec![pic(&[])])),
    ];
    for (name, present, node) in set_parse_cases {
        let spec = if present {
            SetProfilePictureSpec::set_own(vec![0xFF, 0xD8])
        } else {
            SetProfilePictureSpec::remove_own()
        };
        let expect = match spec.parse_response(&node.as_node_ref()) {
            Ok(v) => ok_key(v.id),
            Err(e) => err_key(pp_err_key(&e)),
        };
        let id = format!("contacts.set_parse_{name}");
        cases.push(json!({"id": id, "op": "set_parse", "image_present": present, "node": node_json(&node), "expect": expect}));
        checks.reg("contacts.set_parse", "contacts.json", Some(&format!("contacts.set_parse_{name}")), "set profile picture parse matches oracle");
    }

    crate::common::write_fixture(dir, "contacts.json", &json!({"cases": cases}));
}
