use crate::common::{C, Checks, hex, jid, nd, node_json, opt_jid};
use serde_json::{json, Value};
use wacore::messages::parse_message_info;
use wacore::types::message::MessageInfo;
use wacore_binary::Node;
use wacore_binary::builder::NodeBuilder;

fn info_json(info: &MessageInfo) -> Value {
    let s = &info.source;
    let meta = match &info.meta_info {
        None => Value::Null,
        Some(m) => json!({
            "is_group_status": m.is_group_status,
            "session_scope": m.session_scope.as_ref().map(|v| v.to_string()),
            "content_type": m.content_type.as_ref().map(|v| v.to_string()),
            "appdata": m.appdata.as_ref().map(|v| v.to_string()),
            "target_id": m.target_id.as_ref().map(|v| v.to_string()),
            "target_sender": opt_jid(&m.target_sender),
            "target_chat": opt_jid(&m.target_chat),
            "thread_message_id": m.thread_message_id.as_ref().map(|v| v.to_string()),
            "thread_message_sender_jid": opt_jid(&m.thread_message_sender_jid),
            "poll_type": m.poll_type.map(|p| p.as_str().to_string()),
            "reporting_tag": m.reporting_tag.as_ref().map(|b| hex(b)),
            "reporting_token": m.reporting_token.as_ref().map(|b| hex(b)),
            "reporting_token_version": m.reporting_token_version,
            "scheduled": match &m.scheduled {
                None => Value::Null,
                Some(sc) => json!({
                    "reveal_key_id": sc.reveal_key_id.to_string(),
                    "scheduled_at": sc.scheduled_at,
                    "reveal_key": sc.reveal_key.as_ref().map(|k| hex(k.as_bytes())),
                }),
            },
        }),
    };
    let bot = match &info.bot_info {
        None => Value::Null,
        Some(b) => json!({
            "edit_type": b.edit_type.map(|e| e.as_str().to_string()),
            "edit_target_id": b.edit_target_id.as_ref().map(|v| v.to_string()),
            "edit_sender_timestamp_ms": b.edit_sender_timestamp_ms.map(|t| t.as_millis()),
        }),
    };
    json!({
        "is_status_stanza": info.is_status_stanza,
        "id": info.id.to_string(),
        "chat": s.chat.to_string(),
        "sender": s.sender.to_string(),
        "is_from_me": s.is_from_me,
        "is_group": s.is_group,
        "addressing_mode": s.addressing_mode.map(|a| a.as_str().to_string()),
        "sender_alt": opt_jid(&s.sender_alt),
        "recipient_alt": opt_jid(&s.recipient_alt),
        "broadcast_list_owner": opt_jid(&s.broadcast_list_owner),
        "recipient": opt_jid(&s.recipient),
        "bcl_participants": info.bcl_participants.iter().map(|j| j.to_string()).collect::<Vec<_>>(),
        "server_id": info.server_id,
        "newsletter_server_id": info.newsletter_server_id,
        "type": info.r#type.as_ref().map(|t| t.as_str().to_string()),
        "push_name": info.push_name.to_string(),
        "timestamp": info.timestamp.as_secs(),
        "category": info.category.as_str().to_string(),
        "edit": info.edit.as_str().to_string(),
        "is_offline": info.is_offline,
        "server_timestamp_us": info.server_timestamp_us,
        "verified_level": info.verified_level,
        "verified_name_serial": info.verified_name_serial,
        "peer_recipient_pn": opt_jid(&info.peer_recipient_pn),
        "meta": meta,
        "bot": bot,
    })
}

struct Case {
    id: &'static str,
    own: &'static str,
    own_lid: Option<&'static str>,
    node: Node,
}

fn base<'a>(attrs: &[(&'static str, &'a str)]) -> Vec<(&'static str, &'a str)> {
    let mut v: Vec<(&'static str, &str)> = vec![("id", "M1"), ("t", "1700000000")];
    v.extend_from_slice(attrs);
    v
}

pub fn gen(out: &std::path::Path, checks: &mut Checks) {
    let own = "15550000001@s.whatsapp.net";
    let own_lid = "100000000000002@lid";
    let mut cases: Vec<Case> = Vec::new();
    let mut add = |id: &'static str, node: Node| {
        cases.push(Case { id, own, own_lid: Some(own_lid), node });
    };
    add(
        "info.dm_lid_sender_pn_alt",
        nd(
            "message",
            &base(&[
                ("from", "999888777@lid"),
                ("sender_pn", "15550000999@s.whatsapp.net"),
                ("sender_lid", "111@lid"),
                ("type", "text"),
                ("notify", "Ann"),
            ]),
            C::None,
        ),
    );
    add(
        "info.dm_pn_sender_lid_alt",
        nd(
            "message",
            &base(&[
                ("from", "15550000998@s.whatsapp.net"),
                ("sender_lid", "222@lid"),
                ("sender_pn", "15550000997@s.whatsapp.net"),
            ]),
            C::None,
        ),
    );
    add(
        "info.dm_own_pn_recipient",
        nd(
            "message",
            &base(&[
                ("from", "15550000001:4@s.whatsapp.net"),
                ("recipient", "15550000002:2@s.whatsapp.net"),
            ]),
            C::None,
        ),
    );
    add(
        "info.dm_own_lid_recipient_alt",
        nd(
            "message",
            &base(&[
                ("from", "100000000000002@lid"),
                ("recipient", "333@lid"),
                ("peer_recipient_pn", "15550000333@s.whatsapp.net"),
            ]),
            C::None,
        ),
    );
    add(
        "info.dm_own_no_recipient",
        nd("message", &base(&[("from", own)]), C::None),
    );
    add(
        "info.dm_own_pn_recipient_no_alt",
        nd(
            "message",
            &base(&[
                ("from", "100000000000002@lid"),
                ("recipient", "15550000334@s.whatsapp.net"),
                ("peer_recipient_pn", "15550000335@s.whatsapp.net"),
            ]),
            C::None,
        ),
    );
    add(
        "info.dm_own_recipient_bad",
        nd(
            "message",
            &base(&[("from", own), ("recipient", "bad@@x")]),
            C::None,
        ),
    );
    add(
        "info.group_pn_mode",
        nd(
            "message",
            &base(&[
                ("from", "120363000000000001@g.us"),
                ("participant", "15550000111:7@s.whatsapp.net"),
                ("participant_lid", "444@lid"),
                ("participant_pn", "15550000112@s.whatsapp.net"),
                ("addressing_mode", "pn"),
            ]),
            C::None,
        ),
    );
    add(
        "info.group_lid_mode_own",
        nd(
            "message",
            &base(&[
                ("from", "120363000000000001@g.us"),
                ("participant", "100000000000002:1@lid"),
                ("participant_pn", "15550000001@s.whatsapp.net"),
                ("participant_lid", "555@lid"),
                ("addressing_mode", "lid"),
            ]),
            C::None,
        ),
    );
    add(
        "info.group_no_mode",
        nd(
            "message",
            &base(&[
                ("from", "120363000000000001@g.us"),
                ("participant", "15550000111@s.whatsapp.net"),
                ("participant_pn", "15550000112@s.whatsapp.net"),
            ]),
            C::None,
        ),
    );
    add(
        "info.group_bad_mode",
        nd(
            "message",
            &base(&[
                ("from", "120363000000000001@g.us"),
                ("participant", "15550000111@s.whatsapp.net"),
                ("participant_lid", "444@lid"),
                ("addressing_mode", "carrier-pigeon"),
            ]),
            C::None,
        ),
    );
    add(
        "info.group_missing_participant",
        nd("message", &base(&[("from", "120363000000000001@g.us")]), C::None),
    );
    let bcl_children = nd(
        "participants",
        &[],
        C::Nodes(vec![
            nd("to", &[("jid", "15550000201@s.whatsapp.net")], C::None),
            nd("to", &[("jid", "not a jid")], C::None),
            nd("to", &[("jid", "666@lid")], C::None),
            nd("x", &[("jid", "777@lid")], C::None),
        ]),
    );
    add(
        "info.broadcast_status",
        nd(
            "message",
            &base(&[
                ("from", "status@broadcast"),
                ("participant", "888@lid"),
                ("participant_pn", "15550000888@s.whatsapp.net"),
                ("participant_lid", "999@lid"),
            ]),
            C::Nodes(vec![bcl_children.clone()]),
        ),
    );
    add(
        "info.broadcast_list",
        nd(
            "message",
            &base(&[
                ("from", "12345@broadcast"),
                ("participant", "15550000121@s.whatsapp.net"),
                ("participant_lid", "1212@lid"),
            ]),
            C::Nodes(vec![bcl_children]),
        ),
    );
    add(
        "info.broadcast_other_family",
        nd(
            "message",
            &base(&[
                ("from", "status@broadcast"),
                ("participant", "123456@newsletter"),
                ("participant_pn", "15550000122@s.whatsapp.net"),
            ]),
            C::None,
        ),
    );
    add(
        "info.missing_id",
        nd(
            "message",
            &[("t", "1700000000"), ("from", own)],
            C::None,
        ),
    );
    add(
        "info.empty_id",
        nd(
            "message",
            &[("id", ""), ("t", "1700000000"), ("from", own)],
            C::None,
        ),
    );
    add(
        "info.missing_from",
        nd("message", &base(&[]), C::None),
    );
    add(
        "info.bad_from",
        nd("message", &base(&[("from", "x@unknown.test")]), C::None),
    );
    add(
        "info.server_id_98",
        nd(
            "message",
            &base(&[("from", "155500002098@s.whatsapp.net"), ("server_id", "98")]),
            C::None,
        ),
    );
    add(
        "info.server_id_99",
        nd(
            "message",
            &base(&[("from", "155500002099@s.whatsapp.net"), ("server_id", "99")]),
            C::None,
        ),
    );
    add(
        "info.server_id_max",
        nd(
            "message",
            &base(&[
                ("from", "155500002100@s.whatsapp.net"),
                ("server_id", "2147476647"),
            ]),
            C::None,
        ),
    );
    add(
        "info.server_id_over",
        nd(
            "message",
            &base(&[
                ("from", "155500002101@s.whatsapp.net"),
                ("server_id", "2147476648"),
            ]),
            C::None,
        ),
    );
    add(
        "info.newsletter_server_id",
        nd(
            "message",
            &base(&[("from", "1234567890@newsletter"), ("server_id", "5")]),
            C::None,
        ),
    );
    add(
        "info.offline_enrichment",
        nd(
            "message",
            &base(&[
                ("from", "15550000301@s.whatsapp.net"),
                ("offline", "1"),
                ("sts", "1700000000123456"),
                ("verified_level", "high"),
                ("verified_name", "777"),
                ("peer_recipient_pn", "15550000302@s.whatsapp.net"),
                ("category", "peer"),
                ("type", "media"),
                ("edit", "7"),
                ("notify", "Bob"),
            ]),
            C::None,
        ),
    );
    add(
        "info.category_other_and_unknowns",
        nd(
            "message",
            &base(&[
                ("from", "15550000303@s.whatsapp.net"),
                ("category", "breaking"),
                ("type", "hologram"),
                ("edit", "99"),
            ]),
            C::None,
        ),
    );
    add(
        "info.type_empty_string",
        nd(
            "message",
            &base(&[("from", "15550000304@s.whatsapp.net"), ("type", "")]),
            C::None,
        ),
    );
    add(
        "info.timestamp_missing",
        nd(
            "message",
            &[("id", "M1"), ("from", "15550000305@s.whatsapp.net")],
            C::None,
        ),
    );
    add(
        "info.timestamp_invalid",
        nd(
            "message",
            &base(&[("from", "15550000306@s.whatsapp.net"), ("t", "soon")]),
            C::None,
        ),
    );
    add(
        "info.timestamp_negative",
        nd(
            "message",
            &[("id", "M1"), ("from", "15550000307@s.whatsapp.net"), ("t", "-1000000")],
            C::None,
        ),
    );
    add(
        "info.status_group_meta",
        nd(
            "status",
            &base(&[
                ("from", "120363000000000001@g.us"),
                ("participant", "15550000111@s.whatsapp.net"),
                ("type", "media"),
            ]),
            C::None,
        ),
    );
    add(
        "info.status_newsletter_from",
        nd(
            "status",
            &base(&[("from", "1234567890@newsletter")]),
            C::None,
        ),
    );
    let meta_full = nd(
        "meta",
        &[
            ("is_group_status", "true"),
            ("session_scope", "status"),
            ("content_type", "add_on"),
            ("appdata", "default"),
            ("target_id", "T1"),
            ("target_sender_jid", "15550000401@s.whatsapp.net"),
            ("target_chat_jid", "120363000000000001@g.us"),
            ("thread_msg_id", "TH1"),
            ("thread_msg_sender_jid", "402@lid"),
            ("polltype", "vote"),
        ],
        C::None,
    );
    add(
        "info.meta_full_poll_ignored",
        nd(
            "message",
            &base(&[("from", "15550000402@s.whatsapp.net"), ("type", "text")]),
            C::Nodes(vec![meta_full.clone()]),
        ),
    );
    add(
        "info.meta_poll_vote",
        nd(
            "message",
            &base(&[("from", "15550000403@s.whatsapp.net"), ("type", "poll")]),
            C::Nodes(vec![meta_full.clone()]),
        ),
    );
    let meta_bad_scope = nd(
        "meta",
        &[("session_scope", "bogus"), ("polltype", "bogus")],
        C::None,
    );
    add(
        "info.meta_bad_scope_and_polltype",
        nd(
            "message",
            &base(&[("from", "15550000404@s.whatsapp.net"), ("type", "poll")]),
            C::Nodes(vec![meta_bad_scope]),
        ),
    );
    let reporting_full = nd(
        "reporting",
        &[],
        C::Nodes(vec![
            nd("reporting_tag", &[], C::Bytes(vec![0xA0; 16])),
            nd(
                "reporting_token",
                &[("v", "3")],
                C::Bytes(vec![0xB0; 16]),
            ),
        ]),
    );
    add(
        "info.reporting_full",
        nd(
            "message",
            &base(&[("from", "15550000405@s.whatsapp.net")]),
            C::Nodes(vec![reporting_full]),
        ),
    );
    let reporting_token_only = nd(
        "reporting",
        &[],
        C::Nodes(vec![nd("reporting_token", &[], C::Bytes(vec![0xB1; 16]))]),
    );
    add(
        "info.reporting_token_no_version",
        nd(
            "message",
            &base(&[("from", "15550000406@s.whatsapp.net")]),
            C::Nodes(vec![reporting_token_only]),
        ),
    );
    let reporting_tag_only = nd(
        "reporting",
        &[],
        C::Nodes(vec![nd("reporting_tag", &[], C::Bytes(vec![0xA1; 20]))]),
    );
    add(
        "info.reporting_tag_only",
        nd(
            "message",
            &base(&[("from", "15550000407@s.whatsapp.net")]),
            C::Nodes(vec![reporting_tag_only]),
        ),
    );
    let bot_full = nd(
        "bot",
        &[
            ("edit", "inner"),
            ("edit_target_id", "B1"),
            ("sender_timestamp_ms", "1700000000123"),
        ],
        C::None,
    );
    add(
        "info.bot_full",
        nd(
            "message",
            &base(&[("from", "15550000408@s.whatsapp.net")]),
            C::Nodes(vec![bot_full]),
        ),
    );
    let bot_bad = nd(
        "bot",
        &[("edit", "bogus"), ("edit_target_id", "B2")],
        C::None,
    );
    add(
        "info.bot_bad_edit",
        nd(
            "message",
            &base(&[("from", "15550000409@s.whatsapp.net")]),
            C::Nodes(vec![bot_bad]),
        ),
    );
    let sched_key = nd(
        "key",
        &[("rkid", "RK1")],
        C::Bytes(crate::common::pattern(32)),
    );
    let meta_sched_from_me = nd(
        "meta",
        &[("type", "scheduled_message"), ("st", "1700000100")],
        C::Nodes(vec![sched_key.clone()]),
    );
    add(
        "info.meta_scheduled_own_group",
        nd(
            "message",
            &base(&[
                ("from", "120363000000000001@g.us"),
                ("participant", "15550000001@s.whatsapp.net"),
            ]),
            C::Nodes(vec![meta_sched_from_me]),
        ),
    );
    let meta_sched_other = nd(
        "meta",
        &[("type", "scheduled_message"), ("st", "1700000100")],
        C::Nodes(vec![sched_key.clone()]),
    );
    add(
        "info.meta_scheduled_peer",
        nd(
            "message",
            &base(&[("from", "15550000410@s.whatsapp.net")]),
            C::Nodes(vec![meta_sched_other]),
        ),
    );
    let hex_key = crate::common::hex(&crate::common::pattern(32));
    let sched_key_hex = nd("key", &[("rkid", "RK2")], C::Bytes(hex_key.into_bytes()));
    let meta_sched_hex = nd(
        "meta",
        &[("type", "scheduled_message"), ("st", "1700000200")],
        C::Nodes(vec![sched_key_hex]),
    );
    add(
        "info.meta_scheduled_hex_key",
        nd(
            "message",
            &base(&[
                ("from", "120363000000000001@g.us"),
                ("participant", "100000000000002@lid"),
            ]),
            C::Nodes(vec![meta_sched_hex]),
        ),
    );
    add(
        "info.verified_name_bad_serial",
        nd(
            "message",
            &base(&[
                ("from", "15550000411@s.whatsapp.net"),
                ("verified_name", "abc"),
                ("sts", "99999999999999999999999999"),
            ]),
            C::None,
        ),
    );
    let mut extra: Vec<Case> = Vec::new();
    extra.push(Case {
        id: "info.group_own_without_lid",
        own,
        own_lid: None,
        node: nd(
            "message",
            &base(&[
                ("from", "120363000000000001@g.us"),
                ("participant", "15550000001:3@s.whatsapp.net"),
            ]),
            C::None,
        ),
    });
    let dup_node = {
        let mut b = NodeBuilder::new("message");
        b = b
            .attr("id", "M1")
            .attr("t", "1700000000")
            .attr("from", "15550000501@s.whatsapp.net")
            .attr("notify", "First");
        // Force a duplicate key into the raw attrs slice.
        let mut node = b.build();
        node.attrs.0.push((
            std::borrow::Cow::Borrowed("notify"),
            wacore_binary::NodeValue::from("Second"),
        ));
        node
    };
    add("info.dup_attr_first_wins", dup_node);
    cases.extend(extra);

    let mut fixtures: Vec<Value> = Vec::new();
    for case in &cases {
        let node_ref = case.node.as_node_ref();
        let own_jid = jid(case.own);
        let own_lid = case.own_lid.map(jid);
        let result = parse_message_info(&node_ref, &own_jid, own_lid.as_ref());
        let expect = match &result {
            Ok(info) => json!({"ok": true, "info": info_json(info)}),
            Err(e) => json!({
                "ok": false,
                "error": {
                    "message": e.to_string(),
                    "debug": format!("{e:?}"),
                }
            }),
        };
        fixtures.push(json!({
            "id": case.id,
            "own": case.own,
            "own_lid": case.own_lid,
            "node": node_json(&case.node),
            "expect": expect,
        }));
        checks.reg(
            "info.parse",
            "info.json",
            Some(case.id),
            "parse_message_info(node, own, own_lid) fields or typed error match oracle",
        );
    }
    let doc = json!({"oracle": crate::common::oracle_info(), "cases": fixtures});
    crate::common::write_fixture(out, "info.json", &doc);
}
