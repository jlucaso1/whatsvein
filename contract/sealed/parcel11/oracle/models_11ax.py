"""Independent model for parcel 11 slice 11ax: MLow
PCM diff budget after the decoder HP lag arithmetic
mean and rate-dependent excitation tilt correction.

Frames and reference PCM are the oracle testdata records
at the pin, read not executed, shared with slices
11as/11au. Bounds are measured on the candidate with
headroom and are tighter than the 11au budget on every
stream. Audit summary: f32 rounding inside recursive
synthesis and scalar gain/harmonic/lag tuning all sit
at sharp optima, so the remaining error is excitation
fine structure plus the unvoiced-onset first subframe;
sample-exact PCM is not claimed. The switch low segment
is packets 30..79 (samples 28800..76800), the low-rate
window of the rate-switch stream.
"""
from __future__ import annotations

from models_11ar import (LOW_FRAMES, LOW_REF,
    MS120_FRAMES, MS120_REF, PIN, SWITCH_FRAMES,
    SWITCH_REF)

# stream -> (max_abs_lsb <, mean_abs_lsb <, rms_lsb <,
#            exact_fraction >)
BOUNDS = {
    "low": (3800.0, 34.0, 64.0, 0.068),
    "ms120": (210.0, 49.0, 61.0, 0.0102),
    "switch": (1150.0, 29.0, 45.0, 0.084),
}

# switch low-rate segment mean_abs_lsb bound
LOWSEG_MEAN = 30.0
