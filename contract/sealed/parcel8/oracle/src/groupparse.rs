use serde_json::{json, Value};
use wacore::stanza::call::parse_call_stanza;
use wacore::stanza::group_call::{
    build_call_control_ack, parse_call_link_create_ack, parse_call_link_join_ack,
    parse_call_link_join_call_id, parse_call_link_query_ack, parse_group_enc_rekey,
    parse_group_invite_snapshot, parse_group_update, parse_initial_group_call_ack,
    parse_raise_hand, parse_screen_share, parse_waiting_room_admit_ack,
    parse_waiting_room_deny_ack, parse_waiting_room_toggle_ack, parse_waiting_room_update,
    GroupCallParseError,
};
use wacore_binary::Node;

use crate::callproj::{
    incoming_key, join_key, link_key, opt_update_key, preview_key, rekey_key,
    screen_share_key, update_key, waiting_room_key,
};
use crate::common::{nd, node_json, write_fixture, C};

const CREATOR: &str = "15557654321@s.whatsapp.net";
const PEER: &str = "15551234567@s.whatsapp.net";
const GROUP: &str = "120363000000000001@g.us";

fn err_json(e: &GroupCallParseError) -> Value {
    let code = match e {
        GroupCallParseError::MissingGroupInfo => "MissingGroupInfo",
        GroupCallParseError::InvalidSnapshotEnvelope => "InvalidSnapshotEnvelope",
        GroupCallParseError::OfferRejected(_) => "OfferRejected",
        GroupCallParseError::GroupJidMismatch => "GroupJidMismatch",
        GroupCallParseError::CallIdMismatch => "CallIdMismatch",
        GroupCallParseError::CreatorMismatch => "CreatorMismatch",
        GroupCallParseError::ExpectedEncRekey => "ExpectedEncRekey",
        GroupCallParseError::MissingEncopt => "MissingEncopt",
        GroupCallParseError::MissingEnc => "MissingEnc",
        GroupCallParseError::UnsupportedEpochEncryption => "UnsupportedEpochEncryption",
        GroupCallParseError::MissingCiphertext => "MissingCiphertext",
        GroupCallParseError::EmptyRequestedToken => "EmptyRequestedToken",
        GroupCallParseError::MissingJoinResult => "MissingJoinResult",
        GroupCallParseError::WaitingRoomTokenMismatch => "WaitingRoomTokenMismatch",
        GroupCallParseError::WaitingRoomNotEnabled => "WaitingRoomNotEnabled",
        GroupCallParseError::WaitingRoomIdentityMismatch => "WaitingRoomIdentityMismatch",
        GroupCallParseError::WaitingRoomMediaMismatch => "WaitingRoomMediaMismatch",
        GroupCallParseError::ExpectedWaitingRoomUpdate => "ExpectedWaitingRoomUpdate",
        GroupCallParseError::MissingWaitingRoom => "MissingWaitingRoom",
        GroupCallParseError::WaitingRoomUpdateMismatch => "WaitingRoomUpdateMismatch",
        GroupCallParseError::ExpectedWaitingRoom => "ExpectedWaitingRoom",
        GroupCallParseError::WaitingRoomUserLimit => "WaitingRoomUserLimit",
        GroupCallParseError::WaitingRoomByteLimit => "WaitingRoomByteLimit",
        GroupCallParseError::ExpectedUserAction => "ExpectedUserAction",
        GroupCallParseError::UnsupportedUserAction => "UnsupportedUserAction",
        GroupCallParseError::MissingRaiseHand => "MissingRaiseHand",
        GroupCallParseError::InvalidRaiseHandState => "InvalidRaiseHandState",
        GroupCallParseError::ExpectedScreenShare => "ExpectedScreenShare",
        GroupCallParseError::UnsupportedScreenShareState => "UnsupportedScreenShareState",
        GroupCallParseError::InvalidAckEnvelope { .. } => "InvalidAckEnvelope",
        GroupCallParseError::AckRejected { .. } => "AckRejected",
        GroupCallParseError::MissingAckPayload { .. } => "MissingAckPayload",
        GroupCallParseError::UnsupportedLinkMedia => "UnsupportedLinkMedia",
        GroupCallParseError::UnexpectedAttributes => "UnexpectedAttributes",
        GroupCallParseError::MissingStringAttribute => "MissingStringAttribute",
        GroupCallParseError::MissingJidAttribute => "MissingJidAttribute",
        GroupCallParseError::MissingIntegerAttribute => "MissingIntegerAttribute",
        GroupCallParseError::InvalidIntegerAttribute => "InvalidIntegerAttribute",
        _ => "Unknown",
    };
    json!({"code": code, "message": e.to_string(), "debug": format!("{e:?}")})
}

fn key_expect<T>(r: Result<T, GroupCallParseError>, f: impl Fn(&T) -> String) -> Value {
    match r {
        Ok(v) => json!({"ok": true, "key": f(&v)}),
        Err(e) => json!({"ok": false, "error": err_json(&e)}),
    }
}

fn device_node(j: &str, attrs: &[(&'static str, &str)], cap: Option<Node>) -> Node {
    let mut full: Vec<(&'static str, &str)> = vec![("jid", j)];
    full.extend_from_slice(attrs);
    match cap {
        Some(c) => nd("device", &full, C::Nodes(vec![c])),
        None => nd("device", &full, C::None),
    }
}

fn cap_node(ver: Option<&str>, blob: Vec<u8>) -> Node {
    match ver {
        Some(v) => nd("capability", &[("ver", v)], C::Bytes(blob)),
        None => nd("capability", &[], C::Bytes(blob)),
    }
}

fn user_node(j: &str, attrs: &[(&'static str, &str)], devices: Vec<Node>) -> Node {
    let mut full: Vec<(&'static str, &str)> = vec![("jid", j)];
    full.extend_from_slice(attrs);
    nd("user", &full, C::Nodes(devices))
}

fn roster_nodes() -> Vec<Node> {
    vec![
        user_node(CREATOR, &[("state", "connected"), ("type", "admin")], vec![
            device_node("15557654321:3@s.whatsapp.net",
                &[("platform", "android"), ("pid", "7")],
                Some(cap_node(Some("1"), vec![1, 5, 247, 9, 224, 187, 19]))),
        ]),
        user_node(PEER, &[("user_pn", PEER), ("error", "427")], vec![
            device_node(PEER, &[], None),
            device_node("15551234567:2@s.whatsapp.net", &[("pid", "9")],
                Some(cap_node(None, vec![1, 2]))),
        ]),
    ]
}

fn group_info(attrs: &[(&'static str, &str)], users: Vec<Node>) -> Node {
    nd("group_info", attrs, C::Nodes(users))
}

fn full_group_info() -> Node {
    group_info(&[("group-jid", GROUP), ("media", "video"), ("transaction-id", "11"),
        ("connected-limit", "8"), ("joinable", "1"), ("rekey", "1")], roster_nodes())
}

fn relay_node() -> Node {
    nd("relay", &[("transaction-id", "12"), ("self_pid", "7"), ("uuid", "u1"),
        ("participant_uuid", "p1"), ("attribute_padding", "1"), ("warp_mi_tag_len", "4")],
        C::Nodes(vec![
            nd("key", &[], C::Bytes(vec![0xaa, 0xbb])),
            nd("hbh_key", &[], C::Bytes(vec![0xcc])),
            nd("token", &[("id", "1")], C::Bytes(vec![0x01])),
            nd("token", &[("id", "0")], C::Bytes(vec![0x02])),
            nd("token", &[], C::Bytes(vec![0x03])),
            nd("auth_token", &[("id", "2")], C::Bytes(vec![0x04])),
            nd("te2", &[("relay_id", "1"), ("token_id", "0"), ("auth_token_id", "2"),
                ("relay_name", "r1"), ("domain_name", "d1"), ("c2r_rtt", "36"),
                ("is_fna", "1")], C::Bytes(vec![192, 0, 2, 1, 0x0d, 0x96])),
            nd("te2", &[("relay_id", "2"), ("xtoken_id", "3"), ("relay_name", "r2")],
                C::Bytes(vec![0; 18])),
        ]))
}

fn waiting_room_node(attrs: &[(&'static str, &str)], users: Vec<Node>) -> Node {
    let mut full: Vec<(&'static str, &str)> = vec![
        ("call-id", "C1"), ("call-creator", CREATOR), ("link-token", "tok123"),
        ("media", "video"), ("enabled", "1"), ("is_admin", "0"), ("transaction-id", "3"),
    ];
    full.extend_from_slice(attrs);
    nd("waiting_room", &full, C::Nodes(users))
}

fn waiting_users() -> Vec<Node> {
    vec![
        nd("user", &[("jid", PEER), ("user_pn", PEER), ("state", "waiting")], C::None),
        nd("user", &[("jid", CREATOR), ("state", "approved")], C::None),
        nd("other", &[], C::None),
    ]
}

pub fn gen(dir: &std::path::Path, checks: &mut crate::common::Checks) {
    let mut cases: Vec<Value> = Vec::new();
    let mut reg = |cases: &mut Vec<Value>, kind: &str, name: &str,
                   node: &Node, extra: Value, expect: Value| {
        let mut case = json!({"id": format!("groupparse.{name}"), "op": kind,
            "node": node_json(node), "expect": expect});
        if let (Some(obj), Some(ext)) = (case.as_object_mut(), extra.as_object()) {
            for (k, v) in ext { obj.insert(k.clone(), v.clone()); }
        }
        cases.push(case);
        checks.reg(&format!("groupparse.{kind}"), "groupparse.json",
            Some(&format!("groupparse.{name}")), "group call parse matches oracle");
    };

    // snapshot envelopes
    let offer = nd("offer", &[("call-id", "C1"), ("call-creator", CREATOR)],
        C::Nodes(vec![full_group_info()]));
    reg(&mut cases, "invite_snapshot", "snapshot_offer", &offer, json!({}),
        key_expect(parse_group_invite_snapshot(&offer.as_node_ref()),
            |u| opt_update_key(u, Some(&offer))));
    let offer_bare = nd("offer", &[("call-id", "C1"), ("call-creator", CREATOR)], C::None);
    reg(&mut cases, "invite_snapshot", "snapshot_offer_none", &offer_bare, json!({}),
        key_expect(parse_group_invite_snapshot(&offer_bare.as_node_ref()),
            |u| opt_update_key(u, Some(&offer_bare))));
    let wrong = nd("group_update", &[("call-id", "C1"), ("call-creator", CREATOR)], C::None);
    reg(&mut cases, "invite_snapshot", "snapshot_offer_wrong_tag", &wrong, json!({}),
        key_expect(parse_group_invite_snapshot(&wrong.as_node_ref()),
            |u| opt_update_key(u, Some(&wrong))));
    let offer_group_jid = nd("offer", &[("call-id", "C1"), ("call-creator", CREATOR),
        ("group-jid", GROUP), ("joinable", "0")],
        C::Nodes(vec![group_info(&[("media", "audio"), ("transaction-id", "1"),
            ("connected-limit", "0"), ("joinable", "1")], roster_nodes())]));
    reg(&mut cases, "invite_snapshot", "snapshot_offer_group_jid_joinable",
        &offer_group_jid, json!({}),
        key_expect(parse_group_invite_snapshot(&offer_group_jid.as_node_ref()),
            |u| opt_update_key(u, Some(&offer_group_jid))));
    let offer_mismatch_gid = nd("offer", &[("call-id", "C1"), ("call-creator", CREATOR),
        ("group-jid", "120363000000000002@g.us")], C::Nodes(vec![full_group_info()]));
    reg(&mut cases, "invite_snapshot", "snapshot_group_jid_mismatch",
        &offer_mismatch_gid, json!({}),
        key_expect(parse_group_invite_snapshot(&offer_mismatch_gid.as_node_ref()),
            |u| opt_update_key(u, Some(&offer_mismatch_gid))));
    let offer_mismatch_call = nd("offer", &[("call-id", "C1"), ("call-creator", CREATOR)],
        C::Nodes(vec![group_info(&[("call-id", "C2"), ("media", "audio"),
            ("transaction-id", "1"), ("connected-limit", "0")], roster_nodes())]));
    reg(&mut cases, "invite_snapshot", "snapshot_call_id_mismatch",
        &offer_mismatch_call, json!({}),
        key_expect(parse_group_invite_snapshot(&offer_mismatch_call.as_node_ref()),
            |u| opt_update_key(u, Some(&offer_mismatch_call))));
    let offer_mismatch_creator = nd("offer", &[("call-id", "C1"), ("call-creator", CREATOR)],
        C::Nodes(vec![group_info(&[("call-creator", PEER), ("media", "audio"),
            ("transaction-id", "1"), ("connected-limit", "0")], roster_nodes())]));
    reg(&mut cases, "invite_snapshot", "snapshot_creator_mismatch",
        &offer_mismatch_creator, json!({}),
        key_expect(parse_group_invite_snapshot(&offer_mismatch_creator.as_node_ref()),
            |u| opt_update_key(u, Some(&offer_mismatch_creator))));
    let offer_bad_nested = nd("offer", &[("call-id", "C1"), ("call-creator", CREATOR),
        ("group-jid", "bad")],
        C::Nodes(vec![group_info(&[("call-creator", "bad"), ("media", "audio"),
            ("transaction-id", "1"), ("connected-limit", "0")], roster_nodes())]));
    reg(&mut cases, "invite_snapshot", "snapshot_bad_nested_ignored",
        &offer_bad_nested, json!({}),
        key_expect(parse_group_invite_snapshot(&offer_bad_nested.as_node_ref()),
            |u| opt_update_key(u, Some(&offer_bad_nested))));

    let update = nd("group_update", &[("call-id", "C1"), ("call-creator", CREATOR)],
        C::Nodes(vec![full_group_info(),
            nd("av_upgrade", &[("av-upgradable", "1")], C::None), relay_node()]));
    reg(&mut cases, "group_update", "update_full", &update, json!({}),
        key_expect(parse_group_update(&update.as_node_ref()),
            |u| update_key(u, Some(&update))));
    let update_bare = nd("group_update", &[("call-id", "C1"), ("call-creator", CREATOR)], C::None);
    reg(&mut cases, "group_update", "update_missing_info", &update_bare, json!({}),
        key_expect(parse_group_update(&update_bare.as_node_ref()),
            |u| update_key(u, Some(&update_bare))));
    let update_no_txn = nd("group_update", &[("call-id", "C1"), ("call-creator", CREATOR)],
        C::Nodes(vec![group_info(&[("media", "audio"), ("connected-limit", "0")],
            roster_nodes())]));
    reg(&mut cases, "group_update", "update_missing_txn", &update_no_txn, json!({}),
        key_expect(parse_group_update(&update_no_txn.as_node_ref()),
            |u| update_key(u, Some(&update_no_txn))));
    let update_bad_txn = nd("group_update", &[("call-id", "C1"), ("call-creator", CREATOR)],
        C::Nodes(vec![group_info(&[("media", "audio"), ("transaction-id", "x"),
            ("connected-limit", "0")], roster_nodes())]));
    reg(&mut cases, "group_update", "update_bad_txn", &update_bad_txn, json!({}),
        key_expect(parse_group_update(&update_bad_txn.as_node_ref()),
            |u| update_key(u, Some(&update_bad_txn))));
    let update_no_media = nd("group_update", &[("call-id", "C1"), ("call-creator", CREATOR)],
        C::Nodes(vec![group_info(&[("transaction-id", "1"), ("connected-limit", "0")],
            roster_nodes())]));
    reg(&mut cases, "group_update", "update_missing_media", &update_no_media, json!({}),
        key_expect(parse_group_update(&update_no_media.as_node_ref()),
            |u| update_key(u, Some(&update_no_media))));
    let update_bad_user = nd("group_update", &[("call-id", "C1"), ("call-creator", CREATOR)],
        C::Nodes(vec![group_info(&[("media", "audio"), ("transaction-id", "1"),
            ("connected-limit", "0")],
            vec![nd("user", &[("state", "connected")], C::None)])]));
    reg(&mut cases, "group_update", "update_user_no_jid", &update_bad_user, json!({}),
        key_expect(parse_group_update(&update_bad_user.as_node_ref()),
            |u| update_key(u, Some(&update_bad_user))));
    let update_bad_pid = nd("group_update", &[("call-id", "C1"), ("call-creator", CREATOR)],
        C::Nodes(vec![group_info(&[("media", "audio"), ("transaction-id", "1"),
            ("connected-limit", "0")],
            vec![user_node(PEER, &[], vec![device_node(PEER, &[("pid", "x")], None)])])]));
    reg(&mut cases, "group_update", "update_device_bad_pid", &update_bad_pid, json!({}),
        key_expect(parse_group_update(&update_bad_pid.as_node_ref()),
            |u| update_key(u, Some(&update_bad_pid))));
    let update_bad_capver = nd("group_update", &[("call-id", "C1"), ("call-creator", CREATOR)],
        C::Nodes(vec![group_info(&[("media", "audio"), ("transaction-id", "1"),
            ("connected-limit", "0")],
            vec![user_node(PEER, &[], vec![device_node(PEER, &[],
                Some(cap_node(Some("x"), vec![1])))])])]));
    reg(&mut cases, "group_update", "update_device_bad_capver", &update_bad_capver, json!({}),
        key_expect(parse_group_update(&update_bad_capver.as_node_ref()),
            |u| update_key(u, Some(&update_bad_capver))));
    let update_empty_state = nd("group_update", &[("call-id", "C1"), ("call-creator", CREATOR)],
        C::Nodes(vec![group_info(&[("media", "audio"), ("transaction-id", "1"),
            ("connected-limit", "0")],
            vec![user_node(PEER, &[("state", ""), ("type", "")],
                vec![device_node(PEER, &[], Some(nd("capability", &[("ver", "1")],
                    C::Str("not-bytes".into()))))])])]));
    reg(&mut cases, "group_update", "update_empty_state_cap_string",
        &update_empty_state, json!({}),
        key_expect(parse_group_update(&update_empty_state.as_node_ref()),
            |u| update_key(u, Some(&update_empty_state))));

    // initial ack envelope
    let ack_info = |extra: &[(&'static str, &str)]| {
        let mut attrs: Vec<(&'static str, &str)> = vec![
            ("call-id", "C1"), ("call-creator", CREATOR), ("media", "audio")];
        attrs.extend_from_slice(extra);
        group_info(&attrs, roster_nodes())
    };
    for (name, error) in [("ack_no_error", None), ("ack_error_0", Some("0")),
                          ("ack_error_empty", Some("")), ("ack_error_207", Some("207")),
                          ("ack_error_427", Some("427"))] {
        let mut attrs: Vec<(&'static str, &str)> = vec![("class", "call"), ("type", "offer")];
        if let Some(e) = error { attrs.push(("error", e)); }
        let ack = nd("ack", &attrs, C::Nodes(vec![ack_info(&[]), relay_node()]));
        reg(&mut cases, "initial_ack", name, &ack, json!({}),
            key_expect(parse_initial_group_call_ack(&ack.as_node_ref()),
                |u| opt_update_key(u, Some(&ack))));
    }
    let ack_no_info = nd("ack", &[("class", "call")], C::None);
    reg(&mut cases, "initial_ack", "ack_no_info", &ack_no_info, json!({}),
        key_expect(parse_initial_group_call_ack(&ack_no_info.as_node_ref()),
            |u| opt_update_key(u, Some(&ack_no_info))));
    let ack_bad_txn = nd("ack", &[], C::Nodes(vec![ack_info(&[("transaction-id", "x")])]));
    reg(&mut cases, "initial_ack", "ack_bad_txn", &ack_bad_txn, json!({}),
        key_expect(parse_initial_group_call_ack(&ack_bad_txn.as_node_ref()),
            |u| opt_update_key(u, Some(&ack_bad_txn))));
    let ack_wrong_tag = nd("offer", &[], C::Nodes(vec![ack_info(&[])]));
    reg(&mut cases, "initial_ack", "ack_wrong_tag", &ack_wrong_tag, json!({}),
        key_expect(parse_initial_group_call_ack(&ack_wrong_tag.as_node_ref()),
            |u| opt_update_key(u, Some(&ack_wrong_tag))));

    // relay edge cases through group_update
    let mut relay_case = |cases: &mut Vec<Value>, name: &str, relay: Node| {
        let node = nd("group_update", &[("call-id", "C1"), ("call-creator", CREATOR)],
            C::Nodes(vec![full_group_info(), relay]));
        reg(cases, "group_update", name, &node, json!({}),
            key_expect(parse_group_update(&node.as_node_ref()),
                |u| update_key(u, Some(&node))));
    };
    relay_case(&mut cases, "relay_missing_uuid",
        nd("relay", &[("participant_uuid", "p1")], C::None));
    relay_case(&mut cases, "relay_token_edges",
        nd("relay", &[("uuid", "u"), ("participant_uuid", "p")], C::Nodes(vec![
            nd("token", &[("id", "64")], C::Bytes(vec![9])),
            nd("token", &[("id", "63")], C::Bytes(vec![8])),
            nd("token", &[("id", "bad")], C::Bytes(vec![7])),
            nd("token", &[("id", "0")], C::Str("skip".into())),
            nd("auth_token", &[("id", "-1")], C::Bytes(vec![6])),
        ])));
    relay_case(&mut cases, "relay_endpoint_bad_token",
        nd("relay", &[("uuid", "u"), ("participant_uuid", "p")], C::Nodes(vec![
            nd("te2", &[("relay_id", "1"), ("token_id", "x"), ("xtoken_id", "3"),
                ("relay_name", "r")], C::Bytes(vec![0; 6])),
        ])));
    relay_case(&mut cases, "relay_endpoint_no_token",
        nd("relay", &[("uuid", "u"), ("participant_uuid", "p")], C::Nodes(vec![
            nd("te2", &[("relay_id", "1"), ("relay_name", "r")], C::Bytes(vec![0; 6])),
        ])));
    relay_case(&mut cases, "relay_endpoint_short_addr",
        nd("relay", &[("uuid", "u"), ("participant_uuid", "p")], C::Nodes(vec![
            nd("te2", &[("relay_id", "1"), ("token_id", "0"), ("relay_name", "r")],
                C::Bytes(vec![1, 2, 3])),
        ])));

    // enc rekey parse
    let rekey_node = |attrs: &[(&'static str, &str)], kids: Vec<Node>| {
        let mut full: Vec<(&'static str, &str)> = vec![
            ("call-id", "C1"), ("call-creator", CREATOR), ("transaction-id", "5")];
        full.extend_from_slice(attrs);
        nd("enc_rekey", &full, C::Nodes(kids))
    };
    let encopt = nd("encopt", &[("keygen", "2")], C::None);
    let enc = nd("enc", &[("v", "2"), ("type", "msg"), ("count", "1")],
        C::Bytes(vec![0xaa, 0xbb]));
    let mut rekey_case = |cases: &mut Vec<Value>, name: &str, node: Node| {
        reg(cases, "enc_rekey", name, &node, json!({}),
            key_expect(parse_group_enc_rekey(&node.as_node_ref()), rekey_key));
    };
    rekey_case(&mut cases, "rekey_plain", rekey_node(&[], vec![encopt.clone(), enc.clone()]));
    rekey_case(&mut cases, "rekey_wrong_tag", nd("offer", &[], C::None));
    rekey_case(&mut cases, "rekey_no_encopt", rekey_node(&[], vec![enc.clone()]));
    rekey_case(&mut cases, "rekey_no_enc", rekey_node(&[], vec![encopt.clone()]));
    rekey_case(&mut cases, "rekey_bad_keygen", rekey_node(&[], vec![
        nd("encopt", &[("keygen", "1")], C::None), enc.clone()]));
    rekey_case(&mut cases, "rekey_bad_version", rekey_node(&[], vec![
        encopt.clone(), nd("enc", &[("v", "3"), ("type", "msg")], C::Bytes(vec![1]))]));
    rekey_case(&mut cases, "rekey_bad_type", rekey_node(&[], vec![
        encopt.clone(), nd("enc", &[("v", "2"), ("type", "skmsg")], C::Bytes(vec![1]))]));
    rekey_case(&mut cases, "rekey_empty_ciphertext", rekey_node(&[], vec![
        encopt.clone(), nd("enc", &[("v", "2"), ("type", "pkmsg")], C::Bytes(vec![]))]));
    rekey_case(&mut cases, "rekey_string_ciphertext", rekey_node(&[], vec![
        encopt.clone(), nd("enc", &[("v", "2"), ("type", "msg")], C::Str("x".into()))]));
    rekey_case(&mut cases, "rekey_bad_count_lenient", rekey_node(&[], vec![
        encopt.clone(), nd("enc", &[("v", "2"), ("type", "msg"), ("count", "x")],
            C::Bytes(vec![1]))]));
    rekey_case(&mut cases, "rekey_no_txn", nd("enc_rekey",
        &[("call-id", "C1"), ("call-creator", CREATOR)],
        C::Nodes(vec![encopt.clone(), enc.clone()])));
    rekey_case(&mut cases, "rekey_extra_attr_ok", rekey_node(&[("extra", "1")],
        vec![encopt, enc]));

    // call link acks
    let ack_node = |ty: &'static str, error: Option<&str>, kids: Vec<Node>| {
        let mut attrs: Vec<(&'static str, &str)> = vec![("class", "call"), ("type", ty)];
        if let Some(e) = error { attrs.push(("error", e)); }
        nd("ack", &attrs, C::Nodes(kids))
    };
    let create_ack = ack_node("link_create", None, vec![
        nd("link_create", &[("token", "tok123"), ("media", "video")], C::None)]);
    reg(&mut cases, "link_create_ack", "create_ack", &create_ack, json!({}),
        key_expect(parse_call_link_create_ack(&create_ack.as_node_ref()), link_key));
    let create_bad_media = ack_node("link_create", None, vec![
        nd("link_create", &[("token", "tok"), ("media", "voice")], C::None)]);
    reg(&mut cases, "link_create_ack", "create_ack_bad_media", &create_bad_media, json!({}),
        key_expect(parse_call_link_create_ack(&create_bad_media.as_node_ref()), link_key));
    let create_no_payload = ack_node("link_create", None, vec![]);
    reg(&mut cases, "link_create_ack", "create_ack_no_payload", &create_no_payload, json!({}),
        key_expect(parse_call_link_create_ack(&create_no_payload.as_node_ref()), link_key));
    let create_rejected = ack_node("link_create", Some("401"), vec![
        nd("link_create", &[("token", "tok"), ("media", "audio")], C::None)]);
    reg(&mut cases, "link_create_ack", "create_ack_rejected", &create_rejected, json!({}),
        key_expect(parse_call_link_create_ack(&create_rejected.as_node_ref()), link_key));
    let create_wrong = nd("ack", &[("class", "call"), ("type", "link_query")],
        C::Nodes(vec![nd("link_create", &[("token", "t"), ("media", "audio")], C::None)]));
    reg(&mut cases, "link_create_ack", "create_ack_wrong_type", &create_wrong, json!({}),
        key_expect(parse_call_link_create_ack(&create_wrong.as_node_ref()), link_key));

    let query_ack = ack_node("link_query", None, vec![
        nd("link_query", &[("token", "tok123"), ("media", "audio"),
            ("link_creator", CREATOR), ("link_creator_pn", CREATOR)],
            C::Nodes(vec![nd("waiting_room", &[("enabled", "1"), ("is_admin", "1")], C::None)]))]);
    reg(&mut cases, "link_query_ack", "query_ack", &query_ack, json!({}),
        key_expect(parse_call_link_query_ack(&query_ack.as_node_ref()), preview_key));
    let query_bare = ack_node("link_query", None, vec![
        nd("link_query", &[("token", "tok"), ("media", "video"),
            ("link_creator", CREATOR)], C::None)]);
    reg(&mut cases, "link_query_ack", "query_ack_bare", &query_bare, json!({}),
        key_expect(parse_call_link_query_ack(&query_bare.as_node_ref()), preview_key));

    // link join ack
    let mut join_case = |cases: &mut Vec<Value>, name: &str, node: Node, token: &str| {
        reg(cases, "link_join_ack", name, &node, json!({"requested_token": token}),
            key_expect(parse_call_link_join_ack(&node.as_node_ref(), token),
                |j| join_key(j, Some(&node))));
    };
    join_case(&mut cases, "join_waiting_only",
        ack_node("link_join", None, vec![waiting_room_node(&[], waiting_users())]), "tok123");
    join_case(&mut cases, "join_group_only",
        ack_node("link_join", None, vec![ack_info(&[])]), "tok123");
    join_case(&mut cases, "join_both",
        ack_node("link_join", None, vec![
            waiting_room_node(&[("media", "audio")], waiting_users()), ack_info(&[])]),
        "tok123");
    join_case(&mut cases, "join_neither", ack_node("link_join", None, vec![]), "tok123");
    join_case(&mut cases, "join_token_mismatch",
        ack_node("link_join", None, vec![waiting_room_node(&[], waiting_users())]), "other");
    join_case(&mut cases, "join_empty_requested",
        ack_node("link_join", None, vec![waiting_room_node(&[], waiting_users())]), "");
    let disabled = nd("waiting_room", &[("call-id", "C1"), ("call-creator", CREATOR),
        ("token", "tok123"), ("media", "video")], C::Nodes(waiting_users()));
    join_case(&mut cases, "join_waiting_disabled",
        ack_node("link_join", None, vec![disabled]), "tok123");
    join_case(&mut cases, "join_media_mismatch",
        ack_node("link_join", None, vec![
            waiting_room_node(&[], waiting_users()), ack_info(&[])]), "tok123");
    let other_info = group_info(&[("call-id", "C2"), ("call-creator", CREATOR),
        ("media", "video")], roster_nodes());
    join_case(&mut cases, "join_identity_mismatch",
        ack_node("link_join", None, vec![
            waiting_room_node(&[], waiting_users()), other_info]), "tok123");
    let bad_media_info = group_info(&[("call-id", "C1"), ("call-creator", CREATOR),
        ("media", "voice")], roster_nodes());
    join_case(&mut cases, "join_group_bad_media",
        ack_node("link_join", None, vec![bad_media_info]), "tok123");
    join_case(&mut cases, "join_error_207",
        ack_node("link_join", Some("207"), vec![ack_info(&[])]), "tok123");

    let mut join_id_case = |cases: &mut Vec<Value>, name: &str, node: Node| {
        reg(cases, "link_join_call_id", name, &node, json!({}),
            key_expect(parse_call_link_join_call_id(&node.as_node_ref()),
                |s: &String| s.clone()));
    };
    join_id_case(&mut cases, "join_id_both",
        ack_node("link_join", None, vec![waiting_room_node(&[], vec![]), ack_info(&[])]));
    join_id_case(&mut cases, "join_id_waiting",
        ack_node("link_join", None, vec![waiting_room_node(&[], vec![])]));
    join_id_case(&mut cases, "join_id_group",
        ack_node("link_join", None, vec![ack_info(&[])]));
    join_id_case(&mut cases, "join_id_neither", ack_node("link_join", None, vec![]));
    join_id_case(&mut cases, "join_id_mismatch",
        ack_node("link_join", None, vec![waiting_room_node(&[], vec![]),
            group_info(&[("call-id", "C2"), ("call-creator", CREATOR), ("media", "audio")],
                roster_nodes())]));

    // waiting room update + ack validators
    let wr_update = nd("waiting_room_update",
        &[("call-id", "C1"), ("call-creator", CREATOR)],
        C::Nodes(vec![waiting_room_node(&[], waiting_users())]));
    reg(&mut cases, "waiting_room_update", "wr_update", &wr_update, json!({}),
        key_expect(parse_waiting_room_update(&wr_update.as_node_ref()), waiting_room_key));
    let wr_mismatch = nd("waiting_room_update",
        &[("call-id", "C2"), ("call-creator", CREATOR)],
        C::Nodes(vec![waiting_room_node(&[], waiting_users())]));
    reg(&mut cases, "waiting_room_update", "wr_update_mismatch", &wr_mismatch, json!({}),
        key_expect(parse_waiting_room_update(&wr_mismatch.as_node_ref()), waiting_room_key));
    let wr_missing = nd("waiting_room_update",
        &[("call-id", "C1"), ("call-creator", CREATOR)], C::None);
    reg(&mut cases, "waiting_room_update", "wr_update_missing", &wr_missing, json!({}),
        key_expect(parse_waiting_room_update(&wr_missing.as_node_ref()), waiting_room_key));
    let wr_wrong_tag = nd("waiting_room", &[("call-id", "C1")], C::None);
    reg(&mut cases, "waiting_room_update", "wr_update_wrong_tag", &wr_wrong_tag, json!({}),
        key_expect(parse_waiting_room_update(&wr_wrong_tag.as_node_ref()), waiting_room_key));
    let many_users: Vec<Node> = (0..129).map(|_| {
        nd("user", &[("jid", PEER), ("state", "waiting")], C::None)
    }).collect();
    let wr_limit = nd("waiting_room_update",
        &[("call-id", "C1"), ("call-creator", CREATOR)],
        C::Nodes(vec![waiting_room_node(&[], many_users)]));
    reg(&mut cases, "waiting_room_update", "wr_user_limit", &wr_limit, json!({}),
        key_expect(parse_waiting_room_update(&wr_limit.as_node_ref()), waiting_room_key));
    let huge_state = "x".repeat(1_100_000);
    let wr_bytes = nd("waiting_room_update",
        &[("call-id", "C1"), ("call-creator", CREATOR)],
        C::Nodes(vec![waiting_room_node(&[], vec![
            nd("user", &[("jid", PEER), ("state", huge_state.as_str())], C::None)])]));
    reg(&mut cases, "waiting_room_update", "wr_byte_limit", &wr_bytes, json!({}),
        key_expect(parse_waiting_room_update(&wr_bytes.as_node_ref()), waiting_room_key));

    for (kind, ty) in [("wr_toggle_ack", "waiting_room_toggle"),
                       ("wr_admit_ack", "waiting_room_admit"),
                       ("wr_deny_ack", "waiting_room_deny")] {
        let ok = ack_node(ty, None, vec![]);
        let expect = match ty {
            "waiting_room_toggle" => key_expect(
                parse_waiting_room_toggle_ack(&ok.as_node_ref()), |_| "true".into()),
            "waiting_room_admit" => key_expect(
                parse_waiting_room_admit_ack(&ok.as_node_ref()), |_| "true".into()),
            _ => key_expect(parse_waiting_room_deny_ack(&ok.as_node_ref()), |_| "true".into()),
        };
        reg(&mut cases, kind, &format!("{kind}_ok"), &ok, json!({}), expect);
        let rejected = ack_node(ty, Some("403"), vec![]);
        let expect = match ty {
            "waiting_room_toggle" => key_expect(
                parse_waiting_room_toggle_ack(&rejected.as_node_ref()), |_| "true".into()),
            "waiting_room_admit" => key_expect(
                parse_waiting_room_admit_ack(&rejected.as_node_ref()), |_| "true".into()),
            _ => key_expect(parse_waiting_room_deny_ack(&rejected.as_node_ref()),
                |_| "true".into()),
        };
        reg(&mut cases, kind, &format!("{kind}_rejected"), &rejected, json!({}), expect);
    }

    // raise hand / screen share
    let raise = |state: Option<&str>, action: &str| {
        let kids = match state {
            Some(s) => vec![nd("raise_hand", &[("raise-hand-state", s)], C::None)],
            None => vec![],
        };
        nd("user_action", &[("call-id", "C1"), ("call-creator", CREATOR),
            ("action", action)], C::Nodes(kids))
    };
    for (name, node) in [
        ("raise_up", raise(Some("1"), "raise_hand")),
        ("raise_down", raise(Some("0"), "raise_hand")),
        ("raise_bad_state", raise(Some("2"), "raise_hand")),
        ("raise_missing_child", raise(None, "raise_hand")),
        ("raise_bad_action", raise(Some("1"), "wave")),
    ] {
        reg(&mut cases, "raise_hand", name, &node, json!({}),
            key_expect(parse_raise_hand(&node.as_node_ref()), |b| b.to_string()));
    }
    let screen = |attrs: &[(&'static str, &str)]| {
        let mut full: Vec<(&'static str, &str)> =
            vec![("call-id", "C1"), ("call-creator", CREATOR)];
        full.extend_from_slice(attrs);
        nd("screen_share", &full, C::None)
    };
    for (name, node) in [
        ("screen_started", screen(&[("screenshare_state", "1"), ("version", "2"),
            ("screen_share_id", "7")])),
        ("screen_stopped", screen(&[("screenshare_state", "2"), ("version", "3")])),
        ("screen_bad_state", screen(&[("screenshare_state", "3"), ("version", "2")])),
        ("screen_state_huge", screen(&[("screenshare_state", "4294967295"), ("version", "2")])),
        ("screen_no_version", screen(&[("screenshare_state", "1")])),
    ] {
        reg(&mut cases, "screen_share", name, &node, json!({}),
            key_expect(parse_screen_share(&node.as_node_ref()), screen_share_key));
    }

    // control ack
    let original = nd("call", &[("from", PEER), ("id", "S1"), ("participant", CREATOR),
        ("recipient", PEER)], C::None);
    let got = build_call_control_ack(&original.as_node_ref(), "group_update");
    reg(&mut cases, "control_ack", "control_ack", &original,
        json!({"action_type": "group_update"}),
        json!({"ok": true, "node": got.as_ref().map(node_json)}));
    let got = build_call_control_ack(&original.as_node_ref(), "");
    reg(&mut cases, "control_ack", "control_ack_empty_type", &original,
        json!({"action_type": ""}),
        json!({"ok": true, "node": got.as_ref().map(node_json)}));

    // integration through parse_call_stanza
    let wrap = |child: Node, with_t: bool| {
        if with_t {
            nd("call", &[("from", PEER), ("id", "S1"), ("t", "1700000000")],
                C::Nodes(vec![child]))
        } else {
            nd("call", &[("from", PEER), ("id", "S1")], C::Nodes(vec![child]))
        }
    };
    let mut integration = |cases: &mut Vec<Value>, name: &str, node: Node| {
        let expect = match parse_call_stanza(&node.as_node_ref()) {
            Ok(Some(call)) => json!({"ok": true, "key": incoming_key(&call, Some(&node))}),
            Ok(None) => json!({"ok": true, "key": "null"}),
            Err(e) => {
                json!({"ok": false, "error": crate::callparse::err_json(&e)})
            }
        };
        reg(cases, "integration", name, &node, json!({}), expect);
    };
    integration(&mut cases, "int_group_update", wrap(
        nd("group_update", &[("call-id", "C1"), ("call-creator", CREATOR)],
            C::Nodes(vec![full_group_info(), relay_node()])), true));
    integration(&mut cases, "int_enc_rekey_no_t", wrap(
        nd("enc_rekey", &[("call-id", "C1"), ("call-creator", CREATOR),
            ("transaction-id", "5")],
            C::Nodes(vec![nd("encopt", &[("keygen", "2")], C::None),
                nd("enc", &[("v", "2"), ("type", "msg")], C::Bytes(vec![1]))])), false));
    integration(&mut cases, "int_waiting_room", wrap(
        nd("waiting_room_update", &[("call-id", "C1"), ("call-creator", CREATOR)],
            C::Nodes(vec![waiting_room_node(&[], waiting_users())])), true));
    integration(&mut cases, "int_raise_hand", wrap(raise(Some("1"), "raise_hand"), true));
    integration(&mut cases, "int_screen_share", wrap(
        screen(&[("screenshare_state", "1"), ("version", "2")]), true));
    integration(&mut cases, "int_offer_snapshot", wrap(
        nd("offer", &[("call-id", "C1"), ("call-creator", CREATOR)],
            C::Nodes(vec![full_group_info()])), true));
    integration(&mut cases, "int_group_update_bad", wrap(
        nd("group_update", &[("call-id", "C1"), ("call-creator", CREATOR)], C::None), true));
    integration(&mut cases, "int_group_missing_call_id", wrap(
        nd("group_update", &[("call-creator", CREATOR)],
            C::Nodes(vec![full_group_info()])), true));
    integration(&mut cases, "int_offer_snapshot_bad", wrap(
        nd("offer", &[("call-id", "C1"), ("call-creator", CREATOR)],
            C::Nodes(vec![group_info(&[("media", "audio")], roster_nodes())])), true));

    write_fixture(dir, "groupparse.json", &json!({"cases": cases}));
}
