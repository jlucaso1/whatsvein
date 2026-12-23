use serde_json::{json, Value};
use wacore::iq::spec::IqSpec;
use wacore::iq::tctoken::*;
use crate::common::{hex, jid, nd, node_json, C};
use crate::specs::query_json;

fn cfg_json(c: &TcTokenConfig) -> Value {
    json!({
        "bucket_duration": c.bucket_duration,
        "num_buckets": c.num_buckets,
        "sender_bucket_duration": c.sender_bucket_duration,
        "sender_num_buckets": c.sender_num_buckets,
    })
}

fn err_json(code: &str, msg: String, dbg: String) -> Value {
    json!({"code": code, "message": msg, "debug": dbg})
}

fn tc_err(e: &TcTokenParseError) -> Value {
    let code = match e {
        TcTokenParseError::MissingTokens => "MissingTokens",
        TcTokenParseError::MissingAttribute(_) => "MissingAttribute",
        TcTokenParseError::InvalidTimestamp { .. } => "InvalidTimestamp",
        TcTokenParseError::InvalidNotificationTimestamp { .. } => "InvalidNotificationTimestamp",
        _ => "Other",
    };
    err_json(code, e.to_string(), format!("{:?}", e))
}

pub fn gen(dir: &std::path::Path, checks: &mut crate::common::Checks) {
    let mut cases: Vec<Value> = Vec::new();
    let dur = TC_TOKEN_BUCKET_DURATION;
    let buckets = TC_TOKEN_NUM_BUCKETS;

    // config table: default + clamped variants
    let mut config_table: Vec<Value> = Vec::new();
    config_table.push(json!({"id": "default", "fields": cfg_json(&TcTokenConfig::default()), "clamped": cfg_json(&TcTokenConfig::default().clamped())}));
    for (name, cfg) in [
        ("zeros", TcTokenConfig { bucket_duration: 0, num_buckets: 0, sender_bucket_duration: 0, sender_num_buckets: 0 }),
        ("negatives", TcTokenConfig { bucket_duration: -5, num_buckets: -2, sender_bucket_duration: -1, sender_num_buckets: -9 }),
        ("oversize", TcTokenConfig { bucket_duration: TC_TOKEN_MAX_DURATION + 1, num_buckets: 100, sender_bucket_duration: i64::MAX, sender_num_buckets: 7 }),
        ("custom", TcTokenConfig { bucket_duration: 100, num_buckets: 3, sender_bucket_duration: 50, sender_num_buckets: 2 }),
    ] {
        config_table.push(json!({"id": name, "fields": cfg_json(&cfg), "clamped": cfg_json(&cfg.clamped())}));
    }
    cases.push(json!({"id": "tctoken.config_table", "op": "config_table", "table": config_table,
        "constants": {"bucket_duration": dur, "num_buckets": buckets, "max_duration": TC_TOKEN_MAX_DURATION}}));
    checks.reg("tc_token.config", "tctoken.json", Some("tctoken.config_table"), "tc token config default and clamp match oracle");

    // bucket index table (private oracle fn replicated by division; cross-check via should_send cases below)
    let mut bucket_table: Vec<Value> = Vec::new();
    for (ts, d) in [(0, dur), (604799, dur), (604800, dur), (1209599, dur), (1209600, dur), (-1, dur), (-604800, dur), (-604801, dur), (100, 7), (-100, 7)] {
        bucket_table.push(json!({"ts": ts, "dur": d, "index": ts / d}));
    }
    cases.push(json!({"id": "tctoken.bucket_table", "op": "bucket_table", "table": bucket_table}));
    checks.reg("tc_token.bucket", "tctoken.json", Some("tctoken.bucket_table"), "bucket index division matches oracle rule");

    let default_cfg = TcTokenConfig::default();
    let custom_cfg = TcTokenConfig { bucket_duration: 100, num_buckets: 3, sender_bucket_duration: 50, sender_num_buckets: 2 };
    let zero_cfg = TcTokenConfig { bucket_duration: 0, num_buckets: 0, sender_bucket_duration: 0, sender_num_buckets: 0 };

    // expired tables
    let mut expired: Vec<Value> = Vec::new();
    let now = 10 * dur;
    for token_ts in [now - 100, 7 * dur, 7 * dur - 1, 6 * dur, 0, -1] {
        expired.push(json!({"id": format!("recv_{token_ts}"), "which": "receiver", "cfg": cfg_json(&default_cfg), "token_ts": token_ts, "now": now,
            "expect": is_tc_token_expired_with_at(token_ts, &default_cfg, now)}));
    }
    let now_mid = 10 * dur + dur / 2;
    for token_ts in [7 * dur, 7 * dur - 1] {
        expired.push(json!({"id": format!("mid_{token_ts}"), "which": "receiver", "cfg": cfg_json(&default_cfg), "token_ts": token_ts, "now": now_mid,
            "expect": is_tc_token_expired_with_at(token_ts, &default_cfg, now_mid)}));
    }
    for token_ts in [250, 249, 200, 199] {
        expired.push(json!({"id": format!("custom_{token_ts}"), "which": "receiver", "cfg": cfg_json(&custom_cfg), "token_ts": token_ts, "now": 550,
            "expect": is_tc_token_expired_with_at(token_ts, &custom_cfg, 550)}));
        expired.push(json!({"id": format!("custom_sender_{token_ts}"), "which": "sender", "cfg": cfg_json(&custom_cfg), "token_ts": token_ts, "now": 550,
            "expect": is_sender_tc_token_expired_at(token_ts, &custom_cfg, 550)}));
    }
    for token_ts in [0, 1, -5] {
        expired.push(json!({"id": format!("zero_cfg_{token_ts}"), "which": "receiver", "cfg": cfg_json(&zero_cfg), "token_ts": token_ts, "now": 10,
            "expect": is_tc_token_expired_with_at(token_ts, &zero_cfg, 10)}));
    }
    cases.push(json!({"id": "tctoken.expired_table", "op": "expired", "table": expired}));
    checks.reg("tc_token.expired", "tctoken.json", Some("tctoken.expired_table"), "tc token expiry decisions match oracle");

    // should_send table
    let mut sends: Vec<Value> = Vec::new();
    let send_cases: Vec<(String, Option<i64>, TcTokenConfig, i64)> = vec![
        ("none".into(), None, default_cfg.clone(), 1_000_000),
        ("same_bucket".into(), Some(2 * dur), default_cfg.clone(), 2 * dur + 100),
        ("diff_bucket".into(), Some(dur + 50), default_cfg.clone(), 3 * dur + 100),
        ("clock_backward".into(), Some(5 * dur + 100), default_cfg.clone(), 3 * dur + 100),
        ("boundary_last_second".into(), Some(10 * dur), default_cfg.clone(), 11 * dur - 1),
        ("boundary_next_second".into(), Some(10 * dur), default_cfg.clone(), 11 * dur),
        ("custom_same".into(), Some(500), custom_cfg.clone(), 549),
        ("custom_next".into(), Some(500), custom_cfg.clone(), 550),
        ("zero_cfg_none".into(), None, zero_cfg.clone(), 5),
        ("zero_cfg_same".into(), Some(5), zero_cfg.clone(), 5),
        ("zero_cfg_next".into(), Some(5), zero_cfg.clone(), 6),
        ("negative_now".into(), Some(-604801), default_cfg.clone(), -1),
    ];
    for (name, ts, cfg, nowv) in send_cases {
        sends.push(json!({"id": name, "sender_ts": ts, "cfg": cfg_json(&cfg), "now": nowv,
            "expect": should_send_new_tc_token_with_at(ts, &cfg, nowv)}));
    }
    cases.push(json!({"id": "tctoken.should_send_table", "op": "should_send", "table": sends}));
    checks.reg("tc_token.should_send", "tctoken.json", Some("tctoken.should_send_table"), "should-send decisions match oracle");

    // cutoff table
    let mut cutoffs: Vec<Value> = Vec::new();
    for (name, cfg, nowv) in [
        ("recv_now0", default_cfg.clone(), 0),
        ("recv_10dur", default_cfg.clone(), 10 * dur),
        ("recv_mid", default_cfg.clone(), 10 * dur + 12345),
        ("recv_negative", default_cfg.clone(), -1),
        ("recv_min", default_cfg.clone(), i64::MIN),
        ("recv_max", default_cfg.clone(), i64::MAX),
        ("recv_custom", custom_cfg.clone(), 550),
        ("recv_zero_cfg", zero_cfg.clone(), 10),
    ] {
        cutoffs.push(json!({"id": name, "which": "receiver", "cfg": cfg_json(&cfg), "now": nowv,
            "expect": tc_token_expiration_cutoff_with_at(&cfg, nowv)}));
    }
    for (name, cfg, nowv) in [
        ("sender_10dur", default_cfg.clone(), 10 * dur),
        ("sender_custom", custom_cfg.clone(), 550),
        ("sender_zero_cfg", zero_cfg.clone(), 10),
    ] {
        cutoffs.push(json!({"id": name, "which": "sender", "cfg": cfg_json(&cfg), "now": nowv,
            "expect": sender_tc_token_expiration_cutoff_with_at(&cfg, nowv)}));
    }
    cases.push(json!({"id": "tctoken.cutoff_table", "op": "cutoff", "table": cutoffs}));
    checks.reg("tc_token.cutoff", "tctoken.json", Some("tctoken.cutoff_table"), "expiration cutoffs match oracle");

    // issue build
    for (name, jids, ts) in [
        ("two_lids", vec![jid("111@lid"), jid("222:3@lid")], 1707000000i64),
        ("empty", vec![], 42i64),
        ("negative_ts", vec![jid("999@s.whatsapp.net")], -5i64),
    ] {
        let spec = IssuePrivacyTokensSpec::with_timestamp(&jids, ts);
        cases.push(json!({"id": format!("tctoken.build_{name}"), "op": "issue_build",
            "jids": jids.iter().map(|j| j.to_string()).collect::<Vec<_>>(), "timestamp": ts,
            "query": query_json(&spec.build_iq())}));
        checks.reg("tc_token.build", "tctoken.json", Some(&format!("tctoken.build_{name}")), "issue privacy tokens InfoQuery matches oracle");
    }

    // issue parse
    let spec = IssuePrivacyTokensSpec::with_timestamp(&[], 0);
    let parses: Vec<(String, wacore_binary::Node)> = vec![
        ("good".into(), nd("iq", &[("type", "result")], C::Nodes(vec![nd("tokens", &[], C::Nodes(vec![
            nd("token", &[("jid", "111@lid"), ("t", "1707000000")], C::Bytes(vec![0xAA, 0xBB])),
            nd("token", &[("jid", "222@lid"), ("t", "-5")], C::Bytes(vec![0x01])),
        ]))]))),
        ("no_tokens_node".into(), nd("iq", &[("type", "result")], C::None)),
        ("missing_jid".into(), nd("iq", &[], C::Nodes(vec![nd("tokens", &[], C::Nodes(vec![
            nd("token", &[("t", "5")], C::Bytes(vec![1])),
        ]))]))),
        ("bad_jid".into(), nd("iq", &[], C::Nodes(vec![nd("tokens", &[], C::Nodes(vec![
            nd("token", &[("jid", "notajid"), ("t", "5")], C::Bytes(vec![1])),
        ]))]))),
        ("missing_t".into(), nd("iq", &[], C::Nodes(vec![nd("tokens", &[], C::Nodes(vec![
            nd("token", &[("jid", "111@lid")], C::Bytes(vec![1])),
        ]))]))),
        ("bad_t".into(), nd("iq", &[], C::Nodes(vec![nd("tokens", &[], C::Nodes(vec![
            nd("token", &[("jid", "111@lid"), ("t", "abc")], C::Bytes(vec![1])),
        ]))]))),
        ("overflow_t".into(), nd("iq", &[], C::Nodes(vec![nd("tokens", &[], C::Nodes(vec![
            nd("token", &[("jid", "111@lid"), ("t", "9999999999999999999")], C::Bytes(vec![1])),
        ]))]))),
        ("no_bytes_skipped".into(), nd("iq", &[], C::Nodes(vec![nd("tokens", &[], C::Nodes(vec![
            nd("token", &[("jid", "111@lid"), ("t", "5")], C::None),
            nd("token", &[("jid", "222@lid"), ("t", "6")], C::Str("text".into())),
            nd("token", &[("jid", "333@lid"), ("t", "7")], C::Bytes(vec![9])),
        ]))]))),
    ];
    for (name, node) in parses {
        let expect = match spec.parse_response(&node.as_node_ref()) {
            Ok(r) => json!({"ok": true, "tokens": r.tokens.iter().map(|t| json!({
                "jid": t.jid.to_string(), "token": hex(&t.token), "timestamp": t.timestamp})).collect::<Vec<_>>()}),
            Err(e) => json!({"ok": false, "error": tc_err(&e)}),
        };
        cases.push(json!({"id": format!("tctoken.parse_{name}"), "op": "issue_parse", "node": node_json(&node), "expect": expect}));
        checks.reg("tc_token.parse", "tctoken.json", Some(&format!("tctoken.parse_{name}")), "issue tokens parse matches oracle");
    }

    // notification parse
    let notifs: Vec<(String, wacore_binary::Node)> = vec![
        ("good".into(), nd("notification", &[("type", "privacy_token")], C::Nodes(vec![nd("tokens", &[], C::Nodes(vec![
            nd("token", &[("type", "trusted_contact"), ("t", "1707000001")], C::Bytes(vec![7, 8])),
            nd("token", &[("type", "other"), ("t", "1")], C::Bytes(vec![1])),
            nd("token", &[("t", "2")], C::Bytes(vec![2])),
        ]))]))),
        ("no_tokens".into(), nd("notification", &[("type", "privacy_token")], C::None)),
        ("missing_t".into(), nd("notification", &[], C::Nodes(vec![nd("tokens", &[], C::Nodes(vec![
            nd("token", &[("type", "trusted_contact")], C::Bytes(vec![1])),
        ]))]))),
        ("bad_t".into(), nd("notification", &[], C::Nodes(vec![nd("tokens", &[], C::Nodes(vec![
            nd("token", &[("type", "trusted_contact"), ("t", "NaN")], C::Bytes(vec![1])),
        ]))]))),
        ("no_bytes_skipped".into(), nd("notification", &[], C::Nodes(vec![nd("tokens", &[], C::Nodes(vec![
            nd("token", &[("type", "trusted_contact"), ("t", "5")], C::None),
            nd("token", &[("type", "trusted_contact"), ("t", "6")], C::Bytes(vec![3])),
        ]))]))),
    ];
    for (name, node) in notifs {
        let expect = match parse_privacy_token_notification(&node.as_node_ref()) {
            Ok(items) => json!({"ok": true, "tokens": items.iter().map(|t| json!({
                "token": hex(&t.token), "timestamp": t.timestamp})).collect::<Vec<_>>()}),
            Err(e) => json!({"ok": false, "error": tc_err(&e)}),
        };
        cases.push(json!({"id": format!("tctoken.notif_{name}"), "op": "notification_parse", "node": node_json(&node), "expect": expect}));
        checks.reg("tc_token.notification", "tctoken.json", Some(&format!("tctoken.notif_{name}")), "privacy token notification parse matches oracle");
    }

    // cs token
    for (name, salt, lid) in [
        ("basic", vec![1u8, 2, 3, 4], "12345@lid"),
        ("empty_salt", vec![], "999@lid"),
        ("long_salt", vec![0xABu8; 100], "120363000000000001@lid"),
    ] {
        let token = compute_cs_token(&salt, lid);
        cases.push(json!({"id": format!("tctoken.cs_{name}"), "op": "cs_token", "salt": hex(&salt), "recipient_lid": lid, "expect": hex(&token)}));
        checks.reg("tc_token.cs_token", "tctoken.json", Some(&format!("tctoken.cs_{name}")), "cs token HMAC matches oracle");
    }
    {
        let node = build_cs_token_node(&[0xDE, 0xAD]);
        cases.push(json!({"id": "tctoken.cs_node", "op": "cs_node", "token": "dead", "expect": node_json(&node)}));
        checks.reg("tc_token.cs_node", "tctoken.json", Some("tctoken.cs_node"), "cs token node matches oracle");
    }

    // choice table all 16 combos
    let mut choices: Vec<Value> = Vec::new();
    for tc in [false, true] {
        for nct in [false, true] {
            for has in [false, true] {
                for can in [false, true] {
                    let c = choose_privacy_token(tc, nct, has, can);
                    choices.push(json!({"tc_send_enabled": tc, "nct_send_enabled": nct, "has_valid": has, "can_build": can,
                        "expect": format!("{:?}", c)}));
                }
            }
        }
    }
    cases.push(json!({"id": "tctoken.choice_table", "op": "choice", "table": choices}));
    checks.reg("tc_token.choice", "tctoken.json", Some("tctoken.choice_table"), "privacy token choice matches oracle");

    crate::common::write_fixture(dir, "tctoken.json", &json!({"cases": cases}));
}
