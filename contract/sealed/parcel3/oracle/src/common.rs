use serde_json::{json, Value};
use wacore_libsignal::engine::state::{Chain, SessionState};
use wacore_libsignal::engine::{CryptoProvider, Error as EngineError, RandomSource, RustCrypto};
use wacore_libsignal::core::CurveError;

pub fn hex(bytes: &[u8]) -> String {
    bytes.iter().map(|b| format!("{b:02x}")).collect()
}

pub fn hx(bytes: &[u8]) -> Value {
    let digest = RustCrypto.sha256(bytes);
    if bytes.len() <= 4096 {
        json!({"hex": hex(bytes), "len": bytes.len(), "sha256": hex(&digest)})
    } else {
        let head = bytes.len().min(64);
        let tail = bytes.len().saturating_sub(64);
        json!({
            "len": bytes.len(),
            "sha256": hex(&digest),
            "prefix_hex": hex(&bytes[..head]),
            "suffix_hex": hex(&bytes[tail..]),
        })
    }
}

pub fn arr32(v: u8) -> [u8; 32] {
    [v; 32]
}

pub fn engine_error(e: &EngineError) -> Value {
    let (code, message) = match e {
        EngineError::Encoding(s) => ("Encoding", format!("invalid encoding: {s}")),
        EngineError::Version => ("Version", "unsupported protocol version".to_string()),
        EngineError::Crypto => ("Crypto", "cryptographic operation failed".to_string()),
        EngineError::Authentication => ("Authentication", "authentication failed".to_string()),
        EngineError::InvalidCiphertext => {
            ("InvalidCiphertext", "invalid ciphertext framing or padding".to_string())
        }
        EngineError::Duplicate => {
            ("Duplicate", "message key already consumed or unavailable".to_string())
        }
        EngineError::ClosedChain => ("ClosedChain", "receiver chain is closed".to_string()),
        EngineError::FutureMessage => (
            "FutureMessage",
            "message counter exceeds the permitted future gap".to_string(),
        ),
        EngineError::CounterExhausted => ("CounterExhausted", "counter exhausted".to_string()),
        EngineError::MissingKey => ("MissingKey", "required session or key is missing".to_string()),
        EngineError::IdentityChanged => ("IdentityChanged", "identity key changed".to_string()),
        EngineError::ReservationRequired => (
            "ReservationRequired",
            "durable counter reservation is required".to_string(),
        ),
        EngineError::NonCanonicalBaseKey => (
            "NonCanonicalBaseKey",
            "prekey message base key is not a canonical curve25519 point".to_string(),
        ),
    };
    assert_eq!(message, format!("{e}"), "error display mirror diverged");
    let mut out = json!({"code": code, "message": message});
    if let EngineError::Encoding(s) = e {
        out["detail"] = json!(s);
    }
    out
}

pub fn curve_error(e: &CurveError) -> Value {
    let (code, message) = match e {
        CurveError::NoKeyTypeIdentifier => {
            ("NoKeyTypeIdentifier", "missing public key type identifier".to_string())
        }
        CurveError::InvalidKey => ("InvalidKey", "invalid Curve25519 key encoding".to_string()),
        CurveError::Crypto => {
            ("Crypto", "Curve25519 cryptographic operation failed".to_string())
        }
    };
    assert_eq!(message, format!("{e}"), "curve error display mirror diverged");
    json!({"code": code, "message": message})
}

pub fn outcome<T>(r: &Result<T, EngineError>) -> Value {
    match r {
        Ok(_) => json!({"ok": true}),
        Err(e) => json!({"ok": false, "error": engine_error(e)}),
    }
}

/// Deterministic xorshift64* byte stream injected as engine randomness.
pub struct SeqRandom {
    state: u64,
}

impl SeqRandom {
    pub fn new(seed: u64) -> Self {
        Self { state: seed.max(1) }
    }
    fn next_u64(&mut self) -> u64 {
        let mut x = self.state;
        x ^= x >> 12;
        x ^= x << 25;
        x ^= x >> 27;
        self.state = x;
        x.wrapping_mul(0x2545_f491_4f6c_dd1d)
    }
}

impl RandomSource for SeqRandom {
    fn fill(&mut self, destination: &mut [u8]) -> Result<(), EngineError> {
        for chunk in destination.chunks_mut(8) {
            let bytes = self.next_u64().to_le_bytes();
            chunk.copy_from_slice(&bytes[..chunk.len()]);
        }
        Ok(())
    }
}

/// Fills every destination with one fixed byte.
pub struct FixedRandom(pub u8);

impl RandomSource for FixedRandom {
    fn fill(&mut self, destination: &mut [u8]) -> Result<(), EngineError> {
        destination.fill(self.0);
        Ok(())
    }
}



pub fn chain_json(chain: &Chain) -> Value {
    json!({
        "ratchet": hex(&chain.ratchet),
        "private_hex": chain.private.map(|p| hex(&p)),
        "index": chain.index,
        "key": hex(&chain.key),
        "exhausted": chain.exhausted,
        "skipped_indices": chain.skipped.iter().map(|k| k.index()).collect::<Vec<_>>(),
    })
}

pub fn session_json(session: &SessionState) -> Value {
    let m = &session.metadata;
    json!({
        "version": m.version,
        "local_identity": hex(&m.local_identity),
        "remote_identity": hex(&m.remote_identity),
        "root": hex(&m.root),
        "previous_counter": m.previous_counter,
        "local_registration": m.local_registration,
        "remote_registration": m.remote_registration,
        "needs_refresh": m.needs_refresh,
        "alice_base_key": m.alice_base_key.map(|k| hex(&k)),
        "sender": session.sender.as_ref().map(chain_json),
        "receivers": session.receivers.iter().map(chain_json).collect::<Vec<_>>(),
        "pending_pre_key": session.pending_pre_key.as_ref().map(|p| json!({
            "pre_key_id": p.pre_key_id,
            "signed_pre_key_id": p.signed_pre_key_id,
            "base_key": hex(&p.base_key),
            "kyber_pre_key_id": p.kyber_pre_key_id,
            "kyber_ciphertext_present": p.kyber_ciphertext.is_some(),
        })),
    })
}

/// Fixed test parties (fictional keys, repeated-byte patterns).
pub struct Parties {
    pub alice_identity_priv: [u8; 32],
    pub alice_base_priv: [u8; 32],
    pub bob_identity_priv: [u8; 32],
    pub bob_signed_priv: [u8; 32],
    pub bob_opk_priv: [u8; 32],
    pub alice_identity_pub: [u8; 32],
    pub alice_base_pub: [u8; 32],
    pub bob_identity_pub: [u8; 32],
    pub bob_signed_pub: [u8; 32],
    pub bob_opk_pub: [u8; 32],
    pub bob_signed_signature: [u8; 64],
}

impl Parties {
    pub fn new() -> Self {
        let alice_identity_priv = arr32(0x11);
        let alice_base_priv = arr32(0x22);
        let bob_identity_priv = arr32(0x33);
        let bob_signed_priv = arr32(0x44);
        let bob_opk_priv = arr32(0x55);
        let bob_signed_pub = RustCrypto.public_key(&bob_signed_priv).unwrap();
        let bob_signed_signature = RustCrypto
            .sign(
                &bob_identity_priv,
                &wacore_libsignal::engine::wire::tagged_key(&bob_signed_pub),
                &mut FixedRandom(0xA1),
            )
            .expect("sign signed prekey");
        Self {
            alice_identity_priv,
            alice_base_priv,
            bob_identity_priv,
            bob_signed_priv,
            bob_opk_priv,
            alice_identity_pub: RustCrypto.public_key(&alice_identity_priv).unwrap(),
            alice_base_pub: RustCrypto.public_key(&alice_base_priv).unwrap(),
            bob_identity_pub: RustCrypto.public_key(&bob_identity_priv).unwrap(),
            bob_signed_pub,
            bob_opk_pub: RustCrypto.public_key(&bob_opk_priv).unwrap(),
            bob_signed_signature,
        }
    }

    pub fn keys_json(&self) -> Value {
        json!({
            "alice_identity_private": hex(&self.alice_identity_priv),
            "alice_identity_public": hex(&self.alice_identity_pub),
            "alice_base_private": hex(&self.alice_base_priv),
            "alice_base_public": hex(&self.alice_base_pub),
            "bob_identity_private": hex(&self.bob_identity_priv),
            "bob_identity_public": hex(&self.bob_identity_pub),
            "bob_signed_private": hex(&self.bob_signed_priv),
            "bob_signed_public": hex(&self.bob_signed_pub),
            "bob_signed_signature": hex(&self.bob_signed_signature),
            "bob_opk_private": hex(&self.bob_opk_priv),
            "bob_opk_public": hex(&self.bob_opk_pub),
        })
    }
}

#[derive(Clone)]
pub struct CheckRaw {
    pub kind: String,
    pub fixture: String,
    pub case: String,
    pub assert: String,
}

pub fn check(kind: &str, fixture: &str, case: &str, assert: &str) -> CheckRaw {
    CheckRaw {
        kind: kind.to_string(),
        fixture: fixture.to_string(),
        case: case.to_string(),
        assert: assert.to_string(),
    }
}

