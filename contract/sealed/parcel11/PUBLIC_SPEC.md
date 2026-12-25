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
