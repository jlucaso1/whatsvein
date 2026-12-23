use serde_json::{json, Value};
use wacore::stanza::ib::InfoBulletinType;
use wacore::stanza::wire_tags::{NotificationType, StanzaTag};
use wacore::types::events::ConnectFailureReason;

pub fn gen(dir: &std::path::Path, checks: &mut crate::common::Checks) {
    let mut cases: Vec<Value> = Vec::new();

    // InfoBulletinType: every variant wire plus unknown inputs and the default.
    let ib_variants = [
        InfoBulletinType::Dirty,
        InfoBulletinType::EdgeRouting,
        InfoBulletinType::Offline,
        InfoBulletinType::OfflinePreview,
        InfoBulletinType::Tos,
        InfoBulletinType::ThreadMetadata,
        InfoBulletinType::ClientExpiration,
        InfoBulletinType::PriorityOfflineComplete,
        InfoBulletinType::RecoveryNonce,
        InfoBulletinType::Unknown,
    ];
    let mut ib_table: Vec<Value> = ib_variants.iter().map(|v| {
        let wire = v.as_str();
        json!({"wire": wire, "debug": format!("{:?}", v), "roundtrip_ok": <InfoBulletinType as TryFrom<&str>>::try_from(wire).is_ok()})
    }).collect();
    for s in ["bogus", "", "DIRTY"] {
        ib_table.push(json!({"wire": s, "debug": Value::Null, "roundtrip_ok": <InfoBulletinType as TryFrom<&str>>::try_from(s).is_ok()}));
    }
    ib_table.push(json!({"wire": "<default>", "debug": format!("{:?}", InfoBulletinType::default()), "roundtrip_ok": true, "default_wire": InfoBulletinType::default().as_str()}));
    cases.push(json!({"id": "wire.info_bulletin_table", "op": "info_bulletin", "table": ib_table}));
    checks.reg("wire.info_bulletin", "wire_tags.json", Some("wire.info_bulletin_table"), "info bulletin wire mapping matches oracle");

    // StanzaTag
    let tag_variants = [
        StanzaTag::Ack, StanzaTag::Call, StanzaTag::ChatState, StanzaTag::ErrorStanza, StanzaTag::Failure,
        StanzaTag::InfoBanner, StanzaTag::Iq, StanzaTag::Message, StanzaTag::Notification, StanzaTag::Presence,
        StanzaTag::Receipt, StanzaTag::Status, StanzaTag::StreamError, StanzaTag::Success, StanzaTag::XmlStreamEnd,
    ];
    let mut tag_table: Vec<Value> = tag_variants.iter().map(|v| {
        let wire = v.as_str();
        json!({"wire": wire, "debug": format!("{:?}", v), "roundtrip_ok": <StanzaTag as TryFrom<&str>>::try_from(wire).is_ok()})
    }).collect();
    for s in ["bogus", "", "IQ"] {
        tag_table.push(json!({"wire": s, "debug": Value::Null, "roundtrip_ok": <StanzaTag as TryFrom<&str>>::try_from(s).is_ok()}));
    }
    cases.push(json!({"id": "wire.stanza_tag_table", "op": "stanza_tag", "table": tag_table}));
    checks.reg("wire.stanza_tag", "wire_tags.json", Some("wire.stanza_tag_table"), "stanza tag wire mapping matches oracle");

    // NotificationType
    let notif_variants = [
        NotificationType::AccountSync, NotificationType::BizThreadData, NotificationType::BizThreadDataBulk,
        NotificationType::Business, NotificationType::CompanionRegRefresh, NotificationType::Contacts,
        NotificationType::CrscContinuation, NotificationType::Devices, NotificationType::DigitalCommerceSubscription,
        NotificationType::DisappearingMode, NotificationType::Encrypt, NotificationType::FbUpdate,
        NotificationType::Hosted, NotificationType::LinkCodeCompanionReg, NotificationType::MediaRetry,
        NotificationType::Mex, NotificationType::Newsletter, NotificationType::PasskeyPrologueRequest,
        NotificationType::Pay, NotificationType::Picture, NotificationType::PrivacyToken, NotificationType::Psa,
        NotificationType::Registration, NotificationType::Server, NotificationType::ServerSync,
        NotificationType::Status, NotificationType::WGp2, NotificationType::WGrowth, NotificationType::Waffle,
    ];
    let mut notif_table: Vec<Value> = notif_variants.iter().map(|v| {
        let wire = v.as_str();
        json!({"wire": wire, "debug": format!("{:?}", v), "roundtrip_ok": <NotificationType as TryFrom<&str>>::try_from(wire).is_ok()})
    }).collect();
    for s in ["bogus", "", "W:GP2"] {
        notif_table.push(json!({"wire": s, "debug": Value::Null, "roundtrip_ok": <NotificationType as TryFrom<&str>>::try_from(s).is_ok()}));
    }
    cases.push(json!({"id": "wire.notification_type_table", "op": "notification_type", "table": notif_table}));
    checks.reg("wire.notification_type", "wire_tags.json", Some("wire.notification_type_table"), "notification type wire mapping matches oracle");

    // ConnectFailureReason int table
    let mut reasons: Vec<Value> = Vec::new();
    for code in [400, 401, 402, 403, 404, 405, 406, 409, 413, 414, 415, 418, 500, 503, 600, 0, -1] {
        let r = ConnectFailureReason::from(code);
        reasons.push(json!({"input": code, "code": r.code(), "debug": format!("{:?}", r), "is_logged_out": r.is_logged_out(), "should_reconnect": r.should_reconnect()}));
    }
    cases.push(json!({"id": "wire.connect_failure_reasons", "op": "connect_failure_reasons", "table": reasons}));
    checks.reg("wire.connect_failure_reason", "wire_tags.json", Some("wire.connect_failure_reasons"), "connect failure reason codes match oracle");

    crate::common::write_fixture(dir, "wire_tags.json", &json!({"cases": cases}));
}
