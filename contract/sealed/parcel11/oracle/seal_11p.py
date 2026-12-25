#!/usr/bin/env python3
"""Seal parcel 11 slice 11p, append-only after P11-3597.

Cases are computed by models_11p.py independently of the
candidate. The first 3597 checks must stay byte-identical
in id/kind/desc; this script refuses to seal over a
different prefix.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from models_11p import (
    CASES, G_CLK, G_PITCH, HDR_CONTOUR_MAP, HDR_DELTA_CDF,
    HDR_FRAC_BASE, HDR_LAG_CDF, PCFG, PIN, add,
    build_contour_window, build_pitch_tables, build_smpl_mem,
    dcmf_to_cmf, mem_cdf_at, mem_cdf_bytes, mem_i16,
    mem_i32, mem_u8, mem_u16, mem_u32,
    pitch_tables_checksum,
)

ROOT = Path(__file__).resolve().parents[4]
CONTRACT = ROOT / "contract" / "sealed" / "parcel11"
PREFIX = 3597
SLICES = ("11a+11b+11c+11d+11e+11f+11g+11h+11i+11j+11k"
          "+11l+11m+11n+11o+11p")
GOLDEN = 0x21CE965D809C8048

# Real pitch seed fields from the oracle pitch_seed.bin
# at the pin (zlib/protobuf decoded once, read not
# executed); the build seals against the oracle golden
# checksum 0x21ce965d809c8048.
REAL_SEED = {
    "blocksegs_bitstream": [170, 179, 85, 224, 235, 28, 117, 50, 232, 211, 127, 120, 41, 24, 75, 252, 175, 221, 189, 151, 40, 253, 142, 77, 115, 182, 44, 0, 10, 47, 67, 163, 173, 34, 225, 62, 63, 95, 158, 187, 137, 254, 206, 41, 6, 34, 236, 206, 191, 181, 240, 66, 80, 96, 227, 148, 223, 85, 44, 42, 245, 229, 228, 234, 137, 79, 98, 237, 77, 94, 177, 171, 23, 226, 23, 142, 246, 227, 200, 79, 36, 244, 24, 36, 20, 114, 255, 141, 144, 145, 173, 67, 169, 6, 21, 66, 123, 129, 61, 184, 231, 43, 19, 18, 55, 204, 84, 183, 247, 220, 243, 164, 155, 207, 140, 108, 242, 177, 109, 247, 187, 227, 210, 51, 42, 122, 19, 216, 18, 185, 154, 89, 72, 182, 105, 30, 149, 16, 108, 25, 211, 175, 154, 21, 19, 91, 31, 70, 88, 189, 143, 217, 136, 225, 222, 235, 231, 64, 101, 32, 171, 41, 187, 229, 132, 222, 166, 17, 155, 99, 67, 186, 69, 127, 200, 240, 234, 10, 5, 86, 58, 21, 187, 48, 122, 52, 98, 4, 94, 52, 165, 113, 70, 188, 246, 197, 30, 2, 9, 124, 244, 138, 253, 163, 224, 135, 38, 162, 58, 147, 193, 90, 206, 242, 74, 10, 23, 45, 177, 101, 138, 113, 9, 129, 122, 106, 77, 207, 160, 55, 175, 83, 158, 228, 171, 93, 171, 162, 64, 178, 27, 165, 57, 65, 44, 133, 116, 80, 27, 21, 137, 39, 226, 148, 243, 13, 44, 30, 217, 19, 252, 220, 131, 209, 46, 240, 95, 192, 37, 169, 251, 66, 220, 154, 64, 228, 199, 213, 235, 178, 14, 102, 62, 170, 178, 210, 231, 134, 43, 44, 157, 127, 221, 226, 237, 94, 162, 112, 236, 27, 238, 231, 175, 25, 244, 248, 149, 209, 106, 151, 237, 17, 104, 39, 90, 224, 160, 221, 94, 176, 126, 169, 166, 245, 45, 30, 150, 2, 249, 141, 36, 176, 105, 230, 98, 35, 232, 104, 75, 47, 95, 245, 53, 123, 250, 122, 143, 216, 46, 210, 200, 77, 51, 128, 32, 149, 128, 238, 121, 226, 241, 35, 87, 220, 186, 180, 231, 159, 13, 199, 247, 177, 240, 40, 39, 21, 23, 136, 50, 194, 101, 249, 203, 207, 133, 116, 26, 81, 41, 112, 79, 8, 144, 244, 146, 254, 144, 165, 203, 251, 126, 132, 211, 47, 220, 169, 167, 66, 186, 73, 134, 86, 133, 42, 102, 239, 17, 50, 90, 17, 78, 124, 93, 120, 49, 116, 165, 141, 196, 96, 172, 215, 153, 22, 39, 122, 149, 116, 88, 114, 175, 70, 56, 206, 48, 185, 8, 233, 254, 135, 241, 185, 225, 94, 234, 195, 36, 75, 136, 125, 41, 254, 141, 215, 30, 35, 51, 215, 7, 214, 63, 84, 215, 24, 173, 139, 182, 75, 199, 189, 97, 22, 152, 255, 10, 156, 169, 56, 236, 145, 115, 81, 33, 127, 216, 1, 158, 162, 30, 82, 46, 67, 185, 3, 195, 181, 132, 64, 68, 58, 214, 71, 242, 24, 236, 169, 117, 93, 139, 73, 71, 58, 106, 130, 195, 217, 126, 132, 6, 100, 48, 66, 19, 248, 24, 208, 34, 184, 197, 177, 205, 148, 93, 25, 67, 64, 186, 237, 25, 233, 5, 112, 57, 174, 17, 162, 141, 204, 87, 59, 244, 40, 216, 188, 135, 0, 233, 48, 95, 14, 255, 210, 212, 219, 97, 132, 47, 149, 53, 209, 34, 183, 177, 91, 75, 28, 231, 38, 55, 17, 45, 90, 5, 30, 163, 167, 87, 32, 18, 155, 24, 82, 226, 140, 22, 232, 186, 254, 53, 40, 212, 16, 175, 4, 150, 11, 64, 14, 58, 90, 190, 69, 158, 125, 4, 59, 133, 7, 219, 76, 67, 107, 190, 235, 115, 73, 209, 21, 182, 7, 186, 99, 168, 183, 110, 22, 155, 182, 68, 211, 201, 107, 235, 171, 128, 199, 181, 186, 128, 23, 163, 51, 48, 104, 121, 34, 30, 247, 67, 205, 102, 247, 22, 254, 255, 220],
    "blocksegs2idx": [1, 17, 33, 49, 50, 2, 34, 3, 4, 5, 21, 6, 7, 8, 9, 25, 10, 11, 12, 13, 29, 14, 15, 47, 16, 48, 18, 19, 20, 22, 23, 24, 26, 27, 28, 30, 31, 45, 32, 35, 36, 37, 38, 39, 40, 41, 42, 43, 44, 46, 51, 59, 105, 121, 52, 53, 54, 55, 56, 57, 58, 60, 61, 62, 63, 64, 65, 66, 67, 68, 69, 70, 71, 72, 73, 74, 75, 106, 76, 107, 77, 78, 93, 79, 80, 81, 82, 97, 83, 84, 85, 86, 101, 87, 88, 89, 120, 90, 91, 109, 92, 94, 95, 96, 98, 99, 100, 102, 103, 104, 108, 110, 111, 112, 113, 114, 115, 116, 117, 118, 119, 122, 126, 156, 123, 124, 125, 127, 128, 129, 130, 131, 132, 133, 134, 135, 136, 137, 138, 139, 140, 141, 142, 143, 144, 145, 146, 147, 148, 149, 150, 151, 152, 153, 154, 155, 157, 160, 167, 158, 173, 159, 161, 162, 163, 164, 165, 166, 168, 169, 170, 171, 172, 174, 175, 176, 177, 178, 179, 180, 181, 182, 186, 200, 183, 184, 194, 185, 187, 188, 189, 190, 191, 192, 193, 195, 196, 197, 198, 199, 201, 208, 202, 203, 204, 205, 206, 207, 209, 210, 211, 212, 213, 214, 215, 216, 217],
    "blocksegs_ix": [0, 5, 5, 2, 7, 1, 8, 1, 9, 2, 11, 1, 12, 1, 13, 1, 14, 2, 16, 1, 17, 1, 18, 1, 19, 2, 21, 1, 22, 2, 24, 2, 26, 1, 27, 1, 28, 1, 29, 1, 30, 1, 31, 1, 32, 1, 33, 1, 34, 1, 35, 1, 36, 2, 38, 1, 39, 1, 40, 1, 41, 1, 42, 1, 43, 1, 44, 1, 45, 1, 46, 1, 47, 1, 48, 1, 49, 1, 50, 4, 54, 1, 55, 1, 56, 1, 57, 1, 58, 1, 59, 1, 60, 1, 61, 1, 62, 1, 63, 1, 64, 1, 65, 1, 66, 1, 67, 1, 68, 1, 69, 1, 70, 1, 71, 1, 72, 1, 73, 1, 74, 1, 75, 1, 76, 2, 78, 2, 80, 1, 81, 2, 83, 1, 84, 1, 85, 1, 86, 2, 88, 1, 89, 1, 90, 1, 91, 2, 93, 1, 94, 1, 95, 2, 97, 1, 98, 2, 100, 1, 101, 1, 102, 1, 103, 1, 104, 1, 105, 1, 106, 1, 107, 1, 108, 1, 109, 1, 110, 1, 111, 1, 112, 1, 113, 1, 114, 1, 115, 1, 116, 1, 117, 1, 118, 1, 119, 1, 120, 1, 121, 3, 124, 1, 125, 1, 126, 1, 127, 1, 128, 1, 129, 1, 130, 1, 131, 1, 132, 1, 133, 1, 134, 1, 135, 1, 136, 1, 137, 1, 138, 1, 139, 1, 140, 1, 141, 1, 142, 1, 143, 1, 144, 1, 145, 1, 146, 1, 147, 1, 148, 1, 149, 1, 150, 1, 151, 1, 152, 1, 153, 1, 154, 1, 155, 1, 156, 3, 159, 2, 161, 1, 162, 1, 163, 1, 164, 1, 165, 1, 166, 1, 167, 1, 168, 1, 169, 1, 170, 1, 171, 1, 172, 1, 173, 1, 174, 1, 175, 1, 176, 1, 177, 1, 178, 1, 179, 1, 180, 1, 181, 3, 184, 1, 185, 2, 187, 1, 188, 1, 189, 1, 190, 1, 191, 1, 192, 1, 193, 1, 194, 1, 195, 1, 196, 1, 197, 1, 198, 1, 199, 1, 200, 2, 202, 1, 203, 1, 204, 1, 205, 1, 206, 1, 207, 1, 208, 1, 209, 1, 210, 1, 211, 1, 212, 1, 213, 1, 214, 1, 215, 1, 216, 1],
    "firstblock_range": [0, 49, 50, 120, 121, 155, 156, 180, 181, 199, 200, 207, 208, 211, 212, 214, 215, 216],
    "blockseg_idx_dcmf": [65, 8, 7, 6, 6, 5, 6, 5, 13, 5, 6, 5, 18, 6, 22, 19, 96, 8, 6, 7, 7, 5, 6, 6, 17, 5, 6, 6, 26, 5, 23, 26, 96, 8, 7, 7, 7, 5, 7, 7, 23, 5, 6, 5, 21, 6, 20, 21, 25, 25, 255, 12, 12, 10, 31, 8, 34, 30, 160, 11, 10, 9, 9, 5, 8, 7, 17, 5, 6, 6, 25, 8, 24, 22, 19, 16, 6, 17, 5, 5, 5, 12, 7, 7, 5, 7, 8, 6, 9, 22, 17, 5, 16, 5, 5, 5, 14, 8, 7, 5, 7, 9, 6, 9, 52, 22, 20, 5, 18, 5, 5, 5, 16, 9, 9, 5, 8, 8, 7, 8, 65, 133, 9, 30, 32, 102, 9, 8, 10, 28, 7, 28, 33, 28, 24, 9, 21, 9, 11, 11, 20, 19, 7, 16, 6, 6, 5, 14, 6, 7, 5, 8, 9, 9, 9, 70, 138, 35, 15, 92, 9, 25, 28, 24, 24, 11, 112, 9, 9, 12, 27, 8, 14, 30, 18, 19, 6, 20, 11, 10, 10, 117, 32, 31, 15, 75, 11, 26, 26, 19, 20, 11, 21, 12, 8, 21, 14, 9, 10, 84, 87, 32, 28, 15, 20, 22, 11, 58, 68, 30, 27, 14, 64, 26, 26, 58, 24],
    "delta_lag_dcmfs": [255, 219, 184, 157, 141, 131, 124, 118, 115, 114, 113, 111, 110, 109, 107, 104, 101, 101, 103, 105, 106, 107, 106, 104, 102, 101, 100, 100, 100, 98, 98, 100, 100, 100, 100, 101, 99, 99, 98, 98, 98, 96, 95, 96, 97, 96, 95, 96, 94, 94, 93, 93, 93, 93, 92, 92, 92, 92, 90, 90, 89, 91, 98, 113, 114, 94, 83, 77, 73, 70, 68, 68, 67, 67, 66, 65, 64, 64, 63, 62, 62, 63, 62, 62, 61, 62, 61, 61, 61, 62, 61, 62, 62, 63, 64, 65, 64, 65, 66, 68, 68, 69, 70, 72, 73, 76, 75, 77, 78, 81, 82, 86, 87, 89, 91, 95, 96, 100, 102, 108, 110, 119, 122, 134, 142, 162, 196, 251, 209, 181, 162, 154, 141, 136, 126, 123, 114, 113, 108, 105, 100, 98, 93, 92, 87, 85, 83, 82, 78, 76, 74, 74, 71, 70, 67, 67, 66, 64, 64, 63, 61, 62, 60, 60, 59, 58, 57, 57, 58, 57, 57, 56, 55, 55, 55, 56, 57, 57, 57, 57, 58, 59, 60, 59, 59, 60, 62, 64, 67, 74, 88, 103, 94, 89, 88, 88, 88, 89, 90, 92, 93, 93, 93, 93, 93, 94, 93, 92, 93, 93, 92, 90, 89, 91, 93, 93, 92, 92, 89, 87, 88, 89, 89, 89, 89, 92, 93, 92, 91, 91, 89, 90, 92, 92, 90, 89, 90, 92, 92, 94, 94, 94, 95, 97, 98, 97, 96, 97, 97, 98, 100, 104, 108, 111, 111, 112, 108, 104, 103, 103, 102, 102, 102, 101, 99, 100, 100, 101, 104, 106, 104, 102, 101, 100, 99, 99, 100, 103, 105, 103, 102, 102, 102, 101, 100, 101, 101, 101, 99, 97, 94, 93, 93, 93, 95, 96, 98, 99, 98, 97, 95, 92, 92, 94, 96, 98, 98, 97, 96, 96, 96, 98, 102, 108, 115, 124, 134, 148, 159, 161, 144, 125, 113, 103, 96, 92, 90, 90, 89, 87, 85, 84, 82, 82, 81, 81, 82, 83, 83, 83, 80, 78, 77, 75, 74, 75, 76, 77, 79, 79, 78, 78, 79, 80, 80, 79, 78, 76, 75, 75, 75, 74, 72, 70, 69, 69, 68, 68, 68, 69, 69, 68, 67, 66, 65, 64, 65, 64, 63, 62, 63, 65, 67, 58, 51, 44, 40, 38, 37, 37, 35, 34, 33, 33, 33, 32, 31, 31, 31, 30, 30, 31, 31, 30, 30, 30, 30, 30, 30, 31, 32, 32, 33, 33, 34, 34, 34, 35, 36, 36, 37, 38, 40, 40, 41, 42, 44, 45, 47, 49, 51, 53, 55, 57, 61, 64, 68, 71, 76, 81, 89, 96, 109, 124, 152, 198, 255, 243, 204, 170, 149, 130, 118, 107, 99, 92, 87, 80, 76, 71, 68, 64, 62, 58, 56, 53, 51, 49, 48, 46, 45, 43, 42, 41, 41, 39, 39, 38, 37, 37, 37, 36, 36, 35, 34, 34, 34, 34, 35, 34, 34, 33, 34, 35, 36, 36, 37, 38, 38, 39, 40, 40, 41, 41, 42, 44, 46, 49, 53, 58, 64, 66, 66, 67, 68, 70, 71, 69, 68, 70, 72, 72, 71, 71, 71, 71, 71, 71, 71, 69, 67, 67, 68, 68, 69, 69, 70, 69, 69, 69, 69, 69, 68, 68, 67, 67, 68, 69, 71, 71, 71, 71, 72, 73, 73, 73, 72, 71, 71, 71, 71, 71, 72, 72, 74, 76, 78, 80, 81, 80, 80, 82, 87, 91, 93, 89, 85, 82, 81, 81, 83, 85, 87, 89, 91, 93, 95, 96, 98, 99, 97, 95, 93, 93, 94, 96, 98, 99, 99, 99, 97, 96, 96, 96, 96, 95, 92, 90, 89, 87, 86, 84, 82, 81, 81, 82, 83, 82, 82, 81, 81, 81, 81, 81, 82, 82, 83, 84, 87, 89, 92, 96, 100, 105, 111, 119, 129, 137, 122, 112, 99, 89, 82, 77, 73, 71, 69, 67, 65, 63, 62, 60, 59, 58, 58, 59, 59, 59, 60, 60, 59, 58, 56, 54, 53, 53, 54, 55, 57, 58, 58, 57, 56, 54, 54, 53, 52, 51, 49, 49, 48, 48, 47, 46, 47, 47, 47, 46, 46, 45, 44, 43, 42, 41, 39, 37, 36, 36, 37, 37, 36, 33, 26, 21, 17, 16, 14, 13, 13, 11, 11, 11, 11, 10, 10, 10, 9, 9, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 11, 11, 11, 11, 11, 12, 12, 13, 13, 14, 14, 15, 15, 15, 16, 16, 18, 19, 19, 20, 21, 23, 25, 26, 29, 32, 35, 39, 44, 50, 59, 72, 93, 128, 193, 255, 217, 154, 112, 88, 72, 61, 52, 47, 41, 38, 34, 31, 29, 26, 25, 24, 22, 21, 20, 19, 18, 18, 17, 16, 16, 15, 15, 14, 14, 14, 14, 13, 13, 13, 13, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 13, 13, 13, 13, 13, 13, 14, 14, 15, 16, 16, 17, 19, 20, 23, 27, 34, 37, 39, 40, 42, 42, 42, 43, 45, 45, 46, 47, 47, 48, 49, 49, 49, 49, 49, 48, 47, 47, 46, 46, 47, 48, 49, 49, 49, 49, 49, 48, 47, 47, 47, 47, 48, 49, 50, 51, 52, 52, 51, 51, 50, 50, 51, 51, 53, 54, 55, 55, 54, 54, 55, 56, 56, 57, 57, 58, 61, 63, 66, 68, 68, 67, 66, 67, 67, 67, 67, 68, 69, 70, 71, 71, 71, 71, 71, 72, 74, 75, 75, 75, 75, 75, 75, 74, 72, 72, 74, 75, 76, 75, 72, 69, 66, 64, 62, 61, 60, 59, 58, 58, 58, 59, 60, 61, 61, 61, 61, 62, 62, 63, 65, 67, 68, 68, 68, 67, 66, 67, 68, 71, 75, 81, 88, 93],
    "block_transition_dcmf": [255, 109, 62, 59, 49, 46, 46, 46, 42, 35, 255, 45, 36, 37, 21, 18, 17, 13, 40, 62, 255, 77, 40, 43, 28, 24, 20, 37, 54, 52, 255, 72, 34, 26, 29, 24, 46, 71, 40, 71, 255, 73, 37, 32, 28, 75, 78, 77, 74, 109, 255, 86, 62, 47, 141, 135, 116, 119, 124, 150, 255, 138, 100, 155, 156, 121, 157, 134, 137, 142, 255, 140, 174, 152, 128, 163, 143, 139, 139, 158, 255],
}


def synthetic_seed(seed, ix_wide=False):
    def lcg(s, n):
        out = []
        for _ in range(n):
            s = (s * 1664525 + 1013904223) & 0xFFFF_FFFF
            out.append((s >> 16) & 255)
        return out

    ix = []
    for i in range(187):
        ix += [255 if ix_wide else i % 217, 0]
    return {
        "blocksegs_bitstream": lcg(seed, 676),
        "blocksegs2idx": lcg(seed + 4, 217),
        "blocksegs_ix": ix,
        "firstblock_range": lcg(seed + 6, 18),
        "blockseg_idx_dcmf": lcg(seed + 10, 217),
        "delta_lag_dcmfs": lcg(seed + 12, 957),
        "block_transition_dcmf": lcg(seed + 16, 81),
    }


def build_summary(seed):
    t = build_pitch_tables(seed)
    return {
        "checksum": pitch_tables_checksum(t),
        "blocksegs_len": len(t["blocksegs"]),
        "blocktracks_len": len(t["blocktracks"]),
        "seg0": t["blocksegs"][0],
        "seg216": t["blocksegs"][216],
        "track0": t["blocktracks"][0],
        "track186": t["blocktracks"][186],
        "cmf_len": len(t["blockseg_idx_cmf"]),
        "cmf_spots": [t["blockseg_idx_cmf"][i]
                      for i in (0, 1, 100, 217)],
        "delta_lens": [len(r) for r in t["delta_lag_cmfs"]],
        "delta_spot": t["delta_lag_cmfs"][2][319],
        "trans_lens": [len(r)
                       for r in t["block_transition_cmf"]],
        "trans_spot": t["block_transition_cmf"][8][9],
        "ix_spots": [t["blocksegs_ix"][0],
                     t["blocksegs_ix"][186]],
        "range_spots": [t["firstblock_range"][0],
                        t["firstblock_range"][8]],
        "idx_spots": [t["blocksegs2idx"][0],
                      t["blocksegs2idx"][216]],
    }


add("constants11p", "mlow pitch seed constants")

summary = build_summary(REAL_SEED)
assert summary["checksum"] == GOLDEN, hex(summary["checksum"])
add("real_seed_build", "real pitch seed build golden checksum",
    seed=REAL_SEED, expected=summary)

w = build_contour_window(REAL_SEED)
add("real_seed_window", "real pitch seed contour window",
    expected={
        "records_len": len(w["records_lags"]),
        "lags0": w["records_lags"][0],
        "seglens0": w["records_seglens"][0],
        "lags216": w["records_lags"][216],
        "map_spots": [w["contour_map"][0],
                      w["contour_map"][216]],
        "lag_cdf_spots": [w["lag_cdf"][i]
                          for i in (0, 1, 100, 217)],
        "frac_lens": [len(r) for r in w["frac_cmfs"]],
        "frac_spot": w["frac_cmfs"][1][319],
        "delta_lens": [len(r) for r in w["delta_cmfs"]],
        "delta_spot": w["delta_cmfs"][8][9],
    })

mem = build_smpl_mem(REAL_SEED)
add("real_seed_mem", "real pitch seed contour heap window",
    expected={
        "regions": [[r["base"], len(r["data"])]
                    for r in mem["regions"]],
        "g_cc": mem["g_cc"], "g_nrg": mem["g_nrg"],
        "g_pitch": mem["g_pitch"], "g_clk": mem["g_clk"],
        "hdr": [mem_u32(mem, PCFG + off) for off in
                (22240, 22244, 22248, 22252, 22256, 22260,
                 22264, 22268)],
        "gap187": mem_u32(mem, PCFG + 0x1D38 + 217 * 0x44),
        "rec0_lag0": mem_i32(mem, PCFG + 0x1D38),
        "rec0_seglen0": mem_i32(mem, PCFG + 0x1D38 + 32),
        "rec0_count": mem_i32(mem, PCFG + 0x1D38 + 64),
        "lag_cdf": mem_cdf_at(mem, HDR_LAG_CDF, 218)[::73],
        "frac_spot": mem_u16(mem, HDR_FRAC_BASE + 2 * 320),
        "delta_spot": mem_u16(mem, HDR_DELTA_CDF + 2 * 89),
        "map_spots": [mem_u8(mem, HDR_CONTOUR_MAP),
                      mem_u8(mem, HDR_CONTOUR_MAP + 216)],
        "bounds": [mem_u8(mem, 0xE7EF0 + i)
                   for i in (0, 1, 17, 18, 19)],
        "outside": [mem_u8(mem, 0), mem_u16(mem, 0x1000),
                    mem_u32(mem, 0xFFFF_FFF0),
                    mem_i16(mem, 0), mem_i32(mem, 0)],
        "cdf_bytes_len": len(mem_cdf_bytes(
            mem, HDR_LAG_CDF, 218)),
        "cdf_bytes_miss": mem_cdf_bytes(mem, 0, 4) is None,
        "cdf_bytes_edge": mem_cdf_bytes(
            mem, HDR_LAG_CDF + 434, 2) is None,
    })

for seed in (7, 99, 12345, 271828):
    add("synthetic_build", f"synthetic pitch seed {seed}",
        seed=seed, ix_wide=False,
        expected=build_summary(synthetic_seed(seed)))

add("synthetic_build", "synthetic pitch seed wide index guard",
    seed=42, ix_wide=True,
    expected=build_summary(synthetic_seed(42, ix_wide=True)))

for desc, dcmf in [
        ("dcmf zeros", [0, 0, 0]),
        ("dcmf max", [255, 255]),
        ("dcmf ramp", list(range(32))),
        ("dcmf single", [7]),
        ("dcmf empty", [])]:
    add("dcmf", desc, dcmf=dcmf, expected=dcmf_to_cmf(dcmf))

synth_mem = build_smpl_mem(synthetic_seed(7))
add("synthetic_mem", "synthetic contour heap window",
    seed=7,
    expected={
        "regions": [[r["base"], len(r["data"])]
                    for r in synth_mem["regions"]],
        "hdr_num": mem_u32(synth_mem, PCFG + 22240),
        "bounds_pad": [mem_u8(synth_mem, 0xE7EF0 + 18),
                       mem_u8(synth_mem, 0xE7EF0 + 19)],
    })


def main() -> int:
    checks_path = CONTRACT / "checks.json"
    existing = json.loads(checks_path.read_text())
    prefix = existing["checks"][:PREFIX]
    assert len(prefix) == PREFIX
    assert prefix[-1]["id"] == "P11-3597", prefix[-1]
    checks = list(prefix)
    for i, case in enumerate(CASES, PREFIX + 1):
        case = dict(case)
        case["id"] = f"P11-{i:04d}"
        checks.append(case)
    fixture = {"contract": "parcel11", "slice": "11p",
               "oracle_commit": PIN, "blood": "0.0.22",
               "cases": checks[PREFIX:]}
    (CONTRACT / "fixtures" / "voip11p.json").write_text(
        json.dumps(fixture, indent=1, sort_keys=True) + "\n")
    doc = dict(existing)
    doc.update(
        slice=SLICES, total=len(checks), count=len(checks),
        checks=prefix + [
            {"id": c["id"], "kind": c["kind"],
             "desc": c["desc"]} for c in checks[PREFIX:]])
    assert doc["checks"][:PREFIX] == prefix
    checks_path.write_text(
        json.dumps(doc, indent=1, sort_keys=True) + "\n")
    lines = (CONTRACT / "checks.md").read_text().splitlines()
    if "## Slice 11p" in lines:
        lines = lines[:lines.index("## Slice 11p")]
    while lines and lines[-1] == "":
        lines.pop()
    lines[0] = f"# Parcel 11 slices {SLICES} sealed checks"
    lines[2] = (f"{len(checks)} checks (445 in 11a, 544 in "
                f"11b, 511 in 11c, 429 in 11d, 403 in 11e, "
                f"253 in 11f, 578 in 11g, 67 in 11h, 83 in 11i, "
                f"140 in 11j, 36 in 11k, 24 in 11l, 45 in 11m, "
                f"26 in 11n, 13 in 11o, {len(CASES)} in 11p).")
    lines += ["", "## Slice 11p", "",
              f"Total: {len(checks)} "
              f"(appended {len(CASES)} after P11-3597)", ""]
    for case in checks[PREFIX:]:
        lines.append(
            f"- {case['id']} {case['kind']}: {case['desc']}")
    (CONTRACT / "checks.md").write_text("\n".join(lines) + "\n")
    files = []
    for path in sorted(CONTRACT.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(CONTRACT).as_posix()
        if rel in ("MANIFEST.json", "MANIFEST.sha256"):
            continue
        if "__pycache__" in rel:
            continue
        raw = path.read_bytes()
        files.append({"bytes": len(raw), "path": rel,
                      "sha256": hashlib.sha256(raw).hexdigest()})
    manifest = {"blood": "0.0.22",
                "checks": ["checks/run_checks.py"],
                "file_count": len(files), "files": files,
                "oracle_pin": PIN, "parcel": "parcel11",
                "slice": SLICES}
    manifest_path = CONTRACT / "MANIFEST.json"
    manifest_path.write_text(
        json.dumps(manifest, indent=1, sort_keys=True) + "\n")
    companion = {f["path"]: f["sha256"] for f in files}
    companion["MANIFEST.json"] = hashlib.sha256(
        manifest_path.read_bytes()).hexdigest()
    (CONTRACT / "MANIFEST.sha256").write_text(
        "".join(f"{digest}  {rel}\n"
                for rel, digest in sorted(companion.items())))
    print(f"sealed {len(checks)} checks "
          f"({len(CASES)} appended), "
          f"{len(files)} manifest entries")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
