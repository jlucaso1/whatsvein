"""Independent model for parcel 11 slice 11ak: MLow
embedded table payloads and real-table assembly.

Digests are over the oracle testdata .bin payloads at the
pin, read not executed.
"""
from __future__ import annotations

PIN = "162a04aa152007cdb9f7fe817dfd8aa6381cc9d2"

BLOBS = {
    "lsf": (30359, 8775566892341001636),
    "pitch": (2362, 17778278116147676833),
    "cc": (2150, 13050520737243317863),
}


def fnv1a(data):
    h = 0xCBF29CE484222325
    for b in data:
        h ^= b
        h = (h * 0x100000001B3) & 0xFFFFFFFFFFFFFFFF
    return h
