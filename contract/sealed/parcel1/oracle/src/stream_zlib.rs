//! NodeStream cursor scenarios + zlib_pool / InflateReader scenarios.
use crate::{attrs, bare, bytes_json, err_json, input_hex, node, node_json, s, text,
            zlib_compress, Checks};
use serde_json::{json, Value};
use wacore_binary::OpenContent;
use wacore_binary::marshal::marshal;
use wacore_binary::node::{Attrs, Node, NodeContent};
use wacore_binary::stream::NodeStream;
use wacore_binary::util;
use wacore_binary::zlib_pool::{
    decompress_zlib_pooled, drain_pool, parked_states, set_pool_retention, warm_pool,
    InflateReader,
};

fn open_json(o: &wacore_binary::stream::OpenNode<'_>) -> Value {
    let content = match &o.content {
        OpenContent::None => json!({"kind": "none"}),
        OpenContent::Children(n) => json!({"kind": "children", "count": n}),
        OpenContent::Scalar(c) => {
            let owned = wacore_binary::node::NodeRef {
                tag: o.tag.clone(),
                attrs: wacore_binary::node::AttrsRef::Empty,
                content: Some(c.clone()),
            }
            .to_owned();
            json!({"kind": "scalar", "content": node_json(&owned)["content"].clone()})
        }
    };
    json!({"tag": o.tag.as_ref(),
           "attrs": o.attrs.iter().map(|(k, v)| json!([k.as_ref(), v.as_str().into_owned()]))
               .collect::<Vec<_>>(),
           "content": content, "child_count": o.child_count(),
           "attr_id": o.attr_str("id").map(|c| c.into_owned()),
           "get_attr_missing": o.get_attr("zz").map(|v| v.as_str().into_owned())})
}

/// Replay a scripted cursor walk. Ops: open, next_child, close, finish,
/// depth, is_compressed. Each step records result or error.
fn walk(mut stream: NodeStream<'_>, ops: &[&str]) -> Value {
    let mut steps = Vec::new();
    for op in ops {
        let r: Value = match *op {
            "open" => match stream.open() {
                Ok(Some(o)) => json!({"ok": open_json(&o)}),
                Ok(None) => json!({"ok": null}),
                Err(e) => json!({"error": err_json(&e)}),
            },
            "next_child" => match stream.next_child() {
                Ok(Some(n)) => json!({"ok": node_json(&n.to_owned())}),
                Ok(None) => json!({"ok": null}),
                Err(e) => json!({"error": err_json(&e)}),
            },
            "close" => match stream.close() {
                Ok(()) => json!({"ok": "closed"}),
                Err(e) => json!({"error": err_json(&e)}),
            },
            "finish" => match stream.finish() {
                Ok(()) => json!({"ok": "finished"}),
                Err(e) => json!({"error": err_json(&e)}),
            },
            "depth" => json!({"ok": stream.depth()}),
            "is_compressed" => json!({"ok": stream.is_compressed()}),
            _ => panic!("op {op}"),
        };
        steps.push(json!({"op": op, "result": r, "depth_after": stream.depth()}));
    }
    json!(steps)
}

fn tree() -> Node {
    node("iq", attrs(vec![("id", s("1"))]), Some(NodeContent::Nodes(vec![
        node("list", Attrs::new(), Some(NodeContent::Nodes(vec![
            text("item", "a"), text("item", "b"), bare("other")]))),
        text("body", "hello"),
        node("enc", Attrs::new(), Some(NodeContent::Bytes(vec![1, 2, 3]))),
    ])))
}

pub fn stream_cases(ck: &mut Checks) -> Vec<Value> {
    let mut out: Vec<Value> = Vec::new();
    let packed = marshal(&tree()).unwrap();
    let node_bytes = packed[1..].to_vec();
    let compressed = {
        let mut p = vec![util::FORMAT_COMPRESSED];
        p.extend(zlib_compress(&node_bytes));
        p
    };
    let scripts: Vec<(&str, Vec<&str>)> = vec![
        ("walk_all", vec!["is_compressed", "depth", "open", "depth", "next_child",
                          "next_child", "next_child", "next_child", "depth", "finish"]),
        ("descend", vec!["open", "open", "next_child", "next_child", "next_child",
                         "open", "close", "next_child", "next_child", "close", "finish"]),
        ("close_skips", vec!["open", "close", "finish"]),
        ("close_at_root_before_open", vec!["close", "open", "close", "finish"]),
        ("finish_without_reading", vec!["finish"]),
        ("open_twice_root", vec!["open", "close", "open", "next_child", "finish"]),
        ("next_child_at_root", vec!["next_child", "next_child", "finish"]),
        ("finish_twice", vec!["finish", "finish"]),
        ("partial_then_finish", vec!["open", "next_child", "finish"]),
    ];
    for (name, ops) in &scripts {
        for (form, input, from_packed) in [("plain_packed", &packed, true),
                                           ("node_bytes", &node_bytes, false),
                                           ("compressed", &compressed, true)] {
            let id = format!("stream.{name}.{form}");
            let stream = if from_packed {
                NodeStream::from_packed(input).unwrap()
            } else {
                NodeStream::from_node_bytes(input)
            };
            out.push(json!({"id": id, "form": form, "input": input_hex(input),
                            "ops": ops, "steps": walk(stream, ops)}));
            ck.reg("stream.walk", "stream.json", Some(&id),
                   "NodeStream scripted walk: each op result/error + depth exactly");
        }
    }
    // Scalar / empty roots.
    for (name, n) in [("scalar_root", text("body", "hello")),
                      ("empty_root", bare("iq")),
                      ("bytes_root", node("enc", Attrs::new(),
                                          Some(NodeContent::Bytes(vec![9; 10])))),
                      ("empty_children_root", node("iq", Attrs::new(),
                                                   Some(NodeContent::Nodes(vec![]))))] {
        let p = marshal(&n).unwrap();
        let id = format!("stream.{name}");
        let ops = ["open", "next_child", "open", "close", "finish"];
        out.push(json!({"id": id, "form": "plain_packed", "input": input_hex(&p),
                        "ops": ops, "steps": walk(NodeStream::from_packed(&p).unwrap(), &ops)}));
        ck.reg("stream.walk", "stream.json", Some(&id),
               "scalar/empty root stream walk exactly");
    }
    // Malformed inputs.
    let malformed: Vec<(&str, Vec<u8>)> = vec![
        ("empty_packed", vec![]),
        ("format_only", vec![0]),
        ("garbage", vec![0, 0xFF, 0xFF]),
        ("leftover", [packed.clone(), vec![1, 2]].concat()),
        ("truncated", packed[..packed.len() - 2].to_vec()),
        ("compressed_truncated", compressed[..compressed.len() - 3].to_vec()),
        ("compressed_corrupt_adler", {
            let mut c = compressed.clone();
            let n = c.len();
            c[n - 1] ^= 0xFF;
            c
        }),
        ("compressed_trailing", [compressed.clone(), vec![7]].concat()),
        ("child_no_tag", vec![0, 248, 2, 25, 248, 1, 248, 1, 0]),
        ("child_non_string_key", vec![0, 248, 2, 25, 248, 1, 248, 3, 25, 0, 25]),
        ("child_invalid_nibble_skipped", vec![0, 248, 2, 25, 248, 1, 248, 2, 25, 255, 1, 0xC1]),
        ("format_1_plain", [vec![1], node_bytes.clone()].concat()),
        ("format_3_compressed", {
            let mut p = vec![3];
            p.extend(zlib_compress(&node_bytes));
            p
        }),
    ];
    for (name, input) in &malformed {
        let id = format!("stream.malformed.{name}");
        let ops = ["open", "next_child", "close", "finish"];
        let (ctor_error, steps) = match NodeStream::from_packed(input) {
            Ok(st) => (Value::Null, walk(st, &ops)),
            Err(e) => (err_json(&e), json!([])),
        };
        out.push(json!({"id": id, "form": "plain_packed", "input": input_hex(input),
                        "ops": ops, "ctor_error": ctor_error, "steps": steps}));
        ck.reg("stream.malformed", "stream.json", Some(&id),
               "malformed stream: ctor error or walk errors exactly (skip validation == tree decoder)");
    }
    // Depth cap via stream.
    let mut deep = bare("iq");
    for _ in 0..140 {
        deep = node("iq", Attrs::new(), Some(NodeContent::Nodes(vec![deep])));
    }
    let deep_packed = marshal(&deep).unwrap();
    let id = "stream.depth_cap";
    let mut ops: Vec<&str> = vec!["open"; 135];
    ops.push("finish");
    out.push(json!({"id": id, "form": "plain_packed", "input": input_hex(&deep_packed),
                    "ops": ops,
                    "steps": walk(NodeStream::from_packed(&deep_packed).unwrap(), &ops)}));
    ck.reg("stream.depth", "stream.json", Some(id),
           "stream open depth cap 128 exactly, then finish error");
    // into_inflated variants.
    let peek = NodeStream::from_packed(&compressed).unwrap();
    let mut peek = peek;
    let root_tag = peek.open().unwrap().map(|o| o.tag.as_ref().to_string());
    out.push(json!({"id": "stream.into_inflated_after_peek", "input": input_hex(&compressed),
        "root_tag": root_tag,
        "into_inflated": peek.into_inflated().map(|r| match r {
            Ok(b) => bytes_json(&b), Err(e) => err_json(&e) })}));
    ck.reg("stream.into_inflated", "stream.json", Some("stream.into_inflated_after_peek"),
           "into_inflated after root peek == unpack bytes");
    let plain = NodeStream::from_packed(&packed).unwrap();
    out.push(json!({"id": "stream.into_inflated_plain", "input": input_hex(&packed),
                    "into_inflated_is_none": plain.into_inflated().is_none()}));
    ck.reg("stream.into_inflated", "stream.json", Some("stream.into_inflated_plain"),
           "into_inflated on plain payload is none");
    let mut consumed = NodeStream::from_packed(&compressed).unwrap();
    let _ = consumed.open().unwrap();
    let _ = consumed.next_child().unwrap();
    out.push(json!({"id": "stream.into_inflated_after_consume",
                    "input": input_hex(&compressed),
                    "into_inflated_is_none": consumed.into_inflated().is_none()}));
    ck.reg("stream.into_inflated", "stream.json", Some("stream.into_inflated_after_consume"),
           "into_inflated after consuming a child is none");
    let bad = {
        let mut p = vec![util::FORMAT_COMPRESSED];
        p.extend(zlib_compress(&node_bytes)[..5].to_vec());
        p
    };
    let bad_stream = NodeStream::from_packed(&bad).unwrap();
    out.push(json!({"id": "stream.into_inflated_truncated", "input": input_hex(&bad),
        "into_inflated": bad_stream.into_inflated().map(|r| match r {
            Ok(b) => bytes_json(&b), Err(e) => err_json(&e) })}));
    ck.reg("stream.into_inflated", "stream.json", Some("stream.into_inflated_truncated"),
           "into_inflated truncated zlib error exactly");
    // Large fanout stream vs tree (1000 children, compressed > window).
    let fanout = node("iq", Attrs::new(), Some(NodeContent::Nodes(
        (0..1000).map(|i| text("item", &format!("value-{i}"))).collect())));
    let fan_packed = marshal(&fanout).unwrap();
    let fan_compressed = {
        let mut p = vec![util::FORMAT_COMPRESSED];
        p.extend(zlib_compress(&fan_packed[1..]));
        p
    };
    for (form, input) in [("plain", &fan_packed), ("compressed", &fan_compressed)] {
        let id = format!("stream.fanout_1000.{form}");
        let mut st = NodeStream::from_packed(input).unwrap();
        let root = st.open().unwrap().map(|o| open_json(&o));
        let mut count = 0usize;
        let mut first = Value::Null;
        let mut last = Value::Null;
        while let Some(child) = st.next_child().unwrap() {
            if count == 0 {
                first = node_json(&child.to_owned());
            }
            last = node_json(&child.to_owned());
            count += 1;
        }
        out.push(json!({"id": id, "form": form, "input": input_hex(input),
                        "root": root, "child_count_walked": count,
                        "first_child": first, "last_child": last,
                        "finish": st.finish().err().map(|e| err_json(&e))}));
        ck.reg("stream.fanout", "stream.json", Some(&id),
               "1000-child fanout walk: root head, count, first/last child, finish");
    }
    out
}

// ---- zlib -----------------------------------------------------------------

fn io_err_json(e: &std::io::Error) -> Value {
    json!({"kind": format!("{:?}", e.kind()), "message": e.to_string()})
}

pub fn zlib_cases(ck: &mut Checks) -> Vec<Value> {
    let mut out: Vec<Value> = Vec::new();
    let payloads: Vec<(&str, Vec<u8>)> = vec![
        ("empty", vec![]),
        ("small", b"hello hello hello".to_vec()),
        ("pattern_100k", (0..100_000usize).map(|i| ((i * 31 + 7) % 256) as u8).collect()),
        ("zeros_1m", vec![0u8; 1 << 20]),
        ("randomish_10k", {
            let mut x = 0x12345678u32;
            (0..10_000).map(|_| { x ^= x << 13; x ^= x >> 17; x ^= x << 5; (x >> 24) as u8 })
                .collect()
        }),
    ];
    for (name, data) in &payloads {
        let comp = zlib_compress(data);
        for (max_name, max) in [("exact", data.len() as u64),
                                ("over_by_one_needed", data.len().saturating_sub(1) as u64),
                                ("zero", 0u64), ("huge", u64::MAX)] {
            if name != &"small" && max_name == "zero" {
                continue;
            }
            let id = format!("zlib.pooled.{name}.max_{max_name}");
            let r = decompress_zlib_pooled(&comp, max);
            out.push(json!({"id": id, "compressed": input_hex(&comp), "max": max.to_string(),
                "result": r.as_ref().map(|b| bytes_json(b)).unwrap_or(Value::Null),
                "error": r.err().map(|e| io_err_json(&e))}));
            ck.reg("zlib.pooled", "zlib.json", Some(&id),
                   "decompress_zlib_pooled(compressed, max) result/error exactly (max boundary)");
        }
    }
    // Corrupt/truncated/garbage one-shot.
    let good = zlib_compress(b"hello hello hello hello");
    let corrupt: Vec<(&str, Vec<u8>)> = vec![
        ("empty_input", vec![]),
        ("garbage", vec![0xFF; 16]),
        ("truncated_half", good[..good.len() / 2].to_vec()),
        ("truncated_adler", good[..good.len() - 2].to_vec()),
        ("bad_adler", { let mut c = good.clone(); let n = c.len(); c[n - 1] ^= 0xFF; c }),
        ("trailing_garbage", [good.clone(), vec![1, 2, 3]].concat()),
        ("header_only", good[..2].to_vec()),
        ("gzip_not_zlib", {
            use std::io::Write;
            let mut e = flate2::write::GzEncoder::new(Vec::new(), flate2::Compression::default());
            e.write_all(b"hello").unwrap();
            e.finish().unwrap()
        }),
    ];
    for (name, input) in &corrupt {
        let id = format!("zlib.pooled_corrupt.{name}");
        let r = decompress_zlib_pooled(input, 1 << 20);
        out.push(json!({"id": id, "compressed": input_hex(input), "max": (1u64 << 20).to_string(),
            "result": r.as_ref().map(|b| bytes_json(b)).unwrap_or(Value::Null),
            "error": r.err().map(|e| io_err_json(&e))}));
        ck.reg("zlib.pooled_corrupt", "zlib.json", Some(&id),
               "decompress_zlib_pooled corrupt input error kind/message exactly");
    }
    // InflateReader scripted scenarios.
    let data: Vec<u8> = (0..50_000usize).map(|i| ((i * 31 + 7) % 256) as u8).collect();
    let comp = zlib_compress(&data);
    for (name, chunk, max) in [("chunk_4096", 4096usize, 1u64 << 20),
                               ("chunk_1", 1, 1 << 20),
                               ("chunk_0_clamped", 0, 1 << 20),
                               ("chunk_huge", 1 << 20, 1 << 20),
                               ("max_exact", 4096, data.len() as u64),
                               ("max_under", 4096, (data.len() - 1) as u64)] {
        let id = format!("zlib.reader.{name}");
        let mut r = InflateReader::with_chunk(&comp, max, chunk);
        let mut steps = Vec::new();
        let mut record = |r: &InflateReader<'_>, op: &str, result: Value| {
            steps.push(json!({"op": op, "result": result,
                "available_len": r.available().len(),
                "available_sha256": crate::sha(r.available()),
                "total_out": r.total_out(), "is_done": r.is_done(),
                "stream_ended": r.stream_ended(),
                "compressed_progress": r.compressed_progress()}));
        };
        record(&r, "initial", json!(null));
        for need in [1usize, 100, 4096, 10_000] {
            let res = r.ensure(need);
            record(&r, &format!("ensure_{need}"),
                   match res { Ok(b) => json!(b), Err(e) => io_err_json(&e) });
            r.consume(need.min(r.available().len()));
            record(&r, &format!("consume_{need}"), json!(null));
        }
        let res = r.ensure(usize::MAX / 2);
        record(&r, "ensure_huge", match res { Ok(b) => json!(b), Err(e) => io_err_json(&e) });
        r.consume(1_000_000); // oracle panics (debug) / wraps (release) on consume(usize::MAX): declared gap, see coverage.md
        record(&r, "consume_all", json!(null));
        out.push(json!({"id": id, "compressed": input_hex(&comp), "chunk": chunk,
                        "max": max.to_string(), "steps": steps,
                        "chunk_const": InflateReader::CHUNK}));
        ck.reg("zlib.reader", "zlib.json", Some(&id),
               "InflateReader ensure/consume trace: available len+sha, total_out, is_done, stream_ended, compressed_progress exactly");
    }
    // read_to_end variants.
    for (name, input, max, pre_consume) in [
        ("plain", comp.clone(), 1u64 << 20, 0usize),
        ("after_peek_consume", comp.clone(), 1 << 20, 100),
        ("max_under", comp.clone(), (data.len() - 1) as u64, 0),
        ("truncated", comp[..comp.len() - 5].to_vec(), 1 << 20, 0),
        ("empty_payload", zlib_compress(&[]), 0, 0),
    ] {
        let id = format!("zlib.read_to_end.{name}");
        let mut r = InflateReader::new(&input, max);
        if pre_consume > 0 {
            let _ = r.ensure(pre_consume);
            r.consume(pre_consume);
        }
        let res = r.read_to_end();
        out.push(json!({"id": id, "compressed": input_hex(&input), "max": max.to_string(),
                        "pre_consume": pre_consume,
                        "result": res.as_ref().map(|b| bytes_json(b)).unwrap_or(Value::Null),
                        "error": res.err().map(|e| io_err_json(&e))}));
        ck.reg("zlib.read_to_end", "zlib.json", Some(&id),
               "InflateReader::read_to_end result/error exactly");
    }
    // Pool retention semantics (single-threaded sequence; restore default 1).
    drain_pool();
    set_pool_retention(1);
    let mut pool_steps = Vec::new();
    let mut snap = |label: &str| {
        pool_steps.push(json!({"step": label, "parked_states": parked_states()}));
    };
    snap("after_drain_retention1");
    warm_pool();
    snap("after_warm");
    warm_pool();
    snap("after_warm_again");
    let _ = decompress_zlib_pooled(&good, 1024).unwrap();
    snap("after_pooled_decompress");
    drain_pool();
    snap("after_drain");
    set_pool_retention(0);
    warm_pool();
    snap("retention0_warm_noop");
    let _ = decompress_zlib_pooled(&good, 1024).unwrap();
    snap("retention0_after_decompress");
    set_pool_retention(3);
    {
        let _r1 = InflateReader::new(&good, 1024);
        let _r2 = InflateReader::new(&good, 1024);
        snap("two_readers_alive");
    }
    snap("two_readers_dropped_retention3");
    set_pool_retention(1);
    snap("retention_lowered_no_evict");
    drain_pool();
    snap("final_drain");
    out.push(json!({"id": "zlib.pool_retention", "steps": pool_steps}));
    ck.reg("zlib.pool", "zlib.json", Some("zlib.pool_retention"),
           "pool retention sequence: warm/drain/parked_states/set_pool_retention effects exactly (single thread)");
    // Reuse after error: corrupt then good on same pool.
    let bad = decompress_zlib_pooled(&[0xFF; 8], 1024);
    let good_after = decompress_zlib_pooled(&good, 1024);
    out.push(json!({"id": "zlib.reuse_after_error",
        "bad_error": bad.err().map(|e| io_err_json(&e)),
        "good_after": good_after.map(|b| bytes_json(&b)).unwrap_or(Value::Null)}));
    ck.reg("zlib.pool", "zlib.json", Some("zlib.reuse_after_error"),
           "pooled state not poisoned by corrupt input");
    out
}
