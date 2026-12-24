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

## Slice 10d: mobile, history sync and media pure models

Same oracle pin and rules. Pure models only: no HTTP, inflate,
protobuf walk, cipher stream, token derivation, or handshake.
Timestamps are caller-supplied; the one live form needs
`std.sys.Clock`. The history record visitor is a service effect.

### Mobile environment (`mobile/environment.rs`)

`MobileConfigurationError` variants `InvalidEnvironment
InvalidRegistrationEndpoint InvalidTcpEndpoint InvalidTrust
EnvironmentMismatch` with the oracle messages; errors never carry
endpoint or credential contents. `RegistrationEndpoint` requires
HTTPS (explicit `for_test_http` allows HTTP), a portable host, no
userinfo, no empty or zero port, no query or fragment.
`TcpEndpoint` requires a nonzero port and a portable host with no
whitespace, control, `/ \ @ ? #`, or port syntax; IPv6 literals keep
brackets. Portable host: reg-name of ASCII alphanumerics, `.`, `-`,
`_`, or an IPv4/IPv6 literal; IPvFuture and percent/sub-delimiter
syntax are rejected. `MobileTrust` rejects an all-zero key.
`MobileEnvironment` id is 1-128 chars of alphanumerics, `-`, `_`,
`.`; its binding is SHA-256 over the domain
`whatsapp-rust/mobile-environment/v1`, length-prefixed id,
registration URL and TCP host, big-endian port, then both trust
keys. A bound value reads back only under the same binding, else
`EnvironmentMismatch`. Heap bytes are the three string lengths.

### Mobile registration (`mobile/registration.rs`)

`RegistrationIdentity` is SHA-256 over
`whatsapp-rust/mobile-registration-identity/v1` and the two public
keys. Operations `CheckAccount RequestCode SubmitCode
SubmitChallenge SubmitPin SubmitConsent`; consent requirements
`DateOfBirth AppStoreAge ParentOrGuardian Unspecified Unrecognized`
with snake_case serde names. `RegistrationPolicy` rejects zero
attempts or timeout. Stages `Ready InFlight AwaitingCode
AwaitingChallenge AwaitingPin OutcomeUnknown Verified Registered
Rejected AwaitingConsent`; outcomes mirror them plus `RetryAfter`.
The workflow is a pure state machine over explicit milliseconds:
`begin` checks clock, cooldown, allowed operation per stage, attempt
budget, and deadline overflow, in that order, and consumes budget
even if unsent; `complete` requires the matching token (late
completion after `OutcomeUnknown` still works), `RetryAfter` and
consent delays set the cooldown with overflow checks;
`await_external_code` only from `Ready` outside cooldown and spends
no attempt; `abandon_unsent` only from `InFlight` with the matching
token and never refunds budget; `expire` moves a due `InFlight` to
`OutcomeUnknown`; `restore` rejects foreign environment/identity,
bad schema, policy, attempt counts, retry stages, and pending
tokens, and restores in-flight as `OutcomeUnknown`, never a resend.
Verified checkpoints issue a commit token; only that exact token
confirms `Registered`. Attempt context is SHA-256 over
`whatsapp-rust/mobile-registration-attempt/v2`, environment,
identity, and run id. Errors carry the oracle messages.

### Mobile session models (`mobile/session.rs`, `store/mobile_session.rs`)

`MobileSessionError` taxonomy with oracle messages; profile and
certificate errors carry the field name. `MobilePlatform` maps to
protobuf names `ANDROID SMB_ANDROID IOS SMB_IOS` and companion
platform names `ANDROID_PHONE IOS_PHONE`. `MobileAppVersion` is
3-5 dot-separated decimal components, total length at most 64,
first component nonzero; display joins with dots. Device profile
text fields are required or optional as in the oracle, each
non-blank after trim, at most 256 bytes, no control characters;
`device_type`, when present, is `PHONE`. Companion installation
binding is SHA-256 over
`whatsapp-rust/mobile-companion-installation/v1` with presence byte
and length prefix per identifier. Login options validate only
`push_name` text; username zero and nonzero device are rejected.
Noise prologue is `W A 5 <dictionary>`. Certificate expiry policy:
missing expiry fails under `Required`, present expiry at or before
now is expired. Stored platform/role serde names are snake_case.
`MobileSessionBinding` schema 1: primary carries no companion
state, companion requires a nonzero installation hash and carries
no primary state, credential fields are at most 65536 bytes and
optional ones nonempty when present; debug is redacted. Primary PN
is a bare `Pn` JID, 1-15 digits, first digit nonzero; companion PN
adds a device 1-255 and rejects hosting.

### History sync models (`history_sync.rs`, `sync_engine/history.rs`)

`HistorySyncError` taxonomy with oracle messages;
`HISTORY_SYNC_MAX_DECOMPRESSED` is 64 MiB. `HistoryLidMapping`
dedupe: bulk outranks conversation, first occurrence wins within a
source, conflicts on either LID or phone collapse, order otherwise
preserved. `SecretBytes` is inline up to 32 bytes, heap above;
equality is by content. Message-secret and TC-token records keep
the oracle fields; TC-token inline capacity is 32. Own pushname:
bare user or PN-family JID matches, the `-` sentinel means absent.
The record visitor is a service effect (`visit` returns retained
count, `reserve`, `retained_item_size`, plus a layer `count`) with
a counting layer.
Recovery `Session` stops on shutdown, `Durable` on permanent stop;
admission rejects when skipped or policy rejects; publication
receipt is `Parsed` for durable, `Captured` for session with chunk
capture, else `BeforePayload`. Activity accounting saturates,
peaks survive reset, generation guards resize and release, and
release reports whether the last task drained.

### Media models (`download.rs`, `upload.rs`, `media_retry.rs`)

`MediaType` seventeen variants with the oracle HKDF info, MMS
type, upload path, and encryption table; only product catalog
image and newsletter music artwork are unencrypted. Sidecar
selection is audio/ptt/video/gif. `encrypted_len` is
`(len / 16 + 1) * 16 + 10`. Preparation, decryption, encryption,
mobile HTTP profile, and media-retry error taxonomies carry the
oracle messages; debug forms redact media keys and retry secrets.
Default media hosts are `mmg.whatsapp.net` then
`mmg-fallback.whatsapp.net`. Downloadable encryption: music artwork
always, newsletter artwork never, otherwise key presence. Media
retry HKDF info is `WhatsApp Media Retry Notification`, IV size
12; error code 2 is `NotFound`, 3 is `DecryptionError`, anything
else `GeneralError`; result type `SUCCESS` requires a direct path,
`NOT_FOUND` and `DECRYPTION_ERROR` map directly, anything else is
`GeneralError`; the returned stanza id must be present and equal.
