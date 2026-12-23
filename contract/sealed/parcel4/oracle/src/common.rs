use serde_json::{json, Value};
use sha2::{Digest, Sha256};

pub fn oracle_info() -> Value {
    json!({
        "repo": "oxidezap/whatsapp-rust",
        "commit": "3c7875effacf5bb2f584f55471f21f4dcb32b895",
        "crates": ["waproto", "wacore/appstate"],
        "blood": "0.0.19"
    })
}

pub fn hex(data: &[u8]) -> String {
    data.iter().map(|b| format!("{b:02x}")).collect()
}

pub fn bytes_desc(data: &[u8]) -> Value {
    json!({"hex": hex(data), "len": data.len(), "sha256": hex(&Sha256::digest(data))})
}

pub fn unhex(s: &str) -> Vec<u8> {
    (0..s.len() / 2)
        .map(|i| u8::from_str_radix(&s[2 * i..2 * i + 2], 16).unwrap())
        .collect()
}

pub fn pattern(n: usize) -> Vec<u8> {
    (0..n).map(|i| ((i * 31 + 7) % 256) as u8).collect()
}

pub fn repeat(byte: u8, n: usize) -> Vec<u8> {
    vec![byte; n]
}

#[derive(Clone, Debug)]
pub enum Tv {
    Bool(bool),
    Enum(i32),
    Int(i64),
    Uint(u64),
    Fixed32(u32),
    Fixed64(u64),
    FloatBits(u32),
    DoubleBits(u64),
    Str(String),
    Bytes(Vec<u8>),
    Msg(String, Vec<TField>),
}

#[derive(Clone, Debug)]
pub struct TField {
    pub num: u32,
    pub val: Tv,
}

pub fn tf(num: u32, val: Tv) -> TField {
    TField { num, val }
}

pub fn signed_kind(msg: &str, num: u32) -> &'static str {
    match (msg, num) {
        ("ClientPayload", 9) | ("ClientPayload", 43) | ("EphemeralSetting", 1) => "sfixed32",
        ("EphemeralSetting", 2) => "sfixed64",
        ("ClientPayload", 14)
        | ("ClientPayload", 24)
        | ("ClientPayload", 36)
        | ("ClientPayload", 37)
        | ("ClientPayload", 45)
        | ("ClientPayload", 46)
        | ("Point", 1)
        | ("Point", 2)
        | ("SyncActionData", 4) => "int32",
        _ => "int64",
    }
}

pub fn unsigned_kind(msg: &str, num: u32) -> &'static str {
    match (msg, num) {
        ("ADVKeyIndexList", 1)
        | ("ADVKeyIndexList", 3)
        | ("ADVKeyIndexList", 4)
        | ("ClientPayload", 16)
        | ("ClientPayload", 18)
        | ("PaymentBackground", 3)
        | ("PaymentBackground", 4)
        | ("SignedPreKeyRecordStructure", 1)
        | ("SyncdPatch", 8) => "uint32",
        _ => {
            if msg == "ClientPayload.UserAgent.AppVersion" {
                "uint32"
            } else {
                "uint64"
            }
        }
    }
}

pub fn tv_json(msg: &str, f: &TField) -> Value {
    match &f.val {
        Tv::Bool(b) => json!({"num": f.num, "kind": "bool", "value": b}),
        Tv::Enum(v) => json!({"num": f.num, "kind": "enum", "value": v}),
        Tv::Int(v) => json!({"num": f.num, "kind": signed_kind(msg, f.num), "value": v.to_string()}),
        Tv::Uint(v) => json!({"num": f.num, "kind": unsigned_kind(msg, f.num), "value": v.to_string()}),
        Tv::Fixed32(v) => json!({"num": f.num, "kind": "fixed32", "value": v}),
        Tv::Fixed64(v) => json!({"num": f.num, "kind": "fixed64", "value": v.to_string()}),
        Tv::FloatBits(v) => json!({"num": f.num, "kind": "float", "value": v}),
        Tv::DoubleBits(v) => {
            json!({"num": f.num, "kind": "double", "value": v.to_string()})
        }
        Tv::Str(s) => json!({"num": f.num, "kind": "string", "value": s}),
        Tv::Bytes(b) => json!({"num": f.num, "kind": "bytes", "value": bytes_desc(b)}),
        Tv::Msg(name, fields) => json!({
            "num": f.num, "kind": "message", "name": name,
            "fields": fields.iter().map(|sf| tv_json(name, sf)).collect::<Vec<_>>()
        }),
    }
}

pub fn fields_json(msg: &str, fields: &[TField]) -> Value {
    Value::Array(fields.iter().map(|f| tv_json(msg, f)).collect())
}

pub fn subfields(f: &TField) -> &Vec<TField> {
    match &f.val {
        Tv::Msg(_, fields) => fields,
        other => panic!("field {} is not a message: {:?}", f.num, other),
    }
}

pub fn subname(f: &TField) -> &str {
    match &f.val {
        Tv::Msg(name, _) => name,
        other => panic!("field {} is not a message: {:?}", f.num, other),
    }
}

pub fn as_bool(f: &TField) -> bool {
    match f.val {
        Tv::Bool(b) => b,
        ref other => panic!("field {} not bool: {:?}", f.num, other),
    }
}

pub fn as_enum(f: &TField) -> i32 {
    match f.val {
        Tv::Enum(v) => v,
        ref other => panic!("field {} not enum: {:?}", f.num, other),
    }
}

pub fn as_int(f: &TField) -> i64 {
    match f.val {
        Tv::Int(v) => v,
        Tv::Enum(v) => i64::from(v),
        ref other => panic!("field {} not int: {:?}", f.num, other),
    }
}

pub fn as_uint(f: &TField) -> u64 {
    match f.val {
        Tv::Uint(v) => v,
        Tv::Int(v) => v as u64,
        ref other => panic!("field {} not uint: {:?}", f.num, other),
    }
}

pub fn as_bytes(f: &TField) -> Vec<u8> {
    match &f.val {
        Tv::Bytes(b) => b.clone(),
        Tv::Str(s) => s.as_bytes().to_vec(),
        ref other => panic!("field {} not bytes: {:?}", f.num, other),
    }
}

pub fn as_str(f: &TField) -> String {
    match &f.val {
        Tv::Str(s) => s.clone(),
        Tv::Bytes(b) => String::from_utf8(b.clone()).unwrap(),
        ref other => panic!("field {} not string: {:?}", f.num, other),
    }
}

pub fn err_json_decode(e: &waproto::protobuf::DecodeError) -> Value {
    use waproto::protobuf::DecodeError as D;
    let msg = e.to_string();
    let debug = format!("{e:?}");
    match e {
        D::UnexpectedEof => json!({"code": "UnexpectedEof", "message": msg, "debug": debug}),
        D::VarintTooLong => json!({"code": "VarintTooLong", "message": msg, "debug": debug}),
        D::InvalidWireType(w) => {
            json!({"code": "InvalidWireType", "message": msg, "debug": debug, "wire_type": w})
        }
        D::InvalidFieldNumber => {
            json!({"code": "InvalidFieldNumber", "message": msg, "debug": debug})
        }
        D::MessageTooLarge => {
            json!({"code": "MessageTooLarge", "message": msg, "debug": debug})
        }
        D::WireTypeMismatch { field_number, expected, actual } => json!({
            "code": "WireTypeMismatch", "message": msg, "debug": debug,
            "field_number": field_number, "expected": expected, "actual": actual
        }),
        D::InvalidUtf8 => json!({"code": "InvalidUtf8", "message": msg, "debug": debug}),
        D::RecursionLimitExceeded => {
            json!({"code": "RecursionLimitExceeded", "message": msg, "debug": debug})
        }
        D::InvalidEndGroup(n) => {
            json!({"code": "InvalidEndGroup", "message": msg, "debug": debug, "field_number": n})
        }
        D::InvalidMessageSet(s) => {
            json!({"code": "InvalidMessageSet", "message": msg, "debug": debug, "reason": s})
        }
        D::UnknownFieldLimitExceeded => {
            json!({"code": "UnknownFieldLimitExceeded", "message": msg, "debug": debug})
        }
        D::ElementMemoryLimitExceeded => {
            json!({"code": "ElementMemoryLimitExceeded", "message": msg, "debug": debug})
        }
        D::Custom(s) => {
            json!({"code": "Custom", "message": msg, "debug": debug, "reason": s})
        }
        _ => json!({"code": "Unknown", "message": msg, "debug": debug}),
    }
}

pub fn err_json_encode(e: &waproto::protobuf::EncodeError) -> Value {
    use waproto::protobuf::EncodeError as E;
    let msg = e.to_string();
    let debug = format!("{e:?}");
    match e {
        E::MessageTooLarge => {
            json!({"code": "MessageTooLarge", "message": msg, "debug": debug})
        }
        E::ExceedsBudget { len, max_bytes } => json!({
            "code": "ExceedsBudget", "message": msg, "debug": debug,
            "len": len, "max_bytes": max_bytes
        }),
        _ => json!({"code": "Unknown", "message": msg, "debug": debug}),
    }
}

pub fn err_json_appstate(e: &wacore_appstate::AppStateError) -> Value {
    use wacore_appstate::AppStateError as A;
    let msg = e.to_string();
    let debug = format!("{e:?}");
    let code = match e {
        A::MissingPreviousSetValueOperation => "MissingPreviousSetValueOperation",
        A::MismatchingLTHash => "MismatchingLTHash",
        A::MismatchingContentMAC => "MismatchingContentMAC",
        A::MismatchingIndexMAC => "MismatchingIndexMAC",
        A::KeyNotFound => "KeyNotFound",
        A::MissingValueBlob => "MissingValueBlob",
        A::ValueBlobTooShort => "ValueBlobTooShort",
        A::DecryptionFailed => "DecryptionFailed",
        A::DecodeFailed => "DecodeFailed",
        A::MissingIndexMAC => "MissingIndexMAC",
        A::MissingKeyId => "MissingKeyId",
        A::SnapshotMACMismatch => "SnapshotMACMismatch",
        A::SnapshotMACMissing => "SnapshotMACMissing",
        A::PatchSnapshotMACMismatch => "PatchSnapshotMACMismatch",
        A::PatchMACMismatch => "PatchMACMismatch",
        A::PatchVersionMismatch { .. } => "PatchVersionMismatch",
        A::DuplicateIndexInPatch => "DuplicateIndexInPatch",
        A::UnsupportedSyncdOperation(_) => "UnsupportedSyncdOperation",
        _ => "Unknown",
    };
    let mut obj = json!({"code": code, "message": msg, "debug": debug});
    if let A::PatchVersionMismatch { expected, got } = e {
        obj["expected"] = json!(expected);
        obj["got"] = json!(got);
    }
    if let A::UnsupportedSyncdOperation(op) = e {
        obj["operation"] = json!(op);
    }
    obj
}

pub struct Checks {
    pub list: Vec<Value>,
}

impl Checks {
    pub fn new() -> Self {
        Checks { list: Vec::new() }
    }

    pub fn reg(&mut self, kind: &str, fixture: &str, case: Option<&str>, assert: &str) {
        self.list.push(json!({
            "kind": kind,
            "fixture": fixture,
            "case": case,
            "assert": assert,
        }));
    }

    pub fn finish(&self, dir: &std::path::Path) {
        let mut by_kind = serde_json::Map::new();
        for c in &self.list {
            let k = c["kind"].as_str().unwrap();
            let entry = by_kind.entry(k.to_string()).or_insert_with(|| json!(0));
            *entry = json!(entry.as_u64().unwrap() + 1);
        }
        let checks: Vec<Value> = self
            .list
            .iter()
            .enumerate()
            .map(|(i, c)| {
                let mut c = c.clone();
                c["n"] = json!(i + 1);
                c["id"] = json!(format!("P4-{:03}", i + 1));
                c
            })
            .collect();
        let total = checks.len();
        let doc = json!({
            "oracle": oracle_info(),
            "total": total,
            "by_kind": by_kind,
            "checks": checks,
        });
        std::fs::write(
            dir.join("checks.json"),
            serde_json::to_string_pretty(&doc).unwrap() + "\n",
        )
        .unwrap();
        let mut md = String::from(
            "# Parcel 4 checks\n\nGenerated by the oracle extractor from checks.json.\n\n| ID | Kind | Fixture | Case | Assert |\n|---|---|---|---|---|\n",
        );
        for c in &checks {
            md.push_str(&format!(
                "| {} | {} | {} | {} | {} |\n",
                c["id"].as_str().unwrap(),
                c["kind"].as_str().unwrap(),
                c["fixture"].as_str().unwrap(),
                c["case"].as_str().unwrap_or("-"),
                c["assert"].as_str().unwrap().replace('|', "/"),
            ));
        }
        std::fs::write(dir.join("checks.md"), md).unwrap();
    }
}
