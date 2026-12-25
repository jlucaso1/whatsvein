#!/usr/bin/env python3
"""Sealed-check runner for parcel 11 slice 11e.

Generates one Blood harness with exactly one test per appended
check in the sealed fixture, executing the candidate in the
verifier overlay, then runs `blood test` on it.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

P = "parcel11_voip"

PRELUDE = f"""namespace {P}.sealed11e

priv fn b01(v: bool) -> u64 {{
    if v {{ 1 }} else {{ 0 }}
}}

priv fn join_strs(items: Vec<str>) -> str {{
    let out = ""
    for i in 0..items.len() {{
        if i > 0 {{
            out = "${{out}},"
        }}
        out = "${{out}}${{items[i]}}"
    }}
    out
}}

priv fn join_bytes(items: Vec<u8>) -> str {{
    let parts: Vec<str> = []
    for b in items {{
        parts.push("${{b}}")
    }}
    join_strs(parts)
}}

priv fn state_summary(s: {P}.MlowDecoderState) -> str {{
    "red=${{s.redundancy}} err=${{b01(s.had_error)}} drop=${{s.dropped_unsupported}} mal=${{s.malformed}} rep=${{s.report.decoded}}/${{s.report.concealed}}/${{s.report.off_point}}/${{s.report.inactive_or_sid}} last=${{s.last_packet_samps}}"
}}
"""


def b(value) -> str:
    if value is True:
        return "true"
    if value is False:
        return "false"
    if value is None:
        return "Option.None"
    if isinstance(value, str):
        return json.dumps(value)
    if isinstance(value, list):
        return "[" + ", ".join(b(v) for v in value) + "]"
    return str(value)


def gen(case) -> str:
    kind = case["kind"]
    if kind == "constants":
        return (
            f"    assert {P}.MLOW_FRAME_SAMPLES == 960\n"
            f"    assert {P}.MLOW_MAX_PACKET_SAMPS == 1920\n"
            f"    assert {P}.MLOW_INTERNAL_FRAME_SAMPLES == 320\n"
            f"    assert {P}.SMPL_ENCODE_BUF_BYTES == 512\n"
            f"    assert {P}.EC_CODE_TOP == 2147483648\n"
            f"    assert {P}.EC_CODE_BOT == 8388608\n"
            f"    assert {P}.WA_SAMPLE_RATE == 16000\n"
            f"    assert {P}.WA_DECODE_MAX_SAMPLES == 1920\n"
            f"    assert {P}.OPUS_MAX_PACKET_BYTES == 1275\n"
            f"    assert {P}.MLOW_MULTIFRAME_MAX_FRAMES == 18\n")
    if kind == "toc":
        return (
            f"    let t = {P}.parse_mlow_toc({case['byte']})\n"
            '    let got = "${b01(t.std_opus)}${b01(t.sid)}'
            '${b01(t.vad)}${b01(t.fec)}${b01(t.active)}'
            '${b01(t.low_rate)}${b01(t.stereo)}:'
            '${t.sample_rate}:${t.frame_ms}"\n'
            f"    assert got == {b(case['expected'])}\n")
    if kind == "frame_decision":
        return (
            f"    let d = {P}.mlow_frame_decision("
            f"{b(case['frame'])})\n"
            f'    let got = "${{{P}.MlowFrameRoute.code(d.route)}}:'
            '${d.declared_samps}:${d.output_samps}:'
            '${d.internal_frames}:${d.subframes}:${d.config}:'
            '${b01(d.active)}"\n'
            f"    assert got == {b(case['expected'])}\n")
    if kind == "silence":
        return (f"    assert {P}.mlow_silence_samps("
                f"{case['declared']}) == {case['expected']}\n"
                f"    assert {P}.mlow_conceal_samps("
                f"{case['declared']}) == {case['expected']}\n")
    if kind == "endpoint":
        return (f"    assert {P}.mlow_endpoint_is_valid("
                f"{case['storage']}, {case['consumed']}) "
                f"== {b(case['expected'])}\n")
    if kind == "red":
        return (
            f"    let out = {P}.depack_split_red("
            f"{b(case['payload'])})\n"
            "    let got = match out.error {\n"
            f"        Option.Some(e) => {P}.RedError.code(e),\n"
            "        Option.None => {\n"
            "            let parts: Vec<str> = []\n"
            "            for f in out.frames {\n"
            '                parts.push("${f.time_code}:'
            '${b01(f.is_main)}:${join_bytes(f.data.clone())}")\n'
            "            }\n"
            '            let joined = ""\n'
            "            for i in 0..parts.len() {\n"
            '                if i > 0 { joined = "${joined};" }\n'
            '                joined = "${joined}${parts[i]}"\n'
            "            }\n"
            "            joined\n"
            "        }\n"
            "    }\n"
            f"    assert got == {b(case['expected'])}\n")
    if kind == "multiframe":
        return (
            f"    assert {P}.is_multiframe({b(case['payload'])})"
            f" == {b(case['is_envelope'])}\n"
            f"    let out = {P}.split_multiframe("
            f"{b(case['payload'])})\n"
            "    let got = match out.error {\n"
            "        Option.Some(e) => match e {\n"
            f"            {P}.MultiframeError.BadFrameCount(n) =>"
            ' "BadFrameCount:${n}",\n'
            f"            _ => \"${{{P}.MultiframeError.code(e)}}:0\""
            ",\n"
            "        },\n"
            "        Option.None => {\n"
            "            let parts: Vec<str> = []\n"
            "            for f in out.frames {\n"
            "                parts.push(join_bytes(f.clone()))\n"
            "            }\n"
            '            let joined = ""\n'
            "            for i in 0..parts.len() {\n"
            '                if i > 0 { joined = "${joined};" }\n'
            '                joined = "${joined}${parts[i]}"\n'
            "            }\n"
            "            joined\n"
            "        }\n"
            "    }\n"
            f"    assert got == {b(case['expected'])}\n"
            f"    assert {P}.mlow_multiframe_declared_samps("
            f"out.frames.clone()) == {case['declared']}\n"
            f"    assert {P}.mlow_multiframe_accepted("
            f"{case['declared']}) == {b(case['accepted'])}\n")
    if kind == "is_multiframe":
        return (f"    assert {P}.is_multiframe("
                f"{b(case['payload'])}) == {b(case['expected'])}\n")
    if kind == "range_script":
        lines = [
            "    let icdf: Vec<u8> = [255, 200, 150, 90, 30, 0]",
            "    let cdf0: Vec<u64> = [0, 3, 7, 12, 20]",
            "    let cdf1: Vec<u64> = [5, 8, 14, 30]",
            f"    let e = {P}.range_encoder_new({case['size']})",
        ]
        for op in case["ops"]:
            if op[0] == "icdf":
                lines.append(
                    f"    {P}.range_encoder_encode_icdf("
                    f"mut e, {op[1]}, icdf.clone(), 8)")
            elif op[0] == "cdf0":
                lines.append(
                    f"    {P}.range_encoder_encode_cdf("
                    f"mut e, {op[1]}, cdf0.clone())")
            elif op[0] == "cdf1":
                lines.append(
                    f"    {P}.range_encoder_encode_cdf("
                    f"mut e, {op[1]}, cdf1.clone())")
            elif op[0] == "bits":
                lines.append(
                    f"    {P}.range_encoder_bits_n("
                    f"mut e, {op[1]}, {op[2]})")
            elif op[0] == "raw":
                lines.append(
                    f"    {P}.range_encoder_encode_raw_symbol("
                    f"mut e, {op[1]}, {op[2]})")
            elif op[0] == "fine":
                lines.append(
                    f"    {P}.range_encoder_encode_64_fine_sym("
                    f"mut e, {op[1]})")
            elif op[0] == "uint":
                lines.append(
                    f"    {P}.range_encoder_encode_uint("
                    f"mut e, {op[1]}, {op[2]})")
        lines += [
            f"    {P}.range_encoder_done(mut e)",
            f"    assert {P}.range_encoder_err(e.clone()) == 0",
            f"    assert {P}.range_encoder_bytes(e.clone()) "
            f"== {b(case['bytes'])}",
            f"    assert {P}.range_encoder_consumed_len("
            f"e.clone()) == {case['consumed']}",
            f"    let d = {P}.range_decoder_new("
            f"{P}.range_encoder_bytes(e.clone()))",
        ]
        for op in case["ops"]:
            if op[0] == "icdf":
                lines.append(
                    f"    assert {P}.range_decoder_decode_icdf("
                    f"mut d, icdf.clone(), 8) == {op[1]}")
            elif op[0] == "cdf0":
                lines.append(
                    f"    assert {P}.range_decoder_decode_cdf("
                    f"mut d, cdf0.clone()) == {op[1]}")
            elif op[0] == "cdf1":
                lines.append(
                    f"    assert {P}.range_decoder_decode_cdf("
                    f"mut d, cdf1.clone()) == {op[1]}")
            elif op[0] == "bits":
                lines.append(
                    f"    assert {P}.range_decoder_bits_n("
                    f"mut d, {op[2]}) == {op[1]}")
            elif op[0] == "raw":
                lines.append(
                    f"    assert {P}.range_decoder_decode_raw_symbol"
                    f"(mut d, {op[2]}) == {op[1]}")
            elif op[0] == "fine":
                lines.append(
                    f"    assert {P}.range_decoder_decode_64_fine_sym"
                    f"(mut d) == {op[1]}")
            elif op[0] == "uint":
                lines.append(
                    f"    assert {P}.range_decoder_decode_uint("
                    f"mut d, {op[2]}) == {op[1]}")
        lines += [
            "    assert d.err == 0",
            f"    assert {P}.range_decoder_tell(d.clone()) "
            f"== {case['tell']}",
            f"    assert {P}.range_decoder_storage(d.clone()) "
            f"== {case['storage']}",
        ]
        return "\n".join(lines) + "\n"
    if kind == "range_degenerate":
        op = case["op"]
        if op == "decode0":
            body = (f"    let d = {P}.range_decoder_new([128, 1])\n"
                    f"    assert {P}.range_decoder_decode(mut d, 0)"
                    f" == {case['expected']}\n"
                    f"    assert d.err == {case['err']}\n")
        elif op == "cdf_short":
            body = (f"    let d = {P}.range_decoder_new([128, 1])\n"
                    f"    assert {P}.range_decoder_decode_cdf("
                    f"mut d, [7]) == {case['expected']}\n"
                    f"    assert d.err == {case['err']}\n")
        elif op == "cdf_flat":
            body = (f"    let d = {P}.range_decoder_new([128, 1])\n"
                    f"    assert {P}.range_decoder_decode_cdf("
                    f"mut d, [5, 5]) == {case['expected']}\n"
                    f"    assert d.err == {case['err']}\n")
        elif op == "icdf_empty":
            body = (f"    let d = {P}.range_decoder_new([128, 1])\n"
                    f"    assert {P}.range_decoder_decode_icdf("
                    f"mut d, [], 8) == {case['expected']}\n"
                    f"    assert d.err == {case['err']}\n")
        elif op == "enc_cdf_range":
            body = (f"    let e = {P}.range_encoder_new(64)\n"
                    f"    {P}.range_encoder_encode_cdf("
                    f"mut e, 4, [0, 3, 7, 12, 20])\n"
                    f"    assert e.err == {case['err']}\n")
        elif op == "enc_ft0":
            body = (f"    let e = {P}.range_encoder_new(64)\n"
                    f"    {P}.range_encoder_encode(mut e, 0, 1, 0)\n"
                    f"    assert e.err == {case['err']}\n")
        else:
            lines = [f"    let e = {P}.range_encoder_new(4)",
                     "    let icdf: Vec<u8> = "
                     "[255, 200, 150, 90, 30, 0]"]
            for i in range(40):
                lines.append(
                    f"    {P}.range_encoder_encode_icdf("
                    f"mut e, {i % 5}, icdf.clone(), 8)")
            lines.append(f"    {P}.range_encoder_done(mut e)")
            lines.append(f"    assert e.err == {case['err']}")
            body = "\n".join(lines) + "\n"
        return body
    if kind == "range_cdf_spellings":
        lines = [
            f"    let d = {P}.range_decoder_new({b(case['bytes'])})",
            "    let window_base: Vec<u64> = [99, 5, 8, 14, 30, 7]",
        ]
        for sym in case["symbols"]:
            lines.append(
                f"    assert {P}.range_decoder_decode_cdf_window("
                f"mut d, window_base.clone(), 1, 4) == {sym}")
        lines.append(
            f"    let d2 = {P}.range_decoder_new("
            f"{b(case['bytes'])})")
        for sym in case["symbols"]:
            lines.append(
                f"    assert {P}.range_decoder_decode_cdf_le16("
                f"mut d2, [5, 0, 8, 0, 14, 0, 30, 0]) == {sym}")
        lines.append("    assert d.err == 0 && d2.err == 0")
        return "\n".join(lines) + "\n"
    if kind == "decoder_sequence":
        lines = [f"    let s = {P}.mlow_decoder_new()",
                 "    let t: Vec<str> = []"]
        for step in case["steps"]:
            if step[0] is None:
                lines.append(
                    f"    let plan = {P}.mlow_decoder_decode_plan("
                    f"mut s, {b(step[1])})")
                lines.append(
                    f'    t.push("${{{P}.MlowDecodeKind.code'
                    '(plan.kind)}:${plan.output_samps}:'
                    '${plan.frames.len()}:${plan.internal_frames}:'
                    '${state_summary(s.clone())}")')
            elif step[0] == "active":
                lines.append(
                    f"    let out = {P}.mlow_decoder_active_outcome"
                    f"(mut s, {step[1]}, {step[2]}, {step[3]}, "
                    f"{step[4]})")
                lines.append(
                    '    t.push("outcome:${out}:'
                    '${state_summary(s.clone())}")')
            elif step[0] == "red":
                lines.append(
                    f"    {P}.mlow_decoder_set_redundancy("
                    f"mut s, {step[1]})")
                lines.append(
                    '    t.push("red:${state_summary(s.clone())}")')
            elif step[0] == "reset":
                lines.append(f"    {P}.mlow_decoder_reset(mut s)")
                lines.append(
                    '    t.push("reset:'
                    '${state_summary(s.clone())}")')
            elif step[0] == "take":
                lines.append(
                    f"    let rep = {P}."
                    "mlow_decoder_take_frame_report(mut s)")
                lines.append(
                    '    t.push("take:${rep.decoded}/'
                    '${rep.concealed}/${rep.off_point}/'
                    '${rep.inactive_or_sid}:'
                    '${state_summary(s.clone())}")')
        expected = ", ".join(b(t) for t in case["expected"])
        lines.append(f"    assert t == [{expected}]")
        return "\n".join(lines) + "\n"
    if kind == "vad_hangover":
        lines = [f"    let h = {P}.mlow_vad_hangover_new()",
                 "    let t: Vec<str> = []"]
        for packet in case["packets"]:
            lines.append(
                f"    let r = {P}.mlow_vad_hangover_packet("
                f"mut h, {b(packet)})")
            lines.append(
                f"    let toc = {P}.mlow_encoder_toc("
                "r.speech_detected, r.coded_as_active_voice)")
            lines.append(
                '    t.push("${b01(r.coded_as_active_voice)}/'
                '${b01(r.speech_detected)}/${toc}/'
                '${h.remaining_ms}")')
        expected = ", ".join(b(t) for t in case["expected"])
        lines.append(f"    assert t == [{expected}]")
        return "\n".join(lines) + "\n"
    if kind == "vad_threshold":
        return (f"    assert {P}.mlow_vad_frame_active("
                f"{case['sa_q8']}) == {b(case['expected'])}\n")
    if kind == "pulse_geometry":
        return (
            f"    let g = {P}.mlow_pulse_geometry("
            f"{b(case['coded'])})\n"
            f"    assert g.0 == {case['expected'][0]} "
            f"&& g.1 == {case['expected'][1]}\n")
    if kind == "mlow_validate":
        return (
            f"    let got = match {P}.mlow_encoder_validate_frame"
            f"({case['length']}) {{\n"
            '        Option.None => "None",\n'
            f"        Option.Some(e) => match e {{\n"
            f"            {P}.MlowError.FrameLength(exp, got) =>"
            ' "FrameLength:${exp}:${got}",\n'
            f"            _ => {P}.MlowError.code(e),\n"
            "        },\n"
            "    }\n"
            f"    assert got == {b(case['expected'])}\n")
    if kind == "sanitize":
        return (f"    assert {P}.mlow_sanitize_sample("
                f"{case['sample']!r}) == {case['expected']!r}\n")
    if kind == "sanitize_nan":
        return (f"    assert {P}.mlow_sanitize_sample(0.0 / 0.0)"
                " == 0.0\n")
    if kind == "i16_normalize":
        return (f"    assert {P}.mlow_i16_normalize("
                f"{case['sample']}) == {case['expected']!r}\n")
    if kind == "vad_i16":
        return (f"    assert {P}.mlow_sample_to_vad_i16("
                f"{case['sample']!r}) == {case['expected']}\n")
    if kind == "mlow_error":
        if case["error"] == "FrameLength":
            expr = f"{P}.MlowError.FrameLength(960, 10)"
        else:
            expr = f"{P}.MlowError.BufferOverflow"
        return (f"    assert {P}.MlowError.code({expr}) "
                f"== {b(case['error'])}\n"
                f"    assert {P}.MlowError.message({expr}) "
                f"== {b(case['message'])}\n")
    if kind == "opus_config":
        return (
            f"    let std = {P}.wa_opus_encoder_config()\n"
            f"    assert std.application == {P}.OpusApplication.Voip\n"
            f"    assert std.bandwidth == "
            f"{P}.OpusBandwidthSetting.Full\n"
            "    assert !std.require_mlow_escape\n"
            f"    let esc = {P}.wa_opus_mlow_escape_encoder_config()\n"
            f"    assert esc.application == "
            f"{P}.OpusApplication.LowDelay\n"
            f"    assert esc.max_bandwidth == "
            f"{P}.OpusBandwidthSetting.Wideband\n"
            f"    assert esc.bandwidth == "
            f"{P}.OpusBandwidthSetting.Wideband\n"
            "    assert esc.require_mlow_escape\n"
            "    for cfg in [std, esc] {\n"
            "        assert cfg.sample_rate == 16000\n"
            "        assert cfg.channels == 1\n"
            "        assert cfg.bitrate == 24000\n"
            "        assert cfg.complexity == 5\n"
            "        assert cfg.dtx\n"
            "        assert cfg.frame_samples == 960\n"
            "        assert cfg.max_packet_bytes == 1275\n"
            "    }\n"
            f"    let dec = {P}.wa_opus_decoder_config()\n"
            "    assert dec.sample_rate == 16000\n"
            "    assert dec.channels == 1\n"
            "    assert dec.max_samples == 1920\n"
            "    assert dec.packet_scratch_bytes == 1275\n")
    if kind == "opus_validate":
        return (
            f"    let got = match {P}.wa_opus_validate_frame"
            f"({case['length']}) {{\n"
            '        Option.None => "None",\n'
            f"        Option.Some(e) => match e {{\n"
            f"            {P}.OpusAudioError.FrameSize(exp, got) =>"
            ' "FrameSize:${exp}:${got}",\n'
            f"            _ => {P}.OpusAudioError.code(e),\n"
            "        },\n"
            "    }\n"
            f"    assert got == {b(case['expected'])}\n")
    if kind == "opus_error_map":
        return (
            f"    assert {P}.foreign_codec_error_code("
            f"{P}.opus_foreign_error("
            f"{P}.OpusAudioError.{case['error']})) "
            f"== {b(case['expected'])}\n"
            f"    assert {P}.OpusAudioError.code("
            f"{P}.OpusAudioError.{case['error']}) "
            f"== {b(case['error'])}\n")
    if kind == "opus_conceal":
        return (
            f"    let silence = {P}.opus_conceal_silence("
            f"{case['samples']})\n"
            f"    assert silence.len() == {case['expected']}\n"
            "    for s in silence {\n"
            "        assert s == 0\n"
            "    }\n")
    if kind == "foreign_effect":
        return (
            f"    let cell = {P}.foreign_codec_memory("
            "[7, 8], [80, 1], false, true)\n"
            "    defer std.sync.Shared.release_mutex(move cell)\n"
            f"    provide {{ {P}.ForeignCodec.Memory("
            "cell.share()) } {\n"
            f"        assert {P}.foreign_codec_decode_run("
            "[1, 2, 3])? == [7, 8]\n"
            f"        assert {P}.foreign_codec_conceal_run(3)"
            " == [0, 0, 0]\n"
            f"        assert {P}.foreign_codec_encode_run("
            f"{P}.opus_conceal_silence(960))? == [80, 1]\n"
            "    }\n"
            f"    assert {P}.foreign_codec_calls(cell) == "
            '["decode:3", "conceal:3", "encode:960"]\n')
    if kind == "redundancy_pt":
        return (
            f"    assert {P}.mlow_redundancy_for_payload_type(121)"
            " == 1\n"
            f"    assert {P}.mlow_redundancy_for_payload_type(120)"
            " == 0\n"
            f"    assert {P}.mlow_redundancy_for_payload_type(122)"
            " == 0\n")
    raise ValueError(f"unknown kind {kind}")


def main() -> int:
    root = Path(__file__).resolve().parents[4]
    contract = Path(os.environ.get(
        "CONTRACT_DIR", root / "contract" / "sealed" / "parcel11"))
    overlay = Path(os.environ.get(
        "OVERLAY_DIR", root / "parcels" / "parcel11-voip"))
    blood = os.environ.get(
        "BLOOD_BIN", str(root / "tools" / "blood-0.0.22" / "blood"))
    if not Path(blood).is_file():
        blood = str(Path.home() / "workspace" / "whatsvein-work"
                    / "tools" / "blood-0.0.22" / "blood")
    fixture = json.loads(
        (contract / "fixtures" / "voip11e.json").read_text())
    cases = fixture["cases"]
    parts = []
    for case in cases:
        parts.append(
            f'test "{case["id"]} {case["kind"]}" {{\n'
            f"{gen(case)}}}\n")
    env = dict(os.environ)
    env["BLOOD_NO_VERDICT_CACHE"] = "1"
    env["NO_COLOR"] = "1"
    chunk = 68
    total_passed = 0
    for start in range(0, len(cases), chunk):
        name = f"sealed_11e_tests_{start // chunk}.blood"
        prelude = PRELUDE.replace(
            "namespace parcel11_voip.sealed11e",
            f"namespace parcel11_voip.sealed11e{start // chunk}")
        body = [prelude] + parts[start:start + chunk]
        (overlay / name).write_text("\n".join(body))
        result = subprocess.run(
            [blood, "test", name], cwd=overlay, env=env,
            capture_output=True, text=True, timeout=900)
        sys.stdout.write(result.stdout)
        sys.stderr.write(result.stderr)
        if result.returncode != 0:
            return 1
        want = min(chunk, len(cases) - start)
        if f"passed={want}" not in result.stdout:
            print(f"expected {want} passed in {name}",
                  file=sys.stderr)
            return 1
        total_passed += want
    if total_passed != len(cases):
        return 1
    print(f"sealed parcel11 11e: {len(cases)} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
