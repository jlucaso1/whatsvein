#!/usr/bin/env python3
"""Harness generation for parcel 10 slice 10h checks.

Imported by run_checks.py; kinds are prefixed `10h.`. Fixture data is
fixtures/cipher_prekey_reporting.json. fx_fill32/fx_to_hex/fx_opt_str,
fx_vec_hex, fx_opt_vec_hex and fx_repeat come from the run_checks
prelude in the same harness.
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


def bytes_lit(hexs) -> str:
    data = bytes.fromhex(hexs) if hexs else b""
    if len(data) > 64 and len(set(data)) == 1:
        return f"fx_repeat({data[0]}, {len(data)})"
    return "[" + ", ".join(str(x) for x in data) + "]"


def opt_bytes(hexs) -> str:
    return "Option.None" if hexs is None else f"Option.Some({bytes_lit(hexs)})"


def opt_u64(v) -> str:
    return "Option.None" if v is None else f"Option.Some({v})"


def opt_i64(v) -> str:
    return "Option.None" if v is None else f"Option.Some({v})"


def outcome(expr: str, err_type: str) -> str:
    return (f'try {{ let _v = {expr}?; "ok" }} '
            f'catch {{ e => {P}.{err_type}.code(e) }}')


def node_lit(n) -> str:
    attrs = "[" + ", ".join(
        f"{P}.StanzaAttr {{ key: {q(k)}, value: {q(v)} }}"
        for k, v in n["attrs"]) + "]"
    if n["bytes"] is not None:
        return (f"{P}.stanza_bytes_node({q(n['tag'])}, {attrs}, "
                f"{bytes_lit(n['bytes'])})")
    if n["children"] is not None:
        children = "[" + ", ".join(node_lit(c) for c in n["children"]) + "]"
        return f"{P}.stanza_node({q(n['tag'])}, {attrs}, {children})"
    return f"{P}.stanza_empty_node({q(n['tag'])}, {attrs})"


def jid_lit(rendered: str) -> str:
    return f"{P}.parse_jid({q(rendered)})?"


def engine_lit(kind, detail=None) -> str:
    if kind is None:
        return "Option.None"
    if kind == "Encoding":
        return f'Option.Some({P}.EngineErrorKind.Encoding({q(detail or "x")}))'
    return f"Option.Some({P}.EngineErrorKind.{kind})"


def change_lit(name) -> str:
    if name is None:
        return "Option.None"
    return f"Option.Some({P}.IdentityChange.{name})"


def identity_lit(pair) -> str:
    if pair is None:
        return "Option.None"
    chain_id, signing_hex = pair
    return (f"Option.Some({P}.SenderChainIdentity {{ chain_id: {chain_id}, "
            f"signing_public: {bytes_lit(signing_hex)} }})")


def gen_10h(fx, check) -> list[str]:
    kind, case = check["kind"], check["case"]
    pad = fx["padding"]
    rep = fx["reporting"]
    pre = fx["prekey"]
    cip = fx["cipher"]
    if kind == "10h.constants":
        c = fx["constants"]
        pairs = [
            ("SENDERKEY_MESSAGE_CURRENT_VERSION", "senderkey_version"),
            ("CIPHERTEXT_MESSAGE_CURRENT_VERSION", "ciphertext_version"),
            ("SENDER_CHAIN_RESERVATION_BATCH", "reservation_batch"),
            ("MAX_FORWARD_JUMPS", "max_forward_jumps"),
            ("MAX_RESERVATION_FAST_FORWARD", "max_reservation_fast_forward"),
            ("REPORTING_TOKEN_VERSION", "reporting_version"),
            ("REPORTING_MESSAGE_SECRET_SIZE", "secret_size"),
            ("REPORTING_TOKEN_KEY_SIZE", "key_size"),
            ("REPORTING_TOKEN_SIZE", "token_size"),
            ("REPORTING_RECURSION_LIMIT", "recursion_limit"),
            ("REPORTING_TOKEN_INFO_INLINE_CAPACITY", "inline_capacity"),
            ("PAD_MAX", "pad_max"),
            ("KYBER_PUBLIC_KEY_SIZE", "kyber_public_size"),
        ]
        return [f"assert {P}.{name} == {c[key]}" for name, key in pairs]
    if kind == "10h.pad_len":
        c = pad["pad_len"][case]
        return [f"assert {P}.pad_len_from_random({c['byte']}) == {c['want']}"]
    if kind == "10h.pad_message":
        c = pad["pad_message"][case]
        return [f"assert fx_vec_hex({P}.pad_message_v2_with_pad("
                f"{bytes_lit(c['content'])}, {c['pad']})) == {q(c['want'])}"]
    if kind == "10h.unpad":
        c = pad["unpad"][case]
        if c["error"]:
            expr = f"{P}.unpad_message({bytes_lit(c['data'])}, {c['version']})"
            return [f"assert {outcome(expr, 'PaddingError')} == {q(c['error'])}"]
        return [f"assert fx_vec_hex({P}.unpad_message("
                f"{bytes_lit(c['data'])}, {c['version']})?) == {q(c['want'])}",
                f"assert {P}.unpadded_message_len("
                f"{bytes_lit(c['data'])}, {c['version']})? == {len(bytes.fromhex(c['want']))}"]
    if kind == "10h.mci":
        c = pad["mci"][case]
        return [f"assert fx_vec_hex({P}.message_context_info_bytes("
                f"{opt_bytes(c['secret'])}, {opt_i64(c['version'])})) "
                f"== {q(c['want'])}"]
    if kind == "10h.splice":
        c = pad["splice"][case]
        return [f"assert fx_vec_hex({P}.splice_message_context("
                f"{bytes_lit(c['content'])}, {opt_bytes(c['mci'])})) "
                f"== {q(c['want'])}"]
    if kind == "10h.skdm":
        c = pad["skdm"][case]
        return [f"assert fx_vec_hex({P}.skdm_wrapper_plaintext("
                f"{q(c['group'])}, {bytes_lit(c['axolotl'])}, {c['pad']})) "
                f"== {q(c['want'])}"]
    if kind == "10h.dm":
        c = pad["dm"][case]
        return [
            f"let pair = {P}.dm_plaintexts_from_encoded("
            f"{bytes_lit(c['content'])}, {opt_bytes(c['mci'])}, "
            f"{q(c['destination'])}, {c['recipient_pad']}, {c['own_pad']})",
            f"assert fx_vec_hex(pair.recipient) == {q(c['recipient'])}",
            f"assert fx_vec_hex(pair.own_devices) == {q(c['own'])}"]
    if kind == "10h.own_wire":
        c = pad["own_wire"][case]
        return [f"assert fx_vec_hex({P}.own_device_wire_bytes("
                f"{bytes_lit(c['content'])}, {opt_bytes(c['mci'])}, "
                f"{q(c['destination'])})) == {q(c['want'])}"]
    if kind == "invariant.10h.pad_roundtrip":
        return [
            "for pad in 1..17 {",
            f"    let padded = {P}.pad_message_v2_with_pad([8, 1, 2], pad)",
            f"    assert {P}.unpad_message(padded, 2)? == [8, 1, 2]",
            "}"]
    if kind == "10h.whitelist":
        return [
            f"assert {P}.reporting_fields_render({P}.reporting_fields()) "
            f"== {q(rep['whitelist_render'])}",
            f"assert {P}.reporting_field_count({P}.reporting_fields()) "
            f"== {rep['whitelist_count']}"]
    if kind == "10h.reporting_info":
        c = rep["info"][case]
        return [
            f"let info = {P}.reporting_token_info({q(c['stanza'])}, "
            f"{q(c['sender'])}, {q(c['remote'])})",
            f"assert fx_vec_hex(info) == {q(c['want'])}",
            f"assert {P}.reporting_token_info_is_inline(info.len()) "
            f"== {b(c['inline'])}"]
    if kind == "10h.reporting_derive":
        c = rep["derive"][case]
        return [f"assert fx_to_hex({P}.derive_reporting_token_key("
                f"{bytes_lit(c['secret'])}, {q(c['stanza'])}, "
                f"{q(c['sender'])}, {q(c['remote'])})?) == {q(c['want'])}"]
    if kind == "10h.reporting_derive_err":
        c = rep["derive_err"][case]
        expr = (f"{P}.derive_reporting_token_key({bytes_lit(c['secret'])}, "
                f"\"id\", \"a\", \"b\")")
        return [f"assert {outcome(expr, 'ReportingTokenError')} "
                f"== {q(c['error'])}"]
    if kind == "10h.reporting_extract":
        c = rep["extract"][case]
        want = c["want"] if c["want"] is not None else "<none>"
        return [f"assert fx_opt_vec_hex("
                f"{P}.extract_reporting_token_content_default("
                f"{bytes_lit(c['data'])})) == {q(want)}"]
    if kind == "10h.should_include":
        c = rep["should_include"][case]
        fields = "[" + ", ".join(q(f) for f in c["fields"]) + "]"
        return [f"assert {P}.should_include_reporting_token("
                f"{P}.proto_with_fields({fields})) == {b(c['want'])}"]
    if kind == "10h.reporting_calculate":
        c = rep["calculate"][case]
        key = bytes.fromhex(c["key"])
        key_lit = "[" + ", ".join(str(x) for x in key) + "]"
        return [f"assert fx_to_hex({P}.calculate_reporting_token("
                f"{key_lit}, {bytes_lit(c['content'])})?) == {q(c['want'])}"]
    if kind == "10h.reporting_generate":
        c = rep["generate"][case]
        fields = "[" + ", ".join(q(f) for f in c["fields"]) + "]"
        fallback = bytes.fromhex(c["fallback"])
        fallback_lit = "[" + ", ".join(str(x) for x in fallback) + "]"
        lines = [
            f"let result = {P}.generate_reporting_token_from_encoded("
            f"{P}.proto_with_fields({fields}), {bytes_lit(c['encoded'])}, "
            f"{q(c['stanza'])}, {jid_lit(c['sender'])}, "
            f"{jid_lit(c['remote'])}, {opt_bytes(c['existing'])}, "
            f"{fallback_lit})"]
        if c["want"] is None:
            lines.append("assert result.is_none()")
        else:
            lines += [
                "assert result.is_some()",
                "let found = match result { Option.Some(v) => v, "
                "Option.None => fail parcel10_core.ReportingTokenError.Hmac }",
                f"assert fx_to_hex(found.message_secret) "
                f"== {q(c['want']['secret'])}",
                f"assert fx_to_hex(found.reporting_token) "
                f"== {q(c['want']['token'])}",
                f"assert found.version == {c['want']['version']}"]
        return lines
    if kind == "10h.reporting_node":
        c = rep["node"][case]
        secret = bytes.fromhex(c["secret"])
        token = bytes.fromhex(c["token"])
        secret_lit = "[" + ", ".join(str(x) for x in secret) + "]"
        token_lit = "[" + ", ".join(str(x) for x in token) + "]"
        return [
            f"let result = {P}.ReportingTokenResult {{ "
            f"message_secret: {secret_lit}, reporting_token: {token_lit}, "
            f"version: 2 }}",
            f"assert {P}.stanza_render({P}.build_reporting_node(result)) "
            f"== {q(c['render'])}",
            f"assert fx_vec_hex({P}.reporting_context_info_bytes(result)) "
            f"== {q(c['context'])}"]
    if kind == "10h.secret_extract":
        c = rep["secret_extract"][case]
        want = c["want"] if c["want"] is not None else "<none>"
        return [f"assert fx_opt_vec_hex("
                f"{P}.extract_message_secret_from_encoded("
                f"{bytes_lit(c['encoded'])})) == {q(want)}"]
    if kind == "invariant.10h.reporting_roundtrip":
        return [
            f"let secret = fx_fill32(7)",
            f"let encoded = {P}.prepare_reporting_context_splice("
            f"[10, 2, 104, 105], secret.to_vec())",
            f"assert fx_opt_vec_hex("
            f"{P}.extract_message_secret_from_encoded(encoded)) "
            f"== fx_to_hex(secret)"]
    if kind == "10h.bundle_new":
        c = pre["bundle_new"][case]
        expr = (f"{P}.pre_key_bundle_new(42, 0, Option.None, Option.None, "
                f"9, fx_repeat(4, 32), fx_repeat(5, {c['signature_len']}), "
                f"fx_repeat(3, 32))")
        return [f"assert {outcome(expr, 'SignalProtocolError')} "
                f"== {q(c['want'])}"]
    if kind == "10h.bundle_kyber":
        c = pre["bundle_kyber"][case]
        lines = [
            f"let bundle = {P}.pre_key_bundle_new(42, 0, Option.None, "
            f"Option.None, 9, fx_repeat(4, 32), fx_repeat(5, 64), "
            f"fx_repeat(3, 32))?"]
        expr = (f"{P}.pre_key_bundle_with_kyber(bundle, {c['id']}, "
                f"fx_repeat(6, {c['public_len']}), "
                f"fx_repeat(7, {c['signature_len']}))")
        lines.append(
            f"assert {outcome(expr, 'SignalProtocolError')} == {q(c['want'])}")
        if c["want"] == "ok":
            lines += [
                f"let with_kyber = {expr}?",
                f"assert {P}.pre_key_bundle_has_kyber(with_kyber.clone())",
                f"assert !{P}.pre_key_bundle_has_kyber("
                f"{P}.pre_key_bundle_without_kyber(with_kyber))"]
        return lines
    if kind == "10h.digest":
        c = pre["digest"][case]
        prekeys = "[" + ", ".join(bytes_lit(p) for p in c["prekeys"]) + "]"
        return [f"assert fx_vec_hex({P}.compute_key_bundle_digest("
                f"{bytes_lit(c['identity'])}, {bytes_lit(c['signed'])}, "
                f"{bytes_lit(c['signature'])}, {prekeys})) == {q(c['want'])}"]
    if kind == "10h.pq_digest":
        c = pre["pq_digest"][case]
        prekeys = "[" + ", ".join(bytes_lit(p) for p in c["prekeys"]) + "]"
        kybers = "[" + ", ".join(bytes_lit(k) for k in c["kybers"]) + "]"
        if c["last_resort"] is None:
            last = "Option.None"
        else:
            last = (f"Option.Some(({bytes_lit(c['last_resort'][0])}, "
                    f"{bytes_lit(c['last_resort'][1])}))")
        return [f"assert fx_to_hex({P}.compute_pq_key_bundle_digest("
                f"{bytes_lit(c['identity'])}, {bytes_lit(c['signed'])}, "
                f"{bytes_lit(c['signature'])}, {prekeys}, {last}, "
                f"{kybers})) == {q(c['want'])}"]
    if kind == "10h.extract_public":
        c = pre["extract_public"][case]
        want = c["want"] if c["want"] is not None else "<none>"
        return [f"assert fx_opt_vec_hex({P}.extract_prekey_public_key("
                f"{bytes_lit(c['record'])})) == {q(want)}"]
    if kind == "10h.id_3bytes":
        c = pre["id_3bytes"][case]
        return [f"assert fx_vec_hex({P}.prekey_id_to_3bytes({c['id']})) "
                f"== {q(c['want'])}",
                f"assert {P}.prekey_id_from_3bytes("
                f"{bytes_lit(c['want'])}) == Option.Some({c['id']})"]
    if kind == "10h.kyber_node":
        c = pre["kyber_node"][case]
        lines = [f"let parsed = {P}.kyber_prekey_node_parse({node_lit(c['node'])})"]
        if c["want_id"] is None:
            lines.append("assert parsed.is_none()")
        else:
            lines += [
                "assert parsed.is_some()",
                "let found = match parsed { Option.Some(v) => v, "
                "Option.None => fail parcel10_core.PreKeyFetchError.MissingPreKeyList }",
                f"assert found.id == {c['want_id']}",
                "assert found.public.len() == 1568",
                "assert found.signature.len() == 64"]
        return lines
    if kind == "10h.fetch_build":
        c = pre["fetch_build"][case]
        jids = "[" + ", ".join(jid_lit(j) for j in c["jids"]) + "]"
        reason = "Option.None" if c["reason"] is None \
            else f"Option.Some({q(c['reason'])})"
        return [f"assert {P}.stanza_render({P}.build_fetch_prekeys_request("
                f"{jids}, {reason}, {b(c['pq'])})) == {q(c['render'])}"]
    if kind == "10h.upload_build":
        c = pre["upload_build"][case]
        prekeys = "[" + ", ".join(
            f"({pid}, {bytes_lit(public)})"
            for pid, public in c["prekeys"]) + "]"
        lines = [
            f"let nodes = {P}.build_upload_prekeys_request("
            f"{c['registration']}, {bytes_lit(c['identity'])}, "
            f"{c['signed_id']}, {bytes_lit(c['signed'])}, "
            f"{bytes_lit(c['signature'])}, {prekeys})",
            f"assert nodes.len() == {len(c['renders'])}"]
        for i, render in enumerate(c["renders"]):
            lines.append(
                f"assert {P}.stanza_render(nodes[{i}].clone()) == {q(render)}")
        return lines
    if kind == "10h.bundle_node":
        c = pre["bundle_node"][case]
        adv = "Option.None" if c["adv"] is None \
            else f"Option.Some({P}.AdvValidation.{c['adv']})"
        expr = (f"{P}.node_to_pre_key_bundle(jid, "
                f"{node_lit(c['node'])}, {opt_bytes(c['account'])}, "
                f"{adv}, {opt_bytes(c['adv_key'])})")
        if isinstance(c["want"], str):
            return [f"let jid = {jid_lit(c['jid'])}",
                    f"assert {outcome(expr, 'PreKeyBundleError')} "
                    f"== {q(c['want'])}"]
        want = c["want"]
        account = want["account"] if want["account"] else "<none>"
        return [
            f"let jid = {jid_lit(c['jid'])}",
            f"let bundle = {expr}?",
            f"assert bundle.registration_id == {want['registration']}",
            f"assert bundle.device_id == {want['device']}",
            f"assert bundle.pre_key_id == {opt_u64(want['pre_key_id'])}",
            f"assert bundle.signed_pre_key_id == {want['signed_id']}",
            f"assert bundle.kyber_id == {opt_u64(want['kyber_id'])}",
            f"assert fx_opt_vec_hex(bundle.account_identity) == {q(account)}"]
    if kind == "10h.normalize":
        c = pre["normalize"][case]
        return [
            f"let jid = {P}.make_jid({q(c['user'])}, {P}.Server.{c['server']}, "
            f"0, {c['device']}, 0)",
            f"let normalized = {P}.normalize_prekey_jid(jid)",
            f"assert normalized.user == {q(c['want_user'])}",
            f"assert normalized.device == {c['want_device']}"]
    if kind == "10h.parse_response":
        c = pre["parse_response"][case]
        verified = "[" + ", ".join(jid_lit(j) for j in c["verified"]) + "]"
        advs = "[" + ", ".join(
            f"({jid_lit(j)}, {P}.AdvValidation.{v})"
            for j, v in c["adv"]) + "]"
        accounts = "[" + ", ".join(
            f"({jid_lit(j)}, {bytes_lit(a)})"
            for j, a in c["accounts"]) + "]"
        lines = [
            f"let inputs = {P}.PreKeyFetchInputs {{ "
            f"account_identities: {accounts}, "
            f"verified_primaries: {verified}, adv_outcomes: {advs}, "
            f"adv_account_keys: [] }}",
            f"let outcome = {P}.parse_prekeys_response("
            f"{node_lit(c['response'])}, inputs)?",
            f"assert outcome.bundles.len() == {len(c['bundles'])}",
            f"assert outcome.rejected.len() == {len(c['rejected'])}"]
        for i, bundle in enumerate(c["bundles"]):
            account = bundle["account"] if bundle["account"] else "<none>"
            lines += [
                f"assert outcome.bundles[{i}].0.render() == {q(bundle['jid'])}",
                f"assert outcome.bundles[{i}].1.registration_id "
                f"== {bundle['registration']}",
                f"assert fx_opt_vec_hex(outcome.bundles[{i}].1.account_identity) "
                f"== {q(account)}"]
        for i, rejected in enumerate(c["rejected"]):
            lines += [
                f"assert outcome.rejected[{i}].jid.render() "
                f"== {q(rejected['jid'])}",
                f"assert outcome.rejected[{i}].code == {rejected['code']}"]
        return lines
    if kind == "10h.parse_no_list":
        c = pre["parse_no_list"]
        expr = (f"{P}.parse_prekeys_response({node_lit(c['response'])}, "
                f"{P}.prekey_fetch_inputs_empty())")
        return [f"assert {outcome(expr, 'PreKeyFetchError')} "
                f"== {q(c['error'])}"]
    if kind == "10h.error_message":
        c = cip["error_messages"][case]
        args = c["args"]
        variant = c["variant"]
        if variant in ("BadMac",):
            lit = f"{P}.SignalProtocolError.BadMac({P}.CiphertextMessageType.{args[0]})"
        elif variant in ("InvalidMessage",):
            lit = (f"{P}.SignalProtocolError.InvalidMessage("
                   f"{P}.CiphertextMessageType.{args[0]}, {q(args[1])})")
        elif variant in ("DuplicatedMessage", "CiphertextMessageTooShort",
                         "LegacyCiphertextVersion",
                         "UnrecognizedCiphertextVersion",
                         "UnrecognizedMessageVersion"):
            lit = f"{P}.SignalProtocolError.{variant}({', '.join(str(a) for a in args)})"
        elif not args:
            lit = f"{P}.SignalProtocolError.{variant}"
        else:
            lit = (f"{P}.SignalProtocolError.{variant}("
                   + ", ".join(q(a) for a in args) + ")")
        return [f"assert {P}.SignalProtocolError.code({lit}) == {q(variant)}",
                f"assert {P}.SignalProtocolError.message({lit}) "
                f"== {q(c['message'])}"]
    if kind == "10h.corruption":
        c = cip["corruption"][case]
        return [f"assert {P}.signal_error_is_stored_session_corruption("
                f"{P}.SignalProtocolError.InvalidSessionStructure("
                f"{q(c['reason'])})) == {b(c['want'])}"]
    if kind == "10h.engine_message":
        c = cip["engine_messages"][case]
        if c["kind"] == "Encoding":
            lit = f"{P}.EngineErrorKind.Encoding({q(c['detail'])})"
        else:
            lit = f"{P}.EngineErrorKind.{c['kind']}"
        return [f"assert {P}.EngineErrorKind.message({lit}) "
                f"== {q(c['message'])}"]
    if kind == "10h.message_error":
        c = cip["message_error"][case]
        if c["kind"] == "Encoding":
            lit = f"{P}.EngineErrorKind.Encoding({q(c['detail'])})"
        else:
            lit = f"{P}.EngineErrorKind.{c['kind']}"
        return [f"assert {P}.SignalProtocolError.code("
                f"{P}.signal_message_error({lit}, "
                f"{P}.CiphertextMessageType.Whisper, 2, 7)) == {q(c['want'])}"]
    if kind == "10h.validate_version":
        c = cip["validate_version"][case]
        expr = (f"{P}.validate_ciphertext_version({bytes_lit(c['data'])}, "
                f"{b(c['group'])}, {c['trailer']})")
        return [f"assert {outcome(expr, 'SignalProtocolError')} "
                f"== {q(c['want'])}"]
    if kind == "10h.serialized_sender":
        c = cip["serialized_sender"][case]
        expr = (f"{P}.serialized_ciphertext_from_sender_key("
                f"{bytes_lit(c['data'])}, {engine_lit(c['decode_error'])})")
        if c["want"] == "SenderKey":
            return [f"let out = {expr}?",
                    f"assert {P}.CiphertextMessageType.code(out.kind) "
                    f"== \"SenderKey\""]
        return [f"assert {outcome(expr, 'SignalProtocolError')} "
                f"== {q(c['want'])}"]
    if kind == "10h.serialized_pairwise":
        c = cip["serialized_pairwise"][case]
        expr = (f"{P}.serialized_ciphertext_from_pairwise("
                f"{bytes_lit(c['data'])}, {b(c['prekey'])}, "
                f"{c['inner_start']}, {engine_lit(c['outer_error'])}, "
                f"{engine_lit(c['inner_error'])})")
        if c["want"] in ("Whisper", "PreKey"):
            return [f"let out = {expr}?",
                    f"assert {P}.CiphertextMessageType.code(out.kind) "
                    f"== {q(c['want'])}"]
        return [f"assert {outcome(expr, 'SignalProtocolError')} "
                f"== {q(c['want'])}"]
    if kind == "10h.classify":
        c = cip["classify"][case]
        lines = [
            f"let out = {P}.encrypt_one_classify({P}.SerializedCiphertext {{ "
            f"kind: {P}.CiphertextMessageType.{c['kind']}, "
            f"bytes: [51, 1, 2] }}, {b(c['pq'])})"]
        if c["enc_type"] is None:
            lines.append("assert out.is_none()")
        else:
            lines += [
                "assert out.is_some()",
                "let found = match out { Option.Some(v) => v, "
                "Option.None => fail parcel10_core.PreKeyFetchError.MissingPreKeyList }",
                f"assert found.enc_type == {q(c['enc_type'])}",
                f"assert found.is_prekey == {b(c['is_prekey'])}",
                f"assert found.pq_session == {b(c['pq'])}"]
        return lines
    if kind == "10h.identity_change":
        return [
            f"assert {P}.IdentityChange.code("
            f"{P}.identity_change_from_changed(true)) == \"ReplacedExisting\"",
            f"assert {P}.IdentityChange.code("
            f"{P}.identity_change_from_changed(false)) == \"NewOrUnchanged\"",
            f"assert {P}.identity_change_is_changed("
            f"{P}.IdentityChange.ReplacedExistingWithKeys([1], [2]))",
            f"assert !{P}.identity_change_is_changed("
            f"{P}.IdentityChange.NewOrUnchanged)"]
    if kind == "10h.process_bundle":
        c = cip["process_bundle"][case]
        expr = (f"{P}.process_prekey_bundle_plan(\"123.0\", "
                f"{P}.ProcessBundleInput {{ pq: {P}.UsePQRatchet.{c['pq']}, "
                f"trusted: {b(c['trusted'])}, "
                f"signature_len: {c['signature_len']}, "
                f"has_kyber: {b(c['has_kyber'])}, "
                f"pq_identity_tracker: {b(c['tracker'])}, "
                f"engine_error: {engine_lit(c['engine_error'])}, "
                f"save_change: {P}.IdentityChange.ReplacedExisting }})")
        if isinstance(c["want"], str):
            return [f"assert {outcome(expr, 'SignalProtocolError')} "
                    f"== {q(c['want'])}"]
        return [f"let plan = {expr}?",
                f"assert plan.session_version == {c['want']['version']}",
                f"assert plan.pq_identity_publication "
                f"== {b(c['want']['publication'])}",
                f"assert {P}.IdentityChange.code(plan.identity_change) "
                f"== \"ReplacedExisting\""]
    if kind == "10h.encrypt_plan":
        c = cip["encrypt_plan"][case]
        guard = "Option.None" if c["guard"] is None else \
            f"Option.Some({P}.SignalProtocolError.{c['guard']}(\"guard\", \"no\"))"
        expr = (f"{P}.message_encrypt_plan(\"123.0\", "
                f"{P}.PairwiseEncryptInput {{ "
                f"has_session: {b(c['has_session'])}, "
                f"has_remote_identity: {b(c['has_remote'])}, "
                f"trusted: {b(c['trusted'])}, guard_error: {guard}, "
                f"sender_index: {c['index']}, "
                f"reserved_index: {c['reserved']}, "
                f"pending_pre_key: {b(c['pending'])}, "
                f"engine_error: {engine_lit(c['engine_error'])} }})")
        if isinstance(c["want"], str):
            return [f"assert {outcome(expr, 'SignalProtocolError')} "
                    f"== {q(c['want'])}"]
        return [f"let plan = {expr}?",
                f"assert plan.prekey == {b(c['want']['prekey'])}",
                f"assert plan.reserved_index == {c['want']['reserved']}",
                "assert plan.reservation_committed",
                "assert plan.identity_saved"]
    if kind == "10h.dispatch":
        c = cip["dispatch"][case]
        expr = (f"{P}.message_decrypt_dispatch("
                f"{P}.CiphertextMessageType.{c['kind']}, "
                f"{P}.UsePQRatchet.{c['pq']})")
        if c["want"] == "InvalidArgument":
            return [f"assert {outcome(expr, 'SignalProtocolError')} "
                    f"== \"InvalidArgument\""]
        return [f"assert {expr}? == {q(c['want'])}"]
    if kind == "10h.owned":
        return [
            f"let owned = {P}.owned_ciphertext_new("
            f"{P}.CiphertextMessageType.Whisper, [51, 1])",
            f"assert {P}.CiphertextMessageType.code("
            f"{P}.owned_decrypt_begin(owned.clone())?) == \"Whisper\"",
            f"let kept = {P}.owned_decrypt_finish(owned.clone(), false)",
            f"assert {P}.CiphertextMessageType.code("
            f"{P}.owned_decrypt_begin(kept)?) == \"Whisper\"",
            f"let consumed = {P}.owned_decrypt_finish(owned, true)",
            f"assert {outcome(f'{P}.owned_decrypt_begin(consumed)', 'SignalProtocolError')} "
            f"== \"InvalidState\""]
    if kind == "10h.signal_decrypt":
        c = cip["signal_decrypt"][case]
        expr = (f"{P}.message_decrypt_signal_plan(\"123.0\", "
                f"{P}.SignalDecryptInput {{ "
                f"has_session: {b(c['has_session'])}, "
                f"previous_count: {c['previous']}, "
                f"current_error: {engine_lit(c['current_error'])}, "
                f"archive_error: {engine_lit(c['archive_error'])}, "
                f"counter: 7, "
                f"stored_change: {P}.IdentityChange.{c['stored']}, "
                f"pending_change: {change_lit(c['pending'])}, "
                f"pending_identity_matches: {b(c['matches'])} }})")
        if isinstance(c["want"], str):
            return [f"assert {outcome(expr, 'SignalProtocolError')} "
                    f"== {q(c['want'])}"]
        return [f"let plan = {expr}?",
                f"assert plan.source == {q(c['want']['source'])}",
                f"assert {P}.IdentityChange.code(plan.identity_change) "
                f"== {q(c['want']['change'])}"]
    if kind == "10h.prekey_decrypt":
        c = cip["prekey_decrypt"][case]
        expr = (f"{P}.message_decrypt_prekey_plan(\"123.0\", "
                f"{P}.PrekeyDecryptInput {{ pq: {P}.UsePQRatchet.No, "
                f"existing: {b(c['existing'])}, "
                f"pre_key_id: {opt_u64(c['pre_key_id'])}, "
                f"kyber_pre_key_id: {opt_u64(c['kyber_id'])}, "
                f"kyber_store_present: {b(c['store'])}, "
                f"kyber_id_matches: {b(c['id_matches'])}, "
                f"kyber_last_resort: {b(c['last_resort'])}, "
                f"atomic_kyber_retirement: {b(c['atomic'])}, "
                f"pq_identity_tracker: {b(c['tracker'])}, "
                f"has_current_session: true, "
                f"current_remote_differs: {b(c['differs'])}, "
                f"engine_error: {engine_lit(c['engine_error'])}, "
                f"counter: 7, "
                f"stored_change: {P}.IdentityChange.{c['stored']}, "
                f"pending_change: {change_lit(c['pending'])}, "
                f"pending_identity_matches: {b(c['pending_matches'])} }})")
        if isinstance(c["want"], str):
            return [f"assert {outcome(expr, 'SignalProtocolError')} "
                    f"== {q(c['want'])}"]
        want = c["want"]
        return [f"let plan = {expr}?",
                f"assert plan.archive_current == {b(want['archive'])}",
                f"assert plan.consumed_prekey_id == {opt_u64(want['consumed'])}",
                f"assert plan.used_kyber_prekey_id == {opt_u64(want['used_kyber'])}",
                f"assert plan.consumed_kyber_id == {opt_u64(want['consumed_kyber'])}",
                f"assert {P}.IdentityChange.code(plan.identity_change) "
                f"== {q(want['change'])}"]
    if kind == "10h.distribution":
        c = cip["distribution"][case]
        expr = (f"{P}.create_sender_key_distribution_plan(\"g\", "
                f"{P}.CreateDistributionInput {{ "
                f"record_identity: {identity_lit(c['record'])}, "
                f"expected: {identity_lit(c['expected'])}, "
                f"already_sending: {b(c['already_sending'])}, "
                f"wire_gated: {b(c['wire_gated'])}, "
                f"engine_error: {engine_lit(c['engine_error'])} }})")
        if isinstance(c["want"], str):
            return [f"assert {outcome(expr, 'SignalProtocolError')} "
                    f"== {q(c['want'])}"]
        return [f"let plan = {expr}?",
                f"assert plan.store_record == {b(c['want']['store'])}",
                f"assert plan.warm_signer == {b(c['want']['warm'])}",
                f"assert plan.mark_wire_gated == {b(c['want']['mark'])}"]
    if kind == "10h.group_encrypt":
        c = cip["group_encrypt"][case]
        expr = (f"{P}.group_encrypt_plan(\"g\", {P}.GroupEncryptInput {{ "
                f"has_record: {b(c['has_record'])}, "
                f"record_identity: {identity_lit(c['identity'])}, "
                f"expected: {identity_lit(c['expected'])}, "
                f"has_state: {b(c['has_state'])}, "
                f"iteration: {c['iteration']}, "
                f"reservation_waived: {b(c['waived'])}, "
                f"reservation_ceiling: {opt_u64(c['ceiling'])}, "
                f"engine_error: {engine_lit(c['engine_error'])} }})")
        if isinstance(c["want"], str):
            return [f"assert {outcome(expr, 'SignalProtocolError')} "
                    f"== {q(c['want'])}"]
        return [f"let plan = {expr}?",
                f"assert plan.reservation_ceiling "
                f"== {opt_u64(c['want']['ceiling'])}",
                f"assert plan.wire_gated == {b(c['want']['gated'])}",
                "assert plan.reservation_committed"]
    if kind == "10h.group_decrypt":
        c = cip["group_decrypt"][case]
        chains = "[" + ", ".join(str(x) for x in c["chains"]) + "]"
        expr = (f"{P}.group_decrypt_plan(\"g\", {P}.GroupDecryptInput {{ "
                f"has_record: {b(c['has_record'])}, chain_ids: {chains}, "
                f"message_chain_id: {c['chain_id']}, iteration: 3, "
                f"engine_error: {engine_lit(c['engine_error'])} }})")
        if isinstance(c["want"], str):
            return [f"assert {outcome(expr, 'SignalProtocolError')} "
                    f"== {q(c['want'])}"]
        return [f"let plan = {expr}?",
                f"assert plan.state_index == {c['want']['index']}",
                "assert plan.store_record"]
    if kind == "10h.cipher_effect":
        return [
            f"let cell = {P}.signal_cipher_memory(["
            f"{P}.SignalCipherScript.Encrypt({P}.SerializedCiphertext {{ "
            f"kind: {P}.CiphertextMessageType.PreKey, bytes: [51, 1, 2] }}), "
            f"{P}.SignalCipherScript.GroupDecrypt([104, 105]), "
            f"{P}.SignalCipherScript.Fail("
            f"{P}.SignalProtocolError.NoSenderKeyState(\"g\"))])",
            "defer std.sync.Shared.release_mutex(move cell)",
            f"provide {{ {P}.SignalCipher.Memory(cell.share()) }} {{",
            f"    let out = {P}.signal_cipher_encrypt_pairwise("
            f"\"123.0\", [104, 105])?",
            f"    assert {P}.CiphertextMessageType.code(out.kind) "
            f"== \"PreKey\"",
            f"    assert {P}.signal_cipher_group_decrypt(\"g\", [1, 2, 3])? "
            f"== [104, 105]",
            "    assert " + outcome(f'{P}.signal_cipher_group_encrypt("g", [1])', 'SignalProtocolError') + ' == "NoSenderKeyState"', 
            "}",
            f"assert {P}.signal_cipher_memory_calls(cell) == ["
            f"\"encrypt_pairwise 123.0 2\", \"group_decrypt g 3\", "
            f"\"group_encrypt g 1\"]"]
    raise ValueError(f"unknown 10h check kind {kind}")
