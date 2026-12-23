# Verifier

Deterministic Python 3, standard library only. `verify.py` decides pass or fail from hashes, exit codes, and counts.

```bash
python3 verifier/verify.py
python3 verifier/selftest.py
```

Exit codes: 0 pass, 1 fail, 2 verifier error. `--no-exec` checks hashes and counts only, so it cannot pass. See `--help` for options.

CI runs this verifier for every parcel through `tools/ci_parcels.py`.

Checks, in order: contract present, manifest present, manifest hashes match with no unlisted files, at least one sealed check, candidate present, optional size gates, `blood check`, `blood test`, then sealed checks.

Sealed checks run only if the manifest hashes pass. Pass needs zero fail and zero skipped. The candidate and contract are never changed. Sealed checks run in a throwaway overlay under `verifier/.work/`, not `/tmp`.

Contract shape:

```
contract/sealed/parcel0/
  MANIFEST.json
  fixtures/
  checks/
```

Supported check suffixes: `.blood` and `.py` and `.sh` must exit 0. `.json` checks use `argv`, `expect_exit`, and optional `expect_stdout_contains`. Any other suffix in `checks/` fails.

`metrics.py` counts physical lines, code lines outside comments, and lexical tokens outside comments and whitespace. Each punctuation character is one token.
