use crate::common::{C, Checks, jid, nd, node_json};
use serde_json::{json, Value};
use wacore::client::context::GroupRoutingInfo;
use wacore::send::{assemble_status_participants, ensure_status_participants};
use wacore_binary::Node;

fn routing(participants: Vec<String>) -> GroupRoutingInfo {
    let parts: Vec<Value> = participants
        .iter()
        .map(|s| serde_json::to_value(jid(s)).unwrap())
        .collect();
    let doc = json!({
        "participants": parts,
        "addressing_mode": "pn",
        "is_community_announce": null,
        "lid_to_pn_map": {},
    });
    serde_json::from_value(doc).expect("GroupRoutingInfo from serde shape")
}

pub fn gen(out: &std::path::Path, checks: &mut Checks) {
    struct ECase {
        id: &'static str,
        stanza: Node,
        participants: Vec<&'static str>,
    }
    let to = |jid_s: &'static str| nd("to", &[("jid", jid_s)], C::None);
    let cases: Vec<ECase> = vec![
        ECase {
            id: "status.ensure_no_children",
            stanza: nd("message", &[("id", "S1"), ("to", "status@broadcast")], C::None),
            participants: vec!["15550000601:3@s.whatsapp.net", "15550000602@s.whatsapp.net"],
        },
        ECase {
            id: "status.ensure_inserts_first",
            stanza: nd(
                "message",
                &[("id", "S2")],
                C::Nodes(vec![nd("enc", &[("type", "skmsg")], C::Bytes(vec![1]))]),
            ),
            participants: vec!["15550000603@s.whatsapp.net"],
        },
        ECase {
            id: "status.ensure_extends_existing",
            stanza: nd(
                "message",
                &[("id", "S3")],
                C::Nodes(vec![
                    nd(
                        "participants",
                        &[],
                        C::Nodes(vec![
                            to("15550000601:0@s.whatsapp.net"),
                            nd("other", &[("jid", "15550000609@s.whatsapp.net")], C::None),
                            nd("to", &[], C::None),
                        ]),
                    ),
                    nd("enc", &[("type", "skmsg")], C::Bytes(vec![2])),
                ]),
            ),
            participants: vec!["15550000601@s.whatsapp.net", "15550000602@s.whatsapp.net"],
        },
        ECase {
            id: "status.ensure_bytes_participants_replaced",
            stanza: nd(
                "message",
                &[("id", "S4")],
                C::Nodes(vec![nd("participants", &[], C::Bytes(vec![7, 7]))]),
            ),
            participants: vec!["15550000604@s.whatsapp.net"],
        },
        ECase {
            id: "status.ensure_bytes_participants_kept_when_no_additions",
            stanza: nd(
                "message",
                &[("id", "S5")],
                C::Nodes(vec![
                    nd("participants", &[], C::Bytes(vec![8, 8])),
                    nd("to", &[("jid", "15550000605@s.whatsapp.net")], C::None),
                ]),
            ),
            participants: vec![],
        },
        ECase {
            id: "status.ensure_stanza_bytes_replaced",
            stanza: nd("message", &[("id", "S6")], C::Bytes(vec![9, 9, 9])),
            participants: vec!["15550000606@s.whatsapp.net"],
        },
        ECase {
            id: "status.ensure_duplicate_participants_kept",
            stanza: nd("message", &[("id", "S7")], C::Nodes(vec![])),
            participants: vec!["15550000607@s.whatsapp.net", "15550000607:2@s.whatsapp.net"],
        },
    ];
    let mut fixtures: Vec<Value> = Vec::new();
    for case in &cases {
        let info = routing(
            case.participants.iter().map(|s| s.to_string()).collect(),
        );
        let got = ensure_status_participants(case.stanza.clone(), &info);
        fixtures.push(json!({
            "id": case.id,
            "op": "ensure",
            "stanza": node_json(&case.stanza),
            "participants": case.participants,
            "expect": node_json(&got),
        }));
        checks.reg(
            "status.ensure",
            "status.json",
            Some(case.id),
            "ensure_status_participants output node matches oracle",
        );
    }

    let many: Vec<String> = (0..70).map(|i| format!("100000{i:04}@s.whatsapp.net")).collect();
    let mut many_inputs: Vec<Option<String>> = many.iter().map(|s| Some(s.clone())).collect();
    many_inputs.push(Some("1000000000@s.whatsapp.net".to_string()));
    many_inputs.push(Some("1000000069@lid".to_string()));
    let assocases: Vec<(String, Vec<Option<String>>, String)> = vec![
        (
            "status.assemble_dedup_and_anchor".into(),
            vec![
                Some("15550000701:2@s.whatsapp.net".into()),
                None,
                Some("15550000702@s.whatsapp.net".into()),
                Some("15550000701@lid".into()),
            ],
            "888@lid".into(),
        ),
        (
            "status.assemble_own_already_present".into(),
            vec![Some("888@lid".into()), Some("15550000703@s.whatsapp.net".into())],
            "888@s.whatsapp.net".into(),
        ),
        (
            "status.assemble_empty_error".into(),
            vec![None, None],
            "888@lid".into(),
        ),
        (
            "status.assemble_empty_list_error".into(),
            vec![],
            "888@lid".into(),
        ),
        (
            "status.assemble_many_dedup".into(),
            many_inputs.clone(),
            "999999@lid".into(),
        ),
    ];
    for (id, inputs, own_lid) in &assocases {
        let resolved: Vec<Option<_>> = inputs
            .iter()
            .map(|o| o.as_ref().map(|s| jid(s)))
            .collect();
        let got = assemble_status_participants(resolved, &jid(own_lid));
        let expect = match &got {
            Ok(list) => json!({"ok": true, "jids": list.iter().map(|j| j.to_string()).collect::<Vec<_>>()}),
            Err(e) => json!({"ok": false, "error": {"message": e.to_string()}}),
        };
        fixtures.push(json!({
            "id": id,
            "op": "assemble",
            "resolved": inputs,
            "own_lid": own_lid,
            "expect": expect,
        }));
        checks.reg(
            "status.assemble",
            "status.json",
            Some(id),
            "assemble_status_participants dedup by user and own-lid anchor match oracle",
        );
    }
    let doc = json!({"oracle": crate::common::oracle_info(), "cases": fixtures});
    crate::common::write_fixture(out, "status.json", &doc);
}
