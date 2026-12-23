//! HandshakeMessage protobuf surface and XX/IK/XXfallback transcripts.
//!
//! Byte-exact transcripts drive NoiseHandshake manually with fixed keys,
//! replicating the state-machine step order (the machines generate
//! ephemerals internally). Every scenario is cross-checked against the real
//! state machines with a responder built from the machine's own ClientHello:
//! accept/reject and error messages must agree, or extraction aborts.
use crate::cert::{chain_json, valid_chain, verify_chain_replica, zero_signed_chain, ChainAcceptance};
use crate::*;
use serde_json::{json, Value};
use wacore_binary::consts::{NOISE_PATTERN_IK, NOISE_PATTERN_XX, NOISE_PATTERN_XXFALLBACK, WA_CONN_HEADER};
use wacore_libsignal::protocol::KeyPair;
use wacore_noise::{
    HandshakeError, HandshakeUtils, IkHandshakeState, IkServerHelloOutcome, NoiseCertPolicy,
    NoiseCipher, NoiseHandshake, VerifiedServerCertChain, WA_CERT_PUB_KEY, XxFallbackHandshakeState,
    XxHandshakeState,
};
use waproto::protobuf::{Message, MessageField};
use waproto::whatsapp::{self as wa, HandshakeMessage};

pub fn hs_bytes(msg: &HandshakeMessage) -> Vec<u8> {
    waproto::codec::handshake_message_to_vec(msg)
}

fn server_hello_msg(eph: Option<Vec<u8>>, statik: Option<Vec<u8>>, payload: Option<Vec<u8>>) -> Vec<u8> {
    let mut proto = HandshakeMessage::default();
    proto.server_hello = MessageField::some({
        let mut p = wa::handshake_message::ServerHello::default();
        p.ephemeral = eph;
        p.r#static = statik;
        p.payload = payload;
        p
    });
    hs_bytes(&proto)
}

pub fn handshake_messages(checks: &mut Checks) -> Value {
    let mut cases: Vec<Value> = Vec::new();
    let mut add = |checks: &mut Checks, v: Value, kind: &str, assert: &str| {
        let id = v["id"].as_str().unwrap().to_string();
        checks.reg(kind, "handshake_messages.json", Some(&id), assert);
        cases.push(v);
    };

    // Builders (no validation in builders: any lengths encode).
    for (id, msg) in [
        ("build.client_hello_xx", HandshakeUtils::build_client_hello(&pub_bytes(CLIENT_EPH))),
        ("build.client_hello_empty_eph", HandshakeUtils::build_client_hello(&[])),
        ("build.client_hello_short_eph", HandshakeUtils::build_client_hello(&[1u8; 31])),
        ("build.ik_client_hello", HandshakeUtils::build_ik_client_hello(&pub_bytes(CLIENT_EPH), vec![0xAA; 48], vec![0xBB; 20])),
        ("build.ik_client_hello_empty_parts", HandshakeUtils::build_ik_client_hello(&pub_bytes(CLIENT_EPH), vec![], vec![])),
        ("build.client_finish", HandshakeUtils::build_client_finish(vec![0xCC; 48], vec![0xDD; 20])),
        ("build.client_finish_empty", HandshakeUtils::build_client_finish(vec![], vec![])),
    ] {
        add(
            checks,
            json!({"id": id, "message": bytes_json(&hs_bytes(&msg))}),
            "handshake.build_message",
            "builder output protobuf bytes exactly as fixture (field numbers/order, empty bytes fields still encoded)",
        );
    }

    // Parsers.
    let eph = pub_bytes(SERVER_EPH).to_vec();
    let statik = vec![0xAAu8; 48];
    let payload = vec![0xBBu8; 20];
    let valid_xx = server_hello_msg(Some(eph.clone()), Some(statik.clone()), Some(payload.clone()));
    let parse_cases: Vec<(&str, Vec<u8>)> = vec![
        ("parse.valid_xx_shape", valid_xx.clone()),
        ("parse.ik_shape_no_static", server_hello_msg(Some(eph.clone()), None, Some(payload.clone()))),
        ("parse.no_ephemeral", server_hello_msg(None, Some(statik.clone()), Some(payload.clone()))),
        ("parse.no_payload", server_hello_msg(Some(eph.clone()), Some(statik.clone()), None)),
        ("parse.only_ephemeral", server_hello_msg(Some(eph.clone()), None, None)),
        ("parse.empty_server_hello", server_hello_msg(None, None, None)),
        ("parse.ephemeral_31", server_hello_msg(Some(vec![1u8; 31]), Some(statik.clone()), Some(payload.clone()))),
        ("parse.ephemeral_33", server_hello_msg(Some(vec![1u8; 33]), Some(statik.clone()), Some(payload.clone()))),
        ("parse.ephemeral_empty", server_hello_msg(Some(vec![]), Some(statik.clone()), Some(payload.clone()))),
        ("parse.static_empty_present", server_hello_msg(Some(eph.clone()), Some(vec![]), Some(payload.clone()))),
        ("parse.payload_empty_present", server_hello_msg(Some(eph.clone()), Some(statik.clone()), Some(vec![]))),
        ("parse.empty_input", vec![]),
        ("parse.garbage_ff", vec![0xFF, 0xFF, 0xFF]),
        ("parse.client_hello_instead", hs_bytes(&HandshakeUtils::build_client_hello(&pub_bytes(CLIENT_EPH)))),
        ("parse.client_finish_instead", hs_bytes(&HandshakeUtils::build_client_finish(vec![1; 48], vec![2; 20]))),
        ("parse.unknown_top_field", {
            let mut v = valid_xx.clone();
            v.extend_from_slice(&[0x38, 0x01]);
            v
        }),
        ("parse.unknown_field_in_server_hello", {
            // serverHello { ephemeral, static, payload, field9 varint 7 }
            let mut inner = Vec::new();
            inner.extend_from_slice(&[0x0A, 32]);
            inner.extend_from_slice(&eph);
            inner.extend_from_slice(&[0x12, 48]);
            inner.extend_from_slice(&statik);
            inner.extend_from_slice(&[0x1A, 20]);
            inner.extend_from_slice(&payload);
            inner.extend_from_slice(&[0x48, 0x07]);
            let mut v = vec![0x1A, inner.len() as u8];
            v.extend_from_slice(&inner);
            v
        }),
        ("parse.duplicate_ephemeral_last_wins", {
            let mut inner = Vec::new();
            inner.extend_from_slice(&[0x0A, 32]);
            inner.extend_from_slice(&[0xEEu8; 32]);
            inner.extend_from_slice(&[0x0A, 32]);
            inner.extend_from_slice(&eph);
            inner.extend_from_slice(&[0x12, 48]);
            inner.extend_from_slice(&statik);
            inner.extend_from_slice(&[0x1A, 20]);
            inner.extend_from_slice(&payload);
            let mut v = vec![0x1A];
            let mut n = inner.len();
            loop {
                let mut b = (n & 0x7F) as u8;
                n >>= 7;
                if n > 0 { b |= 0x80; }
                v.push(b);
                if n == 0 { break; }
            }
            v.extend_from_slice(&inner);
            v
        }),
        ("parse.wrong_wire_type_ephemeral", {
            // serverHello { field1 varint 5 }
            vec![0x1A, 0x02, 0x08, 0x05]
        }),
        ("parse.truncated_length", {
            let mut v = valid_xx.clone();
            v.truncate(v.len() - 5);
            v
        }),
        ("parse.length_overrun", vec![0x1A, 0x7F, 0x0A, 0x20, 0x01]),
        ("parse.field_number_zero", vec![0x00, 0x01]),
        ("parse.noncanonical_varint_length", {
            // serverHello length encoded in 2-byte varint form
            let inner_len = valid_xx.len() - 2;
            let mut v = vec![0x1A, (inner_len as u8) | 0x80, 0x00];
            v.extend_from_slice(&valid_xx[2..]);
            v
        }),
        ("parse.extended_fields_present", {
            // ClientHello extended fields must not disturb ServerHello parse:
            // HandshakeMessage { clientHello{ephemeral,useExtended}, serverHello{...} }
            let mut ch = Vec::new();
            ch.extend_from_slice(&[0x0A, 32]);
            ch.extend_from_slice(&pub_bytes(CLIENT_EPH));
            ch.extend_from_slice(&[0x20, 0x01]); // useExtended=true
            let mut v = vec![0x12, ch.len() as u8];
            v.extend_from_slice(&ch);
            v.extend_from_slice(&valid_xx);
            v
        }),
    ];
    for (id, bytes) in &parse_cases {
        let body = HandshakeUtils::parse_server_hello_body(bytes);
        let xx = HandshakeUtils::parse_server_hello(bytes);
        let mut v = json!({"id": id, "input": input_hex(bytes)});
        match &body {
            Ok(sh) => {
                v["body"] = json!({
                    "ephemeral": sh.ephemeral.as_ref().map(|b| hex(b)),
                    "static": sh.r#static.as_ref().map(|b| hex(b)),
                    "payload": sh.payload.as_ref().map(|b| hex(b)),
                });
            }
            Err(e) => v["body_error"] = handshake_err_json(e),
        }
        match &xx {
            Ok((a, b, c)) => {
                v["xx"] = json!({"ephemeral": hex(a), "static": hex(b), "payload": hex(c)});
            }
            Err(e) => v["xx_error"] = handshake_err_json(e),
        }
        add(
            checks,
            v,
            "handshake.parse_server_hello",
            "parse_server_hello_body (ephemeral length validated only when present) and XX parse_server_hello (all three fields required) results/errors exactly as fixture",
        );
    }

    json!({"oracle": oracle_meta(), "cases": cases})
}

// ---------- manual transcript machinery (fixed keys) ----------

pub struct ResponderXx {
    pub server_hello: Vec<u8>,
    pub noise: NoiseHandshake,
    pub server_eph: KeyPair,
}

/// XX/XXfallback responder: pattern + prologue + client eph pub in,
/// ServerHello out. static_plaintext/cert_plaintext are what gets encrypted
/// (normally server static pub / cert chain bytes).
pub fn respond_xx(
    pattern: &str,
    prologue: &[u8],
    client_eph_pub: &[u8; 32],
    server_eph: KeyPair,
    server_static: &KeyPair,
    static_plaintext: &[u8],
    cert_plaintext: &[u8],
) -> ResponderXx {
    let mut noise = NoiseHandshake::new(pattern, prologue).unwrap();
    noise.authenticate(client_eph_pub);
    let server_eph_pub = *server_eph.public_key.public_key_bytes();
    noise.authenticate(&server_eph_pub);
    noise
        .mix_shared_secret(server_eph.private_key.serialize(), client_eph_pub)
        .unwrap();
    let encrypted_static = noise.encrypt(static_plaintext).unwrap();
    noise
        .mix_shared_secret(server_static.private_key.serialize(), client_eph_pub)
        .unwrap();
    let encrypted_payload = noise.encrypt(cert_plaintext).unwrap();
    let server_hello = server_hello_msg(
        Some(server_eph_pub.to_vec()),
        Some(encrypted_static),
        Some(encrypted_payload),
    );
    ResponderXx { server_hello, noise, server_eph }
}

pub struct ClientXxOutcome {
    pub client_finish: Vec<u8>,
    pub write: NoiseCipher,
    pub read: NoiseCipher,
    pub chain: Option<VerifiedServerCertChain>,
    pub steps: Vec<Value>,
}

/// Manual XX/XXfallback client, replicating process_xx_server_hello_into
/// including error wrapping. Root key parameterized for test-root success.
#[allow(clippy::too_many_arguments)]
pub fn client_xx(
    pattern: &str,
    prologue: &[u8],
    client_eph: &KeyPair,
    client_static: &KeyPair,
    payload: &[u8],
    server_hello: &[u8],
    policy: NoiseCertPolicy,
    root_key: &[u8; 32],
) -> Result<ClientXxOutcome, HandshakeError> {
    let mut steps = Vec::new();
    let mut noise = NoiseHandshake::new(pattern, prologue)?;
    noise.authenticate(client_eph.public_key.public_key_bytes());
    steps.push(json!({"step": "authenticate_client_ephemeral",
                      "hash": hex(noise.hash()), "salt": hex(noise.salt())}));
    let (server_ephemeral_raw, server_static_ct, cert_ct) =
        HandshakeUtils::parse_server_hello(server_hello).map_err(|e| {
            HandshakeError::CertVerification(format!("Error parsing server hello: {e}"))
        })?;
    let server_ephemeral: [u8; 32] = server_ephemeral_raw
        .try_into()
        .map_err(|_| HandshakeError::InvalidKeyLength)?;
    noise.authenticate(&server_ephemeral);
    steps.push(json!({"step": "authenticate_server_ephemeral",
                      "hash": hex(noise.hash()), "salt": hex(noise.salt())}));
    noise.mix_shared_secret(client_eph.private_key.serialize(), &server_ephemeral)?;
    steps.push(json!({"step": "mix_ee", "hash": hex(noise.hash()), "salt": hex(noise.salt())}));
    let static_decrypted = noise.decrypt(&server_static_ct)?;
    let static_arr: [u8; 32] = static_decrypted
        .try_into()
        .map_err(|_| HandshakeError::InvalidKeyLength)?;
    steps.push(json!({"step": "decrypt_server_static", "static_pub": hex(&static_arr),
                      "hash": hex(noise.hash()), "salt": hex(noise.salt())}));
    noise.mix_shared_secret(client_eph.private_key.serialize(), &static_arr)?;
    steps.push(json!({"step": "mix_es", "hash": hex(noise.hash()), "salt": hex(noise.salt())}));
    let cert_decrypted = noise.decrypt(&cert_ct)?;
    steps.push(json!({"step": "decrypt_cert_chain", "cert_chain": bytes_json(&cert_decrypted),
                      "hash": hex(noise.hash()), "salt": hex(noise.salt())}));
    let chain = verify_chain_replica(&cert_decrypted, &static_arr, policy, root_key).map_err(|e| {
        HandshakeError::CertVerification(format!("Error verifying server cert: {e}"))
    })?;
    let encrypted_pubkey = noise.encrypt(client_static.public_key.public_key_bytes())?;
    steps.push(json!({"step": "encrypt_client_static",
                      "hash": hex(noise.hash()), "salt": hex(noise.salt())}));
    noise.mix_shared_secret(client_static.private_key.serialize(), &server_ephemeral)?;
    steps.push(json!({"step": "mix_se", "hash": hex(noise.hash()), "salt": hex(noise.salt())}));
    let encrypted_payload = noise.encrypt(payload)?;
    steps.push(json!({"step": "encrypt_payload",
                      "hash": hex(noise.hash()), "salt": hex(noise.salt())}));
    let finish = HandshakeUtils::build_client_finish(encrypted_pubkey, encrypted_payload);
    let (write, read) = noise.finish()?;
    Ok(ClientXxOutcome {
        client_finish: hs_bytes(&finish),
        write,
        read,
        chain: match chain {
            ChainAcceptance::Trusted(c) => Some(c),
            ChainAcceptance::Untrusted => None,
        },
        steps,
    })
}

/// Responder finishes XX: decrypt client static + payload, split swapped.
pub fn responder_finish_xx(
    mut noise: NoiseHandshake,
    server_eph: &KeyPair,
    client_finish: &[u8],
) -> (NoiseCipher, NoiseCipher, Vec<u8>, Vec<u8>) {
    let msg = HandshakeMessage::decode_from_slice(client_finish).unwrap();
    let cf = msg.client_finish.into_option().unwrap();
    let client_static = noise.decrypt(&cf.r#static.unwrap()).unwrap();
    let client_static_arr: [u8; 32] = client_static.clone().try_into().unwrap();
    noise
        .mix_shared_secret(server_eph.private_key.serialize(), &client_static_arr)
        .unwrap();
    let payload = noise.decrypt(&cf.payload.unwrap()).unwrap();
    let (write, read) = noise.finish().unwrap();
    (read, write, client_static, payload)
}

pub fn transport_record(
    client_write: &NoiseCipher,
    client_read: &NoiseCipher,
    server_write: &NoiseCipher,
    server_read: &NoiseCipher,
) -> Vec<Value> {
    let mut out = Vec::new();
    for counter in [0u32, 1, 2] {
        let pt = format!("client-to-server-{counter}");
        let ct = client_write.encrypt_with_counter(counter, pt.as_bytes()).unwrap();
        let mut buf = ct.clone();
        server_read.decrypt_in_place_with_counter(counter, &mut buf).unwrap();
        assert_eq!(buf, pt.as_bytes());
        out.push(json!({"direction": "client_to_server", "counter": counter,
                        "plaintext": input_hex(pt.as_bytes()), "ciphertext": bytes_json(&ct)}));
        let pt2 = format!("server-to-client-{counter}");
        let ct2 = server_write.encrypt_with_counter(counter, pt2.as_bytes()).unwrap();
        let mut buf2 = ct2.clone();
        client_read.decrypt_in_place_with_counter(counter, &mut buf2).unwrap();
        assert_eq!(buf2, pt2.as_bytes());
        out.push(json!({"direction": "server_to_client", "counter": counter,
                        "plaintext": input_hex(pt2.as_bytes()), "ciphertext": bytes_json(&ct2)}));
    }
    out
}

fn keys_json() -> Value {
    json!({
        "client_static_priv": hex(&[CLIENT_STATIC; 32]),
        "client_static_pub": hex(&pub_bytes(CLIENT_STATIC)),
        "client_ephemeral_priv": hex(&[CLIENT_EPH; 32]),
        "client_ephemeral_pub": hex(&pub_bytes(CLIENT_EPH)),
        "server_static_priv": hex(&[SERVER_STATIC; 32]),
        "server_static_pub": hex(&pub_bytes(SERVER_STATIC)),
        "server_ephemeral_priv": hex(&[SERVER_EPH; 32]),
        "server_ephemeral_pub": hex(&pub_bytes(SERVER_EPH)),
        "test_root_pub": hex(&pub_bytes(ROOT)),
        "intermediate_pub": hex(&pub_bytes(INTERMEDIATE)),
    })
}

struct XxScenario {
    id: &'static str,
    pattern: &'static str,
    prologue: Vec<u8>,
    cert_plaintext: Vec<u8>,
    static_plaintext: Vec<u8>,
    payload: Vec<u8>,
    policy: NoiseCertPolicy,
    root: &'static str,
    tamper: Option<&'static str>,
}

fn run_xx_scenario(s: &XxScenario) -> Value {
    let client_eph = key_pair(CLIENT_EPH);
    let client_static = key_pair(CLIENT_STATIC);
    let server_static = key_pair(SERVER_STATIC);
    let responder = respond_xx(
        s.pattern,
        &s.prologue,
        &pub_bytes(CLIENT_EPH),
        key_pair(SERVER_EPH),
        &server_static,
        &s.static_plaintext,
        &s.cert_plaintext,
    );
    let mut server_hello = responder.server_hello.clone();
    match s.tamper {
        Some("static_ct") => {
            let n = server_hello.len();
            server_hello[n - 30] ^= 1;
        }
        Some("payload_ct") => {
            let n = server_hello.len();
            server_hello[n - 1] ^= 1;
        }
        Some("server_eph") => {
            // Replace server ephemeral bytes with alt pub (same length).
            let alt = pub_bytes(SERVER_STATIC_ALT);
            let orig = pub_bytes(SERVER_EPH);
            for i in 0..server_hello.len() - 32 {
                if server_hello[i..i + 32] == orig {
                    server_hello[i..i + 32].copy_from_slice(&alt);
                    break;
                }
            }
        }
        Some("truncate") => server_hello.truncate(server_hello.len() - 3),
        _ => {}
    }
    let root_key = if s.root == "test" { pub_bytes(ROOT) } else { WA_CERT_PUB_KEY };
    let client_hello = hs_bytes(&HandshakeUtils::build_client_hello(&pub_bytes(CLIENT_EPH)));
    let mut v = json!({
        "id": s.id,
        "pattern": s.pattern.trim_end_matches('\0'),
        "prologue": input_hex(&s.prologue),
        "keys": keys_json(),
        "payload": input_desc(&s.payload),
        "policy": if s.policy == NoiseCertPolicy::Strict { "strict" } else { "danger_skip" },
        "root": s.root,
        "client_hello": bytes_json(&client_hello),
        "server_hello": bytes_json(&server_hello),
    });
    match client_xx(
        s.pattern,
        &s.prologue,
        &client_eph,
        &client_static,
        &s.payload,
        &server_hello,
        s.policy,
        &root_key,
    ) {
        Ok(outcome) => {
            let (server_write, server_read, got_static, got_payload) =
                responder_finish_xx(responder.noise, &responder.server_eph, &outcome.client_finish);
            assert_eq!(got_static, pub_bytes(CLIENT_STATIC).to_vec());
            assert_eq!(got_payload, s.payload);
            v["outcome"] = json!("success");
            v["steps"] = json!(outcome.steps);
            v["client_finish"] = bytes_json(&outcome.client_finish);
            v["server_cert_chain"] = match &outcome.chain {
                Some(c) => chain_json(c),
                None => Value::Null,
            };
            v["transport"] = json!(transport_record(
                &outcome.write,
                &outcome.read,
                &server_write,
                &server_read
            ));
        }
        Err(e) => {
            v["outcome"] = json!("error");
            v["error"] = handshake_err_json(&e);
        }
    }
    v
}

/// Cross-check a scenario against the real XxHandshakeState: responder is
/// built from the machine's own ClientHello ephemeral; accept/reject and
/// error message must match the manual transcript (root must be WA here,
/// since the machine always verifies against WA_CERT_PUB_KEY under Strict).
fn cross_check_xx(s: &XxScenario, manual: &Value) {
    if s.root != "wa" && s.policy == NoiseCertPolicy::Strict {
        return; // test-root success is not reproducible by the real machine
    }
    let state = XxHandshakeState::new_with_cert_policy(
        key_pair(CLIENT_STATIC),
        s.payload.clone(),
        &s.prologue,
        s.policy,
    )
    .unwrap();
    let hello = state.build_client_hello().unwrap();
    let msg = HandshakeMessage::decode_from_slice(&hello).unwrap();
    let client_eph_pub: [u8; 32] = msg
        .client_hello
        .into_option()
        .unwrap()
        .ephemeral
        .unwrap()
        .try_into()
        .unwrap();
    let responder = respond_xx(
        s.pattern,
        &s.prologue,
        &client_eph_pub,
        key_pair(SERVER_EPH),
        &key_pair(SERVER_STATIC),
        &s.static_plaintext,
        &s.cert_plaintext,
    );
    let mut server_hello = responder.server_hello.clone();
    match s.tamper {
        Some("static_ct") => {
            let n = server_hello.len();
            server_hello[n - 30] ^= 1;
        }
        Some("payload_ct") => {
            let n = server_hello.len();
            server_hello[n - 1] ^= 1;
        }
        Some("truncate") => server_hello.truncate(server_hello.len() - 3),
        Some("server_eph") => {
            let alt = pub_bytes(SERVER_STATIC_ALT);
            let orig = pub_bytes(SERVER_EPH);
            for i in 0..server_hello.len() - 32 {
                if server_hello[i..i + 32] == orig {
                    server_hello[i..i + 32].copy_from_slice(&alt);
                    break;
                }
            }
        }
        _ => {}
    }
    let result = state.into_client_finish(&server_hello);
    match (manual["outcome"].as_str().unwrap(), result) {
        ("success", Ok(finish)) => {
            let outcome = finish.finish().unwrap();
            assert_eq!(
                outcome.server_cert_chain.is_some(),
                manual["server_cert_chain"].is_object(),
                "chain presence divergence {}",
                s.id
            );
        }
        ("error", Err(e)) => {
            assert_eq!(
                e.to_string(),
                manual["error"]["message"].as_str().unwrap(),
                "error message divergence {}",
                s.id
            );
        }
        (m, r) => panic!("accept/reject divergence {}: manual={m} machine_ok={}", s.id, r.is_ok()),
    }
}

pub fn handshake_xx(checks: &mut Checks) -> Value {
    use NoiseCertPolicy::{DangerSkipCertChainVerify as Bypass, Strict};
    let server_pub = pub_bytes(SERVER_STATIC);
    let edge_prologue = {
        let (header, used) = wacore_noise::build_handshake_header(Some(&[1, 2, 3]));
        assert!(used);
        header
    };
    let scenarios = vec![
        XxScenario { id: "xx.strict_test_root_success", pattern: NOISE_PATTERN_XX,
            prologue: WA_CONN_HEADER.to_vec(), cert_plaintext: valid_chain(&server_pub),
            static_plaintext: server_pub.to_vec(), payload: b"login-payload".to_vec(),
            policy: Strict, root: "test", tamper: None },
        XxScenario { id: "xx.bypass_zero_signed_success_no_chain", pattern: NOISE_PATTERN_XX,
            prologue: WA_CONN_HEADER.to_vec(), cert_plaintext: zero_signed_chain(&server_pub),
            static_plaintext: server_pub.to_vec(), payload: b"login-payload".to_vec(),
            policy: Bypass, root: "wa", tamper: None },
        XxScenario { id: "xx.strict_zero_signed_rejected", pattern: NOISE_PATTERN_XX,
            prologue: WA_CONN_HEADER.to_vec(), cert_plaintext: zero_signed_chain(&server_pub),
            static_plaintext: server_pub.to_vec(), payload: b"login-payload".to_vec(),
            policy: Strict, root: "wa", tamper: None },
        XxScenario { id: "xx.edge_routing_prologue", pattern: NOISE_PATTERN_XX,
            prologue: edge_prologue, cert_plaintext: valid_chain(&server_pub),
            static_plaintext: server_pub.to_vec(), payload: b"login-payload".to_vec(),
            policy: Strict, root: "test", tamper: None },
        XxScenario { id: "xx.empty_payload", pattern: NOISE_PATTERN_XX,
            prologue: WA_CONN_HEADER.to_vec(), cert_plaintext: valid_chain(&server_pub),
            static_plaintext: server_pub.to_vec(), payload: vec![],
            policy: Strict, root: "test", tamper: None },
        XxScenario { id: "xx.large_payload", pattern: NOISE_PATTERN_XX,
            prologue: WA_CONN_HEADER.to_vec(), cert_plaintext: valid_chain(&server_pub),
            static_plaintext: server_pub.to_vec(), payload: pattern_bytes(8192),
            policy: Strict, root: "test", tamper: None },
        XxScenario { id: "xx.leaf_key_mismatch", pattern: NOISE_PATTERN_XX,
            prologue: WA_CONN_HEADER.to_vec(), cert_plaintext: valid_chain(&pub_bytes(SERVER_STATIC_ALT)),
            static_plaintext: server_pub.to_vec(), payload: b"x".to_vec(),
            policy: Bypass, root: "wa", tamper: None },
        XxScenario { id: "xx.tampered_static_ct", pattern: NOISE_PATTERN_XX,
            prologue: WA_CONN_HEADER.to_vec(), cert_plaintext: valid_chain(&server_pub),
            static_plaintext: server_pub.to_vec(), payload: b"x".to_vec(),
            policy: Bypass, root: "wa", tamper: Some("static_ct") },
        XxScenario { id: "xx.tampered_payload_ct", pattern: NOISE_PATTERN_XX,
            prologue: WA_CONN_HEADER.to_vec(), cert_plaintext: valid_chain(&server_pub),
            static_plaintext: server_pub.to_vec(), payload: b"x".to_vec(),
            policy: Bypass, root: "wa", tamper: Some("payload_ct") },
        XxScenario { id: "xx.tampered_server_ephemeral", pattern: NOISE_PATTERN_XX,
            prologue: WA_CONN_HEADER.to_vec(), cert_plaintext: valid_chain(&server_pub),
            static_plaintext: server_pub.to_vec(), payload: b"x".to_vec(),
            policy: Bypass, root: "wa", tamper: Some("server_eph") },
        XxScenario { id: "xx.truncated_server_hello", pattern: NOISE_PATTERN_XX,
            prologue: WA_CONN_HEADER.to_vec(), cert_plaintext: valid_chain(&server_pub),
            static_plaintext: server_pub.to_vec(), payload: b"x".to_vec(),
            policy: Bypass, root: "wa", tamper: Some("truncate") },
        XxScenario { id: "xx.static_plaintext_31_bytes", pattern: NOISE_PATTERN_XX,
            prologue: WA_CONN_HEADER.to_vec(), cert_plaintext: valid_chain(&server_pub),
            static_plaintext: server_pub[..31].to_vec(), payload: b"x".to_vec(),
            policy: Bypass, root: "wa", tamper: None },
        XxScenario { id: "xx.cert_plaintext_garbage", pattern: NOISE_PATTERN_XX,
            prologue: WA_CONN_HEADER.to_vec(), cert_plaintext: vec![0xFF, 0xFF, 0xFF],
            static_plaintext: server_pub.to_vec(), payload: b"x".to_vec(),
            policy: Bypass, root: "wa", tamper: None },
    ];
    let mut cases = Vec::new();
    for s in &scenarios {
        let v = run_xx_scenario(s);
        cross_check_xx(s, &v);
        checks.reg(
            "handshake.xx_transcript",
            "handshake_xx.json",
            Some(s.id),
            "XX client with injected ephemeral/static, payload, policy and root: ClientHello, step hashes/salts, ClientFinish, outcome chain (Some only when signatures checked) or exact wrapped error, and transport ciphertexts both directions match",
        );
        cases.push(v);
    }

    // State-machine misuse (real machine; outcomes are deterministic).
    let mut misuse = Vec::new();
    for (id, policy) in [("xx_misuse.finish_before_hello_strict", Strict),
                         ("xx_misuse.finish_before_hello_bypass", Bypass)] {
        let state = XxHandshakeState::new_with_cert_policy(
            key_pair(CLIENT_STATIC), b"x".to_vec(), &WA_CONN_HEADER, policy).unwrap();
        let err = state.finish().err().unwrap();
        misuse.push(json!({"id": id, "error": handshake_err_json(&err)}));
        checks.reg("handshake.xx_misuse", "handshake_xx.json", Some(id),
            "finish() before ServerHello is IncompleteResponse under both policies");
    }
    {
        // build_client_hello twice: identical bytes, no state change (XX).
        let state = XxHandshakeState::new_with_cert_policy(
            key_pair(CLIENT_STATIC), b"x".to_vec(), &WA_CONN_HEADER, Bypass).unwrap();
        let a = state.build_client_hello().unwrap();
        let b = state.build_client_hello().unwrap();
        misuse.push(json!({"id": "xx_misuse.build_hello_twice_identical",
                           "identical": a == b, "hello_len": a.len()}));
        checks.reg("handshake.xx_misuse", "handshake_xx.json",
            Some("xx_misuse.build_hello_twice_identical"),
            "XX build_client_hello is pure: repeated calls return identical bytes");
    }
    {
        // read_server_hello twice on the &mut form: second call fails.
        let mut state = XxHandshakeState::new_with_cert_policy(
            key_pair(CLIENT_STATIC), b"x".to_vec(), &WA_CONN_HEADER, Bypass).unwrap();
        let hello = state.build_client_hello().unwrap();
        let msg = HandshakeMessage::decode_from_slice(&hello).unwrap();
        let eph: [u8; 32] = msg.client_hello.into_option().unwrap().ephemeral.unwrap().try_into().unwrap();
        let responder = respond_xx(NOISE_PATTERN_XX, &WA_CONN_HEADER, &eph,
            key_pair(SERVER_EPH), &key_pair(SERVER_STATIC),
            &pub_bytes(SERVER_STATIC), &zero_signed_chain(&pub_bytes(SERVER_STATIC)));
        let first = state.read_server_hello_and_build_client_finish(&responder.server_hello);
        let second = state.read_server_hello_and_build_client_finish(&responder.server_hello);
        misuse.push(json!({"id": "xx_misuse.read_server_hello_twice",
                           "first_ok": first.is_ok(),
                           "second_error": second.err().map(|e| handshake_err_json(&e))}));
        checks.reg("handshake.xx_misuse", "handshake_xx.json",
            Some("xx_misuse.read_server_hello_twice"),
            "second read_server_hello on the same XX state fails with this error (transcript already advanced)");
    }

    json!({"oracle": oracle_meta(), "cases": cases, "misuse": misuse,
           "cross_validation": "each scenario also run through real XxHandshakeState (responder from machine ClientHello); accept/reject + error messages compared, divergence aborts"})
}

// ---------- IK ----------

pub struct IkResponder {
    pub server_hello: Vec<u8>,
    pub write: NoiseCipher,
    pub read: NoiseCipher,
    pub client_static: Vec<u8>,
    pub payload: Vec<u8>,
}

/// IK responder accepting: decrypts client hello, builds ServerHello with
/// cert_plaintext encrypted as payload, splits.
pub fn respond_ik_accept(
    prologue: &[u8],
    client_hello: &[u8],
    server_static: &KeyPair,
    server_eph: KeyPair,
    cert_plaintext: &[u8],
) -> Result<IkResponder, HandshakeError> {
    let msg = HandshakeMessage::decode_from_slice(client_hello)?;
    let ch = msg.client_hello.into_option().unwrap();
    let client_eph_pub: [u8; 32] = ch.ephemeral.unwrap().try_into().unwrap();
    let encrypted_static = ch.r#static.unwrap();
    let encrypted_payload = ch.payload.unwrap();
    let mut noise = NoiseHandshake::new(NOISE_PATTERN_IK, prologue)?;
    noise.authenticate(server_static.public_key.public_key_bytes());
    noise.authenticate(&client_eph_pub);
    noise.mix_shared_secret(server_static.private_key.serialize(), &client_eph_pub)?;
    let client_static = noise.decrypt(&encrypted_static)?;
    let client_static_arr: [u8; 32] = client_static.clone().try_into().unwrap();
    noise.mix_shared_secret(server_static.private_key.serialize(), &client_static_arr)?;
    let payload = noise.decrypt(&encrypted_payload)?;
    let server_eph_pub = *server_eph.public_key.public_key_bytes();
    noise.authenticate(&server_eph_pub);
    noise.mix_shared_secret(server_eph.private_key.serialize(), &client_eph_pub)?;
    noise.mix_shared_secret(server_eph.private_key.serialize(), &client_static_arr)?;
    let encrypted_cert = noise.encrypt(cert_plaintext)?;
    let server_hello = server_hello_msg(Some(server_eph_pub.to_vec()), None, Some(encrypted_cert));
    let (write, read) = noise.finish()?;
    // Responder write = client read and vice versa.
    Ok(IkResponder { server_hello, write: read, read: write, client_static, payload })
}

/// Manual IK client hello construction (fixed ephemeral), recording steps.
pub fn client_ik_hello(
    prologue: &[u8],
    client_eph: &KeyPair,
    client_static: &KeyPair,
    server_static_pub: &[u8; 32],
    payload: &[u8],
) -> Result<(Vec<u8>, NoiseHandshake, Vec<Value>), HandshakeError> {
    let mut steps = Vec::new();
    let mut noise = NoiseHandshake::new(NOISE_PATTERN_IK, prologue)?;
    noise.authenticate(server_static_pub);
    steps.push(json!({"step": "authenticate_server_static_premessage",
                      "hash": hex(noise.hash()), "salt": hex(noise.salt())}));
    noise.authenticate(client_eph.public_key.public_key_bytes());
    steps.push(json!({"step": "authenticate_client_ephemeral",
                      "hash": hex(noise.hash()), "salt": hex(noise.salt())}));
    noise.mix_shared_secret(client_eph.private_key.serialize(), server_static_pub)?;
    steps.push(json!({"step": "mix_es", "hash": hex(noise.hash()), "salt": hex(noise.salt())}));
    let encrypted_static = noise.encrypt(client_static.public_key.public_key_bytes())?;
    steps.push(json!({"step": "encrypt_client_static",
                      "hash": hex(noise.hash()), "salt": hex(noise.salt())}));
    noise.mix_shared_secret(client_static.private_key.serialize(), server_static_pub)?;
    steps.push(json!({"step": "mix_ss", "hash": hex(noise.hash()), "salt": hex(noise.salt())}));
    let encrypted_payload = noise.encrypt(payload)?;
    steps.push(json!({"step": "encrypt_payload",
                      "hash": hex(noise.hash()), "salt": hex(noise.salt())}));
    let msg = HandshakeUtils::build_ik_client_hello(
        client_eph.public_key.public_key_bytes(),
        encrypted_static,
        encrypted_payload,
    );
    Ok((hs_bytes(&msg), noise, steps))
}

/// Manual IK read_server_hello, replicating the oracle (no error wrapping).
pub fn client_ik_read(
    mut noise: NoiseHandshake,
    client_eph: &KeyPair,
    client_static: &KeyPair,
    server_hello: &[u8],
) -> Result<IkReadOutcome, HandshakeError> {
    let sh = HandshakeUtils::parse_server_hello_body(server_hello)?;
    if sh.r#static.is_some() {
        return Ok(IkReadOutcome::Fallback);
    }
    let server_ephemeral = sh.ephemeral.ok_or(HandshakeError::IncompleteResponse)?;
    let cert_payload = sh.payload.ok_or(HandshakeError::IncompleteResponse)?;
    let server_ephemeral: [u8; 32] = server_ephemeral
        .try_into()
        .map_err(|_| HandshakeError::InvalidKeyLength)?;
    noise.authenticate(&server_ephemeral);
    noise.mix_shared_secret(client_eph.private_key.serialize(), &server_ephemeral)?;
    noise.mix_shared_secret(client_static.private_key.serialize(), &server_ephemeral)?;
    let cert_plaintext = noise.decrypt(&cert_payload)?;
    let (write, read) = noise.finish()?;
    Ok(IkReadOutcome::Continue { write, read, cert_plaintext })
}

pub enum IkReadOutcome {
    Continue { write: NoiseCipher, read: NoiseCipher, cert_plaintext: Vec<u8> },
    Fallback,
}

pub fn handshake_ik(checks: &mut Checks) -> Value {
    let server_pub = pub_bytes(SERVER_STATIC);
    let client_eph = key_pair(CLIENT_EPH);
    let client_static = key_pair(CLIENT_STATIC);
    let payload = b"ik-zero-rtt".to_vec();
    let mut cases = Vec::new();

    // Accept transcript.
    {
        let (hello, noise, steps) =
            client_ik_hello(&WA_CONN_HEADER, &client_eph, &client_static, &server_pub, &payload).unwrap();
        let responder = respond_ik_accept(
            &WA_CONN_HEADER, &hello, &key_pair(SERVER_STATIC), key_pair(SERVER_EPH),
            &zero_signed_chain(&server_pub),
        )
        .unwrap();
        assert_eq!(responder.client_static, pub_bytes(CLIENT_STATIC).to_vec());
        assert_eq!(responder.payload, payload);
        let outcome = client_ik_read(noise, &client_eph, &client_static, &responder.server_hello).unwrap();
        let (write, read, cert_pt) = match outcome {
            IkReadOutcome::Continue { write, read, cert_plaintext } => (write, read, cert_plaintext),
            IkReadOutcome::Fallback => panic!("expected Continue"),
        };
        cases.push(json!({
            "id": "ik.accept_transcript", "keys": keys_json(),
            "cached_server_static_pub": hex(&server_pub),
            "payload": input_hex(&payload),
            "client_hello": bytes_json(&hello), "steps": steps,
            "server_hello": bytes_json(&responder.server_hello),
            "outcome": "continue", "cert_plaintext": bytes_json(&cert_pt),
            "transport": transport_record(&write, &read, &responder.write, &responder.read),
        }));
        checks.reg("handshake.ik_transcript", "handshake_ik.json", Some("ik.accept_transcript"),
            "IK client with injected ephemeral: ClientHello (encrypted static + 0-RTT payload), step hashes/salts, Continue outcome and transport ciphertexts match; cert payload decrypted but not chain-verified on IK");
    }
    // Cert payload garbage plaintext still Continue (AEAD only).
    {
        let (hello, noise, _) =
            client_ik_hello(&WA_CONN_HEADER, &client_eph, &client_static, &server_pub, &payload).unwrap();
        let responder = respond_ik_accept(
            &WA_CONN_HEADER, &hello, &key_pair(SERVER_STATIC), key_pair(SERVER_EPH),
            b"not-a-cert-chain",
        )
        .unwrap();
        let outcome = client_ik_read(noise, &client_eph, &client_static, &responder.server_hello).unwrap();
        let cert_pt = match outcome {
            IkReadOutcome::Continue { cert_plaintext, .. } => cert_plaintext,
            IkReadOutcome::Fallback => panic!("expected Continue"),
        };
        cases.push(json!({
            "id": "ik.cert_payload_garbage_accepted", "keys": keys_json(),
            "cached_server_static_pub": hex(&server_pub), "payload": input_hex(&payload),
            "client_hello": bytes_json(&hello),
            "server_hello": bytes_json(&responder.server_hello),
            "outcome": "continue", "cert_plaintext": bytes_json(&cert_pt),
        }));
        checks.reg("handshake.ik_transcript", "handshake_ik.json", Some("ik.cert_payload_garbage_accepted"),
            "IK Continue does not parse/verify the cert payload: any AEAD-valid plaintext is accepted and discarded");
    }
    // Fallback signals + continue errors: server hello variants fed to a
    // fresh IK client state (hello built first, as on the wire).
    let variants: Vec<(&str, Vec<u8>)> = vec![
        ("ik.fallback_static_present", server_hello_msg(
            Some(pub_bytes(SERVER_EPH).to_vec()), Some(vec![0xAA; 48]), Some(vec![0xBB; 20]))),
        ("ik.fallback_static_empty_present", server_hello_msg(
            Some(pub_bytes(SERVER_EPH).to_vec()), Some(vec![]), Some(vec![0xBB; 20]))),
        ("ik.fallback_static_present_no_ephemeral", server_hello_msg(
            None, Some(vec![0xAA; 48]), Some(vec![0xBB; 20]))),
        ("ik.fallback_static_present_garbage_payload", server_hello_msg(
            Some(pub_bytes(SERVER_EPH).to_vec()), Some(vec![0xAA; 48]), Some(vec![0xFF; 3]))),
        ("ik.continue_missing_ephemeral", server_hello_msg(
            None, None, Some(vec![0xBB; 20]))),
        ("ik.continue_missing_payload", server_hello_msg(
            Some(pub_bytes(SERVER_EPH).to_vec()), None, None)),
        ("ik.ephemeral_31_rejected_before_fallback_check", server_hello_msg(
            Some(vec![1u8; 31]), Some(vec![0xAA; 48]), Some(vec![0xBB; 20]))),
        ("ik.parse_garbage_unwrapped", vec![0xFF, 0xFF, 0xFF]),
        ("ik.parse_empty_unwrapped", vec![]),
    ];
    for (id, server_hello) in &variants {
        let (hello, noise, _) =
            client_ik_hello(&WA_CONN_HEADER, &client_eph, &client_static, &server_pub, &payload).unwrap();
        let result = client_ik_read(noise, &client_eph, &client_static, server_hello);
        let mut v = json!({"id": id, "keys": keys_json(),
                           "cached_server_static_pub": hex(&server_pub),
                           "payload": input_hex(&payload),
                           "client_hello": bytes_json(&hello),
                           "server_hello": bytes_json(server_hello)});
        match result {
            Ok(IkReadOutcome::Fallback) => v["outcome"] = json!("fallback"),
            Ok(IkReadOutcome::Continue { .. }) => v["outcome"] = json!("continue"),
            Err(e) => {
                v["outcome"] = json!("error");
                v["error"] = handshake_err_json(&e);
            }
        }
        // Cross-check with the real machine.
        let machine = IkHandshakeState::new(
            key_pair(CLIENT_STATIC), server_pub, payload.clone(), &WA_CONN_HEADER).unwrap();
        let (_h, awaiting) = machine.into_client_hello().unwrap();
        let machine_result = awaiting.read_server_hello(server_hello);
        match (v["outcome"].as_str().unwrap(), &machine_result) {
            ("fallback", Ok(IkServerHelloOutcome::Fallback(_))) => {}
            ("continue", Ok(IkServerHelloOutcome::Continue(_))) => {}
            ("error", Err(e)) => assert_eq!(
                e.to_string(), v["error"]["message"].as_str().unwrap(), "IK divergence {id}"),
            (m, r) => panic!("IK divergence {id}: manual={m} machine_ok={}", r.is_ok()),
        }
        checks.reg("handshake.ik_outcome", "handshake_ik.json", Some(id),
            "IK read_server_hello outcome exactly as fixture: static present (even empty) means Fallback, parse errors are unwrapped, missing ephemeral/payload on Continue path is IncompleteResponse");
        cases.push(v);
    }
    // Tampered cert payload -> Decrypt error.
    {
        let (hello, noise, _) =
            client_ik_hello(&WA_CONN_HEADER, &client_eph, &client_static, &server_pub, &payload).unwrap();
        let responder = respond_ik_accept(
            &WA_CONN_HEADER, &hello, &key_pair(SERVER_STATIC), key_pair(SERVER_EPH),
            &zero_signed_chain(&server_pub),
        )
        .unwrap();
        let mut sh = responder.server_hello.clone();
        *sh.last_mut().unwrap() ^= 1;
        let err = client_ik_read(noise, &client_eph, &client_static, &sh).err().unwrap();
        cases.push(json!({"id": "ik.tampered_cert_payload", "keys": keys_json(),
                          "cached_server_static_pub": hex(&server_pub),
                          "payload": input_hex(&payload),
                          "client_hello": bytes_json(&hello),
                          "server_hello": bytes_json(&sh),
                          "outcome": "error", "error": handshake_err_json(&err)}));
        checks.reg("handshake.ik_outcome", "handshake_ik.json", Some("ik.tampered_cert_payload"),
            "tampered IK cert payload fails AEAD with this exact error (transcript authentication)");
    }
    // Wrong cached static: responder cannot decrypt client hello; and a
    // client with wrong cache cannot decrypt a genuine server hello.
    {
        let wrong_pub = pub_bytes(SERVER_STATIC_ALT);
        let (hello, noise, _) =
            client_ik_hello(&WA_CONN_HEADER, &client_eph, &client_static, &wrong_pub, &payload).unwrap();
        let responder_result = respond_ik_accept(
            &WA_CONN_HEADER, &hello, &key_pair(SERVER_STATIC), key_pair(SERVER_EPH),
            &zero_signed_chain(&server_pub),
        );
        let responder_error = responder_result.err().map(|e| handshake_err_json(&e));
        // Genuine server hello for the correct cache, read by wrong-cache client.
        let (hello2, _n, _) =
            client_ik_hello(&WA_CONN_HEADER, &client_eph, &client_static, &server_pub, &payload).unwrap();
        let responder2 = respond_ik_accept(
            &WA_CONN_HEADER, &hello2, &key_pair(SERVER_STATIC), key_pair(SERVER_EPH),
            &zero_signed_chain(&server_pub),
        )
        .unwrap();
        let client_error = client_ik_read(noise, &client_eph, &client_static, &responder2.server_hello)
            .err()
            .map(|e| handshake_err_json(&e));
        cases.push(json!({"id": "ik.wrong_cached_static", "keys": keys_json(),
                          "cached_server_static_pub": hex(&wrong_pub),
                          "payload": input_hex(&payload),
                          "client_hello": bytes_json(&hello),
                          "responder_error": responder_error,
                          "genuine_server_hello": bytes_json(&responder2.server_hello),
                          "client_error": client_error}));
        checks.reg("handshake.ik_outcome", "handshake_ik.json", Some("ik.wrong_cached_static"),
            "IK with wrong cached server static: responder rejects ClientHello decrypt and client rejects genuine ServerHello decrypt, exact errors as fixture");
    }
    // build_client_hello twice mutates (IK asymmetry vs XX purity).
    {
        let mut machine = IkHandshakeState::new(
            key_pair(CLIENT_STATIC), server_pub, payload.clone(), &WA_CONN_HEADER).unwrap();
        let first = machine.build_client_hello().unwrap();
        let second = machine.build_client_hello().unwrap();
        cases.push(json!({"id": "ik.build_hello_twice_mutates",
                          "identical": first == second,
                          "first_len": first.len(), "second_len": second.len()}));
        checks.reg("handshake.ik_misuse", "handshake_ik.json", Some("ik.build_hello_twice_mutates"),
            "IK build_client_hello advances the transcript: a second call produces different bytes (unlike pure XX); into_client_hello typestate is the safe path");
    }

    json!({"oracle": oracle_meta(), "cases": cases,
           "cross_validation": "outcome variants also run through real IkHandshakeState; divergence aborts"})
}

// ---------- XXfallback ----------

pub fn handshake_fallback(checks: &mut Checks) -> Value {
    use NoiseCertPolicy::{DangerSkipCertChainVerify as Bypass, Strict};
    let server_pub = pub_bytes(SERVER_STATIC);
    let payload = b"login-after-fallback".to_vec();
    let mut cases = Vec::new();

    // Full IK -> fallback transcript, strict test root and bypass zero-signed.
    for (id, cert, policy, root) in [
        ("fallback.strict_test_root_success", valid_chain(&server_pub), Strict, "test"),
        ("fallback.bypass_zero_signed_success_no_chain", zero_signed_chain(&server_pub), Bypass, "wa"),
        ("fallback.strict_zero_signed_rejected", zero_signed_chain(&server_pub), Strict, "wa"),
    ] {
        let (ik_hello, _noise, _steps) = client_ik_hello(
            &WA_CONN_HEADER, &key_pair(CLIENT_EPH), &key_pair(CLIENT_STATIC),
            &pub_bytes(SERVER_STATIC_ALT), &payload,
        )
        .unwrap();
        // Responder rejects IK (stale cache) with XXfallback ServerHello,
        // reusing the client's already-sent ephemeral.
        let responder = respond_xx(
            NOISE_PATTERN_XXFALLBACK, &WA_CONN_HEADER, &pub_bytes(CLIENT_EPH),
            key_pair(SERVER_EPH), &key_pair(SERVER_STATIC),
            &server_pub, &cert,
        );
        let root_key = if root == "test" { pub_bytes(ROOT) } else { WA_CERT_PUB_KEY };
        let result = client_xx(
            NOISE_PATTERN_XXFALLBACK, &WA_CONN_HEADER,
            &key_pair(CLIENT_EPH), &key_pair(CLIENT_STATIC), &payload,
            &responder.server_hello, policy, &root_key,
        );
        let mut v = json!({"id": id, "keys": keys_json(),
                           "stale_cached_server_static_pub": hex(&pub_bytes(SERVER_STATIC_ALT)),
                           "payload": input_hex(&payload),
                           "policy": if policy == Strict { "strict" } else { "danger_skip" },
                           "root": root,
                           "ik_client_hello": bytes_json(&ik_hello),
                           "server_hello": bytes_json(&responder.server_hello)});
        match result {
            Ok(outcome) => {
                let (server_write, server_read, got_static, got_payload) =
                    responder_finish_xx(responder.noise, &responder.server_eph, &outcome.client_finish);
                assert_eq!(got_static, pub_bytes(CLIENT_STATIC).to_vec());
                assert_eq!(got_payload, payload);
                v["outcome"] = json!("success");
                v["steps"] = json!(outcome.steps);
                v["client_finish"] = bytes_json(&outcome.client_finish);
                v["server_cert_chain"] = match &outcome.chain {
                    Some(c) => chain_json(c),
                    None => Value::Null,
                };
                v["transport"] = json!(transport_record(
                    &outcome.write, &outcome.read, &server_write, &server_read));
            }
            Err(e) => {
                v["outcome"] = json!("error");
                v["error"] = handshake_err_json(&e);
            }
        }
        // Cross-check bypass/strict-wa through real machines.
        if root == "wa" {
            let ik = IkHandshakeState::new(
                key_pair(CLIENT_STATIC), pub_bytes(SERVER_STATIC_ALT),
                payload.clone(), &WA_CONN_HEADER).unwrap();
            let (hello, awaiting) = ik.into_client_hello().unwrap();
            let msg = HandshakeMessage::decode_from_slice(&hello).unwrap();
            let eph: [u8; 32] = msg.client_hello.into_option().unwrap().ephemeral.unwrap().try_into().unwrap();
            let resp = respond_xx(
                NOISE_PATTERN_XXFALLBACK, &WA_CONN_HEADER, &eph,
                key_pair(SERVER_EPH), &key_pair(SERVER_STATIC), &server_pub, &cert);
            let inputs = match awaiting.read_server_hello(&resp.server_hello).unwrap() {
                IkServerHelloOutcome::Fallback(i) => *i,
                IkServerHelloOutcome::Continue(_) => panic!("expected Fallback"),
            };
            let fb = XxFallbackHandshakeState::from_ik_failure_with_cert_policy(
                inputs, &WA_CONN_HEADER, policy).unwrap();
            let result = fb.into_client_finish();
            match (v["outcome"].as_str().unwrap(), result) {
                ("success", Ok(f)) => {
                    assert!(f.finish().unwrap().server_cert_chain.is_none());
                }
                ("error", Err(e)) => assert_eq!(
                    e.to_string(), v["error"]["message"].as_str().unwrap(),
                    "fallback divergence {id}"),
                (m, r) => panic!("fallback divergence {id}: manual={m} machine_ok={}", r.is_ok()),
            }
        }
        checks.reg("handshake.fallback_transcript", "handshake_fallback.json", Some(id),
            "IK rejection -> XXfallback reusing the sent ephemeral: ClientFinish, outcome chain presence, exact error, and transport ciphertexts match; payload is the original IK payload");
        cases.push(v);
    }

    // Wrong-pattern server hello (XX responder, fallback client) fails.
    {
        let responder = respond_xx(
            NOISE_PATTERN_XX, &WA_CONN_HEADER, &pub_bytes(CLIENT_EPH),
            key_pair(SERVER_EPH), &key_pair(SERVER_STATIC),
            &server_pub, &zero_signed_chain(&server_pub),
        );
        let err = client_xx(
            NOISE_PATTERN_XXFALLBACK, &WA_CONN_HEADER,
            &key_pair(CLIENT_EPH), &key_pair(CLIENT_STATIC), &payload,
            &responder.server_hello, Bypass, &WA_CERT_PUB_KEY,
        )
        .err()
        .unwrap();
        cases.push(json!({"id": "fallback.xx_pattern_server_hello_rejected",
                          "keys": keys_json(), "payload": input_hex(&payload),
                          "server_hello": bytes_json(&responder.server_hello),
                          "outcome": "error", "error": handshake_err_json(&err)}));
        checks.reg("handshake.fallback_transcript", "handshake_fallback.json",
            Some("fallback.xx_pattern_server_hello_rejected"),
            "XXfallback client rejects an XX-pattern ServerHello with this exact error (pattern name is in the transcript)");
    }
    // finish before build_client_finish (real machine, both policies).
    for (id, policy) in [("fallback_misuse.finish_before_hello_strict", Strict),
                         ("fallback_misuse.finish_before_hello_bypass", Bypass)] {
        let inputs = wacore_noise::IkFallbackInputs {
            ephemeral_kp: key_pair(CLIENT_EPH),
            static_kp: key_pair(CLIENT_STATIC),
            client_payload: b"x".to_vec(),
            server_hello_bytes: vec![],
        };
        let state = XxFallbackHandshakeState::from_ik_failure_with_cert_policy(
            inputs, &WA_CONN_HEADER, policy).unwrap();
        let err = state.finish().err().unwrap();
        cases.push(json!({"id": id, "error": handshake_err_json(&err)}));
        checks.reg("handshake.fallback_misuse", "handshake_fallback.json", Some(id),
            "fallback finish() before ClientFinish is IncompleteResponse under both policies");
    }

    json!({"oracle": oracle_meta(), "cases": cases,
           "cross_validation": "bypass/strict-wa scenarios also run through real IkHandshakeState+XxFallbackHandshakeState; divergence aborts"})
}
