#!/usr/bin/env python3
"""Seal parcel 11 slice 11b: remaining cases and manifests.

Models and first cases live in seal_11b_models.py, transcribed
from oracle pin 162a04aa (read, not executed).
"""
from __future__ import annotations

import hashlib
import itertools
import json
from pathlib import Path

from seal_11b_models import CASES, PIN, add
import seal_11b_engine  # noqa: F401  (registers engine cases)

ROOT = Path(__file__).resolve().parents[4]
CONTRACT = ROOT / "contract" / "sealed" / "parcel11"

# --- State ---

for provider, dialer, native in itertools.product(
        [False, True], repeat=3):
    if provider:
        choice = "Provider"
    elif native and dialer:
        choice = "NativeDialer"
    elif native:
        choice = "NativeDefault"
    else:
        choice = "Unavailable"
    add("transport_choice", "transport choice",
        provider=provider, dialer=dialer, native=native,
        expected=choice)

for i, code in enumerate([
        "NoDecoderForNegotiatedCodec", "AuthenticationFailing",
        "UnexpectedPayloadType", "CodecRejectingFrames",
        "CodecFlapping", "Unknown", ""]):
    add("silence_reason", f"silence {i}", index=i, expected=code)
for i, code in enumerate(["Negotiated", "Content", ""]):
    add("codec_source", f"codec source {i}", index=i,
        expected=code)
for kind in ["Update", "Epoch", "Reaction"]:
    add("group_control_kind", f"group control {kind}", name=kind)
for reason in ["Local", "RelayDisconnected", "SendFailed",
               "SetupFailed"]:
    add("close_reason", f"close {reason}", reason=reason)
for kind in ["RelayPacket", "MicFrame", "EncodedAudio",
             "VideoFrame", "Timeout"]:
    add("input_kind", f"input {kind}", name=kind)
for kind in ["Transmit", "RetransmitVideo", "Playout",
             "EncodedAudio", "VideoPlayout", "Event",
             "ReconnectRelay", "Timeout"]:
    add("output_kind", f"output {kind}", name=kind)
for error in ["NoMedia", "NotASiblingFormat", "Latched"]:
    add("codec_switch_error", f"codec switch {error}",
        error=error)
for error, message in [
        ("BadCallKey",
         "callKey too short for E2E keys (need 32 bytes)"),
        ("BadEndpoint",
         "relay endpoint is not a valid IPv4 address"),
        ("BadAudioFormat",
         "audio format contains a zero timing or channel value"),
        ("UnsupportedPcmAudio",
         "PCM audio is supported only for mono 16 kHz / 60 ms "
         "MLOW or standard Opus"),
        ("MlowUnavailable",
         "PCM MLOW audio requires the `voip-mlow` feature"),
        ("GroupMedia", "group media setup failed")]:
    add("engine_error", f"engine error {error}", error=error,
        message=message)


def main() -> int:
    for case in CASES:
        for key in ("transcript", "summary"):
            if key in case:
                value = case[key]
                if isinstance(value, list):
                    case[key] = [v.replace("True", "true")
                                 .replace("False", "false")
                                 for v in value]
                else:
                    case[key] = value.replace(
                        "True", "true").replace("False", "false")
    checks = []
    for i, case in enumerate(CASES, 1):
        case = dict(case)
        case["id"] = f"P11-{i:04d}"
        checks.append(case)
    fixture = {"contract": "parcel11", "slice": "11b",
               "oracle_commit": PIN, "blood": "0.0.22",
               "cases": checks}
    fixtures_dir = CONTRACT / "fixtures"
    fixtures_dir.mkdir(parents=True, exist_ok=True)
    (fixtures_dir / "voip11b.json").write_text(
        json.dumps(fixture, indent=1, sort_keys=True) + "\n")
    by_kind: dict[str, int] = {}
    for case in checks:
        by_kind[case["kind"]] = by_kind.get(case["kind"], 0) + 1
    checks_doc = {"contract": "parcel11", "slice": "11b",
                  "oracle_commit": PIN, "total": len(checks),
                  "by_kind": by_kind,
                  "checks": [{"id": c["id"], "kind": c["kind"],
                              "desc": c["desc"]}
                             for c in checks]}
    (CONTRACT / "checks.json").write_text(
        json.dumps(checks_doc, indent=1, sort_keys=True) + "\n")
    lines = ["# Parcel 11 slice 11b sealed checks", "",
             f"Total: {len(checks)}", ""]
    for kind in sorted(by_kind):
        lines.append(f"- {kind}: {by_kind[kind]}")
    lines.append("")
    (CONTRACT / "checks.md").write_text("\n".join(lines))
    # Manifest over every contract file except the manifests.
    files = {}
    for path in sorted(CONTRACT.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(CONTRACT).as_posix()
        if rel in ("MANIFEST.json", "MANIFEST.sha256"):
            continue
        if "__pycache__" in rel:
            continue
        files[rel] = hashlib.sha256(path.read_bytes()).hexdigest()
    manifest = {"parcel": "parcel11", "slice": "11b",
                "oracle_commit": PIN, "blood": "0.0.22",
                "checks": ["checks/run_checks.py"],
                "files": files}
    manifest_path = CONTRACT / "MANIFEST.json"
    manifest_path.write_text(
        json.dumps(manifest, indent=1, sort_keys=True) + "\n")
    companion = dict(files)
    companion["MANIFEST.json"] = hashlib.sha256(
        manifest_path.read_bytes()).hexdigest()
    (CONTRACT / "MANIFEST.sha256").write_text(
        "".join(f"{digest}  {rel}\n"
                for rel, digest in sorted(companion.items())))
    print(f"sealed {len(checks)} checks, "
          f"{len(files)} manifest entries")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
