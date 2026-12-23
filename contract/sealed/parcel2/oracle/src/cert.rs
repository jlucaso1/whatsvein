//! Cert-chain verification matrix.
//!
//! The WA root private key is unknown, so strict *success* cannot be produced
//! under WA_CERT_PUB_KEY. Cases therefore run against a test root through a
//! replication of verify_chain built only from public oracle primitives
//! (waproto decode + PublicKey::verify_signature), with the root key and
//! policy as parameters — exactly the candidate API the PUBLIC_SPEC mandates.
//! Cross-validation, aborting on any divergence:
//! 1. every case is also run through the replication with root=WA_CERT_PUB_KEY
//!    and compared to the real HandshakeUtils::verify_server_cert (error code
//!    and full message, or success — impossible but checked);
//! 2. selected bypass/strict cases are driven through the real
//!    XxHandshakeState with a crafted responder (see handshake.rs).
use crate::*;
use serde_json::{json, Value};
use wacore_libsignal::protocol::PublicKey;
use wacore_noise::{HandshakeError, HandshakeUtils, NoiseCertPolicy, VerifiedServerCertChain, WA_CERT_PUB_KEY};
use waproto::protobuf::{Message, MessageField};
use waproto::whatsapp::{self as wa, cert_chain::noise_certificate};

pub struct DetailsSpec {
    pub serial: Option<u32>,
    pub issuer_serial: Option<u32>,
    pub key: Option<Vec<u8>>,
    pub not_before: Option<u64>,
    pub not_after: Option<u64>,
}

pub fn details_bytes(spec: &DetailsSpec) -> Vec<u8> {
    let mut proto = noise_certificate::Details::default();
    proto.serial = spec.serial;
    proto.issuer_serial = spec.issuer_serial;
    proto.key = spec.key.clone();
    proto.not_before = spec.not_before;
    proto.not_after = spec.not_after;
    proto.encode_to_vec()
}

pub fn chain_bytes(
    leaf: Option<(Option<Vec<u8>>, Option<Vec<u8>>)>,
    intermediate: Option<(Option<Vec<u8>>, Option<Vec<u8>>)>,
) -> Vec<u8> {
    let mut chain = wa::CertChain::default();
    if let Some((details, signature)) = leaf {
        chain.leaf = MessageField::some({
            let mut proto = wa::cert_chain::NoiseCertificate::default();
            proto.details = details;
            proto.signature = signature;
            proto
        });
    }
    if let Some((details, signature)) = intermediate {
        chain.intermediate = MessageField::some({
            let mut proto = wa::cert_chain::NoiseCertificate::default();
            proto.details = details;
            proto.signature = signature;
            proto
        });
    }
    chain.encode_to_vec()
}

/// The standard valid test-root chain for a server static public key.
pub fn valid_chain(server_static_pub: &[u8; 32]) -> Vec<u8> {
    let intermediate_details = details_bytes(&DetailsSpec {
        serial: Some(1),
        issuer_serial: Some(0),
        key: Some(pub_bytes(INTERMEDIATE).to_vec()),
        not_before: Some(1_700_000_000),
        not_after: Some(1_900_000_000),
    });
    let leaf_details = details_bytes(&DetailsSpec {
        serial: Some(2),
        issuer_serial: Some(1),
        key: Some(server_static_pub.to_vec()),
        not_before: Some(1_700_000_500),
        not_after: Some(1_899_999_500),
    });
    chain_bytes(
        Some((Some(leaf_details.clone()), Some(sign_with(INTERMEDIATE, &leaf_details).to_vec()))),
        Some((
            Some(intermediate_details.clone()),
            Some(sign_with(ROOT, &intermediate_details).to_vec()),
        )),
    )
}

/// Zero-signed chain exactly as the oracle test fixture builds it.
pub fn zero_signed_chain(server_static_pub: &[u8; 32]) -> Vec<u8> {
    wacore_noise::test_util::build_cert_chain_bytes(server_static_pub)
}

fn verify_cert_step(
    issuer_key: &[u8; 32],
    details: &[u8],
    signature: Option<&Vec<u8>>,
    label: &'static str,
    cert_policy: NoiseCertPolicy,
) -> Result<(), HandshakeError> {
    if cert_policy.skip_signature_check() {
        return Ok(());
    }
    let signature = signature
        .ok_or_else(|| HandshakeError::CertVerification(format!("Missing {label} signature")))?;
    let pk = PublicKey::from_djb_public_key_bytes(issuer_key).map_err(|_| {
        HandshakeError::CertVerification(format!("Invalid {label} issuer key (not Djb/Curve25519)"))
    })?;
    if pk.verify_signature(details, signature) {
        Ok(())
    } else {
        Err(HandshakeError::CertVerification(format!(
            "{label} signature failed XEdDSA verify"
        )))
    }
}

pub enum ChainAcceptance {
    Trusted(VerifiedServerCertChain),
    Untrusted,
}

/// Line-by-line replication of the oracle's private verify_chain, with the
/// root key parameterized. Cross-validated in cert_chain() below.
pub fn verify_chain_replica(
    cert_decrypted: &[u8],
    static_decrypted: &[u8; 32],
    cert_policy: NoiseCertPolicy,
    root_key: &[u8; 32],
) -> Result<ChainAcceptance, HandshakeError> {
    let cert_chain = waproto::codec::cert_chain_decode(cert_decrypted)?;
    let intermediate = cert_chain
        .intermediate
        .into_option()
        .ok_or_else(|| HandshakeError::CertVerification("Missing intermediate cert".into()))?;
    let leaf = cert_chain
        .leaf
        .into_option()
        .ok_or_else(|| HandshakeError::CertVerification("Missing leaf cert".into()))?;
    let intermediate_details_bytes = intermediate.details.as_ref().ok_or_else(|| {
        HandshakeError::CertVerification("Missing intermediate details".into())
    })?;
    let intermediate_details =
        waproto::codec::noise_certificate_details_decode(intermediate_details_bytes)?;
    let issuer_serial = intermediate_details.issuer_serial.unwrap_or(0);
    if i64::from(issuer_serial) != 0 {
        return Err(HandshakeError::CertVerification(format!(
            "Unexpected intermediate issuer serial: got {issuer_serial}, expected 0",
        )));
    }
    let intermediate_pk_bytes = intermediate_details.key.as_deref().unwrap_or(&[]);
    if intermediate_pk_bytes.is_empty() {
        return Err(HandshakeError::CertVerification(
            "Intermediate details missing key".into(),
        ));
    }
    let intermediate_key: [u8; 32] = intermediate_pk_bytes.try_into().map_err(|_| {
        HandshakeError::CertVerification("Intermediate details key is not 32 bytes".into())
    })?;
    verify_cert_step(
        root_key,
        intermediate_details_bytes,
        intermediate.signature.as_ref(),
        "intermediate",
        cert_policy,
    )?;
    let leaf_details_bytes = leaf
        .details
        .as_ref()
        .ok_or_else(|| HandshakeError::CertVerification("Missing leaf details".into()))?;
    let leaf_details = waproto::codec::noise_certificate_details_decode(leaf_details_bytes)?;
    if leaf_details.issuer_serial != intermediate_details.serial {
        return Err(HandshakeError::CertVerification(format!(
            "Leaf issuer serial mismatch: got {:?}, expected {:?}",
            leaf_details.issuer_serial, intermediate_details.serial
        )));
    }
    if leaf_details.key.as_deref().unwrap_or(&[]) != static_decrypted {
        return Err(HandshakeError::CertVerification(
            "Cert key does not match decrypted static key".into(),
        ));
    }
    verify_cert_step(
        &intermediate_key,
        leaf_details_bytes,
        leaf.signature.as_ref(),
        "leaf",
        cert_policy,
    )?;
    let chain = VerifiedServerCertChain {
        intermediate_key,
        intermediate_not_before: intermediate_details.not_before.unwrap_or(0) as i64,
        intermediate_not_after: intermediate_details.not_after.unwrap_or(0) as i64,
        leaf_key: *static_decrypted,
        leaf_not_before: leaf_details.not_before.unwrap_or(0) as i64,
        leaf_not_after: leaf_details.not_after.unwrap_or(0) as i64,
    };
    if cert_policy.skip_signature_check() {
        Ok(ChainAcceptance::Untrusted)
    } else {
        Ok(ChainAcceptance::Trusted(chain))
    }
}

pub fn chain_json(c: &VerifiedServerCertChain) -> Value {
    json!({"intermediate_key": hex(&c.intermediate_key),
           "intermediate_not_before": c.intermediate_not_before,
           "intermediate_not_after": c.intermediate_not_after,
           "leaf_key": hex(&c.leaf_key),
           "leaf_not_before": c.leaf_not_before,
           "leaf_not_after": c.leaf_not_after})
}

struct CaseSpec {
    id: &'static str,
    chain: Vec<u8>,
    static_pub: [u8; 32],
    policy: NoiseCertPolicy,
    root: &'static str, // "test" or "wa"
}

pub fn cert_chain(checks: &mut Checks) -> Value {
    let server_pub = pub_bytes(SERVER_STATIC);
    let test_root = pub_bytes(ROOT);
    let int_details = |serial, issuer, key: Option<Vec<u8>>, nb, na| {
        details_bytes(&DetailsSpec {
            serial,
            issuer_serial: issuer,
            key,
            not_before: nb,
            not_after: na,
        })
    };
    let std_int = int_details(
        Some(1),
        Some(0),
        Some(pub_bytes(INTERMEDIATE).to_vec()),
        Some(1_700_000_000),
        Some(1_900_000_000),
    );
    let std_leaf = int_details(
        Some(2),
        Some(1),
        Some(server_pub.to_vec()),
        Some(1_700_000_500),
        Some(1_899_999_500),
    );
    let sig_int = sign_with(ROOT, &std_int).to_vec();
    let sig_leaf = sign_with(INTERMEDIATE, &std_leaf).to_vec();
    let full = |leaf_d: Vec<u8>, leaf_s: Option<Vec<u8>>, int_d: Vec<u8>, int_s: Option<Vec<u8>>| {
        chain_bytes(Some((Some(leaf_d), leaf_s)), Some((Some(int_d), int_s)))
    };

    let mut specs: Vec<CaseSpec> = Vec::new();
    let mut push = |id, chain, policy, root| {
        specs.push(CaseSpec { id, chain, static_pub: server_pub, policy, root });
    };
    use NoiseCertPolicy::{DangerSkipCertChainVerify as Bypass, Strict};
    push("cert.valid_strict_test_root", valid_chain(&server_pub), Strict, "test");
    push("cert.valid_bypass_untrusted", valid_chain(&server_pub), Bypass, "test");
    push("cert.valid_chain_under_wa_root_rejected", valid_chain(&server_pub), Strict, "wa");
    push("cert.zero_signed_strict", zero_signed_chain(&server_pub), Strict, "wa");
    push("cert.zero_signed_bypass", zero_signed_chain(&server_pub), Bypass, "wa");
    push("cert.missing_intermediate", chain_bytes(Some((Some(std_leaf.clone()), Some(sig_leaf.clone()))), None), Strict, "test");
    push("cert.missing_leaf", chain_bytes(None, Some((Some(std_int.clone()), Some(sig_int.clone())))), Strict, "test");
    push("cert.empty_chain_bytes", vec![], Strict, "test");
    push("cert.garbage_chain_bytes", vec![0xFF, 0xFF, 0xFF], Strict, "test");
    push("cert.missing_intermediate_details", chain_bytes(
        Some((Some(std_leaf.clone()), Some(sig_leaf.clone()))),
        Some((None, Some(sig_int.clone())))), Strict, "test");
    push("cert.missing_leaf_details", chain_bytes(
        Some((None, Some(sig_leaf.clone()))),
        Some((Some(std_int.clone()), Some(sig_int.clone())))), Strict, "test");
    push("cert.missing_intermediate_signature_strict", full(std_leaf.clone(), Some(sig_leaf.clone()), std_int.clone(), None), Strict, "test");
    push("cert.missing_intermediate_signature_bypass", full(std_leaf.clone(), Some(sig_leaf.clone()), std_int.clone(), None), Bypass, "test");
    push("cert.missing_leaf_signature_strict", full(std_leaf.clone(), None, std_int.clone(), Some(sig_int.clone())), Strict, "test");
    push("cert.missing_leaf_signature_bypass", full(std_leaf.clone(), None, std_int.clone(), Some(sig_int.clone())), Bypass, "test");
    push("cert.intermediate_issuer_serial_7", {
        let d = int_details(Some(1), Some(7), Some(pub_bytes(INTERMEDIATE).to_vec()), Some(1), Some(2));
        full(std_leaf.clone(), Some(sig_leaf.clone()), d.clone(), Some(sign_with(ROOT, &d).to_vec()))
    }, Strict, "test");
    push("cert.intermediate_issuer_serial_absent", {
        let d = int_details(Some(1), None, Some(pub_bytes(INTERMEDIATE).to_vec()), Some(1_700_000_000), Some(1_900_000_000));
        full(std_leaf.clone(), Some(sig_leaf.clone()), d.clone(), Some(sign_with(ROOT, &d).to_vec()))
    }, Strict, "test");
    push("cert.leaf_issuer_mismatch", {
        let d = int_details(Some(2), Some(9), Some(server_pub.to_vec()), Some(1), Some(2));
        full(d.clone(), Some(sign_with(INTERMEDIATE, &d).to_vec()), std_int.clone(), Some(sig_int.clone()))
    }, Strict, "test");
    push("cert.leaf_issuer_absent_vs_serial_1", {
        let d = int_details(Some(2), None, Some(server_pub.to_vec()), Some(1), Some(2));
        full(d.clone(), Some(sign_with(INTERMEDIATE, &d).to_vec()), std_int.clone(), Some(sig_int.clone()))
    }, Strict, "test");
    push("cert.serials_both_absent", {
        let i = int_details(None, Some(0), Some(pub_bytes(INTERMEDIATE).to_vec()), Some(1_700_000_000), Some(1_900_000_000));
        let l = int_details(Some(2), None, Some(server_pub.to_vec()), Some(1_700_000_500), Some(1_899_999_500));
        full(l.clone(), Some(sign_with(INTERMEDIATE, &l).to_vec()), i.clone(), Some(sign_with(ROOT, &i).to_vec()))
    }, Strict, "test");
    push("cert.intermediate_key_absent", {
        let d = int_details(Some(1), Some(0), None, Some(1), Some(2));
        full(std_leaf.clone(), Some(sig_leaf.clone()), d.clone(), Some(sign_with(ROOT, &d).to_vec()))
    }, Strict, "test");
    push("cert.intermediate_key_empty", {
        let d = int_details(Some(1), Some(0), Some(vec![]), Some(1), Some(2));
        full(std_leaf.clone(), Some(sig_leaf.clone()), d.clone(), Some(sign_with(ROOT, &d).to_vec()))
    }, Strict, "test");
    push("cert.intermediate_key_31", {
        let d = int_details(Some(1), Some(0), Some(vec![7u8; 31]), Some(1), Some(2));
        full(std_leaf.clone(), Some(sig_leaf.clone()), d.clone(), Some(sign_with(ROOT, &d).to_vec()))
    }, Strict, "test");
    push("cert.intermediate_key_33", {
        let d = int_details(Some(1), Some(0), Some(vec![7u8; 33]), Some(1), Some(2));
        full(std_leaf.clone(), Some(sig_leaf.clone()), d.clone(), Some(sign_with(ROOT, &d).to_vec()))
    }, Strict, "test");
    push("cert.leaf_key_mismatch", {
        let d = int_details(Some(2), Some(1), Some(pub_bytes(SERVER_STATIC_ALT).to_vec()), Some(1), Some(2));
        full(d.clone(), Some(sign_with(INTERMEDIATE, &d).to_vec()), std_int.clone(), Some(sig_int.clone()))
    }, Strict, "test");
    push("cert.leaf_key_absent", {
        let d = int_details(Some(2), Some(1), None, Some(1), Some(2));
        full(d.clone(), Some(sign_with(INTERMEDIATE, &d).to_vec()), std_int.clone(), Some(sig_int.clone()))
    }, Strict, "test");
    push("cert.leaf_key_31", {
        let d = int_details(Some(2), Some(1), Some(server_pub[..31].to_vec()), Some(1), Some(2));
        full(d.clone(), Some(sign_with(INTERMEDIATE, &d).to_vec()), std_int.clone(), Some(sig_int.clone()))
    }, Strict, "test");
    push("cert.intermediate_details_garbage", full(std_leaf.clone(), Some(sig_leaf.clone()), vec![0xFF, 0xFF], Some(sig_int.clone())), Strict, "test");
    push("cert.leaf_details_garbage", full(vec![0xFF, 0xFF], Some(sig_leaf.clone()), std_int.clone(), Some(sig_int.clone())), Strict, "test");
    push("cert.intermediate_sig_wrong_key", full(std_leaf.clone(), Some(sig_leaf.clone()), std_int.clone(), Some(sign_with(INTERMEDIATE, &std_int).to_vec())), Strict, "test");
    push("cert.leaf_sig_wrong_key", full(std_leaf.clone(), Some(sign_with(ROOT, &std_leaf).to_vec()), std_int.clone(), Some(sig_int.clone())), Strict, "test");
    push("cert.intermediate_sig_len_63", full(std_leaf.clone(), Some(sig_leaf.clone()), std_int.clone(), Some(sig_int[..63].to_vec())), Strict, "test");
    push("cert.leaf_sig_len_65", {
        let mut s = sig_leaf.clone();
        s.push(0);
        full(std_leaf.clone(), Some(s), std_int.clone(), Some(sig_int.clone()))
    }, Strict, "test");
    push("cert.expired_still_verifies", {
        let i = int_details(Some(1), Some(0), Some(pub_bytes(INTERMEDIATE).to_vec()), Some(100), Some(200));
        let l = int_details(Some(2), Some(1), Some(server_pub.to_vec()), Some(100), Some(200));
        full(l.clone(), Some(sign_with(INTERMEDIATE, &l).to_vec()), i.clone(), Some(sign_with(ROOT, &i).to_vec()))
    }, Strict, "test");
    push("cert.validity_absent_becomes_zero", {
        let i = int_details(Some(1), Some(0), Some(pub_bytes(INTERMEDIATE).to_vec()), None, None);
        let l = int_details(Some(2), Some(1), Some(server_pub.to_vec()), None, None);
        full(l.clone(), Some(sign_with(INTERMEDIATE, &l).to_vec()), i.clone(), Some(sign_with(ROOT, &i).to_vec()))
    }, Strict, "test");
    push("cert.validity_u64_wrap", {
        let i = int_details(Some(1), Some(0), Some(pub_bytes(INTERMEDIATE).to_vec()), Some(u64::MAX), Some(1 << 63));
        let l = int_details(Some(2), Some(1), Some(server_pub.to_vec()), Some(u64::MAX - 4), Some(1 << 63));
        full(l.clone(), Some(sign_with(INTERMEDIATE, &l).to_vec()), i.clone(), Some(sign_with(ROOT, &i).to_vec()))
    }, Strict, "test");
    push("cert.unknown_fields_ignored", {
        let mut chain = valid_chain(&server_pub);
        chain.extend_from_slice(&[0x38, 0x01]); // field 7 varint 1
        chain
    }, Strict, "test");
    push("cert.duplicate_leaf_last_wins", {
        let bad_leaf = int_details(Some(2), Some(1), Some(pub_bytes(SERVER_STATIC_ALT).to_vec()), Some(1), Some(2));
        let mut chain = chain_bytes(
            Some((Some(bad_leaf), Some(vec![0u8; 64]))),
            Some((Some(std_int.clone()), Some(sig_int.clone()))),
        );
        let good = chain_bytes(Some((Some(std_leaf.clone()), Some(sig_leaf.clone()))), None);
        chain.extend_from_slice(&good);
        chain
    }, Strict, "test");
    push("cert.intermediate_key_small_order_leaf_sig_fails", {
        let i = int_details(Some(1), Some(0), Some(vec![0u8; 32]), Some(1_700_000_000), Some(1_900_000_000));
        full(std_leaf.clone(), Some(sig_leaf.clone()), i.clone(), Some(sign_with(ROOT, &i).to_vec()))
    }, Strict, "test");
    // Static mismatch at the API level (chain valid, wrong static argument).
    specs.push(CaseSpec {
        id: "cert.static_argument_mismatch",
        chain: valid_chain(&server_pub),
        static_pub: pub_bytes(SERVER_STATIC_ALT),
        policy: Strict,
        root: "test",
    });
    // Policy surface.
    let policy_case = json!({
        "id": "cert.policy_surface",
        "default": format!("{:?}", NoiseCertPolicy::default()),
        "strict": {"skip_signature_check": Strict.skip_signature_check(),
                   "reuse_cached_chain": Strict.reuse_cached_chain()},
        "bypass": {"skip_signature_check": Bypass.skip_signature_check(),
                   "reuse_cached_chain": Bypass.reuse_cached_chain()},
        "wa_cert_pub_key": hex(&WA_CERT_PUB_KEY),
    });

    let mut cases: Vec<Value> = Vec::new();
    for spec in &specs {
        // Cross-validation 1: replica under WA root vs real oracle helper.
        let replica_wa = verify_chain_replica(&spec.chain, &spec.static_pub, Strict, &WA_CERT_PUB_KEY);
        let oracle = HandshakeUtils::verify_server_cert(&spec.chain, &spec.static_pub);
        match (&replica_wa, &oracle) {
            (Ok(ChainAcceptance::Trusted(a)), Ok(b)) => {
                assert_eq!(chain_json(a), chain_json(b), "replica/oracle divergence {}", spec.id);
            }
            (Err(a), Err(b)) => {
                assert_eq!(a.to_string(), b.to_string(), "replica/oracle divergence {}", spec.id);
                assert_eq!(
                    handshake_err_json(a)["code"], handshake_err_json(b)["code"],
                    "replica/oracle code divergence {}", spec.id
                );
            }
            _ => panic!("replica/oracle accept-reject divergence {}", spec.id),
        }

        let root_key = if spec.root == "test" { &test_root } else { &WA_CERT_PUB_KEY };
        let result = verify_chain_replica(&spec.chain, &spec.static_pub, spec.policy, root_key);
        let mut v = json!({"id": spec.id, "chain": input_hex(&spec.chain),
                           "static_pub": hex(&spec.static_pub),
                           "policy": if spec.policy == Strict { "strict" } else { "danger_skip" },
                           "root": spec.root,
                           "root_pub": hex(root_key)});
        match result {
            Ok(ChainAcceptance::Trusted(chain)) => {
                v["outcome"] = json!("trusted");
                v["verified_chain"] = chain_json(&chain);
            }
            Ok(ChainAcceptance::Untrusted) => {
                v["outcome"] = json!("untrusted_no_chain");
            }
            Err(e) => {
                v["outcome"] = json!("error");
                v["error"] = handshake_err_json(&e);
            }
        }
        checks.reg(
            "cert.verify_chain",
            "cert_chain.json",
            Some(spec.id),
            "verify_chain(chain, static_pub, policy, root) outcome exactly as fixture: trusted chain fields, untrusted-without-chain under bypass, or typed error with exact message; structural checks run under both policies, signatures only under strict",
        );
        cases.push(v);
    }
    checks.reg(
        "cert.policy",
        "cert_chain.json",
        Some("cert.policy_surface"),
        "NoiseCertPolicy default is Strict; skip/reuse matrix and WA_CERT_PUB_KEY constant exactly as fixture",
    );
    cases.push(policy_case);

    json!({"oracle": oracle_meta(), "cases": cases,
           "cross_validation": "every case: replica(root=WA_CERT_PUB_KEY, strict) compared to HandshakeUtils::verify_server_cert (code+message) in the extractor run; divergence aborts extraction"})
}
