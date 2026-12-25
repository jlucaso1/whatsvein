#!/usr/bin/env python3
"""Seal parcel 11 slice 11d append-only after P11-1500.

Cases are computed by seal_11d_models.py independently of
the candidate. The first 1500 checks stay byte-identical;
new checks append. Regenerate from the repository root:
python3 contract/sealed/parcel11/oracle/seal_11d.py
"""
from __future__ import annotations

import base64
import hashlib
import itertools
import json
import struct
from pathlib import Path

from seal_11d_models import (
    CASES, PIN, add, aes128_gcm_seal, android_allocate,
    apk_descriptors, apk_sender_sub, assoc_on_chunk, blist,
    bbool, bstr, candidate_priority, crc32, crc32c,
    data_value, derive_ssrc, dial_decide, dtls_protect,
    dtls_record, encode_stun, error_code, is_complete,
    key_block, master_secret, pair_priority, parse_attrs,
    prf, role_conflict, sctp_chunk, sctp_packet, stun_attr,
    voip_sender_sub, wasm_allocate, wasm_descriptors,
    wasm_group_allocate, wasm_group_receiver,
    wasm_group_sender, xor_endpoint,
)

P = "parcel11_voip."
ROOT = Path(__file__).resolve().parents[4]
CONTRACT = ROOT / "contract" / "sealed" / "parcel11"

# NIST GCM vector sanity for the transcribed AES-GCM model.
assert aes128_gcm_seal(
    bytes(16), bytes(12), b"", b"").hex() == \
    "58e2fccefa7e3061367f1d57a4e7455a"
assert crc32c(b"123456789") == 0xE3069283

TX = bytes(range(1, 13))
KEY = b"relay-key"
TOKEN = bytes([0xAA, 0xBB, 0xCC, 0xDD])

# --- STUN constants and wire ---
for name, value in [
        ("STUN_MAGIC", 0x2112A442),
        ("STUN_ATTR_MESSAGE_INTEGRITY", 8),
        ("STUN_ATTR_ERROR_CODE", 9),
        ("STUN_ATTR_WASM_RELAY_ENDPOINT", 22),
        ("STUN_ATTR_FINGERPRINT", 0x8028),
        ("STUN_ATTR_RELAY_TOKEN", 0x4000),
        ("STUN_ATTR_RECEIVER_SUBSCRIPTIONS", 0x4021),
        ("STUN_ATTR_SENDER_SUBSCRIPTIONS", 0x4023),
        ("STUN_ATTR_STREAM_DESCRIPTORS", 0x4024),
        ("STUN_ATTR_SENDER_SUBSCRIPTIONS_V2", 0x4025),
        ("STUN_ATTR_PARTICIPANT_COUNT", 0x805A),
        ("STUN_MSG_BINDING_REQUEST", 1),
        ("STUN_MSG_ALLOCATE_REQUEST", 3),
        ("STUN_MSG_BINDING_SUCCESS", 0x0101),
        ("STUN_MSG_BINDING_ERROR", 0x0111),
        ("STUN_MSG_ALLOCATE_SUCCESS", 0x0103),
        ("STUN_MSG_ALLOCATE_ERROR", 0x0113),
        ("STUN_MSG_WHATSAPP_PING", 0x0801),
        ("STUN_MSG_WHATSAPP_PONG", 0x0802)]:
    add(f"stun constant {name}",
        [f"assert {P}{name} == {value}"])

for value in [b"", b"a", b"ab", b"abc", b"abcd", b"hello world"]:
    expected = stun_attr(0x4000, value)
    add(f"stun attr len {len(value)}",
        [f"assert {P}stun_attr(16384, {blist(value)})"
         f" == {blist(expected)}"])

for value in [b"", b"123456789", b"\x00" * 20, bytes(range(64))]:
    add(f"stun crc32 len {len(value)}",
        [f"assert {P}stun_crc32({blist(value)})"
         f" == {crc32(value)}"])

for msg_type, key, fp in itertools.product(
        [1, 3, 0x0101], [None, KEY], [False, True]):
    attrs = stun_attr(0x4000, TOKEN)
    expected = encode_stun(msg_type, TX, attrs, key, fp)
    key_expr = "Option.None" if key is None else \
        f"Option.Some({blist(key)})"
    add(f"stun encode type {msg_type} key {key is not None} fp {fp}",
        [f"assert {P}encode_stun_request({msg_type}, {blist(TX)},"
         f" {blist(attrs)}, {key_expr}, {bbool(fp)})"
         f" == {blist(expected)}",
         f"assert {P}is_complete_stun({blist(expected)})"])

for ip, port in [("1.2.3.4", 3480), ("198.51.100.9", 3478),
                 ("0.0.0.0", 0), ("255.255.255.255", 65535)]:
    expected = xor_endpoint(ip, port)
    add(f"xor endpoint {ip}:{port}",
        [f"assert {P}encode_xor_relay_endpoint({bstr(ip)}, {port})"
         f" == Option.Some({blist(expected)})"])
for ip in ["1.2.bad.3.4", "1.2.256.3.4", "1.2..3.4",
           "1.2.3", "1.2.3.4.5", "", "1.2.3."]:
    add(f"xor endpoint rejects {ip!r}",
        [f"assert {P}encode_xor_relay_endpoint({bstr(ip)}, 3480)"
         " .is_none()".replace(" .", ".")])

for ssrc in [0, 1, 0xDEADBEEF]:
    expected = bytes([1]) + struct.pack(">I", ssrc)
    add(f"native sender subscription {ssrc}",
        [f"assert {P}create_native_sender_subscription({ssrc})"
         f" == {blist(expected)}"])

for slot in range(9):
    expected = derive_ssrc("CALL1", "12345@lid", slot)
    add(f"wasm ssrc slot {slot}",
        [f"assert {P}derive_wasm_participant_ssrc("
         f"{bstr('CALL1')}, {bstr('12345@lid')}, {slot})"
         f" == {expected}"])
add("wasm slot words",
    [f"assert {P}wasm_stream_slot_words()"
     " == [0, 1, 4, 2, 3, 5, 7, 8, 6]"])

SSRCS = [1000 + i * 111 for i in range(9)]
for ssrcs, hbh in [(SSRCS, [0, 0]), (SSRCS, [77, 88]),
                   ([0] * 9, [0, 0]),
                   ([5, 0, 0, 0, 0, 0, 0, 0, 9], [3, 0])]:
    expected = wasm_descriptors(ssrcs, hbh)
    add(f"wasm descriptors {ssrcs[0]} hbh {hbh}",
        [f"assert {P}create_wasm_stream_descriptors_from_ssrcs("
         f"{blist(ssrcs)}, {blist(hbh)}) == {blist(expected)}"])

for pids in [[], [7], [3, 1, 3, 2], [9, 8]]:
    expected = wasm_group_sender(SSRCS, 4242, pids)
    add(f"wasm group sender pids {pids}",
        [f"assert {P}create_wasm_group_sender_subscriptions("
         f"{blist(SSRCS)}, 4242, {blist(pids)})"
         f" == {blist(expected)}"])
    expected = wasm_group_receiver(pids)
    add(f"wasm group receiver pids {pids}",
        [f"assert {P}create_wasm_group_receiver_subscriptions("
         f"{blist(pids)}) == {blist(expected)}"])

ENDPOINT_XOR = xor_endpoint("198.51.100.9", 3480)
for pids in [[], [7], [2, 1]]:
    expected = wasm_group_allocate(
        TX, TOKEN, ENDPOINT_XOR, KEY, SSRCS, 4242,
        [77, 88], pids)
    add(f"wasm group allocate pids {pids}",
        [f"let request = {P}WasmGroupAllocate {{",
         f"    tx: {blist(TX)}, relay_token: {blist(TOKEN)},",
         f"    endpoint_xor: {blist(ENDPOINT_XOR)},",
         f"    integrity_key: {blist(KEY)},",
         f"    stream_ssrcs: {blist(SSRCS)},",
         "    app_data_ssrc: 4242, hbh_fec_ssrcs: [77, 88],",
         f"    participant_pids: {blist(pids)},",
         "}",
         f"assert {P}build_wasm_group_stun_allocate_request(request)"
         f" == {blist(expected)}"])

expected = wasm_allocate(TX, TOKEN, ENDPOINT_XOR, KEY,
                        "CALL1", "12345@lid")
add("wasm allocate",
    [f"assert {P}build_wasm_stun_allocate_request({blist(TX)},"
     f" {blist(TOKEN)}, {blist(ENDPOINT_XOR)}, {blist(KEY)},"
     f" {bstr('CALL1')}, {bstr('12345@lid')})"
     f" == {blist(expected)}"])

for ssrc in [0, 123456]:
    add(f"voip sender sub {ssrc}",
        [f"assert {P}create_voip_sender_subscriptions({ssrc})"
         f" == {blist(voip_sender_sub(ssrc))}"])
    add(f"apk descriptors {ssrc}",
        [f"assert {P}create_apk_stream_descriptors({ssrc})"
         f" == {blist(apk_descriptors(ssrc))}"])
    for pid in [None, 7]:
        pid_expr = "Option.None" if pid is None else \
            f"Option.Some({pid})"
        add(f"apk sender sub {ssrc} pid {pid}",
            [f"assert {P}create_apk_sender_subscriptions({ssrc},"
             f" {pid_expr}) == {blist(apk_sender_sub(ssrc, pid))}"])

for pid, fp in [(None, False), (7, True), (7, False)]:
    expected = android_allocate(TX, TOKEN, 999, pid, KEY, fp)
    pid_expr = "Option.None" if pid is None else \
        f"Option.Some({pid})"
    add(f"android allocate pid {pid} fp {fp}",
        [f"assert {P}build_android_stun_allocate_request("
         f"{blist(TX)}, {blist(TOKEN)}, 999, {pid_expr},"
         f" {blist(KEY)}, {bbool(fp)}) == {blist(expected)}"])

ping = encode_stun(0x0801, TX, b"", None, False)
add("whatsapp ping",
    [f"assert {P}build_whatsapp_ping({blist(TX)})"
     f" == {blist(ping)}"])

# Predicates and parsers over crafted packets.
binding = encode_stun(1, TX, b"", KEY, True)
allocate_ok = encode_stun(0x0103, TX, b"", None, False)
allocate_err = encode_stun(
    0x0113, TX,
    stun_attr(0x0009, bytes([0, 0, 4, 1]) + b"Unauthorized"),
    None, False)
binding_err = encode_stun(
    0x0111, TX,
    stun_attr(0x0009, bytes([0, 0, 3, 0]) + b"Try Alternate"),
    None, False)
pong = encode_stun(0x0802, TX, b"", None, False)
truncated = binding[:-3]
bad_magic = bytearray(binding)
bad_magic[4] ^= 0xFF
odd_body = bytearray(binding)
odd_body[3] = 5
for name, packet in [("binding", binding),
                     ("allocate_ok", allocate_ok),
                     ("allocate_err", allocate_err),
                     ("pong", pong),
                     ("truncated", truncated),
                     ("bad_magic", bytes(bad_magic)),
                     ("odd_body", bytes(odd_body)),
                     ("empty", b""), ("short", b"\x00\x01")]:
    complete = is_complete(packet)
    add(f"stun predicates {name}",
        [f"assert {P}is_complete_stun({blist(packet)})"
         f" == {bbool(complete)}",
         f"assert {P}is_binding_request({blist(packet)})"
         f" == {bbool(complete and packet[:2] == bytes([0, 1]))}",
         f"assert {P}is_allocate_error({blist(packet)})"
         f" == {bbool(complete and packet[:2] == bytes([1, 0x13]))}"])

add("stun message type and tx",
    [f"assert {P}stun_message_type({blist(binding)})"
     " == Option.Some(1)",
     f"assert {P}stun_transaction_id({blist(binding)})"
     f" == Option.Some({blist(TX)})",
     f"assert {P}stun_message_type([0]).is_none()",
     f"assert {P}is_stun_packet([0, 1])",
     f"assert !{P}is_stun_packet([128, 1])"])

for name, packet in [("allocate_err", allocate_err),
                     ("binding_err", binding_err),
                     ("binding", binding)]:
    code = error_code(packet)
    expected = "Option.None" if code is None else \
        f"Option.Some({code})"
    add(f"stun error code {name}",
        [f"assert {P}parse_stun_error_code({blist(packet)})"
         f" == {expected}"])

attrs_packet = encode_stun(
    3, TX, stun_attr(0x4000, TOKEN) + stun_attr(0x4024, b"abc"),
    KEY, True)
parsed = parse_attrs(attrs_packet)
add("stun attribute walk",
    [f"let attrs = {P}parse_stun_attributes({blist(attrs_packet)})",
     f"assert attrs.len() == {len(parsed)}",
     f"assert attrs[0].attr_type == {parsed[0][0]}",
     f"assert attrs[0].value == {blist(parsed[0][1])}",
     f"assert attrs[1].attr_type == {parsed[1][0]}",
     f"assert {P}parse_stun_attributes([1, 2, 3]).is_empty()"])

add("stun verify integrity and fingerprint",
    [f"assert {P}stun_verify_message_integrity("
     f"{blist(binding)}, {blist(KEY)})",
     f"assert !{P}stun_verify_message_integrity("
     f"{blist(binding)}, {blist(b'wrong')})",
     f"assert {P}stun_verify_fingerprint({blist(binding)})",
     f"assert !{P}stun_verify_fingerprint({blist(allocate_ok)})"])

response = encode_stun(0x0101, TX, b"", KEY, True)
add("binding success response",
    [f"assert {P}stun_binding_success_response("
     f"{blist(binding)}, {blist(KEY)})"
     f" == Option.Some({blist(response)})",
     f"assert {P}stun_binding_success_response("
     f"{blist(allocate_ok)}, {blist(KEY)}).is_none()"])

add("whatsapp pong matching",
    [f"assert {P}is_whatsapp_pong({blist(pong)},"
     f" Option.Some({blist(TX)}))",
     f"assert {P}is_whatsapp_pong({blist(pong)}, Option.None)",
     f"assert !{P}is_whatsapp_pong({blist(pong)},"
     f" Option.Some({blist(bytes(12))}))",
     f"assert !{P}is_whatsapp_pong({blist(binding)}, Option.None)"])

# --- ICE ---
for kind, code in [("Host", "host"), ("Srflx", "srflx"),
                   ("Prflx", "prflx"), ("Relay", "relay")]:
    add(f"ice candidate type {kind}",
        [f"assert {P}IceCandidateType.code({P}IceCandidateType.{kind})"
         f" == {bstr(code)}",
         f"assert {P}ice_candidate_type_from_code({bstr(code)})"
         f" == Option.Some({P}IceCandidateType.{kind})"])
add("ice candidate type unknown",
    [f"assert {P}ice_candidate_type_from_code(\"bogus\").is_none()"])

for kind in ["host", "prflx", "srflx", "relay"]:
    for local, component in [(65535, 1), (0, 1), (100, 2),
                             (70000, 300)]:
        expected = candidate_priority(kind, local, component)
        add(f"ice priority {kind} {local} {component}",
            [f"assert {P}ice_candidate_priority("
             f"{P}ice_candidate_type_from_code({bstr(kind)})"
             f" ?? {P}IceCandidateType.Host, {local}, {component})"
             f" == {expected}"])

for controlling, controlled in [(2130706431, 16777215),
                                (100, 200), (200, 100),
                                (500, 500)]:
    add(f"ice pair priority {controlling} {controlled}",
        [f"assert {P}ice_pair_priority({controlling},"
         f" {controlled})"
         f" == {pair_priority(controlling, controlled)}"])

for local, remote in itertools.product(
        ["controlling", "controlled"], repeat=2):
    for local_tie, remote_tie in [(5, 3), (3, 5), (4, 4)]:
        expected = role_conflict(local, remote,
                                 local_tie, remote_tie)
        add(f"ice role conflict {local} {remote} "
            f"{local_tie} {remote_tie}",
            [f"assert {P}IceRoleConflict.code({P}ice_role_conflict("
             f"{P}IceRole.{local.capitalize()},"
             f" {P}IceRole.{remote.capitalize()},"
             f" {local_tie}, {remote_tie})) == {bstr(expected)}"])

add("ice candidate sdp roundtrip",
    [f"let candidate = {P}ice_candidate_new("
     f"{P}IceCandidateType.Srflx, \"203.0.113.7\", 62000, 1, 65535)",
     f"candidate = {P}ice_candidate_with_related("
     "candidate, \"192.0.2.1\", 5000)",
     f"let line = {P}ice_candidate_sdp(candidate.clone())",
     "assert line.starts_with(\"candidate:srflx-203.0.113.7-udp"
     " 1 udp \")",
     f"match {P}ice_candidate_parse_sdp(line) {{",
     "    Option.Some(parsed) => {",
     "        assert parsed.ip == \"203.0.113.7\"",
     "        assert parsed.port == 62000",
     "        assert parsed.related_ip == \"192.0.2.1\"",
     "        assert parsed.related_port == 5000",
     "        assert parsed.priority == candidate.priority",
     "    },",
     "    Option.None => assert false,",
     "}",
     f"assert {P}ice_candidate_parse_sdp(\"bogus\").is_none()"])

add("ice checklist order and completion",
    [f"let local: Vec<{P}IceCandidate> = [{P}ice_candidate_new({P}IceCandidateType.Host,"
     " \"192.0.2.1\", 5000, 1, 65535),"
     f" {P}ice_candidate_new({P}IceCandidateType.Relay,"
     " \"198.51.100.9\", 3480, 1, 65535)]",
     f"let remote: Vec<{P}IceCandidate> = [{P}ice_candidate_new({P}IceCandidateType.Host,"
     " \"192.0.2.2\", 5000, 1, 65535)]",
     f"let checklist = {P}ice_checklist_new(local, remote,"
     f" {P}IceRole.Controlling)",
     "assert checklist.pairs.len() == 2",
     "assert checklist.pairs[0].local_index == 0",
     f"assert {P}IceChecklistState.code("
     f"{P}ice_checklist_state(checklist.clone())) == \"Running\"",
     f"let unfrozen = {P}ice_checklist_unfreeze_next(checklist)",
     "assert unfrozen.1 == Option.Some(0)",
     f"let started = {P}ice_checklist_start_check(unfrozen.0, 0)",
     "assert started.pairs[0].checks == 1",
     f"let failed = {P}ice_checklist_check_failed(started.clone(), 0)",
     f"assert {P}IcePairState.code(failed.pairs[0].state)"
     " == \"Failed\"",
     f"let done = {P}ice_checklist_check_succeeded(started, 0, true)",
     f"assert {P}IceChecklistState.code("
     f"{P}ice_checklist_state(done.clone())) == \"Completed\"",
     f"assert {P}ice_checklist_selected(done).is_some()"])

add("ice checklist empty failed",
    [f"let none_local: Vec<{P}IceCandidate> = []",
     f"let checklist = {P}ice_checklist_new(none_local, none_local,"
     f" {P}IceRole.Controlled)",
     f"assert {P}IceChecklistState.code("
     f"{P}ice_checklist_state(checklist)) == \"Failed\""])

# Binding request/success wire.
username = "remoteUfrag:localUfrag"
attrs = stun_attr(0x0006, username.encode())
attrs += stun_attr(0x0024, struct.pack(">I", 2130706431))
attrs += stun_attr(0x802A, struct.pack(">Q", 12345))
attrs += stun_attr(0x0025, b"")
expected = encode_stun(1, TX, attrs, b"pwd", True)
add("ice binding request controlling use-candidate",
    [f"assert {P}ice_binding_request({blist(TX)},"
     f" {bstr(username)}, 2130706431, {P}IceRole.Controlling,"
     f" 12345, true, {blist(b'pwd')}) == {blist(expected)}"])
attrs = stun_attr(0x0006, username.encode())
attrs += stun_attr(0x0024, struct.pack(">I", 100))
attrs += stun_attr(0x8029, struct.pack(">Q", 999))
expected = encode_stun(1, TX, attrs, b"pwd", True)
add("ice binding request controlled",
    [f"assert {P}ice_binding_request({blist(TX)},"
     f" {bstr(username)}, 100, {P}IceRole.Controlled,"
     f" 999, false, {blist(b'pwd')}) == {blist(expected)}"])

mapped = struct.pack(">H", 1) + xor_endpoint("203.0.113.7", 62000)
expected = encode_stun(
    0x0101, TX, stun_attr(0x0020, mapped), b"pwd", True)
add("ice binding success xor mapped",
    [f"assert {P}ice_binding_success({blist(TX)},"
     f" \"203.0.113.7\", 62000, {blist(b'pwd')})"
     f" == Option.Some({blist(expected)})",
     f"match {P}ice_xor_mapped_address({blist(expected)}) {{",
     "    Option.Some(mapped) => {",
     "        assert mapped.0 == \"203.0.113.7\"",
     "        assert mapped.1 == 62000",
     "    },",
     "    Option.None => assert false,",
     "}"])

add("ice consent timing",
    [f"let consent = {P}ice_consent_new(1000)",
     f"assert !{P}ice_consent_check_due(consent.clone(), 5999)",
     f"assert {P}ice_consent_check_due(consent.clone(), 6000)",
     f"assert !{P}ice_consent_expired(consent.clone(), 30999)",
     f"assert {P}ice_consent_expired(consent.clone(), 31000)",
     f"let refreshed = {P}ice_consent_refreshed(consent, 20000)",
     f"assert !{P}ice_consent_expired(refreshed, 49999)"])

for data in [b"", b"f", b"fo", b"foo", b"foob", b"fooba",
             b"foobar", bytes([0xAA, 0xBB, 0xCC])]:
    expected = base64.b64encode(data).decode()
    add(f"base64 {data!r}",
        [f"assert {P}voip_base64_standard({blist(data)})"
         f" == {bstr(expected)}"])

add("ice ufrag derivation",
    [f"assert {P}endpoint_ice_ufrag({blist(bytes([0xAA, 0xBB, 0xCC]))},"
     f" {blist(bytes([0x11, 0x22, 0x33]))}) == \"qrvM\"",
     f"assert {P}endpoint_ice_ufrag([],"
     f" {blist(bytes([0x11, 0x22, 0x33]))}) == \"ESIz\"",
     f"assert {P}token_to_ice_ufrag([]) == \"\"",
     f"assert {P}relay_key_for_sdp(Option.None) == \"\"",
     f"assert {P}relay_key_for_sdp(Option.Some({blist(KEY)}))"
     f" == {bstr(base64.b64encode(KEY).decode())}"])

add("relay endpoint params",
    [f"match {P}relay_endpoint_params_from_spec("
     f"\"198.51.100.9\", 3480, {blist(bytes([0xAA, 0xBB, 0xCC]))},"
     f" {blist(bytes([0x11, 0x22, 0x33]))},"
     f" {blist(b'EBESExQVFhcYGRobHB0eHw==')}) {{",
     "    Option.Some(params) => {",
     "        assert params.ice_ufrag == \"qrvM\"",
     "        assert params.ice_pwd == \"EBESExQVFhcYGRobHB0eHw==\"",
     f"        let debug = {P}relay_endpoint_params_debug(params)",
     "        assert debug.contains(\"198.51.100.9:3480\")",
     "        assert !debug.contains(\"qrvM\")",
     "    },",
     "    Option.None => assert false,",
     "}",
     f"assert {P}relay_endpoint_params_from_spec("
     "\"999.1.1.1\", 3480, [], [], []).is_none()",
     f"assert {P}relay_endpoint_params_from_spec("
     "\"198.51.100.9\", 70000, [], [], []).is_none()"])

# --- DTLS ---
for name, value in [
        ("DTLS_CONTENT_CHANGE_CIPHER_SPEC", 20),
        ("DTLS_CONTENT_ALERT", 21),
        ("DTLS_CONTENT_HANDSHAKE", 22),
        ("DTLS_CONTENT_APPLICATION_DATA", 23),
        ("DTLS_VERSION_1_0", 0xFEFF),
        ("DTLS_VERSION_1_2", 0xFEFD),
        ("DTLS_RECORD_HEADER_LEN", 13),
        ("DTLS_HANDSHAKE_HEADER_LEN", 12)]:
    add(f"dtls constant {name}",
        [f"assert {P}{name} == {value}"])

for content_type, code in [(20, "ChangeCipherSpec"),
                           (21, "Alert"), (22, "Handshake"),
                           (23, "ApplicationData"),
                           (99, "Unknown")]:
    add(f"dtls content type {content_type}",
        [f"assert {P}dtls_content_type_code({content_type})"
         f" == {bstr(code)}"])

record_bytes = dtls_record(23, 0xFEFD, 1, 42, b"\x0a\x14\x1e")
add("dtls record encode parse",
    [f"let record = {P}DtlsRecord {{",
     "    content_type: 23, version: 65277, epoch: 1,",
     "    sequence: 42, fragment: [10, 20, 30],",
     "}",
     f"assert {P}dtls_record_encode(record)"
     f" == {blist(record_bytes)}",
     f"match {P}dtls_record_parse({blist(record_bytes)}) {{",
     "    Option.Some(parsed) => {",
     "        assert parsed.0.epoch == 1",
     "        assert parsed.0.sequence == 42",
     "        assert parsed.0.fragment == [10, 20, 30]",
     f"        assert parsed.1 == {len(record_bytes)}",
     "    },",
     "    Option.None => assert false,",
     "}",
     f"assert {P}dtls_is_record({blist(record_bytes)})",
     f"assert !{P}dtls_is_record({blist(binding)})",
     f"assert {P}dtls_record_parse([23, 254]).is_none()"])

two_records = record_bytes + dtls_record(21, 0xFEFD, 1, 43,
                                         bytes([1, 0]))
add("dtls records walk datagram",
    [f"let records = {P}dtls_records_parse({blist(two_records)})",
     "assert records.len() == 2",
     "assert records[1].content_type == 21"])

for level, description, code in [
        (1, 0, "close_notify"), (2, 40, "handshake_failure"),
        (2, 20, "bad_record_mac"), (2, 50, "decode_error"),
        (2, 70, "protocol_version"), (1, 90, "user_canceled"),
        (2, 999 % 256, "unknown")]:
    add(f"dtls alert {level} {description}",
        [f"let alert = {P}DtlsAlert {{ level: {level},"
         f" description: {description} }}",
         f"assert {P}dtls_alert_encode(alert)"
         f" == [{level}, {description}]",
         f"assert {P}dtls_alert_description_code({description})"
         f" == {bstr(code)}",
         f"assert {P}dtls_alert_is_fatal_or_close(alert)"
         f" == {bbool(level == 2 or description == 0)}"])

add("dtls close notify and ccs records",
    [f"assert {P}dtls_close_notify_record(1, 5)"
     f" == {blist(dtls_record(21, 0xFEFD, 1, 5, bytes([1, 0])))}",
     f"assert {P}dtls_change_cipher_spec_record(0, 3)"
     f" == {blist(dtls_record(20, 0xFEFD, 0, 3, bytes([1])))}"])

for msg_type, code in [
        (0, "hello_request"), (1, "client_hello"),
        (2, "server_hello"), (3, "hello_verify_request"),
        (11, "certificate"), (12, "server_key_exchange"),
        (13, "certificate_request"), (14, "server_hello_done"),
        (15, "certificate_verify"),
        (16, "client_key_exchange"), (20, "finished"),
        (99, "unknown")]:
    add(f"dtls handshake type {msg_type}",
        [f"assert {P}dtls_handshake_type_code({msg_type})"
         f" == {bstr(code)}"])

handshake = bytes([1]) + (4).to_bytes(3, "big") \
    + struct.pack(">H", 7) + (0).to_bytes(3, "big") \
    + (4).to_bytes(3, "big") + b"body"
add("dtls handshake encode parse",
    [f"let message = {P}dtls_handshake_new(1, 7, {blist(b'body')})",
     f"assert {P}dtls_handshake_encode(message)"
     f" == {blist(handshake)}",
     f"assert {P}dtls_handshake_is_complete(message)",
     f"match {P}dtls_handshake_parse({blist(handshake)}) {{",
     "    Option.Some(parsed) => {",
     "        assert parsed.msg_type == 1",
     "        assert parsed.message_seq == 7",
     f"        assert parsed.body == {blist(b'body')}",
     "    },",
     "    Option.None => assert false,",
     "}"])

random32 = bytes(range(32))
client_hello = struct.pack(">H", 0xFEFD) + random32 \
    + bytes([0]) + bytes([4]) + b"cook" \
    + struct.pack(">H", 4) + struct.pack(">HH", 0xC02B, 0xC02F) \
    + bytes([1, 0])
add("dtls client hello wire",
    [f"let hello = {P}DtlsClientHello {{",
     "    version: 65277,",
     f"    random: {blist(random32)}, session_id: [],",
     f"    cookie: {blist(b'cook')},",
     "    cipher_suites: [49195, 49199],",
     "    compression_methods: [0], extensions: [],",
     "}",
     f"assert {P}dtls_client_hello_encode(hello)"
     f" == {blist(client_hello)}",
     f"match {P}dtls_client_hello_parse({blist(client_hello)}) {{",
     "    Option.Some(parsed) => {",
     f"        assert parsed.cookie == {blist(b'cook')}",
     "        assert parsed.cipher_suites == [49195, 49199]",
     "    },",
     "    Option.None => assert false,",
     "}",
     f"assert {P}dtls_client_hello_parse([1, 2]).is_none()"])

server_hello = struct.pack(">H", 0xFEFD) + random32 \
    + bytes([0]) + struct.pack(">H", 0xC02B) + bytes([0])
add("dtls server hello wire",
    [f"let hello = {P}DtlsServerHello {{",
     "    version: 65277,",
     f"    random: {blist(random32)}, session_id: [],",
     "    cipher_suite: 49195, compression_method: 0,",
     "    extensions: [],",
     "}",
     f"assert {P}dtls_server_hello_encode(hello)"
     f" == {blist(server_hello)}",
     f"match {P}dtls_server_hello_parse({blist(server_hello)}) {{",
     "    Option.Some(parsed) => {",
     "        assert parsed.cipher_suite == 49195",
     "    },",
     "    Option.None => assert false,",
     "}"])

verify = struct.pack(">H", 0xFEFD) + bytes([4]) + b"cook"
add("dtls hello verify wire",
    [f"let request = {P}DtlsHelloVerifyRequest {{",
     f"    version: 65277, cookie: {blist(b'cook')},",
     "}",
     f"assert {P}dtls_hello_verify_encode(request)"
     f" == {blist(verify)}",
     f"match {P}dtls_hello_verify_parse({blist(verify)}) {{",
     "    Option.Some(parsed) => {",
     f"        assert parsed.cookie == {blist(b'cook')}",
     "    },",
     "    Option.None => assert false,",
     "}"])

for suite_id, name, key_len, iv_len, mac_len, aead in [
        (0xC02B, "TLS_ECDHE_ECDSA_WITH_AES_128_GCM_SHA256",
         16, 4, 0, True),
        (0xC02F, "TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256",
         16, 4, 0, True),
        (0xC02C, "TLS_ECDHE_ECDSA_WITH_AES_256_GCM_SHA384",
         32, 4, 0, True),
        (0xCCA9, "TLS_ECDHE_ECDSA_WITH_CHACHA20_POLY1305_SHA256",
         32, 12, 0, True),
        (0xCCA8, "TLS_ECDHE_RSA_WITH_CHACHA20_POLY1305_SHA256",
         32, 12, 0, True),
        (0xC009, "TLS_ECDHE_ECDSA_WITH_AES_128_CBC_SHA",
         16, 16, 20, False)]:
    add(f"dtls suite {suite_id:#x}",
        [f"match {P}dtls_cipher_suite({suite_id}) {{",
         "    Option.Some(suite) => {",
         f"        assert suite.name == {bstr(name)}",
         f"        assert suite.key_len == {key_len}",
         f"        assert suite.iv_len == {iv_len}",
         f"        assert suite.mac_len == {mac_len}",
         f"        assert suite.aead == {bbool(aead)}",
         "    },",
         "    Option.None => assert false,",
         "}",
         f"assert {P}dtls_suite_record_protection_supported"
         f"({suite_id}) == {bbool(suite_id in (0xC02B, 0xC02F))}"])
add("dtls suite unknown",
    [f"assert {P}dtls_cipher_suite(0).is_none()"])

secret = bytes(range(48))
for label, seed, length in [(b"master secret", b"seed", 48),
                            (b"key expansion", b"s", 40),
                            (b"client finished", bytes(32), 12)]:
    expected = prf(secret, label, seed, length)
    add(f"dtls prf {label.decode()} {length}",
        [f"assert {P}dtls_prf({blist(secret)},"
         f" {bstr(label.decode())}, {blist(seed)}, {length})"
         f" == {blist(expected)}"])

pre_master = bytes([0xAB] * 32)
client_random = bytes(range(32))
server_random = bytes(range(32, 64))
master = master_secret(pre_master, client_random, server_random)
add("dtls master secret",
    [f"assert {P}dtls_master_secret({blist(pre_master)},"
     f" {blist(client_random)}, {blist(server_random)})"
     f" == {blist(master)}"])

block = key_block(master, server_random, client_random, 40)
add("dtls key block",
    [f"assert {P}dtls_key_block({blist(master)},"
     f" {blist(server_random)}, {blist(client_random)}, 40)"
     f" == {blist(block)}",
     f"match {P}dtls_cipher_suite(49195) {{",
     "    Option.Some(suite) => {",
     f"        let material = {P}dtls_key_material("
     f"{blist(master)}, {blist(server_random)},"
     f" {blist(client_random)}, suite)",
     f"        assert material.client_key == {blist(block[0:16])}",
     f"        assert material.server_key == {blist(block[16:32])}",
     f"        assert material.client_iv == {blist(block[32:36])}",
     f"        assert material.server_iv == {blist(block[36:40])}",
     "        assert material.client_mac.is_empty()",
     "    },",
     "    Option.None => assert false,",
     "}"])

transcript = hashlib.sha256(b"hello" + b"world").digest()
for is_client, label in [(True, b"client finished"),
                         (False, b"server finished")]:
    expected = prf(master, label, transcript, 12)
    add(f"dtls finished {label.decode()}",
        [f"assert {P}dtls_finished_verify_data({blist(master)},"
         f" {bbool(is_client)}, {blist(transcript)})"
         f" == {blist(expected)}"])
add("dtls transcript hash",
    [f"assert {P}dtls_transcript_hash("
     f"[{blist(b'hello')}, {blist(b'world')}])"
     f" == {blist(transcript)}"])

gcm_key = block[0:16]
gcm_salt = block[32:36]
for epoch, sequence, plaintext in [
        (1, 0, b""), (1, 7, b"hi"),
        (1, 0x010203040506, bytes(range(100)))]:
    expected = dtls_protect(gcm_key, gcm_salt, epoch,
                            sequence, 23, plaintext)
    add(f"dtls gcm protect seq {sequence} len {len(plaintext)}",
        [f"assert {P}dtls_record_protect({blist(gcm_key)},"
         f" {blist(gcm_salt)}, {epoch}, {sequence}, 23,"
         f" {blist(plaintext)}) == Option.Some({blist(expected)})",
         f"match {P}dtls_record_parse({blist(expected)}) {{",
         "    Option.Some(parsed) => {",
         f"        assert {P}dtls_record_unprotect("
         f"{blist(gcm_key)}, {blist(gcm_salt)}, parsed.0)"
         f" == Option.Some({blist(plaintext)})",
         "    },",
         "    Option.None => assert false,",
         "}"])

tampered = bytearray(dtls_protect(gcm_key, gcm_salt, 1, 7,
                                  23, b"hi"))
tampered[-1] ^= 1
add("dtls gcm tamper rejected",
    [f"match {P}dtls_record_parse({blist(bytes(tampered))}) {{",
     "    Option.Some(parsed) => {",
     f"        assert {P}dtls_record_unprotect({blist(gcm_key)},"
     f" {blist(gcm_salt)}, parsed.0).is_none()",
     "    },",
     "    Option.None => assert false,",
     "}",
     f"assert {P}dtls_record_protect([1], {blist(gcm_salt)},"
     " 1, 0, 23, []).is_none()"])

for attempt, timeout in [(0, 1000), (1, 2000), (2, 4000),
                         (5, 32000), (6, 60000), (20, 60000)]:
    add(f"dtls flight timeout {attempt}",
        [f"assert {P}dtls_flight_timeout_ms({attempt})"
         f" == {timeout}"])

add("dtls replay window",
    [f"let window = {P}dtls_replay_window_new(1)",
     f"let first = {P}dtls_replay_accept(window, 1, 10)",
     "assert first.1",
     f"let replay = {P}dtls_replay_accept(first.0.clone(), 1, 10)",
     "assert !replay.1",
     f"let older = {P}dtls_replay_accept(first.0.clone(), 1, 9)",
     "assert older.1",
     f"let wrong_epoch = {P}dtls_replay_accept(first.0.clone(), 2, 11)",
     "assert !wrong_epoch.1",
     f"let jumped = {P}dtls_replay_accept(first.0, 1, 200)",
     "assert jumped.1",
     f"let too_old = {P}dtls_replay_accept(jumped.0, 1, 100)",
     "assert !too_old.1"])

add("oracle dtls config",
    [f"let config = {P}oracle_dtls_config(true)",
     "assert config.is_client",
     "assert config.server_name == \"localhost\"",
     "assert config.cert_name == \"wa-voip\"",
     "assert config.cert_algorithm"
     " == \"PKCS_ECDSA_P256_SHA256\"",
     "assert config.insecure_skip_verify",
     "assert config.version == 65277",
     f"assert !{P}oracle_dtls_config(false).is_client"])

# --- SCTP ---
for value in [b"", b"123456789", bytes(range(64))]:
    add(f"sctp crc32c len {len(value)}",
        [f"assert {P}sctp_crc32c({blist(value)})"
         f" == {crc32c(value)}"])

for chunk_type, code in [
        (0, "DATA"), (1, "INIT"), (2, "INIT_ACK"),
        (3, "SACK"), (4, "HEARTBEAT"), (5, "HEARTBEAT_ACK"),
        (6, "ABORT"), (7, "SHUTDOWN"), (8, "SHUTDOWN_ACK"),
        (9, "ERROR"), (10, "COOKIE_ECHO"), (11, "COOKIE_ACK"),
        (14, "SHUTDOWN_COMPLETE"), (130, "RECONFIG"),
        (192, "FORWARD_TSN"), (99, "UNKNOWN")]:
    add(f"sctp chunk type {chunk_type}",
        [f"assert {P}sctp_chunk_type_code({chunk_type})"
         f" == {bstr(code)}"])

data_chunk = sctp_chunk(0, 7, data_value(100, 0, 0, 53,
                                         b"\x01\x02\x03"))
packet = sctp_packet(5000, 5000, 777, [data_chunk])
add("sctp packet data wire",
    [f"let data = {P}SctpData {{",
     "    tsn: 100, stream_id: 0, stream_seq: 0, ppi: 53,",
     "    unordered: true, beginning: true, ending: true,",
     "    payload: [1, 2, 3],",
     "}",
     f"let packet = {P}SctpPacket {{",
     "    source_port: 5000, destination_port: 5000,",
     f"    verification_tag: 777, chunks: [{P}sctp_data_chunk(data)],",
     "}",
     f"assert {P}sctp_packet_encode(packet) == {blist(packet)}",
     f"assert {P}sctp_packet_checksum_valid({blist(packet)})",
     f"match {P}sctp_packet_parse({blist(packet)}) {{",
     "    Option.Some(parsed) => {",
     "        assert parsed.verification_tag == 777",
     f"        match {P}sctp_data_parse(parsed.chunks[0].clone()) {{",
     "            Option.Some(chunk) => {",
     "                assert chunk.tsn == 100",
     "                assert chunk.payload == [1, 2, 3]",
     "                assert chunk.unordered",
     "            },",
     "            Option.None => assert false,",
     "        }",
     "    },",
     "    Option.None => assert false,",
     "}"])

bad_packet = bytearray(packet)
bad_packet[-1] ^= 1
add("sctp checksum tamper",
    [f"assert !{P}sctp_packet_checksum_valid"
     f"({blist(bytes(bad_packet))})",
     f"assert {P}sctp_packet_parse([0, 1, 2]).is_none()"])

init_value = struct.pack(">IIHHI", 111, 1048576, 10, 10, 500)
cookie_param = struct.pack(">HH", 7, 8) + b"cook"
init_chunk = sctp_chunk(1, 0, init_value)
init_ack_chunk = sctp_chunk(2, 0, init_value + cookie_param)
add("sctp init and cookie",
    [f"let init = {P}SctpInit {{",
     "    initiate_tag: 111, a_rwnd: 1048576,",
     "    outbound_streams: 10, inbound_streams: 10,",
     "    initial_tsn: 500, params: [],",
     "}",
     f"assert {P}sctp_chunk_encode({P}sctp_init_chunk(init, false))"
     f" == {blist(init_chunk)}",
     f"match {P}sctp_packet_parse("
     f"{blist(sctp_packet(5000, 5000, 0, [init_ack_chunk]))}) {{",
     "    Option.Some(parsed) => {",
     f"        match {P}sctp_init_parse(parsed.chunks[0].clone()) {{",
     "            Option.Some(parsed_init) => {",
     "                assert parsed_init.initiate_tag == 111",
     f"                assert {P}sctp_init_cookie(parsed_init)"
     f" == Option.Some({blist(b'cook')})",
     "            },",
     "            Option.None => assert false,",
     "        }",
     "    },",
     "    Option.None => assert false,",
     "}"])

sack_value = struct.pack(">IIHH", 200, 900000, 2, 1)
sack_value += struct.pack(">HHHH", 2, 4, 7, 7)
sack_value += struct.pack(">I", 150)
sack_chunk = sctp_chunk(3, 0, sack_value)
add("sctp sack wire",
    [f"let sack = {P}SctpSack {{",
     "    cumulative_tsn: 200, a_rwnd: 900000,",
     "    gap_blocks: [(2, 4), (7, 7)],",
     "    duplicate_tsns: [150],",
     "}",
     f"assert {P}sctp_chunk_encode({P}sctp_sack_chunk(sack))"
     f" == {blist(sack_chunk)}",
     f"match {P}sctp_packet_parse("
     f"{blist(sctp_packet(5000, 5000, 9, [sack_chunk]))}) {{",
     "    Option.Some(parsed) => {",
     f"        match {P}sctp_sack_parse(parsed.chunks[0].clone()) {{",
     "            Option.Some(parsed_sack) => {",
     "                assert parsed_sack.cumulative_tsn == 200",
     "                assert parsed_sack.gap_blocks.len() == 2",
     "                assert parsed_sack.duplicate_tsns == [150]",
     "            },",
     "            Option.None => assert false,",
     "        }",
     "    },",
     "    Option.None => assert false,",
     "}"])

heartbeat = sctp_chunk(
    4, 0, struct.pack(">HH", 1, 8) + b"info")
add("sctp heartbeat info",
    [f"assert {P}sctp_chunk_encode("
     f"{P}sctp_heartbeat_chunk({blist(b'info')}, false))"
     f" == {blist(heartbeat)}",
     f"match {P}sctp_packet_parse("
     f"{blist(sctp_packet(5000, 5000, 9, [heartbeat]))}) {{",
     "    Option.Some(parsed) => {",
     f"        assert {P}sctp_heartbeat_info(parsed.chunks[0].clone())"
     f" == Option.Some({blist(b'info')})",
     "    },",
     "    Option.None => assert false,",
     "}"])

abort = sctp_chunk(
    6, 1, struct.pack(">HH", 1, 8) + b"bad!")
add("sctp abort causes",
    [f"let chunk = {P}sctp_abort_chunk(true,",
     f"    [{P}SctpErrorCause {{ code: 1, info: {blist(b'bad!')} }}])",
     f"assert {P}sctp_chunk_encode(chunk) == {blist(abort)}",
     f"let causes = {P}sctp_error_causes(chunk)",
     "assert causes.len() == 1 && causes[0].code == 1"])

shutdown = sctp_chunk(7, 0, struct.pack(">I", 321))
add("sctp shutdown cum tsn",
    [f"assert {P}sctp_chunk_encode({P}sctp_shutdown_chunk(321))"
     f" == {blist(shutdown)}",
     f"match {P}sctp_packet_parse("
     f"{blist(sctp_packet(5000, 5000, 9, [shutdown]))}) {{",
     "    Option.Some(parsed) => {",
     f"        assert {P}sctp_shutdown_cumulative_tsn"
     "(parsed.chunks[0].clone()) == Option.Some(321)",
     "    },",
     "    Option.None => assert false,",
     "}"])

forward = sctp_chunk(
    192, 0, struct.pack(">IHHHH", 400, 0, 5, 1, 9))
add("sctp forward tsn wire",
    [f"let chunk = {P}sctp_forward_tsn_chunk({P}SctpForwardTsn {{",
     "    new_cumulative_tsn: 400, streams: [(0, 5), (1, 9)],",
     "})",
     f"assert {P}sctp_chunk_encode(chunk) == {blist(forward)}",
     f"match {P}sctp_forward_tsn_parse(chunk) {{",
     "    Option.Some(parsed) => {",
     "        assert parsed.new_cumulative_tsn == 400",
     "        assert parsed.streams.len() == 2",
     "    },",
     "    Option.None => assert false,",
     "}"])

states = ["Closed", "CookieWait", "CookieEchoed",
          "Established", "ShutdownPending", "ShutdownSent",
          "ShutdownReceived", "ShutdownAckSent"]
for state in states:
    for chunk_type in [1, 2, 6, 7, 8, 10, 11, 14]:
        expected = assoc_on_chunk(state, chunk_type)
        expected_expr = "Option.None" if expected is None else \
            f"Option.Some({P}SctpAssocState.{expected})"
        add(f"sctp assoc {state} chunk {chunk_type}",
            [f"assert {P}sctp_assoc_on_chunk("
             f"{P}SctpAssocState.{state}, {chunk_type})"
             f" == {expected_expr}"])

add("sctp assoc local actions",
    [f"assert {P}sctp_assoc_send_init({P}SctpAssocState.Closed)"
     f" == Option.Some({P}SctpAssocState.CookieWait)",
     f"assert {P}sctp_assoc_send_init({P}SctpAssocState.Established)"
     " .is_none()".replace(" .", "."),
     f"assert {P}sctp_assoc_begin_shutdown"
     f"({P}SctpAssocState.Established)"
     f" == Option.Some({P}SctpAssocState.ShutdownPending)",
     f"assert {P}sctp_assoc_begin_shutdown"
     f"({P}SctpAssocState.ShutdownReceived)"
     f" == Option.Some({P}SctpAssocState.ShutdownAckSent)",
     f"assert {P}sctp_assoc_shutdown_sent"
     f"({P}SctpAssocState.ShutdownPending)"
     f" == Option.Some({P}SctpAssocState.ShutdownSent)"])

add("sctp vtag rules",
    [f"match {P}sctp_packet_parse("
     f"{blist(sctp_packet(5000, 5000, 0, [init_chunk]))}) {{",
     "    Option.Some(parsed) => {",
     f"        assert {P}sctp_vtag_acceptable(parsed, 999)",
     "    },",
     "    Option.None => assert false,",
     "}",
     f"match {P}sctp_packet_parse({blist(packet)}) {{",
     "    Option.Some(parsed) => {",
     f"        assert {P}sctp_vtag_acceptable(parsed.clone(), 777)",
     f"        assert !{P}sctp_vtag_acceptable(parsed, 778)",
     "    },",
     "    Option.None => assert false,",
     "}"])

for a, b, before in [(1, 2, True), (2, 1, False),
                     (5, 5, False), (0xFFFFFFFE, 1, True),
                     (1, 0xFFFFFFFE, False)]:
    add(f"sctp tsn before {a} {b}",
        [f"assert {P}sctp_tsn_before({a}, {b}) == {bbool(before)}"])
add("sctp tsn next wraps",
    [f"assert {P}sctp_tsn_next(4294967295) == 0",
     f"assert {P}sctp_tsn_next(41) == 42"])

for kind, wire, unordered, reliability in [
        ("ReliableOrdered", 0, False, "none"),
        ("PartialReliableRexmit", 1, False, "rexmit"),
        ("PartialReliableTimed", 2, False, "timed"),
        ("ReliableUnordered", 128, True, "none"),
        ("PartialReliableRexmitUnordered", 129, True, "rexmit"),
        ("PartialReliableTimedUnordered", 130, True, "timed")]:
    add(f"data channel type {kind}",
        [f"assert {P}DataChannelType.code({P}DataChannelType.{kind})"
         f" == {bstr(kind)}",
         f"assert {P}data_channel_type_wire({P}DataChannelType.{kind})"
         f" == {wire}",
         f"let params = {P}sctp_reliability_params"
         f"({P}DataChannelType.{kind})",
         f"assert params.unordered == {bbool(unordered)}",
         f"assert params.kind == {bstr(reliability)}"])

add("sctp stream queue and ack",
    [f"let stream = {P}sctp_stream_open(0,"
     f" {P}relay_media_channel_type(), 0)",
     "assert stream.unordered",
     "assert stream.reliability_kind == \"rexmit\"",
     f"let queued = {P}sctp_stream_queue(stream.clone(), 100)",
     "assert queued.buffered_amount == 100",
     "assert queued.next_stream_seq == 0",
     f"let acked = {P}sctp_stream_acked(queued, 40)",
     "assert acked.buffered_amount == 60",
     f"let ordered = {P}sctp_stream_open(1,"
     f" {P}DataChannelType.ReliableOrdered, 0)",
     f"let ordered = {P}sctp_stream_queue(ordered, 10)",
     "assert ordered.next_stream_seq == 1"])

add("sctp fragmentation and reassembly",
    [f"let fragments = {P}sctp_fragment_message([1, 2, 3, 4, 5], 2)",
     "assert fragments.len() == 3",
     "assert fragments[0].beginning && !fragments[0].ending",
     "assert fragments[2].ending && !fragments[2].beginning",
     f"let state = {P}sctp_reassembly_new(65536)",
     f"let step = {P}sctp_reassembly_accept(state, fragments[0].clone())",
     "assert step.1.is_none()",
     f"let step = {P}sctp_reassembly_accept(step.0, fragments[1].clone())",
     f"let step = {P}sctp_reassembly_accept(step.0, fragments[2].clone())",
     "assert step.1 == Option.Some([1, 2, 3, 4, 5])",
     f"let empty = {P}sctp_fragment_message([], 100)",
     "assert empty.len() == 1 && empty[0].payload.is_empty()",
     f"let capped = {P}sctp_reassembly_new(3)",
     f"let over = {P}sctp_reassembly_accept(capped, fragments[0].clone())",
     f"let over = {P}sctp_reassembly_accept(over.0, fragments[1].clone())",
     "assert over.1.is_none() && over.0.buffer.is_empty()"])

add("oracle sctp config",
    [f"let config = {P}oracle_sctp_config()",
     "assert config.port == 5000",
     "assert config.max_message_size == 65536",
     "assert config.mtu == 1191",
     "assert config.receive_window == 1048576"])

# --- Transport seam and native decisions ---
for name, value in [
        ("RELAY_SCTP_PORT", 5000),
        ("RELAY_MEDIA_STREAM_ID", 0),
        ("RELAY_MEDIA_MAX_RETRANSMITS", 0),
        ("RELAY_EVENT_CAP", 256), ("RELAY_SEND_CAP", 256),
        ("RELAY_DATAGRAM_BUF", 8192),
        ("RELAY_SCTP_MAX_MESSAGE", 65536),
        ("RELAY_CONNECT_TIMEOUT_MS", 12000),
        ("RELAY_STUN_HOLD_MS", 100),
        ("RELAY_DISCONNECT_TIMEOUT_MS", 2000),
        ("WEB_CLIENT_RELAY_PORT", 3480),
        ("WEB_CLIENT_PORT_GRACE_MS", 1500),
        ("WEB_CLIENT_PORT_GRACE_CUTOFF_MS", 8000)]:
    add(f"transport constant {name}",
        [f"assert {P}{name} == {value}"])
add("transport label and channel type",
    [f"assert {P}RELAY_DATA_CHANNEL_LABEL == \"pre-negotiated\"",
     f"assert {P}DataChannelType.code({P}relay_media_channel_type())"
     " == \"PartialReliableRexmitUnordered\""])

for expr, code, message in [
        (f"{P}RelayDisconnectReason.Closed", "Closed",
         "channel closed"),
        (f"{P}RelayDisconnectReason.ReadError(\"boom\")",
         "ReadError", "read error: boom"),
        (f"{P}RelayDisconnectReason.Unknown", "Unknown",
         "unknown")]:
    add(f"disconnect reason {code}",
        [f"assert {P}RelayDisconnectReason.code({expr})"
         f" == {bstr(code)}",
         f"assert {P}RelayDisconnectReason.message({expr})"
         f" == {bstr(message)}"])

for expr, code, message in [
        (f"{P}RelayTransportErrorKind.ReconnectUnsupported"
         "(\"1.2.3.4:3480\")", "ReconnectUnsupported",
         "relay transport does not support reconnecting to"
         " 1.2.3.4:3480"),
        (f"{P}RelayTransportErrorKind.TapRuntimeUnavailable"
         "(\"1.2.3.4:3480\")", "TapRuntimeUnavailable",
         "tapped transport was built without a runtime and"
         " cannot rewrap 1.2.3.4:3480"),
        (f"{P}RelayTransportErrorKind.Closed", "Closed",
         "relay media channel closed"),
        (f"{P}RelayTransportErrorKind.Adapter(\"x\")", "Adapter",
         "x")]:
    add(f"transport error kind {code}",
        [f"assert {P}RelayTransportErrorKind.code({expr})"
         f" == {bstr(code)}",
         f"assert {P}RelayTransportErrorKind.message({expr})"
         f" == {bstr(message)}"])

for kind in ["Connected", "PacketReceived", "InboundDropped",
             "Disconnected"]:
    add(f"transport event {kind}",
        [f"assert {P}RelayTransportEventKind.code"
         f"({P}RelayTransportEventKind.{kind}) == {bstr(kind)}"])

add("stack error mapping",
    [f"let peer = {P}StackError.PeerClosed(\"alert\")",
     f"assert {P}StackError.message(peer.clone())"
     " == \"relay closed the media channel: alert\"",
     f"assert {P}RelayDisconnectReason.code"
     f"({P}stack_error_disconnect_reason(peer)) == \"Closed\"",
     f"let failed = {P}StackError.Failed(\"boom\")",
     f"assert {P}RelayDisconnectReason.message"
     f"({P}stack_error_disconnect_reason(failed))"
     " == \"read error: boom\""])

for kind, detail, message in [
        ("DtlsConnect", "x", "dtls connect: x"),
        ("DtlsProvider", "x", "dtls crypto provider: x"),
        ("DtlsCertificate", "x", "dtls self-signed cert: x"),
        ("DtlsConfig", "x", "dtls config: x"),
        ("BindUdp", "x", "bind udp: x"),
        ("ConnectUdp", "x", "connect udp to relay: x"),
        ("LocalAddress", "x", "local udp addr: x"),
        ("Dialer", "x", "datagram dialer: x"),
        ("Handshake", "x", "x"),
        ("DriverStopped", "",
         "relay media driver stopped before the channel opened")]:
    add(f"native relay error {kind}",
        [f"let error = {P}native_relay_error"
         f"({P}NativeRelayErrorKind.{kind}, {bstr(detail)})",
         f"assert {P}NativeRelayErrorKind.code(error.kind)"
         f" == {bstr(kind)}",
         f"assert {P}native_relay_error_message(error)"
         f" == {bstr(message)}"])

add("native relay error candidate timeout all-failed",
    [f"let candidate = {P}NativeRelayError {{",
     f"    kind: {P}NativeRelayErrorKind.Candidate,",
     "    detail: \"boom\", addr: \"1.2.3.4:3478\", tried: \"\",",
     "}",
     f"assert {P}native_relay_error_message(candidate)"
     " == \"1.2.3.4:3478: boom\"",
     f"let timeout = {P}NativeRelayError {{",
     f"    kind: {P}NativeRelayErrorKind.Timeout, detail: \"\",",
     "    addr: \"\", tried: \"1.2.3.4:3478, 1.2.3.4:3480\",",
     "}",
     f"assert {P}native_relay_error_message(timeout) ==",
     "    \"relay connect timed out after 12s (DTLS/SCTP"
     " didn't complete); tried 1.2.3.4:3478, 1.2.3.4:3480\"",
     f"let all_failed = {P}NativeRelayError {{",
     f"    kind: {P}NativeRelayErrorKind.AllCandidatesFailed,",
     "    detail: \"boom\", addr: \"\", tried: \"1.2.3.4:3480\",",
     "}",
     f"assert {P}native_relay_error_message(all_failed)"
     " == \"relay connect: boom; tried 1.2.3.4:3480\""])

add("dialer failure detail chain",
    [f"assert {P}dialer_failure_detail([\"a\", \"a\", \"b\", \"b\","
     " \"c\"]) == \"a: b: c\"",
     f"assert {P}dialer_failure_detail([]) == \"\"",
     f"assert {P}dialer_failure_detail([\"only\"]) == \"only\""])

add("dial candidates",
    [f"let candidates = {P}dial_candidates(\"198.51.100.9\", 3478)",
     "assert candidates.len() == 2",
     "assert candidates[0].1 == 3478",
     "assert candidates[1].1 == 3480",
     f"assert {P}dial_candidates(\"198.51.100.9\", 3480).len() == 1"])

for choice, reason in [
        ("OnlyCandidate", "the only port dialled"),
        ("WebClientFirst", "the web-client port answered first"),
        ("BothAnsweredPreferredWebClient",
         "both ports answered; preferred the web-client port"),
        ("AdvertisedFailed", "the advertised port failed"),
        ("WebClientFailed",
         "the web-client port failed; kept the advertised port"),
        ("GraceExpired",
         "the web-client port did not answer within the grace;"
         " kept the advertised port"),
        ("CutoffReached",
         "the web-client port had not answered by the grace"
         " cutoff; kept the advertised port")]:
    add(f"port choice {choice}",
        [f"assert {P}PortChoice.code({P}PortChoice.{choice})"
         f" == {bstr(choice)}",
         f"assert {P}PortChoice.reason({P}PortChoice.{choice})"
         f" == {bstr(reason)}"])

add("relay connected message",
    [f"assert {P}relay_connected_message(\"1.2.3.4:3480\","
     f" \"1.2.3.4:3478\", {P}PortChoice.WebClientFirst) ==",
     "    \"voip: relay media connected on 1.2.3.4:3480"
     " (advertised 1.2.3.4:3478): the web-client port"
     " answered first\""])

dial_scenarios = [
    (3480, (100, True), (None, False)),
    (3480, (100, False), (None, False)),
    (3480, (None, False), (None, False)),
    (3478, (500, True), (100, True)),
    (3478, (500, True), (100, False)),
    (3478, (500, False), (100, False)),
    (3478, (None, False), (100, False)),
    (3478, (100, False), (500, True)),
    (3478, (100, False), (500, False)),
    (3478, (100, False), (None, False)),
    (3478, (100, True), (900, True)),
    (3478, (100, True), (900, False)),
    (3478, (100, True), (2000, True)),
    (3478, (100, True), (None, False)),
    (3478, (7000, True), (7600, True)),
    (3478, (7000, True), (8100, True)),
    (3478, (7000, True), (None, False)),
    (3478, (8000, True), (8100, True)),
    (3478, (9000, True), (9500, True)),
    (3478, (None, False), (None, False)),
    (3478, (13000, True), (None, False)),
]
for index, (port, adv, web) in enumerate(dial_scenarios):
    kept, choice, error = dial_decide(port, adv, web)

    def result_expr(result):
        at, ok = result
        at_expr = "Option.None" if at is None else \
            f"Option.Some({at})"
        return (f"{P}DialResult {{ done_ms: {at_expr},"
                f" ok: {bbool(ok)} }}")

    add(f"dial decide scenario {index}",
        [f"let decision = {P}relay_dial_decide({port},"
         f" {result_expr(adv)}, {result_expr(web)})",
         f"assert decision.kept_port == {kept}",
         f"assert decision.choice == {bstr(choice)}",
         f"assert decision.error == {bstr(error)}"])

add("relay stack dtls events",
    [f"let stack = {P}relay_stack_new(true)",
     f"let outcome = {P}relay_stack_on_dtls_event"
     "(stack, \"HandshakeComplete\")",
     "assert outcome.action == \"StartAssociation\"",
     "assert outcome.stack.association_started",
     f"let accepting = {P}relay_stack_new(false)",
     f"let outcome = {P}relay_stack_on_dtls_event"
     "(accepting, \"HandshakeComplete\")",
     "assert outcome.action == \"None\"",
     f"let outcome = {P}relay_stack_on_dtls_event"
     "(outcome.stack, \"ApplicationData\")",
     "assert outcome.action == \"FeedAssociation\"",
     f"let outcome = {P}relay_stack_on_dtls_event"
     "(outcome.stack, \"PeerClosed\")",
     "assert outcome.stack.stopped",
     "match outcome.error {",
     "    Option.Some(error) => {",
     f"        assert {P}StackError.code(error.clone())"
     " == \"PeerClosed\"",
     f"        assert {P}StackError.message(error)"
     " == \"relay closed the media channel: close_notify\"",
     "    },",
     "    Option.None => assert false,",
     "}"])

add("relay stack datagram errors",
    [f"let stack = {P}relay_stack_new(true)",
     f"let outcome = {P}relay_stack_on_datagram_error"
     "(stack.clone(), true, \"x\")",
     "assert outcome.stack.stopped",
     f"let outcome = {P}relay_stack_on_datagram_error"
     "(stack.clone(), false, \"bad record\")",
     "assert outcome.stack.stopped",
     "match outcome.error {",
     "    Option.Some(error) => {",
     f"        assert {P}StackError.message(error)"
     " == \"dtls handshake: bad record\"",
     "    },",
     "    Option.None => assert false,",
     "}",
     f"let started = {P}relay_stack_on_dtls_event"
     "(stack, \"HandshakeComplete\")",
     f"let outcome = {P}relay_stack_on_datagram_error"
     "(started.stack, false, \"corrupt\")",
     "assert outcome.action == \"DropDatagram\"",
     "assert outcome.error.is_none()"])

add("relay stack sctp events and write",
    [f"let stack = {P}relay_stack_new(true)",
     f"let outcome = {P}relay_stack_on_dtls_event"
     "(stack, \"HandshakeComplete\")",
     f"let ppi = {P}relay_stack_write_media_ppi(outcome.stack.clone(), 10)",
     "assert ppi.0.is_none()",
     f"let outcome = {P}relay_stack_on_sctp_event"
     "(outcome.stack, \"Connected\", \"\")",
     "assert outcome.action == \"OpenMediaStream\"",
     "assert outcome.stack.open",
     f"let ppi = {P}relay_stack_write_media_ppi(outcome.stack.clone(), 0)",
     "assert ppi.0 == Option.Some(57)",
     f"let ppi = {P}relay_stack_write_media_ppi(outcome.stack.clone(), 10)",
     "assert ppi.0 == Option.Some(53)",
     f"assert {P}relay_stack_has_unacked_media(outcome.stack.clone(), 5)",
     f"assert !{P}relay_stack_has_unacked_media(outcome.stack.clone(), 0)",
     f"let lost = {P}relay_stack_on_sctp_event"
     "(outcome.stack.clone(), \"AssociationLost\", \"gone\")",
     "assert lost.stack.stopped && !lost.stack.open",
     f"let failed = {P}relay_stack_on_sctp_event"
     "(outcome.stack, \"HandshakeFailed\", \"no cookie\")",
     "match failed.error {",
     "    Option.Some(error) => {",
     f"        assert {P}StackError.message(error)"
     " == \"sctp handshake: no cookie\"",
     "    },",
     "    Option.None => assert false,",
     "}"])

add("relay media ppi filter",
    [f"assert {P}relay_media_ppi_accepted(53)",
     f"assert {P}relay_media_ppi_accepted(51)",
     f"assert !{P}relay_media_ppi_accepted(50)",
     f"assert !{P}relay_media_ppi_accepted(57)"])

add("relay stack timeout and close",
    [f"let stack = {P}relay_stack_new(true)",
     f"assert {P}relay_stack_poll_timeout(stack.clone(),"
     " Option.Some(5000), Option.Some(3000))"
     " == Option.Some(3000)",
     f"assert {P}relay_stack_poll_timeout(stack.clone(),"
     " Option.None, Option.Some(3000)) == Option.Some(3000)",
     f"assert {P}relay_stack_poll_timeout(stack.clone(),"
     " Option.None, Option.None).is_none()",
     f"let outcome = {P}relay_stack_on_timeout_error(stack, \"slow\")",
     "assert outcome.stack.stopped",
     f"assert {P}relay_stack_poll_timeout(outcome.stack,"
     " Option.Some(1), Option.Some(1)).is_none()",
     f"let started = {P}relay_stack_on_dtls_event"
     f"({P}relay_stack_new(true), \"HandshakeComplete\")",
     f"let closed = {P}relay_stack_close(started.stack)",
     "assert closed.action == \"ShutdownThenCloseNotify\"",
     f"let closed = {P}relay_stack_close({P}relay_stack_new(true))",
     "assert closed.action == \"CloseNotify\"",
     f"let again = {P}relay_stack_close(closed.stack)",
     "assert again.action == \"Ignored\""])

for kind, full, closed, expected in [
        ("Stun", True, False, "WaitForSlot"),
        ("Rtp", True, False, "DropSilently"),
        ("Rtcp", True, False, "DropSilently"),
        ("Stun", False, False, "Queue"),
        ("Stun", True, True, "ClosedError")]:
    add(f"relay send decision {kind} {full} {closed}",
        [f"assert {P}relay_send_decision({P}RelayPacketKind.{kind},"
         f" {bbool(full)}, {bbool(closed)}) == {bstr(expected)}"])

for kind, full, dropped, action, after in [
        ("Rtp", False, 0, "Deliver", 0),
        ("Rtp", False, 3, "FlushDroppedThenDeliver", 0),
        ("Rtp", True, 3, "DropCounted", 4),
        ("Stun", True, 3, "HoldStun", 3),
        ("Stun", False, 0, "Deliver", 0)]:
    add(f"relay deliver decision {kind} {full} {dropped}",
        [f"let outcome = {P}relay_deliver_decision"
         f"({P}RelayPacketKind.{kind}, {bbool(full)}, {dropped})",
         f"assert outcome.action == {bstr(action)}",
         f"assert outcome.dropped_after == {after}"])

rtp_packet = bytes([0x80, 111, 0, 1, 0, 0, 0, 1,
                    0, 0, 0, 2, 1, 2, 3])
add("inbound tally counts and message",
    [f"let tally = {P}inbound_tally_new()",
     f"tally = {P}inbound_tally_count(tally, {blist(binding)})",
     f"tally = {P}inbound_tally_count(tally, {blist(rtp_packet)})",
     f"tally = {P}inbound_tally_count(tally, [255, 255])",
     "assert tally.stun == 1 && tally.rtp == 1",
     "assert tally.other == 1 && tally.rtcp == 0",
     f"assert {P}inbound_tally_message(tally.clone(),"
     " Option.Some(\"1.2.3.4:3480\")) ==",
     "    \"voip: relay channel on 1.2.3.4:3480 received 1 RTP,"
     " 0 RTCP, 1 STUN and 1 other packets before decryption\"",
     f"assert {P}inbound_tally_message(tally, Option.None) ==",
     "    \"voip: relay channel received 1 RTP, 0 RTCP, 1 STUN"
     " and 1 other packets before decryption\""])

for hung, said, unsent, unacked, expected in [
        (True, False, False, False, "SayGoodbye"),
        (True, False, True, False, "Continue"),
        (True, False, False, True, "Continue"),
        (True, True, False, False, "FinishClosed"),
        (True, True, True, False, "Continue"),
        (False, False, False, False, "Continue")]:
    add(f"driver goodbye {hung} {said} {unsent} {unacked}",
        [f"assert {P}relay_driver_goodbye_decision"
         f"({bbool(hung)}, {bbool(said)}, {bbool(unsent)},"
         f" {bbool(unacked)}) == {bstr(expected)}"])

add("datagram memory effect sealed",
    [f"let cell = {P}datagram_memory([[7, 8, 9]], Option.None, 5000)",
     "defer std.sync.Shared.release_mutex(move cell)",
     f"provide {{ {P}DatagramTransport.Memory(cell.share()) }} {{",
     f"    {P}datagram_send([1, 2, 3])?",
     f"    let received = {P}datagram_recv(8192)?",
     "    assert received == [7, 8, 9]",
     "}",
     f"assert {P}datagram_sent(cell) == [[1, 2, 3]]"])


def main() -> int:
    import hashlib as hashlib_mod

    checks_path = CONTRACT / "checks.json"
    existing = json.loads(checks_path.read_text())
    prior = existing["checks"][:1500]
    assert len(prior) == 1500, len(prior)
    assert prior[-1]["id"] == "P11-1500"
    new_cases = []
    for index, case in enumerate(CASES):
        case = dict(case)
        case["id"] = f"P11-{1501 + index:04d}"
        new_cases.append(case)
    total = 1500 + len(new_cases)
    fixture = {"contract": "parcel11", "slice": "11d",
               "oracle_commit": PIN, "blood": "0.0.22",
               "cases": new_cases}
    (CONTRACT / "fixtures" / "voip11d.json").write_text(
        json.dumps(fixture, indent=1, sort_keys=True) + "\n")
    checks = prior + [
        {"id": c["id"], "kind": c["kind"], "desc": c["desc"]}
        for c in new_cases]
    checks_doc = {"blood": "0.0.22", "checks": checks,
                  "count": total, "oracle_pin": PIN,
                  "parcel": "parcel11", "slice": "11a+11b+11c+11d",
                  "total": total}
    checks_path.write_text(
        json.dumps(checks_doc, indent=1, sort_keys=True) + "\n")
    checks_md = CONTRACT / "checks.md"
    text = checks_md.read_text()
    marker = "\n# Parcel 11 slice 11d sealed checks\n"
    if marker in text:
        text = text.split(marker)[0] + "\n"
    head_lines = text.splitlines()
    head_lines[0] = ("# Parcel 11 slices 11a+11b+11c+11d "
                     "sealed checks")
    head_lines[2] = (f"{total} checks (445 in 11a, 544 in 11b, "
                     f"511 in 11c, {len(new_cases)} in 11d).")
    text = "\n".join(head_lines) + "\n"
    lines = [text.rstrip("\n"), "",
             "# Parcel 11 slice 11d sealed checks", "",
             f"Append-only after P11-1500: {len(new_cases)} new"
             f" checks, {total} total.", ""]
    for case in new_cases:
        lines.append(
            f"- {case['id']} {case['kind']}: {case['desc']}")
    checks_md.write_text("\n".join(lines) + "\n")
    files = []
    for path in sorted(CONTRACT.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(CONTRACT).as_posix()
        if rel in ("MANIFEST.json", "MANIFEST.sha256"):
            continue
        if "__pycache__" in rel:
            continue
        raw = path.read_bytes()
        files.append({"bytes": len(raw), "path": rel,
                      "sha256": hashlib_mod.sha256(raw).hexdigest()})
    manifest = {"blood": "0.0.22",
                "checks": ["checks/run_checks.py"],
                "file_count": len(files), "files": files,
                "oracle_pin": PIN, "parcel": "parcel11",
                "slice": "11a+11b+11c+11d"}
    manifest_path = CONTRACT / "MANIFEST.json"
    manifest_path.write_text(
        json.dumps(manifest, indent=1, sort_keys=True) + "\n")
    companion = {f["path"]: f["sha256"] for f in files}
    companion["MANIFEST.json"] = hashlib_mod.sha256(
        manifest_path.read_bytes()).hexdigest()
    (CONTRACT / "MANIFEST.sha256").write_text(
        "".join(f"{digest}  {rel}\n"
                for rel, digest in sorted(companion.items())))
    print(f"sealed slice 11d: {len(new_cases)} new checks, "
          f"{total} total, {len(files)} manifest entries")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
