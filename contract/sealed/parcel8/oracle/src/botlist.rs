use serde_json::{json, Value};
use wacore::download::Downloadable;
use wacore::iq::bot::{
    is_muse_bot_jid, muse_bot_jid, parse_hatch_identity_update, BotDefault, BotList, BotListEntry,
    BotListSection, BotListVersion, BotParseError, BotSectionDisplayType, BotSectionType, BotTheme,
    BotThemeMode, GetBotListSpec, HatchBotProfile, HatchIdentityUpdate, HatchMetadataError,
    HatchSecureMedia, HatchSecureMediaType, BOT_IQ_NAMESPACE, BOT_LIST_REQUEST_VERSION,
    MUSE_BOT_USER,
};
use wacore::iq::spec::IqSpec;
use wacore::protocol::{ProtocolNode, ProtocolNodeError};
use wacore_binary::Node;

use crate::common::{hex, jid, nd, node_json, write_fixture, Checks, C};
use crate::specs::query_json;

fn ostr(v: &Option<String>) -> String {
    match v {
        Some(s) => s.clone(),
        None => "null".into(),
    }
}

fn theme_key(t: &BotTheme) -> String {
    format!(
        "{}:{}:{}:{}:{}",
        t.mode.as_str(),
        format!("{:?}", t.mode),
        ostr(&t.background),
        ostr(&t.primary_text),
        ostr(&t.secondary_text)
    )
}

fn entry_key(e: &BotListEntry) -> String {
    let themes: Vec<String> = e.themes.iter().map(theme_key).collect();
    format!(
        "{},{},{},{},{}",
        e.jid,
        e.persona_id,
        ostr(&e.card_title),
        e.count
            .map(|n| n.to_string())
            .unwrap_or_else(|| "null".into()),
        themes.join("#")
    )
}

fn section_key(s: &BotListSection) -> String {
    let bots: Vec<String> = s.bots.iter().map(entry_key).collect();
    format!(
        "{}^{}^{}^{}^{}^{}",
        ostr(&s.name),
        s.section_type.as_str(),
        format!("{:?}", s.section_type),
        s.display_type
            .as_ref()
            .map(|d| d.as_str().to_string())
            .unwrap_or_else(|| "null".into()),
        s.display_type
            .as_ref()
            .map(|d| format!("{:?}", d))
            .unwrap_or_else(|| "null".into()),
        bots.join(";")
    )
}

fn default_key(d: &BotDefault) -> String {
    format!("{},{}", d.jid, d.persona_id)
}

fn list_key(l: &BotList) -> String {
    let sections: Vec<String> = l.sections.iter().map(section_key).collect();
    format!(
        "{}|{:?}|{}|{}|{}",
        l.version.as_str(),
        l.version,
        ostr(&l.bhash),
        l.default_bot
            .as_ref()
            .map(default_key)
            .unwrap_or_else(|| "null".into()),
        sections.join("~")
    )
}

fn bot_err_code(e: &BotParseError) -> &'static str {
    match e {
        BotParseError::MissingAttribute { .. } => "MissingAttribute",
        BotParseError::MissingDefault => "MissingDefault",
        BotParseError::MissingBhash => "MissingBhash",
        BotParseError::Structure(_) => "Structure",
        BotParseError::Binary(_) => "Binary",
        BotParseError::Node(_) => "Node",
        _ => "Other",
    }
}

fn bot_expect<T>(r: &Result<T, BotParseError>, key: impl Fn(&T) -> String) -> Value {
    match r {
        Ok(v) => json!({"ok": true, "key": key(v)}),
        Err(e) => {
            json!({"ok": false, "error": {"code": bot_err_code(e), "message": e.to_string(), "debug": format!("{:?}", e)}})
        }
    }
}

fn media_key(m: &HatchSecureMedia) -> String {
    format!(
        "{},{},{},{},{},{},{},{},{},{:?}",
        m.media_type.as_str(),
        m.direct_path,
        hex(&m.media_key),
        hex(&m.file_enc_sha256),
        hex(&m.file_sha256),
        ostr(&m.mime_type),
        ostr(&m.sidecar_b64),
        m.file_length
            .map(|n| n.to_string())
            .unwrap_or_else(|| "null".into()),
        ostr(&m.static_url),
        m.app_info()
    )
}

fn identity_key(u: &HatchIdentityUpdate) -> String {
    let variants: Vec<String> = u
        .secure_video_variants
        .iter()
        .map(|(name, media)| format!("{}={}", name, media_key(media)))
        .collect();
    format!(
        "{}|{}|{}|{}|{}|{}",
        ostr(&u.name),
        u.secure_image
            .as_ref()
            .map(media_key)
            .unwrap_or_else(|| "null".into()),
        variants.join(";"),
        u.timestamp_ms
            .map(|n| n.to_string())
            .unwrap_or_else(|| "null".into()),
        u.seq
            .map(|n| n.to_string())
            .unwrap_or_else(|| "null".into()),
        ostr(&u.session_id)
    )
}

fn hatch_err_code(e: &HatchMetadataError) -> &'static str {
    match e {
        HatchMetadataError::InvalidJson(_) => "InvalidJson",
        HatchMetadataError::NonObjectPayload => "NonObjectPayload",
        HatchMetadataError::UnsupportedVersion(_) => "UnsupportedVersion",
        HatchMetadataError::InvalidPayload => "InvalidPayload",
        HatchMetadataError::MissingOpKey => "MissingOpKey",
        _ => "Other",
    }
}

fn b64_32(byte: u8) -> String {
    const ALPHABET: &[u8] = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    let data = [byte; 32];
    let mut out = String::new();
    for chunk in data.chunks(3) {
        let b = [
            chunk[0],
            *chunk.get(1).unwrap_or(&0),
            *chunk.get(2).unwrap_or(&0),
        ];
        out.push(ALPHABET[(b[0] >> 2) as usize] as char);
        out.push(ALPHABET[(((b[0] & 3) << 4) | (b[1] >> 4)) as usize] as char);
        if chunk.len() > 1 {
            out.push(ALPHABET[(((b[1] & 15) << 2) | (b[2] >> 6)) as usize] as char);
        } else {
            out.push('=');
        }
        if chunk.len() > 2 {
            out.push(ALPHABET[(b[2] & 63) as usize] as char);
        } else {
            out.push('=');
        }
    }
    out
}

fn media_json(media_type: &str, byte: u8, extra: &str) -> String {
    format!(
        "{{\"media_type\":\"{}\",\"direct_path\":\"/v/t62/{}\",\"media_key_b64\":\"{}\",\"file_enc_sha256_b64\":\"{}\",\"file_sha256_b64\":\"{}\"{}}}",
        media_type,
        byte,
        b64_32(byte),
        b64_32(byte.wrapping_add(1)),
        b64_32(byte.wrapping_add(2)),
        extra
    )
}

fn identity_payload(inner: &str, envelope_extra: &str) -> String {
    format!(
        "{{\"version\":1,\"payload\":{{\"event\":\"identity.updated\"{},\"payload\":{}}}}}",
        envelope_extra, inner
    )
}

pub fn gen(dir: &std::path::Path, checks: &mut Checks) {
    let mut cases: Vec<Value> = Vec::new();
    let mut reg = |cases: &mut Vec<Value>,
                   checks: &mut Checks,
                   kind: &str,
                   name: &str,
                   case: Value,
                   assert: &str| {
        let id = format!("bot.{}", name);
        let mut case = case;
        case["id"] = json!(id);
        cases.push(case);
        checks.reg(kind, "bot.json", Some(&id), assert);
    };

    reg(
        &mut cases,
        checks,
        "bot.constants",
        "constants_table",
        json!({
            "op": "constants",
            "expect": {"key": format!("{}|{}|{}|{}|{}", BOT_IQ_NAMESPACE, BOT_LIST_REQUEST_VERSION, MUSE_BOT_USER, muse_bot_jid(), is_muse_bot_jid(&muse_bot_jid()))}
        }),
        "bot constants and Muse JID match oracle",
    );

    let enum_tables: Vec<(&str, Vec<&str>, Box<dyn Fn(&str) -> String>)> = vec![
        (
            "version",
            vec!["2", "3", "4", "", "v2", " 2"],
            Box::new(|s| {
                let v = BotListVersion::from(s);
                format!("{}|{:?}", v.as_str(), v)
            }),
        ),
        (
            "section_type",
            vec!["all", "category", "featured", "other", "", "ALL"],
            Box::new(|s| {
                let v = BotSectionType::from(s);
                format!("{}|{:?}", v.as_str(), v)
            }),
        ),
        (
            "display_type",
            vec![
                "hidden",
                "hscroll",
                "hscroll_icebreakers",
                "hscroll_large",
                "hscroll_small",
                "listview",
                "grid",
                "",
            ],
            Box::new(|s| {
                let v = BotSectionDisplayType::from(s);
                format!("{}|{:?}", v.as_str(), v)
            }),
        ),
        (
            "theme_mode",
            vec!["dark", "light", "sepia", ""],
            Box::new(|s| {
                let v = BotThemeMode::from(s);
                format!("{}|{:?}", v.as_str(), v)
            }),
        ),
        (
            "day_of_week",
            vec![
                "sun", "mon", "tue", "wed", "thu", "fri", "sat", "sunday", "",
            ],
            Box::new(|s| {
                let v = wacore::iq::business::DayOfWeek::from(s);
                format!("{}|{:?}", v.as_str(), v)
            }),
        ),
        (
            "hour_mode",
            vec![
                "open_24h",
                "specific_hours",
                "appointment_only",
                "closed",
                "",
            ],
            Box::new(|s| {
                let v = wacore::iq::business::BusinessHourMode::from(s);
                format!("{}|{:?}", v.as_str(), v)
            }),
        ),
        (
            "catalog_status",
            vec!["Success", "RecoveryRequired", "success", "", "Failed"],
            Box::new(
                |s| match wacore::iq::business::CatalogNonceStatus::try_from(s) {
                    Ok(v) => format!("{}|{}", v.as_str(), v.as_str()),
                    Err(_) => "null".into(),
                },
            ),
        ),
        (
            "hatch_media_type",
            vec!["image", "video", "audio", "", "Image"],
            Box::new(|s| match HatchSecureMediaType::try_from(s) {
                Ok(v) => format!("{}|{:?}", v.as_str(), v),
                Err(_) => "null".into(),
            }),
        ),
    ];
    for (name, inputs, render) in &enum_tables {
        let rows: Vec<String> = inputs.iter().map(|s| render(s)).collect();
        reg(
            &mut cases,
            checks,
            "bot.enum_wire",
            &format!("enum_{}", name),
            json!({
                "op": "enum_wire", "input": {"table": name, "values": inputs},
                "expect": {"key": rows.join(";")}
            }),
            "bot and business wire enum table matches oracle",
        );
    }

    let text_child = |tag: &'static str, value: &str| nd(tag, &[], C::Str(value.to_string()));
    let theme_cases: Vec<(&str, Node)> = vec![
        (
            "dark_full",
            nd(
                "theme",
                &[("mode", "dark")],
                C::Nodes(vec![
                    text_child("background", "#000"),
                    text_child("primary_text", "#fff"),
                    text_child("secondary_text", "#888"),
                ]),
            ),
        ),
        (
            "light_partial",
            nd(
                "theme",
                &[("mode", "light")],
                C::Nodes(vec![text_child("primary_text", "#111")]),
            ),
        ),
        (
            "other_mode",
            nd("theme", &[("mode", "sepia")], C::Nodes(vec![])),
        ),
        (
            "missing_mode",
            nd(
                "theme",
                &[],
                C::Nodes(vec![text_child("background", "#000")]),
            ),
        ),
        (
            "bytes_text",
            nd(
                "theme",
                &[("mode", "dark")],
                C::Nodes(vec![nd("background", &[], C::Bytes(b"#abc".to_vec()))]),
            ),
        ),
        (
            "bad_utf8_text",
            nd(
                "theme",
                &[("mode", "dark")],
                C::Nodes(vec![
                    nd("background", &[], C::Bytes(vec![0xff, 0xfe])),
                    text_child("primary_text", "#fff"),
                ]),
            ),
        ),
        (
            "empty_and_node_text",
            nd(
                "theme",
                &[("mode", "light")],
                C::Nodes(vec![
                    nd("background", &[], C::None),
                    nd("primary_text", &[], C::Nodes(vec![text_child("x", "y")])),
                    text_child("secondary_text", ""),
                ]),
            ),
        ),
        (
            "wrong_tag_ok",
            nd(
                "notheme",
                &[("mode", "dark")],
                C::Nodes(vec![text_child("background", "#000")]),
            ),
        ),
        (
            "dup_child_first",
            nd(
                "theme",
                &[("mode", "dark")],
                C::Nodes(vec![
                    text_child("background", "first"),
                    text_child("background", "second"),
                ]),
            ),
        ),
        ("no_content", nd("theme", &[("mode", "dark")], C::None)),
    ];
    for (name, node) in &theme_cases {
        let expect = bot_expect(&BotTheme::try_from_node_ref(&node.as_node_ref()), theme_key);
        reg(
            &mut cases,
            checks,
            "bot.theme_parse",
            &format!("theme_parse_{}", name),
            json!({
                "op": "theme_parse", "input": node_json(node), "expect": expect
            }),
            "bot theme parse matches oracle",
        );
    }
    for (name, node) in theme_cases.iter().filter(|(n, _)| {
        [
            "dark_full",
            "light_partial",
            "other_mode",
            "bytes_text",
            "empty_and_node_text",
        ]
        .contains(n)
    }) {
        let parsed = BotTheme::try_from_node_ref(&node.as_node_ref()).unwrap();
        reg(
            &mut cases,
            checks,
            "bot.theme_build",
            &format!("theme_build_{}", name),
            json!({
                "op": "theme_build", "input": node_json(node), "expect": node_json(&parsed.into_node())
            }),
            "bot theme build matches oracle node",
        );
    }

    let theme_node = nd(
        "theme",
        &[("mode", "dark")],
        C::Nodes(vec![text_child("background", "#000")]),
    );
    let entry_cases: Vec<(&str, Node)> = vec![
        (
            "plain",
            nd("bot", &[("jid", "111@bot"), ("persona_id", "p1")], C::None),
        ),
        (
            "full_v3",
            nd(
                "bot",
                &[
                    ("jid", "222@s.whatsapp.net"),
                    ("persona_id", "p2"),
                    ("card_title", "Title"),
                    ("count", "42"),
                ],
                C::None,
            ),
        ),
        (
            "with_themes",
            nd(
                "bot",
                &[("jid", "333@bot"), ("persona_id", "p3")],
                C::Nodes(vec![
                    theme_node.clone(),
                    nd("theme", &[("mode", "light")], C::Nodes(vec![])),
                ]),
            ),
        ),
        ("missing_jid", nd("bot", &[("persona_id", "p1")], C::None)),
        (
            "bad_jid",
            nd(
                "bot",
                &[("jid", "not a jid@unknownserver"), ("persona_id", "p1")],
                C::None,
            ),
        ),
        ("missing_persona", nd("bot", &[("jid", "111@bot")], C::None)),
        (
            "empty_persona",
            nd("bot", &[("jid", "111@bot"), ("persona_id", "")], C::None),
        ),
        (
            "count_bad",
            nd(
                "bot",
                &[("jid", "111@bot"), ("persona_id", "p"), ("count", "12x")],
                C::None,
            ),
        ),
        (
            "count_plus",
            nd(
                "bot",
                &[("jid", "111@bot"), ("persona_id", "p"), ("count", "+7")],
                C::None,
            ),
        ),
        (
            "count_overflow",
            nd(
                "bot",
                &[
                    ("jid", "111@bot"),
                    ("persona_id", "p"),
                    ("count", "18446744073709551616"),
                ],
                C::None,
            ),
        ),
        (
            "count_max",
            nd(
                "bot",
                &[
                    ("jid", "111@bot"),
                    ("persona_id", "p"),
                    ("count", "18446744073709551615"),
                ],
                C::None,
            ),
        ),
        (
            "theme_bad",
            nd(
                "bot",
                &[("jid", "111@bot"), ("persona_id", "p")],
                C::Nodes(vec![nd("theme", &[], C::None)]),
            ),
        ),
        (
            "device_jid",
            nd("bot", &[("jid", "111:3@bot"), ("persona_id", "p")], C::None),
        ),
        (
            "wrong_tag_ok",
            nd("entry", &[("jid", "111@bot"), ("persona_id", "p")], C::None),
        ),
    ];
    for (name, node) in &entry_cases {
        let expect = bot_expect(
            &BotListEntry::try_from_node_ref(&node.as_node_ref()),
            entry_key,
        );
        reg(
            &mut cases,
            checks,
            "bot.entry_parse",
            &format!("entry_parse_{}", name),
            json!({
                "op": "entry_parse", "input": node_json(node), "expect": expect
            }),
            "bot entry parse matches oracle",
        );
    }
    for (name, node) in entry_cases.iter().filter(|(n, _)| {
        [
            "plain",
            "full_v3",
            "with_themes",
            "empty_persona",
            "count_plus",
            "count_max",
            "device_jid",
        ]
        .contains(n)
    }) {
        let parsed = BotListEntry::try_from_node_ref(&node.as_node_ref()).unwrap();
        reg(
            &mut cases,
            checks,
            "bot.entry_build",
            &format!("entry_build_{}", name),
            json!({
                "op": "entry_build", "input": node_json(node), "expect": node_json(&parsed.into_node())
            }),
            "bot entry build matches oracle node",
        );
    }

    let bot_child =
        |jid_s: &str, persona: &str| nd("bot", &[("jid", jid_s), ("persona_id", persona)], C::None);
    let section_cases: Vec<(&str, Node)> = vec![
        (
            "all_named",
            nd(
                "section",
                &[("type", "all"), ("name", "All bots")],
                C::Nodes(vec![bot_child("111@bot", "p1"), bot_child("222@bot", "p2")]),
            ),
        ),
        (
            "category_display",
            nd(
                "section",
                &[("type", "category"), ("display_type", "hscroll_large")],
                C::Nodes(vec![bot_child("111@bot", "p1")]),
            ),
        ),
        (
            "featured_empty",
            nd("section", &[("type", "featured")], C::Nodes(vec![])),
        ),
        (
            "other_type_display",
            nd(
                "section",
                &[
                    ("type", "new_kind"),
                    ("name", "N"),
                    ("display_type", "grid"),
                ],
                C::Nodes(vec![]),
            ),
        ),
        (
            "missing_type",
            nd("section", &[("name", "N")], C::Nodes(vec![])),
        ),
        (
            "bad_bot",
            nd(
                "section",
                &[("type", "all")],
                C::Nodes(vec![
                    bot_child("111@bot", "p1"),
                    nd("bot", &[("jid", "222@bot")], C::None),
                ]),
            ),
        ),
        (
            "non_bot_children",
            nd(
                "section",
                &[("type", "all")],
                C::Nodes(vec![
                    nd("note", &[], C::Str("x".into())),
                    bot_child("111@bot", "p1"),
                ]),
            ),
        ),
        ("no_content", nd("section", &[("type", "all")], C::None)),
    ];
    for (name, node) in &section_cases {
        let expect = bot_expect(
            &BotListSection::try_from_node_ref(&node.as_node_ref()),
            section_key,
        );
        reg(
            &mut cases,
            checks,
            "bot.section_parse",
            &format!("section_parse_{}", name),
            json!({
                "op": "section_parse", "input": node_json(node), "expect": expect
            }),
            "bot section parse matches oracle",
        );
    }
    for (name, node) in section_cases.iter().filter(|(n, _)| {
        [
            "all_named",
            "category_display",
            "featured_empty",
            "other_type_display",
            "non_bot_children",
        ]
        .contains(n)
    }) {
        let parsed = BotListSection::try_from_node_ref(&node.as_node_ref()).unwrap();
        reg(
            &mut cases,
            checks,
            "bot.section_build",
            &format!("section_build_{}", name),
            json!({
                "op": "section_build", "input": node_json(node), "expect": node_json(&parsed.into_node())
            }),
            "bot section build matches oracle node",
        );
    }

    let default_cases: Vec<(&str, Node)> = vec![
        (
            "plain",
            nd(
                "default",
                &[("jid", "111@bot"), ("persona_id", "p1")],
                C::None,
            ),
        ),
        (
            "wrong_tag",
            nd("bot", &[("jid", "111@bot"), ("persona_id", "p1")], C::None),
        ),
        (
            "missing_jid",
            nd("default", &[("persona_id", "p1")], C::None),
        ),
        (
            "bad_jid",
            nd(
                "default",
                &[("jid", "x@unknownserver"), ("persona_id", "p1")],
                C::None,
            ),
        ),
        (
            "missing_persona",
            nd("default", &[("jid", "111@bot")], C::None),
        ),
        (
            "empty_persona",
            nd(
                "default",
                &[("jid", "111@bot"), ("persona_id", "")],
                C::None,
            ),
        ),
        (
            "device_jid",
            nd(
                "default",
                &[("jid", "111:2@bot"), ("persona_id", "p")],
                C::None,
            ),
        ),
        (
            "extra_attrs",
            nd(
                "default",
                &[("jid", "111@bot"), ("persona_id", "p"), ("card_title", "T")],
                C::None,
            ),
        ),
    ];
    for (name, node) in &default_cases {
        let r = BotDefault::try_from_node_ref(&node.as_node_ref());
        let expect = match &r {
            Ok(v) => json!({"ok": true, "key": default_key(v)}),
            Err(e) => {
                let code = match e {
                    ProtocolNodeError::UnexpectedTag { .. } => "UnexpectedTag",
                    ProtocolNodeError::MissingAttribute { .. } => "MissingAttribute",
                    ProtocolNodeError::Binary(_) => "Binary",
                    _ => "Other",
                };
                json!({"ok": false, "error": {"code": code, "message": e.to_string(), "debug": format!("{:?}", e)}})
            }
        };
        reg(
            &mut cases,
            checks,
            "bot.default_parse",
            &format!("default_parse_{}", name),
            json!({
                "op": "default_parse", "input": node_json(node), "expect": expect
            }),
            "bot default parse matches oracle",
        );
    }
    for (name, jid_s, persona) in [
        ("muse", "1807055946647697@bot", "muse"),
        ("plain", "111@bot", "p1"),
        ("device", "111:2@bot", ""),
    ] {
        let node = BotDefault::new(jid(jid_s), persona.to_string()).into_node();
        reg(
            &mut cases,
            checks,
            "bot.default_build",
            &format!("default_build_{}", name),
            json!({
                "op": "default_build", "input": {"jid": jid_s, "persona_id": persona}, "expect": node_json(&node)
            }),
            "bot default build matches oracle node",
        );
    }

    let default_node = nd(
        "default",
        &[("jid", "111@bot"), ("persona_id", "p1")],
        C::None,
    );
    let section_node = nd(
        "section",
        &[("type", "all"), ("name", "All")],
        C::Nodes(vec![bot_child("111@bot", "p1"), bot_child("222@bot", "p2")]),
    );
    let section2_node = nd(
        "section",
        &[("type", "featured"), ("display_type", "listview")],
        C::Nodes(vec![bot_child("333@bot", "p3")]),
    );
    let list_cases: Vec<(&str, Node)> = vec![
        (
            "v2_full",
            nd(
                "bot",
                &[("v", "2")],
                C::Nodes(vec![default_node.clone(), section_node.clone()]),
            ),
        ),
        (
            "v2_no_default",
            nd("bot", &[("v", "2")], C::Nodes(vec![section_node.clone()])),
        ),
        (
            "v3_full",
            nd(
                "bot",
                &[("v", "3"), ("bhash", "abc123")],
                C::Nodes(vec![section_node.clone(), section2_node.clone()]),
            ),
        ),
        (
            "v3_with_default",
            nd(
                "bot",
                &[("v", "3"), ("bhash", "h")],
                C::Nodes(vec![default_node.clone(), section_node.clone()]),
            ),
        ),
        (
            "v3_no_bhash",
            nd("bot", &[("v", "3")], C::Nodes(vec![section_node.clone()])),
        ),
        (
            "v3_empty_bhash",
            nd("bot", &[("v", "3"), ("bhash", "")], C::Nodes(vec![])),
        ),
        (
            "other_version_bare",
            nd("bot", &[("v", "9")], C::Nodes(vec![])),
        ),
        (
            "other_version_full",
            nd(
                "bot",
                &[("v", "9"), ("bhash", "h")],
                C::Nodes(vec![default_node.clone(), section_node.clone()]),
            ),
        ),
        (
            "missing_v",
            nd("bot", &[], C::Nodes(vec![default_node.clone()])),
        ),
        ("empty_v", nd("bot", &[("v", "")], C::Nodes(vec![]))),
        (
            "bad_default",
            nd(
                "bot",
                &[("v", "2")],
                C::Nodes(vec![
                    nd("default", &[("jid", "111@bot")], C::None),
                    section_node.clone(),
                ]),
            ),
        ),
        (
            "bad_section",
            nd(
                "bot",
                &[("v", "3"), ("bhash", "h")],
                C::Nodes(vec![nd("section", &[], C::None)]),
            ),
        ),
        (
            "v2_bhash_kept",
            nd(
                "bot",
                &[("v", "2"), ("bhash", "h2")],
                C::Nodes(vec![default_node.clone()]),
            ),
        ),
        (
            "dup_default_first",
            nd(
                "bot",
                &[("v", "2")],
                C::Nodes(vec![
                    default_node.clone(),
                    nd(
                        "default",
                        &[("jid", "999@bot"), ("persona_id", "px")],
                        C::None,
                    ),
                ]),
            ),
        ),
        (
            "non_section_children",
            nd(
                "bot",
                &[("v", "3"), ("bhash", "h")],
                C::Nodes(vec![nd("note", &[], C::None), section_node.clone()]),
            ),
        ),
        (
            "no_content_v3",
            nd("bot", &[("v", "3"), ("bhash", "h")], C::None),
        ),
        (
            "wrong_tag_ok",
            nd(
                "directory",
                &[("v", "3"), ("bhash", "h")],
                C::Nodes(vec![section2_node.clone()]),
            ),
        ),
        (
            "v2_default_only",
            nd("bot", &[("v", "2")], C::Nodes(vec![default_node.clone()])),
        ),
    ];
    for (name, node) in &list_cases {
        let expect = bot_expect(&BotList::try_from_node_ref(&node.as_node_ref()), list_key);
        reg(
            &mut cases,
            checks,
            "bot.list_parse",
            &format!("list_parse_{}", name),
            json!({
                "op": "list_parse", "input": node_json(node), "expect": expect
            }),
            "bot list parse matches oracle",
        );
    }
    for (name, node) in list_cases.iter().filter(|(n, _)| {
        [
            "v2_full",
            "v3_full",
            "v3_with_default",
            "other_version_bare",
            "v2_bhash_kept",
            "v2_default_only",
        ]
        .contains(n)
    }) {
        let parsed = BotList::try_from_node_ref(&node.as_node_ref()).unwrap();
        reg(
            &mut cases,
            checks,
            "bot.list_build",
            &format!("list_build_{}", name),
            json!({
                "op": "list_build", "input": node_json(node), "expect": node_json(&parsed.into_node())
            }),
            "bot list build matches oracle node",
        );
    }
    let flatten_cases: Vec<(&str, Node)> = vec![
        (
            "default_in_section",
            nd(
                "bot",
                &[("v", "2")],
                C::Nodes(vec![default_node.clone(), section_node.clone()]),
            ),
        ),
        (
            "default_not_in_section",
            nd(
                "bot",
                &[("v", "2")],
                C::Nodes(vec![
                    nd(
                        "default",
                        &[("jid", "999@bot"), ("persona_id", "pd")],
                        C::None,
                    ),
                    section_node.clone(),
                ]),
            ),
        ),
        (
            "no_default",
            nd(
                "bot",
                &[("v", "3"), ("bhash", "h")],
                C::Nodes(vec![section_node.clone(), section2_node.clone()]),
            ),
        ),
        (
            "empty",
            nd("bot", &[("v", "3"), ("bhash", "h")], C::Nodes(vec![])),
        ),
        (
            "default_only",
            nd("bot", &[("v", "2")], C::Nodes(vec![default_node.clone()])),
        ),
        (
            "dup_bots_kept",
            nd(
                "bot",
                &[("v", "3"), ("bhash", "h")],
                C::Nodes(vec![section_node.clone(), section_node.clone()]),
            ),
        ),
    ];
    for (name, node) in &flatten_cases {
        let list = BotList::try_from_node_ref(&node.as_node_ref()).unwrap();
        let entries: Vec<String> = list.flatten().iter().map(entry_key).collect();
        let key = format!(
            "{}|{}",
            entries.join(";"),
            list.default_jid()
                .map(|j| j.to_string())
                .unwrap_or_else(|| "null".into())
        );
        reg(
            &mut cases,
            checks,
            "bot.flatten",
            &format!("flatten_{}", name),
            json!({
                "op": "flatten", "input": node_json(node), "expect": {"key": key}
            }),
            "bot list flatten and default jid match oracle",
        );
    }

    let spec = GetBotListSpec;
    reg(
        &mut cases,
        checks,
        "bot.spec_build",
        "spec_build",
        json!({
            "op": "spec_build", "expect": query_json(&spec.build_iq())
        }),
        "get bot list spec build matches oracle query",
    );
    let iq_wrap = |child: Node| nd("iq", &[("type", "result")], C::Nodes(vec![child]));
    let spec_cases: Vec<(&str, Node)> = vec![
        (
            "v2",
            iq_wrap(nd(
                "bot",
                &[("v", "2")],
                C::Nodes(vec![default_node.clone(), section_node.clone()]),
            )),
        ),
        (
            "v3",
            iq_wrap(nd(
                "bot",
                &[("v", "3"), ("bhash", "h")],
                C::Nodes(vec![section_node.clone()]),
            )),
        ),
        (
            "missing_bot",
            nd("iq", &[("type", "result")], C::Nodes(vec![])),
        ),
        ("no_content", nd("iq", &[("type", "result")], C::None)),
        (
            "v2_no_default",
            iq_wrap(nd(
                "bot",
                &[("v", "2")],
                C::Nodes(vec![section_node.clone()]),
            )),
        ),
        (
            "bot_not_first",
            nd(
                "iq",
                &[("type", "result")],
                C::Nodes(vec![
                    nd("note", &[], C::None),
                    nd("bot", &[("v", "3"), ("bhash", "h")], C::Nodes(vec![])),
                ]),
            ),
        ),
    ];
    for (name, node) in &spec_cases {
        let expect = bot_expect(&spec.parse_response(&node.as_node_ref()), list_key);
        reg(
            &mut cases,
            checks,
            "bot.spec_parse",
            &format!("spec_parse_{}", name),
            json!({
                "op": "spec_parse", "input": node_json(node), "expect": expect
            }),
            "get bot list spec parse matches oracle",
        );
    }

    for (name, jid_s) in [
        ("muse", "1807055946647697@bot"),
        ("muse_device", "1807055946647697:2@bot"),
        ("pn_same_user", "1807055946647697@s.whatsapp.net"),
        ("other_bot", "999@bot"),
        ("empty_bot", "bot"),
        ("lid_same_user", "1807055946647697@lid"),
    ] {
        reg(
            &mut cases,
            checks,
            "bot.muse_jid",
            &format!("muse_jid_{}", name),
            json!({
                "op": "muse_jid", "input": {"jid": jid_s},
                "expect": {"key": is_muse_bot_jid(&jid(jid_s)).to_string()}
            }),
            "Muse bot jid predicate matches oracle",
        );
    }

    let profile_cases: Vec<(&str, &str)> = vec![
        (
            "full",
            "{\"name\":\"Muse\",\"profile_thumb\":\"https://example.invalid/t.png\"}",
        ),
        ("name_only", "{\"name\":\"Muse\"}"),
        (
            "thumb_only",
            "{\"profile_thumb\":\"https://example.invalid/t.png\"}",
        ),
        ("empty_raw", ""),
        ("blank_raw", "   "),
        ("malformed", "{\"name\":"),
        ("array_root", "[1,2]"),
        ("string_root", "\"Muse\""),
        ("null_root", "null"),
        ("empty_object", "{}"),
        (
            "blank_name_thumb_ok",
            "{\"name\":\"  \",\"profile_thumb\":\"https://example.invalid/t.png\"}",
        ),
        ("non_string_fields", "{\"name\":7,\"profile_thumb\":true}"),
        (
            "kept_as_sent",
            "{\"name\":\" Muse \",\"profile_thumb\":\" https://example.invalid/t.png \"}",
        ),
        ("dup_key_last", "{\"name\":\"First\",\"name\":\"Second\"}"),
        ("extra_fields", "{\"name\":\"Muse\",\"other\":{\"x\":1}}"),
        ("unicode_blank", "{\"name\":\"\\u00a0\\u2003\"}"),
    ];
    for (name, raw) in &profile_cases {
        let key = match HatchBotProfile::parse_ab_prop(raw) {
            Some(p) => format!("{}|{}", ostr(&p.name), ostr(&p.profile_thumb)),
            None => "null".into(),
        };
        reg(
            &mut cases,
            checks,
            "hatch.profile",
            &format!("hatch_profile_{}", name),
            json!({
                "op": "hatch_profile", "input": {"raw": raw}, "expect": {"key": key}
            }),
            "hatch bot profile AB prop parse matches oracle",
        );
    }

    let img = media_json("image", 7, ",\"mime_type\":\"image/jpeg\",\"file_length\":12345,\"url\":\"https://mmg.whatsapp.net/v/t62/x\"");
    let vid = media_json("video", 21, ",\"sidecar_b64\":\"c2lkZQ==\"");
    let avatar = format!("{{\"secure_image\":{},\"secure_video_variants\":[{{\"variant\":\"small\",\"media\":{}}}]}}", img, vid);
    let mut identity_cases: Vec<(&str, String, Option<i64>)> = vec![
        ("name_only", identity_payload("{\"name\":\"Muse\"}", ",\"ts_ms\":1000,\"seq\":3"), None),
        ("full", identity_payload(&format!("{{\"name\":\"Muse\",\"session_id\":\"s1\",\"avatar\":{}}}", avatar), ",\"ts_ms\":2000,\"seq\":4"), None),
        ("fallback_ts", identity_payload("{\"name\":\"Muse\"}", ""), Some(555)),
        ("ts_wins_over_fallback", identity_payload("{\"name\":\"Muse\"}", ",\"ts_ms\":777"), Some(555)),
        ("no_ts_no_fallback", identity_payload("{\"name\":\"Muse\"}", ""), None),
        ("blank_name_no_avatar", identity_payload("{\"name\":\"  \"}", ",\"ts_ms\":1"), None),
        ("empty_inner", identity_payload("{}", ",\"ts_ms\":1"), None),
        ("session_blank_kept", identity_payload("{\"name\":\"Muse\",\"session_id\":\"  \"}", ""), None),
        ("session_empty_dropped", identity_payload("{\"name\":\"Muse\",\"session_id\":\"\"}", ""), None),
        ("ideas_record_ignored", "{\"version\":9,\"payload\":{\"method\":\"ideas.execute.record\"}}".into(), None),
        ("bad_version", "{\"version\":2,\"payload\":{\"event\":\"identity.updated\",\"payload\":{\"name\":\"Muse\"}}}".into(), None),
        ("missing_version", "{\"payload\":{\"event\":\"identity.updated\",\"payload\":{\"name\":\"Muse\"}}}".into(), None),
        ("version_string", "{\"version\":\"1\",\"payload\":{\"event\":\"identity.updated\",\"payload\":{\"name\":\"Muse\"}}}".into(), None),
        ("version_float", "{\"version\":1.0,\"payload\":{\"event\":\"identity.updated\",\"payload\":{\"name\":\"Muse\"}}}".into(), None),
        ("version_negzero", "{\"version\":-0,\"payload\":{\"event\":\"identity.updated\",\"payload\":{\"name\":\"Muse\"}}}".into(), None),
        ("type_req", "{\"version\":1,\"type\":\"req\",\"payload\":{\"event\":\"identity.updated\",\"payload\":{\"name\":\"Muse\"}}}".into(), None),
        ("type_res", "{\"version\":1,\"type\":\"res\",\"payload\":{\"event\":\"identity.updated\",\"payload\":{\"name\":\"Muse\"}}}".into(), None),
        ("payload_missing", "{\"version\":1}".into(), None),
        ("payload_not_object", "{\"version\":1,\"payload\":[1]}".into(), None),
        ("event_missing", "{\"version\":1,\"payload\":{\"payload\":{\"name\":\"Muse\"}}}".into(), None),
        ("event_empty", "{\"version\":1,\"payload\":{\"event\":\"\",\"payload\":{\"name\":\"Muse\"}}}".into(), None),
        ("event_other", "{\"version\":1,\"payload\":{\"event\":\"agent.status\",\"payload\":{\"name\":\"Muse\"}}}".into(), None),
        ("inner_missing", "{\"version\":1,\"payload\":{\"event\":\"identity.updated\"}}".into(), None),
        ("inner_not_object", "{\"version\":1,\"payload\":{\"event\":\"identity.updated\",\"payload\":\"x\"}}".into(), None),
        ("root_array", "[1,2]".into(), None),
        ("root_string", "\"x\"".into(), None),
        ("malformed", "{\"version\":1,".into(), None),
        ("trailing", "{\"version\":1,\"payload\":{\"event\":\"identity.updated\",\"payload\":{\"name\":\"Muse\"}}} extra".into(), None),
        ("ts_float_fallback", identity_payload("{\"name\":\"Muse\"}", ",\"ts_ms\":1.5"), Some(42)),
        ("seq_string", identity_payload("{\"name\":\"Muse\"}", ",\"seq\":\"9\""), None),
        ("seq_negzero", identity_payload("{\"name\":\"Muse\"}", ",\"seq\":-0"), None),
        ("dup_name_last", identity_payload("{\"name\":\"First\",\"name\":\"Second\"}", ""), None),
        ("image_only", identity_payload(&format!("{{\"avatar\":{{\"secure_image\":{}}}}}", img), ",\"ts_ms\":5"), None),
        ("variants_sorted_dup", identity_payload(&format!(
            "{{\"avatar\":{{\"secure_video_variants\":[{{\"variant\":\"zeta\",\"media\":{}}},{{\"variant\":\"alpha\",\"media\":{}}},{{\"variant\":\"zeta\",\"media\":{}}}]}}}}",
            media_json("video", 31, ""), media_json("video", 32, ""), media_json("video", 33, "")
        ), ""), None),
        ("variant_skips", identity_payload(&format!(
            "{{\"name\":\"Muse\",\"avatar\":{{\"secure_video_variants\":[7,{{\"variant\":\"\",\"media\":{}}},{{\"media\":{}}},{{\"variant\":\"ok\"}},{{\"variant\":\"good\",\"media\":{}}}]}}}}",
            vid, vid, vid
        ), ""), None),
        ("media_bad_type", identity_payload(&format!(
            "{{\"name\":\"Muse\",\"avatar\":{{\"secure_image\":{}}}}}",
            media_json("audio", 7, "")
        ), ""), None),
        ("media_bad_b64_char", identity_payload(&format!(
            "{{\"name\":\"Muse\",\"avatar\":{{\"secure_image\":{{\"media_type\":\"image\",\"direct_path\":\"/x\",\"media_key_b64\":\"!!!!\",\"file_enc_sha256_b64\":\"{}\",\"file_sha256_b64\":\"{}\"}}}}}}",
            b64_32(8), b64_32(9)
        ), ""), None),
        ("media_missing_pad", identity_payload(&format!(
            "{{\"name\":\"Muse\",\"avatar\":{{\"secure_image\":{{\"media_type\":\"image\",\"direct_path\":\"/x\",\"media_key_b64\":\"{}\",\"file_enc_sha256_b64\":\"{}\",\"file_sha256_b64\":\"{}\"}}}}}}",
            b64_32(7).trim_end_matches('='), b64_32(8), b64_32(9)
        ), ""), None),
        ("media_short_key", identity_payload(&format!(
            "{{\"name\":\"Muse\",\"avatar\":{{\"secure_image\":{{\"media_type\":\"image\",\"direct_path\":\"/x\",\"media_key_b64\":\"{}\",\"file_enc_sha256_b64\":\"{}\",\"file_sha256_b64\":\"{}\"}}}}}}",
            "AAAAAAAAAAAAAAAAAAAAAA==", b64_32(8), b64_32(9)
        ), ""), None),
        ("media_url_bad_host", identity_payload(&format!(
            "{{\"avatar\":{{\"secure_image\":{}}}}}",
            media_json("image", 7, ",\"url\":\"https://evil.example.invalid/x\"")
        ), ""), None),
        ("media_url_upper_host", identity_payload(&format!(
            "{{\"avatar\":{{\"secure_image\":{}}}}}",
            media_json("image", 7, ",\"url\":\"https://MMG.whatsapp.net/x\"")
        ), ""), None),
        ("media_url_no_path", identity_payload(&format!(
            "{{\"avatar\":{{\"secure_image\":{}}}}}",
            media_json("image", 7, ",\"url\":\"https://mmg.whatsapp.net\"")
        ), ""), None),
        ("media_file_length_float", identity_payload(&format!(
            "{{\"avatar\":{{\"secure_image\":{}}}}}",
            media_json("image", 7, ",\"file_length\":1.5")
        ), ""), None),
        ("avatar_not_object", identity_payload("{\"name\":\"Muse\",\"avatar\":\"x\"}", ""), None),
    ];
    let mut bad_bits = b64_32(7);
    bad_bits.replace_range(42..43, "B");
    identity_cases.push(("media_b64_trailing_bits", identity_payload(&format!(
        "{{\"name\":\"Muse\",\"avatar\":{{\"secure_image\":{{\"media_type\":\"image\",\"direct_path\":\"/x\",\"media_key_b64\":\"{}\",\"file_enc_sha256_b64\":\"{}\",\"file_sha256_b64\":\"{}\"}}}}}}",
        bad_bits, b64_32(8), b64_32(9)
    ), ""), None));
    for (name, payload, fallback) in &identity_cases {
        let r = parse_hatch_identity_update(payload.as_bytes(), *fallback);
        let expect = match &r {
            Ok(Some(u)) => json!({"ok": true, "key": identity_key(u)}),
            Ok(None) => json!({"ok": true, "key": "null"}),
            Err(e) => {
                if hatch_err_code(e) == "InvalidJson" {
                    json!({"ok": false, "error": {"code": "InvalidJson", "diagnostic": true}})
                } else {
                    json!({"ok": false, "error": {"code": hatch_err_code(e), "message": e.to_string(), "debug": format!("{:?}", e)}})
                }
            }
        };
        reg(
            &mut cases,
            checks,
            "hatch.identity",
            &format!("hatch_identity_{}", name),
            json!({
                "op": "hatch_identity",
                "input": {"payload": payload, "fallback": fallback},
                "expect": expect
            }),
            "hatch identity update decode matches oracle",
        );
    }

    write_fixture(
        dir,
        "bot.json",
        &json!({
            "oracle": crate::common::oracle_info(),
            "cases": cases,
        }),
    );
}
