#!/usr/bin/env python3
"""Harness generation for parcel 10 slice 10ak checks.

Imported by run_checks.py; kinds are prefixed `10ak.`.
Fixture data is fixtures/pair_host.json. The fx_ak_*
fake-peer helpers come from the run_checks prelude: an
in-process WebSocket + Noise responder driving
pair-device, a signed pair-success, success and a DM
ping with the declared loopback fake cipher. No real
account or endpoint is touched.
"""

from __future__ import annotations

P = "parcel10_core"


def q(s) -> str:
    return '"' + str(s).replace("\\", "\\\\").replace(
        '"', '\\"').replace("$", "\\$") + '"'


def attr(key, value):
    return (f"{P}.StanzaAttr {{ key: {q(key)}, "
            f"value: {q(value)} }}")


def body(case, fx):
    if case == 0:
        return [
            f"let qr = {P}.pair_qr_data(fx_fill32(1), "
            "fx_fill32(2), fx_fill32(3), "
            f"{q(fx['qr_ref'])}, \"1\")",
            "let parts = qr.split(\",\")",
            "assert parts.len() == 5",
            f"assert parts[4] == {q(fx['qr_client_type'])}",
            f"let parsed = {P}.pair_qr_parse(qr.clone())?",
            f"assert parsed.pairing_ref == {q(fx['qr_ref'])}",
            "assert parsed.noise_public == fx_fill32(1)",
            "assert parsed.identity_public == fx_fill32(2)",
        ]
    if case == 1:
        return [
            "let refused = try {",
            f"    let _ = {P}.pair_qr_parse(\"a,b,c\")?",
            '    "ok"',
            "} catch {",
            f"    error => {P}.PairError.code(error)",
            "}",
            f"assert refused == {q(fx['qr_too_few'])}",
            "let empty = try {",
            f"    let _ = {P}.pair_qr_parse(\"a,,c,d,e\")?",
            '    "ok"',
            "} catch {",
            f"    error => {P}.PairError.code(error)",
            "}",
            f"assert empty == {q(fx['qr_empty'])}",
        ]
    if case == 2:
        return [
            f"let child = {P}.stanza_node(\"pair-device\", [], [",
            f"    {P}.stanza_bytes_node(\"ref\", [], "
            f"{P}.bytes_of_str(\"ref-one\")),",
            f"    {P}.stanza_bytes_node(\"ref\", [], "
            f"{P}.bytes_of_str(\"ref-two\")),",
            "])",
            f"let refs = {P}.pair_device_refs(child)",
            "assert refs.len() == 2",
            f"assert refs[0] == {q(fx['ref_one'])}",
            f"assert {P}.pair_qr_ref_ttl_secs(0) == 60",
            f"assert {P}.pair_qr_ref_ttl_secs(1) == 20",
            f"assert {P}.pair_qr_exhausted(true).code() "
            f"== {q(fx['exhausted_keep'])}",
            f"assert {P}.pair_qr_exhausted(false).code() "
            f"== {q(fx['exhausted_disconnect'])}",
            f"let request = {P}.stanza_node(\"iq\", [",
            f"    {attr('from', 's.whatsapp.net')},",
            f"    {attr('id', 'iq-1')},",
            f"    {attr('type', 'set')}], [])",
            f"let ack = {P}.pair_ack_node(request)",
            "assert ack.is_some()",
            f"assert {P}.stanza_render(ack.get()?) "
            f"== {q(fx['ack_render'])}",
            f"assert {P}.stanza_render({P}.pair_error_node("
            f"\"iq-2\", 401, \"hmac-mismatch\")) "
            f"== {q(fx['error_render'])}",
        ]
    if case == 3:
        return [
            "let device = fx_wa_device(false)?",
            "let node = fx_ak_signed_pair_success("
            "device.clone(), fx_wa_kp(201), 7)",
            f"let success = {P}.stanza_children("
            "node.clone())[0]",
            f"let parsed = {P}.pair_success_parse("
            "node.clone(), success)?",
            f"assert parsed.business_name == {q(fx['biz'])}",
            f"let outcome = {P}.pair_crypto("
            "device.identity_key.clone(), "
            "device.adv_secret_key, "
            "parsed.device_identity.clone(), "
            "fx_wa_fill64(22))?",
            "assert outcome.key_index == 7",
            f"let applied = {P}.pair_apply_success("
            "device.clone(), parsed.clone(), "
            "outcome.clone())",
            "assert applied.pn.is_some()",
            "assert applied.account.is_some()",
            "assert !applied.server_has_prekeys",
            f"assert applied.push_name == {q(fx['biz'])}",
            f"assert {P}.stanza_render("
            f"{P}.pair_success_response_node(\"pair-1\", "
            "outcome.self_signed_identity.clone(), "
            "outcome.key_index)).contains("
            f"{q(fx['sign_tag'])})",
        ]
    if case == 4:
        return [
            "let device = fx_wa_device(false)?",
            "let node = fx_ak_signed_pair_success("
            "device.clone(), fx_wa_kp(201), 7)",
            f"let success = {P}.stanza_children("
            "node.clone())[0]",
            f"let parsed = {P}.pair_success_parse("
            "node.clone(), success)?",
            "let forged = try {",
            f"    let _ = {P}.pair_crypto("
            "device.identity_key.clone(), fx_fill32(99), "
            "parsed.device_identity.clone(), "
            "fx_wa_fill64(22))?",
            '    "ok"',
            "} catch {",
            f"    error => {P}.PairError.code(error)",
            "}",
            f"assert forged == {q(fx['hmac_mismatch'])}",
        ]
    if case == 5:
        return [
            f"assert {P}.pair_lid_migrated_update(true, false)"
            " == Option.Some(true)",
            f"assert {P}.pair_lid_migrated_update(false, true)"
            " == Option.Some(false)",
            f"assert {P}.pair_lid_migrated_update(false, false)"
            ".is_none()",
            f"let bare = {P}.stanza_node(\"pair-success\", [], [])",
            f"assert !{P}.pair_success_lid_migrated(bare)",
            f"assert {P}.pair_success_device_identity(bare)"
            ".is_none()",
        ]
    if case == 6:
        return [
            f"assert {P}.pair_code_encode([0, 0, 0, 0, 0]) "
            f"== {q(fx['crockford_zero'])}",
            f"assert {P}.pair_code_encode("
            "[255, 255, 255, 255, 255]) "
            f"== {q(fx['crockford_max'])}",
            f"assert {P}.pair_code_validate(\"ABCD2345\")",
            f"assert {P}.pair_code_validate(\"abcd2345\")",
            f"assert !{P}.pair_code_validate(\"ABCD2340\")",
            f"assert !{P}.pair_code_validate(\"ABCD234I\")",
        ]
    if case == 7:
        return [
            f"let hello = {P}.pair_code_companion_hello_iq("
            f"{q(fx['phone'])}, fx_fill32(4), "
            "fx_fill32(5).to_vec(), \"1\", "
            "\"Chrome (Linux)\", true, \"hello-1\")",
            f"assert {P}.stanza_render(hello.clone())"
            ".contains(\"companion_hello\")",
            f"assert {P}.stanza_render(hello.clone())"
            f".contains({q(fx['hello_jid'])})",
            f"let response = {P}.stanza_node(\"iq\", [",
            f"    {attr('type', 'result')},",
            f"    {attr('id', 'hello-1')}], [",
            f"    {P}.stanza_node("
            "\"link_code_companion_reg\", [], [",
            f"        {P}.stanza_bytes_node("
            "\"link_code_pairing_ref\", [], "
            f"{P}.bytes_of_str(\"code-ref\"))])])",
            f"let pairing_ref = "
            f"{P}.pair_code_hello_response_ref(response)",
            "assert pairing_ref.is_some()",
            f"assert pairing_ref.get()? == "
            f"{P}.bytes_of_str(\"code-ref\")",
            f"let finish = {P}.pair_code_companion_finish_iq("
            f"{q(fx['phone'])}, [1, 2, 3], fx_fill32(6), "
            f"{P}.bytes_of_str(\"code-ref\"), \"finish-1\")",
            f"assert {P}.stanza_render(finish)"
            ".contains(\"companion_finish\")",
        ]
    if case == 8:
        return [
            "let device = fx_wa_device(false)?",
            f"let bundle = {P}.pair_code_prepare_bundle("
            "fx_wa_kp(210), fx_wa_kp(211).public, "
            "fx_wa_kp(212).public, "
            "device.identity_key.clone(), fx_fill32(31), "
            "fx_fill32(32), [0u8; 12])?",
            "assert bundle.wrapped_bundle.len() == 156",
            "assert bundle.adv_secret_key != fx_fill32(0)",
        ]
    if case == 9:
        return [
            f"let state = {P}.pair_code_state_waiting("
            f"{P}.pair_code_state_hello_sent("
            "\"ABCD2345\", 1000), "
            f"{P}.bytes_of_str(\"code-ref\"))",
            f"assert {P}.pair_code_state_outstanding("
            "state.clone(), 1100)",
            f"assert !{P}.pair_code_state_outstanding("
            "state.clone(), 2000)",
            f"let (wrong_state, wrong) = "
            f"{P}.pair_code_hello_admit(state.clone(), "
            f"{P}.bytes_of_str(\"other\"), 1100)",
            f"assert wrong.code() == {q(fx['wrong_ref'])}",
            "assert wrong_state.primary_hello_attempts == 0",
            f"let (admitted_state, admitted) = "
            f"{P}.pair_code_hello_admit(state.clone(), "
            f"{P}.bytes_of_str(\"code-ref\"), 1100)",
            f"assert admitted.code() == {q(fx['admitted'])}",
            "assert admitted_state.primary_hello_attempts"
            " == 1",
            f"let (_expired_state, expired) = "
            f"{P}.pair_code_hello_admit(state.clone(), "
            f"{P}.bytes_of_str(\"code-ref\"), 2000)",
            f"assert expired.code() == {q(fx['expired'])}",
        ]
    if case == 10:
        return [
            "let device = fx_wa_device(true)?",
            "device.push_name = \"Example\"",
            "device.login_counter = 3",
            f"let success = {P}.stanza_node(\"success\", [",
            f"    {attr('lid', fx['lid'])},",
            f"    {attr('t', '1700000100')}], [])",
            f"let handled = {P}.handle_success_stanza("
            "success.clone(), false, Option.Some(9), "
            "1700000000)",
            f"let plan = {P}.post_auth_plan("
            "handled, device.clone(), false)",
            "assert plan.is_some()",
            "let found = plan.get()?",
            "assert !found.needs_initial_sync",
            "assert found.summary().contains("
            "\"IncrementLoginCounter\")",
            "assert found.summary().contains("
            "\"DispatchConnected\")",
            f"let applied = {P}.post_auth_apply("
            "device.clone(), found)",
            "assert applied.login_counter == 4",
            "assert applied.lid.is_some()",
        ]
    if case == 11:
        return [
            "let fresh = fx_wa_device(false)?",
            f"let success = {P}.stanza_node(\"success\", [",
            f"    {attr('lid', fx['lid'])},",
            f"    {attr('t', '1700000100')}], [])",
            f"let handled = {P}.handle_success_stanza("
            "success.clone(), false, Option.Some(1), "
            "1700000000)",
            f"let plan = {P}.post_auth_plan("
            "handled, fresh.clone(), true)",
            "assert plan.is_some()",
            "assert plan.clone().get()?.needs_initial_sync",
            "assert plan.clone().get()?.summary()"
            ".contains(\"InitialAppStateSync\")",
            "assert !plan.clone().get()?.summary()"
            ".contains(\"DispatchConnected\")",
            f"let ignored = {P}.handle_success_stanza("
            "success.clone(), true, Option.Some(1), "
            "1700000000)",
            f"assert {P}.post_auth_plan(ignored, "
            "fresh.clone(), false).is_none()",
        ]
    if case == 12:
        return [
            f"assert {P}.stanza_render("
            f"{P}.post_auth_passive_iq(false, \"a-1\"))"
            ".contains(\"<active>\")",
            f"assert {P}.stanza_render("
            f"{P}.post_auth_passive_iq(true, \"a-2\"))"
            ".contains(\"<passive>\")",
            f"let presence = {P}.post_auth_presence_node("
            "true, \"Example\")",
            "assert presence.is_some()",
            f"assert {P}.stanza_render(presence.get()?) "
            f"== {q(fx['presence_render'])}",
            f"assert {P}.post_auth_presence_node(true, \"\")"
            ".is_none()",
            f"assert {P}.post_auth_unified_session_id(0, 0) "
            f"== {q(fx['unified_id'])}",
            f"assert {P}.post_auth_background_queries()"
            ".len() == 6",
        ]
    if case == 13:
        return [
            "provide { std.sys.Host } {",
            "    let dir = std.r#test.TempDir"
            ".with_prefix(\"p10ak\")?",
            "    defer std.r#test.TempDir.close_quiet"
            "(move dir)",
            "    let path = \"${dir.path()}/store.db\"",
            f"    let config = {P}.sqlite_config_default("
            "path.clone())",
            f"    assert {P}.wa_chain_load_identity("
            "config.clone(), \"peer:2\")?.is_none()",
            f"    {P}.wa_chain_save_identity("
            "config.clone(), \"peer:2\", [1, 2, 3])?",
            f"    {P}.wa_chain_save_session("
            "config.clone(), \"peer:2\", [4, 5, 6, 7])?",
            f"    assert {P}.wa_chain_load_identity("
            "config.clone(), \"peer:2\")? "
            "== Option.Some([1, 2, 3])",
            f"    assert {P}.wa_chain_load_session("
            "config.clone(), \"peer:2\")? "
            "== Option.Some([4, 5, 6, 7])",
            f"    let other = {P}.sqlite_config_default("
            "path.clone())",
            "    other.device_id = 2",
            f"    assert {P}.wa_chain_load_session("
            "other.clone(), \"peer:2\")?.is_none()",
            "}",
        ]
    if case == 14:
        lines = [
            "provide { std.sys.Host, std.tasks.PoolTasks } {",
            "    let (server, client) = fx_ak_exchange()?",
        ]
        for want in fx["live_server"]:
            lines.append(
                f"    assert server.contains({q(want)})")
        for want in fx["live_client"]:
            lines.append(
                f"    assert client.contains({q(want)})")
        lines.append("}")
        return lines
    if case == 15:
        return [
            f"let reg = {P}.stanza_node("
            "\"link_code_companion_reg\", [",
            f"    {attr('stage', 'primary_hello')}], [",
            f"    {P}.stanza_bytes_node("
            "\"link_code_pairing_wrapped_primary_ephemeral_pub\""
            f", [], {P}.bytes_of_str(\"wrapped\")),",
            f"    {P}.stanza_bytes_node("
            "\"primary_identity_pub\", [], "
            "fx_fill32(9).to_vec()),",
            f"    {P}.stanza_bytes_node("
            "\"link_code_pairing_ref\", [], "
            f"{P}.bytes_of_str(\"code-ref\"))])",
            f"let hello = {P}.pair_code_primary_hello_parse"
            "(reg)",
            "assert hello.is_some()",
            "assert hello.clone().get()?"
            ".primary_identity_public == fx_fill32(9)",
            f"let state = {P}.pair_code_state_complete("
            f"{P}.pair_code_state_new())",
            f"assert state.flow.code() == {q(fx['completed'])}",
        ]
    raise ValueError(f"unknown 10ak case {case}")


def gen_10ak(fx, check):
    return body(check["case"], fx)
