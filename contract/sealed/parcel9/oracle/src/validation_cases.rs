use crate::Cases;
use serde_json::{Value, json};
use waproto::protobuf::Enumeration as _;

// ---- slice 9b: validation and proto codec ----
// Designer inputs are JSON projections of the candidate model; the
// oracle types are built from the same JSON and every expected value
// comes from running the oracle.
use wacore_appstate::validation::{
    BatchEffects, BatchMutation, SetMutationInput, SyncDataType, ValidationError,
    validate_external_reference, validate_mutation, validate_no_duplicate_patch_version,
    validate_no_same_index, validate_patch, validate_set_mutations, validate_snapshot,
};
use waproto::protobuf::Message as _;
use waproto::whatsapp as wa;

pub(crate) fn hex_bytes(s: &str) -> Vec<u8> {
    (0..s.len())
        .step_by(2)
        .map(|i| u8::from_str_radix(&s[i..i + 2], 16).unwrap())
        .collect()
}
pub(crate) fn to_hex(b: &[u8]) -> String {
    b.iter().map(|x| format!("{x:02x}")).collect()
}
pub(crate) fn jhex(v: &Value) -> Option<Vec<u8>> {
    v.as_str().map(hex_bytes)
}
pub(crate) fn obytes(v: &Option<Vec<u8>>) -> String {
    v.as_ref().map(|b| to_hex(b)).unwrap_or_else(|| "null".into())
}
pub(crate) fn onum<T: std::fmt::Display>(v: &Option<T>) -> String {
    v.as_ref().map(|n| n.to_string()).unwrap_or_else(|| "null".into())
}
pub(crate) fn verr(e: &ValidationError) -> String {
    format!(
        "err|{}|{}|{}",
        e.class,
        e.metric.as_deref().unwrap_or("null"),
        e.message
    )
}

pub(crate) fn oracle_record(j: &Value) -> wa::SyncdRecord {
    let mut r = wa::SyncdRecord::default();
    if j["ip"].as_bool().unwrap() {
        let mut i = wa::SyncdIndex::default();
        i.blob = jhex(&j["ib"]);
        r.index = i.into();
    }
    if j["vp"].as_bool().unwrap() {
        let mut v = wa::SyncdValue::default();
        v.blob = jhex(&j["vb"]);
        r.value = v.into();
    }
    if j["kp"].as_bool().unwrap() {
        let mut k = wa::KeyId::default();
        k.id = jhex(&j["kid"]);
        r.key_id = k.into();
    }
    r
}
pub(crate) fn oracle_mutation(j: &Value) -> wa::SyncdMutation {
    let mut m = wa::SyncdMutation::default();
    m.operation = j["op"].as_i64().map(|op| match op {
        0 => wa::syncd_mutation::SyncdOperation::SET.into(),
        1 => wa::syncd_mutation::SyncdOperation::REMOVE.into(),
        n => waproto::protobuf::EnumValue::Unknown(n as i32),
    });
    if j["rp"].as_bool().unwrap() {
        m.record = oracle_record(&j["record"]).into();
    }
    m
}
pub(crate) fn oracle_external(j: &Value) -> wa::ExternalBlobReference {
    let mut r = wa::ExternalBlobReference::default();
    r.media_key = jhex(&j["mk"]);
    r.direct_path = j["dp"].as_str().map(|s| s.to_string());
    r.handle = j["handle"].as_str().map(|s| s.to_string());
    r.file_size_bytes = j["fsb"].as_u64();
    r.file_sha256 = jhex(&j["sha"]);
    r.file_enc_sha256 = jhex(&j["enc"]);
    r
}
pub(crate) fn oracle_version(j: &Value) -> wa::SyncdVersion {
    let mut v = wa::SyncdVersion::default();
    v.version = j.as_u64();
    v
}
pub(crate) fn oracle_key(j: &Value) -> wa::KeyId {
    let mut k = wa::KeyId::default();
    k.id = jhex(j);
    k
}
pub(crate) fn oracle_patch(j: &Value) -> wa::SyncdPatch {
    let mut p = wa::SyncdPatch::default();
    if j["vp"].as_bool().unwrap() {
        p.version = oracle_version(&j["v"]).into();
    }
    p.mutations = j["muts"].as_array().unwrap().iter().map(oracle_mutation).collect();
    if j["ep"].as_bool().unwrap() {
        p.external_mutations = oracle_external(&j["ext"]).into();
    }
    p.snapshot_mac = jhex(&j["smac"]);
    p.patch_mac = jhex(&j["pmac"]);
    if j["kp"].as_bool().unwrap() {
        p.key_id = oracle_key(&j["kid"]).into();
    }
    if j["exit"].as_bool().unwrap() {
        p.exit_code = wa::ExitCode::default().into();
    }
    p.device_index = j["dev"].as_u64().map(|n| n as u32);
    p.client_debug_data = jhex(&j["debug"]);
    p
}
pub(crate) fn oracle_snapshot(j: &Value) -> wa::SyncdSnapshot {
    let mut s = wa::SyncdSnapshot::default();
    if j["vp"].as_bool().unwrap() {
        s.version = oracle_version(&j["v"]).into();
    }
    s.records = j["records"].as_array().unwrap().iter().map(oracle_record).collect();
    s.mac = jhex(&j["mac"]);
    if j["kp"].as_bool().unwrap() {
        s.key_id = oracle_key(&j["kid"]).into();
    }
    s
}
pub(crate) fn oracle_debug(j: &Value) -> wa::PatchDebugData {
    let mut d = wa::PatchDebugData::default();
    d.current_lthash = jhex(&j["cur"]);
    d.new_lthash = jhex(&j["new"]);
    d.patch_version = jhex(&j["pv"]);
    d.collection_name = jhex(&j["coll"]);
    d.first_four_bytes_from_a_hash_of_snapshot_mac_key = jhex(&j["first4"]);
    d.new_lthash_subtract = jhex(&j["sub"]);
    d.number_add = j["add"].as_i64().map(|n| n as i32);
    d.number_remove = j["remove"].as_i64().map(|n| n as i32);
    d.number_override = j["over"].as_i64().map(|n| n as i32);
    d.sender_platform = j["platform"]
        .as_i64()
        .and_then(|n| <wa::patch_debug_data::Platform as waproto::protobuf::Enumeration>::from_i32(n as i32));
    d.is_sender_primary = j["primary"].as_bool();
    d
}

pub(crate) fn record_proj(r: &wa::SyncdRecord) -> String {
    let ip = r.index.is_set();
    let ib = r.index.as_option().and_then(|i| i.blob.clone());
    let vp = r.value.is_set();
    let vb = r.value.as_option().and_then(|v| v.blob.clone());
    let kp = r.key_id.is_set();
    let kid = r.key_id.as_option().and_then(|k| k.id.clone());
    format!("{ip}|{}|{vp}|{}|{kp}|{}", obytes(&ib), obytes(&vb), obytes(&kid))
}
pub(crate) fn mutation_proj(m: &wa::SyncdMutation) -> String {
    let op = m.operation.map(|o| o.to_i32());
    let rp = m.record.is_set();
    let rec = m
        .record
        .as_option()
        .map(record_proj)
        .unwrap_or_else(|| "false|null|false|null|false|null".into());
    format!("{}|{rp}|{rec}", onum(&op))
}
pub(crate) fn external_proj(r: &wa::ExternalBlobReference) -> String {
    format!(
        "{}|{}|{}|{}|{}|{}",
        obytes(&r.media_key),
        r.direct_path.as_deref().unwrap_or("null"),
        r.handle.as_deref().unwrap_or("null"),
        onum(&r.file_size_bytes),
        obytes(&r.file_sha256),
        obytes(&r.file_enc_sha256)
    )
}
pub(crate) fn patch_proj(p: &wa::SyncdPatch) -> String {
    let vp = p.version.is_set();
    let v = p.version.as_option().and_then(|x| x.version);
    let muts: Vec<String> = p.mutations.iter().map(mutation_proj).collect();
    let ep = p.external_mutations.is_set();
    let ext = p
        .external_mutations
        .as_option()
        .map(external_proj)
        .unwrap_or_else(|| "null|null|null|null|null|null".into());
    let kp = p.key_id.is_set();
    let kid = p.key_id.as_option().and_then(|k| k.id.clone());
    format!(
        "{vp}|{}|[{}]|{ep}|{ext}|{}|{}|{kp}|{}|{}|{}|{}",
        onum(&v),
        muts.join(";"),
        obytes(&p.snapshot_mac),
        obytes(&p.patch_mac),
        obytes(&kid),
        p.exit_code.is_set(),
        onum(&p.device_index),
        obytes(&p.client_debug_data)
    )
}
pub(crate) fn snapshot_proj(s: &wa::SyncdSnapshot) -> String {
    let vp = s.version.is_set();
    let v = s.version.as_option().and_then(|x| x.version);
    let recs: Vec<String> = s.records.iter().map(record_proj).collect();
    let kp = s.key_id.is_set();
    let kid = s.key_id.as_option().and_then(|k| k.id.clone());
    format!(
        "{vp}|{}|[{}]|{}|{kp}|{}",
        onum(&v),
        recs.join(";"),
        obytes(&s.mac),
        obytes(&kid)
    )
}
pub(crate) fn debug_proj(d: &wa::PatchDebugData) -> String {
    let platform = d.sender_platform.map(|p| p.to_i32());
    format!(
        "{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}",
        obytes(&d.current_lthash),
        obytes(&d.new_lthash),
        obytes(&d.patch_version),
        obytes(&d.collection_name),
        obytes(&d.first_four_bytes_from_a_hash_of_snapshot_mac_key),
        obytes(&d.new_lthash_subtract),
        onum(&d.number_add),
        onum(&d.number_remove),
        onum(&d.number_override),
        onum(&platform),
        d.is_sender_primary.map(|b| b.to_string()).unwrap_or_else(|| "null".into())
    )
}

pub(crate) fn base_record() -> Value {
    json!({"ip": true, "ib": "aa", "vp": true, "vb": "bb", "kp": true, "kid": "6b6964"})
}
pub(crate) fn base_mutation() -> Value {
    json!({"op": 0, "rp": true, "record": base_record()})
}
pub(crate) fn base_external() -> Value {
    json!({"mk": "01", "dp": "/v/t62", "handle": null, "fsb": null, "sha": "02", "enc": "03"})
}
pub(crate) fn base_patch() -> Value {
    json!({
        "vp": true, "v": 1, "muts": [], "ep": false, "ext": base_external(),
        "smac": "0a", "pmac": "0b", "kp": true, "kid": "6b6964",
        "exit": false, "dev": null, "debug": null
    })
}
pub(crate) fn base_snapshot() -> Value {
    json!({"vp": true, "v": 2, "records": [], "mac": "0c", "kp": true, "kid": "6b6964"})
}
pub(crate) fn base_debug() -> Value {
    json!({
        "cur": "01", "new": "02", "pv": "03", "coll": "04", "first4": "05",
        "sub": "06", "add": 3, "remove": -2, "over": 0, "platform": 4, "primary": true
    })
}
pub(crate) fn with(mut v: Value, key: &str, val: Value) -> Value {
    v[key] = val;
    v
}

struct Recording {
    events: Vec<String>,
    fail_inspect: bool,
}
impl BatchEffects for Recording {
    fn duplicate(&mut self, m: &BatchMutation<'_>) {
        self.events.push(format!("duplicate:{}:{}", m.index, m.operation));
    }
    fn report(&mut self, metric: &'static str, is_fatal: bool) {
        self.events.push(format!("report:{metric}:{is_fatal}"));
    }
    fn inspect_all(&mut self, mutations: &[BatchMutation<'_>]) -> Result<(), ValidationError> {
        self.events.push(format!("inspect:{}", mutations.len()));
        if self.fail_inspect {
            return Err(ValidationError {
                class: "Error",
                metric: None,
                message: "inspect failed".into(),
            });
        }
        Ok(())
    }
    fn local_warning(&mut self) {
        self.events.push("local_warning".into());
    }
}

pub fn validation_cases(c: &mut Cases) {
    let coll = "regular";
    // External reference: each missing field, empty presence, order.
    let ext_variants = [
        base_external(),
        with(base_external(), "mk", json!(null)),
        with(base_external(), "mk", json!("")),
        with(base_external(), "dp", json!(null)),
        with(base_external(), "dp", json!("")),
        with(base_external(), "sha", json!(null)),
        with(base_external(), "enc", json!(null)),
        with(with(base_external(), "mk", json!(null)), "dp", json!(null)),
        with(with(base_external(), "dp", json!(null)), "sha", json!(null)),
        json!({"mk": null, "dp": null, "handle": "h", "fsb": 9, "sha": null, "enc": null}),
    ];
    for e in ext_variants {
        let expect = match validate_external_reference(coll, &oracle_external(&e)) {
            Ok(()) => "ok".into(),
            Err(err) => verr(&err),
        };
        c.push("validation", "validate.external", json!({"coll": coll, "ext": e}), expect);
    }
    // Mutation: operation/record/record fields, empty blobs, unknown op.
    let rec = base_record();
    let mut_variants = [
        base_mutation(),
        with(base_mutation(), "op", json!(null)),
        with(base_mutation(), "op", json!(1)),
        with(base_mutation(), "op", json!(7)),
        with(base_mutation(), "rp", json!(false)),
        with(base_mutation(), "record", with(rec.clone(), "ip", json!(false))),
        with(base_mutation(), "record", with(rec.clone(), "ib", json!(null))),
        with(base_mutation(), "record", with(rec.clone(), "ib", json!(""))),
        with(base_mutation(), "record", with(rec.clone(), "vp", json!(false))),
        with(base_mutation(), "record", with(rec.clone(), "vb", json!(null))),
        with(base_mutation(), "record", with(rec.clone(), "vb", json!(""))),
        with(base_mutation(), "record", with(rec.clone(), "kp", json!(false))),
        with(base_mutation(), "record", with(rec.clone(), "kid", json!(null))),
        with(base_mutation(), "record", with(rec.clone(), "kid", json!(""))),
        with(with(base_mutation(), "op", json!(null)), "rp", json!(false)),
    ];
    for m in mut_variants {
        let expect = match validate_mutation(coll, &oracle_mutation(&m)) {
            Ok(()) => "ok".into(),
            Err(err) => verr(&err),
        };
        c.push("validation", "validate.mutation", json!({"coll": coll, "mut": m}), expect);
    }
    // Patch: version, exclusion, macs, key, debug, safe version, arms.
    let debug_bytes = to_hex(&oracle_debug(&base_debug()).encode_to_vec());
    let ext_patch = with(with(base_patch(), "ep", json!(true)), "exit", json!(true));
    let patch_variants = [
        base_patch(),
        with(base_patch(), "vp", json!(false)),
        with(base_patch(), "v", json!(null)),
        with(base_patch(), "v", json!(0)),
        with(base_patch(), "v", json!(9007199254740991u64)),
        with(base_patch(), "v", json!(9007199254740992u64)),
        with(base_patch(), "smac", json!(null)),
        with(base_patch(), "smac", json!("")),
        with(base_patch(), "pmac", json!(null)),
        with(base_patch(), "kp", json!(false)),
        with(base_patch(), "kid", json!(null)),
        with(base_patch(), "kid", json!("")),
        with(base_patch(), "exit", json!(true)),
        with(base_patch(), "muts", json!([base_mutation()])),
        with(base_patch(), "muts", json!([with(base_mutation(), "op", json!(null))])),
        with(base_patch(), "debug", json!(debug_bytes)),
        with(base_patch(), "debug", json!("")),
        with(base_patch(), "debug", json!("ffffff")),
        with(
            with(base_patch(), "debug", json!("ffffff")),
            "muts",
            json!([with(base_mutation(), "op", json!(null))]),
        ),
        with(with(base_patch(), "v", json!(9007199254740992u64)), "kp", json!(false)),
        with(
            with(base_patch(), "v", json!(9007199254740992u64)),
            "muts",
            json!([with(base_mutation(), "op", json!(null))]),
        ),
        ext_patch.clone(),
        with(ext_patch.clone(), "ext", with(base_external(), "mk", json!(null))),
        with(ext_patch.clone(), "muts", json!([base_mutation()])),
        with(with(ext_patch.clone(), "muts", json!([base_mutation()])), "pmac", json!(null)),
        with(ext_patch.clone(), "v", json!(9007199254740992u64)),
        with(
            with(ext_patch.clone(), "v", json!(9007199254740992u64)),
            "ext",
            with(base_external(), "enc", json!(null)),
        ),
        with(with(base_patch(), "vp", json!(false)), "smac", json!(null)),
        with(with(base_patch(), "smac", json!(null)), "pmac", json!(null)),
    ];
    for p in patch_variants {
        let oracle = oracle_patch(&p);
        let expect = match validate_patch(coll, &oracle) {
            Ok(v) => format!(
                "ok|external={}|exit={}|debug={}",
                matches!(v.mutation_source(), wacore_appstate::validation::MutationSource::External(_)),
                v.exit_code().is_some(),
                v.debug_data().map(debug_proj).unwrap_or_else(|| "null".into())
            ),
            Err(err) => verr(&err),
        };
        c.push("validation", "validate.patch", json!({"coll": coll, "patch": p}), expect);
    }
    // Snapshot.
    let snap_variants = [
        base_snapshot(),
        with(base_snapshot(), "vp", json!(false)),
        with(base_snapshot(), "v", json!(null)),
        with(base_snapshot(), "v", json!(9007199254740992u64)),
        with(base_snapshot(), "records", json!([base_record()])),
        with(base_snapshot(), "records", json!([with(base_record(), "ip", json!(false))])),
        with(
            base_snapshot(),
            "records",
            json!([base_record(), with(base_record(), "kid", json!(null))]),
        ),
        with(base_snapshot(), "mac", json!(null)),
        with(base_snapshot(), "mac", json!("")),
        with(base_snapshot(), "kp", json!(false)),
        with(base_snapshot(), "kid", json!(null)),
        with(with(base_snapshot(), "mac", json!(null)), "kp", json!(false)),
        with(
            with(base_snapshot(), "v", json!(9007199254740992u64)),
            "mac",
            json!(null),
        ),
    ];
    for s in snap_variants {
        let expect = match validate_snapshot(coll, &oracle_snapshot(&s)) {
            Ok(()) => "ok".into(),
            Err(err) => verr(&err),
        };
        c.push("validation", "validate.snapshot", json!({"coll": coll, "snap": s}), expect);
    }
    // Decoded SET mutations.
    let action = |value: Option<Option<i64>>| -> String {
        let mut a = wa::SyncActionData::default();
        if let Some(ts) = value {
            let mut v = wa::SyncActionValue::default();
            v.timestamp = ts;
            a.value = v.into();
        }
        to_hex(&a.encode_to_vec())
    };
    let set_input = |data: String| {
        json!({
            "index": "[\"archive\",\"1@s.whatsapp.net\"]", "version": 1, "kid": "6b6964",
            "imac": "aa", "vmac": "bb", "coll": coll, "data": data
        })
    };
    let set_variants: Vec<Value> = vec![
        json!([]),
        json!([set_input(action(Some(Some(0))))]),
        json!([set_input(action(Some(Some(1700000000))))]),
        json!([set_input(action(Some(Some(-5))))]),
        json!([set_input(action(None))]),
        json!([set_input(action(Some(None)))]),
        json!([set_input(action(Some(Some(9007199254740991))))]),
        json!([set_input(action(Some(Some(9007199254740992))))]),
        json!([set_input(action(Some(Some(-9007199254740991))))]),
        json!([set_input(action(Some(Some(-9007199254740992))))]),
        json!([set_input("ffffff".into())]),
        json!([set_input(action(Some(Some(7)))), set_input(action(Some(Some(8))))]),
        json!([set_input(action(Some(Some(7)))), set_input(action(None))]),
    ];
    for inputs in set_variants {
        let owned: Vec<(String, Vec<u8>, Vec<u8>, Vec<u8>, Vec<u8>)> = inputs
            .as_array()
            .unwrap()
            .iter()
            .map(|i| {
                (
                    i["index"].as_str().unwrap().to_string(),
                    hex_bytes(i["kid"].as_str().unwrap()),
                    hex_bytes(i["imac"].as_str().unwrap()),
                    hex_bytes(i["vmac"].as_str().unwrap()),
                    hex_bytes(i["data"].as_str().unwrap()),
                )
            })
            .collect();
        let refs: Vec<SetMutationInput<'_>> = owned
            .iter()
            .map(|(index, kid, imac, vmac, data)| SetMutationInput {
                index,
                version: 1,
                key_id: kid,
                index_mac: imac,
                value_mac: vmac,
                collection: coll,
                binary_sync_data: data,
            })
            .collect();
        let expect = match validate_set_mutations(coll, &refs) {
            Ok(out) => format!(
                "ok|{}",
                out.iter().map(|m| m.timestamp.to_string()).collect::<Vec<_>>().join(",")
            ),
            Err(err) => verr(&err),
        };
        c.push(
            "validation",
            "validate.set",
            json!({"coll": coll, "inputs": inputs}),
            expect,
        );
    }
    // Duplicate patch version.
    for versions in [
        vec![],
        vec![1],
        vec![1, 2, 3],
        vec![1, 2, 1],
        vec![5, 5],
        vec![1, 2, 3, 2],
    ] {
        let expect = match validate_no_duplicate_patch_version(versions.iter().copied()) {
            Ok(()) => "ok".into(),
            Err(err) => verr(&err),
        };
        c.push(
            "validation",
            "validate.dup_version",
            json!({"versions": versions}),
            expect,
        );
    }
    // Same-index batch diagnostics.
    let bm = |index: &str, op: i64| json!({"index": index, "op": op});
    let same_variants: Vec<(Vec<Value>, &str, bool)> = vec![
        (vec![], "patch", false),
        (vec![bm("a", 0)], "patch", false),
        (vec![bm("a", 0), bm("a", 1)], "patch", false),
        (vec![bm("a", 0), bm("a", 0)], "patch", false),
        (vec![bm("a", 1), bm("a", 1)], "patch", false),
        (vec![bm("a", 7), bm("a", 7)], "patch", false),
        (vec![bm("a", 0), bm("b", 0), bm("a", 0), bm("b", 0)], "patch", false),
        (vec![bm("a", 0), bm("a", 0)], "snapshot", false),
        (vec![bm("a", 0), bm("a", 0), bm("a", 0)], "snapshot", false),
        (vec![bm("a", 0), bm("a", 0), bm("b", 1), bm("b", 1)], "snapshot", false),
        (vec![bm("a", 0), bm("a", 0)], "snapshot", true),
        (vec![bm("a", 0), bm("a", 0)], "local", false),
        (vec![bm("a", 0), bm("a", 0), bm("a", 0)], "local", false),
        (vec![bm("a", 0), bm("b", 0)], "other:weird", false),
        (vec![bm("a", 0), bm("a", 0)], "other:weird", false),
        (vec![bm("[\"archive\",\"x\"]", 0), bm("[\"archive\",\"x\"]", 0)], "local", false),
    ];
    for (muts, kind, fail_inspect) in same_variants {
        let owned: Vec<(String, i32)> = muts
            .iter()
            .map(|m| (m["index"].as_str().unwrap().to_string(), m["op"].as_i64().unwrap() as i32))
            .collect();
        let refs: Vec<BatchMutation<'_>> = owned
            .iter()
            .map(|(index, op)| BatchMutation {
                index,
                operation: *op,
                binary_sync_data: &[],
                key_id: &[],
            })
            .collect();
        let sync_kind = match kind {
            "patch" => SyncDataType::Patch,
            "snapshot" => SyncDataType::Snapshot,
            "local" => SyncDataType::Local,
            other => SyncDataType::Other(other.strip_prefix("other:").unwrap()),
        };
        let mut effects = Recording { events: vec![], fail_inspect };
        let result = validate_no_same_index(&refs, sync_kind, &mut effects);
        let head = match result {
            Ok(()) => "ok".to_string(),
            Err(err) => verr(&err),
        };
        let expect = format!("{head}|{}", effects.events.join(";"));
        c.push(
            "validation",
            "validate.same_index",
            json!({"muts": muts, "kind": kind, "inspect_fail": fail_inspect}),
            expect,
        );
    }
}

pub fn proto_cases(c: &mut Cases) {
    // Decode: canonical encodings, merges, unknown fields, errors.
    let patch_full = with(
        with(
            with(base_patch(), "muts", json!([base_mutation(), with(base_mutation(), "op", json!(1))])),
            "exit",
            json!(true),
        ),
        "dev",
        json!(3),
    );
    let decode_patch_inputs: Vec<String> = vec![
        to_hex(&oracle_patch(&base_patch()).encode_to_vec()),
        to_hex(&oracle_patch(&patch_full).encode_to_vec()),
        to_hex(&oracle_patch(&with(base_patch(), "ep", json!(true))).encode_to_vec()),
        String::new(),
        "0a00".into(),
        "0a020801".into(),
        "0a0208010a020802".into(),
        "4807".into(),
        "f8072a".into(),
        "1200".into(),
        "1a00".into(),
        "2001".into(),
        "ffffff".into(),
        "0a05aabb".into(),
        "0801".into(),
    ];
    for hex in decode_patch_inputs {
        let bytes = hex_bytes(&hex);
        let expect = match waproto::codec::syncd_patch_decode(&bytes) {
            Ok(p) => format!("ok|{}", patch_proj(&p)),
            Err(e) => format!("err|{e}"),
        };
        c.push("proto", "proto.decode_patch", json!(hex), expect);
    }
    let decode_snapshot_inputs: Vec<String> = vec![
        to_hex(&oracle_snapshot(&base_snapshot()).encode_to_vec()),
        to_hex(
            &oracle_snapshot(&with(base_snapshot(), "records", json!([base_record()])))
                .encode_to_vec(),
        ),
        String::new(),
        "1200".into(),
        "ffffff".into(),
    ];
    for hex in decode_snapshot_inputs {
        let bytes = hex_bytes(&hex);
        let expect = match waproto::codec::syncd_snapshot_decode(&bytes) {
            Ok(s) => format!("ok|{}", snapshot_proj(&s)),
            Err(e) => format!("err|{e}"),
        };
        c.push("proto", "proto.decode_snapshot", json!(hex), expect);
    }
    let ext_full = json!({"mk": "01", "dp": "/v/t62", "handle": "h1", "fsb": 12345, "sha": "02", "enc": "03"});
    let decode_external_inputs: Vec<String> = vec![
        to_hex(&oracle_external(&ext_full).encode_to_vec()),
        to_hex(&oracle_external(&base_external()).encode_to_vec()),
        String::new(),
        "1200".into(),
        "12 01ff".replace(' ', ""),
        "2001".into(),
    ];
    for hex in decode_external_inputs {
        let bytes = hex_bytes(&hex);
        let expect = match waproto::codec::external_blob_reference_decode(&bytes) {
            Ok(r) => format!("ok|{}", external_proj(&r)),
            Err(e) => format!("err|{e}"),
        };
        c.push("proto", "proto.decode_external", json!(hex), expect);
    }
    let decode_debug_inputs: Vec<String> = vec![
        to_hex(&oracle_debug(&base_debug()).encode_to_vec()),
        String::new(),
        "5001".into(),
        "5063".into(),
        "58ff01".into(),
        "ffffff".into(),
    ];
    for hex in decode_debug_inputs {
        let bytes = hex_bytes(&hex);
        let expect = match waproto::codec::patch_debug_data_decode(&bytes) {
            Ok(d) => format!("ok|{}", debug_proj(&d)),
            Err(e) => format!("err|{e}"),
        };
        c.push("proto", "proto.decode_debug", json!(hex), expect);
    }
    let action_full = {
        let mut a = wa::SyncActionData::default();
        a.index = Some(b"[\"archive\",\"x\"]".to_vec());
        let mut v = wa::SyncActionValue::default();
        v.timestamp = Some(1700000000);
        a.value = v.into();
        a.padding = Some(vec![0, 0]);
        a.version = Some(2);
        to_hex(&a.encode_to_vec())
    };
    for hex in [action_full, String::new(), "1200".into(), "12020801".into(), "2001".into()] {
        let bytes = hex_bytes(&hex);
        let expect = match waproto::codec::sync_action_data_decode(&bytes) {
            Ok(a) => {
                let vp = a.value.is_set();
                let vb = a.value.as_option().map(|v| v.encode_to_vec());
                let ts = a.value.as_option().and_then(|v| v.timestamp);
                format!(
                    "ok|{}|{vp}|{}|{}|{}|{}",
                    obytes(&a.index),
                    obytes(&vb),
                    onum(&ts),
                    obytes(&a.padding),
                    onum(&a.version)
                )
            }
            Err(e) => format!("err|{e}"),
        };
        c.push("proto", "proto.decode_action", json!(hex), expect);
    }
    for hex in [
        to_hex(&oracle_record(&base_record()).encode_to_vec()),
        String::new(),
        "0a00".into(),
        "0a020a00".into(),
    ] {
        let bytes = hex_bytes(&hex);
        let expect = match wa::SyncdRecord::decode_from_slice(&bytes) {
            Ok(r) => format!("ok|{}", record_proj(&r)),
            Err(e) => format!("err|{e}"),
        };
        c.push("proto", "proto.decode_record", json!(hex), expect);
    }
    for hex in [
        to_hex(&oracle_mutation(&base_mutation()).encode_to_vec()),
        "0807".into(),
        String::new(),
    ] {
        let bytes = hex_bytes(&hex);
        let expect = match wa::SyncdMutation::decode_from_slice(&bytes) {
            Ok(m) => format!("ok|{}", mutation_proj(&m)),
            Err(e) => format!("err|{e}"),
        };
        c.push("proto", "proto.decode_mutation", json!(hex), expect);
    }
    // Encode: model JSON to oracle wire bytes.
    for p in [base_patch(), patch_full.clone(), with(base_patch(), "ep", json!(true))] {
        let expect = to_hex(&oracle_patch(&p).encode_to_vec());
        c.push("proto", "proto.encode_patch", p, expect);
    }
    for s in [
        base_snapshot(),
        with(base_snapshot(), "records", json!([base_record()])),
    ] {
        let expect = to_hex(&oracle_snapshot(&s).encode_to_vec());
        c.push("proto", "proto.encode_snapshot", s, expect);
    }
    for e in [base_external(), ext_full.clone()] {
        let expect = to_hex(&oracle_external(&e).encode_to_vec());
        c.push("proto", "proto.encode_external", e, expect);
    }
    for d in [base_debug(), with(base_debug(), "platform", json!(null))] {
        let expect = to_hex(&oracle_debug(&d).encode_to_vec());
        c.push("proto", "proto.encode_debug", d, expect);
    }
    c.push(
        "proto",
        "proto.encode_record",
        base_record(),
        to_hex(&oracle_record(&base_record()).encode_to_vec()),
    );
    c.push(
        "proto",
        "proto.encode_mutation",
        base_mutation(),
        to_hex(&oracle_mutation(&base_mutation()).encode_to_vec()),
    );
    let action_json = json!({
        "index": to_hex(b"[\"archive\",\"x\"]"), "vp": true, "vb": "0880e2cfaa06",
        "ts": 1700000000, "pad": "0000", "ver": 2
    });
    {
        let mut a = wa::SyncActionData::default();
        a.index = jhex(&action_json["index"]);
        let vb = hex_bytes(action_json["vb"].as_str().unwrap());
        a.value = wa::SyncActionValue::decode_from_slice(&vb).unwrap().into();
        a.padding = jhex(&action_json["pad"]);
        a.version = action_json["ver"].as_i64().map(|n| n as i32);
        c.push(
            "proto",
            "proto.encode_action",
            action_json,
            to_hex(&a.encode_to_vec()),
        );
    }
}
