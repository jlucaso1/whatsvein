//! Parcel-2 oracle extractor: Noise complete (XX/IK/XXfallback), cert chain
//! with XEdDSA, framing/edge routing, transport counters, pattern selection,
//! and the Curve25519/XEdDSA crypto glue the handshake depends on.
//! Every expected byte/value in the sealed fixtures is produced here by
//! executing the Rust oracle; inputs are designer-chosen, outputs are
//! oracle-observed, including asymmetries and bugs. Also emits checks.json
//! and checks.md (numbered, neutral format; see ../README.md).
//!
//! Two honesty notes (also in ../coverage.md):
//! - The WA cert root private key is unknown, so a *successful* strict chain
//!   cannot be produced under WA_CERT_PUB_KEY. Success cases use a test root
//!   and a line-by-line replication of verify_chain built only from public
//!   oracle primitives; the replication is cross-validated against the real
//!   oracle (verify_server_cert under the WA root, plus real handshake state
//!   machines under both policies) on every matrix case and the extractor
//!   aborts on any divergence.
//! - Handshake state machines generate ephemerals internally, so byte-exact
//!   transcripts drive NoiseHandshake manually with fixed keys, replicating
//!   the state-machine step order; the real state machines are cross-checked
//!   relationally (accept/reject, transport symmetry) in the same run.
mod cert;
mod crypto;
mod framing;
mod handshake;
mod state;
mod transport;

use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::collections::BTreeMap;
use wacore_libsignal::protocol::{KeyPair, PrivateKey, PublicKey};
use wacore_noise::{HandshakeError, NoiseError};

pub fn hex(b: &[u8]) -> String {
    b.iter().map(|x| format!("{x:02x}")).collect()
}
pub fn sha(b: &[u8]) -> String {
    hex(&Sha256::digest(b))
}

/// Byte string in fixture form: explicit hex when <=4096 bytes, otherwise
/// len+sha256+prefix/suffix (runner compares len+sha256; see README).
pub fn bytes_json(b: &[u8]) -> Value {
    if b.len() <= 4096 {
        json!({"hex": hex(b), "len": b.len(), "sha256": sha(b)})
    } else {
        json!({"len": b.len(), "sha256": sha(b),
               "prefix_hex": hex(&b[..64]), "suffix_hex": hex(&b[b.len()-64..])})
    }
}

/// Input bytes the runner must feed verbatim (hex always; large inputs use
/// repeat/pattern descriptors instead, see input_desc).
pub fn input_hex(b: &[u8]) -> Value {
    json!({"hex": hex(b), "len": b.len(), "sha256": sha(b)})
}

/// Input descriptor: hex when small, repeat/pattern descriptor when large.
pub fn input_desc(b: &[u8]) -> Value {
    if b.len() <= 4096 {
        input_hex(b)
    } else if b.iter().all(|&x| x == b[0]) {
        json!({"repeat": {"byte": b[0], "len": b.len()}, "sha256": sha(b)})
    } else {
        json!({"pattern": {"len": b.len(), "rule": "byte i = (i*31+7) mod 256"},
               "sha256": sha(b)})
    }
}

pub fn pattern_bytes(len: usize) -> Vec<u8> {
    (0..len).map(|i| (i as u8).wrapping_mul(31).wrapping_add(7)).collect()
}

/// Deterministic RNG feeding a fixed 64-byte randomness block (XEdDSA sign).
pub struct FixedRng(pub [u8; 64], pub usize);
impl rand::TryRng for FixedRng {
    type Error = std::convert::Infallible;
    fn try_next_u32(&mut self) -> Result<u32, Self::Error> {
        let mut b = [0u8; 4];
        self.try_fill_bytes(&mut b)?;
        Ok(u32::from_le_bytes(b))
    }
    fn try_next_u64(&mut self) -> Result<u64, Self::Error> {
        let mut b = [0u8; 8];
        self.try_fill_bytes(&mut b)?;
        Ok(u64::from_le_bytes(b))
    }
    fn try_fill_bytes(&mut self, dst: &mut [u8]) -> Result<(), Self::Error> {
        for d in dst.iter_mut() {
            *d = self.0[self.1 % 64];
            self.1 += 1;
        }
        Ok(())
    }
}
impl rand::TryCryptoRng for FixedRng {}

pub fn sign_randomness() -> [u8; 64] {
    let mut r = [0u8; 64];
    for (i, b) in r.iter_mut().enumerate() {
        *b = (i as u8).wrapping_mul(7).wrapping_add(1);
    }
    r
}

/// Fixed test keys (fictitious patterns, never use outside fixtures).
pub fn priv_key(byte: u8) -> PrivateKey {
    PrivateKey::deserialize(&[byte; 32]).unwrap()
}
pub fn key_pair(byte: u8) -> KeyPair {
    let private = priv_key(byte);
    let public = private.public_key().unwrap();
    KeyPair::new(public, private)
}
pub fn pub_bytes(byte: u8) -> [u8; 32] {
    *key_pair(byte).public_key.public_key_bytes()
}
pub const ROOT: u8 = 0xA1;
pub const INTERMEDIATE: u8 = 0xB2;
pub const SERVER_STATIC: u8 = 0xC3;
pub const SERVER_STATIC_ALT: u8 = 0xD4;
pub const CLIENT_STATIC: u8 = 0x11;
pub const CLIENT_EPH: u8 = 0x22;
pub const SERVER_EPH: u8 = 0x33;

pub fn sign_with(byte: u8, message: &[u8]) -> [u8; 64] {
    priv_key(byte)
        .calculate_signature(message, &mut FixedRng(sign_randomness(), 0))
        .unwrap()
}
pub fn verify_with(pubkey: &[u8], message: &[u8], signature: &[u8]) -> bool {
    match PublicKey::from_djb_public_key_bytes(pubkey) {
        Ok(pk) => pk.verify_signature(message, signature),
        Err(_) => false,
    }
}

pub fn noise_err_json(e: &NoiseError) -> Value {
    let code = match e {
        NoiseError::InvalidPatternLength { .. } => "InvalidPatternLength",
        NoiseError::Encrypt(_) => "Encrypt",
        NoiseError::Decrypt(_) => "Decrypt",
        NoiseError::CiphertextTooShort => "CiphertextTooShort",
        NoiseError::HkdfExpandFailed => "HkdfExpandFailed",
        NoiseError::InvalidKeyLength { .. } => "InvalidKeyLength",
        NoiseError::CounterExhausted => "CounterExhausted",
        NoiseError::FrameTooLarge { .. } => "FrameTooLarge",
    };
    let mut v = json!({"code": code, "message": e.to_string()});
    match e {
        NoiseError::InvalidPatternLength { expected, got } => {
            v["expected"] = json!(expected);
            v["got"] = json!(got);
        }
        NoiseError::InvalidKeyLength { name, expected, got } => {
            v["name"] = json!(name);
            v["expected"] = json!(expected);
            v["got"] = json!(got);
        }
        NoiseError::FrameTooLarge { max, got } => {
            v["max"] = json!(max);
            v["got"] = json!(got);
        }
        NoiseError::Encrypt(src) | NoiseError::Decrypt(src) => {
            v["source"] = json!(src.to_string());
        }
        _ => {}
    }
    v
}

pub fn handshake_err_json(e: &HandshakeError) -> Value {
    let code = match e {
        HandshakeError::ProtoDecode(_) => "ProtoDecode",
        HandshakeError::IncompleteResponse => "IncompleteResponse",
        HandshakeError::Crypto(_) => "Crypto",
        HandshakeError::CertVerification(_) => "CertVerification",
        HandshakeError::InvalidLength { .. } => "InvalidLength",
        HandshakeError::InvalidKeyLength => "InvalidKeyLength",
        HandshakeError::Noise(_) => "Noise",
    };
    let mut v = json!({"code": code, "message": e.to_string()});
    match e {
        HandshakeError::InvalidLength { name, expected, got } => {
            v["name"] = json!(name);
            v["expected"] = json!(expected);
            v["got"] = json!(got);
        }
        HandshakeError::Noise(inner) => {
            v["noise"] = noise_err_json(inner);
        }
        HandshakeError::ProtoDecode(src) => {
            v["source"] = json!(src.to_string());
        }
        _ => {}
    }
    v
}

/// Numbered check registry. IDs are assigned in registration order.
pub struct Checks {
    pub list: Vec<Value>,
}
impl Checks {
    pub fn new() -> Self {
        Self { list: Vec::new() }
    }
    pub fn reg(&mut self, kind: &str, fixture: &str, case: Option<&str>, assert: &str) {
        let n = self.list.len() + 1;
        self.list.push(json!({"n": n, "id": format!("P2-{n:03}"), "kind": kind,
            "fixture": fixture, "case": case, "assert": assert}));
    }
}

pub fn oracle_meta() -> Value {
    json!({"repo": "oxidezap/whatsapp-rust",
           "commit": std::env::var("ORACLE_COMMIT").unwrap_or_else(|_| "unknown".into()),
           "crates": ["wacore-noise (features=[test-util])", "wacore-binary",
                      "wacore-libsignal (protocol keys/XEdDSA glue)", "waproto",
                      "wacore (handshake runner select_pattern, socket frame_encoder)"],
           "note": "all expected values produced by executing the oracle; inputs are designer-chosen, outputs are oracle-observed; see coverage.md for the two cross-validated replications (test-root cert success, fixed-ephemeral transcripts)"})
}

fn write_fixture(dir: &str, name: &str, value: &Value) {
    let path = format!("{dir}/{name}");
    std::fs::write(&path, serde_json::to_string_pretty(value).unwrap() + "\n").unwrap();
    eprintln!("wrote {path}");
}

fn main() {
    let dir = std::env::args().nth(1).expect("usage: extractor <fixtures_dir>");
    std::fs::create_dir_all(&dir).unwrap();
    let mut checks = Checks::new();

    let constants = transport::constants(&mut checks);
    write_fixture(&dir, "constants.json", &constants);
    let crypto_keys = crypto::crypto_keys(&mut checks);
    write_fixture(&dir, "crypto_keys.json", &crypto_keys);
    let xeddsa = crypto::xeddsa(&mut checks);
    write_fixture(&dir, "xeddsa.json", &xeddsa);
    let noise_state = state::noise_state(&mut checks);
    write_fixture(&dir, "noise_state.json", &noise_state);
    let transport_cipher = state::transport_cipher(&mut checks);
    write_fixture(&dir, "transport_cipher.json", &transport_cipher);
    let messages = handshake::handshake_messages(&mut checks);
    write_fixture(&dir, "handshake_messages.json", &messages);
    let cert_chain = cert::cert_chain(&mut checks);
    write_fixture(&dir, "cert_chain.json", &cert_chain);
    let xx = handshake::handshake_xx(&mut checks);
    write_fixture(&dir, "handshake_xx.json", &xx);
    let ik = handshake::handshake_ik(&mut checks);
    write_fixture(&dir, "handshake_ik.json", &ik);
    let fallback = handshake::handshake_fallback(&mut checks);
    write_fixture(&dir, "handshake_fallback.json", &fallback);
    let framing = framing::framing(&mut checks);
    write_fixture(&dir, "framing.json", &framing);
    let edge = framing::edge_routing(&mut checks);
    write_fixture(&dir, "edge_routing.json", &edge);
    let counters = transport::transport_counters(&mut checks);
    write_fixture(&dir, "transport_counters.json", &counters);
    let errors = transport::errors(&mut checks);
    write_fixture(&dir, "errors.json", &errors);

    // Invariants: runner-generated, no fixture case.
    let invariants: &[(&str, &str)] = &[
        ("invariant.dh_symmetry_random",
         "for 200 generated private keys a,b: DH(a,pub(b)) == DH(b,pub(a)) and pub derivation is deterministic; generated private keys are clamped (byte0&7==0, byte31 in 64..=127)"),
        ("invariant.xeddsa_sign_verify_roundtrip",
         "for 100 generated keys/messages with injected 64-byte randomness: verify(pub,msg,sign(priv,msg,rand)) is true; flipping any single bit of msg or signature (sampled) makes verify false; verify never traps on random pub/sig/msg bytes"),
        ("invariant.noise_tamper_rejected",
         "flipping any single bit of a transport ciphertext or handshake ciphertext field (sampled positions) makes decrypt/handshake fail with a typed error, never accept, never trap"),
        ("invariant.noise_state_random_ops_never_trap",
         "random op sequences (authenticate/mix_key/encrypt/decrypt of random bytes) on NoiseState never trap; decrypt of encrypt output under mirrored state round-trips"),
        ("invariant.handshake_random_server_hello_never_trap",
         "random/mutated ServerHello bytes fed to XX/IK/fallback readers never trap and never produce a trusted cert chain; acceptance only via the exact fixture transcripts"),
        ("invariant.cert_chain_mutation_never_trap",
         "every single-byte mutation (sampled) of a valid test-root chain either fails verification with a typed error or (only for bytes outside signed/structural fields) still verifies with identical chain fields; never traps"),
        ("invariant.framing_split_equivalence",
         "for generated frame streams, feeding the decoder at every split point (and byte-by-byte) yields the identical frame sequence as one coalesced feed; pending_frame_len/buffered_len agree at each step"),
        ("invariant.framing_random_never_trap",
         "random bytes fed to FrameDecoder never trap; a frame is emitted only when its full declared length has arrived; emitted frames re-encode to the exact consumed wire bytes"),
        ("invariant.transport_counter_discipline",
         "write counter starts at 0, increments only after a successful frame, u32::MAX is never used as a nonce (exhaustion error before encrypt, prior frames preserved), poisoned encoder refuses every later frame; read counter increments only after successful decrypt, exhaustion errors before decrypt"),
        ("invariant.proto_parse_never_trap",
         "random/mutated HandshakeMessage and CertChain bytes never trap the parsers; errors are typed ProtoDecode/IncompleteResponse/InvalidLength/CertVerification"),
        ("invariant.pattern_init_equivalence",
         "NoiseState init: any pattern <=32 bytes equals its zero-padded 32-byte form; any pattern >32 bytes equals init with SHA256(pattern) as the 32-byte name; XX/IK padded and XXfallback hashed forms match the constants fixture"),
    ];
    for (kind, assert) in invariants {
        checks.reg(kind, "-", None, assert);
    }

    let mut by_kind: BTreeMap<String, usize> = BTreeMap::new();
    for c in &checks.list {
        *by_kind.entry(c["kind"].as_str().unwrap().to_string()).or_default() += 1;
    }
    let total = checks.list.len();
    let checks_json = json!({
        "oracle": oracle_meta(),
        "total": total,
        "by_kind": by_kind,
        "checks": checks.list,
    });
    let parent = std::path::Path::new(&dir).parent().unwrap().to_path_buf();
    std::fs::write(
        parent.join("checks.json"),
        serde_json::to_string_pretty(&checks_json).unwrap() + "\n",
    )
    .unwrap();

    let mut md = String::new();
    md.push_str("# Checks selados — parcela 2 (Noise completo + XEdDSA + framing/transporte)\n\n");
    md.push_str(&format!("Total: **{total} checks** numerados. Gerado pelo extrator oráculo; não editar à mão.\n\n"));
    md.push_str("| id | kind | fixture | case | assert |\n|---|---|---|---|---|\n");
    for c in &checks_json["checks"].as_array().unwrap().clone() {
        md.push_str(&format!(
            "| {} | {} | {} | {} | {} |\n",
            c["id"].as_str().unwrap(),
            c["kind"].as_str().unwrap(),
            c["fixture"].as_str().unwrap(),
            c["case"].as_str().unwrap_or("-"),
            c["assert"].as_str().unwrap().replace('|', "\\|"),
        ));
    }
    std::fs::write(parent.join("checks.md"), md).unwrap();
    eprintln!("total checks: {total}");
}
