use serde_json::{json, Value};
use wacore::stanza::call::{
    build_call_video_ack, build_offer_ack_receipt, parse_call_stanza, CallParseError,
};
use wacore_binary::Node;

use crate::callproj::incoming_key;
use crate::common::{jid, nd, node_json, write_fixture, C};

const FROM: &str = "15551234567@s.whatsapp.net";
const CREATOR: &str = "15557654321@s.whatsapp.net";
const LID: &str = "123456789012345@lid";

pub(crate) fn err_json(e: &CallParseError) -> Value {
    let code = match e {
        CallParseError::UnexpectedTag { .. } => "UnexpectedTag",
        CallParseError::MissingFrom => "MissingFrom",
        CallParseError::InvalidTimestamp => "InvalidTimestamp",
        CallParseError::TimestampOutOfRange(_) => "TimestampOutOfRange",
        CallParseError::MissingTimestamp => "MissingTimestamp",
        CallParseError::Attributes { .. } => "Attributes",
        CallParseError::MissingAudioEncoding(_) => "MissingAudioEncoding",
        CallParseError::InvalidAudioRate { .. } => "InvalidAudioRate",
        CallParseError::AudioRateOverflow { .. } => "AudioRateOverflow",
        CallParseError::MissingCallId { .. } => "MissingCallId",
        CallParseError::MissingCallCreator { .. } => "MissingCallCreator",
        CallParseError::InvalidVideoState => "InvalidVideoState",
        CallParseError::InvalidMuteState => "InvalidMuteState",
        CallParseError::Group(_) => "Group",
        _ => "Unknown",
    };
    json!({"code": code, "message": e.to_string(), "debug": format!("{e:?}")})
}

fn wrap(attrs: &[(&'static str, &str)], children: Vec<Node>) -> Node {
    nd("call", attrs, C::Nodes(children))
}

fn base_wrap(child: Node) -> Node {
    wrap(&[("from", FROM), ("id", "S1"), ("t", "1700000000")], vec![child])
}

fn act(tag: &'static str, attrs: &[(&'static str, &str)]) -> Node {
    let mut full: Vec<(&'static str, &str)> = vec![("call-id", "C1"), ("call-creator", CREATOR)];
    full.extend_from_slice(attrs);
    nd(tag, &full, C::None)
}

fn act_kids(tag: &'static str, attrs: &[(&'static str, &str)], kids: Vec<Node>) -> Node {
    let mut full: Vec<(&'static str, &str)> = vec![("call-id", "C1"), ("call-creator", CREATOR)];
    full.extend_from_slice(attrs);
    nd(tag, &full, C::Nodes(kids))
}

fn audio(enc: &str, rate: &str) -> Node {
    nd("audio", &[("enc", enc), ("rate", rate)], C::None)
}

pub fn gen(dir: &std::path::Path, checks: &mut crate::common::Checks) {
    let mut cases: Vec<Value> = Vec::new();
    let mut parse_case = |cases: &mut Vec<Value>, name: &str, node: Node| {
        let expect = match parse_call_stanza(&node.as_node_ref()) {
            Ok(Some(call)) => json!({"ok": true, "key": incoming_key(&call, Some(&node))}),
            Ok(None) => json!({"ok": true, "key": "null"}),
            Err(e) => json!({"ok": false, "error": err_json(&e)}),
        };
        cases.push(json!({"id": format!("callparse.{name}"), "op": "parse",
            "node": node_json(&node), "expect": expect}));
        checks.reg("callparse.parse", "callparse.json", Some(&format!("callparse.{name}")),
            "call stanza parse matches oracle");
    };

    // wrapper shape
    parse_case(&mut cases, "wrong_tag", nd("message", &[("from", FROM)], C::None));
    parse_case(&mut cases, "no_children", nd("call", &[("from", FROM), ("t", "1")], C::None));
    parse_case(&mut cases, "string_content", nd("call", &[("from", FROM)], C::Str("x".into())));
    parse_case(&mut cases, "bytes_content", nd("call", &[("from", FROM)], C::Bytes(vec![1, 2])));
    parse_case(&mut cases, "unknown_action_no_from",
        wrap(&[], vec![nd("future_action", &[], C::None)]));
    parse_case(&mut cases, "unknown_then_known", base_wrap2(vec![
        nd("future_action", &[], C::None), act("reject", &[])]));
    parse_case(&mut cases, "known_then_known", base_wrap2(vec![
        act("reject", &[("reason", "busy")]), act("terminate", &[])]));
    parse_case(&mut cases, "empty_children", wrap(&[("from", FROM)], vec![]));

    // wrapper attrs
    parse_case(&mut cases, "missing_from", wrap(&[("t", "1700000000")], vec![act("reject", &[])]));
    parse_case(&mut cases, "bad_from", wrap(&[("from", "bad"), ("t", "1700000000")], vec![act("reject", &[])]));
    parse_case(&mut cases, "empty_from", wrap(&[("from", ""), ("t", "1700000000")], vec![act("reject", &[])]));
    parse_case(&mut cases, "full_wrapper", wrap(&[
        ("from", FROM), ("id", "S9"), ("notify", "Ana"), ("platform", "android"),
        ("version", "2.1"), ("participant", LID), ("recipient", CREATOR),
        ("t", "1700000001"), ("offline", ""), ("e", "42"), ("extra", "kept-out"),
    ], vec![act("reject", &[])]));
    parse_case(&mut cases, "empty_notify_platform", wrap(&[
        ("from", FROM), ("notify", ""), ("platform", ""), ("version", ""), ("t", "1700000000"),
    ], vec![act("reject", &[])]));
    parse_case(&mut cases, "no_id", wrap(&[("from", FROM), ("t", "1700000000")], vec![act("reject", &[])]));
    parse_case(&mut cases, "bad_participant", wrap(&[
        ("from", FROM), ("t", "1700000000"), ("participant", "bad")], vec![act("reject", &[])]));
    parse_case(&mut cases, "bad_recipient", wrap(&[
        ("from", FROM), ("t", "1700000000"), ("recipient", "also-bad")], vec![act("reject", &[])]));
    parse_case(&mut cases, "bad_both_routing", wrap(&[
        ("from", FROM), ("t", "1700000000"), ("participant", "bad"), ("recipient", "also-bad")],
        vec![act("reject", &[])]));
    parse_case(&mut cases, "offline_value", wrap(&[
        ("from", FROM), ("t", "1700000000"), ("offline", "0")], vec![act("reject", &[])]));
    for (name, e) in [("e_zero", "0"), ("e_bad", "abc"), ("e_negative", "-1"),
                      ("e_plus", "+7"), ("e_max", "18446744073709551615"),
                      ("e_over", "18446744073709551616"), ("e_empty", "")] {
        parse_case(&mut cases, name, wrap(&[("from", FROM), ("t", "1700000000"), ("e", e)],
            vec![act("reject", &[])]));
    }
    // timestamp
    for (name, t) in [("t_zero", "0"), ("t_negative", "-1"), ("t_plus", "+1700000000"),
                      ("t_bad", "abc"), ("t_empty", ""), ("t_float", "1.5"),
                      ("t_min", "-8334601228800"), ("t_below_min", "-8334601228801"),
                      ("t_max", "8210266876799"), ("t_above_max", "8210266876800"),
                      ("t_i64_max", "9223372036854775807")] {
        parse_case(&mut cases, name, wrap(&[("from", FROM), ("t", t)], vec![act("reject", &[])]));
    }
    parse_case(&mut cases, "t_missing", wrap(&[("from", FROM)], vec![act("reject", &[])]));
    parse_case(&mut cases, "dup_from_first", wrap(&[
        ("from", FROM), ("from", CREATOR), ("t", "1700000000")], vec![act("reject", &[])]));

    // identity errors
    parse_case(&mut cases, "missing_call_id", base_wrap(
        nd("reject", &[("call-creator", CREATOR)], C::None)));
    parse_case(&mut cases, "empty_call_id", base_wrap(
        nd("reject", &[("call-id", ""), ("call-creator", CREATOR)], C::None)));
    parse_case(&mut cases, "missing_creator", base_wrap(
        nd("reject", &[("call-id", "C1")], C::None)));
    parse_case(&mut cases, "bad_creator", base_wrap(
        nd("reject", &[("call-id", "C1"), ("call-creator", "bad")], C::None)));

    // offer
    parse_case(&mut cases, "offer_plain", base_wrap(act_kids("offer", &[],
        vec![audio("opus", "8000"), audio("opus", "16000")])));
    parse_case(&mut cases, "offer_full", base_wrap(act_kids("offer", &[
        ("caller_pn", CREATOR), ("caller_country_code", "55"), ("device_class", "phone"),
        ("joinable", "1"), ("group-jid", "120363000000000001@g.us"), ("username", "ana"),
    ], vec![audio("opus", "16000"), nd("video", &[("device_orientation", "2")], C::None)])));
    parse_case(&mut cases, "offer_joinable_zero", base_wrap(act("offer", &[("joinable", "0")])));
    parse_case(&mut cases, "offer_joinable_true", base_wrap(act("offer", &[("joinable", "true")])));
    parse_case(&mut cases, "offer_bad_caller_pn", base_wrap(act("offer", &[("caller_pn", "bad")])));
    parse_case(&mut cases, "offer_bad_group_jid", base_wrap(act("offer", &[("group-jid", "bad")])));
    parse_case(&mut cases, "offer_ended", base_wrap(act("offer", &[
        ("is_call_ended", "1"), ("terminate_reason", "accepted_elsewhere")])));
    parse_case(&mut cases, "offer_ended_hint", base_wrap(act_kids("offer", &[
        ("is_call_ended", "1"), ("terminate_reason", "timeout"),
    ], vec![nd("terminate_hint", &[("terminate_reason", "rejected_elsewhere")], C::None)])));
    parse_case(&mut cases, "offer_ended_hint_bare", base_wrap(act_kids("offer", &[
        ("is_call_ended", "1"), ("terminate_reason", "timeout"),
    ], vec![nd("terminate_hint", &[], C::None)])));
    parse_case(&mut cases, "offer_ended_zero", base_wrap(act("offer", &[
        ("is_call_ended", "0"), ("terminate_reason", "timeout")])));
    parse_case(&mut cases, "offer_username_empty", base_wrap(act("offer", &[("username", "")])));
    for (name, orient) in [("orient_0", "0"), ("orient_3", "3"), ("orient_4", "4"),
                           ("orient_bad", "x"), ("orient_plus", "+1"), ("orient_256", "256")] {
        parse_case(&mut cases, &format!("offer_{name}"), base_wrap(act_kids("offer", &[],
            vec![nd("video", &[("device_orientation", orient)], C::None)])));
    }
    parse_case(&mut cases, "offer_video_no_orient", base_wrap(act_kids("offer", &[],
        vec![nd("video", &[], C::None)])));

    // audio rule through preaccept
    parse_case(&mut cases, "preaccept_audio", base_wrap(act_kids("preaccept", &[],
        vec![audio("opus", "8000"), nd("net", &[], C::None), audio("aac", "44100")])));
    parse_case(&mut cases, "audio_no_enc", base_wrap(act_kids("preaccept", &[],
        vec![nd("audio", &[("rate", "16000")], C::None)])));
    parse_case(&mut cases, "audio_empty_enc", base_wrap(act_kids("preaccept", &[],
        vec![audio("", "16000")])));
    parse_case(&mut cases, "audio_no_rate", base_wrap(act_kids("preaccept", &[],
        vec![nd("audio", &[("enc", "opus")], C::None)])));
    parse_case(&mut cases, "audio_bad_rate", base_wrap(act_kids("preaccept", &[],
        vec![audio("opus", "abc")])));
    parse_case(&mut cases, "audio_rate_zero", base_wrap(act_kids("preaccept", &[],
        vec![audio("opus", "0")])));
    parse_case(&mut cases, "audio_rate_max", base_wrap(act_kids("preaccept", &[],
        vec![audio("opus", "4294967295")])));
    parse_case(&mut cases, "audio_rate_over", base_wrap(act_kids("preaccept", &[],
        vec![audio("opus", "4294967296")])));
    parse_case(&mut cases, "audio_rate_plus", base_wrap(act_kids("preaccept", &[],
        vec![audio("opus", "+16000")])));
    parse_case(&mut cases, "accept_video_orient", base_wrap(act_kids("accept", &[],
        vec![audio("opus", "16000"), nd("video", &[("device_orientation", "1")], C::None)])));
    parse_case(&mut cases, "accept_no_audio", base_wrap(act("accept", &[])));

    // offer_notice
    parse_case(&mut cases, "notice_video_group", base_wrap(act("offer_notice",
        &[("media", "video"), ("type", "group")])));
    parse_case(&mut cases, "notice_audio", base_wrap(act("offer_notice",
        &[("media", "audio"), ("type", "user")])));
    parse_case(&mut cases, "notice_bare", base_wrap(act("offer_notice", &[])));

    // reject / terminate / transport / mute / video
    parse_case(&mut cases, "reject_reason", base_wrap(act("reject", &[("reason", "busy")])));
    parse_case(&mut cases, "reject_empty_reason", base_wrap(act("reject", &[("reason", "")])));
    parse_case(&mut cases, "terminate_full", base_wrap(act("terminate", &[
        ("reason", "timeout"), ("duration", "65"), ("audio_duration", "60")])));
    parse_case(&mut cases, "terminate_duration_over", base_wrap(act("terminate", &[
        ("duration", "4294967296"), ("audio_duration", "18446744073709551615")])));
    parse_case(&mut cases, "terminate_bad_duration", base_wrap(act("terminate", &[
        ("duration", "abc")])));
    parse_case(&mut cases, "terminate_bad_audio_duration", base_wrap(act("terminate", &[
        ("audio_duration", "-1")])));
    parse_case(&mut cases, "transport_full", base_wrap(act("transport", &[
        ("p2p-cand-round", "2"), ("transport-message-type", "9")])));
    parse_case(&mut cases, "transport_bare", base_wrap(act("transport", &[])));
    parse_case(&mut cases, "mute_on", base_wrap(act("mute_v2", &[("mute-state", "1")])));
    parse_case(&mut cases, "mute_off", base_wrap(act("mute_v2", &[("mute-state", "0")])));
    parse_case(&mut cases, "mute_bad", base_wrap(act("mute_v2", &[("mute-state", "2")])));
    parse_case(&mut cases, "mute_missing", base_wrap(act("mute_v2", &[])));
    parse_case(&mut cases, "video_state_full", base_wrap(act("video", &[
        ("state", "3"), ("device_orientation", "2"), ("dec", "H264"),
        ("voip_settings", "video")])));
    parse_case(&mut cases, "video_state_unknown", base_wrap(act("video", &[("state", "42")])));
    parse_case(&mut cases, "video_state_negative", base_wrap(act("video", &[("state", "-5")])));
    parse_case(&mut cases, "video_state_bad", base_wrap(act("video", &[("state", "x")])));
    parse_case(&mut cases, "video_state_missing", base_wrap(act("video", &[])));
    parse_case(&mut cases, "video_orient_over", base_wrap(act("video", &[
        ("state", "1"), ("device_orientation", "9")])));

    // relaylatency
    let te = |attrs: &[(&'static str, &str)], bytes: Vec<u8>| nd("te", attrs, C::Bytes(bytes));
    parse_case(&mut cases, "relay_entries", base_wrap(act_kids("relaylatency", &[], vec![
        te(&[("latency", "33554468"), ("relay_name", "a")], vec![192, 0, 2, 1, 0x0d, 0x96]),
        te(&[("xlatency", "-1")], vec![0; 18]),
        te(&[("latency", "bad")], vec![0; 6]),
        te(&[("latency", "33554468")], vec![0; 5]),
    ])));
    parse_case(&mut cases, "relay_empty", base_wrap(act("relaylatency", &[])));
    parse_case(&mut cases, "relay_all_bad", base_wrap(act_kids("relaylatency", &[], vec![
        te(&[("latency", "bad")], vec![0; 6])])));

    // offer ack receipt: parse then build
    let mut receipt_case = |cases: &mut Vec<Value>, name: &str, node: Node, own: Option<&str>| {
        let call = parse_call_stanza(&node.as_node_ref()).unwrap().unwrap();
        let own_jid = own.map(jid);
        let got = build_offer_ack_receipt(&call, own_jid.as_ref());
        let expect = match &got {
            Some(n) => json!({"ok": true, "node": node_json(n)}),
            None => json!({"ok": true, "node": Value::Null}),
        };
        cases.push(json!({"id": format!("callparse.{name}"), "op": "offer_receipt",
            "node": node_json(&node), "own_ad": own, "expect": expect}));
        checks.reg("callparse.offer_receipt", "callparse.json",
            Some(&format!("callparse.{name}")), "offer ack receipt matches oracle");
    };
    receipt_case(&mut cases, "receipt_plain", base_wrap(act("offer", &[])), None);
    receipt_case(&mut cases, "receipt_own", base_wrap(act("offer", &[])),
        Some("15551234567:3@s.whatsapp.net"));
    receipt_case(&mut cases, "receipt_non_offer", base_wrap(act("reject", &[])), None);
    receipt_case(&mut cases, "receipt_no_id", wrap(&[("from", FROM), ("t", "1700000000")],
        vec![act("offer", &[])]), None);

    // typed video ack: parse node for the call, ack over an original node
    let mut video_ack_case = |cases: &mut Vec<Value>, name: &str, node: Node, original: Node| {
        let call = parse_call_stanza(&node.as_node_ref()).unwrap().unwrap();
        let got = build_call_video_ack(&call, &original.as_node_ref());
        let expect = match &got {
            Some(n) => json!({"ok": true, "node": node_json(n)}),
            None => json!({"ok": true, "node": Value::Null}),
        };
        cases.push(json!({"id": format!("callparse.{name}"), "op": "video_ack",
            "node": node_json(&node), "original": node_json(&original), "expect": expect}));
        checks.reg("callparse.video_ack", "callparse.json",
            Some(&format!("callparse.{name}")), "typed call video ack matches oracle");
    };
    let video_node = base_wrap(act("video", &[("state", "1")]));
    video_ack_case(&mut cases, "video_ack_plain", video_node.clone(), video_node.clone());
    let routed = wrap(&[("from", FROM), ("id", "S1"), ("t", "1700000000"),
        ("participant", LID), ("recipient", CREATOR)],
        vec![act("video", &[("state", "1")])]);
    video_ack_case(&mut cases, "video_ack_routed", routed.clone(), routed);
    let same_participant = wrap(&[("from", FROM), ("id", "S1"), ("t", "1700000000"),
        ("participant", FROM)], vec![act("video", &[("state", "1")])]);
    video_ack_case(&mut cases, "video_ack_same_participant",
        same_participant.clone(), same_participant);
    let no_id = wrap(&[("from", FROM), ("t", "1700000000")],
        vec![act("video", &[("state", "1")])]);
    video_ack_case(&mut cases, "video_ack_no_stanza_id", no_id.clone(), no_id);
    video_ack_case(&mut cases, "video_ack_original_no_from", video_node.clone(),
        wrap(&[("id", "S1")], vec![act("video", &[("state", "1")])]));
    video_ack_case(&mut cases, "video_ack_original_no_id", video_node.clone(),
        wrap(&[("from", FROM)], vec![act("video", &[("state", "1")])]));
    video_ack_case(&mut cases, "video_ack_original_wrong_tag", video_node.clone(),
        nd("ack", &[("from", FROM), ("id", "S1")], C::None));
    video_ack_case(&mut cases, "video_ack_non_video_action",
        base_wrap(act("reject", &[])), video_node);

    write_fixture(dir, "callparse.json", &json!({"cases": cases}));
}

fn base_wrap2(children: Vec<Node>) -> Node {
    wrap(&[("from", FROM), ("id", "S1"), ("t", "1700000000")], children)
}
