# Coverage parcel 9 vs Rust oracle

Oracle is `oxidezap/whatsapp-rust` at
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, crate `wacore/appstate`.
Non-test lines below count lines before each file's `mod tests`.

| File | Non-test lines | Tests | Slice | Status |
|---|---:|---:|---|---|
| `schemas.rs` | 1771 | 0 | 9a | registry data generated, lookups |
| `schemas_unlisted.rs` | 61 | 2 | 9a | `label_message` |
| `validation.rs` | 420 | 6 | 9b | typed projection, entry points |
| `validation_generated.rs` | 478 | 0 | 9b | check order and metrics |
| `validation_batch_generated.rs` | 134 | 0 | 9b | batch rules, effects |
| `validation_value.rs` | 290 | 0 | 9b | reachable JS semantics only |
| `processor.rs` | 1144 | 41 | 9c | snapshot/patch, summary, sanitize |
| `patch_decode.rs` | 395 | 25 | 9c | node parse, collection errors |
| `decode.rs` key-id collection | ~70 | (17 in file) | 9c | collect key ids |
| `hash.rs`, `lthash.rs`, `keys.rs`, `encode.rs`, `decode.rs` record, `errors.rs` | — | — | 9c restate | sealed in parcel 4, restated standalone |

Declared out: async sync and collection state (`wacore/src/appstate_sync.rs`,
`sync_engine`, client features — parcel 10 core), persistence, downloads,
event dispatch, zero-copy views (owned equivalents covered), log lines
(the summary and sanitizer they render are covered), the full
`SyncActionValue` action tree (raw value bytes plus timestamp carried;
action dispatch is core), batch decoder caching (behavior identical),
serde forms.

Status: 9a sealed and landed, 254 checks. 9b sealed and landed,
158 checks (102 validation, 56 proto). 9c sealed, 134 checks;
candidate lands with the slice commit. Total 546 checks.

`mutation_summary` and `value_mac_tail` are private in the oracle, so
their 14 expectations are designer-computed from `PUBLIC_SPEC.md`
(the summary format and the JS slice arithmetic), not oracle-run.
Every other expectation is produced by running the oracle.

Known approximations: `SyncActionValue` nested fields are not
recursively schema-validated (raw bytes plus timestamp); record decode
returns raw stored value bytes where the oracle canonical re-encodes
the action value, so non-canonical inner bytes may differ; the shared
unknown-field budget across a message tree is not fully modeled;
`PatchDecodeError.Binary` stores the display string, so its `debug()`
cannot reconstruct the oracle `AttrList` debug form exactly; the
snapshot `mac_mismatch_fatal` reset lives in the sync layer, not the
processor, so the processor keeps the flag.

Slice 9d (appended after P9-546): async sync, persistence and
dispatch from `wacore/src/appstate_sync.rs`,
`wacore/src/sync_engine/app_state.rs` and `AppSyncStore`
(`wacore/src/store/traits.rs`, in-memory backend). Oracle read,
not executed; expectations transcribed from its rules.
Still out: label/WASA materialization and directory contents
(parcel 10), external blob downloads, key-request IQ, live
sockets, snapshot recovery transport.

Slice 9e (appended after P9-560): external blob downloads
(validated plan, signed pinned URLs, budgeted host walk,
integrity before plaintext, verified-plaintext cache) and
key-request IQ transport (typed construction, peer
finalization, dedup, correlation, timeout, delivery,
rotation) over scripted loopback layers. Oracle read, not
executed; expectations transcribed from its rules, slice
policy declared in `docs/DECISIONS.md`. Still out: live
sockets/TLS, media-conn refresh itself, peer-message
encryption of the key share, label/WASA contents and
snapshot recovery transport.

Slice 9f (appended after P9-576): label and WASA
materialization. WASA root transitions
(`WasaRootState::apply_transition`: ACTIVE-only selection,
epoch tie first-wins, replay/stale rejection, omission
retirement, live ordering and refusals), entry validation,
ordered per-bot revisions, root manager (resync claim,
pending replay, cache-only fallback, resolution refusals),
label extraction, commit application, ordering and view
assembly. Oracle read, not executed; expectations
transcribed from its rules. Still out: live sockets/TLS,
snapshot recovery transport, media-conn refresh,
key-share encryption, guarded labels rebuild and label
write-back, directory contents.

Slice 9g (appended after P9-592): label write-back and
inbound dispatch. Write mutations from `features/labels.rs`
(create/write/delete label, chat and message association,
guarded batch) with exact JSON index bytes and
SyncActionValue protobuf bytes, refusal order and messages,
guard capture and write-confirmation verdicts, and the
inbound dispatch verdict (label_edit, label_jid,
label_message, label_sublist; skipped/malformed/unclaimed;
legacy timestamp fallbacks). Oracle read, not executed;
expectations transcribed from its rules. Still out: live
sockets/TLS, snapshot recovery transport, media-conn
refresh, key-share encryption, guarded labels rebuild
orchestration, directory contents.

Slice 9h (appended after P9-608): directory contents.
Business directory model from `features/assignments.rs`
(agents, chat entries with sequence and live-order tag,
pending/previous comparisons), announced merge with
renumbering and dispatched-clear tagging, current-owner
and currency across alias pairs, announced-owner rank
refresh, durable JSON shape byte-exact with strict
serde-style decode, mutation parse from SyncActionValue
bytes, change application verdicts with events,
pending-agent announcement, clear tombstones, roster
reads and the assignment write mutation. Oracle read, not
executed; expectations transcribed from its rules. Still
out: live sockets/TLS, snapshot recovery transport,
media-conn refresh, key-share encryption, guarded labels
rebuild orchestration, alias cache resolution,
preparation/publication/finalization orchestration.

Slice 9i (appended after P9-626): media-conn refresh and
snapshot recovery transport. Refresh state from
`src/mediaconn.rs` (effective ttl, strict expiry, warm
cache, force joins a running flight, invalidation and
publication sequence fences, waiter failure classes),
request/response parse from `wacore/src/iq/mediaconn.rs`,
the 401-only route refresh loop from `src/download.rs`
applied to external blob download (invalidate,
force-refresh once, re-plan, empty refreshed route keeps
the rejection), and snapshot recovery from
`wacore/src/appstate_sync.rs` (proto shape, refusal
messages, 120s/900s registry with generation fence and
claim semantics, apply with stale-before-read discard,
distinct-key resolution, last-per-(index,key) winner,
index refusals, still-current gates, atomic baseline
commit, label ops returned). Oracle read, not executed;
expectations transcribed from its rules. Still out: live
sockets/TLS, the peer message carrying recovery request
and reply, key-share encryption, guarded labels rebuild,
directory preparation inside the recovery commit, alias
cache resolution, real account or CDN proof.
