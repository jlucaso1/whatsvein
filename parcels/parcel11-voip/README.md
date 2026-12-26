# parcel11-voip

VoIP pure media core, slice 11a: relay demux, audio format and
MLOW/Opus packet-header translation, inbound codec probe, E2E
SRTP/SRTCP crypto, video FEC send and receive, and group audio
mixing. Behaviour follows the sealed parcel 11 contract
(`contract/sealed/parcel11/PUBLIC_SPEC.md`); divergences from the
Rust oracle, including its asymmetries, are bugs here.

Std and official Blood packages only. No third-party dependencies.
DTLS/SCTP/ICE, sockets, Opus/MLow encode and decode, driver/engine
orchestration (slice 11b), and the client VoIP facade (slice 11c)
stay out.

## Files

- `demux.blood` - STUN/RTP/RTCP classification, group-forwarding
  envelope unwrap, RTP header length.
- `audio.blood` - audio format table and decisions, MLOW escape,
  Opus packetize/depacketize, audio config.
- `opus_packet.blood` - strict Opus packet shape read (support).
- `codec_probe.blood` - promote-once inbound codec probe.
- `e2e_srtp.blood` - HKDF/AES-CM key derivation, AES-128-CTR crypt,
  SRTCP protect/unprotect, WARP MI tag, ROC trackers; local AES-128
  and SHA-1/HMAC-SHA1, HKDF from `std.crypto`.
- `fec.blood` - FlexFEC header codec, XOR parity encode, one-packet
  recovery, interleaving sender grouping.
- `fec_receive.blood` - inbound hold behind gaps, repair rebuild,
  pending repairs, expiry, statistics.
- `group_audio.blood` - participant PCM mixer and 10 ms to 60 ms
  framer.

```bash
blood check
blood test
```

VoIP pure core, slice 11b: call lifecycle, offer, accept,
reject and end decisions, ring and stale-offer outcomes,
registry, event taxonomy and queue, engine control state,
driver send-queue and pacing decisions, subsystem state, and
service effects with memory layers. Behaviour follows the
sealed parcel 11 contract
(`contract/sealed/parcel11/PUBLIC_SPEC.md`); divergences from
the Rust oracle, including its asymmetries, are bugs here.
Media crypto and FEC are slice 11a, transport is out, and the
facade client is slice 11c.
Std only. No dependencies.
- `session.blood` - direction, phase transitions, session
  record, call-action taxonomy, video-state wire values,
  stale-offer and terminate decisions.
- `events.blood` - call-event taxonomy, heap accounting,
  bounded single-reader queue, retry decisions.
- `registry.blood` - active-call registry, generations,
  accept and reject, dismiss and terminate targets, removal.
- `registry_ringing.blood` - ringing-offer admission bounds,
  tokens, terminal-pending settle.
- `state.blood` - subsystem collections, transport-provider
  precedence, connection cleanup.
- `engine_setup.blood` - constants, transaction ids, setup
  and config validation, input and output taxonomies, playout.
- `engine.blood` - allocate, keepalive, readiness, timeout,
  video gate and peer-keyframe state machines.
- `driver.blood` - send queue, shedding, pop priority, pacer,
  keyframe announcement.
- `effects.blood` - transaction-id and media-backend service
  effects with memory layers.
- `parcel11_tests.blood` - candidate tests.

VoIP facade and group control, slice 11c: call builders and
start preflight, negotiated audio and capability decisions,
handle guards, group roster/epoch state, video negotiation,
pending initial controls, group mailbox, waiting-room and
screen-share control decisions, and a call-host service effect.
Transport, codecs, Signal crypto and stanza building stay out.
- `facade.blood` - CallError, builders, preflight, audio plan,
  capability blobs, answer plan, epoch claim.
- `facade_handle.blood` - termination, reject/timeout guards,
  mute, reaction, invite capacity/target, video stanza shape.
- `group_roster.blood` - JID helpers, roster models, validation.
- `group_state.blood` - snapshot admission, rekey, waiting room.
- `video_negotiation.blood` - video states, epochs, retention.
- `pending_control.blood` - pending buffer, group mailbox.
- `group_control.blood` - group control guards, heartbeat,
  ACK race, CallHost effect with memory layer.

VoIP transport, slice 11d: STUN relay framing and allocate
builders, ICE candidate/pair/checklist and binding models
with oracle credential derivation, DTLS 1.2 record/alert/
handshake wire with PRF key schedule and AES-128-GCM record
protection, SCTP chunk/association/stream models, the relay
transport seam with native stack and driver decisions, and
a datagram service effect with memory and live UDP layers.
The oracle delegates DTLS/SCTP to `rtc-*` crates and has no
ICE agent; those parts are support models named as such in
the sealed coverage. No real DTLS handshake, SCTP congestion
control, ICE gathering or live relay proof is claimed.
Std only. No dependencies.
- `stun.blood` - RFC 5389 wire, MI/fingerprint, allocate
  builders, subscription attrs, parsers, consent answer.
- `ice.blood` - candidates, pairs, checklist, role conflict,
  binding with ICE attrs, consent timing, credentials.
- `dtls.blood` - record/alert/handshake wire, suites, PRF,
  key material, GCM record protection, replay window.
- `sctp.blood` - CRC-32c, packet/chunk wire, INIT/DATA/SACK
  and friends, association transitions, TSN arithmetic.
- `sctp_stream.blood` - channel reliability mapping, stream
  state, fragmentation and capped reassembly, config.
- `transport.blood` - seam taxonomies, dial race, RelayStack
  and driver decisions, tally, error messages.
- `datagram.blood` - datagram service effect, memory layer,
  live UDP helpers and loopback exchange.

VoIP codec core, slice 11e: MLow TOC, SplitRed/multiframe
framing, the complete Opus/CELT range coder, MLow
decoder/encoder state decisions, VAD hangover, and the
foreign-Opus configuration seam as a service effect. The MLow
analysis/synthesis body and libopus stay out; the sealed
coverage names the remaining oracle lines.
- `mlow_toc.blood` - smpl TOC parse, frame routing decision.
- `mlow_framing.blood` - SplitRed depack, multiframe split.
- `range_decoder.blood` / `range_encoder.blood` - ec_dec/ec_enc.
- `mlow_codec.blood` - decoder state, concealment, VAD hangover,
  encoder validation and TOC selection.
- `opus_foreign.blood` - libopus setup the oracle requests,
  error mapping, foreign codec effect with memory layer.

VoIP codec body, slice 11f: MLow fixed-point A2NLSF, LPC
stability and LSF interpolation, gains arithmetic, and frame
parameter shapes. The rest of the MLow body stays out; the
sealed coverage names it.
- `mlow_lpc.blood` - silk_A2NLSF, cos table, stability, interpol.
- `mlow_gains.blood` - gain_q reconstruction, nrgres bucket/clamp.
- `mlow_params.blood` - frame parameter shapes and defaults.

VoIP codec body, slice 11g: MLow residual-energy
quantizer, voiced/unvoiced classifier, and the complete
CELP noise generator. The rest of the MLow body stays
out; the sealed coverage names it.
- `mlow_nrgres.blood` - shape codebook, quantizer, dbq.
- `mlow_signal.blood` - harmonicity, signal mode, VUV state.
- `mlow_gennoise.blood` - RAND, envelopes, filters, DCT,
  celp_gen_noise over explicit generator state.

VoIP transport, slice 11h: P-256 ECDHE/ECDSA,
self-signed certificate, and the full DTLS 1.2 handshake
between two endpoints. External-peer interop stays out;
the sealed coverage names it.
- `p256.blood` - Jacobian arithmetic, ECDHE, ECDSA.
- `dtls_cert.blood` - certificate DER build and parse.
- `dtls_handshake.blood` - flight exchange and validation.
- `dtls_endpoint.blood` - endpoint state, retransmission,
  application data with replay rejection.

VoIP transport, slice 11i: TURN client, ICE gathering and
nomination, SCTP congestion control and retransmission.
Live server/peer proof stays out; the sealed coverage
names it.
- `turn.blood` - allocation state, requests, indications.
- `turn_codec.blood` - MD5, XOR address codec.
- `ice_gather.blood` - gathering, pacing, nomination, 487.
- `sctp_congestion.blood` - cwnd, SACK, fast retransmit,
  RTO estimation, timeout collapse.

VoIP codec body, slice 11j: MLow SILK voice activity
detector. The rest of the MLow body stays out; the sealed
coverage names it.
- `mlow_vad.blood` - fixed-point primitives, filterbank,
  noise tracking, SA_Q8 and DTX hangover.

VoIP codec body, slice 11k: MLow HP (harmonic/pitch)
postfilter. The rest of the MLow body stays out; the sealed
coverage names it.
- `mlow_harmcomb.blood` - comb coefficients, FIR/ARMA2
  kernels, lag-change overlap-add, postfilter state.

VoIP codec body, slice 11l: MLow harmonic postfilter. The
rest of the MLow body stays out; the sealed coverage names
it.
- `mlow_harm_postfilter.blood` - LP filter bank, pitch comb
  core, per-packet driver and state.

VoIP codec body, slice 11m: MLow synthesis core. LSF table
generation and the rest of the MLow body stay out; the
sealed coverage names it.
- `mlow_synth.blood` - NLSF reconstruction/stabilize,
  NLSF2A, LPC synthesis, gain, fractional LTP, frame synth.

VoIP codec body, slice 11n: MLow LSF and pulse decode.
Table generation and the rest of the MLow body stay out;
the sealed coverage names it.
- `mlow_decode.blood` - LSF indices, predictor state,
  pulse count/split/magnitude/sign decode.

VoIP codec body, slice 11o: MLow pitch/LTP decode. Seed
construction and the rest of the MLow body stay out; the
sealed coverage names it.
- `mlow_pitch.blood` - gain indices, lag/contour decode,
  fine and fractional segment lags.

VoIP codec body, slice 11p: MLow pitch seed build and
contour heap window. Blob load and the rest of the MLow
body stay out; the sealed coverage names it.
- `mlow_pitch_seed.blood` - blocksegs decode, blocktracks,
  DCMF-to-CMF, pitch tables, contour window, checksum.
- `mlow_mem.blood` - heap window at fixed addresses,
  region readers, CDF materialize and bytes.

VoIP codec body, slice 11q: MLow CC tables. Blob load and
the rest of the MLow body stay out; the sealed coverage
names it.
- `mlow_cc_tables.blood` - SILK primitives, PDF-to-CMF,
  split/run-length generation, seed build, accessors.

VoIP codec body, slice 11r: MLow LSF seed build. Blob
load and the rest of the MLow body stay out; the sealed
coverage names it.
- `mlow_lsf_seed.blood` - ROM reshape, stage-1/stage-2
  expansion, synth/decode/codebook assembly.

VoIP codec body, slice 11s: MLow LSF quantizer. The rest
of the MLow body stays out; the sealed coverage names it.
- `mlow_lsf_quant.blood` - VQ shortlist, RD beam,
  conditional and non-conditional quantization.

VoIP codec body, slice 11t: MLow CELP decoder synthesis.
The rest of the MLow body stays out; the sealed coverage
names it.
- `mlow_celpdec.blood` - FCB gains, NLSF-to-LPC, LSF
  interpolation, ACB/LTP decode, AR(16) frame synthesis.
VoIP codec body, slice 11u: MLow pitch encoder. Blob load
and the rest of the MLow body stay out; the sealed
coverage names it.
- `mlow_pitch_enc.blood` - HP filter, downsample, E1/C/E2,
  upsampling, lag bit cost and wire encode, predictor.
- `mlow_pitch_enc_search.blood` - block-track survivor
  search, fine search, final utility search, estimator.
VoIP codec body, slice 11v: MLow perceptual model. The
rest of the MLow body stays out; the sealed coverage
names it.
- `mlow_perc_fft.blood` - mixed-radix FFT, twiddle plans,
  half-length real transforms, reference twin.
- `mlow_perc.blood` - leaf helpers, Levinson, windows,
  masking smooth, perceptual model, perc ac2a.
- `mlow_perc_rate.blood` - bitrate controller, pulse
  budget and subframe importance.
VoIP codec body, slice 11w: MLow CELP tables and leaf
helpers (tiers 0-2 of `smpl_celp.rs`). The FCB pulse
search, `CelpEncoder` and the rest of the MLow body stay
out; the sealed coverage names it.
- `mlow_celp_tables.blood` - constants, raw ACB/FCB gain
  tables, interpolation kernel, leaf vector/filter/top-K
  helpers.
- `mlow_celp_entropy.blood` - entropy/gain table builder
  over explicit state.
VoIP codec body, slice 11x: MLow CELP encoder state and
greedy FCB search. The delayed-decision beam, gain
quantization, `encode_subframe` and the rest of the MLow
body stay out; the sealed coverage names it.
- `mlow_celp_encoder.blood` - Fcb/FcbState/AcbgParams/
  subframe-out shapes, encoder state and pooled scratch,
  encoder new (signature LCG, Hanning window, MA9
  switch), perceptual MA dispatch, search leaf helpers.
- `mlow_celp_greedy.blood` - greedy FCB pulse search
  over explicit encoder state, per-rate thresholding and
  signed pulse packing.
VoIP codec body, slice 11y: MLow CELP delayed-decision
FCB search. Gain quantization, `encode_subframe` and the
rest of the MLow body stay out; the sealed coverage
names it.
- `mlow_celp_deldec.blood` - add_pulse beam expansion
  (plain and pitch-sharpened), deldec search with
  survivor rounds and last-pulse main-only round,
  threshold latch pair, signed pulse packing.
VoIP codec body, slice 11z: MLow CELP gain quantization
(tiers 5 and 7 of `smpl_celp.rs`). `encode_subframe` and
the rest of the MLow body stay out; the sealed coverage
names it.
- `mlow_celp_gain.blood` - wnrg2/wnrg3, unvoiced gain
  quantize, FCB synthesize, ACB gain search, joint
  voiced ACB/FCB gain search, survivor distribution.
VoIP codec body, slice 11aa: MLow CELP encode_subframe
(tier 6 of `smpl_celp.rs`, completing that file). The
analysis front end and orchestration stay out; the
sealed coverage names it.
- `mlow_celp_encode.blood` - encode_subframe: Phi build,
  ZIR path, ACB gain, weighted thresholds, greedy/deldec
  dispatch, per-rate gain quantize, state updates.
VoIP codec body, slice 11ab: MLow LPC analysis front end
(completing `smpl_lpc.rs`). `analysis.rs` and
orchestration stay out; the sealed coverage names it.
- `mlow_lpc_front.blood` - windows, DCT tables/brute_dct,
  BWE, analyze_with_f2, stabilize, LPC interpolation,
  a2nlsf_16.
VoIP codec body, slice 11ac: MLow analysis shapes and
leaf helpers. Frame context, candidates and analyze
entry points stay out; the sealed coverage names it.
- `mlow_analysis_leaf.blood` - Candidate/FrontEndLsf/
  VoicedDecision shapes, autocorr, pulse params,
  rate-control gains, silent candidate, residual,
  LSF interpolation search, perc weighting.
VoIP codec body, slice 11ad: MLow analysis frame
context. Candidates and analyze entry points stay out;
the sealed coverage names it.
- `mlow_analysis_frame.blood` - CelpFrameCtx,
  run_celp_subframes, compute_perc_corrs, build_ltp_buf,
  voiced decision, pitch replay, front-end quantize,
  candidate commit.
VoIP codec body, slice 11ae: MLow analysis candidates.
Analyze entry points stay out; the sealed coverage
names it.
- `mlow_analysis_cand.blood` - unvoiced and voiced
  candidate builders.
VoIP codec body, slice 11af: MLow analysis entry points
(completing `analysis.rs`). Orchestration and blob load
stay out; the sealed coverage names it.
- `mlow_analysis_entry.blood` - encoder state,
  analyze_internal, analyze_frame_st.
VoIP codec body, slice 11tb: MLow tables blob load.
Embedded .bin payloads and orchestration stay out; the
sealed coverage names it.
- `mlow_tables_blob.blood` - zlib inflate under the
  4 MiB cap, protobuf wire reader, LsfSeed/PitchSeed/
  CcSeed/HeapWindow decoders and load entry points.
VoIP codec body, slice 11ag: MLow encoder entropy and
shell. Decoder orchestration stays out; the sealed
coverage names it.
- `mlow_encode.blood` - LSF/pulses/gains/pitch entropy
  writers, frame assembly, MlowEncoder shell.
VoIP codec body, slice 11ah: MLow decoder orchestration.
LR pitch heap window stays out; the sealed coverage
names it.
- `mlow_decoder.blood` - RED/multiframe/TOC routing,
  active-frame decode chain, endpoint rollback, frame
  report.
VoIP codec body, slice 11ai: LR pitch heap-window
encode. Bit-exact real frames stay out; the sealed
coverage names it.
- `mlow_pitch_lr.blood` - p6!=0 gain/filter/weight
  reads through the explicit heap window.
VoIP codec body, slice 11aj: MLow synth selection.
Embedded payloads and bit-exact real frames stay out; the
sealed coverage names it.
- `mlow_synth.blood` - full-build selector with oracle
  stage1/config/grid indexing, fixture wrap.
VoIP codec body, slice 11ak: MLow embedded tables.
Bit-exact real frames stay out; the sealed coverage
names it.
- `mlow_lsf_seed_blob.blood`, `mlow_pitch_seed_blob.blood`,
  `mlow_cc_seed_blob.blood` - embedded seed payloads.
- `mlow_tables_real.blood` - real encode/decode bundles.
VoIP codec body, slice 11al: MLow real frames over the
embedded tables. Sample-exact PCM stays out; the sealed
coverage names it.
- `parcel11_11al_tests.blood` - captured-frame exact
  params, decode and encode roundtrip.
VoIP codec body, slice 11am: MLow codec shells over the
embedded tables. Sample-exact PCM stays out; the sealed
coverage names it.
- `mlow_codec_shell.blood` - cached-table encoder and
  decoder shells with reset.
VoIP codec body, slice 11an: MLow PCM quality against
the reference decode. Sample-exact PCM stays out; the
sealed coverage names it.
- `mlow_quality.blood` - RMS and delay-aligned correlation.
VoIP codec body, slice 11ao: MLow diagnostic parameter
decode over the inbound capture. Sample-exact PCM stays
out; the sealed coverage names it.
- `mlow_diag.blood` - per-subframe param snapshot.
VoIP codec body, slice 11ap: MLow wire parameter decode
against the shipped-wasm records. Sample-exact PCM stays
out; the sealed coverage names it.
- `mlow_wire.blood` - per-frame wire parameter snapshot.
VoIP codec body, slice 11aq: MLow capture quality over
the full inbound sequence. Sample-exact PCM stays out;
the sealed coverage names it.
- `mlow_capture.blood` - sequence decode, gap/band/envelope.
VoIP codec body, slice 11ar: MLow stream quality for
low-rate, 120 ms and rate-switch sequences.
- `mlow_capture.blood` - window corr/level, s16le PCM.
VoIP codec body, slice 11as: MLow PCM diff budget in
s16 LSB for low-rate, 120 ms and rate-switch sequences.
- `mlow_capture.blood` - per-sample diff stats.
VoIP transport body, slice 11at: DTLS/ICE/TURN/SCTP
loopback interop over real UDP sockets.
- `interop_loopback.blood` - handshake pump, app data,
  datagram echo.
VoIP codec body, slice 11au: MLow PCM diff reduction,
low-rate pitch-sharpening coefficient and f32 state
rounding. Sample-exact PCM stays out.
- `mlow_capture.blood` - per-segment diff window.
VoIP transport, slice 11av: external DTLS peer interop
against OpenSSL over connected UDP, flight accumulation
and handshake fragment reassembly, server flight without
CertificateRequest, client flight with empty Certificate.
Browser/rtc-dtls and live relay stay out.
- `interop_peer.blood` - flight accumulator, peer pump,
  client/server handshake and app-data exchange.
- `parcel11_11av_tests.blood` - split/fragmented flights,
  external shapes, RFC 5769 STUN vectors, CRC-32c.
VoIP transport, slice 11aw: live TURN/STUN client over
connected UDP against an independent server: Binding,
Allocate 401/438 challenge flow, permission and channel
relay both ways, refresh, delete and expiry, integrity
and fingerprint verified on responses. SCTP external
stack and live-call proof stay out.
- `turn_live.blood` - live TURN/STUN session driver.
- `parcel11_11aw_tests.blood` - constants, transaction
  ids, outcome defaults, error-code parse.
VoIP codec body, slice 11ax: MLow PCM diff reduction II,
decoder HP lag arithmetic mean and low-rate voiced
excitation tilt. Sample-exact PCM stays out.
- `parcel11_11ax_tests.blood` - tilt and HP lag helpers.
VoIP transport, slice 11ay: live SCTP client over
connected UDP against an independent stack: four-way
handshake with state cookie, DATA/SACK with gap and
duplicate reporting, ordered/unordered/multi-stream
delivery, fragmentation, DCEP, RTO retransmission,
heartbeat, shutdown from either side, ABORT rules and
FORWARD-TSN. usrsctp/kernel/browser interop and live-call
proof stay out.
- `sctp_live.blood` - live SCTP session driver.
- `parcel11_11ay_tests.blood` - constants, tags, delivery
  and gap-block helpers.
