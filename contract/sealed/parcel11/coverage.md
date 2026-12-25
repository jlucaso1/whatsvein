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

# Parcel 11 slice 11b coverage
Oracle pin `162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`. Slice
11b opens parcel 11; it does not close it.
| `wacore/src/voip/engine.rs` | P: constants, sequential tx ids, auth-token selection, setup and config validation, input/output taxonomy, allocate/keepalive/RTCP/playout deadlines and timeout decisions, readiness and media-connected rule, rekey decision, video gate and announcement, peer-keyframe throttle, playout bounds/ceiling/drain. Packet, codec, SRTP, group-media and RTCP-content paths stay out (11a and later). |
| `wacore/src/voip/driver.rs` | P: send-batch kinds, queue caps and shed order, keyframe gate, enqueue/FEC/H.264 coalescing decisions over explicit packet classification, purge/congestion/reconnect/cancel, pop priority, video pacer, publication forcing, fatal group-error classification, keyframe announcement. The async loop, channels and transport stay host-side. |
| `src/voip/state.rs` | P: subsystem name, collections, provider/dialer precedence, memory collection shape, connection cleanup. |
| `src/voip/session.rs` | C for the re-exported direction, phase and session model (`voip_control/signaling.rs`); media pipeline composition stays out. |
| `src/voip/registry.rs` | P for the re-exported registry core (`voip_control/registry.rs`): generations, ringing admission and tokens, accept/reject, dismiss/terminate targets, media-connected commit, removal, abort-all, close reasons. Group roster/epoch, video negotiation, pending initial controls, capability and orientation retention stay with later slices. |
| `src/voip/events.rs` | C for queue semantics over the event taxonomy (`voip_control/events.rs`): bounded single-reader queue, force-send preservation, byte budget, drain after close. |
| `wacore/src/types/call.rs` | P: action wire taxonomy, reject/terminate reason classification, video-state wire values and predicates, stale-offer and missed/elsewhere decisions. Stanza parsing stays parcel 8. |
Media crypto and FEC (slice 11a), transport DTLS/SCTP/ICE,
facade client (slice 11c), group media/roster/epoch internals,
codecs, real sockets, timers and tasks.
- Host objects become presence flags, ids and explicit
  monotonic millisecond inputs; JIDs are strings and group
  snapshots a presence flag.
- Event heap accounting takes explicit payload part sizes;
  report-block and feedback element sizes are model constants
  (32 and 16 bytes) instead of Rust `size_of` values.
- Playout drain decides over sample counts, not sample values.
- Packet classification (STUN, FEC, H.264, marker, keyframe)
  is an explicit input; parsing stays with its parcels.
- Close records replace entry-drop side effects, in removal
  order; supersession records a local close.
- Fixtures are computed by `oracle/seal_11b.py` independently
  of the candidate; the Rust oracle was not executed.

# Parcel 11 slice 11e coverage

Oracle pin `162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`.
Append-only after P11-0989 (11a 445 + 11b 544). This slice
does not close parcel 11 and is not a complete codec.

## Covered

| Oracle file | Lines | Status |
|---|---:|---|
| `wacore/src/voip/mlow/toc.rs` | 184 | C: smpl TOC parse, CELT-escape duration. |
| `wacore/src/voip/mlow/red.rs` | 154 | C: SplitRed depacketization, typed errors. |
| `wacore/src/voip/mlow/multiframe.rs` | 316 | C: envelope detection and split, typed errors. |
| `wacore/src/voip/mlow/rangecoder.rs` | 879 | C: complete ec_enc/ec_dec, every primitive, bit-exact vectors. |
| `wacore/src/voip/mlow/decoder.rs` | 1514 | P: routing, operating-point guard, SID/off-point/concealment sizing, endpoint check, report/counters/reset, redundancy. Active-body decode out. |
| `wacore/src/voip/mlow/encode.rs` | 1071 | P: frame-length validation, error taxonomy, sanitize/normalize, TOC selection, pulse geometry. Analysis and entropy symbol order out. |
| `wacore/src/voip/mlow/smpl_vad.rs` | 627 | P: threshold and DTX hangover packet decision. Filterbank/noise tracking out. |
| `src/voip/audio.rs` | 367 | P: libopus construction parameters, validation, concealment, error mapping, foreign seam as effect. libopus out, as in the oracle. |

## Out, declared (the remaining MLow body)

Bit-exact MLow encode/decode of real frames is NOT delivered.
The oracle MLow tree is 24,288 lines including tests and
generated tables; the uncovered body is the bulk of it:
`smpl_celp.rs` 2548, `tables.generated.rs` 2158,
`analysis.rs` 1856, `smpl_perc.rs` 1642, `smpl_pitch_enc.rs`
1309, `smpl_lpc.rs` 879, `smpl_celpdec.rs` 822,
`smpl_lsf_seed.rs` 763, `smpl_gennoise.rs` 758,
`smpl_lsf_quant.rs` 685, `smpl_cc_tables.rs` 662,
`smpl_synth.rs` 614, `smpl_harmcomb.rs` 541,
`smpl_harm_postfilter.rs` 485, `smpl_signal_mode.rs` 381,
`smpl_mem.rs` 297, `smpl_pulse.rs` 280, `smpl_pitch.rs` 271,
`golden.rs` 253, `smpl_pitch_seed.rs` 249,
`quality_metrics.rs` 218, `param_decode_match.rs` 218,
`smpl_decode.rs` 204, `smpl_gains.rs` 137, `smpl_nrgres.rs`
133, `smpl_tables_blob.rs` 119, `params.rs` 66, `mod.rs` 54,
plus the uncovered parts of `decoder.rs`/`encode.rs`/
`smpl_vad.rs` above and test-only files
(`quality_tests.rs` 897, `fixture.rs` 22,
`silk_lsf_cos_tab.rs` 22). Standard Opus encode/decode is
libopus in the oracle and stays platform-supplied here; no
SILK/CELT synthesis is claimed. No live call proof.

## Divergences

- Codec state is explicit values mutated through `mut`, where
  the oracle mutates in place; observable routing, counters
  and bytes are the sealed contract.
- Range-coder 32-bit fields ride in u64 masked to 32 bits;
  CDF tables are u64 entries instead of u16.
- The active-body outcome (endpoint, range error) is an
  explicit input, since the body that produces it is out.
- PCM is f64 where the oracle uses f32; sealed conversion
  vectors use exactly representable values.
- Fixtures are computed by `oracle/seal_11e.py` from
  `oracle/models_11e.py` independently of the candidate; the
  Rust oracle was read, not executed, for this slice.
