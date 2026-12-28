# whatsvein

WhatsApp protocol port from oxidezap/whatsapp-rust to Blood.
Std and official Blood packages only. No third-party dependencies.

Status: pre-alpha. Not for production.

## Check

Requires Clang 16 or newer.

```bash
curl -fsSLO https://github.com/anomalyco/blood/releases/download/v0.0.25/blood-0.0.25-linux-x86_64.tar.gz
grep 'blood-0.0.25-linux-x86_64.tar.gz' tools/SHA256SUMS.txt | sha256sum -c -
mkdir -p tools/blood-0.0.25
tar -xzf blood-0.0.25-linux-x86_64.tar.gz -C tools/blood-0.0.25
export PATH=$PWD/tools/blood-0.0.25:$PATH
python3 tools/check_sizes.py
python3 tools/ci_parcels.py
python3 verifier/selftest.py
```

`ci_parcels.py` runs `blood check`, `blood test`, and the verifier for every parcel. Blood 0.0.25 has no coverage report. The driver prints test counts and verifier metrics per parcel.

## Pairing example (fish)

Blood 0.0.25, from the repository root. The example
provisions or loads the local device row without
`--present` and touches no endpoint. Pairing and
reconnect need the account owner at the phone; QR
payloads stay hidden unless `--show-qr-payload` is
passed at the phone (they are pairing secrets: never
share them, or the pair code, with anyone).

```fish
# One-time toolchain setup (skip if already done):
curl -fsSLO https://github.com/anomalyco/blood/releases/download/v0.0.25/blood-0.0.25-linux-x86_64.tar.gz
grep 'blood-0.0.25-linux-x86_64.tar.gz' tools/SHA256SUMS.txt | sha256sum -c -
mkdir -p tools/blood-0.0.25
tar -xzf blood-0.0.25-linux-x86_64.tar.gz -C tools/blood-0.0.25

set -x PATH $PWD/tools/blood-0.0.25 $PATH
cd parcels/parcel10-core
blood pkg fetch
blood build parcel10_core.main -o pair-example

# Provision or load the local device row only:
./pair-example --db whatsvein.db

# Pair by code (owner at the phone, enter the code
# the example prints in WhatsApp > Linked devices):
./pair-example --db whatsvein.db --present --phone 5511999999999 --timeout-secs 600

# Reconnect on the paired store and answer ping:
./pair-example --db whatsvein.db --present --timeout-secs 600

# Unlink locally: purge the device row and its
# scoped store state. Also remove the device in
# WhatsApp > Linked devices on the phone.
./pair-example --db whatsvein.db --unlink-local
```

## License

MIT.
