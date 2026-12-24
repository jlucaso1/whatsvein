// Slice 9c node parsing, record codec and restated crypto cases.
use crate::Cases;
use crate::patches_cases::{
    action_value, aerr, index_mac_of, keys, make_patch, mutation_out_proj, patch_json, record_json,
    record_of, signed,
    state_json, COLL, KID, MASTER, MASTER2,
};
use crate::validation_cases::{
    base_external, base_patch, base_record, base_snapshot, external_proj, hex_bytes, jhex,
    mutation_proj, onum, oracle_external, oracle_patch, oracle_record, oracle_snapshot, patch_proj,
    record_proj, snapshot_proj, to_hex, with,
};
use serde_json::{Value, json};
use std::borrow::Cow;
use wacore_appstate::hash::{generate_content_mac, generate_index_mac, generate_patch_mac, HashState};
use wacore_appstate::keys::expand_app_state_keys;
use wacore_appstate::lthash::WAPATCH_INTEGRITY;
use wacore_appstate::patch_decode::{
    CollectionSyncError, PatchDecodeError, PatchList, parse_patch_list, parse_patch_lists,
    parse_sync_patch_list_ref, parse_sync_patch_lists_ref,
};
use wacore_binary::node::{Attrs, Node, NodeContent, NodeValue};
use waproto::protobuf::Message as _;
use waproto::whatsapp as wa;

fn oracle_node(j: &Value) -> Node {
    let attrs: Vec<(Cow<'static, str>, NodeValue)> = j["attrs"]
        .as_array()
        .unwrap()
        .iter()
        .map(|pair| {
            (
                Cow::Owned(pair[0].as_str().unwrap().to_string()),
                NodeValue::String(pair[1].as_str().unwrap().into()),
            )
        })
        .collect();
    let content = match &j["content"] {
        Value::Null => None,
        Value::Object(map) => {
            if let Some(hex) = map.get("bytes") {
                Some(NodeContent::Bytes(hex_bytes(hex.as_str().unwrap())))
            } else if let Some(s) = map.get("str") {
                Some(NodeContent::String(s.as_str().unwrap().into()))
            } else if let Some(nodes) = map.get("nodes") {
                Some(NodeContent::Nodes(
                    nodes.as_array().unwrap().iter().map(oracle_node).collect(),
                ))
            } else {
                None
            }
        }
        _ => None,
    };
    Node {
        tag: Cow::Owned(j["tag"].as_str().unwrap().to_string()),
        attrs: Attrs(attrs.into_iter().collect()),
        content,
    }
}

fn node(tag: &str, attrs: Vec<(&str, &str)>, content: Value) -> Value {
    json!({
        "tag": tag,
        "attrs": attrs.iter().map(|(k, v)| json!([k, v])).collect::<Vec<_>>(),
        "content": content
    })
}
fn nodes(children: Vec<Value>) -> Value {
    json!({"nodes": children})
}
fn patch_list_proj(list: &PatchList) -> String {
    format!(
        "{}|{}|[{}]|{}|{}|{}",
        list.name.as_str(),
        list.has_more_patches,
        list.patches.iter().map(patch_proj).collect::<Vec<_>>().join(";"),
        list.snapshot.is_some(),
        list.snapshot_ref
            .as_ref()
            .map(external_proj)
            .unwrap_or_else(|| "null|null|null|null|null|null".into()),
        list.error
            .as_ref()
            .map(|e| e.to_string())
            .unwrap_or_else(|| "null".into())
    )
}
fn pderr(e: &PatchDecodeError) -> String {
    let code = match e {
        PatchDecodeError::MissingSyncCollection => "MissingSyncCollection",
        PatchDecodeError::MissingSyncNode => "MissingSyncNode",
        PatchDecodeError::MissingCollectionName => "MissingCollectionName",
        PatchDecodeError::Binary(_) => "Binary",
        PatchDecodeError::UnmarshalPatch(_) => "UnmarshalPatch",
    };
    format!("err|{code}|{e}")
}

pub fn node_cases(c: &mut Cases) {
    let patch_bytes = |version: u64| {
        to_hex(&oracle_patch(&with(base_patch(), "v", json!(version))).encode_to_vec())
    };
    let ext_bytes = to_hex(&oracle_external(&base_external()).encode_to_vec());
    let collection = |attrs: Vec<(&str, &str)>, children: Vec<Value>| {
        node("collection", attrs, nodes(children))
    };
    let full = collection(
        vec![("name", "regular"), ("has_more_patches", "true"), ("version", "7")],
        vec![
            node("snapshot", vec![], json!({"bytes": ext_bytes})),
            node(
                "patches",
                vec![],
                nodes(vec![
                    node("patch", vec![], json!({"bytes": patch_bytes(1)})),
                    node("patch", vec![], json!({"bytes": patch_bytes(2)})),
                    node("other", vec![], json!({"bytes": patch_bytes(3)})),
                    node("patch", vec![], json!({"str": "x"})),
                ]),
            ),
        ],
    );
    let iq = |collections: Vec<Value>| {
        node("iq", vec![("type", "result")], nodes(vec![node("sync", vec![], nodes(collections))]))
    };
    let single_variants: Vec<Value> = vec![
        iq(vec![full.clone()]),
        iq(vec![collection(vec![("name", "something_new")], vec![])]),
        iq(vec![collection(vec![], vec![])]),
        iq(vec![collection(vec![("name", "regular"), ("has_more_patches", "yes")], vec![])]),
        iq(vec![collection(vec![("name", "regular"), ("has_more_patches", "1")], vec![])]),
        iq(vec![collection(vec![("name", "regular"), ("has_more_patches", "FALSE")], vec![])]),
        iq(vec![collection(
            vec![("name", "regular"), ("name", "critical_block")],
            vec![],
        )]),
        iq(vec![collection(
            vec![("name", "regular")],
            vec![node("snapshot", vec![], json!({"bytes": "ffffff"}))],
        )]),
        iq(vec![collection(
            vec![("name", "regular")],
            vec![node("snapshot", vec![], json!({"str": "x"}))],
        )]),
        iq(vec![collection(
            vec![("name", "regular")],
            vec![node(
                "patches",
                vec![],
                nodes(vec![node("patch", vec![], json!({"bytes": "ffffff"}))]),
            )],
        )]),
        node("iq", vec![], nodes(vec![])),
        node("iq", vec![], nodes(vec![node("sync", vec![], nodes(vec![]))])),
        node("sync", vec![], nodes(vec![full.clone()])),
    ];
    for input in &single_variants {
        let oracle = oracle_node(input);
        let expect = match parse_patch_list(&oracle) {
            Ok(list) => format!("ok|{}", patch_list_proj(&list)),
            Err(e) => pderr(&e),
        };
        c.push("patches", "node.parse_list", input.clone(), expect);
        let expect = match parse_sync_patch_list_ref(&oracle.as_node_ref()) {
            Ok((list, version)) => {
                format!("ok|{}|{}", patch_list_proj(&list), onum(&version))
            }
            Err(e) => pderr(&e),
        };
        c.push("patches", "node.parse_sync_list", input.clone(), expect);
    }
    // Collection error classification.
    let error_collection = |code: Option<&str>, text: Option<&str>, has_more: &str| {
        let mut error_attrs: Vec<(&str, &str)> = vec![];
        if let Some(code) = code {
            error_attrs.push(("code", code));
        }
        if let Some(text) = text {
            error_attrs.push(("text", text));
        }
        iq(vec![collection(
            vec![("name", "regular"), ("type", "error"), ("has_more_patches", has_more)],
            vec![node("error", error_attrs, Value::Null)],
        )])
    };
    let error_variants: Vec<Value> = vec![
        error_collection(Some("409"), None, "true"),
        error_collection(Some("409"), None, "false"),
        error_collection(Some("400"), Some("bad"), "false"),
        error_collection(Some("404"), Some("gone"), "false"),
        error_collection(Some("500"), Some("oops"), "false"),
        error_collection(Some("abc"), Some("oops"), "false"),
        error_collection(None, Some("oops"), "false"),
        error_collection(Some("65536"), Some("oops"), "false"),
        error_collection(Some("+409"), None, "true"),
        error_collection(Some("0409"), None, "true"),
        iq(vec![collection(
            vec![("name", "regular"), ("type", "error")],
            vec![],
        )]),
        iq(vec![collection(
            vec![("name", "regular"), ("type", "result")],
            vec![node("error", vec![("code", "409")], Value::Null)],
        )]),
        // Collection error wins over unreadable snapshot.
        iq(vec![collection(
            vec![("name", "regular"), ("type", "error")],
            vec![
                node("error", vec![("code", "500"), ("text", "oops")], Value::Null),
                node("snapshot", vec![], json!({"bytes": "ffffff"})),
            ],
        )]),
    ];
    for input in &error_variants {
        let oracle = oracle_node(input);
        let expect = match parse_patch_list(&oracle) {
            Ok(list) => format!("ok|{}", patch_list_proj(&list)),
            Err(e) => pderr(&e),
        };
        c.push("patches", "node.parse_list", input.clone(), expect);
    }
    // Multi-collection parsing, both roots, version attrs.
    let multi_variants: Vec<Value> = vec![
        iq(vec![
            collection(vec![("name", "regular"), ("version", "3")], vec![]),
            node("other", vec![], Value::Null),
            collection(vec![("name", "critical_block"), ("version", "x")], vec![]),
        ]),
        node(
            "sync",
            vec![],
            nodes(vec![collection(vec![("name", "regular_low")], vec![])]),
        ),
        node("iq", vec![], nodes(vec![])),
        node("sync", vec![], Value::Null),
        iq(vec![collection(vec![], vec![])]),
    ];
    for input in &multi_variants {
        let oracle = oracle_node(input);
        let expect = match parse_patch_lists(&oracle) {
            Ok(lists) => format!(
                "ok|[{}]",
                lists.iter().map(patch_list_proj).collect::<Vec<_>>().join(";")
            ),
            Err(e) => pderr(&e),
        };
        c.push("patches", "node.parse_lists", input.clone(), expect);
        let expect = match parse_sync_patch_lists_ref(&oracle.as_node_ref()) {
            Ok(lists) => format!(
                "ok|[{}]",
                lists
                    .iter()
                    .map(|(list, version)| format!("{}|{}", patch_list_proj(list), onum(version)))
                    .collect::<Vec<_>>()
                    .join(";")
            ),
            Err(e) => pderr(&e),
        };
        c.push("patches", "node.parse_sync_lists", input.clone(), expect);
    }
    let _ = CollectionSyncError::Conflict { has_more: true };
    let _ = (record_proj, mutation_proj, snapshot_proj, jhex);
}

pub fn record_crypto_cases(c: &mut Cases) {
    let idx = "[\"archive\",\"1@s.whatsapp.net\"]";
    // Expand keys.
    for master in [MASTER, MASTER2, [0u8; 32]] {
        let k = expand_app_state_keys(&master);
        let expect = [
            to_hex(&k.index),
            to_hex(&k.value_encryption),
            to_hex(&k.value_mac),
            to_hex(&k.snapshot_mac),
            to_hex(&k.patch_mac),
        ]
        .join("|");
        c.push(
            "patches",
            "crypto.expand",
            json!({"master": to_hex(&master)}),
            expect,
        );
    }
    // Index and content MACs.
    let k = keys();
    c.push(
        "patches",
        "crypto.index_mac",
        json!({"index": to_hex(idx.as_bytes()), "key": to_hex(&k.index)}),
        to_hex(&generate_index_mac(idx.as_bytes(), &k.index)),
    );
    for op in [0, 1] {
        let operation = if op == 1 {
            wa::syncd_mutation::SyncdOperation::REMOVE
        } else {
            wa::syncd_mutation::SyncdOperation::SET
        };
        c.push(
            "patches",
            "crypto.content_mac",
            json!({"op": op, "data": "aabbcc", "kid": to_hex(KID), "key": to_hex(&k.value_mac)}),
            to_hex(&generate_content_mac(operation, &[0xaa, 0xbb, 0xcc], KID, &k.value_mac)),
        );
    }
    // Patch and snapshot MACs over typed values.
    let (set_a, _) = signed(0, idx, 100);
    let patch = make_patch(1, vec![set_a.clone()]);
    c.push(
        "patches",
        "crypto.patch_mac",
        json!({
            "patch": patch_json(&patch), "name": COLL,
            "key": to_hex(&k.patch_mac), "version": 1
        }),
        to_hex(&generate_patch_mac(&patch, COLL, &k.patch_mac, 1)),
    );
    let mut state = HashState::default();
    state.version = 2;
    state.hash = [3u8; 128];
    c.push(
        "patches",
        "crypto.snapshot_mac",
        json!({
            "version": 2, "hash": to_hex(&state.hash), "name": COLL,
            "key": to_hex(&k.snapshot_mac)
        }),
        to_hex(&state.generate_snapshot_mac(COLL, &k.snapshot_mac)),
    );
    // LTHash apply.
    let base = vec![1u8; 128];
    let operand = vec![2u8; 32];
    c.push(
        "patches",
        "crypto.lthash",
        json!({
            "base": to_hex(&base),
            "subtract": [to_hex(&operand)],
            "add": [to_hex(&operand), to_hex(&[9u8; 32])]
        }),
        to_hex(&WAPATCH_INTEGRITY.subtract_then_add(
            &base,
            &[operand.clone()],
            &[operand, vec![9u8; 32]],
        )),
    );
    // Value MAC tail: designer-computed JS slice (private in oracle).
    for len in [0usize, 1, 16, 17, 31, 32, 33, 64] {
        let blob: Vec<u8> = (0..len).map(|i| i as u8).collect();
        let start = if len >= 32 { len - 32 } else { (2 * len).saturating_sub(32) };
        c.push(
            "patches",
            "crypto.value_tail",
            json!({"blob": to_hex(&blob)}),
            to_hex(&blob[start..]),
        );
    }
    // has_baseline.
    for (version, boot) in [(0u64, false), (0, true), (1, false)] {
        let mut s = HashState::default();
        s.version = version;
        s.bootstrapped = boot;
        c.push(
            "patches",
            "crypto.has_baseline",
            json!({"state": state_json(&s)}),
            s.has_baseline().to_string(),
        );
    }
    // Record encode/decode round trip through the oracle encoder.
    let value_bytes = action_value(100).encode_to_vec();
    let (mutation, value_mac) = signed(0, idx, 100);
    c.push(
        "patches",
        "record.encode",
        json!({
            "op": 0, "index": to_hex(idx.as_bytes()), "value": to_hex(&value_bytes),
            "version": 1, "master": to_hex(&MASTER), "kid": to_hex(KID),
            "iv": to_hex(&[0u8; 16])
        }),
        format!(
            "{}|{}|{}",
            to_hex(&index_mac_of(&mutation)),
            to_hex(mutation.record.value.blob.as_ref().unwrap()),
            to_hex(&value_mac)
        ),
    );
    let decode_variants: Vec<(wa::SyncdRecord, bool)> = vec![
        (record_of(&mutation), true),
        (record_of(&mutation), false),
        ({
            let mut r = record_of(&mutation);
            let mut blob = r.value.blob.clone().unwrap();
            blob[20] ^= 1;
            let mut value = wa::SyncdValue::default();
            value.blob = Some(blob);
            r.value = value.into();
            r
        }, true),
        ({
            let mut r = record_of(&mutation);
            let mut value = wa::SyncdValue::default();
            value.blob = Some(vec![1u8; 10]);
            r.value = value.into();
            r
        }, true),
        ({
            let mut r = record_of(&mutation);
            r.value = Default::default();
            r
        }, true),
        ({
            let mut r = record_of(&mutation);
            r.index = Default::default();
            r
        }, true),
        ({
            let mut r = record_of(&mutation);
            let mut index = wa::SyncdIndex::default();
            index.blob = Some(vec![0u8; 32]);
            r.index = index.into();
            r
        }, true),
    ];
    for (record, validate) in decode_variants {
        let expect = match wacore_appstate::decode_record(
            wa::syncd_mutation::SyncdOperation::SET,
            &record,
            &keys(),
            KID,
            validate,
        ) {
            Ok((m, macs)) => format!(
                "ok|{}",
                mutation_out_proj(&m, &macs.index_mac, &macs.value_mac)
            ),
            Err(e) => aerr(&e),
        };
        c.push(
            "patches",
            "record.decode",
            json!({
                "op": 0, "record": record_json(&record), "master": to_hex(&MASTER),
                "kid": to_hex(KID), "validate": validate
            }),
            expect,
        );
    }
    // Mutation summary: designer-computed (private in oracle).
    let summary = |muts: Vec<(i64, Vec<&str>)>, expect: &str, c: &mut Cases| {
        c.push(
            "patches",
            "process.summary",
            json!({
                "muts": muts.iter().map(|(op, index)| json!({"op": op, "index": index})).collect::<Vec<_>>()
            }),
            expect.to_string(),
        );
    };
    summary(vec![], "", c);
    summary(vec![(0, vec!["archive", "x"])], "SET archive", c);
    summary(
        vec![(0, vec!["archive"]), (0, vec!["archive"]), (1, vec!["archive"])],
        "SET archive×2, REMOVE archive",
        c,
    );
    summary(vec![(0, vec!["nope"]), (0, vec![])], "SET <unknown-command>, SET <no-command>", c);
    summary(vec![(7, vec!["archive"])], "UNKNOWN archive", c);
    let many: Vec<(i64, Vec<&str>)> = [
        "archive", "mute", "pin", "star", "deleteChat", "clearChat", "label_edit",
        "quick_reply", "favoriteSticker", "contact", "call_log", "note_edit",
        "customer_data", "payment_info",
    ]
    .iter()
    .map(|cmd| (0, vec![*cmd]))
    .collect();
    summary(
        many,
        "SET archive, SET mute, SET pin, SET star, SET deleteChat, SET clearChat, \
         SET label_edit, SET quick_reply, SET favoriteSticker, SET contact, \
         SET call_log, SET note_edit, … +2 more",
        c,
    );
    let _ = base_snapshot();
}
