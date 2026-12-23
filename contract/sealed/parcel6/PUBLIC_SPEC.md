# Parcel 6 (PQXDH / ML-KEM-1024) public spec

This file is the part of the contract the Controller hands to the Author.
It has no expected vectors. Those stay sealed.
Behavior oracle is `oxidezap/whatsapp-rust` `wacore/libsignal`
(`engine/kem.rs`, `engine/pairwise.rs`, `engine/codec.rs`, `engine/wire.rs`,
`engine/state.rs`, `protocol/records.rs`) and `wacore/src/iq/prekeys.rs`.
KEM vectors come from the FIPS 203 ML-KEM-1024 deterministic algorithms
with the NIST ACVP key generation vector (ACVP-Server
c719d09ba78c58c8a2083f0967c23fafb2e088bc, ML-KEM-keyGen-FIPS203, group 3
case 51) as the anchor case.
Blood 0.0.19. Std and official Blood packages only. Zero third-party deps.
A divergence between Blood and Rust is a port bug, including pinned oracle
asymmetries.

## Scope

In scope, all in `parcels/parcel6-pqxdh/` with namespace `parcel6_pqxdh`:

- ML-KEM-1024 from scratch on Blood std: polynomial arithmetic mod
  q = 3329, NTT and inverse NTT, base multiplication, centered binomial
  sampling (eta = 2), rejection sampling from SHAKE128, compression
  codecs for du = 11 and dv = 5, message encode/decode.
- KEM operations keyed by the 64-byte FIPS 203 seed `d || z`:
  public key expansion, encapsulation with the modulus check,
  decapsulation with implicit rejection (Fujisaki-Okamoto transform).
- PQXDH session establishment core: the X3DH transcript with the KEM
  shared secret appended, HKDF info selection, session version.
- Kyber prekey record storage codec (local form only).
- Kyber wrapper fields 7 and 8 of the prekey signal message, and the
  pairwise version byte helpers.
- Signed Kyber prekey node shape (3-byte big-endian id) and the PQ gate
  arithmetic (clamping, id wraparound, upload rejection).

Out of scope:

- Double Ratchet message encrypt/decrypt, archived sessions, stores,
  async protocol adapters. Those belong to earlier parcels.
- Classic X3DH agreement itself. `initial_secrets` takes the DH outputs
  as explicit inputs, matching the oracle seam.
- Noise handshake PSK/KEM use (ML-KEM-512), sender keys, group sessions.
- Upload orchestration, server interaction, retry receipts beyond the
  gate and classification arithmetic in section 6.
- Any hidden entropy or clock reads. All randomness is an explicit
  byte parameter.

## 1. Constants

- `Q = 3329`, `N = 256`, `K = 4` (ML-KEM-1024 parameters, FIPS 203).
- `PUBLIC_KEY_SIZE = 1568`, `CIPHERTEXT_SIZE = 1568` (raw key and
  ciphertext, no type prefix byte).
- `SEED_SIZE = 64` (`d || z`), `SHARED_SECRET_SIZE = 32`.
- `KYBER_PRE_KEY_ID_LIMIT = 16777215` (2^24 - 1, exclusive upper bound;
  16777215 itself is refused).
- `PQXDH_VERSION = 4`, classic sessions are version 3.
- `PQXDH_INFO = "WhisperText_X25519_SHA-256_CRYSTALS-KYBER-1024"`,
  classic info is `"WhisperText"`.
- Gate defaults: batch 10, max keys 200. Gate ceilings: batch 256,
  max keys 4096.

Errors: one enum `KemError` with `Encoding(str)` and `Crypto`.
`Encoding(d)` renders as `"invalid encoding: " ++ d`. `Crypto` renders
as `"cryptographic operation failed"`. Oracle detail strings used here:
`kyber public key length`, `invalid kyber public key`,
`kyber ciphertext length`, `kyber prekey id out of range`,
`incomplete kyber prekey fields`, `expected varint`, `expected bytes`,
`u32 overflow`, `invalid byte length`, `missing required field`,
`timestamp must be fixed64`, `invalid field number`,
`field number overflow`, `truncated varint`, `varint overflow`,
`truncated field`, `unsupported wire type`, `length overflow`,
`protobuf size limit`, `stored protobuf size limit`,
`stored protobuf field budget exceeded`.

## 2. KEM

`public_key(seed: [u8; 64]) -> Vec<u8> fails { KemError }`

KeyGen internal (FIPS 203): `(rho, sigma) = SHA3-512(d || byte(K))`.
Matrix `A[i][j] = SampleNTT(rho || byte(j) || byte(i))` (SHAKE128
rejection sampling, 12-bit values kept when below q).
`s[j] = PRF(sigma, j)`, `e[j] = PRF(sigma, K + j)` for j in 0..K, where
PRF is SHAKE256(seed || nonce) squeezed to `eta * N / 4` bytes and CBD2
expanded. `t = A * s + e` in the NTT domain. Encapsulation key is
`Encode12(t[0]) || ... || Encode12(t[K-1]) || rho`, 1568 bytes.
The decapsulation key used internally is the expanded `s` in the NTT
domain, `H(ek) = SHA3-256(ek)`, and `z`. Only the 64-byte seed is stored
by callers.

`encapsulate(public: [u8], randomness: [u8; 32]) -> (Vec<u8>, [u8; 32]) fails { KemError }`

1. Wrong public length: `Encoding("kyber public key length")`.
2. Modulus check: any of the 1024 decoded 12-bit coefficients of the
   first 1536 bytes at or above q gives
   `Encoding("invalid kyber public key")`, before the randomness is used.
3. `(K, r) = SHA3-512(randomness || H(ek))`. Encryption randomness is
   `y[j] = PRF(r, j)`, `e1[j] = PRF(r, K + j)`, `e2 = PRF(r, 2K)`, all
   eta = 2. With `A^T` the transpose matrix (entry `[i][j]` sampled as
   `SampleNTT(rho || byte(i) || byte(j))`), `u = INTT(A^T * y) + e1` and
   `v = INTT(t . y) + e2 + Encode1(randomness)`, where Encode1 maps bit
   1 to (q+1)/2 = 1665. Ciphertext is `Compress11(u)` per component
   (352 bytes each) followed by `Compress5(v)` (160 bytes).

`decapsulate(seed: [u8; 64], ciphertext: [u8]) -> [u8; 32] fails { KemError }`

1. Wrong ciphertext length: `Encoding("kyber ciphertext length")`.
2. Re-expand the seed. Decompress u and v, compute
   `m' = Decode1(v - INTT(s . u))` where Decode1 is Compress1.
3. `(K', r') = SHA3-512(m' || H(ek))`, re-encrypt with randomness `m'`
   to get `c'`. If `c' == ciphertext` return `K'`, else return
   `SHAKE256(z || ciphertext, 32)` (implicit rejection). The comparison
   and selection must not branch on secret data in a way that leaks the
   re-encryption result; a constant-time compare and select is required
   care, while the equality result itself is public.

Compression (FIPS 203): `Compress_d(x) = round(2^d * x / q) mod 2^d`,
`Decompress_d(y) = round(q * y / 2^d)`, packed little-endian bit order.

NTT: forward transform with `zeta(i) = 17^BitRev7(i) mod q`, stages
len = 128, 64, ..., 2, butterflies `t = zeta * r[j+len]`,
`r[j+len] = r[j] - t`, `r[j] += t`, zeta index starting at 1.
Inverse: stages len = 2, 4, ..., 128, zeta index descending from 127,
`r[j] = t + r[j+len]`, `r[j+len] = (r[j+len] - t) * zeta`, then scale
every coefficient by 128 inverse mod q. Base multiplication per pair
uses gamma = zeta(64 + i) for coefficients (4i, 4i+1) and -gamma for
(4i+2, 4i+3): `r0 = a1*b1*gamma + a0*b0`, `r1 = a0*b1 + a1*b0`.

## 3. PQXDH transcript

`initial_secrets(dh1, dh2, dh3: [u8; 32], dh4: Option<[u8; 32]>, kem: Option<[u8; 32]>) -> ([u8; 32], [u8; 32], u32) fails { KemError }`

Transcript is `0xFF * 32 || dh1 || dh2 || dh3`, then dh4 when present,
then the KEM secret when present. If any supplied DH output is all
zero bytes, fail `Crypto` (each output checked separately).
HKDF-SHA256 with a 32-byte zero salt expands 64 bytes: root is the
first 32, chain key the last 32. Info is `PQXDH_INFO` when kem is
present, else `"WhisperText"`. Version is 4 when kem is present, else 3.

`session_version_for(kem_present: bool) -> u32` returns 4 or 3.
`pqxdh_info() -> Vec<u8>` returns the info bytes.

## 4. Kyber prekey record (local storage form)

`KyberPreKeyRecord { id: u32, seed: [u8; 64], signature: [u8; 64], timestamp: u64, last_resort: bool }`

`encode_kyber_record(rec) -> Vec<u8>` emits protobuf fields in order:
1 varint id, 2 bytes seed, 3 bytes signature, 4 fixed64 timestamp,
5 varint last_resort (0 or 1). All five fields always.

`decode_kyber_record(data: [u8]) -> KyberPreKeyRecord fails { KemError }`

Scan with the storage limits first: input over 128 MiB fails
`Encoding("stored protobuf size limit")`; more than 131072 fields
fails `Encoding("stored protobuf field budget exceeded")`.
Duplicate fields keep the last occurrence. Then, in this order:

1. id is field 1 as u32 (absent means 0; wrong type is
   `Encoding("expected varint")`, above u32 max is
   `Encoding("u32 overflow")`). Id at or above the limit fails
   `Encoding("kyber prekey id out of range")`.
2. timestamp is field 4: fixed64 value, absent means 0, any other wire
   type fails `Encoding("timestamp must be fixed64")`.
3. seed is field 2: absent `Encoding("missing required field")`,
   non-bytes `Encoding("expected bytes")`, length other than 64
   `Encoding("invalid byte length")`.
4. signature is field 3 with the same rules.
5. last_resort is field 5 as u32 (absent means 0), true when nonzero.

`valid_kyber_id(id) -> bool` is `id < KYBER_PRE_KEY_ID_LIMIT`.

## 5. Wrapper fields and version byte

`KyberFields { id: Option<u32>, ciphertext: Option<Vec<u8>> }`

`encode_kyber_suffix(kyber_id: u32, ciphertext: [u8]) -> Vec<u8>` emits
field 7 varint then field 8 bytes.

`decode_kyber_fields(body: [u8]) -> KyberFields fails { KemError }`
scans the message body (16 MiB limit, `Encoding("protobuf size
limit")`), checking field types as encountered: field 7 must be a
varint u32, field 8 must be bytes. Last occurrence wins. After the
scan, exactly one of id or ciphertext present fails
`Encoding("incomplete kyber prekey fields")`, then an id at or above
the limit fails `Encoding("kyber prekey id out of range")`.

`version_byte(v: u8) -> u8` is `(v << 4) | v`. `pqxdh_version_byte()`
is 0x44. `is_pairwise_version(byte)` is true when the high nibble is
3 or 4.

Protobuf scan rules shared by sections 4 and 5: varint reads at most
10 bytes, a 10th byte above 1 fails `Encoding("varint overflow")`;
truncation fails `Encoding("truncated varint")` or
`Encoding("truncated field")`. Tag field number above u32 max fails
`Encoding("field number overflow")`; zero or above 536870911 fails
`Encoding("invalid field number")`. Wire types 0, 1, 2, 5 are varint,
fixed64, length-delimited, fixed32; anything else fails
`Encoding("unsupported wire type")`.

## 6. Node shape and gates

`KyberPreKeyNode { id: u32, public: Vec<u8>, signature: [u8; 64] }`

`kyber_node_id_bytes(id) -> [u8; 3]` is the low three bytes of the
big-endian u32 encoding.

`parse_kyber_node(id_bytes, value, signature) -> Option<KyberPreKeyNode>`
returns none when the id bytes are not exactly 3, when the id is at or
above the limit, when value is not 1568 bytes, or when signature is
not 64 bytes. Malformed entries read as absent, never as errors.

`PqGates { keys_upload: bool, one_to_one: bool, batch: u32, max_keys: u32 }`

`pq_gates_from_props(keys_upload, one_to_one_flag, batch: i64, max_keys: i64) -> PqGates`:
max_keys clamps with default 200 and ceiling 4096; batch clamps with
default 10 and ceiling 256, then takes the minimum with max_keys.
Clamping: value at or below 0 gives the default; a value above u32
max gives the ceiling; otherwise the value capped at the ceiling.
`one_to_one` is `keys_upload && one_to_one_flag`.

`kyber_id_at(start: u32, offset: u32) -> u32` is
`(start + offset) mod KYBER_PRE_KEY_ID_LIMIT`.
`is_request_error(code: u64)` is 400 <= code < 500.
`upload_rejected(code)` equals `is_request_error(code)`.

## 7. Invariants

- `decapsulate(seed, encapsulate(public_key(seed), m).0) == encapsulate(...).1`
  for every seed and randomness.
- A one-bit ciphertext change changes the decapsulated secret
  (implicit rejection key), except with negligible probability.
- `decode_kyber_record(encode_kyber_record(r)) == r` for every record
  with a valid id.
- No path reads hidden entropy, a clock, filesystem, or network.
