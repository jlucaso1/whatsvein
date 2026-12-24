# Parcel 9 (appstate) public spec for the Author

This file is the part of the contract handed to the Author. It has no
expected vectors. Those stay sealed.
Behavior oracle is `oxidezap/whatsapp-rust` at commit
`162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, crate `wacore/appstate`
(`schemas.rs`, `schemas_unlisted.rs`, `validation.rs`,
`validation_generated.rs`, `validation_batch_generated.rs`,
`validation_value.rs`, `processor.rs`, `patch_decode.rs`, and the
key-id collection in `decode.rs`), plus the `Syncd*` /
`ExternalBlobReference` / `SyncActionData` / `PatchDebugData` protobuf
shapes in `waproto` and the binary node shape in `wacore/binary`.
Blood 0.0.22. Std and official Blood packages only. Zero third-party deps.
A divergence between Blood and Rust is a port bug, including pinned
oracle asymmetries. Files stay under 800 lines. English, minimal.

Parcel 4 sealed the appstate crypto core (key expansion, MACs, LTHash,
hash folds, record encode/decode at byte level). This parcel seals what
parcel 4 declared out. It is a standalone Blood package, so the small
crypto and wire primitives it needs are restated here; their semantics
are parcel 4's, unchanged.

## Scope and slices

- 9a: sync action schemas. Collections, patch names, scopes, index
  parts, the generated registry, the unlisted `label_message` schema,
  lookups, known-command and command sanitizing.
- 9b: mutation validation. Protobuf presence validation for patches,
  snapshots, mutations, records, key ids and external references;
  decoded SET batch validation; duplicate patch version and same-index
  batch validation with diagnostic effects.
- 9c: patches. Patch-list node parsing, snapshot and patch processing
  (fold, MAC gates, duplicate index, decode dispatch, added/removed
  MACs), key-id collection, mutation summary.

Out of scope, disjoint from parcel 10 (core): async sync, collection
state machines, persistence, key storage, downloads, event dispatch,
`wacore/src/appstate_sync.rs`, `sync_engine`, and client features.
Key lookup and previous-value-MAC lookup are Blood services (`needs`),
not callbacks. Validation failures are a typed error (`fails`).
The full `SyncActionValue` action tree is core dispatch data: a decoded
mutation carries its raw value bytes and timestamp, not 100 action
variants. Views are zero-copy Rust forms; owned equivalents are covered.

## 1. Data model (proto projection)

Presence is explicit, proto2 style. A present message with an absent
blob differs from an absent message.

- `SyncdRecord { index_present, index_blob, value_present, value_blob,
  key_id_present, key_id }`, blobs and ids `Option<Vec<u8>>`.
- `SyncdMutation { operation: Option<i32>, record_present, record }`.
  Operation 0 is SET, 1 is REMOVE, absent means SET where the oracle
  defaults it, any other value is unsupported where the oracle rejects.
- `SyncdSnapshot { version_present, version: Option<u64>, records,
  mac: Option<Vec<u8>>, key_id_present, key_id }`.
- `ExternalBlobReference { media_key, direct_path, handle,
  file_size_bytes: Option<u64>, file_sha256, file_enc_sha256 }`.
- `SyncdPatch { version_present, version, mutations,
  external_present, external, snapshot_mac, patch_mac, key_id_present,
  key_id, exit_code_present, device_index: Option<u32>,
  client_debug_data }`.
- `PatchDebugData` carries the eleven proto fields; platform is
  `Option<i32>`, the rest bytes / i32 / bool options as in the proto.
- Constructors `empty_record()`, `empty_snapshot()`, `empty_patch()`,
  `empty_external()`, `empty_debug_data()` give all-absent values.
- Wire decode: `decode_syncd_patch(bytes)`, `decode_syncd_snapshot`,
  `decode_external_blob_reference`, `decode_patch_debug_data`,
  `decode_sync_action_data` fail with `DecodeError` (parcel 4 taxonomy
  and wire rules: varint, tag, wire types, groups, unknown fields drop,
  singular duplicates keep last, singular messages merge, string fields
  must be UTF-8, wrong wire on a known field is `WireTypeMismatch`).
  `SyncActionData` decode returns index, raw value bytes, timestamp
  (value field 1 when present), padding and version.
  Encode counterparts write present fields in field order.
- `AppStateError` is parcel 4's taxonomy with `code()`, `message()`,
  `debug()`.

## 2. Slice 9a schemas

- `Collection` variants `Regular`, `RegularLow`, `RegularHigh`,
  `CriticalBlock`, `CriticalUnblockLow`; `wire()` gives `regular`,
  `regular_low`, `regular_high`, `critical_block`,
  `critical_unblock_low`. `collections()` lists them in that order.
- `WAPatchName` variants `CriticalBlock`, `CriticalUnblockLow`,
  `Regular`, `RegularHigh`, `RegularLow`, `Unknown`; `wire()` as above
  plus `unknown`; `reservation_rank()` is 0..5 in variant order above;
  `patch_name_from_wire(s)` maps the five wire names, anything else
  (including `unknown`) to `Unknown`.
- `Scope` variants `Account`, `Chat`, `ChatMessageRange`,
  `ChatOrContact`, `Message`; `wire()` gives `account`, `chat`,
  `chatMessageRange`, `chatOrContact`, `message`.
- `IndexPart` variants `Literal { value }`, `Jid { name }`,
  `BoolString { name }`, `JidOrZero { name }`,
  `Enum { name, proto_enum }`, `StringPart { name }`,
  `Unknown { name }`, with `kind()` and `label()` projections
  (label is the literal value or the part name).
- `Schema { key, name, module, collection, version: u32, scope,
  value_field, value_proto_type, value_enum_fields: Vec<EnumField>,
  chat_jid_index: Option<i64>, index_parts }`;
  `EnumField { field, proto_enum }`.
  `schema_new(key, name, module, collection, version, scope, parts)`
  fills the optional metadata absent, like `Schema::new`.
- `all_schemas()` is the generated registry in oracle order (69
  entries). Registry data is generated from the oracle `schemas.rs` by
  a codegen script in the parcel, not hand-typed.
- `schema_by_name(key)` finds by registry key, first match.
  `schema_by_wire_name(name)` finds by on-wire action name.
  `label_message_schema()` is the unlisted schema; it is not in
  `all_schemas()`.
- `is_known_app_state_command(s)`: true for every registry wire name,
  for `label_message`, and for the legacy aliases `pin` and
  `mark_chat_as_read`; false otherwise, including empty.
- `sanitize_command(s)`: at most 48 chars; log-unsafe chars (C0/C1
  controls, U+061C, U+200E, U+200F, U+2028, U+2029, U+202A..U+202E,
  U+2066..U+206F) become U+FFFD; a 49th char appends U+2026.

## 3. Slice 9b validation

`ValidationError { class, metric: Option<str>, message }` with
`display()` as `class: message`. Fatal errors have class
`SyncdFatalError` and a metric. Check order is the oracle's generated
order; the first failure wins. Truthiness is JS-like over the typed
projection: absent is falsy, present empty bytes are truthy (a bytes
object), present empty string is falsy, numbers test nonzero.

- `validate_external_reference(collection, ref)`: media key, then
  direct path (nullish test: present empty string passes), then file
  sha256, then file enc sha256. Metrics
  `MISSING_EXTERNAL_BLOB_REFERENCE_MEDIA_KEY`, `..._DIRECT_PATH`,
  `..._FILE_SHA256`, `..._FILE_ENC_SHA256`.
- `validate_mutation(collection, mutation)`: operation present
  (`MISSING_MUTATION_OPERATION`), record present
  (`MISSING_MUTATION_RECORD`), then record: index present with blob
  (`MISSING_MUTATION_INDEX`), value present with blob
  (`MISSING_MUTATION_VALUE`), key id present with id
  (`MISSING_MUTATION_KEY_ID`). Present-but-empty blobs pass.
- `validate_patch(collection, patch)` returns `ValidatedPatch
  { patch, debug_data, external: bool, exit_code_present: bool }`:
  version present with value (`MISSING_PATCH_VERSION`); inline and
  external mutations together fail
  (`PATCH_WITH_BOTH_INLINE_AND_EXTERNAL_MUTATIONS`, only when inline
  list is non-empty); snapshot mac present
  (`MISSING_PATCH_SNAPSHOT_MAC`); patch mac present
  (`MISSING_PATCH_MAC`); key id (`MISSING_PATCH_KEY_ID`); client debug
  data, when present, must decode as `PatchDebugData` (dependency
  error class `DecodeError`, message is the decode error message);
  version must fit a JS safe integer, else dependency error class
  `Error`, message `numberOrThrowIfTooLarge is given a non-safe
  integer` — checked only on the return path, after debug decode and
  after external/mutation validation below.
  External arm validates the external reference and reports
  `exit_code_present` false. Inline arm validates each mutation in
  order. Empty inline list with no external arm is valid.
- `validate_snapshot(collection, snapshot)`: version
  (`MISSING_SNAPSHOT_VERSION`), each record in order, mac present
  (`MISSING_SNAPSHOT_MAC`), key id (`MISSING_SNAPSHOT_KEY_ID`), then
  the safe-integer version check.
- `validate_set_mutations(collection, inputs)` where
  `SetMutationInput { index, version, key_id, index_mac, value_mac,
  collection, binary_sync_data }`: each `binary_sync_data` must decode
  as `SyncActionData` (dependency `DecodeError`), carry a value
  (`MISSING_ACTION_VALUE`) with a timestamp
  (`MISSING_ACTION_TIMESTAMP`); a timestamp outside the JS safe range
  fails the safe-integer check first. Returns timestamps in order.
  An empty value message has no timestamp.
- `validate_no_duplicate_patch_version(versions)`: first repeat fails
  fatal `DUPLICATE_PATCH_VERSION_IN_COLLECTION`.
- `validate_no_same_index(mutations, kind)` needs `BatchDiagnostics`:
  `BatchMutation { index, operation, binary_sync_data, key_id }`,
  `SyncDataType` is `Patch`, `Snapshot`, `Local`, `Other(str)`.
  SET and REMOVE index sets are independent; other operations never
  duplicate. On a duplicate, in order: `duplicate` diagnostic, then
  by kind — Patch: report fatal metric
  `SAME_INDEX_FOR_MULTIPLE_MUTATIONS_IN_PATCH` and fail with it;
  Snapshot: report non-fatal
  `SAME_INDEX_FOR_MULTIPLE_MUTATIONS_IN_SNAPSHOT`, inspect all
  mutations (its failure propagates at that point), continue;
  Local: local warning, continue; Other: dependency error class
  `Error` with the oracle match message naming the value (note the
  oracle spelling `succesfully`). Later duplicates repeat the
  diagnostics. `BatchDiagnostics` has a recording layer for tests, a no-op layer,
  and a recording layer whose inspect fails with dependency error
  class `Error`, message `inspect failed`.

## 4. Slice 9c patches

Node model is parcel 8's shape: `Node { tag, attrs, content }` with
`NodeContent` `Bytes`, `String`, `Nodes`, `Empty`. Attribute reads
follow the binary node rules: first attr with a key wins;
`optional_string` never fails; `optional_bool` coerces `1`, `true`,
`True`, `t`, `T`, `TRUE` to true and `0`, `false`, `False`, `f`,
`F`, `FALSE` to false, and any other present value records an attr
error that `finish` reports as a `Binary` patch-decode error
(`Multiple attribute parsing errors: [AttrParse("Failed to parse
bool for key has_more_patches (N bytes)")]`, N the value byte
length), after name/has-more/type/version reads. Unread attributes
are not an error.

- `PatchDecodeError` variants `MissingSyncCollection`,
  `MissingSyncNode`, `MissingCollectionName`, `Binary(str)`,
  `UnmarshalPatch(DecodeError)` with `code()`, `message()`, `debug()`.
  Messages: `missing sync/collection`, `missing sync node in
  response`, `collection missing 'name' attribute`,
  `attribute error: ...`, `failed to unmarshal patch: ...`.
- `CollectionSyncError` variants `Conflict { has_more }`,
  `Fatal { code: u64, text }`, `Retry { code: u64, text }` with
  `display()`: `conflict (has_more=true|false)`,
  `fatal error {code}: {text}`, `retryable error {code}: {text}`.
  Classification: type attr `error` only; missing error child is
  Retry 0 `missing <error> child`; code parse is the oracle's
  (three-digit 400/404/409 fast path, else u16 parse, else 0);
  409 is Conflict carrying has-more, 400/404 Fatal, else Retry.
- `PatchList { name: WAPatchName, has_more_patches, patches,
  snapshot: Option<SyncdSnapshot>, snapshot_ref:
  Option<ExternalBlobReference>, error: Option<CollectionSyncError> }`.
  Node parsing never fills `snapshot` (external only); an unreadable
  snapshot node (non-bytes content or undecodable reference) sets
  Retry 0 `unreadable snapshot reference` unless a collection error
  already exists. Patch children that are not `patch` tags or not
  bytes content are skipped; a bytes patch that fails decode is
  `UnmarshalPatch`. Unknown collection name maps to `Unknown`.
- `parse_patch_list(node)`: descend `sync` then `collection`, else
  `MissingSyncCollection`. `parse_patch_lists(node)`: root may be
  `sync` or carry a `sync` child, else `MissingSyncNode`; every
  `collection` child in order; no children is an empty list.
  `parse_sync_patch_list(node)` and `parse_sync_patch_lists(node)`
  return `PatchListWithVersion { list, version }` where version is
  each collection's `version` attr parsed as u64 (unparseable or
  absent is None).
- `collect_key_ids(snapshot, patches)`: unique key ids in first-seen
  order — snapshot key, snapshot record keys, then per patch patch
  key and record keys of present records. Absent ids skip; present
  empty id is collected.
- Crypto restated from parcel 4: `expand_app_state_keys`,
  `generate_index_mac`, `generate_content_mac`, `generate_patch_mac`
  over a patch, `generate_snapshot_mac`, `value_mac_tail`,
  `lthash_apply`, `HashState { version, hash, mac_mismatch_fatal,
  bootstrapped }`, `hash_state_new`, `has_baseline`, record
  encode/decode (`encode_record`, `decode_record` returning
  `DecodedMutation { operation, index, index_bytes, value_present,
  value_bytes, timestamp, padding, version, index_mac, value_mac }`),
  index JSON list parse. `encode_record_live` needs
  `std.sys.Random`.
- Services: `AppStateKeys.expanded(key_id)` and
  `PrevValueMacs.prev(index_mac)`, both fail `AppStateError`, with
  fixed-entry layers for tests. A missing key in the fixed layer is
  `KeyNotFound`; a missing previous MAC is None.
- `process_snapshot(snapshot, state, validate_macs, collection)`
  needs `AppStateKeys`, fails `AppStateError`, returns
  `ProcessedSnapshot { state, mutations, mutation_macs }` and does
  not mutate the caller's state value. Semantics: state version
  becomes snapshot version (absent is 0); fold dedups last record
  per index (absent index shares the empty key, valueless records
  skip the fold); any valueless record fails `MissingValueBlob`
  before MAC or key lookup; with validation, missing mac or key id
  is `SnapshotMACMissing`, key lookup failure propagates, MAC
  mismatch is `SnapshotMACMismatch`; winners decode in input order
  as SET, each needs a present key id (`MissingKeyId`) and keys;
  mutation MACs pair index MAC with trailing value MAC.
  Without validation, mac and snapshot key are not consulted, record
  decode still requires index MAC presence.
- `process_patch(patch, state, validate_macs, collection)` needs
  `AppStateKeys` and `PrevValueMacs`, returns
  `PatchProcessingResult { state, mutations, added_macs,
  removed_index_macs }`. Check order: version must be state+1 unless
  no prior state (version 0 and zero hash), else
  `PatchVersionMismatch`; unknown operations fail
  `UnsupportedSyncdOperation` before state change; with validation,
  missing/empty patch key id is `MissingKeyId`, missing patch mac
  `PatchMACMismatch`, missing snapshot mac
  `PatchSnapshotMACMismatch`, all before the hash update. Hash
  update is parcel 4's apply with previous-MAC resolution: an
  in-patch SET tail answers a later SET on the same index, never a
  REMOVE; previous lookup failure becomes `MismatchingLTHash`.
  Then aggregate MAC validation (patch mac fatal, snapshot mac
  divergence sets `mac_mismatch_fatal` and continues), duplicate
  index within one operation fails `DuplicateIndexInPatch`
  (validation only), then present records decode in order; SET adds
  a mutation MAC, REMOVE adds a removed index MAC; mutations without
  a record are skipped in decode but still counted in the hash rules
  above. On any failure the caller's state value is unchanged
  (value semantics); the returned state carries the new version.
- `validate_patch_macs(patch, state, keys, collection,
  has_missing_remove)` and `validate_snapshot_mac(snapshot, state,
  keys, collection)` as in parcel 4, over the typed patch/snapshot.
- `mutation_summary(mutations)`: aggregate `(operation, command)`
  counts, command is index[0] when known, `<unknown-command>` when
  present but unknown, `<no-command>` when absent/empty; operation
  text SET/REMOVE/UNKNOWN; order count desc, first appearance asc;
  top 12 entries, remainder folds into `… +N more`; counts above 1
  render `×N`; entries join with `, `. Known commands render through
  `sanitize_command`.
