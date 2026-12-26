"""Independent model for parcel 11 slice 11as: MLow
PCM per-sample diff budget against shipped-engine
references.

Frames and reference PCM are the oracle testdata records
at the pin, read not executed, shared with slice 11ar.
Bounds are measured on the candidate with headroom; they
quantify the remaining distance to sample-exact PCM
(mean error tens of s16 LSB, exact-sample fraction under
a tenth), they do not claim it.
"""
from __future__ import annotations

from models_11ar import (LOW_FRAMES, LOW_REF,
    MS120_FRAMES, MS120_REF, PIN, SWITCH_FRAMES,
    SWITCH_REF)

# stream -> (max_abs_lsb <, mean_abs_lsb <, rms_lsb <,
#            exact_fraction >, within1_fraction >)
BOUNDS = {
    "low": (4000.0, 60.0, 95.0, 0.06, 0.11),
    "ms120": (220.0, 55.0, 66.0, 0.01, 0.025),
    "switch": (1200.0, 40.0, 64.0, 0.08, 0.15),
}
