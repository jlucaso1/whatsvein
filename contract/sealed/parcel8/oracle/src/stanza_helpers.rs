use serde_json::{json, Value};
use wacore::stanza::connect_failure::ConnectFailureStanza;
use wacore::stanza::notification::{notification_timestamp, parse_disappearing_mode};
use wacore::stanza::relay_latency::{parse_relay_latency_entries, MAX_RELAY_LATENCY_ENTRIES};
use wacore::types::events::ConnectFailureReason;
use wacore::types::relay_latency::PackedRelayLatency;
use crate::common::{hex, nd, node_json, C};

fn reason_json(r: &Option<ConnectFailureReason>) -> Value {
    match r {
        Some(v) => json!({"code": v.code(), "debug": format!("{:?}", v), "is_logged_out": v.is_logged_out(), "should_reconnect": v.should_reconnect()}),
        None => Value::Null,
    }
}

pub fn gen(dir: &std::path::Path, checks: &mut crate::common::Checks) {
    let mut cases: Vec<Value> = Vec::new();

    // notification timestamp: valid values pin secs; fallback cases record oracle kind only.
    for (name, attrs) in [
        ("valid", vec![("t", "1773519041")]),
        ("zero", vec![("t", "0")]),
        ("max_i64", vec![("t", "9223372036854775807")]),
        ("range_max", vec![("t", "8210266876799")]),
        ("range_over", vec![("t", "8210266876800")]),
        ("over_i64", vec![("t", "9223372036854775808")]),
        ("over_u64", vec![("t", "18446744073709551616")]),
        ("plus", vec![("t", "+42")]),
        ("bad", vec![("t", "abc")]),
        ("missing", vec![]),
        ("negative", vec![("t", "-1")]),
    ] {
        let node = nd("notification", &attrs, C::None);
        let ts = notification_timestamp(&node);
        let secs = ts.as_secs();
        let parsed: Option<u64> = attrs.iter().find(|(k, _)| *k == "t").and_then(|(_, v)| v.parse::<u64>().ok());
        let expected: Option<u64> = parsed.filter(|v| *v <= 8210266876799);
        match expected {
            Some(want) => assert_eq!(secs, want as i64, "oracle timestamp must equal parsed t for case {name}"),
            None => {
                let now = wacore::time::now_secs();
                assert!((secs as i64 - now).abs() < 5, "oracle must fall back to now for case {name}, got {secs} now {now}");
            }
        }
        cases.push(json!({
            "id": format!("stanza.notification_ts_{name}"),
            "op": "notification_ts",
            "node": node_json(&node),
            "oracle_secs": secs,
            "expect": expected,
        }));
        checks.reg("stanza.notification_ts", "stanza_helpers.json", Some(&format!("stanza.notification_ts_{name}")), "notification timestamp seconds match oracle for parseable t");
    }

    // disappearing mode
    for (name, node) in [
        ("valid", nd("notification", &[], C::Nodes(vec![nd("disappearing_mode", &[("duration", "86400"), ("t", "1773519041")], C::None)]))),
        ("disabled", nd("notification", &[], C::Nodes(vec![nd("disappearing_mode", &[("duration", "0"), ("t", "5")], C::None)]))),
        ("missing_child", nd("notification", &[], C::None)),
        ("missing_t", nd("notification", &[], C::Nodes(vec![nd("disappearing_mode", &[("duration", "10")], C::None)]))),
        ("missing_duration", nd("notification", &[], C::Nodes(vec![nd("disappearing_mode", &[("t", "7")], C::None)]))),
        ("bad_duration", nd("notification", &[], C::Nodes(vec![nd("disappearing_mode", &[("duration", "abc"), ("t", "7")], C::None)]))),
        ("overflow_duration", nd("notification", &[], C::Nodes(vec![nd("disappearing_mode", &[("duration", "4294967296"), ("t", "7")], C::None)]))),
        ("bad_t", nd("notification", &[], C::Nodes(vec![nd("disappearing_mode", &[("duration", "3"), ("t", "x")], C::None)]))),
    ] {
        let expect = match parse_disappearing_mode(&node) {
            Some((d, t)) => json!({"ok": true, "duration": d, "setting_timestamp": t}),
            None => json!({"ok": false}),
        };
        cases.push(json!({"id": format!("stanza.disappearing_{name}"), "op": "disappearing", "node": node_json(&node), "expect": expect}));
        checks.reg("stanza.disappearing", "stanza_helpers.json", Some(&format!("stanza.disappearing_{name}")), "disappearing mode parse matches oracle");
    }

    // connect failure
    for (name, node) in [
        ("full", nd("failure", &[("reason", "402"), ("location", "frc"), ("code", "101"), ("expire", "21600"), ("message", "banned"), ("url", "https://example.invalid/appeal"), ("logout_message_header", "Conta desconectada"), ("logout_message_subtext", "Verifique o app no celular"), ("logout_message_locale", "pt_BR")], C::None)),
        ("reason_only", nd("failure", &[("reason", "401")], C::None)),
        ("missing_reason", nd("failure", &[("location", "rva")], C::None)),
        ("out_of_range", nd("failure", &[("reason", "600")], C::None)),
        ("bad_reason", nd("failure", &[("reason", "abc")], C::None)),
        ("reason_over_i32", nd("failure", &[("reason", "3000000000")], C::None)),
        ("bad_code", nd("failure", &[("reason", "403"), ("code", "xyz"), ("logout_message_locale", "en")], C::None)),
        ("header_only", nd("failure", &[("reason", "403"), ("logout_message_header", "H")], C::None)),
        ("subtext_only", nd("failure", &[("reason", "403"), ("logout_message_subtext", "S")], C::None)),
    ] {
        let node_ref = node.as_node_ref();
        let parsed = ConnectFailureStanza::parse(&node_ref);
        let logout = parsed.logout_message();
        cases.push(json!({
            "id": format!("stanza.connect_failure_{name}"),
            "op": "connect_failure",
            "node": node_json(&node),
            "expect": {
                "reason": reason_json(&parsed.reason),
                "location": parsed.location,
                "code": parsed.code,
                "expire": parsed.expire,
                "message": parsed.message,
                "url": parsed.url,
                "logout_message_header": parsed.logout_message_header,
                "logout_message_subtext": parsed.logout_message_subtext,
                "logout_message_locale": parsed.logout_message_locale,
                "logout_message": logout.map(|m| json!({"header": m.header, "subtext": m.subtext, "locale": m.locale})),
            },
        }));
        checks.reg("stanza.connect_failure", "stanza_helpers.json", Some(&format!("stanza.connect_failure_{name}")), "connect failure parse matches oracle");
    }

    // packed latency table
    let mut packed: Vec<Value> = Vec::new();
    for raw in [0u32, 0x0200_0024, 0x0300_0024, 0x7e00_0100, 0x02ff_ffff, 0x0280_0000, 0x027f_ffff, u32::MAX, 33554468, 33554688] {
        let v = PackedRelayLatency::new(raw);
        packed.push(json!({"raw": raw, "round": v.round(), "rtt_ms": v.rtt_ms()}));
    }
    cases.push(json!({"id": "stanza.packed_table", "op": "packed", "table": packed, "max_entries": MAX_RELAY_LATENCY_ENTRIES}));
    checks.reg("stanza.packed_latency", "stanza_helpers.json", Some("stanza.packed_table"), "packed latency round and rtt match oracle");

    // relay entries
    let entry_json = |e: &wacore::types::relay_latency::RelayLatencyEntry| json!({
        "kind": e.kind.as_str(), "raw": e.latency.raw(), "round": e.latency.round(), "rtt_ms": e.latency.rtt_ms(),
        "relay_name": e.relay_name, "address": hex(&e.address),
    });
    let te = |attrs: &[(&'static str, &str)], addr: Vec<u8>| nd("te", attrs, C::Bytes(addr));
    let relay_cases: Vec<(String, wacore_binary::Node)> = vec![
        ("capture".into(), nd("relaylatency", &[], C::Nodes(vec![
            te(&[("relay_name", "normal-a"), ("latency", "33554468")], vec![192, 0, 2, 1, 0x0d, 0x96]),
            te(&[("relay_name", "normal-b"), ("latency", "33554485")], vec![0; 18]),
            te(&[("relay_name", "peer-only"), ("xlatency", "33554688")], vec![192, 0, 2, 1, 0x0d, 0x96]),
        ]))),
        ("precedence".into(), nd("relaylatency", &[], C::Nodes(vec![
            te(&[("latency", "bad"), ("xlatency", "33554688")], vec![0; 6]),
            te(&[("latency", "-1"), ("xlatency", "33554688")], vec![0; 6]),
            te(&[("latency", "2147483648"), ("xlatency", "33554688")], vec![0; 18]),
            te(&[("latency", "bad"), ("xlatency", "bad")], vec![0; 6]),
        ]))),
        ("bad_lengths".into(), nd("relaylatency", &[], C::Nodes(vec![
            te(&[("latency", "33554468")], vec![0; 5]),
            te(&[("latency", "33554468")], vec![0; 6]),
            te(&[("latency", "33554468")], vec![0; 7]),
            te(&[("latency", "33554468")], vec![0; 18]),
            te(&[("latency", "33554468")], vec![0; 19]),
            nd("te", &[("latency", "33554468")], C::Str("123456".into())),
        ]))),
        ("non_te_ignored".into(), nd("relaylatency", &[], C::Nodes(vec![
            nd("notte", &[("latency", "33554468")], C::Bytes(vec![0; 6])),
            te(&[("latency", "33554468")], vec![0; 6]),
        ]))),
    ];
    for (name, node) in relay_cases {
        let entries = parse_relay_latency_entries(&node.as_node_ref());
        cases.push(json!({"id": format!("stanza.relay_{name}"), "op": "relay", "node": node_json(&node),
            "expect": entries.iter().map(entry_json).collect::<Vec<_>>() }));
        checks.reg("stanza.relay_entries", "stanza_helpers.json", Some(&format!("stanza.relay_{name}")), "relay latency entries match oracle");
    }
    // limit case: 20 alternating bad/good, expect 8 kept
    {
        let children: Vec<wacore_binary::Node> = (0..20).map(|i| {
            te(&[("latency", if i % 2 == 0 { "bad" } else { "33554468" })], vec![0; 6])
        }).collect();
        let node = nd("relaylatency", &[], C::Nodes(children));
        let entries = parse_relay_latency_entries(&node.as_node_ref());
        cases.push(json!({"id": "stanza.relay_limit", "op": "relay", "node": node_json(&node),
            "expect": entries.iter().map(entry_json).collect::<Vec<_>>() }));
        checks.reg("stanza.relay_entries", "stanza_helpers.json", Some("stanza.relay_limit"), "relay latency entries match oracle");
    }

    crate::common::write_fixture(dir, "stanza_helpers.json", &json!({"cases": cases}));
}
