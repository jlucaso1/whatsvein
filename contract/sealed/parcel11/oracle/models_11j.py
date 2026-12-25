"""Independent models for parcel 11 slice 11j: MLow SILK VAD.

Written from the oracle file smpl_vad.rs at the pin, read not
executed. All arithmetic is i32 with wrapping where the oracle
wraps; division truncates toward zero as in Rust.
"""
from __future__ import annotations

PIN = "162a04aa152007cdb9f7fe817dfd8aa6381cc9d2"
CASES: list[dict] = []

INT32_MAX = 0x7FFF_FFFF
INT16_MAX = 0x7FFF
INT16_MIN = -0x8000
UINT8_MAX = 0xFF


def add(kind: str, desc: str, **kw) -> None:
    CASES.append({"kind": kind, "desc": desc, **kw})


def w32(v: int) -> int:
    m = v & 0xFFFF_FFFF
    return m - 0x1_0000_0000 if m >= 0x8000_0000 else m


def i16(v: int) -> int:
    m = v & 0xFFFF
    return m - 0x1_0000 if m >= 0x8000 else m


def sat16(a: int) -> int:
    return max(INT16_MIN, min(INT16_MAX, a))


def smulwb(a: int, b: int) -> int:
    return w32((a * i16(b)) >> 16)


def smlawb(a: int, b: int, c: int) -> int:
    return w32(a + ((b * i16(c)) >> 16))


def smulww(a: int, b: int) -> int:
    return w32((a * b) >> 16)


def smulbb(a: int, b: int) -> int:
    return w32(i16(a) * i16(b))


def smlabb(a: int, b: int, c: int) -> int:
    return w32(a + i16(b) * i16(c))


def add_pos_sat32(a: int, b: int) -> int:
    if ((a + b) & 0xFFFF_FFFF) & 0x8000_0000:
        return INT32_MAX
    return w32(a + b)


def div32(a: int, b: int) -> int:
    q = abs(a) // abs(b)
    return q if (a < 0) == (b < 0) else -q


def clz32(x: int) -> int:
    u = x & 0xFFFF_FFFF
    return 32 if u == 0 else 32 - u.bit_length()


def ror32(a: int, rot: int) -> int:
    u = a & 0xFFFF_FFFF
    r = rot & 31
    return w32(((u >> r) | (u << ((32 - r) & 31))) & 0xFFFF_FFFF)


def clz_frac(inp: int) -> tuple[int, int]:
    lz = clz32(inp)
    return lz, ror32(inp, 24 - lz) & 0x7F


def lin2log(in_lin: int) -> int:
    lz, frac = clz_frac(in_lin)
    return w32(smlawb(frac, w32(frac * (128 - frac)), 179)
               + ((31 - lz) << 7))


def sqrt_approx(x: int) -> int:
    if x <= 0:
        return 0
    lz, frac = clz_frac(x)
    y = 32768 if lz & 1 else 46214
    y >>= lz >> 1
    return smlawb(y, y, smulbb(213, frac))


def sigm_q15(in_q5: int) -> int:
    slope = [237, 153, 73, 30, 12, 7]
    pos = [16384, 23955, 28861, 31213, 32178, 32548]
    neg = [16384, 8812, 3906, 1554, 589, 219]
    if in_q5 < 0:
        v = w32(-in_q5)
        if v >= 6 * 32:
            return 0
        ind = v >> 5
        return w32(neg[ind] - smulbb(slope[ind], v & 0x1F))
    if in_q5 >= 6 * 32:
        return 32767
    ind = in_q5 >> 5
    return w32(pos[ind] + smulbb(slope[ind], in_q5 & 0x1F))


def rshift_round(a: int, shift: int) -> int:
    if shift == 1:
        return (a >> 1) + (a & 1)
    return ((a >> (shift - 1)) + 1) >> 1


N_BANDS = 4
TILT_WEIGHTS = [30000, 6000, -12000, -12000]
A_FB1_20 = 3894 << 1
A_FB1_21 = -29322
DTX_THRES_Q8 = 12


class VadState:
    def __init__(self) -> None:
        self.ana_state = [0, 0]
        self.ana_state1 = [0, 0]
        self.ana_state2 = [0, 0]
        self.xnrg_subfr = [0] * N_BANDS
        self.noise_level_bias = [max(50 // (b + 1), 1)
                                 for b in range(N_BANDS)]
        self.nl = [100 * b for b in self.noise_level_bias]
        self.inv_nl = [INT32_MAX // n for n in self.nl]
        self.counter = 15
        self.hp_state = 0
        self.noise_lvl_update_speed = 0
        self.non_binariness = 0
        self.highpass_sharpness = 0
        self.remaining_dtx_hangover = 60
        self.hangover_ms = 60

    def snapshot(self) -> dict:
        return {
            "ana_state": list(self.ana_state),
            "ana_state1": list(self.ana_state1),
            "ana_state2": list(self.ana_state2),
            "xnrg_subfr": list(self.xnrg_subfr),
            "nl": list(self.nl),
            "inv_nl": list(self.inv_nl),
            "noise_level_bias": list(self.noise_level_bias),
            "counter": self.counter,
            "hp_state": self.hp_state,
            "remaining_dtx_hangover": self.remaining_dtx_hangover,
            "hangover_ms": self.hangover_ms,
        }

    def filt_hp(self, x: list[int], b_q16: int, a_neg_q16: int,
                length: int) -> None:
        for i in range(length):
            inval = smulwb(b_q16, x[i])
            outval = sat16(w32(self.hp_state - inval))
            self.hp_state = smlawb(inval, a_neg_q16, outval)
            x[i] = outval

    @staticmethod
    def ana_filt_bank_1(inp, s, out_l, out_h, n):
        for k in range(n >> 1):
            in32 = w32(inp[2 * k] << 10)
            y = w32(in32 - s[0])
            x = smlawb(y, y, A_FB1_21)
            out_1 = w32(s[0] + x)
            s[0] = w32(in32 + x)
            in32 = w32(inp[2 * k + 1] << 10)
            y = w32(in32 - s[1])
            x = smulwb(y, A_FB1_20)
            out_2 = w32(s[1] + x)
            s[1] = w32(in32 + x)
            out_l[k] = sat16(rshift_round(w32(out_2 + out_1), 11))
            out_h[k] = sat16(rshift_round(w32(out_2 - out_1), 11))

    @staticmethod
    def ana_filt_bank_1_inplace(x, hi_off, s, n):
        for k in range(n >> 1):
            in32 = w32(x[2 * k] << 10)
            y = w32(in32 - s[0])
            xx = smlawb(y, y, A_FB1_21)
            out_1 = w32(s[0] + xx)
            s[0] = w32(in32 + xx)
            in32 = w32(x[2 * k + 1] << 10)
            y = w32(in32 - s[1])
            xx = smulwb(y, A_FB1_20)
            out_2 = w32(s[1] + xx)
            s[1] = w32(in32 + xx)
            x[hi_off + k] = sat16(rshift_round(w32(out_2 - out_1), 11))
            x[k] = sat16(rshift_round(w32(out_2 + out_1), 11))

    def get_noise_levels(self, p_x):
        if self.counter < 1000:
            min_coef = div32(INT16_MAX, (self.counter >> 4) + 1)
            self.counter += 1
        else:
            min_coef = 0
        for b in range(N_BANDS):
            nl = self.nl[b]
            nrg = add_pos_sat32(p_x[b], self.noise_level_bias[b])
            inv_nrg = div32(INT32_MAX, nrg)
            if nrg > w32(nl << 3):
                coef = 1024 >> 3
            elif nrg < nl:
                coef = 1024
            else:
                coef = smulwb(smulww(inv_nrg, nl), 1024 << 1)
            coef = div32(w32(coef * (100 + self.noise_lvl_update_speed)),
                         100)
            coef = max(coef, min_coef)
            self.inv_nl[b] = smlawb(self.inv_nl[b],
                                    w32(inv_nrg - self.inv_nl[b]), coef)
            self.nl[b] = min(div32(INT32_MAX, self.inv_nl[b]),
                             0x00FF_FFFF)

    def get_sa_q8(self, p_in, framelen):
        dec_fl1 = framelen >> 1
        dec_fl2 = framelen >> 2
        dec_fl3 = framelen >> 3
        x_offset = [0, dec_fl3 + dec_fl2, 0, 0]
        x_offset[2] = x_offset[1] + dec_fl3
        x_offset[3] = x_offset[2] + dec_fl2
        x = [0] * (x_offset[3] + dec_fl1)
        lo = [0] * x_offset[3]
        hi = [0] * dec_fl1
        s = list(self.ana_state)
        self.ana_filt_bank_1(p_in, s, lo, hi, framelen)
        self.ana_state = s
        x[:x_offset[3]] = lo
        x[x_offset[3]:] = hi
        s = list(self.ana_state1)
        self.ana_filt_bank_1_inplace(x, x_offset[2], s, dec_fl1)
        self.ana_state1 = s
        s = list(self.ana_state2)
        self.ana_filt_bank_1_inplace(x, x_offset[1], s, dec_fl2)
        self.ana_state2 = s
        a_neg_q16 = div32(w32(53084 * (100 - self.highpass_sharpness)),
                          100)
        b_q16 = div32(65536 + a_neg_q16, 2)
        lo = x[:dec_fl3]
        self.filt_hp(lo, b_q16, a_neg_q16, dec_fl3)
        x[:dec_fl3] = lo
        xnrg = [0] * N_BANDS
        for b in range(N_BANDS):
            dec = framelen >> min(N_BANDS - b, N_BANDS - 1)
            dec_subfr_len = dec >> 2
            offset = 0
            xnrg[b] = self.xnrg_subfr[b]
            sum_squared = 0
            for sub in range(4):
                sum_squared = 0
                for i in range(dec_subfr_len):
                    x_tmp = x[x_offset[b] + i + offset] >> 3
                    sum_squared = smlabb(sum_squared, x_tmp, x_tmp)
                if sub < 3:
                    xnrg[b] = add_pos_sat32(xnrg[b], sum_squared)
                else:
                    xnrg[b] = add_pos_sat32(xnrg[b], sum_squared >> 1)
                offset += dec_subfr_len
            self.xnrg_subfr[b] = sum_squared
        self.get_noise_levels(xnrg)
        sum_squared = 0
        input_tilt = 0
        for b in range(N_BANDS):
            speech_nrg = w32(xnrg[b] - self.nl[b])
            if speech_nrg > 0:
                if xnrg[b] & w32(0xFF80_0000) == 0:
                    ratio_q8 = div32(w32(xnrg[b] << 8), self.nl[b] + 1)
                else:
                    ratio_q8 = div32(xnrg[b], (self.nl[b] >> 8) + 1)
                snr_q7 = w32(lin2log(ratio_q8) - 8 * 128)
                sum_squared = smlabb(sum_squared, snr_q7, snr_q7)
                if speech_nrg < (1 << 20):
                    snr_q7 = smulwb(w32(sqrt_approx(speech_nrg) << 6),
                                    snr_q7)
                input_tilt = smlawb(input_tilt, TILT_WEIGHTS[b], snr_q7)
        sum_squared = div32(sum_squared, N_BANDS)
        p_snr_db_q7 = i16(w32(3 * sqrt_approx(sum_squared)))
        factor = div32(w32(45000 * (150 - self.non_binariness)), 150)
        sa_q15 = sigm_q15(w32(smulwb(factor, p_snr_db_q7) - 128))
        return min(sa_q15 >> 7, UINT8_MAX)

    def process_packet(self, pcm, framelen):
        if len(pcm) < 3 * framelen:
            return {"sa_q8": [0, 0, 0],
                    "vad_results": [0.0, 0.0, 0.0],
                    "coded_as_active_voice": False,
                    "speech_detected": False}
        sa = []
        types = []
        for i in range(3):
            frame = list(pcm[i * framelen:(i + 1) * framelen])
            v = self.get_sa_q8(frame, framelen)
            sa.append(v)
            types.append("active" if v > DTX_THRES_Q8 else "inactive")
        coded = False
        speech = False
        for i in range(3):
            if types[i] == "active":
                self.remaining_dtx_hangover = self.hangover_ms
                speech = True
            elif self.remaining_dtx_hangover > 0:
                types[i] = "hangover"
                self.remaining_dtx_hangover -= 20
            if types[i] != "inactive":
                coded = True
        return {"sa_q8": sa,
                "vad_results": [v / 256.0 for v in sa],
                "coded_as_active_voice": coded,
                "speech_detected": speech}
