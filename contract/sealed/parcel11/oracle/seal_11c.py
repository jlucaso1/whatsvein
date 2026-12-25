#!/usr/bin/env python3
"""Seal parcel 11 slice 11c append-only after P11-0989.

Models transcribed from oracle pin 162a04aa (read, not
executed): facade builders and guards, group roster/epoch,
video negotiation, pending control, and group control.
Expected values are computed here, independently of the
candidate Blood code.
"""
from __future__ import annotations

import hashlib
import itertools
import json
from pathlib import Path

PIN = "162a04aa152007cdb9f7fe817dfd8aa6381cc9d2"
ROOT = Path(__file__).resolve().parents[4]
CONTRACT = ROOT / "contract" / "sealed" / "parcel11"
P = "parcel11_voip"
CASES = []


def add(kind, desc, expr=None, expected=None, body=None,
        transcript=None):
    case = {"kind": kind, "desc": desc}
    if body is not None:
        case["body"] = body
        case["transcript"] = transcript
    else:
        case["expr"] = expr
        case["expected"] = expected
    CASES.append(case)


def bs(v):
    return "true" if v else "false"


def qs(v):
    return json.dumps(v)


# --- CallError taxonomy ---
ERRORS = [
    ('Send("boom")', "Send", "boom"),
    ("EmptyCallId", "EmptyCallId", "call_id cannot be empty"),
    ("NotAnOffer", "NotAnOffer", "not an incoming call offer"),
    ("MissingAudio", "MissingAudio",
     "accept() requires audio(...) or encoded_audio(...) "
     "before start()"),
    ("AudioFormatNotOffered(8000)", "AudioFormatNotOffered",
     "incoming offer does not advertise the selected audio "
     "rate 8000"),
    ('EncodedAudioCodecNotNegotiated("Mlow", "Opus")',
     "EncodedAudioCodecNotNegotiated",
     "encoded audio is fixed at Mlow but the peer's "
     "capability selects Opus"),
    ("VideoNotOffered", "VideoNotOffered",
     "incoming offer did not advertise video; use "
     "start_video() after answering"),
    ("CallEndedDuringSetup", "CallEndedDuringSetup",
     "call ended during answer setup"),
    ('Decrypt("bad")', "Decrypt", "callKey decrypt failed: bad"),
    ('SignalProtocol("mac")', "SignalProtocol",
     "Signal decrypt failed: mac"),
    ('Setup("relay")', "Setup", "call setup failed: relay"),
    ('Connect("udp")', "Connect", "relay connect failed: udp"),
    ('Media("no own LID")', "Media",
     "media offer error: no own LID"),
    ("VideoUpgradeExpired", "VideoUpgradeExpired",
     "video upgrade request is no longer current"),
    ("NoDevices", "NoDevices", "peer has no resolvable devices"),
    ("MissingDeviceIdentity", "MissingDeviceIdentity",
     "offer pkmsg requires <device-identity> (account is None)"),
    ('Response("207")', "Response",
     "call service response failed: 207"),
    ("ResponseTimeout", "ResponseTimeout",
     "call service request timed out"),
]
for ctor, code, message in ERRORS:
    add("call_error", f"call error {code}",
        f'"${{{P}.CallError.code({P}.CallError.{ctor})}}:'
        f'${{{P}.CallError.message({P}.CallError.{ctor})}}"',
        f"{code}:{message}")

# --- Builders and endpoints ---
FORMATS = {
    "mlow": ("audio_format_mlow_16khz_60ms", "Mlow", "Mlow",
             16000, 16000, 120),
    "opus_mlow": ("audio_format_opus_mlow_16khz_60ms", "Opus",
                  "Mlow", 16000, 16000, 120),
    "opus": ("audio_format_opus_16khz_60ms", "Opus",
             "StandardOpus", 16000, 16000, 120),
    "rfc16": ("audio_format_opus_rfc7587_16khz_60ms", "Opus",
              "StandardOpus", 16000, 48000, 111),
    "rfc48": ("audio_format_opus_rfc7587_48khz_60ms", "Opus",
              "StandardOpus", 16000, 48000, 111),
}


def fmt_expr(name):
    return f"{P}.{FORMATS[name][0]}()"


def fmt_str(name):
    _, codec, profile, rate, clock, pt = FORMATS[name]
    return f"{codec}/{profile}/{rate}/{clock}/{pt}"


for kind, fmt, io in [("Pcm", "mlow", "Pcm"),
                      ("PcmOpus", "opus", "Pcm"),
                      ("Encoded", "rfc48", "Encoded")]:
    add("endpoint", f"endpoint {kind}",
        f'"${{fmt_str({P}.audio_endpoint_format('
        f'{P}.AudioEndpointKind.{kind}, {fmt_expr("rfc48")}))}}:'
        f'${{{P}.audio_io_code({P}.audio_endpoint_io('
        f'{P}.AudioEndpointKind.{kind}))}}"',
        f"{fmt_str(fmt)}:{io}")

for kind in ["Accept", "Outgoing", "OutgoingGroup",
             "GroupBound", "CallLink"]:
    for audio in [None, "Pcm", "PcmOpus", "Encoded"]:
        body = [f"let b = {P}.call_builder_new("
                f"{P}.CallBuilderKind.{kind})"]
        if audio:
            body.append(
                f"b = {P}.call_builder_audio(b, "
                f"{P}.AudioEndpointKind.{audio})")
        body.append(
            f"b = {P}.call_builder_video(b, 3000)")
        body.append(
            f"b = {P}.call_builder_local_only_on_cancel(b)")
        body.append(
            f'b = {P}.call_builder_group(b, "9@g.us")')
        body.append(
            f'b = {P}.call_builder_link_media(b, "video")')
        body.append(
            'let audio_code = match b.audio { '
            f'Option.Some(k) => {P}.AudioEndpointKind.code(k), '
            'Option.None => "None" }')
        body.append(
            'let group = match b.group_jid { '
            'Option.Some(g) => g, Option.None => "None" }')
        body.append(
            't.push("${audio_code}:${b.has_video}:'
            '${b.local_only_on_cancel}:${group}:'
            f'${{b.link_media}}:${{{P}.call_builder_start_audio_error(b)}}")')
        body.insert(0, "let t: Vec<str> = []")
        local = "true" if kind == "Accept" else "false"
        group = "9@g.us" if kind == "OutgoingGroup" else "None"
        link = "video" if kind == "CallLink" else "audio"
        err = "MissingAudio" if audio is None else ""
        add("builder", f"builder {kind} {audio}", body=body,
            transcript=[
                f"{audio or 'None'}:true:{local}:{group}:"
                f"{link}:{err}"])

# --- Start preflights (python models of guard order) ---

def direct_accept(is_offer, group, registry_group, cid,
                  video, stride, offered, audio_ok, media):
    if not is_offer:
        return "NotAnOffer"
    if not group and registry_group:
        return "CallEndedDuringSetup"
    if group:
        return ("Media:direct call control does not accept "
                "group offers")
    if cid == "":
        return "EmptyCallId"
    if video and stride == 0:
        return ("Media:video RTP timestamp stride must be "
                "non-zero")
    if video and not offered:
        return "VideoNotOffered"
    if not audio_ok:
        return "AudioFormatNotOffered"
    if not media:
        return "Media:offer carried no media block"
    return ""


for args in itertools.product([False, True], repeat=4):
    is_offer, group, reg, offered = args
    add("direct_accept", "direct accept preflight",
        f"{P}.direct_accept_preflight({bs(is_offer)}, "
        f"{bs(group)}, {bs(reg)}, \"C1\", true, 3000, "
        f"{bs(offered)}, true, true)",
        direct_accept(is_offer, group, reg, "C1", True, 3000,
                      offered, True, True))
for cid, stride, audio_ok, media in [
        ("", 3000, True, True), ("C1", 0, True, True),
        ("C1", 3000, False, True), ("C1", 3000, True, False),
        ("C1", 3000, True, True)]:
    add("direct_accept", "direct accept preflight fields",
        f"{P}.direct_accept_preflight(true, false, false, "
        f"{qs(cid)}, true, {stride}, true, {bs(audio_ok)}, "
        f"{bs(media)})",
        direct_accept(True, False, False, cid, True, stride,
                      True, audio_ok, media))


def group_accept(is_offer, cid, video, stride, offered,
                 ringing, needs_relay, media):
    if not is_offer:
        return "NotAnOffer"
    if cid == "":
        return "EmptyCallId"
    if video and stride == 0:
        return ("Media:video RTP timestamp stride must be "
                "non-zero")
    if video and not offered:
        return "VideoNotOffered"
    if not ringing:
        return "CallEndedDuringSetup"
    if not needs_relay and not media:
        return "Media:offer carried no media block"
    return ""


for ringing, needs, media in itertools.product(
        [False, True], repeat=3):
    add("group_accept", "group accept preflight",
        f"{P}.group_accept_preflight(true, \"C1\", false, 0, "
        f"false, {bs(ringing)}, {bs(needs)}, {bs(media)})",
        group_accept(True, "C1", False, 0, False, ringing,
                     needs, media))

SPEC_STEPS = ["NotAnOffer", "Media:no own LID",
              "Media:offer carried no media block",
              "Media:offer carried no callKey for this device",
              "Media:unknown enc type", "Decrypt", "Decrypt",
              "Decrypt", "Media:offer carried no callKey",
              "Media:offer carried no <relay>", ""]
for fail_at in range(11):
    flags = [i != fail_at for i in range(10)]
    expr = (f"{P}.direct_spec_preflight("
            + ", ".join(bs(f) for f in flags) + ")")
    add("direct_spec", f"direct spec step {fail_at}", expr,
        SPEC_STEPS[fail_at])

for bound in [False, True]:
    for count in [0, 1, 2, 31, 32]:
        err = ""
        if count > 31 or count < (1 if bound else 2):
            err = "Setup:group roster size out of range"
        add("roster_count", "group roster count",
            f"{P}.group_roster_count_error({bs(bound)}, {count})",
            err)
for is_group, user in [(True, "9"), (False, "9"), (True, "")]:
    add("group_bound_jid", "group bound jid",
        f"{P}.group_bound_jid_error({bs(is_group)}, {qs(user)})",
        "" if is_group and user else
        "Setup:group-bound call requires a group JID")


def link_preflight(rate, video, stride, media):
    if rate != 16000:
        return "AudioFormatNotOffered"
    if video and stride == 0:
        return ("Media:video RTP timestamp stride must be "
                "non-zero")
    if media == "video" and not video:
        return "Media:video call link requires video source and sink"
    if media == "audio" and video:
        return "Media:audio call link cannot attach video endpoints"
    return ""


for rate, video, media in itertools.product(
        [8000, 16000], [False, True], ["audio", "video"]):
    add("link_preflight", "call link preflight",
        f"{P}.call_link_start_preflight({rate}, {bs(video)}, "
        f"3000, {qs(media)})",
        link_preflight(rate, video, 3000, media))
for phase, snap, relay, alone in itertools.product(
        ["WaitingRoom", "Connecting", "Active"],
        [False, True], [False, True], [False, True]):
    if not snap:
        want = "Wait"
    elif relay and phase != "WaitingRoom":
        want = "Open"
    elif phase == "Connecting" and not alone:
        want = "WaitRelayBounded"
    else:
        want = "Wait"
    add("link_admission", "call link admission",
        f"{P}.call_link_admission_decision({qs(phase)}, "
        f"{bs(snap)}, {bs(relay)}, {bs(alone)})", want)

for media, video in itertools.product(
        ["audio", "video"], [False, True]):
    add("group_media_guard", "group offer media guard",
        f"{P}.ensure_group_offer_media({qs(media)}, {bs(video)})",
        "" if media == ("video" if video else "audio") else
        "Response:group offer ack changed the requested media mode")
    add("link_media_guard", "call link admitted guard",
        f"{P}.ensure_call_link_admitted(true, {qs(media)}, "
        f"{qs('video' if video else 'audio')})",
        "" if media == ("video" if video else "audio") else
        "Response:call-link admitted snapshot changed the "
        "requested media mode")
add("link_media_guard", "call link identity guard",
    f"{P}.ensure_call_link_admitted(false, \"audio\", \"audio\")",
    "Response:call-link admitted snapshot changed call identity")

# Device filtering
for hosted in [[], [True], [False, True, False],
               [True, True]]:
    devices = [f"{i}@lid" for i in range(len(hosted))]
    kept = [d for d, h in zip(devices, hosted) if not h]
    add("drop_hosted", "drop hosted devices",
        f'join_strs({P}.drop_hosted_devices('
        f'[{", ".join(qs(d) for d in devices)}], '
        f'[{", ".join(bs(h) for h in hosted)}]))',
        ",".join(kept))
for pkmsg in [[], [True], [False], [True, False], [True, True]]:
    devices = [f"{i}@lid" for i in range(len(pkmsg))]
    kept = [d for d, k in zip(devices, pkmsg) if not k]
    body = [
        "let t: Vec<str> = []",
        f"let o = {P}.keep_non_pkmsg_devices("
        f"[{', '.join(qs(d) for d in devices)}], "
        f"[{', '.join(bs(k) for k in pkmsg)}])",
        't.push("${join_strs(o.devices)}:${o.error}")']
    add("keep_non_pkmsg", "keep non pkmsg devices", body=body,
        transcript=[",".join(kept) + ":" +
                    ("" if kept else "MissingDeviceIdentity")])

# --- Capability ---
CAP_OFFER = [1, 5, 247, 9, 224, 187, 19]
CAP_PRE = [1, 5, 247, 9, 224, 187, 7]
CAP_VIDEO = [1, 5, 247, 9, 224, 187, 83]


def without_mlow(blob):
    out = list(blob)
    out[5] &= 127
    return out


def blob_str(blob):
    return ",".join(str(x) for x in blob)


for video in [False, True]:
    for fmt in FORMATS:
        standard = FORMATS[fmt][2] == "StandardOpus"
        base = CAP_VIDEO if video else CAP_OFFER
        want = without_mlow(base) if standard else base
        add("offer_capability", "offer capability",
            f"blob_str({P}.offer_capability({bs(video)}, "
            f"{fmt_expr(fmt)}))", blob_str(want))
        base = CAP_OFFER if video else CAP_PRE
        want = without_mlow(base) if standard else base
        add("preaccept_capability", "preaccept capability",
            f"blob_str({P}.answer_preaccept_capability("
            f"{bs(video)}, {fmt_expr(fmt)}))", blob_str(want))
        want = [] if video else (
            without_mlow(CAP_OFFER) if standard else CAP_OFFER)
        add("accept_capability", "accept capability",
            f"blob_str({P}.answer_accept_capability("
            f"{bs(video)}, {fmt_expr(fmt)}))", blob_str(want))


def cap_bit(version, blob, index):
    if version is None or version < 1 or len(blob) < 2 \
            or blob[0] < 1 or blob[1] > len(blob) - 2:
        return "Clear"
    at = 2 + index // 8
    if at >= len(blob):
        return "Clear"
    return "Set" if blob[at] & (1 << (index % 8)) else "Clear"


for version, blob, index in [
        (None, CAP_OFFER, 31), (0, CAP_OFFER, 31),
        (1, CAP_OFFER, 31), (1, without_mlow(CAP_OFFER), 31),
        (1, [], 31), (1, [0, 5, 247, 9, 224, 187, 19], 31),
        (1, [1, 9, 247], 31), (1, CAP_OFFER, 0),
        (1, CAP_OFFER, 8), (2, CAP_VIDEO, 31),
        (1, CAP_PRE, 31), (1, CAP_OFFER, 100)]:
    ver = "Option.None" if version is None else \
        f"Option.Some({version})"
    add("capability_bit", "capability bit",
        f"{P}.CapabilityBit.code({P}.capability_bit({ver}, "
        f"[{', '.join(str(x) for x in blob)}], {index}))",
        cap_bit(version, blob, index))
for local, bit in itertools.product(
        [False, True], ["Set", "Clear", "Unknown"]):
    add("mlow_after", "mlow after peer capability",
        f'"${{{P}.mlow_after_peer_capability({bs(local)}, '
        f'{P}.CapabilityBit.{bit})}}"',
        str(local and bit != "Clear").lower())

# --- Audio plan / peer selection / answer plan ---
SIBLING = {"mlow": "opus", "opus": "mlow", "opus_mlow": None,
           "rfc16": None, "rfc48": None}


def sibling(fmt, codec):
    # sibling_for: candidate mlow/opus 16k must match timing;
    # opus_mlow shares payload/clock with both, candidate opus
    # (standard) matches opus_mlow timing fields.
    cand = "mlow" if codec == "Mlow" else "opus"
    a, b = FORMATS[fmt], FORMATS[cand]
    if a[3:] == b[3:] and a[3] == b[3]:
        return cand
    return None


for fmt in FORMATS:
    for encoded in [False, True]:
        for selected in [None, "Mlow", "Opus"]:
            sib = sibling(fmt, selected) if selected else None
            if not selected or sib is None:
                want = (f"{fmt_str(fmt)}|{fmt_str(fmt)}|None|")
            elif encoded and FORMATS[fmt][1] != selected:
                want = (f"{fmt_str(fmt)}|{fmt_str(fmt)}|None|"
                        "EncodedAudioCodecNotNegotiated")
            else:
                engine = fmt if encoded else sib
                switch = selected if encoded else "None"
                want = (f"{fmt_str(engine)}|{fmt_str(sib)}|"
                        f"{switch}|")
            sel = "Option.None" if selected is None else \
                f"Option.Some({P}.AudioCodec.{selected})"
            body = [
                "let t: Vec<str> = []",
                f"let plan = {P}.negotiated_audio_plan("
                f"{fmt_expr(fmt)}, {bs(encoded)}, {sel})",
                'let switch = match plan.engine_switch { '
                f'Option.Some(c) => {P}.audio_codec_code(c), '
                'Option.None => "None" }',
                't.push("${fmt_str(plan.engine_format)}|'
                '${fmt_str(plan.wire_format)}|${switch}|'
                '${plan.error}")']
            add("audio_plan", "negotiated audio plan", body=body,
                transcript=[want])


def peer_selected(is_group, fmt, bit):
    if is_group or fmt not in ("mlow", "opus", "opus_mlow"):
        return "None"
    local = FORMATS[fmt][2] == "Mlow"
    effective = local and bit != "Clear"
    if effective == local:
        return "None"
    return "Mlow" if effective else "Opus"


for is_group, fmt, bit in itertools.product(
        [False, True], FORMATS, ["Set", "Clear", "Unknown"]):
    add("peer_selected", "peer selected codec",
        f'match {P}.peer_selected_codec_from_offer('
        f'{bs(is_group)}, {fmt_expr(fmt)}, '
        f'{P}.CapabilityBit.{bit}) {{ '
        f'Option.Some(c) => {P}.audio_codec_code(c), '
        f'Option.None => "None" }}',
        peer_selected(is_group, fmt, bit))

for is_offer, video, is_group, fmt in itertools.product(
        [False, True], [False, True], [False, True],
        ["mlow", "opus", "rfc16"]):
    standard = FORMATS[fmt][2] == "StandardOpus"
    if not is_offer:
        want = "false:0:::false:false:false:NotAnOffer"
    else:
        pre = CAP_OFFER if video else CAP_PRE
        if standard:
            pre = without_mlow(pre)
        acc = [] if video else (
            without_mlow(CAP_OFFER) if standard else CAP_OFFER)
        want = (f"{str(is_group).lower()}:16000:"
                f"{blob_str(pre)}:{blob_str(acc)}:"
                f"{str(standard).lower()}:"
                f"{str(FORMATS[fmt][4] == 48000).lower()}:"
                f"{str(video).lower()}:")
    body = [
        "let t: Vec<str> = []",
        f"let plan = {P}.answer_signaling_plan({bs(is_offer)}, "
        f"{fmt_expr(fmt)}, {bs(video)}, {bs(is_group)})",
        't.push("${plan.target_is_call_scope}:${plan.audio_rate}:'
        '${blob_str(plan.preaccept_capability)}:'
        '${blob_str(plan.accept_capability)}:'
        '${plan.has_voip_settings}:${plan.voip_settings_48k}:'
        '${plan.carries_metadata}:${plan.error}")']
    add("answer_plan", "answer signaling plan", body=body,
        transcript=[want])

for rates, opus, wire in [
        ([], [], 16000), ([8000], [True], 16000),
        ([16000], [True], 16000), ([16000], [False], 16000),
        ([8000, 16000], [True, True], 16000),
        ([8000], [True], 8000)]:
    want = (not rates) or any(
        r == wire and o for r, o in zip(rates, opus))
    add("offered_audio", "offered audio admits",
        f'"${{{P}.offered_audio_admits('
        f'[{", ".join(str(r) for r in rates)}], '
        f'[{", ".join(bs(o) for o in opus)}], {wire})}}"',
        str(want).lower())

# Epoch claim decision
for requested, ack, current, retained, complete in [
        (False, 5, 5, None, True), (True, 5, 0, None, True),
        (True, 0, 5, None, True), (True, 0, 5, 4, True),
        (True, 0, 5, 5, True), (True, 0, 5, 6, True),
        (True, 5, 7, 5, True), (True, 5, 7, 4, True),
        (True, 5, 7, None, False), (True, 0, 5, None, False)]:
    if not requested or current == 0:
        want = "false:false:0"
    else:
        req = current if ack == 0 else ack
        if retained is not None and retained >= req:
            want = "false:false:0"
        elif not complete:
            want = f"false:true:{current}"
        else:
            want = f"true:false:{current}"
    ret = "Option.None" if retained is None else \
        f"Option.Some({retained})"
    body = [
        "let t: Vec<str> = []",
        f"let d = {P}.group_offer_epoch_decision("
        f"{bs(requested)}, {ack}, {current}, {ret}, "
        f"{bs(complete)})",
        't.push("${d.claim}:${d.defer}:${d.transaction_id}")']
    add("epoch_decision", "group offer epoch decision",
        body=body, transcript=[want])

# --- Handle guards ---
for ended, notified, unconfirmed in itertools.product(
        [False, True], [0, 2], [0, 1]):
    if ended:
        want = "AlreadyEnded:false"
    elif unconfirmed == 0:
        want = "PeerNotified:true"
    elif notified > 0:
        want = "PartlyNotified:false"
    else:
        want = "LocalOnly:false"
    add("termination", "call termination classify",
        f'"${{{P}.CallTermination.code('
        f'{P}.call_termination_classify({bs(ended)}, '
        f'{notified}, {unconfirmed}, "send failed"))}}:'
        f'${{{P}.call_termination_peer_notified('
        f'{P}.call_termination_classify({bs(ended)}, '
        f'{notified}, {unconfirmed}, "send failed"))}}"',
        want)
for cid, current, has_gen in itertools.product(
        ["", "C1"], [False, True], [False, True]):
    want = "EmptyCallId" if cid == "" else (
        "CallEndedDuringSetup" if has_gen and not current
        else "")
    add("reject_guard", "reject preflight",
        f"{P}.reject_preflight({qs(cid)}, {bs(current)}, "
        f"{bs(has_gen)})", want)
for is_offer, invite, current in itertools.product(
        [False, True], repeat=3):
    want = "NotAnOffer" if not is_offer else (
        "Media:offer is not an active group invitation"
        if not invite else
        "CallEndedDuringSetup" if not current else "")
    add("invite_answer_guard", "answer group invite preflight",
        f"{P}.answer_group_invite_preflight({bs(is_offer)}, "
        f"{bs(invite)}, {bs(current)})", want)
for is_offer, direct, cid, current in [
        (False, True, "C1", True), (True, False, "C1", True),
        (True, True, "", True), (True, True, "C1", False),
        (True, True, "C1", True)]:
    want = "NotAnOffer" if not is_offer else (
        "Media:timeout requires a direct offer" if not direct
        else "EmptyCallId" if cid == "" else
        "CallEndedDuringSetup" if not current else "")
    add("timeout_guard", "timeout preflight",
        f"{P}.timeout_preflight({bs(is_offer)}, {bs(direct)}, "
        f"{qs(cid)}, {bs(current)})", want)
for is_group, incoming, answering in itertools.product(
        [False, True], repeat=3):
    want = "CallScope" if is_group else (
        "PeerDevice" if incoming or answering else "LocalOnly")
    add("mute_target", "mute target decision",
        f"{P}.mute_target_decision({bs(is_group)}, "
        f"{bs(incoming)}, {bs(answering)})", want)
for muted in [False, True]:
    add("mute_order", "mute commit order",
        f"{P}.mute_commit_order({bs(muted)})",
        "LocalThenAnnounce" if muted else "AnnounceThenLocal")
for current, stream, emoji in itertools.product(
        [False, True], [False, True], ["", "x"]):
    want = ("Media:call is no longer active" if not current
            else "Media:group app-data stream is unavailable"
            if not stream else "Remove" if emoji == ""
            else "Send")
    add("reaction", "reaction decision",
        f"{P}.reaction_decision({bs(current)}, {bs(stream)}, "
        f"{qs(emoji)})", want)
for participants, connected, limit, existing in [
        (32, 1, 0, False), (32, 1, 0, True), (5, 4, 4, False),
        (5, 3, 4, False), (5, 5, 0, False)]:
    want = ""
    if not existing and participants >= 32:
        want = "Media:group participant limit reached"
    elif limit and connected >= limit:
        want = "Media:group connected-participant limit reached"
    add("invite_capacity", "group invite capacity",
        f"{P}.group_invite_capacity_error({participants}, "
        f"{connected}, {limit}, {bs(existing)})", want)
for snap, existing, member, connected in itertools.product(
        [False, True], repeat=4):
    if snap:
        if existing:
            want = ("Media:ring target does not belong to the call"
                    if not member else
                    "Media:ring target is already connected"
                    if connected else "RingExisting")
        else:
            want = ("Media:invite target already belongs to "
                    "the call" if member else "InviteNew")
    else:
        want = ("Media:ring target does not belong to an "
                "authoritative group roster" if existing
                else "InviteFallback")
    add("invite_target", "group invite target decision",
        f"{P}.group_invite_target_decision({bs(snap)}, "
        f"{bs(existing)}, {bs(member)}, {bs(connected)}, "
        f"true, true)", want)
for has_snap, media, room in [
        (True, "video", None), (True, "audio", None),
        (False, "video", None), (True, "video", "audio"),
        (True, "video", "video")]:
    want = has_snap and media == "video" and room != "audio"
    room_expr = "Option.None" if room is None else \
        f"Option.Some({qs(room)})"
    add("group_video_allowed", "group video upgrade allowed",
        f'"${{{P}.group_video_upgrade_allowed({bs(has_snap)}, '
        f'{qs(media)}, {room_expr})}}"', str(want).lower())
for state in ["UpgradeAccept", "UpgradeRequestV2", "Enabled",
              "Disabled", "Stopped", "UpgradeRequest"]:
    dec = {"UpgradeAccept": "H264,AV1",
           "UpgradeRequestV2": "H264", "Enabled": "H264"}.get(
               state, "")
    add("video_dec", "video dec for state",
        f'"${{{P}.video_dec_for_state({qs(state)})}}:'
        f'${{{P}.video_stanza_carries_orientation({qs(state)})}}"',
        f"{dec}:{str(bool(dec)).lower()}")
add("facade_constants", "facade constants",
    f'"${{{P}.video_upgrade_timeout_ms()}}:'
    f'${{{P}.video_in_channel_cap()}}:'
    f'${{{P}.video_out_channel_cap()}}:'
    f'${{{P}.offer_ack_relay_timeout_ms()}}:'
    f'${{{P}.caller_signal_ack_watch_ms()}}:'
    f'${{{P}.group_call_max_participants()}}:'
    f'${{{P}.group_call_max_remote_participants()}}"',
    "5000:4:8:10000:5000:32:31")

# --- JID helpers ---
for jid in ["1@lid", "1:2@lid", "55@s.whatsapp.net",
            "55:3@s.whatsapp.net", "9@g.us", "C1@call", "plain"]:
    server = jid.split("@")[-1] if "@" in jid else ""
    user = jid.split("@")[0].split(":")[0]
    non_ad = f"{user}@{server}" if server else jid
    add("jid_helpers", "jid helpers",
        f'"${{{P}.jid_server({qs(jid)})}}:'
        f'${{{P}.jid_user({qs(jid)})}}:'
        f'${{{P}.jid_non_ad({qs(jid)})}}"',
        f"{server}:{user}:{non_ad}")
for owner, pn, device in [
        ("1@lid", "55@s.whatsapp.net", "1:2@lid"),
        ("1@lid", "55@s.whatsapp.net", "55:2@s.whatsapp.net"),
        ("1@lid", "55@s.whatsapp.net", "2:2@lid"),
        ("1@lid", None, "1:2@lid"),
        ("55@s.whatsapp.net", "55@s.whatsapp.net", "55:2@lid")]:
    if pn is None or not owner.endswith("@lid") or \
            not pn.endswith("@s.whatsapp.net"):
        want = "None"
    elif device.split(":")[0] == "1":
        want = "55:2@s.whatsapp.net"
    elif device.startswith("55"):
        want = "1:2@lid"
    else:
        want = "None"
    pn_expr = "Option.None" if pn is None else \
        f"Option.Some({qs(pn)})"
    add("mapped_device", "mapped group device",
        f'match {P}.mapped_group_device({qs(owner)}, '
        f'{pn_expr}, {qs(device)}) {{ Option.Some(a) => a, '
        f'Option.None => "None" }}', want)
for jid in ["1@lid", "1:2@lid", "1@lid/agent", "55@s.whatsapp.net",
            "plain", "@lid"]:
    bare = jid.split("/")[0]
    if "@" not in bare or bare.startswith("@"):
        want = bare
    elif bare.endswith("@lid") and ":" not in bare:
        want = bare.replace("@lid", ":0@lid")
    else:
        want = bare
    add("participant_id", "format participant id",
        f"{P}.format_participant_id({qs(jid)})", want)
for value in [0, 1, 127, 128, 300, 16384, 4294967295]:
    out, v = [], value
    while v > 127:
        out.append((v & 127) | 128)
        v >>= 7
    out.append(v & 255)
    add("varint", "encode varint",
        f"blob_str({P}.encode_varint({value}))",
        ",".join(str(x) for x in out))

# --- Group roster transcripts ---
# Participant spec: jid;pn;state;device=pid,...

def snap_expr(tx, media, limit, specs, relay=None, rekey=False):
    expr = (f'snap({tx}, {qs(media)}, {limit}, '
            f'[{", ".join(qs(s) for s in specs)}])')
    if relay is not None:
        tx_expr = "Option.None" if relay is None else \
            f"Option.Some({relay})"
        expr = f"snap_relay({expr}, {tx_expr})"
    if rekey:
        expr = f"snap_rekey({expr})"
    return expr


def parse_specs(specs):
    out = []
    for spec in specs:
        fields = spec.split(";")
        devices = []
        if len(fields) > 3 and fields[3]:
            for dev in fields[3].split(","):
                jid, pid = dev.split("=")
                devices.append(
                    (jid, None if pid == "-" else int(pid)))
        out.append({
            "jid": fields[0],
            "pn": fields[1] if len(fields) > 1
            and fields[1] != "-" else None,
            "state": fields[2] if len(fields) > 2
            and fields[2] != "-" else None,
            "devices": devices})
    return out


def non_ad(jid):
    if "@" not in jid:
        return jid
    return jid.split("@")[0].split(":")[0] + "@" + \
        jid.split("@", 1)[1]


def valid_snapshot(snap, partial):
    connected = [p for p in snap["participants"]
                 if p["state"] == "connected"]
    active = sum(1 for p in connected for _, pid in p["devices"]
                 if pid is not None)
    if not partial and (snap["tx"] == 0 or snap["limit"] == 0):
        return False
    if snap["limit"] > 32 or len(snap["participants"]) > 32 \
            or active > 32:
        return False
    if snap["limit"] and len(connected) > snap["limit"]:
        return False
    if snap["media"] not in ("audio", "video"):
        return False
    users, pids, devices = set(), set(), set()
    for p in snap["participants"]:
        if non_ad(p["jid"]) in users:
            return False
        users.add(non_ad(p["jid"]))
        if p["pn"]:
            if non_ad(p["pn"]) in users:
                return False
            users.add(non_ad(p["pn"]))
        for jid, pid in p["devices"]:
            belongs = non_ad(jid) == non_ad(p["jid"]) or \
                (p["pn"] and non_ad(jid) == non_ad(p["pn"]))
            if not belongs or jid in devices:
                return False
            devices.add(jid)
            if pid is not None:
                if pid in pids:
                    return False
                pids.add(pid)
    return True


def mapped(owner, pn, device):
    if not pn or not owner.endswith("@lid") or \
            not pn.endswith("@s.whatsapp.net"):
        return None
    user = non_ad(device)
    suffix = device.split("@")[0].split(":")
    dev = f":{suffix[1]}" if len(suffix) > 1 else ""
    if user == non_ad(owner):
        return pn.split("@")[0].split(":")[0] + dev + \
            "@s.whatsapp.net"
    if user == non_ad(pn):
        return owner.split("@")[0].split(":")[0] + dev + "@lid"
    return None


class GroupModel:
    def __init__(self):
        self.snapshot = None
        self.room = None
        self.room_tx = None
        self.hands = []
        self.shares = []  # (participant, state)
        self.owed = False
        self.claimed = None
        self.deferred = None

    def summary(self):
        if self.snapshot is None:
            snap = "none"
        else:
            s = self.snapshot
            ps = []
            for p in s["participants"]:
                ds = ",".join(
                    f"{jid}={'None' if pid is None else pid}"
                    for jid, pid in p["devices"])
                ps.append(f"{p['jid']}:{p['state'] or 'None'}:"
                          f"[{ds}]")
            relay = "none" if s["relay"] == _NO_RELAY else \
                ("None" if s["relay"] is None else str(s["relay"]))
            snap = (f"tx={s['tx']} media={s['media']} "
                    f"relay={relay} ps=[{','.join(ps)}]")
        shares = ",".join(f"{a}:{b}" for a, b in self.shares)
        room = "none" if self.room is None else (
            f"{self.room['media']}:"
            f"{str(self.room['enabled']).lower()}:"
            f"{str(self.room['admin']).lower()}:"
            f"{self.room['tx'] if self.room['tx'] is not None else 'None'}")
        return (f"{snap} hands=[{','.join(self.hands)}] "
                f"shares=[{shares}] "
                f"owed={str(self.owed).lower()} "
                f"claimed={self.claimed if self.claimed is not None else 'None'} "
                f"deferred={self.deferred if self.deferred is not None else 'None'} "
                f"room={room}")

    def apply(self, snap, initial=False):
        import copy
        snap = copy.deepcopy(snap)
        partial = initial and self.snapshot is None
        if initial and self.snapshot is not None and \
                (snap["tx"] == 0 or snap["limit"] == 0):
            return "Stale"
        if not valid_snapshot(snap, partial):
            return "InvalidSnapshot"
        advances = False
        if snap["relay"] != _NO_RELAY:
            if self.snapshot is None or \
                    self.snapshot["relay"] == _NO_RELAY:
                advances = True
            elif snap["relay"] is not None and (
                    self.snapshot["relay"] is None
                    or (self.snapshot["relay"] != _NO_RELAY
                        and snap["relay"]
                        > self.snapshot["relay"])):
                advances = True
        if self.snapshot is not None and \
                snap["tx"] <= self.snapshot["tx"]:
            completes = False
            if snap["tx"] == self.snapshot["tx"]:
                cand = copy.deepcopy(self.snapshot)
                filled = self._fill(cand, snap)
                cand_partial = cand["tx"] == 0 or \
                    cand["limit"] == 0
                if filled and valid_snapshot(cand, cand_partial):
                    self.snapshot = cand
                    completes = True
            if advances:
                self.snapshot["relay"] = snap["relay"]
                return "Applied"
            return "Applied" if completes else "Stale"
        if self.snapshot is not None:
            self._inherit(snap)
            if not advances:
                snap["relay"] = self.snapshot["relay"]
        if not valid_snapshot(snap, partial):
            return "InvalidSnapshot"
        canon = {}
        for p in snap["participants"]:
            if p["state"] == "connected":
                canon[non_ad(p["jid"])] = non_ad(p["jid"])
                if p["pn"]:
                    canon[non_ad(p["pn"])] = non_ad(p["jid"])
        self.hands = [canon[h] for h in self.hands if h in canon]
        if snap["media"] == "audio":
            self.shares = []
        else:
            self.shares = [(canon[a], b) for a, b in self.shares
                           if a in canon]
        owed = partial and snap["rekey"] and snap["tx"] == 0
        self.snapshot = snap
        if owed:
            self.owed = True
        return "Applied"

    def _fill(self, current, update):
        held = {pid for p in current["participants"]
                for _, pid in p["devices"] if pid is not None}
        filled = False
        for exact in (True, False):
            for p in current["participants"]:
                if p["state"] != "connected":
                    continue
                for i, (jid, pid) in enumerate(p["devices"]):
                    if pid is not None:
                        continue
                    offered = None
                    for up in update["participants"]:
                        if up["state"] != "connected":
                            continue
                        for ujid, upid in up["devices"]:
                            if upid is None:
                                continue
                            if exact and ujid == jid:
                                offered = upid
                            if not exact and (
                                    mapped(p["jid"], p["pn"],
                                           jid) == ujid
                                    or mapped(up["jid"],
                                              up["pn"],
                                              ujid) == jid):
                                offered = upid
                    if offered is not None and \
                            offered not in held:
                        held.add(offered)
                        p["devices"][i] = (jid, offered)
                        filled = True
        return filled

    def _inherit(self, snap):
        prev = self.snapshot
        known = {}
        for p in prev["participants"]:
            for jid, pid in p["devices"]:
                if pid is not None:
                    known[jid] = pid
        alias = {}
        for p in prev["participants"]:
            for jid, pid in p["devices"]:
                if pid is not None:
                    a = mapped(p["jid"], p["pn"], jid)
                    if a and a not in alias:
                        alias[a] = pid
        for p in snap["participants"]:
            if p["state"] != "connected":
                continue
            for i, (jid, pid) in enumerate(p["devices"]):
                if pid is not None:
                    continue
                found = known.get(jid)
                if found is None:
                    a = mapped(p["jid"], p["pn"], jid)
                    if a:
                        found = known.get(a)
                    if found is None:
                        found = alias.get(jid)
                if found is not None:
                    p["devices"][i] = (jid, found)


_NO_RELAY = ("no-relay",)


def make_snap(tx, media, limit, specs, relay=_NO_RELAY,
              rekey=False):
    return {"tx": tx, "media": media, "limit": limit,
            "participants": parse_specs(specs), "relay": relay,
            "rekey": rekey}


def group_case(desc, ops):
    """ops: list of (blood_lines, model_fn, label)."""
    body = ["let t: Vec<str> = []",
            f'let s = {P}.group_call_state_new("C1", "1@lid")']
    model = GroupModel()
    transcript = []
    for lines, fn, label in ops:
        body.extend(lines)
        result = fn(model)
        transcript.append(f"{label}:{result}")
        body.append(
            f't.push("{label}:${{r}}")')
        body.append('t.push(group_summary(s))')
        transcript.append(model.summary())
    add("group_state", desc, body=body, transcript=transcript)


def apply_op(snap_args, initial=False, label="apply"):
    tx, media, limit, specs = snap_args[:4]
    relay = snap_args[4] if len(snap_args) > 4 else _NO_RELAY
    rekey = snap_args[5] if len(snap_args) > 5 else False
    fn_name = "group_apply_initial_offer_ack" if initial \
        else "group_apply_update"
    expr = snap_expr(tx, media, limit, specs,
                     None if relay == _NO_RELAY else relay,
                     rekey)
    if relay == _NO_RELAY:
        expr = snap_expr(tx, media, limit, specs, None, rekey)
        # snap() has no relay by default; snap_relay only when
        # a relay transaction is stated.
    lines = [f"let o = {P}.{fn_name}(s, {expr})",
             "s = o.state",
             f"let r = {P}.GroupStateApply.code(o.result)"]
    snap = make_snap(tx, media, limit, specs, relay, rekey)
    return lines, lambda m: m.apply(snap, initial), label


A = "1@lid;-;connected;1:0@lid=0"
B = "2@lid;55@s.whatsapp.net;connected;2:0@lid=1"
B_NOPID = "2@lid;55@s.whatsapp.net;connected;2:0@lid=-"
B_PN = "2@lid;55@s.whatsapp.net;connected;55:0@s.whatsapp.net=1"
C = "3@lid;-;connected;3:0@lid=2"
C_OUT = "3@lid;-;disconnected;3:0@lid=2"

def _take_owed(m):
    taken = m.owed
    m.owed = False
    return taken


def _set_controls(m):
    m.hands = ["55@s.whatsapp.net", "3@lid"]
    # canonicalization happens on next roster; stored raw here
    m.hands = ["55@s.whatsapp.net", "3@lid"]
    m.shares = [("2@lid", "Started")]
    return "set"


def _lower_hand(m):
    m.hands = [h for h in m.hands if h != "2@lid"]
    return "lower"


def _defer(m, tx):
    m.deferred = tx
    return "defer"


def _take_deferred(m, tx):
    if m.deferred is not None and m.deferred <= tx:
        m.deferred = None
        return True
    return False


def _claim(m, tx):
    if m.claimed is not None and m.claimed >= tx:
        return False
    m.claimed = tx
    if m.deferred is not None and m.deferred <= tx:
        m.deferred = None
    return True



group_case("roster ordering and stale", [
    apply_op((2, "video", 4, [A, B])),
    apply_op((2, "video", 4, [A, C])),
    apply_op((1, "video", 4, [A])),
    apply_op((3, "audio", 4, [A, B, C])),
])
group_case("initial ack partial and owed rekey", [
    apply_op((0, "audio", 0, [A, B_NOPID], _NO_RELAY, True),
             initial=True, label="ack"),
    apply_op((0, "audio", 0, [A, B]), initial=True,
             label="ack2"),
    (["let o = " + P + ".group_take_owed_rekey(s)",
      "s = o.state", 'let r = "${o.taken}"'],
     lambda m: str(_take_owed(m)).lower(), "owed"),
    apply_op((1, "audio", 4, [A, B])),
])
group_case("pid fill same transaction", [
    apply_op((5, "video", 4, [A, B_NOPID])),
    apply_op((5, "video", 4, [A, B])),
    apply_op((5, "video", 4, [A, B_PN])),
])
group_case("pid inherit roster only", [
    apply_op((5, "video", 4, [A, B])),
    apply_op((6, "video", 4, [A, B_NOPID, C])),
    apply_op((7, "video", 4,
              [A, "2@lid;55@s.whatsapp.net;connected;"
                  "55:0@s.whatsapp.net=-"])),
])
group_case("relay independent transaction", [
    apply_op((5, "video", 4, [A, B], 1)),
    apply_op((6, "video", 4, [A, B, C])),
    apply_op((4, "video", 4, [A], 2)),
    apply_op((7, "video", 4, [A, B], 1)),
    apply_op((8, "video", 4, [A, B], 3)),
])
group_case("invalid snapshots", [
    apply_op((0, "video", 4, [A])),
    apply_op((1, "video", 0, [A])),
    apply_op((1, "text", 4, [A])),
    apply_op((1, "video", 1, [A, B])),
    apply_op((1, "video", 4, [A, A])),
    apply_op((1, "video", 4,
              [A, "2@lid;-;connected;2:0@lid=0"])),
    apply_op((1, "video", 4,
              ["2@lid;-;connected;9:0@lid=1"])),
    apply_op((1, "video", 33, [A])),
    apply_op((1, "video", 4, [A, B])),
])
group_case("hands and shares retention", [
    apply_op((1, "video", 4, [A, B, C])),
    ([f's = {P}.group_set_raised_hand(s, "55@s.whatsapp.net", true)',
      f's = {P}.group_set_raised_hand(s, "3@lid", true)',
      f's = {P}.group_set_screen_share(s, "2@lid", '
      f'{P}.screen_share_new("Started", Option.Some(7)))',
      'let r = "set"'],
     lambda m: _set_controls(m), "controls"),
    apply_op((2, "video", 4, [A, B])),
    apply_op((3, "audio", 4, [A, B])),
    ([f's = {P}.group_set_raised_hand(s, "2@lid", false)',
      'let r = "lower"'],
     lambda m: _lower_hand(m), "lower"),
])
group_case("rekey defer claim", [
    apply_op((1, "video", 4, [A, B])),
    ([f"s = {P}.group_defer_rekey(s, 3)", 'let r = "defer"'],
     lambda m: _defer(m, 3), "defer"),
    ([f"let o = {P}.group_take_deferred_rekey(s, 2)",
      "s = o.state", 'let r = "${o.taken}"'],
     lambda m: str(_take_deferred(m, 2)).lower(), "take2"),
    ([f"let o = {P}.group_claim_rekey(s, 3)",
      "s = o.state", 'let r = "${o.taken}"'],
     lambda m: str(_claim(m, 3)).lower(), "claim3"),
    ([f"let o = {P}.group_claim_rekey(s, 3)",
      "s = o.state", 'let r = "${o.taken}"'],
     lambda m: str(_claim(m, 3)).lower(), "claim3again"),
    ([f"let o = {P}.group_claim_rekey(s, 2)",
      "s = o.state", 'let r = "${o.taken}"'],
     lambda m: str(_claim(m, 2)).lower(), "claim2"),
    ([f"let o = {P}.group_claim_rekey(s, 4)",
      "s = o.state", 'let r = "${o.taken}"'],
     lambda m: str(_claim(m, 4)).lower(), "claim4"),
])


def room_op(media, enabled, admin, tx, token="tok",
            label="room"):
    tx_expr = "Option.None" if tx is None else \
        f"Option.Some({tx})"
    lines = [
        f"let room = {P}.WaitingRoom {{ call_id: \"C1\", "
        f"call_creator: \"1@lid\", link_token: {qs(token)}, "
        f"media: {qs(media)}, enabled: {bs(enabled)}, "
        f"is_admin: {bs(admin)}, transaction_id: {tx_expr}, "
        f"users: [] }}",
        f"let o = {P}.group_apply_waiting_room(s, room)",
        "s = o.state",
        f"let r = {P}.GroupStateApply.code(o.result)"]

    def fn(m):
        room = {"media": media, "enabled": enabled,
                "admin": admin, "tx": tx, "token": token}
        if m.room is not None and (
                m.room["token"] != token
                or m.room["media"] != media):
            return "IdentityMismatch"
        if m.room_tx is not None and tx is not None \
                and tx <= m.room_tx:
            return "Stale"
        if tx is not None:
            m.room_tx = tx if m.room_tx is None else \
                max(m.room_tx, tx)
        m.room = room
        return "Applied"
    return lines, fn, label


def _room_enable(m):
    if m.room is None:
        return False
    m.room["enabled"] = True
    return True



group_case("waiting room ordering", [
    room_op("video", True, True, 2),
    room_op("video", False, True, 2),
    room_op("video", False, False, 3),
    room_op("audio", True, True, 4),
    room_op("video", True, True, None, token="other"),
    ([f"let o = {P}.group_set_waiting_room_enabled(s, true)",
      "s = o.state", 'let r = "${o.ok}"'],
     lambda m: str(_room_enable(m)).lower(), "enable"),
])


# Snapshot validation and relay usability as exprs
for specs, partial in [
        ([A, B], False), ([A, B], True),
        (["1@lid;-;-;1:0@lid=0"], False),
        ([A, C_OUT], False)]:
    snap = make_snap(1, "video", 4, specs)
    add("valid_snapshot", "valid group snapshot",
        f'"${{{P}.valid_group_snapshot('
        f'{snap_expr(1, "video", 4, specs)}, {bs(partial)})}}"',
        str(valid_snapshot(snap, partial)).lower())
for ip in ["10.0.0.1", "999.0.0.1", "10.0.0", "a.b.c.d",
           "1.2.3.4.5"]:
    parts = ip.split(".")
    want = len(parts) == 4 and all(
        p.isdigit() and int(p) <= 255 for p in parts)
    add("ipv4", "ipv4 valid",
        f'"${{{P}.ipv4_valid({qs(ip)})}}"', str(want).lower())
add("group_device_local", "group device is local",
    f'"${{{P}.group_device_is_local('
    f'{P}.GroupParticipant {{ jid: "2@lid", '
    f'pn: Option.Some("55@s.whatsapp.net"), '
    f'state: Option.Some("connected"), '
    f'participant_type: Option.None, error: Option.None, '
    f'devices: [] }}, {P}.group_device_new("55:2@s.whatsapp.net"), '
    f'"55:2@s.whatsapp.net")}}"', "true")
add("screen_share_wire", "screen share wire",
    f'"${{{P}.screen_share_wire("Started")}}:'
    f'${{{P}.screen_share_wire("Stopped")}}:'
    f'${{{P}.screen_share_new("Started", Option.None).version}}"',
    "1:2:2")


# --- Video negotiation transcripts ---
INACTIVE = {"Disabled", "UpgradeReject", "Stopped",
            "UpgradeRejectByTimeout", "UpgradeCancel",
            "UpgradeCancelByTimeout", "Error"}


class VideoModel:
    def __init__(self, is_video=False, is_group=False):
        state = "Enabled" if is_video else "Disabled"
        self.self_state = state
        self.peer_state = state
        self.peer_epoch = 0
        self.pending_peer = None
        self.self_epoch = 0
        self.pending_self = None
        self.is_group = is_group
        self.orientation = 0
        self.orientations = []  # [announcer, value, seq]
        self.seq = 0
        self.caps = []  # [device, bit]

    def summary(self):
        orientations = ",".join(
            f"{a}={v}@{s}" for a, v, s in self.orientations)
        caps = ",".join(f"{d}={b}" for d, b in self.caps)
        return (f"self={self.self_state} peer={self.peer_state} "
                f"pe={self.peer_epoch} "
                f"pp={self.pending_peer if self.pending_peer is not None else 'None'} "
                f"se={self.self_epoch} "
                f"sp={self.pending_self if self.pending_self is not None else 'None'} "
                f"orient={self.orientation} "
                f"peers=[{orientations}] caps=[{caps}]")

    def peer(self, state):
        if state in ("UpgradeRequest", "UpgradeRequestV2"):
            if self.peer_state in ("UpgradeRequest",
                                   "UpgradeRequestV2") \
                    and self.pending_peer is not None:
                return f"UpgradeRequested:{self.pending_peer}"
            if self.self_state in ("UpgradeRequest",
                                   "UpgradeRequestV2") \
                    and self.pending_self is not None:
                self.self_state = "Enabled"
                self.peer_state = "Enabled"
                self.pending_self = None
                self.pending_peer = None
                return "Applied:true:false:true"
            if self.self_state not in INACTIVE:
                return "Ignored"
            self.peer_state = state
            self.peer_epoch = max(1, self.peer_epoch + 1)
            self.pending_peer = self.peer_epoch
            return f"UpgradeRequested:{self.peer_epoch}"
        if state == "UpgradeAccept":
            if self.self_state in ("UpgradeRequest",
                                   "UpgradeRequestV2") \
                    and self.pending_self is not None:
                self.self_state = "Enabled"
                self.peer_state = "Enabled"
                self.pending_self = None
                return "Applied:true:false:false"
            return "Ignored"
        if state == "Enabled":
            if self.self_state in ("UpgradeRequest",
                                   "UpgradeRequestV2"):
                self.self_state = "Enabled"
                self.pending_self = None
            self.peer_state = "Enabled"
            self.pending_peer = None
            return "Applied:true:false:false"
        if state in ("UpgradeReject", "UpgradeRejectByTimeout"):
            if self.self_state in ("UpgradeRequest",
                                   "UpgradeRequestV2") \
                    and self.pending_self is not None:
                self.self_state = "Disabled"
                self.peer_state = state
                self.pending_self = None
                return "Applied:false:true:false"
            return "Ignored"
        if state in ("Disabled", "UpgradeCancel",
                     "UpgradeCancelByTimeout", "Error"):
            self.self_state = "Disabled"
            self.peer_state = state
            self.pending_self = None
            self.pending_peer = None
            return "Applied:false:true:false"
        if state == "Stopped":
            self.peer_state = "Stopped"
            self.pending_peer = None
            return "Applied:false:false:false"
        if state in ("Paused", "UnknownPeer"):
            self.peer_state = state
            return "Applied:false:false:false"
        return "Ignored"


def video_case(desc, ops, is_video=False, is_group=False):
    body = ["let t: Vec<str> = []",
            f"let n = {P}.video_negotiation_new("
            f"{bs(is_video)}, {bs(is_group)})"]
    model = VideoModel(is_video, is_group)
    transcript = []
    for lines, fn, label in ops:
        body.extend(lines)
        transcript.append(f"{label}:{fn(model)}")
        body.append(f't.push("{label}:${{r}}")')
        body.append("t.push(video_summary(n))")
        transcript.append(model.summary())
    add("video_negotiation", desc, body=body,
        transcript=transcript)


def peer_op(state):
    lines = [f"let o = {P}.apply_peer_video_state(n, {qs(state)})",
             "n = o.state",
             'let r = if o.transition == "UpgradeRequested" { '
             '"UpgradeRequested:${opt_u64(o.epoch)}" } '
             'else if o.transition == "Applied" { '
             '"Applied:${o.enable_plane}:${o.teardown_local}:'
             '${o.answer_upgrade}" } else { "Ignored" }']
    return lines, lambda m: m.peer(state), f"peer-{state}"


def local_op(fn_name, label, model_fn, extra=""):
    lines = [f"let o = {P}.{fn_name}(n{extra})",
             "n = o.state",
             'let r = "${o.ok}:${opt_u64(o.epoch)}:'
             '${opt_u64(o.previous_epoch)}:'
             '${opt_str(o.previous_state)}"']
    return lines, model_fn, label


def _begin(m):
    if m.self_state not in INACTIVE or \
            m.pending_peer is not None or \
            m.peer_state not in INACTIVE:
        return "false:None:None:None"
    m.self_state = "UpgradeRequestV2"
    m.self_epoch = max(1, m.self_epoch + 1)
    m.pending_self = m.self_epoch
    return f"true:{m.self_epoch}:None:None"


def _re_request(m):
    if m.self_state in INACTIVE or m.pending_self is None or \
            m.peer_state not in INACTIVE:
        return "false:None:None:None"
    previous = m.pending_self
    m.self_epoch = max(1, m.self_epoch + 1)
    m.pending_self = m.self_epoch
    return f"true:{m.self_epoch}:{previous}:None"


def _complete(epoch):
    def fn(m):
        if m.pending_peer != epoch or m.peer_state not in (
                "UpgradeRequest", "UpgradeRequestV2"):
            return "false:None:None:None"
        m.self_state = "Enabled"
        m.peer_state = "Enabled"
        m.pending_peer = None
        return "true:None:None:None"
    return fn


def _end(epoch):
    def fn(m):
        if m.pending_self != epoch or m.self_state not in (
                "UpgradeRequest", "UpgradeRequestV2"):
            return "false:None:None:None"
        m.self_state = "Disabled"
        m.peer_state = "Disabled"
        m.pending_self = None
        m.pending_peer = None
        return "true:None:None:None"
    return fn


def _abort(epoch):
    def fn(m):
        if m.pending_self != epoch or m.self_state not in (
                "UpgradeRequest", "UpgradeRequestV2") or \
                m.peer_state in INACTIVE:
            return "false:None:None:None"
        m.self_state = "Stopped"
        m.pending_self = None
        return "true:None:None:None"
    return fn


def _resume(m):
    if m.pending_self is not None or m.pending_peer is not None:
        return "false:None:None:None"
    resumable = m.self_state == "Stopped" or (
        m.self_state in INACTIVE and
        (m.is_group or m.peer_state not in INACTIVE))
    if not resumable:
        return "false:None:None:None"
    previous = m.self_state
    m.self_state = "Enabled"
    return f"true:None:None:{previous}"


def _stop(m):
    m.self_state = "Stopped"
    m.pending_self = None
    return "stop"


def _reset(m):
    m.self_state = "Disabled"
    m.peer_state = "Disabled"
    m.pending_self = None
    m.pending_peer = None
    return "reset"



video_case("peer upgrade request and complete", [
    peer_op("UpgradeRequestV2"),
    peer_op("UpgradeRequest"),
    local_op("complete_peer_video_request", "complete",
             _complete(1), ", 1"),
    peer_op("Stopped"),
    peer_op("Paused"),
    peer_op("Unknown"),
])
video_case("local upgrade accept", [
    local_op("begin_local_video_request", "begin", _begin),
    local_op("begin_local_video_request", "begin2", _begin),
    peer_op("UpgradeAccept"),
    peer_op("Disabled"),
])
video_case("simultaneous upgrade", [
    local_op("begin_local_video_request", "begin", _begin),
    peer_op("UpgradeRequestV2"),
])
video_case("local upgrade reject and timeout", [
    local_op("begin_local_video_request", "begin", _begin),
    peer_op("UpgradeReject"),
    local_op("begin_local_video_request", "begin2", _begin),
    local_op("re_request_local_video", "re", _re_request),
    local_op("end_local_video_request", "end-old", _end(1),
             ", 1"),
    local_op("end_local_video_request", "end", _end(2), ", 2"),
])
video_case("peer enabled during request", [
    local_op("begin_local_video_request", "begin", _begin),
    peer_op("Enabled"),
    peer_op("UpgradeRequestV2"),
    peer_op("Error"),
])
video_case("resume stopped direction", [
    peer_op("Enabled"),
    ([f"n = {P}.stop_local_video(n)", 'let r = "stop"'],
     lambda m: _stop(m), "stop"),
    local_op("resume_local_video", "resume", _resume),
    ([f"n = {P}.reset_video(n)", 'let r = "reset"'],
     lambda m: _reset(m), "reset"),
    local_op("resume_local_video", "resume2", _resume),
], is_video=True)
video_case("group resume without peer", [
    local_op("resume_local_video", "resume", _resume),
], is_group=True)
video_case("abort against active peer", [
    peer_op("Enabled"),
    local_op("begin_local_video_request", "begin", _begin),
], is_video=False)


# Orientation and capability retention
def orient_op(announcer, value):
    lines = [f"let o = {P}.retain_peer_orientation(n, "
             f"{qs(announcer)}, {value})",
             "n = o.state", 'let r = "${o.ok}"']

    def fn(m):
        if value > 3:
            return "false"
        m.seq += 1
        for entry in m.orientations:
            if entry[0] == announcer:
                entry[1] = value
                entry[2] = m.seq
                return "true"
        m.orientations.append([announcer, value, m.seq])
        return "true"
    return lines, fn, "orient"


def cap_op(device, bit):
    lines = [f"n = {P}.note_peer_capability(n, {qs(device)}, "
             f"{qs(bit)})",
             f'let r = {P}.resolve_peer_capability(n, '
             f'{qs(device)}, "Unknown")']

    def fn(m):
        if bit != "Unknown":
            for entry in m.caps:
                if entry[0] == device:
                    entry[1] = bit
                    break
            else:
                if len(m.caps) < 8:
                    m.caps.append([device, bit])
        for d, b in m.caps:
            if d == device:
                return b
        return "Unknown"
    return lines, fn, "cap"


def _set_orient(m, value):
    if value > 3:
        return "false"
    m.orientation = value
    return "true"



video_case("orientation retention", [
    orient_op("2@lid", 1),
    orient_op("3@lid", 2),
    orient_op("2@lid", 3),
    orient_op("2@lid", 4),
    ([f"let o = {P}.set_local_video_orientation(n, 2)",
      "n = o.state", 'let r = "${o.ok}"'],
     lambda m: _set_orient(m, 2), "local-orient"),
    ([f"let o = {P}.set_local_video_orientation(n, 4)",
      "n = o.state", 'let r = "${o.ok}"'],
     lambda m: _set_orient(m, 4), "local-orient-bad"),
])
video_case("capability retention", [
    cap_op("2:0@lid", "Set"),
    cap_op("2:0@lid", "Unknown"),
    cap_op("2:0@lid", "Clear"),
    cap_op("2:1@lid", "Set"),
] + [cap_op(f"9:{i}@lid", "Set") for i in range(8)])


for fmt, bit in itertools.product(FORMATS,
                                  ["Set", "Clear", "Unknown"]):
    local = FORMATS[fmt][2] == "Mlow"
    effective = local and bit != "Clear"
    want = "None" if effective == local else (
        "Mlow" if effective else "Opus")
    add("peer_codec_gate", "peer selected audio codec",
        f'match {P}.peer_selected_audio_codec({fmt_expr(fmt)}, '
        f'{qs(bit)}) {{ Option.Some(c) => '
        f'{P}.audio_codec_code(c), Option.None => "None" }}',
        want)
for is_group in [False, True]:
    add("orientation_control", "peer orientation control",
        f"{P}.peer_orientation_control({bs(is_group)}, "
        f"\"2@lid\", 3)",
        "SetParticipantOrientation:2@lid:3" if is_group
        else "SetOrientation:3")


# --- Pending control transcripts ---

class PendingModel:
    def __init__(self):
        self.items = []  # dicts
        self.sweep = False

    def summary(self):
        items = ",".join(
            f"{i['kind']}:{i['call']}:{i['stanza']}@{i['exp']}"
            for i in self.items)
        return (f"items=[{items}] "
                f"sweep={str(self.sweep).lower()}")

    def expire(self, now):
        kept, discarded = [], []
        for item in self.items:
            if item["exp"] > now:
                kept.append(item)
            elif item["kind"] == "EncRekey":
                discarded.append(item)
        self.items = kept
        return discarded

    def buffer(self, control, now, active):
        if control["kind"] not in ("GroupUpdate", "EncRekey"):
            return False, []
        if control["call"] == "" or \
                non_ad(control["sender"]) != \
                non_ad(control["creator"]):
            return False, []
        discarded = self.expire(now)
        if active:
            return False, discarded
        if control["stanza"] and any(
                i["stanza"] == control["stanza"] and
                i["call"] == control["call"] and
                non_ad(i["creator"]) == non_ad(control["creator"])
                for i in self.items):
            return True, discarded
        if control["bytes"] > 1048576:
            return False, discarded
        matching = [i for i in self.items
                    if i["call"] == control["call"] and
                    non_ad(i["creator"]) ==
                    non_ad(control["creator"])]
        total = sum(i["bytes"] for i in self.items)
        if len(self.items) - len(matching) >= 64 or \
                total - sum(i["bytes"] for i in matching) + \
                control["bytes"] > 1048576:
            return False, discarded
        while len(self.items) >= 64 or \
                total + control["bytes"] > 1048576:
            for i, item in enumerate(self.items):
                if item in matching:
                    evicted = self.items.pop(i)
                    total -= evicted["bytes"]
                    if evicted["kind"] == "EncRekey":
                        discarded.append(evicted)
                    break
            else:
                break
        queued = dict(control)
        queued["exp"] = now + 10000
        self.items.append(queued)
        return True, discarded


def pending_expr(c):
    return (f"{P}.PendingControl {{ kind: {qs(c['kind'])}, "
            f"call_id: {qs(c['call'])}, "
            f"call_creator: {qs(c['creator'])}, "
            f"stanza_id: {qs(c['stanza'])}, "
            f"sender: {qs(c['sender'])}, "
            f"retained_bytes: {c['bytes']}, "
            f"expires_at_ms: 0 }}")


def ctl(kind, call="C1", creator="1@lid", stanza="s1",
        sender="1@lid", nbytes=100):
    return {"kind": kind, "call": call, "creator": creator,
            "stanza": stanza, "sender": sender,
            "bytes": nbytes, "exp": 0}


def pending_case(desc, ops):
    body = ["let t: Vec<str> = []",
            f"let b = {P}.pending_buffer_new()"]
    model = PendingModel()
    transcript = []
    for lines, fn, label in ops:
        body.extend(lines)
        transcript.append(f"{label}:{fn(model)}")
        body.append(f't.push("{label}:${{r}}")')
        body.append("t.push(pending_summary(b))")
        transcript.append(model.summary())
    add("pending_control", desc, body=body,
        transcript=transcript)


def buffer_op(control, now, active=False, label="buffer"):
    lines = [f"let o = {P}.buffer_initial_group_control(b, "
             f"{pending_expr(control)}, {now}, {bs(active)})",
             "b = o.buffer",
             'let r = "${o.ok}:[${pending_items(o.discarded_rekeys)}]"']

    def fn(m):
        ok, discarded = m.buffer(control, now, active)
        names = ",".join(
            f"{d['kind']}:{d['call']}:{d['stanza']}"
            for d in discarded)
        return f"{str(ok).lower()}:[{names}]"
    return lines, fn, label


def take_op(call, creator, now, label="take"):
    lines = [f"let o = {P}.take_initial_group_controls(b, "
             f"{qs(call)}, {qs(creator)}, {now})",
             "b = o.buffer",
             "let saved_taken = o.taken.clone()",
             'let r = "[${pending_items(o.taken)}]:'
             '[${pending_items(o.discarded_rekeys)}]"']

    def fn(m):
        discarded = m.expire(now)
        taken = [i for i in m.items
                 if i["call"] == call and
                 non_ad(i["creator"]) == non_ad(creator)]
        m.items = [i for i in m.items if i not in taken]
        fmt = lambda items: ",".join(
            f"{d['kind']}:{d['call']}:{d['stanza']}"
            for d in items)
        return f"[{fmt(taken)}]:[{fmt(discarded)}]"
    return lines, fn, label


def _restore(m):
    # The taken controls were C1 s1/s2 expiring at 10000; the
    # newer s9 expires at 10200. Restore puts taken first.
    taken = [
        {"kind": "GroupUpdate", "call": "C1",
         "creator": "1@lid", "stanza": "s1", "sender": "1@lid",
         "bytes": 100, "exp": 10000},
        {"kind": "EncRekey", "call": "C1", "creator": "1@lid",
         "stanza": "s2", "sender": "1@lid", "bytes": 100,
         "exp": 10000}]
    m.items = taken + m.items
    return "restored"


def _sweep(m):
    if m.sweep:
        return "false"
    m.sweep = True
    return "true"



pending_case("buffer dedupe and take", [
    buffer_op(ctl("GroupUpdate"), 1000),
    buffer_op(ctl("GroupUpdate"), 2000, label="dupe"),
    buffer_op(ctl("EncRekey", stanza="s2"), 2000,
              label="rekey"),
    buffer_op(ctl("Offer", stanza="s3"), 2000, label="offer"),
    buffer_op(ctl("GroupUpdate", sender="2@lid", stanza="s4"),
              2000, label="foreign"),
    buffer_op(ctl("GroupUpdate", call="", stanza="s5"), 2000,
              label="empty"),
    take_op("C1", "1@lid", 3000),
])
pending_case("expiry discards rekeys", [
    buffer_op(ctl("GroupUpdate"), 0),
    buffer_op(ctl("EncRekey", stanza="s2"), 0, label="rekey"),
    take_op("C9", "9@lid", 10000),
    buffer_op(ctl("EncRekey", stanza="s3"), 10000,
              label="rekey2"),
    ([f"let o = {P}.expire_pending_controls(b, 20001)",
      "b = o.buffer",
      'let r = "[${pending_items(o.discarded_rekeys)}]"'],
     lambda m: "[" + ",".join(
         f"{d['kind']}:{d['call']}:{d['stanza']}"
         for d in m.expire(20001)) + "]", "expire"),
])
pending_case("active call refuses buffer", [
    buffer_op(ctl("GroupUpdate"), 0, active=True),
    buffer_op(ctl("GroupUpdate", nbytes=1048577), 0,
              label="oversize"),
    buffer_op(ctl("GroupUpdate", nbytes=1048576), 0,
              label="exact"),
    buffer_op(ctl("GroupUpdate", call="C2", stanza="s2"), 0,
              label="unrelated"),
    buffer_op(ctl("EncRekey", stanza="s3", nbytes=100), 0,
              label="matching-evict"),
])
pending_case("restore order and sweep", [
    buffer_op(ctl("GroupUpdate"), 0),
    buffer_op(ctl("EncRekey", stanza="s2"), 0, label="rekey"),
    take_op("C1", "1@lid", 100),
    buffer_op(ctl("GroupUpdate", stanza="s9"), 200,
              label="newer"),
    ([f"b = {P}.restore_initial_group_controls(b, saved_taken)",
      'let r = "restored"'],
     lambda m: _restore(m), "restore"),
    ([f"let o2 = {P}.claim_initial_rekey_sweep(b)",
      "b = o2.buffer", 'let r = "${o2.ok}"'],
     lambda m: _sweep(m), "sweep"),
    ([f"let o2 = {P}.claim_initial_rekey_sweep(b)",
      "b = o2.buffer", 'let r = "${o2.ok}"'],
     lambda m: _sweep(m), "sweep2"),
])


# --- Group mailbox transcripts ---

class MailboxModel:
    def __init__(self, capacity):
        self.items = []
        self.capacity = capacity
        self.max_payload = 0

    def summary(self):
        items = ",".join(
            f"{kind}:u={update if update is not None else 'None'}"
            f":e={epoch if epoch is not None else 'None'}"
            for kind, update, epoch, _ in self.items)
        return f"items=[{items}] max={self.max_payload}"

    def accepts(self, entry, entry_size):
        capacity = max(1, self.capacity)
        return entry_size + entry[3] <= 1048576 // capacity

    def try_send(self, entry, entry_size=16):
        if not self.accepts(entry, entry_size) or \
                len(self.items) >= self.capacity:
            return False
        self.max_payload = max(self.max_payload, entry[3])
        self.items.append(entry)
        return True

    def force_send(self, entry, entry_size=16):
        if not self.accepts(entry, entry_size):
            return False
        latest = entry[1] if entry[0] in ("Update",
                                          "Transition") \
            else None
        command = entry
        for _ in range(64):
            self.max_payload = max(self.max_payload, command[3])
            if len(self.items) < self.capacity:
                self.items.append(command)
                return True
            if not self.items:
                return False
            evicted = self.items.pop(0)
            self.items.append(command)
            evicted_latest = latest is not None and \
                evicted[0] in ("Update", "Transition") and \
                evicted[1] == latest
            if evicted_latest:
                self.max_payload = max(self.max_payload,
                                       evicted[3])
                self.items.pop(0)
                self.items.append(evicted)
                return True
            queued_epoch = command[2] if command[0] in (
                "Transition", "RawEpoch") else None
            evicted_epoch = evicted[2] if evicted[0] in (
                "Transition", "RawEpoch") else None
            if evicted_epoch is not None and (
                    queued_epoch is None
                    or evicted_epoch > queued_epoch):
                command = evicted
            else:
                return True
        return False


def entry_expr(entry):
    kind, update, epoch, heap = entry
    u = "Option.None" if update is None else \
        f"Option.Some({update})"
    e = "Option.None" if epoch is None else \
        f"Option.Some({epoch})"
    return (f"{P}.GroupControlEntry {{ kind: {qs(kind)}, "
            f"update_transaction: {u}, epoch_transaction: {e}, "
            f"heap_bytes: {heap}, emoji: \"\" }}")


def mailbox_case(desc, capacity, ops):
    body = ["let t: Vec<str> = []",
            f"let m = {P}.group_mailbox_new({capacity})"]
    model = MailboxModel(capacity)
    transcript = []
    for lines, fn, label in ops:
        body.extend(lines)
        transcript.append(f"{label}:{fn(model)}")
        body.append(f't.push("{label}:${{r}}")')
        body.append("t.push(mailbox_summary(m))")
        transcript.append(model.summary())
    add("group_mailbox", desc, body=body, transcript=transcript)


def send_op(entry, force=False, label="send"):
    fn_name = "group_mailbox_force_send" if force else \
        "group_mailbox_try_send"
    lines = [f"let o = {P}.{fn_name}(m, {entry_expr(entry)}, 16)",
             "m = o.mailbox", 'let r = "${o.ok}"']
    return lines, lambda m: str(
        m.force_send(entry) if force
        else m.try_send(entry)).lower(), label


mailbox_case("mailbox try send bounds", 2, [
    send_op(("Update", 1, None, 10)),
    send_op(("RawEpoch", None, 1, 20), label="epoch"),
    send_op(("Reaction", None, None, 5), label="full"),
    send_op(("Update", 2, None, 999999), force=True,
            label="oversize"),
])
mailbox_case("force send preserves newest epoch", 2, [
    send_op(("Transition", 5, 5, 10)),
    send_op(("Update", 6, None, 10), label="roster"),
    send_op(("Reaction", None, None, 5), force=True,
            label="reaction"),
    send_op(("RawEpoch", None, 7, 10), force=True,
            label="epoch7"),
    send_op(("Update", 8, None, 10), force=True,
            label="roster8"),
])
mailbox_case("force send latest roster restored", 1, [
    send_op(("Update", 5, None, 10)),
    send_op(("Update", 5, None, 10), force=True,
            label="same-tx"),
    send_op(("RawEpoch", None, 9, 10), force=True,
            label="epoch9"),
])
for kind in ["Update", "Transition", "RawEpoch", "Reaction"]:
    entry = (kind, 3, 4, 10)
    add("group_control_kind2", "group control normalized",
        f'"${{{P}.group_control_normalized_kind('
        f'{entry_expr(entry)})}}:'
        f'${{{P}.group_control_has_paired_epoch('
        f'{entry_expr(entry)})}}:'
        f'${{opt_u64({P}.group_control_epoch_transaction('
        f'{entry_expr(entry)}))}}"',
        f"{'Update' if kind in ('Update', 'Transition') else kind}:"
        f"{str(kind == 'Transition').lower()}:"
        f"{4 if kind in ('Transition', 'RawEpoch') else 'None'}")
add("raw_epoch_debug", "raw epoch debug redacted",
    f"{P}.group_raw_epoch_debug(7)",
    "GroupRawEpoch { transaction_id: 7, raw_epoch: [redacted] }")
for urgency in ["Coalesced", "Immediate", "Other"]:
    slot = {"Coalesced": 1, "Immediate": 2}.get(urgency, 0)
    add("keyframe_slot", "peer keyframe slot",
        f'"${{{P}.peer_keyframe_slot({qs(urgency)})}}:'
        f'${{{P}.peer_keyframe_raise(1, {qs(urgency)})}}"',
        f"{slot}:{max(1, slot)}")

# --- Group control decisions ---
for has_room, admin in itertools.product([False, True],
                                         repeat=2):
    want = ("Media:call has no waiting-room state"
            if not has_room else
            "Media:waiting-room control requires an administrator"
            if not admin else "")
    add("waiting_admin", "waiting room admin guard",
        f"{P}.waiting_room_admin_error({bs(has_room)}, "
        f"{bs(admin)})", want)
for transition, room, admin, request, current in [
        (False, True, True, True, True),
        (True, False, True, True, True),
        (True, True, False, True, True),
        (True, True, True, False, True),
        (True, True, True, True, False),
        (True, True, True, True, True)]:
    want = ("Media:call is no longer active" if not transition
            else "Media:call has no waiting-room state"
            if not room else
            "Media:waiting-room control requires an administrator"
            if not admin else "RequestFailed" if not request
            else "Media:call was replaced while applying group "
                 "control" if not current else "Applied")
    add("approval_toggle", "approval toggle decision",
        f"{P}.approval_toggle_decision({bs(transition)}, "
        f"{bs(room)}, {bs(admin)}, {bs(request)}, "
        f"{bs(current)})", want)
for transition, creator, lid, send, current in [
        (False, True, True, True, True),
        (True, False, True, True, True),
        (True, True, False, True, True),
        (True, True, True, False, True),
        (True, True, True, True, False),
        (True, True, True, True, True)]:
    want = ("Media:call is no longer active" if not transition
            else "Media:call creator does not match the active "
                 "group call" if not creator else
            "Media:no own LID" if not lid else
            "SendFailed" if not send else
            "Media:call was replaced while applying group "
            "control" if not current else "Applied")
    add("raise_hand", "raise hand decision",
        f"{P}.raise_hand_decision({bs(transition)}, "
        f"{bs(creator)}, {bs(lid)}, {bs(send)}, {bs(current)})",
        want)
for started, media, snap, local in itertools.product(
        [False, True], ["audio", "video"], [False, True],
        ["Enabled", "Disabled"]):
    gate = started and (not snap or media != "video"
                        or local != "Enabled")
    want = ("Media:screen sharing requires an active local "
            "video plane" if gate
            else "AppliedRequireKeyframe")
    add("screen_share", "screen share decision",
        f"{P}.screen_share_decision(true, true, true, "
        f"{bs(started)}, {qs(media)}, {bs(snap)}, {qs(local)}, "
        f"true, true, true)", want)
for ack, send, timeout, parse in itertools.product(
        [False, True], repeat=4):
    if timeout and not ack:
        want = "ResponseTimeoutLateAck"
    elif ack:
        want = "Parsed" if parse else "Response"
    elif not send:
        want = "SendFailed"
    else:
        want = "WaitAck"
    add("service_race", "call service race decision",
        f"{P}.call_service_race_decision({bs(ack)}, {bs(send)}, "
        f"{bs(timeout)}, {bs(parse)})", want)

# Heartbeat transcript
body = ["let t: Vec<str> = []",
        f"let h = {P}.heartbeat_new()"]
transcript = []
failures, running = 0, True
for host, phase, build, send in [
        (True, "WaitingRoom", True, False),
        (True, "WaitingRoom", True, True),
        (True, "WaitingRoom", True, False),
        (True, "WaitingRoom", True, False),
        (True, "WaitingRoom", True, False),
        (True, "WaitingRoom", True, True)]:
    body.append(
        f"let o = {P}.heartbeat_tick(h, {bs(host)}, {qs(phase)}, "
        f"{bs(build)}, {bs(send)})")
    body.append("h = o.state")
    body.append(
        't.push("${o.decision}:${h.consecutive_failures}:'
        '${h.running}")')
    if not running or not host or phase != "WaitingRoom":
        running = False
        decision = "Stop"
    elif not build:
        running = False
        decision = "StopInvalid"
    elif send:
        failures = 0
        decision = "Continue"
    else:
        failures += 1
        if failures >= 3:
            running = False
            decision = "EndWaitingRoom"
        else:
            decision = "Continue"
    transcript.append(
        f"{decision}:{failures}:{str(running).lower()}")
add("heartbeat", "waiting room heartbeat", body=body,
    transcript=transcript)
add("late_ack", "late ack handover",
    f'"${{{P}.late_ack_drop({P}.late_ack_new()).handed_over}}:'
    f'${{{P}.late_ack_drop({P}.late_ack_settle('
    f'{P}.late_ack_new())).handed_over}}"', "true:false")
add("group_control_constants", "group control constants",
    f'"${{{P}.call_service_request_timeout_ms()}}:'
    f'${{{P}.waiting_room_heartbeat_interval_ms()}}:'
    f'${{{P}.waiting_room_heartbeat_max_failures()}}:'
    f'${{{P}.pending_initial_control_ttl_ms()}}:'
    f'${{{P}.max_pending_initial_controls()}}:'
    f'${{{P}.max_pending_initial_control_bytes()}}:'
    f'${{{P}.max_group_control_queue_bytes()}}"',
    "10000:10000:3:10000:64:1048576:1048576")

# Host effect transcript
body = [
    "let t: Vec<str> = []",
    f'let cell = {P}.call_host_memory('
    f'Option.Some("1@lid"), Option.None)',
    "defer std.sync.Shared.release_mutex(move cell)",
    f"provide {{ {P}.CallHost.Memory(cell.share()) }} {{",
    f'    t.push("${{{P}.send_group_control_run("C1", '
    f'"RaiseHand", "true")?}}")',
    f'    t.push("${{{P}.send_group_control_run("", '
    f'"RaiseHand", "true")?}}")',
    f'    t.push("${{{P}.waiting_room_heartbeat_run("C1", '
    f'"r1")?}}")',
    "}",
    f"t.push(join_strs({P}.call_host_sent(cell)))",
]
add("host_effect", "call host effect", body=body,
    transcript=["true", "false", "true",
                "C1:RaiseHand:true,C1:WaitingRoomHeartbeat:"])



def main() -> int:
    checks_path = CONTRACT / "checks.json"
    data = json.loads(checks_path.read_text())
    existing = data["checks"]
    # Append-only: keep every earlier check, drop any prior
    # 11c tail so resealing is idempotent.
    base = [c for c in existing
            if int(c["id"].split("-")[1]) <= 989]
    assert len(base) == 989, len(base)
    cases = []
    for i, case in enumerate(CASES):
        case = dict(case)
        case["id"] = f"P11-{990 + i:04d}"
        cases.append(case)
    fixture = {"contract": "parcel11", "slice": "11c",
               "oracle_commit": PIN, "blood": "0.0.22",
               "cases": cases}
    (CONTRACT / "fixtures" / "voip11c.json").write_text(
        json.dumps(fixture, indent=1, sort_keys=True) + "\n")
    checks = base + [{"id": c["id"], "kind": c["kind"],
                      "desc": c["desc"]} for c in cases]
    data.update({"slice": "11a+11b+11c", "count": len(checks),
                 "total": len(checks), "checks": checks})
    checks_path.write_text(
        json.dumps(data, indent=1, sort_keys=True) + "\n")
    lines = ["# Parcel 11 slices 11a+11b+11c sealed checks", "",
             f"{len(checks)} checks (445 in 11a, 544 in 11b, "
             f"{len(cases)} in 11c).", ""]
    for c in checks:
        lines.append(f"- {c['id']} {c['kind']}: {c['desc']}")
    lines.append("")
    (CONTRACT / "checks.md").write_text("\n".join(lines))
    # Manifest over every contract file except the manifests.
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
                "slice": "11a+11b+11c"}
    manifest_path = CONTRACT / "MANIFEST.json"
    manifest_path.write_text(
        json.dumps(manifest, indent=1, sort_keys=True) + "\n")
    companion = {f["path"]: f["sha256"] for f in files}
    companion["MANIFEST.json"] = hashlib.sha256(
        manifest_path.read_bytes()).hexdigest()
    (CONTRACT / "MANIFEST.sha256").write_text(
        "".join(f"{digest}  {rel}\n"
                for rel, digest in sorted(companion.items())))
    print(f"sealed {len(cases)} new checks, "
          f"{len(checks)} total, {len(files)} manifest entries")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
