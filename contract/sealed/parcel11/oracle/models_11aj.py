"""Independent model for parcel 11 slice 11aj: MLow synth
selection over the full LSF-seed synth build.

Transcribed from the oracle pin, read not executed.
"""
from __future__ import annotations

import math

from models_11m import reconstruct_nlsf

PIN = "162a04aa152007cdb9f7fe817dfd8aa6381cc9d2"


def full_fixture():
    """Distinct values per stage1/config/grid so a wrong
    index changes the selected view."""
    valtables = []
    for stage1 in range(2):
        vt_stage = []
        for config in range(2):
            vt_cfg = []
            for grid in range(17):
                vt = []
                for k in range(16):
                    row = []
                    for s in range(8):
                        row.append(
                            (s - 3.5) * 0.01
                            * (k + 1) / 16.0
                            + stage1 * 0.001
                            + config * 0.0005
                            + grid * 0.00025)
                    vt.append(row)
                vt_cfg.append(vt)
            vt_stage.append(vt_cfg)
        valtables.append(vt_stage)
    centroids = []
    matrices = []
    for stage1 in range(2):
        cent_stage = []
        mat_stage = []
        for grid in range(16):
            cent_stage.append([
                (k + 1) * math.pi / 34.0
                + stage1 * 0.01 + grid * 0.001
                for k in range(16)])
            mat_stage.append([
                [(0.5 if c == r else 0.01)
                 + stage1 * 0.001 + grid * 0.0005
                 for r in range(16)]
                for c in range(16)])
        centroids.append(cent_stage)
        matrices.append(mat_stage)
    return {
        "valtables": valtables,
        "centroids": centroids,
        "matrices": matrices,
        "min_spacing": [[0.01 + stage1 * 0.001] * 17
                        for stage1 in range(2)],
        "grid16_w": [[(k + 1) * math.pi / 17.0
                      + stage1 * 0.02
                      for k in range(16)]
                     for stage1 in range(2)],
        "grid16_alpha": [0.25, 0.5],
        "grid16_matrices": [
            [[(0.5 if i % 17 == 0 else 0.001)
              + stage1 * 0.001 + config * 0.0005
              for i in range(256)]
             for config in range(2)]
            for stage1 in range(2)],
    }


def select(full, stage1, config, grid):
    val = full["valtables"][stage1][config][grid] \
        if stage1 < 2 and config < 2 and grid < 17 else []
    centroid = full["centroids"][stage1][grid] \
        if stage1 < 2 and grid < 16 else []
    matrix = full["matrices"][stage1][grid] \
        if stage1 < 2 and grid < 16 else []
    return {
        "val": val,
        "centroid": centroid,
        "matrix": matrix,
        "min_spacing": full["min_spacing"][stage1]
        if stage1 < 2 else [],
        "grid16_w_other": full["grid16_w"][1 - stage1]
        if stage1 < 2 else [],
        "grid16_alpha": full["grid16_alpha"][stage1]
        if stage1 < 2 else 0.0,
        "grid16_matrix":
            full["grid16_matrices"][stage1][config]
            if stage1 < 2 and config < 2 else [],
    }


def reconstruct(full, stage1, config, grid, stage2,
                prev_nlsf):
    sel = select(full, stage1, config, grid)
    return reconstruct_nlsf(
        grid, stage2, prev_nlsf, sel["val"],
        sel["centroid"], sel["matrix"],
        sel["min_spacing"], sel["grid16_w_other"],
        sel["grid16_alpha"], sel["grid16_matrix"])
