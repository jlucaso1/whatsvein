use serde_json::{json, Value};
use std::sync::{Mutex, OnceLock};
use wacore::iq::mex::{
    MexDetailedQueryError, MexDetailedQuerySpec, MexDoc, MexErrorExtensions, MexFatalError,
    MexGraphQLError, MexQueryError, MexQuerySpec, MexResponse,
};
use wacore::iq::spec::IqSpec;
use wacore_binary::Node;
use crate::common::{nd, node_json, Checks, C};
use crate::specs::query_json;

static TEST_DOC: MexDoc = MexDoc { name: "WAWebMexTestQuery", id: "29829202653362039" };

static CAPTURE: OnceLock<Mutex<Vec<String>>> = OnceLock::new();

struct CaptureLogger;

impl log::Log for CaptureLogger {
    fn enabled(&self, _metadata: &log::Metadata<'_>) -> bool {
        true
    }
    fn log(&self, record: &log::Record<'_>) {
        let slot = CAPTURE.get_or_init(|| Mutex::new(Vec::new()));
        slot.lock().unwrap().push(format!("{}|{}", record.target(), record.args()));
    }
    fn flush(&self) {}
}

fn capture_init() {
    static LOGGER: CaptureLogger = CaptureLogger;
    let _ = log::set_logger(&LOGGER);
    log::set_max_level(log::LevelFilter::Trace);
}

fn capture_clear() {
    let slot = CAPTURE.get_or_init(|| Mutex::new(Vec::new()));
    slot.lock().unwrap().clear();
}

fn capture_has_mex_stale_warn() -> bool {
    let slot = CAPTURE.get_or_init(|| Mutex::new(Vec::new()));
    slot.lock()
        .unwrap()
        .iter()
        .any(|r| r.starts_with("Mex|") && r.contains("looks like a stale persisted-query id"))
}

fn opt_i32(v: &Option<i32>) -> String {
    match v {
        Some(n) => n.to_string(),
        None => "null".into(),
    }
}

fn opt_bool(v: &Option<bool>) -> String {
    match v {
        Some(b) => b.to_string(),
        None => "null".into(),
    }
}

fn opt_str(v: &Option<String>) -> String {
    match v {
        Some(s) => s.clone(),
        None => "null".into(),
    }
}

fn data_render(r: &MexResponse) -> String {
    match &r.data {
        Some(v) => v.to_string(),
        None => "null".into(),
    }
}

fn errors_render(errors: &Option<Vec<MexGraphQLError>>) -> String {
    match errors {
        Some(list) => {
            let parts: Vec<String> = list.iter().map(graphql_error_key).collect();
            format!("list:{}", parts.join(","))
        }
        None => "null".into(),
    }
}

fn graphql_error_key(e: &MexGraphQLError) -> String {
    let (code, summary, retryable, severity) = match &e.extensions {
        Some(ext) => (
            opt_i32(&ext.error_code),
            opt_bool(&ext.is_summary),
            opt_bool(&ext.is_retryable),
            opt_str(&ext.severity),
        ),
        None => ("null".into(), "null".into(), "null".into(), "null".into()),
    };
    format!("{}|{}|{}|{}|{}", e.message, code, summary, retryable, severity)
}

fn fatal_key(e: &MexGraphQLError) -> String {
    format!(
        "{}|{}|{}|{}",
        e.message,
        opt_i32(&e.error_code()),
        e.is_summary(),
        e.has_error_code()
    )
}

fn plain_expect(r: &Result<MexResponse, MexQueryError>) -> Value {
    match r {
        Ok(resp) => {
            let errs = match &resp.errors {
                Some(list) => {
                    assert!(list.is_empty(), "plain ok response keeps no errors");
                    "empty".to_string()
                }
                None => "null".to_string(),
            };
            json!({"ok": true, "key": format!("{}|{}|{}|{}", data_render(resp), errs, resp.has_data(), resp.has_errors())})
        }
        Err(e) => match e {
            MexQueryError::MissingResult | MexQueryError::InvalidContent => {
                json!({"ok": false, "error": {"code": e_code(e), "message": e.to_string(), "debug": format!("{:?}", e)}})
            }
            MexQueryError::Json(_) => {
                json!({"ok": false, "error": {"code": "Json", "diagnostic": true}})
            }
            MexQueryError::Fatal(f) => {
                json!({"ok": false, "error": {
                    "code": "Fatal",
                    "query": f.query,
                    "fatal_code": f.code,
                    "message": e.to_string(),
                    "debug": format!("{:?}", e),
                }})
            }
            _ => json!({"ok": false, "error": {"code": e_code(e), "diagnostic": true}}),
        },
    }
}

fn e_code(e: &MexQueryError) -> &'static str {
    match e {
        MexQueryError::MissingResult => "MissingResult",
        MexQueryError::InvalidContent => "InvalidContent",
        MexQueryError::Json(_) => "Json",
        MexQueryError::Fatal(_) => "Fatal",
        _ => "Other",
    }
}

fn dur_key(d: &Option<std::time::Duration>) -> String {
    match d {
        Some(dur) => format!("{}|{}", dur.as_secs(), dur.subsec_nanos()),
        None => "null".into(),
    }
}

fn detailed_expect(r: &Result<MexResponse, MexDetailedQueryError>) -> Value {
    match r {
        Ok(resp) => {
            let errs = match &resp.errors {
                Some(list) => {
                    assert!(list.is_empty(), "detailed ok response keeps no errors");
                    "empty".to_string()
                }
                None => "null".to_string(),
            };
            json!({"ok": true, "key": format!("{}|{}|{}|{}", data_render(resp), errs, resp.has_data(), resp.has_errors())})
        }
        Err(e) => {
            assert_eq!(e.to_string(), e.query_error().to_string(), "detailed display equals inner display");
            match e.query_error() {
                MexQueryError::Fatal(f) => json!({"ok": false, "error": {
                    "code": "Fatal",
                    "query": f.query,
                    "fatal_code": f.code,
                    "message": e.query_error().to_string(),
                    "debug": format!("{:?}", e.query_error()),
                    "backoff": dur_key(&e.backoff()),
                    "retryable": opt_bool(&e.retryable()),
                }}),
                MexQueryError::Json(_) => {
                    assert_eq!(e.backoff(), None);
                    assert_eq!(e.retryable(), None);
                    json!({"ok": false, "error": {"code": "Json", "diagnostic": true, "backoff": "null", "retryable": "null"}})
                }
                other => {
                    assert_eq!(e.backoff(), None);
                    assert_eq!(e.retryable(), None);
                    json!({"ok": false, "error": {
                        "code": e_code(other),
                        "message": other.to_string(),
                        "debug": format!("{:?}", other),
                        "backoff": "null",
                        "retryable": "null",
                    }})
                }
            }
        }
    }
}

fn direct_expect(r: &Result<MexResponse, serde_json::Error>) -> Value {
    match r {
        Ok(resp) => {
            let fatal = match resp.fatal_error() {
                Some(e) => fatal_key(e),
                None => "null".into(),
            };
            json!({"ok": true, "key": format!("{}|{}|{}|{}|{}", data_render(resp), errors_render(&resp.errors), resp.has_data(), resp.has_errors(), fatal)})
        }
        Err(_) => json!({"ok": false, "error": {"code": "Json", "diagnostic": true}}),
    }
}

fn iq_result_bytes(payload: &str) -> Node {
    nd("iq", &[("type", "result")], C::Nodes(vec![nd("result", &[], C::Bytes(payload.as_bytes().to_vec()))]))
}

fn iq_result_raw(child: Node) -> Node {
    nd("iq", &[("type", "result")], C::Nodes(vec![child]))
}

pub fn gen(dir: &std::path::Path, checks: &mut Checks) {
    capture_init();
    let mut cases: Vec<Value> = Vec::new();
    let plain_spec = MexQuerySpec::new(TEST_DOC, &json!({})).unwrap();
    let det_spec = MexDetailedQuerySpec::new(MexQuerySpec::new(TEST_DOC, &json!({})).unwrap());

    // Build.
    let build_texts: Vec<(&str, &str)> = vec![
        ("oracle_test", "{\"include_username\":true,\"input\":{\"query_input\":[{\"jid\":\"1234@s.whatsapp.net\"}]}}"),
        ("empty_vars", "{}"),
        ("nested", "{\"a\":{\"b\":[1,2,3],\"c\":null},\"z\":\"hi\"}"),
        ("array_vars", "[1,\"x\",true,null]"),
        ("string_vars", "\"hi\""),
        ("bigint_var", "{\"n\":9007199254740993}"),
    ];
    for (name, text) in &build_texts {
        let value: Value = serde_json::from_str(text).unwrap();
        assert_eq!(value.to_string(), *text, "build variables text must be canonical");
        let spec = MexQuerySpec::new(TEST_DOC, &value).unwrap();
        let id = format!("mex.build_{}", name);
        cases.push(json!({"id": id, "op": "build", "input": {"doc_name": TEST_DOC.name, "doc_id": TEST_DOC.id, "variables_text": text}, "expect": query_json(&spec.build_iq())}));
        checks.reg("mex.build", "mex.json", Some(&format!("mex.build_{}", name)), "MEX query build matches oracle query");
    }

    // Constants (namespace observable through the build).
    let ns = plain_spec.build_iq().namespace.to_string();
    cases.push(json!({"id": "mex.constants_table", "op": "constants", "expect": {"ok": true, "key": ns}}));
    checks.reg("mex.constants", "mex.json", Some("mex.constants_table"), "MEX namespace matches oracle build");

    // Plain response parse, payload cases over bytes content.
    let plain_payloads: Vec<(&str, &str)> = vec![
        ("data_object", "{\"data\":{\"xwa2_fetch_wa_users\":[{\"country_code\":\"1\",\"jid\":\"1234567890@s.whatsapp.net\"}]},\"errors\":null}"),
        ("data_empty_errors", "{\"data\":{\"a\":1},\"errors\":[]}"),
        ("both_absent", "{}"),
        ("data_null", "{\"data\":null}"),
        ("errors_null_only", "{\"errors\":null}"),
        ("data_scalar", "{\"data\":42}"),
        ("data_array_values", "{\"data\":[1,1.5,\"x\",true,null]}"),
        ("data_nested", "{\"data\":{\"a\":{\"b\":[1,2]},\"c\":\"hi\"}}"),
        ("data_string_escapes", "{\"data\":\"A\\u00e9\\/\\n\\t\"}"),
        ("unknown_top_fields", "{\"data\":1,\"zz\":{\"n\":1},\"zz2\":[true]}"),
        ("fatal_code_404", "{\"data\":null,\"errors\":[{\"message\":\"no username\",\"extensions\":{\"error_code\":404,\"is_retryable\":false,\"severity\":\"CRITICAL\"}}]}"),
        ("fatal_summary", "{\"data\":null,\"errors\":[{\"message\":\"Fatal server error\",\"extensions\":{\"error_code\":500,\"is_summary\":true,\"severity\":\"CRITICAL\"}}]}"),
        ("fatal_first_default", "{\"errors\":[{\"message\":\"first plain\"}]}"),
        ("fatal_code_second", "{\"errors\":[{\"message\":\"a\"},{\"message\":\"b\",\"extensions\":{\"error_code\":403}}]}"),
        ("fatal_summary_wins", "{\"errors\":[{\"message\":\"a\",\"extensions\":{\"error_code\":403}},{\"message\":\"s\",\"extensions\":{\"is_summary\":true}}]}"),
        ("fatal_summary_false", "{\"errors\":[{\"message\":\"a\",\"extensions\":{\"is_summary\":false}},{\"message\":\"b\",\"extensions\":{\"error_code\":7}}]}"),
        ("fatal_with_data", "{\"data\":{\"x\":1},\"errors\":[{\"message\":\"boom\"}]}"),
        ("json_malformed", "{\"data\":}"),
        ("json_trailing", "{\"data\":null} garbage"),
        ("json_top_array", "[1,2]"),
        ("json_top_null", "null"),
        ("json_errors_not_array", "{\"data\":null,\"errors\":{}}"),
        ("json_error_elem_not_object", "{\"data\":null,\"errors\":[1]}"),
        ("json_message_missing", "{\"errors\":[{\"extensions\":{\"error_code\":500}}]}"),
        ("json_message_null", "{\"errors\":[{\"message\":null}]}"),
        ("json_message_number", "{\"errors\":[{\"message\":7}]}"),
        ("json_message_dup", "{\"errors\":[{\"message\":\"a\",\"message\":\"b\"}]}"),
        ("json_code_float", "{\"errors\":[{\"message\":\"m\",\"extensions\":{\"error_code\":404.0}}]}"),
        ("json_code_string", "{\"errors\":[{\"message\":\"m\",\"extensions\":{\"error_code\":\"404\"}}]}"),
        ("json_code_big", "{\"errors\":[{\"message\":\"m\",\"extensions\":{\"error_code\":2147483648}}]}"),
        ("json_code_dup", "{\"errors\":[{\"message\":\"m\",\"extensions\":{\"error_code\":1,\"error_code\":2}}]}"),
        ("json_code_dup_null_first", "{\"errors\":[{\"message\":\"m\",\"extensions\":{\"error_code\":null,\"error_code\":429}}]}"),
        ("json_ext_string", "{\"errors\":[{\"message\":\"m\",\"extensions\":\"x\"}]}"),
        ("json_ext_dup", "{\"errors\":[{\"message\":\"m\",\"extensions\":{},\"extensions\":{\"error_code\":9}}]}"),
        ("json_summary_string", "{\"errors\":[{\"message\":\"m\",\"extensions\":{\"is_summary\":\"true\"}}]}"),
        ("json_severity_number", "{\"errors\":[{\"message\":\"m\",\"extensions\":{\"severity\":3}}]}"),
        ("json_top_dup_data", "{\"data\":1,\"data\":2,\"errors\":null}"),
        ("json_data_nonfinite", "{\"data\":1e999}"),
        ("json_lone_surrogate", "{\"errors\":[{\"message\":\"\\ud800\"}]}"),
        ("data_key_order", "{\"data\":{\"b\":1,\"a\":2}}"),
        ("data_dup_keys", "{\"data\":{\"b\":1,\"a\":2,\"b\":3}}"),
        ("data_negzero", "{\"data\":-0}"),
        ("unknown_top_1e999", "{\"data\":null,\"x\":1e999}"),
        ("json_code_negzero", "{\"errors\":[{\"message\":\"m\",\"extensions\":{\"error_code\":-0}}]}"),
        ("json_bom", "\u{feff}{\"data\":1}"),
    ];
    for (name, payload) in &plain_payloads {
        let node = iq_result_bytes(payload);
        let expect = plain_expect(&plain_spec.parse_response(&node.as_node_ref()));
        cases.push(json!({"id": format!("mex.response_parse_{}", name), "op": "response_parse", "input": node_json(&node), "expect": expect}));
        checks.reg("mex.response_parse", "mex.json", Some(&format!("mex.response_parse_{}", name)), "MEX plain response parse matches oracle");
    }


    // Depth boundary in the data value (root object plus nested arrays).
    for (name, d) in [("data_depth_126", 126usize), ("data_depth_127", 127usize)] {
        let payload = format!("{{\"data\":{}}}", "[".repeat(d) + &"]".repeat(d));
        let node = iq_result_bytes(&payload);
        let expect = plain_expect(&plain_spec.parse_response(&node.as_node_ref()));
        cases.push(json!({"id": format!("mex.response_parse_{}", name), "op": "response_parse", "input": node_json(&node), "expect": expect}));
        checks.reg("mex.response_parse", "mex.json", Some(&format!("mex.response_parse_{}", name)), "MEX plain response parse matches oracle");
    }

    // Plain parse envelope shapes.
    let envelope_cases: Vec<(&str, Node)> = vec![
        ("string_content", iq_result_raw(nd("result", &[], C::Str("{\"data\":1}".into())))),
        ("result_after_other", nd("iq", &[("type", "result")], C::Nodes(vec![
            nd("other", &[], C::Bytes(b"junk".to_vec())),
            nd("result", &[], C::Bytes(br#"{"data":2}"#.to_vec())),
        ]))),
        ("missing_result", nd("iq", &[("type", "result")], C::None)),
        ("missing_result_wrong_child", iq_result_raw(nd("wrap", &[], C::Nodes(vec![nd("result", &[], C::Bytes(br#"{"data":1}"#.to_vec()))])))),
        ("invalid_empty", iq_result_raw(nd("result", &[], C::None))),
        ("invalid_nodes", iq_result_raw(nd("result", &[], C::Nodes(vec![nd("x", &[], C::None)])))),
        ("json_bad_utf8", iq_result_raw(nd("result", &[], C::Bytes(vec![0xff, 0xfe])))),
    ];
    for (name, node) in &envelope_cases {
        let expect = plain_expect(&plain_spec.parse_response(&node.as_node_ref()));
        cases.push(json!({"id": format!("mex.response_parse_{}", name), "op": "response_parse", "input": node_json(node), "expect": expect}));
        checks.reg("mex.response_parse", "mex.json", Some(&format!("mex.response_parse_{}", name)), "MEX plain response parse matches oracle");
    }

    // Detailed parse payloads.
    let detailed_payloads: Vec<(&str, String)> = vec![
        ("backoff_int30".into(), "{\"data\":null,\"errors\":[{\"message\":\"slow down\",\"extensions\":{\"error_code\":429,\"backoff_sec\":30,\"is_retryable\":true}}]}".into()),
        ("backoff_frac".into(), "{\"data\":null,\"errors\":[{\"message\":\"slow down\",\"extensions\":{\"error_code\":429,\"backoff_sec\":1.0009,\"is_retryable\":false}}]}".into()),
        ("backoff_tiny".into(), "{\"data\":null,\"errors\":[{\"message\":\"slow down\",\"extensions\":{\"error_code\":429,\"backoff_sec\":0.0001}}]}".into()),
        ("backoff_exp".into(), "{\"data\":null,\"errors\":[{\"message\":\"slow down\",\"extensions\":{\"error_code\":429,\"backoff_sec\":1e2}}]}".into()),
        ("backoff_float5".into(), "{\"data\":null,\"errors\":[{\"message\":\"slow down\",\"extensions\":{\"error_code\":429,\"backoff_sec\":5.0}}]}".into()),
        ("backoff_zero_int".into(), "{\"data\":null,\"errors\":[{\"message\":\"broken\",\"extensions\":{\"error_code\":500,\"backoff_sec\":0}}]}".into()),
        ("backoff_zero_float".into(), "{\"data\":null,\"errors\":[{\"message\":\"slow down\",\"extensions\":{\"error_code\":429,\"backoff_sec\":0.0}}]}".into()),
        ("backoff_negative".into(), "{\"data\":null,\"errors\":[{\"message\":\"broken\",\"extensions\":{\"error_code\":500,\"backoff_sec\":-5}}]}".into()),
        ("backoff_string".into(), "{\"data\":null,\"errors\":[{\"message\":\"slow down\",\"extensions\":{\"error_code\":429,\"backoff_sec\":\"30\"}}]}".into()),
        ("backoff_bool".into(), "{\"data\":null,\"errors\":[{\"message\":\"slow down\",\"extensions\":{\"error_code\":429,\"backoff_sec\":true}}]}".into()),
        ("backoff_null".into(), "{\"data\":null,\"errors\":[{\"message\":\"slow down\",\"extensions\":{\"error_code\":429,\"backoff_sec\":null}}]}".into()),
        ("backoff_object".into(), "{\"data\":null,\"errors\":[{\"message\":\"slow down\",\"extensions\":{\"error_code\":429,\"backoff_sec\":{\"sec\":30}}}]}".into()),
        ("backoff_array".into(), "{\"data\":null,\"errors\":[{\"message\":\"slow down\",\"extensions\":{\"error_code\":429,\"backoff_sec\":[30]}}]}".into()),
        ("backoff_1e30".into(), "{\"data\":null,\"errors\":[{\"message\":\"slow down\",\"extensions\":{\"error_code\":429,\"backoff_sec\":1e30}}]}".into()),
        ("backoff_1e999".into(), r#"{"data":null,"errors":[{"message":"slow down","extensions":{"error_code":429,"is_retryable":false,"backoff_sec":1e999}}]}"#.into()),
        ("backoff_u64max".into(), "{\"data\":null,\"errors\":[{\"message\":\"slow down\",\"extensions\":{\"error_code\":429,\"backoff_sec\":18446744073709551615}}]}".into()),
        ("backoff_pow2_64".into(), "{\"data\":null,\"errors\":[{\"message\":\"slow down\",\"extensions\":{\"error_code\":429,\"backoff_sec\":18446744073709551616}}]}".into()),
        ("backoff_bigint_exact".into(), "{\"data\":null,\"errors\":[{\"message\":\"slow down\",\"extensions\":{\"error_code\":429,\"backoff_sec\":9007199254740993}}]}".into()),
        ("backoff_two_half".into(), "{\"data\":null,\"errors\":[{\"message\":\"slow down\",\"extensions\":{\"error_code\":429,\"backoff_sec\":2.5}}]}".into()),
        ("backoff_half".into(), "{\"data\":null,\"errors\":[{\"message\":\"slow down\",\"extensions\":{\"error_code\":429,\"backoff_sec\":0.5}}]}".into()),
        ("all_null_ext".into(), "{\"data\":null,\"errors\":[{\"message\":\"x\",\"extensions\":{\"error_code\":null,\"is_summary\":null,\"is_retryable\":null,\"severity\":null,\"backoff_sec\":null}}]}".into()),
        ("dup_backoff_last_wins".into(), r#"{"data":null,"errors":[{"message":"slow down","extensions":{"error_code":429,"backoff_sec":1,"backoff_sec":30,"is_retryable":true}}]}"#.into()),
        ("hints_selected_summary".into(), "{\"data\":null,\"errors\":[{\"message\":\"other\",\"extensions\":{\"error_code\":403,\"backoff_sec\":99,\"is_retryable\":true}},{\"message\":\"summary\",\"extensions\":{\"error_code\":429,\"is_summary\":true,\"backoff_sec\":7,\"is_retryable\":false}}]}".into()),
        ("hints_selected_first".into(), "{\"data\":null,\"errors\":[{\"message\":\"first plain\",\"extensions\":{\"backoff_sec\":4,\"is_retryable\":true}},{\"message\":\"second plain\",\"extensions\":{\"backoff_sec\":8,\"is_retryable\":false}}]}".into()),
        ("huge_delay_unselected".into(), r#"{"data":null,"errors":[{"message":"other","extensions":{"error_code":403,"backoff_sec":1e999}},{"message":"summary","extensions":{"error_code":429,"is_summary":true,"backoff_sec":7,"is_retryable":false}}]}"#.into()),
        ("retryable_absent".into(), "{\"data\":null,\"errors\":[{\"message\":\"denied\",\"extensions\":{\"error_code\":403}}]}".into()),
        ("json_dup_retryable".into(), "{\"data\":null,\"errors\":[{\"message\":\"x\",\"extensions\":{\"error_code\":429,\"is_retryable\":false,\"is_retryable\":true}}]}".into()),
        ("json_code_string_type".into(), "{\"data\":null,\"errors\":[{\"message\":\"x\",\"extensions\":{\"error_code\":429,\"is_retryable\":\"false\"}}]}".into()),
        ("ok_data".into(), "{\"data\":{\"a\":1},\"errors\":[]}".into()),
    ];
    for (name, payload) in &detailed_payloads {
        let node = iq_result_bytes(payload);
        let expect = detailed_expect(&det_spec.parse_response(&node.as_node_ref()));
        cases.push(json!({"id": format!("mex.detailed_parse_{}", name), "op": "detailed_parse", "input": node_json(&node), "expect": expect}));
        checks.reg("mex.detailed_parse", "mex.json", Some(&format!("mex.detailed_parse_{}", name)), "MEX detailed response parse matches oracle");
    }

    // Detailed envelope errors.
    let det_envelope: Vec<(&str, Node)> = vec![
        ("missing_result", nd("iq", &[("type", "result")], C::None)),
        ("invalid_empty", iq_result_raw(nd("result", &[], C::None))),
        ("json_malformed", iq_result_bytes("oops")),
    ];
    for (name, node) in &det_envelope {
        let expect = detailed_expect(&det_spec.parse_response(&node.as_node_ref()));
        cases.push(json!({"id": format!("mex.detailed_parse_{}", name), "op": "detailed_parse", "input": node_json(node), "expect": expect}));
        checks.reg("mex.detailed_parse", "mex.json", Some(&format!("mex.detailed_parse_{}", name)), "MEX detailed response parse matches oracle");
    }

    // Direct MexResponse JSON parse.
    let direct_payloads: Vec<(&str, &str)> = vec![
        ("summary_severity", "{\"data\":null,\"errors\":[{\"message\":\"Fatal server error\",\"extensions\":{\"error_code\":500,\"is_summary\":true,\"severity\":\"CRITICAL\"}}]}"),
        ("first_plain", "{\"data\":null,\"errors\":[{\"message\":\"a\"}]}"),
        ("code_second_select", "{\"data\":null,\"errors\":[{\"message\":\"a\"},{\"message\":\"b\",\"extensions\":{\"error_code\":403}}]}"),
        ("summary_select", "{\"data\":null,\"errors\":[{\"message\":\"a\",\"extensions\":{\"error_code\":403}},{\"message\":\"s\",\"extensions\":{\"is_summary\":true}}]}"),
        ("empty_errors", "{\"data\":[],\"errors\":[]}"),
        ("empty_obj", "{}"),
        ("backoff_ignored", "{\"errors\":[{\"message\":\"m\",\"extensions\":{\"error_code\":429,\"backoff_sec\":30}}]}"),
        ("severity_kept", "{\"errors\":[{\"message\":\"m\",\"extensions\":{\"severity\":\"WARNING\"}}]}"),
        ("unknown_fields", "{\"data\":1,\"zz\":2,\"errors\":[{\"message\":\"m\",\"extra\":1,\"extensions\":{\"what\":2}}]}"),
        ("ext_null", "{\"errors\":[{\"message\":\"m\",\"extensions\":null}]}"),
        ("json_missing_message", "{\"errors\":[{\"extensions\":{\"error_code\":500}}]}"),
        ("json_code_float", "{\"errors\":[{\"message\":\"m\",\"extensions\":{\"error_code\":404.0}}]}"),
    ];
    for (name, payload) in &direct_payloads {
        let parsed: Result<MexResponse, serde_json::Error> = serde_json::from_str(payload);
        let expect = direct_expect(&parsed);
        cases.push(json!({"id": format!("mex.direct_parse_{}", name), "op": "direct_parse", "input": {"payload": payload}, "expect": expect}));
        checks.reg("mex.direct_parse", "mex.json", Some(&format!("mex.direct_parse_{}", name)), "MEX direct response JSON parse matches oracle");
    }

    // GraphQL error methods over constructed values.
    let method_cases: Vec<(&str, MexGraphQLError, Value)> = vec![
        ("full", MexGraphQLError { message: "Test error".into(), extensions: Some(MexErrorExtensions { error_code: Some(404), is_summary: Some(false), is_retryable: Some(true), severity: Some("WARNING".into()) }) },
            json!({"message": "Test error", "extensions": {"error_code": 404, "is_summary": false, "is_retryable": true, "severity": "WARNING"}})),
        ("no_ext", MexGraphQLError { message: "bare".into(), extensions: None },
            json!({"message": "bare", "extensions": null})),
        ("all_null_ext", MexGraphQLError { message: "nully".into(), extensions: Some(MexErrorExtensions { error_code: None, is_summary: None, is_retryable: None, severity: None }) },
            json!({"message": "nully", "extensions": {"error_code": null, "is_summary": null, "is_retryable": null, "severity": null}})),
        ("summary_true", MexGraphQLError { message: "sum".into(), extensions: Some(MexErrorExtensions { error_code: None, is_summary: Some(true), is_retryable: None, severity: None }) },
            json!({"message": "sum", "extensions": {"error_code": null, "is_summary": true, "is_retryable": null, "severity": null}})),
        ("code_only", MexGraphQLError { message: "coded".into(), extensions: Some(MexErrorExtensions { error_code: Some(500), is_summary: None, is_retryable: None, severity: None }) },
            json!({"message": "coded", "extensions": {"error_code": 500, "is_summary": null, "is_retryable": null, "severity": null}})),
        ("summary_false_code", MexGraphQLError { message: "both".into(), extensions: Some(MexErrorExtensions { error_code: Some(7), is_summary: Some(false), is_retryable: Some(false), severity: Some("INFO".into()) }) },
            json!({"message": "both", "extensions": {"error_code": 7, "is_summary": false, "is_retryable": false, "severity": "INFO"}})),
    ];
    for (name, err, input) in &method_cases {
        let key = format!("{}|{}|{}|{}", opt_i32(&err.error_code()), err.is_summary(), err.has_error_code(), err.message);
        cases.push(json!({"id": format!("mex.error_methods_{}", name), "op": "error_methods", "input": input, "expect": {"ok": true, "key": key}}));
        checks.reg("mex.error_methods", "mex.json", Some(&format!("mex.error_methods_{}", name)), "MEX GraphQL error methods match oracle");
    }

    // Fatal error display and debug.
    let fatal_cases: Vec<(&str, MexFatalError)> = vec![
        ("basic", MexFatalError { query: "WAWebMexTestQuery", code: 404, message: "no username".into() }),
        ("quoted", MexFatalError { query: "Q", code: 500, message: "say \"hi\" \\ ok".into() }),
    ];
    for (name, fatal) in &fatal_cases {
        cases.push(json!({"id": format!("mex.fatal_display_{}", name), "op": "fatal_display",
            "input": {"query": fatal.query, "code": fatal.code, "message": fatal.message},
            "expect": {"ok": true, "key": fatal.to_string(), "debug": format!("{:?}", fatal)}}));
        checks.reg("mex.fatal_display", "mex.json", Some(&format!("mex.fatal_display_{}", name)), "MEX fatal error display and debug match oracle");
    }

    // Stale persisted query heuristic, read through the warn line the parse emits.
    let stale_messages: Vec<(&str, &str)> = vec![
        ("doc_id_text", "PersistedQuery `doc_id` 1234 not found"),
        ("persisted_query_words", "Persisted query not registered"),
        ("persistedquery_joined", "PersistedQueryNotFound"),
        ("document_not_found", "Document not found for id"),
        ("unknown_query", "Unknown query identifier"),
        ("plain_other", "Group does not exist"),
        ("doc_id_upper", "DOC_ID rotated"),
        ("unknown_query_upper", "UNKNOWN QUERY returned"),
        ("empty_message", ""),
    ];
    for (name, message) in &stale_messages {
        capture_clear();
        let payload = json!({"data": null, "errors": [{"message": message}]}).to_string();
        let node = iq_result_bytes(&payload);
        let parsed = det_spec.parse_response(&node.as_node_ref());
        assert!(parsed.is_err(), "stale case payload is a fatal error");
        let warned = capture_has_mex_stale_warn();
        cases.push(json!({"id": format!("mex.stale_heuristic_{}", name), "op": "stale_heuristic", "input": {"message": message}, "expect": {"ok": true, "key": warned.to_string()}}));
        checks.reg("mex.stale_heuristic", "mex.json", Some(&format!("mex.stale_heuristic_{}", name)), "MEX stale persisted query heuristic matches oracle warn line");
    }

    crate::common::write_fixture(dir, "mex.json", &json!({"cases": cases}));
}
