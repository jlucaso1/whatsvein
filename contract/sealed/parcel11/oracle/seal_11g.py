#!/usr/bin/env python3
"""Seal parcel 11 slice 11g, append-only after P11-2585.

Cases are computed by models_11g.py, transcribed from the
oracle pin independently of the candidate. The first 2585
checks must stay byte-identical in id/kind/desc; this script
refuses to seal over a different prefix.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from models_11g import (CASES, PIN, SHAPE_CB_4_Q10, VUV_WEIGHTS,
                        add, add_noise_uv, build_f2w,
                        celp_gen_noise, dbq_from_indices,
                        decode_resnrg, dot_prod, filt_ar1,
                        filt_arma1, filt_ma1, filt_ma2,
                        gen_rand_pulses, get_env, get_env0,
                        harm_strength_at, inv_sigmoid, matrix_mult,
                        matrix_mult_transp_16, ng_default,
                        noise_dct, normalized_bitrate,
                        quant_nrg_res_4, sigmoid, signal_mode,
                        smpl_rand, spec_fact2,
                        spectral_harmonicity, sum_vec)

ROOT = Path(__file__).resolve().parents[4]
CONTRACT = ROOT / "contract" / "sealed" / "parcel11"
PREFIX = 2585


def pattern_f2(code: int) -> list[float]:
    out = []
    for i in range(257):
        if code == 0:
            out.append(1.0 if i < 40 else 0.001)
        elif code == 1:
            out.append(0.01)
        elif code == 2:
            out.append((i + 1) * 0.001)
        elif code == 3:
            out.append(1.0 if i >= 170 else 0.001)
        elif code == 4:
            out.append(0.0)
        else:
            out.append(1.0 if i % 16 == 0 else 0.001)
    return out


def pattern_exc(code: int, length: int) -> list[float]:
    out = []
    for i in range(length):
        if code == 0:
            out.append(0.5 if i % 8 == 0 else 0.0)
        elif code == 1:
            out.append(0.1)
        elif code == 2:
            out.append((i % 16) * 0.05 - 0.4)
        elif code == 3:
            out.append(0.0)
        else:
            out.append((0.7 if i % 2 == 0 else -0.7)
                       if i % 3 == 0 else 0.0)
    return out


def gains_uv() -> list[float]:
    return [10.0 ** (0.05 * (ix - 90)) for ix in range(91)]


add("constants11g", "nrgres signal gennoise constants")
for i, v in enumerate(SHAPE_CB_4_Q10):
    add("shape_cb", f"nrgres shape cb {i}", index=i, expected=v)
for frame_qi, shape_qi in ((0, 8), (65, 48), (-10, 0),
                           (100, 97), (42, 13)):
    add("dbq_indices", f"dbq from indices {frame_qi} {shape_qi}",
        frame_qi=frame_qi, shape_qi=shape_qi,
        expected=dbq_from_indices(frame_qi, shape_qi))
for n, vec in enumerate((
        [0.01, 0.02, 0.005, 0.03], [1.0, 1.0, 1.0, 1.0],
        [1e-9] * 4, [0.0] * 4, [100.0, 0.001, 10.0, 0.1],
        [0.5, 0.25, 0.125, 0.0625])):
    add("quant_nrg_res", f"quant nrg res {n}", nrgres=vec,
        expected=quant_nrg_res_4(vec))

for x in (-100.0, -80.0, -1.0, 0.0, 0.5, 1.0, 10.0, 80.0,
          100.0):
    add("sigmoid", f"sigmoid {x}", x=x, expected=sigmoid(x))
for x in (0.1, 0.25, 0.5, 0.85, 0.99):
    add("inv_sigmoid", f"inv sigmoid {x}", x=x,
        expected=inv_sigmoid(x))
add("dot_sum", "dot and sum vec",
    a=[1.0, 2.0, 3.0, 4.0], b=[0.5, -1.0, 2.0, 0.25], l=3,
    expected_dot=dot_prod([1.0, 2.0, 3.0, 4.0],
                          [0.5, -1.0, 2.0, 0.25], 3),
    expected_sum=sum_vec([1.0, 2.0, 3.0, 4.0], 3))
for i, v in enumerate(VUV_WEIGHTS):
    add("vuv_weight", f"vuv weight {i}", index=i, expected=v)
for code in (0, 2):
    f2w = build_f2w(pattern_f2(code))
    for idx in (0, 1, 2, 39, 40, 100, 256):
        add("f2w", f"f2w pattern {code} {idx}", f2_kind=code,
            index=idx, expected=f2w[idx])
for code in (0, 1, 3, 5):
    f2w = build_f2w(pattern_f2(code))
    for lag in (32.0, 36.0, 50.0, 80.0, 100.0, 160.0, 320.0,
                1000.0):
        add("harm_strength", f"harm {code} lag {lag}",
            f2_kind=code, avg_lag=lag,
            expected=harm_strength_at(lag, f2w))
f2w0 = build_f2w(pattern_f2(0))
for n, (lag, cache, reset) in enumerate((
        (100.0, [0.0] * 50, True),
        (100.0, [-10000.0] * 10 + [0.75] + [-10000.0] * 39,
         False),
        (100.0, [-10000.0] * 50, False),
        (36.0, [0.0] * 50, True))):
    value, out_cache = spectral_harmonicity(lag, f2w0, cache,
                                            reset)
    add("harmonicity_cache", f"harmonicity cache {n}",
        f2_kind=0, avg_lag=lag, cache=cache, reset=reset,
        expected=value, expected_cache=out_cache)

VUV0 = {"nrg_lo_bgn": 0.0, "nrg_hi_bgn": 0.0,
        "voicing_prev": 0.0, "last_lag_prev": 0.0}
SIGNAL_CASES = [
    (0.9, [100.0, 100.0], 100.0, 0.5, 0, 0.9, VUV0, None),
    (0.1, [40.0, 42.0], 41.0, -0.2, 3, 0.05, VUV0, None),
    (0.5, [80.0, 90.0], 85.0, 0.1, 2, 0.01,
     {"nrg_lo_bgn": 10.0, "nrg_hi_bgn": 20.0,
      "voicing_prev": 0.3, "last_lag_prev": 40.0}, None),
    (1.5, [50.0, 50.0], 50.0, 0.9, 5, 1.0,
     {"nrg_lo_bgn": 0.0, "nrg_hi_bgn": 0.0,
      "voicing_prev": -0.4, "last_lag_prev": 100.0}, None),
    (-0.5, [200.0, 210.0], 205.0, 0.0, 4, 0.0, VUV0, None),
    (0.9, [100.0, 100.0], 100.0, 0.5, 0, 0.9, VUV0, -0.1038),
    (0.0, [32.0, 32.0], 32.0, -1.0, 1, 0.5,
     {"nrg_lo_bgn": 100.0, "nrg_hi_bgn": 1.0,
      "voicing_prev": 0.9, "last_lag_prev": 32.0}, None),
]
for n, (pc, lags, avg, harm, code, sp, vuv, bias) in enumerate(
        SIGNAL_CASES):
    if bias is None:
        strength, out_vuv = signal_mode(
            pc, lags, avg, harm, pattern_f2(code), sp, vuv)
    else:
        strength, out_vuv = signal_mode(
            pc, lags, avg, harm, pattern_f2(code), sp, vuv, bias)
    add("signal_mode", f"signal mode {n}", pitchcorr=pc,
        lags=lags, avg_lag=avg, harm=harm, f2_kind=code, sp=sp,
        vuv=vuv, bias=bias, expected=strength,
        expected_vuv=out_vuv)

for seed in (0, 1, -1, 12345, 2147483647, -2147483648):
    add("rand", f"rand {seed}", seed=seed,
        expected=smpl_rand(seed))
chain = []
seed = 42
for _ in range(5):
    seed = smpl_rand(seed)
    chain.append(seed)
add("rand_chain", "rand chain from 42", seed=42, expected=chain)
for length, seed in ((0, 7), (1, 0), (4, 0), (5, 123),
                     (80, -999)):
    noise, out_seed = gen_rand_pulses(length, seed)
    add("rand_pulses", f"rand pulses {length} {seed}",
        length=length, seed=seed, expected=noise,
        expected_seed=out_seed)
for n, (code, length, coef, state) in enumerate((
        (0, 80, 0.95, 0.0), (2, 80, 0.995, 0.3),
        (1, 16, 0.95, 0.1), (3, 80, 0.995, 0.0))):
    env, out_state = get_env(pattern_exc(code, length), length,
                             coef, state)
    add("get_env", f"get env {n}", exc_kind=code, length=length,
        coef=coef, state=state, expected=env,
        expected_state=out_state)
for n, (length, coef, state) in enumerate((
        (80, 0.995, 0.0), (80, 0.995, 0.5), (8, 0.95, 0.25))):
    env, out_state = get_env0(length, coef, state)
    add("get_env0", f"get env0 {n}", length=length, coef=coef,
        state=state, expected=env, expected_state=out_state)

X16 = pattern_exc(2, 16)
for kind, fn, args in (
        ("filt_ma1", filt_ma1, (X16, 16, [1.0, -0.5], [0.25])),
        ("filt_ma1", filt_ma1, (X16, 16, [0.8, 0.2], [-0.1])),
        ("filt_ar1", filt_ar1, (X16, 16, [1.0, -0.5], [0.25])),
        ("filt_arma1", filt_arma1,
         (X16, 16, [0.8, -0.8], [1.0, -0.25], [0.1, -0.2])),
        ("filt_ma2", filt_ma2,
         (X16, 16, [0.25, -0.496, 0.25], [0.1, 0.2])),
        ("filt_ma2", filt_ma2,
         (X16, 16, [1.0, 0.5, -0.25], [-0.3, 0.4]))):
    y, out_state = fn(*args)
    add(kind, f"{kind} {args[2]}", x=args[0], n=args[1],
        coef=args[2] if kind != "filt_arma1" else None,
        coef_ma=args[2] if kind == "filt_arma1" else None,
        coef_ar=args[3] if kind == "filt_arma1" else None,
        state=args[3] if kind != "filt_arma1" else args[4],
        expected=y, expected_state=out_state)
for n, c in enumerate(([1.0, 0.5, 0.25], [2.0, -1.0, 0.5],
                       [0.001, 0.0, 0.0], [1.0, 0.99, 0.98])):
    add("spec_fact2", f"spec fact2 {n}", c=c,
        expected=spec_fact2(c))
dct = noise_dct()
for j in range(3):
    for i in range(16):
        add("noise_dct", f"noise dct {j} {i}", row=j, index=i,
            expected=dct[j][i])
add("matrix_transp", "matrix mult transp 16",
    x=[1.0, 0.5, -0.25], len_x=3,
    expected=matrix_mult_transp_16(dct, [1.0, 0.5, -0.25], 3))
add("matrix_mult", "matrix mult",
    x=[0.01 * (i + 1) for i in range(16)],
    expected=matrix_mult(dct, [0.01 * (i + 1)
                               for i in range(16)]))
for pulses, frame in ((0, 320), (40, 320), (10, 160),
                      (100, 320)):
    add("normalized_bitrate", f"normalized bitrate {pulses}",
        num_pulses=pulses, frame_length_16=frame,
        expected=normalized_bitrate(pulses, frame))
for dbq, sub in ((-1390064, 80), (-1392640, 80), (0, 80),
                 (-2000000, 40)):
    add("decode_resnrg", f"decode resnrg {dbq}", dbq_q14=dbq,
        fcb_subfrlen=sub, expected=decode_resnrg(dbq, sub))

LSF = [0.2, 0.4, 0.6, 0.8]
for n, (ratio, lsf) in enumerate((
        (0.0, LSF), (1.0, LSF), (2.5, [0.1, 0.12, 0.5, 0.9]))):
    ng = ng_default()
    ng["out_state_uv"] = [0.05, -0.05]
    exc = pattern_exc(0, 80)
    noise, exc_out, out_ng = add_noise_uv(
        ng, exc, 80, lsf, ratio, [0.0] * 80)
    add("add_noise_uv", f"add noise uv {n}", ng=ng, exc_kind=0,
        length=80, lsf=lsf, nrg_ratio=ratio, expected=noise,
        expected_exc=exc_out, expected_ng=out_ng)

GEN_CASES = []
ng = ng_default()
GEN_CASES.append((ng, 0, 80, False, 0, 0.001, 45, LSF, 0.5))
ng = ng_default()
ng.update(env_last=0.01, env_smth=0.02, rand_seed=123)
GEN_CASES.append((ng, 0, 80, False, 10, 0.001, 45, LSF, 0.5))
GEN_CASES.append((ng_default(), 2, 80, True, 10, 0.001, 45,
                  LSF, 0.5))
ng = ng_default()
ng.update(env_last=0.02, env_smth=0.03, rand_seed=-7,
          prev_voiced=True, since_unvoiced=1,
          corr_smth=[0.01, 0.005, 0.002],
          shape_state=[0.01, -0.01],
          out_state_v=[0.02, 0.01], out_state_uv=[0.03, -0.02])
GEN_CASES.append((ng, 1, 80, True, 10, 0.001, 45, LSF, 0.5))
ng = dict(ng)
ng["since_unvoiced"] = 5
GEN_CASES.append((ng, 1, 80, True, 10, 0.001, 45, LSF, 0.5))
GEN_CASES.append((ng_default(), 4, 160, False, 5, 0.01, 60,
                  LSF, 0.8))
GEN_CASES.append((ng_default(), 0, 160, True, 20, 0.01, 60,
                  LSF, 0.8))
for n, (ng, code, length, voiced, pulses, nrgres, fcbg, lsf,
        nbr) in enumerate(GEN_CASES):
    noise, out_ng = celp_gen_noise(
        ng, pattern_exc(code, length), length, voiced, pulses,
        nrgres, fcbg, lsf, nbr, gains_uv())
    add("celp_gen_noise", f"celp gen noise {n}", ng=ng,
        exc_kind=code, length=length, voiced=voiced,
        num_pulses=pulses, nrgres=nrgres, fcbg_idx=fcbg,
        lsf=lsf, normalized_bitrate=nbr, expected=noise,
        expected_ng=out_ng)


def main() -> int:
    checks_path = CONTRACT / "checks.json"
    existing = json.loads(checks_path.read_text())
    prefix = existing["checks"][:PREFIX]
    assert len(prefix) == PREFIX
    assert prefix[-1]["id"] == "P11-2585", prefix[-1]
    checks = list(prefix)
    for i, case in enumerate(CASES, PREFIX + 1):
        case = dict(case)
        case["id"] = f"P11-{i:04d}"
        checks.append(case)
    fixture = {"contract": "parcel11", "slice": "11g",
               "oracle_commit": PIN, "blood": "0.0.22",
               "cases": checks[PREFIX:]}
    (CONTRACT / "fixtures" / "voip11g.json").write_text(
        json.dumps(fixture, indent=1, sort_keys=True) + "\n")
    doc = dict(existing)
    doc.update(slice="11a+11b+11c+11d+11e+11f+11g",
               total=len(checks), count=len(checks),
               checks=prefix + [
                   {"id": c["id"], "kind": c["kind"],
                    "desc": c["desc"]} for c in checks[PREFIX:]])
    assert doc["checks"][:PREFIX] == prefix
    checks_path.write_text(
        json.dumps(doc, indent=1, sort_keys=True) + "\n")
    lines = (CONTRACT / "checks.md").read_text().splitlines()
    if "## Slice 11g" in lines:
        lines = lines[:lines.index("## Slice 11g")]
    while lines and lines[-1] == "":
        lines.pop()
    lines[0] = ("# Parcel 11 slices "
                "11a+11b+11c+11d+11e+11f+11g sealed checks")
    lines[2] = (f"{len(checks)} checks (445 in 11a, 544 in 11b, "
                f"511 in 11c, 429 in 11d, 403 in 11e, "
                f"253 in 11f, {len(CASES)} in 11g).")
    lines += ["", "## Slice 11g", "",
              f"Total: {len(checks)} "
              f"(appended {len(CASES)} after P11-2585)", ""]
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
                "slice": "11a+11b+11c+11d+11e+11f+11g"}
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
          f"({len(CASES)} appended), {len(files)} manifest entries")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
