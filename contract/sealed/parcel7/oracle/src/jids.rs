use crate::common::{Checks, jid};
use serde_json::{json, Value};
use std::str::FromStr;
use wacore_binary::{Jid, JidExt as _};

fn server_wire(j: &Jid) -> String {
    j.server.as_str().to_string()
}

pub fn gen(out: &std::path::Path, checks: &mut Checks) {
    let valid: &[&str] = &[
        "15551234567@s.whatsapp.net",
        "15551234567:3@s.whatsapp.net",
        "15551234567@c.us",
        "123456789012345@lid",
        "123456789012345:0@lid",
        "1234.5@lid",
        "1234.5@s.whatsapp.net",
        "1234.5@bot",
        "120363000000000001@g.us",
        "status@broadcast",
        "1234567890@broadcast",
        "12345678901234@newsletter",
        "15551234567@hosted",
        "123456789012345@hosted.lid",
        "999@msgr",
        "999:2@msgr",
        "999@interop",
        "1234@call",
        "lid",
        "s.whatsapp.net",
        "@lid",
        "@s.whatsapp.net",
        "1:abc@s.whatsapp.net",
        "1.999@s.whatsapp.net",
        "user.name.with.dots@s.whatsapp.net",
        "abc:12:34@lid",
        "1:@lid",
        "+12@s.whatsapp.net",
        "13135550101@s.whatsapp.net",
        "13135550101:2@s.whatsapp.net",
        "867051314767696:0@bot",
        "999.7@interop",
        "999:99@s.whatsapp.net",
    ];
    let invalid: &[&str] = &[
        "notajid",
        "123@unknown.test",
        "",
        "1:abc@unknown.test",
        "1:99999@unknown.test",
        "1.999@unknown.test",
        "123@@lid",
        "1:2@unknown.test",
        "user@",
        "a:b:c",
    ];
    let mut cases: Vec<Value> = Vec::new();
    for (i, input) in valid.iter().enumerate() {
        let id = format!("jid.valid.{}", i + 1);
        let j = jid(input);
        assert_eq!(
            jid(&j.to_string()).to_string(),
            j.to_string(),
            "render must reparse: {input}"
        );
        cases.push(json!({
            "id": id,
            "op": "parse",
            "input": input,
            "expect": {
                "ok": true,
                "user": j.user,
                "server": server_wire(&j),
                "agent": j.agent,
                "device": j.device,
                "integrator": j.integrator,
                "render": j.to_string(),
                "phash_form": j.to_phash_form_string(),
                "is_pn_family": j.server.is_pn_family(),
                "is_lid_family": j.server.is_lid_family(),
                "renders_agent": j.server.renders_agent(),
                "is_group": j.is_group(),
                "is_newsletter": j.is_newsletter(),
                "is_status_broadcast": j.is_status_broadcast(),
                "is_bot": j.is_bot(),
            }
        }));
        checks.reg(
            "jid.parse",
            "jids.json",
            Some(&cases.last().unwrap()["id"].as_str().unwrap().to_string()),
            "parse_jid(input) fields, render and phash form match oracle Jid",
        );
    }
    for (i, input) in invalid.iter().enumerate() {
        let id = format!("jid.invalid.{}", i + 1);
        let err = Jid::from_str(input).unwrap_err();
        cases.push(json!({
            "id": id,
            "op": "parse",
            "input": input,
            "expect": {
                "ok": false,
                "error": {"message": err.to_string(), "debug": format!("{err:?}")},
            }
        }));
        checks.reg(
            "jid.parse_error",
            "jids.json",
            Some(&id),
            "parse_jid(input) fails with oracle JidError message",
        );
    }
    let eq_cases: &[(&str, &str)] = &[
        ("1.5@s.whatsapp.net", "1@s.whatsapp.net"),
        ("1.5@bot", "1@bot"),
        ("1:2@s.whatsapp.net", "1@s.whatsapp.net"),
        ("1@c.us", "1@s.whatsapp.net"),
        ("1.5@lid", "1@lid"),
        ("999.7@interop", "999@interop"),
    ];
    let mut eqs: Vec<Value> = Vec::new();
    for (i, (a, b)) in eq_cases.iter().enumerate() {
        let id = format!("jid.eq.{}", i + 1);
        let (ja, jb) = (jid(a), jid(b));
        eqs.push(json!({
            "id": id,
            "a": a,
            "b": b,
            "expect": ja == jb,
            "same_user": ja.is_same_user_as(&jb),
        }));
        checks.reg(
            "jid.eq",
            "jids.json",
            Some(&id),
            "jid_eq matches oracle Jid equality (agent normalized off pn/lid/hosted)",
        );
    }
    let doc = json!({"oracle": crate::common::oracle_info(), "cases": cases, "eq_cases": eqs});
    crate::common::write_fixture(out, "jids.json", &doc);
}
