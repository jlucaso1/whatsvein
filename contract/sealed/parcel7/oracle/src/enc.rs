use crate::common::{C, Checks, hex, jid, nd, node_json};
use serde_json::{json, Value};
use wacore::message_processing::{EncType, categorize_enc_nodes};
use wacore::protocol::retry::MAX_RETRY_COUNT;
use wacore_binary::jid::parse_jid_ref;
use wacore_binary::{Jid, Node, NodeContent};

fn attr_str<'a>(node: &'a Node, key: &str) -> Option<String> {
    node.attrs.get(key).and_then(|v| match v {
        wacore_binary::NodeValue::String(s) => Some(s.to_string()),
        wacore_binary::NodeValue::Jid(j) => Some(j.to_string()),
    })
}

fn children<'a>(node: &'a Node, tag: &str, out: &mut Vec<&'a Node>) {
    if let Some(NodeContent::Nodes(nodes)) = &node.content {
        for n in nodes {
            if n.tag == tag {
                out.push(n);
            }
        }
    }
}

fn attr_matches_jid(node: &Node, ours: &Jid) -> bool {
    // Mirrors src/message.rs attr_matches_jid for string attr values.
    let Some(wacore_binary::NodeValue::String(value)) = node.attrs.get("jid") else {
        return false;
    };
    if let Some(parsed) = parse_jid_ref(value) {
        parsed.to_owned() == *ours
    } else {
        value
            .parse::<Jid>()
            .map(|p| p == *ours)
            .unwrap_or(false)
    }
}

fn select_enc_nodes<'a>(node: &'a Node, own: Option<&Jid>) -> Vec<&'a Node> {
    let mut out: Vec<&Node> = Vec::new();
    children(node, "enc", &mut out);
    if let Some(ours) = own {
        let mut participants: Vec<&Node> = Vec::new();
        children(node, "participants", &mut participants);
        for p in participants {
            let mut tos: Vec<&Node> = Vec::new();
            children(p, "to", &mut tos);
            for to in tos {
                if attr_matches_jid(to, ours) {
                    children(to, "enc", &mut out);
                }
            }
        }
    }
    out
}

fn opt_u64(node: &Node, key: &str) -> Option<u64> {
    attr_str(node, key).and_then(|s| s.parse::<u64>().ok())
}

struct Payload {
    bucket: &'static str,
    enc_type: EncType,
    ciphertext: Vec<u8>,
    padding_version: u8,
    retry_count: u8,
    enc_index: usize,
    state: Option<String>,
    session_type: Option<String>,
}

fn payload_json(p: &Payload) -> Value {
    json!({
        "bucket": p.bucket,
        "enc_type": p.enc_type.as_wire_str(),
        "ciphertext": hex(&p.ciphertext),
        "padding_version": p.padding_version,
        "retry_count": p.retry_count,
        "enc_index": p.enc_index,
        "state": p.state,
        "session_type": p.session_type,
    })
}

pub fn gen(out: &std::path::Path, checks: &mut Checks) {
    const OWN: &str = "5511000000001@s.whatsapp.net";
    let own_jid = jid(OWN);
    struct Case {
        id: &'static str,
        own: Option<&'static str>,
        node: Node,
    }
    let enc = |attrs: &[(&'static str, &str)], body: Option<&[u8]>| {
        nd(
            "enc",
            attrs,
            match body {
                Some(b) => C::Bytes(b.to_vec()),
                None => C::None,
            },
        )
    };
    let cases: Vec<Case> = vec![
        Case {
            id: "enc.empty",
            own: Some(OWN),
            node: nd("message", &[("id", "E1")], C::Nodes(vec![])),
        },
        Case {
            id: "enc.single_msg",
            own: Some(OWN),
            node: nd(
                "message",
                &[("id", "E2")],
                C::Nodes(vec![enc(&[("type", "msg")], Some(b"cipher1"))]),
            ),
        },
        Case {
            id: "enc.mixed_order",
            own: Some(OWN),
            node: nd(
                "message",
                &[("id", "E3")],
                C::Nodes(vec![
                    enc(&[("type", "pkmsg"), ("v", "2")], Some(b"s1")),
                    enc(&[("type", "skmsg"), ("v", "3"), ("count", "4")], Some(b"g1")),
                ]),
            ),
        },
        Case {
            id: "enc.ordering_violation",
            own: Some(OWN),
            node: nd(
                "message",
                &[("id", "E4")],
                C::Nodes(vec![
                    enc(&[("type", "skmsg")], Some(b"g1")),
                    enc(&[("type", "msg")], Some(b"s1")),
                ]),
            ),
        },
        Case {
            id: "enc.msmsg_bot",
            own: Some(OWN),
            node: nd(
                "message",
                &[("id", "E5")],
                C::Nodes(vec![enc(&[("type", "msmsg")], Some(b"bot"))]),
            ),
        },
        Case {
            id: "enc.unknown_with_bytes",
            own: Some(OWN),
            node: nd(
                "message",
                &[("id", "E6")],
                C::Nodes(vec![enc(&[("type", "frskmsg")], Some(b"custom"))]),
            ),
        },
        Case {
            id: "enc.unknown_no_bytes",
            own: Some(OWN),
            node: nd(
                "message",
                &[("id", "E7")],
                C::Nodes(vec![enc(&[("type", "frskmsg")], None)]),
            ),
        },
        Case {
            id: "enc.missing_type_and_content",
            own: Some(OWN),
            node: nd(
                "message",
                &[("id", "E8")],
                C::Nodes(vec![
                    enc(&[], Some(b"x")),
                    enc(&[("type", "msg")], None),
                ]),
            ),
        },
        Case {
            id: "enc.retry_clamp_and_max",
            own: Some(OWN),
            node: nd(
                "message",
                &[("id", "E9")],
                C::Nodes(vec![
                    enc(&[("type", "msg"), ("count", "2")], Some(b"a")),
                    enc(&[("type", "msg"), ("count", "100")], Some(b"b")),
                    enc(&[("type", "msg"), ("count", "abc")], Some(b"c")),
                ]),
            ),
        },
        Case {
            id: "enc.padding_version_wrap",
            own: Some(OWN),
            node: nd(
                "message",
                &[("id", "E10")],
                C::Nodes(vec![
                    enc(&[("type", "msg"), ("v", "300")], Some(b"a")),
                    enc(&[("type", "msg"), ("v", "bogus")], Some(b"b")),
                ]),
            ),
        },
        Case {
            id: "enc.hide_on_unknown",
            own: Some(OWN),
            node: nd(
                "message",
                &[("id", "E11")],
                C::Nodes(vec![
                    enc(
                        &[("type", "frskmsg"), ("decrypt-fail", "hide")],
                        Some(b"x"),
                    ),
                    enc(&[("type", "msg"), ("decrypt-fail", "show")], Some(b"y")),
                ]),
            ),
        },
        Case {
            id: "enc.annotations",
            own: Some(OWN),
            node: nd(
                "message",
                &[("id", "E12")],
                C::Nodes(vec![enc(
                    &[
                        ("type", "msg"),
                        ("state", "st1"),
                        ("session_type", "sess"),
                    ],
                    Some(b"a"),
                )]),
            ),
        },
        Case {
            id: "enc.per_device_selection",
            own: Some(OWN),
            node: nd(
                "message",
                &[("id", "E13")],
                C::Nodes(vec![
                    enc(&[("type", "msg"), ("count", "1")], Some(b"direct")),
                    nd(
                        "participants",
                        &[],
                        C::Nodes(vec![
                            nd(
                                "to",
                                &[("jid", "5511000000001:0@s.whatsapp.net")],
                                C::Nodes(vec![enc(
                                    &[("type", "pkmsg"), ("count", "2")],
                                    Some(b"mine"),
                                )]),
                            ),
                            nd(
                                "to",
                                &[("jid", "13125550112@s.whatsapp.net")],
                                C::Nodes(vec![enc(
                                    &[("type", "msg"), ("count", "5")],
                                    Some(b"other"),
                                )]),
                            ),
                        ]),
                    ),
                ]),
            ),
        },
        Case {
            id: "enc.per_device_no_own",
            own: None,
            node: nd(
                "message",
                &[("id", "E14")],
                C::Nodes(vec![
                    enc(&[("type", "msg")], Some(b"direct")),
                    nd(
                        "participants",
                        &[],
                        C::Nodes(vec![nd(
                            "to",
                            &[("jid", OWN)],
                            C::Nodes(vec![enc(&[("type", "msg")], Some(b"mine"))]),
                        )]),
                    ),
                ]),
            ),
        },
        Case {
            id: "enc.media_type_first_wins",
            own: Some(OWN),
            node: nd(
                "message",
                &[("id", "E15")],
                C::Nodes(vec![
                    enc(&[("type", "msg"), ("mediatype", "image")], Some(b"a")),
                    nd(
                        "participants",
                        &[],
                        C::Nodes(vec![nd(
                            "to",
                            &[("jid", OWN)],
                            C::Nodes(vec![enc(
                                &[("type", "msg"), ("mediatype", "video")],
                                Some(b"b"),
                            )]),
                        )]),
                    ),
                ]),
            ),
        },
        Case {
            id: "enc.media_type_unknown_value",
            own: Some(OWN),
            node: nd(
                "message",
                &[("id", "E16")],
                C::Nodes(vec![enc(
                    &[("type", "msg"), ("mediatype", "hologram")],
                    Some(b"a"),
                )]),
            ),
        },
        Case {
            id: "enc.enc_index_across_buckets",
            own: Some(OWN),
            node: nd(
                "message",
                &[("id", "E17")],
                C::Nodes(vec![
                    enc(&[("type", "skmsg")], Some(b"g")),
                    enc(&[("type", "zzz")], Some(b"u")),
                    enc(&[("type", "msg")], Some(b"s")),
                ]),
            ),
        },
    ];

    let mut fixtures: Vec<Value> = Vec::new();
    for case in &cases {
        let own = case.own.map(jid);
        let selected = select_enc_nodes(&case.node, own.as_ref());
        // Cross-check the selection rule against the oracle test shape.
        if case.id == "enc.per_device_selection" {
            let counts: Vec<u8> = selected
                .iter()
                .map(|n| {
                    opt_u64(n, "count")
                        .map(|c| c.min(MAX_RETRY_COUNT as u64) as u8)
                        .unwrap_or(0)
                })
                .collect();
            assert_eq!(counts, vec![1, 2], "selection cross-check vs oracle test");
        }
        let cat = categorize_enc_nodes(&selected);
        // Build expected payloads with annotations; cross-check against categorize.
        let mut payloads: Vec<Payload> = Vec::new();
        let mut unknown: Vec<String> = Vec::new();
        let mut max_retry: u8 = 0;
        let mut hide = false;
        for (idx, node) in selected.iter().enumerate() {
            let retry = opt_u64(node, "count")
                .map(|c| c.min(MAX_RETRY_COUNT as u64) as u8)
                .unwrap_or(0);
            max_retry = max_retry.max(retry);
            if attr_str(node, "decrypt-fail").as_deref() == Some("hide") {
                hide = true;
            }
            let Some(type_str) = attr_str(node, "type") else { continue };
            let Some(NodeContent::Bytes(ct)) = &node.content else { continue };
            let padding_version = opt_u64(node, "v").unwrap_or(2) as u8;
            let Some(enc_type) = EncType::from_wire(&type_str) else {
                unknown.push(type_str);
                continue;
            };
            let bucket = if enc_type.is_bot_secret() {
                "bot"
            } else if enc_type.is_session() {
                "session"
            } else {
                "group"
            };
            payloads.push(Payload {
                bucket,
                enc_type,
                ciphertext: ct.clone(),
                padding_version,
                retry_count: retry,
                enc_index: idx,
                state: attr_str(node, "state"),
                session_type: attr_str(node, "session_type"),
            });
        }
        let by_bucket = |name: &str| -> Vec<&Payload> {
            payloads.iter().filter(|p| p.bucket == name).collect()
        };
        assert_eq!(by_bucket("session").len(), cat.session_enc.len(), "{}", case.id);
        assert_eq!(by_bucket("group").len(), cat.group_enc.len(), "{}", case.id);
        assert_eq!(by_bucket("bot").len(), cat.bot_enc.len(), "{}", case.id);
        assert_eq!(unknown, cat.unknown_enc_types, "{}", case.id);
        assert_eq!(max_retry, cat.max_retry_count, "{}", case.id);
        assert_eq!(hide, cat.decrypt_fail_mode == wacore::types::events::DecryptFailMode::Hide, "{}", case.id);
        assert_eq!(cat.has_ordering_violation, {
            !cat.session_enc.is_empty()
                && !cat.group_enc.is_empty()
                && selected.first().is_some_and(|n| attr_str(n, "type").as_deref() == Some("skmsg"))
        }, "{}", case.id);
        for (mine, theirs) in by_bucket("session").iter().zip(cat.session_enc.iter()) {
            assert_eq!(mine.ciphertext, theirs.ciphertext);
            assert_eq!(mine.enc_type, theirs.enc_type);
            assert_eq!(mine.padding_version, theirs.padding_version);
            assert_eq!(mine.retry_count, theirs.retry_count);
        }
        if case.id == "enc.per_device_selection" {
            assert_eq!(own_jid.to_string(), OWN);
        }
        let media_type = selected.iter().find_map(|n| attr_str(n, "mediatype")).map(|v| {
            wacore::types::message::EncMediaType::from(v.as_str())
                .as_str()
                .to_string()
        });
        fixtures.push(json!({
            "id": case.id,
            "own": case.own,
            "node": node_json(&case.node),
            "expect": {
                "payloads": payloads.iter().map(payload_json).collect::<Vec<_>>(),
                "unknown_types": unknown,
                "max_retry_count": max_retry,
                "decrypt_fail_mode": if hide { "hide" } else { "show" },
                "ordering_violation": cat.has_ordering_violation,
                "media_type": media_type,
            }
        }));
        checks.reg(
            "enc.classify",
            "enc.json",
            Some(case.id),
            "classify_enc_nodes: per-device selection, buckets, annotations, media type match oracle",
        );
    }
    // EncType wire table cross-check.
    for wire in ["pkmsg", "msg", "skmsg", "msmsg"] {
        let et = EncType::from_wire(wire).unwrap();
        assert_eq!(et.as_wire_str(), wire);
    }
    assert!(EncType::from_wire("unknown").is_none());
    let doc = json!({"oracle": crate::common::oracle_info(), "cases": fixtures});
    crate::common::write_fixture(out, "enc.json", &doc);
}
