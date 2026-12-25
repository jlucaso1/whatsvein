# Parcel 11 slice 11a coverage

Oracle pin `162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`. Slice 11a
is the first slice of the VoIP parcel; it does not close parcel 11.

## Covered

| Oracle file | Status |
|---|---|
| `wacore/src/voip/demux.rs` | C: classification, group-forwarding unwrap, typed error. |
| `wacore/src/voip/audio.rs` | C for format decisions, escape, packetize/depacketize, config. The foreign codec trait is platform-supplied; only its error taxonomy is modeled. |
| `wacore/src/voip_control/audio_format.rs` | C as support: format table, sibling, validity, payload types. |
| `wacore/src/voip/opus_packet.rs` | C as support: strict shape read and total samples. |
| `wacore/src/voip/codec_probe.rs` | C: promote-once probe over explicit state. |
| `wacore/src/voip/e2e_srtp.rs` | C: HKDF/AES-CM derivation, IV, CTR crypt, SRTCP protect/unprotect, both ROC trackers. |
| `wacore/src/voip/warp.rs` | P as support: MI tag compute/verify/append (re-exported by `e2e_srtp.rs`). Piggyback extension selection stays with the engine (11b). |
| `wacore/src/voip/fec.rs` | C: header codec, parity encode, recovery, sender grouping/planning. |
| `wacore/src/voip_control/mod.rs` | P as support: `VideoFecConfig` fields, defaults, disabled. |
| `wacore/src/voip/fec_receive.rs` | C: hold, repair, pending, expiry, statistics. The recovered-packet callback collapses into the released list plus the rebuilt flag. |
| `wacore/src/voip/group_audio.rs` | C: mixer queues, priming, saturation, framer. |
| `wacore/src/voip/rtp.rs`, `rtcp.rs` | P as support: version/RTCP classification and header length only. |

## Out, declared

DTLS, SCTP, ICE, STUN transactions, sockets and relay transport;
Opus and MLow encode/decode and the foreign codec implementations;
`driver.rs` and `engine.rs` orchestration (slice 11b); the client
VoIP facade and signaling (slice 11c); RTP stream/header encoding,
RTCP reports, H.264, SFrame, HBH SRTP, and the MLow codec are later
slices. No live call, relay, or real-account proof is claimed.

## Divergences

- State is explicit values with transitions returning the next
  state, where the oracle mutates in place. Observable outcomes,
  including statistics and release order, are the sealed contract.
- The FEC mask is two u64 words (`mask_lo`, `mask_hi`) because
  Blood has no u128; bit numbering is unchanged.
- PCM samples are i64 values in i16 range; mixing saturates to
  that range exactly as the oracle saturates i16.
- Sequence numbers, SSRCs, timestamps, and counters are u64 values
  masked to their wire widths where the oracle wraps.
- `packetize`/`depacketize` return a new packet where the oracle
  rewrites in place; error kinds, messages, and bytes match.
- SHA-1/HMAC-SHA1 and the AES-128 block are local implementations
  (Blood std has AES-GCM and SHA-256 only); HKDF is `std.crypto`.
  The sealed fixtures compute the same values independently in
  Python (hashlib/hmac plus a transcribed AES-128).
- Fixtures are transcribed from the oracle pin by
  `oracle/seal_11a.py` and computed independently of the candidate;
  the Rust oracle was read, not executed, for this slice.
