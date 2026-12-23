//! Frame encode/decode traces and edge routing.
use crate::*;
use bytes::Bytes;
use serde_json::{json, Value};
use wacore_binary::consts::WA_CONN_HEADER;
use wacore_noise::framing::{
    append_frame_header_into, append_frame_into, encode_frame, encode_frame_into, FrameDecoder,
    FRAME_LENGTH_SIZE, FRAME_MAX_SIZE,
};
use wacore_noise::{build_edge_routing_preintro, build_handshake_header, handshake_header, MAX_EDGE_ROUTING_LEN};

pub fn framing(checks: &mut Checks) -> Value {
    let mut cases: Vec<Value> = Vec::new();
    let mut add = |checks: &mut Checks, v: Value, kind: &str, assert: &str| {
        let id = v["id"].as_str().unwrap().to_string();
        checks.reg(kind, "framing.json", Some(&id), assert);
        cases.push(v);
    };

    // Encode: sizes and headers.
    for (id, payload, header) in [
        ("frame.encode_empty", vec![], None),
        ("frame.encode_1", vec![0xAB], None),
        ("frame.encode_5", vec![1, 2, 3, 4, 5], None),
        ("frame.encode_255", pattern_bytes(255), None),
        ("frame.encode_256", pattern_bytes(256), None),
        ("frame.encode_65535", pattern_bytes(65535), None),
        ("frame.encode_65536", pattern_bytes(65536), None),
        ("frame.encode_1mib", pattern_bytes(1 << 20), None),
        ("frame.encode_with_wa_header", vec![1, 2, 3], Some(WA_CONN_HEADER.to_vec())),
        ("frame.encode_with_empty_header", vec![1, 2, 3], Some(vec![])),
        ("frame.encode_with_long_header", vec![9], Some(pattern_bytes(100))),
        ("frame.encode_max_minus_1", vec![0x5Au8; FRAME_MAX_SIZE - 1], None),
    ] {
        let encoded = encode_frame(&payload, header.as_deref()).unwrap();
        add(
            checks,
            json!({"id": id, "payload": input_desc(&payload),
                   "header": header.as_ref().map(|h| input_hex(h)),
                   "encoded": bytes_json(&encoded)}),
            "framing.encode",
            "encode_frame(payload, header) == [header]||u24BE(len)||payload byte-a-byte (len+sha256 when large)",
        );
    }
    // Oversize: error fields, and header-only form writes nothing.
    {
        let payload = vec![0u8; FRAME_MAX_SIZE];
        let err = encode_frame(&payload, None).err().unwrap();
        add(
            checks,
            json!({"id": "frame.encode_max_too_large", "payload_len": FRAME_MAX_SIZE,
                   "error": noise_err_json(&err)}),
            "framing.encode_error",
            "payload >= 2^24 is FrameTooLarge{max: 2^24, got: len} (WA Web rejects t >= 1<<24)",
        );
        let mut out = vec![0xEEu8; 7];
        let err = append_frame_header_into(FRAME_MAX_SIZE, None, &mut out).err().unwrap();
        add(
            checks,
            json!({"id": "frame.append_header_oversize_no_write",
                   "initial_out": input_hex(&[0xEEu8; 7]),
                   "error": noise_err_json(&err), "out_after": bytes_json(&out)}),
            "framing.encode_error",
            "append_frame_header_into oversize errors before writing: out is byte-identical afterwards",
        );
    }
    // into clears, append preserves, header-only + manual payload.
    {
        let mut out = vec![0xEEu8; 10];
        encode_frame_into(&[1, 2, 3], None, &mut out).unwrap();
        add(
            checks,
            json!({"id": "frame.encode_into_clears", "initial_out": input_hex(&[0xEEu8; 10]),
                   "payload": input_hex(&[1, 2, 3]), "out_after": bytes_json(&out)}),
            "framing.encode_into",
            "encode_frame_into clears out before writing the frame",
        );
        let mut out = vec![0xEEu8; 4];
        append_frame_into(&[1, 2, 3], Some(&WA_CONN_HEADER), &mut out).unwrap();
        append_frame_into(&[4, 5], None, &mut out).unwrap();
        add(
            checks,
            json!({"id": "frame.append_into_preserves_and_stacks",
                   "initial_out": input_hex(&[0xEEu8; 4]),
                   "out_after": bytes_json(&out)}),
            "framing.encode_into",
            "append_frame_into appends after existing bytes; stacked frames are back-to-back",
        );
        let mut out = vec![0x5Au8];
        append_frame_header_into(0x012345, None, &mut out).unwrap();
        add(
            checks,
            json!({"id": "frame.append_header_only_big_endian",
                   "payload_len": 0x012345, "initial_out": input_hex(&[0x5A]),
                   "out_after": bytes_json(&out)}),
            "framing.encode_into",
            "append_frame_header_into writes exactly the 3 big-endian length bytes (caller writes payload after)",
        );
        let mut out = Vec::new();
        append_frame_header_into(5, Some(&WA_CONN_HEADER), &mut out).unwrap();
        out.extend_from_slice(&[1, 2, 3, 4, 5]);
        let direct = encode_frame(&[1, 2, 3, 4, 5], Some(&WA_CONN_HEADER)).unwrap();
        assert_eq!(out, direct);
        add(
            checks,
            json!({"id": "frame.append_header_plus_payload_equals_encode",
                   "out_after": bytes_json(&out)}),
            "framing.encode_into",
            "header-only + manually appended payload equals encode_frame output byte-a-byte",
        );
    }

    // Decoder traces: ops feed/feed_owned/feed_owned_after_idle/decode/
    // pending/buffered/clear with recorded results.
    let trace = |id: &str, ops: Vec<Value>| -> Value {
        let mut decoder = FrameDecoder::new();
        let mut recorded = Vec::new();
        for op in &ops {
            let name = op["op"].as_str().unwrap();
            let mut rec = json!({"op": name});
            let data: Vec<u8> = op
                .get("data_hex")
                .and_then(|v| v.as_str())
                .map(|h| {
                    (0..h.len()).step_by(2)
                        .map(|i| u8::from_str_radix(&h[i..i + 2], 16).unwrap())
                        .collect()
                })
                .unwrap_or_default();
            if op.get("data_hex").is_some() {
                rec["data"] = input_desc(&data);
            }
            match name {
                "feed" => decoder.feed(&data),
                "feed_owned" => decoder.feed_owned(Bytes::from(data)),
                "feed_owned_after_idle" => decoder.feed_owned_after_idle(Bytes::from(data)),
                "decode" => {
                    rec["frame"] = match decoder.decode_frame() {
                        Some(f) => bytes_json(&f),
                        None => Value::Null,
                    };
                }
                "clear" => decoder.clear(),
                other => panic!("unknown decoder op {other}"),
            }
            rec["pending_frame_len"] = json!(decoder.pending_frame_len());
            rec["buffered_len"] = json!(decoder.buffered_len());
            recorded.push(rec);
        }
        json!({"id": id, "ops": recorded})
    };
    let feed = |data: &[u8]| json!({"op": "feed", "data_hex": hex(data)});
    let decode = || json!({"op": "decode"});
    let wire = |payload: &[u8]| encode_frame(payload, None).unwrap();

    let traces = vec![
        trace("decoder.fragmented", vec![
            feed(&[0, 0]), decode(), feed(&[5, 1, 2]), decode(),
            feed(&[3, 4, 5]), decode(), decode(),
        ]),
        trace("decoder.coalesced", vec![
            feed(&[wire(&[0xAA, 0xBB]), wire(&[0xCC, 0xDD, 0xEE])].concat()),
            decode(), decode(), decode(),
        ]),
        trace("decoder.empty_frames", vec![
            feed(&[wire(&[]), wire(&[]), wire(&[1])].concat()),
            decode(), decode(), decode(), decode(),
        ]),
        trace("decoder.pending_tracks_prefix", vec![
            feed(&[0, 0]), feed(&[3, b'a', b'b']), decode(),
            feed(&[b'c', 0, 0, 0]), decode(), decode(),
        ]),
        trace("decoder.declared_huge_withheld", vec![
            feed(&[0xFF, 0xFF, 0xFF]), decode(), feed(&pattern_bytes(100)), decode(),
        ]),
        trace("decoder.shorter_than_prefix_withheld", vec![
            feed(&[0, 0, 8, 1, 2, 3]), decode(), feed(&[4, 5]), decode(),
            feed(&[6, 7, 8]), decode(),
        ]),
        trace("decoder.clear_discards_partial", vec![
            feed(&wire(&[1, 2, 3, 4, 5])[..4]), json!({"op": "clear"}),
            feed(&wire(&[9, 9])), decode(), decode(),
        ]),
        trace("decoder.byte_by_byte", {
            let w = [wire(b"hello"), wire(b"world!")].concat();
            let mut ops: Vec<Value> = w.iter().map(|b| feed(&[*b])).collect();
            ops.push(decode());
            ops.push(decode());
            ops.push(decode());
            ops
        }),
        trace("decoder.feed_owned_small_and_large", vec![
            json!({"op": "feed_owned", "data_hex": hex(&wire(&pattern_bytes(64)))}),
            decode(),
            json!({"op": "feed_owned", "data_hex": hex(&wire(&pattern_bytes(8192)))}),
            decode(), decode(),
        ]),
        trace("decoder.feed_owned_mid_frame", vec![
            feed(&wire(&pattern_bytes(4096))[..1]),
            json!({"op": "feed_owned", "data_hex": hex(&wire(&pattern_bytes(4096))[1..])}),
            decode(),
        ]),
        trace("decoder.feed_owned_after_idle_small", vec![
            feed(&wire(&pattern_bytes(16384))),
            decode(),
            json!({"op": "feed_owned_after_idle", "data_hex": hex(&wire(b"small"))}),
            decode(), decode(),
        ]),
        trace("decoder.feed_owned_after_idle_partial_preserved", vec![
            feed(&wire(&pattern_bytes(8192))[..31]),
            decode(),
            json!({"op": "feed_owned_after_idle", "data_hex": hex(&wire(&pattern_bytes(8192))[31..])}),
            decode(),
        ]),
        trace("decoder.garbage_length_desync_no_resync", vec![
            // Declared len 2 consumes "ab", next prefix is garbage: decoder
            // trusts lengths, never resynchronizes.
            feed(&[0, 0, 2, b'a', b'b', 0xFF, 0xFF, 0xFF, 1, 2, 3]),
            decode(), decode(),
        ]),
        trace("decoder.retained_frames_stable", {
            let mut ops = Vec::new();
            for i in 0..20u8 {
                ops.push(feed(&wire(&pattern_bytes(50 + i as usize))));
                ops.push(decode());
            }
            ops
        }),
    ];
    for t in traces {
        add(
            checks,
            t,
            "framing.decoder_trace",
            "replay decoder trace: every decode result (frame bytes or none), pending_frame_len and buffered_len after each op match exactly",
        );
    }

    // recv budget: pending length over a caller limit is FrameTooLarge.
    for (id, declared, limit) in [
        ("recv_limit.at_limit_ok", 100usize, 100usize),
        ("recv_limit.over_limit", 101, 100),
        ("recv_limit.max_frame_over_handshake_budget", FRAME_MAX_SIZE - 1, FRAME_MAX_SIZE - 2),
    ] {
        let mut decoder = FrameDecoder::new();
        decoder.feed(&[(declared >> 16) as u8, (declared >> 8) as u8, declared as u8]);
        let pending = decoder.pending_frame_len().unwrap();
        let verdict = if pending > limit {
            json!({"error": noise_err_json(&wacore_noise::NoiseError::FrameTooLarge {
                max: limit, got: pending })})
        } else {
            json!({"ok": true})
        };
        add(
            checks,
            json!({"id": id, "declared_len": declared, "max_payload_len": limit,
                   "pending_frame_len": pending, "verdict": verdict}),
            "framing.recv_limit",
            "handshake recv budget: pending_frame_len > max is FrameTooLarge{max, got} before reassembly; at-limit is accepted",
        );
    }

    json!({"oracle": oracle_meta(), "cases": cases,
           "constants": {"frame_length_size": FRAME_LENGTH_SIZE, "frame_max_size": FRAME_MAX_SIZE}})
}

pub fn edge_routing(checks: &mut Checks) -> Value {
    let mut cases: Vec<Value> = Vec::new();
    for (id, data) in [
        ("edge.preintro_empty", vec![]),
        ("edge.preintro_3", vec![1, 2, 3]),
        ("edge.preintro_255", pattern_bytes(255)),
        ("edge.preintro_256", pattern_bytes(256)),
        ("edge.preintro_65535", pattern_bytes(65535)),
        ("edge.preintro_65536", pattern_bytes(65536)),
        ("edge.preintro_0x010203", vec![0xAAu8; 0x010203]),
        ("edge.preintro_max", vec![0x5Au8; MAX_EDGE_ROUTING_LEN]),
    ] {
        let preintro = build_edge_routing_preintro(&data).unwrap();
        cases.push(json!({"id": id, "routing_info": input_desc(&data),
                          "preintro": bytes_json(&preintro)}));
        checks.reg("edge_routing.preintro", "edge_routing.json", Some(id),
            "build_edge_routing_preintro == ED\\0\\1 || u24BE(len) || routing_info byte-a-byte");
    }
    {
        let data = vec![0u8; MAX_EDGE_ROUTING_LEN + 1];
        let err = build_edge_routing_preintro(&data).err().unwrap();
        cases.push(json!({"id": "edge.preintro_too_large", "routing_len": data.len(),
                          "error": {"code": "RoutingInfoTooLarge",
                                    "message": err.to_string()}}));
        checks.reg("edge_routing.preintro_error", "edge_routing.json",
            Some("edge.preintro_too_large"),
            "routing info over 0xFFFFFF is RoutingInfoTooLarge with this exact message");
    }
    for (id, info) in [
        ("edge.header_none", None),
        ("edge.header_empty_some", Some(vec![])),
        ("edge.header_valid", Some(vec![1, 2, 3])),
        ("edge.header_oversized_fallback", Some(vec![0u8; MAX_EDGE_ROUTING_LEN + 1])),
    ] {
        let (header, used) = build_handshake_header(info.as_deref());
        let (cow, used2) = handshake_header(info.as_deref());
        assert_eq!(header, cow.as_ref());
        assert_eq!(used, used2);
        cases.push(json!({"id": id,
                          "routing_info": info.as_ref().map(|d| input_desc(d)),
                          "header": bytes_json(&header), "used_edge_routing": used}));
        checks.reg("edge_routing.handshake_header", "edge_routing.json", Some(id),
            "handshake header: valid routing (including empty) prepends preintro and reports used=true; absent/oversized silently falls back to bare WA header with used=false");
    }

    json!({"oracle": oracle_meta(), "cases": cases,
           "constants": {"max_edge_routing_len": MAX_EDGE_ROUTING_LEN}})
}
