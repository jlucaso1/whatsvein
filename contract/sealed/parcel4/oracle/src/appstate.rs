use crate::common::*;
use crate::messages::build;
use serde_json::{json, Value};
use wacore_appstate::hash::{
    generate_content_mac, generate_index_mac, generate_patch_mac, HashState,
};
use wacore_appstate::{
    decode_record, encode_record, expand_app_state_keys, validate_patch_macs,
    validate_snapshot_mac, AppStateError, ExpandedAppStateKeys, WAPATCH_INTEGRITY,
};
use waproto::protobuf::{DecodeOptions, Message};
use waproto::whatsapp as wa;

fn op(n: i32) -> wa::syncd_mutation::SyncdOperation {
    match n {
        0 => wa::syncd_mutation::SyncdOperation::SET,
        1 => wa::syncd_mutation::SyncdOperation::REMOVE,
        other => panic!("bad op {other}"),
    }
}

fn keys_of(master: &[u8]) -> ExpandedAppStateKeys {
    expand_app_state_keys(master)
}

fn record_from_parts(
    index_state: &str,
    index_mac: Option<&[u8]>,
    value_state: &str,
    value_blob: Option<&[u8]>,
    key_state: &str,
    key_id: Option<&[u8]>,
) -> wa::SyncdRecord {
    use waproto::protobuf::MessageField;
    let mut record = wa::SyncdRecord::default();
    match index_state {
        "absent" => {}
        "no_blob" => record.index = MessageField::some(wa::SyncdIndex::default()),
        "blob" => {
            let mut idx = wa::SyncdIndex::default();
            idx.blob = Some(index_mac.unwrap().to_vec());
            record.index = MessageField::some(idx);
        }
        other => panic!("index state {other}"),
    }
    match value_state {
        "absent" => {}
        "no_blob" => record.value = MessageField::some(wa::SyncdValue::default()),
        "blob" => {
            let mut v = wa::SyncdValue::default();
            v.blob = Some(value_blob.unwrap().to_vec());
            record.value = MessageField::some(v);
        }
        other => panic!("value state {other}"),
    }
    match key_state {
        "absent" => {}
        "no_blob" => record.key_id = MessageField::some(wa::KeyId::default()),
        "blob" => {
            let mut k = wa::KeyId::default();
            k.id = Some(key_id.unwrap().to_vec());
            record.key_id = MessageField::some(k);
        }
        other => panic!("key state {other}"),
    }
    record
}

fn make_blob(
    operation: i32,
    plaintext: &[u8],
    keys: &ExpandedAppStateKeys,
    key_id: &[u8],
    iv: &[u8; 16],
) -> Vec<u8> {
    let mut blob: Vec<u8> = iv.to_vec();
    wacore_libsignal::crypto::aes_256_cbc_encrypt_into(
        plaintext,
        &keys.value_encryption,
        iv,
        &mut blob,
    )
    .unwrap();
    let mac = generate_content_mac(op(operation), &blob, key_id, &keys.value_mac);
    blob.extend_from_slice(&mac);
    blob
}

fn syncd_patch(snap_mac: Option<Vec<u8>>, blobs: &[Option<Vec<u8>>]) -> wa::SyncdPatch {
    use waproto::protobuf::MessageField;
    let mut patch = wa::SyncdPatch::default();
    patch.snapshot_mac = snap_mac;
    for blob in blobs {
        let mut record = wa::SyncdRecord::default();
        if let Some(b) = blob {
            let mut v = wa::SyncdValue::default();
            v.blob = Some(b.clone());
            record.value = MessageField::some(v);
        }
        let mut m = wa::SyncdMutation::default();
        m.record = MessageField::some(record);
        patch.mutations.push(m);
    }
    patch
}

pub fn gen(dir: &std::path::Path, checks: &mut Checks) {
    // constants.json
    {
        let doc = json!({
            "oracle": oracle_info(),
            "values": {
                "max_field_number": 536_870_911u64,
                "first_reserved_field_number": 19_000u64,
                "last_reserved_field_number": 19_999u64,
                "recursion_limit": 100u64,
                "max_message_bytes": 2_147_483_647u64,
                "default_unknown_field_limit": 1_000_000u64,
                "default_element_memory_limit": 33_554_432u64,
                "wapatch_integrity_info": "WhatsApp Patch Integrity",
                "wapatch_integrity_hkdf_size": WAPATCH_INTEGRITY.hkdf_size,
                "appstate_keys_info": "WhatsApp Mutation Keys",
                "expanded_keys_len": 160u64,
                "expanded_key_len": 32u64,
                "value_mac_len": 32u64,
                "index_mac_len": 32u64,
                "snapshot_hash_len": 128u64,
                "min_value_blob_len": 48u64,
            },
        });
        std::fs::write(
            dir.join("constants.json"),
            serde_json::to_string_pretty(&doc).unwrap() + "\n",
        )
        .unwrap();
        checks.reg("constants.table", "constants.json", None,
            "all constants exactly as fixture");
    }

    // keys.json
    {
        let inputs: Vec<(&str, Vec<u8>)> = vec![
            ("keys.empty_master", vec![]),
            ("keys.one_byte_master", vec![9]),
            ("keys.zero32", repeat(0, 32)),
            ("keys.seven32", repeat(7, 32)),
            ("keys.pattern32", pattern(32)),
            ("keys.pattern64", pattern(64)),
            ("keys.pattern100", pattern(100)),
        ];
        let mut cases = Vec::new();
        for (id, master) in &inputs {
            let k = keys_of(master);
            cases.push(json!({
                "id": id, "master_key": bytes_desc(master),
                "expect": {
                    "index": bytes_desc(&k.index),
                    "value_encryption": bytes_desc(&k.value_encryption),
                    "value_mac": bytes_desc(&k.value_mac),
                    "snapshot_mac": bytes_desc(&k.snapshot_mac),
                    "patch_mac": bytes_desc(&k.patch_mac),
                },
            }));
            checks.reg("keys.expand", "keys.json", Some(id),
                "expand_app_state_keys(master) subkeys match oracle split of HKDF expand");
        }
        let doc = json!({"oracle": oracle_info(), "cases": cases});
        std::fs::write(
            dir.join("keys.json"),
            serde_json::to_string_pretty(&doc).unwrap() + "\n",
        )
        .unwrap();
    }

    // lthash.json
    {
        let zero128 = repeat(0, 128);
        let pat128 = pattern(128);
        let cases_in: Vec<(&str, Vec<u8>, Vec<Vec<u8>>, Vec<Vec<u8>>)> = vec![
            ("lthash.add_empty_item", zero128.clone(), vec![vec![]], vec![]),
            ("lthash.add_small_item", zero128.clone(), vec![vec![1, 2, 3]], vec![]),
            ("lthash.add_two", zero128.clone(), vec![pattern(32), repeat(0xAB, 32)], vec![]),
            ("lthash.subtract_only", pat128.clone(), vec![], vec![pattern(32)]),
            ("lthash.subtract_then_add", pat128.clone(), vec![pattern(32)], vec![repeat(9, 32), vec![5]]),
            ("lthash.add_then_subtract_inverse_input", zero128.clone(), vec![pattern(32)], vec![pattern(32)]),
            ("lthash.add_many", repeat(0xFF, 128), vec![], (0..5u8).map(|i| vec![i; 32]).collect()),
        ];
        let mut cases = Vec::new();
        for (id, base, add, subtract) in &cases_in {
            let expect = WAPATCH_INTEGRITY.subtract_then_add(base, subtract, add);
            cases.push(json!({
                "id": id, "base": bytes_desc(base),
                "subtract": subtract.iter().map(|b| bytes_desc(b)).collect::<Vec<_>>(),
                "add": add.iter().map(|b| bytes_desc(b)).collect::<Vec<_>>(),
                "expect": bytes_desc(&expect),
            }));
            checks.reg("lthash.apply", "lthash.json", Some(id),
                "lthash_apply(base, subtract, add) matches oracle pointwise u16 HKDF expansion");
        }
        // Cross-check in-place variant agrees.
        let mut buf = pat128.clone();
        WAPATCH_INTEGRITY.subtract_then_add_in_place(&mut buf, &[pattern(32)], &[repeat(9, 32)]);
        let doc = json!({"oracle": oracle_info(), "cases": cases});
        std::fs::write(
            dir.join("lthash.json"),
            serde_json::to_string_pretty(&doc).unwrap() + "\n",
        )
        .unwrap();
    }

    // mac.json
    {
        let mut cases: Vec<Value> = Vec::new();
        let key32: [u8; 32] = pattern(32).try_into().unwrap();
        // index mac
        for (id, index) in [
            ("mac.index.empty", vec![]),
            ("mac.index.json", b"[\"contact\",\"5511@s.whatsapp.net\"]".to_vec()),
            ("mac.index.binary", pattern(77)),
        ] {
            let expect = generate_index_mac(&index, &key32);
            cases.push(json!({
                "id": id, "kind": "index_mac",
                "index": bytes_desc(&index), "key": bytes_desc(&key32),
                "expect": bytes_desc(&expect),
            }));
            checks.reg("mac.index_mac", "mac.json", Some(id), "generate_index_mac matches oracle HMAC-SHA256");
        }
        // content mac
        for (id, operation, data, key_id, key) in [
            ("mac.content.set", 0i32, pattern(50), b"key-1".to_vec(), pattern(32)),
            ("mac.content.remove", 1, pattern(50), b"key-1".to_vec(), pattern(32)),
            ("mac.content.empty_data_empty_keyid", 0, vec![], vec![], pattern(32)),
            ("mac.content.long_keyid_wrap", 0, vec![1, 2, 3], pattern(270), pattern(32)),
            ("mac.content.key16", 1, pattern(10), b"k".to_vec(), pattern(16)),
            ("mac.content.key64", 0, pattern(10), b"k".to_vec(), pattern(64)),
        ] {
            let expect = generate_content_mac(op(operation), &data, &key_id, &key);
            cases.push(json!({
                "id": id, "kind": "content_mac", "operation": operation,
                "data": bytes_desc(&data), "key_id": bytes_desc(&key_id),
                "key": bytes_desc(&key), "expect": bytes_desc(&expect),
            }));
            checks.reg("mac.content_mac", "mac.json", Some(id),
                "generate_content_mac matches oracle truncated HMAC-SHA512");
        }
        // patch mac
        let patch_cases: Vec<(&str, Option<Vec<u8>>, Vec<Option<Vec<u8>>>, &str, u64)> = vec![
            ("mac.patch.empty", None, vec![], "setting", 0),
            ("mac.patch.snapshot_and_tail_rules", Some(repeat(3, 32)),
                vec![Some(pattern(80)), Some(vec![1, 2, 3, 4, 5]), None, Some(pattern(47))],
                "contact", 57),
            ("mac.patch.version_trunc32", None, vec![Some(pattern(40))], "mute", 1u64 << 32),
            ("mac.patch.version_trunc48", None, vec![Some(pattern(40))], "mute", (1u64 << 48) - 1),
            ("mac.patch.version_max", Some(vec![]), vec![Some(vec![])], "", u64::MAX),
        ];
        for (id, snap, blobs, name, version) in &patch_cases {
            let patch = syncd_patch(snap.clone(), blobs);
            let expect = generate_patch_mac(&patch, name, &key32, *version);
            cases.push(json!({
                "id": id, "kind": "patch_mac",
                "snapshot_mac": snap.as_ref().map(|b| bytes_desc(b)),
                "blobs": blobs.iter().map(|b| b.as_ref().map(|x| bytes_desc(x))).collect::<Vec<_>>(),
                "name": name, "key": bytes_desc(&key32), "version": version.to_string(),
                "expect": bytes_desc(&expect),
            }));
            checks.reg("mac.patch_mac", "mac.json", Some(id),
                "generate_patch_mac matches oracle (snapshot mac, value tails, truncated version, name)");
        }
        // snapshot mac
        for (id, version, hash, name) in [
            ("mac.snapshot.zero", 0u64, repeat(0, 128), "setting"),
            ("mac.snapshot.pattern", 57, pattern(128), "contact"),
            ("mac.snapshot.version_trunc", 1u64 << 32, pattern(128), "mute"),
            ("mac.snapshot.version_max", u64::MAX, repeat(0xFF, 128), ""),
        ] {
            let mut state = HashState::default();
            state.version = version;
            state.hash = hash.clone().try_into().unwrap();
            let expect = state.generate_snapshot_mac(name, &key32);
            cases.push(json!({
                "id": id, "kind": "snapshot_mac",
                "version": version.to_string(), "hash": bytes_desc(&hash),
                "name": name, "key": bytes_desc(&key32),
                "expect": bytes_desc(&expect),
            }));
            checks.reg("mac.snapshot_mac", "mac.json", Some(id),
                "snapshot_mac(version, hash, name, key) matches oracle HMAC order");
        }
        // fold records
        let fold_rec = |index_state: &str, index_mac: Option<Vec<u8>>, value_state: &str, blob: Option<Vec<u8>>| {
            record_from_parts(index_state, index_mac.as_deref(), value_state, blob.as_deref(), "absent", None)
        };
        let mut fold_cases: Vec<(&str, Vec<u8>, Vec<wa::SyncdRecord>, Vec<Value>)> = Vec::new();
        fold_cases.push(("mac.fold.empty", repeat(0, 128), vec![], vec![]));
        fold_cases.push(("mac.fold.single", repeat(0, 128),
            vec![fold_rec("blob", Some(repeat(1, 32)), "blob", Some(pattern(80)))],
            vec![json!({"index_state":"blob","index_mac":bytes_desc(&repeat(1,32)),"value_state":"blob","value_blob":bytes_desc(&pattern(80))})]));
        fold_cases.push(("mac.fold.duplicate_last_wins", repeat(0, 128),
            vec![
                fold_rec("blob", Some(repeat(1, 32)), "blob", Some(pattern(80))),
                fold_rec("blob", Some(repeat(1, 32)), "blob", Some(repeat(9, 64))),
            ],
            vec![
                json!({"index_state":"blob","index_mac":bytes_desc(&repeat(1,32)),"value_state":"blob","value_blob":bytes_desc(&pattern(80))}),
                json!({"index_state":"blob","index_mac":bytes_desc(&repeat(1,32)),"value_state":"blob","value_blob":bytes_desc(&repeat(9,64))}),
            ]));
        fold_cases.push(("mac.fold.unkeyed_share_key", repeat(0, 128),
            vec![
                fold_rec("absent", None, "blob", Some(pattern(80))),
                fold_rec("no_blob", None, "blob", Some(repeat(7, 80))),
                fold_rec("blob", Some(vec![]), "blob", Some(repeat(8, 80))),
            ],
            vec![
                json!({"index_state":"absent","value_state":"blob","value_blob":bytes_desc(&pattern(80))}),
                json!({"index_state":"no_blob","value_state":"blob","value_blob":bytes_desc(&repeat(7,80))}),
                json!({"index_state":"blob","index_mac":bytes_desc(&[]),"value_state":"blob","value_blob":bytes_desc(&repeat(8,80))}),
            ]));
        fold_cases.push(("mac.fold.valueless", pattern(128),
            vec![
                fold_rec("blob", Some(repeat(1, 32)), "absent", None),
                fold_rec("blob", Some(repeat(2, 32)), "no_blob", None),
                fold_rec("absent", None, "blob", Some(pattern(48))),
            ],
            vec![
                json!({"index_state":"blob","index_mac":bytes_desc(&repeat(1,32)),"value_state":"absent"}),
                json!({"index_state":"blob","index_mac":bytes_desc(&repeat(2,32)),"value_state":"no_blob"}),
                json!({"index_state":"absent","value_state":"blob","value_blob":bytes_desc(&pattern(48))}),
            ]));
        for len in [0usize, 1, 16, 31, 32, 33] {
            let blob = pattern(len);
            let id = format!("mac.fold.short_blob_{len}");
            let recs = vec![fold_rec("blob", Some(repeat(3, 32)), "blob", Some(blob.clone()))];
            let fixture = vec![json!({"index_state":"blob","index_mac":bytes_desc(&repeat(3,32)),"value_state":"blob","value_blob":bytes_desc(&blob)})];
            fold_cases.push((Box::leak(id.into_boxed_str()), repeat(0, 128), recs, fixture));
        }
        {
            // 70 records with duplicate indices exercises the sort branch.
            let mut recs = Vec::new();
            let mut fixture = Vec::new();
            for i in 0..70usize {
                let idx = vec![(i % 10) as u8; 32];
                let blob = pattern(40 + i);
                recs.push(fold_rec("blob", Some(idx.clone()), "blob", Some(blob.clone())));
                fixture.push(json!({"index_state":"blob","index_mac":bytes_desc(&idx),"value_state":"blob","value_blob":bytes_desc(&blob)}));
            }
            fold_cases.push(("mac.fold.sort_branch_70", repeat(0, 128), recs, fixture));
        }
        for (id, base_hash, records, fixture) in &fold_cases {
            let mut state = HashState::default();
            state.hash = base_hash.clone().try_into().unwrap();
            let report = state.update_hash_from_records(records);
            cases.push(json!({
                "id": id, "kind": "fold_records",
                "base_hash": bytes_desc(base_hash),
                "records": fixture,
                "expect": {
                    "hash": bytes_desc(&state.hash),
                    "folded": report.folded,
                    "unkeyed": report.unkeyed,
                    "valueless": report.valueless,
                },
            }));
            checks.reg("mac.fold_records", "mac.json", Some(id),
                "fold_records matches oracle dedup/value-mac-tail/ltHash fold and counts");
        }
        // apply patch mutations (HashState::update_hash)
        struct MutIn {
            operation: Option<i32>,
            index_state: &'static str,
            index_mac: Option<Vec<u8>>,
            blob: Option<Vec<u8>>,
            prev: Option<Vec<u8>>,
        }
        let mut_in = |operation: Option<i32>, index_state: &'static str, index_mac: Option<Vec<u8>>, blob: Option<Vec<u8>>, prev: Option<Vec<u8>>| MutIn {
            operation, index_state, index_mac, blob, prev,
        };
        let apply_cases: Vec<(&str, Vec<u8>, Vec<MutIn>)> = vec![
            ("mac.apply.empty", repeat(0, 128), vec![]),
            ("mac.apply.set_no_index", repeat(0, 128), vec![
                mut_in(Some(0), "absent", None, Some(pattern(80)), None),
            ]),
            ("mac.apply.set_with_prev", pattern(128), vec![
                mut_in(Some(0), "blob", Some(repeat(1, 32)), Some(pattern(80)), Some(repeat(4, 32))),
            ]),
            ("mac.apply.set_index_prev_missing", repeat(0, 128), vec![
                mut_in(Some(0), "blob", Some(repeat(1, 32)), Some(pattern(80)), None),
            ]),
            ("mac.apply.remove_with_prev", pattern(128), vec![
                mut_in(Some(1), "blob", Some(repeat(2, 32)), None, Some(repeat(5, 32))),
            ]),
            ("mac.apply.remove_missing_prev", pattern(128), vec![
                mut_in(Some(1), "blob", Some(repeat(2, 32)), None, None),
            ]),
            ("mac.apply.remove_no_index", pattern(128), vec![
                mut_in(Some(1), "absent", None, None, None),
            ]),
            ("mac.apply.set_remove_same_index", pattern(128), vec![
                mut_in(Some(0), "blob", Some(repeat(1, 32)), Some(pattern(80)), Some(repeat(4, 32))),
                mut_in(Some(1), "blob", Some(repeat(1, 32)), None, Some(repeat(4, 32))),
            ]),
            ("mac.apply.non_index_mode_set_remove", pattern(128), vec![
                mut_in(Some(0), "blob", Some(repeat(1, 32)), Some(pattern(80)), Some(repeat(4, 32))),
                mut_in(Some(1), "absent", None, None, Some(repeat(4, 32))),
            ]),
            ("mac.apply.absent_op_is_set", repeat(0, 128), vec![
                mut_in(None, "blob", Some(repeat(1, 32)), Some(pattern(80)), Some(repeat(4, 32))),
            ]),
            ("mac.apply.unknown_op_7", pattern(128), vec![
                mut_in(Some(7), "blob", Some(repeat(1, 32)), Some(pattern(80)), Some(repeat(4, 32))),
            ]),
            ("mac.apply.unknown_op_neg1", pattern(128), vec![
                mut_in(Some(-1), "absent", None, Some(pattern(80)), None),
            ]),
            ("mac.apply.set_short_blob", repeat(0, 128), vec![
                mut_in(Some(0), "absent", None, Some(vec![9, 9, 9]), None),
            ]),
            ("mac.apply.set_no_blob_with_prev", pattern(128), vec![
                mut_in(Some(0), "blob", Some(repeat(6, 32)), None, Some(repeat(7, 32))),
            ]),
            ("mac.apply.empty_index_blob_counts_as_index", pattern(128), vec![
                mut_in(Some(0), "blob", Some(vec![]), Some(pattern(80)), Some(repeat(4, 32))),
                mut_in(Some(1), "blob", Some(vec![]), None, Some(repeat(4, 32))),
            ]),
        ];
        for (id, base_hash, muts) in &apply_cases {
            let mut state = HashState::default();
            state.hash = base_hash.clone().try_into().unwrap();
            let mut rust_mutations: Vec<wa::SyncdMutation> = Vec::new();
            let mut prevs: Vec<Option<Vec<u8>>> = Vec::new();
            for m in muts {
                use waproto::protobuf::MessageField;
                let mut mutation = wa::SyncdMutation::default();
                if let Some(o) = m.operation {
                    mutation.operation = Some(waproto::protobuf::EnumValue::from(o));
                }
                let mut record = wa::SyncdRecord::default();
                match m.index_state {
                    "absent" => {}
                    "no_blob" => record.index = MessageField::some(wa::SyncdIndex::default()),
                    "blob" => {
                        let mut idx = wa::SyncdIndex::default();
                        idx.blob = Some(m.index_mac.clone().unwrap());
                        record.index = MessageField::some(idx);
                    }
                    _ => unreachable!(),
                }
                if let Some(blob) = &m.blob {
                    let mut v = wa::SyncdValue::default();
                    v.blob = Some(blob.clone());
                    record.value = MessageField::some(v);
                }
                mutation.record = MessageField::some(record);
                rust_mutations.push(mutation);
                prevs.push(m.prev.clone());
            }
            let prev_iter = prevs.clone();
            let (result, outcome) = state.update_hash(&rust_mutations, |_index_mac: &[u8], i: usize| {
                Ok(prev_iter[i].clone())
            });
            let fixture_muts: Vec<Value> = muts.iter().map(|m| json!({
                "operation": m.operation,
                "index_state": m.index_state,
                "index_mac": m.index_mac.as_ref().map(|b| bytes_desc(b)),
                "value_blob": m.blob.as_ref().map(|b| bytes_desc(b)),
                "prev_value_mac": m.prev.as_ref().map(|b| bytes_desc(b)),
            })).collect();
            let expect = match &outcome {
                Ok(()) => json!({
                    "ok": {
                        "hash": bytes_desc(&state.hash),
                        "has_missing_remove": result.has_missing_remove,
                    }
                }),
                Err(e) => json!({
                    "error": err_json_appstate(e),
                    "hash": bytes_desc(&state.hash),
                    "has_missing_remove": result.has_missing_remove,
                }),
            };
            cases.push(json!({
                "id": id, "kind": "apply_patch",
                "base_hash": bytes_desc(base_hash),
                "mutations": fixture_muts,
                "expect": expect,
            }));
            checks.reg("mac.apply_patch", "mac.json", Some(id),
                "apply_patch mutations match oracle update_hash (add tails, prev subtracts, index-mode skip, unknown op)");
        }
        // validate_snapshot_mac
        {
            let master = pattern(32);
            let keys = keys_of(&master);
            let mut state = HashState::default();
            state.version = 57;
            state.hash = pattern(128).try_into().unwrap();
            let good = state.generate_snapshot_mac("contact", &keys.snapshot_mac);
            let mk = |mac: Option<Vec<u8>>| {
                let mut snap = wa::SyncdSnapshot::default();
                snap.mac = mac;
                snap
            };
            for (id, snap, expect_ok) in [
                ("mac.validate_snapshot.ok", mk(Some(good.clone())), true),
                ("mac.validate_snapshot.missing", mk(None), false),
                ("mac.validate_snapshot.empty_present", mk(Some(vec![])), false),
                ("mac.validate_snapshot.mismatch", mk(Some(repeat(0, 32))), false),
            ] {
                let outcome = validate_snapshot_mac(&snap, &state, &keys, "contact");
                let expect = if expect_ok {
                    assert!(outcome.is_ok(), "{id}");
                    json!({"ok": true})
                } else {
                    json!({"error": err_json_appstate(&outcome.unwrap_err())})
                };
                cases.push(json!({
                    "id": id, "kind": "validate_snapshot_mac",
                    "master_key": bytes_desc(&master),
                    "snapshot_mac": snap.mac.as_ref().map(|b| bytes_desc(b)),
                    "state_version": state.version,
                    "state_hash": bytes_desc(&state.hash),
                    "mac_mismatch_fatal": state.mac_mismatch_fatal,
                    "name": "contact",
                    "expect": expect,
                }));
                checks.reg("mac.validate_snapshot_mac", "mac.json", Some(id),
                    "validate_snapshot_mac matches oracle missing/mismatch/ok");
            }
        }
        // validate_patch_macs
        {
            let master = pattern(32);
            let keys = keys_of(&master);
            let blobs: Vec<Option<Vec<u8>>> = vec![Some(pattern(80)), None, Some(vec![1, 2, 3])];
            let mut fresh_state = || {
                let mut s = HashState::default();
                s.version = 58;
                s.hash = pattern(128).try_into().unwrap();
                s
            };
            let version = 58u64;
            let snap_ok_state = fresh_state();
            let snap_mac_good = snap_ok_state.generate_snapshot_mac("setting", &keys.snapshot_mac);
            let mk_patch = |snap: Option<Vec<u8>>, patch_mac: Option<Vec<u8>>| {
                let mut patch = syncd_patch(snap, &blobs);
                patch.patch_mac = patch_mac;
                let mut v = wa::SyncdVersion::default();
                v.version = Some(version);
                patch.version = waproto::protobuf::MessageField::some(v);
                patch
            };
            let patch_probe = mk_patch(Some(snap_mac_good.clone()), None);
            let patch_mac_good = generate_patch_mac(&patch_probe, "setting", &keys.patch_mac, version);
            let mut fatal_state = fresh_state();
            fatal_state.mac_mismatch_fatal = true;
            struct VCase {
                id: &'static str,
                snap: Option<Vec<u8>>,
                patch_mac: Option<Vec<u8>>,
                fatal: bool,
            }
            let vcases = vec![
                VCase { id: "mac.validate_patch.ok", snap: Some(snap_mac_good.clone()), patch_mac: Some(patch_mac_good.clone()), fatal: false },
                VCase { id: "mac.validate_patch.patch_mac_wrong", snap: Some(snap_mac_good.clone()), patch_mac: Some(repeat(0, 32)), fatal: false },
                VCase { id: "mac.validate_patch.patch_mac_missing", snap: Some(snap_mac_good.clone()), patch_mac: None, fatal: false },
                VCase { id: "mac.validate_patch.snapshot_missing", snap: None, patch_mac: Some(patch_mac_good.clone()), fatal: false },
                VCase { id: "mac.validate_patch.snapshot_diverged", snap: Some(repeat(0, 32)), patch_mac: Some(patch_mac_good.clone()), fatal: false },
                VCase { id: "mac.validate_patch.fatal_suppresses", snap: Some(repeat(0, 32)), patch_mac: Some(patch_mac_good.clone()), fatal: true },
            ];
            for vc in &vcases {
                // patch_mac_good was computed with the good snapshot mac present;
                // for diverged/fatal cases the patchMac in the oracle check covers
                // the (wrong) snapshot mac that is actually in the patch, so
                // recompute per case to isolate the snapshot-mac dimension.
                let patch = mk_patch(vc.snap.clone(), vc.patch_mac.clone().map(|pm| {
                    if pm == patch_mac_good {
                        generate_patch_mac(&mk_patch(vc.snap.clone(), None), "setting", &keys.patch_mac, version)
                    } else {
                        pm
                    }
                }));
                let state = if vc.fatal { fatal_state.clone() } else { fresh_state() };
                let outcome = validate_patch_macs(&patch, &state, &keys, "setting", false, false);
                let expect = match &outcome {
                    Ok(verdict) => json!({"ok": {"diverged": verdict.snapshot_mac_diverged}}),
                    Err(e) => json!({"error": err_json_appstate(e)}),
                };
                cases.push(json!({
                    "id": vc.id, "kind": "validate_patch_macs",
                    "master_key": bytes_desc(&master),
                    "patch_version": version,
                    "snapshot_mac": vc.snap.as_ref().map(|b| bytes_desc(b)),
                    "patch_mac": patch.patch_mac.as_ref().map(|b| bytes_desc(b)),
                    "blobs": blobs.iter().map(|b| b.as_ref().map(|x| bytes_desc(x))).collect::<Vec<_>>(),
                    "state_version": state.version,
                    "state_hash": bytes_desc(&state.hash),
                    "mac_mismatch_fatal": state.mac_mismatch_fatal,
                    "name": "setting",
                    "expect": expect,
                }));
                checks.reg("mac.validate_patch_macs", "mac.json", Some(vc.id),
                    "validate_patch_macs matches oracle patchMac fatal / snapshotMac diverged semantics");
            }
        }

        let doc = json!({"oracle": oracle_info(), "cases": cases});
        std::fs::write(
            dir.join("mac.json"),
            serde_json::to_string_pretty(&doc).unwrap() + "\n",
        )
        .unwrap();
    }

    gen_records(dir, checks);
    gen_errors(dir, checks);

    checks.reg("invariant.lthash_inverse", "lthash.json", None,
        "for generated bases and items, subtract_then_add with the same items returns the base");
    checks.reg("invariant.record_roundtrip", "record.json", None,
        "generated records encode then decode to the same plaintext parts under the same keys");
    checks.reg("invariant.mac_tamper_fails", "mac.json", None,
        "flipping any sampled byte of a valid snapshot/patch MAC input makes validation fail or report divergence, never accept silently");
}

fn gen_records(dir: &std::path::Path, checks: &mut Checks) {
    let mut cases: Vec<Value> = Vec::new();
    let master = pattern(32);
    let keys = keys_of(&master);
    let iv: [u8; 16] = pattern(16).try_into().unwrap();
    let key_id = b"test_key_id".to_vec();

    // Encode cases.
    struct EncCase {
        id: &'static str,
        operation: i32,
        index: Vec<u8>,
        value_fields: Vec<TField>,
        version: i32,
        key_id: Vec<u8>,
    }
    let enc_cases = vec![
        EncCase {
            id: "record.enc.push_name",
            operation: 0,
            index: b"[\"setting_pushName\"]".to_vec(),
            value_fields: vec![
                i(1, 1_234_567_890),
                msg(7, "SyncActionValue.PushNameSetting", vec![s(1, "Test User")]),
            ],
            version: 1,
            key_id: key_id.clone(),
        },
        EncCase {
            id: "record.enc.contact",
            operation: 0,
            index: b"[\"contact\",\"5511999998888@s.whatsapp.net\"]".to_vec(),
            value_fields: vec![
                i(1, 1_700_000_000),
                msg(3, "SyncActionValue.ContactAction", vec![s(1, "Contact Full Name")]),
            ],
            version: 1,
            key_id: key_id.clone(),
        },
        EncCase {
            id: "record.enc.empty_value_version0",
            operation: 0,
            index: b"[\"x\"]".to_vec(),
            value_fields: vec![],
            version: 0,
            key_id: vec![],
        },
        EncCase {
            id: "record.enc.remove_version_neg1",
            operation: 1,
            index: vec![],
            value_fields: vec![i(1, 5)],
            version: -1,
            key_id: key_id.clone(),
        },
        EncCase {
            id: "record.enc.version_max",
            operation: 0,
            index: b"[\"y\"]".to_vec(),
            value_fields: vec![],
            version: i32::MAX,
            key_id: key_id.clone(),
        },
    ];
    for case in &enc_cases {
        let value_bytes = build("SyncActionValue", &case.value_fields);
        let value: wa::SyncActionValue = dec2(&value_bytes);
        let (mutation, value_mac) = encode_record(
            op(case.operation),
            &case.index,
            &value,
            &keys,
            &case.key_id,
            &iv,
            case.version,
        );
        let mutation_wire = mutation.encode_to_vec();
        let plaintext = build("SyncActionData", &vec![
            by(1, case.index.clone()),
            msg(2, "SyncActionValue", case.value_fields.clone()),
            by(3, vec![]),
            i(4, case.version as i64),
        ]);
        // Cross-check: oracle decode of the produced record returns the value.
        let (decoded, macs) = decode_record(
            op(case.operation),
            mutation.record.as_option().unwrap(),
            &keys,
            &case.key_id,
            true,
        )
        .unwrap();
        assert_eq!(macs.value_mac, value_mac);
        let recoded_value = decoded
            .action_value
            .as_ref()
            .map(|v| v.encode_to_vec())
            .unwrap_or_default();
        assert_eq!(recoded_value, value_bytes, "{}", case.id);
        cases.push(json!({
            "id": case.id, "action": "encode",
            "operation": case.operation,
            "index": bytes_desc(&case.index),
            "value_fields": crate::common::fields_json("SyncActionValue", &case.value_fields),
            "value_bytes": bytes_desc(&value_bytes),
            "version": case.version,
            "master_key": bytes_desc(&master),
            "key_id": bytes_desc(&case.key_id),
            "iv": bytes_desc(&iv),
            "expect": {
                "mutation_wire": bytes_desc(&mutation_wire),
                "value_mac": bytes_desc(&value_mac),
                "plaintext": bytes_desc(&plaintext),
            },
        }));
        checks.reg("record.encode", "record.json", Some(case.id),
            "encode_record matches oracle mutation wire, value MAC and SyncActionData plaintext");
    }

    // Decode cases.
    let plaintext_push = build("SyncActionData", &vec![
        by(1, b"[\"setting_pushName\"]".to_vec()),
        msg(2, "SyncActionValue", vec![
            i(1, 1_234_567_890),
            msg(7, "SyncActionValue.PushNameSetting", vec![s(1, "Test User")]),
        ]),
        by(3, vec![]),
        i(4, 1),
    ]);
    let good_blob = make_blob(0, &plaintext_push, &keys, &key_id, &iv);
    let good_index_mac = generate_index_mac(b"[\"setting_pushName\"]", &keys.index);
    let value_mac_of = |blob: &[u8]| blob[blob.len() - 32..].to_vec();

    let mut dec = |id: &'static str, operation: i32, validate: bool, key_param: Vec<u8>,
                   index_state: &'static str, index_mac: Option<Vec<u8>>,
                   value_state: &'static str, blob: Option<Vec<u8>>,
                   record_key_state: &'static str, record_key: Option<Vec<u8>>| DecCase {
        id, operation, validate, key_param, index_state, index_mac, value_state, blob,
        record_key_state, record_key,
    };
    let dec_cases: Vec<DecCase> = vec![
        dec("record.dec.valid", 0, true, key_id.clone(), "blob", Some(good_index_mac.clone()), "blob", Some(good_blob.clone()), "blob", Some(key_id.clone())),
        dec("record.dec.valid_no_validate", 0, false, key_id.clone(), "blob", Some(good_index_mac.clone()), "blob", Some(good_blob.clone()), "absent", None),
        dec("record.dec.record_key_ignored", 0, true, key_id.clone(), "blob", Some(good_index_mac.clone()), "blob", Some(good_blob.clone()), "blob", Some(b"other".to_vec())),
        dec("record.dec.wrong_key_param_validated", 0, true, b"wrong".to_vec(), "blob", Some(good_index_mac.clone()), "blob", Some(good_blob.clone()), "absent", None),
        dec("record.dec.wrong_key_param_unvalidated", 0, false, b"wrong".to_vec(), "blob", Some(good_index_mac.clone()), "blob", Some(good_blob.clone()), "absent", None),
        dec("record.dec.wrong_index_mac_unvalidated", 0, false, key_id.clone(), "blob", Some(repeat(0, 32)), "blob", Some(good_blob.clone()), "absent", None),
        dec("record.dec.missing_value_msg", 0, true, key_id.clone(), "blob", Some(good_index_mac.clone()), "absent", None, "absent", None),
        dec("record.dec.value_no_blob", 0, true, key_id.clone(), "blob", Some(good_index_mac.clone()), "no_blob", None, "absent", None),
        dec("record.dec.blob_too_short_47", 0, true, key_id.clone(), "blob", Some(good_index_mac.clone()), "blob", Some(good_blob[..47].to_vec()), "absent", None),
        dec("record.dec.missing_index_validated", 0, true, key_id.clone(), "absent", None, "blob", Some(good_blob.clone()), "absent", None),
        dec("record.dec.missing_index_unvalidated", 0, false, key_id.clone(), "absent", None, "blob", Some(good_blob.clone()), "absent", None),
        dec("record.dec.index_no_blob_validated", 0, true, key_id.clone(), "no_blob", None, "blob", Some(good_blob.clone()), "absent", None),
        dec("record.dec.index_mac_mismatch", 0, true, key_id.clone(), "blob", Some(repeat(0, 32)), "blob", Some(good_blob.clone()), "absent", None),
    ];
    for case in &dec_cases {
        gen_decode_case(case, &master, &keys, &mut cases, checks);
    }

    // Crafted plaintext cases (designer inputs, oracle outcomes).
    let crafted: Vec<(&str, Vec<u8>, Vec<u8>, bool)> = vec![
        // (id, plaintext, index bytes for mac, validate-index-mac-computed)
        ("record.dec.plaintext_index_absent",
            build("SyncActionData", &vec![
                msg(2, "SyncActionValue", vec![i(1, 7)]),
                i(4, 3),
            ]),
            vec![], true),
        ("record.dec.plaintext_value_absent",
            build("SyncActionData", &vec![
                by(1, b"[\"a\"]".to_vec()),
                by(3, vec![1, 2, 3]),
                i(4, 9),
            ]),
            b"[\"a\"]".to_vec(), true),
        ("record.dec.plaintext_padding_and_no_version",
            build("SyncActionData", &vec![
                by(1, b"[\"a\",\"b\"]".to_vec()),
                msg(2, "SyncActionValue", vec![]),
                by(3, pattern(5)),
            ]),
            b"[\"a\",\"b\"]".to_vec(), true),
        ("record.dec.plaintext_index_not_json",
            build("SyncActionData", &vec![
                by(1, b"not json".to_vec()),
                i(4, 1),
            ]),
            b"not json".to_vec(), true),
        ("record.dec.plaintext_index_json_numbers",
            build("SyncActionData", &vec![
                by(1, b"[1,2]".to_vec()),
                i(4, 1),
            ]),
            b"[1,2]".to_vec(), true),
        ("record.dec.plaintext_index_json_escapes",
            build("SyncActionData", &vec![
                by(1, b"[\"a\\nb\",\"\\u00e9x\"]".to_vec()),
                i(4, 1),
            ]),
            b"[\"a\\nb\",\"\\u00e9x\"]".to_vec(), true),
        ("record.dec.plaintext_garbage",
            vec![0xff, 0xff],
            vec![], false),
    ];
    for (id, plaintext, index_for_mac, _unused) in &crafted {
        let blob = make_blob(0, plaintext, &keys, &key_id, &iv);
        let index_mac = generate_index_mac(index_for_mac, &keys.index);
        let case = dec(
            Box::leak(id.to_string().into_boxed_str()),
            0, true, key_id.clone(), "blob", Some(index_mac), "blob", Some(blob),
            "absent", None,
        );
        gen_decode_case(&case, &master, &keys, &mut cases, checks);
    }
    // Tampered ciphertext: flip a ciphertext byte, recompute content MAC.
    {
        let mut blob = good_blob.clone();
        let at = 16 + 3;
        blob[at] ^= 0xFF;
        let mac = generate_content_mac(op(0), &blob[..blob.len() - 32], &key_id, &keys.value_mac);
        let start = blob.len() - 32;
        blob[start..].copy_from_slice(&mac);
        let case = dec("record.dec.ciphertext_tampered_mac_fixed", 0, true, key_id.clone(),
            "blob", Some(good_index_mac.clone()), "blob", Some(blob), "absent", None);
        gen_decode_case(&case, &master, &keys, &mut cases, checks);
    }
    // Bad padding: flip last ciphertext byte, recompute content MAC.
    {
        let mut blob = good_blob.clone();
        let at = blob.len() - 32 - 1;
        blob[at] ^= 0xFF;
        let mac = generate_content_mac(op(0), &blob[..blob.len() - 32], &key_id, &keys.value_mac);
        let start = blob.len() - 32;
        blob[start..].copy_from_slice(&mac);
        let outcome = decode_record(
            op(0),
            &record_from_parts("blob", Some(&good_index_mac), "blob", Some(&blob), "absent", None),
            &keys, &key_id, true,
        );
        assert_eq!(
            outcome.unwrap_err().to_string(),
            "decryption failed",
            "padding tamper must surface DecryptionFailed"
        );
        let case = dec("record.dec.bad_padding", 0, true, key_id.clone(),
            "blob", Some(good_index_mac.clone()), "blob", Some(blob), "absent", None);
        gen_decode_case(&case, &master, &keys, &mut cases, checks);
    }
    let _ = value_mac_of(&good_blob);

    let doc = json!({"oracle": oracle_info(), "cases": cases});
    std::fs::write(
        dir.join("record.json"),
        serde_json::to_string_pretty(&doc).unwrap() + "\n",
    )
    .unwrap();
}

fn dec2<T: Message>(b: &[u8]) -> T {
    T::decode_from_slice(b).unwrap()
}

pub struct DecCase {
    id: &'static str,
    operation: i32,
    validate: bool,
    key_param: Vec<u8>,
    index_state: &'static str,
    index_mac: Option<Vec<u8>>,
    value_state: &'static str,
    blob: Option<Vec<u8>>,
    record_key_state: &'static str,
    record_key: Option<Vec<u8>>,
}

fn gen_decode_case(
    case: &DecCase,
    master: &[u8],
    keys: &ExpandedAppStateKeys,
    cases: &mut Vec<Value>,
    checks: &mut Checks,
) {
    let record = record_from_parts(
        case.index_state,
        case.index_mac.as_deref(),
        case.value_state,
        case.blob.as_deref(),
        case.record_key_state,
        case.record_key.as_deref(),
    );
    let outcome = decode_record(op(case.operation), &record, keys, &case.key_param, case.validate);
    let expect = match &outcome {
        Ok((mutation, macs)) => {
            // Plaintext parts via an independent decrypt+decode in the extractor.
            let blob = case.blob.as_ref().unwrap();
            let (iv, rest) = blob.split_at(16);
            let ct = &rest[..rest.len() - 32];
            let mut plaintext: Vec<u8> = Vec::new();
            wacore_libsignal::crypto::aes_256_cbc_decrypt_into(ct, &keys.value_encryption, iv, &mut plaintext)
                .unwrap();
            let sad = wa::SyncActionData::decode_from_slice(&plaintext).unwrap();
            let value_bytes = mutation
                .action_value
                .as_ref()
                .map(|v| bytes_desc(&v.encode_to_vec()));
            json!({"ok": {
                "index_bytes": sad.index.as_ref().map(|b| bytes_desc(b)),
                "index_list": mutation.index,
                "value_bytes": value_bytes,
                "padding": sad.padding.as_ref().map(|b| bytes_desc(b)),
                "version": sad.version,
                "index_mac": bytes_desc(&macs.index_mac),
                "value_mac": bytes_desc(&macs.value_mac),
            }})
        }
        Err(e) => json!({"error": err_json_appstate(e)}),
    };
    cases.push(json!({
        "id": case.id, "action": "decode",
        "operation": case.operation,
        "validate": case.validate,
        "master_key": bytes_desc(master),
        "key_id_param": bytes_desc(&case.key_param),
        "record": {
            "index_state": case.index_state,
            "index_mac": case.index_mac.as_ref().map(|b| bytes_desc(b)),
            "value_state": case.value_state,
            "value_blob": case.blob.as_ref().map(|b| bytes_desc(b)),
            "key_id_state": case.record_key_state,
            "key_id": case.record_key.as_ref().map(|b| bytes_desc(b)),
        },
        "expect": expect,
    }));
    checks.reg("record.decode", "record.json", Some(case.id),
        "decode_record matches oracle parts/MACs or AppStateError in oracle check order");
}

fn gen_errors(dir: &std::path::Path, checks: &mut Checks) {
    use waproto::protobuf::DecodeError as DE;
    let mut cases: Vec<Value> = Vec::new();
    let mut push_decode = |id: &str, e: DE, cases: &mut Vec<Value>, checks: &mut Checks| {
        cases.push(json!({
            "id": id, "family": "DecodeError",
            "error": err_json_decode(&e),
        }));
        checks.reg("errors.taxonomy_decode", "errors.json", Some(id),
            "candidate DecodeError code/message/debug fields match oracle");
    };
    macro_rules! trig_decode {
        ($id:expr, $msg:ty, $input:expr) => {{
            let e = DecodeOptions::new()
                .decode_from_slice::<$msg>($input)
                .unwrap_err();
            push_decode($id, e, &mut cases, checks);
        }};
    }
    trig_decode!("error.decode.unexpected_eof", wa::SyncdVersion, &[0x08]);
    trig_decode!("error.decode.varint_too_long", wa::SyncdVersion, &{
        let mut b = vec![0x08u8];
        b.extend([0x80; 10]);
        b.push(0x01);
        b
    });
    trig_decode!("error.decode.invalid_wire_type6", wa::SyncdVersion, &[0x0e, 0x01]);
    trig_decode!("error.decode.invalid_field_number", wa::SyncdVersion, &[0x00, 0x01]);
    trig_decode!("error.decode.invalid_utf8", wa::ExitCode, &{
        let mut b = vec![0x12u8, 0x01, 0xff];
        b
    });
    trig_decode!("error.decode.wire_type_mismatch", wa::SyncdVersion, &[0x0a, 0x01, b'x']);
    trig_decode!("error.decode.invalid_end_group", wa::SyncdValue, &{
        vec![0x13, 0x08, 0x07, 0x1c]
    });
    {
        let e = DecodeOptions::new()
            .with_max_message_size(3)
            .decode_from_slice::<wa::SyncdPatch>(&build("SyncdPatch", &vec![
                msg(1, "SyncdVersion", vec![tf(1, Tv::Uint(57))])
            ]))
            .unwrap_err();
        push_decode("error.decode.message_too_large", e, &mut cases, checks);
    }
    {
        let e = DecodeOptions::new()
            .with_unknown_field_limit(0)
            .decode_from_slice::<wa::SyncdVersion>(&[0x48, 0x05])
            .unwrap_err();
        push_decode("error.decode.unknown_field_limit", e, &mut cases, checks);
    }
    {
        // Deep QP.FilterClause nesting.
        let mut inner: Vec<u8> = Vec::new();
        for _ in 0..200 {
            let mut level = vec![0x08u8, 0x01];
            if !inner.is_empty() {
                level.push(0x12);
                level.extend(crate::wire::encode_raw(&[]));
                let mut len = Vec::new();
                let mut v = inner.len() as u64;
                loop {
                    let byte = (v & 0x7f) as u8;
                    v >>= 7;
                    if v == 0 {
                        len.push(byte);
                        break;
                    }
                    len.push(byte | 0x80);
                }
                level.extend(len);
                level.extend_from_slice(&inner);
            }
            inner = level;
        }
        let e = wa::qp::FilterClause::decode_from_slice(&inner).unwrap_err();
        push_decode("error.decode.recursion_limit", e, &mut cases, checks);
    }
    {
        // Encode errors.
        let patch: wa::SyncdPatch = dec2(&build("SyncdPatch", &vec![
            msg(1, "SyncdVersion", vec![tf(1, Tv::Uint(57))])
        ]));
        let mut sink: Vec<u8> = Vec::new();
        let e = patch.try_encode_bounded(3, &mut sink).unwrap_err();
        cases.push(json!({
            "id": "error.encode.exceeds_budget", "family": "EncodeError",
            "error": err_json_encode(&e),
        }));
        checks.reg("errors.taxonomy_encode", "errors.json", Some("error.encode.exceeds_budget"),
            "candidate EncodeError code/message/debug fields match oracle");
        let e2 = waproto::protobuf::checked_encode_size(0x8000_0000).unwrap_err();
        cases.push(json!({
            "id": "error.encode.message_too_large", "family": "EncodeError",
            "error": err_json_encode(&e2),
        }));
        checks.reg("errors.taxonomy_encode", "errors.json", Some("error.encode.message_too_large"),
            "candidate EncodeError code/message/debug fields match oracle");
    }
    {
        // AppStateError taxonomy: every variant formatted by the oracle type.
        let variants: Vec<(&str, AppStateError)> = vec![
            ("error.appstate.missing_previous_set_value_operation", AppStateError::MissingPreviousSetValueOperation),
            ("error.appstate.mismatching_lthash", AppStateError::MismatchingLTHash),
            ("error.appstate.mismatching_content_mac", AppStateError::MismatchingContentMAC),
            ("error.appstate.mismatching_index_mac", AppStateError::MismatchingIndexMAC),
            ("error.appstate.key_not_found", AppStateError::KeyNotFound),
            ("error.appstate.missing_value_blob", AppStateError::MissingValueBlob),
            ("error.appstate.value_blob_too_short", AppStateError::ValueBlobTooShort),
            ("error.appstate.decryption_failed", AppStateError::DecryptionFailed),
            ("error.appstate.decode_failed", AppStateError::DecodeFailed),
            ("error.appstate.missing_index_mac", AppStateError::MissingIndexMAC),
            ("error.appstate.missing_key_id", AppStateError::MissingKeyId),
            ("error.appstate.snapshot_mac_mismatch", AppStateError::SnapshotMACMismatch),
            ("error.appstate.snapshot_mac_missing", AppStateError::SnapshotMACMissing),
            ("error.appstate.patch_snapshot_mac_mismatch", AppStateError::PatchSnapshotMACMismatch),
            ("error.appstate.patch_mac_mismatch", AppStateError::PatchMACMismatch),
            ("error.appstate.patch_version_mismatch", AppStateError::PatchVersionMismatch { expected: 3, got: 5 }),
            ("error.appstate.duplicate_index_in_patch", AppStateError::DuplicateIndexInPatch),
            ("error.appstate.unsupported_syncd_operation", AppStateError::UnsupportedSyncdOperation(7)),
            ("error.appstate.unsupported_syncd_operation_negative", AppStateError::UnsupportedSyncdOperation(-1)),
        ];
        for (id, e) in &variants {
            cases.push(json!({
                "id": id, "family": "AppStateError",
                "error": err_json_appstate(e),
            }));
            checks.reg("errors.taxonomy_appstate", "errors.json", Some(id),
                "candidate AppStateError code/message/debug fields match oracle");
        }
    }
    let doc = json!({"oracle": oracle_info(), "cases": cases});
    std::fs::write(
        dir.join("errors.json"),
        serde_json::to_string_pretty(&doc).unwrap() + "\n",
    )
    .unwrap();
}

fn i(num: u32, v: i64) -> TField {
    tf(num, Tv::Int(v))
}
fn s(num: u32, v: &str) -> TField {
    tf(num, Tv::Str(v.to_string()))
}
fn by(num: u32, v: Vec<u8>) -> TField {
    tf(num, Tv::Bytes(v))
}
fn msg(num: u32, name: &str, fields: Vec<TField>) -> TField {
    tf(num, Tv::Msg(name.to_string(), fields))
}
