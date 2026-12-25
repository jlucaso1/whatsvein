#!/usr/bin/env python3
"""Engine and driver models for the parcel 11 slice 11b seal."""

import itertools

from seal_11b_models import NEVER, add

# --- Engine setup ---


def relay_setup(inp):
    warp = inp["warp"] if inp["warp"] is not None else 4
    error = None
    if not inp["endpoint"] or (inp["group"] and not inp["port"]):
        error = "NoRelayEndpoint"
    elif not inp["ipv4"]:
        error = "NoRelayIpv4"
    elif not inp["token"]:
        error = "NoRelayToken"
    elif not inp["integrity"]:
        error = "NoIntegrityKey"
    elif warp < 1 or warp > 20:
        error = "BadWarpMiTagLen"
    return error, warp, not inp["group"]


for group, endpoint, ipv4, port, token, integrity, warp in [
        (False, True, True, True, True, True, None),
        (False, False, True, True, True, True, None),
        (False, True, False, True, True, True, 4),
        (False, True, True, True, False, True, 4),
        (False, True, True, True, True, False, 4),
        (False, True, True, True, True, True, 0),
        (False, True, True, True, True, True, 1),
        (False, True, True, True, True, True, 20),
        (False, True, True, True, True, True, 21),
        (True, True, True, False, True, True, None),
        (True, True, True, True, True, True, 7),
        (True, False, False, False, False, False, 99)]:
    inp = {"group": group, "endpoint": endpoint, "ipv4": ipv4,
           "port": port, "token": token, "integrity": integrity,
           "warp": warp}
    error, warp_out, sframe = relay_setup(inp)
    add("relay_setup", f"relay setup group={group}", input=inp,
        error=error, warp=warp_out, sframe=sframe)


def engine_config(inp):
    if inp["media"] and not inp["valid"]:
        return "BadAudioFormat"
    if inp["media"] and inp["pcm"] and not inp["mlow_pair"] \
            and not inp["opus_pair"]:
        return "UnsupportedPcmAudio"
    if inp["media"] and inp["pcm"] and inp["codec_mlow"] \
            and not inp["mlow_avail"]:
        return "MlowUnavailable"
    if not inp["endpoint"]:
        return "BadEndpoint"
    if inp["media"] and inp["key_len"] < 32:
        return "BadCallKey"
    if inp["media"] and not inp["payload_ok"]:
        return "BadAudioFormat"
    return None


BASE_CFG = {"media": True, "valid": True, "pcm": True,
            "mlow_pair": True, "opus_pair": False,
            "codec_mlow": True, "mlow_avail": True,
            "endpoint": True, "key_len": 32,
            "payload_ok": True, "video": False}
CFG_VARIANTS = [
    {}, {"valid": False}, {"mlow_pair": False},
    {"mlow_pair": False, "opus_pair": True,
     "codec_mlow": False},
    {"mlow_avail": False}, {"endpoint": False},
    {"key_len": 31}, {"key_len": 0}, {"payload_ok": False},
    {"media": False, "valid": False, "endpoint": False},
    {"media": False, "key_len": 0},
    {"pcm": False, "mlow_pair": False},
    {"video": True, "key_len": 32},
    {"valid": False, "endpoint": False},
]
for variant in CFG_VARIANTS:
    inp = {**BASE_CFG, **variant}
    add("engine_config", f"engine config {variant}", input=inp,
        error=engine_config(inp))

for tokens, index in [([[1, 2], [3]], 0), ([[1, 2], [3]], 1),
                      ([[1, 2]], 5), ([], 0), ([[], [9]], 0),
                      ([[], [9]], 1)]:
    expected = tokens[index] if index < len(tokens) else []
    add("auth_token", f"auth token {index}", tokens=tokens,
        index=index, expected=expected)

for start, n in [(0, 1), (0, 3), (0, 10), (254, 2),
                 (65535, 2), (2**64 - 2, 1)]:
    ids = []
    for counter in range(start + 1, start + n + 1):
        ids.append(
            list((counter % 2**64).to_bytes(8, "big")) + [0] * 4)
    add("tx_ids", f"tx ids from {start}", start=start,
        count=n, expected=ids)

for deadline, now, interval in [
        (1000, 1000, 1000), (1000, 999, 1000),
        (1000, 2500, 1000), (20, 100, 20), (1500, 1500, 1500),
        (0, 0, 20)]:
    stepped = deadline + interval
    expected = now + interval if stepped <= now else stepped
    add("next_tick", f"next tick {deadline} {now}",
        deadline=deadline, now=now, interval=interval,
        expected=expected)

for samples in [0, 959, 960, 961, 1920]:
    add("mic_frame", f"mic {samples}", samples=samples,
        expected=samples == 960)


def playout_bounds(packet):
    target = max(1920, packet * 2)
    return target, max(6400, target + 4480)


for packet in [0, 320, 960, 1920, 3840]:
    target, cap = playout_bounds(packet)
    add("playout_bounds", f"bounds {packet}", packet=packet,
        target=target, cap=cap)
for current, packet, queued in [
        (6400, 960, 0), (6400, 1920, 9000),
        (8320, 960, 9000), (8320, 960, 6400),
        (7000, 960, 9000), (6400, 0, 9000)]:
    want = playout_bounds(packet)[1]
    if want >= current or queued <= want:
        expected = want
    else:
        expected = max(current - max(packet, 1), want)
    add("playout_cap", f"cap {current} {packet} {queued}",
        current=current, packet=packet, queued=queued,
        expected=expected)


def drain(state):
    queued, priming, ticks, packet, cap = state
    trimmed = 0
    if queued > cap:
        trimmed = queued - cap
        queued = cap
    if priming:
        target = playout_bounds(packet)[0]
        if queued >= target or (ticks >= 10 and queued > 0):
            priming, ticks = False, 0
        else:
            ticks = 0 if queued == 0 else ticks + 1
            return (queued, priming, ticks), 0, 320, trimmed
    take = min(queued, 320)
    queued -= take
    if take < 320:
        priming, ticks = True, 0
    return (queued, priming, ticks), take, 320 - take, trimmed


for state in [(0, True, 5, 960, 6400), (960, True, 0, 960, 6400),
              (960, True, 10, 960, 6400),
              (1920, True, 0, 960, 6400),
              (7000, False, 0, 960, 6400),
              (100, False, 0, 960, 6400),
              (320, False, 0, 960, 6400),
              (3840, True, 0, 1920, 8320)]:
    (queued, priming, ticks), drained, silence, trimmed = \
        drain(state)
    add("playout_drain", f"drain {state}", state=list(state),
        queued=queued, priming=priming, ticks=ticks,
        drained=drained, silence=silence, trimmed=trimmed)

# --- Engine core scenarios ---


class Engine:
    def __init__(self, direction, media, pcm, group, video):
        self.direction = direction
        self.media, self.pcm, self.group = media, pcm, group
        self.started = self.terminated = False
        self.allocated = self.pending = False
        self.keepalive = self.allocate_dl = 0
        self.rtcp = self.playout = NEVER
        self.answered = self.keys = self.notified = False
        self.outbox = []
        self.video_active = media and video
        self.gated = False
        self.kf_required = media and video
        self.kf_announced = False
        self.asked_stream = None
        self.asked_at = 0
        self.pending_kf = None
        self.announce()

    def announce(self):
        if (self.media and self.kf_required
                and not self.kf_announced and self.video_active
                and not self.gated):
            self.kf_announced = True
            self.outbox.append("Event:VideoKeyframeNeeded")

    def maybe_connected(self):
        if (not self.notified and not self.terminated
                and self.allocated and self.media
                and not self.group
                and (self.direction == "Incoming"
                     or (self.answered and self.keys))):
            self.notified = True
            self.outbox.append("Event:MediaConnected")

    def summary(self):
        return (f"started={self.started} term={self.terminated} "
                f"alloc={self.allocated} pending={self.pending} "
                f"notified={self.notified} "
                f"outbox[{','.join(self.outbox)}]")


def engine_scenario(init, ops):
    e = Engine(*init)
    transcript = []
    for op in ops:
        name = op[0]
        if name == "start":
            if not e.started:
                e.started = True
                e.outbox.append("Transmit:Allocate")
                e.keepalive = op[1] + 1000
                e.pending = True
                e.allocate_dl = op[1] + 10000
                if e.media and e.pcm:
                    e.playout = op[1] + 20
            transcript.append("start")
        elif name == "alloc_ok":
            e.allocated, e.pending = True, False
            e.allocate_dl = NEVER
            if e.media:
                e.rtcp = op[1] + 1500
            e.outbox.append("Event:RelayAllocated")
            e.maybe_connected()
            transcript.append("alloc_ok")
        elif name == "alloc_fail":
            e.terminated, e.pending, e.allocated = True, False, False
            e.outbox.append(f"Event:RelayAllocateFailed:{op[1]}")
            transcript.append("alloc_fail")
        elif name == "timeout":
            now = op[1]
            if not e.terminated:
                if (e.pending and e.started
                        and e.allocate_dl != NEVER
                        and now >= e.allocate_dl):
                    e.allocate_dl = NEVER
                    e.pending = e.allocated = False
                    e.terminated = True
                    e.outbox.append("Event:RelayAllocateTimedOut")
                else:
                    if e.started and now >= e.keepalive:
                        e.outbox += ["Transmit:Allocate",
                                     "Transmit:Ping"]
                        stepped = e.keepalive + 1000
                        e.keepalive = (now + 1000
                                       if stepped <= now
                                       else stepped)
                    if (e.started and e.media and e.pcm
                            and now >= e.playout):
                        e.outbox.append("Playout")
                        stepped = e.playout + 20
                        e.playout = (now + 20 if stepped <= now
                                     else stepped)
                    if (e.started and e.allocated and e.media
                            and now >= e.rtcp):
                        e.outbox.append("Transmit:Rtcp")
                        stepped = e.rtcp + 1500
                        e.rtcp = (now + 1500 if stepped <= now
                                  else stepped)
            transcript.append("timeout")
        elif name == "poll_timeout":
            if not e.started or e.terminated:
                value = None
            else:
                value = e.keepalive
                if e.pending and e.allocate_dl != NEVER:
                    value = min(value, e.allocate_dl)
                if e.media:
                    value = min(value, e.playout, e.rtcp)
                    if e.pending_kf is not None and not e.group \
                            and e.video_active:
                        value = min(value, e.pending_kf)
            transcript.append(f"poll_timeout:{value}")
        elif name == "poll_output":
            if e.outbox:
                transcript.append(f"poll_output:{e.outbox.pop(0)}")
            else:
                if not e.started or e.terminated:
                    deadline = NEVER
                else:
                    deadline = e.keepalive
                    if e.pending and e.allocate_dl != NEVER:
                        deadline = min(deadline, e.allocate_dl)
                    if e.media:
                        deadline = min(deadline, e.playout, e.rtcp)
                transcript.append(f"poll_output:Timeout:{deadline}")
        elif name == "peer_answered":
            e.answered = True
            e.maybe_connected()
            transcript.append("peer_answered")
        elif name == "rekey":
            if not e.media:
                ok = True
            elif not op[1]:
                ok = False
            else:
                e.keys = True
                e.pending_kf = None
                e.maybe_connected()
                ok = True
            transcript.append(f"rekey:{ok}")
        elif name == "accept_answer":
            if not e.media:
                ok = True
            elif not op[2]:
                ok = False
            else:
                e.keys = True
                e.pending_kf = None
                ok = True
            if ok:
                e.answered = True
                e.maybe_connected()
            transcript.append(f"accept_answer:{ok}")
        elif name == "reconnect":
            if e.started and e.pending and e.allocate_dl == NEVER:
                e.allocate_dl = op[1] + 10000
            transcript.append("reconnect")
        elif name == "enable_video":
            gated, key_ok = op[1], op[2]
            if not e.media:
                ok = False
            elif e.video_active or e.kf_required:
                needs = (not e.video_active) or (e.gated
                                                 and not gated)
                e.video_active, e.gated = True, gated
                if needs:
                    e.kf_required, e.kf_announced = True, False
                e.announce()
                ok = True
            elif not key_ok:
                ok = False
            else:
                e.video_active, e.gated = True, gated
                e.kf_required, e.kf_announced = True, False
                e.announce()
                ok = True
            transcript.append(f"enable_video:{ok}")
        elif name == "gate_video":
            if e.media and e.video_active:
                e.gated = True
            transcript.append("gate_video")
        elif name == "disable_video":
            if e.media:
                e.video_active = False
            transcript.append("disable_video")
        elif name == "require_kf":
            if e.media and e.video_active:
                e.kf_required, e.kf_announced = True, False
            e.announce()
            transcript.append("require_kf")
        elif name == "request_kf":
            now, urgency, stream, pli = op[1], op[2], op[3], op[4]
            sent = False
            if not (e.terminated or e.group or not e.media
                    or not e.video_active or stream is None):
                interval = 1000 if urgency == "Coalesced" else 200
                if (e.asked_stream == stream
                        and now - e.asked_at < interval):
                    if urgency == "Coalesced":
                        e.pending_kf = e.asked_at + interval
                elif pli:
                    e.asked_stream, e.asked_at = stream, now
                    e.pending_kf = None
                    e.outbox.append("Transmit:Pli")
                    sent = True
            transcript.append(f"request_kf:{sent}")
        elif name == "input":
            kind, samples = op[1], op[2]
            if not e.terminated:
                if kind == "MicFrame" and samples == 960:
                    e.outbox.append("Transmit:Audio")
                elif kind == "VideoFrame" and e.media \
                        and e.video_active and not e.gated:
                    e.outbox.append("Transmit:Video")
            transcript.append("input")
    return transcript, e.summary()


ENGINE_SCENARIOS = [
    (["Outgoing", True, True, False, False],
     [["poll_timeout"], ["start", 100], ["poll_timeout"],
      ["start", 200], ["timeout", 120], ["poll_timeout"],
      ["alloc_ok", 300], ["accept_answer", 400, True],
      ["poll_output"], ["poll_output"], ["poll_output"],
      ["poll_output"]]),
    (["Incoming", True, True, False, False],
     [["start", 0], ["alloc_ok", 50], ["timeout", 1000],
      ["timeout", 2600]]),
    (["Outgoing", False, False, False, False],
     [["start", 0], ["timeout", 9999], ["timeout", 10000],
      ["timeout", 20000], ["poll_timeout"],
      ["input", "MicFrame", 960]]),
    (["Outgoing", True, True, False, False],
     [["start", 0], ["peer_answered", 10], ["alloc_ok", 20],
      ["rekey", False], ["rekey", True]]),
    (["Incoming", True, False, True, True],
     [["start", 0], ["alloc_ok", 10]]),
    (["Outgoing", True, True, False, True],
     [["enable_video", False, True], ["gate_video"],
      ["input", "VideoFrame", 0], ["enable_video", False, True],
      ["disable_video"], ["enable_video", True, True],
      ["require_kf"]]),
    (["Outgoing", True, False, False, True],
     [["start", 0], ["request_kf", 100, "Coalesced", 7, True],
      ["request_kf", 500, "Coalesced", 7, True],
      ["poll_timeout"],
      ["request_kf", 600, "Immediate", 7, True],
      ["request_kf", 700, "Immediate", 8, True],
      ["request_kf", 800, "Coalesced", None, True]]),
    (["Outgoing", True, True, False, False],
     [["start", 0], ["reconnect", 5000], ["timeout", 10000]]),
    (["Incoming", False, False, False, False],
     [["rekey", False], ["accept_answer", 0, False],
      ["alloc_fail", 403], ["start", 0], ["timeout", 99999]]),
]
for i, (init, ops) in enumerate(ENGINE_SCENARIOS):
    transcript, summary = engine_scenario(init, ops)
    add("engine", f"engine scenario {i}", init=init, ops=ops,
        transcript=transcript, summary=summary)

# --- Driver model ---


class Driver:
    def __init__(self, batch_cap=64, byte_cap=2097152):
        self.batches = []  # [kind, sizes, started, kf, repairable]
        self.pending = []
        self.awaiting = False
        self.raised = 0
        self.batch_cap, self.byte_cap = batch_cap, byte_cap

    def raise_gate(self):
        if not self.awaiting:
            self.awaiting = True
            self.raised += 1

    def dropped(self, batch):
        return (1 if batch[0] == "Video" else 0, len(batch[1]))

    def prune(self):
        dropped = [0, 0]
        while True:
            index = next(
                (i for i, b in enumerate(self.batches)
                 if not b[2] and b[0] == "Video"), None)
            if index is None:
                return dropped, True
            if self.batches[index][3]:
                return dropped, False
            d = self.dropped(self.batches.pop(index))
            dropped[0] += d[0]
            dropped[1] += d[1]

    def shed(self):
        dropped = [0, 0]
        while (len(self.batches) > self.batch_cap
               or sum(sum(b[1]) for b in self.batches)
               > self.byte_cap):
            victim = None
            for kind in ["VideoRetransmission", "Video",
                         "Media"]:
                victim = next(
                    (i for i, b in enumerate(self.batches)
                     if not b[2] and b[0] == kind), None)
                if victim is not None:
                    break
            if victim is None:
                victim = next(
                    (i for i, b in enumerate(self.batches)
                     if not b[2]), None)
            if victim is None:
                break
            batch = self.batches.pop(victim)
            d = self.dropped(batch)
            dropped[0] += d[0]
            dropped[1] += d[1]
            if batch[0] == "Video":
                p, awaiting = self.prune()
                dropped[0] += p[0]
                dropped[1] += p[1]
                if awaiting:
                    self.raise_gate()
                else:
                    self.awaiting = False
        return dropped

    def enqueue(self, batch):
        if batch[0] == "Video" and self.awaiting:
            if not batch[3]:
                return list(self.dropped(batch))
            self.awaiting = False
        self.batches.append(batch)
        return self.shed()

    def summary(self):
        batches = ",".join(
            f"{b[0]}:{'+'.join(map(str, b[1]))}:"
            f"{int(b[2])}{int(b[3])}{int(b[4])}"
            for b in self.batches)
        return (f"batches[{batches}] pending{self.pending} "
                f"gate={self.awaiting}:{self.raised}")


def driver_scenario(caps, ops):
    d = Driver(*caps)
    transcript = []
    for op in ops:
        name = op[0]
        if name == "enqueue":
            kind, sizes, kf = op[1], op[2], op[3]
            batch = [kind, list(sizes), False, kf,
                     kind == "Video"]
            dropped = d.enqueue(batch)
            transcript.append(f"enqueue:{dropped[0]}:{dropped[1]}")
        elif name == "transmit":
            size, stun, fec, h264, marker, kf = op[1:]
            if fec:
                if d.pending:
                    d.pending.append(size)
                    dropped = [0, 0]
                elif d.batches and d.batches[-1][4]:
                    d.batches[-1][1].append(size)
                    dropped = [0, 0]
                else:
                    dropped = [0, 1]
            elif h264:
                first = not d.pending
                d.pending.append(size)
                if marker:
                    for b in d.batches:
                        b[4] = False
                    sizes, d.pending = d.pending, []
                    dropped = d.enqueue(
                        ["Video", sizes, False,
                         first and kf, True])
                else:
                    dropped = [0, 0]
            else:
                dropped = [0, 0]
                if d.pending:
                    sizes, d.pending = d.pending, []
                    f = d.enqueue(["Video", sizes, False,
                                   False, True])
                    dropped = [dropped[0] + f[0],
                               dropped[1] + f[1]]
                kind = "Control" if stun else "Media"
                f = d.enqueue([kind, [size], False, False, False])
                dropped = [dropped[0] + f[0], dropped[1] + f[1]]
            transcript.append(
                f"transmit:{dropped[0]}:{dropped[1]}")
        elif name == "pop":
            index = None
            for kind in ["Control", "Media"]:
                index = next(
                    (i for i, b in enumerate(d.batches)
                     if b[0] == kind), None)
                if index is not None:
                    break
            if index is None and op[1]:
                index = next(
                    (i for i, b in enumerate(d.batches)
                     if b[0] in ("Video",
                                 "VideoRetransmission")), None)
            if index is None:
                transcript.append("pop:None")
            else:
                batch = d.batches[index]
                batch[2] = True
                size = batch[1].pop(0)
                if not batch[1]:
                    d.batches.pop(index)
                transcript.append(f"pop:{batch[0]}:{size}")
        elif name == "purge":
            epoch, audio_only = op[1], op[2]
            dropped = [0, 0]
            if epoch or audio_only:
                kept = []
                for b in d.batches:
                    drop = (epoch and b[0] != "Control") or (
                        audio_only and b[0] in (
                            "Video", "VideoRetransmission"))
                    if drop:
                        dd = d.dropped(b)
                        dropped[0] += dd[0]
                        dropped[1] += dd[1]
                    else:
                        kept.append(b)
                d.batches = kept
                if d.pending:
                    dropped[0] += 1
                    dropped[1] += len(d.pending)
                    d.pending = []
                if dropped[0] > 0:
                    d.raise_gate()
            transcript.append(f"purge:{dropped[0]}:{dropped[1]}")
        elif name == "congestion":
            dropped = [0, 0]
            kept = []
            for b in d.batches:
                if not b[2] and b[0] in (
                        "Video", "VideoRetransmission"):
                    dd = d.dropped(b)
                    dropped[0] += dd[0]
                    dropped[1] += dd[1]
                else:
                    kept.append(b)
            d.batches = kept
            if dropped[0] > 0:
                d.raise_gate()
            transcript.append(
                f"congestion:{dropped[0]}:{dropped[1]}")
        elif name == "reconnect":
            d.batches, d.pending = [], []
            d.raise_gate()
            transcript.append("reconnect")
        elif name == "raise":
            d.raise_gate()
            transcript.append(f"raise:{d.raised}")
    return transcript, d.summary()


DRIVER_SCENARIOS = [
    ((2, 2097152),
     [["enqueue", "Control", [10], False],
      ["enqueue", "Video", [20], True],
      ["enqueue", "Media", [30], False],
      ["pop", True], ["pop", True]]),
    ((3, 100),
     [["enqueue", "Video", [60], True],
      ["enqueue", "Video", [60], False],
      ["enqueue", "Media", [10], False]]),
    ((64, 2097152),
     [["transmit", 10, False, True, False, False, False],
      ["transmit", 20, False, False, True, False, True],
      ["transmit", 5, False, True, False, False, False],
      ["transmit", 30, False, False, True, True, False],
      ["transmit", 5, False, True, False, False, False],
      ["pop", False], ["pop", True], ["pop", True],
      ["pop", True]]),
    ((64, 2097152),
     [["raise"], ["raise"],
      ["enqueue", "Video", [10], False],
      ["enqueue", "Video", [10], True],
      ["enqueue", "Video", [10], False]]),
    ((64, 2097152),
     [["enqueue", "Control", [1], False],
      ["enqueue", "Media", [2], False],
      ["enqueue", "Video", [3], True],
      ["purge", True, False]]),
    ((64, 2097152),
     [["enqueue", "Video", [3], True],
      ["enqueue", "Media", [2], False],
      ["transmit", 9, False, False, True, False, False],
      ["purge", False, True]]),
    ((64, 2097152),
     [["enqueue", "Video", [3, 4], True], ["pop", True],
      ["congestion"], ["enqueue", "Video", [5], False],
      ["reconnect"], ["enqueue", "Video", [5], True]]),
    ((2, 2097152),
     [["enqueue", "VideoRetransmission", [1], False],
      ["enqueue", "Control", [1], False],
      ["enqueue", "Media", [1], False], ["pop", True]]),
]
for i, (caps, ops) in enumerate(DRIVER_SCENARIOS):
    transcript, summary = driver_scenario(caps, ops)
    add("driver", f"driver scenario {i}", caps=list(caps),
        ops=ops, transcript=transcript, summary=summary)

for kind, epoch, audio_only in itertools.product(
        [None, "Control", "Media", "Video",
         "VideoRetransmission"], [False, True], [False, True]):
    cancel = bool(kind and ((epoch and kind != "Control")
                            or (audio_only and kind in (
                                "Video",
                                "VideoRetransmission"))))
    add("cancel_in_flight", f"cancel {kind}",
        batch_kind=kind, epoch=epoch, audio_only=audio_only,
        units=1 if cancel and kind == "Video" else 0,
        packets=1 if cancel else 0)
for is_group, removed in itertools.product([False, True],
                                           repeat=2):
    add("fatal", "fatal group error", is_group=is_group,
        removed=removed, expected=removed or not is_group)


class Pacer:
    def __init__(self):
        self.sent = []
        self.sent_bytes = 0
        self.next_us = 0

    def rate(self):
        measured = self.sent_bytes * 8000 // 1000
        return max(measured * 5 // 2, 4000000)

    def send(self, now, byte_count):
        kept = []
        for at, old in self.sent:
            if now - at >= 1000:
                self.sent_bytes -= old
            else:
                kept.append((at, old))
        self.sent = kept + [(now, byte_count)]
        self.sent_bytes += byte_count
        start = max(self.next_us, now * 1000)
        spacing = byte_count * 8000000 // self.rate()
        self.next_us = start + spacing


for sends in [[(0, 20000)], [(0, 40000), (0, 40000)],
              [(0, 100000), (500, 100000), (1500, 1000)],
              [(100, 1000), (100, 1000), (2000, 50000)]]:
    pacer = Pacer()
    steps = []
    for now, byte_count in sends:
        pacer.send(now, byte_count)
        steps.append({
            "now": now, "bytes": byte_count,
            "rate": pacer.rate(),
            "ready_at": max(pacer.next_us - 40000, 0)
            // 1000 + (1 if max(pacer.next_us - 40000, 0)
                       % 1000 else 0),
            "ready_now": now * 1000 + 40000 >= pacer.next_us,
        })
    add("pacer", f"pacer {sends}", steps=steps)

