use serde_json::{json, Value};
use wacore::iq::groups::{
    AcceptGroupInviteV4Iq, GroupNodeError, GroupSubject, JoinGroupResult, JoinLinkedGroupIq,
    SetGroupSubjectIq,
};
use wacore::iq::passive::{PassiveModeError, PassiveModeSpec};
use wacore::iq::spec::{ContextualRejection, IqSpec};
use wacore::request::IqError;
use wacore_binary::Node;
use crate::common::{hex, jid, nd, node_json, Checks, C};
use crate::specs::query_json;

// The generated contextual module is private in the oracle. Only
// IqResponseError is re-exported. The extractor loads the oracle file
// verbatim as a module so every expected value below is produced by
// running the generated code itself, not a transcription. The crate
// shims in main.rs resolve its crate:: paths to the oracle crate.
#[path = "../../../../../../whatsapp-rust/wacore/src/iq/contextual.rs"]
mod oracle;
use oracle::{md, passive, w_g2, IqResponseError};

const SENT_ID: &str = "sent-id";
const PN: &str = "s.whatsapp.net";
const GROUP: &str = "123@g.us";
const SUBGROUP: &str = "456@g.us";
const ADMIN: &str = "15550000001@s.whatsapp.net";

fn err_code(e: &IqResponseError) -> &'static str {
    match e {
        IqResponseError::RequestContextNotIq => "RequestContextNotIq",
        IqResponseError::RequestContextMissingId => "RequestContextMissingId",
        IqResponseError::RequestContextMissingTo => "RequestContextMissingTo",
        IqResponseError::RequestContextRequired { .. } => "RequestContextRequired",
        IqResponseError::CorrelationMismatch { .. } => "CorrelationMismatch",
        IqResponseError::ResponseGuardFailed { .. } => "ResponseGuardFailed",
        IqResponseError::MissingChild { .. } => "MissingChild",
        IqResponseError::MissingAttribute { .. } => "MissingAttribute",
        IqResponseError::MissingContent { .. } => "MissingContent",
        IqResponseError::NotANumber { .. } => "NotANumber",
        IqResponseError::NotAJid { .. } => "NotAJid",
        IqResponseError::OutOfRange { .. } => "OutOfRange",
        IqResponseError::WrongLength { .. } => "WrongLength",
        IqResponseError::ValueNotAccepted { .. } => "ValueNotAccepted",
        IqResponseError::ValuePinnedMismatch { .. } => "ValuePinnedMismatch",
        IqResponseError::PayloadRejected { .. } => "PayloadRejected",
        IqResponseError::InvalidErrorCode => "InvalidErrorCode",
        IqResponseError::NoErrorPayloadMatched => "NoErrorPayloadMatched",
        IqResponseError::RequiredPayloadMismatch { .. } => "RequiredPayloadMismatch",
        IqResponseError::NoResponseVariantMatched { .. } => "NoResponseVariantMatched",
        IqResponseError::NotSuccessResponse { .. } => "NotSuccessResponse",
        IqResponseError::Rejection { .. } => "Rejection",
        IqResponseError::Other(_) => "Other",
        _ => panic!("unmapped IqResponseError variant"),
    }
}

fn expect_err(code: &str, message: String, debug: String) -> Value {
    json!({"ok": false, "error": {"code": code, "message": message, "debug": debug}})
}

fn resp_expect<T>(r: &Result<T, IqResponseError>, key: impl Fn(&T) -> String) -> Value {
    match r {
        Ok(v) => json!({"ok": true, "key": key(v)}),
        Err(e) => expect_err(err_code(e), e.to_string(), format!("{:?}", e)),
    }
}

fn payload_key(arm: &str, text: &str, code: u64, name: &str, reason: &str) -> String {
    format!("{arm}|{text}|{code}|{name}|{reason}")
}

fn request(to: &str) -> Node {
    nd("iq", &[("id", SENT_ID), ("to", to)], C::None)
}

fn resp(from: &str, kind: &str, children: Vec<Node>) -> Node {
    nd(
        "iq",
        &[("id", SENT_ID), ("from", from), ("type", kind)],
        C::Nodes(children),
    )
}

fn err_child(code: &str, text: Option<&str>) -> Node {
    let mut attrs = vec![("code", code)];
    if let Some(t) = text {
        attrs.push(("text", t));
    }
    nd("error", &attrs, C::None)
}

fn err_resp(from: &str, code: &str, text: &str) -> Node {
    resp(from, "error", vec![err_child(code, Some(text))])
}

fn field_child(name: Option<&str>, reason: Option<&str>) -> Node {
    let mut attrs = Vec::new();
    if let Some(n) = name {
        attrs.push(("name", n));
    }
    if let Some(r) = reason {
        attrs.push(("reason", r));
    }
    nd("field", &attrs, C::None)
}

fn err_resp_field(from: &str, fields: Vec<Node>, content: C) -> Node {
    let error = match content {
        C::Nodes(_) => nd(
            "error",
            &[("code", "406"), ("text", "not-acceptable")],
            C::Nodes(fields),
        ),
        other => nd(
            "error",
            &[("code", "406"), ("text", "not-acceptable")],
            other,
        ),
    };
    resp(from, "error", vec![error])
}

struct Gen<'a> {
    cases: Vec<Value>,
    checks: &'a mut Checks,
}

impl Gen<'_> {
    fn push(&mut self, kind: &str, id: String, case: Value, assert: &str) {
        self.cases.push(case);
        self.checks.reg(kind, "contextual.json", Some(&id), assert);
    }

    fn build(&mut self, name: &str, spec: Value, query: Value) {
        let id = format!("contextual.build_{name}");
        self.push(
            "contextual.build",
            id.clone(),
            json!({"id": id, "op": "build", "spec": spec, "expect": query}),
            "contextual spec build matches oracle query",
        );
    }

    fn plain(&mut self, name: &str, spec: Value, expect: Value) {
        let id = format!("contextual.plain_parse_{name}");
        self.push(
            "contextual.plain_parse",
            id.clone(),
            json!({"id": id, "op": "plain_parse", "spec": spec,
                   "input": node_json(&resp(PN, "result", vec![])), "expect": expect}),
            "contextual plain parse requires request context",
        );
    }

    fn context(&mut self, kind: &str, name: &str, spec: Value, response: &Node, req: &Node, expect: Value) {
        let id = format!("contextual.{kind}_{name}");
        self.push(
            &format!("contextual.{kind}"),
            id.clone(),
            json!({"id": id, "op": "context_parse", "spec": spec,
                   "input": node_json(response), "request": node_json(req),
                   "expect": expect}),
            "contextual parse with request matches oracle",
        );
    }

    fn request_parse(&mut self, kind: &str, name: &str, spec: Value, response: &Node, rid: &str, rto: &str, expect: Value) {
        let id = format!("contextual.{kind}_{name}");
        self.push(
            &format!("contextual.{kind}"),
            id.clone(),
            json!({"id": id, "op": "request_parse", "spec": spec,
                   "input": node_json(response), "request_id": rid, "request_to": rto,
                   "expect": expect}),
            "contextual parse with request id and to matches oracle",
        );
    }
}

fn country_key(r: &md::MakeGetCountryCodeRequestResponse) -> String {
    use md::MakeGetCountryCodeRequestResponse as R;
    match r {
        R::GetCountryCodeResponse(v) => {
            format!("Success|{}|{}", v.country_code_iso, v.r#type)
        }
        R::Error(v) => {
            let arm = match &v.error_country_code_errors {
                Some(md::MakeGetCountryCodeRequestErrorErrorCountryCodeErrors::IQErrorBadRequest(p)) => {
                    payload_key("IQErrorBadRequest", &p.text, p.code, "", "")
                }
                Some(md::MakeGetCountryCodeRequestErrorErrorCountryCodeErrors::IQErrorInternalServerError(p)) => {
                    payload_key("IQErrorInternalServerError", &p.text, p.code, "", "")
                }
                None => "null".into(),
            };
            format!("Error|{}|{}", v.r#type, arm)
        }
    }
}

fn accept_client_key(
    v: &Option<w_g2::MakeAcceptGroupAddRequestClientErrorErrorAcceptGroupAddClientErrors>,
) -> String {
    use w_g2::MakeAcceptGroupAddRequestClientErrorErrorAcceptGroupAddClientErrors as A;
    match v {
        Some(A::IQErrorAlreadyExists(p)) => payload_key("IQErrorAlreadyExists", &p.text, p.code, "", ""),
        Some(A::IQErrorBadRequest(p)) => payload_key("IQErrorBadRequest", &p.text, p.code, "", ""),
        Some(A::IQErrorNotAuthorized(p)) => payload_key("IQErrorNotAuthorized", &p.text, p.code, "", ""),
        Some(A::IQErrorForbidden(p)) => payload_key("IQErrorForbidden", &p.text, p.code, "", ""),
        Some(A::IQErrorItemNotFound(p)) => payload_key("IQErrorItemNotFound", &p.text, p.code, "", ""),
        Some(A::IQErrorConflict(p)) => payload_key("IQErrorConflict", &p.text, p.code, "", ""),
        Some(A::IQErrorGone(p)) => payload_key("IQErrorGone", &p.text, p.code, "", ""),
        Some(A::IQErrorResourceLimit(p)) => payload_key("IQErrorResourceLimit", &p.text, p.code, "", ""),
        Some(A::IQErrorLocked(p)) => payload_key("IQErrorLocked", &p.text, p.code, "", ""),
        Some(A::IQErrorResourceConstraint(p)) => {
            payload_key("IQErrorResourceConstraint", &p.text, p.code, "", "")
        }
        Some(A::IQErrorNotAllowed(p)) => payload_key("IQErrorNotAllowed", &p.text, p.code, "", ""),
        Some(A::IQErrorParentLinkedGroupsParticipantsResourceLimit(p)) => payload_key(
            "IQErrorParentLinkedGroupsParticipantsResourceLimit",
            &p.text,
            p.code,
            "",
            "",
        ),
        Some(A::IQErrorFallbackClient(p)) => {
            payload_key("IQErrorFallbackClient", &p.text, p.code, "", "")
        }
        None => "null".into(),
    }
}

macro_rules! server_key {
    ($v:expr, $t:path) => {{
        use $t as Arm;
        match $v {
            Some(Arm::IQErrorInternalServerError(p)) => {
                payload_key("IQErrorInternalServerError", &p.text, p.code, "", "")
            }
            Some(Arm::IQErrorServiceUnavailable(p)) => {
                payload_key("IQErrorServiceUnavailable", &p.text, p.code, "", "")
            }
            Some(Arm::IQErrorPartialServerError(p)) => {
                payload_key("IQErrorPartialServerError", &p.text, p.code, "", "")
            }
            Some(Arm::IQErrorFallbackServer(p)) => {
                payload_key("IQErrorFallbackServer", &p.text, p.code, "", "")
            }
            None => "null".into(),
        }
    }};
}

fn accept_key(r: &w_g2::MakeAcceptGroupAddRequestResponse) -> String {
    use w_g2::MakeAcceptGroupAddRequestResponse as R;
    match r {
        R::GroupJoinRequestSuccess(v) => format!("GroupJoinRequestSuccess|{}", v.r#type),
        R::Success(v) => format!("Success|{}", v.r#type),
        R::ClientError(v) => format!(
            "ClientError|{}|{}",
            v.r#type,
            accept_client_key(&v.error_accept_group_add_client_errors)
        ),
        R::ServerError(v) => format!(
            "ServerError|{}|{}",
            v.r#type,
            server_key!(
                &v.error_server_errors,
                w_g2::MakeAcceptGroupAddRequestServerErrorErrorServerErrors
            )
        ),
    }
}

fn delete_key(r: &w_g2::MakeDeleteParentGroupRequestResponse) -> String {
    use w_g2::MakeDeleteParentGroupRequestClientErrorErrorDeleteParentGroupClientError as A;
    use w_g2::MakeDeleteParentGroupRequestResponse as R;
    match r {
        R::Success(v) => format!("Success|{}", v.r#type),
        R::ClientError(v) => {
            let arm = match &v.error_delete_parent_group_client_error {
                Some(A::IQErrorBadRequest(p)) => {
                    payload_key("IQErrorBadRequest", &p.text, p.code, "", "")
                }
                Some(A::IQErrorNotAuthorized(p)) => {
                    payload_key("IQErrorNotAuthorized", &p.text, p.code, "", "")
                }
                Some(A::IQErrorItemNotFound(p)) => {
                    payload_key("IQErrorItemNotFound", &p.text, p.code, "", "")
                }
                Some(A::IQErrorRateOverlimit(p)) => {
                    payload_key("IQErrorRateOverlimit", &p.text, p.code, "", "")
                }
                None => "null".into(),
            };
            format!("ClientError|{}|{}", v.r#type, arm)
        }
        R::ServerError(v) => format!(
            "ServerError|{}|{}",
            v.r#type,
            server_key!(
                &v.error_server_errors,
                w_g2::MakeDeleteParentGroupRequestServerErrorErrorServerErrors
            )
        ),
    }
}

fn join_key(r: &w_g2::MakeJoinLinkedGroupRequestResponse) -> String {
    use w_g2::MakeJoinLinkedGroupRequestClientErrorErrorJoinLinkedGroupClientErrors as A;
    use w_g2::MakeJoinLinkedGroupRequestResponse as R;
    match r {
        R::GroupJoinRequestSuccess(v) => format!("GroupJoinRequestSuccess|{}", v.r#type),
        R::Success(v) => format!("Success|{}", v.r#type),
        R::ClientError(v) => {
            let arm = match &v.error_join_linked_group_client_errors {
                Some(A::IQErrorBadRequest(p)) => {
                    payload_key("IQErrorBadRequest", &p.text, p.code, "", "")
                }
                Some(A::IQErrorForbidden(p)) => {
                    payload_key("IQErrorForbidden", &p.text, p.code, "", "")
                }
                Some(A::IQErrorItemNotFound(p)) => {
                    payload_key("IQErrorItemNotFound", &p.text, p.code, "", "")
                }
                Some(A::IQErrorNotAllowed(p)) => {
                    payload_key("IQErrorNotAllowed", &p.text, p.code, "", "")
                }
                Some(A::IQErrorNotAcceptable(p)) => {
                    payload_key("IQErrorNotAcceptable", &p.text, p.code, &p.name, &p.reason)
                }
                Some(A::IQErrorConflict(p)) => {
                    payload_key("IQErrorConflict", &p.text, p.code, "", "")
                }
                Some(A::IQErrorResourceLimit(p)) => {
                    payload_key("IQErrorResourceLimit", &p.text, p.code, "", "")
                }
                Some(A::IQErrorNotAuthorized(p)) => {
                    payload_key("IQErrorNotAuthorized", &p.text, p.code, "", "")
                }
                Some(A::IQErrorUpgradeRequired(p)) => {
                    payload_key("IQErrorUpgradeRequired", &p.text, p.code, "", "")
                }
                Some(A::IQErrorAlreadyExists(p)) => {
                    payload_key("IQErrorAlreadyExists", &p.text, p.code, "", "")
                }
                Some(A::IQErrorFallbackClient(p)) => {
                    payload_key("IQErrorFallbackClient", &p.text, p.code, "", "")
                }
                None => "null".into(),
            };
            format!("ClientError|{}|{}", v.r#type, arm)
        }
        R::ServerError(v) => format!(
            "ServerError|{}|{}",
            v.r#type,
            server_key!(
                &v.error_server_errors,
                w_g2::MakeJoinLinkedGroupRequestServerErrorErrorServerErrors
            )
        ),
    }
}

fn subject_key(r: &w_g2::MakeSetSubjectRequestResponse) -> String {
    use w_g2::MakeSetSubjectRequestClientErrorErrorSetSubjectClientErrors as A;
    use w_g2::MakeSetSubjectRequestResponse as R;
    match r {
        R::Success(v) => format!("Success|{}", v.r#type),
        R::ClientError(v) => {
            let arm = match &v.error_set_subject_client_errors {
                Some(A::IQErrorBadRequest(p)) => {
                    payload_key("IQErrorBadRequest", &p.text, p.code, "", "")
                }
                Some(A::IQErrorItemNotFound(p)) => {
                    payload_key("IQErrorItemNotFound", &p.text, p.code, "", "")
                }
                Some(A::IQErrorNotAuthorized(p)) => {
                    payload_key("IQErrorNotAuthorized", &p.text, p.code, "", "")
                }
                Some(A::IQErrorForbidden(p)) => {
                    payload_key("IQErrorForbidden", &p.text, p.code, "", "")
                }
                Some(A::IQErrorNotAcceptable(p)) => {
                    payload_key("IQErrorNotAcceptable", &p.text, p.code, &p.name, &p.reason)
                }
                Some(A::IQErrorLocked(p)) => {
                    payload_key("IQErrorLocked", &p.text, p.code, "", "")
                }
                Some(A::IQErrorRateOverlimit(p)) => {
                    payload_key("IQErrorRateOverlimit", &p.text, p.code, "", "")
                }
                Some(A::IQErrorFallbackClient(p)) => {
                    payload_key("IQErrorFallbackClient", &p.text, p.code, "", "")
                }
                None => "null".into(),
            };
            format!("ClientError|{}|{}", v.r#type, arm)
        }
        R::ServerError(v) => format!(
            "ServerError|{}|{}",
            v.r#type,
            server_key!(
                &v.error_server_errors,
                w_g2::MakeSetSubjectRequestServerErrorErrorServerErrors
            )
        ),
    }
}

fn group_err_code(e: &GroupNodeError) -> &'static str {
    match e {
        GroupNodeError::Context(_) => "Context",
        GroupNodeError::Rejection(_) => "Rejection",
        GroupNodeError::InvalidGroupJid(_) => "InvalidGroupJid",
        GroupNodeError::MissingJoinResult => "MissingJoinResult",
        GroupNodeError::Structure(_) => "Structure",
        _ => panic!("unmapped GroupNodeError variant in contextual adapter case: {e}"),
    }
}

fn diagnostic_expect(code: &str, message: String, debug: String) -> Value {
    // The IqError diagnostic text form is out of scope (PUBLIC_SPEC
    // section 3). Pin the code and the text before any diagnostic
    // segment. When the oracle renders plainly the prefix is the
    // whole string.
    let prefix = |s: &str| s.split("other(len=").next().unwrap().to_string();
    json!({"ok": false, "error": {"code": code, "diagnostic": true,
           "message_prefix": prefix(&message), "debug_prefix": prefix(&debug)}})
}

fn group_expect_err(e: &GroupNodeError) -> Value {
    if group_err_code(e) == "Rejection" {
        diagnostic_expect("Rejection", e.to_string(), format!("{:?}", e))
    } else {
        expect_err(group_err_code(e), e.to_string(), format!("{:?}", e))
    }
}

fn join_result_expect(r: &Result<JoinGroupResult, GroupNodeError>) -> Value {
    match r {
        Ok(JoinGroupResult::Joined(j)) => json!({"ok": true, "key": format!("Joined|{j}")}),
        Ok(JoinGroupResult::PendingApproval(j)) => {
            json!({"ok": true, "key": format!("PendingApproval|{j}")})
        }
        Err(e) => group_expect_err(e),
    }
}

pub fn gen(dir: &std::path::Path, checks: &mut Checks) {
    let mut g = Gen {
        cases: Vec::new(),
        checks,
    };
    let dummy = resp(PN, "result", vec![]);

    // Constants and flags.
    let id = "contextual.constants_table".to_string();
    g.push(
        "contextual.constants",
        id.clone(),
        json!({"id": id, "op": "constants",
               "expect": {"key": format!("{}|{}|{}", md::MD_NAMESPACE, w_g2::W_G2_NAMESPACE, passive::PASSIVE_NAMESPACE)}}),
        "contextual namespace constants match oracle",
    );
    let country = md::MakeGetCountryCodeRequestSpec;
    let active = passive::MakeActiveIQRequestSpec;
    let passive_iq = passive::MakePassiveIQRequestSpec;
    let accept = w_g2::MakeAcceptGroupAddRequestSpec::new("CODE42", 12345, &jid(ADMIN), jid(GROUP));
    let delete = w_g2::MakeDeleteParentGroupRequestSpec::new(jid(GROUP));
    let join = w_g2::MakeJoinLinkedGroupRequestSpec::new(None, &jid(SUBGROUP), jid(GROUP));
    let subject = w_g2::MakeSetSubjectRequestSpec::new(jid(GROUP), b"Hello".to_vec());
    let flag = |u: bool, h: bool| format!("{u}/{h}");
    let flags_key = [
        flag(country.uses_contextual_response(), country.handles_iq_errors()),
        flag(active.uses_contextual_response(), active.handles_iq_errors()),
        flag(passive_iq.uses_contextual_response(), passive_iq.handles_iq_errors()),
        flag(accept.uses_contextual_response(), accept.handles_iq_errors()),
        flag(delete.uses_contextual_response(), delete.handles_iq_errors()),
        flag(join.uses_contextual_response(), join.handles_iq_errors()),
        flag(subject.uses_contextual_response(), subject.handles_iq_errors()),
        flag(
            PassiveModeSpec::passive().uses_contextual_response(),
            PassiveModeSpec::passive().handles_iq_errors(),
        ),
        flag(
            SetGroupSubjectIq::new(&jid(GROUP), GroupSubject::new("Hi").unwrap())
                .uses_contextual_response(),
            SetGroupSubjectIq::new(&jid(GROUP), GroupSubject::new("Hi").unwrap())
                .handles_iq_errors(),
        ),
        flag(
            AcceptGroupInviteV4Iq::new(&jid(GROUP), "CODE42", 12345, &jid(ADMIN))
                .uses_contextual_response(),
            AcceptGroupInviteV4Iq::new(&jid(GROUP), "CODE42", 12345, &jid(ADMIN))
                .handles_iq_errors(),
        ),
        flag(
            JoinLinkedGroupIq::new(&jid(GROUP), &jid(SUBGROUP)).uses_contextual_response(),
            JoinLinkedGroupIq::new(&jid(GROUP), &jid(SUBGROUP)).handles_iq_errors(),
        ),
    ]
    .join("|");
    let id = "contextual.flags_table".to_string();
    g.push(
        "contextual.flags",
        id.clone(),
        json!({"id": id, "op": "flags", "expect": {"key": flags_key}}),
        "contextual response flags match oracle",
    );

    // Builds.
    g.build("country", json!({"kind": "country"}), query_json(&country.build_iq()));
    g.build("active", json!({"kind": "active"}), query_json(&active.build_iq()));
    g.build("passive", json!({"kind": "passive_iq"}), query_json(&passive_iq.build_iq()));
    g.build(
        "accept",
        json!({"kind": "accept", "code": "CODE42", "expiration": 12345, "admin": ADMIN, "target": GROUP}),
        query_json(&accept.build_iq()),
    );
    let accept_zero =
        w_g2::MakeAcceptGroupAddRequestSpec::new("", 0, &jid(ADMIN), jid(GROUP));
    g.build(
        "accept_zero",
        json!({"kind": "accept", "code": "", "expiration": 0, "admin": ADMIN, "target": GROUP}),
        query_json(&accept_zero.build_iq()),
    );
    g.build(
        "delete_parent",
        json!({"kind": "delete_parent", "target": GROUP}),
        query_json(&delete.build_iq()),
    );
    g.build(
        "join_none",
        json!({"kind": "join_linked", "join_type": null, "jid": SUBGROUP, "target": GROUP}),
        query_json(&join.build_iq()),
    );
    let join_typed = w_g2::MakeJoinLinkedGroupRequestSpec::new(
        Some("sub_group".into()),
        &jid(SUBGROUP),
        jid(GROUP),
    );
    g.build(
        "join_typed",
        json!({"kind": "join_linked", "join_type": "sub_group", "jid": SUBGROUP, "target": GROUP}),
        query_json(&join_typed.build_iq()),
    );
    let join_empty_type =
        w_g2::MakeJoinLinkedGroupRequestSpec::new(Some(String::new()), &jid(SUBGROUP), jid(GROUP));
    g.build(
        "join_empty_type",
        json!({"kind": "join_linked", "join_type": "", "jid": SUBGROUP, "target": GROUP}),
        query_json(&join_empty_type.build_iq()),
    );
    g.build(
        "subject",
        json!({"kind": "set_subject", "target": GROUP, "subject_hex": hex(b"Hello")}),
        query_json(&subject.build_iq()),
    );
    let subject_empty = w_g2::MakeSetSubjectRequestSpec::new(jid(GROUP), vec![]);
    g.build(
        "subject_empty",
        json!({"kind": "set_subject", "target": GROUP, "subject_hex": ""}),
        query_json(&subject_empty.build_iq()),
    );
    let subject_bytes = w_g2::MakeSetSubjectRequestSpec::new(jid(GROUP), vec![0xff, 0x00, 0xfe]);
    g.build(
        "subject_bytes",
        json!({"kind": "set_subject", "target": GROUP, "subject_hex": "ff00fe"}),
        query_json(&subject_bytes.build_iq()),
    );

    // Plain parses always require context.
    macro_rules! plain {
        ($name:expr, $spec_json:expr, $spec:expr) => {
            g.plain(
                $name,
                $spec_json,
                resp_expect(&$spec.parse_response(&dummy.as_node_ref()), |_| "ok".into()),
            )
        };
    }
    plain!("country", json!({"kind": "country"}), country);
    plain!("active", json!({"kind": "active"}), active);
    plain!("passive", json!({"kind": "passive_iq"}), passive_iq);
    plain!(
        "accept",
        json!({"kind": "accept", "code": "CODE42", "expiration": 12345, "admin": ADMIN, "target": GROUP}),
        accept
    );
    plain!("delete_parent", json!({"kind": "delete_parent", "target": GROUP}), delete);
    plain!(
        "join_linked",
        json!({"kind": "join_linked", "join_type": null, "jid": SUBGROUP, "target": GROUP}),
        join
    );
    plain!(
        "set_subject",
        json!({"kind": "set_subject", "target": GROUP, "subject_hex": hex(b"Hello")}),
        subject
    );

    // Country code context parse.
    let cspec = json!({"kind": "country"});
    let creq = request(PN);
    let cc = |iso: Option<&str>| {
        let attrs: Vec<(&str, &str)> = iso.map(|v| vec![("iso", v)]).unwrap_or_default();
        resp(PN, "result", vec![nd("country_code", &attrs, C::None)])
    };
    let country_cases: Vec<(&str, Node, Node)> = vec![
        ("success", cc(Some("BR")), creq.clone()),
        ("success_empty_iso", cc(Some("")), creq.clone()),
        ("missing_child", resp(PN, "result", vec![]), creq.clone()),
        ("missing_iso", cc(None), creq.clone()),
        (
            "extra_child",
            resp(PN, "result", vec![
                nd("country_code", &[("iso", "US")], C::None),
                nd("other", &[], C::None),
            ]),
            creq.clone(),
        ),
        (
            "second_country_code_ignored",
            resp(PN, "result", vec![
                nd("country_code", &[("iso", "BR")], C::None),
                nd("country_code", &[("iso", "US")], C::None),
            ]),
            creq.clone(),
        ),
        ("error_400", err_resp(PN, "400", "bad-request"), creq.clone()),
        ("error_500", err_resp(PN, "500", "internal-server-error"), creq.clone()),
        ("error_crossed_400", err_resp(PN, "400", "internal-server-error"), creq.clone()),
        ("error_crossed_500", err_resp(PN, "500", "bad-request"), creq.clone()),
        ("error_unknown_403", err_resp(PN, "403", "forbidden"), creq.clone()),
        ("error_code_space", err_resp(PN, " 400", "bad-request"), creq.clone()),
        ("error_code_plus", err_resp(PN, "+400", "bad-request"), creq.clone()),
        ("error_code_junk", err_resp(PN, "400x", "bad-request"), creq.clone()),
        ("error_code_float", err_resp(PN, "400.9", "bad-request"), creq.clone()),
        ("error_code_negative", err_resp(PN, "-400", "bad-request"), creq.clone()),
        (
            "error_code_overflow",
            err_resp(PN, "99999999999999999999999", "bad-request"),
            creq.clone(),
        ),
        ("error_code_empty", err_resp(PN, "", "bad-request"), creq.clone()),
        (
            "error_missing_text",
            resp(PN, "error", vec![err_child("400", None)]),
            creq.clone(),
        ),
        (
            "error_missing_code",
            resp(PN, "error", vec![nd("error", &[("text", "bad-request")], C::None)]),
            creq.clone(),
        ),
        (
            "error_two_children",
            resp(PN, "error", vec![
                err_child("400", Some("bad-request")),
                err_child("400", Some("bad-request")),
            ]),
            creq.clone(),
        ),
        (
            "error_extra_child",
            resp(PN, "error", vec![
                err_child("400", Some("bad-request")),
                nd("other", &[], C::None),
            ]),
            creq.clone(),
        ),
        (
            "type_get",
            nd("iq", &[("id", SENT_ID), ("from", PN), ("type", "get")], C::Nodes(vec![
                nd("country_code", &[("iso", "BR")], C::None),
            ])),
            creq.clone(),
        ),
        (
            "tag_not_iq",
            nd("message", &[("id", SENT_ID), ("from", PN), ("type", "result")], C::Nodes(vec![
                nd("country_code", &[("iso", "BR")], C::None),
            ])),
            creq.clone(),
        ),
        ("from_mismatch", resp("g.us", "result", vec![
            nd("country_code", &[("iso", "BR")], C::None),
        ]), creq.clone()),
        (
            "from_missing",
            nd("iq", &[("id", SENT_ID), ("type", "result")], C::Nodes(vec![
                nd("country_code", &[("iso", "BR")], C::None),
            ])),
            creq.clone(),
        ),
        (
            "id_mismatch",
            nd("iq", &[("id", "other-id"), ("from", PN), ("type", "result")], C::Nodes(vec![
                nd("country_code", &[("iso", "BR")], C::None),
            ])),
            creq.clone(),
        ),
        ("request_not_iq", cc(Some("BR")), nd("message", &[("id", SENT_ID), ("to", PN)], C::None)),
        ("request_missing_id", cc(Some("BR")), nd("iq", &[("to", PN)], C::None)),
        ("request_missing_to", cc(Some("BR")), nd("iq", &[("id", SENT_ID)], C::None)),
    ];
    for (name, response, req) in &country_cases {
        let expect = resp_expect(
            &md::MakeGetCountryCodeRequestSpec::parse_sent_response(
                &response.as_node_ref(),
                &req.as_node_ref(),
            ),
            country_key,
        );
        g.context("country_parse", name, cspec.clone(), response, req, expect);
    }
    let expect = resp_expect(
        &country.parse_response_with_request(&cc(Some("BR")).as_node_ref(), SENT_ID, PN),
        country_key,
    );
    g.request_parse("country_parse", "with_request", cspec.clone(), &cc(Some("BR")), SENT_ID, PN, expect);
    let expect = resp_expect(
        &country.parse_response_with_request(&cc(Some("BR")).as_node_ref(), SENT_ID, "g.us"),
        country_key,
    );
    g.request_parse(
        "country_parse",
        "with_request_from_mismatch",
        cspec.clone(),
        &cc(Some("BR")),
        SENT_ID,
        "g.us",
        expect,
    );

    // Passive active and passive context parses.
    for (label, mode, other) in [("active", "active", "passive"), ("passive", "passive", "active")] {
        let spec_json = json!({"kind": if label == "active" { "active" } else { "passive_iq" }});
        let ok_resp = resp(PN, "result", vec![nd(mode, &[], C::None)]);
        let cases: Vec<(&str, Node, Node)> = vec![
            ("success", ok_resp.clone(), creq.clone()),
            ("wrong_child", resp(PN, "result", vec![nd(other, &[], C::None)]), creq.clone()),
            ("no_child", resp(PN, "result", vec![]), creq.clone()),
            (
                "dup_child",
                resp(PN, "result", vec![nd(mode, &[], C::None), nd(mode, &[], C::None)]),
                creq.clone(),
            ),
            (
                "extra_child",
                resp(PN, "result", vec![nd(mode, &[], C::None), nd("other", &[], C::None)]),
                creq.clone(),
            ),
            ("from_group", resp("g.us", "result", vec![nd(mode, &[], C::None)]), creq.clone()),
            (
                "from_missing",
                nd("iq", &[("id", SENT_ID), ("type", "result")], C::Nodes(vec![nd(mode, &[], C::None)])),
                creq.clone(),
            ),
            (
                "id_mismatch",
                nd("iq", &[("id", "other-id"), ("from", PN), ("type", "result")],
                   C::Nodes(vec![nd(mode, &[], C::None)])),
                creq.clone(),
            ),
            ("type_error", err_resp(PN, "400", "bad-request"), creq.clone()),
            (
                "bytes_content",
                nd("iq", &[("id", SENT_ID), ("from", PN), ("type", "result")],
                   C::Bytes(vec![1, 2, 3])),
                creq.clone(),
            ),
            ("request_not_iq", ok_resp.clone(), nd("message", &[("id", SENT_ID), ("to", PN)], C::None)),
            ("request_missing_id", ok_resp.clone(), nd("iq", &[("to", PN)], C::None)),
            ("request_missing_to", ok_resp.clone(), nd("iq", &[("id", SENT_ID)], C::None)),
        ];
        for (name, response, req) in &cases {
            let expect = if label == "active" {
                resp_expect(
                    &passive::MakeActiveIQRequestSpec::parse_sent_response(
                        &response.as_node_ref(),
                        &req.as_node_ref(),
                    ),
                    |r| match r {
                        passive::MakeActiveIQRequestResponse::ActiveIQResponseSuccess(v) => {
                            format!("Success|{}|{}", v.r#type, v.from)
                        }
                    },
                )
            } else {
                resp_expect(
                    &passive::MakePassiveIQRequestSpec::parse_sent_response(
                        &response.as_node_ref(),
                        &req.as_node_ref(),
                    ),
                    |r| match r {
                        passive::MakePassiveIQRequestResponse::PassiveIQResponseSuccess(v) => {
                            format!("Success|{}|{}", v.r#type, v.from)
                        }
                    },
                )
            };
            g.context(
                &format!("{label}_parse"),
                name,
                spec_json.clone(),
                response,
                req,
                expect,
            );
        }
        // Request to is ignored by the passive correlation.
        let expect = if label == "active" {
            resp_expect(
                &active.parse_response_with_request(&ok_resp.as_node_ref(), SENT_ID, "g.us"),
                |r| match r {
                    passive::MakeActiveIQRequestResponse::ActiveIQResponseSuccess(v) => {
                        format!("Success|{}|{}", v.r#type, v.from)
                    }
                },
            )
        } else {
            resp_expect(
                &passive_iq.parse_response_with_request(&ok_resp.as_node_ref(), SENT_ID, "g.us"),
                |r| match r {
                    passive::MakePassiveIQRequestResponse::PassiveIQResponseSuccess(v) => {
                        format!("Success|{}|{}", v.r#type, v.from)
                    }
                },
            )
        };
        g.request_parse(
            &format!("{label}_parse"),
            "with_request_to_ignored",
            spec_json,
            &ok_resp,
            SENT_ID,
            "g.us",
            expect,
        );
    }

    // w:g2 specs.
    let greq = request(GROUP);
    let approval = || nd("membership_approval_request", &[], C::None);
    let server_cases: Vec<(&str, Node)> = vec![
        ("server_500", err_resp(GROUP, "500", "internal-server-error")),
        ("server_503", err_resp(GROUP, "503", "service-unavailable")),
        ("server_530", err_resp(GROUP, "530", "partial-server-error")),
        ("server_fallback_599", err_resp(GROUP, "599", "weird")),
        ("server_600_no_match", err_resp(GROUP, "600", "weird")),
    ];
    let shared_cases: Vec<(&str, Node, Node)> = vec![
        ("from_mismatch", resp(PN, "result", vec![]), greq.clone()),
        (
            "id_mismatch",
            nd("iq", &[("id", "other-id"), ("from", GROUP), ("type", "result")], C::Nodes(vec![])),
            greq.clone(),
        ),
        ("request_not_iq", resp(GROUP, "result", vec![]),
         nd("message", &[("id", SENT_ID), ("to", GROUP)], C::None)),
        ("request_missing_id", resp(GROUP, "result", vec![]), nd("iq", &[("to", GROUP)], C::None)),
        ("request_missing_to", resp(GROUP, "result", vec![]), nd("iq", &[("id", SENT_ID)], C::None)),
        (
            "type_get",
            nd("iq", &[("id", SENT_ID), ("from", GROUP), ("type", "get")], C::Nodes(vec![])),
            greq.clone(),
        ),
        (
            "error_missing_text",
            resp(GROUP, "error", vec![err_child("400", None)]),
            greq.clone(),
        ),
        (
            "error_two_children",
            resp(GROUP, "error", vec![
                err_child("400", Some("bad-request")),
                err_child("400", Some("bad-request")),
            ]),
            greq.clone(),
        ),
        (
            "error_extra_child",
            resp(GROUP, "error", vec![
                err_child("400", Some("bad-request")),
                nd("other", &[], C::None),
            ]),
            greq.clone(),
        ),
        ("error_code_junk", err_resp(GROUP, "400x", "bad-request"), greq.clone()),
    ];

    // Accept group add.
    let aspec = json!({"kind": "accept", "code": "CODE42", "expiration": 12345, "admin": ADMIN, "target": GROUP});
    let mut accept_cases: Vec<(&str, Node, Node)> = vec![
        ("success_bare", resp(GROUP, "result", vec![]), greq.clone()),
        ("success_approval", resp(GROUP, "result", vec![approval()]), greq.clone()),
        (
            "success_approval_twice",
            resp(GROUP, "result", vec![approval(), approval()]),
            greq.clone(),
        ),
        (
            "success_approval_group",
            resp(GROUP, "result", vec![
                nd("group", &[("jid", SUBGROUP)], C::None),
                approval(),
            ]),
            greq.clone(),
        ),
        (
            "success_bytes",
            nd("iq", &[("id", SENT_ID), ("from", GROUP), ("type", "result")], C::Bytes(vec![9])),
            greq.clone(),
        ),
        ("client_304", err_resp(GROUP, "304", "already-exists"), greq.clone()),
        ("client_304_wrong_text", err_resp(GROUP, "304", "gone"), greq.clone()),
        ("client_400", err_resp(GROUP, "400", "bad-request"), greq.clone()),
        ("client_401", err_resp(GROUP, "401", "not-authorized"), greq.clone()),
        ("client_403", err_resp(GROUP, "403", "forbidden"), greq.clone()),
        ("client_404", err_resp(GROUP, "404", "item-not-found"), greq.clone()),
        ("client_409", err_resp(GROUP, "409", "conflict"), greq.clone()),
        ("client_410", err_resp(GROUP, "410", "gone"), greq.clone()),
        ("client_419", err_resp(GROUP, "419", "resource-limit"), greq.clone()),
        ("client_423", err_resp(GROUP, "423", "locked"), greq.clone()),
        ("client_500_constraint", err_resp(GROUP, "500", "resource-constraint"), greq.clone()),
        ("client_405", err_resp(GROUP, "405", "not-allowed"), greq.clone()),
        (
            "client_412",
            err_resp(GROUP, "412", "linked-groups-participants-resource-limit"),
            greq.clone(),
        ),
        ("client_fallback_418", err_resp(GROUP, "418", "teapot"), greq.clone()),
        ("client_400_wrong_text_fallback", err_resp(GROUP, "400", "nope"), greq.clone()),
        ("no_match_399", err_resp(GROUP, "399", "weird"), greq.clone()),
    ];
    accept_cases.extend(server_cases.iter().map(|(n, r)| (*n, r.clone(), greq.clone())));
    accept_cases.extend(shared_cases.iter().map(|(n, r, q)| (*n, r.clone(), q.clone())));
    for (name, response, req) in &accept_cases {
        let expect = resp_expect(
            &w_g2::MakeAcceptGroupAddRequestSpec::parse_sent_response(
                &response.as_node_ref(),
                &req.as_node_ref(),
            ),
            accept_key,
        );
        g.context("accept_parse", name, aspec.clone(), response, req, expect);
    }
    let bare = resp(GROUP, "result", vec![]);
    let expect = resp_expect(
        &accept.parse_response_with_request(&bare.as_node_ref(), SENT_ID, GROUP),
        accept_key,
    );
    g.request_parse("accept_parse", "with_request", aspec.clone(), &bare, SENT_ID, GROUP, expect);

    // Delete parent group.
    let dspec = json!({"kind": "delete_parent", "target": GROUP});
    let mut delete_cases: Vec<(&str, Node, Node)> = vec![
        ("success_bare", resp(GROUP, "result", vec![]), greq.clone()),
        (
            "success_bytes",
            nd("iq", &[("id", SENT_ID), ("from", GROUP), ("type", "result")], C::Bytes(vec![9])),
            greq.clone(),
        ),
        ("client_400", err_resp(GROUP, "400", "bad-request"), greq.clone()),
        ("client_401", err_resp(GROUP, "401", "not-authorized"), greq.clone()),
        ("client_404", err_resp(GROUP, "404", "item-not-found"), greq.clone()),
        ("client_429", err_resp(GROUP, "429", "rate-overlimit"), greq.clone()),
        ("client_418_no_fallback", err_resp(GROUP, "418", "teapot"), greq.clone()),
        ("client_400_wrong_text", err_resp(GROUP, "400", "nope"), greq.clone()),
    ];
    delete_cases.extend(server_cases.iter().map(|(n, r)| (*n, r.clone(), greq.clone())));
    delete_cases.extend(shared_cases.iter().map(|(n, r, q)| (*n, r.clone(), q.clone())));
    for (name, response, req) in &delete_cases {
        let expect = resp_expect(
            &w_g2::MakeDeleteParentGroupRequestSpec::parse_sent_response(
                &response.as_node_ref(),
                &req.as_node_ref(),
            ),
            delete_key,
        );
        g.context("delete_parse", name, dspec.clone(), response, req, expect);
    }
    let expect = resp_expect(
        &delete.parse_response_with_request(&bare.as_node_ref(), SENT_ID, GROUP),
        delete_key,
    );
    g.request_parse("delete_parse", "with_request", dspec.clone(), &bare, SENT_ID, GROUP, expect);

    // Join linked group.
    let jspec = json!({"kind": "join_linked", "join_type": null, "jid": SUBGROUP, "target": GROUP});
    let mut join_cases: Vec<(&str, Node, Node)> = vec![
        ("success_bare", resp(GROUP, "result", vec![]), greq.clone()),
        ("success_approval", resp(GROUP, "result", vec![approval()]), greq.clone()),
        (
            "success_approval_twice",
            resp(GROUP, "result", vec![approval(), approval()]),
            greq.clone(),
        ),
        ("client_400", err_resp(GROUP, "400", "bad-request"), greq.clone()),
        ("client_403", err_resp(GROUP, "403", "forbidden"), greq.clone()),
        ("client_404", err_resp(GROUP, "404", "item-not-found"), greq.clone()),
        ("client_405", err_resp(GROUP, "405", "not-allowed"), greq.clone()),
        (
            "client_406_field",
            err_resp_field(GROUP, vec![field_child(Some("subject"), Some("too-long"))], C::Nodes(vec![])),
            greq.clone(),
        ),
        (
            "client_406_no_field",
            err_resp(GROUP, "406", "not-acceptable"),
            greq.clone(),
        ),
        (
            "client_406_field_missing_name",
            err_resp_field(GROUP, vec![field_child(None, Some("too-long"))], C::Nodes(vec![])),
            greq.clone(),
        ),
        (
            "client_406_field_missing_reason",
            err_resp_field(GROUP, vec![field_child(Some("subject"), None)], C::Nodes(vec![])),
            greq.clone(),
        ),
        (
            "client_406_two_fields",
            err_resp_field(
                GROUP,
                vec![
                    field_child(Some("a"), Some("b")),
                    field_child(Some("c"), Some("d")),
                ],
                C::Nodes(vec![]),
            ),
            greq.clone(),
        ),
        (
            "client_406_error_bytes",
            err_resp_field(GROUP, vec![], C::Bytes(vec![1])),
            greq.clone(),
        ),
        (
            "client_406_error_string",
            err_resp_field(GROUP, vec![], C::Str("x".into())),
            greq.clone(),
        ),
        ("client_409", err_resp(GROUP, "409", "conflict"), greq.clone()),
        ("client_419", err_resp(GROUP, "419", "resource-limit"), greq.clone()),
        ("client_401", err_resp(GROUP, "401", "not-authorized"), greq.clone()),
        ("client_426", err_resp(GROUP, "426", "upgrade-required"), greq.clone()),
        ("client_304", err_resp(GROUP, "304", "already-exists"), greq.clone()),
        ("client_fallback_418", err_resp(GROUP, "418", "teapot"), greq.clone()),
    ];
    join_cases.extend(server_cases.iter().map(|(n, r)| (*n, r.clone(), greq.clone())));
    join_cases.extend(shared_cases.iter().map(|(n, r, q)| (*n, r.clone(), q.clone())));
    for (name, response, req) in &join_cases {
        let expect = resp_expect(
            &w_g2::MakeJoinLinkedGroupRequestSpec::parse_sent_response(
                &response.as_node_ref(),
                &req.as_node_ref(),
            ),
            join_key,
        );
        g.context("join_parse", name, jspec.clone(), response, req, expect);
    }
    let expect = resp_expect(
        &join.parse_response_with_request(&bare.as_node_ref(), SENT_ID, GROUP),
        join_key,
    );
    g.request_parse("join_parse", "with_request", jspec.clone(), &bare, SENT_ID, GROUP, expect);

    // Set subject.
    let sspec = json!({"kind": "set_subject", "target": GROUP, "subject_hex": hex(b"Hello")});
    let mut subject_cases: Vec<(&str, Node, Node)> = vec![
        ("success_bare", resp(GROUP, "result", vec![]), greq.clone()),
        (
            "success_bytes",
            nd("iq", &[("id", SENT_ID), ("from", GROUP), ("type", "result")], C::Bytes(vec![9])),
            greq.clone(),
        ),
        ("client_400", err_resp(GROUP, "400", "bad-request"), greq.clone()),
        ("client_404", err_resp(GROUP, "404", "item-not-found"), greq.clone()),
        ("client_401", err_resp(GROUP, "401", "not-authorized"), greq.clone()),
        ("client_403", err_resp(GROUP, "403", "forbidden"), greq.clone()),
        (
            "client_406_field",
            err_resp_field(GROUP, vec![field_child(Some("subject"), Some("too-long"))], C::Nodes(vec![])),
            greq.clone(),
        ),
        ("client_406_no_field", err_resp(GROUP, "406", "not-acceptable"), greq.clone()),
        (
            "client_406_field_missing_name",
            err_resp_field(GROUP, vec![field_child(None, Some("too-long"))], C::Nodes(vec![])),
            greq.clone(),
        ),
        ("client_423", err_resp(GROUP, "423", "locked"), greq.clone()),
        ("client_429", err_resp(GROUP, "429", "rate-overlimit"), greq.clone()),
        ("client_fallback_418", err_resp(GROUP, "418", "teapot"), greq.clone()),
    ];
    subject_cases.extend(server_cases.iter().map(|(n, r)| (*n, r.clone(), greq.clone())));
    subject_cases.extend(shared_cases.iter().map(|(n, r, q)| (*n, r.clone(), q.clone())));
    for (name, response, req) in &subject_cases {
        let expect = resp_expect(
            &w_g2::MakeSetSubjectRequestSpec::parse_sent_response(
                &response.as_node_ref(),
                &req.as_node_ref(),
            ),
            subject_key,
        );
        g.context("subject_parse", name, sspec.clone(), response, req, expect);
    }
    let expect = resp_expect(
        &subject.parse_response_with_request(&bare.as_node_ref(), SENT_ID, GROUP),
        subject_key,
    );
    g.request_parse("subject_parse", "with_request", sspec.clone(), &bare, SENT_ID, GROUP, expect);

    // Adapters: passive mode.
    for (label, spec, passive_flag) in [
        ("active", PassiveModeSpec::active(), false),
        ("passive", PassiveModeSpec::passive(), true),
    ] {
        let mode = if passive_flag { "passive" } else { "active" };
        let other = if passive_flag { "active" } else { "passive" };
        let spec_json = json!({"kind": "passive_mode", "passive": passive_flag});
        let cases: Vec<(&str, Node, Node)> = vec![
            ("success", resp(PN, "result", vec![nd(mode, &[], C::None)]), creq.clone()),
            ("wrong_child", resp(PN, "result", vec![nd(other, &[], C::None)]), creq.clone()),
            (
                "id_mismatch",
                nd("iq", &[("id", "other-id"), ("from", PN), ("type", "result")],
                   C::Nodes(vec![nd(mode, &[], C::None)])),
                creq.clone(),
            ),
            ("request_missing_to", resp(PN, "result", vec![nd(mode, &[], C::None)]),
             nd("iq", &[("id", SENT_ID)], C::None)),
        ];
        for (name, response, req) in &cases {
            let r = spec.parse_response_with_context(&response.as_node_ref(), &req.as_node_ref());
            let expect = match &r {
                Ok(()) => json!({"ok": true, "key": "true"}),
                Err(e) => {
                    let code = match e {
                        PassiveModeError::Parse(_) => "Parse",
                        PassiveModeError::Context(_) => "Context",
                        _ => panic!("unmapped PassiveModeError variant"),
                    };
                    expect_err(code, e.to_string(), format!("{:?}", e))
                }
            };
            g.context(
                &format!("adapter_passive_{label}"),
                name,
                spec_json.clone(),
                response,
                req,
                expect,
            );
        }
    }

    // Adapters: group subject.
    let gspec = json!({"kind": "group_subject", "group": GROUP, "subject": "Hello"});
    let group_subject =
        SetGroupSubjectIq::new(&jid(GROUP), GroupSubject::new("Hello").unwrap());
    let subject_adapter_cases: Vec<(&str, Node, Node)> = vec![
        ("success", resp(GROUP, "result", vec![]), greq.clone()),
        ("client_error", err_resp(GROUP, "403", "forbidden"), greq.clone()),
        ("server_error", err_resp(GROUP, "503", "service-unavailable"), greq.clone()),
        ("fallback_error", err_resp(GROUP, "418", "teapot"), greq.clone()),
        ("from_mismatch", resp(PN, "result", vec![]), greq.clone()),
        (
            "type_get",
            nd("iq", &[("id", SENT_ID), ("from", GROUP), ("type", "get")], C::Nodes(vec![])),
            greq.clone(),
        ),
        ("request_missing_id", resp(GROUP, "result", vec![]), nd("iq", &[("to", GROUP)], C::None)),
    ];
    for (name, response, req) in &subject_adapter_cases {
        let r = group_subject
            .parse_response_with_context(&response.as_node_ref(), &req.as_node_ref());
        let expect = match &r {
            Ok(()) => json!({"ok": true, "key": "true"}),
            Err(e) => group_expect_err(e),
        };
        g.context("adapter_subject", name, gspec.clone(), response, req, expect);
    }

    // Adapters: accept V4.
    let vspec = json!({"kind": "accept_v4", "group": GROUP, "code": "CODE42", "expiration": 12345, "admin": ADMIN});
    let v4 = AcceptGroupInviteV4Iq::new(&jid(GROUP), "CODE42", 12345, &jid(ADMIN));
    let v4_cases: Vec<(&str, Node, Node)> = vec![
        ("approval", resp(GROUP, "result", vec![approval()]), greq.clone()),
        (
            "approval_group_child",
            resp(GROUP, "result", vec![
                nd("group", &[("jid", SUBGROUP)], C::None),
                approval(),
            ]),
            greq.clone(),
        ),
        (
            "approval_community_child",
            resp(GROUP, "result", vec![
                nd("community", &[("jid", SUBGROUP)], C::None),
                approval(),
            ]),
            greq.clone(),
        ),
        ("bare_joined", resp(GROUP, "result", vec![]), greq.clone()),
        (
            "group_child_joined",
            resp(GROUP, "result", vec![nd("group", &[("jid", SUBGROUP)], C::None)]),
            greq.clone(),
        ),
        (
            "community_child_joined",
            resp(GROUP, "result", vec![nd("community", &[("jid", SUBGROUP)], C::None)]),
            greq.clone(),
        ),
        (
            "group_child_bad_jid",
            resp(GROUP, "result", vec![nd("group", &[("jid", "not a jid!!")], C::None)]),
            greq.clone(),
        ),
        (
            "group_child_missing_jid",
            resp(GROUP, "result", vec![nd("group", &[], C::None)]),
            greq.clone(),
        ),
        ("client_error", err_resp(GROUP, "410", "gone"), greq.clone()),
        ("server_error", err_resp(GROUP, "500", "internal-server-error"), greq.clone()),
        ("from_mismatch", resp(PN, "result", vec![]), greq.clone()),
    ];
    for (name, response, req) in &v4_cases {
        let r = v4.parse_response_with_context(&response.as_node_ref(), &req.as_node_ref());
        g.context("adapter_accept", name, vspec.clone(), response, req, join_result_expect(&r));
    }

    // Adapters: join linked group.
    let lspec = json!({"kind": "join_linked_group", "parent": GROUP, "subgroup": SUBGROUP});
    let linked = JoinLinkedGroupIq::new(&jid(GROUP), &jid(SUBGROUP));
    let linked_cases: Vec<(&str, Node, Node)> = vec![
        ("approval", resp(GROUP, "result", vec![approval()]), greq.clone()),
        ("bare_joined", resp(GROUP, "result", vec![]), greq.clone()),
        (
            "linked_wrapper",
            resp(GROUP, "result", vec![nd(
                "linked_group",
                &[],
                C::Nodes(vec![nd("group", &[("id", "789")], C::None)]),
            )]),
            greq.clone(),
        ),
        (
            "group_child_joined",
            resp(GROUP, "result", vec![nd("group", &[("jid", SUBGROUP)], C::None)]),
            greq.clone(),
        ),
        (
            "approval_child_with_jid",
            resp(GROUP, "result", vec![nd(
                "membership_approval_request",
                &[("jid", SUBGROUP)],
                C::None,
            )]),
            greq.clone(),
        ),
        ("client_error", err_resp(GROUP, "404", "item-not-found"), greq.clone()),
        ("server_error", err_resp(GROUP, "503", "service-unavailable"), greq.clone()),
        ("from_mismatch", resp(PN, "result", vec![]), greq.clone()),
    ];
    for (name, response, req) in &linked_cases {
        let r = linked.parse_response_with_context(&response.as_node_ref(), &req.as_node_ref());
        g.context("adapter_join", name, lspec.clone(), response, req, join_result_expect(&r));
    }

    // IqResponseError taxonomy constructs.
    let constructs: Vec<(&str, IqResponseError, Value)> = vec![
        ("request_context_not_iq", IqResponseError::RequestContextNotIq,
         json!({"variant": "RequestContextNotIq"})),
        ("request_context_missing_id", IqResponseError::RequestContextMissingId,
         json!({"variant": "RequestContextMissingId"})),
        ("request_context_missing_to", IqResponseError::RequestContextMissingTo,
         json!({"variant": "RequestContextMissingTo"})),
        (
            "request_context_required",
            IqResponseError::RequestContextRequired { module: "WASmaxMdGetCountryCodeRPC", guard: "request_context_required" },
            json!({"variant": "RequestContextRequired", "module": "WASmaxMdGetCountryCodeRPC", "guard": "request_context_required"}),
        ),
        (
            "correlation_mismatch",
            IqResponseError::CorrelationMismatch { module: "WASmaxGroupsSetSubjectRPC", field: "from", expected: GROUP.into() },
            json!({"variant": "CorrelationMismatch", "module": "WASmaxGroupsSetSubjectRPC", "field": "from", "expected": GROUP}),
        ),
        (
            "response_guard_failed",
            IqResponseError::ResponseGuardFailed { module: "WASmaxGroupsSetSubjectRPC" },
            json!({"variant": "ResponseGuardFailed", "module": "WASmaxGroupsSetSubjectRPC"}),
        ),
        (
            "missing_child",
            IqResponseError::MissingChild { tag: "country_code" },
            json!({"variant": "MissingChild", "tag": "country_code"}),
        ),
        (
            "missing_attribute",
            IqResponseError::MissingAttribute { name: "iso" },
            json!({"variant": "MissingAttribute", "name": "iso"}),
        ),
        (
            "missing_content",
            IqResponseError::MissingContent { tag: "subject".into() },
            json!({"variant": "MissingContent", "tag": "subject"}),
        ),
        (
            "not_a_number",
            IqResponseError::NotANumber { field: "code" },
            json!({"variant": "NotANumber", "field": "code"}),
        ),
        (
            "not_a_jid",
            IqResponseError::NotAJid { field: "from" },
            json!({"variant": "NotAJid", "field": "from"}),
        ),
        (
            "out_of_range",
            IqResponseError::OutOfRange { field: "code", value: "999".into() },
            json!({"variant": "OutOfRange", "field": "code", "value": "999"}),
        ),
        (
            "wrong_length",
            IqResponseError::WrongLength { field: "subject", length: 3 },
            json!({"variant": "WrongLength", "field": "subject", "length": 3}),
        ),
        (
            "value_not_accepted",
            IqResponseError::ValueNotAccepted { field: "from", value: "Some(\"g.us\")".into() },
            json!({"variant": "ValueNotAccepted", "field": "from", "value": "Some(\"g.us\")"}),
        ),
        (
            "value_pinned_mismatch",
            IqResponseError::ValuePinnedMismatch { field: "type", expected: "result", value: "\"get\"".into() },
            json!({"variant": "ValuePinnedMismatch", "field": "type", "expected": "result", "value": "\"get\""}),
        ),
        (
            "payload_rejected",
            IqResponseError::PayloadRejected { union_name: "MakeSetSubjectRequestResponse", arm: "Success" },
            json!({"variant": "PayloadRejected", "union_name": "MakeSetSubjectRequestResponse", "arm": "Success"}),
        ),
        ("invalid_error_code", IqResponseError::InvalidErrorCode,
         json!({"variant": "InvalidErrorCode"})),
        ("no_error_payload_matched", IqResponseError::NoErrorPayloadMatched,
         json!({"variant": "NoErrorPayloadMatched"})),
        (
            "required_payload_mismatch",
            IqResponseError::RequiredPayloadMismatch { variant: "SetSubjectResponseClientError", field: "errorSetSubjectClientErrors" },
            json!({"variant": "RequiredPayloadMismatch", "variant_name": "SetSubjectResponseClientError", "field": "errorSetSubjectClientErrors"}),
        ),
        (
            "no_response_variant_matched",
            IqResponseError::NoResponseVariantMatched { union_name: "MakeSetSubjectRequestResponse" },
            json!({"variant": "NoResponseVariantMatched", "union_name": "MakeSetSubjectRequestResponse"}),
        ),
        (
            "not_success_response",
            IqResponseError::NotSuccessResponse { reason: "gone".into() },
            json!({"variant": "NotSuccessResponse", "reason": "gone"}),
        ),
        (
            "rejection",
            IqResponseError::Rejection { module: "WASmaxGroupsSetSubjectRPC", reason: "locked" },
            json!({"variant": "Rejection", "module": "WASmaxGroupsSetSubjectRPC", "reason": "locked"}),
        ),
        (
            "other",
            IqResponseError::Other("plain failure".into()),
            json!({"variant": "Other", "message": "plain failure"}),
        ),
    ];
    for (name, e, construct) in &constructs {
        let id = format!("contextual.error_taxonomy_{name}");
        g.push(
            "contextual.error_taxonomy",
            id.clone(),
            json!({"id": id, "op": "error_taxonomy", "input": {"construct": construct},
                   "expect": {"code": err_code(e), "message": e.to_string(),
                              "debug": format!("{:?}", e)}}),
            "IqResponseError code message and debug match oracle",
        );
    }
    let from_parse: IqResponseError = "x".parse::<u64>().unwrap_err().into();
    let id = "contextual.error_taxonomy_from_parse_int".to_string();
    g.push(
        "contextual.error_taxonomy",
        id.clone(),
        json!({"id": id, "op": "error_from_parse_int",
               "expect": {"code": err_code(&from_parse), "message": from_parse.to_string(),
                          "debug": format!("{:?}", from_parse)}}),
        "IqResponseError from integer parse error matches oracle",
    );

    // ContextualRejection constructs and node form. The node form is a
    // replica of the pub(super) helper over the public envelope check.
    // Adapter cases above cross-check its message through Rejection.
    let rejection_constructs: Vec<(&str, ContextualRejection, Value)> = vec![
        (
            "iq_server_error",
            ContextualRejection::Iq(IqError::ServerError {
                code: 403,
                text: "forbidden".into(),
                error_type: None,
                backoff: None,
            }),
            json!({"variant": "Iq", "iq_error": {"variant": "ServerError", "code": 403,
                   "text": "forbidden", "error_type": null, "backoff": null}}),
        ),
        (
            "iq_unexpected_type",
            ContextualRejection::Iq(IqError::UnexpectedResponseType {
                got: Some("get".into()),
            }),
            json!({"variant": "Iq", "iq_error": {"variant": "UnexpectedResponseType", "got": "get"}}),
        ),
        (
            "not_error_stanza",
            ContextualRejection::NotErrorStanza,
            json!({"variant": "NotErrorStanza"}),
        ),
    ];
    for (name, e, construct) in &rejection_constructs {
        let code = match e {
            ContextualRejection::Iq(_) => "Iq",
            ContextualRejection::NotErrorStanza => "NotErrorStanza",
            _ => panic!("unmapped ContextualRejection variant"),
        };
        let id = format!("contextual.rejection_{name}");
        g.push(
            "contextual.rejection",
            id.clone(),
            json!({"id": id, "op": "rejection_construct", "input": {"construct": construct},
                   "expect": diagnostic_expect(code, e.to_string(), format!("{:?}", e))["error"]}),
            "ContextualRejection code message and debug match oracle",
        );
    }
    let rejection_nodes: Vec<(&str, Node)> = vec![
        ("error_node", err_resp(GROUP, "403", "forbidden")),
        ("result_node", resp(GROUP, "result", vec![])),
        (
            "get_node",
            nd("iq", &[("id", SENT_ID), ("from", GROUP), ("type", "get")], C::Nodes(vec![])),
        ),
        (
            "error_no_child",
            nd("iq", &[("id", SENT_ID), ("from", GROUP), ("type", "error")], C::Nodes(vec![])),
        ),
    ];
    for (name, node) in &rejection_nodes {
        let rejection =
            match wacore::request::RequestUtils::parse_iq_response_node(&node.as_node_ref()) {
                Err(error) => ContextualRejection::Iq(error),
                Ok(()) => ContextualRejection::NotErrorStanza,
            };
        let code = match &rejection {
            ContextualRejection::Iq(_) => "Iq",
            ContextualRejection::NotErrorStanza => "NotErrorStanza",
            _ => panic!("unmapped ContextualRejection variant"),
        };
        let id = format!("contextual.rejection_node_{name}");
        g.push(
            "contextual.rejection",
            id.clone(),
            json!({"id": id, "op": "rejection_node", "input": node_json(node),
                   "expect": diagnostic_expect(code, rejection.to_string(),
                                                format!("{:?}", rejection))["error"]}),
            "contextual rejection of a node matches oracle envelope check",
        );
    }

    crate::common::write_fixture(dir, "contextual.json", &json!({"cases": g.cases}));
}
