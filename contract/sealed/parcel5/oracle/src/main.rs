mod cases_a;
mod cases_b;
mod craft;
mod proj;

use proj::Ctx;
use serde_json::{json, Value};
use std::collections::BTreeMap;
use std::path::PathBuf;

pub struct Reg {
    pub checks: Vec<Value>,
}

impl Reg {
    pub fn add(&mut self, kind: &str, fixture: &str, case: &str, assert: &str) {
        let n = self.checks.len() + 1;
        self.checks.push(json!({
            "id": format!("P5-{n:03}"),
            "n": n,
            "kind": kind,
            "fixture": fixture,
            "case": case,
            "assert": assert,
        }));
    }
}

fn main() {
    let out_dir = PathBuf::from(std::env::args().nth(1).expect("fixtures dir argument"));
    std::fs::create_dir_all(&out_dir).unwrap();
    let ctx = Ctx { crypto: wacore_libsignal::engine::RustCrypto };
    let mut reg = Reg { checks: Vec::new() };
    let mut files: Vec<(String, Value)> = Vec::new();
    files.extend(cases_a::build(&ctx, &mut reg));
    files.extend(cases_b::build(&ctx, &mut reg));

    let mut by_kind: BTreeMap<String, u64> = BTreeMap::new();
    for check in &reg.checks {
        *by_kind.entry(check["kind"].as_str().unwrap().to_string()).or_insert(0) += 1;
    }
    let checks_json = json!({
        "by_kind": by_kind.iter().map(|(k, v)| (k.clone(), json!(v))).collect::<serde_json::Map<_, _>>(),
        "checks": reg.checks,
    });
    let root_dir = out_dir.parent().expect("contract dir").to_path_buf();
    std::fs::write(root_dir.join("checks.json"), serde_json::to_string_pretty(&checks_json).unwrap() + "\n").unwrap();
    let mut md = String::from("# Sealed checks parcel 5\n\n| ID | Kind | Fixture | Case | Assert |\n|---|---|---|---|---|\n");
    for check in &reg.checks {
        md.push_str(&format!(
            "| {} | {} | {} | {} | {} |\n",
            check["id"].as_str().unwrap(),
            check["kind"].as_str().unwrap(),
            check["fixture"].as_str().unwrap(),
            check["case"].as_str().unwrap(),
            check["assert"].as_str().unwrap().replace('|', "/"),
        ));
    }
    std::fs::write(root_dir.join("checks.md"), md).unwrap();

    for (name, value) in &files {
        std::fs::write(out_dir.join(name), serde_json::to_string_pretty(value).unwrap() + "\n").unwrap();
    }
    println!("wrote {} fixtures, {} checks", files.len(), reg.checks.len());
}
