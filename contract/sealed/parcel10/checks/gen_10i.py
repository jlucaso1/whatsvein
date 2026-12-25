#!/usr/bin/env python3
"""Harness generation for parcel 10 slice 10i checks.

Imported by run_checks.py; kinds are prefixed `10i.`. Fixture data is
fixtures/device_proto_adv_exchange_envelope.json. fx_fill32/fx_to_hex/
fx_opt_str/fx_vec_hex/fx_opt_vec_hex/fx_opt_key_hex/fx_jid_render
come from the run_checks prelude in the same generated harness.
"""

from __future__ import annotations

P = "parcel10_core"


def esc(s: str) -> str:
    return (s.replace("\\", "\\\\").replace('"', '\\"')
             .replace("$", "\\$").replace("\n", "\\n").replace("\t", "\\t")
             .replace("\r", "\\r"))


def q(s) -> str:
    return f'"{esc(str(s))}"'


def b(v) -> str:
    return "true" if v else "false"


def blit(hexs) -> str:
    data = bytes.fromhex(hexs) if hexs else b""
    return "[" + ", ".join(str(x) for x in data) + "]"


def opt_str(v) -> str:
    return "Option.None" if v is None else f"Option.Some({q(v)})"


def opt_u32(v) -> str:
    return "Option.None" if v is None else f"Option.Some({v})"


def opt_u64(v) -> str:
    return "Option.None" if v is None else f"Option.Some({v})"


def opt_bytes(hexs) -> str:
    return "Option.None" if hexs is None else f"Option.Some({blit(hexs)})"


def opt_key(hexs) -> str:
    return "Option.None" if hexs is None else f"Option.Some({blit(hexs)})"


def outcome(expr: str, err_type: str) -> str:
    return (f'try {{ let _v = {expr}?; "ok" }} '
            f'catch {{ e => {P}.{err_type}.code(e) }}')


def outcome_msg(expr: str, err_type: str) -> str:
    return (f'try {{ let _v = {expr}?; "ok" }} '
            f'catch {{ e => {P}.{err_type}.message(e) }}')


def primary_message(want: str) -> str:
    code, _, detail = want.partition(":")
    if code == "InvalidInput":
        return f"invalid primary linking input: {detail}"
    if code == "InvalidResponse":
        return f"invalid primary linking response: {detail}"
    if code == "CompanionKeyUnavailable":
        inner = "None" if detail == "None" else f"Some({detail})"
        return f"companion key bundle is unavailable ({inner})"
    return ""


def primary_outcome_lines(expr: str, want: str) -> list[str]:
    if want == "ok":
        return [f"let _v = {expr}?"]
    code = want.split(":", 1)[0]
    lines = [f"assert {outcome(expr, 'PrimaryLinkError')} == {q(code)}"]
    if ":" in want:
        lines.append(
            f"assert {outcome_msg(expr, 'PrimaryLinkError')} "
            f"== {q(primary_message(want))}")
    return lines


def jid_lit(j) -> str:
    return (f"{P}.make_jid({q(j['user'])}, {P}.Server.{j['server']}, "
            f"{j['agent']}, {j['device']}, {j['integrator']})")


def opt_jid(j) -> str:
    return "Option.None" if j is None else f"Option.Some({jid_lit(j)})"


def jid_list(js) -> str:
    return "[" + ", ".join(jid_lit(j) for j in js) + "]"


def mappings_lit(mappings) -> str:
    items = ", ".join(
        f"{P}.UsyncLidMapping {{ phone_number: {q(m['phone_number'])}, "
        f"lid: {q(m['lid'])} }}" for m in mappings)
    return f"[{items}]"


def adv_type_opt(name) -> str:
    if name is None:
        return "Option.None"
    return f"Option.Some({P}.AdvEncryptionType.{name})"


def params_lit(explicit, key_index=1, valid=(0, 1)) -> str:
    encoding = "Explicit" if explicit else "Omit"
    valid_lit = "[" + ", ".join(str(v) for v in valid) + "]"
    return (f"{P}.primary_identity_parameters_new(3, 100, {key_index}, "
            f"{valid_lit}, {P}.AdvDefaultEncoding.{encoding})")


def pair_lit(secret_hex, public_hex) -> str:
    return (f"{P}.curve_key_pair_new({blit(public_hex)}, "
            f"{blit(secret_hex)})")


def decoded_lit(current, valid) -> str:
    valid_lit = "[" + ", ".join(str(v) for v in valid) + "]"
    return (f"{P}.DecodedKeyIndex {{ raw_id: 3, timestamp: 100, "
            f"current_index: {current}, valid_indexes: {valid_lit} }}")


def pending_lit(c) -> str:
    return (f"{P}.PendingCompanion {{ reference: {blit(c['reference'])}, "
            f"own_accounts: {jid_list(c['own'])}, "
            f"peer_identity: {blit(c['peer'])}, "
            f"device_identity: {blit(c['issued_device_identity'])}, "
            f"key_index_list: {blit(c['issued_key_index_list'])} }}")


def acknowledged_lit(c) -> str:
    return (f"{P}.AcknowledgedCompanion {{ pending: {pending_lit(c)}, "
            f"device_jid: {jid_lit(c['device'])} }}")


def node_lit(node) -> str:
    attrs = "[" + ", ".join(
        f"{P}.StanzaAttr {{ key: {q(k)}, value: {q(v)} }}"
        for k, v in node["attrs"]) + "]"
    if node["content"] is not None:
        return (f"{P}.stanza_bytes_node({q(node['tag'])}, {attrs}, "
                f"{blit(node['content'])})")
    children = "[" + ", ".join(node_lit(ch) for ch in node["children"]) + "]"
    return f"{P}.stanza_node({q(node['tag'])}, {attrs}, {children})"


def device_info_lit(triple) -> str:
    device_id, key_index, hosted = triple
    return (f"{P}.DeviceInfo.with_hosting("
            f"{P}.device_info_new({device_id}, {opt_u32(key_index)}), "
            f"{b(hosted)})")


def device_infos_lit(triples) -> str:
    return "[" + ", ".join(device_info_lit(t) for t in triples) + "]"


def record_lit(record) -> str:
    user, devices, timestamp, phash, raw_id = record
    return (f"{P}.DeviceListRecord {{ user: {q(user)}, "
            f"devices: {device_infos_lit(devices)}, "
            f"timestamp: {timestamp}, phash: {opt_str(phash)}, "
            f"raw_id: {opt_u32(raw_id)} }}")


def lookup_lit(lookup) -> str:
    code, first, second = lookup
    if second is None:
        return f"{P}.UserLookupKeys.{code}({q(first)})"
    return f"{P}.UserLookupKeys.{code}({q(first)}, {q(second)})"


def gen_10i(fx, check) -> list[str]:
    kind, case = check["kind"], check["case"]
    if kind == "10i.constants":
        c = fx["constants"]
        return [
            f"assert {P}.CURVE_PUBLIC_KEY_LEN == {c['public_len']}",
            f"assert {P}.CURVE_SERIALIZED_KEY_LEN == {c['serialized_len']}",
            f"assert {P}.CURVE_KEY_TYPE_DJB == {c['key_type']}",
            f"assert {P}.PROTO_MAX_FIELD_NUMBER == {c['max_field']}",
            f"assert {P}.PROTO_DECODE_DEPTH == {c['depth']}",
            f"assert {P}.PAIR_CODE_PBKDF2_ITERATIONS "
            f"== {c['pbkdf2_iterations']}",
            f"assert {P}.PAIR_CODE_SALT_SIZE == {c['salt_size']}",
            f"assert {P}.PAIR_CODE_IV_SIZE == {c['iv_size']}",
            f"assert {P}.PAIR_CODE_WRAPPED_EPHEMERAL_LEN "
            f"== {c['wrapped_ephemeral']}",
            f"assert {P}.PAIR_CODE_WRAPPED_BUNDLE_LEN "
            f"== {c['wrapped_bundle']}",
            f"assert {P}.COMPANION_PROOF_MAX_BYTES == {c['proof_max']}",
            f"assert {P}.REGISTRATION_FORM_LIMIT == {c['form_limit']}",
            f"assert {P}.SIGNED_BOUND_PHASH_MARKER "
            f"== {q(c['signed_marker'])}",
        ]
    if kind == "10i.public_from_secret":
        c = fx["public_from_secret"][case]
        return [
            f"let pair = {P}.curve_key_pair_from_secret({blit(c['secret'])})",
            f"assert fx_to_hex(pair.public) == {q(c['public'])}",
            f"assert {P}.curve_key_pair_matches(pair)",
            f"assert fx_to_hex({P}.curve_public_key({blit(c['secret'])})) "
            f"== {q(c['public'])}",
        ]
    if kind == "10i.agreement":
        c = fx["agreement"][case]
        return [
            f"assert fx_to_hex({P}.curve_agreement({blit(c['secret'])}, "
            f"{blit(c['peer'])} )?) == {q(c['shared'])}",
            f"assert fx_to_hex({P}.curve_agreement("
            f"{blit(c['reverse_secret'])}, {blit(c['reverse_peer'])} )?) "
            f"== {q(c['shared'])}",
        ]
    if kind == "10i.agreement_low_order":
        c = fx["agreement_low_order"][case]
        expr = (f"{P}.curve_agreement({blit(c['secret'])}, "
                f"{blit(c['peer'])})")
        return [f"assert {outcome(expr, 'CurveKeyError')} == \"Crypto\""]
    if kind == "10i.clamp":
        c = fx["clamp"][case]
        return [
            f"assert fx_to_hex({P}.curve_clamp({blit(c['raw'])})) "
            f"== {q(c['clamped'])}",
            f"let pair = {P}.curve_key_pair_generate({blit(c['raw'])})",
            f"assert fx_to_hex(pair.secret) == {q(c['clamped'])}",
            f"assert {P}.curve_key_pair_matches(pair)",
        ]
    if kind == "10i.parse_public":
        c = fx["parse_public"][case]
        if c["want"] == "ok":
            return [
                f"assert fx_to_hex({P}.curve_public_from_djb("
                f"{blit(c['data'])} )?) == {q(c['data'])}",
                f"assert fx_to_hex({P}.curve_private_deserialize("
                f"{blit(c['data'])} )?) == {q(c['data'])}",
                f"assert fx_vec_hex({P}.curve_public_serialize("
                f"{blit(c['data'])})) == {q('05' + c['data'])}",
            ]
        if c["want"] == "serialized_raw_invalid":
            expr = f"{P}.curve_public_from_djb({blit(c['data'])})"
            return [
                f"assert fx_to_hex({P}.curve_public_deserialize("
                f"{blit(c['data'])} )?) == {q(c['data'][2:])}",
                f"assert {outcome(expr, 'CurveKeyError')} "
                f"== \"InvalidKey\"",
            ]
        if c["want"] == "serialized":
            return [
                f"assert fx_to_hex({P}.curve_public_deserialize("
                f"{blit(c['data'])} )?) == {q(c['data'][2:])}",
            ]
        expr = f"{P}.curve_public_deserialize({blit(c['data'])})"
        lines = [f"assert {outcome(expr, 'CurveKeyError')} "
                 f"== {q(c['want'])}"]
        if len(bytes.fromhex(c["data"])) != 32:
            expr2 = f"{P}.curve_public_from_djb({blit(c['data'])})"
            lines.append(
                f"assert {outcome(expr2, 'CurveKeyError')} == \"InvalidKey\"")
        return lines
    if kind == "10i.sign_exact":
        c = fx["sign_exact"][case]
        return [
            f"let sig = {P}.xeddsa_sign({blit(c['secret'])}, "
            f"{blit(c['message'])}, {blit(c['randomness'])})",
            f"assert fx_to_hex(sig) == {q(c['signature'])}",
            f"assert {P}.xeddsa_verify({blit(c['public'])}, "
            f"{blit(c['message'])}, sig)",
        ]
    if kind == "10i.verify":
        c = fx["verify"][case]
        return [
            f"assert {P}.xeddsa_verify({blit(c['public'])}, "
            f"{blit(c['message'])}, {blit(c['signature'])}) "
            f"== {b(c['want'])}",
        ]
    if kind == "10i.curve_errors":
        c = fx["curve_errors"][case]
        return [
            f"assert {P}.CurveKeyError.code({P}.CurveKeyError.{c['name']}) "
            f"== {q(c['name'])}",
            f"assert {P}.CurveKeyError.message("
            f"{P}.CurveKeyError.{c['name']}) == {q(c['message'])}",
        ]
    if kind == "10i.aes_gcm":
        c = fx["aes_gcm"][case]
        return [
            f"let sealed = {P}.aes256_gcm_seal({blit(c['key'])}, "
            f"{blit(c['nonce'])}, {blit(c['aad'])}, {blit(c['plain'])} )?",
            f"assert fx_vec_hex(sealed) == {q(c['sealed'])}",
            f"assert fx_vec_hex({P}.aes256_gcm_open({blit(c['key'])}, "
            f"{blit(c['nonce'])}, {blit(c['aad'])}, sealed)?) "
            f"== {q(c['plain'])}",
        ]
    if kind == "10i.aes_ctr":
        c = fx["aes_ctr"][case]
        return [
            f"let out = {P}.aes256_ctr_apply({blit(c['key'])}, "
            f"{blit(c['iv'])}, {blit(c['data'])})",
            f"assert fx_vec_hex(out) == {q(c['out'])}",
            f"assert fx_vec_hex({P}.aes256_ctr_apply({blit(c['key'])}, "
            f"{blit(c['iv'])}, out)) == {q(c['data'])}",
        ]
    if kind == "10i.hkdf":
        c = fx["hkdf"][case]
        salt = opt_bytes(c["salt"])
        return [
            f"assert fx_vec_hex({P}.hkdf_sha256({blit(c['ikm'])}, {salt}, "
            f"{blit(c['info'])}, {c['length']})?) == {q(c['out'])}",
        ]
    if kind == "10i.hmac":
        c = fx["hmac"][case]
        return [
            f"assert fx_to_hex({P}.hmac_sha256_two_part({blit(c['key'])}, "
            f"{blit(c['first'])}, {blit(c['second'])})) == {q(c['out'])}",
            f"assert fx_to_hex({P}.hmac_sha256_parts({blit(c['key'])}, "
            f"[{blit(c['first'])}, {blit(c['second'])}])) == {q(c['out'])}",
        ]
    if kind == "10i.adv_prefixes":
        c = fx["adv_prefixes"][case]
        device_type = adv_type_opt(c["device_type"])
        return [
            f"assert fx_vec_hex({P}.adv_account_signature_prefix("
            f"{device_type})) == {q(c['account'])}",
            f"assert fx_vec_hex({P}.adv_device_signature_prefix(false)) "
            f"== {q(c['device'])}",
            f"assert fx_vec_hex({P}.adv_device_signature_prefix(true)) "
            f"== {q(c['hosted_device'])}",
            f"assert fx_vec_hex({P}.adv_key_index_signature_prefix()) "
            f"== \"0602\"",
        ]
    if kind == "10i.adv_types":
        c = fx["adv_types"][case]
        return [
            f"assert {P}.adv_encryption_type_code("
            f"{P}.AdvEncryptionType.{c['name']}) == {q(c['code'])}",
            f"assert {P}.AdvEncryptionType.wire("
            f"{P}.AdvEncryptionType.{c['name']}) == {c['value']}",
            f"assert {P}.AdvEncryptionType.parse_known({c['value']}) "
            f"== Option.Some({P}.AdvEncryptionType.{c['name']})",
        ]
    if kind == "10i.adv_proto":
        c = fx["adv_proto"][case]
        data = blit(c["bytes"])
        if c["kind"] == "device_identity":
            return [
                f"let v = {P}.adv_device_identity_decode({data})?",
                'let raw = match v.raw_id { Option.Some(x) => "${x}", '
                'Option.None => "-" }',
                'let ts = match v.timestamp { Option.Some(x) => "${x}", '
                'Option.None => "-" }',
                'let key = match v.key_index { Option.Some(x) => "${x}", '
                'Option.None => "-" }',
                f"let acct = match v.account_type {{ Option.Some(t) => "
                f"{P}.adv_encryption_type_code(t), Option.None => \"-\" }}",
                f"let dev = match v.device_type {{ Option.Some(t) => "
                f"{P}.adv_encryption_type_code(t), Option.None => \"-\" }}",
                f'assert "raw=${{raw}} ts=${{ts}} key=${{key}} '
                f'acct=${{acct}} dev=${{dev}}" == {q(c["summary"])}',
                f"assert fx_vec_hex({P}.adv_device_identity_encode(v)) "
                f"== {q(c['bytes'])}",
            ]
        if c["kind"] == "key_index_list":
            lines = [
                f"let v = {P}.adv_key_index_list_decode({data})?",
                'let raw = match v.raw_id { Option.Some(x) => "${x}", '
                'Option.None => "-" }',
                'let ts = match v.timestamp { Option.Some(x) => "${x}", '
                'Option.None => "-" }',
                'let cur = match v.current_index { Option.Some(x) => '
                '"${x}", Option.None => "-" }',
                "let valid: Vec<u64> = []",
                "for index in v.valid_indexes { valid.push(index.to_u64()) }",
                f"let acct = match v.account_type {{ Option.Some(t) => "
                f"{P}.adv_encryption_type_code(t), Option.None => \"-\" }}",
                f'assert "raw=${{raw}} ts=${{ts}} cur=${{cur}} '
                f'valid=${{{P}.u64_list_join(valid, ",")}} acct=${{acct}}" '
                f"== {q(c['summary'])}",
            ]
            if "cur=-" not in c["summary"]:
                lines.append(
                    f"assert fx_vec_hex({P}.adv_key_index_list_encode(v)) "
                    f"== {q(c['bytes'])}")
            return lines
        if c["kind"] == "signed_device_identity":
            return [
                f"let v = {P}.adv_signed_device_identity_decode({data})?",
                'let details = match v.details { Option.Some(x) => '
                '"${x.len()}", Option.None => "-" }',
                'let key = match v.account_signature_key { Option.Some(x) '
                '=> "${x.len()}", Option.None => "-" }',
                'let sig = match v.account_signature { Option.Some(x) => '
                '"${x.len()}", Option.None => "-" }',
                'let devsig = match v.device_signature { Option.Some(x) '
                '=> "${x.len()}", Option.None => "-" }',
                f'assert "details=${{details}} key=${{key}} sig=${{sig}} '
                f'devsig=${{devsig}}" == {q(c["summary"])}',
                f"assert fx_vec_hex("
                f"{P}.adv_signed_device_identity_encode(v)) "
                f"== {q(c['bytes'])}",
            ]
        return [
            f"let v = {P}.adv_signed_device_identity_hmac_decode({data})?",
            'let details = match v.details { Option.Some(x) => '
            '"${x.len()}", Option.None => "-" }',
            'let mac = match v.hmac { Option.Some(x) => "${x.len()}", '
            'Option.None => "-" }',
            f"let acct = match v.account_type {{ Option.Some(t) => "
            f"{P}.adv_encryption_type_code(t), Option.None => \"-\" }}",
            f'assert "details=${{details}} hmac=${{mac}} '
            f'acct=${{acct}}" == {q(c["summary"])}',
            f"assert fx_vec_hex("
            f"{P}.adv_signed_device_identity_hmac_encode(v)) "
            f"== {q(c['bytes'])}",
        ]
    if kind == "10i.validate_adv":
        c = fx["validate_adv"][case]
        return [
            f"assert {P}.AdvValidation.code("
            f"{P}.validate_adv_with_identity_key({blit(c['bytes'])}, "
            f"{blit(c['fetched'])}, {opt_key(c['fallback'])}, "
            f"{jid_lit(c['device'])})) == {q(c['want'])}",
        ]
    if kind == "10i.key_index_verify":
        c = fx["key_index_verify"][case]
        lines = [
            f"let verified = {P}.verify_key_index_list_typed("
            f"{blit(c['bytes'])}, {blit(c['key'])})",
            f"assert verified.is_some() == {b(c['want'])}",
        ]
        if c["want"]:
            lines += [
                "let v = match verified { Option.Some(x) => x, "
                "Option.None => "
                f"{P}.VerifiedKeyIndexList {{ decoded: "
                f"{decoded_lit(0, [])}, account_type: Option.None }} }}",
                f"assert {P}.decoded_key_index_summary(v.decoded) "
                f"== {q(c['summary'])}",
            ]
            if c["account_type"] is None:
                lines.append("assert v.account_type.is_none()")
            else:
                lines.append(
                    f"let acct = match v.account_type {{ Option.Some(t) "
                    f"=> {P}.adv_encryption_type_code(t), "
                    f"Option.None => \"-\" }}")
                lines.append(f"assert acct == {q(c['account_type'])}")
        return lines
    if kind == "10i.key_index_hosted":
        c = fx["key_index_hosted"][case]
        lines = [
            f"let verified = {P}.verify_hosted_key_index_list("
            f"{blit(c['bytes'])})",
            f"assert verified.is_some() == {b(c['want'])}",
        ]
        if c["want"]:
            lines += [
                "let pair = match verified { Option.Some(x) => x, "
                f"Option.None => ({decoded_lit(0, [])}, fx_fill32(0)) }}",
                f"assert {P}.decoded_key_index_summary(pair.0) "
                f"== {q(c['summary'])}",
                f"assert fx_to_hex(pair.1) == {q(c['key'])}",
            ]
        return lines
    if kind == "10i.decode_key_index":
        c = fx["decode_key_index"][case]
        lines = [
            f"let decoded = {P}.decode_key_index_list({blit(c['bytes'])})",
        ]
        if c["summary"] is None:
            lines.append("assert decoded.is_none()")
        else:
            lines += [
                "let v = match decoded { Option.Some(x) => x, "
                f"Option.None => {decoded_lit(0, [])} }}",
                f"assert {P}.decoded_key_index_summary(v) "
                f"== {q(c['summary'])}",
            ]
        return lines
    if kind == "10i.filter_devices":
        c = fx["filter_devices"][case]
        devices = "[" + ", ".join(
            f"{P}.device_info_new({d[0]}, {opt_u32(d[1])})"
            for d in c["devices"]) + "]"
        lines = [
            f"let out = {P}.filter_devices_by_key_index({devices}, "
            f"{decoded_lit(c['current'], c['valid'])})",
            f"assert out.len() == {len(c['want'])}",
        ]
        for i, want in enumerate(c["want"]):
            lines.append(f"assert out[{i}].device_id() == {want}")
        return lines
    if kind == "10i.key_index_valid":
        c = fx["key_index_valid"][case]
        return [
            f"assert {P}.is_key_index_valid({opt_u32(c['index'])}, "
            f"{decoded_lit(c['current'], c['valid'])}) "
            f"== {b(c['want'])}",
        ]
    if kind == "10i.account_type_changed":
        c = fx["account_type_changed"][case]
        stored = adv_type_opt(c["stored"])
        incoming = adv_type_opt(c["incoming"])
        return [
            f"assert {P}.adv_encryption_type_code("
            f"{P}.effective_adv_account_type({incoming})) "
            f"== {q({'E2ee': 'E2EE', 'Hosted': 'HOSTED', 'NonE2ee': 'NON_E2EE'}[c['effective']])}",
            f"assert {P}.notification_adv_account_type_changed("
            f"{stored}, {incoming}) == {b(c['notification'])}",
            f"assert {P}.usync_adv_account_type_changed("
            f"{stored}, {incoming}) == {b(c['usync'])}",
        ]
    if kind == "10i.build_key_index":
        c = fx["build_key_index"][case]
        return [
            f"assert fx_vec_hex({P}.build_signed_key_index_list("
            f"{pair_lit(c['primary_secret'], c['primary_public'])}, "
            f"{params_lit(c['explicit'])}, {blit(c['randomness'])} )?) "
            f"== {q(c['want'])}",
        ]
    if kind == "10i.build_companion":
        c = fx["build_companion"][case]
        return [
            f"let built = {P}.build_signed_companion_identity("
            f"{pair_lit(c['primary_secret'], c['primary_public'])}, "
            f"{blit(c['companion'])}, {blit(c['adv_secret'])}, "
            f"{params_lit(c['explicit'])}, {blit(c['randomness'])}, "
            f"{blit(c['key_index_randomness'])} )?",
            f"assert fx_vec_hex(built.device_identity) "
            f"== {q(c['device_identity'])}",
            f"assert fx_vec_hex(built.key_index_list) "
            f"== {q(c['key_index_list'])}",
        ]
    if kind == "10i.build_companion_errors":
        c = fx["build_companion_errors"][case]
        primary_public = c["companion"] if c["mismatch"] else None
        # Primary pair is the fixture primary unless mismatch is set,
        # in which case the companion public stands in as a wrong
        # public for the same secret.
        secret = None
        # Recover the primary secret/public from build_companion case 0.
        base = fx["build_companion"][0]
        secret = base["primary_secret"]
        public = primary_public or base["primary_public"]
        expr = (f"{P}.build_signed_companion_identity("
                f"{pair_lit(secret, public)}, {blit(c['companion'])}, "
                f"fx_fill32(7), "
                f"{params_lit(False, c['key_index'], c['valid'])}, "
                f"{blit('05' * 64)}, {blit('06' * 64)})")
        return primary_outcome_lines(expr, c["want"])
    if kind == "10i.verify_proof":
        c = fx["verify_proof"][case]
        expr = (f"{P}.verify_companion_proof("
                f"{P}.SignedCompanionIdentity {{ device_identity: "
                f"{blit(c['issued_device_identity'])}, key_index_list: "
                f"{blit(c['issued_key_index_list'])} }}, "
                f"{blit(c['proof'])}, {blit(c['companion'])}, "
                f"[{jid_lit(c['own'])}], {jid_lit(c['device'])})")
        return primary_outcome_lines(expr, c["want"])
    if kind == "10i.validate_primary":
        c = fx["validate_primary"][case]
        expr = (f"{P}.validate_primary_account_identity_with_profile("
                f"{blit(c['bytes'])}, {blit(c['primary'])}, "
                f"{jid_lit(c['own'])}, "
                f"{P}.PrimarySelfIdentityProfile.{c['profile']})")
        return primary_outcome_lines(expr, c["want"])
    if kind == "10i.pair_derive":
        c = fx["pair_derive"][case]
        return [
            f"assert fx_to_hex({P}.pair_code_derive_key({q(c['code'])}, "
            f"{blit(c['salt'])})) == {q(c['key'])}",
        ]
    if kind == "10i.pair_wrap":
        c = fx["pair_wrap"][case]
        return [
            f"let wrapped = {P}.pair_code_wrap_ephemeral_pub("
            f"{blit(c['public'])}, {q(c['code'])}, {blit(c['salt'])}, "
            f"{blit(c['iv'])})",
            f"assert fx_vec_hex(wrapped) == {q(c['wrapped'])}",
            f"assert fx_to_hex({P}.pair_code_unwrap_ephemeral_pub("
            f"wrapped, {q(c['code'])} )?) == {q(c['public'])}",
        ]
    if kind == "10i.pair_unwrap_errors":
        c = fx["pair_unwrap_errors"][case]
        expr = (f"{P}.pair_code_unwrap_ephemeral_pub("
                f"{blit(c['wrapped'])}, {q(c['code'])})")
        return primary_outcome_lines(expr, c["want"])
    if kind == "10i.prepare_hello":
        c = fx["prepare_hello"][case]
        expr = (f"{P}.prepare_primary_hello({q(c['code'])}, "
                f"{blit(c['wrapped_companion'])}, "
                f"{pair_lit(c['primary_secret'], c['primary_public'])}, "
                f"{blit(c['salt'])}, {blit(c['iv'])})")
        if c["want"] != "ok":
            return primary_outcome_lines(expr, c["want"])
        lines = [f"let hello = {expr}?"]
        if c["wrapped"] is not None:
            lines.append(
                f"assert fx_vec_hex(hello.wrapped_ephemeral) "
                f"== {q(c['wrapped'])}")
        else:
            lines.append("assert hello.wrapped_ephemeral.len() == 80")
        lines.append(
            f"assert fx_to_hex(hello.shared_ephemeral) "
            f"== {q(c['shared'])}")
        return lines
    if kind == "10i.seal_bundle":
        c = fx["seal_bundle"][case]
        return [
            f"assert fx_vec_hex({P}.pair_code_seal_bundle("
            f"{blit(c['shared'])}, {blit(c['salt'])}, {blit(c['nonce'])}, "
            f"{blit(c['companion'])}, {blit(c['primary'])}, "
            f"{blit(c['material'])} )?) == {q(c['bundle'])}",
        ]
    if kind == "10i.complete_hello":
        c = fx["complete_hello"][case]
        hello = (f"{P}.PrimaryHello {{ wrapped_ephemeral: [], "
                 f"shared_ephemeral: {blit(c['shared'])} }}")
        expr = (f"{P}.primary_hello_complete({hello}, "
                f"{blit(c['bundle'])}, {blit(c['companion'])}, "
                f"{pair_lit(c['primary_secret'], c['primary_public'])})")
        if c["want"] != "ok":
            return primary_outcome_lines(expr, c["want"])
        return [f"assert fx_to_hex({expr}?) == {q(c['secret'])}"]
    if kind == "10i.proof_spec_new":
        c = fx["proof_spec_new"][case]
        expr = (f"{P}.companion_proof_spec_new({acknowledged_lit(c)}, "
                f"{blit(c['spec_reference'])}, {blit(c['spec_primary'])})")
        if c["want"] != "ok":
            return primary_outcome_lines(expr, c["want"])
        return [
            f"let spec = {expr}?",
            f"assert {P}.companion_proof_spec_is_target(spec.clone(), "
            f"{jid_lit(c['device'])})",
            f"assert {P}.companion_proof_spec_is_target(spec.clone(), "
            f"{jid_lit(c['own'][0])}) == false",
            f"let identities = {P}.companion_proof_account_identities(spec)",
            "assert identities.len() == 2",
            f"assert identities[0].0.render() "
            f"== \"99910000000:7@s.whatsapp.net\"",
            f"assert identities[1].0.render() "
            f"== \"100000000000001:7@lid\"",
            f"assert fx_to_hex(identities[0].1) == {q(c['primary'])}",
        ]
    if kind == "10i.acknowledged_verify":
        c = fx["acknowledged_verify"][case]
        expr = (f"{P}.acknowledged_companion_verify("
                f"{acknowledged_lit(c)}, {blit(c['verify_reference'])}, "
                f"{jid_lit(c['verify_device'])}, "
                f"{blit(c['verify_proof'])})")
        if c["want"] != "ok":
            return primary_outcome_lines(expr, c["want"])
        return [
            f"let verified = {expr}?",
            f"assert verified.device_jid.render() "
            f"== \"99910000000:7@s.whatsapp.net\"",
            f"assert fx_to_hex(verified.peer_identity) == {q(c['peer'])}",
            f"assert fx_vec_hex(verified.proof) == {q(c['proof'])}",
        ]
    if kind == "10i.proof_parse":
        c = fx["proof_parse"][case]
        users = []
        for user in c["users"]:
            users.append(
                f"{P}.CompanionProofUser {{ jid: {jid_lit(user['jid'])}, "
                f"error_code: {opt_u64(user['error_code'])}, "
                f"bundle_identity: {opt_key(user['bundle_identity'])}, "
                f"proof: {opt_bytes(user['proof'])} }}")
        response = (f"{P}.CompanionProofResponse {{ "
                    f"has_list: {b(c['has_list'])}, "
                    f"malformed: {b(c['malformed'])}, "
                    f"users: [{', '.join(users)}] }}")
        spec_expr = (f"{P}.companion_proof_spec_new("
                     f"{acknowledged_lit(c)}, {blit(c['reference'])}, "
                     f"{blit(c['primary'])})?")
        expr = f"{P}.companion_proof_parse_response(spec, {response})"
        lines = [f"let spec = {spec_expr}"]
        if c["want"] != "ok":
            return lines + primary_outcome_lines(expr, c["want"])
        return lines + [
            f"let verified = {expr}?",
            f"assert verified.device_jid.render() "
            f"== \"99910000000:7@s.whatsapp.net\"",
            f"assert fx_to_hex(verified.peer_identity) == {q(c['peer'])}",
        ]
    if kind == "10i.envelope_seal":
        c = fx["envelope_seal"][case]
        return [
            f"let envelope = {P}.ephemeral_registration_key_seal("
            f"{blit(c['secret'])}, {blit(c['server'])}, "
            f"{blit(c['plain'])} )?",
            f"assert fx_vec_hex(envelope.wire) == {q(c['wire'])}",
            f"assert envelope.encoded == {q(c['encoded'])}",
            f"assert {P}.registration_envelope_encoded(envelope) "
            f"== {q(c['encoded'])}",
        ]
    if kind == "10i.envelope_errors":
        c = fx["envelope_errors"][case]
        lines = [
            f"let plain: Vec<u8> = []",
            f"for i in 0..{c['plain_len']} {{ plain.push(120) }}",
        ]
        expr = (f"{P}.ephemeral_registration_key_seal("
                f"{blit(c['secret'])}, {blit(c['server'])}, plain)")
        if c["want"] == "ok":
            lines += [
                f"let envelope = {expr}?",
                f"assert envelope.wire.len() == {32 + c['plain_len'] + 16}",
            ]
        else:
            lines.append(
                f"assert {outcome(expr, 'RegistrationWireError')} "
                f"== {q(c['want'])}")
        return lines
    if kind == "10i.envelope_open":
        c = fx["envelope_open"][case]
        expr = (f"{P}.registration_envelope_open("
                f"{blit(c['recipient_secret'])}, {blit(c['wire'])})")
        if c["want"] != "ok":
            return [
                f"assert {outcome(expr, 'RegistrationWireError')} "
                f"== {q(c['want'])}"]
        return [f"assert fx_vec_hex({expr}?) == {q(c['plain'])}"]
    if kind == "10i.envelope_decode_wire":
        c = fx["envelope_decode_wire"][case]
        expr = f"{P}.registration_envelope_decode_wire({q(c['encoded'])})"
        if c["wire"] is None:
            return [
                f"assert {outcome(expr, 'RegistrationWireError')} "
                f"== \"Crypto\""]
        return [f"assert fx_vec_hex({expr}?) == {q(c['wire'])}"]
    if kind == "10i.wire_fields":
        c = fx["wire_fields"][case]
        return [
            f"assert {P}.proto_field_summary("
            f"{P}.proto_read_fields({blit(c['data'])} )?) "
            f"== {q(c['summary'])}",
        ]
    if kind == "10i.wire_errors":
        c = fx["wire_errors"][case]
        expr = f"{P}.proto_read_fields({blit(c['data'])})"
        return [
            f"assert {outcome(expr, 'ProtoDecodeError')} "
            f"== {q(c['want'])}"]
    if kind == "10i.varint_encode":
        c = fx["varint_encode"][case]
        return [
            f"assert fx_vec_hex({P}.proto_encode_varint({c['value']})) "
            f"== {q(c['bytes'])}",
        ]
    if kind == "10i.packed_u32":
        c = fx["packed_u32"][case]
        lines = [
            f"let values = {P}.proto_get_packed_u32("
            f"{P}.proto_read_fields({blit(c['data'])} )?, {c['num']})?",
            f"assert values.len() == {len(c['want'])}",
        ]
        for i, want in enumerate(c["want"]):
            lines.append(f"assert values[{i}] == {want}")
        return lines
    if kind == "10i.padding":
        c = fx["padding"][case]
        expr = f"{P}.unpad_message({blit(c['data'])}, {c['version']})"
        if c["want"] == "ok":
            return [
                f"assert {P}.unpadded_message_len({blit(c['data'])}, "
                f"{c['version']})? == {c['len']}",
                f"assert ({expr}?).len() == {c['len']}",
            ]
        code = c["want"].split(":", 1)[0]
        lines = [
            f"assert {outcome(expr, 'PaddingError')} == {q(code)}"]
        if ":" in c["want"]:
            detail = c["want"].split(":", 1)[1]
            lines.append(
                f"assert {outcome_msg(expr, 'PaddingError')} "
                f"== {q('invalid padding length: ' + detail)}")
        return lines
    if kind == "10i.field_names":
        c = fx["field_names"][case]
        return [
            f"assert fx_opt_str({P}.message_field_name({c['num']})) "
            f"== {q(c['name'] or '<none>')}",
        ]
    if kind == "10i.type_names":
        c = fx["type_names"][case]
        fn = {"protocol": "protocol_message_type_name",
              "secret": "secret_enc_type_name",
              "peer": "peer_request_type_name"}[c["kind"]]
        return [
            f"assert fx_opt_str({P}.{fn}({c['value']})) "
            f"== {q(c['name'] or '<none>')}",
        ]
    if kind == "10i.decode_message":
        c = fx["decode_message"][case]
        return [
            f"assert {P}.proto_message_summary("
            f"{P}.decode_message_proto({blit(c['data'])} )?) "
            f"== {q(c['summary'])}",
        ]
    if kind == "10i.decode_message_errors":
        c = fx["decode_message_errors"][case]
        expr = f"{P}.decode_message_proto({blit(c['data'])})"
        return [
            f"assert {outcome(expr, 'ProtoDecodeError')} "
            f"== {q(c['want'])}"]
    if kind == "10i.decode_plaintext":
        c = fx["decode_plaintext"][case]
        expr = (f"{P}.decode_plaintext({blit(c['data'])}, "
                f"{c['version']})")
        if c["want"] == "ok":
            return [
                f"assert {P}.proto_message_summary({expr}?) "
                f"== {q(c['summary'])}"]
        code, _, inner = c["want"].partition(":")
        if code == "Padding":
            message = "invalid padding bytes"
        else:
            message = ("Failed to decode decrypted plaintext: "
                       "invalid field number")
        return [
            f"assert {outcome(expr, 'PlaintextDecodeError')} "
            f"== {q(code)}",
            f"assert {outcome_msg(expr, 'PlaintextDecodeError')} "
            f"== {q(message)}",
        ]
    if kind == "10i.classify_decoded":
        c = fx["classify_decoded"][case]
        return [
            f"let msg = {P}.decode_message_proto({blit(c['data'])} )?",
            f"assert {P}.stanza_type_from_message(msg.clone()) "
            f"== {q(c['stanza'])}",
            f"assert fx_opt_str({P}.media_type_from_message(msg.clone())) "
            f"== {q(c['media'] or '<none>')}",
            f"assert {P}.should_hide_decrypt_fail(msg) "
            f"== {b(c['hide'])}",
        ]
    if kind == "10i.usync_parse":
        c = fx["usync_parse"][case]
        expr = (f"{P}.parse_user_devices_response("
                f"{node_lit(c['response'])}, {b(c['require'])})")
        if c["error"] is not None:
            return [
                f"assert {outcome(expr, 'UsyncResponseError')} "
                f"== {q(c['error'])}"]
        lines = [
            f"let lists = {expr}?",
            f"assert lists.len() == {len(c['want'])}",
        ]
        for i, want in enumerate(c["want"]):
            lines.append(
                f"assert {P}.user_device_list_summary(lists[{i}].clone()) "
                f"== {q(want)}")
        return lines
    if kind == "10i.usync_flat":
        c = fx["usync_flat"][case]
        return [
            f"assert {P}.jid_list_renders("
            f"{P}.parse_user_devices_flat({node_lit(c['response'])} )?) "
            f"== {q(','.join(c['want']))}",
        ]
    if kind == "10i.lid_mapping":
        c = fx["lid_mapping"][case]
        lines = [
            f"let mapping = {P}.project_lid_mapping("
            f"{jid_lit(c['user'])}, {opt_jid(c['pn'])}, "
            f"{opt_jid(c['lid'])})",
        ]
        if c["want"] is None:
            lines.append("assert mapping.is_none()")
        else:
            lines += [
                "let m = match mapping { Option.Some(x) => x, "
                f"Option.None => {P}.UsyncLidMapping "
                "{ phone_number: \"-\", lid: \"-\" } }",
                f"assert m.phone_number == {q(c['want'][0])}",
                f"assert m.lid == {q(c['want'][1])}",
            ]
        return lines
    if kind == "10i.lookup_keys":
        c = fx["lookup_keys"][case]
        return [
            f"let keys = {P}.resolve_lookup_keys({q(c['user'])}, "
            f"{opt_str(c['pn_for_lid'])}, {opt_str(c['lid_for_pn'])})",
            f"assert {P}.UserLookupKeys.code(keys.clone()) "
            f"== {q(c['code'])}",
            f"assert {P}.str_list_join("
            f"{P}.user_lookup_all_keys(keys.clone()), \",\") "
            f"== {q(','.join(c['keys']))}",
            f"assert {P}.user_lookup_canonical_key(keys.clone()) "
            f"== {q(c['canonical'])}",
            f"assert {P}.user_lookup_signal_namespaces(keys).len() "
            f"== {c['namespaces']}",
        ]
    if kind == "10i.lookup_keys_for_jid":
        c = fx["lookup_keys_for_jid"][case]
        return [
            f"assert {P}.UserLookupKeys.code("
            f"{P}.resolve_lookup_keys_for_jid({jid_lit(c['jid'])}, "
            f"{opt_str(c['pn_for_lid'])}, {opt_str(c['lid_for_pn'])})) "
            f"== {q(c['code'])}",
        ]
    if kind == "10i.chunk_resolved":
        c = fx["chunk_resolved"][case]
        return [
            f"assert {P}.jid_list_renders({P}.chunk_resolved_users("
            f"{jid_list(c['chunk'])}, {jid_list(c['devices'])}, "
            f"{mappings_lit(c['mappings'])})) "
            f"== {q(','.join(c['want']))}",
        ]
    if kind == "10i.contains_alias":
        c = fx["contains_alias"][case]
        return [
            f"assert {P}.device_list_contains_user("
            f"{jid_list(c['devices'])}, {lookup_lit(c['lookup'])}) "
            f"== {b(c['contains'])}",
            f"assert fx_jid_render({P}.device_list_identity_alias("
            f"{lookup_lit(c['lookup'])})) "
            f"== {q(c['alias'] or '<none>')}",
        ]
    if kind == "10i.cleanup_merge":
        c = fx["cleanup_merge"][case]
        lines = [
            f"let out = {P}.merge_cleanup_devices("
            f"{device_infos_lit(c['devices'])}, "
            f"{device_infos_lit(c['extras'])})",
            f"assert out.len() == {len(c['want'])}",
        ]
        for i, want in enumerate(c["want"]):
            lines.append(f"assert out[{i}].device_id() == {want[0]}")
            lines.append(
                f"assert out[{i}].is_hosted() == {b(want[2])}")
            if want[1] is None:
                lines.append(f"assert out[{i}].key_index().is_none()")
            else:
                lines.append(
                    f"assert out[{i}].key_index() "
                    f"== Option.Some({want[1]})")
        return lines
    if kind == "10i.same_record":
        c = fx["same_record"][case]
        return [
            f"assert {P}.same_device_record({record_lit(c['left'])}, "
            f"{record_lit(c['right'])}) == {b(c['want'])}",
            f"let merged = {P}.union_cleanup_record("
            f"{record_lit(c['left'])}, {record_lit(c['right'])})",
            f"assert merged.user == {q(c['left'][0])}",
            f"assert merged.timestamp == {c['left'][2]}",
        ]
    if kind == "10i.signed_phash":
        c = fx["signed_phash"][case]
        return [
            f"assert {P}.mark_signed_phash({opt_str(c['phash'])}) "
            f"== {q(c['marked'])}",
            f"assert {P}.unmark_signed_phash({q(c['marked'])}) "
            f"== {q(c['unmarked'])}",
        ]
    if kind == "10i.migration_wins":
        c = fx["migration_wins"][case]
        canonical = record_lit(
            ["u", [], c["canonical"][0], c["canonical"][1], None])
        pn = record_lit(["u", [], c["pn"][0], c["pn"][1], None])
        return [
            f"assert {P}.migration_canonical_wins({canonical}, {pn}) "
            f"== {b(c['want'])}",
        ]
    if kind == "10i.successful_positions":
        c = fx["successful_positions"][case]
        failed = "[" + ", ".join(str(v) for v in c["failed"]) + "]"
        return [
            f"assert {P}.u64_list_join({P}.successful_positions("
            f"{c['total']}, {failed}), \",\") "
            f"== {q(','.join(str(v) for v in c['want']))}",
        ]
    if kind == "10i.normalize_group":
        c = fx["normalize_group"][case]
        return [
            f"let result = {P}.normalize_group_devices("
            f"{jid_list(c['devices'])}, {b(c['lid_mode'])}, "
            f"{mappings_lit(c['mappings'])})",
            f"assert {P}.jid_list_renders(result.0.devices) "
            f"== {q(','.join(c['want']))}",
            f"assert result.1 == {c['dropped']}",
        ]
    if kind == "10i.send_context_errors":
        c = fx["send_context_errors"][case]
        if c["kind"] == "Server":
            expr = f"{P}.SendContextError.Server({c['value']})"
        else:
            expr = f"{P}.SendContextError.Host({q(c['value'])})"
        lines = [
            f"let error = {expr}",
            f"assert {P}.SendContextError.code(error.clone()) "
            f"== {q(c['code'])}",
            f"assert {P}.SendContextError.message(error.clone()) "
            f"== {q(c['message'])}",
        ]
        if c["server"] is None:
            lines.append(
                f"assert {P}.send_context_server_error(error).is_none()")
        else:
            lines.append(
                f"assert {P}.send_context_server_error(error) "
                f"== Option.Some({c['server']})")
        return lines
    if kind == "10i.device_resolver_effect":
        return [
            f"let resolved: Vec<{P}.Jid> = ["
            f"{P}.make_jid(\"99910000000\", {P}.Server.Pn, 0, 2, 0)]",
            f"let cell = {P}.device_resolver_memory(resolved, "
            f"[{P}.UsyncLidMapping {{ phone_number: \"99910000000\", "
            f"lid: \"100000000000001\" }}])",
            "defer std.sync.Shared.release_mutex(move cell)",
            f"provide {{ {P}.DeviceResolver.Memory(cell.share()) }} {{",
            f"    let out = {P}.resolve_devices_effect("
            f"[{P}.make_jid(\"99910000000\", {P}.Server.Pn, 0, 0, 0)])?",
            "    assert out.len() == 1",
            "    assert out[0].device == 2",
            f"    assert {P}.get_lid_for_phone_effect(\"99910000000\") "
            f"== Option.Some(\"100000000000001\")",
            f"    assert {P}.get_lid_for_phone_effect(\"99920000000\")"
            f".is_none()",
            "}",
            f"assert {P}.device_resolver_memory_calls(cell).len() == 3",
        ]
    if kind == "invariant.10i.sign_verify_roundtrip":
        return [
            f"let pair = {P}.curve_key_pair_generate(fx_fill32(42))",
            f"let sig = {P}.xeddsa_sign(pair.secret, [104, 105], "
            f"{blit('09' * 64)})",
            f"assert {P}.xeddsa_verify(pair.public, [104, 105], sig)",
            f"assert {P}.xeddsa_verify(pair.public, [104, 106], sig) "
            f"== false",
        ]
    if kind == "invariant.10i.envelope_roundtrip":
        return [
            f"let recipient = {P}.curve_key_pair_generate(fx_fill32(43))",
            f"let envelope = {P}.ephemeral_registration_key_seal("
            f"fx_fill32(44), recipient.public, [104, 105])?",
            f"assert fx_vec_hex({P}.registration_envelope_open("
            f"recipient.secret, envelope.wire.clone())?) == \"6869\"",
            f"assert fx_vec_hex({P}.registration_envelope_decode_wire("
            f"envelope.encoded.clone())?) == fx_vec_hex(envelope.wire)",
        ]
    if kind == "invariant.10i.proto_roundtrip":
        return [
            f"let data = {P}.proto_join(["
            f"{P}.proto_encode_bytes_field(1, [104, 105]), "
            f"{P}.proto_encode_varint_field(200, 7)])",
            f"let fields = {P}.proto_read_fields(data.clone())?",
            f"assert {P}.proto_field_summary(fields) "
            f"== \"1:2:len=2;200:0:7\"",
            f"let msg = {P}.decode_message_proto(data)?",
            f"assert {P}.proto_has_field(msg, \"conversation\")",
        ]
    if kind == "invariant.10i.adv_filter_primary":
        return [
            f"let devices: Vec<{P}.DeviceInfo> = "
            f"[{P}.device_info_new(0, Option.None), "
            f"{P}.device_info_new(9, Option.None)]",
            f"let out = {P}.filter_devices_by_key_index(devices, "
            f"{decoded_lit(1, [0, 1])})",
            "assert out.len() == 1",
            "assert out[0].device_id() == 0",
        ]
    raise ValueError(f"unknown 10i check kind {kind}")
