"""Independent model for parcel 11 slice 11ai: LR pitch
heap-window encode (encode_smpl_pitch p6!=0 branch).

Transcribed from the oracle pin, read not executed.
"""
from __future__ import annotations

from models_11e import RangeEncoder
from models_11n import LsfState
from models_11u import encode_lags_wire
from models_11u import lags_predictor_after
from models_11u import synthetic_tables

PIN = "162a04aa152007cdb9f7fe817dfd8aa6381cc9d2"
WEIGHT_TAB = 0xE8460
G_PITCH = 0x100000


def cdf_bytes(n, step):
    out = bytearray()
    for i in range(n):
        v = (i * step) & 0xFFFF
        out += v.to_bytes(2, "little")
    return bytes(out)


def mem_fixture():
    """Synthetic heap window: gain CDF rows at
    g_pitch+0xc0, filter CDFs at +0xdc4/+0xe4c, weights
    at 0xe8460."""
    region = bytearray(8192)
    # gain rows: 18 rows of 17 u16, step 2048
    for r in range(18):
        base = 0xC0 + r * 34
        region[base:base + 34] = cdf_bytes(17, 2048)
    # filter CDFs: linear ramp so every shifted
    # 35-entry window is a step-512 CDF
    for off in range(0xDC4, 0xE4C + 70, 2):
        v = (off - 0xDC4) * 256
        region[off:off + 2] = v.to_bytes(2, "little")
    weights = bytearray()
    for gi in range(17):
        weights += (gi * 100).to_bytes(2, "little",
                                        signed=True)
        weights += (gi * 50).to_bytes(2, "little",
                                       signed=True)
    return {
        "regions": [(G_PITCH, bytes(region)),
                    (WEIGHT_TAB, bytes(weights))],
        "g_pitch": G_PITCH,
    }


def mem_u16(mem, addr):
    addr &= 0xFFFFFFFF
    for base, data in mem["regions"]:
        if base <= addr < base + len(data) - 1:
            off = addr - base
            return data[off] | (data[off + 1] << 8)
    return 0


def mem_i16(mem, addr):
    v = mem_u16(mem, addr)
    return v - 65536 if v >= 32768 else v


def mem_cdf_at(mem, addr, n):
    return [mem_u16(mem, addr + i * 2) for i in range(n)]


def encode_smpl_pitch_lr(enc, mem, st, p3, subfr_counts,
                         pp):
    gain_cdf_base = (mem["g_pitch"] + 0xC0) & 0xFFFFFFFF
    filt_cdf0 = (mem["g_pitch"] + 0xDC4) & 0xFFFFFFFF
    filt_cdf1 = (mem["g_pitch"] + 0xE4C) & 0xFFFFFFFF
    gain_accum = 0
    for sf in range(min(p3, 4)):
        gi = pp["gain_idx"][sf]
        row = (gain_cdf_base
               + (st.prev_gain_idx * 0x22) + 0x22) \
            & 0xFFFFFFFF
        enc.cdf(gi, mem_cdf_at(mem, row, 17))
        st.prev_gain_idx = gi
        w0 = mem_i16(mem, WEIGHT_TAB + gi * 4)
        w2 = mem_i16(mem, WEIGHT_TAB + gi * 4 + 2)
        gain_accum += w0 + 2 * w2
        if subfr_counts[sf] > 0:
            fi = pp["filt_idx"][sf]
            if st.prev_filt_idx == -1:
                enc.cdf(
                    fi, mem_cdf_at(mem, filt_cdf0, 35))
            else:
                enc.cdf(fi, mem_cdf_at(
                    mem, filt_cdf1 - st.prev_filt_idx * 2,
                    35))
            st.prev_filt_idx = fi
    avg_gain = gain_accum // p3 if gain_accum >= 0 \
        else -((-gain_accum) // p3)
    mode = 0 if avg_gain < 10007 else \
        1 if avg_gain < 14085 else 2
    tab = synthetic_tables()
    encode_lags_wire(tab, enc, pp["blockseg_idx"],
                     pp["laginds"], st.prev_lagblk,
                     st.prev_lagidx, mode)
    st.prev_lagblk, st.prev_lagidx = \
        lags_predictor_after(tab, pp["blockseg_idx"],
                             pp["laginds"])
    return mode
