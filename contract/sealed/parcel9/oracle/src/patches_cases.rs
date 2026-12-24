// Slice 9c patch cases: node parsing, snapshot/patch processing,
// key-id collection, record codec and restated crypto. Designer inputs
// are JSON projections; signed records and aggregate MACs are built
// with the oracle, and every expected value comes from running it,
// except mutation_summary and value_mac_tail, which are private in
// the oracle: those expectations are designer-computed from
// PUBLIC_SPEC.md and declared in coverage.md.
use crate::Cases;
use crate::validation_cases::{
    base_external, base_patch, base_record, base_snapshot, external_proj, hex_bytes, jhex,
    mutation_proj, obytes, onum, oracle_external, oracle_patch, oracle_record, oracle_snapshot,
    patch_proj, record_proj, snapshot_proj, to_hex, with,
};
use serde_json::{Value, json};
use std::borrow::Cow;
use std::sync::Arc;
use wacore_appstate::decode::collect_key_ids_from_patch_list;
use wacore_appstate::encode::encode_record;
use wacore_appstate::errors::AppStateError;
use wacore_appstate::hash::{HashState, generate_patch_mac};
use wacore_appstate::keys::{ExpandedAppStateKeys, expand_app_state_keys};
use wacore_appstate::processor::{process_patch, process_snapshot};
use waproto::protobuf::{Enumeration as _, Message as _};
use waproto::whatsapp as wa;

pub(crate) const MASTER: [u8; 32] = [7u8; 32];
pub(crate) const MASTER2: [u8; 32] = [9u8; 32];
pub(crate) const KID: &[u8] = b"kid";
pub(crate) const KID2: &[u8] = b"kid2";
pub(crate) const COLL: &str = "regular";

pub(crate) fn keys() -> ExpandedAppStateKeys {
    expand_app_state_keys(&MASTER)
}
pub(crate) fn keys2() -> ExpandedAppStateKeys {
    expand_app_state_keys(&MASTER2)
}
pub(crate) fn get_keys(kid: &[u8]) -> Result<Arc<ExpandedAppStateKeys>, AppStateError> {
    if kid == KID {
        Ok(Arc::new(keys()))
    } else if kid == KID2 {
        Ok(Arc::new(keys2()))
    } else {
        Err(AppStateError::KeyNotFound)
    }
}
pub(crate) fn key_entries() -> Value {
    json!([
        {"kid": to_hex(KID), "master": to_hex(&MASTER)},
        {"kid": to_hex(KID2), "master": to_hex(&MASTER2)}
    ])
}

pub(crate) fn action_value(ts: i64) -> wa::SyncActionValue {
    let mut v = wa::SyncActionValue::default();
    v.timestamp = Some(ts);
    v
}

/// Signed mutation via the oracle encoder; returns (mutation, value_mac).
pub(crate) fn signed(op: i32, index: &str, ts: i64) -> (wa::SyncdMutation, [u8; 32]) {
    let operation = if op == 1 {
        wa::syncd_mutation::SyncdOperation::REMOVE
    } else {
        wa::syncd_mutation::SyncdOperation::SET
    };
    encode_record(operation, index.as_bytes(), &action_value(ts), &keys(), KID, &[0u8; 16], 1)
}

pub(crate) fn record_json(r: &wa::SyncdRecord) -> Value {
    json!({
        "ip": r.index.is_set(),
        "ib": r.index.as_option().and_then(|i| i.blob.as_ref()).map(|b| to_hex(b)),
        "vp": r.value.is_set(),
        "vb": r.value.as_option().and_then(|v| v.blob.as_ref()).map(|b| to_hex(b)),
        "kp": r.key_id.is_set(),
        "kid": r.key_id.as_option().and_then(|k| k.id.as_ref()).map(|b| to_hex(b))
    })
}
pub(crate) fn mutation_json(m: &wa::SyncdMutation) -> Value {
    json!({
        "op": m.operation.map(|o| o.to_i32()),
        "rp": m.record.is_set(),
        "record": m.record.as_option().map(record_json).unwrap_or_else(|| base_record())
    })
}
pub(crate) fn external_json(r: &wa::ExternalBlobReference) -> Value {
    json!({
        "mk": r.media_key.as_ref().map(|b| to_hex(b)),
        "dp": r.direct_path,
        "handle": r.handle,
        "fsb": r.file_size_bytes,
        "sha": r.file_sha256.as_ref().map(|b| to_hex(b)),
        "enc": r.file_enc_sha256.as_ref().map(|b| to_hex(b))
    })
}
pub(crate) fn patch_json(p: &wa::SyncdPatch) -> Value {
    json!({
        "vp": p.version.is_set(),
        "v": p.version.as_option().and_then(|v| v.version),
        "muts": p.mutations.iter().map(mutation_json).collect::<Vec<_>>(),
        "ep": p.external_mutations.is_set(),
        "ext": p.external_mutations.as_option().map(external_json).unwrap_or_else(base_external),
        "smac": p.snapshot_mac.as_ref().map(|b| to_hex(b)),
        "pmac": p.patch_mac.as_ref().map(|b| to_hex(b)),
        "kp": p.key_id.is_set(),
        "kid": p.key_id.as_option().and_then(|k| k.id.as_ref()).map(|b| to_hex(b)),
        "exit": p.exit_code.is_set(),
        "dev": p.device_index,
        "debug": p.client_debug_data.as_ref().map(|b| to_hex(b))
    })
}
pub(crate) fn snapshot_json(s: &wa::SyncdSnapshot) -> Value {
    json!({
        "vp": s.version.is_set(),
        "v": s.version.as_option().and_then(|v| v.version),
        "records": s.records.iter().map(record_json).collect::<Vec<_>>(),
        "mac": s.mac.as_ref().map(|b| to_hex(b)),
        "kp": s.key_id.is_set(),
        "kid": s.key_id.as_option().and_then(|k| k.id.as_ref()).map(|b| to_hex(b))
    })
}
pub(crate) fn state_json(s: &HashState) -> Value {
    json!({
        "version": s.version,
        "hash": to_hex(&s.hash),
        "fatal": s.mac_mismatch_fatal,
        "boot": s.bootstrapped
    })
}
pub(crate) fn state_proj(s: &HashState) -> String {
    format!("{}|{}|{}|{}", s.version, to_hex(&s.hash), s.mac_mismatch_fatal, s.bootstrapped)
}
pub(crate) fn mutation_out_proj(m: &wacore_appstate::Mutation, index_mac: &[u8], value_mac: &[u8]) -> String {
    let ts = m.action_value.as_ref().and_then(|v| v.timestamp);
    let vb = m.action_value.as_ref().map(|v| v.encode_to_vec());
    format!(
        "{}|{}|{}|{}|{}|{}",
        m.operation.to_i32(),
        m.index.join("\u{1f}"),
        onum(&ts),
        obytes(&vb),
        to_hex(index_mac),
        to_hex(value_mac)
    )
}
pub(crate) fn aerr(e: &AppStateError) -> String {
    format!("err|{e:?}|{e}")
}

pub(crate) fn prev_lookup(
    prev: &[(Vec<u8>, Vec<u8>)],
    fail: bool,
) -> impl FnMut(&[u8]) -> Result<Option<Vec<u8>>, AppStateError> + '_ {
    move |index_mac: &[u8]| {
        if fail {
            return Err(AppStateError::KeyNotFound);
        }
        Ok(prev
            .iter()
            .find(|(k, _)| k.as_slice() == index_mac)
            .map(|(_, v)| v.clone()))
    }
}

/// Sign a patch's aggregate MACs against the post-patch ltHash a
/// validate-off probe computes from `state`.
pub(crate) fn sign_patch(patch: &mut wa::SyncdPatch, state: &HashState, prev: &[(Vec<u8>, Vec<u8>)]) {
    let mut probe = state.clone();
    let _ = process_patch(patch, &mut probe, get_keys, prev_lookup(prev, false), false, COLL);
    patch.snapshot_mac = Some(probe.generate_snapshot_mac(COLL, &keys().snapshot_mac));
    let version = patch.version.version.unwrap_or(0);
    patch.patch_mac = Some(generate_patch_mac(patch, COLL, &keys().patch_mac, version));
}

pub(crate) fn make_patch(version: u64, muts: Vec<wa::SyncdMutation>) -> wa::SyncdPatch {
    let mut p = wa::SyncdPatch::default();
    let mut v = wa::SyncdVersion::default();
    v.version = Some(version);
    p.version = v.into();
    p.mutations = muts;
    let mut k = wa::KeyId::default();
    k.id = Some(KID.to_vec());
    p.key_id = k.into();
    p
}

#[allow(clippy::too_many_arguments)]
pub(crate) fn push_patch_case(
    c: &mut Cases,
    patch: &wa::SyncdPatch,
    state: &HashState,
    validate: bool,
    prev: &[(Vec<u8>, Vec<u8>)],
    prev_fail: bool,
) {
    let mut oracle_state = state.clone();
    let expect = match process_patch(
        patch,
        &mut oracle_state,
        get_keys,
        prev_lookup(prev, prev_fail),
        validate,
        COLL,
    ) {
        Ok(out) => {
            let muts: Vec<String> = out
                .mutations
                .iter()
                .zip(out.added_macs.iter().map(|m| (m.index_mac.clone(), m.value_mac.clone())).chain(
                    out.removed_index_macs.iter().map(|im| (im.clone(), Vec::new())),
                ))
                .map(|(m, (im, vm))| mutation_out_proj(m, &im, &vm))
                .collect();
            // added/removed pairing above is only exact when the patch is
            // single-operation; rebuild from result lists directly below.
            let _ = muts;
            let added: Vec<String> = out
                .added_macs
                .iter()
                .map(|m| format!("{}:{}", to_hex(&m.index_mac), to_hex(&m.value_mac)))
                .collect();
            let removed: Vec<String> =
                out.removed_index_macs.iter().map(|b| to_hex(b)).collect();
            format!(
                "ok|{}|[{}]|[{}]|[{}]",
                state_proj(&out.state),
                out.mutations
                    .iter()
                    .map(|m| {
                        let ts = m.action_value.as_ref().and_then(|v| v.timestamp);
                        let vb = m.action_value.as_ref().map(|v| v.encode_to_vec());
                        format!(
                            "{}|{}|{}|{}",
                            m.operation.to_i32(),
                            m.index.join("\u{1f}"),
                            onum(&ts),
                            obytes(&vb)
                        )
                    })
                    .collect::<Vec<_>>()
                    .join(";"),
                added.join(";"),
                removed.join(";")
            )
        }
        Err(e) => aerr(&e),
    };
    c.push(
        "patches",
        "process.patch",
        json!({
            "patch": patch_json(patch),
            "state": state_json(state),
            "validate": validate,
            "coll": COLL,
            "keys": key_entries(),
            "prev": prev.iter().map(|(k, v)| json!({"imac": to_hex(k), "vmac": to_hex(v)})).collect::<Vec<_>>(),
            "prev_fail": prev_fail
        }),
        expect,
    );
}

pub(crate) fn push_snapshot_case(c: &mut Cases, snap: &wa::SyncdSnapshot, state: &HashState, validate: bool) {
    let mut oracle_state = state.clone();
    let expect = match process_snapshot(snap, &mut oracle_state, get_keys, validate, COLL) {
        Ok(out) => {
            let macs: Vec<String> = out
                .mutation_macs
                .iter()
                .map(|m| format!("{}:{}", to_hex(&m.index_mac), to_hex(&m.value_mac)))
                .collect();
            format!(
                "ok|{}|[{}]|[{}]",
                state_proj(&out.state),
                out.mutations
                    .iter()
                    .map(|m| {
                        let ts = m.action_value.as_ref().and_then(|v| v.timestamp);
                        let vb = m.action_value.as_ref().map(|v| v.encode_to_vec());
                        format!(
                            "{}|{}|{}|{}",
                            m.operation.to_i32(),
                            m.index.join("\u{1f}"),
                            onum(&ts),
                            obytes(&vb)
                        )
                    })
                    .collect::<Vec<_>>()
                    .join(";"),
                macs.join(";")
            )
        }
        Err(e) => aerr(&e),
    };
    c.push(
        "patches",
        "process.snapshot",
        json!({
            "snap": snapshot_json(snap),
            "state": state_json(state),
            "validate": validate,
            "coll": COLL,
            "keys": key_entries()
        }),
        expect,
    );
}

pub(crate) fn make_snapshot(version: Option<u64>, records: Vec<wa::SyncdRecord>) -> wa::SyncdSnapshot {
    let mut s = wa::SyncdSnapshot::default();
    if let Some(version) = version {
        let mut v = wa::SyncdVersion::default();
        v.version = Some(version);
        s.version = v.into();
    }
    s.records = records;
    let mut k = wa::KeyId::default();
    k.id = Some(KID.to_vec());
    s.key_id = k.into();
    s
}

pub(crate) fn sign_snapshot(snap: &mut wa::SyncdSnapshot, state: &HashState) {
    let mut probe = state.clone();
    let _ = process_snapshot(snap, &mut probe, get_keys, false, COLL);
    snap.mac = Some(probe.generate_snapshot_mac(COLL, &keys().snapshot_mac));
}

pub(crate) fn record_of(m: &wa::SyncdMutation) -> wa::SyncdRecord {
    m.record.as_option().unwrap().clone()
}
pub(crate) fn index_mac_of(m: &wa::SyncdMutation) -> Vec<u8> {
    m.record.index.blob.clone().unwrap()
}

pub fn processor_cases(c: &mut Cases) {
    let genesis = HashState::default();
    let idx_a = "[\"archive\",\"1@s.whatsapp.net\"]";
    let idx_b = "[\"mute\",\"2@s.whatsapp.net\"]";
    let (set_a, vmac_a) = signed(0, idx_a, 100);
    let (set_a2, vmac_a2) = signed(0, idx_a, 200);
    let (set_b, _vmac_b) = signed(0, idx_b, 300);
    let (rem_a, _vmac_ra) = signed(1, idx_a, 400);
    let prev_a = vec![(index_mac_of(&set_a), vmac_a.to_vec())];

    // Genesis SET, signed and validated; unsigned validate-off.
    let mut p = make_patch(1, vec![set_a.clone()]);
    sign_patch(&mut p, &genesis, &[]);
    push_patch_case(c, &p, &genesis, true, &[], false);
    let p_unsigned = make_patch(1, vec![set_a.clone()]);
    push_patch_case(c, &p_unsigned, &genesis, false, &[], false);
    // State after genesis for version cases.
    let mut after = genesis.clone();
    let _ = process_patch(&p, &mut after, get_keys, prev_lookup(&[], false), true, COLL);
    // Consecutive, gap, rollback.
    let mut p2 = make_patch(2, vec![set_b.clone()]);
    sign_patch(&mut p2, &after, &prev_a);
    push_patch_case(c, &p2, &after, true, &prev_a, false);
    let p_gap = make_patch(3, vec![set_b.clone()]);
    push_patch_case(c, &p_gap, &after, false, &[], false);
    let p_roll = make_patch(1, vec![set_b.clone()]);
    push_patch_case(c, &p_roll, &after, false, &[], false);
    // No prior state skips the version check.
    let mut p5 = make_patch(5, vec![set_a.clone()]);
    sign_patch(&mut p5, &genesis, &[]);
    push_patch_case(c, &p5, &genesis, true, &[], false);
    // Bootstrapped empty state still counts as no prior state.
    let mut boot = HashState::default();
    boot.bootstrapped = true;
    push_patch_case(c, &p, &boot, true, &[], false);
    // Version 0 with a nonzero hash has prior state.
    let mut nonzero = after.clone();
    nonzero.version = 0;
    let p_v1 = make_patch(1, vec![set_b.clone()]);
    push_patch_case(c, &p_v1, &nonzero, false, &[], false);
    let p_v0 = make_patch(0, vec![set_b.clone()]);
    push_patch_case(c, &p_v0, &nonzero, false, &[], false);
    // Unknown operation, absent operation.
    let mut unknown = set_a.clone();
    unknown.operation = Some(waproto::protobuf::EnumValue::Unknown(7));
    push_patch_case(c, &make_patch(1, vec![unknown]), &genesis, false, &[], false);
    let mut absent_op = set_a.clone();
    absent_op.operation = None;
    let mut p_absent = make_patch(1, vec![absent_op]);
    sign_patch(&mut p_absent, &genesis, &[]);
    push_patch_case(c, &p_absent, &genesis, true, &[], false);
    // Authentication material pre-checks, in order.
    let mut p_nokid = p.clone();
    p_nokid.key_id = Default::default();
    push_patch_case(c, &p_nokid, &genesis, true, &[], false);
    let mut p_emptykid = p.clone();
    let mut k = wa::KeyId::default();
    k.id = Some(vec![]);
    p_emptykid.key_id = k.into();
    push_patch_case(c, &p_emptykid, &genesis, true, &[], false);
    let mut p_nopmac = p.clone();
    p_nopmac.patch_mac = None;
    push_patch_case(c, &p_nopmac, &genesis, true, &[], false);
    let mut p_nosmac = p.clone();
    p_nosmac.snapshot_mac = None;
    push_patch_case(c, &p_nosmac, &genesis, true, &[], false);
    // Tampered aggregate MACs.
    let mut p_bad_pmac = p.clone();
    p_bad_pmac.patch_mac = Some(vec![0u8; 32]);
    push_patch_case(c, &p_bad_pmac, &genesis, true, &[], false);
    let mut p_bad_smac = make_patch(1, vec![set_a.clone()]);
    p_bad_smac.snapshot_mac = Some(vec![0u8; 32]);
    let version = 1;
    p_bad_smac.patch_mac =
        Some(generate_patch_mac(&p_bad_smac, COLL, &keys().patch_mac, version));
    push_patch_case(c, &p_bad_smac, &genesis, true, &[], false);
    // Already diverged: snapshot MAC comparison skipped.
    let mut diverged = genesis.clone();
    diverged.mac_mismatch_fatal = true;
    push_patch_case(c, &p_bad_smac, &diverged, true, &[], false);
    // Duplicate SET index: fatal validated, allowed validate-off.
    let mut p_dup = make_patch(1, vec![set_a.clone(), set_a2.clone()]);
    sign_patch(&mut p_dup, &genesis, &[]);
    push_patch_case(c, &p_dup, &genesis, true, &[], false);
    push_patch_case(c, &p_dup, &genesis, false, &[], false);
    // SET + REMOVE same index, prev from store.
    let mut p_sr = make_patch(2, vec![set_a2.clone(), rem_a.clone()]);
    sign_patch(&mut p_sr, &after, &prev_a);
    push_patch_case(c, &p_sr, &after, true, &prev_a, false);
    // REMOVE + SET same index.
    let mut p_rs = make_patch(2, vec![rem_a.clone(), set_a2.clone()]);
    sign_patch(&mut p_rs, &after, &prev_a);
    push_patch_case(c, &p_rs, &after, true, &prev_a, false);
    // Overwrite with store prev; REMOVE with missing prev.
    let mut p_over = make_patch(2, vec![set_a2.clone()]);
    sign_patch(&mut p_over, &after, &prev_a);
    push_patch_case(c, &p_over, &after, true, &prev_a, false);
    let mut p_rem_missing = make_patch(2, vec![rem_a.clone()]);
    sign_patch(&mut p_rem_missing, &after, &[]);
    push_patch_case(c, &p_rem_missing, &after, true, &[], false);
    // Previous lookup failure.
    push_patch_case(c, &p_over, &after, false, &[], true);
    // Mutations without records are skipped in decode.
    let mut no_record = wa::SyncdMutation::default();
    no_record.operation = Some(wa::syncd_mutation::SyncdOperation::SET.into());
    let mut p_norec = make_patch(1, vec![no_record.clone(), set_a.clone()]);
    sign_patch(&mut p_norec, &genesis, &[]);
    push_patch_case(c, &p_norec, &genesis, true, &[], false);
    let mut no_record_rem = wa::SyncdMutation::default();
    no_record_rem.operation = Some(wa::syncd_mutation::SyncdOperation::REMOVE.into());
    let mut p_norec_rem = make_patch(1, vec![no_record_rem]);
    sign_patch(&mut p_norec_rem, &genesis, &[]);
    push_patch_case(c, &p_norec_rem, &genesis, true, &[], false);
    // Record without key id fails decode; unknown patch key id.
    let mut rec_nokid = set_a.clone();
    let mut rec = record_of(&rec_nokid);
    rec.key_id = Default::default();
    rec_nokid.record = rec.into();
    push_patch_case(c, &make_patch(1, vec![rec_nokid]), &genesis, false, &[], false);
    let mut p_unknown_kid = p.clone();
    let mut k = wa::KeyId::default();
    k.id = Some(b"nope".to_vec());
    p_unknown_kid.key_id = k.into();
    push_patch_case(c, &p_unknown_kid, &genesis, true, &[], false);
    // Content and index MAC tampering, aggregate re-signed after.
    let mut tampered = set_a.clone();
    let mut rec = record_of(&tampered);
    let mut blob = rec.value.blob.clone().unwrap();
    blob[20] ^= 1;
    let mut value = wa::SyncdValue::default();
    value.blob = Some(blob);
    rec.value = value.into();
    tampered.record = rec.into();
    let mut p_tampered = make_patch(1, vec![tampered]);
    sign_patch(&mut p_tampered, &genesis, &[]);
    push_patch_case(c, &p_tampered, &genesis, true, &[], false);
    let mut tampered_idx = set_a.clone();
    let mut rec = record_of(&tampered_idx);
    let mut index = wa::SyncdIndex::default();
    index.blob = Some(vec![0u8; 32]);
    rec.index = index.into();
    tampered_idx.record = rec.into();
    let mut p_tampered_idx = make_patch(1, vec![tampered_idx]);
    sign_patch(&mut p_tampered_idx, &genesis, &[]);
    push_patch_case(c, &p_tampered_idx, &genesis, true, &[], false);
    // Empty patch, genesis signed.
    let mut p_empty = make_patch(1, vec![]);
    sign_patch(&mut p_empty, &genesis, &[]);
    push_patch_case(c, &p_empty, &genesis, true, &[], false);
    let _ = vmac_a2;

    // Snapshots.
    let rec_a = record_of(&set_a);
    let rec_a2 = record_of(&set_a2);
    let rec_b = record_of(&set_b);
    let mut snap = make_snapshot(Some(2), vec![rec_a.clone(), rec_b.clone()]);
    sign_snapshot(&mut snap, &genesis);
    push_snapshot_case(c, &snap, &genesis, true);
    let mut snap_dup = make_snapshot(Some(2), vec![rec_a.clone(), rec_a2.clone(), rec_b.clone()]);
    sign_snapshot(&mut snap_dup, &genesis);
    push_snapshot_case(c, &snap_dup, &genesis, true);
    let mut valueless = rec_a.clone();
    valueless.value = Default::default();
    let snap_valueless = make_snapshot(Some(2), vec![valueless]);
    push_snapshot_case(c, &snap_valueless, &genesis, true);
    let mut snap_nomac = snap.clone();
    snap_nomac.mac = None;
    push_snapshot_case(c, &snap_nomac, &genesis, true);
    let mut snap_nokid = snap.clone();
    snap_nokid.key_id = Default::default();
    push_snapshot_case(c, &snap_nokid, &genesis, true);
    let mut snap_badmac = snap.clone();
    snap_badmac.mac = Some(vec![0u8; 32]);
    push_snapshot_case(c, &snap_badmac, &genesis, true);
    let mut snap_unknown_kid = snap.clone();
    let mut k = wa::KeyId::default();
    k.id = Some(b"nope".to_vec());
    snap_unknown_kid.key_id = k.into();
    push_snapshot_case(c, &snap_unknown_kid, &genesis, true);
    push_snapshot_case(c, &snap_nomac, &genesis, false);
    let mut rec_nokid = rec_a.clone();
    rec_nokid.key_id = Default::default();
    let snap_rec_nokid = make_snapshot(Some(2), vec![rec_nokid]);
    push_snapshot_case(c, &snap_rec_nokid, &genesis, false);
    let mut rec_noidx = rec_a.clone();
    rec_noidx.index = Default::default();
    let snap_rec_noidx = make_snapshot(Some(2), vec![rec_noidx]);
    push_snapshot_case(c, &snap_rec_noidx, &genesis, false);
    let mut snap_empty = make_snapshot(Some(3), vec![]);
    sign_snapshot(&mut snap_empty, &genesis);
    push_snapshot_case(c, &snap_empty, &genesis, true);
    let snap_nover = make_snapshot(None, vec![rec_a.clone()]);
    push_snapshot_case(c, &snap_nover, &genesis, false);
    // Fold adds onto a nonzero initial hash; fatal flag preserved.
    let mut snap_onto = make_snapshot(Some(2), vec![rec_b.clone()]);
    sign_snapshot(&mut snap_onto, &after);
    push_snapshot_case(c, &snap_onto, &after, true);
    let mut fatal_state = genesis.clone();
    fatal_state.mac_mismatch_fatal = true;
    let mut snap_fatal = make_snapshot(Some(2), vec![rec_a.clone()]);
    sign_snapshot(&mut snap_fatal, &fatal_state);
    push_snapshot_case(c, &snap_fatal, &fatal_state, true);
}

pub fn collect_cases(c: &mut Cases) {
    let idx_a = "[\"archive\",\"1@s.whatsapp.net\"]";
    let (set_a, _) = signed(0, idx_a, 100);
    let snap = make_snapshot(Some(2), vec![record_of(&set_a)]);
    let patch = make_patch(1, vec![set_a.clone()]);
    let variants: Vec<(Option<wa::SyncdSnapshot>, Vec<wa::SyncdPatch>)> = vec![
        (None, vec![]),
        (Some(snap.clone()), vec![]),
        (None, vec![patch.clone()]),
        (Some(snap.clone()), vec![patch.clone(), patch.clone()]),
    ];
    for (snap, patches) in variants {
        let expect = collect_key_ids_from_patch_list(snap.as_ref(), &patches)
            .iter()
            .map(|k| to_hex(k))
            .collect::<Vec<_>>()
            .join(",");
        c.push(
            "patches",
            "collect.key_ids",
            json!({
                "snap": snap.as_ref().map(snapshot_json),
                "patches": patches.iter().map(patch_json).collect::<Vec<_>>()
            }),
            expect,
        );
    }
    // Present empty id collected; absent skipped; first-seen order.
    let snap_json = json!({
        "vp": true, "v": 1,
        "records": [
            with(base_record(), "kid", json!("")),
            with(base_record(), "kid", json!("6b696432")),
            with(base_record(), "kp", json!(false))
        ],
        "mac": null, "kp": true, "kid": "6b6964"
    });
    let patch_j = with(
        with(base_patch(), "kid", json!("6b696432")),
        "muts",
        json!([with(
            crate::validation_cases::base_mutation(),
            "record",
            with(base_record(), "kid", json!("6b696433"))
        )]),
    );
    let snap_o = oracle_snapshot(&snap_json);
    let patch_o = oracle_patch(&patch_j);
    let expect = collect_key_ids_from_patch_list(Some(&snap_o), &[patch_o])
        .iter()
        .map(|k| to_hex(k))
        .collect::<Vec<_>>()
        .join(",");
    c.push(
        "patches",
        "collect.key_ids",
        json!({"snap": snap_json, "patches": [patch_j]}),
        expect,
    );
}

