# Sealed contract parcel 9 (appstate)

Designer read only the Rust oracle at
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2` (crate `wacore/appstate`)
and parcels 4 and 8 as format models. No Blood port code was read for
the design beyond the sealed specs of earlier parcels.
The Author receives only `PUBLIC_SPEC.md`. Sealed check internals stay
here. The verifier decides pass or fail. `checks/run_checks.py` is the
sealed runner. It generates one Blood test per check from the fixtures
and runs it in the verifier overlay.

Slices: 9a schemas, 9b validation, 9c patches, 9d async
sync/persistence/dispatch (`fixtures/sync.json`, sealed by
`oracle/seal_9d.py`, bodies in `checks/gen_9d.py`), 9e external
blob download and key-request IQ transport
(`fixtures/transport.json`, sealed by `oracle/seal_9e.py`,
bodies in `checks/gen_9e.py`), 9f label and WASA
materialization (`fixtures/materialization.json`, sealed
by `oracle/seal_9f.py`, bodies in `checks/gen_9f.py`), 9g
label write-back and inbound dispatch
(`fixtures/writeback.json`, sealed by `oracle/seal_9g.py`,
bodies in `checks/gen_9g.py`), 9h directory contents
(`fixtures/directory.json`, sealed by `oracle/seal_9h.py`,
bodies in `checks/gen_9h.py`), 9i media-conn refresh
and snapshot recovery (`fixtures/recovery.json`, sealed
by `oracle/seal_9i.py`, bodies in `checks/gen_9i.py`).
Inventory and declared
gaps are in `coverage.md`.

## Files

- `PUBLIC_SPEC.md` - spec handed to the Author. No expected vectors.
- `fixtures/schemas.json` - slice 9a registry, lookup, patch name,
  known command and sanitize cases (254 checks).
- `fixtures/validation.json` - slice 9b presence, order, safe-integer,
  decoded SET and batch diagnostic cases.
- `fixtures/proto.json` - slice 9b Syncd wire decode/encode cases.
- `fixtures/patches.json` - slice 9c node parsing, snapshot/patch
  processing, key-id collection, record codec and crypto cases.
- `checks.json` and `checks.md` - numbered checks from the extractor.
- `checks/run_checks.py` - sealed runner.
- `coverage.md` - inventory, mapping, declared gaps.
- `oracle/` - Rust extractor that produced the fixtures by running the
  oracle, plus `seal.py`.
- `MANIFEST.json` and `MANIFEST.sha256` - seal over every file in this
  directory except the manifests themselves.

Bytes values use hex strings. Parse and process cases carry `expect`
as a canonical projection string produced by the extractor; the runner
projects the candidate result the same way.

## How the verifier consumes this

1. Verify manifest hashes and the exact file set.
2. Run `checks/run_checks.py` in the overlay. It generates
   `sealed_checks_gen/harness.blood` with one test per check and runs
   `blood test`.
3. Pass needs every check passed, 0 failed, 0 skipped, 0 refused, plus
   candidate `blood check` and `blood test`.
