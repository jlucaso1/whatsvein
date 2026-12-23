//! Marshal variants, direct Encoder, AttrParser/AttrParserRef, Node API.
use crate::{attrs, bare, bytes_json, err_json, jid, jid_json, node, node_json, s, text, Checks};
use serde_json::{json, Value};
use std::borrow::Cow;
use std::io::Write;
use wacore_binary::attrs::{AttrParser, AttrParserRef};
use wacore_binary::builder::NodeBuilder;
use wacore_binary::encoder::{ByteWriter, Encoder};
use wacore_binary::jid::Server;
use wacore_binary::marshal::*;
use wacore_binary::node::{
    Attrs, AttrsRef, Node, NodeContent, NodeContentRef, NodeRef, NodeStr, NodeValue,
    OwnedNodeRef, ValueRef,
};

fn sample_nodes() -> Vec<(&'static str, Node)> {
    vec![
        ("small", node("iq", attrs(vec![("id", s("1"))]), None)),
        ("attrs_24", node("iq", { let mut a = Attrs::new();
            for i in 0..24 { a.push(format!("k{i}"), s("v")); } a }, None)),
        ("children_64", node("iq", Attrs::new(),
            Some(NodeContent::Nodes(vec![bare("ping"); 64])))),
        ("children_1000", node("iq", Attrs::new(),
            Some(NodeContent::Nodes((0..1000).map(|i| node("user",
                attrs(vec![("jid", NodeValue::Jid(jid(&format!("5511000000{i:03}"),
                    Server::Pn, 0, (i % 8) as u16, 0)))]), None)).collect())))),
        ("scalar_8k", node("enc", Attrs::new(), Some(NodeContent::Bytes(vec![3u8; 8192])))),
        ("scalar_100k", node("enc", Attrs::new(), Some(NodeContent::Bytes(
            (0..100_000usize).map(|i| ((i * 31 + 7) % 256) as u8).collect())))),
        ("string_20k", text("body", &"x".repeat(20_000))),
        ("nested_grandchildren", node("iq", Attrs::new(), Some(NodeContent::Nodes(vec![
            node("list", Attrs::new(), Some(NodeContent::Nodes(vec![bare("item"); 100])))])))),
        ("jid_heavy", node("message", attrs(vec![
            ("to", NodeValue::Jid(jid("5511000000001", Server::Pn, 0, 3, 0))),
            ("from", NodeValue::Jid(jid("123456789012345", Server::Lid, 0, 0, 0))),
            ("participant", s("120207000000000001@g.us"))]),
            Some(NodeContent::Nodes(vec![text("body", "hello")])))),
        ("encode_error_ad_device", node("iq", attrs(vec![
            ("to", NodeValue::Jid(jid("123", Server::Pn, 0, 300, 0)))]), None)),
        ("encode_error_list_too_big", node("iq", Attrs::new(),
            Some(NodeContent::Nodes(vec![bare("ping"); 65536])))),
    ]
}

struct FailWriter {
    budget: usize,
    written: Vec<u8>,
}
impl Write for FailWriter {
    fn write(&mut self, buf: &[u8]) -> std::io::Result<usize> {
        if self.budget == 0 {
            return Err(std::io::Error::new(std::io::ErrorKind::BrokenPipe, "sink closed"));
        }
        let n = buf.len().min(self.budget);
        self.written.extend_from_slice(&buf[..n]);
        self.budget -= n;
        Ok(n)
    }
    fn flush(&mut self) -> std::io::Result<()> {
        Ok(())
    }
}

pub fn marshal_variants(ck: &mut Checks) -> Vec<Value> {
    let mut out = Vec::new();
    for (name, n) in sample_nodes() {
        let id = format!("marshal.{name}");
        let base = marshal(&n);
        let variant = |r: Result<Vec<u8>, wacore_binary::BinaryError>| match (&base, &r) {
            (Ok(b), Ok(v)) => json!({"equal_to_marshal": v == b, "bytes": bytes_json(v)}),
            (_, Err(e)) => json!({"error": err_json(e)}),
            _ => json!({"unexpected_ok": true}),
        };
        let ref_node = n.as_node_ref();
        let mut to_buf: Vec<u8> = Vec::new();
        let to_res = marshal_to(&n, &mut to_buf);
        let mut to_vec_buf: Vec<u8> = b"PREFIX".to_vec();
        let to_vec_res = marshal_to_vec(&n, &mut to_vec_buf);
        let mut ref_to_buf: Vec<u8> = Vec::new();
        let ref_to_res = marshal_ref_to(&ref_node, &mut ref_to_buf);
        let mut ref_to_vec_buf: Vec<u8> = b"PREFIX".to_vec();
        let ref_to_vec_res = marshal_ref_to_vec(&ref_node, &mut ref_to_vec_buf);
        out.push(json!({"id": id, "input_node": node_json(&n),
            "marshal": variant(marshal(&n)),
            "marshal_auto": variant(marshal_auto(&n)),
            "marshal_exact": variant(marshal_exact(&n)),
            "marshal_shallow": variant(marshal_shallow(&n)),
            "marshal_to": {"error": to_res.err().map(|e| err_json(&e)),
                           "written": bytes_json(&to_buf)},
            "marshal_to_vec_prefixed": {"error": to_vec_res.err().map(|e| err_json(&e)),
                           "buffer_after": bytes_json(&to_vec_buf),
                           "note": "buffer is cleared before writing (format byte first)"},
            "marshal_ref": variant(marshal_ref(&ref_node)),
            "marshal_ref_auto": variant(marshal_ref_auto(&ref_node)),
            "marshal_ref_exact": variant(marshal_ref_exact(&ref_node)),
            "marshal_ref_to": {"error": ref_to_res.err().map(|e| err_json(&e)),
                           "written": bytes_json(&ref_to_buf)},
            "marshal_ref_to_vec_prefixed": {"error": ref_to_vec_res.err().map(|e| err_json(&e)),
                           "buffer_after": bytes_json(&ref_to_vec_buf)}}));
        ck.reg("marshal.variants", "marshal_variants.json", Some(&id),
               "all 11 marshal entrypoints byte-identical (or same error); marshal_to_vec clears prefixed buffer; writer forms append format byte+node");
    }
    // Failing writer: partial write then Io error, at several budgets.
    let n = node("message", attrs(vec![("id", s("ABC123"))]),
                 Some(NodeContent::Nodes(vec![text("body", "hello world")])));
    for budget in [0usize, 1, 5, 10_000] {
        let id = format!("marshal.failing_writer_{budget}");
        let mut w = FailWriter { budget, written: Vec::new() };
        let r = marshal_to(&n, &mut w);
        out.push(json!({"id": id, "input_node": node_json(&n), "budget": budget,
            "error": r.err().map(|e| err_json(&e)), "written": bytes_json(&w.written)}));
        ck.reg("marshal.failing_writer", "marshal_variants.json", Some(&id),
               "marshal_to failing sink: Io error kind/message and partial bytes written exactly");
    }
    // Direct Encoder operations.
    let mut enc_cases: Vec<Value> = Vec::new();
    let mut enc = |id: &str, f: &mut dyn FnMut(&mut Encoder<'static, wacore_binary::encoder::VecByteWriter<'_>>) -> wacore_binary::Result<()>| {
        let mut buf: Vec<u8> = b"JUNK".to_vec();
        let r = (|| {
            let mut e = Encoder::new_vec(&mut buf)?;
            f(&mut e)
        })();
        enc_cases.push(json!({"id": id, "error": r.err().map(|e| err_json(&e)),
                              "buffer_after": bytes_json(&buf),
                              "note": "new_vec clears buffer, writes format byte 0 first"}));
        ck.reg("encoder.direct", "marshal_variants.json", Some(id),
               "Encoder::new_vec + operation: buffer bytes / error exactly");
    };
    enc("encoder.new_vec_only", &mut |_| Ok(()));
    enc("encoder.write_string_token", &mut |e| e.write_string("iq"));
    enc("encoder.write_string_empty", &mut |e| e.write_string(""));
    enc("encoder.write_string_nibble", &mut |e| e.write_string("12345"));
    enc("encoder.write_string_jid", &mut |e| e.write_string("123:2@s.whatsapp.net"));
    enc("encoder.write_bytes_with_len_small", &mut |e| e.write_bytes_with_len(&[1, 2, 3]));
    enc("encoder.write_bytes_with_len_256", &mut |e| e.write_bytes_with_len(&vec![7u8; 256]));
    enc("encoder.write_list_start_0", &mut |e| e.write_list_start(0));
    enc("encoder.write_list_start_1", &mut |e| e.write_list_start(1));
    enc("encoder.write_list_start_255", &mut |e| e.write_list_start(255));
    enc("encoder.write_list_start_256", &mut |e| e.write_list_start(256));
    enc("encoder.write_list_start_65535", &mut |e| e.write_list_start(65535));
    enc("encoder.write_list_start_65536", &mut |e| e.write_list_start(65536));
    enc("encoder.write_jid_owned_ad", &mut |e| e.write_jid_owned(&jid("123", Server::Lid, 0, 2, 0)));
    enc("encoder.write_jid_owned_error", &mut |e| e.write_jid_owned(&jid("123", Server::Pn, 0, 300, 0)));
    enc("encoder.write_jid_ref_interop", &mut |e| e.write_jid_ref(&wacore_binary::jid::JidRef {
        user: NodeStr::Borrowed("123"), server: Server::Interop, agent: 0, device: 2,
        integrator: 7 }));
    enc("encoder.write_node_twice", &mut |e| {
        e.write_node(&bare("iq"))?;
        e.write_node(&bare("ping"))
    });
    enc("encoder.byte_writer_trait", &mut |e| {
        // ByteWriter is the sink trait; exercise via a VecByteWriter directly.
        let mut sink: Vec<u8> = Vec::new();
        {
            let mut bw = SinkWriter(&mut sink);
            bw.write_u8(0xAB)?;
            bw.write_bytes(&[1, 2])?;
        }
        e.write_bytes_with_len(&sink)
    });
    out.extend(enc_cases);
    out
}

struct SinkWriter<'a>(&'a mut Vec<u8>);
impl ByteWriter for SinkWriter<'_> {
    fn write_u8(&mut self, v: u8) -> wacore_binary::Result<()> {
        self.0.push(v);
        Ok(())
    }
    fn write_bytes(&mut self, b: &[u8]) -> wacore_binary::Result<()> {
        self.0.extend_from_slice(b);
        Ok(())
    }
}

// ---- AttrParser scenarios -------------------------------------------------

fn result_json<T: serde::Serialize>(r: Result<T, wacore_binary::BinaryError>) -> Value {
    match r {
        Ok(v) => json!({"ok": v}),
        Err(e) => json!({"error": err_json(&e)}),
    }
}

fn run_ops_ref(node: &NodeRef<'_>, ops: &[(&str, &str)]) -> Value {
    let mut p = AttrParserRef::new(node);
    let mut steps = Vec::new();
    for (op, key) in ops {
        let v: Value = match *op {
            "optional_string" => json!(p.optional_string(key).map(|c| c.into_owned())),
            "required_string" => result_json(p.required_string(key).map(|c| c.into_owned())),
            "optional_jid" => json!(p.optional_jid(key).map(|j| jid_json(&j))),
            "optional_jid_result" => result_json(p.optional_jid_result(key)
                .map(|o| o.map(|j| jid_json(&j)))),
            "required_jid" => result_json(p.required_jid(key).map(|j| jid_json(&j))),
            "jid" => jid_json(&p.jid(key)),
            "non_ad_jid" => jid_json(&p.non_ad_jid(key)),
            "optional_bool_value" => json!(p.optional_bool_value(key)),
            "optional_bool" => json!(p.optional_bool(key)),
            "bool" => json!(p.bool(key)),
            "optional_u64" => json!(p.optional_u64(key)),
            "unix_time" => json!(p.unix_time(key)),
            "optional_unix_time" => json!(p.optional_unix_time(key)),
            "unix_milli" => json!(p.unix_milli(key)),
            "optional_unix_milli" => json!(p.optional_unix_milli(key)),
            _ => panic!("op {op}"),
        };
        steps.push(json!({"op": op, "key": key, "result": v,
                          "errors_after": p.errors.iter().map(err_json).collect::<Vec<_>>()}));
    }
    json!({"steps": steps, "ok": p.ok(),
           "finish": result_json(p.finish().map(|_| "ok"))})
}

fn run_ops_owned(node: &Node, ops: &[(&str, &str)]) -> Value {
    let mut p = AttrParser::new(node);
    let mut steps = Vec::new();
    for (op, key) in ops {
        let v: Value = match *op {
            "optional_string" => json!(p.optional_string(key).map(|c| c.into_owned())),
            "required_string" => result_json(p.required_string(key).map(|c| c.into_owned())),
            "optional_jid" => json!(p.optional_jid(key).map(|j| jid_json(&j))),
            "required_jid" => result_json(p.required_jid(key).map(|j| jid_json(&j))),
            "jid" => jid_json(&p.jid(key)),
            "non_ad_jid" => jid_json(&p.non_ad_jid(key)),
            "optional_bool_value" => json!(p.optional_bool_value(key)),
            "optional_bool" => json!(p.optional_bool(key)),
            "bool" => json!(p.bool(key)),
            "optional_u64" => json!(p.optional_u64(key)),
            "unix_time" => json!(p.unix_time(key)),
            "optional_unix_time" => json!(p.optional_unix_time(key)),
            "unix_milli" => json!(p.unix_milli(key)),
            "optional_unix_milli" => json!(p.optional_unix_milli(key)),
            _ => panic!("op {op}"),
        };
        steps.push(json!({"op": op, "key": key, "result": v,
                          "errors_after": p.errors.iter().map(err_json).collect::<Vec<_>>()}));
    }
    json!({"steps": steps, "ok": p.ok(),
           "finish": result_json(p.finish().map(|_| "ok"))})
}

pub fn attrs_cases(ck: &mut Checks) -> Vec<Value> {
    let rich = node("message", attrs(vec![
        ("id", s("ABC123")), ("type", s("text")),
        ("to", NodeValue::Jid(jid("5511000000001", Server::Pn, 0, 3, 0))),
        ("from", s("123456789012345:2@lid")),
        ("bad_jid", s("not-a-jid@unknown.example")),
        ("flag1", s("1")), ("flag0", s("0")), ("flag_true", s("true")),
        ("flag_True", s("True")), ("flag_TRUE", s("TRUE")), ("flag_t", s("t")),
        ("flag_T", s("T")), ("flag_false", s("false")), ("flag_False", s("False")),
        ("flag_FALSE", s("FALSE")), ("flag_f", s("f")), ("flag_F", s("F")),
        ("flag_yes", s("yes")), ("flag_2", s("2")), ("flag_empty", s("")),
        ("count", s("42")), ("count_zero", s("0")),
        ("count_max", s("18446744073709551615")),
        ("count_over", s("18446744073709551616")),
        ("count_neg", s("-1")), ("count_plus", s("+7")), ("count_space", s(" 7")),
        ("count_float", s("1.5")), ("count_empty", s("")),
        ("t", s("1700000000")), ("t_neg", s("-5")),
        ("t_max", s("9223372036854775807")), ("t_over", s("9223372036854775808")),
        ("dup", s("first")), ("dup", s("second")),
        ("empty", s("")),
    ]), None);
    let ops: Vec<(&str, &str)> = vec![
        ("optional_string", "id"), ("optional_string", "to"), ("optional_string", "missing"),
        ("required_string", "id"), ("required_string", "missing"),
        ("optional_jid", "to"), ("optional_jid", "from"), ("optional_jid", "bad_jid"),
        ("optional_jid", "missing"), ("jid", "to"), ("jid", "bad_jid"), ("jid", "missing"),
        ("non_ad_jid", "to"), ("non_ad_jid", "missing"),
        ("optional_bool_value", "flag1"), ("optional_bool_value", "flag0"),
        ("optional_bool_value", "flag_true"), ("optional_bool_value", "flag_True"),
        ("optional_bool_value", "flag_TRUE"), ("optional_bool_value", "flag_t"),
        ("optional_bool_value", "flag_T"), ("optional_bool_value", "flag_false"),
        ("optional_bool_value", "flag_False"), ("optional_bool_value", "flag_FALSE"),
        ("optional_bool_value", "flag_f"), ("optional_bool_value", "flag_F"),
        ("optional_bool_value", "flag_yes"), ("optional_bool_value", "flag_2"),
        ("optional_bool_value", "flag_empty"), ("optional_bool_value", "missing"),
        ("optional_bool", "flag1"), ("optional_bool", "missing"),
        ("bool", "flag_true"), ("bool", "flag_yes"), ("bool", "missing"),
        ("optional_u64", "count"), ("optional_u64", "count_zero"),
        ("optional_u64", "count_max"), ("optional_u64", "count_over"),
        ("optional_u64", "count_neg"), ("optional_u64", "count_plus"),
        ("optional_u64", "count_space"), ("optional_u64", "count_float"),
        ("optional_u64", "count_empty"), ("optional_u64", "missing"),
        ("optional_u64", "to"),
        ("unix_time", "t"), ("unix_time", "t_neg"), ("unix_time", "missing"),
        ("optional_unix_time", "t_max"), ("optional_unix_time", "t_over"),
        ("unix_milli", "t"), ("optional_unix_milli", "missing"),
        ("optional_string", "dup"), ("optional_string", "empty"),
    ];
    let mut out = Vec::new();
    // Owned parser (note: no optional_jid_result on owned).
    out.push(json!({"id": "attrs.rich_owned", "input_node": node_json(&rich),
                    "parser": "owned", "trace": run_ops_owned(&rich, &ops)}));
    ck.reg("attrs.parser_owned", "attrs.json", Some("attrs.rich_owned"),
           "AttrParser op sequence: every result + accumulated errors after each op + ok/finish exactly (bool coercions, u64/i64 edges, jid parse errors, duplicates first-wins)");
    // Ref parser over decoded wire (values arrive as wire forms).
    // NB: rich cannot round-trip the wire (bad_jid string encodes a JID_PAIR
    // with unknown server, which decode rejects), so the ref parser runs
    // over a directly-constructed NodeRef with the same attrs.
    let decoded = rich.as_node_ref();
    let mut ref_ops = ops.clone();
    ref_ops.push(("optional_jid_result", "to"));
    ref_ops.push(("optional_jid_result", "from"));
    ref_ops.push(("optional_jid_result", "bad_jid"));
    ref_ops.push(("optional_jid_result", "missing"));
    ref_ops.push(("required_jid", "to"));
    ref_ops.push(("required_jid", "bad_jid"));
    ref_ops.push(("required_jid", "missing"));
    out.push(json!({"id": "attrs.rich_ref", "input_node": node_json(&rich),
                    "parser": "ref", "trace": run_ops_ref(&decoded, &ref_ops)}));
    ck.reg("attrs.parser_ref", "attrs.json", Some("attrs.rich_ref"),
           "AttrParserRef op sequence incl optional_jid_result/required_jid: results + accumulated errors (message wording differs from owned) + ok/finish");
    // Owned required_jid paths.
    let ops2: Vec<(&str, &str)> = vec![
        ("required_jid", "to"), ("required_jid", "from"),
        ("required_jid", "bad_jid"), ("required_jid", "missing")];
    out.push(json!({"id": "attrs.required_jid_owned", "input_node": node_json(&rich),
                    "parser": "owned", "trace": run_ops_owned(&rich, &ops2)}));
    ck.reg("attrs.parser_owned", "attrs.json", Some("attrs.required_jid_owned"),
           "AttrParser::required_jid ok/invalid/missing exactly");
    // Empty attrs node.
    let empty = bare("iq");
    let ops3: Vec<(&str, &str)> = vec![
        ("optional_string", "id"), ("required_string", "id"), ("jid", "to"),
        ("bool", "flag"), ("unix_time", "t"), ("optional_u64", "n")];
    out.push(json!({"id": "attrs.empty_owned", "input_node": node_json(&empty),
                    "parser": "owned", "trace": run_ops_owned(&empty, &ops3)}));
    ck.reg("attrs.parser_owned", "attrs.json", Some("attrs.empty_owned"),
           "empty-attrs parser: defaults + required errors accumulation");
    let packed_e = marshal(&empty).unwrap();
    let dec_e = unmarshal_packed_ref(&packed_e).unwrap();
    out.push(json!({"id": "attrs.empty_ref", "input_node": node_json(&empty),
                    "parser": "ref", "trace": run_ops_ref(&dec_e, &ops3)}));
    ck.reg("attrs.parser_ref", "attrs.json", Some("attrs.empty_ref"),
           "empty-attrs ref parser: defaults + required errors accumulation");
    out
}

// ---- Node API -------------------------------------------------------------

pub fn node_api(ck: &mut Checks) -> Vec<Value> {
    let mut out: Vec<Value> = Vec::new();
    let mut reg = |ck: &mut Checks, c: Value, assert: &str| {
        let id = c["id"].as_str().unwrap().to_string();
        ck.reg("node.api", "node_api.json", Some(&id), assert);
        out.push(c);
    };
    // Builder
    let built = NodeBuilder::new("message")
        .attr("id", "ABC")
        .attr("count", 42u32)
        .attr("flag", true)
        .attrs([("type", "text"), ("id", "DEF")])
        .children([bare("ping"), text("body", "hi")])
        .build();
    reg(ck, json!({"id": "builder.chain", "node": node_json(&built),
                   "packed": bytes_json(&marshal(&built).unwrap())}),
        "NodeBuilder new/attr/attrs (insert replaces)/children/build node+packed");
    let built2 = NodeBuilder::new_dynamic("dyn-tag".to_string())
        .bytes(vec![1u8, 2, 3]).build();
    reg(ck, json!({"id": "builder.dynamic_bytes", "node": node_json(&built2)}),
        "NodeBuilder::new_dynamic + bytes content");
    let built3 = NodeBuilder::new("iq").string_content("hello").build();
    let built4 = NodeBuilder::new("iq").children_vec(vec![bare("ping")])
        .apply_content(Some(NodeContent::String("x".into()))).build();
    let built5 = NodeBuilder::new("iq").string_content("y").apply_content(None).build();
    let built6 = NodeBuilder::default().build();
    reg(ck, json!({"id": "builder.content_forms",
                   "string_content": node_json(&built3),
                   "children_vec_then_apply": node_json(&built4),
                   "apply_none": node_json(&built5),
                   "default": node_json(&built6),
                   "debug_default": format!("{:?}", NodeBuilder::default())}),
        "builder string_content/children_vec/apply_content overwrite+None/default");
    // Attrs container
    let mut a = Attrs::new();
    a.insert("id", "1");
    a.insert("type", "text");
    a.insert("id", "2");
    a.push("id", "3");
    a.push_value("to", NodeValue::Jid(jid("123", Server::Pn, 0, 0, 0)));
    let collected: Attrs = vec![(Cow::Borrowed("a"), s("1")), (Cow::Borrowed("a"), s("2"))]
        .into_iter().collect();
    reg(ck, json!({"id": "attrs_container.ops",
        "len": a.len(), "is_empty": a.is_empty(), "empty_len": Attrs::new().len(),
        "empty_is_empty": Attrs::new().is_empty(),
        "with_capacity_len": Attrs::with_capacity(10).len(),
        "get_id": a.get("id").map(|v| v.as_str().into_owned()),
        "get_missing": a.get("zz").map(|v| v.as_str().into_owned()),
        "contains_id": a.contains_key("id"), "contains_zz": a.contains_key("zz"),
        "keys": a.keys().map(|k| k.as_ref()).collect::<Vec<_>>(),
        "iter": a.iter().map(|(k, v)| json!([k.as_ref(), v.as_str().into_owned()]))
            .collect::<Vec<_>>(),
        "into_iter": a.clone().into_iter()
            .map(|(k, v)| json!([k.as_ref(), v.as_str().into_owned()])).collect::<Vec<_>>(),
        "ref_into_iter_len": (&a).into_iter().count(),
        "from_iterator_duplicates_kept": collected.iter()
            .map(|(k, v)| json!([k.as_ref(), v.as_str().into_owned()])).collect::<Vec<_>>(),
        "eq_clone": a == a.clone(),
        "debug": format!("{a:?}")}),
        "Attrs insert-replaces/push-duplicates/push_value/get/contains/keys/iter/into_iter/from_iterator/len/is_empty/with_capacity/eq/debug");
    // AttrsRef
    let empty_ref = AttrsRef::from_vec(vec![]);
    let some_ref = AttrsRef::from_vec(vec![
        (NodeStr::Borrowed("id"), ValueRef::String(NodeStr::Borrowed("1"))),
        (NodeStr::Borrowed("to"), ValueRef::Jid(wacore_binary::jid::JidRef {
            user: NodeStr::Borrowed("123"), server: Server::Pn, agent: 0, device: 2,
            integrator: 0 })),
    ]);
    let collected_ref: AttrsRef<'_> = some_ref.iter().cloned().collect();
    reg(ck, json!({"id": "attrs_ref.ops",
        "empty_len": empty_ref.len(), "empty_is_empty": empty_ref.is_empty(),
        "empty_slice_len": empty_ref.as_slice().len(),
        "len": some_ref.len(), "is_empty": some_ref.is_empty(),
        "slice_keys": some_ref.as_slice().iter().map(|(k, _)| k.as_ref()).collect::<Vec<_>>(),
        "iter_values": some_ref.iter().map(|(_, v)| v.as_str().into_owned()).collect::<Vec<_>>(),
        "from_iterator_len": collected_ref.len(),
        "eq_empty_vs_from_vec_empty": empty_ref == AttrsRef::from_vec(vec![]),
        "eq_clone": some_ref == some_ref.clone()}),
        "AttrsRef from_vec empty/slice/len/is_empty/as_slice/iter/from_iterator/eq");
    // NodeValue conversions
    let j = jid("123", Server::Pn, 0, 2, 0);
    reg(ck, json!({"id": "node_value.conversions",
        "from_string": NodeValue::from("x".to_string()).as_str().into_owned(),
        "from_str": NodeValue::from("x").as_str().into_owned(),
        "from_string_ref": NodeValue::from(&"x".to_string()).as_str().into_owned(),
        "from_compact": NodeValue::from(wacore_binary::CompactString::from("x"))
            .as_str().into_owned(),
        "from_compact_ref": NodeValue::from(&wacore_binary::CompactString::from("x"))
            .as_str().into_owned(),
        "from_jid": NodeValue::from(j.clone()).as_str().into_owned(),
        "from_jid_ref": NodeValue::from(&j).as_str().into_owned(),
        "from_u8_max": NodeValue::from(u8::MAX).as_str().into_owned(),
        "from_u16_max": NodeValue::from(u16::MAX).as_str().into_owned(),
        "from_u32_max": NodeValue::from(u32::MAX).as_str().into_owned(),
        "from_u64_max": NodeValue::from(u64::MAX).as_str().into_owned(),
        "from_u128_max": NodeValue::from(u128::MAX).as_str().into_owned(),
        "from_usize_max": NodeValue::from(usize::MAX).as_str().into_owned(),
        "from_i8_min": NodeValue::from(i8::MIN).as_str().into_owned(),
        "from_i16_min": NodeValue::from(i16::MIN).as_str().into_owned(),
        "from_i32_min": NodeValue::from(i32::MIN).as_str().into_owned(),
        "from_i64_min": NodeValue::from(i64::MIN).as_str().into_owned(),
        "from_i128_min": NodeValue::from(i128::MIN).as_str().into_owned(),
        "from_isize_min": NodeValue::from(isize::MIN).as_str().into_owned(),
        "from_bool_true": NodeValue::from(true).as_str().into_owned(),
        "from_bool_false": NodeValue::from(false).as_str().into_owned(),
        "default": NodeValue::default().as_str().into_owned(),
        "display_string": s("hi").to_string(),
        "display_jid": NodeValue::Jid(j.clone()).to_string(),
        "eq_str_string": s("hi") == "hi",
        "eq_str_jid_display": NodeValue::Jid(j.clone()) == "123:2@s.whatsapp.net",
        "eq_string_owned": s("hi") == "hi".to_string(),
        "to_jid_from_jid": NodeValue::Jid(j.clone()).to_jid().map(|x| jid_json(&x)),
        "to_jid_from_string": s("123:2@s.whatsapp.net").to_jid().map(|x| jid_json(&x)),
        "to_jid_from_bad_string": s("nope").to_jid().map(|x| jid_json(&x)),
        "debug_string": format!("{:?}", s("hi")),
        "debug_jid": format!("{:?}", NodeValue::Jid(j.clone()))}),
        "NodeValue From all int types extremes/bool/string/jid, default, display, eq str/String, to_jid, debug");
    // ValueRef
    let vr_str = ValueRef::String(NodeStr::Borrowed("encrypt"));
    let vr_jid = ValueRef::Jid(wacore_binary::jid::JidRef {
        user: NodeStr::Borrowed("123"), server: Server::Pn, agent: 0, device: 2,
        integrator: 0 });
    let vr_bad = ValueRef::String(NodeStr::Borrowed("nope@unknown"));
    reg(ck, json!({"id": "value_ref.ops",
        "as_str_string": vr_str.as_str().into_owned(),
        "as_str_jid": vr_jid.as_str().into_owned(),
        "as_jid_string": vr_str.as_jid().map(|x| jid_json(&x.to_owned())),
        "as_jid_jid": vr_jid.as_jid().map(|x| jid_json(&x.to_owned())),
        "to_jid_string_parseable": ValueRef::String(NodeStr::Borrowed("123@s.whatsapp.net"))
            .to_jid().map(|x| jid_json(&x)),
        "to_jid_bad": vr_bad.to_jid().map(|x| jid_json(&x)),
        "to_node_value_string": vr_str.to_node_value().as_str().into_owned(),
        "to_node_value_jid_kind": matches!(vr_jid.to_node_value(), NodeValue::Jid(_)),
        "display_string": vr_str.to_string(), "display_jid": vr_jid.to_string(),
        "eq_str": vr_str == "encrypt", "eq_str_jid": vr_jid == "123:2@s.whatsapp.net",
        "eq_string_owned": vr_str == "encrypt".to_string(),
        "debug": format!("{vr_jid:?}")}),
        "ValueRef as_str/as_jid/to_jid/to_node_value/display/eq/debug");
    // NodeStr
    let ns_b = NodeStr::Borrowed("abc");
    let ns_o = NodeStr::Owned(wacore_binary::CompactString::from("abc"));
    reg(ck, json!({"id": "node_str.ops",
        "default": NodeStr::default().as_ref(),
        "deref_len": ns_b.len(), "as_ref": ns_b.as_ref(),
        "display": ns_b.to_string(), "debug": format!("{ns_b:?}"),
        "eq_borrowed_owned": ns_b == ns_o, "eq_str": ns_b == "abc",
        "eq_str_ref": ns_b == *"abc",
        "to_compact_borrowed": ns_b.to_compact_string().as_str(),
        "to_compact_owned": ns_o.to_compact_string().as_str(),
        "from_str": NodeStr::from("xy").as_ref(),
        "from_compact": NodeStr::from(wacore_binary::CompactString::from("xy")).as_ref(),
        "hash_equal_borrowed_owned": ({
            use std::collections::hash_map::DefaultHasher;
            use std::hash::{Hash, Hasher};
            let h = |n: &NodeStr<'_>| { let mut x = DefaultHasher::new(); n.hash(&mut x); x.finish() };
            h(&ns_b) == h(&ns_o)
        })}),
        "NodeStr default/deref/display/debug/eq/hash/to_compact_string/From");
    // Node / NodeRef navigation + content accessors
    let tree = node("iq", attrs(vec![("id", s("1"))]), Some(NodeContent::Nodes(vec![
        node("list", Attrs::new(), Some(NodeContent::Nodes(vec![
            text("item", "a"), text("item", "b"), bare("other")]))),
        node("enc", Attrs::new(), Some(NodeContent::Bytes(vec![0xFF, b'a', 0xFE]))),
        text("body", "hello"),
    ])));
    let tree_ref = tree.as_node_ref();
    let enc_ref = tree_ref.get_optional_child("enc").unwrap();
    let body_ref = tree_ref.get_optional_child("body").unwrap();
    reg(ck, json!({"id": "node.navigation",
        "input_node": node_json(&tree),
        "children_tags": tree.children().map(|c| c.iter().map(|n| n.tag.as_ref()).collect::<Vec<_>>()),
        "child_by_path": tree.get_optional_child_by_tag(&["list", "item"]).map(node_json),
        "child_by_empty_path": tree.get_optional_child_by_tag(&[]).map(|n| n.tag.as_ref()),
        "child_by_bad_path": tree.get_optional_child_by_tag(&["list", "zz"]).map(node_json),
        "children_by_tag_item": tree.get_optional_child("list")
            .map(|l| l.get_children_by_tag("item").map(node_json).collect::<Vec<_>>()),
        "children_by_tag_missing": tree.get_children_by_tag("zz").count(),
        "optional_child_enc": tree.get_optional_child("enc").map(node_json),
        "optional_child_missing": tree.get_optional_child("zz").map(node_json),
        "content_as_string_nodes": tree.content_as_string().map(|c| c.to_string()),
        "content_as_string_bytes_lossy": tree.get_optional_child("enc")
            .and_then(|n| n.content_as_string()).map(|c| c.to_string()),
        "content_as_string_string": tree.get_optional_child("body")
            .and_then(|n| n.content_as_string()).map(|c| c.to_string()),
        "content_as_string_none": bare("iq").content_as_string().map(|c| c.to_string()),
        "ref_tag": tree_ref.tag(),
        "ref_children_tags": tree_ref.children()
            .map(|c| c.iter().map(|n| n.tag.as_ref()).collect::<Vec<_>>()),
        "ref_child_by_path": tree_ref.get_optional_child_by_tag(&["list", "item"])
            .map(|n| node_json(&n.to_owned())),
        "ref_children_by_tag": tree_ref.get_optional_child("list")
            .map(|l| l.get_children_by_tag("item").count()),
        "ref_get_attr_id": tree_ref.get_attr("id").map(|v| v.as_str().into_owned()),
        "ref_get_attr_missing": tree_ref.get_attr("zz").map(|v| v.as_str().into_owned()),
        "ref_attrs_iter": tree_ref.attrs_iter()
            .map(|(k, v)| json!([k.as_ref(), v.as_str().into_owned()])).collect::<Vec<_>>(),
        "ref_content_bytes": enc_ref.content_bytes().map(|b| crate::hex(b)),
        "ref_content_str_on_bytes": enc_ref.content_str(),
        "ref_content_str": body_ref.content_str(),
        "ref_content_bytes_on_string": body_ref.content_bytes().map(|b| crate::hex(b)),
        "ref_content_nodes_len": tree_ref.content_nodes().map(|c| c.len()),
        "ref_content_as_string_lossy": enc_ref.content_as_string().map(|c| c.to_string()),
        "ref_to_owned_equal": tree_ref.to_owned() == tree,
        "as_node_ref_roundtrip": tree.as_node_ref().to_owned() == tree,
        "node_new": node_json(&Node::new("iq", Attrs::new(), None)),
        "node_default": node_json(&Node::default()),
        "noderef_new": node_json(&NodeRef::new(NodeStr::Borrowed("iq"),
            AttrsRef::Empty, None).to_owned()),
        "content_as_content_ref_bytes": match NodeContent::Bytes(vec![1, 2]).as_content_ref() {
            NodeContentRef::Bytes(b) => crate::hex(&b), _ => "wrong".into() },
        "debug_node": format!("{:?}", bare("iq"))}),
        "Node/NodeRef children/path/by-tag/optional/content_as_string lossy, get_attr/attrs_iter/content_bytes/str/nodes, to_owned/as_node_ref, constructors/default/debug");
    // OwnedNodeRef
    let packed = marshal(&tree).unwrap();
    let node_bytes = crate::util::unpack(&packed).unwrap().into_owned();
    let owned = OwnedNodeRef::new(bytes::Bytes::from(node_bytes.clone())).unwrap();
    let content_slice = owned.get_optional_child("enc").unwrap().content_bytes().unwrap();
    reg(ck, json!({"id": "owned_node_ref.ops",
        "input_node_bytes": bytes_json(&node_bytes),
        "tag": owned.tag(),
        "get_equal": node_json(&owned.get().to_owned()),
        "to_owned_node_equal": owned.to_owned_node() == tree,
        "backing_bytes": bytes_json(&owned.backing_bytes()),
        "slice_bytes_content": crate::hex(&owned.slice_bytes(content_slice)),
        "slice_bytes_empty": owned.slice_bytes(&[]).len(),
        "children_tags": owned.children()
            .map(|c| c.iter().map(|n| n.tag.as_ref()).collect::<Vec<_>>()),
        "get_attr_id": owned.get_attr("id").map(|v| v.as_str().into_owned()),
        "optional_child": owned.get_optional_child("body").map(|n| node_json(&n.to_owned())),
        "child_by_path": owned.get_optional_child_by_tag(&["list", "item"])
            .map(|n| node_json(&n.to_owned())),
        "children_by_tag_count": owned.get_children_by_tag("enc").count(),
        "content_bytes_root": owned.content_bytes().map(|b| crate::hex(b)),
        "content_str_root": owned.content_str(),
        "content_nodes_len": owned.content_nodes().map(|c| c.len()),
        "content_as_string_root": owned.content_as_string().map(|c| c.to_string()),
        "debug": format!("{owned:?}")}),
        "OwnedNodeRef new/get/to_owned_node/backing_bytes verbatim/slice_bytes/navigation/content accessors/debug");
    for (name, input) in [("empty", vec![]), ("garbage", vec![0xFF, 0xFF]),
                          ("packed_with_format", packed.clone()),
                          ("leftover", [node_bytes.clone(), vec![0]].concat())] {
        let id = format!("owned_node_ref.error_{name}");
        reg(ck, json!({"id": id, "input": crate::input_hex(&input),
                       "error": OwnedNodeRef::new(bytes::Bytes::from(input))
                           .err().map(|e| err_json(&e))}),
            "OwnedNodeRef::new error exactly (node bytes expected, not packed)");
    }
    out
}
