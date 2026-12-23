# parcel6-pqxdh

ML-KEM-1024 (FIPS 203) and PQXDH for pairwise Signal sessions, from
scratch on Blood std. Behaviour follows the sealed parcel 6 contract;
wire constants follow `wacore/libsignal` in oxidezap/whatsapp-rust.

Std and official Blood packages only. No third-party dependencies.

All randomness is injected as explicit byte parameters; nothing here
reads hidden entropy or a clock.

## Files

- `constants.blood`, `errors.blood` - ML-KEM-1024 and PQXDH constants,
  error taxonomy with oracle messages.
- `poly.blood` - polynomial arithmetic mod 3329, NTT, base multiplication,
  CBD and rejection sampling, compression codecs.
- `kem.blood` - key expansion from the 64-byte seed, encapsulation with
  the FIPS 203 modulus check, implicit-rejection decapsulation.

## Status

KEM core implemented and tested against the NIST ACVP ML-KEM-1024
key generation vector. PQXDH integration follows.
