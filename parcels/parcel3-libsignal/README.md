# parcel3-libsignal

Blood port of the `wacore/libsignal` engine layer: Curve25519 keys,
provider crypto, classic X3DH, the Double Ratchet, Sender Keys group
chains, and the engine wire codecs. Behaviour follows the sealed parcel 3
contract (`contract/sealed/parcel3/PUBLIC_SPEC.md`); divergences from the
Rust oracle, including its asymmetries, are bugs here.

Std and official Blood packages only. No third-party dependencies.

## Files

- `errors.blood` - engine and curve error taxonomy with oracle messages.
- `keys.blood` - clamp, keypairs, serialized forms, agreement.
- `crypto.blood` - HKDF-SHA-256, HMAC parts, chain step, root step,
  message/sender key expansions.
- `aes.blood` - AES-256 block cipher and CBC/PKCS#7 (Blood std has no raw
  block operation; the S-box is computed, not tabulated).
- `curve25519.blood` - field arithmetic mod 2^255-19 (radix 2^29),
  scalars mod l, Edwards point operations, Montgomery conversion,
  canonical-key check.
- `xeddsa.blood` - XEdDSA sign/verify, prepared signing/verifying keys.
  Matching the oracle signer: the scalar is normalized to an even-x
  public point and bit 511 of the signature is left zero; verification
  still reads bit 511 as the Edwards root choice.
- `wire.blood` - protobuf reader/writer and the four engine messages.
- `session.blood` - X3DH setup, Double Ratchet encrypt/decrypt, prekey
  wrapper establishment, reservation gate.
- `sender.blood` - Sender Keys distribution, encrypt/decrypt, skipped
  seeds.

## Status

Implemented and tested: everything above, including out-of-order and
duplicate handling, tamper rejection with unchanged state, reservation
prepare/commit/waive/rebase, and prekey-message establishment errors.

Deferred, in contract order:

- PQXDH / ML-KEM (constants and wrapper fields only; `PendingPreKey`
  carries presence flags, no KEM material yet).
- Archived-session search on decrypt and storage record codecs
  (parcels 5-6 persistence).
- Async protocol adapters and store traits.

All randomness is injected as explicit byte parameters; nothing in the
sealed paths reads hidden entropy or a clock.
