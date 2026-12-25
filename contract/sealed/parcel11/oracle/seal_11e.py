#!/usr/bin/env python3
"""Seal parcel 11 slice 11e, append-only after P11-1929.

Cases are computed by models_11e.py, transcribed from the
oracle pin independently of the candidate. The first 1929
checks must stay byte-identical in id/kind/desc; this script
refuses to seal over a different prefix.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from models_11e import (CASES, CDF0, CDF1, ICDF, PIN, DecoderState,
                        Hangover, RangeDecoder, RangeEncoder, add,
                        depack_red, frame_decision,
                        is_multiframe, multiframe_declared,
                        parse_toc, range_script, run_range_script,
                        silence_samps, split_multiframe)

ROOT = Path(__file__).resolve().parents[4]
CONTRACT = ROOT / "contract" / "sealed" / "parcel11"
PREFIX = 1929

# Constants and geometry.
add("constants", "codec constants")

# Every TOC byte, all fields.
for b in range(256):
    t = parse_toc(b)
    add("toc", f"mlow toc 0x{b:02x}", byte=b,
        expected=(f"{int(t['std_opus'])}{int(t['sid'])}"
                  f"{int(t['vad'])}{int(t['fec'])}"
                  f"{int(t['active'])}{int(t['low_rate'])}"
                  f"{int(t['stereo'])}:{t['sample_rate']}:"
                  f"{t['frame_ms']}"))

# Frame routing decisions.
for frame in ([], [0x50, 1, 2], [0x10, 1], [0x12, 1], [0x90],
              [0xB0], [0x70, 1], [0x40, 1], [0x54, 1], [0x18, 1],
              [0xDD, 3, 1, 2], [0xC0, 1], [0xC4, 1], [0xC8, 1],
              [0xD0, 1], [0x30, 1], [0x90, 1, 2], [0xF8, 1]):
    d = frame_decision(frame)
    add("frame_decision", f"frame decision {frame[:1]}",
        frame=frame,
        expected=(f"{d['route']}:{d['declared']}:{d['output']}:"
                  f"{d['internal']}:{d['subframes']}:"
                  f"{d['config']}:{int(d['active'])}"))

for declared in (0, 1, 48, 320, 960, 1920, 1921, 99999):
    add("silence", f"silence samps {declared}", declared=declared,
        expected=silence_samps(declared))
for storage, consumed in ((10, 9), (10, 10), (10, 14), (10, 15),
                          (0, 0), (0, 4), (0, 5), (512, 516)):
    add("endpoint", f"endpoint {storage}/{consumed}",
        storage=storage, consumed=consumed,
        expected=storage <= consumed <= storage + 4)

# SplitRed.
for payload in ([], [0x00, 0x50, 0x11, 0x22],
                [0x85, 3, 0, 0xAA, 0xBB, 0xCC, 0x50, 1, 2, 3],
                [0x81, 1, 0x82, 2, 0x05, 9, 8, 7, 0x50, 6],
                [0x90, 1, 2], [0x00], [0x85, 3], [0x85, 9, 0, 1],
                [0x7F, 0x50], [0x80, 0, 0, 0x50]):
    err, frames = depack_red(payload)
    summary = err or ";".join(
        f"{code}:{int(main)}:{','.join(map(str, data))}"
        for data, code, main in frames)
    add("red", f"splitred {payload[:3]}", payload=payload,
        expected=summary)

# Multiframe envelope.
envelopes = [
    [0x92, 2, 4, 0x50, 1, 2, 3, 0x50, 4, 5],
    [0x92, 1, 0x50, 1, 2],
    [0x92, 0x41, 4] + list(range(20)),
    [0x92, 0x41, 200] + list(range(10)),
    [0x92, 2, 252, 1] + [i % 256 for i in range(300)],
    [0x92, 0], [0x92, 19] + [0] * 40, [0x92, 63] + [0] * 40,
    [0x92, 2, 200] + list(range(10)),
    [0x92, 2, 10] + list(range(10)),
    [0x92], [0x92, 2], [0x92, 2, 5],
    [0x92, 3, 0, 2, 0x50, 1, 0x50],
    [0x92, 0x42, 255, 1, 2, 0x50, 9, 0x50, 8]
    + [0] * 255,
]
for payload in envelopes:
    err, frames = split_multiframe(payload)
    if err is not None:
        summary = f"{err[0]}:{err[1]}"
        declared = 0
    else:
        summary = ";".join(",".join(map(str, f)) for f in frames)
        declared = multiframe_declared(frames)
    add("multiframe", f"multiframe {payload[:4]}",
        payload=payload, is_envelope=is_multiframe(payload),
        expected=summary, declared=declared,
        accepted=0 < declared <= 1920)
for payload in ([0x50, 2, 1], [0xC2, 2, 1], [0x82, 1, 0x50],
                [0x92], [], [0x02, 2, 1]):
    add("is_multiframe", f"is multiframe {payload}",
        payload=payload, expected=is_multiframe(payload))

# Range coder: mixed scripts, byte-exact encoder output and
# symbol-exact decoder replay, plus tell/storage/err.
for seed in (0x13579BDF, 0x2468ACE0, 0xDEADBEEF, 0x0BADF00D,
             1, 42):
    ops = range_script(seed)
    enc, dec, got = run_range_script(ops)
    want = [op[1] for op in ops]
    assert got == want, (seed, got, want)
    assert enc.err == 0 and dec.err == 0
    add("range_script", f"range script seed {seed:#x}", ops=ops,
        size=1024, bytes=enc.buf, consumed=enc.consumed(),
        tell=dec.tell(), storage=dec.storage)

# Range coder degenerate tables and overflow.
dec = RangeDecoder([0x80, 1, 2, 3])
add("range_degenerate", "decode ft zero",
    op="decode0", expected=dec.decode(0), err=dec.err)
dec = RangeDecoder([0x80, 1, 2, 3])
add("range_degenerate", "cdf too short",
    op="cdf_short", expected=dec.cdf([7]), err=dec.err)
dec = RangeDecoder([0x80, 1, 2, 3])
add("range_degenerate", "cdf flat",
    op="cdf_flat", expected=dec.cdf([5, 5]), err=dec.err)
dec = RangeDecoder([0x80, 1, 2, 3])
add("range_degenerate", "icdf empty",
    op="icdf_empty", expected=dec.icdf([], 8), err=dec.err)
enc = RangeEncoder(64)
enc.cdf(4, CDF0)
add("range_degenerate", "encode cdf out of range",
    op="enc_cdf_range", expected=enc.err, err=enc.err)
enc = RangeEncoder(64)
enc.encode(0, 1, 0)
add("range_degenerate", "encode ft zero",
    op="enc_ft0", expected=enc.err, err=enc.err)
enc = RangeEncoder(4)
for i in range(40):
    enc.icdf(i % 5, ICDF, 8)
enc.done()
add("range_degenerate", "encoder buffer overflow",
    op="enc_overflow", expected=enc.err, err=enc.err)
# CDF window and le16 spellings agree with the plain table.
enc = RangeEncoder(256)
for sym in (0, 2, 1, 2, 0):
    enc.cdf(sym, CDF1)
enc.done()
add("range_cdf_spellings", "cdf window and le16",
    bytes=enc.buf, symbols=[0, 2, 1, 2, 0])

# Decoder routing sequences (state transcript).
sequences = [
    [(None, [0x50, 1, 2, 3]), ("active", 3, 3, 5, 0),
     (None, [0x90]), (None, []), (None, [0xDD, 3, 1])],
    [(None, [0x70, 1]), (None, [0x40, 1]), (None, [0xB0]),
     ("active", 1, 10, 20, 0)],
    [("red", 1), (None, [0, 0x50, 1, 2]),
     (None, [0x85, 2, 0, 0x50, 9, 0x50, 8, 7]),
     (None, [0x90, 1, 2]), ("red", 0), (None, [0x50, 1])],
    [(None, [0x92, 2, 3, 0x50, 1, 2, 0x50, 3]),
     ("active", 6, 4, 4, 0), (None, [0x92, 2, 200, 1, 2])],
    [(None, [0x92, 18] + [1] * 17
      + sum(([0x30, 1] for _ in range(18)), [])),
     (None, [0x50, 1])],
    [("active", 3, 10, 10, 1), ("reset",), (None, [0x10, 1]),
     ("active", 3, 10, 14, 0), ("take",), (None, [0x90])],
]
for index, steps in enumerate(sequences):
    state = DecoderState()
    transcript = []
    for step in steps:
        if step[0] is None:
            kind, output, bodies, internal = state.plan(step[1])
            transcript.append(
                f"{kind}:{output}:{len(bodies)}:{internal}:"
                f"{state.summary()}")
        elif step[0] == "active":
            out = state.active_outcome(step[1], step[2], step[3],
                                       step[4])
            transcript.append(f"outcome:{out}:{state.summary()}")
        elif step[0] == "red":
            state.redundancy = step[1]
            transcript.append(f"red:{state.summary()}")
        elif step[0] == "reset":
            state.had_error = False
            transcript.append(f"reset:{state.summary()}")
        elif step[0] == "take":
            report = dict(state.report)
            state.report = dict(decoded=0, concealed=0,
                                off_point=0, inactive_or_sid=0)
            transcript.append(
                f"take:{report['decoded']}/{report['concealed']}/"
                f"{report['off_point']}/"
                f"{report['inactive_or_sid']}:{state.summary()}")
    add("decoder_sequence", f"decoder sequence {index}",
        steps=[list(s) for s in steps], expected=transcript)

# VAD hangover, TOC selection, pulse geometry.
for packets in ([[False] * 3] * 3,
                [[True, False, False]] + [[False] * 3] * 3,
                [[False, True, False], [False] * 3],
                [[True] * 3, [False, False, True]]):
    hangover = Hangover()
    transcript = []
    for packet in packets:
        coded, speech = hangover.packet(packet)
        toc = 0x50 if speech else 0x12 if coded else 0x10
        transcript.append(
            f"{int(coded)}/{int(speech)}/{toc}/"
            f"{hangover.remaining}")
    add("vad_hangover", "vad hangover packets",
        packets=packets, expected=transcript)
for sa in (-5, 0, 12, 13, 256):
    add("vad_threshold", f"vad threshold {sa}", sa_q8=sa,
        expected=sa > 12)
for coded in (True, False):
    add("pulse_geometry", f"pulse geometry {coded}", coded=coded,
        expected=[1, 160] if coded else [0, 80])

# Encoder validation and PCM conversion decisions.
for length in (0, 1, 959, 960, 961, 1920):
    add("mlow_validate", f"mlow frame length {length}",
        length=length,
        expected="None" if length == 960
        else f"FrameLength:960:{length}")
for sample, expected in ((0.0, 0.0), (0.5, 0.5), (-0.25, -0.25),
                         (2.0, 1.0), (-7.5, -1.0), (1.0, 1.0)):
    add("sanitize", f"sanitize {sample}", sample=sample,
        expected=expected)
add("sanitize_nan", "sanitize nan")
for sample in (-32768, -16384, 0, 16384, 32767):
    add("i16_normalize", f"i16 normalize {sample}", sample=sample,
        expected=sample / 32768.0)
for sample in (0.0, 0.5, -0.5, 1.0, -1.0, 2.0, -2.0,
               0.0000152587890625):
    scaled = sample * 32768.0
    rounded = int(scaled + 0.5) if scaled >= 0 else int(scaled - 0.5)
    add("vad_i16", f"vad i16 {sample}", sample=sample,
        expected=max(-32768, min(32767, rounded)))
for error in ("FrameLength", "BufferOverflow"):
    message = ("mlow encode: expected 960 samples (60 ms "
               "@16 kHz), got 10" if error == "FrameLength"
               else "mlow encode: range-encoder buffer overflow")
    add("mlow_error", f"mlow error {error}", error=error,
        message=message)

# Foreign Opus configuration, validation, mapping, concealment.
add("opus_config", "opus encoder configs")
for length in (0, 959, 960, 1920):
    add("opus_validate", f"opus frame length {length}",
        length=length,
        expected="None" if length == 960
        else f"FrameSize:960:{length}")
for error in ("EncoderInit", "MlowEncoderInit", "MaxBandwidth",
              "Bandwidth", "Bitrate", "Complexity", "Dtx",
              "Encode", "Packetize", "DecoderInit", "Decode",
              "Depacketize"):
    add("opus_error_map", f"opus error {error}", error=error,
        expected="InvalidPayload"
        if error in ("Decode", "Depacketize") else "BadFrameSize")
for samples in (0, 1, 960):
    add("opus_conceal", f"opus conceal {samples}",
        samples=samples, expected=samples)
add("foreign_effect", "foreign codec effect memory layer")
add("redundancy_pt", "redundancy by payload type")


def main() -> int:
    checks_path = CONTRACT / "checks.json"
    existing = json.loads(checks_path.read_text())
    prefix = existing["checks"][:PREFIX]
    assert len(prefix) == PREFIX
    assert prefix[-1]["id"] == "P11-1929", prefix[-1]
    checks = list(prefix)
    for i, case in enumerate(CASES, PREFIX + 1):
        case = dict(case)
        case["id"] = f"P11-{i:04d}"
        checks.append(case)
    fixture = {"contract": "parcel11", "slice": "11e",
               "oracle_commit": PIN, "blood": "0.0.22",
               "cases": checks[PREFIX:]}
    (CONTRACT / "fixtures" / "voip11e.json").write_text(
        json.dumps(fixture, indent=1, sort_keys=True) + "\n")
    doc = dict(existing)
    doc.update(slice="11a+11b+11c+11d+11e", total=len(checks),
               count=len(checks),
               checks=prefix + [
                   {"id": c["id"], "kind": c["kind"],
                    "desc": c["desc"]} for c in checks[PREFIX:]])
    assert doc["checks"][:PREFIX] == prefix
    checks_path.write_text(
        json.dumps(doc, indent=1, sort_keys=True) + "\n")
    lines = (CONTRACT / "checks.md").read_text().splitlines()
    # Drop any previous 11e section before re-appending.
    if "## Slice 11e" in lines:
        lines = lines[:lines.index("## Slice 11e")]
    while lines and lines[-1] == "":
        lines.pop()
    lines[0] = ("# Parcel 11 slices 11a+11b+11c+11d+11e "
                "sealed checks")
    lines[2] = (f"{len(checks)} checks (445 in 11a, 544 in 11b, "
                f"511 in 11c, 429 in 11d, {len(CASES)} in 11e).")
    lines += ["", "## Slice 11e", "",
              f"Total: {len(checks)} "
              f"(appended {len(CASES)} after P11-1929)", ""]
    for case in checks[PREFIX:]:
        lines.append(
            f"- {case['id']} {case['kind']}: {case['desc']}")
    (CONTRACT / "checks.md").write_text("\n".join(lines) + "\n")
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
                      "sha256": hashlib.sha256(raw).hexdigest()})
    manifest = {"blood": "0.0.22",
                "checks": ["checks/run_checks.py"],
                "file_count": len(files), "files": files,
                "oracle_pin": PIN, "parcel": "parcel11",
                "slice": "11a+11b+11c+11d+11e"}
    manifest_path = CONTRACT / "MANIFEST.json"
    manifest_path.write_text(
        json.dumps(manifest, indent=1, sort_keys=True) + "\n")
    companion = {f["path"]: f["sha256"] for f in files}
    companion["MANIFEST.json"] = hashlib.sha256(
        manifest_path.read_bytes()).hexdigest()
    (CONTRACT / "MANIFEST.sha256").write_text(
        "".join(f"{digest}  {rel}\n"
                for rel, digest in sorted(companion.items())))
    print(f"sealed {len(checks)} checks "
          f"({len(CASES)} appended), {len(files)} manifest entries")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
