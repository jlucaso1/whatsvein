"""Independent Python models for parcel 11 slice 11a, transcribed
from the oracle pin. Used only by seal_11a.py."""
import hashlib
import json
import hmac as hmac_mod
from pathlib import Path

CONTRACT = Path(__file__).resolve().parent.parent
ORACLE_PIN = "162a04aa152007cdb9f7fe817dfd8aa6381cc9d2"
SKIP_DIRS = {"__pycache__", ".work"}


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n",
                    encoding="utf-8")


def hx(data: bytes) -> str:
    return data.hex()


# --- AES-128 (FIPS-197), encrypt block only -------------------------
def _gf_mul(a: int, b: int) -> int:
    r = 0
    while b:
        if b & 1:
            r ^= a
        a = ((a << 1) ^ 0x1B) & 0xFF if a & 0x80 else a << 1
        b >>= 1
    return r


def _sbox(x: int) -> int:
    inv = 0
    if x:
        inv = 1
        base, exp = x, 254
        while exp:
            if exp & 1:
                inv = _gf_mul(inv, base)
            base = _gf_mul(base, base)
            exp >>= 1
    s = inv
    for shift in (1, 2, 3, 4):
        s ^= ((inv << shift) | (inv >> (8 - shift))) & 0xFF
    return (s ^ 0x63) & 0xFF


SBOX = [_sbox(i) for i in range(256)]
RCON = [1, 2, 4, 8, 16, 32, 64, 128, 27, 54]


def aes128_block(key: bytes, block: bytes) -> bytes:
    w = list(key) + [0] * 160
    for word in range(4, 44):
        t = w[(word - 1) * 4:word * 4]
        if word % 4 == 0:
            t = [SBOX[t[1]] ^ RCON[word // 4 - 1], SBOX[t[2]],
                 SBOX[t[3]], SBOX[t[0]]]
        for i in range(4):
            w[word * 4 + i] = w[(word - 4) * 4 + i] ^ t[i]
    state = [b ^ w[i] for i, b in enumerate(block)]
    for rnd in range(1, 11):
        state = [SBOX[b] for b in state]
        state = [state[r + 4 * ((c + r) % 4)]
                 for c in range(4) for r in range(4)]
        if rnd < 10:
            mixed = [0] * 16
            for c in range(4):
                s = state[4 * c:4 * c + 4]
                mixed[4 * c] = _gf_mul(s[0], 2) ^ _gf_mul(s[1], 3) ^ s[2] ^ s[3]
                mixed[4 * c + 1] = s[0] ^ _gf_mul(s[1], 2) ^ _gf_mul(s[2], 3) ^ s[3]
                mixed[4 * c + 2] = s[0] ^ s[1] ^ _gf_mul(s[2], 2) ^ _gf_mul(s[3], 3)
                mixed[4 * c + 3] = _gf_mul(s[0], 3) ^ s[1] ^ s[2] ^ _gf_mul(s[3], 2)
            state = mixed
        state = [b ^ w[rnd * 16 + i] for i, b in enumerate(state)]
    return bytes(state)


def aes128_ctr(key: bytes, iv: bytes, data: bytes) -> bytes:
    out = bytearray()
    counter = int.from_bytes(iv, "big")
    for off in range(0, len(data), 16):
        ks = aes128_block(key, counter.to_bytes(16, "big"))
        chunk = data[off:off + 16]
        out += bytes(a ^ b for a, b in zip(chunk, ks))
        counter = (counter + 1) & ((1 << 128) - 1)
    return bytes(out)


def hkdf_sha256(salt: bytes, ikm: bytes, info: bytes, length: int) -> bytes:
    prk = hmac_mod.new(salt, ikm, hashlib.sha256).digest()
    out, prev, i = b"", b"", 1
    while len(out) < length:
        prev = hmac_mod.new(prk, prev + info + bytes([i]),
                            hashlib.sha256).digest()
        out += prev
        i += 1
    return out[:length]


# --- demux -----------------------------------------------------------
def is_rtcp(data: bytes) -> bool:
    return len(data) >= 8 and data[0] >> 6 == 2 and 192 <= data[1] <= 223


def is_rtp2(data: bytes) -> bool:
    return len(data) >= 12 and data[0] >> 6 == 2


def classify(data: bytes) -> str:
    if len(data) < 2:
        return "Other"
    if data[0] & 0xC0 == 0:
        return "Stun"
    if is_rtcp(data):
        return "Rtcp"
    if is_rtp2(data):
        return "Rtp"
    return "Other"


def unwrap(data: bytes):
    if not data or data[0] != 9:
        return {"ok": hx(data), "forwarded": False, "header_len": 0}
    header_len = {2: 8, 4: 12, 7: 18}.get(data[1]) if len(data) > 1 else None
    if header_len is None:
        return {"error": "MalformedEnvelope"}
    payload = data[header_len:]
    if len(payload) < 12 or payload[0] >> 6 != 2:
        return {"error": "MalformedEnvelope"}
    return {"ok": hx(payload), "forwarded": True, "header_len": header_len}


def rtp_header_len(data: bytes):
    if len(data) < 12 or data[0] >> 6 != 2:
        return None
    header_len = 12 + (data[0] & 15) * 4
    if len(data) < header_len:
        return None
    if data[0] & 16:
        if len(data) < header_len + 4:
            return None
        header_len += 4 + int.from_bytes(
            data[header_len + 2:header_len + 4], "big") * 4
        if len(data) < header_len:
            return None
    return header_len


# --- opus shape ------------------------------------------------------
def decode_config(config: int):
    silk = [10000, 20000, 40000, 60000]
    celt = [2500, 5000, 10000, 20000]
    low = config & 3
    table = [
        (4, "Silk", "Narrow", silk[low]), (8, "Silk", "Medium", silk[low]),
        (12, "Silk", "Wide", silk[low]),
        (14, "Hybrid", "SuperWide", 10000 if config & 1 == 0 else 20000),
        (16, "Hybrid", "Full", 10000 if config & 1 == 0 else 20000),
        (20, "Celt", "Narrow", celt[low]), (24, "Celt", "Wide", celt[low]),
        (28, "Celt", "SuperWide", celt[low]),
        (32, "Celt", "Full", celt[low]),
    ]
    for limit, mode, bw, dur in table:
        if config < limit:
            return mode, bw, dur
    raise AssertionError


def frame_length(data: bytes, offset: int):
    if offset >= len(data):
        return None
    first = data[offset]
    if first < 252:
        return first, 1
    if offset + 1 >= len(data):
        return None
    return first + data[offset + 1] * 4, 2


def opus_shape(payload: bytes):
    if not payload:
        return None
    toc = payload[0]
    mode, bw, dur = decode_config(toc >> 3)
    rest = payload[1:]
    code = toc & 3
    if code == 0:
        frames, last = 1, len(rest)
    elif code == 1:
        if len(rest) % 2:
            return None
        frames, last = 2, len(rest) // 2
    elif code == 2:
        parsed = frame_length(payload, 1)
        if parsed is None:
            return None
        length, width = parsed
        if len(rest) < width or len(rest) - width < length:
            return None
        frames, last = 2, len(rest) - width - length
    else:
        if len(payload) < 2:
            return None
        count = payload[1]
        frames = count & 63
        if frames == 0 or frames > 48:
            return None
        offset, padding = 2, 0
        if count & 64:
            while True:
                if offset >= len(payload):
                    return None
                pad = payload[offset]
                offset += 1
                if pad == 255:
                    padding += 254
                else:
                    padding += pad
                    break
        remaining = len(payload) - offset
        if remaining < padding:
            return None
        bodies = remaining - padding
        if not count & 128:
            if bodies % frames:
                return None
            last = bodies // frames
        else:
            declared = header = 0
            at = offset
            for _ in range(1, frames):
                if at >= offset + bodies:
                    return None
                parsed = frame_length(payload, at)
                if parsed is None or at + parsed[1] > offset + bodies:
                    return None
                at += parsed[1]
                declared += parsed[0]
                header += parsed[1]
            if bodies < header + declared:
                return None
            last = bodies - header - declared
    if last > 1275 or dur * frames > 120000:
        return None
    total16 = dur * frames * 16000
    return {"mode": mode, "bandwidth": bw, "stereo": bool(toc & 4),
            "frames": frames, "duration_us": dur,
            "total_16k": total16 // 1000000 if total16 % 1000000 == 0
            else None}


# --- audio -----------------------------------------------------------
FORMATS = {
    "mlow": ("Mlow", "Mlow", 16000, 16000, 1, 960, 16000, 960, 120),
    "opus_mlow": ("Opus", "Mlow", 16000, 16000, 1, 960, 16000, 960, 120),
    "opus": ("Opus", "StandardOpus", 16000, 16000, 1, 960, 16000, 960, 120),
    "opus_rfc16": ("Opus", "StandardOpus", 16000, 16000, 1, 960, 48000,
                   2880, 111),
    "opus_rfc48": ("Opus", "StandardOpus", 16000, 48000, 1, 2880, 48000,
                   2880, 111),
}


def fmt_tuple(name):
    return list(FORMATS[name])


def sibling(fmt, codec):
    cand = FORMATS["mlow" if codec == "Mlow" else "opus"]
    same = (cand[8] == fmt[8] and cand[6] == fmt[6] and cand[7] == fmt[7]
            and cand[5] == fmt[5] and cand[3] == fmt[3]
            and cand[4] == fmt[4] and cand[2] == fmt[2])
    return list(cand) if same else None


def embedded(payload: bytes) -> bool:
    return bool(payload) and payload[0] & 0xC0 == 0xC0


def inbound_codec(fmt, pt, payload):
    if fmt[1] == "StandardOpus":
        return "Opus"
    if pt != 121 and embedded(payload):
        return "Opus"
    return "Mlow"


def is_escape(fmt, payload):
    if fmt[1] != "Mlow" or not embedded(payload):
        return False
    shape = opus_shape(payload)
    if shape is None:
        return True
    total = shape["duration_us"] * shape["frames"] * fmt[6]
    total = total // 1000000 if total % 1000000 == 0 else None
    return total != fmt[7]


def accepts_encoded(fmt, payload):
    if not payload:
        return False
    if not (fmt[0] == "Opus" and fmt[1] == "Mlow"):
        return True
    return embedded(payload) or payload == b"\x90"


def _silence(frame: bytes) -> bool:
    return frame in (b"", b"\xff\xfe")


def celt_is_silence(packet: bytes) -> bool:
    if not packet:
        return False
    code = packet[0] & 3
    if code == 0:
        return _silence(packet[1:])
    if code == 1:
        body = packet[1:]
        return (len(body) % 2 == 0 and _silence(body[:len(body) // 2])
                and _silence(body[len(body) // 2:]))
    if code == 2:
        parsed = frame_length(packet, 1)
        if parsed is None:
            return False
        length, width = parsed
        split = 1 + width + length
        return (split <= len(packet)
                and _silence(packet[1 + width:split])
                and _silence(packet[split:]))
    if len(packet) < 2:
        return False
    desc = packet[1]
    count = desc & 63
    if count == 0 or count > 48:
        return False
    offset, padding = 2, 0
    if desc & 64:
        while True:
            if offset >= len(packet):
                return False
            byte = packet[offset]
            offset += 1
            if byte == 255:
                padding += 254
            else:
                padding += byte
                break
    if len(packet) < padding:
        return False
    end = len(packet) - padding
    if offset > end:
        return False
    if not desc & 128:
        body = packet[offset:end]
        if len(body) % count:
            return False
        flen = len(body) // count
        return flen == 0 or all(
            _silence(body[i * flen:(i + 1) * flen]) for i in range(count))
    lengths, encoded = [], 0
    for _ in range(count - 1):
        parsed = frame_length(packet, offset)
        if parsed is None:
            return False
        offset += parsed[1]
        encoded += parsed[0]
        lengths.append(parsed[0])
    if end < offset or end - offset < encoded:
        return False
    lengths.append(end - offset - encoded)
    at = offset
    for length in lengths:
        if at + length > end or not _silence(packet[at:at + length]):
            return False
        at += length
    return at == end


def packetize(packet: bytes):
    if not packet:
        return {"error": "Empty", "message": "empty Opus packet"}
    if len(packet) <= 2:
        return {"ok": "90"}
    toc = packet[0]
    config = toc >> 3
    if config < 16:
        return {"error": "NotCelt",
                "message": f"Opus config {config} is not CELT-only"}
    if celt_is_silence(packet):
        return {"ok": "90"}
    packing = toc & 3
    insert = b""
    if packing == 1:
        if len(packet) - 1 == 0 or (len(packet) - 1) % 2:
            return {"error": "InvalidFramePacking",
                    "message": "invalid Opus frame packing"}
        insert = b"\x02"
    elif packing == 2:
        body = packet[1:]
        parsed = frame_length(body, 0)
        valid = (parsed is not None and parsed[0] > 0
                 and len(body) > parsed[1] + parsed[0])
        if not valid:
            return {"error": "InvalidFramePacking",
                    "message": "invalid Opus frame packing"}
        insert = b"\x82"
    elif packing == 3:
        if len(packet) < 2 or not 1 <= packet[1] & 63 <= 48:
            return {"error": "InvalidFramePacking",
                    "message": "invalid Opus frame packing"}
    mode = config - 16
    stereo = (toc >> 2) & 1
    head = 0xC0 | mode << 2 | stereo << 1 | (1 if packing else 0)
    return {"ok": hx(bytes([head]) + insert + packet[1:])}


def depacketize(packet: bytes):
    if not packet:
        return {"error": "Empty", "message": "empty Opus packet"}
    toc = packet[0]
    if toc & 0xC0 != 0xC0:
        return {"error": "NotMlowEscape",
                "message": "packet is not an MLOW CELT escape"}
    multiple = toc & 1
    if multiple and (len(packet) < 2 or not 1 <= packet[1] & 63 <= 48):
        return {"error": "InvalidFramePacking",
                "message": "invalid Opus frame packing"}
    config = 16 + ((toc >> 2) & 15)
    stereo = (toc >> 1) & 1
    head = config << 3 | stereo << 2 | (3 if multiple else 0)
    return {"ok": hx(bytes([head]) + packet[1:])}


def probe_scenario(steps):
    agreeing, decided, outcomes = 0, False, []
    for payload, active, span, clock, step in steps:
        outcome = None
        if not decided and active == "Mlow" and span is not None:
            if span != step:
                agreeing = 0
            else:
                shape = opus_shape(payload)
                total = None
                if shape is not None:
                    num = shape["duration_us"] * shape["frames"] * clock
                    total = num // 1000000 if num % 1000000 == 0 else None
                if total != span:
                    agreeing = 0
                else:
                    agreeing += 1
                    if agreeing >= 3:
                        decided = True
                        outcome = "Opus"
        outcomes.append(outcome)
    return {"outcomes": outcomes, "agreeing": agreeing, "decided": decided}


# --- SRTP ------------------------------------------------------------
def aes_cm_kdf(master_key, master_salt, label, length):
    iv = bytearray(16)
    iv[:14] = master_salt[:14]
    iv[7] ^= label
    return aes128_ctr(master_key, bytes(iv), bytes(length))


def derive_keys(call_key: bytes, lid: str, labels):
    if len(call_key) < 32:
        return None
    master = hkdf_sha256(bytes(32), call_key[:32], lid.encode(), 46)
    mk, ms = master[:16], master[16:30]
    return {"cipher_key": hx(aes_cm_kdf(mk, ms, labels[0], 16)),
            "salt": hx(aes_cm_kdf(mk, ms, labels[2], 14)),
            "auth_key": hx(aes_cm_kdf(mk, ms, labels[1], 20))}


def build_iv(salt: bytes, ssrc: int, roc: int, seq: int) -> bytes:
    iv = bytearray(16)
    n = min(len(salt), 14)
    iv[14 - n:14] = salt[:n]
    for i, b in enumerate(ssrc.to_bytes(4, "big")):
        iv[4 + i] ^= b
    index = (roc & 0xFFFFFFFF) * 65536 + (seq & 0xFFFF)
    for i, b in enumerate(index.to_bytes(8, "big")[2:]):
        iv[8 + i] ^= b
    return bytes(iv)


def crypt(keys, ssrc, seq, roc, payload):
    iv = build_iv(bytes.fromhex(keys["salt"]), ssrc, roc, seq)
    return aes128_ctr(bytes.fromhex(keys["cipher_key"]), iv, payload)


def protect_srtcp(keys, ssrc, index, rtcp):
    idx = index & 0x7FFFFFFF
    split = min(len(rtcp), 8)
    iv = build_iv(bytes.fromhex(keys["salt"]), ssrc, idx >> 16, idx & 0xFFFF)
    body = aes128_ctr(bytes.fromhex(keys["cipher_key"]), iv, rtcp[split:])
    out = rtcp[:split] + body + (0x80000000 | idx).to_bytes(4, "big")
    tag = hmac_mod.new(bytes.fromhex(keys["auth_key"]), out,
                       hashlib.sha1).digest()
    return out + tag[:10]


def unprotect_srtcp(keys, ssrc, packet):
    if len(packet) < 22:
        return None
    tag_start = len(packet) - 10
    expected = hmac_mod.new(bytes.fromhex(keys["auth_key"]),
                            packet[:tag_start], hashlib.sha1).digest()
    if not hmac_mod.compare_digest(packet[tag_start:], expected[:10]):
        return None
    word = int.from_bytes(packet[tag_start - 4:tag_start], "big")
    index = word & 0x7FFFFFFF
    out = bytearray(packet[:tag_start - 4])
    if word & 0x80000000:
        iv = build_iv(bytes.fromhex(keys["salt"]), ssrc, index >> 16,
                      index & 0xFFFF)
        body = aes128_ctr(bytes.fromhex(keys["cipher_key"]), iv,
                          bytes(out[8:]))
        out[8:] = body
    return {"packet": hx(bytes(out)), "index": index}


def warp_tag(auth_key: bytes, packet: bytes, roc: int) -> bytes:
    return hmac_mod.new(auth_key, packet + (roc & 0xFFFFFFFF).to_bytes(4, "big"),
                        hashlib.sha1).digest()


def roc_send(seqs):
    roc, last, init, out = 0, 0, False, []
    for seq in seqs:
        seq &= 0xFFFF
        if not init:
            last, init = seq, True
        else:
            if seq - last < -32768:
                roc = (roc + 1) & 0xFFFFFFFF
            last = seq
        out.append(roc)
    roc_of = [((roc - 1) & 0xFFFFFFFF if init and (s & 0xFFFF) > last
               else roc) for s in seqs]
    return {"advance": out, "roc_of": roc_of, "roc": roc}


def roc_recv(events):
    # events: (seq, commit) -> estimate each, commit when flagged
    roc, s_l, init, estimates = 0, 0, False, []
    for seq, commit in events:
        seq &= 0xFFFF
        if not init:
            v = roc
        elif s_l < 0x8000:
            v = (roc - 1) & 0xFFFFFFFF if seq - s_l > 0x8000 else roc
        else:
            v = (roc + 1) & 0xFFFFFFFF if s_l - seq > 0x8000 else roc
        estimates.append(v)
        if commit:
            if not init:
                s_l, init = seq, True
            elif v == roc:
                s_l = max(s_l, seq)
            elif v == (roc + 1) & 0xFFFFFFFF:
                roc, s_l = v, seq
    return {"estimates": estimates, "roc": roc}


