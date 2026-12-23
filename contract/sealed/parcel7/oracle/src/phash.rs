use crate::common::{Checks, jid};
use serde_json::json;
use wacore::messages::MessageUtils;

pub fn gen(out: &std::path::Path, checks: &mut Checks) {
    let lists: Vec<(&str, Vec<&str>)> = vec![
        ("phash.empty", vec![]),
        (
            "phash.single_pn_device",
            vec!["15550000101:3@s.whatsapp.net"],
        ),
        (
            "phash.unsorted_mixed",
            vec!["15550000103@s.whatsapp.net", "999@lid", "15550000102:1@s.whatsapp.net"],
        ),
        (
            "phash.duplicates_kept",
            vec!["15550000101@s.whatsapp.net", "15550000101@s.whatsapp.net"],
        ),
        ("phash.server_only", vec!["@lid"]),
        (
            "phash.group_and_agent_ignored",
            vec!["120363000000000001@g.us", "999.7@interop"],
        ),
    ];
    let mut cases = Vec::new();
    for (id, list) in &lists {
        let devices: Vec<_> = list.iter().map(|s| jid(s)).collect();
        let refs: Vec<_> = devices.iter().collect();
        let hash = MessageUtils::participant_list_hash(refs.iter().copied()).unwrap();
        let reversed: Vec<String> = {
            let mut r: Vec<_> = devices.iter().collect();
            r.reverse();
            r.iter().map(|j| j.to_string()).collect()
        };
        cases.push(json!({
            "id": id,
            "participants": list,
            "expect": hash.to_string(),
            "expect_reversed_same": reversed,
        }));
        checks.reg(
            "phash.hash",
            "phash.json",
            Some(id),
            "participant_list_hash matches oracle (sorted phash forms, sha256, 2: base64)",
        );
    }
    let devs: Vec<_> = ["15550000101@s.whatsapp.net", "999@lid"]
        .iter()
        .map(|s| jid(s))
        .collect();
    let good = MessageUtils::participant_list_hash(devs.iter()).unwrap().to_string();
    for (id, expected, want) in [
        ("phash.validate_ok", good.as_str(), true),
        ("phash.validate_bad", "2:AAAAAAAA", false),
        ("phash.validate_empty_list", "2:47DEQpj8", false),
    ] {
        cases.push(json!({
            "id": id,
            "participants": ["15550000101@s.whatsapp.net", "999@lid"],
            "validate_expected": expected,
            "expect_validate": want && id == "phash.validate_ok",
        }));
        if id == "phash.validate_empty_list" {
            cases.last_mut().unwrap()["participants"] = json!([]);
            cases.last_mut().unwrap()["expect_validate"] =
                json!(MessageUtils::validate_bcl_hash(&[], expected));
        }
        checks.reg(
            "phash.validate",
            "phash.json",
            Some(id),
            "validate_bcl_hash equals hash equality against oracle",
        );
    }
    let doc = json!({"oracle": crate::common::oracle_info(), "cases": cases});
    crate::common::write_fixture(out, "phash.json", &doc);
}
