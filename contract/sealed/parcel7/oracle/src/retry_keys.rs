use crate::common::{Checks, hex, node_json, pattern};
use serde_json::json;
use wacore::libsignal::protocol::PublicKey;
use wacore::protocol::retry::build_retry_keys_node_with_device_identity;

fn pubkey(bytes: &[u8]) -> PublicKey {
    PublicKey::from_djb_public_key_bytes(bytes).unwrap()
}

pub fn gen(out: &std::path::Path, checks: &mut Checks) {
    struct Case {
        id: &'static str,
        identity: Vec<u8>,
        prekey_id: u32,
        prekey_pub: Vec<u8>,
        signed_id: u32,
        signed_pub: Vec<u8>,
        signature: Vec<u8>,
        device_identity: Option<Vec<u8>>,
    }
    let cases: Vec<Case> = vec![
        Case {
            id: "retry_keys.full",
            identity: pattern(32),
            prekey_id: 0xABCDEF,
            prekey_pub: pattern(32),
            signed_id: 0x010203,
            signed_pub: pattern(32),
            signature: pattern(64),
            device_identity: Some(vec![0xD0; 128]),
        },
        Case {
            id: "retry_keys.no_device_identity",
            identity: pattern(32),
            prekey_id: 1,
            prekey_pub: pattern(32),
            signed_id: 2,
            signed_pub: pattern(32),
            signature: pattern(64),
            device_identity: None,
        },
        Case {
            id: "retry_keys.id_truncates_to_3_bytes",
            identity: pattern(32),
            prekey_id: 0xFF112233,
            prekey_pub: pattern(32),
            signed_id: 0x00000000,
            signed_pub: pattern(32),
            signature: vec![],
            device_identity: Some(vec![]),
        },
    ];
    let mut fixtures = Vec::new();
    for c in &cases {
        let node = build_retry_keys_node_with_device_identity(
            &pubkey(&c.identity),
            c.prekey_id,
            &pubkey(&c.prekey_pub),
            c.signed_id,
            &pubkey(&c.signed_pub),
            c.signature.clone(),
            c.device_identity.clone(),
        );
        fixtures.push(json!({
            "id": c.id,
            "identity_pub": hex(&c.identity),
            "prekey_id": c.prekey_id,
            "prekey_pub": hex(&c.prekey_pub),
            "signed_prekey_id": c.signed_id,
            "signed_prekey_pub": hex(&c.signed_pub),
            "signature": hex(&c.signature),
            "device_identity": c.device_identity.as_ref().map(|b| hex(b)),
            "expect": node_json(&node),
        }));
        checks.reg(
            "retry_keys.build",
            "retry_keys.json",
            Some(c.id),
            "build_retry_keys_node output node matches oracle",
        );
    }
    let doc = json!({"oracle": crate::common::oracle_info(), "cases": fixtures});
    crate::common::write_fixture(out, "retry_keys.json", &doc);
}
