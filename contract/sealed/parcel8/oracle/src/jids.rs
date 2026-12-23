use serde_json::{json, Value};
use std::str::FromStr;
use wacore_binary::{Jid, Server};

fn jid_json(j: &Jid) -> Value {
    json!({
        "user": j.user.as_str(),
        "server": j.server.as_str(),
        "server_debug": format!("{:?}", j.server),
        "agent": j.agent,
        "device": j.device,
        "integrator": j.integrator,
        "render": j.to_string(),
    })
}

pub fn gen(dir: &std::path::Path, checks: &mut crate::common::Checks) {
    let mut cases: Vec<Value> = Vec::new();
    for (name, input) in [
        ("pn_device", "15551234567:3@s.whatsapp.net"),
        ("c_us", "15551234567@c.us"),
        ("lid_dots", "1234.5@lid"),
        ("pn_agent_inert", "1234.5@s.whatsapp.net"),
        ("bot_agent", "1234.5@bot"),
        ("bare_server", "lid"),
        ("group", "120363000000000001@g.us"),
        ("newsletter", "120363000000000001@newsletter"),
        ("lid_device_bad_fast", "999:abc@lid"),
        ("plus_device", "999:+7@lid"),
    ] {
        let expect = match Jid::from_str(input) {
            Ok(j) => json!({"ok": true, "jid": jid_json(&j)}),
            Err(e) => json!({"ok": false, "error": {"message": e.to_string(), "debug": format!("{:?}", e)}}),
        };
        cases.push(json!({"id": format!("jid.parse_{name}"), "input": input, "expect": expect}));
        checks.reg("jid.parse", "jids.json", Some(&format!("jid.parse_{name}")), "JID parse fields match oracle");
    }
    for (name, input) in [
        ("unknown_server", "notajid"),
        ("device_overflow_fallback", "1:99999@unknown.test"),
        ("agent_range", "1.999@unknown.test"),
        ("empty_device_fallback", "1:@unknown.test"),
    ] {
        let expect = match Jid::from_str(input) {
            Ok(j) => json!({"ok": true, "jid": jid_json(&j)}),
            Err(e) => json!({"ok": false, "error": {"message": e.to_string(), "debug": format!("{:?}", e)}}),
        };
        cases.push(json!({"id": format!("jid.error_{name}"), "input": input, "expect": expect}));
        checks.reg("jid.parse_error", "jids.json", Some(&format!("jid.error_{name}")), "JID parse error strings match oracle");
    }
    // empty jids per server render
    let mut empties: Vec<Value> = Vec::new();
    for (name, server) in [("pn", Server::Pn), ("group", Server::Group), ("lid", Server::Lid), ("newsletter", Server::Newsletter)] {
        empties.push(json!({"server": server.as_str(), "debug": format!("{:?}", server), "render": Jid::new("", server).to_string()}));
        let _ = name;
    }
    cases.push(json!({"id": "jid.empty_servers", "expect": empties}));
    checks.reg("jid.empty", "jids.json", Some("jid.empty_servers"), "empty JID render matches oracle");
    crate::common::write_fixture(dir, "jids.json", &json!({"cases": cases}));
}
