use serde_json::{json, Value};
use wacore::iq::newsletter::{MyAddOnsSpec, NewsletterParseError};
use wacore::iq::spec::IqSpec;
use crate::common::{hex, jid, nd, unhex, C};
use crate::specs::query_json;

const NL: &str = "120363000000000001@newsletter";
const HASH1: &str = "2e090fda1d75dab720e00f72f5b06d88020d56c637d25a5d64529b51faeb6acf";
const HASH2: &str = "ea53ff01672231aa49905b2a74164330b2a006d6f731d1227171fd92d3779322";

fn err_json(e: &NewsletterParseError) -> Value {
    let code = match e {
        NewsletterParseError::Missing(_) => "Missing",
        NewsletterParseError::InvalidJid(_) => "InvalidJid",
        NewsletterParseError::InvalidInteger { .. } => "InvalidInteger",
        NewsletterParseError::InvalidVoteHash => "InvalidVoteHash",
        _ => "Other",
    };
    json!({"code": code, "message": e.to_string(), "debug": format!("{:?}", e)})
}

fn vote(bytes: Vec<u8>) -> wacore_binary::Node {
    nd("vote", &[], C::Bytes(bytes))
}

fn votes(t: &str, hashes: &[&str]) -> wacore_binary::Node {
    nd("votes", &[("t", t)], C::Nodes(hashes.iter().map(|h| vote(unhex(h))).collect()))
}

fn message(server_id: &str, children: Vec<wacore_binary::Node>) -> wacore_binary::Node {
    nd("message", &[("server_id", server_id)], C::Nodes(children))
}

fn response(groups: Vec<wacore_binary::Node>) -> wacore_binary::Node {
    nd("iq", &[("type", "result")], C::Nodes(vec![nd("my_addons", &[], C::Nodes(groups))]))
}

fn group(jid_value: &str, messages: Vec<wacore_binary::Node>) -> wacore_binary::Node {
    nd("messages", &[("jid", jid_value)], C::Nodes(messages))
}

pub fn gen(dir: &std::path::Path, checks: &mut crate::common::Checks) {
    let mut cases: Vec<Value> = Vec::new();
    let nl = jid(NL);

    // build
    {
        let spec = MyAddOnsSpec::new(&nl, 25);
        cases.push(json!({"id": "newsletter.build", "op": "build", "jid": NL, "limit": 25, "query": query_json(&spec.build_iq())}));
        checks.reg("newsletter.build", "newsletter.json", Some("newsletter.build"), "my addons InfoQuery matches oracle");
    }

    let reaction = || nd("reaction", &[("code", "👍"), ("t", "1773519000")], C::None);
    let parses: Vec<(String, wacore_binary::Node, String)> = vec![
        ("full".into(), response(vec![group(NL, vec![
            message("777", vec![reaction(), votes("1773519100", &[HASH1, HASH2])]),
            message("778", vec![]),
        ])]), NL.into()),
        ("other_channel_skipped".into(), response(vec![
            group("999@newsletter", vec![message("777", vec![reaction(), votes("1", &[])])]),
            group(NL, vec![message("779", vec![votes("1773519200", &[HASH2])])]),
        ]), NL.into()),
        ("vote_removed".into(), response(vec![group(NL, vec![message("780", vec![votes("1773519300", &[])])])]), NL.into()),
        ("missing_my_addons".into(), nd("iq", &[("type", "result")], C::None), NL.into()),
        ("bad_channel_jid".into(), response(vec![group("notajid", vec![])]), NL.into()),
        ("missing_channel_jid".into(), response(vec![nd("messages", &[], C::Nodes(vec![]))]), NL.into()),
        ("missing_server_id".into(), response(vec![group(NL, vec![nd("message", &[], C::Nodes(vec![]))])]), NL.into()),
        ("bad_server_id".into(), response(vec![group(NL, vec![message("abc", vec![])])]), NL.into()),
        ("reaction_missing_code".into(), response(vec![group(NL, vec![message("1", vec![nd("reaction", &[("t", "5")], C::None)])])]), NL.into()),
        ("reaction_bad_t".into(), response(vec![group(NL, vec![message("1", vec![nd("reaction", &[("code", "x"), ("t", "NaN")], C::None)])])]), NL.into()),
        ("votes_missing_t".into(), response(vec![group(NL, vec![message("1", vec![nd("votes", &[], C::Nodes(vec![]))])])]), NL.into()),
        ("vote_short".into(), response(vec![group(NL, vec![message("1", vec![nd("votes", &[("t", "9")], C::Nodes(vec![vote(vec![1, 2, 3])]))])])]), NL.into()),
        ("vote_string_content".into(), response(vec![group(NL, vec![message("1", vec![nd("votes", &[("t", "9")], C::Nodes(vec![nd("vote", &[], C::Str("x".into()))]))])])]), NL.into()),
        ("device_channel_skipped".into(), response(vec![group("120363000000000001:3@newsletter", vec![message("1", vec![])])]), NL.into()),
    ];
    for (name, node, spec_jid) in parses {
        let spec = MyAddOnsSpec::new(&jid(&spec_jid), 25);
        let expect = match spec.parse_response(&node.as_node_ref()) {
            Ok(items) => json!({"ok": true, "items": items.iter().map(|it| json!({
                "server_id": it.server_id,
                "reaction": it.reaction.as_ref().map(|r| json!({"code": r.code, "timestamp": r.timestamp})),
                "poll_vote": it.poll_vote.as_ref().map(|v| json!({"timestamp": v.timestamp, "option_hashes": v.option_hashes.iter().map(|h| hex(h)).collect::<Vec<_>>()})),
            })).collect::<Vec<_>>()}),
            Err(e) => json!({"ok": false, "error": err_json(&e)}),
        };
        cases.push(json!({"id": format!("newsletter.parse_{name}"), "op": "parse", "spec_jid": spec_jid, "node": crate::common::node_json(&node), "expect": expect}));
        checks.reg("newsletter.parse", "newsletter.json", Some(&format!("newsletter.parse_{name}")), "my addons parse matches oracle");
    }

    crate::common::write_fixture(dir, "newsletter.json", &json!({"cases": cases}));
}
