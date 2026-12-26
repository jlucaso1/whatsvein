"""Independent model for parcel 11 slice 11au: MLow
PCM diff budget after the low-rate pitch-sharpening
coefficient correction and f32 state rounding.

Frames and reference PCM are the oracle testdata records
at the pin, read not executed, shared with slice 11as.
Bounds are measured on the candidate with headroom and
are tighter than the 11as budget on every stream the
correction touches. The remaining error is the
excitation fine structure the oracle algorithm does not
reproduce against the shipped engine; sample-exact PCM
is not claimed. The switch low segment is packets
30..79 (samples 28800..76800), the low-rate window of
the rate-switch stream.
"""
from __future__ import annotations

from models_11ar import (LOW_FRAMES, LOW_REF,
    MS120_FRAMES, MS120_REF, PIN, SWITCH_FRAMES,
    SWITCH_REF)

# stream -> (max_abs_lsb <, mean_abs_lsb <, rms_lsb <,
#            exact_fraction >)
BOUNDS = {
    "low": (3900.0, 36.0, 68.0, 0.065),
    "ms120": (220.0, 53.0, 65.0, 0.01),
    "switch": (1200.0, 31.0, 48.0, 0.08),
}

# switch low-rate segment mean_abs_lsb bound
LOWSEG_MEAN = 32.0
