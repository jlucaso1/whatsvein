#!/usr/bin/env python3
"""Harness generation for parcel 10 slice 10al checks.

Imported by run_checks.py; kinds are prefixed `10al.`.
Fixture data is fixtures/signal_real.json. The fx_al_*
helpers come from the run_checks prelude: two real
Signal parties over the SignalCipher.Real layer and an
in-process WebSocket + Noise responder sending a binary
DM stanza with a real prekey message. No real account
or endpoint is touched.
"""

from __future__ import annotations

P = "parcel10_core"
PEER = "5511999999999:2@s.whatsapp.net"
OWN = "5511000000000:4@s.whatsapp.net"


def q(s) -> str:
    return '"' + str(s).replace("\\", "\\\\").replace(
        '"', '\\"').replace("$", "\\$") + '"'


def host(lines):
    return (["provide { std.sys.Host } {"] +
            ["    " + line for line in lines] + ["}"])


def parties():
    return [
        "let alice = fx_al_party(17, 1111, 102, 119)",
        "defer std.sync.Shared.release_mutex(move alice)",
        "let bob = fx_al_party(51, 2222, 68, 85)",
        "defer std.sync.Shared.release_mutex(move bob)",
    ]


def established():
    return parties() + [
        f"let _change = fx_al_process_bundle("
        f"alice.share(), {q(PEER)}, "
        "fx_al_bundle(bob.share(), 2)?)?",
        f"let first = fx_al_encrypt(alice.share(), "
        f"{q(PEER)}, \"start\")?",
        f"let _opened = fx_al_decrypt(bob.share(), "
        f"{q(OWN)}, first.clone())?",
        f"let reply = fx_al_encrypt(bob.share(), "
        f"{q(OWN)}, \"go\")?",
        f"let _ack = fx_al_decrypt(alice.share(), "
        f"{q(PEER)}, reply.clone())?",
    ]


def refusal(expr_lines, want, code_fn=None):
    code_fn = code_fn or f"{P}.SignalProtocolError.code"
    lines = ["let refused = try {"]
    lines += ["    " + line for line in expr_lines]
    lines += [
        '    "ok"',
        "} catch {",
        f"    error => {code_fn}(error)",
        "}",
        f"assert refused == {q(want)}",
    ]
    return lines


def body(case, fx):
    if case == 0:
        return [
            f"let alice_id = {P}.curve_key_pair_from_secret(fx_fill32(17))",
            f"let alice_base = {P}.curve_key_pair_from_secret(fx_fill32(34))",
            f"let bob_id = {P}.curve_key_pair_from_secret(fx_fill32(51))",
            f"let bob_spk = {P}.curve_key_pair_from_secret(fx_fill32(68))",
            f"let bob_opk = {P}.curve_key_pair_from_secret(fx_fill32(85))",
            f"let session = {P}.sig_initialize_responder("
            f"{P}.SigResponderParams {{",
            "    local_identity: bob_id.clone(),",
            "    local_registration: 2222,",
            "    local_signed_pre_key: bob_spk.clone(),",
            "    local_one_time_pre_key: Option.Some(bob_opk.clone()),",
            "    remote_identity: alice_id.public,",
            "    remote_base_key: alice_base.public,",
            "    remote_registration: 1111,",
            "})?",
            f"let record = {P}.sig_session_record_new(session.clone())",
            f"{P}.sig_reservation_waive(mut record.reservation)",
            f"let bytes = {P}.sig_session_encrypt("
            "mut record, std.bytes.of_str(\"hello\"))?",
            f"assert fx_vec_hex(bytes) == {q(fx['responder_whisper_hello'])}",
            f"assert fx_vec_hex(alice_id.public.to_vec()) == {q(fx['alice_identity_public'])}",
            f"assert fx_vec_hex(bob_spk.public.to_vec()) == {q(fx['bob_signed_public'])}",
        ]
    if case == 1:
        return host(parties() + [
            f"let change = fx_al_process_bundle("
            f"alice.share(), {q(PEER)}, "
            "fx_al_bundle(bob.share(), 2)?)?",
            f"assert {P}.IdentityChange.code(change) == \"NewOrUnchanged\"",
            f"let first = fx_al_encrypt(alice.share(), {q(PEER)}, \"one\")?",
            "assert fx_al_kind(first.clone()) == \"PreKey\"",
            "assert first.bytes[0] == 51",
            f"let opened = fx_al_decrypt(bob.share(), {q(OWN)}, first.clone())?",
            "assert fx_al_text(opened.clone()) == \"one\"",
            "assert opened.consumed_prekey_id == Option.Some(9)",
            f"assert {P}.signal_real_one_time_count(bob.share()) == 0",
            f"let second = fx_al_encrypt(alice.share(), {q(PEER)}, \"two\")?",
            "assert fx_al_kind(second.clone()) == \"PreKey\"",
            f"assert fx_al_text(fx_al_decrypt(bob.share(), {q(OWN)}, second.clone())?) == \"two\"",
            f"let reply = fx_al_encrypt(bob.share(), {q(OWN)}, \"ack\")?",
            "assert fx_al_kind(reply.clone()) == \"Whisper\"",
            f"assert fx_al_text(fx_al_decrypt(alice.share(), {q(PEER)}, reply.clone())?) == \"ack\"",
            f"let third = fx_al_encrypt(alice.share(), {q(PEER)}, \"three\")?",
            "assert fx_al_kind(third.clone()) == \"Whisper\"",
            f"assert fx_al_text(fx_al_decrypt(bob.share(), {q(OWN)}, third.clone())?) == \"three\"",
            f"let fourth = fx_al_encrypt(bob.share(), {q(OWN)}, \"four\")?",
            f"assert fx_al_text(fx_al_decrypt(alice.share(), {q(PEER)}, fourth.clone())?) == \"four\"",
        ])
    if case == 2:
        return host(established() + [
            f"let m1 = fx_al_encrypt(alice.share(), {q(PEER)}, \"m1\")?",
            f"let m2 = fx_al_encrypt(alice.share(), {q(PEER)}, \"m2\")?",
            f"let m3 = fx_al_encrypt(alice.share(), {q(PEER)}, \"m3\")?",
            f"assert fx_al_text(fx_al_decrypt(bob.share(), {q(OWN)}, m3.clone())?) == \"m3\"",
            f"assert fx_al_text(fx_al_decrypt(bob.share(), {q(OWN)}, m1.clone())?) == \"m1\"",
            f"assert fx_al_text(fx_al_decrypt(bob.share(), {q(OWN)}, m2.clone())?) == \"m2\"",
        ] + refusal([
            f"let _ = fx_al_decrypt(bob.share(), {q(OWN)}, m2.clone())?",
        ], "DuplicatedMessage"))
    if case == 3:
        return host(established() + [
            f"let m4 = fx_al_encrypt(alice.share(), {q(PEER)}, \"m4\")?",
            "let forged = m4.clone()",
            "forged.bytes[forged.bytes.len() - 12] ^= 1",
        ] + refusal([
            f"let _ = fx_al_decrypt(bob.share(), {q(OWN)}, forged.clone())?",
        ], "BadMac") + [
            f"assert fx_al_text(fx_al_decrypt(bob.share(), {q(OWN)}, m4.clone())?) == \"m4\"",
        ])
    if case == 4:
        return host(parties() + [
            f"let _change = fx_al_process_bundle("
            f"alice.share(), {q(PEER)}, "
            "fx_al_bundle(bob.share(), 2)?)?",
            "let mallory = fx_al_party(153, 3333, 68, 85)",
            "defer std.sync.Shared.release_mutex(move mallory)",
        ] + refusal([
            f"let _ = fx_al_process_bundle(alice.share(), {q(PEER)}, fx_al_bundle(mallory.share(), 2)?)?",
        ], "UntrustedIdentity") + [
            f"assert {P}.signal_real_has_session(alice.share(), {q(PEER)})",
        ])
    if case == 5:
        return host(parties() + refusal([
            f"let _ = fx_al_encrypt(alice.share(), {q(PEER)}, \"x\")?",
        ], "SessionNotFound") + [
            "let bundle = fx_al_bundle(bob.share(), 2)?",
            "let forged = bundle.clone()",
            "forged.signed_pre_key_signature[10] ^= 1",
        ] + refusal([
            f"let _ = fx_al_process_bundle(alice.share(), {q(PEER)}, forged.clone())?",
        ], "SignatureValidationFailed") + [
            f"assert !{P}.signal_real_has_session(alice.share(), {q(PEER)})",
        ])
    if case == 6:
        return host(parties() + [
            "let bundle = fx_al_bundle(bob.share(), 2)?",
            "let kyber_public: Vec<u8> = []",
            "for _i in 0..1568 { kyber_public.push(7) }",
            "let kyber_sig: Vec<u8> = []",
            "for _i in 0..64 { kyber_sig.push(7) }",
            f"let kyber_bundle = {P}.pre_key_bundle_with_kyber(bundle.clone(), 3, kyber_public, kyber_sig)?",
        ] + [
            # 10ao verdict: Kyber strips to classic,
            # the session establishes.
            f"let _ = fx_al_process_bundle(alice.share(), {q(PEER)}, kyber_bundle.clone())?",
            f"assert {P}.signal_real_has_session(alice.share(), {q(PEER)})",
        ])
    if case == 7:
        name = "120363000000000000@g.us:" + OWN
        return host(parties() + [
            f"let distribution = provide {{ {P}.SignalCipher.Real(alice.share()) }} {{",
            f"    {P}.signal_cipher_create_distribution({q(name)})?",
            "}",
            "assert distribution[0] == 51",
            f"let processed = provide {{ {P}.SignalCipher.Real(bob.share()) }} {{",
            f"    {P}.signal_cipher_process_distribution({q(name)}, distribution.clone())?",
            "}",
            "assert processed",
            f"let g1 = provide {{ {P}.SignalCipher.Real(alice.share()) }} {{",
            f"    {P}.signal_cipher_group_encrypt({q(name)}, std.bytes.of_str(\"group one\"))?",
            "}",
            "assert fx_al_kind(g1.clone()) == \"SenderKey\"",
            f"let opened = provide {{ {P}.SignalCipher.Real(bob.share()) }} {{",
            f"    {P}.signal_cipher_group_decrypt({q(name)}, g1.bytes.clone())?",
            "}",
            "assert (std.bytes.to_str(opened) ?? \"\") == \"group one\"",
            f"let _again = provide {{ {P}.SignalCipher.Real(bob.share()) }} {{",
            f"    {P}.signal_cipher_process_distribution({q(name)}, distribution.clone())?",
            "}",
            f"let g2 = provide {{ {P}.SignalCipher.Real(alice.share()) }} {{",
            f"    {P}.signal_cipher_group_encrypt({q(name)}, std.bytes.of_str(\"group two\"))?",
            "}",
            f"let opened2 = provide {{ {P}.SignalCipher.Real(bob.share()) }} {{",
            f"    {P}.signal_cipher_group_decrypt({q(name)}, g2.bytes.clone())?",
            "}",
            "assert (std.bytes.to_str(opened2) ?? \"\") == \"group two\"",
        ])
    if case == 8:
        name = "120363000000000000@g.us:" + OWN
        return host(parties() + [
            f"let distribution = provide {{ {P}.SignalCipher.Real(alice.share()) }} {{",
            f"    {P}.signal_cipher_create_distribution({q(name)})?",
            "}",
            f"let _processed = provide {{ {P}.SignalCipher.Real(bob.share()) }} {{",
            f"    {P}.signal_cipher_process_distribution({q(name)}, distribution.clone())?",
            "}",
            f"let g1 = provide {{ {P}.SignalCipher.Real(alice.share()) }} {{",
            f"    {P}.signal_cipher_group_encrypt({q(name)}, std.bytes.of_str(\"group one\"))?",
            "}",
            "let forged = g1.bytes.clone()",
            "forged[forged.len() - 70] ^= 1",
        ] + refusal([
            f"let _ = provide {{ {P}.SignalCipher.Real(bob.share()) }} {{",
            f"    {P}.signal_cipher_group_decrypt({q(name)}, forged)?",
            "}",
        ], "BadMac") + refusal([
            f"let _ = provide {{ {P}.SignalCipher.Real(bob.share()) }} {{",
            f"    {P}.signal_cipher_group_decrypt(\"unknown@g.us:x\", g1.bytes.clone())?",
            "}",
        ], "NoSenderKeyState"))
    if case == 9:
        lines = [
            "provide { std.sys.Host, std.tasks.PoolTasks } {",
            "    let (server, client) = fx_al_exchange()?",
        ]
        for want in ["enc=pkmsg", "reply_enc=msg",
                     "pong=pong", fx["receipt_render"],
                     fx["ack_render"]]:
            lines.append(
                f"    assert server.contains({q(want)})")
        for want in ["frames=1", "messages=1", "sent=4",
                     "outcomes=Replied", "opk_left=0"]:
            lines.append(
                f"    assert client.contains({q(want)})")
        lines.append("}")
        return lines
    if case == 10:
        return host(parties() + [
            f"let _change = fx_al_process_bundle("
            f"alice.share(), {q(PEER)}, "
            "fx_al_bundle(bob.share(), 2)?)?",
            f"let first = fx_al_encrypt(alice.share(), {q(PEER)}, \"one\")?",
            f"let opened = fx_al_decrypt(bob.share(), {q(OWN)}, first.clone())?",
            "assert opened.consumed_prekey_id == Option.Some(9)",
        ] + refusal([
            f"let _ = fx_al_decrypt(bob.share(), {q(OWN)}, first.clone())?",
        ], "DuplicatedMessage") + [
            f"assert {P}.signal_real_one_time_count(bob.share()) == 0",
            f"let second = fx_al_encrypt(alice.share(), {q(PEER)}, \"two\")?",
            f"assert fx_al_text(fx_al_decrypt(bob.share(), {q(OWN)}, second.clone())?) == \"two\"",
        ])
    if case == 11:
        return host(parties() + [
            f"let _change = fx_al_process_bundle("
            f"alice.share(), {q(PEER)}, "
            "fx_al_bundle(bob.share(), 2)?)?",
            f"let first = fx_al_encrypt(alice.share(), {q(PEER)}, \"one\")?",
        ] + refusal([
            f"let _ = fx_al_decrypt(alice.share(), {q(PEER)}, first.clone())?",
        ], "UntrustedIdentity") + [
            f"let whisper = {P}.SerializedCiphertext {{",
            f"    kind: {P}.CiphertextMessageType.Whisper,",
            "    bytes: first.bytes.clone(),",
            "}",
        ] + refusal([
            f"let _ = fx_al_decrypt(bob.share(), {q(OWN)}, whisper.clone())?",
        ], "SessionNotFound"))
    if case == 12:
        return [
            f"let record = {P}.sig_sender_record_new()",
            "let id4: [u8; 4] = [1, 2, 3, 4]",
            f"let bytes = {P}.sig_create_sender_distribution("
            "mut record, fx_fill32(90), fx_fill32(91), id4)",
            f"let dist = {P}.sig_sender_distribution_decode(bytes)?",
            f"assert dist.id == {fx['distribution_id']}",
            "assert dist.iteration == 0",
            f"assert fx_vec_hex(dist.chain_key.to_vec()) == {q(fx['distribution_chain'])}",
            f"assert fx_vec_hex(dist.signing_key.to_vec()) == {q(fx['distribution_signing'])}",
            f"let again = {P}.sig_create_sender_distribution("
            "mut record, fx_fill32(92), fx_fill32(93), id4)",
            "assert again == bytes",
        ]
    if case == 13:
        return [
            f"let msg = {P}.SigSignalMessage {{",
            "    ratchet: fx_fill32(68),",
            "    counter: 5,",
            "    previous_counter: 2,",
            "    ciphertext: [9, 8, 7],",
            "    mac: [1, 2, 3, 4, 5, 6, 7, 8],",
            "}",
            f"let bytes = {P}.sig_signal_encode(msg.clone(), 3)",
            "assert bytes[0] == 51",
            f"let decoded = {P}.sig_signal_decode(bytes)?",
            "assert decoded.counter == 5",
            "assert decoded.previous_counter == 2",
            "assert decoded.ciphertext == [9, 8, 7]",
            "assert decoded.ratchet == fx_fill32(68)",
        ] + refusal([
            f"let _ = {P}.sig_signal_decode([35, 10, 0])?",
        ], "Version", f"{P}.EngineErrorKind.code")
    if case == 14:
        return [
            f"let inner = {P}.sig_signal_encode({P}.SigSignalMessage {{",
            "    ratchet: fx_fill32(68), counter: 0,",
            "    previous_counter: 0, ciphertext: [1],",
            "    mac: [0, 0, 0, 0, 0, 0, 0, 0],",
            "}, 3)",
            f"let wrapper = {P}.SigPreKeyMessage {{",
            "    registration: 1111,",
            "    pre_key_id: Option.Some(9),",
            "    signed_pre_key_id: 7,",
            "    base_key: fx_fill32(34),",
            "    identity: fx_fill32(17),",
            "    message: inner.clone(),",
            "    kyber_pre_key_id: Option.None,",
            "    kyber_ciphertext: Option.None,",
            "}",
            f"let bytes = {P}.sig_prekey_encode(wrapper.clone(), 3)",
            "assert bytes[0] == 51",
            f"let decoded = {P}.sig_prekey_decode(bytes)?",
            "assert decoded.registration == 1111",
            "assert decoded.pre_key_id == Option.Some(9)",
            "assert decoded.signed_pre_key_id == 7",
            "assert decoded.base_key == fx_fill32(34)",
            "assert decoded.identity == fx_fill32(17)",
            "assert decoded.message == inner",
        ]
    if case == 15:
        return [
            f"let alice_id = {P}.curve_key_pair_from_secret(fx_fill32(17))",
            f"let alice_base = {P}.curve_key_pair_from_secret(fx_fill32(34))",
            f"let bob_id = {P}.curve_key_pair_from_secret(fx_fill32(51))",
            f"let bob_spk = {P}.curve_key_pair_from_secret(fx_fill32(68))",
            f"let session = {P}.sig_initialize_responder("
            f"{P}.SigResponderParams {{",
            "    local_identity: bob_id.clone(),",
            "    local_registration: 2222,",
            "    local_signed_pre_key: bob_spk.clone(),",
            "    local_one_time_pre_key: Option.None,",
            "    remote_identity: alice_id.public,",
            "    remote_base_key: alice_base.public,",
            "    remote_registration: 1111,",
            "})?",
            f"let record = {P}.sig_session_record_new(session.clone())",
        ] + refusal([
            f"let _ = {P}.sig_session_encrypt(mut record, std.bytes.of_str(\"hello\"))?",
        ], "ReservationRequired", f"{P}.EngineErrorKind.code") + [
            f"{P}.sig_reservation_waive(mut record.reservation)",
            f"let bytes = {P}.sig_session_encrypt("
            "mut record, std.bytes.of_str(\"hello\"))?",
            "assert bytes[0] == 51",
        ]
    raise AssertionError(case)


def gen_10al(fx, check):
    if check["kind"] != "10al.body":
        raise AssertionError(check["kind"])
    return body(check["case"], fx)
