#!/usr/bin/env python3
"""Append sealed parcel 10 slice 10l fixtures and checks, then reseal.

Provenance: rules transcribed from the whatsapp-rust oracle at
162a04aa152007cdb9f7fe817dfd8aa6381cc9d2 (src/client/lifecycle.rs,
builder.rs, session_state.rs, subsystem.rs, connection_scope.rs,
notification_scope.rs, interceptor.rs, adapters.rs, plus the
AckQueueLimits, PresencePolicy, NoiseCertPolicy, PqSignalPolicy,
ConnectError, DrainOutcome, DisconnectReason and NotificationType
tables those files use). The oracle was read, not executed.
Expected values are computed here from those rules, independently
of the candidate. Run after the earlier seal scripts; idempotent
(10l checks are stripped and re-added after P10-2911).
"""

from __future__ import annotations

import hashlib
import itertools
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONTRACT = HERE.parent
SKIP_DIRS = {"target", ".oracle-target", "__pycache__", ".blood", ".git"}
ORACLE_PIN = "162a04aa152007cdb9f7fe817dfd8aa6381cc9d2"


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n",
                    encoding="utf-8")


# --- builder ---

ACK_ITEMS, ACK_BYTES, ACK_MAX = 400, 262144, 65536


def permits(requested, cores):
    base = (cores or 1) if requested == 0 else requested
    return max(1, min(8, base))


def clock_align(feature, runtime, storage):
    if not feature and (runtime is not None or storage is not None):
        return "InstanceClockFeatureDisabled"
    aligned = (runtime is None and storage is None) or (
        runtime is not None and runtime == storage)
    return None if aligned else "InstanceClockMismatch"


def builder_validate(c):
    """First failure in oracle build() order, or the plan summary."""
    if not c["runtime"]:
        return "error:MissingRuntime"
    if c["runtime_clock"] is not None and not c["feature"]:
        return "error:InstanceClockFeatureDisabled"
    if not c["persistence"]:
        return "error:MissingPersistenceManager"
    if c["persisted_mobile"] != c["mobile"]:
        return "error:MobileSessionConfiguration"
    if c["mobile"]:
        if not c["mobile_valid"]:
            return "error:MobileSession"
        if c["wall_ms"] is None or c["wall_ms"] < 0:
            return "error:MobileSessionConfiguration"
        if c["override_version"]:
            return "error:MobileSessionConfiguration"
    align = clock_align(c["feature"], c["runtime_clock"],
                        c["storage_clock"])
    if align:
        return f"error:{align}"
    if c["runtime_clock"] is not None and not c["clock_valid"]:
        return "error:InvalidInstanceClock"
    if not c["transport"]:
        return "error:MissingTransportFactory"
    if not c["http"]:
        return "error:MissingHttpClient"
    if not (ACK_ITEMS <= c["ack_items"] <= ACK_MAX
            and c["ack_bytes"] >= ACK_BYTES):
        return "error:InvalidAckQueueLimits"
    if c["saver_ms"] == 0:
        return "error:InvalidBackgroundSaverInterval"
    if c["plugin_install_ms"] == 0:
        return "error:InvalidPluginInstallTimeout"
    if c["plugin_callback_ms"] == 0:
        return "error:InvalidPluginCallbackTimeout"
    if c["plugin_drain_ms"] == 0:
        return "error:InvalidPluginTaskDrainTimeout"
    probe = c["inbound_hook"] or c["history_hook"]
    if probe and c["probe_error"]:
        return "error:UnsupportedDurabilityBackend"
    steps = ["assemble"]
    if c["voip_backend"]:
        steps.append("install_voip_backend")
    if c["skip_history"]:
        steps.append("skip_history_sync")
    if not c["ab_fetch"]:
        steps.append("disable_ab_props_fetch")
    if c["watched"]:
        steps.append("watch_ab_props")
    steps += ["presence_policy", "pq_signal_policy"]
    if c["prekeys"]:
        steps.append("wanted_pre_key_count")
    if c["resend"]:
        steps.append("resend_rate_limit")
    if (c["ack_items"], c["ack_bytes"]) != (ACK_ITEMS, ACK_BYTES):
        steps.append("ack_queue_limits")
    if c["alloc_meter"]:
        steps.append("alloc_meter")
    if c["lifecycle"]:
        steps.append("lifecycle_install")
    steps.append("start_services")
    if c["saver_ms"] is not None:
        steps.append("background_saver")
    if c["lifecycle"]:
        steps.append("lifecycle_activate")
    return (f"ok:permits={permits(c['permits'], c['cores'])}"
            f":probe={str(probe).lower()}:steps={','.join(steps)}")


def builder_case(**over):
    case = {
        "runtime": True, "runtime_clock": None, "feature": True,
        "persistence": True, "storage_clock": None,
        "persisted_mobile": False, "mobile": False,
        "mobile_valid": True, "wall_ms": None,
        "override_version": False, "clock_valid": True,
        "transport": True, "http": True,
        "ack_items": ACK_ITEMS, "ack_bytes": ACK_BYTES,
        "saver_ms": None, "plugin_install_ms": 1,
        "plugin_callback_ms": 1, "plugin_drain_ms": 1,
        "inbound_hook": False, "history_hook": False,
        "probe_error": False, "voip_backend": False,
        "skip_history": False, "ab_fetch": True, "watched": 0,
        "prekeys": False, "resend": False, "alloc_meter": False,
        "lifecycle": False, "permits": 0, "cores": 4,
    }
    case.update(over)
    case["want"] = builder_validate(case)
    return case


BUILDER_ERRORS = [
    ("MobileSessionConfiguration", "persisted role mismatch",
     "invalid mobile session configuration: persisted role mismatch"),
    ("MobileSession", "bad profile", "bad profile"),
    ("MissingRuntime", None, "missing async runtime"),
    ("InstanceClockFeatureDisabled", None,
     "an instance clock requires the instance-clock SDK feature"),
    ("InstanceClockMismatch", None,
     "runtime and storage must share the same instance clock"),
    ("InvalidInstanceClock", "x", "invalid instance clock"),
    ("MissingPersistenceManager", None, "missing persistence manager"),
    ("MissingTransportFactory", None, "missing transport factory"),
    ("MissingHttpClient", None, "missing HTTP client"),
    ("InvalidBackgroundSaverInterval", None,
     "background saver interval must be greater than zero"),
    ("InvalidAckQueueLimits", None,
     "ack queue limits must be at least the defaults and at most "
     "65536 items"),
    ("InvalidPluginInstallTimeout", None,
     "plugin install timeout must be greater than zero"),
    ("InvalidPluginCallbackTimeout", None,
     "plugin callback timeout must be greater than zero"),
    ("InvalidPluginTaskDrainTimeout", None,
     "plugin task-drain timeout must be greater than zero"),
    ("UnsupportedDurabilityBackend", "no journal",
     "the configured backend does not support the pending-inbound "
     "journal required by durability hooks: no journal"),
    ("VoipMediaBackendAlreadyInstalled", None,
     "a VoIP media backend is already installed on this client"),
    ("LifecycleInstall", "boom",
     "client lifecycle installation failed: boom"),
    ("PluginInstall", "boom", "plugin host installation failed: boom"),
    ("PluginPlan", "boom", "invalid plugin plan: boom"),
]

# --- lifecycle decisions ---


def flags(**over):
    base = {
        "shutdown_fired": False, "session_terminal": False,
        "auto_reconnect": True, "expected_disconnect": False,
        "driving": True, "socket_connected": False,
        "logged_in": False, "ready": False, "paused": False,
        "connection_generation": 3,
        "authenticated_generation": 18446744073709551615,
        "reachable": False,
    }
    base.update(over)
    return base


def is_terminal(f):
    if f["shutdown_fired"] or f["session_terminal"]:
        return True
    return (not f["auto_reconnect"]
            and (f["expected_disconnect"]
                 or (not f["driving"] and not f["socket_connected"])))


def can_reach(f):
    return (f["reachable"]
            and f["authenticated_generation"]
            == f["connection_generation"])


def reachability(f):
    if is_terminal(f):
        return "Finished"
    if can_reach(f):
        return "Reachable"
    if not f["driving"]:
        return "Unsupervised"
    if f["paused"]:
        return "Paused"
    return "Reconnecting"


def run_after(shutdown, driving, expected, auto, pause_exit, paused):
    stopping = shutdown or not driving or (expected and not driving)
    if stopping:
        return "stop:ShutdownRequested"
    if not auto:
        return "stop:AutoReconnectDisabled"
    if expected:
        return "immediate"
    if pause_exit or paused:
        return "park"
    return "backoff"


def connection_end(c):
    if c["primary_failure"]:
        if c["expected"] or c["intentional"]:
            return None
        return "PrimaryAppStateInitializationFailed"
    if c["loop_exit"] == "expected":
        if c["close_unexpected"] and not c["expected"] \
                and not c["intentional"]:
            return "Unknown"
        return None
    if c["expected"] or c["intentional"]:
        return None
    return c["recycle"] if c["loop_exit"] == "recycle" else c["error"]


def conflict(text):
    if not text:
        return None
    return {"replaced": "Replaced",
            "device_removed": "DeviceRemoved"}.get(text, "Unknown")


def chain(messages):
    out = []
    for message in messages:
        if out and message in out[-1]:
            continue
        if out and out[-1] in message:
            out[-1] = message
        else:
            out.append(message)
    return ": ".join(out)


NOTIFICATION_WIRE = [
    "account_sync", "biz_thread_data", "biz_thread_data_bulk",
    "business", "companion_reg_refresh", "contacts",
    "crsc_continuation", "devices", "digital_commerce_subscription",
    "disappearing_mode", "encrypt", "fb:update", "hosted",
    "link_code_companion_reg", "mediaretry", "mex", "newsletter",
    "passkey_prologue_request", "pay", "picture", "privacy_token",
    "psa", "registration", "server", "server_sync", "status",
    "w:gp2", "w:growth", "waffle",
]


def offered(tag, correlated, ping):
    if correlated:
        return False
    if tag in ("success", "failure", "stream:error", "ack",
               "xmlstreamend"):
        return False
    return not (tag == "iq" and ping)


def ack_class(tag, kind, has_id, has_from, has_pn):
    if tag == "iq":
        return "none:claimant_owes_iq_response"
    if tag == "message":
        if kind in ("direct", "group"):
            return "none:claimant_owes_receipt"
        return "transport_ack" if has_id and has_from and has_pn \
            else "none"
    return "transport_ack" if has_id and has_from else "none"


def scope_current(c):
    if c["socket"] is None:
        return "StaleConnectionGeneration"
    if (c["shutdown_fired"]
            or c["snap_generation"] != c["generation"]
            or c["snap_auth"] != c["generation"]
            or not c["can_reach"]
            or c["snap_socket"] != c["socket"]
            or not c["binding_current"]):
        return "StaleConnectionGeneration"
    return "ok"


def fixture():
    fx = {}
    fx["permits"] = [
        {"requested": r, "cores": c, "want": permits(r, c)}
        for r in (0, 1, 2, 8, 9, 64) for c in (0, 1, 4, 8, 32)]
    fx["clock"] = [
        {"feature": f, "runtime": r, "storage": s,
         "want": clock_align(f, r, s) or "ok"}
        for f in (True, False)
        for r, s in ((None, None), (1, 1), (1, 2), (1, None),
                     (None, 1))]
    fx["builder"] = [
        builder_case(),
        builder_case(runtime=False),
        builder_case(runtime_clock=1, feature=False),
        builder_case(persistence=False),
        builder_case(persisted_mobile=True),
        builder_case(mobile=True, persisted_mobile=True),
        builder_case(mobile=True, persisted_mobile=True,
                     mobile_valid=False),
        builder_case(mobile=True, persisted_mobile=True,
                     wall_ms=None),
        builder_case(mobile=True, persisted_mobile=True, wall_ms=-1),
        builder_case(mobile=True, persisted_mobile=True, wall_ms=10,
                     override_version=True),
        builder_case(mobile=True, persisted_mobile=True, wall_ms=10,
                     runtime_clock=1, storage_clock=1),
        builder_case(runtime_clock=1, storage_clock=2),
        builder_case(runtime_clock=1, storage_clock=1,
                     clock_valid=False),
        builder_case(transport=False),
        builder_case(http=False),
        builder_case(ack_items=399),
        builder_case(ack_items=65537),
        builder_case(ack_items=65536, ack_bytes=262143),
        builder_case(ack_items=65536, ack_bytes=1048576),
        builder_case(saver_ms=0),
        builder_case(saver_ms=30000),
        builder_case(plugin_install_ms=0),
        builder_case(plugin_callback_ms=0),
        builder_case(plugin_drain_ms=0),
        builder_case(inbound_hook=True, probe_error=True),
        builder_case(inbound_hook=True),
        builder_case(history_hook=True),
        builder_case(skip_history=True, ab_fetch=False, watched=2,
                     prekeys=True, resend=True, alloc_meter=True,
                     lifecycle=True, voip_backend=True,
                     saver_ms=5000, ack_items=800, permits=3),
        builder_case(runtime=False, persistence=False, http=False),
        builder_case(ack_items=1, saver_ms=0),
    ]
    fx["builder_errors"] = [
        {"code": code, "detail": detail, "message": message}
        for code, detail, message in BUILDER_ERRORS]
    reach_cases = []
    for driving, paused, shutdown in itertools.product(
            (False, True), repeat=3):
        reach_cases.append(flags(driving=driving, paused=paused,
                                 shutdown_fired=shutdown))
    reach_cases += [
        flags(reachable=True, authenticated_generation=3),
        flags(reachable=True, authenticated_generation=2),
        flags(reachable=True, authenticated_generation=3,
              shutdown_fired=True),
        flags(auto_reconnect=False, expected_disconnect=True),
        flags(auto_reconnect=False, driving=False),
        flags(auto_reconnect=False, driving=False,
              socket_connected=True),
        flags(auto_reconnect=False),
        flags(session_terminal=True, reachable=True,
              authenticated_generation=3),
        flags(paused=True, reachable=True,
              authenticated_generation=3),
    ]
    fx["reachability"] = [
        {"flags": f, "want": reachability(f),
         "terminal": is_terminal(f),
         "shutting": f["expected_disconnect"] or not f["driving"],
         "permanent": f["shutdown_fired"] or f["session_terminal"],
         "socket_ready": f["socket_connected"] and not f["paused"],
         "can_reach": can_reach(f)}
        for f in reach_cases]
    fx["run_after"] = [
        {"args": list(args), "want": run_after(*args)}
        for args in itertools.product((False, True), repeat=6)]
    fx["run_entry"] = [
        {"args": [active, shutdown, claim, terminal],
         "want": ("ShutdownRequested" if not active or shutdown else
                  "AlreadyRunning" if claim == "AlreadyDriving" else
                  "Stopped" if claim != "Ok" else
                  "AutoReconnectDisabled" if terminal else "drive")}
        for active, shutdown, claim, terminal in [
            (True, False, "Ok", False), (False, False, "Ok", False),
            (True, True, "Ok", False),
            (True, False, "AlreadyDriving", False),
            (True, False, "Shutdown", False),
            (True, False, "Ok", True),
            (False, True, "AlreadyDriving", True)]]
    fx["admission"] = [
        {"args": [delay, recheck, can],
         "want": ("refused" if not can else
                  "wait" if delay > 0 else
                  "dial" if recheck == 0 else "wait")}
        for delay, recheck, can in [
            (0, 0, True), (0, 5, True), (5, 0, True),
            (0, 0, False), (5, 5, False)]]
    end_cases = []
    for loop_exit in ("expected", "recycle", "error"):
        for expected, intentional, close_unexpected in \
                itertools.product((False, True), repeat=3):
            end_cases.append({
                "loop_exit": loop_exit, "recycle": "StreamEnded",
                "error": "ReadError", "close_unexpected":
                close_unexpected, "expected": expected,
                "intentional": intentional, "primary_failure": False})
    for expected, intentional in itertools.product(
            (False, True), repeat=2):
        end_cases.append({
            "loop_exit": "error", "recycle": "StreamEnded",
            "error": "ReadError", "close_unexpected": False,
            "expected": expected, "intentional": intentional,
            "primary_failure": True})
    for case in end_cases:
        case["want"] = connection_end(case)
    fx["connection_end"] = end_cases
    fx["logout"] = [
        {"args": [primary, connected, identity],
         "want": ("skip:MobilePrimary" if primary else
                  "skip:Offline" if not connected else
                  "skip:MissingIdentity" if identity else "attempt")}
        for primary, connected, identity in
        itertools.product((False, True), repeat=3)]
    fx["conflict"] = [
        {"input": text, "want": conflict(text)}
        for text in (None, "", "replaced", "device_removed",
                     "other", "Replaced")]
    fx["chain"] = [
        {"input": messages, "want": chain(messages)}
        for messages in [
            [], ["only"], ["a: b", "b"], ["b", "a: b"],
            ["a", "b", "c"], ["x: y", "y", "x: y: z", "w"],
            ["same", "same"], ["", "a"]]]
    fx["offered"] = [
        {"tag": tag, "correlated": corr, "ping": ping,
         "want": offered(tag, corr, ping)}
        for tag in ("success", "failure", "stream:error", "ack",
                    "xmlstreamend", "iq", "message", "notification",
                    "receipt", "call", "presence", "vendor:thing")
        for corr, ping in ((False, False), (True, False),
                           (False, True))]
    fx["ack_class"] = [
        {"tag": tag, "kind": kind, "id": has_id, "from": has_from,
         "pn": has_pn,
         "want": ack_class(tag, kind, has_id, has_from, has_pn)}
        for tag, kind in (("iq", ""), ("message", "direct"),
                          ("message", "group"),
                          ("message", "newsletter"),
                          ("message", "status"),
                          ("receipt", ""), ("notification", ""),
                          ("call", ""), ("unknown", ""))
        for has_id, has_from, has_pn in
        itertools.product((False, True), repeat=3)]
    fx["notification_types"] = [
        {"code": i, "wire": wire}
        for i, wire in enumerate(NOTIFICATION_WIRE)]
    scope_cases = []
    base = {"generation": 3, "socket": 9, "shutdown_fired": False,
            "snap_generation": 3, "snap_auth": 3, "can_reach": True,
            "snap_socket": 9, "binding_current": True}
    for over in ({}, {"socket": None}, {"shutdown_fired": True},
                 {"snap_generation": 4}, {"snap_auth": 2},
                 {"can_reach": False}, {"snap_socket": 8},
                 {"snap_socket": None}, {"binding_current": False}):
        case = dict(base, **over)
        case["want"] = scope_current(case)
        scope_cases.append(case)
    fx["scope"] = scope_cases
    fx["subsystem"] = [
        {"claims": [["a", [7, 19]], ["b", [5]]], "type": 19,
         "overlap": False, "dispatch": "a"},
        {"claims": [["a", [7]], ["b", [7]]], "type": 7,
         "overlap": True, "dispatch": "a"},
        {"claims": [["a", []], ["b", []]], "type": 7,
         "overlap": False, "dispatch": None},
        {"claims": [], "type": 7, "overlap": False,
         "dispatch": None},
        {"claims": [["voip", [9]], ["passkey", [17, 7]]],
         "type": 17, "overlap": False, "dispatch": "passkey"},
        {"claims": [["a", [1, 1]]], "type": 1, "overlap": False,
         "dispatch": "a"},
    ]
    fx["adapter"] = [
        {"drain": drain, "alive": alive, "commit": commit,
         "route": ("commit_under_permit" if drain and alive else
                   "error:DrainShuttingDown" if drain else
                   "raw_flush"),
         "outcome": ("ok" if drain and alive and commit else
                     "error:DrainCommitFailed" if drain and alive
                     else "error:DrainShuttingDown" if drain
                     else "ok")}
        for drain, alive, commit in
        itertools.product((False, True), repeat=3)]
    fx["pre_wire"] = [
        {"needs": needs, "error": error, "still": still,
         "want": ("DurableLease" if not needs else
                  "CommittedWrite" if error is None else
                  "CommittedWrite" if error == "SenderKeyDeletion"
                  and not still else "error")}
        for needs, error, still in [
            (False, None, False), (True, None, False),
            (True, "SenderKeyDeletion", False),
            (True, "SenderKeyDeletion", True),
            (True, "Storage", False)]]
    fx["maintenance"] = [
        {"args": [conn, cur_conn, sem, cur_sem, commit],
         "want": ("error:ConnectionChanged" if cur_conn != conn else
                  "retry:new_semaphore" if cur_sem != sem else
                  "error:DrainCommitFailed" if not commit
                  else "ready")}
        for conn, cur_conn, sem, cur_sem, commit in [
            (3, 3, 2, 2, True), (3, 4, 2, 2, True),
            (3, 3, 2, 3, True), (3, 3, 2, 2, False),
            (3, 4, 2, 3, False)]]
    return fx


def build_checks(fx):
    checks = []

    def add(kind, case, desc):
        checks.append({"kind": kind, "case": case, "desc": desc})

    add("10l.constants", None, "client orchestration constants")
    add("10l.builder_defaults", None, "client options defaults")
    add("10l.builder_setters", None, "builder setter semantics")
    for i in range(len(fx["permits"])):
        add("10l.permits", i, "offline drain permits resolution")
    for i in range(len(fx["clock"])):
        add("10l.clock_align", i, "instance clock alignment")
    for i in range(len(fx["builder"])):
        add("10l.builder_validate", i, "builder validation order")
    for i in range(len(fx["builder_errors"])):
        add("10l.builder_error", i, "builder error message")
    add("10l.connect_errors", None, "connect error taxonomy")
    add("10l.reports", None, "shutdown and logout reports")
    for i in range(len(fx["reachability"])):
        add("10l.reachability", i, "reachability classification")
    for i in range(len(fx["run_after"])):
        add("10l.run_after", i, "run loop post-attempt decision")
    for i in range(len(fx["run_entry"])):
        add("10l.run_entry", i, "run entry gate")
    for i in range(len(fx["admission"])):
        add("10l.admission", i, "connect admission round")
    for i in range(len(fx["connection_end"])):
        add("10l.connection_end", i, "connection end classification")
    for i in range(len(fx["logout"])):
        add("10l.logout_gate", i, "logout deregistration gate")
    for i in range(len(fx["conflict"])):
        add("10l.conflict", i, "stream conflict classification")
    for i in range(len(fx["chain"])):
        add("10l.chain", i, "connect error chain rendering")
    add("10l.disconnect_reasons", None, "disconnect reason rendering")
    add("10l.plans", None, "ordered teardown plans")
    for i in range(len(fx["scope"])):
        add("10l.scope", i, "bound connection currency")
    add("10l.scope_capture", None, "connection scope capture")
    add("10l.notification_scope", None, "notification scope admission")
    for i in range(len(fx["offered"])):
        add("10l.offered", i, "interceptor offer classification")
    for i in range(len(fx["ack_class"])):
        add("10l.ack_class", i, "interception acknowledgement class")
    add("10l.interceptor_chain", None, "interceptor registry chain")
    for i in range(len(fx["notification_types"])):
        add("10l.notification_type", i, "notification type wire table")
    for i in range(len(fx["subsystem"])):
        add("10l.subsystem", i, "subsystem claims and dispatch")
    for i in range(len(fx["adapter"])):
        add("10l.adapter_route", i, "batch-safe flush routing")
    for i in range(len(fx["pre_wire"])):
        add("10l.pre_wire", i, "pre-wire durability gate")
    for i in range(len(fx["maintenance"])):
        add("10l.maintenance", i, "signal maintenance begin decision")
    add("10l.lock_registry", None, "per-key lock registry")
    add("10l.orchestration_login", None,
        "connect login announce orchestration")
    add("10l.orchestration_pause", None, "pause resume orchestration")
    add("10l.orchestration_reconnect", None,
        "reconnect and backoff orchestration")
    add("10l.orchestration_shutdown", None,
        "shutdown and logout orchestration")
    add("10l.transport_effect", None, "transport effect connect run")
    add("10l.flush_effect", None, "signal flush effect runs")
    add("invariant.10l.terminal_finished", None,
        "terminal states always report Finished")
    add("invariant.10l.builder_first_failure", None,
        "builder validation reports the earliest failure")
    return checks


def main() -> int:
    fx = fixture()
    write_json(CONTRACT / "fixtures" / "client_orchestration.json", fx)
    data = json.loads((CONTRACT / "checks.json").read_text())
    base = [c for c in data["checks"]
            if not c["kind"].startswith(("10l.", "invariant.10l."))]
    assert len(base) >= 2911, len(base)  # integrated after 10k
    new = build_checks(fx)
    checks = base + new
    for i, c in enumerate(checks):
        c["id"] = f"P10-{i + 1:03d}"
    slice_name = data.get("slice", "10a")
    if "10l" not in slice_name:
        slice_name = slice_name + "+10l"
    write_json(CONTRACT / "checks.json",
               {"parcel": "parcel10", "slice": slice_name,
                "oracle_pin": ORACLE_PIN, "blood": "0.0.22",
                "count": len(checks), "checks": checks})
    lines = [f"# Parcel 10 slices {slice_name} sealed checks", "",
             f"{len(checks)} checks. Oracle pin `{ORACLE_PIN}`.", ""]
    lines += [f"- {c['id']} {c['kind']} {c['case']}: {c['desc']}"
              for c in checks]
    (CONTRACT / "checks.md").write_text("\n".join(lines) + "\n",
                                        encoding="utf-8")
    entries = []
    for path in sorted(CONTRACT.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(CONTRACT)
        if any(part in SKIP_DIRS for part in rel.parts):
            continue
        if rel.as_posix() in ("MANIFEST.json", "MANIFEST.sha256"):
            continue
        entries.append({"path": rel.as_posix(),
                        "bytes": path.stat().st_size,
                        "sha256": hashlib.sha256(
                            path.read_bytes()).hexdigest()})
    manifest = {"parcel": "parcel10", "slice": slice_name,
                "blood": "0.0.22", "oracle_pin": ORACLE_PIN,
                "checks": ["checks/run_checks.py"],
                "file_count": len(entries), "files": entries}
    write_json(CONTRACT / "MANIFEST.json", manifest)
    sha_lines = [f"{e['sha256']}  {e['path']}" for e in entries]
    sha_lines.append(
        f"{hashlib.sha256((CONTRACT / 'MANIFEST.json').read_bytes()).hexdigest()}"
        "  MANIFEST.json")
    (CONTRACT / "MANIFEST.sha256").write_text(
        "\n".join(sorted(sha_lines,
                         key=lambda line: line.split("  ", 1)[1])) + "\n",
        encoding="utf-8")
    print(f"sealed parcel10 slices {slice_name}: {len(checks)} checks "
          f"({len(new)} in 10l), {len(entries)} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
