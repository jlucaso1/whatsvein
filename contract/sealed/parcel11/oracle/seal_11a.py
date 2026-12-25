#!/usr/bin/env python3
"""Seal parcel 11 slice 11a (VoIP pure media core).

Expected values are computed here in Python from rules transcribed
from whatsapp-rust at the oracle pin, independently of the Blood
candidate. The Rust oracle was read, not executed.

Regenerates fixtures/voip_media.json, checks.json, checks.md,
MANIFEST.json and MANIFEST.sha256.
"""
from __future__ import annotations

import hashlib
import hmac as hmac_mod
import json
from pathlib import Path
from models_11a import *  # noqa: F401,F403
from fec_models_11a import *  # noqa: F401,F403
from fec_models_11a import Parity, FecSender, InboundFec, Mixer, Framer


# --- fixture ---------------------------------------------------------
def video_packet(seq, ts, marker, payload_len, ssrc=0x2DA04DD6):
    packet = bytearray([0x90, (128 if marker else 0) | 97])
    packet += (seq & 0xFFFF).to_bytes(2, "big")
    packet += (ts & 0xFFFFFFFF).to_bytes(4, "big")
    packet += ssrc.to_bytes(4, "big")
    packet += bytes([0xDE, 0xBE, 0, 3])
    packet += bytes([0x30, 0x03, 0x51, 0x2E, 0x2A, 0x61, 0, 0x2B,
                     0x91, 0x0F, 0xF5, 0])
    packet += bytes(((i * 31 + seq) & 255) for i in range(payload_len))
    return bytes(packet)


def spec_packet(spec):
    return video_packet(spec[0], spec[1], spec[2], spec[3],
                        spec[4] if len(spec) > 4 else 0x2DA04DD6)


def silk60(length=80):
    return bytes([0x58]) + bytes(i % 251 for i in range(length))


def fixture():
    fx = {}
    fx["constants"] = {
        "pt_opus": 111, "pt_whatsapp": 120, "pt_mlow": 120,
        "pt_mlow_red": 121, "pt_mlow_separate": 122, "pt_fec": 103,
        "fec_max_group": 15, "fec_header_len": 20,
        "srtcp_tag_len": 10, "warp_tag_len": 4, "warp_tag_max": 20,
        "probe_threshold": 3, "hold_ms": 100,
        "mix_chunk": 160, "mix_prefill": 1920, "mix_capacity": 3840,
        "mix_output": 960,
    }
    classify_inputs = [
        "0001", "0003", "80c8000100000001", "8fce00020000000100000002",
        "806100010000000100000002", "80e100010000000100000002",
        "907800010000000100000002aabbccdd", "ffff", "00", "",
        "40c8000100000001", "80c7000100000001", "80df000100000001",
        "80e000010000000100000002", "09ff", "0102",
    ]
    fx["classify"] = [{"input": s, "expect": classify(bytes.fromhex(s))}
                      for s in classify_inputs]
    unwrap_inputs = [
        "0902336e0100018890e1001300120c96772e6aa9",
        "09047eb5410001000000001090e100010013fbf08f1df407",
        "0907338f2900020a00c801e000000000000090780001000331808cd481d5",
        "90e100010000000100000002", "", "09", "09ff",
        "0902000000000000", "0902000000000000100000000000000000000000",
        "090300000000000090e100010000000100000002",
    ]
    fx["unwrap"] = [{"input": s, "expect": unwrap(bytes.fromhex(s))}
                    for s in unwrap_inputs]
    header_inputs = [
        "90e100010000000100000002", "80e100010000000100000002",
        "82e100010000000100000002aabbccdd11223344",
        "90e100010000000100000002debe0003" + "00" * 12,
        "90e100010000000100000002debe0003" + "00" * 8,
        "40e100010000000100000002", "90e10001", "",
        "8fe100010000000100000002" + "00" * 60,
    ]
    fx["rtp_header_len"] = [
        {"input": s, "expect": rtp_header_len(bytes.fromhex(s))}
        for s in header_inputs]
    fx["formats"] = [{"name": name, "expect": fmt_tuple(name)}
                     for name in FORMATS]
    sibling_cases = []
    for name in FORMATS:
        for codec in ("Mlow", "Opus"):
            sibling_cases.append({
                "format": name, "codec": codec, "signaling": None,
                "expect": sibling(FORMATS[name], codec)})
    resignalled = list(FORMATS["mlow"])
    resignalled[2] = 8000
    sibling_cases.append({"format": "mlow", "codec": "Opus",
                          "signaling": 8000,
                          "expect": sibling(tuple(resignalled), "Opus")})
    fx["sibling"] = sibling_cases
    fx["accepts_pt"] = [
        {"format": name, "pt": pt,
         "expect": pt == FORMATS[name][8] or (
             FORMATS[name][1] == "Mlow" and pt in (121, 122))}
        for name in FORMATS for pt in (111, 120, 121, 122, 97)]
    valid_cases = []
    for name in FORMATS:
        valid_cases.append({"format": name, "mutate": None, "expect": True})
    for field in range(2, 9):
        mutated = list(FORMATS["mlow"])
        mutated[field] = 128 if field == 8 else 0
        valid_cases.append({
            "format": "mlow", "mutate": [field, mutated[field]],
            "expect": all(mutated[i] != 0 for i in range(2, 8))
            and mutated[8] <= 127})
    fx["valid"] = valid_cases
    audio_payloads = ["", "90", "c0010203", "58010203", "10010203",
                      "c3" + "01" * 30, "ff" * 10]
    fx["inbound"] = [
        {"format": name, "pt": pt, "input": p,
         "expect": inbound_codec(FORMATS[name], pt, bytes.fromhex(p))}
        for name in ("mlow", "opus", "opus_mlow")
        for pt in (120, 121, 122) for p in audio_payloads]
    fx["escape"] = [
        {"format": name, "input": p,
         "expect": is_escape(FORMATS[name], bytes.fromhex(p))}
        for name in ("mlow", "opus") for p in audio_payloads]
    fx["accepts_encoded"] = [
        {"format": name, "input": p,
         "expect": accepts_encoded(FORMATS[name], bytes.fromhex(p))}
        for name in FORMATS for p in audio_payloads]
    packetize_inputs = [
        "", "90", "9001", "58010203", "c0010203", "c101020304",
        "c1010203", "c205010203040506", "c200010203", "c30201020304",
        "c300010203", "c3" + "01" * 40, "cb0102030405",
        "c3fffe", "c1fffefeff", "c302fffefeff", "c38202fffefeff",
        "c34201fffe0000", "c3c20202010203", "87" + "01" * 10,
    ]
    fx["packetize"] = [{"input": s,
                        "expect": packetize(bytes.fromhex(s))}
                       for s in packetize_inputs]
    depacketize_inputs = [
        "", "90", "58010203", "c0010203", "c1010203", "c30201020304",
        "c300010203", "c331010203", "ff01020304",
    ]
    fx["depacketize"] = [{"input": s,
                          "expect": depacketize(bytes.fromhex(s))}
                         for s in depacketize_inputs]
    shape_inputs = [
        "", "58" + bytes(i % 251 for i in range(80)).hex(),
        "00" + "01" * 20, "01" + "01" * 20, "01" + "01" * 21,
        "02" + "05" + "01" * 20, "02" + "fc02" + "01" * 30,
        "03" + "03" + "01" * 30, "03" + "03" + "01" * 31,
        "03" + "83" + "05" + "06" + "01" * 30,
        "03" + "43" + "04" + "01" * 30 + "00" * 4,
        "03" + "00" + "01" * 10, "03" + "31" + "01" * 100,
        "f8" + "01" * 10, "fc" + "01" * 10, "e0" + "01" * 10,
        "58" + "01" * 1300, "03" + "c3" + "01" * 40,
        "0c" + "01" * 20, "10" + "01" * 20,
    ]
    # every TOC config, code 0, fixed body
    shape_inputs += [bytes([config << 3]).hex() + "01" * 24
                     for config in range(32)]
    fx["opus_shape"] = [{"input": s,
                         "expect": opus_shape(bytes.fromhex(s))}
                        for s in shape_inputs]
    good = silk60()
    bad = bytes([0x10]) + bytes(40)
    probe_defs = [
        [(good, "Mlow", 960, 16000, 960)] * 4,
        [(good, "Mlow", 960, 16000, 960),
         (good, "Mlow", None, 16000, 960),
         (good, "Mlow", None, 16000, 960),
         (good, "Mlow", 960, 16000, 960),
         (good, "Mlow", 960, 16000, 960)],
        [(good, "Mlow", 1920, 16000, 960)] * 4,
        [(good, "Mlow", 960, 16000, 960)] * 2
        + [(bad, "Mlow", 960, 16000, 960)]
        + [(good, "Mlow", 960, 16000, 960)] * 3,
        [(good, "Opus", 960, 16000, 960)] * 3,
        [(good, "Mlow", None, 16000, 960)] * 3,
        [(good, "Mlow", 960, 48000, 960)] * 3,
        [(good, "Mlow", 2880, 48000, 2880)] * 3,
    ]
    fx["probe"] = []
    for steps in probe_defs:
        result = probe_scenario(steps)
        fx["probe"].append({
            "steps": [{"input": hx(p), "active": a, "span": s,
                       "clock": c, "step": st}
                      for p, a, s, c, st in steps],
            "expect": result})
    # restart scenario handled by runner kind probe_restart
    fx["probe_restart"] = {"input": hx(good), "expect": {
        "before_restart_agreeing": 2, "after_one_agreeing": 1,
        "promotes_after": 3}}
    return fx


def fixture_crypto(fx):
    fx["sha1"] = [{"input": s,
                   "expect": hashlib.sha1(bytes.fromhex(s)).hexdigest()}
                  for s in ("", "616263", "00" * 55, "00" * 56,
                            "00" * 64, "ff" * 200)]
    fx["hmac_sha1"] = []
    for key, data in [("0b" * 20, "4869205468657265"),
                      ("4a656665", "7768617420646f2079612077616e7420666f72206e6f7468696e673f"),
                      ("aa" * 80, "dd" * 50), ("", ""), ("01", "02" * 100)]:
        fx["hmac_sha1"].append({
            "key": key, "input": data,
            "expect": hmac_mod.new(bytes.fromhex(key),
                                   bytes.fromhex(data),
                                   hashlib.sha1).hexdigest()})
    call_key = bytes(range(32))
    derive_cases = []
    for kind, labels in (("e2e", (0, 1, 2)), ("srtcp", (3, 4, 5))):
        for key, lid in [(call_key, "123:0@lid"),
                         (call_key + b"\x99\x88", "999:2@lid"),
                         (bytes(32), "0:0@lid"),
                         (call_key[:31], "123:0@lid"),
                         (b"", "123:0@lid"),
                         (call_key, "")]:
            derive_cases.append({
                "kind": kind, "key": hx(key), "lid": lid,
                "expect": derive_keys(key, lid, labels)})
    fx["derive"] = derive_cases
    keys = derive_keys(call_key, "123:0@lid", (0, 1, 2))
    srtcp_keys = derive_keys(call_key, "123:0@lid", (3, 4, 5))
    fx["keys"] = keys
    fx["srtcp_keys"] = srtcp_keys
    fx["iv"] = []
    for salt, ssrc, roc, seq in [
            (keys["salt"], 0x12345678, 0, 7),
            (keys["salt"], 0xDEADBEEF, 3, 65535),
            ("0102", 1, 0x10000, 2),
            ("", 0, 0, 0),
            ("ff" * 20, 0xFFFFFFFF, 0xFFFFFFFF, 0xFFFF)]:
        fx["iv"].append({
            "salt": salt, "ssrc": ssrc, "roc": roc, "seq": seq,
            "expect": hx(build_iv(bytes.fromhex(salt), ssrc, roc, seq))})
    fx["crypt"] = []
    for ssrc, seq, roc, payload in [
            (0x12345678, 7, 0, "0102030405"),
            (0x12345678, 8, 0, "00" * 16),
            (0xDEADBEEF, 65535, 2, "ff" * 40),
            (1, 0, 0, ""), (1, 1, 0, "ab" * 17)]:
        fx["crypt"].append({
            "ssrc": ssrc, "seq": seq, "roc": roc, "input": payload,
            "expect": hx(crypt(keys, ssrc, seq, roc,
                               bytes.fromhex(payload)))})
    fx["srtcp_protect"] = []
    for ssrc, index, rtcp in [
            (0x01020304, 3, "80c800060102030409090909"),
            (0x01020304, 0x80000003, "80c8000601020304" + "11" * 20),
            (7, 0, "80c9000100000007"),
            (7, 5, "80c9"),
            (7, 0x7FFFFFFF, "80c8000601020304" + "22" * 33)]:
        protected = protect_srtcp(srtcp_keys, ssrc, index,
                                  bytes.fromhex(rtcp))
        fx["srtcp_protect"].append({
            "ssrc": ssrc, "index": index, "input": rtcp,
            "expect": hx(protected),
            "roundtrip": unprotect_srtcp(srtcp_keys, ssrc, protected)})
    fx["srtcp_unprotect"] = []
    base = protect_srtcp(srtcp_keys, 0x01020304, 9,
                         bytes.fromhex("80c8000601020304" + "33" * 12))
    tampered = bytearray(base)
    tampered[10] ^= 1
    unencrypted_word = bytearray(base)
    # rebuild an E-flag-clear packet with a valid tag
    plain = bytes.fromhex("80c8000601020304" + "44" * 8)
    word = (9).to_bytes(4, "big")
    tag = hmac_mod.new(bytes.fromhex(srtcp_keys["auth_key"]),
                       plain + word, hashlib.sha1).digest()
    clear_packet = plain + word + tag[:10]
    for ssrc, packet in [(0x01020304, base), (0x01020304, bytes(tampered)),
                         (0x01020305, base), (0x01020304, base[:21]),
                         (0x01020304, clear_packet), (0, b"")]:
        fx["srtcp_unprotect"].append({
            "ssrc": ssrc, "input": hx(packet),
            "expect": unprotect_srtcp(srtcp_keys, ssrc, packet)})
    fx["warp"] = []
    auth = bytes.fromhex(keys["auth_key"])
    for packet, roc, tag_len in [
            ("807800010000000100000002aabb", 0, 4),
            ("807800010000000100000002aabb", 2, 4),
            ("00", 0, 20), ("ff" * 30, 0xFFFFFFFF, 1),
            ("8078", 0, 0), ("8078", 0, 21)]:
        tag = warp_tag(auth, bytes.fromhex(packet), roc)
        clamped = max(1, min(20, tag_len))
        fx["warp"].append({
            "input": packet, "roc": roc, "tag_len": tag_len,
            "tag": hx(tag), "appended": packet + hx(tag[:clamped]),
            "verify_ok": 1 <= tag_len <= 20})
    fx["roc_send"] = [{"seqs": seqs, "expect": roc_send(seqs)}
                      for seqs in ([], [10], [65535, 0, 1],
                                   [100, 200, 50, 65500, 10],
                                   [0, 32768, 0, 32769, 1],
                                   [65530, 65535, 3, 65535])]
    fx["roc_recv"] = []
    for events in [[(65530, True), (2, False), (65535, False), (2, True),
                    (5, False), (65535, False)],
                   [(100, True), (90, True), (110, True), (95, False)],
                   [(0, False), (0, True), (40000, False)],
                   [(32760, True), (32770, True), (10, False),
                    (65530, False)]]:
        fx["roc_recv"].append({
            "events": [[s, c] for s, c in events],
            "expect": roc_recv(events)})
    return fx


def fixture_fec(fx):
    header_cases = []
    for mask in [1, 0x7F, (1 << 15) - 1, 1 << 15, (1 << 46) - 1,
                 1 << 46, (1 << 109) - 1, 0b10100110 | (1 << 40)
                 | (1 << 100), 0, 1 << 109, 0b101]:
        header = {"padding": True, "extension": False, "csrc_count": 3,
                  "marker": True, "payload_type": 97, "length": 0x1234,
                  "timestamp": 0xDEADBEEF, "protected_ssrc": 0x01020304,
                  "sequence_base": 65530, "mask": mask}
        encoded = fec_header_encode(header)
        header_cases.append({
            "header": {**header, "mask_lo": mask & ((1 << 64) - 1),
                       "mask_hi": mask >> 64},
            "expect": None if encoded is None else {
                "encoded": hx(encoded), "byte_len": len(encoded),
                "protected": fec_protected(header)}})
    fx["fec_header"] = header_cases
    parse_inputs = []
    iphone = (bytes.fromhex("00e100000007fc56") + bytes([1, 0, 0, 0])
              + (0x01020304).to_bytes(4, "big")
              + (9).to_bytes(2, "big") + bytes([0xFF, 0x00]))
    parse_inputs.append(iphone)
    for mask in [1, (1 << 15) - 1, 1 << 15, (1 << 109) - 1]:
        parse_inputs.append(fec_header_encode({
            "padding": False, "extension": True, "csrc_count": 0,
            "marker": False, "payload_type": 97, "length": 7,
            "timestamp": 9000, "protected_ssrc": 0x12345678,
            "sequence_base": 100, "mask": mask}))
    base = bytearray(18)
    base[8] = 1
    base[12:16] = (0x01020304).to_bytes(4, "big")
    base[16:18] = (100).to_bytes(2, "big")
    parse_inputs.append(bytes(base) + bytes([0x80, 0x00]))
    parse_inputs.append(bytes(base) + bytes([0, 0, 0x80, 0, 0, 0]))
    parse_inputs.append(bytes([0xC0]) + bytes(19))
    bad_count = bytearray(iphone)
    bad_count[8] = 2
    parse_inputs.append(bytes(bad_count))
    parse_inputs.append(iphone[:19])
    parse_inputs.append(b"")
    fx["fec_parse"] = []
    for data in parse_inputs:
        parsed = fec_header_parse(data)
        expect = None
        if parsed is not None:
            header, header_len = parsed
            expect = {**header, "mask_lo": header["mask"] & ((1 << 64) - 1),
                      "mask_hi": header["mask"] >> 64,
                      "header_len": header_len,
                      "protected": fec_protected(header)}
            del expect["mask"]
        fx["fec_parse"].append({"input": hx(data), "expect": expect})
    iphone_specs = [(1, 469350, False, 861), (2, 469350, True, 860),
                    (3, 474570, False, 543), (4, 474570, True, 543),
                    (5, 480510, True, 979), (6, 486900, False, 515),
                    (7, 486900, True, 514)]
    iphone2_specs = [(8, 493560, True, 951), (9, 499320, False, 500),
                     (10, 499320, True, 499), (11, 505530, True, 862),
                     (12, 511650, True, 958), (13, 517230, True, 939),
                     (14, 523350, False, 568), (15, 523350, True, 567)]
    encode_defs = [
        iphone_specs, iphone2_specs,
        [(700 + i, 3000 * (i // 3), i % 3 == 2, 40 + 97 * i)
         for i in range(9)],
        [(65530 + i, 9000, i == 14, 100 + i) for i in range(15)],
        [(1, 0, False, 10), (3, 0, True, 10)],
        [(1, 0, False, 10), (2, 0, True, 10, 0x11111111)],
        [],
        [(5, 0, True, 0)],
    ]
    fx["fec_encode"] = []
    for specs in encode_defs:
        packets = [spec_packet(s) for s in specs]
        payload = encode_fec(packets)
        fx["fec_encode"].append({
            "specs": [list(s) for s in specs],
            "expect": None if payload is None else hx(payload)})
    fx["fec_recover"] = []
    specs = [(700 + i, 3000 * (i // 3), i % 3 == 2, 40 + 97 * i)
             for i in range(9)]
    packets = [spec_packet(s) for s in specs]
    payload = encode_fec(packets)
    for lost in range(9):
        received = [p for i, p in enumerate(packets) if i != lost]
        fx["fec_recover"].append({
            "specs": [list(s) for s in specs], "lost": [lost],
            "duplicates": [], "expect": hx(recover(payload, received))})
    fx["fec_recover"].append({
        "specs": [list(s) for s in specs], "lost": [0, 1],
        "duplicates": [],
        "expect": None})
    fx["fec_recover"].append({
        "specs": [list(s) for s in specs], "lost": [],
        "duplicates": [], "expect": None})
    wrap_specs = [(65534 + i, 9000, i == 3, 50 + 13 * i) for i in range(4)]
    wrap_packets = [spec_packet(s) for s in wrap_specs]
    wrap_payload = encode_fec(wrap_packets)
    received = [wrap_packets[0], wrap_packets[1], wrap_packets[0],
                wrap_packets[3], wrap_packets[3]]
    fx["fec_recover"].append({
        "specs": [list(s) for s in wrap_specs], "lost": [2],
        "duplicates": [0, 3],
        "expect": hx(recover(wrap_payload, received))})
    return fx


def sender_scenario(config, frames, first=1, loss=None):
    sender = FecSender(config)
    if loss is not None:
        sender.fraction_lost = loss
    sequence = first
    groups = []
    for frame, count in enumerate(frames):
        sender.begin(count)
        for i in range(count):
            packet = video_packet(sequence, frame, i + 1 == count, 200)
            sequence = (sequence + 1) & 0xFFFF
            for payload in sender.push(packet):
                header, _ = fec_header_parse(payload)
                groups.append(fec_protected(header))
    return {"groups": groups, "depth": sender.depth(),
            "span_size": sender.span_size(),
            "group_size": sender.group_size(),
            "span_count": sender.span_count, "plan": sender.plan}


def fixture_sender_receive_group(fx):
    default = {"enabled": True, "clean_group": 8, "lossy_group": 4,
               "loss_threshold": 5, "clean_interleave": 2,
               "lossy_interleave": 3}
    consecutive = {**default, "clean_interleave": 1, "lossy_interleave": 1}
    fx["fec_sender"] = []
    for config, frames, first, loss in [
            (consecutive, [2, 3, 2, 2, 3, 3, 1], 1, None),
            (consecutive, [40], 1, None),
            (default, [16], 1, None),
            (default, [16], 1, 200),
            (default, [3, 3, 3, 3, 3, 3], 65530, None),
            ({**default, "enabled": False}, [16], 1, None),
            ({**default, "clean_group": 99, "clean_interleave": 99},
             [30], 1, None),
            ({**default, "clean_group": 0, "clean_interleave": 0},
             [10], 1, None),
            (default, [100], 1, None),
            (consecutive, [1] * 20, 1, None)]:
        fx["fec_sender"].append({
            "config": config, "frames": frames, "first": first,
            "loss": loss,
            "expect": sender_scenario(config, frames, first, loss)})
    # inbound scenarios: events are dicts the runner replays
    ssrc = 0x12345678

    def pkt(seq, body_len=20):
        return video_packet(seq, 9000, False, body_len, ssrc)

    def run_receive(events):
        state = InboundFec()
        released = []
        for event in events:
            if event["op"] == "arrive":
                out = state.arrive(event["now"], event["seq"],
                                   pkt(event["seq"], event.get("body", 20)))
            elif event["op"] == "repair":
                specs = event["specs"]
                payload = encode_fec([pkt(s, b) for s, b in specs])
                out = state.repair(event["now"], ssrc, payload)
            elif event["op"] == "poll":
                out = state.poll(event["now"])
            elif event["op"] == "reset":
                stats = state.stats
                state = InboundFec()
                state.stats = stats
                out = []
            released.append([[int.from_bytes(p[2:4], "big"), r]
                             for p, r in out])
        return {"released": released, "stats": state.stats,
                "expected": state.expected,
                "deadline": state.deadline(),
                "held": len(state.held), "pending": len(state.pending)}

    receive_defs = [
        [{"op": "arrive", "now": 0, "seq": 10},
         {"op": "arrive", "now": 10, "seq": 11},
         {"op": "arrive", "now": 20, "seq": 12}],
        [{"op": "arrive", "now": 0, "seq": 10},
         {"op": "arrive", "now": 10, "seq": 12},
         {"op": "arrive", "now": 20, "seq": 11}],
        [{"op": "arrive", "now": 0, "seq": 10},
         {"op": "arrive", "now": 10, "seq": 12},
         {"op": "poll", "now": 109},
         {"op": "poll", "now": 110},
         {"op": "arrive", "now": 120, "seq": 11}],
        [{"op": "arrive", "now": 0, "seq": 10},
         {"op": "arrive", "now": 10, "seq": 12},
         {"op": "repair", "now": 20,
          "specs": [[10, 20], [11, 30], [12, 20]]}],
        [{"op": "arrive", "now": 0, "seq": 10},
         {"op": "arrive", "now": 10, "seq": 11},
         {"op": "arrive", "now": 20, "seq": 12},
         {"op": "repair", "now": 30,
          "specs": [[10, 20], [11, 20], [12, 20]]}],
        [{"op": "arrive", "now": 0, "seq": 10},
         {"op": "repair", "now": 10,
          "specs": [[10, 20], [11, 20], [12, 20], [13, 20]]},
         {"op": "arrive", "now": 20, "seq": 12},
         {"op": "arrive", "now": 30, "seq": 13},
         {"op": "arrive", "now": 40, "seq": 11}],
        [{"op": "arrive", "now": 0, "seq": 10},
         {"op": "repair", "now": 10,
          "specs": [[10, 20], [11, 20], [12, 20]]},
         {"op": "poll", "now": 200}],
        [{"op": "arrive", "now": 0, "seq": 10},
         {"op": "arrive", "now": 10, "seq": 2000},
         {"op": "arrive", "now": 20, "seq": 2001}],
        [{"op": "arrive", "now": 0, "seq": 65534},
         {"op": "arrive", "now": 10, "seq": 0},
         {"op": "arrive", "now": 20, "seq": 65535},
         {"op": "arrive", "now": 30, "seq": 1}],
        [{"op": "arrive", "now": 0, "seq": 10},
         {"op": "arrive", "now": 10, "seq": 12},
         {"op": "arrive", "now": 20, "seq": 12},
         {"op": "reset"},
         {"op": "arrive", "now": 30, "seq": 50}],
        # parity mismatch: repair group body differs from arrived
        [{"op": "arrive", "now": 0, "seq": 10},
         {"op": "arrive", "now": 10, "seq": 11},
         {"op": "arrive", "now": 20, "seq": 12},
         {"op": "repair", "now": 30,
          "specs": [[10, 21], [11, 20], [12, 20]]}],
        # repair for an already-skipped packet is late
        [{"op": "arrive", "now": 0, "seq": 10},
         {"op": "arrive", "now": 10, "seq": 12},
         {"op": "poll", "now": 200},
         {"op": "repair", "now": 210,
          "specs": [[10, 20], [11, 20], [12, 20]]}],
        # repair with wrong ssrc is ignored entirely
        [{"op": "arrive", "now": 0, "seq": 10},
         {"op": "arrive", "now": 10, "seq": 12}],
    ]
    fx["fec_receive"] = [{"events": events,
                          "expect": run_receive(events)}
                         for events in receive_defs]
    # group mixer scenarios
    def run_mixer(events):
        mixer = Mixer()
        outcomes = []
        for event in events:
            if event["op"] == "push":
                outcomes.append(mixer.push(
                    event["who"], [event["value"]] * event["count"]))
            elif event["op"] == "mix":
                chunk = mixer.mix_chunk()
                outcomes.append(None if chunk is None else
                                [chunk[0], chunk[-1], len(chunk),
                                 sum(chunk)])
            elif event["op"] == "retain":
                mixer.retain(event["who"])
                outcomes.append(sorted(mixer.queues))
            elif event["op"] == "reset":
                mixer.reset(event["who"])
                outcomes.append(sorted(mixer.queues))
        return {"outcomes": outcomes,
                "queued": {k: len(v["samples"])
                           for k, v in mixer.queues.items()},
                "primed": {k: v["primed"]
                           for k, v in mixer.queues.items()}}

    mixer_defs = [
        [{"op": "push", "who": "alice", "value": 1234, "count": 960},
         {"op": "mix"},
         {"op": "push", "who": "alice", "value": 1234, "count": 960},
         {"op": "mix"}, {"op": "mix"}],
        [{"op": "push", "who": "alice", "value": 30000, "count": 1920},
         {"op": "push", "who": "bob", "value": 30000, "count": 1920},
         {"op": "mix"}],
        [{"op": "push", "who": "alice", "value": 5, "count": 960}]
        + [{"op": "mix"}] * 21,
        [{"op": "retain", "who": ["alice"]},
         {"op": "push", "who": "bob", "value": 1, "count": 960},
         {"op": "push", "who": "alice", "value": 1, "count": 1920},
         {"op": "retain", "who": ["bob"]},
         {"op": "push", "who": "alice", "value": 1, "count": 960}],
        [{"op": "push", "who": "alice", "value": 9, "count": 5000},
         {"op": "mix"},
         {"op": "reset", "who": "alice"},
         {"op": "mix"}],
        [{"op": "push", "who": "alice", "value": 1, "count": 0},
         {"op": "push", "who": "alice", "value": -20000, "count": 1920},
         {"op": "push", "who": "bob", "value": -20000, "count": 1920},
         {"op": "mix"}],
        [{"op": "push", "who": "alice", "value": 3, "count": 1920},
         {"op": "push", "who": "alice", "value": 3, "count": 1920},
         {"op": "push", "who": "alice", "value": 3, "count": 1920},
         {"op": "mix"}],
    ]
    fx["group_mixer"] = [{"events": events, "expect": run_mixer(events)}
                         for events in mixer_defs]

    def run_framer(counts):
        framer = Framer()
        outcomes = []
        for count in counts:
            out = framer.push([7] * count)
            outcomes.append(None if out is None else len(out))
        return {"outcomes": outcomes, "len": len(framer.samples)}

    fx["group_framer"] = [
        {"counts": counts, "expect": run_framer(counts)}
        for counts in ([160] * 6, [160] * 5, [80, 160, 160],
                       [160] * 12, [0, 161, 160])]
    return fx


def fixture_extra(fx):
    fx["audio_config"] = [
        {"kind": "mlow_pcm", "expect": [fmt_tuple("mlow"), "Pcm"]},
        {"kind": "opus_pcm", "expect": [fmt_tuple("opus"), "Pcm"]},
        {"kind": "default", "expect": [fmt_tuple("mlow"), "Pcm"]},
        {"kind": "encoded_mlow", "expect": [fmt_tuple("mlow"), "Encoded"]},
        {"kind": "encoded_opus_rfc48",
         "expect": [fmt_tuple("opus_rfc48"), "Encoded"]},
        {"kind": "neutral_valid", "expect": [fmt_tuple("opus"), "Encoded"]},
        {"kind": "neutral_invalid", "expect": None},
    ]
    fx["error_taxonomy"] = [
        {"kind": "foreign_invalid",
         "expect": "InvalidPayload|the payload is not valid for this codec"},
        {"kind": "foreign_frame",
         "expect": "BadFrameSize|the frame size is not one this codec accepts"},
        {"kind": "group_forwarding",
         "expect": "MalformedEnvelope|malformed group relay forwarding envelope"},
    ]
    call_key = bytes(range(32))
    fx["derive_raw"] = []
    for kind, labels in (("e2e", (0, 1, 2)), ("srtcp", (3, 4, 5))):
        for key, lid in [(call_key, "123:0@lid"), (call_key[:10], "1:0@lid")]:
            fx["derive_raw"].append({
                "kind": kind, "key": hx(key), "lid": lid,
                "expect": derive_keys(key, lid, labels)})
    return fx


def build_fixture():
    fx = fixture()
    fx = fixture_crypto(fx)
    fx = fixture_fec(fx)
    fx = fixture_sender_receive_group(fx)
    fx = fixture_extra(fx)
    return fx


def build_checks(fx):
    checks = []

    def add(kind, case, desc):
        checks.append({"kind": kind, "case": case, "desc": desc})

    add("constants", None, "voip media constants")
    for kind, desc in [
            ("classify", "relay packet classification"),
            ("unwrap", "group forwarding unwrap"),
            ("rtp_header_len", "rtp header byte length"),
            ("formats", "audio format table"),
            ("sibling", "audio format sibling"),
            ("accepts_pt", "audio format payload type acceptance"),
            ("valid", "audio format validity"),
            ("inbound", "inbound codec decision"),
            ("escape", "mlow escape decision"),
            ("accepts_encoded", "encoded payload acceptance"),
            ("packetize", "opus to mlow packetize"),
            ("depacketize", "mlow escape depacketize"),
            ("opus_shape", "opus packet shape"),
            ("probe", "codec probe scenario"),
            ("sha1", "sha1 digest"),
            ("hmac_sha1", "hmac sha1"),
            ("derive", "srtp key derivation"),
            ("iv", "e2e rtp iv"),
            ("crypt", "srtp payload crypt"),
            ("srtcp_protect", "srtcp protect"),
            ("srtcp_unprotect", "srtcp unprotect"),
            ("warp", "warp mi tag"),
            ("roc_send", "send roc tracker"),
            ("roc_recv", "recv roc tracker"),
            ("fec_header", "fec header encode"),
            ("fec_parse", "fec header parse"),
            ("fec_encode", "fec parity encode"),
            ("fec_recover", "fec one packet recovery"),
            ("fec_sender", "fec sender grouping"),
            ("fec_receive", "inbound fec hold and repair"),
            ("group_mixer", "group audio mixer"),
            ("group_framer", "group audio framer"),
            ("audio_config", "audio config model"),
            ("error_taxonomy", "error taxonomy"),
            ("derive_raw", "raw epoch key derivation")]:
        for i in range(len(fx[kind])):
            add(kind, i, desc)
    add("probe_restart", None, "codec probe stream restart")
    add("invariant.srtp_roundtrip", None, "srtp crypt roundtrip invariant")
    add("invariant.fec_roundtrip", None, "fec recover invariant")
    add("invariant.probe_once", None, "codec probe promote once invariant")
    for i, check in enumerate(checks):
        check["id"] = f"P11-{i + 1:03d}"
    return checks


def main() -> int:
    fx = build_fixture()
    write_json(CONTRACT / "fixtures" / "voip_media.json", fx)
    checks = build_checks(fx)
    write_json(CONTRACT / "checks.json", {
        "parcel": "parcel11", "slice": "11a", "oracle_pin": ORACLE_PIN,
        "blood": "0.0.22", "count": len(checks), "checks": checks})
    lines = ["# Parcel 11 slice 11a sealed checks", "",
             f"{len(checks)} checks. Oracle pin `{ORACLE_PIN}`.", ""]
    lines += [f"- {c['id']} {c['kind']} {c['case']}: {c['desc']}"
              for c in checks]
    (CONTRACT / "checks.md").write_text("\n".join(lines) + "\n",
                                        encoding="utf-8")
    entries = []
    for path in sorted(CONTRACT.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(CONTRACT)
        if any(part in SKIP_DIRS for part in rel.parts):
            continue
        if rel.as_posix() in ("MANIFEST.json", "MANIFEST.sha256"):
            continue
        entries.append({"path": rel.as_posix(),
                        "bytes": path.stat().st_size,
                        "sha256": hashlib.sha256(
                            path.read_bytes()).hexdigest()})
    manifest = {"parcel": "parcel11", "slice": "11a", "blood": "0.0.22",
                "oracle_pin": ORACLE_PIN,
                "checks": ["checks/run_checks.py"],
                "file_count": len(entries), "files": entries}
    write_json(CONTRACT / "MANIFEST.json", manifest)
    sha_lines = [f"{e['sha256']}  {e['path']}" for e in entries]
    sha_lines.append(
        f"{hashlib.sha256((CONTRACT / 'MANIFEST.json').read_bytes()).hexdigest()}"
        "  MANIFEST.json")
    (CONTRACT / "MANIFEST.sha256").write_text(
        "\n".join(sorted(sha_lines,
                         key=lambda line: line.split("  ", 1)[1])) + "\n",
        encoding="utf-8")
    print(f"sealed parcel11 slice 11a: {len(checks)} checks, "
          f"{len(entries)} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
