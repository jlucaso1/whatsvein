//! Parcel-1 oracle extractor: the whole `wacore-binary` crate.
//! Every expected byte/value in the sealed fixtures is produced here by
//! executing the Rust oracle; inputs are designer-chosen, outputs are
//! oracle-observed, including asymmetries and bugs. Also emits checks.json
//! and checks.md (numbered, neutral format; see ../README.md).
mod api;
mod diag_serde;
mod jids;
mod stream_zlib;

use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::collections::BTreeMap;
use wacore_binary::consts::{
    NOISE_PATTERN_IK, NOISE_PATTERN_XX, NOISE_PATTERN_XXFALLBACK, WA_CONN_HEADER, WA_MAGIC_VALUE,
};
use wacore_binary::error::BinaryError;
use wacore_binary::jid::{Jid, Server};
use wacore_binary::marshal::{marshal, unmarshal_packed_ref, unmarshal_ref};
use wacore_binary::node::{Attrs, Node, NodeContent, NodeValue};
use wacore_binary::token;
use wacore_binary::util;

pub fn hex(b: &[u8]) -> String {
    b.iter().map(|x| format!("{x:02x}")).collect()
}
pub fn sha(b: &[u8]) -> String {
    hex(&Sha256::digest(b))
}

/// Byte string in fixture form: explicit hex when <=4096 bytes, otherwise
/// len+sha256+prefix/suffix (runner compares len+sha256; see README).
pub fn bytes_json(b: &[u8]) -> Value {
    if b.len() <= 4096 {
        json!({"hex": hex(b), "len": b.len(), "sha256": sha(b)})
    } else {
        json!({"len": b.len(), "sha256": sha(b),
               "prefix_hex": hex(&b[..64]), "suffix_hex": hex(&b[b.len()-64..])})
    }
}

/// Input bytes the runner must feed verbatim: hex always (inputs are kept
/// small by construction; large inputs use repeat descriptors instead).
pub fn input_hex(b: &[u8]) -> Value {
    json!({"hex": hex(b), "len": b.len(), "sha256": sha(b)})
}

pub fn jid_json(j: &Jid) -> Value {
    json!({"user": j.user.as_str(), "server": j.server.as_str(),
           "agent": j.agent, "device": j.device, "integrator": j.integrator,
           "display": j.to_string()})
}

pub fn node_json(n: &Node) -> Value {
    // Attrs: collapse long runs of identical pairs to keep fixtures small.
    let pairs: Vec<Value> = n
        .attrs
        .iter()
        .map(|(k, v)| {
            let val = match v {
                NodeValue::String(s) if s.len() > 4096
                    && s.bytes().all(|b| b == s.as_bytes()[0]) =>
                    json!({"str_repeat": {"char": (s.as_bytes()[0] as char).to_string(),
                                          "len": s.len()}}),
                NodeValue::String(s) => json!({"str": s.as_str()}),
                NodeValue::Jid(j) => json!({"jid": jid_json(j)}),
            };
            json!([k.as_ref(), val])
        })
        .collect();
    let attrs = if pairs.len() > 64 && pairs.iter().all(|p| p == &pairs[0]) {
        json!({"attrs_repeat": {"pair": pairs[0], "count": pairs.len()}})
    } else {
        Value::Array(pairs)
    };
    let content = match &n.content {
        None => Value::Null,
        Some(NodeContent::String(s)) => {
            if s.len() > 4096 && s.bytes().all(|b| b == s.as_bytes()[0]) {
                json!({"str_repeat": {"char": (s.as_bytes()[0] as char).to_string(), "len": s.len()}})
            } else {
                json!({"str": s.as_str()})
            }
        }
        Some(NodeContent::Bytes(b)) => {
            if b.len() <= 4096 {
                json!({"bytes_hex": hex(b)})
            } else if b.iter().all(|&x| x == b[0]) {
                json!({"bytes_repeat": {"byte": b[0], "len": b.len(), "all_same": true}})
            } else {
                json!({"bytes_pattern": {"len": b.len(), "sha256": sha(b),
                        "rule": "byte i = (i*31+7) mod 256"}})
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

pub fn err_json(e: &BinaryError) -> Value {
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
        BinaryError::UnexpectedFormatByte(b) => {
            json!({"code":"UnexpectedFormatByte","byte":b})
        }
        BinaryError::Io(io) => json!({"code":"Io","kind":format!("{:?}", io.kind()),
            "message":io.to_string()}),
        BinaryError::AttrList(l) => json!({"code":"AttrList",
            "errors": l.iter().map(err_json).collect::<Vec<_>>() }),
    }
}

pub fn attrs(pairs: Vec<(&str, NodeValue)>) -> Attrs {
    let mut a = Attrs::new();
    for (k, v) in pairs {
        a.push(k.to_string(), v);
    }
    a
}
pub fn s(v: &str) -> NodeValue {
    NodeValue::from(v)
}
pub fn jv(j: Jid) -> NodeValue {
    NodeValue::Jid(j)
}
pub fn node(tag: &str, a: Attrs, c: Option<NodeContent>) -> Node {
    Node::new(tag.to_string(), a, c)
}
pub fn bare(tag: &str) -> Node {
    node(tag, Attrs::new(), None)
}
pub fn text(tag: &str, t: &str) -> Node {
    node(tag, Attrs::new(), Some(NodeContent::String(t.into())))
}
pub fn jid(user: &str, server: Server, agent: u8, device: u16, integrator: u16) -> Jid {
    Jid {
        user: user.into(),
        server,
        agent,
        device,
        integrator,
    }
}
pub fn zlib_compress(data: &[u8]) -> Vec<u8> {
    use std::io::Write;
    let mut e = flate2::write::ZlibEncoder::new(Vec::new(), flate2::Compression::default());
    e.write_all(data).unwrap();
    e.finish().unwrap()
}

/// Numbered check registry. IDs are assigned in registration order.
pub struct Checks {
    pub list: Vec<Value>,
}
impl Checks {
    pub fn new() -> Self {
        Self { list: Vec::new() }
    }
    pub fn reg(&mut self, kind: &str, fixture: &str, case: Option<&str>, assert: &str) {
        let n = self.list.len() + 1;
        self.list.push(json!({"n": n, "id": format!("P1-{n:03}"), "kind": kind,
            "fixture": fixture, "case": case, "assert": assert}));
    }
}

pub fn oracle_meta() -> Value {
    json!({"repo": "oxidezap/whatsapp-rust",
           "commit": std::env::var("ORACLE_COMMIT").unwrap_or_else(|_| "unknown".into()),
           "crates": ["wacore-binary (features=[serde])"],
           "note": "all expected values produced by executing the oracle crate; inputs are designer-chosen, outputs are oracle-observed"})
}

fn node_case(id: &str, note: &str, n: Node) -> Value {
    match marshal(&n) {
        Ok(packed) => {
            let decoded = unmarshal_packed_ref(&packed).map(|r| r.to_owned());
            let (dec_json, reenc, dec_err) = match &decoded {
                Ok(d) => (
                    node_json(d),
                    marshal(d).ok().map(|b| bytes_json(&b)),
                    Value::Null,
                ),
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

fn reg_node_case(ck: &mut Checks, case: &Value) {
    let id = case["id"].as_str().unwrap();
    if case.get("encode_error").is_some() {
        ck.reg("binary.encode_error", "nodes.json", Some(id),
               "marshal(input_node) fails with encode_error exactly (code + payload)");
        return;
    }
    ck.reg("binary.encode", "nodes.json", Some(id),
           "marshal(input_node) == packed byte-a-byte (len+sha256 when large)");
    if case["decode_error"].is_null() {
        ck.reg("binary.decode", "nodes.json", Some(id),
               "decode(packed) == decode_of_packed exactly (tag, ordered attrs incl. duplicates and value kind str/jid, content kind/value)");
        ck.reg("binary.reencode", "nodes.json", Some(id),
               "marshal(decode_of_packed) == reencode_of_decoded byte-a-byte; roundtrip flags as fixture");
    } else {
        ck.reg("binary.decode_error", "nodes.json", Some(id),
               "marshal succeeds but decode(packed) fails with decode_error exactly (pinned asymmetry)");
    }
}

fn deep_node(depth: usize) -> Node {
    let mut n = bare("iq");
    for _ in 0..depth {
        n = node("iq", Attrs::new(), Some(NodeContent::Nodes(vec![n])));
    }
    n
}

fn binary_nodes(ck: &mut Checks) -> Vec<Value> {
    let mut v: Vec<Value> = Vec::new();
    let mut push = |v: &mut Vec<Value>, id: &str, note: &str, n: Node| {
        let c = node_case(id, note, n);
        reg_node_case(ck, &c);
        v.push(c);
    };
    // Tags / basic shapes
    push(&mut v, "node.bare_token_tag", "iq, no attrs/content", bare("iq"));
    push(&mut v, "node.bare_unknown_tag", "unknown tag raw", bare("zzunknown"));
    push(&mut v, "node.empty_tag", "empty tag", bare(""));
    push(&mut v, "node.double_token_tag", "double-byte token tag", bare("read-self"));
    push(&mut v, "node.numeric_tag", "nibble-packed tag", bare("12345"));
    push(&mut v, "node.hex_tag", "hex-packed tag", bare("ABCDEF12"));
    push(&mut v, "node.jid_like_tag", "tag with @ classified as JID", bare("5511000000001@s.whatsapp.net"));
    push(&mut v, "node.unicode_tag", "unicode tag raw utf8", bare("olá-✓"));
    push(&mut v, "node.child_ping", "one child", node("iq", Attrs::new(),
        Some(NodeContent::Nodes(vec![bare("ping")]))));
    push(&mut v, "node.nested3", "3 levels", node("a1", Attrs::new(),
        Some(NodeContent::Nodes(vec![node("b2", Attrs::new(),
            Some(NodeContent::Nodes(vec![text("c3", "deep")])))]))));
    push(&mut v, "node.children_empty", "empty children list vanishes", node("iq", Attrs::new(),
        Some(NodeContent::Nodes(vec![]))));
    push(&mut v, "node.children_mixed", "mixed children", node("iq",
        attrs(vec![("id", s("42"))]),
        Some(NodeContent::Nodes(vec![bare("ping"), text("body", "hello"),
            node("enc", attrs(vec![("type", s("msg"))]),
                 Some(NodeContent::Bytes(vec![1, 2, 3])))]))));
    // Content kinds
    push(&mut v, "content.text_token", "token string content", text("body", "text"));
    push(&mut v, "content.text_raw", "raw string content returns as bytes", text("body", "hello world!"));
    push(&mut v, "content.text_empty", "empty string content", text("body", ""));
    push(&mut v, "content.text_nibble", "nibble content stays string", text("body", "5511-0000.1"));
    push(&mut v, "content.text_hex", "hex content stays string", text("body", "DEADBEEF0123"));
    push(&mut v, "content.text_hex_lower", "lowercase hex is raw", text("body", "deadbeef0123"));
    push(&mut v, "content.text_jid_like", "jid-like content renders jid string",
         text("body", "5511000000001:3@s.whatsapp.net"));
    push(&mut v, "content.text_unicode", "unicode content", text("body", "ação ✓ 123"));
    push(&mut v, "content.bytes_empty", "empty bytes", node("enc", Attrs::new(),
        Some(NodeContent::Bytes(vec![]))));
    push(&mut v, "content.bytes_all_values", "bytes 0..=255", node("enc", Attrs::new(),
        Some(NodeContent::Bytes((0u8..=255).collect()))));
    push(&mut v, "content.bytes_255", "binary8 max", node("enc", Attrs::new(),
        Some(NodeContent::Bytes(vec![7u8; 255]))));
    push(&mut v, "content.bytes_256", "binary20 min", node("enc", Attrs::new(),
        Some(NodeContent::Bytes(vec![7u8; 256]))));
    push(&mut v, "content.bytes_1m_minus1", "binary20 max", node("enc", Attrs::new(),
        Some(NodeContent::Bytes(vec![9u8; (1 << 20) - 1]))));
    push(&mut v, "content.bytes_1m", "binary32 min", node("enc", Attrs::new(),
        Some(NodeContent::Bytes(vec![9u8; 1 << 20]))));
    push(&mut v, "content.bytes_pattern_100k", "pattern bytes", node("enc", Attrs::new(),
        Some(NodeContent::Bytes((0..100_000usize).map(|i| ((i * 31 + 7) % 256) as u8).collect()))));
    // Attrs
    push(&mut v, "attrs.order", "attr order preserved", node("iq",
        attrs(vec![("z", s("1")), ("a", s("2")), ("m", s("3"))]), None));
    push(&mut v, "attrs.duplicates", "duplicate keys preserved", node("iq",
        attrs(vec![("id", s("1")), ("id", s("2")), ("id", s("1"))]), None));
    push(&mut v, "attrs.empty_value", "empty value", node("iq", attrs(vec![("id", s(""))]), None));
    push(&mut v, "attrs.empty_key", "empty key", node("iq", attrs(vec![("", s("v"))]), None));
    push(&mut v, "attrs.token_values", "token values", node("message",
        attrs(vec![("type", s("text")), ("from", s("5511000000001@s.whatsapp.net"))]), None));
    push(&mut v, "attrs.numeric_values", "packed numeric values", node("iq",
        attrs(vec![("t", s("1700000000")), ("count", s("007"))]), None));
    push(&mut v, "attrs.unicode", "unicode key/value", node("iq",
        attrs(vec![("chave", s("valor-✓"))]), None));
    push(&mut v, "attrs.many_24", "24 attrs (auto threshold)", node("iq",
        { let mut a = Attrs::new(); for i in 0..24 { a.push(format!("k{i}"), s("v")); } a }, None));
    push(&mut v, "attrs.many_127", "list_len 255 boundary", node("iq",
        { let mut a = Attrs::new(); for _ in 0..127 { a.push("k".to_string(), s("v")); } a }, None));
    push(&mut v, "attrs.many_128", "list_len 257 LIST_16", node("iq",
        { let mut a = Attrs::new(); for _ in 0..128 { a.push("k".to_string(), s("v")); } a }, None));
    push(&mut v, "attrs.max_32767", "list_len 65535 max", node("iq",
        { let mut a = Attrs::new(); for _ in 0..32767 { a.push("k".to_string(), s("v")); } a }, None));
    push(&mut v, "attrs.over_32768", "list_len 65537 encode error", node("iq",
        { let mut a = Attrs::new(); for _ in 0..32768 { a.push("k".to_string(), s("v")); } a }, None));
    push(&mut v, "attrs.max_plus_content", "32767 attrs + content = 65536 error",
        node("iq", { let mut a = Attrs::new(); for _ in 0..32767 { a.push("k".to_string(), s("v")); } a },
             Some(NodeContent::String("x".into()))));
    // Children count boundaries
    for (id, n) in [("children.254", 254usize), ("children.255", 255), ("children.256", 256),
                    ("children.65535", 65535), ("children.65536", 65536)] {
        push(&mut v, id, "children list_start boundary",
             node("iq", Attrs::new(), Some(NodeContent::Nodes(vec![bare("ping"); n]))));
    }
    // String classification boundaries (attr value position)
    let val = |id: &str, note: &str, value: String| {
        (id.to_string(), note.to_string(),
         node("iq", attrs(vec![("id", NodeValue::String(value.into()))]), None))
    };
    for (id, note, n) in [
        val("str.nibble_even", "nibble even", "123456".into()),
        val("str.nibble_odd", "nibble odd pad", "12345".into()),
        val("str.nibble_dash_dot", "dash/dot nibbles", "1-2.3".into()),
        val("str.nibble_127", "packed max 127", "1".repeat(127)),
        val("str.nibble_128", "128 digits raw", "1".repeat(128)),
        val("str.hex_127", "hex packed max", "A".repeat(127)),
        val("str.hex_128", "128 hex raw", "A".repeat(128)),
        val("str.hex_mixed_digits", "digits+AF hex", "0123456789ABCDEF".into()),
        val("str.digits_are_nibble", "pure digits nibble not hex", "0123456789".into()),
        val("str.raw_255", "raw binary8 max", "x".repeat(255)),
        val("str.raw_256", "raw binary20 min", "x".repeat(256)),
        val("str.raw_1m", "raw binary32 min", "x".repeat(1 << 20)),
        val("str.long_token_like", ">127 skips classification", "iq".repeat(100)),
        val("str.jid_48", "jid-like exactly 48 bytes", format!("{}@s.whatsapp.net", "1".repeat(32))),
        val("str.jid_49", "jid-like 49 bytes raw", format!("{}@s.whatsapp.net", "1".repeat(33))),
        val("str.at_only", "@ alone", "@".into()),
        val("str.at_server_only", "@server", "@s.whatsapp.net".into()),
        val("str.at_unknown_server", "unknown server encodes, decode rejects", "123@unknown.example".into()),
        val("str.multiple_at", "two @", "a@b@c.us".into()),
        val("str.colon_no_at", "colon no @", "123:4".into()),
        val("str.underscore_suffix", "_n suffix stripped?", "123_4@s.whatsapp.net".into()),
        val("str.underscore_nonnumeric", "_x kept", "123_x@s.whatsapp.net".into()),
        val("str.device_nonnumeric", "device non-numeric kept in user", "123:ab@s.whatsapp.net".into()),
        val("str.device_256", "device 256 string path", "123:256@s.whatsapp.net".into()),
        val("str.device_0", "device 0 string path", "123:0@s.whatsapp.net".into()),
        val("str.device_plus", "device +4", "123:+4@s.whatsapp.net".into()),
        val("str.agent_pn", "agent dropped pn", "123.4@s.whatsapp.net".into()),
        val("str.agent_lid", "agent kept as user lid", "123.4@lid".into()),
        val("str.agent_bot", "agent kept bot pair user", "123.4@bot".into()),
        val("str.legacy_cus", "c.us canonicalized", "123@c.us".into()),
        val("str.legacy_cus_device", "c.us device AD", "123:2@c.us".into()),
        val("str.group_device_dropped", "group device dropped", "120207000000000001:3@g.us".into()),
        val("str.newsletter_device", "newsletter device dropped", "120207000000000002:3@newsletter".into()),
        val("str.hosted_device", "hosted AD domain 128", "123:2@hosted".into()),
        val("str.hosted_lid_device", "hosted.lid AD domain 129", "123:2@hosted.lid".into()),
        val("str.msgr_device", "msgr device dropped in pair", "123:2@msgr".into()),
        val("str.interop_string", "interop string pair", "123:2@interop".into()),
        val("str.call_device", "call device dropped", "123:2@call".into()),
        val("str.broadcast_status", "status@broadcast", "status@broadcast".into()),
        val("str.empty_user_group", "empty user g.us", "@g.us".into()),
        val("str.user_underscore_device", "underscore+device", "123_4:2@s.whatsapp.net".into()),
        val("str.user_dot_underscore", "dot agent + underscore", "123.4_5@s.whatsapp.net".into()),
    ] {
        push(&mut v, &id, &note, n);
    }
    // Depth
    for (id, d) in [("depth.126", 126usize), ("depth.127", 127), ("depth.128", 128),
                    ("depth.129", 129), ("depth.300", 300)] {
        push(&mut v, id, "nesting depth (root depth 0, cap 128)", deep_node(d));
    }
    // Realistic stanza shapes
    push(&mut v, "stanza.message_enc", "message with enc child", node("message",
        attrs(vec![("id", s("3EB0ABCDEF0123456789")), ("type", s("text")),
                   ("to", jv(jid("5511000000001", Server::Pn, 0, 0, 0)))]),
        Some(NodeContent::Nodes(vec![node("enc",
            attrs(vec![("v", s("2")), ("type", s("msg"))]),
            Some(NodeContent::Bytes(vec![0xDE; 64])))]))));
    push(&mut v, "stanza.iq_devices", "iq with device list", node("iq",
        attrs(vec![("id", s("1234567890")), ("type", s("get")), ("xmlns", s("usync"))]),
        Some(NodeContent::Nodes(vec![node("list", Attrs::new(),
            Some(NodeContent::Nodes((0..8).map(|i| node("user",
                attrs(vec![("jid", jv(jid(&format!("551100000000{i}"), Server::Pn, 0, i, 0)))]),
                None)).collect())))]))));
    push(&mut v, "stanza.receipt", "receipt", node("receipt",
        attrs(vec![("id", s("ABCDEF0123456789")), ("type", s("read")),
                   ("t", s("1700000000"))]), None));
    v
}

fn decode_case(id: &str, note: &str, wire: Vec<u8>) -> Value {
    match unmarshal_ref(&wire) {
        Ok(r) => {
            let owned = r.to_owned();
            json!({"id": id, "note": note, "node_bytes": input_hex(&wire),
                   "decoded": node_json(&owned),
                   "reencode_packed": marshal(&owned).map(|b| bytes_json(&b)).unwrap_or(Value::Null)})
        }
        Err(e) => json!({"id": id, "note": note, "node_bytes": input_hex(&wire),
                         "error": err_json(&e)}),
    }
}

fn w(bytes: &[u8]) -> Vec<u8> {
    bytes.to_vec()
}

fn decode_only(ck: &mut Checks) -> Vec<Value> {
    // Token indices resolved through the oracle table at extraction time;
    // wire bytes below are designer inputs, decoded output is observed.
    let tok = |t: &str| match token::index_of_token(t) {
        Some(token::TokenKind::Single(i)) => vec![i],
        Some(token::TokenKind::Double(d, i)) => vec![token::DICTIONARY_0 + d, i],
        None => panic!("token {t}"),
    };
    let iq = tok("iq");
    let mut cases: Vec<(String, String, Vec<u8>)> = Vec::new();
    let mut add = |id: &str, note: &str, wire: Vec<u8>| {
        cases.push((id.into(), note.into(), wire));
    };
    // List forms
    add("wire.list16_small", "non-canonical LIST_16 size 1", [vec![249, 0, 1], iq.clone()].concat());
    add("wire.list8_zero", "LIST_8 0 invalid node", w(&[248, 0]));
    add("wire.list_empty_root", "LIST_EMPTY root invalid", w(&[0]));
    add("wire.list16_zero", "LIST_16 0 invalid", w(&[249, 0, 0]));
    add("wire.list_even_no_content_byte", "even list size, missing content", [vec![248, 2], iq.clone()].concat());
    add("wire.attr_count_odd", "list 4 = tag+1 attr+content", {
        let mut x = vec![248, 4];
        x.extend(iq.clone()); x.extend(tok("id")); x.extend(tok("type")); x.extend(tok("text")); x
    });
    // Tag forms
    add("wire.tag_list_empty", "LIST_EMPTY tag", w(&[248, 1, 0]));
    add("wire.tag_binary8_empty", "empty binary tag", w(&[248, 1, 252, 0]));
    add("wire.tag_binary20", "binary20 tag", w(&[248, 1, 253, 0, 0, 2, b'h', b'i']));
    add("wire.tag_binary20_high_bits", "binary20 length high nibble masked", w(&[248, 1, 253, 0xF0, 0, 2, b'h', b'i']));
    add("wire.tag_binary32", "binary32 tag", w(&[248, 1, 254, 0, 0, 0, 2, b'h', b'i']));
    add("wire.tag_nibble", "nibble tag", w(&[248, 1, 255, 0x82, 0x12, 0x3F]));
    add("wire.tag_hex", "hex tag", w(&[248, 1, 251, 2, 0xAB, 0xCD]));
    add("wire.tag_jid_pair", "jid pair as tag renders string", {
        let mut x = vec![248, 1, 250]; x.extend(tok("status")); x.extend(tok("broadcast")); x
    });
    add("wire.tag_invalid_240", "byte 240 invalid token", w(&[248, 1, 240]));
    add("wire.tag_invalid_244", "byte 244 invalid token", w(&[248, 1, 244]));
    add("wire.tag_dict_empty_slot", "dictionary index of empty token", w(&[248, 1, 236, 0]));
    // Attr key/value forms
    add("wire.key_list_empty", "LIST_EMPTY key NonStringKey", w(&[248, 3, iq[0], 0, iq[0]]));
    add("wire.value_list_empty", "LIST_EMPTY value becomes empty string", {
        let mut x = vec![248, 3]; x.extend(iq.clone()); x.extend(tok("id")); x.push(0); x
    });
    add("wire.key_jid_pair", "jid pair key renders string", {
        let mut x = vec![248, 3]; x.extend(iq.clone()); x.push(250);
        x.extend(tok("status")); x.extend(tok("broadcast")); x.extend(tok("text")); x
    });
    add("wire.value_binary_invalid_utf8", "invalid utf8 attr value", {
        let mut x = vec![248, 3]; x.extend(iq.clone()); x.extend(tok("id"));
        x.extend([252, 2, 0xFF, 0xFE]); x
    });
    add("wire.value_binary_overlong_utf8", "overlong utf8 rejected", {
        let mut x = vec![248, 3]; x.extend(iq.clone()); x.extend(tok("id"));
        x.extend([252, 2, 0xC0, 0x80]); x
    });
    add("wire.value_binary_surrogate_utf8", "surrogate utf8 rejected", {
        let mut x = vec![248, 3]; x.extend(iq.clone()); x.extend(tok("id"));
        x.extend([252, 3, 0xED, 0xA0, 0x80]); x
    });
    add("wire.value_nibble_invalid12_hi", "nibble 12 high", {
        let mut x = vec![248, 3]; x.extend(iq.clone()); x.extend(tok("id"));
        x.extend([255, 1, 0xC1]); x
    });
    add("wire.value_nibble_invalid13_lo", "nibble 13 low", {
        let mut x = vec![248, 3]; x.extend(iq.clone()); x.extend(tok("id"));
        x.extend([255, 1, 0x1D]); x
    });
    add("wire.value_nibble_invalid14", "nibble 14", {
        let mut x = vec![248, 3]; x.extend(iq.clone()); x.extend(tok("id"));
        x.extend([255, 1, 0xE1]); x
    });
    add("wire.value_nibble_pad_mid", "pad 15 mid-string becomes NUL", {
        let mut x = vec![248, 3]; x.extend(iq.clone()); x.extend(tok("id"));
        x.extend([255, 2, 0x1F, 0x23]); x
    });
    add("wire.value_nibble_pad_odd_dropped", "odd pad dropped", {
        let mut x = vec![248, 3]; x.extend(iq.clone()); x.extend(tok("id"));
        x.extend([255, 0x82, 0x12, 0x3F]); x
    });
    add("wire.value_nibble_odd_nonpad_last", "odd flag drops real last nibble", {
        let mut x = vec![248, 3]; x.extend(iq.clone()); x.extend(tok("id"));
        x.extend([255, 0x81, 0x12]); x
    });
    add("wire.value_packed_len0", "packed len 0 empty", {
        let mut x = vec![248, 3]; x.extend(iq.clone()); x.extend(tok("id"));
        x.extend([255, 0]); x
    });
    add("wire.value_packed_len0_odd", "packed len 0 odd flag empty", {
        let mut x = vec![248, 3]; x.extend(iq.clone()); x.extend(tok("id"));
        x.extend([251, 0x80]); x
    });
    add("wire.value_hex_all", "hex all glyphs", {
        let mut x = vec![248, 3]; x.extend(iq.clone()); x.extend(tok("id"));
        x.extend([251, 8, 0x01, 0x23, 0x45, 0x67, 0x89, 0xAB, 0xCD, 0xEF]); x
    });
    add("wire.value_dict3", "dictionary 3 token", {
        // find a non-empty dict-3 token via oracle
        let idx = (0u8..=255).find(|&i| token::get_double_token(3, i).is_some_and(|t| !t.is_empty())).unwrap();
        let mut x = vec![248, 3]; x.extend(iq.clone()); x.extend(tok("id"));
        x.extend([239, idx]); x
    });
    // JID wire forms in attr value
    let attr_jid = |form: Vec<u8>| {
        let mut x = vec![248, 3]; x.extend(iq.clone()); x.extend(tok("to")); x.extend(form); x
    };
    add("wire.jid_pair_empty_user", "pair empty user", attr_jid([vec![250, 0], tok("g.us")].concat()));
    add("wire.jid_pair_empty_server", "pair empty server unknown", attr_jid([vec![250], tok("status"), vec![252, 0]].concat()));
    add("wire.jid_pair_list_empty_server", "pair LIST_EMPTY server", attr_jid([vec![250], tok("status"), vec![0]].concat()));
    add("wire.jid_pair_legacy_cus", "pair c.us collapses pn", attr_jid([vec![250, 255, 0x82, 0x12, 0x3F], w(b"\xfc\x04c.us")].concat()));
    add("wire.jid_pair_unknown_server", "pair unknown server AttrParse", attr_jid([vec![250], tok("status"), w(b"\xfc\x03zzz")].concat()));
    add("wire.jid_pair_user_jid_form", "nested jid form as user", attr_jid({
        let mut f = vec![250, 250]; f.extend(tok("status")); f.extend(tok("broadcast"));
        f.extend(tok("g.us")); f
    }));
    for (dom, name) in [(0u8, "pn"), (1, "lid"), (2, "dom2"), (127, "dom127"), (128, "hosted"),
                        (129, "hosted_lid"), (130, "dom130_even_bit7"), (131, "dom131_odd_bit7"),
                        (254, "dom254"), (255, "dom255")] {
        add(&format!("wire.ad_jid_domain_{name}"), "AD domain byte mapping",
            attr_jid([vec![247, dom, 7, 255, 0x82, 0x12, 0x3F]].concat()));
    }
    add("wire.ad_jid_device0", "AD device 0", attr_jid(w(&[247, 0, 0, 255, 0x81, 0x1F])));
    add("wire.ad_jid_empty_user_list", "AD LIST_EMPTY user InvalidNode", attr_jid(w(&[247, 0, 1, 0])));
    add("wire.ad_jid_empty_user_binary", "AD empty binary user ok", attr_jid(w(&[247, 0, 1, 252, 0])));
    add("wire.fb_jid_msgr", "FB_JID msgr", attr_jid([vec![246, 255, 0x82, 0x12, 0x3F, 0, 9], tok("msgr")].concat()));
    add("wire.fb_jid_wrong_server", "FB_JID wrong server", attr_jid([vec![246, 255, 0x82, 0x12, 0x3F, 0, 9], tok("g.us")].concat()));
    add("wire.fb_jid_empty_user", "FB_JID empty user", attr_jid([vec![246, 0, 0, 9], tok("msgr")].concat()));
    add("wire.interop_jid_full", "INTEROP with server inbound", attr_jid(
        [vec![245, 255, 0x82, 0x12, 0x3F, 0, 9, 0x01, 0x02], w(b"\xfc\x07interop")].concat()));
    add("wire.interop_jid_no_server", "INTEROP outbound form rejected inbound (next token eaten)",
        attr_jid(w(&[245, 255, 0x82, 0x12, 0x3F, 0, 9, 0x01, 0x02])));
    add("wire.interop_jid_wrong_server", "INTEROP wrong server", attr_jid(
        [vec![245, 255, 0x82, 0x12, 0x3F, 0, 9, 0, 2], tok("msgr")].concat()));
    add("wire.interop_jid_empty_user", "INTEROP empty user", attr_jid(
        [vec![245, 0, 0, 9, 0, 2], w(b"\xfc\x07interop")].concat()));
    // Content forms
    let content = |form: Vec<u8>| {
        let mut x = vec![248, 2]; x.extend(iq.clone()); x.extend(form); x
    };
    add("wire.content_list_empty", "LIST_EMPTY content none", content(w(&[0])));
    add("wire.content_list8_zero", "LIST_8 0 content none", content(w(&[248, 0])));
    add("wire.content_list16_zero", "LIST_16 0 content", content(w(&[249, 0, 0])));
    add("wire.content_binary_invalid_utf8", "binary content opaque", content(w(&[252, 3, 0xFF, 0x00, 0xFE])));
    add("wire.content_token", "token content string", content(tok("text")));
    add("wire.content_jid_pair", "jid content renders string", content(
        [vec![250], tok("status"), tok("broadcast")].concat()));
    add("wire.content_ad_jid", "AD content renders string", content(w(&[247, 1, 3, 255, 0x82, 0x12, 0x3F])));
    add("wire.content_nibble_invalid", "nibble content invalid", content(w(&[255, 1, 0xC1])));
    add("wire.content_invalid_token", "content byte 241", content(w(&[241])));
    add("wire.content_children_then_leftover", "leftover after children", {
        let mut x = vec![248, 2]; x.extend(iq.clone());
        x.extend([248, 1, 248, 1]); x.extend(iq.clone()); x.push(0xAA); x
    });
    add("wire.leftover_1", "1 leftover byte", [vec![248, 1], iq.clone(), vec![0]].concat());
    add("wire.leftover_3", "3 leftover bytes", [vec![248, 1], iq.clone(), vec![1, 2, 3]].concat());
    // Truncations at every structural position
    let full = marshal(&node("message",
        attrs(vec![("id", s("ABC123")), ("to", jv(jid("5511000000001", Server::Pn, 0, 3, 0)))]),
        Some(NodeContent::Nodes(vec![text("body", "hello")])))).unwrap();
    let node_bytes = &full[1..];
    for cut in 0..node_bytes.len() {
        add(&format!("wire.truncate_{cut}"), "every prefix of a stanza",
            node_bytes[..cut].to_vec());
    }
    // Length lies
    add("wire.binary8_len_lie", "binary8 len exceeds buffer", content(w(&[252, 200, 1, 2])));
    add("wire.binary20_len_lie", "binary20 len exceeds", content(w(&[253, 0x0F, 0xFF, 0xFF, 1])));
    add("wire.binary32_len_lie", "binary32 len exceeds", content(w(&[254, 0xFF, 0xFF, 0xFF, 0xFF, 1])));
    add("wire.list16_children_lie", "children count exceeds data", content(w(&[249, 0xFF, 0xFF])));
    add("wire.packed_len_lie", "packed len exceeds", content(w(&[255, 0x7F, 0x12])));
    let mut out = Vec::new();
    for (id, note, wire) in cases {
        let c = decode_case(&id, &note, wire);
        if c.get("error").is_some() {
            ck.reg("binary.decode_wire_error", "decode_only.json", Some(&id),
                   "unmarshal_ref(node_bytes) fails with error exactly");
        } else {
            ck.reg("binary.decode_wire", "decode_only.json", Some(&id),
                   "unmarshal_ref(node_bytes) == decoded exactly");
            ck.reg("binary.reencode_wire", "decode_only.json", Some(&id),
                   "marshal(decoded) == reencode_packed byte-a-byte (canonicalization)");
        }
        out.push(c);
    }
    out
}

fn tokens_fixture(ck: &mut Checks) -> Value {
    let single: Vec<Value> = (0u8..=255)
        .map(|i| match token::get_single_token(i) {
            Some(t) => json!(t),
            None => Value::Null,
        })
        .collect();
    let double: Vec<Value> = (0u8..4)
        .map(|d| {
            json!({"dict": d, "tokens": (0u8..=255)
                .map(|i| match token::get_double_token(d, i) {
                    Some(t) => json!(t),
                    None => Value::Null,
                }).collect::<Vec<_>>()})
        })
        .collect();
    // Lookup probes: near misses, mutations, boundaries.
    let probes = ["", "iq", "iqx", "x iq", "IQ", "i", "xmlstreamstart", "xmlstreamstar",
                  "s.whatsapp.net", "s.whatsapp.ne", "read-self", "read-sel", "a",
                  "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
                  "urn:xmpp:whatsapp:push", "urn:xmpp:whatsapp:pus", "0", "00", "04",
                  "w:gp2", "w:gp", "America/Sao_Paulo", "2:47DEQpj8", "\u{0}", "iq\u{0}"];
    let lookups: Vec<Value> = probes
        .iter()
        .map(|p| {
            let kind = match token::index_of_token(p) {
                Some(token::TokenKind::Single(i)) => json!({"single": i}),
                Some(token::TokenKind::Double(d, i)) => json!({"double": [d, i]}),
                None => Value::Null,
            };
            json!({"probe": p, "lookup": kind})
        })
        .collect();
    let data = json!({
        "dict_version": token::DICT_VERSION,
        "special_tags": {"LIST_EMPTY": token::LIST_EMPTY, "DICTIONARY_0": token::DICTIONARY_0,
            "DICTIONARY_1": token::DICTIONARY_1, "DICTIONARY_2": token::DICTIONARY_2,
            "DICTIONARY_3": token::DICTIONARY_3, "INTEROP_JID": token::INTEROP_JID,
            "FB_JID": token::FB_JID, "AD_JID": token::AD_JID, "LIST_8": token::LIST_8,
            "LIST_16": token::LIST_16, "JID_PAIR": token::JID_PAIR, "HEX_8": token::HEX_8,
            "BINARY_8": token::BINARY_8, "BINARY_20": token::BINARY_20,
            "BINARY_32": token::BINARY_32, "NIBBLE_8": token::NIBBLE_8,
            "PACKED_MAX": token::PACKED_MAX, "SINGLE_BYTE_MAX": token::SINGLE_BYTE_MAX},
        "single_byte": single,
        "double_byte": double,
        "lookups": lookups,
        "consts": {"WA_MAGIC_VALUE": WA_MAGIC_VALUE, "WA_CONN_HEADER_hex": hex(&WA_CONN_HEADER),
            "NOISE_PATTERN_XX_hex": hex(NOISE_PATTERN_XX.as_bytes()),
            "NOISE_PATTERN_IK_hex": hex(NOISE_PATTERN_IK.as_bytes()),
            "NOISE_PATTERN_XXFALLBACK_hex": hex(NOISE_PATTERN_XXFALLBACK.as_bytes()),
            "FORMAT_PLAIN": util::FORMAT_PLAIN, "FORMAT_COMPRESSED": util::FORMAT_COMPRESSED},
    });
    ck.reg("tokens.table", "tokens.json", None,
           "single_byte[0..255] and double_byte[4][256] exactly as fixture (null = no token); every non-empty token looks up to its own index; get_single/get_double out-of-range = none");
    ck.reg("tokens.lookups", "tokens.json", None,
           "index_of_token(probe) == lookup for every probe (near-miss/empty/overlong)");
    ck.reg("tokens.consts", "tokens.json", None,
           "dict_version, special_tags, WA header/magic, Noise pattern names, format bytes exactly as fixture");
    data
}

fn entrypoint_errors(ck: &mut Checks) -> Vec<Value> {
    let mut out: Vec<Value> = Vec::new();
    let mut reg = |ck: &mut Checks, c: Value| {
        let id = c["id"].as_str().unwrap().to_string();
        let kind = if c.get("error").is_some_and(|e| !e.is_null()) {
            "binary.entrypoint_error"
        } else {
            "binary.entrypoint_ok"
        };
        ck.reg(kind, "errors.json", Some(&id),
               "entrypoint(input) result/error exactly as fixture");
        out.push(c);
    };
    let node_bytes = marshal(&bare("iq")).unwrap()[1..].to_vec();
    let packed = marshal(&bare("iq")).unwrap();
    let compressed_node = {
        let mut p = vec![util::FORMAT_COMPRESSED];
        p.extend(zlib_compress(&node_bytes));
        p
    };
    // unmarshal_ref / unmarshal_packed_ref / check_plain_payload / unpack / pack
    let inputs: Vec<(&str, Vec<u8>)> = vec![
        ("empty", vec![]),
        ("format_only", vec![0]),
        ("packed_iq", packed.clone()),
        ("node_bytes_iq", node_bytes.clone()),
        ("format_1", [vec![1], node_bytes.clone()].concat()),
        ("format_2_plain_node", [vec![2], node_bytes.clone()].concat()),
        ("format_3", [vec![3], node_bytes.clone()].concat()),
        ("format_255", [vec![255], node_bytes.clone()].concat()),
        ("compressed_iq", compressed_node.clone()),
        ("compressed_truncated", compressed_node[..compressed_node.len() - 3].to_vec()),
        ("compressed_corrupt_adler", {
            let mut c = compressed_node.clone();
            let n = c.len();
            c[n - 1] ^= 0xFF;
            c
        }),
        ("compressed_garbage", vec![2, 0xFF, 0xFF, 0xFF, 0xFF]),
        ("compressed_empty_zlib", [vec![2], zlib_compress(&[])].concat()),
        ("compressed_trailing_garbage", [compressed_node.clone(), vec![1, 2, 3]].concat()),
    ];
    for (name, input) in &inputs {
        for ep in ["unmarshal_ref", "unmarshal_packed_ref", "check_plain_payload", "unpack", "unpack_bytes", "pack"] {
            let (result, error): (Value, Value) = match ep {
                "unmarshal_ref" => match unmarshal_ref(input) {
                    Ok(r) => (node_json(&r.to_owned()), Value::Null),
                    Err(e) => (Value::Null, err_json(&e)),
                },
                "unmarshal_packed_ref" => match unmarshal_packed_ref(input) {
                    Ok(r) => (node_json(&r.to_owned()), Value::Null),
                    Err(e) => (Value::Null, err_json(&e)),
                },
                "check_plain_payload" => match util::check_plain_payload(input) {
                    Ok(()) => (json!("ok"), Value::Null),
                    Err(e) => (Value::Null, err_json(&e)),
                },
                "unpack" => match util::unpack(input) {
                    Ok(c) => (bytes_json(&c), Value::Null),
                    Err(e) => (Value::Null, err_json(&e)),
                },
                "unpack_bytes" => match util::unpack_bytes(bytes::BytesMut::from(&input[..])) {
                    Ok(c) => (bytes_json(&c), Value::Null),
                    Err(e) => (Value::Null, err_json(&e)),
                },
                _ => (bytes_json(&util::pack(input)), Value::Null),
            };
            reg(ck, json!({"id": format!("err.{ep}.{name}"), "entrypoint": ep,
                           "input": input_hex(input), "result": result, "error": error}));
        }
    }
    // Decompressed-size cap: exactly 16 MiB ok, 16 MiB+1 rejected (unpack path).
    for (name, size) in [("cap_exact_16mib", 16 * 1024 * 1024usize),
                         ("cap_over_16mib_plus1", 16 * 1024 * 1024 + 1)] {
        let mut p = vec![util::FORMAT_COMPRESSED];
        p.extend(zlib_compress(&vec![0u8; size]));
        let (result, error) = match util::unpack(&p) {
            Ok(c) => (bytes_json(&c), Value::Null),
            Err(e) => (Value::Null, err_json(&e)),
        };
        reg(ck, json!({"id": format!("err.unpack.{name}"), "entrypoint": "unpack",
                       "input": input_hex(&p), "result": result, "error": error,
                       "note": "decompressed size cap boundary"}));
    }
    out
}

fn invariants(ck: &mut Checks) {
    let inv: &[(&str, &str)] = &[
        ("invariant.roundtrip_generated",
         "runner generates 2000 nodes with seeded xorshift64 (seed 0x9E3779B97F4A7C15): depth<=5, attrs<=6 (keys/values from token/nibble/hex/raw/unicode/jid-string alphabets, duplicates allowed), content none/string/bytes(<=300B)/children; for each: marshal either errors only with InvalidNode/AttrParse or decode(marshal) succeeds or fails only with MaxDepthExceeded/AttrParse, and reencode(decode) is byte-stable; never trap"),
        ("invariant.roundtrip_lossless_subset",
         "1000 generated lossless-subset nodes (no '@' in strings, string content nibble-alphabet non-empty, unique attr keys; proptest grammar of tests/roundtrip_proptest.rs): decode(marshal(node)) == node exactly and marshal(decode) == marshal(node)"),
        ("invariant.decode_prefixes_never_trap",
         "every prefix of every node_bytes/packed fixture input: unmarshal_ref/unmarshal_packed_ref returns ok or typed error, never trap/panic/abort"),
        ("invariant.decode_bitflips_never_trap",
         "every single-bit flip of every fixture wire <=64B (and sampled flips of larger): decode returns ok or typed error, never trap; ok results reencode without trap"),
        ("invariant.decode_random_never_trap",
         "100000 seeded random byte strings (len 0..512, xorshift64 seed 0xD1B54A32D192ED03): unmarshal_ref, NodeStream finish, OwnedNodeRef::new all return ok/typed error, never trap, bounded time"),
        ("invariant.stream_tree_equivalence",
         "for every nodes.json/decode_only.json wire and 1000 generated nodes: NodeStream walk (open/next_child/close/finish) yields same tag/attrs/content tree as unmarshal_ref, same error code on malformed input when fully walked"),
        ("invariant.marshal_variants_equivalence",
         "for 1000 generated nodes (incl. >24 attrs, >64 children, >8KiB scalar shapes): marshal/marshal_auto/marshal_exact/marshal_shallow/marshal_to/marshal_to_vec and ref variants all byte-identical or same error code"),
        ("invariant.token_lookup_mutation",
         "for every table token, every single-byte substitution/deletion/insertion probe: index_of_token returns some only if probe is itself a table token, with that token's index; never trap"),
        ("invariant.jid_parse_never_trap",
         "100000 seeded strings over alphabet [0-9a-z.@:_+-] len 0..64: Jid parse/parse_jid_fast/parse_jid_ref/display/observe never trap; parsed JIDs display+reparse to equal-or-error as oracle grammar (agent-suppressed servers exempt from equality)"),
        ("invariant.jid_constructed_roundtrip",
         "constructed JIDs (all servers, user [0-9-]{1,32}, agent only where rendered, any device/integrator): display reparse == original except integrator (not rendered) and empty user (bare server)"),
        ("invariant.attrs_parser_never_trap",
         "generated attr lists (random keys/values incl jid-like/bool/numeric edges): every AttrParser/AttrParserRef getter returns value/typed error accumulation, never trap; ok() == errors empty; finish error is AttrList of accumulated"),
        ("invariant.zlib_mutation_never_trap",
         "prefixes and bitflips of every zlib fixture input: decompress_zlib_pooled/InflateReader/unpack return ok or io/Zlib error, never trap, output never exceeds max+1"),
        ("invariant.serde_roundtrip_generated",
         "500 generated nodes/JIDs: serde JSON serialize->deserialize == original (Node/Jid/Server/NodeValue/Attrs/NodeContent); NodeRef/OwnedNodeRef serialize identical to owned Node"),
    ];
    for (kind, assert) in inv {
        ck.reg(kind, "checks.json", None, assert);
    }
}

fn main() {
    let out_dir = std::env::args().nth(1).expect("usage: extractor <fixtures_dir>");
    let fixtures = std::path::Path::new(&out_dir);
    let contract = fixtures.parent().expect("fixtures parent");
    std::fs::create_dir_all(fixtures).unwrap();
    let mut ck = Checks::new();

    let tokens = tokens_fixture(&mut ck);
    let nodes = binary_nodes(&mut ck);
    let decode = decode_only(&mut ck);
    let errors = entrypoint_errors(&mut ck);
    let jids = jids::jids(&mut ck);
    let marshal_variants = api::marshal_variants(&mut ck);
    let attrs_cases = api::attrs_cases(&mut ck);
    let node_api = api::node_api(&mut ck);
    let stream = stream_zlib::stream_cases(&mut ck);
    let zlib = stream_zlib::zlib_cases(&mut ck);
    let diagnostics = diag_serde::diagnostics(&mut ck);
    let serde_cases = diag_serde::serde_cases(&mut ck);
    let taxonomy = diag_serde::error_taxonomy(&mut ck);
    invariants(&mut ck);

    let write = |name: &str, v: Value| {
        let text = serde_json::to_string_pretty(&v).unwrap();
        std::fs::write(fixtures.join(name), text + "\n").unwrap();
    };
    write("tokens.json", json!({"oracle": oracle_meta(), "data": tokens}));
    write("nodes.json", json!({"oracle": oracle_meta(), "cases": nodes}));
    write("decode_only.json", json!({"oracle": oracle_meta(), "cases": decode}));
    write("errors.json", json!({"oracle": oracle_meta(), "cases": errors}));
    write("jids.json", json!({"oracle": oracle_meta(), "cases": jids}));
    write("marshal_variants.json", json!({"oracle": oracle_meta(), "cases": marshal_variants}));
    write("attrs.json", json!({"oracle": oracle_meta(), "cases": attrs_cases}));
    write("node_api.json", json!({"oracle": oracle_meta(), "cases": node_api}));
    write("stream.json", json!({"oracle": oracle_meta(), "cases": stream}));
    write("zlib.json", json!({"oracle": oracle_meta(), "cases": zlib}));
    write("diagnostics.json", json!({"oracle": oracle_meta(), "cases": diagnostics}));
    write("serde.json", json!({"oracle": oracle_meta(), "cases": serde_cases}));
    write("error_taxonomy.json", json!({"oracle": oracle_meta(), "cases": taxonomy}));

    let mut by_kind: BTreeMap<String, usize> = BTreeMap::new();
    for c in &ck.list {
        *by_kind.entry(c["kind"].as_str().unwrap().into()).or_default() += 1;
    }
    let checks = json!({"contract": "parcel1",
        "oracle_commit": std::env::var("ORACLE_COMMIT").unwrap_or_else(|_| "unknown".into()),
        "total": ck.list.len(), "by_kind": by_kind, "checks": ck.list});
    std::fs::write(contract.join("checks.json"),
                   serde_json::to_string_pretty(&checks).unwrap() + "\n").unwrap();

    let mut md = String::from("# Checks selados — parcela 1 (gerado de checks.json; não editar à mão)\n\n");
    md.push_str(&format!("Total: **{} checks**. Veredito: 100% verdes, sem exceção.\n\n", ck.list.len()));
    md.push_str("| # | id | kind | fixture/case | assert |\n|---|---|---|---|---|\n");
    for c in &ck.list {
        let case = c["case"].as_str().map(|s| format!(" :: {s}")).unwrap_or_default();
        md.push_str(&format!("| {} | {} | {} | {}{} | {} |\n",
            c["n"], c["id"].as_str().unwrap(), c["kind"].as_str().unwrap(),
            c["fixture"].as_str().unwrap(), case,
            c["assert"].as_str().unwrap().replace('|', "\\|")));
    }
    std::fs::write(contract.join("checks.md"), md).unwrap();
    println!("checks: {}", ck.list.len());
}
