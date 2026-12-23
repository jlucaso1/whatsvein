use serde_json::{json, Value};
use wacore::iq::mediaconn::{HostType, MediaConnHostExtended, MediaConnResponseExtended, MediaConnSpec};
use wacore::iq::spec::IqSpec;
use wacore::protocol::ProtocolNode;
use crate::common::{hex, nd, node_json, opt_str, C};
use crate::specs::query_json;

fn err_json(code: &str, msg: String, dbg: String) -> Value {
    json!({"code": code, "message": msg, "debug": dbg})
}

fn host_err_code(e: &wacore::iq::mediaconn::MediaConnParseError) -> &'static str {
    match e {
        wacore::iq::mediaconn::MediaConnParseError::UnexpectedTag { .. } => "UnexpectedTag",
        wacore::iq::mediaconn::MediaConnParseError::MissingHostname => "MissingHostname",
        wacore::iq::mediaconn::MediaConnParseError::MissingAuth => "MissingAuth",
        wacore::iq::mediaconn::MediaConnParseError::MissingResponseNode => "MissingResponseNode",
        wacore::iq::mediaconn::MediaConnParseError::MissingResponseAuth => "MissingResponseAuth",
        _ => "Other",
    }
}

fn ext_host_json(h: &MediaConnHostExtended) -> Value {
    json!({
        "hostname": h.hostname,
        "host_type": h.host_type.as_str(),
        "fallback_hostname": h.fallback_hostname,
        "ip4": h.ip4, "ip6": h.ip6, "fallback_ip4": h.fallback_ip4, "fallback_ip6": h.fallback_ip6,
        "upload": h.upload, "download": h.download,
        "download_categories": h.download_categories,
        "download_buckets": h.download_buckets,
    })
}

pub fn gen(dir: &std::path::Path, checks: &mut crate::common::Checks) {
    let mut cases: Vec<Value> = Vec::new();

    // host type table
    let mut table: Vec<Value> = Vec::new();
    for s in ["primary", "fallback", "future-host", ""] {
        let t = HostType::from(s);
        table.push(json!({"input": s, "wire": t.as_str(), "debug": format!("{:?}", t)}));
    }
    table.push(json!({"input": "<default>", "wire": HostType::default().as_str(), "debug": format!("{:?}", HostType::default())}));
    cases.push(json!({"id": "mediaconn.host_type_table", "op": "host_types", "table": table}));
    checks.reg("mediaconn.host_type", "mediaconn.json", Some("mediaconn.host_type_table"), "host type wire mapping matches oracle");

    // spec build
    {
        let spec = MediaConnSpec::new();
        cases.push(json!({"id": "mediaconn.build", "op": "build", "query": query_json(&spec.build_iq())}));
        checks.reg("mediaconn.build", "mediaconn.json", Some("mediaconn.build"), "media conn InfoQuery matches oracle");
    }

    // response parse cases
    let resp = |attrs: &[(&'static str, &str)], hosts: Vec<wacore_binary::Node>| {
        nd("iq", &[("type", "result")], C::Nodes(vec![{
            let mut b = wacore_binary::builder::NodeBuilder::new("media_conn");
            for (k, v) in attrs { b = b.attr(*k, (*v).to_string()); }
            b.children(hosts).build()
        }]))
    };
    let host = |attrs: &[(&'static str, &str)]| nd("host", attrs, C::None);
    let parses: Vec<(String, wacore_binary::Node)> = vec![
        ("basic".into(), resp(&[("auth", "test-auth-token"), ("ttl", "3600"), ("max_buckets", "4")], vec![
            host(&[("hostname", "mmg.whatsapp.net")]),
            host(&[("hostname", "mmg-fna.whatsapp.net"), ("type", "fallback")]),
        ])),
        ("sorting".into(), resp(&[("auth", "tok"), ("ttl", "60")], vec![
            host(&[("hostname", "fb1.example"), ("type", "fallback")]),
            host(&[("hostname", "p1.example"), ("type", "primary")]),
            host(&[("hostname", "other1.example"), ("type", "weird")]),
            host(&[("hostname", "p2.example")]),
            host(&[("hostname", "fb2.example"), ("type", "fallback"), ("fallback_hostname", "p2.example")]),
        ])),
        ("missing_node".into(), nd("iq", &[("type", "result")], C::None)),
        ("missing_auth".into(), resp(&[("ttl", "10")], vec![])),
        ("bad_ttl_and_host_skipped".into(), resp(&[("auth", "tok"), ("ttl", "abc"), ("auth_ttl", "7")], vec![
            host(&[("type", "primary")]),
            host(&[("hostname", "ok.example")]),
        ])),
        ("no_hosts".into(), resp(&[("auth", "tok")], vec![])),
    ];
    for (name, node) in parses {
        let spec = MediaConnSpec::new();
        let expect = match spec.parse_response(&node.as_node_ref()) {
            Ok(r) => json!({"ok": true, "auth": r.auth, "ttl": r.ttl, "auth_ttl": r.auth_ttl, "max_buckets": r.max_buckets,
                "hosts": r.hosts.iter().map(|h| json!({"hostname": h.hostname, "host_type": h.host_type.as_str(), "fallback_hostname": h.fallback_hostname})).collect::<Vec<_>>()}),
            Err(e) => json!({"ok": false, "error": err_json(host_err_code(&e), e.to_string(), format!("{:?}", e))}),
        };
        cases.push(json!({"id": format!("mediaconn.parse_{name}"), "op": "parse", "node": node_json(&node), "expect": expect}));
        checks.reg("mediaconn.parse", "mediaconn.json", Some(&format!("mediaconn.parse_{name}")), "media conn response parse matches oracle");
    }

    // extended host build via constructors
    let primary = MediaConnHostExtended::primary(
        "127.0.0.1:3000".into(), "127.0.0.1:3000".into(), "127.0.0.1".into(), "::1".into(),
        vec!["image".into(), "video".into()], vec!["0".into()]);
    let simple_fb = MediaConnHostExtended::simple("cdn.example".into(), HostType::Fallback);
    let host_inputs: Vec<(&str, MediaConnHostExtended, Value)> = vec![
        ("primary_ctor", primary.clone(), json!({"ctor": "primary", "hostname": "127.0.0.1:3000", "fallback_hostname": "127.0.0.1:3000", "ip4": "127.0.0.1", "ip6": "::1", "download_categories": ["image", "video"], "download_buckets": ["0"]})),
        ("simple_ctor", simple_fb.clone(), json!({"ctor": "simple", "hostname": "cdn.example", "host_type": "fallback"})),
    ];
    for (name, h, input) in host_inputs {
        let node = h.clone().into_node();
        cases.push(json!({"id": format!("mediaconn.host_build_{name}"), "op": "host_build", "input": input, "expect": node_json(&node), "fields": ext_host_json(&h)}));
        checks.reg("mediaconn.host_build", "mediaconn.json", Some(&format!("mediaconn.host_build_{name}")), "extended host node build matches oracle");
    }

    // extended host parse cases
    let host_parses: Vec<(String, wacore_binary::Node)> = vec![
        ("full".into(), nd("host", &[("hostname", "h.example"), ("type", "fallback"), ("fallback_hostname", "p.example"), ("ip4", "1.2.3.4"), ("ip6", "::1"), ("fallback_ip4", "5.6.7.8"), ("fallback_ip6", "2001:db8::1")],
            C::Nodes(vec![
                nd("upload", &[], C::None),
                nd("download", &[], C::Nodes(vec![nd("image", &[], C::None), nd("video", &[], C::None)])),
                nd("download_buckets", &[], C::Nodes(vec![nd("0", &[], C::None)])),
            ]))),
        ("bare".into(), host(&[("hostname", "bare.example")])),
        ("bad_tag".into(), nd("notahost", &[("hostname", "h.example")], C::None)),
        ("missing_hostname".into(), host(&[("type", "primary")])),
        ("download_only".into(), nd("host", &[("hostname", "d.example")], C::Nodes(vec![nd("download", &[], C::Nodes(vec![nd("audio", &[], C::None)]))]))),
    ];
    for (name, node) in host_parses {
        let expect = match MediaConnHostExtended::try_from_node(&node) {
            Ok(h) => json!({"ok": true, "fields": ext_host_json(&h)}),
            Err(e) => json!({"ok": false, "error": err_json(host_err_code(&e), e.to_string(), format!("{:?}", e))}),
        };
        cases.push(json!({"id": format!("mediaconn.host_parse_{name}"), "op": "host_parse", "node": node_json(&node), "expect": expect}));
        checks.reg("mediaconn.host_parse", "mediaconn.json", Some(&format!("mediaconn.host_parse_{name}")), "extended host parse matches oracle");
    }

    // extended response build via mock
    {
        let hosts = vec![primary.clone(), simple_fb.clone()];
        let resp_obj = MediaConnResponseExtended::mock("test-auth".into(), 300, hosts);
        let node = resp_obj.clone().into_node();
        cases.push(json!({
            "id": "mediaconn.ext_response_build",
            "op": "ext_response_build",
            "input": {"auth": "test-auth", "ttl": 300, "hosts": [
                {"ctor": "primary", "hostname": "127.0.0.1:3000", "fallback_hostname": "127.0.0.1:3000", "ip4": "127.0.0.1", "ip6": "::1", "download_categories": ["image", "video"], "download_buckets": ["0"]},
                {"ctor": "simple", "hostname": "cdn.example", "host_type": "fallback"},
            ]},
            "expect": node_json(&node),
            "debug": format!("{:?}", resp_obj),
            "auth": resp_obj.auth,
            "ip_token": resp_obj.ip_token,
        }));
        checks.reg("mediaconn.ext_response_build", "mediaconn.json", Some("mediaconn.ext_response_build"), "extended response node build and debug match oracle");
    }

    // extended response parse cases + plain debug redaction
    let ext_parses: Vec<(String, wacore_binary::Node)> = vec![
        ("full".into(), nd("media_conn", &[("auth", "tok2"), ("ttl", "300"), ("auth_ttl", "21600"), ("max_buckets", "12"), ("ip_token", "IPT"), ("set_ip_token", "1")],
            C::Nodes(vec![host(&[("hostname", "a.example")]), host(&[("hostname", "b.example"), ("type", "fallback")])]))),
        ("bad_tag".into(), nd("other", &[("auth", "tok")], C::None)),
        ("missing_auth".into(), nd("media_conn", &[("ttl", "5")], C::None)),
        ("bad_host_fails".into(), nd("media_conn", &[("auth", "tok")], C::Nodes(vec![host(&[("type", "primary")])]))),
    ];
    for (name, node) in ext_parses {
        let expect = match MediaConnResponseExtended::try_from_node(&node) {
            Ok(r) => json!({"ok": true, "auth": r.auth, "ttl": r.ttl, "auth_ttl": r.auth_ttl, "max_buckets": r.max_buckets,
                "ip_token": r.ip_token, "set_ip_token": r.set_ip_token,
                "hosts": r.hosts.iter().map(ext_host_json).collect::<Vec<_>>(), "debug": format!("{:?}", r)}),
            Err(e) => json!({"ok": false, "error": err_json(host_err_code(&e), e.to_string(), format!("{:?}", e))}),
        };
        cases.push(json!({"id": format!("mediaconn.ext_parse_{name}"), "op": "ext_parse", "node": node_json(&node), "expect": expect}));
        checks.reg("mediaconn.ext_parse", "mediaconn.json", Some(&format!("mediaconn.ext_parse_{name}")), "extended response parse matches oracle");
    }
    // plain response debug redaction recorded from a constructed oracle value through parse
    {
        let node = resp(&[("auth", "synthetic-auth-secret"), ("ttl", "3600"), ("auth_ttl", "1800"), ("max_buckets", "12")], vec![host(&[("hostname", "cdn.example.com")])]);
        let spec = MediaConnSpec::new();
        let r = spec.parse_response(&node.as_node_ref()).unwrap();
        cases.push(json!({"id": "mediaconn.debug_plain", "op": "debug_plain", "node": node_json(&node), "debug": format!("{:?}", r), "auth": r.auth}));
        checks.reg("mediaconn.debug_redaction", "mediaconn.json", Some("mediaconn.debug_plain"), "media conn debug redacts the auth token");
        let _ = hex(b"");
        let _ = opt_str(&None);
    }

    crate::common::write_fixture(dir, "mediaconn.json", &json!({"cases": cases}));
}
