//! Parcel-0 oracle extractor. Every expected byte in the sealed fixtures is
//! produced here by executing the Rust oracle crates; nothing is hand-computed.
//! Inputs (node shapes, wire bytes, fixed keys) are chosen by the test
//! designer; outputs are whatever the oracle does, including asymmetries.
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::collections::BTreeMap;
use std::str::FromStr;
use wacore_binary::consts::{
    NOISE_PATTERN_IK, NOISE_PATTERN_XX, NOISE_PATTERN_XXFALLBACK, WA_CONN_HEADER,
};
use wacore_binary::error::BinaryError;
use wacore_binary::jid::{Jid, Server};
use wacore_binary::marshal::{marshal, marshal_exact, unmarshal_packed_ref, unmarshal_ref};
use wacore_binary::node::{Attrs, Node, NodeContent, NodeValue};
use wacore_binary::token;
use wacore_binary::util;
use wacore_libsignal::protocol::{KeyPair, PrivateKey};
use wacore_noise::framing::{encode_frame, FrameDecoder};
use wacore_noise::{generate_iv, HandshakeUtils, NoiseCipher, NoiseHandshake, NoiseState};

fn hex(b: &[u8]) -> String {
    b.iter().map(|x| format!("{x:02x}")).collect()
}
fn sha(b: &[u8]) -> String {
    hex(&Sha256::digest(b))
}

/// Byte string in fixture form: explicit hex when small, otherwise a
/// repeat descriptor + length + sha256 (runner expands, see README).
fn bytes_json(b: &[u8]) -> Value {
    if b.len() <= 4096 {
        json!({"hex": hex(b), "len": b.len(), "sha256": sha(b)})
    } else {
        json!({"len": b.len(), "sha256": sha(b),
               "prefix_hex": hex(&b[..64]), "suffix_hex": hex(&b[b.len()-64..])})
    }
}

fn jid_json(j: &Jid) -> Value {
    json!({"user": j.user.as_str(), "server": j.server.as_str(),
           "agent": j.agent, "device": j.device, "integrator": j.integrator,
           "display": j.to_string()})
}

fn node_json(n: &Node) -> Value {
    let attrs: Vec<Value> = n
        .attrs
        .iter()
        .map(|(k, v)| {
            let val = match v {
                NodeValue::String(s) => json!({"str": s.as_str()}),
                NodeValue::Jid(j) => json!({"jid": jid_json(j)}),
            };
            json!([k.as_ref(), val])
        })
        .collect();
    let content = match &n.content {
        None => Value::Null,
        Some(NodeContent::String(s)) => json!({"str": s.as_str()}),
        Some(NodeContent::Bytes(b)) => {
            if b.len() <= 4096 {
                json!({"bytes_hex": hex(b)})
            } else {
                json!({"bytes_repeat": {"byte": b[0], "len": b.len(),
                        "all_same": b.iter().all(|&x| x == b[0])}})
            }
        }
        Some(NodeContent::Nodes(ns)) => {
            if ns.len() > 64 && ns.iter().all(|c| c == &ns[0]) {
                json!({"nodes_repeat": {"node": node_json(&ns[0]), "count": ns.len()}})
            } else {
                json!({"nodes": ns.iter().map(node_json).collect::<Vec<_>>()})
            }
        }
    };
    json!({"tag": n.tag.as_ref(), "attrs": attrs, "content": content})
}

fn err_json(e: &BinaryError) -> Value {
    match e {
        BinaryError::InvalidToken(t) => json!({"code":"InvalidToken","token":t}),
        BinaryError::InvalidNode => json!({"code":"InvalidNode"}),
        BinaryError::NonStringKey => json!({"code":"NonStringKey"}),
        BinaryError::AttrParse(m) => json!({"code":"AttrParse","message":m}),
        BinaryError::MissingAttr(m) => json!({"code":"MissingAttr","message":m}),
        BinaryError::InvalidUtf8(u) => json!({"code":"InvalidUtf8",
            "valid_up_to": u.valid_up_to(), "error_len": u.error_len()}),
        BinaryError::Zlib(m) => json!({"code":"Zlib","message":m}),
        BinaryError::Jid(j) => json!({"code":"Jid","message":j.to_string()}),
        BinaryError::UnexpectedEof => json!({"code":"UnexpectedEof"}),
        BinaryError::EmptyData => json!({"code":"EmptyData"}),
        BinaryError::LeftoverData(n) => json!({"code":"LeftoverData","bytes":n}),
        BinaryError::MaxDepthExceeded => json!({"code":"MaxDepthExceeded"}),
        BinaryError::PlanMismatch => json!({"code":"PlanMismatch"}),
        BinaryError::UnexpectedFormatByte(b) => json!({"code":"UnexpectedFormatByte","byte":b}),
        BinaryError::Io(io) => json!({"code":"Io","message":io.to_string()}),
        BinaryError::AttrList(l) => json!({"code":"AttrList",
            "errors": l.iter().map(err_json).collect::<Vec<_>>() }),
    }
}

fn attrs(pairs: Vec<(&str, NodeValue)>) -> Attrs {
    let mut a = Attrs::new();
    for (k, v) in pairs {
        a.push(k.to_string(), v);
    }
    a
}
fn s(v: &str) -> NodeValue {
    NodeValue::from(v)
}
fn jv(j: Jid) -> NodeValue {
    NodeValue::Jid(j)
}
fn node(tag: &str, a: Attrs, c: Option<NodeContent>) -> Node {
    Node::new(tag.to_string(), a, c)
}
fn text(tag: &str, t: &str) -> Node {
    node(tag, Attrs::new(), Some(NodeContent::String(t.into())))
}
fn jid(user: &str, server: Server, agent: u8, device: u16, integrator: u16) -> Jid {
    Jid {
        user: user.into(),
        server,
        agent,
        device,
        integrator,
    }
}

/// One encode+decode case. Records oracle packed bytes, decoded node, and
/// canonical re-encode of the decoded node (may differ from input shape).
fn node_case(id: &str, note: &str, n: Node) -> Value {
    match marshal(&n) {
        Ok(packed) => {
            let exact = marshal_exact(&n).expect("marshal_exact");
            assert_eq!(packed, exact, "{id}: marshal != marshal_exact");
            let decoded = unmarshal_packed_ref(&packed).map(|r| r.to_owned());
            let (dec_json, reenc, dec_err) = match &decoded {
                Ok(d) => {
                    let re = marshal(d).ok();
                    (node_json(d), re.map(|b| bytes_json(&b)), Value::Null)
                }
                Err(e) => (Value::Null, None, err_json(e)),
            };
            json!({"id": id, "note": note, "input_node": node_json(&n),
                   "packed": bytes_json(&packed),
                   "node_bytes": bytes_json(&packed[1..]),
                   "decode_of_packed": dec_json,
                   "decode_error": dec_err,
                   "reencode_of_decoded": reenc,
                   "roundtrip_node_equal": decoded.as_ref().map(|d| *d == n).unwrap_or(false),
                   "roundtrip_bytes_stable": decoded.as_ref()
                       .map(|d| marshal(d).map(|b| b == packed).unwrap_or(false)).unwrap_or(false)})
        }
        Err(e) => json!({"id": id, "note": note, "input_node": node_json(&n),
                         "encode_error": err_json(&e)}),
    }
}

fn decode_case(id: &str, note: &str, wire: Vec<u8>) -> Value {
    // wire = node bytes (no format byte), the unmarshal_ref entrypoint.
    match unmarshal_ref(&wire) {
        Ok(r) => {
            let owned = r.to_owned();
            let re = marshal(&owned)
                .map(|b| bytes_json(&b))
                .unwrap_or(Value::Null);
            json!({"id": id, "note": note, "node_bytes": bytes_json(&wire),
                   "decoded": node_json(&owned), "reencode_packed": re})
        }
        Err(e) => json!({"id": id, "note": note, "node_bytes": bytes_json(&wire),
                         "error": err_json(&e)}),
    }
}

fn binary_nodes() -> Vec<Value> {
    let mut v: Vec<Value> = Vec::new();
    let mut push = |id: &str, note: &str, n: Node| v.push(node_case(id, note, n));

    push(
        "node.bare_token_tag",
        "iq, no attrs, no content",
        node("iq", Attrs::new(), None),
    );
    push(
        "node.bare_unknown_tag",
        "unknown tag goes raw",
        node("xyzzy", Attrs::new(), None),
    );
    push(
        "node.empty_tag",
        "empty tag string",
        node("", Attrs::new(), None),
    );
    push(
        "node.child_ping",
        "iq>ping (urn:xmpp:ping shape)",
        node(
            "iq",
            attrs(vec![
                ("type", s("get")),
                ("xmlns", s("urn:xmpp:ping")),
                ("id", s("1")),
            ]),
            Some(NodeContent::Nodes(vec![node("ping", Attrs::new(), None)])),
        ),
    );
    push(
        "node.text_token_content",
        "string content that is a token",
        text("message", "receipt"),
    );
    push(
        "node.text_raw_content",
        "string content raw bytes",
        text("body", "hello world"),
    );
    push(
        "node.text_empty_content",
        "empty string content",
        text("body", ""),
    );
    push(
        "node.bytes_empty_content",
        "empty bytes content",
        node("enc", Attrs::new(), Some(NodeContent::Bytes(vec![]))),
    );
    push(
        "node.bytes_content",
        "small binary content incl 0x00/0xff",
        node(
            "enc",
            attrs(vec![("v", s("2")), ("type", s("msg"))]),
            Some(NodeContent::Bytes(vec![0, 1, 2, 0x7f, 0x80, 0xfe, 0xff])),
        ),
    );
    push(
        "node.children_empty",
        "empty child list",
        node("iq", Attrs::new(), Some(NodeContent::Nodes(vec![]))),
    );
    push(
        "node.nested3",
        "three levels, attrs at each level",
        node(
            "message",
            attrs(vec![("id", s("ABCDEF0123456789")), ("type", s("text"))]),
            Some(NodeContent::Nodes(vec![
                node(
                    "enc",
                    attrs(vec![("v", s("2")), ("type", s("pkmsg"))]),
                    Some(NodeContent::Bytes((0u8..32).collect())),
                ),
                node(
                    "device-identity",
                    Attrs::new(),
                    Some(NodeContent::Bytes(vec![0xAB; 40])),
                ),
            ])),
        ),
    );
    push(
        "node.attr_order",
        "attr order preserved, not sorted",
        node(
            "iq",
            attrs(vec![("zebra", s("1")), ("id", s("x")), ("apple", s("2"))]),
            None,
        ),
    );
    push(
        "node.attr_duplicate_keys",
        "duplicate keys via push survive encode+decode",
        node(
            "iq",
            attrs(vec![("id", s("first")), ("id", s("second"))]),
            None,
        ),
    );
    push(
        "node.attr_empty_value",
        "empty attr value",
        node("iq", attrs(vec![("id", s(""))]), None),
    );
    push(
        "node.attr_empty_key",
        "empty attr key",
        node("iq", attrs(vec![("", s("v"))]), None),
    );
    push(
        "node.attr_token_values",
        "token attr values incl numeric tokens",
        node(
            "ack",
            attrs(vec![
                ("class", s("message")),
                ("count", s("401")),
                ("offline", s("true")),
                ("t", s("1700000000")),
            ]),
            None,
        ),
    );
    push(
        "node.unicode",
        "UTF-8 multibyte in attr and content",
        node(
            "message",
            attrs(vec![("notify", s("hello ✓"))]),
            Some(NodeContent::String("olá, mundo 🌍 — çãõ".into())),
        ),
    );
    // Packed string classification
    for (id, val) in [
        ("str.nibble_even", "5511000000001"),
        ("str.nibble_odd", "12345"),
        ("str.nibble_punct", "-.0123456789"),
        ("str.nibble_single", "7"),
        ("str.hex_even", "DEADBEEF"),
        ("str.hex_odd", "ABCDE"),
        ("str.hex_lowercase_raw", "deadbeef"),
        ("str.hex_mixed_raw", "DEADbeef"),
        ("str.digits_token_first", "401"),
        ("str.digits_nibble", "402"),
        ("str.plus_raw", "+5511000000001"),
        ("str.space_raw", "12 34"),
    ] {
        push(
            id,
            "attr value classification",
            node("x", attrs(vec![("id", s(val))]), None),
        );
    }
    push(
        "str.nibble_127",
        "packed max length 127 (odd)",
        node("x", attrs(vec![("id", s(&"1".repeat(127)))]), None),
    );
    push(
        "str.nibble_128_raw",
        "128 digits: too long to pack, raw",
        node("x", attrs(vec![("id", s(&"1".repeat(128)))]), None),
    );
    push(
        "str.hex_127",
        "hex packed max 127",
        node(
            "x",
            attrs(vec![("id", s(&format!("{}A", "AB".repeat(63))))]),
            None,
        ),
    );
    push(
        "str.long_200_raw",
        "200-char string raw BINARY_8",
        text("body", &"a".repeat(200)),
    );
    push(
        "str.len_255",
        "string content 255 bytes (BINARY_8 max)",
        text("body", &"b".repeat(255)),
    );
    push(
        "str.len_256",
        "string content 256 bytes (BINARY_20)",
        text("body", &"b".repeat(256)),
    );
    // Bytes content boundaries
    for (id, len) in [
        ("bytes.len_255", 255usize),
        ("bytes.len_256", 256),
        ("bytes.len_512_pattern", 512),
    ] {
        let data: Vec<u8> = (0..len).map(|i| (i % 251) as u8).collect();
        push(
            id,
            "bytes content length boundary",
            node("enc", Attrs::new(), Some(NodeContent::Bytes(data))),
        );
    }
    push(
        "bytes.len_1mib_minus1",
        "BINARY_20 max payload (2^20-1), repeat descriptor",
        node(
            "enc",
            Attrs::new(),
            Some(NodeContent::Bytes(vec![0xAB; (1 << 20) - 1])),
        ),
    );
    push(
        "bytes.len_1mib",
        "BINARY_32 threshold (2^20), repeat descriptor",
        node(
            "enc",
            Attrs::new(),
            Some(NodeContent::Bytes(vec![0xCD; 1 << 20])),
        ),
    );
    // Child-count boundaries (child list header LIST_8/LIST_16)
    for (id, count) in [
        ("children.254", 254usize),
        ("children.255", 255),
        ("children.256", 256),
    ] {
        push(
            id,
            "child count boundary",
            node(
                "iq",
                Attrs::new(),
                Some(NodeContent::Nodes(
                    (0..count)
                        .map(|_| node("ping", Attrs::new(), None))
                        .collect(),
                )),
            ),
        );
    }
    // Attr-count boundary: node list_len = 1 + 2*attrs (+1 content)
    for (id, count) in [("attrs.127", 127usize), ("attrs.128", 128)] {
        let pairs: Vec<(String, NodeValue)> =
            (0..count).map(|i| (format!("k{i}"), s("v"))).collect();
        let mut a = Attrs::new();
        for (k, val) in pairs {
            a.push(k, val);
        }
        push(
            id,
            "attr count crossing node LIST_8/LIST_16",
            node("iq", a, None),
        );
    }
    // Depth: chain of nested single-child nodes
    for (id, depth) in [
        ("depth.20", 20usize),
        ("depth.127", 127),
        ("depth.128", 128),
    ] {
        let mut n = node("leaf", Attrs::new(), None);
        for _ in 0..depth {
            n = node("wrap", Attrs::new(), Some(NodeContent::Nodes(vec![n])));
        }
        // node_json recursion on 128-deep is fine; packed is small.
        push(id, "nesting depth (root depth 0)", n);
    }
    // Realistic stanzas (fictitious ids)
    push(
        "stanza.receipt",
        "receipt with participant JID string",
        node(
            "receipt",
            attrs(vec![
                ("id", s("3EB0ABCDEF0123456789")),
                ("from", s("5511000000001@s.whatsapp.net")),
                ("type", s("read")),
                ("t", s("1700000000")),
            ]),
            None,
        ),
    );
    push(
        "stanza.presence",
        "presence unavailable",
        node("presence", attrs(vec![("type", s("unavailable"))]), None),
    );
    push(
        "stanza.chatstate",
        "chatstate composing with participant device JID typed",
        node(
            "chatstate",
            attrs(vec![
                (
                    "from",
                    jv(jid("120207000000000001", Server::Group, 0, 0, 0)),
                ),
                ("participant", jv(jid("5511000000001", Server::Pn, 0, 3, 0))),
            ]),
            Some(NodeContent::Nodes(vec![node(
                "composing",
                Attrs::new(),
                None,
            )])),
        ),
    );
    push(
        "stanza.enc_fanout",
        "enc fanout shape (v/type/mediatype)",
        node(
            "to",
            attrs(vec![("jid", jv(jid("5511000000001", Server::Pn, 0, 1, 0)))]),
            Some(NodeContent::Nodes(vec![node(
                "enc",
                attrs(vec![
                    ("v", s("2")),
                    ("type", s("msg")),
                    ("mediatype", s("image")),
                ]),
                Some(NodeContent::Bytes((0u8..64).collect())),
            )])),
        ),
    );
    push(
        "node.attr_key_jid_like",
        "attr key classified as JID, decodes rendered",
        node(
            "iq",
            attrs(vec![("5511000000001@s.whatsapp.net", s("v"))]),
            None,
        ),
    );
    push(
        "node.tag_jid_like",
        "tag classified as JID, decodes rendered",
        node("5511000000001@s.whatsapp.net", Attrs::new(), None),
    );
    push(
        "node.content_jid_like",
        "string content JID-looking",
        text("message", "5511000000001:3@s.whatsapp.net"),
    );
    push(
        "node.content_packed_hex",
        "string content hex packed",
        text("message", "DEADBEEF0123"),
    );
    push(
        "node.content_double_token",
        "string content double token",
        text("message", "device-list"),
    );
    v
}

fn jid_cases() -> Vec<Value> {
    let mut v = Vec::new();
    // Typed JID attr values: one per server / device shape.
    let typed: Vec<(&str, Jid)> = vec![
        ("jid.typed.pn", jid("5511000000001", Server::Pn, 0, 0, 0)),
        (
            "jid.typed.pn_device",
            jid("5511000000001", Server::Pn, 0, 3, 0),
        ),
        (
            "jid.typed.pn_device_255",
            jid("5511000000001", Server::Pn, 0, 255, 0),
        ),
        (
            "jid.typed.pn_device_256_err",
            jid("5511000000001", Server::Pn, 0, 256, 0),
        ),
        (
            "jid.typed.pn_agent_inert",
            jid("5511000000001", Server::Pn, 2, 3, 0),
        ),
        (
            "jid.typed.lid",
            jid("123456789012345", Server::Lid, 0, 0, 0),
        ),
        (
            "jid.typed.lid_device",
            jid("123456789012345", Server::Lid, 0, 2, 0),
        ),
        (
            "jid.typed.hosted",
            jid("5511000000001", Server::Hosted, 0, 0, 0),
        ),
        (
            "jid.typed.hosted_device",
            jid("5511000000001", Server::Hosted, 0, 99, 0),
        ),
        (
            "jid.typed.hosted_lid_device",
            jid("123456789012345", Server::HostedLid, 0, 99, 0),
        ),
        (
            "jid.typed.group",
            jid("120207000000000001", Server::Group, 0, 0, 0),
        ),
        (
            "jid.typed.group_legacy",
            jid("5511000000001-1700000000", Server::Group, 0, 0, 0),
        ),
        (
            "jid.typed.group_device_dropped",
            jid("120207000000000001", Server::Group, 0, 4, 0),
        ),
        ("jid.typed.broadcast_status", Jid::status_broadcast()),
        (
            "jid.typed.broadcast_list",
            jid("1234567890", Server::Broadcast, 0, 0, 0),
        ),
        (
            "jid.typed.newsletter",
            jid("120363000000000001", Server::Newsletter, 0, 0, 0),
        ),
        ("jid.typed.bot", jid("123456789", Server::Bot, 0, 0, 0)),
        (
            "jid.typed.bot_agent_device",
            jid("123456789", Server::Bot, 1, 2, 0),
        ),
        (
            "jid.typed.call",
            jid("5511000000001", Server::Call, 0, 0, 0),
        ),
        (
            "jid.typed.msgr_device",
            jid("123456789", Server::Messenger, 0, 5, 0),
        ),
        (
            "jid.typed.interop_no_integrator",
            jid("123456789", Server::Interop, 0, 5, 0),
        ),
        (
            "jid.typed.interop_integrator",
            jid("123456789", Server::Interop, 0, 5, 7),
        ),
        ("jid.typed.empty_user_pn", jid("", Server::Pn, 0, 0, 0)),
        ("jid.typed.psa", jid("0", Server::Pn, 0, 0, 0)),
    ];
    for (id, j) in typed {
        let n = node("x", attrs(vec![("to", jv(j.clone()))]), None);
        let mut c = node_case(id, "typed JID attr value", n);
        c["jid"] = jid_json(&j);
        v.push(c);
    }
    // String attr values that look like JIDs (encoder classification path).
    for (id, val) in [
        ("jid.str.pn", "5511000000001@s.whatsapp.net"),
        ("jid.str.pn_device", "5511000000001:3@s.whatsapp.net"),
        ("jid.str.legacy_cus", "5511000000001@c.us"),
        ("jid.str.legacy_cus_device", "5511000000001:3@c.us"),
        ("jid.str.pn_agent_dropped", "5511000000001.2@s.whatsapp.net"),
        (
            "jid.str.pn_agent_device",
            "5511000000001.2:3@s.whatsapp.net",
        ),
        ("jid.str.lid_dotted_user", "12345.678@lid"),
        ("jid.str.lid_device", "123456789012345:2@lid"),
        ("jid.str.hosted_device", "5511000000001:99@hosted"),
        ("jid.str.group_device", "120207000000000001:4@g.us"),
        ("jid.str.unknown_server", "12345@future.invalid"),
        ("jid.str.unknown_server_device", "12345:4@future.invalid"),
        ("jid.str.device_256", "5511000000001:256@s.whatsapp.net"),
        ("jid.str.device_alpha", "5511000000001:ab@s.whatsapp.net"),
        ("jid.str.underscore_agent", "5511000000001_2@s.whatsapp.net"),
        ("jid.str.empty_user", "@s.whatsapp.net"),
        ("jid.str.empty_server", "12345@"),
        ("jid.str.at_only", "@"),
        ("jid.str.multi_at", "a@b@c"),
        ("jid.str.status_broadcast", "status@broadcast"),
        ("jid.str.server_only", "s.whatsapp.net"),
        (
            "jid.str.long_over_48",
            "1234567890123456789012345678901234567890@s.whatsapp.net",
        ),
    ] {
        let n = node("x", attrs(vec![("to", s(val))]), None);
        let mut c = node_case(id, "string attr value, JID classification", n);
        c["string_value"] = json!(val);
        v.push(c);
    }
    // JID text parse + display (FromStr), incl. failures.
    for (id, input) in [
        ("jid.parse.pn", "5511000000001@s.whatsapp.net"),
        ("jid.parse.legacy", "5511000000001@c.us"),
        ("jid.parse.pn_device", "5511000000001:3@s.whatsapp.net"),
        ("jid.parse.pn_agent", "5511000000001.2@s.whatsapp.net"),
        (
            "jid.parse.pn_agent_device",
            "5511000000001.2:3@s.whatsapp.net",
        ),
        ("jid.parse.lid_dotted", "12345.678@lid"),
        ("jid.parse.lid_device", "123456789012345:2@lid"),
        ("jid.parse.group", "120207000000000001@g.us"),
        ("jid.parse.status", "status@broadcast"),
        ("jid.parse.server_only", "s.whatsapp.net"),
        ("jid.parse.empty_user", "@lid"),
        ("jid.parse.bot_agent", "123456789.1:2@bot"),
        ("jid.parse.device_zero", "5511000000001:0@s.whatsapp.net"),
        ("jid.parse.device_plus", "5511000000001:+3@s.whatsapp.net"),
        (
            "jid.parse.device_huge",
            "5511000000001:70000@s.whatsapp.net",
        ),
        ("jid.parse.agent_huge", "5511000000001.300@s.whatsapp.net"),
        ("jid.parse.unknown_server", "12345@future.invalid"),
        ("jid.parse.no_at_unknown", "future.invalid"),
        ("jid.parse.empty", ""),
        ("jid.parse.device_alpha", "5511000000001:ab@s.whatsapp.net"),
        ("jid.parse.interop", "123456789:5@interop"),
        ("jid.parse.hosted_lid", "123456789012345:99@hosted.lid"),
        ("jid.parse.msgr", "123456789:5@msgr"),
        ("jid.parse.newsletter", "120363000000000001@newsletter"),
    ] {
        match Jid::from_str(input) {
            Ok(j) => v.push(json!({"id": id, "input": input, "parsed": jid_json(&j),
                                   "display_roundtrip": Jid::from_str(&j.to_string())
                                       .map(|r| r == j).unwrap_or(false)})),
            Err(e) => v.push(json!({"id": id, "input": input,
                                    "error": {"code": "JidError", "message": e.to_string()}})),
        }
    }
    v
}

fn decode_only() -> Vec<Value> {
    // Hand-built node bytes (no format byte). Token constants from oracle.
    let (le, l8, l16) = (token::LIST_EMPTY, token::LIST_8, token::LIST_16);
    let (b8, b20, b32) = (token::BINARY_8, token::BINARY_20, token::BINARY_32);
    let (jp, ad, fb, io) = (
        token::JID_PAIR,
        token::AD_JID,
        token::FB_JID,
        token::INTEROP_JID,
    );
    let (hx, nb) = (token::HEX_8, token::NIBBLE_8);
    // token ids: iq=25? resolved via oracle lookup at runtime below.
    let tok = |name: &str| match token::index_of_token(name) {
        Some(token::TokenKind::Single(i)) => vec![i],
        Some(token::TokenKind::Double(d, i)) => vec![token::DICTIONARY_0 + d, i],
        None => panic!("no token {name}"),
    };
    let raw = |s: &str| {
        let mut v = vec![b8, s.len() as u8];
        v.extend(s.bytes());
        v
    };
    let mut cases: Vec<(String, String, Vec<u8>)> = Vec::new();
    let mut add = |id: &str, note: &str, wire: Vec<u8>| cases.push((id.into(), note.into(), wire));

    // LIST_16 header for a 1-element node; BINARY_20/32 small strings.
    let mut w = vec![l16, 0, 1];
    w.extend(tok("iq"));
    add("wire.list16_small", "non-canonical LIST_16", w);
    let mut w = vec![l8, 3];
    w.extend(tok("iq"));
    w.extend(tok("id"));
    w.extend([b20, 0, 0, 3]);
    w.extend(b"abc");
    add("wire.binary20_small_attr", "BINARY_20 small attr value", w);
    let mut w = vec![l8, 3];
    w.extend(tok("iq"));
    w.extend(tok("id"));
    w.extend([b32, 0, 0, 0, 3]);
    w.extend(b"abc");
    add("wire.binary32_small_attr", "BINARY_32 small attr value", w);
    let mut w = vec![l8, 2];
    w.extend(tok("message"));
    w.extend([b20, 0, 0, 5]);
    w.extend(b"hello");
    add(
        "wire.binary20_content_is_bytes",
        "BINARY_20 content decodes as bytes",
        w,
    );
    // Token 0 (empty string token) as tag / attr value / content.
    add("wire.token0_tag", "single token 0 as tag", vec![l8, 1, 0]);
    let mut w = vec![l8, 3];
    w.extend(tok("iq"));
    w.extend(tok("id"));
    w.push(0);
    add("wire.token0_attr_value", "single token 0 as attr value", w);
    let mut w = vec![l8, 2];
    w.extend(tok("message"));
    w.push(0);
    add("wire.token0_content", "single token 0 as content", w);
    // LIST_EMPTY attr value -> empty string; content list empty -> no content.
    let mut w = vec![l8, 3];
    w.extend(tok("iq"));
    w.extend(tok("id"));
    w.push(le);
    add("wire.list_empty_attr_value", "LIST_EMPTY attr value", w);
    let mut w = vec![l8, 2];
    w.extend(tok("iq"));
    w.push(le);
    add("wire.list_empty_content", "LIST_EMPTY content", w);
    let mut w = vec![l8, 2];
    w.extend(tok("iq"));
    w.extend([l8, 0]);
    add("wire.list8_zero_content", "LIST_8 0 content", w);
    // JID_PAIR forms
    let mut w = vec![l8, 3];
    w.extend(raw("x"));
    w.extend(tok("to"));
    w.push(jp);
    w.push(le);
    w.extend(tok("s.whatsapp.net"));
    add("wire.jid_pair_empty_user", "JID_PAIR empty user", w);
    let mut w = vec![l8, 3];
    w.extend(raw("x"));
    w.extend(tok("to"));
    w.push(jp);
    w.extend(raw("12345"));
    w.extend(raw("future.invalid"));
    add(
        "wire.jid_pair_unknown_server_err",
        "JID_PAIR unknown server",
        w,
    );
    let mut w = vec![l8, 3];
    w.extend(raw("x"));
    w.extend(tok("to"));
    w.push(jp);
    w.extend(raw("12345"));
    w.extend(raw("c.us"));
    add(
        "wire.jid_pair_legacy_server",
        "JID_PAIR c.us collapses to Pn",
        w,
    );
    // AD_JID domain bytes
    for (id, dom) in [
        ("wire.ad_domain_0_pn", 0u8),
        ("wire.ad_domain_1_lid", 1),
        ("wire.ad_domain_128_hosted", 128),
        ("wire.ad_domain_129_hosted_lid", 129),
        ("wire.ad_domain_130_hosted", 130),
        ("wire.ad_domain_254_hosted", 254),
        ("wire.ad_domain_2_err", 2),
        ("wire.ad_domain_131_err", 131),
        ("wire.ad_domain_255_err", 255),
    ] {
        let mut w = vec![l8, 3];
        w.extend(raw("x"));
        w.extend(tok("to"));
        w.extend([ad, dom, 3]);
        w.extend(raw("5511000000001"));
        add(id, "AD_JID domain byte", w);
    }
    let mut w = vec![l8, 3];
    w.extend(raw("x"));
    w.extend(tok("to"));
    w.extend([ad, 0, 0]);
    w.extend(raw("5511000000001"));
    add("wire.ad_device_zero", "AD_JID device 0", w);
    // FB_JID / INTEROP_JID inbound (with trailing server string)
    let mut w = vec![l8, 3];
    w.extend(raw("x"));
    w.extend(tok("to"));
    w.push(fb);
    w.extend(raw("123456789"));
    w.extend([0, 5]);
    w.extend(raw("msgr"));
    add("wire.fb_jid", "FB_JID inbound", w);
    let mut w = vec![l8, 3];
    w.extend(raw("x"));
    w.extend(tok("to"));
    w.push(fb);
    w.extend(raw("123456789"));
    w.extend([0, 5]);
    w.extend(raw("lid"));
    add("wire.fb_jid_wrong_server_err", "FB_JID wrong server", w);
    let mut w = vec![l8, 3];
    w.extend(raw("x"));
    w.extend(tok("to"));
    w.push(io);
    w.extend(raw("123456789"));
    w.extend([0, 5, 0, 7]);
    w.extend(raw("interop"));
    add(
        "wire.interop_jid_inbound",
        "INTEROP_JID inbound carries server; re-encode drops it",
        w,
    );
    let mut w = vec![l8, 3];
    w.extend(raw("x"));
    w.extend(tok("to"));
    w.push(io);
    w.extend(raw("123456789"));
    w.extend([0, 5, 0, 7]);
    w.extend(raw("lid"));
    add(
        "wire.interop_jid_wrong_server_err",
        "INTEROP_JID wrong server",
        w,
    );
    // Packed odd/even/pad/invalid
    for (id, note, val) in [
        (
            "wire.hex_odd_pad",
            "HEX_8 odd, pad nibble 15",
            vec![hx, 0x83, 0xAB, 0xCD, 0xEF],
        ),
        ("wire.hex_even", "HEX_8 even", vec![hx, 0x02, 0xAB, 0xCD]),
        ("wire.hex_len0", "HEX_8 len 0", vec![hx, 0x00]),
        (
            "wire.hex_len0_half",
            "HEX_8 len 0 with half flag",
            vec![hx, 0x80],
        ),
        (
            "wire.nibble_odd_pad",
            "NIBBLE_8 odd",
            vec![nb, 0x82, 0x12, 0x3F],
        ),
        (
            "wire.nibble_punct",
            "NIBBLE_8 - and .",
            vec![nb, 0x02, 0xAB, 0x12],
        ),
        (
            "wire.nibble_pad_mid",
            "NIBBLE_8 pad nibble mid-string",
            vec![nb, 0x02, 0x1F, 0x23],
        ),
        (
            "wire.nibble_invalid_12_hi",
            "nibble 12 hi",
            vec![nb, 0x01, 0xC0],
        ),
        (
            "wire.nibble_invalid_13_lo",
            "nibble 13 lo",
            vec![nb, 0x01, 0x1D],
        ),
        ("wire.nibble_invalid_14", "nibble 14", vec![nb, 0x01, 0xEE]),
    ] {
        let mut w = vec![l8, 3];
        w.extend(raw("x"));
        w.extend(tok("id"));
        w.extend(val);
        add(id, note, w);
    }
    // Content as JID / token / packed
    let mut w = vec![l8, 2];
    w.extend(tok("message"));
    w.push(jp);
    w.extend(raw("5511000000001"));
    w.extend(tok("s.whatsapp.net"));
    add(
        "wire.jid_pair_content",
        "JID_PAIR as content renders string",
        w,
    );
    let mut w = vec![l8, 2];
    w.extend(tok("message"));
    w.extend([ad, 1, 2]);
    w.extend(raw("123456789012345"));
    add("wire.ad_jid_content", "AD_JID as content renders string", w);
    // Double-token tag + value from each dictionary (first entry of each)
    for d in 0..4u8 {
        let name = token::get_double_token(d, 0).unwrap();
        let w = vec![l8, 1, token::DICTIONARY_0 + d, 0];
        add(
            &format!("wire.dict{d}_tag"),
            &format!("dictionary {d} tag {name:?}"),
            w,
        );
    }
    cases
        .into_iter()
        .map(|(id, note, wire)| decode_case(&id, &note, wire))
        .collect()
}

fn error_cases() -> Vec<Value> {
    let (l8, l16) = (token::LIST_8, token::LIST_16);
    let (b8, b20, b32) = (token::BINARY_8, token::BINARY_20, token::BINARY_32);
    let tok = |name: &str| match token::index_of_token(name) {
        Some(token::TokenKind::Single(i)) => vec![i],
        Some(token::TokenKind::Double(d, i)) => vec![token::DICTIONARY_0 + d, i],
        None => panic!("no token {name}"),
    };
    let mut v: Vec<Value> = Vec::new();
    // entrypoint: unmarshal_ref (node bytes), unmarshal_packed_ref, unpack, check_plain_payload
    let mut add = |id: &str, entry: &str, input: Vec<u8>| {
        let res: Result<Value, BinaryError> = match entry {
            "unmarshal_ref" => unmarshal_ref(&input).map(|r| node_json(&r.to_owned())),
            "unmarshal_packed_ref" => {
                unmarshal_packed_ref(&input).map(|r| node_json(&r.to_owned()))
            }
            "unpack" => util::unpack(&input).map(|c| json!({"node_bytes": bytes_json(&c)})),
            "check_plain_payload" => util::check_plain_payload(&input).map(|_| json!("ok")),
            _ => unreachable!(),
        };
        match res {
            Ok(out) => v.push(json!({"id": id, "entrypoint": entry,
                "input": bytes_json(&input), "ok": out})),
            Err(e) => v.push(json!({"id": id, "entrypoint": entry,
                "input": bytes_json(&input), "error": err_json(&e)})),
        }
    };
    let iq_packed = marshal(&node("iq", Attrs::new(), None)).unwrap();
    add("err.empty_node_bytes", "unmarshal_ref", vec![]);
    add(
        "err.list_empty_node",
        "unmarshal_ref",
        vec![token::LIST_EMPTY],
    );
    add("err.list8_truncated_size", "unmarshal_ref", vec![l8]);
    add("err.list16_truncated_size", "unmarshal_ref", vec![l16, 0]);
    add("err.list_size_no_tag", "unmarshal_ref", vec![l8, 1]);
    add(
        "err.list_empty_tag",
        "unmarshal_ref",
        vec![l8, 1, token::LIST_EMPTY],
    );
    add(
        "err.invalid_token_240_tag",
        "unmarshal_ref",
        vec![l8, 1, 240],
    );
    add(
        "err.invalid_token_244_attr_value",
        "unmarshal_ref",
        [vec![l8, 3], tok("iq"), tok("id"), vec![244]].concat(),
    );
    add(
        "err.non_string_key",
        "unmarshal_ref",
        [vec![l8, 3], tok("iq"), vec![token::LIST_EMPTY, 0]].concat(),
    );
    add(
        "err.attr_truncated_after_key",
        "unmarshal_ref",
        [vec![l8, 3], tok("iq"), tok("id")].concat(),
    );
    add(
        "err.attr_count_overlong",
        "unmarshal_ref",
        [vec![l8, 9], tok("iq")].concat(),
    );
    add(
        "err.binary8_len_exceeds",
        "unmarshal_ref",
        [vec![l8, 2], tok("message"), vec![b8, 100, 1, 2, 3]].concat(),
    );
    add(
        "err.binary20_len_exceeds",
        "unmarshal_ref",
        [vec![l8, 2], tok("message"), vec![b20, 0, 1, 0, 1, 2, 3]].concat(),
    );
    add(
        "err.binary32_len_exceeds",
        "unmarshal_ref",
        [
            vec![l8, 2],
            tok("message"),
            vec![b32, 0x7f, 0xff, 0xff, 0xff, 1],
        ]
        .concat(),
    );
    add(
        "err.binary20_truncated_len",
        "unmarshal_ref",
        [vec![l8, 2], tok("message"), vec![b20, 0, 1]].concat(),
    );
    add(
        "err.invalid_utf8_attr",
        "unmarshal_ref",
        [vec![l8, 3], tok("iq"), tok("id"), vec![b8, 2, 0xff, 0xfe]].concat(),
    );
    add(
        "err.invalid_utf8_tag",
        "unmarshal_ref",
        vec![l8, 1, b8, 1, 0xff],
    );
    add(
        "err.leftover_one",
        "unmarshal_ref",
        [iq_packed[1..].to_vec(), vec![0]].concat(),
    );
    add(
        "err.leftover_many",
        "unmarshal_ref",
        [iq_packed[1..].to_vec(), vec![1, 2, 3, 4]].concat(),
    );
    add(
        "err.packed_with_format_byte_as_node_bytes",
        "unmarshal_ref",
        iq_packed.clone(),
    );
    // depth 129 chain (root depth 0; cap rejects depth >= 128)
    let mut deep = vec![l8, 1, b8, 4];
    deep.extend(b"leaf");
    for _ in 0..129 {
        let mut w = vec![l8, 2, b8, 4];
        w.extend(b"wrap");
        w.extend([l8, 1]);
        w.extend(deep);
        deep = w;
    }
    add("err.depth_129", "unmarshal_ref", deep);
    // packed entrypoint / format byte
    add("err.packed_empty", "unmarshal_packed_ref", vec![]);
    add("err.packed_format_only", "unmarshal_packed_ref", vec![0]);
    add(
        "err.packed_compressed_format",
        "unmarshal_packed_ref",
        [vec![util::FORMAT_COMPRESSED], iq_packed[1..].to_vec()].concat(),
    );
    add(
        "err.packed_format_1",
        "unmarshal_packed_ref",
        [vec![1], iq_packed[1..].to_vec()].concat(),
    );
    add("ok.packed_plain", "unmarshal_packed_ref", iq_packed.clone());
    add("err.check_plain_empty", "check_plain_payload", vec![]);
    add(
        "err.check_plain_format_only",
        "check_plain_payload",
        vec![0],
    );
    add(
        "err.check_plain_compressed",
        "check_plain_payload",
        vec![2, 1, 2],
    );
    add("ok.check_plain", "check_plain_payload", iq_packed.clone());
    // unpack: plain, odd format bits, compressed, corrupt
    add("ok.unpack_plain", "unpack", iq_packed.clone());
    add(
        "ok.unpack_format_1_is_plain",
        "unpack",
        [vec![1], iq_packed[1..].to_vec()].concat(),
    );
    add("err.unpack_empty", "unpack", vec![]);
    add("ok.unpack_format_only_plain", "unpack", vec![0]);
    let node_bytes = &iq_packed[1..];
    let mut comp = vec![util::FORMAT_COMPRESSED];
    {
        use std::io::Write;
        let mut enc = flate2::write::ZlibEncoder::new(Vec::new(), flate2::Compression::default());
        enc.write_all(node_bytes).unwrap();
        comp.extend(enc.finish().unwrap());
    }
    add("ok.unpack_zlib", "unpack", comp.clone());
    let mut comp3 = comp.clone();
    comp3[0] = 3;
    add("ok.unpack_format_3_is_compressed", "unpack", comp3);
    add(
        "err.unpack_zlib_corrupt",
        "unpack",
        vec![util::FORMAT_COMPRESSED, 0x78, 0x9c, 0xff, 0xff, 0xff],
    );
    add(
        "err.unpack_zlib_truncated",
        "unpack",
        comp[..comp.len() - 2].to_vec(),
    );
    // encode-side errors / limits
    let big_children = node(
        "iq",
        Attrs::new(),
        Some(NodeContent::Nodes(
            (0..65536)
                .map(|_| node("ping", Attrs::new(), None))
                .collect(),
        )),
    );
    v.push(
        json!({"id": "err.encode_children_65536", "entrypoint": "marshal",
        "input_gen": {"nodes_repeat": {"tag": "ping", "count": 65536}},
        "error": err_json(&marshal(&big_children).unwrap_err())}),
    );
    let ok_children = node(
        "iq",
        Attrs::new(),
        Some(NodeContent::Nodes(
            (0..65535)
                .map(|_| node("ping", Attrs::new(), None))
                .collect(),
        )),
    );
    let packed = marshal(&ok_children).unwrap();
    v.push(
        json!({"id": "ok.encode_children_65535", "entrypoint": "marshal",
        "input_gen": {"nodes_repeat": {"tag": "ping", "count": 65535}},
        "packed": bytes_json(&packed)}),
    );
    v
}

fn tokens_fixture() -> Value {
    let single: Vec<Value> = (0..=235u8)
        .map(|i| {
            json!({
        "index": i, "token": token::get_single_token(i)})
        })
        .collect();
    let double: Vec<Value> = (0..4u8)
        .map(|d| {
            json!({
        "dict": d,
        "tokens": (0..=255u8).map(|i| token::get_double_token(d, i)).collect::<Vec<_>>()})
        })
        .collect();
    // lookup direction spot + boundary cases (full table above is the contract)
    let lookups: Vec<Value> = [
        "iq",
        "message",
        "s.whatsapp.net",
        "",
        "xyzzy_not_a_token",
        "401",
        "urn:xmpp:ping",
    ]
    .iter()
    .map(|t| {
        json!({"token": t,
            "lookup": match token::index_of_token(t) {
                Some(token::TokenKind::Single(i)) => json!({"single": i}),
                Some(token::TokenKind::Double(d, i)) => json!({"double": [d, i]}),
                None => Value::Null }})
    })
    .collect();
    json!({
        "dict_version": token::DICT_VERSION,
        "special_tags": {
            "LIST_EMPTY": token::LIST_EMPTY, "DICTIONARY_0": token::DICTIONARY_0,
            "DICTIONARY_1": token::DICTIONARY_1, "DICTIONARY_2": token::DICTIONARY_2,
            "DICTIONARY_3": token::DICTIONARY_3, "INTEROP_JID": token::INTEROP_JID,
            "FB_JID": token::FB_JID, "AD_JID": token::AD_JID, "LIST_8": token::LIST_8,
            "LIST_16": token::LIST_16, "JID_PAIR": token::JID_PAIR, "HEX_8": token::HEX_8,
            "BINARY_8": token::BINARY_8, "BINARY_20": token::BINARY_20,
            "BINARY_32": token::BINARY_32, "NIBBLE_8": token::NIBBLE_8,
            "PACKED_MAX": token::PACKED_MAX},
        "single_byte": single, "double_byte": double, "lookups": lookups,
        "consts": {
            "WA_CONN_HEADER_hex": hex(&WA_CONN_HEADER),
            "NOISE_PATTERN_XX_hex": hex(NOISE_PATTERN_XX.as_bytes()),
            "NOISE_PATTERN_IK_hex": hex(NOISE_PATTERN_IK.as_bytes()),
            "NOISE_PATTERN_XXFALLBACK_hex": hex(NOISE_PATTERN_XXFALLBACK.as_bytes()),
            "FORMAT_PLAIN": util::FORMAT_PLAIN, "FORMAT_COMPRESSED": util::FORMAT_COMPRESSED}
    })
}

fn kp(byte: u8) -> KeyPair {
    let priv_key = PrivateKey::deserialize(&[byte; 32]).unwrap();
    let pub_key = priv_key.public_key().unwrap();
    KeyPair::new(pub_key, priv_key)
}
fn kp_json(name: &str, k: &KeyPair) -> Value {
    json!({"name": name, "private_hex": hex(k.private_key.serialize()),
           "public_hex": hex(k.public_key.public_key_bytes())})
}
fn hs_state(h: &NoiseHandshake) -> Value {
    json!({"hash_hex": hex(h.hash()), "salt_hex": hex(h.salt())})
}

fn noise_state_cases() -> Value {
    let mut cases = Vec::new();
    // generate_iv
    let iv_vecs: Vec<Value> = [0u32, 1, 2, 0x01020304, u32::MAX]
        .iter()
        .map(|c| json!({"counter": c, "iv_hex": hex(&generate_iv(*c))}))
        .collect();
    cases.push(json!({"id": "noise.iv", "vectors": iv_vecs}));
    // X25519 agreement, both directions
    let (a, b) = (kp(0x11), kp(0x22));
    let ab = a.private_key.calculate_agreement(&b.public_key).unwrap();
    let ba = b.private_key.calculate_agreement(&a.public_key).unwrap();
    assert_eq!(ab, ba);
    cases.push(json!({"id": "noise.x25519_agreement",
        "a": kp_json("a", &a), "b": kp_json("b", &b), "shared_hex": hex(&ab)}));
    // Init variants: hash/salt after prologue
    for (id, pattern, prologue) in [
        (
            "noise.init.xx_padded",
            NOISE_PATTERN_XX.as_bytes().to_vec(),
            WA_CONN_HEADER.to_vec(),
        ),
        (
            "noise.init.xx_unpadded",
            b"Noise_XX_25519_AESGCM_SHA256".to_vec(),
            WA_CONN_HEADER.to_vec(),
        ),
        (
            "noise.init.ik",
            NOISE_PATTERN_IK.as_bytes().to_vec(),
            WA_CONN_HEADER.to_vec(),
        ),
        (
            "noise.init.xxfallback",
            NOISE_PATTERN_XXFALLBACK.as_bytes().to_vec(),
            WA_CONN_HEADER.to_vec(),
        ),
        ("noise.init.empty_pattern", vec![], vec![]),
        (
            "noise.init.short_pattern",
            b"X".to_vec(),
            b"prologue".to_vec(),
        ),
        ("noise.init.long_pattern_33", vec![b'Y'; 33], vec![]),
        (
            "noise.init.xx_empty_prologue",
            NOISE_PATTERN_XX.as_bytes().to_vec(),
            vec![],
        ),
    ] {
        let st = NoiseState::new(&pattern, &prologue).unwrap();
        cases.push(json!({"id": id, "pattern_hex": hex(&pattern),
            "prologue_hex": hex(&prologue),
            "hash_hex": hex(st.hash()), "salt_hex": hex(st.salt())}));
    }
    // Encrypt/decrypt/mix_key trace with counter reset on mix_key
    let mut enc = NoiseState::new(NOISE_PATTERN_XX.as_bytes(), &WA_CONN_HEADER).unwrap();
    let mut steps = Vec::new();
    let rec = |steps: &mut Vec<Value>, op: &str, st: &NoiseState, out: Option<&[u8]>| {
        steps.push(
            json!({"op": op, "hash_hex": hex(st.hash()), "salt_hex": hex(st.salt()),
                          "output_hex": out.map(hex)}),
        );
    };
    rec(&mut steps, "init", &enc, None);
    enc.authenticate(&[0xAA; 32]);
    rec(&mut steps, "authenticate(aa*32)", &enc, None);
    let c0 = enc.encrypt(b"first").unwrap();
    rec(&mut steps, "encrypt(first) counter0", &enc, Some(&c0));
    let c1 = enc.encrypt(b"").unwrap();
    rec(&mut steps, "encrypt(empty) counter1", &enc, Some(&c1));
    enc.mix_key(&[0x42; 32]).unwrap();
    rec(&mut steps, "mix_key(42*32) resets counter", &enc, None);
    let c2 = enc.encrypt(b"after mix").unwrap();
    rec(&mut steps, "encrypt(after mix) counter0", &enc, Some(&c2));
    let keys = enc.split().unwrap();
    let w0 = keys.write.encrypt_with_counter(0, b"transport").unwrap();
    let r0 = keys.read.encrypt_with_counter(0, b"transport").unwrap();
    cases.push(
        json!({"id": "noise.state_trace", "pattern_hex": hex(NOISE_PATTERN_XX.as_bytes()),
        "prologue_hex": hex(&WA_CONN_HEADER), "steps": steps,
        "split_write_counter0_hex": hex(&w0), "split_read_counter0_hex": hex(&r0),
        "split_plaintext": "transport"}),
    );
    // Mirror decrypt of the same trace ciphertexts
    let mut dec = NoiseState::new(NOISE_PATTERN_XX.as_bytes(), &WA_CONN_HEADER).unwrap();
    dec.authenticate(&[0xAA; 32]);
    let p0 = dec.decrypt(&c0).unwrap();
    let p1 = dec.decrypt(&c1).unwrap();
    dec.mix_key(&[0x42; 32]).unwrap();
    let p2 = dec.decrypt(&c2).unwrap();
    cases.push(json!({"id": "noise.state_trace_decrypt_mirror",
        "plaintexts_hex": [hex(&p0), hex(&p1), hex(&p2)]}));
    // Tamper / too-short
    let mut dec2 = NoiseState::new(NOISE_PATTERN_XX.as_bytes(), &WA_CONN_HEADER).unwrap();
    dec2.authenticate(&[0xAA; 32]);
    let mut bad = c0.clone();
    bad[0] ^= 1;
    let e1 = dec2.decrypt(&bad).unwrap_err();
    let mut dec3 = NoiseState::new(NOISE_PATTERN_XX.as_bytes(), &WA_CONN_HEADER).unwrap();
    let mut out = Vec::new();
    let e2 = dec3.decrypt_into(&[0u8; 15], &mut out).unwrap_err();
    let e3 = dec3.decrypt(&[0u8; 15]).unwrap_err();
    cases.push(json!({"id": "noise.state_errors",
        "tampered_ciphertext_error": e1.to_string(),
        "decrypt_into_too_short_error": e2.to_string(),
        "decrypt_too_short_error": e3.to_string()}));
    // NoiseCipher counters
    let cipher = NoiseCipher::new(&[0x42; 32]).unwrap();
    let vecs: Vec<Value> = [
        (0u32, &b"hello"[..]),
        (1, b"hello"),
        (2, b""),
        (0x01020304, b"counter iv"),
        (u32::MAX, b"max counter"),
    ]
    .iter()
    .map(|(c, pt)| {
        json!({"counter": c, "plaintext_hex": hex(pt),
            "ciphertext_hex": hex(&cipher.encrypt_with_counter(*c, pt).unwrap())})
    })
    .collect();
    let ct = cipher.encrypt_with_counter(0, b"hello").unwrap();
    let mut wrong_counter = ct.clone();
    let e_wrong = cipher
        .decrypt_in_place_with_counter(1, &mut wrong_counter)
        .unwrap_err();
    let mut truncated = ct[..10].to_vec();
    let e_trunc = cipher
        .decrypt_in_place_with_counter(0, &mut truncated)
        .unwrap_err();
    cases.push(
        json!({"id": "noise.cipher", "key_hex": hex(&[0x42; 32]), "vectors": vecs,
        "wrong_counter_error": e_wrong.to_string(),
        "truncated_error": e_trunc.to_string()}),
    );
    json!({"cases": cases})
}

fn noise_xx() -> Value {
    let client_static = kp(0x11);
    let client_eph = kp(0x22);
    let server_static = kp(0x33);
    let server_eph = kp(0x44);
    let payload: &[u8] = b"parcel0-login-payload";
    let cert_chain = wacore_noise::test_util::build_cert_chain_bytes(
        server_static.public_key.public_key_bytes(),
    );
    let mut steps: Vec<Value> = Vec::new();
    let mut step = |side: &str, op: &str, h: &NoiseHandshake, out: Option<&[u8]>| {
        steps.push(json!({"side": side, "op": op, "state": hs_state(h),
                          "output_hex": out.map(hex)}));
    };
    // Client
    let mut client = NoiseHandshake::new(NOISE_PATTERN_XX, &WA_CONN_HEADER).unwrap();
    step("client", "init XX prologue=WA_CONN_HEADER", &client, None);
    client.authenticate(client_eph.public_key.public_key_bytes());
    step("client", "authenticate(client_eph_pub)", &client, None);
    let client_hello_msg =
        HandshakeUtils::build_client_hello(client_eph.public_key.public_key_bytes());
    let client_hello = waproto::codec::handshake_message_to_vec(&client_hello_msg);
    // Server
    let mut server = NoiseHandshake::new(NOISE_PATTERN_XX, &WA_CONN_HEADER).unwrap();
    server.authenticate(client_eph.public_key.public_key_bytes());
    step("server", "authenticate(client_eph_pub)", &server, None);
    server.authenticate(server_eph.public_key.public_key_bytes());
    step("server", "authenticate(server_eph_pub)", &server, None);
    server
        .mix_shared_secret(
            server_eph.private_key.serialize(),
            client_eph.public_key.public_key_bytes(),
        )
        .unwrap();
    step(
        "server",
        "mix ee DH(server_eph, client_eph_pub)",
        &server,
        None,
    );
    let enc_static = server
        .encrypt(server_static.public_key.public_key_bytes())
        .unwrap();
    step(
        "server",
        "encrypt(server_static_pub)",
        &server,
        Some(&enc_static),
    );
    server
        .mix_shared_secret(
            server_static.private_key.serialize(),
            client_eph.public_key.public_key_bytes(),
        )
        .unwrap();
    step(
        "server",
        "mix es DH(server_static, client_eph_pub)",
        &server,
        None,
    );
    let enc_cert = server.encrypt(&cert_chain).unwrap();
    step("server", "encrypt(cert_chain)", &server, Some(&enc_cert));
    let server_hello_msg = {
        let mut proto = waproto::whatsapp::HandshakeMessage::default();
        proto.server_hello = waproto::protobuf::MessageField::some({
            let mut sh = waproto::whatsapp::handshake_message::ServerHello::default();
            sh.ephemeral = Some(server_eph.public_key.public_key_bytes().to_vec());
            sh.r#static = Some(enc_static.clone());
            sh.payload = Some(enc_cert.clone());
            sh
        });
        proto
    };
    let server_hello = waproto::codec::handshake_message_to_vec(&server_hello_msg);
    // Client processes server hello (mirrors process_xx_server_hello_into)
    let (seph, sstatic_ct, cert_ct) = HandshakeUtils::parse_server_hello(&server_hello).unwrap();
    client.authenticate(&seph);
    step("client", "authenticate(server_eph_pub)", &client, None);
    client
        .mix_shared_secret(client_eph.private_key.serialize(), &seph)
        .unwrap();
    step(
        "client",
        "mix ee DH(client_eph, server_eph_pub)",
        &client,
        None,
    );
    let static_pt = client.decrypt(&sstatic_ct).unwrap();
    step(
        "client",
        "decrypt(server_static)",
        &client,
        Some(&static_pt),
    );
    let static_arr: [u8; 32] = static_pt.clone().try_into().unwrap();
    client
        .mix_shared_secret(client_eph.private_key.serialize(), &static_arr)
        .unwrap();
    step(
        "client",
        "mix es DH(client_eph, server_static_pub)",
        &client,
        None,
    );
    let cert_pt = client.decrypt(&cert_ct).unwrap();
    step("client", "decrypt(cert_chain)", &client, Some(&cert_pt));
    assert_eq!(cert_pt, cert_chain);
    let strict = HandshakeUtils::verify_server_cert(&cert_pt, &static_arr);
    let enc_client_static = client
        .encrypt(client_static.public_key.public_key_bytes())
        .unwrap();
    step(
        "client",
        "encrypt(client_static_pub)",
        &client,
        Some(&enc_client_static),
    );
    client
        .mix_shared_secret(client_static.private_key.serialize(), &seph)
        .unwrap();
    step(
        "client",
        "mix se DH(client_static, server_eph_pub)",
        &client,
        None,
    );
    let enc_payload = client.encrypt(payload).unwrap();
    step("client", "encrypt(payload)", &client, Some(&enc_payload));
    let client_finish_msg =
        HandshakeUtils::build_client_finish(enc_client_static.clone(), enc_payload.clone());
    let client_finish = waproto::codec::handshake_message_to_vec(&client_finish_msg);
    // Server processes client finish
    let cf = waproto::codec::handshake_message_decode(&client_finish)
        .unwrap()
        .client_finish
        .into_option()
        .unwrap();
    let client_static_pt = server.decrypt(cf.r#static.as_ref().unwrap()).unwrap();
    step(
        "server",
        "decrypt(client_static)",
        &server,
        Some(&client_static_pt),
    );
    let client_static_arr: [u8; 32] = client_static_pt.clone().try_into().unwrap();
    server
        .mix_shared_secret(server_eph.private_key.serialize(), &client_static_arr)
        .unwrap();
    step(
        "server",
        "mix se DH(server_eph, client_static_pub)",
        &server,
        None,
    );
    let payload_pt = server.decrypt(cf.payload.as_ref().unwrap()).unwrap();
    step("server", "decrypt(payload)", &server, Some(&payload_pt));
    assert_eq!(payload_pt, payload);
    let (client_write, client_read) = client.finish().unwrap();
    let (server_read, server_write) = server.finish().unwrap(); // responder swaps split pair
                                                                // Transport messages both directions, counters 0..2; one carries a packed node.
    let stanza = marshal(&node(
        "iq",
        attrs(vec![("type", s("get")), ("id", s("1"))]),
        Some(NodeContent::Nodes(vec![node("ping", Attrs::new(), None)])),
    ))
    .unwrap();
    let mut transport = Vec::new();
    for (i, pt) in [&b"hello after xx"[..], b"", &stanza[..]]
        .iter()
        .enumerate()
    {
        let ct = client_write.encrypt_with_counter(i as u32, pt).unwrap();
        let mut buf = ct.clone();
        server_read
            .decrypt_in_place_with_counter(i as u32, &mut buf)
            .unwrap();
        assert_eq!(&buf, pt);
        transport.push(json!({"direction": "client_to_server", "counter": i,
            "plaintext_hex": hex(pt), "ciphertext_hex": hex(&ct),
            "frame_with_wa_header_hex": hex(&encode_frame(&ct, Some(&WA_CONN_HEADER)).unwrap()),
            "frame_no_header_hex": hex(&encode_frame(&ct, None).unwrap())}));
    }
    for (i, pt) in [&b"reply"[..], b"second"].iter().enumerate() {
        let ct = server_write.encrypt_with_counter(i as u32, pt).unwrap();
        let mut buf = ct.clone();
        client_read
            .decrypt_in_place_with_counter(i as u32, &mut buf)
            .unwrap();
        assert_eq!(&buf, pt);
        transport.push(json!({"direction": "server_to_client", "counter": i,
            "plaintext_hex": hex(pt), "ciphertext_hex": hex(&ct)}));
    }
    // Tamper cases replayed from scratch with same fixed keys.
    let tamper = |mutate: &dyn Fn(&mut Vec<u8>, &mut Vec<u8>)| -> String {
        let mut c = NoiseHandshake::new(NOISE_PATTERN_XX, &WA_CONN_HEADER).unwrap();
        c.authenticate(client_eph.public_key.public_key_bytes());
        let (eph, mut sct, mut cct) = (seph.clone(), sstatic_ct.clone(), cert_ct.clone());
        mutate(&mut sct, &mut cct);
        c.authenticate(&eph);
        c.mix_shared_secret(client_eph.private_key.serialize(), &eph)
            .unwrap();
        match c.decrypt(&sct) {
            Err(e) => return e.to_string(),
            Ok(pt) => {
                let arr: [u8; 32] = match pt.try_into() {
                    Ok(a) => a,
                    Err(_) => return "InvalidKeyLength".into(),
                };
                c.mix_shared_secret(client_eph.private_key.serialize(), &arr)
                    .unwrap();
                match c.decrypt(&cct) {
                    Err(e) => e.to_string(),
                    Ok(_) => "ok".into(),
                }
            }
        }
    };
    let e_static_tamper = tamper(&|sct, _| sct[0] ^= 1);
    let e_cert_tamper = tamper(&|_, cct| {
        let n = cct.len();
        cct[n - 1] ^= 1;
    });
    // parse_server_hello errors
    let parse_err = |bytes: &[u8]| {
        HandshakeUtils::parse_server_hello(bytes)
            .map(|_| "ok".to_string())
            .unwrap_or_else(|e| e.to_string())
    };
    let empty_hello =
        waproto::codec::handshake_message_to_vec(&waproto::whatsapp::HandshakeMessage::default());
    let short_eph_hello = {
        let mut proto = waproto::whatsapp::HandshakeMessage::default();
        proto.server_hello = waproto::protobuf::MessageField::some({
            let mut sh = waproto::whatsapp::handshake_message::ServerHello::default();
            sh.ephemeral = Some(vec![1, 2, 3]);
            sh.r#static = Some(vec![0; 48]);
            sh.payload = Some(vec![0; 16]);
            sh
        });
        waproto::codec::handshake_message_to_vec(&proto)
    };
    json!({
        "keys": [kp_json("client_static", &client_static), kp_json("client_ephemeral", &client_eph),
                 kp_json("server_static", &server_static), kp_json("server_ephemeral", &server_eph)],
        "prologue_hex": hex(&WA_CONN_HEADER),
        "pattern_hex": hex(NOISE_PATTERN_XX.as_bytes()),
        "client_payload_hex": hex(payload),
        "cert_chain_plaintext_hex": hex(&cert_chain),
        "cert_chain_note": "zero-signed fixture from wacore-noise test_util; leaf key = server static",
        "strict_verify_server_cert_error": strict.map(|_| "ok".to_string())
            .unwrap_or_else(|e| e.to_string()),
        "steps": steps,
        "client_hello_hex": hex(&client_hello),
        "server_hello_hex": hex(&server_hello),
        "client_finish_hex": hex(&client_finish),
        "transport": transport,
        "errors": {
            "tampered_encrypted_static": e_static_tamper,
            "tampered_encrypted_cert": e_cert_tamper,
            "parse_server_hello_empty": parse_err(&[]),
            "parse_server_hello_no_server_hello": parse_err(&empty_hello),
            "parse_server_hello_short_ephemeral": parse_err(&short_eph_hello),
            "parse_server_hello_garbage": parse_err(&[0xff, 0xff, 0xff]),
        }
    })
}

fn framing_cases() -> Value {
    let mut cases = Vec::new();
    for (id, payload, header) in [
        ("frame.empty_no_header", &b""[..], None),
        ("frame.small_no_header", b"abc", None),
        ("frame.small_wa_header", b"abc", Some(&WA_CONN_HEADER[..])),
        ("frame.len_256", &[0x5Au8; 256][..], None),
    ] {
        cases.push(json!({"id": id, "payload_hex": hex(payload),
            "header_hex": header.map(hex),
            "framed_hex": hex(&encode_frame(payload, header).unwrap())}));
    }
    let big = vec![0xABu8; 0x010203];
    cases.push(json!({"id": "frame.len_0x010203", "payload_len": big.len(),
        "payload_byte": 0xAB, "framed_prefix_hex": hex(&encode_frame(&big, None).unwrap()[..3]),
        "framed_sha256": sha(&encode_frame(&big, None).unwrap())}));
    let too_big = vec![0u8; wacore_noise::framing::FRAME_MAX_SIZE];
    cases.push(
        json!({"id": "frame.too_large", "payload_len": too_big.len(),
        "error": encode_frame(&too_big, None).unwrap_err().to_string()}),
    );
    // Decoder: fragmented + coalesced + partial
    let f1 = encode_frame(b"first", None).unwrap();
    let f2 = encode_frame(b"second-frame", None).unwrap();
    let mut dec = FrameDecoder::new();
    let mut events = Vec::new();
    for chunk in [&f1[..2], &f1[2..], &f2[..5]] {
        dec.feed(chunk);
        events.push(json!({"feed_hex": hex(chunk),
            "pending_frame_len": dec.pending_frame_len(),
            "decoded_hex": dec.decode_frame().map(|b| hex(&b))}));
    }
    dec.feed(&f2[5..]);
    events.push(json!({"feed_hex": hex(&f2[5..]),
        "pending_frame_len": dec.pending_frame_len(),
        "decoded_hex": dec.decode_frame().map(|b| hex(&b))}));
    events.push(
        json!({"feed_hex": "", "pending_frame_len": dec.pending_frame_len(),
        "decoded_hex": dec.decode_frame().map(|b| hex(&b))}),
    );
    cases.push(json!({"id": "frame.decoder_fragmented", "events": events}));
    let mut dec2 = FrameDecoder::new();
    let both = [f1.clone(), f2.clone()].concat();
    dec2.feed(&both);
    cases.push(
        json!({"id": "frame.decoder_coalesced", "feed_hex": hex(&both),
        "decoded": [dec2.decode_frame().map(|b| hex(&b)),
                    dec2.decode_frame().map(|b| hex(&b)),
                    dec2.decode_frame().map(|b| hex(&b))]}),
    );
    // Edge routing / handshake header
    let (h_none, used_none) = wacore_noise::build_handshake_header(None);
    let (h_small, used_small) = wacore_noise::build_handshake_header(Some(&[1, 2, 3]));
    let (h_empty, used_empty) = wacore_noise::build_handshake_header(Some(&[]));
    let oversized = vec![0u8; wacore_noise::MAX_EDGE_ROUTING_LEN + 1];
    let (h_over, used_over) = wacore_noise::build_handshake_header(Some(&oversized));
    cases.push(json!({"id": "edge_routing.headers",
        "none": {"header_hex": hex(&h_none), "used": used_none},
        "small_010203": {"header_hex": hex(&h_small), "used": used_small},
        "empty": {"header_hex": hex(&h_empty), "used": used_empty},
        "oversized_fallback": {"header_hex": hex(&h_over), "used": used_over},
        "preintro_small_hex": hex(&wacore_noise::build_edge_routing_preintro(&[1,2,3]).unwrap()),
        "preintro_too_large_error": wacore_noise::build_edge_routing_preintro(&oversized)
            .unwrap_err().to_string()}));
    json!({"cases": cases})
}

fn main() {
    let out = std::env::args()
        .nth(1)
        .expect("usage: extractor <fixtures-dir>");
    std::fs::create_dir_all(&out).unwrap();
    let oracle = json!({
        "repo": "oxidezap/whatsapp-rust",
        "commit": std::env::var("ORACLE_COMMIT").unwrap_or_else(|_| "unknown".into()),
        "crates": ["wacore-binary", "wacore-noise", "wacore-libsignal", "waproto"],
        "note": "all expected bytes produced by executing these crates; inputs are designer-chosen, outputs are oracle-observed"
    });
    let files: Vec<(&str, Value)> = vec![
        (
            "tokens.json",
            json!({"oracle": oracle.clone(), "data": tokens_fixture()}),
        ),
        (
            "binary_nodes.json",
            json!({"oracle": oracle.clone(), "cases": binary_nodes()}),
        ),
        (
            "binary_decode_only.json",
            json!({"oracle": oracle.clone(), "cases": decode_only()}),
        ),
        (
            "binary_errors.json",
            json!({"oracle": oracle.clone(), "cases": error_cases()}),
        ),
        (
            "jids.json",
            json!({"oracle": oracle.clone(), "cases": jid_cases()}),
        ),
        (
            "noise_state.json",
            json!({"oracle": oracle.clone(), "data": noise_state_cases()}),
        ),
        (
            "noise_xx.json",
            json!({"oracle": oracle.clone(), "data": noise_xx()}),
        ),
        (
            "framing.json",
            json!({"oracle": oracle, "data": framing_cases()}),
        ),
    ];
    let mut counts = BTreeMap::new();
    for (name, value) in &files {
        let mut buf = Vec::new();
        let fmt = serde_json::ser::PrettyFormatter::with_indent(b" ");
        let mut ser = serde_json::Serializer::with_formatter(&mut buf, fmt);
        serde::Serialize::serialize(value, &mut ser).unwrap();
        let pretty = String::from_utf8(buf).unwrap();
        // Deep-nesting cases make pretty indentation quadratic; compact those files.
        let text = if pretty.len() > 300_000 {
            serde_json::to_string(value).unwrap() + "\n"
        } else {
            pretty + "\n"
        };
        std::fs::write(format!("{out}/{name}"), &text).unwrap();
        let n = value
            .get("cases")
            .and_then(|c| c.as_array())
            .map(|a| a.len())
            .or_else(|| {
                value
                    .pointer("/data/cases")
                    .and_then(|c| c.as_array())
                    .map(|a| a.len())
            })
            .unwrap_or(1);
        counts.insert(name.to_string(), n);
        println!("{name}: {n} cases, {} bytes", text.len());
    }
    println!("counts: {counts:?}");
}
