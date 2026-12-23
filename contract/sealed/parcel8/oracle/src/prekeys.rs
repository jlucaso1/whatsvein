use serde_json::{json, Value};
use std::collections::HashMap;
use wacore::iq::prekeys::{
    DigestKeyBundleSpec, IdentityKeyEntry, IdentityKeyUserError, IdentityKeysSpec, KyberPreKeyNode,
    OneTimePreKeyNode, PqPreKeyAddSpec, PqPreKeySetSpec, PreKeyBundleUserNode, PreKeyCountSpec,
    PreKeyFetchReason, PreKeyFetchSpec, PreKeyParseError, PreKeyUploadSpec, RotateSignedPreKeySpec,
    SignedPreKeyNode,
};
use wacore::iq::spec::IqSpec;
use wacore::libsignal::protocol::PublicKey;
use wacore::prekeys::PreKeyFetchOutcome;
use wacore::protocol::ProtocolNode;
use wacore_binary::{Jid, Node};
use crate::common::{hex, jid, nd, node_json, Checks, C};
use crate::specs::query_json;

fn pk_code(e: &PreKeyParseError) -> &'static str {
    match e {
        PreKeyParseError::Structure(_) => "Structure",
        PreKeyParseError::UnexpectedTag { .. } => "UnexpectedTag",
        PreKeyParseError::MissingCount => "MissingCount",
        PreKeyParseError::MissingDigest => "MissingDigest",
        PreKeyParseError::MissingOrEmptyBytes(_) => "MissingOrEmptyBytes",
        PreKeyParseError::MissingBytes(_) => "MissingBytes",
        PreKeyParseError::InvalidIdLength(_) => "InvalidIdLength",
        PreKeyParseError::InvalidLength { .. } => "InvalidLength",
        PreKeyParseError::MissingJid => "MissingJid",
        PreKeyParseError::InvalidDeviceIdentity => "InvalidDeviceIdentity",
        _ => "Other",
    }
}
fn pkerr_json(e: &PreKeyParseError) -> Value {
    json!({"ok": false, "error": {"code": pk_code(e), "message": e.to_string(), "debug": format!("{:?}", e)}})
}
fn ok_key(k: String) -> Value { json!({"ok": true, "key": k}) }
fn onull<T: std::fmt::Display>(o: &Option<T>) -> String {
    match o { Some(v) => v.to_string(), None => "null".into() }
}
fn pk(b: u8) -> PublicKey { PublicKey::from_djb_public_key_bytes(&[b; 32]).unwrap() }
fn iq(children: Vec<Node>) -> Node { nd("iq", &[("type", "result")], C::Nodes(children)) }
fn bnode(tag: &'static str, bytes: Vec<u8>) -> Node { nd(tag, &[], C::Bytes(bytes)) }
fn id3(id: u32) -> Vec<u8> { id.to_be_bytes()[1..].to_vec() }

fn kyber_input(id: u32, public: &[u8], signature: &[u8]) -> Value {
    json!({"id": id, "public_hex": hex(public), "signature_hex": hex(signature)})
}
fn kyber_key(id: u32, public: &[u8], signature: &[u8]) -> String {
    format!("{}|{}|{}", id, hex(public), hex(signature))
}
fn kyber_node(tag: &'static str, id_bytes: Vec<u8>, public: Vec<u8>, signature: Vec<u8>) -> Node {
    nd(tag, &[], C::Nodes(vec![bnode("id", id_bytes), bnode("value", public), bnode("signature", signature)]))
}

fn signed_key(id: u32, public: &[u8], signature: &[u8]) -> String {
    format!("{}|{}|{}", id, hex(public), hex(signature))
}
fn signed_json(v: &SignedPreKeyNode) -> Value {
    json!({"id": v.id, "public_hex": hex(&v.public_bytes), "signature_hex": hex(&v.signature)})
}
fn onetime_json(v: &OneTimePreKeyNode) -> Value {
    json!({"id": v.id, "public_hex": hex(&v.public_bytes)})
}

fn fetch_user(jid_s: &str, children: Vec<Node>) -> Node {
    let mut b = wacore_binary::builder::NodeBuilder::new("user").attr("jid", jid_s.to_string());
    b = b.children(children);
    b.build()
}
fn skey_node(id_bytes: Vec<u8>, value: Vec<u8>, signature: Vec<u8>) -> Node {
    nd("skey", &[], C::Nodes(vec![bnode("id", id_bytes), bnode("value", value), bnode("signature", signature)]))
}
fn valid_skey() -> Node { skey_node(id3(7), vec![0x22; 32], vec![0x33; 64]) }
fn fetch_bundle_children(extra: Vec<Node>) -> Vec<Node> {
    let mut v = vec![
        bnode("registration", 111u32.to_be_bytes().to_vec()),
        bnode("type", vec![5]),
        bnode("identity", vec![0x11; 32]),
        valid_skey(),
    ];
    v.extend(extra);
    v
}
fn fetch_bundle_key(j: &Jid, b: &wacore::libsignal::protocol::PreKeyBundle) -> String {
    let one_time = match (b.pre_key_id().unwrap(), b.pre_key_public().unwrap()) {
        (Some(id), Some(pk)) => format!("{}:{}", u32::from(id), hex(pk.public_key_bytes().as_slice())),
        _ => "null".into(),
    };
    let kyber = match (
        b.kyber_pre_key_id(),
        b.kyber_pre_key_public(),
        b.kyber_pre_key_signature(),
    ) {
        (Some(id), Some(pubk), Some(sig)) => kyber_key(u32::from(id), pubk, sig.as_slice()),
        _ => "null".into(),
    };
    format!(
        "{}|{}|{}|{}|{}|{}|{}|{}",
        j,
        b.registration_id().unwrap(),
        hex(b.identity_key().unwrap().public_key().public_key_bytes().as_slice()),
        u32::from(b.signed_pre_key_id().unwrap()),
        hex(b.signed_pre_key_public().unwrap().public_key_bytes().as_slice()),
        hex(b.signed_pre_key_signature().unwrap()),
        one_time,
        kyber,
    )
}
fn fetch_outcome_key(o: &PreKeyFetchOutcome) -> String {
    let mut bundles: Vec<(String, String)> = o
        .bundles
        .iter()
        .map(|(j, b)| (j.to_string(), fetch_bundle_key(j, b)))
        .collect();
    bundles.sort_by(|a, b| a.0.cmp(&b.0));
    let bstr = bundles.iter().map(|(_, k)| k.clone()).collect::<Vec<_>>().join(";");
    let rstr = o
        .rejected
        .iter()
        .map(|r| format!("{}:{}", r.jid, r.code))
        .collect::<Vec<_>>()
        .join(";");
    format!("bundles:[{}]|rejected:[{}]", bstr, rstr)
}
fn identity_entry_key(e: &IdentityKeyEntry) -> String {
    match &e.identity {
        Ok(bytes) => format!("{}|Key:{}", e.jid, hex(bytes.as_slice())),
        Err(err) => match err {
            IdentityKeyUserError::Server { code, text } => {
                format!("{}|Server:{}:{}:{}", e.jid, code, text, err.is_refusal())
            }
            IdentityKeyUserError::Malformed => format!("{}|Malformed:{}", e.jid, err.is_refusal()),
            _ => format!("{}|Other", e.jid),
        },
    }
}

pub fn gen(dir: &std::path::Path, checks: &mut Checks) {
    let mut cases: Vec<Value> = Vec::new();

    // fetch reason wire table
    {
        let mut rows: Vec<Value> = Vec::new();
        for s in ["identity", "retry", "bogus", "", "IDENTITY", "retry "] {
            let r = PreKeyFetchReason::from(s);
            rows.push(json!({"input": s, "wire": r.as_str(), "debug": format!("{:?}", r)}));
        }
        cases.push(json!({"id": "prekeys.reason_wire_table", "op": "reason_wire", "table": rows}));
        checks.reg("prekeys.reason_wire", "prekeys.json", Some("prekeys.reason_wire_table"), "prekey fetch reason wire mapping matches oracle");
    }

    // count build
    {
        let iq = PreKeyCountSpec::new().build_iq();
        cases.push(json!({"id": "prekeys.count_build_plain", "op": "count_build", "query": query_json(&iq)}));
        checks.reg("prekeys.count_build", "prekeys.json", Some("prekeys.count_build_plain"), "prekey count InfoQuery matches oracle");
    }

    // count parse
    let count_cases: Vec<(String, Node)> = vec![
        ("value_42".into(), iq(vec![nd("count", &[("value", "42")], C::None)])),
        ("missing_value".into(), iq(vec![nd("count", &[], C::None)])),
        ("bogus_value".into(), iq(vec![nd("count", &[("value", "abc")], C::None)])),
        ("overflow_value".into(), iq(vec![nd("count", &[("value", "99999999999999999999999")], C::None)])),
        ("plus_value".into(), iq(vec![nd("count", &[("value", "+7")], C::None)])),
        ("empty_value".into(), iq(vec![nd("count", &[("value", "")], C::None)])),
        ("leading_zeros".into(), iq(vec![nd("count", &[("value", "007")], C::None)])),
        ("missing_count".into(), iq(vec![])),
        ("count_second_child".into(), iq(vec![nd("foo", &[], C::None), nd("count", &[("value", "9")], C::None)])),
        ("two_counts_first".into(), iq(vec![nd("count", &[("value", "3")], C::None), nd("count", &[("value", "5")], C::None)])),
    ];
    for (name, node) in count_cases {
        let expect = match PreKeyCountSpec::new().parse_response(&node.as_node_ref()) {
            Ok(r) => ok_key(r.count.to_string()),
            Err(e) => pkerr_json(&e),
        };
        let id = format!("prekeys.count_parse_{name}");
        cases.push(json!({"id": id, "op": "count_parse", "node": node_json(&node), "expect": expect}));
        checks.reg("prekeys.count_parse", "prekeys.json", Some(&format!("prekeys.count_parse_{name}")), "prekey count parse matches oracle");
    }

    // fetch build
    let pn_jid = jid("1234567890:0@s.whatsapp.net");
    let lid_jid = jid("100000000000001@lid");
    let account_entry = (lid_jid.clone(), [7u8; 32]);
    let fetch_builds: Vec<(String, PreKeyFetchSpec, Value)> = vec![
        ("plain".into(), PreKeyFetchSpec::new(vec![pn_jid.clone(), lid_jid.clone()]),
            json!({"jids": ["1234567890:0@s.whatsapp.net", "100000000000001@lid"], "reason_wire": null, "pq_support": false, "account_identities": []})),
        ("empty_jids".into(), PreKeyFetchSpec::new(vec![]),
            json!({"jids": [], "reason_wire": null, "pq_support": false, "account_identities": []})),
        ("reason_identity".into(), PreKeyFetchSpec::with_reason(vec![pn_jid.clone()], PreKeyFetchReason::Identity),
            json!({"jids": ["1234567890:0@s.whatsapp.net"], "reason_wire": "identity", "pq_support": false, "account_identities": []})),
        ("reason_other".into(), PreKeyFetchSpec::with_reason(vec![pn_jid.clone()], PreKeyFetchReason::Other("custom Reason".into())),
            json!({"jids": ["1234567890:0@s.whatsapp.net"], "reason_wire": "custom Reason", "pq_support": false, "account_identities": []})),
        ("pq_support".into(), PreKeyFetchSpec::new(vec![lid_jid.clone()]).with_pq_support(true),
            json!({"jids": ["100000000000001@lid"], "reason_wire": null, "pq_support": true, "account_identities": []})),
        ("pq_support_off".into(), PreKeyFetchSpec::new(vec![lid_jid.clone()]).with_pq_support(false),
            json!({"jids": ["100000000000001@lid"], "reason_wire": null, "pq_support": false, "account_identities": []})),
        ("with_account_identities".into(), {
            let mut m = HashMap::new();
            m.insert(account_entry.0.clone(), account_entry.1);
            PreKeyFetchSpec::new(vec![pn_jid.clone()]).with_account_identities(m)
        },
            json!({"jids": ["1234567890:0@s.whatsapp.net"], "reason_wire": null, "pq_support": false, "account_identities": [{"jid": "100000000000001@lid", "key_hex": hex(&account_entry.1)}]})),
    ];
    for (name, spec, input) in fetch_builds {
        let built = spec.build_iq();
        let id = format!("prekeys.fetch_build_{name}");
        cases.push(json!({"id": id, "op": "fetch_build", "input": input, "query": query_json(&built)}));
        checks.reg("prekeys.fetch_build", "prekeys.json", Some(&format!("prekeys.fetch_build_{name}")), "prekey fetch InfoQuery matches oracle");
    }

    // fetch parse
    let valid_pn = fetch_user("1234567890@s.whatsapp.net", fetch_bundle_children(vec![]));
    let kyber_valid = kyber_node("pqkey", id3(55), vec![8u8; 1568], vec![9u8; 64]);
    let no_accounts: Vec<Value> = vec![];
    let fetch_cases: Vec<(String, Vec<Value>, Node)> = vec![
        ("missing_list".into(), no_accounts.clone(), iq(vec![])),
        ("empty_list".into(), no_accounts.clone(), iq(vec![nd("list", &[], C::Nodes(vec![]))])),
        ("list_bytes_content".into(), no_accounts.clone(), iq(vec![nd("list", &[], C::Bytes(vec![1]))])),
        ("plain_primary".into(), no_accounts.clone(), iq(vec![nd("list", &[], C::Nodes(vec![valid_pn.clone()]))])),
        ("with_one_time".into(), no_accounts.clone(), iq(vec![nd("list", &[], C::Nodes(vec![fetch_user("1234567890@s.whatsapp.net", fetch_bundle_children(vec![
            nd("key", &[], C::Nodes(vec![bnode("id", id3(200)), bnode("value", vec![0x44; 32])])),
        ]))]))])),
        ("one_time_hex_id".into(), no_accounts.clone(), iq(vec![nd("list", &[], C::Nodes(vec![fetch_user("1234567890@s.whatsapp.net", fetch_bundle_children(vec![
            nd("key", &[], C::Nodes(vec![bnode("id", b"1a".to_vec()), bnode("value", vec![0x44; 32])])),
        ]))]))])),
        ("one_time_bad_hex_absent".into(), no_accounts.clone(), iq(vec![nd("list", &[], C::Nodes(vec![fetch_user("1234567890@s.whatsapp.net", fetch_bundle_children(vec![
            nd("key", &[], C::Nodes(vec![bnode("id", b"zz".to_vec()), bnode("value", vec![0x44; 32])])),
        ]))]))])),
        ("one_time_id_missing_absent".into(), no_accounts.clone(), iq(vec![nd("list", &[], C::Nodes(vec![fetch_user("1234567890@s.whatsapp.net", fetch_bundle_children(vec![
            nd("key", &[], C::Nodes(vec![bnode("value", vec![0x44; 32])])),
        ]))]))])),
        ("one_time_value_short_skips".into(), no_accounts.clone(), iq(vec![nd("list", &[], C::Nodes(vec![fetch_user("1234567890@s.whatsapp.net", fetch_bundle_children(vec![
            nd("key", &[], C::Nodes(vec![bnode("id", id3(200)), bnode("value", vec![0x44; 31])])),
        ]))]))])),
        ("skey_hex_id".into(), no_accounts.clone(), iq(vec![nd("list", &[], C::Nodes(vec![fetch_user("1234567890@s.whatsapp.net", vec![
            bnode("registration", 111u32.to_be_bytes().to_vec()),
            bnode("identity", vec![0x11; 32]),
            skey_node(b"2a".to_vec(), vec![0x22; 32], vec![0x33; 64]),
        ])]))])),
        ("skey_bad_id_skips".into(), no_accounts.clone(), iq(vec![nd("list", &[], C::Nodes(vec![fetch_user("1234567890@s.whatsapp.net", vec![
            bnode("registration", 111u32.to_be_bytes().to_vec()),
            bnode("identity", vec![0x11; 32]),
            skey_node(b"zz".to_vec(), vec![0x22; 32], vec![0x33; 64]),
        ])]))])),
        ("identity_short_skips".into(), no_accounts.clone(), iq(vec![nd("list", &[], C::Nodes(vec![fetch_user("1234567890@s.whatsapp.net", vec![
            bnode("registration", 111u32.to_be_bytes().to_vec()),
            bnode("identity", vec![0x11; 31]),
            valid_skey(),
        ])]))])),
        ("registration_short_skips".into(), no_accounts.clone(), iq(vec![nd("list", &[], C::Nodes(vec![fetch_user("1234567890@s.whatsapp.net", vec![
            bnode("registration", vec![1, 2, 3]),
            bnode("identity", vec![0x11; 32]),
            valid_skey(),
        ])]))])),
        ("registration_string_skips".into(), no_accounts.clone(), iq(vec![nd("list", &[], C::Nodes(vec![fetch_user("1234567890@s.whatsapp.net", vec![
            nd("registration", &[], C::Str("1234".into())),
            bnode("identity", vec![0x11; 32]),
            valid_skey(),
        ])]))])),
        ("skey_missing_skips".into(), no_accounts.clone(), iq(vec![nd("list", &[], C::Nodes(vec![fetch_user("1234567890@s.whatsapp.net", vec![
            bnode("registration", 111u32.to_be_bytes().to_vec()),
            bnode("identity", vec![0x11; 32]),
        ])]))])),
        ("skey_sig_short_skips".into(), no_accounts.clone(), iq(vec![nd("list", &[], C::Nodes(vec![fetch_user("1234567890@s.whatsapp.net", vec![
            bnode("registration", 111u32.to_be_bytes().to_vec()),
            bnode("identity", vec![0x11; 32]),
            skey_node(id3(7), vec![0x22; 32], vec![0x33; 63]),
        ])]))])),
        ("keys_wrapper_ok".into(), no_accounts.clone(), iq(vec![nd("list", &[], C::Nodes(vec![fetch_user("1234567890@s.whatsapp.net", vec![
            bnode("registration", 111u32.to_be_bytes().to_vec()),
            nd("keys", &[], C::Nodes(vec![bnode("identity", vec![0x11; 32]), valid_skey()])),
        ])]))])),
        ("registration_under_keys_skips".into(), no_accounts.clone(), iq(vec![nd("list", &[], C::Nodes(vec![fetch_user("1234567890@s.whatsapp.net", vec![
            nd("keys", &[], C::Nodes(vec![
                bnode("registration", 111u32.to_be_bytes().to_vec()),
                bnode("identity", vec![0x11; 32]),
                valid_skey(),
            ])),
        ])]))])),
        ("rejected_and_valid".into(), no_accounts.clone(), iq(vec![nd("list", &[], C::Nodes(vec![
            valid_pn.clone(),
            fetch_user("100000000000002@lid", vec![nd("error", &[("code", "406")], C::None)]),
        ]))])),
        ("rejected_code_overflow_dropped".into(), no_accounts.clone(), iq(vec![nd("list", &[], C::Nodes(vec![
            fetch_user("100000000000002@lid", vec![nd("error", &[("code", "65942")], C::None)]),
        ]))])),
        ("rejected_code_bad_dropped".into(), no_accounts.clone(), iq(vec![nd("list", &[], C::Nodes(vec![
            fetch_user("100000000000002@lid", vec![nd("error", &[("code", "abc")], C::None)]),
        ]))])),
        ("rejected_missing_code_dropped".into(), no_accounts.clone(), iq(vec![nd("list", &[], C::Nodes(vec![
            fetch_user("100000000000002@lid", vec![nd("error", &[], C::None)]),
        ]))])),
        ("rejected_beats_material".into(), no_accounts.clone(), iq(vec![nd("list", &[], C::Nodes(vec![
            fetch_user("100000000000002:2@lid", {
                let mut v = fetch_bundle_children(vec![]);
                v.push(nd("error", &[("code", "403")], C::None));
                v
            }),
        ]))])),
        ("rejected_lid_device_suffix".into(), no_accounts.clone(), iq(vec![nd("list", &[], C::Nodes(vec![
            fetch_user("100000000000001:3@lid", vec![nd("error", &[("code", "406")], C::None)]),
        ]))])),
        ("user_no_jid_skipped".into(), no_accounts.clone(), iq(vec![nd("list", &[], C::Nodes(vec![
            nd("user", &[], C::Nodes(fetch_bundle_children(vec![]))),
            valid_pn.clone(),
        ]))])),
        ("bad_jid_skipped".into(), no_accounts.clone(), iq(vec![nd("list", &[], C::Nodes(vec![
            fetch_user("notajid", fetch_bundle_children(vec![])),
        ]))])),
        ("non_user_skipped".into(), no_accounts.clone(), iq(vec![nd("list", &[], C::Nodes(vec![
            nd("foo", &[], C::Nodes(fetch_bundle_children(vec![]))),
            valid_pn.clone(),
        ]))])),
        ("duplicate_last_wins".into(), no_accounts.clone(), iq(vec![nd("list", &[], C::Nodes(vec![
            valid_pn.clone(),
            fetch_user("1234567890@s.whatsapp.net", {
                let mut v = fetch_bundle_children(vec![]);
                v[0] = bnode("registration", 222u32.to_be_bytes().to_vec());
                v
            }),
        ]))])),
        ("companion_bad_shape_skips".into(), no_accounts.clone(), iq(vec![nd("list", &[], C::Nodes(vec![
            fetch_user("100000000000001:3@lid", vec![
                bnode("registration", 111u32.to_be_bytes().to_vec()),
                bnode("identity", vec![0x11; 31]),
                valid_skey(),
            ]),
        ]))])),
        ("primary_bad_signature_kept".into(), no_accounts.clone(), iq(vec![nd("list", &[], C::Nodes(vec![fetch_user("1234567890@s.whatsapp.net", vec![
            bnode("registration", 111u32.to_be_bytes().to_vec()),
            bnode("identity", vec![0x11; 32]),
            skey_node(id3(7), vec![0x22; 32], vec![0xFF; 64]),
        ])]))])),
        ("primary_device_identity_kept".into(), no_accounts.clone(), iq(vec![nd("list", &[], C::Nodes(vec![fetch_user("1234567890@s.whatsapp.net", fetch_bundle_children(vec![
            bnode("device-identity", vec![9u8; 16]),
        ]))]))])),
        ("with_kyber_pqkey".into(), no_accounts.clone(), iq(vec![nd("list", &[], C::Nodes(vec![fetch_user("1234567890@s.whatsapp.net", fetch_bundle_children(vec![kyber_valid.clone()]))]))])),
        ("kyber_malformed_classic".into(), no_accounts.clone(), iq(vec![nd("list", &[], C::Nodes(vec![fetch_user("1234567890@s.whatsapp.net", fetch_bundle_children(vec![
            kyber_node("pqkey", id3(55), vec![8u8; 100], vec![9u8; 64]),
        ]))]))])),
        ("with_kyber_legacy_pq".into(), no_accounts.clone(), iq(vec![nd("list", &[], C::Nodes(vec![fetch_user("1234567890@s.whatsapp.net", fetch_bundle_children(vec![
            kyber_node("pq", id3(56), vec![8u8; 1568], vec![9u8; 64]),
        ]))]))])),
        ("keys_then_direct_kyber".into(), no_accounts.clone(), iq(vec![nd("list", &[], C::Nodes(vec![fetch_user("1234567890@s.whatsapp.net", vec![
            bnode("registration", 111u32.to_be_bytes().to_vec()),
            nd("keys", &[], C::Nodes(vec![bnode("identity", vec![0x11; 32]), valid_skey()])),
            kyber_valid.clone(),
        ])]))])),
        ("with_account_identities".into(), vec![json!({"jid": "1234567890@s.whatsapp.net", "key_hex": hex(&[7u8; 32])})], iq(vec![nd("list", &[], C::Nodes(vec![valid_pn.clone()]))])),
        ("two_bundles".into(), no_accounts.clone(), iq(vec![nd("list", &[], C::Nodes(vec![
            fetch_user("2222222222@s.whatsapp.net", fetch_bundle_children(vec![])),
            fetch_user("100000000000001@lid", {
                let mut v = fetch_bundle_children(vec![]);
                v[0] = bnode("registration", 222u32.to_be_bytes().to_vec());
                v[2] = bnode("identity", vec![0x19; 32]);
                v
            }),
        ]))])),
    ];
    for (name, accounts, node) in fetch_cases {
        let mut spec = PreKeyFetchSpec::new(vec![]);
        if !accounts.is_empty() {
            let mut m = HashMap::new();
            for a in &accounts {
                m.insert(jid(a["jid"].as_str().unwrap()), crate::common::unhex(a["key_hex"].as_str().unwrap()).try_into().unwrap());
            }
            spec = spec.with_account_identities(m);
        }
        let expect = match spec.parse_response(&node.as_node_ref()) {
            Ok(o) => ok_key(fetch_outcome_key(&o)),
            Err(e) => json!({"ok": false, "error": {"code": "MissingPreKeyList", "message": e.to_string(), "debug": format!("{:?}", e)}}),
        };
        let id = format!("prekeys.fetch_parse_{name}");
        cases.push(json!({"id": id, "op": "fetch_parse", "account_identities": accounts, "node": node_json(&node), "expect": expect}));
        checks.reg("prekeys.fetch_parse", "prekeys.json", Some(&format!("prekeys.fetch_parse_{name}")), "prekey fetch parse matches oracle");
    }

    // identity build
    for (name, jids_s) in [("plain", vec!["100000000000001@lid", "1234567890@s.whatsapp.net"]), ("empty", vec![])] {
        let spec = IdentityKeysSpec::new(jids_s.iter().map(|s| jid(s)).collect());
        let built = spec.build_iq();
        let id = format!("prekeys.identity_build_{name}");
        cases.push(json!({"id": id, "op": "identity_build", "input": {"jids": jids_s}, "query": query_json(&built)}));
        checks.reg("prekeys.identity_build", "prekeys.json", Some(&format!("prekeys.identity_build_{name}")), "identity keys InfoQuery matches oracle");
    }

    // identity parse
    let id_user = |jid_s: &str, children: Vec<Node>| {
        nd("user", &[("jid", jid_s)], C::Nodes(children))
    };
    let identity_cases: Vec<(String, Node)> = vec![
        ("ok_and_server_error".into(), iq(vec![nd("list", &[], C::Nodes(vec![
            id_user("100000000000001@lid", vec![bnode("identity", vec![7u8; 32])]),
            id_user("100000000000002@lid", vec![nd("error", &[("code", "404"), ("text", "item-not-found")], C::None)]),
        ]))])),
        ("malformed_short_identity".into(), iq(vec![nd("list", &[], C::Nodes(vec![
            id_user("100000000000001@lid", vec![bnode("identity", vec![7u8; 31])]),
        ]))])),
        ("malformed_missing_identity".into(), iq(vec![nd("list", &[], C::Nodes(vec![
            id_user("100000000000001@lid", vec![]),
        ]))])),
        ("malformed_string_identity".into(), iq(vec![nd("list", &[], C::Nodes(vec![
            id_user("100000000000001@lid", vec![nd("identity", &[], C::Str("abc".into()))]),
        ]))])),
        ("user_no_jid_skipped".into(), iq(vec![nd("list", &[], C::Nodes(vec![
            nd("user", &[], C::Nodes(vec![bnode("identity", vec![7u8; 32])])),
            id_user("100000000000001@lid", vec![bnode("identity", vec![9u8; 32])]),
        ]))])),
        ("missing_list_error".into(), iq(vec![])),
        ("error_beats_identity".into(), iq(vec![nd("list", &[], C::Nodes(vec![
            id_user("100000000000001@lid", vec![
                nd("error", &[("code", "500"), ("text", "boom")], C::None),
                bnode("identity", vec![7u8; 32]),
            ]),
        ]))])),
        ("code_bad_zero".into(), iq(vec![nd("list", &[], C::Nodes(vec![
            id_user("100000000000001@lid", vec![nd("error", &[("code", "abc"), ("text", "x")], C::None)]),
        ]))])),
        ("code_overflow_zero".into(), iq(vec![nd("list", &[], C::Nodes(vec![
            id_user("100000000000001@lid", vec![nd("error", &[("code", "70000"), ("text", "x")], C::None)]),
        ]))])),
        ("code_missing_text_missing".into(), iq(vec![nd("list", &[], C::Nodes(vec![
            id_user("100000000000001@lid", vec![nd("error", &[], C::None)]),
        ]))])),
        ("refusal_table".into(), iq(vec![nd("list", &[], C::Nodes(
            ["400", "403", "404", "406", "429", "500", "0"]
                .iter()
                .enumerate()
                .map(|(i, code)| {
                    id_user(
                        &format!("10000000000001{}@lid", i),
                        vec![nd("error", &[("code", code), ("text", "t")], C::None)],
                    )
                })
                .collect(),
        ))])),
    ];
    for (name, node) in identity_cases {
        let expect = match IdentityKeysSpec::new(vec![]).parse_response(&node.as_node_ref()) {
            Ok(entries) => {
                let parts: Vec<String> = entries.iter().map(identity_entry_key).collect();
                ok_key(format!("[{}]", parts.join(";")))
            }
            Err(e) => pkerr_json(&e),
        };
        let id = format!("prekeys.identity_parse_{name}");
        cases.push(json!({"id": id, "op": "identity_parse", "node": node_json(&node), "expect": expect}));
        checks.reg("prekeys.identity_parse", "prekeys.json", Some(&format!("prekeys.identity_parse_{name}")), "identity keys parse matches oracle");
    }

    // digest build
    {
        let built = DigestKeyBundleSpec::new().build_iq();
        cases.push(json!({"id": "prekeys.digest_build_plain", "op": "digest_build", "query": query_json(&built)}));
        checks.reg("prekeys.digest_build", "prekeys.json", Some("prekeys.digest_build_plain"), "digest InfoQuery matches oracle");
    }

    // digest parse
    let digest_node = |children: Vec<Node>| iq(vec![nd("digest", &[], C::Nodes(children))]);
    let digest_cases: Vec<(String, Node)> = vec![
        ("full_plain".into(), digest_node(vec![
            bnode("registration", 12345u32.to_be_bytes().to_vec()),
            bnode("type", vec![5]),
            bnode("identity", vec![0x01; 32]),
            nd("skey", &[], C::Nodes(vec![bnode("id", vec![0, 0, 1]), bnode("value", vec![0x02; 32]), bnode("signature", vec![0x03; 64])])),
            nd("list", &[], C::Nodes(vec![bnode("id", vec![0, 0, 10]), bnode("id", vec![0, 0, 11])])),
            bnode("hash", vec![0xAA; 20]),
        ])),
        ("pq_lists".into(), digest_node(vec![
            bnode("registration", 12345u32.to_be_bytes().to_vec()),
            bnode("identity", vec![0x01; 32]),
            nd("list", &[], C::Nodes(vec![bnode("id", vec![0, 0, 10])])),
            nd("pq_list", &[], C::Nodes(vec![bnode("id", vec![0, 0, 8]), bnode("id", vec![0, 0, 7])])),
            nd("pq_last_resort_key", &[], C::Nodes(vec![bnode("id", vec![0, 0, 201])])),
            bnode("hash", vec![0xBB; 32]),
        ])),
        ("missing_digest".into(), iq(vec![])),
        ("missing_registration".into(), digest_node(vec![bnode("identity", vec![1; 32]), bnode("hash", vec![5; 20])])),
        ("registration_2bytes".into(), digest_node(vec![
            bnode("registration", vec![1, 0]),
            bnode("identity", vec![1; 32]),
            bnode("hash", vec![5; 20]),
        ])),
        ("registration_6bytes".into(), digest_node(vec![
            bnode("registration", vec![0, 0, 0, 1, 9, 9]),
            bnode("identity", vec![1; 32]),
            bnode("hash", vec![5; 20]),
        ])),
        ("registration_string_zero".into(), digest_node(vec![
            nd("registration", &[], C::Str("12345".into())),
            bnode("identity", vec![1; 32]),
            bnode("hash", vec![5; 20]),
        ])),
        ("missing_identity".into(), digest_node(vec![
            bnode("registration", vec![0, 0, 0, 1]),
            bnode("hash", vec![5; 20]),
        ])),
        ("identity_empty_bytes".into(), digest_node(vec![
            bnode("registration", vec![0, 0, 0, 1]),
            bnode("identity", vec![]),
            bnode("hash", vec![5; 20]),
        ])),
        ("identity_string".into(), digest_node(vec![
            bnode("registration", vec![0, 0, 0, 1]),
            nd("identity", &[], C::Str("x".into())),
            bnode("hash", vec![5; 20]),
        ])),
        ("skey_absent".into(), digest_node(vec![
            bnode("registration", vec![0, 0, 0, 1]),
            bnode("identity", vec![1; 32]),
            bnode("hash", vec![5; 20]),
        ])),
        ("skey_nonbytes_children".into(), digest_node(vec![
            bnode("registration", vec![0, 0, 0, 1]),
            bnode("identity", vec![1; 32]),
            nd("skey", &[], C::Nodes(vec![
                nd("id", &[], C::Str("7".into())),
                nd("value", &[], C::Str("v".into())),
            ])),
            bnode("hash", vec![5; 20]),
        ])),
        ("list_any_tag_children".into(), digest_node(vec![
            bnode("registration", vec![0, 0, 0, 1]),
            bnode("identity", vec![1; 32]),
            nd("list", &[], C::Nodes(vec![
                bnode("id", vec![0, 0, 10]),
                bnode("foo", vec![0, 0, 11]),
                nd("key", &[], C::Str("nope".into())),
            ])),
            bnode("hash", vec![5; 20]),
        ])),
        ("pq_last_resort_no_id".into(), digest_node(vec![
            bnode("registration", vec![0, 0, 0, 1]),
            bnode("identity", vec![1; 32]),
            nd("pq_last_resort_key", &[], C::Nodes(vec![bnode("value", vec![7; 32])])),
            bnode("hash", vec![5; 20]),
        ])),
        ("pq_last_resort_nonbytes_id".into(), digest_node(vec![
            bnode("registration", vec![0, 0, 0, 1]),
            bnode("identity", vec![1; 32]),
            nd("pq_last_resort_key", &[], C::Nodes(vec![nd("id", &[], C::Str("201".into()))])),
            bnode("hash", vec![5; 20]),
        ])),
        ("hash_missing".into(), digest_node(vec![
            bnode("registration", vec![0, 0, 0, 1]),
            bnode("identity", vec![1; 32]),
        ])),
        ("hash_empty_bytes".into(), digest_node(vec![
            bnode("registration", vec![0, 0, 0, 1]),
            bnode("identity", vec![1; 32]),
            bnode("hash", vec![]),
        ])),
        ("identity_before_hash_order".into(), digest_node(vec![
            bnode("registration", vec![0, 0, 0, 1]),
            bnode("identity", vec![]),
        ])),
        ("registration_before_identity_order".into(), digest_node(vec![
            bnode("hash", vec![5; 20]),
        ])),
    ];
    for (name, node) in digest_cases {
        let expect = match DigestKeyBundleSpec::new().parse_response(&node.as_node_ref()) {
            Ok(r) => ok_key(format!(
                "{}|{}|{}|{}|{}|[{}]|[{}]|{}|{}|{}",
                r.reg_id,
                hex(&r.identity),
                r.skey_id,
                hex(&r.skey_pubkey),
                hex(&r.skey_signature),
                r.prekey_ids.iter().map(|v| v.to_string()).collect::<Vec<_>>().join(","),
                r.pq_prekey_ids.iter().map(|v| v.to_string()).collect::<Vec<_>>().join(","),
                onull(&r.pq_last_resort_id),
                hex(&r.hash),
                r.is_pq_hash(),
            )),
            Err(e) => pkerr_json(&e),
        };
        let id = format!("prekeys.digest_parse_{name}");
        cases.push(json!({"id": id, "op": "digest_parse", "node": node_json(&node), "expect": expect}));
        checks.reg("prekeys.digest_parse", "prekeys.json", Some(&format!("prekeys.digest_parse_{name}")), "digest parse matches oracle");
    }

    // upload build
    let upload_cases: Vec<(String, PreKeyUploadSpec)> = vec![
        ("plain".into(), PreKeyUploadSpec::new(12345, pk(1), 1, pk(2), vec![3u8; 64], vec![(100, pk(4)), (101, pk(5))])),
        ("empty_keys".into(), PreKeyUploadSpec::new(12345, pk(1), 1, pk(2), vec![3u8; 64], vec![])),
        ("id_truncation".into(), PreKeyUploadSpec::new(0x01020304, pk(1), 0x1ABCDEF, pk(2), vec![3u8; 64], vec![(0x01ABCDEF, pk(4))])),
    ];
    for (name, spec) in upload_cases {
        let built = spec.build_iq();
        let dummy_node = nd("iq", &[], C::None); assert!(spec.parse_response(&dummy_node.as_node_ref()).is_ok());
        let input = json!({
            "registration_id": spec.registration_id,
            "identity_hex": hex(spec.identity_key.public_key_bytes().as_slice()),
            "signed_id": spec.signed_pre_key_id,
            "signed_public_hex": hex(spec.signed_pre_key_public.public_key_bytes().as_slice()),
            "signed_signature_hex": hex(&spec.signed_pre_key_signature),
            "pre_keys": spec.pre_keys.iter().map(|(id, p)| json!({"id": id, "public_hex": hex(p.public_key_bytes().as_slice())})).collect::<Vec<_>>(),
        });
        let id = format!("prekeys.upload_build_{name}");
        cases.push(json!({"id": id, "op": "upload_build", "input": input, "query": query_json(&built)}));
        checks.reg("prekeys.upload_build", "prekeys.json", Some(&format!("prekeys.upload_build_{name}")), "prekey upload InfoQuery matches oracle");
    }

    // rotate build
    let rotate_cases: Vec<(String, u32, PublicKey, Vec<u8>)> = vec![
        ("plain".into(), 0x00ABCDEF, pk(0x42), vec![0x11u8; 64]),
        ("truncation".into(), 0x12345678, pk(9), vec![]),
    ];
    for (name, idv, public, signature) in rotate_cases {
        let spec = RotateSignedPreKeySpec::new(idv, public.clone(), signature.clone());
        let built = spec.build_iq();
        let dummy_node = nd("iq", &[], C::None); assert!(spec.parse_response(&dummy_node.as_node_ref()).is_ok());
        let input = json!({
            "id": idv,
            "public_hex": hex(public.public_key_bytes().as_slice()),
            "signature_hex": hex(&signature),
        });
        let cid = format!("prekeys.rotate_build_{name}");
        cases.push(json!({"id": cid, "op": "rotate_build", "input": input, "query": query_json(&built)}));
        checks.reg("prekeys.rotate_build", "prekeys.json", Some(&format!("prekeys.rotate_build_{name}")), "rotate signed prekey InfoQuery matches oracle");
    }

    // kyber build
    let kyber_builds: Vec<(String, KyberPreKeyNode, &'static str)> = vec![
        ("pqkey".into(), KyberPreKeyNode { id: 0x010203, public: vec![7u8; 1568], signature: [9u8; 64] }, "pqkey"),
        ("truncation_small_fields".into(), KyberPreKeyNode { id: 0x01ABCDEF, public: vec![1u8; 10], signature: [2u8; 64] }, "key"),
    ];
    for (name, key, tag) in kyber_builds {
        let built = key.to_node(tag);
        let input = kyber_input(key.id, &key.public, &key.signature);
        let id = format!("prekeys.kyber_build_{name}");
        cases.push(json!({"id": id, "op": "kyber_build", "input": input, "tag": tag, "expect": node_json(&built)}));
        checks.reg("prekeys.kyber_build", "prekeys.json", Some(&format!("prekeys.kyber_build_{name}")), "kyber prekey node build matches oracle");
    }

    // kyber parse
    let kyber_valid_node = kyber_node("pqkey", id3(0x010203), vec![7u8; 1568], vec![9u8; 64]);
    let kyber_parse_cases: Vec<(String, Node)> = vec![
        ("valid".into(), kyber_valid_node.clone()),
        ("id_at_limit".into(), kyber_node("pqkey", vec![0xFF, 0xFF, 0xFF], vec![7u8; 1568], vec![9u8; 64])),
        ("id_below_limit".into(), kyber_node("pqkey", vec![0xFF, 0xFF, 0xFE], vec![7u8; 1568], vec![9u8; 64])),
        ("id_short".into(), kyber_node("pqkey", vec![1, 2], vec![7u8; 1568], vec![9u8; 64])),
        ("id_long".into(), kyber_node("pqkey", vec![0, 0, 0, 1], vec![7u8; 1568], vec![9u8; 64])),
        ("public_short".into(), kyber_node("pqkey", id3(1), vec![7u8; 1567], vec![9u8; 64])),
        ("signature_short".into(), kyber_node("pqkey", id3(1), vec![7u8; 1568], vec![9u8; 63])),
        ("missing_value".into(), nd("pqkey", &[], C::Nodes(vec![bnode("id", id3(1)), bnode("signature", vec![9u8; 64])]))),
        ("id_string_content".into(), nd("pqkey", &[], C::Nodes(vec![
            nd("id", &[], C::Str("abc".into())),
            bnode("value", vec![7u8; 1568]),
            bnode("signature", vec![9u8; 64]),
        ]))),
    ];
    for (name, node) in kyber_parse_cases {
        let parsed = KyberPreKeyNode::parse(&node.as_node_ref());
        let expect = ok_key(match &parsed {
            Some(k) => kyber_key(k.id, &k.public, &k.signature),
            None => "null".into(),
        });
        let id = format!("prekeys.kyber_parse_{name}");
        cases.push(json!({"id": id, "op": "kyber_parse", "node": node_json(&node), "expect": expect}));
        checks.reg("prekeys.kyber_parse", "prekeys.json", Some(&format!("prekeys.kyber_parse_{name}")), "kyber prekey parse matches oracle");
    }

    // kyber from bundle node
    let kyber_bundle_cases: Vec<(String, Node)> = vec![
        ("pqkey_wins".into(), nd("user", &[], C::Nodes(vec![
            kyber_node("pq", id3(5), vec![7u8; 1568], vec![9u8; 64]),
            kyber_node("pqkey", id3(6), vec![7u8; 1568], vec![9u8; 64]),
        ]))),
        ("pq_only".into(), nd("user", &[], C::Nodes(vec![
            kyber_node("pq", id3(5), vec![7u8; 1568], vec![9u8; 64]),
        ]))),
        ("pqkey_malformed_hides_pq".into(), nd("user", &[], C::Nodes(vec![
            kyber_node("pq", id3(5), vec![7u8; 1568], vec![9u8; 64]),
            kyber_node("pqkey", id3(6), vec![1u8; 10], vec![9u8; 64]),
        ]))),
        ("neither".into(), nd("user", &[], C::Nodes(vec![]))),
        ("first_pqkey_wins".into(), nd("user", &[], C::Nodes(vec![
            kyber_node("pqkey", id3(6), vec![7u8; 1568], vec![9u8; 64]),
            kyber_node("pqkey", id3(7), vec![7u8; 1568], vec![9u8; 64]),
        ]))),
    ];
    for (name, node) in kyber_bundle_cases {
        let parsed = KyberPreKeyNode::from_bundle_node(&node.as_node_ref());
        let expect = ok_key(match &parsed {
            Some(k) => kyber_key(k.id, &k.public, &k.signature),
            None => "null".into(),
        });
        let id = format!("prekeys.kyber_bundle_{name}");
        cases.push(json!({"id": id, "op": "kyber_bundle", "node": node_json(&node), "expect": expect}));
        checks.reg("prekeys.kyber_bundle", "prekeys.json", Some(&format!("prekeys.kyber_bundle_{name}")), "kyber bundle node lookup matches oracle");
    }

    // pq set and add builds
    let kentry = |id: u32| KyberPreKeyNode { id, public: vec![7u8; 1568], signature: [9u8; 64] };
    let pqset_cases: Vec<(String, PqPreKeySetSpec)> = vec![
        ("two_keys".into(), PqPreKeySetSpec { last_resort: kentry(201), keys: vec![kentry(1), kentry(2)] }),
        ("empty_keys".into(), PqPreKeySetSpec { last_resort: kentry(201), keys: vec![] }),
    ];
    for (name, spec) in pqset_cases {
        let built = spec.build_iq();
        let dummy_node = nd("iq", &[], C::None); assert!(spec.parse_response(&dummy_node.as_node_ref()).is_ok());
        let input = json!({
            "last_resort": kyber_input(spec.last_resort.id, &spec.last_resort.public, &spec.last_resort.signature),
            "keys": spec.keys.iter().map(|k| kyber_input(k.id, &k.public, &k.signature)).collect::<Vec<_>>(),
        });
        let id = format!("prekeys.pq_set_build_{name}");
        cases.push(json!({"id": id, "op": "pq_set_build", "input": input, "query": query_json(&built)}));
        checks.reg("prekeys.pq_set_build", "prekeys.json", Some(&format!("prekeys.pq_set_build_{name}")), "PQ prekey set InfoQuery matches oracle");
    }
    let pqadd_cases: Vec<(String, PqPreKeyAddSpec)> = vec![
        ("one_key".into(), PqPreKeyAddSpec { keys: vec![kentry(3)] }),
        ("empty_keys".into(), PqPreKeyAddSpec { keys: vec![] }),
    ];
    for (name, spec) in pqadd_cases {
        let built = spec.build_iq();
        let dummy_node = nd("iq", &[], C::None); assert!(spec.parse_response(&dummy_node.as_node_ref()).is_ok());
        let input = json!({
            "keys": spec.keys.iter().map(|k| kyber_input(k.id, &k.public, &k.signature)).collect::<Vec<_>>(),
        });
        let id = format!("prekeys.pq_add_build_{name}");
        cases.push(json!({"id": id, "op": "pq_add_build", "input": input, "query": query_json(&built)}));
        checks.reg("prekeys.pq_add_build", "prekeys.json", Some(&format!("prekeys.pq_add_build_{name}")), "PQ prekey add InfoQuery matches oracle");
    }

    // signed node build and parse
    let signed_builds: Vec<(String, SignedPreKeyNode)> = vec![
        ("plain".into(), SignedPreKeyNode::new(0x00345678, vec![1u8; 32], vec![2u8; 64])),
        ("id_truncation".into(), SignedPreKeyNode::new(0xFF345678, vec![1u8; 32], vec![2u8; 64])),
    ];
    for (name, value) in signed_builds {
        let built = value.clone().into_node();
        let id = format!("prekeys.signed_build_{name}");
        cases.push(json!({"id": id, "op": "signed_build", "input": signed_json(&value), "expect": node_json(&built)}));
        checks.reg("prekeys.signed_build", "prekeys.json", Some(&format!("prekeys.signed_build_{name}")), "signed prekey node build matches oracle");
    }
    let signed_all: Vec<(String, Node)> = vec![
        ("valid".into(), skey_node(vec![0x34, 0x56, 0x78], vec![1u8; 32], vec![2u8; 64])),
        ("wrong_tag".into(), nd("key", &[], C::Nodes(vec![bnode("id", vec![1, 2, 3]), bnode("value", vec![1u8; 32]), bnode("signature", vec![2u8; 64])]))),
        ("missing_id".into(), nd("skey", &[], C::Nodes(vec![bnode("value", vec![1u8; 32]), bnode("signature", vec![2u8; 64])]))),
        ("id_string_content".into(), nd("skey", &[], C::Nodes(vec![nd("id", &[], C::Str("abc".into())), bnode("value", vec![1u8; 32]), bnode("signature", vec![2u8; 64])]))),
        ("id_len2".into(), nd("skey", &[], C::Nodes(vec![bnode("id", vec![1, 2]), bnode("value", vec![1u8; 32]), bnode("signature", vec![2u8; 64])]))),
        ("missing_value".into(), nd("skey", &[], C::Nodes(vec![bnode("id", vec![1, 2, 3]), bnode("signature", vec![2u8; 64])]))),
        ("value_len31".into(), skey_node(vec![1, 2, 3], vec![1u8; 31], vec![2u8; 64])),
        ("signature_len63".into(), skey_node(vec![1, 2, 3], vec![1u8; 32], vec![2u8; 63])),
        ("missing_signature".into(), nd("skey", &[], C::Nodes(vec![bnode("id", vec![1, 2, 3]), bnode("value", vec![1u8; 32])]))),
        ("id_before_value_order".into(), nd("skey", &[], C::Nodes(vec![bnode("id", vec![1, 2]), bnode("signature", vec![2u8; 64])]))),
    ];
    for (name, node) in signed_all {
        let expect = match SignedPreKeyNode::try_from_node_ref(&node.as_node_ref()) {
            Ok(v) => ok_key(signed_key(v.id, &v.public_bytes, &v.signature)),
            Err(e) => pkerr_json(&e),
        };
        let id = format!("prekeys.signed_parse_{name}");
        cases.push(json!({"id": id, "op": "signed_parse", "node": node_json(&node), "expect": expect}));
        checks.reg("prekeys.signed_parse", "prekeys.json", Some(&format!("prekeys.signed_parse_{name}")), "signed prekey node parse matches oracle");
    }

    // one-time node build and parse
    let onetime_builds: Vec<(String, OneTimePreKeyNode)> = vec![
        ("plain".into(), OneTimePreKeyNode::new(0xABCDEF, vec![3u8; 32])),
    ];
    for (name, value) in onetime_builds {
        let built = value.clone().into_node();
        let id = format!("prekeys.onetime_build_{name}");
        cases.push(json!({"id": id, "op": "onetime_build", "input": onetime_json(&value), "expect": node_json(&built)}));
        checks.reg("prekeys.onetime_build", "prekeys.json", Some(&format!("prekeys.onetime_build_{name}")), "one-time prekey node build matches oracle");
    }
    let onetime_parse_cases: Vec<(String, Node)> = vec![
        ("valid".into(), nd("key", &[], C::Nodes(vec![bnode("id", vec![0xAB, 0xCD, 0xEF]), bnode("value", vec![3u8; 32])]))),
        ("wrong_tag".into(), skey_node(vec![1, 2, 3], vec![3u8; 32], vec![2u8; 64])),
        ("missing_id".into(), nd("key", &[], C::Nodes(vec![bnode("value", vec![3u8; 32])]))),
        ("id_len4".into(), nd("key", &[], C::Nodes(vec![bnode("id", vec![0, 0, 0, 1]), bnode("value", vec![3u8; 32])]))),
        ("value_len33".into(), nd("key", &[], C::Nodes(vec![bnode("id", vec![1, 2, 3]), bnode("value", vec![3u8; 33])]))),
        ("value_string_content".into(), nd("key", &[], C::Nodes(vec![bnode("id", vec![1, 2, 3]), nd("value", &[], C::Str("x".into()))]))),
    ];
    for (name, node) in onetime_parse_cases {
        let expect = match OneTimePreKeyNode::try_from_node_ref(&node.as_node_ref()) {
            Ok(v) => ok_key(format!("{}|{}", v.id, hex(&v.public_bytes))),
            Err(e) => pkerr_json(&e),
        };
        let id = format!("prekeys.onetime_parse_{name}");
        cases.push(json!({"id": id, "op": "onetime_parse", "node": node_json(&node), "expect": expect}));
        checks.reg("prekeys.onetime_parse", "prekeys.json", Some(&format!("prekeys.onetime_parse_{name}")), "one-time prekey node parse matches oracle");
    }

    // bundle user build
    let bundle_input = |u: &PreKeyBundleUserNode| {
        json!({
            "jid": u.jid.to_string(),
            "registration_id": u.registration_id,
            "identity_hex": hex(&u.identity_key),
            "signed": signed_json(&u.signed_pre_key),
            "one_time": u.one_time_pre_key.as_ref().map(onetime_json),
            "kyber": u.kyber_pre_key.as_ref().map(|k| kyber_input(k.id, &k.public, &k.signature.to_vec())),
            "device_identity_hex": u.device_identity.as_ref().map(|b| hex(b)),
        })
    };
    let bundle_builds: Vec<(String, PreKeyBundleUserNode)> = vec![
        ("full_optional".into(), PreKeyBundleUserNode {
            jid: jid("1234567890:33@s.whatsapp.net"),
            registration_id: 12345,
            identity_key: vec![1u8; 32],
            signed_pre_key: SignedPreKeyNode::new(100, vec![2u8; 32], vec![3u8; 64]),
            one_time_pre_key: Some(OneTimePreKeyNode::new(200, vec![4u8; 32])),
            kyber_pre_key: None,
            device_identity: Some(vec![5u8; 128]),
        }),
        ("minimal".into(), PreKeyBundleUserNode {
            jid: jid("1234567890:0@s.whatsapp.net"),
            registration_id: 54321,
            identity_key: vec![9u8; 32],
            signed_pre_key: SignedPreKeyNode::new(500, vec![8u8; 32], vec![7u8; 64]),
            one_time_pre_key: None,
            kyber_pre_key: None,
            device_identity: None,
        }),
        ("with_kyber".into(), PreKeyBundleUserNode {
            jid: jid("100000000000001@lid"),
            registration_id: 777,
            identity_key: vec![3u8; 32],
            signed_pre_key: SignedPreKeyNode::new(9, vec![4u8; 32], vec![5u8; 64]),
            one_time_pre_key: None,
            kyber_pre_key: Some(KyberPreKeyNode { id: 201, public: vec![7u8; 1568], signature: [9u8; 64] }),
            device_identity: None,
        }),
    ];
    for (name, user) in bundle_builds {
        let built = user.clone().into_node();
        let id = format!("prekeys.bundle_build_{name}");
        cases.push(json!({"id": id, "op": "bundle_build", "input": bundle_input(&user), "expect": node_json(&built)}));
        checks.reg("prekeys.bundle_build", "prekeys.json", Some(&format!("prekeys.bundle_build_{name}")), "prekey bundle user node build matches oracle");
    }

    // bundle user parse
    let bundle_user_key = |u: &PreKeyBundleUserNode| {
        format!(
            "{}|{}|{}|{}|{}|{}|{}",
            u.jid,
            u.registration_id,
            hex(&u.identity_key),
            signed_key(u.signed_pre_key.id, &u.signed_pre_key.public_bytes, &u.signed_pre_key.signature),
            match &u.one_time_pre_key {
                Some(v) => format!("{}:{}", v.id, hex(&v.public_bytes)),
                None => "null".into(),
            },
            match &u.kyber_pre_key {
                Some(k) => kyber_key(k.id, &k.public, &k.signature),
                None => "null".into(),
            },
            match &u.device_identity {
                Some(b) => hex(b),
                None => "null".into(),
            },
        )
    };
    let bundle_parse_cases: Vec<(String, Node)> = vec![
        ("valid_full".into(), fetch_user("1234567890:33@s.whatsapp.net", vec![
            bnode("registration", 12345u32.to_be_bytes().to_vec()),
            bnode("type", vec![5]),
            bnode("identity", vec![1u8; 32]),
            SignedPreKeyNode::new(100, vec![2u8; 32], vec![3u8; 64]).into_node(),
            OneTimePreKeyNode::new(200, vec![4u8; 32]).into_node(),
            bnode("device-identity", vec![5u8; 128]),
        ])),
        ("valid_minimal".into(), fetch_user("1234567890:0@s.whatsapp.net", vec![
            bnode("registration", 54321u32.to_be_bytes().to_vec()),
            bnode("type", vec![5]),
            bnode("identity", vec![9u8; 32]),
            SignedPreKeyNode::new(500, vec![8u8; 32], vec![7u8; 64]).into_node(),
        ])),
        ("wrong_tag".into(), nd("entry", &[("jid", "1234567890@s.whatsapp.net")], C::None)),
        ("missing_jid".into(), nd("user", &[], C::Nodes(vec![bnode("registration", vec![0, 0, 0, 1])]))),
        ("bad_jid".into(), nd("user", &[("jid", "notajid")], C::None)),
        ("reg_len3".into(), fetch_user("1234567890@s.whatsapp.net", vec![
            bnode("registration", vec![1, 2, 3]),
            bnode("identity", vec![1u8; 32]),
            SignedPreKeyNode::new(1, vec![2u8; 32], vec![3u8; 64]).into_node(),
        ])),
        ("reg_string_content".into(), fetch_user("1234567890@s.whatsapp.net", vec![
            nd("registration", &[], C::Str("1234".into())),
            bnode("identity", vec![1u8; 32]),
            SignedPreKeyNode::new(1, vec![2u8; 32], vec![3u8; 64]).into_node(),
        ])),
        ("identity_len31".into(), fetch_user("1234567890@s.whatsapp.net", vec![
            bnode("registration", vec![0, 0, 0, 1]),
            bnode("identity", vec![1u8; 31]),
            SignedPreKeyNode::new(1, vec![2u8; 32], vec![3u8; 64]).into_node(),
        ])),
        ("identity_missing".into(), fetch_user("1234567890@s.whatsapp.net", vec![
            bnode("registration", vec![0, 0, 0, 1]),
        ])),
        ("skey_missing".into(), fetch_user("1234567890@s.whatsapp.net", vec![
            bnode("registration", vec![0, 0, 0, 1]),
            bnode("identity", vec![1u8; 32]),
        ])),
        ("skey_bad_value_len".into(), fetch_user("1234567890@s.whatsapp.net", vec![
            bnode("registration", vec![0, 0, 0, 1]),
            bnode("identity", vec![1u8; 32]),
            skey_node(vec![0, 0, 1], vec![2u8; 31], vec![3u8; 64]),
        ])),
        ("key_bad_len_propagates".into(), fetch_user("1234567890@s.whatsapp.net", vec![
            bnode("registration", vec![0, 0, 0, 1]),
            bnode("identity", vec![1u8; 32]),
            SignedPreKeyNode::new(1, vec![2u8; 32], vec![3u8; 64]).into_node(),
            nd("key", &[], C::Nodes(vec![bnode("id", vec![1, 2, 3]), bnode("value", vec![4u8; 31])])),
        ])),
        ("device_identity_string".into(), fetch_user("1234567890@s.whatsapp.net", vec![
            bnode("registration", vec![0, 0, 0, 1]),
            bnode("identity", vec![1u8; 32]),
            SignedPreKeyNode::new(1, vec![2u8; 32], vec![3u8; 64]).into_node(),
            nd("device-identity", &[], C::Str("blob".into())),
        ])),
        ("device_identity_empty_ok".into(), fetch_user("1234567890@s.whatsapp.net", vec![
            bnode("registration", vec![0, 0, 0, 1]),
            bnode("identity", vec![1u8; 32]),
            SignedPreKeyNode::new(1, vec![2u8; 32], vec![3u8; 64]).into_node(),
            bnode("device-identity", vec![]),
        ])),
        ("kyber_malformed_ignored".into(), fetch_user("1234567890@s.whatsapp.net", vec![
            bnode("registration", vec![0, 0, 0, 1]),
            bnode("identity", vec![1u8; 32]),
            SignedPreKeyNode::new(1, vec![2u8; 32], vec![3u8; 64]).into_node(),
            kyber_node("pqkey", id3(9), vec![7u8; 10], vec![9u8; 64]),
        ])),
    ];
    for (name, node) in bundle_parse_cases {
        let expect = match PreKeyBundleUserNode::try_from_node_ref(&node.as_node_ref()) {
            Ok(v) => ok_key(bundle_user_key(&v)),
            Err(e) => pkerr_json(&e),
        };
        let id = format!("prekeys.bundle_parse_{name}");
        cases.push(json!({"id": id, "op": "bundle_parse", "node": node_json(&node), "expect": expect}));
        checks.reg("prekeys.bundle_parse", "prekeys.json", Some(&format!("prekeys.bundle_parse_{name}")), "prekey bundle user node parse matches oracle");
    }

    crate::common::write_fixture(dir, "prekeys.json", &json!({"cases": cases}));
}
