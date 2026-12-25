"""FEC, inbound-FEC and group-audio Python models for parcel 11
slice 11a, transcribed from the oracle pin."""
from models_11a import rtp_header_len
# --- FEC -------------------------------------------------------------
MASK_WIDTHS = [15, 31, 63]
MASK_LENS = [2, 6, 14]


def fec_blocks(mask: int):
    if mask == 0:
        return None
    highest = mask.bit_length() - 1
    capacity = 0
    for i, width in enumerate(MASK_WIDTHS):
        capacity += width
        if highest < capacity:
            return i + 1
    return None


def fec_header_encode(h):
    blocks = fec_blocks(h["mask"])
    if blocks is None:
        return None
    out = bytearray()
    out.append((32 if h["padding"] else 0) | (16 if h["extension"] else 0)
               | (h["csrc_count"] & 15))
    out.append((128 if h["marker"] else 0) | (h["payload_type"] & 127))
    out += (h["length"] & 0xFFFF).to_bytes(2, "big")
    out += (h["timestamp"] & 0xFFFFFFFF).to_bytes(4, "big")
    out += bytes([1, 0, 0, 0])
    out += (h["protected_ssrc"] & 0xFFFFFFFF).to_bytes(4, "big")
    out += (h["sequence_base"] & 0xFFFF).to_bytes(2, "big")
    bits, index = [], 0
    for block in range(blocks):
        bits.append(1 if block + 1 == blocks else 0)
        for _ in range(MASK_WIDTHS[block]):
            bits.append((h["mask"] >> index) & 1)
            index += 1
    for at in range(0, len(bits), 8):
        value = 0
        for bit in bits[at:at + 8]:
            value = (value << 1) | bit
        out.append(value)
    return bytes(out)


def fec_header_parse(data: bytes):
    if len(data) < 18 or data[0] & 0xC0 or data[8] != 1:
        return None
    blocks, bits = 0, []
    while True:
        if blocks >= 3:
            return None
        start = 0 if blocks == 0 else MASK_LENS[blocks - 1]
        end = MASK_LENS[blocks]
        if len(data) < 18 + end:
            return None
        for byte in data[18 + start:18 + end]:
            bits += [(byte >> s) & 1 for s in range(7, -1, -1)]
        last = bits[len(bits) - (end - start) * 8] == 1
        blocks += 1
        if last:
            break
    mask, position, index = 0, 0, 0
    for block in range(blocks):
        position += 1
        for _ in range(MASK_WIDTHS[block]):
            if bits[position]:
                mask |= 1 << index
            position += 1
            index += 1
    if mask == 0:
        return None
    header = {
        "padding": bool(data[0] & 32), "extension": bool(data[0] & 16),
        "csrc_count": data[0] & 15, "marker": bool(data[1] & 128),
        "payload_type": data[1] & 127,
        "length": int.from_bytes(data[2:4], "big"),
        "timestamp": int.from_bytes(data[4:8], "big"),
        "protected_ssrc": int.from_bytes(data[12:16], "big"),
        "sequence_base": int.from_bytes(data[16:18], "big"),
        "mask": mask,
    }
    return header, 18 + MASK_LENS[blocks - 1]


def fec_protected(header):
    return [(header["sequence_base"] + bit) & 0xFFFF
            for bit in range(128) if (header["mask"] >> bit) & 1]


def rtp_identity(packet: bytes):
    if len(packet) < 12:
        return None
    return (int.from_bytes(packet[2:4], "big"),
            int.from_bytes(packet[8:12], "big"))


class Parity:
    def __init__(self):
        self.reset()

    def reset(self):
        self.head = bytearray(8)
        self.length = 0
        self.body = bytearray()
        self.count = 0
        self.sequence_base = 0
        self.ssrc = 0
        self.mask = 0

    def add(self, packet: bytes) -> bool:
        identity = rtp_identity(packet)
        if identity is None:
            return False
        body = packet[12:]
        if len(body) > 0xFFFF:
            return False
        if self.count == 0:
            self.sequence_base, self.ssrc = identity
        bit = (identity[0] - self.sequence_base) & 0xFFFF
        if bit >= 109:
            return False
        for i in range(8):
            self.head[i] ^= packet[i]
        self.length ^= len(body)
        if len(self.body) < len(body):
            self.body += bytes(len(body) - len(self.body))
        for i, b in enumerate(body):
            self.body[i] ^= b
        self.mask |= 1 << bit
        self.count += 1
        return True

    def take(self):
        if self.count == 0:
            return None
        header = {
            "padding": bool(self.head[0] & 32),
            "extension": bool(self.head[0] & 16),
            "csrc_count": self.head[0] & 15,
            "marker": bool(self.head[1] & 128),
            "payload_type": self.head[1] & 127,
            "length": self.length,
            "timestamp": int.from_bytes(self.head[4:8], "big"),
            "protected_ssrc": self.ssrc,
            "sequence_base": self.sequence_base,
            "mask": self.mask,
        }
        encoded = fec_header_encode(header)
        body = bytes(self.body)
        self.reset()
        return None if encoded is None else encoded + body


def encode_fec(packets):
    parity = Parity()
    for packet in packets:
        identity = rtp_identity(packet)
        if identity is None:
            return None
        if parity.count and (identity[1] != parity.ssrc or identity[0]
                             != (parity.sequence_base + parity.count)
                             & 0xFFFF):
            return None
        if not parity.add(packet):
            return None
    return parity.take()


def recover(fec_payload: bytes, received):
    parsed = fec_header_parse(fec_payload)
    if parsed is None:
        return None
    header, header_len = parsed
    parity = fec_payload[header_len:]

    def sequence_of(packet):
        identity = rtp_identity(packet)
        if identity is None or identity[1] != header["protected_ssrc"]:
            return None
        return identity[0]

    missing = [s for s in fec_protected(header)
               if all(sequence_of(p) != s for p in received)]
    if len(missing) != 1:
        return None
    lost = missing[0]
    head = bytearray([fec_payload[0] & 63, fec_payload[1], 0, 0]
                     + list(fec_payload[4:8]))
    length = header["length"]
    body = bytearray(parity)
    seen = 0
    for packet in received:
        sequence = sequence_of(packet)
        if sequence is None:
            continue
        bit = (sequence - header["sequence_base"]) & 0xFFFF
        if bit >= 109 or not (header["mask"] >> bit) & 1:
            continue
        if (seen >> bit) & 1:
            continue
        seen |= 1 << bit
        for i in range(8):
            head[i] ^= packet[i]
        tail = packet[12:]
        if len(tail) > 0xFFFF:
            return None
        length ^= len(tail)
        if len(body) < len(tail):
            return None
        for i, b in enumerate(tail):
            body[i] ^= b
    if length > len(body):
        return None
    return (bytes([0x80 | (head[0] & 63), head[1]])
            + lost.to_bytes(2, "big") + bytes(head[4:8])
            + header["protected_ssrc"].to_bytes(4, "big")
            + bytes(body[:length]))


def max_span(depth):
    return depth * ((15 - 1) // depth + 1)


class FecSender:
    def __init__(self, config):
        self.config = config
        self.fraction_lost = 0
        self.groups = []
        self.span_count = 0
        self.span_base = 0
        self.span_ssrc = 0
        self.plan = []

    def lossy(self):
        return self.fraction_lost > self.config["loss_threshold"]

    def depth(self):
        wanted = (self.config["lossy_interleave"] if self.lossy()
                  else self.config["clean_interleave"])
        return max(1, min(8, wanted))

    def span_size(self):
        wanted = (self.config["lossy_group"] if self.lossy()
                  else self.config["clean_group"])
        return min(self.depth() * max(2, min(8, wanted)),
                   max_span(self.depth()))

    def group_size(self):
        return self.span_size() // self.depth()

    def reset_span(self):
        for group in self.groups:
            group.reset()
        self.span_count = 0

    def reset(self):
        self.reset_span()
        self.plan = []

    def begin(self, packets):
        self.plan = []
        if not self.config["enabled"]:
            return
        span, depth = self.span_size(), self.depth()
        if self.span_count >= span or (self.span_count
                                       and len(self.groups) != depth):
            self.reset_span()
        total = self.span_count + packets
        if total < span:
            return
        spans = total // span
        if -(-total // spans) <= max_span(depth):
            each, extra = total // spans, total % spans
            self.plan = [each + (1 if i < extra else 0)
                         for i in range(spans)]
        else:
            self.plan = [span] * spans

    def push(self, packet):
        if not self.config["enabled"]:
            return []
        continues = self.span_count == 0 or (
            rtp_identity(packet) is not None
            and rtp_identity(packet)[1] == self.span_ssrc
            and rtp_identity(packet)[0]
            == (self.span_base + self.span_count) & 0xFFFF)
        if not continues:
            self.reset()
        if self.span_count == 0:
            identity = rtp_identity(packet)
            if identity is None:
                self.reset()
                return []
            self.span_base, self.span_ssrc = identity
            depth = self.depth()
            while len(self.groups) < depth:
                self.groups.append(Parity())
            self.groups = self.groups[:depth]
        depth = len(self.groups)
        if not self.groups[self.span_count % depth].add(packet):
            self.reset()
            return []
        self.span_count += 1
        if not self.plan and self.span_count >= self.span_size():
            self.reset_span()
            return []
        if self.plan and self.plan[0] == self.span_count:
            self.plan.pop(0)
            first = self.span_count % depth
            self.span_count = 0
            out = []
            for i in range(depth):
                taken = self.groups[(first + i) % depth].take()
                if taken is not None:
                    out.append(taken)
            return out
        return []


# --- inbound FEC -----------------------------------------------------
STATS_KEYS = ["repairs_received", "packets_recovered", "parity_matched",
              "parity_mismatched", "repairs_insufficient", "repairs_late",
              "recovered_rejected", "gaps_skipped", "packets_skipped",
              "packets_late"]


def distance(frm, to):
    diff = (to - frm) & 0xFFFF
    return diff - 65536 if diff >= 32768 else diff


class InboundFec:
    def __init__(self):
        self.expected = None
        self.held = []      # (sequence, packet, rebuilt, since)
        self.recent = []    # (sequence, packet)
        self.pending = []   # (since, payload)
        self.stats = {k: 0 for k in STATS_KEYS}

    def deadline(self):
        if not self.held:
            return None
        return min(h[3] for h in self.held) + 100

    def remember(self, sequence, packet):
        if any(s == sequence for s, _ in self.recent):
            return
        if len(self.recent) == 256:
            self.recent.pop(0)
        self.recent.append((sequence, packet))

    def drain(self, ready):
        while (self.expected is not None and self.held
               and self.held[0][0] == self.expected):
            sequence, packet, rebuilt, _ = self.held.pop(0)
            ready.append((packet, rebuilt))
            self.expected = (self.expected + 1) & 0xFFFF

    def place(self, now, sequence, packet, rebuilt, ready):
        self.remember(sequence, packet)
        if self.expected is None:
            self.expected = (sequence + 1) & 0xFFFF
            ready.append((packet, rebuilt))
            return
        ahead = distance(self.expected, sequence)
        if ahead == 0:
            ready.append((packet, rebuilt))
            self.expected = (sequence + 1) & 0xFFFF
            self.drain(ready)
        elif ahead < 0:
            self.stats["packets_late"] += 1
        elif ahead >= 1000:
            self.stats["gaps_skipped"] += 1
            self.stats["packets_skipped"] += max(
                0, ahead - len(self.held))
            ready += [(p, r) for _, p, r, _ in self.held]
            self.held = []
            ready.append((packet, rebuilt))
            self.expected = (sequence + 1) & 0xFFFF
        else:
            at = 0
            while (at < len(self.held)
                   and distance(self.expected, self.held[at][0]) < ahead):
                at += 1
            if at < len(self.held) and self.held[at][0] == sequence:
                self.stats["packets_late"] += 1
                return
            self.held.insert(at, (sequence, packet, rebuilt, now))

    def attempt(self, now, payload, first, ready):
        parsed = fec_header_parse(payload)
        if parsed is None:
            return "done"
        header, _ = parsed
        group, missing = [], []
        for sequence in fec_protected(header):
            found = [p for s, p in self.recent if s == sequence]
            if found:
                group.append(found[0])
            else:
                missing.append(sequence)

        def wanted(sequence):
            return (self.expected is not None
                    and distance(self.expected, sequence) >= 0)

        if not missing:
            if first:
                matched = bool(group) and recover(payload, group[1:]) == group[0]
                key = "parity_matched" if matched else "parity_mismatched"
                self.stats[key] += 1
            return "done"
        if len(missing) == 1:
            lost = missing[0]
            if not wanted(lost):
                self.stats["repairs_late"] += 1
                return "done"
            rebuilt = recover(payload, group)
            if rebuilt is not None and plausible(
                    rebuilt, lost, header["protected_ssrc"]):
                self.stats["packets_recovered"] += 1
                self.place(now, lost, rebuilt, True, ready)
            else:
                self.stats["recovered_rejected"] += 1
            return "done"
        if any(wanted(s) for s in missing):
            return "short"
        self.stats["repairs_late"] += 1
        return "done"

    def retry_pending(self, now, ready):
        while True:
            before = self.stats["packets_recovered"]
            index = 0
            while index < len(self.pending):
                payload = self.pending[index][1]
                if self.attempt(now, payload, False, ready) == "short":
                    index += 1
                else:
                    self.pending.pop(index)
            if self.stats["packets_recovered"] == before:
                break

    def expire(self, now, ready):
        while True:
            deadline = self.deadline()
            if deadline is None or self.expected is None or not self.held:
                break
            if now < deadline and len(self.held) <= 128:
                break
            first = self.held[0][0]
            self.stats["gaps_skipped"] += 1
            self.stats["packets_skipped"] += max(
                0, distance(self.expected, first))
            self.expected = first
            self.drain(ready)
        while self.pending and now - self.pending[0][0] >= 100:
            self.pending.pop(0)
            self.stats["repairs_insufficient"] += 1

    def poll(self, now):
        ready = []
        self.expire(now, ready)
        return ready

    def arrive(self, now, sequence, packet):
        ready = []
        self.place(now, sequence & 0xFFFF, packet, False, ready)
        self.retry_pending(now, ready)
        self.expire(now, ready)
        return ready

    def repair(self, now, ssrc, payload):
        ready = []
        parsed = fec_header_parse(payload)
        if parsed is not None and parsed[0]["protected_ssrc"] == ssrc:
            self.stats["repairs_received"] += 1
            if self.attempt(now, payload, True, ready) == "short":
                if len(self.pending) == 32:
                    self.pending.pop(0)
                    self.stats["repairs_insufficient"] += 1
                self.pending.append((now, payload))
            self.retry_pending(now, ready)
        self.expire(now, ready)
        return ready


def plausible(packet, sequence, ssrc):
    return (len(packet) > 12 and packet[0] >> 6 == 2
            and packet[1] & 127 == 97
            and int.from_bytes(packet[2:4], "big") == sequence
            and int.from_bytes(packet[8:12], "big") == ssrc
            and rtp_header_len(packet) is not None
            and rtp_header_len(packet) < len(packet))


# --- group audio -----------------------------------------------------
class Mixer:
    def __init__(self):
        self.allowed = None
        self.queues = {}  # participant -> dict, insertion ordered

    def retain(self, participants):
        self.queues = {k: v for k, v in self.queues.items()
                       if k in participants}
        self.allowed = list(participants)

    def reset(self, participant):
        self.queues.pop(participant, None)

    def push(self, participant, pcm):
        if not pcm or (self.allowed is not None
                       and participant not in self.allowed):
            return False
        queue = self.queues.setdefault(participant, {
            "samples": [], "primed": False, "priming": 0, "packet": 0})
        queue["packet"] = max(queue["packet"], len(pcm))
        queue["samples"] += list(pcm)
        capacity = max(queue["packet"] * 4, 3840)
        while len(queue["samples"]) > capacity:
            queue["samples"].pop(0)
        if len(queue["samples"]) >= max(queue["packet"] * 2, 1920):
            queue["primed"] = True
            queue["priming"] = 0
        return True

    def mix_chunk(self):
        for queue in self.queues.values():
            if not queue["primed"]:
                if not queue["samples"]:
                    queue["priming"] = 0
                else:
                    queue["priming"] += 1
                    if queue["priming"] >= 20:
                        queue["primed"] = True
                        queue["priming"] = 0
        ready = [q for q in self.queues.values()
                 if q["primed"] and q["samples"]]
        if not ready:
            return None
        mixed = [0] * 160
        for queue in ready:
            for i in range(160):
                mixed[i] += (queue["samples"].pop(0)
                             if queue["samples"] else 0)
            if not queue["samples"]:
                queue["primed"] = False
                queue["priming"] = 0
        return [max(-32768, min(32767, s)) for s in mixed]


class Framer:
    def __init__(self):
        self.samples = []

    def push(self, chunk):
        if len(chunk) != 160:
            return None
        self.samples += list(chunk)
        if len(self.samples) < 960:
            return None
        out, self.samples = self.samples, []
        return out


