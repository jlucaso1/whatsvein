# Sealed contract parcel 11 slice 11b

Oracle pin `162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`. Blood
0.0.22. VoIP engine, driver and state pure core.

- `PUBLIC_SPEC.md` - spec handed to the Author. No vectors.
- `fixtures/voip11b.json` - sealed cases computed by
  `oracle/seal_11b.py` independently of the candidate.
- `checks.json` and `checks.md` - numbered checks.
- `checks/run_checks.py` - sealed runner. Generates the Blood
  harness from fixtures in the verifier overlay, one test per
  check.
- `coverage.md` - inventory, declared gaps, divergences.
- `oracle/seal_11b.py` - regenerates fixtures, checks and
  manifests from models transcribed from the oracle pin. The
  oracle was read, not executed; see `oracle/README.md`.
- `MANIFEST.json` and `MANIFEST.sha256` - seal over every file
  here except the manifests themselves. The sha256 manifest
  also lists `MANIFEST.json`.

Pass needs every sealed check plus candidate `blood check`
and `blood test` in the verifier overlay.
