use serde_json::{json, Value};
use wacore::iq::chatstate::{ChatstateParseError, ChatstateStanza};
use wacore::types::presence::ChatActivity;
use wacore_binary::builder::NodeBuilder;
use crate::common::{nd, node_json, C};

fn activity_name(a: &ChatActivity) -> &'static str {
    match a {
        ChatActivity::Typing => "typing",
        ChatActivity::RecordingAudio => "recording_audio",
        ChatActivity::Idle => "idle",
        _ => "unknown",
    }
}

fn err_json(e: &ChatstateParseError) -> Value {
    let code = match e {
        ChatstateParseError::WrongTag(_) => "WrongTag",
        ChatstateParseError::SelfEcho => "SelfEcho",
        ChatstateParseError::MissingFrom => "MissingFrom",
        _ => "Other",
    };
    json!({"code": code, "message": e.to_string(), "debug": format!("{:?}", e)})
}

pub fn gen(dir: &std::path::Path, checks: &mut crate::common::Checks) {
    let mut cases: Vec<Value> = Vec::new();

    // child build per activity
    for (name, act) in [("typing", ChatActivity::Typing), ("recording", ChatActivity::RecordingAudio), ("idle", ChatActivity::Idle)] {
        let node = act.clone().into_child_node();
        cases.push(json!({"id": format!("chatstate.child_{name}"), "op": "child_build", "activity": activity_name(&act), "expect": node_json(&node)}));
        checks.reg("chatstate.child_build", "chatstate.json", Some(&format!("chatstate.child_{name}")), "chat activity child node matches oracle");
    }

    // from_child projection
    let child_cases: Vec<(String, wacore_binary::Node)> = vec![
        ("composing".into(), nd("composing", &[], C::None)),
        ("composing_audio".into(), nd("composing", &[("media", "audio")], C::None)),
        ("composing_video".into(), nd("composing", &[("media", "video")], C::None)),
        ("paused_audio".into(), nd("paused", &[("media", "audio")], C::None)),
        ("unknown".into(), nd("typingnow", &[("media", "audio")], C::None)),
    ];
    for (name, node) in child_cases {
        let act = ChatActivity::from_child_node(&node.as_node_ref());
        cases.push(json!({"id": format!("chatstate.from_child_{name}"), "op": "from_child", "node": node_json(&node), "expect": activity_name(&act)}));
        checks.reg("chatstate.from_child", "chatstate.json", Some(&format!("chatstate.from_child_{name}")), "chat activity projection matches oracle");
    }

    // stanza parse
    let with_child = |attrs: &[(&'static str, &str)], child: wacore_binary::Node| {
        let mut b = NodeBuilder::new("chatstate");
        for (k, v) in attrs { b = b.attr(*k, (*v).to_string()); }
        b.children([child]).build()
    };
    let composing = || nd("composing", &[], C::None);
    let parses: Vec<(String, wacore_binary::Node)> = vec![
        ("user_typing".into(), with_child(&[("from", "1234567890@s.whatsapp.net")], composing())),
        ("user_recording".into(), with_child(&[("from", "1234567890@s.whatsapp.net")], nd("composing", &[("media", "audio")], C::None))),
        ("user_paused".into(), with_child(&[("from", "1234567890@s.whatsapp.net")], nd("paused", &[], C::None))),
        ("group_typing".into(), with_child(&[("from", "123456789-1234567890@g.us"), ("participant", "1234567890@s.whatsapp.net")], composing())),
        ("group_recording".into(), with_child(&[("from", "123456789-1234567890@g.us"), ("participant", "5678@s.whatsapp.net")], nd("composing", &[("media", "audio")], C::None))),
        ("lid_user".into(), with_child(&[("from", "236395184570386@lid")], composing())),
        ("missing_from".into(), with_child(&[], composing())),
        ("self_echo".into(), with_child(&[("to", "1234567890@s.whatsapp.net")], composing())),
        ("bad_from".into(), with_child(&[("from", "notajid")], composing())),
        ("bad_from_good_to".into(), with_child(&[("from", "notajid"), ("to", "1234567890@s.whatsapp.net")], composing())),
        ("bad_participant_user".into(), with_child(&[("from", "999@s.whatsapp.net"), ("participant", "notajid")], composing())),
        ("wrong_tag".into(), nd("message", &[("from", "1234567890@s.whatsapp.net")], C::None)),
        ("no_children".into(), nd("chatstate", &[("from", "1234567890@s.whatsapp.net")], C::None)),
        ("unknown_child".into(), with_child(&[("from", "1234567890@s.whatsapp.net")], nd("unknown_state", &[], C::None))),
        ("bytes_child_first".into(), with_child(&[("from", "1234567890@s.whatsapp.net")], nd("composing", &[], C::Bytes(vec![1])))),
    ];
    for (name, node) in parses {
        let expect = match ChatstateStanza::parse(&node.as_node_ref()) {
            Ok(s) => {
                let source = match &s.source {
                    wacore::iq::chatstate::ChatstateSource::User { from } => json!({"kind": "user", "from": from.to_string()}),
                    wacore::iq::chatstate::ChatstateSource::Group { from, participant } => json!({"kind": "group", "from": from.to_string(), "participant": participant.to_string()}),
                };
                json!({"ok": true, "source": source, "state": activity_name(&s.state)})
            }
            Err(e) => json!({"ok": false, "error": err_json(&e)}),
        };
        cases.push(json!({"id": format!("chatstate.parse_{name}"), "op": "parse", "node": node_json(&node), "expect": expect}));
        checks.reg("chatstate.parse", "chatstate.json", Some(&format!("chatstate.parse_{name}")), "chatstate parse matches oracle");
    }

    crate::common::write_fixture(dir, "chatstate.json", &json!({"cases": cases}));
}
