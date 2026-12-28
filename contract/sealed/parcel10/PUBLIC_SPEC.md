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

## Slice 10e: encryption and stanza preparation, AB props, client payload

Oracle pin and rules as above. Checks append after the 900 checks
of slices 10a to 10d, which stay byte-identical. Mobile, history
sync, media and the session and sync engines stay out, as do
libsignal cipher operations, prekey bundle processing,
reporting-token generation, plaintext padding and transport.
Proto messages, stanza nodes, account identity and device props
bytes are explicit models; protobuf encoding of the client
payload and device props is in scope.

### Stanza node model

`StanzaAttr { key, value }`, `StanzaContent` is `Bytes(Vec<u8>)`,
`Nodes(Vec<StanzaNode>)` or `Empty`, `StanzaNode { tag, attrs,
content }`. `stanza_node(tag, attrs, children)`,
`stanza_bytes_node(tag, attrs, bytes)`, `stanza_empty_node(tag,
attrs)`, `stanza_attr(node, key)`, `stanza_children(node)`.
`stanza_render(node)` is canonical: `<tag k="v">children</tag>`,
bytes content as lowercase hex, `Empty` as `<tag k="v"/>`, an
empty child list as `<tag k="v"></tag>`; attribute values escape
`&`, `<`, `>` and `"`. Attribute order is insertion order.

### Proto message classification (`send/classify.rs`, `types/message.rs`)

`ProtoMessage` is a field-presence model of `wa::Message`:
`fields` holds set field names in oracle snake_case, `wrappers`
holds `ProtoWrapper { field, inner }` for nested messages, and
scalar slots carry the values classification reads:
`protocol_type`, `secret_enc_type`, `matched_text`,
`reaction_text`, `peer_request_type`, `member_label_set`,
`member_label`, `protocol_edited_message`,
`protocol_key_from_me`, `protocol_key_id`, `keep_key_from_me`,
`keep_undo`, `video_gif_playback`, `audio_ptt`,
`location_is_live`, `poll_update_vote`, the four inline
`image/video/audio/ptv_view_once` flags, and the chat-theme and
member-label builder slots. `proto_empty()`,
`proto_with_fields(fields)`, `proto_wrap(field, inner)`,
`proto_wrap_empty(field)`, `proto_has_field(msg, field)` (fields
or wrappers), `proto_wrapper_inner(msg, field)`.

`classified_wrapper_fields()` is the 25-field ordered table from
`proto_helpers.rs`; `history_wrapper_fields()` adds
`edited_message`, `bot_task_message`,
`newsletter_admin_profile_status_message`,
`bot_platform_registration_success_message`,
`device_sent_message` and `comment_message` (31).
`contains_group_history_payload` is true for a set
`message_history_bundle` or `message_history_notice` at any
history-wrapper depth. `unwrap_message` descends classified
wrappers in table order, then `device_sent_message`, repeating;
a wrapper without an inner stops the walk, and `edited_message`
is never unwrapped. `is_chat_theme_setting` is a protocol
message of type `ChatThemeSetting`.

`stanza_type_from_message` unwraps, then reaction, event,
secret-encrypted edit kinds, poll, chat theme as media, the
oracle text field list (payment family included), poll result
snapshots as text, extended text as media only with non-blank
matched text, else media. `media_type_from_message` checks a
top-level or bot-forwarded lottie sticker before unwrapping,
then chat theme, image, video or gif, ptv, audio or ptt,
document, sticker, sticker pack, location or live location,
live location, vcard, contact array, url (extended text with
non-blank matched text, group invite), list, list response,
buttons response, order, product, native flow response, group
history bundle, else absent. Buttons messages map to absent.

`message_meta_from_message` returns an optional `meta` node.
Metadata content peels device-sent first, then classified
wrappers, tracking view-once wrappers; an empty wrapper or a
chain past `PROTO_RECURSION_LIMIT` (100) yields no meta. The
primary attribute is polltype creation or vote, event_type
creation, response or edit, or appdata member_tag with
tag_reason user_delete for an absent or empty label and
user_update otherwise. `view_once="true"` needs a media leaf
(image, video, audio or ptv) plus a view-once wrapper or the
inline flag, image taking precedence over video over audio
over ptv. No primary and no view-once means no node.

`PushPriority` is `high` or `high_force`;
`PrivacySensitiveType` is `1` for on-demand.
`PeerMessageOptions { push_priority, privacy_sensitive }` with
`peer_options_default` and `peer_options_high` (high, absent),
`peer_options_high_force`, `peer_options_high_force_on_demand`.
`peer_message_options_from_message` reads the unwrapped
protocol peer-data request type: history sync on demand is
high-force on-demand; link preview, placeholder resend and
companion nonce fetch are high-force; anything else defaults.

`should_hide_decrypt_fail` unwraps and covers reaction, enc
reaction, pin, edited, keep, enc event response, poll vote,
history notice, conditional reveal, secret event and poll
edits, bot request welcome, and protocol ephemeral sync
response, group member label change, chat theme setting,
message unschedule or an edited protocol message.
`should_hide_decrypt_fail_for_send(edit, msg)` also hides for
any edit attribute except empty, admin revoke and sender
revoke. `is_bot_request_welcome_message` follows the oracle
bot-invoke and direct protocol forms.
`status_carries_privacy_meta` is false only for an unwrapped
revoke or reaction; `status_revoke_target_id` is the protocol
key id of an unwrapped revoke.

`EditAttribute` wire values are empty, `1` message edit, `2`
pin, `3` admin edit, `7` sender revoke, `8` admin revoke, and
unknown values verbatim. `edit_attribute_infer(msg)` unwraps,
then pin, edited, protocol unschedule as sender revoke,
protocol revoke by key from-me, protocol message edit or
edited protocol message, secret message or event edit, empty
reaction text as sender revoke, and keep undo from self as
sender revoke, else absent. `envelope_is_coherent` needs a
known stanza type: hide coheres only with reaction or a poll
vote, show only with text, media, media-notify or poll.

`build_member_label_message(label, ts_secs)` is a protocol
message of type `GroupMemberLabelChange` carrying the label
and second timestamp. `build_clear_chat_theme_message(ts_ms)`
and `build_chat_theme_setting_message(color_scheme, clear,
ts_ms)` are protocol chat-theme settings with a millisecond
timestamp; theme validation stays with the chat-theme types.

### Encryption preparation (`send/encrypt.rs`)

Constants: `UNREGISTERED_DEVICE_CODE` 406,
`ENCRYPT_FANOUT_CONCURRENCY` 16, `INLINE_ENCRYPT_DEVICES` 5.
`ServerErrorInfo { code, text, error_type, backoff }`.
`SessionSetupError` is `Signal(message)` or
`Resolver(message, Option<ServerErrorInfo>)` with code, message
and `session_setup_server_error`. `DeviceEncryptionError` is
`Encrypt(address, source)`, `SessionSetup(address, source)`,
`Resolver(message, Option<ServerErrorInfo>)`, `TaskCanceled` or
`NoCiphertext`, with the oracle messages; source summaries are
the source strings as given.

`PrimaryDeviceIdentityPolicy` is `Omit` (default) or
`AttachWhenAvailable`. `SenderIdentityRole` is `Companion`
(default), `MobilePrimary(policy)` or `Unknown`.
`DeviceIdentityError` is `UnknownRole` or `MissingAccount` with
the oracle messages. Validation rejects `Unknown` before any
other rule. `needs_device_identity_for_role(includes_prekey,
account_bytes, role)` fails typed: no prekey or primary-omit
yields absent, primary-attach yields the account bytes when
present, companion requires them. `needs_device_identity` is
the companion form. Account bytes are the encoded ADV identity
as given; encoding stays with the proto parcel.

`EncryptOneResult { enc_type, is_prekey, pq_session,
ciphertext }`, `EncryptedDevice { device_jid, enc_type,
is_prekey, pq_session, ciphertext }`. `RecordedErrors { first,
first_is_primary, primary }`: recording keeps the first failure
overall and the first later primary failure when the first was
not primary; `recorded_errors_record_primary` fills only the
primary slot; `recorded_errors_primary_source` prefers the
primary slot, else the first error when it was primary.
`EncryptOutcome` is `Encrypted(one)`, `Skipped` or
`Failed(error)`. `encrypt_fold(devices, outcomes,
already_counted, had_unregistered, rejected)` zips devices with
outcomes into `EncryptForDevicesRaw { devices,
includes_prekey_message, had_unregistered_device,
rejected_devices, unkeyed_at_encrypt }` plus the recorded
errors: skipped outcomes produce nothing and count nothing,
failures count as unkeyed unless the device was already
counted, and primary means device 0.
`encrypted_device_to_participant_node(one, mediatype, hide)`
is `<to jid><enc v="2" type mediatype? decrypt-fail="hide"?
session_type="pq"?>ciphertext</enc></to>` in that attribute
order; the pq marker follows the session scope, never the
ciphertext bytes. `encrypt_fanout_summary(devices, raw,
first_error)` reports includes-prekey, had-unregistered,
encrypted count, dropped devices in input order (only computed
when counts disagree), skipped primary, and the first error.
`encrypt_drops_to_report(unkeyed)` is the count to report, 0
when none.

`SessionPlan { device_count, encryption_overrides,
effective_addresses, device_fingerprint,
had_unregistered_device, rejected_devices, recorded,
unkeyed_devices }`; `session_plan_assume_ready(count)` is the
empty plan. `encryption_override_at` tolerates an empty or
short map. `record_encryption_override` materializes the map
on first use at the device count and replaces in place.
`device_list_fingerprint` is FNV-1a 64 over each device user
bytes, server discriminant (call is 11, leaving the legacy gap)
and device id. `encrypt_address_at(effective, overrides,
devices, index)` prefers the memoized render, then the
override, then the device protocol address; an index past the
devices is absent here where the oracle indexes.

`SessionSignalAddressing` is `Lookup`, `Parallel(addresses)` or
`Frozen(pairs)`. Normalization degrades a non-parallel
`Parallel` list to `Lookup` and keeps `Frozen`.
`frozen_signal_for_pairs` looks a wire device up by canonical
device key. `plan_sessions(devices, addressing, lid_map,
has_session, pq_fanout)` is the probe-loop decision:
`lid_map` maps a phone user to its LID user, `has_session`
holds protocol-address strings that already have sessions. A
frozen entry wins without lookup; a parallel address equal to
the device is no upgrade; otherwise a PN device upgrades
through the map keeping its device id. With PQ fan-out, an
existing PQ session of the encryption JID wins first and
records the LID override when one applied. Then an existing
LID session wins over the wire session; a frozen device never
falls back to its wire session; otherwise the device needs a
prekey fetch, named by its frozen address when frozen and by
its wire JID otherwise, encrypting under the LID upgrade when
one exists. The result carries the plan, the prekey indices
and the fetch JIDs in device order.

`PrekeyFetchOutcome` is `Fetched(rejected, bundle_jids)`,
`BatchRefused(message, server)` or `Failed(message, server)`,
with `RejectedDevice { jid, code }` naming fetch identities.
`prekey_fetch_decision(devices, indices, fetch_jids, outcome)`
maps named 406 rejections back to wire devices, sets
had-unregistered only from 406s, records a named primary 406
without a bundle in the primary slot, and keeps the rejected
list as server-named. A batch 406 refuses the whole batch:
had-unregistered, batch-refused, every fetch counted, and the
resolver error recorded with primary set when any fetch JID is
a primary. Any other failure is a session-setup failure
decision. `encrypt_chunk_bounds(total, concurrency)` partitions
indices into at most `concurrency` contiguous chunks by the
oracle index formula; `encrypt_inline(count)` is count at most
5. Spawn, locks and cipher operations stay out.

### Resolved devices and stanza assembly

`ResolvedGroupDevices { devices, frozen }`:
`resolved_group_devices_new` keeps the list as given;
`resolved_group_devices_with_frozen` sorts and deduplicates
devices by canonical device key, sorts frozen pairs by wire
key, deduplicates by wire device, and prunes pairs whose wire
device is absent or whose frozen address equals it.
`resolved_group_frozen_for` and `resolved_group_phash(devices,
own)` (hosted-filtered set plus sender, absent on hash error).
`DmSignalAddressing { encryption, lock_keys }`.
`ResolvedDmDevices { partitioned, phash_memo, signal }` built
by `resolved_dm_devices_new(all, own, own_lid)` over the slice
10c partition; device, recipient and own-other projections,
`resolved_dm_phash` returning the updated memo and value, and
`resolved_dm_signal_or_init` refusing a non-parallel addressing
and handing it back, else keeping the first installed memo.
Debug summaries count devices, recipients, frozen pairs and
phash warmth.

DM assembly: `dm_stanza_node(to, id, stanza_type,
peer_recipient_pn, edit, participant_nodes, device_identity,
reporting_node, extra_nodes)` is `<message to id type
peer_recipient_pn? edit?>` with children participants,
device-identity, reporting, then extras; an empty edit adds no
attribute. `dm_device_identity_lenient` maps the identity
decision error to omission. `dm_fanout_decision` applies the
oracle order: recipient nodes empty with addressed recipients
fails encryption-failed; no recipients and a non-self
destination fails unresolved unless an own-only resend has own
devices; no nodes at all with addressed devices fails
no-own-device. `dm_recipient_address_split` splits a parallel
memo at the recipient count and ignores any other length.
`dm_message_secret_decision` drops the secret when a recipient
plaintext override was used.

Group assembly: `group_own_sending_jid(mode, own, own_lid)`,
`group_enc_node(ciphertext, mediatype, hide)` is the skmsg enc
node, and `group_stanza_node(to, id, stanza_type, mode, edit,
phash, children)` omits `addressing_mode` for status broadcast
and carries `phash` last. `group_distribution_decision(targets,
force, policy)` is absent for no or empty targets without
force, the target list when given, resolution-required when
forced without targets, and a missing-targets failure when the
required policy has no list. `group_session_setup_failure`
decides by policy: primary-required with a primary target and
required turn setup failure into typed failures, best-effort
continues and marks had-unregistered on a 406.
`group_required_distribution_check` applies the primary and
required completeness gates over encrypted and distribution
lists, naming stale users and the primary source.
`group_device_identity` is strict only under the required
policy. `group_skdm_report_devices` reports encrypted devices
for status and the reportable target set otherwise.

Peer assembly: `PeerStanzaError` carries the oracle taxonomy
and messages. `peer_preflight(role, account_present,
pkmsg_would)` validates the role, then refuses a companion
pkmsg without an account before encrypting.
`peer_stanza_node(to, id, enc_type, ciphertext,
device_identity, options)` is `<message to id type="text"
category="peer" push_priority privacy_sensitive?>` with meta
appdata default, the enc node, then device-identity.
`ensure_status_participants(node, participants)` inserts bare
user `<to>` entries into the first participants child for
users not already represented, creates participants first when
absent, and replaces non-node participants content only when
additions exist.

### AB props (`store/ab_props.rs`)

`AbPropType` is `Bool`, `Int`, `Float` or `Str`; `AbDefault` is
`Bool(bool)`, `Int(i64)`, `Float(f64)` or `Str(str)`;
`AbProp { name, code, value_type, default }`.
`ab_watched_props()` is the 40-prop interest table with names,
codes, types and defaults; `ab_pq_codes()` is the four PQ gate
codes, which are also watched. `ab_is_builtin(code)` tests the
table.

`AbPropsState { props, seeded, generation,
applied_in_generation, extra_interest, pq_interest,
pq_reads_admitted, interest_revision, seeded_flag }` keeps both
seeded records: the state record snapshots read and the flag
`ab_is_seeded` reads. `ab_watch` and `ab_watch_many` register
only non-builtin codes. `ab_interest` is the watched codes plus
extras plus PQ codes under PQ interest, sorted and
deduplicated here where the oracle returns a set.
`ab_begin_generation` keeps props and clears applied.
`ab_apply_props(state, delta, props)` and
`ab_apply_props_for_generation(state, generation, revision,
delta, props)` retain only builtin, extra-interest or
PQ-interest codes; a full apply clears first and seeds both
records only when the revision still matches; a stale
generation applies nothing and returns no snapshot.
`ab_invalidate_seed` clears only the flag and bumps the
interest revision. `ab_set_pq_interest`,
`ab_admit_pq_read` and `ab_end_pq_read` track the admitted
count; `ab_watch_eligible(state, prop)` is the debug guard as
a predicate: builtin, extra, or a PQ code under interest or an
admitted read.

`AbPropsSnapshot { props, seeded, applied_in_generation }`
reads strictly: bool accepts `1`, `true`, `enabled` as true
and `0`, `false`, `disabled` as false case-insensitively,
anything else unknown, absent falls back to a bool default;
int parses a Rust i64, invalid is unknown, absent falls back
to an int default; `ab_snapshot_is_enabled` reads truthiness
of a present value and substitutes the bool default only when
absent. Cache reads differ: `ab_get` is the
raw value, `ab_get_bool` has no default and reads any
non-truthy value as false, `ab_is_enabled` falls back to the
bool default, and `ab_get_int` falls back to the int default
or 0 on absence or parse failure. `AbPropsStore` is the
service effect (snapshot, get, is-enabled, get-bool, get-int,
watch, begin generation, apply) with a memory layer over
shared state; helpers need it.

### Client payload (`client_profile.rs`, `store/device.rs`)

`UserAgentPlatform`, `WebSubPlatform`, `ReleaseChannel`,
`ConnectType`, `ConnectReason` and `DevicePropsPlatformType`
carry the proto name and code tables with parse by name and by
code. `ClientProfileModel { platform, device, os_version,
manufacturer, include_web_info, web_sub_platform,
passive_login, phone_id, locale_language, locale_country }`
with `client_profile_web`, `client_profile_web_with_sub_platform`,
`client_profile_android`, `client_profile_smb_android`,
`client_profile_ios`, `client_profile_macos`,
`client_profile_windows` and `client_profile_default` (web).
Native profiles drop web info; desktop web keeps the web
platform and selects the sub-platform.

`UserAgentModel`, `WebInfoModel` and `ClientPayloadModel
{ username, passive, user_agent, web_info, push_name,
connect_type, connect_reason, device, device_pairing_data, lc,
pull, lid_db_migrated }`. `build_base_client_payload(version,
profile)` sets release channel, mcc and mnc `000`, os version
as os build number, phone id as given (never generated), web
info only when included, wifi-unknown connect type and
user-activated connect reason. `login_client_payload(device,
profile, jid)` parses the username as a Rust u64, sets device,
passive from the profile, pull true, lc from the login
counter and lid-db-migrated false, with no pairing data or
push name. `registration_client_payload(device, profile)`
encodes device props, hashes the dotted version string with
MD5 as the build hash, carries companion registration data,
passive and pull false, and push name only when non-empty.
`client_payload_for_device(device, profile)` chooses login
when a PN is present, registration otherwise. The profile is
explicit because the device model still carries its name.

`md5_digest(bytes)` is RFC 1321 MD5.
`device_props_encode(props)` and `client_payload_encode(payload)`
are protobuf encodings in field-number order, present optional
fields encoded even at default values, absent fields omitted,
history-sync booleans at their proto field numbers, and
pairing data as its eight byte fields.

Helpers: `jid_renders(jid)` is `Jid.render`; `jid_list_renders(list)`
joins renders with commas. `primary_device_identity_policy_default()`
is `Omit` and `sender_identity_role_default()` is `Unknown`.
`session_addressing_code(addressing)` names the variant (`Lookup`,
`Frozen`, `Parallel`). `login_username_parse(user)` parses a decimal
u64 username, absent on empty, non-digit, or overflow input.

## Slice 10f: mobile token, primary, registration wire, history extraction

### Mobile token (`mobile/token.rs`)

`AndroidTokenError` is the single `InvalidMaterial` failure with the
oracle message. SHA-1, MD5, HMAC-SHA1 and PBKDF2-HMAC-SHA1 are pure
models. Material import rejects empty, more than 32, empty-entry,
over-64KiB-entry, or over-1MiB-total certificate lists; certificate
order is significant. Secret derivation accepts only `com.whatsapp`
and `com.whatsapp.w4b`, logo 1 byte to 8 MiB, salt 1 to 1024 bytes,
rounds 1 to 1,000,000, and derives 64 bytes from package bytes
followed by logo. The token is HMAC-SHA1 over certificates, dex MD5,
then ASCII national digits (1 to 32), base64 standard; the form form
percent-encodes `+`, `/`, `=`. Debug redacts material. The iOS token
validates ASCII version (1 to 128), static token (1 to 1024) and
national digits, and is hex MD5 of static token, hex MD5 of version,
then national digits. Base64 helpers cover standard and URL-safe
alphabets, padded or not; decode accepts all four engines and
rejects malformed padding.

### Mobile primary (`mobile/primary/*`)

`PrimaryLinkError` carries the oracle taxonomy and messages,
including payload forms. Pairing method and challenge kind wire
names round-trip; challenge support is a bit set (passkey 1,
friction 2) and a response holds at most two completions, each
supported and unique. Location is finite latitude -90 to 90 and
longitude -180 to 180, debug redacted. Continuations validate
timestamp, method list and challenge list shapes and carry the
`retry-ts`, `retry-with-method`, `retry-after-challenges` tags.
Pairing timestamp correction is positive, within a day past now,
and within i64. Companion QR parses five comma fields from the
right (reference may contain commas), strips the native-camera deep
link prefix, bounds reference and platform text, decodes 32-byte
base64 keys with any engine, and rejects zero public keys. Pairing
codes strip dashes, uppercase, and must be eight Crockford symbols;
Crockford encoding maps five bytes to eight symbols. PEM profile
validates key, TTL, key id and bounded algorithm/version; the PEM
key is HKDF-SHA256 with the oracle info string. Identity parameters
require a unique key-index set containing zero within 4096 entries;
the next index is one past the high-water mark and live indexes,
failing on exhaustion. Account JIDs are one or two device-zero PN
or LID accounts of distinct servers; a companion JID has a device,
is not hosted, and matches an account. Pending companion binds
reference, accounts, peer identity and signed material lengths;
acknowledgement validates the companion; binding verification
checks reference and device JID. Remove and hello spec models
validate reason, reference and signed-list lengths. Code
notification models validate reference text, wrapped lengths
(80 and 156) and non-zero keys. ADV signing and verification,
DH/AEAD exchange, notification node parsing and IQ stanza building
stay out.

### Registration wire (`mobile/registration_wire/*`)

Endpoint paths and the wire error taxonomy carry the oracle names
and messages; form, field and response limits are 128 KiB, 256 and
256 KiB. The form preserves order, rejects duplicate names, invalid
names, non-printable, `&`, `#` and malformed percent values, and
accounts bytes as name plus value plus two. Percent encoding
escapes every byte; RFC 3986 keeps unreserved; form text keeps
`-._*`, maps space to `+` and escapes `~`. Base64 fields are
URL-safe with explicit padding. Encode reorders by the declared
order, keeps the rest after, and rejects duplicate order names.
Birth dates validate the Gregorian calendar including leap years
and encode `dob` as year or ISO date. App-store age status wire
names round-trip; the signal validates bound order and bounded
text and encodes its fields. Consent answers report their
requirement and fields. Verification method and platform wire
names round-trip with android/business predicates. App version is
three or four parts with non-zero first part. The header profile
builds the oracle user agent, rejects reserved or duplicate
additional headers and invalid header values; request headers add
the Android request-token UUID rules. Builder validation covers
query mirroring, phone digits, identity bounds, business
certificate presence rules and metadata. The common form assembles
the oracle fields in order with signal padding, fdid case by
platform, percent-encoded identity id and optional token. Token
use is endpoint-scoped; verification input strips whitespace and
dashes. Operations build exist, code (or already-requested),
register, challenge, security and consent requests with the flash
and consent reserved-field rules. The context fingerprint is the
oracle domain-separated SHA-256. Flash code extraction follows the
caller-id digit and filter rules. The HTTP finish model appends
body attestation and authorization under policy. Material
persistence policy validation and the 60 KiB limit are modeled;
envelope encryption and snapshot serde stay out.

Response status wire names round-trip with unknown preserved and
redacted in debug. Wait hints answer per method and maximum over
non-negative values; wait text parses signed decimal only.
Delivery hints validate code length, flash timeout and bounded
strings. Challenge blobs decode with any base64 engine, empty
means absent. Wait-hint selection prefers a positive method wait,
then the maximum positive known wait, then positive retry-after.
The endpoint-scoped decision follows the oracle order: blocked,
consent, required input, challenge, PIN, rate limited, no route,
success by endpoint, account keys differ, rejected, unknown.

### History inflate and extraction (`history_sync.rs`)

Varint reading rejects truncation and 64-bit overflow including a
tenth byte above one; tag decoding rejects zero field and tags
above u32. Field skipping follows wire types 0, 1, 2 and 5 with
the oracle overflow messages; other wire types are malformed.
Inflate is bounded zlib with the decompressed ceiling; failures
are decompression errors. The top-level walk counts conversations,
extracts own pushname (first match, sentinel absent), NCT salt
(last non-empty), bulk LID mappings and call-record framing under
the 1024-record and 128 KiB budgets (exceeding either suppresses
the whole call harvest), and conversation metadata: chat id,
message count, TC-token candidate for non-group, non-newsletter,
non-bot chats with token and timestamp, and PN/LID mapping from
explicit fields or the chat JID namespace. Mappings dedupe with
bulk outranking conversation. Malformed top-level framing is a
malformed-protobuf error; malformed optional entries are skipped.
Streaming windows, typed protobuf decode and message-secret fast
extraction stay out.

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

## Slice 10h: cipher operations, prekey bundles, reporting tokens, padding

Cipher operations model the libsignal protocol adapter over
explicit state and engine outcomes; the engine stays parcels 3
and 6 behind a `SignalCipher` service effect with a scripted
memory layer. Serialized ciphertexts validate the version nibble
(legacy below 3, pairwise above 4 and group above 3 refused) and
the trailer length. Process-bundle refuses the PQ ratchet,
untrusted identities and short signatures, maps engine
authentication to signature failure, requires PQ identity
recovery for Kyber bundles, and yields session version 4 with
Kyber, else 3. Pairwise encrypt requires session and remote
identity, trust, and the guard, reserves the sender index when
it reaches the reserved index, and reports the pending-prekey
flag. Decrypt dispatch routes whisper and prekey, refuses
sender-key and the PQ ratchet; owned messages are consumed only
on success. Signal decrypt falls back to archived sessions and
surfaces pending identity changes only when the stored change
is unchanged and the identity matches. Prekey decrypt reports
consumed classic and used Kyber ids only for new sessions,
retires non-last-resort Kyber keys only with atomic retirement,
and archives a differing current session. Sender-key
distribution re-export of an already-sending, ungated chain
does not store; group encrypt reserves a 64-counter ceiling
when the iteration reaches it, unless waived; group decrypt
selects the chain by id and maps authentication to signature
failure and a missing key to missing state.

Prekey bundles validate the 64-byte signature and Kyber id,
public-key and signature lengths. Digests are SHA-1 over
identity, signed prekey, signature and classic publics, and
SHA-256 with the Kyber last-resort pair and one-time publics
appended. Record public-key extraction validates the whole
protobuf framing and takes the last publicKey field. Fetch and
upload requests build the oracle node shapes with 3-byte ids.
The fetch-response parse requires `<list>`, skips malformed
bundles and unnamed users, narrows rejected-device error codes
to u16, normalizes `:device` PN/LID users, authenticates
primaries first from explicit signature outcomes, and requires
companion device identity with an explicit ADV outcome and
account-identity fallback. A malformed Kyber entry leaves a
classic bundle.

Reporting tokens derive the key by HKDF-SHA256 over
stanza, sender, remote and `Report Token`, extract whitelisted
protobuf fields in ascending field order with nested re-framing
and a recursion limit of 100, fail the whole extraction on
malformed wire, exclude reaction, encrypted-reaction,
poll-update and keep-in-chat messages, and truncate
HMAC-SHA256 to 16 bytes. Generation uses a valid existing
secret or the fallback, builds the `<reporting>` node at
version 2, and splices the context info carrying secret and
version.

Plaintext padding is uniform 1..=16 from the low nibble of a
random byte; unpadding bypasses version 3 and otherwise
validates the pad length and bytes. Sender-key distribution
wrappers, context splices, the DM recipient/own-device pair
and own-device DeviceSentMessage framing are byte-exact over
pre-encoded content.

## Slice 10i: device resolution, proto decode, ADV signing, DH/AEAD exchange, envelope encryption

### Curve keys and XEdDSA

Raw Curve25519 scalars are stored as given; clamping happens inside
public derivation, agreement and signing, never at parse time.
Public keys parse as raw 32-byte DJB form or serialized form (type
byte 5 plus raw key); empty serialized input fails
`NoKeyTypeIdentifier`, other malformed encodings fail `InvalidKey`.
Agreement rejects an all-zero shared secret (low-order peer) with
`Crypto`. Generation clamps the injected fill before storing, so
clamp bits are observable in the stored secret; live forms need
`std.sys.Random`. XEdDSA signing takes explicit 64-byte randomness;
verification rejects short/long signatures, non-canonical and
small-order public keys, and tampered message, signature or key.
AES-256-GCM seal/open, AES-256-CTR with big-endian counter,
HKDF-SHA256 and HMAC-SHA256 helpers are shared by the ADV, exchange
and envelope models.

### Proto decode

Padding version 3 is unpadded; earlier versions carry a repeated
pad-length tail, with `Empty`, `InvalidLength` and `InvalidBytes`
errors. Wire reading covers varint, tag, length-delimited, fixed32,
fixed64 and group fields, skips unknown fields, bounds recursion at
100, caps field numbers at 536870911, and fails typed
`ProtoDecodeError` values. A Message decodes into the field-presence
model: known fields must be wire type 2, presence is recorded once,
the last singular scalar wins, FutureProof/DeviceSent/Comment
wrappers decode recursively with replacement on repeats, and the
scalars classification reads are extracted (protocol and secret-enc
types, matched and reaction text, member label, protocol and keep
keys, poll vote, view-once, gif, ptt and live flags, chat theme).
Typed decode of every submessage stays parcel 4.

### ADV signing

Account, device and key-index signature prefixes are `[6,0]`,
`[6,1]` and `[6,2]`, with hosted forms `[6,5]` and `[6,6]`; the
account prefix follows the signed device type and the device prefix
follows the device JID hosting. ADV protobuf models encode present
fields in number order with packed valid indexes; unknown enum
numbers decode as absent. Validation returns `Valid`, `Invalid` or
`NoAccountKey`: an empty in-blob account key counts as absent, a
trusted fallback must match the in-blob key, and both account and
device signatures must verify. Ordinary key-index lists ignore the
envelope key and authenticate against the trusted supplied key;
hosted lists authenticate against the envelope key and return it.
Missing raw id or timestamp fails verification; a missing current
index defaults to 0. A key index is valid when listed or greater
than the current index; filtering always retains the primary device.
Building a signed companion identity validates parameters and key
pair, rejects key index 0 or unlisted indexes, checks DH agreement
with the companion identity, writes explicit E2EE types or omits
defaults, and HMACs the signed identity under the ADV secret.
Companion proof verification bounds the proof at 16384 bytes,
requires a nonzero non-hosted companion device, exact issued
details, and full ADV validation. Primary self-identity validation
requires key index exactly 0, E2EE types when present, and the
registered primary identity pinned as account signature key, under
both device-signature-required and account-signature-only profiles.

### DH/AEAD exchange

Pair-code keys derive with PBKDF2-HMAC-SHA256, 131072 iterations,
32-byte salt. A wrapped ephemeral is salt (32) || IV (16) ||
AES-256-CTR ciphertext (32). Primary hello preparation parses and
normalizes the pairing code, validates the ephemeral key pair,
unwraps the companion ephemeral, rejects low-order DH, and wraps
the primary ephemeral under explicit salt and IV. Bundle completion
requires exactly 156 bytes, derives the bundle key with HKDF-SHA256
(info `link_code_pairing_key_bundle_encryption_key`, salt from the
bundle), opens AES-256-GCM with empty AAD, binds companion and
primary identities in the 96-byte plaintext, rejects low-order
identity DH, and derives the ADV secret with HKDF-SHA256 (info
`adv_secret`, no salt) over shared ephemeral, shared identity and
secret material. Acknowledged companion verification binds reference
and device before proof verification. Proof spec creation pins the
primary identity from the issued envelope; response parsing selects
the target by device and account validity and reports missing list,
duplicate target, oversized proof, malformed list, rejection code,
missing bundle or proof, and identity mismatch as typed outcomes.

### Envelope encryption

The registration envelope seals one form plaintext (limit 131072
bytes) to the server public key: the raw X25519 shared secret keys
AES-256-GCM directly with a zero 12-byte nonce and empty AAD, the
wire form is ephemeral public key || ciphertext || tag, and the
encoded form is URL-safe base64 with padding. Low-order server keys
and all-zero agreement fail `InvalidServerKey`; oversized plaintext
fails `SizeLimit`. Inverse open and wire-decode helpers are provided
for hosts; fresh ephemeral material per request is mandatory.

### Device resolution

Usync responses project into grouped device lists with phash and
key-index bytes, or flat device JIDs with the hosted bit applied.
Companions without signed key-index bytes are dropped, keeping the
primary and clearing the phash; a user left with no primary is
skipped, and require-complete turns that case into a projection
error. Lookup keys are LID-with-PN, PN-with-LID, unknown or PN-only,
with LID-first key order, LID canonical key when known, and signal
namespaces per family. Chunk resolution matches direct user/family
hits first, then the learned mapping in the exact namespace
direction, returning chunk order. Cleanup merging keeps backend
devices on shared IDs; signed-bound phash marking strips repeated
markers and adds exactly one; migration preference compares signed
bounds before timestamps, signed beats unsigned, and canonical wins
ties. Group normalization converts PN-family devices to LID or
LID-family devices to PN over explicit reciprocal mappings, dropping
unmapped and mismatched devices. The send-context resolver is a
service effect with a scripted memory layer; registry storage,
memoization, guards and orchestration stay host-side.

## Slice 10j: response JSON, typed history decode, mediaconn refresh, signal-cache checkout

### Response JSON parsing

A pure JSON value model carries serde_json value semantics: sorted
object keys, nested duplicate keys last-wins, string escapes
including surrogate pairs, strict numbers kept as raw text with
integer-only conversion (fraction, exponent and -0 never convert),
and a declared 128-deep recursion limit. The registration response
parse enforces the size limit and unique top-level keys, then
extracts status, reason, pending, login, challenge blobs, wait
hints, retry-after, delivery hints and the blocked screen in oracle
order, retaining unknown fields. Upload progress parsing fails the
whole parse on duplicate or mistyped fields and ignores unknown
fields; the raw upload response requires `url` and `direct_path`.
HTTP transport stays out.

### Typed history-sync decode

HistorySync, Conversation, HistorySyncMsg, CallLogRecord, Pushname
and PhoneNumberToLIDMapping decode strictly from protobuf wire
bytes: scalar, string and bytes fields, call-log participants,
enum values retained numerically with name tables, unknown fields
skipped, singular fields last-wins, and wrong wire type, invalid
UTF-8 or truncated framing as decode errors. The stream model
splits conversations from the remainder, skips and counts
undecodable conversations, and refuses an early remainder with
unread conversations. Nested message payloads stay opaque raw
bytes.

### Mediaconn refresh

The cached mediaconn expires at the earlier of route and auth TTL
over explicit monotonic milliseconds, strict. Cached route reads
carry the generation fence; invalidation bumps the sequence and
retires the flight only when a cache entry was present.
Single-flight claim/join, leader cache recheck, the fetch sequence
publication guard, finish/drop lease semantics with waiter
outcomes, and the failure-class rebuild (timeout, transport gone,
refused, other) are pure decisions. A `MediaConnSource` service
effect with a memory layer carries the fetch; the mediaconn IQ,
timers and client orchestration stay out.

### Signal-cache checkout and eviction

Session entries are present, absent, or checked out with a token
and wire snapshot. Checkout tokens allocate with wraparound, never
zero, and a busy checkout still allocates. Cold-load install, peek,
put/delete/clear/discard, restore and cancel with
generation/token/had-session validation, the pending-restore queue
and drain, and the eviction candidate algorithm (high watermark,
dirty/deleted and checked-out entries pinned, negative entries
first) cover the session, identity and sender-key caches, plus
user-index compaction admission. A `SessionCheckoutBackend` service
effect with a memory layer carries cold loads; identity journal,
durability and backend I/O stay out.

## Slice 10k: real HTTP transport

Same oracle pin. The `HttpClient` effect gains a live layer.
`execute` accepts GET and POST only; `execute_upload` accepts
POST only, sends an explicit `Content-Length` equal to the
declared length, and never uses chunked transfer-encoding.
Redirects are never followed: a 3xx response is returned like
any other status, and non-2xx statuses are responses, not
errors. The default success body cap is 2147483648 bytes;
non-2xx bodies truncate at 65536 bytes (or the configured cap
when smaller) and keep their status after truncation or a read
failure. The connection budget is 10000 ms including TLS,
divided across resolved addresses; no global or read timeout
applies unless configured. Timeout failures are
`HttpError.Timeout`; DNS, connect, TLS, framing and cap failures
are `HttpError.Adapter`. Request encoding, URL parsing, response
head parsing and content-length, chunked and close-delimited
body framing are pure models; interim 1xx heads are skipped.
HTTPS uses the official Blood `pkg/tls.io` package pinned by
`package.lock`, system trust store, ALPN `http/1.1`, and no
skip-verify option. One connection per request; pooling,
streaming download bodies, proxies and HTTP/2 stay out.

## Slice 10l: client orchestration core
Pure models of `src/client/lifecycle.rs`, `builder.rs`,
`session_state.rs`, `subsystem.rs`, `connection_scope.rs`,
`notification_scope.rs`, `interceptor.rs` and `adapters.rs`:
client state machine over the sealed lifecycle engine (connect
checkpoints, login publication, reachability, pause/resume,
reconnect, shutdown, logout gate, run-loop decisions), builder
defaults, setters and validation order, subsystem claims and
dispatch, connection and notification scopes, interceptor
registry and claim/ack classification, and signal-maintenance
adapter decisions, with service effects and memory layers for
transport dialing and signal-cache flushing. Real sockets, tasks,
timers and storage I/O stay host-side; `node_io`, `app_state`,
`device_registry`, `lid_pn`, `voip` and `messaging` are later
slices.

## Slice 10n: orchestration residues, HTTP pool/streaming, real SQLite

Pure decision models of `src/client/node_io.rs`,
`app_state.rs`, `lid_pn.rs`, `messaging.rs` and
`extension_lifecycle.rs`: stanza classification, dispatch
and ack gates, decrypt desync, stream-error table,
collection set and global IQ classification, key-request
scheduling, log redaction, LID-PN write policy and
resolution, burst and waiter decisions, receipts tri-state,
edit routing, connection scope and callback queue policy,
with service effects and memory layers for the mapping
store, stanza send and client lifecycle. HTTP pooling
decisions mirror the oracle adapter (3 idle, 2 per host,
15 s lazy expiry, dispatchable latch, resource report) and
streaming download is GET-only with the shared body cap
reading as EOF at the cap. A real `BackendIo.Sqlite` layer
over the official Blood `pkg/bsqlite` carries the batch
semantics transactionally on oracle-shaped tables. Sockets,
tasks, timers, handler bodies, socket reuse and the full
SQLite store stay host-side.

## Slice 10o: SQLite prekey store

The real SQLite layer gains the oracle `prekeys` and
`signed_prekeys` tables, `(id, device_id)` primary keys,
`uploaded` boolean defaulting false. Prekey batch store is
transactional with duplicate ids last-wins and the uploaded
flag landing with the record; empty batches never touch the
file. Loads are present-only in request order with
duplicates as asked. Mark-uploaded is update-only and never
resurrects a consumed row. Max prekey id reads the wrapped
`u32 as i32` column, zero when empty. Signed prekeys store,
load, load-all ordered by the stored id, and remove, all
device-scoped. A support reader exposes the uploaded flag.
The remaining store tables, migrations, reader pool, WAL
and packed prekeys stay out.

## Slice 10an: single-owner client

One `WaClient` owns the device record, pair-code flow
state, connection generation, the expect-disconnect and
authenticated latches, the dedup window, fanout
retry/PDO queues, the real Signal state, keepalive
state and the reply counter. Host pumps no longer thread
that state through callers: repeated one-frame pumps,
closed/timeout returns and errors after a mutation
preserve everything already processed. Oracle reference
is the `Client` object in `src/client/`, with
`handle_success` admission (expected-disconnect pending
ignores the stanza; authentication is claimed once per
connection; the login counter bumps only for
already-paired logins) and the post-pairing 515 ending a
connection with the expected-disconnect latch set.

Exact surface (parameters are read borrows unless marked
`move`; the owner clones what it keeps):

- `WaClientConfig { sqlite: SqliteConfig,
  dm: DmPipelineConfig, fanout: DmFanoutContext,
  reply_id_prefix: str, client_type: str,
  pairing_armed_sync: bool, sign_randomness: [u8; 64],
  pair_code_phone: str,
  pair_code_ephemeral: Option<CurveKeyPair>,
  pair_code_random_material: [u8; 32],
  pair_code_salt: [u8; 32], pair_code_nonce: [u8; 12],
  pair_code_wrap_salt: [u8; 32],
  pair_code_wrap_iv: [u8; 16],
  keepalive: Option<WaKeepaliveConfig>,
  retry_timeout_ms: u64, show_qr_payload: bool }`
- `wa_client_config_default(sqlite, dm, fanout,
  sign_randomness) -> WaClientConfig` with
  `reply_id_prefix = "WV-"`, `client_type = "1"`,
  `pairing_armed_sync = true`, empty pair-code fields,
  `keepalive = None`, `retry_timeout_ms = 30000` and
  `show_qr_payload = false`. QR payloads are pairing
  secrets and are never surfaced by default.
- `wa_client_new(config, device, move signal:
  Shared<Mutex<SignalRealState>>) -> WaClient`;
  `wa_client_close(move client)` releases the Signal
  share; `wa_client_set_sqlite(mut client, sqlite)`
  repoints persistence without losing owner state.
- `wa_client_begin_connection(mut client) -> u64`
  increments the generation, clears the
  expect-disconnect, authenticated, login-counted and
  connected latches and any outstanding keepalive
  probe, and returns the new generation. Dedup, retry,
  PDO, pair-code, device and the reply counter survive
  across connections.
- `WaClient.pump(mut client, mut session: WaSession,
  max_frames: u64, budget_ms: u64, now_secs: i64,
  now_ms: i64) -> WaClientReport` with
  `needs { std.sys.Net, std.sys.Poll, std.sys.Clock,
  std.sys.Random, std.sys.Fs }` and
  `fails { WaClientError }`. `max_frames = 0` is
  unbounded. Injected `now_secs`/`now_ms` drive
  pair-code admission, post-auth, fanout timestamps,
  retry due checks and keepalive due checks; the socket
  budget is real time.
- `WaClient.run(mut client, mut session, now_secs,
  now_ms) -> WaClientReport`, same needs/fails: the
  continuous driver. It pumps in slices with no frame
  cap until the peer closes (including the post-pairing
  expected disconnect) and returns the aggregate
  report. The pairing example drives `run`, prints a QR
  payload only under its explicit opt-in flag, and has
  no round cap; after pairing it begins a new
  connection on the same owner and runs again.
- `WaClient.start_pair_code(mut client, mut session,
  code: str, now_secs: u64) -> WaClientReport`, same
  needs/fails: sends the companion_hello IQ (id
  `reply_id_prefix + "hello"`) from the owned config
  and moves the flow to `HelloSent`.
- Accessors: `WaClient.device(client) -> Device`,
  `.generation() -> u64`, `.expect_disconnect() ->
  bool`, `.connected() -> bool`, `.paired() -> bool`,
  `.pair_code_flow() -> str`, `.reply_counter() ->
  u64`, `.retry_pending() -> u64`, `.pdo_pending() ->
  u64`, `.dedup_seen(client, chat: Jid, id: str) ->
  bool`, `.keepalive_generation() -> Option<u64>`.
- `WaClientReport { frames, qr_refs, qr_codes, paired,
  pair_code_flow, pair_errors, expect_disconnect,
  post_auth, connected, success_ignored, messages,
  outcomes, other, decode_failures, sent, closed,
  timed_out, retry_pending, pdo_pending, retry_sent,
  pdo_sent, pings }` (counts `u64`, flags `bool`,
  `qr_codes`/`outcomes` `Vec<str>`, the rest `str`).
  `WaClientReport.summary(report)` renders counts and
  flags only, never a QR payload or pair code.
  `qr_codes` is populated only when
  `show_qr_payload` is true; `qr_refs` always counts.
- `WaClientError::Transport(WaNoiseError,
  WaClientReport)` and `WaClientError::Store(
  StoreError, WaClientReport)`, with
  `WaClientError.code(error) -> str` prefixed
  `Transport:`/`Store:` and
  `WaClientError.report(error) -> WaClientReport`
  carrying the partial report. Any send or store
  failure after a mutation fails this way; the owner
  keeps the mutated state.

Semantics pinned by the checks:

- Pair-device acks and counts refs; pair-success
  applies, persists, then sends pair-device-sign, sets
  the expect-disconnect latch and completes the
  pair-code flow. A repeated pair-success re-sends the
  sign response, so a store error before the first sign
  recovers on redelivery after `wa_client_set_sqlite`.
- A success under the expect-disconnect latch, or a
  second success in one generation, increments
  `success_ignored`, sends nothing and does not bump
  the login counter. An admitted success applies lid
  and the login bump (already-paired only, once per
  generation), persists, sends unified session, active
  and presence per the post-auth plan, records
  `connected` from the plan and spawns keepalive bound
  to the generation. A store error during success
  preserves the lid/login mutation, leaves the
  authenticated latch unclaimed and sends nothing; the
  repeated success then completes post-auth without a
  second login bump.
- Message stanzas run the fanout pipeline over the
  owned dedup/retry/PDO state; reply ids are
  `reply_id_prefix` plus the owned counter starting at
  1, consumed only by a reply attempt (duplicates and
  undecryptable messages consume none). Receipt stanzas
  clear the pending retry and record `ReceiptCleared`
  or `ReceiptUnknown` in `outcomes`.
- PDO and retry drain after each processed frame and
  on budget expiry, PDO before retry: a PDO op is sent
  once until its bundle is applied (fetch ops stay
  pending, placeholder ops leave on send), and a due
  retry resends under its original stanza id. Drain
  sends count in `pdo_sent`/`retry_sent` and `sent`.
- Keepalive pings send the configured payload when due
  at pump entry; any inbound frame clears the
  outstanding probe. `keepalive_generation` is the
  generation that admitted success, or `None` when no
  keepalive is configured or none admitted yet.
- Closed and timed-out pumps return their report with
  `closed`/`timed_out` set and every queue, latch,
  counter and flow exactly as processed; nothing is
  rolled back to the pump's starting state.
