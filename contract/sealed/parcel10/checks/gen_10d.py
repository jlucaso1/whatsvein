#!/usr/bin/env python3
"""Harness generation for parcel 10 slice 10d checks.

Imported by run_checks.py; kinds are prefixed `10d.`. Fixture data is
fixtures/mobile_history_media.json. fx_fill32/fx_to_hex/fx_opt_str
come from the run_checks prelude in the same generated harness.
"""

from __future__ import annotations

P = "parcel10_core"


def esc(s: str) -> str:
    return (s.replace("\\", "\\\\").replace('"', '\\"')
             .replace("$", "\\$").replace("\n", "\\n").replace("\t", "\\t"))


def q(s) -> str:
    return f'"{esc(str(s))}"'


def b(v) -> str:
    return "true" if v else "false"


def outcome(expr: str, err_type: str) -> str:
    return (f'try {{ let _v = {expr}?; "ok" }} '
            f'catch {{ e => {P}.{err_type}.code(e) }}')


def outcome_msg(expr: str, err_type: str) -> str:
    return (f'try {{ let _v = {expr}?; "ok" }} '
            f'catch {{ e => {P}.{err_type}.message(e) }}')


ENV = [
    f'let env10 = {P}.mobile_environment_new("fixture", '
    f'{P}.registration_endpoint_for_test_http("http://mock.test/v2")?, '
    f'{P}.tcp_endpoint_new("mock.test", 4443)?, '
    f'{P}.mobile_trust_new(fx_fill32(1), fx_fill32(2))?)?',
    f'let id10 = {P}.registration_identity_from_public_keys(fx_fill32(3), fx_fill32(4))',
]


def workflow(max_attempts=4, timeout=100, name="wf"):
    return ENV + [
        f'let {name} = {P}.registration_workflow_new(env10.binding, id10, '
        f'{P}.registration_run_id_from_bytes(fx_fill32(7)), '
        f'{P}.registration_policy_new({max_attempts}, {timeout})?)',
    ]


def stage(name="wf"):
    return f'{P}.RegistrationStage.code({name}.checkpoint.stage)'


def gen_10d(fx, check):
    kind, case = check["kind"], check["case"]
    if kind == "10d.config_error":
        code, msg = fx["config_errors"][case]
        return [f'assert {P}.MobileConfigurationError.code({P}.MobileConfigurationError.{code}) == {q(code)}',
                f'assert {P}.MobileConfigurationError.message({P}.MobileConfigurationError.{code}) == {q(msg)}']
    if kind == "10d.registration_endpoint":
        url, allow_http, ok = fx["registration_endpoints"][case]
        fn = "registration_endpoint_for_test_http" if allow_http else "registration_endpoint_new"
        want = "ok" if ok else "InvalidRegistrationEndpoint"
        lines = [f'assert {outcome(f"{P}.{fn}({q(url)})", "MobileConfigurationError")} == {q(want)}']
        if ok:
            lines.append(f'assert {P}.RegistrationEndpoint.as_str({P}.{fn}({q(url)})?) == {q(url)}')
        return lines
    if kind == "10d.tcp_endpoint":
        host, port, ok = fx["tcp_endpoints"][case]
        want = "ok" if ok else "InvalidTcpEndpoint"
        lines = [f'assert {outcome(f"{P}.tcp_endpoint_new({q(host)}, {port})", "MobileConfigurationError")} == {q(want)}']
        if ok:
            lines += [f'let ep = {P}.tcp_endpoint_new({q(host)}, {port})?',
                      f'assert ep.host == {q(host)}',
                      f'assert ep.port == {port}']
        return lines
    if kind == "10d.trust":
        return [
            f'assert {outcome(f"{P}.mobile_trust_new(fx_fill32(0), fx_fill32(2))", "MobileConfigurationError")} == "InvalidTrust"',
            f'assert {outcome(f"{P}.mobile_trust_new(fx_fill32(1), fx_fill32(0))", "MobileConfigurationError")} == "InvalidTrust"',
            f'let trust = {P}.mobile_trust_new(fx_fill32(1), fx_fill32(2))?',
            'assert trust.registration_key[0] == 1',
            'assert trust.noise_root[31] == 2',
        ]
    if kind == "10d.environment_binding":
        e = fx["environment"]
        return ENV + [
            f'assert fx_to_hex(env10.binding.bytes) == {q(e["binding_hex"])}',
            f'let other_port = {P}.mobile_environment_new("fixture", {P}.registration_endpoint_for_test_http("http://mock.test/v2")?, {P}.tcp_endpoint_new("mock.test", 4444)?, {P}.mobile_trust_new(fx_fill32(1), fx_fill32(2))?)?',
            f'assert fx_to_hex(other_port.binding.bytes) == {q(e["binding_other_port_hex"])}',
            f'let other_key = {P}.mobile_environment_new("fixture", {P}.registration_endpoint_for_test_http("http://mock.test/v2")?, {P}.tcp_endpoint_new("mock.test", 4443)?, {P}.mobile_trust_new(fx_fill32(3), fx_fill32(2))?)?',
            f'assert fx_to_hex(other_key.binding.bytes) == {q(e["binding_other_key_hex"])}',
            'assert env10.id == "fixture"',
            f'assert {P}.MobileEnvironment.heap_bytes(env10) == {len("fixture") + len("http://mock.test/v2") + len("mock.test")}',
        ]
    if kind == "10d.environment_bound":
        return ENV + [
            f'let bound = {P}.mobile_environment_bind_bytes(env10, [1, 2, 3])',
            f'assert {P}.environment_bound_bytes_get(bound, env10)? == [1, 2, 3]',
            f'let changed = {P}.mobile_environment_new("fixture", {P}.registration_endpoint_for_test_http("http://mock.test/v2")?, {P}.tcp_endpoint_new("mock.test", 4444)?, {P}.mobile_trust_new(fx_fill32(1), fx_fill32(2))?)?',
            f'assert {outcome(f"{P}.environment_bound_bytes_get(bound, changed)", "MobileConfigurationError")} == "EnvironmentMismatch"',
            f'assert {outcome(f"{P}.environment_binding_check(env10.binding, changed)", "MobileConfigurationError")} == "EnvironmentMismatch"',
            f'assert {outcome(f"{P}.environment_binding_check(env10.binding, env10)", "MobileConfigurationError")} == "ok"',
        ]
    if kind == "10d.environment_id":
        id_, ok = fx["environment_ids"][case]
        expr = (f'{P}.mobile_environment_new({q(id_)}, '
                f'{P}.registration_endpoint_new("https://registration.test/v2")?, '
                f'{P}.tcp_endpoint_new("mock.test", 443)?, '
                f'{P}.mobile_trust_new(fx_fill32(1), fx_fill32(2))?)')
        want = "ok" if ok else "InvalidEnvironment"
        return [f'assert {outcome(expr, "MobileConfigurationError")} == {q(want)}']
    if kind == "10d.registration_identity":
        return [
            f'let identity = {P}.registration_identity_from_public_keys(fx_fill32(3), fx_fill32(4))',
            f'assert fx_to_hex(identity.bytes) == {q(fx["registration_identity_hex"])}',
            f'assert {P}.registration_identity_eq(identity, identity)',
            f'assert {P}.registration_identity_eq(identity, {P}.registration_identity_from_public_keys(fx_fill32(5), fx_fill32(4))) == false',
        ]
    if kind == "10d.operation":
        code = fx["operations"][case]
        return [f'assert {P}.RegistrationOperation.code({P}.RegistrationOperation.{code}) == {q(code)}']
    if kind == "10d.consent":
        code, serde = fx["consent"][case]
        return [
            f'assert {P}.RegistrationConsentRequirement.serde_name({P}.RegistrationConsentRequirement.{code}) == {q(serde)}',
            f'assert {P}.registration_consent_parse_serde({q(serde)}) == Option.Some({P}.RegistrationConsentRequirement.{code})',
            f'assert {P}.registration_consent_parse_serde("bogus").is_none()',
        ]
    if kind == "10d.policy":
        return [
            f'assert {outcome(f"{P}.registration_policy_new(0, 100)", "RegistrationError")} == "InvalidPolicy"',
            f'assert {outcome(f"{P}.registration_policy_new(3, 0)", "RegistrationError")} == "InvalidPolicy"',
            f'let policy = {P}.registration_policy_new(3, 100)?',
            'assert policy.max_attempts == 3',
            'assert policy.request_timeout_ms == 100',
        ]
    if kind == "10d.registration_error":
        code, msg = fx["registration_errors"][case]
        return [f'assert {P}.RegistrationError.code({P}.RegistrationError.{code}) == {q(code)}',
                f'assert {P}.RegistrationError.message({P}.RegistrationError.{code}) == {q(msg)}']
    if kind == "10d.allows":
        stage_code, op, allowed = fx["allows"][case]
        if stage_code == "AwaitingConsent":
            stage_expr = f'{P}.RegistrationStage.AwaitingConsent({P}.RegistrationConsentRequirement.DateOfBirth)'
        else:
            stage_expr = f'{P}.RegistrationStage.{stage_code}'
        return [f'assert {P}.registration_allows({stage_expr}, {P}.RegistrationOperation.{op}) == {b(allowed)}',
                f'assert {P}.registration_allows({P}.RegistrationStage.AwaitingConsent({P}.RegistrationConsentRequirement.ParentOrGuardian), {P}.RegistrationOperation.SubmitConsent) == false']
    if kind == "10d.workflow":
        return workflow_scenario(fx, case)
    if kind == "10d.session_error":
        code, msg = fx["session_errors"][case]
        return [f'assert {P}.MobileSessionError.code({P}.MobileSessionError.{code}) == {q(code)}',
                f'assert {P}.MobileSessionError.message({P}.MobileSessionError.{code}) == {q(msg)}',
                f'assert {P}.MobileSessionError.message({P}.MobileSessionError.InvalidProfile("device")) == "invalid mobile profile field: device"',
                f'assert {P}.MobileSessionError.message({P}.MobileSessionError.InvalidCertificate("signature")) == "invalid mobile certificate: signature"']
    if kind == "10d.platform":
        code, proto, companion = fx["platforms"][case]
        return [f'assert {P}.MobilePlatform.protobuf_name({P}.MobilePlatform.{code}) == {q(proto)}',
                f'assert {P}.MobilePlatform.companion_platform_name({P}.MobilePlatform.{code}) == {q(companion)}']
    if kind == "10d.app_version":
        text, components = fx["app_versions"][case]
        if components is None:
            return [f'assert {outcome(f"{P}.mobile_app_version_parse({q(text)})", "MobileSessionError")} == "InvalidVersion"']
        display = ".".join(str(c) for c in components)
        return [f'let version = {P}.mobile_app_version_parse({q(text)})?',
                f'assert version.components == [{", ".join(str(c) for c in components)}]',
                f'assert {P}.MobileAppVersion.display(version) == {q(display)}',
                f'assert {P}.MobileAppVersion.heap_bytes(version) == {4 * len(components)}']
    if kind == "10d.device_profile":
        return device_profile_lines()
    if kind == "10d.companion_binding":
        return [
            device_literal("device", phone_id="phone-id"),
            f'let profile = {P}.mobile_login_profile_new({P}.MobilePlatform.Android, {P}.mobile_app_version_parse("2.24.1")?, device)?',
            f'assert fx_to_hex({P}.companion_installation_binding(profile)) == {q(fx["companion_binding_hex"])}',
        ]
    if kind == "10d.login_options":
        return [
            f'let opts = {P}.mobile_login_options_default()',
            f'assert {outcome(f"{P}.mobile_login_options_validate(opts)", "MobileSessionError")} == "ok"',
            f'let bad = {P}.mobile_login_options_default()',
            'bad.push_name = Option.Some("  ")',
            f'assert {outcome_msg(f"{P}.mobile_login_options_validate(bad)", "MobileSessionError")} == "invalid mobile profile field: push_name"',
            f'let moved = {P}.mobile_login_options_with_session_id(opts, Option.Some(7))',
            'assert moved.session_id == Option.Some(7)',
            f'let moved2 = {P}.mobile_login_options_with_connect_attempt_count(moved, Option.Some(2))',
            'assert moved2.connect_attempt_count == Option.Some(2)',
            f'let moved3 = {P}.mobile_login_options_with_login_counter(moved2, Option.None)',
            'assert moved3.login_counter.is_none()',
            f'assert {outcome(f"{P}.mobile_login_username_device_check(0, opts)", "MobileSessionError")} == "InvalidUsername"',
            f'let dev_opts = {P}.mobile_login_options_default()',
            'dev_opts.device = Option.Some(3)',
            f'assert {outcome(f"{P}.mobile_login_username_device_check(15550000001, dev_opts)", "MobileSessionError")} == "InvalidDevice"',
            f'assert {outcome(f"{P}.mobile_login_username_device_check(15550000001, opts)", "MobileSessionError")} == "ok"',
        ]
    if kind == "10d.prologue_trust_expiry":
        return [
            f'let prologue = {P}.mobile_noise_prologue_new(3)',
            'assert prologue.bytes == [87, 65, 5, 3]',
            f'assert {outcome(f"{P}.mobile_noise_trust_new(fx_fill32(0))", "MobileSessionError")} == "InvalidTrust"',
            f'let trust = {P}.mobile_noise_trust_new(fx_fill32(9))?',
            f'assert {outcome_msg(f"{P}.mobile_certificate_expiry_check(trust, Option.None, 100)", "MobileSessionError")} == "invalid mobile certificate: missing expiration"',
            f'let lax = {P}.mobile_noise_trust_with_policy(trust, {P}.MobileCertificateExpiryPolicy.IfPresent)',
            f'assert {outcome(f"{P}.mobile_certificate_expiry_check(lax, Option.None, 100)", "MobileSessionError")} == "ok"',
            f'assert {outcome(f"{P}.mobile_certificate_expiry_check(trust, Option.Some(100), 100)", "MobileSessionError")} == "ExpiredCertificate"',
            f'assert {outcome(f"{P}.mobile_certificate_expiry_check(trust, Option.Some(99), 100)", "MobileSessionError")} == "ExpiredCertificate"',
            f'assert {outcome(f"{P}.mobile_certificate_expiry_check(trust, Option.Some(101), 100)", "MobileSessionError")} == "ok"',
        ]
    if kind == "10d.stored_platform":
        code, serde = fx["stored_platforms"][case]
        return [f'assert {P}.StoredMobilePlatform.serde_name({P}.StoredMobilePlatform.{code}) == {q(serde)}',
                f'assert {P}.stored_mobile_platform_parse_serde({q(serde)}) == Option.Some({P}.StoredMobilePlatform.{code})',
                f'assert {P}.stored_mobile_platform({P}.MobilePlatform.{code}) == {P}.StoredMobilePlatform.{code}']
    if kind == "10d.stored_role":
        code, serde = fx["stored_roles"][case]
        return [f'assert {P}.StoredMobileRole.serde_name({P}.StoredMobileRole.{code}) == {q(serde)}',
                f'assert {P}.stored_mobile_role_parse_serde({q(serde)}) == Option.Some({P}.StoredMobileRole.{code})']
    if kind == "10d.session_binding":
        return session_binding_lines()
    if kind == "10d.primary_pn":
        jid, ok = fx["primary_pn"][case]
        want = "ok" if ok else "Validation"
        return [f'let pn = {P}.parse_jid({q(jid)})?',
                f'assert {outcome(f"{P}.validate_mobile_primary_pn(pn)", "StoreError")} == {q(want)}']
    if kind == "10d.companion_pn":
        jid, ok = fx["companion_pn"][case]
        want = "ok" if ok else "Validation"
        return [f'let pn = {P}.parse_jid({q(jid)})?',
                f'assert {outcome(f"{P}.validate_mobile_companion_pn(pn)", "StoreError")} == {q(want)}']
    if kind == "10d.history_error":
        code, msg = fx["history_errors"][case]
        payload = {"DecompressionError": '"io-x"', "ProtobufDecodeError": '"pb-x"',
                   "MalformedProtobuf": '"bad-x"'}.get(code)
        expr = f'{P}.HistorySyncError.{code}({payload})' if payload else f'{P}.HistorySyncError.{code}'
        return [f'assert {P}.HistorySyncError.code({expr}) == {q(code)}',
                f'assert {P}.HistorySyncError.message({expr}) == {q(msg)}']
    if kind == "10d.history_constants":
        return [
            f'assert {P}.HISTORY_SYNC_MAX_DECOMPRESSED == 67108864',
            f'assert {P}.SECRET_INLINE_CAP == 32',
            f'assert {P}.TC_TOKEN_INLINE == 32',
            f'let result = {P}.history_sync_result_empty()',
            'assert result.own_pushname.is_none()',
            'assert result.conversations_processed == 0',
            'assert result.lid_mappings.len() == 0',
            'assert result.decompressed_size == 0',
        ]
    if kind == "10d.lid_dedupe":
        c = fx["lid_dedupe"][case]
        def lit(m):
            return (f'{P}.HistoryLidMapping {{ phone_number: {q(m["phone_number"])}, '
                    f'lid: {q(m["lid"])}, source: {P}.HistoryLidMappingSource.{m["source"]} }}')
        lines = [f'let deduped = {P}.dedupe_lid_mappings([{", ".join(lit(m) for m in c["input"])}])',
                 f'assert deduped.len() == {len(c["expected"])}']
        for i, m in enumerate(c["expected"]):
            lines += [f'assert deduped[{i}].phone_number == {q(m["phone_number"])}',
                      f'assert deduped[{i}].lid == {q(m["lid"])}',
                      f'assert deduped[{i}].source == {P}.HistoryLidMappingSource.{m["source"]}']
        return lines
    if kind == "10d.secret_bytes":
        return [
            f'let inline = {P}.secret_bytes_from([1, 2, 3])',
            f'assert {P}.secret_bytes_is_inline(inline)',
            f'assert {P}.secret_bytes_len(inline) == 3',
            f'assert {P}.secret_bytes_as_slice(inline) == [1, 2, 3]',
            f'assert {P}.secret_bytes_debug(inline) == "SecretBytes([1, 2, 3])"',
            'let big: Vec<u8> = []',
            'for i in 0..33 { big.push(7) }',
            f'let heap = {P}.secret_bytes_from(big)',
            f'assert {P}.secret_bytes_is_inline(heap) == false',
            f'assert {P}.secret_bytes_len(heap) == 33',
            'let exact: Vec<u8> = []',
            'for i in 0..32 { exact.push(7) }',
            f'assert {P}.secret_bytes_is_inline({P}.secret_bytes_from(exact))',
            f'assert {P}.secret_bytes_eq(inline, {P}.secret_bytes_from([1, 2, 3]))',
            f'assert {P}.secret_bytes_eq(inline, heap) == false',
        ]
    if kind == "10d.history_records":
        return [
            f'let record_ref = {P}.HistoryMsgSecretRecordRef {{ conversation_index: 2, chat_id: "15550000001@s.whatsapp.net", from_me: true, key_participant: Option.None, web_msg_participant: Option.Some("15550000002@s.whatsapp.net"), msg_id: "ABC123", secret: [9, 9], timestamp: Option.Some(1700000000), is_poll_or_event: false, is_bot_invocation: true }}',
            f'let record = {P}.history_msg_secret_record_ref_to_owned(record_ref)',
            'assert record.chat_id == "15550000001@s.whatsapp.net"',
            'assert record.from_me',
            f'assert {P}.secret_bytes_as_slice(record.secret) == [9, 9]',
            'assert record.timestamp == Option.Some(1700000000)',
            'assert record.is_bot_invocation',
            f'let candidate = {P}.TcTokenCandidate {{ id: "15550000001@s.whatsapp.net", tc_token: [1, 2, 3], tc_token_timestamp: 1700000000, tc_token_sender_timestamp: Option.None }}',
            'assert candidate.tc_token == [1, 2, 3]',
            'assert candidate.tc_token_sender_timestamp.is_none()',
        ]
    if kind == "10d.pushname_id":
        id_, own, ok = fx["pushname_ids"][case]
        return [f'assert {P}.history_pushname_id_is({q(id_)}, {q(own)}) == {b(ok)}']
    if kind == "10d.pushname_sentinel":
        return [
            f'assert {P}.HISTORY_PUSHNAME_ABSENT_SENTINEL == "-"',
            f'assert fx_opt_str({P}.history_own_pushname(Option.Some("-"))) == "<none>"',
            f'assert fx_opt_str({P}.history_own_pushname(Option.Some("Synthetic"))) == "Synthetic"',
            f'assert fx_opt_str({P}.history_own_pushname(Option.None)) == "<none>"',
            f'assert fx_opt_str({P}.history_own_pushname(Option.Some("--"))) == "--"',
        ]
    if kind == "10d.visitor_effect":
        return [
            f'let cell = {P}.history_visitor_counter()',
            f'let record_ref = {P}.HistoryMsgSecretRecordRef {{ conversation_index: 0, chat_id: "15550000001@s.whatsapp.net", from_me: false, key_participant: Option.None, web_msg_participant: Option.None, msg_id: "M1", secret: [1], timestamp: Option.None, is_poll_or_event: false, is_bot_invocation: false }}',
            f'provide {{ {P}.HistoryMsgSecretVisitor.Counting(cell) }} {{',
            f'    assert {P}.history_visit_record(record_ref) == 1',
            f'    assert {P}.history_visit_record(record_ref) == 1',
            f'    assert {P}.history_visitor_retained_item_size().is_none()',
            f'    assert {P}.history_visitor_count() == 2',
            '}',
        ]
    if kind == "10d.history_admission":
        return [
            f'assert {P}.history_recovery_stopped({P}.HistoryRecovery.Session, true, false)',
            f'assert {P}.history_recovery_stopped({P}.HistoryRecovery.Session, false, true) == false',
            f'assert {P}.history_recovery_stopped({P}.HistoryRecovery.Durable, false, true)',
            f'assert {P}.history_recovery_stopped({P}.HistoryRecovery.Durable, true, false) == false',
            f'assert {P}.history_admission_decide(true, false) == {P}.HistoryAdmission.RejectAndAcknowledge',
            f'assert {P}.history_admission_decide(false, true) == {P}.HistoryAdmission.RejectAndAcknowledge',
            f'assert {P}.history_admission_decide(false, false) == {P}.HistoryAdmission.Process',
            f'let durable = {P}.history_publication_new({P}.HistoryRecovery.Durable, false)',
            f'assert {P}.history_publication_receipt_at(durable, {P}.HistoryReceiptPoint.Parsed)',
            f'let captured = {P}.history_publication_new({P}.HistoryRecovery.Session, true)',
            f'assert {P}.history_publication_receipt_at(captured, {P}.HistoryReceiptPoint.Captured)',
            f'let early = {P}.history_publication_new({P}.HistoryRecovery.Session, false)',
            f'assert {P}.history_publication_receipt_at(early, {P}.HistoryReceiptPoint.BeforePayload)',
            f'assert {P}.history_publication_stopped(durable, true, false) == false',
        ]
    if kind == "10d.history_activity":
        return [
            f'let act = {P}.history_activity_default()',
            f'let started = {P}.history_activity_begin(act, 100)',
            'act = started.0',
            'let gen = started.1',
            'assert act.snapshot.tasks == 1',
            'assert act.snapshot.payload_bytes == 100',
            f'let started2 = {P}.history_activity_begin(act, 50)',
            'act = started2.0',
            'assert act.snapshot.tasks_peak == 2',
            'assert act.snapshot.payload_bytes_peak == 150',
            f'act = {P}.history_activity_resize(act, gen, 50, 10)',
            'assert act.snapshot.payload_bytes == 110',
            'assert act.snapshot.payload_bytes_peak == 150',
            f'let released = {P}.history_activity_release(act, gen, 10)',
            'act = released.0',
            'assert released.1 == false',
            'assert act.snapshot.tasks == 1',
            f'act = {P}.history_activity_reset(act)',
            'assert act.snapshot.tasks == 0',
            'assert act.snapshot.tasks_peak == 2',
            'assert act.snapshot.payload_bytes == 0',
            f'let stale = {P}.history_activity_release(act, gen, 100)',
            'assert stale.1 == false',
            'assert stale.0.snapshot.tasks == 0',
        ]
    if kind == "10d.media_type":
        c = fx["media_types"][case]
        v = f'{P}.MediaType.{c["variant"]}'
        return [f'assert {P}.MediaType.app_info({v}) == {q(c["app_info"])}',
                f'assert {P}.MediaType.mms_type({v}) == {q(c["mms_type"])}',
                f'assert {P}.MediaType.upload_path({v}) == {q(c["upload_path"])}',
                f'assert {P}.MediaType.is_encrypted({v}) == {b(c["encrypted"])}',
                f'assert {P}.media_type_uses_sidecar({v}) == {b(c["sidecar"])}',
                f'assert {P}.MediaType.code({v}) == {q(c["variant"])}']
    if kind == "10d.preparation_error":
        code, msg = fx["preparation_errors"][case]
        return [f'assert {P}.DownloadPreparationError.code({P}.DownloadPreparationError.{code}) == {q(code)}',
                f'assert {P}.DownloadPreparationError.message({P}.DownloadPreparationError.{code}) == {q(msg)}',
                f'assert {P}.download_preparation_error_debug({P}.DownloadPreparationError.{code}) == {q(msg)}']
    if kind == "10d.decryption_error":
        code, msg = fx["decryption_errors"][case]
        return [f'assert {P}.MediaDecryptionError.code({P}.MediaDecryptionError.{code}) == {q(code)}',
                f'assert {P}.MediaDecryptionError.message({P}.MediaDecryptionError.{code}) == {q(msg)}',
                f'assert {P}.MediaDecryptionError.message({P}.MediaDecryptionError.HkdfExpand("x")) == "HKDF expand failed: x"',
                f'assert {P}.MediaDecryptionError.message({P}.MediaDecryptionError.PlaintextChecksumMismatch("aa", "bb")) == "SHA-256 mismatch for plaintext media: expected aa, got bb"']
    if kind == "10d.media_decryption_mode":
        return [
            f'let enc = {P}.MediaDecryption.Encrypted([1, 2, 3], {P}.MediaType.Image)',
            f'assert {P}.media_decryption_is_encrypted(enc)',
            f'assert {P}.media_decryption_debug(enc) == "Encrypted {{ media_key: \\"<redacted>\\", media_type: Image }}"',
            f'let plain = {P}.MediaDecryption.Plaintext([4, 5])',
            f'assert {P}.media_decryption_is_encrypted(plain) == false',
            f'assert {P}.downloadable_is_encrypted({P}.MediaType.MusicArtwork, false)',
            f'assert {P}.downloadable_is_encrypted({P}.MediaType.NewsletterMusicArtwork, true) == false',
            f'assert {P}.downloadable_is_encrypted({P}.MediaType.Image, true)',
            f'assert {P}.downloadable_is_encrypted({P}.MediaType.Image, false) == false',
            f'assert {P}.MobileMediaHttpProfileError.message({P}.MobileMediaHttpProfileError.InvalidOrigin) == "invalid mobile media Origin"',
        ]
    if kind == "10d.media_route":
        return [
            f'assert {P}.default_media_hosts() == ["mmg.whatsapp.net", "mmg-fallback.whatsapp.net"]',
            f'let route = {P}.media_route_default_hosts()',
            f'assert {P}.media_route_hostnames(route) == ["mmg.whatsapp.net", "mmg-fallback.whatsapp.net"]',
            f'let custom = {P}.media_route_new([{P}.media_host_new("cdn.example.test")])',
            f'assert {P}.media_route_hostnames(custom) == ["cdn.example.test"]',
            f'assert {P}.media_route_new([]).hosts.len() == 0',
        ]
    if kind == "10d.encrypted_len":
        n, want = fx["encrypted_len"][case]
        return [f'assert {P}.encrypted_len({n}) == {want}',
                f'assert {P}.MEDIA_MAC_LEN == 10']
    if kind == "10d.encrypted_records":
        return [
            f'let info = {P}.EncryptedMediaInfo {{ media_key: fx_fill32(1), file_sha256: fx_fill32(2), file_enc_sha256: fx_fill32(3), file_length: 1000, streaming_sidecar: Option.None }}',
            'assert info.file_length == 1000',
            'assert info.media_key[0] == 1',
            f'let media = {P}.EncryptedMedia {{ data_to_upload: [1, 2], media_key: fx_fill32(1), file_sha256: fx_fill32(2), file_enc_sha256: fx_fill32(3), streaming_sidecar: Option.Some([9]) }}',
            'assert media.data_to_upload == [1, 2]',
            f'assert {P}.MediaEncryptionError.message({P}.MediaEncryptionError.Crypto("x")) == "cryptographic MAC/hash error: x"',
            f'assert {P}.MediaEncryptionError.message({P}.MediaEncryptionError.KeyDerivation("y")) == "media key derivation error: y"',
            f'assert {P}.MediaEncryptionError.message({P}.MediaEncryptionError.Io("z")) == "I/O error: z"',
        ]
    if kind == "10d.retry_error":
        code, msg = fx["retry_errors"][case]
        return [f'assert {P}.MediaRetryError.code({P}.MediaRetryError.{code}) == {q(code)}',
                f'assert {P}.MediaRetryError.message({P}.MediaRetryError.{code}) == {q(msg)}',
                f'assert {P}.MEDIA_RETRY_HKDF_INFO == "WhatsApp Media Retry Notification"',
                f'assert {P}.MEDIA_RETRY_ENC_IV_SIZE == 12',
                f'assert {P}.MediaRetryError.message({P}.MediaRetryError.StanzaIdMismatch("A", "B")) == "stanza ID mismatch: expected A, got B"']
    if kind == "10d.retry_code":
        code, want = fx["retry_codes"][case]
        return [f'assert {P}.MediaRetryResult.code({P}.media_retry_result_from_error_code({code})) == {q(want)}']
    if kind == "10d.retry_result":
        return [
            f'let ok = {P}.media_retry_result_from_result_type("SUCCESS", Option.Some("/media/x.enc"), Option.Some([5, 6]))?',
            f'assert {P}.MediaRetryResult.code(ok) == "Success"',
            f'assert {P}.media_retry_result_debug(ok) == "Success {{ direct_path: \\"/media/x.enc\\", message_secret: Some(\\"[REDACTED]\\") }}"',
            f'assert {outcome(f"{P}.media_retry_result_from_result_type({q(chr(83)+chr(85)+chr(67)+chr(67)+chr(69)+chr(83)+chr(83))}, Option.None, Option.None)", "MediaRetryError")} == "MissingDirectPath"',
            f'assert {P}.MediaRetryResult.code({P}.media_retry_result_from_result_type("NOT_FOUND", Option.None, Option.None)?) == "NotFound"',
            f'assert {P}.MediaRetryResult.code({P}.media_retry_result_from_result_type("DECRYPTION_ERROR", Option.None, Option.None)?) == "DecryptionError"',
            f'assert {P}.MediaRetryResult.code({P}.media_retry_result_from_result_type("GENERAL_ERROR", Option.None, Option.None)?) == "GeneralError"',
            f'assert {P}.MediaRetryResult.code({P}.media_retry_result_from_result_type("WHATEVER", Option.None, Option.None)?) == "GeneralError"',
            f'assert {P}.media_retry_result_debug({P}.MediaRetryResult.NotFound) == "NotFound"',
        ]
    if kind == "10d.retry_stanza_id":
        return [
            f'assert {outcome(f"{P}.media_retry_check_stanza_id({q(chr(77)+chr(83)+chr(71))}, Option.Some({q(chr(77)+chr(83)+chr(71))}))", "MediaRetryError")} == "ok"',
            f'assert {outcome(f"{P}.media_retry_check_stanza_id({q(chr(77)+chr(83)+chr(71))}, Option.None)", "MediaRetryError")} == "MissingStanzaId"',
            f'assert {outcome(f"{P}.media_retry_check_stanza_id({q(chr(77)+chr(83)+chr(71))}, Option.Some({q(chr(79)+chr(84)+chr(72)+chr(69)+chr(82))}))", "MediaRetryError")} == "StanzaIdMismatch"',
        ]
    if kind == "10d.invariant.media_paths":
        lines = []
        for c in fx["media_types"]:
            if c["variant"] == "ProductCatalogImage":
                continue
            lines.append(
                f'assert {P}.MediaType.upload_path({P}.MediaType.{c["variant"]}) '
                f'== "/mms/${{{P}.MediaType.mms_type({P}.MediaType.{c["variant"]})}}"')
        return lines
    if kind == "10d.invariant.workflow_budget":
        return workflow(2) + [
            f'let first = {P}.registration_begin(wf, {P}.RegistrationOperation.RequestCode, 10)?',
            'wf = first.0',
            f'wf = {P}.registration_abandon_unsent(wf, first.1, 11)?',
            'assert wf.checkpoint.attempts == 1',
            f'let second = {P}.registration_begin(wf, {P}.RegistrationOperation.RequestCode, 12)?',
            'wf = second.0',
            'assert second.1.sequence == 2',
            f'wf = {P}.registration_complete(wf, second.1, {P}.RegistrationOutcome.RetryAfter(0), 13)?',
            f'assert {outcome(f"{P}.registration_begin(wf, {P}.RegistrationOperation.RequestCode, 14)", "RegistrationError")} == "AttemptLimit"',
        ]
    raise ValueError(f"unknown 10d check kind {kind}")


def device_literal(name, phone_id="phone-id", manufacturer="Acme",
                   mcc="Option.None", device_type="Option.None"):
    return (
        f'let {name} = {P}.MobileDevice {{ manufacturer: {q(manufacturer)}, '
        f'device: "Pixel", os_version: "14", os_build_number: "B1", '
        f'phone_id: {q(phone_id)}, locale_language: "en", locale_country: "US", '
        f'mcc: {mcc}, mnc: Option.None, device_board: Option.None, '
        f'device_exp_id: Option.None, device_model_type: Option.None, '
        f'release_channel: Option.None, device_type: {device_type}, '
        f'distribution_channel: Option.None }}')


def device_profile_lines():
    long_id = "x" * 257
    return [
        device_literal("device"),
        f'let profile = {P}.mobile_login_profile_new({P}.MobilePlatform.Android, {P}.mobile_app_version_parse("2.24.1")?, device)?',
        'assert profile.platform == ' + P + '.MobilePlatform.Android',
        device_literal("blank", manufacturer="  "),
        f'assert {outcome_msg(f"{P}.mobile_login_profile_new({P}.MobilePlatform.Android, {P}.mobile_app_version_parse({q(chr(50)+chr(46)+chr(50)+chr(52)+chr(46)+chr(49))})?, blank)", "MobileSessionError")} == "invalid mobile profile field: manufacturer"',
        device_literal("bad_mcc", mcc='Option.Some("")'),
        f'assert {outcome_msg(f"{P}.mobile_login_profile_new({P}.MobilePlatform.Ios, {P}.mobile_app_version_parse({q(chr(50)+chr(46)+chr(50)+chr(52)+chr(46)+chr(49))})?, bad_mcc)", "MobileSessionError")} == "invalid mobile profile field: mcc"',
        device_literal("tablet", device_type='Option.Some("TABLET")'),
        f'assert {outcome_msg(f"{P}.mobile_login_profile_new({P}.MobilePlatform.Android, {P}.mobile_app_version_parse({q(chr(50)+chr(46)+chr(50)+chr(52)+chr(46)+chr(49))})?, tablet)", "MobileSessionError")} == "invalid mobile profile field: device_type"',
        device_literal("phone_type", device_type='Option.Some("PHONE")'),
        f'assert {outcome(f"{P}.mobile_login_profile_new({P}.MobilePlatform.Android, {P}.mobile_app_version_parse({q(chr(50)+chr(46)+chr(50)+chr(52)+chr(46)+chr(49))})?, phone_type)", "MobileSessionError")} == "ok"',
        device_literal("long_id", phone_id=long_id),
        f'assert {outcome_msg(f"{P}.mobile_login_profile_new({P}.MobilePlatform.Android, {P}.mobile_app_version_parse({q(chr(50)+chr(46)+chr(50)+chr(52)+chr(46)+chr(49))})?, long_id)", "MobileSessionError")} == "invalid mobile profile field: phone_id"',
    ]


def session_binding_lines():
    return [
        f'let primary = {P}.mobile_session_binding_new(fx_fill32(1), fx_fill32(2), {P}.StoredMobilePlatform.Android, [1], Option.None)?',
        'assert primary.schema_version == 1',
        f'assert primary.role == {P}.StoredMobileRole.Primary',
        f'assert {P}.mobile_session_binding_debug(primary) == "MobileSessionBinding {{ schema_version: 1, platform: Android, role: Primary, .. }}"',
        f'let companion = {P}.mobile_session_binding_companion(fx_fill32(1), fx_fill32(2), {P}.StoredMobilePlatform.Ios, fx_fill32(3))?',
        f'assert companion.role == {P}.StoredMobileRole.Companion',
        f'assert {outcome(f"{P}.mobile_session_binding_companion(fx_fill32(1), fx_fill32(2), {P}.StoredMobilePlatform.Ios, fx_fill32(0))", "StoreError")} == "Validation"',
        'let polluted = primary',
        'polluted.companion_installation = Option.Some(fx_fill32(3))',
        f'assert {outcome_msg(f"{P}.mobile_session_binding_validate(polluted)", "StoreError")} == "data validation failed: primary binding contains companion state"',
        'let polluted2 = companion',
        'polluted2.registration_context = [1]',
        f'assert {outcome_msg(f"{P}.mobile_session_binding_validate(polluted2)", "StoreError")} == "data validation failed: companion binding contains primary state"',
        'let bad_schema = primary',
        'bad_schema.schema_version = 2',
        f'assert {outcome_msg(f"{P}.mobile_session_binding_validate(bad_schema)", "StoreError")} == "data validation failed: invalid mobile session binding"',
        'let empty_checkpoint = primary',
        'empty_checkpoint.registration_checkpoint = Option.Some([])',
        f'assert {outcome(f"{P}.mobile_session_binding_validate(empty_checkpoint)", "StoreError")} == "Validation"',
        'let big: Vec<u8> = []',
        'for i in 0..65537 { big.push(1) }',
        f'assert {outcome(f"{P}.mobile_session_binding_new(fx_fill32(1), fx_fill32(2), {P}.StoredMobilePlatform.Android, big, Option.None)", "StoreError")} == "Validation"',
        f'assert {P}.MAX_BINDING_FIELD_BYTES == 65536',
    ]


def workflow_scenario(fx, name):
    if name == "happy":
        return workflow(4) + [
            f'assert {stage()} == "Ready"',
            f'let first = {P}.registration_begin(wf, {P}.RegistrationOperation.RequestCode, 10)?',
            'wf = first.0',
            'assert first.1.sequence == 1',
            f'assert fx_to_hex(first.1.context) == {q(fx["attempt_context_hex"])}',
            f'assert {stage()} == "InFlight"',
            f'wf = {P}.registration_complete(wf, first.1, {P}.RegistrationOutcome.NeedsCode, 12)?',
            f'assert {stage()} == "AwaitingCode"',
            f'let second = {P}.registration_begin(wf, {P}.RegistrationOperation.SubmitCode, 13)?',
            'wf = second.0',
            'assert second.1.sequence == 2',
            f'wf = {P}.registration_complete(wf, second.1, {P}.RegistrationOutcome.Verified, 14)?',
            f'assert {stage()} == "Verified"',
            f'let commit = match {P}.registration_pending_persistence(wf) {{ Option.Some(v) => v, Option.None => {P}.RegistrationCommitToken {{ attempt: first.1, checkpoint_time_ms: 0 }} }}',
            'assert commit.checkpoint_time_ms == 14',
            'assert commit.attempt.sequence == 2',
            f'let wrong = {P}.RegistrationCommitToken {{ attempt: commit.attempt.clone(), checkpoint_time_ms: 13 }}',
            f'assert {outcome(f"{P}.registration_confirm_persisted(wf, wrong)", "RegistrationError")} == "StaleCompletion"',
            f'wf = {P}.registration_confirm_persisted(wf, commit)?',
            f'assert {stage()} == "Registered"',
            f'assert {P}.registration_pending_persistence(wf).is_none()',
        ]
    if name == "retry_cooldown":
        return workflow(2) + [
            f'let first = {P}.registration_begin(wf, {P}.RegistrationOperation.CheckAccount, 0)?',
            'wf = first.0',
            f'wf = {P}.registration_complete(wf, first.1, {P}.RegistrationOutcome.RetryAfter(500), 10)?',
            f'assert {stage()} == "Ready"',
            'assert wf.checkpoint.retry_not_before_ms == 510',
            f'assert {outcome(f"{P}.registration_begin(wf, {P}.RegistrationOperation.CheckAccount, 509)", "RegistrationError")} == "Cooldown"',
            f'let second = {P}.registration_begin(wf, {P}.RegistrationOperation.CheckAccount, 510)?',
            'wf = second.0',
            f'wf = {P}.registration_complete(wf, second.1, {P}.RegistrationOutcome.Ready, 511)?',
            'assert wf.checkpoint.retry_not_before_ms == 0',
        ]
    if name == "attempt_limit":
        return workflow(1) + [
            f'let first = {P}.registration_begin(wf, {P}.RegistrationOperation.RequestCode, 10)?',
            'wf = first.0',
            f'wf = {P}.registration_complete(wf, first.1, {P}.RegistrationOutcome.Ready, 11)?',
            f'assert {outcome(f"{P}.registration_begin(wf, {P}.RegistrationOperation.SubmitCode, 12)", "RegistrationError")} == "InvalidTransition"',
            f'assert {outcome(f"{P}.registration_begin(wf, {P}.RegistrationOperation.RequestCode, 12)", "RegistrationError")} == "AttemptLimit"',
        ]
    if name == "expire_unknown":
        return workflow(4) + [
            f'let first = {P}.registration_begin(wf, {P}.RegistrationOperation.RequestCode, 10)?',
            'wf = first.0',
            f'let early = {P}.registration_expire(wf, 109)?',
            'wf = early.0',
            'assert early.1 == false',
            f'assert {stage()} == "InFlight"',
            f'let due = {P}.registration_expire(wf, 110)?',
            'wf = due.0',
            'assert due.1',
            f'assert {stage()} == "OutcomeUnknown"',
            f'assert {outcome(f"{P}.registration_begin(wf, {P}.RegistrationOperation.RequestCode, 111)", "RegistrationError")} == "InvalidTransition"',
            f'wf = {P}.registration_complete(wf, first.1, {P}.RegistrationOutcome.NeedsCode, 115)?',
            f'assert {stage()} == "AwaitingCode"',
        ]
    if name == "abandon":
        return workflow(2) + [
            f'let first = {P}.registration_begin(wf, {P}.RegistrationOperation.RequestCode, 10)?',
            'wf = first.0',
            f'wf = {P}.registration_abandon_unsent(wf, first.1, 11)?',
            f'assert {stage()} == "Ready"',
            'assert wf.checkpoint.attempts == 1',
            f'let second = {P}.registration_begin(wf, {P}.RegistrationOperation.RequestCode, 12)?',
            'wf = second.0',
            f'assert {outcome(f"{P}.registration_abandon_unsent(wf, first.1, 13)", "RegistrationError")} == "StaleCompletion"',
            f'wf = {P}.registration_delivery_uncertain(wf, second.1)?',
            f'assert {outcome(f"{P}.registration_abandon_unsent(wf, second.1, 14)", "RegistrationError")} == "InvalidTransition"',
        ]
    if name == "external_code":
        return workflow(1) + [
            f'wf = {P}.registration_await_external_code(wf, 10)?',
            f'assert {stage()} == "AwaitingCode"',
            'assert wf.checkpoint.attempts == 0',
            f'let first = {P}.registration_begin(wf, {P}.RegistrationOperation.SubmitCode, 11)?',
            'wf = first.0',
            f'assert {outcome(f"{P}.registration_await_external_code(wf, 12)", "RegistrationError")} == "InvalidTransition"',
            f'wf = {P}.registration_complete(wf, first.1, {P}.RegistrationOutcome.Verified, 12)?',
            f'assert {stage()} == "Verified"',
        ] + workflow(3, name="wf2") + [
            f'let a = {P}.registration_begin(wf2, {P}.RegistrationOperation.CheckAccount, 10)?',
            'wf2 = a.0',
            f'wf2 = {P}.registration_complete(wf2, a.1, {P}.RegistrationOutcome.RetryAfter(10), 12)?',
            f'assert {outcome(f"{P}.registration_await_external_code(wf2, 21)", "RegistrationError")} == "Cooldown"',
            f'wf2 = {P}.registration_await_external_code(wf2, 22)?',
            f'assert {stage("wf2")} == "AwaitingCode"',
        ]
    if name == "consent_flow":
        return workflow(4) + [
            f'let first = {P}.registration_begin(wf, {P}.RegistrationOperation.RequestCode, 10)?',
            'wf = first.0',
            f'wf = {P}.registration_complete(wf, first.1, {P}.RegistrationOutcome.NeedsConsent({P}.RegistrationConsentRequirement.DateOfBirth, 50), 12)?',
            f'assert {stage()} == "AwaitingConsent"',
            'assert wf.checkpoint.retry_not_before_ms == 62',
            f'assert {outcome(f"{P}.registration_begin(wf, {P}.RegistrationOperation.SubmitConsent, 61)", "RegistrationError")} == "Cooldown"',
            f'let second = {P}.registration_begin(wf, {P}.RegistrationOperation.SubmitConsent, 62)?',
            'wf = second.0',
            f'wf = {P}.registration_complete(wf, second.1, {P}.RegistrationOutcome.Verified, 63)?',
            f'assert {stage()} == "Verified"',
        ] + workflow(4, name="wf2") + [
            f'let a = {P}.registration_begin(wf2, {P}.RegistrationOperation.RequestCode, 10)?',
            'wf2 = a.0',
            f'wf2 = {P}.registration_complete(wf2, a.1, {P}.RegistrationOutcome.NeedsConsent({P}.RegistrationConsentRequirement.ParentOrGuardian, 0), 12)?',
            f'assert {outcome(f"{P}.registration_begin(wf2, {P}.RegistrationOperation.SubmitConsent, 13)", "RegistrationError")} == "InvalidTransition"',
        ]
    if name == "restore_inflight":
        return workflow(4) + [
            f'let first = {P}.registration_begin(wf, {P}.RegistrationOperation.RequestCode, 10)?',
            'wf = first.0',
            f'let restored = {P}.registration_workflow_restore(wf.checkpoint, env10.binding, id10)?',
            f'assert {stage("restored")} == "OutcomeUnknown"',
            'assert restored.checkpoint.attempts == 1',
            f'assert {outcome(f"{P}.registration_begin(restored, {P}.RegistrationOperation.RequestCode, 120)", "RegistrationError")} == "InvalidTransition"',
            f'let done = {P}.registration_complete(restored, first.1, {P}.RegistrationOutcome.NeedsCode, 121)?',
            f'assert {stage("done")} == "AwaitingCode"',
            f'let other_env = {P}.mobile_environment_new("other-test", {P}.registration_endpoint_new("https://other-register.test/v2")?, {P}.tcp_endpoint_new("other-stream.test", 443)?, {P}.mobile_trust_new(fx_fill32(1), fx_fill32(2))?)?',
            f'assert {outcome(f"{P}.registration_workflow_restore(wf.checkpoint, other_env.binding, id10)", "RegistrationError")} == "EnvironmentMismatch"',
            f'let other_id = {P}.registration_identity_from_public_keys(fx_fill32(5), fx_fill32(4))',
            f'assert {outcome(f"{P}.registration_workflow_restore(wf.checkpoint, env10.binding, other_id)", "RegistrationError")} == "IdentityMismatch"',
        ]
    if name == "restore_invalid":
        lines = workflow(2) + [
            f'let first = {P}.registration_begin(wf, {P}.RegistrationOperation.RequestCode, 10)?',
            'wf = first.0',
        ]
        mutations = [
            ("cp_schema", "cp_schema.schema_version = 1"),
            ("cp_attempts", "cp_attempts.attempts = 3"),
            ("cp_retry", f"cp_retry.retry_stage = {P}.RegistrationStage.Verified"),
            ("cp_deadline", "cp_deadline.last_time_ms = 110"),
            ("cp_policy", f"cp_policy.policy = {P}.RegistrationPolicy {{ max_attempts: 0, request_timeout_ms: 100 }}"),
        ]
        for var, mutation in mutations:
            lines += [f'let {var} = wf.checkpoint', mutation,
                      f'assert {outcome(f"{P}.registration_workflow_restore({var}, env10.binding, id10)", "RegistrationError")} == "InvalidCheckpoint"']
        lines += [
            f'let fresh = {P}.registration_workflow_new(env10.binding, id10, {P}.registration_run_id_from_bytes(fx_fill32(7)), {P}.registration_policy_new(2, 100)?)',
            'let cp_stage = fresh.checkpoint',
            f'cp_stage.stage = {P}.RegistrationStage.Verified',
            'cp_stage.retry_stage = cp_stage.stage.clone()',
            f'assert {outcome(f"{P}.registration_workflow_restore(cp_stage, env10.binding, id10)", "RegistrationError")} == "InvalidCheckpoint"',
            'let cp_token = wf.checkpoint',
            f'cp_token.stage = {P}.RegistrationStage.OutcomeUnknown({P}.AttemptToken {{ sequence: 9, context: first.1.context }}, {P}.RegistrationOperation.RequestCode)',
            f'assert {outcome(f"{P}.registration_workflow_restore(cp_token, env10.binding, id10)", "RegistrationError")} == "InvalidCheckpoint"',
        ]
        return lines
    if name == "stale_and_clock":
        return workflow(4) + [
            f'let first = {P}.registration_begin(wf, {P}.RegistrationOperation.RequestCode, 10)?',
            'wf = first.0',
            f'let wrong = {P}.AttemptToken {{ sequence: 99, context: first.1.context }}',
            f'assert {outcome(f"{P}.registration_complete(wf, wrong, {P}.RegistrationOutcome.Ready, 11)", "RegistrationError")} == "StaleCompletion"',
            f'assert {outcome(f"{P}.registration_complete(wf, first.1, {P}.RegistrationOutcome.Ready, 9)", "RegistrationError")} == "ClockMovedBackwards"',
            f'assert {outcome(f"{P}.registration_begin(wf, {P}.RegistrationOperation.RequestCode, 9)", "RegistrationError")} == "ClockMovedBackwards"',
            f'assert {outcome(f"{P}.registration_delivery_uncertain(wf, wrong)", "RegistrationError")} == "StaleCompletion"',
            f'assert {stage()} == "InFlight"',
        ]
    if name == "overflow":
        return workflow(2, timeout=18446744073709551615) + [
            f'assert {outcome(f"{P}.registration_begin(wf, {P}.RegistrationOperation.RequestCode, 10)", "RegistrationError")} == "TimestampOverflow"',
            'assert wf.checkpoint.attempts == 0',
        ] + workflow(2, name="wf2") + [
            f'let a = {P}.registration_begin(wf2, {P}.RegistrationOperation.RequestCode, 0)?',
            'wf2 = a.0',
            f'assert {outcome(f"{P}.registration_complete(wf2, a.1, {P}.RegistrationOutcome.RetryAfter(18446744073709551615), 10)", "RegistrationError")} == "TimestampOverflow"',
            f'assert {stage("wf2")} == "InFlight"',
        ]
    if name == "pending_consent_token":
        return workflow(4) + [
            f'assert {P}.registration_pending_consent_token(wf).is_none()',
            f'let first = {P}.registration_begin(wf, {P}.RegistrationOperation.RequestCode, 10)?',
            'wf = first.0',
            f'wf = {P}.registration_complete(wf, first.1, {P}.RegistrationOutcome.NeedsConsent({P}.RegistrationConsentRequirement.AppStoreAge, 0), 12)?',
            f'let token = match {P}.registration_pending_consent_token(wf) {{ Option.Some(v) => v, Option.None => first.1 }}',
            'assert token.sequence == 1',
            f'assert fx_to_hex(token.context) == {q(fx["attempt_context_hex"])}',
            f'let second = {P}.registration_begin(wf, {P}.RegistrationOperation.SubmitConsent, 13)?',
            'wf = second.0',
            f'assert {P}.registration_pending_consent_token(wf).is_none()',
        ]
    raise ValueError(f"unknown workflow scenario {name}")
