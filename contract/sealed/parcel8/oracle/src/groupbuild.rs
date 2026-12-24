use serde_json::{json, Value};
use wacore::send::{PrimaryDeviceIdentityPolicy, SenderIdentityRole};
use wacore::stanza::call::{OfferDeviceKey, CAPABILITY_OFFER, CAPABILITY_STANDARD_OPUS_OFFER};
use wacore::stanza::group_call::{
    build_active_group_accept, build_active_group_preaccept, build_call_link_create,
    build_call_link_join, build_call_link_join_with_capability, build_call_link_query,
    build_enc_rekey_receipt, build_enc_rekey_retry_receipt, build_group_enc_rekey,
    build_group_enc_rekey_for_role, build_group_invite_offer, build_initial_group_offer,
    build_raise_hand, build_screen_share, build_waiting_room_admit, build_waiting_room_deny,
    build_waiting_room_heartbeat, build_waiting_room_toggle, GroupCallBuildError,
    GroupEncRekeyParams, GroupInviteOfferParams, InitialGroupOfferParams,
};
use wacore::types::group_call::{
    group_call_min_remote_participants, CallLink,
    CallLinkMedia, GroupCallDevice, GroupCallEncRekey, GroupCallParticipant, ScreenShare,
    ScreenShareState, GROUP_CALL_MAX_PARTICIPANTS, GROUP_CALL_MAX_REMOTE_PARTICIPANTS,
};
use wacore_binary::{Jid, Node};

use crate::common::{hex, jid, node_json, unhex, write_fixture};

const CREATOR: &str = "15557654321@s.whatsapp.net";
const PEER: &str = "15551234567@s.whatsapp.net";
const PEER2: &str = "15559876543@s.whatsapp.net";
const GROUP: &str = "120363000000000001@g.us";

fn err_json(e: &GroupCallBuildError) -> Value {
    let code = match e {
        GroupCallBuildError::MissingCallId => "MissingCallId",
        GroupCallBuildError::MissingStanzaId => "MissingStanzaId",
        GroupCallBuildError::MissingCreator => "MissingCreator",
        GroupCallBuildError::GroupOfferNeedsRemote => "GroupOfferNeedsRemote",
        GroupCallBuildError::OfferNeedsTwoRemotes => "OfferNeedsTwoRemotes",
        GroupCallBuildError::TooManyParticipants { .. } => "TooManyParticipants",
        GroupCallBuildError::InvalidAudioRate => "InvalidAudioRate",
        GroupCallBuildError::InvalidGroupJid => "InvalidGroupJid",
        GroupCallBuildError::MissingInviteTarget => "MissingInviteTarget",
        GroupCallBuildError::MissingInviteDevices => "MissingInviteDevices",
        GroupCallBuildError::MissingInviteRoster => "MissingInviteRoster",
        GroupCallBuildError::InvalidOrientation => "InvalidOrientation",
        GroupCallBuildError::MissingParticipantJid { .. } => "MissingParticipantJid",
        GroupCallBuildError::MissingParticipantDevices { .. } => "MissingParticipantDevices",
        GroupCallBuildError::MissingParticipantDeviceJid { .. } => "MissingParticipantDeviceJid",
        GroupCallBuildError::DeviceIdentity(_) => "DeviceIdentity",
        GroupCallBuildError::MissingTransactionId => "MissingTransactionId",
        GroupCallBuildError::EpochTargetMismatch => "EpochTargetMismatch",
        GroupCallBuildError::EmptyEpochCiphertext => "EmptyEpochCiphertext",
        GroupCallBuildError::UnsupportedEpochEncryption => "UnsupportedEpochEncryption",
        GroupCallBuildError::MissingDeviceIdentity => "MissingDeviceIdentity",
        GroupCallBuildError::MissingLinkToken => "MissingLinkToken",
        GroupCallBuildError::MissingLinkCapability => "MissingLinkCapability",
        GroupCallBuildError::MissingRequestId => "MissingRequestId",
        GroupCallBuildError::MissingWaitingRoomUser => "MissingWaitingRoomUser",
        GroupCallBuildError::MissingRaiseHandTarget => "MissingRaiseHandTarget",
        GroupCallBuildError::MissingScreenShareTarget => "MissingScreenShareTarget",
        _ => "Unknown",
    };
    json!({"code": code, "message": e.to_string(), "debug": format!("{e:?}")})
}

fn expect_of(r: Result<Node, GroupCallBuildError>) -> Value {
    match r {
        Ok(node) => json!({"ok": true, "node": node_json(&node)}),
        Err(e) => json!({"ok": false, "error": err_json(&e)}),
    }
}

fn device(j: &str, capability: Option<(u32, Vec<u8>)>) -> GroupCallDevice {
    let d = GroupCallDevice::new(jid(j));
    match capability {
        Some((v, blob)) => d.with_capability(v, blob),
        None => d,
    }
}

fn participant(j: &str, state: Option<&str>, devices: Vec<GroupCallDevice>) -> GroupCallParticipant {
    let mut p = GroupCallParticipant::new(jid(j), devices);
    p.state = state.map(|s| s.to_string());
    p
}

fn participant_json(p: &GroupCallParticipant) -> Value {
    json!({
        "jid": p.jid.to_string(),
        "pn": p.pn.as_ref().map(|j| j.to_string()),
        "state": p.state,
        "participant_type": p.participant_type,
        "error": p.error,
        "devices": p.devices.iter().map(|d| json!({
            "jid": d.jid.to_string(),
            "platform": d.platform,
            "pid": d.pid,
            "capability_version": d.capability_version,
            "capability": hex(d.capability()),
        })).collect::<Vec<_>>(),
    })
}

fn roster() -> Vec<GroupCallParticipant> {
    vec![
        participant(CREATOR, Some("connected"),
            vec![device("15557654321:3@s.whatsapp.net", Some((1, CAPABILITY_OFFER.to_vec())))]),
        participant(PEER, None,
            vec![device(PEER, Some((1, CAPABILITY_STANDARD_OPUS_OFFER.to_vec())))]),
        participant(PEER2, Some("invited"), vec![device(PEER2, None)]),
    ]
}

pub fn gen(dir: &std::path::Path, checks: &mut crate::common::Checks) {
    let mut cases: Vec<Value> = Vec::new();
    let mut reg = |cases: &mut Vec<Value>, kind: &str, name: &str, input: Value, expect: Value| {
        cases.push(json!({"id": format!("groupbuild.{name}"), "op": kind,
            "input": input, "expect": expect}));
        checks.reg(&format!("groupbuild.{kind}"), "groupbuild.json",
            Some(&format!("groupbuild.{name}")), "group call builder matches oracle");
    };

    // types and constants
    let seg = |s: &str| match CallLinkMedia::from_url_segment(s) {
        Some(m) => format!("{m:?}"),
        None => "null".into(),
    };
    // CallLink is non_exhaustive with no constructor; replica of url().
    let link_url = format!("https://call.whatsapp.com/{}/{}",
        CallLinkMedia::Audio.url_segment(), "tok123");
    let share = ScreenShare::new(ScreenShareState::Started, Some(7));
    let key = format!("{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}",
        GROUP_CALL_MAX_PARTICIPANTS, GROUP_CALL_MAX_REMOTE_PARTICIPANTS,
        group_call_min_remote_participants(true), group_call_min_remote_participants(false),
        seg("voice"), seg("video"), seg("audio"), seg("VOICE"), seg("Video"), seg(" voice"),
        seg(""), link_url, CallLinkMedia::Video.url_segment(),
        format!("{:?}|{}|{:?}", share.state, share.version, share.screen_share_id),
        participant(PEER, Some("connected"), vec![]).is_connected());
    reg(&mut cases, "types", "types_table", json!({}), json!({"key": key}));

    // active preaccept / accept
    for (name, call_id, creator, req, video) in [
        ("preaccept_audio", "C1", CREATOR, "R1", false),
        ("preaccept_video", "C1", CREATOR, "R1", true),
        ("preaccept_no_call", "", CREATOR, "R1", false),
        ("preaccept_no_req", "C1", CREATOR, "", false),
        ("preaccept_no_creator", "C1", "s.whatsapp.net", "R1", false),
    ] {
        let expect = expect_of(build_active_group_preaccept(call_id, &jid(creator), req, video));
        reg(&mut cases, "active_preaccept", name,
            json!({"call_id": call_id, "call_creator": creator, "request_id": req, "video": video}),
            expect);
    }
    for (name, video) in [("accept_audio", false), ("accept_video", true)] {
        let expect = expect_of(build_active_group_accept("C1", &jid(CREATOR), "R1", video));
        reg(&mut cases, "active_accept", name,
            json!({"call_id": "C1", "call_creator": CREATOR, "request_id": "R1", "video": video}),
            expect);
    }

    // initial group offer
    let mut initial = |cases: &mut Vec<Value>, name: &str, group: Option<&str>,
                   parts: Vec<GroupCallParticipant>, rate: u32, video: bool| {
        let group_jid = group.map(jid);
        let expect = expect_of(build_initial_group_offer(&InitialGroupOfferParams {
            call_id: "C1", id: "S1", call_creator: &jid(CREATOR),
            group_jid: group_jid.as_ref(), participants: &parts,
            audio_rate: rate, video,
        }));
        reg(cases, "initial_offer", name, json!({
            "call_id": "C1", "id": "S1", "call_creator": CREATOR, "group_jid": group,
            "participants": parts.iter().map(participant_json).collect::<Vec<_>>(),
            "audio_rate": rate, "video": video,
        }), expect);
    };
    initial(&mut cases, "initial_adhoc_audio", None, roster(), 16000, false);
    initial(&mut cases, "initial_adhoc_video", None, roster(), 8000, true);
    initial(&mut cases, "initial_group_bound", Some(GROUP), roster()[..2].to_vec(), 16000, false);
    initial(&mut cases, "initial_group_bound_one", Some(GROUP), roster()[..1].to_vec(), 16000, false);
    initial(&mut cases, "initial_adhoc_two", None, roster()[..2].to_vec(), 16000, false);
    initial(&mut cases, "initial_bad_group_server", Some(PEER), roster(), 16000, false);
    initial(&mut cases, "initial_zero_rate", None, roster(), 0, false);
    let many: Vec<GroupCallParticipant> = (0..33).map(|i| {
        participant(&format!("155500000{i:02}@s.whatsapp.net"), None,
            vec![device(&format!("155500000{i:02}@s.whatsapp.net"), None)])
    }).collect();
    initial(&mut cases, "initial_too_many", None, many, 16000, false);
    let max_ok: Vec<GroupCallParticipant> = (0..32).map(|i| {
        participant(&format!("155500000{i:02}@s.whatsapp.net"), None,
            vec![device(&format!("155500000{i:02}@s.whatsapp.net"), None)])
    }).collect();
    initial(&mut cases, "initial_max", Some(GROUP), max_ok, 16000, false);
    let mut bad = roster();
    bad[1].jid = Jid::default();
    initial(&mut cases, "initial_bad_participant", None, bad, 16000, false);
    let mut bad = roster();
    bad[2].devices = Vec::new();
    initial(&mut cases, "initial_no_devices", None, bad, 16000, false);
    let mut bad = roster();
    bad[0].devices[0].jid = Jid::default();
    initial(&mut cases, "initial_bad_device", None, bad, 16000, false);
    // capability upgrade only for creator devices, custom blob verbatim
    let custom = vec![
        participant(CREATOR, None, vec![
            device("15557654321:3@s.whatsapp.net", Some((1, vec![9, 9, 9]))),
            device("15557654321@s.whatsapp.net", Some((2, CAPABILITY_STANDARD_OPUS_OFFER.to_vec()))),
        ]),
        participant(PEER, None, vec![
            device(PEER, Some((1, CAPABILITY_OFFER.to_vec())))]),
        participant(PEER2, None, vec![device(PEER2, Some((0, vec![1])))]),
    ];
    initial(&mut cases, "initial_video_caps", None, custom, 16000, true);
    // device without capability version but with blob: built by hand
    let mut nover = roster();
    nover[1].devices[0].capability_version = None;
    initial(&mut cases, "initial_cap_no_version", None, nover, 16000, false);

    // group invite offer
    let mut invite = |cases: &mut Vec<Value>, name: &str, to: &str, targets: Vec<&str>,
                  parts: Vec<GroupCallParticipant>, video: bool, orient: u8| {
        let target_jids: Vec<Jid> = targets.iter().map(|t| jid(t)).collect();
        let expect = expect_of(build_group_invite_offer(&GroupInviteOfferParams {
            call_id: "C1", id: "S1", to: &jid(to), call_creator: &jid(CREATOR),
            target_devices: &target_jids, participants: &parts, video,
            device_orientation: orient,
        }));
        reg(cases, "invite_offer", name, json!({
            "call_id": "C1", "id": "S1", "to": to, "call_creator": CREATOR,
            "target_devices": targets,
            "participants": parts.iter().map(participant_json).collect::<Vec<_>>(),
            "video": video, "device_orientation": orient,
        }), expect);
    };
    invite(&mut cases, "invite_audio", PEER, vec!["15551234567:3@s.whatsapp.net"], roster(), false, 0);
    invite(&mut cases, "invite_video", PEER,
        vec!["15551234567:3@s.whatsapp.net", PEER], roster(), true, 2);
    invite(&mut cases, "invite_no_target", "s.whatsapp.net", vec![PEER], roster(), false, 0);
    invite(&mut cases, "invite_no_devices", PEER, vec![], roster(), false, 0);
    invite(&mut cases, "invite_no_roster", PEER, vec![PEER], vec![], false, 0);
    invite(&mut cases, "invite_bad_orient", PEER, vec![PEER], roster(), true, 4);
    invite(&mut cases, "invite_orient_3", PEER, vec![PEER], roster(), true, 3);

    // enc rekey
    let mut rekey = |cases: &mut Vec<Value>, name: &str, role: &str, txn: u32,
                 device_jid: &str, enc_type: &str, ciphertext: &str, identity: Option<&str>| {
        let key = OfferDeviceKey {
            device_jid: jid(device_jid), ciphertext: unhex(ciphertext),
            enc_type: enc_type.into(),
        };
        let identity_bytes = identity.map(unhex);
        let params = GroupEncRekeyParams {
            call_id: "C1", id: "S1", to: &jid(PEER), call_creator: &jid(CREATOR),
            transaction_id: txn, device_key: &key,
            device_identity: identity_bytes.as_deref(),
        };
        let expect = expect_of(match role {
            "companion" => build_group_enc_rekey(&params),
            "primary_omit" => build_group_enc_rekey_for_role(&params,
                SenderIdentityRole::MobilePrimary(PrimaryDeviceIdentityPolicy::Omit)),
            "primary_attach" => build_group_enc_rekey_for_role(&params,
                SenderIdentityRole::MobilePrimary(PrimaryDeviceIdentityPolicy::AttachWhenAvailable)),
            _ => build_group_enc_rekey_for_role(&params, SenderIdentityRole::Unknown),
        });
        reg(cases, "enc_rekey", name, json!({
            "call_id": "C1", "id": "S1", "to": PEER, "call_creator": CREATOR,
            "transaction_id": txn, "device_jid": device_jid, "ciphertext": ciphertext,
            "enc_type": enc_type, "device_identity": identity, "role": role,
        }), expect);
    };
    rekey(&mut cases, "rekey_msg", "companion", 5, PEER, "msg", "aabb", None);
    rekey(&mut cases, "rekey_pkmsg_identity", "companion", 5, PEER, "pkmsg", "aabb", Some("ccdd"));
    rekey(&mut cases, "rekey_pkmsg_no_identity", "companion", 5, PEER, "pkmsg", "aabb", None);
    rekey(&mut cases, "rekey_pkmsg_primary_omit", "primary_omit", 5, PEER, "pkmsg", "aabb", Some("ccdd"));
    rekey(&mut cases, "rekey_pkmsg_primary_attach_none", "primary_attach", 5, PEER, "pkmsg", "aabb", None);
    rekey(&mut cases, "rekey_msg_primary_attach", "primary_attach", 5, PEER, "msg", "aabb", Some("ccdd"));
    rekey(&mut cases, "rekey_unknown_role", "unknown", 0, PEER2, "bad", "", None);
    rekey(&mut cases, "rekey_zero_txn", "companion", 0, PEER, "msg", "aabb", None);
    rekey(&mut cases, "rekey_target_mismatch", "companion", 5, PEER2, "msg", "aabb", None);
    rekey(&mut cases, "rekey_empty_ciphertext", "companion", 5, PEER, "msg", "", None);
    rekey(&mut cases, "rekey_bad_type", "companion", 5, PEER, "skmsg", "aabb", None);
    rekey(&mut cases, "rekey_empty_identity", "companion", 5, PEER, "pkmsg", "aabb", Some(""));

    // rekey receipts
    let record = GroupCallEncRekey::builder()
        .call_id("C1".into()).call_creator(jid(CREATOR)).transaction_id(5)
        .key_generation(2).encryption_type("msg".into()).encryption_version(2)
        .ciphertext(vec![0xaa]).retry_count(2).build();
    let record_json = json!({"call_id": "C1", "call_creator": CREATOR, "transaction_id": 5,
        "key_generation": 2, "encryption_type": "msg", "encryption_version": 2,
        "ciphertext": "aa", "retry_count": 2});
    reg(&mut cases, "rekey_receipt", "rekey_receipt",
        json!({"to": PEER, "stanza_id": "S9", "rekey": record_json}),
        json!({"ok": true, "node": node_json(&build_enc_rekey_receipt(&jid(PEER), "S9", &record))}));
    reg(&mut cases, "rekey_retry_receipt", "rekey_retry_receipt",
        json!({"to": PEER, "stanza_id": "S9", "rekey": record_json, "registration_id": 305419896u32}),
        json!({"ok": true, "node": node_json(
            &build_enc_rekey_retry_receipt(&jid(PEER), "S9", &record, 305419896))}));
    let max_record = GroupCallEncRekey::builder()
        .call_id("C1".into()).call_creator(jid(CREATOR)).transaction_id(5)
        .key_generation(2).encryption_type("msg".into()).encryption_version(2)
        .ciphertext(vec![0xaa]).retry_count(u32::MAX).build();
    let mut max_json = record_json.clone();
    max_json["retry_count"] = json!(u32::MAX);
    reg(&mut cases, "rekey_retry_receipt", "rekey_retry_max",
        json!({"to": PEER, "stanza_id": "S9", "rekey": max_json, "registration_id": 0u32}),
        json!({"ok": true, "node": node_json(
            &build_enc_rekey_retry_receipt(&jid(PEER), "S9", &max_record, 0))}));

    // call link builders
    for (name, media) in [("link_create_audio", CallLinkMedia::Audio),
                          ("link_create_video", CallLinkMedia::Video)] {
        reg(&mut cases, "link_create", name,
            json!({"media": media.as_str(), "request_id": "R1"}),
            expect_of(build_call_link_create(media, "R1")));
    }
    reg(&mut cases, "link_create", "link_create_no_req",
        json!({"media": "audio", "request_id": ""}),
        expect_of(build_call_link_create(CallLinkMedia::Audio, "")));
    for (name, token, media, req) in [
        ("link_query", "tok123", CallLinkMedia::Video, "R1"),
        ("link_query_space_token", " tok ", CallLinkMedia::Audio, "R1"),
        ("link_query_empty_token", "", CallLinkMedia::Audio, "R1"),
        ("link_query_blank_token", "  \t ", CallLinkMedia::Audio, "R1"),
        ("link_query_no_req", "tok", CallLinkMedia::Audio, ""),
    ] {
        reg(&mut cases, "link_query", name,
            json!({"token": token, "media": media.as_str(), "request_id": req}),
            expect_of(build_call_link_query(token, media, req)));
    }
    for (name, media) in [("link_join_audio", CallLinkMedia::Audio),
                          ("link_join_video", CallLinkMedia::Video)] {
        reg(&mut cases, "link_join", name,
            json!({"token": "tok123", "media": media.as_str(), "request_id": "R1"}),
            expect_of(build_call_link_join("tok123", media, "R1")));
    }
    reg(&mut cases, "link_join_cap", "link_join_custom_cap",
        json!({"token": "tok", "media": "video", "request_id": "R1", "capability": "0102"}),
        expect_of(build_call_link_join_with_capability("tok", CallLinkMedia::Video, "R1", &[1, 2])));
    reg(&mut cases, "link_join_cap", "link_join_empty_cap",
        json!({"token": "tok", "media": "audio", "request_id": "R1", "capability": ""}),
        expect_of(build_call_link_join_with_capability("tok", CallLinkMedia::Audio, "R1", &[])));
    reg(&mut cases, "link_join_cap", "link_join_blank_token_first",
        json!({"token": " ", "media": "audio", "request_id": "", "capability": ""}),
        expect_of(build_call_link_join_with_capability(" ", CallLinkMedia::Audio, "", &[])));

    // waiting room / raise hand / screen share builders
    for (name, enabled) in [("wr_toggle_on", true), ("wr_toggle_off", false)] {
        reg(&mut cases, "wr_toggle", name,
            json!({"call_id": "C1", "creator": CREATOR, "enabled": enabled, "request_id": "R1"}),
            expect_of(build_waiting_room_toggle("C1", &jid(CREATOR), enabled, "R1")));
    }
    reg(&mut cases, "wr_heartbeat", "wr_heartbeat",
        json!({"call_id": "C1", "creator": CREATOR, "request_id": "R1"}),
        expect_of(build_waiting_room_heartbeat("C1", &jid(CREATOR), "R1")));
    reg(&mut cases, "wr_admit", "wr_admit",
        json!({"call_id": "C1", "creator": CREATOR, "user": PEER, "request_id": "R1"}),
        expect_of(build_waiting_room_admit("C1", &jid(CREATOR), &jid(PEER), "R1")));
    reg(&mut cases, "wr_admit", "wr_admit_no_user",
        json!({"call_id": "C1", "creator": CREATOR, "user": "s.whatsapp.net", "request_id": "R1"}),
        expect_of(build_waiting_room_admit("C1", &jid(CREATOR), &jid("s.whatsapp.net"), "R1")));
    reg(&mut cases, "wr_deny", "wr_deny",
        json!({"call_id": "C1", "creator": CREATOR, "user": PEER, "request_id": "R1"}),
        expect_of(build_waiting_room_deny("C1", &jid(CREATOR), &jid(PEER), "R1")));
    for (name, raised) in [("raise_hand_up", true), ("raise_hand_down", false)] {
        reg(&mut cases, "raise_hand", name,
            json!({"call_id": "C1", "to": PEER, "creator": CREATOR,
                   "request_id": "R1", "raised": raised}),
            expect_of(build_raise_hand("C1", &jid(PEER), &jid(CREATOR), "R1", raised)));
    }
    reg(&mut cases, "raise_hand", "raise_hand_no_target",
        json!({"call_id": "C1", "to": "s.whatsapp.net", "creator": CREATOR,
               "request_id": "R1", "raised": true}),
        expect_of(build_raise_hand("C1", &jid("s.whatsapp.net"), &jid(CREATOR), "R1", true)));
    for (name, state, share_id) in [
        ("screen_started", ScreenShareState::Started, Some(7u32)),
        ("screen_stopped", ScreenShareState::Stopped, None),
        ("screen_zero_id", ScreenShareState::Started, Some(0u32)),
    ] {
        reg(&mut cases, "screen_share", name,
            json!({"call_id": "C1", "to": PEER, "creator": CREATOR, "request_id": "R1",
                   "state": format!("{state:?}"), "screen_share_id": share_id}),
            expect_of(build_screen_share("C1", &jid(PEER), &jid(CREATOR), "R1", state, share_id)));
    }
    reg(&mut cases, "screen_share", "screen_no_target",
        json!({"call_id": "C1", "to": "s.whatsapp.net", "creator": CREATOR,
               "request_id": "R1", "state": "Started", "screen_share_id": Value::Null}),
        expect_of(build_screen_share("C1", &jid("s.whatsapp.net"), &jid(CREATOR), "R1",
            ScreenShareState::Started, None)));

    write_fixture(dir, "groupbuild.json", &json!({"cases": cases}));
}
