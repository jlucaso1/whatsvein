#!/usr/bin/env python3
"""Harness generation for parcel 10 slice 10f checks.

Imported by run_checks.py; kinds are prefixed `10f.`. Fixture data is
fixtures/mobile_token_primary_wire_history.json. fx_fill32/fx_to_hex/
fx_vec_hex/fx_opt_str/fx_opt_i64/fx_opt_vec_hex come from the
run_checks prelude in the same generated harness.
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


def blit(hexs: str) -> str:
    data = bytes.fromhex(hexs) if hexs else b""
    return "[" + ", ".join(str(x) for x in data) + "]"


def arr(byte: int, n: int) -> str:
    return "[" + ", ".join([str(byte)] * n) + "]"


def opt_str(v) -> str:
    return "Option.None" if v is None else f"Option.Some({q(v)})"


UUID = "12345678-1234-1234-1234-123456789abc"

IDENTITY = (
    f"{P}.registration_identity_fields_new(fx_fill32(1), 424242, "
    f"fx_fill32(2), 7, fx_fill32(3), {arr(4, 64)}, {arr(5, 16)}, "
    f"{blit(b'id-1'.hex())})"
)


def common(token="Option.Some(\"tok%2Bvalue\")", cert="Option.None",
           cc='"55"', national='"15550000001"', fdid=q(UUID),
           platform_fields=None):
    fields = platform_fields or f"{P}.registration_form_new()"
    return (
        f"{P}.registration_common_fields_new({cc}, {national}, 0, \"en\", "
        f"\"US\", {fdid}, \"session-1\", {token}, {cert}, {IDENTITY}, "
        f"{fields})"
    )


def profile(platform="Android", additional='[("X-Test", "v1")]',
            manufacturer='"Acme"', model='"Phone"', os_version='"14"'):
    return (
        f"{P}.registration_header_profile_new({P}.RegistrationPlatform."
        f"{platform}, [2, 24, 1, 5], {os_version}, {manufacturer}, "
        f"{model}, {additional})"
    )


def encoding(padding="Padded", token_on_register="false", mirror="false",
             code_order="[]", register_order="[]"):
    return (
        f"{P}.registration_encoding_new({P}.Base64Padding.{padding}, "
        f"{token_on_register}, {mirror}, {code_order}, {register_order})"
    )


def gen_10f(fx, check):
    kind, case = check["kind"], check["case"]
    if kind == "10f.sha1":
        data, want = fx["sha1"][case]
        return [f"assert fx_vec_hex({P}.sha1_digest({blit(data)})) == {q(want)}"]
    if kind == "10f.md5":
        data, want = fx["md5"][case]
        return [f"assert fx_vec_hex({P}.md5_digest_vec({blit(data)})) == {q(want)}"]
    if kind == "10f.hmac_sha1":
        key, data, want = fx["hmac_sha1"][case]
        return [f"assert fx_vec_hex({P}.hmac_sha1({blit(key)}, "
                f"{P}.bytes_of_str({q(data)}))) == {q(want)}"]
    if kind == "10f.pbkdf2":
        pw, salt, rounds, out_len, want = fx["pbkdf2"][case]
        return [f"assert fx_vec_hex({P}.pbkdf2_hmac_sha1("
                f"{P}.bytes_of_str({q(pw)}), {P}.bytes_of_str({q(salt)}), "
                f"{rounds}, {out_len})?) == {q(want)}"]
    if kind == "10f.derive_secret":
        return [
            f"let secret = {P}.android_token_derive_secret(\"com.whatsapp\", "
            f"[0, 255, 7], [9, 0, 2], 128)?",
            f"assert fx_to_hex(secret) == {q(fx['derive_secret_hex'])}",
            f"let secret2 = {P}.android_token_derive_secret("
            f"\"com.whatsapp.w4b\", [0, 255, 7], [9, 0, 2], 128)?",
            "assert fx_to_hex(secret2) != fx_to_hex(secret)",
        ]
    if kind == "10f.derive_secret_invalid":
        cases = [
            ('"other"', "[1]", "[1]", "128"),
            ('"com.whatsapp"', "[]", "[1]", "128"),
            ('"com.whatsapp"', "[1]", "[]", "128"),
            ('"com.whatsapp"', "[1]", "[1]", "0"),
            ('"com.whatsapp"', "[1]", "[1]", "1000001"),
        ]
        return [f"assert {outcome(f'{P}.android_token_derive_secret({a}, {c}, {d}, {e})', 'AndroidTokenError')} == \"InvalidMaterial\""
                for a, c, d, e in cases]
    if kind == "10f.token_material":
        return [
            f"let secret = {P}.android_token_derive_secret(\"com.whatsapp\", "
            f"[0, 255, 7], [9, 0, 2], 128)?",
            f"let material = {P}.android_token_material_from_derived("
            f"secret, {arr(3, 16)}, [[1], [2]])?",
            f"assert {P}.android_token_base64(material, \"01234\")? == "
            f"{q(fx['token_base64'])}",
            f"assert {P}.android_token_form_encoded(material, \"01234\")? == "
            f"{q(fx['token_form'])}",
            f"assert {P}.android_token_material_debug(material) == "
            f"\"AndroidTokenMaterial([REDACTED])\"",
            f"let parts = {P}.android_token_export_private_parts(material)",
            "assert fx_to_hex(parts.0) == fx_to_hex(secret)",
            f"assert fx_to_hex(parts.1) == {q('03' * 16)}",
            "assert parts.2.len() == 2 && parts.2[0] == [1] && parts.2[1] == [2]",
        ]
    if kind == "10f.token_material_invalid":
        lines = [
            f"assert {outcome(f'{P}.android_token_material_from_derived({arr(7, 64)}, {arr(3, 16)}, [])', 'AndroidTokenError')} == \"InvalidMaterial\"",
            f"assert {outcome(f'{P}.android_token_material_from_derived({arr(7, 64)}, {arr(3, 16)}, [[]])', 'AndroidTokenError')} == \"InvalidMaterial\"",
            f"let material = {P}.android_token_material_from_derived("
            f"{arr(7, 64)}, {arr(3, 16)}, [[1]])?",
        ]
        for national in ('"+1234"', '""', '"123456789012345678901234567890123"'):
            lines.append(
                f"assert {outcome(f'{P}.android_token_base64(material, {national})', 'AndroidTokenError')} == \"InvalidMaterial\"")
        return lines
    if kind == "10f.token_order":
        return [
            f"let a = {P}.android_token_material_from_derived({arr(7, 64)}, "
            f"{arr(3, 16)}, [[1], [2]])?",
            f"let b = {P}.android_token_material_from_derived({arr(7, 64)}, "
            f"{arr(3, 16)}, [[2], [1]])?",
            f"assert {P}.android_token_base64(a, \"01234\")? != "
            f"{P}.android_token_base64(b, \"01234\")?",
            f"assert {P}.android_token_base64(a, \"01234\")? != "
            f"{P}.android_token_base64(a, \"1234\")?",
        ]
    if kind == "10f.ios_token":
        return [
            f"assert {P}.ios_registration_token(\"2.0.1\", "
            f"\"synthetic-static-token\", \"01234\")? == {q(fx['ios_token'])}",
            f"assert {P}.ios_registration_token(\"2.0.1\", "
            f"\"synthetic-business-token\", \"01234\")? != {q(fx['ios_token'])}",
        ]
    if kind == "10f.ios_token_invalid":
        cases = [('"2.0.1"', '"synthetic"', '"+1234"'),
                 ('""', '"synthetic"', '"01234"'),
                 ('"2.0.1"', '""', '"01234"'),
                 ('"2.0.1"', '"synthetic"', '""')]
        return [f"assert {outcome(f'{P}.ios_registration_token({a}, {c}, {d})', 'AndroidTokenError')} == \"InvalidMaterial\""
                for a, c, d in cases]
    if kind == "10f.base64_encode":
        data, std, url, url_np = fx["base64"][case]
        return [
            f"assert {P}.base64_standard_encode({blit(data)}) == {q(std)}",
            f"assert {P}.base64_url_encode({blit(data)}, true) == {q(url)}",
            f"assert {P}.base64_url_encode({blit(data)}, false) == {q(url_np)}",
        ]
    if kind == "10f.base64_decode":
        text, want = fx["base64_decode"][case]
        want_s = "<none>" if want is None else want
        return [f"assert fx_opt_vec_hex({P}.base64_decode_any({q(text)})) "
                f"== {q(want_s)}"]
    if kind == "10f.primary_error":
        code, msg = fx["primary_errors"][case]
        return [
            f"assert {P}.PrimaryLinkError.code({P}.PrimaryLinkError.{code}) == {q(code)}",
            f"assert {P}.PrimaryLinkError.message({P}.PrimaryLinkError.{code}) == {q(msg)}",
        ]
    if kind == "10f.primary_error_payload":
        return [
            f"assert {P}.PrimaryLinkError.message({P}.PrimaryLinkError.InvalidQr(\"size limit\")) == \"invalid companion QR: size limit\"",
            f"assert {P}.PrimaryLinkError.message({P}.PrimaryLinkError.InvalidInput(\"pairing code\")) == \"invalid primary linking input: pairing code\"",
            f"assert {P}.PrimaryLinkError.message({P}.PrimaryLinkError.InvalidResponse(\"device result missing\")) == \"invalid primary linking response: device result missing\"",
            f"assert {P}.PrimaryLinkError.message({P}.PrimaryLinkError.CompanionKeyUnavailable(Option.None)) == \"companion key bundle is unavailable (None)\"",
            f"assert {P}.PrimaryLinkError.message({P}.PrimaryLinkError.CompanionKeyUnavailable(Option.Some(404))) == \"companion key bundle is unavailable (Some(404))\"",
            f"assert {P}.PrimaryLinkError.code({P}.PrimaryLinkError.Curve(\"bad\")) == \"Curve\"",
            f"assert {P}.PrimaryLinkError.message({P}.PrimaryLinkError.Curve(\"bad\")) == \"invalid Curve25519 key or signature\"",
            f"assert {P}.PrimaryLinkError.message({P}.PrimaryLinkError.Protobuf(\"bad\")) == \"invalid primary linking protobuf\"",
            f"assert {P}.PrimaryLinkError.message({P}.PrimaryLinkError.Aead(\"bad\")) == \"primary linking AEAD failed\"",
        ]
    if kind == "10f.pairing_method":
        variant, wire = fx["pairing_methods"][case]
        return [
            f"assert {P}.CompanionPairingMethod.wire({P}.CompanionPairingMethod.{variant}) == {q(wire)}",
            f"assert {P}.companion_pairing_method_parse({q(wire)}) == Option.Some({P}.CompanionPairingMethod.{variant})",
            f"assert {P}.companion_pairing_method_parse(\"other\").is_none()",
        ]
    if kind == "10f.challenge_kind":
        variant, wire, bit = fx["challenge_kinds"][case]
        return [
            f"assert {P}.PairingChallengeKind.wire({P}.PairingChallengeKind.{variant}) == {q(wire)}",
            f"assert {P}.pairing_challenge_kind_parse({q(wire)}) == Option.Some({P}.PairingChallengeKind.{variant})",
            f"assert {P}.pairing_challenge_kind_bit({P}.PairingChallengeKind.{variant}) == {bit}",
        ]
    if kind == "10f.location":
        lat, lon, ok = fx["locations"][case]
        want = "ok" if ok else "InvalidInput"
        lat_s = f"{float(lat)}"
        lon_s = f"{float(lon)}"
        lines = [f"assert {outcome(f'{P}.pairing_location_new({lat_s}, {lon_s})', 'PrimaryLinkError')} == {q(want)}"]
        if ok:
            lines += [
                f"let loc = {P}.pairing_location_new({lat_s}, {lon_s})?",
                f"assert loc.latitude == {lat_s} && loc.longitude == {lon_s}",
                f"assert {P}.pairing_location_debug(loc) == \"PairingLocation {{ .. }}\"",
            ]
        return lines
    if kind == "10f.challenge_models":
        return [
            f"assert {P}.pairing_challenge_kind({P}.PairingChallenge.PasskeyCreate(true)) == {P}.PairingChallengeKind.PasskeyCreate",
            f"assert {P}.pairing_challenge_kind({P}.PairingChallenge.Friction(Option.None)) == {P}.PairingChallengeKind.Friction",
            f"assert {P}.PairingChallenge.code({P}.PairingChallenge.PasskeyCreate(false)) == \"passkey_create\"",
            f"assert {P}.PairingChallenge.code({P}.PairingChallenge.Friction(Option.None)) == \"friction\"",
            f"assert {P}.pairing_completion_kind({P}.PairingChallengeCompletion.PasskeyCreate(true)) == {P}.PairingChallengeKind.PasskeyCreate",
            f"assert {P}.pairing_completion_node_name({P}.PairingChallengeCompletion.PasskeyCreate(true)) == \"passkey-create\"",
            f"assert {P}.pairing_completion_attr({P}.PairingChallengeCompletion.PasskeyCreate(true)) == (\"created\", \"1\")",
            f"assert {P}.pairing_completion_attr({P}.PairingChallengeCompletion.PasskeyCreate(false)) == (\"created\", \"0\")",
            f"assert {P}.pairing_completion_attr({P}.PairingChallengeCompletion.Friction) == (\"variant\", \"1\")",
        ]
    if kind == "10f.challenge_support":
        return [
            f"let support = {P}.pairing_challenge_support_new()",
            f"assert {P}.pairing_challenge_support_contains(support, {P}.PairingChallengeKind.Friction) == false",
            f"let support = {P}.pairing_challenge_support_with(support, {P}.PairingChallengeKind.Friction)",
            f"assert {P}.pairing_challenge_support_contains(support, {P}.PairingChallengeKind.Friction)",
            f"let response = {P}.pairing_challenge_response_new(support, [{P}.PairingChallengeCompletion.Friction])?",
            f"assert {P}.pairing_challenge_response_supported(response).len() == 1",
            f"assert {outcome(f'{P}.pairing_challenge_response_new(support, [{P}.PairingChallengeCompletion.PasskeyCreate(true)])', 'PrimaryLinkError')} == \"InvalidInput\"",
            f"assert {outcome(f'{P}.pairing_challenge_response_new(support, [{P}.PairingChallengeCompletion.Friction, {P}.PairingChallengeCompletion.Friction])', 'PrimaryLinkError')} == \"InvalidInput\"",
            f"let both = {P}.pairing_challenge_support_with(support, {P}.PairingChallengeKind.PasskeyCreate)",
            f"assert {P}.pairing_challenge_response_supported({P}.pairing_challenge_response_new(both, [])?).len() == 2",
            f"assert {P}.pairing_challenge_response_has_node({P}.pairing_challenge_response_new({P}.pairing_challenge_support_new(), [])?) == false",
        ]
    if kind == "10f.continuation":
        return [
            f"assert {P}.PairDeviceContinuation.code({P}.PairDeviceContinuation.CorrectTimestamp(100)) == \"CorrectTimestamp\"",
            f"assert {P}.pair_device_continuation_tag({P}.PairDeviceContinuation.CorrectTimestamp(100)) == \"retry-ts\"",
            f"assert {P}.pair_device_continuation_tag({P}.PairDeviceContinuation.ChangeMethod([{P}.CompanionPairingMethod.QrCode])) == \"retry-with-method\"",
            f"assert {P}.pair_device_continuation_tag({P}.PairDeviceContinuation.CompleteChallenges([{P}.PairingChallenge.Friction(Option.None)])) == \"retry-after-challenges\"",
            f"let _v = {P}.pair_device_continuation_validate({P}.PairDeviceContinuation.CorrectTimestamp(100))?",
            f"assert {outcome(f'{P}.pair_device_continuation_validate({P}.PairDeviceContinuation.CorrectTimestamp(0))', 'PrimaryLinkError')} == \"InvalidInput\"",
            f"assert {outcome(f'{P}.pair_device_continuation_validate({P}.PairDeviceContinuation.ChangeMethod([]))', 'PrimaryLinkError')} == \"InvalidInput\"",
            f"assert {outcome(f'{P}.pair_device_continuation_validate({P}.PairDeviceContinuation.ChangeMethod([{P}.CompanionPairingMethod.QrCode, {P}.CompanionPairingMethod.QrCode]))', 'PrimaryLinkError')} == \"InvalidInput\"",
            f"let _v = {P}.pair_device_continuation_validate({P}.PairDeviceContinuation.ChangeMethod([{P}.CompanionPairingMethod.QrCode, {P}.CompanionPairingMethod.ShortcakeWithPasskeys]))?",
            f"assert {outcome(f'{P}.pair_device_continuation_validate({P}.PairDeviceContinuation.CompleteChallenges([]))', 'PrimaryLinkError')} == \"InvalidInput\"",
            f"assert {outcome(f'{P}.pair_device_continuation_validate({P}.PairDeviceContinuation.CompleteChallenges([{P}.PairingChallenge.Friction(Option.None), {P}.PairingChallenge.Friction(Option.None)]))', 'PrimaryLinkError')} == \"InvalidInput\"",
        ]
    if kind == "10f.pairing_timestamp":
        ts, now, ok = fx["timestamps"][case]
        want = "ok" if ok else "InvalidInput"
        return [f"assert {outcome(f'{P}.validate_pairing_timestamp({ts}, {now})', 'PrimaryLinkError')} == {q(want)}"]
    if kind == "10f.qr_parse":
        return [
            f"let parsed = {P}.companion_qr_parse({q(fx['qr'])})?",
            f"assert parsed.reference == \"synthetic,reference\"",
            f"assert fx_to_hex(parsed.noise_public_key) == {q('0b' * 32)}",
            f"assert fx_to_hex(parsed.identity_public_key) == {q('0c' * 32)}",
            f"assert fx_to_hex(parsed.adv_secret_key) == {q('07' * 32)}",
            f"assert parsed.platform == \"1\"",
            f"assert {P}.companion_qr_debug(parsed) == \"CompanionQr([REDACTED])\"",
        ]
    if kind == "10f.qr_prefix":
        prefixed = "https://wa.me/settings/linked_devices#" + fx["qr"]
        return [
            f"let parsed = {P}.companion_qr_parse({q(prefixed)})?",
            f"assert parsed.reference == \"synthetic,reference\"",
            f"assert {P}.PRIMARY_QR_DEEP_LINK_PREFIX == \"https://wa.me/settings/linked_devices#\"",
        ]
    if kind == "10f.qr_bad":
        return [f"assert {outcome(f'{P}.companion_qr_parse({q(fx['qr_bad'][case])})', 'PrimaryLinkError')} == \"InvalidQr\""]
    if kind == "10f.qr_from_parts":
        return [
            f"let parsed = {P}.companion_qr_from_parts(\"ref\", fx_fill32(11), fx_fill32(12), fx_fill32(7), \"1\")?",
            f"assert parsed.reference == \"ref\" && parsed.platform == \"1\"",
            f"assert {outcome(f'{P}.companion_qr_from_parts(\"\", fx_fill32(11), fx_fill32(12), fx_fill32(7), \"1\")', 'PrimaryLinkError')} == \"InvalidQr\"",
            f"assert {outcome(f'{P}.companion_qr_from_parts(\"ref\", fx_fill32(0), fx_fill32(12), fx_fill32(7), \"1\")', 'PrimaryLinkError')} == \"InvalidQr\"",
        ]
    if kind == "10f.pairing_code":
        text, ok = fx["pairing_codes"][case]
        want = "ok" if ok else "InvalidInput"
        lines = [f"assert {outcome(f'{P}.companion_pairing_code_parse({q(text)})', 'PrimaryLinkError')} == {q(want)}"]
        if ok:
            normalized = text.replace("-", "").upper()
            lines += [
                f"let code = {P}.companion_pairing_code_parse({q(text)})?",
                f"assert {P}.companion_pairing_code_eq(code, {q(normalized)})",
                f"assert {P}.companion_pairing_code_debug(code) == \"CompanionPairingCode([REDACTED])\"",
            ]
        return lines
    if kind == "10f.crockford":
        data, want = fx["crockford"][case]
        return [f"assert {P}.crockford_encode_code({blit(data)}) == {q(want)}",
                f"assert {P}.crockford_validate_code({q(want)})"]
    if kind == "10f.pem":
        return [
            f"assert fx_to_hex({P}.derive_companion_pem_key(fx_fill32(7), fx_fill32(8))?) == {q(fx['pem_key_hex'])}",
            f"let pem = {P}.pair_device_pem_new(fx_fill32(7), 9, {blit(b'key'.hex())}, \"rsa2048\", \"1\")?",
            f"assert pem.ttl_seconds == 9 && pem.algorithm == \"rsa2048\" && pem.version == \"1\"",
            f"assert {P}.pair_device_pem_debug(pem) == \"PairDevicePem([REDACTED])\"",
            f"assert {outcome(f'{P}.pair_device_pem_new(fx_fill32(0), 9, [107], \"rsa2048\", \"1\")', 'PrimaryLinkError')} == \"InvalidInput\"",
            f"assert {outcome(f'{P}.pair_device_pem_new(fx_fill32(7), 0, [107], \"rsa2048\", \"1\")', 'PrimaryLinkError')} == \"InvalidInput\"",
            f"assert {outcome(f'{P}.pair_device_pem_new(fx_fill32(7), 9, [], \"rsa2048\", \"1\")', 'PrimaryLinkError')} == \"InvalidInput\"",
        ]
    if kind == "10f.identity_params":
        return [
            f"let params = {P}.primary_identity_parameters_new(3, 456, 4, [0, 4], {P}.AdvDefaultEncoding.Omit)",
            f"let _v = {P}.primary_identity_parameters_validate(params)?",
            f"assert {P}.primary_identity_parameters_encryption_type_present(params) == false",
            f"let explicit = {P}.primary_identity_parameters_new(3, 456, 4, [0, 4], {P}.AdvDefaultEncoding.Explicit)",
            f"assert {P}.primary_identity_parameters_encryption_type_present(explicit)",
            f"assert {outcome(f'{P}.primary_identity_parameters_validate({P}.primary_identity_parameters_new(3, 456, 4, [], {P}.AdvDefaultEncoding.Omit))', 'PrimaryLinkError')} == \"InvalidInput\"",
            f"assert {outcome(f'{P}.primary_identity_parameters_validate({P}.primary_identity_parameters_new(3, 456, 4, [4], {P}.AdvDefaultEncoding.Omit))', 'PrimaryLinkError')} == \"InvalidInput\"",
            f"assert {outcome(f'{P}.primary_identity_parameters_validate({P}.primary_identity_parameters_new(3, 456, 4, [0, 0], {P}.AdvDefaultEncoding.Omit))', 'PrimaryLinkError')} == \"InvalidInput\"",
            f"assert {P}.AdvDefaultEncoding.code({P}.AdvDefaultEncoding.Omit) == \"Omit\"",
            f"assert {P}.PrimarySelfIdentityProfile.code({P}.PrimarySelfIdentityProfile.RequireDeviceSignature) == \"RequireDeviceSignature\"",
        ]
    if kind == "10f.next_index":
        high, live, want = fx["next_index"][case]
        live_lit = "[" + ", ".join(str(x) for x in live) + "]"
        if want is None:
            return [f"assert {outcome(f'{P}.next_companion_key_index({high}, {live_lit})', 'PrimaryLinkError')} == \"InvalidInput\""]
        return [f"assert {P}.next_companion_key_index({high}, {live_lit})? == {want}"]
    if kind == "10f.accounts":
        jids, ok = fx["accounts"][case]
        want = "ok" if ok else "InvalidInput"
        lines = [f"let accounts: Vec<{P}.Jid> = []"]
        for j in jids:
            lines.append(f"accounts.push({P}.parse_jid({q(j)})?)")
        lines.append(
            f"assert {outcome(f'{P}.validate_primary_accounts(accounts)', 'PrimaryLinkError')} == {q(want)}")
        return lines
    if kind == "10f.companion_jid":
        jid, accounts, ok = fx["companions"][case]
        want = "ok" if ok else "Authentication"
        lines = [f"let accounts: Vec<{P}.Jid> = []"]
        for j in accounts:
            lines.append(f"accounts.push({P}.parse_jid({q(j)})?)")
        lines.append(f"let companion = {P}.parse_jid({q(jid)})?")
        lines.append(
            f"assert {outcome(f'{P}.validate_primary_companion(companion, accounts)', 'PrimaryLinkError')} == {q(want)}")
        return lines
    if kind == "10f.pending_companion":
        return [
            f"let accounts: Vec<{P}.Jid> = [{P}.parse_jid(\"15550000001@s.whatsapp.net\")?]",
            f"let pending = {P}.pending_companion_new({blit(b'ref'.hex())}, accounts, fx_fill32(9), [1, 2], [3, 4])?",
            f"let device = {P}.parse_jid(\"15550000001:3@s.whatsapp.net\")?",
            f"let acked = {P}.pending_companion_acknowledge(pending, device)?",
            f"assert {P}.Jid.render(acked.device_jid) == \"15550000001:3@s.whatsapp.net\"",
            f"let _v = {P}.acknowledged_companion_verify_binding(acked, {blit(b'ref'.hex())}, device)?",
            f"assert {outcome(f'{P}.acknowledged_companion_verify_binding(acked, [120], device)', 'PrimaryLinkError')} == \"Authentication\"",
            f"assert {outcome(f'{P}.pending_companion_new([], accounts, fx_fill32(9), [1], [3])', 'PrimaryLinkError')} == \"InvalidInput\"",
            f"assert {outcome(f'{P}.pending_companion_new([114], accounts, fx_fill32(9), [], [3])', 'PrimaryLinkError')} == \"InvalidInput\"",
            f"assert {P}.PairDeviceOutcome.code({P}.PairDeviceOutcome.Continue({P}.PairDeviceContinuation.CorrectTimestamp(1))) == \"Continue\"",
        ]
    if kind == "10f.remove_models":
        return [
            f"let accounts: Vec<{P}.Jid> = [{P}.parse_jid(\"15550000001@s.whatsapp.net\")?]",
            f"let server = {P}.parse_jid(\"s.whatsapp.net\")?",
            f"let device = {P}.parse_jid(\"15550000001:3@s.whatsapp.net\")?",
            f"let spec = {P}.remove_primary_companion_new(server, accounts, device, \"lost\")?",
            f"assert spec.reason == \"lost\"",
            f"assert {outcome(f'{P}.remove_primary_companion_new(server, accounts, device, \"\")', 'PrimaryLinkError')} == \"InvalidInput\"",
            f"let all = {P}.remove_all_companions_new(server, \"reset\", true)?",
            f"assert all.exclude_hosted && all.reason == \"reset\"",
            f"assert {outcome(f'{P}.remove_all_companions_new(server, \"\", false)', 'PrimaryLinkError')} == \"InvalidInput\"",
        ]
    if kind == "10f.hello_model":
        return [
            f"let server = {P}.parse_jid(\"s.whatsapp.net\")?",
            f"let spec = {P}.primary_hello_spec_new(server, {blit(b'ref'.hex())}, {arr(6, 80)}, fx_fill32(7))?",
            f"assert spec.reference == {blit(b'ref'.hex())}",
            f"assert fx_to_hex(spec.identity) == {q('07' * 32)}",
            f"assert {outcome(f'{P}.primary_hello_spec_new(server, [], {arr(6, 80)}, fx_fill32(7))', 'PrimaryLinkError')} == \"InvalidInput\"",
            f"let publish = {P}.publish_key_index_list_new(server, [1, 2], 456)?",
            f"assert publish.timestamp_seconds == 456",
            f"assert {outcome(f'{P}.publish_key_index_list_new(server, [], 456)', 'PrimaryLinkError')} == \"InvalidInput\"",
        ]
    if kind == "10f.code_notification_models":
        return [
            f"let hello = {P}.companion_code_hello_new(\"ref\", {arr(5, 80)}, fx_fill32(2), Option.Some(\"android\"), Option.Some(\"Phone\"))?",
            f"assert hello.reference == \"ref\" && fx_opt_str(hello.platform) == \"android\"",
            f"assert {outcome(f'{P}.companion_code_hello_new(\"ref\", {arr(5, 80)}, fx_fill32(0), Option.None, Option.None)', 'PrimaryLinkError')} == \"InvalidResponse\"",
            f"let finish = {P}.companion_code_finish_new(\"ref\", {arr(6, 156)}, fx_fill32(3))?",
            f"assert fx_to_hex(finish.identity_public_key) == {q('03' * 32)}",
            f"assert {outcome(f'{P}.companion_code_finish_new(\"\", {arr(6, 156)}, fx_fill32(3))', 'PrimaryLinkError')} == \"InvalidResponse\"",
            f"assert {P}.PrimaryCodeNotification.code({P}.PrimaryCodeNotification.Hello(hello)) == \"Hello\"",
            f"assert {P}.PrimaryCodeNotification.code({P}.PrimaryCodeNotification.Finish(finish)) == \"Finish\"",
        ]
    if kind == "10f.endpoint_path":
        variant, wire = fx["endpoint_paths"][case]
        return [
            f"assert {P}.RegistrationEndpointPath.wire({P}.RegistrationEndpointPath.{variant}) == {q(wire)}",
            f"assert {P}.registration_endpoint_path_parse({q(wire)}) == Option.Some({P}.RegistrationEndpointPath.{variant})",
        ]
    if kind == "10f.wire_error":
        code, msg = fx["wire_errors"][case]
        return [
            f"assert {P}.RegistrationWireError.code({P}.RegistrationWireError.{code}) == {q(code)}",
            f"assert {P}.RegistrationWireError.message({P}.RegistrationWireError.{code}) == {q(msg)}",
        ]
    if kind == "10f.wire_error_payload":
        return [
            f"assert {P}.RegistrationWireError.message({P}.RegistrationWireError.InvalidField(\"phone digits\")) == \"invalid registration field phone digits\"",
            f"assert {P}.RegistrationWireError.message({P}.RegistrationWireError.MissingMaterial(\"registration token\")) == \"missing required registration material registration token\"",
            f"assert {P}.RegistrationWireError.message({P}.RegistrationWireError.InvalidResponseField(\"login\")) == \"invalid registration response field type login\"",
            f"assert {P}.REGISTRATION_FORM_LIMIT == 131072",
            f"assert {P}.REGISTRATION_FIELD_LIMIT == 256",
            f"assert {P}.REGISTRATION_RESPONSE_LIMIT == 262144",
        ]
    if kind == "10f.form_encodings":
        return [
            f"let form = {P}.registration_form_new()",
            f"let form = {P}.registration_form_push_percent_bytes(form, \"legacy\", {P}.bytes_of_str(\"A ~*+\"))?",
            f"let form = {P}.registration_form_push_rfc3986_bytes(form, \"bytes\", {P}.bytes_of_str(\"A ~*+\"))?",
            f"let form = {P}.registration_form_push_form_text(form, \"text\", \"A ~*+é\")?",
            f"assert {P}.registration_form_encode(form, [])? == \"legacy=%41%20%7E%2A%2B&bytes=A%20~%2A%2B&text=A+%7E*%2B%C3%A9\"",
        ]
    if kind == "10f.form_order":
        return [
            f"let form = {P}.registration_form_new()",
            f"let form = {P}.registration_form_push_wire(form, \"cc\", \"999\")?",
            f"let form = {P}.registration_form_push_percent_bytes(form, \"id\", [0, 32, 255])?",
            f"let form = {P}.registration_form_push_base64(form, \"e_regid\", [0, 0, 0, 1], {P}.Base64Padding.Unpadded)?",
            f"let form = {P}.registration_form_push_wire(form, \"empty\", \"\")?",
            f"assert {P}.registration_form_encode(form, [\"id\", \"e_regid\"])? == \"id=%00%20%FF&e_regid=AAAAAQ&cc=999&empty=\"",
            f"assert {P}.registration_form_contains(form, \"cc\")",
            f"assert {P}.registration_form_contains(form, \"missing\") == false",
            f"assert {P}.registration_form_len(form) == 4",
        ]
    if kind == "10f.form_invalid":
        lines = [
            f"let form = {P}.registration_form_push_wire({P}.registration_form_new(), \"key\", \"value\")?",
        ]
        for value in ("a&code=x", "a#fragment", "a b", "%zz", "%2"):
            lines.append(
                f"assert {outcome(f'{P}.registration_form_push_wire(form, \"other\", {q(value)})', 'RegistrationWireError')} == \"InvalidField\"")
        lines += [
            f"assert {outcome(f'{P}.registration_form_push_wire(form, \"key\", \"replacement\")', 'RegistrationWireError')} == \"DuplicateField\"",
            f"assert {outcome(f'{P}.registration_form_push_wire(form, \"bad-name\", \"v\")', 'RegistrationWireError')} == \"InvalidField\"",
            f"assert {outcome(f'{P}.registration_form_push_wire(form, \"\", \"v\")', 'RegistrationWireError')} == \"InvalidField\"",
            f"assert {P}.registration_form_encode(form, [])? == \"key=value\"",
            f"assert {outcome(f'{P}.registration_form_encode(form, [\"key\", \"key\"])', 'RegistrationWireError')} == \"DuplicateField\"",
        ]
        return lines
    if kind == "10f.form_limits":
        return [
            f"let form = {P}.registration_form_new()",
            f"assert {P}.registration_form_bytes(form) == 0",
            f"let form = {P}.registration_form_push_wire(form, \"cc\", \"999\")?",
            f"assert {P}.registration_form_bytes(form) == 7",
            f"let other = {P}.registration_form_push_wire({P}.registration_form_new(), \"in\", \"123\")?",
            f"let merged = {P}.registration_form_append(form, other)?",
            f"assert {P}.registration_form_encode(merged, [])? == \"cc=999&in=123\"",
            f"assert {outcome(f'{P}.registration_form_append(merged, other)', 'RegistrationWireError')} == \"DuplicateField\"",
        ]
    if kind == "10f.birth_date":
        year, month, day, ok = fx["birth_dates"][case]
        want = "ok" if ok else "InvalidField"
        return [f"assert {outcome(f'{P}.registration_birth_date_date({year}, {month}, {day})', 'RegistrationWireError')} == {q(want)}"]
    if kind == "10f.birth_date_form":
        return [
            f"let date = {P}.registration_birth_date_date(2001, 2, 3)?",
            f"assert {P}.registration_birth_date_text(date) == \"2001-02-03\"",
            f"let year = {P}.registration_birth_date_year(2001)?",
            f"assert {P}.registration_birth_date_text(year) == \"2001\"",
            f"assert {outcome(f'{P}.registration_birth_date_year(0)', 'RegistrationWireError')} == \"InvalidField\"",
            f"let form = {P}.registration_consent_answer_fields({P}.RegistrationConsentAnswer.DateOfBirth(date))?",
            f"assert {P}.registration_form_encode(form, [])? == \"context=dob&dob=2001-02-03\"",
        ]
    if kind == "10f.age_status":
        variant, wire = fx["age_statuses"][case]
        return [
            f"assert {P}.RegistrationAppStoreAgeStatus.wire({P}.RegistrationAppStoreAgeStatus.{variant}) == {q(wire)}",
            f"assert {P}.registration_app_store_age_status_parse({q(wire)}) == Option.Some({P}.RegistrationAppStoreAgeStatus.{variant})",
        ]
    if kind == "10f.age_signal":
        return [
            f"let signal = {P}.registration_app_store_age_signal_new({P}.RegistrationAppStoreAgeStatus.Declared, Option.Some(13), Option.Some(17), Option.Some(\"2024-01-02\"), Option.Some(\"install 1\"))?",
            f"let form = {P}.registration_consent_answer_fields({P}.RegistrationConsentAnswer.AppStoreAge(signal))?",
            f"assert {P}.registration_form_encode(form, [])? == \"context=app_store_age&android_age_status=declared&age_lower_bound=13&age_upper_bound=17&android_last_approval_date=2024-01-02&android_install_id=install+1\"",
            f"assert {outcome(f'{P}.registration_app_store_age_signal_new({P}.RegistrationAppStoreAgeStatus.Declared, Option.Some(18), Option.Some(17), Option.None, Option.None)', 'RegistrationWireError')} == \"InvalidField\"",
            f"assert {outcome(f'{P}.registration_app_store_age_signal_new({P}.RegistrationAppStoreAgeStatus.Declared, Option.None, Option.None, Option.Some(\"\"), Option.None)', 'RegistrationWireError')} == \"InvalidField\"",
        ]
    if kind == "10f.consent_answer":
        return [
            f"let date = {P}.registration_birth_date_year(2001)?",
            f"assert {P}.registration_consent_answer_requirement({P}.RegistrationConsentAnswer.DateOfBirth(date)) == {P}.RegistrationConsentRequirement.DateOfBirth",
            f"let signal = {P}.registration_app_store_age_signal_new({P}.RegistrationAppStoreAgeStatus.Unknown, Option.None, Option.None, Option.None, Option.None)?",
            f"assert {P}.registration_consent_answer_requirement({P}.RegistrationConsentAnswer.AppStoreAge(signal)) == {P}.RegistrationConsentRequirement.AppStoreAge",
        ]
    if kind == "10f.method":
        variant, wire = fx["methods"][case]
        return [
            f"assert {P}.VerificationMethod.wire({P}.VerificationMethod.{variant}) == {q(wire)}",
            f"assert {P}.verification_method_parse({q(wire)}) == Option.Some({P}.VerificationMethod.{variant})",
        ]
    if kind == "10f.platform":
        variant, wire, android, business = fx["platforms"][case]
        return [
            f"assert {P}.RegistrationPlatform.wire({P}.RegistrationPlatform.{variant}) == {q(wire)}",
            f"assert {P}.registration_platform_parse({q(wire)}) == Option.Some({P}.RegistrationPlatform.{variant})",
            f"assert {P}.RegistrationPlatform.is_android({P}.RegistrationPlatform.{variant}) == {b(android)}",
            f"assert {P}.RegistrationPlatform.is_business({P}.RegistrationPlatform.{variant}) == {b(business)}",
        ]
    if kind == "10f.app_version":
        parts, want = fx["app_versions"][case]
        lit = "[" + ", ".join(str(x) for x in parts) + "]"
        if want is None:
            return [f"assert {outcome(f'{P}.registration_app_version_new({lit})', 'RegistrationWireError')} == \"InvalidField\""]
        return [f"assert {P}.registration_app_version_display({P}.registration_app_version_new({lit})?) == {q(want)}"]
    if kind == "10f.header_profile":
        return [
            f"let prof = {profile()}?",
            f"assert prof.user_agent == \"WhatsApp/2.24.1.5 Android/14 Device/Acme-Phone\"",
            f"let ios = {profile('Ios', '[]', '""')}?",
            f"assert ios.user_agent == \"WhatsApp/2.24.1.5 iOS/14 Device/Phone\"",
        ]
    if kind == "10f.header_profile_invalid":
        return [
            f"assert {outcome(f'{profile(additional='[("Host", "x")]')}', 'RegistrationWireError')} == \"InvalidField\"",
            f"assert {outcome(f'{profile(additional='[("X-A", "1"), ("x-a", "2")]')}', 'RegistrationWireError')} == \"InvalidField\"",
            f"assert {outcome(f'{profile(os_version='""')}', 'RegistrationWireError')} == \"InvalidField\"",
            f"assert {P}.registration_header_value_valid(\"ok\")",
            f"assert {P}.registration_header_value_valid(\"\") == false",
        ]
    if kind == "10f.request_headers":
        return [
            f"let prof = {profile()}?",
            f"let headers = {P}.registration_header_profile_headers(prof, Option.Some({q(UUID)}))?",
            f"assert headers.len() == 5",
            f"assert headers[0] == (\"User-Agent\", \"WhatsApp/2.24.1.5 Android/14 Device/Acme-Phone\")",
            f"assert headers[1] == (\"Content-Type\", \"application/x-www-form-urlencoded\")",
            f"assert headers[2] == (\"WaMsysRequest\", \"1\")",
            f"assert headers[3].0 == \"request_token\"",
            f"assert headers[4] == (\"X-Test\", \"v1\")",
            f"assert {outcome(f'{P}.registration_header_profile_headers(prof, Option.None)', 'RegistrationWireError')} == \"MissingMaterial\"",
            f"assert {outcome(f'{P}.registration_header_profile_headers(prof, Option.Some(\"bad\"))', 'RegistrationWireError')} == \"InvalidField\"",
            f"let ios = {profile('Ios', '[]', '""')}?",
            f"assert {P}.registration_header_profile_headers(ios, Option.None)?.len() == 2",
            f"assert {outcome(f'{P}.registration_header_profile_headers(ios, Option.Some({q(UUID)}))', 'RegistrationWireError')} == \"InvalidField\"",
            f"assert {P}.registration_uuid_valid({q(UUID)})",
            f"assert {P}.registration_uuid_valid(\"123\") == false",
        ]
    if kind == "10f.builder_validation":
        return [
            f"let prof = {profile()}?",
            f"let _v = {P}.registration_builder_validate(prof, {encoding()}, {common()})?",
            f"assert {outcome(f'{P}.registration_builder_validate(prof, {encoding()}, {common(cc='"05"')})', 'RegistrationWireError')} == \"InvalidField\"",
            f"assert {outcome(f'{P}.registration_builder_validate(prof, {encoding()}, {common(national='""')})', 'RegistrationWireError')} == \"InvalidField\"",
            f"let biz = {profile('AndroidBusiness')}?",
            f"assert {outcome(f'{P}.registration_builder_validate(biz, {encoding()}, {common()})', 'RegistrationWireError')} == \"MissingMaterial\"",
            f"assert {outcome(f'{P}.registration_builder_validate(prof, {encoding()}, {common(cert='Option.Some("cert")')})', 'RegistrationWireError')} == \"InvalidField\"",
            f"let ios = {profile('Ios', '[]', '""')}?",
            f"assert {outcome(f'{P}.registration_builder_validate(ios, {encoding(mirror='true')}, {common()})', 'RegistrationWireError')} == \"InvalidField\"",
            f"assert {outcome(f'{P}.registration_builder_validate(prof, {encoding()}, {common(fdid='"bad"')})', 'RegistrationWireError')} == \"InvalidField\"",
        ]
    if kind == "10f.common_form":
        return [
            f"let prof = {profile()}?",
            f"let form = {P}.registration_common_form(prof, {encoding()}, {common()}, false)?",
            f"assert {P}.registration_form_encode(form, [])? == {q(fx['common_form'])}",
            f"let form_token = {P}.registration_common_form(prof, {encoding()}, {common()}, true)?",
            f"assert {P}.registration_form_encode(form_token, [])? == {q(fx['common_form_token'])}",
            f"assert {outcome(f'{P}.registration_common_form(prof, {encoding()}, {common(token='Option.None')}, true)', 'RegistrationWireError')} == \"MissingMaterial\"",
        ]
    if kind == "10f.common_form_variants":
        return [
            f"let prof = {profile()}?",
            f"let form = {P}.registration_common_form(prof, {encoding('Unpadded')}, {common()}, false)?",
            f"assert {P}.registration_form_encode(form, [])? == {q(fx['common_form_unpadded'])}",
            f"let ios = {profile('Ios', '[]', '""')}?",
            f"let form_ios = {P}.registration_common_form(ios, {encoding()}, {common()}, false)?",
            f"assert {P}.registration_form_encode(form_ios, [])? == {q(fx['common_form_ios'])}",
        ]
    if kind == "10f.context_fingerprint":
        return [
            f"let prof = {profile()}?",
            f"assert fx_to_hex({P}.registration_context_fingerprint(prof, {encoding()}, {common()})?) == {q(fx['fingerprint_hex'])}",
        ]
    if kind == "10f.request_operations":
        return [
            f"let prof = {profile()}?",
            f"let exist = {P}.registration_check_account(prof, {encoding()}, {common()}, Option.Some({q(UUID)}))?",
            f"assert exist.endpoint == {P}.RegistrationEndpointPath.Exist",
            f"assert exist.plaintext == {q(fx['common_form'])}",
            f"assert exist.mirror_query == false",
            f"let plan = {P}.registration_request_code(prof, {encoding()}, {common()}, Option.None, Option.Some({q(UUID)}), {P}.registration_form_new())?",
            f"assert {P}.CodeRequestPlan.code(plan) == \"AlreadyRequested\"",
            f"let plan = {P}.registration_request_code(prof, {encoding()}, {common()}, Option.Some({P}.VerificationMethod.Sms), Option.Some({q(UUID)}), {P}.registration_form_new())?",
            f"assert {P}.CodeRequestPlan.code(plan) == \"Request\"",
            f"let code_req = {P}.code_request_plan_request(plan)",
            f"assert code_req.endpoint == {P}.RegistrationEndpointPath.Code",
            f"assert code_req.plaintext.ends_with(\"&token=tok%2Bvalue&method=sms\")",
            f"let submit = {P}.registration_submit_code(prof, {encoding()}, {common()}, \"12 34-56\", Option.Some({q(UUID)}), {P}.registration_form_new())?",
            f"assert submit.endpoint == {P}.RegistrationEndpointPath.Register",
            f"assert submit.plaintext.ends_with(\"&code=123456\")",
            f"let pin = {P}.registration_submit_pin(prof, {encoding()}, {common()}, \"9876\", Option.Some({q(UUID)}), {P}.registration_form_new())?",
            f"assert pin.endpoint == {P}.RegistrationEndpointPath.Security",
            f"assert pin.plaintext.ends_with(\"&token=tok%2Bvalue&code=9876\")",
            f"assert {P}.registration_uses_token({P}.RegistrationEndpointPath.Exist, {encoding()}) == false",
            f"assert {P}.registration_uses_token({P}.RegistrationEndpointPath.Code, {encoding()})",
            f"assert {P}.registration_uses_token({P}.RegistrationEndpointPath.Register, {encoding()}) == false",
            f"assert {P}.registration_normalize_verification_input(\"1 2-3\")? == \"123\"",
            f"assert {outcome(f'{P}.registration_normalize_verification_input(\" - \")', 'RegistrationWireError')} == \"InvalidField\"",
        ]
    if kind == "10f.request_consent":
        return [
            f"let prof = {profile()}?",
            f"let date = {P}.registration_birth_date_date(2001, 2, 3)?",
            f"let req = {P}.registration_submit_consent(prof, {encoding()}, {common()}, {P}.RegistrationConsentAnswer.DateOfBirth(date.clone()), Option.Some({q(UUID)}), {P}.registration_form_new())?",
            f"assert req.endpoint == {P}.RegistrationEndpointPath.Consent",
            f"assert req.plaintext.ends_with(\"&context=dob&dob=2001-02-03\")",
            f"let extras = {P}.registration_form_push_wire({P}.registration_form_new(), \"dob\", \"x\")?",
            f"assert {outcome(f'{P}.registration_submit_consent(prof, {encoding()}, {common()}, {P}.RegistrationConsentAnswer.DateOfBirth(date.clone()), Option.Some({q(UUID)}), extras)', 'RegistrationWireError')} == \"InvalidField\"",
            f"let ios = {profile('Ios', '[]', '""')}?",
            f"let signal = {P}.registration_app_store_age_signal_new({P}.RegistrationAppStoreAgeStatus.Unknown, Option.None, Option.None, Option.None, Option.None)?",
            f"assert {outcome(f'{P}.registration_submit_consent(ios, {encoding()}, {common()}, {P}.RegistrationConsentAnswer.AppStoreAge(signal), Option.None, {P}.registration_form_new())', 'RegistrationWireError')} == \"InvalidField\"",
        ]
    if kind == "10f.http_finish":
        return [
            f"let policy = {P}.registration_attestation_policy_new(true, true)",
            f"let attestation = {P}.registration_body_attestation_new(Option.Some(\"proof\"), Option.Some(\"Bearer x\"))",
            f"let http = {P}.registration_http_finish({P}.RegistrationEndpointPath.Code, \"cc=55\", true, [(\"User-Agent\", \"ua\")], \"ENCVALUE\", policy, attestation)?",
            f"assert http.endpoint == {P}.RegistrationEndpointPath.Code",
            f"assert fx_opt_str(http.query) == \"cc=55\"",
            f"assert http.body == \"ENC=ENCVALUE&H=proof\"",
            f"assert http.headers.len() == 2 && http.headers[1] == (\"Authorization\", \"Bearer x\")",
            f"let open_policy = {P}.registration_attestation_policy_new(false, false)",
            f"let none_att = {P}.registration_body_attestation_new(Option.None, Option.None)",
            f"let http2 = {P}.registration_http_finish({P}.RegistrationEndpointPath.Exist, \"cc=55\", false, [], \"ENCVALUE\", open_policy, none_att)?",
            f"assert http2.query.is_none() && http2.body == \"ENC=ENCVALUE\"",
            f"assert {outcome(f'{P}.registration_http_finish({P}.RegistrationEndpointPath.Code, \"cc=55\", false, [], \"ENCVALUE\", policy, none_att)', 'RegistrationWireError')} == \"MissingMaterial\"",
        ]
    if kind == "10f.material_policy":
        return [
            f"assert {P}.RegistrationMaterialPersistence.code({P}.RegistrationMaterialPersistence.StableOnly) == \"StableOnly\"",
            f"let _v = {P}.registration_material_policy_validate({P}.RegistrationMaterialPersistence.StableOnly, false, true)?",
            f"assert {outcome(f'{P}.registration_material_policy_validate({P}.RegistrationMaterialPersistence.StableOnly, true, true)', 'RegistrationWireError')} == \"InvalidField\"",
            f"assert {outcome(f'{P}.registration_material_policy_validate({P}.RegistrationMaterialPersistence.StableOnly, false, false)', 'RegistrationWireError')} == \"InvalidField\"",
            f"let _v = {P}.registration_material_policy_validate({P}.RegistrationMaterialPersistence.IncludeOpaquePlatformFields, true, false)?",
            f"assert {P}.REGISTRATION_MATERIAL_LIMIT == 61440",
        ]
    if kind == "10f.flash":
        text, length, filt, want = fx["flash"][case]
        filt_lit = opt_str(filt)
        if want is None:
            return [f"assert {outcome(f'{P}.flash_code_from_caller_id({q(text)}, {length}, {filt_lit})', 'RegistrationWireError')} != \"ok\""]
        return [f"assert {P}.flash_code_from_caller_id({q(text)}, {length}, {filt_lit})? == {q(want)}"]
    if kind == "10f.response_status":
        wire, variant = fx["statuses"][case]
        lines = [
            f"let status = {P}.registration_response_status_from({q(wire)})",
            f"assert {P}.RegistrationResponseStatus.code(status) == {q(variant)}",
            f"assert {P}.RegistrationResponseStatus.wire(status) == {q(wire)}",
        ]
        if variant == "Unknown":
            lines.append(
                f"assert {P}.registration_response_status_debug(status) == \"Unknown([redacted])\"")
        else:
            lines.append(
                f"assert {P}.registration_response_status_debug(status) == {q(wire)}")
        return lines
    if kind == "10f.wait_hints":
        return [
            f"let waits = {P}.registration_wait_hints_new([(\"sms_wait\", 9), (\"future_wait\", 12), (\"voice_wait\", -3)])",
            f"assert fx_opt_i64({P}.registration_wait_hints_seconds_for(waits, {P}.VerificationMethod.Sms)) == 9",
            f"assert {P}.registration_wait_hints_seconds_for(waits, {P}.VerificationMethod.Voice).is_none()",
            f"assert fx_opt_i64({P}.registration_wait_hints_maximum_seconds(waits)) == 12",
            f"assert {P}.registration_wait_hints_count(waits) == 3",
            f"assert {P}.registration_wait_hints_debug(waits) == \"RegistrationWaitHints {{ count: 3, .. }}\"",
        ]
    if kind == "10f.wait_text":
        text, want = fx["wait_text"][case]
        if want is None:
            return [f"assert {outcome(f'{P}.registration_parse_wait_seconds({q(text)})', 'RegistrationWireError')} == \"InvalidResponseField\""]
        return [f"assert {P}.registration_parse_wait_seconds({q(text)})? == {want}"]
    if kind == "10f.delivery_hints":
        return [
            f"let hints = {P}.registration_delivery_hints_new(Option.Some(6), Option.Some(\"filter\"), Option.Some(\"555\"), Option.Some(\"1\"), Option.Some(30))?",
            f"assert fx_opt_i64(match hints.code_length {{ Option.Some(v) => Option.Some(v.to_i64()), Option.None => Option.None }}) == 6",
            f"assert fx_opt_str(hints.flash_prefix) == \"555\"",
            f"assert {outcome(f'{P}.registration_delivery_hints_new(Option.Some(0), Option.None, Option.None, Option.None, Option.None)', 'RegistrationWireError')} == \"InvalidResponseField\"",
            f"assert {outcome(f'{P}.registration_delivery_hints_new(Option.Some(33), Option.None, Option.None, Option.None, Option.None)', 'RegistrationWireError')} == \"InvalidResponseField\"",
            f"assert {outcome(f'{P}.registration_delivery_hints_new(Option.None, Option.None, Option.None, Option.None, Option.Some(0))', 'RegistrationWireError')} == \"InvalidResponseField\"",
            f"assert {outcome(f'{P}.registration_delivery_hints_new(Option.None, Option.Some(\"\"), Option.None, Option.None, Option.None)', 'RegistrationWireError')} == \"InvalidResponseField\"",
        ]
    if kind == "10f.challenge_decode":
        return [
            f"assert fx_opt_vec_hex({P}.registration_challenge_decode(Option.Some(\"aW1hZ2U=\"))?) == {q(b'image'.hex())}",
            f"assert fx_opt_vec_hex({P}.registration_challenge_decode(Option.Some(\"YXVkaW8\"))?) == {q(b'audio'.hex())}",
            f"assert {P}.registration_challenge_decode(Option.None)?.is_none()",
            f"assert {P}.registration_challenge_decode(Option.Some(\"\"))?.is_none()",
            f"assert {outcome(f'{P}.registration_challenge_decode(Option.Some(\"not base64!\"))', 'RegistrationWireError')} == \"InvalidChallenge\"",
        ]
    if kind == "10f.wait_hint_seconds":
        return [
            f"let waits = {P}.registration_wait_hints_new([(\"sms_wait\", 9), (\"voice_wait\", 20), (\"future_wait\", 99)])",
            f"let resp = {P}.registration_response_model_new(Option.None, Option.None, Option.None, false, waits, Option.Some(30), Option.None, Option.None, false, Option.None, 0)",
            f"assert fx_opt_i64({P}.registration_response_wait_hint_seconds(resp, Option.Some({P}.VerificationMethod.Sms))) == 9",
            f"assert fx_opt_i64({P}.registration_response_wait_hint_seconds(resp, Option.None)) == 20",
            f"let waits2 = {P}.registration_wait_hints_new([(\"sms_wait\", 0), (\"voice_wait\", -1)])",
            f"let resp2 = {P}.registration_response_model_new(Option.None, Option.None, Option.None, false, waits2, Option.Some(30), Option.None, Option.None, false, Option.None, 0)",
            f"assert fx_opt_i64({P}.registration_response_wait_hint_seconds(resp2, Option.Some({P}.VerificationMethod.Sms))) == 30",
            f"let resp3 = {P}.registration_response_model_new(Option.None, Option.None, Option.None, false, waits2, Option.Some(-5), Option.None, Option.None, false, Option.None, 0)",
            f"assert {P}.registration_response_wait_hint_seconds(resp3, Option.None).is_none()",
        ]
    if kind == "10f.decision":
        (endpoint, status, reason, pending, blocked, challenge, login,
         paa, want) = fx["decisions"][case]
        status_lit = ("Option.None" if status is None else
                      f"Option.Some({P}.registration_response_status_from({q(status)}))")
        login_lit = 'Option.Some("99910000000")' if login else "Option.None"
        return [
            f"let resp = {P}.registration_response_model_new({status_lit}, "
            f"Option.Some({q(reason)}), {login_lit}, {b(challenge)}, "
            f"{P}.registration_wait_hints_new([]), Option.None, Option.None, "
            f"{opt_str(pending)}, {b(blocked)}, {opt_str(paa)}, 0)",
            f"assert {P}.RegistrationResponseDecision.code("
            f"{P}.registration_response_decision(resp, "
            f"{P}.RegistrationEndpointPath.{endpoint})) == {q(want)}",
        ]
    if kind == "10f.varint":
        data, want, want_len = fx["varints"][case]
        if want is None:
            return [f"assert {P}.history_read_varint({blit(data)}, 0).is_none()"]
        return [
            f"let read: (u64, u64) = match {P}.history_read_varint({blit(data)}, 0) {{ Option.Some(v) => v, Option.None => (0, 0) }}",
            f"assert read.0 == {want} && read.1 == {want_len}",
        ]
    if kind == "10f.tag":
        tag, want = fx["tags"][case]
        if want is None:
            return [f"assert {P}.history_decode_tag({tag}).is_none()"]
        return [
            f"let decoded: (u64, u64) = match {P}.history_decode_tag({tag}) {{ Option.Some(v) => v, Option.None => (0, 0) }}",
            f"assert decoded.0 == {want[0]} && decoded.1 == {want[1]}",
        ]
    if kind == "10f.skip_field":
        return [
            f"assert {P}.history_skip_field(0, [8, 150, 1], 1)? == 3",
            f"assert {P}.history_skip_field(1, {blit('00' * 9)}, 1)? == 9",
            f"assert {P}.history_skip_field(5, [0, 1, 2, 3, 4], 1)? == 5",
            f"assert {P}.history_skip_field(2, [0, 3, 97, 98, 99], 1)? == 5",
            f"assert {outcome_msg(f'{P}.history_skip_field(3, [0], 1)', 'HistorySyncError')} == \"Malformed protobuf: unknown wire type 3\"",
            f"assert {outcome_msg(f'{P}.history_skip_field(1, [0, 1], 1)', 'HistorySyncError')} == \"Malformed protobuf: fixed64 field overflows buffer: pos=1, len=8, buf=2\"",
            f"assert {outcome_msg(f'{P}.history_skip_field(2, [0, 9, 97], 1)', 'HistorySyncError')} == \"Malformed protobuf: length-delimited field overflows buffer: pos=2, len=9, buf=3\"",
        ]
    if kind == "10f.inflate":
        return [
            f"let inflated = {P}.history_inflate({blit(fx['history_zlib_hex'])}, {P}.HISTORY_SYNC_MAX_DECOMPRESSED)?",
            f"assert fx_vec_hex(inflated) == {q(fx['history_blob_hex'])}",
        ]
    if kind == "10f.inflate_errors":
        return [
            f"assert {outcome(f'{P}.history_inflate([1, 2, 3], 1024)', 'HistorySyncError')} == \"DecompressionError\"",
            f"assert {outcome(f'{P}.history_inflate({blit(fx['history_zlib_hex'])}, 8)', 'HistorySyncError')} == \"DecompressionError\"",
            f"assert {outcome(f'{P}.history_inflate([], 1024)', 'HistorySyncError')} == \"DecompressionError\"",
        ]
    if kind == "10f.extract_pushname":
        def entry(id_, name):
            a, b_ = id_.encode(), name.encode()
            return blit((bytes([10, len(a)]) + a + bytes([18, len(b_)])
                         + b_).hex())
        own = entry("15550000001@s.whatsapp.net", "Own Name")
        sentinel = entry("15550000001", "-")
        other = entry("15550000002@s.whatsapp.net", "Other")
        lid = entry("15550000001@lid", "Name")
        return [
            f"assert fx_opt_str({P}.history_extract_own_pushname({own}, \"15550000001\")) == \"Own Name\"",
            f"assert {P}.history_extract_own_pushname({sentinel}, \"15550000001\").is_none()",
            f"assert {P}.history_extract_own_pushname({other}, \"15550000001\").is_none()",
            f"assert {P}.history_extract_own_pushname({lid}, \"15550000001\").is_none()",
            f"assert {P}.history_extract_own_pushname([255, 255], \"15550000001\").is_none()",
        ]
    if kind == "10f.extract_lid":
        def lid_entry(pn, lid_):
            a, b_ = pn.encode(), lid_.encode()
            return blit((bytes([10, len(a)]) + a + bytes([18, len(b_)])
                         + b_).hex())
        entry = lid_entry("15550000001@s.whatsapp.net", "1001@lid")
        hosted = lid_entry("15550000001@hosted", "1001@hosted.lid")
        bad = lid_entry("1001@lid", "1002@lid")
        return [
            f"let mapping = match {P}.history_extract_lid_mapping({entry}) {{ Option.Some(v) => v, Option.None => {P}.HistoryLidMapping {{ phone_number: \"\", lid: \"\", source: {P}.HistoryLidMappingSource.Bulk }} }}",
            f"assert mapping.phone_number == \"15550000001\" && mapping.lid == \"1001\"",
            f"assert mapping.source == {P}.HistoryLidMappingSource.Bulk",
            f"assert {P}.history_extract_lid_mapping({hosted}).is_some()",
            f"assert {P}.history_extract_lid_mapping({bad}).is_none()",
            f"assert {P}.history_extract_lid_mapping([255]).is_none()",
        ]
    if kind == "10f.extract_conversation":
        conv = blit(_conversation_hex())
        group = blit(_group_conversation_hex())
        return [
            f"let meta = {P}.history_extract_conversation({conv}, 0)",
            f"assert meta.chat_id == \"15550000001@s.whatsapp.net\"",
            f"assert meta.messages == 2",
            f"let candidate = match meta.tc_candidate {{ Option.Some(v) => v, Option.None => {P}.TcTokenCandidate {{ id: \"\", tc_token: [], tc_token_timestamp: 0, tc_token_sender_timestamp: Option.None }} }}",
            f"assert candidate.tc_token == [7, 8, 9] && candidate.tc_token_timestamp == 1700000000",
            f"assert fx_opt_i64(match candidate.tc_token_sender_timestamp {{ Option.Some(v) => Option.Some(v.to_i64()), Option.None => Option.None }}) == 1699999000",
            f"let mapping = match meta.lid_mapping {{ Option.Some(v) => v, Option.None => {P}.HistoryLidMapping {{ phone_number: \"\", lid: \"\", source: {P}.HistoryLidMappingSource.Conversation }} }}",
            f"assert mapping.phone_number == \"15550000001\" && mapping.lid == \"1001\"",
            f"assert mapping.source == {P}.HistoryLidMappingSource.Conversation",
            f"let gmeta = {P}.history_extract_conversation({group}, 1)",
            f"assert gmeta.tc_candidate.is_none()",
        ]
    if kind == "10f.process_blob":
        return _process_lines(fx, retain="false") + [
            "assert result.compressed_bytes.is_none()",
        ]
    if kind == "10f.process_retain":
        return _process_lines(fx, retain="true") + [
            f"assert fx_opt_vec_hex(result.compressed_bytes) == {q(fx['history_zlib_hex'])}",
        ]
    if kind == "10f.process_call_budget":
        return [
            f"let result = {P}.history_process_compressed({blit(fx['history_call_blob_hex'])}, Option.None, false)?",
            "assert result.call_log_records == 0",
            f"let result2 = {P}.history_process_compressed({blit(fx['history_call_bytes_hex'])}, Option.None, false)?",
            "assert result2.call_log_records == 0",
        ]
    if kind == "10f.process_malformed":
        import zlib as _zlib
        bad_tag = _zlib.compress(b"\x00").hex()
        truncated = _zlib.compress(b"\x12\x09abc").hex()
        unknown_wt = _zlib.compress(b"\x0b\x00").hex()
        return [
            f"assert {outcome_msg(f'{P}.history_process_compressed({blit(bad_tag)}, Option.None, false)', 'HistorySyncError')} == \"Malformed protobuf: invalid protobuf tag: 0\"",
            f"assert {outcome(f'{P}.history_process_compressed({blit(truncated)}, Option.None, false)', 'HistorySyncError')} == \"MalformedProtobuf\"",
            f"assert {outcome(f'{P}.history_process_compressed({blit(unknown_wt)}, Option.None, false)', 'HistorySyncError')} == \"MalformedProtobuf\"",
            f"let empty = {P}.history_process_compressed({blit(_zlib.compress(b'').hex())}, Option.None, false)?",
            "assert empty.conversations_processed == 0 && empty.decompressed_size == 0",
        ]
    if kind == "10f.invariant.token_form":
        return [
            f"let material = {P}.android_token_material_from_derived({arr(7, 64)}, {arr(3, 16)}, [[1], [2]])?",
            f"let form = {P}.android_token_form_encoded(material, \"01234\")?",
            f"assert form.contains(\"+\") == false && form.contains(\"/\") == false",
            f"assert form.ends_with(\"%3D\")",
        ]
    if kind == "10f.invariant.form_encode_order":
        return [
            f"let form = {P}.registration_form_push_wire({P}.registration_form_new(), \"b\", \"2\")?",
            f"let form = {P}.registration_form_push_wire(form, \"a\", \"1\")?",
            f"assert {P}.registration_form_encode(form, [\"a\", \"b\"])? == \"a=1&b=2\"",
            f"assert {P}.registration_form_encode(form, [])? == \"b=2&a=1\"",
        ]
    if kind == "10f.invariant.history_dedupe":
        return [
            f"let result = {P}.history_process_compressed({blit(fx['history_zlib_hex'])}, Option.Some(\"15550000001\"), false)?",
            "assert result.lid_mappings.len() == 3",
            "assert result.lid_mappings[0].lid == \"1003\"",
            "assert result.lid_mappings[1].lid == \"1001\"",
            "assert result.lid_mappings[2].lid == \"1002\"",
        ]
    raise ValueError(f"unknown 10f check kind {kind}")


def _conversation_hex() -> str:
    def varint(value):
        out = bytearray()
        while True:
            byte = value & 0x7F
            value >>= 7
            if value:
                out.append(byte | 0x80)
            else:
                out.append(byte)
                return bytes(out)

    def fb(number, payload):
        return varint((number << 3) | 2) + varint(len(payload)) + payload

    def fv(number, value):
        return varint(number << 3) + varint(value)

    conv = fb(1, b"15550000001@s.whatsapp.net")
    conv += fb(2, fb(1, b"\x08\x01")) + fb(2, fb(1, b"\x08\x01"))
    conv += fb(21, b"\x07\x08\x09") + fv(22, 1700000000)
    conv += fv(28, 1699999000) + fb(42, b"1001@lid")
    return conv.hex()


def _group_conversation_hex() -> str:
    def varint(value):
        out = bytearray()
        while True:
            byte = value & 0x7F
            value >>= 7
            if value:
                out.append(byte | 0x80)
            else:
                out.append(byte)
                return bytes(out)

    def fb(number, payload):
        return varint((number << 3) | 2) + varint(len(payload)) + payload

    def fv(number, value):
        return varint(number << 3) + varint(value)

    conv = fb(1, b"120363000000000000@g.us") + fb(21, b"\x01") + fv(22, 5)
    return conv.hex()


def _process_lines(fx, retain):
    return [
        f"let result = {P}.history_process_compressed({blit(fx['history_zlib_hex'])}, Option.Some(\"15550000001\"), {retain})?",
        "assert result.conversations_processed == 3",
        "assert result.call_log_records == 2",
        "assert fx_opt_str(result.own_pushname) == \"Own Name\"",
        "assert fx_opt_vec_hex(result.nct_salt) == \"aabbcc\"",
        "assert result.tc_token_candidates.len() == 2",
        "assert result.tc_token_candidates[0].id == \"15550000001@s.whatsapp.net\"",
        "assert result.tc_token_candidates[1].id == \"1002@lid\"",
        "assert result.lid_mappings.len() == 3",
        f"assert result.decompressed_size == {len(bytes.fromhex(fx['history_blob_hex']))}",
        "assert result.msg_secret_records.len() == 0",
    ]
