# Parcel 8 IQ and stanza public spec for the Author

This file is the part of the contract handed to the Author. It has no expected vectors. Those stay sealed.
Behavior oracle is `oxidezap/whatsapp-rust` at commit `162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, crate `wacore` (`src/iq`, `src/stanza`, plus `src/request.rs` and the small `src/types` records those files name) and `wacore/binary` for node and JID values.
Blood 0.0.19. Std and official Blood packages only. Zero third-party deps.
A divergence between Blood and Rust is a port bug, including pinned oracle asymmetries.

This parcel seals the typed IQ layer over the binary node model from parcels 0 and 1. Parcel 7 sealed message stanza parsing. This parcel seals `InfoQuery` build and response handling, the `IqSpec` pattern in candidate form (one build function and one parse function per spec), the small specs that need no client state, and the small pure stanza parsers. The full file inventory with covered, partial and out status per oracle file is in `coverage.md`. Remaining slices are named there and in the out scope list below.

## Scope

In scope, all pure functions below.

- Node model with string, bytes and child content, attribute lookups, and the required child and attribute helpers from `iq/node.rs`.
- JID parse and render. The rules match parcel 7 section 2. This parcel carries its own copy in its own namespace, as parcels 1 and 7 each carry a node model.
- `InfoQuery` and `InfoQueryType`, the IQ envelope node builder with an explicit request id, and the IQ response envelope check with its error taxonomy.
- IQ target constants from `iq/targets.rs` and the target to JID mapping.
- Keepalive, passive mode, clean dirty bits, remove companion device, set status text, media connection, spam report, and newsletter my add-ons specs. Each builds an `InfoQuery` and parses a response node.
- Chatstate stanza parse and activity projection.
- Notification timestamp (seconds value only, see section 10), disappearing mode parse.
- Connect failure stanza parse with reason codes and the logout message rule.
- Relay latency entry parse and the packed latency value.
- Info bulletin child vocabulary, stanza tag vocabulary, notification type vocabulary.
- Message stanza typed attributes (`stanza/message.rs`).

Out of scope for this parcel. Each item is a named remaining slice in `coverage.md`.

- Group IQ (`iq/groups.rs`), stanza group notifications and normalized group actions, creates, links, unlinks and suggestions.
- Call and group call stanzas (`stanza/call.rs`, `stanza/group_call.rs`).
- AB props (`iq/abprops.rs` stream spec, `iq/props.rs`), MEX operations and debug shapes (`iq/mex*.rs`), usync (`iq/usync.rs`, `iq/usync/query.rs`).
- Prekeys IQ and identity keys IQ (`iq/prekeys.rs`), privacy settings IQ (`iq/privacy.rs`), blocklist IQ (`iq/blocklist.rs`), bot list IQ (`iq/bot.rs`), business profile IQ (`iq/business.rs`), contacts and profile picture IQ (`iq/contacts.rs`).
- Trusted contact token expiry and issue logic (`iq/tctoken.rs`). The `tctoken` node build used by the spam report spec is in scope from slice 1. The expiry rules, issue spec, notification parse and token choice are slice 2 (section 16).
- Contextual response contracts (`iq/contextual.rs`, `iq/contextual_tests.rs`). Passive mode keeps its plain response parse. Its contextual parse is out.
- Device notification stanza and business notification stanza (`stanza/devices.rs`, `stanza/business.rs`). Receipt stanza pure helpers are slice 3 (section 17). Receipt dispatch in the client stays out.
- Client lifecycle, request sending, retries, timeouts and request id generation. The envelope builder takes an explicit id.
- Binary encoding of nodes to wire bytes. Parcel 1 owns that codec. This parcel compares stanza trees.

## 1. Node model

The candidate node is `Node { tag, attrs, content }`.
`Attr` is `{ key, value }` with string values. A JID valued attribute arrives rendered as its wire string. Lookup by key returns the first match.
`NodeContent` is `Bytes(Vec<u8>)`, `String(str)`, `Nodes(Vec<Node>)`, or `Empty`. `Empty` means no content, the oracle `None` case.
Children are the `Nodes` list when the content is `Nodes`, and no children otherwise.

Attribute reads follow the oracle `optional_string`, `optional_jid` and `optional_u64` rules on the rendered value.

- `optional_string` returns the value when present.
- `optional_jid` parses the value as a JID. A bad value gives absent, never an error.
- `optional_u64` parses the value as a Rust `u64`. A leading `+` is allowed. Empty input, a bad digit and overflow all give absent.

## 2. JID

Servers and wire names are `Pn` for `s.whatsapp.net`, `Lid` for `lid`, `Group` for `g.us`, `Broadcast` for `broadcast`, `Newsletter` for `newsletter`, `Hosted` for `hosted`, `HostedLid` for `hosted.lid`, `Messenger` for `msgr`, `Interop` for `interop`, `Bot` for `bot`, and `Call` for `call`.
The string `c.us` parses to `Pn` and renders back as `s.whatsapp.net`.

Parse has a fast scan and a fallback. Both produce the struct fields `user`, `server`, `agent`, `device`, `integrator`. Integrator is always 0 from parse.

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
`empty_jid(server)` is the JID with an empty user on that server. It renders as the wire name alone.

## 3. Errors

Error types expose `code()`, `message()` and `debug()`.

`JidError` has `InvalidFormat(str)` and `Parse(str)` holding the kind token `Empty`, `InvalidDigit` or `PosOverflow`. Messages are `Invalid JID format: {s}` and `Failed to parse component: {kind message}`. Debug is the variant form with Rust debug string quoting. `Parse` debug names the kind token, as in parcel 7.

`IqParseError` has two structured variants.

- `MissingChild` holds a `tag` string. Code is `MissingChild`. Message is `<{tag}> child not found`. Debug is `MissingChild { tag: "{tag}" }` with Rust debug quoting.
- `MissingAttribute` holds a `name` string. Code is `MissingAttribute`. Message is `missing required attribute {name}`. Debug is `MissingAttribute { name: "{name}" }`.

`IqError` is the response envelope taxonomy from `request.rs`.

- `Timeout`. Code `Timeout`, message `IQ request timed out`.
- `NotConnected`. Code `NotConnected`, message `client is not connected`.
- `Disconnected` holds a `Node`. Code `Disconnected`. Message is `received disconnect node during IQ wait: <{tag}>` with the node tag. Debug is `Disconnected(<{tag}>)`. The oracle message carries a redacted node summary from the diagnostics module. That summary format is out of scope for this parcel. Checks pin the code, the preserved node tag and the message prefix for this variant.
- `ServerError` holds `code` u16, `text`, `error_type` option and `backoff` option u32. Code `ServerError`, message `received a server error response: code={code}, text={text}, class={error_type:?}, backoff={backoff:?}` in Rust option debug form.
- `UnexpectedResponseType` holds `got` as an option string. Code `UnexpectedResponseType`, message `received unexpected IQ response type: {got:?}` in Rust option debug form.
- `InternalChannelClosed`. Code `InternalChannelClosed`, message `internal channel closed unexpectedly`.

The oracle routes the `ServerError` text and class and the `UnexpectedResponseType` value through a diagnostic text form in messages and debug output. That form (known protocol atoms, short numeric normalization, or `other(len=N)`) is out of scope for this parcel, like the `Disconnected` summary. The candidate renders those fields plainly as section 3 states. Checks pin the error codes and the structured fields. The taxonomy check pins codes only for the three constructs whose oracle text uses the diagnostic form.

`is_transport_unavailable` is true for `NotConnected`, `Disconnected` and `InternalChannelClosed`. `is_timeout` is true only for `Timeout`.

Spec parse errors wrap the helpers above.

- `PassiveModeError.Parse(IqParseError)`. Code is `Parse`. Message passes through the inner error. Debug equals the message. The oracle derives debug from display for this type.
- `ChatstateParseError` has `WrongTag(str)`, `SelfEcho` and `MissingFrom`. Messages are `expected <chatstate>, got <{tag}>`, `self-echo chatstate (has 'to' but no 'from')` and `missing required attribute 'from'`. Codes are the variant names. Debug is the variant form with Rust debug quoting for `WrongTag`.
- `MediaConnParseError` has `UnexpectedTag` with `expected` and `actual` strings, `MissingHostname`, `MissingAuth`, `MissingResponseNode` and `MissingResponseAuth`. Messages are `expected <{expected}>, got <{actual}>`, `missing hostname attribute`, `missing auth attribute`, `Missing media_conn node in response` and `Missing 'auth' attribute in media_conn response`. Codes are the variant names. Debug equals the message for every variant. The oracle derives debug from display for this type.
- `DirtyBitParseError.InvalidTimestamp` holds `value` and a parse kind token. Code is `InvalidTimestamp`. Message is `invalid timestamp '{value}': {kind message}` with the section 2 kind messages for `u64`.
- `NewsletterParseError` has `Missing(IqParseError)`, `InvalidJid(JidError)`, `InvalidInteger` with `name` and kind token, and `InvalidVoteHash`. Messages are the inner message, `invalid attribute jid: {inner}`, `invalid attribute {name}: {kind message}` and `<vote> is not a 32-byte option hash`.
- `MessageStanzaError` mirrors the derive error forms. `UnexpectedTag` holds `expected` and `actual` strings, code `UnexpectedTag`, message `expected <{expected}>, got <{actual}>`, debug the struct form with quoted strings. `MissingAttribute` holds `name`, code `MissingAttribute`, message `missing required attribute '{name}'`, debug the struct form. `MissingAttr` holds a name string, code `MissingAttr`, message `Missing required attribute: {name}`, debug `Binary(MissingAttr({name quoted}))`. The derive checks the tag first, then reads attributes in field order, `from`, `to`, `id`, `t`, `type`, `sender_lid`, `participant`, `participant_pn`, `addressing_mode`, `notify`. A missing or unparseable `from` fails with `MissingAttribute`. Missing `id` and `t` fail with `MissingAttr`. Optional JID reads that fail to parse give absent.

## 4. InfoQuery and the envelope

`InfoQueryType` is `Get` with wire `get` and `Set` with wire `set`.

`InfoQuery` has `xmlns` string (the candidate field name for the oracle namespace field), `query_type`, `to` JID, `target` option JID, `id` option string, `content` node content, and `timeout_secs` option u64. `Empty` content means no content. `iq_get(namespace, to, content)` and `iq_set(namespace, to, content)` set the type and leave target, id and timeout absent. `iq_with_target(q, target)` and `iq_with_timeout(q, secs)` set those fields.

`iq_to_node(query, request_id)` builds the envelope node.

- Tag is `iq`.
- Attributes in order are `id` with the given request id, `xmlns` with the namespace, `type` with the query type wire, `to` with the rendered `to` JID.
- A `target` attribute follows only when the target is present and its user is not empty. The value is the rendered target.
- Content is the query content. `Empty` stays `Empty`.

`parse_iq_response_node(node)` checks the envelope.

- Tag `stream:error` or `xmlstreamend` gives `Disconnected(node)`.
- A `type` attribute of `result` succeeds.
- A `type` attribute of `error` reads the first `error` child when present. `code` is `optional_u64` cast to u16 with wrap, default 0. `text` is `optional_string` or empty. `error_type` is `optional_string("type")`. `backoff` is `optional_u64` kept only when it fits u32. The result is `ServerError` with those fields.
- An `error` type with no `error` child gives `ServerError` with code 0, text `Malformed error response`, and absent class and backoff.
- Any other type, or no type, gives `UnexpectedResponseType` with the type value when present.

Request id generation uses randomness in the oracle. It stays out. Timeout and retry handling stay out.

## 5. IQ targets

`IqTarget` has `MainServer`, `GroupServer` and `GroupJid`.
Constants, in oracle order, are `LEAVE_GROUP`, `GROUP_PARTICIPATING`, `BATCH_GET_GROUP_INFO` and `GET_GROUP_INVITE_INFO` at `GroupServer`, then `GROUP_QUERY`, `SET_GROUP_SUBJECT`, `SET_GROUP_DESCRIPTION`, `SET_GROUP_LOCKED`, `REPORT_GROUP_MESSAGES`, `GET_REPORTED_GROUP_MESSAGES`, `GET_MEMBERSHIP_REQUESTS` and `MEMBERSHIP_REQUEST_ACTION` at `GroupJid`.
`iq_target_jid(target, group)` maps `MainServer` to the empty PN JID, `GroupServer` to the empty group server JID, and `GroupJid` to the given group. `iq_target_name(constant)` is not part of the API. The runner reads the constants directly.

## 6. Node helpers from iq/node.rs

- `required_child(node, tag)` returns the first child with the tag, else `MissingChild`.
- `optional_child(node, tag)` returns the first child with the tag or absent.
- `required_attr(node, key)` returns the string value or `MissingAttribute`.
- `optional_attr(node, key)` returns the string value or absent.
- `children_by_tag(node, tag)` returns every child with the tag in order.
- `extract_content_bytes(node)` takes an option of node. Absent node and non-bytes content give empty bytes. Bytes content gives the bytes.
- `extract_content_uint(node)` takes an option of node. Absent node, non-bytes content and empty bytes give 0. Otherwise it takes the first `min(len, 4)` bytes of the content into the low end of a zeroed 4 byte buffer and reads a big-endian u32. A 6 byte input therefore reads its first 4 bytes, and a 2 byte input reads as a 16 bit value.

## 7. Small specs

Nothing in this section needs client state. Each spec exposes a build function returning `InfoQuery` and, where the oracle parse can fail, a parse function returning a typed error.

Keepalive. `KeepaliveSpec` holds `timeout_secs` option. `keepalive_new()` has none. `keepalive_with_timeout(secs)` sets it.
Build is `iq_get("w:p", empty PN, Empty)` with the timeout applied when present. Parse always succeeds.

Passive. `PassiveModeSpec` holds `passive` bool. `passive_mode_passive()`, `passive_mode_active()` and `passive_mode_new(b)` construct it.
Build is `iq_set("passive", empty PN, Nodes([child]))` where the child tag is `passive` when the flag is true and `active` when false. The child has no attributes and no content.
Parse reads the required child with the same tag. A missing child fails with `PassiveModeError.Parse(MissingChild)`. The contextual parse is out of scope.

Dirty bits. `DIRTY_NAMESPACE` is `urn:xmpp:whatsapp:dirty`.
`DirtyType` is `AccountSync` wire `account_sync`, `Groups` wire `groups`, `SyncdAppState` wire `syncd_app_state`, `NewsletterMetadata` wire `newsletter_metadata`, and `Other(str)` with `wire()` returning the string. Parse from wire maps known strings and keeps any other string in `Other`, empty string included.
`DirtyBit` has `dirty_type` and `timestamp` option u64. `dirty_bit_new(type)` has no timestamp. `dirty_bit_with_timestamp(type, ts)` sets it. `dirty_bit_from_raw(type_wire, timestamp)` parses the type from wire and the timestamp as Rust `u64` when present. A bad timestamp fails with `InvalidTimestamp`.
`CleanDirtyBitsSpec` holds `bits` list. `clean_dirty_bits_single(bit)` and `clean_dirty_bits_multiple(bits)` construct it. `clean_dirty_bits_from_raw(type_wire, timestamp)` builds one bit through `dirty_bit_from_raw`.
Build is `iq_set(DIRTY_NAMESPACE, empty PN, Nodes(children))`. Each child is tag `clean` with attribute `type` set to the dirty type wire, and attribute `timestamp` set only when the bit has one. Parse always succeeds.

Remove companion device. `RemoveCompanionDeviceSpec` holds `jid`.
Build is `iq_set("md", empty PN, Nodes([child]))` with timeout 3 seconds. The child tag is `remove-companion-device` with attributes `jid` rendered from the spec JID and `reason` set to `user_initiated`, in that order. Parse always succeeds.

Set status text. `SetStatusTextSpec` holds `text`.
Build is `iq_set("status", empty PN, Nodes([child]))`. The child tag is `status` with no attributes and `String(text)` content. Parse always succeeds.

Spam report. `SpamFlow` wires are `GroupSpamBannerReport`, `GroupInfoReport`, `MessageMenu`, `ContactInfo` and `StatusReport`. The default is `MessageMenu`. There is no fallback variant. `spam_flow_from_wire(s)` returns an option, absent for unknown strings.
`SpamReportRequest` has `message_id`, `message_timestamp` u64, `from_jid` option, `participant_jid` option, `group_jid` option, `group_subject` option, `spam_flow`, `raw_message` option bytes, `media_type` option and `local_message_type` option.
`build_spam_list_node(request)` builds tag `spam_list` with attribute `spam_flow`, then `jid` when a group JID is present, then `subject` when a group subject is present, in that order. Its one child is tag `message` with attributes `id`, then `t` as decimal timestamp, then `from` when present, then `participant` when present. When `raw_message` is present, the message child is tag `raw` with attribute `v` set to `3`, then `mediatype` when present, then `local_message_type` when present, with bytes content. With no raw message the message child list is empty.
`SpamReportSpec` holds `request` and `tc_token` option bytes. `spam_report_new(request)` has no token. `spam_report_with_tc_token(spec, token)` sets it.
Build is `iq_set("spam", empty PN, Nodes(children))`. The first child is the spam list node. A `tctoken` child with bytes content follows when a token is present.
Parse reads a `report_id` child. The result holds the string content when the child content is `String`. Bytes content, nodes content and a missing child all give absent. Parse never fails.

Newsletter my add-ons. `NEWSLETTER_XMLNS` is `newsletter`.
`MyAddOnsSpec` holds `jid` and `limit` u32.
Build is `iq_get(NEWSLETTER_XMLNS, empty PN, Nodes([child]))`. The child tag is `my_addons` with attributes `limit` then `jid` rendered, in that order.
Parse reads the required `my_addons` child. For each `messages` group in order it reads the required `jid` attribute and parses it as a JID. A bad JID fails with `InvalidJid`. A group whose channel is not equal to the spec JID under section 2 equality is skipped whole. For the matching channel, each `message` child parses in order.

- `server_id` is a required u64 attribute.
- `reaction` is present when a `reaction` child exists. It reads required `code` then required `t` u64.
- `poll_vote` is present when a `votes` child exists. It reads required `t` u64, then each `vote` child in order. Vote content must be bytes of length 32, else `InvalidVoteHash`.
- A missing required child or attribute fails with `Missing(IqParseError)`. A bad integer fails with `InvalidInteger` naming the attribute.

A group with a missing `jid` attribute fails before any channel comparison.

## 8. Media connection

`HostType` is `Primary` wire `primary`, `Fallback` wire `fallback`, and `Other(str)`. The default is `Primary`. Parse from wire maps known strings and keeps any other string in `Other`. An absent `type` attribute reads as `Primary` in the host parsers.
`MediaConnHost` has `hostname`, `host_type` and `fallback_hostname` option.
`MediaConnHostExtended` adds `ip4`, `ip6`, `fallback_ip4` and `fallback_ip6` options, `upload` bool, `download` bool, `download_categories` list of strings and `download_buckets` list of strings.
`media_conn_host_extended_simple(hostname, host_type)` sets every other field absent, false or empty.
`media_conn_host_extended_primary(hostname, fallback_hostname, ip4, ip6, download_categories, download_buckets)` sets fallback hostname, both ip4 fields to the ip4 argument, both ip6 fields to the ip6 argument, upload and download true, and the two lists as given.

Host node build writes attributes in order `hostname`, `type`, then `fallback_hostname`, `ip4`, `ip6`, `fallback_ip4`, `fallback_ip6` when present. Children follow. An `upload` child with no content appears when upload is true. A `download` child appears when download is true. Its children are one empty node per category, tag set to the category string, in order. A `download_buckets` child appears after it only when the buckets list is non-empty, with one empty node per bucket in order. With no upload and no download the host has no children.

Host node parse requires tag `host`, else `UnexpectedTag` with expected `host`. `hostname` is required as a string, else `MissingHostname`. `type` absent reads as `Primary`. Optional string attributes read as options. `upload` is true when an `upload` child exists. `download` is true when a `download` child exists. Categories are the tags of the `download` children in order, buckets are the tags of the `download_buckets` children in order. Missing `download` or `download_buckets` gives empty lists.

`MediaConnResponse` has `auth`, `ttl` u64, `auth_ttl` option, `max_buckets` option and `hosts` list of `MediaConnHost`.
`MediaConnResponseExtended` has `auth`, `ttl`, `auth_ttl`, `max_buckets`, `ip_token` option, `set_ip_token` option and `hosts` list of extended hosts.
`media_conn_response_extended_mock(auth, ttl, hosts)` sets `auth_ttl` to 21600, `max_buckets` to 12, `ip_token` to `MOCK_IP_TOKEN` and `set_ip_token` to 1.

Extended response build writes tag `media_conn` with attributes `auth`, `ttl`, then `auth_ttl`, `max_buckets`, `ip_token`, `set_ip_token` when present, in that order. Children are the host nodes in order. Even an empty host list writes a nodes content with no children in the oracle builder path used by the tests. The candidate writes `Nodes` content with the host list children.
Extended response parse requires tag `media_conn`, else `UnexpectedTag` with expected `media_conn`. `auth` is required, else `MissingAuth`. `ttl` is `optional_u64` or 0. The other numeric and string fields read as options. Hosts parse through the extended host parser and any host error fails the whole parse.

`MediaConnSpec` build is `iq_set("w:m", empty PN, Nodes([media_conn child with no attributes and no content]))`.
Parse reads the first `media_conn` child of the response, else `MissingResponseNode`. `auth` is required as a string attribute of that child, else `MissingResponseAuth`. `ttl` is `optional_u64` or 0. `auth_ttl` and `max_buckets` are options. Hosts are the `host` children of the media_conn node that parse as extended hosts. A host that fails to parse is skipped silently. Each kept host maps to `MediaConnHost` with hostname, host type and fallback hostname. The host list is then sorted with primary hosts first. The sort is stable, so order inside each class stays as on the wire. Every non-primary host, `Fallback` and `Other` alike, sorts after every primary host.

Debug redaction. `media_conn_response_debug_redacted(resp)` and `media_conn_response_extended_debug_redacted(resp)` return the oracle Rust debug form with the auth value replaced by the string `[REDACTED]` and, for the extended form, the ip token replaced the same way when present. The exact layout is pinned in the fixtures. The stored values stay readable through the struct fields.

## 9. Chatstate

`ChatActivity` is `Typing`, `RecordingAudio` and `Idle`.
`chat_activity_child(activity)` builds the outgoing child. Typing is tag `composing` with no attributes. RecordingAudio is tag `composing` with attribute `media` set to `audio`. Idle is tag `paused` with no attributes. Children have `Empty` content.
`chat_activity_from_child(child)` reads one child node. Tag `composing` with attribute `media` equal to `audio` is RecordingAudio. Tag `composing` with any other media value or none is Typing. Tag `paused` is Idle. Any other tag is Idle.
`ChatstateSource` is `User` with `from`, or `Group` with `from` and `participant`.
`parse_chatstate(node)` checks the tag first. A tag other than `chatstate` fails with `WrongTag(tag)`. It then reads `from` as an optional JID. When `from` is absent it reads `to` as an optional JID. A present `to` gives `SelfEcho`. Neither gives `MissingFrom`. A present `participant` readable as a JID makes the source a group source. Otherwise the source is a user source.
State comes from the first child node through `chat_activity_from_child`. No children gives Idle.

## 10. Notification helpers and connect failure

`notification_timestamp_secs(node)` returns the `t` attribute read as `optional_u64`, kept only when the value in milliseconds sits in the timestamp range, at most 8210266876799 seconds for the non-negative values a u64 parse admits. Missing, bad, overflowing and out of range values give absent. The oracle then falls back to the current time. That fallback reads a clock, so it stays out of the fixtures. The candidate returns absent where the oracle returns now.

`DisappearingMode` has `duration` u32 and `setting_timestamp` u64.
`parse_disappearing_mode(node)` reads the first `disappearing_mode` child. No child gives absent. `duration` is `optional_u64` kept only when it fits u32, else 0, with absent also 0. `t` is required as `optional_u64`. Absent or bad `t` gives absent for the whole result.

`ConnectFailureReason` is an int wire enum. Codes are 400 `Generic`, 401 `LoggedOut`, 402 `TempBanned`, 403 `AccountLocked`, 406 `UnknownLogout`, 405 `ClientOutdated`, 409 `BadUserAgent`, 413 `CatExpired`, 414 `CatInvalid`, 415 `NotFound`, 418 `ClientUnknown`, 500 `InternalServerError`, 503 `ServiceUnavailable`, and `Unknown(i32)` for any other code. `code()` returns the int value, the payload for `Unknown`.
`is_logged_out` is true for `LoggedOut`, `AccountLocked` and `UnknownLogout`. `should_reconnect` is true for `ServiceUnavailable` and `InternalServerError`.

`ConnectFailureStanza` has `reason` option, `location` option, `code` option i32, `expire` option u64, `message` option, `url` option, `logout_message_header` option, `logout_message_subtext` option and `logout_message_locale` option.
`parse_connect_failure(node)` reads each field from attributes of the given node, whatever its tag. `reason` reads `optional_u64`, keeps it only when it fits i32, then maps through the int enum. `code` does the same fit check. Bad numerics give absent, never 0.
`LogoutMessage` has `header`, `subtext` and `locale` options.
`connect_failure_logout_message(stanza)` returns absent when both header and subtext are absent. Otherwise it returns the logout message with the three fields as they stand, locale included even when it is the only other field.

## 11. Relay latency

`MAX_RELAY_LATENCY_ENTRIES` is 8.
`RelayLatencyKind` is `Normal` wire `latency` and `Xpop` wire `xlatency`.
`PackedRelayLatency` wraps a raw u32. `raw()` returns it. `round()` is bits 25 to 30 of the raw value. `rtt_ms()` sign extends the low 24 bits to i32. The value 8388607, hex `0x7fffff`, is the unknown sentinel and gives absent. Every other value gives the signed reading, including negative readings and 0.
`RelayLatencyEntry` has `kind`, `latency` packed value, `relay_name` option and `address` bytes.

`parse_relay_latency_entries(node)` walks the direct children of the node in order.

- Only children with tag `te` are considered.
- For each such child, try `latency` first, then `xlatency`. A value counts when the attribute string parses as Rust i32. The packed raw value is that i32 cast to u32 with wrap. A bad or overflowing normal value falls through to the xlatency try. When neither parses, the entry is skipped.
- The child content must be bytes of length 6 or 18. Any other length, or non-bytes content, skips the entry.
- `relay_name` is the optional string attribute.
- At most the first 8 kept entries are returned. Skipped entries do not spend the budget.

## 12. Wire vocabularies

`InfoBulletinType` wires are `dirty`, `edge_routing`, `offline`, `offline_preview`, `tos`, `thread_metadata`, `client_expiration`, `priority_offline_complete`, `recovery_nonce` and `unknown`. The default variant is `Unknown`, whose wire is `unknown`. `info_bulletin_from_wire(s)` returns an option. Unknown strings give absent, the strict try conversion in the oracle.
`StanzaTag` wires are `ack`, `call`, `chatstate`, `error`, `failure`, `ib`, `iq`, `message`, `notification`, `presence`, `receipt`, `status`, `stream:error`, `success` and `xmlstreamend`. There is no default marker and no fallback. `stanza_tag_from_wire(s)` returns an option, absent for unknown strings.
`NotificationType` wires are `account_sync`, `biz_thread_data`, `biz_thread_data_bulk`, `business`, `companion_reg_refresh`, `contacts`, `crsc_continuation`, `devices`, `digital_commerce_subscription`, `disappearing_mode`, `encrypt`, `fb:update`, `hosted`, `link_code_companion_reg`, `mediaretry`, `mex`, `newsletter`, `passkey_prologue_request`, `pay`, `picture`, `privacy_token`, `psa`, `registration`, `server`, `server_sync`, `status`, `w:gp2`, `w:growth` and `waffle`. `notification_type_from_wire(s)` returns an option, absent for unknown strings.
Each enum exposes `wire()` returning its wire string.

## 13. Message stanza typed attributes

`MessageStanza` has `from` JID, `to` option JID, `id` string, `timestamp` string, `msg_type` string, `sender_lid` option JID, `participant` option JID, `participant_pn` option JID, `addressing_mode` option string and `notify` option string. The candidate field names are `from_jid` and `to_jid` for the first two fields. `InfoQuery` follows the same rule with field `to_jid`.

`parse_message_stanza(node)` reads attributes in this order and fails on the first hard failure.

1. `from` as a required JID. Missing gives `MissingAttr("from")`. A present bad value gives `InvalidJid` with the JID error inside.
2. `to` as an optional JID. A present bad value gives absent.
3. `id` as a required string. Missing gives `MissingAttr("id")`.
4. `t` as a required string, stored in `timestamp`. Missing gives `MissingAttr("t")`.
5. `type` as a string with default `text` when absent. Stored in `msg_type`.
6. `sender_lid`, `participant`, `participant_pn` as optional JIDs. Bad values give absent.
7. `addressing_mode` and `notify` as optional strings.

The tag check runs first and expects `message`. `message_stanza_to_node(stanza)` writes tag `message` with attributes in the order `from`, `to` when present, `id`, `t`, `type`, `sender_lid` when present, `participant` when present, `participant_pn` when present, `addressing_mode` when present and `notify` when present. JID attributes write rendered. Content is `Empty`.

## 14. Candidate API

All types live in namespace `parcel8_iq_stanza`.

Foundation.

- `Server` with `wire()` and `renders_agent()`.
- `Jid { user, server, agent, device, integrator }` with `render()`, `phash_form()`, `is_pn_family()`, `is_lid_family()`, `is_group()`, `is_newsletter()`, `is_status_broadcast()`, `is_bot()`.
- `parse_jid(s)`, `empty_jid(server)`, `jid_eq(a, b)`, `jid_same_user(a, b)`, `jid_to_non_ad(j)`.
- `Attr { key, value }`, `NodeContent { Bytes, String, Nodes, Empty }`, `Node { tag, attrs, content }`.
- `node_attr(node, key)`, `node_children(node)`, `node_first_child(node, tag)`, `node_children_by_tag(node, tag)`, `node_bytes_content(node)`, `node_string_content(node)`.
- `optional_attr(node, key)`, `optional_attr_jid(node, key)`, `optional_attr_u64(node, key)`.
- `required_child(node, tag)`, `optional_child(node, tag)`, `required_attr(node, key)`, `extract_content_bytes(node)` over an option of node, `extract_content_uint(node)` over an option of node.
- Error types `JidError`, `IqParseError`, `IqError`, `ServerErrorCode` with `code()`, `message()` and `debug()` where section 3 gives them. `IqError.is_transport_unavailable()` and `IqError.is_timeout()`.

InfoQuery and targets.

- `InfoQueryType { Get, Set }` with `wire()`.
- `InfoQuery { xmlns, query_type, to_jid, target, id, content, timeout_secs }`.
- `iq_get(namespace, to_jid, content)`, `iq_set(namespace, to_jid, content)`, `iq_with_target(q, target)`, `iq_with_timeout(q, secs)`, `iq_to_node(query, request_id)`, `parse_iq_response_node(node)`.
- `IqTarget { MainServer, GroupServer, GroupJid }`, constants `TARGET_LEAVE_GROUP`, `TARGET_GROUP_PARTICIPATING`, `TARGET_BATCH_GET_GROUP_INFO`, `TARGET_GET_GROUP_INVITE_INFO`, `TARGET_GROUP_QUERY`, `TARGET_SET_GROUP_SUBJECT`, `TARGET_SET_GROUP_DESCRIPTION`, `TARGET_SET_GROUP_LOCKED`, `TARGET_REPORT_GROUP_MESSAGES`, `TARGET_GET_REPORTED_GROUP_MESSAGES`, `TARGET_GET_MEMBERSHIP_REQUESTS`, `TARGET_MEMBERSHIP_REQUEST_ACTION`. Blood const names carry the prefix to keep the oracle names readable beside them. The values are the section 5 mapping.
- `iq_target_jid(target, group)`.

Specs.

- `KeepaliveSpec { timeout_secs }`, `keepalive_new()`, `keepalive_with_timeout(secs)`, `keepalive_build(spec)`, `keepalive_parse(spec, node)`.
- `PassiveModeSpec { passive }`, `passive_mode_passive()`, `passive_mode_active()`, `passive_mode_new(b)`, `passive_mode_build(spec)`, `passive_mode_parse(spec, node)`, `PassiveModeError`.
- `DirtyType` with `wire()`, `dirty_type_from_wire(s)` and `dirty_type_default()`, `DirtyBit { dirty_type, timestamp }`, `dirty_bit_new(t)`, `dirty_bit_with_timestamp(t, ts)`, `dirty_bit_from_raw(s, ts)`, `CleanDirtyBitsSpec { bits }`, `clean_dirty_bits_single(bit)`, `clean_dirty_bits_multiple(bits)`, `clean_dirty_bits_from_raw(s, ts)`, `clean_dirty_bits_build(spec)`, constants `DIRTY_NAMESPACE`.
- `RemoveCompanionDeviceSpec { jid }`, `remove_companion_device_new(jid)`, `remove_companion_device_build(spec)`.
- `SetStatusTextSpec { text }`, `set_status_text_new(text)`, `set_status_text_build(spec)`.
- `SpamFlow` with `wire()`, `spam_flow_from_wire(s)`, `spam_flow_default()`, `SpamReportRequest`, `SpamReportSpec { request, tc_token }`, `spam_report_new(request)`, `spam_report_with_tc_token(spec, token)`, `spam_report_build(spec)`, `spam_report_parse(spec, node)`, `build_spam_list_node(request)`, `build_tc_token_node(token)`.
- `MyAddOnsSpec { jid, limit }`, `my_addons_new(jid, limit)`, `my_addons_build(spec)`, `my_addons_parse(spec, node)`, `NewsletterMyAddOns`, `NewsletterMyReaction`, `NewsletterMyPollVote`, `NewsletterParseError`, constants `NEWSLETTER_XMLNS`, `PASSIVE_NAMESPACE`.
- `HostType` with `wire()`, `host_type_from_wire(s)` and `host_type_default()`, `MediaConnHost`, `MediaConnHostExtended`, `media_conn_host_extended_simple(hostname, host_type)`, `media_conn_host_extended_primary(...)`, `media_conn_host_to_node(host)`, `parse_media_conn_host(node)`, `MediaConnResponse`, `MediaConnResponseExtended`, `media_conn_response_extended_mock(auth, ttl, hosts)`, `media_conn_response_extended_to_node(resp)`, `parse_media_conn_response_extended(node)`, `MediaConnSpec`, `media_conn_new()`, `media_conn_build(spec)`, `media_conn_parse(spec, node)`, `media_conn_response_debug_redacted(resp)`, `media_conn_response_extended_debug_redacted(resp)`, `MediaConnParseError`.

Chatstate, stanza helpers, vocabularies.

- `ChatActivity { Typing, RecordingAudio, Idle }`, `chat_activity_child(a)`, `chat_activity_from_child(node)`, `ChatstateSource`, `ChatstateStanza { source, state }`, `parse_chatstate(node)`, `ChatstateParseError`, `chat_activity_wire(a)` is not part of the API. The child node is the wire form.
- `notification_timestamp_secs(node)`, `DisappearingMode { duration, setting_timestamp }`, `parse_disappearing_mode(node)`.
- `ConnectFailureReason` with `code()`, `connect_failure_reason_from_code(n)`, `is_logged_out(r)`, `should_reconnect(r)`, `ConnectFailureStanza`, `parse_connect_failure(node)`, `LogoutMessage { header, subtext, locale }`, `connect_failure_logout_message(stanza)`.
- `MAX_RELAY_LATENCY_ENTRIES`, `RelayLatencyKind` with `wire()`, `PackedRelayLatency` with `new(raw)`, `raw()`, `round()`, `rtt_ms()`, `RelayLatencyEntry`, `parse_relay_latency_entries(node)`.
- `InfoBulletinType` with `wire()`, `info_bulletin_from_wire(s)`, `info_bulletin_default()`, `StanzaTag` with `wire()`, `stanza_tag_from_wire(s)`, `NotificationType` with `wire()`, `notification_type_from_wire(s)`.
- `MessageStanza`, `parse_message_stanza(node)`, `message_stanza_to_node(stanza)`, `MessageStanzaError`.

## 15. Invariants

- Every parse function returns a value or a typed error on random node trees. No parse traps.
- The envelope check in section 4 reads the given node as it stands. A `result` type succeeds and every other outcome follows the listed branches.
- Host sorting in media conn parse keeps wire order inside the primary class and inside the non-primary class.
- Relay latency parsing keeps at most 8 entries and skips bad entries without spending the budget.
- Round trip through `message_stanza_to_node` and `parse_message_stanza` keeps every field the builder writes.

## 16. Trusted contact tokens

Constants are `TC_TOKEN_BUCKET_DURATION` 604800, `TC_TOKEN_NUM_BUCKETS` 4 and `TC_TOKEN_MAX_DURATION` 15552000, all i64 seconds or counts.

`TcTokenConfig` holds `bucket_duration`, `num_buckets`, `sender_bucket_duration` and `sender_num_buckets`, all i64. `tc_token_config_default()` is 604800, 4, 604800, 4 in field order. `tc_token_config_clamped(cfg)` clamps each duration to the range 1 to `TC_TOKEN_MAX_DURATION` and each count to at least 1.

Bucket math uses truncating i64 division. `tc_token_bucket_index(ts, dur)` is `ts / dur` with the oracle precondition that the duration is at least 1 after clamping. Callers in this section always clamp first.

- `tc_token_expiration_cutoff_with_at(cfg, now)` clamps the config, takes the current receiver bucket, subtracts `num_buckets - 1` with saturation at i64 min, and multiplies by the bucket duration with saturation. The subtraction saturates before the multiplication.
- `sender_tc_token_expiration_cutoff_with_at(cfg, now)` is the same rule on the sender fields.
- `is_tc_token_expired_with_at(token_ts, cfg, now)` is true when the token timestamp is below the receiver cutoff.
- `is_sender_tc_token_expired_at(sender_ts, cfg, now)` is true when the sender timestamp is below the sender cutoff.
- `should_send_new_tc_token_with_at(sender_ts, cfg, now)` is true when the sender timestamp option is absent. With a timestamp it is true when the bucket index of now under the clamped sender duration is greater than the bucket index of the sender timestamp. A sender timestamp in a later bucket than now gives false.

The oracle also has wrappers that read the current time. Those stay out. The candidate takes `now` as an argument in every rule above, matching the oracle `_at` forms.

`IssuePrivacyTokensSpec` holds `jids` list and `timestamp` i64. `issue_privacy_tokens_new(jids, timestamp)` is the candidate constructor. The oracle constructor without a timestamp reads the clock. The candidate always takes the timestamp.
Build is `iq_set("privacy", empty PN, Nodes([tokens child]))`. Each token child has tag `token` and attributes `jid` rendered, `t` as decimal timestamp, and `type` set to `trusted_contact`, in that order. An empty jid list gives a `tokens` child with nodes content holding no children.

`ReceivedTcToken` has `jid`, `token` bytes and `timestamp` i64. `issue_privacy_tokens_parse(spec, node)` reads the first `tokens` child. No `tokens` child gives an empty list and success. For each `token` child in order it reads `jid` as an optional JID (absent or bad gives `MissingAttribute("jid")`), then `t` as a required string attribute, then parses `t` as Rust i64. A missing `t` fails with `MissingAttribute("t")`. A bad `t` fails with `InvalidTimestamp` naming the value. A token child with no bytes content is skipped silently after those reads. Bytes content is kept as given.

`ParsedTokenData` has `token` bytes and `timestamp` i64. `parse_privacy_token_notification(node)` reads the first `tokens` child. Absent gives `MissingTokens`. For each `token` child in order, a `type` attribute other than `trusted_contact` skips the child, absent type included. Then `t` reads as in the issue parse, with failures as `MissingAttribute("t")` or `InvalidNotificationTimestamp`. A child with no bytes content is skipped silently.

`TcTokenParseError` has `MissingTokens`, `MissingAttribute(str)`, `InvalidTimestamp` with `value` and kind token, and `InvalidNotificationTimestamp` with `value` and kind token. Codes are the variant names. Messages are `<tokens> child not found`, `missing required attribute {name}`, `invalid timestamp '{value}': {kind message}` and `invalid timestamp '{value}' in privacy_token notification: {kind message}`. Debug equals the message for every variant, as in section 8.

`compute_cs_token(salt, recipient_lid)` is HMAC-SHA256 with the salt as key over the recipient lid string bytes, returned as bytes. `build_cs_token_node(token)` builds tag `cstoken` with bytes content. The `tctoken` node build from section 7 stands.

`PrivacyTokenChoice` is `TcToken`, `CsToken` and `None`. `choose_privacy_token(tc_send_enabled, nct_send_enabled, has_valid_tc_token, can_build_cs_token)` ignores the first argument. A valid tc token gives `TcToken`. Else NCT enabled with a buildable cs token gives `CsToken`. Else `None`.

Candidate additions to section 14.

- `TC_TOKEN_BUCKET_DURATION`, `TC_TOKEN_NUM_BUCKETS`, `TC_TOKEN_MAX_DURATION`, `TcTokenConfig`, `tc_token_config_default()`, `tc_token_config_clamped(cfg)`.
- `tc_token_bucket_index(ts, dur)`, `is_tc_token_expired_with_at(token_ts, cfg, now)`, `is_sender_tc_token_expired_at(sender_ts, cfg, now)`, `should_send_new_tc_token_with_at(sender_ts, cfg, now)`, `tc_token_expiration_cutoff_with_at(cfg, now)`, `sender_tc_token_expiration_cutoff_with_at(cfg, now)`.
- `IssuePrivacyTokensSpec`, `issue_privacy_tokens_new(jids, timestamp)`, `issue_privacy_tokens_build(spec)`, `ReceivedTcToken`, `issue_privacy_tokens_parse(spec, node)`, `ParsedTokenData`, `parse_privacy_token_notification(node)`, `TcTokenParseError`.
- `compute_cs_token(salt, recipient_lid)`, `build_cs_token_node(token)`, `PrivacyTokenChoice`, `choose_privacy_token(tc_send_enabled, nct_send_enabled, has_valid, can_build)`.

## 17. Receipt helpers

`ReceiptType` wires are `delivery` for `Delivered` (empty string also parses to `Delivered`), `sent`, `sender`, `retry`, `enc_rekey_retry`, `read`, `read-self`, `played`, `played-self`, `server-error`, `inactive`, `peer_msg` and `hist_sync`. `Other(str)` holds any other string. `receipt_type_from_wire(s)` parses with the fallback. `ReceiptType.wire()` returns the canonical wire, the payload for `Other`.
`receipt_type_is_retry(t)` is true only for `Retry`.

`ReceiptUser` has `jid`, `timestamp` option u64, `receipt_type` option string (the per-user `type` attribute), `participant_pn` option JID and `participant_username` option string.
`parse_receipt_participants(node)` reads attributes `message_id` and `key` as options from the given node. It then walks the direct children of the node. Only `user` children count. A `user` child with no readable `jid` attribute is skipped. Each kept user reads `t` as an optional u64, `type` as an optional string, `participant_pn` as an optional JID and `participant_username` as an optional string. The result is the triple of message id option, key option and user list. Non-nodes content gives an empty user list.

`collect_simple_message_ids(node, stanza_id, is_view)` returns string ids. The id attribute name is `server_id` for view receipts and `id` otherwise. It reads the first `list` child when present and collects that attribute from each `item` child in order, skipping items without it. For non-view receipts the stanza id appends at the end, even when the list was present. For view receipts nothing appends.

`ReceiptMessageInfo` is the candidate input for the delivery rule. It has `id` string, `chat` JID, `category_peer` bool, `is_from_me` bool, `recipient_present` bool and `is_group` bool.
`receipt_is_self_fanout(info)` is true when `is_from_me` is true, a recipient is present, `is_group` is false, and the chat is not a group, not a status broadcast and not a newsletter.
`should_send_delivery_receipt(info)` returns false when the id is empty, when the chat user is `status`, or when the chat is a newsletter. Otherwise it returns true when the category is peer, when the message is not from-me, or when the self-fanout rule holds.

`downgrade_for_feature_incapable(node, parsed)` returns the parsed type unchanged unless it is `Delivered` and the node has an `error` child whose `reason` attribute is `lid` and whose `type` attribute is `feature-incapable`. In that case it returns `Sent`.

Candidate additions to section 14.

- `ReceiptType` with `wire()`, `receipt_type_from_wire(s)`, `receipt_type_is_retry(t)`.
- `ReceiptUser`, `parse_receipt_participants(node)` returning a `ReceiptParticipants` record with `message_id`, `key` and `users`.
- `collect_simple_message_ids(node, stanza_id, is_view)`.
- `ReceiptMessageInfo`, `receipt_is_self_fanout(info)`, `should_send_delivery_receipt(info)`.
- `downgrade_for_feature_incapable(node, parsed)`.
