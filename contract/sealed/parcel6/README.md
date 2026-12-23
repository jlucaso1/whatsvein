# Sealed parcel 6 contract

PQXDH and ML-KEM-1024 for pairwise Signal sessions.

- `PUBLIC_SPEC.md` is handed to the Author. It has no expected vectors.
- `fixtures/` holds the sealed vectors: KEM cases from the Rust oracle
  in `oracle/` (libcrux-ml-kem, cross-checked with RustCrypto ml-kem
  and the NIST ACVP vector), the rest computed from the whatsapp-rust
  `wacore/libsignal` and `wacore` iq constants and codecs.
- `checks/run_checks.py` is the only runnable sealed check. It reads
  `checks.json` and the fixtures, generates a Blood test harness in the
  verifier overlay, and runs it against the candidate.
- `oracle/seal.py` regenerates every fixture, the checks list, and
  `MANIFEST.json` plus `MANIFEST.sha256`. It needs a whatsapp-rust
  sibling checkout only for provenance reading; the KEM oracle binary
  is self-contained in `oracle/` (pinned crates, no path deps).

Every file here except the two manifests is listed in `MANIFEST.json`
with its sha256. The verifier fails before running any check on a hash
mismatch or an unlisted file.
