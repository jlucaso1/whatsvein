"""Independent model for parcel 11 slice 11tb: MLow
tables blob load (smpl_tables_blob.rs + tables.proto).

Transcribed from the oracle pin, read not executed.
Encodes synthetic seed messages with a hand-rolled
protobuf writer, compresses with zlib level 9 like the
oracle generator, and decodes with an independent
reader. Packed f32 widens to f64 exactly.
"""
from __future__ import annotations

import struct
import zlib

PIN = "162a04aa152007cdb9f7fe817dfd8aa6381cc9d2"
MAX_TABLE_BYTES = 4 * 1024 * 1024


def varint(n: int) -> bytes:
    out = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        if n:
            out.append(b | 0x80)
        else:
            out.append(b)
            return bytes(out)


def tag(field: int, wire: int) -> bytes:
    return varint((field << 3) | wire)


def bytes_field(field: int, data: bytes) -> bytes:
    return tag(field, 2) + varint(len(data)) + data


def uint32_field(field: int, value: int) -> bytes:
    return tag(field, 0) + varint(value & 0xFFFFFFFF)


def packed_uint32(field: int, values) -> bytes:
    body = b"".join(varint(v & 0xFFFFFFFF) for v in values)
    return bytes_field(field, body)


def packed_sint32(field: int, values) -> bytes:
    body = b"".join(
        varint(((v << 1) ^ (v >> 31)) & 0xFFFFFFFF)
        for v in values)
    return bytes_field(field, body)


def packed_float(field: int, values) -> bytes:
    body = b"".join(struct.pack("<f", v) for v in values)
    return bytes_field(field, body)


def pattern(n: int, seed: int) -> bytes:
    return bytes((seed + i * 37) % 256 for i in range(n))


def make_blob(message: bytes) -> bytes:
    return zlib.compress(message, 9)


class BlobError(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


class Reader:
    def __init__(self, data: bytes):
        self.data = data
        self.pos = 0

    def remaining(self) -> int:
        return len(self.data) - self.pos

    def varint(self) -> int:
        value = 0
        shift = 0
        while True:
            if self.pos >= len(self.data):
                raise BlobError("Truncated")
            byte = self.data[self.pos]
            self.pos += 1
            if shift == 63:
                if byte > 1:
                    raise BlobError("Malformed")
                return value | (byte << shift)
            value |= (byte & 0x7F) << shift
            if not byte & 0x80:
                return value
            shift += 7
            if shift > 63:
                raise BlobError("Malformed")

    def tag(self):
        raw = self.varint()
        field, wire = raw >> 3, raw & 7
        if field == 0:
            raise BlobError("Malformed")
        return field, wire

    def take(self, n: int) -> bytes:
        if n > self.remaining():
            raise BlobError("Truncated")
        out = self.data[self.pos:self.pos + n]
        self.pos += n
        return out

    def len_bytes(self) -> bytes:
        return self.take(self.varint())

    def skip(self, wire: int) -> None:
        if wire == 0:
            self.varint()
        elif wire == 1:
            self.take(8)
        elif wire == 2:
            self.len_bytes()
        elif wire == 5:
            self.take(4)
        else:
            raise BlobError("Malformed")


def _expect(wire: int, want: int) -> None:
    if wire != want:
        raise BlobError("Malformed")


def _uint32s(r: Reader, wire: int, out: list) -> None:
    if wire == 0:
        out.append(r.varint() & 0xFFFFFFFF)
        return
    _expect(wire, 2)
    sub = Reader(r.len_bytes())
    while sub.remaining():
        out.append(sub.varint() & 0xFFFFFFFF)


def _sint32s(r: Reader, wire: int, out: list) -> None:
    def zigzag(v: int) -> int:
        n = v & 0xFFFFFFFF
        return -(n >> 1) - 1 if n & 1 else n >> 1
    if wire == 0:
        out.append(zigzag(r.varint()))
        return
    _expect(wire, 2)
    sub = Reader(r.len_bytes())
    while sub.remaining():
        out.append(zigzag(sub.varint()))


def _floats(r: Reader, wire: int, out: list) -> None:
    if wire == 5:
        out.append(struct.unpack("<f", r.take(4))[0])
        return
    _expect(wire, 2)
    body = r.len_bytes()
    if len(body) % 4:
        raise BlobError("Malformed")
    for i in range(0, len(body), 4):
        out.append(struct.unpack("<f", body[i:i + 4])[0])


def _bytes(r: Reader, wire: int) -> bytes:
    _expect(wire, 2)
    return r.len_bytes()


def _uint32(r: Reader, wire: int) -> int:
    _expect(wire, 0)
    return r.varint() & 0xFFFFFFFF


LSF_BYTES = ["rot_8", "rot_cond_8", "st2_all_qlvls_8",
             "st2_all_qlvl_dcmfs", "st2_min_qi",
             "st2_max_qi"]
LSF_U32 = ["cb_16", "cinv_16", "cmf", "cmf_cond",
           "lsf_sel", "lsf_extra"]
LSF_F32 = ["mean", "min_dist", "reg_cond", "qstep"]
PITCH_BYTES = ["blocksegs_bitstream", "blocksegs2idx",
               "blocksegs_ix", "firstblock_range",
               "blockseg_idx_dcmf", "delta_lag_dcmfs",
               "block_transition_dcmf"]
CC_BYTES = {1: "nrgres_gain4_dcmf",
            2: "nrgres_shape4_dcmf",
            3: "fcbg_offset_dcmf", 4: "acbgains_hr_dcmf",
            5: "fcbgains_v_dcmf",
            6: "fcbgains_v_delta_dcmf", 9: "gain_recon",
            10: "n_pulses_dcmf_bgn",
            11: "n_pulses_dcmf_uv",
            12: "n_pulses_dcmf_v"}


def decode_lsf(data: bytes) -> dict:
    seed = {k: b"" for k in LSF_BYTES}
    seed.update({k: [] for k in LSF_U32 + LSF_F32})
    r = Reader(data)
    while r.remaining():
        field, wire = r.tag()
        if 1 <= field <= 6:
            seed[LSF_BYTES[field - 1]] = _bytes(r, wire)
        elif 7 <= field <= 12:
            _uint32s(r, wire, seed[LSF_U32[field - 7]])
        elif 13 <= field <= 16:
            _floats(r, wire, seed[LSF_F32[field - 13]])
        else:
            r.skip(wire)
    return seed


def decode_pitch(data: bytes) -> dict:
    seed = {k: b"" for k in PITCH_BYTES}
    r = Reader(data)
    while r.remaining():
        field, wire = r.tag()
        if 1 <= field <= 7:
            seed[PITCH_BYTES[field - 1]] = _bytes(r, wire)
        else:
            r.skip(wire)
    return seed


def decode_cc(data: bytes) -> dict:
    seed = {k: b"" for k in CC_BYTES.values()}
    seed["acbgains_cb_hr_q14"] = []
    seed["gain_recon_base"] = 0
    r = Reader(data)
    while r.remaining():
        field, wire = r.tag()
        if field in CC_BYTES:
            seed[CC_BYTES[field]] = _bytes(r, wire)
        elif field == 7:
            _sint32s(r, wire, seed["acbgains_cb_hr_q14"])
        elif field == 8:
            seed["gain_recon_base"] = _uint32(r, wire)
        else:
            r.skip(wire)
    return seed


def decode_heap(data: bytes) -> dict:
    win = {"regions": [], "g_cc": 0, "g_nrg": 0,
           "g_pitch": 0, "g_clk": 0}
    names = {2: "g_cc", 3: "g_nrg", 4: "g_pitch",
             5: "g_clk"}
    r = Reader(data)
    while r.remaining():
        field, wire = r.tag()
        if field == 1:
            _expect(wire, 2)
            sub = Reader(r.len_bytes())
            region = {"base": 0, "data": b""}
            while sub.remaining():
                f2, w2 = sub.tag()
                if f2 == 1:
                    region["base"] = _uint32(sub, w2)
                elif f2 == 2:
                    region["data"] = _bytes(sub, w2)
                else:
                    sub.skip(w2)
            win["regions"].append(region)
        elif field in names:
            win[names[field]] = _uint32(r, wire)
        else:
            r.skip(wire)
    return win


def inflate(compressed: bytes) -> bytes:
    obj = zlib.decompressobj()
    try:
        out = obj.decompress(compressed,
                             MAX_TABLE_BYTES + 1)
    except zlib.error:
        raise BlobError("Inflate")
    if not obj.eof or obj.unused_data:
        raise BlobError("Inflate")
    if len(out) > MAX_TABLE_BYTES:
        raise BlobError("Inflate")
    return out
