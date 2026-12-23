# Parcel 4 (waproto + appstate) public spec for the Author

This file is the part of the contract the Controller hands to the Author.
It has no expected vectors. Those stay sealed.
Behavior oracle is `oxidezap/whatsapp-rust` at commit `3c7875effacf5bb2f584f55471f21f4dcb32b895`, crates `waproto` and `wacore/appstate`.
Blood 0.0.19. Std and official Blood packages only. Zero third-party deps.
A divergence between Blood and Rust is a port bug, including pinned oracle asymmetries.

## Scope

In scope:

- Protobuf wire codec (raw fields, groups, limits, error taxonomy).
- Schema driven owned messages for the core registry in section 4. The registry has 152 messages. It is the `ClientPayload` closure, the `Syncd*` set, `SyncActionValue` with its full nested closure, `ADVKeyIndexList`, `QP.FilterClause` tree, and small scalar vehicle messages. Generated tables must come from `whatsapp.proto` at the pinned commit by codegen, not by hand.
- Appstate pure core. Key expansion, index/content/patch/snapshot MACs, LTHash, hash state folds, aggregate MAC validation, and record encode/decode at SyncActionData byte level.

Out of scope:

- The other `whatsapp.proto` messages outside the registry (about 250 types). No handshakes. `HandshakeMessage` and `CertChain` were parcel 2.
- Views, owned views, size caches, retained buffer identity, and the element memory budget. Those measure Rust allocation and struct sizes. The element memory error variant exists in the taxonomy only.
- Appstate processor dispatch over collections, patch and snapshot node parsing, schema registry and mutation validation under `wacore/appstate/src/schemas*` and `validation*`, async sync, key lookup callbacks, and persistence. This parcel stops at pure MAC/hash/record functions with keys and previous MACs passed in.
- MessageSet and custom representation fields. No core field uses them.
- Serde forms of messages and enums.

## 1. Constants

- `MAX_FIELD_NUMBER = 536870911` (2^29 - 1).
- Reserved field numbers 19000 to 19999 are legal on the wire.
- `MAX_MESSAGE_BYTES = 2147483647`.
- Default recursion limit is 100. Default unknown field limit is 1000000.
- LTHash info is `WhatsApp Patch Integrity`, output 128 bytes.
- Appstate key expansion info is `WhatsApp Mutation Keys`, output 160 bytes.

## 2. Wire codec

Varint encode is canonical shortest form. Decode accepts non-canonical forms up to 10 bytes.
The 10th byte must be 0x00 or 0x01. Any other 10th byte is `VarintTooLong`, including a continuation bit.
A truncated varint or tag is `UnexpectedEof`.

Tag decode reads one varint. A value above u32 max is `InvalidFieldNumber`.
Wire type is the low 3 bits. Values 6 and 7 are `InvalidWireType(w)`.
Field number is the rest. Zero is `InvalidFieldNumber`.
The checks run in the order above. A tag with wire 6 and field 0 reports the wire error first.

Fixed32 and fixed64 are little endian. Length delimited reads a varint length then that many bytes.
A length past the buffer is `UnexpectedEof`. There is no allocation from the declared length.

Groups have no fields in the schema. Unknown groups nest by field number.
A mismatched end tag is `InvalidEndGroup(n)` with the end tag number.
An unterminated group is `UnexpectedEof`.
At message top level an end group tag on an unknown field is `InvalidWireType(4)`.
On a known field it is a wire type mismatch (section 3).

Recursion uses one counter for nested messages and nested groups.
The counter starts at the configured recursion limit. Each descent needs a positive counter and decrements it.
With limit 100 a group nest of 100 is accepted and 101 fails.
With limit 100 a message nest of 101 total messages is accepted and 102 fails.

Size limit is checked once on the whole input before decode.
The effective limit is the configured maximum capped at 2 GiB - 1.
An input over the effective limit is `MessageTooLarge`.

Unknown fields are dropped. Each unknown field is charged before its payload is skipped.
The charge is shared across the whole decode tree. Exhaustion is `UnknownFieldLimitExceeded`.
An unknown length delimited field with a truncated payload reports the limit error first when both apply.

Raw API:

- `decode_fields(input)`, `decode_fields_with(input, opts)` return raw fields in wire order.
- `encode_fields(fields)` returns canonical wire. A field number of 0 or above the max is `InvalidFieldNumber`.
- `sint32_decode(input)` reads one varint and applies zigzag with u32 truncation.

## 3. Schema codec

Kinds and wire types:

| Kind | Wire | Value |
|---|---|---|
| bool, enum, int32, int64, sint32, sint64, uint32, uint64 | 0 | varint |
| fixed64, sfixed64, double | 1 | 8 bytes LE |
| string, bytes, message, packed repeated | 2 | length delimited |
| fixed32, sfixed32, float | 5 | 4 bytes LE |

Presence is explicit and proto2 style. An absent optional field is not emitted.
A present zero, empty string, or empty bytes value is emitted.
Singular scalar, string, and bytes duplicates keep the last value.
Singular message duplicates merge field by field.

Required fields have no decode error when missing.
Encode emits a default for an absent required field.
The default is zero for numbers, false for bool, empty for string and bytes, an empty message for message kind, and the first declared value for enums.

Repeated fields accept packed and unpacked wire for packable kinds.
Encode is packed only when the schema says packed, otherwise one tag per element.
A packed payload with a truncated element varint is `UnexpectedEof`.

A known field with a wrong wire type is `WireTypeMismatch` with the natural wire of the kind as expected.
A packed-declared field also reports its natural wire, not length delimited.

Integer decode truncates the varint to the target width.
Int32 and enum reinterpret the low 32 bits as signed. Int64 reinterprets all 64 bits.
Sint kinds use zigzag after truncation to 32 or 64 bits.
Bool decode is any nonzero varint becomes true. Bool encode is 0 or 1.
Enum encode writes the i32 sign extended to u64, so negatives take 10 bytes.
Float and double pass through bit patterns unchanged.

String fields must be valid UTF-8 or the error is `InvalidUtf8`.
Bytes fields are opaque.

Unknown enum values in a closed enum are dropped and charged as unknown fields.
A dropped closed enum value does not overwrite an earlier valid value and does not mark presence.
Unknown values in an open enum are preserved as their i32 number.
The only open enums in the registry are `SyncdMutation.SyncdOperation` and `SyncActionValue.StatusPrivacyAction.StatusDistributionMode`.

Encode writes fields in schema declaration order.
Decode returns fields in schema declaration order, with repeated entries in encounter order.
An unknown message name is a `Custom` decode error.

Encode budget uses `encode_named_budget(name, fields, budget)`.
The computed size is checked against the 2 GiB limit first, then the budget.
Over budget is `ExceedsBudget { len, max_bytes }` before any bytes are returned.

Map fields appear once in the registry closure (`music_user_id_map`).
A map entry is a synthetic message named `<owner>.<field>~entry` with key field 1 and value field 2.
Decode dedups by key with the last entry winning.
Encode writes entries in input order. Multi-entry map encode order is not pinned beyond the single entry and duplicate key cases.

## 4. Core registry

Roots are `ClientPayload`, `SyncdPatch`, `SyncdSnapshot`, `SyncdMutations`, `SyncActionData`, `ADVKeyIndexList`, `QP.FilterClause`, `Point`, `EphemeralSetting`, `SignedPreKeyRecordStructure`, `RecentEmojiWeight`, `PaymentBackground`, and `Citation`.
The registry is their full type closure, 152 messages including `SyncActionValue` and all nested action types.
Scalar vehicle messages exist only to pin fixed, float, and double kinds. They are real proto messages.

## 5. Appstate keys and MACs

Key expansion is HKDF-SHA256 with no salt and info `WhatsApp Mutation Keys`, length 160.
Split order is index, value encryption, value MAC, snapshot MAC, patch MAC, 32 bytes each.
Any master key length is accepted.

LTHash expands each operand with HKDF-SHA256, no salt, info `WhatsApp Patch Integrity`, length 128.
It adds or subtracts pointwise as little endian u16 lanes with wrap.
`lthash_apply(base, subtract, add)` subtracts first, then adds. Base is 128 bytes in all uses here.

Index MAC is HMAC-SHA256 over the raw index bytes with the index key.

Content MAC is the first 32 bytes of HMAC-SHA512 with this input order:

1. One byte, operation plus 1. Set is 0 so the byte is 1. Remove is 1 so the byte is 2.
2. Key ID bytes.
3. Data bytes. For records this is IV plus ciphertext.
4. Eight bytes with only the last byte set to `(key_id_len + 1) mod 256`.

Patch MAC is HMAC-SHA256 with the patch MAC key. Input order is snapshot MAC bytes when present, then each mutation value tail in order, then the version word, then the collection name bytes.
A mutation contributes only when its record is present and its value blob is present. Remove mutations contribute too.
The version word is eight bytes. The low four bytes are the big endian u32 of version mod 2^32. The top four bytes are zero.

Snapshot MAC is HMAC-SHA256 with the snapshot MAC key over hash bytes, then the version word, then the name bytes.

The value MAC tail of a blob follows WA Web slice arithmetic.
At length 32 or more it is the last 32 bytes.
Below 32 the start is `max(0, 2*len - 32)`. Empty folds empty. Length 31 folds the last byte.

## 6. Hash state

`HashState` is version, 128 byte hash, fatal flag, and bootstrapped flag.
`has_baseline` is bootstrapped or version above zero. The index value map is caller storage and stays out.

Fold from records dedups by index MAC bytes. Absent index, absent blob, and empty blob share the empty key.
The last record per key wins. Records with no value blob are skipped and counted as valueless, before any unkeyed count.
Each surviving record folds its value MAC tail through LTHash add. Report folded, unkeyed, and valueless counts.

Apply patch mutations takes previous value MACs aligned by mutation index.
An absent operation means SET. An unknown operation fails with `UnsupportedSyncdOperation(op)` and leaves the hash unchanged.
SET mutations with a value blob add their tail.
When every mutation has an index MAC, a SET whose index is also REMOVEd in the same patch does not subtract its previous value.
Other indexed mutations subtract their previous value MAC when present.
A REMOVE with no previous value sets the missing flag and is not an error.
All subtractions then additions go through one LTHash step.

Snapshot MAC validation fails `SnapshotMACMissing` with no MAC and `SnapshotMACMismatch` on mismatch.

Patch MAC validation checks patch MAC first. Missing or wrong patch MAC is `PatchMACMismatch`.
A missing snapshot MAC is then `PatchSnapshotMACMismatch`.
When the fatal flag is set the snapshot comparison is skipped and the result is not diverged.
Otherwise a snapshot mismatch returns diverged true and is not an error.

## 7. Records

Plaintext is a `SyncActionData` message. Field 1 is the index bytes and is always present on encode, even when empty.
Field 2 is the encoded `SyncActionValue`. Encode embeds caller bytes verbatim, so callers pass the canonical encoding from `encode_named`.
Field 3 is padding, present and empty on encode. Field 4 is the i32 schema version, present on encode.

Value blob layout is IV (16) then AES-256-CBC with PKCS#7 padding, then the 32 byte content MAC.
The MAC input is IV plus ciphertext as in section 5.
The encryption key is the value encryption subkey. The IV is a parameter.

Decode checks run in this order:

1. No value blob is `MissingValueBlob`.
2. Blob under 48 bytes is `ValueBlobTooShort`.
3. With validation on, content MAC mismatch is `MismatchingContentMAC`.
4. Padding or CBC failure is `DecryptionFailed`.
5. Plaintext that is not a valid `SyncActionData` is `DecodeFailed`. Unknown fields inside drop. The inner `SyncActionValue` is schema validated.
6. With validation on, a missing index blob is `MissingIndexMAC`, then an index MAC mismatch is `MismatchingIndexMAC`. The index bytes default to empty when the plaintext has no index field.
7. A record with no index blob fails `MissingIndexMAC` even with validation off.

Decode returns index bytes, padding, and version from the plaintext, the canonical re-encoded value bytes, the stored index MAC, and the trailing value MAC.
The record key ID field is ignored. The key ID parameter is authoritative for the content MAC.

The index list parses the index bytes as a JSON array of strings.
Any parse failure returns an empty list. That includes invalid UTF-8, non-strings, trailing data, bad escapes, and lone surrogates.
Valid string escapes and surrogate pairs decode per JSON.

## 8. Candidate API

All types live in namespace `parcel4_waproto`.

Errors with `code()`, `message()`, and `debug()`:

- `DecodeError` with variants `UnexpectedEof`, `VarintTooLong`, `InvalidWireType(u64)`, `InvalidFieldNumber`, `MessageTooLarge`, `WireTypeMismatch { field_number, expected, actual }`, `InvalidUtf8`, `RecursionLimitExceeded`, `InvalidEndGroup(u64)`, `InvalidMessageSet(str)`, `UnknownFieldLimitExceeded`, `ElementMemoryLimitExceeded`, `Custom(str)`.
- `EncodeError` with `MessageTooLarge` and `ExceedsBudget { len, max_bytes }`.
- `AppStateError` with the 19 variants in `fixtures/errors.json`.

Wire:

- `DecodeOptions { max_message_size, unknown_field_limit, recursion_limit }`, `default_options()`, `effective_max_message_size(opts)`.
- `RawValue`, `RawField`, `decode_fields`, `decode_fields_with`, `encode_fields`, `sint32_decode`.

Schema:

- `Kind`, `FieldSpec` with `field_spec(...)` constructor, `MessageSpec`, `Value`, `Field`.
- `encode_named(name, fields)`, `encode_named_budget(name, fields, budget)`, `decode_named(name, input, opts)`.
- `encode_with(schemas, name, fields, budget)`, `decode_with(schemas, name, input, opts)`, `builtin_schemas()`.

Appstate:

- `ExpandedKeys`, `expand_app_state_keys(key_data)`.
- `generate_index_mac(index, key)`, `generate_content_mac(operation, data, key_id, key)`.
- `generate_patch_mac(snapshot_mac, blobs, name, key, version)`, `generate_snapshot_mac(version, hash, name, key)`.
- `validate_snapshot_mac(...)`, `validate_patch_macs(...)` returning the diverged flag.
- `lthash_apply(base, subtract, add)`, `value_mac_tail(blob)`, `value_mac_start(len)`.
- `HashState`, `hash_state_new()`, `RecordParts`, `FoldOutcome`, `fold_records(state, records)`.
- `MutationMacPart`, `ApplyOutcome`, `apply_patch_mutations(state, mutations)`.
- `encode_record(operation, index, value_bytes, version, keys, key_id, iv)`, `RecordInput`, `DecodedRecord`, `decode_record(operation, record, keys, key_id_param, validate)`, `parse_index_list(index_bytes)`.

Exact error strings are in `fixtures/errors.json`. The sealed runner compares code, message, and payload fields.

## 9. Invariants

- Random wire and message inputs never trap. Successful decodes re-encode to a fixed point.
- LTHash add then subtract of the same items returns the base.
- Record encode then decode round-trips under the same keys.
- A tampered snapshot MAC never validates.
