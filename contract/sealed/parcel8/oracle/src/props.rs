use serde_json::{json, Value};
use wacore::iq::abprops::{self, AbDefault, AbProp as CatalogProp, AbPropType};
use wacore::iq::props::{
    AbProp as ExpProp, AbPropConfig, GroupPropsSpec, PropsParseError, PropsResponse, PropsSpec,
    SamplingProp, PROPS_PROTOCOL_VERSION,
};
use wacore::iq::spec::{IqSpec, IqStreamSpec};
use wacore::protocol::ProtocolNode;
use wacore_binary::{Node, NodeStream};
use crate::common::{jid, nd, node_json, Checks, C};
use crate::specs::query_json;

static WEB_HISTORICAL: &[CatalogProp] = &[
    abprops::web::ACP_REMOVAL_EPOCH_TIME, abprops::web::AI_ASSET_REPLACEMENT_ENABLED,
    abprops::web::AI_BIZAI_2WAY_INTEGRATION_ENABLED, abprops::web::AI_CHAT_THREADS_FUZZY_SEARCH_ENABLED,
    abprops::web::AI_CHAT_THREADS_HISTORY_ICON_VARIANT, abprops::web::AI_MODE_SELECTOR_MEDIA_EDITOR_ENABLED,
    abprops::web::APPOINTMENT_BOOKING_BLOKS_ENABLED, abprops::web::BIZ_AI_WEB_ONBOARDING_HANDOFF_KILLSWITCH,
    abprops::web::BR_CONSUMER_PAYMENTS_HOME_WEB_ENABLED, abprops::web::BR_CONSUMER_PIX_ACTIONS_WEB_ENABLED,
    abprops::web::BR_CONSUMER_PIX_GROUPS_WEB_ENABLED, abprops::web::BR_CONSUMER_TRANSACTIONS_DATE_FILTER_WEB_ENABLED,
    abprops::web::CHANNEL_STICKER_PACK_FORWARDING, abprops::web::CTWA_NATIVE_ADS_DETAILED_TARGETING,
    abprops::web::CTWA_WEB_NATIVE_ADS_MVP_QE1_ENABLED, abprops::web::CTWA_WEB_NATIVE_ADS_MVP_QE1_ENABLED_NO_EXPOSURE,
    abprops::web::CTWA_WEB_NATIVE_ADS_MVP_QE2_ENABLED, abprops::web::ENABLE_UWP_SCREEN_SHARE_TEACHING_TIP,
    abprops::web::ENABLE_UWP_SWAP_VIDEO_STREAM, abprops::web::ENABLE_WEB_VOIP_DYNAMIC_FPS_THROTTLE,
    abprops::web::ENABLE_WINDOWS_HYBRID_JUMPLIST_CONTACTS, abprops::web::INTEGRITY_CHECKPOINTS_ENABLED,
    abprops::web::LISTS_SMB_WEB_M2_ENABLED, abprops::web::NOISE_PQ_MODE, abprops::web::REMOVE_DEVICE_PN_DEPENDENCIES,
    abprops::web::SMB_CORE_BIZ_PROFILE_PREVIEW, abprops::web::SMB_CTWA_IREV_LONG_TERM_HOLDOUT_DUMMY_ENABLED,
    abprops::web::SMBA_BUSINESS_BROADCAST_GENAI_SHARE_MESSAGE_HISTORY, abprops::web::UNIFIED_PIN_ADDON_TABLE_ENABLED,
    abprops::web::WA_FOR_WORK_1_TO_1_SHADOW_SEND_ENABLE, abprops::web::WA_SMB_FORWARD_BB_WEB_ENABLED,
    abprops::web::WA_WEB_BLOCKED_PARTICIPANT_CHAT_WARNING, abprops::web::WA_WEB_CHAT_OPEN_OPTIMIZATIONS,
    abprops::web::WA_WEB_DISCUSS_PRIVATELY, abprops::web::WA_WEB_ENABLE_CHAT_THREAD_AND_INFO_STATUS_RING,
    abprops::web::WA_WEB_FREQUENT_REACTIONS_REACTS_AGO_THRESHOLD, abprops::web::WA_WEB_RECONNECT_ANR,
    abprops::web::WA_WEB_RESHARE_POSTER_SIDE_ENABLED, abprops::web::WA_WEB_STATUS_QUESTION_STICKER_REPLY_ENABLED,
    abprops::web::WA_WEB_WAM_FALCO_LOGGING_ENABLED, abprops::web::WEB_CALLING_SPEAKER_STRIP_RESIZE_ENABLED,
    abprops::web::WEB_RATING_AND_REVIEW_ENABLED, abprops::web::WEB_SEND_INVISIBLE_MSG_MAX_GROUP_SIZE,
    abprops::web::WEB_SEND_INVISIBLE_MSG_MIN_GROUP_SIZE, abprops::web::WEB_THREAD_LOADING_INFRA_ENABLED,
    abprops::web::WEB_VOIP_CAPTURE_VIDEO_ROTATION_TYPE, abprops::web::WINDOWS_SS_CAPTURE_DRIVER_TYPE,
];

static GROUP_HISTORICAL: &[CatalogProp] = &[
    abprops::group::GROUP_HISTORY_MESSAGES_TIME_LIMIT_SECS_GROUP_LEVEL,
    abprops::group::GROUP_HISTORY_OUT_OF_WINDOW_PIN_SENDER_GROUP_LEVEL,
];

static HYBRID_HISTORICAL: &[CatalogProp] = &[
    abprops::hybrid::AI_ASSET_REPLACEMENT_ENABLED,
    abprops::hybrid::AI_BIZAI_2WAY_INTEGRATION_ENABLED,
    abprops::hybrid::CTWA_CTX_DISCLOSURE_UPDATE_ENABLED,
    abprops::hybrid::ENABLE_UWP_SCREEN_SHARE_TEACHING_TIP,
    abprops::hybrid::ENABLE_UWP_SWAP_VIDEO_STREAM,
    abprops::hybrid::ENABLE_WINDOWS_HYBRID_JUMPLIST_CONTACTS,
    abprops::hybrid::NOISE_PQ_MODE,
    abprops::hybrid::WINDOWS_SS_CAPTURE_DRIVER_TYPE,
];

static STALE: &[CatalogProp] = &[
    wacore::iq::props::stale::AI_3P_AGENT_LINK_ENABLED,
    wacore::iq::props::stale::LISTS_SMB_WEB_ENABLED,
    wacore::iq::props::stale::SCHEDULED_COMPANION_CONTACT_REFRESH_DAYS,
    wacore::iq::props::stale::SCHEDULED_COMPANION_CONTACT_REFRESH_HOURS,
    wacore::iq::props::stale::SMOOTHIE_PERFORMANCE_MSG_SEND,
    wacore::iq::props::stale::UPDATED_HARMFUL_DOCUMENT_DIALOG,
    wacore::iq::props::stale::PRIVACY_TOKEN_ONLY_CHECK_LID,
    wacore::iq::props::stale::PROFILE_PIC_PRIVACY_TOKEN,
    wacore::iq::props::stale::AI_CHAT_THREADS_INFRA_WEB_ENABLED,
    wacore::iq::props::stale::AI_CHAT_THREADS_WEB_KILLSWITCH_ENABLED,
    wacore::iq::props::stale::AI_CHAT_THREADS_WEB_MSGS_LOAD_LIMIT,
    wacore::iq::props::stale::AI_META_AI_THREAD_CREATION_ENABLED,
    wacore::iq::props::stale::AUTH_AGENT_SOFT_OFFBOARDING_ENABLED,
    wacore::iq::props::stale::BUG_REPORTING_NOT_SHIPPED_YET_ENABLED,
    wacore::iq::props::stale::CHANNELS_PULSE_ON_UNREAD_BADGE_ENABLED,
    wacore::iq::props::stale::CHANNELS_STICKERS_QP_ENABLED,
    wacore::iq::props::stale::CTWA_LEAD_TAXONOMY,
    wacore::iq::props::stale::CTWA_NATIVE_WEB_DRAFT_AD_ENABLED,
    wacore::iq::props::stale::ENABLE_FMX_REDESIGNED_BCC_FOR_METAVERIFIED_BIZ,
    wacore::iq::props::stale::ENABLE_FMX_REDESIGNED_BCC_FOR_SUSPICIOUS_BIZ,
    wacore::iq::props::stale::ENABLE_FMX_REDESIGNED_BCC_FOR_TIER0_BIZ,
    wacore::iq::props::stale::ENABLE_FMX_REDESIGNED_BCC_FOR_TIER1_BIZ,
    wacore::iq::props::stale::ENABLE_FMX_REDESIGNED_BCC_FOR_TIER2_BIZ,
    wacore::iq::props::stale::ENABLE_FMX_REDESIGNED_BCC_FOR_TIER3_BIZ,
    wacore::iq::props::stale::ENABLE_FMX_REDESIGNED_BCC_FOR_UNKNOWN_TIERED_BIZ,
    wacore::iq::props::stale::ENABLE_FMX_REDESIGNED_BCC_FOR_UNTIERED_BIZ,
    wacore::iq::props::stale::ENABLE_WEB_VOIP_VIDEO_RESOLUTION_CAP,
    wacore::iq::props::stale::ENABLE_WEB_VOIP_VIRTUAL_AUDIO_CAPTURE_DRIVER,
    wacore::iq::props::stale::EXPAND_FMX_MEX_SHOULD_USE_FMX_USE_CASE,
    wacore::iq::props::stale::GROUP_FROM_GROUP_MAX_MISSING_PRIVACY_TOKENS,
    wacore::iq::props::stale::INFO_DRAWER_REFRESH,
    wacore::iq::props::stale::INTEGRITY_CHECKPOINTS_DEFAULT_ENABLED,
    wacore::iq::props::stale::INTERACTIVE_BLOKS_WIDGET_WEB_ENABLED,
    wacore::iq::props::stale::INTERACTIVE_RESPONSE_MESSAGE_NATIVE_FLOW_KILLSWITCH,
    wacore::iq::props::stale::KMP_SYNCD_ENGINE_CRYPTO_ENABLED,
    wacore::iq::props::stale::KMP_SYNCD_ENGINE_OUTGOING_PROCESSOR_ENABLED,
    wacore::iq::props::stale::LARGE_SCREENS_NEW_CHAT_BUTTON_VARIANTS,
    wacore::iq::props::stale::NEWSLETTER_STATUS_CREATION_ENABLED,
    wacore::iq::props::stale::RNR_MIN_DAYS_USER_ACTIVE,
    wacore::iq::props::stale::RT_RECEIVER_V3_VALIDATION_ENABLED,
    wacore::iq::props::stale::SMB_BIZ_AI_SUGGESTED_REPLY_PREFETCH,
    wacore::iq::props::stale::SMB_WEB_ENABLE_FB_LINKING,
    wacore::iq::props::stale::STATUS_WEB_RANKING,
    wacore::iq::props::stale::WA_SMB_WEB_LISTS_QUICK_REPLIES_ENABLED,
    wacore::iq::props::stale::WA_WEB_ATTACH_ICON_VARIANT,
    wacore::iq::props::stale::WA_WEB_BIZ_PROFILE_GRAPHQL_MIGRATION_BYPASS_LID_CHECK_DOGFOODING,
    wacore::iq::props::stale::WA_WEB_BLOCKED_PARTICIPANT_CALL_WARNING,
    wacore::iq::props::stale::WA_WEB_BROADCAST_DISAPPEARING_MESSAGES_FIX,
    wacore::iq::props::stale::WA_WEB_CANONICAL_REG_RELOAD_ENABLED,
    wacore::iq::props::stale::WA_WEB_CHANGE_LIST_WDS_SUBMENU,
    wacore::iq::props::stale::WA_WEB_CONTEXT_CARD_VERTICAL_BUTTONS,
    wacore::iq::props::stale::WA_WEB_FAVICON_BADGING_ENABLED,
    wacore::iq::props::stale::WA_WEB_FOCUS_MANAGEMENT_FOR_STATUS_AUDIENCE,
    wacore::iq::props::stale::WA_WEB_FREQUENT_REACTIONS_STORE_ENABLED,
    wacore::iq::props::stale::WA_WEB_FREQUENT_REACTIONS_WEIGHT_REDUCER,
    wacore::iq::props::stale::WA_WEB_INVITE_LINK_PAGE_ENHANCEMENTS,
    wacore::iq::props::stale::WA_WEB_NOTIFY_FOR,
    wacore::iq::props::stale::WA_WEB_SCROLLABLE_REACTION_TRAY_ENABLED,
    wacore::iq::props::stale::WA_WEB_SEARCH_EMOJI_PICKER,
    wacore::iq::props::stale::WA_WEB_SELECT_ALL_CHATS_ENABLED,
    wacore::iq::props::stale::WA_WEB_STARRED_MSGS_SEARCH,
    wacore::iq::props::stale::WA_WEB_STATUS_REACTION_STICKER_REPLY_ENABLED,
    wacore::iq::props::stale::WA_WEB_STATUS_RESHARE_ATTRIBUTION_ENABLED,
    wacore::iq::props::stale::WA_WEBTP_PRELOAD_THUMBNAIL_RENDERER_NO_EXPOSURE,
    wacore::iq::props::stale::WA_WEBTP_THUMBNAIL_RENDERER_MODE,
    wacore::iq::props::stale::WAMO_AGM_ENABLED,
    wacore::iq::props::stale::WAMO_PRIVACY_TOS_SHOW_CHANNELS_NUX_ENABLED,
    wacore::iq::props::stale::WDS_WEB_BADGE,
    wacore::iq::props::stale::WDS_WEB_MENU_REACTION_DETAIL_PANEL_V2,
    wacore::iq::props::stale::WEB_ATTACH_MENU_ADD_DRAWING_ENABLED,
    wacore::iq::props::stale::WEB_BIZ_SIMPLE_SIGNAL_GROUP_ENABLED,
    wacore::iq::props::stale::WEB_BOT_PROFILE_PIC_GQL_MIGRATION_ENABLED,
    wacore::iq::props::stale::WEB_BULK_ADD_CONTACTS_ENABLED,
    wacore::iq::props::stale::WEB_CALLING_ENABLE_ON_WINDOWS,
    wacore::iq::props::stale::WEB_CALLING_FULL_SCREEN_TOGGLE_ENABLED,
    wacore::iq::props::stale::WEB_CHAT_THEME_DRAWER_TITLE,
    wacore::iq::props::stale::WEB_ENABLE_CAMERA_CAPTURE_REFRESH,
    wacore::iq::props::stale::WEB_LOGOUT_UNMIGRATED_COMPANION,
    wacore::iq::props::stale::WEB_MEDIA_WORKER_SPLIT_ENABLED,
    wacore::iq::props::stale::WEB_MEMORY_REDUCTION,
    wacore::iq::props::stale::WEB_MENU_SHARE_GROUP,
    wacore::iq::props::stale::WEB_MSG_INFRA_REMOVE_DEVICES_ON_406_ERROR_ENABLED,
    wacore::iq::props::stale::WEB_NAVIGATION_BAR_UPDATES_TAB,
    wacore::iq::props::stale::WEB_NEW_CHAT_FLOW_REFRESH_VARIANT,
    wacore::iq::props::stale::WEB_OTP_COPY_CODE_DISABLED,
    wacore::iq::props::stale::WEB_READ_SELF_WATERMARK_PROCESSING,
    wacore::iq::props::stale::WEB_TEST_ABPROP_DELETE_ME,
    wacore::iq::props::stale::WEB_WAM_MAX_BUFFER_UPLOAD_SIZE_BYTES,
    wacore::iq::props::stale::WEB_WHATS_NEW_BANNER_SHORT_COOLDOWN,
    wacore::iq::props::stale::GROUP_CALL_MAX_PARTICIPANTS,
];

fn entry_key(registry: &str, e: &CatalogProp) -> String {
    let rendered = match &e.default {
        AbDefault::Bool(b) => b.to_string(),
        AbDefault::Int(n) => n.to_string(),
        AbDefault::Float(f) => format!("{:?}", f),
        AbDefault::Str(s) => s.to_string(),
    };
    format!("{}:{}:{}:{:?}:{}", registry, e.name, e.code, e.value_type, rendered)
}

fn fingerprint(keys: &[String]) -> u64 {
    let mut hash: u64 = 14695981039346656037;
    for key in keys {
        for byte in key.bytes() {
            hash ^= u64::from(byte);
            hash = hash.wrapping_mul(1099511628211);
        }
        hash ^= 10;
        hash = hash.wrapping_mul(1099511628211);
    }
    hash
}

fn opt_str(v: &Option<String>) -> String {
    match v {
        Some(s) => s.clone(),
        None => "null".into(),
    }
}

fn opt_u32(v: &Option<u32>) -> String {
    match v {
        Some(n) => n.to_string(),
        None => "null".into(),
    }
}

fn props_code(e: &PropsParseError) -> &'static str {
    match e {
        PropsParseError::UnexpectedTag { .. } => "UnexpectedTag",
        PropsParseError::MissingAttribute(_) => "MissingAttribute",
        PropsParseError::ZeroCode(_) => "ZeroCode",
        PropsParseError::SamplingWeight(_) => "SamplingWeight",
        PropsParseError::BothCodes(_) => "BothCodes",
        PropsParseError::NeitherCode(_) => "NeitherCode",
        PropsParseError::Integer(_) => "Integer",
        PropsParseError::Structure(_) => "Structure",
        PropsParseError::Binary(_) => "Binary",
        PropsParseError::IncompleteGroupProperty => "IncompleteGroupProperty",
        PropsParseError::InvalidGroupCode => "InvalidGroupCode",
        PropsParseError::ConflictingGroupValues => "ConflictingGroupValues",
        _ => "Other",
    }
}

fn err_expect(e: &PropsParseError) -> Value {
    let code = props_code(e);
    if code == "BothCodes" || code == "NeitherCode" {
        let message = e.to_string();
        let prefix = message.split("(attrs:").next().unwrap().to_string() + "(attrs:";
        return json!({"ok": false, "error": {"code": code, "diagnostic": true, "prefix": prefix}});
    }
    json!({"ok": false, "error": {"code": code, "message": e.to_string(), "debug": format!("{:?}", e)}})
}

fn ok_expect(key: String) -> Value {
    json!({"ok": true, "key": key})
}

fn exp_key(p: &ExpProp) -> String {
    let expo = match p.config_expo_key {
        Some(k) => k.to_string(),
        None => "null".into(),
    };
    format!("{}|{}|{}", p.config_code, p.config_value, expo)
}

fn sampling_key(p: &SamplingProp) -> String {
    format!("{}|{}", p.event_code, p.sampling_weight)
}

fn config_key(c: &AbPropConfig) -> String {
    match c {
        AbPropConfig::Experiment(p) => format!("Experiment:{}", exp_key(p)),
        AbPropConfig::Sampling(p) => format!("Sampling:{}", sampling_key(p)),
    }
}

fn entries_key(entries: &[(u32, wacore_binary::CompactString)]) -> String {
    entries
        .iter()
        .map(|(code, value)| format!("{}={}", code, value))
        .collect::<Vec<_>>()
        .join(",")
}

fn response_key(r: &PropsResponse) -> String {
    format!(
        "{}|{}|{}|{}|{}|{}",
        opt_str(&r.ab_key),
        opt_str(&r.hash),
        opt_u32(&r.refresh),
        opt_u32(&r.refresh_id),
        r.delta_update,
        entries_key(&r.experiment_props)
    )
}

fn prop_node(attrs: &[(&'static str, &str)]) -> Node {
    nd("prop", attrs, C::None)
}

fn iq_with(children: Vec<Node>) -> Node {
    nd("iq", &[("type", "result")], C::Nodes(children))
}

fn props_node(attrs: &[(&'static str, &str)], children: Vec<Node>) -> Node {
    nd("props", attrs, C::Nodes(children))
}

fn streamed(spec: &PropsSpec, iq: &Node) -> Result<PropsResponse, PropsParseError> {
    let packed = wacore_binary::marshal::marshal(iq).unwrap();
    let mut stream = NodeStream::from_packed(&packed).unwrap();
    stream.open().unwrap().expect("root");
    spec.consume_response(&mut stream)
}

pub fn gen(dir: &std::path::Path, checks: &mut Checks) {
    let mut cases: Vec<Value> = Vec::new();

    // Catalog fingerprints.
    let web_all: Vec<&CatalogProp> = abprops::web::ALL.iter().collect();
    let group_all: Vec<&CatalogProp> = abprops::group::ALL.iter().collect();
    let hybrid_all: Vec<&CatalogProp> = abprops::hybrid::ALL.iter().collect();
    let all_flat: Vec<&CatalogProp> = abprops::ALL.iter().flat_map(|s| s.iter()).collect();
    let hist_all: Vec<(&str, &CatalogProp)> = WEB_HISTORICAL
        .iter()
        .map(|e| ("web", e))
        .chain(GROUP_HISTORICAL.iter().map(|e| ("group", e)))
        .chain(HYBRID_HISTORICAL.iter().map(|e| ("hybrid", e)))
        .collect();
    let watched: Vec<(&str, &CatalogProp)> = wacore::iq::props::WATCHED
        .iter()
        .enumerate()
        .map(|(i, e)| (if i < 38 { "web" } else { "stale" }, e))
        .collect();

    let catalog_lists: Vec<(&str, Vec<String>)> = vec![
        ("web_all", web_all.iter().map(|e| entry_key("web", e)).collect()),
        ("group_all", group_all.iter().map(|e| entry_key("group", e)).collect()),
        ("hybrid_all", hybrid_all.iter().map(|e| entry_key("hybrid", e)).collect()),
        (
            "all",
            abprops::ALL
                .iter()
                .zip(["web", "group", "hybrid"])
                .flat_map(|(slice, reg)| slice.iter().map(move |e| entry_key(reg, e)))
                .collect(),
        ),
        ("web_historical", WEB_HISTORICAL.iter().map(|e| entry_key("web", e)).collect()),
        ("group_historical", GROUP_HISTORICAL.iter().map(|e| entry_key("group", e)).collect()),
        ("hybrid_historical", HYBRID_HISTORICAL.iter().map(|e| entry_key("hybrid", e)).collect()),
        ("historical", hist_all.iter().map(|(r, e)| entry_key(r, e)).collect()),
        ("stale", STALE.iter().map(|e| entry_key("stale", e)).collect()),
        ("watched", watched.iter().map(|(r, e)| entry_key(r, e)).collect()),
    ];
    for (name, keys) in &catalog_lists {
        let expect = format!("{}:{}", keys.len(), fingerprint(keys));
        let id = format!("props.catalog_{}", name);
        cases.push(json!({"id": id, "op": "catalog", "input": {"list": name}, "expect": ok_expect(expect)}));
        checks.reg("props.catalog", "props.json", Some(&format!("props.catalog_{}", name)), "catalog list length and fingerprint match oracle");
    }

    // Catalog lookups.
    let mut lookups: Vec<Value> = Vec::new();
    let mut push_lookup = |id: &str, input: Value, found: Option<String>| {
        let key = found.unwrap_or_else(|| "null".into());
        lookups.push(json!({"id": format!("props.catalog_lookup_{}", id), "op": "catalog_lookup", "input": input, "expect": ok_expect(key)}));
    };
    let web_mid = web_all[web_all.len() / 2];
    let web_first = web_all[0];
    let web_last = web_all[web_all.len() - 1];
    let group_first = group_all[0];
    let hybrid_only = hybrid_all
        .iter()
        .find(|e| !web_all.iter().any(|w| w.name == e.name))
        .unwrap();
    let float_web = web_all.iter().find(|e| e.value_type == AbPropType::Float).unwrap();
    let str_web = web_all.iter().find(|e| e.value_type == AbPropType::Str).unwrap();
    let shared = web_all
        .iter()
        .find(|e| hybrid_all.iter().any(|h| h.code == e.code))
        .unwrap();
    push_lookup("name_web_first", json!({"mode": "name", "list": "web_all", "name": web_first.name}), Some(entry_key("web", web_first)));
    push_lookup("name_web_mid", json!({"mode": "name", "list": "web_all", "name": web_mid.name}), Some(entry_key("web", web_mid)));
    push_lookup("name_web_last", json!({"mode": "name", "list": "web_all", "name": web_last.name}), Some(entry_key("web", web_last)));
    push_lookup("name_group_first", json!({"mode": "name", "list": "group_all", "name": group_first.name}), Some(entry_key("group", group_first)));
    push_lookup("name_hybrid_only", json!({"mode": "name", "list": "hybrid_all", "name": hybrid_only.name}), Some(entry_key("hybrid", hybrid_only)));
    push_lookup("name_hybrid_only_in_web", json!({"mode": "name", "list": "web_all", "name": hybrid_only.name}), None);
    push_lookup("name_web_float", json!({"mode": "name", "list": "web_all", "name": float_web.name}), Some(entry_key("web", float_web)));
    push_lookup("name_web_str", json!({"mode": "name", "list": "web_all", "name": str_web.name}), Some(entry_key("web", str_web)));
    push_lookup("name_stale_first", json!({"mode": "name", "list": "stale", "name": STALE[0].name}), Some(entry_key("stale", &STALE[0])));
    push_lookup("name_absent", json!({"mode": "name", "list": "web_all", "name": "no_such_prop"}), None);
    push_lookup("code_web_mid", json!({"mode": "code", "list": "web_all", "code": web_mid.code}), Some(entry_key("web", web_mid)));
    push_lookup("code_shared_web", json!({"mode": "code", "list": "web_all", "code": shared.code}), Some(entry_key("web", shared)));
    let shared_hybrid = hybrid_all.iter().find(|h| h.code == shared.code).unwrap();
    push_lookup("code_shared_hybrid", json!({"mode": "code", "list": "hybrid_all", "code": shared.code}), Some(entry_key("hybrid", shared_hybrid)));
    push_lookup("code_absent_zero", json!({"mode": "code", "list": "web_all", "code": 0}), None);
    push_lookup("code_absent_max", json!({"mode": "code", "list": "group_all", "code": 4294967295_u32}), None);
    push_lookup("const_web_hist_first", json!({"mode": "const_name", "registry": "web", "name": WEB_HISTORICAL[0].name}), Some(entry_key("web", &WEB_HISTORICAL[0])));
    push_lookup("const_web_hist_last", json!({"mode": "const_name", "registry": "web", "name": WEB_HISTORICAL[WEB_HISTORICAL.len() - 1].name}), Some(entry_key("web", &WEB_HISTORICAL[WEB_HISTORICAL.len() - 1])));
    push_lookup("const_group_hist_first", json!({"mode": "const_name", "registry": "group", "name": GROUP_HISTORICAL[0].name}), Some(entry_key("group", &GROUP_HISTORICAL[0])));
    push_lookup("const_hybrid_hist_mid", json!({"mode": "const_name", "registry": "hybrid", "name": HYBRID_HISTORICAL[2].name}), Some(entry_key("hybrid", &HYBRID_HISTORICAL[2])));
    push_lookup("const_web_all_mid", json!({"mode": "const_name", "registry": "web", "name": web_mid.name}), Some(entry_key("web", web_mid)));
    push_lookup("const_stale_pic", json!({"mode": "const_name", "registry": "stale", "name": wacore::iq::props::stale::PROFILE_PIC_PRIVACY_TOKEN.name}), Some(entry_key("stale", &wacore::iq::props::stale::PROFILE_PIC_PRIVACY_TOKEN)));
    push_lookup("const_absent", json!({"mode": "const_name", "registry": "web", "name": "no_such_prop"}), None);
    push_lookup("const_code_group_hist", json!({"mode": "const_code", "registry": "group", "code": GROUP_HISTORICAL[0].code}), Some(entry_key("group", &GROUP_HISTORICAL[0])));
    push_lookup("const_code_web_hist", json!({"mode": "const_code", "registry": "web", "code": WEB_HISTORICAL[0].code}), Some(entry_key("web", &WEB_HISTORICAL[0])));
    for case in &lookups {
        checks.reg("props.catalog_lookup", "props.json", Some(case["id"].as_str().unwrap()), "catalog lookup matches oracle entry");
    }
    cases.extend(lookups);

    // Type debug table.
    let type_table: Vec<Value> = [AbPropType::Bool, AbPropType::Int, AbPropType::Float, AbPropType::Str]
        .iter()
        .map(|t| json!({"input": format!("{:?}", t), "debug": format!("{:?}", t)}))
        .collect();
    cases.push(json!({"id": "props.type_debug_table", "op": "type_debug", "table": type_table}));
    checks.reg("props.type_debug", "props.json", Some("props.type_debug_table"), "AB prop type debug names match oracle");

    // Constants.
    let const_key = format!(
        "{}|{}|{}|{}|{}|{}|{}|{}|{}",
        wacore::iq::props::PROPS_NAMESPACE,
        PROPS_PROTOCOL_VERSION,
        web_all.len(),
        group_all.len(),
        hybrid_all.len(),
        all_flat.len(),
        WEB_HISTORICAL.len() + GROUP_HISTORICAL.len() + HYBRID_HISTORICAL.len(),
        STALE.len(),
        wacore::iq::props::WATCHED.len()
    );
    cases.push(json!({"id": "props.constants_table", "op": "constants", "expect": ok_expect(const_key)}));
    checks.reg("props.constants", "props.json", Some("props.constants_table"), "props namespace, protocol version and catalog counts match oracle");

    // Experiment build.
    let exp_builds: Vec<(&str, ExpProp)> = vec![
        ("basic", ExpProp { config_code: 123, config_value: "test_value".into(), config_expo_key: Some(456) }),
        ("no_expo", ExpProp { config_code: 789, config_value: "another_value".into(), config_expo_key: None }),
        ("empty_value", ExpProp { config_code: 1, config_value: "".into(), config_expo_key: None }),
        ("zero_code", ExpProp { config_code: 0, config_value: "z".into(), config_expo_key: Some(7) }),
    ];
    for (name, prop) in exp_builds {
        let id = format!("props.experiment_build_{}", name);
        cases.push(json!({"id": id, "op": "experiment_build", "input": {"code": prop.config_code, "value": prop.config_value.to_string(), "expo_key": prop.config_expo_key}, "expect": node_json(&prop.into_node())}));
        checks.reg("props.experiment_build", "props.json", Some(&format!("props.experiment_build_{}", name)), "experiment prop build matches oracle node");
    }

    // Experiment parse.
    let exp_parses: Vec<(&str, Node)> = vec![
        ("ok_basic", prop_node(&[("config_code", "100"), ("config_value", "enabled")])),
        ("ok_expo", prop_node(&[("config_code", "200"), ("config_value", "disabled"), ("config_expo_key", "5")])),
        ("expo_bad_absent", prop_node(&[("config_code", "200"), ("config_value", "v"), ("config_expo_key", "x")])),
        ("expo_overflow_absent", prop_node(&[("config_code", "200"), ("config_value", "v"), ("config_expo_key", "4294967296")])),
        ("expo_empty_absent", prop_node(&[("config_code", "200"), ("config_value", "v"), ("config_expo_key", "")])),
        ("missing_code", prop_node(&[("config_value", "v")])),
        ("zero_code", prop_node(&[("config_code", "0"), ("config_value", "v")])),
        ("bad_code_alpha", prop_node(&[("config_code", "abc"), ("config_value", "v")])),
        ("bad_code_empty", prop_node(&[("config_code", ""), ("config_value", "v")])),
        ("bad_code_overflow", prop_node(&[("config_code", "4294967296"), ("config_value", "v")])),
        ("code_plus", prop_node(&[("config_code", "+42"), ("config_value", "v")])),
        ("code_negative", prop_node(&[("config_code", "-1"), ("config_value", "v")])),
        ("missing_value", prop_node(&[("config_code", "10")])),
        ("wrong_tag", nd("xprop", &[("config_code", "10"), ("config_value", "v")], C::None)),
    ];
    for (name, node) in exp_parses {
        let expect = match ExpProp::try_from_node_ref(&node.as_node_ref()) {
            Ok(p) => ok_expect(exp_key(&p)),
            Err(e) => err_expect(&e),
        };
        cases.push(json!({"id": format!("props.experiment_parse_{}", name), "op": "experiment_parse", "input": node_json(&node), "expect": expect}));
        checks.reg("props.experiment_parse", "props.json", Some(&format!("props.experiment_parse_{}", name)), "experiment prop parse matches oracle");
    }

    // Sampling build and parse.
    let sampling_builds: Vec<(&str, SamplingProp)> = vec![
        ("negative", SamplingProp { event_code: 5138, sampling_weight: -1 }),
        ("at_max", SamplingProp { event_code: 42, sampling_weight: 10000 }),
    ];
    for (name, prop) in sampling_builds {
        cases.push(json!({"id": format!("props.sampling_build_{}", name), "op": "sampling_build", "input": {"event_code": prop.event_code, "weight": prop.sampling_weight}, "expect": node_json(&prop.clone().into_node())}));
        checks.reg("props.sampling_build", "props.json", Some(&format!("props.sampling_build_{}", name)), "sampling prop build matches oracle node");
    }
    let sampling_parses: Vec<(&str, Node)> = vec![
        ("ok_negative", prop_node(&[("event_code", "5138"), ("sampling_weight", "-1")])),
        ("ok_at_max", prop_node(&[("event_code", "1"), ("sampling_weight", "10000")])),
        ("ok_at_min", prop_node(&[("event_code", "1"), ("sampling_weight", "-10000")])),
        ("above_max", prop_node(&[("event_code", "1"), ("sampling_weight", "10001")])),
        ("below_min", prop_node(&[("event_code", "1"), ("sampling_weight", "-10001")])),
        ("missing_event", prop_node(&[("sampling_weight", "5")])),
        ("zero_event", prop_node(&[("event_code", "0"), ("sampling_weight", "5")])),
        ("bad_event", prop_node(&[("event_code", "x"), ("sampling_weight", "5")])),
        ("missing_weight", prop_node(&[("event_code", "9")])),
        ("bad_weight", prop_node(&[("event_code", "9"), ("sampling_weight", "1.5")])),
        ("weight_pos_overflow", prop_node(&[("event_code", "9"), ("sampling_weight", "2147483648")])),
        ("weight_neg_overflow", prop_node(&[("event_code", "9"), ("sampling_weight", "-2147483649")])),
        ("weight_plus", prop_node(&[("event_code", "9"), ("sampling_weight", "+33")])),
        ("wrong_tag", nd("xprop", &[("event_code", "9"), ("sampling_weight", "5")], C::None)),
    ];
    for (name, node) in sampling_parses {
        let expect = match SamplingProp::try_from_node_ref(&node.as_node_ref()) {
            Ok(p) => ok_expect(sampling_key(&p)),
            Err(e) => err_expect(&e),
        };
        cases.push(json!({"id": format!("props.sampling_parse_{}", name), "op": "sampling_parse", "input": node_json(&node), "expect": expect}));
        checks.reg("props.sampling_parse", "props.json", Some(&format!("props.sampling_parse_{}", name)), "sampling prop parse matches oracle");
    }

    // Config build and parse.
    let config_builds: Vec<(&str, AbPropConfig, Value)> = vec![
        (
            "experiment",
            AbPropConfig::Experiment(ExpProp { config_code: 77, config_value: "cfg".into(), config_expo_key: None }),
            json!({"branch": "experiment", "code": 77, "value": "cfg", "expo_key": null}),
        ),
        (
            "sampling",
            AbPropConfig::Sampling(SamplingProp { event_code: 88, sampling_weight: 250 }),
            json!({"branch": "sampling", "event_code": 88, "weight": 250}),
        ),
    ];
    for (name, config, input) in config_builds {
        cases.push(json!({"id": format!("props.config_build_{}", name), "op": "config_build", "input": input, "expect": node_json(&config.clone().into_node())}));
        checks.reg("props.config_build", "props.json", Some(&format!("props.config_build_{}", name)), "config prop build matches oracle node");
    }
    let config_parses: Vec<(&str, Node)> = vec![
        ("ok_experiment", prop_node(&[("config_code", "31"), ("config_value", "on"), ("config_expo_key", "2")])),
        ("ok_sampling", prop_node(&[("event_code", "41"), ("sampling_weight", "-3")])),
        ("both_codes", prop_node(&[("config_code", "1"), ("event_code", "2"), ("config_value", "v"), ("sampling_weight", "5")])),
        ("neither_code", prop_node(&[("other", "x"), ("config_value", "v")])),
        ("wrong_tag", nd("props", &[("config_code", "1")], C::None)),
        ("experiment_bad_code", prop_node(&[("config_code", "x"), ("config_value", "v")])),
        ("experiment_missing_value", prop_node(&[("config_code", "31")])),
        ("sampling_weight_range", prop_node(&[("event_code", "41"), ("sampling_weight", "20000")])),
    ];
    for (name, node) in config_parses {
        let expect = match AbPropConfig::try_from_node_ref(&node.as_node_ref()) {
            Ok(c) => ok_expect(config_key(&c)),
            Err(e) => err_expect(&e),
        };
        cases.push(json!({"id": format!("props.config_parse_{}", name), "op": "config_parse", "input": node_json(&node), "expect": expect}));
        checks.reg("props.config_parse", "props.json", Some(&format!("props.config_parse_{}", name)), "config prop parse matches oracle");
    }

    // Response build.
    let response_builds: Vec<(&str, PropsResponse, Value)> = vec![
        (
            "full",
            PropsResponse {
                ab_key: Some("test_ab_key".into()),
                hash: Some("hash123".into()),
                refresh: Some(7200),
                refresh_id: Some(42),
                delta_update: true,
                experiment_props: vec![(100, "value1".into()), (200, "value2".into())],
            },
            json!({"ab_key": "test_ab_key", "hash": "hash123", "refresh": 7200, "refresh_id": 42, "delta_update": true, "entries": [["100", "value1"], ["200", "value2"]]}),
        ),
        (
            "minimal",
            PropsResponse::default(),
            json!({"ab_key": null, "hash": null, "refresh": null, "refresh_id": null, "delta_update": false, "entries": []}),
        ),
        (
            "delta_no_optionals",
            PropsResponse { delta_update: true, experiment_props: vec![(11262, "1".into()), (11103, "0".into())], ..Default::default() },
            json!({"ab_key": null, "hash": null, "refresh": null, "refresh_id": null, "delta_update": true, "entries": [["11262", "1"], ["11103", "0"]]}),
        ),
    ];
    for (name, response, input) in response_builds {
        cases.push(json!({"id": format!("props.response_build_{}", name), "op": "response_build", "input": input, "expect": node_json(&response.clone().into_node())}));
        checks.reg("props.response_build", "props.json", Some(&format!("props.response_build_{}", name)), "props response build matches oracle node");
    }

    // Response parse.
    let full_children: Vec<Node> = vec![
        prop_node(&[("config_code", "100"), ("config_value", "enabled")]),
        prop_node(&[("event_code", "5138"), ("sampling_weight", "-1")]),
        prop_node(&[("config_code", "200"), ("config_value", "disabled"), ("config_expo_key", "5")]),
    ];
    let response_parses: Vec<(&str, Node)> = vec![
        (
            "full",
            props_node(
                &[("protocol", "1"), ("ab_key", "test_key"), ("hash", "abcdef"), ("refresh", "3600"), ("refresh_id", "123")],
                full_children.clone(),
            ),
        ),
        ("delta_true", props_node(&[("protocol", "1"), ("delta_update", "true")], vec![])),
        ("delta_other", props_node(&[("delta_update", "yes"), ("refresh", "0")], vec![])),
        ("refresh_bad", props_node(&[("refresh", "soon"), ("refresh_id", "12x")], vec![])),
        ("refresh_overflow", props_node(&[("refresh", "4294967296")], vec![])),
        ("refresh_plus", props_node(&[("refresh", "+60"), ("refresh_id", "+7")], vec![])),
        (
            "skipped_entries",
            props_node(
                &[("hash", "h")],
                vec![
                    prop_node(&[("config_code", "0"), ("config_value", "zero")]),
                    prop_node(&[("config_code", "bad"), ("config_value", "bad")]),
                    prop_node(&[("config_code", "55")]),
                    prop_node(&[("config_value", "nocode")]),
                    prop_node(&[("config_code", "56"), ("config_value", "kept")]),
                    nd("other", &[("config_code", "57"), ("config_value", "ignored")], C::None),
                ],
            ),
        ),
        ("minimal", props_node(&[], vec![])),
        ("string_content", nd("props", &[("hash", "hh")], C::Str("text".into()))),
        ("wrong_tag", nd("prop", &[("config_code", "1"), ("config_value", "v")], C::None)),
    ];
    for (name, node) in response_parses {
        let expect = match PropsResponse::try_from_node_ref(&node.as_node_ref()) {
            Ok(r) => ok_expect(response_key(&r)),
            Err(e) => err_expect(&e),
        };
        cases.push(json!({"id": format!("props.response_parse_{}", name), "op": "response_parse", "input": node_json(&node), "expect": expect}));
        checks.reg("props.response_parse", "props.json", Some(&format!("props.response_parse_{}", name)), "props response parse matches oracle");
    }

    // Spec build.
    let spec_builds: Vec<(&str, PropsSpec, Value)> = vec![
        ("new", PropsSpec::new(), json!({"hash": null, "refresh_id": null, "retain": null})),
        ("with_hash", PropsSpec::with_hash("abc123"), json!({"hash": "abc123", "refresh_id": null, "retain": null})),
        ("with_refresh_id", PropsSpec::with_refresh_id(42), json!({"hash": null, "refresh_id": 42, "retain": null})),
        (
            "both",
            PropsSpec { hash: Some("h9".into()), refresh_id: Some(9), retain: None },
            json!({"hash": "h9", "refresh_id": 9, "retain": null}),
        ),
        (
            "retain_ignored",
            PropsSpec::with_hash("h9").retaining([1, 2]),
            json!({"hash": "h9", "refresh_id": null, "retain": [1, 2]}),
        ),
    ];
    for (name, spec, input) in spec_builds {
        cases.push(json!({"id": format!("props.spec_build_{}", name), "op": "spec_build", "input": input, "expect": query_json(&spec.build_iq())}));
        checks.reg("props.spec_build", "props.json", Some(&format!("props.spec_build_{}", name)), "props spec build matches oracle query");
    }

    // Spec parse.
    let spec_parse_cases: Vec<(&str, PropsSpec, Node, Value)> = vec![
        (
            "basic",
            PropsSpec::new(),
            iq_with(vec![props_node(
                &[("protocol", "1"), ("ab_key", "test_key"), ("hash", "abcdef"), ("refresh", "3600"), ("refresh_id", "123")],
                full_children.clone(),
            )]),
            json!({"retain": null}),
        ),
        (
            "retain_subset",
            PropsSpec::new().retaining([200, 999]),
            iq_with(vec![props_node(&[], full_children.clone())]),
            json!({"retain": [200, 999]}),
        ),
        (
            "retain_empty",
            PropsSpec::new().retaining([] as [u32; 0]),
            iq_with(vec![props_node(&[], full_children.clone())]),
            json!({"retain": []}),
        ),
        (
            "sibling_before_props",
            PropsSpec::new(),
            iq_with(vec![nd("unrelated", &[], C::None), props_node(&[("hash", "hh")], vec![prop_node(&[("config_code", "5"), ("config_value", "v")])])]),
            json!({"retain": null}),
        ),
        (
            "missing_props",
            PropsSpec::new(),
            iq_with(vec![nd("unrelated", &[], C::None)]),
            json!({"retain": null}),
        ),
        (
            "props_itself",
            PropsSpec::new(),
            props_node(&[("hash", "hh")], vec![]),
            json!({"retain": null}),
        ),
    ];
    for (name, spec, node, extra) in spec_parse_cases {
        let expect = match spec.parse_response(&node.as_node_ref()) {
            Ok(r) => ok_expect(response_key(&r)),
            Err(e) => err_expect(&e),
        };
        cases.push(json!({"id": format!("props.spec_parse_{}", name), "op": "spec_parse", "input": {"node": node_json(&node), "retain": extra["retain"].clone()}, "expect": expect}));
        checks.reg("props.spec_parse", "props.json", Some(&format!("props.spec_parse_{}", name)), "props spec parse matches oracle");
    }

    // Stream consume.
    let stream_children: Vec<Node> = vec![
        prop_node(&[("config_code", "1"), ("config_value", "v1")]),
        prop_node(&[("event_code", "1"), ("sampling_weight", "100")]),
        prop_node(&[("config_code", "2"), ("config_value", "v2")]),
        prop_node(&[("config_code", "3"), ("config_value", "v3")]),
    ];
    let stream_cases: Vec<(&str, PropsSpec, Node, Value)> = vec![
        (
            "leading_sibling",
            PropsSpec::new(),
            iq_with(vec![
                nd("unrelated", &[], C::None),
                props_node(
                    &[("protocol", "1"), ("ab_key", "key"), ("hash", "h1"), ("refresh", "3600"), ("refresh_id", "5"), ("delta_update", "false")],
                    stream_children.clone(),
                ),
            ]),
            json!({"retain": null}),
        ),
        (
            "retain_subset",
            PropsSpec::new().retaining([3, 999]),
            iq_with(vec![props_node(&[("hash", "h1")], stream_children.clone())]),
            json!({"retain": [3, 999]}),
        ),
        (
            "missing_props",
            PropsSpec::new(),
            iq_with(vec![nd("unrelated", &[], C::None)]),
            json!({"retain": null}),
        ),
        ("no_children", PropsSpec::new(), iq_with(vec![]), json!({"retain": null})),
        (
            "second_props_ignored",
            PropsSpec::new(),
            iq_with(vec![
                props_node(&[("hash", "first")], vec![prop_node(&[("config_code", "8"), ("config_value", "a")])]),
                props_node(&[("hash", "second")], vec![prop_node(&[("config_code", "9"), ("config_value", "b")])]),
            ]),
            json!({"retain": null}),
        ),
        (
            "skipped_and_bad_header",
            PropsSpec::new(),
            iq_with(vec![props_node(
                &[("refresh", "soon"), ("delta_update", "true")],
                vec![
                    prop_node(&[("config_code", "0"), ("config_value", "zero")]),
                    prop_node(&[("config_code", "bad"), ("config_value", "bad")]),
                    prop_node(&[("config_code", "12")]),
                    prop_node(&[("config_code", "13"), ("config_value", "kept")]),
                ],
            )]),
            json!({"retain": null}),
        ),
    ];
    for (name, spec, node, extra) in stream_cases {
        let siblings: Vec<Value> = match &node.content {
            Some(wacore_binary::NodeContent::Nodes(children)) => children.iter().map(node_json).collect(),
            _ => vec![],
        };
        let expect = match streamed(&spec, &node) {
            Ok(r) => ok_expect(response_key(&r)),
            Err(e) => err_expect(&e),
        };
        cases.push(json!({"id": format!("props.stream_consume_{}", name), "op": "stream_consume", "input": {"siblings": siblings, "retain": extra["retain"].clone()}, "expect": expect}));
        checks.reg("props.stream_consume", "props.json", Some(&format!("props.stream_consume_{}", name)), "props stream consume matches oracle");
    }

    // Group props build and parse.
    let group_jid = jid("120363000000000001@g.us");
    let group_builds: Vec<(&str, Value)> = vec![
        ("basic", json!({"group": "120363000000000001@g.us"})),
        ("other", json!({"group": "12345-678@g.us"})),
    ];
    for (name, input) in group_builds {
        let g = jid(input["group"].as_str().unwrap());
        let spec = GroupPropsSpec::new(&g);
        cases.push(json!({"id": format!("props.group_build_{}", name), "op": "group_build", "input": input, "expect": query_json(&spec.build_iq())}));
        checks.reg("props.group_build", "props.json", Some(&format!("props.group_build_{}", name)), "group props build matches oracle query");
    }
    let group_spec = GroupPropsSpec::new(&group_jid);
    let group_key = |r: &wacore::iq::props::GroupPropsResponse| -> String {
        format!("{}|{}", opt_str(&r.hash), entries_key(&r.experiment_props))
    };
    let group_parses: Vec<(&str, Node)> = vec![
        (
            "ok_sampling_ignored",
            iq_with(vec![props_node(
                &[("hash", "group-hash")],
                vec![
                    prop_node(&[("config_code", "23245"), ("config_value", "1")]),
                    prop_node(&[("event_code", "5138"), ("sampling_weight", "-1")]),
                ],
            )]),
        ),
        ("hash_absent", iq_with(vec![props_node(&[], vec![prop_node(&[("config_code", "7"), ("config_value", "x")])])])),
        ("missing_props", iq_with(vec![nd("unrelated", &[], C::None)])),
        ("incomplete_code_only", iq_with(vec![props_node(&[], vec![prop_node(&[("config_code", "26270")])])])),
        ("incomplete_value_only", iq_with(vec![props_node(&[], vec![prop_node(&[("config_value", "1")])])])),
        ("bad_code", iq_with(vec![props_node(&[], vec![prop_node(&[("config_code", "invalid"), ("config_value", "1")])])])),
        ("zero_code", iq_with(vec![props_node(&[], vec![prop_node(&[("config_code", "0"), ("config_value", "1")])])])),
        (
            "duplicate_same_ok",
            iq_with(vec![props_node(
                &[],
                vec![
                    prop_node(&[("config_code", "26270"), ("config_value", "1")]),
                    prop_node(&[("config_code", "26270"), ("config_value", "1")]),
                ],
            )]),
        ),
        (
            "duplicate_conflict",
            iq_with(vec![props_node(
                &[],
                vec![
                    prop_node(&[("config_code", "26270"), ("config_value", "1")]),
                    prop_node(&[("config_code", "26270"), ("config_value", "0")]),
                ],
            )]),
        ),
        (
            "empty_prop_skipped",
            iq_with(vec![props_node(
                &[],
                vec![
                    prop_node(&[]),
                    prop_node(&[("config_code", "9"), ("config_value", "kept")]),
                    nd("other", &[("config_code", "10")], C::None),
                ],
            )]),
        ),
        (
            "order_preserved",
            iq_with(vec![props_node(
                &[("hash", "hh")],
                vec![
                    prop_node(&[("config_code", "30"), ("config_value", "c")]),
                    prop_node(&[("config_code", "10"), ("config_value", "a")]),
                    prop_node(&[("config_code", "20"), ("config_value", "b")]),
                ],
            )]),
        ),
        (
            "conflict_after_valid",
            iq_with(vec![props_node(
                &[],
                vec![
                    prop_node(&[("config_code", "1"), ("config_value", "a")]),
                    prop_node(&[("config_code", "2"), ("config_value", "b")]),
                    prop_node(&[("config_code", "1"), ("config_value", "changed")]),
                ],
            )]),
        ),
    ];
    for (name, node) in group_parses {
        let expect = match group_spec.parse_response(&node.as_node_ref()) {
            Ok(r) => ok_expect(group_key(&r)),
            Err(e) => err_expect(&e),
        };
        cases.push(json!({"id": format!("props.group_parse_{}", name), "op": "group_parse", "input": node_json(&node), "expect": expect}));
        checks.reg("props.group_parse", "props.json", Some(&format!("props.group_parse_{}", name)), "group props parse matches oracle");
    }

    crate::common::write_fixture(dir, "props.json", &json!({"cases": cases}));
}
