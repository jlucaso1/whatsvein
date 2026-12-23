use serde_json::{json, Value};
use wacore::protocol::ProtocolNode;
use wacore::stanza::message::MessageStanza;
use crate::common::{nd, node_json, opt_jid, opt_str, C};

fn stanza_json(s: &MessageStanza) -> Value {
    json!({
        "from": s.from.to_string(),
        "to": opt_jid(&s.to),
        "id": s.id.to_string(),
        "timestamp": s.timestamp.to_string(),
        "msg_type": s.msg_type.to_string(),
        "sender_lid": opt_jid(&s.sender_lid),
        "participant": opt_jid(&s.participant),
        "participant_pn": opt_jid(&s.participant_pn),
        "addressing_mode": opt_str(&s.addressing_mode.clone().map(|v| v.to_string())),
        "notify": opt_str(&s.notify.clone().map(|v| v.to_string())),
    })
}

pub fn gen(dir: &std::path::Path, checks: &mut crate::common::Checks) {
    let mut cases: Vec<Value> = Vec::new();
    let parses: Vec<(String, wacore_binary::Node)> = vec![
        ("full".into(), nd("message", &[("from", "1555@s.whatsapp.net"), ("to", "1666@s.whatsapp.net"), ("id", "M1"), ("t", "1700000000"), ("type", "media"), ("sender_lid", "999@lid"), ("participant", "120363000000000001@g.us"), ("participant_pn", "1555777@s.whatsapp.net"), ("addressing_mode", "lid"), ("notify", "Ann")], C::None)),
        ("minimal".into(), nd("message", &[("from", "1555@s.whatsapp.net"), ("id", "M1"), ("t", "1")], C::None)),
        ("wrong_tag".into(), nd("foo", &[("from", "1555@s.whatsapp.net"), ("id", "M1"), ("t", "1")], C::None)),
        ("missing_from".into(), nd("message", &[("id", "M1"), ("t", "1")], C::None)),
        ("bad_from".into(), nd("message", &[("from", "notajid"), ("id", "M1"), ("t", "1")], C::None)),
        ("missing_id".into(), nd("message", &[("from", "1555@s.whatsapp.net"), ("t", "1")], C::None)),
        ("missing_t".into(), nd("message", &[("from", "1555@s.whatsapp.net"), ("id", "M1")], C::None)),
        ("bad_optionals".into(), nd("message", &[("from", "1555@s.whatsapp.net"), ("to", "notajid"), ("id", "M1"), ("t", "1"), ("sender_lid", "junk"), ("participant", "junk2"), ("participant_pn", "junk3")], C::None)),
        ("empty_type".into(), nd("message", &[("from", "1555@s.whatsapp.net"), ("id", "M1"), ("t", "1"), ("type", "")], C::None)),
    ];
    for (name, node) in parses {
        let expect = match MessageStanza::try_from_node(&node) {
            Ok(v) => json!({"ok": true, "stanza": stanza_json(&v)}),
            Err(e) => json!({"ok": false, "error": {"message": e.to_string(), "debug": format!("{:?}", e)}}),
        };
        cases.push(json!({"id": format!("message_stanza.parse_{name}"), "op": "parse", "node": node_json(&node), "expect": expect}));
        checks.reg("message_stanza.parse", "message_stanza.json", Some(&format!("message_stanza.parse_{name}")), "message stanza parse matches oracle");
    }
    // build from a parsed full stanza back to node
    {
        let node = nd("message", &[("from", "1555@s.whatsapp.net"), ("to", "1666@s.whatsapp.net"), ("id", "M1"), ("t", "1700000000"), ("type", "media"), ("sender_lid", "999@lid"), ("addressing_mode", "lid")], C::None);
        let v = MessageStanza::try_from_node(&node).unwrap();
        let back = v.into_node();
        cases.push(json!({"id": "message_stanza.build_full", "op": "build", "input_node": node_json(&node), "expect": node_json(&back)}));
        checks.reg("message_stanza.build", "message_stanza.json", Some("message_stanza.build_full"), "message stanza node build matches oracle");
    }
    crate::common::write_fixture(dir, "message_stanza.json", &json!({"cases": cases}));
}
