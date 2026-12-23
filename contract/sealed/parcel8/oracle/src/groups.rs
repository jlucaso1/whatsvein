use serde_json::{json, Value};
use wacore::iq::groups::*;
use wacore::iq::spec::IqSpec;
use wacore::protocol::ProtocolNode;
use wacore_binary::{Jid, Node};
use crate::common::{hex, jid, nd, node_json, opt_jid, C};
use crate::specs::query_json;

const GID: &str = "120363000000000001@g.us";
const PID: &str = "120363000000000002@g.us";

fn code_name(e: &GroupNodeError) -> &'static str {
    match e {
        GroupNodeError::UnknownParticipantType(_) => "UnknownParticipantType",
        GroupNodeError::UnexpectedTag { .. } => "UnexpectedTag",
        GroupNodeError::UnexpectedGroupTag(_) => "UnexpectedGroupTag",
        GroupNodeError::UnexpectedParticipatingTag(_) => "UnexpectedParticipatingTag",
        GroupNodeError::MissingParticipating { .. } => "MissingParticipating",
        GroupNodeError::MissingId => "MissingId",
        GroupNodeError::MissingCreateResult => "MissingCreateResult",
        GroupNodeError::MissingInviteResult => "MissingInviteResult",
        GroupNodeError::MissingMembershipRequests => "MissingMembershipRequests",
        GroupNodeError::InvalidMembershipJid(_) => "InvalidMembershipJid",
        GroupNodeError::InvalidGroupJid(_) => "InvalidGroupJid",
        GroupNodeError::MissingJoinResult => "MissingJoinResult",
        GroupNodeError::UnexpectedBatchError(_) => "UnexpectedBatchError",
        GroupNodeError::InvalidTruncated(_) => "InvalidTruncated",
        GroupNodeError::MissingTruncatedSize => "MissingTruncatedSize",
        GroupNodeError::MissingReporterAttribute { .. } => "MissingReporterAttribute",
        GroupNodeError::TooManyParticipants(_) => "TooManyParticipants",
        GroupNodeError::MissingNodeAttribute { .. } => "MissingNodeAttribute",
        GroupNodeError::InvalidAppealStatus(_) => "InvalidAppealStatus",
        GroupNodeError::MissingParticipantJid => "MissingParticipantJid",
        GroupNodeError::MissingAddRequestAttribute(_) => "MissingAddRequestAttribute",
        GroupNodeError::InvalidAddRequestExpiration(_) => "InvalidAddRequestExpiration",
        GroupNodeError::InvalidInteger { .. } => "InvalidInteger",
        GroupNodeError::AttributeOverflow { .. } => "AttributeOverflow",
        GroupNodeError::Binary(_) => "Binary",
        GroupNodeError::Structure(_) => "Structure",
        GroupNodeError::Jid(_) => "Jid",
        GroupNodeError::Wire(_) => "Wire",
        _ => "Other",
    }
}

fn participant_type_from_opt(v: Option<&str>) -> String {
    match ParticipantType::try_from(v) {
        Ok(t) => t.as_str().to_string(),
        Err(_) => "ERR".into(),
    }
}

fn err_expect(e: &GroupNodeError) -> Value {
    let msg = e.to_string();
    let dbg = format!("{:?}", e);
    assert_eq!(msg, dbg, "GroupNodeError debug must equal message");
    if code_name(e) == "Binary" && msg.starts_with("Multiple attribute parsing errors:") {
        json!({"ok": false, "error": {"code": "Binary", "diagnostic": true, "prefix": "Multiple attribute parsing errors:"}})
    } else {
        json!({"ok": false, "error": {"code": code_name(e), "message": msg, "debug": dbg}})
    }
}

fn ojid(v: &Option<Jid>) -> Value { opt_jid(v) }

fn details_json(d: &Option<Box<GroupParticipantDetails>>) -> Value {
    match d {
        None => Value::Null,
        Some(d) => json!({
            "participant_label": d.participant_label.as_ref().map(|s| s.to_string()),
            "participant_label_mtime": d.participant_label_mtime,
            "join_time": d.join_time,
            "group_history_sent": d.group_history_sent,
            "display_name": d.display_name.as_ref().map(|s| s.to_string()),
            "is_addressable": d.is_addressable,
        }),
    }
}

fn participant_json(p: &GroupParticipantResponse) -> Value {
    json!({
        "jid": p.jid.to_string(),
        "phone_number": ojid(&p.phone_number),
        "lid": ojid(&p.lid),
        "username": p.username.as_ref().map(|s| s.to_string()),
        "participant_type": p.participant_type.as_str(),
        "details": details_json(&p.details),
    })
}

fn metadata_json(m: &GroupMetadataResponse) -> Value {
    json!({
        "id": m.id.to_string(),
        "subject": m.subject.as_ref().map(|s| s.as_str().to_string()),
        "notify": m.notify,
        "addressing_mode": m.addressing_mode.as_str(),
        "participants": m.participants.iter().map(participant_json).collect::<Vec<_>>(),
        "creator": ojid(&m.creator),
        "creator_pn": ojid(&m.creator_pn),
        "creator_username": m.creator_username,
        "creator_country_code": m.creator_country_code,
        "creation_time": m.creation_time,
        "participant_version_id": m.participant_version_id,
        "admin_version_id": m.admin_version_id,
        "open_thread_id": m.open_thread_id,
        "has_missing_participant_identification": m.has_missing_participant_identification,
        "subject_time": m.subject_time,
        "subject_owner": ojid(&m.subject_owner),
        "subject_owner_pn": ojid(&m.subject_owner_pn),
        "subject_owner_username": m.subject_owner_username,
        "description": m.description,
        "description_id": m.description_id,
        "description_owner": ojid(&m.description_owner),
        "description_owner_pn": ojid(&m.description_owner_pn),
        "description_owner_username": m.description_owner_username,
        "description_time": m.description_time,
        "is_locked": m.is_locked,
        "is_announcement": m.is_announcement,
        "ephemeral": m.ephemeral.map(|e| json!({"expiration": e.expiration, "trigger": e.trigger})),
        "membership_approval": m.membership_approval,
        "member_add_mode": m.member_add_mode.map(|v| v.as_str().to_string()),
        "member_link_mode": m.member_link_mode.map(|v| v.as_str().to_string()),
        "size": m.size,
        "is_parent_group": m.is_parent_group,
        "parent_membership_approval_required": m.parent_membership_approval_required,
        "parent_group_jid": ojid(&m.parent_group_jid),
        "is_default_sub_group": m.is_default_sub_group,
        "is_general_chat": m.is_general_chat,
        "allow_non_admin_sub_group_creation": m.allow_non_admin_sub_group_creation,
        "no_frequently_forwarded": m.no_frequently_forwarded,
        "member_share_history_mode": m.member_share_history_mode.map(|v| v.as_str().to_string()),
        "growth_locked": m.growth_locked.as_ref().map(|g| json!({"lock_type": g.lock_type, "expiration": g.expiration})),
        "is_suspended": m.is_suspended,
        "suspension_can_auto_file": m.suspension_can_auto_file,
        "appeal_status": m.appeal_status.map(|v| v.as_str().to_string()),
        "appeal_update_time": m.appeal_update_time,
        "is_support_group": m.is_support_group,
        "allow_admin_reports": m.allow_admin_reports,
        "is_hidden_group": m.is_hidden_group,
        "is_incognito": m.is_incognito,
        "has_group_history": m.has_group_history,
        "is_auto_add_disabled": m.is_auto_add_disabled,
        "has_capi": m.has_capi,
        "evolution_version": m.evolution_version,
        "has_group_safety_check": m.has_group_safety_check,
        "participant_label_enabled": m.participant_label_enabled,
        "is_limit_sharing_enabled": m.is_limit_sharing_enabled,
        "limit_sharing_trigger": m.limit_sharing_trigger,
    })
}

fn overview_json(o: &GroupOverviewData) -> Value {
    json!({
        "id": o.id.to_string(),
        "subject": o.subject,
        "size": o.size,
        "is_parent_group": o.is_parent_group,
        "parent_group_jid": ojid(&o.parent_group_jid),
        "is_default_sub_group": o.is_default_sub_group,
        "is_general_chat": o.is_general_chat,
    })
}

fn change_json(c: &ParticipantChangeResponse) -> Value {
    json!({
        "jid": c.jid.to_string(),
        "status": c.status,
        "error": c.error,
        "phone_number": ojid(&c.phone_number),
        "username": c.username,
        "add_request": c.add_request.as_ref().map(|a| json!({"code": a.code, "expiration": a.expiration})),
    })
}

fn batch_row_json(r: &BatchGroupMetadataResult) -> Value {
    match r {
        BatchGroupMetadataResult::Full(m) => json!({"kind": "Full", "metadata": metadata_json(m)}),
        BatchGroupMetadataResult::Truncated { id, size, is_parent_group } =>
            json!({"kind": "Truncated", "id": id.to_string(), "size": size, "is_parent_group": is_parent_group}),
        BatchGroupMetadataResult::Forbidden(id) => json!({"kind": "Forbidden", "id": id.to_string()}),
        BatchGroupMetadataResult::NotFound(id) => json!({"kind": "NotFound", "id": id.to_string()}),
    }
}

fn batch_overview_row_json(r: &BatchGroupOverviewResult) -> Value {
    match r {
        BatchGroupOverviewResult::Full(o) => json!({"kind": "Full", "overview": overview_json(o)}),
        BatchGroupOverviewResult::Truncated { id, size } =>
            json!({"kind": "Truncated", "id": id.to_string(), "size": size}),
        BatchGroupOverviewResult::Forbidden(id) => json!({"kind": "Forbidden", "id": id.to_string()}),
        BatchGroupOverviewResult::NotFound(id) => json!({"kind": "NotFound", "id": id.to_string()}),
    }
}

fn join_json(r: &JoinGroupResult) -> Value {
    match r {
        JoinGroupResult::Joined(j) => json!({"kind": "Joined", "jid": j.to_string()}),
        JoinGroupResult::PendingApproval(j) => json!({"kind": "PendingApproval", "jid": j.to_string()}),
    }
}

fn full_group_node() -> Node {
    nd("group", &[
        ("id", GID), ("subject", "Crew"), ("notify", "Crew notify"),
        ("addressing_mode", "lid"), ("creator", "111@lid"), ("creator_pn", "111@s.whatsapp.net"),
        ("creator_username", "max"), ("creator_country_code", "BR"), ("creation", "1700000000"),
        ("p_v_id", "pv1"), ("a_v_id", "av1"), ("open_thread_id", "ot1"),
        ("s_t", "1700000001"), ("s_o", "222@s.whatsapp.net"), ("s_o_pn", "222@lid"),
        ("s_o_username", "sam"), ("size", "3"),
    ], C::Nodes(vec![
        nd("participant", &[("jid", "111@lid"), ("phone_number", "111@s.whatsapp.net"), ("type", "superadmin"),
            ("participant_label", "boss"), ("participant_label_mtime", "1700000002"), ("join_time", "1700000003"),
            ("group_history_sent", "false"), ("display_name", "Max"), ("addressable", "false")], C::None),
        nd("participant", &[("jid", "222@s.whatsapp.net"), ("participant_username", "sam2")], C::None),
        nd("locked", &[], C::None),
        nd("ephemeral", &[("expiration", "604800"), ("trigger", "2")], C::None),
        nd("membership_approval_mode", &[], C::Nodes(vec![nd("group_join", &[("state", "on")], C::None)])),
        nd("member_add_mode", &[], C::Str("admin_add".into())),
        nd("member_link_mode", &[], C::Str("all_member_link".into())),
        nd("description", &[("id", "desc1"), ("participant", "111@lid"), ("participant_pn", "111@s.whatsapp.net"),
            ("participant_username", "max"), ("t", "1700000004")],
            C::Nodes(vec![nd("body", &[], C::Str("Rules".into()))])),
        nd("parent", &[("default_membership_approval_mode", "request_required")], C::None),
        nd("no_frequently_forwarded", &[], C::None),
        nd("member_share_group_history_mode", &[], C::Str("all_member_share".into())),
        nd("growth_locked", &[("type", "invite"), ("expiration", "1700009999")], C::None),
        nd("support", &[], C::None),
        nd("suspended", &[("can_auto_file", "true")], C::None),
        nd("appeal_status", &[("type", "in_review")], C::None),
        nd("appeal_update_time", &[("value", "1700000005")], C::None),
        nd("allow_admin_reports", &[], C::None),
        nd("hidden_group", &[], C::None),
        nd("incognito", &[], C::None),
        nd("group_history", &[], C::None),
        nd("auto_add_disabled", &[], C::None),
        nd("capi", &[], C::None),
        nd("evolution_version", &[("value", "7")], C::None),
        nd("group_safety_check", &[], C::None),
        nd("participant_label_enabled", &[], C::None),
        nd("limit_sharing_enabled", &[("trigger", "3")], C::None),
    ]))
}

fn minimal_group_node() -> Node {
    nd("group", &[("id", "120363000000000009")], C::None)
}

fn replace_desc_id(v: &mut Value, new_id: &str) {
    let is_desc = v.get("tag").and_then(|t| t.as_str()) == Some("description");
    if let Some(attrs) = v.get_mut("attrs").and_then(|a| a.as_array_mut()) {
        for a in attrs.iter_mut() {
            if a[0] == "id" && is_desc { a[1] = json!(new_id); }
        }
    }
    let child_nodes: Vec<Value> = match v.get_mut("content").and_then(|c| c.get_mut("nodes")).and_then(|n| n.as_array_mut()) {
        Some(nodes) => std::mem::take(nodes),
        None => Vec::new(),
    };
    let mut rebuilt: Vec<Value> = Vec::new();
    for n in child_nodes {
        let mut child = n;
        replace_desc_id(&mut child, new_id);
        rebuilt.push(child);
    }
    if let Some(nodes) = v.get_mut("content").and_then(|c| c.get_mut("nodes")).and_then(|n| n.as_array_mut()) {
        *nodes = rebuilt;
    }
}

fn create_options_input() -> Value {
    json!({
        "subject": "Crew", "participants": [
            {"jid": "111@lid", "phone_number": "111@s.whatsapp.net", "privacy_hex": "abcd"},
            {"jid": "222@s.whatsapp.net", "phone_number": "222@lid", "privacy_hex": null},
        ],
        "member_link_mode": "all_member_link", "member_add_mode": "admin_add",
        "membership_approval_mode": "on", "ephemeral_expiration": 86400,
        "is_parent": false, "closed": false, "allow_non_admin_sub_group_creation": false,
        "create_general_chat": false, "linked_parent": null, "hidden_group": true,
        "description": "Be kind",
    })
}

fn create_options_from_input() -> GroupCreateOptions {
    let mut o = GroupCreateOptions::new("Crew");
    o.participants = vec![
        GroupParticipantOptions::new(jid("111@lid")).with_phone_number(jid("111@s.whatsapp.net")).with_privacy(vec![0xab, 0xcd]),
        GroupParticipantOptions::new(jid("222@s.whatsapp.net")).with_phone_number(jid("222@lid")),
    ];
    o.member_link_mode = Some(MemberLinkMode::AllMemberLink);
    o.member_add_mode = Some(MemberAddMode::AdminAdd);
    o.membership_approval_mode = Some(MembershipApprovalMode::On);
    o.ephemeral_expiration = Some(86400);
    o.hidden_group = true;
    o.description = Some(GroupDescription::new("Be kind").unwrap());
    o
}

pub fn gen(dir: &std::path::Path, checks: &mut crate::common::Checks) {
    let mut cases: Vec<Value> = Vec::new();
    let reg = |checks: &mut crate::common::Checks, kind: &str, case: &Value, assert: &str| {
        checks.reg(kind, "groups.json", Some(case["id"].as_str().unwrap()), assert);
    };

    // constants + enums table
    {
        let invite_info_rows: Vec<Value> = [
            (400u16, InviteInfoError::BadRequest), (401, InviteInfoError::NotAuthorized),
            (404, InviteInfoError::NotFound), (406, InviteInfoError::NotAcceptable),
            (410, InviteInfoError::Gone), (416, InviteInfoError::ParentGroupSuspended),
            (423, InviteInfoError::Locked), (436, InviteInfoError::GrowthLocked),
            (499, InviteInfoError::Unknown(499)),
        ].iter().map(|(c, e)| json!({"code": c, "from_code": e.code(), "display": e.to_string()})).collect();
        let group_join_rows: Vec<Value> = [
            (304u16, GroupJoinError::AlreadyMember), (400, GroupJoinError::BadRequest),
            (403, GroupJoinError::Forbidden), (404, GroupJoinError::NotFound),
            (405, GroupJoinError::NotAllowed), (409, GroupJoinError::Conflict),
            (410, GroupJoinError::Gone), (412, GroupJoinError::CommunityFull),
            (419, GroupJoinError::GroupFull), (423, GroupJoinError::Locked),
            (499, GroupJoinError::Unknown(499)),
        ].iter().map(|(c, e)| json!({"code": c, "from_code": e.code(), "display": e.to_string()})).collect();
        let case = json!({
            "id": "groups.constants_table", "op": "constants",
            "members": {
                "GROUP_IQ_NAMESPACE": GROUP_IQ_NAMESPACE,
                "GROUP_SUBJECT_MAX_LENGTH": GROUP_SUBJECT_MAX_LENGTH,
                "GROUP_DESCRIPTION_MAX_LENGTH": GROUP_DESCRIPTION_MAX_LENGTH,
                "GROUP_SIZE_LIMIT": GROUP_SIZE_LIMIT,
                "BATCH_GROUP_INFO_LIMIT": BATCH_GROUP_INFO_LIMIT,
                "BATCH_PROFILE_PICTURES_LIMIT": BATCH_PROFILE_PICTURES_LIMIT,
                "GROUP_INFO_PARTICIPANT_LIMIT": GROUP_INFO_PARTICIPANT_LIMIT,
                "GROUP_EPHEMERAL_EXPIRATION_MAX": GROUP_EPHEMERAL_EXPIRATION_MAX,
                "GROUP_SETTING_TRIGGER_MAX": GROUP_SETTING_TRIGGER_MAX,
                "GROUP_EVOLUTION_VERSION_MAX": GROUP_EVOLUTION_VERSION_MAX,
                "EPHEMERAL_TRIGGER_MAX": EPHEMERAL_TRIGGER_MAX,
            },
            "invite_info": invite_info_rows,
            "group_join": group_join_rows,
            "invite_info_from_code_unknown": InviteInfoError::from_code(499).code(),
            "group_join_from_code_unknown": GroupJoinError::from_code(499).code(),
        });
        cases.push(case.clone());
        reg(checks, "groups.constants", &case, "group constants and error code enums match oracle");
    }
    {
        let case = json!({
            "id": "groups.enum_wire_table", "op": "enum_wire",
            "table": [
                {"enum": "MemberLinkMode", "values": [["AdminLink", MemberLinkMode::AdminLink.as_str()], ["AllMemberLink", MemberLinkMode::AllMemberLink.as_str()]]},
                {"enum": "MemberAddMode", "values": [["AdminAdd", MemberAddMode::AdminAdd.as_str()], ["AllMemberAdd", MemberAddMode::AllMemberAdd.as_str()]]},
                {"enum": "MembershipApprovalMode", "values": [["Off", MembershipApprovalMode::Off.as_str()], ["On", MembershipApprovalMode::On.as_str()]]},
                {"enum": "MemberShareHistoryMode", "values": [["AdminShare", MemberShareHistoryMode::AdminShare.as_str()], ["AllMemberShare", MemberShareHistoryMode::AllMemberShare.as_str()]]},
                {"enum": "GroupAppealStatus", "values": [["Approved", GroupAppealStatus::Approved.as_str()], ["InReview", GroupAppealStatus::InReview.as_str()], ["NoAppeal", GroupAppealStatus::NoAppeal.as_str()], ["Rejected", GroupAppealStatus::Rejected.as_str()]]},
                {"enum": "AddressingMode", "values": [["Pn", AddressingMode::Pn.as_str()], ["Lid", AddressingMode::Lid.as_str()]]},
                {"enum": "ParticipantType", "values": [["Member", ParticipantType::Member.as_str()], ["Admin", ParticipantType::Admin.as_str()], ["SuperAdmin", ParticipantType::SuperAdmin.as_str()]]},
                {"enum": "GroupQueryRequestType", "values": [["Interactive", GroupQueryRequestType::Interactive.as_str()]]},
                {"enum": "PictureType", "values": [["Preview", "preview"], ["Image", "image"]]},
            ],
            "from_wire": {
                "MemberLinkMode": [["admin_link", true], ["all_member_link", true], ["member", false], ["", false]],
                "MemberAddMode": [["admin_add", true], ["all_member_add", true], ["admin", false]],
                "MembershipApprovalMode": [["off", true], ["on", true], ["yes", false]],
                "MemberShareHistoryMode": [["admin_share", true], ["all_member_share", true], ["all", false]],
                "GroupAppealStatus": [["approved", true], ["in_review", true], ["none", true], ["rejected", true], ["pending", false]],
                "ParticipantType": [["member", true], ["admin", true], ["superadmin", true], ["owner", false]],
            },
            "participant_type_from_opt": [
                [null, participant_type_from_opt(None)],
                ["member", participant_type_from_opt(Some("member"))],
                ["admin", participant_type_from_opt(Some("admin"))],
                ["superadmin", participant_type_from_opt(Some("superadmin"))],
                ["owner", participant_type_from_opt(Some("owner"))],
            ],
            "participant_type_is_admin": [
                ["member", ParticipantType::Member.is_admin()],
                ["admin", ParticipantType::Admin.is_admin()],
                ["superadmin", ParticipantType::SuperAdmin.is_admin()],
            ],
        });
        cases.push(case.clone());
        reg(checks, "groups.enum_wire", &case, "group wire enums match oracle");
    }
    // validated strings
    for (name, which, s) in [
        ("subject_ok", "subject", "x".repeat(100)),
        ("subject_long", "subject", "x".repeat(101)),
        ("subject_chars_ok", "subject", "\u{00e9}".repeat(100)),
        ("subject_chars_long", "subject", "\u{00e9}".repeat(101)),
        ("desc_ok", "description", "y".repeat(2048)),
        ("desc_long", "description", "y".repeat(2049)),
    ] {
        let (result, chars) = if which == "subject" {
            (GroupSubject::new(s.clone()).map(|v| v.as_str().to_string()), s.chars().count())
        } else {
            (GroupDescription::new(s.clone()).map(|v| v.as_str().to_string()), s.chars().count())
        };
        let expect = match result {
            Ok(v) => json!({"ok": true, "text": v}),
            Err(e) => json!({"ok": false, "error": {"code": "StringLengthError", "name": e.name, "max": e.max, "actual": e.actual, "message": e.to_string(), "debug": format!("StringLengthError {{ name: {:?}, max: {}, actual: {} }}", e.name, e.max, e.actual)}}),
        };
        let case = json!({"id": format!("groups.validated_{name}"), "op": "validated", "which": which, "char": if which == "subject" && name.contains("chars") { "\u{00e9}" } else if which == "subject" { "x" } else { "y" }, "count": chars, "expect": if expect["ok"].as_bool().unwrap() { json!({"ok": true, "text_len_chars": chars}) } else { expect }});
        cases.push(case.clone());
        reg(checks, "groups.validated", &case, "validated group strings match oracle");
    }

    // normalize participants
    for (name, parts) in [
        ("lid_keeps_pn", vec![GroupParticipantOptions::new(jid("111@lid")).with_phone_number(jid("111@s.whatsapp.net"))]),
        ("pn_drops_pn", vec![GroupParticipantOptions::new(jid("111@s.whatsapp.net")).with_phone_number(jid("111@lid"))]),
        ("hosted_lid_drops_pn", vec![GroupParticipantOptions::new(jid("111@hosted.lid")).with_phone_number(jid("111@s.whatsapp.net"))]),
        ("empty", vec![]),
    ] {
        let input: Vec<Value> = parts.iter().map(|p| json!({
            "jid": p.jid.to_string(), "phone_number": p.phone_number.as_ref().map(|j| j.to_string()),
            "privacy_hex": p.privacy.as_ref().map(|b| hex(b)),
        })).collect();
        let out = normalize_participants(&parts);
        let case = json!({"id": format!("groups.normalize_{name}"), "op": "normalize", "input": input,
            "expect": out.iter().map(|p| json!({"jid": p.jid.to_string(), "phone_number": p.phone_number.as_ref().map(|j| j.to_string()), "privacy_hex": p.privacy.as_ref().map(|b| hex(b))})).collect::<Vec<_>>()});
        cases.push(case.clone());
        reg(checks, "groups.normalize", &case, "participant normalization matches oracle");
    }

    // create node
    {
        let opts = create_options_from_input();
        let mut node = build_create_group_node(&opts);
        let mut expect = node_json(&node);
        replace_desc_id(&mut expect, "DESCID01");
        let case = json!({"id": "groups.create_node_full", "op": "create_node", "input": create_options_input(), "description_id": "DESCID01", "expect": expect});
        cases.push(case.clone());
        reg(checks, "groups.create_node", &case, "create group node matches oracle modulo description id");
        let _ = &mut node;
    }
    {
        let mut opts = GroupCreateOptions::new("Plain");
        opts.member_link_mode = None; opts.member_add_mode = None;
        opts.membership_approval_mode = None; opts.ephemeral_expiration = None;
        let node = build_create_group_node(&opts);
        let input = json!({"subject": "Plain", "participants": [], "member_link_mode": null, "member_add_mode": null,
            "membership_approval_mode": null, "ephemeral_expiration": null, "is_parent": false, "closed": false,
            "allow_non_admin_sub_group_creation": false, "create_general_chat": false, "linked_parent": null,
            "hidden_group": false, "description": null});
        let case = json!({"id": "groups.create_node_minimal", "op": "create_node", "input": input, "description_id": "DESCID01", "expect": node_json(&node)});
        cases.push(case.clone());
        reg(checks, "groups.create_node", &case, "create group node matches oracle modulo description id");
    }
    {
        let mut opts = GroupCreateOptions::new("Town");
        opts.is_parent = true; opts.closed = true; opts.allow_non_admin_sub_group_creation = true; opts.create_general_chat = true;
        let node = build_create_group_node(&opts);
        let input = json!({"subject": "Town", "participants": [], "member_link_mode": "admin_link", "member_add_mode": "all_member_add",
            "membership_approval_mode": "off", "ephemeral_expiration": 0, "is_parent": true, "closed": true,
            "allow_non_admin_sub_group_creation": true, "create_general_chat": true, "linked_parent": null,
            "hidden_group": false, "description": null});
        let case = json!({"id": "groups.create_node_parent", "op": "create_node", "input": input, "description_id": "DESCID01", "expect": node_json(&node)});
        cases.push(case.clone());
        reg(checks, "groups.create_node", &case, "create group node matches oracle modulo description id");
    }
    {
        let mut opts = GroupCreateOptions::new("Sub");
        opts.is_parent = true; opts.closed = true;
        opts.linked_parent = Some(jid(PID));
        let node = build_create_group_node(&opts);
        let input = json!({"subject": "Sub", "participants": [], "member_link_mode": "admin_link", "member_add_mode": "all_member_add",
            "membership_approval_mode": "off", "ephemeral_expiration": 0, "is_parent": true, "closed": true,
            "allow_non_admin_sub_group_creation": false, "create_general_chat": false, "linked_parent": PID,
            "hidden_group": false, "description": null});
        let case = json!({"id": "groups.create_node_linked_wins", "op": "create_node", "input": input, "description_id": "DESCID01", "expect": node_json(&node)});
        cases.push(case.clone());
        reg(checks, "groups.create_node", &case, "create group node matches oracle modulo description id");
    }

    // group create build + parse overlays
    {
        let opts = GroupCreateOptions::new("Plain");
        let iq = GroupCreateIq::new(opts.clone()).build_iq();
        let input = json!({"subject": "Plain", "participants": [], "member_link_mode": "admin_link", "member_add_mode": "all_member_add",
            "membership_approval_mode": "off", "ephemeral_expiration": 0, "is_parent": false, "closed": false,
            "allow_non_admin_sub_group_creation": false, "create_general_chat": false, "linked_parent": null,
            "hidden_group": false, "description": null});
        let case = json!({"id": "groups.create_build_plain", "op": "create_build", "input": input, "description_id": "DESCID01", "expect": query_json(&iq)});
        cases.push(case.clone());
        reg(checks, "groups.create_build", &case, "group create IQ build matches oracle");
    }
    for (name, opts, resp, input_extra) in [
        ("parent_overlay", {
            let mut o = GroupCreateOptions::new("Town"); o.is_parent = true; o.closed = true; o.allow_non_admin_sub_group_creation = true; o.hidden_group = true; o
        }, nd("iq", &[], C::Nodes(vec![minimal_group_node()])), json!({"is_parent": true, "closed": true, "allow_non_admin_sub_group_creation": true, "hidden_group": true})),
        ("linked_no_overlay", {
            let mut o = GroupCreateOptions::new("Sub"); o.is_parent = true; o.closed = true; o.linked_parent = Some(jid(PID)); o
        }, nd("iq", &[], C::Nodes(vec![minimal_group_node()])), json!({"is_parent": true, "closed": true, "linked_parent": PID})),
        ("missing_result", GroupCreateOptions::new("Plain"), nd("iq", &[], C::None), json!({})),
    ] {
        let spec = GroupCreateIq::new(opts);
        let expect = match spec.parse_response(&resp.as_node_ref()) {
            Ok(m) => json!({"ok": true, "metadata": metadata_json(&m)}),
            Err(e) => err_expect(&e),
        };
        let mut input = json!({"subject": "Plain", "participants": [], "member_link_mode": "admin_link", "member_add_mode": "all_member_add",
            "membership_approval_mode": "off", "ephemeral_expiration": 0, "is_parent": false, "closed": false,
            "allow_non_admin_sub_group_creation": false, "create_general_chat": false, "linked_parent": null,
            "hidden_group": false, "description": null});
        // patch subject/flags from extra for the runner by name
        input["subject"] = json!(match name { "parent_overlay" => "Town", "linked_no_overlay" => "Sub", _ => "Plain" });
        for (k, v) in input_extra.as_object().unwrap() { input[k] = v.clone(); }
        let case = json!({"id": format!("groups.create_parse_{name}"), "op": "create_parse", "input": input, "node": node_json(&resp), "expect": expect});
        cases.push(case.clone());
        reg(checks, "groups.create_parse", &case, "group create parse matches oracle");
    }
    // community create build + parse
    for (name, closed, allow, general) in [("plain", false, false, false), ("full", true, true, true)] {
        let town_subject = GroupSubject::new("Town").unwrap();
        let spec = CommunityCreateIq::new(&town_subject, closed, allow, general);
        let iq = spec.build_iq();
        let case = json!({"id": format!("groups.community_create_build_{name}"), "op": "community_create_build",
            "input": {"subject": "Town", "closed": closed, "allow_non_admin_sub_group_creation": allow, "create_general_chat": general},
            "expect": query_json(&iq)});
        cases.push(case.clone());
        reg(checks, "groups.community_create_build", &case, "community create IQ build matches oracle");
    }
    for (name, node, closed) in [
        ("overlay", minimal_group_node(), true),
        ("with_parent_jid", nd("group", &[("id", GID)], C::Nodes(vec![nd("linked_parent", &[("jid", PID)], C::None)])), true),
    ] {
        let town_subject = GroupSubject::new("Town").unwrap();
        let spec = CommunityCreateIq::new(&town_subject, closed, true, false);
        let resp = nd("iq", &[], C::Nodes(vec![node]));
        let expect = match spec.parse_response(&resp.as_node_ref()) {
            Ok(m) => json!({"ok": true, "metadata": metadata_json(&m)}),
            Err(e) => err_expect(&e),
        };
        let case = json!({"id": format!("groups.community_create_parse_{name}"), "op": "community_create_parse",
            "input": {"subject": "Town", "closed": closed, "allow_non_admin_sub_group_creation": true, "create_general_chat": false},
            "node": node_json(&resp), "expect": expect});
        cases.push(case.clone());
        reg(checks, "groups.community_create_parse", &case, "community create parse matches oracle");
    }

    // metadata parse
    let metadata_cases: Vec<(String, Node)> = vec![
        ("full".into(), full_group_node()),
        ("minimal".into(), minimal_group_node()),
        ("community_tag".into(), nd("community", &[("id", GID)], C::None)),
        ("wrong_tag".into(), nd("channel", &[("id", GID)], C::None)),
        ("missing_id".into(), nd("group", &[("subject", "x")], C::None)),
        ("bad_id_pn".into(), nd("group", &[("id", "123@s.whatsapp.net")], C::None)),
        ("bad_id_str".into(), nd("group", &[("id", "not a jid@@")], C::None)),
        ("bad_addressing".into(), nd("group", &[("id", GID), ("addressing_mode", "carrier")], C::None)),
        ("size_overflow".into(), nd("group", &[("id", GID), ("size", "20000")], C::None)),
        ("size_bad_int".into(), nd("group", &[("id", GID), ("size", "many")], C::None)),
        ("creation_bad_soft".into(), nd("group", &[("id", GID), ("creation", "soon")], C::None)),
        ("ephemeral_trigger_overflow".into(), nd("group", &[("id", GID)], C::Nodes(vec![nd("ephemeral", &[("trigger", "21")], C::None)]))),
        ("ephemeral_bad_int".into(), nd("group", &[("id", GID)], C::Nodes(vec![nd("ephemeral", &[("expiration", "later")], C::None)]))),
        ("appeal_missing_type".into(), nd("group", &[("id", GID)], C::Nodes(vec![nd("appeal_status", &[], C::None)]))),
        ("appeal_bad_status".into(), nd("group", &[("id", GID)], C::Nodes(vec![nd("appeal_status", &[("type", "pending")], C::None)]))),
        ("appeal_time_missing".into(), nd("group", &[("id", GID)], C::Nodes(vec![nd("appeal_update_time", &[], C::None)]))),
        ("appeal_time_bad".into(), nd("group", &[("id", GID)], C::Nodes(vec![nd("appeal_update_time", &[("value", "soon")], C::None)]))),
        ("evolution_missing".into(), nd("group", &[("id", GID)], C::Nodes(vec![nd("evolution_version", &[], C::None)]))),
        ("evolution_overflow".into(), nd("group", &[("id", GID)], C::Nodes(vec![nd("evolution_version", &[("value", "101")], C::None)]))),
        ("suspended_bad_bool".into(), nd("group", &[("id", GID)], C::Nodes(vec![nd("suspended", &[("can_auto_file", "perhaps")], C::None)]))),
        ("growth_lock_sparse".into(), nd("group", &[("id", GID)], C::Nodes(vec![nd("growth_locked", &[], C::None)]))),
        ("unknown_modes_soft".into(), nd("group", &[("id", GID)], C::Nodes(vec![
            nd("member_add_mode", &[], C::Str("mystery".into())),
            nd("member_link_mode", &[], C::Str("mystery".into())),
            nd("member_share_group_history_mode", &[], C::Bytes(b"admin_share".to_vec())),
        ]))),
    ];
    for (name, node) in metadata_cases {
        let expect = match GroupMetadataResponse::try_from_node_ref(&node.as_node_ref()) {
            Ok(m) => json!({"ok": true, "metadata": metadata_json(&m)}),
            Err(e) => err_expect(&e),
        };
        let case = json!({"id": format!("groups.metadata_parse_{name}"), "op": "metadata_parse", "node": node_json(&node), "expect": expect});
        cases.push(case.clone());
        reg(checks, "groups.metadata_parse", &case, "group metadata parse matches oracle");
    }
    // metadata roundtrip for build ordering
    for (name, node) in [("full", full_group_node()), ("minimal", minimal_group_node())] {
        let parsed = GroupMetadataResponse::try_from_node_ref(&node.as_node_ref()).unwrap();
        let built = parsed.into_node();
        let case = json!({"id": format!("groups.metadata_roundtrip_{name}"), "op": "metadata_roundtrip", "node": node_json(&node), "expect": node_json(&built)});
        cases.push(case.clone());
        reg(checks, "groups.metadata_roundtrip", &case, "group metadata build matches oracle roundtrip");
    }

    // participant parse + roundtrip
    let participant_cases: Vec<(String, Node)> = vec![
        ("full".into(), nd("participant", &[("jid", "111@lid"), ("phone_number", "111@s.whatsapp.net"), ("lid", "999@lid"), ("username", "max"), ("type", "admin"), ("participant_label", "boss"), ("join_time", "42")], C::None)),
        ("defaults_only".into(), nd("participant", &[("jid", "111@s.whatsapp.net"), ("type", "member"), ("addressable", "true")], C::None)),
        ("unknown_type_soft".into(), nd("participant", &[("jid", "111@s.whatsapp.net"), ("type", "owner")], C::None)),
        ("missing_jid".into(), nd("participant", &[("type", "admin")], C::None)),
        ("bad_jid".into(), nd("participant", &[("jid", "notajid")], C::None)),
        ("wrong_tag".into(), nd("user", &[("jid", "111@lid")], C::None)),
        ("bad_bool_history".into(), nd("participant", &[("jid", "111@lid"), ("group_history_sent", "perhaps")], C::None)),
        ("bad_bool_addressable".into(), nd("participant", &[("jid", "111@lid"), ("addressable", "perhaps")], C::None)),
        ("bad_mtime".into(), nd("participant", &[("jid", "111@lid"), ("participant_label_mtime", "soon")], C::None)),
        ("bool_forms".into(), nd("participant", &[("jid", "111@lid"), ("group_history_sent", "1"), ("addressable", "0")], C::None)),
    ];
    for (name, node) in participant_cases {
        let expect = match GroupParticipantResponse::try_from_node_ref(&node.as_node_ref()) {
            Ok(p) => json!({"ok": true, "participant": participant_json(&p)}),
            Err(e) => err_expect(&e),
        };
        let case = json!({"id": format!("groups.participant_parse_{name}"), "op": "participant_parse", "node": node_json(&node), "expect": expect});
        cases.push(case.clone());
        reg(checks, "groups.participant_parse", &case, "group participant parse matches oracle");
    }
    for (name, node) in [
        ("full", nd("participant", &[("jid", "111@lid"), ("phone_number", "111@s.whatsapp.net"), ("type", "member"), ("participant_label_mtime", "42"), ("addressable", "true")], C::None)),
        ("admin_details", nd("participant", &[("jid", "111@lid"), ("type", "admin"), ("display_name", "Max"), ("group_history_sent", "true")], C::None)),
    ] {
        let parsed = GroupParticipantResponse::try_from_node_ref(&node.as_node_ref()).unwrap();
        let built = parsed.into_node();
        let case = json!({"id": format!("groups.participant_roundtrip_{name}"), "op": "participant_roundtrip", "node": node_json(&node), "expect": node_json(&built)});
        cases.push(case.clone());
        reg(checks, "groups.participant_roundtrip", &case, "group participant build matches oracle roundtrip");
    }

    // ephemeral parse
    for (name, node) in [
        ("both", nd("ephemeral", &[("expiration", "86400"), ("trigger", "20")], C::None)),
        ("none_attrs", nd("ephemeral", &[], C::None)),
        ("trigger_overflow", nd("ephemeral", &[("trigger", "21")], C::None)),
        ("expiration_huge", nd("ephemeral", &[("expiration", "4294967296")], C::None)),
        ("expiration_max", nd("ephemeral", &[("expiration", "2147483647")], C::None)),
        ("expiration_over_max", nd("ephemeral", &[("expiration", "2147483648")], C::None)),
        ("wrong_tag", nd("not_ephemeral", &[], C::None)),
    ] {
        let expect = match GroupEphemeralSettings::try_from_node_ref(&node.as_node_ref()) {
            Ok(v) => json!({"ok": true, "expiration": v.expiration, "trigger": v.trigger}),
            Err(e) => err_expect(&e),
        };
        let case = json!({"id": format!("groups.ephemeral_parse_{name}"), "op": "ephemeral_parse", "node": node_json(&node), "expect": expect});
        cases.push(case.clone());
        reg(checks, "groups.ephemeral_parse", &case, "group ephemeral parse matches oracle");
    }

    // overview parse + roundtrip
    let overview_cases: Vec<(String, Node)> = vec![
        ("full".into(), nd("group", &[("id", GID), ("subject", "Crew"), ("size", "257")], C::Nodes(vec![
            nd("parent", &[], C::None),
            nd("linked_parent", &[("jid", PID)], C::None),
            nd("default_sub_group", &[], C::None),
            nd("general_chat", &[], C::None),
            nd("participant", &[], C::None),
        ]))),
        ("minimal".into(), nd("community", &[("id", "120363000000000009")], C::None)),
        ("wrong_tag".into(), nd("channel", &[("id", GID)], C::None)),
        ("linked_missing_jid".into(), nd("group", &[("id", GID)], C::Nodes(vec![nd("linked_parent", &[], C::None)]))),
        ("linked_bad_jid".into(), nd("group", &[("id", GID)], C::Nodes(vec![nd("linked_parent", &[("jid", "notajid")], C::None)]))),
        ("size_overflow".into(), nd("group", &[("id", GID), ("size", "20000")], C::None)),
    ];
    for (name, node) in overview_cases {
        let expect = match GroupOverviewData::try_from_node_ref(&node.as_node_ref()) {
            Ok(o) => json!({"ok": true, "overview": overview_json(&o)}),
            Err(e) => err_expect(&e),
        };
        let case = json!({"id": format!("groups.overview_parse_{name}"), "op": "overview_parse", "node": node_json(&node), "expect": expect});
        cases.push(case.clone());
        reg(checks, "groups.overview_parse", &case, "group overview parse matches oracle");
    }
    {
        let node = nd("group", &[("id", GID), ("subject", "Crew")], C::Nodes(vec![nd("general_chat", &[], C::None)]));
        let parsed = GroupOverviewData::try_from_node_ref(&node.as_node_ref()).unwrap();
        let built = parsed.into_node();
        let case = json!({"id": "groups.overview_roundtrip_basic", "op": "overview_roundtrip", "node": node_json(&node), "expect": node_json(&built)});
        cases.push(case.clone());
        reg(checks, "groups.overview_roundtrip", &case, "group overview build matches oracle roundtrip");
    }

    // query build + parse
    for (name, phash) in [("no_phash", None), ("with_phash", Some("2:abc"))] {
        let spec = if let Some(p) = phash {
            GroupQueryIq::with_phash(&jid(GID), Some(p.to_string().into()))
        } else { GroupQueryIq::new(&jid(GID)) };
        let case = json!({"id": format!("groups.query_build_{name}"), "op": "query_build",
            "input": {"group_jid": GID, "phash": phash}, "expect": query_json(&spec.build_iq())});
        cases.push(case.clone());
        reg(checks, "groups.query_build", &case, "group query build matches oracle");
    }
    for (name, node) in [
        ("full", nd("iq", &[], C::Nodes(vec![minimal_group_node()]))),
        ("community", nd("iq", &[], C::Nodes(vec![nd("community", &[("id", GID)], C::None)]))),
        ("not_modified", nd("iq", &[], C::Nodes(vec![nd("other", &[], C::None)]))),
        ("bad_group", nd("iq", &[], C::Nodes(vec![nd("group", &[], C::None)]))),
    ] {
        let spec = GroupQueryIq::new(&jid(GID));
        let expect = match spec.parse_response(&node.as_node_ref()) {
            Ok(GroupMetadataOutcome::Full(m)) => json!({"ok": true, "kind": "Full", "metadata": metadata_json(&m)}),
            Ok(GroupMetadataOutcome::NotModified) => json!({"ok": true, "kind": "NotModified"}),
            Err(e) => err_expect(&e),
        };
        let case = json!({"id": format!("groups.query_parse_{name}"), "op": "query_parse", "node": node_json(&node), "expect": expect});
        cases.push(case.clone());
        reg(checks, "groups.query_parse", &case, "group query parse matches oracle");
    }

    // participating request node
    for (name, req) in [("new", GroupParticipatingRequest::new()), ("overview", GroupParticipatingRequest::overview())] {
        let node = req.clone().into_node();
        let parsed = GroupParticipatingRequest::try_from_node_ref(&node.as_node_ref()).unwrap();
        let case = json!({"id": format!("groups.participating_request_{name}"), "op": "participating_request",
            "expect_node": node_json(&node),
            "expect": {"include_participants": parsed.include_participants, "include_description": parsed.include_description}});
        cases.push(case.clone());
        reg(checks, "groups.participating_request", &case, "participating request node matches oracle");
    }
    {
        let node = nd("participating", &[], C::Nodes(vec![nd("description", &[], C::None)]));
        let parsed = GroupParticipatingRequest::try_from_node_ref(&node.as_node_ref()).unwrap();
        let case = json!({"id": "groups.participating_request_flags", "op": "participating_request",
            "node": node_json(&node),
            "expect": {"include_participants": parsed.include_participants, "include_description": parsed.include_description}});
        cases.push(case.clone());
        reg(checks, "groups.participating_request", &case, "participating request node matches oracle");
    }

    // participating builds
    for (name, iq) in [
        ("group", GroupParticipatingIq::new().build_iq()),
        ("group_overview", GroupParticipatingOverviewIq::new().build_iq()),
        ("community", CommunityParticipatingIq::new().build_iq()),
        ("community_overview", CommunityParticipatingOverviewIq::new().build_iq()),
        ("refresh", GroupParticipatingRefreshIq::new().build_iq()),
    ] {
        let case = json!({"id": format!("groups.participating_build_{name}"), "op": "participating_build", "spec": name, "expect": query_json(&iq)});
        cases.push(case.clone());
        reg(checks, "groups.participating_build", &case, "participating IQ build matches oracle");
    }

    // participating parses (full, overview, community, refresh)
    let parent_group = nd("group", &[("id", GID)], C::Nodes(vec![nd("parent", &[], C::None)]));
    let part_cases: Vec<(String, Node)> = vec![
        ("container_child".into(), nd("iq", &[], C::Nodes(vec![nd("groups", &[], C::Nodes(vec![minimal_group_node()]))]))),
        ("iq_is_container".into(), nd("groups", &[], C::Nodes(vec![minimal_group_node()]))),
        ("direct_children".into(), nd("iq", &[], C::Nodes(vec![minimal_group_node()]))),
        ("communities_overlay".into(), nd("iq", &[], C::Nodes(vec![nd("communities", &[], C::Nodes(vec![nd("community", &[("id", GID)], C::None)]))]))),
        ("missing".into(), nd("iq", &[], C::Nodes(vec![nd("other", &[], C::None)]))),
        ("empty_container".into(), nd("iq", &[], C::Nodes(vec![nd("groups", &[], C::None)]))),
        ("parent_filter".into(), nd("iq", &[], C::Nodes(vec![nd("groups", &[], C::Nodes(vec![minimal_group_node(), parent_group.clone()]))]))),
        ("both_containers".into(), nd("iq", &[], C::Nodes(vec![
            nd("groups", &[], C::Nodes(vec![minimal_group_node()])),
            nd("communities", &[], C::Nodes(vec![nd("community", &[("id", GID)], C::None)])),
        ]))),
    ];
    for (name, node) in &part_cases {
        for (spec_name, expect) in [
            ("group", match GroupParticipatingIq::new().parse_response(&node.as_node_ref()) {
                Ok(r) => json!({"ok": true, "groups": r.groups.iter().map(metadata_json).collect::<Vec<_>>() }),
                Err(e) => err_expect(&e),
            }),
            ("community", match CommunityParticipatingIq::new().parse_response(&node.as_node_ref()) {
                Ok(r) => json!({"ok": true, "groups": r.groups.iter().map(metadata_json).collect::<Vec<_>>() }),
                Err(e) => err_expect(&e),
            }),
        ] {
            let case = json!({"id": format!("groups.participating_parse_{spec_name}_{name}"), "op": "participating_parse", "spec": spec_name, "node": node_json(node), "expect": expect});
            cases.push(case.clone());
            reg(checks, "groups.participating_parse", &case, "participating groups parse matches oracle");
        }
        for (spec_name, expect) in [
            ("group_overview", match GroupParticipatingOverviewIq::new().parse_response(&node.as_node_ref()) {
                Ok(r) => json!({"ok": true, "groups": r.groups.iter().map(overview_json).collect::<Vec<_>>() }),
                Err(e) => err_expect(&e),
            }),
            ("community_overview", match CommunityParticipatingOverviewIq::new().parse_response(&node.as_node_ref()) {
                Ok(r) => json!({"ok": true, "groups": r.groups.iter().map(overview_json).collect::<Vec<_>>() }),
                Err(e) => err_expect(&e),
            }),
        ] {
            let case = json!({"id": format!("groups.participating_overview_parse_{spec_name}_{name}"), "op": "participating_overview_parse", "spec": spec_name, "node": node_json(node), "expect": expect});
            cases.push(case.clone());
            reg(checks, "groups.participating_overview_parse", &case, "participating overview parse matches oracle");
        }
        let expect = match GroupParticipatingRefreshIq::new().parse_response(&node.as_node_ref()) {
            Ok(rows) => json!({"ok": true, "rows": rows.iter().map(batch_row_json).collect::<Vec<_>>() }),
            Err(e) => err_expect(&e),
        };
        let case = json!({"id": format!("groups.participating_refresh_parse_{name}"), "op": "participating_refresh_parse", "node": node_json(node), "expect": expect});
        cases.push(case.clone());
        reg(checks, "groups.participating_refresh_parse", &case, "participating refresh parse matches oracle");
    }
    // refresh-specific shapes
    for (name, node) in [
        ("bytes_container", nd("iq", &[], C::Nodes(vec![nd("groups", &[], C::Bytes(vec![1, 2]))]))),
        ("populated_no_rows", nd("iq", &[], C::Nodes(vec![nd("groups", &[], C::Nodes(vec![nd("other", &[], C::None)]))]))),
        ("truncated_row", nd("iq", &[], C::Nodes(vec![nd("groups", &[], C::Nodes(vec![nd("group", &[("id", GID), ("truncated", "true"), ("size", "42")], C::None)]))]))),
        ("direct_beside_container", nd("iq", &[], C::Nodes(vec![
            minimal_group_node(),
            nd("groups", &[], C::Nodes(vec![nd("group", &[("id", PID)], C::None)])),
        ]))),
        ("forbidden_row", nd("iq", &[], C::Nodes(vec![nd("groups", &[], C::Nodes(vec![nd("group", &[("id", GID), ("error", "403")], C::None)]))]))),
    ] {
        let expect = match GroupParticipatingRefreshIq::new().parse_response(&node.as_node_ref()) {
            Ok(rows) => json!({"ok": true, "rows": rows.iter().map(batch_row_json).collect::<Vec<_>>() }),
            Err(e) => err_expect(&e),
        };
        let case = json!({"id": format!("groups.participating_refresh_parse_{name}"), "op": "participating_refresh_parse", "node": node_json(&node), "expect": expect});
        cases.push(case.clone());
        reg(checks, "groups.participating_refresh_parse", &case, "participating refresh parse matches oracle");
    }

    // batch build + parse
    for (name, jids) in [("two", vec![GID, PID]), ("empty", vec![])] {
        let input: Vec<Value> = jids.iter().map(|j| json!(j)).collect();
        let iq1 = BatchGetGroupInfoIq::new(&jids.iter().map(|s| jid(s)).collect::<Vec<_>>()).build_iq();
        let case = json!({"id": format!("groups.batch_build_info_{name}"), "op": "batch_build", "input": {"group_jids": input.clone()}, "expect": query_json(&iq1)});
        cases.push(case.clone());
        reg(checks, "groups.batch_build", &case, "batch group info build matches oracle");
        let iq2 = BatchGetGroupOverviewIq::new(&jids.iter().map(|s| jid(s)).collect::<Vec<_>>()).build_iq();
        let case = json!({"id": format!("groups.batch_build_overview_{name}"), "op": "batch_build_overview", "input": {"group_jids": input}, "expect": query_json(&iq2)});
        cases.push(case.clone());
        reg(checks, "groups.batch_build", &case, "batch group overview build matches oracle");
    }
    let batch_cases: Vec<(String, Node)> = vec![
        ("rows".into(), nd("iq", &[], C::Nodes(vec![nd("groups", &[], C::Nodes(vec![
            minimal_group_node(),
            nd("group", &[("id", PID), ("error", "404")], C::None),
            nd("group", &[("id", "120363000000000007@g.us"), ("truncated", "true"), ("size", "9")], C::None),
        ]))]))),
        ("two_containers".into(), nd("iq", &[], C::Nodes(vec![
            nd("groups", &[], C::Nodes(vec![minimal_group_node()])),
            nd("groups", &[], C::Nodes(vec![nd("group", &[("id", PID), ("error", "403")], C::None)])),
        ]))),
        ("bad_error_code".into(), nd("iq", &[], C::Nodes(vec![nd("groups", &[], C::Nodes(vec![nd("group", &[("id", GID), ("error", "500")], C::None)]))]))),
        ("bad_truncated".into(), nd("iq", &[], C::Nodes(vec![nd("groups", &[], C::Nodes(vec![nd("group", &[("id", GID), ("truncated", "yes")], C::None)]))]))),
        ("truncated_missing_size".into(), nd("iq", &[], C::Nodes(vec![nd("groups", &[], C::Nodes(vec![nd("group", &[("id", GID), ("truncated", "true")], C::None)]))]))),
        ("truncated_size_overflow".into(), nd("iq", &[], C::Nodes(vec![nd("groups", &[], C::Nodes(vec![nd("group", &[("id", GID), ("truncated", "true"), ("size", "20000")], C::None)]))]))),
        ("missing_groups".into(), nd("iq", &[], C::None)),
        ("bytes_container".into(), nd("iq", &[], C::Nodes(vec![nd("groups", &[], C::Str("text".into()))]))),
        ("error_missing_id".into(), nd("iq", &[], C::Nodes(vec![nd("groups", &[], C::Nodes(vec![nd("group", &[("error", "403")], C::None)]))]))),
    ];
    for (name, node) in &batch_cases {
        let expect = match BatchGetGroupInfoIq::new(&[]).parse_response(&node.as_node_ref()) {
            Ok(rows) => json!({"ok": true, "rows": rows.iter().map(batch_row_json).collect::<Vec<_>>() }),
            Err(e) => err_expect(&e),
        };
        let case = json!({"id": format!("groups.batch_parse_{name}"), "op": "batch_parse", "node": node_json(node), "expect": expect});
        cases.push(case.clone());
        reg(checks, "groups.batch_parse", &case, "batch group info parse matches oracle");
        let expect2 = match BatchGetGroupOverviewIq::new(&[]).parse_response(&node.as_node_ref()) {
            Ok(rows) => json!({"ok": true, "rows": rows.iter().map(batch_overview_row_json).collect::<Vec<_>>() }),
            Err(e) => err_expect(&e),
        };
        let case = json!({"id": format!("groups.batch_overview_parse_{name}"), "op": "batch_overview_parse", "node": node_json(node), "expect": expect2});
        cases.push(case.clone());
        reg(checks, "groups.batch_overview_parse", &case, "batch group overview parse matches oracle");
    }

    // subject, description, leave builds
    {
        let spec = SetGroupSubjectIq::new(&jid(GID), GroupSubject::new("New name").unwrap());
        let case = json!({"id": "groups.subject_build_basic", "op": "subject_build",
            "input": {"group_jid": GID, "subject": "New name"}, "expect": query_json(&spec.build_iq())});
        cases.push(case.clone());
        reg(checks, "groups.subject_build", &case, "set group subject build matches oracle");
        let node = nd("iq", &[], C::None);
        let _ = spec.parse_response(&node.as_node_ref()).unwrap();
        let case = json!({"id": "groups.subject_parse_basic", "op": "subject_parse", "node": node_json(&node), "expect": {"ok": true}});
        cases.push(case.clone());
        reg(checks, "groups.subject_parse", &case, "set group subject parse matches oracle");
    }
    for (name, desc, prev) in [
        ("with_desc", Some("Be kind"), Some("prev1")),
        ("with_desc_no_prev", Some("Be kind"), None),
        ("delete_with_prev", None, Some("prev1")),
        ("delete_no_prev", None, None),
    ] {
        let mut spec = SetGroupDescriptionIq::new(&jid(GID), desc.map(|d| GroupDescription::new(d).unwrap()), prev);
        spec.id = "ID123456".to_string();
        let input_desc: Value = desc.map(|d| json!(d)).unwrap_or(Value::Null);
        let case = json!({"id": format!("groups.description_build_{name}"), "op": "description_build",
            "input": {"group_jid": GID, "description": input_desc, "id": "ID123456", "prev": prev},
            "expect": query_json(&spec.build_iq())});
        cases.push(case.clone());
        reg(checks, "groups.description_build", &case, "set group description build matches oracle");
    }
    {
        let spec = LeaveGroupIq::new(&jid(GID));
        let case = json!({"id": "groups.leave_build_basic", "op": "leave_build", "input": {"group_jid": GID}, "expect": query_json(&spec.build_iq())});
        cases.push(case.clone());
        reg(checks, "groups.leave_build", &case, "leave group build matches oracle");
    }

    // participant action builds
    let action_builds: Vec<Value> = vec![
        json!({"id": "groups.action_build_add_plain", "op": "action_build", "spec": "add_plain",
            "input": {"group_jid": GID, "participants": [json!({"jid": "111@lid", "phone_number": null, "privacy_hex": null})]},
            "expect": query_json(&AddParticipantsIq::new(&jid(GID), &[jid("111@lid")]).build_iq())}),
        json!({"id": "groups.action_build_add_options", "op": "action_build", "spec": "add_options",
            "input": {"group_jid": GID, "participants": [
                {"jid": "111@lid", "phone_number": "111@s.whatsapp.net", "privacy_hex": "00ff"},
                {"jid": "222@s.whatsapp.net", "phone_number": "222@lid", "privacy_hex": null},
            ]},
            "expect": query_json(&AddParticipantsIq::with_options(&jid(GID), vec![
                GroupParticipantOptions::new(jid("111@lid")).with_phone_number(jid("111@s.whatsapp.net")).with_privacy(vec![0, 255]),
                GroupParticipantOptions::new(jid("222@s.whatsapp.net")).with_phone_number(jid("222@lid")),
            ]).build_iq())}),
        json!({"id": "groups.action_build_remove", "op": "action_build", "spec": "remove",
            "input": {"group_jid": GID, "participants": ["111@lid"]},
            "expect": query_json(&RemoveParticipantsIq::new(&jid(GID), &[jid("111@lid")]).build_iq())}),
        json!({"id": "groups.action_build_remove_linked", "op": "action_build", "spec": "remove_linked",
            "input": {"group_jid": GID, "participants": ["111@lid"]},
            "expect": query_json(&RemoveParticipantsIncludingLinkedGroupsIq::new(&jid(GID), &[jid("111@lid")]).build_iq())}),
        json!({"id": "groups.action_build_promote", "op": "action_build", "spec": "promote",
            "input": {"group_jid": GID, "participants": ["111@lid"]},
            "expect": query_json(&PromoteParticipantsIq::new(&jid(GID), &[jid("111@lid")]).build_iq())}),
        json!({"id": "groups.action_build_demote", "op": "action_build", "spec": "demote",
            "input": {"group_jid": GID, "participants": ["111@lid"]},
            "expect": query_json(&DemoteParticipantsIq::new(&jid(GID), &[jid("111@lid")]).build_iq())}),
        json!({"id": "groups.action_build_cancel", "op": "action_build", "spec": "cancel",
            "input": {"group_jid": GID, "participants": ["111@lid"]},
            "expect": query_json(&CancelMembershipRequestsIq::new(&jid(GID), &[jid("111@lid")]).build_iq())}),
        json!({"id": "groups.action_build_revoke", "op": "action_build", "spec": "revoke",
            "input": {"group_jid": GID, "participants": ["111@lid"]},
            "expect": query_json(&RevokeRequestCodeIq::new(&jid(GID), &[jid("111@lid")]).build_iq())}),
        json!({"id": "groups.action_build_membership_approve", "op": "action_build", "spec": "membership_approve",
            "input": {"group_jid": GID, "participants": ["111@lid"]},
            "expect": query_json(&MembershipRequestActionIq::approve(&jid(GID), &[jid("111@lid")]).build_iq())}),
        json!({"id": "groups.action_build_membership_reject", "op": "action_build", "spec": "membership_reject",
            "input": {"group_jid": GID, "participants": ["111@lid"]},
            "expect": query_json(&MembershipRequestActionIq::reject(&jid(GID), &[jid("111@lid")]).build_iq())}),
    ];
    for case in action_builds {
        cases.push(case.clone());
        reg(checks, "groups.action_build", &case, "participant action build matches oracle");
    }

    // participant action parses
    let change_ok = nd("participant", &[("jid", "111@lid"), ("type", "added"), ("phone_number", "111@s.whatsapp.net"), ("username", "max")], C::None);
    let change_403 = nd("participant", &[("jid", "222@lid"), ("error", "403")], C::Nodes(vec![
        nd("add_request", &[("code", "CODE9"), ("expiration", "1700000000")], C::None)]));
    for (name, spec_name, node) in [
        ("add_ok", "add", nd("iq", &[], C::Nodes(vec![nd("add", &[], C::Nodes(vec![change_ok.clone(), change_403.clone()]))]))),
        ("remove_ok", "remove", nd("iq", &[], C::Nodes(vec![nd("remove", &[], C::Nodes(vec![change_ok.clone()]))]))),
        ("membership_ok", "membership_approve", nd("iq", &[], C::Nodes(vec![nd("membership_requests_action", &[], C::Nodes(vec![nd("approve", &[], C::Nodes(vec![change_ok.clone()]))]))]))),
        ("missing_action", "add", nd("iq", &[], C::None)),
        ("bad_expiration", "add", nd("iq", &[], C::Nodes(vec![nd("add", &[], C::Nodes(vec![
            nd("participant", &[("jid", "111@lid")], C::Nodes(vec![nd("add_request", &[("code", "C1"), ("expiration", "soon")], C::None)]))]))]))),
        ("missing_code", "add", nd("iq", &[], C::Nodes(vec![nd("add", &[], C::Nodes(vec![
            nd("participant", &[("jid", "111@lid")], C::Nodes(vec![nd("add_request", &[("expiration", "42")], C::None)]))]))]))),
        ("membership_wrong_side", "membership_approve", nd("iq", &[], C::Nodes(vec![nd("membership_requests_action", &[], C::Nodes(vec![nd("reject", &[], C::Nodes(vec![change_ok.clone()]))]))]))),
    ] {
        let expect: Value = match spec_name {
            "add" => match AddParticipantsIq::new(&jid(GID), &[]).parse_response(&node.as_node_ref()) {
                Ok(rows) => json!({"ok": true, "rows": rows.iter().map(change_json).collect::<Vec<_>>() }),
                Err(e) => err_expect(&e),
            },
            "remove" => match RemoveParticipantsIq::new(&jid(GID), &[]).parse_response(&node.as_node_ref()) {
                Ok(rows) => json!({"ok": true, "rows": rows.iter().map(change_json).collect::<Vec<_>>() }),
                Err(e) => err_expect(&e),
            },
            _ => match MembershipRequestActionIq::approve(&jid(GID), &[]).parse_response(&node.as_node_ref()) {
                Ok(rows) => json!({"ok": true, "rows": rows.iter().map(change_json).collect::<Vec<_>>() }),
                Err(e) => err_expect(&e),
            },
        };
        let case = json!({"id": format!("groups.action_parse_{name}"), "op": "action_parse", "spec": spec_name, "node": node_json(&node), "expect": expect});
        cases.push(case.clone());
        reg(checks, "groups.action_parse", &case, "participant action parse matches oracle");
    }
    {
        let node = change_403.clone();
        let parsed = ParticipantChangeResponse::try_from_node_ref(&node.as_node_ref()).unwrap();
        let built = parsed.into_node();
        let case = json!({"id": "groups.action_roundtrip_add_request", "op": "change_roundtrip", "node": node_json(&node), "expect": node_json(&built)});
        cases.push(case.clone());
        reg(checks, "groups.action_parse", &case, "participant change build matches oracle roundtrip");
    }

    // invite link
    for (name, reset) in [("get", false), ("reset", true)] {
        let spec = GetGroupInviteLinkIq::new(&jid(GID), reset);
        let case = json!({"id": format!("groups.invite_link_build_{name}"), "op": "invite_link_build",
            "input": {"group_jid": GID, "reset": reset}, "expect": query_json(&spec.build_iq())});
        cases.push(case.clone());
        reg(checks, "groups.invite_link", &case, "group invite link build matches oracle");
    }
    for (name, node) in [
        ("ok", nd("iq", &[], C::Nodes(vec![nd("invite", &[("code", "AbC123")], C::None)]))),
        ("missing_invite", nd("iq", &[], C::None)),
        ("missing_code", nd("iq", &[], C::Nodes(vec![nd("invite", &[], C::None)]))),
    ] {
        let spec = GetGroupInviteLinkIq::new(&jid(GID), false);
        let expect = match spec.parse_response(&node.as_node_ref()) {
            Ok(url) => json!({"ok": true, "url": url}),
            Err(e) => {
                let code_s = match e { wacore::iq::node::IqParseError::MissingChild { .. } => "MissingChild", wacore::iq::node::IqParseError::MissingAttribute { .. } => "MissingAttribute", _ => "MissingChild" };
                json!({"ok": false, "error": {"code": code_s, "message": e.to_string(), "debug": format!("{:?}", e)}})
            },
        };
        let case = json!({"id": format!("groups.invite_link_parse_{name}"), "op": "invite_link_parse", "node": node_json(&node), "expect": expect});
        cases.push(case.clone());
        reg(checks, "groups.invite_link", &case, "group invite link parse matches oracle");
    }

    // toggles and small builds: expect is the oracle InfoQuery
    let toggle_cases: Vec<Value> = vec![
        json!({"id": "groups.toggle_build_locked", "op": "toggle_build", "spec": "locked", "input": {"group_jid": GID}, "expect": query_json(&SetGroupLockedIq::lock(&jid(GID)).build_iq())}),
        json!({"id": "groups.toggle_build_unlocked", "op": "toggle_build", "spec": "unlocked", "input": {"group_jid": GID}, "expect": query_json(&SetGroupLockedIq::unlock(&jid(GID)).build_iq())}),
        json!({"id": "groups.toggle_build_announce", "op": "toggle_build", "spec": "announce", "input": {"group_jid": GID}, "expect": query_json(&SetGroupAnnouncementIq::announce(&jid(GID)).build_iq())}),
        json!({"id": "groups.toggle_build_unannounce", "op": "toggle_build", "spec": "unannounce", "input": {"group_jid": GID}, "expect": query_json(&SetGroupAnnouncementIq::unannounce(&jid(GID)).build_iq())}),
        json!({"id": "groups.toggle_build_ephemeral_enable", "op": "toggle_build", "spec": "ephemeral_enable", "input": {"group_jid": GID, "expiration": 86400}, "expect": query_json(&SetGroupEphemeralIq::enable(&jid(GID), std::num::NonZeroU32::new(86400).unwrap()).build_iq())}),
        json!({"id": "groups.toggle_build_ephemeral_trigger", "op": "toggle_build", "spec": "ephemeral_trigger", "input": {"group_jid": GID, "expiration": 86400, "trigger": 20}, "expect": query_json(&SetGroupEphemeralIq::enable_with_trigger(&jid(GID), std::num::NonZeroU32::new(86400).unwrap(), 20).build_iq())}),
        json!({"id": "groups.toggle_build_ephemeral_disable", "op": "toggle_build", "spec": "ephemeral_disable", "input": {"group_jid": GID}, "expect": query_json(&SetGroupEphemeralIq::disable(&jid(GID)).build_iq())}),
        json!({"id": "groups.toggle_build_membership_on", "op": "toggle_build", "spec": "membership_on", "input": {"group_jid": GID}, "expect": query_json(&SetGroupMembershipApprovalIq::new(&jid(GID), MembershipApprovalMode::On).build_iq())}),
        json!({"id": "groups.toggle_build_membership_off", "op": "toggle_build", "spec": "membership_off", "input": {"group_jid": GID}, "expect": query_json(&SetGroupMembershipApprovalIq::new(&jid(GID), MembershipApprovalMode::Off).build_iq())}),
        json!({"id": "groups.toggle_build_no_freq_on", "op": "toggle_build", "spec": "no_freq_on", "input": {"group_jid": GID}, "expect": query_json(&SetNoFrequentlyForwardedIq::new(&jid(GID), true).build_iq())}),
        json!({"id": "groups.toggle_build_no_freq_off", "op": "toggle_build", "spec": "no_freq_off", "input": {"group_jid": GID}, "expect": query_json(&SetNoFrequentlyForwardedIq::new(&jid(GID), false).build_iq())}),
        json!({"id": "groups.toggle_build_admin_reports_on", "op": "toggle_build", "spec": "admin_reports_on", "input": {"group_jid": GID}, "expect": query_json(&SetAllowAdminReportsIq::new(&jid(GID), true).build_iq())}),
        json!({"id": "groups.toggle_build_admin_reports_off", "op": "toggle_build", "spec": "admin_reports_off", "input": {"group_jid": GID}, "expect": query_json(&SetAllowAdminReportsIq::new(&jid(GID), false).build_iq())}),
        json!({"id": "groups.toggle_build_group_history_on", "op": "toggle_build", "spec": "group_history_on", "input": {"group_jid": GID}, "expect": query_json(&SetGroupHistoryIq::new(&jid(GID), true).build_iq())}),
        json!({"id": "groups.toggle_build_group_history_off", "op": "toggle_build", "spec": "group_history_off", "input": {"group_jid": GID}, "expect": query_json(&SetGroupHistoryIq::new(&jid(GID), false).build_iq())}),
        json!({"id": "groups.toggle_build_member_add_admin", "op": "toggle_build", "spec": "member_add_admin", "input": {"group_jid": GID}, "expect": query_json(&SetMemberAddModeIq::new(&jid(GID), MemberAddMode::AdminAdd).build_iq())}),
        json!({"id": "groups.toggle_build_member_add_all", "op": "toggle_build", "spec": "member_add_all", "input": {"group_jid": GID}, "expect": query_json(&SetMemberAddModeIq::new(&jid(GID), MemberAddMode::AllMemberAdd).build_iq())}),
        json!({"id": "groups.toggle_build_ack", "op": "toggle_build", "spec": "ack", "input": {"group_jid": GID}, "expect": query_json(&AcknowledgeGroupIq::new(&jid(GID)).build_iq())}),
        json!({"id": "groups.toggle_build_delete_community", "op": "toggle_build", "spec": "delete_community", "input": {"group_jid": GID}, "expect": query_json(&DeleteCommunityIq::new(&jid(GID)).build_iq())}),
        json!({"id": "groups.toggle_build_report_messages", "op": "toggle_build", "spec": "report_messages", "input": {"group_jid": GID, "message_ids": ["M1", "M2"]}, "expect": query_json(&ReportGroupMessagesIq::new(&jid(GID), &["M1".to_string(), "M2".to_string()]).build_iq())}),
    ];
    for case in toggle_cases {
        cases.push(case.clone());
        reg(checks, "groups.toggle_build", &case, "group toggle build matches oracle");
    }
    {
        // ephemeral trigger out of range through direct field assignment: build skips it
        let mut spec = SetGroupEphemeralIq::enable(&jid(GID), std::num::NonZeroU32::new(86400).unwrap());
        spec.trigger = Some(21);
        let case = json!({"id": "groups.toggle_build_ephemeral_trigger_skipped", "op": "toggle_build", "spec": "ephemeral_trigger_skipped",
            "input": {"group_jid": GID, "expiration": 86400, "trigger": 21}, "expect": query_json(&spec.build_iq())});
        cases.push(case.clone());
        reg(checks, "groups.toggle_build", &case, "group toggle build matches oracle");
    }

    // link and unlink
    for (name, spec, input) in [
        ("visible", LinkSubgroupsIq::new(&jid(PID), &[jid(GID)]), json!({"parent_jid": PID, "groups": [{"jid": GID, "hidden_group": false}]})),
        ("hidden", LinkSubgroupsIq::new_with_groups(&jid(PID), &[LinkSubgroup::hidden(jid(GID))]), json!({"parent_jid": PID, "groups": [{"jid": GID, "hidden_group": true}]})),
    ] {
        let case = json!({"id": format!("groups.link_build_{name}"), "op": "link_build", "input": input, "expect": query_json(&spec.build_iq())});
        cases.push(case.clone());
        reg(checks, "groups.link_build", &case, "link subgroups build matches oracle");
    }
    for (name, flag) in [("orphan_on", true), ("orphan_off", false)] {
        let spec = UnlinkSubgroupsIq::new(&jid(PID), &[jid(GID)], flag);
        let case = json!({"id": format!("groups.link_build_unlink_{name}"), "op": "unlink_build",
            "input": {"parent_jid": PID, "subgroup_jids": [GID], "remove_orphan_members": flag}, "expect": query_json(&spec.build_iq())});
        cases.push(case.clone());
        reg(checks, "groups.link_build", &case, "link subgroups build matches oracle");
    }
    for (name, op_name, node) in [
        ("link_ok", "link", nd("iq", &[], C::Nodes(vec![nd("links", &[], C::Nodes(vec![nd("link", &[], C::Nodes(vec![
            nd("group", &[("jid", GID)], C::None),
            nd("group", &[("jid", PID), ("error", "406")], C::None),
            nd("group", &[("jid", "120363000000000007@g.us"), ("error", "soon")], C::None),
        ]))]))]))),
        ("missing_links", "link", nd("iq", &[], C::None)),
        ("missing_jid", "link", nd("iq", &[], C::Nodes(vec![nd("links", &[], C::Nodes(vec![nd("link", &[], C::Nodes(vec![nd("group", &[], C::None)]))]))]))),
        ("bad_jid", "link", nd("iq", &[], C::Nodes(vec![nd("links", &[], C::Nodes(vec![nd("link", &[], C::Nodes(vec![nd("group", &[("jid", "notajid")], C::None)]))]))]))),
        ("unlink_ok", "unlink", nd("iq", &[], C::Nodes(vec![nd("unlink", &[], C::Nodes(vec![nd("group", &[("jid", GID), ("error", "404")], C::None)]))]))),
    ] {
        let expect: Value = if op_name == "link" {
            match LinkSubgroupsIq::new(&jid(PID), &[]).parse_response(&node.as_node_ref()) {
                Ok(r) => json!({"ok": true, "rows": r.groups.iter().map(|g| json!({"jid": g.jid.to_string(), "error": g.error})).collect::<Vec<_>>() }),
                Err(e) => err_expect(&e),
            }
        } else {
            match UnlinkSubgroupsIq::new(&jid(PID), &[], false).parse_response(&node.as_node_ref()) {
                Ok(r) => json!({"ok": true, "rows": r.groups.iter().map(|g| json!({"jid": g.jid.to_string(), "error": g.error})).collect::<Vec<_>>() }),
                Err(e) => err_expect(&e),
            }
        };
        let case = json!({"id": format!("groups.link_parse_{name}"), "op": "link_parse", "spec": op_name, "node": node_json(&node), "expect": expect});
        cases.push(case.clone());
        reg(checks, "groups.link_parse", &case, "link subgroups parse matches oracle");
    }
    {
        let spec = QueryLinkedGroupIq::new(&jid(PID), &jid(GID));
        let case = json!({"id": "groups.linked_query_build", "op": "linked_query_build",
            "input": {"parent_jid": PID, "subgroup_jid": GID}, "expect": query_json(&spec.build_iq())});
        cases.push(case.clone());
        reg(checks, "groups.linked_query", &case, "query linked group build matches oracle");
        for (name, node) in [
            ("ok", nd("iq", &[], C::Nodes(vec![nd("linked_group", &[], C::Nodes(vec![minimal_group_node()]))]))),
            ("missing_group", nd("iq", &[], C::Nodes(vec![nd("linked_group", &[], C::None)]))),
        ] {
            let expect = match spec.parse_response(&node.as_node_ref()) {
                Ok(m) => json!({"ok": true, "metadata": metadata_json(&m)}),
                Err(e) => err_expect(&e),
            };
            let case = json!({"id": format!("groups.linked_query_parse_{name}"), "op": "linked_query_parse", "node": node_json(&node), "expect": expect});
            cases.push(case.clone());
            reg(checks, "groups.linked_query", &case, "query linked group parse matches oracle");
        }
    }
    {
        let spec = GetLinkedGroupsParticipantsIq::new(&jid(PID));
        let case = json!({"id": "groups.linked_participants_build", "op": "linked_participants_build",
            "input": {"parent_jid": PID}, "expect": query_json(&spec.build_iq())});
        cases.push(case.clone());
        reg(checks, "groups.linked_participants", &case, "linked groups participants build matches oracle");
        for (name, node) in [
            ("direct", nd("iq", &[], C::Nodes(vec![nd("linked_groups_participants", &[], C::Nodes(vec![
                nd("participant", &[("jid", "111@lid")], C::None)]))]))),
            ("nested", nd("iq", &[], C::Nodes(vec![nd("linked_groups_participants", &[], C::Nodes(vec![
                nd("group", &[], C::Nodes(vec![nd("participant", &[("jid", "111@lid")], C::None)])),
                nd("group", &[], C::Nodes(vec![nd("participant", &[("jid", "222@lid")], C::None)])),
            ]))]))),
            ("empty", nd("iq", &[], C::Nodes(vec![nd("linked_groups_participants", &[], C::None)]))),
        ] {
            let expect = match spec.parse_response(&node.as_node_ref()) {
                Ok(rows) => json!({"ok": true, "rows": rows.iter().map(participant_json).collect::<Vec<_>>() }),
                Err(e) => err_expect(&e),
            };
            let case = json!({"id": format!("groups.linked_participants_parse_{name}"), "op": "linked_participants_parse", "node": node_json(&node), "expect": expect});
            cases.push(case.clone());
            reg(checks, "groups.linked_participants", &case, "linked groups participants parse matches oracle");
        }
    }

    // join flows
    {
        let spec = AcceptGroupInviteIq::new("CODE42");
        let case = json!({"id": "groups.join_build_invite", "op": "invite_build", "input": {"code": "CODE42"}, "expect": query_json(&spec.build_iq())});
        cases.push(case.clone());
        reg(checks, "groups.join_build", &case, "accept invite build matches oracle");
    }
    for (name, node) in [
        ("group_child", nd("iq", &[], C::Nodes(vec![nd("group", &[("jid", GID)], C::None)]))),
        ("community_child", nd("iq", &[], C::Nodes(vec![nd("community", &[("jid", GID)], C::None)]))),
        ("approval_child", nd("iq", &[], C::Nodes(vec![nd("membership_approval_request", &[("jid", GID)], C::None)]))),
        ("missing", nd("iq", &[], C::None)),
        ("bad_jid", nd("iq", &[], C::Nodes(vec![nd("group", &[("jid", "notajid")], C::None)]))),
        ("missing_jid_attr", nd("iq", &[], C::Nodes(vec![nd("group", &[], C::None)]))),
    ] {
        let spec = AcceptGroupInviteIq::new("CODE42");
        let expect = match spec.parse_response(&node.as_node_ref()) {
            Ok(r) => json!({"ok": true, "result": join_json(&r)}),
            Err(e) => err_expect(&e),
        };
        let case = json!({"id": format!("groups.join_parse_{name}"), "op": "join_parse", "node": node_json(&node), "expect": expect});
        cases.push(case.clone());
        reg(checks, "groups.join_parse", &case, "join group parse matches oracle");
    }
    {
        let spec = AcceptGroupInviteV4Iq::new(&jid(GID), "CODE42", 1700000000, &jid("111@lid"));
        let case = json!({"id": "groups.join_build_v4", "op": "invite_v4_build",
            "input": {"group_jid": GID, "code": "CODE42", "expiration": 1700000000, "admin_jid": "111@lid"},
            "expect": query_json(&spec.build_iq())});
        cases.push(case.clone());
        reg(checks, "groups.join_build", &case, "accept invite v4 build matches oracle");
        for (name, node) in [
            ("bare", nd("iq", &[], C::None)),
            ("approval_one", nd("iq", &[], C::Nodes(vec![nd("membership_approval_request", &[("jid", GID)], C::None)]))),
            ("approval_two", nd("iq", &[], C::Nodes(vec![
                nd("membership_approval_request", &[("jid", GID)], C::None),
                nd("membership_approval_request", &[("jid", GID)], C::None)]))),
            ("group_child", nd("iq", &[], C::Nodes(vec![nd("group", &[("jid", PID)], C::None)]))),
        ] {
            let expect = match spec.parse_response(&node.as_node_ref()) {
                Ok(r) => json!({"ok": true, "result": join_json(&r)}),
                Err(e) => err_expect(&e),
            };
            let case = json!({"id": format!("groups.join_parse_v4_{name}"), "op": "invite_v4_parse", "node": node_json(&node), "expect": expect});
            cases.push(case.clone());
            reg(checks, "groups.join_parse", &case, "join group parse matches oracle");
        }
    }
    {
        let spec = JoinLinkedGroupIq::new(&jid(PID), &jid(GID));
        let case = json!({"id": "groups.join_build_linked", "op": "join_linked_build",
            "input": {"parent_jid": PID, "subgroup_jid": GID}, "expect": query_json(&spec.build_iq())});
        cases.push(case.clone());
        reg(checks, "groups.join_build", &case, "join linked group build matches oracle");
        for (name, node) in [
            ("bare", nd("iq", &[], C::None)),
            ("nodes_empty", nd("iq", &[], C::Nodes(vec![]))),
            ("linked_wrapper", nd("iq", &[], C::Nodes(vec![nd("linked_group", &[], C::Nodes(vec![nd("group", &[("id", GID)], C::None)]))]))),
            ("wrapper_plus_direct", nd("iq", &[], C::Nodes(vec![
                nd("linked_group", &[], C::Nodes(vec![nd("group", &[("id", GID)], C::None)])),
                nd("group", &[("jid", PID)], C::None)]))),
            ("approval_child", nd("iq", &[], C::Nodes(vec![nd("membership_approval_request", &[("jid", GID)], C::None)]))),
        ] {
            let expect = match spec.parse_response(&node.as_node_ref()) {
                Ok(r) => json!({"ok": true, "result": join_json(&r)}),
                Err(e) => err_expect(&e),
            };
            let case = json!({"id": format!("groups.join_parse_linked_{name}"), "op": "join_linked_parse", "node": node_json(&node), "expect": expect});
            cases.push(case.clone());
            reg(checks, "groups.join_parse", &case, "join group parse matches oracle");
        }
    }
    {
        let spec = GetGroupInviteInfoIq::new("CODE42");
        let case = json!({"id": "groups.invite_info_build", "op": "invite_info_build", "input": {"code": "CODE42"}, "expect": query_json(&spec.build_iq())});
        cases.push(case.clone());
        reg(checks, "groups.invite_info", &case, "invite info build matches oracle");
        for (name, node) in [
            ("ok", nd("iq", &[], C::Nodes(vec![minimal_group_node()]))),
            ("missing", nd("iq", &[], C::None)),
        ] {
            let expect = match spec.parse_response(&node.as_node_ref()) {
                Ok(m) => json!({"ok": true, "metadata": metadata_json(&m)}),
                Err(e) => err_expect(&e),
            };
            let case = json!({"id": format!("groups.invite_info_parse_{name}"), "op": "invite_info_parse", "node": node_json(&node), "expect": expect});
            cases.push(case.clone());
            reg(checks, "groups.invite_info", &case, "invite info parse matches oracle");
        }
    }

    // membership requests
    {
        let spec = GetMembershipRequestsIq::new(&jid(GID));
        let case = json!({"id": "groups.membership_requests_build", "op": "membership_requests_build",
            "input": {"group_jid": GID}, "expect": query_json(&spec.build_iq())});
        cases.push(case.clone());
        reg(checks, "groups.membership_requests", &case, "membership requests build matches oracle");
        for (name, node) in [
            ("ok", nd("iq", &[], C::Nodes(vec![nd("membership_approval_requests", &[], C::Nodes(vec![
                nd("membership_approval_request", &[("jid", "111@lid"), ("request_time", "42")], C::None),
                nd("membership_approval_request", &[("jid", "222@lid"), ("request_time", "soon")], C::None),
            ]))]))),
            ("missing_container", nd("iq", &[], C::None)),
            ("bad_jid", nd("iq", &[], C::Nodes(vec![nd("membership_approval_requests", &[], C::Nodes(vec![
                nd("membership_approval_request", &[("jid", "notajid")], C::None)]))]))),
            ("missing_jid", nd("iq", &[], C::Nodes(vec![nd("membership_approval_requests", &[], C::Nodes(vec![
                nd("membership_approval_request", &[], C::None)]))]))),
        ] {
            let expect = match spec.parse_response(&node.as_node_ref()) {
                Ok(rows) => json!({"ok": true, "rows": rows.iter().map(|r| json!({"jid": r.jid.to_string(), "request_time": r.request_time})).collect::<Vec<_>>() }),
                Err(e) => err_expect(&e),
            };
            let case = json!({"id": format!("groups.membership_requests_parse_{name}"), "op": "membership_requests_parse", "node": node_json(&node), "expect": expect});
            cases.push(case.clone());
            reg(checks, "groups.membership_requests", &case, "membership requests parse matches oracle");
        }
    }

    // profile pictures
    for (name, entries, to_jid, hint, input) in [
        ("default", vec![GroupPictureEntry::new(&jid(GID), PictureType::Preview)], None, None,
            json!({"entries": [{"jid": GID, "picture_type": "preview", "existing_id": null, "is_parent_group": false}], "to_jid": null, "membership_hint": null})),
        ("parent_existing", vec![GroupPictureEntry::new(&jid(PID), PictureType::Image).with_existing_id("ph1").as_parent_group(true)], None, None,
            json!({"entries": [{"jid": PID, "picture_type": "image", "existing_id": "ph1", "is_parent_group": true}], "to_jid": null, "membership_hint": null})),
        ("to_and_hint", vec![GroupPictureEntry::new(&jid(GID), PictureType::Preview)], Some(jid(PID)), Some(jid("120363000000000007@g.us")),
            json!({"entries": [{"jid": GID, "picture_type": "preview", "existing_id": null, "is_parent_group": false}], "to_jid": PID, "membership_hint": "120363000000000007@g.us"})),
    ] {
        let mut spec = GetGroupProfilePicturesIq::with_entries(entries);
        if let Some(t) = to_jid.clone() { spec = spec.with_to_jid(t); }
        if let Some(h) = hint.clone() { spec = spec.with_membership_hint(h); }
        let case = json!({"id": format!("groups.pictures_build_{name}"), "op": "pictures_build", "input": input, "expect": query_json(&spec.build_iq())});
        cases.push(case.clone());
        reg(checks, "groups.pictures_build", &case, "group profile pictures build matches oracle");
    }
    for (name, node) in [
        ("ok", nd("iq", &[], C::Nodes(vec![nd("pictures", &[], C::Nodes(vec![
            nd("picture", &[("sub_group_jid", GID), ("url", "https://x/1"), ("direct_path", "/p1"), ("id", "ph1"), ("status", "200")], C::None),
            nd("picture", &[("parent_group_jid", PID)], C::None),
            nd("picture", &[("jid", "120363000000000007@g.us"), ("status", "304")], C::None),
            nd("picture", &[("status", "204")], C::None),
            nd("picture", &[("sub_group_jid", GID), ("status", "soon")], C::None),
        ]))]))),
        ("bad_jid", nd("iq", &[], C::Nodes(vec![nd("pictures", &[], C::Nodes(vec![
            nd("picture", &[("sub_group_jid", "123@s.whatsapp.net")], C::None)]))]))),
        ("missing_pictures", nd("iq", &[], C::None)),
    ] {
        let spec = GetGroupProfilePicturesIq::new(&[]);
        let expect = match spec.parse_response(&node.as_node_ref()) {
            Ok(rows) => json!({"ok": true, "rows": rows.iter().map(|r| json!({
                "group_jid": r.group_jid.to_string(), "url": r.url, "direct_path": r.direct_path,
                "photo_id": r.photo_id, "status": r.status,
            })).collect::<Vec<_>>() }),
            Err(e) => err_expect(&e),
        };
        let case = json!({"id": format!("groups.pictures_parse_{name}"), "op": "pictures_parse", "node": node_json(&node), "expect": expect});
        cases.push(case.clone());
        reg(checks, "groups.pictures_parse", &case, "group profile pictures parse matches oracle");
    }
    {
        let combos: Vec<(Option<u16>, Option<&str>)> = vec![
            (Some(304), None), (Some(204), Some("u")), (Some(500), Some("u")),
            (Some(200), Some("u")), (Some(200), None), (None, Some("u")), (None, None), (Some(399), Some("u")),
        ];
        let table: Vec<Value> = combos.iter().map(|(status, url)| {
            let pic = GroupProfilePicture {
                group_jid: jid(GID), url: url.map(|u| u.to_string()), direct_path: Some("/p".into()),
                photo_id: Some("ph".into()), status: *status,
            };
            let outcome = pic.outcome();
            let outcome_json = match &outcome {
                GroupProfilePictureOutcome::Found { url, direct_path, photo_id } =>
                    json!({"kind": "Found", "url": url, "direct_path": direct_path, "photo_id": photo_id}),
                GroupProfilePictureOutcome::Unchanged => json!({"kind": "Unchanged"}),
                GroupProfilePictureOutcome::NotFound => json!({"kind": "NotFound"}),
                GroupProfilePictureOutcome::Error { code } => json!({"kind": "Error", "code": code}),
            };
            json!({"status": status, "url": url, "unchanged": pic.is_unchanged(), "not_found": pic.is_not_found(),
                   "found": pic.is_found(), "outcome": outcome_json})
        }).collect();
        let case = json!({"id": "groups.pictures_outcome_table", "op": "pictures_outcome", "table": table});
        cases.push(case.clone());
        reg(checks, "groups.pictures_outcome", &case, "group profile picture outcome matches oracle");
    }

    // reported messages
    {
        let spec = GetReportedGroupMessagesIq::new(&jid(GID));
        let case = json!({"id": "groups.reports_build_get", "op": "reports_get_build",
            "input": {"group_jid": GID}, "expect": query_json(&spec.build_iq())});
        cases.push(case.clone());
        reg(checks, "groups.reports", &case, "reported messages build matches oracle");
        for (name, node) in [
            ("ok", nd("iq", &[("addressing_mode", "lid")], C::Nodes(vec![nd("reports", &[], C::Nodes(vec![
                nd("report", &[("message_id", "M1")], C::Nodes(vec![
                    nd("reporter", &[("jid", "111@lid"), ("timestamp", "42"), ("phone_number", "111@s.whatsapp.net"), ("username", "max")], C::None),
                ]))]))]))),
            ("unknown_addressing", nd("iq", &[("addressing_mode", "carrier")], C::Nodes(vec![nd("reports", &[], C::None)]))),
            ("missing_message_id", nd("iq", &[], C::Nodes(vec![nd("reports", &[], C::Nodes(vec![nd("report", &[], C::None)]))]))),
            ("reporter_missing_jid", nd("iq", &[], C::Nodes(vec![nd("reports", &[], C::Nodes(vec![
                nd("report", &[("message_id", "M1")], C::Nodes(vec![nd("reporter", &[("timestamp", "42")], C::None)]))]))]))),
            ("reporter_missing_time", nd("iq", &[], C::Nodes(vec![nd("reports", &[], C::Nodes(vec![
                nd("report", &[("message_id", "M1")], C::Nodes(vec![nd("reporter", &[("jid", "111@lid")], C::None)]))]))]))),
            ("reporter_bad_time", nd("iq", &[], C::Nodes(vec![nd("reports", &[], C::Nodes(vec![
                nd("report", &[("message_id", "M1")], C::Nodes(vec![nd("reporter", &[("jid", "111@lid"), ("timestamp", "soon")], C::None)]))]))]))),
            ("missing_reports", nd("iq", &[], C::None)),
        ] {
            let expect = match spec.parse_response(&node.as_node_ref()) {
                Ok(r) => json!({"ok": true, "addressing_mode": r.addressing_mode.map(|a| a.as_str().to_string()),
                    "reports": r.reports.iter().map(|rep| json!({"message_id": rep.message_id,
                        "reporters": rep.reporters.iter().map(|x| json!({"jid": x.jid.to_string(), "timestamp": x.timestamp,
                            "phone_number": ojid(&x.phone_number), "username": x.username})).collect::<Vec<_>>()})).collect::<Vec<_>>() }),
                Err(e) => err_expect(&e),
            };
            let case = json!({"id": format!("groups.reports_parse_{name}"), "op": "reports_parse", "node": node_json(&node), "expect": expect});
            cases.push(case.clone());
            reg(checks, "groups.reports", &case, "reported messages parse matches oracle");
        }
    }

    crate::common::write_fixture(dir, "groups.json", &json!({"cases": cases}));
}
