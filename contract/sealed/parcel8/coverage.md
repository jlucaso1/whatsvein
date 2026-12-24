# Coverage parcel 8 vs Rust tests

Oracle is `oxidezap/whatsapp-rust` at `162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`.
Counts below come from counting lines and `#[test]` attributes in the pinned tree under `wacore/src/iq` and `wacore/src/stanza`. The full surface is 102675 lines in 66 files with 711 `#[test]` attributes. Generated files account for most of the lines.

Status C means the behavior is pinned by a fixture or invariant in this parcel. P means the core behavior is pinned and a named part is declared out. F means declared out for this parcel. This file lists every oracle file so the remaining slices stay explicit.

## Sealed checks

2785 checks in `checks.json`. 2781 come from fixtures. 4 are runner invariants. Slice 1 to 3 checks are unchanged. Slice 4a adds 263 group checks. Slice 4b adds 324 group notification checks as P8-521 to P8-844. Slice 5a adds 88 device notification checks as P8-845 to P8-932. Slice 5b adds 82 business notification checks as P8-933 to P8-1014. Slice 6 adds 217 privacy, blocklist and contacts checks as P8-1015 to P8-1231. Slice 7a adds 151 prekeys checks as P8-1232 to P8-1382. Slice 7b adds 206 usync checks as P8-1383 to P8-1588. Slice 8a adds 124 AB props checks as P8-1589 to P8-1712. Slice 8b adds 122 MEX response parse checks as P8-1713 to P8-1834. Slice 9a adds 284 bot list and business profile checks as P8-1835 to P8-2118. Slice 9b adds 271 contextual checks as P8-2119 to P8-2389. Slice 10a adds 121 call builder checks as P8-2390 to P8-2510. Slice 10b adds 107 call parse checks as P8-2511 to P8-2617. Slice 10c adds 70 group call builder checks as P8-2618 to P8-2687. Slice 10d adds 98 group call parse checks as P8-2688 to P8-2785. The first 1834 checks keep their ids and assertions, invariants included at P8-517 to P8-520. The extractor ran twice for slice 9a and wrote identical bot and business fixtures and checks both times. The extractor ran twice for slice 9b and wrote identical contextual fixtures both times. The extractor ran twice for slice 10a and wrote identical callbuild fixtures and checks both times. The extractor ran twice for slices 10b to 10d and wrote identical callparse, groupbuild and groupparse fixtures and checks both times; the first 2510 checks keep their ids and assertions. The first 1834 checks in `checks.json` are deep equal to the slice 8b seal. The pre-existing fixture files keep their sealed bytes. A fresh notification timestamp reading in `fixtures/stanza_helpers.json` was not resealed, because the runner asserts only the candidate option for those cases.

| Kind | Count |
|---|---:|
| biz.catalog_nonce_build | 1 |
| biz.catalog_nonce_parse | 8 |
| biz.catalog_token_build | 3 |
| biz.catalog_token_parse | 10 |
| biz.constants | 1 |
| biz.cover_build | 5 |
| biz.cover_parse | 2 |
| biz.hours_config | 2 |
| biz.nonce_notification | 6 |
| biz.profile_build | 3 |
| biz.profile_parse | 22 |
| biz.update_build | 20 |
| biz.update_error | 28 |
| blocklist.action_wire | 1 |
| blocklist.conditional_build | 4 |
| blocklist.conditional_parse | 33 |
| blocklist.entry_build | 4 |
| blocklist.entry_parse | 14 |
| blocklist.get_build | 1 |
| blocklist.get_parse | 5 |
| blocklist.item_build | 4 |
| blocklist.item_parse | 14 |
| blocklist.response_build | 1 |
| blocklist.response_parse | 10 |
| blocklist.update_build | 4 |
| bot.constants | 1 |
| bot.default_build | 3 |
| bot.default_parse | 8 |
| bot.entry_build | 7 |
| bot.entry_parse | 14 |
| bot.enum_wire | 8 |
| bot.flatten | 6 |
| bot.list_build | 6 |
| bot.list_parse | 18 |
| bot.muse_jid | 6 |
| bot.section_build | 5 |
| bot.section_parse | 8 |
| bot.spec_build | 1 |
| bot.spec_parse | 6 |
| bot.theme_build | 5 |
| bot.theme_parse | 10 |
| businessnotif.notification_parse | 53 |
| businessnotif.type_wire | 1 |
| businessnotif.verified_level | 1 |
| businessnotif.verified_name_parse | 27 |
| call.accept_build | 6 |
| call.capability_bit | 25 |
| call.constants | 1 |
| call.elsewhere | 8 |
| call.encode_latency | 7 |
| call.heartbeat_build | 2 |
| call.mlow | 6 |
| call.mute_build | 2 |
| call.offer_build | 8 |
| call.opus_settings | 2 |
| call.preaccept_build | 4 |
| call.reject_build | 1 |
| call.relay_latency_build | 3 |
| call.relay_report_build | 12 |
| call.terminate_build | 4 |
| call.transport_build | 6 |
| call.video_state | 19 |
| call.video_state_build | 5 |
| callparse.offer_receipt | 4 |
| callparse.parse | 95 |
| callparse.video_ack | 8 |
| chatstate.child_build | 3 |
| chatstate.from_child | 5 |
| chatstate.parse | 15 |
| constants.table | 1 |
| contacts.get_build | 15 |
| contacts.get_parse | 41 |
| contacts.picture_type_wire | 1 |
| contacts.set_build | 9 |
| contacts.set_parse | 7 |
| contextual.accept_parse | 37 |
| contextual.active_parse | 14 |
| contextual.adapter_accept | 11 |
| contextual.adapter_join | 8 |
| contextual.adapter_passive_active | 4 |
| contextual.adapter_passive_passive | 4 |
| contextual.adapter_subject | 7 |
| contextual.build | 12 |
| contextual.constants | 1 |
| contextual.country_parse | 32 |
| contextual.delete_parse | 24 |
| contextual.error_taxonomy | 24 |
| contextual.flags | 1 |
| contextual.join_parse | 36 |
| contextual.passive_parse | 14 |
| contextual.plain_parse | 7 |
| contextual.rejection | 7 |
| contextual.subject_parse | 28 |
| device.build | 1 |
| devicenotif.device_build | 4 |
| devicenotif.device_parse | 17 |
| devicenotif.key_index_build | 6 |
| devicenotif.key_index_parse | 15 |
| devicenotif.notification_parse | 28 |
| devicenotif.operation_parse | 17 |
| devicenotif.type_wire | 1 |
| dirty.build | 5 |
| dirty.from_raw | 8 |
| dirty.type_wire | 1 |
| envelope.build | 5 |
| envelope.parse | 13 |
| errors.taxonomy | 22 |
| groupbuild.active_accept | 2 |
| groupbuild.active_preaccept | 5 |
| groupbuild.enc_rekey | 12 |
| groupbuild.initial_offer | 14 |
| groupbuild.invite_offer | 7 |
| groupbuild.link_create | 3 |
| groupbuild.link_join | 2 |
| groupbuild.link_join_cap | 3 |
| groupbuild.link_query | 5 |
| groupbuild.raise_hand | 3 |
| groupbuild.rekey_receipt | 1 |
| groupbuild.rekey_retry_receipt | 2 |
| groupbuild.screen_share | 4 |
| groupbuild.types | 1 |
| groupbuild.wr_admit | 2 |
| groupbuild.wr_deny | 1 |
| groupbuild.wr_heartbeat | 1 |
| groupbuild.wr_toggle | 2 |
| groupnotif.action_parse | 81 |
| groupnotif.create_parse | 28 |
| groupnotif.envelope_parse | 38 |
| groupnotif.groups_dirty | 6 |
| groupnotif.identity_group | 8 |
| groupnotif.identity_lid | 6 |
| groupnotif.identity_phone | 8 |
| groupnotif.identity_user | 26 |
| groupnotif.js_integer | 19 |
| groupnotif.js_time | 10 |
| groupnotif.legacy_parse | 27 |
| groupnotif.link_parse | 13 |
| groupnotif.suggestion_change | 6 |
| groupnotif.suggestion_created | 13 |
| groupnotif.suggestion_revoked | 6 |
| groupnotif.unlink_parse | 15 |
| groupnotif.with_context_parse | 14 |
| groupparse.control_ack | 2 |
| groupparse.enc_rekey | 12 |
| groupparse.group_update | 14 |
| groupparse.initial_ack | 8 |
| groupparse.integration | 9 |
| groupparse.invite_snapshot | 8 |
| groupparse.link_create_ack | 5 |
| groupparse.link_join_ack | 11 |
| groupparse.link_join_call_id | 5 |
| groupparse.link_query_ack | 2 |
| groupparse.raise_hand | 5 |
| groupparse.screen_share | 5 |
| groupparse.waiting_room_update | 6 |
| groupparse.wr_admit_ack | 2 |
| groupparse.wr_deny_ack | 2 |
| groupparse.wr_toggle_ack | 2 |
| groups.action_build | 10 |
| groups.action_parse | 8 |
| groups.batch_build | 4 |
| groups.batch_overview_parse | 9 |
| groups.batch_parse | 9 |
| groups.community_create_build | 2 |
| groups.community_create_parse | 2 |
| groups.constants | 1 |
| groups.create_build | 1 |
| groups.create_node | 4 |
| groups.create_parse | 3 |
| groups.description_build | 4 |
| groups.enum_wire | 1 |
| groups.ephemeral_parse | 7 |
| groups.invite_info | 3 |
| groups.invite_link | 5 |
| groups.join_build | 3 |
| groups.join_parse | 15 |
| groups.leave_build | 1 |
| groups.link_build | 4 |
| groups.link_parse | 5 |
| groups.linked_participants | 4 |
| groups.linked_query | 3 |
| groups.membership_requests | 5 |
| groups.metadata_parse | 22 |
| groups.metadata_roundtrip | 2 |
| groups.normalize | 4 |
| groups.overview_parse | 6 |
| groups.overview_roundtrip | 1 |
| groups.participant_parse | 10 |
| groups.participant_roundtrip | 2 |
| groups.participating_build | 5 |
| groups.participating_overview_parse | 16 |
| groups.participating_parse | 16 |
| groups.participating_refresh_parse | 13 |
| groups.participating_request | 3 |
| groups.pictures_build | 3 |
| groups.pictures_outcome | 1 |
| groups.pictures_parse | 3 |
| groups.query_build | 2 |
| groups.query_parse | 4 |
| groups.reports | 8 |
| groups.subject_build | 1 |
| groups.subject_parse | 1 |
| groups.toggle_build | 21 |
| groups.validated | 6 |
| hatch.identity | 45 |
| hatch.profile | 16 |
| invariant.envelope_get_unexpected | 1 |
| invariant.mediaconn_sort_stable | 1 |
| invariant.message_stanza_roundtrip | 1 |
| invariant.parse_never_traps | 1 |
| jid.empty | 1 |
| jid.parse | 10 |
| jid.parse_error | 4 |
| keepalive.build | 3 |
| mediaconn.build | 1 |
| mediaconn.debug_redaction | 1 |
| mediaconn.ext_parse | 4 |
| mediaconn.ext_response_build | 1 |
| mediaconn.host_build | 2 |
| mediaconn.host_parse | 5 |
| mediaconn.host_type | 1 |
| mediaconn.parse | 6 |
| message_stanza.build | 1 |
| message_stanza.parse | 9 |
| mex.build | 6 |
| mex.constants | 1 |
| mex.detailed_parse | 32 |
| mex.direct_parse | 12 |
| mex.error_methods | 6 |
| mex.fatal_display | 2 |
| mex.response_parse | 54 |
| mex.stale_heuristic | 9 |
| newsletter.build | 1 |
| newsletter.parse | 14 |
| passive.build | 4 |
| passive.parse | 6 |
| prekeys.bundle_build | 3 |
| prekeys.bundle_parse | 15 |
| prekeys.count_build | 1 |
| prekeys.count_parse | 10 |
| prekeys.digest_build | 1 |
| prekeys.digest_parse | 19 |
| prekeys.fetch_build | 7 |
| prekeys.fetch_parse | 37 |
| prekeys.identity_build | 2 |
| prekeys.identity_parse | 11 |
| prekeys.kyber_build | 2 |
| prekeys.kyber_bundle | 5 |
| prekeys.kyber_parse | 9 |
| prekeys.onetime_build | 1 |
| prekeys.onetime_parse | 6 |
| prekeys.pq_add_build | 2 |
| prekeys.pq_set_build | 2 |
| prekeys.reason_wire | 1 |
| prekeys.rotate_build | 2 |
| prekeys.signed_build | 2 |
| prekeys.signed_parse | 10 |
| prekeys.upload_build | 3 |
| privacy.category_valid | 1 |
| privacy.category_wire | 1 |
| privacy.disallowed_action_wire | 1 |
| privacy.disappearing_build | 3 |
| privacy.set_build | 8 |
| privacy.set_parse | 8 |
| privacy.settings_build | 1 |
| privacy.settings_get | 8 |
| privacy.settings_parse | 16 |
| privacy.supports_disallowed | 1 |
| privacy.value_wire | 1 |
| props.catalog | 10 |
| props.catalog_lookup | 24 |
| props.config_build | 2 |
| props.config_parse | 8 |
| props.constants | 1 |
| props.experiment_build | 4 |
| props.experiment_parse | 14 |
| props.group_build | 2 |
| props.group_parse | 12 |
| props.response_build | 3 |
| props.response_parse | 10 |
| props.sampling_build | 2 |
| props.sampling_parse | 14 |
| props.spec_build | 5 |
| props.spec_parse | 6 |
| props.stream_consume | 6 |
| props.type_debug | 1 |
| receipt.downgrade | 1 |
| receipt.participants | 5 |
| receipt.should_send | 11 |
| receipt.simple_ids | 4 |
| receipt.type_wire | 1 |
| spam.build | 2 |
| spam.flow_wire | 1 |
| spam.list_build | 4 |
| spam.parse | 3 |
| spam.tctoken_node | 1 |
| stanza.connect_failure | 9 |
| stanza.disappearing | 8 |
| stanza.notification_ts | 11 |
| stanza.packed_latency | 1 |
| stanza.relay_entries | 5 |
| status_text.build | 2 |
| targets.table | 1 |
| tc_token.bucket | 1 |
| tc_token.build | 3 |
| tc_token.choice | 1 |
| tc_token.config | 1 |
| tc_token.cs_node | 1 |
| tc_token.cs_token | 3 |
| tc_token.cutoff | 1 |
| tc_token.expired | 1 |
| tc_token.notification | 5 |
| tc_token.parse | 8 |
| tc_token.should_send | 1 |
| usync.addressing_wire | 1 |
| usync.bot_type_wire | 1 |
| usync.context_wire | 1 |
| usync.devicelist_build | 5 |
| usync.devicelist_complete | 7 |
| usync.devicelist_parse | 14 |
| usync.feature_wire | 1 |
| usync.flat_devices | 3 |
| usync.ison_build | 5 |
| usync.ison_parse | 20 |
| usync.kind_wire | 1 |
| usync.lidquery_build | 3 |
| usync.lidquery_parse | 6 |
| usync.mode_wire | 1 |
| usync.query_build | 6 |
| usync.query_spec | 1 |
| usync.query_validation | 33 |
| usync.response_parse | 67 |
| usync.userinfo_build | 4 |
| usync.userinfo_parse | 9 |
| usync.username_new | 7 |
| usync.username_parse | 10 |
| wire.connect_failure_reason | 1 |
| wire.info_bulletin | 1 |
| wire.notification_type | 1 |
| wire.stanza_tag | 1 |

Every expected value was produced by running the oracle extractor at the pin above. Designer inputs are the case shapes in the extractor. Cross checks inside the extractor abort extraction on disagreement. They are listed under Replicas below.

## Full inventory

### iq

| File | Lines | Tests | Status |
|---|---:|---:|---|
| `iq/abprops.rs` | 25054 | 0 | C in slice 8a. PUBLIC_SPEC section 25 pins the catalog types, the web, group and hybrid registry lists, the historical lists, and entry keys and fingerprints over every list. Per-flag named const access is out. Candidate lookups go by registry with name or code. |
| `iq/blocklist.rs` | 905 | 24 | C in slice 6. PUBLIC_SPEC section 22 pins the action wire table, the item request and entry node forms, the response and get parses, the conditional fetch with its shape rules and item completeness counts, and the update spec build. |
| `iq/bot.rs` | 1506 | 22 | P in slice 9a. PUBLIC_SPEC section 27 pins the bot list spec and parse, the Muse helpers, the Hatch profile parse and the Hatch identity update decode. Out parts are the `Downloadable` trait itself, the serde_json diagnostic text inside `InvalidJson`, number tokens past the f64 range in a hatch payload, and the private valid URL helper as a direct call. |
| `iq/business.rs` | 1263 | 17 | P in slice 9a. PUBLIC_SPEC section 27 pins the business profile read spec, the profile update validation and build, the cover photo specs and the catalog specs. Out parts are the serde forms of the business profile records and the `IqSpec` trait methods other than the two catalog attribute lists. |
| `iq/chatstate.rs` | 414 | 15 | C. Activity projection and stanza parse. JID typed attributes arrive rendered in the candidate model. |
| `iq/community_create.rs` | 39 | 0 | F. Re-export shim. No behavior of its own. |
| `iq/contacts.rs` | 998 | 21 | P in slice 6. PUBLIC_SPEC section 22 pins the profile picture fetch build and parse in regular and community forms, the lookup helpers, and the set picture build and parse. The `set_own` and `set_group` constructors panic on empty bytes in the oracle. The candidate exposes the routing `for_own` and `for_group` forms and a plain constructor instead. |
| `iq/contextual.rs` | 3355 | 0 | C in slice 9b. PUBLIC_SPEC section 28 pins all seven generated specs, plain and correlated parses, response flags and `IqResponseError`. Out parts are the `IqSpec` trait forms, the direct encode form and client dispatch. |
| `iq/contextual_tests.rs` | 173 | 4 | C with `contextual.rs` in slice 9b. Its correlation and rejection cases are pinned through the generated spec and adapter cases. |
| `iq/devices.rs` | 77 | 1 | C. Remove companion device build. |
| `iq/dirty.rs` | 250 | 7 | C. Dirty bit parse and clean build. |
| `iq/groups.rs` | 7929 | 125 | P in slice 4a. PUBLIC_SPEC section 18 pins the constants, enums, validated strings, create options and node, group and community create specs, metadata and overview parse and build, participant and ephemeral parse, query, participating, overview, community and refresh specs, batch specs, participant actions, subject, description and leave specs, invite link spec, property toggles, link and unlink specs, linked queries, join flows, membership requests, profile pictures and reported messages. Slice 9b pins the contextual response parses for subject set, linked join and V4 accept. Out parts are the GroupQueryRequest node parse (build only), the Binary diagnostic key rendering, and the lossy UTF-8 replacement in content reads. Only the target constants from `iq/targets.rs` were pinned in slice 1. |
| `iq/join_shapes.rs` | 40 | 0 | P. The four success shape constants are pinned as data through the passive parse cases. No code reads them at runtime in the port. |
| `iq/keepalive.rs` | 89 | 3 | C. |
| `iq/mediaconn.rs` | 632 | 6 | C. Host and response parse and build, sorting, debug redaction. |
| `iq/mex.rs` | 1003 | 14 | C in slice 8b. PUBLIC_SPEC section 26 pins the response JSON decode with its duplicate and type rules, the data value conversion, the plain and detailed parses with fatal selection and backoff hints, the direct response JSON parse, the query spec build, and the stale persisted query predicate. Out parts are the warn log line, the serde_json diagnostic text in Json errors, raw DEL bytes in JSON strings, and half-nanosecond backoff ties, all named in section 26. |
| `iq/mex_debug_shapes.rs` | 2385 | 0 | F. Generated debug shapes. |
| `iq/mex_operations.rs` | 18182 | 0 | F. Generated operations. |
| `iq/mex_operations_unlisted.rs` | 671 | 0 | F. Generated unlisted operations. |
| `iq/mod.rs` | 36 | 0 | F. Module list only. |
| `iq/newsletter.rs` | 470 | 8 | P. MyAddOns spec pinned. The file at the pin holds only that spec. |
| `iq/node.rs` | 97 | 0 | C. Required child and attribute helpers, content extraction. |
| `iq/passive.rs` | 197 | 6 | C. Plain build and parse pinned in slice 1. Contextual parse and response flags pinned in slice 9b. |
| `iq/pilot_conformance.rs` | 95 | 1 | F. Conformance check over generated pilots. |
| `iq/pilots.rs` | 81 | 0 | F. Generated pilot specs. |
| `iq/prekeys.rs` | 2079 | 32 | P in slice 7a. PUBLIC_SPEC section 23 pins the fetch reason wire table, the count spec, the fetch build, the identity keys spec, the digest spec, the upload and rotate specs, the Kyber node, the PQ set and add specs, and the signed, one-time and bundle user protocol nodes. The fetch parse pins primary bundle shapes and rejected devices. Out parts are the companion ADV validation and primary signature fallback behind the fetch parse in `prekeys.rs` at the crate root, the direct binary encode for uploads, and the libsignal extraction constructors. |
| `iq/privacy.rs` | 933 | 18 | C in slice 6. PUBLIC_SPEC section 22 pins the category and value wire tables, value validation, the settings fetch build and parse, the set spec with disallowed lists, the set parse, and the default disappearing mode spec. |
| `iq/profile.rs` | 62 | 1 | C. Set status text build. |
| `iq/props.rs` | 1636 | 15 | C in slice 8a. PUBLIC_SPEC section 25 pins the experiment and sampling prop nodes, config dispatch, the props response node, the props spec build, tree parse and stream consume, the group props spec, and the stale and watched catalog lists. Out parts are the wire byte stream forms and the attribute debug rendering in section 25.1. |
| `iq/spam_report.rs` | 186 | 4 | C, with `types/spam_report.rs` node build and the `tctoken` node build from `iq/tctoken.rs`. |
| `iq/spec.rs` | 125 | 0 | P. The `IqSpec` contract is rebuilt as build and parse function pairs per spec. The trait itself and the stream spec trait are out. `ContextualRejection` is pinned in slice 9b. |
| `iq/targets.rs` | 54 | 0 | C. Constants and target mapping. |
| `iq/tctoken.rs` | 1009 | 38 | C for bucket math, expiry, should-send, cutoffs, clamping, issue spec build and parse, notification parse, cs token compute and build, and token choice. P for the wrappers that read the current time. The candidate takes `now` as an argument, matching the oracle `_at` forms. |
| `iq/usync.rs` | 3129 | 57 | C in slice 7b. PUBLIC_SPEC section 24 pins the is-on-WhatsApp, username lookup, user info, device list, complete device list and LID query specs with their projections. Out parts are the stream consume forms, the serde forms and the warn logging calls. |
| `iq/usync/query.rs` | 2659 | 19 | C in slice 7b. PUBLIC_SPEC section 24 pins the typed query model with validation and build, the query spec, and the neutral response parse for every protocol result. Out parts are the stream consume form and the serde forms. |

### stanza

| File | Lines | Tests | Status |
|---|---:|---:|---|
| `stanza/business.rs` | 707 | 12 | C in slice 5b. PUBLIC_SPEC section 21 pins the notification envelope and branch chain, the verified name parse, and the certificate protobuf fill. |
| `stanza/call.rs` | 3778 | 70 | P in slices 10a, 10b and 10d. PUBLIC_SPEC sections 29, 30 and 32 pin the builders and helpers, the 1:1 parse with the offer ack receipt and typed call ack, and the group action integration into `parse_call_stanza`. The feature gated `voip-control` media offer capture stays out. |
| `stanza/connect_failure.rs` | 189 | 5 | C, with `ConnectFailureReason` and `LogoutMessage` from `types/events.rs`. |
| `stanza/devices.rs` | 728 | 13 | C in slice 5a. PUBLIC_SPEC section 20 pins the type wire table, the key index list and device element parse and build, the operation parse with remove over add over update priority, the notification parse, the user read and the lid pn mapping. |
| `stanza/group_call.rs` | 3089 | 38 | C in slices 10c and 10d. PUBLIC_SPEC sections 31 and 32 pin the group call builders, the snapshot, relay, enc rekey, call link, waiting room, raise hand and screen share parses, and their `parse_call_stanza` integration. The waiting room retained byte boundary is the declared gap in section 32.9. |
| `stanza/groups.rs` | 2143 | 34 | C in slice 4b. PUBLIC_SPEC section 19.5 pins the legacy notification parse, all action variants, participant info, requested users and the groups dirty parse. |
| `stanza/groups/actions_conformance.rs` | 2532 | 1 | F. Generated conformance test harness. The action behaviors it exercises run through the normalized action parse in slice 4b. |
| `stanza/groups/actions_normalized.rs` | 1080 | 7 | C in slice 4b. PUBLIC_SPEC sections 19.7 and 19.8 pin the normalized action types and parse. |
| `stanza/groups/actions_oracle_projection.rs` | 259 | 0 | F. Test only JSON projection. No runtime behavior. |
| `stanza/groups/create_conformance.rs` | 2844 | 1 | F. Generated conformance test harness. The create behaviors it exercises run through the create parse in slice 4b. |
| `stanza/groups/create_normalized.rs` | 648 | 8 | C in slice 4b. PUBLIC_SPEC section 19.9 pins the create parse, strict participants and ephemeral handling. |
| `stanza/groups/envelope_conformance.rs` | 2077 | 1 | F. Generated conformance test harness. The envelope behaviors it exercises run through the envelope parse in slice 4b. |
| `stanza/groups/envelope_generated.rs` | 234 | 0 | C in behavior in slice 4b. PUBLIC_SPEC section 19.6 pins the guard outcomes as direct reads. The generated program text itself is not ported. |
| `stanza/groups/envelope_runtime.rs` | 401 | 5 | P in slice 4b. PUBLIC_SPEC section 19.6 pins the observable envelope behavior. The value program runtime itself is not ported. |
| `stanza/groups/identity.rs` | 230 | 4 | C in slice 4b through the public parses that use the helpers. PUBLIC_SPEC section 19.2. The helpers are private in the oracle, see Replicas. |
| `stanza/groups/legacy_adapter.rs` | 390 | 5 | C in slice 4b. PUBLIC_SPEC section 19.12 pins the projection errors and order. |
| `stanza/groups/link_generated.rs` | 54 | 0 | C in slice 4b. PUBLIC_SPEC section 19.10 pins the link decision outcomes. |
| `stanza/groups/link_normalized.rs` | 149 | 2 | C in slice 4b. PUBLIC_SPEC section 19.10 pins the link parse and null result. |
| `stanza/groups/normalization_conformance.rs` | 752 | 1 | F. Generated conformance test harness, warning sink cases included. Null results run through the ignore warnings forms in slice 4b. |
| `stanza/groups/normalization_warning.rs` | 164 | 3 | P in slice 4b. Null result behavior is pinned. The warning sink calls and the with warnings forms stay out. |
| `stanza/groups/normalized.rs` | 607 | 10 | C in slice 4b. PUBLIC_SPEC sections 19.3, 19.10 and 19.12 pin the context data form, unlink parse, error taxonomy and with context adapter. |
| `stanza/groups/normalized_notification.rs` | 185 | 0 | C in slice 4b. PUBLIC_SPEC section 19.6 pins the normalized notification result and diagnostics. |
| `stanza/groups/suggestions_normalized.rs` | 358 | 4 | C in slice 4b. PUBLIC_SPEC section 19.11 pins the three suggestion parses. |
| `stanza/groups/unlink_generated.rs` | 164 | 0 | C in slice 4b. PUBLIC_SPEC section 19.10 pins the unlink decision outcomes. |
| `stanza/ib.rs` | 49 | 0 | C. Wire vocabulary and strict parse. |
| `stanza/message.rs` | 60 | 0 | C. Typed attribute parse and build. |
| `stanza/mod.rs` | 21 | 0 | F. Module list only. |
| `stanza/notification.rs` | 125 | 7 | P. Disappearing mode pinned. Timestamp pinned for values that parse. The now fallback is out. |
| `stanza/receipt.rs` | 581 | 18 | C for participants parse, simple id collection, the delivery decision on the candidate info record, and the feature-incapable downgrade. Receipt dispatch in the client stays out. |
| `stanza/relay_latency.rs` | 153 | 4 | C, with `PackedRelayLatency` from `types/relay_latency.rs`. |
| `stanza/wire_tags.rs` | 111 | 0 | C. Stanza tag and notification type vocabularies. Strict parse, no fallback variant. |

### Supporting files outside the two directories

| File | Status |
|---|---|
| `wacore/src/request.rs` (`InfoQuery`, `IqError`, envelope build and check) | C for the types and pure functions in the spec. Request id generation, sending, retries and timeouts are F. |
| `wacore/src/types/spam_report.rs` | C. Node build pinned through the spam report cases. |
| `wacore/src/types/relay_latency.rs` | C. Packed value pinned. |
| `wacore/src/types/events.rs` (connect failure reason and logout message records) | C. The two records named in the spec. The rest of the file is F. |
| `wacore/src/types/presence.rs` (`ChatActivity` serde names) | F. Serde names are not pinned. Wire child nodes are pinned. |
| `wacore/src/prekeys.rs` (`PreKeyUtils` fetch parse and bundle shape) | P in slice 7a. The lenient outcome parse for primary bundles and rejected devices is pinned in PUBLIC_SPEC section 23.5. Companion ADV validation, the primary signature fallback and the key bundle digest computation are out. |
| `wacore/src/usync.rs` (`UsyncResponseError`, `UsyncLidMapping`, `UsyncDevice`, `UserDeviceList`) | C in slice 7b. PUBLIC_SPEC section 24 pins the response error wrapper and the flat device forms. |
| `wacore/binary` node and JID values | P. Parsed through the candidate string attribute model. Binary wire encoding stays parcel 1. The diagnostics node summary used in `Disconnected` messages is F. |

## Pinned asymmetries

- Attribute lookups take the first match. Builders in the oracle keep insertion order. The candidate list model keeps both properties.
- JID valued attributes arrive rendered. `optional_jid` on a bad string gives absent. The errors list the oracle records for soft reads is dropped, as in parcel 7.
- `optional_u64` is a Rust `u64` parse. A leading `+` passes. A bad digit, empty string and overflow give absent. Callers turn absent into 0, a default variant, or the whole parse failure, per function.
- Media conn response parse skips a host that fails to parse. The extended response parse fails on the same host.
- Media conn sorting treats every non-primary host the same. `Other` hosts sort with fallback hosts.
- Dirty type parse keeps unknown strings, empty string included, in `Other`.
- Host type parse keeps unknown strings in `Other`. An absent type reads as primary in host parsers.
- Spam flow parse has no fallback variant. Unknown strings give absent in the candidate option form. The default is `MessageMenu`.
- Info bulletin, stanza tag and notification type parse have no fallback variant in the oracle. Unknown strings are errors there and absent in the candidate option form.
- Chatstate state projection is permissive. Unknown child tags and unknown media values fall back to Typing or Idle as the spec states.
- Chatstate source reads `participant` regardless of the `from` server. A user JID with a participant attribute parses as a group source.
- Notification timestamp falls back to now in the oracle. The candidate returns absent. No fixture pins a clock reading.
- Relay latency tries the normal attribute first. A bad normal value falls through to the xlatency try. A negative normal value parses as i32 and casts to u32 with wrap, so it wins over a good xlatency.
- Relay latency budget counts kept entries only. Invalid siblings do not spend it.
- The packed latency sentinel is the sign extended low 24 bits equal to 8388607. Raw values that differ above bit 24 still read by the same rule.
- Connect failure keeps an out of range reason code as `Unknown(code)`. A code that does not fit i32 gives absent.
- Envelope target attribute is written only when the target user is non-empty.
- Envelope error code casts the parsed u64 to u16 with wrap. Backoff over u32 max drops to absent instead of wrapping.
- Spam report parse reads string content only. A `report_id` child with bytes content gives absent.
- Newsletter channel groups that fail the JID equality check are skipped whole, including bad message children inside them. A group with a missing or bad `jid` attribute fails the parse before comparison.
- Message stanza optional JID attributes that fail to parse give absent. Required JID and string attributes fail the parse.
- Group participant type parse in metadata drops an unknown type string to Member. The standalone `participant_type_from_opt` keeps the `UnknownParticipantType` error.
- Group metadata build omits the participant `type` attribute for Member. A roundtrip through parse and build drops an explicit `member` type.
- Group participant details with a bad protocol bool fails the whole parse with `Binary`. The suspended node bool does the same. The oracle diagnostic key rendering inside that message is out. Checks pin the code and the message prefix.
- Group overview linked parent JID errors are `Binary`, not `Structure`. A missing attribute gives `Missing required attribute: jid` and a bad value gives `JID parsing error: {inner}`.
- Group description id generation is random in the oracle. The candidate create and description builds take the id explicitly. A live form draws it from `std.sys.Random` under `needs`.
- Refresh entries append direct rows after container rows. Document order does not decide the output order when both shapes appear.
- Batch overview parse reads the first `groups` container only. Batch full parse reads every `groups` container.
- Accept V4 plain parse counts approval children. Exactly one gives PendingApproval. Two gives Joined. A group child takes the strict join parse instead.
- Join linked plain parse treats empty content as Joined for the spec subgroup. A nodes list with no children is not empty content and fails in the strict join parse.
- Group content reads for mode nodes accept string content and valid UTF-8 bytes. The oracle lossy replacement for invalid UTF-8 bytes is out. Invalid bytes give absent in the candidate.
- The legacy group notification parse is permissive where the normalized parse is strict. The same stanza can give a legacy action with default fields and a normalized field error. Unknown tags give a legacy Unknown action and a normalized UnknownAction error.
- Legacy `not_ephemeral` reads its attributes. Normalized `not_ephemeral` ignores them and gives duration 0 with absent trigger and initiated flag.
- Legacy participant type reads drop unknown values to Participant and always give a present role. The strict create participant helper fails with Field type on an unknown present value.
- Normalized envelope reads the notification id after all action children. An unknown action error therefore beats a missing id. The legacy parse has no id requirement.
- Normalized envelope participant_pn failures are soft. They add one diagnostic and give absent phone number. A bad participant attribute fails the whole envelope parse.
- Link null results return before payload reads for plain unknown types. Unlink payload reads run before the null result. Prototype key errors in both link and unlink run after payload reads.
- The add and create reason spellings are asymmetric. Only the extra underscore spelling `default_sub_group_admin_add` gives that reason. The plain wire spelling gives absent. The create table also lacks `accept`.
- Group notification string content reads accept string content and valid UTF-8 bytes. Invalid UTF-8 bytes give absent or a field error in the candidate. The oracle lossy replacement is out, as for group mode nodes in slice 4a.
- Envelope and action integer reads use JS prefix and time wrap rules. Legacy timestamp and join time reads use Rust u64 or optional u64 rules.
- Device notification operation choice is first remove child, else first add child, else first update child. An error in the chosen child fails the parse. A later valid operation does not rescue it.
- Device key index reads run before the device id mismatch check. A key index above u32 gives `KeyIndexOverflow` even when the lid device also mismatches.
- Device integer reads split on the u64 step. Text that fails the u64 parse gives absent (a device key index, then timestamp 0, or a missing key index ts). A parsed u64 above the narrower range gives the overflow error for that field.
- Device remove reads the key index list and its timestamp before the device child. A zero remove timestamp therefore beats a missing device error. Add accepts a zero timestamp.
- Signed key index bytes on parse are present only for non-empty bytes content. The build writes present signed bytes as bytes content, empty bytes included.
- The lid pn mapping uses the exact lid server on both sides. Hosted and hosted.lid JIDs do not count as lid, so a hosted from with a lid attr still gives a mapping and a hosted.lid lid attr gives none.
- Business content branches fall through when they give no result. A remove or verified_name child with neither a readable jid nor a hash does not return, and only the first such child is read. The parsed verified name is dropped on that fallthrough.
- Business product catalog returns Product when any product id was read and drops the collection list it also read. A profile child always returns and blocks the catalog and subscriptions branches.
- Business timestamp text above the u64 range reads as unreadable and gives 0. A parsed value above i64 max is a TimestampOutOfRange error instead.
- Verified name child fallback reads String content only. A first name child with bytes content gives absent even when a later name child holds a string.
- Certificate fill follows prost decode rules. A known field with the wrong wire type fails the whole decode and fills nothing. Unknown fields and groups skip. LocalizedName entries decode and validate but their values are not read. Repeated scalar fields keep the last value.
- Business notification type try_from fails on unknown strings. The wire_default marker does not make the conversion infallible. Verified level keeps unknown strings in Other, empty string included.
- Privacy category and value parses keep unknown strings in Other, empty string included. A category with a missing name or value fails the whole settings parse. Other child tags in the privacy node are ignored.
- Set privacy constructors keep an invalid category and value pair. The oracle checks are debug assertions only, so a release build accepts the pair. A disallowed list update forces the contact_blacklist value and adds the addressing_mode lid attribute on the privacy node. An empty user list still writes a nodes content on the category node.
- Blocklist entry parse drops a bad timestamp to absent and still succeeds. The plain response and get parses keep that entry. The conditional fetch drops the entry instead, and any shortfall against the item count fails with IncompleteList.
- Conditional blocklist fetch rejects shapes outside the pinned variants. Two lists, children beside the list, text content in the list, a non-item child in the list and an unknown addressing_mode each give Malformed with their own text. A bare result matches only when a hash was sent. An empty hash sent by the caller counts as no hash.
- Conditional item reads stop at 64000 items. The 64001st item gives Malformed before it is read. No sealed fixture carries that many items. The candidate parcel tests pin the bound with a generated list.
- Protocol node parses read fields in declaration order. A missing or bad required jid beats a missing or unknown action. A bad required jid reads as MissingAttribute. No JID error is kept inside.
- Profile picture parse consults existing_id for the unchanged outcome. A missing picture node, a missing id and a missing url all give Unchanged with an existing id and NotFound without one. The error child beats the status attribute. A pictures wrapper blocks the direct picture fallback, even when the wrapper holds no picture.
- The 429 profile picture rejection parses backoff as a Rust u32 straight from the attribute. A leading plus passes. Bad and overflowing values give absent. No wrap and no cap apply, unlike the envelope parser.
- Set picture removal emits no picture child at all. The target attribute still applies for a group removal. Empty bytes route to removal only through the for_own and for_group forms. The plain constructor keeps empty bytes as a picture with empty bytes content.
- Prekey count parse defaults a missing, bad or overflowing `value` to 0. Only a missing count child fails the parse.
- Fetch parse is lenient where the protocol node parses are strict. A bad user is skipped whole in a fetch. The fetch id reads accept 3-byte big-endian bytes or trimmed hex text. The signed and one-time node parses accept 3-byte ids only.
- Fetch registration reads from the user node, not from a `keys` wrapper. Identity, skey, the optional key and the first Kyber lookup read from the keys node. The Kyber lookup then falls back to the user node.
- Fetch rejected codes narrow from u64 to u16. A code above 65535 drops the user instead of wrapping. A fitting code on a user with bundle material still gives only the rejection.
- Fetch bundles are a map in the oracle. A later bundle with an equal JID replaces the earlier one. The candidate list replaces in place. Rejected entries always append.
- Fetch bundle construction checks lengths only. A device bundle with a wrong signature value still enters the outcome. Signature verification gates only the primary fallback map and companion ADV validation, both out in slice 7a.
- Digest field reads use the extract helpers. A registration with string content gives reg id 0 and still succeeds. A registration longer than 4 bytes reads its first 4 bytes. The bundle user parse instead requires exact bytes lengths for registration and identity.
- Kyber parse treats a malformed `pqkey` at one parent as absent with no fallback to `pq` at that parent. The id limit is exclusive, so 16777215 itself is out of range.
- Upload, rotate and PQ set and add parses always succeed. Their builds carry the pinned behavior.
- Usync attribute reads record bad u64, i64, bool and JID values and fail at the finish step with Binary. Reads that return before the finish step drop the record. A bad disappearing mode `t` gives MissingSettingTime. A bad device id digit gives MissingDeviceId. A bad picture id gives MissingAttribute. The business pn_jid read has no finish step, so a malformed value there gives absent and the response still parses.
- Usync status keeps the 401 empty special case. No string content with code 401 gives present empty text. Empty string content gives absent even with code 401. Attribute `ts` is ignored. Only `t` reads as the timestamp.
- Usync validated queries reject empty inputs, duplicate kinds and unused user inputs. Legacy spec builds skip validation on the unchecked path and accept empty user lists.
- A username value outcome outranks the contact attribute even when empty. A username error keeps the contact username next to the error. Business PN disclosure in projections is scoped to a LID id and passes a digit and family filter. The username lookup PN read has no such filter.
- Device list LID mappings collect for every user before device skipping. Companion degradation keeps only device 0 and drops the phash. The complete parse rejects unvalidated companions before missing user validation.
- User info results are a map in the oracle. The candidate list replaces an equal JID in place. Sealed keys sort by rendered JID on both sides.
- The account props response parse is lenient where the experiment prop parse is strict. Sampling children, zero and bad codes and missing values are skipped with no error. Bad refresh values give absent. The group props parse is strict in the other direction. Exactly one of code and value fails the parse, a bad code gives Integer, zero gives InvalidGroupCode, and a repeated code with a different value gives ConflictingGroupValues.
- Stream consume and tree parse make the same entry selection. The stream form skips siblings before the first props node and ignores later props siblings. The retain filter applies in both forms. A missing props node gives Structure with MissingChild in both forms.
- The hybrid registry repeats web entries by name and code. The combined catalog list keeps those duplicates. Historical consts outside the ALL lists are reached by the candidate const lookup after the ALL list for that registry.
- MEX data objects render sorted by key, because the oracle data value is a sorted map. A repeated data key keeps the last value. The candidate sorts on conversion.
- MEX data number `-0` renders `-0.0`, and `error_code` with token `-0` is a Json failure. Serde reads negative zero as a float in both spots.
- MEX depth counts the root object. A data value with 126 nested arrays parses, and 127 arrays give Json. The candidate checks the same bound over the decoded document.
- Skipped MEX fields carry no number range check. A skipped `1e999` parses, and a data `1e999` gives Json.
- A repeated `backoff_sec` keeps the last value while a repeated original extension field gives Json, null first value included.
- MEX backoff conversion rounds the scaled fractional part in f64 arithmetic. An exact half-nanosecond product can differ from the oracle by one nanosecond. No sealed case pins such a token.

## Replicas cross-validated (extractor honesty)

- Notification timestamp. The extractor computes the candidate rule (a parseable u64 `t` at most 8210266876799, the millisecond range bound expressed in seconds) and asserts the oracle reading equals it for parseable cases and falls back to now within 5 seconds for the rest. Mismatch aborted the first extraction run and produced the range rule in the spec.
- The envelope target mapping in the targets check comes from the generated constants in `iq/targets.rs` and the mapping in the group IQ test in `iq/groups.rs`. The extractor records the constant values from the oracle. The mapping itself (main server to empty PN, group server to empty group, group target to the group) is read from that test and pinned as data.
- `extract_content_bytes` and `extract_content_uint` helpers in `iq/node.rs` are `pub(crate)` in the oracle, so the extractor cannot call them. The candidate functions follow the source formula in the spec. The runner invariant and candidate tests pin the formula values. No fixture case calls them through the oracle.
- The receipt delivery decision reads a candidate info record. The extractor builds the oracle `MessageInfo` from the same fields and asserts the spec formula (empty id, status chat user, newsletter early-out, then peer, not-from-me, or self-fanout with the recipient, group, status and newsletter exclusions) equals the oracle `should_send_delivery_receipt` result on every case. Mismatch aborts extraction.
- Newsletter channel equality uses oracle `Jid` equality in the extractor. The device channel case pins that a device bearing channel JID does not equal the bare channel.
- The IqError diagnostic text forms (ProtocolText atoms and the Disconnected node summary) are recorded in the fixtures as provenance. The runner pins codes and structured fields for those constructs and does not assert the diagnostic text. See Declared gaps.
- Every GroupNodeError value from the extractor has debug equal to message. The extractor asserts that equality for each error case before sealing. The runner pins code, message and debug together, except the Binary list form where it pins the code and the message prefix.
- The qualified identity helpers and JS integer reads in `stanza/groups/identity.rs` are private to the oracle module. The extractor cannot call them. Fixtures pin them through the public parses that use them. Subject owner reads pin the user class. Create participant phone and lid fields pin those classes. Unlink group jid reads pin the group class. Link subject time reads pin the JS integer. Envelope timestamps pin the JS time.
- The generated envelope program in `envelope_generated.rs` and its value runtime in `envelope_runtime.rs` are not ported as a program. The candidate reads the envelope fields directly in the oracle order. Fixture cases pin the observable order, including destination checks, the participant_pn diagnostic and the id read after actions.
- The create node description id is random in the oracle. The extractor builds the oracle node, replaces the description id attribute with the case input id, and records that node as expect. The rest of the node must match the oracle output exactly or extraction aborts. The set description spec sets the id field after construction to the same input id.
- Device notification types need no replica. The extractor calls the public oracle forms directly. Those are `DeviceNotification::try_parse`, `DeviceOperation::try_from_child`, and the `ProtocolNode` parse and build forms for `KeyIndexInfo` and `DeviceElement`. Error code, message and debug text come from the oracle error value on every error case. The extractor ran twice and wrote byte-identical device fixtures and checks. The first 844 checks in `checks.json` are deep equal to the slice 4b seal.
- Business notification types need no replica. The extractor calls the public oracle forms directly. Those are `BusinessNotification::try_parse` and `VerifiedName::from_node`. Error code, message and debug text come from the oracle error value on every error case. Certificate inputs are hand-encoded protobuf byte strings in the extractor. The oracle decodes them through the waproto codec in `from_node`, so every fill and no-fill outcome is an oracle result. The extractor ran twice and wrote byte-identical business fixtures and checks. The first 932 checks in `checks.json` are deep equal to the slice 5a seal.
- Slice 6 types need no replica for the wire tables, the validation tables, the builds or the parses. The extractor calls the public oracle forms directly. Those are the privacy spec build and parse forms, the blocklist ProtocolNode forms for the item request and the entry, `BlocklistResponse` and the get, conditional and update spec forms, and the profile picture spec build and parse forms. Error code, message and debug text come from the oracle error value on every error case. That covers the derived ProtocolNodeError forms, with the quoted attribute name in MissingAttribute and the display form inside UnknownWireValue. The extractor ran twice and wrote byte-identical privacy, blocklist and contacts fixtures and checks. The first 1014 checks in `checks.json` are deep equal to the slice 5b seal.
- The profile picture timeout is a replica. The extractor records the oracle duration as milliseconds in the case input and as whole seconds in the query, through the same as_secs rule the keepalive cases use. The candidate setter takes timeout_ms divided by 1000 in the runner construction. A disagreement between the two readings fails the sealed check. The 1250 millisecond case pins the truncation to 1 second.
- The 429 profile picture case records structured fields, not error text. The extractor matches the oracle Rejection ServerError value and records code, text, class and backoff from it. The runner asserts those fields on the candidate error. The oracle message and debug rendering of text and class stays out, as in section 3.
- One set picture build case constructs the oracle value by struct fields. The `new_empty_bytes_group` case holds a group target with present but empty image bytes. The oracle `set_group` constructor panics on empty bytes, so the extractor cannot build that value through the constructor. The build output still comes from the oracle `build_iq` on the value. The candidate form for the case is the plain constructor, which keeps the bytes it is given.
- The conditional 64000 item bound has no fixture case. A fixture with 64001 items would dwarf the rest of the contract. The bound is pinned by a candidate parcel test that generates the list. The sealed conditional cases pin the completeness counts and every shape rule around the bound.
- Slice 7a types need no replica for the wire table, the builds or the parses. The extractor calls the public oracle forms directly. Those are the count, fetch, identity keys, digest, upload, rotate and PQ spec build and parse forms, the Kyber node parse and bundle lookup forms, and the signed, one-time and bundle user protocol node forms. Error code, message and debug text come from the oracle error value on every error case. The extractor ran twice and wrote byte-identical prekeys fixtures and checks. The first 1231 checks in `checks.json` are deep equal to the slice 6 seal.
- The fetch outcome key sorts bundles by rendered JID, because the oracle map order varies between runs. The candidate list keeps response order. The runner sorts the candidate bundles by rendered JID before joining the key. A two-bundle case in reverse response order pins the sorted key.
- Fetch bundle cases use fixed byte patterns. Bundle construction in the oracle checks field lengths only, as the bad signature case pins. No real key generation runs in the extractor.
- Upload and rotate build cases construct oracle public keys from fixed bytes. The candidate takes the raw bytes those keys serialize to.
- Bundle user build cases construct the oracle value by struct fields. The `from_bundle` extraction from a libsignal bundle is out. The build output still comes from the oracle node build on that value.
- Companion ADV validation has no fixture case. A companion bundle with a bad shape is skipped before the ADV check in the oracle and by the shape rules in the candidate. The sealed cases pin that skip and the rejected device naming. They do not pin companion acceptance.
- Slice 7b types need no replica for the wire tables, validation, builds or parses. The extractor calls the public oracle forms directly. Those are `UsyncQuery::new`, `UsyncQuerySpec` build and parse (the neutral parse is `pub(crate)` in the oracle and is reached through the spec parse), the is-on-WhatsApp, username lookup, user info, device list, complete device list and LID query spec forms, and the flat device forms in `usync.rs` at the crate root. Error code, message and debug text come from the oracle error value on every error case, except Binary AttrList cases where the runner pins the code and the message prefix. The extractor ran twice and wrote byte-identical usync fixtures and checks. The first 1382 checks in `checks.json` are deep equal to the slice 7a seal.
- MissingUserIdentity has no fixture case. Every public Rust user constructor sets an identity field, so the extractor cannot build the empty user. The candidate parcel tests pin it with a struct literal user that has all fields absent.
- The user info outcome is a map in the oracle and its order varies between runs. The extractor sorts entries by rendered JID for the sealed key. The candidate list keeps response order with replace in place. The runner sorts the candidate list by rendered JID before joining the key.
- Device hash hints and tc tokens are maps in the oracle specs. The candidate holds them as entry lists and takes the first equal key. Sealed build cases carry single matching entries, so the lookup itself is pinned. Duplicate keys cannot occur in the oracle maps.
- Slice 8a types need no replica for the builds or parses. The extractor calls the public oracle forms directly. Those are the catalog slices at runtime, the experiment, sampling and config ProtocolNode forms, the props response ProtocolNode form, the props spec build and parse forms, the props stream consume form over marshaled bytes, and the group props spec forms. Error code, message and debug text come from the oracle error value on every error case, except BothCodes and NeitherCode where the runner pins the code and the message prefix. The extractor ran twice and wrote byte-identical props fixtures and checks. The first 1588 checks in `checks.json` are deep equal to the slice 7b seal.
- Historical and stale catalog slices have no oracle slice value. The extractor names those consts directly. Candidate tables come from `tools/gen_ab_catalog.py`, which parses the oracle source files at the pin and records their sha256 values in PUBLIC_SPEC section 25. The fingerprint checks pin the generated candidate tables against the runtime oracle slices and consts.
- Watched list entries carry no registry in the oracle. The first 38 watched refs are web consts and the last 2 are stale consts. The extractor tags them by that position. The generator tags them by ref source module. The watched fingerprint check pins the agreement.
- Slice 8b types need no replica for the builds or parses. The extractor calls the public oracle forms directly. Those are `MexQuerySpec` and `MexDetailedQuerySpec` build and parse forms, `MexResponse` JSON deserialize, and constructed `MexGraphQLError` and `MexFatalError` values for the method and display cases. Error code, message and debug text come from the oracle error value on every error case, except Json cases where the runner pins the code only. Build cases carry canonical variables text. The extractor asserts the oracle rendering of the parsed value equals the text byte for byte before recording the build, so the candidate encode and the oracle encode agree on those cases. The stale persisted query predicate is read through the warn line the detailed parse emits. The extractor installs a log capture for target `Mex` and records the warn presence per message, so no case rests on a hand copy of the needle list. The extractor ran twice and wrote byte-identical mex fixtures and checks both times. The first 1712 checks in `checks.json` are deep equal to the slice 8a seal. The oracle `Cargo.toml` gained a direct `log` dependency for the capture logger.
- Slice 9a types need no replica for the builds or parses. The extractor calls the public oracle forms directly. Those are the bot theme, entry, section, default and list ProtocolNode forms, the get bot list spec, the Muse helpers, the Hatch profile and identity decode, the business profile read, update, cover photo and catalog specs, and the catalog nonce notification. Build cases for bot nodes parse the input node with the oracle and record the oracle node build of that value, because the oracle structs are non-exhaustive. Error code, message and debug text come from the oracle error value on every error case, except InvalidJson cases where the runner pins the code only. The extractor ran twice and wrote byte-identical bot and business fixtures and checks both times. The first 1834 checks in `checks.json` are deep equal to the slice 8b seal.

- Slice 9b loads the private generated `iq/contextual.rs` module verbatim in the extractor, because the oracle re-exports only `IqResponseError` from it. Expected values come from running the generated oracle specs, the public passive and group adapter specs, and constructed `IqResponseError` and `ContextualRejection` values. The node form of `ContextualRejection` is a small replica over the public envelope parse, because the oracle helper is crate private. Adapter rejection cases cross-check its message. Rejection checks pin the code plus message and debug prefixes before any diagnostic segment, as section 28.7 states. Generation ran against a pin worktree, because the sibling checkout was not at the pin. The sealed extractor paths name the sibling layout again.
- Slice 10a types need no replica for the constants, helpers or builds. The extractor calls the public oracle forms directly. Those are the capability constants and bit read, the mlow gate, the elsewhere outcome, latency encoding, opus settings, the video state code mapping, and the offer, accept, preaccept, transport, relay latency, relay latency report, heartbeat, terminate, video state, mute and reject builders. Error code, message and debug text come from the oracle error value on every relay report error case. The extractor ran twice and wrote byte-identical callbuild fixtures and checks. The first 1834 checks in `checks.json` are deep equal to the slice 8b seal.
- Slices 10b to 10d call the public oracle parse and build forms directly. Two projection replicas exist because oracle fields are crate private: the relay secret fields (`key`, `hbh_key`, `tokens`, `auth_tokens`) and endpoint `address` are read back from the source node under the section 32.3 rules, and the call link URL in the types table is formatted from the public media segment because `CallLink` is non-exhaustive with no constructor. Error code, message and debug text come from the oracle error value on every error case. The extractor ran twice and wrote byte-identical callparse, groupbuild and groupparse fixtures and checks. The first 2510 checks in `checks.json` are deep equal to the slice 10a seal.

## Declared gaps

- Group notification conformance harnesses (`envelope_conformance.rs`, `actions_conformance.rs`, `create_conformance.rs`, `normalization_conformance.rs`) and the test only JSON projection in `actions_oracle_projection.rs`. Their behaviors run through the public parses in PUBLIC_SPEC section 19. The warning sink forms (`parse_*_with_warnings`) stay out. Null link, unlink and action results are pinned through the ignore warnings forms.
- The generated envelope value program internals in `envelope_generated.rs` and `envelope_runtime.rs`. Locals, conversions and diagnostics beyond the participant_pn diagnostic are not observable in the public result and stay out.
- The feature gated `voip-control` media offer capture in `stanza/call.rs` stays out of every slice, with client dispatch, call state machines and media. The waiting room retained byte exact accounting boundary is declared in PUBLIC_SPEC section 32.9; the user limit and a single oversized state are pinned.
- MEX operations, unlisted operations and debug shapes. Slice 8b covers the MEX response parse in `iq/mex.rs` in PUBLIC_SPEC section 26. AB props and the props stream reader are slice 8a in PUBLIC_SPEC section 25.
- MEX Json diagnostic text, raw DEL bytes in JSON strings, and half-nanosecond backoff ties. Checks pin the Json code only. An escaped DEL parses in both. Detailed cases pin oracle backoff values away from ties. The stale persisted query warn log line is out. The predicate is pinned in section 26.8.
- Props wire byte marshal and stream byte decoding. The stream consume behavior is pinned over sibling node lists in section 25.6. Byte decoding stays in parcel 1. The Binary error variant has no fixture case.
- Attribute debug rendering inside BothCodes and NeitherCode messages. Checks pin the code and the message prefix.
- Per-flag named catalog const accessors. Candidate lookups use registry plus name or code in section 25.2.
- Trusted contact token wrappers that read the current time. The `_at` forms with an explicit instant are pinned.
- Device notification dispatch in the client, cache updates and lid learning calls. The parse and build forms in slice 5a are pinned. The calls a client makes with a parsed result stay out.
- Business notification dispatch in the client. The parse forms in slice 5b are pinned. The calls a client makes with a parsed result stay out.
- Privacy settings, blocklist and contacts dispatch in the client, cache updates and the calls a client makes with a parsed result. The build and parse forms in slice 6 are pinned.
- Companion ADV validation and the primary signature fallback behind the prekey fetch parse (`adv.rs` and `prekeys.rs` at the crate root). The fetch outcome parse for primary bundles and rejected devices is pinned in slice 7a. The candidate keeps a companion bundle on shape alone.
- Key bundle digest computation and prekey record public key extraction in `prekeys.rs` at the crate root. The digest spec parse in slice 7a reads the server hash. Local computation stays out.
- The direct binary encode for prekey uploads. The upload node tree build is pinned in slice 7a. Parcel 1 owns wire encoding.
- Libsignal extraction constructors for bundle user and Kyber nodes. Candidate forms take the fields directly.
- Usync stream consume forms (`consume_usync_response` and the `IqStreamSpec` impls), serde forms of the query, user and response records, and warn logging calls. The tree parse forms in slice 7b are pinned.
- Sub-second precision of the profile picture timeout. The candidate takes whole seconds, as the keepalive spec does in slice 1.
- The Binary variant of ProtocolNodeError in slice 6 parses. Slice 9a pins it through the bot default parse, where a missing persona_id reads through a required string attribute.
- Receipt dispatch in the client. The pure receipt helpers are slice 3.
- Request id generation, sending, retries, timeouts and the `Disconnected` node summary text.
- The ProtocolText diagnostic rendering inside `IqError.ServerError` and `IqError.UnexpectedResponseType` messages and debug text (known protocol atoms from the token dictionary, short numeric normalization, or `other(len=N)`). Candidate renders those fields plainly. Checks pin codes and structured fields for the affected constructs.
- The GroupQueryRequest node parse in `iq/groups.rs` is out. Only its build is pinned. The contextual response parses for group subject set, linked join and V4 accept are pinned in slice 9b.
- The Binary attribute-list diagnostic rendering for group participant details and the suspended node. The candidate renders keys plainly. Checks pin the code and the message prefix.
- Serde forms for `ChatActivity` and other records. JSON names are not wire behavior.
- Oracle panics. None are pinned.

## Remaining slices in order

1. Group IQ specs (`iq/groups.rs`). Slice 4a, PUBLIC_SPEC section 18.
2. Group notification stanzas (`stanza/groups.rs`) with normalization, create, link, unlink and suggestion siblings. Slice 4b, PUBLIC_SPEC section 19.
3. Device notification stanza (`stanza/devices.rs`). Slice 5a, PUBLIC_SPEC section 20.
4. Business notification stanza (`stanza/business.rs`). Slice 5b, PUBLIC_SPEC section 21. Receipt pure helpers were slice 3 in section 17.
5. Privacy settings, blocklist, contacts profile picture. Slice 6, PUBLIC_SPEC section 22.
6. Prekeys IQ and usync. Slice 7a covers Prekeys IQ in PUBLIC_SPEC section 23. Slice 7b covers usync in PUBLIC_SPEC section 24.
7. AB props and props stream reading, then MEX response parse. Slice 8a covers AB props and props stream reading in PUBLIC_SPEC section 25. Slice 8b covers MEX response parse in PUBLIC_SPEC section 26 with 122 new checks.
8. Bot list, business profile, contextual contracts. Slice 9a covers bot list and business profile in PUBLIC_SPEC section 27 with 284 new checks. Slice 9b covers contextual contracts in PUBLIC_SPEC section 28 with 271 new checks.
9. Call and group call stanzas. Slice 10a covers the 1:1 builders and helpers in PUBLIC_SPEC section 29 with 121 new checks. Slice 10b covers the 1:1 parse in section 30 with 107 new checks, slice 10c the group call builders in section 31 with 70 new checks and slice 10d the group call parses with their `parse_call_stanza` integration in section 32 with 98 new checks. Parcel 8 is closed with the declared gaps above.

## Slice status

Slice 1 sealed the foundation, the small specs, chatstate and the small stanza parsers. Slice 2 adds trusted contact tokens. Slice 3 adds receipt helpers. Slice 4a adds group IQ under PUBLIC_SPEC section 18 with 263 new checks. Slice 4b adds group notifications under PUBLIC_SPEC section 19 with 324 new checks. Slice 5a adds device notifications under PUBLIC_SPEC section 20 with 88 new checks. Slice 5b adds business notifications under PUBLIC_SPEC section 21 with 82 new checks. Slice 6 adds privacy settings, blocklist and contacts profile picture under PUBLIC_SPEC section 22 with 217 new checks. Slice 7a adds prekeys IQ under PUBLIC_SPEC section 23 with 151 new checks. Slice 7b adds usync under PUBLIC_SPEC section 24 with 206 new checks. Slice 8a adds AB props under PUBLIC_SPEC section 25 with 124 new checks. Slice 8b adds MEX response parse under PUBLIC_SPEC section 26 with 122 new checks. Slice 9a adds bot list and business profile under PUBLIC_SPEC section 27 with 284 new checks. Slice 9b adds contextual contracts under PUBLIC_SPEC section 28 with 271 new checks. Slice 10a adds call stanza builders under PUBLIC_SPEC section 29 with 121 new checks. Slice 10b adds the 1:1 call parse under section 30 with 107 new checks. Slice 10c adds group call builders under section 31 with 70 new checks. Slice 10d adds group call parses and integration under section 32 with 98 new checks, closing parcel 8. The candidate in `parcels/parcel8-iq-stanza` passes all 2785 sealed checks through `checks/run_checks.py`, plus its own tests. The declared gaps above stay out of this parcel.
