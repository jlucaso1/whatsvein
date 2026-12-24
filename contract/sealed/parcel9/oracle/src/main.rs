// Oracle extractor for parcel 9. Designer inputs are the case shapes
// below; every expected value is produced by running the oracle.
use serde_json::{Value, json};
use std::collections::BTreeMap;
use std::path::PathBuf;
mod node_record_cases;
mod patches_cases;
mod schemas_cases;
mod validation_cases;

pub struct Cases {
    pub files: BTreeMap<&'static str, Vec<Value>>,
}

impl Cases {
    pub fn push(&mut self, file: &'static str, kind: &str, input: Value, expect: String) {
        self.files.entry(file).or_default().push(json!({
            "kind": kind, "input": input, "expect": expect,
        }));
    }
}

fn main() {
    let out = PathBuf::from(std::env::args().nth(1).expect("fixtures dir arg"));
    std::fs::create_dir_all(&out).unwrap();
    let mut cases = Cases { files: BTreeMap::new() };
    schemas_cases::schemas_cases(&mut cases);
    validation_cases::validation_cases(&mut cases);
    validation_cases::proto_cases(&mut cases);
    patches_cases::processor_cases(&mut cases);
    patches_cases::collect_cases(&mut cases);
    node_record_cases::node_cases(&mut cases);
    node_record_cases::record_crypto_cases(&mut cases);

    let mut checks: Vec<Value> = Vec::new();
    let mut md = String::from("# Checks parcel 9\n\n");
    let mut n = 0usize;
    // Stable slice order keeps earlier check ids fixed as slices land.
    let mut order: Vec<&str> = vec!["schemas", "validation", "proto", "patches"];
    for file in cases.files.keys() {
        if !order.contains(file) {
            order.push(file);
        }
    }
    for file in order {
        let Some(list) = cases.files.get(file) else { continue };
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
