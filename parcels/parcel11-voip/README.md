# parcel11-voip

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

## Files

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

```bash
blood check
blood test
```
