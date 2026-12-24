# Parcel 7 (message) public spec for the Author

This file is the part of the contract handed to the Author. It has no expected vectors. Those stay sealed.
Behavior oracle is `oxidezap/whatsapp-rust` at commit `3c7875effacf5bb2f584f55471f21f4dcb32b895`, crates `wacore` and `wacore/binary`, plus the `<enc>` selection rule in `src/message.rs` of the top crate.
Blood 0.0.22. Std and official Blood packages only. Zero third-party deps.
A divergence between Blood and Rust is a port bug, including pinned oracle asymmetries.

## Scope

In scope, all pure functions below.

- JID parse, render, families, equality.
- Message stanza parse into the info record in section 4.
- `<enc>` selection for one device, enc classification into session, group and bot buckets.
- Message padding length check and removal.
- Participant list hash and broadcast hash check.
- Status stanza participant build and recipient assembly.
- Retry receipt key bundle build.

Out of scope for this parcel.

- The send pipeline. DM, group, status and newsletter sends, device fanout, Signal session encrypt, sender key encrypt, and reporting tokens are deferred.
- Decrypt and dispatch. Session and group decrypt, SKDM handling, custom enc handlers, ack and nack sending, retry receipt sending, LID and PN cache learning, durability, dedup and storage are deferred.
- Plaintext protobuf decode of `wa.Message`, device-sent unwrap at proto level, history sync and protocol message handling are deferred.
- The `<verified_name>` cert child. The `verified_name` integer attribute is in scope. Cert bytes decode is deferred.
- Node string content and JID valued attributes. The candidate node model in section 3 has bytes or child nodes only.
- Out of range timestamps. The oracle falls back to the current time there. That case stays out of the fixtures.

## 1. Constants

- `MAX_RETRY_COUNT = 5`. Retry counts from the wire clamp to this value.
- `SERVER_ID_MIN = 99` and `SERVER_ID_MAX = 2147476647`. The plain server id keeps values in this range only.
- `TIMESTAMP_MIN_MS = -8334601228800000` and `TIMESTAMP_MAX_MS = 8210266876799999`. Millis values outside this range are invalid timestamps.

## 2. JID

Servers and wire names are `Pn` for `s.whatsapp.net`, `Lid` for `lid`, `Group` for `g.us`, `Broadcast` for `broadcast`, `Newsletter` for `newsletter`, `Hosted` for `hosted`, `HostedLid` for `hosted.lid`, `Messenger` for `msgr`, `Interop` for `interop`, `Bot` for `bot`, and `Call` for `call`.
The string `c.us` parses to `Pn` and renders back as `s.whatsapp.net`.

Parse has a fast scan and a fallback. Both produce the same struct fields `user`, `server`, `agent`, `device`, `integrator`. Integrator is always 0 from parse.

Fast scan.

- Find the first `@`. No `@`, or `@` at position 0, goes to the fallback.
- The user part is before `@`. The server string is after it.
- A decimal device or agent part parses with an optional leading `+`, then digits, fitting `u16`. Any other form gives 0 in the fast scan. It is not an error there.
- Server `Lid` keeps dots in the user. The device is the part after the last `:` in the user part, or 0 when that part does not parse. Agent is 0.
- Every other server, known or not, splits the user part after the last `:` before `@` off as device with the same rule. The agent is the part after the last `.` in what is left of the user. The agent is taken only when that part parses as `u16` and is at most 255. Otherwise the whole part stays in the user and the agent is 0.
- An unknown server goes to the fallback. The fast scan result is used only when the server is known.

Fallback.

- Split at the first `@` into user part and server part. With no `@`, the user part is empty and the server part is the whole string.
- Empty user part with an unknown server is `InvalidFormat("unknown server (N bytes)")` where N is the byte length of the server part.
- Server part `lid` takes the user part before the last `:` as user. The device after it parses as Rust `u16`. A parse failure is a `Parse` error, not 0.
- Other servers take the part after the last `:` in the user part as device with a Rust `u16` parse. A failure is a `Parse` error.
- Then the part after the last `.` in the remaining user parses as Rust `u16`. On success over 255 the error is `InvalidFormat("Agent component out of range: N")`. On success at most 255 the user loses that part and it becomes the agent. On failure the user stays whole.
- The server part must be known at the end, else `InvalidFormat("unknown server (N bytes)")`.

Rust `u16` parse errors carry a kind. Empty input is kind `Empty` with message `cannot parse integer from empty string`. A bad digit, sign included, is kind `InvalidDigit` with message `invalid digit found in string`. Overflow is kind `PosOverflow` with message `number too large to fit in target type`.

Render writes the server wire name alone when the user is empty. Otherwise it writes user, then `.agent` only when the agent is over 0 and the server renders an agent, then `:device` only when the device is over 0, then `@server`.

The phash form writes the server wire name alone for an empty user. Otherwise it writes `user.0:device@server` with a literal `0`. The agent never appears.

Families.

- PN family is `Pn` or `Hosted`. LID family is `Lid` or `HostedLid`.
- `renders_agent` is false for `Pn`, `Lid`, `Hosted` and `HostedLid`. It is true for the rest.
- Group is server `Group`. Newsletter is server `Newsletter`. Status broadcast is server `Broadcast` with user `status`.
- Bot is server `Bot`, or server `Pn` with device 0 and a user starting with `1313555` or `131655500`.

Equality compares user, server, device, integrator, and agent only where the server renders an agent. The agent is inert on PN, LID and hosted servers.
Same user compares the user string only, across servers.
Matches own or own LID means same user as own PN or same user as own LID when present.

## 3. Node model

The candidate node is `Node { tag, attrs, content }`.
`Attr` is `{ key, value }` with string values. Lookup by key returns the first match.
`NodeContent` is `Bytes(Vec<u8>)`, `Nodes(Vec<Node>)`, or `Empty`.
Children of a node are the `Nodes` list when the content is `Nodes`, and no children otherwise.

## 4. Message info parse

`parse_message_info(node, own_jid, own_lid)` reads stanza attributes and a few children. It returns the info record or a typed error.
Attribute reads happen in this order. Reads marked soft turn a bad value into an absent value and never fail the parse. Reads marked hard fail the parse.

1. `id` hard. Missing is `Attribute(MissingAttr("id"))`. Empty is `EmptyId`.
2. `from` hard as JID. Missing is `MissingAttr("from")`. A bad JID is `Attribute(InvalidJid(..))` with the parse error inside.
3. `addressing_mode` soft. `pn` is `Pn`, `lid` is `Lid`, anything else is absent.
4. `peer_recipient_pn` soft as JID.

Routing picks one branch from `from`.

Broadcast, server `Broadcast`.

- `participant` hard as JID. Missing or bad fails as above with key `participant`.
- Chat is `from` as parsed. Sender is the participant. Group flag is true.
- Broadcast list owner is the participant, unless the `from` user is `status`, then absent.
- Sender alt is `participant_lid` when the participant is PN family, `participant_pn` when LID family, else absent. These reads are soft.

Group, server `Group`.

- Sender is the hard `participant` JID. Chat is `from`. Group flag is true.
- Sender alt reads `participant_pn` in LID mode, `participant_lid` in PN mode, and stays absent with no mode. Soft reads.

Own, `from` matches own PN or own LID by user.

- `recipient` hard as JID when present. Absent stays absent. A bad value fails the parse.
- Chat is the recipient at non-AD form, or `from` at non-AD form when there is no recipient. Sender is `from` as parsed. From-me is true. Group flag is false.
- Recipient alt is the `peer_recipient_pn` value only when the recipient is LID family with a non-empty user and the peer PN is PN family with a non-empty user. Else absent.
- Sender alt is own PN JID when the `from` server is exactly `Lid`. It is own LID when the `from` server is exactly `Pn` and own LID is present. Else absent.

Direct, every other `from`.

- Chat is `from` at non-AD form. Sender is `from`. From-me is false.
- Sender alt reads `sender_pn` when the `from` server is exactly `Lid`, else `sender_lid`. Soft, so a PN sender reads `sender_lid` and so does every other server.

Non-AD form drops the device and the agent. Integrator stays.

After routing.

- `bcl_participants` fills only for broadcast `from`. It collects the `jid` attributes of the `to` children of a `participants` child, in order. Bad JIDs are skipped. Group stanzas leave it empty.
- `category` maps absent and empty to `Empty`, `peer` to `Peer`, and any other string to `Other` with the string kept.
- `type` is absent when the attribute is absent. Known wires are `text`, `media`, `medianotify`, `pay`, `poll`, `reaction`, `event`. Any other string, empty included, is `Unknown` with the string kept.
- `server_id` parses as Rust `u64`, soft. The plain field keeps the value as `i64` only in `99..=2147476647`, else 0. The newsletter field keeps the raw parsed value when the chat is a newsletter, with no range filter, and stays absent otherwise. Absent and bad input give 0 and absent.
- Chat with a newsletter server gets device 0 and agent 0. The branches above already made the direct and own chats non-AD. Sender keeps its device.
- `is_offline` is true when an `offline` attribute is present, with any value.
- `push_name` is the `notify` attribute or empty.
- `timestamp` is the `t` attribute parsed as Rust `i64`, soft. Missing and bad give 0. The field holds whole seconds. Conversion to an instant and the out of range fallback to now stay out of scope.
- `edit` maps absent and empty to `Empty`, `1` to `MessageEdit`, `2` to `PinInChat`, `3` to `AdminEdit`, `7` to `SenderRevoke`, `8` to `AdminRevoke`, and any other string to `Unknown` with the string kept.

Enrichment, all soft.

- `sts` parses as `u64` then to `i64`. Overflow on either step gives absent. The field is `server_timestamp_us`.
- `verified_level` is the raw string.
- `verified_name` attribute parses as `u64` then to `i64`. The field is `verified_name_serial`. The cert child is out of scope.

Status flag. `is_status_stanza` is true when the tag is `status` and `from` is not a newsletter.

Meta info. The meta record is present when any of these holds. The stanza is a status stanza with group `from` and the record starts with group status true. A `meta` child exists. A `reporting` child holds a `reporting_tag` or `reporting_token` child with bytes content.

A `meta` child fills fields from its attributes, all soft.

- `is_group_status` is true when the attribute is `true`, ORed with the status rule above.
- `session_scope` keeps only `default`, `status`, `pq`.
- `content_type`, `appdata`, `target_id`, `thread_msg_id` are raw strings.
- `target_sender_jid`, `target_chat_jid`, `thread_msg_sender_jid` are soft JIDs.
- `poll_type` reads `polltype` only when the stanza type is `Poll`. Values are `creation`, `quiz_creation`, `vote`, `result_snapshot`, `edit`. Unknown gives absent.

Scheduled meta. When the `meta` child type is `scheduled_message`, scheduled fields read from it.

- `st` parses as `u64` and must be over 0. A `key` child must exist. Its `rkid` attribute must be non-empty. Any failure leaves scheduled absent.
- Reveal key reads only when the sender is from-me. Bytes content of length 32 is the key. Other bytes content is hex text that must decode to 32 bytes. A bad hex leaves scheduled absent.
- With a peer sender the reveal key is absent and scheduled is still present.

Reporting. `reporting_tag` and `reporting_token` hold bytes content of those children when present.
The token version is the `v` attribute as `i64` through `u64`, defaulting to 1 when missing or bad. It is present only with a token.

Bot info. A `bot` child makes the bot record present. `edit` maps `first`, `inner`, `last`, else absent. `edit_target_id` is a raw string. `sender_timestamp_ms` parses as `u64` then `i64`, then must sit in the timestamp millis range. Else absent. The field holds millis.

## 5. Enc selection and classify

Selection returns enc nodes in this order.

1. Direct `enc` children of the stanza, in order.
2. For each `to` child of a `participants` child, in order, when own JID is present and its `jid` attribute matches own, its `enc` children, in order.

The `jid` match parses the attribute string as a JID and compares by section 2 equality. A bad parse never matches. No own JID means no per-device nodes.

Classify walks the selected nodes in order.

- Retry count is the `count` attribute as `u64`, clamped to `MAX_RETRY_COUNT`, else 0. The max runs over every selected node, skipped ones included.
- Hide flag is true when any selected node has `decrypt-fail` equal to `hide`.
- A node with no `type` attribute is skipped silently.
- A node whose content is not bytes is skipped silently.
- Padding version is the `v` attribute as `u64` cast to `u8` with wrap, default 2.
- Types `pkmsg` and `msg` go to session. `skmsg` goes to group. `msmsg` goes to bot. Any other type string goes to the unknown list in encounter order, duplicates kept.
- Each payload keeps ciphertext bytes, enc type, padding version, retry count, its index in the selected order, and the raw `state` and `session_type` attributes when present.

Ordering violation is true when the session and group buckets are both non-empty and the first selected node has type `skmsg`.

Media type is the `mediatype` attribute of the first selected node that has one, mapped by the EncMediaType wire table. Unknown strings stay `Unknown` with the string kept. No such node gives absent. Values after the first are dropped.

EncMediaType wires are `image`, `instant_image`, `video`, `ptv`, `audio`, `ptt`, `location`, `vcard`, `document`, `url`, `call`, `gif`, `future`, `contact_array`, `livelocation`, `profile_pic`, `sticker`, `sticker_pack`, `hsm`, `product_image`, `template`, `md_app_state`, `md_history_sync`, `list`, `list_response`, `button`, `button_response`, `order`, `product`, `native_flow_response`, `group_history`, `music`, `collection`.

## 6. Padding

Version 3 returns the full length with no check, empty input included.
Any other version reads the last byte as the pad length. Empty input is `Empty`. A pad length of 0 or over the input length is `InvalidLength(n)`. A tail that is not all pad length bytes is `InvalidBytes`. Otherwise the result length is the input length less the pad length, and unpad returns that prefix.

## 7. Phash

Each device renders in phash form. The forms sort bytewise, duplicates kept, and join with no separator.
The hash is SHA-256 of the joined bytes. Take the first 6 bytes, standard base64 with no padding, and prefix `2:`.
Broadcast hash check is equality with the computed hash, empty list included. The empty list hashes to its own value. It is not a pass.

## 8. Status build

Ensure participants takes a stanza and recipient user JIDs.

- Bare `to` nodes carry `jid` at non-AD form of each recipient.
- When the stanza content is nodes, look for the first `participants` child.
- With a participants child, existing users are the user parts of parsed `jid` attributes on its direct children, any tag. Bad JIDs are skipped. Additions are the recipients whose user is not in that set, in order, duplicates kept.
- Additions append when the participants content is nodes. When it is bytes or empty, additions replace the content as nodes only when non-empty. With no additions the content stays as is.
- With no participants child, a new one with bare `to` nodes for every recipient is inserted at stanza child index 0.
- When the stanza content is not nodes, it becomes an empty node list first. Bytes content is lost. Then the participants node inserts at 0.

Assemble recipients takes optional resolved JIDs and own LID.

- Flatten the options in order. Keep the first JID per user string. Later same-user entries drop, across servers.
- An empty result is the error `No valid status recipients after LID resolution`.
- When no kept user equals the own LID user, append own LID at non-AD form.

## 9. Retry keys build

The output node is `keys` with no attributes and these children in order. `type` holds bytes `[5]`. `identity` holds the identity public bytes as given. `key` holds `id` then `value`. `skey` holds `id`, `value`, `signature`. An optional `device-identity` holds its bytes last.
Each `id` holds the low 3 bytes of the id in big endian. High bytes drop. Key material writes as given with no length check.

## 10. Errors

Error types expose `code()`, `message()`, and `debug()`.

`PaddingError` codes are `Empty`, `InvalidLength`, `InvalidBytes`.

`JidError` codes are `InvalidFormat` and `Parse`. Messages are the display strings from section 2. Debug is the variant form with Rust debug string quoting. `Parse` debug names the kind token.

`BinaryError` codes are `MissingAttr`, `AttrParse`, `InvalidJid`. Messages are `Missing required attribute: {s}`, `Attribute parsing failed: {s}`, and `JID parsing error: {jid message}`.

`InfoError` codes are `EmptyId` and `Attribute`. The empty id message is `message stanza has an empty required 'id' attribute`. Attribute messages pass through. Debug wraps the inner debug.

## 11. Candidate API

All types live in namespace `parcel7_message`.

JID.

- `Server` with `wire()` and `renders_agent()`.
- `Jid { user, server, agent, device, integrator }` with `render()`, `phash_form()`, `is_pn_family()`, `is_lid_family()`, `is_group()`, `is_newsletter()`, `is_status_broadcast()`, `is_bot()`.
- `parse_jid(s)`, `jid_eq(a, b)`, `jid_same_user(a, b)`, `jid_matches_user_or_lid(j, own, own_lid)`, `jid_to_non_ad(j)`.
- `JidError` with `InvalidFormat(str)` and `Parse(str)` holding the kind token `Empty`, `InvalidDigit`, or `PosOverflow`.

Node.

- `Attr { key, value }`, `NodeContent { Bytes, Nodes, Empty }`, `Node { tag, attrs, content }`.
- `node_attr(node, key)` returns the first value or absent.

Info.

- `AddressingMode { Pn, Lid }`, `MessageCategory { Empty, Peer, Other }`, `StanzaMessageType { Text, Media, MediaNotify, Pay, Poll, Reaction, Event, Unknown }`, `PollType { Creation, QuizCreation, Vote, ResultSnapshot, Edit }`, `EditAttribute { Empty, MessageEdit, PinInChat, AdminEdit, SenderRevoke, AdminRevoke, Unknown }`, `BotEditType { First, Inner, Last }`, each with `wire()`.
- `MessageSource`, `MsgMetaInfo`, `ScheduledMeta`, `MsgBotInfo`, `MessageInfo` with the fields named in section 4. The stanza type field is named `stanza_type`.
- `parse_message_info(node, own_jid, own_lid)`.

Enc.

- `EncType { PreKeyMessage, Message, SenderKey, MessageSecret }` with `wire()`, `is_session()`, `is_bot_secret()`, and `enc_type_from_wire(s)`.
- `EncMediaType` with the section 5 wires and `Unknown(str)`, each with `wire()`.
- `EncPayload`, `EncClassify`, `selected_enc_nodes(stanza, own_jid)`, `classify_enc_nodes(stanza, own_jid)`.

Padding, phash, status, retry.

- `PaddingError` with `code()`, `message()`, `debug()`. `unpadded_message_len(data, version)`, `unpad_message(data, version)`.
- `participant_list_hash(devices)`, `validate_bcl_hash(devices, expected)`.
- `StatusRecipientsError { NoValidRecipients }` with `code()`, `message()`, `debug()`.
- `ensure_status_participants(stanza, participants)`, `assemble_status_participants(resolved, own_lid)`.
- `build_retry_keys_node(identity_pub, prekey_id, prekey_pub, signed_prekey_id, signed_prekey_pub, signature, device_identity)`.

Errors.

- `BinaryError { MissingAttr, AttrParse, InvalidJid }`, `InfoError { EmptyId, Attribute }`, each with `code()`, `message()`, `debug()`.

## 12. Invariants

- Phash does not change when the participant list order changes.
- Unpad never traps on random input. A success length is at most the input length. Version 3 keeps the length.
- A rendered JID reparses to the same render.
