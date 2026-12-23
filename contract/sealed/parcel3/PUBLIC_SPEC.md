# Parcel 3 (libsignal: X3DH, Double Ratchet, Sender Keys, XEdDSA) - public spec for the author

Delivered to the author by the controller **without** expected vectors
(sealed). Behaviour oracle: `oxidezap/whatsapp-rust` at the commit pinned in
`MANIFEST.json`, crate `wacore/libsignal`, synchronous engine layer
(`engine::*`) plus core key types (`core::keys`). Blood 0.0.19, std and
official Blood packages only, zero third-party dependencies. Divergence
Blood vs Rust is a port bug, including pinned oracle asymmetries below.

**Mandatory injection (determinism):** randomness enters only through a
`RandomSource`-style fill parameter - key generation fills, ratchet-key
generation fills, XEdDSA signing randomness (64 bytes). No hidden RNG or
clock in sealed paths. Checks inject fixed fills; production fills from OS
entropy. Session state is a plain value the caller persists; the engine
never touches storage, network, or a clock.

Scope: ordinary and prepared Curve25519/XEdDSA keys, provider crypto
(SHA-256, HMAC-SHA-256, HKDF-SHA-256, AES-256-CBC), X3DH session setup
(classic, version 3), the WhatsApp Double Ratchet profile (encrypt,
decrypt, prekey-message wrapper), Sender Keys group chains, and the engine
wire codecs. Out: PQXDH/Kyber KEM (ML-KEM-1024) - constants and wire fields
are noted only; async protocol adapters and store traits; storage/record
protobuf codecs and persistence (later parcels); legacy session interop;
historical message-key storage materialization beyond seed form; allocation
and timing properties.

## 1. Constants

- `MAX_SKIPPED = 2000` skipped message keys per receiver chain,
  `MAX_RECEIVER_CHAINS = 5`, `MAX_ARCHIVED_SESSIONS = 40`,
  `MAX_SENDER_STATES = 5`.
- `PEER_FUTURE_LIMIT = 2000`, `SELF_FUTURE_LIMIT = 25000` (the latter when
  local and remote identity keys are equal).
- Network messages are capped at `MAX_MESSAGE_SIZE = 16 MiB` of protobuf
  body; stored records at 128 MiB. Oversize is an encoding error.
- `KYBER_PRE_KEY_ID_LIMIT = 2^24 - 1` (exclusive): ids at or above it are
  rejected in prekey messages. PQXDH session version is 4, classic is 3;
  the checker accepts wire versions 3 and 4 for pairwise messages.
- Reservation: `SENDER_CHAIN_RESERVATION_BATCH = 64`,
  `MAX_FORWARD_JUMPS = 2000`, `MAX_RESERVATION_FAST_FORWARD = 2000` in the
  async layer values; the pure reservation rules are in section 8.
- HKDF info strings: X3DH `"WhisperText"`, root ratchet `"WhisperRatchet"`,
  message keys `"WhisperMessageKeys"`, sender groups `"WhisperGroup"`,
  PQXDH `"WhisperText_X25519_SHA-256_CRYSTALS-KYBER-1024"` (noted only).

## 2. Keys (core)

- Private key: 32 raw bytes. Serialized form is the raw 32 bytes. Any other
  length is CurveError `InvalidKey` ("invalid Curve25519 key encoding").
- Public key: raw Djb form is 32 bytes, any value parses at the raw layer.
  Serialized form is `0x05 || pub32` (33 bytes). Deserialize: empty input
  is `NoKeyTypeIdentifier` ("missing public key type identifier"); wrong
  length or wrong prefix is `InvalidKey`.
- Key generation fills 32 random bytes, then clamps in place
  (`k[0] &= 248; k[31] = (k[31] & 127) | 64`); the clamped bytes are what
  get stored. Batch generation of N keys fills N privates in RNG order and
  matches N sequential single generations from the same RNG.
- `public_key(priv)` is X25519 with internal clamp. `agreement(priv, pub)`
  reduces the u-coordinate as a field element (non-canonical encodings and
  the top bit follow field arithmetic, as pinned in parcel 2); an
  all-zero shared secret (small-order public) is CurveError `Crypto`
  ("Curve25519 cryptographic operation failed"), never a usable secret.
- Identity key is a public key with the same 33-byte serialized form and
  the same decode errors.

## 3. XEdDSA sign/verify (ordinary keys are parcel 2; prepared keys here)

Full ordinary sign/verify semantics are already sealed in parcel 2 and are
not re-sealed here. This parcel adds the prepared forms:

- `PreparedVerifyingKey::new(pub)` decompresses once and **rejects at
  prepare time** with `InvalidKey`: u not below the field prime
  (`u >= p = 2^255 - 19`), u with no Edwards point (twist), and small-order
  points. Its `verify_signature` then applies the parcel-2 verify rules
  with the sign bit taken from signature bit 511; malformed signatures
  (including lengths other than 64) verify as `false`, never an error.
- `PreparedSigningKey` precomputes the normalized scalar (clamp, reduce
  mod l, negate when the Edwards public encoding has sign bit 1, clearing
  that bit). Signing with injected randomness must be byte-identical to
  ordinary provider signing with a source that fills the same bytes.
  Ordinary `PublicKey::verify_signature` accepts the result.

## 4. Provider crypto

- `sha256(data)`, `hmac_sha256(key, parts...)`: standard HMAC-SHA-256 over
  the concatenation of parts; keys of any length accepted. Splitting the
  message into parts never changes the tag.
- `chain_step(key32) -> (seed, next_key)`: `seed = HMAC(key, 0x01)`,
  `next_key = HMAC(key, 0x02)`.
- `hkdf_sha256(salt, ikm, info, out)`: RFC 5869 with SHA-256.
  `hkdf_sha256_zero_salt(ikm, info, out)` is exactly generic HKDF with a
  32-byte all-zero salt (the oracle's prefix optimization must not change
  results). Output longer than 8160 bytes fails with engine `Crypto`.
- Root step: `HKDF(salt=root, ikm=shared_secret, info="WhisperRatchet")`,
  64 bytes, split `next_root || chain_key`. A zero shared secret never
  reaches this step (agreement rejects it first, section 2).
- Message-key expansion: `HKDF-zeronsalt(seed, "WhisperMessageKeys", 80)`
  split `cipher_key(32) || mac_key(32) || iv(16)`.
- Sender-key expansion: `HKDF-zeronsalt(seed, "WhisperGroup", 48)` split
  `iv(16) || cipher_key(32)` - note the reversed order vs message keys.
- AES-256-CBC with PKCS#7 padding for all message encryption. Padding
  failures on decrypt (including ciphertext lengths that are not a
  multiple of 16, and empty ciphertext) are `InvalidCiphertext`
  ("invalid ciphertext framing or padding"). First-block tampering that
  leaves valid padding decrypts to altered plaintext at the CBC layer;
  the Signal MAC above it is what rejects such messages end to end.

## 5. X3DH session setup (classic)

Both sides first verify trust policy outside the engine; the initiator
then verifies Bob's signed-prekey signature: XEdDSA verify with Bob's
identity public key over `0x05 || bob_signed_prekey_pub`. Failure is
engine `Authentication` ("authentication failed").

Initial secrets transcript: `0xFF * 32 || DH1 || DH2 || DH3 [|| DH4]`
where, for initiator Alice (identity `IKa`, ephemeral/base `EKa`) and Bob
(signed prekey `SPKb`, identity `IKb`, optional one-time prekey `OPKb`):

- `DH1 = DH(IKa, SPKb)`, `DH2 = DH(EKa, IKb)`, `DH3 = DH(EKa, SPKb)`,
  `DH4 = DH(EKa, OPKb)` (present only when a one-time prekey exists).

Keys are `HKDF-zeronsalt(transcript, "WhisperText", 64)` split
`root || chain`. Every DH output must be non-zero or the whole setup is
`Crypto`. A PQXDH KEM secret, when present, would be appended after DH4
with the PQXDH info string; that path is out of scope here.

Initiator session: version 3, metadata root is the output of one fresh
root step (new ratchet keypair from injected randomness, agreement with
`SPKb`), sender chain = new ratchet key with the stepped chain key,
receivers = one chain at `SPKb` with the initial chain key,
`pending_pre_key` records the one-time id, signed-prekey id, Alice's base
public key (and nothing Kyber here).

Responder session: version 3, metadata root is the initial root, sender
chain = local signed prekey keypair with the initial chain key, no
receivers, `alice_base_key` = Alice's base public key. The responder
rejects a non-canonical remote base key (`u >= p`, twist, or non-prime
order points) with `NonCanonicalBaseKey` before deriving anything.

## 6. Double Ratchet (pairwise)

Chain step for message i uses `chain_step` (section 4): the seed expands
to that message's cipher/mac/iv (section 4). Receiving plans ahead:
messages before the chain index consume stored skipped seeds (each key
once; a second delivery is `Duplicate`); messages ahead store every
skipped seed up to the target, bounded by the future limit
(`index - current > limit` is `FutureMessage`; equality is allowed).
Skipped retention per chain is capped at `MAX_SKIPPED = 2000` seeds.

Encrypt (version must be 3 or 4, else `Version`):
`SignalMessage = version_byte || protobuf{1: tagged sender ratchet,
2: counter, 3: previous_counter, 4: CBC ciphertext} || mac8`, where
`mac8` is the first 8 bytes of
`HMAC(mac_key, tagged(local_identity) || tagged(remote_identity) ||
unsigned_message)`. The tagged pair order is sender-identity first;
verify on the receiving side mirrors it. `previous_counter` is the
sender chain index of the previous ratchet step minus one (saturating
at 0), i.e. the last counter used under the previous ratchet key.

Decrypt: decode, find the receiver chain by ratchet public key. Same
ratchet: plan within that chain, authenticate, decrypt. New ratchet:
first run the old sender chain's root step with the incoming ratchet key
to get the receiving chain, authenticate and decrypt the message, and
only then generate a fresh sending ratchet (injected randomness), step
the root again, and commit all updates. Authentication failure at any
point leaves the session byte-identical (no skipped keys are consumed,
no ratchet step is kept), so a later valid message still decrypts.
Receiver chains are capped at `MAX_RECEIVER_CHAINS = 5` (oldest dropped).
Message size budget (`MAX_MESSAGE_SIZE`) is enforced excluding the
version byte and the trailing MAC on encrypt, and excluding the version
byte alone for wrapped prekey messages.

Prekey wrapper: while `pending_pre_key` is set, encrypt wraps the
SignalMessage as `version_byte || protobuf{1: prekey_id?, 2: tagged base
key, 3: tagged identity, 4: inner SignalMessage, 5: registration,
6: signed_prekey_id, 7: kyber_prekey_id?, 8: kyber_ciphertext?} || suffix`
with fields 5-8 written after the inner message bytes. `decrypt_pre_key`
matches wrapper identity, base key, and registration against the supplied
responder parameters (`IdentityChanged` on any mismatch), requires the
one-time-prekey presence to agree with local state (`MissingKey`), then
establishes the responder session on a clone and only publishes it after
the inner message authenticates. A non-canonical wrapper base key is
`NonCanonicalBaseKey`. Kyber field presence must match local Kyber state
(`MissingKey`); the KEM itself is out of scope.

## 7. Sender Keys (groups)

Chain keys step with the same `chain_step`. Expanding a sender seed uses
section 4's reversed split. `SenderKeyMessage = version_byte(0x33) ||
protobuf{1: id, 2: iteration, 3: CBC ciphertext} || signature(64)`, the
XEdDSA signature (signing key = the sender state's signing key) covering
everything before the signature; verification happens before any chain
step on decrypt, against the state whose `id` matches (unknown id is
`MissingKey` before signature checks, and signature failure is
`Authentication`).

Distribution messages (`0x33 || protobuf{1: id, 2: iteration,
3: chain_key, 4: tagged signing_key}`) create or update recipient state.
Creating is idempotent while a signing state exists: it returns the
current distribution (current iteration and chain key) without minting a
new state. Processing logic pinned here: a repeat distribution with the
same id **and** signing key retains the existing state wholesale (position
and skipped seeds are preserved even if the advertised iteration is
newer); a distribution with the same id but a different signing key
discards the old state. Sender states are capped at
`MAX_SENDER_STATES = 5`, newest first. Sending with no state, or with a
receiving-only state, is `MissingKey` (after the reservation gate,
section 8). Receiving ahead stores skipped seeds like pairwise chains,
bounded by `MAX_SKIPPED`; the future gap beyond `PEER_FUTURE_LIMIT` is
`FutureMessage`, and consumed iterations replay as `Duplicate`.

Sender ids are 4 injected-random bytes read little-endian and masked
with `0x7fffffff`.

## 8. Reservations (durable counter gate)

Encrypt (pairwise and sender-key) requires permission for the message
index: `waived || (committed && ceiling.is_some() && index < ceiling)`,
else `ReservationRequired`. `prepare(next_counter, count, incarnation)`
requires `1 <= count <= 2000` (`Encoding("invalid reservation size")`),
computes `ceiling = next_counter + count` with overflow as
`CounterExhausted`, and refuses a ceiling below the existing one
(`Encoding("reservation cannot decrease")`); preparing clears
committed/waived. `mark_committed()` is called after durable persistence.
`waive()` is the explicit opt-out (host supplies its own persistence
guarantee) and is required by the sealed transcripts. A DH ratchet step
on receive rebases the ceiling to at most 64 and clears committed (the
numerical horizon survives, the proof does not). Failed prepares leave
the previous reservation untouched.

## 9. Wire codecs

Protobuf field rules shared by all engine messages: unknown fields are
ignored, duplicates are last-wins, non-canonical varints are accepted,
field number 0 or above `0x1fffffff` is `Encoding("invalid field
number")`, unsupported wire types are `Encoding("unsupported wire
type")`, truncated varints/fields have their own encoding errors, and a
body over the size budget is `Encoding("protobuf size limit")`.

- Pairwise versions: first byte `(version << 4) | version`; decode
  requires high nibble 3 or 4 (else `Version`), and at least the trailing
  MAC present (`Encoding("missing authentication trailer")`). Missing
  ratchet is `MissingKey`, missing counter/ciphertext are
  `Encoding("missing counter")` / `Encoding("missing ciphertext")`;
  `previous_counter` defaults to 0.
- Sender messages require version byte `0x33` exactly (high nibble 3 in
  the pairwise sense is not enough: 0x44 is `Version` here).
- `tagged_key(pub) = 0x05 || pub`. Public fields accept tagged or raw
  32-byte forms; anything else is `Encoding("invalid public key")`.
- Prekey wrapper decode validates the inner SignalMessage during decode,
  requires the Kyber fields as a pair
  (`Encoding("incomplete kyber prekey fields")`), enforces the Kyber id
  limit (section 1), and reports missing message/signed-prekey/base-key
  as `MissingKey`.
- Distribution decode requires all four fields (`MissingKey` otherwise)
  and a 32-byte chain key (`Encoding("invalid byte length")`).
- U32 fields overflowing u32 are `Encoding("u32 overflow")`.

## 10. Errors

Engine errors (code, display): `Encoding(s)` -> `invalid encoding: {s}`;
`Version` -> `unsupported protocol version`; `Crypto` ->
`cryptographic operation failed`; `Authentication` ->
`authentication failed`; `InvalidCiphertext` ->
`invalid ciphertext framing or padding`; `Duplicate` ->
`message key already consumed or unavailable`; `ClosedChain` ->
`receiver chain is closed`; `FutureMessage` ->
`message counter exceeds the permitted future gap`; `CounterExhausted`
-> `counter exhausted`; `MissingKey` ->
`required session or key is missing`; `IdentityChanged` ->
`identity key changed`; `ReservationRequired` ->
`durable counter reservation is required`; `NonCanonicalBaseKey` ->
`prekey message base key is not a canonical curve25519 point`.
Curve errors are in section 2. No input to any decoder may trap the
candidate; typed errors only.

## 11. Invariants (runner-generated)

Interleaved-direction round-trips; random out-of-order permutations;
single-byte tamper always a typed error with state preserved; future-gap
boundary at exactly the limit vs limit+1 (peer and self); chain counter
exhaustion at `u32::MAX` is `CounterExhausted` without wrapping;
random/mutated wire bytes never trap; X3DH symmetry for random injected
keys; skipped retention bounded at 2000 with evicted keys as `Duplicate`;
sender-key missing/foreign states are typed errors; reservation ceilings
are monotonic and encrypt obeys the committed/waived gate.
