# whatsvein

WhatsApp protocol port from oxidezap/whatsapp-rust to Blood.
Std and official Blood packages only. No third-party dependencies.

Status: pre-alpha. Not for production.

## Check

Requires Clang 16 or newer.

```bash
curl -fsSLO https://github.com/anomalyco/blood/releases/download/v0.0.19/blood-0.0.19-linux-x86_64.tar.gz
grep 'blood-0.0.19-linux-x86_64.tar.gz' tools/SHA256SUMS.txt | sha256sum -c -
mkdir -p tools/blood-0.0.19
tar -xzf blood-0.0.19-linux-x86_64.tar.gz -C tools/blood-0.0.19
export PATH=$PWD/tools/blood-0.0.19:$PATH
for p in parcels/*; do (cd "$p" && blood check); done
(cd parcels/parcel0-spike && blood test)
python3 verifier/selftest.py
python3 verifier/verify.py
```

## License

MIT.
