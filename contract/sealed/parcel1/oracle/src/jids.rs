//! JID surface: wire matrix, text parse/display, fast/ref parsers,
//! predicates, transforms, equality/hash identity, phash form.
use crate::{attrs, bytes_json, err_json, jid, jid_json, node, node_json, s, Checks};
use serde_json::{json, Value};
use std::collections::hash_map::DefaultHasher;
use std::hash::{Hash, Hasher};
use std::str::FromStr;
use wacore_binary::jid::{
    parse_jid_fast, parse_jid_ref, push_jid_to_compact, push_jid_to_string, Jid, JidExt,
    JidRef, Server, BOT_SERVER, BROADCAST_SERVER, DEFAULT_USER_SERVER, GROUP_SERVER,
    HIDDEN_USER_SERVER, HOSTED_LID_SERVER, HOSTED_SERVER, INTEROP_SERVER, LEGACY_USER_SERVER,
    MESSENGER_SERVER, NEWSLETTER_SERVER, PSA_USER, SERVER_JID, STATUS_BROADCAST_USER,
};
use wacore_binary::marshal::marshal;
use wacore_binary::node::{NodeStr, NodeValue};

pub const SERVERS: [Server; 11] = [
    Server::Pn, Server::Lid, Server::Group, Server::Broadcast, Server::Newsletter,
    Server::Hosted, Server::HostedLid, Server::Messenger, Server::Interop, Server::Bot,
    Server::Call,
];

fn hash_of<T: Hash>(t: &T) -> u64 {
    let mut h = DefaultHasher::new();
    t.hash(&mut h);
    h.finish()
}

fn predicates(j: &Jid) -> Value {
    json!({"is_ad": j.is_ad(), "is_interop": j.is_interop(), "is_messenger": j.is_messenger(),
           "is_group": j.is_group(), "is_broadcast_list": j.is_broadcast_list(),
           "is_status_broadcast": j.is_status_broadcast(), "is_psa": j.is_psa(),
           "is_bot": j.is_bot(), "is_newsletter": j.is_newsletter(),
           "is_hosted": j.is_hosted(), "is_empty": j.is_empty(),
           "is_pn": j.is_pn(), "is_lid": j.is_lid(), "user_base": j.user_base(),
           "identity_agent": j.identity_agent()})
}

pub fn jids(ck: &mut Checks) -> Vec<Value> {
    let mut out: Vec<Value> = Vec::new();

    // Server matrix: every server x its classification methods + spellings.
    let server_cases: Vec<Value> = SERVERS
        .iter()
        .map(|srv| {
            json!({"server": srv.as_str(), "display": srv.to_string(),
                   "user_server": srv.user_server().as_str(),
                   "with_hosting_true": srv.with_hosting(true).as_str(),
                   "with_hosting_false": srv.with_hosting(false).as_str(),
                   "is_pn_family": srv.is_pn_family(), "is_lid_family": srv.is_lid_family(),
                   "renders_agent": srv.renders_agent(),
                   "carries_phone_number": srv.carries_phone_number(),
                   "eq_str": *srv == srv.as_str(), "eq_legacy_cus": *srv == "c.us",
                   "default_is_pn": Server::default() == Server::Pn})
        })
        .collect();
    let spellings = ["s.whatsapp.net", "c.us", "lid", "g.us", "broadcast", "newsletter",
                     "hosted", "hosted.lid", "msgr", "interop", "bot", "call", "", "pn",
                     "S.WHATSAPP.NET", "s.whatsapp.net ", " c.us", "hosted.lid ", "lid2"];
    let spelling_cases: Vec<Value> = spellings
        .iter()
        .map(|sp| {
            json!({"input": sp,
                   "parse_known": Server::parse_known(sp).map(|s| s.as_str()),
                   "try_from": match Server::try_from(*sp) {
                       Ok(s) => json!({"ok": s.as_str()}),
                       Err(e) => json!({"error": e.to_string()}),
                   }})
        })
        .collect();
    out.push(json!({"id": "jid.server_matrix", "servers": server_cases,
                    "spellings": spelling_cases,
                    "constants": {"DEFAULT_USER_SERVER": DEFAULT_USER_SERVER,
                        "SERVER_JID": SERVER_JID, "GROUP_SERVER": GROUP_SERVER,
                        "LEGACY_USER_SERVER": LEGACY_USER_SERVER,
                        "BROADCAST_SERVER": BROADCAST_SERVER,
                        "HIDDEN_USER_SERVER": HIDDEN_USER_SERVER,
                        "NEWSLETTER_SERVER": NEWSLETTER_SERVER, "HOSTED_SERVER": HOSTED_SERVER,
                        "HOSTED_LID_SERVER": HOSTED_LID_SERVER,
                        "MESSENGER_SERVER": MESSENGER_SERVER, "INTEROP_SERVER": INTEROP_SERVER,
                        "BOT_SERVER": BOT_SERVER, "STATUS_BROADCAST_USER": STATUS_BROADCAST_USER,
                        "PSA_USER": PSA_USER}}));
    ck.reg("jid.server_matrix", "jids.json", Some("jid.server_matrix"),
           "every Server variant: as_str/display/user_server/with_hosting/families/renders_agent/carries_phone_number/eq; parse_known+TryFrom for every spelling incl c.us legacy and unknowns (error message); server constants");

    // Typed wire matrix: server x (agent,device,integrator) shapes.
    let shapes: [(u8, u16, u16); 8] = [
        (0, 0, 0), (0, 1, 0), (0, 99, 0), (0, 255, 0), (0, 256, 0), (0, 65535, 0),
        (3, 2, 0), (3, 2, 7),
    ];
    for srv in SERVERS {
        for (agent, device, integrator) in shapes {
            let j = jid("5511000000001", srv, agent, device, integrator);
            let n = node("iq", attrs(vec![("to", NodeValue::Jid(j.clone()))]), None);
            let id = format!("jid.wire.{}.a{agent}_d{device}_i{integrator}",
                             srv.as_str().replace('.', "_"));
            let case = match marshal(&n) {
                Ok(packed) => {
                    let decoded = wacore_binary::marshal::unmarshal_packed_ref(&packed)
                        .map(|r| node_json(&r.to_owned()));
                    json!({"id": id, "jid": jid_json(&j), "input_node": node_json(&n),
                           "packed": bytes_json(&packed),
                           "decode_of_packed": decoded.clone().unwrap_or(Value::Null),
                           "decode_error": decoded.err().map(|e| err_json(&e))})
                }
                Err(e) => json!({"id": id, "jid": jid_json(&j), "input_node": node_json(&n),
                                 "encode_error": err_json(&e)}),
            };
            ck.reg("jid.wire", "jids.json", Some(&id),
                   "marshal(node with typed JID attr) == packed or encode_error; decode == decode_of_packed or decode_error (interop outbound asymmetry, AD device>255, device dropped off-AD)");
            out.push(case);
        }
    }
    // Empty-user typed wire per server.
    for srv in SERVERS {
        let j = jid("", srv, 0, 0, 0);
        let n = node("iq", attrs(vec![("to", NodeValue::Jid(j.clone()))]), None);
        let id = format!("jid.wire_empty_user.{}", srv.as_str().replace('.', "_"));
        let packed = marshal(&n).unwrap();
        out.push(json!({"id": id, "jid": jid_json(&j), "packed": bytes_json(&packed),
                        "decode_of_packed": node_json(
                            &wacore_binary::marshal::unmarshal_packed_ref(&packed).unwrap().to_owned())}));
        ck.reg("jid.wire", "jids.json", Some(&id),
               "empty-user typed JID wire form + decode exactly");
    }

    // Text parse/display/fast/ref.
    let texts = [
        "5511000000001@s.whatsapp.net", "5511000000001:3@s.whatsapp.net",
        "5511000000001.2@s.whatsapp.net", "5511000000001.2:3@s.whatsapp.net",
        "5511000000001@c.us", "5511000000001:3@c.us", "0@s.whatsapp.net", "0@c.us",
        "123456789012345@lid", "123456789012345:3@lid", "123.456@lid", "123.456:3@lid",
        "120207000000000001@g.us", "5511000000001-1700000000@g.us", "status@broadcast",
        "123@broadcast", "120207000000000002@newsletter", "123:99@hosted", "123@hosted",
        "123:2@hosted.lid", "123.4@hosted", "123.4@hosted.lid", "123:2@msgr",
        "123.4:2@msgr", "123:2@interop", "123.4:2@interop", "123@bot", "123.4@bot",
        "123.4:2@bot", "123@call", "123:2@call", "13135550001@s.whatsapp.net",
        "131655500001@s.whatsapp.net", "13135550001:2@s.whatsapp.net",
        "s.whatsapp.net", "lid", "g.us", "c.us", "broadcast", "@s.whatsapp.net",
        "@lid", "@g.us", "", "@", "123@", "@unknown", "123@unknown.example",
        "123:65535@s.whatsapp.net", "123:65536@s.whatsapp.net", "123:99999@s.whatsapp.net",
        "123:ab@s.whatsapp.net", "123:@s.whatsapp.net", "123:+4@s.whatsapp.net",
        "123:-1@s.whatsapp.net", "123: 4@s.whatsapp.net", "123:4x@s.whatsapp.net",
        "123.255@bot", "123.256@bot", "123.999@bot", "123.256@s.whatsapp.net",
        "123.ab@bot", "123.+4@bot", "123.@bot", ".4@bot", "123..4@bot",
        "123:4:5@s.whatsapp.net", "123@lid:4", "a@b@c.us", "123_4@s.whatsapp.net",
        "123_4:2@s.whatsapp.net", " 123@s.whatsapp.net", "123@s.whatsapp.net ",
        "123:0004@s.whatsapp.net", "123.0004@bot", "123:0@s.whatsapp.net",
        "123.0@bot", "99999999999999999999@s.whatsapp.net",
        "123:99999999999999999999@lid", "123.4:x.y@s.whatsapp.net",
        "123:4.5@s.whatsapp.net", "status:2@broadcast", "0:2@s.whatsapp.net",
        "123.256@unknown.example", ".256@unknown.example", "123:ab@unknown.example",
        "123:ab@lid", ":3@lid", ":ab@lid", "123.4@unknown.example", "unknownserver",
        "123:65536@unknown.example",
    ];
    for (i, t) in texts.iter().enumerate() {
        let parsed = Jid::from_str(t);
        let fast = parse_jid_fast(t).map(|p| json!({"user": p.user, "server": p.server,
            "agent": p.agent, "device": p.device, "integrator": p.integrator}));
        let refr = parse_jid_ref(t).map(|r| jid_json(&r.to_owned()));
        let id = format!("jid.text.{i:03}");
        out.push(json!({"id": id, "input": t,
            "parse": match &parsed {
                Ok(j) => json!({"ok": jid_json(j), "predicates": predicates(j),
                                "phash_form": j.to_phash_form_string(),
                                "non_ad": jid_json(&j.to_non_ad()),
                                "non_ad_string": j.to_non_ad_string(),
                                "user_jid": jid_json(&j.to_user_jid())}),
                Err(e) => json!({"error": e.to_string()}),
            },
            "parse_fast": fast, "parse_ref": refr}));
        ck.reg("jid.text", "jids.json", Some(&id),
               "Jid::from_str(input) ok fields+display+predicates+phash/non_ad/user_jid or error message; parse_jid_fast/parse_jid_ref parts or none");
    }

    // Constructors + transforms.
    let ctors: Vec<(&str, Jid)> = vec![
        ("new_pn", Jid::new("123", Server::Pn)),
        ("pn", Jid::pn("123")), ("lid", Jid::lid("123")),
        ("status_broadcast", Jid::status_broadcast()),
        ("group", Jid::group("120207000000000001")),
        ("newsletter", Jid::newsletter("120207000000000002")),
        ("pn_device", Jid::pn_device("123", 4)), ("lid_device", Jid::lid_device("123", 4)),
        ("default", Jid::default()),
    ];
    for (name, j) in &ctors {
        let id = format!("jid.ctor.{name}");
        out.push(json!({"id": id, "jid": jid_json(j), "predicates": predicates(j)}));
        ck.reg("jid.ctor", "jids.json", Some(&id), "constructor fields+display+predicates");
    }
    let bases = [
        jid("123", Server::Pn, 5, 9, 0), jid("123", Server::Hosted, 5, 99, 0),
        jid("123", Server::Lid, 5, 9, 0), jid("123", Server::HostedLid, 5, 9, 0),
        jid("123", Server::Bot, 5, 9, 7), jid("123", Server::Interop, 5, 9, 7),
        jid("", Server::Group, 0, 0, 0), jid("123:4", Server::Pn, 0, 0, 0),
    ];
    for (i, b) in bases.iter().enumerate() {
        let id = format!("jid.transform.{i}");
        out.push(json!({"id": id, "base": jid_json(b),
            "with_device_0": jid_json(&b.with_device(0)),
            "with_device_42": jid_json(&b.with_device(42)),
            "with_device_hosting_true": jid_json(&b.with_device_hosting(42, true)),
            "with_device_hosting_false": jid_json(&b.with_device_hosting(42, false)),
            "to_non_ad": jid_json(&b.to_non_ad()),
            "into_non_ad": jid_json(&b.clone().into_non_ad()),
            "to_user_jid": jid_json(&b.to_user_jid()),
            "to_non_ad_string": b.to_non_ad_string(),
            "to_non_ad_arc_str": &*b.to_non_ad_arc_str(),
            "phash_form": b.to_phash_form_string(),
            "push_to_prefixed": ({ let mut buf = String::from("X="); b.push_to(&mut buf); buf }),
            "device_key": ({ let k = b.device_key();
                json!({"user": k.user, "server": k.server.as_str(), "device": k.device}) }),
            "predicates": predicates(b)}));
        ck.reg("jid.transform", "jids.json", Some(&id),
               "with_device/hosting, to_non_ad/into_non_ad/to_user_jid, non_ad string/arc, phash form, push_to, device_key, predicates exactly");
    }
    // Long user rendering (>64B stack buffer fallback) + push helpers.
    let long_user = "1".repeat(200);
    let lj = jid(&long_user, Server::Bot, 3, 4, 0);
    out.push(json!({"id": "jid.long_user", "jid": jid_json(&lj),
        "non_ad_arc_str": &*lj.to_non_ad_arc_str(),
        "push_jid_to_string": ({ let mut b = String::new();
            push_jid_to_string(&long_user, Server::Bot, 3, 4, &mut b); b }),
        "push_jid_to_compact": ({ let mut b = wacore_binary::CompactString::default();
            push_jid_to_compact("123", Server::Pn, 5, 9, &mut b); b.to_string() }),
        "push_jid_empty_user": ({ let mut b = String::new();
            push_jid_to_string("", Server::Group, 5, 9, &mut b); b }) }));
    ck.reg("jid.long_user", "jids.json", Some("jid.long_user"),
           "long-user display/non_ad_arc/push_jid_to_string/push_jid_to_compact/empty-user rendering");

    // Equality / hash / display_eq / same-chat / device_eq matrix.
    let pairs: Vec<(Jid, Jid)> = vec![
        (jid("123", Server::Pn, 0, 0, 0), jid("123", Server::Pn, 7, 0, 0)),
        (jid("123", Server::Bot, 0, 0, 0), jid("123", Server::Bot, 7, 0, 0)),
        (jid("123", Server::Pn, 0, 1, 0), jid("123", Server::Pn, 0, 2, 0)),
        (jid("123", Server::Pn, 0, 0, 0), jid("123", Server::Lid, 0, 0, 0)),
        (jid("123", Server::Interop, 0, 0, 1), jid("123", Server::Interop, 0, 0, 2)),
        (jid("", Server::Pn, 0, 5, 0), jid("", Server::Pn, 0, 9, 0)),
        (jid("", Server::Pn, 0, 0, 0), jid("", Server::Lid, 0, 0, 0)),
        (jid("123", Server::Hosted, 9, 1, 0), jid("123", Server::Hosted, 0, 1, 0)),
    ];
    for (i, (a, b)) in pairs.iter().enumerate() {
        let ar = JidRef { user: NodeStr::Borrowed(&a.user), server: a.server,
                          agent: a.agent, device: a.device, integrator: a.integrator };
        let br = JidRef { user: NodeStr::Borrowed(&b.user), server: b.server,
                          agent: b.agent, device: b.device, integrator: b.integrator };
        let id = format!("jid.identity.{i}");
        out.push(json!({"id": id, "a": jid_json(a), "b": jid_json(b),
            "eq": a == b, "hash_equal": hash_of(a) == hash_of(b),
            "ref_eq": ar == br, "cross_eq": *a == br, "cross_eq_rev": ar == *b,
            "device_key_eq": a.device_key() == b.device_key(),
            "device_key_hash_equal": hash_of(&a.device_key()) == hash_of(&b.device_key()),
            "is_same_chat_as": a.is_same_chat_as(b),
            "is_same_user_as": a.is_same_user_as(b),
            "device_eq": a.device_eq(b),
            "display_eq_jid": a.display_eq_jid(b),
            "display_eq_a_display": a.display_eq(&a.to_string()),
            "display_eq_b_display": a.display_eq(&b.to_string()),
            "ref_display_eq": ar.display_eq(&a.to_string()),
            "ref_display_eq_jid": ar.display_eq_jid(&br),
            "matches_user_or_lid_self": a.matches_user_or_lid(a, None),
            "matches_user_or_lid_other": a.matches_user_or_lid(b, Some(b))}));
        ck.reg("jid.identity", "jids.json", Some(&id),
               "eq/hash_equal (eq implies hash equal; exact hash value not pinned), ref/cross eq, device_key, same_chat/same_user/device_eq/display_eq family, matches_user_or_lid");
    }
    // From conversions.
    let j = jid("123", Server::Pn, 0, 2, 0);
    out.push(json!({"id": "jid.conversions", "jid": jid_json(&j),
        "string_from_jid": String::from(j.clone()),
        "jid_from_ref_jid": jid_json(&Jid::from(&j)),
        "string_from_jidref": String::from(JidRef {
            user: NodeStr::Borrowed("123"), server: Server::Pn, agent: 0, device: 2,
            integrator: 0 }),
        "try_from_string_ok": Jid::try_from("123:2@s.whatsapp.net".to_string())
            .map(|x| jid_json(&x)).unwrap_or(Value::Null),
        "try_from_string_err": Jid::try_from("nope@unknown".to_string())
            .err().map(|e| e.to_string()),
        "attr_string_value": node_json(&node("iq", attrs(vec![("to", s("123@s.whatsapp.net"))]), None))}));
    ck.reg("jid.conversions", "jids.json", Some("jid.conversions"),
           "From<Jid>/From<&Jid>/From<JidRef> for String/Jid, TryFrom<String> ok+error");
    out
}
