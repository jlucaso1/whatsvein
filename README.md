# whatsvein

WhatsApp protocol port from oxidezap/whatsapp-rust to Blood.
Std and official Blood packages only. No third-party dependencies.

Status: pre-alpha. Not for production.

## Check

Requires Clang 16 or newer.

```bash
curl -fsSLO https://github.com/anomalyco/blood/releases/download/v0.0.22/blood-0.0.22-linux-x86_64.tar.gz
grep 'blood-0.0.22-linux-x86_64.tar.gz' tools/SHA256SUMS.txt | sha256sum -c -
mkdir -p tools/blood-0.0.22
tar -xzf blood-0.0.22-linux-x86_64.tar.gz -C tools/blood-0.0.22
export PATH=$PWD/tools/blood-0.0.22:$PATH
python3 tools/check_sizes.py
python3 tools/ci_parcels.py
python3 verifier/selftest.py
```

`ci_parcels.py` runs `blood check`, `blood test`, and the verifier for every parcel. Blood 0.0.22 has no coverage report. The driver prints test counts and verifier metrics per parcel.

## License

MIT.
