# Sealed contract parcel 8 (IQ and stanza typed layer)

Designer read only the Rust oracle at `162a04aa152007cdb9f7fe817dfd8aa6381cc9d2` (crate `wacore`, mainly `src/iq`, `src/stanza`, `src/request.rs` and the small `src/types` records those files name, plus `wacore/binary` node and JID values) and parcels 0 to 7 as format models. No Blood port code was read for the design beyond the sealed specs of earlier parcels.
The Author receives only `PUBLIC_SPEC.md` plus this fixtures interface. Sealed check internals stay here.
The verifier decides pass or fail. `checks/run_checks.py` is the sealed runner. It generates one Blood test per check from the fixtures and runs it in the verifier overlay.

This parcel seals the typed IQ layer. Parcel 7 sealed message stanza parsing into an info record. This parcel seals `InfoQuery` build and response handling, the small specs that need no client state, chatstate, and the small pure stanza parsers. The full iq and stanza inventory with covered, partial and out status per file is in `coverage.md`. Parcel 8 is closed; declared gaps are named there.

## Files

- `PUBLIC_SPEC.md` - spec handed to the Author. No expected vectors.
- `fixtures/constants.json` - namespaces and the relay entry limit.
- `fixtures/jids.json` - JID parse anchor cases for this parcel copy.
- `fixtures/infoquery.json` - envelope build, envelope parse and IQ target cases.
- `fixtures/specs.json` - keepalive, passive, dirty bits, remove device, status text and spam report cases.
- `fixtures/mediaconn.json` - media conn build, parse, extended host and response, debug redaction cases.
- `fixtures/newsletter.json` - newsletter my add-ons build and parse cases.
- `fixtures/chatstate.json` - chat activity projection and chatstate parse cases.
- `fixtures/stanza_helpers.json` - notification timestamp, disappearing mode, connect failure and relay latency cases.
- `fixtures/wire_tags.json` - info bulletin, stanza tag, notification type and connect failure reason tables.
- `fixtures/message_stanza.json` - typed message stanza attribute parse and build cases.
- `fixtures/errors.json` - error taxonomy strings.
- `fixtures/receipt.json` - receipt participants, simple ids, delivery decision, downgrade and type wire cases.
- `fixtures/tctoken.json` - trusted contact token math, issue, notification, cs token and choice cases.
- `fixtures/groups.json` - group IQ enums, validated strings, create, metadata, query, participating, batch, participant action, toggle, link, join, membership request, picture and report cases.
- `fixtures/groupnotif.json` - group notification legacy parse, groups dirty, qualified identity and JS reads, normalized envelope and action parses, create, link, unlink, suggestion and with context cases.
- `fixtures/devicenotif.json` - device notification type wire table, key index list parse and build, device element parse and build, operation parse and notification parse cases.
- `fixtures/businessnotif.json` - business notification type wire table, verified level table, verified name parse with certificate fill cases, and business notification parse cases.
- `fixtures/privacy.json` - privacy category, value and disallowed action wire tables, validation tables, settings fetch build, parse and get cases, set build and parse cases, and default disappearing mode build cases.
- `fixtures/blocklist.json` - blocklist action wire table, item request and entry build and parse cases, response build and parse cases, get build and parse cases, conditional build and parse cases, and update build cases.
- `fixtures/contacts.json` - profile picture type wire table, fetch build and parse cases in regular and community forms, and set picture build and parse cases.
- `fixtures/prekeys.json` - prekey fetch reason wire table, count build and parse cases, fetch build and parse cases, identity keys build and parse cases, digest build and parse cases, upload, rotate, Kyber node, PQ set and add, signed and one-time node, and bundle user node cases.
- `fixtures/usync.json` - usync wire tables, query validation, build and spec cases, neutral response parse cases, is-on-WhatsApp build and parse cases, username lookup construction and parse cases, user info build and parse cases, device list build, parse and complete cases, LID query build and parse cases, and flat device form cases.
- `fixtures/props.json` - AB props catalog fingerprints and lookups, experiment and sampling prop build and parse cases, config dispatch cases, props response build and parse cases, props spec build, tree parse and stream consume cases, group props build and parse cases, and namespace and count constants.
- `fixtures/mex.json` - MEX query build cases, plain and detailed response parse cases, direct response JSON parse cases, GraphQL error method cases, fatal display cases, stale persisted query heuristic cases, and the namespace constant.
- `fixtures/bot.json` - slice 9a bot list spec, parse, Muse helper, Hatch profile and identity update cases.
- `fixtures/business.json` - slice 9a business profile read, update, cover photo and catalog cases.
- `fixtures/contextual.json` - slice 9b contextual spec build, plain and correlated parse, adapter parse, error taxonomy and rejection cases.
- `checks.json` and `checks.md` - 2785 numbered checks. Generated by the extractor, plus 4 runner invariants appended by the designer. Slice 4b checks are P8-521 to P8-844. Slice 5a checks are P8-845 to P8-932. Slice 5b checks are P8-933 to P8-1014. Slice 6 checks are P8-1015 to P8-1231. Slice 7a checks are P8-1232 to P8-1382. Slice 7b checks are P8-1383 to P8-1588. Slice 8a checks are P8-1589 to P8-1712. Slice 8b checks are P8-1713 to P8-1834. Slice 9a checks are P8-1835 to P8-2118. Slice 9b checks are P8-2119 to P8-2389. Slice 10a checks are P8-2390 to P8-2510. Slice 10b checks are P8-2511 to P8-2617. Slice 10c checks are P8-2618 to P8-2687. Slice 10d checks are P8-2688 to P8-2785. The first 2510 keep their ids and assertions.
- `fixtures/callbuild.json` - call capability constants and bit read, mlow gate, elsewhere outcome, latency encoding, opus settings, video state codes, and offer, accept, preaccept, transport, relay latency, relay latency report, heartbeat, terminate, video state, mute and reject build cases.
- `fixtures/callparse.json` - slice 10b 1:1 call stanza parse, offer ack receipt and typed video ack cases.
- `fixtures/groupbuild.json` - slice 10c group call types, active accept and preaccept, initial and invite offer, enc rekey and receipts, call link, waiting room, raise hand and screen share build cases.
- `fixtures/groupparse.json` - slice 10d group snapshot, relay, enc rekey, call link and waiting room ack, waiting room update, raise hand, screen share, control ack and `parse_call_stanza` integration cases.
- `checks/run_checks.py` - sealed runner. Generates the Blood harness from fixtures in the overlay.
- `coverage.md` - counts, full file inventory, mapping against Rust tests, pinned asymmetries, replicas and declared gaps.
- `oracle/` - Rust extractor that produced the fixtures by running the oracle, plus `seal.py`.
- `MANIFEST.json` and `MANIFEST.sha256` - seal over every file in this directory except the manifests themselves. The sha256 manifest also lists `MANIFEST.json`.

## Fixture interface

Bytes values use hex strings. Node values use `{"tag", "attrs": [[key, value]], "content"}` where content is null for no content, `{"bytes": hex}`, `{"string": s}` or `{"nodes": [...]}`. Query values use `{"namespace", "type", "to", "target", "id", "timeout_secs", "content"}` with content in the node content form and null for no content.
Parse cases carry `expect` as a success projection or `{"ok": false, "error": {"code", "message", "debug"}}`. Envelope parse cases carry the structured error fields instead of text. Taxonomy cases carry a `construct` key the runner maps to a candidate value.
The notification timestamp cases carry the oracle seconds reading plus `expect` as the candidate seconds option. The extractor asserts the oracle reading equals the spec rule for parseable values and falls back to now otherwise. The runner asserts the candidate option only.

## How the verifier consumes this

1. Verify manifest hashes and the exact file set.
2. Run `checks/run_checks.py` in the overlay. It generates `sealed_checks_gen/harness.blood` with one test per check and runs `blood test`.
3. Pass needs 2785 passed, 0 failed, 0 skipped and 0 refused, plus candidate `blood check` and `blood test`.

## Reproduce fixtures (designer and verifier only)

```sh
export PATH=$HOME/.cargo/bin:$PATH
export CARGO_TARGET_DIR=$PWD/.cache/oracle-target
export CARGO_HOME=$PWD/.cache/cargo
cargo run --release --offline -j 2 --manifest-path contract/sealed/parcel8/oracle/Cargo.toml -- contract/sealed/parcel8/fixtures
python3 contract/sealed/parcel8/oracle/seal.py contract/sealed/parcel8
```

The extractor resolves the oracle crate from the sibling `whatsapp-rust` checkout described in `oracle/Cargo.toml` and `oracle/README.md`.
`oracle/Cargo.lock` is sealed and starts from the parcel 7 lock base with the root package renamed. Regeneration overwrites `checks.json` and `checks.md` without the 4 invariant checks. Re-append them before resealing, or the check count drops. The invariant definitions live in `checks/run_checks.py` (`gen_invariant`).
