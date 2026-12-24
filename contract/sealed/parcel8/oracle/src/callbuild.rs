use serde_json::{json, Value};
use wacore::stanza::call::{
    build_accept, build_heartbeat, build_mute_v2, build_offer, build_preaccept,
    build_preaccept_with_capability, build_reject, build_relay_latency, build_relay_latency_report,
    build_terminate, build_transport, build_video_state, capability_bit, encode_latency,
    elsewhere_outcome, mlow_after_peer_capability, standard_opus_voip_settings, AcceptParams,
    CapabilityBit, OfferDeviceKey, OfferParams, RelayLatencyParams, RelayLatencyReportParams,
    TerminateParams, TransportParams, VideoStateParams, CAPABILITY_INDEX_MLOW_V1, CAPABILITY_OFFER,
    CAPABILITY_PREACCEPT, CAPABILITY_STANDARD_OPUS_OFFER, CAPABILITY_STANDARD_OPUS_PREACCEPT,
    CAPABILITY_STANDARD_OPUS_VIDEO_OFFER, CAPABILITY_VIDEO_OFFER, DEFAULT_AUDIO_RATES,
    REJECT_REASON_BUSY, REJECT_REASON_ENC, TERMINATE_REASON_ACCEPTED_ELSEWHERE,
    TERMINATE_REASON_GROUP_CALL_ENDED, TERMINATE_REASON_REJECTED_ELSEWHERE, TERMINATE_REASON_TIMEOUT,
};
use wacore::types::call::VideoState;
use wacore::types::relay_latency::{PackedRelayLatency, RelayLatencyEntry, RelayLatencyKind};
use wacore_binary::Jid;

use crate::common::{hex, jid, node_json, opt_str, unhex, write_fixture};

const PEER: &str = "15551234567@s.whatsapp.net";
const CREATOR: &str = "15557654321@s.whatsapp.net";
const DEVICE: &str = "15551234567:3@s.whatsapp.net";
const LID: &str = "123456789012345@lid";

fn bit_name(b: CapabilityBit) -> &'static str {
    match b {
        CapabilityBit::Set => "Set",
        CapabilityBit::Clear => "Clear",
        CapabilityBit::Unknown => "Unknown",
    }
}

fn opt_hex(v: &Option<Vec<u8>>) -> Value {
    match v {
        Some(b) => json!(hex(b)),
        None => Value::Null,
    }
}

pub fn gen(dir: &std::path::Path, checks: &mut crate::common::Checks) {
    let mut cases: Vec<Value> = Vec::new();
    let peer = jid(PEER);
    let creator = jid(CREATOR);

    // constants table
    cases.push(json!({
        "id": "call.constants", "op": "constants",
        "expect": {"key": format!(
            "{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}",
            hex(&CAPABILITY_OFFER), hex(&CAPABILITY_PREACCEPT), hex(&CAPABILITY_VIDEO_OFFER),
            hex(&CAPABILITY_STANDARD_OPUS_OFFER), hex(&CAPABILITY_STANDARD_OPUS_PREACCEPT),
            hex(&CAPABILITY_STANDARD_OPUS_VIDEO_OFFER), CAPABILITY_INDEX_MLOW_V1,
            DEFAULT_AUDIO_RATES.join(","),
            TERMINATE_REASON_ACCEPTED_ELSEWHERE, TERMINATE_REASON_REJECTED_ELSEWHERE,
            TERMINATE_REASON_TIMEOUT, TERMINATE_REASON_GROUP_CALL_ENDED,
            REJECT_REASON_BUSY, REJECT_REASON_ENC,
        )},
    }));
    checks.reg("call.constants", "callbuild.json", Some("call.constants"), "call capability and reason constants equal the sealed table");

    // capability_bit
    let offer_hex = hex(&CAPABILITY_OFFER);
    let std_hex = hex(&CAPABILITY_STANDARD_OPUS_OFFER);
    let bit_cases: Vec<(&str, Option<u32>, String, u32)> = vec![
        ("offer_mlow", Some(1), offer_hex.clone(), 31),
        ("offer_bit0", Some(1), offer_hex.clone(), 0),
        ("offer_bit7", Some(1), offer_hex.clone(), 7),
        ("offer_bit8", Some(1), offer_hex.clone(), 8),
        ("offer_bit32", Some(1), offer_hex.clone(), 32),
        ("offer_bit39", Some(1), offer_hex.clone(), 39),
        ("offer_bit40", Some(1), offer_hex.clone(), 40),
        ("std_mlow", Some(1), std_hex.clone(), 31),
        ("version_none", None, offer_hex.clone(), 31),
        ("version_zero", Some(0), offer_hex.clone(), 31),
        ("version_two", Some(2), offer_hex.clone(), 31),
        ("empty", Some(1), String::new(), 31),
        ("embedded_zero", Some(1), "0005f709e0bb13".into(), 31),
        ("embedded_two", Some(1), "0205f709e0bb13".into(), 31),
        ("header_only", Some(1), "01".into(), 0),
        ("declared_zero", Some(1), "0100f709e0bb13".into(), 0),
        ("declared_over", Some(1), "0106f709e0bb13".into(), 31),
        ("declared_truncates", Some(1), "0102f709e0bb13".into(), 31),
        ("declared_truncates_kept", Some(1), "0102f709e0bb13".into(), 8),
        ("alias_256", Some(1), offer_hex.clone(), 256),
        ("alias_287", Some(1), offer_hex.clone(), 287),
        ("alias_288", Some(1), offer_hex.clone(), 288),
        ("index_max", Some(1), offer_hex.clone(), u32::MAX),
        ("all_ones", Some(1), "01ffffffffffff".into(), 39),
        ("all_ones_past", Some(1), "01ffffffffffff".into(), 40),
    ];
    for (name, version, bytes, index) in bit_cases {
        let got = capability_bit(version, &unhex(&bytes), index);
        cases.push(json!({
            "id": format!("call.capability_bit_{name}"), "op": "capability_bit",
            "input": {"version": version, "bytes": bytes, "index": index},
            "expect": {"key": bit_name(got)},
        }));
        checks.reg("call.capability_bit", "callbuild.json", Some(&format!("call.capability_bit_{name}")), "capability bit read matches oracle");
    }

    // mlow_after_peer_capability
    for (name, local, peer_bit) in [
        ("on_set", true, CapabilityBit::Set),
        ("on_clear", true, CapabilityBit::Clear),
        ("on_unknown", true, CapabilityBit::Unknown),
        ("off_set", false, CapabilityBit::Set),
        ("off_clear", false, CapabilityBit::Clear),
        ("off_unknown", false, CapabilityBit::Unknown),
    ] {
        cases.push(json!({
            "id": format!("call.mlow_{name}"), "op": "mlow",
            "input": {"local": local, "peer": bit_name(peer_bit)},
            "expect": {"key": mlow_after_peer_capability(local, peer_bit).to_string()},
        }));
        checks.reg("call.mlow", "callbuild.json", Some(&format!("call.mlow_{name}")), "mlow peer capability gate matches oracle");
    }

    // elsewhere_outcome
    for (name, reason) in [
        ("accepted", Some("accepted_elsewhere")),
        ("rejected", Some("rejected_elsewhere")),
        ("timeout", Some("timeout")),
        ("group_ended", Some("group_call_ended")),
        ("absent", None),
        ("empty", Some("")),
        ("case", Some("Accepted_Elsewhere")),
        ("space", Some("accepted_elsewhere ")),
    ] {
        let got = elsewhere_outcome(reason);
        cases.push(json!({
            "id": format!("call.elsewhere_{name}"), "op": "elsewhere",
            "input": {"reason": reason},
            "expect": {"key": match got { Some(o) => format!("{o:?}"), None => "null".into() }},
        }));
        checks.reg("call.elsewhere", "callbuild.json", Some(&format!("call.elsewhere_{name}")), "elsewhere outcome mapping matches oracle");
    }

    // encode_latency
    for (name, ms) in [
        ("zero", 0u32), ("one", 1), ("rtt36", 36), ("large", 1_000_000),
        ("edge", u32::MAX - 0x0200_0000), ("wrap", u32::MAX - 0x0200_0000 + 1),
        ("max", u32::MAX),
    ] {
        cases.push(json!({
            "id": format!("call.encode_latency_{name}"), "op": "encode_latency",
            "input": {"rtt_ms": ms},
            "expect": {"key": encode_latency(ms)},
        }));
        checks.reg("call.encode_latency", "callbuild.json", Some(&format!("call.encode_latency_{name}")), "latency encoding matches oracle");
    }

    // standard opus settings
    for (name, flag) in [("pt120", false), ("pt111", true)] {
        cases.push(json!({
            "id": format!("call.opus_settings_{name}"), "op": "opus_settings",
            "input": {"enable_48khz": flag},
            "expect": {"key": hex(standard_opus_voip_settings(flag))},
        }));
        checks.reg("call.opus_settings", "callbuild.json", Some(&format!("call.opus_settings_{name}")), "standard opus voip settings bytes match oracle");
    }

    // video state codes
    for code in [-100i32, -1, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 19, 20, 21, 100] {
        let state = VideoState::from(code);
        cases.push(json!({
            "id": format!("call.video_state_code_{}", code.to_string().replace('-', "neg")),
            "op": "video_state",
            "input": {"code": code},
            "expect": {"key": format!("{:?}|{}|{}|{}", state, state.code(),
                state.is_inactive_for_call_mode(), state.is_upgrade_request())},
        }));
        checks.reg("call.video_state", "callbuild.json",
            Some(&format!("call.video_state_code_{}", code.to_string().replace('-', "neg"))),
            "video state code mapping matches oracle");
    }

    // offer builds
    struct OfferCase {
        name: &'static str,
        to: &'static str,
        keys: Vec<(String, String, String)>,
        privacy: Option<Vec<u8>>,
        capability: Option<Vec<u8>>,
        identity: Option<Vec<u8>>,
        id: Option<&'static str>,
        multi: bool,
        video: bool,
        rates: Vec<&'static str>,
    }
    let offer_cases = vec![
        OfferCase { name: "minimal", to: PEER, keys: vec![], privacy: None, capability: None,
            identity: None, id: None, multi: false, video: false, rates: vec!["8000", "16000"] },
        OfferCase { name: "single_key", to: PEER,
            keys: vec![(DEVICE.into(), "aabbcc".into(), "pkmsg".into())],
            privacy: None, capability: Some(CAPABILITY_OFFER.to_vec()), identity: None,
            id: Some("WRAP1"), multi: false, video: false, rates: vec!["8000", "16000"] },
        OfferCase { name: "multi_keys", to: PEER,
            keys: vec![(DEVICE.into(), "0102".into(), "pkmsg".into()),
                       (PEER.into(), "0304".into(), "msg".into())],
            privacy: None, capability: Some(CAPABILITY_OFFER.to_vec()), identity: None,
            id: Some("WRAP2"), multi: false, video: false, rates: vec!["16000"] },
        OfferCase { name: "multi_flag_one_key", to: PEER,
            keys: vec![(DEVICE.into(), "aabb".into(), "msg".into())],
            privacy: None, capability: None, identity: None, id: None, multi: true,
            video: false, rates: vec!["8000"] },
        OfferCase { name: "multi_flag_no_keys", to: PEER, keys: vec![], privacy: None,
            capability: None, identity: None, id: None, multi: true, video: false,
            rates: vec!["8000", "16000"] },
        OfferCase { name: "full_video", to: LID,
            keys: vec![(LID.into(), "deadbeef".into(), "pkmsg".into())],
            privacy: Some(vec![0x10, 0x20]), capability: Some(CAPABILITY_VIDEO_OFFER.to_vec()),
            identity: Some(vec![0x30, 0x40, 0x50]), id: Some("WRAP3"), multi: false,
            video: true, rates: vec!["8000", "16000", "48000"] },
        OfferCase { name: "empty_rates", to: PEER, keys: vec![], privacy: None,
            capability: None, identity: None, id: Some("WRAP4"), multi: false, video: false,
            rates: vec![] },
        OfferCase { name: "empty_blobs", to: PEER,
            keys: vec![(DEVICE.into(), String::new(), "pkmsg".into())],
            privacy: Some(vec![]), capability: Some(vec![]), identity: Some(vec![]),
            id: None, multi: false, video: false, rates: vec!["weird-rate"] },
    ];
    for c in offer_cases {
        let device_keys: Vec<OfferDeviceKey> = c.keys.iter().map(|(j, ct, t)| OfferDeviceKey {
            device_jid: jid(j), ciphertext: unhex(ct), enc_type: t.clone(),
        }).collect();
        let node = build_offer(&OfferParams {
            call_id: "CALL1", to: &jid(c.to), call_creator: &creator,
            device_keys: &device_keys,
            privacy_token: c.privacy.as_deref(),
            capability: c.capability.as_deref(),
            device_identity: c.identity.as_deref(),
            id: c.id, multi_device: c.multi, video: c.video, audio_rates: &c.rates,
        });
        cases.push(json!({
            "id": format!("call.offer_{}", c.name), "op": "offer_build",
            "input": {
                "call_id": "CALL1", "to": c.to, "call_creator": CREATOR,
                "device_keys": c.keys.iter().map(|(j, ct, t)| json!({
                    "device_jid": j, "ciphertext": ct, "enc_type": t})).collect::<Vec<_>>(),
                "privacy_token": opt_hex(&c.privacy), "capability": opt_hex(&c.capability),
                "device_identity": opt_hex(&c.identity), "id": c.id,
                "multi_device": c.multi, "video": c.video, "audio_rates": c.rates,
            },
            "expect": node_json(&node),
        }));
        checks.reg("call.offer_build", "callbuild.json", Some(&format!("call.offer_{}", c.name)), "offer build node matches oracle");
    }

    // accept builds
    struct AcceptCase {
        name: &'static str,
        rates: Vec<&'static str>,
        relay_te: Option<Vec<u8>>,
        rte: Option<Vec<u8>>,
        voip: Option<Vec<u8>>,
        capability: Option<Vec<u8>>,
        video: bool,
        bucket: Option<&'static str>,
        bucket_ids: Option<&'static str>,
    }
    let accept_cases = vec![
        AcceptCase { name: "minimal", rates: vec!["8000", "16000"], relay_te: None, rte: None,
            voip: None, capability: None, video: false, bucket: None, bucket_ids: None },
        AcceptCase { name: "full", rates: vec!["16000"], relay_te: Some(vec![1, 2, 3]),
            rte: Some(vec![4, 5]), voip: Some(b"{}".to_vec()),
            capability: Some(CAPABILITY_OFFER.to_vec()), video: false,
            bucket: Some("bucket-a"), bucket_ids: Some("1,2") },
        AcceptCase { name: "video", rates: vec!["8000", "16000"], relay_te: None, rte: None,
            voip: None, capability: Some(CAPABILITY_OFFER.to_vec()), video: true,
            bucket: None, bucket_ids: None },
        AcceptCase { name: "bucket_only", rates: vec!["8000"], relay_te: None, rte: None,
            voip: None, capability: None, video: false, bucket: Some("b"), bucket_ids: None },
        AcceptCase { name: "bucket_ids_only", rates: vec!["8000"], relay_te: None, rte: None,
            voip: None, capability: None, video: false, bucket: None, bucket_ids: Some("7") },
        AcceptCase { name: "empty_rates_empty_te", rates: vec![], relay_te: Some(vec![]),
            rte: Some(vec![]), voip: Some(vec![]), capability: Some(vec![]), video: false,
            bucket: None, bucket_ids: None },
    ];
    for c in accept_cases {
        let node = build_accept(&AcceptParams {
            call_id: "CALL1", to: &peer, id: "WRAP5", call_creator: &creator,
            audio_rates: &c.rates, relay_te: c.relay_te.as_deref(), rte: c.rte.as_deref(),
            voip_settings: c.voip.as_deref(), capability: c.capability.as_deref(),
            video: c.video, peer_abtest_bucket: c.bucket,
            peer_abtest_bucket_id_list: c.bucket_ids,
        });
        cases.push(json!({
            "id": format!("call.accept_{}", c.name), "op": "accept_build",
            "input": {
                "call_id": "CALL1", "to": PEER, "id": "WRAP5", "call_creator": CREATOR,
                "audio_rates": c.rates, "relay_te": opt_hex(&c.relay_te),
                "rte": opt_hex(&c.rte), "voip_settings": opt_hex(&c.voip),
                "capability": opt_hex(&c.capability), "video": c.video,
                "peer_abtest_bucket": c.bucket, "peer_abtest_bucket_id_list": c.bucket_ids,
            },
            "expect": node_json(&node),
        }));
        checks.reg("call.accept_build", "callbuild.json", Some(&format!("call.accept_{}", c.name)), "accept build node matches oracle");
    }

    // preaccept builds
    for (name, video, custom) in [
        ("audio", false, None), ("video", true, None),
        ("custom_cap", false, Some(vec![0xaa, 0xbb])),
        ("empty_cap", true, Some(vec![])),
    ] {
        let rates = ["8000", "16000"];
        let node = match &custom {
            Some(cap) => build_preaccept_with_capability("CALL1", &peer, &creator, "WRAP6", &rates, cap, video),
            None => build_preaccept("CALL1", &peer, &creator, "WRAP6", &rates, video),
        };
        cases.push(json!({
            "id": format!("call.preaccept_{name}"), "op": "preaccept_build",
            "input": {"call_id": "CALL1", "to": PEER, "call_creator": CREATOR,
                "wrapper_id": "WRAP6", "audio_rates": rates, "video": video,
                "capability": opt_hex(&custom)},
            "expect": node_json(&node),
        }));
        checks.reg("call.preaccept_build", "callbuild.json", Some(&format!("call.preaccept_{name}")), "preaccept build node matches oracle");
    }

    // transport builds
    for (name, round, mtype, te) in [
        ("bare", None, None, None),
        ("round_type1", Some("2"), Some("1"), Some(vec![9, 8, 7])),
        ("type9", None, Some("9"), Some(vec![1])),
        ("type09", Some("0"), Some("09"), None),
        ("type_space", None, Some("9 "), None),
        ("te_only", None, None, Some(vec![])),
    ] {
        let node = build_transport(&TransportParams {
            call_id: "CALL1", to: &peer, call_creator: &creator,
            p2p_cand_round: round, transport_message_type: mtype, relay_te: te.as_deref(),
        });
        cases.push(json!({
            "id": format!("call.transport_{name}"), "op": "transport_build",
            "input": {"call_id": "CALL1", "to": PEER, "call_creator": CREATOR,
                "p2p_cand_round": round, "transport_message_type": mtype,
                "relay_te": opt_hex(&te)},
            "expect": node_json(&node),
        }));
        checks.reg("call.transport_build", "callbuild.json", Some(&format!("call.transport_{name}")), "transport build node matches oracle");
    }

    // relay latency builds
    for (name, ms, addr, devices) in [
        ("no_devices", 36u32, vec![192, 0, 2, 1, 0x0d, 0x96], Vec::<&str>::new()),
        ("devices", 0, vec![0u8; 18], vec![DEVICE, PEER]),
        ("wrap_latency", u32::MAX, vec![1, 2, 3], vec![]),
    ] {
        let device_jids: Vec<Jid> = devices.iter().map(|d| jid(d)).collect();
        let node = build_relay_latency(&RelayLatencyParams {
            call_id: "CALL1", to: &peer, call_creator: &creator, latency_ms: ms,
            relay_name: "relay-a", address_bytes: &addr, devices: &device_jids,
        });
        cases.push(json!({
            "id": format!("call.relay_latency_{name}"), "op": "relay_latency_build",
            "input": {"call_id": "CALL1", "to": PEER, "call_creator": CREATOR,
                "latency_ms": ms, "relay_name": "relay-a", "address_bytes": hex(&addr),
                "devices": devices},
            "expect": node_json(&node),
        }));
        checks.reg("call.relay_latency_build", "callbuild.json", Some(&format!("call.relay_latency_{name}")), "relay latency build node matches oracle");
    }

    // relay latency report builds
    let entry = |kind: RelayLatencyKind, raw: u32, name: Option<&str>, addr: Vec<u8>| {
        RelayLatencyEntry::builder().kind(kind).latency(PackedRelayLatency::new(raw))
            .maybe_relay_name(name.map(str::to_string)).address(addr).build()
    };
    let addr6 = vec![192, 0, 2, 1, 0x0d, 0x96];
    let report_cases: Vec<(&str, Vec<RelayLatencyEntry>, Vec<&str>)> = vec![
        ("empty", vec![], vec![]),
        ("empty_devices", vec![], vec![DEVICE]),
        ("normal_xpop", vec![
            entry(RelayLatencyKind::Normal, 33554468, Some("relay-a"), addr6.clone()),
            entry(RelayLatencyKind::Xpop, 33554688, None, vec![0u8; 18]),
        ], vec![DEVICE, PEER]),
        ("negative_packed", vec![
            entry(RelayLatencyKind::Normal, 0xffff_ffff, Some("r"), addr6.clone()),
            entry(RelayLatencyKind::Xpop, 0x8000_0000, None, addr6.clone()),
        ], vec![]),
        ("max_entries", (0..8).map(|i| entry(RelayLatencyKind::Normal, 33554432 + i, None, addr6.clone())).collect(), vec![]),
        ("too_many", (0..9).map(|i| entry(RelayLatencyKind::Normal, 33554432 + i, None, addr6.clone())).collect(), vec![]),
        ("too_many_bad_first", {
            let mut v = vec![entry(RelayLatencyKind::Normal, 1, None, vec![1, 2, 3])];
            v.extend((0..8).map(|_| entry(RelayLatencyKind::Normal, 2, None, addr6.clone())));
            v
        }, vec![]),
        ("bad_len_0", vec![entry(RelayLatencyKind::Normal, 1, None, vec![])], vec![]),
        ("bad_len_5", vec![entry(RelayLatencyKind::Normal, 1, None, vec![0u8; 5])], vec![]),
        ("bad_len_7_second", vec![
            entry(RelayLatencyKind::Normal, 1, None, addr6.clone()),
            entry(RelayLatencyKind::Normal, 2, None, vec![0u8; 7]),
        ], vec![]),
        ("bad_len_17", vec![entry(RelayLatencyKind::Xpop, 1, None, vec![0u8; 17])], vec![]),
        ("bad_len_19", vec![entry(RelayLatencyKind::Xpop, 1, None, vec![0u8; 19])], vec![]),
    ];
    for (name, entries, devices) in report_cases {
        let device_jids: Vec<Jid> = devices.iter().map(|d| jid(d)).collect();
        let result = build_relay_latency_report(&RelayLatencyReportParams {
            call_id: "CALL1", to: &peer, call_creator: &creator,
            entries: &entries, devices: &device_jids,
        });
        let expect = match &result {
            Ok(node) => json!({"ok": true, "node": node_json(node)}),
            Err(e) => json!({"ok": false, "error": {
                "code": format!("{e:?}"), "message": e.to_string(), "debug": format!("{e:?}")}}),
        };
        cases.push(json!({
            "id": format!("call.relay_report_{name}"), "op": "relay_report_build",
            "input": {"call_id": "CALL1", "to": PEER, "call_creator": CREATOR,
                "entries": entries.iter().map(|e| json!({
                    "kind": e.kind.as_str(), "raw": e.latency.raw(),
                    "relay_name": opt_str(&e.relay_name), "address": hex(&e.address),
                })).collect::<Vec<_>>(),
                "devices": devices},
            "expect": expect,
        }));
        checks.reg("call.relay_report_build", "callbuild.json", Some(&format!("call.relay_report_{name}")), "relay latency report build matches oracle");
    }

    // heartbeat, terminate, video state, mute, reject
    for (name, call_id) in [("plain", "CALL1"), ("verbatim", "a b@c")] {
        let node = build_heartbeat(call_id, &creator, "WRAP7");
        cases.push(json!({
            "id": format!("call.heartbeat_{name}"), "op": "heartbeat_build",
            "input": {"call_id": call_id, "call_creator": CREATOR, "wrapper_id": "WRAP7"},
            "expect": node_json(&node),
        }));
        checks.reg("call.heartbeat_build", "callbuild.json", Some(&format!("call.heartbeat_{name}")), "heartbeat build node matches oracle");
    }

    for (name, id, reason) in [
        ("bare", None, None),
        ("id_reason", Some("WRAP8"), Some("accepted_elsewhere")),
        ("reason_only", None, Some("timeout")),
        ("empty_reason", Some(""), Some("")),
    ] {
        let node = build_terminate(&TerminateParams {
            call_id: "CALL1", to: &peer, id, call_creator: &creator, reason,
        });
        cases.push(json!({
            "id": format!("call.terminate_{name}"), "op": "terminate_build",
            "input": {"call_id": "CALL1", "to": PEER, "id": id,
                "call_creator": CREATOR, "reason": reason},
            "expect": node_json(&node),
        }));
        checks.reg("call.terminate_build", "callbuild.json", Some(&format!("call.terminate_{name}")), "terminate build node matches oracle");
    }

    for (name, code, dec, orient) in [
        ("disabled", 0i32, None, None),
        ("upgrade_v2_full", 11, Some("H264"), Some(3u8)),
        ("upgrade_v1", 3, Some("H264"), None),
        ("unknown_code", 42, None, Some(255)),
        ("negative_code", -5, Some("H264,AV1"), Some(0)),
    ] {
        let node = build_video_state(&VideoStateParams {
            call_id: "CALL1", to: &peer, id: "WRAP9", call_creator: &creator,
            state: VideoState::from(code), dec, device_orientation: orient,
        });
        cases.push(json!({
            "id": format!("call.video_state_build_{name}"), "op": "video_state_build",
            "input": {"call_id": "CALL1", "to": PEER, "id": "WRAP9",
                "call_creator": CREATOR, "code": code, "dec": dec,
                "device_orientation": orient},
            "expect": node_json(&node),
        }));
        checks.reg("call.video_state_build", "callbuild.json", Some(&format!("call.video_state_build_{name}")), "video state build node matches oracle");
    }

    for (name, muted) in [("muted", true), ("open", false)] {
        let node = build_mute_v2("CALL1", &peer, &creator, "WRAP10", muted);
        cases.push(json!({
            "id": format!("call.mute_{name}"), "op": "mute_build",
            "input": {"call_id": "CALL1", "to": PEER, "call_creator": CREATOR,
                "wrapper_id": "WRAP10", "muted": muted},
            "expect": node_json(&node),
        }));
        checks.reg("call.mute_build", "callbuild.json", Some(&format!("call.mute_{name}")), "mute build node matches oracle");
    }

    let node = build_reject("CALL1", &jid(LID), &creator, "WRAP11");
    cases.push(json!({
        "id": "call.reject_lid", "op": "reject_build",
        "input": {"call_id": "CALL1", "to": LID, "call_creator": CREATOR, "wrapper_id": "WRAP11"},
        "expect": node_json(&node),
    }));
    checks.reg("call.reject_build", "callbuild.json", Some("call.reject_lid"), "reject build node matches oracle");

    write_fixture(dir, "callbuild.json", &json!({"cases": cases}));
}
