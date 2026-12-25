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
