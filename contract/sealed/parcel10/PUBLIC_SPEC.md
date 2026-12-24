# Parcel 10 slice 10a public spec: core types and store models

Oracle: whatsapp-rust `162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`.
Blood 0.0.22, std only, every file under 800 lines, namespace
`parcel10_core`. Pure cores take explicit inputs and fail with typed
errors; live forms need `std.sys.Clock`; the cache is a service effect.
Appstate is parcel 9 and stays out: no `AppSyncStore`,
`AppStateSyncKey`, WASA roots, or labels.

## JID and Signal addresses (`types/jid.rs`, `wacore/binary/src/jid.rs`)

`Server` variants `Pn Lid Group Broadcast Newsletter Hosted HostedLid
Messenger Interop Bot Call` with wire names `s.whatsapp.net lid g.us
broadcast newsletter hosted hosted.lid msgr interop bot call`.
`c.us` parses to `Pn` and never renders back. Agent renders only
outside `Pn/Lid/Hosted/HostedLid`; identity ignores it there.
`user_server` maps hosted to the account server; `with_hosting`
selects the hosted variant inside the PN/LID families only.
`carries_phone_number` is `Pn/Hosted/Messenger/Interop`.

`Jid { user, server, agent, device, integrator }`, `make_jid`,
`parse_jid` failing `JidError`, `empty_jid`, `render`, `phash_form`
(`user.0:device@server`), family and kind predicates, `is_hosted`
(device 99 or hosted server), `is_bot`, `identity_agent`,
`with_device`, `with_device_hosting`, `to_non_ad`, `to_user_jid`,
`non_ad_string`, `is_same_chat_as`, `jid_eq`, `jid_same_user`,
`jid_matches_user_or_lid`.

Signal address is `user[:device]@server` with `s.whatsapp.net`
mapped to `c.us`; protocol address appends `.0`. Constants
`DEFAULT_USER_SERVER`, `LEGACY_USER_SERVER`,
`SIGNAL_ADDRESS_CAPACITY` 64, `SIGNAL_DEVICE_ID` 0,
`protocol_address_len_hint` is user + server + 9.

Scoped sessions: status appends `_status` unless the name ends
`@hosted` or `@hosted.lid`; PQ appends `_pq` only to a plain `@lid`
name whose device is not 99. `pq_send_name` also refuses hosted and
bot devices. Base-name recovery mirrors both, PQ first, and a `_pq`
on a PN name is not a PQ session. `scoped_session_names` is status
then PQ. `adv_account_jid` drops device and hosting.
`cmp_for_lock_order` orders by account-family mapped server, user,
device, then actual mapped server, returning -1, 0, or 1.
`sort_dedup_by_user` keys on user and server (server order is the
enum declaration order); `sort_dedup_by_device` keys on user, server,
device, integrator, and `identity_agent`. Sender-key name is
`group_render:sender_protocol_address`.

## Central types

`LearningSource`: eleven variants, wire names `usync`,
`peer_pn_message`, `peer_lid_message`, `recipient_latest_lid`,
`migration_sync_latest`, `migration_sync_old`, `blocklist_active`,
`blocklist_inactive`, `pairing`, `device_notification`, `other`.
`parse` maps unknown to `Other`; `parse_known` does not.
`LidPnEntry { lid, phone_number, created_at, learning_source }`,
timestamped constructor pure, live constructor needs
`std.sys.Clock`, heap bytes are the two string lengths.

`PresenceStatus` `available`/`unavailable`. `ChatActivity`
`Typing/RecordingAudio/Idle`, serde `typing`/`recording_audio`/`idle`,
default `Idle`, stanza tag `composing` (media `audio` for recording)
or `paused`. `ReceiptType` keeps wire and serde names apart: wire
`delivery sent sender retry enc_rekey_retry read read-self played
played-self server-error inactive peer_msg hist_sync`, empty wire is
`Delivered`, unknown wire is `Other(payload)` verbatim; serde names
are the variant names and `Other` keeps its payload even when it
collides with a known name.

`wire_enums.rs`: `StanzaMessageType` and `EncMediaType` keep unknown
values verbatim in `Unknown`; `PollType` is closed; `DecryptFailMode`
defaults `Show`, `MemberAddMode` defaults `AdminAdd`,
`MemberShareHistoryMode` defaults `AdminShare`,
`DisallowedListAction` defaults `Add`, `GroupParticipantType`
defaults `Participant`. Variant and wire tables are the oracle file
verbatim. Receipt mode bits are 1, 2, 4.

`MessageSecret` is exactly 32 bytes; invalid length fails
`InvalidMessageSecret` carrying only the length, message
`message secret must be 32 bytes, got N`; debug form is
`MessageSecret([REDACTED])`; byte access is explicit.

## Store models (`store/error.rs`, `cache.rs`, `traits.rs` models)

`StoreError` variants `Io Serialization Validation
InvalidMessageSecret Connection Database RetriesExhausted Migration
InvalidConfig DeviceNotFound` with the oracle display messages.
Busy-or-locked classification walks an explicit `ChainLayer` list:
retries-exhausted is true; database and connection layers descend
without checking their own message; another store error is false and
overrides earlier text; opaque layers accumulate a case-insensitive
`busy`/`locked` substring test.

`CacheStore` is a service effect (`get_at`, `set_at` with optional
TTL seconds, `delete`, `clear`, `entry_count`) with an in-memory
layer. Expiry is pure: `cache_expiry_at(now, ttl)`, expired when
`now >= expires_at`; no TTL never expires. Live forms need
`std.sys.Clock`. `CacheError` carries the inner message.

`PackedPreKeys::new` rejects empty ends, a zero first end,
non-increasing ends, a last end past the bytes, and IDs past `u32`,
failing `Validation("invalid packed prekey batch")`. Records are
consecutive IDs over byte ranges; removal marks a record and reports
whether it was live; sparse compaction rewrites the payload when live
bytes are at most half; heap bytes are payload plus 4 per end.
Out-of-range `packed_get` is `None` here where the oracle indexes and
panics; that divergence is declared in `coverage.md`.

`KyberPreKeyRow` debug redacts the record. `KyberSetPlan` is three
`u32` fields. `StoredMessageSecret` filters a zero timestamp to
unknown and validates stored bytes into `InvalidMessageSecret`.
`LidPnMappingEntry` and `TcTokenEntry` are plain records.
`MsgSecretEntry` identifiers are canonical non-AD strings; expiry
merge keeps `0` (never) over any deadline, otherwise the later;
timestamp merge is the later value. `DeviceInfo` packs device,
optional key index (zero is not absent), and hosted flag.
`DeviceListRecord` heap bytes are user length plus 8 per device plus
phash length. `AdvEncryptionType` is `E2ee` 0, `Hosted` 1,
`NonE2ee` 2; `DeviceAccountTypeUpdate` is `Preserve`, `Store`, or
`Clear`. Pending-inbound revision is the SHA-256 of the exact bytes
or missing; mutation is `Applied` or `Conflict`.
`pending_group_sender` enforces the 128 byte and 400 sender bounds
and the oracle validation messages, selecting the unique spelling
whose non-AD form matches the sender. `StoredLinkPreviewSettings`
keeps the older-write guards, support bits, and bootstrap flag; state
transitions return the new state and whether the write applied.

Later parcel 10 slices own the async store traits, `Device`,
commands, persistence, backends, send, mobile, history sync, media,
and the session and sync engines.

## Slice 10c: send path pure core

Same oracle pin and rules. Encryption, session stores, stanza node
building over proto messages, transport, and async orchestration
stay out. Every error enum carries `code` (the variant name) and
`message` (the oracle display text, verbatim including its spacing
asymmetry in `PrimaryIncomplete`); inner sources are carried as
their message strings.

### Send models (`send.rs`, `send/dm.rs`, `send/group.rs`, `send/peer.rs`, `send/status.rs`)

Stanza constants `ENC_VERSION "2"`, message types `text media
reaction poll event pay`, enc types `msg pkmsg skmsg`, and
`PQ_SESSION_TYPE "pq"`. `StanzaType` wire table is those message
types. `CiphertextKind Whisper PreKey SenderKey Plaintext` extracts
to `("msg", false)`, `("pkmsg", true)`, or nothing for the last two.
`AddressingMode Pn Lid` wires `pn`/`lid`, unknown defaults `Pn`.
`MessageCategory Empty Peer Other(s)` wires `""`/`peer`/verbatim and
parses with the fallback preserved.

`RecipientFanout { addressed, encrypted, skipped_primary,
had_unregistered_device }`, default all zero/false, partial when
`encrypted < addressed`. Error taxonomies: `NoRecipientDeviceError`,
`DmStanzaError`, `SessionPreflightError` (restore message ignores
its source), `PeerStanzaError`, `GroupStanzaError`,
`RequiredDistributionCause`, `PairwiseRetryError`, and
`PrimaryDeviceRejected { code }`. `SenderKeyDistributionPolicy`
defaults `BestEffort`.

`partition_dm_devices(devices, own, own_lid)` removes the exact
sending device (same user and device as own or own LID), then
partitions recipient devices before own-other devices with the
oracle unstable swap order preserved exactly; recipient membership
is user equality against own or own LID, server-blind.
`retain_skdm_distribution_targets` drops the exact sender (user and
device) and hosted devices. `retain_reportable_sender_key_devices`
keeps every companion and only encrypted primaries, and is identity
when the counts already match. `build_group_phash_set` drops hosted
devices, appends the sending device when no user+device match is
present, and sort-dedups by device. `participant_list_hash` sorts
the phash forms, SHA-256 over the concatenation, and renders `2:`
plus the first six digest bytes as eight standard base64 characters;
it fails `ParticipantHashError.InputTooLarge` past a `u32` arena.
`validate_bcl_hash` recomputes and compares, empty set included.
`group_delta(old, fresh)` keeps fresh devices whose user, server,
and integrator were already present but whose exact device was not.
Stale-user selection: no unregistered device means no stale users;
named rejected devices are the only suspects, otherwise the
unencrypted distribution remainder is; LID mode also emits the PN
alias user when the mapping names a PN. The candidate returns the
sorted unique users where the oracle collects a hash set.
`assemble_status_participants` dedups resolved recipients by user
keeping the first, fails `StatusRecipientsError.Empty` when none
resolve, and anchors the own LID non-AD form when absent.

Pairwise retry: a pairwise user is a non-empty `Pn Lid Hosted
HostedLid Bot` JID. Route validation checks the encryption target
first, then the destination shape: direct destinations and
recipients are pairwise users; participant destinations are groups
(addressing mode required) or broadcast lists (mode forbidden; a
status broadcast is not a broadcast list, so it is an invalid
participant destination), and the participant is a pairwise
user. Request validation checks empty message id, then retry count
at or above 5, then the route.

### Retry core (`protocol/retry.rs`, `src/retry.rs` evidence)

Constants `MAX_RETRY_COUNT 5`, `MIN_RETRY_COUNT_FOR_KEYS 2`,
`MIN_RETRY_FOR_BASE_KEY_CHECK 2`, recreate timeout 3600 seconds.
Count parsing follows JS `parseInt`: skip JS whitespace (Unicode
`White_Space` plus U+FEFF, minus U+0085), optional sign, longest
ASCII digit run. `parse_retry_count`: missing is admitted 0, a
present value with no digit run is refused, negative admits 0, at
or above 5 is refused however wide. `parse_sender_retry_count`
folds refused to 5 and malformed to 0. Diagnostic buckets keep
absent and malformed apart, labels `absent malformed 0 1 2 3 4 ge5`.
`session_recreation`: no session is `Missing`; below count 2 or
inside the hour since the last recreation is nothing; otherwise
`Expired`, boundary inclusive. The live form needs `std.sys.Clock`.
Registration mismatch needs a non-zero stored id that differs.
Registration id parsing is big-endian, 1-3 bytes left-padded, empty
or over 4 bytes rejected. Base-key action is keep below 2, save at
2, check above. `RetryReason` codes 0-13 with the oracle labels;
unknown codes parse to nothing. Keys are included at count 2 or
above, or when forced or stateless; the reason never matters.
Unknown-device retries drop even when they carry keys. Receipt meta
mode is present only when non-zero.

Group audience envelope: `[0, 6][u32 BE count]` then per device
`[u8 len][rendered JID bytes]`, exact devices deduplicated in first
order, payload unchanged after. Stripping and point-hit validate
entry bounds; truncated or legacy bytes are absent evidence, and a
hit needs the exact listed device, not a sibling device of the same
user. Group retry authorization: empty or hosted requesters and
the sending device never pass; another verified own device passes
without evidence; otherwise the exact audience hit, content-bound
evidence, and current participation (user+server match) must all
hold, and missing routing never authorizes.

### Receipt models and nack (`src/receipt.rs`, `protocol/nack.rs`)

`ReceiptVisibility AccountPrivacy Visible SelfOnly` defaults
`AccountPrivacy`. Self-only decision: newsletters always; account
privacy hides only non-group chats when the account hides; visible
never; self-only always. Read and played types follow that
decision. Aggregate receipts chunk at 256 ids. A peer thread is not
group, status broadcast, or newsletter. A receipt user is a
non-empty PN- or LID-family JID. Sender alt keeps a PN only for a
non-empty LID-family sender. Simple receipt addressing: status
broadcast keeps the status chat, filters the recipient to receipt
users, and folds read/played to self forms for own authors; a
non-own author is as-received; own-authored non-read/played types
(retry included) are as-received; own read/played on a group keeps
the group chat and drops the recipient, on a DM moves to the
recipient peer thread non-AD, and a missing or non-peer recipient
leaves the receipt as-received. Delivery receipt type: peer
category is `peer_msg`, else self-fanout is `sender`, else inactive
non-status is `inactive`, else absent. The delivery model addresses
group/status chats to the chat with the sender as participant, DMs
to the sender device, and carries the recipient only for non-peer
self-fanout.

`NackReason` codes are the oracle table, 421 is
`StaleGroupAddressingMode`, unknown numeric codes are preserved.
Nack class gate: `UnrecognizedStanza` allows any tag, others only
`message status notification receipt`. The `failure_reason` meta
exists only for `InvalidProtobuf` with a code.

### Ack settlement: phash bind (#2498) and 421 (#2388)

`ack_decision` is the pure decision over explicit ack attributes
(`code`, `error`, `phash`, expected phash, group snapshot present,
scheduled, scheduled DM, generation matches, id present, DM device
set present), returning verdict, SKDM confirmation, cleanup
pending, and rollback-waiting flags. Code takes precedence over
error. A 420/421 group rejection rolls back: no bind, no
confirmation; scheduled waits for the rollback, a missing group
snapshot or stale generation is unconfirmed and pends cleanup
(except the scheduled no-snapshot shape, which pends nothing). A
missing phash settles nothing and binds nothing. An agreeing ack
binds group audience evidence only with a group snapshot, no code,
no error, and an id; confirmation of SKDM delivery happens for any
group ack with a phash and no code or error, match or mismatch. A
mismatch never binds: it repairs the group message, or the DM
delta, or falls to mismatch handling, and a stale generation
repairs nothing. Scheduled DM acks repair only on a present,
disagreeing phash with an id. `SendSettlement` is the service
effect that records a decision, with a memory layer; confirmation
records before the verdict action, and a nothing verdict with no
confirmation records nothing.
