# Parcel 8 IQ and stanza public spec for the Author

This file is the part of the contract handed to the Author. It has no expected vectors. Those stay sealed.
Behavior oracle is `oxidezap/whatsapp-rust` at commit `162a04aa152007cdb9f7fe817dfd8aa6381cc9d2`, crate `wacore` (`src/iq`, `src/stanza`, plus `src/request.rs` and the small `src/types` records those files name) and `wacore/binary` for node and JID values.
Blood 0.0.22. Std and official Blood packages only. Zero third-party deps.
A divergence between Blood and Rust is a port bug, including pinned oracle asymmetries.

This parcel seals the typed IQ layer over the binary node model from parcels 0 and 1. Parcel 7 sealed message stanza parsing. This parcel seals `InfoQuery` build and response handling, the `IqSpec` pattern in candidate form (one build function and one parse function per spec), the small specs that need no client state, and the small pure stanza parsers. The full file inventory with covered, partial and out status per oracle file is in `coverage.md`. All planned slices are sealed; the declared gaps are named there and in the out scope list below.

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

- Stanza group notifications and normalized group actions, creates, links, unlinks and suggestions (`stanza/groups.rs` and siblings). These are slice 4b (section 19). Group IQ (`iq/groups.rs`) is section 18.
- Call and group call stanzas (`stanza/call.rs`, `stanza/group_call.rs`) are slice 10, split as 10a to 10d in sections 29 to 32: 1:1 builders, 1:1 parse, group call builders, group call parses with integration. The feature gated `voip-control` media offer capture stays out, as section 32.10 states.
- AB props (`iq/abprops.rs` stream spec, `iq/props.rs`) is slice 8a (section 25). MEX response parse (`iq/mex.rs`) is slice 8b (section 26). Generated MEX operations, unlisted operations and debug shapes (`iq/mex_operations.rs`, `iq/mex_operations_unlisted.rs`, `iq/mex_debug_shapes.rs`) stay out.
- Bot list IQ (`iq/bot.rs`) and business profile IQ (`iq/business.rs`) are slice 9a (section 27).
- Trusted contact token expiry and issue logic (`iq/tctoken.rs`). The `tctoken` node build used by the spam report spec is in scope from slice 1. The expiry rules, issue spec, notification parse and token choice are slice 2 (section 16).
- Contextual response contracts (`iq/contextual.rs`, `iq/contextual_tests.rs`) are slice 9b (section 28). Passive mode keeps its plain response parse from section 7. Its contextual parse is section 28.7.
- Device notification stanza (`stanza/devices.rs`) is slice 5a (section 20). Business notification stanza (`stanza/business.rs`) is slice 5b (section 21). Privacy settings, blocklist and contacts profile picture IQ are slice 6 (section 22). Prekeys IQ and identity keys IQ are slice 7a (section 23). Usync is slice 7b (section 24). AB props and props stream reading are slice 8a (section 25). MEX response parse is slice 8b (section 26). Bot list and business profile are slice 9a (section 27). Contextual contracts are slice 9b (section 28). Receipt stanza pure helpers are slice 3 (section 17). Receipt dispatch in the client stays out.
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

## 18. Group IQ slice 4a

This section is slice 4a of the group work. It covers `iq/groups.rs` only. Stanza group notifications (`stanza/groups.rs`, 2143 lines) and the normalization, conformance, create, link, unlink and suggestion siblings under `stanza/groups/` stay out of this slice. They are slice 4b, sealed separately after this slice. `coverage.md` names that split. Nothing in slice 4b is silently dropped.

The namespace is `w:g2` for every spec in this section. Each spec builds an `InfoQuery` with an explicit group JID or the empty group server JID. Parse functions take the response node as given. The envelope check from section 4 does not run inside these parse functions, matching the oracle `IqSpec.parse_response`.

### 18.1 Constants and wire enums

Constants are `GROUP_IQ_NAMESPACE` value `w:g2`, `GROUP_SUBJECT_MAX_LENGTH` 100, `GROUP_DESCRIPTION_MAX_LENGTH` 2048, `GROUP_SIZE_LIMIT` 257, `BATCH_GROUP_INFO_LIMIT` 10000, `BATCH_PROFILE_PICTURES_LIMIT` 1000, `GROUP_INFO_PARTICIPANT_LIMIT` 19999, `GROUP_EPHEMERAL_EXPIRATION_MAX` 2147483647, `GROUP_SETTING_TRIGGER_MAX` 20, `GROUP_EVOLUTION_VERSION_MAX` 100 and `EPHEMERAL_TRIGGER_MAX` 20.

Wire enums. Each `from_wire` helper returns an option and gives absent for unknown strings, except where a parse rule below says the error is kept.

- `MemberLinkMode` wires are `admin_link` and `all_member_link`. There is no default variant.
- `MemberAddMode` wires are `admin_add` and `all_member_add`. The default variant is `AdminAdd`.
- `MembershipApprovalMode` wires are `off` default and `on`.
- `MemberShareHistoryMode` wires are `admin_share` default and `all_member_share`.
- `GroupAppealStatus` wires are `approved`, `in_review`, `none` and `rejected`.
- `AddressingMode` wires are `pn` default and `lid`.
- `ParticipantType` wires are `member` default, `admin` and `superadmin`. `participant_type_from_opt` maps absent and `member` to `Member`, `admin` to `Admin`, `superadmin` to `SuperAdmin`, and any other present string to `UnknownParticipantType`. `participant_type_is_admin` is true for `Admin` and `SuperAdmin`.
- `GroupQueryRequestType` has one variant, `Interactive` with wire `interactive`.
- `PictureType` wires are `preview` and `image`.

`jid_is_lid(j)` is true only when the server is exactly `Lid`. It is not the LID family rule.

Error code enums from the oracle macro. `InviteInfoError` codes are 400 `BadRequest`, 401 `NotAuthorized`, 404 `NotFound`, 406 `NotAcceptable`, 410 `Gone`, 416 `ParentGroupSuspended`, 423 `Locked` and 436 `GrowthLocked`. `GroupJoinError` codes are 304 `AlreadyMember`, 400 `BadRequest`, 403 `Forbidden`, 404 `NotFound`, 405 `NotAllowed`, 409 `Conflict`, 410 `Gone`, 412 `CommunityFull`, 419 `GroupFull` and 423 `Locked`. Each has a `from_code` that keeps any other code in `Unknown(code)`, a `code()` that returns the payload for `Unknown`, and a display form. The display form is the description and the code in parentheses, such as `bad request (400)`. `Unknown` displays as `unknown error ({code})`. Descriptions are `bad request`, `not authorized`, `group not found`, `not acceptable`, `invite link was reset`, `parent group suspended`, `group locked` and `invite link unavailable` for invite info, then `already a member`, `bad request`, `forbidden`, `group not found`, `removed from group`, `conflict`, `invite link was reset`, `community is full`, `group is full` and `group locked` for group join.

### 18.2 Validated strings

`GroupSubject` and `GroupDescription` wrap a string. The candidate names the wrapped field `text`. `group_subject_new(s)` and `group_description_new(s)` count characters, not bytes, and fail with `StringLengthError` when the count passes the maximum for the type. `group_subject_unchecked(s)` never fails. Parses use the unchecked form. `StringLengthError` holds `name`, `max` and `actual`. Its code is `StringLengthError`, its message is `{name} exceeds {max} characters`, and its debug form is the struct form with quoted name. Names are `Group subject` and `Group description`.

### 18.3 GroupNodeError

`GroupNodeError.debug()` equals `message()` for every variant, matching the oracle Debug impl. Codes are variant names. Messages are the oracle thiserror strings.

- `UnknownParticipantType(s)` is `unknown participant type: {s}`.
- `UnexpectedTag { expected, actual }` is `expected <{expected}>, got <{actual}>`.
- `UnexpectedGroupTag(s)` is `expected <group> or <community>, got <{s}>`.
- `UnexpectedParticipatingTag(s)` is `expected <groups> or <communities>, got <{s}>`.
- `MissingParticipating { container, child }` is `missing <{container}> or direct <{child}> participating result`.
- `MissingId` is `missing required attribute id`.
- `MissingCreateResult` is `missing group or community create result`.
- `MissingInviteResult` is `missing group or community invite result`.
- `MissingMembershipRequests` is `missing membership_approval_requests`.
- `InvalidMembershipJid(inner)` is `invalid jid in membership request: {inner message}`.
- `InvalidGroupJid(inner)` is `invalid group jid: {inner message}`.
- `MissingJoinResult` is `expected <group>, <community>, or <membership_approval_request> in join response`.
- `UnexpectedBatchError(s)` is `unexpected batch group error code '{s}' (expected 403 or 404)`.
- `InvalidTruncated(s)` is `invalid truncated value '{s}' (expected 'true')`.
- `MissingTruncatedSize` is `missing required attribute size on truncated group`.
- `MissingReporterAttribute { message_id, attribute }` is `reporter of {message_id} has no {attribute}`.
- `TooManyParticipants(n)` is `group-info participant count exceeds 19999: {n}`.
- `MissingNodeAttribute { node, attribute }` is `{node} missing required '{attribute}' attribute`.
- `InvalidAppealStatus(s)` is `invalid appeal status '{s}'`.
- `MissingParticipantJid` is `participant missing required 'jid' attribute`.
- `MissingAddRequestAttribute(s)` is `<add_request> missing required '{s}' attribute`.
- `InvalidAddRequestExpiration(kind)` is `<add_request> 'expiration' is not a u64: {kind message}` with the section 2 kind messages.
- `InvalidInteger { name, value, kind }` is `invalid '{name}' attribute '{value}': {kind message}`.
- `AttributeOverflow { name, maximum, value }` is `'{name}' attribute exceeds {maximum}: {value}`.
- `Binary(s)` passes `s` through. It comes from attribute parser failures inside the oracle. The oracle diagnostic rendering of key names inside those messages is out of scope, as the diagnostic text in section 3 is. The candidate renders the key plainly. Checks pin the code and the message prefix for the list form, and the full message where the oracle form is plain.
- `Structure(inner)` passes the inner `IqParseError` message through. It comes from `required_child` and `required_attr`.
- `Jid(inner)` passes the inner `JidError` message through.
- `Wire { enum_name, value }` is `unknown {enum_name}: {value}`.
- `Context(s)` and `Rejection(s)` pass `s` through. No candidate parse in this slice produces them. The contextual response parses that produce them in the oracle are out of scope for this slice.

Two attribute helpers cause most `InvalidInteger` and `AttributeOverflow` results.

- `group_optional_u64_attr(node, name)` gives absent when the attribute is absent. A present value parses as a Rust u64. A bad value fails with `InvalidInteger` naming the attribute, the raw value and the parse kind.
- `group_optional_bounded_u32_attr(node, name, maximum)` uses the rule above, then fails with `AttributeOverflow` when the value passes u32 max or passes `maximum`. The `maximum` field holds the bound passed by the caller in both cases.

`node_content_as_string(node)` gives the string when the content is `String`. It gives the bytes decoded as UTF-8 when the content is `Bytes` and the bytes are valid UTF-8. Invalid UTF-8 bytes give absent in the candidate. The oracle lossy replacement is out of scope. All other content gives absent.

Protocol bool coercion for participant details and the suspended node accepts `1`, `true`, `True`, `t`, `T` and `TRUE` as true, and `0`, `false`, `False`, `f`, `F` and `FALSE` as false. Any other present string is a parse failure for that attribute.

### 18.4 Group id parse

`parse_group_id(s)` parses `s` as a JID when `s` contains `@`. Without `@` it builds a group JID with user `s` and server `Group`, device and agent 0. It then fails with `JidError.InvalidFormat(s)` holding the original string when the result is not a group JID. Callers that return `GroupNodeError` wrap that failure in the `Jid` variant.

### 18.5 Participant response and details

`GroupParticipantDetails` holds `participant_label`, `participant_label_mtime`, `join_time`, `group_history_sent`, `display_name` and `is_addressable`. The default is all absent options with `is_addressable` true.

Parse from a `participant` node reads as follows. A tag other than `participant` fails with `UnexpectedTag`. The `jid` attribute reads as an optional JID. Absent or unreadable gives `MissingParticipantJid`. `phone_number` and `lid` read as optional JIDs, with unreadable values giving absent. `username` reads the `username` attribute first, then `participant_username`. `type` reads through `participant_type_from_opt` with errors dropped to `Member`, so an unknown type string gives `Member`.

Details parse reads `participant_label` and `display_name` as optional strings. It reads `group_history_sent` and `addressable` as protocol bools. A present bool that fails coercion fails the whole details parse with `Binary`. Absent `addressable` gives true. `participant_label_mtime` and `join_time` read through `group_optional_u64_attr`. The result is absent when the details equal the default. A present `group_history_sent` of false, a present label, or `addressable` false each keep the details present.

Build writes `participant` with attributes in order `jid`, `phone_number`, `lid`, `username`, then `type` only when the participant type is not `Member`, then details attributes in order `participant_label`, `participant_label_mtime`, `join_time`, `group_history_sent` as `true` or `false`, `display_name`, and `addressable` set to `false` only when `is_addressable` is false. Content is empty.

### 18.6 Ephemeral settings

`GroupEphemeralSettings` holds `expiration` and `trigger` options. Parse requires tag `ephemeral`, else `UnexpectedTag`. `expiration` reads bounded by `GROUP_EPHEMERAL_EXPIRATION_MAX` and `trigger` reads bounded by `GROUP_SETTING_TRIGGER_MAX`. Build writes `ephemeral` with `expiration` then `trigger` when present. Content is empty.

### 18.7 Group metadata

`GroupMetadataResponse` holds every field the oracle struct holds, in oracle order. `subject` is an unchecked `GroupSubject` option from parse.

Parse requires tag `group` or `community`, else `UnexpectedGroupTag`. It reads `id` as a required string, else `MissingId`, then through `parse_group_id`. It reads `subject`, `notify`, `creator`, `creator_pn`, `creator_username`, `creator_country_code`, `creation` as an optional u64 that drops bad values to absent, `p_v_id`, `a_v_id` and `open_thread_id` as optional strings, and `s_t` as an optional u64 that drops bad values, `s_o` and `s_o_pn` as optional JIDs, and `s_o_username` as an optional string. `addressing_mode` reads the attribute or `pn` when absent, then through the `AddressingMode` wire parse. An unknown value fails with `Wire`. `size` reads bounded by `GROUP_INFO_PARTICIPANT_LIMIT`.

Participants collect from direct `participant` children in order. Parse errors propagate. A count over `GROUP_INFO_PARTICIPANT_LIMIT` fails with `TooManyParticipants(count)`. Presence of `missing_participant_identification`, `locked` and `announcement` children sets the matching bools.

The `ephemeral` child parses through section 18.6 when present. `membership_approval` is true only when a `membership_approval_mode` child holds a `group_join` child whose `state` attribute equals `on`. `member_add_mode`, `member_link_mode` and `member_share_history_mode` read the string content of the `member_add_mode`, `member_link_mode` and `member_share_group_history_mode` children through their wire parses with errors dropped to absent.

Description fields read from the `description` child when present. The text is the string content of its `body` child. The id, owner, owner PN and owner username come from `id`, `participant`, `participant_pn` and `participant_username`. The time is `t` parsed as a u64 with bad values giving absent.

Community and flag children read as follows. A `parent` child sets `is_parent_group`. Its `default_membership_approval_mode` attribute equal to `request_required` sets `parent_membership_approval_required`. A `linked_parent` child gives `parent_group_jid` from its optional `jid`. Presence of `default_sub_group`, `general_chat`, `allow_non_admin_sub_group_creation`, `no_frequently_forwarded`, `support`, `allow_admin_reports`, `hidden_group`, `incognito`, `group_history`, `auto_add_disabled`, `capi`, `group_safety_check` and `participant_label_enabled` sets the matching bool. A `growth_locked` child gives `GrowthLockInfo` with `type` or empty string and `expiration` parsed as u64 or 0. A `suspended` child sets `is_suspended`. Its `can_auto_file` attribute reads as a protocol bool, absent gives false, and a bad bool fails with `Binary`. An `appeal_status` child requires a `type` attribute, else `MissingNodeAttribute`, and an unknown value fails with `InvalidAppealStatus`. An `appeal_update_time` child requires a parseable `value` through `group_optional_u64_attr`, else `MissingNodeAttribute` naming `appeal_update_time` and `value` after the integer parse rule. An `evolution_version` child requires `value` bounded by `GROUP_EVOLUTION_VERSION_MAX`, else `MissingNodeAttribute` naming `evolution_version` and `value`. A `limit_sharing_enabled` child sets the bool, and its `trigger` reads bounded by `GROUP_SETTING_TRIGGER_MAX` when present.

Build writes children in this order. Participants first. Then `missing_participant_identification`, `locked`, `announcement`, `ephemeral`, `membership_approval_mode` with a `group_join` child carrying `state` `on` when approval is true, `member_add_mode` string content, `member_link_mode` string content, `description`, `parent`, `linked_parent`, `default_sub_group`, `general_chat`, `allow_non_admin_sub_group_creation`, `no_frequently_forwarded`, `member_share_group_history_mode` string content, `growth_locked` with `type` and `expiration`, `support`, `suspended` with `can_auto_file` `true` only when the flag is true, `appeal_status` with `type`, `appeal_update_time` with `value`, `allow_admin_reports`, `hidden_group`, `incognito`, `group_history`, `auto_add_disabled`, `capi`, `evolution_version` with `value`, `group_safety_check`, `participant_label_enabled`, and `limit_sharing_enabled` with `trigger` when present and the bool is true. The description child appears when any description field is present. Its attributes are `id`, `participant`, `participant_pn`, `participant_username` and `t` in that order when present, with a `body` string child when description text is present. The parent child carries `default_membership_approval_mode` `request_required` only when the approval flag is true.

Build writes the `group` node attributes in order `id`, `addressing_mode`, then `subject`, `notify`, `creator`, `creator_pn`, `creator_username`, `creator_country_code`, `creation`, `p_v_id`, `a_v_id`, `open_thread_id`, `s_t`, `s_o`, `s_o_pn`, `s_o_username` and `size` when present. The addressing mode attribute is always written.

### 18.8 Overview data

`GroupOverviewData` holds `id`, `subject`, `size`, `is_parent_group`, `parent_group_jid`, `is_default_sub_group` and `is_general_chat`. Parse requires tag `group` or `community`, else `UnexpectedGroupTag`. It reads `id` required through `parse_group_id`, `subject` optional, and `size` bounded by `GROUP_INFO_PARTICIPANT_LIMIT`. A `linked_parent` child requires a readable `jid` through the required JID rule. A missing attribute fails with `Binary` carrying `Missing required attribute: jid`. A bad value fails with `Binary` carrying `JID parsing error: {inner message}`. Detail children, participant children included, are never read. Build writes `id`, `subject` and `size` attributes in that order, with children `parent`, `linked_parent`, `default_sub_group` and `general_chat` when set.

`GroupParticipatingOverviewResponse` and `GroupParticipatingResponse` wrap group and overview lists. Build writes a `groups` node with the group nodes as children. Parse reads a `groups` node with `group` children or a `communities` node with `community` children. Any other tag fails with `UnexpectedParticipatingTag`.

### 18.9 Create options and the create node

`GroupParticipantOptions` holds `jid`, `phone_number` and `privacy`. `group_participant_options_new(jid)` sets the options absent. `group_participant_options_from_phone(pn)` is `new` with the phone JID as the jid. With helpers set one field and return the options.

`normalize_participants(list)` drops `phone_number` when the participant JID is not exactly a LID JID. Order and other fields stay.

`GroupCreateOptions` holds `subject` string, `participants`, `member_link_mode`, `member_add_mode`, `membership_approval_mode`, `ephemeral_expiration`, `is_parent`, `closed`, `allow_non_admin_sub_group_creation`, `create_general_chat`, `linked_parent`, `hidden_group` and `description`. `group_create_options_new(subject)` sets participants empty, link mode `AdminLink`, add mode `AllMemberAdd`, approval mode `Off`, ephemeral expiration 0, all bools false, and the last two options absent. With helpers set the participant list, append one participant, and set link mode, add mode and ephemeral expiration.

The oracle generates the inline description id from randomness. The candidate build takes `description_id` as an explicit argument, matching the explicit request id rule from section 4. `generate_description_id_live()` draws 4 bytes from `std.sys.Random` under `needs` and formats them as 8 uppercase hex digits. `build_create_group_node_live(options)` needs `std.sys.Random` and fails with `std.os.Errno`.

`build_create_group_node(options, description_id)` writes a `create` node with attribute `subject`. Children appear in this order when set. A `member_link_mode` node with string content. A `member_add_mode` node with string content. One `participant` node per normalized participant, with `jid` then `phone_number` attributes, and a `privacy` child with lowercase hex string content when privacy bytes are present. An `ephemeral` node with attribute `expiration`. A `membership_approval_mode` node with a `group_join` child carrying `state`. A `linked_parent` node with attribute `jid` when a linked parent is set. Otherwise, when `is_parent` is true, a `parent` node with `default_membership_approval_mode` `request_required` when closed, then `allow_non_admin_sub_group_creation` and `create_general_chat` empty nodes when set. A `hidden_group` empty node when set. A `description` node with attribute `id` set to the given description id and a `body` string child when a description is set. When both linked parent and is_parent are set, only the linked parent child appears.

`group_create_build(spec, description_id)` is a set IQ to the empty group server JID with the create node as content. Its parse reads a `group` or `community` child, else `MissingCreateResult`, parses it as metadata, then overlays request flags. Overlay sets `is_parent_group` and ORs the closed and allow-non-admin flags only when the request asked for a parent and neither the response nor the request carries a linked parent. `is_hidden_group` ORs with the request hidden flag in all cases.

`community_create_build(spec)` is a set IQ to the empty group server JID. The create node carries `subject` and children `parent` with the closed attribute when set, `allow_non_admin_sub_group_creation` when set, and `create_general_chat` when set. Its parse reads the create result like the group create parse. Overlay runs only when the response has no `parent_group_jid`. It sets `is_parent_group` and ORs the closed and allow-non-admin flags from the request.

### 18.10 Query and participating specs

`GroupQueryRequest` build is a `query` node with attribute `request` set to `interactive`. Parse of that node is not part of the candidate API.

`group_query_build(spec)` is a get IQ to the group JID. The query node carries `phash` after `request` when the spec phash is present. Parse gives `Full(metadata)` for a `group` or `community` child and `NotModified` when neither child is present. `GroupMetadataOutcome` is that pair.

`GroupParticipatingRequest` holds `include_participants` and `include_description`. The new form sets both true. The overview form sets both false. Build writes a `participating` node with empty `participants` and `description` children for the flags that are true. Parse requires tag `participating`, else `UnexpectedTag`, and reads the flags from child presence.

The participating builds are get IQs to the empty group server JID. The full build carries the new participating request. The overview build carries the overview participating request.

Participating parse reads containers in three shapes. A response node tagged with the container is parsed as the container. A response with a container child parses that child. Otherwise direct children with the child tag are collected, and an empty result fails with `MissingParticipating`. The full community form parses the `communities` container and sets `is_parent_group` true on every entry. The community specs read as follows.

- `group_participating_parse` reads the groups shape when present, else the community form.
- `community_participating_parse` reads the communities shape when present, else the groups shape filtered to parent groups.
- `group_participating_overview_parse` combines the groups and communities shapes when either is present. Communities entries get `is_parent_group` true. When neither shape is present it tries the community overview parse, which fails as the direct rule states.
- `community_participating_overview_parse` reads the communities shape when present, else the groups overview shape filtered to parent groups.

The refresh parse returns batch metadata rows. When the response itself is a `groups` or `communities` node, rows come from it. Otherwise every `groups` and `communities` child in order contributes rows during the walk, direct `group` and `community` children only set flags, and direct rows append after the walk, groups before communities. No shape at all fails with `MissingParticipating` naming `groups` and `group`. A container whose content is bytes or string fails with `MissingParticipating` naming that container and child. A container with child nodes but no recognized rows fails the same way. An empty container succeeds with no rows. The batch row rule is in section 18.13.

### 18.11 Subject, description and leave

`set_group_subject_build(spec)` is a set IQ to the group JID with a `subject` node holding the subject text as string content. `set_group_subject_parse(spec, node)` always succeeds. The contextual parse with the request node is out of scope for this slice, as in section 7 for passive mode.

`SetGroupDescriptionIq` holds the group JID, a description option, the new id and a previous id option. `set_group_description_new(group, description, id, prev)` takes the id explicitly. `set_group_description_new_live(group, description, prev)` needs `std.sys.Random` and fails with `std.os.Errno`, drawing the id like `generate_description_id_live`. Build is a set IQ to the group JID. With a description, the node carries `id` then `prev` when present, with a `body` string child. Without a description, the node carries `id`, then `delete` set to `true`, then `prev` when present, with no children. Parse always succeeds.

`leave_group_build(spec)` is a set IQ to the empty group server JID with a `leave` node holding a `group` child with attribute `id`. Parse always succeeds.

### 18.12 Participant actions

`ParticipantChangeResponse` holds `jid`, `status`, `error`, `phone_number`, `username` and `add_request`. Parse requires tag `participant`, else `UnexpectedTag`. The `jid` reads as an optional JID with absent or bad giving `MissingParticipantJid`. `status` reads the `type` attribute. `error` reads the `error` attribute. `phone_number` reads as an optional JID. `username` reads the `username` attribute only. An `add_request` child requires `code`, else `MissingAddRequestAttribute`. It requires `expiration` present, else `MissingAddRequestAttribute`, and parseable as a Rust u64, else `InvalidAddRequestExpiration`. `participant_change_is_ok(r)` is true when `error` is absent. Build writes attributes in order `jid`, `type` from status, `error`, `phone_number`, `username`, with an `add_request` child carrying `code` and `expiration` when present.

`AddRequestInfo` holds `code` and `expiration`.

Action specs. Each builds a set IQ to the group JID with participant children carrying `jid`. Each parse reads its action child through the `Structure` rule and collects `ParticipantChangeResponse` values from its `participant` children.

- `add_participants_build` uses action `add`. Participants come from `GroupParticipantOptions`. The `phone_number` attribute appears only when the JID is exactly LID and a phone number is present. A `privacy` child with lowercase hex string content appears when privacy bytes are present.
- `remove_participants_build` uses action `remove`.
- `remove_participants_including_linked_groups_build` uses action `remove` with attribute `linked_groups` set to `true` on the action node.
- `promote_participants_build` uses action `promote`.
- `demote_participants_build` uses action `demote`.
- `cancel_membership_requests_build` uses action `cancel_membership_requests`.
- `revoke_request_code_build` uses action `revoke`.
- `membership_request_action_build` wraps the action, `approve` or `reject`, in a `membership_requests_action` node. Its parse requires the outer node, then the inner action node for the requested side, then collects participants from the inner node.

Constructors are `new(group, jids)` for the JID list specs, `add_participants_new(group, jids)` and `add_participants_with_options(group, options)` for add, and `membership_request_action_approve(group, jids)` with `membership_request_action_reject(group, jids)` for the membership action. Invite link spec. `get_group_invite_link_build` is a get IQ unless `reset` is true, then a set IQ, to the group JID with an `invite` node. Parse fails with `Structure` when the `invite` child or its `code` attribute is missing, and returns `https://chat.whatsapp.com/{code}`.

### 18.13 Batch specs

A batch row node reads its shape from attributes before any metadata parse. An `error` attribute requires `id` through `required_attr` and `parse_group_id`. Code `403` gives `Forbidden`, code `404` gives `NotFound`, and any other value fails with `UnexpectedBatchError`. A `truncated` attribute other than `true` fails with `InvalidTruncated`. Absent gives false. A truncated row requires `id` and a `size` bounded by `GROUP_INFO_PARTICIPANT_LIMIT`, with a missing size failing with `MissingTruncatedSize`. A non-truncated, non-error row is full.

`BatchGroupMetadataResult` is `Full(metadata)`, `Truncated { id, size, is_parent_group }`, `Forbidden(jid)` and `NotFound(jid)`. A full row in a communities container sets `is_parent_group` true after parsing. A truncated row carries the container flag.

`BatchGroupOverviewResult` is `Full(overview)`, `Truncated { id, size }`, `Forbidden(jid)` and `NotFound(jid)`.

`batch_group_build(spec)` is a get IQ to the empty group server JID with a `query` node holding one `group` node per JID, each with attribute `jid`. `batch_get_group_info_parse` requires a `groups` child, then runs the refresh entry rule from section 18.10 on every `groups` container in order. `batch_get_group_overview_parse` requires the first `groups` child and maps only its direct `group` children through the batch shape rule with the overview parser for full rows. The refresh entry validation of section 18.10 does not run in the overview batch parse.

### 18.14 Property toggles and small specs

Each toggle build is a set IQ to the group JID with one empty child node. Parse always succeeds.

- Locked uses `locked` and `unlocked`.
- Announcement uses `announcement` and `not_announcement`.
- No frequently forwarded uses `no_frequently_forwarded` and `frequently_forwarded_ok`.
- Allow admin reports uses `allow_admin_reports` and `not_allow_admin_reports`.
- Group history uses `group_history` and `no_group_history`.

`set_group_ephemeral_build` writes an `ephemeral` node with `expiration` when an expiration is present, plus `trigger` only when a trigger is present and at most `EPHEMERAL_TRIGGER_MAX`. Without an expiration it writes `not_ephemeral` and ignores the trigger. Constructors are enable, enable with trigger, and disable forms. The enable forms expect a nonzero expiration. The oracle type enforces that. The candidate stores the given u32.

`set_group_membership_approval_build` writes `membership_approval_mode` with a `group_join` child carrying `state` from the mode wire. `set_member_add_mode_build` writes a `member_add_mode` node with string content from the mode wire. `acknowledge_group_build` writes an `ack` node. `delete_community_build` writes a `delete_parent` node to the parent JID. `report_group_messages_build` writes a `reports` node with one `report` child per message id, attribute `message_id`.

### 18.15 Link, unlink and linked queries

`LinkedGroupResult` holds `jid` and `error`. The error reads the `error` attribute parsed as a Rust u32 with bad values giving absent.

`LinkSubgroup` holds `jid` and `hidden_group`, with visible and hidden constructors. `link_subgroups_build` is a set IQ to the parent JID. It writes `links` with a `link` child carrying `link_type` `sub_group`. Each group child carries `jid`, with a `hidden_group` child when hidden. Parse requires `links`, then `link` inside it, then reads each `group` child. The `jid` attribute is required through the `Structure` rule and parses as a JID through the `Jid` rule.

`unlink_subgroups_build` is a set IQ to the parent JID. It writes `unlink` with `unlink_type` `sub_group`. Each group child carries `jid`, plus attribute `remove_orphaned_members` set to `true` when the flag is set. Parse requires `unlink`, then reads group children like the link parse.

`query_linked_group_build` is a get IQ to the parent JID with a `query_linked` node carrying `type` `sub_group` and `jid`. Parse requires `linked_group`, then `group` inside it, then parses metadata.

`get_linked_groups_participants_build` is a get IQ to the parent JID with a `linked_groups_participants` node. Parse requires that child. Direct `participant` children win when any exist. Otherwise participants collect from each `group` child in order.

### 18.16 Join flows

`JoinGroupResult` is `Joined(jid)` or `PendingApproval(jid)`. `join_group_result_jid(r)` returns the inner JID.

The shared join parse reads a `group` or `community` child first. It requires `jid` on that child through the `Structure` rule and parses it with `InvalidGroupJid` on failure, giving `Joined`. It then reads a `membership_approval_request` child the same way, giving `PendingApproval`. Otherwise it fails with `MissingJoinResult`.

`accept_group_invite_build` is a set IQ to the empty group server JID with an `invite` node carrying `code`. Its parse is the shared join parse.

`accept_group_invite_v4_build` is a set IQ to the group JID with an `accept` node carrying `code`, `expiration` as a decimal i64, and `admin` rendered, in that order. Its plain parse runs the shared join parse when a `group` or `community` child is present. Otherwise exactly one `membership_approval_request` child gives `PendingApproval` for the spec group. Any other count, zero included, gives `Joined` for the spec group. The contextual parse is out of scope for this slice.

`join_linked_group_build` is a set IQ to the parent JID with a `join_linked_group` node carrying `jid`. Its plain parse gives `Joined` for the spec subgroup when the response content is empty. It gives `Joined` from the group id when the response holds exactly one `linked_group` child holding exactly one `group` child with a parseable `id`. Any other shape falls through to the shared join parse. The contextual parse is out of scope for this slice.

`get_group_invite_info_build` is a get IQ to the empty group server JID with an `invite` node carrying `code`. Parse reads a `group` or `community` child, else `MissingInviteResult`, then parses metadata.

### 18.17 Membership requests

`get_membership_requests_build` is a get IQ to the group JID with a `membership_approval_requests` node. Parse requires that child, else `MissingMembershipRequests`. Each `membership_approval_request` child requires `jid` through the `Structure` rule, parses it with `InvalidMembershipJid` on failure, and reads `request_time` as a u64 parse with bad values giving absent.

### 18.18 Profile pictures

`PictureType` is in section 18.1. `GroupPictureEntry` holds `jid`, `picture_type`, `existing_id` and `is_parent_group`, with a new constructor for the first two fields and with helpers for the last two.

`get_group_profile_pictures_build` is a get IQ to the spec destination or the empty group server JID. The `pictures` node carries `linked_groups_membership_hint` when a hint is present. Picture children carry attributes in order `type`, `query` set to `url`, then `parent_group_jid` when the entry is a parent group else `sub_group_jid`, then `id` when an existing id is present.

Parse requires `pictures`. Each `picture` child reads its JID from `sub_group_jid`, then `parent_group_jid`, then `jid`. A child with none of the three is skipped. A present JID string goes through `parse_group_id` with errors kept. `status` parses as a Rust u16 with bad values giving absent. `url`, `direct_path` belong to the matching attributes, and the `id` attribute gives `photo_id`.

`GroupProfilePicture` holds the group JID, url, direct path, photo id and status options. `group_profile_picture_is_unchanged` is status 304. `group_profile_picture_is_not_found` is status 204. `group_profile_picture_is_found` is a present url. `group_profile_picture_outcome` gives `Unchanged` for 304, `NotFound` for 204, `Error` for a status at least 400, `Found` with url, direct path and photo id when a url is present, and `NotFound` otherwise, in that order.

### 18.19 Reported messages

`get_reported_group_messages_build` is a get IQ to the group JID with a `reports` node. Parse reads `addressing_mode` from the response node itself through the wire parse with errors dropped to absent. It requires the `reports` child through the `Structure` rule. Each `report` child requires `message_id`. Each `reporter` child requires a readable `jid`, else `MissingReporterAttribute` naming `jid`, and a readable `timestamp` u64, else `MissingReporterAttribute` naming `timestamp`. Bad JID and bad integer values count as missing here because both reads are optional reads. `phone_number` reads as an optional JID and `username` as an optional string.

`ReportedGroupMessages` holds the addressing mode option and the report list. `ReportedGroupMessage` holds `message_id` and reporters. `GroupMessageReporter` holds `jid`, `timestamp`, `phone_number` and `username`.

### 18.20 Candidate API additions

All in namespace `parcel8_iq_stanza`.

- Constants from section 18.1.
- Wire enums `MemberLinkMode`, `MemberAddMode`, `MembershipApprovalMode`, `MemberShareHistoryMode`, `GroupAppealStatus`, `AddressingMode`, `ParticipantType`, `GroupQueryRequestType` and `PictureType`, each with `wire()`. Helpers `member_link_mode_from_wire`, `member_add_mode_from_wire`, `member_add_mode_default`, `membership_approval_mode_from_wire`, `membership_approval_mode_default`, `member_share_history_mode_from_wire`, `member_share_history_mode_default`, `group_appeal_status_from_wire`, `addressing_mode_from_wire`, `participant_type_from_opt`, `participant_type_is_admin`, `participant_type_default` and `jid_is_lid`. The `from_wire` helpers return options except `addressing_mode_from_wire`, which fails with `GroupNodeError.Wire` on unknown values, and `participant_type_from_opt`, which fails with `UnknownParticipantType` on unknown present values.
- `InviteInfoError` and `GroupJoinError` with `from_code`, `code()` and `message()`. Constructors are `invite_info_error_from_code` and `group_join_error_from_code`.
- `StringLengthError` with `code()`, `message()` and `debug()`. `GroupSubject` and `GroupDescription` structs with `text`, constructors `group_subject_new`, `group_subject_unchecked`, `group_description_new`, `group_description_unchecked`, and `group_subject_text` plus `group_description_text` readers.
- `GroupNodeError` with `code()`, `message()` and `debug()`.
- `group_optional_u64_attr`, `group_optional_bounded_u32_attr`, `node_content_as_string`, `parse_group_id`, `GrowthLockInfo`, `participant_type_from_wire`, `protocol_bool_value`, `hex_encode_lower`, `hex_encode_upper`, `rust_parse_u32_opt`, `rust_parse_u16_opt`, `req_child_g`, `req_attr_g`, `binary_bool_list_message` and `binary_bool_error`.
- `GroupParticipantDetails` with `group_participant_details_default`, `parse_group_participant_details`, `GroupParticipantResponse` with `parse_group_participant_response` and `group_participant_response_to_node`.
- `GroupEphemeralSettings` with `parse_group_ephemeral_settings` and `group_ephemeral_settings_to_node`.
- `GroupMetadataResponse` with `parse_group_metadata_response` and `group_metadata_to_node`.
- `GroupOverviewData` with `parse_group_overview_data` and `group_overview_to_node`. `GroupParticipatingResponse` with `groups` and `parse_group_participating_response_node`, `group_participating_response_to_node`. `GroupParticipatingOverviewResponse` with `groups` and `parse_group_participating_overview_response_node`, `group_participating_overview_response_to_node`.
- `GroupParticipantOptions` with `group_participant_options_new`, `group_participant_options_from_phone`, `group_participant_options_with_phone_number`, `group_participant_options_with_privacy`. `normalize_participants`. `GroupCreateOptions` with `group_create_options_new`, `group_create_options_with_participant`, `group_create_options_with_participants`, `group_create_options_with_member_link_mode`, `group_create_options_with_member_add_mode`, `group_create_options_with_ephemeral_expiration`. `build_create_group_node`, `build_create_group_node_live`, `generate_description_id_live`.
- `GroupCreateIq` with `group_create_new`, `group_create_build`, `group_create_parse`. `CommunityCreateIq` with `community_create_new`, `community_create_build`, `community_create_parse`.
- `GroupQueryIq` with `group_query_new`, `group_query_with_phash`, `group_query_build`, `group_query_parse`. `GroupMetadataOutcome`.
- `GroupParticipatingRequest` with `group_participating_request_new`, `group_participating_request_overview`, `group_participating_request_to_node`, `parse_group_participating_request`. Unit specs `GroupParticipatingIq`, `GroupParticipatingOverviewIq`, `CommunityParticipatingIq`, `CommunityParticipatingOverviewIq`, `GroupParticipatingRefreshIq` with `new` constructors named after the spec in snake form, build functions `group_participating_build`, `group_participating_overview_build`, `community_participating_build`, `community_participating_overview_build`, `group_participating_refresh_build`, and parse functions `group_participating_parse`, `group_participating_overview_parse`, `community_participating_parse`, `community_participating_overview_parse`, `group_participating_refresh_parse`.
- `SetGroupSubjectIq` with `set_group_subject_new`, `set_group_subject_build`, `set_group_subject_parse`. `SetGroupDescriptionIq` with `set_group_description_new`, `set_group_description_new_live`, `set_group_description_build`, `set_group_description_parse`. `LeaveGroupIq` with `leave_group_new`, `leave_group_build`, `leave_group_parse`.
- `AddRequestInfo`, `ParticipantChangeResponse` with `parse_participant_change_response`, `participant_change_response_to_node`, `participant_change_is_ok`. Action specs `AddParticipantsIq`, `RemoveParticipantsIq`, `RemoveParticipantsIncludingLinkedGroupsIq`, `PromoteParticipantsIq`, `DemoteParticipantsIq`, `CancelMembershipRequestsIq`, `RevokeRequestCodeIq`, `MembershipRequestActionIq`, each with snake form constructors and `build` plus `parse` functions named after the spec with the snake form. Add constructors are `add_participants_new` and `add_participants_with_options`.
- `GetGroupInviteLinkIq` with `get_group_invite_link_new`, `get_group_invite_link_build`, `get_group_invite_link_parse`.
- Toggle specs `SetGroupLockedIq`, `SetGroupAnnouncementIq`, `SetGroupEphemeralIq`, `SetGroupMembershipApprovalIq`, `SetNoFrequentlyForwardedIq`, `SetAllowAdminReportsIq`, `SetGroupHistoryIq`, `SetMemberAddModeIq`, each with snake form constructors, build functions and parse functions that always succeed. Locked constructors are `set_group_locked_lock` and `set_group_locked_unlock`. Announcement constructors are `set_group_announcement_announce` and `set_group_announcement_unannounce`. Ephemeral constructors are `set_group_ephemeral_enable`, `set_group_ephemeral_enable_with_trigger` and `set_group_ephemeral_disable`. Membership action constructors are `membership_request_action_approve` and `membership_request_action_reject`.
- `LinkedGroupResult`, `LinkSubgroup` with `link_subgroup_visible` and `link_subgroup_hidden`, `LinkSubgroupsResponse`, `UnlinkSubgroupsResponse`, `LinkSubgroupsIq` with `link_subgroups_new` and `link_subgroups_new_with_groups`, `link_subgroups_build`, `link_subgroups_parse`. `UnlinkSubgroupsIq` with `unlink_subgroups_new`, `unlink_subgroups_build`, `unlink_subgroups_parse`. `DeleteCommunityIq` with `delete_community_new`, `delete_community_build`, `delete_community_parse`. `QueryLinkedGroupIq` with `query_linked_group_new`, `query_linked_group_build`, `query_linked_group_parse`. `GetLinkedGroupsParticipantsIq` with `get_linked_groups_participants_new`, `get_linked_groups_participants_build`, `get_linked_groups_participants_parse`.
- `JoinGroupResult` with `join_group_result_jid`. `parse_join_group_response`. `AcceptGroupInviteIq` with `accept_group_invite_new`, `accept_group_invite_build`, `accept_group_invite_parse`. `AcceptGroupInviteV4Iq` with `accept_group_invite_v4_new`, `accept_group_invite_v4_build`, `accept_group_invite_v4_parse`. `JoinLinkedGroupIq` with `join_linked_group_new`, `join_linked_group_build`, `join_linked_group_parse`. `GetGroupInviteInfoIq` with `get_group_invite_info_new`, `get_group_invite_info_build`, `get_group_invite_info_parse`.
- `GetMembershipRequestsIq` with `get_membership_requests_new`, `get_membership_requests_build`, `get_membership_requests_parse`. `MembershipRequest`. `AcknowledgeGroupIq` with `acknowledge_group_new`, `acknowledge_group_build`, `acknowledge_group_parse`.
- `BatchGroupMetadataResult`, `BatchGroupOverviewResult`, `BatchGetGroupInfoIq` with `batch_get_group_info_new`, `batch_get_group_info_build`, `batch_get_group_info_parse`. `BatchGetGroupOverviewIq` with `batch_get_group_overview_new`, `batch_get_group_overview_build`, `batch_get_group_overview_parse`.
- `GroupProfilePictureOutcome`, `GroupProfilePictureOutcome` helpers `group_profile_picture_is_unchanged`, `group_profile_picture_is_not_found`, `group_profile_picture_is_found`, `group_profile_picture_outcome`. `PictureType`. `GroupPictureEntry` with `group_picture_entry_new`, `group_picture_entry_with_existing_id`, `group_picture_entry_as_parent_group`. `GetGroupProfilePicturesIq` with `get_group_profile_pictures_new`, `get_group_profile_pictures_with_type`, `get_group_profile_pictures_with_entries`, `get_group_profile_pictures_with_to_jid`, `get_group_profile_pictures_with_membership_hint`, `get_group_profile_pictures_build`, `get_group_profile_pictures_parse`.
- `GroupMessageReporter`, `ReportedGroupMessage`, `ReportedGroupMessages`. `ReportGroupMessagesIq` with `report_group_messages_new`, `report_group_messages_build`, `report_group_messages_parse`. `GetReportedGroupMessagesIq` with `get_reported_group_messages_new`, `get_reported_group_messages_build`, `get_reported_group_messages_parse`.

## 19. Group notifications slice 4b

This section is slice 4b. It covers the runtime code in `stanza/groups.rs` and its siblings `identity.rs`, `envelope_generated.rs`, `envelope_runtime.rs`, `normalized.rs`, `normalized_notification.rs`, `actions_normalized.rs`, `create_normalized.rs`, `link_normalized.rs`, `link_generated.rs`, `unlink_generated.rs`, `suggestions_normalized.rs`, `normalization_warning.rs` behavior as it shows in results, and `legacy_adapter.rs`. The generated conformance files (`envelope_conformance.rs`, `actions_conformance.rs`, `create_conformance.rs`, `normalization_conformance.rs`) and the test only projection in `actions_oracle_projection.rs` are test code in the oracle. They stay out. The behaviors they exercise run through the public parses in this section. The `parse_*_with_warnings` forms take a warning sink in the oracle. The candidate has no sink. The ignore warnings forms are the candidate forms. A null link or unlink result and a null normalized action are pinned through those forms. Nothing in this section needs randomness, a clock, or a network call. Context facts arrive as data in section 19.3.

Two parsers read the same stanza. The legacy parser in section 19.5 is permissive. It returns absent only when the `from` attribute is absent or unreadable as a JID. The normalized parser in sections 19.6 to 19.11 is strict. It checks the envelope, uses qualified JID classes from section 19.2, and fails with typed errors. Section 19.12 maps a normalized result back to the legacy shape. The candidate keeps both parsers because the oracle keeps both.

### 19.1 Errors

`GroupParseError` has variants `Tag`, `Destination`, `Field(str)`, `UnknownAction(str)`, `NumericRange(str)`, `UnsupportedActionType(str)`, `MissingContext(str)`, `Rejected(str)` and `Action(GroupActionParseError)`. Codes are the variant names. Messages are `expected notification tag`, `notification destination does not match this device`, `missing or invalid {field}`, `Unrecognized group action {tag}`, `integer outside the qualified API range for {field}`, `non-string action value for {field}`, `missing context fact {field}`, `envelope rejected: {text}`, and the inner message for `Action`. Debug is the Rust derived form, such as `Field("t")` or `Action(Parse(Field("t")))`, with Rust debug string quoting for string payloads.

`GroupActionParseError` has variants `Parse(GroupParseError)`, `Create(CreateParseError)`, `Suggestion(SuggestionParseError)` and `MissingRequestFallbackAuthor`. Codes are the variant names. Messages pass through the inner error for the first three variants. The last message is `request fallback requires an envelope author`. Debug is the derived form.

`CreateParseError` has `Field(str)` and `NumericRange(str)`. Messages are `missing or invalid {field}` and `unsupported non-exact JavaScript integer in {field}`. `SuggestionParseError` has `Field(str)`, `NumericRange(str)` and `InheritedReason(str)`. Messages are the same two forms plus `unsupported inherited suggestion reason {value}`. Debug for both types is the derived form. Checks pin code, message and debug together for these types.

`JsIntegerError` has `NotInteger` and `OutsideExactRange`. Code names are the variant names. No message form is pinned for this candidate only helper error. The normalized parses map it to `Field` or `NumericRange` as the sections below state.

### 19.2 Qualified identity and JS integer reads

Validation runs before the core JID parser from section 2. A validated string still parses through `parse_jid`. Split takes the first `@`. A second `@` in the server part fails. A decimal string has length in the stated range, starts with a digit from 1 to 9, and holds only ASCII digits.

`qualified_user_jid(s)` accepts these forms. Server `s.whatsapp.net` takes a phone user. A phone user is `0`, or a number of 5 to 20 digits that does not start with `10`, with an optional agent part after the first `.` of 1 to 2 digits. Server `lid` takes 1 to 15 digits. Servers `msgr` and `bot` take 1 to 20 digits after an optional `:0` suffix is dropped. Server `interop` takes an integrator of 1 to 3 digits, a `-`, and a number of 1 to 15 digits, after the same optional `:0` drop. Any other server fails.

`qualified_phone_jid(s)` accepts only the phone form on `s.whatsapp.net`. `qualified_lid_jid(s)` accepts only 1 to 15 digits on `lid`. Device forms fail both. `qualified_group_jid(s)` accepts server `g.us` with a user of 1 to 20 digits, or a creator of 5 to 20 digits that does not start with `10`, a `-`, and a time of exactly 10 digits.

`parse_js_integer(s)` follows JS `parseInt` in base 10 with an exact range bound. It drops leading whitespace from this set, the ASCII space and tab and line feed and vertical tab and form feed and carriage return, plus code points U+00A0, U+1680, U+2000 to U+200A, U+2028, U+2029, U+202F, U+205F, U+3000 and U+FEFF. Other whitespace such as U+0085 does not count. An optional `+` or `-` sign follows. Digits are read as a prefix. Trailing text after the digits is ignored. No digits gives `NotInteger`. A value whose magnitude passes 9007199254740991 at any step gives `OutsideExactRange`. The result is negated when the sign is `-`.

`parse_js_time(s)` runs `parse_js_integer`, casts the result to i32 with wrap, and then raises the result to at least -2147483647.

### 19.3 Context as data

`GroupParseContext` holds `me_device_lid` option, `me_device_pn` option, `username_displayed` bool, `history_after_join` bool, `opus_enabled` bool, `me_account_jids` list, and `country_code_pairs` list of `Attr`. The oracle takes two functions in the context. The candidate replaces the account test with list membership under section 2 equality. It replaces the country lookup with the first pair whose key equals the input code. Absent gives absent. `history_after_join` is retained for shape parity. No parse in this slice reads it. Participant history reads happen either way.

`group_parse_context_new(me_device_lid, me_device_pn, username_displayed, opus_enabled)` sets `history_after_join` false and both lists empty. `group_parse_context_with_history_after_join(ctx, value)`, `group_parse_context_with_me_account(ctx, jid)` and `group_parse_context_with_country_code(ctx, input, output)` set one field and return the context.

`GroupActionFacts` holds `group_jid`, `author` option, `timestamp` i64 and `is_lid_addressing_mode` bool. The normalized action parse takes the context and the facts. The envelope parse in section 19.7 builds facts from its own prefix reads and passes them on.

### 19.4 Legacy types and wire enums

`MembershipRequestMethod` wires are `invite_link` default, `linked_group_join` and `non_admin_add`. `membership_request_method_from_wire` returns an option. `membership_request_method_default()` is `InviteLink`.

`GroupParticipantRole` wires are `participant` default, `admin` and `superadmin`. `group_participant_role_from_wire` returns an option. `group_participant_role_default()` is `Participant`. `group_participant_role_is_admin` is true for `Admin` and `SuperAdmin`. `group_participant_role_is_super_admin` is true only for `SuperAdmin`.

`GroupHistorySentState` wires are `HISTORY_NOT_SENT`, `HISTORY_SENT` and `NOTICE_SENT`. `group_history_sent_state_from_wire` returns an option. `group_history_sent_state_code` maps an option of the state to 1, 2 or 3.

`GroupParticipantInfo` holds `jid`, `phone_number` option, `display_name` option, `role` option, `lid` option, `username` option, `join_time` option u64 and `group_history_sent_state` option. `group_participant_info_is_admin(info)` is true when the role option is `Admin` or `SuperAdmin`. `group_participant_info_is_super_admin(info)` is true only for `SuperAdmin`.

`GroupNotification` holds `group_jid`, `notification_id` option, `notify` option, `offline` option, `participant` option, `participant_pn` option, `participant_username` option, `participant_country_code` option, `timestamp` u64, `is_lid_addressing_mode` bool, `has_incomplete_participant_information` bool and `actions` list.

`GroupNotificationAction` has one variant per wire tag in the oracle enum. Participant variants are `Add { participants, reason }`, `Remove { participants, reason }`, `Promote { participants }`, `Demote { participants }` and `Modify { participants }`. Metadata variants are `Subject { subject, subject_owner, subject_owner_pn, subject_owner_username, subject_time }` and `Description { id, description }`. Setting variants are `Locked { threshold }`, `Unlocked`, `Announce`, `NotAnnounce`, `Ephemeral { expiration, trigger }`, `MembershipApprovalMode { enabled }`, `MembershipApprovalRequest { request_method, parent_group_jid }`, `CreatedMembershipRequests { request_method, parent_group_jid, requests }`, `RevokedMembershipRequests { participants }`, `MemberAddMode { mode }`, `NoFrequentlyForwarded` and `FrequentlyForwardedOk`. Invite variants are `Invite { code }`, `RevokeInvite`, `GrowthLocked { expiration, lock_type }` and `GrowthUnlocked`. Lifecycle variants are `Create { raw }`, `Delete { reason }`, `Link { link_type, raw }`, `Unlink { unlink_type, unlink_reason, raw }`, `LinkedGroupPromote { participants }` and `LinkedGroupDemote { participants }`. Toggle variants are `Suspended`, `Unsuspended`, `AutoAddDisabled`, `IsCapiHostedGroup`, `GroupSafetyCheck`, `LimitSharingEnabled { trigger }`, `AllowAdminReports`, `NotAllowAdminReports`, `Reports`, `AllowNonAdminSubGroupCreation` and `NotAllowNonAdminSubGroupCreation`. Suggestion variants are `CreatedSubGroupSuggestion { raw }`, `RevokedSubGroupSuggestions { raw }` and `ChangeNumber { new_owner, sub_group_suggestions }`. The catch all is `Unknown { tag }`. `group_notification_action_tag(a)` returns the wire tag. The `Ephemeral` variant returns `ephemeral` even when the wire tag was `not_ephemeral`. `Unknown` returns its payload.

### 19.5 Legacy parse

`parse_group_notification(node)` returns absent when the `from` attribute does not read as a JID under section 1. It does not check the node tag. Fields read as follows. `notification_id` is `id`. `notify` is `notify`. `offline` is `offline`. `participant`, `participant_pn` read as optional JIDs, so a bad value gives absent. `participant_username` and `participant_country_code` read as optional strings. `timestamp` is `optional_u64` on `t`, or 0 when absent or bad. `is_lid_addressing_mode` is true only when `addressing_mode` equals `lid`.

Children come only from nodes content. Any other content gives no actions and a false incomplete flag. A child tagged `missing_participant_identification` sets `has_incomplete_participant_information` true and adds no action. Each other child parses by tag through the rules below. Actions keep wire order.

Participant lists read direct `participant` children. A child whose `jid` does not read as a JID is skipped. `phone_number` and `lid` read as optional JIDs. `display_name` reads as an optional string. The role reads the `type` attribute through the wire parse. Absent or unknown gives `Participant`. The role option is present in every kept participant. `username` reads `username`, then `participant_username`. `join_time` reads as `optional_u64`. The history state reads through its wire parse. Absent or unknown gives absent.

Requested user lists read direct `requested_user` children the same way, except only `jid`, `phone_number` and `username` read. The role, lid, display name, join time and history state stay absent.

Action rules by tag follow. `add` and `remove` read participants and the optional `reason` string. `promote`, `demote` and `modify` read participants. `subject` reads `subject` or empty string, `s_o` and `s_o_pn` as optional JIDs, `s_o_username` as an optional string and `s_t` as `optional_u64`. `description` reads `id` or empty string. A `delete` child gives absent description. Else a `body` child gives its string content through `node_content_as_string`. No body child gives absent. `locked` reads the optional `threshold` string. `unlocked`, `announcement`, `not_announcement`, `no_frequently_forwarded` and `frequently_forwarded_ok` are unit variants. `ephemeral` and the alias `not_ephemeral` both read `expiration` as `optional_u64` kept only when it fits u32, else 0, and `trigger` the same way as an option. The alias reads attributes when present. `membership_approval_mode` is enabled only when a `group_join` child has `state` equal to `on`. `membership_approval_request` reads the request method and `parent_group_jid` as an optional JID. `created_membership_requests` reads the same two plus requested users. `revoked_membership_requests` collects readable `jid` attributes from `participant` children as JIDs. `member_add_mode` reads string content or valid UTF-8 bytes content as the mode, and empty string for any other content. `invite` reads `code` or empty string. `revoke` is `RevokeInvite`. `growth_locked` reads `expiration` as `optional_u64` kept only when it fits u32, else 0, and `type` or empty string. `growth_unlocked` is a unit variant. `create` keeps the whole child as `raw`. `delete` reads the optional `reason` string. `link` reads `link_type` or empty string and keeps `raw`. `unlink` reads `unlink_type` or empty string, the optional `unlink_reason` string and `raw`. `linked_group_promote` and `linked_group_demote` read participants. `limit_sharing_enabled` reads `trigger` as `optional_u64` kept only when it fits u32. `change_number` reads `jid` as an optional JID and collects readable `jid` attributes from `sub_group_suggestion` children. Every other tag in this paragraph that has no fields gives its unit variant. Any other tag gives `Unknown` with the tag.

The request method reads through its wire parse. Absent or unknown gives `InviteLink`.

`parse_groups_dirty(node)` returns absent when the first child is missing or its tag is not `groups_dirty`. Else it returns the readable `jid` attributes of direct `group` children of that first child, in order. Children after the first do not matter.

Invalid UTF-8 in bytes content is out for the string reads in this section, as in section 18. The oracle uses lossy replacement there. The candidate gives absent or empty string. Checks use string content and valid UTF-8 bytes content only.

### 19.6 Normalized envelope parse

`NormalizedGroupNotification` holds `external_id`, `chat_id`, `is_lid_addressing_mode`, `author` option, `author_phone_number` option, `author_username` option, `author_username_country_code` option, `timestamp` i64, `pushname` option, `offline` option, `actions` list, `has_incomplete_participant_information` bool and `diagnostics` list. `GroupNotificationDiagnostic` holds `message_parts` list of strings and `error` a `GroupParseError`.

`parse_normalized_group_notification(node, ctx)` fails with `GroupParseError`. Reads run in this order, and the first failure wins.

1. The tag must be `notification`, else `Tag`.
2. When a `to` attribute is present, the context must hold `me_device_lid`, else `MissingContext("me_device_lid")`. The `to` string must equal the rendered lid, or equal the rendered `me_device_pn` when that option is present. Else the error is `Destination`.
3. `from` reads through `qualified_group_jid`. Absent or bad gives `Field("from")`.
4. `participant` reads through `qualified_user_jid` when present. Bad gives `Field("participant")`. Absent gives absent author.
5. `participant_pn` reads through `qualified_phone_jid` when present. A bad value does not fail. It adds one diagnostic with message parts `Known error T150827746: ` and empty string, and error `Field("participant_pn")`. The author phone number is absent then. Absent also gives absent with no diagnostic.
6. `t` reads through `parse_js_time`. Absent or `NotInteger` gives `Field("t")`. `OutsideExactRange` gives `NumericRange("t")`.
7. The lid flag is true only when `addressing_mode` is present and equals `lid`.
8. `participant_username` reads only when present and `username_displayed` is true. Else absent.
9. `participant_country_code` reads only when present and `username_displayed` is true, through the country pairs. A lookup miss gives absent. Else absent.

After these reads, a node with non nodes content gives `Field("children")`. Content is nodes or empty in every passing case. Each child then parses through section 19.8. A `missing_participant_identification` child is not an action. It records marker presence. A child whose normalized parse gives no action adds nothing. Action errors map as section 19.8 states and fail the whole parse at that child.

Last reads run after all children. `id` is a required string, else `Field("id")`. `external_id` is that value. `pushname` reads `notify` as an optional string. `offline` reads as an optional string. `t` reads again through `parse_js_time` for the timestamp field. The incomplete flag is true only when the marker was seen and `username_displayed` is true. Diagnostics carry over from step 5.

An unknown action therefore fails before a missing `id` fails. Checks pin that order.

### 19.7 Normalized action types

`NormalizedGroupActionType` wires are `create`, `add`, `delete`, `remove`, `promote`, `demote`, `linked_group_promote`, `linked_group_demote`, `modify`, `subject`, `desc_add`, `desc_remove`, `suspend`, `restrict`, `announce`, `no_frequently_forwarded`, `invite`, `ephemeral`, `revoke_invite`, `growth_locked`, `growth_unlocked`, `sub_group_link`, `parent_group_link`, `sibling_group_link`, `sub_group_unlink`, `parent_group_unlink`, `sibling_group_unlink`, `delete_parent_group_unlink`, `integrity_parent_group_unlink`, `integrity_sub_group_unlink`, `membership_approval_mode`, `membership_approval_request`, `allow_admin_reports`, `admin_report_received`, `created_membership_requests`, `revoked_membership_requests`, `allow_non_admin_sub_group_creation`, `created_subgroup_suggestion`, `revoked_sub_group_suggestions`, `subgroup_suggestions_change_number`, `member_add_mode`, `general_chat_auto_add_disabled` and `group_safety_check`. There is no default variant. `normalized_group_action_type_from_wire` returns an option.

`GroupAddReason` wires are `invite`, `accept`, `linked_group_join`, `auto_add`, `default_subgroup_admin_add`, `default_sub_group_promote`, `invite_auto_add` and `general_chat_auto_add`. `GroupRemoveReason` has `default_sub_group_demote`. `GroupDeleteReason` wires are `integrity_delete_parent` and `delete_parent`. `NormalizedMembershipRequestMethod` wires are `NonAdminAdd`, `InviteLink` and `LinkedGroupJoin`. Each type has a `from_wire` option helper and a `wire()` reader. `normalized_membership_request_method_from_legacy` and `legacy_membership_request_method_from_normalized` convert between the legacy method and the normalized method. Values keep their meaning across the conversion.

`NormalizedGroupAction` variants are `Create { data }`, `Add { participants, reason, is_lid_addressing_mode }`, `Delete { reason, group_datas }`, `Remove { participants, reason, is_lid_addressing_mode }`, `Promote { participants }`, `Demote { participants }`, `LinkedGroupPromote { participants, jid }`, `LinkedGroupDemote { participants, jid }`, `Modify { participants }`, `Subject { subject, owner, owner_pn, owner_username, subject_time }`, `DescriptionAdded { id, description, timestamp }`, `DescriptionRemoved { id }`, `Suspend { value }`, `Restrict { value, threshold }`, `Announce { value }`, `NoFrequentlyForwarded { value }`, `Invite { code }`, `Ephemeral { duration, trigger, initiated_by_me }`, `RevokeInvite { participants }`, `GrowthLocked { expiration, lock_type }`, `GrowthUnlocked`, `Link { data }`, `Unlink { data }`, `MembershipApprovalMode { value, triggered }`, `MembershipApprovalRequest { request_method, parent_group_id }`, `AllowAdminReports { value, should_skip_generation, author, triggered }`, `AdminReportReceived { should_skip_generation, timestamp }`, `CreatedMembershipRequests { request_method, parent_group_id, requests, skip_generation }`, `RevokedMembershipRequests { requests }`, `AllowNonAdminSubgroupCreation { value }`, `CreatedSubgroupSuggestion { data }`, `RevokedSubgroupSuggestions { data }`, `SubgroupSuggestionsOwnerChanged { data }`, `MemberAddMode { mode }`, `GeneralChatAutoAddDisabled` and `GroupSafetyCheck { value }`. Payload types are in sections 19.8 to 19.11. `DeletedGroup` holds `id` and `subject`. `RevokedInviteParticipant` holds `id` and `expiration` i64. `RequestedUser` holds `wid`, `username` option and `phone_number` option.

`normalized_action_type(a)` returns the type option for a variant. A `Link` or `Unlink` whose data kind is absent returns absent. Each other variant returns its type.

### 19.8 Normalized action parse

`parse_group_action(node, ctx, facts)` returns an option of the normalized action and fails with `GroupActionParseError`. A `missing_participant_identification` node returns absent with success. Participant lists use the strict helper in section 19.9. Tags `is_capi_hosted_group` and `limit_sharing_enabled`, and every unknown tag, fail with `Parse(UnknownAction(tag))`. The legacy toggles for those tags have no normalized action.

Strict text reads fail with `Parse(Field(name))` when the attribute is absent. Strict integer reads fail with `Parse(Field(name))` for `NotInteger` and `Parse(NumericRange(name))` for `OutsideExactRange`. Maybe reads apply the same failures only when the attribute is present. JID reads in this section use the qualified helpers from section 19.2. A present bad JID fails with `Field` on that attribute. Time reads use `parse_js_time`. Content reads fail with `Field(name)` unless the content is bytes of any length or a non empty string, and a bytes value that is not valid UTF-8 also fails in the candidate. The oracle lossy form is out as in section 19.5.

Rules by tag follow. `create` delegates to section 19.9 and wraps errors as `Create`. `add` reads participants, then the reason. The reason string `default_sub_group_admin_add` gives `DefaultSubgroupAdminAdd`. Any other string reads through the wire parse, and a result of `DefaultSubgroupAdminAdd` from that parse gives absent. So the plain wire spelling `default_subgroup_admin_add` gives absent. Unknown strings give absent. `delete` reads the reason through the delete reason parse, unknown gives absent. Its group data is one entry with the facts group JID and an empty subject. `remove` reads participants and the reason through the remove reason parse. `promote`, `demote` and `modify` read participants. `linked_group_promote` and `linked_group_demote` read participants first, then `jid` through `qualified_group_jid` as a maybe read.

`subject` requires the `subject` attribute. `s_o` and `s_o_pn` read through `qualified_user_jid` as maybe reads. `s_o_username` is a maybe string read with no username gate. `s_t` is a maybe time read.

`description` requires `id`. A `delete` child gives `DescriptionRemoved`. Else a `body` child reads through the strict content rule and gives `DescriptionAdded` with the facts timestamp. No body child gives `DescriptionAdded` with absent description.

`suspended` and `unsuspended` give `Suspend` true and false. `locked` gives `Restrict` true with a maybe `threshold` string. `unlocked` gives `Restrict` false with absent threshold. `announcement` and `not_announcement` give `Announce` true and false. `no_frequently_forwarded` and `frequently_forwarded_ok` give `NoFrequentlyForwarded` true and false. `invite` requires `code`.

`ephemeral` with that exact tag requires `expiration` as a strict integer. `trigger` is a maybe integer. `initiated_by_me` is present and equals the author test against `me_account_jids`, false when there is no author. The alias tag `not_ephemeral` gives duration 0, absent trigger and absent initiated flag. Attributes on the alias do not read.

`revoke` fails with `Parse(Field("children"))` when the content is bytes or string. Each `participant` child requires `jid` through `qualified_user_jid` and `expiration` as a strict integer. `growth_unlocked` is a unit variant. `growth_locked` requires `expiration` strict integer and `type` strict string.

`link` and `unlink` delegate to section 19.10. A null result with absent kind gives absent action with success. Errors from those parses wrap as `Parse`.

`membership_approval_mode` requires a `group_join` child, then its `state` string. The value is true only for `on`. `triggered` is a maybe string on the action node.

The request method helper reads `request_method` as a strict string. A prototype key from the list in section 19.10 gives `UnsupportedActionType("request_method")`. Any other value reads through the legacy wire parse with unknown giving `InviteLink`, then converts to the normalized method. In `membership_approval_request` the parent JID reads before that helper error applies. A bad parent therefore fails first.

`allow_admin_reports` and `not_allow_admin_reports` give `AllowAdminReports` with the value, `should_skip_generation` false, the facts author, and a maybe `triggered` string. `reports` gives `AdminReportReceived` with `should_skip_generation` true and the facts timestamp.

`created_membership_requests` reads the request method helper, then `parent_group_jid` through `qualified_group_jid` as a maybe read. When the content is nodes, each `requested_user` child requires `jid` through `qualified_user_jid`. Its `username` reads only when `username_displayed` is true. Its `phone_number` reads through `qualified_user_jid` as a maybe read. For any other content the requests list is one fallback user from the facts author. No author gives `MissingRequestFallbackAuthor`. The helper error for a prototype method applies after the parent and request reads. `skip_generation` is true only when `suppress_sys_msg` equals `true`.

`revoked_membership_requests` fails with `Parse(Field("children"))` on bytes or string content. Each `participant` child requires `jid` through `qualified_user_jid`. The result lists those JIDs.

`allow_non_admin_sub_group_creation` and its negation give `AllowNonAdminSubgroupCreation` true and false. The three suggestion tags delegate to section 19.11 and wrap errors as `Suggestion`. `member_add_mode` reads strict content under the field name `member_add_mode`, then the wire parse with unknown giving absent mode. `auto_add_disabled` gives `GeneralChatAutoAddDisabled`. `group_safety_check` gives `GroupSafetyCheck` true.

When the envelope parse in section 19.6 meets an action error, it maps `Parse` errors through unchanged, maps `Create` and `Suggestion` field errors to `Field`, maps their numeric range errors to `NumericRange`, and wraps every other action error in `Action`.

### 19.9 Create parse and strict participants

`CreateParticipant` holds `id`, `display_name` option, `role`, `is_super_admin` bool, `is_admin` bool, `lid` option, `phone_number` option, `username` option, `join_time` option i64 and `group_history_sent_state` option. `create_participant_history_code(p)` returns the code from section 19.4 for the history state.

`parse_create_participants(node, ctx)` fails with `CreateParseError`. Bytes or string content on the node gives `Field("children")`. Each direct `participant` child reads in this order. The `type` attribute reads through the role wire parse. Present and unknown gives `Field("type")`. Absent gives `Participant`. `lid` reads through `qualified_lid_jid` as a maybe read. `phone_number` reads through `qualified_phone_jid` as a maybe read. `display_name` is a maybe string. `jid` requires `qualified_user_jid`. `username` is a maybe string from the `username` attribute only. `join_time` is a maybe time read. The history state reads through its wire parse with unknown giving absent.

`CreateDisappearingTrigger` wires are `chat_settings`, `account_settings`, `bulk_change` and `unknown_groups`. `GroupCreateReason` wires are `invite`, `linked_group_join`, `auto_add`, `default_subgroup_admin_add`, `default_sub_group_promote`, `invite_auto_add` and `general_chat_auto_add`. `group_create_reason_normalized_value(r)` returns the wire string. Each type has a `from_wire` option helper.

`CreateDescription` holds `content` and `id`. `CreateEphemerality` holds `duration` i64, `trigger` option and `initiated_by_me` bool. `CreatedGroupInfo` holds `subject`, `restrict`, `announce`, `no_frequently_forwarded`, `ephemerality` option, `owner` option, `creator_pn` option, `creator_country_code` option, `creator_username` option, `creation` i64, `participants`, `description` option, `subject_owner` option, `subject_owner_pn` option, `subject_owner_username` option, `subject_time` option, `support`, `is_parent_group`, `is_parent_group_closed`, `parent_group` option, `default_subgroup`, `general_subgroup`, `size` option, `membership_approval_mode`, `allow_non_admin_subgroup_creation`, `general_chat_auto_add_disabled`, `hidden_subgroup`, `group_safety_check`, `group_adder` option, `has_capi`, `limit_sharing_enabled`, `member_link_mode` option, `member_add_mode` option and `member_share_history_mode` option. `NormalizedGroupCreate` holds `is_new_group`, `reason` option, `context_group_id` option and `group_info`.

`parse_group_create(node, ctx, envelope_author)` fails with `CreateParseError`. A tag that does not dispatch to `create` gives `Field("create")`. A missing `group` child gives `Field("group")`. Reads then run in the oracle order, which fixes which field fails first. Participants read from the group node through the strict helper. Description reads when a `description` child holds a `body` child with content. The content reads before the description `id`, which is required then. Ephemerality first validates `creator` on the group through `qualified_user_jid` as a maybe read, even with no `ephemeral` child. With an `ephemeral` child, `expiration` is a required integer. The trigger string `1`, `2` or `3` maps to chat, account or bulk. Any other value gives `UnknownGroups` when the group is not new, and absent when it is new. New means the action `type` attribute equals `new`. The initiated flag tests the creator against the account list, false when absent. A `linked_parent` child reads its `jid` through `qualified_group_jid` as a maybe read.

Group fields then read in order. `subject` is required. `locked`, `announcement` and `no_frequently_forwarded` children set bools by presence. `creator` and `creator_pn` read through `qualified_user_jid`. `creator_country_code` reads only when `username_displayed` is true, through the country pairs. `creator_username` reads only when `username_displayed` is true. `creation` is a required time read. `s_o` and `s_o_pn` read through `qualified_user_jid`. `s_o_username` reads only when displayed. `s_t` is a maybe time. `support` and `parent` children set bools by presence. The parent child sets the closed flag when its `default_membership_approval_mode` equals `request_required`. `default_sub_group` and `general_chat` children set bools. `size` is a maybe integer. Membership approval is true when a `membership_approval_mode` child holds a `group_join` child with `state` equal to `on`. `allow_non_admin_sub_group_creation` and `hidden_group` and `group_safety_check` and `capi` children on the group set bools. `auto_add_disabled` on the action node, not the group node, sets that flag. `group_adder` is the envelope author as given. `limit_sharing_enabled` is true only when `opus_enabled` is false and the group holds that child.

The three mode children on the group read strict content, then their wire parses with unknown giving absent. The tags are `member_link_mode`, `member_add_mode` and `member_share_group_history_mode`. A present child with bad content fails with that tag name as the field.

Last, the reason reads from the action `reason` attribute. The string `default_sub_group_admin_add` gives `DefaultSubgroupAdminAdd`. Any other string reads through the wire parse, and a result of that variant gives absent. Unknown gives absent. `context_group_jid` on the action reads through `qualified_group_jid` as a maybe read.

### 19.10 Link and unlink decisions

Prototype keys are `constructor`, `__defineGetter__`, `__defineSetter__`, `hasOwnProperty`, `__lookupGetter__`, `__lookupSetter__`, `isPrototypeOf`, `propertyIsEnumerable`, `toLocaleString`, `toString`, `valueOf` and `__proto__`.

`GroupLinkKind` wires are `sub_group_link`, `parent_group_link` and `sibling_group_link`. `LinkedGroup` holds `jid`, `subject`, `subject_time` i64 and `hidden_subgroup` option bool. `NormalizedLink` holds `kind` option and `groups`.

`parse_link(node)` fails with `GroupParseError`. A tag that does not dispatch to `link` gives `UnknownAction(tag)`. The `link_type` attribute is required, else `Field("link_type")`. The kind decision runs next. A prototype key gives `UnsupportedActionType("link_type")` after payload reads. The strings `parent_group`, `sub_group` and `sibling_group` give the matching kind. Any other string gives a null result. A null result returns kind absent and no groups at once, before payload reads. For a decision that is not null, a node with non nodes content gives `Field("children")`, after the null return. Each `group` child then requires `jid` through `qualified_group_jid`, `subject` as a string, and `s_t` as a strict JS integer. A `parent_group` kind gives absent hidden flag. Each other decided kind reads a `hidden_group` child on the group child as a present bool flag, Some true or false. A prototype kind reads payload the same way, then fails with the unsupported error.

`GroupUnlinkKind` wires are `sub_group_unlink`, `parent_group_unlink`, `sibling_group_unlink`, `delete_parent_group_unlink`, `integrity_parent_group_unlink` and `integrity_sub_group_unlink`. `UnlinkedGroup` holds `jid`, `subject` and `subject_time` i64. `NormalizedUnlink` holds `kind` option and `groups`.

`parse_unlink(node)` fails with `GroupParseError`. It does not check the tag. `unlink_type` is required first, else `Field("unlink_type")`. The optional `unlink_reason` reads next. A node with non nodes content gives `Field("children")`. Each `group` child requires `jid` through `qualified_group_jid`, `subject`, and `s_t` as a strict JS integer. Only after payload reads does the decision apply. The reason counts only when it equals `delete_parent` or `integrity_delete_parent`. Kind `parent_group` gives `parent_group_unlink`, or with those reasons `delete_parent_group_unlink` and `integrity_parent_group_unlink`. Kind `sibling_group` gives `sibling_group_unlink` for every reason. Kind `sub_group` gives `sub_group_unlink`, or with those reasons `delete_parent_group_unlink` and `integrity_sub_group_unlink`. A prototype key gives `UnsupportedActionType("unlink_type")`. Any other kind gives a null result with absent kind and no groups, discarding the payload reads.

Payload errors therefore come before a null result or a prototype error in `parse_unlink`. In `parse_link` a plain unknown kind returns null before payload reads, and a prototype error comes after payload reads.

### 19.11 Suggestions

`CreatedSubgroupSuggestion` holds `parent_group_id`, `id`, `owner`, `subject`, `description` option, `creation` i64, `is_existing_group` bool and `participant_count` option i64. `RevokedSuggestionReason` wires are `approved`, `rejected` and `cancelled`. `RevokedSubgroupSuggestion` holds `id`, `owner` and `reason` option. `RevokedSubgroupSuggestions` holds `parent_group_id` and `suggestions`. `SubgroupSuggestionsOwnerChanged` holds `parent_group_id`, `suggestions`, `old_owner` and `new_owner`.

Each parse takes the node and a parent group JID. The parent argument reads through `qualified_group_jid` on its rendered form. A failure gives `Field("from")`. Tag checks run before the parent read.

`parse_created_suggestion(node, parent_group_id)` fails with `SuggestionParseError`. A tag that does not dispatch to `created_sub_group_suggestion` gives `Field("created_sub_group_suggestion")`. A `sub_group_suggestion` child is required. Its `jid` reads through `qualified_group_jid`. Its `creator` reads through `qualified_user_jid`. Its `creation` attribute is a required time read. A `subject` child is required and reads through the strict content rule. A `description` child with a `body` child that has content gives the description through that rule. Else absent. An `is_existing_group` child with content gives true only when the content equals `true`. A `participant_count` child with content gives a strict JS integer read of its content. A child with no content gives absent for these optionals.

`parse_revoked_suggestions(node, parent_group_id)` fails with `Field("revoked_sub_group_suggestions")` on a wrong tag. Bytes or string content on the node gives `Field("children")`. Each `sub_group_suggestion` child requires `jid` through `qualified_group_jid` and `creator` through `qualified_user_jid`. A `reason` attribute that is a prototype key gives `InheritedReason(value)`. Any other reason reads through the wire parse with unknown giving absent.

`parse_suggestions_change_number(node, parent_group_id, envelope_author)` fails with `Field("change_number")` on a wrong tag. Bytes or string content gives `Field("children")`. Suggestion JIDs read from `sub_group_suggestion` children through `qualified_group_jid`, in order, with the first failure winning. The old owner is the envelope author read through `qualified_user_jid` on its rendered form. Absent author or a bad read gives `Field("participant")`. The new owner is the node `jid` through `qualified_user_jid`.

### 19.12 Legacy projection with context

`parse_group_notification_with_context(node, ctx)` fails with `GroupParseError`. It runs the envelope parse from section 19.6, keeps each kept action paired with its source child, and maps each normalized action to the legacy variant. The result fields come from the normalized notification. `notification_id` is present with the external id. `timestamp` converts the i64 timestamp to u64. A negative value gives `NumericRange("t")` after action mapping, so a mapping error on an action comes first.

Mapping rules follow. `Create` requires the source tag to dispatch to `create`, else `UnknownAction(source tag)`, and keeps the source node as raw. Participant lists convert each strict participant to a legacy participant with the role present. A `join_time` that does not fit u64 gives `NumericRange("join_time")`. Requested users convert with absent role, lid, display name, join time and history state. `Add`, `Remove` and `Delete` reasons convert to their wire strings, absent stays absent. `Subject` converts `subject_time` to u64, else `NumericRange("s_t")`. `DescriptionAdded` and `DescriptionRemoved` give the legacy description form. `Suspend`, `Restrict`, `Announce` and `NoFrequentlyForwarded` map by their bool value to the paired legacy variants. `Ephemeral` converts duration and trigger to u32, else `NumericRange("expiration")` or `NumericRange("trigger")`. `RevokeInvite` gives the unit legacy variant and drops its participants. `GrowthLocked` converts expiration to u32, else `NumericRange("expiration")`. `Link` requires the source tag and a `link_type` attribute, else `Field("link_type")`, and keeps raw. `Unlink` requires the source tag and `unlink_type`, else `Field("unlink_type")`, reads the optional reason from the source, and keeps raw. `MembershipApprovalMode` drops the trigger. `MembershipApprovalRequest` and `CreatedMembershipRequests` convert the normalized method back to the legacy method. `AllowAdminReports` maps by value. `AdminReportReceived` gives `Reports`. `RevokedMembershipRequests` gives its JID list as participants. `AllowNonAdminSubgroupCreation` maps by value. The suggestion variants require their source tags and keep raw, except owner changed, which gives `ChangeNumber` with the new owner present and the suggestion JID list. `MemberAddMode` gives the wire string of its mode. An absent mode gives `UnsupportedActionType("member_add_mode")`. `GeneralChatAutoAddDisabled` gives `AutoAddDisabled`. `GroupSafetyCheck` true gives the legacy variant. False gives `UnsupportedActionType("group_safety_check=false")`. No normalized parse produces false.

### 19.13 Candidate API additions

All in namespace `parcel8_iq_stanza`.

- `JsIntegerError` with `code()`. `qualified_user_jid`, `qualified_phone_jid`, `qualified_lid_jid`, `qualified_group_jid`, `parse_js_integer`, `parse_js_time`.
- `GroupParseError`, `GroupActionParseError`, `CreateParseError` and `SuggestionParseError`, each with `code()`, `message()` and `debug()`.
- `GroupParseContext` with `group_parse_context_new`, `group_parse_context_with_history_after_join`, `group_parse_context_with_me_account`, `group_parse_context_with_country_code`, `group_context_is_me`, `group_context_country_code`. `GroupActionFacts`. `group_prototype_key`.
- `MembershipRequestMethod` with `wire()`, `membership_request_method_from_wire`, `membership_request_method_default`. `GroupParticipantRole` with `wire()`, `group_participant_role_from_wire`, `group_participant_role_default`, `group_participant_role_is_admin`, `group_participant_role_is_super_admin`. `GroupHistorySentState` with `wire()`, `group_history_sent_state_from_wire`, `group_history_sent_state_code`.
- `GroupParticipantInfo` with `group_participant_info_is_admin`, `group_participant_info_is_super_admin`. `GroupNotification` with `parse_group_notification`, `parse_groups_dirty`. `GroupNotificationAction` with `group_notification_action_tag`.
- `GroupNotificationDiagnostic`, `NormalizedGroupNotification` with `parse_normalized_group_notification` and `parse_normalized_group_notification_indexed`, which also returns the source child index of each kept action.
- `NormalizedGroupActionType` with `wire()` and `normalized_group_action_type_from_wire`. `GroupAddReason`, `GroupRemoveReason` and `GroupDeleteReason`, each with `wire()` and a snake form `from_wire` helper. `NormalizedMembershipRequestMethod` with `wire()`, `normalized_membership_request_method_from_wire`, `normalized_membership_request_method_from_legacy`, `legacy_membership_request_method_from_normalized`.
- `DeletedGroup`, `RevokedInviteParticipant`, `RequestedUser`, `NormalizedGroupAction` with `normalized_action_type`. `parse_group_action`.
- `CreateDisappearingTrigger` and `GroupCreateReason`, each with `wire()` and a snake form `from_wire` helper. `group_create_reason_normalized_value`. `CreateParticipant` with `create_participant_history_code`. `parse_create_participants`. `CreateDescription`, `CreateEphemerality`, `CreatedGroupInfo`, `NormalizedGroupCreate` with `parse_group_create`.
- `GroupLinkKind` with `wire()` and `group_link_kind_from_wire`. `LinkedGroup`, `NormalizedLink` with `parse_link`. `GroupUnlinkKind` with `wire()` and `group_unlink_kind_from_wire`. `UnlinkedGroup`, `NormalizedUnlink` with `parse_unlink`.
- `CreatedSubgroupSuggestion` with `parse_created_suggestion`. `RevokedSuggestionReason` with `wire()` and `revoked_suggestion_reason_from_wire`. `RevokedSubgroupSuggestion`, `RevokedSubgroupSuggestions` with `parse_revoked_suggestions`. `SubgroupSuggestionsOwnerChanged` with `parse_suggestions_change_number`.
- `parse_group_notification_with_context`.

## 20. Device notifications slice 5a

This section is slice 5a. It covers `stanza/devices.rs`. Business notifications are slice 5b and stay in the remaining list in `coverage.md`. Receipt pure helpers were slice 3 in section 17. Receipt dispatch in the client stays out. Nothing in this section needs randomness, a clock, or a network call. One operation is read per notification. The priority order is remove, then add, then update.

### 20.1 Errors

`DeviceNotificationError` has variants `Structure(IqParseError)`, `UnexpectedTag { expected, actual }`, `MissingKeyIndexTimestamp`, `KeyIndexTimestampOverflow(u64)`, `MissingDeviceJid`, `KeyIndexOverflow(u64)`, `DeviceIdMismatch { jid, lid }`, `UnknownOperation(str)`, `MissingRemoveTimestamp`, `WrongType`, `MissingFrom`, `TimestampOverflow(u64)` and `MissingOperation`. Codes are the variant names. Messages are the inner message for `Structure`, `expected <{expected}>, got <{actual}>` for `UnexpectedTag`, `key-index-list missing required 'ts' attribute`, `key-index-list 'ts' value {value} exceeds i64::MAX`, `device missing required 'jid' attribute`, `device 'key-index' value {value} exceeds u32::MAX`, `device id mismatch between jid ({jid}) and lid ({lid}) attributes`, `unknown device operation: {tag}`, `timestamp is required to handle device remove notification`, `expected type='devices'`, `notification missing required 'from' attribute`, `notification timestamp {value} exceeds i64::MAX`, and `device notification missing required operation (add/remove/update)`. Debug is the derived form. `Structure` holds the inner debug text. `UnexpectedTag` and `DeviceIdMismatch` hold the named fields. Tuple variants hold the number or the quoted string.

### 20.2 Types

`DeviceNotificationType` wires are `add`, `remove` and `update`. There is no default variant. `device_notification_type_from_wire(s)` returns an option. `wire()` returns the wire string.

`KeyIndexInfo` holds `timestamp` i64 and `signed_bytes` option of bytes. `DeviceElement` holds `jid`, `key_index` option of u32 and `lid` option of JID. `device_id()` on a device element returns the JID device part as u32.

`DeviceOperation` holds `operation_type`, `contact_hash` option of string, `devices` list and `key_index` option of `KeyIndexInfo`. `device_operation_device_ids(op)` returns the device id of each device in order.

`DeviceNotification` holds `from`, `lid_user` option of JID, `stanza_id` string, `timestamp` i64 and `operation`. `device_notification_user(n)` returns the user part of `from`. `LidPnMapping` holds `lid` and `pn` strings. `device_notification_lid_pn_mapping(n)` returns the mapping as an option.

### 20.3 Key index list parse and build

`parse_key_index_info(node)` fails with `DeviceNotificationError`. A tag other than `key-index-list` gives `UnexpectedTag`. The `ts` attribute reads through `optional_u64`. Absent or unreadable gives `MissingKeyIndexTimestamp`. A value above the i64 range gives `KeyIndexTimestampOverflow`. `signed_bytes` is present only for non-empty bytes content. Empty bytes, string content, nodes content and no content all give absent.

`key_index_info_to_node(info)` writes tag `key-index-list` with attr `ts` set to the decimal timestamp. Present signed bytes become bytes content, even when the byte list is empty. Absent signed bytes give no content.

### 20.4 Device element parse and build

`parse_device_element(node)` fails with `DeviceNotificationError`. A tag other than `device` gives `UnexpectedTag`. `jid` reads through `optional_jid`. Absent or unreadable gives `MissingDeviceJid`. `key_index` reads `key-index` through `optional_u64`. Absent or unreadable gives absent. A value above the u32 range gives `KeyIndexOverflow`. `lid` reads through `optional_jid`, so a bad value gives absent. When both JIDs are present, a device mismatch gives `DeviceIdMismatch` with the two device parts. The key index read runs before the mismatch check.

`device_element_to_node(e)` writes tag `device` with attrs in the order `jid`, `key-index`, `lid`. The last two attrs appear only when their options are present.

### 20.5 Operation parse

`parse_device_operation(node)` fails with `DeviceNotificationError`. The node tag reads through `DeviceNotificationType`. Any other tag gives `UnknownOperation` with the tag.

Add and remove read in this order. First `key-index-list` is a required child. A missing child gives `Structure` with a missing child error. The child then parses through section 20.3. For remove, a zero timestamp gives `MissingRemoveTimestamp`. Then `device` is a required child. A missing child gives `Structure`. The child then parses through section 20.4. The result holds one device, no contact hash, and the key index info.

Update reads `hash` as a required attribute. A missing attr gives `Structure` with a missing attribute error. The result holds the hash, no devices, and no key index info.

### 20.6 Notification parse and mapping

`parse_device_notification(node)` fails with `DeviceNotificationError`. Reads run in this order. A tag other than `notification` gives `UnexpectedTag`. A `type` attr other than `devices`, absent included, gives `WrongType`. `from` reads through `optional_jid`. Absent or unreadable gives `MissingFrom`. `lid_user` reads the `lid` attr through `optional_jid`, so a bad value gives absent. `stanza_id` is the `id` attr, or empty string when absent. `timestamp` reads `t` through `optional_u64`. Absent or unreadable gives 0. A value above the i64 range gives `TimestampOverflow`.

The operation child is the first `remove` child when one is present. Else it is the first `add` child when one is present. Else it is the first `update` child when one is present. Else the parse gives `MissingOperation`. The chosen child parses through section 20.5. An error in that child fails the whole parse. The parser does not fall through to a later operation.

`device_notification_lid_pn_mapping(n)` returns a mapping only when `lid_user` is present, `from` is not a LID JID, and `lid_user` is a LID JID. LID here means server exactly `Lid`. The hosted LID server does not count. The mapping holds the `lid_user` user part and the `from` user part.

### 20.7 Candidate API additions

All in namespace `parcel8_iq_stanza`.

- `DeviceNotificationError` with `code()`, `message()` and `debug()`.
- `DeviceNotificationType` with `wire()` and `debug()`. `device_notification_type_from_wire`.
- `KeyIndexInfo` with `parse_key_index_info` and `key_index_info_to_node`. `DeviceElement` with `device_id()`, `parse_device_element` and `device_element_to_node`.
- `DeviceOperation` with `parse_device_operation` and `device_operation_device_ids`.
- `DeviceNotification` with `parse_device_notification`, `device_notification_user` and `device_notification_lid_pn_mapping`. `LidPnMapping`.

## 21. Business notifications slice 5b

This section is slice 5b. It covers `stanza/business.rs`. Device notifications are slice 5a in section 20. Receipt pure helpers were slice 3 in section 17. Receipt dispatch in the client stays out. Nothing in this section needs randomness, a clock, or a network call. One content branch is read per notification. The branch order is remove, then verified_name, then profile, then product_catalog, then subscriptions. A branch that gives no result falls through to the next branch. Only the profile branch always gives a result.

### 21.1 Errors

`BusinessNotificationError` has variants `UnexpectedTag(str)`, `UnexpectedType`, `MissingFrom` and `TimestampOutOfRange(u64)`. Codes are the variant names. Messages are `expected <notification>, got <{tag}>`, `expected type='business'`, `notification missing required 'from' attribute` and `notification timestamp {value} exceeds i64::MAX`. Debug is the derived form. The tuple variants hold the quoted string or the number.

### 21.2 Types

`BusinessNotificationType` wires are `remove_jid`, `remove_hash`, `verified_name_jid`, `verified_name_hash`, `profile`, `profile_hash`, `product`, `collection`, `subscriptions` and `unknown`. The default variant is `Unknown`. `business_notification_type_from_wire(s)` returns an option. An unknown string gives absent. The oracle `try_from` conversion fails on unknown strings in the same way. `wire()` returns the wire string for every variant. `business_notification_type_default()` is `Unknown`.

`VerifiedLevel` wires are `unknown`, `low` and `high`. Any other string, empty string included, is kept in `Other(s)`. `verified_level_from_wire(s)` always succeeds and gives that result. `wire()` returns the canonical wire for the named variants and the payload for `Other`.

`VerifiedName` holds `name` option, `serial` option, `issuer` option, `verified_level` option and `certificate` option of bytes.

`BusinessSubscription` holds `id`, `status`, `expiration_date` option i64 and `creation_time` option i64.

`BusinessNotification` holds `from`, `stanza_id`, `timestamp` i64, `notification_type`, `jid` option, `hash` option, `verified_name` option, `product_ids` list, `collection_ids` list and `subscriptions` list. `business_notification_is_removed(n)` is true for `RemoveJid` and `RemoveHash`. `business_notification_is_verified_name_update(n)` is true for `VerifiedNameJid` and `VerifiedNameHash`. `business_notification_is_profile_update(n)` is true for `Profile` and `ProfileHash`.

### 21.3 Verified name parse

`parse_verified_name(node)` always succeeds and reads any tag the same way.

- `name` is the `name` attribute when present. Else it is the content of the first `name` child when that content is String. Bytes content, nodes content and no content give absent. A later `name` child does not rescue a first child with other content.
- `serial` and `issuer` are optional string attributes.
- `verified_level` is the `verified_level` attribute through the VerifiedLevel parse when present. Absent gives absent.
- `certificate` is the node bytes content when present, empty bytes included. Any other content gives absent.

Certificate fill then reads the certificate bytes through section 21.4. Present fields win. The fill only replaces absent fields. The certificate bytes stay on the result as read here, decoded or not.

### 21.4 Certificate protobuf fill

The certificate bytes are a `VerifiedNameCertificate` protobuf. Field 1 is `bytes details`. Fields 2 and 3 are signature bytes with no reads. The details bytes are a `Details` protobuf. Field 1 is `serial` as uint64. Field 2 is `issuer` as string. Field 4 is `verifiedName` as string. Field 8 holds repeated `LocalizedName` messages with string fields 1, 2 and 3. Field 10 is `issueTime` as uint64.

`decode_verified_name_certificate(bytes)` returns a `CertDetails` record as an option. `CertDetails` holds `serial` option u64, `issuer` option and `verified_name` option. An absent details field gives absent. Any decode failure in the certificate or in the details gives absent. Decode rules match the oracle prost decoder.

- A field must match its declared wire type. A known field number with any other wire type fails the whole decode. The known numbers are 1, 2 and 3 in the certificate and 1, 2, 4, 8 and 10 in the details. In a `LocalizedName` entry the known numbers are 1, 2 and 3, all length-delimited strings.
- Unknown field numbers skip by wire type. Varint, 32-bit and 64-bit fields skip their values. Length-delimited fields skip their bytes. A start-group field skips to its matching end-group, nested groups included. A lone end-group fails the decode.
- Field number 0 fails the decode. Wire types 6 and 7 fail the decode.
- Varints hold at most 10 bytes and must fit u64. A truncated varint, a truncated length and a length past the input end all fail the decode.
- String values must be valid UTF-8. Bad UTF-8 in `issuer`, `verifiedName` or in a `LocalizedName` string field fails the whole details decode.
- Each `LocalizedName` entry must decode by these rules. Its values are not read.
- Repeated scalar fields keep the last value. That rule covers the certificate details field and the details serial, issuer and verifiedName fields.
- `issueTime` decodes as a varint and is not kept.

Fill rule. When the certificate decodes to details, `name` takes the details verified name only when the name from section 21.3 is absent. `serial` takes the decimal details serial only when the serial attribute is absent. `issuer` takes the details issuer only when the issuer attribute is absent.

### 21.5 Notification parse

`parse_business_notification(node)` fails with `BusinessNotificationError`. Reads run in this order.

1. A tag other than `notification` gives `UnexpectedTag` with the tag.
2. A `type` attr other than `business`, absent included, gives `UnexpectedType`.
3. `from` reads through `optional_jid`. Absent or unreadable gives `MissingFrom`.
4. `stanza_id` is the `id` attr, or empty string when absent.
5. `timestamp` reads `t` through `optional_u64`. Absent or unreadable gives 0. A parsed value above the i64 range gives `TimestampOutOfRange` with the value. Text above the u64 range reads as unreadable and gives 0.

Child reads come from nodes content. Any other content has no children and every branch below falls through.

Remove. The first `remove` child reads. A readable `jid` attr gives `RemoveJid` with that JID. Else a present `hash` attr gives `RemoveHash` with the hash. Else the branch falls through. A bad `jid` value counts as absent here, so a bad jid with a hash gives `RemoveHash`.

Verified name. The first `verified_name` child parses through section 21.3. A readable `jid` attr on that child gives `VerifiedNameJid` with the JID and the parsed name. Else a present `hash` attr gives `VerifiedNameHash` with the hash and the parsed name. Else the branch falls through and the parsed name is dropped.

Profile. The first `profile` child always gives a result. A present `hash` attr gives `ProfileHash` with the hash. Else it gives `Profile` with no hash.

Product catalog. The first `product_catalog` child reads when its content is nodes. Each direct child reads in order. A `product` child whose first `id` child holds string content adds that string to the product list. Empty string content adds an empty string. Any other `id` content adds nothing. A `collection` child with an `id` attr adds that string to the collection list. Other tags add nothing. A non-empty product list gives `Product` with the product list and no collections. Else a non-empty collection list gives `Collection` with the collection list. Else the branch falls through.

Subscriptions. The first `subscriptions` child reads when its content is nodes. Each direct `subscription` child with both an `id` attr and a `status` attr adds one entry. A child missing either attr adds nothing. `expiration_date` reads `subscription_end_time` through `optional_u64` and keeps it only when it fits i64. `creation_time` reads `subscription_creation_time` the same way. Bad and overflowing values give absent and keep the entry. A non-empty list gives `Subscriptions` with the list. Else the branch falls through.

No branch gives `Unknown` with every other field absent or empty.

### 21.6 Candidate API additions

All in namespace `parcel8_iq_stanza`.

- `BusinessNotificationError` with `code()`, `message()` and `debug()`.
- `BusinessNotificationType` with `wire()` and `debug()`. `business_notification_type_from_wire`. `business_notification_type_default()`.
- `VerifiedLevel` with `wire()` and `debug()`. `verified_level_from_wire`.
- `VerifiedName` with `parse_verified_name`. `CertDetails` with `decode_verified_name_certificate`.
- `BusinessSubscription`.
- `BusinessNotification` with `parse_business_notification`, `business_notification_is_removed`, `business_notification_is_verified_name_update` and `business_notification_is_profile_update`.

## 22. Privacy settings, blocklist and contacts slice 6

This section is slice 6. It covers `iq/privacy.rs`, `iq/blocklist.rs` and `iq/contacts.rs`. Prekeys IQ and usync stay out. They are the next slice in `coverage.md`. Client dispatch and cache side effects stay out. Only parse and build forms are pinned. Nothing in this section needs randomness, a clock or a network call. Candidate constructors take the timeout, the hash and the picture bytes as arguments. One asymmetry runs through the section. A bad value in an optional read gives absent, and each parse decides what absent means.

### 22.1 Errors

`ProtocolNodeError` is the error of the derived node parses in section 22.5. It has variants `UnexpectedTag { expected, actual }`, `MissingAttribute { name }`, `AttributeOverflow { name }` and `UnknownWireValue { enum_name, value }`. Codes are the variant names. Messages are `expected <{expected}>, got <{actual}>`, `missing required attribute '{name}'`, `attribute '{name}' value exceeds u32::MAX` and `unknown {enum_name}: {value}`. Debug is the derived struct form for the first three variants. Debug for `UnknownWireValue` is `UnknownWireValue(unknown {enum_name}: {value})`. The oracle error also has a `Binary` variant. No field in this section reads through a required string attribute, so that variant never arises here. The candidate enum has no `Binary` variant.

`PrivacySettingsParseError` has variants `Node(IqParseError)`, `MissingCategoryName` and `MissingCategoryValue`. Codes are the variant names. Messages are the inner message for `Node`, `missing name in category` and `missing value in category`. Debug is `Node({inner debug})` for `Node` and the variant name for the other two.

`BlocklistResponseError` has variants `MissingList`, `Malformed(str)` and `IncompleteList { items, parsed }`. Codes are the variant names. Messages are `blocklist response has no <list> child and no dhash was sent`, `malformed blocklist response: {text}` and `blocklist response has {parsed} parseable entries out of {items} items`. Debug is the derived form. `Malformed` holds the quoted string. `IncompleteList` holds the named counts.

`ProfilePictureError` has variants `Rejection(IqError)`, `Remote { code, text }`, `ServerError`, `NotAllowed`, `MissingPicture` and `MissingId`. Codes are the variant names. Messages are the inner message for `Rejection`, `Profile picture error {code}: {text}`, `Profile picture server error: status 500`, `Profile picture not allowed: status 405`, `Set picture response missing 'picture' child` and `Set picture response missing 'id' attribute`. Debug is `Rejection({inner debug})` for `Rejection`, the struct form with quoted strings for `Remote`, and the variant name for the rest. The `Rejection` value in section 22.7 wraps a server error. Its oracle message and debug text render the text and class through the diagnostic form from section 3. The candidate renders those fields plainly. Checks pin the structured fields for that case.

### 22.2 Wire enums

`PrivacyCategory` wires are `last`, `online`, `profile`, `status`, `groupadd`, `readreceipts`, `calladd`, `messages` and `defense`. Any other string, empty string included, is kept in `Other(s)`. `privacy_category_from_wire(s)` always succeeds and gives that result. `wire()` returns the canonical wire for the named variants and the payload for `Other`. `debug()` is the variant name for the named variants and the tuple form with the quoted payload for `Other`.

`PrivacyValue` wires are `all`, `contacts`, `none`, `contact_blacklist`, `match_last_seen`, `known`, `off` and `on_standard`. Any other string, empty string included, is kept in `Other(s)`. `privacy_value_from_wire(s)` always succeeds. `wire()` and `debug()` follow the category rules.

`DisallowedListAction` wires are `add` and `remove`. The default variant is `Add`. `disallowed_list_action_from_wire(s)` returns an option, absent for unknown strings. `disallowed_list_action_default()` is `Add`. `wire()` and `debug()` return the wire string and the variant name.

`BlocklistAction` wires are `block` and `unblock`. There is no default variant. `blocklist_action_from_wire(s)` returns an option, absent for unknown strings. `wire()` and `debug()` return the wire string and the variant name.

`ProfilePictureType` wires are `preview` and `image`. The variant for `image` is `Full`. There is no default variant. `profile_picture_type_from_wire(s)` returns an option, absent for unknown strings. `wire()` and `debug()` return the wire string and the variant name.

### 22.3 Privacy validation and settings fetch

`privacy_category_is_valid_value(category, value)` is true by this table. `Last`, `Profile`, `Status` and `GroupAdd` accept `All`, `Contacts`, `ContactBlacklist` and `None`. `ReadReceipts` accepts `All` and `None`. `Online` accepts `All` and `MatchLastSeen`. `CallAdd` accepts `All`, `Known` and `Contacts`. `Messages` accepts `All` and `Contacts`. `DefenseMode` accepts `Off` and `OnStandard`. `Other` accepts every value.

`privacy_category_supports_disallowed_list(category)` is true only for `Last`, `Profile`, `Status` and `GroupAdd`.

`PrivacySetting` holds `category` and `value`. `PrivacySettingsResponse` holds `settings` list. `privacy_settings_get(response, category)` returns the first setting with an equal category, or absent. Category equality compares the payload for `Other`. `privacy_settings_get_value(response, category)` returns that setting value, or absent.

`PRIVACY_NAMESPACE` is `privacy`. `PrivacySettingsSpec` holds no fields. `privacy_settings_new()` constructs it. Build is `iq_get(PRIVACY_NAMESPACE, empty PN, Nodes([child]))`. The child has tag `privacy`, no attributes and no content.

`privacy_settings_parse(spec, node)` fails with `PrivacySettingsParseError`. It reads the required `privacy` child of the given node. A missing child gives `Node` with a missing child error for tag `privacy`. It then walks the direct `category` children in order. Other tags are ignored. Each category reads `name` then `value` as optional strings. A missing name gives `MissingCategoryName`. A missing value gives `MissingCategoryValue`. The first bad category fails the whole parse. Name and value map through section 22.2, so unknown strings land in `Other`. A `privacy` child with no category children gives an empty list. That includes empty content, bytes content and string content.

### 22.4 Set privacy and default disappearing mode

`DisallowedListUserEntry` holds `action`, `jid` and `pn_jid` option. `DisallowedListUpdate` holds `dhash` string and `users` list.

`SetPrivacySettingSpec` holds `category`, `value` and `disallowed_list` option. `set_privacy_setting_new(category, value)` has no disallowed list. `set_privacy_setting_with_disallowed_list(category, update)` sets the value to `ContactBlacklist` and holds the update. The oracle checks value validity and disallowed list support with a debug assertion only. A release build keeps an invalid pair. The candidate constructors never check. Both constructors keep any pair they are given.

Build is `iq_set(PRIVACY_NAMESPACE, empty PN, Nodes([privacy child]))`. The category child has tag `category` and attributes `name` then `value` in that order. With no disallowed list the category child has no other attributes and no content, and the privacy child has no attributes. With a disallowed list the category child adds a `dhash` attribute after `value` and holds the user entries as children. Each user child has tag `user` and attributes `action`, `jid`, then `pn_jid` when present, in that order. The category content is a nodes content holding the user list, empty list included. The privacy child then has one attribute `addressing_mode` set to `lid`.

`SetPrivacySettingResponse` holds `dhash` option. `set_privacy_setting_parse(spec, node)` never fails. It reads the first `privacy` child, then its first `category` child, then the `dhash` attribute of that category. Any missing step gives absent.

`SetDefaultDisappearingModeSpec` holds `duration` u32. `set_default_disappearing_mode_new(duration)` constructs it. Build is `iq_set("disappearing_mode", empty PN, Nodes([child]))`. The child has tag `disappearing_mode`, one attribute `duration` set to the decimal value, and no content. `set_default_disappearing_mode_parse(spec, node)` always succeeds and gives true.

### 22.5 Blocklist item and entry forms

The two derived node types in this section share these parse rules. The tag check runs first. A wrong tag gives `UnexpectedTag` with expected `item` and the actual tag. Fields then read in declaration order and the first failure wins. A required JID field reads through `optional_jid`. Absent or unreadable gives `MissingAttribute` with the attribute name. A required enum field reads through the wire parse. Absent gives `MissingAttribute`. An unknown string gives `UnknownWireValue` with the enum name and the value. An optional JID field gives absent for a bad value. An optional u64 field gives absent for a missing, bad or overflowing value. An optional string field gives absent when missing. Builds write attributes in declaration order. An optional attribute appears only when its option is present. Built nodes have no content.

`BLOCKLIST_IQ_NAMESPACE` is `blocklist`.

`BlocklistItemRequest` holds `jid`, `action` and `pn_jid` option, in that order. Constructors are `blocklist_item_request_new(jid, action)` with absent `pn_jid`, `blocklist_item_request_block(jid)`, `blocklist_item_request_unblock(jid)` and `blocklist_item_request_block_with_pn(lid, pn_jid)`. `blocklist_item_request_to_node(request)` builds the item node. `parse_blocklist_item_request(node)` parses it and fails with `ProtocolNodeError`.

`BlocklistEntry` holds `jid`, `timestamp` option u64 and `username` option, in that order. `blocklist_entry_to_node(entry)` builds the item node. `parse_blocklist_entry(node)` parses it and fails with `ProtocolNodeError`.

`BlocklistResponse` holds `entries` list. `blocklist_response_to_node(response)` writes tag `list` with one item child per entry and no attributes. `parse_blocklist_response(node)` reads the first `list` child when one is present, else the given node. It then reads each direct `item` child in order. An entry that fails to parse is skipped. The parse never fails.

`GetBlocklistSpec` holds no fields. `get_blocklist_new()` constructs it. Build is `iq_get(BLOCKLIST_IQ_NAMESPACE, empty PN, Empty)`. `get_blocklist_parse(spec, node)` reads entries by the response rule above and gives the entry list.

`UpdateBlocklistSpec` holds `request`. Constructors are `update_blocklist_new(jid, action)`, `update_blocklist_block(jid)`, `update_blocklist_unblock(jid)` and `update_blocklist_block_with_pn(lid, pn_jid)`. Build is `iq_set(BLOCKLIST_IQ_NAMESPACE, empty PN, Nodes([item node]))` through the request build. `update_blocklist_parse(spec, node)` always succeeds and gives true.

### 22.6 Conditional blocklist fetch

`BLOCKLIST_MAX_ITEMS` is 64000.

`BlocklistMismatch` holds `entries` list and `dhash` option. `GetBlocklistOutcome` is `Match` or `Mismatch(BlocklistMismatch)`.

`GetBlocklistConditionalSpec` holds `dhash` option. `get_blocklist_conditional_new(dhash)` stores the hash only when it is present and non-empty. An empty string gives absent. `get_blocklist_conditional_unconditional()` has absent hash. Build is `iq_get(BLOCKLIST_IQ_NAMESPACE, empty PN, content)`. Content is `Nodes` holding one `item` child with a `dhash` attribute when the spec hash is present. Content is `Empty` when it is absent.

`get_blocklist_conditional_parse(spec, node)` gives an outcome or fails with `BlocklistResponseError`. Reads run in this order.

1. Count the direct `list` children. More than one gives `Malformed` with `multiple <list> children`.
2. One list child. The given node must have exactly one child and it must be that list. Else `Malformed` with `children beside <list>`. A list with bytes content or string content gives `Malformed` with `<list> has text content`. A list child with a tag other than `item` gives `Malformed` with `non-<item> child in <list>`. An `addressing_mode` attribute other than `pn` or `lid` gives `Malformed` with `unknown addressing_mode on <list>`. Unknown attributes are otherwise tolerated. The list `dhash` attribute is kept when present and non-empty. An empty or absent attribute gives absent. The item reads below then run on the list. The result is `Mismatch` with that dhash.
3. No list child and no children. A node with bytes content or string content gives `Malformed` with `text content instead of <list>`. Else a present spec hash gives `Match`. An absent spec hash gives `MissingList`.
4. No list child with children. Any child with a tag other than `item` gives `Malformed` with `unexpected children alongside direct <item> children`. Else the item reads below run on the given node. The result is `Mismatch` with absent dhash.

Item reads walk the `item` children of the chosen parent in order and count them. A count over `BLOCKLIST_MAX_ITEMS` gives `Malformed` with `too many <item> children` at that item, before it is read. An item is kept only when the entry parse succeeds and the timestamp rule holds. The timestamp is present, or there is no `t` attribute. A present `t` value that does not parse as u64 drops the entry. Missing `t` keeps it with absent timestamp. A valid `t`, zero included, keeps it. After the walk, a kept count below the item count gives `IncompleteList` with both counts. Equal counts give the entry list.

### 22.7 Profile picture fetch

`ProfilePicture` holds `id`, `url`, `direct_path` option and `hash` option. `ProfilePictureLookup` is `Found(ProfilePicture)`, `Unchanged`, `NotFound` or `NotAuthorized`. `profile_picture_found(lookup)` returns the picture for `Found` and absent otherwise. `profile_picture_into_found(lookup)` gives the same result. `profile_picture_is_found`, `profile_picture_is_unchanged`, `profile_picture_is_not_found` and `profile_picture_is_not_authorized` test the variant.

`ProfilePictureSpec` holds `jid`, `picture_type`, `tc_token` option of bytes, `existing_id` option, `common_gid` option of JID, `invite` option, `persona_id` option, `is_community` bool and `timeout_secs` option u64. Constructors are `profile_picture_preview(jid)`, `profile_picture_full(jid)`, `profile_picture_new(jid, picture_type)` and `profile_picture_community(jid, picture_type)` with `is_community` true. Every other field starts absent or false. Setters take the spec and give a new spec. They are `profile_picture_with_existing_id(spec, id)`, `profile_picture_with_common_gid(spec, gid)`, `profile_picture_with_invite(spec, invite)`, `profile_picture_with_persona_id(spec, persona_id)`, `profile_picture_with_community(spec, flag)`, `profile_picture_with_tc_token(spec, token)` and `profile_picture_with_timeout(spec, secs)`. The timeout setter takes whole seconds. The oracle timeout is a duration. The candidate value is that duration in whole seconds with the sub-second part dropped, as in section 7.

Build for a community spec ignores the token, the common group, the invite and the persona. It is `iq_get("w:g2", jid, Nodes([pictures child]))`. The pictures child holds one `picture` child. That child has attributes `parent_group_jid` rendered from the spec JID, `type`, `query` set to `url`, in that order, then `id` when an existing id is present. It has no content. The query has no target.

Build for a regular spec is `iq_get("w:profile:picture", empty PN, Nodes([picture child]))` with the spec JID as target. The picture child has attributes `type`, `query` set to `url`, then `id`, `common_gid`, `invite` and `persona_id` when present, in that order. With a token its content is a nodes content holding the `tctoken` node built in section 7. With no token it has no content. A present timeout applies through `iq_with_timeout` in both branches.

`profile_picture_parse(spec, node)` gives a lookup or fails with `ProfilePictureError`. Picture lookup runs first. When the given node has a `pictures` child, the picture node is the first `picture` child inside the first `pictures` child. There is no fallback to a direct `picture` child in that case. Else the picture node is the first `picture` child of the given node. No picture node gives `Unchanged` when the spec has an existing id and `NotFound` otherwise.

An `error` child of the picture node takes the next branch. The first `error` child reads. Its `code` attribute is the code string, or `0` when absent. Code `404` gives `NotFound`. Code `401` or `403` gives `NotAuthorized`. Code `429` fails with `Rejection` wrapping a server error with code 429, text from the `text` attribute or empty string, class from the `type` attribute, and backoff from the `backoff` attribute parsed as a Rust u32. A bad or overflowing backoff gives absent. Any other code fails with `Remote` holding the code string and the `text` attribute, or `unknown error` when absent.

The `status` attribute of the picture node reads next. Value `304` gives `Unchanged`. Value `204` gives `NotFound`. Value `500` fails with `ServerError`. Value `405` fails with `NotAllowed`. Any other value falls through.

The `id` attribute reads next. Absent gives `Unchanged` with an existing id and `NotFound` without one. The `url` attribute reads last with the same rule. Both present give `Found` with `direct_path` and `hash` as options.

### 22.8 Set profile picture

`SetProfilePictureResponse` holds `id`. `SetProfilePictureSpec` holds `target` option of JID and `image_data` option of bytes.

Constructors are `set_profile_picture_new(target, image_data)`, `set_profile_picture_for_own(image_data)`, `set_profile_picture_remove_own()`, `set_profile_picture_for_group(jid, image_data)` and `set_profile_picture_remove_group(jid)`. The `for_own` and `for_group` forms route empty bytes to removal. Non-empty bytes set the picture. The oracle `set_own` and `set_group` constructors panic on empty bytes. The candidate has no panicking constructor. `set_profile_picture_new` keeps the bytes it is given, empty included.

Build is `iq_set("w:profile:picture", empty PN, content)` with the target applied when present. Content is `Nodes` holding one `picture` child when image data is present. That child has attribute `type` set to `image` and the bytes as bytes content. Content is `Empty` when image data is absent. A removal query for a group still carries the target.

`set_profile_picture_parse(spec, node)` fails with `ProfilePictureError`. With image data present it reads the first `picture` child. A missing child gives `MissingPicture`. It then reads the `id` attribute of that child. A missing attribute gives `MissingId`. With no image data it never fails. The id is the `id` attribute of the first `picture` child, or empty string when the child or the attribute is absent.

### 22.9 Candidate API additions

All in namespace `parcel8_iq_stanza`.

- `ProtocolNodeError`, `PrivacySettingsParseError`, `BlocklistResponseError` and `ProfilePictureError`, each with `code()`, `message()` and `debug()`.
- `PrivacyCategory` with `wire()` and `debug()`. `privacy_category_from_wire`.
- `PrivacyValue` with `wire()` and `debug()`. `privacy_value_from_wire`.
- `DisallowedListAction` with `wire()` and `debug()`. `disallowed_list_action_from_wire`. `disallowed_list_action_default()`.
- `BlocklistAction` with `wire()` and `debug()`. `blocklist_action_from_wire`.
- `ProfilePictureType` with `wire()` and `debug()`. `profile_picture_type_from_wire`.
- `privacy_category_is_valid_value`, `privacy_category_supports_disallowed_list`.
- `PrivacySetting`, `PrivacySettingsResponse` with `privacy_settings_get` and `privacy_settings_get_value`.
- `PrivacySettingsSpec`, `privacy_settings_new`, `privacy_settings_build`, `privacy_settings_parse`, constant `PRIVACY_NAMESPACE`.
- `DisallowedListUserEntry`, `DisallowedListUpdate`, `SetPrivacySettingSpec`, `set_privacy_setting_new`, `set_privacy_setting_with_disallowed_list`, `set_privacy_setting_build`, `SetPrivacySettingResponse`, `set_privacy_setting_parse`.
- `SetDefaultDisappearingModeSpec`, `set_default_disappearing_mode_new`, `set_default_disappearing_mode_build`, `set_default_disappearing_mode_parse`.
- `BlocklistItemRequest` with `blocklist_item_request_new`, `blocklist_item_request_block`, `blocklist_item_request_unblock`, `blocklist_item_request_block_with_pn`, `blocklist_item_request_to_node`, `parse_blocklist_item_request`.
- `BlocklistEntry` with `blocklist_entry_to_node`, `parse_blocklist_entry`. `BlocklistResponse` with `blocklist_response_to_node`, `parse_blocklist_response`.
- `GetBlocklistSpec`, `get_blocklist_new`, `get_blocklist_build`, `get_blocklist_parse`. Constant `BLOCKLIST_IQ_NAMESPACE`.
- `UpdateBlocklistSpec`, `update_blocklist_new`, `update_blocklist_block`, `update_blocklist_unblock`, `update_blocklist_block_with_pn`, `update_blocklist_build`, `update_blocklist_parse`.
- `BlocklistMismatch`, `GetBlocklistOutcome`, `GetBlocklistConditionalSpec`, `get_blocklist_conditional_new`, `get_blocklist_conditional_unconditional`, `get_blocklist_conditional_build`, `get_blocklist_conditional_parse`, constant `BLOCKLIST_MAX_ITEMS`.
- `ProfilePicture`, `ProfilePictureLookup` with `profile_picture_found`, `profile_picture_into_found`, `profile_picture_is_found`, `profile_picture_is_unchanged`, `profile_picture_is_not_found`, `profile_picture_is_not_authorized`.
- `ProfilePictureSpec` with `profile_picture_preview`, `profile_picture_full`, `profile_picture_new`, `profile_picture_community`, `profile_picture_with_existing_id`, `profile_picture_with_common_gid`, `profile_picture_with_invite`, `profile_picture_with_persona_id`, `profile_picture_with_community`, `profile_picture_with_tc_token`, `profile_picture_with_timeout`, `profile_picture_build`, `profile_picture_parse`.
- `SetProfilePictureResponse`, `SetProfilePictureSpec` with `set_profile_picture_new`, `set_profile_picture_for_own`, `set_profile_picture_remove_own`, `set_profile_picture_for_group`, `set_profile_picture_remove_group`, `set_profile_picture_build`, `set_profile_picture_parse`.

## 23. Prekeys IQ slice 7a

This section is slice 7a. It covers `iq/prekeys.rs`. Usync (`iq/usync.rs`, `iq/usync/query.rs`) is slice 7b and stays out. Client dispatch, key generation, session processing and cache side effects stay out. Only build and parse forms are pinned. Nothing in this section needs a clock, randomness or a network call. Candidate forms take key bytes, ids and the account identity list as arguments.

Two parse styles run through the section. The protocol node parses in sections 23.10 to 23.12 are strict. One bad field fails the whole parse. The fetch parse in section 23.5 is lenient. One bad user is skipped and the rest of the batch still parses. The digest parse in section 23.7 sits between the two. Missing nodes fail, but field bytes read through the permissive extract helpers from section 1.

Named out parts for this slice are the companion ADV validation and the primary signature fallback behind the fetch parse, the direct binary encode for the upload spec, the libsignal extraction constructors (`from_bundle` and `from_record`), and the key bundle digest computation in `prekeys.rs` at the crate root. Each out part is named again where it would otherwise apply.

### 23.1 Errors

`PreKeyParseError` has variants `Structure(IqParseError)`, `UnexpectedTag { expected, actual }`, `MissingCount`, `MissingDigest`, `MissingOrEmptyBytes(str)`, `MissingBytes(str)`, `InvalidIdLength(u64)`, `InvalidLength { name, length }`, `MissingJid` and `InvalidDeviceIdentity`. Codes are the variant names. Messages are the inner message for `Structure`, `expected <{expected}>, got <{actual}>`, `Missing <count> node in response`, `missing <digest> child in response`, `missing or empty bytes in <{name}>`, `missing bytes in <{name}>`, `Expected 3 bytes for ID, got {count}`, `{name} must be {length} bytes`, `missing required attribute jid` and `device-identity must be bytes`. Debug equals message for every variant.

`PreKeyFetchError` has one variant `MissingPreKeyList`. Code is `MissingPreKeyList`. Message is `<list> not found in pre-key response`. Debug is `MissingPreKeyList`.

`IdentityKeyUserError` has variants `Server { code, text }` and `Malformed`. Codes are the variant names. Messages are `identity key refused for user: code={code}, text={text}` and `malformed identity for user`. Debug is the struct form with the quoted text for `Server` and the variant name for `Malformed`. The oracle renders the server text through a diagnostic form in both strings. The candidate renders the text plainly. Sealed checks pin the code, the text and the refusal test for this error. They do not pin its message or debug text.

### 23.2 Fetch reason wire enum and constants

`PreKeyFetchReason` wires are `identity` and `retry`. Any other string, empty string included, is kept in `Other(s)`. `pre_key_fetch_reason_from_wire(s)` always succeeds and gives that result. `wire()` returns the canonical wire for the named variants and the payload for `Other`. `debug()` is the variant name for the named variants and the tuple form with the quoted payload for `Other`.

`KYBER_PUBLIC_KEY_SIZE` is 1568. `KYBER_PRE_KEY_ID_LIMIT` is 16777215. A Kyber id at or past the limit is out of range.

### 23.3 Count spec

`PreKeyCountResponse` holds `count` u64. `PreKeyCountSpec` holds no fields. `pre_key_count_new()` constructs it. Build is `iq_get("encrypt", empty PN, Nodes([child]))`. The child has tag `count`, no attributes and no content.

`pre_key_count_parse(spec, node)` fails with `PreKeyParseError`. It reads the first `count` child. A missing child gives `MissingCount`. The `value` attribute then reads as a Rust `usize`. A leading `+` passes. A missing attribute, an empty string, a bad digit and an overflow all give 0. No other failure is possible in this parse.

### 23.4 Fetch spec build

`PreKeyAccountIdentity` holds `jid` and `key` bytes. `PreKeyFetchSpec` holds `jids` list, `reason` option, `account_identities` list and `pq_support` bool. Constructors are `pre_key_fetch_new(jids)`, `pre_key_fetch_with_reason(jids, reason)`, `pre_key_fetch_with_pq_support(spec, flag)` and `pre_key_fetch_with_account_identities(spec, entries)`. The last two take a spec and give a new spec. `pre_key_fetch_new` starts with absent reason, no account identities and `pq_support` false. `pre_key_fetch_with_reason` sets the reason and leaves the rest at the start values.

Build is `iq_get("encrypt", empty PN, Nodes([key child]))`. The key child has a `pqsupport` attribute set to `true` only when `pq_support` is true. It holds one `user` child per spec JID, in order. Each user child has a `jid` attribute rendered from the JID, then a `reason` attribute with the reason wire when a reason is present. It has no content. The account identities never appear in the build.

### 23.5 Fetch parse and outcome

`RejectedDevice` holds `jid` and `code` u16. `PreKeyFetchBundle` holds `jid`, `registration_id` u32, `identity_key` bytes, `signed_pre_key`, `one_time_pre_key` option, `kyber_pre_key` option and `device_identity` option of bytes. `PreKeyFetchOutcome` holds `bundles` list and `rejected` list.

`pre_key_fetch_parse(spec, node)` gives an outcome or fails with `PreKeyFetchError`. The spec account identities are stored on the spec. This parse does not use them. Reads run in this order.

1. The first `list` child is required. A missing child gives `MissingPreKeyList`. The user entries are the children of that list. A list with bytes content, string content or no content gives no entries.
2. Each child walks in order. A child whose tag is not `user` is skipped. A user with no usable `jid` attribute is skipped. The JID reads through the section 2 rules, so a numeric device suffix in the rendered attribute lands in the device field.
3. A user with an `error` child is a rejection. The error code reads as a Rust `u64` and then narrows to `u16`. A value above 65535, a bad digit and a missing attribute give no code, and the user is skipped whole. A fitting code, 0 included, appends a `RejectedDevice` with the parsed JID. The user then takes no further part, even when it also carries bundle material.
4. Any other user goes through the bundle shape parse below. A shape failure skips the user. A shape success appends the bundle, replacing in place any earlier bundle with an equal JID (section 2 equality). Rejected entries always append.

Bundle shape parse. The registration reads from the user node itself, not from a `keys` wrapper. It must have bytes content of length 4, read as a big-endian u32. The other fields read from the first `keys` child when one is present, and from the user node otherwise. That node is the keys node below.

- `identity` in the keys node must have bytes content of length 32.
- The optional key in the keys node reads through the lenient id rule. The id content must be bytes. Length 3 reads as a big-endian u32. Any other length must hold UTF-8 text that parses as a hex u32 after trimming, with a leading `+` allowed. A missing id child, non-bytes content, empty bytes and an unparseable value give no one-time key, and the bundle still succeeds. A parseable id makes the `value` child required. It must have bytes content of length 32, or the shape fails.
- The `skey` child in the keys node is required. Its id reads through the same lenient rule and must parse. Its `value` child must have bytes content of length 32. Its `signature` child must have bytes content of length 64. Any failure is a shape failure.
- The Kyber key reads first from the keys node and then from the user node, each through the bundle rule in section 23.10. No acceptable Kyber child gives absent, and the bundle still succeeds as a classic bundle.
- `device_identity` is the bytes content of the first `device-identity` child of the user node. Failing that, it is the bytes content of the first such child of the keys node. Failing that, it is absent.

Signature checks and companion validation are out of this slice. The oracle does not verify the signed prekey signature when it builds a device bundle, and the candidate does not either. The oracle rejects a companion bundle (device other than 0) whose device identity blob fails ADV validation, and it derives an account fallback from a primary bundle in the same response whose signature verifies. The candidate does neither in this slice. It keeps a companion bundle when the shape parses, with whatever device identity bytes the node carries. No sealed case pins companion acceptance on those grounds.

### 23.6 Identity keys spec

`IdentityKeyResult` is `Key(bytes)` or `Failed(IdentityKeyUserError)`. `IdentityKeyEntry` holds `jid` and `identity` of that type. `identity_key_user_error_is_refusal(error)` is true for `Malformed` and for `Server` codes 400, 403, 404 and 406. It is false for every other server code.

`IdentityKeysSpec` holds `jids` list. `identity_keys_new(jids)` constructs it. Build is `iq_get("encrypt", empty PN, Nodes([identity child]))`. The identity child holds one `user` child per JID. Each user child has only a `jid` attribute and no content.

`identity_keys_parse(spec, node)` fails with `PreKeyParseError`. It reads the required `list` child. A missing child gives `Structure` with a missing child error for tag `list`. Each `user` child then walks in order. A user with no usable `jid` is skipped whole. A user with an `error` child gives `Failed` with a `Server` error. The code reads as a Rust `u16`. A bad digit, an overflow and a missing attribute give 0. The text is the `text` attribute or empty string. Any other user reads its first `identity` child. Bytes content of length 32 gives `Key`. Every other outcome gives `Failed` with `Malformed`. One bad user never fails the whole parse.

### 23.7 Digest bundle spec

`DigestKeyBundleResponse` holds `reg_id` u32, `identity` bytes, `skey_id` u32, `skey_pubkey` bytes, `skey_signature` bytes, `prekey_ids` list of u32, `pq_prekey_ids` list of u32, `pq_last_resort_id` option of u32 and `hash` bytes. `digest_key_bundle_is_pq_hash(response)` is true when the hash length is 32.

`DigestKeyBundleSpec` holds no fields. `digest_key_bundle_new()` constructs it. Build is `iq_get("encrypt", empty PN, Nodes([digest child]))`. The child has tag `digest`, no attributes and no content.

`digest_key_bundle_parse(spec, node)` fails with `PreKeyParseError`. Reads run in this order.

1. The first `digest` child is required. A missing child gives `MissingDigest`.
2. The `registration` child is required. A missing child gives `Structure`. `reg_id` is `extract_content_uint` of that child (section 1). Non-bytes content gives 0.
3. The `identity` child is required. A missing child gives `Structure`. Bytes content with at least one byte gives the identity. Any other content gives `MissingOrEmptyBytes` with name `identity`.
4. The `skey` child is optional. Present gives `extract_content_uint` of its `id` child, `extract_content_bytes` of its `value` child and `extract_content_bytes` of its `signature` child, each over an option. Absent gives 0 and two empty byte lists.
5. `prekey_ids` reads every child of the first `list` child, any tag included, through `extract_content_uint`. No list child and a list with no node children both give an empty list. `pq_prekey_ids` does the same with the first `pq_list` child. `pq_last_resort_id` is present only when a `pq_last_resort_key` child and its `id` child are both present. It then holds the extract value.
6. The `hash` child is required. A missing child gives `Structure`. Bytes content with at least one byte gives the hash. Any other content gives `MissingOrEmptyBytes` with name `hash`.

### 23.8 Upload spec

`PreKeyUploadEntry` holds `id` u32 and `public` bytes. `PreKeyUploadSpec` holds `registration_id` u32, `identity_key` bytes, `signed_pre_key_id` u32, `signed_pre_key_public` bytes, `signed_pre_key_signature` bytes and `pre_keys` list of entries. `pre_key_upload_new(registration_id, identity_key, signed_pre_key_id, signed_pre_key_public, signed_pre_key_signature, pre_keys)` constructs it. The candidate takes raw public key bytes. The oracle takes typed public keys and writes the same raw bytes.

Build is `iq_set("encrypt", empty PN, Nodes(content))`. Content holds five nodes in this order. `registration` holds the registration id as 4 big-endian bytes. `type` holds one byte with value 5. `identity` holds the identity key bytes. `list` holds one `key` child per entry. Each key child holds an `id` child and a `value` child. The id bytes are the low 3 big-endian bytes of the entry id. The value bytes are the entry public bytes. `skey` holds `id`, `value` and `signature` children built the same way from the signed fields.

`pre_key_upload_parse(spec, node)` always succeeds and gives true. The direct binary encode path is out. Parcel 1 owns wire encoding. The node tree built here is the pinned form.

### 23.9 Rotate spec

`RotateSignedPreKeySpec` holds `id` u32, `public` bytes and `signature` bytes. `rotate_signed_pre_key_new(id, public, signature)` constructs it. Build is `iq_set("encrypt", empty PN, Nodes([rotate child]))`. The rotate child holds one `skey` node built by the rule in section 23.12. `rotate_signed_pre_key_parse(spec, node)` always succeeds and gives true.

### 23.10 Kyber node

`KyberPreKeyNode` holds `id` u32, `public` bytes and `signature` bytes. `kyber_pre_key_new(id, public, signature)` constructs it. The candidate constructor takes the fields directly. The oracle record constructor reads them from a libsignal record. That extraction is out.

`kyber_pre_key_to_node(key, tag)` builds a node with the given tag. Its children are `id`, `value` and `signature`, in that order. The id bytes are the low 3 big-endian bytes of the key id. The value and signature bytes are the field bytes.

`parse_kyber_pre_key(node)` gives an option. It reads the `id`, `value` and `signature` children. Each must have bytes content. The id bytes must have length 3 and read as a big-endian u32 below `KYBER_PRE_KEY_ID_LIMIT`. The value bytes must have length `KYBER_PUBLIC_KEY_SIZE`. The signature bytes must have length 64. Any failure gives absent.

`kyber_pre_key_from_bundle_node(node)` gives an option. When a `pqkey` child is present it reads that child alone, through the parse rule above. A malformed `pqkey` gives absent and does not fall back. When no `pqkey` child is present it reads the first `pq` child the same way.

### 23.11 PQ set and add specs

`PqPreKeySetSpec` holds `last_resort` and `keys` list. `pq_pre_key_set_new(last_resort, keys)` constructs it. Build is `iq_set("encrypt", empty PN, Nodes(content))`. Content is the last resort node with tag `pq_last_resort_key`, then a `pq_list` node. The list node holds one `key` child per entry, each built by the rule in section 23.10. `pq_pre_key_set_parse(spec, node)` always succeeds and gives true.

`PqPreKeyAddSpec` holds `keys` list. `pq_pre_key_add_new(keys)` constructs it. Build is `iq_set("encrypt", empty PN, Nodes(content))`. Content is an `op` node with attribute `mode` set to `add`, then a `pq_list` node built as above. `pq_pre_key_add_parse(spec, node)` always succeeds and gives true.

### 23.12 Signed, one-time and bundle user nodes

`SignedPreKeyNode` holds `id` u32, `public_bytes` bytes and `signature` bytes. `signed_pre_key_new(id, public_bytes, signature)` constructs it. `signed_pre_key_to_node(value)` builds an `skey` node. Its children are `id`, `value` and `signature`, in that order. Id bytes are the low 3 big-endian bytes.

`parse_signed_pre_key_node(node)` fails with `PreKeyParseError`. A tag other than `skey` gives `UnexpectedTag` with expected `skey`. The `id` child is required. A missing child gives `Structure`. Non-bytes content gives `MissingBytes` with name `id`. Bytes of length other than 3 give `InvalidIdLength` with the byte count. The `value` child follows the same existence and bytes rules with name `value`. Bytes of length other than 32 give `InvalidLength` with name `signed prekey public key` and length 32. The `signature` child follows the same rules with name `signature`. Bytes of length other than 64 give `InvalidLength` with name `signed prekey signature` and length 64.

`OneTimePreKeyNode` holds `id` u32 and `public_bytes` bytes. `one_time_pre_key_new(id, public_bytes)` constructs it. `one_time_pre_key_to_node(value)` builds a `key` node with `id` and `value` children, built as above. `parse_one_time_pre_key_node(node)` follows the signed rules with tag `key` and two fields. The value length failure has name `one-time prekey public key` and length 32. There is no signature field.

`PreKeyBundleUserNode` holds `jid`, `registration_id` u32, `identity_key` bytes, `signed_pre_key`, `one_time_pre_key` option, `kyber_pre_key` option and `device_identity` option of bytes. The struct literal is the constructor form. The oracle extraction from a libsignal bundle is out. The candidate takes the fields as given.

`pre_key_bundle_user_to_node(user)` builds a `user` node with attributes `jid` then `type` set to `result`. Its children are `registration` with the id as 4 big-endian bytes, `type` with one byte value 5, `identity` with the identity bytes, the signed node, then the one-time node when present, then the Kyber node with tag `pqkey` when present, then a `device-identity` node with the bytes when present.

`parse_pre_key_bundle_user_node(node)` fails with `PreKeyParseError`. Reads run in this order. A tag other than `user` gives `UnexpectedTag` with expected `user`. A missing or unreadable `jid` attribute gives `MissingJid`. The `registration` child is required. A missing child gives `Structure`. Non-bytes content gives `MissingBytes` with name `registration`. Bytes of length other than 4 give `InvalidLength` with name `registration ID` and length 4. The `identity` child follows the same rules with name `identity` and length 32. The `skey` child is required and parses through the signed rule above. Errors pass through unchanged. A `key` child when present parses through the one-time rule. Errors pass through. The Kyber key reads through the bundle rule in section 23.10 and never fails. A `device-identity` child when present must have bytes content. Any other content gives `InvalidDeviceIdentity`.

### 23.13 Candidate API additions

All in namespace `parcel8_iq_stanza`.

- `PreKeyParseError`, `PreKeyFetchError` and `IdentityKeyUserError`, each with `code()`, `message()` and `debug()`.
- `PreKeyFetchReason` with `wire()` and `debug()`. `pre_key_fetch_reason_from_wire`. Constants `KYBER_PUBLIC_KEY_SIZE` and `KYBER_PRE_KEY_ID_LIMIT`.
- `PreKeyCountResponse`, `PreKeyCountSpec` with `pre_key_count_new`, `pre_key_count_build`, `pre_key_count_parse`.
- `PreKeyAccountIdentity`, `PreKeyFetchSpec` with `pre_key_fetch_new`, `pre_key_fetch_with_reason`, `pre_key_fetch_with_pq_support`, `pre_key_fetch_with_account_identities`, `pre_key_fetch_build`, `pre_key_fetch_parse`.
- `RejectedDevice`, `PreKeyFetchBundle`, `PreKeyFetchOutcome`.
- `IdentityKeyResult`, `IdentityKeyEntry`, `IdentityKeysSpec` with `identity_keys_new`, `identity_keys_build`, `identity_keys_parse`, `identity_key_user_error_is_refusal`.
- `DigestKeyBundleResponse`, `DigestKeyBundleSpec` with `digest_key_bundle_new`, `digest_key_bundle_build`, `digest_key_bundle_parse`, `digest_key_bundle_is_pq_hash`.
- `PreKeyUploadEntry`, `PreKeyUploadSpec` with `pre_key_upload_new`, `pre_key_upload_build`, `pre_key_upload_parse`.
- `RotateSignedPreKeySpec` with `rotate_signed_pre_key_new`, `rotate_signed_pre_key_build`, `rotate_signed_pre_key_parse`.
- `KyberPreKeyNode` with `kyber_pre_key_new`, `kyber_pre_key_to_node`, `parse_kyber_pre_key`, `kyber_pre_key_from_bundle_node`.
- `PqPreKeySetSpec` with `pq_pre_key_set_new`, `pq_pre_key_set_build`, `pq_pre_key_set_parse`.
- `PqPreKeyAddSpec` with `pq_pre_key_add_new`, `pq_pre_key_add_build`, `pq_pre_key_add_parse`.
- `SignedPreKeyNode` with `signed_pre_key_new`, `signed_pre_key_to_node`, `parse_signed_pre_key_node`.
- `OneTimePreKeyNode` with `one_time_pre_key_new`, `one_time_pre_key_to_node`, `parse_one_time_pre_key_node`.
- `PreKeyBundleUserNode` with `pre_key_bundle_user_to_node`, `parse_pre_key_bundle_user_node`.

## 24. Usync slice 7b

This section is slice 7b. It covers `iq/usync.rs`, `iq/usync/query.rs` and the small records in `usync.rs` at the crate root. Client dispatch, cache updates and the lifecycle calls a client makes with a parsed result stay out. Only build and parse forms are pinned. Nothing in this section needs a clock, randomness or a network call. Candidate forms take ids, tokens and hints as arguments.

Two parse layers run through the section. The neutral response parse in section 24.6 reads the result and list nodes into one response record. The projection parses in sections 24.8 to 24.11 read that response again and shape it per spec. Result level protocol states can reject a projection parse. Per user protocol errors stay as data in the projections.

Named out parts for this slice are the stream consume forms behind `IqStreamSpec`, the serde forms of the query, user and response records, the warn logging calls, the lossy UTF-8 replacement in content reads, and the Binary diagnostic rendering in section 24.1. Each out part is named again where it would otherwise apply.

### 24.1 Errors

`UsyncValidationError` has variants `EmptyProtocols`, `EmptyUsers`, `DuplicateProtocol(UsyncProtocolKind)`, `EmptyFeatureSet`, `MissingUserIdentity { index }`, `InvalidUserJid { index, jid }`, `InvalidPnJid { index }`, `EmptyPhone { index }`, `InvalidPhone { index }`, `EmptyUsername { index }`, `UsernamePinWithoutUsername { index }`, `InvalidKnownLid { index }`, `EmptyDeviceHash { index }`, `ConflictingContactInputs { index }`, `ContactInputWithoutProtocol { index }`, `DeviceSyncWithoutProtocol { index }`, `TcTokenWithoutProtocol { index }`, `PersonaIdWithoutProtocol { index }`, `KnownLidWithoutProtocol { index }` and `EmptySid`. Codes are the variant names. Messages are `a USync query must contain at least one protocol`, `a USync query must contain at least one user`, `duplicate USync protocol: {kind wire}`, `the USync feature protocol requires at least one feature`, `USync user at index {index} has no identity`, `USync user at index {index} has an invalid JID: {jid}`, `USync user at index {index} has a non-PN pn_jid value`, `USync user at index {index} has an empty phone number`, `USync user at index {index} has an invalid phone number`, `USync user at index {index} has an empty username`, `USync user at index {index} has a username pin without a username`, `USync user at index {index} has a non-LID known_lid value`, `USync user at index {index} has an empty device hash`, `USync user at index {index} has conflicting contact inputs`, `USync user at index {index} has contact input without the contact protocol`, `USync user at index {index} has device sync input without the devices protocol`, `USync user at index {index} has a trusted-contact token without the status protocol`, `USync user at index {index} has a persona ID without the bot protocol`, `USync user at index {index} has a known LID unused by the selected protocols` and `USync sid must not be empty`. Debug is the derive form with the kind variant name and quoted strings where they appear.

`UsyncParseError` has variants `Binary(inner)`, `MissingResponse(tag)`, `MissingDeviceId`, `MissingTimestamp`, `NonBinaryKeyIndex`, `MissingSettingTime`, `MissingChild { node, tag }`, `MissingText(tag)`, `MissingAttribute { node, key }`, `NonLid { node, key }` and `OutOfRange { attribute, value, width }`. Codes are the variant names. Messages are the inner message for `Binary`, `USync response is missing <{tag}>`, `USync device is missing 'id'`, `USync key-index-list is missing 'ts'`, `USync key-index-list contains non-binary signed key bytes`, `USync disappearing mode is missing 't'`, `<{node}> is missing required <{tag}> child`, `<{tag}> is missing text content`, `<{node}> is missing required '{key}' attribute`, `<{node}> contains a non-LID '{key}' attribute` and `'{attribute}' value {value} exceeds {width}`. Debug equals message for every variant.

The `Binary` inner has two candidate forms. `MissingAttr(key)` has message `Missing required attribute: {key}`. `AttrList(items)` has message `Multiple attribute parsing errors: [{items}]` with each item rendered as `AttrParse("{text}")` and Rust debug string quoting. Item texts are `Failed to parse u64 for key {key} ({len} bytes): {kind message}`, `Failed to parse i64 for key {key} ({len} bytes): {kind message}`, `Failed to parse bool for key {key} ({len} bytes)` and `Invalid JID for key {key} ({len} bytes)`, where the kind messages are the section 2 integer kinds. The oracle renders attribute keys through a diagnostic text form inside the AttrList items. That rendering is out of scope for this parcel, like the section 3 diagnostic form. The candidate renders keys plainly. Sealed checks pin the code `Binary` and the message prefix for AttrList cases. They pin the full `MissingAttr` message prefix including the key.

`UsyncProjectionError` has variants `Subprotocol { protocol, error }`, `UnvalidatedCompanions(jid)`, `MissingContact`, `UnknownContactType(text)`, `MissingUser(jid)` and `NoDevices(jid)`. Codes are the variant names. Messages are the section 24.2 subprotocol message for `Subprotocol`, `device-list response has unvalidated companions for {jid}`, `username lookup answered without a contact result`, `username lookup answered with an unknown contact type: {text}`, `device-list response omitted user {jid}` and `device-list response returned no devices for {jid}`, with JIDs rendered. Debug equals message for every variant.

`UsyncResponseError` has variants `Parse(UsyncParseError)` and `Projection(UsyncProjectionError)`. Code and message pass through the inner error. Debug equals message. The spec parses in sections 24.8 to 24.11 fail with this type. The neutral parse in section 24.6 fails with `UsyncParseError` directly.

`UsernameLookupError` has variants `InvalidLength { length }` and `Query(UsyncValidationError)`. Codes are the variant names. Messages are `username length {length} is outside the 3..=35 the server accepts` and `the username query is not a valid usync query: {inner message}`. Debug is the derive form, `InvalidLength { length: {length} }` and `Query({inner debug})`.

### 24.2 Wire enums and subprotocol error message

`UsyncMode` wires are `query`, `full` and `delta`. The default variant is `Query`. `UsyncContext` wires are `interactive`, `background`, `message` and `voip`. The default variant is `Interactive`. `UsyncAddressingMode` wires are `pn` and `lid`. The default variant is `Pn`. Each has `wire()` and `debug()` with the variant name. Each strict `*_from_wire_opt` conversion gives the named variant for its wire and absent for every other string, empty string included. The default variants are exposed as `usync_mode_default()`, `usync_context_default()` and `usync_addressing_mode_default()`.

`UsyncProtocolKind` wires in declaration order are `feature`, `devices`, `contact`, `picture`, `status`, `business`, `disappearing_mode`, `lid`, `bot`, `username` and `text_status`. It has `wire()` and `debug()` and the strict conversion above. There is no default variant use in this parcel.

`UsyncFeature` wires in declaration order are `document`, `encrypt`, `encrypt_blist`, `encrypt_contact`, `encrypt_group_gen2`, `encrypt_image`, `encrypt_location`, `encrypt_url`, `encrypt_v2`, `voip` and `multi_agent`. It has `wire()` and `debug()` and the strict conversion above.

`UsyncBotProfessionalType` has named variants `Unknown`, `Yes` and `No` with wires `unknown`, `yes` and `no`, plus `Other(text)`. `usync_bot_professional_type_from_wire(s)` always succeeds. It gives the named variant for its wire and `Other(s)` for every other string. `wire()` returns the canonical wire for the named variants and the payload for `Other`. `debug()` is the variant name for the named variants and the tuple form with the quoted payload for `Other`.

`UsyncSubprotocolError` holds `code` option u16, `text` option string and `backoff` option u32. The message form is `usync {protocol wire} error {code}` with the code rendered decimal, or the word `unknown` when the code is absent. When the text is present and non-empty, `: {text}` follows. The backoff never appears in the message.

### 24.3 Device sync hint and user input

`UsyncDeviceSyncHint` holds `device_hash` option string, `timestamp` option i64 and `expected_timestamp` option i64. `usync_device_sync_hint_new()` starts with all three absent. `usync_device_sync_hint_with_device_hash(hint, value)`, `usync_device_sync_hint_with_timestamp(hint, value)` and `usync_device_sync_hint_with_expected_timestamp(hint, value)` each give a new hint with that field set. `usync_device_sync_hint_is_empty(hint)` is true when all three are absent.

`UsyncUser` holds `id` option JID, `pn_jid` option JID, `phone` option string, `known_lid` option JID, `device_sync` option hint, `persona_id` option string, `username` option string, `username_pin` option string, `contact_type` option string and `tc_token` option bytes. Constructors are `usync_user_from_jid(jid)`, `usync_user_from_phone(phone)`, `usync_user_from_username(username)` and `usync_user_from_pn_jid(jid)`. Each starts from the empty user and sets one identity field. Builders are `usync_user_with_id(user, jid)`, `usync_user_with_pn_jid(user, jid)`, `usync_user_with_phone(user, phone)`, `usync_user_with_known_lid(user, jid)`, `usync_user_with_device_sync(user, hint)`, `usync_user_with_persona_id(user, value)`, `usync_user_with_username(user, value)`, `usync_user_with_username_pin(user, value)`, `usync_user_with_contact_type(user, value)` and `usync_user_with_tc_token(user, token)`. Each gives a new user with that field set.

Normalization runs in the JID and phone setters. A phone value that is non-empty and all ASCII digits gains a leading `+`. Every other phone value is kept as given. A JID value loses its device. Its agent is also cleared when the server does not render an agent under section 2. The integrator is kept. There is no empty user constructor in the candidate API. The identity of a user is the presence of `id`, `pn_jid`, `phone` or `username`. A known LID or a contact type alone is not an identity.

### 24.4 Protocols and validation

`UsyncProtocol` has variants `Contact { addressing_mode }`, `DevicesV2`, `Status`, `TextStatus`, `DisappearingMode`, `BusinessVerifiedName`, `Picture`, `Lid`, `Username`, `BotProfileV1` and `Features(list)`. `usync_protocol_kind(protocol)` maps them in order to `Contact`, `Devices`, `Status`, `TextStatus`, `DisappearingMode`, `Business`, `Picture`, `Lid`, `Username`, `Bot` and `Feature`. Kind equality decides protocol duplication in section 24.5, so two contact protocols with different addressing modes still duplicate.

Query node forms per protocol follow. `Contact` with `Lid` addressing mode carries attribute `addressing_mode` set to `lid`. `Contact` with `Pn` addressing mode carries no attributes. `DevicesV2` carries attribute `version` set to `2`. `BusinessVerifiedName` holds one empty `verified_name` child. `BotProfileV1` holds one `profile` child with attribute `v` set to `1`. `Features` holds one empty child per feature, tagged with the feature wire. Every other protocol is the bare tag node. Tags are the kind wires from section 24.2.

`usync_query_new(mode, context, protocols, users)` fails with `UsyncValidationError`. Checks run in this order. An empty protocol list gives `EmptyProtocols`. An empty user list gives `EmptyUsers`. Each protocol then walks in order. A `Features` variant with an empty list gives `EmptyFeatureSet`. A protocol whose kind was already seen gives `DuplicateProtocol` with that kind. Each user then validates in list order with its index. The first failure wins.

User validation runs in this order. A user with no identity gives `MissingUserIdentity`. A present `id` must pass the JID rule below, else `InvalidUserJid` with the rendered JID. A present `pn_jid` must pass the same rule, else `InvalidUserJid`, and its server must be `Pn` or `Hosted`, else `InvalidPnJid`. A present phone that is empty gives `EmptyPhone`. A present phone outside the canonical rule gives `InvalidPhone`. The canonical rule is a leading `+`, then 1 to 15 ASCII digits whose first digit is not `0`. A present empty username gives `EmptyUsername`. A present username pin with no username gives `UsernamePinWithoutUsername`. A present known LID with an empty user or a server other than `Lid` or `HostedLid` gives `InvalidKnownLid`. A present device sync hint with a present empty device hash gives `EmptyDeviceHash`. More than one of phone, username and contact type present gives `ConflictingContactInputs`. Any of those three present without a `Contact` protocol gives `ContactInputWithoutProtocol`. A present non-empty device sync hint without a `Devices` protocol gives `DeviceSyncWithoutProtocol`. A present tc token without a `Status` protocol gives `TcTokenWithoutProtocol`. A present persona id without a `Bot` protocol gives `PersonaIdWithoutProtocol`. A present known LID unused by the protocols gives `KnownLidWithoutProtocol`. A known LID is used when a `Lid` protocol is present, or when a `Contact` protocol is present together with a username.

The JID rule is a non-empty user, a server in `Pn`, `Lid`, `Hosted`, `HostedLid`, `Messenger`, `Interop` or `Bot`, and agent 0. Normalization has already cleared the agent on servers that do not render one. An agent on a rendering server therefore fails here.

### 24.5 Query build and query spec

`UsyncQuery` holds `mode`, `context`, `protocols` list and `users` list. The fields are public in the candidate. The legacy spec builds in sections 24.8 to 24.11 construct this value directly and skip the section 24.4 validation. That is the unchecked path in the oracle. Empty user lists build fine there.

`usync_query_build_node(query, sid)` builds the `usync` node. Attributes in order are `sid` with the given sid, `mode` with the mode wire, `context` with the context wire, `index` set to `0` and `last` set to `true`. Children are the `query` node then the `list` node. The query node holds one node per protocol in order, built by the section 24.4 forms. The list node holds one `user` node per user in order. Each user node carries attribute `jid` with the rendered id when present, then attribute `pn_jid` with the rendered pn_jid when present. Its children follow protocol order. Each protocol contributes at most one user node by these rules. `Contact` with a phone gives a `contact` node with the phone as string content. `Contact` with a username gives a `contact` node with attribute `username`, then attribute `pin` when a pin is present, then attribute `lid` with the rendered known LID when present. `Contact` with neither gives a `contact` node with attribute `type` set to the contact type when present, and no node otherwise. `DevicesV2` with a present non-empty hint gives a `devices` node with attribute `device_hash` when present, then `ts` with the timestamp rendered decimal when present, then `expected_ts` with the expected timestamp rendered decimal when present. `Status` with a tc token gives the section 16 `tctoken` node. `Lid` with a known LID gives a `lid` node with attribute `jid` set to the rendered known LID. `BotProfileV1` always gives a `bot` node holding one `profile` child, with attribute `persona_id` on the profile when present. Every other protocol gives no user node.

`usync_query_build_info_query(query, sid)` is `iq_get("usync", empty PN, Nodes([build_node]))`.

`UsyncQuerySpec` holds `query` and `sid`. `usync_query_spec_new(query, sid)` fails with `UsyncValidationError`. An empty sid gives `EmptySid`. The query is not revalidated. `usync_query_spec_build(spec)` is the build above. `usync_query_spec_parse(spec, node)` is the neutral parse in section 24.6 and fails with `UsyncParseError`.

### 24.6 Neutral response parse

Attribute reads follow the oracle attribute parser rules. A lookup finds the first matching attribute. `optional_string` gives the value when present and never records an error. `optional_u64` parses a Rust `u64`. `optional_unix_time` parses a Rust `i64`. A present value that fails either parse gives absent and records an error. `optional_bool_value` coerces with the protocol bool table. The true values are `1`, `true`, `True`, `t`, `T` and `TRUE`. The false values are `0`, `false`, `False`, `f`, `F` and `FALSE`. Any other present value gives absent and records an error. `optional_jid` parses a JID under section 2. A present bad value gives absent and records an error. Extra attributes never record an error. The `finish` step named below turns recorded errors into `Binary` with `AttrList`. A `required_string` read that misses gives `Binary` with `MissingAttr` at once. The business `pn_jid` read in this section is the one read with no finish step. Its bad value gives absent with no other effect.

Content string reads give the string content for string content, the decoded string for bytes content with valid UTF-8, and absent otherwise. Invalid UTF-8 bytes give absent in the candidate. The oracle lossy replacement is out, as in slices 4a and 4b.

`parse_usync_response(node)` fails with `UsyncParseError`. The first `usync` child is required. A missing child gives `MissingResponse` with tag `usync`. Protocol states come from the first `result` child when present. No result child gives an empty state list. The first `list` child is required. A missing child gives `MissingResponse` with tag `list`. Result errors therefore beat a missing list. Each `user` child of the list then parses in order. A parse failure in any user fails the whole parse.

Protocol state parse. A result child whose tag is not a known protocol kind wire is skipped whole, with no attribute reads. A known child reads its subprotocol error by the rule below. Its `refresh` attribute then reads as `optional_u64` and narrows to u32. A parsed value above u32 max gives `OutOfRange` with attribute `refresh`. A bad digit gives `Binary` at the finish step. `UsyncProtocolState` holds `protocol`, `refresh_seconds` option and `error` option. `usync_response_protocol_state(response, kind)` gives the first state with that kind, or absent.

Subprotocol error parse. The first `error` child is absent gives no error. When present, its `code` attribute reads as `optional_u64` and narrows to u16. A parsed value above u16 max gives `OutOfRange` with attribute `code`. Its `text` attribute reads as `optional_string`. Its `backoff` attribute reads as `optional_u64` and narrows to u32, with `OutOfRange` attribute `backoff` on overflow. A finish step follows. Bad digit values give `Binary` there.

User result parse. The `jid` and `pn_jid` attributes read as `optional_jid` and normalize by the section 24.3 JID rule. A finish step follows, so a bad JID string fails the whole response with `Binary`. Children walk in order. A child whose tag is not a known protocol result tag is skipped. The known tags are the kind wires. Whether any contact tag child appeared is recorded before its value parse. Each known child then gives one protocol result by the outcome rule below. Errors in a child parse fail the whole response. A user with no id and no contact tag child is dropped. A user with no id and a contact tag child is kept. `UsyncUserResult` holds `id` option, `pn_jid` option and `protocols` list. `usync_user_result_protocol(user, kind)` gives the first protocol result with that kind, or absent.

Outcome rule. Each known child first reads its subprotocol error. A present error gives the error outcome for that protocol and skips the value parse. An absent error gives the value outcome from the value parse below. The candidate outcome enum `UsyncProtocolResult` has one value variant and one error variant per protocol kind. Value payloads are `UsyncContactResult`, `UsyncDevicesResult`, `UsyncStatusResult`, `UsyncTextStatusResult`, `UsyncDisappearingModeResult`, `UsyncBusinessResult`, u64 for picture, option JID for lid, option string for username, `UsyncBotProfileResult` for bot and list of `UsyncFeatureResult` for feature. `usync_protocol_result_kind(result)` gives the kind. The error payload is always `UsyncSubprotocolError`.

Value parses follow. `contact` reads required string attribute `type`. A missing attribute gives `Binary` with `MissingAttr`. Attribute `username` reads as `optional_string`. A finish step follows. The result holds `contact_type`, `username` option and `content` by the content string rule.

`devices` reads the first `device-list` child and the first `key-index-list` child, in that order. Either may be absent. Both absent gives a value with both absent. `device-list` reads attribute `hash` as `optional_string` with a finish step. Its `device` children parse in order. Other children are ignored. A `device` with no parsed `id` gives `MissingDeviceId`. A missing attribute and a bad digit both give no parsed id. A parsed id above u16 max gives `OutOfRange` with attribute `id`. Attribute `key-index` reads as `optional_u64` and narrows to u32, with `OutOfRange` on overflow. Attribute `is_hosted` reads as `optional_bool_value` with absent giving false. A finish step follows the three reads, so a bad digit key-index and a bad bool give `Binary`. The id failures return before that finish step. `UsyncDeviceResult` holds `id`, `key_index` option and `is_hosted`. `key-index-list` reads attribute `ts` as `optional_unix_time`. Absent gives `MissingTimestamp`, and a bad digit gives the same because the read gives absent before the finish step. Attribute `expected_ts` reads as `optional_unix_time`. A finish step follows, so a bad digit expected timestamp gives `Binary`. Bytes content then gives present signed bytes, empty bytes included. Absent content gives absent signed bytes. String or nodes content gives `NonBinaryKeyIndex`. `UsyncKeyIndexResult` holds `timestamp`, `signed_key_index_bytes` option and `expected_timestamp` option. `UsyncDevicesResult` holds `device_list` option and `key_index` option.

`status` reads attribute `code` as `optional_u64` and attribute `t` as `optional_unix_time`, with a finish step. The status text follows the content rule with one special case. Non-empty string content gives that text. Empty string content gives absent. No string content with code 401 gives the empty string present. No string content otherwise gives absent. Attribute `ts` is not read. `UsyncStatusResult` holds `status` option and `timestamp` option.

`text_status` reads attribute `text` as `optional_string`, attribute `ephemeral_duration_sec` as `optional_u64` narrowed to u32 with `OutOfRange` on overflow, and attribute `last_update_time` as `optional_string`, with a finish step. An `emoji` child when present gives its `content` attribute as `optional_string` with its own finish step. `UsyncTextStatusResult` holds `text` option, `emoji` option, `ephemeral_duration_seconds` option and `last_update_time` option.

`disappearing_mode` reads attribute `duration` as `optional_u64` narrowed to u32 with `OutOfRange` on overflow, defaulting to 0 when absent. Attribute `t` reads as `optional_unix_time`. Absent gives `MissingSettingTime`, and a bad digit gives the same because the read gives absent before the finish step, so the recorded error is dropped. Attribute `ephemerality_disabled` reads as `optional_bool_value` with absent giving false. A finish step follows, so a bad bool gives `Binary` while a bad duration digit gives `Binary` as well. `UsyncDisappearingModeResult` holds `duration_seconds`, `setting_timestamp` and `ephemerality_disabled`.

`business` reads the first `verified_name` child. When that child has an `error` child, the verified name is absent. Otherwise it parses by the section 21 rule and is kept only when at least one of name, serial, issuer, verified level or certificate is present. Attribute `pn_jid` then reads as `optional_jid` and strips the device with `to_non_ad`, with no finish step. `UsyncBusinessResult` holds `verified_name` option and `pn_jid` option.

`picture` reads attribute `id` as `optional_u64`. Absent, a bad digit and an overflow all give no parsed value, and the parse then fails with `MissingAttribute` for node `picture` and key `id`. A finish step follows a successful read. The value is a u64.

`lid` reads attribute `val` as `optional_jid`, strips the device with `to_non_ad`, and finishes. A bad JID string gives `Binary` there. A parsed JID outside the LID family gives `NonLid` for node `lid` and key `val`. An absent attribute gives the value absent.

`username` gives the content string option as the value. No other reads run.

`feature` walks every child. A child whose tag is not a known feature wire is skipped. A known child reads required string attribute `value`. A missing attribute gives `Binary` with `MissingAttr`. `UsyncFeatureResult` holds `feature` and `value`.

`bot` reads the first `profile` child. A missing child gives `MissingChild` for node `bot` and tag `profile`. Child text reads for `name`, `attributes`, `description` and `category` follow. A missing child gives `MissingChild` for node `profile`. A child with no string content gives `MissingText` with that tag. `is_default` is true when the `default` child content string equals `true`, false otherwise including absent. Attribute `persona_id` on the profile reads as `optional_string` with a finish step, defaulting to empty string when absent. A `prompts` child when present gives one prompt per `prompt` child. Each prompt reads `emoji` and `text` child content strings, each defaulting to empty string when absent or unreadable. A `commands` child when present gives one command per `command` child with `name` and `description` child content strings defaulting to empty string, plus a commands description from the `description` child content string of the commands node defaulting to empty string. No commands child gives an empty list and empty description. `is_meta_created` is present when an `is_meta_created` child has string content, and then true only when that content equals `true`. A `creator` child when present gives creator name and profile URL from `name` and `profile_url` child content strings, each absent when unreadable. A `posing_as_professional` child when present reads required string attribute `type` on that child. A missing attribute gives `Binary` with `MissingAttr`. The value converts by the section 24.2 fallback rule. `UsyncBotProfileResult` holds the eleven fields in oracle order. `UsyncBotPrompt` holds `emoji` and `text`. `UsyncBotCommand` holds `name` and `description`.

### 24.7 Shared projections

`usync_reject_result_errors(response, kinds)` walks protocol states in order. The first state whose kind is in the given list and whose error is present fails with `Subprotocol` for that state. The legacy list is contact, lid, business, status, picture and devices. The device list non-device list is contact, lid, business, status and picture. A username state error never rejects. It warns in the oracle and the warning has no candidate output. The helper is candidate internal to the spec parses below.

LID projection. A lid value outcome gives its JID option with no error. A lid error outcome gives absent with the error. Any other outcome gives absent with no error.

Business projection. A business value outcome gives true, its verified name, no error and its pn_jid. A business error outcome gives false, no verified name, the error and no pn_jid. Any other outcome gives false with all absent.

PN projection. The user `pn_jid` wins when present. Otherwise the business pn_jid from the business projection is used only when the user id is in the LID family with a non-empty all digit user. The chosen value then passes a validity filter or gives absent. The filter requires a user other than `0`, a PN family server, a non-empty all digit user, agent 0 and integrator 0.

Username projection. A username value outcome gives its string filtered to absent when empty, with no error. A username error outcome gives the contact username with the error. Any other outcome gives the contact username with no error. The contact username is the username attribute of a contact value outcome, filtered to absent when empty.

LID mapping projection. `project_lid_mapping` over one user result gives a `UsyncLidMapping` or absent. There is no candidate function for it. It is observable through sections 24.10 and 24.11. When the user id is in the LID family, the user `pn_jid` must be present in the PN family. The mapping is the pn user as phone number and the id user as LID. When the user id is not in the PN family, there is no mapping. Otherwise a lid value outcome holding a present JID is required. The mapping is the id user as phone number and the lid user as LID. `UsyncLidMapping` holds `phone_number` and `lid` strings.

Device list account subject. Hosted maps to Pn and HostedLid maps to Lid. Every other server is kept. The device is cleared. The agent is cleared when the resulting server does not render an agent.

### 24.8 IsOnWhatsApp spec

`IsOnWhatsAppUser` holds `jid` and `known_lid` option bare LID user string. `IsOnWhatsAppQueryType` has variants `Pn` and `Lid`. `IsOnWhatsAppSpec` holds `users` list, `sid` string and `query_type`. `is_on_whatsapp_new(users, sid, query_type)` constructs it.

Build uses mode `Query` and context `Interactive` on the unchecked path. Protocols are contact with Pn addressing mode first when the query type is `Pn`, then lid, business verified name and username. The username protocol is asked for on both query types. Each user converts as follows. A JID whose server is exactly `Pn` becomes a phone user from its user part. A present known LID becomes the known LID of that user as a LID JID built from the bare string. Every other JID becomes a JID user from its non-AD form. `is_on_whatsapp_build(spec)` is the section 24.5 build with the spec sid.

Parse fails with `UsyncResponseError`. It reads the neutral response, rejects the legacy list, and warns on a username state error. Each user in response order with no id is skipped. Registration follows the contact outcome. A contact value with type `in` gives true. A contact value with any other type gives false. A contact error gives false with that error. No contact outcome gives the LID family test on the id. The result holds `jid`, `lid`, `pn_jid`, `is_registered`, `contact_error`, `lid_error`, `is_business`, `business_error`, `verified_name`, `username` and `username_error`, assembled by the section 24.7 projections. `is_on_whatsapp_parse(spec, node)` gives the result list in response order.

### 24.9 Username lookup spec

`USERNAME_MIN_LENGTH` is 3 and `USERNAME_MAX_LENGTH` is 35. `UsernameLookupSpec` holds `query` and `sid`. `username_lookup_new(username, username_pin, sid)` fails with `UsernameLookupError`. The username length counts Unicode scalar values. A length outside 3 to 35 inclusive gives `InvalidLength` with that count. The user is a username user with the pin set when present. The query is built by `usync_query_new` with mode `Query`, context `Interactive`, protocols contact with Lid addressing mode then business verified name, and that one user. A validation failure gives `Query` wrapping it. `username_lookup_build(spec)` is the section 24.5 build with the spec sid.

`UsernameLookup` has variants `NotFound`, `KeyRequired { username }` and `Found(UsernameLookupUser)`. `UsernameLookupUser` holds `jid`, `pn_jid` option, `username` option, `is_business` and `verified_name` option.

Parse fails with `UsyncResponseError`. It reads the neutral response and rejects the legacy list. No users gives `NotFound`. Only the first user is read. A contact error outcome fails with `Subprotocol` for protocol contact. No contact outcome fails with `MissingContact`. A contact value with type `out` gives `NotFound`. A contact value with any other type besides `in` fails with `UnknownContactType` holding the type. The username is the contact username filtered to absent when empty. Business fields come from the business projection. The pn_jid is the business pn_jid direct from a business value outcome, with no section 24.7 validity filter, and absent otherwise. No user id gives `KeyRequired` with that username. A present id gives `Found`. `username_lookup_parse(spec, node)` gives the lookup.

### 24.10 UserInfo spec

`UsyncTcTokenEntry` holds `key` string and `token` bytes. `UserInfoSpec` holds `jids` list, `sid` string and `tc_tokens` list of entries. `user_info_new(jids, sid)` starts with no entries. `user_info_with_tc_tokens(spec, entries)` gives a new spec with the entries replaced. Entry keys are the non-AD rendered form of the query JID.

Build uses mode `Full` and context `Background` on the unchecked path. Protocols in order are business verified name, status, picture, devices version 2, lid and username. Each JID converts to a JID user from its non-AD form. When an entry key equals that non-AD rendered form, the first such entry tc token attaches to the user. `user_info_build(spec)` is the section 24.5 build with the spec sid.

`UserInfo` holds `jid`, `pn_jid` option, `lid` option, `lid_error`, `status` option string, `status_error`, `picture_id` option string, `picture_error`, `is_business`, `business_error`, `verified_name` option, `devices` u16 list, `devices_error`, `username` option and `username_error`.

Parse fails with `UsyncResponseError`. It reads the neutral response, rejects the legacy list, and warns on a username state error. Each user with no id is skipped. Status comes from a status value outcome status text as given, empty string included. Picture comes from a picture value outcome rendered decimal. Devices come from a devices value outcome device list ids in order, empty when the list is absent. Error outcomes give the matching error field with the value absent or empty. The candidate result is a list. A later user with an equal JID under section 2 equality replaces the earlier entry in place. Otherwise the entry appends. The oracle map has no order. Sealed keys sort by rendered JID, as coverage.md records. `user_info_parse(spec, node)` gives the list.

### 24.11 Device list, complete, lid query and flat forms

`UsyncDeviceHashEntry` holds `jid`, `device_hash` string and `timestamp` i64. `DeviceListSpec` holds `jids` list, `sid` string and `hashes` list of entries. `device_list_new(jids, sid)` starts with no entries. `device_list_with_hashes(jids, sid, hashes)` constructs it with entries. `UsyncDevice` holds `device` u16, `key_index` option u32 and `is_hosted` bool. `usync_device_new(device, key_index)` starts with `is_hosted` false. `UserDeviceList` holds `user`, `devices` list, `phash` option string and `key_index_bytes` option bytes. `DeviceListResponse` holds `device_lists` list and `lid_mappings` list.

Build uses mode `Query` and context `Message` on the unchecked path with protocol devices version 2 only. Each JID takes its non-AD form as the lookup key. The user becomes a JID user from the device list account subject of that form. The first hash entry whose JID equals the lookup key under section 2 equality attaches a hint with its hash and timestamp. `device_list_build(spec)` is the section 24.5 build with the spec sid.

Parse fails with `UsyncResponseError`. It reads the neutral response, rejects the non-device list, and warns on a devices state error. LID mappings collect first for every user, including users skipped below. A user with no id is then skipped. The account user is the device list account subject of the id. The first devices outcome decides. A value outcome continues. An error outcome or no devices outcome skips the user. A value with no device list skips the user. Key index bytes are the signed bytes of the key index result when present and non-empty, absent otherwise. Devices map in order to `UsyncDevice` values with their hosted flags. When any companion device is present and the key index bytes are absent, the list degrades. In the plain parse only device 0 devices are kept. When none remains the user is skipped. Otherwise the user is kept with phash absent. In the complete parse this case fails with `UnvalidatedCompanions` for the account user. Otherwise the phash is the device list hash. `device_list_parse(spec, node)` gives the best effort `DeviceListResponse`.

Complete parse runs the checked projection first. It then validates the spec JIDs in order. Each expected JID must match a returned account user. Matching compares the rendered user part and the account subject server, so hosted forms match their logical account. It also matches across families through an identical LID mapping. No match gives `MissingUser` with the expected JID as given. A matched user with an empty device list gives `NoDevices` with the expected JID as given. `complete_device_list_parse(spec, node)` gives the response. Its build is `device_list_build`.

`LidQuerySpec` holds `jids` list and `sid` string. `lid_query_new(jids, sid)` constructs it. Build uses mode `Query` and context `Background` on the unchecked path with protocol lid only. Each JID becomes a JID user from its non-AD form. `LidQueryResponse` holds `lid_mappings` list and `errored_jids` list. Parse reads the neutral response and rejects the legacy list. Each user with no id is skipped. A lid error outcome appends the id to `errored_jids`. Any other outcome contributes its section 24.7 mapping when present. `lid_query_parse(spec, node)` gives the response. `lid_query_build(spec)` is the build.

Flat forms read a response node directly. `usync_device_lists_from_response(node)` is the plain device projection with no spec. `usync_device_jids_from_response(node)` maps each list in order to one JID per device. Each JID sets the device id and selects the hosted server variant when the device is hosted. Pn family servers map between `Pn` and `Hosted`. LID family servers map between `Lid` and `HostedLid`. Every other server is kept. Both fail with `UsyncResponseError`.

### 24.12 Candidate API additions

All in namespace `parcel8_iq_stanza`.

- `UsyncValidationError`, `UsyncParseError`, `UsyncProjectionError`, `UsyncResponseError` and `UsernameLookupError`, each with `code()`, `message()` and `debug()`. `UsyncBinaryError` with `code()`, `message()` and `debug()`.
- `UsyncMode`, `UsyncContext`, `UsyncAddressingMode`, `UsyncProtocolKind` and `UsyncFeature`, each with `wire()`, `debug()` and `*_from_wire_opt`. `usync_mode_default()`, `usync_context_default()` and `usync_addressing_mode_default()`.
- `UsyncBotProfessionalType` with `wire()`, `debug()` and `usync_bot_professional_type_from_wire`. `UsyncSubprotocolError`.
- `UsyncDeviceSyncHint` with `usync_device_sync_hint_new`, `usync_device_sync_hint_with_device_hash`, `usync_device_sync_hint_with_timestamp`, `usync_device_sync_hint_with_expected_timestamp`, `usync_device_sync_hint_is_empty`.
- `UsyncUser` with `usync_user_from_jid`, `usync_user_from_phone`, `usync_user_from_username`, `usync_user_from_pn_jid`, `usync_user_with_id`, `usync_user_with_pn_jid`, `usync_user_with_phone`, `usync_user_with_known_lid`, `usync_user_with_device_sync`, `usync_user_with_persona_id`, `usync_user_with_username`, `usync_user_with_username_pin`, `usync_user_with_contact_type`, `usync_user_with_tc_token`.
- `UsyncProtocol` with `usync_protocol_kind`. `UsyncQuery` with `usync_query_new`, `usync_query_build_node`, `usync_query_build_info_query`. `UsyncQuerySpec` with `usync_query_spec_new`, `usync_query_spec_build`, `usync_query_spec_parse`.
- `UsyncProtocolState`, `UsyncContactResult`, `UsyncDeviceResult`, `UsyncDeviceListResult`, `UsyncKeyIndexResult`, `UsyncDevicesResult`, `UsyncStatusResult`, `UsyncTextStatusResult`, `UsyncDisappearingModeResult`, `UsyncBusinessResult`, `UsyncFeatureResult`, `UsyncBotPrompt`, `UsyncBotCommand`, `UsyncBotProfileResult`, `UsyncProtocolResult` with `usync_protocol_result_kind`, `UsyncUserResult` with `usync_user_result_protocol`, `UsyncResponse` with `parse_usync_response` and `usync_response_protocol_state`.
- `IsOnWhatsAppUser`, `IsOnWhatsAppQueryType`, `IsOnWhatsAppResult`, `IsOnWhatsAppSpec` with `is_on_whatsapp_new`, `is_on_whatsapp_build`, `is_on_whatsapp_parse`.
- `UsernameLookup`, `UsernameLookupUser`, `UsernameLookupSpec` with `username_lookup_new`, `username_lookup_build`, `username_lookup_parse`. Constants `USERNAME_MIN_LENGTH` and `USERNAME_MAX_LENGTH`.
- `UsyncTcTokenEntry`, `UserInfo`, `UserInfoSpec` with `user_info_new`, `user_info_with_tc_tokens`, `user_info_build`, `user_info_parse`.
- `UsyncLidMapping`, `UsyncDevice` with `usync_device_new`, `UserDeviceList`, `DeviceListResponse`, `UsyncDeviceHashEntry`, `DeviceListSpec` with `device_list_new`, `device_list_with_hashes`, `device_list_build`, `device_list_parse`, `complete_device_list_parse`, `LidQueryResponse`, `LidQuerySpec` with `lid_query_new`, `lid_query_build`, `lid_query_parse`, `usync_device_lists_from_response`, `usync_device_jids_from_response`.

## 25. AB props slice 8a

This section is slice 8a. It covers `iq/abprops.rs` and `iq/props.rs`. Item 7 in coverage.md pairs AB props and props stream reading with MEX response parse. The two halves split into slice 8a here and slice 8b for MEX response parse in `iq/mex.rs`. Generated MEX operations, unlisted operations and debug shapes stay out of both slices until a later item names them. Client dispatch, the props cache and the calls a client makes with a parsed result stay out. Nothing in this section needs a clock, randomness or a network call.

Stream reading is pinned in candidate form in section 25.6. The oracle stream spec walks wire bytes inside the result element. The candidate consumes the sibling node list of that element. The two forms make the same selection and give the same result on the same children. Wire marshal and stream byte decoding stay with parcel 1.

Named out parts for this slice are the byte stream forms over wire bytes, the attribute debug rendering inside the `BothCodes` and `NeitherCode` messages in section 25.1, and per-flag named accessors for catalog entries. The Rust consts are reached in the candidate by registry scoped lookup in section 25.2. Each out part is named again where it would otherwise apply.

### 25.1 Errors

`PropsParseError` has variants `UnexpectedTag { expected, actual }`, `MissingAttribute(name)`, `ZeroCode(name)`, `SamplingWeight(weight)`, `BothCodes(attrs)`, `NeitherCode(attrs)`, `Integer(kind)`, `Structure(inner)`, `Binary(message)`, `IncompleteGroupProperty`, `InvalidGroupCode` and `ConflictingGroupValues`. Codes are the variant names. Messages are `expected <{expected}>, got <{actual}>`, `missing {name} in prop`, `{name} must be >= 1`, `sampling_weight out of range (-10000..=10000): {weight}`, `prop has both config_code and event_code (attrs: {attrs})`, `prop has neither config_code nor event_code (attrs: {attrs})`, the section 2 integer kind message for `Integer`, the inner message for `Structure`, the payload for `Binary`, `incomplete group experiment property`, `invalid group experiment code` and `conflicting group experiment values`. Debug equals message for every variant.

The `Integer` payload is the parse kind token from section 2, one of `Empty`, `InvalidDigit`, `PosOverflow` or `NegOverflow`. The `Structure` payload is an `IqParseError` from section 3. Its message passes through. The `Binary` variant exists for parity with the oracle. No candidate form in this section produces it, because candidate inputs are decoded node trees. Stream byte failures belong to the parcel 1 codec.

The oracle renders the `BothCodes` and `NeitherCode` payloads with its attribute debug form. That rendering is out of scope for this parcel, like the section 3 diagnostic form. The candidate renders its own attribute list in place in the same message template. Sealed checks pin the code and the message up to `(attrs:` for those two variants.

### 25.2 Catalog types, lists and lookup

`AbPropType` has variants `Bool`, `Int`, `Float` and `Str`. `ab_prop_type_debug(type)` gives the variant name. `AbPropDefault` has variants `Bool(bool)`, `Int(i64)`, `Float(f64)` and `Str(str)`. `AbRegistry` has variants `Web`, `Group`, `Hybrid` and `Stale`. `ab_registry_wire(registry)` gives `web`, `group`, `hybrid` and `stale`. The first three name the oracle registry modules. `Stale` is a candidate tag for the section 25.2 stale list only.

`AbCatalogEntry` holds `registry`, `name` string, `code` u32, `value_type` and `default`. Every oracle entry pairs a value type with a default of the same kind. Codes and names are unique inside one registry module. The same name and code can appear in more than one registry because the hybrid registry repeats web entries.

The registry lists in oracle `ALL` order are `ab_catalog_web_all()` with 3025 entries, `ab_catalog_group_all()` with 17 entries and `ab_catalog_hybrid_all()` with 460 entries. `ab_catalog_all()` concatenates them in that order and gives 3502 entries. Cross registry duplicates stay in the combined list. Counts are `AB_CATALOG_WEB_COUNT` 3025, `AB_CATALOG_GROUP_COUNT` 17, `AB_CATALOG_HYBRID_COUNT` 460 and `AB_CATALOG_ALL_COUNT` 3502, all u32.

Const entries that sit outside the oracle `ALL` lists are historical API in the oracle. The candidate lists are `ab_catalog_web_historical()` with 47 entries, `ab_catalog_group_historical()` with 2 entries and `ab_catalog_hybrid_historical()` with 8 entries, each in oracle declaration order. `ab_catalog_historical()` concatenates them in web, group, hybrid order and gives 57 entries. `AB_CATALOG_HISTORICAL_COUNT` is 57.

`ab_props_stale()` gives the 90 entries of the stale module in `iq/props.rs`, in declaration order, each tagged `Stale`. `AB_PROPS_STALE_COUNT` is 90. `ab_props_watched()` gives the 40 entries of the `WATCHED` list in `iq/props.rs`, in list order, resolved to catalog entries. The first 38 carry registry `Web` and the last 2 carry registry `Stale`. `AB_PROPS_WATCHED_COUNT` is 40.

`ab_catalog_by_name(entries, name)` gives the first entry with that name, or absent. `ab_catalog_by_code(entries, code)` gives the first entry with that code, or absent. `ab_catalog_const(registry, name)` searches the registry `ALL` list first and then its historical list. `ab_catalog_const_by_code(registry, code)` does the same by code. A `Stale` registry argument to the const forms searches the stale list. Every other registry argument to a list form is taken as given.

### 25.3 Catalog fingerprints and provenance

`ab_catalog_entry_key(entry)` gives one string in the form `{registry wire}:{name}:{code}:{type debug}:{default render}`. The code renders decimal. The default renders as `true` or `false` for `Bool`, decimal for `Int`, the Rust debug form for `Float` (examples are `2.0` and `1.2000000476837158`) and the string value as itself for `Str`.

`ab_catalog_fingerprint(entries)` is a u64 FNV-1a hash. It starts at 14695981039346656037. For each entry in order it folds in the bytes of the entry key and then one newline byte. Each step XORs the byte into the hash and multiplies by 1099511628211 modulo 2^64. An empty list gives the starting value.

Candidate catalog tables are generated from the oracle files at the pin. The source files are `wacore/src/iq/abprops.rs` with sha256 `284e890071d42cc87fb31542e9eac3bbdf3a2a78f882b8c836f02449b9549c0d` and `wacore/src/iq/props.rs` with sha256 `51d6532d214f2d9775b454c7d6bda57782e90dfcaeaebb7453a43c58edff8220`. The generator is `tools/gen_ab_catalog.py` in this repository. It reads those files from the sibling oracle checkout and writes the candidate chunk files. Fingerprint checks in the sealed fixtures pin the generated tables against values the extractor reads from the oracle at runtime.

### 25.4 Experiment and sampling prop nodes

`PropsExperimentProp` holds `config_code` u32, `config_value` string and `config_expo_key` option u32. `experiment_prop_to_node(prop)` builds a `prop` node. Attributes in order are `config_code`, `config_value` and `config_expo_key` when present. `parse_experiment_prop(node)` fails with `PropsParseError`. A tag other than `prop` gives `UnexpectedTag` with expected `prop`. Attribute `config_code` is required. Absent gives `MissingAttribute` for `config_code`. A present bad u32 gives `Integer`. A value of 0 gives `ZeroCode` for `config_code`. Attribute `config_value` is required next. Absent gives `MissingAttribute` for `config_value`. Attribute `config_expo_key` reads as an optional u32. Absent, bad digit and overflow all give absent with no error.

`SamplingProp` holds `event_code` u32 and `sampling_weight` i32. `sampling_prop_to_node(prop)` builds a `prop` node with attributes `event_code` then `sampling_weight`. `parse_sampling_prop(node)` fails with `PropsParseError`. A tag other than `prop` gives `UnexpectedTag` with expected `prop`. Attribute `event_code` is required, parses as u32 and must be at least 1, with the same failures as `config_code` under its own name. Attribute `sampling_weight` is required next. Absent gives `MissingAttribute` for `sampling_weight`. A present bad i32 gives `Integer`. A value outside -10000 to 10000 inclusive gives `SamplingWeight` with that value.

`AbPropConfig` has variants `Experiment(PropsExperimentProp)` and `Sampling(SamplingProp)`. `ab_prop_config_to_node(config)` builds the matching node. `parse_ab_prop_config(node)` fails with `PropsParseError`. A tag other than `prop` gives `UnexpectedTag` with expected `prop`. Presence of `config_code` and of `event_code` then decides the branch. Both present gives `BothCodes`. Config only gives the experiment parse. Event only gives the sampling parse. Neither present gives `NeitherCode`. Branch parse failures pass through.

Integer reads in this section are Rust parses under section 2. A leading `+` passes for both u32 and i32. Empty text, bad digits and overflow give `Integer` with the matching kind. The i32 overflow kind is `PosOverflow` above the max and `NegOverflow` below the min.

### 25.5 Props response node

`PropsExperimentEntry` holds `code` u32 and `value` string. `PropsResponse` holds `ab_key` option string, `hash` option string, `refresh` option u32, `refresh_id` option u32, `delta_update` bool and `experiment_props` list of entries.

`props_response_to_node(response)` builds a `props` node. Attributes in order are `protocol` set to `1`, `ab_key` when present, `hash` when present, `refresh` when present, `refresh_id` when present and `delta_update` always as `true` or `false`. Children are one `prop` node per entry in order, each with `config_code` and `config_value`. No expo key is written.

`parse_props_response(node)` fails with `PropsParseError`. A tag other than `props` gives `UnexpectedTag` with expected `props`. Attributes `ab_key` and `hash` read as optional strings. Attributes `refresh` and `refresh_id` read as optional u32. Absent, bad digit and overflow give absent with no error. `delta_update` is true only when the attribute equals `true`. Each `prop` child then reads in order. A child joins the entry list only when `config_code` is present and parses as u32 above 0 and `config_value` is present. Every other child is skipped with no error, sampling props included. Non `prop` children and child content never matter.

### 25.6 Props spec build, tree parse and stream consume

`PROPS_NAMESPACE` is `abt` and `PROPS_PROTOCOL_VERSION` is `1`. `PropsSpec` holds `hash` option string, `refresh_id` option u32 and `retain` option list of u32. `props_spec_new()` starts with all absent. `props_spec_with_hash(hash)` sets the hash. `props_spec_with_refresh_id(refresh_id)` sets the refresh id. `props_spec_retaining(spec, codes)` gives a new spec with the retain list set to the given codes. A present retain list keeps only entries whose code is in the list. An empty retain list keeps nothing.

`props_spec_build(spec)` is an `InfoQuery` get in namespace `abt` to the empty PN JID. Its content is one `props` node. Attributes in order are `protocol` set to `1`, `hash` when present and `refresh_id` when present.

`props_spec_parse(spec, node)` fails with `PropsParseError`. The first `props` child is required. A missing child gives `Structure` wrapping `MissingChild` for tag `props`. The child parses by section 25.5. When the retain list is present the parsed entries are filtered by it. The result is the filtered response.

`props_spec_consume(spec, siblings)` is the stream consume form over a sibling list. It fails with `PropsParseError`. Siblings walk in order. A sibling whose tag is not `props` is skipped. The first `props` sibling wins and later siblings are ignored. No `props` sibling gives `Structure` wrapping `MissingChild` for tag `props`. Header attributes read as in section 25.5. Each `prop` child of that node then reads in order with the section 25.5 selection, plus the retain filter when present. The result matches the tree parse on the same response.

### 25.7 Group props spec

`GroupPropsResponse` holds `hash` option string and `experiment_props` list of entries. `GroupPropsSpec` holds `group` JID. `group_props_new(group)` constructs it.

`group_props_build(spec)` is an `InfoQuery` get in namespace `abt` to the empty PN JID. Its content is one `props` node with the single attribute `group` set to the rendered group JID. No protocol attribute is written.

`group_props_parse(spec, node)` fails with `PropsParseError`. The first `props` child is required. A missing child gives `Structure` wrapping `MissingChild` for tag `props`. Attribute `hash` reads as an optional string. Each `prop` child then reads in order. A child with neither `config_code` nor `config_value` is skipped. A child with both reads the code as u32. A bad digit or overflow gives `Integer`. A code of 0 gives `InvalidGroupCode`. A child with exactly one of the two attributes gives `IncompleteGroupProperty`. Entries collect in first occurrence order. A repeat with the same value is ignored. A repeat with a different value gives `ConflictingGroupValues`. Non `prop` children are ignored.

### 25.8 Candidate API additions

All in namespace `parcel8_iq_stanza`.

- `PropsParseError` with `code()`, `message()` and `debug()`.
- `AbPropType` with `ab_prop_type_debug`. `AbPropDefault`, `AbRegistry` with `ab_registry_wire`, `AbCatalogEntry`.
- Catalog lists `ab_catalog_web_all`, `ab_catalog_group_all`, `ab_catalog_hybrid_all`, `ab_catalog_all`, `ab_catalog_web_historical`, `ab_catalog_group_historical`, `ab_catalog_hybrid_historical`, `ab_catalog_historical`, `ab_props_stale`, `ab_props_watched`. Constants `AB_CATALOG_WEB_COUNT`, `AB_CATALOG_GROUP_COUNT`, `AB_CATALOG_HYBRID_COUNT`, `AB_CATALOG_ALL_COUNT`, `AB_CATALOG_HISTORICAL_COUNT`, `AB_PROPS_STALE_COUNT`, `AB_PROPS_WATCHED_COUNT`, `PROPS_NAMESPACE`, `PROPS_PROTOCOL_VERSION`.
- `ab_catalog_by_name`, `ab_catalog_by_code`, `ab_catalog_const`, `ab_catalog_const_by_code`, `ab_catalog_entry_key`, `ab_catalog_fingerprint`.
- `PropsExperimentProp` with `experiment_prop_to_node`, `parse_experiment_prop`. `SamplingProp` with `sampling_prop_to_node`, `parse_sampling_prop`. `AbPropConfig` with `ab_prop_config_to_node`, `parse_ab_prop_config`.
- `PropsExperimentEntry`, `PropsResponse` with `props_response_to_node`, `parse_props_response`.
- `PropsSpec` with `props_spec_new`, `props_spec_with_hash`, `props_spec_with_refresh_id`, `props_spec_retaining`, `props_spec_build`, `props_spec_parse`, `props_spec_consume`.
- `GroupPropsResponse`, `GroupPropsSpec` with `group_props_new`, `group_props_build`, `group_props_parse`.

## 26. MEX response parse slice 8b

This section is slice 8b. It covers `iq/mex.rs`, the MEX GraphQL response parse, the detailed retry hints, the direct response JSON parse and the query spec build. Item 7 in coverage.md pairs AB props and props stream reading with MEX response parse. Slice 8a covered the AB props half in section 25. This slice covers the MEX half. Generated MEX operations, unlisted operations and debug shapes stay out. Client dispatch and the calls a client makes with a parsed result stay out. Nothing in this section needs a clock, randomness or a network call.

Named out parts for this slice are the generated operation tables, the warn log line in section 26.8, the serde_json diagnostic text inside `Json` errors in section 26.1, raw DEL bytes in JSON strings in section 26.3, and backoff tokens whose exact sub-second value lands on a half nanosecond in section 26.6. Each out part is named again where it would otherwise apply.

### 26.1 Errors

`MexQueryError` has variants `MissingResult`, `InvalidContent`, `Json(message)` and `Fatal(MexFatalError)`. Codes are the variant names. Messages are `Missing <result> node in MEX response` for `MissingResult`, `MEX result node content is not binary or string` for `InvalidContent`, the payload for `Json` and for `Fatal` the fatal message from section 26.2. Debug is the bare variant name for `MissingResult` and `InvalidContent`, `Fatal(...)` with the section 26.2 debug form inside for `Fatal`, and `Json("...")` with the quoted payload for `Json`.

The `Json` payload text is out of scope for this parcel, like the section 3 diagnostic form. The candidate payload is the `std.json` Bad format text for the failure. Sealed checks pin the `Json` code only for those cases. They do not pin the payload, the message or the debug text.

`MexFatalError` holds `query` string, `code` i32 and `message` string. Its message is `MEX fatal error (query={query}, code={code}): {message}`. Its debug is `MexFatalError { query: "...", code: {code}, message: "..." }` with the quoted string form from section 2 for both strings.

`MexDetailedQueryError` holds `inner` as a `MexQueryError`, `backoff` as an option `MexDuration` and `retryable` as an option bool. Its code, message and debug delegate to the inner error. The retry hints are absent on every non-fatal inner error.

`MexNanos` is a refinement type over u32 with values below 1000000000. `MexDuration` holds `secs` u64 and `nanos` as `MexNanos`. `mex_duration_new(secs, nanos)` gives a duration, or absent when nanos is 1000000000 or more. `mex_duration_zero()` gives the zero duration.

### 26.2 Doc, error types and fatal selection

`MexDoc` holds `name` string and `id` string. `MEX_NAMESPACE` is `w:mex`. `MEX_DEFAULT_ERROR_CODE` is 500.

`MexErrorExtensions` holds `error_code` option i32, `is_summary` option bool, `is_retryable` option bool and `severity` option string. `MexGraphQLError` holds `message` string and `extensions` option extensions. `error_code()` on the error gives the extension code or absent. `is_summary()` is true only when the extension summary flag is present and true. `has_error_code()` is true when `error_code()` is present.

`MexResponse` holds `data` as an option `std.json.Value` and `errors` as an option list of `MexGraphQLError`. `has_data()` is true when data is present. `has_errors()` is true when the errors list is present and non-empty. `fatal_error()` selects from the errors list in this order. The first error with summary true wins. Else the first error with a code wins. Else the first error wins. An absent or empty list gives absent.

### 26.3 Response JSON decode

The candidate parses the payload bytes as one JSON document. Unpaired surrogates in strings or keys fail the document parse. A syntax failure, trailing tokens after the document, a root that is not an object, or nesting past the document limit gives `Json`. The candidate limit is 127 levels counting the root object. Nesting past that gives `Json`. A raw DEL byte inside a JSON string fails the candidate document parse. The oracle accepts a raw DEL byte. The escaped form in a string parses in both. That raw byte case is out, with the other `Json` text cases in section 26.1.

Object fields read in document order at every level below. A repeated known field gives `Json` before its repeated value reads. That rule holds even when the first value was null. Unknown fields are skipped with no type check on the value. Repeats of unknown fields are allowed. A skipped number token past the f64 range is accepted.

The top object fields are `data` and `errors`. A `data` field with null or absent gives absent data. Any other `data` value converts by section 26.4. An `errors` field with null or absent gives absent errors. An array value parses each element by the error rules below. Any other kind gives `Json`.

Each error element must be an object. Its `message` field must be a string. Null and every other kind give `Json`. A missing message field gives `Json` after the object fields read. Its `extensions` field with null gives absent extensions. An object value parses by the extension rules below. Any other kind gives `Json`.

The extensions object fields are `error_code`, `is_summary`, `is_retryable`, `severity` and, in the raw mode of section 26.5, `backoff_sec`. An `error_code` field with null gives absent. An integer token that fits i32 gives that value. A float token, a string, a bool, an array, an object and an integer outside i32 give `Json`. An `is_summary` or `is_retryable` field with null gives absent. A bool gives that value. Any other kind gives `Json`. A `severity` field with null gives absent. A string gives that value in the direct mode of section 26.7. In the raw mode the string is validated and then dropped. Any other kind gives `Json`. In the raw mode a `backoff_sec` field accepts any value. Its raw token text is kept, and a repeat keeps the last value. In the direct mode `backoff_sec` is an unknown field.

### 26.4 Data values

The candidate converts a document node to a `std.json.Value`. Null, bool and string nodes keep their value with escapes resolved. Array nodes convert element by element. Object nodes render in byte-sorted key order. A repeated key keeps the last value.

A number node renders from its token text. An integer token that fits i64 when negative, or u64 when positive, renders as the decimal form of that value. The token `-0` renders `-0.0`. Any other token parses as f64. A non-finite f64 gives `Json`. A finite f64 renders as the candidate JSON encoder renders it. Integral values carry `.0` (examples are `100.0`, `1.5` and `1e+30`).

### 26.5 Result node and plain parse

`mex_parse_response(doc, response)` fails with `MexQueryError`. The first `result` child is required. A missing child gives `MissingResult`. Bytes content gives the payload bytes. String content gives its UTF-8 bytes. Empty content and node content give `InvalidContent`. The payload then decodes by section 26.3 in raw mode.

A decoded non-empty errors list fails the parse. The failure is `Fatal` with the selected error from section 26.2. Its code is the selected extension code, or 500 when absent. Its query is the doc name. Its message is the selected error message. A decoded response with no errors list, a null errors field, or an empty errors list succeeds. The result data is the decoded data. The result errors are present as an empty list when an array field was present, and absent otherwise. Severity never survives this parse.

### 26.6 Detailed parse and backoff conversion

`mex_detailed_parse_response(doc, response)` fails with `MexDetailedQueryError` and otherwise matches section 26.5. A `MissingResult`, `InvalidContent` or `Json` failure wraps the inner error with backoff and retryable both absent. A fatal failure carries hints from the selected error only. The retryable hint is the selected extension flag as sent, absent when the flag or the extensions are absent. The backoff hint converts the selected raw `backoff_sec` token by these rules.

An absent token gives absent. A token whose first byte is not an ASCII digit gives absent. That covers negative numbers and string, bool, null, object and array tokens. A digit-first token that parses as u64 gives that many seconds when non-zero, and absent when zero. A digit-first token that fails the u64 parse parses as f64. A non-finite f64, a negative f64, or an f64 at or past 2^64 gives absent. Otherwise the whole seconds are the truncated value. The sub-second nanos are the fractional part scaled by 1000000000, plus 0.5, truncated. A result of 1000000000 carries one second into the whole part. A total of zero gives absent. The candidate computes the scaled fraction in f64 arithmetic. A token whose exact product lands on a half nanosecond can differ from the oracle by one nanosecond. No sealed case pins such a token.

### 26.7 Direct response JSON parse

`mex_response_parse_json_bytes(bytes)` fails with `MexQueryError` and decodes by section 26.3 in direct mode. There is no result node and no fatal conversion. The errors list is kept as sent. A null or absent errors field gives absent. Severity is kept. A `backoff_sec` extensions field is unknown and follows the skipped field rules. The only failure kind is `Json`.

### 26.8 Query spec build, spec parses and the stale predicate

`MexQuerySpec` holds `doc` and `payload` string. `mex_query_new(doc, variables)` takes a `std.json.Value` and sets the payload to `{"variables":<encode>}` in compact form with no spaces. `mex_query_build(spec)` is an `InfoQuery` get in namespace `w:mex` to the empty PN JID. Its content is one `query` node with the single attribute `query_id` set to the doc id and bytes content holding the payload. `mex_query_parse(spec, response)` is section 26.5 with the spec doc.

`MexDetailedQuerySpec` holds `inner`. `mex_detailed_new(spec)` wraps a plain spec. `mex_detailed_into_inner(spec)` gives the inner spec. `mex_detailed_doc(spec)` gives the inner doc. `mex_detailed_build(spec)` builds the same IQ as the inner spec. `mex_detailed_parse(spec, response)` is section 26.6 with the inner doc.

The oracle logs a warn line when a fatal message looks like a stale persisted query. The candidate emits no log line. The predicate itself is pinned. `mex_looks_like_stale_persisted_query(message)` is true when the message contains any of `doc_id`, `persistedquery`, `persisted query`, `document not found` or `unknown query` as an ASCII case-insensitive substring. Only ASCII letters fold case. Every other byte compares as itself.

### 26.9 Candidate API additions

All in namespace `parcel8_iq_stanza`.

- `MexQueryError`, `MexFatalError` and `MexDetailedQueryError` with `code()`, `message()` and `debug()`. `MexDetailedQueryError` also has `query_error()`, `backoff()` and `retryable()`.
- `MexNanos`, `MexDuration` with `mex_duration_new` and `mex_duration_zero`. Constants `MEX_NAMESPACE` and `MEX_DEFAULT_ERROR_CODE`.
- `MexDoc`, `MexErrorExtensions`, `MexGraphQLError` with `error_code()`, `is_summary()` and `has_error_code()`. `MexResponse` with `has_data()`, `has_errors()` and `fatal_error()`.
- `mex_parse_response`, `mex_detailed_parse_response`, `mex_response_parse_json_bytes`.
- `MexQuerySpec` with `mex_query_new`, `mex_query_build`, `mex_query_parse`. `MexDetailedQuerySpec` with `mex_detailed_new`, `mex_detailed_into_inner`, `mex_detailed_doc`, `mex_detailed_build`, `mex_detailed_parse`.
- `mex_looks_like_stale_persisted_query`.

## 27. Bot list and business profile slice 9a

This section is slice 9a. It covers `iq/bot.rs` and `iq/business.rs`. Item 8 in coverage.md pairs bot list, business profile and contextual contracts. This slice covers the bot list and business profile halves. Contextual contracts (`iq/contextual.rs` and `iq/contextual_tests.rs`) are slice 9b. Client dispatch and the calls a client makes with a parsed result stay out. Nothing in this section needs a clock, randomness or a network call.

Named out parts for this slice are the serde forms of the business profile records in section 27.6, the `Downloadable` trait itself in section 27.5, the `IqSpec` trait methods other than the two catalog attribute lists in section 27.8, the serde_json diagnostic text inside `InvalidJson` errors in section 27.1, number tokens past the f64 range inside a hatch payload in section 27.5, and the private valid URL helper in section 27.5 as a direct call. Each out part is named again where it would otherwise apply.

### 27.1 Errors

`BotBinaryError` has variants `MissingAttr(name)` and `Jid(JidError)`. Codes are the variant names. Messages are `Missing required attribute: {name}` and `JID parsing error: {inner message}`. Debug is `MissingAttr("...")` with the quoted string form from section 2 and `Jid(...)` with the section 2 JID debug form inside.

`ProtocolNodeError` in section 22.1 gains the variant `Binary(BotBinaryError)` in this slice. Its code is `Binary`. Its message is the inner message. Its debug is `Binary(...)` with the `BotBinaryError` debug form inside. No parse in section 22 constructs it.

`BotParseError` has variants `MissingAttribute { tag, attribute }`, `MissingDefault`, `MissingBhash`, `Structure(IqParseError)`, `Binary(BotBinaryError)` and `Node(ProtocolNodeError)`. Codes are the variant names. Messages are `<{tag}> is missing the {attribute} attribute` for `MissingAttribute`, `<bot v="2"> is missing its <default> child` for `MissingDefault`, `<bot v="3"> is missing the bhash attribute` for `MissingBhash`, and the inner message for the last three variants. Debug is the struct form with quoted strings for `MissingAttribute`, the bare variant name for `MissingDefault` and `MissingBhash`, and `Structure(...)`, `Binary(...)` and `Node(...)` with the inner debug form inside for the last three variants.

`HatchMetadataError` has variants `InvalidJson(message)`, `NonObjectPayload`, `UnsupportedVersion(option i64)`, `InvalidPayload` and `MissingOpKey`. Codes are the variant names. Messages are `hatch metadata payload is not valid JSON: {message}` for `InvalidJson`, `hatch metadata payload root must be a JSON object` for `NonObjectPayload`, `unsupported hatch metadata version: {option debug}` for `UnsupportedVersion`, `hatch metadata event envelope is missing an object payload` for `InvalidPayload`, and `hatch metadata event envelope is missing a non-empty event name` for `MissingOpKey`. Debug is the bare variant name for `NonObjectPayload`, `InvalidPayload` and `MissingOpKey`, `UnsupportedVersion(Some({n}))` or `UnsupportedVersion(None)` for `UnsupportedVersion`, and `InvalidJson("...")` with the quoted payload for `InvalidJson`.

The `InvalidJson` payload text is out of scope for this parcel, like the section 26.1 `Json` payload. The candidate payload is the `std.json` Bad format text for the failure. Sealed checks pin the `InvalidJson` code only for those cases. They do not pin the payload, the message or the debug text.

`BusinessProfileUpdateError` has variants `Empty`, `TooManyWebsites { count }`, `InvalidBusinessHourTime { day, field, value }`, `MismatchedBusinessHourMode { day, mode, expectation }`, `IncompleteBusinessHourRange { day }` and `InvalidCoordinate { axis, value, limit }`. Codes are the variant names. Messages are `business profile update is empty` for `Empty`, `business profile accepts at most 2 websites, got {count}` for `TooManyWebsites`, `{day} {field} {value} is not a minute of the day (must be < 1440)` for `InvalidBusinessHourTime`, `{day} is {mode}, which {expectation}` for `MismatchedBusinessHourMode`, `{day} has only one of open_time and close_time` for `IncompleteBusinessHourRange`, and `{axis} {value} is not a finite coordinate within ±{limit}` for `InvalidCoordinate`. The day and mode in messages are wire strings. Coordinate values in messages render by the rule in section 27.7. Debug is the derived struct form with quoted strings and the section 27.7 debug rendering for the f64 fields.

### 27.2 Bot and business wire enums

`BotListVersion` wires are `2` for `V2` and `3` for `V3`. Any other string, empty string included, is kept in `Other(s)`. `bot_list_version_from_wire(s)` always succeeds. `wire()` returns the canonical wire for the named variants and the payload for `Other`. `debug()` is the variant name for the named variants and the tuple form with the quoted payload for `Other`.

`BotSectionType` wires are `all`, `category` and `featured`. The fallback and accessors follow the version rules. The constructor is `bot_section_type_from_wire(s)`.

`BotSectionDisplayType` wires are `hidden`, `hscroll`, `hscroll_icebreakers`, `hscroll_large`, `hscroll_small` and `listview`. The fallback and accessors follow the version rules. The constructor is `bot_section_display_type_from_wire(s)`.

`BotThemeMode` wires are `dark` and `light`. The fallback and accessors follow the version rules. The constructor is `bot_theme_mode_from_wire(s)`.

`DayOfWeek` wires are `sun`, `mon`, `tue`, `wed`, `thu`, `fri` and `sat` for `Sunday` through `Saturday`. Any other string, empty string included, is kept in `Other(s)`. The constructor is `day_of_week_from_wire(s)`. `wire()` and `debug()` follow the version rules.

`BusinessHourMode` wires are `open_24h`, `specific_hours` and `appointment_only`. The fallback and accessors follow the version rules. The constructor is `business_hour_mode_from_wire(s)`.

`CatalogNonceStatus` wires are `Success` and `RecoveryRequired`. There is no fallback variant. `catalog_nonce_status_from_wire(s)` returns an option, absent for unknown strings. `wire()` and `debug()` return the canonical wire and the variant name.

`HatchSecureMediaType` wires are `image` and `video`. There is no fallback variant. `hatch_secure_media_type_from_wire(s)` returns an option, absent for unknown strings. `wire()` and `debug()` return the canonical wire and the variant name.

Constants are `BOT_IQ_NAMESPACE` at `bot`, `BOT_LIST_REQUEST_VERSION` at `2`, `MUSE_BOT_USER` at `1807055946647697` and `BUSINESS_PROFILE_MAX_WEBSITES` at 2.

### 27.3 Bot theme, entry, section, default and list nodes

Text reads in this section follow one helper. String content gives its string. Bytes content gives its text when the bytes are valid UTF-8, and absent otherwise. Empty content and node content give absent. A text child read takes the first child with the tag, then that helper.

`BotTheme` holds `mode`, `background` option, `primary_text` option and `secondary_text` option, in that order. `bot_theme_to_node(theme)` builds a `theme` node. Its only attribute is `mode`. Its content is a nodes content holding the present text fields in the order `background`, `primary_text`, `secondary_text`, each as a child with string content. The nodes list is present even when no field is present. `parse_bot_theme(node)` fails with `BotParseError`. It reads `mode` through the optional attribute helper. A missing attribute gives `MissingAttribute` with tag `theme` and attribute `mode`. The mode maps through section 27.2. The three text fields then read as text children. The parse does not check the node tag.

`BotListEntry` holds `jid`, `persona_id`, `card_title` option, `count` option u64 and `themes` list, in that order. `bot_entry_new(jid, persona_id)` has the other fields absent or empty. `bot_entry_to_node(entry)` builds a `bot` node. Attributes in order are `jid` with the rendered JID, `persona_id`, then `card_title` when present, then `count` in decimal when present. Themes become children only when the list is non-empty. With no themes the node has no content. `parse_bot_entry(node)` fails with `BotParseError` and reads in this order. The `jid` attribute reads first as a required JID. A missing attribute gives `Binary` with `MissingAttr`. An unreadable value gives `Binary` with `Jid`. The `persona_id` attribute reads next as an optional string. A missing attribute gives `MissingAttribute` with tag `bot` and attribute `persona_id`. Then `card_title` reads as an optional string and `count` reads as an optional u64. A missing, bad or overflowing count gives absent. Then every `theme` child parses in order. The first theme failure fails the whole parse. The parse does not check the node tag.

`BotListSection` holds `name` option, `section_type`, `display_type` option and `bots` list, in that order. `bot_section_to_node(section)` builds a `section` node. Attributes in order are `type`, then `name` when present, then `display_type` when present. Its content is a nodes content holding one `bot` node per entry. The nodes list is present even when the bot list is empty. `parse_bot_section(node)` fails with `BotParseError`. It reads `type` first through the optional attribute helper. A missing attribute gives `MissingAttribute` with tag `section` and attribute `type`. The name and display type then read as optionals. Every `bot` child then parses in order. The first entry failure fails the whole parse. The parse does not check the node tag.

`BotDefault` holds `jid` and `persona_id`, in that order. `bot_default_new(jid, persona_id)` constructs it. `bot_default_to_node(entry)` builds a `default` node with attributes `jid` then `persona_id` and no content. `parse_bot_default(node)` fails with `ProtocolNodeError`. A wrong tag gives `UnexpectedTag` with expected `default` and the actual tag. The `jid` field then reads through the optional JID helper. Absent or unreadable gives `MissingAttribute` with name `jid`. The `persona_id` field then reads as a required string. A missing attribute gives `Binary` with `MissingAttr`.

`BotList` holds `version`, `bhash` option, `default_bot` option and `sections` list, in that order. `bot_list_to_node(list)` builds a `bot` node. Attributes in order are `v` with the version wire, then `bhash` when present. Its content is a nodes content holding the default node first when present, then one `section` node per section. The nodes list is present even when there are no children. `parse_bot_list(node)` fails with `BotParseError` and reads in this order. The `v` attribute reads first through the optional attribute helper. A missing attribute gives `MissingAttribute` with tag `bot` and attribute `v`. The version maps through section 27.2. The first `default` child then parses when present. A default failure gives `Node` with the parse error. The `bhash` attribute then reads as an optional string. Then the version rule runs. Version `V2` with no default bot gives `MissingDefault`. Version `V3` with no bhash gives `MissingBhash`. Any other version passes this step with either field absent. Every `section` child then parses in order. The first section failure fails the whole parse. The parse does not check the node tag.

`bot_list_flatten(list)` gives every section bot in section order. When a default bot is present and no section bot has an equal JID, a new entry from the default bot goes first. JID equality follows section 2. `bot_list_default_jid(list)` gives the default bot JID or absent.

### 27.4 Bot list spec and Muse helpers

`GetBotListSpec` holds no fields. `get_bot_list_new()` constructs it. `get_bot_list_build(spec)` is `iq_get(BOT_IQ_NAMESPACE, empty PN, Nodes([child]))`. The child has tag `bot`, one attribute `v` set to `BOT_LIST_REQUEST_VERSION`, and no content. `get_bot_list_parse(spec, response)` fails with `BotParseError`. It reads the required `bot` child of the given node through section 6. A missing child gives `Structure` with a missing child error for tag `bot`. It then parses that child by section 27.3.

`muse_bot_jid()` gives the JID with user `MUSE_BOT_USER` on server `Bot`. `is_muse_bot_jid(jid)` is true only when the server is `Bot` and the user is `MUSE_BOT_USER`.

### 27.5 Hatch profile and identity update

`HatchBotProfile` holds `name` option and `profile_thumb` option. `hatch_bot_profile_parse_ab_prop(raw)` gives an option profile and never fails an option of its own. An empty raw string gives absent before any parse. The raw string then parses as one JSON document. A parse failure gives absent. A root that is not an object gives absent. Each field reads independently. A field with a string value whose trimmed form is non-empty keeps the value as sent. A missing field, a non-string field and a whitespace only string each give absent for that field. Both fields absent gives absent. Otherwise the profile is present.

A JSON field read in this section takes the last value for a repeated key in an object. An integer read succeeds only for an integer token in range. A float token, a string token, a bool token, an array, an object and the token `-0` each give absent for an i64 or u64 read. The `-0` token reads as a float in the oracle, so its integer reads are absent on both sides.

`HatchSecureMediaType` is section 27.2. `HatchSecureMedia` holds `media_type`, `direct_path`, `media_key`, `file_enc_sha256`, `file_sha256`, `mime_type` option, `sidecar_b64` option, `file_length` option u64 and `static_url` option, in that order. `HatchMediaKind` has variants `Image` and `Video`. `hatch_secure_media_app_info(media)` gives `Image` for an image media type and `Video` for a video media type. The `Downloadable` trait itself is out. These accessors pin the two values the trait returns for this type.

`HatchSecureMediaVariant` holds `variant` string and `media`. `HatchIdentityUpdate` holds `name` option, `secure_image` option, `secure_video_variants` list, `timestamp_ms` option i64, `seq` option i64 and `session_id` option, in that order. The variant list is sorted by variant name, as the oracle map orders it. A repeated variant name replaces the earlier media. The candidate `parse_hatch_secure_media` step is private. The valid URL helper is private in the oracle and stays private here. Its rule runs inside the media parse.

`parse_hatch_identity_update(data, fallback_timestamp_ms)` fails with `HatchMetadataError` and otherwise gives an option update. The data parse to one JSON document runs first. A bad UTF-8 byte sequence, a syntax failure and trailing tokens after the document give `InvalidJson`. A number token past the f64 range anywhere in the payload is out as named in the section head. The candidate keeps such a token as a number and reads the fields around it. A root that is not an object gives `NonObjectPayload`. Then the envelope reads run in this order.

1. A `payload` object whose `method` string is `ideas.execute.record` gives absent. This step runs before the version check.
2. The `version` field reads as an i64. A value other than 1 gives `UnsupportedVersion` with that option.
3. A `type` string of `req` or `res` gives absent.
4. The `payload` field must be an object. Any other value gives `InvalidPayload`.
5. The `event` field must be a non-empty string. Any other value gives `MissingOpKey`.
6. An event other than `identity.updated` gives absent.
7. The inner `payload` field of the envelope must be an object. Any other value gives absent.

The name reads from the inner object. A string value whose trimmed form is non-empty keeps the value as sent. Any other value gives absent. The avatar reads from the inner `avatar` object. The secure image reads through the media parse. The variant list reads the `secure_video_variants` array. An entry that is not an object is skipped. An entry with a missing or empty `variant` string is skipped. An entry whose `media` fails the media parse is skipped. When the name is absent, the secure image is absent and the variant list is empty, the result is absent. Otherwise the timestamp reads from the envelope `ts_ms` field as an i64, or the fallback when that read is absent. The `seq` field reads from the envelope as an i64. The `session_id` field reads from the inner object as a non-empty string. A whitespace only session id is kept.

The media parse reads one object. The `media_type` field must be a string that parses by section 27.2. Any other value gives absent for the whole media. The `direct_path` field must be a non-empty string. The three fields `media_key_b64`, `file_enc_sha256_b64` and `file_sha256_b64` must each be a non-empty string holding standard base64 with canonical padding. Standard alphabet only counts. A bad character, a missing pad and non-zero trailing bits each give absent for the whole media. Each decoded value must be exactly 32 bytes. Any other length gives absent for the whole media. The `mime_type` and `sidecar_b64` fields read as non-empty strings. Their text is kept as sent without a decode check. The `file_length` field reads as a u64. The `url` field reads as a non-empty string. It is kept as the static URL only when it passes this rule. The string starts with `https://`. The rest splits at the first `/` into a host and a path. The host ends with `.whatsapp.net`. The part before that suffix is non-empty and holds only lowercase letters, digits, `.` and `-`. Any other shape gives absent for the URL alone.

### 27.6 Business profile read

The serde forms of `BusinessProfile`, `BusinessHours`, `BusinessHoursConfig` and `BusinessCategory` are out. The structs and their node forms are pinned. No sealed case reads a serde form.

`BusinessCategory` holds `id` and `name`. `BusinessHoursConfig` holds `day_of_week`, `mode`, `open_time` option u32 and `close_time` option u32, in that order. `business_hours_config_new(day_of_week, mode)` has both times absent. `business_hours_config_with_hours(day_of_week, mode, open_time, close_time)` has both times present. `BusinessHours` holds `timezone` option and `business_config` option list. `BusinessProfile` holds `wid` option JID, `description`, `email` option, `website` list, `categories` list, `address` option and `business_hours`, in that order.

`BusinessProfileSpec` holds `jid`. `business_profile_new(jid)` constructs it. `business_profile_build(spec)` is `iq_get("w:biz", empty PN, Nodes([child]))`. The child has tag `business_profile` and one attribute `v` set to `244`. Its content is a nodes content holding one `profile` child. The `profile` child has one attribute `jid` with the rendered spec JID and no content.

`business_profile_parse(spec, response)` gives an option profile and never fails. Reads run in this order. The first `business_profile` child of the given node is required for a present result. Absent gives absent. Its first `profile` child is then required. Absent gives absent. The `wid` reads from the `jid` attribute of the profile node. An absent or unreadable value gives absent. The `description` reads through the text child rule of section 27.3. An absent or unreadable child gives the empty string. The `address` and `email` fields read the same way as optionals. Every `website` child with a readable text joins the website list in order. Unreadable website children are skipped. The categories read from the first `categories` child. Absent gives an empty list. Each `category` child needs an `id` attribute. A category with no id is skipped whole. Its name reads through the text rule. An unreadable name gives the empty string. The business hours read from the first `business_hours` child. Absent gives both fields absent. Present reads `timezone` as an optional attribute. Each `business_hours_config` child needs both `day_of_week` and `mode` attributes. A config missing either attribute is skipped whole. The day and mode map through section 27.2. Each time reads as a Rust u32. A missing, bad or overflowing value gives absent for that time. The config list is present only when at least one config was kept. An empty kept list gives absent, not a present empty list.

### 27.7 Business profile update

`BusinessHoursUpdate` holds `timezone` option, `note` option and `config` list. `BusinessProfileUpdate` holds `address` option, `latitude` option f64, `longitude` option f64, `description` option, `email` option, `websites` option list, `categories` option list and `business_hours` option, in that order. Every field starts absent in the oracle default form. The candidate constructs the struct with fields directly.

Coordinate text renders by the Rust f64 display rule. A finite value renders in plain decimal with no exponent. An integral value renders with no fraction part. The value `-0` renders for negative zero. NaN renders as `NaN`, positive infinity as `inf` and negative infinity as `-inf`. Coordinate debug text renders by the Rust f64 debug rule. An integral value carries `.0`. A value whose magnitude needs an exponent renders with one, such as `1e30` and `1e-7`.

`business_profile_update_new(update)` fails with `BusinessProfileUpdateError`. Validation runs in this order, and the first failure wins.

1. An update with every field absent gives `Empty`. A present business hours update counts as present even when its config list is empty.
2. A websites list longer than `BUSINESS_PROFILE_MAX_WEBSITES` gives `TooManyWebsites` with the list length.
3. A present latitude outside the closed range -90 to 90 gives `InvalidCoordinate` with axis `latitude` and limit 90. A NaN latitude fails this step.
4. A present longitude outside the closed range -180 to 180 gives `InvalidCoordinate` with axis `longitude` and limit 180.
5. Each hours config reads in list order. For one config, a present `open_time` at or past 1440 gives `InvalidBusinessHourTime` with field `open_time`. Then a present `close_time` at or past 1440 gives the same error with field `close_time`. Then the pairing rule runs.

The pairing rule reads the two times first. Exactly one present gives `IncompleteBusinessHourRange` for that config day under every mode, known or unknown. With both present, mode `SpecificHours` passes, and modes `Open24H` and `AppointmentOnly` give `MismatchedBusinessHourMode` with expectation `carries no opening or closing time`. With both absent, mode `SpecificHours` gives `MismatchedBusinessHourMode` with expectation `needs an opening and closing time`, and the other two known modes pass. An unknown mode passes the pairing rule in both the ranged and unranged shapes.

`BusinessProfileUpdateSpec` holds `nodes`. `business_profile_update_build(spec)` is `iq_set("w:biz", empty PN, Nodes([child]))`. The child has tag `business_profile` with attributes `v` set to `3` then `mutation_type` set to `delta`, in that order. Its content is a nodes content holding the validated update nodes in this order. Address, latitude, longitude, description and email come first, each as a child with string content when present. Latitude and longitude text renders by the display rule. Websites come next. A present empty list gives one childless `website` child. A present non-empty list gives one `website` child per entry with string content. Categories come next when present. The `categories` child holds one `category` child per id with an `id` attribute and no other attribute. The nodes list is present even when the id list is empty. Business hours come last when present. The `business_hours` child carries a `timezone` attribute only when present. Its content is a nodes content. A present note with non-empty text comes first as a `business_hours_note` child with string content. An absent or empty note gives no note child. Each config then follows as a `business_hours_config` child. Attributes in order are `day_of_week`, `mode`, then `open_time` in decimal when present, then `close_time` in decimal when present. The nodes list is present even when there is no note and no config. `business_profile_update_parse(spec, response)` always gives true.

`CoverPhotoUpload` holds `id`, `token` and `timestamp` i64. `SetCoverPhotoSpec` holds `upload`. `set_cover_photo_new(upload)` constructs it. `remove_cover_photo_new(id)` constructs `RemoveCoverPhotoSpec` with `id`. Both builds use the mutation envelope of this section. The set build holds one `cover_photo` child with attributes `op` set to `update`, then `id`, then `ts` with the timestamp in decimal, then `token`, in that order, and no content. The remove build holds one `cover_photo` child with attributes `op` set to `delete`, then `id`, in that order, and no content. `set_cover_photo_parse(spec, response)` and `remove_cover_photo_parse(spec, response)` always give true.

### 27.8 Catalog specs

`CatalogNonceRequestSpec` holds no fields. `catalog_nonce_new()` constructs it. `catalog_nonce_build(spec)` is `iq_get("fb:thrift_iq", empty PN, Empty)`. `catalog_nonce_additional_attributes(spec)` gives one attribute pair, `smax_id` set to `118`. `catalog_nonce_parse(spec, response)` gives an option status and never fails. It reads the first `result` child, then its `status` attribute as an optional string, then parses it by section 27.2. Any missing step or an unknown status gives absent.

`CatalogTokenExchangeSpec` holds `code`. `catalog_token_exchange_new(code)` constructs it. `catalog_token_exchange_build(spec)` is `iq_get("fb:thrift_iq", empty PN, Nodes([child]))`. The child has tag `parameters` with a nodes content holding one `code` child with string content. `catalog_token_exchange_additional_attributes(spec)` gives one attribute pair, `smax_id` set to `104`. `catalog_token_exchange_parse(spec, response)` gives an option string and never fails. It reads the first `access_token` child by the text rule of this section. String content gives its string. Bytes content gives its text when the bytes are valid UTF-8. Any other content gives absent. A value whose trimmed form is empty gives absent. Any other value is kept as sent, spaces included.

`parse_catalog_nonce_notification(response)` gives the same read for the `wa_ad_account_nonce` child. It never fails.

The `additional_iq_attributes` values are pinned as the two functions above. The rest of the `IqSpec` trait, its direct encode form and its contextual forms stay out, as in coverage.md for `iq/spec.rs`.

### 27.9 Candidate API additions

All in namespace `parcel8_iq_stanza`.

- `BotBinaryError`, `BotParseError` and `HatchMetadataError` with `code()`, `message()` and `debug()`. `ProtocolNodeError` gains the `Binary` variant from section 27.1.
- `BotListVersion`, `BotSectionType`, `BotSectionDisplayType` and `BotThemeMode` with `wire()` and `debug()`, and their `*_from_wire` constructors. Constants `BOT_IQ_NAMESPACE`, `BOT_LIST_REQUEST_VERSION` and `MUSE_BOT_USER`.
- `BotTheme` with `parse_bot_theme` and `bot_theme_to_node`.
- `BotListEntry` with `bot_entry_new`, `parse_bot_entry` and `bot_entry_to_node`.
- `BotListSection` with `parse_bot_section` and `bot_section_to_node`.
- `BotDefault` with `bot_default_new`, `parse_bot_default` and `bot_default_to_node`.
- `BotList` with `parse_bot_list`, `bot_list_to_node`, `bot_list_flatten` and `bot_list_default_jid`.
- `GetBotListSpec` with `get_bot_list_new`, `get_bot_list_build` and `get_bot_list_parse`.
- `muse_bot_jid` and `is_muse_bot_jid`.
- `HatchBotProfile` with `hatch_bot_profile_parse_ab_prop`.
- `HatchSecureMediaType` with `wire()`, `debug()` and `hatch_secure_media_type_from_wire`. `HatchMediaKind` with `hatch_secure_media_app_info`.
- `HatchSecureMedia`, `HatchSecureMediaVariant` and `HatchIdentityUpdate` with `parse_hatch_identity_update`.
- `DayOfWeek` and `BusinessHourMode` with `wire()` and `debug()`, and their `*_from_wire` constructors. Constant `BUSINESS_PROFILE_MAX_WEBSITES`.
- `BusinessCategory`, `BusinessHoursConfig` with `business_hours_config_new` and `business_hours_config_with_hours`, `BusinessHours` and `BusinessProfile`.
- `BusinessProfileSpec` with `business_profile_new`, `business_profile_build` and `business_profile_parse`.
- `BusinessHoursUpdate`, `BusinessProfileUpdate`, `BusinessProfileUpdateError` with `code()`, `message()` and `debug()`.
- `BusinessProfileUpdateSpec` with `business_profile_update_new`, `business_profile_update_build` and `business_profile_update_parse`.
- `CoverPhotoUpload`, `SetCoverPhotoSpec` with `set_cover_photo_new`, `set_cover_photo_build` and `set_cover_photo_parse`, and `RemoveCoverPhotoSpec` with `remove_cover_photo_new`, `remove_cover_photo_build` and `remove_cover_photo_parse`.
- `CatalogNonceStatus` with `wire()`, `debug()` and `catalog_nonce_status_from_wire`.
- `CatalogNonceRequestSpec` with `catalog_nonce_new`, `catalog_nonce_build`, `catalog_nonce_additional_attributes` and `catalog_nonce_parse`.
- `CatalogTokenExchangeSpec` with `catalog_token_exchange_new`, `catalog_token_exchange_build`, `catalog_token_exchange_additional_attributes` and `catalog_token_exchange_parse`.
- `parse_catalog_nonce_notification`.

## 28. Contextual response contracts slice 9b

This section is slice 9b. It covers `iq/contextual.rs` and `iq/contextual_tests.rs`, the `ContextualRejection` type in `iq/spec.rs`, and the contextual response parses of the passive mode, group subject, V4 accept and linked join specs from sections 7 and 18. Item 8 in coverage.md pairs bot list, business profile and contextual contracts. Slice 9a covers the bot list and business profile halves in section 27. This slice covers the contextual half. Client dispatch, request sending and the calls a client makes with a parsed result stay out. Nothing in this section needs a clock, randomness or a network call.

The oracle file is generated. One module per namespace holds seven specs. The candidate keeps the same seven contracts with short names. The generated per-arm payload structs collapse into one `ContextualErrorPayload` record. Every observable field survives. The `IqSpec` trait itself stays out, as in section 27.8. Its two flags and its three parse forms are pinned per spec as plain functions.

Named out parts for this slice are the `IqSpec` and `IqStreamSpec` traits themselves, the direct encode form, and the diagnostic text form inside `IqError` messages and debug output from section 3. Each out part is named again where it would otherwise apply.

### 28.1 IqResponseError

`IqResponseError` has 22 variants. Codes are the variant names. Debug equals the message for every variant. The oracle derives debug from display for this type.

- `RequestContextNotIq` is `request context is not an IQ`.
- `RequestContextMissingId` is `request context has no id`.
- `RequestContextMissingTo` is `request context has no to`.
- `RequestContextRequired { module, guard }` is `{module}: guards.{guard}: use parse_response_with_request`.
- `CorrelationMismatch { module, field, expected }` is `{module}: response.{field} does not match {expected}`.
- `ResponseGuardFailed { module }` is `{module}: response guard failed`.
- `MissingChild { tag }` is `missing <{tag}>`.
- `MissingAttribute { name }` is `missing {name}`.
- `MissingContent { tag }` is `<{tag}> has no content`.
- `NotANumber { field }` is `{field} not a number`.
- `NotAJid { field }` is `{field} not a JID`.
- `OutOfRange { field, value }` is `{field} out of range: {value}`.
- `WrongLength { field, length }` is `{field} wrong length: {length}`. The length is a u64.
- `ValueNotAccepted { field, value }` is `{field} not accepted: {value}`.
- `ValuePinnedMismatch { field, expected, value }` is `{field} is pinned to {expected}: {value}`.
- `PayloadRejected { union_name, arm }` is `{union_name}: {arm} payload rejected`.
- `InvalidErrorCode` is `invalid error code`.
- `NoErrorPayloadMatched` is `no error payload matched`.
- `RequiredPayloadMismatch { variant, field }` is `{variant}: required payload {field} did not match`.
- `NoResponseVariantMatched { union_name }` is `{union_name}: no response variant matched`.
- `NotSuccessResponse { reason }` is `not a success response: {reason}`.
- `Rejection { module, reason }` is `{module}: {reason}`.
- `Other(message)` is the message itself.

`iq_response_error_from_parse_int_error()` gives `NotANumber` with field `unknown`. It is the oracle conversion from a Rust integer parse error. No parse in this section produces `ResponseGuardFailed`, `MissingContent`, `OutOfRange`, `WrongLength`, `PayloadRejected`, `NotSuccessResponse`, `Rejection` or `Other`. The taxonomy checks pin their text.

`ContextualErrorPayload` holds `text`, `code` u64, `name` and `reason`, in that order. The `name` and `reason` fields are empty strings on every arm except the `IQErrorNotAcceptable` arms of sections 28.5 and 28.6, where they hold the `field` child attributes.

### 28.2 Shared parse rules

Every spec in sections 28.3 to 28.6 exposes the same five forms. The plain parse always fails with `RequestContextRequired` naming the spec module and guard `request_context_required`. It does not read the response. The context parse takes the response node and the request node. The request parse takes the response node, a request id string and a request to string. The two flag functions give the `uses_contextual_response` and `handles_iq_errors` values.

The context parse reads the request first, in this order. A request tag other than `iq` fails with `RequestContextNotIq`. A missing `id` attribute fails with `RequestContextMissingId`. A missing `to` attribute fails with `RequestContextMissingTo`. Attribute reads take the first match, as in section 1. The parse then runs the correlated parse with those two values. The request parse runs the correlated parse directly.

Correlation runs before any variant guard. The country code spec and the four `w:g2` specs check `from` first. The response `from` attribute must equal the request to string exactly. A missing or different value fails with `CorrelationMismatch` naming the module, field `from` and the request to string as expected. The response `id` attribute must then equal the request id string exactly, with field `id` on failure. The two passive specs check `id` only. Their request to value is read by the context parse and then ignored. A response `from` that differs from the request to passes correlation there and is judged by the variant guard alone.

Variant guards then run in the order each spec lists. A guard reads the response tag, the `type` attribute and the child shape. The first guard that matches decides the outcome. Inside a matched success guard the field reads run and a read failure fails the whole parse with that error. The country code success is the one success shape whose reads can fail. Inside a matched error guard the payload arms run in listed order. An arm whose code and text match but whose payload read fails falls through to the next arm. When no guard matches, the parse fails with `NoResponseVariantMatched` naming the spec union.

Child counts count direct children with the tag. A response with bytes content or string content has no children. The no-bytes-content guard term is true for empty content, string content and nodes content. It is false only for bytes content. Extra children with other tags do not break a guard unless the guard counts their tag.

The error guard is shared. The response tag is `iq`, the `type` attribute is `error`, the response has no bytes content, exactly one direct child has tag `error`, that child carries a `text` attribute, and its `code` attribute reads as an error code that matches one arm of the spec table. An error response that misses any term matches no error variant and falls to `NoResponseVariantMatched`, unless a success guard already matched. Success guards require `type` `result`, so the two never compete.

The error code read trims leading whitespace, then takes an optional `+` or `-` sign and the longest run of ASCII digits after it. The whitespace set is tab through carriage return, space, no-break space, ogham space mark, en quad through hair space, line separator, paragraph separator, narrow no-break space, medium mathematical space, ideographic space and the byte order mark. Trailing characters after the digit run are ignored, so `400x` and `400.9` both read 400. A value with no digit after the sign gives no code. A digit run past the i64 range gives no code. The stored payload code is the read value as u64. Only positive table codes match an arm, so a negative read never matches.

An arm matches when the read code and the `text` attribute equal the arm row, or when the code falls in the fallback range where the table lists one. The payload `text` is the attribute as sent and the payload `code` is the read code. A named arm wins over the fallback arm. The fallback arm keeps the sent text, whatever it is.

### 28.3 Country code spec

Constants are `MD_NAMESPACE` at `md` and `W_G2_NAMESPACE` at `w:g2`. The passive namespace constant is `PASSIVE_NAMESPACE` from section 7.

`GetCountryCodeSpec` holds no fields. `get_country_code_new()` constructs it. The module is `WASmaxMdGetCountryCodeRPC` and the union is `MakeGetCountryCodeRequestResponse`. Both flags are true.

`get_country_code_build(spec)` is `iq_get(MD_NAMESPACE, empty PN, Nodes([child]))`. The child has tag `link_code_companion_reg`, one attribute `stage` set to `get_country_code`, and no content.

`CountryCodeResponse` is `Success(CountryCodeSuccess)` or `Error(CountryCodeError)`. `CountryCodeSuccess` holds `country_code_iso` and `response_type`. `CountryCodeError` holds `response_type` and `error_country_code_errors` as an option `CountryCodeErrorArm`. The arm enum is `IQErrorBadRequest(payload)` and `IQErrorInternalServerError(payload)`.

The success guard is tag `iq` with `type` `result`. The first `country_code` child is required. A missing child fails with `MissingChild` tag `country_code`. Its `iso` attribute is required. A missing attribute fails with `MissingAttribute` name `iso`. The success `response_type` is `result`. Extra children and any content shape pass this guard.

The error guard uses this table. There is no fallback arm. A crossed code and text pair matches no arm and gives `NoResponseVariantMatched`.

| Code | Text | Arm |
|---:|---|---|
| 400 | `bad-request` | `IQErrorBadRequest` |
| 500 | `internal-server-error` | `IQErrorInternalServerError` |

The error `response_type` is `error` and the payload option is always present on a matched error.

### 28.4 Passive active and passive specs

`ActiveIqSpec` and `PassiveIqSpec` hold no fields. `active_iq_new()` and `passive_iq_new()` construct them. The modules are `WASmaxPassiveModeActiveIQRPC` and `WASmaxPassiveModePassiveIQRPC`. The unions are `MakeActiveIQRequestResponse` and `MakePassiveIQRequestResponse`. The uses flag is true and the handles flag is false for both.

`active_iq_build(spec)` is `iq_set(PASSIVE_NAMESPACE, empty PN, Nodes([child]))` with a childless `active` child. `passive_iq_build(spec)` is the same with a `passive` child.

`ActiveIqResponse` is `Success(ActiveIqSuccess)` and `PassiveIqResponse` is `Success(PassiveIqSuccess)`. Each success record holds `response_type` and `from` as a JID. There is no error variant. An error stanza gives `NoResponseVariantMatched` after correlation passes.

The one guard is tag `iq`, `type` `result`, `from` exactly `s.whatsapp.net`, no bytes content, and exactly one direct child with the mode tag. The success `response_type` is `result` and `from` is the empty PN JID parsed from `s.whatsapp.net`. A second mode child, the other mode child alone, a missing mode child and a different `from` each give `NoResponseVariantMatched`. Extra children with other tags pass.

### 28.5 Group accept, delete parent and join linked specs

The four specs in this section and section 28.6 share the `w:g2` namespace, both flags true, and the correlation rule for `w:g2` in section 28.2. Each success record holds only `response_type`, which is `result` on a success and `error` on a client or server error record. Each error record holds `response_type` and one option arm field. The option is always present on a matched error.

The server table is the same for all four specs.

| Code | Text | Arm |
|---:|---|---|
| 500 | `internal-server-error` | `IQErrorInternalServerError` |
| 503 | `service-unavailable` | `IQErrorServiceUnavailable` |
| 530 | `partial-server-error` | `IQErrorPartialServerError` |
| 500 to 599 | any | `IQErrorFallbackServer` |

`AcceptGroupAddSpec` holds `code`, `expiration` u64, `admin` JID and `target` JID. `accept_group_add_new(code, expiration, admin, target)` constructs it. The module is `WASmaxGroupsAcceptGroupAddRPC` and the union is `MakeAcceptGroupAddRequestResponse`. `accept_group_add_build(spec)` is `iq_set(W_G2_NAMESPACE, target, Nodes([child]))`. The child has tag `accept` with attributes `code`, then `expiration` in decimal, then `admin` rendered, and no content.

`AcceptGroupAddResponse` is `GroupJoinRequestSuccess`, `Success`, `ClientError` or `ServerError`, each holding its record. The client record field is `error_accept_group_add_client_errors` and the server record field is `error_server_errors`. The approval guard runs first. It is tag `iq`, `type` `result`, no bytes content and exactly one `membership_approval_request` child. The bare success guard is tag `iq` with `type` `result` and no content term. Two approval children, or bytes content, fall through to bare success. The client table is below. The 500 `resource-constraint` row is a client arm, not a server arm.

| Code | Text | Arm |
|---:|---|---|
| 304 | `already-exists` | `IQErrorAlreadyExists` |
| 400 | `bad-request` | `IQErrorBadRequest` |
| 401 | `not-authorized` | `IQErrorNotAuthorized` |
| 403 | `forbidden` | `IQErrorForbidden` |
| 404 | `item-not-found` | `IQErrorItemNotFound` |
| 409 | `conflict` | `IQErrorConflict` |
| 410 | `gone` | `IQErrorGone` |
| 419 | `resource-limit` | `IQErrorResourceLimit` |
| 423 | `locked` | `IQErrorLocked` |
| 500 | `resource-constraint` | `IQErrorResourceConstraint` |
| 405 | `not-allowed` | `IQErrorNotAllowed` |
| 412 | `linked-groups-participants-resource-limit` | `IQErrorParentLinkedGroupsParticipantsResourceLimit` |
| 400 to 499 | any | `IQErrorFallbackClient` |

`DeleteParentGroupSpec` holds `target`. `delete_parent_group_new(target)` constructs it. The module is `WASmaxGroupsDeleteParentGroupRPC` and the union is `MakeDeleteParentGroupRequestResponse`. `delete_parent_group_build(spec)` is `iq_set(W_G2_NAMESPACE, target, Nodes([child]))` with a childless `delete_parent` child. `DeleteParentGroupResponse` is `Success`, `ClientError` or `ServerError`. The client record field is `error_delete_parent_group_client_error`, singular, and the server record field is `error_server_errors`. The success guard is the bare guard. The client table has no fallback arm. A client-range code outside the table, such as 418, gives `NoResponseVariantMatched`. That asymmetry against the other three specs is pinned.

| Code | Text | Arm |
|---:|---|---|
| 400 | `bad-request` | `IQErrorBadRequest` |
| 401 | `not-authorized` | `IQErrorNotAuthorized` |
| 404 | `item-not-found` | `IQErrorItemNotFound` |
| 429 | `rate-overlimit` | `IQErrorRateOverlimit` |

`JoinLinkedGroupSpec` holds `join_type` option string, `jid` and `target`. `join_linked_group_spec_new(join_type, jid, target)` constructs it. The module is `WASmaxGroupsJoinLinkedGroupRPC` and the union is `MakeJoinLinkedGroupRequestResponse`. `join_linked_group_spec_build(spec)` is `iq_set(W_G2_NAMESPACE, target, Nodes([child]))`. The child has tag `join_linked_group` with attribute `type` first when present, then `jid` rendered, and no content. `JoinLinkedGroupResponse` is `GroupJoinRequestSuccess`, `Success`, `ClientError` or `ServerError`. The client record field is `error_join_linked_group_client_errors` and the server record field is `error_server_errors`. The approval and bare success guards match the accept spec. The client table is below.

| Code | Text | Arm |
|---:|---|---|
| 400 | `bad-request` | `IQErrorBadRequest` |
| 403 | `forbidden` | `IQErrorForbidden` |
| 404 | `item-not-found` | `IQErrorItemNotFound` |
| 405 | `not-allowed` | `IQErrorNotAllowed` |
| 406 | `not-acceptable` | `IQErrorNotAcceptable` |
| 409 | `conflict` | `IQErrorConflict` |
| 419 | `resource-limit` | `IQErrorResourceLimit` |
| 401 | `not-authorized` | `IQErrorNotAuthorized` |
| 426 | `upgrade-required` | `IQErrorUpgradeRequired` |
| 304 | `already-exists` | `IQErrorAlreadyExists` |
| 400 to 499 | any | `IQErrorFallbackClient` |

The `IQErrorNotAcceptable` arm reads one `field` child of the error node. The arm guard adds two terms. The error node has no bytes content and at most one direct `field` child. With no `field` child the payload `name` and `reason` are empty strings. With one `field` child both attributes are required. A missing `name` or `reason` fails that arm read and the parse falls through to the fallback arm, which keeps the sent text and code with empty `name` and `reason`. Two `field` children and bytes content on the error node each break the arm guard and also land on the fallback arm. String content on the error node passes the no-bytes term.

### 28.6 Group set subject spec

`SetSubjectSpec` holds `target` and `subject_content` bytes. `set_subject_new(target, subject_content)` constructs it. The module is `WASmaxGroupsSetSubjectRPC` and the union is `MakeSetSubjectRequestResponse`. `set_subject_build(spec)` is `iq_set(W_G2_NAMESPACE, target, Nodes([child]))`. The child has tag `subject`, no attributes and bytes content holding the subject bytes as given. Empty subject bytes give empty bytes content, not empty content.

`SetSubjectResponse` is `Success`, `ClientError` or `ServerError`. The client record field is `error_set_subject_client_errors` and the server record field is `error_server_errors`. The success guard is the bare guard. The client table is below. The `IQErrorNotAcceptable` arm follows the field rule in section 28.5.

| Code | Text | Arm |
|---:|---|---|
| 400 | `bad-request` | `IQErrorBadRequest` |
| 404 | `item-not-found` | `IQErrorItemNotFound` |
| 401 | `not-authorized` | `IQErrorNotAuthorized` |
| 403 | `forbidden` | `IQErrorForbidden` |
| 406 | `not-acceptable` | `IQErrorNotAcceptable` |
| 423 | `locked` | `IQErrorLocked` |
| 429 | `rate-overlimit` | `IQErrorRateOverlimit` |
| 400 to 499 | any | `IQErrorFallbackClient` |

### 28.7 Contextual parses of the section 7 and 18 specs

`PassiveModeError` in section 3 gains the variant `Context(IqResponseError)`. Its code is `Context`. Its message is the inner message. Its debug equals the message, as for `Parse`.

`passive_mode_parse_with_context(spec, response, request)` fails with `PassiveModeError` and otherwise gives true. A passive spec runs the passive spec context parse of section 28.4. An active spec runs the active spec context parse. A failure gives `Context` with the inner error. `passive_mode_uses_contextual_response(spec)` is true and `passive_mode_handles_iq_errors(spec)` is false.

`ContextualRejection` is `Iq(IqError)` or `NotErrorStanza`. Codes are the variant names. The `Iq` message is the inner `IqError` message from section 3. The `NotErrorStanza` message is `contextual contract returned a rejection outside an error stanza`. Debug is `Iq(...)` with the inner debug inside, or the bare `NotErrorStanza`. The inner debug forms are the section 3 forms. `ServerError` debug is the struct form with plain field values and `UnexpectedResponseType` debug is the struct form with the option value. The diagnostic text form inside those fields stays out, as in section 3. Sealed checks pin the code and the message and debug prefixes before any diagnostic segment for rejection outcomes. Where the oracle renders plainly, the prefix is the whole string.

`contextual_rejection(node)` runs the envelope check of section 4 on the node. A check failure gives `Iq` with that error. A passing `result` node gives `NotErrorStanza`.

The three group adapters fail with `GroupNodeError`. A generated parse failure gives `Context` holding the `IqResponseError` message, as section 18.3 states. A client or server error variant gives `Rejection` holding the `contextual_rejection(response)` message. The flags are true for both functions on all three adapters.

`set_group_subject_parse_with_context(spec, response, request)` runs the set subject context parse of section 28.6. A success variant gives true. The spec subject text and group JID do not enter the parse. Only the request node correlation does.

`accept_group_invite_v4_parse_with_context(spec, response, request)` runs the accept context parse of section 28.5. An approval variant gives `PendingApproval` for the spec group, even when a `group` or `community` child is also present. A bare success variant runs the plain parse of section 18.16 on the response and gives its result or its error. A client or server error variant gives `Rejection`.

`join_linked_group_parse_with_context(spec, response, request)` runs the join linked context parse of section 28.5. An approval variant gives `PendingApproval` for the spec subgroup. A bare success variant runs the plain parse of section 18.16 and gives its result or its error. A client or server error variant gives `Rejection`.

### 28.8 Candidate API additions

All in namespace `parcel8_iq_stanza`.

- `IqResponseError` with `code()`, `message()` and `debug()`, and `iq_response_error_from_parse_int_error`. `ContextualErrorPayload`.
- Constants `MD_NAMESPACE` and `W_G2_NAMESPACE`.
- `GetCountryCodeSpec` with `get_country_code_new`, `get_country_code_build`, `get_country_code_parse`, `get_country_code_parse_with_context`, `get_country_code_parse_with_request`, `get_country_code_uses_contextual_response` and `get_country_code_handles_iq_errors`. `CountryCodeResponse`, `CountryCodeSuccess`, `CountryCodeError` and `CountryCodeErrorArm`.
- `ActiveIqSpec` with `active_iq_new`, `active_iq_build`, `active_iq_parse`, `active_iq_parse_with_context`, `active_iq_parse_with_request`, `active_iq_uses_contextual_response` and `active_iq_handles_iq_errors`. `ActiveIqResponse` and `ActiveIqSuccess`.
- `PassiveIqSpec` with `passive_iq_new`, `passive_iq_build`, `passive_iq_parse`, `passive_iq_parse_with_context`, `passive_iq_parse_with_request`, `passive_iq_uses_contextual_response` and `passive_iq_handles_iq_errors`. `PassiveIqResponse` and `PassiveIqSuccess`.
- `AcceptGroupAddSpec` with `accept_group_add_new`, `accept_group_add_build`, `accept_group_add_parse`, `accept_group_add_parse_with_context`, `accept_group_add_parse_with_request`, `accept_group_add_uses_contextual_response` and `accept_group_add_handles_iq_errors`. `AcceptGroupAddResponse` with its success, client error and server error records and arm enums.
- `DeleteParentGroupSpec` with `delete_parent_group_new`, `delete_parent_group_build`, `delete_parent_group_parse`, `delete_parent_group_parse_with_context`, `delete_parent_group_parse_with_request`, `delete_parent_group_uses_contextual_response` and `delete_parent_group_handles_iq_errors`. `DeleteParentGroupResponse` with its records and arm enums.
- `JoinLinkedGroupSpec` with `join_linked_group_spec_new`, `join_linked_group_spec_build`, `join_linked_group_spec_parse`, `join_linked_group_spec_parse_with_context`, `join_linked_group_spec_parse_with_request`, `join_linked_group_spec_uses_contextual_response` and `join_linked_group_spec_handles_iq_errors`. `JoinLinkedGroupResponse` with its records and arm enums.
- `SetSubjectSpec` with `set_subject_new`, `set_subject_build`, `set_subject_parse`, `set_subject_parse_with_context`, `set_subject_parse_with_request`, `set_subject_uses_contextual_response` and `set_subject_handles_iq_errors`. `SetSubjectResponse` with its records and arm enums.
- `PassiveModeError.Context`, `passive_mode_parse_with_context`, `passive_mode_uses_contextual_response` and `passive_mode_handles_iq_errors`.
- `ContextualRejection` with `code()`, `message()` and `debug()`, and `contextual_rejection`.
- `set_group_subject_parse_with_context`, `set_group_subject_uses_contextual_response` and `set_group_subject_handles_iq_errors`.
- `accept_group_invite_v4_parse_with_context`, `accept_group_invite_v4_uses_contextual_response` and `accept_group_invite_v4_handles_iq_errors`.
- `join_linked_group_parse_with_context`, `join_linked_group_uses_contextual_response` and `join_linked_group_handles_iq_errors`.

## 29. Call stanza builders slice 10a

This section is slice 10a. Item 9 in coverage.md is call and group call stanzas (`stanza/call.rs`, 3778 lines, 70 tests, and `stanza/group_call.rs`, 3089 lines, 38 tests, at the pin). That surface splits in four. Slice 10a covers the 1:1 outbound builders and the pure helpers beside them in `stanza/call.rs`, plus the `VideoState` and `ElsewhereOutcome` records from `types/call.rs` those builders name. Slice 10b covers the 1:1 parse (`parse_call_stanza` for the non-group actions, `CallParseError`, the offer ack receipt and the typed call ack). Slice 10c covers the group call builders in `stanza/group_call.rs`. Slice 10d covers the group call parses and their integration into `parse_call_stanza` (group update, enc rekey, waiting room, raise hand, screen share and the group invite snapshot on an offer). The `voip-control` media offer capture (`MediaOffer`, `find_relay`, relay parsing) stays out of every slice: it is feature gated in the oracle and the extractor builds without that feature. Client dispatch, call state machines and media stay out. Nothing in this section needs a clock, randomness or a network call. Wrapper ids and stanza ids are arguments, as in the oracle.

### 29.1 Capability blobs and bits

Constants, each a 7 byte array.

- `CAPABILITY_OFFER` is `01 05 f7 09 e0 bb 13`.
- `CAPABILITY_PREACCEPT` is `01 05 f7 09 e0 bb 07`.
- `CAPABILITY_VIDEO_OFFER` is `01 05 f7 09 e0 bb 53`.
- `CAPABILITY_STANDARD_OPUS_OFFER`, `CAPABILITY_STANDARD_OPUS_PREACCEPT` and `CAPABILITY_STANDARD_OPUS_VIDEO_OFFER` are the three blobs above with byte 5 ANDed with `0x7f`, so `bb` becomes `3b` and every other byte is unchanged.
- `CAPABILITY_INDEX_MLOW_V1` is 31.
- `DEFAULT_AUDIO_RATES` is the two strings `8000` and `16000`, in that order.

`CapabilityBit` is `Set`, `Clear` or `Unknown`, with `debug()` giving the variant name.

`capability_bit(version, bytes, index)` reads one index out of a peer capability blob. `version` is an option of u32, `bytes` is the blob content and `index` is a u32. The result is never `Unknown`: absence of the node is the caller case, and a present but unreadable blob reads `Clear`.

1. An absent `version`, or a version below 1, gives `Clear`.
2. An empty `bytes`, or a first byte other than 1, gives `Clear`. The first byte is the blob version and must equal 1 exactly, so 0 and 2 both give `Clear`.
3. A blob of length 1 gives `Clear`. The second byte is the declared mask length. A declared length greater than the number of bytes after the two header bytes gives `Clear`. A declared length below that count truncates the mask to the declared length; bytes past it are ignored.
4. The mask byte for the index is `(index / 8) & 31`. An index past 255 aliases onto a low byte. When that byte position is at or past the declared mask length, the result is `Clear`.
5. Otherwise the bit is `1 << (index % 8)` in that mask byte, least significant bit first. A set bit gives `Set`, a clear bit gives `Clear`.

`mlow_after_peer_capability(local, peer)` is `local` AND `peer` is not `Clear`. `Unknown` does not reset, `Set` does not reset, `Clear` resets, and a false `local` stays false for every peer value.

### 29.2 Terminate and reject reasons, latency encoding, opus settings

String constants: `TERMINATE_REASON_ACCEPTED_ELSEWHERE` is `accepted_elsewhere`, `TERMINATE_REASON_REJECTED_ELSEWHERE` is `rejected_elsewhere`, `TERMINATE_REASON_TIMEOUT` is `timeout`, `TERMINATE_REASON_GROUP_CALL_ENDED` is `group_call_ended`, `REJECT_REASON_BUSY` is `busy` and `REJECT_REASON_ENC` is `enc`.

`ElsewhereOutcome` is `Accepted` or `Rejected`, with `debug()` giving the variant name. `elsewhere_outcome(reason)` takes an option of string. `accepted_elsewhere` gives `Accepted`, `rejected_elsewhere` gives `Rejected`, and every other value, absent included, gives absent. The match is exact: case and surrounding space matter.

`encode_latency(rtt_ms)` is the decimal string of `0x02000000 + rtt_ms` computed with u32 wrapping addition. A value that wraps past the u32 maximum renders as the wrapped small number.

`standard_opus_voip_settings(enable_48khz_rtp_clock)` gives bytes. False gives the ASCII text `{"encode":{"use_mlow_codec_v1":"false"},"options":{"enable_48khz_rtp_clock":"false"}}` and true gives the same text with the second `false` replaced by `true`. No trailing newline.

### 29.3 Video state

`VideoState` variants and codes: `Disabled` 0, `Enabled` 1, `Paused` 2, `UpgradeRequest` 3, `UpgradeAccept` 4, `UpgradeReject` 5, `Stopped` 6, `UpgradeRejectByTimeout` 7, `UpgradeCancel` 8, `UpgradeCancelByTimeout` 9, `UnknownPeer` 10, `UpgradeRequestV2` 11, `Error` 20, and `Unknown(code)` carrying any other i32 code. `code()` gives the code, and for `Unknown` it gives the carried value unchanged. `video_state_from_code(n)` is the inverse: a listed code gives its variant and any other i32, negative included, gives `Unknown(n)`. `debug()` gives the variant name, and for `Unknown` it gives `Unknown(n)` with the carried value in decimal.

`is_inactive_for_call_mode()` is true for `Disabled`, `UpgradeReject`, `Stopped`, `UpgradeRejectByTimeout`, `UpgradeCancel`, `UpgradeCancelByTimeout` and `Error`, and false for every other variant, `Unknown` included. `is_upgrade_request()` is true only for `UpgradeRequest` and `UpgradeRequestV2`.

### 29.4 Shared node shapes

Every builder in this section returns a `call` wrapper node unless the subsection says otherwise. The wrapper carries attributes `to` (the rendered JID) and then `id` when the builder takes a present wrapper id, in that order, and exactly one action child. An action node carries `call-id` then `call-creator` (rendered) as its first two attributes, then any action attributes the subsection names, in the named order.

- An audio child is tag `audio` with attributes `enc=opus` then `rate` set to the rate string verbatim, and empty content. Rates are not validated.
- An encopt child is tag `encopt` with attribute `keygen=2` and empty content.
- A capability child is tag `capability` with attribute `ver=1` and the blob as bytes content, verbatim at any length, empty included.
- A destination child is tag `destination` holding one `to` child per device JID in argument order, each `to` carrying only attribute `jid` rendered and empty content. An empty device list still builds an empty destination where the subsection builds one unconditionally.

### 29.5 Offer

`OfferDeviceKey` has `device_jid`, `ciphertext` bytes and `enc_type` string. `OfferParams` has `call_id`, `to_jid`, `call_creator`, `device_keys`, `privacy_token` option of bytes, `capability` option of bytes, `device_identity` option of bytes, `id` option of string, `multi_device` bool, `video` bool and `audio_rates` list of strings.

`build_offer(params)` builds the wrapper to `to_jid` with wrapper id `id` when present. The action tag is `offer`. Children in exact order:

1. When `privacy_token` is present, a `privacy` child with the token as bytes content and no attributes.
2. One audio child per entry of `audio_rates`, in order. An empty list gives no audio child.
3. When `video` is true, a `video` child with attributes `enc=h.264`, `dec=H264`, `screen_width=0`, `screen_height=0`, `device_orientation=0` in that order and empty content.
4. A `net` child with attribute `medium=3` and empty content.
5. When `capability` is present, a capability child with that blob.
6. The device key block. When `device_keys` has more than one entry, or `multi_device` is true, a `destination` child holding one `to` per device key in order, each `to` carrying attribute `jid` rendered and one enc child. When `multi_device` is true and `device_keys` is empty, the destination is present and empty. When there is exactly one device key and `multi_device` is false, that key enc child sits directly under the offer. When there are no device keys and `multi_device` is false, there is no enc and no destination. An enc child is tag `enc` with attributes `v=2`, `type` set to `enc_type` verbatim and `count=0` in that order, and the ciphertext as bytes content.
7. An encopt child.
8. When `device_identity` is present, a `device-identity` child with those bytes as content and no attributes.

### 29.6 Accept and preaccept

`AcceptParams` has `call_id`, `to_jid`, `id` string, `call_creator`, `audio_rates`, `relay_te` option of bytes, `rte` option of bytes, `voip_settings` option of bytes, `capability` option of bytes, `video` bool, `peer_abtest_bucket` option of string and `peer_abtest_bucket_id_list` option of string. `build_accept(params)` builds the wrapper to `to_jid` with wrapper id `id`, always present. The action tag is `accept`. Children in exact order:

1. One audio child per rate, in order.
2. When `video` is true, a `video` child with attributes `dec=H264` then `device_orientation=0` and empty content. No geometry attributes.
3. When `relay_te` is present, a `te` child with attribute `priority=2` and those bytes as content.
4. A `net` child with attribute `medium=2`.
5. An encopt child.
6. When at least one of `peer_abtest_bucket` and `peer_abtest_bucket_id_list` is present, a `metadata` child with attribute `peer_abtest_bucket` when present and then `peer_abtest_bucket_id_list` when present, values verbatim, and empty content. When both are absent there is no metadata child.
7. When `capability` is present, a capability child with that blob.
8. When `rte` is present, an `rte` child with those bytes as content and no attributes.
9. When `voip_settings` is present, a `voip_settings` child with attribute `uncompressed=1` and those bytes as content.

`build_preaccept(call_id, to_jid, call_creator, wrapper_id, audio_rates, video)` and `build_preaccept_with_capability(call_id, to_jid, call_creator, wrapper_id, audio_rates, capability, video)` build the wrapper to `to_jid` with wrapper id `wrapper_id`. The action tag is `preaccept`. Children in exact order: one audio child per rate, then when `video` is true a `video` child with attributes `dec=H264`, `device_orientation=0`, `screen_width=0`, `screen_height=0` in that order, then an encopt child, then a capability child. The capability child is always present. In `build_preaccept` its blob is `CAPABILITY_OFFER` when `video` is true and `CAPABILITY_PREACCEPT` when false. In `build_preaccept_with_capability` its blob is the `capability` argument verbatim.

### 29.7 Transport, relay latency, heartbeat

`TransportParams` has `call_id`, `to_jid`, `call_creator`, `p2p_cand_round` option of string, `transport_message_type` option of string and `relay_te` option of bytes. `build_transport(params)` builds the wrapper to `to_jid` with no wrapper id. The action tag is `transport` with attributes `call-id`, `call-creator`, then `p2p-cand-round` when present, then `transport-message-type` when present. Children: when `relay_te` is present, a `te` child with attribute `priority=1` and those bytes; then a `net` child with attribute `medium=2` and, unless `transport_message_type` is exactly the string `9`, a second attribute `protocol=0`. The `9` comparison is on the verbatim string, so `09` and `9 ` keep the protocol attribute.

`RelayLatencyParams` has `call_id`, `to_jid`, `call_creator`, `latency_ms` u32, `relay_name` string, `address_bytes` bytes and `devices` list of JIDs. `build_relay_latency(params)` builds the wrapper to `to_jid` with no wrapper id. The action tag is `relaylatency`. Children: a `te` child with attributes `latency` set to `encode_latency(latency_ms)` and then `relay_name` verbatim, and `address_bytes` as bytes content at any length; then, when `devices` is non-empty, a destination child as in section 29.4. An empty device list gives no destination.

`RelayLatencyReportParams` has `call_id`, `to_jid`, `call_creator`, `entries` list of `RelayLatencyEntry` from section 11 and `devices` list of JIDs. `build_relay_latency_report(params)` fails with `RelayLatencyReportError`. More than `MAX_RELAY_LATENCY_ENTRIES` entries fails with `TooManyEntries` before any entry is read, so an over-long list with a bad first entry still gives `TooManyEntries`. Exactly the maximum is accepted. Each entry address must be 6 or 18 bytes; the first entry with any other length fails with `InvalidAddressLength`. On success the wrapper goes to `to_jid` with no wrapper id and the action tag is `relaylatency`. One `te` child per entry in order: attributes are the entry kind wire string (`latency` or `xlatency`) set to the decimal string of the packed raw value read as a signed i32, then `relay_name` when the entry carries one, and the address as bytes content. A packed raw value with the top bit set therefore renders negative. After the entries, a destination child when `devices` is non-empty. An empty entry list builds an action with no `te` children and an empty child list as content, not empty content. The same empty child list content holds for an empty destination. Actions built with no children at all in section 28.8 and the heartbeat action carry empty content instead. `RelayLatencyReportError` has `code()` giving the variant name, `message()` giving `too many relay latency entries` or `invalid relay latency address length`, and `debug()` giving the variant name.

`build_heartbeat(call_id, call_creator, wrapper_id)` returns a `call` node with attributes `to` set to the string formed by `call_id`, then `@call`, verbatim, and `id` set to `wrapper_id`, holding one `heartbeat` action child with `call-id` and `call-creator` and empty content. The `to` value is not a rendered JID and is not validated.

### 29.8 Terminate, video state, mute, reject

`TerminateParams` has `call_id`, `to_jid`, `id` option of string, `call_creator` and `reason` option of string. `build_terminate(params)` builds the wrapper to `to_jid` with wrapper id `id` when present. The action tag is `terminate` with attributes `call-id`, `call-creator`, then `reason` verbatim when present, and empty content.

`VideoStateParams` has `call_id`, `to_jid`, `id` string, `call_creator`, `state` a `VideoState`, `dec` option of string and `device_orientation` option of u8. `build_video_state(params)` builds the wrapper to `to_jid` with wrapper id `id`. The action tag is `video` with attributes `call-id`, `call-creator`, `state` set to the decimal string of `state.code()`, then `dec` verbatim when present, then `voip_settings=video` only when `state` is `UpgradeRequestV2`, then `device_orientation` as a decimal string when present. The orientation value is not range checked: 255 renders as `255`. Content is empty.

`build_mute_v2(call_id, to_jid, call_creator, wrapper_id, muted)` builds the wrapper with wrapper id `wrapper_id`. The action tag is `mute_v2` with attributes `call-id`, `call-creator`, `mute-state=1` when `muted` is true and `mute-state=0` when false, and empty content.

`build_reject(call_id, to_jid, call_creator, wrapper_id)` builds the wrapper with wrapper id `wrapper_id`. The action tag is `reject` with attributes `call-id`, `call-creator`, `count=0`, and empty content. There is no reason attribute in this builder.

### 29.9 Candidate API additions

All in namespace `parcel8_iq_stanza`.

- Constants `CAPABILITY_OFFER`, `CAPABILITY_PREACCEPT`, `CAPABILITY_VIDEO_OFFER`, `CAPABILITY_STANDARD_OPUS_OFFER`, `CAPABILITY_STANDARD_OPUS_PREACCEPT`, `CAPABILITY_STANDARD_OPUS_VIDEO_OFFER` as 7 byte arrays, `CAPABILITY_INDEX_MLOW_V1`, `DEFAULT_AUDIO_RATES`, and the six reason string constants of section 29.2.
- `CapabilityBit` with `debug()`, `capability_bit(version, bytes, index)`, `mlow_after_peer_capability(local, peer)`.
- `ElsewhereOutcome` with `debug()`, `elsewhere_outcome(reason)`, `encode_latency(rtt_ms)`, `standard_opus_voip_settings(enable_48khz_rtp_clock)`.
- `VideoState` with `code()`, `debug()`, `is_inactive_for_call_mode()`, `is_upgrade_request()`, and `video_state_from_code(n)`.
- `OfferDeviceKey`, `OfferParams`, `build_offer(params)`.
- `AcceptParams`, `build_accept(params)`, `build_preaccept(call_id, to_jid, call_creator, wrapper_id, audio_rates, video)`, `build_preaccept_with_capability(call_id, to_jid, call_creator, wrapper_id, audio_rates, capability, video)`.
- `TransportParams`, `build_transport(params)`.
- `RelayLatencyParams`, `build_relay_latency(params)`, `RelayLatencyReportParams`, `RelayLatencyReportError` with `code()`, `message()` and `debug()`, `build_relay_latency_report(params)`.
- `build_heartbeat(call_id, call_creator, wrapper_id)`.
- `TerminateParams`, `build_terminate(params)`, `VideoStateParams`, `build_video_state(params)`, `build_mute_v2(call_id, to_jid, call_creator, wrapper_id, muted)`, `build_reject(call_id, to_jid, call_creator, wrapper_id)`.

## 30. Call stanza parse slice 10b

This section is slice 10b. It covers the 1:1 parse in `stanza/call.rs`:
`parse_call_stanza` for the non-group actions, `CallParseError`, the offer
ack receipt and the typed call ack, plus the `CallAction`, `IncomingCall`,
`CallAudioCodec` and `RelayLatencyReport` records from `types/call.rs` and
`types/relay_latency.rs` those forms name. The group actions
(`group_update`, `enc_rekey`, `waiting_room_update`, `user_action`,
`screen_share`) and the group invite snapshot on an offer are slice 10d in
section 32; their record types are section 31. The `voip-control` media
offer capture stays out of every slice. Nothing in this section needs a
clock, randomness or a network call. The stanza timestamp is data.

### 30.1 Records

`CallAudioCodec` has `enc` string and `rate` u32. `RelayLatencyReport` has
`entries`, a list of `RelayLatencyEntry` from section 11.

`CallAction` variants, each with the named fields:

- `Offer { call_id, call_creator, caller_pn, caller_country_code,
  device_class, joinable, is_video, audio, group_jid }`. `caller_pn` and
  `group_jid` are options of JID, `caller_country_code` and `device_class`
  options of string, `joinable` and `is_video` bool, `audio` a list of
  `CallAudioCodec`.
- `OfferNotice { call_id, call_creator, is_video, is_group }`, bools.
- `PreAccept { call_id, call_creator, audio }` and
  `Accept { call_id, call_creator, audio }`.
- `Reject { call_id, call_creator, reason }`, reason an option of string.
- `Terminate { call_id, call_creator, reason, duration, audio_duration }`,
  reason an option of string, the durations options of u32.
- `Transport { call_id, call_creator, p2p_cand_round,
  transport_message_type }`, options of string.
- `RelayLatency { call_id, call_creator }`.
- `VideoState { call_id, call_creator, state, orientation, dec }`, state a
  `VideoState` from section 29.3, orientation an option of u8, dec an
  option of string.
- `GroupUpdate { update }`, `EncRekey { rekey }` and
  `WaitingRoomUpdate { room }` carry the section 31 records.
- `RaiseHand { call_id, call_creator, raised }`, raised bool.
- `ScreenShare { call_id, call_creator, screen_share }` carries the
  section 31 `ScreenShare` record.
- `MuteV2 { call_id, call_creator, muted }`, muted bool.

`call_id` is a string and `call_creator` a JID in every variant that names
them. `wire_tag()` gives the action tag: `offer`, `offer_notice`,
`preaccept`, `accept`, `reject`, `terminate`, `transport`, `relaylatency`,
`video`, `group_update`, `enc_rekey`, `waiting_room_update`, `user_action`,
`screen_share`, `mute_v2`. `debug()` gives the variant name. `call_id()`
and `call_creator()` read the identity from any variant, through the
carried record for `GroupUpdate`, `EncRekey` and `WaitingRoomUpdate`.

`IncomingCall` has `from` JID, `stanza_id` string, `notify`, `platform`
and `version` options of string, `participant` and `recipient` options of
JID, `timestamp` an option of i64 in whole Unix seconds, `offline`,
`call_ended` bool, `terminate_reason` an option of string, `queued_secs`
an option of u64, `action` a `CallAction`, `relay_latency` an option of
`RelayLatencyReport`, `caller_username` an option of string,
`video_orientation` an option of u8, and `group` an option of the section
31 `GroupCallUpdate`.

### 30.2 Parse error

`CallParseError` variants with `code()` giving the variant name and
`message()` and `debug()` both giving the message text:

- `UnexpectedTag { actual }`: `expected <call>, got <{actual}>`.
- `MissingFrom`: `<call> missing 'from' attribute`.
- `InvalidTimestamp`: `<call> invalid 't' attribute`.
- `TimestampOutOfRange { value }`: `<call> 't'={value} out of range`.
- `MissingTimestamp`: `<call> missing 't' attribute`.
- `Attributes { node, source }`: `<{node}> attrs: {source}`.
- `MissingAudioEncoding { source }`: `<audio> missing 'enc': {source}`.
- `InvalidAudioRate { encoding }`:
  `<audio enc={encoding}> missing or invalid 'rate'`.
- `AudioRateOverflow { encoding, rate }`:
  `<audio enc={encoding}> 'rate'={rate} overflows u32`, rate a u64.
- `MissingCallId { node, source }`: `<{node}> missing 'call-id': {source}`.
- `MissingCallCreator { node }`: `<{node}> missing 'call-creator'`.
- `InvalidVideoState`: `<video> missing or non-numeric 'state'`.
- `InvalidMuteState`: `<mute_v2> missing or invalid 'mute-state'`.
- `Group { source }`: the message is `source` verbatim. Section 32 wraps
  a group parse error message here; the group error code stays readable
  through the section 32 forms.

Attribute reads accumulate errors the way the oracle attribute reader
does. Reading an optional JID attribute whose value does not parse as a
JID records `Invalid JID for key {key} ({n} bytes)`, where `n` is the
value length in bytes and `{key}` is the key rendered as a protocol atom:
a known token renders as itself and any other key renders
`other(len={k})` with `k` the key length. Reading an optional u64 or i64
attribute whose value does not parse as that integer records
`Failed to parse u64 for key {key} ({n} bytes): {parse message}` or the
i64 form, with the Rust integer parse message from section 1. A finish
step fails with `Attributes` whose source is
`Multiple attribute parsing errors: [AttrParse("{record}"), ...]` listing
every recorded error in read order, each record quoted with Rust debug
string escaping. A missing required string attribute is not recorded; its
source text is `Missing required attribute: {key}`.

### 30.3 Wrapper parse

`parse_call_stanza(node)` fails with `CallParseError` and otherwise gives
an option of `IncomingCall`.

1. A node whose tag is not `call` fails `UnexpectedTag` with the tag.
2. The action child is the first child whose tag is one of the fifteen
   wire tags of section 30.1. Children with other tags are skipped, in
   order, and later known children are ignored. With no known child the
   result is absent, before any attribute is read: a wrapper with no
   `from` and an unknown action still gives absent. A wrapper with string
   or bytes content has no children and gives absent.
3. `from` is read as an optional JID. Absent or unparseable fails
   `MissingFrom` at once; an unparseable value also records an attribute
   error, but the `MissingFrom` failure comes first.
4. `stanza_id` is the `id` attribute verbatim, or the empty string when
   absent. `notify` is the `notify` attribute, absent when missing or
   empty. `platform` and `version` are the attributes verbatim, empty
   kept. `participant` and `recipient` are optional JID reads; an
   unparseable value gives absent and records an attribute error.
5. When a `t` attribute is present it must parse as a Rust i64, else
   `InvalidTimestamp`. The seconds value must lie in the timestamp range:
   milliseconds between -8334601228800000 and 8210266876799999 inclusive,
   so whole seconds from -8334601228800 to 8210266876799 inclusive. Outside
   fails `TimestampOutOfRange` with the seconds value. When `t` is absent
   the timestamp is absent only for an `enc_rekey` action; every other
   action fails `MissingTimestamp`. An unparseable `t` records an
   attribute error, but `InvalidTimestamp` comes first.
6. `offline` is true when an `offline` attribute is present, any value
   including empty. `queued_secs` is the `e` attribute parsed as a Rust
   u64, absent when missing or unparseable; this read records no error.
7. The wrapper attributes finish: any recorded error fails `Attributes`
   with node `call`. Unknown extra attributes record nothing.
8. Offer-only wrapper facts, read from the action child with no finish
   step, so bad values there record nothing that can fail: `call_ended`
   is true only for an offer whose `is_call_ended` attribute is exactly
   `1`. `terminate_reason` is present only when `call_ended`: the
   `terminate_reason` attribute of the first `terminate_hint` child when
   that child exists, even when the hint carries no such attribute, else
   the offer's own `terminate_reason` attribute. `caller_username` is the
   offer's `username` attribute, absent on other actions.
9. `video_orientation` is read only for offer and accept actions: the
   `device_orientation` attribute of the first `video` child parsed as a
   Rust u8 and kept only when at most 3. Absent child, absent attribute,
   unparseable and out of range all give absent.
10. `relay_latency` is present only for a `relaylatency` action whose
    entries parse to a non-empty list through section 11
    `parse_relay_latency_entries` over the action child.
11. The action parses by section 30.4. `group` is absent in this slice;
    section 32 fills it on offers.

Duplicate attributes read as the first occurrence everywhere in sections
30 to 32.

### 30.4 Action parse

The action identity reads first for every action: `call-id` as a required
string, absent fails `MissingCallId` with the action tag as node and the
missing attribute source of section 30.2; an empty `call-id` is present
and kept. `call-creator` as an optional JID, absent or unparseable fails
`MissingCallCreator` with the action tag. Then per action. A finish step
on the action attributes runs where named; recorded errors there fail
`Attributes` with the action tag as node, except the video action whose
node name is `video` and the relay latency action whose node name is
`relaylatency`, which are also their tags.

- Offer: `caller_pn` optional JID, `caller_country_code` and
  `device_class` optional strings, `joinable` true only when the
  attribute is exactly `1`, `group_jid` optional JID, then finish.
  `is_video` is true when any child is tagged `video`. `audio` is every
  `audio` child in order parsed by the audio rule below.
- OfferNotice: `is_video` when `media` is exactly `video`, `is_group`
  when `type` is exactly `group`, then finish.
- PreAccept and Accept: finish, then `audio` as for offer. The finish
  runs before any audio child is read.
- Reject: `reason` optional string, then finish.
- Terminate: `reason` optional string; `duration` and `audio_duration`
  optional u64 reads kept only when they fit u32, so a value past u32
  gives absent with no recorded error, while an unparseable value records
  an attribute error and the finish then fails `Attributes`.
- Transport: `p2p-cand-round` and `transport-message-type` optional
  strings, then finish.
- RelayLatency: finish only.
- VideoState: `state` parsed as a Rust i32, absent or unparseable fails
  `InvalidVideoState` before the finish; the value maps through
  `video_state_from_code`. `orientation` is the action's own
  `device_orientation` under the section 30.3 rule 9 filter. `dec`
  optional string. A `voip_settings` attribute is read and discarded.
  Then finish.
- MuteV2: `mute-state` exactly `1` gives true and exactly `0` gives
  false; anything else, absent included, fails `InvalidMuteState` before
  the finish. Then finish.

The audio rule: `enc` is a required string, absent fails
`MissingAudioEncoding` with the missing attribute source; an empty `enc`
is kept. `rate` is an optional u64 read: absent or unparseable fails
`InvalidAudioRate` with the encoding, and the recorded error from an
unparseable rate is discarded with that failure. A rate past u32 fails
`AudioRateOverflow` with the encoding and the u64 rate. Then the audio
attributes finish, failing `Attributes` with node `audio` on any recorded
error; no read in the audio rule records except the rate read, which has
already failed or succeeded cleanly, so the finish never fails on a
present valid rate.

### 30.5 Ack and receipt builders

`build_offer_ack_receipt(call, own_ad)` gives absent unless the call
action is `Offer`. Otherwise a `receipt` node with attributes `to`
rendered from the call `from`, then `id` the stanza id verbatim, then
`from` rendered from `own_ad` when present, holding one `offer` child
with `call-id` then `call-creator` rendered and empty content.

`build_typed_call_ack(original, action_type)` gives absent when the
original tag is not `call`, when `action_type` is empty, or when the
original has no `id` or no `from` attribute. Otherwise an `ack` node
with empty content and attributes in order: `class` `call`, `id` the
original `id` verbatim, `to` the original `from` verbatim, `type` the
action type verbatim, then `participant` verbatim when present and not
equal as a string to `from`, then `recipient` verbatim when present.
Attribute values are copied as strings; nothing is parsed or rendered.

`build_call_video_ack(call, original)` gives absent when the call stanza
id is empty, else `build_typed_call_ack(original, "video")`. The call
action is not checked.

### 30.6 Candidate API additions

All in namespace `parcel8_iq_stanza`.

- `CallAudioCodec`, `RelayLatencyReport`.
- `CallAction` with `wire_tag()`, `debug()`, `call_id()`,
  `call_creator()`.
- `IncomingCall`.
- `CallParseError` with `code()`, `message()` and `debug()`.
- `parse_call_stanza(node)`.
- `build_offer_ack_receipt(call, own_ad)`,
  `build_typed_call_ack(original, action_type)`,
  `build_call_video_ack(call, original)`.

## 31. Group call builders slice 10c

This section is slice 10c. It covers the group call builders in
`stanza/group_call.rs` and the records from `types/group_call.rs` they
name, plus the sender identity role records the enc rekey builder names.
The group call parses are slice 10d in section 32. Nothing in this
section needs a clock, randomness or a network call. Wrapper ids and
request ids are arguments, as in the oracle.

### 31.1 Records and constants

`GROUP_CALL_MAX_PARTICIPANTS` is 32 and
`GROUP_CALL_MAX_REMOTE_PARTICIPANTS` is 31.
`group_call_min_remote_participants(group_bound)` is 1 when true and 2
when false.

`CallLinkMedia` is `Audio` or `Video`. `wire()` and `debug()` give
`audio` or `video` for wire and `Audio` or `Video` for debug.
`url_segment()` gives `voice` for audio and `video` for video.
`call_link_media_from_url_segment(segment)` gives `Video` for `video`,
`Audio` for `voice` or `audio`, compared case-insensitively over ASCII,
and absent otherwise; surrounding space is not trimmed.

`GroupCallDevice` has `jid`, `platform` an option of string, `pid` and
`capability_version` options of u32, and `capability` bytes.
`GroupCallDevice.new(jid)` gives absent platform, pid and version and
empty capability. `with_capability(version, capability)` sets the version
to present and the blob verbatim, keeping the other fields.

`GroupCallParticipant` has `jid`, `pn` an option of JID, `state` and
`participant_type` options of string, `error` an option of u32, and
`devices` a list of `GroupCallDevice`. `GroupCallParticipant.new(jid,
devices)` gives absent pn, state, type and error. `is_connected()` is
true only when `state` is present and exactly `connected`.

`GroupCallRelayEndpoint` has `relay_id`, `token_id` and `auth_token_id`
u32, `relay_name` string, `domain_name` an option of string, `rtt_ms` an
option of u32, `is_fna` bool, `address` bytes, `ipv4` an option of
string and `port` an option of u16.

`GroupCallRelay` has `transaction_id` and `self_pid` options of u32,
`uuid` and `participant_uuid` strings, `attribute_padding` bool,
`warp_mi_tag_len` an option of u32, `key` and `hbh_key` bytes, `tokens`
and `auth_tokens` lists of byte lists, and `endpoints` a list of
`GroupCallRelayEndpoint`.

`GroupCallUpdate` has `call_id` string, `call_creator` JID, `group_jid`
an option of JID, `transaction_id` u32, `media` string,
`connected_limit` u32, `joinable`, `av_upgradable` and `rekey_requested`
bool, `participants` a list of `GroupCallParticipant`, and `relay` an
option of `GroupCallRelay`. `connected_pids_complete()` is true when
every device of every connected participant has a present `pid`; with no
connected participant, or a connected participant with no devices, it is
true.

`GroupCallEncRekey` has `call_id`, `call_creator`, `transaction_id`,
`key_generation` and `encryption_version` u32, `encryption_type` string,
`ciphertext` bytes and `retry_count` u32.

`CallLink` has `token` string and `media` a `CallLinkMedia`. `url()` is
`https://call.whatsapp.com/` then the media url segment, then `/`, then
the token verbatim. `CallLinkPreview` has `token`, `media`, `creator`
JID, `creator_pn` an option of JID, and `waiting_room_enabled` and
`is_admin` bool. `WaitingRoomUser` has `jid`, `pn` an option of JID and
`state` string. `WaitingRoom` has `call_id`, `call_creator`,
`link_token` string, `media`, `enabled` and `is_admin` bool,
`transaction_id` an option of u32, and `users` a list of
`WaitingRoomUser`. `CallLinkJoin` has `token`, `media`, `call_id`,
`call_creator`, `waiting_room_enabled`, `in_waiting_room` and `is_admin`
bool, `waiting_room` an option of `WaitingRoom`, and `group` an option of
`GroupCallUpdate`. `pending_waiting_room()` gives the waiting room when
`in_waiting_room` is true and a room is present, else absent.

`ScreenShareState` is `Started` with code 1 or `Stopped` with code 2.
`code()` gives the code and `debug()` the variant name.
`ScreenShare` has `state`, `version` u32 and `screen_share_id` an option
of u32. `ScreenShare.new(state, screen_share_id)` sets version 2.

`PrimaryDeviceIdentityPolicy` is `Omit` or `AttachWhenAvailable`, with
`debug()` giving the variant name. `SenderIdentityRole` is `Companion`,
`MobilePrimary(policy)` or `Unknown`, with `debug()` giving `Companion`,
`MobilePrimary(Omit)`, `MobilePrimary(AttachWhenAvailable)` or
`Unknown`. `DeviceIdentityError` is `UnknownRole` with message
`unknown sending identity role` or `MissingAccount` with message
`pkmsg requires <device-identity> but no ADV account is present`;
`code()` gives the variant name and `debug()` gives the message.

### 31.2 Build error

`GroupCallBuildError` variants with `code()` giving the variant name and
`message()` and `debug()` both giving the message text:

- `MissingCallId`: `call id is required`.
- `MissingStanzaId`: `call stanza id is required`.
- `MissingCreator`: `call creator is required`.
- `GroupOfferNeedsRemote`:
  `group-bound offer requires self and at least one remote participant`.
- `OfferNeedsTwoRemotes`:
  `group offer requires self and at least two remote participants`.
- `TooManyParticipants { actual }`:
  `group offer has {actual} participants, maximum is 32`.
- `InvalidAudioRate`: `group offer audio rate must be non-zero`.
- `InvalidGroupJid`: `group offer group_jid must use @g.us`.
- `MissingInviteTarget`: `group invite target is required`.
- `MissingInviteDevices`: `group invite requires at least one target device`.
- `MissingInviteRoster`: `group invite requires an active roster`.
- `InvalidOrientation`:
  `group invite device orientation must be quarter turns in 0..=3`.
- `MissingParticipantJid { participant }`:
  `participant {participant} has no jid`.
- `MissingParticipantDevices { participant }`:
  `participant {participant} has no devices`.
- `MissingParticipantDeviceJid { participant, device }`:
  `participant {participant} device {device} has no jid`.
- `DeviceIdentity { source }`: the message is the `DeviceIdentityError`
  message verbatim.
- `MissingTransactionId`: `group epoch transaction id must be non-zero`.
- `EpochTargetMismatch`:
  `group epoch ciphertext target does not match stanza target`.
- `EmptyEpochCiphertext`: `group epoch ciphertext is empty`.
- `UnsupportedEpochEncryption`: `unsupported group epoch encryption type`.
- `MissingDeviceIdentity`: `pre-key group epoch requires device identity`.
- `MissingLinkToken`: `call-link token is required`.
- `MissingLinkCapability`: `call-link capability is required`.
- `MissingRequestId`: `call request id is required`.
- `MissingWaitingRoomUser`: `waiting-room user is required`.
- `MissingRaiseHandTarget`: `raise-hand target is required`.
- `MissingScreenShareTarget`: `screen-share target is required`.

Indices are zero based. The shared identity check runs in this order:
empty call id fails `MissingCallId`, then empty stanza or request id
fails `MissingStanzaId`, then a creator with an empty user fails
`MissingCreator`. A JID with an empty user is the empty JID of its
server; rendering and server checks below use the record fields, not the
rendered string.

### 31.3 Shared node shapes

A call wrapper is a `call` node with attributes `to` rendered then `id`
verbatim, holding exactly one action child. The call server JID for a
call id is the JID with that user on the call server, rendering
`{call_id}@call`; for an empty user it renders `call`. An action node
carries `call-id` then `call-creator` rendered, then the attributes the
subsection names, in the named order.

An audio child is `audio` with `enc=opus` then `rate` verbatim and empty
content. A video offer child is `video` with attributes `enc=h.264`,
`dec=H264`, `screen_width=1920`, `screen_height=1080`,
`device_orientation` the decimal orientation, in that order, and empty
content. A destination child holds one `to` per device JID in order,
each with only `jid` rendered and empty content.

The group users build takes participants, an optional video creator JID
and a video flag, and fails with `GroupCallBuildError`. Per participant
in order, with its zero based index: an empty user fails
`MissingParticipantJid`, then no devices fails
`MissingParticipantDevices`. Per device in order: an empty user fails
`MissingParticipantDeviceJid`. A device node is `device` with `jid`
rendered. When the device capability blob is non-empty it holds one
`capability` child with the blob as bytes content and, when a capability
version is present, attribute `ver` its decimal string; with no version
the child has no attributes. When the video flag is true, a video creator
is present, and the device JID with agent and device cleared equals the
creator with agent and device cleared, a blob equal to `CAPABILITY_OFFER`
becomes `CAPABILITY_VIDEO_OFFER` and a blob equal to
`CAPABILITY_STANDARD_OPUS_OFFER` becomes
`CAPABILITY_STANDARD_OPUS_VIDEO_OFFER`; any other blob is verbatim. With
an empty blob the device node has empty content. A user node is `user`
with `jid` rendered, then `state` verbatim when present, holding the
device nodes. Participant pn, type and error are not written. Device
platform and pid are not written.

### 31.4 Active group preaccept and accept

`build_active_group_preaccept(call_id, call_creator, request_id, video)`
runs the identity check with the request id as stanza id, then builds
section 29 `build_preaccept` to the call server JID for the call id, with
wrapper id the request id, audio rates the single rate `16000`, and the
video flag. It fails with `GroupCallBuildError`.

`build_active_group_accept(call_id, call_creator, request_id, video)`
runs the identity check, then section 29 `build_accept` to the call
server JID with id the request id, audio rates `16000`, no relay te, rte,
voip settings, capability or abtest values, and the video flag.

### 31.5 Initial group offer

`InitialGroupOfferParams` has `call_id`, `id`, `call_creator`,
`group_jid` an option of JID, `participants`, `audio_rate` u32 and
`video` bool. `build_initial_group_offer(params)` fails with
`GroupCallBuildError`, checks in this order:

1. The identity check on call id, id and creator.
2. Fewer participants than one plus the minimum remote count for a
   present group JID: with a group JID present fails
   `GroupOfferNeedsRemote`, without fails `OfferNeedsTwoRemotes`. So a
   group-bound offer needs at least 2 participants and an ad-hoc offer at
   least 3.
3. More than 32 participants fails `TooManyParticipants` with the count.
4. A zero audio rate fails `InvalidAudioRate`.
5. The group users build with video creator the call creator and the
   video flag; its failures surface here, before the group JID server
   check.
6. A present group JID whose server is not the group server fails
   `InvalidGroupJid`.

The action is `offer` with `call-id`, `call-creator`, then `group-jid`
rendered when present. Children in order: an audio child with the decimal
audio rate, a video offer child with orientation 0 when video, a `net`
child with `medium=3` and empty content, and a `group_info` child with no
attributes holding the user nodes. The wrapper goes to the call server
JID for the call id with id the params id.

### 31.6 Group invite offer

`GroupInviteOfferParams` has `call_id`, `id`, `to_jid`, `call_creator`,
`target_devices` a list of JIDs, `participants`, `video` bool and
`device_orientation` u8. `build_group_invite_offer(params)` fails with
`GroupCallBuildError`, checks in this order: the identity check; a target
with an empty user fails `MissingInviteTarget`; no target devices fails
`MissingInviteDevices`; no participants fails `MissingInviteRoster`; an
orientation past 3 fails `InvalidOrientation`; then the group users
build with no video creator and the video flag false, so capability
blobs are verbatim even on a video invite.

The action is `offer` with `call-id` and `call-creator`. Children in
order: an audio child with rate `16000`, a video offer child with the
params orientation when video, a `net` child with `medium=2`, a
destination child over the target devices, and a `group_info` child
holding the user nodes. The wrapper goes to `to_jid` with id the params
id. There is no participant count limit and no group JID attribute.

### 31.7 Enc rekey build and receipts

`GroupEncRekeyParams` has `call_id`, `id`, `to_jid`, `call_creator`,
`transaction_id` u32, `device_key` an `OfferDeviceKey` from section 29.5
and `device_identity` an option of bytes.

`build_group_enc_rekey(params)` is the role form with role `Companion`.
`build_group_enc_rekey_for_role(params, role)` fails with
`GroupCallBuildError`, checks in this order:

1. Role `Unknown` fails `DeviceIdentity` carrying `UnknownRole`, before
   every other check.
2. The effective device identity is absent for role
   `MobilePrimary(Omit)` whatever the params carry, and the params value
   for every other role.
3. The identity check on call id, id and creator.
4. A zero transaction id fails `MissingTransactionId`.
5. A device key JID not equal to `to_jid` as a whole record, agent and
   device included, fails `EpochTargetMismatch`.
6. An empty ciphertext fails `EmptyEpochCiphertext`.
7. An enc type other than exactly `msg` or `pkmsg` fails
   `UnsupportedEpochEncryption`.
8. Enc type `pkmsg` with no effective identity and role `Companion`
   fails `MissingDeviceIdentity`. A mobile primary role never fails here.

The action is `enc_rekey` with `call-id`, `call-creator`, then
`transaction-id` decimal. Children in order: an `encopt` child with
`keygen=2` and empty content; an `enc` child with attributes `v=2`,
`type` verbatim, `count=0` and the ciphertext as bytes content; and,
when an effective identity is present, a `device-identity` child with
those bytes and no attributes, present even when empty. The wrapper goes
to `to_jid` with id the params id.

`build_enc_rekey_receipt(to_jid, stanza_id, rekey)` is a `receipt` node
with attributes `to` rendered then `id` verbatim, holding one
`enc_rekey` child with `call-id` then `call-creator` rendered from the
rekey record and empty content. Nothing is validated.

`build_enc_rekey_retry_receipt(to_jid, stanza_id, rekey,
registration_id)` is a `receipt` node with attributes `to` rendered,
`id` verbatim, then `type=enc_rekey_retry`, holding an `enc_rekey` child
with attributes `call-creator` rendered, `call-id`, then `count` the
decimal of retry count plus one computed in u64, so a maximum u32 retry
count gives `4294967296`, and a `registration` child with the
registration id as four big endian bytes and no attributes.

### 31.8 Call link builders

A call service request wraps an action to the empty call server JID,
rendering `call`, with id the request id. An empty request id fails
`MissingRequestId`; that check runs after the action is built, so the
token and capability checks below come first.

A token is missing when trimming Unicode whitespace from both ends leaves
it empty. The token written is verbatim, untrimmed.

- `build_call_link_create(media, request_id)` fails with
  `GroupCallBuildError`. The action is `link_create` with attribute
  `media` the media wire string and empty content.
- `build_call_link_query(token, media, request_id)`: a missing token
  fails `MissingLinkToken`. The action is `link_query` with `token`
  verbatim then `media`, empty content.
- `build_call_link_join(token, media, request_id)` is the capability form
  with `CAPABILITY_VIDEO_OFFER` for video media and `CAPABILITY_OFFER`
  for audio.
- `build_call_link_join_with_capability(token, media, request_id,
  capability)`: a missing token fails `MissingLinkToken`, then an empty
  capability fails `MissingLinkCapability`. The action is `link_join`
  with `token` then `media`. Children in order: an audio child with rate
  `16000`; when video, a `video` child with attributes `dec=H264` then
  `device_orientation=0` and empty content; a `net` child with
  `medium=2`; a `capability` child with `ver=1` and the capability bytes
  verbatim.

### 31.9 Waiting room, raise hand and screen share builders

Each builder in this subsection runs the identity check on call id,
request id and creator first and fails with `GroupCallBuildError`. The
wrapper goes to the call server JID for the call id with id the request
id, except raise hand and screen share, whose wrapper goes to `to_jid`.

- `build_waiting_room_toggle(call_id, creator, enabled, request_id)`:
  action `waiting_room_toggle` with `call-id`, `call-creator`, then
  `enabled` `1` or `0`, empty content.
- `build_waiting_room_heartbeat(call_id, creator, request_id)`: action
  `heartbeat` with `call-id`, `call-creator`, then `type=waiting_room`,
  empty content.
- `build_waiting_room_admit(call_id, creator, user, request_id)` and
  `build_waiting_room_deny(call_id, creator, user, request_id)`: a user
  with an empty user part fails `MissingWaitingRoomUser`. The action tag
  is `waiting_room_admit` or `waiting_room_deny` with `call-id` and
  `call-creator`, holding one `user` child with `jid` rendered and empty
  content.
- `build_raise_hand(call_id, to_jid, creator, request_id, raised)`: a
  target with an empty user part fails `MissingRaiseHandTarget`. The
  action is `user_action` with `call-id`, `call-creator`, then
  `action=raise_hand`, holding one `raise_hand` child with attribute
  `raise-hand-state` `1` or `0` and empty content.
- `build_screen_share(call_id, to_jid, creator, request_id, state,
  screen_share_id)`: a target with an empty user part fails
  `MissingScreenShareTarget`. The action is `screen_share` with
  `call-id`, `call-creator`, `screenshare_state` the decimal state code,
  `version=2`, then `screen_share_id` decimal when present, and empty
  content.

### 31.10 Candidate API additions

All in namespace `parcel8_iq_stanza`.

- `GROUP_CALL_MAX_PARTICIPANTS`, `GROUP_CALL_MAX_REMOTE_PARTICIPANTS`,
  `group_call_min_remote_participants(group_bound)`.
- `CallLinkMedia` with `wire()`, `debug()`, `url_segment()`, and
  `call_link_media_from_url_segment(segment)`.
- `GroupCallDevice` with `new(jid)` and
  `with_capability(version, capability)`, `GroupCallParticipant` with
  `new(jid, devices)` and `is_connected()`, `GroupCallRelayEndpoint`,
  `GroupCallRelay`, `GroupCallUpdate` with `connected_pids_complete()`,
  `GroupCallEncRekey`, `CallLink` with `url()`, `CallLinkPreview`,
  `WaitingRoomUser`, `WaitingRoom`, `CallLinkJoin` with
  `pending_waiting_room()`, `ScreenShareState` with `code()` and
  `debug()`, `ScreenShare` with `new(state, screen_share_id)`.
- `PrimaryDeviceIdentityPolicy` and `SenderIdentityRole` with `debug()`,
  `DeviceIdentityError` with `code()`, `message()` and `debug()`.
- `GroupCallBuildError` with `code()`, `message()` and `debug()`.
- `build_active_group_preaccept(call_id, call_creator, request_id,
  video)`, `build_active_group_accept(call_id, call_creator, request_id,
  video)`.
- `InitialGroupOfferParams`, `build_initial_group_offer(params)`,
  `GroupInviteOfferParams`, `build_group_invite_offer(params)`.
- `GroupEncRekeyParams`, `build_group_enc_rekey(params)`,
  `build_group_enc_rekey_for_role(params, role)`,
  `build_enc_rekey_receipt(to_jid, stanza_id, rekey)`,
  `build_enc_rekey_retry_receipt(to_jid, stanza_id, rekey,
  registration_id)`.
- `build_call_link_create(media, request_id)`,
  `build_call_link_query(token, media, request_id)`,
  `build_call_link_join(token, media, request_id)`,
  `build_call_link_join_with_capability(token, media, request_id,
  capability)`.
- `build_waiting_room_toggle(call_id, creator, enabled, request_id)`,
  `build_waiting_room_heartbeat(call_id, creator, request_id)`,
  `build_waiting_room_admit(call_id, creator, user, request_id)`,
  `build_waiting_room_deny(call_id, creator, user, request_id)`,
  `build_raise_hand(call_id, to_jid, creator, request_id, raised)`,
  `build_screen_share(call_id, to_jid, creator, request_id, state,
  screen_share_id)`.

## 32. Group call parses slice 10d

This section is slice 10d. It covers the group call parses in
`stanza/group_call.rs` and their integration into `parse_call_stanza`:
group update, enc rekey, waiting room, raise hand, screen share, the
group invite snapshot on an offer, the initial group call ack, the call
link acks and the waiting room acks. It closes parcel 8: after this
slice the only declared out parts of `stanza/call.rs` and
`stanza/group_call.rs` are the feature gated `voip-control` media offer
capture and the retained byte accounting named in section 32.9. Nothing
in this section needs a clock, randomness or a network call.

### 32.1 Parse error and shared reads

`GroupCallParseError` variants with `code()` giving the variant name and
`message()` and `debug()` both giving the message text:

- `MissingGroupInfo`: `group_update is missing group_info`.
- `InvalidSnapshotEnvelope`: `unexpected group snapshot envelope`.
- `OfferRejected { error }`: `group offer rejected with error {error}`.
- `GroupJidMismatch`: `group_info group-jid does not match offer`.
- `CallIdMismatch`: `group_info call-id does not match offer`.
- `CreatorMismatch`: `group_info call-creator does not match offer`.
- `ExpectedEncRekey`: `expected an enc_rekey stanza`.
- `MissingEncopt`: `enc_rekey is missing encopt`.
- `MissingEnc`: `enc_rekey is missing enc`.
- `UnsupportedEpochEncryption`: `unsupported group epoch encryption`.
- `MissingCiphertext`: `enc_rekey has no ciphertext`.
- `EmptyRequestedToken`: `requested call-link token is empty`.
- `MissingJoinResult`:
  `<link_join> ack has neither waiting_room nor group_info`.
- `WaitingRoomTokenMismatch`:
  `waiting-room token differs from the requested call link`.
- `WaitingRoomNotEnabled`:
  `<link_join> waiting-room-only ack is not enabled`.
- `WaitingRoomIdentityMismatch`:
  `waiting-room and admitted group identities differ`.
- `WaitingRoomMediaMismatch`:
  `waiting-room and admitted group media modes differ`.
- `ExpectedWaitingRoomUpdate`: `expected a waiting_room_update stanza`.
- `MissingWaitingRoom`: `waiting_room_update is missing waiting_room`.
- `WaitingRoomUpdateMismatch`: `waiting-room update identity mismatch`.
- `ExpectedWaitingRoom`: `expected a waiting_room stanza`.
- `WaitingRoomUserLimit`: `waiting-room snapshot exceeds the user limit`.
- `WaitingRoomByteLimit`:
  `waiting-room snapshot exceeds the retained-byte limit`.
- `ExpectedUserAction`: `expected a user_action stanza`.
- `UnsupportedUserAction`: `unsupported group user action`.
- `MissingRaiseHand`: `user_action is missing raise_hand`.
- `InvalidRaiseHandState`: `invalid raise-hand-state`.
- `ExpectedScreenShare`: `expected a screen_share stanza`.
- `UnsupportedScreenShareState`: `unsupported screen-share state`.
- `InvalidAckEnvelope { expected }`:
  `unexpected {expected} ack envelope`.
- `AckRejected { expected, error }`:
  `{expected} rejected with error {error}`.
- `MissingAckPayload { expected }`: `<ack type={expected}> missing payload`.
- `UnsupportedLinkMedia`: `unsupported call-link media`.
- `UnexpectedAttributes`: `unexpected group-call attributes`.
- `MissingStringAttribute`: `missing group-call string attribute`.
- `MissingJidAttribute`: `missing or invalid group-call jid`.
- `MissingIntegerAttribute`: `missing group-call integer attribute`.
- `InvalidIntegerAttribute`: `invalid group-call integer attribute`.

Shared reads over a node, in the order each parse names them. A required
string is the attribute verbatim when present and non-empty, else fails
`MissingStringAttribute`; an empty value fails the same way. A required
JID is the attribute parsed as a JID, absent or unparseable fails
`MissingJidAttribute`. An optional u32 is absent when the attribute is
absent, the Rust u32 parse when present, and fails
`InvalidIntegerAttribute` when present and unparseable, empty included.
A required u32 is the optional read, absent failing
`MissingIntegerAttribute`. A bool attribute is true only when exactly
`1`. Optional string and JID reads keep empty strings and give absent on
an unparseable JID, recording nothing that can fail later, except where
a finish step is named: the finish fails `UnexpectedAttributes` when an
earlier optional JID read on the same node saw an unparseable value or an
earlier optional u64 read saw an unparseable value. Unknown extra
attributes never fail a finish.

### 32.2 Group snapshot parse

Three envelopes share one snapshot parse. `parse_group_invite_snapshot`
takes an `offer` node and gives an option of `GroupCallUpdate`.
`parse_group_update` takes a `group_update` node and gives a
`GroupCallUpdate`. `parse_initial_group_call_ack` takes an `ack` node and
gives an option. Each fails with `GroupCallParseError`. A node with any
other tag fails `InvalidSnapshotEnvelope`, checked first.

On the ack envelope only, the `error` attribute is a status: absent,
empty, `0` and `207` proceed; any other value fails `OfferRejected`
with that value verbatim, before the snapshot is read.

The snapshot is the first `group_info` child. Without one, the offer and
ack envelopes give absent and the update envelope fails
`MissingGroupInfo`.

Identity: on the offer and update envelopes `call-id` is a required
string and `call-creator` a required JID on the envelope node; on the ack
envelope both are required on the `group_info` child instead. On the
update envelope the envelope attributes then finish. The group info then
parses:

- `group-jid` optional JID, `media` required string, in that order.
- `transaction-id` and `connected-limit`: required u32 on the offer and
  update envelopes; on the ack envelope optional u32 defaulting to 0,
  still failing `InvalidIntegerAttribute` when present and unparseable.
- `joinable` and `rekey_requested` are the bool attributes `joinable` and
  `rekey` on the group info.
- `participants` is every `user` child in order; other children are
  skipped. No count limit applies.
- `av_upgradable` starts false and `relay` absent.

A participant: `jid` required JID, `pn` the optional JID attribute
`user_pn`, `state` the `state` attribute kept only when present and
non-empty, `participant_type` the `type` attribute verbatim, `error` an
optional u32, then `devices` every `device` child in order. A device:
`jid` required JID, `platform` optional string, `pid` optional u32, then
the first `capability` child: `capability_version` its optional u32
attribute `ver`, failing when present and unparseable, and `capability`
its bytes content, empty when the content is not bytes. Without a
capability child the version is absent and the blob empty.

Envelope finishing, after the group info parses:

- Offer: when the offer carries a parseable `group-jid` attribute, a
  nested group JID present and different fails `GroupJidMismatch`, and
  the update group JID becomes the offer value. An unparseable offer
  `group-jid` is ignored. Then a `call-id` attribute on the group info
  present and different from the update call id fails `CallIdMismatch`;
  an empty one differs unless the call id is empty, which the required
  read already excluded. Then a parseable `call-creator` on the group
  info different from the update creator fails `CreatorMismatch`; an
  unparseable one is ignored. Then a `joinable` attribute on the offer,
  any value, sets `joinable` to whether it is exactly `1`, overriding the
  group info value.
- Update: `av_upgradable` is true when the first `av_upgrade` child has
  attribute `av-upgradable` exactly `1`. `relay` is the first `relay`
  child parsed by section 32.3 when present.
- Ack: `relay` as on update. The ack identity attributes on the group
  info are the update identity, so no mismatch checks run.

### 32.3 Group relay parse

A relay node reads, in order: `transaction-id` optional u32, `self_pid`
optional u32, `uuid` required string, `participant_uuid` required
string, `attribute_padding` the bool attribute of that name,
`warp_mi_tag_len` optional u32. `key` is the bytes content of the first
`key` child and `hbh_key` of the first `hbh_key` child, empty when the
child is absent or its content is not bytes.

`tokens` collects the `token` children and `auth_tokens` the
`auth_token` children, each by the indexed rule: a child whose content
is not bytes is skipped and consumes no slot. The index is the `id`
attribute parsed as a Rust unsigned integer of machine width, or the
current list length when absent or unparseable. An index of 64 or more
skips the child. The list grows with empty byte lists up to the index
and the child bytes replace that slot, so a later child at the same
index wins and gaps stay empty.

`endpoints` is every `te2` child in order. An endpoint reads in order:
`relay_id` required u32; `token_id` optional u32, falling back to a
required u32 `xtoken_id` only when `token_id` is absent, so a present
unparseable `token_id` fails instead of falling back; `auth_token_id`
optional u32 defaulting to 0; `relay_name` required string;
`domain_name` optional string; `rtt_ms` the optional u32 attribute
`c2r_rtt`; `is_fna` the bool attribute of that name. `address` is the
bytes content, empty when not bytes. When the address is exactly 6
bytes, `ipv4` is the dotted decimal of the first four bytes and `port`
the big endian u16 of the last two; otherwise both are absent.

### 32.4 Enc rekey parse

`parse_group_enc_rekey(node)` fails with `GroupCallParseError`. A tag
other than `enc_rekey` fails `ExpectedEncRekey`. Then `call-id` required
string, `call-creator` required JID, `transaction-id` required u32, then
the attributes finish. The first `encopt` child absent fails
`MissingEncopt`, then the first `enc` child absent fails `MissingEnc`.
`key_generation` is the required u32 attribute `keygen` on the encopt,
`encryption_type` the required string `type` on the enc,
`encryption_version` the required u32 `v` on the enc, and `retry_count`
the optional u32 `count` on the enc read leniently: absent or
unparseable gives 0 and never fails. A key generation other than 2, an
encryption version other than 2, or a type other than exactly `msg` or
`pkmsg` fails `UnsupportedEpochEncryption`. The ciphertext is the enc
bytes content, absent, not bytes or empty failing `MissingCiphertext`.

### 32.5 Call link and waiting room acks

The ack envelope check for an expected type: the tag must be `ack`, the
`class` attribute exactly `call` and the `type` attribute exactly the
expected type, else `InvalidAckEnvelope` with the expected type. Then a
present non-empty `error` attribute fails `AckRejected` with the
expected type and the error verbatim; an empty error proceeds. Note the
initial group call ack of section 32.2 does not run this check: its
`error` is the offer status there.

`parse_call_link_create_ack(node)` runs the envelope check for
`link_create`, then the first `link_create` child absent fails
`MissingAckPayload`. On that child, `token` required string then `media`
required string parsed as a call link media wire value, exactly `audio`
or `video`, else `UnsupportedLinkMedia`.

`parse_call_link_query_ack(node)` is the same shape for `link_query`,
then on the child: `token`, `media` as above, `creator` the required JID
attribute `link_creator`, `creator_pn` the optional JID
`link_creator_pn`, and from the first `waiting_room` child when present
the bool attributes `enabled` and `is_admin`, both false without one.
The waiting room child is not parsed further here.

The waiting room snapshot parse takes a `waiting_room` node; any other
tag fails `ExpectedWaitingRoom`. Reads in order: `call-id` required
string, `call-creator` required JID, `link_token` the required string
attribute `link-token`, `media` required string parsed as above, `enabled`
and `is_admin` bool attributes, `transaction-id` optional u32. Then
`users` over the `user` children in order, other children skipped: a
129th user child fails `WaitingRoomUserLimit` before that user is read.
Each user reads `jid` required JID, `pn` optional JID `user_pn`, `state`
required string. Retained bytes accumulate per user and past 1048576
fails `WaitingRoomByteLimit`; the exact accounting is section 32.9.

`parse_call_link_join_ack(node, requested_token)` fails with
`GroupCallParseError`. An empty requested token fails
`EmptyRequestedToken` before the envelope check; a whitespace token is
not empty here. Then the envelope check for `link_join`. Then the first
`waiting_room` child, when present, parses as a snapshot, and the group
snapshot parses as the initial group call ack over the same node, in
that order, so a waiting room failure surfaces before a group failure
and an ack `error` of `207` still delivers the group snapshot while any
other non-empty error except `0` already failed the envelope check. With
neither waiting room nor group snapshot the parse fails
`MissingJoinResult`. Identity comes from the waiting room when present,
else from the group snapshot with the group media parsed as a call link
media, failing `UnsupportedLinkMedia` when it is neither `audio` nor
`video`, and waiting room enabled and admin false. Then, in order: a
waiting room whose link token differs from the requested token fails
`WaitingRoomTokenMismatch`; no group snapshot and waiting room not
enabled fails `WaitingRoomNotEnabled`; a group snapshot whose call id
or creator differs from the chosen identity fails
`WaitingRoomIdentityMismatch`; a group snapshot whose media string
differs from the chosen media wire string fails
`WaitingRoomMediaMismatch`. The result token is the requested token
verbatim, `in_waiting_room` is true only with a waiting room present,
enabled, and no group snapshot.

`parse_call_link_join_call_id(node)` runs the envelope check for
`link_join`, then reads the required string `call-id` on the first
`waiting_room` child when present and on the first `group_info` child
when present, waiting room first. Both present and equal gives that id;
both present and different fails `WaitingRoomIdentityMismatch`; exactly
one gives it; neither fails `MissingJoinResult`.

`parse_waiting_room_toggle_ack(node)`,
`parse_waiting_room_admit_ack(node)` and
`parse_waiting_room_deny_ack(node)` run the envelope check for
`waiting_room_toggle`, `waiting_room_admit` and `waiting_room_deny` and
give true on success.

### 32.6 Waiting room update, raise hand and screen share parses

`parse_waiting_room_update(node)` fails with `GroupCallParseError`. A
tag other than `waiting_room_update` fails `ExpectedWaitingRoomUpdate`.
Then `call-id` required string, `call-creator` required JID, then the
attributes finish. The first `waiting_room` child absent fails
`MissingWaitingRoom`; it parses as a snapshot, and a snapshot call id or
creator different from the envelope identity fails
`WaitingRoomUpdateMismatch`.

`parse_raise_hand(node)` gives a bool and fails with
`GroupCallParseError`. A tag other than `user_action` fails
`ExpectedUserAction`. Reads in order: `action` required string,
`call-id` required string, `call-creator` required JID, then the
attributes finish. An action other than exactly `raise_hand` fails
`UnsupportedUserAction`. The first `raise_hand` child absent fails
`MissingRaiseHand`. Its `raise-hand-state` attribute exactly `1` gives
true, exactly `0` gives false, anything else including absent fails
`InvalidRaiseHandState`.

`parse_screen_share(node)` fails with `GroupCallParseError`. A tag other
than `screen_share` fails `ExpectedScreenShare`. Reads in order:
`call-id` required string, `call-creator` required JID,
`screenshare_state` required u32, mapped to a state only when the value
fits i32 and is 1 or 2, else `UnsupportedScreenShareState`, `version`
required u32, `screen_share_id` optional u32, then the attributes
finish. The version is kept verbatim, any u32.

`build_call_control_ack(original, action_type)` is section 30.5
`build_typed_call_ack` under this name.

### 32.7 Integration into `parse_call_stanza`

Section 30.3 and 30.4 extend to the group actions. The action identity
reads of section 30.4 run first for every action, group included, so a
missing `call-id` on a group action fails `MissingCallId` and a missing
or unparseable `call-creator` fails `MissingCallCreator`, before the
group parse. Then:

- `group_update` parses by `parse_group_update`, `enc_rekey` by
  `parse_group_enc_rekey`, `waiting_room_update` by
  `parse_waiting_room_update`, each over the action child, giving the
  `GroupUpdate`, `EncRekey` and `WaitingRoomUpdate` variants. The
  identity the group parse re-reads is the same node identity.
- `user_action` gives `RaiseHand` with the section 30.4 identity and
  `raised` from `parse_raise_hand` over the action child.
- `screen_share` gives `ScreenShare` with the identity and the record
  from `parse_screen_share`.
- A group parse failure inside `parse_call_stanza` fails `Group` carrying
  the group error message verbatim as its source.
- On an offer, after the action parses, `group` is
  `parse_group_invite_snapshot` over the offer child; its failure also
  fails `Group`. On every other action `group` is absent.
- The wrapper timestamp rule of section 30.3 already names `enc_rekey` as
  the only action that may omit `t`.

### 32.8 Candidate API additions

All in namespace `parcel8_iq_stanza`.

- `GroupCallParseError` with `code()`, `message()` and `debug()`.
- `parse_group_invite_snapshot(node)`, `parse_group_update(node)`,
  `parse_initial_group_call_ack(node)`, `parse_group_enc_rekey(node)`.
- `parse_call_link_create_ack(node)`, `parse_call_link_query_ack(node)`,
  `parse_call_link_join_ack(node, requested_token)`,
  `parse_call_link_join_call_id(node)`.
- `parse_waiting_room_update(node)`,
  `parse_waiting_room_toggle_ack(node)`,
  `parse_waiting_room_admit_ack(node)`,
  `parse_waiting_room_deny_ack(node)`.
- `parse_raise_hand(node)`, `parse_screen_share(node)`,
  `build_call_control_ack(original, action_type)`.

### 32.9 Declared gaps

The waiting room retained byte limit keeps its error and its 1048576
threshold, and a single user whose state alone passes the threshold
fails `WaitingRoomByteLimit`. The exact per user accounting is the
oracle struct size plus heap capacities, which is not wire behavior; the
candidate counts a fixed per user allowance plus the user, pn and state
string lengths, so the exact boundary user count at a given string size
is not pinned. The user count limit of 128 is exact.

The `voip-control` media offer capture, relay data parsing and the
client dispatch, call state machines and media stay out, as in section
29. Serde forms of the call and group call records stay out.
