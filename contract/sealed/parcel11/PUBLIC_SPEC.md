# Parcel 11 slice 11a public spec: VoIP pure media core

Oracle: whatsapp-rust `162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`.
Blood 0.0.22, std and official Blood packages only, every file
under 800 lines, namespace `parcel11_voip`. Pure cores take explicit
inputs and explicit state values; transitions return the next state.
Typed failures use `fails` with `code()`/`message()`.

Declared out of slice 11a: DTLS, SCTP, ICE, STUN transactions,
sockets, Opus/MLow encode and decode, the driver and engine
orchestration (slice 11b), and the client VoIP facade (slice 11c).
Support models the seven in-scope files depend on are included and
named as such: the Opus packet shape (`opus_packet.rs`), the audio
format table (`voip_control/audio_format.rs`), the WARP
message-integrity tag (`warp.rs`, re-exported by `e2e_srtp.rs`),
the RTP/RTCP classification helpers (`rtp.rs`, `rtcp.rs`), and
`VideoFecConfig` (`voip_control/mod.rs`).

## Demux (`voip/demux.rs`)

`RelayPacketKind` is `Stun/Rtcp/Rtp/Other` with those codes.
`is_rtcp_packet`: at least 8 bytes, version 2, second byte in
192..=223. `is_rtp_version2`: at least 12 bytes, version 2.
`rtp_header_byte_length`: 12 plus 4 per CSRC plus the extension
block when X is set; none on truncation or a non-2 version.
`classify_relay_packet`: under 2 bytes is `Other`; top two bits
clear is `Stun`; then RTCP, then RTP, else `Other`.
`unwrap_group_forwarding_packet` fails `GroupForwardingError`
(message `malformed group relay forwarding envelope`): packets not
starting `0x09` pass through with `group_forwarded` false and
header length 0; a `0x09` packet needs second byte 2, 4, or 7
(header lengths 8, 12, 18) and a payload of at least 12 bytes
starting with version 2, and is never passed through on failure.

## Audio (`voip/audio.rs`, `voip_control/audio_format.rs`)

`AudioCodec` `Mlow/Opus`, `AudioRtpProfile` `Mlow/StandardOpus`,
`AudioIo` `Pcm/Encoded`, with those codes. Payload types: Opus 111,
WhatsApp audio 120, MLOW 120, MLOW RED 121, MLOW separate 122.
`AudioFormat` carries codec, profile, signaling rate, sample rate,
channels, samples per frame, RTP clock rate, timestamp step, and
payload type. The five named formats are the oracle constants:
MLOW 16 kHz 60 ms, Opus-in-MLOW 16 kHz 60 ms, Opus 16 kHz 60 ms,
Opus RFC 7587 with 16 kHz codec and 48 kHz clock, and Opus
RFC 7587 48 kHz. `accepts_rtp_payload_type` also admits 121/122
under the MLOW profile. `sibling_for` returns the MLOW or Opus
16 kHz format only when payload type, clock, step, samples, sample
rate, channels, and signaling rate all agree. `is_valid` refuses
any zero timing/channel field and a payload type past 127.
`is_mlow_embedded_opus` tests the top two bits of the first byte.
`inbound_codec`: standard Opus profile is always Opus; under MLOW,
an embedded-Opus payload is Opus except on the RED type.
`payload_is_mlow_escape`: MLOW profile, embedded marker, and the
payload read as Opus does not claim the negotiated step.
`accepts_encoded_payload`: non-empty, and raw Opus under the MLOW
profile must carry the escape marker or be exactly `[0x90]`.
`ForeignCodecError` is `InvalidPayload`/`BadFrameSize` with the
oracle messages; the foreign codec itself is platform-supplied and
out of scope. `OpusMlowPacketError` is `Empty`, `NotCelt(config)`,
`InvalidFramePacking`, `NotMlowEscape` with the oracle messages.
`packetize_opus_for_mlow`: empty fails; at most 2 bytes becomes
`[0x90]`; config under 16 fails `NotCelt`; CELT silence in any
packing form becomes `[0x90]`; code 1 needs an even body and gains
descriptor 2, code 2 needs a valid two-frame VBR body and gains
descriptor `0x82`, code 3 needs a frame count in 1..=48; the TOC
is rewritten `0xC0 | mode<<2 | stereo<<1 | multiple`.
`depacketize_opus_from_mlow` is the inverse TOC rewrite and
refuses a non-escape or a bad multiple-frame descriptor.
`AudioConfig` pairs format and I/O: MLOW PCM, Opus PCM, encoded,
default MLOW PCM, and neutral validation refusing invalid formats.

## Opus packet shape (`voip/opus_packet.rs`, support)

`OpusMode` `Silk/Hybrid/Celt`, `OpusBandwidth`
`Narrow/Medium/Wide/SuperWide/Full`. `opus_packet_shape` reads the
RFC 6716 header strictly: code 0 one frame, code 1 two equal
frames, code 2 explicit first length, code 3 frame count 1..=48
with accumulated padding, CBR divisibility, and VBR length walk;
the last frame may not exceed 1275 bytes and the total may not
exceed 120 ms. `opus_shape_total_samples` is none unless the
declared duration is an exact sample count at the clock rate. The
32 configurations follow RFC 6716 table 2.

## Codec probe (`voip/codec_probe.rs`)

`InboundCodecProbe` promotes MLOW to Opus once, after 3 consecutive
packets whose declared Opus duration equals the observed timestamp
span at the negotiated step. No span abstains and keeps the streak;
an off-cadence span or a disagreeing payload resets it; a decided
probe and a non-MLOW active codec never promote.
`stream_restarted` clears the streak, never the decision.

## E2E SRTP (`voip/e2e_srtp.rs`, `voip/warp.rs` tag)

`E2eSrtpKeys` is cipher key 16, salt 14, auth key 20, debug
`E2eSrtpKeys([redacted])`. Derivation: HKDF-SHA256 with 32 zero
salt bytes over the first 32 call-key bytes, info the participant
LID, 46 bytes out; master key and salt feed the AES-CM PRF (label
XORed into IV byte 7). E2E labels are cipher 0, auth 1, salt 2;
SRTCP labels are 3, 4, 5. A call key under 32 bytes derives none.
Raw-epoch forms are the same derivation. `build_e2e_rtp_iv`:
salt right-aligned in 16 bytes (clamped to 14), SSRC XORed at
bytes 4-7, the 48-bit packet index at bytes 8-13. `crypt_payload`
is symmetric AES-128-CTR. `protect_srtcp` encrypts past the
8-byte header, appends the E-flag index word and a 10-byte
HMAC-SHA1 tag; `unprotect_srtcp` verifies first, decrypts only
when the E-flag is set, and returns packet and 31-bit index, none
on a bad tag or under 22 bytes. The WARP MI tag is
HMAC-SHA1 over packet and big-endian ROC; verify refuses tag
lengths outside 1..=20, append clamps to that range.
`RocTracker` advances on a backward jump past the half-range;
`roc_of` answers for an already-sent sequence. `RecvRocTracker`
estimates without mutating (RFC 3711 guess-index) and commits only
authenticated packets. SHA-1/HMAC-SHA1 and the AES-128 block are
local because Blood std has neither; HKDF is `std.crypto`.

## FEC (`voip/fec.rs`)

Payload type 103, max short-mask group 15, one-stream header 20
bytes. The mask is `mask_lo`/`mask_hi` u64 words (bits 0-63 and
64-108) because Blood has no u128. `FecHeader` encode/parse follow
the FlexFEC mask blocks (15/31/63 bits, k-bit terminated, mask
lengths 2/6/14); parse refuses R/F flags, a stream count other
than one, a missing final k bit, and an empty mask; an unencodable
mask encodes to none. `protected` lists sequence numbers from the
base, wrapping. `encode_fec_payload` XORs consecutive same-stream
packets (first eight header bytes, body length, body) and refuses
empty groups, gaps, foreign streams, and non-RTP packets.
`recover_packet` rebuilds exactly the one missing packet, ignoring
duplicates and foreign packets, and refuses zero or two-plus
missing. `VideoFecConfig` defaults enabled, clean group 8, lossy
group 4, loss threshold 5, clean interleave 2, lossy interleave 3.
`VideoFecSender` clamps group to 2..=8 and depth to 1..=8, caps
the span so masks stay two bytes, plans even spans per access unit
with carry-over (whole spans when even spans would overflow the
mask), deals packets round-robin to interleaved groups, and emits
a span's repair payloads behind its closing packet starting after
that packet's group. Loss above the threshold selects the lossy
group and interleave. A discontinuous packet resets the span.

## Inbound FEC (`voip/fec_receive.rs`)

Hold 100 ms from each held packet's arrival, at most 128 held,
256 recent, 32 pending repairs; a forward jump of 1000 or more is
a restart. `InboundFec` releases in order: the first packet starts
the stream, the expected packet drains held successors, late and
duplicate packets drop counted, gaps expire by deadline or hold
cap counted as skipped, and repair packets rebuild one missing
packet (plausibility: H.264 payload type, right sequence and SSRC,
header leaving a payload), check parity when the group is whole,
wait pending while two or more are missing and still wanted, and
expire as insufficient. Statistics are the ten oracle counters;
reset keeps them, `take_stats` zeroes them. Time is explicit
milliseconds.

## Group audio (`voip/group_audio.rs`)

Chunk 160, prefill 1920, capacity 3840, output 960 samples.
`ParticipantAudioMixer` keeps one bounded queue per participant:
prefill is two packets floored at 1920, capacity four packets
floored at 3840, both scaled by the largest packet seen; overflow
drops oldest; a partial queue primes after 20 chunks; mixing sums
ready queues into a 160-sample chunk saturating to i16 range;
`retain` gates inserts to the roster and drops departed queues;
`reset` drops one queue; empty PCM and non-roster pushes refuse.
Samples are i64 values in i16 range. `ParticipantAudioFramer`
reframes 160-sample chunks into 960-sample frames and refuses any
other chunk length unchanged.
