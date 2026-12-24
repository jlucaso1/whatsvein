// Projection keys shared by the call parse extractors. The sealed runner
// builds the same keys from candidate records.
use wacore::types::call::{CallAction, IncomingCall};
use wacore::types::group_call::{
    CallLink, CallLinkJoin, CallLinkPreview, GroupCallDevice, GroupCallEncRekey,
    GroupCallParticipant, GroupCallRelay, GroupCallRelayEndpoint, GroupCallUpdate, ScreenShare,
    WaitingRoom, WaitingRoomUser,
};
use wacore::types::relay_latency::RelayLatencyReport;
use wacore_binary::{Jid, Node, NodeContent};

use crate::common::hex;

pub fn os(v: &Option<String>) -> String {
    v.clone().unwrap_or_else(|| "null".into())
}
pub fn oj(v: &Option<Jid>) -> String {
    v.as_ref().map(|j| j.to_string()).unwrap_or_else(|| "null".into())
}
pub fn ou32(v: &Option<u32>) -> String {
    v.map(|n| n.to_string()).unwrap_or_else(|| "null".into())
}
pub fn ou64(v: &Option<u64>) -> String {
    v.map(|n| n.to_string()).unwrap_or_else(|| "null".into())
}
pub fn oi64(v: &Option<i64>) -> String {
    v.map(|n| n.to_string()).unwrap_or_else(|| "null".into())
}
pub fn ou8(v: &Option<u8>) -> String {
    v.map(|n| n.to_string()).unwrap_or_else(|| "null".into())
}
pub fn ou16(v: &Option<u16>) -> String {
    v.map(|n| n.to_string()).unwrap_or_else(|| "null".into())
}

pub fn device_key(d: &GroupCallDevice) -> String {
    format!("{}|{}|{}|{}|{}", d.jid, os(&d.platform), ou32(&d.pid),
        ou32(&d.capability_version), hex(d.capability()))
}

pub fn participant_key(p: &GroupCallParticipant) -> String {
    let devices = p.devices.iter().map(device_key).collect::<Vec<_>>().join(";");
    format!("{}|{}|{}|{}|{}|[{}]|{}", p.jid, oj(&p.pn), os(&p.state),
        os(&p.participant_type), ou32(&p.error), devices, p.is_connected())
}

pub fn endpoint_key(e: &GroupCallRelayEndpoint, address: &[u8]) -> String {
    format!("{}|{}|{}|{}|{}|{}|{}|{}|{}|{}", e.relay_id, e.token_id, e.auth_token_id,
        e.relay_name, os(&e.domain_name), ou32(&e.rtt_ms), e.is_fna, hex(address),
        os(&e.ipv4), ou16(&e.port))
}

// Relay secret fields and endpoint addresses are crate-private in the
// oracle. The projection reads them from the source node with the same
// rules section 32.3 states, so the candidate fields stay pinned.
fn child_bytes(node: &Node, tag: &str) -> Vec<u8> {
    let Some(NodeContent::Nodes(children)) = &node.content else { return Vec::new() };
    for child in children {
        if child.tag.as_ref() == tag {
            return match &child.content {
                Some(NodeContent::Bytes(b)) => b.clone(),
                _ => Vec::new(),
            };
        }
    }
    Vec::new()
}

fn indexed_tokens(node: &Node, tag: &str) -> Vec<Vec<u8>> {
    let mut values: Vec<Vec<u8>> = Vec::new();
    let Some(NodeContent::Nodes(children)) = &node.content else { return values };
    for child in children.iter().filter(|c| c.tag.as_ref() == tag) {
        let Some(NodeContent::Bytes(value)) = &child.content else { continue };
        let index = child.attrs.0.as_slice().iter()
            .find(|(k, _)| k.as_ref() == "id")
            .and_then(|(_, v)| v.as_str().parse::<usize>().ok())
            .unwrap_or(values.len());
        if index >= 64 { continue; }
        if values.len() <= index { values.resize_with(index + 1, Vec::new); }
        values[index] = value.clone();
    }
    values
}

fn relay_node<'a>(src: Option<&'a Node>) -> Option<&'a Node> {
    let node = src?;
    if node.tag.as_ref() == "relay" { return Some(node); }
    let Some(NodeContent::Nodes(children)) = &node.content else { return None };
    if let Some(found) = children.iter().find(|c| c.tag.as_ref() == "relay") {
        return Some(found);
    }
    for child in children {
        if let Some(NodeContent::Nodes(grand)) = &child.content {
            if let Some(found) = grand.iter().find(|c| c.tag.as_ref() == "relay") {
                return Some(found);
            }
        }
    }
    None
}

fn endpoint_addresses(src: Option<&Node>) -> Vec<Vec<u8>> {
    let Some(relay) = relay_node(src) else { return Vec::new() };
    let Some(NodeContent::Nodes(children)) = &relay.content else { return Vec::new() };
    children.iter().filter(|c| c.tag.as_ref() == "te2").map(|c| match &c.content {
        Some(NodeContent::Bytes(b)) => b.clone(),
        _ => Vec::new(),
    }).collect()
}

pub fn relay_key(r: &GroupCallRelay, src: Option<&Node>) -> String {
    let addresses = endpoint_addresses(src);
    let endpoints = r.endpoints.iter().enumerate().map(|(i, e)| {
        endpoint_key(e, addresses.get(i).map(|a| a.as_slice()).unwrap_or(&[]))
    }).collect::<Vec<_>>().join(";");
    let (key, hbh, tokens, auth) = match relay_node(src) {
        Some(relay) => (child_bytes(relay, "key"), child_bytes(relay, "hbh_key"),
            indexed_tokens(relay, "token"), indexed_tokens(relay, "auth_token")),
        None => (Vec::new(), Vec::new(), Vec::new(), Vec::new()),
    };
    let tok = tokens.iter().map(|t| hex(t)).collect::<Vec<_>>().join(",");
    let aut = auth.iter().map(|t| hex(t)).collect::<Vec<_>>().join(",");
    format!("{}|{}|{}|{}|{}|{}|{}|{}|[{}]|[{}]|[{}]", ou32(&r.transaction_id),
        ou32(&r.self_pid), r.uuid, r.participant_uuid, r.attribute_padding,
        ou32(&r.warp_mi_tag_len), hex(&key), hex(&hbh), tok, aut, endpoints)
}

pub fn update_key(u: &GroupCallUpdate, src: Option<&Node>) -> String {
    let participants = u.participants.iter().map(participant_key).collect::<Vec<_>>().join(";");
    let relay = u.relay.as_ref().map(|r| relay_key(r, src)).unwrap_or_else(|| "null".into());
    format!("{}|{}|{}|{}|{}|{}|{}|{}|{}|[{}]|{}|{}", u.call_id, u.call_creator,
        oj(&u.group_jid), u.transaction_id, u.media, u.connected_limit, u.joinable,
        u.av_upgradable, u.rekey_requested, participants, relay, u.connected_pids_complete())
}

pub fn opt_update_key(u: &Option<GroupCallUpdate>, src: Option<&Node>) -> String {
    u.as_ref().map(|u| update_key(u, src)).unwrap_or_else(|| "null".into())
}

pub fn rekey_key(r: &GroupCallEncRekey) -> String {
    format!("{}|{}|{}|{}|{}|{}|{}|{}", r.call_id, r.call_creator, r.transaction_id,
        r.key_generation, r.encryption_type, r.encryption_version, hex(&r.ciphertext),
        r.retry_count)
}

pub fn link_key(l: &CallLink) -> String {
    format!("{}|{:?}|{}|{}", l.token, l.media, l.media.as_str(), l.url())
}

pub fn preview_key(p: &CallLinkPreview) -> String {
    format!("{}|{:?}|{}|{}|{}|{}", p.token, p.media, p.creator, oj(&p.creator_pn),
        p.waiting_room_enabled, p.is_admin)
}

pub fn waiting_user_key(u: &WaitingRoomUser) -> String {
    format!("{}|{}|{}", u.jid, oj(&u.pn), u.state)
}

pub fn waiting_room_key(w: &WaitingRoom) -> String {
    let users = w.users.iter().map(waiting_user_key).collect::<Vec<_>>().join(";");
    format!("{}|{}|{}|{:?}|{}|{}|{}|[{}]", w.call_id, w.call_creator, w.link_token,
        w.media, w.enabled, w.is_admin, ou32(&w.transaction_id), users)
}

pub fn join_key(j: &CallLinkJoin, src: Option<&Node>) -> String {
    let waiting = j.waiting_room.as_ref().map(waiting_room_key).unwrap_or_else(|| "null".into());
    let pending = j.pending_waiting_room().as_ref().map(waiting_room_key)
        .unwrap_or_else(|| "null".into());
    format!("{}|{:?}|{}|{}|{}|{}|{}|{}|{}|{}", j.token, j.media, j.call_id,
        j.call_creator, j.waiting_room_enabled, j.in_waiting_room, j.is_admin,
        waiting, opt_update_key(&j.group, src), pending)
}

pub fn screen_share_key(s: &ScreenShare) -> String {
    format!("{:?}|{}|{}|{}", s.state, s.state.code(), s.version, ou32(&s.screen_share_id))
}

pub fn relay_report_key(r: &RelayLatencyReport) -> String {
    r.entries.iter().map(|e| {
        let rtt = e.latency.rtt_ms().map(|n| n.to_string()).unwrap_or_else(|| "null".into());
        format!("{}:{}:{}:{}:{}:{}", e.kind.as_str(), e.latency.raw(), e.latency.round(),
            rtt, os(&e.relay_name), hex(&e.address))
    }).collect::<Vec<_>>().join(";")
}

pub fn audio_key(audio: &[wacore::types::call::CallAudioCodec]) -> String {
    audio.iter().map(|a| format!("{}:{}", a.enc, a.rate)).collect::<Vec<_>>().join(",")
}

pub fn action_key(a: &CallAction, src: Option<&Node>) -> String {
    let head = format!("{}|{}|{}", a.wire_tag(), a.call_id(), a.call_creator());
    match a {
        CallAction::Offer { caller_pn, caller_country_code, device_class, joinable,
            is_video, audio, group_jid, .. } => format!(
            "{head}|{}|{}|{}|{}|{}|[{}]|{}", oj(caller_pn), os(caller_country_code),
            os(device_class), joinable, is_video, audio_key(audio), oj(group_jid)),
        CallAction::OfferNotice { is_video, is_group, .. } =>
            format!("{head}|{is_video}|{is_group}"),
        CallAction::PreAccept { audio, .. } | CallAction::Accept { audio, .. } =>
            format!("{head}|[{}]", audio_key(audio)),
        CallAction::Reject { reason, .. } => format!("{head}|{}", os(reason)),
        CallAction::Terminate { reason, duration, audio_duration, .. } =>
            format!("{head}|{}|{}|{}", os(reason), ou32(duration), ou32(audio_duration)),
        CallAction::Transport { p2p_cand_round, transport_message_type, .. } =>
            format!("{head}|{}|{}", os(p2p_cand_round), os(transport_message_type)),
        CallAction::RelayLatency { .. } => head,
        CallAction::VideoState { state, orientation, dec, .. } =>
            format!("{head}|{:?}|{}|{}", state, ou8(orientation), os(dec)),
        CallAction::GroupUpdate { update } => format!("{head}|{}", update_key(update, src)),
        CallAction::EncRekey { rekey } => format!("{head}|{}", rekey_key(rekey)),
        CallAction::WaitingRoomUpdate { room } =>
            format!("{head}|{}", waiting_room_key(room)),
        CallAction::RaiseHand { raised, .. } => format!("{head}|{raised}"),
        CallAction::ScreenShare { screen_share, .. } =>
            format!("{head}|{}", screen_share_key(screen_share)),
        CallAction::MuteV2 { muted, .. } => format!("{head}|{muted}"),
        _ => format!("{head}|unknown"),
    }
}

pub fn incoming_key(c: &IncomingCall, src: Option<&Node>) -> String {
    let relay = c.relay_latency.as_ref().map(|r| relay_report_key(r))
        .unwrap_or_else(|| "null".into());
    format!("{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}",
        c.from, c.stanza_id, os(&c.notify), os(&c.platform), os(&c.version),
        oj(&c.participant), oj(&c.recipient),
        oi64(&c.timestamp.map(|t| t.as_secs())), c.offline, c.call_ended,
        os(&c.terminate_reason), ou64(&c.queued_secs), action_key(&c.action, src),
        relay, os(&c.caller_username), ou8(&c.video_orientation),
        opt_update_key(&c.group.as_deref().cloned(), src))
}
