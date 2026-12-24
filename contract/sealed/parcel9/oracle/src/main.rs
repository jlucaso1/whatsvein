// Oracle extractor for parcel 9. Designer inputs are the case shapes
// below; every expected value is produced by running the oracle.
use serde_json::{Value, json};
use std::collections::BTreeMap;
use std::path::PathBuf;
use std::str::FromStr;
use wacore_appstate::processor::{is_known_app_state_command, sanitize_command};
use wacore_appstate::schemas::{self, IndexPart, Schema, WAPatchName};
use wacore_appstate::schemas_unlisted;

fn part_proj(p: &IndexPart) -> String {
    match p {
        IndexPart::Literal { value } => format!("Literal:{value}"),
        IndexPart::Jid { name } => format!("Jid:{name}"),
        IndexPart::BoolString { name } => format!("BoolString:{name}"),
        IndexPart::JidOrZero { name } => format!("JidOrZero:{name}"),
        IndexPart::Enum { name, proto_enum } => format!("Enum:{name}:{proto_enum}"),
        IndexPart::StringPart { name } => format!("StringPart:{name}"),
        IndexPart::Unknown { name } => format!("Unknown:{name}"),
        _ => "Other:?".to_string(),
    }
}

fn schema_proj(s: &Schema) -> String {
    let enums: Vec<String> = s
        .value_enum_fields
        .iter()
        .map(|(f, e)| format!("{f}={e}"))
        .collect();
    let parts: Vec<String> = s.index_parts.iter().map(part_proj).collect();
    format!(
        "{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}",
        s.key,
        s.name,
        s.module,
        s.collection.as_str(),
        s.version,
        s.scope.as_str(),
        s.value_field.unwrap_or("null"),
        s.value_proto_type.unwrap_or("null"),
        enums.join(","),
        s.chat_jid_index.map(|i| i.to_string()).unwrap_or("null".into()),
        parts.join(",")
    )
}

fn opt_schema_proj(s: Option<&Schema>) -> String {
    s.map(schema_proj).unwrap_or_else(|| "null".into())
}

struct Cases {
    files: BTreeMap<&'static str, Vec<Value>>,
}

impl Cases {
    fn push(&mut self, file: &'static str, kind: &str, input: Value, expect: String) {
        self.files.entry(file).or_default().push(json!({
            "kind": kind, "input": input, "expect": expect,
        }));
    }
}

fn schemas_cases(c: &mut Cases) {
    for s in schemas::ALL {
        c.push("schemas", "schema.entry", json!(s.key), opt_schema_proj(schemas::by_name(s.key)));
        c.push(
            "schemas",
            "schema.wire_entry",
            json!(s.name),
            opt_schema_proj(schemas::ALL.iter().find(|x| x.name == s.name)),
        );
        c.push(
            "schemas",
            "schema.known_command",
            json!(s.name),
            is_known_app_state_command(s.name).to_string(),
        );
    }
    for key in ["", "Nope", "agent", "Agent ", "LabelMessage", "label_message"] {
        c.push("schemas", "schema.entry", json!(key), opt_schema_proj(schemas::by_name(key)));
        c.push(
            "schemas",
            "schema.wire_entry",
            json!(key),
            opt_schema_proj(schemas::ALL.iter().find(|x| x.name == key)),
        );
    }
    c.push(
        "schemas",
        "schema.all",
        json!(null),
        format!(
            "{}:{}",
            schemas::ALL.len(),
            schemas::ALL.iter().map(|s| s.key).collect::<Vec<_>>().join(",")
        ),
    );
    c.push(
        "schemas",
        "schema.collections",
        json!(null),
        schemas::COLLECTIONS.iter().map(|x| x.as_str()).collect::<Vec<_>>().join(","),
    );
    for name in [
        "critical_block", "critical_unblock_low", "regular", "regular_high",
        "regular_low", "unknown", "", "Regular", "regular ", "critical",
    ] {
        let p = WAPatchName::from_str(name).unwrap_or(WAPatchName::Unknown);
        c.push(
            "schemas",
            "schema.patch_name",
            json!(name),
            format!("{}:{}", p.as_str(), p.reservation_rank()),
        );
    }
    let lm = &schemas_unlisted::LABEL_MESSAGE;
    c.push(
        "schemas",
        "schema.label_message",
        json!(null),
        format!(
            "{}|in_all={}",
            schema_proj(lm),
            schemas::ALL.iter().any(|s| s.name == lm.name)
        ),
    );
    for cmd in ["pin", "mark_chat_as_read", "label_message", "", "archive ", "Archive", "pin_v1", "unknown"] {
        c.push(
            "schemas",
            "schema.known_command",
            json!(cmd),
            is_known_app_state_command(cmd).to_string(),
        );
    }
    let long: String = "a".repeat(60);
    let exact: String = "b".repeat(48);
    let over: String = "c".repeat(49);
    for s in [
        "".to_string(),
        "archive".into(),
        long,
        exact,
        over,
        "a\u{0}b\u{1f}c\u{7f}d\u{9f}e".into(),
        "x\u{61c}y\u{200e}z\u{200f}".into(),
        "x\u{2028}y\u{2029}z\u{202a}w\u{202e}v".into(),
        "x\u{2066}y\u{206f}z\u{2065}w".into(),
        "héllo\u{1f600}world".into(),
        "\u{1f600}".repeat(49),
        "\u{1f600}".repeat(48),
        "tab\tnewline\n".into(),
    ] {
        let expect = sanitize_command(&s);
        c.push("schemas", "schema.sanitize", json!(s), expect);
    }
    // Schema::new defaults, via a host-defined schema.
    let custom = Schema::new(
        "Custom",
        "custom",
        "Host",
        schemas::Collection::Regular,
        1,
        schemas::Scope::Account,
        &[IndexPart::Literal { value: "custom" }],
    );
    c.push("schemas", "schema.new", json!(null), schema_proj(&custom));
}

fn main() {
    let out = PathBuf::from(std::env::args().nth(1).expect("fixtures dir arg"));
    std::fs::create_dir_all(&out).unwrap();
    let mut cases = Cases { files: BTreeMap::new() };
    schemas_cases(&mut cases);

    let mut checks: Vec<Value> = Vec::new();
    let mut md = String::from("# Checks parcel 9\n\n");
    let mut n = 0usize;
    for (file, list) in &cases.files {
        std::fs::write(
            out.join(format!("{file}.json")),
            serde_json::to_string_pretty(&json!({ "cases": list })).unwrap() + "\n",
        )
        .unwrap();
        for (i, case) in list.iter().enumerate() {
            n += 1;
            let id = format!("P9-{n}");
            let kind = case["kind"].as_str().unwrap();
            checks.push(json!({"id": id, "kind": kind, "fixture": file, "index": i}));
            md.push_str(&format!("- {id} {kind} {file}[{i}]\n"));
        }
    }
    let parent = out.parent().unwrap();
    std::fs::write(
        parent.join("checks.json"),
        serde_json::to_string_pretty(&json!({ "checks": checks })).unwrap() + "\n",
    )
    .unwrap();
    std::fs::write(parent.join("checks.md"), md).unwrap();
    println!("extracted {n} checks");
}
