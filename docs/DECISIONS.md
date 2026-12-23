# Decisions

- One sealed contract per parcel. `verifier/` decides pass or fail.
- Acceptance is 100% of sealed checks. No check is removed to shrink code.
- Dependencies are Blood std and official Blood packages only.
- Blood 0.0.19 is pinned. The archive SHA-256 is in `tools/SHA256SUMS.txt`.
- The Blood tarball has files at its root. Extract it without `--strip-components`.
- CI runs one job per parcel. `tools/ci_parcels.py` runs check, test, and verifier per parcel.
- A failure listed in `tools/known_failures.txt` still runs on CI. It does not fail CI. Remove the line when the parcel passes.
- Source files over 800 lines are listed in `tools/size_baseline.txt`. The size guard fails on a new file over the limit or growth past the listed count.
- Blood 0.0.19 has no coverage report. CI reports test counts and verifier metrics per parcel.
