# parcel8-iq-stanza

Typed IQ layer over the binary node model. `InfoQuery` build and response
checks, the small IQ specs (keepalive, passive, dirty bits, media conn,
spam report, newsletter my add-ons, remove companion device, set status
text), the group IQ specs (create, query, participating, batch,
participant actions, toggles, link and join flows, pictures, reports),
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
- `constants.blood` - namespaces and relay entry limit.

```bash
blood check
blood test
```
