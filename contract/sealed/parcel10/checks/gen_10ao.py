#!/usr/bin/env python3
"""Harness generation for parcel 10 slice 10ao checks.

Imported by run_checks.py; kinds are prefixed `10ao.`.
Fixture data is fixtures/device_resolution.json. The
fx_ao_* helpers come from the run_checks prelude: a
fake peer over a real socket and Noise session
driving device resolution, bundle fetch and resolved
fanout on the single-owner WaClient, with real
Signal on both ends. No real account or endpoint.
"""

from __future__ import annotations

P = "parcel10_core"


def q(s) -> str:
    return '"' + str(s).replace("\\", "\\\\").replace(
        '"', '\\"').replace("$", "\\$") + '"'


def body(case, fx):
    entry = fx["cases"][case]
    mode = entry["mode"]
    if mode == "cache-ttl":
        return [
            f"let cache = {P}.device_cache_with_limits(10, 3600)",
            f"assert {P}.device_cache_get(mut cache, fx_am_jid(FX_AN_CHAT), 1000).is_none()",
            f"{P}.device_cache_put(mut cache, fx_ao_list(FX_AN_CHAT, [0, 2, 3], Option.Some(\"2:abc\")), 1000)",
            f"assert {P}.device_cache_get(mut cache, fx_am_jid(FX_AN_PEER), 4599).is_some()",
            f"assert {P}.device_cache_get(mut cache, fx_am_jid(FX_AN_CHAT), 4600).is_none()",
            f"assert {P}.device_cache_hint(cache.clone(), fx_am_jid(FX_AN_CHAT)).is_some()",
            f"assert {P}.device_cache_stale_devices(cache.clone(), fx_am_jid(FX_AN_CHAT)).is_some()",
            f"assert {P}.device_cache_refresh(mut cache, fx_am_jid(FX_AN_CHAT), 5000)",
            f"assert {P}.device_cache_get(mut cache, fx_am_jid(FX_AN_CHAT), 5000).is_some()",
            f"{P}.device_cache_put(mut cache, fx_ao_list(FX_AO_OWN0, [], Option.None), 5000)",
            f"assert {P}.device_cache_len(cache.clone()) == 1",
        ]
    if mode == "cache-lru":
        return [
            f"let cache = {P}.device_cache_with_limits(2, 3600)",
            f"{P}.device_cache_put(mut cache, fx_ao_list(\"5511000000001@s.whatsapp.net\", [0], Option.None), 100)",
            f"{P}.device_cache_put(mut cache, fx_ao_list(\"5511000000002@s.whatsapp.net\", [0], Option.None), 100)",
            f"assert {P}.device_cache_get(mut cache, fx_am_jid(\"5511000000001@s.whatsapp.net\"), 101).is_some()",
            f"{P}.device_cache_put(mut cache, fx_ao_list(\"5511000000003@s.whatsapp.net\", [0], Option.None), 102)",
            f"assert {P}.device_cache_len(cache.clone()) == 2",
            f"assert {P}.device_cache_get(mut cache, fx_am_jid(\"5511000000002@s.whatsapp.net\"), 103).is_none()",
            f"assert {P}.device_cache_invalidate(mut cache, fx_am_jid(\"5511000000001:7@s.whatsapp.net\"))",
            f"assert !{P}.device_cache_invalidate(mut cache, fx_am_jid(\"5511000000001@s.whatsapp.net\"))",
        ]
    if mode == "iq-shapes":
        return [
            f"let cache = {P}.device_cache_new()",
            f"{P}.device_cache_put(mut cache, fx_ao_list(FX_AN_CHAT, [0, 2], Option.Some(\"2:abc\")), 777)",
            f"let iq = {P}.wa_usync_devices_iq(\"WV-usync-1\", \"WV-usync-1\", [fx_am_jid(FX_AN_CHAT), fx_am_jid(FX_AO_OWN0)], cache.clone())",
            f"let rendered = {P}.stanza_render(iq)",
            "assert rendered.contains(\"xmlns=\\\"usync\\\"\")",
            "assert rendered.contains(\"mode=\\\"query\\\"\")",
            "assert rendered.contains(\"context=\\\"message\\\"\")",
            "assert rendered.contains(\"<devices version=\\\"2\\\"/>\")",
            "assert rendered.contains(\"device_hash=\\\"2:abc\\\" ts=\\\"777\\\"\")",
            f"let fetch = {P}.wa_fetch_bundles_iq(\"WV-bundles-2\", [fx_am_jid(FX_AO_PEER0), fx_am_jid(FX_AN_PEER3)])",
            f"let fetch_rendered = {P}.stanza_render(fetch)",
            "assert fetch_rendered.contains(\"xmlns=\\\"encrypt\\\"\")",
            "assert !fetch_rendered.contains(\"pqsupport\")",
            "assert !fetch_rendered.contains(\"reason=\")",
        ]
    if mode == "kyber-classic":
        return [
            "provide { std.sys.Host } {",
            "    let alice = fx_al_party(0x11, 1111, 0x66, 0x77)",
            "    defer std.sync.Shared.release_mutex(move alice)",
            "    let bob = fx_al_party(0x33, 2222, 0x44, 0x55)",
            "    defer std.sync.Shared.release_mutex(move bob)",
            "    let kyber_public: Vec<u8> = []",
            "    for _i in 0..1568 { kyber_public.push(9) }",
            "    let kyber_sig: Vec<u8> = []",
            "    for _i in 0..64 { kyber_sig.push(8) }",
            f"    let bundle = {P}.pre_key_bundle_with_kyber(fx_al_bundle(bob.share(), 2)?, 7, kyber_public, kyber_sig)?",
            f"    assert {P}.pre_key_bundle_has_kyber(bundle.clone())",
            "    let _change = fx_al_process_bundle(alice.share(), FX_AN_PEER, bundle)?",
            "    let sealed = fx_al_encrypt(alice.share(), FX_AN_PEER, \"classic\")?",
            f"    assert {P}.CiphertextMessageType.code(sealed.kind) == \"PreKey\"",
            "    let opened = fx_al_decrypt(bob.share(), FX_AK_OWN, sealed)?",
            "    assert fx_al_text(opened) == \"classic\"",
            "}",
        ]
    if mode == "adv-inputs":
        return [
            "provide { std.sys.Host } {",
            "    let primary = fx_al_party(0x44, 4444, 0x45, 0x46)",
            "    defer std.sync.Shared.release_mutex(move primary)",
            "    let companion = fx_al_party(0x22, 3333, 0x88, 0x99)",
            "    defer std.sync.Shared.release_mutex(move companion)",
            f"    let good = {P}.stanza_node(\"iq\", [], [{P}.stanza_node(\"list\", [], [fx_ao_bundle_node(FX_AO_PEER0, fx_al_bundle(primary.share(), 0)?, Option.None, false), fx_ao_bundle_node(FX_AN_PEER3, fx_al_bundle(companion.share(), 3)?, Option.Some(fx_ao_device_identity(0x44, 0x22)), true)])])",
            f"    let inputs = {P}.wa_bundle_fetch_inputs(good.clone())",
            f"    assert inputs.adv_outcomes[0].1 == {P}.AdvValidation.Valid",
            f"    let outcome = {P}.parse_prekeys_response(good, inputs)?",
            "    assert outcome.bundles.len() == 2",
            f"    assert {P}.pre_key_bundle_has_kyber(outcome.bundles[1].1.clone())",
            f"    let bad = {P}.stanza_node(\"iq\", [], [{P}.stanza_node(\"list\", [], [fx_ao_bundle_node(FX_AO_PEER0, fx_al_bundle(primary.share(), 0)?, Option.None, false), fx_ao_bundle_node(FX_AN_PEER3, fx_al_bundle(companion.share(), 3)?, Option.Some(fx_ao_device_identity(0x55, 0x22)), false)])])",
            f"    let bad_inputs = {P}.wa_bundle_fetch_inputs(bad.clone())",
            f"    assert bad_inputs.adv_outcomes[0].1 == {P}.AdvValidation.Invalid",
            f"    let bad_outcome = {P}.parse_prekeys_response(bad, bad_inputs)?",
            "    assert bad_outcome.bundles.len() == 1",
            "}",
        ]
    lines = [
        "provide { std.sys.Host, std.tasks.PoolTasks } {",
        f"    let outcome = fx_ao_run({q(mode)})?",
    ]
    for marker in entry["server_contains"]:
        lines.append(
            f"    assert outcome.0.contains({q(marker)})")
    for marker in entry["server_excludes"]:
        lines.append(
            f"    assert !outcome.0.contains({q(marker)})")
    for marker in entry["client_contains"]:
        lines.append(
            f"    assert outcome.1.contains({q(marker)})")
    lines.append("}")
    return lines


def gen_10ao(fx, check):
    if check["kind"] != "10ao.body":
        raise AssertionError(check["kind"])
    return body(check["case"], fx)
