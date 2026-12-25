"""Independent model for parcel 11 slice 11am: MLow codec
shells over the embedded tables.

TOC expectations are the oracle silence test records at
the pin, read not executed.
"""
from __future__ import annotations

PIN = "162a04aa152007cdb9f7fe817dfd8aa6381cc9d2"
SILENCE_FIRST_TOC = 0x12
SILENCE_SETTLED_TOC = 0x10
TONE_TOC = 0x50
