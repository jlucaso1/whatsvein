use crate::craft::*;
use serde_json::{json, Value};
use wacore_libsignal::engine::codec;
use wacore_libsignal::engine::state::*;
use wacore_libsignal::engine::{CryptoProvider, Error, RustCrypto};

pub struct Ctx {
    pub crypto: RustCrypto,
}

pub fn err_json(e: &Error) -> Value {
    match e {
        Error::Encoding(detail) => json!({"code": "Encoding", "message": format!("{e}"), "detail": detail}),
        Error::Version => json!({"code": "Version", "message": format!("{e}")}),
        Error::Crypto => json!({"code": "Crypto", "message": format!("{e}")}),
        Error::Authentication => json!({"code": "Authentication", "message": format!("{e}")}),
        Error::InvalidCiphertext => json!({"code": "InvalidCiphertext", "message": format!("{e}")}),
        Error::Duplicate => json!({"code": "Duplicate", "message": format!("{e}")}),
        Error::ClosedChain => json!({"code": "ClosedChain", "message": format!("{e}")}),
        Error::FutureMessage => json!({"code": "FutureMessage", "message": format!("{e}")}),
        Error::CounterExhausted => json!({"code": "CounterExhausted", "message": format!("{e}")}),
        Error::MissingKey => json!({"code": "MissingKey", "message": format!("{e}")}),
        Error::IdentityChanged => json!({"code": "IdentityChanged", "message": format!("{e}")}),
        Error::ReservationRequired => {
            json!({"code": "ReservationRequired", "message": format!("{e}")})
        }
    }
}

pub fn keypair_json(kp: &KeyPair) -> Value {
    json!({"public": bytes_json(&kp.public), "private": bytes_json(&kp.private)})
}

pub fn expanded_material(ctx: &Ctx, seed: &[u8; 32]) -> ([u8; 32], [u8; 32], [u8; 16]) {
    let mut material = [0u8; 80];
    ctx.crypto
        .hkdf_sha256_zero_salt(seed, b"WhisperMessageKeys", &mut material)
        .expect("hkdf 80");
    let mut cipher = [0u8; 32];
    let mut mac = [0u8; 32];
    let mut iv = [0u8; 16];
    cipher.copy_from_slice(&material[..32]);
    mac.copy_from_slice(&material[32..64]);
    iv.copy_from_slice(&material[64..]);
    (cipher, mac, iv)
}

pub fn expanded_from_proj(ctx: &Ctx, proj: &Value) -> Value {
    match proj["kind"].as_str().unwrap() {
        "seed" => {
            let seed_bytes = unhex(proj["seed"]["hex"].as_str().unwrap());
            let seed: [u8; 32] = seed_bytes.try_into().unwrap();
            let (cipher, mac, iv) = expanded_material(ctx, &seed);
            json!({"cipher": bytes_json(&cipher), "mac": bytes_json(&mac), "iv": bytes_json(&iv)})
        }
        _ => json!({
            "cipher": proj["cipher"].clone(), "mac": proj["mac"].clone(), "iv": proj["iv"].clone()
        }),
    }
}

pub fn retained_from_proj(ctx: &Ctx, proj: &Value) -> Option<Vec<u8>> {
    match proj["kind"].as_str().unwrap() {
        "seed" => Some(unhex(proj["seed"]["hex"].as_str().unwrap())),
        "derived" => None,
        _ => {
            let seed_bytes = unhex(proj["seed"]["hex"].as_str().unwrap());
            let seed: [u8; 32] = seed_bytes.clone().try_into().unwrap();
            let (c, m, iv) = expanded_material(ctx, &seed);
            if hex(&c) == proj["cipher"]["hex"].as_str().unwrap()
                && hex(&m) == proj["mac"]["hex"].as_str().unwrap()
                && hex(&iv) == proj["iv"]["hex"].as_str().unwrap()
            {
                Some(seed_bytes)
            } else {
                None
            }
        }
    }
}

pub fn unhex(s: &str) -> Vec<u8> {
    (0..s.len())
        .step_by(2)
        .map(|i| u8::from_str_radix(&s[i..i + 2], 16).unwrap())
        .collect()
}

/// `known` carries designer fields for Stored keys, whose material fields are
/// crate private in the oracle. The caller fills it from the crafted wire it
/// fed the oracle and cross checks the oracle re-encode against it.
pub fn message_key_json(_ctx: &Ctx, key: &MessageKey, known: Option<Value>) -> Value {
    match key {
        MessageKey::Seed { index, seed } => {
            json!({"kind": "seed", "index": index, "seed": bytes_json(seed)})
        }
        MessageKey::Derived { index, material } => json!({
            "kind": "derived", "index": index,
            "cipher": bytes_json(&material.cipher), "mac": bytes_json(&material.mac),
            "iv": bytes_json(&material.iv)
        }),
        MessageKey::Stored { index, .. } => {
            let known = known.expect("stored key needs designer fields");
            json!({
                "kind": "stored", "index": index,
                "cipher": known["cipher"].clone(), "mac": known["mac"].clone(),
                "iv": known["iv"].clone(), "seed": known["seed"].clone()
            })
        }
    }
}

pub fn message_key_from_known(ctx: &Ctx, wire: &[u8]) -> (MessageKey, Value) {
    // Parse the designer wire for the stored fields, then let the oracle
    // session codec decode it through a wrapper state.
    let fields = parse_fields(wire).expect("designer wire parses");
    let get = |n: u32| -> Option<Vec<u8>> {
        fields.iter().rev().find_map(|(num, v)| {
            if *num == n {
                if let Val::Bytes(b) = v { Some(b.clone()) } else { None }
            } else {
                None
            }
        })
    };
    let index = fields
        .iter()
        .rev()
        .find_map(|(n, v)| if *n == 1 { if let Val::Varint(x) = v { Some(*x as u32) } else { None } } else { None })
        .unwrap_or(0);
    let known = json!({
        "cipher": bytes_json(&get(2).unwrap_or_default()),
        "mac": bytes_json(&get(3).unwrap_or_default()),
        "iv": bytes_json(&get(4).unwrap_or_default()),
        "seed": bytes_json(&get(100).unwrap_or_default()),
    });
    let mut state_wire = Vec::new();
    uint(&mut state_wire, 1, 3);
    bytes_field(&mut state_wire, 2, &tagged(&fill(1)));
    bytes_field(&mut state_wire, 3, &tagged(&fill(2)));
    bytes_field(&mut state_wire, 4, &fill::<32>(3));
    let mut chain_wire = Vec::new();
    bytes_field(&mut chain_wire, 1, &tagged(&fill(4)));
    let mut pos = Vec::new();
    uint(&mut pos, 1, 0);
    bytes_field(&mut pos, 2, &fill::<32>(5));
    bytes_field(&mut chain_wire, 3, &pos);
    bytes_field(&mut chain_wire, 4, wire);
    bytes_field(&mut state_wire, 7, &chain_wire);
    let state = codec::decode_session_state(&state_wire).expect("oracle wraps designer key");
    let key = state.receivers[0].skipped[0].clone();
    // Cross check: oracle re-encode of the wrapper must carry the designer
    // wire for canonical inputs, or the canonical form of it for crafted ones.
    let encoded = codec::encode_session_state(&state);
    let chain_encoded = submessage(&encoded, 7);
    let chain_fields = parse_fields(&chain_encoded).unwrap();
    let first_skip = chain_fields
        .iter()
        .find_map(|(n, v)| if *n == 4 { if let Val::Bytes(b) = v { Some(b.clone()) } else { None } } else { None })
        .expect("skip present");
    let proj = message_key_json(ctx, &key, Some(known));
    let out = proj_with_extras(ctx, &key, proj, &first_skip);
    (key, out)
}

fn proj_with_extras(ctx: &Ctx, _key: &MessageKey, mut proj: Value, canonical_wire: &[u8]) -> Value {
    proj["canonical"] = bytes_json(canonical_wire);
    proj["expanded"] = expanded_from_proj(ctx, &proj);
    match retained_from_proj(ctx, &proj) {
        Some(seed) => proj["retained_seed"] = bytes_json(&seed),
        None => proj["retained_seed"] = Value::Null,
    }
    proj
}

pub fn message_key_full_json(ctx: &Ctx, key: &MessageKey, known: Option<Value>) -> Value {
    let proj = message_key_json(ctx, key, known.clone());
    let wire = match key {
        MessageKey::Seed { index, seed } => canonical_seed_key(*index, seed),
        MessageKey::Derived { index, material } => {
            canonical_message_key(*index, &material.cipher, &material.mac, &material.iv, None)
        }
        MessageKey::Stored { .. } => {
            let p = message_key_json(ctx, key, known.clone());
            let cipher = unhex(p["cipher"]["hex"].as_str().unwrap());
            let mac = unhex(p["mac"]["hex"].as_str().unwrap());
            let iv = unhex(p["iv"]["hex"].as_str().unwrap());
            let seed = unhex(p["seed"]["hex"].as_str().unwrap());
            let index = p["index"].as_u64().unwrap() as u32;
            canonical_message_key(index, &cipher, &mac, &iv, Some(&seed))
        }
    };
    proj_with_extras(ctx, key, proj, &wire)
}

pub fn chain_json(ctx: &Ctx, chain: &Chain, skip_known: &[Option<Value>]) -> Value {
    let skipped: Vec<Value> = chain
        .skipped
        .iter()
        .enumerate()
        .map(|(i, k)| {
            let known = skip_known.get(i).cloned().unwrap_or(None);
            message_key_full_json(ctx, k, known)
        })
        .collect();
    json!({
        "ratchet": bytes_json(&chain.ratchet),
        "private": opt_bytes_json(&chain.private.as_ref().map(|p| p.to_vec())),
        "index": chain.index,
        "key": bytes_json(&chain.key),
        "exhausted": chain.exhausted,
        "skipped": skipped,
        "message_key_limit": match chain.message_key_limit { Some(v) => json!(v), None => Value::Null },
    })
}

pub fn pending_json(pending: &PendingPreKey) -> Value {
    json!({
        "pre_key_id": match pending.pre_key_id { Some(v) => json!(v), None => Value::Null },
        "signed_pre_key_id": match pending.signed_pre_key_id { Some(v) => json!(v), None => Value::Null },
        "base_key": bytes_json(&pending.base_key),
        "kyber_pre_key_id": match pending.kyber_pre_key_id { Some(v) => json!(v), None => Value::Null },
        "kyber_ciphertext": opt_bytes_json(&pending.kyber_ciphertext),
    })
}

pub fn session_state_json(ctx: &Ctx, state: &SessionState) -> Value {
    session_state_json_known(ctx, state, &[])
}

pub fn session_state_json_known(ctx: &Ctx, state: &SessionState, skip_known: &[Vec<Option<Value>>]) -> Value {
    let receivers: Vec<Value> = state
        .receivers
        .iter()
        .enumerate()
        .map(|(i, c)| {
            let known: Vec<Option<Value>> = if skip_known.is_empty() {
                vec![None; c.skipped.len()]
            } else {
                skip_known.get(i).cloned().unwrap_or_default()
            };
            chain_json(ctx, c, &known)
        })
        .collect();
    json!({
        "version": state.version,
        "local_identity": bytes_json(&state.local_identity),
        "remote_identity": bytes_json(&state.remote_identity),
        "root": bytes_json(&state.root),
        "previous_counter": state.previous_counter,
        "pending_key_exchange": opt_bytes_json(&state.pending_key_exchange),
        "remote_registration": state.remote_registration,
        "local_registration": state.local_registration,
        "needs_refresh": state.needs_refresh,
        "alice_base_key": opt_bytes_json(&state.alice_base_key.as_ref().map(|p| p.to_vec())),
        "alice_base_key_tagged": state.alice_base_key_tagged,
        "sender": match &state.sender {
            Some(c) => chain_json(ctx, c, &[]),
            None => Value::Null,
        },
        "receivers": receivers,
        "pending_pre_key": match &state.pending_pre_key {
            Some(p) => pending_json(p),
            None => Value::Null,
        },
    })
}

pub fn reservation_json(ceiling: Option<u32>, incarnation: Option<[u8; 16]>, committed: bool) -> Value {
    json!({
        "ceiling": match ceiling { Some(v) => json!(v), None => Value::Null },
        "incarnation": opt_bytes_json(&incarnation.as_ref().map(|p| p.to_vec())),
        "committed": committed,
        "waived": false,
    })
}

pub fn session_record_json(ctx: &Ctx, record: &SessionRecord, committed: bool) -> Value {
    json!({
        "current": match &record.current {
            Some(s) => session_state_json(ctx, s),
            None => Value::Null,
        },
        "previous": record.previous.iter().map(|a| bytes_json(a.encoded())).collect::<Vec<_>>(),
        "reservation": reservation_json(record.reservation.ceiling, record.reservation.incarnation, committed),
    })
}

pub fn sender_state_json(state: &SenderKeyState) -> Value {
    json!({
        "id": state.id,
        "iteration": state.iteration,
        "chain_key": bytes_json(&state.chain_key),
        "signing_public": bytes_json(&state.signing_public),
        "signing_private": opt_bytes_json(&state.signing_private.as_ref().map(|p| p.to_vec())),
        "skipped": state.skipped.iter().map(|k| json!({
            "iteration": k.iteration, "seed": bytes_json(&k.seed)
        })).collect::<Vec<_>>(),
    })
}

pub fn sender_record_json(record: &SenderKeyRecord, committed: bool) -> Value {
    json!({
        "states": record.states.iter().map(sender_state_json).collect::<Vec<_>>(),
        "reservation": reservation_json(record.reservation.ceiling, record.reservation.incarnation, committed),
        "legacy_receiver_recovery_disabled": record.legacy_receiver_recovery_disabled,
    })
}

pub fn chain_skip_known_from_wire(chain_wire: &[u8]) -> Vec<Option<Value>> {
    let fields = parse_fields(chain_wire).unwrap_or_default();
    let mut out = Vec::new();
    for (n, v) in &fields {
        if *n == 4 {
            if let Val::Bytes(b) = v {
                let (key, proj) = message_key_from_known(
                    &Ctx { crypto: RustCrypto },
                    b,
                );
                let _ = key;
                // Strip extras for known reuse.
                let known = json!({
                    "cipher": proj["cipher"].clone(), "mac": proj["mac"].clone(),
                    "iv": proj["iv"].clone(), "seed": proj["seed"].clone()
                });
                out.push(Some(known));
            }
        }
    }
    out
}
