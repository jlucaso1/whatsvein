"""Independent models for parcel 11 slice 11p: MLow pitch
seed build and contour heap window.

Written from the oracle files smpl_pitch_seed.rs and
smpl_mem.rs at the pin, read not executed. Seed fields are
explicit inputs; blob inflate/protobuf load and the
test-only JSON parsers stay out.
"""
from __future__ import annotations

import struct

from models_11n import RangeDecoder

PIN = "162a04aa152007cdb9f7fe817dfd8aa6381cc9d2"
CASES: list[dict] = []

NUM_BLOCKSEGS = 217
NUM_BLOCKTRACKS = 187
PITCH_NUM_BLOCKS = 9
NUM_SUBFRAMES = 8
NUM_CONTOURS = 217

G_CLK = 0xB9F9A8
G_PITCH = 0xB9D378
PCFG = (G_CLK + 0x5704) & 0xFFFF_FFFF
HDR_CONTOUR_MAP = 0xE7C10
HDR_LAG_CDF = 0xBAA7B0
HDR_FRAC_BASE = 0xBAA9BE
HDR_DELTA_CDF = 0xBAB13E
HDR_UNUSED = [0xE7D20, 0xE7EF0, 0xE8096]
DELTA_BOUNDS_ADDR = 0xE7EF0


def add(kind: str, desc: str, **kw) -> None:
    CASES.append({"kind": kind, "desc": desc, **kw})


def ec_decode_uniform(dec: RangeDecoder, n: int) -> int:
    cmf_low = dec.decode(n)
    dec.update(cmf_low, cmf_low + 1, n)
    return cmf_low


def decode_blockseg(dec: RangeDecoder) -> dict:
    length = ec_decode_uniform(dec, 6) + 1
    blocks = []
    seglens = []
    for _ in range(length):
        blocks.append(ec_decode_uniform(dec, 9))
        seglens.append(ec_decode_uniform(dec, 4) + 1)
    return {"nblocks": length, "blocks": blocks,
            "seglens": seglens}


def decode_blocksegs(bitstream) -> list:
    dec = RangeDecoder(bytes(bitstream))
    return [decode_blockseg(dec) for _ in range(NUM_BLOCKSEGS)]


def gen_blocktrack(blocksegs, blocksegs_ix) -> list:
    out = []
    for track_idx in range(NUM_BLOCKTRACKS):
        ix = blocksegs_ix[track_idx][0] \
            if track_idx < len(blocksegs_ix) else 0
        seg = blocksegs[ix] if ix < len(blocksegs) \
            else blocksegs[0]
        track = [0] * NUM_SUBFRAMES
        seg_idx = 0
        meanblock = 0.0
        trackdeltas = 0.0
        for b in range(seg["nblocks"]):
            for _ in range(seg["seglens"][b]):
                if seg_idx < NUM_SUBFRAMES:
                    track[seg_idx] = seg["blocks"][b]
                seg_idx += 1
            meanblock += seg["blocks"][b] * seg["seglens"][b]
            if b != 0:
                trackdeltas += abs(
                    seg["blocks"][b - 1] - seg["blocks"][b])
        meanblock /= NUM_SUBFRAMES
        out.append({"track": track, "meanblock": meanblock,
                    "trackdeltas": trackdeltas})
    return out


def dcmf_to_cmf(dcmf) -> list:
    dcmf_len = len(dcmf)
    cmf = [0] * (dcmf_len + 1)
    total = 0
    for n in range(dcmf_len):
        tmp = dcmf[n] + 1
        tmp *= tmp
        if tmp > 65535:
            tmp = 65535
        cmf[n + 1] = tmp
        total += tmp
    cmf[0] = 0
    for n in range(1, dcmf_len + 1):
        prev = cmf[n - 1]
        addend = (cmf[n] * (32767 - dcmf_len)) // total + 1 \
            if total != 0 else 1
        cmf[n] = prev + addend
    return cmf


def pairs(flat) -> list:
    return [[flat[i], flat[i + 1]]
            for i in range(0, len(flat) - 1, 2)]


def chunks(flat, size) -> list:
    return [list(flat[i:i + size])
            for i in range(0, len(flat) - size + 1, size)]


def build_pitch_tables(seed: dict) -> dict:
    blocksegs = decode_blocksegs(seed["blocksegs_bitstream"])
    blocksegs_ix = pairs(seed["blocksegs_ix"])
    firstblock_range = pairs(seed["firstblock_range"])
    return {
        "blocksegs": blocksegs,
        "blocktracks": gen_blocktrack(blocksegs, blocksegs_ix),
        "blocksegs2idx": list(seed["blocksegs2idx"]),
        "blockseg_idx_cmf": dcmf_to_cmf(
            seed["blockseg_idx_dcmf"]),
        "delta_lag_cmfs": [dcmf_to_cmf(c) for c in
                           chunks(seed["delta_lag_dcmfs"], 319)],
        "blocksegs_ix": blocksegs_ix,
        "firstblock_range": firstblock_range,
        "block_transition_cmf": [
            dcmf_to_cmf(c) for c in
            chunks(seed["block_transition_dcmf"],
                   PITCH_NUM_BLOCKS)],
    }


def f32_bits(x: float) -> int:
    return struct.unpack("<I", struct.pack("<f", x))[0]


def pitch_tables_checksum(t: dict) -> int:
    h = 0xCBF29CE484222325

    def feed(x: int) -> None:
        nonlocal h
        h ^= x & 0xFFFF_FFFF_FFFF_FFFF
        h = (h * 0x100000001B3) & 0xFFFF_FFFF_FFFF_FFFF

    for s in t["blocksegs"]:
        feed(s["nblocks"])
        for b in s["blocks"]:
            feed(b)
        for length in s["seglens"]:
            feed(length)
    for track in t["blocktracks"]:
        for v in track["track"]:
            feed(v)
        feed(f32_bits(track["meanblock"]))
        feed(f32_bits(track["trackdeltas"]))
    for v in t["blocksegs2idx"]:
        feed(v)
    for v in t["blockseg_idx_cmf"]:
        feed(v)
    for row in t["delta_lag_cmfs"]:
        for v in row:
            feed(v)
    for p in t["blocksegs_ix"]:
        feed(p[0])
        feed(p[1])
    for p in t["firstblock_range"]:
        feed(p[0])
        feed(p[1])
    for row in t["block_transition_cmf"]:
        for v in row:
            feed(v)
    return h


def build_contour_window(seed: dict) -> dict:
    blocksegs = decode_blocksegs(seed["blocksegs_bitstream"])
    return {
        "records_lags": [s["blocks"] for s in blocksegs],
        "records_seglens": [s["seglens"] for s in blocksegs],
        "contour_map": list(seed["blocksegs2idx"]),
        "firstblock_range": pairs(seed["firstblock_range"]),
        "lag_cdf": dcmf_to_cmf(seed["blockseg_idx_dcmf"]),
        "frac_cmfs": [dcmf_to_cmf(c) for c in
                      chunks(seed["delta_lag_dcmfs"], 319)],
        "delta_cmfs": [dcmf_to_cmf(c) for c in
                       chunks(seed["block_transition_dcmf"],
                              PITCH_NUM_BLOCKS)],
    }


def build_smpl_mem(seed: dict) -> dict:
    w = build_contour_window(seed)
    regions = []

    r0 = bytearray()
    for lags, seglens in zip(w["records_lags"],
                             w["records_seglens"]):
        for i in range(8):
            v = lags[i] if i < len(lags) else 0
            r0 += struct.pack("<i", v)
        for i in range(8):
            v = seglens[i] if i < len(seglens) else 0
            r0 += struct.pack("<i", v)
        r0 += struct.pack("<i", len(lags))
    r0 += struct.pack("<I", 187)
    for hdr in [NUM_CONTOURS, HDR_CONTOUR_MAP, HDR_LAG_CDF,
                HDR_FRAC_BASE, HDR_UNUSED[0], HDR_UNUSED[1],
                HDR_UNUSED[2], HDR_DELTA_CDF]:
        r0 += struct.pack("<I", hdr)
    regions.append({"base": (PCFG + 0x1D38) & 0xFFFF_FFFF,
                    "data": list(r0)})

    def u16_bytes(values):
        out = []
        for v in values:
            out += [v & 255, (v >> 8) & 255]
        return out

    regions.append({"base": HDR_LAG_CDF,
                    "data": u16_bytes(w["lag_cdf"])})
    frac = [v for row in w["frac_cmfs"] for v in row]
    regions.append({"base": HDR_FRAC_BASE,
                    "data": u16_bytes(frac)})
    delta = [v for row in w["delta_cmfs"] for v in row]
    regions.append({"base": HDR_DELTA_CDF,
                    "data": u16_bytes(delta)})
    regions.append({"base": HDR_CONTOUR_MAP,
                    "data": list(w["contour_map"])})
    bounds = []
    for lo, hi in w["firstblock_range"]:
        bounds += [lo & 255, hi & 255]
    bounds += [0, 0]
    regions.append({"base": DELTA_BOUNDS_ADDR, "data": bounds})
    return {"regions": regions, "g_cc": 0, "g_nrg": 0,
            "g_pitch": G_PITCH, "g_clk": G_CLK}


def mem_region_for(mem: dict, addr: int, n: int):
    for r in mem["regions"]:
        if addr >= r["base"] and \
                (addr - r["base"]) + n <= len(r["data"]):
            return r["data"], addr - r["base"]
    return None


def mem_u8(mem: dict, addr: int) -> int:
    found = mem_region_for(mem, addr & 0xFFFF_FFFF, 1)
    return 0 if found is None else found[0][found[1]]


def mem_u16(mem: dict, addr: int) -> int:
    found = mem_region_for(mem, addr & 0xFFFF_FFFF, 2)
    if found is None:
        return 0
    data, off = found
    return data[off] | (data[off + 1] << 8)


def mem_i16(mem: dict, addr: int) -> int:
    v = mem_u16(mem, addr)
    return v - 65536 if v >= 32768 else v


def mem_u32(mem: dict, addr: int) -> int:
    found = mem_region_for(mem, addr & 0xFFFF_FFFF, 4)
    if found is None:
        return 0
    data, off = found
    return int.from_bytes(bytes(data[off:off + 4]), "little")


def mem_i32(mem: dict, addr: int) -> int:
    v = mem_u32(mem, addr)
    return v - 4294967296 if v >= 2147483648 else v


def mem_cdf_at(mem: dict, addr: int, n: int) -> list:
    return [mem_u16(mem, (addr + i * 2) & 0xFFFF_FFFF)
            for i in range(n)]


def mem_cdf_bytes(mem: dict, addr: int, n: int):
    found = mem_region_for(mem, addr & 0xFFFF_FFFF, n * 2)
    if found is None:
        return None
    data, off = found
    return data[off:off + n * 2]
