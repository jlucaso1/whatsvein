"""Independent models for parcel 11 slice 11o: MLow pitch decode.

Written from the oracle file smpl_pitch.rs at the pin, read not
executed. The contour heap window and CC gain tables are
explicit inputs in logical form.
"""
from __future__ import annotations

from models_11n import LsfState, RangeDecoder

PIN = "162a04aa152007cdb9f7fe817dfd8aa6381cc9d2"
CASES: list[dict] = []


def add(kind: str, desc: str, **kw) -> None:
    CASES.append({"kind": kind, "desc": desc, **kw})


def decode_pitch(dec: RangeDecoder, tables, cc, st: LsfState,
                 p3: int, p6: int, subfr_counts):
    res = {
        "gain_idx": [0] * 4,
        "filt_idx": [-1] * 4,
        "lag": 0,
        "contour": 0,
        "sample_lag_q6": [0] * 8,
        "num_seg": 0,
        "int_lag_q6": [0] * 4,
        "block_lags": [0] * 8,
        "num_subfr": 0,
    }
    gain_accum = 0
    for sf in range(min(p3, 4)):
        cnt = subfr_counts[sf]
        rows = cc["acbgain_lr"] if p6 != 0 else cc["acbgain_hr"]
        gi = dec.decode_cdf(rows[st.prev_gain_idx + 1])
        res["gain_idx"][sf] = gi
        st.prev_gain_idx = gi
        weights = cc["weights_lr"] if p6 != 0 else cc["weights_hr"]
        w0, w2 = weights[gi]
        gain_accum += w0 + 2 * w2
        if cnt > 0:
            if st.prev_filt_idx == -1:
                fi = dec.decode_cdf(cc["fcbgain_v"])
            else:
                start = 34 - 1 - st.prev_filt_idx
                fi = dec.decode_cdf(
                    cc["fcbgain_v_delta"][start:start + 35])
            res["filt_idx"][sf] = fi
            st.prev_filt_idx = fi
    avg_gain = gain_accum // p3 if gain_accum >= 0 else \
        -((-gain_accum) // p3)
    num_contours = tables["num_contours"]
    if st.prev_lag < 0:
        lag = dec.decode_cdf(
            tables["lag_cdf"][:max(num_contours + 1, 0)])
    else:
        di = dec.decode_cdf(tables["delta_cmfs"][st.prev_lag][:10])
        lo, hi = tables["delta_bounds"][di]
        r_n = (hi - lo) + 2
        if r_n < 2:
            res["lag"] = -1
            return res
        sym = dec.decode_cdf_window(tables["lag_cdf"], lo, r_n)
        lag = sym + lo
    target = lag + 1
    contour = -1
    for i in range(217):
        if tables["contour_map"][i] == target:
            contour = i
            break
    res["lag"] = lag
    res["contour"] = contour
    if contour < 0 or contour >= num_contours:
        return res
    ctr = tables["contours"][contour]
    base_lag = ctr["lags"][0]
    cur_lag2 = base_lag
    read_fine = True
    if st.prev_lag >= 0:
        delta = base_lag - st.prev_lag
        if -1 <= delta < 3:
            read_fine = False
    subfr_w = 0
    if read_fine:
        sym = decode_64_fine_sym(dec)
        cur_lag2 = (base_lag << 6) + sym
        st.prev_frac_lag = cur_lag2
        st.prev_lag = base_lag
        for _ in range(ctr["seglens"][0]):
            if subfr_w < 4:
                res["int_lag_q6"][subfr_w] = cur_lag2
            if subfr_w < 8:
                res["block_lags"][subfr_w] = cur_lag2
            subfr_w += 1
        if subfr_w < 4:
            res["int_lag_q6"][subfr_w] = cur_lag2
        if subfr_w < 8:
            res["block_lags"][subfr_w] = cur_lag2
    cnt2 = ctr["seg_count"]
    if avg_gain >= 10007:
        seg_sel = 1 if avg_gain < 14085 else 2
    else:
        seg_sel = 0
    l3 = st.prev_frac_lag
    l2 = cur_lag2
    start_seg = 1 if read_fine else 0
    res["num_seg"] = cnt2
    for seg in range(start_seg, cnt2):
        seg_lag = ctr["lags"][seg]
        nl2 = ((l2 << 6) - l3) + ((seg_lag - l2) << 6)
        sym = dec.decode_cdf_window(
            tables["frac"][seg_sel], nl2 + 127, 65)
        l3 = sym + st.prev_frac_lag + nl2
        if seg < 8:
            res["sample_lag_q6"][seg] = l3
        for _ in range(ctr["seglens"][seg]):
            if subfr_w < 4:
                res["int_lag_q6"][subfr_w] = l3
            if subfr_w < 8:
                res["block_lags"][subfr_w] = l3
            subfr_w += 1
        l2 = seg_lag
        st.prev_frac_lag = l3
        st.prev_lag = seg_lag
    res["num_subfr"] = subfr_w
    return res


def decode_64_fine_sym(dec: RangeDecoder) -> int:
    dec.ext = dec.rng >> 6
    if dec.ext == 0:
        dec.err = 1
        dec.ext = 1
        return 0
    s = dec.val // dec.ext
    raw = 63 - s
    sym = 0 if raw < 0 else 64 if raw > 64 else raw
    dec.update(sym, sym + 1, 64)
    return sym
