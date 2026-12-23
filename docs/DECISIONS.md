# Decisions

- One sealed contract per parcel. `verifier/` decides pass or fail.
- Acceptance is 100% of sealed checks. No check is removed to shrink code.
- Dependencies are Blood std and official Blood packages only.
- Blood 0.0.19 is pinned. The archive SHA-256 is in `tools/SHA256SUMS.txt`.
- The Blood tarball has files at its root. Extract it without `--strip-components`.
