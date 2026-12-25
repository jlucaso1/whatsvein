#!/usr/bin/env python3
"""Harness generation for parcel 10 slice 10l checks.

Imported by run_checks.py; kinds are prefixed `10l.`. Fixture data
is fixtures/client_orchestration.json.
"""

from __future__ import annotations

P = "parcel10_core"


def q(s) -> str:
    return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') \
        .replace("$", "\\$") + '"'


def b(v) -> str:
    return "true" if v else "false"


def opt_u64(v) -> str:
    return "Option.None" if v is None else f"Option.Some({v})"


def opt_str(v) -> str:
    return "Option.None" if v is None else f"Option.Some({q(v)})"


def flags_expr(f) -> str:
    return (
        f"{P}.ClientFlags {{ shutdown_fired: {b(f['shutdown_fired'])}, "
        f"session_terminal: {b(f['session_terminal'])}, "
        f"auto_reconnect: {b(f['auto_reconnect'])}, "
        f"expected_disconnect: {b(f['expected_disconnect'])}, "
        f"driving: {b(f['driving'])}, "
        f"socket_connected: {b(f['socket_connected'])}, "
        f"logged_in: {b(f['logged_in'])}, ready: {b(f['ready'])}, "
        f"paused: {b(f['paused'])}, "
        f"connection_generation: {f['connection_generation']}, "
        f"authenticated_generation: {f['authenticated_generation']}, "
        f"reachable: {b(f['reachable'])} }}")


def gen_builder(fx, kind, case):
    if kind == "10l.constants":
        return [
            f"assert {P}.ACK_QUEUE_DEFAULT_ITEMS == 400",
            f"assert {P}.ACK_QUEUE_DEFAULT_BYTES == 262144",
            f"assert {P}.ACK_QUEUE_MAX_ITEMS == 65536",
            f"assert {P}.MAX_OFFLINE_DRAIN_PERMITS == 8",
            f"assert {P}.MAJOR_SYNC_QUEUE_SLOTS == 8",
            f"assert {P}.TRANSPORT_CLOSE_TIMEOUT_MS == 2000",
            f"assert {P}.SHUTDOWN_FLUSH_BOUND_MS == 5000",
            f"assert {P}.RECONNECT_FLUSH_BOUND_MS == 2000",
            f"assert {P}.CONNECT_TIMEOUT_MS == 20000",
            f"assert {P}.NO_AUTHENTICATED_GENERATION == 18446744073709551615",
            f"assert {P}.notification_type_count() == 29",
        ]
    if kind == "10l.builder_defaults":
        return [
            f"let options = {P}.client_options_default()",
            f"assert {P}.client_options_summary(options) == "
            + q("version=<auto> cache=false skip_history=false "
                "ab_fetch=true watched=0 presence=Automatic "
                "noise=Strict hosts=0 prekeys=<default> "
                "resend=<default> ack=400/262144 saver=<none> "
                "permits=0 pq=Disabled"),
            f"assert {P}.noise_cert_skip_signature_check({P}.NoiseCertPolicy.Strict) == false",
            f"assert {P}.noise_cert_reuse_cached_chain({P}.NoiseCertPolicy.DangerSkipCertChainVerify) == false",
            f"let builder = {P}.client_builder_new()",
            "assert builder.extensions.is_none()",
            f"assert !{P}.client_builder_has_mobile_session(builder)",
        ]
    if kind == "10l.builder_setters":
        return [
            f"let builder = {P}.client_builder_new()",
            f"builder = {P}.client_builder_with_enc_handler(builder, \"a\", 1)",
            f"builder = {P}.client_builder_with_enc_handler(builder, \"b\", 2)",
            f"builder = {P}.client_builder_with_enc_handler(builder, \"a\", 3)",
            f"assert {P}.client_builder_enc_handler(builder.clone(), \"a\") == Option.Some(3)",
            f"builder = {P}.client_builder_with_watched_ab_props(builder, [1, 2])",
            f"builder = {P}.client_builder_with_watched_ab_props(builder, [2])",
            "assert builder.options.watched_ab_props.len() == 3",
            f"builder = {P}.client_builder_with_hook(builder, \"inbound_durability\", 5)",
            f"builder = {P}.client_builder_with_hook(builder, \"retry_admission\", 6)",
            f"builder = {P}.client_builder_with_hook(builder, \"retry_admission\", 7)",
            f"builder = {P}.client_builder_with_plugin(builder, 11)",
            f"builder = {P}.client_builder_with_plugin(builder, 12)",
            "let ext = match builder.extensions.clone() { Option.Some(e) => e.clone(), Option.None => assert false }",
            "assert ext.retry_admission == Option.Some(7)",
            "assert ext.plugins == [11, 12]",
            f"assert {P}.client_extensions_needs_durability_probe(ext.clone())",
            f"builder = {P}.client_builder_with_alloc_meter(builder, 7)",
            "assert builder.task_instrument == Option.Some(7)",
            f"builder = {P}.client_builder_with_task_instrument(builder, 9)",
            "assert builder.alloc_meter.is_none()",
            f"builder = {P}.client_builder_with_mobile_session(builder, \"primary\")",
            f"builder = {P}.client_builder_with_mobile_session(builder, \"companion\")",
            f"assert {P}.client_builder_mobile_role(builder.clone()) == Option.Some(\"companion\")",
            f"let build = {P}.client_build_new(1)",
            f"let into = {P}.client_build_into_client(build.clone())",
            "assert into.worker_started && into.consumed",
            f"let parts = {P}.client_build_into_parts(build.clone())",
            "assert !parts.worker_started && parts.consumed",
            f"let guard = {P}.construction_guard_new()",
            f"assert {P}.construction_guard_drop_signals_shutdown(guard.clone())",
            f"assert !{P}.construction_guard_drop_signals_shutdown({P}.construction_guard_disarm(guard.clone()))",
        ]
    if kind == "10l.permits":
        c = fx["permits"][case]
        return [f"assert {P}.resolve_offline_drain_permits({c['requested']}, {c['cores']}) == {c['want']}"]
    if kind == "10l.clock_align":
        c = fx["clock"][case]
        return [
            f"let outcome = match {P}.validate_clock_alignment({b(c['feature'])}, {opt_u64(c['runtime'])}, {opt_u64(c['storage'])}) {{ Option.Some(e) => {P}.ClientBuilderError.code(e), Option.None => \"ok\" }}",
            f"assert outcome == {q(c['want'])}",
        ]
    if kind == "10l.builder_validate":
        c = fx["builder"][case]
        lines = [
            f"let builder = {P}.client_builder_new()",
            f"builder.runtime = {b(c['runtime'])}",
            f"builder.runtime_instance_clock = {opt_u64(c['runtime_clock'])}",
            f"builder.persistence_manager = {b(c['persistence'])}",
            f"builder.storage_instance_clock = {opt_u64(c['storage_clock'])}",
            f"builder.transport_factory = {b(c['transport'])}",
            f"builder.http_client = {b(c['http'])}",
            f"builder.options.ack_queue_limits = {P}.AckQueueLimits {{ items: {c['ack_items']}, bytes: {c['ack_bytes']} }}",
            f"builder.options.background_saver_interval_ms = {opt_u64(c['saver_ms'])}",
            f"builder.plugin_install_timeout_ms = {c['plugin_install_ms']}",
            f"builder.plugin_callback_timeout_ms = {c['plugin_callback_ms']}",
            f"builder.plugin_task_drain_timeout_ms = {c['plugin_drain_ms']}",
            f"builder.options.skip_history_sync = {b(c['skip_history'])}",
            f"builder.options.ab_props_fetch = {b(c['ab_fetch'])}",
            f"builder.options.offline_drain_permits = {c['permits']}",
        ]
        if c["override_version"]:
            lines.append("builder.options.override_version = Option.Some((2, 3000, 1))")
        if c["watched"]:
            lines.append(
                f"builder = {P}.client_builder_with_watched_ab_props(builder, [1, 2])")
        if c["prekeys"]:
            lines.append(
                f"builder = {P}.client_builder_with_wanted_pre_key_count(builder, 30)")
        if c["resend"]:
            lines.append(
                f"builder = {P}.client_builder_with_resend_rate_limit(builder, 5, 60)")
        if c["alloc_meter"]:
            lines.append(
                f"builder = {P}.client_builder_with_alloc_meter(builder, 7)")
        if c["voip_backend"]:
            lines.append(
                f"builder = {P}.client_builder_with_voip_media_backend(builder, 3)")
        if c["mobile"]:
            lines.append(
                f"builder = {P}.client_builder_with_mobile_session(builder, \"primary\")")
        if c["inbound_hook"]:
            lines.append(
                f"builder = {P}.client_builder_with_hook(builder, \"inbound_durability\", 5)")
        if c["history_hook"]:
            lines.append(
                f"builder = {P}.client_builder_with_hook(builder, \"history_durability\", 5)")
        if c["lifecycle"]:
            lines.append(
                f"builder = {P}.client_builder_with_hook(builder, \"lifecycle\", 5)")
        wall = "Option.None" if c["wall_ms"] is None \
            else f"Option.Some({c['wall_ms']})"
        probe = 'Option.Some("no journal")' if c["probe_error"] \
            else "Option.None"
        lines += [
            f"let input = {P}.ClientBuildInput {{ instance_clock_feature: {b(c['feature'])}, persisted_mobile_session: {b(c['persisted_mobile'])}, mobile_device_valid: {b(c['mobile_valid'])}, mobile_clock_wall_ms: {wall}, clock_reading_valid: {b(c['clock_valid'])}, durability_probe: {probe} }}",
            "let outcome = try {",
            f"    let plan = {P}.client_builder_build(builder.clone(), input.clone(), {c['cores']})?",
            "    let joined = \"\"",
            "    for i in 0..plan.steps.len() {",
            "        if i != 0 { joined.push(\",\") }",
            "        joined.push(plan.steps[i].clone())",
            "    }",
            "    \"ok:permits=${plan.offline_drain_permits}:probe=${plan.durability_probe_required}:steps=${joined}\"",
            "} catch {",
            f"    e => \"error:${{{P}.ClientBuilderError.code(e)}}\"",
            "}",
            f"assert outcome == {q(c['want'])}",
        ]
        return lines
    if kind == "10l.builder_error":
        c = fx["builder_errors"][case]
        detail = c["detail"]
        expr = f"{P}.ClientBuilderError.{c['code']}" + (
            f"({q(detail)})" if detail is not None else "")
        return [
            f"let error = {expr}",
            f"assert {P}.ClientBuilderError.code(error.clone()) == {q(c['code'])}",
            f"assert {P}.ClientBuilderError.message(error) == {q(c['message'])}",
        ]
    return None


def gen_lifecycle(fx, kind, case):
    if kind == "10l.connect_errors":
        return [
            f"assert {P}.ConnectError.message({P}.ConnectError.Shutdown) == \"client has been shut down\"",
            f"assert {P}.ConnectError.message({P}.ConnectError.Paused) == \"client is paused\"",
            f"assert {P}.ConnectError.message({P}.ConnectError.Timeout({P}.ConnectStage.VersionFetch, 20000)) == \"version fetch timed out after 20000ms\"",
            f"assert {P}.connect_error_is_timeout({P}.ConnectError.Handshake(\"x\", true, false))",
            f"assert !{P}.connect_error_is_timeout({P}.ConnectError.Transport(\"x\"))",
            f"assert {P}.connect_error_is_transient_handshake({P}.ConnectError.Handshake(\"x\", false, true))",
            f"assert {P}.lifecycle_connect_error({P}.LifecycleError.Paused).code() == \"Paused\"",
            f"assert {P}.lifecycle_connect_error({P}.LifecycleError.StaleCompletion).code() == \"Paused\"",
            f"assert {P}.lifecycle_connect_error({P}.LifecycleError.GenerationExhausted).code() == \"Shutdown\"",
            f"assert {P}.lifecycle_connect_error({P}.LifecycleError.AlreadyDriving).code() == \"AlreadyConnected\"",
            f"assert {P}.ConnectStage.message({P}.ConnectStage.Ready) == \"connection wait\"",
        ]
    if kind == "10l.reports":
        return [
            f"let clean = {P}.ShutdownReport {{ inbound: {P}.DrainOutcome.Completed, outbound: {P}.DrainOutcome.Completed, device_error: Option.None, signal_settle: {P}.DrainOutcome.Completed, message_secrets: {P}.SecretFlushReport {{ failed_batches: 0, first_error: Option.None }} }}",
            f"assert {P}.shutdown_report_is_clean(clean.clone())",
            "let dirty = clean.clone()",
            f"dirty.outbound = {P}.DrainOutcome.TimedOut",
            f"assert !{P}.shutdown_report_is_clean(dirty.clone())",
            "let secret_dirty = clean.clone()",
            "secret_dirty.message_secrets.failed_batches = 1",
            f"assert !{P}.shutdown_report_is_clean(secret_dirty.clone())",
            f"assert {P}.DeregistrationOutcome.code({P}.DeregistrationOutcome.NotAttempted({P}.DeregistrationSkipReason.Offline)) == \"NotAttempted(Offline)\"",
            f"assert {P}.run_completion_summary({P}.RunCompletionReason.AutoReconnectDisabled(Option.Some({P}.DisconnectReason.StreamEnded), Option.None, Option.Some({P}.ProtocolTerminalReason.Conflict({P}.ConflictKind.Replaced)))) == \"AutoReconnectDisabled(connection=StreamEnded,connect_error=<none>,protocol_error=Conflict(Replaced))\"",
            f"assert {P}.run_completion_final({P}.RunCompletionReason.Stopped, true).code() == \"ShutdownRequested\"",
            f"assert {P}.run_completion_final({P}.RunCompletionReason.Stopped, false).code() == \"Stopped\"",
        ]
    if kind == "10l.reachability":
        c = fx["reachability"][case]
        f = flags_expr(c["flags"])
        return [
            f"let flags = {f}",
            f"assert {P}.client_reachability(flags.clone()).code() == {q(c['want'])}",
            f"assert {P}.client_is_terminal(flags.clone()) == {b(c['terminal'])}",
            f"assert {P}.client_is_shutting_down(flags.clone()) == {b(c['shutting'])}",
            f"assert {P}.client_is_permanently_stopped(flags.clone()) == {b(c['permanent'])}",
            f"assert {P}.client_is_socket_ready(flags.clone()) == {b(c['socket_ready'])}",
            f"assert {P}.client_can_reach_server(flags.clone()) == {b(c['can_reach'])}",
        ]
    if kind == "10l.run_after":
        c = fx["run_after"][case]
        args = ", ".join(b(a) for a in c["args"])
        return [f"assert {P}.run_loop_after_attempt({args}) == {q(c['want'])}"]
    if kind == "10l.run_entry":
        c = fx["run_entry"][case]
        a = c["args"]
        return [f"assert {P}.run_entry_decision({b(a[0])}, {b(a[1])}, {q(a[2])}, {b(a[3])}) == {q(c['want'])}"]
    if kind == "10l.admission":
        c = fx["admission"][case]
        a = c["args"]
        return [
            f"assert {P}.connect_admission_round({a[0]}, {a[1]}, {b(a[2])}) == {q(c['want'])}",
            f"assert {P}.connect_admission_can_dial(false, true, false, 2, 2)",
            f"assert !{P}.connect_admission_can_dial(false, true, false, 3, 2)",
            f"assert {P}.immediate_reconnect_releases(false)",
            f"assert !{P}.immediate_reconnect_releases(true)",
            f"assert {P}.run_backoff_wait_outcome(\"reconnect_disabled\") == \"stop:AutoReconnectDisabled\"",
            f"assert {P}.run_connect_failure_class({P}.ConnectError.Paused) == \"paused:mark_pause_exit\"",
        ]
    if kind == "10l.connection_end":
        c = fx["connection_end"][case]
        reason = {
            "StreamEnded": f"{P}.DisconnectReason.StreamEnded",
            "ReadError": f"{P}.DisconnectReason.ReadError(\"x\")",
        }
        want = "Option.None" if c["want"] is None else \
            f"Option.Some({reason.get(c['want'], P + '.DisconnectReason.' + c['want'])})"
        return [
            f"let outcome = {P}.connection_end_unexpected({q(c['loop_exit'])}, Option.Some({reason[c['recycle']]}), Option.Some({reason[c['error']]}), {b(c['close_unexpected'])}, {b(c['expected'])}, {b(c['intentional'])}, {b(c['primary_failure'])})",
            f"let code = match outcome {{ Option.Some(r) => {P}.DisconnectReason.code(r), Option.None => \"<none>\" }}",
            f"assert code == {q(c['want'] or '<none>')}",
        ]
    if kind == "10l.logout_gate":
        c = fx["logout"][case]
        a = c["args"]
        identity = 'Option.Some("missing")' if a[2] else "Option.None"
        return [f"assert {P}.logout_deregistration_decision({b(a[0])}, {b(a[1])}, {identity}) == {q(c['want'])}"]
    if kind == "10l.conflict":
        c = fx["conflict"][case]
        return [
            f"let kind = {P}.conflict_kind_of({opt_str(c['input'])})",
            f"let code = match kind {{ Option.Some(k) => {P}.ConflictKind.code(k), Option.None => \"<none>\" }}",
            f"assert code == {q(c['want'] or '<none>')}",
        ]
    if kind == "10l.chain":
        c = fx["chain"][case]
        items = ", ".join(q(m) for m in c["input"])
        return [f"assert {P}.connect_chain([{items}]) == {q(c['want'])}"]
    if kind == "10l.disconnect_reasons":
        return [
            f"assert {P}.DisconnectReason.message({P}.DisconnectReason.ServerClose(Option.Some(1000), \"\")) == \"server close frame (code 1000)\"",
            f"assert {P}.DisconnectReason.message({P}.DisconnectReason.ServerClose(Option.Some(1011), \"boom\")) == \"server close frame (code 1011: boom)\"",
            f"assert {P}.DisconnectReason.message({P}.DisconnectReason.ServerClose(Option.None, \"\")) == \"server close frame (no code)\"",
            f"assert {P}.disconnect_is_clean_shutdown({P}.DisconnectReason.StreamEnded)",
            f"assert {P}.disconnect_is_clean_shutdown({P}.DisconnectReason.ServerClose(Option.Some(1001), \"\"))",
            f"assert !{P}.disconnect_is_clean_shutdown({P}.DisconnectReason.ServerClose(Option.Some(1011), \"\"))",
            f"assert !{P}.disconnect_is_clean_shutdown({P}.DisconnectReason.Unknown)",
        ]
    if kind == "10l.plans":
        return [
            f"assert {P}.shutdown_steps().len() == 13",
            f"assert {P}.shutdown_steps()[0] == \"publish_terminal\"",
            f"assert {P}.reconnect_teardown_steps().len() == 5",
            f"assert {P}.reconnect_steps(true)[1] == \"expect_disconnect\"",
            f"assert {P}.reconnect_steps(false)[1] == \"request_manual_reconnect\"",
            f"assert {P}.pause_steps(true, false).len() == 11",
            f"assert {P}.pause_steps(true, true).len() == 10",
            f"assert {P}.connect_steps().len() == 18",
            f"assert {P}.cleanup_steps(true, false) == [\"completed\"]",
            f"assert {P}.cleanup_steps(false, false).len() == 4",
            f"assert {P}.recycle_decision(3, 3, false) == \"forfeit_stability:mark_unexpected:teardown\"",
            f"assert {P}.recycle_decision(2, 3, false) == \"ignore\"",
            f"assert {P}.pause_still_owns(Option.Some(9), Option.Some(9))",
            f"assert !{P}.pause_still_owns(Option.None, Option.None)",
        ]
    return None


def gen_scopes(fx, kind, case):
    if kind == "10l.scope":
        c = fx["scope"][case]
        binding = "Option.None" if c["binding_current"] else \
            f"Option.Some({P}.AccountBinding {{ account: Option.None, epoch: 99, account_revision: 0 }})"
        return [
            f"let scope = {P}.BoundConnection {{ generation: {c['generation']}, socket: {opt_u64(c['socket'])}, shutdown_fired: {b(c['shutdown_fired'])}, account_binding: {binding} }}",
            f"let snapshot = {P}.ConnectionSnapshot {{ connection_generation: {c['snap_generation']}, authenticated_generation: {c['snap_auth']}, can_reach_server: {b(c['can_reach'])}, current_socket: {opt_u64(c['snap_socket'])}, binding_account: Option.None, binding_epoch: 0, account_revision: 0 }}",
            "let outcome = try {",
            f"    let _ok = {P}.bound_connection_ensure_current(scope.clone(), snapshot.clone())?",
            "    \"ok\"",
            "} catch {",
            f"    e => {P}.ClientScopeError.code(e)",
            "}",
            f"assert outcome == {q(c['want'])}",
        ]
    if kind == "10l.scope_capture":
        return [
            f"let snapshot = {P}.ConnectionSnapshot {{ connection_generation: 3, authenticated_generation: 3, can_reach_server: true, current_socket: Option.Some(9), binding_account: Option.Some(\"1@s.whatsapp.net\"), binding_epoch: 2, account_revision: 5 }}",
            f"let captured = {P}.capture_connection_scope(true, 3, Option.Some(9), snapshot.clone())?",
            "assert captured.generation == 3",
            "let refused = try {",
            f"    let _scope = {P}.capture_connection_scope(false, 3, Option.Some(9), snapshot.clone())?",
            "    \"ok\"",
            "} catch {",
            f"    e => {P}.ClientScopeError.code(e)",
            "}",
            "assert refused == \"NotConnected\"",
            f"assert {P}.owned_bound_connection_capture(3, Option.None, false).is_none()",
            f"let binding = Option.Some({P}.AccountBinding {{ account: Option.Some(\"1@s.whatsapp.net\"), epoch: 2, account_revision: 5 }})",
            f"assert {P}.account_binding_matches(binding.clone(), Option.Some(\"1@s.whatsapp.net\"), 5)",
            f"assert !{P}.account_binding_matches(binding.clone(), Option.Some(\"1@s.whatsapp.net\"), 6)",
            f"assert {P}.account_binding_current(Option.None, Option.None, 9, 9)",
            f"assert {P}.account_binding_retirement(Option.None, true) == \"pending\"",
            f"assert {P}.account_binding_retirement(binding.clone(), false) == \"retired\"",
        ]
    if kind == "10l.notification_scope":
        return [
            f"let scope = {P}.notification_scope_new(3, false)",
            f"assert {P}.notification_scope_is_current(scope.clone(), 3)",
            f"assert !{P}.notification_scope_is_current(scope.clone(), 4)",
            f"assert {P}.notification_scope_run_decision(scope.clone(), 3, false, true) == \"completed\"",
            f"assert {P}.notification_scope_run_decision(scope.clone(), 3, false, false) == \"pending\"",
            f"assert {P}.notification_scope_run_decision(scope.clone(), 4, false, true) == \"cancelled\"",
            f"let fired = {P}.notification_scope_new(3, true)",
            f"assert {P}.notification_scope_run_decision(fired.clone(), 3, false, true) == \"cancelled\"",
        ]
    if kind == "10l.offered":
        c = fx["offered"][case]
        return [f"assert {P}.stanza_offered_to_interceptors({q(c['tag'])}, {b(c['correlated'])}, {b(c['ping'])}) == {b(c['want'])}"]
    if kind == "10l.ack_class":
        c = fx["ack_class"][case]
        return [f"assert {P}.interception_ack_class({q(c['tag'])}, {q(c['kind'])}, {b(c['id'])}, {b(c['from'])}, {b(c['pn'])}) == {q(c['want'])}"]
    if kind == "10l.interceptor_chain":
        return [
            f"assert {P}.interception_default().code() == \"Pass\"",
            f"let registry = {P}.interceptor_registry_new()",
            f"assert {P}.interceptor_registry_is_empty(registry.clone())",
            f"let first = {P}.interceptor_add(registry.clone(), \"a\")",
            f"let second = {P}.interceptor_add(first.0.clone(), \"b\")",
            f"let third = {P}.interceptor_add(second.0.clone(), \"c\")",
            f"let decision = {P}.interceptor_chain_decision(third.0.clone(), [(second.1, \"Handled\"), (third.1, \"Handled\")])",
            "assert decision.0.code() == \"Handled\"",
            "assert decision.1 == Option.Some(second.1)",
            "assert decision.2 == 2",
            f"let passed = {P}.interceptor_chain_decision(third.0.clone(), [])",
            "assert passed.0.code() == \"Pass\" && passed.2 == 3",
            f"let removed = {P}.interceptor_remove(third.0.clone(), second.1)",
            "assert removed.registrations.len() == 2",
            f"let scope = {P}.InterceptionScope {{ generation: 3, shutdown_fired: true }}",
            f"assert {P}.interception_scope_is_cancelled(scope.clone())",
        ]
    if kind == "10l.notification_type":
        c = fx["notification_types"][case]
        return [
            f"assert {P}.notification_type_wire({c['code']}) == Option.Some({q(c['wire'])})",
            f"assert {P}.notification_type_parse({q(c['wire'])}) == Option.Some({c['code']})",
        ]
    if kind == "10l.subsystem":
        c = fx["subsystem"][case]
        claims = ", ".join(
            f"{P}.SubsystemClaim {{ name: {q(name)}, notifications: "
            f"[{', '.join(str(n) for n in notes)}] }}"
            for name, notes in c["claims"])
        dispatch = "Option.None" if c["dispatch"] is None \
            else f"Option.Some({q(c['dispatch'])})"
        return [
            f"let claims: Vec<{P}.SubsystemClaim> = [{claims}]",
            f"assert {P}.subsystem_claims_overlap(claims.clone()) == {b(c['overlap'])}",
            f"assert {P}.subsystem_dispatch(claims.clone(), {c['type']}) == {dispatch}",
        ]
    return None


def gen_adapters(fx, kind, case):
    if kind == "10l.adapter_route":
        c = fx["adapter"][case]
        return [
            f"assert {P}.signal_flush_route({b(c['drain'])}, {b(c['alive'])}) == {q(c['route'])}",
            f"assert {P}.signal_flush_batch_safe_outcome({b(c['drain'])}, {b(c['alive'])}, {b(c['commit'])}, Option.None) == {q(c['outcome'])}",
        ]
    if kind == "10l.pre_wire":
        c = fx["pre_wire"][case]
        return [
            f"assert {P}.pre_wire_sender_key_outcome({b(c['needs'])}, {opt_str(c['error'])}, {b(c['still'])}) == {q(c['want'])}",
            f"assert {P}.pre_wire_gate_decision(Option.Some(true)) == \"flush_now\"",
            f"assert {P}.pre_wire_gate_decision(Option.None) == \"await_verdict\"",
            f"assert {P}.pre_wire_group_decision(Option.Some(false)) == \"schedule\"",
            f"assert {P}.pre_wire_group_decision(Option.None) == \"sender_key_verdict\"",
        ]
    if kind == "10l.maintenance":
        c = fx["maintenance"][case]
        a = c["args"]
        return [
            f"assert {P}.signal_maintenance_begin_decision({a[0]}, {a[1]}, {a[2]}, {a[3]}, {b(a[4])}) == {q(c['want'])}",
            f"assert {P}.signal_maintenance_migration_decision(true, Option.None) == \"hook_scope\"",
            f"assert {P}.signal_maintenance_migration_decision(false, Option.Some(\"InInboundDurabilityHook\")) == \"hook_scope\"",
            f"assert {P}.signal_maintenance_migration_decision(false, Option.None) == \"full_maintenance\"",
            f"assert {P}.companion_account_lock_decision(0) == \"none\"",
            f"assert {P}.companion_account_lock_decision(2) == \"lock_primary\"",
            f"let maintenance = {P}.SignalMaintenance {{ connection_generation: 3, semaphore_generation: 2, permits: 8 }}",
            f"assert {P}.signal_maintenance_generation(maintenance.clone()) == (3, 2)",
            f"assert {P}.signal_maintenance_ensure_current(maintenance.clone(), 3, 2)?",
            f"assert {P}.SignalMaintenanceError.message({P}.SignalMaintenanceError.DrainCommitFailed) == \"inbound drain batch commit failed; Signal cache left unflushed so the server redelivers\"",
            f"assert {P}.signal_maintenance_is_corruption({P}.SignalMaintenanceError.CorruptKey(\"x\"))",
        ]
    if kind == "10l.lock_registry":
        return [
            f"let locks = {P}.lock_registry_new()",
            f"let one = {P}.lock_registry_get_or_create(locks.clone(), \"a:1\")",
            f"let two = {P}.lock_registry_get_or_create(one.0.clone(), \"b:1\")",
            f"let again = {P}.lock_registry_get_or_create(two.0.clone(), \"a:1\")",
            "assert one.2 && two.2 && !again.2",
            "assert again.1 == one.1 && two.1 != one.1",
            f"assert {P}.try_lock_decision(true) == \"none\"",
            f"assert {P}.try_lock_decision(false) == \"acquired\"",
            f"assert {P}.noise_socket_access(false) == \"error:NotConnected\"",
            f"assert {P}.signal_adapter_parts(true).len() == 3",
            f"assert {P}.sender_key_adapter_parts().len() == 2",
        ]
    return None


def gen_orchestration(fx, kind, case):
    if kind == "10l.orchestration_login":
        return [
            f"let state = {P}.client_state_new()",
            f"assert {P}.client_state_reachability(state.clone()).code() == \"Unsupervised\"",
            f"let run = {P}.client_run_claim(state.clone())",
            "assert run.1.starts_with(\"drive:\")",
            "state = run.0.clone()",
            f"let again = {P}.client_run_claim(state.clone())",
            "assert again.1 == \"AlreadyRunning\"",
            f"let begun = {P}.client_connect_begin(state.clone(), false, false)",
            "assert begun.3 == \"attempt\"",
            "state = begun.0.clone()",
            "let ticket = match begun.1.clone() { Option.Some(t) => t.clone(), Option.None => assert false }",
            f"let published = {P}.client_connect_publish(state.clone(), ticket.clone(), begun.2, 42)",
            "assert published.1 == \"published\"",
            "state = published.0.clone()",
            f"assert {P}.client_state_flags(state.clone()).socket_connected",
            f"let claimed = {P}.client_login_claim(state.clone())",
            "state = claimed.0.clone()",
            f"let generation = {P}.client_state_flags(state.clone()).connection_generation",
            f"let admitted = {P}.client_login_admit(state.clone(), generation, 1000)",
            "assert admitted.1",
            "state = admitted.0.clone()",
            f"let announced = {P}.client_announce_connected(state.clone(), generation)",
            "assert announced.1",
            "state = announced.0.clone()",
            f"assert {P}.client_state_reachability(state.clone()).code() == \"Reachable\"",
            f"let offline = {P}.client_offline_begin(state.clone(), generation)",
            f"let completed = {P}.client_offline_complete(offline.clone(), generation)",
            "assert completed.1 == \"completed:recount_badges\"",
            f"let stale = {P}.client_offline_complete(state.clone(), generation + 9)",
            "assert stale.1 == \"stale\"",
        ]
    if kind == "10l.orchestration_pause":
        return [
            f"let state = {P}.client_state_new()",
            f"let run = {P}.client_run_claim(state.clone())",
            "state = run.0.clone()",
            f"let paused = {P}.client_pause(state.clone())",
            "state = paused.0.clone()",
            f"assert {P}.client_state_flags(state.clone()).paused",
            f"assert {P}.client_state_reachability(state.clone()).code() == \"Paused\"",
            f"let refused = {P}.client_connect_begin(state.clone(), false, false)",
            "assert refused.3 == \"error:Paused\"",
            f"let resumed = {P}.client_resume(state.clone())",
            "assert resumed.1",
            "state = resumed.0.clone()",
            f"let begun = {P}.client_connect_begin(state.clone(), false, false)",
            "assert begun.3 == \"attempt\"",
            f"let abandoned = {P}.client_connect_abandon(begun.0.clone(), match begun.1.clone() {{ Option.Some(t) => t.clone(), Option.None => assert false }})",
            f"let shutdown = {P}.client_shutdown(abandoned.clone())",
            f"let resumed_after = {P}.client_resume(shutdown.clone())",
            f"assert {P}.client_state_reachability(resumed_after.0.clone()).code() == \"Finished\"",
        ]
    if kind == "10l.orchestration_reconnect":
        return [
            f"let state = {P}.client_state_new()",
            f"let run = {P}.client_run_claim(state.clone())",
            "state = run.0.clone()",
            f"let delay = {P}.client_next_reconnect_delay(state.clone(), 1000, 0)",
            "assert delay.2 == \"backoff\"",
            "match delay.1 { Option.Some(pair) => assert pair.0 == 900, Option.None => assert false }",
            "state = delay.0.clone()",
            f"let penalized = {P}.client_apply_penalty(state.clone(), 5)",
            f"let released = {P}.client_release_unpenalized_backoff(penalized.clone())",
            "assert !released.1",
            f"let cleared = {P}.client_clear_backoff(penalized.clone())",
            f"let released2 = {P}.client_release_unpenalized_backoff(cleared.clone())",
            "assert !released2.1",
            f"let released3 = {P}.client_release_unpenalized_backoff(state.clone())",
            "assert released3.1",
            f"let immediate = {P}.client_reconnect(state.clone(), true)",
            f"assert {P}.client_state_flags(immediate.clone()).expected_disconnect",
            f"let queued = {P}.client_sync_enqueue(state.clone(), \"history\")",
            "assert queued.1 == \"queued:1\"",
            f"let dequeued = {P}.client_sync_dequeue(queued.0.clone())",
            "assert dequeued.1 == Option.Some(\"history\")",
            f"let worker = {P}.client_start_sync_worker(state.clone())",
            "assert worker.1",
            f"let worker2 = {P}.client_start_sync_worker(worker.0.clone())",
            "assert !worker2.1",
        ]
    if kind == "10l.orchestration_shutdown":
        return [
            f"let state = {P}.client_state_new()",
            f"let logged_out = {P}.client_logout(state.clone(), false, Option.None, true)",
            "assert logged_out.1 == \"NotAttempted(Offline)\"",
            f"assert {P}.client_state_reachability(logged_out.0.clone()).code() == \"Finished\"",
            f"let primary = {P}.client_logout(state.clone(), true, Option.None, true)",
            "assert primary.1 == \"NotAttempted(MobilePrimary)\"",
            f"let run = {P}.client_run_claim(logged_out.0.clone())",
            "assert run.1 == \"ShutdownRequested\"",
            f"let begun = {P}.client_connect_begin(logged_out.0.clone(), false, false)",
            "assert begun.3 == \"error:Shutdown\"",
            f"let role = {P}.client_connect_begin(state.clone(), true, false)",
            "assert role.3 == \"error:InvalidSessionRole\"",
            f"let recorded = {P}.client_record_terminal(state.clone(), {P}.ProtocolTerminalReason.StreamErrorCode(516))",
            f"let taken = {P}.client_take_terminal(recorded.clone())",
            f"let code = match taken.1.clone() {{ Option.Some(r) => {P}.ProtocolTerminalReason.code(r), Option.None => \"<none>\" }}",
            "assert code == \"StreamErrorCode(516)\"",
            f"let taken2 = {P}.client_take_terminal(taken.0.clone())",
            "assert taken2.1.is_none()",
            f"let cleanup = {P}.client_cleanup_begin(state.clone(), true)",
            "assert cleanup.2 == \"completed\"",
        ]
    if kind == "10l.transport_effect":
        return [
            f"let state = {P}.client_state_new()",
            f"let run = {P}.client_run_claim(state.clone())",
            "state = run.0.clone()",
            f"let cell = {P}.client_transport_memory([42], Option.None)",
            "defer std.sync.Shared.release_mutex(move cell)",
            f"provide {{ {P}.ClientTransport.Memory(cell.share()) }} {{",
            f"    let connected = {P}.client_connect_run(state.clone(), false, false)",
            "    assert connected.1 == \"published\"",
            "    state = connected.0.clone()",
            "}",
            f"let calls = {P}.client_transport_calls(cell)",
            "assert calls.0.len() == 1 && calls.1.len() == 0",
            f"let failing = {P}.client_transport_memory([], Option.Some(\"down\"))",
            "defer std.sync.Shared.release_mutex(move failing)",
            f"let fresh = {P}.client_state_new()",
            f"let run2 = {P}.client_run_claim(fresh.clone())",
            f"provide {{ {P}.ClientTransport.Memory(failing.share()) }} {{",
            f"    let failed = {P}.client_connect_run(run2.0.clone(), false, false)",
            "    assert failed.1 == \"error:Transport\"",
            "}",
        ]
    if kind == "10l.flush_effect":
        return [
            f"let cell = {P}.signal_flush_memory([true, false], Option.Some(\"io\"))",
            "defer std.sync.Shared.release_mutex(move cell)",
            f"provide {{ {P}.SignalCacheFlush.Memory(cell.share()) }} {{",
            f"    assert {P}.signal_flush_batch_safe_run(false, true, true) == \"ok\"",
            f"    assert {P}.pre_wire_gate_run(true) == \"error\"",
            f"    assert {P}.pre_wire_gate_run(false) == \"DurableLease\"",
            f"    assert {P}.signal_flush_batch_safe_run(true, false, true) == \"error:DrainShuttingDown\"",
            "}",
            f"assert {P}.signal_flush_calls(cell) == 2",
        ]
    if kind == "invariant.10l.terminal_finished":
        return [
            f"let flags = {P}.client_flags_default()",
            "flags.shutdown_fired = true",
            "flags.driving = true",
            "flags.reachable = true",
            "flags.authenticated_generation = flags.connection_generation",
            f"assert {P}.client_reachability(flags.clone()).code() == \"Finished\"",
            "flags.shutdown_fired = false",
            "flags.session_terminal = true",
            f"assert {P}.client_reachability(flags.clone()).code() == \"Finished\"",
            "flags.session_terminal = false",
            f"assert {P}.client_reachability(flags.clone()).code() == \"Reachable\"",
        ]
    if kind == "invariant.10l.builder_first_failure":
        return [
            f"let builder = {P}.client_builder_new()",
            f"let input = {P}.ClientBuildInput {{ instance_clock_feature: false, persisted_mobile_session: true, mobile_device_valid: false, mobile_clock_wall_ms: Option.None, clock_reading_valid: false, durability_probe: Option.Some(\"x\") }}",
            "let outcome = try {",
            f"    let _plan = {P}.client_builder_build(builder.clone(), input.clone(), 4)?",
            "    \"ok\"",
            "} catch {",
            f"    e => {P}.ClientBuilderError.code(e)",
            "}",
            "assert outcome == \"MissingRuntime\"",
        ]
    return None


def gen_10l(fx, check):
    kind, case = check["kind"], check["case"]
    for gen in (gen_builder, gen_lifecycle, gen_scopes,
                gen_adapters, gen_orchestration):
        lines = gen(fx, kind, case)
        if lines is not None:
            return lines
    raise ValueError(f"unknown 10l kind {kind}")
