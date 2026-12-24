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

## Slice 10b: store effects, device, commands, persistence, pure backends

Oracle pin and rules as above. Appstate stays parcel 9: no
`AppSyncStore`, `AppStateSyncKey`, WASA roots, labels, or business
directory. Async traits become Blood service effects: operations
`needs { SignalStore }` (etc.) and `fails { StoreError }`. Pure
cores take explicit clock and key-material inputs; live forms need
`std.sys.Clock`. Timestamps the oracle reads from a wall clock are
explicit `*_at` inputs here.

### Device (`store/device.rs`)

`DeviceKeyPair { public_key, private_key }` (32 bytes each);
`key_pair_serde_bytes` is private then public (64 bytes) and
`key_pair_from_serde_bytes` rejects other lengths with
`Validation`. `AppVersion { primary, secondary, tertiary }`,
`app_version(p, s, t)`, `wa_web_version()` is 2.3000.1054751086,
`default_os()` is `rust`, `default_device_props_version()` is
0.1.0. `HistorySyncConfig` carries the twelve support booleans;
`default_history_sync_config()` sets every one. `DeviceProps
{ os, version, platform_type, require_full_sync,
history_sync_config }` are all optional; `default_device_props()`
is os `rust`, version 0.1.0, platform 0, full sync false, default
history config. `DevicePropsOverride` has the same five optional
fields; builders `with_os`, `with_version`, `with_platform_type`,
`with_require_full_sync`, `with_history_sync_config` set one field
and preserve the rest; `is_empty` when all are absent.
`apply_device_props_override` replaces only present fields.

`CachedNoiseCert { key, not_before, not_after }`;
`CachedServerCertChain { intermediate, leaf, signature_verified }`;
the from-verified constructor marks verified, the legacy
constructor does not. `ServerClientExpiration { expires_at,
version }`, minimum notice 259200 seconds.
`client_expiration_decide(current, t, now_secs, version)`:
no `t` clears; a held record for another version is absent; `t`
at or after the held deadline is unchanged; otherwise set to
`max(t, now + 259200)` scoped to `version`.
`client_expiration_held_for` and `applies_to` scope by version.
Update codes are `Set`, `Clear`, `Unchanged`.

`Device` fields: `mobile_session` (opaque token string),
`pn`, `lid`, `registration_id`, `noise_key`, `identity_key`,
`signed_pre_key`, `signed_pre_key_id`, `signed_pre_key_signature`
(64 bytes), `adv_secret_key` (32 bytes), `account` (opaque proto
bytes), `push_name`, `app_version_primary/secondary/tertiary`,
`app_version_last_fetched_ms`, `device_props`, `client_profile`
(opaque name), `edge_routing_info`, `props_hash`,
`next_pre_key_id`, `first_unupload_pre_key_id`,
`server_has_prekeys`, `nct_salt`, `nct_salt_sync_seen`,
`status_privacy` (opaque proto bytes), `server_cert_chain`,
`login_counter`, `lid_migrated`,
`last_signed_pre_key_rotation_ms`, `server_client_expiration`,
`read_receipts_disabled`. `device_new_at(now_ms,
registration_id, noise, identity, signed, signature, adv_secret)`
defaults: no session, pn, lid, account, edge routing, props hash,
salt, status privacy, cert chain, or expiration; signed prekey id
1; push name empty; app version the WA Web version, fetched 0;
default props; profile `web`; next prekey id 1, first unupload 0;
no server prekeys; salt sync unseen; login counter 0; not
LID-migrated; rotation stamp `now_ms`; read receipts enabled.
`device_is_registered` is pn present. `device_set_props` applies
an override; `device_set_client_profile` replaces the name.
`mobile_identity_hash` is SHA-256 of
`whatsapp-rust/mobile-registration-identity/v1` then identity
public key then noise public key. `companion_registration_data`
fields: `e_regid` registration id big-endian, `e_keytype` `[5]`,
`e_ident` identity public key, `e_skey_id` low three bytes of the
signed prekey id big-endian, `e_skey_val` signed public key,
`e_skey_sig`, `build_hash`, `device_props` passthrough.
`device_summary(device)` is a canonical one-line summary of the
scalar fields for tests. Live key generation, client-payload
protobuf assembly, and mobile-session validation stay out.

### Commands (`store/commands.rs`)

`DeviceCommand` variants: `SetId(Option<Jid>)`,
`SetMobileSessionBinding(str)`,
`CompleteMobileRegistration(str, Jid, Option<Jid>)`,
`SetLid(Option<Jid>)`, `SetPushName(str)`,
`SetAccount(Option<Vec<u8>>)`, `SetAppVersion(AppVersion)`,
`SetDeviceProps(DevicePropsOverride)`, `SetClientProfile(str)`,
`SetPropsHash(Option<str>)`, `SetPreKeyWatermarks(u32, u32)`,
`SetAdvSecretKey([u8; 32])`, `SetNctSalt(Option<Vec<u8>>)`,
`SetNctSaltFromHistorySync(Vec<u8>)`,
`SetStatusPrivacy(Vec<u8>)`,
`SetServerCertChain(CachedServerCertChain)`,
`ClearServerCertChain`, `IncrementLoginCounter`,
`SetLidMigrated(bool)`,
`SetServerClientExpiration(Option<ServerClientExpiration>)`,
`SetSignedPreKey(DeviceKeyPair, u32, [u8; 64], i64)`,
`SetSignedPreKeyRotationBaseline(i64)`,
`SetReadReceiptsDisabled(bool)`.
`apply_command_to_device_at(device, command, now_ms)` is the pure
transition: mobile registration sets binding, pn, and lid together;
app version stamps `app_version_last_fetched_ms` with `now_ms`;
`SetNctSalt` also marks sync seen; the history-sync salt applies
only when non-empty, sync unseen, and no salt held; login counter
saturates at the i32 maximum; signed prekey sets key, id,
signature, and rotation stamp together; the baseline sets only
the stamp. `apply_command_to_device` needs `std.sys.Clock`.
`device_command_debug` redacts mobile binding, adv secret, status
privacy, and signed-prekey key material; other variants render
their payload, JIDs rendered, absence as `None`.

### Store effects (`store/traits.rs`)

Services `SignalStore`, `ProtocolStore`, `DeviceStore`,
`MsgSecretStore`; every operation fails `StoreError` except the
`supports_*` probes. `Backend` is their composition (no appstate
member). Signal operations: identity put/load/batch-load/delete,
session get/put, atomic Kyber retirement put, has-session,
has-signal-state and address enumeration per user, prekey
store/load/mark-uploaded/remove/max-id, signed prekey
store/load/load-all/remove, sender key put/get/delete, and the
Kyber family (store, load, mark uploaded, remove, latest
last-resort, reserve ids, set plan load/store, pq migrated
load/store). Protocol operations: sender-key device tracking
(get/set/clear group/delete rows/clear all), LID-PN mappings
(get by lid, get by phone, put, get all), base keys (save at,
has-same, delete, delete expired), device registry (update,
get, account-type probe/read/update, delete), group metadata
and retirement intent (put/get/clear with token), TC tokens
(get/put/delete/all jids/delete expired/touch sender/store
received), sent messages (store at, store scheduled at, get,
take, delete expired), pending inbound (store at, get, delete,
delete expired, bounded read, bounded group read, conditional
replace at, insert-batch probe and operation, conditional
delete, conditional batch delete). Device operations: save,
initialize mobile, load, link-preview load/save, exists, create
at, snapshot, resource report, maintenance. Message-secret
operations: put batch (returns count), get stored, delete
expired. `PendingInboundRow/Key` are chat/sender/id (row adds
message bytes); `PendingInboundPayload` and
`PendingInboundRecord` carry bytes plus the revision of those
bytes. `StorageResourceReport { memory_bytes, pages }` optional.

Oracle defaults are derived helpers, named `*_default` where they
encode a trait default: batch writes loop in order and stop on
the first error; batch reads return only present rows (identities
batch-load default is absent, meaning no batch read);
`has_session` derives from get; has-signal-state default is
conservatively true; address enumeration default fails closed
with an `Io` unsupported message; atomic retirement default
fails `Io` `backend does not store Kyber prekeys` when consumed
ids are non-empty and otherwise batch-puts sessions; Kyber
defaults report unsupported, load nothing, reserve and mutate
fail with that message, set-plan store fails only when a plan is
present, pq-migrated load is false; account-type defaults report
unsupported and unknown, typed updates drop the type, and the
batched typed update validates equal counts first with
`device list and account type counts differ (records: N,
updates: M)`; group metadata defaults are absent/no-op;
retirement intent defaults fail `Io`
`group retirement intent unsupported`; expired base-key and
pending sweeps default to zero; pending operations default fail
`Validation` with the durability-hook message, conditional batch
delete default is absent, pending batch store/delete loop;
scheduled sent default reads first, then stores; mobile init and
link-preview save defaults fail `InvalidConfig` with the oracle
messages, link-preview load default is absent, snapshot and
maintenance defaults succeed, resource report default is all
absent; message-secret single put is a batch of one with no
expiry, byte get derives from stored get, WASA root defaults
report unsupported and fail `Validation`.

### Persistence (`store/persistence.rs`)

`persistence_init_decision(exists)` is `LoadOnly` when a row
exists, else `CreateThenLoad`. `PersistenceState { device,
dirty, notify_count }`; processing a command applies it, marks
dirty, and notifies once; marking dirty does the same without a
command. `persistence_save_decision(state, save_succeeds)`
attempts only when dirty: success clears dirty, failure keeps
dirty for retry, clean state attempts nothing.
`persistence_load_decision(loaded, fallback)` picks loaded when
present. `persistence_snapshot_decision(enabled)` is
`save-then-snapshot` or `warn-disabled-ok`. Background saver,
runtime, and shutdown stay out.

### In-memory backend (`store/in_memory.rs`)

One shared state cell, `memory_backend()`, with a `Memory` layer
per store service over `cell.share()`. Semantics follow the
oracle: identities and sessions keyed by address; prekeys ignore
the uploaded flag and marking uploaded never resurrects a deleted
row; packed batches store every record; max prekey id is 0 when
empty; signed prekeys replace by id and load-all keeps insertion
order; Kyber store is all-or-nothing on id conflict with a
different record (`Io`, `kyber prekey id N is still in use`),
same-record restock is a no-op keeping the stored row, inserted
rows start not uploaded, marking uploaded never resurrects,
latest last-resort is max by creation then id among matching
uploaded flag, id reservation starts at 1, wraps modulo
16777215, rejects 0 and counts at or above the limit, set-plan
store requires the reservation state row, pq-migrated store
clears the set plan; atomic retirement stores sessions and
removes consumed one-time Kyber keys, keeping last-resort keys;
signal-state and enumeration match `user@` or `user:` prefixes
across sessions, identities, and sender-key tracking.
Sender-key tracking is per group map; row deletion spans groups.
LID-PN put maintains the phone reverse index and drops a stale
reverse entry. Base keys keep save time; expiry deletes strictly
before cutoff. Device lists preserve/store/clear account type as
directed and delete clears both. Group metadata blob and
retirement token clear independently; token clear only on match.
TC token expiry keeps a row while either window is live; touch
advances sender time by max and inserts a byte-less placeholder
stamped with the sender time; received store is newer-wins,
placeholder always accepts, sender time preserved. Sent messages
take atomically, scheduled store stamps `max(now, scheduled)`,
expiry deletes strictly before cutoff, cap 4096 trims oldest to
3072 before insert. Pending inbound conditional replace/delete
compare revisions (identical replacement is applied), bounded
reads fail `Validation` past the byte limit with
`pending inbound length N exceeds limit M`, group bounded read
selects the unique sender spelling, expiry deletes strictly
before cutoff. Message secrets merge expiry and timestamp on
conflict, count every entry, expiry deletes non-zero deadlines
at or before cutoff, cap 8192. Device save/load/exists; create
returns ids from 1 and materializes a default device only when
absent; mobile initialize requires an empty namespace and a
binding token, else `InvalidConfig`; link-preview settings
roundtrip; resource report counts rows. Appstate tables, test
gates, and failure injection stay out.

### Signal cache pure core (`store/signal_cache.rs`)

Constants: default max entries 2000, recent removals 64, unlocked
cold-read attempts 2, eviction slack divisor 8 and floor 16,
bootstrap identity batch 100, identity change capacity 1024.
`signal_cache_high_watermark(max)` is
`max + max(max / 8, 16)`, saturating.
`user_of_protocol_address` strips a scoped-session suffix, then
cuts at the first `@` or `:`. `protocol_address_matches_user`
requires the user prefix followed by `@` or `:`.
`is_companion_identity_address(address, device_id)` is true for
scoped names, non-zero device id, or a PN/LID JID with device.
`UserIndexedCache` is a pure value: insert registers the entry
user, the user set is a superset (removals leave it, compact
rebuilds it), removal ring records the last 64 removed keys,
opaque removal (clear or retain that drops rows) invalidates
every older reader, `removed_since` is conservative past the
ring. `PendingWireGate` is an address set whose flag is
non-empty. `ByteCacheState` tracks entries, dirty, and deleted:
put marks dirty and un-deletes, delete marks deleted and
un-dirties, flush plan is dirty entries plus deleted addresses,
mark-flushed clears both sets, eviction past the high watermark
trims clean entries oldest-first back to max and never drops
dirty or deleted entries. Error models: session checkout,
guarded identity move codes, identity persistence, and flush
errors with the oracle messages. The async flush engine,
checkout, identity continuity journal, and durability chaos stay
out.

Derived and default helper names: `store_error_detail` returns the
inner detail string. Signal batch helpers are
`signal_put_identities_batch`, `signal_delete_identities_batch`,
`signal_put_sessions_batch`, `signal_get_sessions_batch`,
`signal_delete_sessions_batch`, `signal_has_session`,
`signal_store_prekeys_batch`, `signal_store_packed_prekeys`,
`signal_load_prekeys_batch`, `signal_remove_prekeys_batch`,
`signal_put_sender_keys_batch`, `signal_delete_sender_keys_batch`.
Signal defaults are `signal_default_supports_atomic_kyber_retirement`,
`signal_default_has_signal_state_for_user`,
`signal_default_get_signal_addresses_for_user`,
`signal_default_load_identities_batch`,
`signal_default_put_sessions_and_retire_kyber_prekeys`, and the
Kyber defaults `kyber_default_supports`, `kyber_default_store_prekeys`,
`kyber_default_load_prekey`, `kyber_default_mark_uploaded`,
`kyber_default_remove`, `kyber_default_load_latest_last_resort`,
`kyber_default_reserve_ids`, `kyber_default_load_set_plan`,
`kyber_default_set_set_plan`, `kyber_default_load_pq_migrated`,
`kyber_default_set_pq_migrated`. Protocol helpers are
`protocol_put_lid_mappings`, `protocol_update_device_lists`,
`protocol_get_devices_batch`, `protocol_get_tc_tokens`,
`protocol_store_pending_inbound_batch_at`,
`protocol_delete_pending_inbound_batch`,
`protocol_store_scheduled_sent_message_default`, and defaults
`protocol_default_supports_device_account_types`,
`protocol_default_supports_signal_address_enumeration`,
`protocol_default_get_device_account_type`,
`protocol_default_get_device_account_types`,
`protocol_default_update_device_list_with_account_type`,
`protocol_default_update_device_lists_with_account_types`,
`protocol_default_get_group_metadata`,
`protocol_default_put_group_metadata`,
`protocol_default_delete_group_metadata`,
`protocol_default_put_group_retirement_intent`,
`protocol_default_group_retirement_intent`,
`protocol_default_clear_group_retirement_intent`,
`protocol_default_delete_expired_base_keys`,
`protocol_default_delete_expired_pending_inbound`,
`pending_default_store_at`, `pending_default_get`,
`pending_default_delete`, `pending_default_read_bounded`,
`pending_default_replace_if_at`,
`pending_default_insert_batch_if_missing_at`,
`pending_default_delete_if`, `pending_default_delete_batch_if`.
Device defaults are `device_store_default_initialize_mobile_device`,
`device_store_default_load_link_preview_settings`,
`device_store_default_save_link_preview_settings`,
`device_store_default_snapshot_db`,
`device_store_default_resource_report`,
`device_store_default_maintenance`. Message-secret helpers are
`msg_secret_put_single`, `msg_secret_get_bytes`,
`msg_secret_default_supports_wasa_active_root`,
`msg_secret_default_get_wasa_active_root`,
`msg_secret_default_apply_wasa_root_update`.
Constants: `KYBER_PRE_KEY_ID_LIMIT`, `MAX_SENT_MESSAGES`,
`MAX_MSG_SECRETS`, `SIGNAL_CACHE_DEFAULT_MAX_ENTRIES`,
`SIGNAL_CACHE_RECENT_REMOVALS`,
`SIGNAL_CACHE_UNLOCKED_COLD_READ_ATTEMPTS`,
`SIGNAL_CACHE_EVICTION_SLACK_DIVISOR`,
`SIGNAL_CACHE_EVICTION_SLACK_FLOOR`,
`BOOTSTRAP_IDENTITY_BATCH_SIZE`, `IDENTITY_CHANGE_CAPACITY`,
`SERVER_CLIENT_EXPIRATION_MIN_NOTICE_SECS`.
`sent_message_trim_target(len)` is 3072 at or above the cap, else
absent. Cache error models: `SessionCheckoutError`
(`AlreadyCheckedOut`, `Store(StoreError)`) with
`session_checkout_error_message`; `GuardedIdentityMove`
(`NotApplied`, `Moved`, `Discarded`, `ProofFailed`) with
`guarded_identity_move_code`; `IdentityPersistenceError`
(`InvalidBootstrapIdentity`, `InvalidStoredBootstrapIdentity`,
`WorkerStopped`, `BatchAdmissionClosed`, `Store(StoreError)`)
with `identity_persistence_error_message`;
`SignalCacheFlushError` (`Store(StoreError)`,
`SenderKeyDeletion(StoreError)`,
`InvalidIdentity(str, u64)`,
`SenderKeySerialization(str, str)`) with
`signal_cache_flush_error_message`.

More names: `device_props_override_new`,
`cached_server_cert_chain_from_verified`,
`cached_server_cert_chain_legacy`,
`protocol_default_get_sent_message`,
`pending_inbound_payload_new`, `pending_inbound_record_new`,
`user_cache_new`, `user_cache_insert`, `user_cache_remove`
(returns cache and whether a row went), `user_cache_get`,
`user_cache_len`, `user_cache_has_user`,
`user_cache_removed_since`, `user_cache_compact_users`,
`user_cache_clear`, `pending_wire_gate_new`,
`pending_wire_gate_insert`, `pending_wire_gate_remove`,
`pending_wire_gate_clear`, `pending_wire_gate_is_empty`,
`pending_wire_gate_contains`, `pending_wire_gate_flag`,
`byte_cache_new`, `byte_cache_put`, `byte_cache_delete`,
`byte_cache_get`, `byte_cache_len`, `byte_cache_needs_flush`,
`byte_cache_flush_plan`, `byte_cache_mark_flushed`,
`byte_cache_evict_clean`.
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

## Slice 10g: media HTTP/crypto, signal-cache flush, session and sync engines

Oracle pin and rules as slice 10a. Pure state models and service
effects only; explicit time in monotonic milliseconds; live media
key generation needs `std.sys.Random`. Batch order in flush models
is input order where the oracle iterates a hash set.

### Media crypto (`download.rs`, `upload.rs`)

Constants: AES block 16, SHA-256 block 64, stream chunk 8192,
withheld tail 26 (MAC 10 + block), expanded key material 112,
sidecar chunk 65536, sidecar MAC 10, sidecar overlap 16, encrypt
batch 128, write flush 8192. `media_expanded_keys` is HKDF-SHA256
with zero salt and the media type app-info, 112 bytes;
`media_keys` slices IV `[0..16]`, cipher key `[16..48]`, MAC key
`[48..80]` and accepts any media-key length, as the oracle HKDF
input contract does. AES-256 block and CBC encrypt (PKCS#7) are
local; CBC decrypt of whole blocks does not unpad.
`encrypt_media_with_key_and_sidecar` appends the 10-byte truncated
HMAC-SHA256 over IV and ciphertext, hashes plaintext and the whole
blob, and selects the sidecar by override or media type
(audio/ptt/video/gif). A sidecar window is 64 KiB of blob prefixed
by the preceding 16 bytes (the IV first), one truncated HMAC per
window, no entry for an empty final window.
`verify_and_decrypt` error order: payload at most 10 bytes is
`PayloadTooShort`; MAC mismatch is `InvalidMac`; empty or
non-block ciphertext after a valid MAC is
`Decryption("invalid ciphertext length")`; bad padding is
`Decryption("invalid PKCS#7 padding")`. The hashes form checks the
encrypted digest after decryption, then the plaintext digest.
`validate_plaintext_sha256` fails `PlaintextChecksumMismatch`
with hex expected and got. The incremental encryptor emits whole
blocks on update, buffers at most 15 remainder bytes, and
finalizes with padding, MAC, hashes, and sidecar. The incremental
decryptor emits `floor64(total - 26)` plaintext bytes in total
after each push (never negative), and finish checks final size,
MAC, encrypted hash, padding (`InvalidPkcs7Padding` for a length
outside 1..16, `BadPkcs7PaddingBytes` for wrong bytes), then the
plaintext hash, returning final plaintext and total written.

### Media HTTP (`net.rs`, `download.rs`, `src/download.rs`, `src/upload.rs`, `src/mediaconn.rs`)

`HttpRequest` is method, URL, ordered headers, optional body;
header replacement is by exact name. `HttpError` is
`StreamingUnsupported`, `UploadStreamingUnsupported`, `Timeout`,
or `Adapter`, with oracle messages; a timed-out I/O kind maps to
`Timeout`. `HttpClient` is a service effect (`execute`,
`supports_streaming`, `supports_async_streaming`,
`supports_upload_streaming`, `execute_upload`) with a memory
layer answering queued responses in order, no streaming support,
and upload streaming refused. Status constants 200, 300, 401,
403, 404, 410, 429, 507; auth is 401/403, throttle is 429/507,
auth refresh attempts 1, resumable threshold 5 MiB, web origin
`https://web.whatsapp.com`.
Download metadata validation order: encrypted media on a
plaintext type `RequiresPlaintext`; unencrypted music artwork
`RequiresEncryption`; encrypted without key `MissingMediaKey`;
unencrypted without plaintext hash `MissingPlaintextHash`; hash
lengths; then, without a static URL, `MissingDirectPath` and
required `MissingEncryptedHash`. Request preparation builds the
decryption mode, validates a static URL against the HTTPS
`whatsapp.net` allowlist or an explicit route origin (port 443
default, no userinfo, reg-name host charset), and otherwise pins
each route host origin: invalid hosts are skipped while a usable
fallback remains, the last preparation error surfaces when none
is usable, and an empty route yields no requests. The token is
base64url-no-pad of the encrypted hash (encrypted, when present
or required) or the plaintext hash, appended to the preserved
query. Direct paths that change scheme, host, or port, carry
userinfo, or fail to parse are refused; bracketed IPv6 hosts
compare by address. The download request debug form shows only
the host and the redacted decryption mode.
The mobile media HTTP profile rejects a blank, over-1024-byte, or
non-printable-ASCII user agent and more than 64 routes
(`InvalidProfile`); an origin must be bare HTTPS with a valid
host and no path, query, fragment, or userinfo (`InvalidOrigin`);
routes are unique per media type, at most 128 bytes, absolute,
not slash-terminated, without `..`, `//`, or bytes outside
alphanumeric and `/-_` (`InvalidUploadRoute`). Native MMS routes
sticker, ptt, and gif to `/mms/sticker`, `/mms/ptt`, `/mms/gif`.
Applying a profile drops existing Origin and User-Agent headers
case-insensitively, then sets `User-Agent` and, when present,
`Origin`.
Upload requests are POSTs to
`https://{host}{path}/{token}?auth={auth}&token={token}` with
optional `&file_offset=`, content type octet-stream and web
origin; the resume check appends `&resume=1` and carries only
the origin. Upload progress parsing: status at least 400, bad
JSON, `complete` without URL and direct path, and offsets outside
`0 < offset < total` are all `NotFound`. Below the resumable
threshold no check runs and the plan is from-start. Download
status below 300 proceeds; 401 refreshes the route while
attempts remain, other auth, 404/410, and throttle stop, and
transport or other statuses move to the next host; writer and
policy failures stop. Upload status below 400 succeeds, throttle
stops, auth refreshes once then stops, anything else moves to
the next host. An upload source reads from `min(offset, len)`.

### Signal-cache flush engine (`store/signal_cache.rs`, `src/signal_flush.rs`)

Flush order is sessions, identities, sender keys. Collection:
sessions write dirty present records and checked-out records
with a wire snapshot, and delete the deleted set; identities
write dirty present records and delete the deleted set; sender
keys write dirty present records and delete dirty absent
records. A landed write clears dirty only when the current
record version still matches the snapshot version; sessions also
clear reservation pending and the wire snapshot, sender keys
also clear the wire gate. A landed deletion clears its markers
only while the entry is still absent (sessions: deleted and
reservation, and the address is acknowledged; identities:
deleted and dirty; sender keys: dirty and gate). Sender-key
write and deletion phases are independent and the first error is
retained, a deletion error wrapped as sender-key deletion.
Sessions and identities stop at the first failed phase.
Consumed Kyber prekeys whose session is dirty and flushable
retire with the session batch; other consumed prekeys probe:
deferred when the intent is stale or the session is dirty,
deleted, or checked out; durable when present; needed when
absent or missing, where a decoding backend row, or no row with
an explicitly absent entry, is durable and anything else
defers. The live probe decides, except a live `Needed` trusts
the snapshot probe. A deferred retirement after a deletion
acknowledgment, or a prekey-phase error with intent remaining,
restores the absent tombstone and deleted marker. The engine is
a pure model over a `SignalFlushBackend` service effect with a
scripted memory layer recording calls; the result carries final
record states, acknowledged deletions, retired prekeys,
remaining intents, and the first error message if any.
The pre-wire gate is raised by a session reservation or a
sender-key gate; the try form is undecided while session
restores are pending and no gate is raised. The coalesced
scheduler word is `(generation << 2) | flags`, running 1, dirty
2, window 25 ms, retry ceiling 5000 ms doubling per failure. A
schedule request from a stale generation, or behind a newer
generation, is a no-op; idle or older state arms; a running
worker for the same generation only marks dirty. Settling exits
to idle, runs again when dirty, and stands down on a foreign
generation.

### Session engine (`session_engine/`, `protocol/reconnect.rs`, `session.rs`)

Session check batch is 50. Worker generations cap at
`2^62 - 1`; creating or advancing past it fails
`GenerationExhausted`. Reconnect: stable reset at 30 s without a
pending penalty, attempt saturates at 64, Fibonacci base
millis from 1000 capped at 900000, delay is base minus a tenth
plus a sample in `0..=base/5`, action is stop, immediate, or
backoff. The lifecycle model carries drive lease and phase,
transport phase, authentication phase with its generation
ticket, desired connection, reconnect policy, disconnect
intent, generation, pause generation, attempt, pause-exit,
backoff attempt and penalty, readiness, orphaned cleanup, and
close cause, plus operation, attempt, transport, connected-at,
pending backoff, and cleanup state. Transitions follow the
oracle: drive start refuses shutdown, a second driver, and a
direct reader needing cleanup, and a supervisor over a live
transport orphans it; cancelling a connected or reading drive
orphans it; cleanup tickets are owner-checked; attempts refuse
shutdown, forbidden policy, pause, orphaned cleanup, a second
attempt, and an established transport, re-arm a paid rate limit
to preserved, and reset authentication, readiness, and intent;
handshake requires opening or handshaking; authentication claim
advances the generation and requires established transport with
no expected disconnect; admit and ready are generation- and
phase-checked and refuse pause, shutdown, and expected
disconnect; pause bumps the pause generation, retires a live
transport, and owes a pause exit; resume only unpauses;
reconnect policy cannot leave forbidden; intent transitions
compose expected and intentional; manual reconnect sets attempt
4 and preserves the penalty unless already rate-limited; a
backoff penalty pays once per attempt; shutdown parks intent
expected and idles the drive; `next_connection` stops on
shutdown or no driver (resetting backoff), stops on disabled
policy, parks or connects after a pause exit, connects after an
expected disconnect, and otherwise samples backoff with the
stability reset; sampling validates serial, attempt, pause
generation, and sample range. Lifecycle errors carry the oracle
messages. Exchange, publication, and retry stages are distinct
types in oracle order; retry admission drops unknown devices,
operator policy applies to sender-key routes for non-own
devices, missing-message key install skips direct, sender-key
repair and refresh skip history bundles, and rotation is
group-only for unknown non-LID requesters outside history
bundles. Publication confirms prepared, committing, then
durable payload access.

### Sync engine (`sync_engine/app_state.rs`)

Collections are the six patch names with wire names and
reservation ranks 0 to 5. A sync scope admits only its
generation before its deadline (`Retired` before `Expired`),
reports remaining time saturating, is bootstrap with a
deadline, and rebinds reporting movement. Reservation waits
skip behind an equivalent sync, always wait, or try once.
Batched outcomes partition synced, fatal, retryable, and
skipped, track reaching the server, and derive unsynced and
all-synced; the critical plan retries retryable plus skipped
and is stranded by any fatal. Retry backoff doubles from 1 s to
a 1 h cap; the budget allows 8 attempts and 32 rounds, a round
consumed per delay. Unaccounted is omitted, not applied, or
none. Key retry starts at half the timeout clamped to
1 ms..10 s and doubles to 60 s. The bootstrap word packs
generation above an outstanding bit; arming for pairing takes
the max generation plus one, settling refuses a newer armed
generation. Collection retry state absorbs initial-sync
dominance and stranded stickiness, rebind revokes bootstrap
settlement on a generation move, and observing completes only
with no retryable collections, reporting bootstrap outstanding
only for initial sync. Disposition: conflict with more pages
refetches, conflict without pages syncs only with a baseline,
other conflict and retry are retryable, fatal is fatal.
Snapshot recovery refuses unknown and critical-block
collections and record counts over a positive allowance.
Pagination yields pages 1 to 500. Recovery is eligible only
for snapshot MAC mismatch or missing outside critical block,
and a rollout value of `0` or case-insensitive `false` refuses.
