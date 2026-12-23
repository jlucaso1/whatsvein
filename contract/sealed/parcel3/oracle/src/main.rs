mod common;
mod crypto;
mod keys;
mod pairwise;
mod sender;
mod wire;
mod x3dh;

use common::*;
use serde_json::{json, Map, Value};
use std::collections::BTreeMap;
use std::path::PathBuf;
use wacore_libsignal::engine::state::{
    MAX_ARCHIVED_SESSIONS, MAX_RECEIVER_CHAINS, MAX_SENDER_STATES, MAX_SKIPPED,
    PEER_FUTURE_LIMIT, SELF_FUTURE_LIMIT,
};
use wacore_libsignal::engine::{Error as EngineError, KYBER_PRE_KEY_ID_LIMIT, PQXDH_INFO, PQXDH_VERSION};
use wacore_libsignal::core::CurveError;

const ORACLE_COMMIT: &str = "136e9795b80968cf21ddf5523b270d30cf7e67bc";

fn constants_fixture(checks: &mut Vec<CheckRaw>) -> Value {
    // MAX_MESSAGE_SIZE (16 MiB network) and MAX_STORAGE_SIZE (128 MiB stored
    // records) are crate-internal constants in the oracle wire module; the
    // values below are read from that source and exercised indirectly by the
    // oversize wire fixture and the size-limit error text.
    let cases = vec![json!({
        "id": "constants.table",
        "values": {
            "max_skipped_message_keys": MAX_SKIPPED,
            "max_receiver_chains": MAX_RECEIVER_CHAINS,
            "max_archived_sessions": MAX_ARCHIVED_SESSIONS,
            "max_sender_states": MAX_SENDER_STATES,
            "peer_future_limit": PEER_FUTURE_LIMIT,
            "self_future_limit": SELF_FUTURE_LIMIT,
            "kyber_pre_key_id_limit_exclusive": KYBER_PRE_KEY_ID_LIMIT,
            "pqxdh_info": String::from_utf8_lossy(PQXDH_INFO).to_string(),
            "pqxdh_session_version": PQXDH_VERSION,
            "pairwise_session_versions": [3, 4],
            "classic_session_version": 3,
            "sender_key_version_byte": "0x33",
            "pairwise_version_byte_rule": "(version << 4) | version",
            "max_message_size": 16 * 1024 * 1024,
            "max_storage_size": 128 * 1024 * 1024,
            "sender_chain_reservation_batch": wacore_libsignal::protocol::consts::SENDER_CHAIN_RESERVATION_BATCH,
            "max_forward_jumps": wacore_libsignal::protocol::consts::MAX_FORWARD_JUMPS,
            "max_reservation_fast_forward": wacore_libsignal::protocol::consts::MAX_RESERVATION_FAST_FORWARD,
            "hkdf_infos": {
                "x3dh": "WhisperText",
                "root_ratchet": "WhisperRatchet",
                "message_keys": "WhisperMessageKeys",
                "sender_key_group": "WhisperGroup",
                "pqxdh": "WhisperText_X25519_SHA-256_CRYSTALS-KYBER-1024",
            },
            "x3dh_prefix_byte": 255,
            "chain_step_constants": {"seed_byte": 1, "next_key_byte": 2},
            "message_key_expansion_len": 80,
            "sender_expansion_len": 48,
            "pairwise_mac_len": 8,
            "sender_signature_len": 64,
            "sender_id_mask": "0x7fffffff",
        },
    })];
    checks.push(check(
        "constants.table",
        "constants.json",
        "constants.table",
        "all constants exactly as fixture: skipped/receiver/archive/sender bounds, peer and self future limits, Kyber id limit, PQXDH info and version, message/storage size budgets, reservation batch constants, HKDF info strings and expansion splits",
    ));
    json!({"cases": cases})
}

fn errors_fixture(checks: &mut Vec<CheckRaw>) -> Value {
    let engine_cases: Vec<(&str, EngineError)> = vec![
        ("errors.encoding", EngineError::Encoding("probe detail")),
        ("errors.version", EngineError::Version),
        ("errors.crypto", EngineError::Crypto),
        ("errors.authentication", EngineError::Authentication),
        ("errors.invalid_ciphertext", EngineError::InvalidCiphertext),
        ("errors.duplicate", EngineError::Duplicate),
        ("errors.closed_chain", EngineError::ClosedChain),
        ("errors.future_message", EngineError::FutureMessage),
        ("errors.counter_exhausted", EngineError::CounterExhausted),
        ("errors.missing_key", EngineError::MissingKey),
        ("errors.identity_changed", EngineError::IdentityChanged),
        ("errors.reservation_required", EngineError::ReservationRequired),
        ("errors.noncanonical_base_key", EngineError::NonCanonicalBaseKey),
    ];
    let mut cases: Vec<Value> = Vec::new();
    for (id, err) in engine_cases {
        cases.push(json!({"id": id, "error": engine_error(&err)}));
        checks.push(check(
            "errors.taxonomy",
            "errors.json",
            id,
            "engine error code and exact display message as fixture",
        ));
    }
    for (id, err) in [
        ("errors.curve_no_key_type_identifier", CurveError::NoKeyTypeIdentifier),
        ("errors.curve_invalid_key", CurveError::InvalidKey),
        ("errors.curve_crypto", CurveError::Crypto),
    ] {
        cases.push(json!({"id": id, "error": curve_error(&err)}));
        checks.push(check(
            "errors.taxonomy",
            "errors.json",
            id,
            "curve error code and exact display message as fixture",
        ));
    }
    json!({"cases": cases})
}

fn invariants() -> Vec<CheckRaw> {
    let defs: Vec<(&str, &str)> = vec![
        (
            "invariant.ratchet_roundtrip_random",
            "runner-generated: random plaintexts (including empty and multi-kilobyte) encrypted and decrypted across interleaved direction changes round-trip exactly; no input traps the candidate",
        ),
        (
            "invariant.out_of_order_permutations",
            "runner-generated: random permutations of a message batch decrypt to the original plaintexts; each message key is consumed at most once",
        ),
        (
            "invariant.tamper_never_traps",
            "runner-generated: any single-byte mutation of a valid pairwise or sender-key message is a typed error (never a trap, never the original plaintext), and the pre-mutation message still decrypts",
        ),
        (
            "invariant.future_gap_boundary",
            "runner-generated: a counter gap of exactly PEER_FUTURE_LIMIT (2000) ahead decrypts, 2001 is FutureMessage with state unchanged; same boundary at SELF_FUTURE_LIMIT (25000) when local and remote identities are equal",
        ),
        (
            "invariant.chain_counter_exhaustion",
            "runner-generated: a sender chain positioned at u32::MAX fails stepping with CounterExhausted (never wraps, never reuses a message key)",
        ),
        (
            "invariant.wire_random_never_traps",
            "runner-generated: random and mutated wire bytes fed to every message decoder produce a typed error or validated fields, never a trap",
        ),
        (
            "invariant.x3dh_symmetry_random_keys",
            "runner-generated: for random injected party keys (with and without a one-time prekey), initiator and responder derive matching root and chain material",
        ),
        (
            "invariant.skipped_keys_bounded",
            "runner-generated: skipped-key retention never exceeds MAX_SKIPPED (2000) entries per chain; evicted keys decrypt as Duplicate, retained keys decrypt exactly once",
        ),
        (
            "invariant.sender_keys_guards",
            "runner-generated: sender-key encrypt/decrypt with missing, receiving-only, unknown-id, or foreign-signing-key states is a typed error, never a trap",
        ),
        (
            "invariant.reservation_monotonic",
            "runner-generated: reservation ceilings never decrease, counts are 1..=2000, and encrypt only proceeds under a committed covering reservation or an explicit waive",
        ),
    ];
    defs.into_iter()
        .map(|(kind, assert)| check(kind, "-", "-", assert))
        .collect()
}

fn write_json(path: &PathBuf, value: &Value) {
    let text = serde_json::to_string_pretty(value).expect("serialize fixture") + "\n";
    std::fs::write(path, text).expect("write fixture");
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let fixtures_dir = PathBuf::from(args.get(1).cloned().unwrap_or_else(|| "../fixtures".to_string()));
    std::fs::create_dir_all(&fixtures_dir).expect("create fixtures dir");
    let contract_dir = fixtures_dir.parent().expect("contract dir").to_path_buf();

    let mut checks: Vec<CheckRaw> = Vec::new();
    let mut fixtures: Vec<(&str, Value)> = Vec::new();

    fixtures.push(("constants.json", constants_fixture(&mut checks)));
    fixtures.push(("errors.json", errors_fixture(&mut checks)));
    fixtures.push(("keys.json", keys::build(&mut checks)));
    fixtures.push(("crypto.json", crypto::build(&mut checks)));
    fixtures.push(("x3dh.json", x3dh::build(&mut checks)));
    let mut pairwise_cases: Vec<Value> = Vec::new();
    let pw = pairwise::build(&mut checks);
    pairwise_cases.extend(pw["cases"].as_array().unwrap().iter().cloned());
    let pre = pairwise::build_prekey(&mut checks);
    pairwise_cases.extend(pre["cases"].as_array().unwrap().iter().cloned());
    fixtures.push(("pairwise.json", json!({"cases": pairwise_cases})));
    fixtures.push(("sender.json", sender::build(&mut checks)));
    fixtures.push(("wire.json", wire::build(&mut checks)));
    checks.extend(invariants());

    for (name, value) in &fixtures {
        write_json(&fixtures_dir.join(name), value);
    }

    // Assemble checks.json / checks.md.
    let mut by_kind: BTreeMap<String, u64> = BTreeMap::new();
    let mut check_values: Vec<Value> = Vec::new();
    for (idx, c) in checks.iter().enumerate() {
        *by_kind.entry(c.kind.clone()).or_insert(0) += 1;
        let fixture_val: Value = if c.fixture == "-" {
            Value::Null
        } else {
            json!(c.fixture)
        };
        let case_val: Value = if c.case == "-" {
            Value::Null
        } else {
            json!(c.case)
        };
        check_values.push(json!({
            "id": format!("P3-{:03}", idx + 1),
            "n": idx + 1,
            "kind": c.kind,
            "fixture": fixture_val,
            "case": case_val,
            "assert": c.assert,
        }));
    }
    let total = check_values.len();
    let mut by_kind_obj = Map::new();
    for (kind, count) in &by_kind {
        by_kind_obj.insert(kind.clone(), json!(count));
    }
    let checks_doc = json!({
        "by_kind": by_kind_obj,
        "checks": check_values,
        "oracle": {
            "commit": ORACLE_COMMIT,
            "crates": [
                "wacore-libsignal (engine: X3DH, Double Ratchet, Sender Keys, wire; core keys/XEdDSA)",
            ],
        },
        "total": total,
    });
    write_json(&contract_dir.join("checks.json"), &checks_doc);

    let mut md = String::new();
    md.push_str("# Sealed checks - parcel 3 (libsignal: X3DH, Double Ratchet, Sender Keys, XEdDSA)\n\n");
    md.push_str(&format!("Total: **{total} checks** numbered. Generated by the oracle extractor; do not edit by hand.\n\n"));
    md.push_str("| id | kind | fixture | case | assert |\n");
    md.push_str("|---|---|---|---|---|\n");
    for c in checks_doc["checks"].as_array().unwrap() {
        let fixture = c["fixture"].as_str().unwrap_or("-");
        let case = c["case"].as_str().unwrap_or("-");
        md.push_str(&format!(
            "| {} | {} | {} | {} | {} |\n",
            c["id"].as_str().unwrap(),
            c["kind"].as_str().unwrap(),
            fixture,
            case,
            c["assert"].as_str().unwrap().replace('|', "/")
        ));
    }
    std::fs::write(contract_dir.join("checks.md"), md).expect("write checks.md");
    println!("wrote {} fixtures, {} checks", fixtures.len(), total);
}
