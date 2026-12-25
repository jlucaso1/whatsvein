"""Independent models for parcel 11 slice 11e, transcribed from
oracle pin 162a04aa (read, not executed): mlow/toc.rs,
mlow/red.rs, mlow/multiframe.rs, mlow/rangecoder.rs,
mlow/decoder.rs routing, mlow/encode.rs validation,
mlow/smpl_vad.rs hangover, src/voip/audio.rs Opus setup.
"""
from __future__ import annotations

PIN = "162a04aa152007cdb9f7fe817dfd8aa6381cc9d2"
CASES: list[dict] = []


def add(kind, desc, **kw):
    CASES.append({"kind": kind, "desc": desc, **kw})


# --- MLow TOC ---
def parse_toc(b):
    if b & 0xC0 == 0xC0:
        return dict(std_opus=True, sid=False, vad=False,
                    sample_rate=16000,
                    frame_ms=[3, 5, 10, 20][(b >> 2) & 3],
                    fec=False, active=False, low_rate=False,
                    stereo=False)
    bit1 = bool((b >> 1) & 1)
    vad = bool((b >> 6) & 1)
    return dict(std_opus=False, sid=bool(b >> 7), vad=vad,
                sample_rate=32000 if b & 0x20 else 16000,
                frame_ms=[10, 20, 60, 120][(b >> 3) & 3],
                fec=vad and bit1, active=vad or bit1,
                low_rate=bool((b >> 2) & 1),
                stereo=bool(b & 1))


def silence_samps(declared):
    return max(1, min(1920, declared))


def internal_frames(frame_ms):
    return (frame_ms + 10) // 20 if frame_ms > 10 else None


def frame_decision(frame):
    if not frame:
        return dict(route="Empty", declared=960, output=960,
                    internal=0, subframes=0, config=0,
                    active=False)
    toc = parse_toc(frame[0])
    declared = 16 * toc["frame_ms"]
    d = dict(route="Active", declared=declared,
             output=silence_samps(declared), internal=0,
             subframes=2 if toc["low_rate"] else 4,
             config=(frame[0] >> 2) & 1, active=toc["active"])
    if toc["std_opus"]:
        d["route"] = "StdOpus"
    elif toc["sid"]:
        d["route"] = "Sid"
    elif toc["sample_rate"] != 16000:
        d["route"] = "OffPointRate"
    elif internal_frames(toc["frame_ms"]) is None:
        d["route"] = "OffPointFrameMs"
    else:
        d["internal"] = internal_frames(toc["frame_ms"])
        d["output"] = d["internal"] * 320
    return d


# --- SplitRed ---
def depack_red(p):
    n = len(p)
    if n == 0:
        return "PktSizeZero", []
    red = []
    cur = 0
    rem = n
    while True:
        if rem == 0:
            return "HeaderTooShort", []
        b0 = p[cur]
        if b0 < 0x80:
            if rem <= 1:
                return "MainTooShort", []
            break
        if rem <= 2:
            return "RedundantTooShort", []
        size = p[cur + 1]
        if size + 2 >= rem:
            return "RedundantTooShort", []
        red.append((b0 & 0x7F, size))
        cur += 2
        rem -= size + 2
    main_code = p[cur] & 0x7F
    cur += 1
    frames = []
    for code, size in red:
        frames.append((list(p[cur:cur + size]), code, False))
        cur += size
    main_size = rem - 1
    frames.append((list(p[cur:cur + main_size]), main_code, True))
    return None, frames


# --- Multiframe ---
def is_multiframe(p):
    return len(p) >= 2 and p[0] & 0xC0 != 0xC0 and p[0] & 0x82 == 0x82


def split_multiframe(p):
    if len(p) < 2:
        return ("Truncated", 0), []
    count_byte = p[1]
    frames = count_byte & 0x3F
    if frames == 0 or frames > 18:
        return ("BadFrameCount", frames), []
    offset = 2
    padding = 0
    if count_byte & 0x40:
        while True:
            if offset >= len(p):
                return ("Truncated", 0), []
            byte = p[offset]
            offset += 1
            if byte == 255:
                padding += 254
            else:
                padding += byte
                break
    lengths = []
    declared = 0
    for _ in range(frames - 1):
        if offset >= len(p):
            return ("Truncated", 0), []
        first = p[offset]
        if first < 252:
            offset += 1
            length = first
        else:
            if offset + 1 >= len(p):
                return ("Truncated", 0), []
            length = first + p[offset + 1] * 4
            offset += 2
        lengths.append(length)
        declared += length
    rest = len(p) - offset
    if rest < padding:
        return ("LengthOverrun", 0), []
    bodies = rest - padding
    if bodies < declared:
        return ("LengthOverrun", 0), []
    last = bodies - declared
    if last == 0:
        return ("EmptySubFrame", 0), []
    lengths.append(last)
    out = []
    cursor = offset
    for length in lengths:
        if length == 0:
            return ("EmptySubFrame", 0), []
        if cursor + length > len(p):
            return ("LengthOverrun", 0), []
        out.append(list(p[cursor:cursor + length]))
        cursor += length
    return None, out


def multiframe_declared(frames):
    total = 0
    for frame in frames:
        ms = parse_toc(frame[0])["frame_ms"] if frame else 0
        total += silence_samps(16 * ms)
    return total


# --- Range coder (ec_enc / ec_dec) ---
M32 = 0xFFFFFFFF
TOP = 1 << 31
BOT = TOP >> 8


def ilog(x):
    return x.bit_length()


class RangeDecoder:
    def __init__(self, buf):
        self.buf = list(buf)
        self.storage = len(buf)
        self.end_offs = 0
        self.end_window = 0
        self.nend_bits = 0
        self.nbits_total = 9
        self.offs = 0
        self.rng = 128
        self.val = 0
        self.ext = 0
        self.rem = 0
        self.err = 0
        self.rem = self._read()
        self.val = self.rng - 1 - (self.rem >> 1)
        self._normalize()

    def _read(self):
        if self.offs < self.storage:
            b = self.buf[self.offs]
            self.offs += 1
            return b
        return 0

    def _read_end(self):
        if self.end_offs < self.storage:
            self.end_offs += 1
            return self.buf[self.storage - self.end_offs]
        return 0

    def _normalize(self):
        while self.rng <= BOT:
            self.nbits_total += 8
            self.rng = (self.rng << 8) & M32
            sym0 = self.rem
            self.rem = self._read()
            sym = ((sym0 << 8) | self.rem) >> 1
            self.val = (((self.val << 8) & M32)
                        + (255 & ~sym)) & (TOP - 1)

    def decode(self, ft):
        if ft == 0:
            self.err = 1
            self.ext = 1
            return 0
        self.ext = self.rng // ft
        if self.ext == 0:
            self.err = 1
            self.ext = 1
            return 0
        s = self.val // self.ext
        return ft - min(s + 1, ft)

    def _decode_bin(self, bits_n):
        self.ext = self.rng >> bits_n
        if self.ext == 0:
            self.err = 1
            self.ext = 1
            return 0
        s = self.val // self.ext
        ft = 1 << bits_n
        return ft - min(s + 1, ft)

    def update(self, fl, fh, ft):
        s = (self.ext * (ft - fh)) & M32
        self.val = (self.val - s) & M32
        if fl > 0:
            self.rng = (self.ext * (fh - fl)) & M32
        else:
            self.rng = (self.rng - s) & M32
        self._normalize()

    def raw_symbol(self, nbits):
        sym = self._decode_bin(nbits)
        self.update(sym, sym + 1, 1 << nbits)
        return sym

    def bit_logp(self, logp):
        r, dv = self.rng, self.val
        s = r >> logp
        ret = 1 if dv < s else 0
        if ret == 0:
            self.val = dv - s
            self.rng = r - s
        else:
            self.rng = s
        self._normalize()
        return ret

    def icdf(self, table, ftb):
        if not table:
            self.err = 1
            return 0
        s0, dv = self.rng, self.val
        r = s0 >> ftb
        ret = -1
        s = s0
        while True:
            t = s
            ret += 1
            s = (r * table[ret]) & M32
            if dv >= s or ret >= len(table) - 1:
                break
        self.val = (dv - s) & M32
        self.rng = (t - s) & M32
        self._normalize()
        return ret

    def cdf(self, table):
        n = len(table)
        if n < 2:
            self.err = 1
            return 0
        base = table[0]
        if table[-1] <= base:
            self.err = 1
            return 0
        ft = table[-1] - base
        target = base + self.decode(ft)
        k = 0
        while k < n - 1 and table[k + 1] <= target:
            k += 1
        self.update(table[k] - base, table[k + 1] - base, ft)
        return k

    def bits_n(self, n):
        window, available = self.end_window, self.nend_bits
        if available < n:
            while True:
                window = (window
                          | (self._read_end() << available)) & M32
                available += 8
                if available > 24:
                    break
        ret = window & ((1 << n) - 1)
        window >>= n
        available -= n
        self.end_window = window
        self.nend_bits = available
        self.nbits_total += n
        return ret

    def uint(self, ft0):
        ft = ft0 - 1
        ftb = ilog(ft)
        if ftb > 8:
            shift = ftb - 8
            t = (ft >> shift) + 1
            s = self.decode(t)
            self.update(s, s + 1, t)
            v = (s << shift) | self.bits_n(shift)
            if v <= ft:
                return v
            self.err = 1
            return ft
        s = self.decode(ft + 1)
        self.update(s, s + 1, ft + 1)
        return s

    def fine64(self):
        self.ext = self.rng >> 6
        if self.ext == 0:
            self.err = 1
            self.ext = 1
            return 0
        s = self.val // self.ext
        sym = max(0, min(64, 63 - s))
        self.update(sym, sym + 1, 64)
        return sym

    def tell(self):
        return self.nbits_total - ilog(self.rng)


class RangeEncoder:
    def __init__(self, size):
        self.buf = [0] * size
        self.storage = size
        self.end_offs = 0
        self.end_window = 0
        self.nend_bits = 0
        self.nbits_total = 33
        self.offs = 0
        self.rng = TOP
        self.val = 0
        self.ext = 0
        self.rem = -1
        self.err = 0

    def reset(self):
        self.__init__(self.storage)

    def _write(self, b):
        if self.offs + self.end_offs < self.storage:
            self.buf[self.offs] = b & 255
            self.offs += 1
        else:
            self.err = -1

    def _write_end(self, b):
        if self.offs + self.end_offs < self.storage:
            self.end_offs += 1
            self.buf[self.storage - self.end_offs] = b & 255
        else:
            self.err = -1

    def _carry(self, c):
        if c & M32 != 255:
            carry = c >> 8
            if self.rem >= 0:
                self._write(self.rem + carry)
            if self.ext > 0:
                sym = (255 + carry) & 255
                while True:
                    self._write(sym)
                    self.ext -= 1
                    if self.ext == 0:
                        break
            self.rem = c & 255
        else:
            self.ext += 1

    def _normalize(self):
        while self.rng <= BOT:
            self._carry(self.val >> 23)
            self.val = (self.val << 8) & (TOP - 1)
            self.rng = (self.rng << 8) & M32
            self.nbits_total += 8

    def encode(self, fl, fh, ft):
        if ft == 0:
            self.err = -1
            return
        r = self.rng // ft
        if fl > 0:
            self.val = (self.val
                        + ((self.rng - r * (ft - fl)) & M32)) & M32
            self.rng = (r * (fh - fl)) & M32
        else:
            self.rng = (self.rng - r * (ft - fh)) & M32
        self._normalize()

    def bit_logp(self, val, logp):
        r, l = self.rng, self.val
        s = r >> logp
        r2 = r - s
        if val != 0:
            self.val = (l + r2) & M32
            self.rng = s
        else:
            self.rng = r2
        self._normalize()

    def icdf(self, s, table, ftb):
        r = self.rng >> ftb
        if s > 0:
            self.val = (self.val + ((self.rng
                                     - r * table[s - 1]) & M32)) & M32
            self.rng = (r * ((table[s - 1] - table[s]) & 255)) & M32
        else:
            self.rng = (self.rng - r * table[s]) & M32
        self._normalize()

    def cdf(self, s, table):
        n = len(table)
        if n < 2 or s < 0 or s + 1 >= n:
            self.err = -1
            return
        base = table[0]
        if table[-1] <= base:
            self.err = -1
            return
        self.encode(table[s] - base, table[s + 1] - base,
                    table[-1] - base)

    def bits_n(self, fl, n):
        window, used = self.end_window, self.nend_bits
        if used + n > 32:
            while True:
                self._write_end(window & 255)
                window >>= 8
                used -= 8
                if used < 8:
                    break
        window = (window | (fl << used)) & M32
        used += n
        self.end_window = window
        self.nend_bits = used
        self.nbits_total += n

    def uint(self, fl, ft0):
        ft = ft0 - 1
        ftb = ilog(ft)
        if ftb > 8:
            shift = ftb - 8
            t = (ft >> shift) + 1
            self.encode(fl >> shift, (fl >> shift) + 1, t)
            self.bits_n(fl & ((1 << shift) - 1), shift)
        else:
            self.encode(fl, fl + 1, ft + 1)

    def raw_symbol(self, sym, nbits):
        self.encode(sym, sym + 1, 1 << nbits)

    def fine64(self, sym):
        self.encode(sym, sym + 1, 64)

    def done(self):
        l = 32 - ilog(self.rng)
        msk = (TOP - 1) >> l
        end = (self.val + msk) & M32 & ~msk & M32
        if (end | msk) >= (self.val + self.rng) & M32:
            l += 1
            msk >>= 1
            end = (self.val + msk) & M32 & ~msk & M32
        while l > 0:
            self._carry(end >> 23)
            end = (end << 8) & (TOP - 1)
            l -= 8
        if self.rem >= 0 or self.ext > 0:
            self._carry(0)
        window, used = self.end_window, self.nend_bits
        while used >= 8:
            self._write_end(window & 255)
            window >>= 8
            used -= 8
        if self.err == 0:
            for i in range(self.offs, self.storage - self.end_offs):
                self.buf[i] = 0
            if used > 0:
                if self.end_offs >= self.storage - self.offs:
                    self.err = -1
                else:
                    self.buf[self.storage - self.end_offs - 1] |= \
                        window & 255

    def consumed(self):
        return self.offs + self.end_offs


ICDF = [255, 200, 150, 90, 30, 0]
CDF0 = [0, 3, 7, 12, 20]
CDF1 = [5, 8, 14, 30]


def range_script(seed):
    """Deterministic mixed script, the oracle test's LCG shape."""
    s = seed
    ops = []

    def nxt():
        nonlocal s
        s = (s * 1664525 + 1013904223) & M32
        return s

    for _ in range(96):
        r = nxt()
        kind = r % 7
        if kind == 0:
            ops.append(["icdf", (r >> 8) % 5])
        elif kind == 1:
            ops.append(["cdf0", (r >> 8) % 4])
        elif kind == 2:
            ops.append(["cdf1", (r >> 8) % 3])
        elif kind == 3:
            n = 1 + (r >> 8) % 16
            ops.append(["bits", nxt() & ((1 << n) - 1), n])
        elif kind == 4:
            nbits = 1 + (r >> 8) % 6
            ops.append(["raw", nxt() & ((1 << nbits) - 1), nbits])
        elif kind == 5:
            ops.append(["fine", (r >> 8) % 64])
        else:
            ft0 = 200 if r & 1 == 0 else 2000
            ops.append(["uint", nxt() % ft0, ft0])
    return ops


def run_range_script(ops, size=1024):
    enc = RangeEncoder(size)
    for op in ops:
        if op[0] == "icdf":
            enc.icdf(op[1], ICDF, 8)
        elif op[0] == "cdf0":
            enc.cdf(op[1], CDF0)
        elif op[0] == "cdf1":
            enc.cdf(op[1], CDF1)
        elif op[0] == "bits":
            enc.bits_n(op[1], op[2])
        elif op[0] == "raw":
            enc.raw_symbol(op[1], op[2])
        elif op[0] == "fine":
            enc.fine64(op[1])
        elif op[0] == "uint":
            enc.uint(op[1], op[2])
    enc.done()
    dec = RangeDecoder(enc.buf)
    got = []
    for op in ops:
        if op[0] == "icdf":
            got.append(dec.icdf(ICDF, 8))
        elif op[0] == "cdf0":
            got.append(dec.cdf(CDF0))
        elif op[0] == "cdf1":
            got.append(dec.cdf(CDF1))
        elif op[0] == "bits":
            got.append(dec.bits_n(op[2]))
        elif op[0] == "raw":
            got.append(dec.raw_symbol(op[2]))
        elif op[0] == "fine":
            got.append(dec.fine64())
        elif op[0] == "uint":
            got.append(dec.uint(op[2]))
    return enc, dec, got


# --- Decoder routing state ---
class DecoderState:
    def __init__(self):
        self.redundancy = 0
        self.had_error = False
        self.dropped = 0
        self.malformed = 0
        self.report = dict(decoded=0, concealed=0, off_point=0,
                           inactive_or_sid=0)
        self.last = 960

    def _bump(self, key, by=1):
        self.report[key] = min(255, self.report[key] + by)

    def _plan_frame(self, frame):
        d = frame_decision(frame)
        if d["route"] != "Empty":
            self.last = d["declared"]
        route = d["route"]
        if route == "Empty":
            self._bump("concealed")
            return "EmptyConceal", 960, [], 0
        if route == "StdOpus":
            self._bump("off_point")
            return "StdOpus", d["output"], [], 0
        if route == "Sid":
            self._bump("inactive_or_sid")
            return "Sid", d["output"], [], 0
        if route in ("OffPointRate", "OffPointFrameMs"):
            self.dropped += 1
            self._bump("off_point")
            return "OffPoint", d["output"], [], 0
        return "Active", d["output"], [list(frame)], d["internal"]

    def _plan_inner(self, payload):
        if is_multiframe(payload):
            err, frames = split_multiframe(payload)
            if err is not None:
                self.malformed += 1
                self._bump("concealed")
                self.last = 960
                return "MultiframeConceal", 960, [], 0
            declared = multiframe_declared(frames)
            if not (0 < declared <= 1920):
                self.malformed += 1
                self._bump("concealed")
                self.last = 960
                return "MultiframeConceal", 960, [], 0
            output = 0
            active = []
            internal = 0
            for frame in frames:
                _, out, bodies, n = self._plan_frame(frame)
                output += out
                internal += n
                active.extend(bodies)
            self.last = declared
            return "Multiframe", output, active, internal
        return self._plan_frame(payload)

    def plan(self, payload):
        self.report = dict(decoded=0, concealed=0, off_point=0,
                           inactive_or_sid=0)
        if not payload:
            self._bump("concealed")
            return "EmptyConceal", 960, [], 0
        if self.redundancy > 0:
            err, frames = depack_red(payload)
            if err is not None:
                self._bump("concealed")
                return "RedConceal", 960, [], 0
            return self._plan_inner(frames[-1][0])
        return self._plan_inner(payload)

    def active_outcome(self, internal, storage, consumed, err):
        output = internal * 320
        if not (storage <= consumed <= storage + 4) or err != 0:
            if err != 0:
                self.had_error = True
            self.malformed += 1
            self._bump("concealed")
            return output
        self._bump("decoded", internal)
        return output

    def summary(self):
        r = self.report
        return (f"red={self.redundancy} err={int(self.had_error)} "
                f"drop={self.dropped} mal={self.malformed} "
                f"rep={r['decoded']}/{r['concealed']}/"
                f"{r['off_point']}/{r['inactive_or_sid']} "
                f"last={self.last}")


# --- VAD hangover ---
class Hangover:
    def __init__(self):
        self.remaining = 60
        self.hangover = 60

    def packet(self, active):
        coded = False
        speech = False
        for i in range(3):
            is_active = i < len(active) and active[i]
            promoted = False
            if is_active:
                self.remaining = self.hangover
                speech = True
                promoted = True
            elif self.remaining > 0:
                promoted = True
                self.remaining -= 20
            if promoted:
                coded = True
        return coded, speech
