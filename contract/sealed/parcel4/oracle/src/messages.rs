use crate::common::*;
use serde_json::{json, Value};
use waproto::protobuf::{DecodeOptions, Enumeration, Message, MessageField};
use waproto::whatsapp as wa;

fn enc<T: Message>(m: &T) -> Vec<u8> {
    m.encode_to_vec()
}

fn dec<T: Message>(b: &[u8]) -> T {
    T::decode_from_slice(b).unwrap_or_else(|e| panic!("builder decode failed: {e:?}"))
}

fn mf<T: Message>(name: &str, f: &TField) -> T {
    dec(&build(name, subfields(f)))
}

fn closed<E: Enumeration>(n: i32) -> E {
    E::from_i32(n).unwrap_or_else(|| panic!("unknown closed enum value {n}"))
}

pub fn build(name: &str, fields: &[TField]) -> Vec<u8> {
    match name {
        "SyncdVersion" => {
            let mut m = wa::SyncdVersion::default();
            for f in fields {
                match f.num {
                    1 => m.version = Some(as_uint(f)),
                    n => panic!("SyncdVersion field {n}"),
                }
            }
            enc(&m)
        }
        "KeyId" => {
            let mut m = wa::KeyId::default();
            for f in fields {
                match f.num {
                    1 => m.id = Some(as_bytes(f)),
                    n => panic!("KeyId field {n}"),
                }
            }
            enc(&m)
        }
        "SyncdIndex" => {
            let mut m = wa::SyncdIndex::default();
            for f in fields {
                match f.num {
                    1 => m.blob = Some(as_bytes(f)),
                    n => panic!("SyncdIndex field {n}"),
                }
            }
            enc(&m)
        }
        "SyncdValue" => {
            let mut m = wa::SyncdValue::default();
            for f in fields {
                match f.num {
                    1 => m.blob = Some(as_bytes(f)),
                    n => panic!("SyncdValue field {n}"),
                }
            }
            enc(&m)
        }
        "SyncdRecord" => {
            let mut m = wa::SyncdRecord::default();
            for f in fields {
                match f.num {
                    1 => m.index = MessageField::some(mf::<wa::SyncdIndex>("SyncdIndex", f)),
                    2 => m.value = MessageField::some(mf::<wa::SyncdValue>("SyncdValue", f)),
                    3 => m.key_id = MessageField::some(mf::<wa::KeyId>("KeyId", f)),
                    n => panic!("SyncdRecord field {n}"),
                }
            }
            enc(&m)
        }
        "SyncdMutation" => {
            let mut m = wa::SyncdMutation::default();
            for f in fields {
                match f.num {
                    1 => {
                        m.operation = Some(waproto::protobuf::EnumValue::from(as_enum(f)))
                    }
                    2 => m.record = MessageField::some(mf::<wa::SyncdRecord>("SyncdRecord", f)),
                    n => panic!("SyncdMutation field {n}"),
                }
            }
            enc(&m)
        }
        "SyncdMutations" => {
            let mut m = wa::SyncdMutations::default();
            for f in fields {
                match f.num {
                    1 => m.mutations.push(mf::<wa::SyncdMutation>("SyncdMutation", f)),
                    n => panic!("SyncdMutations field {n}"),
                }
            }
            enc(&m)
        }
        "ExternalBlobReference" => {
            let mut m = wa::ExternalBlobReference::default();
            for f in fields {
                match f.num {
                    1 => m.media_key = Some(as_bytes(f)),
                    2 => m.direct_path = Some(as_str(f)),
                    3 => m.handle = Some(as_str(f)),
                    4 => m.file_size_bytes = Some(as_uint(f)),
                    5 => m.file_sha256 = Some(as_bytes(f)),
                    6 => m.file_enc_sha256 = Some(as_bytes(f)),
                    n => panic!("ExternalBlobReference field {n}"),
                }
            }
            enc(&m)
        }
        "ExitCode" => {
            let mut m = wa::ExitCode::default();
            for f in fields {
                match f.num {
                    1 => m.code = Some(as_uint(f)),
                    2 => m.text = Some(as_str(f)),
                    n => panic!("ExitCode field {n}"),
                }
            }
            enc(&m)
        }
        "SyncdPatch" => {
            let mut m = wa::SyncdPatch::default();
            for f in fields {
                match f.num {
                    1 => m.version = MessageField::some(mf::<wa::SyncdVersion>("SyncdVersion", f)),
                    2 => m.mutations.push(mf::<wa::SyncdMutation>("SyncdMutation", f)),
                    3 => {
                        m.external_mutations = MessageField::some(mf::<
                            wa::ExternalBlobReference,
                        >("ExternalBlobReference", f))
                    }
                    4 => m.snapshot_mac = Some(as_bytes(f)),
                    5 => m.patch_mac = Some(as_bytes(f)),
                    6 => m.key_id = MessageField::some(mf::<wa::KeyId>("KeyId", f)),
                    7 => m.exit_code = MessageField::some(mf::<wa::ExitCode>("ExitCode", f)),
                    8 => m.device_index = Some(as_uint(f) as u32),
                    9 => m.client_debug_data = Some(as_bytes(f)),
                    n => panic!("SyncdPatch field {n}"),
                }
            }
            enc(&m)
        }
        "SyncdSnapshot" => {
            let mut m = wa::SyncdSnapshot::default();
            for f in fields {
                match f.num {
                    1 => m.version = MessageField::some(mf::<wa::SyncdVersion>("SyncdVersion", f)),
                    2 => m.records.push(mf::<wa::SyncdRecord>("SyncdRecord", f)),
                    3 => m.mac = Some(as_bytes(f)),
                    4 => m.key_id = MessageField::some(mf::<wa::KeyId>("KeyId", f)),
                    n => panic!("SyncdSnapshot field {n}"),
                }
            }
            enc(&m)
        }
        "SyncActionData" => {
            let mut m = wa::SyncActionData::default();
            for f in fields {
                match f.num {
                    1 => m.index = Some(as_bytes(f)),
                    2 => {
                        m.value = MessageField::some(mf::<wa::SyncActionValue>(
                            "SyncActionValue",
                            f,
                        ))
                    }
                    3 => m.padding = Some(as_bytes(f)),
                    4 => m.version = Some(as_int(f) as i32),
                    n => panic!("SyncActionData field {n}"),
                }
            }
            enc(&m)
        }
        "SyncActionValue" => {
            let mut m = wa::SyncActionValue::default();
            for f in fields {
                match f.num {
                    1 => m.timestamp = Some(as_int(f)),
                    2 => {
                        m.star_action =
                            MessageField::some(mf::<wa::sync_action_value::StarAction>(
                                "SyncActionValue.StarAction",
                                f,
                            ))
                    }
                    3 => {
                        m.contact_action =
                            MessageField::some(mf::<wa::sync_action_value::ContactAction>(
                                "SyncActionValue.ContactAction",
                                f,
                            ))
                    }
                    4 => {
                        m.mute_action =
                            MessageField::some(mf::<wa::sync_action_value::MuteAction>(
                                "SyncActionValue.MuteAction",
                                f,
                            ))
                    }
                    5 => {
                        m.pin_action =
                            MessageField::some(mf::<wa::sync_action_value::PinAction>(
                                "SyncActionValue.PinAction",
                                f,
                            ))
                    }
                    7 => {
                        m.push_name_setting = MessageField::some(mf::<
                            wa::sync_action_value::PushNameSetting,
                        >(
                            "SyncActionValue.PushNameSetting",
                            f,
                        ))
                    }
                    70 => {
                        m.music_user_id_action = MessageField::some(mf::<
                            wa::sync_action_value::MusicUserIdAction,
                        >(
                            "SyncActionValue.MusicUserIdAction",
                            f,
                        ))
                    }
                    n => panic!("SyncActionValue field {n}"),
                }
            }
            enc(&m)
        }
        "SyncActionValue.StarAction" => {
            let mut m = wa::sync_action_value::StarAction::default();
            for f in fields {
                match f.num {
                    1 => m.starred = Some(as_bool(f)),
                    n => panic!("StarAction field {n}"),
                }
            }
            enc(&m)
        }
        "SyncActionValue.ContactAction" => {
            let mut m = wa::sync_action_value::ContactAction::default();
            for f in fields {
                match f.num {
                    1 => m.full_name = Some(as_str(f)),
                    2 => m.first_name = Some(as_str(f)),
                    3 => m.lid_jid = Some(as_str(f)),
                    4 => m.save_on_primary_addressbook = Some(as_bool(f)),
                    5 => m.pn_jid = Some(as_str(f)),
                    6 => m.username = Some(as_str(f)),
                    7 => m.birthday = Some(as_str(f)),
                    n => panic!("ContactAction field {n}"),
                }
            }
            enc(&m)
        }
        "SyncActionValue.MuteAction" => {
            let mut m = wa::sync_action_value::MuteAction::default();
            for f in fields {
                match f.num {
                    1 => m.muted = Some(as_bool(f)),
                    2 => m.mute_end_timestamp = Some(as_int(f)),
                    3 => m.auto_muted = Some(as_bool(f)),
                    4 => m.mute_everyone_mention_end_timestamp = Some(as_int(f)),
                    n => panic!("MuteAction field {n}"),
                }
            }
            enc(&m)
        }
        "SyncActionValue.MusicUserIdAction" => {
            let mut m = wa::sync_action_value::MusicUserIdAction::default();
            for f in fields {
                match f.num {
                    1 => m.music_user_id = Some(as_str(f)),
                    2 => {
                        let entry = subfields(f);
                        let k = entry.iter().find(|x| x.num == 1).unwrap();
                        let v = entry.iter().find(|x| x.num == 2).unwrap();
                        m.music_user_id_map.insert(as_str(k), as_str(v));
                    }
                    n => panic!("MusicUserIdAction field {n}"),
                }
            }
            enc(&m)
        }
        "SyncActionValue.PinAction" => {
            let mut m = wa::sync_action_value::PinAction::default();
            for f in fields {
                match f.num {
                    1 => m.pinned = Some(as_bool(f)),
                    n => panic!("PinAction field {n}"),
                }
            }
            enc(&m)
        }
        "SyncActionValue.PushNameSetting" => {
            let mut m = wa::sync_action_value::PushNameSetting::default();
            for f in fields {
                match f.num {
                    1 => m.name = Some(as_str(f)),
                    n => panic!("PushNameSetting field {n}"),
                }
            }
            enc(&m)
        }
        "ADVKeyIndexList" => {
            let mut m = wa::ADVKeyIndexList::default();
            for f in fields {
                match f.num {
                    1 => m.raw_id = Some(as_uint(f) as u32),
                    2 => m.timestamp = Some(as_uint(f)),
                    3 => m.current_index = Some(as_uint(f) as u32),
                    4 => m.valid_indexes.push(as_uint(f) as u32),
                    5 => m.account_type = Some(closed::<wa::ADVEncryptionType>(as_enum(f))),
                    n => panic!("ADVKeyIndexList field {n}"),
                }
            }
            enc(&m)
        }
        "Point" => {
            let mut m = wa::Point::default();
            for f in fields {
                match f.num {
                    1 => m.x_deprecated = Some(as_int(f) as i32),
                    2 => m.y_deprecated = Some(as_int(f) as i32),
                    3 => m.x = Some(f64::from_bits(match f.val { Tv::DoubleBits(b) => b, _ => panic!("x not double bits") })),
                    4 => m.y = Some(f64::from_bits(match f.val { Tv::DoubleBits(b) => b, _ => panic!("y not double bits") })),
                    n => panic!("Point field {n}"),
                }
            }
            enc(&m)
        }
        "EphemeralSetting" => {
            let mut m = wa::EphemeralSetting::default();
            for f in fields {
                match f.num {
                    1 => m.duration = Some(as_int(f) as i32),
                    2 => m.timestamp = Some(as_int(f)),
                    n => panic!("EphemeralSetting field {n}"),
                }
            }
            enc(&m)
        }
        "SignedPreKeyRecordStructure" => {
            let mut m = wa::SignedPreKeyRecordStructure::default();
            for f in fields {
                match f.num {
                    1 => m.id = Some(as_uint(f) as u32),
                    2 => m.public_key = Some(as_bytes(f)),
                    3 => m.private_key = Some(as_bytes(f)),
                    4 => m.signature = Some(as_bytes(f)),
                    5 => m.timestamp = Some(match f.val { Tv::Fixed64(v) => v, _ => panic!("timestamp not fixed64") }),
                    n => panic!("SignedPreKeyRecordStructure field {n}"),
                }
            }
            enc(&m)
        }
        "RecentEmojiWeight" => {
            let mut m = wa::RecentEmojiWeight::default();
            for f in fields {
                match f.num {
                    1 => m.emoji = Some(as_str(f)),
                    2 => {
                        m.weight = Some(match f.val {
                            Tv::FloatBits(b) => f32::from_bits(b),
                            ref other => panic!("weight not float bits: {other:?}"),
                        })
                    }
                    n => panic!("RecentEmojiWeight field {n}"),
                }
            }
            enc(&m)
        }
        "PaymentBackground" => {
            let mut m = wa::PaymentBackground::default();
            for f in fields {
                match f.num {
                    1 => m.id = Some(as_str(f)),
                    2 => m.file_length = Some(as_uint(f)),
                    3 => m.width = Some(as_uint(f) as u32),
                    4 => m.height = Some(as_uint(f) as u32),
                    5 => m.mimetype = Some(as_str(f)),
                    6 => m.placeholder_argb = Some(match f.val {
                        Tv::Fixed32(v) => v,
                        ref other => panic!("placeholderArgb not fixed32: {other:?}"),
                    }),
                    7 => m.text_argb = Some(match f.val {
                        Tv::Fixed32(v) => v,
                        ref other => panic!("textArgb not fixed32: {other:?}"),
                    }),
                    8 => m.subtext_argb = Some(match f.val {
                        Tv::Fixed32(v) => v,
                        ref other => panic!("subtextArgb not fixed32: {other:?}"),
                    }),
                    9 => {
                        m.media_data = MessageField::some(mf::<
                            wa::payment_background::MediaData,
                        >(
                            "PaymentBackground.MediaData", f
                        ))
                    }
                    10 => m.r#type = Some(closed::<wa::payment_background::Type>(as_enum(f))),
                    n => panic!("PaymentBackground field {n}"),
                }
            }
            enc(&m)
        }
        "PaymentBackground.MediaData" => {
            let mut m = wa::payment_background::MediaData::default();
            for f in fields {
                match f.num {
                    1 => m.media_key = Some(as_bytes(f)),
                    2 => m.media_key_timestamp = Some(as_int(f)),
                    3 => m.file_sha256 = Some(as_bytes(f)),
                    4 => m.file_enc_sha256 = Some(as_bytes(f)),
                    5 => m.direct_path = Some(as_str(f)),
                    n => panic!("MediaData field {n}"),
                }
            }
            enc(&m)
        }
        "Citation" => {
            let mut m = wa::Citation::default();
            for f in fields {
                match f.num {
                    1 => m.title = as_str(f),
                    2 => m.subtitle = as_str(f),
                    3 => m.cms_id = as_str(f),
                    4 => m.image_url = as_str(f),
                    n => panic!("Citation field {n}"),
                }
            }
            enc(&m)
        }
        "QP.FilterClause" => {
            let mut m = wa::qp::FilterClause::default();
            for f in fields {
                match f.num {
                    1 => m.clause_type = closed::<wa::qp::ClauseType>(as_enum(f)),
                    2 => m.clauses.push(mf::<wa::qp::FilterClause>("QP.FilterClause", f)),
                    3 => m.filters.push(mf::<wa::qp::Filter>("QP.Filter", f)),
                    n => panic!("FilterClause field {n}"),
                }
            }
            enc(&m)
        }
        "QP.Filter" => {
            let mut m = wa::qp::Filter::default();
            for f in fields {
                match f.num {
                    1 => m.filter_name = as_str(f),
                    2 => m.parameters.push(mf::<wa::qp::FilterParameters>("QP.FilterParameters", f)),
                    3 => m.filter_result = Some(closed::<wa::qp::FilterResult>(as_enum(f))),
                    4 => {
                        m.client_not_supported_config =
                            closed::<wa::qp::FilterClientNotSupportedConfig>(as_enum(f))
                    }
                    n => panic!("Filter field {n}"),
                }
            }
            enc(&m)
        }
        "QP.FilterParameters" => {
            let mut m = wa::qp::FilterParameters::default();
            for f in fields {
                match f.num {
                    1 => m.key = Some(as_str(f)),
                    2 => m.value = Some(as_str(f)),
                    n => panic!("FilterParameters field {n}"),
                }
            }
            enc(&m)
        }
        "ClientPayload.UserAgent.AppVersion" => {
            let mut m = wa::client_payload::user_agent::AppVersion::default();
            for f in fields {
                match f.num {
                    1 => m.primary = Some(as_uint(f) as u32),
                    2 => m.secondary = Some(as_uint(f) as u32),
                    3 => m.tertiary = Some(as_uint(f) as u32),
                    4 => m.quaternary = Some(as_uint(f) as u32),
                    5 => m.quinary = Some(as_uint(f) as u32),
                    n => panic!("AppVersion field {n}"),
                }
            }
            enc(&m)
        }
        "ClientPayload.UserAgent" => {
            let mut m = wa::client_payload::UserAgent::default();
            for f in fields {
                match f.num {
                    1 => m.platform = Some(closed::<wa::client_payload::user_agent::Platform>(as_enum(f))),
                    2 => {
                        m.app_version = MessageField::some(mf::<
                            wa::client_payload::user_agent::AppVersion,
                        >(
                            "ClientPayload.UserAgent.AppVersion", f
                        ))
                    }
                    3 => m.mcc = Some(as_str(f)),
                    4 => m.mnc = Some(as_str(f)),
                    5 => m.os_version = Some(as_str(f)),
                    6 => m.manufacturer = Some(as_str(f)),
                    7 => m.device = Some(as_str(f)),
                    8 => m.os_build_number = Some(as_str(f)),
                    9 => m.phone_id = Some(as_str(f)),
                    10 => m.release_channel = Some(closed::<wa::client_payload::user_agent::ReleaseChannel>(as_enum(f))),
                    11 => m.locale_language_iso6391 = Some(as_str(f)),
                    12 => m.locale_country_iso31661_alpha2 = Some(as_str(f)),
                    13 => m.device_board = Some(as_str(f)),
                    14 => m.device_exp_id = Some(as_str(f)),
                    15 => m.device_type = Some(closed::<wa::client_payload::user_agent::DeviceType>(as_enum(f))),
                    16 => m.device_model_type = Some(as_str(f)),
                    17 => m.distribution_channel = Some(closed::<wa::client_payload::user_agent::DistributionChannel>(as_enum(f))),
                    n => panic!("UserAgent field {n}"),
                }
            }
            enc(&m)
        }
        "ClientPayload.WebInfo.WebdPayload" => {
            let mut m = wa::client_payload::web_info::WebdPayload::default();
            for f in fields {
                match f.num {
                    1 => m.uses_participant_in_key = Some(as_bool(f)),
                    2 => m.supports_starred_messages = Some(as_bool(f)),
                    3 => m.supports_document_messages = Some(as_bool(f)),
                    4 => m.supports_url_messages = Some(as_bool(f)),
                    5 => m.supports_media_retry = Some(as_bool(f)),
                    6 => m.supports_e2e_image = Some(as_bool(f)),
                    7 => m.supports_e2e_video = Some(as_bool(f)),
                    8 => m.supports_e2e_audio = Some(as_bool(f)),
                    9 => m.supports_e2e_document = Some(as_bool(f)),
                    10 => m.document_types = Some(as_str(f)),
                    11 => m.features = Some(as_bytes(f)),
                    n => panic!("WebdPayload field {n}"),
                }
            }
            enc(&m)
        }
        "ClientPayload.WebInfo" => {
            let mut m = wa::client_payload::WebInfo::default();
            for f in fields {
                match f.num {
                    1 => m.ref_token = Some(as_str(f)),
                    2 => m.version = Some(as_str(f)),
                    3 => {
                        m.webd_payload = MessageField::some(mf::<
                            wa::client_payload::web_info::WebdPayload,
                        >(
                            "ClientPayload.WebInfo.WebdPayload", f
                        ))
                    }
                    4 => m.web_sub_platform = Some(closed::<wa::client_payload::web_info::WebSubPlatform>(as_enum(f))),
                    5 => m.browser = Some(as_str(f)),
                    6 => m.browser_version = Some(as_str(f)),
                    n => panic!("WebInfo field {n}"),
                }
            }
            enc(&m)
        }
        "ClientPayload.DNSSource" => {
            let mut m = wa::client_payload::DNSSource::default();
            for f in fields {
                match f.num {
                    15 => m.dns_method = Some(closed::<wa::client_payload::dns_source::DNSResolutionMethod>(as_enum(f))),
                    16 => m.app_cached = Some(as_bool(f)),
                    n => panic!("DNSSource field {n}"),
                }
            }
            enc(&m)
        }
        "ClientPayload.DevicePairingRegistrationData" => {
            let mut m = wa::client_payload::DevicePairingRegistrationData::default();
            for f in fields {
                match f.num {
                    1 => m.e_regid = Some(as_bytes(f)),
                    2 => m.e_keytype = Some(as_bytes(f)),
                    3 => m.e_ident = Some(as_bytes(f)),
                    4 => m.e_skey_id = Some(as_bytes(f)),
                    5 => m.e_skey_val = Some(as_bytes(f)),
                    6 => m.e_skey_sig = Some(as_bytes(f)),
                    7 => m.build_hash = Some(as_bytes(f)),
                    8 => m.device_props = Some(as_bytes(f)),
                    n => panic!("DevicePairingRegistrationData field {n}"),
                }
            }
            enc(&m)
        }
        "ClientPayload.IntegrationAttestation" => {
            let mut m = wa::client_payload::IntegrationAttestation::default();
            for f in fields {
                match f.num {
                    1 => m.static_unbound = Some(as_str(f)),
                    3 => m.online_signed = Some(as_str(f)),
                    n => panic!("IntegrationAttestation field {n}"),
                }
            }
            enc(&m)
        }
        "ClientPayload.InteropData" => {
            let mut m = wa::client_payload::InteropData::default();
            for f in fields {
                match f.num {
                    1 => m.account_id = Some(as_uint(f)),
                    2 => m.token = Some(as_bytes(f)),
                    3 => m.enable_read_receipts = Some(as_bool(f)),
                    n => panic!("InteropData field {n}"),
                }
            }
            enc(&m)
        }
        "ClientPayload" => {
            let mut m = wa::ClientPayload::default();
            for f in fields {
                match f.num {
                    1 => m.username = Some(as_uint(f)),
                    3 => m.passive = Some(as_bool(f)),
                    5 => m.user_agent = MessageField::some(mf::<wa::client_payload::UserAgent>("ClientPayload.UserAgent", f)),
                    6 => m.web_info = MessageField::some(mf::<wa::client_payload::WebInfo>("ClientPayload.WebInfo", f)),
                    7 => m.push_name = Some(as_str(f)),
                    9 => m.session_id = Some(as_int(f) as i32),
                    10 => m.short_connect = Some(as_bool(f)),
                    12 => m.connect_type = Some(closed::<wa::client_payload::ConnectType>(as_enum(f))),
                    13 => m.connect_reason = Some(closed::<wa::client_payload::ConnectReason>(as_enum(f))),
                    14 => m.shards.push(as_int(f) as i32),
                    15 => m.dns_source = MessageField::some(mf::<wa::client_payload::DNSSource>("ClientPayload.DNSSource", f)),
                    16 => m.connect_attempt_count = Some(as_uint(f) as u32),
                    18 => m.device = Some(as_uint(f) as u32),
                    19 => m.device_pairing_data = MessageField::some(mf::<wa::client_payload::DevicePairingRegistrationData>("ClientPayload.DevicePairingRegistrationData", f)),
                    20 => m.product = Some(closed::<wa::client_payload::Product>(as_enum(f))),
                    21 => m.fb_cat = Some(as_bytes(f)),
                    22 => m.fb_user_agent = Some(as_bytes(f)),
                    23 => m.oc = Some(as_bool(f)),
                    24 => m.lc = Some(as_int(f) as i32),
                    30 => m.ios_app_extension = Some(closed::<wa::client_payload::IOSAppExtension>(as_enum(f))),
                    31 => m.fb_app_id = Some(as_uint(f)),
                    32 => m.fb_device_id = Some(as_bytes(f)),
                    33 => m.pull = Some(as_bool(f)),
                    34 => m.padding_bytes = Some(as_bytes(f)),
                    36 => m.year_class = Some(as_int(f) as i32),
                    37 => m.mem_class = Some(as_int(f) as i32),
                    38 => m.interop_data = MessageField::some(mf::<wa::client_payload::InteropData>("ClientPayload.InteropData", f)),
                    40 => m.traffic_anonymization = Some(closed::<wa::client_payload::TrafficAnonymization>(as_enum(f))),
                    41 => m.lid_db_migrated = Some(as_bool(f)),
                    42 => m.account_type = Some(closed::<wa::client_payload::AccountType>(as_enum(f))),
                    43 => m.connection_sequence_info = Some(as_int(f) as i32),
                    44 => m.paa_link = Some(as_bool(f)),
                    45 => m.preacks_count = Some(as_int(f) as i32),
                    46 => m.processing_queue_size = Some(as_int(f) as i32),
                    47 => m.paired_peripherals.push(as_str(f)),
                    48 => m.test_isolation_id = Some(as_bytes(f)),
                    49 => m.message_sts = Some(as_int(f)),
                    50 => m.integration_attestation = MessageField::some(mf::<wa::client_payload::IntegrationAttestation>("ClientPayload.IntegrationAttestation", f)),
                    n => panic!("ClientPayload field {n}"),
                }
            }
            enc(&m)
        }
        other => panic!("no builder for {other}"),
    }
}

#[derive(Clone, Copy, Default)]
pub struct Opts {
    pub max_message_size: Option<usize>,
    pub unknown_field_limit: Option<usize>,
    pub recursion_limit: Option<u32>,
}

fn opts_json(o: &Opts) -> Value {
    let mut m = serde_json::Map::new();
    if let Some(v) = o.max_message_size {
        m.insert("max_message_size".into(), json!(v));
    }
    if let Some(v) = o.unknown_field_limit {
        m.insert("unknown_field_limit".into(), json!(v));
    }
    if let Some(v) = o.recursion_limit {
        m.insert("recursion_limit".into(), json!(v));
    }
    Value::Object(m)
}

fn apply_opts(o: &Opts) -> DecodeOptions {
    let mut d = DecodeOptions::new();
    if let Some(v) = o.max_message_size {
        d = d.with_max_message_size(v);
    }
    if let Some(v) = o.unknown_field_limit {
        d = d.with_unknown_field_limit(v);
    }
    if let Some(v) = o.recursion_limit {
        d = d.with_recursion_limit(v);
    }
    d
}

fn decode_as(name: &str, input: &[u8], o: &Opts) -> Result<Vec<u8>, Value> {
    let d = apply_opts(o);
    macro_rules! go {
        ($t:ty) => {
            d.decode_from_slice::<$t>(input)
                .map(|m| m.encode_to_vec())
                .map_err(|e| err_json_decode(&e))
        };
    }
    match name {
        "SyncdVersion" => go!(wa::SyncdVersion),
        "KeyId" => go!(wa::KeyId),
        "SyncdIndex" => go!(wa::SyncdIndex),
        "SyncdValue" => go!(wa::SyncdValue),
        "SyncdRecord" => go!(wa::SyncdRecord),
        "SyncdMutation" => go!(wa::SyncdMutation),
        "SyncdMutations" => go!(wa::SyncdMutations),
        "ExternalBlobReference" => go!(wa::ExternalBlobReference),
        "ExitCode" => go!(wa::ExitCode),
        "SyncdPatch" => go!(wa::SyncdPatch),
        "SyncdSnapshot" => go!(wa::SyncdSnapshot),
        "SyncActionData" => go!(wa::SyncActionData),
        "SyncActionValue" => go!(wa::SyncActionValue),
        "SyncActionValue.MusicUserIdAction" => go!(wa::sync_action_value::MusicUserIdAction),
        "ADVKeyIndexList" => go!(wa::ADVKeyIndexList),
        "ClientPayload" => go!(wa::ClientPayload),
        "QP.FilterClause" => go!(wa::qp::FilterClause),
        "QP.Filter" => go!(wa::qp::Filter),
        "QP.FilterParameters" => go!(wa::qp::FilterParameters),
        "ClientPayload.UserAgent" => go!(wa::client_payload::UserAgent),
        "ClientPayload.WebInfo" => go!(wa::client_payload::WebInfo),
        "Citation" => go!(wa::Citation),
        "Point" => go!(wa::Point),
        "EphemeralSetting" => go!(wa::EphemeralSetting),
        "SignedPreKeyRecordStructure" => go!(wa::SignedPreKeyRecordStructure),
        "RecentEmojiWeight" => go!(wa::RecentEmojiWeight),
        "PaymentBackground" => go!(wa::PaymentBackground),
        other => panic!("no decoder for {other}"),
    }
}

fn u(num: u32, v: u64) -> TField {
    tf(num, Tv::Uint(v))
}
fn i(num: u32, v: i64) -> TField {
    tf(num, Tv::Int(v))
}
fn e(num: u32, v: i32) -> TField {
    tf(num, Tv::Enum(v))
}
fn b(num: u32, v: bool) -> TField {
    tf(num, Tv::Bool(v))
}
fn s(num: u32, v: &str) -> TField {
    tf(num, Tv::Str(v.to_string()))
}
fn by(num: u32, v: Vec<u8>) -> TField {
    tf(num, Tv::Bytes(v))
}
fn msg(num: u32, name: &str, fields: Vec<TField>) -> TField {
    tf(num, Tv::Msg(name.to_string(), fields))
}

fn varint(mut v: u64) -> Vec<u8> {
    let mut out = Vec::new();
    loop {
        let byte = (v & 0x7f) as u8;
        v >>= 7;
        if v == 0 {
            out.push(byte);
            break;
        }
        out.push(byte | 0x80);
    }
    out
}

fn tag(num: u32, wire: u8) -> Vec<u8> {
    varint(((num as u64) << 3) | u64::from(wire))
}

fn fv(num: u32, v: u64) -> Vec<u8> {
    let mut x = tag(num, 0);
    x.extend(varint(v));
    x
}

fn fl(num: u32, p: &[u8]) -> Vec<u8> {
    let mut x = tag(num, 2);
    x.extend(varint(p.len() as u64));
    x.extend_from_slice(p);
    x
}

fn cat(parts: &[Vec<u8>]) -> Vec<u8> {
    parts.iter().flatten().copied().collect()
}

fn record_fields() -> Vec<TField> {
    vec![
        msg(1, "SyncdIndex", vec![by(1, vec![0xAA; 32])]),
        msg(2, "SyncdValue", vec![by(1, pattern(80))]),
        msg(3, "KeyId", vec![by(1, b"key-1".to_vec())]),
    ]
}

fn mutation_fields() -> Vec<TField> {
    vec![e(1, 0), msg(2, "SyncdRecord", record_fields())]
}

fn qp_clause(depth: usize) -> Vec<u8> {
    // Nested FilterClause wire built inside-out.
    let mut inner: Vec<u8> = Vec::new();
    for _ in 0..depth {
        let mut level = fv(1, 1);
        if !inner.is_empty() {
            level.extend(fl(2, &inner));
        }
        inner = level;
    }
    inner
}

pub fn gen(dir: &std::path::Path, checks: &mut Checks) {
    let mut cases: Vec<Value> = Vec::new();

    macro_rules! enc_case {
        ($id:expr, $msg:expr, $fields:expr) => {{
            let wire = build($msg, &$fields);
            cases.push(json!({
                "id": $id, "message": $msg, "action": "encode",
                "fields": fields_json($msg, &$fields),
                "expect": {"ok": bytes_desc(&wire)},
            }));
            checks.reg("message.encode", "messages.json", Some($id),
                "encode_named(message, fields) with schema order matches oracle wire");
        }};
    }
    macro_rules! dec_case {
        ($id:expr, $msg:expr, $input:expr) => {
            dec_case_opts($id, $msg, $input, &Opts::default(), &mut cases, checks)
        };
    }

    enc_case!("msg.syncdversion.empty", "SyncdVersion", vec![]);
    enc_case!("msg.syncdversion.values", "SyncdVersion", vec![u(1, 0)]);
    enc_case!("msg.syncdversion.max", "SyncdVersion", vec![u(1, u64::MAX)]);
    enc_case!("msg.keyid.bytes", "KeyId", vec![by(1, vec![0, 1, 255])]);
    enc_case!("msg.keyid.empty_present", "KeyId", vec![by(1, vec![])]);
    enc_case!("msg.syncdindex.blob", "SyncdIndex", vec![by(1, repeat(7, 32))]);
    enc_case!("msg.syncdvalue.blob", "SyncdValue", vec![by(1, pattern(64))]);
    enc_case!("msg.syncdrecord.full", "SyncdRecord", record_fields());
    enc_case!("msg.syncdrecord.value_only", "SyncdRecord", vec![
        msg(2, "SyncdValue", vec![by(1, b"v".to_vec())]),
    ]);
    enc_case!("msg.syncdmutation.set_explicit_zero", "SyncdMutation", mutation_fields());
    enc_case!("msg.syncdmutation.remove", "SyncdMutation", vec![
        e(1, 1), msg(2, "SyncdRecord", record_fields()),
    ]);
    enc_case!("msg.syncdmutation.no_record", "SyncdMutation", vec![e(1, 1)]);
    enc_case!("msg.syncdmutations.two", "SyncdMutations", vec![
        msg(1, "SyncdMutation", mutation_fields()),
        msg(1, "SyncdMutation", vec![e(1, 1)]),
    ]);
    enc_case!("msg.externalblob.full", "ExternalBlobReference", vec![
        by(1, repeat(3, 32)), s(2, "dir/path"), s(3, "handle-1"),
        u(4, 123456789), by(5, repeat(4, 32)), by(6, repeat(5, 32)),
    ]);
    enc_case!("msg.exitcode.full", "ExitCode", vec![u(1, 409), s(2, "gone \u{1f600}")]);
    enc_case!("msg.syncdpatch.full", "SyncdPatch", vec![
        msg(1, "SyncdVersion", vec![u(1, 57)]),
        msg(2, "SyncdMutation", mutation_fields()),
        msg(2, "SyncdMutation", vec![e(1, 1)]),
        msg(3, "ExternalBlobReference", vec![s(3, "ext-handle")]),
        by(4, repeat(9, 32)),
        by(5, repeat(10, 32)),
        msg(6, "KeyId", vec![by(1, b"k".to_vec())]),
        msg(7, "ExitCode", vec![u(1, 0), s(2, "")]),
        u(8, 2),
        by(9, b"debug".to_vec()),
    ]);
    enc_case!("msg.syncdpatch.empty", "SyncdPatch", vec![]);
    enc_case!("msg.syncdsnapshot.two_records", "SyncdSnapshot", vec![
        msg(1, "SyncdVersion", vec![u(1, 3)]),
        msg(2, "SyncdRecord", record_fields()),
        msg(2, "SyncdRecord", vec![]),
        by(3, repeat(8, 32)),
        msg(4, "KeyId", vec![by(1, vec![])]),
    ]);
    enc_case!("msg.syncsactiondata.full", "SyncActionData", vec![
        by(1, b"[\"setting_pushName\"]".to_vec()),
        msg(2, "SyncActionValue", vec![
            i(1, 1_700_000_000),
            msg(7, "SyncActionValue.PushNameSetting", vec![s(1, "Test User")]),
        ]),
        by(3, vec![]),
        i(4, -1),
    ]);
    enc_case!("msg.syncsactiondata.empty", "SyncActionData", vec![]);
    enc_case!("msg.sav.push_name", "SyncActionValue", vec![
        i(1, 1_700_000_000),
        msg(7, "SyncActionValue.PushNameSetting", vec![s(1, "Test User")]),
    ]);
    enc_case!("msg.sav.contact", "SyncActionValue", vec![
        i(1, 42),
        msg(3, "SyncActionValue.ContactAction", vec![
            s(1, "Contact Full Name"), s(2, "Contact"), b(4, true),
        ]),
    ]);
    enc_case!("msg.sav.star_mute_pin", "SyncActionValue", vec![
        msg(2, "SyncActionValue.StarAction", vec![b(1, true)]),
        msg(4, "SyncActionValue.MuteAction", vec![b(1, true), i(2, 999), b(3, false)]),
        msg(5, "SyncActionValue.PinAction", vec![b(1, false)]),
    ]);
    enc_case!("msg.advkeyindex.packed", "ADVKeyIndexList", vec![
        u(1, 77), u(2, 1_700_000_000), u(3, 4),
        u(4, 0), u(4, 1), u(4, 127), u(4, 128), u(4, 300), u(4, u32::MAX as u64),
    ]);
    enc_case!("msg.advkeyindex.default_enum_present", "ADVKeyIndexList", vec![e(5, 0)]);
    enc_case!("msg.point.doubles", "Point", vec![
        i(1, -5), i(2, 7),
        tf(3, Tv::DoubleBits(1.5f64.to_bits())),
        tf(4, Tv::DoubleBits(f64::NEG_INFINITY.to_bits())),
    ]);
    enc_case!("msg.ephemeralsetting.sfixed", "EphemeralSetting", vec![
        i(1, -30), i(2, 1_700_000_000_000),
    ]);
    enc_case!("msg.signedprekey.fixed64", "SignedPreKeyRecordStructure", vec![
        u(1, 9), by(2, repeat(1, 32)), by(3, repeat(2, 32)), by(4, repeat(3, 64)),
        tf(5, Tv::Fixed64(0x0102030405060708)),
    ]);
    enc_case!("msg.recentemoji.float", "RecentEmojiWeight", vec![
        s(1, "\u{1f600}"), tf(2, Tv::FloatBits(0.5f32.to_bits())),
    ]);
    enc_case!("msg.recentemoji.negzero", "RecentEmojiWeight", vec![
        tf(2, Tv::FloatBits((-0.0f32).to_bits())),
    ]);
    enc_case!("msg.paymentbackground.fixed32", "PaymentBackground", vec![
        s(1, "bg"), u(2, 999), u(3, 10), u(4, 20), s(5, "image/jpeg"),
        tf(6, Tv::Fixed32(0xDEADBEEF)), tf(7, Tv::Fixed32(0)), tf(8, Tv::Fixed32(u32::MAX)),
        msg(9, "PaymentBackground.MediaData", vec![by(1, repeat(6, 32)), i(2, -1), s(5, "p")]),
        e(10, 1),
    ]);
    enc_case!("msg.citation.full", "Citation", vec![
        s(1, "t"), s(2, "sub"), s(3, "cms"), s(4, "https://example.invalid/x"),
    ]);
    enc_case!("msg.clientpayload.empty", "ClientPayload", vec![]);
    enc_case!("msg.clientpayload.scalars", "ClientPayload", vec![
        u(1, 1_234_567_890_123),
        b(3, false),
        s(7, "Push \u{1f600}"),
        i(9, -7),
        b(10, true),
        e(12, 110),
        e(13, 6),
        i(14, 1), i(14, -1), i(14, 300),
        u(16, 3),
        u(18, 2),
        e(20, 4),
        by(21, vec![]),
        by(22, b"ua".to_vec()),
        b(23, true),
        i(24, -12345),
        e(30, 2),
        u(31, 999_999),
        by(32, repeat(12, 16)),
        b(33, false),
        by(34, pattern(9)),
        i(36, 2),
        i(37, 4096),
        e(40, 1),
        b(41, true),
        e(42, 1),
        i(43, -99),
        b(44, true),
        i(45, 5),
        i(46, 6),
        s(47, "periph-a"), s(47, "periph-b"),
        by(48, b"iso".to_vec()),
        i(49, -1_700_000_000),
    ]);
    enc_case!("msg.clientpayload.nested", "ClientPayload", vec![
        msg(5, "ClientPayload.UserAgent", vec![
            e(1, 0),
            msg(2, "ClientPayload.UserAgent.AppVersion", vec![
                u(1, 2), u(2, 3000), u(3, 1), u(4, 2), u(5, 3),
            ]),
            s(3, "310"), s(4, "260"), s(5, "15"), s(6, "Acme"), s(7, "Phone"),
            s(8, "B1"), s(9, "pid"), e(10, 1), s(11, "en"), s(12, "US"),
            s(13, "board"), s(14, "exp"), e(15, 0), s(16, "model"), e(17, 1),
        ]),
        msg(6, "ClientPayload.WebInfo", vec![
            s(1, "ref"), s(2, "2.0"),
            msg(3, "ClientPayload.WebInfo.WebdPayload", vec![
                b(1, true), b(2, false), b(3, true), b(4, true), b(5, false),
                b(6, true), b(7, true), b(8, true), b(9, false),
                s(10, "image/*"), by(11, pattern(20)),
            ]),
            e(4, 0), s(5, "Browser"), s(6, "1.0"),
        ]),
        msg(15, "ClientPayload.DNSSource", vec![e(15, 3), b(16, true)]),
        msg(19, "ClientPayload.DevicePairingRegistrationData", vec![
            by(1, repeat(1, 4)), by(2, repeat(2, 4)), by(3, repeat(3, 4)),
            by(4, repeat(4, 4)), by(5, repeat(5, 4)), by(6, repeat(6, 4)),
            by(7, repeat(7, 4)), by(8, repeat(8, 4)),
        ]),
        msg(38, "ClientPayload.InteropData", vec![u(1, 42), by(2, b"tok".to_vec()), b(3, true)]),
        msg(50, "ClientPayload.IntegrationAttestation", vec![s(1, "static"), s(3, "online")]),
    ]);
    enc_case!("msg.useragent.direct", "ClientPayload.UserAgent", vec![
        e(1, 14), s(3, "001"),
    ]);
    enc_case!("msg.qpclause.nested", "QP.FilterClause", vec![
        e(1, 1),
        msg(2, "QP.FilterClause", vec![e(1, 2)]),
        msg(3, "QP.Filter", vec![
            s(1, "filter-name"),
            msg(2, "QP.FilterParameters", vec![s(1, "k"), s(2, "v")]),
            e(3, 1),
            e(4, 2),
        ]),
    ]);
    enc_case!("msg.qpclause.empty_fields", "QP.FilterClause", vec![]);
    enc_case!("msg.qpfillter.empty_fields", "QP.Filter", vec![]);

    enc_case!("msg.musicuserid.map_one_entry", "SyncActionValue.MusicUserIdAction", vec![
        s(1, "user-1"),
        msg(2, "SyncActionValue.MusicUserIdAction.music_user_id_map~entry", vec![
            s(1, "k1"), s(2, "v1"),
        ]),
    ]);
    enc_case!("msg.sav.music_user_id", "SyncActionValue", vec![
        msg(70, "SyncActionValue.MusicUserIdAction", vec![
            s(1, "user-2"),
            msg(2, "SyncActionValue.MusicUserIdAction.music_user_id_map~entry", vec![
                s(1, "only"), s(2, "one"),
            ]),
        ]),
    ]);

    // Encode budget error.
    {
        let fields = vec![msg(1, "SyncdVersion", vec![u(1, 57)])];
        let wire = build("SyncdPatch", &fields);
        let len = wire.len() as u32;
        let mut sink: Vec<u8> = Vec::new();
        let err = {
            let m = dec::<wa::SyncdPatch>(&wire);
            use waproto::protobuf::Message as _;
            m.try_encode_bounded(3, &mut sink).unwrap_err()
        };
        cases.push(json!({
            "id": "msg.syncdpatch.budget_error", "message": "SyncdPatch",
            "action": "encode", "fields": fields_json("SyncdPatch", &fields), "budget": 3,
            "expect": {"error": err_json_encode(&err)},
        }));
        assert_eq!(len, 4);
        checks.reg("message.encode_budget", "messages.json", Some("msg.syncdpatch.budget_error"),
            "encode_named with budget below encoded len fails ExceedsBudget with len/max");
    }

    // Decode cases.
    dec_case!("dec.syncdversion.noncanonical_value", "SyncdVersion", vec![0x08, 0x80, 0x00]);
    dec_case!("dec.syncdversion.noncanonical_tag", "SyncdVersion", vec![0x88, 0x00, 0x2a]);
    dec_case!("dec.syncdversion.duplicate_scalar_last", "SyncdVersion", cat(&[fv(1, 1), fv(1, 2)]));
    dec_case!("dec.syncdvalue.unknown_fields_dropped", "SyncdValue", cat(&[
        fl(1, b"blob"),
        fv(9, 5),
        fl(10, b"unknown-bytes"),
        cat(&[tag(11, 5), 42u32.to_le_bytes().to_vec()]),
        cat(&[tag(12, 3), fv(1, 7), tag(12, 4)]),
    ]));
    dec_case!("dec.syncdrecord.duplicate_message_merge_empty_second", "SyncdRecord", cat(&[
        fl(1, &build("SyncdIndex", &[by(1, b"a".to_vec())])),
        fl(1, &build("SyncdIndex", &[])),
    ]));
    dec_case!("dec.syncdrecord.duplicate_message_second_wins", "SyncdRecord", cat(&[
        fl(1, &build("SyncdIndex", &[by(1, b"a".to_vec())])),
        fl(1, &build("SyncdIndex", &[by(1, b"b".to_vec())])),
    ]));
    dec_case!("dec.exitcode.duplicate_string_last", "ExitCode", cat(&[
        fl(2, b"first"), fl(2, b"second"),
    ]));
    dec_case!("dec.exitcode.invalid_utf8", "ExitCode", fl(2, &[0xff, 0xfe]));
    dec_case!("dec.syncdversion.wire_mismatch_len", "SyncdVersion", fl(1, b"x"));
    dec_case!("dec.syncdversion.wire_mismatch_fixed32", "SyncdVersion", cat(&[
        tag(1, 5), 1u32.to_le_bytes().to_vec(),
    ]));
    dec_case!("dec.syncdversion.group_wire", "SyncdVersion", cat(&[
        tag(1, 3), fv(1, 7), tag(1, 4),
    ]));
    dec_case!("dec.clientpayload.shards_fixed32_mismatch", "ClientPayload", cat(&[
        tag(14, 5), 1u32.to_le_bytes().to_vec(),
    ]));
    dec_case!("dec.advkeyindex.packed_truncated_varint", "ADVKeyIndexList", fl(4, &[0x80]));
    dec_case!("dec.advkeyindex.fixed32_mismatch", "ADVKeyIndexList", cat(&[
        tag(4, 5), 1u32.to_le_bytes().to_vec(),
    ]));
    dec_case!("dec.syncdpatch.truncated", "SyncdPatch", {
        let mut w = build("SyncdPatch", &[msg(2, "SyncdMutation", mutation_fields())]);
        w.pop();
        w
    });
    dec_case!("dec.syncdmutation.open_unknown_op", "SyncdMutation", cat(&[fv(1, 7)]));
    dec_case!("dec.syncdmutation.open_negative_op", "SyncdMutation", cat(&[fv(1, u64::MAX)]));
    dec_case!("dec.clientpayload.closed_enum_unknown", "ClientPayload", fv(12, 999));
    dec_case!("dec.clientpayload.closed_enum_unknown_after_valid", "ClientPayload", cat(&[
        fv(12, 110), fv(12, 999),
    ]));
    dec_case!("dec.advkeyindex.unpacked_input", "ADVKeyIndexList", cat(&[
        fv(1, 5), fv(4, 1), fv(4, 300), fv(4, 2),
    ]));
    dec_case!("dec.advkeyindex.closed_unknown", "ADVKeyIndexList", fv(5, 99));
    dec_case!("dec.advkeyindex.packed_noncanonical", "ADVKeyIndexList", {
        let mut packed = Vec::new();
        packed.extend([0x81, 0x80, 0x80, 0x80, 0x00]); // non-canonical 1
        packed.extend(varint(300));
        fl(4, &packed)
    });
    dec_case!("dec.musicuserid.map_duplicate_key", "SyncActionValue.MusicUserIdAction", cat(&[
        fl(1, b"user-1"),
        fl(2, &cat(&[fl(1, b"k"), fl(2, b"first")])),
        fl(2, &cat(&[fl(1, b"k"), fl(2, b"second")])),
    ]));
    dec_case!("dec.clientpayload.shards_packed_input", "ClientPayload", {
        let mut packed = Vec::new();
        packed.extend(varint(1));
        packed.extend(varint(u64::MAX - 1)); // -2 as int32 varint is 10 bytes; use explicit below
        let mut b = fl(14, &packed[..1]);
        b.extend(fl(14, &varint(300)));
        b
    });
    dec_case!("dec.qpclause.missing_required_empty", "QP.FilterClause", vec![]);
    dec_case!("dec.qpfilter.missing_required", "QP.Filter", fl(2, &build("QP.FilterParameters", &[s(1, "k")])));
    dec_case!("dec.citation.missing_required", "Citation", fl(1, b"only-title"));
    for depth in [98usize, 99, 100, 101, 102, 103] {
        dec_case!(&format!("dec.qpclause.depth_{depth}"), "QP.FilterClause", qp_clause(depth));
    }
    dec_case!("dec.syncdvalue.stray_endgroup", "SyncdValue", vec![0x0c]);
    dec_case!("dec.syncdvalue.unknown_group", "SyncdValue", cat(&[
        tag(2, 3), fv(1, 7), tag(2, 4),
    ]));
    dec_case_opts("dec.syncdversion.unknown_limit0", "SyncdVersion", fv(9, 5),
        &Opts { unknown_field_limit: Some(0), ..Default::default() }, &mut cases, checks);
    dec_case_opts("dec.syncdversion.unknown_limit1_ok", "SyncdVersion", fv(9, 5),
        &Opts { unknown_field_limit: Some(1), ..Default::default() }, &mut cases, checks);
    dec_case_opts("dec.syncdversion.unknown_limit1_two", "SyncdVersion", cat(&[fv(9, 5), fv(10, 6)]),
        &Opts { unknown_field_limit: Some(1), ..Default::default() }, &mut cases, checks);
    dec_case_opts("dec.syncdpatch.too_large_option", "SyncdPatch",
        build("SyncdPatch", &[msg(1, "SyncdVersion", vec![u(1, 57)])]),
        &Opts { max_message_size: Some(4), ..Default::default() }, &mut cases, checks);
    dec_case_opts("dec.qpclause.recursion_option", "QP.FilterClause", qp_clause(6),
        &Opts { recursion_limit: Some(3), ..Default::default() }, &mut cases, checks);
    dec_case!("dec.syncdrecord.valid_recode", "SyncdRecord", build("SyncdRecord", &record_fields()));
    dec_case!("dec.clientpayload.valid_recode", "ClientPayload", build("ClientPayload", &[
        u(1, 42), e(12, 110), i(14, -1),
    ]));

    checks.reg("invariant.wire_random_never_trap", "wire.json", None,
        "random and mutated wire bytes fed to decode_fields and decode_named never trap; any successful decode re-encodes and decodes to identical bytes");
    checks.reg("invariant.message_recode_fixedpoint", "messages.json", None,
        "for generated core messages, decode(encode(fields)) re-encodes to encode(fields), and decode of every fixture wire is a fixed point under decode-encode");

    let doc = json!({"oracle": oracle_info(), "cases": cases});
    std::fs::write(
        dir.join("messages.json"),
        serde_json::to_string_pretty(&doc).unwrap() + "\n",
    )
    .unwrap();
}

fn dec_case_opts(
    id: &str,
    msg: &str,
    input: Vec<u8>,
    opts: &Opts,
    cases: &mut Vec<Value>,
    checks: &mut Checks,
) {
    let expect = match decode_as(msg, &input, opts) {
        Ok(recode) => json!({"ok": {"recode": bytes_desc(&recode)}}),
        Err(e) => json!({"error": e}),
    };
    cases.push(json!({
        "id": id, "message": msg, "action": "decode",
        "input": bytes_desc(&input),
        "options": opts_json(opts),
        "expect": expect,
    }));
    checks.reg("message.decode", "messages.json", Some(id),
        "decode_named(message, input, options) matches oracle recode or typed error");
}
