use serde_json::{json, Value};
use wacore::stanza::groups::actions_normalized::{
    parse_action_result, ActionContext, GroupActionParseError, NormalizedGroupAction,
};
use wacore::stanza::groups::create_normalized::{
    parse_group_create, CreateParseError, CreateParticipant, GroupCreateContext, NormalizedGroupCreate,
};
use wacore::stanza::groups::link_normalized::parse_link;
use wacore::stanza::groups::normalized::{parse_unlink, GroupParseContext, GroupParseError};
use wacore::stanza::groups::normalized_notification::parse_normalized_group_notification;
use wacore::stanza::groups::suggestions_normalized::{
    parse_created_suggestion, parse_revoked_suggestions, parse_suggestions_change_number,
    SuggestionParseError,
};
use wacore::stanza::groups::{
    parse_groups_dirty, GroupHistorySentState, GroupNotification, GroupNotificationAction,
    GroupParticipantInfo,
};
use wacore_binary::{Jid, Node, NodeContent};
use crate::common::{hex, jid, nd, node_json, Checks, C};

const GID: &str = "120363012345678901@g.us";
const USER1: &str = "5511999999999@s.whatsapp.net";
const ADMIN1: &str = "5511888888888@s.whatsapp.net";
const GROUP2: &str = "123456@g.us";

fn ostr(o: &Option<String>) -> String {
    match o { Some(s) => s.clone(), None => "null".into() }
}
fn oj(o: &Option<Jid>) -> String {
    match o { Some(j) => j.to_string(), None => "null".into() }
}
fn ob(b: bool) -> &'static str { if b { "true" } else { "false" } }
fn ou64(o: &Option<u64>) -> String {
    match o { Some(n) => n.to_string(), None => "null".into() }
}
fn oi64o(o: &Option<i64>) -> String {
    match o { Some(n) => n.to_string(), None => "null".into() }
}
fn ou32o(o: &Option<u32>) -> String {
    match o { Some(n) => n.to_string(), None => "null".into() }
}
fn obo(o: &Option<bool>) -> String {
    match o { Some(b) => ob(*b).into(), None => "null".into() }
}
fn list_key(items: Vec<String>) -> String { format!("[{}]", items.join(";")) }

fn content_key(c: &Option<NodeContent>) -> String {
    match c {
        None => "empty".into(),
        Some(NodeContent::Bytes(b)) => format!("bytes:{}", hex(b)),
        Some(NodeContent::String(s)) => format!("string:{}", s),
        Some(NodeContent::Nodes(nodes)) => {
            format!("nodes:{}", nodes.iter().map(node_key).collect::<Vec<_>>().join(","))
        }
    }
}
fn node_key(n: &Node) -> String {
    let mut attrs = String::new();
    for (k, v) in n.attrs.0.as_slice() {
        let val = match v {
            wacore_binary::NodeValue::String(s) => s.to_string(),
            wacore_binary::NodeValue::Jid(j) => j.to_string(),
        };
        attrs.push_str(&format!("{}={};", k, val));
    }
    format!("{}|{}|{}", n.tag, attrs, content_key(&n.content))
}

fn history_key(s: Option<GroupHistorySentState>) -> String {
    match s {
        None => "null".into(),
        Some(GroupHistorySentState::HistoryNotSent) => "HISTORY_NOT_SENT:1".into(),
        Some(GroupHistorySentState::HistorySent) => "HISTORY_SENT:2".into(),
        Some(GroupHistorySentState::NoticeSent) => "NOTICE_SENT:3".into(),
    }
}
fn role_key(r: &Option<wacore::stanza::groups::GroupParticipantType>) -> String {
    match r {
        None => "null".into(),
        Some(t) => t.as_str().to_string(),
    }
}
fn participant_key(p: &GroupParticipantInfo) -> String {
    format!("{}|{}|{}|{}|{}|{}|{}|{}|{}|{}", p.jid, oj(&p.phone_number), ostr(&p.display_name),
        role_key(&p.r#type), oj(&p.lid), ostr(&p.username), ou64(&p.join_time),
        history_key(p.group_history_sent_state), ob(p.is_admin()), ob(p.is_super_admin()))
}
fn create_participant_key(p: &CreateParticipant) -> String {
    format!("{}|{}|{}|{}|{}|{}|{}|{}|{}|{}", p.id, ostr(&p.display_name), p.role.as_str(),
        ob(p.is_super_admin), ob(p.is_admin), oj(&p.lid), oj(&p.phone_number), ostr(&p.username),
        oi64o(&p.join_time), history_key(p.group_history_sent_state))
}
fn legacy_action_key(a: &GroupNotificationAction) -> String {
    use GroupNotificationAction as A;
    let parts = |ps: &Vec<GroupParticipantInfo>| list_key(ps.iter().map(participant_key).collect());
    match a {
        A::Add { participants, reason, .. } => format!("add|{}|{}", ostr(reason), parts(participants)),
        A::Remove { participants, reason, .. } => format!("remove|{}|{}", ostr(reason), parts(participants)),
        A::Promote { participants, .. } => format!("promote|{}", parts(participants)),
        A::Demote { participants, .. } => format!("demote|{}", parts(participants)),
        A::Modify { participants, .. } => format!("modify|{}", parts(participants)),
        A::Subject { subject, subject_owner, subject_owner_pn, subject_owner_username, subject_time, .. } =>
            format!("subject|{}|{}|{}|{}|{}", subject, oj(subject_owner), oj(subject_owner_pn), ostr(subject_owner_username), ou64(subject_time)),
        A::Description { id, description, .. } => format!("description|{}|{}", id, ostr(description)),
        A::Locked { threshold, .. } => format!("locked|{}", ostr(threshold)),
        A::Unlocked => "unlocked".into(),
        A::Announce => "announcement".into(),
        A::NotAnnounce => "not_announcement".into(),
        A::Ephemeral { expiration, trigger, .. } => format!("ephemeral|{}|{}", expiration, ou32o(trigger)),
        A::MembershipApprovalMode { enabled, .. } => format!("membership_approval_mode|{}", ob(*enabled)),
        A::MembershipApprovalRequest { request_method, parent_group_jid, .. } =>
            format!("membership_approval_request|{}|{}", request_method.as_str(), oj(parent_group_jid)),
        A::CreatedMembershipRequests { request_method, parent_group_jid, requests, .. } =>
            format!("created_membership_requests|{}|{}|{}", request_method.as_str(), oj(parent_group_jid), parts(requests)),
        A::RevokedMembershipRequests { participants, .. } =>
            format!("revoked_membership_requests|{}", list_key(participants.iter().map(|j| j.to_string()).collect())),
        A::MemberAddMode { mode, .. } => format!("member_add_mode|{}", mode),
        A::NoFrequentlyForwarded => "no_frequently_forwarded".into(),
        A::FrequentlyForwardedOk => "frequently_forwarded_ok".into(),
        A::Invite { code, .. } => format!("invite|{}", code),
        A::RevokeInvite => "revoke".into(),
        A::GrowthLocked { expiration, lock_type, .. } => format!("growth_locked|{}|{}", expiration, lock_type),
        A::GrowthUnlocked => "growth_unlocked".into(),
        A::Create { raw, .. } => format!("create|raw={}", node_key(raw)),
        A::Delete { reason, .. } => format!("delete|{}", ostr(reason)),
        A::Link { link_type, raw, .. } => format!("link|{}|raw={}", link_type, node_key(raw)),
        A::Unlink { unlink_type, unlink_reason, raw, .. } =>
            format!("unlink|{}|{}|raw={}", unlink_type, ostr(unlink_reason), node_key(raw)),
        A::LinkedGroupPromote { participants, .. } => format!("linked_group_promote|{}", parts(participants)),
        A::LinkedGroupDemote { participants, .. } => format!("linked_group_demote|{}", parts(participants)),
        A::Suspended => "suspended".into(),
        A::Unsuspended => "unsuspended".into(),
        A::AutoAddDisabled => "auto_add_disabled".into(),
        A::IsCapiHostedGroup => "is_capi_hosted_group".into(),
        A::GroupSafetyCheck => "group_safety_check".into(),
        A::LimitSharingEnabled { trigger, .. } => format!("limit_sharing_enabled|{}", ou32o(trigger)),
        A::AllowAdminReports => "allow_admin_reports".into(),
        A::NotAllowAdminReports => "not_allow_admin_reports".into(),
        A::Reports => "reports".into(),
        A::AllowNonAdminSubGroupCreation => "allow_non_admin_sub_group_creation".into(),
        A::NotAllowNonAdminSubGroupCreation => "not_allow_non_admin_sub_group_creation".into(),
        A::CreatedSubGroupSuggestion { raw, .. } => format!("created_sub_group_suggestion|raw={}", node_key(raw)),
        A::RevokedSubGroupSuggestions { raw, .. } => format!("revoked_sub_group_suggestions|raw={}", node_key(raw)),
        A::ChangeNumber { new_owner, sub_group_suggestions, .. } =>
            format!("change_number|{}|{}", oj(new_owner), list_key(sub_group_suggestions.iter().map(|j| j.to_string()).collect())),
        A::Unknown { tag, .. } => format!("unknown|{}", tag),
        _ => format!("other|{}", a.tag_name()),
    }
}
fn notif_key(n: &Option<GroupNotification>) -> String {
    match n {
        None => "null".into(),
        Some(n) => format!("{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}", n.group_jid, ostr(&n.notification_id),
            ostr(&n.notify), ostr(&n.offline), oj(&n.participant), oj(&n.participant_pn),
            ostr(&n.participant_username), ostr(&n.participant_country_code), n.timestamp,
            ob(n.is_lid_addressing_mode), ob(n.has_incomplete_participant_information),
            list_key(n.actions.iter().map(legacy_action_key).collect())),
    }
}

fn gpe_code(e: &GroupParseError) -> &'static str {
    match e {
        GroupParseError::Tag => "Tag",
        GroupParseError::Destination => "Destination",
        GroupParseError::Field(_) => "Field",
        GroupParseError::UnknownAction(_) => "UnknownAction",
        GroupParseError::NumericRange(_) => "NumericRange",
        GroupParseError::UnsupportedActionType(_) => "UnsupportedActionType",
        GroupParseError::MissingContext(_) => "MissingContext",
        GroupParseError::Rejected(_) => "Rejected",
        GroupParseError::Action(_) => "Action",
        _ => "Other",
    }
}
fn gae_code(e: &GroupActionParseError) -> &'static str {
    match e {
        GroupActionParseError::Parse(_) => "Parse",
        GroupActionParseError::Create(_) => "Create",
        GroupActionParseError::Suggestion(_) => "Suggestion",
        GroupActionParseError::MissingRequestFallbackAuthor => "MissingRequestFallbackAuthor",
        _ => "Other",
    }
}
fn cpe_code(e: &CreateParseError) -> &'static str {
    match e { CreateParseError::Field(_) => "Field", CreateParseError::NumericRange(_) => "NumericRange", _ => "Other" }
}
fn spe_code(e: &SuggestionParseError) -> &'static str {
    match e {
        SuggestionParseError::Field(_) => "Field",
        SuggestionParseError::NumericRange(_) => "NumericRange",
        SuggestionParseError::InheritedReason(_) => "InheritedReason",
        _ => "Other",
    }
}
fn err_json(code: &str, message: String, debug: String) -> Value {
    json!({"ok": false, "error": {"code": code, "message": message, "debug": debug}})
}
fn gpe_err(e: &GroupParseError) -> Value { err_json(gpe_code(e), e.to_string(), format!("{:?}", e)) }
fn gae_err(e: &GroupActionParseError) -> Value { err_json(gae_code(e), e.to_string(), format!("{:?}", e)) }
fn cpe_err(e: &CreateParseError) -> Value { err_json(cpe_code(e), e.to_string(), format!("{:?}", e)) }
fn spe_err(e: &SuggestionParseError) -> Value { err_json(spe_code(e), e.to_string(), format!("{:?}", e)) }
fn ok_key(k: String) -> Value { json!({"ok": true, "key": k}) }

#[derive(Clone, Default)]
struct CtxIn {
    me_lid: Option<Jid>,
    me_pn: Option<Jid>,
    username_displayed: bool,
    history_after_join: bool,
    opus_enabled: bool,
    me_account: Vec<Jid>,
    country: Vec<(String, String)>,
}
impl CtxIn {
    fn json(&self) -> Value {
        json!({
            "me_lid": self.me_lid.as_ref().map(|j| j.to_string()),
            "me_pn": self.me_pn.as_ref().map(|j| j.to_string()),
            "username_displayed": self.username_displayed,
            "history_after_join": self.history_after_join,
            "opus_enabled": self.opus_enabled,
            "me_account": self.me_account.iter().map(|j| j.to_string()).collect::<Vec<_>>(),
            "country": self.country.iter().map(|(k, v)| json!([k, v])).collect::<Vec<_>>(),
        })
    }
}

#[derive(Clone)]
struct FactsIn {
    group_jid: Jid,
    author: Option<Jid>,
    timestamp: i64,
    is_lid_addressing_mode: bool,
}
impl FactsIn {
    fn json(&self) -> Value {
        json!({
            "group_jid": self.group_jid.to_string(),
            "author": self.author.as_ref().map(|j| j.to_string()),
            "timestamp": self.timestamp,
            "is_lid_addressing_mode": self.is_lid_addressing_mode,
        })
    }
    fn default() -> Self {
        FactsIn { group_jid: jid(GROUP2), author: Some(jid("200002@s.whatsapp.net")), timestamp: 555, is_lid_addressing_mode: false }
    }
}

fn normalized_action_key(a: &NormalizedGroupAction) -> String {
    use NormalizedGroupAction as A;
    let type_str = a.action_type().map(|t| t.as_str().to_string()).unwrap_or_else(|| "null".into());
    let cps = |ps: &Vec<CreateParticipant>| list_key(ps.iter().map(create_participant_key).collect());
    let body = match a {
        A::Create { data, .. } => format!("create|{}", create_key(data)),
        A::Add { participants, reason, is_lid_addressing_mode, .. } =>
            format!("add|{}|{}|{}", reason.map(|r| r.as_str().to_string()).unwrap_or_else(|| "null".into()), ob(*is_lid_addressing_mode), cps(participants)),
        A::Delete { reason, group_datas, .. } =>
            format!("delete|{}|{}", reason.map(|r| r.as_str().to_string()).unwrap_or_else(|| "null".into()),
                list_key(group_datas.iter().map(|g| format!("{}|{}", g.id, g.subject)).collect())),
        A::Remove { participants, reason, is_lid_addressing_mode, .. } =>
            format!("remove|{}|{}|{}", reason.map(|r| r.as_str().to_string()).unwrap_or_else(|| "null".into()), ob(*is_lid_addressing_mode), cps(participants)),
        A::Promote { participants, .. } => format!("promote|{}", cps(participants)),
        A::Demote { participants, .. } => format!("demote|{}", cps(participants)),
        A::LinkedGroupPromote { participants, jid, .. } => format!("linked_group_promote|{}|{}", oj(jid), cps(participants)),
        A::LinkedGroupDemote { participants, jid, .. } => format!("linked_group_demote|{}|{}", oj(jid), cps(participants)),
        A::Modify { participants, .. } => format!("modify|{}", cps(participants)),
        A::Subject { subject, owner, owner_pn, owner_username, subject_time, .. } =>
            format!("subject|{}|{}|{}|{}|{}", subject, oj(owner), oj(owner_pn), ostr(owner_username), oi64o(subject_time)),
        A::DescriptionAdded { id, description, timestamp, .. } =>
            format!("desc_add|{}|{}|{}", id, ostr(description), timestamp),
        A::DescriptionRemoved { id, .. } => format!("desc_remove|{}", id),
        A::Suspend { value, .. } => format!("suspend|{}", ob(*value)),
        A::Restrict { value, threshold, .. } => format!("restrict|{}|{}", ob(*value), ostr(threshold)),
        A::Announce { value, .. } => format!("announce|{}", ob(*value)),
        A::NoFrequentlyForwarded { value, .. } => format!("no_frequently_forwarded|{}", ob(*value)),
        A::Invite { code, .. } => format!("invite|{}", code),
        A::Ephemeral { duration, trigger, initiated_by_me, .. } =>
            format!("ephemeral|{}|{}|{}", duration, oi64o(trigger), obo(initiated_by_me)),
        A::RevokeInvite { participants, .. } =>
            format!("revoke_invite|{}", list_key(participants.iter().map(|p| format!("{}:{}", p.id, p.expiration)).collect())),
        A::GrowthLocked { expiration, lock_type, .. } => format!("growth_locked|{}|{}", expiration, lock_type),
        A::GrowthUnlocked => "growth_unlocked".into(),
        A::Link { data, .. } => format!("link|{}|{}", data.kind.map(|k| k.as_str().to_string()).unwrap_or_else(|| "null".into()),
            list_key(data.groups.iter().map(|g| format!("{}|{}|{}|{}", g.jid, g.subject, g.subject_time, obo(&g.hidden_subgroup))).collect())),
        A::Unlink { data, .. } => format!("unlink|{}|{}", data.kind.map(|k| k.as_str().to_string()).unwrap_or_else(|| "null".into()),
            list_key(data.groups.iter().map(|g| format!("{}|{}|{}", g.jid, g.subject, g.subject_time)).collect())),
        A::MembershipApprovalMode { value, triggered, .. } => format!("membership_approval_mode|{}|{}", ob(*value), ostr(triggered)),
        A::MembershipApprovalRequest { request_method, parent_group_id, .. } =>
            format!("membership_approval_request|{}|{}", request_method.as_str(), oj(parent_group_id)),
        A::AllowAdminReports { value, should_skip_generation, author, triggered, .. } =>
            format!("allow_admin_reports|{}|{}|{}|{}", ob(*value), ob(*should_skip_generation), oj(author), ostr(triggered)),
        A::AdminReportReceived { should_skip_generation, timestamp, .. } =>
            format!("admin_report_received|{}|{}", ob(*should_skip_generation), timestamp),
        A::CreatedMembershipRequests { request_method, parent_group_id, requests, skip_generation, .. } =>
            format!("created_membership_requests|{}|{}|{}|{}", request_method.as_str(), oj(parent_group_id), ob(*skip_generation),
                list_key(requests.iter().map(|r| format!("{}|{}|{}", r.wid, ostr(&r.username), oj(&r.phone_number))).collect())),
        A::RevokedMembershipRequests { requests, .. } =>
            format!("revoked_membership_requests|{}", list_key(requests.iter().map(|j| j.to_string()).collect())),
        A::AllowNonAdminSubgroupCreation { value, .. } => format!("allow_non_admin_sub_group_creation|{}", ob(*value)),
        A::CreatedSubgroupSuggestion { data, .. } => format!("created_subgroup_suggestion|{}", created_suggestion_key(data)),
        A::RevokedSubgroupSuggestions { data, .. } => format!("revoked_sub_group_suggestions|{}|{}", data.parent_group_id,
            list_key(data.suggestions.iter().map(|s| format!("{}|{}|{}", s.id, s.owner, s.reason.map(|r| r.as_str().to_string()).unwrap_or_else(|| "null".into()))).collect())),
        A::SubgroupSuggestionsOwnerChanged { data, .. } => format!("subgroup_suggestions_change_number|{}|{}|{}|{}", data.parent_group_id,
            list_key(data.suggestions.iter().map(|j| j.to_string()).collect()), data.old_owner, data.new_owner),
        A::MemberAddMode { mode, .. } => format!("member_add_mode|{}", mode.map(|m| m.as_str().to_string()).unwrap_or_else(|| "null".into())),
        A::GeneralChatAutoAddDisabled => "general_chat_auto_add_disabled".into(),
        A::GroupSafetyCheck { value, .. } => format!("group_safety_check|{}", ob(*value)),
    };
    format!("{}|{}", type_str, body)
}

fn created_suggestion_key(d: &wacore::stanza::groups::suggestions_normalized::CreatedSubgroupSuggestion) -> String {
    format!("{}|{}|{}|{}|{}|{}|{}|{}", d.parent_group_id, d.id, d.owner, d.subject, ostr(&d.description), d.creation, ob(d.is_existing_group), oi64o(&d.participant_count))
}

fn create_key(c: &NormalizedGroupCreate) -> String {
    let g = &c.group_info;
    let eph = match &g.ephemerality {
        None => "null".to_string(),
        Some(e) => format!("{}|{}|{}", e.duration, e.trigger.map(|t| t.as_str().to_string()).unwrap_or_else(|| "null".into()), ob(e.initiated_by_me)),
    };
    let desc = match &g.description {
        None => "null".to_string(),
        Some(d) => format!("{}|{}", d.content, d.id),
    };
    format!("new={}|reason={}|ctx={}|subject={}|restrict={}|announce={}|no_freq={}|eph={}|owner={}|creator_pn={}|creator_country={}|creator_username={}|creation={}|parts={}|desc={}|s_owner={}|s_owner_pn={}|s_owner_username={}|s_t={}|support={}|parent={}|parent_closed={}|parent_group={}|default_sub={}|general={}|size={}|approval={}|allow_non_admin={}|general_auto_add_disabled={}|hidden={}|safety={}|adder={}|capi={}|limit_sharing={}|link_mode={}|add_mode={}|share_mode={}",
        ob(c.is_new_group),
        c.reason.map(|r| r.as_str().to_string()).unwrap_or_else(|| "null".into()),
        oj(&c.context_group_id), g.subject, ob(g.restrict), ob(g.announce), ob(g.no_frequently_forwarded), eph,
        oj(&g.owner), oj(&g.creator_pn), ostr(&g.creator_country_code), ostr(&g.creator_username), g.creation,
        list_key(g.participants.iter().map(create_participant_key).collect()), desc,
        oj(&g.subject_owner), oj(&g.subject_owner_pn), ostr(&g.subject_owner_username), oi64o(&g.subject_time),
        ob(g.support), ob(g.is_parent_group), ob(g.is_parent_group_closed), oj(&g.parent_group),
        ob(g.default_subgroup), ob(g.general_subgroup), oi64o(&g.size), ob(g.membership_approval_mode),
        ob(g.allow_non_admin_subgroup_creation), ob(g.general_chat_auto_add_disabled), ob(g.hidden_subgroup),
        ob(g.group_safety_check), oj(&g.group_adder), ob(g.has_capi), ob(g.limit_sharing_enabled),
        g.member_link_mode.map(|m| m.as_str().to_string()).unwrap_or_else(|| "null".into()),
        g.member_add_mode.map(|m| m.as_str().to_string()).unwrap_or_else(|| "null".into()),
        g.member_share_history_mode.map(|m| m.as_str().to_string()).unwrap_or_else(|| "null".into()))
}

fn envelope_key(n: &wacore::stanza::groups::normalized_notification::NormalizedGroupNotification) -> String {
    let diags = list_key(n.diagnostics.iter().map(|d| {
        format!("{}:{}:{}", d.message_parts.join(","), gpe_code(&d.error), d.error)
    }).collect());
    format!("{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}", n.external_id, n.chat_id, ob(n.is_lid_addressing_mode),
        oj(&n.author), oj(&n.author_phone_number), ostr(&n.author_username), ostr(&n.author_username_country_code),
        n.timestamp, ostr(&n.pushname), ostr(&n.offline), ob(n.has_incomplete_participant_information),
        list_key(n.actions.iter().map(normalized_action_key).collect()), diags)
}

fn reg_case(cases: &mut Vec<Value>, checks: &mut Checks, kind: &str, case: Value, assert: &str) {
    let id = case["id"].as_str().unwrap().to_string();
    cases.push(case);
    checks.reg(kind, "groupnotif.json", Some(Box::leak(id.into_boxed_str())), assert);
}

fn base_notif(children: Vec<Node>) -> Node {
    nd("notification", &[("type", "w:gp2"), ("from", GID), ("participant", ADMIN1), ("id", "GP-1"), ("t", "1704067200")], C::Nodes(children))
}
fn part(attrs: &[(&'static str, &'static str)]) -> Node {
    nd("participant", attrs, C::None)
}

pub fn gen(dir: &std::path::Path, checks: &mut Checks) {
    let mut cases: Vec<Value> = Vec::new();
    gen_legacy(&mut cases, checks);
    gen_dirty(&mut cases, checks);
    gen_identity(&mut cases, checks);
    gen_envelope(&mut cases, checks);
    gen_actions(&mut cases, checks);
    gen_create(&mut cases, checks);
    gen_link_unlink(&mut cases, checks);
    gen_suggestions(&mut cases, checks);
    gen_with_context(&mut cases, checks);
    crate::common::write_fixture(dir, "groupnotif.json", &json!({"cases": cases}));
}

fn legacy_case(cases: &mut Vec<Value>, checks: &mut Checks, name: &str, node: Node) {
    let expect = ok_key(notif_key(&GroupNotification::try_from_node_ref(&node.as_node_ref())));
    let case = json!({"id": format!("groupnotif.legacy_parse_{}", name), "node": node_json(&node), "expect": expect});
    reg_case(cases, checks, "groupnotif.legacy_parse", case, "legacy group notification parse matches oracle");
}

fn gen_legacy(cases: &mut Vec<Value>, checks: &mut Checks) {
    // root identity attributes
    {
        let node = nd("notification", &[
            ("type", "w:gp2"), ("from", GID), ("id", "GP-ROOT-1"),
            ("participant", "271060335329480@lid"), ("participant_pn", ADMIN1),
            ("participant_username", "group-admin"), ("participant_country_code", "BR"),
            ("notify", "Group Admin"), ("offline", "1"), ("t", "1704067200"),
        ], C::Nodes(vec![
            nd("missing_participant_identification", &[], C::None),
            nd("announcement", &[], C::None),
        ]));
        legacy_case(cases, checks, "root_identity", node);
    }
    legacy_case(cases, checks, "missing_from", nd("notification", &[("type", "w:gp2"), ("t", "1")], C::None));
    legacy_case(cases, checks, "bad_from", nd("notification", &[("from", "not a jid")], C::None));
    legacy_case(cases, checks, "pn_from_wrong_tag", nd("anything", &[("from", USER1), ("t", "+42")], C::Str("hello".into())));
    legacy_case(cases, checks, "bad_t_and_bad_optional_jids", nd("notification", &[
        ("from", GID), ("t", "soon"), ("participant", "bad"), ("participant_pn", "also bad"), ("addressing_mode", "lid"),
    ], C::Bytes(vec![1, 2, 3])));
    legacy_case(cases, checks, "add_basic", base_notif(vec![
        nd("add", &[], C::Nodes(vec![part(&[("jid", USER1)])])),
    ]));
    legacy_case(cases, checks, "add_reason_and_skips", base_notif(vec![
        nd("add", &[("reason", "invite")], C::Nodes(vec![
            part(&[("jid", "broken")]),
            part(&[("jid", USER1)]),
            nd("notparticipant", &[("jid", USER1)], C::None),
        ])),
    ]));
    legacy_case(cases, checks, "participant_extras", base_notif(vec![
        nd("add", &[], C::Nodes(vec![
            part(&[("jid", "55510000001@s.whatsapp.net"), ("type", "admin"), ("lid", "99900000000001@lid"),
                ("participant_username", "legacy-alice"), ("username", "alice"), ("phone_number", "55510000009@s.whatsapp.net"),
                ("display_name", "Alice"), ("join_time", "1700000000"), ("group_history_sent_state", "NOTICE_SENT")]),
        ])),
    ]));
    legacy_case(cases, checks, "participant_type_fallbacks", base_notif(vec![
        nd("add", &[], C::Nodes(vec![
            part(&[("jid", "55510000004@s.whatsapp.net")]),
            part(&[("jid", "55510000002@s.whatsapp.net"), ("type", "superadmin")]),
            part(&[("jid", "55510000003@s.whatsapp.net"), ("type", "future_role")]),
            part(&[("jid", "55510000005@s.whatsapp.net"), ("type", "member"), ("join_time", "soon"), ("group_history_sent_state", "BOGUS"), ("phone_number", "bad"), ("lid", "bad")]),
        ])),
    ]));
    legacy_case(cases, checks, "requested_user_extras_ignored", base_notif(vec![
        nd("created_membership_requests", &[("request_method", "non_admin_add")], C::Nodes(vec![
            nd("requested_user", &[("jid", "55510000005@s.whatsapp.net"), ("type", "admin"), ("lid", "99900000000005@lid"),
                ("username", "bob"), ("join_time", "1700000005"), ("phone_number", USER1), ("participant_username", "ignored")], C::None),
        ])),
    ]));
    legacy_case(cases, checks, "remove_promote_demote_modify", base_notif(vec![
        nd("remove", &[("reason", "left")], C::Nodes(vec![part(&[("jid", USER1)])])),
        nd("promote", &[], C::Nodes(vec![part(&[("jid", USER1)])])),
        nd("demote", &[], C::Nodes(vec![part(&[("jid", USER1)])])),
        nd("modify", &[("v_id", "9")], C::Nodes(vec![part(&[("jid", "999000000000001@lid"), ("display_name", "+55 masked 00")])])),
    ]));
    legacy_case(cases, checks, "subject_full", base_notif(vec![
        nd("subject", &[("subject", "New Group Name"), ("s_o", "271060335329480@lid"), ("s_o_pn", ADMIN1), ("s_o_username", "group-admin"), ("s_t", "1704067200")], C::None),
        nd("subject", &[], C::None),
    ]));
    legacy_case(cases, checks, "description_forms", base_notif(vec![
        nd("description", &[("id", "desc123")], C::Nodes(vec![nd("body", &[], C::Str("Group description text".into()))])),
        nd("description", &[("id", "desc123")], C::Nodes(vec![nd("delete", &[], C::None), nd("body", &[], C::Str("ignored".into()))])),
        nd("description", &[], C::Nodes(vec![nd("body", &[], C::Bytes(b"bytes body".to_vec()))])),
        nd("description", &[("id", "x")], C::None),
    ]));
    legacy_case(cases, checks, "settings_and_toggles", base_notif(vec![
        nd("locked", &[("threshold", "100")], C::None),
        nd("unlocked", &[], C::None),
        nd("announcement", &[], C::None),
        nd("not_announcement", &[], C::None),
        nd("no_frequently_forwarded", &[], C::None),
        nd("frequently_forwarded_ok", &[], C::None),
    ]));
    legacy_case(cases, checks, "ephemeral_forms", base_notif(vec![
        nd("ephemeral", &[("expiration", "604800"), ("trigger", "2")], C::None),
        nd("not_ephemeral", &[], C::None),
        nd("not_ephemeral", &[("expiration", "5"), ("trigger", "1")], C::None),
        nd("ephemeral", &[("expiration", "4294967296"), ("trigger", "4294967296")], C::None),
        nd("ephemeral", &[("expiration", "soon"), ("trigger", "soon")], C::None),
    ]));
    legacy_case(cases, checks, "membership_approval_mode_forms", base_notif(vec![
        nd("membership_approval_mode", &[], C::Nodes(vec![nd("group_join", &[("state", "on")], C::None)])),
        nd("membership_approval_mode", &[], C::Nodes(vec![nd("group_join", &[("state", "off")], C::None)])),
        nd("membership_approval_mode", &[], C::None),
    ]));
    legacy_case(cases, checks, "membership_request_forms", base_notif(vec![
        nd("membership_approval_request", &[("request_method", "invite_link")], C::None),
        nd("membership_approval_request", &[("request_method", "linked_group_join"), ("parent_group_jid", "999999999999999999@g.us")], C::None),
        nd("membership_approval_request", &[], C::None),
        nd("membership_approval_request", &[("request_method", "future_method")], C::None),
    ]));
    legacy_case(cases, checks, "created_and_revoked_requests", base_notif(vec![
        nd("created_membership_requests", &[("request_method", "linked_group_join"), ("parent_group_jid", "999999999999999999@g.us")],
            C::Nodes(vec![nd("requested_user", &[("jid", USER1)], C::None)])),
        nd("revoked_membership_requests", &[], C::Nodes(vec![part(&[("jid", USER1)]), part(&[("jid", "broken")])])),
    ]));
    legacy_case(cases, checks, "member_add_mode_forms", base_notif(vec![
        nd("member_add_mode", &[], C::Str("admin_add".into())),
        nd("member_add_mode", &[], C::Bytes(b"all_member_add".to_vec())),
        nd("member_add_mode", &[], C::Nodes(vec![])),
        nd("member_add_mode", &[], C::None),
    ]));
    legacy_case(cases, checks, "invite_and_growth", base_notif(vec![
        nd("invite", &[("code", "CODE1")], C::None),
        nd("invite", &[], C::None),
        nd("revoke", &[], C::None),
        nd("growth_locked", &[("expiration", "1893456000"), ("type", "invite")], C::None),
        nd("growth_locked", &[("expiration", "4294967296")], C::None),
        nd("growth_unlocked", &[], C::None),
    ]));
    legacy_case(cases, checks, "create_delete_link_unlink_raw", base_notif(vec![
        nd("create", &[("test_id", "c1")], C::Nodes(vec![nd("group", &[("subject", "S")], C::None)])),
        nd("delete", &[("reason", "integrity")], C::None),
        nd("delete", &[], C::None),
        nd("link", &[("link_type", "sub_group"), ("test_id", "l1")], C::Nodes(vec![nd("group", &[("jid", GROUP2)], C::None)])),
        nd("link", &[], C::None),
        nd("unlink", &[("unlink_type", "sub_group"), ("unlink_reason", "delete_parent"), ("test_id", "u1")], C::None),
        nd("unlink", &[], C::None),
    ]));
    legacy_case(cases, checks, "linked_promote_demote", base_notif(vec![
        nd("linked_group_promote", &[], C::Nodes(vec![part(&[("jid", USER1)])])),
        nd("linked_group_demote", &[], C::Nodes(vec![part(&[("jid", USER1)])])),
    ]));
    {
        let toggle_tags = ["suspended", "unsuspended", "auto_add_disabled", "is_capi_hosted_group", "group_safety_check",
            "allow_admin_reports", "not_allow_admin_reports", "reports", "allow_non_admin_sub_group_creation",
            "not_allow_non_admin_sub_group_creation"];
        let children: Vec<Node> = toggle_tags.iter().map(|t| nd(t, &[], C::None)).collect();
        legacy_case(cases, checks, "toggle_table", base_notif(children));
    }
    legacy_case(cases, checks, "limit_sharing_forms", base_notif(vec![
        nd("limit_sharing_enabled", &[("trigger", "5")], C::None),
        nd("limit_sharing_enabled", &[], C::None),
        nd("limit_sharing_enabled", &[("trigger", "4294967296")], C::None),
    ]));
    legacy_case(cases, checks, "suggestion_raw_forms", base_notif(vec![
        nd("created_sub_group_suggestion", &[("test_id", "s1")], C::Nodes(vec![nd("sub_group_suggestion", &[("jid", GROUP2)], C::None)])),
        nd("revoked_sub_group_suggestions", &[("test_id", "s2")], C::None),
    ]));
    legacy_case(cases, checks, "change_number_forms", base_notif(vec![
        nd("change_number", &[("jid", ADMIN1)], C::Nodes(vec![
            nd("sub_group_suggestion", &[("jid", "111111111111111@g.us")], C::None),
            nd("sub_group_suggestion", &[("jid", "222222222222222@g.us")], C::None),
            nd("sub_group_suggestion", &[("jid", "broken")], C::None),
            part(&[("jid", USER1)]),
        ])),
        nd("change_number", &[], C::None),
    ]));
    legacy_case(cases, checks, "unknown_and_marker_order", base_notif(vec![
        nd("announcement", &[], C::None),
        nd("missing_participant_identification", &[], C::None),
        nd("some_future_feature", &[("x", "1")], C::None),
        nd("locked", &[], C::None),
    ]));
}

fn gen_dirty(cases: &mut Vec<Value>, checks: &mut Checks) {
    let mut add = |cases: &mut Vec<Value>, checks: &mut Checks, name: &str, node: Node| {
        let got = parse_groups_dirty(&node.as_node_ref());
        let key = match &got {
            None => "null".to_string(),
            Some(v) => format!("[{}]", v.iter().map(|j| j.to_string()).collect::<Vec<_>>().join(";")),
        };
        let case = json!({"id": format!("groupnotif.groups_dirty_{}", name), "node": node_json(&node), "expect": ok_key(key)});
        reg_case(cases, checks, "groupnotif.groups_dirty", case, "groups dirty parse matches oracle");
    };
    add(cases, checks, "collects", nd("notification", &[("type", "w:gp2"), ("from", "g.us"), ("id", "GD-1"), ("t", "1704067200")],
        C::Nodes(vec![nd("groups_dirty", &[], C::Nodes(vec![
            nd("group", &[("jid", "120363000000000001@g.us")], C::None),
            nd("group", &[("jid", "broken")], C::None),
            nd("group", &[("jid", "120363000000000002@g.us")], C::None),
            part(&[("jid", USER1)]),
        ]))])));
    add(cases, checks, "ordinary", base_notif(vec![nd("announcement", &[], C::None)]));
    add(cases, checks, "dirty_not_first", base_notif(vec![
        nd("announcement", &[], C::None),
        nd("groups_dirty", &[], C::Nodes(vec![nd("group", &[("jid", GROUP2)], C::None)])),
    ]));
    add(cases, checks, "dirty_empty", nd("notification", &[("from", "g.us")], C::Nodes(vec![nd("groups_dirty", &[], C::None)])));
    add(cases, checks, "no_children", nd("notification", &[("from", "g.us")], C::None));
    add(cases, checks, "string_content", nd("notification", &[("from", "g.us")], C::Str("x".into())));
}

fn run_env(node: &Node, ctx: &CtxIn) -> Result<wacore::stanza::groups::normalized_notification::NormalizedGroupNotification, GroupParseError> {
    let me_account = ctx.me_account.clone();
    let country = ctx.country.clone();
    let context = GroupParseContext {
        me_device_lid: ctx.me_lid.as_ref(),
        me_device_pn: ctx.me_pn.as_ref(),
        username_displayed: ctx.username_displayed,
        history_after_join: ctx.history_after_join,
        opus_enabled: ctx.opus_enabled,
        is_me_account: &|j: &Jid| me_account.iter().any(|x| x == j),
        normalize_country_code: &|c: &str| country.iter().find(|(k, _)| k == c).map(|(_, v)| v.clone()),
    };
    parse_normalized_group_notification(&node.as_node_ref(), &context)
}

fn run_with_context(node: &Node, ctx: &CtxIn) -> Result<GroupNotification, GroupParseError> {
    let me_account = ctx.me_account.clone();
    let country = ctx.country.clone();
    let context = GroupParseContext {
        me_device_lid: ctx.me_lid.as_ref(),
        me_device_pn: ctx.me_pn.as_ref(),
        username_displayed: ctx.username_displayed,
        history_after_join: ctx.history_after_join,
        opus_enabled: ctx.opus_enabled,
        is_me_account: &|j: &Jid| me_account.iter().any(|x| x == j),
        normalize_country_code: &|c: &str| country.iter().find(|(k, _)| k == c).map(|(_, v)| v.clone()),
    };
    GroupNotification::try_from_node_ref_with_context(&node.as_node_ref(), &context)
}

fn run_action(node: &Node, ctx: &CtxIn, facts: &FactsIn) -> Result<Option<NormalizedGroupAction>, GroupActionParseError> {
    let me_account = ctx.me_account.clone();
    let country = ctx.country.clone();
    let context = ActionContext {
        group_jid: &facts.group_jid,
        author: facts.author.as_ref(),
        timestamp: facts.timestamp,
        is_lid_addressing_mode: facts.is_lid_addressing_mode,
        username_displayed: ctx.username_displayed,
        history_after_join: ctx.history_after_join,
        is_me_account: &|j: &Jid| me_account.iter().any(|x| x == j),
        opus_enabled: ctx.opus_enabled,
        normalize_country_code: &|c: &str| country.iter().find(|(k, _)| k == c).map(|(_, v)| v.clone()),
    };
    parse_action_result(&node.as_node_ref(), &context)
}

fn run_create(node: &Node, ctx: &CtxIn, author: Option<Jid>) -> Result<NormalizedGroupCreate, CreateParseError> {
    let me_account = ctx.me_account.clone();
    let country = ctx.country.clone();
    let context = GroupCreateContext {
        username_displayed: ctx.username_displayed,
        history_after_join: ctx.history_after_join,
        opus_enabled: ctx.opus_enabled,
        envelope_author: author.as_ref(),
        is_me_account: &|j: &Jid| me_account.iter().any(|x| x == j),
        normalize_country_code: &|c: &str| country.iter().find(|(k, _)| k == c).map(|(_, v)| v.clone()),
    };
    parse_group_create(&node.as_node_ref(), &context)
}

fn gen_identity(cases: &mut Vec<Value>, checks: &mut Checks) {
    let ctx = CtxIn::default();
    let facts = FactsIn::default();
    // qualified user via subject owner in the normalized action parse
    for (idx, input) in [
        "200002@s.whatsapp.net", "0@s.whatsapp.net", "200002.2@s.whatsapp.net", "100001@lid",
        "200002@msgr", "200002:0@msgr", "1-200002@interop", "200002@bot", "200002:0@bot",
        "100002@s.whatsapp.net", "2@s.whatsapp.net", "0200002@s.whatsapp.net", "200002:2@s.whatsapp.net",
        "100001:2@lid", "200002:99@hosted", "100001:99@hosted.lid", "200002@c.us", "x@lid", "0@lid",
        "1234567890123456@lid", "1-0@interop", "200002.123@s.whatsapp.net", "200002@s.whatsapp.net@extra", "noatsign",
        "100001@lid ", " 100001@lid",
    ].iter().enumerate() {
        let node = nd("subject", &[("subject", "S"), ("s_o", input)], C::None);
        let expect = match run_action(&node, &ctx, &facts) {
            Ok(Some(A2)) => match &A2 {
                NormalizedGroupAction::Subject { owner, .. } => ok_key(oj(owner)),
                _ => panic!("subject expected"),
            },
            Ok(None) => ok_key("null".into()),
            Err(e) => gae_err(&e),
        };
        let case = json!({"id": format!("groupnotif.identity_user_{}", idx), "node": node_json(&node), "expect": expect});
        reg_case(cases, checks, "groupnotif.identity_user", case, "qualified user jid matches oracle");
    }
    // qualified phone and lid via create participant fields
    for (kind, attr) in [("phone", "phone_number"), ("lid", "lid")] {
        let inputs: Vec<&str> = if kind == "phone" {
            vec!["200002@s.whatsapp.net", "200002.12@s.whatsapp.net", "0@s.whatsapp.net",
                "200002.123@s.whatsapp.net", "100001@lid", "100002@s.whatsapp.net", "200002:0@s.whatsapp.net", "200002@msgr"]
        } else {
            vec!["100001@lid", "100001:0@lid", "0@lid", "1234567890123456@lid", "200002@s.whatsapp.net", "999999999999999@lid"]
        };
        for (idx, input) in inputs.iter().enumerate() {
            let mut attrs: Vec<(&str, &str)> = vec![("jid", "200002@s.whatsapp.net")];
            attrs.push((attr, input));
            let node = nd("create", &[], C::Nodes(vec![
                nd("group", &[("subject", "S"), ("creation", "100")], C::Nodes(vec![nd("participant", &attrs, C::None)])),
            ]));
            let expect = match run_create(&node, &ctx, None) {
                Ok(created) => {
                    let p = &created.group_info.participants[0];
                    if kind == "phone" { ok_key(oj(&p.phone_number)) } else { ok_key(oj(&p.lid)) }
                },
                Err(e) => cpe_err(&e),
            };
            let case = json!({"id": format!("groupnotif.identity_{}_{}", kind, idx), "node": node_json(&node), "expect": expect});
            reg_case(cases, checks, if kind == "phone" { "groupnotif.identity_phone" } else { "groupnotif.identity_lid" }, case, "qualified phone and lid jid match oracle");
        }
    }
    // qualified group via unlink group jid
    for (idx, input) in ["1@g.us", "12345678901234567890@g.us", "200002-1234567890@g.us",
        "0@g.us", "100002-1234567890@g.us", "200002-123@g.us", "123456789012345678901@g.us", "123456@lid"].iter().enumerate() {
        let node = nd("unlink", &[("unlink_type", "sub_group")], C::Nodes(vec![
            nd("group", &[("jid", input), ("subject", "S"), ("s_t", "1")], C::None),
        ]));
        let expect = match parse_unlink(&node.as_node_ref()) {
            Ok(u) => ok_key(u.groups[0].jid.to_string()),
            Err(e) => gpe_err(&e),
        };
        let case = json!({"id": format!("groupnotif.identity_group_{}", idx), "node": node_json(&node), "expect": expect});
        reg_case(cases, checks, "groupnotif.identity_group", case, "qualified group jid matches oracle");
    }
    // JS integer via link subject time
    for (idx, input) in ["  +12seconds", "-2.9", "0x20", "\u{feff}3", "0012", "future", "\u{0085}3",
        "9007199254740992", "9007199254740991", "-9007199254740991", "+0", "  -0", "12e3", "", "   ",
        "\u{2003}42", "\u{3000}7", "-9007199254740992", "99999999999999999999999999"].iter().enumerate() {
        let node = nd("link", &[("link_type", "sub_group")], C::Nodes(vec![
            nd("group", &[("jid", GROUP2), ("subject", "S"), ("s_t", input)], C::None),
        ]));
        let expect = match parse_link(&node.as_node_ref()) {
            Ok(l) => ok_key(l.groups[0].subject_time.to_string()),
            Err(e) => gpe_err(&e),
        };
        let case = json!({"id": format!("groupnotif.js_integer_{}", idx), "node": node_json(&node), "expect": expect});
        reg_case(cases, checks, "groupnotif.js_integer", case, "js integer read matches oracle");
    }
    // JS time via envelope timestamp
    for (idx, input) in ["4294967297", "2147483648", "4294967296", "-2147483649", "-2147483648", "123",
        "future", "9007199254740992", " +123seconds", ""].iter().enumerate() {
        let node = nd("notification", &[("from", GROUP2), ("id", "X1"), ("t", input)], C::Nodes(vec![]));
        let expect = match run_env(&node, &ctx) {
            Ok(n) => ok_key(n.timestamp.to_string()),
            Err(e) => gpe_err(&e),
        };
        let case = json!({"id": format!("groupnotif.js_time_{}", idx), "node": node_json(&node), "expect": expect});
        reg_case(cases, checks, "groupnotif.js_time", case, "js time read matches oracle");
    }
}

fn env_case(cases: &mut Vec<Value>, checks: &mut Checks, name: &str, node: Node, ctx: &CtxIn) {
    let expect = match run_env(&node, &ctx) {
        Ok(n) => ok_key(envelope_key(&n)),
        Err(e) => gpe_err(&e),
    };
    let case = json!({"id": format!("groupnotif.envelope_parse_{}", name), "node": node_json(&node), "context": ctx.json(), "expect": expect});
    reg_case(cases, checks, "groupnotif.envelope_parse", case, "normalized envelope parse matches oracle");
}

fn base_env(children: Vec<Node>) -> Node {
    nd("notification", &[("from", GROUP2), ("id", "synthetic"), ("t", "123")], C::Nodes(children))
}

fn gen_envelope(cases: &mut Vec<Value>, checks: &mut Checks) {
    let plain = CtxIn::default();
    let with_lid = CtxIn { me_lid: Some(jid("100001:2@lid")), ..CtxIn::default() };
    let with_pn = CtxIn { me_lid: Some(jid("100001:2@lid")), me_pn: Some(jid("200002:2@s.whatsapp.net")), ..CtxIn::default() };
    let shown = CtxIn { username_displayed: true, country: vec![("US".into(), "US".into()), ("BR".into(), "BR".into())], ..CtxIn::default() };

    env_case(cases, checks, "base_empty", base_env(vec![]), &plain);
    env_case(cases, checks, "wrong_tag", nd("message", &[("from", GROUP2), ("id", "x"), ("t", "1")], C::Nodes(vec![])), &plain);
    env_case(cases, checks, "to_without_me_lid", nd("notification", &[("from", GROUP2), ("id", "x"), ("t", "1"), ("to", "100001:2@lid")], C::Nodes(vec![])), &plain);
    env_case(cases, checks, "to_matches_lid", nd("notification", &[("from", GROUP2), ("id", "x"), ("t", "1"), ("to", "100001:2@lid")], C::Nodes(vec![])), &with_lid);
    env_case(cases, checks, "to_matches_pn", nd("notification", &[("from", GROUP2), ("id", "x"), ("t", "1"), ("to", "200002:2@s.whatsapp.net")], C::Nodes(vec![])), &with_pn);
    env_case(cases, checks, "to_mismatch", nd("notification", &[("from", GROUP2), ("id", "x"), ("t", "1"), ("to", "100003:2@lid")], C::Nodes(vec![])), &with_lid);
    env_case(cases, checks, "to_empty", nd("notification", &[("from", GROUP2), ("id", "x"), ("t", "1"), ("to", "")], C::Nodes(vec![])), &with_lid);
    env_case(cases, checks, "from_missing", nd("notification", &[("id", "x"), ("t", "1")], C::Nodes(vec![])), &plain);
    env_case(cases, checks, "from_pn", nd("notification", &[("from", "200002@s.whatsapp.net"), ("id", "x"), ("t", "1")], C::Nodes(vec![])), &plain);
    env_case(cases, checks, "from_creator_time", nd("notification", &[("from", "200002-1234567890@g.us"), ("id", "x"), ("t", "1")], C::Nodes(vec![])), &plain);
    for (name, author) in [("bot", "200002@bot"), ("msgr", "200002@msgr"), ("interop", "1-200002@interop"), ("pn", "200002@s.whatsapp.net")] {
        env_case(cases, checks, &format!("author_{}", name),
            nd("notification", &[("from", GROUP2), ("id", "x"), ("t", " +123seconds"), ("participant", author)], C::Nodes(vec![])), &plain);
    }
    for (name, author) in [("device_pn", "200002:2@s.whatsapp.net"), ("leading10", "100002@s.whatsapp.net"), ("device_lid", "100001:2@lid")] {
        env_case(cases, checks, &format!("author_bad_{}", name),
            nd("notification", &[("from", GROUP2), ("id", "x"), ("t", "1"), ("participant", author)], C::Nodes(vec![])), &plain);
    }
    env_case(cases, checks, "participant_pn_valid", nd("notification", &[("from", GROUP2), ("id", "x"), ("t", "1"), ("participant_pn", "200002@s.whatsapp.net")], C::Nodes(vec![])), &plain);
    env_case(cases, checks, "participant_pn_bad_diag", nd("notification", &[("from", GROUP2), ("id", "x"), ("t", "1"), ("participant_pn", "100004@lid")], C::Nodes(vec![])), &plain);
    env_case(cases, checks, "participant_pn_bad_shown_marker", nd("notification", &[("from", GROUP2), ("id", "x"), ("t", "1"), ("participant_pn", "100004@lid"), ("participant_username", "synthetic")],
        C::Nodes(vec![nd("missing_participant_identification", &[], C::None)])), &shown);
    env_case(cases, checks, "participant_pn_bad_hidden_marker", nd("notification", &[("from", GROUP2), ("id", "x"), ("t", "1"), ("participant_pn", "100004@lid")],
        C::Nodes(vec![nd("missing_participant_identification", &[], C::None)])), &plain);
    env_case(cases, checks, "t_missing", nd("notification", &[("from", GROUP2), ("id", "x")], C::Nodes(vec![])), &plain);
    env_case(cases, checks, "t_bad", nd("notification", &[("from", GROUP2), ("id", "x"), ("t", "future")], C::Nodes(vec![])), &plain);
    env_case(cases, checks, "t_range", nd("notification", &[("from", GROUP2), ("id", "x"), ("t", "9007199254740992")], C::Nodes(vec![])), &plain);
    env_case(cases, checks, "lid_mode", nd("notification", &[("from", GROUP2), ("id", "x"), ("t", "1"), ("addressing_mode", "lid")], C::Nodes(vec![])), &plain);
    env_case(cases, checks, "username_hidden", nd("notification", &[("from", GROUP2), ("id", "x"), ("t", "1"), ("participant_username", "synthetic"), ("participant_country_code", "US")], C::Nodes(vec![])), &plain);
    env_case(cases, checks, "username_shown_country_hit", nd("notification", &[("from", GROUP2), ("id", "x"), ("t", "1"), ("participant_username", "synthetic"), ("participant_country_code", "BR")], C::Nodes(vec![])), &shown);
    env_case(cases, checks, "country_miss", nd("notification", &[("from", GROUP2), ("id", "x"), ("t", "1"), ("participant_country_code", "XX")], C::Nodes(vec![])), &shown);
    env_case(cases, checks, "string_content", nd("notification", &[("from", GROUP2), ("id", "x"), ("t", "1")], C::Str("hi".into())), &plain);
    env_case(cases, checks, "bytes_content", nd("notification", &[("from", GROUP2), ("id", "x"), ("t", "1")], C::Bytes(vec![1, 2])), &plain);
    env_case(cases, checks, "unknown_action_before_missing_id", nd("notification", &[("from", GROUP2), ("t", "123")],
        C::Nodes(vec![nd("future_action", &[], C::None)])), &plain);
    env_case(cases, checks, "missing_id", nd("notification", &[("from", GROUP2), ("t", "123")], C::Nodes(vec![])), &plain);
    env_case(cases, checks, "notify_offline", nd("notification", &[("from", GROUP2), ("id", "x"), ("t", "1"), ("notify", "Push Name"), ("offline", "1")], C::Nodes(vec![])), &plain);
    env_case(cases, checks, "null_link_unlink_omitted", nd("notification", &[("from", GROUP2), ("id", "synthetic"), ("t", "123")],
        C::Nodes(vec![
            nd("link", &[("link_type", "future_type")], C::Nodes(vec![nd("group", &[], C::None)])),
            nd("unlink", &[("unlink_type", "future_type")], C::None),
        ])), &plain);
    env_case(cases, checks, "fallback_author_action_error", nd("notification", &[("from", GROUP2), ("id", "x"), ("t", "1")],
        C::Nodes(vec![nd("created_membership_requests", &[("request_method", "invite_link")], C::None)])), &plain);
    env_case(cases, checks, "suggestion_inherited_action_error", base_env(vec![
        nd("revoked_sub_group_suggestions", &[], C::Nodes(vec![
            nd("sub_group_suggestion", &[("jid", GROUP2), ("creator", "200002@s.whatsapp.net"), ("reason", "constructor")], C::None),
        ])),
    ]), &plain);
    env_case(cases, checks, "marker_only_hidden", base_env(vec![nd("missing_participant_identification", &[], C::None)]), &plain);
    env_case(cases, checks, "marker_only_shown", base_env(vec![nd("missing_participant_identification", &[], C::None)]), &shown);
}

fn action_case(cases: &mut Vec<Value>, checks: &mut Checks, name: &str, node: Node, ctx: &CtxIn, facts: &FactsIn) {
    let expect = match run_action(&node, ctx, facts) {
        Ok(Some(a)) => ok_key(normalized_action_key(&a)),
        Ok(None) => ok_key("null".into()),
        Err(e) => gae_err(&e),
    };
    let case = json!({"id": format!("groupnotif.action_parse_{}", name), "node": node_json(&node), "context": ctx.json(), "facts": facts.json(), "expect": expect});
    reg_case(cases, checks, "groupnotif.action_parse", case, "normalized action parse matches oracle");
}

fn strict_participant(attrs: &[(&'static str, &'static str)]) -> Node {
    nd("participant", attrs, C::None)
}

fn gen_actions(cases: &mut Vec<Value>, checks: &mut Checks) {
    let ctx = CtxIn::default();
    let facts = FactsIn::default();
    let shown = CtxIn { username_displayed: true, me_account: vec![jid("200002@s.whatsapp.net")], country: vec![("US".into(), "US".into())], ..CtxIn::default() };
    let no_author = FactsIn { author: None, ..FactsIn::default() };

    action_case(cases, checks, "marker", nd("missing_participant_identification", &[], C::None), &ctx, &facts);
    action_case(cases, checks, "unknown_tag", nd("future_action", &[], C::None), &ctx, &facts);
    action_case(cases, checks, "capi_unknown", nd("is_capi_hosted_group", &[], C::None), &ctx, &facts);
    action_case(cases, checks, "limit_sharing_unknown", nd("limit_sharing_enabled", &[("trigger", "5")], C::None), &ctx, &facts);
    action_case(cases, checks, "add_full", nd("add", &[("reason", "invite")], C::Nodes(vec![
        strict_participant(&[("jid", USER1), ("type", "admin"), ("lid", "99900000000001@lid"), ("phone_number", "55510000009@s.whatsapp.net"),
            ("display_name", "Alice"), ("username", "alice"), ("join_time", "1700000000"), ("group_history_sent_state", "HISTORY_SENT")]),
        strict_participant(&[("jid", "55510000005@s.whatsapp.net")]),
    ])), &ctx, &facts);
    for (name, reason) in [("accept", "accept"), ("special", "default_sub_group_admin_add"), ("plainwire", "default_subgroup_admin_add"), ("unknown", "bogus")] {
        action_case(cases, checks, &format!("add_reason_{}", name),
            nd("add", &[("reason", reason)], C::Nodes(vec![strict_participant(&[("jid", USER1)])])), &ctx, &facts);
    }
    action_case(cases, checks, "add_bad_type", nd("add", &[], C::Nodes(vec![strict_participant(&[("jid", USER1), ("type", "future_role")])])), &ctx, &facts);
    action_case(cases, checks, "add_missing_jid", nd("add", &[], C::Nodes(vec![strict_participant(&[("type", "admin")])])), &ctx, &facts);
    action_case(cases, checks, "add_bad_lid", nd("add", &[], C::Nodes(vec![strict_participant(&[("jid", USER1), ("lid", USER1)])])), &ctx, &facts);
    action_case(cases, checks, "add_bad_phone", nd("add", &[], C::Nodes(vec![strict_participant(&[("jid", USER1), ("phone_number", "999@lid")])])), &ctx, &facts);
    action_case(cases, checks, "add_join_prefix_and_alias_ignored", nd("add", &[], C::Nodes(vec![
        strict_participant(&[("jid", USER1), ("join_time", " +42seconds"), ("participant_username", "legacy")]),
    ])), &ctx, &facts);
    action_case(cases, checks, "add_join_range", nd("add", &[], C::Nodes(vec![
        strict_participant(&[("jid", USER1), ("join_time", "9007199254740992")]),
    ])), &ctx, &facts);
    action_case(cases, checks, "add_string_content", nd("add", &[], C::Str("x".into())), &ctx, &facts);
    action_case(cases, checks, "delete_reasons", nd("delete", &[("reason", "integrity_delete_parent")], C::None), &ctx, &facts);
    action_case(cases, checks, "delete_unknown_reason", nd("delete", &[("reason", "bogus")], C::None), &ctx, &facts);
    action_case(cases, checks, "remove_reason", nd("remove", &[("reason", "default_sub_group_demote")], C::Nodes(vec![strict_participant(&[("jid", USER1)])])), &ctx, &facts);
    action_case(cases, checks, "promote_demote_modify", nd("promote", &[], C::Nodes(vec![strict_participant(&[("jid", USER1)])])), &ctx, &facts);
    action_case(cases, checks, "linked_promote_jid", nd("linked_group_promote", &[("jid", GROUP2)], C::Nodes(vec![strict_participant(&[("jid", USER1)])])), &ctx, &facts);
    action_case(cases, checks, "linked_promote_bad_jid", nd("linked_group_promote", &[("jid", "999@lid")], C::Nodes(vec![strict_participant(&[("jid", USER1)])])), &ctx, &facts);
    action_case(cases, checks, "linked_promote_participant_first", nd("linked_group_promote", &[("jid", "999@lid")], C::Nodes(vec![strict_participant(&[("type", "bogus")])])), &ctx, &facts);
    action_case(cases, checks, "subject_full_ungated_username", nd("subject", &[("subject", "New"), ("s_o", "271060335329480@lid"), ("s_o_pn", ADMIN1), ("s_o_username", "owner-name"), ("s_t", "1704067200")], C::None), &ctx, &facts);
    action_case(cases, checks, "subject_missing", nd("subject", &[], C::None), &ctx, &facts);
    action_case(cases, checks, "subject_bad_owner", nd("subject", &[("subject", "S"), ("s_o", "200002:2@s.whatsapp.net")], C::None), &ctx, &facts);
    action_case(cases, checks, "subject_bad_owner_pn", nd("subject", &[("subject", "S"), ("s_o_pn", "999@lid")], C::None), &ctx, &facts);
    action_case(cases, checks, "subject_time_range", nd("subject", &[("subject", "S"), ("s_t", "9007199254740992")], C::None), &ctx, &facts);
    action_case(cases, checks, "description_added", nd("description", &[("id", "d1")], C::Nodes(vec![nd("body", &[], C::Str("text body".into()))])), &ctx, &facts);
    action_case(cases, checks, "description_bytes_body", nd("description", &[("id", "d1")], C::Nodes(vec![nd("body", &[], C::Bytes(b"bytes text".to_vec()))])), &ctx, &facts);
    action_case(cases, checks, "description_empty_body", nd("description", &[("id", "d1")], C::Nodes(vec![nd("body", &[], C::Str("".into()))])), &ctx, &facts);
    action_case(cases, checks, "description_no_body", nd("description", &[("id", "d1")], C::None), &ctx, &facts);
    action_case(cases, checks, "description_deleted", nd("description", &[("id", "d1")], C::Nodes(vec![nd("delete", &[], C::None), nd("body", &[], C::Str("ignored".into()))])), &ctx, &facts);
    action_case(cases, checks, "description_missing_id", nd("description", &[], C::None), &ctx, &facts);
    action_case(cases, checks, "toggles", nd("locked", &[("threshold", "100")], C::None), &ctx, &facts);
    action_case(cases, checks, "unlocked_ignores_threshold", nd("unlocked", &[("threshold", "100")], C::None), &ctx, &facts);
    action_case(cases, checks, "suspended", nd("suspended", &[], C::None), &ctx, &facts);
    action_case(cases, checks, "invite_missing_code", nd("invite", &[], C::None), &ctx, &facts);
    action_case(cases, checks, "ephemeral_full_me", nd("ephemeral", &[("expiration", "604800"), ("trigger", "3")], C::None), &shown, &facts);
    action_case(cases, checks, "ephemeral_not_me", nd("ephemeral", &[("expiration", " 604800x")], C::None), &ctx, &facts);
    action_case(cases, checks, "ephemeral_no_author", nd("ephemeral", &[("expiration", "5")], C::None), &ctx, &no_author);
    action_case(cases, checks, "ephemeral_missing_expiration", nd("ephemeral", &[], C::None), &ctx, &facts);
    action_case(cases, checks, "ephemeral_trigger_range", nd("ephemeral", &[("expiration", "5"), ("trigger", "9007199254740992")], C::None), &ctx, &facts);
    action_case(cases, checks, "not_ephemeral_attrs_ignored", nd("not_ephemeral", &[("expiration", "5"), ("trigger", "1")], C::None), &ctx, &facts);
    action_case(cases, checks, "revoke_valid", nd("revoke", &[], C::Nodes(vec![strict_participant(&[("jid", USER1), ("expiration", "1893456000")])])), &ctx, &facts);
    action_case(cases, checks, "revoke_missing_expiration", nd("revoke", &[], C::Nodes(vec![strict_participant(&[("jid", USER1)])])), &ctx, &facts);
    action_case(cases, checks, "revoke_string_content", nd("revoke", &[], C::Str("x".into())), &ctx, &facts);
    action_case(cases, checks, "growth_locked_valid", nd("growth_locked", &[("expiration", "1893456000"), ("type", "invite")], C::None), &ctx, &facts);
    action_case(cases, checks, "growth_locked_missing_type", nd("growth_locked", &[("expiration", "5")], C::None), &ctx, &facts);
    action_case(cases, checks, "link_action_valid", nd("link", &[("link_type", "sub_group")], C::Nodes(vec![
        nd("group", &[("jid", GROUP2), ("subject", "Sub"), ("s_t", "42")], C::Nodes(vec![nd("hidden_group", &[], C::None)])),
    ])), &ctx, &facts);
    action_case(cases, checks, "link_action_parent_hidden_none", nd("link", &[("link_type", "parent_group")], C::Nodes(vec![
        nd("group", &[("jid", GROUP2), ("subject", "Sub"), ("s_t", "42")], C::Nodes(vec![nd("hidden_group", &[], C::None)])),
    ])), &ctx, &facts);
    action_case(cases, checks, "link_action_null", nd("link", &[("link_type", "future_type")], C::Nodes(vec![nd("group", &[], C::None)])), &ctx, &facts);
    action_case(cases, checks, "link_action_prototype", nd("link", &[("link_type", "toString")], C::Nodes(vec![
        nd("group", &[("jid", GROUP2), ("subject", "Sub"), ("s_t", "42")], C::None),
    ])), &ctx, &facts);
    action_case(cases, checks, "link_action_prototype_bad_payload", nd("link", &[("link_type", "toString")], C::Nodes(vec![
        nd("group", &[("jid", "999@lid"), ("subject", "Sub"), ("s_t", "42")], C::None),
    ])), &ctx, &facts);
    action_case(cases, checks, "unlink_action_kind", nd("unlink", &[("unlink_type", "sub_group"), ("unlink_reason", "delete_parent")],
        C::Nodes(vec![nd("group", &[("jid", GROUP2), ("subject", "Sub"), ("s_t", "42")], C::None)])), &ctx, &facts);
    action_case(cases, checks, "unlink_action_null", nd("unlink", &[("unlink_type", "future_type")], C::None), &ctx, &facts);
    action_case(cases, checks, "approval_mode_on", nd("membership_approval_mode", &[("triggered", "admin")],
        C::Nodes(vec![nd("group_join", &[("state", "on")], C::None)])), &ctx, &facts);
    action_case(cases, checks, "approval_mode_missing_child", nd("membership_approval_mode", &[], C::None), &ctx, &facts);
    action_case(cases, checks, "approval_mode_missing_state", nd("membership_approval_mode", &[],
        C::Nodes(vec![nd("group_join", &[], C::None)])), &ctx, &facts);
    action_case(cases, checks, "approval_request_valid", nd("membership_approval_request", &[("request_method", "linked_group_join"), ("parent_group_jid", GROUP2)], C::None), &ctx, &facts);
    action_case(cases, checks, "approval_request_prototype_after_parent", nd("membership_approval_request", &[("request_method", "constructor")], C::None), &ctx, &facts);
    action_case(cases, checks, "approval_request_prototype_bad_parent_first", nd("membership_approval_request", &[("request_method", "constructor"), ("parent_group_jid", "999@lid")], C::None), &ctx, &facts);
    action_case(cases, checks, "approval_request_unknown_method", nd("membership_approval_request", &[("request_method", "bogus")], C::None), &ctx, &facts);
    action_case(cases, checks, "approval_request_missing_method", nd("membership_approval_request", &[], C::None), &ctx, &facts);
    action_case(cases, checks, "allow_admin_reports_action", nd("allow_admin_reports", &[("triggered", "admin")], C::None), &ctx, &facts);
    action_case(cases, checks, "reports_action", nd("reports", &[], C::None), &ctx, &facts);
    action_case(cases, checks, "created_requests_shown", nd("created_membership_requests", &[("request_method", "invite_link"), ("suppress_sys_msg", "true")],
        C::Nodes(vec![nd("requested_user", &[("jid", "100002@lid"), ("username", "req-name"), ("phone_number", USER1)], C::None)])), &shown, &facts);
    action_case(cases, checks, "created_requests_hidden_username", nd("created_membership_requests", &[("request_method", "invite_link")],
        C::Nodes(vec![nd("requested_user", &[("jid", "100002@lid"), ("username", "req-name")], C::None)])), &ctx, &facts);
    action_case(cases, checks, "created_requests_fallback_author", nd("created_membership_requests", &[("request_method", "non_admin_add")], C::None), &ctx, &facts);
    action_case(cases, checks, "created_requests_fallback_no_author", nd("created_membership_requests", &[("request_method", "invite_link")], C::None), &ctx, &no_author);
    action_case(cases, checks, "created_requests_prototype_bad_wid_first", nd("created_membership_requests", &[("request_method", "constructor")],
        C::Nodes(vec![nd("requested_user", &[("jid", "broken")], C::None)])), &ctx, &facts);
    action_case(cases, checks, "revoked_requests_valid", nd("revoked_membership_requests", &[],
        C::Nodes(vec![strict_participant(&[("jid", USER1)])])), &ctx, &facts);
    action_case(cases, checks, "revoked_requests_string_content", nd("revoked_membership_requests", &[], C::Bytes(vec![1])), &ctx, &facts);
    action_case(cases, checks, "member_add_mode_valid", nd("member_add_mode", &[], C::Str("all_member_add".into())), &ctx, &facts);
    action_case(cases, checks, "member_add_mode_unknown", nd("member_add_mode", &[], C::Str("bogus".into())), &ctx, &facts);
    action_case(cases, checks, "member_add_mode_empty_content", nd("member_add_mode", &[], C::Str("".into())), &ctx, &facts);
    action_case(cases, checks, "member_add_mode_nodes_content", nd("member_add_mode", &[], C::Nodes(vec![])), &ctx, &facts);
    action_case(cases, checks, "suggestion_created_action", nd("created_sub_group_suggestion", &[], C::Nodes(vec![
        nd("sub_group_suggestion", &[("jid", GROUP2), ("creator", USER1), ("creation", "1700000000")],
            C::Nodes(vec![nd("subject", &[], C::Str("Subj".into()))])),
    ])), &ctx, &facts);
    action_case(cases, checks, "suggestion_revoked_inherited", nd("revoked_sub_group_suggestions", &[], C::Nodes(vec![
        nd("sub_group_suggestion", &[("jid", GROUP2), ("creator", USER1), ("reason", "constructor")], C::None),
    ])), &ctx, &facts);
    action_case(cases, checks, "change_number_action", nd("change_number", &[("jid", ADMIN1)], C::Nodes(vec![
        nd("sub_group_suggestion", &[("jid", GROUP2)], C::None),
    ])), &ctx, &facts);
    action_case(cases, checks, "create_action_delegates", nd("create", &[], C::Nodes(vec![
        nd("group", &[("subject", "S"), ("creation", "100")], C::Nodes(vec![])),
    ])), &ctx, &facts);
}

fn create_case(cases: &mut Vec<Value>, checks: &mut Checks, name: &str, node: Node, ctx: &CtxIn, author: Option<Jid>) {
    let expect = match run_create(&node, &ctx, author.clone()) {
        Ok(c) => ok_key(create_key(&c)),
        Err(e) => cpe_err(&e),
    };
    let case = json!({"id": format!("groupnotif.create_parse_{}", name), "node": node_json(&node), "context": ctx.json(),
        "envelope_author": author.map(|j| j.to_string()), "expect": expect});
    reg_case(cases, checks, "groupnotif.create_parse", case, "normalized create parse matches oracle");
}

fn gen_create(cases: &mut Vec<Value>, checks: &mut Checks) {
    let ctx = CtxIn::default();
    let shown = CtxIn { username_displayed: true, me_account: vec![jid(ADMIN1)], country: vec![("BR".into(), "BR".into())], ..CtxIn::default() };
    let opus = CtxIn { opus_enabled: true, ..CtxIn::default() };
    let author = Some(jid(ADMIN1));

    let full_group = nd("group", &[
        ("subject", "Crew"), ("creator", ADMIN1), ("creator_pn", "55510000009@s.whatsapp.net"),
        ("creator_country_code", "BR"), ("creator_username", "max"), ("creation", "1700000000"),
        ("s_o", "271060335329480@lid"), ("s_o_pn", ADMIN1), ("s_o_username", "sam"), ("s_t", "1700000001"),
        ("size", "3"),
    ], C::Nodes(vec![
        part(&[("jid", "55510000001@s.whatsapp.net"), ("type", "superadmin"), ("join_time", "1700000002")]),
        nd("locked", &[], C::None),
        nd("announcement", &[], C::None),
        nd("description", &[("id", "desc1")], C::Nodes(vec![nd("body", &[], C::Str("About".into()))])),
        nd("ephemeral", &[("expiration", "604800"), ("trigger", "1")], C::None),
        nd("parent", &[("default_membership_approval_mode", "request_required")], C::None),
        nd("linked_parent", &[("jid", GROUP2)], C::None),
        nd("membership_approval_mode", &[], C::Nodes(vec![nd("group_join", &[("state", "on")], C::None)])),
        nd("member_link_mode", &[], C::Str("admin_link".into())),
        nd("member_add_mode", &[], C::Str("all_member_add".into())),
        nd("member_share_group_history_mode", &[], C::Str("all_member_share".into())),
        nd("limit_sharing_enabled", &[], C::None),
    ]));
    create_case(cases, checks, "full_new", nd("create", &[("type", "new"), ("reason", "invite"), ("context_group_jid", GROUP2)],
        C::Nodes(vec![full_group.clone(), nd("auto_add_disabled", &[], C::None)])), &shown, author.clone());
    create_case(cases, checks, "full_old_trigger_unknown", nd("create", &[], C::Nodes(vec![full_group])), &ctx, author.clone());
    create_case(cases, checks, "minimal", nd("create", &[], C::Nodes(vec![
        nd("group", &[("subject", "S"), ("creation", "100")], C::Nodes(vec![])),
    ])), &ctx, None);
    create_case(cases, checks, "wrong_tag", nd("add", &[], C::None), &ctx, None);
    create_case(cases, checks, "missing_group", nd("create", &[], C::None), &ctx, None);
    create_case(cases, checks, "bad_creator_no_ephemeral", nd("create", &[], C::Nodes(vec![
        nd("group", &[("subject", "S"), ("creation", "100"), ("creator", "100002@s.whatsapp.net")], C::Nodes(vec![])),
    ])), &ctx, None);
    create_case(cases, checks, "participant_bad_type_first", nd("create", &[], C::Nodes(vec![
        nd("group", &[("subject", "S"), ("creation", "100")], C::Nodes(vec![strict_participant(&[("type", "bogus")])])),
    ])), &ctx, None);
    create_case(cases, checks, "description_body_no_id", nd("create", &[], C::Nodes(vec![
        nd("group", &[("subject", "S"), ("creation", "100")], C::Nodes(vec![
            nd("description", &[], C::Nodes(vec![nd("body", &[], C::Str("text".into()))])),
        ])),
    ])), &ctx, None);
    create_case(cases, checks, "description_empty_body", nd("create", &[], C::Nodes(vec![
        nd("group", &[("subject", "S"), ("creation", "100")], C::Nodes(vec![
            nd("description", &[("id", "d1")], C::Nodes(vec![nd("body", &[], C::Str("".into()))])),
        ])),
    ])), &ctx, None);
    create_case(cases, checks, "ephemeral_missing_expiration", nd("create", &[], C::Nodes(vec![
        nd("group", &[("subject", "S"), ("creation", "100")], C::Nodes(vec![nd("ephemeral", &[], C::None)])),
    ])), &ctx, None);
    create_case(cases, checks, "ephemeral_range", nd("create", &[], C::Nodes(vec![
        nd("group", &[("subject", "S"), ("creation", "100")], C::Nodes(vec![nd("ephemeral", &[("expiration", "9007199254740992")], C::None)])),
    ])), &ctx, None);
    create_case(cases, checks, "linked_parent_bad", nd("create", &[], C::Nodes(vec![
        nd("group", &[("subject", "S"), ("creation", "100")], C::Nodes(vec![nd("linked_parent", &[("jid", "999@lid")], C::None)])),
    ])), &ctx, None);
    create_case(cases, checks, "linked_parent_no_jid", nd("create", &[], C::Nodes(vec![
        nd("group", &[("subject", "S"), ("creation", "100")], C::Nodes(vec![nd("linked_parent", &[], C::None)])),
    ])), &ctx, None);
    create_case(cases, checks, "subject_missing", nd("create", &[], C::Nodes(vec![
        nd("group", &[("creation", "100")], C::Nodes(vec![])),
    ])), &ctx, None);
    create_case(cases, checks, "creation_missing", nd("create", &[], C::Nodes(vec![
        nd("group", &[("subject", "S")], C::Nodes(vec![])),
    ])), &ctx, None);
    create_case(cases, checks, "creation_wrap", nd("create", &[], C::Nodes(vec![
        nd("group", &[("subject", "S"), ("creation", "4294967297")], C::Nodes(vec![])),
    ])), &ctx, None);
    create_case(cases, checks, "creator_fields_hidden", nd("create", &[], C::Nodes(vec![
        nd("group", &[("subject", "S"), ("creation", "100"), ("creator_country_code", "BR"), ("creator_username", "max"), ("s_o_username", "sam")], C::Nodes(vec![])),
    ])), &ctx, None);
    create_case(cases, checks, "creator_country_unknown", nd("create", &[], C::Nodes(vec![
        nd("group", &[("subject", "S"), ("creation", "100"), ("creator_country_code", "XX")], C::Nodes(vec![])),
    ])), &shown, None);
    create_case(cases, checks, "size_range", nd("create", &[], C::Nodes(vec![
        nd("group", &[("subject", "S"), ("creation", "100"), ("size", "9007199254740992")], C::Nodes(vec![])),
    ])), &ctx, None);
    create_case(cases, checks, "mode_bad_content", nd("create", &[], C::Nodes(vec![
        nd("group", &[("subject", "S"), ("creation", "100")], C::Nodes(vec![nd("member_link_mode", &[], C::Nodes(vec![]))])),
    ])), &ctx, None);
    create_case(cases, checks, "mode_unknown_values", nd("create", &[], C::Nodes(vec![
        nd("group", &[("subject", "S"), ("creation", "100")], C::Nodes(vec![
            nd("member_link_mode", &[], C::Str("bogus".into())),
            nd("member_add_mode", &[], C::Str("bogus".into())),
            nd("member_share_group_history_mode", &[], C::Str("bogus".into())),
        ])),
    ])), &ctx, None);
    create_case(cases, checks, "reason_accept_absent", nd("create", &[("reason", "accept")], C::Nodes(vec![
        nd("group", &[("subject", "S"), ("creation", "100")], C::Nodes(vec![])),
    ])), &ctx, None);
    create_case(cases, checks, "reason_special_admin_add", nd("create", &[("reason", "default_sub_group_admin_add")], C::Nodes(vec![
        nd("group", &[("subject", "S"), ("creation", "100")], C::Nodes(vec![])),
    ])), &ctx, None);
    create_case(cases, checks, "reason_plain_admin_add_absent", nd("create", &[("reason", "default_subgroup_admin_add")], C::Nodes(vec![
        nd("group", &[("subject", "S"), ("creation", "100")], C::Nodes(vec![])),
    ])), &ctx, None);
    create_case(cases, checks, "context_group_bad", nd("create", &[("context_group_jid", "999@lid")], C::Nodes(vec![
        nd("group", &[("subject", "S"), ("creation", "100")], C::Nodes(vec![])),
    ])), &ctx, None);
    create_case(cases, checks, "opus_disables_limit_sharing", nd("create", &[], C::Nodes(vec![
        nd("group", &[("subject", "S"), ("creation", "100")], C::Nodes(vec![nd("limit_sharing_enabled", &[], C::None)])),
    ])), &opus, None);
    create_case(cases, checks, "group_auto_add_child_not_action", nd("create", &[], C::Nodes(vec![
        nd("group", &[("subject", "S"), ("creation", "100")], C::Nodes(vec![nd("auto_add_disabled", &[], C::None)])),
    ])), &ctx, None);
    create_case(cases, checks, "ephemeral_trigger_new_unknown", nd("create", &[("type", "new")], C::Nodes(vec![
        nd("group", &[("subject", "S"), ("creation", "100")], C::Nodes(vec![nd("ephemeral", &[("expiration", "5"), ("trigger", "9")], C::None)])),
    ])), &ctx, None);
}

fn link_key(l: &wacore::stanza::groups::link_normalized::NormalizedLink) -> String {
    format!("{}|{}", l.kind.map(|k| k.as_str().to_string()).unwrap_or_else(|| "null".into()),
        list_key(l.groups.iter().map(|g| format!("{}|{}|{}|{}", g.jid, g.subject, g.subject_time, obo(&g.hidden_subgroup))).collect()))
}
fn unlink_key(u: &wacore::stanza::groups::normalized::NormalizedUnlink) -> String {
    format!("{}|{}", u.kind.map(|k| k.as_str().to_string()).unwrap_or_else(|| "null".into()),
        list_key(u.groups.iter().map(|g| format!("{}|{}|{}", g.jid, g.subject, g.subject_time)).collect()))
}

fn gen_link_unlink(cases: &mut Vec<Value>, checks: &mut Checks) {
    let link_cases: Vec<(&str, Node)> = vec![
        ("sub_hidden", nd("link", &[("link_type", "sub_group")], C::Nodes(vec![
            nd("group", &[("jid", GROUP2), ("subject", "Sub"), ("s_t", "42")],
                C::Nodes(vec![nd("hidden_group", &[], C::None)])),
        ]))),
        ("sub_no_hidden", nd("link", &[("link_type", "sub_group")], C::Nodes(vec![
            nd("group", &[("jid", GROUP2), ("subject", "Sub"), ("s_t", " +42seconds")], C::None),
        ]))),
        ("parent_hidden_child_present", nd("link", &[("link_type", "parent_group")], C::Nodes(vec![
            nd("group", &[("jid", GROUP2), ("subject", "Par"), ("s_t", "42")],
                C::Nodes(vec![nd("hidden_group", &[], C::None)])),
        ]))),
        ("sibling", nd("link", &[("link_type", "sibling_group")], C::Nodes(vec![
            nd("group", &[("jid", GROUP2), ("subject", "Sib"), ("s_t", "42")], C::None)]))),
        ("unknown_null_bad_payload", nd("link", &[("link_type", "future_type")], C::Nodes(vec![nd("group", &[], C::None)]))),
        ("prototype_valid_payload", nd("link", &[("link_type", "toString")], C::Nodes(vec![
            nd("group", &[("jid", GROUP2), ("subject", "S"), ("s_t", "42")], C::None)]))),
        ("prototype_bad_payload", nd("link", &[("link_type", "toString")], C::Nodes(vec![
            nd("group", &[("jid", "999@lid")], C::None)]))),
        ("missing_link_type", nd("link", &[], C::None)),
        ("wrong_tag", nd("unlink", &[("link_type", "sub_group")], C::None)),
        ("missing_subject", nd("link", &[("link_type", "sub_group")], C::Nodes(vec![nd("group", &[("jid", GROUP2)], C::None)]))),
        ("time_range", nd("link", &[("link_type", "sub_group")], C::Nodes(vec![
            nd("group", &[("jid", GROUP2), ("subject", "S"), ("s_t", "9007199254740992")], C::None)]))),
        ("string_content", nd("link", &[("link_type", "sub_group")], C::Str("x".into()))),
        ("empty_groups", nd("link", &[("link_type", "sub_group")], C::None)),
    ];
    for (name, node) in link_cases {
        let expect = match parse_link(&node.as_node_ref()) {
            Ok(l) => ok_key(link_key(&l)),
            Err(e) => gpe_err(&e),
        };
        let case = json!({"id": format!("groupnotif.link_parse_{}", name), "node": node_json(&node), "expect": expect});
        reg_case(cases, checks, "groupnotif.link_parse", case, "normalized link parse matches oracle");
    }
    let unlink_cases: Vec<(&str, Node)> = vec![
        ("parent_plain", nd("unlink", &[("unlink_type", "parent_group")], C::None)),
        ("parent_delete", nd("unlink", &[("unlink_type", "parent_group"), ("unlink_reason", "delete_parent")],
            C::Nodes(vec![nd("group", &[("jid", GROUP2), ("subject", "Par"), ("s_t", "42")], C::None)]))),
        ("parent_integrity", nd("unlink", &[("unlink_type", "parent_group"), ("unlink_reason", "integrity_delete_parent")], C::None)),
        ("sibling_delete_reason", nd("unlink", &[("unlink_type", "sibling_group"), ("unlink_reason", "delete_parent")], C::None)),
        ("sub_delete", nd("unlink", &[("unlink_type", "sub_group"), ("unlink_reason", "delete_parent")], C::None)),
        ("sub_integrity", nd("unlink", &[("unlink_type", "sub_group"), ("unlink_reason", "integrity_delete_parent")], C::None)),
        ("unknown_null_valid_payload", nd("unlink", &[("unlink_type", "future_type")], C::Nodes(vec![
            nd("group", &[("jid", GROUP2), ("subject", "S"), ("s_t", "1")], C::None)]))),
        ("unknown_bad_payload_first", nd("unlink", &[("unlink_type", "future_type")], C::Nodes(vec![nd("group", &[("jid", "999@lid")], C::None)]))),
        ("prototype_valid", nd("unlink", &[("unlink_type", "constructor")], C::None)),
        ("prototype_bad_payload", nd("unlink", &[("unlink_type", "constructor")], C::Nodes(vec![nd("group", &[("jid", "999@lid")], C::None)]))),
        ("missing_type", nd("unlink", &[], C::None)),
        ("unknown_reason_parent", nd("unlink", &[("unlink_type", "parent_group"), ("unlink_reason", "bogus")], C::None)),
        ("wrong_tag_still_parses", nd("whatever", &[("unlink_type", "sub_group")], C::None)),
        ("missing_subject", nd("unlink", &[("unlink_type", "sub_group")], C::Nodes(vec![nd("group", &[("jid", GROUP2)], C::None)]))),
        ("time_range", nd("unlink", &[("unlink_type", "sub_group")], C::Nodes(vec![
            nd("group", &[("jid", GROUP2), ("subject", "S"), ("s_t", "9007199254740992")], C::None)]))),
    ];
    for (name, node) in unlink_cases {
        let expect = match parse_unlink(&node.as_node_ref()) {
            Ok(u) => ok_key(unlink_key(&u)),
            Err(e) => gpe_err(&e),
        };
        let case = json!({"id": format!("groupnotif.unlink_parse_{}", name), "node": node_json(&node), "expect": expect});
        reg_case(cases, checks, "groupnotif.unlink_parse", case, "normalized unlink parse matches oracle");
    }
}

fn gen_suggestions(cases: &mut Vec<Value>, checks: &mut Checks) {
    let parent = jid(GROUP2);
    let bad_parent = jid("999@lid");
    let created_node = |extra: Vec<Node>| {
        nd("created_sub_group_suggestion", &[], C::Nodes(vec![
            nd("sub_group_suggestion", &[("jid", GROUP2), ("creator", USER1), ("creation", "1700000000")],
                C::Nodes({
                    let mut v = vec![nd("subject", &[], C::Str("Subj".into()))];
                    v.extend(extra);
                    v
                })),
        ]))
    };
    let created_cases: Vec<(&str, Node, Jid)> = vec![
        ("full", created_node(vec![
            nd("description", &[], C::Nodes(vec![nd("body", &[], C::Str("Desc".into()))])),
            nd("is_existing_group", &[], C::Str("true".into())),
            nd("participant_count", &[], C::Str(" 42 members".into())),
        ]), parent.clone()),
        ("minimal", created_node(vec![]), parent.clone()),
        ("wrong_tag", nd("revoked_sub_group_suggestions", &[], C::None), parent.clone()),
        ("bad_parent", created_node(vec![]), bad_parent.clone()),
        ("missing_suggestion_child", nd("created_sub_group_suggestion", &[], C::None), parent.clone()),
        ("bad_id", nd("created_sub_group_suggestion", &[], C::Nodes(vec![
            nd("sub_group_suggestion", &[("jid", "999@lid"), ("creator", USER1), ("creation", "100")],
                C::Nodes(vec![nd("subject", &[], C::Str("S".into()))]))])), parent.clone()),
        ("bad_owner", nd("created_sub_group_suggestion", &[], C::Nodes(vec![
            nd("sub_group_suggestion", &[("jid", GROUP2), ("creator", "200002:2@s.whatsapp.net"), ("creation", "100")],
                C::Nodes(vec![nd("subject", &[], C::Str("S".into()))]))])), parent.clone()),
        ("creation_range", nd("created_sub_group_suggestion", &[], C::Nodes(vec![
            nd("sub_group_suggestion", &[("jid", GROUP2), ("creator", USER1), ("creation", "9007199254740992")],
                C::Nodes(vec![nd("subject", &[], C::Str("S".into()))]))])), parent.clone()),
        ("missing_subject_child", nd("created_sub_group_suggestion", &[], C::Nodes(vec![
            nd("sub_group_suggestion", &[("jid", GROUP2), ("creator", USER1), ("creation", "100")], C::None)])), parent.clone()),
        ("empty_subject_content", nd("created_sub_group_suggestion", &[], C::Nodes(vec![
            nd("sub_group_suggestion", &[("jid", GROUP2), ("creator", USER1), ("creation", "100")],
                C::Nodes(vec![nd("subject", &[], C::Str("".into()))]))])), parent.clone()),
        ("empty_description_body", nd("created_sub_group_suggestion", &[], C::Nodes(vec![
            nd("sub_group_suggestion", &[("jid", GROUP2), ("creator", USER1), ("creation", "100")],
                C::Nodes(vec![
                    nd("subject", &[], C::Str("S".into())),
                    nd("description", &[], C::Nodes(vec![nd("body", &[], C::Str("".into()))])),
                ]))])), parent.clone()),
        ("existing_false_text", created_node(vec![nd("is_existing_group", &[], C::Str("yes".into()))]), parent.clone()),
        ("count_bad_text", created_node(vec![nd("participant_count", &[], C::Str("many".into()))]), parent.clone()),
    ];
    for (name, node, par) in created_cases {
        let expect = match parse_created_suggestion(&node.as_node_ref(), &par) {
            Ok(d) => ok_key(created_suggestion_key(&d)),
            Err(e) => spe_err(&e),
        };
        let case = json!({"id": format!("groupnotif.suggestion_created_{}", name), "node": node_json(&node), "parent": par.to_string(), "expect": expect});
        reg_case(cases, checks, "groupnotif.suggestion_created", case, "created suggestion parse matches oracle");
    }
    let revoked_cases: Vec<(&str, Node, Jid)> = vec![
        ("approved", nd("revoked_sub_group_suggestions", &[], C::Nodes(vec![
            nd("sub_group_suggestion", &[("jid", GROUP2), ("creator", USER1), ("reason", "approved")], C::None),
            nd("sub_group_suggestion", &[("jid", GROUP2), ("creator", USER1), ("reason", "bogus")], C::None),
            nd("sub_group_suggestion", &[("jid", GROUP2), ("creator", USER1)], C::None),
        ])), parent.clone()),
        ("inherited_reason", nd("revoked_sub_group_suggestions", &[], C::Nodes(vec![
            nd("sub_group_suggestion", &[("jid", GROUP2), ("creator", USER1), ("reason", "toString")], C::None),
        ])), parent.clone()),
        ("bad_id", nd("revoked_sub_group_suggestions", &[], C::Nodes(vec![
            nd("sub_group_suggestion", &[("jid", "999@lid"), ("creator", USER1)], C::None),
        ])), parent.clone()),
        ("string_content", nd("revoked_sub_group_suggestions", &[], C::Str("x".into())), parent.clone()),
        ("wrong_tag", nd("created_sub_group_suggestion", &[], C::None), parent.clone()),
        ("bad_parent", nd("revoked_sub_group_suggestions", &[], C::None), bad_parent.clone()),
    ];
    for (name, node, par) in revoked_cases {
        let expect = match parse_revoked_suggestions(&node.as_node_ref(), &par) {
            Ok(d) => ok_key(format!("{}|{}", d.parent_group_id,
                list_key(d.suggestions.iter().map(|s| format!("{}|{}|{}", s.id, s.owner, s.reason.map(|r| r.as_str().to_string()).unwrap_or_else(|| "null".into()))).collect()))),
            Err(e) => spe_err(&e),
        };
        let case = json!({"id": format!("groupnotif.suggestion_revoked_{}", name), "node": node_json(&node), "parent": par.to_string(), "expect": expect});
        reg_case(cases, checks, "groupnotif.suggestion_revoked", case, "revoked suggestions parse matches oracle");
    }
    let change_cases: Vec<(&str, Node, Option<Jid>)> = vec![
        ("valid", nd("change_number", &[("jid", ADMIN1)], C::Nodes(vec![
            nd("sub_group_suggestion", &[("jid", GROUP2)], C::None),
        ])), Some(jid(USER1))),
        ("no_author", nd("change_number", &[("jid", ADMIN1)], C::None), None),
        ("bad_author", nd("change_number", &[("jid", ADMIN1)], C::None), Some(jid("200002:2@s.whatsapp.net"))),
        ("bad_suggestion_first", nd("change_number", &[("jid", ADMIN1)], C::Nodes(vec![
            nd("sub_group_suggestion", &[("jid", "999@lid")], C::None),
        ])), None),
        ("missing_new_owner", nd("change_number", &[], C::None), Some(jid(USER1))),
        ("wrong_tag", nd("created_sub_group_suggestion", &[], C::None), Some(jid(USER1))),
    ];
    for (name, node, author) in change_cases {
        let expect = match parse_suggestions_change_number(&node.as_node_ref(), &parent, author.as_ref()) {
            Ok(d) => ok_key(format!("{}|{}|{}|{}", d.parent_group_id,
                list_key(d.suggestions.iter().map(|j| j.to_string()).collect()), d.old_owner, d.new_owner)),
            Err(e) => spe_err(&e),
        };
        let case = json!({"id": format!("groupnotif.suggestion_change_{}", name), "node": node_json(&node), "parent": parent.to_string(),
            "envelope_author": author.map(|j| j.to_string()), "expect": expect});
        reg_case(cases, checks, "groupnotif.suggestion_change", case, "suggestions change number parse matches oracle");
    }
}

fn with_context_case(cases: &mut Vec<Value>, checks: &mut Checks, name: &str, node: Node, ctx: &CtxIn) {
    let expect = match run_with_context(&node, &ctx) {
        Ok(n) => ok_key(notif_key(&Some(n))),
        Err(e) => gpe_err(&e),
    };
    let case = json!({"id": format!("groupnotif.with_context_parse_{}", name), "node": node_json(&node), "context": ctx.json(), "expect": expect});
    reg_case(cases, checks, "groupnotif.with_context_parse", case, "group notification with context parse matches oracle");
}

fn gen_with_context(cases: &mut Vec<Value>, checks: &mut Checks) {
    let plain = CtxIn::default();
    let shown = CtxIn { username_displayed: true, ..CtxIn::default() };
    let add_node = nd("notification", &[("from", GROUP2), ("id", "synthetic"), ("t", "123"), ("participant", USER1)],
        C::Nodes(vec![nd("add", &[], C::Nodes(vec![part(&[("jid", "200002@s.whatsapp.net"), ("join_time", "123")])]))]));
    with_context_case(cases, checks, "base_add", add_node, &plain);
    let raw_node = nd("notification", &[("from", GROUP2), ("id", "synthetic"), ("t", "123")], C::Nodes(vec![
        nd("link", &[("link_type", "future")], C::None),
        nd("create", &[("test_id", "create-source")], C::Nodes(vec![nd("group", &[("creation", "123"), ("subject", "synthetic")], C::None)])),
        nd("unlink", &[("unlink_type", "future")], C::None),
        nd("link", &[("link_type", "parent_group"), ("test_id", "link-source")], C::None),
        nd("link", &[("link_type", "future")], C::None),
        nd("unlink", &[("unlink_type", "parent_group"), ("test_id", "unlink-source")], C::None),
    ]));
    with_context_case(cases, checks, "null_actions_keep_raw_sources", raw_node, &plain);
    with_context_case(cases, checks, "unknown_action", nd("notification", &[("from", GROUP2), ("t", "123")],
        C::Nodes(vec![nd("future_action", &[], C::None)])), &plain);
    with_context_case(cases, checks, "wrong_tag", nd("message", &[("from", GROUP2), ("id", "x"), ("t", "1")], C::Nodes(vec![])), &plain);
    with_context_case(cases, checks, "missing_id_after_actions", nd("notification", &[("from", GROUP2), ("t", "123")],
        C::Nodes(vec![nd("announcement", &[], C::None)])), &plain);
    with_context_case(cases, checks, "bad_participant_pn_dropped", nd("notification", &[("from", GROUP2), ("id", "x"), ("t", "1"), ("participant_pn", "100004@lid")], C::Nodes(vec![])), &plain);
    with_context_case(cases, checks, "marker_gated_hidden", nd("notification", &[("from", GROUP2), ("id", "x"), ("t", "1"), ("participant_username", "synthetic")],
        C::Nodes(vec![nd("missing_participant_identification", &[], C::None)])), &plain);
    with_context_case(cases, checks, "marker_gated_shown", nd("notification", &[("from", GROUP2), ("id", "x"), ("t", "1"), ("participant_username", "synthetic")],
        C::Nodes(vec![nd("missing_participant_identification", &[], C::None)])), &shown);
    with_context_case(cases, checks, "subject_username_ungated", nd("notification", &[("from", GROUP2), ("id", "x"), ("t", "1")],
        C::Nodes(vec![nd("subject", &[("subject", "S"), ("s_o_username", "owner-name")], C::None)])), &plain);
    with_context_case(cases, checks, "unknown_role_rejects", nd("notification", &[("from", GROUP2), ("id", "x"), ("t", "1")],
        C::Nodes(vec![nd("add", &[], C::Nodes(vec![part(&[("type", "future_role")])]))])), &plain);
    with_context_case(cases, checks, "negative_timestamp", nd("notification", &[("from", GROUP2), ("id", "x"), ("t", "-5")],
        C::Nodes(vec![nd("announcement", &[], C::None)])), &plain);
    with_context_case(cases, checks, "adapter_error_before_timestamp", nd("notification", &[("from", GROUP2), ("id", "x"), ("t", "-5")],
        C::Nodes(vec![nd("member_add_mode", &[], C::Str("bogus".into()))])), &plain);
    with_context_case(cases, checks, "ephemeral_overflow_adapter", nd("notification", &[("from", GROUP2), ("id", "x"), ("t", "1")],
        C::Nodes(vec![nd("ephemeral", &[("expiration", "5000000000")], C::None)])), &plain);
    with_context_case(cases, checks, "negative_join_time_adapter", nd("notification", &[("from", GROUP2), ("id", "x"), ("t", "1")],
        C::Nodes(vec![nd("add", &[], C::Nodes(vec![part(&[("jid", USER1), ("join_time", "-5")])]))])), &plain);
}
