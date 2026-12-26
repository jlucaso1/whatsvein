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

# Parcel 11 slice 11c coverage
Oracle pin `162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`. Slice
11c appends 511 checks after P11-0989 (1500 total); it does not
close parcel 11.
| `src/voip/facade.rs` | P: builders, endpoint config, start preflight order, negotiated plan and capability use, answer signaling plan, device filtering, epoch claim, handle guard decisions. Async orchestration, media attach, teardown tasks and stanza sends stay host-side. |
| `src/client/voip.rs` | P: `CallError` taxonomy/messages, builder entry points, reject and group-control guard order. Client state and transport stay out. |
| `src/voip/group_control.rs` | P: waiting-room/hand/screen-share guards, heartbeat counting, call-service ACK race, late-ack handover. Stanza building is parcel 8; timers are explicit inputs. |
| `src/voip/direct_control.rs` | P: reject, group-invite answer and timeout guard decisions. |
| `wacore/src/voip_control/group.rs` | P: snapshot admission, ordering, relay carry, PID continuity, validation, waiting room, controls, rekey parking. SSRC collision derivation stays with the media engine; PID/device uniqueness is checked. |
| `wacore/src/voip_control/control.rs` | P: group control kinds/normalization, raw epoch redaction, mailbox acceptance and force-send preserving epoch, video control vocabulary, keyframe urgency slots. |
| `wacore/src/voip_control/registry.rs` | P: video negotiation transitions and epochs, orientation and capability retention, pending initial group control buffer. Entry storage and locks stay with slice 11b/host. |
| `wacore/src/voip_control/signaling_plan.rs` | C for capability selection, negotiated audio plan, peer codec selection and answer plan decisions; node building stays parcel 8. |
| `wacore/src/types/group_call.rs` | P: participant/device/roster models, caps, screen-share and waiting-room shapes. |
Transport DTLS/SCTP/ICE, relay sockets, codecs, Signal crypto
for call keys/epochs, stanza nodes, ingress dispatch, real
timers, tasks and sockets stay out, as declared.
- Host objects become presence flags, ids and explicit
  millisecond inputs; JIDs are wire strings.
- Retained-byte accounting takes explicit byte inputs instead
  of Rust `size_of`/heap walks.
- Fixtures are computed by `oracle/seal_11c.py` independently
  of the candidate; the Rust oracle was not executed.

# Parcel 11 slice 11d coverage

Oracle pin `162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`,
append-only after P11-1500. Slice 11d does not close
parcel 11 (facade 11c, group control, codecs remain).

## Covered

| Oracle file | Status |
|---|---|
| `wacore/src/voip/stun.rs` | C: wire, MI/fingerprint, allocate builders (WASM, group, Android), subscription/descriptor attrs, XOR endpoint, ping, predicates, attribute walk, error code; verify and consent answer from engine use. |
| `wacore/src/voip_control/transport.rs` | C for seam taxonomies, endpoint params and credential derivation; trait objects become decisions and effects. |
| `wacore/src/voip_control/relay_parse.rs` | P as support: `endpoint_ice_ufrag`, `token_to_ice_ufrag`, relay key for SDP, web-client port. Relay selection stays with its slice. |
| `wacore/src/voip_control/ssrc.rs` | P as support: WASM participant SSRC derivation. |
| `src/voip/transport/native.rs` | P: constants, config shape, error taxonomy and messages, RelayStack transitions, driver deliver/send/tally/goodbye decisions, dial candidates and port-choice race. The async driver loop, socket ownership and crate calls stay host-side. |
| `src/voip/transport/mod.rs` | C for the re-export seam shape. |
| DTLS 1.2 (RFC 6347/5246/5288) | Support model: record/alert/handshake wire, suites, PRF key schedule, AES-128-GCM record protection via std AEAD, flight timing, replay window. Oracle delegates to `rtc-dtls`. |
| SCTP (RFC 4960/8832) | Support model: CRC-32c, chunk wire, association/stream state, reliability mapping, fragmentation/reassembly. Oracle delegates to `rtc-sctp`/`rtc-datachannel`. |
| ICE (RFC 8445/7675) | Support model: candidate/pair/checklist, role conflict, binding attrs, consent timing. Oracle has no ICE agent; credentials only. |
| Sockets | Service effect with memory layer; live UDP over `std.sys.Net`, loopback exchange in candidate tests where the host permits UDP bind (this workbox refuses it with EPERM, also for Python; the test reports blocked there and exchanges where permitted). |

## Out, declared

Real DTLS handshake against a peer (ECDHE, certificate
generation/parsing, Finished exchange), ChaCha20-Poly1305
and CBC record protection (named only), SCTP congestion
control, RTO estimation, multihoming and retransmission,
ICE gathering, TURN and connectivity checks against a peer,
the async relay driver loop and task ownership, and any
live relay or real-account proof. `pkg/tls` is TLS 1.3 over
TCP and cannot carry DTLS, so no package is added.

## Divergences

- State is explicit values with transitions returning the
  next state and an action string where the oracle mutates
  crate objects; observable decisions are the contract.
- Addresses are `ip`/`port` pairs and strings where the
  oracle uses `SocketAddr`; error sources collapse to
  detail strings with oracle message formats.
- The dial race is a decision over completion times;
  simultaneous completions count as the web-client port
  first, and completion exactly at a deadline counts as
  inside it, where the oracle race is scheduler-timed.
- Lossy UTF-8 for `ice_pwd` replaces per byte; the oracle
  groups invalid sequences.
- Fixtures are computed by `oracle/seal_11d.py` from
  independent Python models (hashlib/hmac, binascii CRC-32,
  transcribed CRC-32c and AES-128-GCM validated against the
  NIST vector); the Rust oracle was read, not executed.

# Parcel 11 slice 11e coverage

Oracle pin `162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`.
Append-only after P11-1929 (11a 445 + 11b 544 + 11c 511 + 11d 429). This slice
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

# Parcel 11 slice 11f coverage

Oracle pin `162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`.
Append-only after P11-3817. This slice starts the MLow
analysis/synthesis body with its integer-exact parts and does
not close parcel 11 or deliver bit-exact MLow frames.

## Covered

| Oracle file | Lines | Status |
|---|---:|---|
| `wacore/src/voip/mlow/smpl_lpc.rs` | 879 | P: silk_A2NLSF fixed-point block (rshift-round, SMLAWW, bwexpander_32, trans/eval/init poly, root search) bit-exact Q15; Schur stability; interpol_4 weights and interpolated LSF. FFT/autocorrelation analysis, windows, DCT, ac2rc/rc2a/bwe f32 path, nlsf2a and stabilize loop out. |
| `wacore/src/voip/mlow/silk_lsf_cos_tab.rs` | 22 | C: 129-entry Q12 cosine table. |
| `wacore/src/voip/mlow/smpl_gains.rs` | 137 | P: gain reconstruction codebook, energy steps, gain_q reconstruction, nrgres bucket and clamp/min-offset. CDF reads out (cc tables). |
| `wacore/src/voip/mlow/params.rs` | 66 | C: parameter shapes and zero defaults. |

## Out, declared

The rest of the MLow body named in slice 11e (CELP
excitation/synthesis, pitch estimation, perceptual model,
LSF quantization/seeding, generated tables, analysis front
end, VAD internals, harmonic postfilter) and bit-exact MLow
encode/decode of real frames. No live call proof.

## Divergences

- i32 arithmetic rides in i64 with wrapping emulated where
  the oracle wraps; Q15 NLSF output is bit-exact.
- LPC stability and interpolation take f64 where the oracle
  takes f32 (its stability recursion is already f64).
- Out-of-table gain codebook reads are zero, matching the
  oracle's `get()` fallback; adjacent-rodata values the seed
  carries for larger indices stay with the cc tables.
- Fixtures are computed by `oracle/seal_11f.py` from
  `oracle/models_11f.py` independently of the candidate; the
  Rust oracle was read, not executed, for this slice.

# Parcel 11 slice 11g coverage

Oracle pin `162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`.
Append-only after P11-2585 (578 checks, parcel total 3163).
This slice continues the MLow analysis/synthesis body and
does not close parcel 11 or deliver bit-exact MLow frames.

## Covered

| Oracle file | Lines | Status |
|---|---:|---|
| `wacore/src/voip/mlow/smpl_nrgres.rs` | 133 | C: 98x4 shape codebook verbatim, frame/shape quantization, dbq reconstruction including the oracle's reference-dump vector. |
| `wacore/src/voip/mlow/smpl_signal_mode.rs` | 381 | C: sigmoid/inv-sigmoid, spectral harmonicity with cache, f2w build, five-strength classifier with tilt background, hysteresis, and the auditor-bias variant. Ground-truth fixture tests stay out (test data, not code). |
| `wacore/src/voip/mlow/smpl_gennoise.rs` | 758 | C: RAND LCG, random pulses, envelopes, MA/AR/ARMA filters, spectral factorization, noise DCT and matrix products, normalized bitrate, residual-energy decode, add_noise_uv, and the full voiced/unvoiced celp_gen_noise. Reference-vector tests stay out. |

## Out, declared

The rest of the MLow body named in slice 11e (CELP
excitation/synthesis, pitch estimation, perceptual model,
LSF quantization/seeding, generated tables, analysis front
end, harmonic postfilter) and bit-exact MLow encode/decode
of real frames. The harmonicity cache-overflow branch
(harm_ix >= cache length) is unreachable in the oracle's
valid lag domain: it needs avg_lag <= 20.48, where the
20-entry weights buffer in recompute_harmonicity overflows
first, so no sealed case exercises it. No live call proof.

## Divergences

- Float paths ride in f64 where the oracle uses f32, so
  sealed float checks carry a 1e-9 absolute-plus-relative
  tolerance; integer, index, and seed outputs are exact.
- Generator and classifier state are explicit values
  returned with the output, where the oracle mutates in
  place; the noise result is the written slice, not the
  caller's whole buffer.
- Fixtures are computed by `oracle/seal_11g.py` from
  `oracle/models_11g.py` independently of the candidate;
  the Rust oracle was read, not executed, for this slice.

# Parcel 11 slice 11h coverage

Oracle pin `162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`.
Append-only after P11-3163 (67 checks, parcel total 3230).
This slice closes the DTLS handshake gap declared out in
11d; it does not close parcel 11.

## Covered

| Area | Status |
|---|---|
| P-256 (RFC 6090) | C: Jacobian point arithmetic over std.bigint, scalar multiplication, ECDHE, point encode/decode with on-curve validation. |
| ECDSA (RFC 6979) | C: deterministic nonce generation, low-s normalization, DER signature encode/decode, sign and verify. The RFC 6979 sample vector's r value matches; s is the low-s form. |
| Certificate (RFC 5280) | C: self-signed ECDSA P-256 DER generation (wa-voip name, explicit serial/validity) and parse extracting serial, subject public key, common name, signature and SHA-256 fingerprint, with self-signature verification. |
| DTLS 1.2 handshake (RFC 6347/5246/5764) | C: full flight exchange between two endpoints — ClientHello, HelloVerifyRequest HMAC cookie, second ClientHello, ServerHello, Certificate, signed ServerKeyExchange, CertificateRequest, ServerHelloDone, client Certificate, ClientKeyExchange, CertificateVerify, ChangeCipherSpec and encrypted Finished both sides; use_srtp, supported_groups, signature_algorithms and ec_point_formats extensions; suite ECDHE_ECDSA_WITH_AES_128_GCM_SHA256; SRTP key export; flight retransmission timing; duplicate-flight resend; fatal alerts on bad cookie and bad Finished; application data with replay rejection. Sealed flights are byte-exact against the independent model. |

## Out, declared

Interop proof against an external DTLS peer (rtc-dtls, a
browser, or a live relay): the handshake is proven
endpoint-to-endpoint in Blood, not against a third party.
Other cipher suites, curves and signature schemes,
certificate chains and path validation beyond the single
self-signed certificate, session resumption,
renegotiation, incoming handshake fragmentation
reassembly, and live relay or real-account proof. The
oracle delegates DTLS to `rtc-dtls` and owns only its
configuration (client role, self-signed P-256 `wa-voip`
certificate, verification skipped, SNI `localhost`), which
this slice follows.

## Divergences

- Endpoint state is an explicit value returned with each
  flight; randoms and private keys are host inputs, where
  the oracle crate draws its own.
- ECDSA signatures are RFC 6979 deterministic with low-s
  normalization, so sealed flights are byte-reproducible;
  a peer accepting either s form interoperates.
- Fixtures are computed by `oracle/seal_11h.py` from
  `oracle/models_11h.py` independently of the candidate;
  the Rust oracle was read, not executed, for this slice.

## Slice 11i coverage (appended after P11-3817)

83 checks appended (P11-3231..P11-3313); parcel 11 total
3313. This closes the transport gaps declared out in 11d.

| Area | Coverage |
|---|---|
| TURN (RFC 8656) | C: long-term credential key via local MD5, Allocate request shapes with the 401/438 realm/nonce retry and success handling (relayed/mapped address, lifetime, expiry), Refresh including lifetime-zero delete, CreatePermission, ChannelBind, Send/Data indications, ChannelData framing with padding, XOR address codec for IPv4 and IPv6 including invalid input, and allocation, permission (300 s) and channel (600 s) expiry, refresh-due and prune timing. Wire is byte-exact against the independent model. |
| ICE gathering and nomination (RFC 8445) | C: host, server-reflexive and relay gathering with deduplication, priority ordering and completion (including failure completion), connectivity-check pacing over the existing checklist, regular nomination by the controlling agent, controlled completion on USE-CANDIDATE, selected pair, pair failure advancing to the next pair, and 487 role-conflict switch/keep on check errors. |
| SCTP congestion (RFC 4960) | C: initial window, send-window accounting against cwnd and peer rwnd, slow start, congestion avoidance with partial bytes acked, SACK cumulative and gap-block processing, miss indications, fast retransmit on four miss indications with ssthresh/cwnd adjustment, RTO estimation (alpha 1/8, beta 1/4, Karn via non-retransmitted samples, 1 s/60 s clamping), and timeout retransmission with cwnd collapse to one MTU and RTO backoff. |

## Out, declared

Live TURN server, STUN server or peer connectivity proof:
wire and state machines are sealed against independent
models, not a third party. Multihoming and alternate-path
retransmission, SCTP bundling policy beyond flight-size
accounting, and any live relay or real-account proof. The
oracle delegates SCTP to `rtc-sctp` and has no ICE agent;
these are support models named as such.

## Divergences

- Allocation, gatherer, agent and congestion state are
  explicit values; clocks, transaction ids and credentials
  are host inputs.
- RTO arithmetic is integer milliseconds.
- Fixtures are computed by `oracle/seal_11i.py` from
  `oracle/models_11i.py` independently of the candidate;
  the Rust oracle was read, not executed, for this slice.

## Slice 11j coverage (appended after P11-3817)

140 checks appended (P11-3314..P11-3453); parcel 11 total
3453. This continues the MLow body with `smpl_vad.rs`
complete.

| Area | Coverage |
|---|---|
| SILK fixed point | C: sat16, SMULWB/SMLAWB/SMULWW/SMULBB/SMLABB, ADD_POS_SAT32, CLZ32/ROR32/CLZ_FRAC, lin2log, SQRT_APPROX and sigm_Q15, exact at edge values. |
| VAD (smpl_vad.rs) | C: initial state, 2-band allpass filterbank three times, ARMA highpass on the lowest band, per-band energies, noise-level tracking, SA_Q8 speech-activity probability, per-packet DTX hangover with coded_as_active_voice and speech_detected, tuning fields and framelen variants, over explicit state. SA_Q8 and final state are exact. |

## Out, declared

The rest of the MLow body (CELP excitation/synthesis, pitch
estimation, perceptual model, LSF quantization/seeding,
generated tables, analysis front end, harmonic postfilter)
and bit-exact MLow encode/decode of real frames.

## Divergences

- State is an explicit value returned with each packet;
  PCM rides in i64 where the oracle uses i16/i32, with i32
  wrapping emulated. The probability is SA_Q8/256 in f64
  where the oracle returns f32.
- Fixtures are computed by `oracle/seal_11j.py` from
  `oracle/models_11j.py` independently of the candidate;
  the Rust oracle was read, not executed, for this slice.
  The model was cross-checked against the oracle testdata
  ground truth (180 SA records and 110 routing packets,
  zero mismatches) before sealing.

## Slice 11k coverage (appended after P11-3817)

36 checks appended (P11-3454..P11-3489); parcel 11 total
3489. This continues the MLow body with `smpl_harmcomb.rs`
complete.

| Area | Coverage |
|---|---|
| HP postfilter (smpl_harmcomb.rs) | C: cos_approx, default-corner and pitch-lag comb coefficients with corner clamping, cos^2 down-ramp, 3-tap FIR, ARMA2 kernel at boundary lengths, and full frames: unvoiced default curve, steady voiced lag, lag-change overlap-add up and down, small lag change without overlap, voiced/unvoiced transitions, the 1.25 lag-ratio boundary, copy-state semantics, and final persistent state. |

## Out, declared

The rest of the MLow body (CELP excitation/synthesis, pitch
estimation, perceptual model, LSF quantization/seeding,
generated tables, analysis front end, harmonic postfilter
core) and bit-exact MLow encode/decode of real frames.

## Divergences

- State is an explicit value returned with each frame; the
  oracle scratch buffers carry no state and are not modeled.
  Float paths ride in f64 where the oracle uses f32, so
  sealed float checks carry a named 1e-9 tolerance.
- Fixtures are computed by `oracle/seal_11k.py` from
  `oracle/models_11k.py` independently of the candidate;
  the Rust oracle was read, not executed, for this slice.

## Slice 11l coverage (appended after P11-3817)

24 checks appended (P11-3490..P11-3513); parcel 11 total
3513. This continues the MLow body with
`smpl_harm_postfilter.rs` complete.

| Area | Coverage |
|---|---|
| Harmonic postfilter | C: lag-to-filter-bucket mapping at edges, LP filter bank rows, and full 960-sample packets: unvoiced, steady voiced lag, lag sweep 32..320, voiced-to-silence zero-input response, bitrate extremes, fractional lag rounding, and final persistent state including StateComb windows. |

## Out, declared

The rest of the MLow body (CELP excitation/synthesis, pitch
estimation, perceptual model, LSF quantization/seeding,
generated tables, analysis front end) and bit-exact MLow
encode/decode of real frames.

## Divergences

- State is an explicit value returned with each packet.
  Float paths ride in f64 where the oracle uses f32, so
  sealed float checks carry a named 1e-9 tolerance.
- Fixtures are computed by `oracle/seal_11l.py` from
  `oracle/models_11l.py` independently of the candidate;
  the Rust oracle was read, not executed, for this slice.

## Slice 11m coverage (appended after P11-3817)

45 checks appended (P11-3514..P11-3558); parcel 11 total
3558. This continues the MLow body with the synthesis core
of `smpl_synth.rs`.

| Area | Coverage |
|---|---|
| Synthesis core | C: FIR16 table, Laroia weights including tight gaps, decorrelation apply, NLSF stabilization ordered and violated, NLSF reconstruction on matrix and grid-16 paths including out-of-range symbols, NLSF2A, LPC synthesis with carried state, gain bit-cast across the range, floor, fractional LTP at integer and fractional lags, excitation gain apply, LTP fractional gain, and internal-frame sequences (unvoiced, voiced, silence) with final frame-synth state. Generated tables are explicit inputs. |

## Out, declared

LSF table generation/seeding, the rest of the MLow body
(CELP excitation/synthesis, pitch estimation, perceptual
model, LSF quantization, analysis front end) and bit-exact
MLow encode/decode of real frames.

## Divergences

- State is an explicit value returned with each frame;
  generated tables are explicit inputs, as with fcbgains
  in 11g. Float paths ride in f64 where the oracle uses
  f32, so sealed float checks carry a named 1e-9
  tolerance; the gain bit-cast is emulated at f32
  precision in the model.
- Fixtures are computed by `oracle/seal_11m.py` from
  `oracle/models_11m.py` independently of the candidate;
  the Rust oracle was read, not executed, for this slice.

## Slice 11n coverage (appended after P11-3817)

26 checks appended (P11-3559..P11-3584); parcel 11 total
3584. This continues the MLow body with `smpl_decode.rs`
and `smpl_pulse.rs` complete.

| Area | Coverage |
|---|---|
| LSF decode | C: pulse-count byte table edges, advance-state mirror with predictor resets, and LSF decode sequences across internal frames, configs and active/inactive gating, with final predictor state and decoder error flag. |
| Pulse decode | C: NB triangular prior and WB count CDF, split levels, run-length magnitudes, batched signs, two-subframe form, sparse pulse vectors, and split_3537 including the corrupt -1 branch. CDF tables are explicit inputs. |

## Out, declared

CDF table generation/seeding, the rest of the MLow body
(CELP excitation/synthesis, pitch estimation, perceptual
model, LSF quantization, analysis front end) and bit-exact
MLow encode/decode of real frames.

## Divergences

- State is an explicit value; CDF tables are explicit
  inputs, as with fcbgains in 11g. All checks are exact
  integer comparisons over the sealed range decoder.
- Fixtures are computed by `oracle/seal_11n.py` from
  `oracle/models_11n.py` independently of the candidate;
  the Rust oracle was read, not executed, for this slice.

## Slice 11o coverage (appended after P11-3817)

13 checks appended (P11-3585..P11-3597); parcel 11 total
3597. This continues the MLow body with `smpl_pitch.rs`
complete.

| Area | Coverage |
|---|---|
| Pitch decode | C: ACB/FCB gain indices HR and LR, primary lag absolute and delta forms across frame sequences, contour-map search, fine lag, fractional per-segment loop, per-subframe and per-block lag tables, and predictor state carry. Contour and gain tables are explicit inputs. |

## Out, declared

Pitch seed and contour window construction, CDF table
generation, the rest of the MLow body (CELP
excitation/synthesis, pitch estimation, perceptual model,
LSF quantization, analysis front end) and bit-exact MLow
encode/decode of real frames.

## Divergences

- The contour heap window is an explicit logical table
  value instead of absolute-address regions; all checks
  are exact integer comparisons over the sealed range
  decoder.
- Fixtures are computed by `oracle/seal_11o.py` from
  `oracle/models_11o.py` independently of the candidate;
  the Rust oracle was read, not executed, for this slice.

## Slice 11p coverage (appended after P11-3817)

15 checks appended (P11-3598..P11-3612); parcel 11 total
3612. This closes the seed construction declared out in
11o with `smpl_pitch_seed.rs` and `smpl_mem.rs` complete.

| Area | Coverage |
|---|---|
| Pitch seed build | C: blocksegs range-decode, per-track expansion, DCMF-to-CMF, full tables and FNV-1a checksum; the real seed seals against the oracle golden checksum, synthetic seeds cover the wide-index guard. Seed fields are explicit inputs. |
| Contour window | C: records, contour map, lag/frac/delta CDFs and bounds from the real seed. |
| Heap window | C: six regions at the fixed addresses, header pointers, record reads, CDF materialize and in-place bytes including boundary misses, zero-fill outside, delta-bounds padding. |

## Out, declared

Blob inflate/protobuf load, test-only JSON parsers, the
rest of the MLow body (CELP excitation/synthesis, pitch
estimation, perceptual model, LSF quantization/seeding,
CC tables, analysis front end) and bit-exact MLow
encode/decode of real frames.

## Divergences

- Seed fields are explicit inputs instead of an embedded
  blob load. A malformed seed saturates the track fill
  and index reads instead of panicking; the real seed
  never reaches those guards. All checks are exact.
- Fixtures are computed by `oracle/seal_11p.py` from
  `oracle/models_11p.py` independently of the candidate;
  the Rust oracle was read, not executed, for this slice.

## Slice 11q coverage (appended after P11-3817)

10 checks appended (P11-3613..P11-3622); parcel 11 total
3622. This closes the CC table generation declared out
in 11n/11o with `smpl_cc_tables.rs` complete.

| Area | Coverage |
|---|---|
| Fixed point | C: lin2log/log2lin/sigm_Q15/stirling/prob-split sweeps including saturation edges, PDF-to-CMF shapes. |
| CC build | C: nrgres/fcbg/acbgain/fcbgain CDFs, pulse-count, split and run-length generation, gain-reconstruction reads and every accessor; the real seed plus synthetic seeds. Seed fields and LR constants are explicit inputs. |

## Out, declared

Blob inflate/protobuf load, test-only JSON parser, the
rest of the MLow body (CELP excitation/synthesis, pitch
estimation, perceptual model, LSF quantization/seeding,
analysis front end) and bit-exact MLow encode/decode of
real frames.

## Divergences

- Seed fields and the LR constants are explicit inputs
  instead of an embedded blob load. Accessors return
  owned windows; out-of-range split totals return empty,
  as in the oracle. All checks are exact.
- Fixtures are computed by `oracle/seal_11q.py` from
  `oracle/models_11q.py` independently of the candidate;
  the Rust oracle was read, not executed, for this slice.

## Slice 11r coverage (appended after P11-3817)

7 checks appended (P11-3623..P11-3629); parcel 11 total
3629. This closes the LSF table generation declared out
in 11m with `smpl_lsf_seed.rs` complete.

| Area | Coverage |
|---|---|
| LSF seed build | C: stage-1 expansion spots, stage-2 walk consumption and rows, synth/grid16 assembly, decode tables; the real seed (including the oracle golden stage-2 row) plus a synthetic seed. Seed fields are explicit inputs. |
| Primitives | C: Laroia weights and CMF bit costs. |

## Out, declared

Blob inflate/protobuf load, test-only JSON parser, the
rest of the MLow body (CELP excitation/synthesis, pitch
estimation, perceptual model, LSF quantization, analysis
front end) and bit-exact MLow encode/decode of real
frames.

## Divergences

- Seed fields are explicit inputs instead of an embedded
  blob load. Float paths ride in f64 where the oracle
  uses f32, so sealed float checks carry a named 1e-9
  tolerance; integer tables are exact.
- Fixtures are computed by `oracle/seal_11r.py` from
  `oracle/models_11r.py` independently of the candidate;
  the Rust oracle was read, not executed, for this slice.

## Slice 11s coverage (appended after P11-3817)

9 checks appended (P11-3630..P11-3638); parcel 11 total
3638. This continues the MLow body with
`smpl_lsf_quant.rs` complete.

| Area | Coverage |
|---|---|
| LSF quantizer | C: VQ shortlist, RD beam with clamps and alt-refinement, conditional and non-conditional entry points over a synthetic codebook; quantized indices exact, qlsf within tolerance. |
| Primitives | C: top-K ties, spectral and Laroia weights, min-distance push-apart. |

## Out, declared

The rest of the MLow body (CELP excitation/synthesis,
pitch estimation, perceptual model, analysis front end)
and bit-exact MLow encode/decode of real frames.

## Divergences

- The codebook is an explicit input (built in 11r).
  Float paths ride in f64 where the oracle uses f32, so
  sealed float checks carry a named 1e-9 tolerance.
- Fixtures are computed by `oracle/seal_11s.py` from
  `oracle/models_11s.py` independently of the candidate;
  the Rust oracle was read, not executed, for this slice.

## Slice 11t coverage (appended after P11-3817)

11 checks appended (P11-3639..P11-3649); parcel 11 total
3649. This continues the MLow body with
`smpl_celpdec.rs` complete.

| Area | Coverage |
|---|---|
| CELP decoder synthesis | C: FCB gain tables, NLSF-to-LPC, repeated-factor LSF interpolation, ACB dequantize/synthesize with high-boost, pitch sharpening, integer and fractional LTP basis, AR(16) synthesis, voiced/unvoiced and low-rate two-subframe frames, and state carry across frames, reusing sealed gen-noise (11g) and HP postfilter (11k). |

## Out, declared

The rest of the MLow body (CELP excitation search, pitch
estimation, perceptual model, analysis front end,
decoder/encoder orchestration) and bit-exact MLow
encode/decode of real frames.

## Divergences

- ACB codebooks are explicit inputs. Float paths ride in
  f64 where the oracle uses f32, so sealed float checks
  carry a named 1e-9 tolerance; integer state is exact.
- Fixtures are computed by `oracle/seal_11t.py` from
  `oracle/models_11t.py` independently of the candidate;
## Slice 11u coverage (appended after P11-3817)

14 checks appended (P11-3650..P11-3663); parcel 11 total 3663.
This closes the pitch estimation declared out in earlier
slices with `smpl_pitch_enc.rs` complete.

| Area | Coverage |
|---|---|
| DSP helpers | C: HP filter, 2x downsample, argmax/top-K, cache slot, sumdeltas, symbol bit cost. |
| Energies | C: stage-1 E1 extended row, C/E2, E and C upsampling fast and core. |
| Lag coding | C: encode-lags bit cost and wire bytes, predictor-after, prev-lag bias, spectral harmonicity cache; synthetic tables and the real contour. |
| Estimator | C: unvoiced defaults, voiced search, prev-state threading, low-complexity/low-rate search, capture search weights; synthetic tables and the real pitch seed tables. |

## Out, declared

Blob inflate/protobuf load, test-only JSON parsers and
fixtures, the rest of the MLow body (CELP
excitation/synthesis, perceptual model, analysis front
end) and bit-exact MLow encode/decode of real frames.

## Divergences

- Pitch tables are explicit inputs instead of an embedded
  blob load. Float paths ride in f64 where the oracle uses
  f32, so float checks carry the named tolerance
  PITCH_ENC_TOL (1e-9); lag indices and wire bytes are
  exact. Tables must satisfy the ROM invariants the oracle
  indexing relies on (seglens summing to 8, block steps in
  -1..2); malformed tables are not saturated.
- Fixtures are computed by `oracle/seal_11u.py` from
  `oracle/models_11u.py` independently of the candidate;
  the Rust oracle was read, not executed, for this slice.
## Slice 11v coverage (appended after P11-3817)

14 checks appended (P11-3664..P11-3677); parcel 11 total 3677. This closes the
perceptual model declared out in earlier slices with
`smpl_perc.rs` complete.

| Area | Coverage |
|---|---|
| Leaf/LPC helpers | C: vector ops, sigmoid, MA2 monic/non-monic, Levinson ac2rc edges, rc2a. |
| FFT | C: smallest factor, arena length, twiddle plans, half-length real forward/backward at 576 and 512, full-length reference twin, length-1/2/3 edges. |
| Perceptual model | C: sin/cos windows, perc windowing long/short and 10/20 ms, masking smooth, stateful model zero/DC/signal at 20 ms and 10 ms, perc ac2a emphasis/length/reuse. |
| Bitrate controller | C: rate model pulses, FEC compensation branches, main/FEC/low-rate/DTX/BWE sequences, pulse budgets and importance with state carry. |

## Out, declared

The rest of the MLow body (CELP excitation search,
analysis front end, decoder/encoder orchestration) and
bit-exact MLow encode/decode of real frames.

## Divergences

- Float paths ride in f64 where the oracle uses f32, so
  float checks carry the named tolerance PERC_TOL (1e-9);
  pulse budgets and indices are exact. The FFT recursion
  returns fresh vectors where the oracle carves a reusable
  arena; the arena length is computed and carried.
- Fixtures are computed by `oracle/seal_11v.py` from
  `oracle/models_11v.py` independently of the candidate;
  the Rust oracle was read, not executed, for this slice.

## Slice 11w coverage (appended after P11-3817)

14 checks appended (P11-3818..P11-3831); parcel 11 total
3831. This continues the MLow body with tiers 0-2 of
`smpl_celp.rs`.

| Area | Coverage |
|---|---|
| Raw tables | C: ACB gain codebooks LR/HR Q14, ACB gain DCMFs, FCB voiced gain and delta DCMFs, LTP interpolation kernel, exact. |
| Leaf helpers | C: dot, energy, reverse, vector ops, q quotient, symmetric Toeplitz multiply, AR16, MA both branches, MA9, integer DCMF-to-CMF, CMF-to-bits, argmax and top-K with ties, NaN scan and index-zero repeat. |
| Entropy tables | C: ACB gain CMFs and inv-probabilities LR/HR, FCB voiced gain and delta CMFs and inv-probabilities, voiced/unvoiced gain magnitudes. |

## Out, declared

The FCB pulse search and `CelpEncoder` subframe analysis
(tiers 4+ of `smpl_celp.rs`), the analysis front end,
decoder/encoder orchestration, and bit-exact MLow
encode/decode of real frames.

## Divergences

- Tables build over explicit state instead of the oracle
  `OnceLock`. The identical LTP basis, pitch sharpening
  and ACB dequantize/synthesize sealed in 11t are reused
  instead of duplicated. Float paths ride in f64 where
  the oracle uses f32, so sealed float checks carry the
  named tolerance CELP_TOL (1e-9); integer CMFs, tables
  and indices are exact.
- Fixtures are computed by `oracle/seal_11w.py` from
  `oracle/models_11w.py` independently of the candidate;
  the Rust oracle was read, not executed, for this slice.

## Slice 11x coverage (appended after P11-3817)

14 checks appended (P11-3818..P11-3831); parcel 11 total
3831. This continues the MLow body with the CELP encoder
state and greedy FCB search of `smpl_celp.rs`.

| Area | Coverage |
|---|---|
| Encoder state | C: `Fcb`/`FcbState`/`AcbgParams`/`CelpSubframeOut` shapes, pooled subframe/greedy/search scratch shapes, search-scratch reset/swap/uniqueness. |
| Encoder new | C: buffer sizing, signature LCG exact, Hanning window, MA9 switch at perc 10, perceptual MA dispatch both branches. |
| Search helpers | C: abs/sign including zero, check-if-better threshold latch sequence, Phi column offset, non-zero range clamps. |
| Greedy FCB search | C: main/FEC rates, FEC cap, zero target zeroed vs prior values kept, first pulse with no budget, subframe 40/perc 10, threshold never clears. Pulse positions/signs/counts exact. |

## Out, declared

The delayed-decision beam search (`add_pulse`,
`smpl_fcb_search_deldec`), ACB/FCB gain quantization,
`encode_subframe`, the analysis front end,
decoder/encoder orchestration, and bit-exact MLow
encode/decode of real frames.

## Divergences

- State is explicit values; the greedy search takes the
  caller's prior wnrg/gain values in and returns the
  outcome, where the oracle mutates through references.
  Pulses are flat rate-major instead of nested arrays.
  Float paths ride in f64 where the oracle uses f32, so
  sealed float checks carry the named tolerance CELP_TOL
  (1e-9); pulse positions, signs, counts and signatures
  are exact.
- Fixtures are computed by `oracle/seal_11x.py` from
  `oracle/models_11x.py` independently of the candidate;
  the Rust oracle was read, not executed, for this slice.

## Slice 11y coverage (appended after P11-3817)

14 checks appended (P11-3818..P11-3831); parcel 11 total
3831. This continues the MLow body with the
delayed-decision FCB search (tier 4 of `smpl_celp.rs`).

| Area | Coverage |
|---|---|
| Beam search | C: plain and pitch-sharpened (lag 40/20, coef 0.9881), subframe 40/perc 10 plain and sharpened, survivor counts 1/4/8. |
| Budgets and rates | C: single/two pulse budgets, FEC budget zero, zero target, threshold never clears, sharpening disabled by invalid lag. |
| Threshold latch | C: `check_if_better_deldec` and candidate variant, win/lose threshold sequence and best-state copy. |
| Packing | C: signed pulses exact, including the best-candidate slot written when a rate reports no pulses. |

## Out, declared

ACB/FCB gain quantization (tier 5), `encode_subframe`,
the analysis front end, decoder/encoder orchestration,
and bit-exact MLow encode/decode of real frames.

## Divergences

- The search scratch lives inside the explicit encoder
  state instead of a separate pooled argument; the
  outcome is returned as a value. Float paths ride in
  f64 where the oracle uses f32, so sealed float checks
  carry the named tolerance CELP_TOL (1e-9); pulse
  positions, signs, counts and signatures are exact.
- Fixtures are computed by `oracle/seal_11y.py` from
  `oracle/models_11y.py` independently of the candidate;
  the Rust oracle was read, not executed, for this slice.

## Slice 11z coverage (appended after P11-3817)

14 checks appended (P11-3818..P11-3831); parcel 11 total
3831. This continues the MLow body with gain
quantization (tiers 5 and 7 of `smpl_celp.rs`).

| Area | Coverage |
|---|---|
| Leaf forms | C: wnrg2/wnrg3 quadratic forms, unvoiced gain quantize clamp/round sweep, FCB synthesize with repeated positions. |
| ACB gain | C: HR/LR codebooks, previous-index transition row, subframe 40/perc 10; phi_acb, d_acb_lpc, basis-Phi and d_ltp spots. |
| Voiced gains | C: HR/LR, delta inv-probabilities from previous FCB index, small/large search gains, FEC rate slot. |
| Survivors | C: distribution spreads and caps, max-pulses 0/1, total below/above capacity. |

## Out, declared

`encode_subframe` (tier 6), the analysis front end,
decoder/encoder orchestration, and bit-exact MLow
encode/decode of real frames.

## Divergences

- Tables are explicit inputs instead of the oracle
  `OnceLock`; outcomes return as values where the oracle
  mutates through references. Float paths ride in f64
  where the oracle uses f32, so sealed float checks carry
  the named tolerance CELP_TOL (1e-9); indices and
  survivor counts are exact.
- Fixtures are computed by `oracle/seal_11z.py` from
  `oracle/models_11z.py` independently of the candidate;
  the Rust oracle was read, not executed, for this slice.

## Slice 11aa coverage (appended after P11-3817)

14 checks appended (P11-3818..P11-3831); parcel 11 total
3831. This completes `smpl_celp.rs` with tier 6,
`encode_subframe`.

| Area | Coverage |
|---|---|
| Voiced path | C: seeded ACB/ZIR state, deldec and greedy dispatch, low-rate pitch sharpening, fractional and short lags. |
| Unvoiced path | C: HR/LR unvoiced gain quantize, previous indices cleared. |
| State paths | C: ignore-zir branch, second call with carried state, packet-boundary previous-index reset, ACB/ZIR state spots after the call. |
| Budgets | C: zero budget, FEC zero, subframe 40/perc 10, low importance threshold. |

## Out, declared

The analysis front end (`analysis.rs`), decoder/encoder
orchestration (`decoder.rs`, `encode.rs`,
`smpl_decode.rs`), the tables blob load, and bit-exact
MLow encode/decode of real frames.

## Divergences

- Tables are explicit inputs instead of the oracle
  `OnceLock`; the encoder state mutates through the
  explicit `mut` parameter and pooled scratch buffers
  are returned to the state as in the oracle. Float
  paths ride in f64 where the oracle uses f32, so sealed
  float checks carry the named tolerance CELP_TOL
  (1e-9); pulse positions, signs, counts and indices
  are exact.
- Fixtures are computed by `oracle/seal_11aa.py` from
  `oracle/models_11aa.py` independently of the candidate;
  the Rust oracle was read, not executed, for this slice.

## Slice 11ab coverage (appended after P11-3817)

14 checks appended (P11-3818..P11-3831); parcel 11 total
3831. This completes `smpl_lpc.rs` with its analysis
front end.

| Area | Coverage |
|---|---|
| Windows | C: sin/cos generation, long/short trailing taper with zeroed tail. |
| DCT | C: running-fmod cosine rows, table spots, brute_dct autocorrelation. |
| Analyze | C: long/short/quiet/loud buffers; post-BWE A, F2 spots, A2NLSF of the result. |
| Interpol/stabilize | C: idx 0 reset and idx 1 with previous LSF, stabilize unstable and passthrough. |

## Out, declared

`analysis.rs` itself, decoder/encoder orchestration, the
tables blob load, and bit-exact MLow encode/decode of
real frames.

## Divergences

- DCT tables build over explicit state instead of the
  oracle `OnceLock`; FFT scratch is an explicit `mut`
  input. Float paths ride in f64 where the oracle uses
  f32, so sealed float checks carry the named tolerance
  LPC_TOL (1e-9); the Q15 NLSF is exact.
- Fixtures are computed by `oracle/seal_11ab.py` from
  `oracle/models_11ab.py` independently of the candidate;
  the Rust oracle was read, not executed, for this slice.

## Slice 11ac coverage (appended after P11-3817)

14 checks appended (P11-3818..P11-3831); parcel 11 total
3831. Analysis tier 1: shapes and leaf helpers.

| Area | Coverage |
|---|---|
| Pulse params | C: fixture, empty, sign batches over 15 bits, magnitude runs. |
| Autocorr/residual | C: order-16 autocorr, residual subframe. |
| Rate gains/silent | C: zero/small/unit targets over synthetic CC table, silent candidate lens variants. |
| Interpol search/perc | C: active and inactive voice, UV/V weighting responses. |

## Out, declared

Frame context/subframe runner, voiced/unvoiced
candidates, analyze internal/frame, orchestration, blob
load, bit-exact real frames.

## Divergences

- CC/synth tables are explicit inputs. Float paths ride
  in f64 where the oracle uses f32, so sealed float
  checks carry the named tolerance ANALYSIS_TOL (1e-9);
  counts, runs, symbols and indices are exact.
- Fixtures are computed by `oracle/seal_11ac.py` from
  `oracle/models_11ac.py` independently of the candidate;
  the Rust oracle was read, not executed, for this slice.

## Slice 11ad coverage (appended after P11-3817)

14 checks appended (P11-3818..P11-3831); parcel 11 total
3831. Analysis tier 2: frame context.

| Area | Coverage |
|---|---|
| Perc corrs/ltp buf | C: intf 0 and last-frame, with/without pitch history. |
| Run CELP | C: unvoiced, voiced lags, quiet residual. |
| Decision/replay | C: lag contour, clamp at 320, predictor replay. |
| Quantize/commit | C: plain UV and conditional voiced quantization, silent and voiced commit. |

## Out, declared

Voiced/unvoiced candidates, analyze internal/frame,
orchestration, blob load, bit-exact real frames.

## Divergences

- Table bundles (synth selection, LSF codebook, CC,
  CELP, pitch seed) are explicit inputs. Float paths
  ride in f64 where the oracle uses f32, so sealed
  float checks carry the named tolerance ANALYSIS_TOL
  (1e-9); indices, counts and symbols are exact.
- Fixtures are computed by `oracle/seal_11ad.py` from
  `oracle/models_11ad.py` independently of the candidate;
## Slice 11tb coverage (appended after P11-3817)

14 checks appended (P11-3818..P11-3831); parcel 11 total
3831. Tables blob load: zlib inflate under the 4 MiB cap
plus the tables.proto wire decoders.

| Area | Coverage |
|---|---|
| LSF seed | C: bytes fields, packed/single uint32, packed/single float incl. subnormal and max f32. |
| Pitch/CC seed | C: bytes fields, gain_recon_base, packed/single sint32 zigzag extremes. |
| Heap window | C: regions with base/data, four table-base pointers, empty region. |
| Wire rules | C: unknown-field skip (wire 0/1/2/5), repeated bytes last-wins, packed append, empty defaults. |
| Rejection | C: truncated varint/length/64-bit, field 0, group wire, wrong wire, packed float remainder, varint overflow. |
| Zlib | C: level-9 blob load roundtrip; corrupt, truncated, trailing garbage and over-cap rejection. |

## Out, declared

The embedded `.bin` payloads (callers pass compressed
bytes), the JSON-dump generator, `analysis.rs` frame
context onward, decoder/encoder orchestration, and
bit-exact MLow encode/decode of real frames.

## Divergences

- Load failures are a typed `SmplBlobError` fails effect
  instead of the oracle `expect` panic; the cap, wire
  acceptance and last-wins/append rules mirror the
  generated decoder. Packed f32 widens to f64 exactly.
- Fixtures are computed by `oracle/seal_11tb.py` from
  `oracle/models_11tb.py` independently of the candidate;
  the Rust oracle was read, not executed, for this slice.

## Slice 11ae coverage (appended after P11-3817)

14 checks appended (P11-3818..P11-3831); parcel 11 total
3831. Analysis tier 3: candidates.

| Area | Coverage |
|---|---|
| Unvoiced | C: normal/quiet/loud/silent, prev conditional, inactive voice, intf 2. |
| Voiced | C: contour/flat/long/short lags, quiet/loud, prev conditional. |

## Out, declared

Analyze internal/frame, orchestration, blob load,
bit-exact real frames.

## Divergences

- Table bundles are explicit inputs; silent candidate
  synth lengths come from the synth table. Float paths
  ride in f64 where the oracle uses f32; sealed checks
  here are exact indices, counts and symbols.
- Fixtures are computed by `oracle/seal_11ae.py` from
  `oracle/models_11ae.py` independently of the candidate;
  the Rust oracle was read, not executed, for this slice.

## Slice 11af coverage (appended after P11-3817)

14 checks appended (P11-3818..P11-3831); parcel 11 total
3831. This completes `analysis.rs` production code.

| Area | Coverage |
|---|---|
| Frame | C: normal/quiet/loud/silent/tiny/mid/negative PCM. |
| Carry | C: second/third frame, decay/grow, silent transitions, alternating sign. |

## Out, declared

Decoder/encoder orchestration beyond analysis, blob
load, bit-exact real frames.

## Divergences

- Table bundles are explicit inputs. Float paths ride
  in f64 where the oracle uses f32; sealed checks here
  are exact indices, counts and symbols.
- Fixtures are computed by `oracle/seal_11af.py` from
  `oracle/models_11af.py` independently of the candidate;
  the Rust oracle was read, not executed, for this slice.

## Slice 11ag coverage (appended after P11-3831)

14 checks appended (P11-3832..P11-3845); parcel 11 total
3845. Encoder entropy and shell (`encode.rs`).

| Area | Coverage |
|---|---|
| Encode | C: normal/quiet/loud/silent/mid/negative/tiny, second/third frame, silent transition. |
| Shell | C: i16 entry, frame-length error, reset. |

## Out, declared

Decoder orchestration, LR pitch heap window, bit-exact
real frames.

## Divergences

- Table bundles are explicit inputs; sealed bytes are
  exact against the independent model.
- Fixtures are computed by `oracle/seal_11ag.py` from
  `oracle/models_11ag.py` independently of the candidate;
  the Rust oracle was read, not executed, for this slice.

## Slice 11ah

14 checks appended (P11-3846..P11-3859); parcel 11 total
3859. Decoder orchestration (`decoder.rs`).

| Area | Coverage |
|---|---|
| Routing | C: empty, SID, std-opus, sample-rate off point, RED, multiframe. |
| Active | C: endpoint concealed, decoded padded frames. |

## Out, declared

LR pitch heap window, bit-exact real frames.

## Divergences

- Table bundles are explicit inputs; routing and counts
  are exact, samples ride in f64.
- Fixtures are computed by `oracle/seal_11ah.py` from
  `oracle/models_11ah.py` independently of the candidate;
  the Rust oracle was read, not executed, for this slice.

## Slice 11ai

14 checks appended (P11-3860..P11-3873); parcel 11 total
3873. LR pitch heap-window encode.

| Area | Coverage |
|---|---|
| LR pitch | C: gain/filter CDF rows and weights through the heap window, lag wire, predictor state. |

## Out, declared

Bit-exact real frames.

## Divergences

- Heap window is an explicit input at oracle addresses;
  sealed bytes are exact against the independent model.
- Fixtures are computed by `oracle/seal_11ai.py` from
  `oracle/models_11ai.py` independently of the candidate;
  the Rust oracle was read, not executed, for this slice.

## Slice 11aj

14 checks appended (P11-3874..P11-3887); parcel 11 total
3887. Synth selection over the full LSF-seed build.

| Area | Coverage |
|---|---|
| Select | C: uv/v, cfg0/cfg1, grid0/3/15/16, out-of-range. |
| Reconstruct | C: uv/v, cfg1, grid16 through the selector. |
| Wrap | C: selected view replicates across selections. |

## Out, declared

Embedded table payloads, bit-exact real frames.

## Divergences

- Bundles carry the full synth build and select per
  internal frame; synthetic fixtures replicate one view.
- Fixtures are computed by `oracle/seal_11aj.py` from
  `oracle/models_11aj.py` independently of the candidate;
  the Rust oracle was read, not executed, for this slice.

## Slice 11ak

14 checks appended (P11-3888..P11-3901); parcel 11 total
3901. Embedded seed payloads and real-table assembly.

| Area | Coverage |
|---|---|
| Blobs | C: lsf/pitch/cc length and FNV-1a digest. |
| Assembly | C: LSF/CC/pitch/mem dims, encode/decode bundles. |

## Out, declared

Bit-exact real frames, live-call proof.

## Divergences

- Payloads are embedded verbatim; loaders build fresh
  tables per call instead of the oracle OnceLock cache.
- Fixtures are computed by `oracle/seal_11ak.py` from
  `oracle/models_11ak.py` independently of the candidate;
  the Rust oracle was read, not executed, for this slice.

## Slice 11al

14 checks appended (P11-3902..P11-3915); parcel 11 total
3915. Real captured frames over the embedded tables.

| Area | Coverage |
|---|---|
| Params | C: 6 captured frames, exact LSF/pitch indices. |
| Decode | C: captured frames, 960 samples, decoded report. |
| Roundtrip | C: real-table tone/quiet encode to decode. |

## Out, declared

Sample-exact PCM against the reference decode, live-call
proof. Silence encode exceeds the 30 s case budget and
stays a named performance gap.

## Divergences

- Fixtures are computed by `oracle/seal_11al.py` from
  `oracle/models_11al.py` independently of the candidate;
  the Rust oracle was read, not executed, for this slice.

## Slice 11am

14 checks appended (P11-3916..P11-3929); parcel 11 total
3929. Cached-table codec shells.

| Area | Coverage |
|---|---|
| Shells | C: construct, reset, tone/quiet encode. |
| Decode | C: captured frames through the decoder shell. |
| Roundtrip | C: shell tone encode to shell decode. |

## Out, declared

Sample-exact PCM against the reference decode, live-call
proof. Silence sequence is candidate-test proof; sealed
cases keep the 30 s budget under parallel load.

## Divergences

- Shells clone the bundle per frame under Blood value
  semantics instead of the oracle OnceLock reference.
- Fixtures are computed by `oracle/seal_11am.py` from
  `oracle/models_11am.py` independently of the candidate;
  the Rust oracle was read, not executed, for this slice.

## Slice 11an

14 checks appended (P11-3930..P11-3943); parcel 11 total
3943. PCM quality against the reference decode.

| Area | Coverage |
|---|---|
| Quality | C: captured frame corr > 0.55, RMS band. |
| Metrics | C: RMS/corr identity, negation, lag, zeros. |

## Out, declared

Sample-exact PCM, live-call proof. The oracle harness
itself is correlation-based over the full capture; this
slice seals the first reference segment.

## Divergences

- Fixtures are computed by `oracle/seal_11an.py` from
  `oracle/models_11an.py` independently of the candidate;
  the Rust oracle was read, not executed, for this slice.

## Slice 11ao

14 checks appended (P11-3944..P11-3957); parcel 11 total
3957. Diagnostic parameter decode over the capture.

| Area | Coverage |
|---|---|
| Diag | C: 97 active packets, 1164 subframe records. |
| Match | C: 144 dump records exact under oracle rules. |
| Skips | C: empty, inactive, SID and std-Opus packets. |

## Out, declared

Sample-exact PCM, live-call proof. Packet 66 of the
reference dump is inactive, so the diagnostic skips it
and 144 of 156 dump records match, as in the oracle.

## Divergences

- Fixtures are computed by `oracle/seal_11ao.py` from
  `oracle/models_11ao.py` independently of the candidate;
  the Rust oracle was read, not executed, for this slice.

## Slice 11ap

14 checks appended (P11-3958..P11-3971); parcel 11 total
3971. Wire parameters against the shipped-wasm records.

| Area | Coverage |
|---|---|
| Wire | C: 330 internal frames, LSF/pulses exact. |
| Gains | C: ACB/energy/FCB exact under oracle rules. |
| Entropy | C: full range-decoder state exact per frame. |

## Out, declared

Sample-exact PCM, live-call proof. Branch fields match
only on their branch, as in the oracle: energy on
unvoiced frames, ACB/lags/contour on voiced frames,
FCB where pulses exist.

## Divergences

- Fixtures are computed by `oracle/seal_11ap.py` from
  `oracle/models_11ap.py` independently of the candidate;
  the Rust oracle was read, not executed, for this slice.

## Slice 11aq

14 checks appended (P11-3972..P11-3985); parcel 11 total
3985. Full-capture decode quality as one sequence.

| Area | Coverage |
|---|---|
| Sequence | C: 110 packets, 105600 samples exact. |
| Quality | C: RMS/gap/band ratios in oracle bands. |
| Envelope | C: per-packet RMS corr > 0.8, quiet packet. |

## Out, declared

Sample-exact PCM, live-call proof. Full-capture
correlation stays with the first-segment check of
slice 11an; this slice seals envelope and bands.

## Divergences

- Fixtures are computed by `oracle/seal_11aq.py` from
  `oracle/models_11aq.py` independently of the candidate;
  the Rust oracle was read, not executed, for this slice.

## Slice 11ar

14 checks appended (P11-3986..P11-3999); parcel 11 total
3999. Shipped-engine streams as decoder sequences.

| Area | Coverage |
|---|---|
| Low-rate | C: corr > 0.999, level 0.97..1.03. |
| 120 ms | C: corr > 0.95, level 0.97..1.03. |
| Switch | C: whole + both windows corr > 0.999. |

## Out, declared

Sample-exact PCM, live-call proof.

## Divergences

- Fixtures are computed by `oracle/seal_11ar.py` from
  `oracle/models_11ar.py` independently of the candidate;
  the Rust oracle was read, not executed, for this slice.

## Slice 11as

14 checks appended (P11-4000..P11-4013); parcel 11 total
4013. Per-sample PCM diff budget in s16 LSB.

| Area | Coverage |
|---|---|
| Low-rate | C: max < 4000, mean < 60, rms < 95 LSB. |
| 120 ms | C: max < 220, mean < 55, rms < 66 LSB. |
| Switch | C: max < 1200, mean < 40, rms < 64 LSB. |
| Exact | C: exact fraction > 0.01..0.08 by stream. |

## Out, declared

Sample-exact PCM, live-call proof. Measured mean error
is tens of LSB and the exact-sample fraction is under a
tenth: correlation above 0.999 does not imply sample
closeness, and this slice seals that budget instead of
claiming exactness.

## Divergences

- Fixtures are computed by `oracle/seal_11as.py` from
  `oracle/models_11as.py` independently of the candidate;
  the Rust oracle was read, not executed, for this slice.

## Slice 11at

14 checks appended (P11-4014..P11-4027); parcel 11 total
4027. Transport loopback interop over real UDP sockets.

| Area | Coverage |
|---|---|
| DTLS | C: handshake pumped over socket pair, 6 flights. |
| App data | C: protect/unprotect both ways over UDP. |
| ICE/TURN | C: binding + channel-data echo and parse. |
| SCTP | C: packet echo, checksum and parse. |

## Out, declared

External-peer interop (rtc-dtls, browser, live TURN/STUN
server or relay), live-call proof. A host that refuses
UDP bind reports blocked (slice 11d precedent); CI
executes the real socket path.

## Divergences

- Fixtures are computed by `oracle/seal_11at.py` from
  `oracle/models_11at.py` independently of the candidate;
  the Rust oracle was read, not executed, for this slice.

## Slice 11au

14 checks appended (P11-4028..P11-4041); parcel 11 total
4041. PCM diff budget after the low-rate pitch-sharpening
coefficient correction (0.9881 to the shipped-measured
0.945) and f32 state rounding, tighter than 11as.

| Area | Coverage |
|---|---|
| Low-rate | C: max < 3900, mean < 36, rms < 68 LSB. |
| 120 ms | C: max < 220, mean < 53, rms < 65 LSB. |
| Switch | C: max < 1200, mean < 31, rms < 48 LSB. |
| Exact | C: exact fraction > 0.01..0.08 by stream. |
| Switch low | C: low segment mean < 32 LSB. |

## Out, declared

Sample-exact PCM, live-call proof. Measured mean error
is 32.9 LSB low-rate, 48.1 LSB at 120 ms and 27.6 LSB
on rate-switch; f32 state rounding alone moved 57 of
105600 low-rate samples, so the remaining budget is
excitation fine structure, not float width.

## Divergences

- Fixtures are computed by `oracle/seal_11au.py` from
  `oracle/models_11au.py` independently of the candidate;
  the Rust oracle was read, not executed, for this slice.
- The pitch-sharpening coefficient diverges from the
  oracle pin (0.945 against its 0.9881) on shipped-engine
  reference evidence recorded in `docs/DECISIONS.md`.

## Slice 11av

14 checks appended (P11-4042..P11-4055); parcel 11 total
4055. External DTLS peer interop against OpenSSL.

| Area | Coverage |
|---|---|
| DTLS client | C: handshake + app data vs OpenSSL s_server, with and without CertificateRequest. |
| DTLS server | C: handshake + app data vs OpenSSL s_client, with and without a client certificate. |
| Flights | C: split over datagrams, fragmented Certificate reassembled, size cap, alert completion. |
| STUN/SCTP | C: RFC 5769 sample request/response, CRC-32c check value. |

## Out, declared

Browser/rtc-dtls interop, live TURN/STUN server or relay,
SCTP against an external stack, live-call proof. OpenSSL
is a test oracle only, never a repo dependency; the
sealed runner fails if it is absent rather than skipping.
The renegotiation_info extension now carries the empty
initial-handshake shape an external peer requires, and
record unprotect AAD is epoch||sequence rather than the
explicit nonce.

## Divergences

- Fixtures are computed by `oracle/seal_11av.py` from
  `oracle/models_11av.py` independently of the candidate;
  the Rust oracle was read, not executed, for this slice.
- Slice 11h flight fixtures were resealed in 11av: the
  renegotiation_info body they pinned (`01 00`) is not a
  shape an external peer accepts; the empty initial
  shape (`00`) changes hello lengths and Finished bytes.
  Check ids, kinds and counts are unchanged.

## Slice 11aw

16 checks appended (P11-4056..P11-4071); parcel 11 total
4071. Live TURN/STUN relay against an independent server.

| Area | Coverage |
|---|---|
| STUN | C: Binding against the live server, XOR-MAPPED-ADDRESS, bad FINGERPRINT rejected. |
| Allocate | C: 401 long-term challenge, wrong password refused, 438 stale-nonce retry, server lifetime cap, bad MESSAGE-INTEGRITY rejected. |
| Relay | C: CreatePermission, Send/Data indication echo, ChannelBind and ChannelData echo, 4000-byte payload both ways, bad channel number refused locally. |
| Consent/expiry | C: peer data before permission dropped by the server, Refresh, Refresh(0) delete then 437, one-second grant expiring then Refresh 437. |

## Out, declared

SCTP against an external stack, browser/rtc-dtls interop,
PCM sample-exactness, Opus foreign codec and live-call
proof. The TURN server is a test oracle only
(`oracle/turn_server_11aw.py`, Python stdlib, RFC-derived),
never a repo dependency; the sealed runner fails if it
cannot start rather than skipping.

## Divergences

- Fixtures are computed by `oracle/seal_11aw.py` from
  `oracle/models_11aw.py` independently of the candidate;
  the Rust oracle was read, not executed, for this slice.

## Slice 11ax

14 checks appended (P11-4072..P11-4085); parcel 11 total
4085. PCM diff budget after the decoder HP postfilter
lag arithmetic mean (oracle energy-weighted mean
measured worse on every stream) and the low-rate
voiced excitation tilt 0.86/0.14, tighter than 11au.
A measured high-rate sharpening tilt is not adopted:
it breaks the sealed 11ah exact decode totals.

| Area | Coverage |
|---|---|
| Low-rate | C: max < 3800, mean < 34, rms < 64 LSB. |
| 120 ms | C: max < 210, mean < 49, rms < 61 LSB. |
| Switch | C: max < 1150, mean < 29, rms < 45 LSB. |
| Exact | C: exact fraction > 0.0102..0.084 by stream. |
| Switch low | C: low segment mean < 30 LSB. |

## Out, declared

Sample-exact PCM, live-call proof. Measured mean error
is 32.2 LSB low-rate, 47.5 LSB at 120 ms and 27.2 LSB
on rate-switch, exact under 9%, max 3678 LSB from the
unvoiced-onset first subframe. Sensitivity audit: f32
rounding inside recursive synthesis moves no s16
sample; scalar ACB/FCB/noise gains, high-boost,
harmonic strength/feedback, pitch sharpening, lag
offset and LPC bandwidth all sit at sharp optima, so
the remaining budget is excitation fine structure, not
float width or scalar tuning.

## Divergences

- Fixtures are computed by `oracle/seal_11ax.py` from
  `oracle/models_11ax.py` independently of the candidate;
  the Rust oracle was read, not executed, for this slice.
- The decoder HP lag mean and excitation tilt diverge
  from the oracle pin on shipped-engine reference
  evidence recorded in `docs/DECISIONS.md`; the shared
  synthesis path keeps the oracle coefficients.

## Slice 11ay

21 checks appended (P11-4086..P11-4106); parcel 11 total
4106. Live SCTP association against an independent stack.

| Area | Coverage |
|---|---|
| Handshake | C: INIT tag 0 with supported extensions, INIT-ACK CRC/tag/port/stream negotiation (8 of 16), 36-byte HMAC state cookie echoed verbatim, COOKIE-ACK, Established; tampered cookie refused with ABORT, bad-CRC INIT-ACK rejected and recovered. |
| Data | C: DATA/SACK echo exact with cumulative SACKs, DCEP open/ack, string and empty PPIs, pipelined ordered, multiple streams, unordered, 8000-byte message fragmented and reassembled both ways. |
| Reliability | C: dropped INIT, COOKIE-ECHO and DATA retransmitted on RTO; duplicate echo deduped with duplicate-TSN SACK; reordered echo gap-SACKed and delivered in stream order; FORWARD-TSN skips a permanently dropped DATA. |
| Teardown | C: HEARTBEAT-ACK exact information, graceful shutdown by client and by server, wrong verification tag answered with ABORT T bit and reflected tag. |

## Out, declared

usrsctp/kernel/browser SCTP interop (kernel SCTP is not
supported in this environment or on CI, and no usrsctp is
reachable), SCTP over the live DTLS association in one
flow, multihoming, live congestion-window behavior
(modeled in 11i), RECONFIG stream reset, PCM
sample-exactness, Opus foreign codec and live-call proof.
The external peer is an independent SCTP stack written
from RFC 4960/8831/8832 (`oracle/sctp_server_11ay.py`,
Python stdlib), a test oracle only, never a repo
dependency; the sealed runner fails if it cannot start
rather than skipping, and asserts oracle-side stats so
checks cannot pass on candidate claims alone.

## Divergences

- Fixtures are computed by `oracle/seal_11ay.py` from
  `oracle/models_11ay.py` independently of the candidate;
  the Rust oracle was read, not executed, for this slice.
- The association rides plain connected UDP, the
  encapsulation the oracle's data-channel payload uses
  inside DTLS; the DTLS layer itself was proven against
  OpenSSL in 11av and is not re-proven here.
