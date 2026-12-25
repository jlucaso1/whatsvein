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
