# Parcel 11 slice 11b coverage

Oracle pin `162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`. Slice
11b opens parcel 11; it does not close it.

## Covered

| Oracle file | Status |
|---|---|
| `wacore/src/voip/engine.rs` | P: constants, sequential tx ids, auth-token selection, setup and config validation, input/output taxonomy, allocate/keepalive/RTCP/playout deadlines and timeout decisions, readiness and media-connected rule, rekey decision, video gate and announcement, peer-keyframe throttle, playout bounds/ceiling/drain. Packet, codec, SRTP, group-media and RTCP-content paths stay out (11a and later). |
| `wacore/src/voip/driver.rs` | P: send-batch kinds, queue caps and shed order, keyframe gate, enqueue/FEC/H.264 coalescing decisions over explicit packet classification, purge/congestion/reconnect/cancel, pop priority, video pacer, publication forcing, fatal group-error classification, keyframe announcement. The async loop, channels and transport stay host-side. |
| `src/voip/state.rs` | P: subsystem name, collections, provider/dialer precedence, memory collection shape, connection cleanup. |
| `src/voip/session.rs` | C for the re-exported direction, phase and session model (`voip_control/signaling.rs`); media pipeline composition stays out. |
| `src/voip/registry.rs` | P for the re-exported registry core (`voip_control/registry.rs`): generations, ringing admission and tokens, accept/reject, dismiss/terminate targets, media-connected commit, removal, abort-all, close reasons. Group roster/epoch, video negotiation, pending initial controls, capability and orientation retention stay with later slices. |
| `src/voip/events.rs` | C for queue semantics over the event taxonomy (`voip_control/events.rs`): bounded single-reader queue, force-send preservation, byte budget, drain after close. |
| `wacore/src/types/call.rs` | P: action wire taxonomy, reject/terminate reason classification, video-state wire values and predicates, stale-offer and missed/elsewhere decisions. Stanza parsing stays parcel 8. |

## Out, declared

Media crypto and FEC (slice 11a), transport DTLS/SCTP/ICE,
facade client (slice 11c), group media/roster/epoch internals,
codecs, real sockets, timers and tasks.

## Divergences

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
