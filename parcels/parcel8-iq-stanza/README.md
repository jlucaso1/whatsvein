# parcel8-iq-stanza

Typed IQ layer over the binary node model. `InfoQuery` build and response
checks, the small IQ specs (keepalive, passive, dirty bits, media conn,
spam report, newsletter my add-ons, remove companion device, set status
text), the group IQ specs (create, query, participating, batch,
participant actions, toggles, link and join flows, pictures, reports,
group notifications in legacy and normalized forms with create, link,
unlink and suggestion projections, device notifications, business
notifications, privacy settings, blocklist, contacts profile picture,
prekeys, usync, AB props with the catalog and stream consume,
MEX response parse with detailed retry hints and query build, bot list and business profile, contextual
response contracts with correlated parses and rejection forms, call stanza
builders, 1:1 parse, group call builders and parses),
chatstate parse, and the small pure stanza parsers (notification
helpers, connect failure, relay latency, wire vocabularies, message
stanza attributes).
Behaviour follows the sealed parcel 8 contract
(`contract/sealed/parcel8/PUBLIC_SPEC.md`); divergences from the Rust
oracle, including its asymmetries, are bugs here.

Std and official Blood packages only. No third-party dependencies.

## Files

- `jid.blood` - JID parse, render and families.
- `node.blood` - node model, attribute lookups, required helpers.
- `errors.blood` - JID and IQ parse errors, Rust integer parse helpers.
- `infoquery.blood` - `InfoQuery`, envelope build and check, IQ targets.
- `specs.blood` - keepalive, passive, dirty bits, remove device, status text.
- `mediaconn.blood` - media connection hosts, responses, debug redaction.
- `spam.blood` - spam flow, spam list node, spam report spec.
- `newsletter.blood` - newsletter my add-ons spec and parse.
- `chatstate.blood` - chat activity projection and stanza parse.
- `stanza_helpers.blood` - notification helpers, connect failure, relay latency.
- `wire_tags.blood` - info bulletin, stanza tag and notification type vocabularies.
- `message_stanza.blood` - typed message stanza attributes.
- `tctoken.blood` - trusted contact token math, issue spec, notification parse, cs token.
- `receipt.blood` - receipt participants, simple ids, delivery decision, downgrade.
- `group_enums.blood` - group wire enums, error taxonomy, validated strings.
- `group_participant.blood` - group participant details, responses, ephemeral settings.
- `group_metadata.blood` - group metadata, overview data, participating responses.
- `group_create.blood` - group create options and node, group and community create specs.
- `group_query.blood` - group query, participating specs and refresh, batch specs.
- `group_actions.blood` - participant actions, subject, description, leave, toggles.
- `group_link_join.blood` - link and unlink, linked queries, join flows, pictures, reports.
- `group_notif_identity.blood` - qualified JID classes, JS integer and time reads.
- `group_notif_types.blood` - group notification errors, context data, legacy and role types.
- `group_notif_legacy.blood` - legacy notification parse and groups dirty.
- `group_notif_create.blood` - strict participants and normalized create parse.
- `group_notif_link_suggest.blood` - normalized link, unlink and suggestion parses.
- `group_notif_normalized_types.blood` - normalized action types and notification result.
- `group_notif_action.blood` - normalized action parse.
- `group_notif_envelope.blood` - normalized envelope parse.
- `group_notif_adapter.blood` - legacy projection with context.
- `device_notif.blood` - device notification types, key index and device element build and parse, operation and notification parse, lid pn mapping.
- `business_notif.blood` - business notification types, verified name parse with certificate protobuf fill, notification parse with the remove, verified name, profile, product catalog and subscriptions branches.
- `privacy.blood` - privacy category and value wire tables, validation, settings fetch parse, set spec with disallowed lists, default disappearing mode spec.
- `blocklist.blood` - blocklist action, protocol node error forms, item request and entry node forms, response parse, get and update specs.
- `blocklist_conditional.blood` - conditional blocklist fetch with shape rules and item completeness counts.
- `contacts.blood` - profile picture fetch build and parse in regular and community forms, lookup helpers, set picture build and parse.
- `prekeys.blood` - prekey parse errors, fetch reason wire table, Kyber constants, count spec, digest spec.
- `prekeys_specs.blood` - fetch spec build, upload and rotate specs, Kyber node build and parse, PQ set and add specs.
- `prekeys_nodes.blood` - signed and one-time prekey protocol nodes, bundle user node build and parse.
- `prekeys_fetch.blood` - lenient fetch outcome parse with rejected devices, identity keys spec build and parse.
- `usync_query.blood` - usync wire enums, validation error, device sync hint, user input model and protocol kinds.
- `usync_query_build.blood` - typed query validation, query node build, query spec build and parse.
- `usync_response.blood` - subprotocol errors, neutral response parse and per protocol value parses.
- `usync_bot.blood` - bot profile result types and parse.
- `usync_specs.blood` - projection errors, is-on-WhatsApp spec, username lookup spec, user info spec.
- `usync_devices.blood` - device list and complete specs, LID query spec, flat device forms.
- `ab_catalog_types.blood` - AB catalog types, entry keys, fingerprints and lookup helpers.
- `ab_catalog_web0.blood` to `ab_catalog_web4.blood`, `ab_catalog_group.blood`, `ab_catalog_hybrid.blood` - generated registry lists. Regenerate with `tools/gen_ab_catalog.py`.
- `ab_catalog_historical.blood`, `ab_catalog_stale.blood` - generated historical, stale and watched lists.
- `ab_catalog_lists.blood` - catalog list assembly.
- `props_errors.blood` - props parse errors and integer parse helpers.
- `props_nodes.blood` - experiment and sampling prop nodes, config dispatch, props response node.
- `props_specs.blood` - props spec build, tree parse and stream consume, group props spec.
- `mex_types.blood` - MEX doc, GraphQL error and fatal types, duration refinement, response selection and stale query predicate.
- `mex_parse.blood` - MEX response JSON decode, data value conversion, plain and detailed parses.
- `mex_specs.blood` - MEX query spec build and parse forms, detailed spec wrapper.
- `mex_tests.blood` - MEX build, parse, fatal hint and direct parse tests.
- `bot.blood` - bot list theme, entry, section, default and list nodes, get bot list spec, Muse helpers.
- `hatch.blood` - Hatch bot profile AB prop parse, secure media and identity update decode.
- `business.blood` - business profile read spec and parse, day and hour mode wire enums.
- `business_update.blood` - business profile update validation and build, cover photo and catalog specs.
- `contextual_error.blood` - contextual response error taxonomy, rejection form, correlation and error code reads.
- `contextual_specs.blood` - country code and passive mode contextual specs and adapter.
- `contextual_groups.blood` - group accept, delete parent, join linked and set subject contextual specs and adapters.
- `contextual_tests.blood` - contextual correlation, fallback and rejection tests.
- `call_builders.blood` - call capability blobs and bits, elsewhere outcome, latency encoding, opus settings, video state, and offer, accept, preaccept, transport, relay latency, heartbeat, terminate, mute and reject builders.
- `call_tests.blood` - call builder and helper tests.
- `call_types.blood` - incoming call records, call actions, call parse errors.
- `call_parse.blood` - 1:1 call stanza parse with group integration, offer ack receipt, typed and video call acks.
- `group_call_types.blood` - group call records, call link media, sender identity roles.
- `group_parse_error.blood` - group call parse error taxonomy.
- `group_call_builders.blood` - group offer, enc rekey, call link, waiting room, raise hand and screen share builders.
- `group_call_parse.blood` - group snapshot, relay, enc rekey, call link and waiting room, raise hand and screen share parses.
- `call_parse_tests.blood` - call parse and group builder tests.
- `constants.blood` - namespaces and relay entry limit.

```bash
blood check
blood test
```
