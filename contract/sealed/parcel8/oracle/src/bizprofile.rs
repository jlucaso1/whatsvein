use serde_json::{json, Value};
use wacore::iq::business::{
    parse_catalog_nonce_notification, BusinessCategory, BusinessHourMode, BusinessHoursConfig,
    BusinessHoursUpdate, BusinessProfile, BusinessProfileSpec, BusinessProfileUpdate,
    BusinessProfileUpdateError, BusinessProfileUpdateSpec, CatalogNonceRequestSpec,
    CatalogTokenExchangeSpec, CoverPhotoUpload, DayOfWeek, RemoveCoverPhotoSpec, SetCoverPhotoSpec,
    BUSINESS_PROFILE_MAX_WEBSITES,
};
use wacore::iq::spec::IqSpec;
use wacore_binary::Node;

use crate::common::{jid, nd, node_json, write_fixture, Checks, C};
use crate::specs::query_json;

fn ostr(v: &Option<String>) -> String {
    match v {
        Some(s) => s.clone(),
        None => "null".into(),
    }
}

fn profile_key(p: &BusinessProfile) -> String {
    let cats: Vec<String> = p
        .categories
        .iter()
        .map(|c: &BusinessCategory| format!("{}:{}", c.id, c.name))
        .collect();
    let configs = match &p.business_hours.business_config {
        Some(list) => list
            .iter()
            .map(|c| {
                format!(
                    "{},{},{},{}",
                    c.day_of_week.as_str(),
                    c.mode.as_str(),
                    c.open_time
                        .map(|n| n.to_string())
                        .unwrap_or_else(|| "null".into()),
                    c.close_time
                        .map(|n| n.to_string())
                        .unwrap_or_else(|| "null".into())
                )
            })
            .collect::<Vec<_>>()
            .join(";"),
        None => "null".into(),
    };
    format!(
        "{}|{}|{}|{}|{}|{}|{}|{}",
        p.wid
            .as_ref()
            .map(|j| j.to_string())
            .unwrap_or_else(|| "null".into()),
        p.description,
        ostr(&p.email),
        p.website.join(";"),
        cats.join(";"),
        ostr(&p.address),
        ostr(&p.business_hours.timezone),
        configs
    )
}

fn parse_f64_token(v: &Value) -> Option<f64> {
    match v.as_str() {
        Some("NaN") => Some(f64::NAN),
        Some("inf") => Some(f64::INFINITY),
        Some("-inf") => Some(f64::NEG_INFINITY),
        Some(s) => Some(s.parse::<f64>().unwrap()),
        None => None,
    }
}

fn opt_string(v: &Value) -> Option<String> {
    v.as_str().map(|s| s.to_string())
}

fn opt_string_list(v: &Value) -> Option<Vec<String>> {
    v.as_array().map(|list| {
        list.iter()
            .map(|item| item.as_str().unwrap().to_string())
            .collect()
    })
}

fn update_from_json(v: &Value) -> BusinessProfileUpdate {
    let hours = if v["business_hours"].is_null() {
        None
    } else {
        let h = &v["business_hours"];
        Some(BusinessHoursUpdate {
            timezone: opt_string(&h["timezone"]),
            note: opt_string(&h["note"]),
            config: h["config"]
                .as_array()
                .unwrap()
                .iter()
                .map(|c| {
                    let mut config = BusinessHoursConfig::new(
                        DayOfWeek::from(c["day"].as_str().unwrap()),
                        BusinessHourMode::from(c["mode"].as_str().unwrap()),
                    );
                    config.open_time = c["open"].as_u64().map(|n| n as u32);
                    config.close_time = c["close"].as_u64().map(|n| n as u32);
                    config
                })
                .collect(),
        })
    };
    BusinessProfileUpdate {
        address: opt_string(&v["address"]),
        latitude: parse_f64_token(&v["latitude"]),
        longitude: parse_f64_token(&v["longitude"]),
        description: opt_string(&v["description"]),
        email: opt_string(&v["email"]),
        websites: opt_string_list(&v["websites"]),
        categories: opt_string_list(&v["categories"]),
        business_hours: hours,
    }
}

fn upd(patch: Value) -> Value {
    let mut base = json!({
        "address": null, "latitude": null, "longitude": null, "description": null,
        "email": null, "websites": null, "categories": null, "business_hours": null
    });
    for (k, v) in patch.as_object().unwrap() {
        base[k] = v.clone();
    }
    base
}

fn hours(timezone: Value, note: Value, config: Value) -> Value {
    json!({"timezone": timezone, "note": note, "config": config})
}

fn cfg(day: &str, mode: &str, open: Value, close: Value) -> Value {
    json!({"day": day, "mode": mode, "open": open, "close": close})
}

fn update_err_code(e: &BusinessProfileUpdateError) -> &'static str {
    match e {
        BusinessProfileUpdateError::Empty => "Empty",
        BusinessProfileUpdateError::TooManyWebsites { .. } => "TooManyWebsites",
        BusinessProfileUpdateError::InvalidBusinessHourTime { .. } => "InvalidBusinessHourTime",
        BusinessProfileUpdateError::MismatchedBusinessHourMode { .. } => {
            "MismatchedBusinessHourMode"
        }
        BusinessProfileUpdateError::IncompleteBusinessHourRange { .. } => {
            "IncompleteBusinessHourRange"
        }
        BusinessProfileUpdateError::InvalidCoordinate { .. } => "InvalidCoordinate",
        _ => "Other",
    }
}

pub fn gen(dir: &std::path::Path, checks: &mut Checks) {
    let mut cases: Vec<Value> = Vec::new();
    let mut reg = |cases: &mut Vec<Value>,
                   checks: &mut Checks,
                   kind: &str,
                   name: &str,
                   case: Value,
                   assert: &str| {
        let id = format!("biz.{}", name);
        let mut case = case;
        case["id"] = json!(id);
        cases.push(case);
        checks.reg(kind, "business.json", Some(&id), assert);
    };

    reg(
        &mut cases,
        checks,
        "biz.constants",
        "constants_table",
        json!({
            "op": "constants", "expect": {"key": BUSINESS_PROFILE_MAX_WEBSITES.to_string()}
        }),
        "business profile max websites matches oracle",
    );

    // Profile read spec build.
    for (name, jid_s) in [
        ("pn", "5511999999999@s.whatsapp.net"),
        ("lid", "123456789@lid"),
        ("device", "5511999999999:4@s.whatsapp.net"),
    ] {
        let spec = BusinessProfileSpec::new(&jid(jid_s));
        reg(
            &mut cases,
            checks,
            "biz.profile_build",
            &format!("profile_build_{}", name),
            json!({
                "op": "profile_build", "input": {"jid": jid_s}, "expect": query_json(&spec.build_iq())
            }),
            "business profile spec build matches oracle query",
        );
    }

    // Profile read parse.
    let text_child = |tag: &'static str, value: &str| nd(tag, &[], C::Str(value.to_string()));
    let profile_node = |children: Vec<Node>| {
        nd(
            "iq",
            &[("type", "result")],
            C::Nodes(vec![nd(
                "business_profile",
                &[("v", "244")],
                C::Nodes(vec![nd(
                    "profile",
                    &[("jid", "5511999999999@s.whatsapp.net")],
                    C::Nodes(children),
                )]),
            )]),
        )
    };
    let full_children = vec![
        text_child("description", "We fix things"),
        text_child("address", "221B Baker Street"),
        text_child("email", "shop@example.invalid"),
        text_child("website", "https://a.example.invalid"),
        text_child("website", "https://b.example.invalid"),
        nd(
            "categories",
            &[],
            C::Nodes(vec![
                nd("category", &[("id", "cat1")], C::Str("Retail".into())),
                nd("category", &[("id", "cat2")], C::Str("Services".into())),
            ]),
        ),
        nd(
            "business_hours",
            &[("timezone", "America/Araguaina")],
            C::Nodes(vec![
                nd(
                    "business_hours_config",
                    &[("day_of_week", "mon"), ("mode", "open_24h")],
                    C::None,
                ),
                nd(
                    "business_hours_config",
                    &[
                        ("day_of_week", "tue"),
                        ("mode", "specific_hours"),
                        ("open_time", "480"),
                        ("close_time", "1080"),
                    ],
                    C::None,
                ),
            ]),
        ),
    ];
    let profile_cases: Vec<(&str, Node)> = vec![
        ("full", profile_node(full_children.clone())),
        ("empty_profile", profile_node(vec![])),
        (
            "missing_business_profile",
            nd("iq", &[("type", "result")], C::Nodes(vec![])),
        ),
        (
            "missing_profile",
            nd(
                "iq",
                &[],
                C::Nodes(vec![nd("business_profile", &[], C::Nodes(vec![]))]),
            ),
        ),
        ("no_content", nd("iq", &[], C::None)),
        (
            "bad_wid",
            nd(
                "iq",
                &[],
                C::Nodes(vec![nd(
                    "business_profile",
                    &[],
                    C::Nodes(vec![nd(
                        "profile",
                        &[("jid", "x@unknownserver")],
                        C::Nodes(vec![text_child("description", "D")]),
                    )]),
                )]),
            ),
        ),
        (
            "no_wid",
            nd(
                "iq",
                &[],
                C::Nodes(vec![nd(
                    "business_profile",
                    &[],
                    C::Nodes(vec![nd(
                        "profile",
                        &[],
                        C::Nodes(vec![text_child("description", "D")]),
                    )]),
                )]),
            ),
        ),
        (
            "description_bytes",
            profile_node(vec![nd(
                "description",
                &[],
                C::Bytes(b"bytes desc".to_vec()),
            )]),
        ),
        (
            "description_bad_utf8",
            profile_node(vec![nd("description", &[], C::Bytes(vec![0xff]))]),
        ),
        (
            "description_node_content",
            profile_node(vec![nd(
                "description",
                &[],
                C::Nodes(vec![text_child("x", "y")]),
            )]),
        ),
        (
            "website_skips_unreadable",
            profile_node(vec![
                text_child("website", "https://a.example.invalid"),
                nd("website", &[], C::None),
                nd("website", &[], C::Bytes(vec![0xff])),
                text_child("website", ""),
            ]),
        ),
        (
            "category_no_id_skipped",
            profile_node(vec![nd(
                "categories",
                &[],
                C::Nodes(vec![
                    nd("category", &[], C::Str("NoId".into())),
                    nd("category", &[("id", "cat9")], C::None),
                    nd(
                        "category",
                        &[("id", "cat10")],
                        C::Bytes(b"BytesName".to_vec()),
                    ),
                ]),
            )]),
        ),
        (
            "categories_empty",
            profile_node(vec![nd("categories", &[], C::Nodes(vec![]))]),
        ),
        (
            "hours_no_configs",
            profile_node(vec![nd(
                "business_hours",
                &[("timezone", "UTC")],
                C::Nodes(vec![]),
            )]),
        ),
        (
            "hours_config_missing_attrs",
            profile_node(vec![nd(
                "business_hours",
                &[],
                C::Nodes(vec![
                    nd("business_hours_config", &[("mode", "open_24h")], C::None),
                    nd("business_hours_config", &[("day_of_week", "mon")], C::None),
                    nd(
                        "business_hours_config",
                        &[("day_of_week", "fri"), ("mode", "appointment_only")],
                        C::None,
                    ),
                ]),
            )]),
        ),
        (
            "hours_bad_times",
            profile_node(vec![nd(
                "business_hours",
                &[],
                C::Nodes(vec![
                    nd(
                        "business_hours_config",
                        &[
                            ("day_of_week", "wed"),
                            ("mode", "specific_hours"),
                            ("open_time", "abc"),
                            ("close_time", "4294967296"),
                        ],
                        C::None,
                    ),
                    nd(
                        "business_hours_config",
                        &[
                            ("day_of_week", "thu"),
                            ("mode", "specific_hours"),
                            ("open_time", "+60"),
                            ("close_time", "4294967295"),
                        ],
                        C::None,
                    ),
                ]),
            )]),
        ),
        (
            "hours_other_day_mode",
            profile_node(vec![nd(
                "business_hours",
                &[],
                C::Nodes(vec![nd(
                    "business_hours_config",
                    &[
                        ("day_of_week", "someday"),
                        ("mode", "whenever"),
                        ("open_time", "0"),
                        ("close_time", "1439"),
                    ],
                    C::None,
                )]),
            )]),
        ),
        (
            "dup_description_first",
            profile_node(vec![
                text_child("description", "first"),
                text_child("description", "second"),
            ]),
        ),
        (
            "address_email_bytes",
            profile_node(vec![
                nd("address", &[], C::Bytes(b"Addr".to_vec())),
                nd("email", &[], C::Bytes(vec![0xfe])),
            ]),
        ),
        (
            "profile_not_first_child",
            nd(
                "iq",
                &[],
                C::Nodes(vec![
                    nd("note", &[], C::None),
                    nd(
                        "business_profile",
                        &[],
                        C::Nodes(vec![
                            nd("note", &[], C::None),
                            nd(
                                "profile",
                                &[("jid", "111@s.whatsapp.net")],
                                C::Nodes(vec![text_child("description", "D")]),
                            ),
                        ]),
                    ),
                ]),
            ),
        ),
        (
            "second_business_profile_ignored",
            nd(
                "iq",
                &[],
                C::Nodes(vec![
                    nd("business_profile", &[], C::Nodes(vec![])),
                    nd(
                        "business_profile",
                        &[],
                        C::Nodes(vec![nd(
                            "profile",
                            &[],
                            C::Nodes(vec![text_child("description", "D")]),
                        )]),
                    ),
                ]),
            ),
        ),
        (
            "hours_timezone_empty",
            profile_node(vec![nd(
                "business_hours",
                &[("timezone", "")],
                C::Nodes(vec![nd(
                    "business_hours_config",
                    &[("day_of_week", "sat"), ("mode", "open_24h")],
                    C::None,
                )]),
            )]),
        ),
    ];
    let read_spec = BusinessProfileSpec::new(&jid("5511999999999@s.whatsapp.net"));
    for (name, node) in &profile_cases {
        let parsed = read_spec.parse_response(&node.as_node_ref()).unwrap();
        let key = match &parsed {
            Some(p) => profile_key(p),
            None => "null".into(),
        };
        reg(
            &mut cases,
            checks,
            "biz.profile_parse",
            &format!("profile_parse_{}", name),
            json!({
                "op": "profile_parse", "input": node_json(node), "expect": {"key": key}
            }),
            "business profile parse matches oracle",
        );
    }

    // Hours config constructors.
    for (name, config) in [
        (
            "new",
            BusinessHoursConfig::new(DayOfWeek::Monday, BusinessHourMode::Open24H),
        ),
        (
            "with_hours",
            BusinessHoursConfig::with_hours(
                DayOfWeek::Tuesday,
                BusinessHourMode::SpecificHours,
                480,
                1080,
            ),
        ),
    ] {
        let key = format!(
            "{},{},{},{}",
            config.day_of_week.as_str(),
            config.mode.as_str(),
            config
                .open_time
                .map(|n| n.to_string())
                .unwrap_or_else(|| "null".into()),
            config
                .close_time
                .map(|n| n.to_string())
                .unwrap_or_else(|| "null".into())
        );
        reg(
            &mut cases,
            checks,
            "biz.hours_config",
            &format!("hours_config_{}", name),
            json!({
                "op": "hours_config", "input": {"form": name}, "expect": {"key": key}
            }),
            "business hours config constructor matches oracle",
        );
    }

    // Profile update builds.
    let build_cases: Vec<(&str, Value)> = vec![
        ("address_only", upd(json!({"address": "221B Baker Street"}))),
        (
            "coords",
            upd(json!({"latitude": "-23.5505", "longitude": "-46.6333"})),
        ),
        (
            "coords_integral",
            upd(json!({"latitude": "90", "longitude": "-180"})),
        ),
        (
            "coords_negzero",
            upd(json!({"latitude": "-0.0", "longitude": "0.0"})),
        ),
        (
            "coords_small",
            upd(json!({"latitude": "0.00001", "longitude": "0.0001"})),
        ),
        (
            "text_fields",
            upd(
                json!({"description": "We fix things", "email": "shop@example.invalid", "address": ""}),
            ),
        ),
        (
            "websites_one",
            upd(json!({"websites": ["https://a.example.invalid"]})),
        ),
        (
            "websites_two",
            upd(json!({"websites": ["https://a.example.invalid", "https://b.example.invalid"]})),
        ),
        ("websites_clear", upd(json!({"websites": []}))),
        ("categories", upd(json!({"categories": ["cat1", "cat2"]}))),
        ("categories_clear", upd(json!({"categories": []}))),
        (
            "hours_full",
            upd(
                json!({"business_hours": hours(json!("America/Araguaina"), json!("Call first"), json!([
                    cfg("mon", "specific_hours", json!(480), json!(1080)),
                    cfg("tue", "open_24h", Value::Null, Value::Null),
                ]))}),
            ),
        ),
        (
            "hours_no_timezone_note",
            upd(
                json!({"business_hours": hours(Value::Null, Value::Null, json!([
                    cfg("sat", "appointment_only", Value::Null, Value::Null),
                ]))}),
            ),
        ),
        (
            "hours_empty_note",
            upd(json!({"business_hours": hours(json!("UTC"), json!(""), json!([]))})),
        ),
        (
            "hours_empty_config",
            upd(json!({"business_hours": hours(Value::Null, Value::Null, json!([]))})),
        ),
        (
            "hours_other_mode_ranged",
            upd(
                json!({"business_hours": hours(Value::Null, Value::Null, json!([
                    cfg("someday", "whenever", json!(60), json!(120)),
                ]))}),
            ),
        ),
        (
            "hours_other_mode_unranged",
            upd(
                json!({"business_hours": hours(Value::Null, Value::Null, json!([
                    cfg("someday", "whenever", Value::Null, Value::Null),
                ]))}),
            ),
        ),
        (
            "hours_midnight_range",
            upd(
                json!({"business_hours": hours(Value::Null, Value::Null, json!([
                    cfg("fri", "specific_hours", json!(1320), json!(120)),
                ]))}),
            ),
        ),
        (
            "hours_bounds",
            upd(
                json!({"business_hours": hours(Value::Null, Value::Null, json!([
                    cfg("sun", "specific_hours", json!(0), json!(1439)),
                ]))}),
            ),
        ),
        (
            "everything",
            upd(json!({
                "address": "A", "latitude": "1.5", "longitude": "2.5", "description": "D",
                "email": "e@example.invalid", "websites": ["https://a.example.invalid"],
                "categories": ["cat1"],
                "business_hours": hours(json!("UTC"), json!("note"), json!([cfg("wed", "specific_hours", json!(540), json!(1020))]))
            })),
        ),
    ];
    for (name, input) in &build_cases {
        let update = update_from_json(input);
        let spec = BusinessProfileUpdateSpec::new(&update)
            .unwrap_or_else(|e| panic!("build case {} must validate: {}", name, e));
        reg(
            &mut cases,
            checks,
            "biz.update_build",
            &format!("update_build_{}", name),
            json!({
                "op": "update_build", "input": input, "expect": query_json(&spec.build_iq())
            }),
            "business profile update build matches oracle query",
        );
    }

    // Profile update validation errors.
    let error_cases: Vec<(&str, Value)> = vec![
        ("empty", upd(json!({}))),
        (
            "too_many_websites",
            upd(json!({"websites": ["a", "b", "c"]})),
        ),
        (
            "too_many_websites_count",
            upd(json!({"websites": ["a", "b", "c", "d", "e"]})),
        ),
        ("latitude_over", upd(json!({"latitude": "90.0001"}))),
        ("latitude_under", upd(json!({"latitude": "-91"}))),
        ("latitude_nan", upd(json!({"latitude": "NaN"}))),
        ("latitude_inf", upd(json!({"latitude": "inf"}))),
        ("latitude_huge", upd(json!({"latitude": "1e30"}))),
        ("longitude_over", upd(json!({"longitude": "180.5"}))),
        ("longitude_neg_inf", upd(json!({"longitude": "-inf"}))),
        (
            "longitude_tiny_over",
            upd(json!({"longitude": "-180.0000001"})),
        ),
        (
            "websites_before_latitude",
            upd(json!({"websites": ["a", "b", "c"], "latitude": "999"})),
        ),
        (
            "latitude_before_longitude",
            upd(json!({"latitude": "999", "longitude": "999"})),
        ),
        (
            "open_at_1440",
            upd(
                json!({"business_hours": hours(Value::Null, Value::Null, json!([cfg("mon", "specific_hours", json!(1440), json!(1500))]))}),
            ),
        ),
        (
            "close_at_1440",
            upd(
                json!({"business_hours": hours(Value::Null, Value::Null, json!([cfg("tue", "specific_hours", json!(480), json!(1440))]))}),
            ),
        ),
        (
            "open_huge",
            upd(
                json!({"business_hours": hours(Value::Null, Value::Null, json!([cfg("wed", "specific_hours", json!(4294967295u64), json!(60))]))}),
            ),
        ),
        (
            "specific_no_range",
            upd(
                json!({"business_hours": hours(Value::Null, Value::Null, json!([cfg("thu", "specific_hours", Value::Null, Value::Null)]))}),
            ),
        ),
        (
            "open24_ranged",
            upd(
                json!({"business_hours": hours(Value::Null, Value::Null, json!([cfg("fri", "open_24h", json!(0), json!(1439))]))}),
            ),
        ),
        (
            "appointment_ranged",
            upd(
                json!({"business_hours": hours(Value::Null, Value::Null, json!([cfg("sat", "appointment_only", json!(480), json!(1080))]))}),
            ),
        ),
        (
            "open_only_specific",
            upd(
                json!({"business_hours": hours(Value::Null, Value::Null, json!([cfg("sun", "specific_hours", json!(480), Value::Null)]))}),
            ),
        ),
        (
            "close_only_open24",
            upd(
                json!({"business_hours": hours(Value::Null, Value::Null, json!([cfg("mon", "open_24h", Value::Null, json!(1080))]))}),
            ),
        ),
        (
            "open_only_other_mode",
            upd(
                json!({"business_hours": hours(Value::Null, Value::Null, json!([cfg("someday", "whenever", json!(480), Value::Null)]))}),
            ),
        ),
        (
            "second_config_fails",
            upd(
                json!({"business_hours": hours(Value::Null, Value::Null, json!([
                    cfg("mon", "open_24h", Value::Null, Value::Null),
                    cfg("tue", "specific_hours", Value::Null, Value::Null),
                ]))}),
            ),
        ),
        (
            "minutes_before_pairing",
            upd(
                json!({"business_hours": hours(Value::Null, Value::Null, json!([cfg("wed", "open_24h", json!(1440), Value::Null)]))}),
            ),
        ),
        (
            "coord_before_hours",
            upd(json!({
                "latitude": "999",
                "business_hours": hours(Value::Null, Value::Null, json!([cfg("mon", "specific_hours", Value::Null, Value::Null)]))
            })),
        ),
        (
            "other_day_mismatch",
            upd(
                json!({"business_hours": hours(Value::Null, Value::Null, json!([cfg("someday", "specific_hours", Value::Null, Value::Null)]))}),
            ),
        ),
        (
            "latitude_small_exp",
            upd(json!({"latitude": "1e-7", "longitude": "999"})),
        ),
        ("longitude_exp_over", upd(json!({"longitude": "1.5e3"}))),
    ];
    for (name, input) in &error_cases {
        let update = update_from_json(input);
        let err = BusinessProfileUpdateSpec::new(&update)
            .err()
            .unwrap_or_else(|| panic!("error case {} must fail validation", name));
        reg(
            &mut cases,
            checks,
            "biz.update_error",
            &format!("update_error_{}", name),
            json!({
                "op": "update_error", "input": input,
                "expect": {"ok": false, "error": {"code": update_err_code(&err), "message": err.to_string(), "debug": format!("{:?}", err)}}
            }),
            "business profile update validation error matches oracle",
        );
    }

    // Cover photo specs.
    for (name, upload) in [
        (
            "set_plain",
            CoverPhotoUpload {
                id: "fbid1".into(),
                token: "hmac1".into(),
                timestamp: 1700000000,
            },
        ),
        (
            "set_negative_ts",
            CoverPhotoUpload {
                id: "fbid2".into(),
                token: "".into(),
                timestamp: -5,
            },
        ),
        (
            "set_empty_id",
            CoverPhotoUpload {
                id: "".into(),
                token: "t".into(),
                timestamp: 0,
            },
        ),
    ] {
        let spec = SetCoverPhotoSpec::new(upload.clone());
        reg(
            &mut cases,
            checks,
            "biz.cover_build",
            &format!("cover_{}", name),
            json!({
                "op": "cover_set_build",
                "input": {"id": upload.id, "token": upload.token, "timestamp": upload.timestamp},
                "expect": query_json(&spec.build_iq())
            }),
            "set cover photo build matches oracle query",
        );
    }
    for (name, id) in [("remove_plain", "fbid1"), ("remove_empty", "")] {
        let spec = RemoveCoverPhotoSpec::new(id);
        reg(
            &mut cases,
            checks,
            "biz.cover_build",
            &format!("cover_{}", name),
            json!({
                "op": "cover_remove_build", "input": {"id": id}, "expect": query_json(&spec.build_iq())
            }),
            "remove cover photo build matches oracle query",
        );
    }
    let bare_iq = nd("iq", &[("type", "result")], C::None);
    let set_spec = SetCoverPhotoSpec::new(CoverPhotoUpload {
        id: "x".into(),
        token: "y".into(),
        timestamp: 1,
    });
    reg(
        &mut cases,
        checks,
        "biz.cover_parse",
        "cover_set_parse",
        json!({
            "op": "cover_set_parse", "input": node_json(&bare_iq),
            "expect": {"key": ({ set_spec.parse_response(&bare_iq.as_node_ref()).unwrap(); "true" })}
        }),
        "set cover photo parse matches oracle",
    );
    let remove_spec = RemoveCoverPhotoSpec::new("x");
    reg(
        &mut cases,
        checks,
        "biz.cover_parse",
        "cover_remove_parse",
        json!({
            "op": "cover_remove_parse", "input": node_json(&bare_iq),
            "expect": {"key": ({ remove_spec.parse_response(&bare_iq.as_node_ref()).unwrap(); "true" })}
        }),
        "remove cover photo parse matches oracle",
    );

    // Catalog nonce spec.
    let nonce_spec = CatalogNonceRequestSpec;
    reg(
        &mut cases,
        checks,
        "biz.catalog_nonce_build",
        "catalog_nonce_build",
        json!({
            "op": "catalog_nonce_build",
            "expect": {
                "query": query_json(&nonce_spec.build_iq()),
                "attrs": nonce_spec.additional_iq_attributes().iter().map(|(k, v)| json!([k, v])).collect::<Vec<_>>()
            }
        }),
        "catalog nonce build and attributes match oracle",
    );
    let nonce_cases: Vec<(&str, Node)> = vec![
        (
            "success",
            nd(
                "iq",
                &[],
                C::Nodes(vec![nd("result", &[("status", "Success")], C::None)]),
            ),
        ),
        (
            "recovery",
            nd(
                "iq",
                &[],
                C::Nodes(vec![nd(
                    "result",
                    &[("status", "RecoveryRequired")],
                    C::None,
                )]),
            ),
        ),
        (
            "unknown_status",
            nd(
                "iq",
                &[],
                C::Nodes(vec![nd("result", &[("status", "Failed")], C::None)]),
            ),
        ),
        (
            "missing_status",
            nd("iq", &[], C::Nodes(vec![nd("result", &[], C::None)])),
        ),
        ("missing_result", nd("iq", &[], C::Nodes(vec![]))),
        ("no_content", nd("iq", &[], C::None)),
        (
            "result_not_first",
            nd(
                "iq",
                &[],
                C::Nodes(vec![
                    nd("note", &[], C::None),
                    nd("result", &[("status", "Success")], C::None),
                ]),
            ),
        ),
        (
            "dup_result_first",
            nd(
                "iq",
                &[],
                C::Nodes(vec![
                    nd("result", &[("status", "RecoveryRequired")], C::None),
                    nd("result", &[("status", "Success")], C::None),
                ]),
            ),
        ),
    ];
    for (name, node) in &nonce_cases {
        let parsed = nonce_spec.parse_response(&node.as_node_ref()).unwrap();
        let key = parsed
            .map(|s| format!("{}|{}", s.as_str(), s.as_str()))
            .unwrap_or_else(|| "null".into());
        reg(
            &mut cases,
            checks,
            "biz.catalog_nonce_parse",
            &format!("catalog_nonce_parse_{}", name),
            json!({
                "op": "catalog_nonce_parse", "input": node_json(node), "expect": {"key": key}
            }),
            "catalog nonce parse matches oracle",
        );
    }

    // Catalog token exchange spec.
    for (name, code) in [
        ("plain", "fixture-nonce"),
        ("empty", ""),
        ("spaces", " a b "),
    ] {
        let spec = CatalogTokenExchangeSpec(code);
        reg(
            &mut cases,
            checks,
            "biz.catalog_token_build",
            &format!("catalog_token_build_{}", name),
            json!({
                "op": "catalog_token_build", "input": {"code": code},
                "expect": {
                    "query": query_json(&spec.build_iq()),
                    "attrs": spec.additional_iq_attributes().iter().map(|(k, v)| json!([k, v])).collect::<Vec<_>>()
                }
            }),
            "catalog token exchange build and attributes match oracle",
        );
    }
    let token_spec = CatalogTokenExchangeSpec("fixture-nonce");
    let token_cases: Vec<(&str, Node)> = vec![
        (
            "string_token",
            nd(
                "iq",
                &[],
                C::Nodes(vec![nd("access_token", &[], C::Str("tok123".into()))]),
            ),
        ),
        (
            "bytes_token",
            nd(
                "iq",
                &[],
                C::Nodes(vec![nd("access_token", &[], C::Bytes(b"tok456".to_vec()))]),
            ),
        ),
        (
            "spaces_kept",
            nd(
                "iq",
                &[],
                C::Nodes(vec![nd("access_token", &[], C::Str(" tok ".into()))]),
            ),
        ),
        (
            "blank_token",
            nd(
                "iq",
                &[],
                C::Nodes(vec![nd("access_token", &[], C::Bytes(b" ".to_vec()))]),
            ),
        ),
        (
            "empty_token",
            nd(
                "iq",
                &[],
                C::Nodes(vec![nd("access_token", &[], C::Str("".into()))]),
            ),
        ),
        (
            "bad_utf8_token",
            nd(
                "iq",
                &[],
                C::Nodes(vec![nd("access_token", &[], C::Bytes(vec![0xff]))]),
            ),
        ),
        ("missing_token", nd("iq", &[], C::Nodes(vec![]))),
        (
            "node_content_token",
            nd(
                "iq",
                &[],
                C::Nodes(vec![nd(
                    "access_token",
                    &[],
                    C::Nodes(vec![nd("x", &[], C::None)]),
                )]),
            ),
        ),
        (
            "no_content_token",
            nd("iq", &[], C::Nodes(vec![nd("access_token", &[], C::None)])),
        ),
        (
            "dup_token_first",
            nd(
                "iq",
                &[],
                C::Nodes(vec![
                    nd("access_token", &[], C::Str("first".into())),
                    nd("access_token", &[], C::Str("second".into())),
                ]),
            ),
        ),
    ];
    for (name, node) in &token_cases {
        let parsed = token_spec.parse_response(&node.as_node_ref()).unwrap();
        let key = parsed
            .map(|s| s.to_string())
            .unwrap_or_else(|| "null".into());
        reg(
            &mut cases,
            checks,
            "biz.catalog_token_parse",
            &format!("catalog_token_parse_{}", name),
            json!({
                "op": "catalog_token_parse", "input": node_json(node), "expect": {"key": key}
            }),
            "catalog token exchange parse matches oracle",
        );
    }

    // Catalog nonce notification.
    let notif_cases: Vec<(&str, Node)> = vec![
        (
            "string_nonce",
            nd(
                "notification",
                &[],
                C::Nodes(vec![nd(
                    "wa_ad_account_nonce",
                    &[],
                    C::Str("nonce1".into()),
                )]),
            ),
        ),
        (
            "bytes_nonce",
            nd(
                "notification",
                &[],
                C::Nodes(vec![nd(
                    "wa_ad_account_nonce",
                    &[],
                    C::Bytes(b"nonce2".to_vec()),
                )]),
            ),
        ),
        (
            "blank_nonce",
            nd(
                "notification",
                &[],
                C::Nodes(vec![nd("wa_ad_account_nonce", &[], C::Str("  ".into()))]),
            ),
        ),
        ("missing_nonce", nd("notification", &[], C::Nodes(vec![]))),
        (
            "bad_utf8_nonce",
            nd(
                "notification",
                &[],
                C::Nodes(vec![nd("wa_ad_account_nonce", &[], C::Bytes(vec![0xfe]))]),
            ),
        ),
        (
            "spaces_kept",
            nd(
                "notification",
                &[],
                C::Nodes(vec![nd("wa_ad_account_nonce", &[], C::Str(" n ".into()))]),
            ),
        ),
    ];
    for (name, node) in &notif_cases {
        let key = parse_catalog_nonce_notification(&node.as_node_ref())
            .map(|s| s.to_string())
            .unwrap_or_else(|| "null".into());
        reg(
            &mut cases,
            checks,
            "biz.nonce_notification",
            &format!("nonce_notification_{}", name),
            json!({
                "op": "nonce_notification", "input": node_json(node), "expect": {"key": key}
            }),
            "catalog nonce notification parse matches oracle",
        );
    }

    write_fixture(
        dir,
        "business.json",
        &json!({
            "oracle": crate::common::oracle_info(),
            "cases": cases,
        }),
    );
}
