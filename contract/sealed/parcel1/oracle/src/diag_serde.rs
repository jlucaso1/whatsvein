//! Diagnostics (redaction), serde JSON shapes, error taxonomy.
use crate::{attrs, bare, jid, jid_json, node, node_json, s, text, Checks};
use serde_json::{json, Value};
use wacore_binary::diagnostics::{NodeSummary, ObservedId, ProtocolText};
use wacore_binary::error::BinaryError;
use wacore_binary::jid::{observe_str, observe_token, Jid, JidError, Server};
use wacore_binary::marshal::marshal;
use wacore_binary::node::{Attrs, Node, NodeContent, NodeValue, OwnedNodeRef};

fn token_shape(rendered: &str) -> Value {
    // Observed tokens are keyed per process: pin shape + prefix, not value.
    let (prefix, hexpart) = match rendered.rsplit_once('#') {
        Some((p, h)) => (format!("{p}#"), h),
        None => (String::new(), rendered),
    };
    json!({"prefix": prefix,
           "hex_len": hexpart.chars().take_while(|c| c.is_ascii_hexdigit()).count(),
           "suffix": &hexpart[hexpart.chars().take_while(|c| c.is_ascii_hexdigit())
               .map(|c| c.len_utf8()).sum::<usize>()..],
           "raw_if_not_token": if hexpart.chars().take_while(|c| c.is_ascii_hexdigit()).count() == 16
               { Value::Null } else { json!(rendered) }})
}

pub fn diagnostics(ck: &mut Checks) -> Vec<Value> {
    let mut out: Vec<Value> = Vec::new();
    // ProtocolText: exact rendering.
    let probes = ["iq", "message", "401", "0", "65535", "65536", "123456", "", "chatstate",
                  "xmlstreamend", "stream:error", "replaced", "device_removed", "wait",
                  "cancel", "continue", "modify", "auth", "not-authorized", "forbidden",
                  "gone", "feature-not-implemented", "recipient-unavailable", "redirect",
                  "registration-required", "remote-server-not-found", "remote-server-timeout",
                  "subscription-required", "unexpected-request", "not-well-formed",
                  "invalid-xml", "xml-not-well-formed", "resource-constraint",
                  "policy-violation", "service-unavailable", "internal-server-error",
                  "item-not-found", "bad-request", "not-allowed", "not-acceptable",
                  "5511000000001", "some free text payload", "read-self"];
    let long = "x".repeat(129);
    let mut cases: Vec<Value> = probes
        .iter()
        .map(|p| json!({"input": p, "display": ProtocolText::new(p).to_string(),
                        "debug": format!("{:?}", ProtocolText::new(p))}))
        .collect();
    cases.push(json!({"input": long, "display": ProtocolText::new(&long).to_string(),
                      "debug": format!("{:?}", ProtocolText::new(&long))}));
    out.push(json!({"id": "diag.protocol_text", "cases": cases}));
    ck.reg("diagnostics.protocol_text", "diagnostics.json", Some("diag.protocol_text"),
           "ProtocolText display/debug exactly for tokens, numeric codes, atoms, empty, free text, >128B");
    // ObservedId / observe_token: shape + stability + distinctness.
    let a1 = ObservedId::new("ABC123").to_string();
    let a2 = ObservedId::new("ABC123").to_string();
    let b = ObservedId::new("XYZ789").to_string();
    out.push(json!({"id": "diag.observed_id",
        "shape_a": token_shape(&a1), "stable_same_input": a1 == a2,
        "distinct_inputs_distinct": a1 != b,
        "debug_eq_display": format!("{:?}", ObservedId::new("ABC123")) == a1,
        "observe_token_stable": observe_token("ABC123") == observe_token("ABC123"),
        "observe_token_distinct": observe_token("ABC123") != observe_token("XYZ789"),
        "note": "token value is per-process keyed; only shape/stability/distinctness pinned"}));
    ck.reg("diagnostics.observed_id", "diagnostics.json", Some("diag.observed_id"),
           "ObservedId id#<16 hex> shape, stable per input, distinct across inputs, debug==display; observe_token stable/distinct");
    // observe JID redaction.
    let jids = [
        jid("5511000000001", Server::Pn, 0, 3, 0),
        jid("5511000000001", Server::Hosted, 0, 0, 0),
        jid("123456789012345", Server::Lid, 0, 2, 0),
        jid("120207000000000001", Server::Group, 0, 0, 0),
        jid("5511000000001-1700000000", Server::Group, 0, 0, 0),
        jid("5511000000001-1700000000", Server::Broadcast, 0, 0, 0),
        jid("status", Server::Broadcast, 0, 0, 0),
        jid("120207000000000002", Server::Newsletter, 0, 0, 0),
        jid("123", Server::Bot, 4, 2, 0),
        jid("123", Server::Messenger, 0, 2, 0),
        jid("123", Server::Interop, 4, 2, 7),
        jid("", Server::Pn, 0, 0, 0),
        jid("123", Server::Call, 0, 0, 0),
    ];
    let cases: Vec<Value> = jids
        .iter()
        .map(|j| {
            let rendered = j.observe().to_string();
            json!({"jid": jid_json(j), "observed_shape": token_shape(&rendered),
                   "observed_exact_if_unredacted":
                       if rendered.contains('#') { Value::Null } else { json!(rendered) },
                   "debug_eq_display": format!("{:?}", j.observe()) == rendered})
        })
        .collect();
    out.push(json!({"id": "diag.observe_jid", "cases": cases}));
    ck.reg("diagnostics.observe_jid", "diagnostics.json", Some("diag.observe_jid"),
           "Jid::observe redaction: pn#/legacy-group prefix shape, unredacted servers exact, agent/device suffix preserved");
    let strs = ["5511000000001@s.whatsapp.net", "5511000000001:3@c.us",
                "123456789012345@lid", "120207000000000001@g.us", "s.whatsapp.net",
                "lid", "not a jid", "5511000000001", "", "123@unknown.example"];
    let cases: Vec<Value> = strs
        .iter()
        .map(|t| {
            let rendered = observe_str(t);
            json!({"input": t, "observed_shape": token_shape(&rendered),
                   "observed_exact_if_unredacted":
                       if rendered.contains('#') { Value::Null } else { json!(rendered) }})
        })
        .collect();
    out.push(json!({"id": "diag.observe_str", "cases": cases}));
    ck.reg("diagnostics.observe_str", "diagnostics.json", Some("diag.observe_str"),
           "observe_str redaction/fallback ?# shape, bare server exact");
    // NodeSummary exact rendering.
    let summary_nodes: Vec<(&str, Node)> = vec![
        ("iq_id", node("iq", attrs(vec![("id", s("ABC123")), ("type", s("get"))]), None)),
        ("message_full", node("message", attrs(vec![
            ("id", s("3EB0ABC")), ("type", s("text")),
            ("from", NodeValue::Jid(jid("5511000000001", Server::Pn, 0, 3, 0))),
            ("to", s("123456789012345@lid")), ("t", s("1700000000"))]),
            Some(NodeContent::Nodes(vec![text("body", "secret text")])))),
        ("unknown_tag", node("zzunknown", attrs(vec![("foo", s("bar"))]),
                             Some(NodeContent::Bytes(vec![1, 2, 3])))),
        ("error_code", node("error", attrs(vec![("code", s("401")),
                                                ("reason", s("not-authorized"))]), None)),
        ("many_attrs", node("iq", { let mut a = Attrs::new();
            for i in 0..20 { a.push(format!("k{i}"), s("v")); } a }, None)),
        ("many_children", node("iq", Attrs::new(),
                               Some(NodeContent::Nodes(vec![bare("item"); 12])))),
        ("deep", node("iq", Attrs::new(), Some(NodeContent::Nodes(vec![
            node("list", Attrs::new(), Some(NodeContent::Nodes(vec![
                node("item", Attrs::new(), Some(NodeContent::Nodes(vec![bare("leaf")])))])))])))),
        ("text_content", text("body", "hello")),
        ("empty", bare("iq")),
        ("backoff", node("iq", attrs(vec![("backoff", s("30")), ("retry", s("2")),
                                          ("v", s("3"))]), None)),
    ];
    for (name, n) in &summary_nodes {
        let id = format!("diag.node_summary.{name}");
        let rendered = NodeSummary::from(n).to_string();
        // Redacted ids inside summaries make exact match impossible for
        // id/from cases; record shape-normalized form.
        let normalized = normalize_tokens(&rendered);
        let ref_rendered = NodeSummary::from(&n.as_node_ref()).to_string();
        out.push(json!({"id": id, "input_node": node_json(n),
                        "summary_normalized": normalized,
                        "ref_summary_same_shape": normalize_tokens(&ref_rendered) == normalized,
                        "debug_eq_display_shape":
                            normalize_tokens(&format!("{:?}", NodeSummary::from(n))) == normalized,
                        "note": "#<16hex> replaced by #TOKEN"}));
        ck.reg("diagnostics.node_summary", "diagnostics.json", Some(&id),
               "NodeSummary display (token-normalized) exactly; NodeRef form same; debug==display; budgets 32 nodes/16 attrs/3 levels/8 children");
    }
    out
}

fn normalize_tokens(s: &str) -> String {
    let mut out = String::new();
    let bytes = s.as_bytes();
    let mut i = 0;
    while i < bytes.len() {
        if bytes[i] == b'#'
            && i + 17 <= bytes.len()
            && bytes[i + 1..i + 17].iter().all(|b| b.is_ascii_hexdigit())
        {
            out.push_str("#TOKEN");
            i += 17;
        } else {
            out.push(bytes[i] as char);
            i += 1;
        }
    }
    out
}

// ---- serde ----------------------------------------------------------------

pub fn serde_cases(ck: &mut Checks) -> Vec<Value> {
    let mut out: Vec<Value> = Vec::new();
    let nodes: Vec<(&str, Node)> = vec![
        ("bare", bare("iq")),
        ("attrs_string", node("iq", attrs(vec![("id", s("1")), ("type", s("get"))]), None)),
        ("attrs_jid", node("message", attrs(vec![
            ("from", NodeValue::Jid(jid("5511000000001", Server::Pn, 0, 3, 0)))]), None)),
        ("content_string", text("body", "hello")),
        ("content_bytes", node("enc", Attrs::new(),
                               Some(NodeContent::Bytes(vec![0xDE, 0xAD, 0, 255])))),
        ("content_nodes", node("iq", Attrs::new(), Some(NodeContent::Nodes(vec![
            bare("ping"), text("item", "a")])))),
        ("duplicate_attrs", node("iq", attrs(vec![("id", s("1")), ("id", s("2"))]), None)),
    ];
    for (name, n) in &nodes {
        let id = format!("serde.node.{name}");
        let value = serde_json::to_value(n).unwrap();
        let back: Result<Node, _> = serde_json::from_value(value.clone());
        let packed = marshal(n).unwrap();
        let owned_ref = OwnedNodeRef::new(bytes::Bytes::from(packed[1..].to_vec())).unwrap();
        out.push(json!({"id": id, "input_node": node_json(n), "json": value,
            "json_string": serde_json::to_string(n).unwrap(),
            "roundtrip_equal": back.as_ref().map(|b| b == n).unwrap_or(false),
            "roundtrip_error": back.err().map(|e| e.to_string()),
            "ref_json_equal": serde_json::to_value(n.as_node_ref()).unwrap() == value,
            "owned_ref_json_equal": serde_json::to_value(&owned_ref).unwrap() == value}));
        ck.reg("serde.node", "serde.json", Some(&id),
               "Node serde JSON value+string exactly; deserialize roundtrip; NodeRef/OwnedNodeRef serialize identical");
    }
    // Component shapes.
    let j = jid("123", Server::Group, 1, 2, 3);
    out.push(json!({"id": "serde.components",
        "jid": serde_json::to_value(&j).unwrap(),
        "jid_ref": serde_json::to_value(wacore_binary::jid::JidRef {
            user: wacore_binary::node::NodeStr::Borrowed("123"), server: Server::Group,
            agent: 1, device: 2, integrator: 3 }).unwrap(),
        "server_pn": serde_json::to_value(Server::Pn).unwrap(),
        "server_lid": serde_json::to_value(Server::Lid).unwrap(),
        "node_value_string": serde_json::to_value(s("hi")).unwrap(),
        "node_value_jid": serde_json::to_value(NodeValue::Jid(j.clone())).unwrap(),
        "value_ref_string": serde_json::to_value(
            wacore_binary::node::ValueRef::String(
                wacore_binary::node::NodeStr::Borrowed("hi"))).unwrap(),
        "value_ref_jid": serde_json::to_value(wacore_binary::node::ValueRef::Jid(
            wacore_binary::jid::JidRef {
                user: wacore_binary::node::NodeStr::Borrowed("123"),
                server: Server::Group, agent: 1, device: 2, integrator: 3 })).unwrap(),
        "attrs": serde_json::to_value(attrs(vec![("id", s("1"))])).unwrap(),
        "content_bytes": serde_json::to_value(NodeContent::Bytes(vec![1, 2])).unwrap(),
        "content_string": serde_json::to_value(NodeContent::String("hi".into())).unwrap(),
        "content_nodes": serde_json::to_value(
            NodeContent::Nodes(vec![bare("ping")])).unwrap(),
        "node_str": serde_json::to_value(
            wacore_binary::node::NodeStr::Borrowed("hi")).unwrap()}));
    ck.reg("serde.components", "serde.json", Some("serde.components"),
           "serde JSON shapes of Jid/JidRef/Server/NodeValue/ValueRef/Attrs/NodeContent/NodeStr exactly");
    // Deserialization inputs (valid + invalid).
    let de_cases: Vec<(&str, &str, Value)> = vec![
        ("node_minimal", "node", json!({"tag": "iq", "attrs": [], "content": null})),
        ("node_legacy_server_jid", "node", json!({"tag": "iq", "attrs": [["to",
            {"Jid": {"user": "123", "server": "c.us", "agent": 0, "device": 0,
                     "integrator": 0}}]], "content": null})),
        ("node_unknown_server", "node", json!({"tag": "iq", "attrs": [["to",
            {"Jid": {"user": "123", "server": "unknown.example", "agent": 0, "device": 0,
                     "integrator": 0}}]], "content": null})),
        ("node_missing_tag", "node", json!({"attrs": [], "content": null})),
        ("node_extra_field", "node", json!({"tag": "iq", "attrs": [], "content": null,
                                            "extra": 1})),
        ("jid_legacy", "jid", json!({"user": "123", "server": "c.us", "agent": 0,
                                     "device": 0, "integrator": 0})),
        ("jid_missing_agent", "jid", json!({"user": "123", "server": "lid",
                                            "device": 0, "integrator": 0})),
        ("server_legacy", "server", json!("c.us")),
        ("server_unknown", "server", json!("unknown.example")),
        ("server_number", "server", json!(3)),
        ("node_value_string", "node_value", json!({"String": "hi"})),
        ("node_value_bad_variant", "node_value", json!({"Nope": "hi"})),
        ("content_bytes", "content", json!({"Bytes": [1, 2, 255]})),
        ("content_bytes_over", "content", json!({"Bytes": [256]})),
        ("attrs_pairs", "attrs", json!([["id", {"String": "1"}]])),
    ];
    for (name, kind, input) in de_cases {
        let id = format!("serde.deserialize.{name}");
        let (result, error): (Value, Value) = match kind {
            "node" => match serde_json::from_value::<Node>(input.clone()) {
                Ok(n) => (node_json(&n), Value::Null),
                Err(e) => (Value::Null, json!(e.to_string())),
            },
            "jid" => match serde_json::from_value::<Jid>(input.clone()) {
                Ok(j) => (jid_json(&j), Value::Null),
                Err(e) => (Value::Null, json!(e.to_string())),
            },
            "server" => match serde_json::from_value::<Server>(input.clone()) {
                Ok(sv) => (json!(sv.as_str()), Value::Null),
                Err(e) => (Value::Null, json!(e.to_string())),
            },
            "node_value" => match serde_json::from_value::<NodeValue>(input.clone()) {
                Ok(v) => (json!(v.as_str().into_owned()), Value::Null),
                Err(e) => (Value::Null, json!(e.to_string())),
            },
            "content" => match serde_json::from_value::<NodeContent>(input.clone()) {
                Ok(c) => (node_json(&node("x", Attrs::new(), Some(c)))["content"].clone(),
                          Value::Null),
                Err(e) => (Value::Null, json!(e.to_string())),
            },
            _ => match serde_json::from_value::<Attrs>(input.clone()) {
                Ok(a) => (json!(a.iter().map(|(k, v)| json!([k.as_ref(),
                    v.as_str().into_owned()])).collect::<Vec<_>>()), Value::Null),
                Err(e) => (Value::Null, json!(e.to_string())),
            },
        };
        out.push(json!({"id": id, "kind": kind, "input": input,
                        "result": result, "error": error}));
        ck.reg("serde.deserialize", "serde.json", Some(&id),
               "deserialize input result or error message exactly (legacy c.us collapses, unknown server rejected)");
    }
    out
}

// ---- error taxonomy ---------------------------------------------------------

pub fn error_taxonomy(ck: &mut Checks) -> Vec<Value> {
    let utf8_err = std::str::from_utf8(&[0xFF]).unwrap_err();
    let errors: Vec<(&str, BinaryError)> = vec![
        ("io", BinaryError::Io(std::io::Error::new(
            std::io::ErrorKind::BrokenPipe, "sink closed"))),
        ("invalid_token", BinaryError::InvalidToken(240)),
        ("invalid_node", BinaryError::InvalidNode),
        ("non_string_key", BinaryError::NonStringKey),
        ("attr_parse", BinaryError::AttrParse("boom".into())),
        ("missing_attr", BinaryError::MissingAttr("id".into())),
        ("invalid_utf8", BinaryError::InvalidUtf8(utf8_err)),
        ("zlib", BinaryError::Zlib("bad stream".into())),
        ("jid_invalid_format", BinaryError::Jid(
            JidError::InvalidFormat("unknown server (3 bytes)".into()))),
        ("jid_parse", BinaryError::Jid(JidError::Parse("x".parse::<u16>().unwrap_err()))),
        ("unexpected_eof", BinaryError::UnexpectedEof),
        ("empty_data", BinaryError::EmptyData),
        ("leftover", BinaryError::LeftoverData(7)),
        ("attr_list", BinaryError::AttrList(vec![
            BinaryError::MissingAttr("id".into()), BinaryError::InvalidToken(1)])),
        ("max_depth", BinaryError::MaxDepthExceeded),
        ("plan_mismatch", BinaryError::PlanMismatch),
        ("unexpected_format_byte", BinaryError::UnexpectedFormatByte(2)),
    ];
    let mut out = Vec::new();
    for (name, e) in &errors {
        let id = format!("error.{name}");
        let cloned = e.clone();
        out.push(json!({"id": id, "error": crate::err_json(e),
            "display": e.to_string(), "debug": format!("{e:?}"),
            "clone_display": cloned.to_string(), "clone_debug": format!("{cloned:?}"),
            "clone_error": crate::err_json(&cloned),
            "has_source": std::error::Error::source(e).is_some(),
            "source_display": std::error::Error::source(e).map(|s| s.to_string())}));
        ck.reg("error.taxonomy", "error_taxonomy.json", Some(&id),
               "BinaryError variant display/debug/clone (Jid clone degrades to InvalidFormat, Io clone keeps kind+message)/source exactly");
    }
    out.push(json!({"id": "error.from_conversions",
        "from_io": crate::err_json(&BinaryError::from(std::io::Error::new(
            std::io::ErrorKind::UnexpectedEof, "eof"))),
        "from_utf8": crate::err_json(&BinaryError::from(utf8_err)),
        "from_jid": crate::err_json(&BinaryError::from(
            JidError::InvalidFormat("x".into()))),
        "jid_error_display_invalid": JidError::InvalidFormat("x".into()).to_string(),
        "jid_error_display_parse": JidError::Parse("x".parse::<u16>().unwrap_err()).to_string(),
        "jid_error_debug": format!("{:?}", JidError::InvalidFormat("x".into())),
        "jid_error_from_parse_int": JidError::from("x".parse::<u16>().unwrap_err()).to_string(),
        "jid_error_source_parse": std::error::Error::source(
            &JidError::Parse("x".parse::<u16>().unwrap_err())).is_some(),
        "jid_error_source_format": std::error::Error::source(
            &JidError::InvalidFormat("x".into())).is_some()}));
    ck.reg("error.taxonomy", "error_taxonomy.json", Some("error.from_conversions"),
           "From conversions io/utf8/jid/parse-int + JidError display/debug/source");
    out
}
