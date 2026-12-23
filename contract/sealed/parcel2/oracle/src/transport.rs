//! Constants, transport counter discipline (FrameEncoder + pattern
//! selection), and the error taxonomy.
use crate::*;
use bytes::BytesMut;
use serde_json::{json, Value};
use std::error::Error as _;
use wacore::handshake::runner::{select_pattern, HandshakePattern, IK_FAILURE_THRESHOLD};
use wacore::socket::frame_encoder::FrameEncoder;
use wacore::store::device::{CachedNoiseCert, CachedServerCertChain, Device};
use wacore_binary::consts::{
    NOISE_PATTERN_IK, NOISE_PATTERN_XX, NOISE_PATTERN_XXFALLBACK, WA_CONN_HEADER, WA_MAGIC_VALUE,
};
use wacore_binary::jid::Jid;
use wacore_noise::framing::{FRAME_LENGTH_SIZE, FRAME_MAX_SIZE};
use wacore_noise::{
    EdgeRoutingError, HandshakeError, HandshakeUtils, NoiseCertPolicy, NoiseCipher, NoiseError, MAX_EDGE_ROUTING_LEN,
    WA_CERT_PUB_KEY,
};

pub fn constants(checks: &mut Checks) -> Value {
    let v = json!({
        "oracle": oracle_meta(),
        "noise_pattern_xx": {"text": NOISE_PATTERN_XX.trim_end_matches('\0'),
                             "bytes": hex(NOISE_PATTERN_XX.as_bytes()), "len": NOISE_PATTERN_XX.len()},
        "noise_pattern_ik": {"text": NOISE_PATTERN_IK.trim_end_matches('\0'),
                             "bytes": hex(NOISE_PATTERN_IK.as_bytes()), "len": NOISE_PATTERN_IK.len()},
        "noise_pattern_xxfallback": {"text": NOISE_PATTERN_XXFALLBACK,
                                     "bytes": hex(NOISE_PATTERN_XXFALLBACK.as_bytes()),
                                     "len": NOISE_PATTERN_XXFALLBACK.len()},
        "wa_conn_header": hex(&WA_CONN_HEADER),
        "wa_magic_value": WA_MAGIC_VALUE,
        "dict_version": WA_CONN_HEADER[3],
        "wa_cert_pub_key": hex(&WA_CERT_PUB_KEY),
        "frame_length_size": FRAME_LENGTH_SIZE,
        "frame_max_size": FRAME_MAX_SIZE,
        "max_edge_routing_len": MAX_EDGE_ROUTING_LEN,
        "ik_failure_threshold": IK_FAILURE_THRESHOLD,
        "aead_tag_len": 16,
        "noise_handshake_response_timeout_secs": 20,
    });
    checks.reg(
        "constants.table",
        "constants.json",
        None,
        "all constants exactly as fixture: XX/IK patterns zero-padded to 32, XXfallback 36 unpadded, WA header, WA cert root key, frame/edge limits, IK failure threshold",
    );
    v
}

pub fn transport_counters(checks: &mut Checks) -> Value {
    let mut cases: Vec<Value> = Vec::new();

    // FrameEncoder: consecutive frames, poison, append path equivalence is
    // covered by explicit-counter ciphertexts in transport_cipher.json.
    {
        let key = [42u8; 32];
        let mut encoder = FrameEncoder::new(NoiseCipher::new(&key).unwrap());
        let mut batch = BytesMut::new();
        let mut frames = Vec::new();
        for pt in [&[][..], b"hello", b"next", &pattern_bytes(1000)] {
            let before = batch.len();
            let written = encoder.encode_into(pt, &mut batch).unwrap();
            frames.push(json!({"plaintext": input_desc(pt), "written": written,
                               "frame": bytes_json(&batch[before..])}));
        }
        cases.push(json!({"id": "transport.frame_encoder_sequence",
                          "key": hex(&key), "frames": frames,
                          "batch": bytes_json(&batch),
                          "poisoned": encoder.is_poisoned()}));
        checks.reg("transport.frame_encoder", "transport_counters.json",
            Some("transport.frame_encoder_sequence"),
            "FrameEncoder encrypts consecutive frames with counters 0,1,2,... appended back-to-back; frame bytes and written counts match");
    }
    {
        let key = [42u8; 32];
        let mut encoder = FrameEncoder::new(NoiseCipher::new(&key).unwrap());
        let mut out = BytesMut::new();
        encoder.encode_into(b"one", &mut out).unwrap();
        let before = out.clone();
        encoder.poison();
        let err = encoder.encode_into(b"two", &mut out).err().unwrap();
        cases.push(json!({"id": "transport.frame_encoder_poisoned",
                          "key": hex(&key),
                          "out_before": bytes_json(&before),
                          "error_kind": format!("{:?}", err.kind()),
                          "error_display": err.to_string(),
                          "error_cause": err.cause().to_string(),
                          "is_transport_unavailable": err.is_transport_unavailable(),
                          "out_after": bytes_json(&out),
                          "poisoned": encoder.is_poisoned()}));
        checks.reg("transport.frame_encoder", "transport_counters.json",
            Some("transport.frame_encoder_poisoned"),
            "poisoned FrameEncoder refuses every later frame with Poisoned kind, writes nothing, counter does not advance; recovery is reconnect/rekey only");
    }
    {
        // Oversize plaintext through FrameEncoder: framing error kind.
        let key = [42u8; 32];
        let mut encoder = FrameEncoder::new(NoiseCipher::new(&key).unwrap());
        let mut out = BytesMut::from(&b"prior"[..]);
        let big = vec![0u8; FRAME_MAX_SIZE];
        let err = encoder.encode_into(&big, &mut out).err().unwrap();
        cases.push(json!({"id": "transport.frame_encoder_oversize",
                          "key": hex(&key), "plaintext_len": big.len(),
                          "error_kind": format!("{:?}", err.kind()),
                          "error_display": err.to_string(),
                          "out_after": bytes_json(&out)}));
        checks.reg("transport.frame_encoder", "transport_counters.json",
            Some("transport.frame_encoder_oversize"),
            "oversize plaintext (ciphertext would reach 2^24) is a Framing-kind error and prior staged bytes are preserved");
    }

    // select_pattern matrix, executed on the oracle runner function.
    let chain = |leaf_nb: i64, leaf_na: i64, int_nb: i64, int_na: i64, verified: bool| {
        CachedServerCertChain {
            intermediate: CachedNoiseCert {
                key: pub_bytes(INTERMEDIATE),
                not_before: int_nb,
                not_after: int_na,
            },
            leaf: CachedNoiseCert { key: [0xAA; 32], not_before: leaf_nb, not_after: leaf_na },
            signature_verified: verified,
        }
    };
    let valid = chain(1_700_000_500, 1_899_999_500, 1_700_000_000, 1_900_000_000, true);
    let matrix: Vec<(&str, bool, Option<CachedServerCertChain>, u32, i64, NoiseCertPolicy)> = vec![
        ("select.valid_cache_ik", true, Some(valid.clone()), 0, 1_800_000_000, NoiseCertPolicy::Strict),
        ("select.no_cache_xx", true, None, 0, 1_800_000_000, NoiseCertPolicy::Strict),
        ("select.unregistered_xx", false, Some(valid.clone()), 0, 1_800_000_000, NoiseCertPolicy::Strict),
        ("select.one_ik_failure_xx", true, Some(valid.clone()), 1, 1_800_000_000, NoiseCertPolicy::Strict),
        ("select.many_ik_failures_xx", true, Some(valid.clone()), 7, 1_800_000_000, NoiseCertPolicy::Strict),
        ("select.bypass_policy_ignores_cache", true, Some(valid.clone()), 0, 1_800_000_000, NoiseCertPolicy::DangerSkipCertChainVerify),
        ("select.unverified_cache_xx", true, Some(chain(1_700_000_500, 1_899_999_500, 1_700_000_000, 1_900_000_000, false)), 0, 1_800_000_000, NoiseCertPolicy::Strict),
        ("select.now_eq_leaf_not_before_ik", true, Some(valid.clone()), 0, 1_700_000_500, NoiseCertPolicy::Strict),
        ("select.now_before_leaf_not_before_xx", true, Some(valid.clone()), 0, 1_700_000_499, NoiseCertPolicy::Strict),
        ("select.now_eq_leaf_not_after_xx", true, Some(valid.clone()), 0, 1_899_999_500, NoiseCertPolicy::Strict),
        ("select.now_before_leaf_not_after_ik", true, Some(valid.clone()), 0, 1_899_999_499, NoiseCertPolicy::Strict),
        ("select.now_before_intermediate_not_before_xx", true, Some(valid.clone()), 0, 1_699_999_999, NoiseCertPolicy::Strict),
        ("select.now_eq_intermediate_not_after_xx", true, Some(chain(1_700_000_500, 1_950_000_000, 1_700_000_000, 1_900_000_000, true)), 0, 1_900_000_000, NoiseCertPolicy::Strict),
        ("select.expired_leaf_xx", true, Some(chain(1_700_000_500, 1_700_000_600, 1_700_000_000, 1_900_000_000, true)), 0, 1_800_000_000, NoiseCertPolicy::Strict),
        ("select.expired_intermediate_xx", true, Some(chain(1_700_000_500, 1_899_999_500, 1_700_000_000, 1_700_000_600, true)), 0, 1_800_000_000, NoiseCertPolicy::Strict),
        ("select.zero_windows_xx", true, Some(chain(0, 0, 0, 0, true)), 0, 1_800_000_000, NoiseCertPolicy::Strict),
    ];
    for (id, registered, cached, failures, now, policy) in &matrix {
        let mut device = Device::new();
        if *registered {
            device.pn = Some(Jid::pn("5511999999999"));
        }
        device.server_cert_chain = cached.clone();
        let pattern = select_pattern(&device, *failures, *now, *policy);
        let (name, key) = match pattern {
            HandshakePattern::Xx => ("xx", Value::Null),
            HandshakePattern::Ik(k) => ("ik", json!(hex(&k))),
        };
        cases.push(json!({"id": id, "registered": registered,
                          "cached_chain": cached.as_ref().map(|c| json!({
                              "leaf_key": hex(&c.leaf.key),
                              "leaf_not_before": c.leaf.not_before,
                              "leaf_not_after": c.leaf.not_after,
                              "intermediate_not_before": c.intermediate.not_before,
                              "intermediate_not_after": c.intermediate.not_after,
                              "signature_verified": c.signature_verified})),
                          "ik_failures": failures, "now_secs": now,
                          "policy": if *policy == NoiseCertPolicy::Strict { "strict" } else { "danger_skip" },
                          "pattern": name, "ik_server_static_pub": key}));
        checks.reg("transport.select_pattern", "transport_counters.json", Some(id),
            "select_pattern decision exactly as fixture: IK only when registered, failures < 1, verified cached chain, policy reuses cache, and now in [not_before, not_after) for both certs; IK carries leaf key");
    }

    json!({"oracle": oracle_meta(), "cases": cases,
           "note": "write/read counter exhaustion at u32::MAX and read-counter success-only increment are pinned by invariant.transport_counter_discipline + PUBLIC_SPEC (oracle counters are private; behavior taken from oracle tests exhausted_counter_preserves_prior_frames / decrypt_frame_errors_on_counter_exhaustion)"})
}

pub fn errors(checks: &mut Checks) -> Value {
    let mut cases: Vec<Value> = Vec::new();
    let mut add = |checks: &mut Checks, id: &str, v: Value| {
        checks.reg("errors.taxonomy", "errors.json", Some(id),
            "error variant display/debug/source exactly as fixture");
        let mut v = v;
        v["id"] = json!(id);
        cases.push(v);
    };

    // NoiseError variants (constructible directly; Encrypt/Decrypt wrap the
    // provider error).
    let cipher = NoiseCipher::new(&[0x42u8; 32]).unwrap();
    let decrypt_err = cipher
        .decrypt_in_place_with_counter(0, &mut vec![0u8; 20])
        .err()
        .unwrap();
    let noise_errors: Vec<(&str, NoiseError)> = vec![
        ("error.noise_invalid_pattern_length",
         NoiseError::InvalidPatternLength { expected: 32, got: 10 }),
        ("error.noise_decrypt", decrypt_err),
        ("error.noise_ciphertext_too_short", NoiseError::CiphertextTooShort),
        ("error.noise_hkdf_expand_failed", NoiseError::HkdfExpandFailed),
        ("error.noise_invalid_key_length",
         NoiseError::InvalidKeyLength { name: "server static", expected: 32, got: 31 }),
        ("error.noise_counter_exhausted", NoiseError::CounterExhausted),
        ("error.noise_frame_too_large",
         NoiseError::FrameTooLarge { max: FRAME_MAX_SIZE, got: FRAME_MAX_SIZE }),
    ];
    for (id, e) in &noise_errors {
        add(checks, id, json!({"family": "NoiseError", "error": noise_err_json(e),
                               "debug": format!("{e:?}"),
                               "source": e.source().map(|s| s.to_string())}));
    }
    // Encrypt variant via a failing provider is not reachable with the
    // default provider; construct from the provider error type directly.
    {
        use wacore_libsignal::crypto::CryptoProviderError;
        let e = NoiseError::Encrypt(CryptoProviderError::BackendFailed);
        add(checks, "error.noise_encrypt", json!({"family": "NoiseError",
            "error": noise_err_json(&e), "debug": format!("{e:?}"),
            "source": e.source().map(|s| s.to_string())}));
        for (id, pe) in [
            ("error.provider_auth_failed", CryptoProviderError::AuthFailed),
            ("error.provider_backend_failed", CryptoProviderError::BackendFailed),
        ] {
            add(checks, id, json!({"family": "CryptoProviderError",
                "display": pe.to_string(), "debug": format!("{pe:?}")}));
        }
    }

    // HandshakeError variants.
    let proto_err = HandshakeUtils::parse_server_hello_body(&[0xFF, 0xFF]).err().unwrap();
    let handshake_errors: Vec<(&str, HandshakeError)> = vec![
        ("error.handshake_proto_decode", proto_err),
        ("error.handshake_incomplete_response", HandshakeError::IncompleteResponse),
        ("error.handshake_crypto", HandshakeError::Crypto("invalid Curve25519 key encoding".into())),
        ("error.handshake_cert_verification",
         HandshakeError::CertVerification("Missing leaf cert".into())),
        ("error.handshake_invalid_length",
         HandshakeError::InvalidLength { name: "server ephemeral key".into(), expected: 32, got: 31 }),
        ("error.handshake_invalid_key_length", HandshakeError::InvalidKeyLength),
        ("error.handshake_noise", HandshakeError::Noise(NoiseError::CounterExhausted)),
    ];
    for (id, e) in &handshake_errors {
        add(checks, id, json!({"family": "HandshakeError", "error": handshake_err_json(e),
                               "debug": format!("{e:?}"),
                               "source": e.source().map(|s| s.to_string())}));
    }

    // Edge routing + socket send errors.
    let e = EdgeRoutingError::RoutingInfoTooLarge;
    add(checks, "error.edge_routing_too_large", json!({"family": "EdgeRoutingError",
        "display": e.to_string(), "debug": format!("{e:?}")}));
    {
        use wacore::socket::EncryptSendError;
        let poisoned = EncryptSendError::poisoned();
        add(checks, "error.send_poisoned", json!({"family": "EncryptSendError",
            "kind": format!("{:?}", poisoned.kind()),
            "display": poisoned.to_string(),
            "cause": poisoned.cause().to_string(),
            "is_transport_unavailable": poisoned.is_transport_unavailable()}));
        let framing = EncryptSendError::framing(NoiseError::FrameTooLarge {
            max: FRAME_MAX_SIZE, got: FRAME_MAX_SIZE });
        add(checks, "error.send_framing", json!({"family": "EncryptSendError",
            "kind": format!("{:?}", framing.kind()),
            "display": framing.to_string(),
            "cause": framing.cause().to_string(),
            "is_transport_unavailable": framing.is_transport_unavailable()}));
    }

    json!({"oracle": oracle_meta(), "cases": cases})
}
