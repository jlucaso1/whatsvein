# Coverage parcel 8 vs Rust tests

Oracle is `oxidezap/whatsapp-rust` at `162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`.
Counts below come from counting lines and `#[test]` attributes in the pinned tree under `wacore/src/iq` and `wacore/src/stanza`. The full surface is 102675 lines in 66 files with 711 `#[test]` attributes. Generated files account for most of the lines.

Status C means the behavior is pinned by a fixture or invariant in this parcel. P means the core behavior is pinned and a named part is declared out. F means declared out for this parcel. This file lists every oracle file so the remaining slices stay explicit.

## Sealed checks

257 checks in `checks.json`. 253 come from fixtures. 4 are runner invariants.

| Kind | Count |
|---|---:|
| chatstate.child_build | 3 |
| chatstate.from_child | 5 |
| chatstate.parse | 15 |
| constants.table | 1 |
| device.build | 1 |
| dirty.build | 5 |
| dirty.from_raw | 8 |
| dirty.type_wire | 1 |
| envelope.build | 5 |
| envelope.parse | 13 |
| errors.taxonomy | 22 |
| invariant.envelope_get_unexpected | 1 |
| invariant.mediaconn_sort_stable | 1 |
| invariant.message_stanza_roundtrip | 1 |
| invariant.parse_never_traps | 1 |
| jid.empty | 1 |
| jid.parse | 10 |
| jid.parse_error | 4 |
| keepalive.build | 3 |
| mediaconn.build | 1 |
| mediaconn.debug_redaction | 1 |
| mediaconn.ext_parse | 4 |
| mediaconn.ext_response_build | 1 |
| mediaconn.host_build | 2 |
| mediaconn.host_parse | 5 |
| mediaconn.host_type | 1 |
| mediaconn.parse | 6 |
| message_stanza.build | 1 |
| message_stanza.parse | 9 |
| newsletter.build | 1 |
| newsletter.parse | 14 |
| passive.build | 4 |
| passive.parse | 6 |
| receipt.downgrade | 1 |
| receipt.participants | 5 |
| receipt.should_send | 11 |
| receipt.simple_ids | 4 |
| receipt.type_wire | 1 |
| spam.build | 2 |
| spam.flow_wire | 1 |
| spam.list_build | 4 |
| spam.parse | 3 |
| spam.tctoken_node | 1 |
| stanza.connect_failure | 9 |
| stanza.disappearing | 8 |
| stanza.notification_ts | 11 |
| stanza.packed_latency | 1 |
| stanza.relay_entries | 5 |
| status_text.build | 2 |
| targets.table | 1 |
| tc_token.bucket | 1 |
| tc_token.build | 3 |
| tc_token.choice | 1 |
| tc_token.config | 1 |
| tc_token.cs_node | 1 |
| tc_token.cs_token | 3 |
| tc_token.cutoff | 1 |
| tc_token.expired | 1 |
| tc_token.notification | 5 |
| tc_token.parse | 8 |
| tc_token.should_send | 1 |
| wire.connect_failure_reason | 1 |
| wire.info_bulletin | 1 |
| wire.notification_type | 1 |
| wire.stanza_tag | 1 |

Every expected value was produced by running the oracle extractor at the pin above. Designer inputs are the case shapes in the extractor. Cross checks inside the extractor abort extraction on disagreement. They are listed under Replicas below.

## Full inventory

### iq

| File | Lines | Tests | Status |
|---|---:|---:|---|
| `iq/abprops.rs` | 25054 | 0 | F. Stream spec over the AB props catalog. A later slice with the streaming reader. |
| `iq/blocklist.rs` | 905 | 24 | F. Blocklist spec and response parse. Later slice. |
| `iq/bot.rs` | 1506 | 22 | F. Bot list spec and parse. Later slice. |
| `iq/business.rs` | 1263 | 17 | F. Business profile spec. Later slice. |
| `iq/chatstate.rs` | 414 | 15 | C. Activity projection and stanza parse. JID typed attributes arrive rendered in the candidate model. |
| `iq/community_create.rs` | 39 | 0 | F. Re-export shim. No behavior of its own. |
| `iq/contacts.rs` | 998 | 21 | F. Profile picture spec and lookup. Later slice. |
| `iq/contextual.rs` | 3355 | 0 | F, except the passive plain parse pinned here. Generated contextual contracts are a later slice. |
| `iq/contextual_tests.rs` | 173 | 4 | F with `contextual.rs`. |
| `iq/devices.rs` | 77 | 1 | C. Remove companion device build. |
| `iq/dirty.rs` | 250 | 7 | C. Dirty bit parse and clean build. |
| `iq/groups.rs` | 7929 | 125 | F in slice 1. Slice 4a in PUBLIC_SPEC section 18 covers this file. The constants, enums, create node, metadata, overview, participating, batch, participant action, toggle, link, join, membership request, picture and report specs are in that slice. Contextual response parses for subject set, linked join and V4 accept stay out of slice 4a. Only the target constants from `iq/targets.rs` are pinned in slice 1. |
| `iq/join_shapes.rs` | 40 | 0 | P. The four success shape constants are pinned as data through the passive parse cases. No code reads them at runtime in the port. |
| `iq/keepalive.rs` | 89 | 3 | C. |
| `iq/mediaconn.rs` | 632 | 6 | C. Host and response parse and build, sorting, debug redaction. |
| `iq/mex.rs` | 1003 | 14 | F. MEX response and error parse. Later slice. |
| `iq/mex_debug_shapes.rs` | 2385 | 0 | F. Generated debug shapes. |
| `iq/mex_operations.rs` | 18182 | 0 | F. Generated operations. |
| `iq/mex_operations_unlisted.rs` | 671 | 0 | F. Generated unlisted operations. |
| `iq/mod.rs` | 36 | 0 | F. Module list only. |
| `iq/newsletter.rs` | 470 | 8 | P. MyAddOns spec pinned. The file at the pin holds only that spec. |
| `iq/node.rs` | 97 | 0 | C. Required child and attribute helpers, content extraction. |
| `iq/passive.rs` | 197 | 6 | P. Plain build and parse pinned. Contextual parse out. |
| `iq/pilot_conformance.rs` | 95 | 1 | F. Conformance check over generated pilots. |
| `iq/pilots.rs` | 81 | 0 | F. Generated pilot specs. |
| `iq/prekeys.rs` | 2079 | 32 | F. Prekey count, fetch and identity specs. Later slice. |
| `iq/privacy.rs` | 933 | 18 | F. Privacy settings spec. Later slice. |
| `iq/profile.rs` | 62 | 1 | C. Set status text build. |
| `iq/props.rs` | 1636 | 15 | F. Props catalog parse. Later slice with stream reading. |
| `iq/spam_report.rs` | 186 | 4 | C, with `types/spam_report.rs` node build and the `tctoken` node build from `iq/tctoken.rs`. |
| `iq/spec.rs` | 125 | 0 | P. The `IqSpec` contract is rebuilt as build and parse function pairs per spec. The trait itself, the stream spec trait and `ContextualRejection` are out. |
| `iq/targets.rs` | 54 | 0 | C. Constants and target mapping. |
| `iq/tctoken.rs` | 1009 | 38 | C for bucket math, expiry, should-send, cutoffs, clamping, issue spec build and parse, notification parse, cs token compute and build, and token choice. P for the wrappers that read the current time. The candidate takes `now` as an argument, matching the oracle `_at` forms. |
| `iq/usync.rs` | 3129 | 57 | F. Usync specs. Later slice. |
| `iq/usync/query.rs` | 2659 | 19 | F with `usync.rs`. |

### stanza

| File | Lines | Tests | Status |
|---|---:|---:|---|
| `stanza/business.rs` | 707 | 12 | F. Business notification parse. Later slice. |
| `stanza/call.rs` | 3778 | 70 | F. Call stanza parse and offer ack build. Out of scope for this parcel. |
| `stanza/connect_failure.rs` | 189 | 5 | C, with `ConnectFailureReason` and `LogoutMessage` from `types/events.rs`. |
| `stanza/devices.rs` | 728 | 13 | F. Device notification parse. Later slice. |
| `stanza/group_call.rs` | 3089 | 38 | F. Group call build and parse. Out of scope. |
| `stanza/groups.rs` | 2143 | 34 | F. Group notification parse. Later slice. |
| `stanza/groups/actions_conformance.rs` | 2532 | 1 | F with group notifications. |
| `stanza/groups/actions_normalized.rs` | 1080 | 7 | F with group notifications. |
| `stanza/groups/actions_oracle_projection.rs` | 259 | 0 | F with group notifications. |
| `stanza/groups/create_conformance.rs` | 2844 | 1 | F with group notifications. |
| `stanza/groups/create_normalized.rs` | 648 | 8 | F with group notifications. |
| `stanza/groups/envelope_conformance.rs` | 2077 | 1 | F with group notifications. |
| `stanza/groups/envelope_generated.rs` | 234 | 0 | F with group notifications. |
| `stanza/groups/envelope_runtime.rs` | 401 | 5 | F with group notifications. |
| `stanza/groups/identity.rs` | 230 | 4 | F with group notifications. |
| `stanza/groups/legacy_adapter.rs` | 390 | 5 | F with group notifications. |
| `stanza/groups/link_generated.rs` | 54 | 0 | F with group notifications. |
| `stanza/groups/link_normalized.rs` | 149 | 2 | F with group notifications. |
| `stanza/groups/normalization_conformance.rs` | 752 | 1 | F with group notifications. |
| `stanza/groups/normalization_warning.rs` | 164 | 3 | F with group notifications. |
| `stanza/groups/normalized.rs` | 607 | 10 | F with group notifications. |
| `stanza/groups/normalized_notification.rs` | 185 | 0 | F with group notifications. |
| `stanza/groups/suggestions_normalized.rs` | 358 | 4 | F with group notifications. |
| `stanza/groups/unlink_generated.rs` | 164 | 0 | F with group notifications. |
| `stanza/ib.rs` | 49 | 0 | C. Wire vocabulary and strict parse. |
| `stanza/message.rs` | 60 | 0 | C. Typed attribute parse and build. |
| `stanza/mod.rs` | 21 | 0 | F. Module list only. |
| `stanza/notification.rs` | 125 | 7 | P. Disappearing mode pinned. Timestamp pinned for values that parse. The now fallback is out. |
| `stanza/receipt.rs` | 581 | 18 | C for participants parse, simple id collection, the delivery decision on the candidate info record, and the feature-incapable downgrade. Receipt dispatch in the client stays out. |
| `stanza/relay_latency.rs` | 153 | 4 | C, with `PackedRelayLatency` from `types/relay_latency.rs`. |
| `stanza/wire_tags.rs` | 111 | 0 | C. Stanza tag and notification type vocabularies. Strict parse, no fallback variant. |

### Supporting files outside the two directories

| File | Status |
|---|---|
| `wacore/src/request.rs` (`InfoQuery`, `IqError`, envelope build and check) | C for the types and pure functions in the spec. Request id generation, sending, retries and timeouts are F. |
| `wacore/src/types/spam_report.rs` | C. Node build pinned through the spam report cases. |
| `wacore/src/types/relay_latency.rs` | C. Packed value pinned. |
| `wacore/src/types/events.rs` (connect failure reason and logout message records) | C. The two records named in the spec. The rest of the file is F. |
| `wacore/src/types/presence.rs` (`ChatActivity` serde names) | F. Serde names are not pinned. Wire child nodes are pinned. |
| `wacore/binary` node and JID values | P. Parsed through the candidate string attribute model. Binary wire encoding stays parcel 1. The diagnostics node summary used in `Disconnected` messages is F. |

## Pinned asymmetries

- Attribute lookups take the first match. Builders in the oracle keep insertion order. The candidate list model keeps both properties.
- JID valued attributes arrive rendered. `optional_jid` on a bad string gives absent. The errors list the oracle records for soft reads is dropped, as in parcel 7.
- `optional_u64` is a Rust `u64` parse. A leading `+` passes. A bad digit, empty string and overflow give absent. Callers turn absent into 0, a default variant, or the whole parse failure, per function.
- Media conn response parse skips a host that fails to parse. The extended response parse fails on the same host.
- Media conn sorting treats every non-primary host the same. `Other` hosts sort with fallback hosts.
- Dirty type parse keeps unknown strings, empty string included, in `Other`.
- Host type parse keeps unknown strings in `Other`. An absent type reads as primary in host parsers.
- Spam flow parse has no fallback variant. Unknown strings give absent in the candidate option form. The default is `MessageMenu`.
- Info bulletin, stanza tag and notification type parse have no fallback variant in the oracle. Unknown strings are errors there and absent in the candidate option form.
- Chatstate state projection is permissive. Unknown child tags and unknown media values fall back to Typing or Idle as the spec states.
- Chatstate source reads `participant` regardless of the `from` server. A user JID with a participant attribute parses as a group source.
- Notification timestamp falls back to now in the oracle. The candidate returns absent. No fixture pins a clock reading.
- Relay latency tries the normal attribute first. A bad normal value falls through to the xlatency try. A negative normal value parses as i32 and casts to u32 with wrap, so it wins over a good xlatency.
- Relay latency budget counts kept entries only. Invalid siblings do not spend it.
- The packed latency sentinel is the sign extended low 24 bits equal to 8388607. Raw values that differ above bit 24 still read by the same rule.
- Connect failure keeps an out of range reason code as `Unknown(code)`. A code that does not fit i32 gives absent.
- Envelope target attribute is written only when the target user is non-empty.
- Envelope error code casts the parsed u64 to u16 with wrap. Backoff over u32 max drops to absent instead of wrapping.
- Spam report parse reads string content only. A `report_id` child with bytes content gives absent.
- Newsletter channel groups that fail the JID equality check are skipped whole, including bad message children inside them. A group with a missing or bad `jid` attribute fails the parse before comparison.
- Message stanza optional JID attributes that fail to parse give absent. Required JID and string attributes fail the parse.

## Replicas cross-validated (extractor honesty)

- Notification timestamp. The extractor computes the candidate rule (a parseable u64 `t` at most 8210266876799, the millisecond range bound expressed in seconds) and asserts the oracle reading equals it for parseable cases and falls back to now within 5 seconds for the rest. Mismatch aborted the first extraction run and produced the range rule in the spec.
- The envelope target mapping in the targets check comes from the generated constants in `iq/targets.rs` and the mapping in the group IQ test in `iq/groups.rs`. The extractor records the constant values from the oracle. The mapping itself (main server to empty PN, group server to empty group, group target to the group) is read from that test and pinned as data.
- `extract_content_bytes` and `extract_content_uint` helpers in `iq/node.rs` are `pub(crate)` in the oracle, so the extractor cannot call them. The candidate functions follow the source formula in the spec. The runner invariant and candidate tests pin the formula values. No fixture case calls them through the oracle.
- The receipt delivery decision reads a candidate info record. The extractor builds the oracle `MessageInfo` from the same fields and asserts the spec formula (empty id, status chat user, newsletter early-out, then peer, not-from-me, or self-fanout with the recipient, group, status and newsletter exclusions) equals the oracle `should_send_delivery_receipt` result on every case. Mismatch aborts extraction.
- Newsletter channel equality uses oracle `Jid` equality in the extractor. The device channel case pins that a device bearing channel JID does not equal the bare channel.
- The IqError diagnostic text forms (ProtocolText atoms and the Disconnected node summary) are recorded in the fixtures as provenance. The runner pins codes and structured fields for those constructs and does not assert the diagnostic text. See Declared gaps.

## Declared gaps

- Group notifications and normalized group actions. Slice 4b, sealed separately after group IQ slice 4a. Group IQ itself is PUBLIC_SPEC section 18.
- Call and group call stanzas. VoIP surface.
- AB props, props catalog and MEX operations. Generated tables plus the stream reader.
- Usync, prekeys IQ, privacy, blocklist, bot list, business profile, contacts profile picture.
- Trusted contact token wrappers that read the current time. The `_at` forms with an explicit instant are pinned.
- Contextual response contracts and the passive contextual parse.
- Device and business notification stanzas, receipt handling.
- Request id generation, sending, retries, timeouts and the `Disconnected` node summary text.
- The ProtocolText diagnostic rendering inside `IqError.ServerError` and `IqError.UnexpectedResponseType` messages and debug text (known protocol atoms from the token dictionary, short numeric normalization, or `other(len=N)`). Candidate renders those fields plainly. Checks pin codes and structured fields for the affected constructs.
- Serde forms for `ChatActivity` and other records. JSON names are not wire behavior.
- Oracle panics. None are pinned.

## Remaining slices in order

1. Group IQ specs (`iq/groups.rs`). Slice 4a, PUBLIC_SPEC section 18.
2. Group notification stanzas (`stanza/groups.rs`), with normalization, conformance, create, link, unlink and suggestion siblings as needed. Slice 4b, sealed separately after slice 4a.
3. Device notification, business notification and receipt stanzas.
4. Privacy settings, blocklist, contacts profile picture.
5. Prekeys IQ and usync.
6. AB props and props stream reading, then MEX response parse.
7. Bot list, business profile, contextual contracts.
8. Call and group call stanzas.

## Slice status

Slice 1 sealed the foundation, the small specs, chatstate and the small stanza parsers. Slice 2 adds trusted contact tokens. Slice 3 adds receipt helpers. Slice 4a adds group IQ under PUBLIC_SPEC section 18. Slice 4b, group notifications, is declared next and stays out of slice 4a. The candidate in `parcels/parcel8-iq-stanza` passes the sealed checks through `checks/run_checks.py`, plus its own tests. The slices marked F above stay out of this parcel and are named in Remaining slices.
