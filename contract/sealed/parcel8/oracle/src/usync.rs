use serde_json::{json, Value};
use std::collections::HashMap;
use wacore::iq::spec::IqSpec;
use wacore::iq::usync::{
    DeviceListResponse, DeviceListSpec, IsOnWhatsAppQueryType, IsOnWhatsAppResult,
    IsOnWhatsAppSpec, IsOnWhatsAppUser, LidQuerySpec, UsyncAddressingMode, UsyncBotProfileResult,
    UsyncBotProfessionalType, UsyncContext, UsyncDeviceSyncHint, UsyncFeature, UsyncMode,
    UsyncOutcome, UsyncParseError, UsyncProjectionError, UsyncProtocol, UsyncProtocolKind,
    UsyncProtocolResult, UsyncQuery, UsyncQuerySpec, UsyncResponse, UsyncSubprotocolError,
    UsyncUser, UsyncValidationError, UserInfo, UserInfoSpec, UsernameLookup, UsernameLookupError,
    UsernameLookupSpec,
};
use wacore::stanza::business::VerifiedName;
use wacore::usync::{
    parse_get_user_devices_response, parse_get_user_devices_response_with_phash, UsyncLidMapping,
    UserDeviceList,
};
use wacore_binary::{Jid, Node, Server};
use crate::common::{hex, jid, nd, node_json, Checks, C};
use crate::specs::query_json;

fn nulls(v: &Option<String>) -> String {
    match v {
        Some(s) => s.clone(),
        None => "null".into(),
    }
}

fn nulls_c(v: &Option<wacore_binary::CompactString>) -> String {
    match v {
        Some(s) => s.to_string(),
        None => "null".into(),
    }
}
fn optj(v: &Option<Jid>) -> String {
    match v {
        Some(j) => j.to_string(),
        None => "null".into(),
    }
}
fn subkey(e: &UsyncSubprotocolError) -> String {
    let code = match e.code {
        Some(c) => c.to_string(),
        None => "null".into(),
    };
    format!("{}:{}:{}", code, nulls(&e.text), match e.backoff {
        Some(b) => b.to_string(),
        None => "null".into(),
    })
}
fn vnkey(v: &VerifiedName) -> String {
    let level = match &v.verified_level {
        Some(l) => format!("{:?}", l),
        None => "null".into(),
    };
    let cert = match &v.certificate {
        Some(b) => hex(b),
        None => "null".into(),
    };
    format!(
        "{}|{}|{}|{}|{}",
        nulls(&v.name),
        nulls(&v.serial),
        nulls(&v.issuer),
        level,
        cert
    )
}
fn device_list_key(l: &UsyncDeviceListResultAlias) -> String {
    let devs: Vec<String> = l
        .devices
        .iter()
        .map(|d| {
            format!(
                "{}:{}:{}",
                d.id,
                match d.key_index {
                    Some(k) => k.to_string(),
                    None => "null".into(),
                },
                d.is_hosted
            )
        })
        .collect();
    format!("list:{}|{}", nulls_c(&l.hash), devs.join(","))
}

// alias to keep helper signatures short
use wacore::iq::usync::UsyncDeviceListResult as UsyncDeviceListResultAlias;

fn outcome_key(r: &UsyncProtocolResult) -> String {
    match r {
        UsyncProtocolResult::Contact(o) => match o {
            UsyncOutcome::Error(e) => format!("E:{}", subkey(e)),
            UsyncOutcome::Value(v) => format!(
                "V:{}|{}|{}",
                v.contact_type,
                nulls_c(&v.username),
                nulls_c(&v.content)
            ),
        },
        UsyncProtocolResult::Devices(o) => match o {
            UsyncOutcome::Error(e) => format!("E:{}", subkey(e)),
            UsyncOutcome::Value(v) => {
                let list = match &v.device_list {
                    Some(l) => device_list_key(l),
                    None => "null".into(),
                };
                let ki = match &v.key_index {
                    Some(k) => format!(
                        "{}|{}|{}",
                        k.timestamp,
                        match &k.signed_key_index_bytes {
                            Some(b) => hex(b),
                            None => "null".into(),
                        },
                        match k.expected_timestamp {
                            Some(t) => t.to_string(),
                            None => "null".into(),
                        }
                    ),
                    None => "null".into(),
                };
                format!("V:{}|ki:{}", list, ki)
            }
        },
        UsyncProtocolResult::Status(o) => match o {
            UsyncOutcome::Error(e) => format!("E:{}", subkey(e)),
            UsyncOutcome::Value(v) => {
                format!("V:{}|{}", nulls_c(&v.status), match v.timestamp {
                    Some(t) => t.to_string(),
                    None => "null".into(),
                })
            }
        },
        UsyncProtocolResult::TextStatus(o) => match o {
            UsyncOutcome::Error(e) => format!("E:{}", subkey(e)),
            UsyncOutcome::Value(v) => format!(
                "V:{}|{}|{}|{}",
                nulls_c(&v.text),
                nulls_c(&v.emoji),
                match v.ephemeral_duration_seconds {
                    Some(d) => d.to_string(),
                    None => "null".into(),
                },
                nulls_c(&v.last_update_time)
            ),
        },
        UsyncProtocolResult::DisappearingMode(o) => match o {
            UsyncOutcome::Error(e) => format!("E:{}", subkey(e)),
            UsyncOutcome::Value(v) => format!(
                "V:{}|{}|{}",
                v.duration_seconds, v.setting_timestamp, v.ephemerality_disabled
            ),
        },
        UsyncProtocolResult::Business(o) => match o {
            UsyncOutcome::Error(e) => format!("E:{}", subkey(e)),
            UsyncOutcome::Value(v) => format!(
                "V:{}|{}",
                match &v.verified_name {
                    Some(n) => vnkey(n),
                    None => "null".into(),
                },
                optj(&v.pn_jid)
            ),
        },
        UsyncProtocolResult::Picture(o) => match o {
            UsyncOutcome::Error(e) => format!("E:{}", subkey(e)),
            UsyncOutcome::Value(v) => format!("V:{}", v),
        },
        UsyncProtocolResult::Lid(o) => match o {
            UsyncOutcome::Error(e) => format!("E:{}", subkey(e)),
            UsyncOutcome::Value(v) => format!("V:{}", optj(v)),
        },
        UsyncProtocolResult::Username(o) => match o {
            UsyncOutcome::Error(e) => format!("E:{}", subkey(e)),
            UsyncOutcome::Value(v) => format!("V:{}", nulls_c(v)),
        },
        UsyncProtocolResult::Bot(o) => match o {
            UsyncOutcome::Error(e) => format!("E:{}", subkey(e)),
            UsyncOutcome::Value(v) => format!("V:{}", botkey(v)),
        },
        UsyncProtocolResult::Features(o) => match o {
            UsyncOutcome::Error(e) => format!("E:{}", subkey(e)),
            UsyncOutcome::Value(v) => {
                let parts: Vec<String> = v
                    .iter()
                    .map(|f| format!("{}={}", f.feature.as_str(), f.value))
                    .collect();
                format!("V:{}", parts.join(";"))
            }
        },
        _ => "V:unknown".into(),
    }
}

fn botkey(v: &UsyncBotProfileResult) -> String {
    let prompts: Vec<String> = v
        .prompts
        .iter()
        .map(|p| format!("{}={}", p.emoji, p.text))
        .collect();
    let commands: Vec<String> = v
        .commands
        .iter()
        .map(|c| format!("{}={}", c.name, c.description))
        .collect();
    format!(
        "{}|{}|{}|{}|{}|{}|prompts:{}|commands:{}|cmdsdesc:{}|meta:{}|creator:{}|{}|posing:{}",
        v.name,
        v.attributes,
        v.description,
        v.category,
        v.is_default,
        v.persona_id,
        prompts.join(","),
        commands.join(","),
        v.commands_description,
        match v.is_meta_created {
            Some(b) => b.to_string(),
            None => "null".into(),
        },
        nulls_c(&v.creator_name),
        nulls_c(&v.creator_profile_url),
        match &v.posing_as_professional {
            Some(p) => format!("{:?}", p),
            None => "null".into(),
        }
    )
}

fn response_key(r: &UsyncResponse) -> String {
    let states: Vec<String> = r
        .protocol_states
        .iter()
        .map(|s| {
            format!(
                "{}:{}:{}",
                s.protocol.as_str(),
                match s.refresh_seconds {
                    Some(v) => v.to_string(),
                    None => "null".into(),
                },
                match &s.error {
                    Some(e) => subkey(e),
                    None => "null".into(),
                }
            )
        })
        .collect();
    let users: Vec<String> = r
        .users
        .iter()
        .map(|u| {
            let protos: Vec<String> = u
                .protocols
                .iter()
                .map(|p| format!("{}={}", p.kind().as_str(), outcome_key(p)))
                .collect();
            format!("{}|{}|{}", optj(&u.id), optj(&u.pn_jid), protos.join(";"))
        })
        .collect();
    format!("states:{}|users:{}", states.join(";"), users.join(";"))
}

fn err_opt(e: &Option<UsyncSubprotocolError>) -> String {
    match e {
        Some(x) => subkey(x),
        None => "null".into(),
    }
}

fn ison_key(results: &[IsOnWhatsAppResult]) -> String {
    results
        .iter()
        .map(|r| {
            format!(
                "{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}",
                r.jid,
                optj(&r.lid),
                optj(&r.pn_jid),
                r.is_registered,
                err_opt(&r.contact_error),
                err_opt(&r.lid_error),
                r.is_business,
                err_opt(&r.business_error),
                match &r.verified_name {
                    Some(n) => vnkey(n),
                    None => "null".into(),
                },
                nulls_c(&r.username),
                err_opt(&r.username_error)
            )
        })
        .collect::<Vec<_>>()
        .join(";")
}

fn userinfo_key(map: &HashMap<Jid, UserInfo>) -> String {
    let mut entries: Vec<(&Jid, &UserInfo)> = map.iter().collect();
    entries.sort_by(|a, b| a.0.to_string().cmp(&b.0.to_string()));
    entries
        .iter()
        .map(|(_, r)| {
            let devs: Vec<String> = r.devices.iter().map(|d| d.to_string()).collect();
            format!(
                "{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}",
                r.jid,
                optj(&r.pn_jid),
                optj(&r.lid),
                err_opt(&r.lid_error),
                nulls(&r.status),
                err_opt(&r.status_error),
                nulls(&r.picture_id),
                err_opt(&r.picture_error),
                r.is_business,
                err_opt(&r.business_error),
                match &r.verified_name {
                    Some(n) => vnkey(n),
                    None => "null".into(),
                },
                devs.join(","),
                err_opt(&r.devices_error),
                nulls_c(&r.username),
                err_opt(&r.username_error)
            )
        })
        .collect::<Vec<_>>()
        .join(";")
}

fn udl_key(l: &UserDeviceList) -> String {
    let devs: Vec<String> = l
        .devices
        .iter()
        .map(|d| {
            format!(
                "{}:{}:{}",
                d.device,
                match d.key_index {
                    Some(k) => k.to_string(),
                    None => "null".into(),
                },
                d.is_hosted
            )
        })
        .collect();
    format!(
        "{}|{}|{}|{}",
        l.user,
        devs.join(","),
        nulls(&l.phash),
        match &l.key_index_bytes {
            Some(b) => hex(b),
            None => "null".into(),
        }
    )
}

fn mapping_key(m: &UsyncLidMapping) -> String {
    format!("{}:{}", m.phone_number, m.lid)
}

fn devlist_key(r: &DeviceListResponse) -> String {
    let lists: Vec<String> = r.device_lists.iter().map(udl_key).collect();
    let maps: Vec<String> = r.lid_mappings.iter().map(mapping_key).collect();
    format!("lists:{}|mappings:{}", lists.join(";"), maps.join(";"))
}

fn lists_key(lists: &[UserDeviceList]) -> String {
    let parts: Vec<String> = lists.iter().map(udl_key).collect();
    format!("lists:{}", parts.join(";"))
}

fn val_code(e: &UsyncValidationError) -> &'static str {
    match e {
        UsyncValidationError::EmptyProtocols => "EmptyProtocols",
        UsyncValidationError::EmptyUsers => "EmptyUsers",
        UsyncValidationError::DuplicateProtocol(_) => "DuplicateProtocol",
        UsyncValidationError::EmptyFeatureSet => "EmptyFeatureSet",
        UsyncValidationError::MissingUserIdentity { .. } => "MissingUserIdentity",
        UsyncValidationError::InvalidUserJid { .. } => "InvalidUserJid",
        UsyncValidationError::InvalidPnJid { .. } => "InvalidPnJid",
        UsyncValidationError::EmptyPhone { .. } => "EmptyPhone",
        UsyncValidationError::InvalidPhone { .. } => "InvalidPhone",
        UsyncValidationError::EmptyUsername { .. } => "EmptyUsername",
        UsyncValidationError::UsernamePinWithoutUsername { .. } => "UsernamePinWithoutUsername",
        UsyncValidationError::InvalidKnownLid { .. } => "InvalidKnownLid",
        UsyncValidationError::EmptyDeviceHash { .. } => "EmptyDeviceHash",
        UsyncValidationError::ConflictingContactInputs { .. } => "ConflictingContactInputs",
        UsyncValidationError::ContactInputWithoutProtocol { .. } => {
            "ContactInputWithoutProtocol"
        }
        UsyncValidationError::DeviceSyncWithoutProtocol { .. } => "DeviceSyncWithoutProtocol",
        UsyncValidationError::TcTokenWithoutProtocol { .. } => "TcTokenWithoutProtocol",
        UsyncValidationError::PersonaIdWithoutProtocol { .. } => "PersonaIdWithoutProtocol",
        UsyncValidationError::KnownLidWithoutProtocol { .. } => "KnownLidWithoutProtocol",
        UsyncValidationError::EmptySid => "EmptySid",
        _ => "Other",
    }
}

fn val_json(e: &UsyncValidationError) -> Value {
    json!({"ok": false, "error": {"code": val_code(e), "message": e.to_string(), "debug": format!("{:?}", e)}})
}

fn parse_code(e: &UsyncParseError) -> &'static str {
    match e {
        UsyncParseError::Binary(_) => "Binary",
        UsyncParseError::MissingResponse(_) => "MissingResponse",
        UsyncParseError::MissingDeviceId => "MissingDeviceId",
        UsyncParseError::MissingTimestamp => "MissingTimestamp",
        UsyncParseError::NonBinaryKeyIndex => "NonBinaryKeyIndex",
        UsyncParseError::MissingSettingTime => "MissingSettingTime",
        UsyncParseError::MissingChild { .. } => "MissingChild",
        UsyncParseError::MissingText(_) => "MissingText",
        UsyncParseError::MissingAttribute { .. } => "MissingAttribute",
        UsyncParseError::NonLid { .. } => "NonLid",
        UsyncParseError::OutOfRange { .. } => "OutOfRange",
        _ => "Other",
    }
}

fn parse_json(e: &UsyncParseError) -> Value {
    if let UsyncParseError::Binary(_) = e {
        let msg = e.to_string();
        let prefix = if let Some(rest) = msg.strip_prefix("Missing required attribute:") {
            format!("Missing required attribute:{}", rest)
        } else if msg.starts_with("Multiple attribute parsing errors:") {
            "Multiple attribute parsing errors:".into()
        } else {
            panic!("unexpected Binary message: {msg}");
        };
        return json!({"ok": false, "error": {"code": "Binary", "diagnostic": true, "prefix": prefix}});
    }
    json!({"ok": false, "error": {"code": parse_code(e), "message": e.to_string(), "debug": format!("{:?}", e)}})
}

fn proj_code(e: &UsyncProjectionError) -> &'static str {
    match e {
        UsyncProjectionError::Subprotocol { .. } => "Subprotocol",
        UsyncProjectionError::UnvalidatedCompanions(_) => "UnvalidatedCompanions",
        UsyncProjectionError::MissingContact => "MissingContact",
        UsyncProjectionError::UnknownContactType(_) => "UnknownContactType",
        UsyncProjectionError::MissingUser(_) => "MissingUser",
        UsyncProjectionError::NoDevices(_) => "NoDevices",
        _ => "Other",
    }
}

fn resp_json(e: &wacore::usync::UsyncResponseError) -> Value {
    use wacore::usync::UsyncResponseError;
    match e {
        UsyncResponseError::Parse(p) => parse_json(p),
        UsyncResponseError::Projection(p) => json!({"ok": false, "error": {"code": proj_code(p), "message": p.to_string(), "debug": format!("{:?}", p)}}),
        _ => panic!("unknown response error"),
    }
}

fn username_err_json(e: &UsernameLookupError) -> Value {
    let code = match e {
        UsernameLookupError::InvalidLength { .. } => "InvalidLength",
        UsernameLookupError::Query(_) => "Query",
        _ => "Other",
    };
    json!({"ok": false, "error": {"code": code, "message": e.to_string(), "debug": format!("{:?}", e)}})
}

fn ok_key(k: String) -> Value {
    json!({"ok": true, "key": k})
}

fn iq(children: Vec<Node>) -> Node {
    nd("iq", &[("type", "result")], C::Nodes(children))
}
fn usync_resp(states: Vec<Node>, users: Vec<Node>) -> Node {
    let mut kids: Vec<Node> = Vec::new();
    kids.push(nd("result", &[], C::Nodes(states)));
    kids.push(nd("list", &[], C::Nodes(users)));
    iq(vec![nd("usync", &[], C::Nodes(kids))])
}
fn usync_resp_noresult(users: Vec<Node>) -> Node {
    iq(vec![nd("usync", &[], C::Nodes(vec![nd("list", &[], C::Nodes(users))]))])
}
fn err_node(code: &str, text: &str) -> Node {
    nd("error", &[("code", code), ("text", text)], C::None)
}
fn user_node(jid_s: &str, kids: Vec<Node>) -> Node {
    nd("user", &[("jid", jid_s)], C::Nodes(kids))
}

fn proto_from_json(v: &Value) -> UsyncProtocol {
    match v["type"].as_str().unwrap() {
        "contact" => UsyncProtocol::Contact {
            addressing_mode: match v["addressing_mode"].as_str().unwrap_or("pn") {
                "lid" => UsyncAddressingMode::Lid,
                _ => UsyncAddressingMode::Pn,
            },
        },
        "devices" => UsyncProtocol::DevicesV2,
        "status" => UsyncProtocol::Status,
        "text_status" => UsyncProtocol::TextStatus,
        "disappearing_mode" => UsyncProtocol::DisappearingMode,
        "business" => UsyncProtocol::BusinessVerifiedName,
        "picture" => UsyncProtocol::Picture,
        "lid" => UsyncProtocol::Lid,
        "username" => UsyncProtocol::Username,
        "bot" => UsyncProtocol::BotProfileV1,
        "feature" => UsyncProtocol::Features(
            v["features"]
                .as_array()
                .unwrap()
                .iter()
                .map(|f| UsyncFeature::try_from(f.as_str().unwrap()).unwrap())
                .collect(),
        ),
        other => panic!("bad protocol type {other}"),
    }
}

fn user_from_json(v: &Value) -> UsyncUser {
    let get = |k: &str| v[k].as_str().map(|s| s.to_string());
    let id_s = get("id");
    let pn_s = get("pn_jid");
    let phone = get("phone");
    let username = get("username");
    let mut u = if let Some(s) = &id_s {
        UsyncUser::from_jid(jid(s))
    } else if let Some(s) = &phone {
        UsyncUser::from_phone(s)
    } else if let Some(s) = &username {
        UsyncUser::from_username(s)
    } else if let Some(s) = &pn_s {
        UsyncUser::from_pn_jid(jid(s))
    } else {
        UsyncUser::from_jid(Jid::pn(""))
    };
    if let Some(s) = &id_s {
        u = u.with_id(jid(s));
    }
    if let Some(s) = &pn_s {
        u = u.with_pn_jid(jid(s));
    }
    if let Some(s) = &phone {
        u = u.with_phone(s);
    }
    if let Some(s) = get("known_lid").as_deref() {
        u = u.with_known_lid(jid(s));
    }
    if !v["device_sync"].is_null() {
        let d = &v["device_sync"];
        let mut hint = UsyncDeviceSyncHint::new();
        if let Some(h) = d["device_hash"].as_str() {
            hint = hint.with_device_hash(h);
        }
        if let Some(t) = d["timestamp"].as_i64() {
            hint = hint.with_timestamp(t);
        }
        if let Some(t) = d["expected_timestamp"].as_i64() {
            hint = hint.with_expected_timestamp(t);
        }
        u = u.with_device_sync(hint);
    }
    if let Some(s) = get("persona_id").as_deref() {
        u = u.with_persona_id(s);
    }
    if let Some(s) = &username {
        u = u.with_username(s);
    }
    if let Some(s) = get("username_pin").as_deref() {
        u = u.with_username_pin(s);
    }
    if let Some(s) = get("contact_type").as_deref() {
        u = u.with_contact_type(s);
    }
    if let Some(h) = v["tc_token_hex"].as_str() {
        let bytes: Vec<u8> = (0..h.len() / 2)
            .map(|i| u8::from_str_radix(&h[2 * i..2 * i + 2], 16).unwrap())
            .collect();
        u = u.with_tc_token(bytes);
    }
    u
}

fn query_from_json(v: &Value) -> UsyncQuery {
    let mode = UsyncMode::try_from(v["mode"].as_str().unwrap()).unwrap();
    let ctx = UsyncContext::try_from(v["context"].as_str().unwrap()).unwrap();
    let protos: Vec<UsyncProtocol> = v["protocols"]
        .as_array()
        .unwrap()
        .iter()
        .map(proto_from_json)
        .collect();
    let users: Vec<UsyncUser> = v["users"]
        .as_array()
        .unwrap()
        .iter()
        .map(user_from_json)
        .collect();
    UsyncQuery::new(mode, ctx, protos, users).unwrap()
}

pub fn gen(dir: &std::path::Path, checks: &mut Checks) {
    let mut cases: Vec<Value> = Vec::new();
    const PN: &str = "13135550100@s.whatsapp.net";
    const PN_USER: &str = "13135550100";
    const LIDJ: &str = "100000001@lid";

    // wire tables
    {
        let mut rows: Vec<Value> = Vec::new();
        for s in ["query", "full", "delta", "bogus", ""] {
            match UsyncMode::try_from(s) {
                Ok(v) => rows.push(json!({"input": s, "wire": v.as_str(), "debug": format!("{:?}", v)})),
                Err(_) => rows.push(json!({"input": s, "wire": null, "debug": null})),
            }
        }
        rows.push(json!({"input": "__default__", "wire": UsyncMode::default().as_str(), "debug": format!("{:?}", UsyncMode::default())}));
        cases.push(json!({"id": "usync.mode_wire_table", "op": "mode_wire", "table": rows}));
        checks.reg("usync.mode_wire", "usync.json", Some("usync.mode_wire_table"), "usync mode wire mapping matches oracle");
    }
    {
        let mut rows: Vec<Value> = Vec::new();
        for s in ["interactive", "background", "message", "voip", "bogus", ""] {
            match UsyncContext::try_from(s) {
                Ok(v) => rows.push(json!({"input": s, "wire": v.as_str(), "debug": format!("{:?}", v)})),
                Err(_) => rows.push(json!({"input": s, "wire": null, "debug": null})),
            }
        }
        rows.push(json!({"input": "__default__", "wire": UsyncContext::default().as_str(), "debug": format!("{:?}", UsyncContext::default())}));
        cases.push(json!({"id": "usync.context_wire_table", "op": "context_wire", "table": rows}));
        checks.reg("usync.context_wire", "usync.json", Some("usync.context_wire_table"), "usync context wire mapping matches oracle");
    }
    {
        let mut rows: Vec<Value> = Vec::new();
        for s in ["pn", "lid", "bogus", ""] {
            match UsyncAddressingMode::try_from(s) {
                Ok(v) => rows.push(json!({"input": s, "wire": v.as_str(), "debug": format!("{:?}", v)})),
                Err(_) => rows.push(json!({"input": s, "wire": null, "debug": null})),
            }
        }
        rows.push(json!({"input": "__default__", "wire": UsyncAddressingMode::default().as_str(), "debug": format!("{:?}", UsyncAddressingMode::default())}));
        cases.push(json!({"id": "usync.addressing_wire_table", "op": "addressing_wire", "table": rows}));
        checks.reg("usync.addressing_wire", "usync.json", Some("usync.addressing_wire_table"), "usync addressing mode wire mapping matches oracle");
    }
    {
        let mut rows: Vec<Value> = Vec::new();
        for s in ["feature", "devices", "contact", "picture", "status", "business", "disappearing_mode", "lid", "bot", "username", "text_status", "bogus", ""] {
            match UsyncProtocolKind::try_from(s) {
                Ok(v) => rows.push(json!({"input": s, "wire": v.as_str(), "debug": format!("{:?}", v)})),
                Err(_) => rows.push(json!({"input": s, "wire": null, "debug": null})),
            }
        }
        cases.push(json!({"id": "usync.kind_wire_table", "op": "kind_wire", "table": rows}));
        checks.reg("usync.kind_wire", "usync.json", Some("usync.kind_wire_table"), "usync protocol kind wire mapping matches oracle");
    }
    {
        let mut rows: Vec<Value> = Vec::new();
        for s in ["document", "encrypt", "encrypt_blist", "encrypt_contact", "encrypt_group_gen2", "encrypt_image", "encrypt_location", "encrypt_url", "encrypt_v2", "voip", "multi_agent", "bogus", ""] {
            match UsyncFeature::try_from(s) {
                Ok(v) => rows.push(json!({"input": s, "wire": v.as_str(), "debug": format!("{:?}", v)})),
                Err(_) => rows.push(json!({"input": s, "wire": null, "debug": null})),
            }
        }
        cases.push(json!({"id": "usync.feature_wire_table", "op": "feature_wire", "table": rows}));
        checks.reg("usync.feature_wire", "usync.json", Some("usync.feature_wire_table"), "usync feature wire mapping matches oracle");
    }
    {
        let mut rows: Vec<Value> = Vec::new();
        for s in ["unknown", "yes", "no", "future", ""] {
            let v = UsyncBotProfessionalType::from(s);
            rows.push(json!({"input": s, "wire": v.as_str(), "debug": format!("{:?}", v)}));
        }
        cases.push(json!({"id": "usync.bot_type_wire_table", "op": "bot_type_wire", "table": rows}));
        checks.reg("usync.bot_type_wire", "usync.json", Some("usync.bot_type_wire_table"), "usync bot professional type wire mapping matches oracle");
    }

    // query validation
    let pn_user = json!({"id": PN, "pn_jid": null, "phone": null, "known_lid": null, "device_sync": null, "persona_id": null, "username": null, "username_pin": null, "contact_type": null, "tc_token_hex": null});
    let mut val_cases: Vec<(String, Value)> = Vec::new();
    let mk = |name: &str, mode: &str, ctx: &str, protos: Value, users: Value| {
        json!({"mode": mode, "context": ctx, "protocols": protos, "users": users})
    };
    val_cases.push(("empty_protocols".into(), mk("x", "query", "interactive", json!([]), json!([pn_user.clone()]))));
    val_cases.push(("empty_users".into(), mk("x", "query", "interactive", json!([{"type": "status"}]), json!([]))));
    val_cases.push(("empty_both".into(), mk("x", "query", "interactive", json!([]), json!([]))));
    val_cases.push(("duplicate_status".into(), mk("x", "query", "interactive", json!([{"type": "status"}, {"type": "status"}]), json!([pn_user.clone()]))));
    val_cases.push(("duplicate_contact_modes".into(), mk("x", "query", "interactive", json!([{"type": "contact", "addressing_mode": "pn"}, {"type": "contact", "addressing_mode": "lid"}]), json!([pn_user.clone()]))));
    val_cases.push(("empty_features".into(), mk("x", "query", "interactive", json!([{"type": "feature", "features": []}]), json!([pn_user.clone()]))));
    val_cases.push(("valid_minimal".into(), mk("x", "query", "interactive", json!([{"type": "status"}]), json!([pn_user.clone()]))));
    {
        let mut u = pn_user.clone();
        u["id"] = json!("@s.whatsapp.net");
        val_cases.push(("invalid_user_empty".into(), mk("x", "query", "interactive", json!([{"type": "status"}]), json!([u]))));
    }
    {
        let mut u = pn_user.clone();
        u["id"] = json!("12025550100@g.us");
        val_cases.push(("invalid_user_group".into(), mk("x", "query", "interactive", json!([{"type": "status"}]), json!([u]))));
    }
    {
        let mut u = pn_user.clone();
        u["id"] = json!("13135550100.2@bot");
        val_cases.push(("invalid_user_agent".into(), mk("x", "query", "interactive", json!([{"type": "status"}]), json!([u]))));
    }
    {
        let mut u = pn_user.clone();
        u["id"] = json!("13135550100.9@s.whatsapp.net");
        val_cases.push(("valid_user_agent_pn".into(), mk("x", "query", "interactive", json!([{"type": "status"}]), json!([u]))));
    }
    {
        let mut u = pn_user.clone();
        u["id"] = json!(null);
        u["pn_jid"] = json!(LIDJ);
        val_cases.push(("invalid_pn_jid_lid".into(), mk("x", "query", "interactive", json!([{"type": "status"}]), json!([u]))));
    }
    {
        let mut u = pn_user.clone();
        u["id"] = json!(null);
        u["pn_jid"] = json!("13135550100@hosted");
        val_cases.push(("valid_pn_jid_hosted".into(), mk("x", "query", "interactive", json!([{"type": "status"}]), json!([u]))));
    }
    for (name, phone) in [("empty_phone", ""), ("phone_plus_only", "+"), ("phone_alpha", "abc"), ("phone_space", "+12 34"), ("phone_zero_first", "+0123"), ("phone_too_long", "+1234567890123456")] {
        let mut u = pn_user.clone();
        u["id"] = json!(null);
        u["phone"] = json!(phone);
        val_cases.push((name.into(), mk("x", "query", "interactive", json!([{"type": "contact", "addressing_mode": "pn"}]), json!([u]))));
    }
    {
        let mut u = pn_user.clone();
        u["id"] = json!(null);
        u["phone"] = json!("1234567890");
        val_cases.push(("phone_digits_ok".into(), mk("x", "query", "interactive", json!([{"type": "contact", "addressing_mode": "pn"}]), json!([u]))));
    }
    {
        let mut u = pn_user.clone();
        u["id"] = json!(null);
        u["username"] = json!("");
        val_cases.push(("empty_username".into(), mk("x", "query", "interactive", json!([{"type": "contact", "addressing_mode": "lid"}]), json!([u]))));
    }
    {
        let mut u = pn_user.clone();
        u["username_pin"] = json!("1234");
        val_cases.push(("pin_without_username".into(), mk("x", "query", "interactive", json!([{"type": "contact", "addressing_mode": "lid"}]), json!([u]))));
    }
    {
        let mut u = pn_user.clone();
        u["known_lid"] = json!(PN);
        val_cases.push(("invalid_known_lid_pn".into(), mk("x", "query", "interactive", json!([{"type": "lid"}]), json!([u]))));
    }
    {
        let mut u = pn_user.clone();
        u["known_lid"] = json!("@lid");
        val_cases.push(("invalid_known_lid_empty".into(), mk("x", "query", "interactive", json!([{"type": "lid"}]), json!([u]))));
    }
    {
        let mut u = pn_user.clone();
        u["device_sync"] = json!({"device_hash": "", "timestamp": null, "expected_timestamp": null});
        val_cases.push(("empty_device_hash".into(), mk("x", "query", "interactive", json!([{"type": "devices"}]), json!([u]))));
    }
    {
        let mut u = pn_user.clone();
        u["phone"] = json!("+13135550100");
        u["contact_type"] = json!("in");
        val_cases.push(("conflicting_contact".into(), mk("x", "query", "interactive", json!([{"type": "contact", "addressing_mode": "pn"}]), json!([u]))));
    }
    {
        let mut u = pn_user.clone();
        u["id"] = json!(null);
        u["phone"] = json!("+13135550100");
        val_cases.push(("contact_without_protocol".into(), mk("x", "query", "interactive", json!([{"type": "status"}]), json!([u]))));
    }
    {
        let mut u = pn_user.clone();
        u["device_sync"] = json!({"device_hash": null, "timestamp": 1, "expected_timestamp": null});
        val_cases.push(("device_sync_without".into(), mk("x", "query", "interactive", json!([{"type": "status"}]), json!([u]))));
    }
    {
        let mut u = pn_user.clone();
        u["tc_token_hex"] = json!("01");
        val_cases.push(("tctoken_without".into(), mk("x", "query", "interactive", json!([{"type": "devices"}]), json!([u]))));
    }
    {
        let mut u = pn_user.clone();
        u["persona_id"] = json!("persona-1");
        val_cases.push(("persona_without".into(), mk("x", "query", "interactive", json!([{"type": "status"}]), json!([u]))));
    }
    {
        let mut u = pn_user.clone();
        u["known_lid"] = json!(LIDJ);
        val_cases.push(("known_lid_without".into(), mk("x", "query", "interactive", json!([{"type": "status"}]), json!([u]))));
    }
    {
        let mut u = pn_user.clone();
        u["id"] = json!(null);
        u["username"] = json!("test_user");
        u["known_lid"] = json!(LIDJ);
        val_cases.push(("known_lid_used_by_username".into(), mk("x", "query", "interactive", json!([{"type": "contact", "addressing_mode": "lid"}]), json!([u]))));
    }
    {
        let mut bad = pn_user.clone();
        bad["phone"] = json!("abc");
        val_cases.push(("second_user_index".into(), mk("x", "query", "interactive", json!([{"type": "contact", "addressing_mode": "pn"}]), json!([{"id": null, "pn_jid": null, "phone": "+13135550100", "known_lid": null, "device_sync": null, "persona_id": null, "username": null, "username_pin": null, "contact_type": null, "tc_token_hex": null}, bad]))));
    }
    for (name, input) in val_cases {
        let mode = UsyncMode::try_from(input["mode"].as_str().unwrap()).unwrap();
        let ctx = UsyncContext::try_from(input["context"].as_str().unwrap()).unwrap();
        let protos: Vec<UsyncProtocol> = input["protocols"].as_array().unwrap().iter().map(proto_from_json).collect();
        let users: Vec<UsyncUser> = input["users"].as_array().unwrap().iter().map(user_from_json).collect();
        let expect = match UsyncQuery::new(mode, ctx, protos, users) {
            Ok(_) => ok_key("ok".into()),
            Err(e) => val_json(&e),
        };
        let id = format!("usync.query_validation_{name}");
        cases.push(json!({"id": id, "op": "query_validation", "input": input, "expect": expect}));
        checks.reg("usync.query_validation", "usync.json", Some(&format!("usync.query_validation_{name}")), "usync query validation matches oracle");
    }

    // query build
    let build_cases: Vec<(String, Value, String)> = vec![
        ("canonical".into(), json!({"mode": "delta", "context": "voip", "protocols": [{"type": "contact", "addressing_mode": "lid"}, {"type": "devices"}, {"type": "status"}, {"type": "lid"}, {"type": "feature", "features": ["voip"]}], "users": [{"id": "100000001:7@lid", "pn_jid": "13135550100:8@s.whatsapp.net", "phone": null, "known_lid": "100000001:9@lid", "device_sync": {"device_hash": "2:hash", "timestamp": 100, "expected_timestamp": 101}, "persona_id": null, "username": null, "username_pin": null, "contact_type": null, "tc_token_hex": "010203"}]}), "sid-1".into()),
        ("phone_contact".into(), json!({"mode": "query", "context": "interactive", "protocols": [{"type": "contact", "addressing_mode": "pn"}], "users": [{"id": null, "pn_jid": null, "phone": "1234567890", "known_lid": null, "device_sync": null, "persona_id": null, "username": null, "username_pin": null, "contact_type": null, "tc_token_hex": null}]}), "sid".into()),
        ("username_contact_bot".into(), json!({"mode": "query", "context": "interactive", "protocols": [{"type": "contact", "addressing_mode": "lid"}, {"type": "bot"}], "users": [{"id": null, "pn_jid": null, "phone": null, "known_lid": LIDJ, "device_sync": null, "persona_id": "persona-1", "username": "test_user", "username_pin": "test_pin", "contact_type": null, "tc_token_hex": null}]}), "sid-1".into()),
        ("contact_type".into(), json!({"mode": "query", "context": "interactive", "protocols": [{"type": "contact", "addressing_mode": "pn"}], "users": [{"id": PN, "pn_jid": null, "phone": null, "known_lid": null, "device_sync": null, "persona_id": null, "username": null, "username_pin": null, "contact_type": "in", "tc_token_hex": null}]}), "sid".into()),
        ("hint_partial".into(), json!({"mode": "query", "context": "message", "protocols": [{"type": "devices"}], "users": [{"id": PN, "pn_jid": null, "phone": null, "known_lid": null, "device_sync": {"device_hash": null, "timestamp": -5, "expected_timestamp": null}, "persona_id": null, "username": null, "username_pin": null, "contact_type": null, "tc_token_hex": null}]}), "sid".into()),
        ("bare_protocols".into(), json!({"mode": "full", "context": "background", "protocols": [{"type": "business"}, {"type": "picture"}, {"type": "username"}, {"type": "text_status"}, {"type": "disappearing_mode"}], "users": [pn_user.clone()]}), "sid".into()),
    ];
    for (name, input, sid) in build_cases {
        let q = query_from_json(&input);
        let spec = UsyncQuerySpec::new(q, sid.clone()).unwrap();
        let built = spec.build_iq();
        let id = format!("usync.query_build_{name}");
        cases.push(json!({"id": id, "op": "query_build", "input": input, "sid": sid, "query": query_json(&built)}));
        checks.reg("usync.query_build", "usync.json", Some(&format!("usync.query_build_{name}")), "usync query InfoQuery matches oracle");
    }

    // query spec sid
    {
        let q = query_from_json(&json!({"mode": "query", "context": "interactive", "protocols": [{"type": "status"}], "users": [pn_user.clone()]}));
        let expect = match UsyncQuerySpec::new(q, "") {
            Ok(_) => ok_key("ok".into()),
            Err(e) => val_json(&e),
        };
        cases.push(json!({"id": "usync.query_spec_empty_sid", "op": "query_spec_sid", "expect": expect}));
        checks.reg("usync.query_spec", "usync.json", Some("usync.query_spec_empty_sid"), "usync query spec sid validation matches oracle");
    }

    // neutral response parse
    let dummy_q = || {
        UsyncQuery::new(
            UsyncMode::Query,
            UsyncContext::Interactive,
            vec![UsyncProtocol::Status],
            vec![UsyncUser::from_jid(Jid::pn(PN_USER))],
        )
        .unwrap()
    };
    let parse_neutral = |node: &Node| {
        let spec = UsyncQuerySpec::new(dummy_q(), "sid").unwrap();
        match spec.parse_response(&node.as_node_ref()) {
            Ok(r) => ok_key(response_key(&r)),
            Err(e) => parse_json(&e),
        }
    };
    let resp_cases: Vec<(String, Node)> = vec![
        ("missing_usync".into(), iq(vec![])),
        ("missing_list".into(), iq(vec![nd("usync", &[], C::Nodes(vec![]))])),
        ("empty_list".into(), usync_resp_noresult(vec![])),
        ("list_bytes".into(), iq(vec![nd("usync", &[], C::Nodes(vec![nd("list", &[], C::Bytes(vec![1]))]))])),
        ("states_refresh_error".into(), usync_resp(
            vec![
                nd("status", &[("refresh", "300")], C::None),
                nd("devices", &[], C::Nodes(vec![err_node("429", "rate limited")])),
            ],
            vec![user_node(PN, vec![nd("contact", &[("type", "in")], C::Str("+13135550100".into()))])],
        )),
        ("state_unknown_skipped".into(), usync_resp(
            vec![nd("bogus", &[("refresh", "abc")], C::None)],
            vec![],
        )),
        ("state_bad_refresh".into(), usync_resp(
            vec![nd("status", &[("refresh", "abc")], C::None)],
            vec![],
        )),
        ("state_refresh_overflow".into(), usync_resp(
            vec![nd("status", &[("refresh", "4294967296")], C::None)],
            vec![],
        )),
        ("result_error_beats_missing_list".into(), iq(vec![nd("usync", &[], C::Nodes(vec![nd("result", &[], C::Nodes(vec![nd("status", &[("refresh", "4294967296")], C::None)]))]))])),
        ("sub_error_bad_code".into(), usync_resp(
            vec![nd("status", &[], C::Nodes(vec![err_node("abc", "x")]))],
            vec![],
        )),
        ("sub_error_code_overflow".into(), usync_resp(
            vec![nd("status", &[], C::Nodes(vec![err_node("65536", "x")]))],
            vec![],
        )),
        ("sub_error_backoff_overflow".into(), usync_resp(
            vec![nd("devices", &[], C::Nodes(vec![nd("error", &[("code", "500"), ("backoff", "4294967296")], C::None)]))],
            vec![],
        )),
        ("user_bad_jid".into(), usync_resp_noresult(vec![nd("user", &[("jid", "not a jid")], C::Nodes(vec![nd("contact", &[("type", "in")], C::None)]))])),
        ("user_bad_pn_jid".into(), usync_resp_noresult(vec![nd("user", &[("jid", PN), ("pn_jid", "not a jid")], C::Nodes(vec![nd("status", &[], C::None)]))])),
        ("business_bad_pn_ok".into(), usync_resp_noresult(vec![user_node(PN, vec![nd("business", &[("pn_jid", "not a jid")], C::Nodes(vec![nd("verified_name", &[("name", "Acme")], C::None)]))])])),
        ("idless_dropped".into(), usync_resp_noresult(vec![nd("user", &[], C::Nodes(vec![nd("lid", &[("val", LIDJ)], C::None)]))])),
        ("idless_contact_kept".into(), usync_resp_noresult(vec![nd("user", &[], C::Nodes(vec![nd("contact", &[("type", "out")], C::Str("+13135550100".into()))]))])),
        ("unknown_child_skipped".into(), usync_resp_noresult(vec![user_node(PN, vec![nd("bogus", &[], C::Nodes(vec![err_node("500", "x")])), nd("status", &[], C::Str("hey".into()))])])),
        ("contact_missing_type".into(), usync_resp_noresult(vec![user_node(PN, vec![nd("contact", &[], C::None)])])),
        ("contact_error_wins".into(), usync_resp_noresult(vec![user_node(PN, vec![nd("contact", &[("type", "in")], C::Nodes(vec![err_node("403", "blocked")]))])])),
        ("status_ts_ignored".into(), usync_resp_noresult(vec![user_node(LIDJ, vec![nd("status", &[("ts", "999")], C::None)])])),
        ("status_401_empty".into(), usync_resp_noresult(vec![user_node(LIDJ, vec![nd("status", &[("code", "401")], C::None)])])),
        ("status_text_t".into(), usync_resp_noresult(vec![user_node(LIDJ, vec![nd("status", &[("t", "123")], C::Str("available".into()))])])),
        ("status_empty_string_401".into(), usync_resp_noresult(vec![user_node(LIDJ, vec![nd("status", &[("code", "401")], C::Str("".into()))])])),
        ("status_bad_t".into(), usync_resp_noresult(vec![user_node(LIDJ, vec![nd("status", &[("t", "abc")], C::None)])])),
        ("picture_value".into(), usync_resp_noresult(vec![user_node(PN, vec![nd("picture", &[("id", "42")], C::None)])])),
        ("picture_missing_id".into(), usync_resp_noresult(vec![user_node(PN, vec![nd("picture", &[], C::None)])])),
        ("picture_bad_id".into(), usync_resp_noresult(vec![user_node(PN, vec![nd("picture", &[("id", "abc")], C::None)])])),
        ("lid_device_stripped".into(), usync_resp_noresult(vec![user_node(PN, vec![nd("lid", &[("val", "100000001:7@lid")], C::None)])])),
        ("lid_absent".into(), usync_resp_noresult(vec![user_node(PN, vec![nd("lid", &[], C::None)])])),
        ("lid_nonlid".into(), usync_resp_noresult(vec![user_node(PN, vec![nd("lid", &[("val", PN)], C::None)])])),
        ("lid_bad_jid".into(), usync_resp_noresult(vec![user_node(PN, vec![nd("lid", &[("val", "not a jid")], C::None)])])),
        ("username_bytes".into(), usync_resp_noresult(vec![user_node(PN, vec![nd("username", &[], C::Bytes(b"test_user".to_vec()))])])),
        ("devices_full".into(), usync_resp_noresult(vec![user_node(PN, vec![nd("devices", &[], C::Nodes(vec![
            nd("device-list", &[("hash", "2:abc")], C::Nodes(vec![
                nd("device", &[("id", "0")], C::None),
                nd("device", &[("id", "7"), ("key-index", "9"), ("is_hosted", "true")], C::None),
            ])),
            nd("key-index-list", &[("ts", "1000"), ("expected_ts", "1001")], C::Bytes(vec![1, 2, 3])),
        ]))])])),
        ("devices_bare_value".into(), usync_resp_noresult(vec![user_node(PN, vec![nd("devices", &[], C::None)])])),
        ("device_missing_id".into(), usync_resp_noresult(vec![user_node(PN, vec![nd("devices", &[], C::Nodes(vec![nd("device-list", &[], C::Nodes(vec![nd("device", &[], C::None)]))]))])])),
        ("device_bad_id".into(), usync_resp_noresult(vec![user_node(PN, vec![nd("devices", &[], C::Nodes(vec![nd("device-list", &[], C::Nodes(vec![nd("device", &[("id", "abc")], C::None)]))]))])])),
        ("device_id_overflow".into(), usync_resp_noresult(vec![user_node(PN, vec![nd("devices", &[], C::Nodes(vec![nd("device-list", &[], C::Nodes(vec![nd("device", &[("id", "65536")], C::None)]))]))])])),
        ("device_ki_overflow".into(), usync_resp_noresult(vec![user_node(PN, vec![nd("devices", &[], C::Nodes(vec![nd("device-list", &[], C::Nodes(vec![nd("device", &[("id", "1"), ("key-index", "4294967296")], C::None)]))]))])])),
        ("device_ki_bad_digit".into(), usync_resp_noresult(vec![user_node(PN, vec![nd("devices", &[], C::Nodes(vec![nd("device-list", &[], C::Nodes(vec![nd("device", &[("id", "1"), ("key-index", "abc")], C::None)]))]))])])),
        ("device_bad_bool".into(), usync_resp_noresult(vec![user_node(PN, vec![nd("devices", &[], C::Nodes(vec![nd("device-list", &[], C::Nodes(vec![nd("device", &[("id", "1"), ("is_hosted", "yes")], C::None)]))]))])])),
        ("ki_missing_ts".into(), usync_resp_noresult(vec![user_node(PN, vec![nd("devices", &[], C::Nodes(vec![nd("key-index-list", &[], C::Bytes(vec![1]))]))])])),
        ("ki_bad_ts".into(), usync_resp_noresult(vec![user_node(PN, vec![nd("devices", &[], C::Nodes(vec![nd("key-index-list", &[("ts", "abc")], C::Bytes(vec![1]))]))])])),
        ("ki_bad_expected".into(), usync_resp_noresult(vec![user_node(PN, vec![nd("devices", &[], C::Nodes(vec![nd("key-index-list", &[("ts", "5"), ("expected_ts", "abc")], C::Bytes(vec![1]))]))])])),
        ("ki_string_content".into(), usync_resp_noresult(vec![user_node(PN, vec![nd("devices", &[], C::Nodes(vec![nd("key-index-list", &[("ts", "5")], C::Str("x".into()))]))])])),
        ("ki_empty_bytes".into(), usync_resp_noresult(vec![user_node(PN, vec![nd("devices", &[], C::Nodes(vec![nd("key-index-list", &[("ts", "5")], C::Bytes(vec![]))]))])])),
        ("disappearing_full".into(), usync_resp_noresult(vec![user_node(LIDJ, vec![nd("disappearing_mode", &[("duration", "86400"), ("t", "123"), ("ephemerality_disabled", "true")], C::None)])])),
        ("disappearing_no_t".into(), usync_resp_noresult(vec![user_node(LIDJ, vec![nd("disappearing_mode", &[("duration", "10")], C::None)])])),
        ("disappearing_bad_t".into(), usync_resp_noresult(vec![user_node(LIDJ, vec![nd("disappearing_mode", &[("t", "abc")], C::None)])])),
        ("disappearing_bad_duration".into(), usync_resp_noresult(vec![user_node(LIDJ, vec![nd("disappearing_mode", &[("duration", "abc"), ("t", "1")], C::None)])])),
        ("disappearing_bad_bool".into(), usync_resp_noresult(vec![user_node(LIDJ, vec![nd("disappearing_mode", &[("t", "1"), ("ephemerality_disabled", "yes")], C::None)])])),
        ("text_status_full".into(), usync_resp_noresult(vec![user_node(LIDJ, vec![nd("text_status", &[("text", "hello"), ("ephemeral_duration_sec", "60"), ("last_update_time", "124")], C::Nodes(vec![nd("emoji", &[("content", "wave")], C::None)]))])])),
        ("text_status_bad_duration".into(), usync_resp_noresult(vec![user_node(LIDJ, vec![nd("text_status", &[("ephemeral_duration_sec", "abc")], C::None)])])),
        ("business_level_only".into(), usync_resp_noresult(vec![user_node(PN, vec![nd("business", &[], C::Nodes(vec![nd("verified_name", &[("verified_level", "high")], C::Bytes(vec![1, 2, 3]))]))])])),
        ("business_vn_error".into(), usync_resp_noresult(vec![user_node(PN, vec![nd("business", &[], C::Nodes(vec![nd("verified_name", &[("name", "Acme")], C::Nodes(vec![nd("error", &[("code", "404")], C::None)]))]))])])),
        ("business_vn_empty".into(), usync_resp_noresult(vec![user_node(PN, vec![nd("business", &[], C::Nodes(vec![nd("verified_name", &[], C::None)]))])])),
        ("business_pn_stripped".into(), usync_resp_noresult(vec![user_node(LIDJ, vec![nd("business", &[("pn_jid", "12025550111:7@s.whatsapp.net")], C::None)])])),
        ("feature_value".into(), usync_resp_noresult(vec![user_node(PN, vec![nd("feature", &[], C::Nodes(vec![nd("voip", &[("value", "1")], C::None), nd("bogus", &[], C::None)]))])])),
        ("feature_missing_value".into(), usync_resp_noresult(vec![user_node(PN, vec![nd("feature", &[], C::Nodes(vec![nd("voip", &[], C::None)]))])])),
        ("agent_preserved".into(), usync_resp_noresult(vec![user_node("13135550100.2@bot", vec![nd("status", &[], C::None)])])),
    ];
    // bot cases
    let bot_profile_full = nd("profile", &[("persona_id", "persona-1")], C::Nodes(vec![
        nd("name", &[], C::Str("Test Bot".into())),
        nd("attributes", &[], C::Str("helpful".into())),
        nd("description", &[], C::Str("Description".into())),
        nd("category", &[], C::Str("utility".into())),
        nd("default", &[], C::Str("true".into())),
        nd("prompts", &[], C::Nodes(vec![nd("prompt", &[], C::Nodes(vec![nd("emoji", &[], C::Str("wave".into())), nd("text", &[], C::Str("Hello".into()))]))])),
        nd("commands", &[], C::Nodes(vec![
            nd("description", &[], C::Str("Available commands".into())),
            nd("command", &[], C::Nodes(vec![nd("name", &[], C::Str("help".into())), nd("description", &[], C::Str("Show help".into()))])),
        ])),
        nd("is_meta_created", &[], C::Str("false".into())),
        nd("creator", &[], C::Nodes(vec![nd("name", &[], C::Str("Creator".into())), nd("profile_url", &[], C::Str("https://example.test/profile".into()))])),
        nd("posing_as_professional", &[("type", "yes")], C::None),
    ]));
    let bot_min = nd("profile", &[], C::Nodes(vec![
        nd("name", &[], C::Str("B".into())),
        nd("attributes", &[], C::Str("a".into())),
        nd("description", &[], C::Str("d".into())),
        nd("category", &[], C::Str("c".into())),
    ]));
    let bot_future = nd("profile", &[], C::Nodes(vec![
        nd("name", &[], C::Str("B".into())),
        nd("attributes", &[], C::Str("a".into())),
        nd("description", &[], C::Str("d".into())),
        nd("category", &[], C::Str("c".into())),
        nd("posing_as_professional", &[("type", "future")], C::None),
    ]));
    let bot_no_type = nd("profile", &[], C::Nodes(vec![
        nd("name", &[], C::Str("B".into())),
        nd("attributes", &[], C::Str("a".into())),
        nd("description", &[], C::Str("d".into())),
        nd("category", &[], C::Str("c".into())),
        nd("posing_as_professional", &[], C::None),
    ]));
    let mut resp_cases = resp_cases;
    resp_cases.push(("bot_full".into(), usync_resp_noresult(vec![user_node(PN, vec![nd("bot", &[], C::Nodes(vec![bot_profile_full]))])])));
    resp_cases.push(("bot_minimal".into(), usync_resp_noresult(vec![user_node(PN, vec![nd("bot", &[], C::Nodes(vec![bot_min]))])])));
    resp_cases.push(("bot_future_type".into(), usync_resp_noresult(vec![user_node(PN, vec![nd("bot", &[], C::Nodes(vec![bot_future]))])])));
    resp_cases.push(("bot_missing_type_attr".into(), usync_resp_noresult(vec![user_node(PN, vec![nd("bot", &[], C::Nodes(vec![bot_no_type]))])])));
    resp_cases.push(("bot_missing_profile".into(), usync_resp_noresult(vec![user_node(PN, vec![nd("bot", &[], C::None)])])));
    let bot_no_name = nd("profile", &[], C::Nodes(vec![
        nd("attributes", &[], C::Str("a".into())),
        nd("description", &[], C::Str("d".into())),
        nd("category", &[], C::Str("c".into())),
    ]));
    resp_cases.push(("bot_missing_name".into(), usync_resp_noresult(vec![user_node(PN, vec![nd("bot", &[], C::Nodes(vec![bot_no_name]))])])));
    let bot_name_nodes = nd("profile", &[], C::Nodes(vec![
        nd("name", &[], C::Nodes(vec![])),
        nd("attributes", &[], C::Str("a".into())),
        nd("description", &[], C::Str("d".into())),
        nd("category", &[], C::Str("c".into())),
    ]));
    resp_cases.push(("bot_name_no_text".into(), usync_resp_noresult(vec![user_node(PN, vec![nd("bot", &[], C::Nodes(vec![bot_name_nodes]))])])));
    for (name, node) in resp_cases {
        let expect = parse_neutral(&node);
        let id = format!("usync.response_parse_{name}");
        cases.push(json!({"id": id, "op": "response_parse", "node": node_json(&node), "expect": expect}));
        checks.reg("usync.response_parse", "usync.json", Some(&format!("usync.response_parse_{name}")), "usync neutral response parse matches oracle");
    }

    // is-on-whatsapp build
    let ison_builds: Vec<(String, Vec<IsOnWhatsAppUser>, bool, Value)> = vec![
        ("pn_plain".into(), vec![IsOnWhatsAppUser { jid: Jid::pn("1234567890"), known_lid: None }], false, json!({"users": [{"jid": "1234567890@s.whatsapp.net", "known_lid": null}], "query_type": "pn"})),
        ("pn_known_lid".into(), vec![IsOnWhatsAppUser { jid: Jid::pn("1234567890"), known_lid: Some("100000001".into()) }], false, json!({"users": [{"jid": "1234567890@s.whatsapp.net", "known_lid": "100000001"}], "query_type": "pn"})),
        ("lid_plain".into(), vec![IsOnWhatsAppUser { jid: Jid::lid("100000001"), known_lid: None }], true, json!({"users": [{"jid": "100000001@lid", "known_lid": null}], "query_type": "lid"})),
        ("hosted_pn".into(), vec![IsOnWhatsAppUser { jid: Jid::new("1234567890", Server::Hosted), known_lid: None }], false, json!({"users": [{"jid": "1234567890@hosted", "known_lid": null}], "query_type": "pn"})),
        ("empty_users".into(), vec![], false, json!({"users": [], "query_type": "pn"})),
    ];
    for (name, users, is_lid_type, input) in ison_builds {
        let qt = if is_lid_type {
            IsOnWhatsAppQueryType::Lid
        } else {
            IsOnWhatsAppQueryType::Pn
        };
        let spec = IsOnWhatsAppSpec::new(users, "test-sid", qt);
        let built = spec.build_iq();
        let id = format!("usync.ison_build_{name}");
        cases.push(json!({"id": id, "op": "ison_build", "input": input, "query": query_json(&built)}));
        checks.reg("usync.ison_build", "usync.json", Some(&format!("usync.ison_build_{name}")), "is-on-WhatsApp InfoQuery matches oracle");
    }

    // is-on-whatsapp parse
    let ison_spec = || IsOnWhatsAppSpec::new(vec![], "test-sid", IsOnWhatsAppQueryType::Pn);
    let ison_cases: Vec<(String, Node)> = vec![
        ("registered".into(), usync_resp_noresult(vec![user_node("1234567890@s.whatsapp.net", vec![
            nd("contact", &[("type", "in")], C::None),
            nd("lid", &[("val", LIDJ)], C::None),
            nd("business", &[], C::None),
        ])])),
        ("not_registered".into(), usync_resp_noresult(vec![user_node("1234567890@s.whatsapp.net", vec![nd("contact", &[("type", "out")], C::None)])])),
        ("lid_no_contact".into(), usync_resp_noresult(vec![{
            let u = nd("user", &[("jid", LIDJ), ("pn_jid", "1234567890@s.whatsapp.net")], C::Nodes(vec![]));
            u
        }])),
        ("per_user_errors".into(), usync_resp_noresult(vec![user_node("1234567890@s.whatsapp.net", vec![
            nd("contact", &[], C::Nodes(vec![err_node("403", "blocked")])),
            nd("lid", &[], C::Nodes(vec![err_node("404", "missing")])),
            nd("business", &[], C::Nodes(vec![err_node("500", "server")])),
        ])])),
        ("state_reject".into(), usync_resp(vec![nd("contact", &[], C::Nodes(vec![err_node("403", "blocked")]))], vec![user_node(PN, vec![])])),
        ("state_reject_order".into(), usync_resp(vec![
            nd("lid", &[], C::Nodes(vec![err_node("404", "missing")])),
            nd("contact", &[], C::Nodes(vec![err_node("403", "blocked")])),
        ], vec![user_node(PN, vec![])])),
        ("username_state_warn".into(), usync_resp(vec![nd("username", &[], C::Nodes(vec![err_node("429", "slow")]))], vec![user_node(PN, vec![nd("contact", &[("type", "in")], C::None)])])),
        ("username_contact".into(), usync_resp_noresult(vec![user_node(PN, vec![nd("contact", &[("type", "in"), ("username", "example.handle")], C::None)])])),
        ("username_preferred".into(), usync_resp_noresult(vec![user_node(PN, vec![
            nd("contact", &[("type", "in"), ("username", "stale.handle")], C::None),
            nd("username", &[], C::Str("fresh.handle".into())),
        ])])),
        ("username_empty_outranks".into(), usync_resp_noresult(vec![user_node(PN, vec![
            nd("contact", &[("type", "in"), ("username", "stale.handle")], C::None),
            nd("username", &[], C::None),
        ])])),
        ("username_error_keeps_contact".into(), usync_resp_noresult(vec![user_node(PN, vec![
            nd("contact", &[("type", "in"), ("username", "example.handle")], C::None),
            nd("username", &[], C::Nodes(vec![err_node("429", "slow")])),
        ])])),
        ("business_pn".into(), usync_resp_noresult(vec![user_node(LIDJ, vec![nd("business", &[("pn_jid", "12025550111:7@s.whatsapp.net")], C::None)])])),
        ("business_pn_primary_wins".into(), usync_resp_noresult(vec![{
            let u = nd("user", &[("jid", LIDJ), ("pn_jid", "12025550112@s.whatsapp.net")], C::Nodes(vec![nd("business", &[("pn_jid", "12025550111@s.whatsapp.net")], C::None)]));
            u
        }])),
        ("business_pn_primary_invalid".into(), usync_resp_noresult(vec![{
            let u = nd("user", &[("jid", LIDJ), ("pn_jid", "100000002@lid")], C::Nodes(vec![nd("business", &[("pn_jid", "12025550111@s.whatsapp.net")], C::None)]));
            u
        }])),
        ("business_pn_bad_digit".into(), usync_resp_noresult(vec![user_node(LIDJ, vec![nd("business", &[("pn_jid", "abc@s.whatsapp.net")], C::None)])])),
        ("business_pn_zero".into(), usync_resp_noresult(vec![user_node(LIDJ, vec![nd("business", &[("pn_jid", "0@s.whatsapp.net")], C::None)])])),
        ("business_pn_hosted".into(), usync_resp_noresult(vec![user_node("100000001:99@hosted.lid", vec![nd("business", &[("pn_jid", "12025550111:99@hosted")], C::None)])])),
        ("failed_business_no_pn".into(), usync_resp_noresult(vec![user_node(LIDJ, vec![nd("business", &[("pn_jid", "12025550111@s.whatsapp.net")], C::Nodes(vec![err_node("403", "no")]))])])),
        ("malformed_business_pn".into(), usync_resp_noresult(vec![user_node(PN, vec![
            nd("contact", &[("type", "in")], C::None),
            nd("business", &[("pn_jid", "not a jid")], C::None),
        ])])),
        ("idless_skipped".into(), usync_resp_noresult(vec![nd("user", &[], C::Nodes(vec![nd("contact", &[("type", "in")], C::None)]))])),
    ];
    for (name, node) in ison_cases {
        let expect = match ison_spec().parse_response(&node.as_node_ref()) {
            Ok(r) => ok_key(ison_key(&r)),
            Err(e) => resp_json(&e),
        };
        let id = format!("usync.ison_parse_{name}");
        cases.push(json!({"id": id, "op": "ison_parse", "node": node_json(&node), "expect": expect}));
        checks.reg("usync.ison_parse", "usync.json", Some(&format!("usync.ison_parse_{name}")), "is-on-WhatsApp parse matches oracle");
    }

    // username lookup new
    let uname_new: Vec<(String, String, Option<String>)> = vec![
        ("empty".into(), "".into(), None),
        ("too_short".into(), "ab".into(), None),
        ("too_long".into(), "a".repeat(36), None),
        ("emoji_short".into(), "👋👋".into(), None),
        ("min_ok".into(), "abc".into(), None),
        ("with_pin".into(), "example.handle".into(), Some("1234".into())),
        ("pin_empty".into(), "example.handle".into(), Some("".into())),
    ];
    for (name, uname, pin) in uname_new {
        let res = UsernameLookupSpec::new(&uname, pin.as_deref(), "sid-1");
        let (expect, query) = match &res {
            Ok(spec) => {
                let built = spec.build_iq();
                (ok_key("ok".into()), Some(query_json(&built)))
            }
            Err(e) => (username_err_json(e), None),
        };
        let id = format!("usync.username_new_{name}");
        cases.push(json!({"id": id, "op": "username_new", "input": {"username": uname, "pin": pin}, "expect": expect, "query": query}));
        checks.reg("usync.username_new", "usync.json", Some(&format!("usync.username_new_{name}")), "username lookup construction matches oracle");
    }

    // username lookup parse
    let uname_spec = || UsernameLookupSpec::new("example.handle", None, "sid-1").unwrap();
    let uname_key = |r: &UsernameLookup| -> String {
        match r {
            UsernameLookup::NotFound => "NotFound".into(),
            UsernameLookup::KeyRequired { username } => format!("KeyRequired:{}", nulls_c(username)),
            UsernameLookup::Found(u) => format!(
                "Found:{}|{}|{}|{}|{}",
                u.jid,
                optj(&u.pn_jid),
                nulls_c(&u.username),
                u.is_business,
                match &u.verified_name {
                    Some(n) => vnkey(n),
                    None => "null".into(),
                }
            ),
            _ => "unknown".into(),
        }
    };
    let uname_cases: Vec<(String, Node)> = vec![
        ("found".into(), usync_resp_noresult(vec![user_node(LIDJ, vec![
            nd("contact", &[("type", "in"), ("username", "example.handle")], C::None),
            nd("business", &[("pn_jid", "1234567890:7@s.whatsapp.net")], C::Nodes(vec![nd("verified_name", &[("name", "Acme")], C::None)])),
        ])])),
        ("found_pn_nofilter".into(), usync_resp_noresult(vec![user_node(LIDJ, vec![
            nd("contact", &[("type", "in")], C::None),
            nd("business", &[("pn_jid", "abc@s.whatsapp.net")], C::None),
        ])])),
        ("key_required".into(), usync_resp_noresult(vec![nd("user", &[], C::Nodes(vec![nd("contact", &[("type", "in"), ("username", "example.handle")], C::None)]))])),
        ("notfound_out".into(), usync_resp_noresult(vec![user_node(LIDJ, vec![nd("contact", &[("type", "out")], C::None)])])),
        ("notfound_empty".into(), usync_resp_noresult(vec![])),
        ("missing_contact".into(), usync_resp_noresult(vec![user_node(LIDJ, vec![nd("business", &[], C::None)])])),
        ("failed_contact".into(), usync_resp_noresult(vec![user_node(LIDJ, vec![nd("contact", &[], C::Nodes(vec![err_node("403", "forbidden")]))])])),
        ("unknown_type".into(), usync_resp_noresult(vec![user_node(LIDJ, vec![nd("contact", &[("type", "sideways")], C::None)])])),
        ("state_reject".into(), usync_resp(vec![nd("status", &[], C::Nodes(vec![err_node("403", "blocked")]))], vec![user_node(LIDJ, vec![nd("contact", &[("type", "in")], C::None)])])),
        ("second_ignored".into(), usync_resp_noresult(vec![
            user_node(LIDJ, vec![nd("contact", &[("type", "out")], C::None)]),
            user_node("100000002@lid", vec![nd("contact", &[("type", "in")], C::None)]),
        ])),
    ];
    for (name, node) in uname_cases {
        let expect = match uname_spec().parse_response(&node.as_node_ref()) {
            Ok(r) => ok_key(uname_key(&r)),
            Err(e) => resp_json(&e),
        };
        let id = format!("usync.username_parse_{name}");
        cases.push(json!({"id": id, "op": "username_parse", "node": node_json(&node), "expect": expect}));
        checks.reg("usync.username_parse", "usync.json", Some(&format!("usync.username_parse_{name}")), "username lookup parse matches oracle");
    }

    // userinfo build
    {
        let j = jid(PN);
        let bare = "13135550100@s.whatsapp.net";
        let builds: Vec<(String, UserInfoSpec, Value)> = vec![
            ("plain".into(), UserInfoSpec::new(vec![j.clone()], "sid"), json!({"jids": [PN], "tc_tokens": []})),
            ("token_match".into(), {
                let mut m = HashMap::new();
                m.insert(bare.to_string(), vec![0xDE, 0xAD]);
                UserInfoSpec::new(vec![j.clone()], "sid").with_tc_tokens(m)
            }, json!({"jids": [PN], "tc_tokens": [{"key": bare, "token_hex": "dead"}]})),
            ("token_mismatch".into(), {
                let mut m = HashMap::new();
                m.insert("13135550100:9@s.whatsapp.net".to_string(), vec![0xDE]);
                UserInfoSpec::new(vec![j.clone()], "sid").with_tc_tokens(m)
            }, json!({"jids": [PN], "tc_tokens": [{"key": "13135550100:9@s.whatsapp.net", "token_hex": "de"}]})),
            ("token_first_wins".into(), {
                // oracle map cannot hold duplicate keys; first-wins is candidate list semantics.
                // Extractor pins single-entry behavior; duplicate handling is a candidate test.
                let mut m = HashMap::new();
                m.insert(bare.to_string(), vec![1]);
                UserInfoSpec::new(vec![j.clone()], "sid").with_tc_tokens(m)
            }, json!({"jids": [PN], "tc_tokens": [{"key": bare, "token_hex": "01"}]})),
        ];
        for (name, spec, input) in builds {
            let built = spec.build_iq();
            let id = format!("usync.userinfo_build_{name}");
            cases.push(json!({"id": id, "op": "userinfo_build", "input": input, "query": query_json(&built)}));
            checks.reg("usync.userinfo_build", "usync.json", Some(&format!("usync.userinfo_build_{name}")), "user info InfoQuery matches oracle");
        }
    }

    // userinfo parse
    let ui_spec = || UserInfoSpec::new(vec![], "test-sid");
    let ui_cases: Vec<(String, Node)> = vec![
        ("full".into(), usync_resp_noresult(vec![user_node(PN, vec![
            nd("lid", &[("val", LIDJ)], C::None),
            nd("status", &[], C::Str("Hello World".into())),
            nd("picture", &[("id", "123456789")], C::None),
            nd("business", &[], C::None),
            nd("devices", &[], C::Nodes(vec![nd("device-list", &[], C::Nodes(vec![nd("device", &[("id", "0")], C::None), nd("device", &[("id", "1")], C::None)]))])),
            nd("username", &[], C::Str("example.handle".into())),
        ])])),
        ("sub_errors".into(), usync_resp_noresult(vec![user_node(PN, vec![
            nd("lid", &[], C::Nodes(vec![err_node("409", "lid-conflict")])),
            nd("status", &[], C::Nodes(vec![err_node("401", "privacy")])),
            nd("picture", &[], C::Nodes(vec![err_node("404", "missing")])),
            nd("devices", &[], C::Nodes(vec![err_node("500", "server")])),
            nd("business", &[], C::Nodes(vec![err_node("406", "business-error")])),
        ])])),
        ("state_reject".into(), usync_resp(vec![nd("status", &[], C::Nodes(vec![err_node("403", "blocked")]))], vec![user_node(PN, vec![])])),
        ("status_401_empty".into(), usync_resp_noresult(vec![user_node(PN, vec![nd("status", &[("code", "401")], C::None)])])),
        ("username_error_contact_fallback".into(), usync_resp_noresult(vec![user_node(PN, vec![
            nd("contact", &[("type", "in"), ("username", "example.handle")], C::None),
            nd("username", &[], C::Nodes(vec![err_node("429", "slow")])),
        ])])),
        ("duplicate_replace".into(), usync_resp_noresult(vec![
            user_node(PN, vec![nd("status", &[], C::Str("first".into()))]),
            user_node(PN, vec![nd("status", &[], C::Str("second".into()))]),
        ])),
        ("sorted_two".into(), usync_resp_noresult(vec![
            user_node(LIDJ, vec![nd("status", &[], C::Str("lid status".into()))]),
            user_node(PN, vec![nd("status", &[], C::Str("pn status".into()))]),
        ])),
        ("devices_bare_value".into(), usync_resp_noresult(vec![user_node(PN, vec![nd("devices", &[], C::None)])])),
        ("idless_skipped".into(), usync_resp_noresult(vec![nd("user", &[], C::Nodes(vec![nd("contact", &[("type", "in")], C::None)]))])),
    ];
    for (name, node) in ui_cases {
        let expect = match ui_spec().parse_response(&node.as_node_ref()) {
            Ok(r) => ok_key(userinfo_key(&r)),
            Err(e) => resp_json(&e),
        };
        let id = format!("usync.userinfo_parse_{name}");
        cases.push(json!({"id": id, "op": "userinfo_parse", "node": node_json(&node), "expect": expect}));
        checks.reg("usync.userinfo_parse", "usync.json", Some(&format!("usync.userinfo_parse_{name}")), "user info parse matches oracle");
    }

    // device list build
    {
        let j = jid(PN);
        let builds: Vec<(String, DeviceListSpec, Value)> = vec![
            ("plain".into(), DeviceListSpec::new(vec![j.clone()], "test-sid"), json!({"jids": [PN], "hashes": [], "sid": "test-sid"})),
            ("with_hash".into(), {
                let mut m = HashMap::new();
                m.insert(j.clone(), ("2:cachedhash".to_string(), 1700000000i64));
                DeviceListSpec::with_hashes(vec![j.clone()], "sid-h", m)
            }, json!({"jids": [PN], "hashes": [{"jid": PN, "device_hash": "2:cachedhash", "timestamp": 1700000000}], "sid": "sid-h"})),
            ("hash_miss_device_key".into(), {
                let key = jid("13135550100:9@s.whatsapp.net");
                let mut m = HashMap::new();
                m.insert(key, ("2:x".to_string(), 5i64));
                DeviceListSpec::with_hashes(vec![j.clone()], "sid-h", m)
            }, json!({"jids": [PN], "hashes": [{"jid": "13135550100:9@s.whatsapp.net", "device_hash": "2:x", "timestamp": 5}], "sid": "sid-h"})),
            ("hosted_subject".into(), {
                let raw = jid("12025550141:99@hosted");
                let bare = raw.to_non_ad();
                let mut m = HashMap::new();
                m.insert(bare, ("2:hosted-hint".to_string(), 42i64));
                DeviceListSpec::with_hashes(vec![raw], "logical-account", m)
            }, json!({"jids": ["12025550141:99@hosted"], "hashes": [{"jid": "12025550141@hosted", "device_hash": "2:hosted-hint", "timestamp": 42}], "sid": "logical-account"})),
            ("empty".into(), DeviceListSpec::new(vec![], "sid"), json!({"jids": [], "hashes": [], "sid": "sid"})),
        ];
        for (name, spec, input) in builds {
            let built = spec.build_iq();
            let id = format!("usync.devicelist_build_{name}");
            cases.push(json!({"id": id, "op": "devicelist_build", "input": input, "query": query_json(&built)}));
            checks.reg("usync.devicelist_build", "usync.json", Some(&format!("usync.devicelist_build_{name}")), "device list InfoQuery matches oracle");
        }
    }

    // device list parse helpers
    let ki_node = |ids: &[u16]| -> Node {
        // fixed signed bytes marker; contents are opaque to the projection
        let mut payload = vec![0xAAu8];
        for id in ids {
            payload.push(*id as u8);
        }
        nd("key-index-list", &[("ts", "1000")], C::Bytes(payload))
    };
    let dev_user = |jid_s: &str, hash: Option<&str>, ids: &[u16], with_ki: bool| -> Node {
        let devs: Vec<Node> = ids.iter().map(|id| nd("device", &[("id", &id.to_string())], C::None)).collect();
        let dl = match hash {
            Some(h) => nd("device-list", &[("hash", h)], C::Nodes(devs)),
            None => nd("device-list", &[], C::Nodes(devs)),
        };
        let mut kids = vec![dl];
        if with_ki {
            kids.push(ki_node(ids));
        }
        user_node(jid_s, vec![nd("devices", &[], C::Nodes(kids))])
    };
    let dl_spec = |jids: Vec<Jid>| DeviceListSpec::new(jids, "test-sid");
    let dl_cases: Vec<(String, DeviceListSpec, Node)> = vec![
        ("single_with_ki".into(), dl_spec(vec![jid(PN)]), usync_resp_noresult(vec![dev_user(PN, Some("2:abcdef123456"), &[0, 1, 5], true)])),
        ("omit_unchanged".into(), dl_spec(vec![jid("1111111111@s.whatsapp.net"), jid("2222222222@s.whatsapp.net")]), usync_resp_noresult(vec![dev_user("1111111111@s.whatsapp.net", Some("2:hashA"), &[0], false)])),
        ("companion_degrades".into(), dl_spec(vec![jid(PN)]), usync_resp_noresult(vec![dev_user(PN, Some("2:abcdef123456"), &[0, 33], false)])),
        ("companion_no_primary".into(), dl_spec(vec![jid(PN)]), usync_resp_noresult(vec![dev_user(PN, None, &[33], false)])),
        ("empty_list_kept".into(), dl_spec(vec![jid(PN)]), usync_resp_noresult(vec![dev_user(PN, Some("2:empty"), &[], false)])),
        ("no_hash_primary".into(), dl_spec(vec![jid(PN)]), usync_resp_noresult(vec![dev_user(PN, None, &[0], false)])),
        ("devices_error_skips".into(), dl_spec(vec![jid(PN), jid("9876543210@s.whatsapp.net")]), usync_resp_noresult(vec![
            user_node(PN, vec![nd("devices", &[], C::Nodes(vec![err_node("500", "server")]))]),
            dev_user("9876543210@s.whatsapp.net", Some("2:ok"), &[0], true),
        ])),
        ("result_devices_warn".into(), dl_spec(vec![jid(PN)]), usync_resp(vec![nd("devices", &[], C::Nodes(vec![err_node("500", "server")]))], vec![dev_user(PN, Some("2:ok"), &[0], false)])),
        ("result_status_reject".into(), dl_spec(vec![jid(PN)]), usync_resp(vec![nd("status", &[], C::Nodes(vec![err_node("403", "blocked")]))], vec![dev_user(PN, Some("2:ok"), &[0], false)])),
        ("mapping_despite_skip".into(), dl_spec(vec![jid(PN)]), usync_resp_noresult(vec![user_node(PN, vec![nd("lid", &[("val", LIDJ)], C::None)])])),
        ("lid_mapping".into(), dl_spec(vec![jid(PN)]), usync_resp_noresult(vec![user_node(PN, vec![
            nd("lid", &[("val", "100000012345678@lid")], C::None),
            nd("devices", &[], C::Nodes(vec![nd("device-list", &[("hash", "2:abcdef")], C::Nodes(vec![nd("device", &[("id", "0")], C::None)]))])),
        ])])),
        ("canonical_mapping".into(), dl_spec(vec![jid("12025550100@s.whatsapp.net")]), usync_resp_noresult(vec![{
            let u = nd("user", &[("jid", "100000000000100@lid"), ("pn_jid", "12025550100@s.whatsapp.net")], C::Nodes(vec![nd("devices", &[], C::Nodes(vec![nd("device-list", &[], C::Nodes(vec![nd("device", &[("id", "0")], C::None)]))]))]));
            u
        }])),
        ("hosted_logical".into(), dl_spec(vec![jid("100000000000241@hosted.lid")]), {
            let devices = nd("devices", &[], C::Nodes(vec![
                ki_node(&[99]),
                nd("device-list", &[], C::Nodes(vec![
                    nd("device", &[("id", "0")], C::None),
                    nd("device", &[("id", "99"), ("key-index", "99"), ("is_hosted", "true")], C::None),
                ])),
            ]));
            usync_resp_noresult(vec![user_node("100000000000241:99@hosted.lid", vec![devices])])
        }),
        ("multiple".into(), dl_spec(vec![jid("1111111111@s.whatsapp.net"), jid("2222222222@s.whatsapp.net")]), usync_resp_noresult(vec![
            dev_user("1111111111@s.whatsapp.net", Some("2:hash1"), &[0], false),
            dev_user("2222222222@s.whatsapp.net", Some("2:hash2"), &[0, 1], true),
        ])),
    ];
    for (name, spec, node) in dl_cases {
        let expect = match spec.parse_response(&node.as_node_ref()) {
            Ok(r) => ok_key(devlist_key(&r)),
            Err(e) => resp_json(&e),
        };
        let id = format!("usync.devicelist_parse_{name}");
        cases.push(json!({"id": id, "op": "devicelist_parse", "node": node_json(&node), "expect": expect}));
        checks.reg("usync.devicelist_parse", "usync.json", Some(&format!("usync.devicelist_parse_{name}")), "device list parse matches oracle");
    }

    // complete device list parse
    let comp_cases: Vec<(String, Vec<Jid>, Node)> = vec![
        ("ok".into(), vec![jid(PN)], usync_resp_noresult(vec![dev_user(PN, Some("2:ok"), &[0], false)])),
        ("missing_user".into(), vec![jid("1111111111@s.whatsapp.net"), jid("2222222222@s.whatsapp.net")], usync_resp_noresult(vec![dev_user("1111111111@s.whatsapp.net", Some("2:a"), &[0], false)])),
        ("no_devices".into(), vec![jid(PN)], usync_resp_noresult(vec![dev_user(PN, Some("2:empty"), &[], false)])),
        ("unvalidated".into(), vec![jid(PN)], usync_resp_noresult(vec![dev_user(PN, Some("2:h"), &[0, 33], false)])),
        ("canonical_lid".into(), vec![jid("12025550100@s.whatsapp.net")], usync_resp_noresult(vec![{
            let u = nd("user", &[("jid", "100000000000100@lid"), ("pn_jid", "12025550100@s.whatsapp.net")], C::Nodes(vec![nd("devices", &[], C::Nodes(vec![nd("device-list", &[], C::Nodes(vec![nd("device", &[("id", "0")], C::None)]))]))]));
            u
        }])),
        ("hosted_match".into(), vec![jid("12025550141@s.whatsapp.net")], {
            let devices = nd("devices", &[], C::Nodes(vec![
                ki_node(&[99]),
                nd("device-list", &[], C::Nodes(vec![nd("device", &[("id", "0")], C::None), nd("device", &[("id", "99"), ("key-index", "99"), ("is_hosted", "true")], C::None)])),
            ]));
            usync_resp_noresult(vec![user_node("12025550141:99@hosted", vec![devices])])
        }),
        ("namespace_mismatch".into(), vec![jid("12025550141@bot")], usync_resp_noresult(vec![user_node("12025550141:99@hosted", vec![nd("devices", &[], C::Nodes(vec![nd("device-list", &[], C::Nodes(vec![nd("device", &[("id", "0")], C::None)]))]))])])),
    ];
    for (name, jids, node) in comp_cases {
        let spec = DeviceListSpec::new(jids.clone(), "sid-complete").require_complete_response();
        let expect = match spec.parse_response(&node.as_node_ref()) {
            Ok(r) => ok_key(devlist_key(&r)),
            Err(e) => resp_json(&e),
        };
        let id = format!("usync.devicelist_complete_{name}");
        cases.push(json!({"id": id, "op": "devicelist_complete", "input": {"jids": jids.iter().map(|j| j.to_string()).collect::<Vec<_>>()}, "node": node_json(&node), "expect": expect}));
        checks.reg("usync.devicelist_complete", "usync.json", Some(&format!("usync.devicelist_complete_{name}")), "complete device list parse matches oracle");
    }

    // lid query build
    {
        let builds: Vec<(String, Vec<Jid>, Value)> = vec![
            ("plain".into(), vec![jid(PN), jid(LIDJ)], json!({"jids": [PN, LIDJ]})),
            ("device_stripped".into(), vec![jid("13135550100:7@s.whatsapp.net")], json!({"jids": ["13135550100:7@s.whatsapp.net"]})),
            ("empty".into(), vec![], json!({"jids": []})),
        ];
        for (name, jids, input) in builds {
            let spec = LidQuerySpec::new(jids, "test-sid");
            let built = spec.build_iq();
            let id = format!("usync.lidquery_build_{name}");
            cases.push(json!({"id": id, "op": "lidquery_build", "input": input, "query": query_json(&built)}));
            checks.reg("usync.lidquery_build", "usync.json", Some(&format!("usync.lidquery_build_{name}")), "LID query InfoQuery matches oracle");
        }
    }

    // lid query parse
    let lidq_key = |r: &wacore::iq::usync::LidQueryResponse| -> String {
        let maps: Vec<String> = r.lid_mappings.iter().map(mapping_key).collect();
        let errs: Vec<String> = r.errored_jids.iter().map(|j| j.to_string()).collect();
        format!("mappings:{}|errored:{}", maps.join(";"), errs.join(","))
    };
    let lidq_cases: Vec<(String, Node)> = vec![
        ("mapping".into(), usync_resp_noresult(vec![user_node(PN, vec![nd("lid", &[("val", LIDJ)], C::None)])])),
        ("errored_and_ok".into(), usync_resp_noresult(vec![
            user_node("1234567890@s.whatsapp.net", vec![nd("lid", &[], C::Nodes(vec![err_node("404", "missing")]))]),
            user_node("9876543210@s.whatsapp.net", vec![nd("lid", &[("val", "100000000000987@lid")], C::None)]),
        ])),
        ("canonical".into(), usync_resp_noresult(vec![{
            let u = nd("user", &[("jid", LIDJ), ("pn_jid", PN)], C::Nodes(vec![]));
            u
        }])),
        ("no_lid_child".into(), usync_resp_noresult(vec![user_node(PN, vec![])])),
        ("state_devices_reject".into(), usync_resp(vec![nd("devices", &[], C::Nodes(vec![err_node("500", "server")]))], vec![user_node(PN, vec![nd("lid", &[("val", LIDJ)], C::None)])])),
        ("idless_skipped".into(), usync_resp_noresult(vec![nd("user", &[], C::Nodes(vec![nd("contact", &[("type", "in")], C::None), nd("lid", &[("val", LIDJ)], C::None)]))])),
    ];
    for (name, node) in lidq_cases {
        let spec = LidQuerySpec::new(vec![], "test-sid");
        let expect = match spec.parse_response(&node.as_node_ref()) {
            Ok(r) => ok_key(lidq_key(&r)),
            Err(e) => resp_json(&e),
        };
        let id = format!("usync.lidquery_parse_{name}");
        cases.push(json!({"id": id, "op": "lidquery_parse", "node": node_json(&node), "expect": expect}));
        checks.reg("usync.lidquery_parse", "usync.json", Some(&format!("usync.lidquery_parse_{name}")), "LID query parse matches oracle");
    }

    // flat device forms
    {
        let node = usync_resp_noresult(vec![user_node(PN, vec![nd("devices", &[], C::Nodes(vec![
            nd("device-list", &[("hash", "2:h")], C::Nodes(vec![
                nd("device", &[("id", "0")], C::None),
                nd("device", &[("id", "5"), ("is_hosted", "true")], C::None),
            ])),
            ki_node(&[0, 5]),
        ]))] )]);
        let lists = match parse_get_user_devices_response_with_phash(&node) {
            Ok(v) => ok_key(lists_key(&v)),
            Err(e) => resp_json(&e),
        };
        cases.push(json!({"id": "usync.flat_devices_lists", "op": "flat_lists", "node": node_json(&node), "expect": lists}));
        checks.reg("usync.flat_devices", "usync.json", Some("usync.flat_devices_lists"), "device lists from response matches oracle");
        let flat = match parse_get_user_devices_response(&node) {
            Ok(v) => ok_key(v.iter().map(|j| j.to_string()).collect::<Vec<_>>().join(",")),
            Err(e) => resp_json(&e),
        };
        cases.push(json!({"id": "usync.flat_devices_jids", "op": "flat_jids", "node": node_json(&node), "expect": flat}));
        checks.reg("usync.flat_devices", "usync.json", Some("usync.flat_devices_jids"), "flat device JIDs from response matches oracle");
        let bad = usync_resp(vec![nd("status", &[], C::Nodes(vec![err_node("403", "blocked")]))], vec![]);
        let bad_expect = match parse_get_user_devices_response(&bad) {
            Ok(v) => ok_key(v.iter().map(|j| j.to_string()).collect::<Vec<_>>().join(",")),
            Err(e) => resp_json(&e),
        };
        cases.push(json!({"id": "usync.flat_devices_error", "op": "flat_jids", "node": node_json(&bad), "expect": bad_expect}));
        checks.reg("usync.flat_devices", "usync.json", Some("usync.flat_devices_error"), "flat device forms propagate projection errors");
    }

    crate::common::write_fixture(dir, "usync.json", &json!({"cases": cases}));
}
