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

# Parcel 11 slice 11b public spec
Oracle pin `162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, std only, zero dependencies. Package
`parcel11_voip` in `parcels/parcel11-voip/`, every file under
800 lines.
Scope: `wacore/src/voip/{engine,driver}.rs` and
`src/voip/{state,session,registry,events}.rs` pure state
machines, with the neutral control types they re-export
(`wacore/src/voip_control/{signaling,events,registry,control}.rs`,
`wacore/src/types/call.rs`). Out: media crypto and FEC (11a),
transport DTLS/SCTP/ICE, facade client (11c), group roster and
epoch internals, codecs, sockets, timers, tasks.
Required behaviour:
- Direction and phase: forward-only transitions with skips,
  `Ended` sink, `Idle` only to outgoing `Calling` or `Ended`,
  live self-transitions idempotent, `Ringing` and `WaitingRoom`
  equal rank.
- Session constructors: outgoing starts `Idle`, incoming
  `Ringing`; answering device set once.
- Call-action wire tags; reject `busy`/`enc` keep other devices
  ringing, absent reason is a decline; video-state wire values,
  inactive set, upgrade-request set.
- Ring decision: queued 30 s or more or already ended never
  rings; elsewhere reasons are ended-elsewhere, other stale
  offers missed; offline flag alone does not decide; offline
  group offer-notice does not ring. Terminate while ringing is
  missed-remote except elsewhere reasons; after ringing is
  consumed it is ended. No ring timer exists in the oracle.
- Event taxonomy with terminal and force-sent classification,
  heap accounting from explicit payload sizes, bounded queue:
  try-send refuses full or closed, force-send sheds oldest but
  preserves a keyframe request (single-slot restore displaces
  the new event), publish byte budget is 1 MiB over capacity,
  recv distinguishes empty from closed and drains after close,
  media-connected and keyframe retries stay pending only while
  full and still required.
- Registry: one generation/token counter from 0; insert
  consumes ringing and supersedes with a local close record;
  ringing admission bounds 256 slots and 64 KiB of call ids,
  duplicates admitted at capacity, terminal-pending refuses
  admission and settle never restores; accept moves the exact
  ringing generation to `Connecting`, reject removes only a
  still-ringing generation; dismiss targets are one-shot;
  terminate targets prefer group call JID, answering device,
  rung devices, peer; media-connected commits only direct
  non-link generations; abort-all clears ringing and pending
  controls and closes every entry relay-disconnected.
- Engine: constants as sealed; sequential transaction ids;
  auth-token slot selection with slot 0 ordinary; relay setup
  and config validation order and defaults; mic frame exactly
  960 samples; playout bounds, gradual ceiling, priming drain;
  start idempotent with allocate, keepalive, allocate and PCM
  playout deadlines; allocate timeout terminal once and inert
  after; keepalive, playout and RTCP ticks; poll timeout is
  the nearer deadline, none before start or after termination;
  media-connected once, only allocated direct media, incoming
  or answered with receive keys; rekey no-op without media;
  peer keyframe throttle 1000/200 ms per stream with coalesced
  pending retention; video gate and keyframe announcement.
- Driver: batch and byte caps 64 and 2 MiB; shed victim order
  retransmission, video, media, control, never started batches;
  shedding video prunes deltas to the next keyframe and raises
  the gate; enqueue drops deltas while awaiting a keyframe;
  FEC joins pending or repairable video, else drops; H.264
  coalesces to the marker; purge, congestion, reconnect and
  in-flight cancel decisions; pop priority control, media,
  video when ready; pacer floor 4 Mbit/s, factor 5/2, burst
  40 ms, one-second measurement window; keyframe requirement
  announced once per raise.
- State: subsystem name and collections, provider replaces
  native dialer, dialer only without provider, unavailable
  without native build or provider, cleanup clears all calls.
- Effects: transaction-id source and media backend service
  effects with memory layers; reserve precedes registration.

# Parcel 11 slice 11c public spec: client VoIP facade and group control

Oracle pin `162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, read not
executed. Blood 0.0.22, std only, zero dependencies. Package
`parcel11_voip`, every file under 800 lines. Checks append after
P11-0989; slices 11a and 11b are unchanged.
Scope: `src/voip/{facade,group_control}.rs` and the client VoIP
surface (`src/client/voip.rs`), with the neutral control types
they drive (`wacore/src/voip_control/{group,control,registry,
signaling_plan}.rs`, `wacore/src/types/group_call.rs`). Out:
transport DTLS/SCTP/ICE and relay sockets, codecs, Signal
encrypt/decrypt of call keys and epochs (host effect), stanza
building/parsing (parcel 8), media engine/driver internals
(11a/11b), call ingress dispatch, real timers/tasks/sockets.
Required behaviour:
- `CallError` taxonomy and messages exactly as the oracle,
  including rate and codec payloads.
- Builders: audio endpoints PCM=MLOW, PCM-Opus=standard Opus,
  encoded keeps its format; endpoints replace until start;
  every start refuses missing audio first; local-only-on-cancel
  only on accept, group binding only on outgoing group, link
  media only on call-link.
- Start preflight order for direct accept, group accept,
  direct spec assembly, group roster bounds (31 remote cap,
  minimum 2 ad-hoc / 1 group-bound), and call-link media
  matching; call-link admission opens only on a relay snapshot
  outside the waiting room, alone-in-Connecting waits.
- Negotiated audio plan: no selection or no sibling keeps the
  configured format; encoded endpoints refuse a codec change
  but may change container with an engine switch; peer codec
  selection is 1:1 only and gates the MLOW container.
- Capability blobs byte-exact; standard Opus clears index 31;
  a video callee preaccepts with the offer blob; video accepts
  carry no capability and mirror metadata; capability bit reads
  Clear on missing/low version or bad header, Unknown only for
  an absent node.
- Epoch claim: unrequested or transaction-zero never claims, a
  retained epoch at/past the request suppresses, incomplete
  PIDs defer.
- Handle: termination classification by fan-out counts, reject/
  invite-answer/timeout guard order, mute target and commit
  order, empty reaction removes, invite capacity and target
  decisions, group video upgrade gate, video dec values.
- Group roster: snapshot admission strict vs initial-ack
  partial, transaction ordering with same-transaction PID
  completion, PID inheritance exact-before-alias, relay carry
  on its independent transaction, roster validation bounds and
  uniqueness, waiting-room identity/transaction order, hands
  and screen shares canonicalized across rosters (audio clears
  shares), owed/deferred/claimed rekey exactly once.
- Video negotiation: peer transition table with duplicate
  request token reissue and simultaneous-upgrade answer, local
  begin/re-request/rollback/complete/end/abort/resume/stop/
  reset, request epochs floored at 1, orientation retention
  upsert with sequence, capability retention cap 8 with
  Unknown never recorded.
- Pending control: creator-authenticated group update/enc-rekey
  only, stanza dedupe, 64 entries / 1 MiB with matching-only
  eviction, 10 s TTL with enc-rekey discards returned, take and
  restore in wire order with deadlines unchanged; group mailbox
  force-send preserves the newest epoch and latest roster.
- Group control: waiting-room admin, approval/admit/deny/hand/
  screen-share guard order with replaced-generation outcomes,
  screen-share started gate, heartbeat failure counting to the
  third failure, call-service ACK race (ACK outranks write
  error, timeout hands the waiter over), and a `CallHost`
  service effect with memory layer.

# Parcel 11 slice 11d public spec: VoIP transport DTLS/SCTP/ICE

Oracle: whatsapp-rust `162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`.
Blood 0.0.22, std only, zero dependencies, every file under
800 lines, namespace `parcel11_voip`, sealed append-only
after P11-1500. The oracle has no ICE agent and delegates
DTLS/SCTP/DataChannel to `rtc-dtls`, `rtc-sctp` and
`rtc-datachannel` 0.21.1; support models are named as such.

## STUN (`wacore/src/voip/stun.rs`)

Constants and message types as sealed. `encode_stun_request`:
header, attrs, optional MESSAGE-INTEGRITY (HMAC-SHA1 over a
pseudo-header whose length counts the MI attr), optional
FINGERPRINT (CRC-32 IEEE xor `0x5354554e`). Attribute TLV
with 4-byte padding. XOR relay endpoint (port xor `0x2112`,
address xor magic), malformed dotted quads refused. WASM
stream descriptors from HKDF-SHA256 SSRC derivation (salt
call id, info slot little endian, IKM participant id),
group sender/receiver subscriptions, WASM and WASM-group
allocate, APK sender subscriptions and descriptors, Android
allocate, WhatsApp ping. Completeness: STUN prefix, magic
cookie, aligned body length fully arrived. Binding,
allocate success/error and pong predicates, attribute walk,
error-code parse bounded to the declared body, integrity
and fingerprint verification, and the engine consent answer
(binding success echoing the transaction id, MI plus
fingerprint).

## ICE (support model, RFC 8445/7675; oracle credentials)

Candidate types host/prflx/srflx/relay with type preferences
126/110/100/0; priority `2^24*type + 2^8*local + 256-comp`
clamped; SDP candidate encode/parse with raddr/rport. Pair
priority `2^32*min + 2*max + (controlling > controlled)`.
Checklist: one-component pairs ordered by descending pair
priority, cap 100, Frozen/Waiting/InProgress/Succeeded/
Failed, unfreeze in order, nomination completes, empty or
all-failed fails. Role conflict by tie-breaker. Binding
request with USERNAME, PRIORITY, ICE-CONTROLLING/CONTROLLED,
USE-CANDIDATE, short-term-credential integrity and
fingerprint; binding success with XOR-MAPPED-ADDRESS and
its parse. Consent: 5 s check interval, 30 s expiry.
Credentials are the oracle's: ufrag is base64 of the auth
token else the relay token, pwd base64 of the relay key;
endpoint params carry both redacted in debug and refuse a
non-IPv4 relay address or port past 65535.

## DTLS (support model, RFC 6347/5246/5288; oracle config)

Content types 20-23, versions `0xFEFF`/`0xFEFD`, 13-byte
record header encode/parse and datagram walk, first-byte
demux. Alerts with level/description tables; fatal or
close_notify is the peer-close rule. Handshake header and
ClientHello/ServerHello/HelloVerifyRequest wire. Suite
table for the WebRTC-negotiated suites; only the AES-128-GCM
pair has record protection, from std AEAD: explicit nonce
epoch||sequence, nonce salt||explicit, AAD epoch||sequence||
type||version||plaintext length. TLS 1.2 PRF (SHA-256),
master secret, key block with reversed random order,
key-material partition, Finished verify data, transcript
hash. Flight timeout 1 s doubling to 60 s. 64-sequence
anti-replay window per epoch. Oracle config: client role,
self-signed P-256 `wa-voip`, skip verify, SNI `localhost`.
No ECDHE, certificate handling or Finished exchange with a
peer runs here.

## SCTP (support model, RFC 4960/8832; oracle config)

CRC-32c checksum little endian in the common header; chunk
TLV with padding; packet encode/parse and checksum verify.
DATA with flags/TSN/stream/SSN/PPI (DCEP 50, String 51,
Binary 53, StringEmpty 56, BinaryEmpty 57), INIT/INIT-ACK
with parameters and state cookie, SACK gap/duplicate blocks,
HEARTBEAT info echo, ABORT causes, SHUTDOWN cumulative TSN,
FORWARD-TSN stream list. Association transitions on received
chunks plus local INIT/shutdown actions; ABORT closes from
any state. Verification-tag rule. TSN serial arithmetic.
DataChannel type wire bytes and reliability mapping; the
media channel is partial-reliable rexmit unordered with zero
retransmits on stream 0. Stream sequence and buffered
amount, fragmentation, capped reassembly. Oracle config:
port 5000, max message 65536, MTU 1191, 1 MiB window. No
congestion control, RTO estimation or multihoming.

## Transport seam and native decisions

(`voip_control/transport.rs`, `src/voip/transport/native.rs`)
Constants: label `pre-negotiated`, caps 256/256, datagram
buffer 8192, connect timeout 12 s, STUN hold 100 ms,
disconnect timeout 2 s, web-client port 3480, grace 1500 ms,
cutoff 8000 ms. Disconnect reasons, transport error kinds
and events with oracle messages; stack errors map peer
close to Closed and failure to ReadError; native error
taxonomy with oracle messages; dialer chain detail joining
skipping repeats. Dial candidates advertised then 3480,
never duplicated; the race decision keeps the web-client
port inside grace/cutoff and reports BothFailed, Timeout or
AllCandidatesFailed as the oracle does. RelayStack sans-IO
transitions over abstract DTLS/SCTP events, datagram-error
rules by association phase, media write PPI rule, drain PPI
filter, unacked-media and poll-timeout rules, timeout error,
polite close. Driver send/deliver backpressure decisions,
inbound tally by demux kind with oracle log line, goodbye
decision. Datagram service effect with memory layer and
live UDP helpers over `std.sys.Net`; loopback exchange in
candidate tests where the host permits UDP bind.

# Parcel 11 slice 11e: Opus/MLow codec core

Append-only after P11-1929. Standard Opus is foreign (libopus
behind the platform seam); MLow is the oracle's own codec.
Slice 11a packet shape, escape translation, formats and probe
are not duplicated.

- MLow TOC: every byte's smpl fields (SID, VAD, internal rate,
  frame duration {10,20,60,120} ms, FEC as vad&&bit1, active
  as vad||bit1, low-rate, stereo) and the CELT-escape duration
  reading {3,5,10,20} ms from bits 3:2, not RFC 6716.
- Frame decision: empty, standard-Opus escape, SID before the
  operating-point guard, off-point rate then duration, active
  with internal-frame count and subframe geometry; declared
  samples always at 16 kHz output; silence/concealment sizing
  clamped to [1,1920]; endpoint validity storage..storage+4.
- SplitRed depacketization with typed errors, redundant blocks
  in header order and the main frame last; multiframe
  envelope detection before TOC, split with padding and
  two-byte lengths, typed errors, declared-total ceiling
  1920 refused whole before decoding.
- Range coder: complete ec_enc/ec_dec as explicit state;
  CDF (plain, window, little-endian), icdf, raw symbol,
  64-fine, bit_logp, uint and back-bits primitives; encoder
  bytes and decoder symbols bit-exact on mixed scripts;
  degenerate tables and buffer overflow set the error flag.
- Decoder state: redundancy by payload type, report reset per
  decode and drain-on-take, routing transcript across RED,
  multiframe, SID, off-point and active bodies, malformed
  concealment with counters, reset clearing only the sticky
  error (and body history, out of scope).
- Encoder decisions: exactly 960 samples or FrameLength,
  sanitize NaN/clamp, i16 normalization, VAD i16 conversion,
  speech threshold Q8 > 12, DTX hangover 60 ms spending
  20 ms per inactive internal frame, TOC 0x50/0x12/0x10,
  pulse geometry by coded activity.
- Foreign Opus: 16 kHz mono, Voip versus LowDelay+wideband
  escape construction, 24 kbit/s, complexity 5, DTX on,
  960-sample frames, 1275-byte packet cap, 1920-sample decode
  ceiling, frame-size validation, silence concealment, error
  mapping onto the foreign seam, service effect with memory
  layer. libopus itself stays platform-supplied.

Declared out: MLow analysis/synthesis body and bit-exact
encode/decode of real frames; see coverage.md for the
remaining oracle lines by file.
