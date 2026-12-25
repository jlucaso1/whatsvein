#!/usr/bin/env python3
"""Append sealed parcel 10 slice 10n fixtures and checks, then reseal.

Provenance: rules transcribed from the whatsapp-rust oracle at
162a04aa152007cdb9f7fe817dfd8aa6381cc9d2 (src/client/
node_io.rs, app_state.rs, lid_pn.rs, messaging.rs,
extension_lifecycle.rs, http_clients/ureq-client,
storages/sqlite-storage). The oracle was read, not executed.
Expected values are computed here from those rules,
independently of the candidate. Append-only after P10-3686
and idempotent (10n checks are stripped and re-added).
"""

from __future__ import annotations

import hashlib
import itertools
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONTRACT = HERE.parent
SKIP_DIRS = {"target", ".oracle-target", "__pycache__",
             ".blood", ".git"}
ORACLE_PIN = "162a04aa152007cdb9f7fe817dfd8aa6381cc9d2"

sys.path.insert(0, str(HERE))
from seal_10n_models import (  # noqa: E402
    INDEX_SHAPES, SOURCES, TAGS, batch_dedup, burst_results,
    cancels_ack, check_payload, chunk_plan, claim_settlement,
    close_token, collection_bits, collection_names,
    decrypt_streak, dispatch_route, edit_route, finalize_peers,
    fingerprint, global_iq, group_repair_left, is_critical,
    is_ping, key_classify, pair_current, pool_checkin,
    pool_checkout, pool_report, processes_inline, queue_finish,
    queue_push, reaches_handler, record_decide, scope_transition,
    should_ack, stale_source, stream_error, stream_read,
    stream_summary, queues_group, write_policy,
)


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, sort_keys=True)
                    + "\n", encoding="utf-8")


def bt(value):
    return "true" if value else "false"


def node_fixture():
    tags = [{"variant": name, "wire": wire} for name, wire in TAGS]
    tags.append({"variant": None, "wire": "bogus"})
    tags.append({"variant": None, "wire": ""})
    ping = []
    for iq_type in (None, "get", "result", "error", "set"):
        for child in (True, False):
            for xmlns in (None, "urn:xmpp:ping", "other"):
                ping.append({
                    "type": iq_type, "child": child,
                    "xmlns": xmlns,
                    "want": bt(is_ping(iq_type, child, xmlns))})
    critical = []
    for tag in [name for name, _ in TAGS] + [None]:
        for ping_req in (True, False):
            critical.append({
                "tag": tag, "ping": ping_req,
                "want": bt(is_critical(tag, ping_req))})
    senders = ["Other", "Newsletter", "StatusBroadcast", "Absent"]
    gates = []
    for tag in ("Message", "Status", "Receipt", "Notification",
                "Call", "Iq", "Presence", None):
        for sender in senders:
            for has_id, has_from in ((True, True), (False, True),
                                     (True, False)):
                gates.append({
                    "tag": tag, "sender": sender,
                    "has_id": has_id, "has_from": has_from,
                    "want": (
                        f"ack={bt(should_ack(tag, sender, has_id, has_from))};"
                        f"reaches={bt(reaches_handler(tag, sender))};"
                        f"cancels={bt(cancels_ack(tag, sender))};"
                        f"route={dispatch_route(tag, sender, False)};"
                        f"route_fb={dispatch_route(tag, sender, True)}")})
    inline = []
    for tag in ("Success", "Message", "Status", "Notification",
                "Receipt", "Ack", "Iq", None):
        for sender in senders:
            for flags in itertools.product(
                    (False, True), repeat=3):
                queues, sync_ack, raw = flags
                inline.append({
                    "tag": tag, "sender": sender,
                    "queues": queues, "sync_ack": sync_ack,
                    "raw": raw, "receipt_handler": False,
                    "ack_handler": True,
                    "want": bt(processes_inline(
                        tag, sender, queues, sync_ack, raw,
                        False, True))})
    claim = []
    for deferred, modeled, has_id, has_from in itertools.product(
            (False, True), repeat=4):
        claim.append({
            "deferred": deferred, "modeled": modeled,
            "has_id": has_id, "has_from": has_from,
            "want": claim_settlement(
                deferred, modeled, has_id, has_from)})
    queues = []
    for hook, tag, ntype, has_from in itertools.product(
            (True, False), ("Notification", "Message"),
            ("w:gp2", "encrypt", None), (True, False)):
        queues.append({
            "hook": hook, "tag": tag, "type": ntype,
            "has_from": has_from,
            "want": bt(queues_group(hook, tag, ntype, has_from))})
    streaks = []
    for outcomes in (
            ["Failed"] * 5, ["Failed"] * 4 + ["Node"] + ["Failed"],
            ["Dropped"], ["Failed", "Failed", "Dropped"]
            + ["Failed"] * 5, []):
        failures, trips = decrypt_streak(outcomes)
        streaks.append({
            "outcomes": outcomes,
            "want": f"failures={failures};trips="
                    + ",".join(bt(t) for t in trips)})
    stream = []
    for code, conflict, xml_bad, ack_child in [
            ("515", "", False, False), ("516", "", False, False),
            ("401", "", False, False), ("409", "", False, False),
            ("429", "", False, False), ("503", "", False, False),
            ("500", "", False, False), ("599", "", False, False),
            ("600", "", False, False), ("499", "", False, False),
            ("", "", True, False), ("", "", False, True),
            ("", "", False, False),
            ("409", "replaced", False, False),
            ("", "device_removed", False, False),
            ("", "other", False, False)]:
        stream.append({
            "code": code, "conflict": conflict,
            "xml": xml_bad, "ack": ack_child,
            "want": stream_summary(stream_error(
                code, conflict, xml_bad, ack_child))})
    repair = []
    for ack_at, now, minutes in [
            (0, 0, 5), (0, 300000, 5), (0, 300001, 5),
            (1000, 0, 0), (1000, 0, -3), (0, 0, 1),
            (60000, 60000, 2)]:
        repair.append({
            "ack_at": ack_at, "now": now, "minutes": minutes,
            "want": str(group_repair_left(ack_at, now, minutes))})
    return {"tags": tags, "ping": ping, "critical": critical,
            "gates": gates, "inline": inline, "claim": claim,
            "group_queues": queues, "streaks": streaks,
            "stream": stream, "repair": repair}


def app_state_fixture():
    sets = []
    for names in ([], ["Regular"], ["CriticalBlock", "Regular"],
                  ["Regular", "Regular"],
                  ["CriticalBlock", "CriticalUnblockLow",
                   "Regular", "RegularHigh", "RegularLow",
                   "Unknown"], ["Unknown"]):
        bits = collection_bits(names)
        sets.append({
            "names": names,
            "want": f"bits={bits};names="
                    + ",".join(collection_names(bits))})
    iq = []
    for direct, code, backoff in [
            (True, 400, None), (True, 404, 5), (True, 405, None),
            (True, 406, None), (True, 500, None),
            (True, 500, 30), (True, 429, 7200),
            (True, None, 30), (False, 404, None),
            (True, 401, 0)]:
        iq.append({"direct": direct, "code": code,
                   "backoff": backoff,
                   "want": global_iq(direct, code, backoff)})
    keys = []
    for peers, failures, timed_out in [
            (3, 0, 0), (3, 1, 0), (3, 2, 1), (3, 3, 0),
            (1, 0, 1), (5, 2, 2)]:
        keys.append({
            "peers": peers, "failures": failures,
            "timed_out": timed_out,
            "want": key_classify(peers, failures, timed_out)})
    peers = []
    for devices, current, primary in [
            ([3, 1, 3, 2], 2, 0), ([0], 0, 0), ([1], 1, 0),
            ([], 1, 0), ([], 0, 0), ([5, 4], 9, 0)]:
        result = finalize_peers(devices, current, primary)
        peers.append({
            "devices": devices, "current": current,
            "primary": primary,
            "want": ("<none>" if result is None else
                     ",".join(str(d) for d in result))})
    prints = []
    for key_byte, ident in [(7, "label123"), (7, "call-42"),
                            (0, ""), (255, "x@CUSTOMER_ID")]:
        prints.append({"key": key_byte, "id": ident,
                       "want": fingerprint(key_byte, ident)})
    shapes = [{"command": command,
               "want": ",".join(INDEX_SHAPES[command])}
              for command in sorted(INDEX_SHAPES)]
    shapes.append({"command": "bogus_cmd", "want": ""})
    return {"sets": sets, "iq": iq, "keys": keys,
            "peers": peers, "prints": prints, "shapes": shapes}


def lid_fixture():
    policy = []
    for source in SOURCES:
        for unseen, exact in itertools.product(
                (False, True), repeat=2):
            write, usync = write_policy(source, unseen, exact)
            policy.append({
                "source": source, "unseen": unseen,
                "exact": exact,
                "want": f"write={bt(write)};usync={bt(usync)};"
                        f"stale={bt(stale_source(source))}"})
    records = []
    scenarios = [
        ("Other", True, "111", "222", "Persisted", False, True),
        ("Other", False, None, None, "Unpersisted", False, False),
        ("Other", False, "999", "333", "Persisted", False, True),
        ("Usync", False, "999", "333", "Persisted", False, True),
        ("PeerPnMessage", False, None, "222", "RegistryPending",
         False, True),
        ("Other", False, "111", "222", "Unpersisted", False, True),
        ("Other", False, "111", "222", "RegistryPending",
         False, True),
        ("Other", False, "111", "222", "Persisted", True, True),
        ("Other", False, "111", "222", "Persisted", False, True),
        ("Other", False, None, "222", "Persisted", False, False),
        ("MigrationSyncOld", False, None, None, "Unpersisted",
         False, False),
        ("BlocklistInactive", False, "999", None, "Persisted",
         False, True),
    ]
    for source, skip, current, reverse, persisted, pending, \
            has_entry in scenarios:
        outcome, work, created, mark = record_decide(
            source, skip, current, reverse, "111", "222",
            persisted, pending, has_entry, 50)
        records.append({
            "source": source, "skip": skip, "current": current,
            "reverse": reverse, "persisted": persisted,
            "pending": pending, "has_entry": has_entry,
            "want": f"outcome={outcome};work={work};"
                    f"created={created};pending={bt(mark)}"})
    dedup = []
    for mappings in ([[["a", "1"], ["b", "2"], ["c", "1"]],
                     [], [["x", "9"]],
                     [["a", "1"], ["a", "1"]]]):
        result = batch_dedup([tuple(m) for m in mappings])
        dedup.append({
            "mappings": mappings,
            "want": ",".join(f"{lid}:{phone}"
                             for lid, phone in result)})
    pairs = []
    for forward, reverse, durable in [
            ("111", "222", False), ("999", "222", True),
            ("111", "333", True), (None, None, True),
            (None, None, False), ("111", None, False),
            (None, "222", True)]:
        pairs.append({
            "forward": forward, "reverse": reverse,
            "durable": durable,
            "want": bt(pair_current(
                forward, reverse, "222", "111", durable))})
    return {"policy": policy, "records": records,
            "dedup": dedup, "pairs": pairs}


def messaging_fixture():
    payloads = []
    for data in ([], [0], [0, 1], [2, 1], [255, 0, 0]):
        payloads.append({"data": data,
                         "want": check_payload(data)})
    bursts = []
    for frames, fail_at, send_ok in [
            (1, None, [True]), (4, 2, [True, False, True, True]),
            (3, 0, [True, True, True]),
            (3, None, [False, True, False]), (0, None, [])]:
        bursts.append({
            "frames": frames, "fail_at": fail_at,
            "send_ok": send_ok,
            "want": ",".join(burst_results(
                frames, fail_at, send_ok))})
    edits = []
    for args in itertools.product((False, True), repeat=5):
        edits.append({
            "args": list(args),
            "want": edit_route(*args)})
    receipts = []
    for state in (0, 1, 2):
        receipts.append({
            "state": state,
            "want": (
                f"active={bt(state != 0)};"
                f"mark_active={1 if state == 0 else state};"
                f"mark_inactive={0 if state == 1 else state}")})
    return {"payloads": payloads, "bursts": bursts,
            "edits": edits, "receipts": receipts}


def extension_fixture():
    scopes = []
    for state in ("Open", "Ready", "Cancelled", "Closed"):
        for op in ("ready", "cancel", "close"):
            next_state, fired = scope_transition(state, op)
            scopes.append({
                "state": state, "op": op,
                "want": f"{next_state}:{bt(fired)}"})
    queues = []
    scenarios = [
        ([], False, "Ready"),
        (["Closed"] * 64, False, "Ready"),
        (["Ready", "Closed"] * 32, False, "Ready"),
        (["Ready", "Closed"], True, "Closed"),
        (["Closed"] * 63, False, "Ready"),
        (["Ready"] * 64, False, "Closed"),
    ]
    for pending, overflowed, callback in scenarios:
        out, over, dropped = queue_push(
            pending, overflowed, callback)
        queues.append({
            "pending": pending, "overflowed": overflowed,
            "callback": callback,
            "want": f"len={len(out)};ready={out.count('Ready')};"
                    f"closed={out.count('Closed')};"
                    f"overflowed={bt(over)};dropped={dropped}"})
    finishes = []
    for pending, shutdown, drain, overflowed, no_open in [
            (["Ready", "Closed"], "Requested", False, True, True),
            (["Closed"], "Requested", False, False, True),
            ([], "Open", False, False, True),
            (["Closed"], "Compacted", True, True, False),
            ([], "Enqueued", False, False, True),
            (["Shutdown"], "Enqueued", False, False, True)]:
        out, state, drain_out, dropped, spawn = queue_finish(
            pending, shutdown, drain, overflowed, no_open)
        finishes.append({
            "pending": pending, "shutdown": shutdown,
            "drain": drain, "overflowed": overflowed,
            "no_open": no_open,
            "want": f"pending={','.join(out)};shutdown={state};"
                    f"drain={bt(drain_out)};dropped={dropped};"
                    f"spawn={bt(spawn)}"})
    return {"scopes": scopes, "cbqueues": queues,
            "finishes": finishes}


def http_fixture():
    tokens = []
    for values in ([], ["keep-alive"], ["close"],
                   ["keep-alive, Close"], [" CLOSE "],
                   ["keep-alive", "close"], ["closer"]):
        tokens.append({"values": values,
                       "want": bt(close_token(values))})
    reports = []
    for default_agent, requested in itertools.product(
            (False, True), repeat=2):
        reports.append({
            "default_agent": default_agent,
            "requested": requested,
            "want": pool_report(default_agent, requested)})
    checkins = []
    scenarios = [
        ([], "a", 0, False, False),
        ([["a", 0], ["a", 0]], "a", 100, False, False),
        ([["a", 0], ["b", 0], ["c", 0]], "d", 100, False, False),
        ([["a", 0]], "a", 20000, False, False),
        ([], "a", 0, True, False),
        ([], "a", 0, False, True),
        ([["a", 0], ["b", 0]], "c", 100, False, False),
    ]
    for idle, host, now, close, truncated in scenarios:
        out, verdict = pool_checkin(
            [tuple(e) for e in idle], host, now, close, truncated)
        checkins.append({
            "idle": idle, "host": host, "now": now,
            "close": close, "truncated": truncated,
            "want": f"{verdict};idle="
                    + ",".join(f"{h}@{t}" for h, t in out)})
    checkouts = []
    for idle, host, now in [
            ([["a", 0]], "a", 100), ([["a", 0]], "b", 100),
            ([["a", 0]], "a", 15000), ([["a", 0]], "a", 15001),
            ([["a", 0], ["a", 5]], "a", 100)]:
        out, reused = pool_checkout(
            [tuple(e) for e in idle], host, now)
        checkouts.append({
            "idle": idle, "host": host, "now": now,
            "want": f"reused={bt(reused)};idle="
                    + ",".join(f"{h}@{t}" for h, t in out)})
    reads = []
    for delivered, cap, available, want, finished in [
            (0, 10, 8, 8, False), (8, 10, 8, 8, False),
            (10, 10, 8, 8, False), (0, 10, 0, 8, False),
            (5, 10, 3, 2, False), (5, 10, 3, 2, True)]:
        out, take, truncated, done = stream_read(
            delivered, cap, available, want, finished)
        reads.append({
            "delivered": delivered, "cap": cap,
            "available": available, "want_bytes": want,
            "finished": finished,
            "want": f"delivered={out};take={take};"
                    f"truncated={bt(truncated)};"
                    f"finished={bt(done)}"})
    plans = []
    for body, chunk, cap in [(10, 4, 100), (10, 4, 6),
                             (0, 4, 100), (5, 0, 100),
                             (5, 5, 5)]:
        plans.append({
            "body": body, "chunk": chunk, "cap": cap,
            "want": ",".join(
                str(n) for n in chunk_plan(body, chunk, cap))})
    return {"tokens": tokens, "reports": reports,
            "checkins": checkins, "checkouts": checkouts,
            "reads": reads, "plans": plans}


def fixture():
    data = {}
    data.update(node_fixture())
    data.update(app_state_fixture())
    data.update(lid_fixture())
    data.update(messaging_fixture())
    data.update(extension_fixture())
    data.update(http_fixture())
    return data


def build_checks(fx):
    checks = []

    def add(kind, case, desc):
        checks.append({"kind": kind, "case": case, "desc": desc})

    add("10n.constants", None, "orchestration residue constants")
    for key, desc in [
            ("tags", "stanza tag wire"), ("ping", "ping request"),
            ("critical", "connection critical"),
            ("gates", "ack dispatch gates"),
            ("inline", "inline processing"),
            ("claim", "claim ack settlement"),
            ("group_queues", "group notification queue"),
            ("streaks", "decrypt desync streak"),
            ("stream", "stream error decision"),
            ("repair", "group repair window"),
            ("sets", "collection set"),
            ("iq", "global iq outcome"),
            ("keys", "key request classification"),
            ("peers", "key request peers"),
            ("prints", "log fingerprint"),
            ("shapes", "index log shape"),
            ("policy", "lid pn write policy"),
            ("records", "lid pn record decision"),
            ("dedup", "lid pn batch dedup"),
            ("pairs", "mapping pair currency"),
            ("payloads", "plain payload gate"),
            ("bursts", "burst results"),
            ("edits", "edit route"),
            ("receipts", "receipts active state"),
            ("scopes", "connection scope transition"),
            ("cbqueues", "callback queue pressure"),
            ("finishes", "callback queue finish"),
            ("tokens", "connection close token"),
            ("reports", "pool resource report"),
            ("checkins", "pool checkin"),
            ("checkouts", "pool checkout"),
            ("reads", "stream reader"),
            ("plans", "stream chunk plan")]:
        for i in range(len(fx[key])):
            add(f"10n.{key}", i, desc)
    add("10n.lid_store_effect", None, "lid pn store effect run")
    add("10n.send_effect", None, "stanza send effect run")
    add("10n.lifecycle_effect", None,
        "client lifecycle effect run")
    add("10n.stream_effect", None, "http stream effect run")
    add("10n.sqlite_live", None, "real sqlite backend roundtrip")
    add("invariant.10n.pool_caps", None, "pool caps invariant")
    add("invariant.10n.queue_lossless_close", None,
        "callback queue lossless close invariant")
    add("invariant.10n.collection_algebra", None,
        "collection set algebra invariant")
    return checks


def main() -> int:
    fx = fixture()
    write_json(CONTRACT / "fixtures" /
               "orchestration_residues.json", fx)
    data = json.loads((CONTRACT / "checks.json").read_text())
    base = [c for c in data["checks"]
            if not c["kind"].startswith(
                ("10n.", "invariant.10n."))]
    new = build_checks(fx)
    checks = base + new
    for i, c in enumerate(checks):
        c["id"] = f"P10-{i + 1:03d}"
    slice_name = data.get("slice", "10a")
    if "10n" not in slice_name:
        slice_name = slice_name + "+10n"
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
          f"{len(checks)} checks ({len(new)} in 10n), "
          f"{len(entries)} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
