use serde_json::{json, Value};
use wacore::iq::dirty::{CleanDirtyBitsSpec, DirtyBit, DirtyType};
use wacore::iq::devices::RemoveCompanionDeviceSpec;
use wacore::iq::keepalive::KeepaliveSpec;
use wacore::iq::passive::PassiveModeSpec;
use wacore::iq::profile::SetStatusTextSpec;
use wacore::iq::spam_report::SpamReportSpec;
use wacore::iq::spec::IqSpec;
use wacore::iq::tctoken::build_tc_token_node;
use wacore::request::InfoQuery;
use wacore::types::spam_report::{build_spam_list_node, SpamFlow, SpamReportRequest};
use wacore_binary::builder::NodeBuilder;
use crate::common::{content_json, jid, nd, node_json, opt_jid, opt_str, C};

pub fn query_json(q: &InfoQuery) -> Value {
    json!({
        "namespace": q.namespace,
        "type": q.query_type.as_str(),
        "to": q.to.to_string(),
        "target": opt_jid(&q.target),
        "id": q.id.clone(),
        "timeout_secs": q.timeout.map(|d| d.as_secs()),
        "content": content_json(&q.content),
    })
}

fn err_json(code: &str, e: &dyn std::fmt::Display, dbg: String) -> Value {
    json!({"code": code, "message": e.to_string(), "debug": dbg})
}

pub fn gen(dir: &std::path::Path, checks: &mut crate::common::Checks) {
    let mut cases: Vec<Value> = Vec::new();

    // keepalive
    for (name, spec) in [
        ("new", KeepaliveSpec::new()),
        ("timeout20", KeepaliveSpec::with_timeout(std::time::Duration::from_secs(20))),
        ("default", KeepaliveSpec::default()),
    ] {
        let iq = spec.build_iq();
        let node = NodeBuilder::new("iq").build();
        let parsed = spec.parse_response(&node.as_node_ref());
        cases.push(json!({
            "id": format!("keepalive.{name}"),
            "op": "keepalive_build",
            "timeout_secs": spec.timeout.map(|d| d.as_secs()),
            "query": query_json(&iq),
            "parse_ok": parsed.is_ok(),
        }));
        checks.reg("keepalive.build", "specs.json", Some(&format!("keepalive.{name}")), "keepalive InfoQuery matches oracle fields");
    }

    // passive
    for (name, spec, passive) in [
        ("passive", PassiveModeSpec::passive(), true),
        ("active", PassiveModeSpec::active(), false),
        ("new_true", PassiveModeSpec::new(true), true),
        ("new_false", PassiveModeSpec::new(false), false),
    ] {
        let iq = spec.build_iq();
        cases.push(json!({
            "id": format!("passive.build_{name}"),
            "op": "passive_build",
            "passive": passive,
            "query": query_json(&iq),
        }));
        checks.reg("passive.build", "specs.json", Some(&format!("passive.build_{name}")), "passive mode InfoQuery matches oracle fields");
    }
    let ok_node = |tag: &'static str| nd("iq", &[("type", "result")], C::Nodes(vec![nd(tag, &[], C::None)]));
    for (name, passive, node) in [
        ("passive_ok", true, ok_node("passive")),
        ("passive_missing", true, nd("iq", &[("type", "result")], C::None)),
        ("passive_wrong", true, ok_node("active")),
        ("active_ok", false, ok_node("active")),
        ("active_missing", false, nd("iq", &[("type", "result")], C::None)),
        ("active_wrong", false, ok_node("passive")),
    ] {
        let spec = PassiveModeSpec::new(passive);
        let expect = match spec.parse_response(&node.as_node_ref()) {
            Ok(()) => json!({"ok": true}),
            Err(e) => json!({"ok": false, "error": err_json("Parse", &e, format!("{:?}", e))}),
        };
        cases.push(json!({
            "id": format!("passive.{name}"),
            "op": "passive_parse",
            "passive": passive,
            "node": node_json(&node),
            "expect": expect,
        }));
        checks.reg("passive.parse", "specs.json", Some(&format!("passive.{name}")), "passive parse matches oracle result or error");
    }

    // dirty types wire table
    let mut dirty_types: Vec<Value> = Vec::new();
    for s in ["account_sync", "groups", "syncd_app_state", "newsletter_metadata", "other", "", "GROUPS"] {
        let t = DirtyType::from(s);
        dirty_types.push(json!({"input": s, "wire": t.as_str(), "debug": format!("{:?}", t)}));
    }
    dirty_types.push(json!({"input": "<default>", "wire": DirtyType::default().as_str(), "debug": format!("{:?}", DirtyType::default())}));
    cases.push(json!({"id": "dirty.type_table", "op": "dirty_types", "table": dirty_types}));
    checks.reg("dirty.type_wire", "specs.json", Some("dirty.type_table"), "dirty type wire mapping matches oracle");

    // dirty builds
    let dirty_builds: Vec<(String, CleanDirtyBitsSpec)> = vec![
        ("single".into(), CleanDirtyBitsSpec::single(DirtyBit::new(DirtyType::AccountSync))),
        ("with_ts".into(), CleanDirtyBitsSpec::single(DirtyBit::with_timestamp(DirtyType::Groups, 1234567890))),
        ("multiple".into(), CleanDirtyBitsSpec::multiple(vec![DirtyBit::new(DirtyType::AccountSync), DirtyBit::with_timestamp(DirtyType::Groups, 9876543210)])),
        ("other".into(), CleanDirtyBitsSpec::single(DirtyBit::new(DirtyType::Other("custom".into())))),
        ("empty".into(), CleanDirtyBitsSpec::multiple(vec![])),
    ];
    for (name, spec) in dirty_builds {
        let iq = spec.build_iq();
        cases.push(json!({
            "id": format!("dirty.build_{name}"),
            "op": "dirty_build",
            "bits": spec.bits.iter().map(|b| json!({"type_wire": b.dirty_type.as_str(), "timestamp": b.timestamp})).collect::<Vec<_>>(),
            "query": query_json(&iq),
        }));
        checks.reg("dirty.build", "specs.json", Some(&format!("dirty.build_{name}")), "clean dirty bits InfoQuery matches oracle");
    }
    for (name, ty, ts) in [
        ("groups_ts", "groups", Some("1234567890")),
        ("no_ts", "account_sync", None),
        ("plus_ts", "groups", Some("+42")),
        ("bad_ts", "groups", Some("not_a_number")),
        ("empty_ts", "groups", Some("")),
        ("neg_ts", "groups", Some("-1")),
        ("overflow_ts", "groups", Some("18446744073709551616")),
        ("space_ts", "groups", Some(" 42")),
    ] {
        let expect = match CleanDirtyBitsSpec::from_raw(ty, ts) {
            Ok(spec) => {
                let bit = &spec.bits[0];
                json!({"ok": true, "type_wire": bit.dirty_type.as_str(), "timestamp": bit.timestamp})
            }
            Err(e) => json!({"ok": false, "error": err_json("InvalidTimestamp", &e, format!("{:?}", e))}),
        };
        cases.push(json!({
            "id": format!("dirty.from_raw_{name}"),
            "op": "dirty_from_raw",
            "type_wire": ty,
            "timestamp": ts,
            "expect": expect,
        }));
        checks.reg("dirty.from_raw", "specs.json", Some(&format!("dirty.from_raw_{name}")), "dirty bit raw parse matches oracle");
    }

    // remove companion device
    {
        let j = jid("551199887766:87@s.whatsapp.net");
        let spec = RemoveCompanionDeviceSpec::new(&j);
        let iq = spec.build_iq();
        cases.push(json!({
            "id": "device.build",
            "op": "remove_device_build",
            "jid": j.to_string(),
            "query": query_json(&iq),
        }));
        checks.reg("device.build", "specs.json", Some("device.build"), "remove companion device InfoQuery matches oracle");
    }

    // set status text
    for (name, text) in [("hello", "Hello world!"), ("empty", "")] {
        let spec = SetStatusTextSpec::new(text);
        let iq = spec.build_iq();
        cases.push(json!({
            "id": format!("status.build_{name}"),
            "op": "status_text_build",
            "text": text,
            "query": query_json(&iq),
        }));
        checks.reg("status_text.build", "specs.json", Some(&format!("status.build_{name}")), "set status text InfoQuery matches oracle");
    }

    // spam flow table
    let mut flows: Vec<Value> = Vec::new();
    for s in ["GroupSpamBannerReport", "GroupInfoReport", "MessageMenu", "ContactInfo", "StatusReport", "Bogus", ""] {
        let got = <SpamFlow as TryFrom<&str>>::try_from(s);
        let flow_ok = got.is_ok();
        flows.push(json!({
            "input": s,
            "wire": got.ok().map(|f| f.as_str()),
            "ok": flow_ok,
        }));
    }
    flows.push(json!({"input": "<default>", "wire": SpamFlow::default().as_str(), "ok": true}));
    cases.push(json!({"id": "spam.flow_table", "op": "spam_flows", "table": flows}));
    checks.reg("spam.flow_wire", "specs.json", Some("spam.flow_table"), "spam flow wire mapping matches oracle");

    // spam list node builds. Request shapes are designer inputs; expectations come from the oracle builder.
    let spam_requests: Vec<(String, SpamReportRequest)> = vec![
        ("basic".into(), SpamReportRequest { message_id: "TEST123".into(), message_timestamp: 1234567890, spam_flow: SpamFlow::MessageMenu, ..Default::default() }),
        ("raw_media".into(), SpamReportRequest { message_id: "TEST456".into(), message_timestamp: 1234567890, from_jid: Some(jid("5511999887766@s.whatsapp.net")), spam_flow: SpamFlow::MessageMenu, raw_message: Some(vec![0x01, 0x02, 0x03]), media_type: Some("image".into()), ..Default::default() }),
        ("group".into(), SpamReportRequest { message_id: "G1".into(), message_timestamp: 99, participant_jid: Some(jid("5511999887766@s.whatsapp.net")), group_jid: Some(jid("120363025918861132@g.us")), group_subject: Some("Test Group".into()), spam_flow: SpamFlow::GroupInfoReport, ..Default::default() }),
        ("raw_local".into(), SpamReportRequest { message_id: "L1".into(), message_timestamp: 7, spam_flow: SpamFlow::StatusReport, raw_message: Some(vec![9, 9]), local_message_type: Some("chat".into()), ..Default::default() }),
    ];
    for (name, req) in &spam_requests {
        let node = build_spam_list_node(req);
        cases.push(json!({
            "id": format!("spam.list_{name}"),
            "op": "spam_list",
            "request": request_json(req),
            "expect": node_json(&node),
        }));
        checks.reg("spam.list_build", "specs.json", Some(&format!("spam.list_{name}")), "spam list node matches oracle build");
    }
    // spec build with and without token
    for (name, with_token) in [("plain", false), ("token", true)] {
        let req = spam_requests[0].1.clone();
        let mut spec = SpamReportSpec::new(req);
        if with_token { spec = spec.with_tc_token(vec![0xCA, 0xFE]); }
        let iq = spec.build_iq();
        cases.push(json!({
            "id": format!("spam.build_{name}"),
            "op": "spam_build",
            "request": request_json(&spam_requests[0].1),
            "tc_token": if with_token { Some("cafe") } else { None },
            "query": query_json(&iq),
        }));
        checks.reg("spam.build", "specs.json", Some(&format!("spam.build_{name}")), "spam report InfoQuery matches oracle");
    }
    // tctoken node
    {
        let node = build_tc_token_node(&[0x01, 0x02, 0x03]);
        cases.push(json!({"id": "spam.tctoken_node", "op": "tctoken_node", "token": "010203", "expect": node_json(&node)}));
        checks.reg("spam.tctoken_node", "specs.json", Some("spam.tctoken_node"), "tc token node matches oracle build");
    }
    // spam parse
    for (name, node) in [
        ("with_id", nd("iq", &[("type", "result")], C::Nodes(vec![nd("report_id", &[], C::Str("REPORT_ABC123".into()))]))),
        ("bytes_id", nd("iq", &[("type", "result")], C::Nodes(vec![nd("report_id", &[], C::Bytes(b"REPORT".to_vec()))]))),
        ("missing", nd("iq", &[("type", "result")], C::None)),
    ] {
        let spec = SpamReportSpec::new(SpamReportRequest::default());
        let res = spec.parse_response(&node.as_node_ref()).unwrap();
        cases.push(json!({
            "id": format!("spam.parse_{name}"),
            "op": "spam_parse",
            "node": node_json(&node),
            "expect": {"report_id": opt_str(&res.report_id)},
        }));
        checks.reg("spam.parse", "specs.json", Some(&format!("spam.parse_{name}")), "spam report parse matches oracle");
    }

    crate::common::write_fixture(dir, "specs.json", &json!({"cases": cases}));
}

pub fn request_json(r: &SpamReportRequest) -> Value {
    json!({
        "message_id": r.message_id,
        "message_timestamp": r.message_timestamp,
        "from_jid": opt_jid(&r.from_jid),
        "participant_jid": opt_jid(&r.participant_jid),
        "group_jid": opt_jid(&r.group_jid),
        "group_subject": r.group_subject,
        "spam_flow": r.spam_flow.as_str(),
        "raw_message": r.raw_message.as_deref().map(crate::common::hex),
        "media_type": r.media_type,
        "local_message_type": r.local_message_type,
    })
}
