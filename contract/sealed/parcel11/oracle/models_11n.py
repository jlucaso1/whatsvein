"""Independent models for parcel 11 slice 11n: MLow LSF/pulse decode.

Written from the oracle files smpl_decode.rs and smpl_pulse.rs
at the pin, read not executed. The range decoder mirrors the
sealed Blood ec_dec semantics; CDF tables are explicit inputs.
"""
from __future__ import annotations

PIN = "162a04aa152007cdb9f7fe817dfd8aa6381cc9d2"
CASES: list[dict] = []

EC_CODE_TOP = 2147483648
EC_CODE_BOT = 8388608
EC_SYM_MAX = 255
MASK32 = 0xFFFF_FFFF


def add(kind: str, desc: str, **kw) -> None:
    CASES.append({"kind": kind, "desc": desc, **kw})


class RangeDecoder:
    def __init__(self, buf: bytes):
        self.buf = bytes(buf)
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
        self.rem = self._read_byte()
        self.val = self.rng - 1 - (self.rem >> 1)
        self._normalize()

    def _read_byte(self):
        if self.offs < self.storage:
            b = self.buf[self.offs]
            self.offs += 1
            return b
        return 0

    def _normalize(self):
        while self.rng <= EC_CODE_BOT:
            self.nbits_total += 8
            self.rng = (self.rng << 8) & MASK32
            sym0 = self.rem
            self.rem = self._read_byte()
            sym = ((sym0 << 8) | self.rem) >> 1
            self.val = (((self.val << 8) & MASK32)
                        + (EC_SYM_MAX ^ (sym & EC_SYM_MAX))) \
                & (EC_CODE_TOP - 1)

    def decode(self, ft: int) -> int:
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
        capped = s + 1 if s + 1 < ft else ft
        return ft - capped

    def _decode_bin(self, bits_n: int) -> int:
        self.ext = self.rng >> bits_n
        if self.ext == 0:
            self.err = 1
            self.ext = 1
            return 0
        s = self.val // self.ext
        ft = 1 << bits_n
        capped = s + 1 if s + 1 < ft else ft
        return ft - capped

    def update(self, fl: int, fh: int, ft: int):
        s = (self.ext * (ft - fh)) & MASK32
        self.val = (self.val - s) & MASK32
        if fl > 0:
            self.rng = (self.ext * (fh - fl)) & MASK32
        else:
            self.rng = (self.rng - s) & MASK32
        self._normalize()

    def decode_raw_symbol(self, nbits: int) -> int:
        sym = self._decode_bin(nbits)
        self.update(sym, sym + 1, 1 << nbits)
        return sym

    def decode_cdf(self, cdf) -> int:
        n = len(cdf)
        if n < 2:
            self.err = 1
            return 0
        base = cdf[0]
        if cdf[n - 1] <= base:
            self.err = 1
            return 0
        ft = cdf[n - 1] - base
        fs = self.decode(ft)
        target = base + fs
        k = 0
        while k < n - 1:
            if cdf[k + 1] > target:
                break
            k += 1
        self.update(cdf[k] - base, cdf[k + 1] - base, ft)
        return k

    def decode_cdf_window(self, base_cdf, start: int, n: int) -> int:
        if n < 2:
            self.err = 1
            return 0
        window = [base_cdf[start + i]
                  if start + i < len(base_cdf) else 0
                  for i in range(n)]
        return self.decode_cdf(window)


class LsfState:
    def __init__(self):
        self.prev_stage1 = 0
        self.prev_match = False
        self.have_prev = False
        self.prev_gain_idx = 0
        self.prev_filt_idx = 0
        self.prev_lag = 0
        self.prev_frac_lag = 0
        self.prev_lag_samples = 0.0
        self.prev_lagblk = 0
        self.prev_lagidx = 0

    def snapshot(self):
        return {
            "prev_stage1": self.prev_stage1,
            "prev_match": self.prev_match,
            "have_prev": self.have_prev,
            "prev_gain_idx": self.prev_gain_idx,
            "prev_filt_idx": self.prev_filt_idx,
            "prev_lag": self.prev_lag,
            "prev_frac_lag": self.prev_frac_lag,
            "prev_lagblk": self.prev_lagblk,
            "prev_lagidx": self.prev_lagidx,
        }


def advance_lsf_state(st: LsfState, intf: int, stage1: int):
    m = intf != 0 and stage1 == st.prev_stage1
    if not m:
        st.prev_gain_idx = -1
        st.prev_filt_idx = -1
        st.prev_lag = -1
        st.prev_frac_lag = -1
        st.prev_lagblk = -1
        st.prev_lagidx = -1
    st.prev_stage1 = stage1
    st.prev_match = m
    st.have_prev = True


def decode_lsf(dec: RangeDecoder, tables, st: LsfState,
               config: int, intf: int, active: bool):
    if intf == 0:
        sel = 0
    elif st.prev_stage1 != 0:
        sel = 2
    else:
        sel = 1
    stage1 = dec.decode_cdf(tables["lsf_sel"][sel]) if active else 0
    m = intf != 0 and stage1 == st.prev_stage1
    if not m:
        st.prev_gain_idx = -1
        st.prev_filt_idx = -1
        st.prev_lag = -1
        st.prev_frac_lag = -1
    st.prev_stage1 = stage1
    if m:
        grid_cdf = tables["match1"] if stage1 != 0 \
            else tables["match1_alt"]
    else:
        grid_cdf = tables["match0_alt"] if stage1 != 0 \
            else tables["match0"]
    grid = dec.decode_cdf(grid_cdf)
    st.prev_match = m
    st.have_prev = True
    st2 = tables["stage2"][stage1][config][grid]
    stage2 = [dec.decode_cdf(st2[k]) for k in range(16)]
    extra = dec.decode_cdf(tables["extra"]) if active else 0
    return {"stage1": stage1, "grid": grid, "stage2": stage2,
            "extra": extra}


PULSE_COUNT_BYTE = [80, 160, 160, 16, 32, 32, 0, 0]


def mem8_static(addr: int) -> int:
    if 0xE8990 <= addr < 0xE8998:
        return PULSE_COUNT_BYTE[addr - 0xE8990]
    return 0


def split_3537(dec: RangeDecoder, cc, count: int,
               granularity: int) -> int:
    lo = min(count, granularity)
    min_split = max(count - granularity, 0)
    if lo < min_split:
        return -1
    if min_split == lo:
        return min_split
    n = (lo - min_split) + 2
    row = cc["split"][count - 1] if 1 <= count <= len(cc["split"]) \
        else []
    return dec.decode_cdf_window(row, min_split, n) + min_split


def decode_pulses(dec: RangeDecoder, cc, p2: int, p3: int,
                  p4: int, p6: int, s1: int):
    pulses = [0] * max(p2, 0)
    subfr = [0] * 4
    idx = p4 + s1
    b_byte = mem8_static((0xE8990 + (p6 * 3 + idx)) & MASK32)
    frame_len4k = b_byte * p2 // 320
    subfr_len16 = frame_len4k // p3
    pos_per_subfr = p2 // p3
    if p6 != 0:
        total = dec.decode_cdf(cc["n_pulse"][idx])
    else:
        length = frame_len4k & MASK32

        def tri_t(k: int) -> int:
            a = ((k + 2) & MASK32) * ((length + 1) & MASK32) & MASK32
            b = (((k - 1) & MASK32) * ((k + 131070) & MASK32)
                 & MASK32) >> 1
            return (a - b) & 0xFFFF

        ft = tri_t(length)
        if ft == 0:
            ft = 1
        val = dec.decode(ft)
        limit = (frame_len4k + 1) & MASK32
        prev_cum = 0
        k = 0
        while True:
            if k == limit:
                break
            cum = tri_t(k)
            if prev_cum <= val < cum:
                dec.update(prev_cum, cum, ft)
                break
            prev_cum = cum
            k += 1
        total = k
    split = [0] * 8
    if total != 0 and p3 == 2:
        s0 = split_3537(dec, cc, total, subfr_len16)
        if s0 != -1:
            split[0] = s0
            split[1] = total - s0
    elif total != 0:
        ssum = max(total - subfr_len16 * 2, 0)
        lo = max(total - 80, 0)
        if ssum < lo:
            return {"pulses": pulses, "subfr": subfr, "total": total}
        hi_bound = total - lo
        if ssum < hi_bound:
            n = (hi_bound - ssum) + 2
            row = cc["split"][total - 1] \
                if 1 <= total <= len(cc["split"]) else []
            ssum += dec.decode_cdf_window(row, ssum - lo, n)
        if ssum > 0:
            s0 = split_3537(dec, cc, ssum, subfr_len16)
            split[0] = s0
            split[1] = ssum - s0
        if ssum < total:
            s2 = split_3537(dec, cc, total - ssum, subfr_len16)
            split[2] = s2
            split[3] = (total - ssum) - s2
        if split[0] == -1 or split[2] == -1:
            split = [0] * 8
    take = max(0, min(p3, 4))
    subfr[:take] = split[:take]
    pos_list = []
    mag_list = []
    pulse_idx = -1
    for sub in range(p3):
        cnt = split[sub]
        if cnt <= 0:
            continue
        base_pos = pos_per_subfr * sub
        run_pos = base_pos
        pos = pos_per_subfr
        c = cnt
        k = 0
        while k < cnt:
            if pos < 0:
                break
            octv = (pos + 7) // 8
            max_samples = cc["runlen_max"][octv - 1]
            cmf = cc["runlen_cmfs"][octv - 1][c - 1]
            start = max_samples - pos
            m = dec.decode_cdf_window(cmf, start, pos + 1)
            if m > 0 or k == 0:
                pulse_idx += 1
                run_pos += m
                pos_list.append(run_pos)
                mag_list.append(1)
                pos -= m
            elif pulse_idx >= 0:
                mag_list[pulse_idx] += 1
            c -= 1
            k += 1
    num_pos = pulse_idx + 1
    if num_pos > 0:
        p = 0
        while p <= pulse_idx:
            nbits = num_pos - p
            if nbits >= 15:
                nbits = 15
            if nbits <= 0:
                break
            sym = dec.decode_raw_symbol(nbits)
            bitfield = (sym << (16 - nbits)) & MASK32
            end = p + nbits
            for q in range(p, end):
                sign = ((bitfield >> 14) & 2) - 1
                mag_list[q] *= sign
                bitfield = (bitfield << 1) & MASK32
            p = end
    for i in range(num_pos):
        pp = pos_list[i]
        if 0 <= pp < len(pulses):
            pulses[pp] = mag_list[i]
    return {"pulses": pulses, "subfr": subfr, "total": total}
