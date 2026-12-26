#!/usr/bin/env python3
"""Append sealed parcel 10 slice 10aa fixtures and checks, then reseal.

Provenance: rules transcribed from the whatsapp-rust oracle at
162a04aa152007cdb9f7fe817dfd8aa6381cc9d2
(wacore/src/protocol/keepalive.rs constants and dead-socket
predicate, wacore/src/protocol/health.rs connection health
and maintenance cadence, wacore/src/iq/keepalive.rs ping
spec, src/keepalive.rs error classification, benign
teardown, pending-waiter probe gate, loop tick order and
retention plan, wacore/src/stats.rs watchdog arming,
src/handlers/{router,basic,iq,presence,chatstate}.rs bodies,
wacore/src/iq/chatstate.rs parse errors,
wacore/src/stanza/connect_failure.rs parse and
ConnectFailureReason/TempBanReason tables in
wacore/src/types/events.rs, handle_stream_error and
handle_success admission in src/client/node_io.rs). The
oracle was read, not executed. Expected values are computed
here from those rules, independently of the candidate.
Append-only after P10-4639 and idempotent (10aa checks are
stripped and re-added).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONTRACT = HERE.parent
SKIP_DIRS = {"target", ".oracle-target", "__pycache__",
             ".blood", ".git"}
ORACLE_PIN = "162a04aa152007cdb9f7fe817dfd8aa6381cc9d2"

CONSTANTS = {
    "interval_min_ms": 15000,
    "interval_max_ms": 30000,
    "deadline_ms": 20000,
    "dead_socket_ms": 20000,
    "terminal_failures": 3,
    "retention_ticks": 12,
}

# Uniform inclusive draw over 15000..=30000 ms.
INTERVALS = [
    {"draw": d, "ms": 15000 + d % 15001}
    for d in (0, 1, 7499, 15000, 15001, 123456789)
]

# Dead iff armed, no receive at or after the anchor, and
# strictly more than 20000 ms elapsed.
DEAD_SOCKET = [
    {"armed": None, "received": None, "now": 999999,
     "dead": False},
    {"armed": 100000, "received": None, "now": 120000,
     "dead": False},
    {"armed": 100000, "received": None, "now": 120001,
     "dead": True},
    {"armed": 100000, "received": 100000, "now": 999999,
     "dead": False},
    {"armed": 100000, "received": 100001, "now": 999999,
     "dead": False},
    {"armed": 100000, "received": 99000, "now": 130000,
     "dead": True},
    {"armed": 100000, "received": 99000, "now": 110000,
     "dead": False},
    {"armed": 0, "received": None, "now": 20001,
     "dead": True},
]

ELAPSED = [
    {"anchor": None, "now": 100, "elapsed": None},
    {"anchor": 100, "now": 130, "elapsed": 30},
    {"anchor": 130, "now": 100, "elapsed": 0},
]

# Fatal: socket, encrypt-send, client-state, disconnected,
# not-connected, channel closed, duplicate id, encode, and
# unclassified with transport unavailable. Benign teardown
# is only not-connected, disconnected, channel closed.
CLASSIFY = [
    {"error": "Timeout", "outcome": "TransientFailure",
     "benign": False},
    {"error": "NotConnected", "outcome": "FatalFailure",
     "benign": True},
    {"error": "Socket", "outcome": "FatalFailure",
     "benign": False},
    {"error": "EncryptSend", "outcome": "FatalFailure",
     "benign": False},
    {"error": "ClientState", "outcome": "FatalFailure",
     "benign": False},
    {"error": "Disconnected", "outcome": "FatalFailure",
     "benign": True},
    {"error": "ServerError", "outcome": "TransientFailure",
     "benign": False},
    {"error": "UnexpectedResponseType",
     "outcome": "TransientFailure", "benign": False},
    {"error": "InternalChannelClosed",
     "outcome": "FatalFailure", "benign": True},
    {"error": "UnclassifiedTransport",
     "outcome": "FatalFailure", "benign": False},
    {"error": "UnclassifiedOther",
     "outcome": "TransientFailure", "benign": False},
    {"error": "DuplicateRequestId",
     "outcome": "FatalFailure", "benign": False},
    {"error": "EncodeError", "outcome": "FatalFailure",
     "benign": False},
    {"error": "ParseError", "outcome": "TransientFailure",
     "benign": False},
]

# ConnectFailureReason wire table; logged-out is 401, 403,
# 406; reconnect is 500, 503; other codes stay Unknown.
REASONS = [
    {"wire": 400, "code": "Generic", "logged_out": False,
     "reconnect": False},
    {"wire": 401, "code": "LoggedOut", "logged_out": True,
     "reconnect": False},
    {"wire": 402, "code": "TempBanned", "logged_out": False,
     "reconnect": False},
    {"wire": 403, "code": "AccountLocked",
     "logged_out": True, "reconnect": False},
    {"wire": 406, "code": "UnknownLogout",
     "logged_out": True, "reconnect": False},
    {"wire": 405, "code": "ClientOutdated",
     "logged_out": False, "reconnect": False},
    {"wire": 409, "code": "BadUserAgent",
     "logged_out": False, "reconnect": False},
    {"wire": 413, "code": "CatExpired", "logged_out": False,
     "reconnect": False},
    {"wire": 414, "code": "CatInvalid", "logged_out": False,
     "reconnect": False},
    {"wire": 415, "code": "NotFound", "logged_out": False,
     "reconnect": False},
    {"wire": 418, "code": "ClientUnknown",
     "logged_out": False, "reconnect": False},
    {"wire": 500, "code": "InternalServerError",
     "logged_out": False, "reconnect": True},
    {"wire": 501, "code": "Experimental",
     "logged_out": False, "reconnect": False},
    {"wire": 503, "code": "ServiceUnavailable",
     "logged_out": False, "reconnect": True},
    {"wire": 600, "code": "Unknown:600",
     "logged_out": False, "reconnect": False},
    {"wire": 0, "code": "Unknown:0", "logged_out": False,
     "reconnect": False},
]

TEMP_BANS = [
    {"wire": 101, "code": "SentToTooManyPeople",
     "message": "you sent too many messages to people who "
                "don't have you in their address books"},
    {"wire": 102, "code": "BlockedByUsers",
     "message": "too many people blocked you"},
    {"wire": 103, "code": "CreatedTooManyGroups",
     "message": "you created too many groups with people "
                "who don't have you in their address books"},
    {"wire": 104, "code": "SentTooManySameMessage",
     "message": "you sent the same message to too many "
                "people"},
    {"wire": 106, "code": "BroadcastList",
     "message": "you sent too many messages to a "
                "broadcast list"},
    {"wire": 999, "code": "Unknown:999",
     "message": "you may have violated the terms of "
                "service (unknown error)"},
]

# Router: primary handlers ack, iq, message, notification,
# presence, receipt; fallback call, chatstate, failure, ib,
# stream:error, success; the rest unmodeled.
ROUTER = [
    {"tag": "Ack", "handler": "Ack", "fallback": None,
     "modeled": True},
    {"tag": "Call", "handler": "Call", "fallback": "Call",
     "modeled": True},
    {"tag": "ChatState", "handler": "ChatState",
     "fallback": "ChatState", "modeled": True},
    {"tag": "ErrorStanza", "handler": None,
     "fallback": None, "modeled": False},
    {"tag": "Failure", "handler": "Failure",
     "fallback": "Failure", "modeled": True},
    {"tag": "InfoBanner", "handler": "InfoBanner",
     "fallback": "InfoBanner", "modeled": True},
    {"tag": "Iq", "handler": "Iq", "fallback": None,
     "modeled": True},
    {"tag": "Message", "handler": "Message",
     "fallback": None, "modeled": True},
    {"tag": "Notification", "handler": "Notification",
     "fallback": None, "modeled": True},
    {"tag": "Presence", "handler": "Presence",
     "fallback": None, "modeled": True},
    {"tag": "Receipt", "handler": "Receipt",
     "fallback": None, "modeled": True},
    {"tag": "Status", "handler": None, "fallback": None,
     "modeled": False},
    {"tag": "StreamError", "handler": "StreamError",
     "fallback": "StreamError", "modeled": True},
    {"tag": "Success", "handler": "Success",
     "fallback": "Success", "modeled": True},
    {"tag": "XmlStreamEnd", "handler": None,
     "fallback": None, "modeled": False},
    {"tag": None, "handler": None, "fallback": None,
     "modeled": False},
]

SCENARIOS = [
    "activity anchor arming",
    "recv batch refresh rules",
    "health failed probe authorization",
    "health outcome settlement",
    "maintenance cadence",
    "probe gate pending watchdog",
    "ping spec and time offset",
    "loop tick begin exits",
    "loop tick complete recycle",
    "retention and session plans",
    "presence body",
    "chatstate body and errors",
    "iq ping pong delegation",
    "connect failure body",
    "stream error and success bodies",
    "typed dispatch through sink",
]


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, sort_keys=True)
                    + "\n", encoding="utf-8")


def fixture():
    return {
        "constants": CONSTANTS,
        "intervals": INTERVALS,
        "dead_socket": DEAD_SOCKET,
        "elapsed": ELAPSED,
        "classify": CLASSIFY,
        "reasons": REASONS,
        "temp_bans": TEMP_BANS,
        "router": ROUTER,
        "scenarios": SCENARIOS,
    }


def build_checks(fx):
    checks = []

    def add(kind, case, desc):
        checks.append({"kind": kind, "case": case,
                       "desc": desc})

    add("10aa.constants", None, "keepalive constants")
    for i in range(len(fx["intervals"])):
        add("10aa.interval", i, "keepalive interval draw")
    for i in range(len(fx["dead_socket"])):
        add("10aa.dead_socket", i, "dead socket predicate")
    for i in range(len(fx["elapsed"])):
        add("10aa.elapsed", i, "elapsed since anchor")
    for i in range(len(fx["classify"])):
        add("10aa.classify", i,
            "iq error classification and benign teardown")
    for i in range(len(fx["reasons"])):
        add("10aa.reason", i, "connect failure reason table")
    for i in range(len(fx["temp_bans"])):
        add("10aa.temp_ban", i, "temp ban reason table")
    for i, desc in enumerate(fx["scenarios"]):
        add("10aa.scenario", i, desc)
    add("invariant.10aa.router", None,
        "router table invariant")
    add("invariant.10aa.interval_range", None,
        "interval range invariant")
    return checks


def main() -> int:
    fx = fixture()
    write_json(CONTRACT / "fixtures"
               / "keepalive_handlers.json", fx)
    data = json.loads((CONTRACT / "checks.json").read_text())
    base = [c for c in data["checks"]
            if not c["kind"].startswith(
                ("10aa.", "invariant.10aa."))]
    new = build_checks(fx)
    checks = base + new
    for i, c in enumerate(checks):
        c["id"] = f"P10-{i + 1:03d}"
    slice_name = data.get("slice", "10a")
    if "10aa" not in slice_name:
        slice_name = slice_name + "+10aa"
    write_json(CONTRACT / "checks.json",
               {"parcel": "parcel10", "slice": slice_name,
                "oracle_pin": ORACLE_PIN, "blood": "0.0.22",
                "count": len(checks), "checks": checks})
    lines = [f"# Parcel 10 slices {slice_name} sealed checks",
             "", f"{len(checks)} checks. Oracle pin "
             f"`{ORACLE_PIN}`.", ""]
    lines += [f"- {c['id']} {c['kind']} {c['case']}: {c['desc']}"
              for c in checks]
    (CONTRACT / "checks.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8")
    entries = []
    for path in sorted(CONTRACT.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(CONTRACT)
        if any(part in SKIP_DIRS for part in rel.parts):
            continue
        if rel.as_posix() in ("MANIFEST.json",
                              "MANIFEST.sha256"):
            continue
        entries.append({
            "path": rel.as_posix(),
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
        "\n".join(sorted(
            sha_lines,
            key=lambda line: line.split("  ", 1)[1])) + "\n",
        encoding="utf-8")
    print(f"sealed parcel10 slices {slice_name}: "
          f"{len(checks)} checks ({len(new)} in 10aa), "
          f"{len(entries)} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
