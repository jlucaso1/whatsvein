#!/usr/bin/env python3
"""Append sealed parcel 10 slice 10m fixtures and checks, then reseal.

Provenance: rules transcribed from the whatsapp-rust oracle at
162a04aa152007cdb9f7fe817dfd8aa6381cc9d2
(src/client/device_registry.rs, src/client/device_topology.rs,
src/client/member_index.rs, wacore/src/store/signal_cache.rs,
wacore/src/store/traits.rs,
wacore/src/store/signal_cache_durability_chaos.rs). The oracle
was read, not executed. Expected values are computed here from
those rules, independently of the candidate. Run on the
integrated 10h/10i/10j base; append-only after P10-2911 and
idempotent (10m checks are stripped and re-added at the end).
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONTRACT = HERE.parent
SKIP_DIRS = {"target", ".oracle-target", "__pycache__", ".blood", ".git"}
ORACLE_PIN = "162a04aa152007cdb9f7fe817dfd8aa6381cc9d2"

sys.path.insert(0, str(HERE))
from seal_10m_models import (  # noqa: E402
    Backend, Journal, RegistryCache, Topology, changed_intersects,
    changed_is_large, chaos_action, classification,
    continuity_fingerprint, dm_memo, durable_select,
    failure_for_pending, group_memo, member_index, splitmix,
)


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n",
                    encoding="utf-8")


def bool_text(value):
    return "true" if value else "false"


def opt_text(value):
    return "<none>" if value is None else str(value)


# --- Member index and changed members ---

def member_fixture():
    inputs = [
        [], [1], [3, 1, 2], [5, 5, 5], [9, 7, 9, 1, 7],
        list(range(20, 0, -1)), [100, 2, 100, 2, 3],
        [2**63, 0, 2**64 - 1], [42], [8, 8, 9, 9, 10],
    ]
    cases = []
    for fps in inputs:
        index = member_index(fps)
        for probe in (1, 5, 42, 100):
            cases.append({
                "input": fps, "probe": probe,
                "other": [probe, 777],
                "want": (f"len={len(index)};"
                         f"contains={bool_text(probe in index)};"
                         f"intersects={bool_text(probe in index)};"
                         f"heap={len(index) * 8}"),
            })
    large = [(i << 16) | (i << 48) for i in range(128)]
    changed_inputs = [
        ([1, 2, 3], [3]), ([1, 2, 3], [4]), (list(range(63)), [62]),
        (list(range(63)), [63]), (list(range(64)), [63]),
        (list(range(64)), [64]), (list(range(200)), [199]),
        (list(range(200)), [200]), (large, [(127 << 16) | (127 << 48)]),
        (large, [1 << 15]), (large, [0]), ([], [1]),
    ]
    changed = [{
        "members": members, "probe": probe,
        "want": (f"large={bool_text(changed_is_large(members))};"
                 f"len={len(member_index(members))};"
                 f"intersects={bool_text(changed_intersects(members, probe))}"),
    } for members, probe in changed_inputs]
    return {"member": cases, "changed": changed}


# --- Topology and memo ---

def run_topology(capacity, ops):
    topo = Topology(capacity)
    for op in ops:
        if op[0] == "global":
            topo.record_global()
        else:
            topo.record(op[1], forget=op[0] == "forget")
    return topo


def topology_fixture():
    scenarios = [
        (4096, [], [(0, [1])]),
        (4096, [["data", [11, 22]]], [(0, [11]), (0, [33]), (1, [11])]),
        (4096, [["data", [11]], ["forget", [22, 33]]],
         [(0, [22]), (1, [22]), (0, [44])]),
        (4096, [["data", []]], [(0, [1])]),
        (4096, [["global"]], [(0, [1]), (1, [1])]),
        (4096, [["data", [1]], ["global"], ["data", [2]]],
         [(0, [2]), (1, [2]), (2, [2]), (2, [1])]),
        (4, [["data", [1, 2]], ["data", [3, 4]], ["data", [5]]],
         [(0, [5]), (1, [5]), (2, [3]), (3, [5])]),
        (4, [["forget", [1, 2, 3]], ["data", [4, 5]]],
         [(0, [1]), (1, [4]), (2, [4])]),
        (3, [["data", [1, 2, 3, 4]]], [(0, [1]), (1, [1])]),
        (6, [["data", [1]], ["data", [2]], ["forget", [3]],
              ["data", [4, 5, 6]]],
         [(0, [4]), (3, [4]), (4, [4])]),
        (4096, [["data", [5, 5, 5]]], [(0, [5])]),
        (2, [["data", [1, 2]], ["data", [3, 4]], ["data", [5, 6]]],
         [(0, [5]), (2, [5]), (3, [5])]),
    ]
    cases = []
    for capacity, ops, queries in scenarios:
        topo = run_topology(capacity, ops)
        query_wants = []
        for since, members in queries:
            touched = topo.touched_since(
                since, [members, [999999]])
            query_wants.append(
                f"unchanged={bool_text(topo.unchanged_for(since, members))};"
                f"touched={'<none>' if touched is None else ','.join(bool_text(t) for t in touched)};"
                f"count={opt_text(topo.touch_count_since(since, members))}")
        cases.append({"capacity": capacity, "ops": ops,
                      "queries": queries, "want": topo.summary(),
                      "query_wants": query_wants})
    memo_cases = []
    topo_ops = [["data", [99]]]
    topo = run_topology(4096, topo_ops)
    for enabled in (True, False):
        for present in (True, False):
            for same in (True, False):
                for memo_gen in (0, 1):
                    outcome, stamp = group_memo(
                        enabled, present, same, memo_gen, topo, [11])
                    memo_cases.append({
                        "kind": "group", "refresh": False,
                        "enabled": enabled, "present": present,
                        "same": same, "memo_gen": memo_gen,
                        "ops": topo_ops, "members": [11],
                        "want": f"{outcome}:{stamp}"})
                    outcome, stamp = dm_memo(
                        False, enabled, present, same, memo_gen,
                        topo, [11])
                    memo_cases.append({
                        "kind": "dm", "refresh": False,
                        "enabled": enabled, "present": present,
                        "same": same, "memo_gen": memo_gen,
                        "ops": topo_ops, "members": [11],
                        "want": f"{outcome}:{stamp}"})
    for refresh in (True, False):
        outcome, stamp = dm_memo(refresh, True, True, True, 1, topo,
                                 [99])
        memo_cases.append({
            "kind": "dm", "refresh": refresh, "enabled": True,
            "present": True, "same": True, "memo_gen": 1,
            "ops": topo_ops, "members": [99],
            "want": f"{outcome}:{stamp}"})
    return {"topology": cases, "memo": memo_cases}


# --- Registry cache and durable reads ---

def registry_fixture():
    scenarios = [
        [["insert", "100", 2, [7], True]],
        [["insert", "100", 2, [7], False]],
        [["insert", "100", 2, [7], True],
         ["insert", "200", 1, [8], True]],
        [["publish", "100", 2, [7], False, True]],
        [["publish", "100", 2, [7], False, False]],
        [["publish", "100", 2, [7], True, False]],
        [["insert", "100", 2, [7], True],
         ["invalidate", "100", [7], True]],
        [["insert", "100", 2, [7], True],
         ["invalidate", "100", [7], False]],
        [["insert", "100", 2, [7], True],
         ["evict", "100", True]],
        [["insert", "100", 2, [7], True],
         ["evict", "100", False]],
        [["promote", "100", 3]],
        [["batch", [["100", 2], ["200", 1], ["300", 4]],
          [True, False, True]]],
        [["batch", [["100", 2], ["200", 1]], [False, False]]],
        [["insert", "100", 2, [7], True],
         ["insert", "200", 1, [8], True],
         ["invalidate_batch", ["100", "200"], [7, 8]]],
        [["insert", "100", 2, [7], True],
         ["record_invalidation", [7]]],
        [["insert", "100", 2, [7], True],
         ["invalidate_published", "100", [7], False]],
        [["insert", "100", 2, [7], True],
         ["invalidate_published", "100", [7], True]],
        [["publish", "100", 2, [7], False, False],
         ["promote", "100", 2]],
    ]
    cases = []
    for ops in scenarios:
        cache = RegistryCache()
        confirmed = []
        for op in ops:
            if op[0] == "insert":
                _k, key, count, touched, ok = op
                if ok:
                    cache._set(key, count)
                    cache.topology.record(touched)
                confirmed.append(ok)
            elif op[0] == "publish":
                _k, key, count, touched, set_ok, evict_ok = op
                if set_ok:
                    cache._set(key, count)
                elif evict_ok:
                    cache._remove(key)
                elif key not in cache.suppressed:
                    cache.suppressed.append(key)
                cache.topology.record(touched)
                confirmed.append(set_ok)
            elif op[0] == "invalidate":
                _k, key, touched, ok = op
                if ok:
                    cache._remove(key)
                    cache.topology.record(touched)
                confirmed.append(ok)
            elif op[0] == "evict":
                _k, key, ok = op
                if ok:
                    cache._remove(key)
                elif key not in cache.suppressed:
                    cache.suppressed.append(key)
                confirmed.append(ok)
            elif op[0] == "promote":
                cache._set(op[1], op[2])
            elif op[0] == "batch":
                failed = []
                for i, ((key, count), ok) in enumerate(
                        zip(op[1], op[2])):
                    if ok:
                        cache._set(key, count)
                    else:
                        failed.append(i)
                confirmed.append(not failed)
            elif op[0] == "invalidate_batch":
                for key in op[1]:
                    cache._remove(key)
                cache.topology.record(op[2])
            elif op[0] == "record_invalidation":
                cache.topology.record(op[1])
            elif op[0] == "invalidate_published":
                _k, key, touched, ok = op
                if ok:
                    cache._remove(key)
                elif key not in cache.suppressed:
                    cache.suppressed.append(key)
                cache.topology.record(touched)
                confirmed.append(ok)
        cases.append({
            "ops": ops,
            "want": cache.summary() + ";confirmed="
            + ",".join(bool_text(c) for c in confirmed)})
    durable_inputs = [
        ([["Row", "100", 2]], "Single", False, True, True),
        ([["Row", "100", 0], ["Row", "200", 1]], "Single",
         False, True, True),
        ([["Row", "100", 0], ["Row", "200", 1]], "Single",
         True, True, True),
        ([["Absent"], ["Row", "200", 1]], "Single", False, True, False),
        ([["Failed", "database"], ["Row", "200", 1]], "Single",
         False, True, True),
        ([["Failed", "database"], ["Row", "200", 1]], "Single",
         False, False, True),
        ([["Failed", "database"], ["Failed", "connection"]],
         "Single", False, False, True),
        ([["Absent"], ["Absent"]], "Single", False, True, True),
        ([["Row", "100", 2], ["Row", "200", 0], ["Row", "300", 1]],
         "Batch", False, True, True),
        ([["Row", "100", 2], ["Failed", "database"]], "Batch",
         False, True, True),
        ([], "Single", False, True, True),
        ([], "Batch", False, True, True),
        ([["Row", "100", 0]], "Batch", True, True, True),
    ]
    durable = []
    for answers, kind, include_empty, checked, fill in durable_inputs:
        normalized = [(a[0], a[1] if len(a) > 1 else None,
                       a[2] if len(a) > 2 else None) for a in answers]
        records, promoted, error, warnings = durable_select(
            normalized, kind, include_empty, checked, fill)
        durable.append({
            "answers": answers, "kind": kind,
            "include_empty": include_empty, "checked": checked,
            "fill": fill,
            "want": (f"records={','.join(records)};"
                     f"promoted={','.join(promoted)};"
                     f"error={opt_text(error)};"
                     f"warnings={','.join(warnings)}")})
    variants = ["Io", "Serialization", "Validation",
                "InvalidMessageSecret", "Connection", "Database",
                "RetriesExhausted", "Migration", "InvalidConfig",
                "DeviceNotFound"]
    classification_cases = [{
        "variant": variant,
        "io_kind": "NotFound" if variant == "Io" else None,
        "want": classification(
            variant, "NotFound" if variant == "Io" else None),
    } for variant in variants]
    classification_cases.append({
        "variant": "Io", "io_kind": None,
        "want": classification("Io", None)})
    has_device = []
    for count in (None, 0, 1, 3):
        for device_id in (0, 1, 2, 5):
            want = device_id == 0 or (
                count is not None and device_id < count)
            has_device.append({"count": count, "device": device_id,
                               "want": bool_text(want)})
    return {"registry": cases, "durable": durable,
            "classification": classification_cases,
            "has_device": has_device}


# --- Identity journal ---

def journal_fixture():
    scenarios = [
        (1024, [], [(None, [10], False), (0, [10], False)]),
        (1024, [["change", [10, 20], True]],
         [(0, [10], True), (0, [30], True), (1, [10], True)]),
        (1024, [["change", [10], True], ["drop", 0]],
         [(0, [10], True), (0, [10], False), (1, [10], True)]),
        (1024, [["change", [10], False], ["drop", 0]],
         [(0, [10], False), (0, [10], True)]),
        (1024, [["change", [], False]], [(0, [10], False),
                                        (1, [10], False)]),
        (1024, [["change", [10], True], ["change", [], True]],
         [(0, [10], True), (2, [10], True)]),
        (3, [["change", [10], False], ["drop", 0],
             ["change", [20], False], ["drop", 1],
             ["change", [30], False], ["drop", 2],
             ["change", [40], False], ["drop", 3]],
         [(0, [40], False), (3, [40], False), (4, [40], False)]),
        (3, [["change", [10], True], ["drop", 0],
             ["change", [20], True], ["drop", 1],
             ["change", [30], True], ["drop", 2]],
         [(0, [30], True), (2, [30], True), (3, [30], True)]),
        (2, [["change", [10, 20], True]],
         [(0, [10], True)]),
        (1024, [["checked", 0, [10], [10]]],
         [(0, [10], True), (1, [10], True)]),
        (1024, [["change", [10], True], ["drop", 0],
                ["checked", 0, [10], [20]]],
         [(1, [20], True)]),
        (1024, [["checked", None, [10], [10]]], [(0, [10], True)]),
        (1024, [["checked", 0, [10], []]], [(0, [10], True)]),
        (1024, [["change", [10, 10], True], ["drop", 0]],
         [(0, [10], True)]),
        (4, [["change", [10], True], ["change", [20], False],
             ["drop", 1], ["drop", 0]],
         [(0, [20], False), (0, [20], True), (2, [10], True)]),
    ]
    cases = []
    for capacity, ops, queries in scenarios:
        journal = Journal(capacity)
        guards = []
        accepted = []
        for op in ops:
            if op[0] == "change":
                guards.append(journal.changing(op[1], op[2]))
            elif op[0] == "drop":
                journal.drop_guard(guards[op[1]])
            elif op[0] == "checked":
                guard, _gen, ok = journal.checked_primary_change(
                    op[1], op[2], op[3])
                guards.append(guard)
                accepted.append(ok)
        query_wants = [
            bool_text(journal.unchanged(since, fps, primary))
            for since, fps, primary in queries]
        cases.append({
            "capacity": capacity, "ops": ops, "queries": queries,
            "want": (journal.summary()
                     + f";snap={opt_text(journal.snapshot())}"
                     + f";psnap={opt_text(journal.primary_snapshot())}"
                     + f";pfloor={journal.primary_floor()}"
                     + ";accepted="
                     + ",".join(bool_text(a) for a in accepted)
                     + ";queries=" + ",".join(query_wants))})
    fingerprints = [0, 1, 2**63, 2**63 + 5, 2**64 - 1, 12345]
    bootstrap = []
    for epoch in (None, 0, 1):
        for alias in (None, 20, 30):
            journal = Journal()
            guard = journal.changing([10], True)
            journal.drop_guard(guard)
            fps = [10] + ([alias] if alias is not None else [])
            bootstrap.append({
                "epoch": epoch, "address": 10, "alias": alias,
                "want": bool_text(
                    journal.unchanged(epoch, fps, True))})
    return {"journal": cases,
            "fingerprints": [{"input": value,
                              "want": continuity_fingerprint(value)}
                             for value in fingerprints],
            "bootstrap": bootstrap}


# --- Backend and chaos ---

def backend_fixture():
    scenarios = [
        (False, [["put", "sessions", [["a", "01"], ["b", "02"]],
                  "DefaultLoop", None],
                 ["get", "sessions", ["b", "x", "a"]]]),
        (False, [["put", "sessions",
                  [["a", "01"], ["b", "02"], ["c", "03"]],
                  "DefaultLoop", 1],
                 ["get", "sessions", ["a", "b", "c"]]]),
        (False, [["put", "sessions",
                  [["a", "01"], ["b", "02"], ["c", "03"]],
                  "Transactional", 1],
                 ["get", "sessions", ["a", "b", "c"]]]),
        (False, [["put", "identities", [["a", "01"], ["a", "02"]],
                  "DefaultLoop", None],
                 ["get", "identities", ["a", "a"]]]),
        (False, [["put", "sessions", [["a", "01"], ["b", "02"]],
                  "DefaultLoop", None],
                 ["delete", "sessions", ["a", "x"], "DefaultLoop", None],
                 ["aligned", "sessions", ["a", "b"]]]),
        (False, [["put", "sessions", [["a", "01"], ["b", "02"]],
                  "DefaultLoop", None],
                 ["delete", "sessions", ["a", "b"],
                  "Transactional", 1],
                 ["get", "sessions", ["a", "b"]]]),
        (False, [["prekeys", [[1, "09"], [2, "08"]], False,
                  "DefaultLoop", None],
                 ["mark", [1, 3]], ["remove_prekeys", [2]],
                 ["mark", [2]]]),
        (False, [["prekeys", [[5, "09"], [9, "08"]], True,
                  "Transactional", 1]]),
        (True, [["devices", [["100", 2], ["200", 1]],
                 ["Store:Hosted", "Preserve"], "DefaultLoop", None],
                ["account_type", "100"], ["account_type", "200"]]),
        (True, [["devices", [["100", 2]], ["Store:Hosted"],
                 "DefaultLoop", None],
                ["devices", [["100", 3]], ["Preserve"],
                 "DefaultLoop", None],
                ["account_type", "100"]]),
        (True, [["devices", [["100", 2]], ["Store:Hosted"],
                 "DefaultLoop", None],
                ["delete_devices", "100"],
                ["account_type", "100"]]),
        (False, [["devices", [["100", 2]], ["Store:Hosted"],
                  "DefaultLoop", None],
                 ["account_type", "100"]]),
        (True, [["devices", [["100", 2], ["200", 1]], ["Preserve"],
                 "DefaultLoop", None]]),
        (True, [["devices", [["100", 2], ["200", 1]],
                 ["Store:Hosted", "Store:E2ee"],
                 "Transactional", 1],
                ["account_type", "100"]]),
        (True, [["devices", [["100", 2], ["200", 1]],
                 ["Store:Hosted", "Store:E2ee"],
                 "DefaultLoop", 1],
                ["account_type", "100"],
                ["account_type", "200"]]),
        (False, [["put", "group_metadata", [["g", "ff"]],
                  "DefaultLoop", None],
                 ["get", "group_metadata", ["g"]]]),
    ]
    cases = []
    for supports, ops in scenarios:
        backend = Backend(supports)
        results = []
        for op in ops:
            if op[0] == "put":
                applied, error = backend.put_batch(
                    op[1], [tuple(x) for x in op[2]], op[3], op[4])
                results.append(f"applied={applied};error={opt_text(error)}")
            elif op[0] == "delete":
                applied, error = backend.delete_batch(
                    op[1], op[2], op[3], op[4])
                results.append(f"applied={applied};error={opt_text(error)}")
            elif op[0] == "get":
                rows = backend.get_batch(op[1], op[2])
                results.append(",".join(f"{k}:{v}" for k, v in rows)
                               or "<empty>")
            elif op[0] == "aligned":
                rows = backend.get_aligned(op[1], op[2])
                results.append(",".join(opt_text(v) for v in rows))
            elif op[0] == "prekeys":
                applied, error = backend.store_prekeys(
                    [tuple(x) for x in op[1]], op[2], op[3], op[4])
                results.append(f"applied={applied};error={opt_text(error)}")
            elif op[0] == "mark":
                backend.mark_uploaded(op[1])
                results.append("marked")
            elif op[0] == "remove_prekeys":
                backend.remove_prekeys(op[1])
                results.append("removed")
            elif op[0] == "devices":
                applied, error = backend.update_devices_typed(
                    [tuple(x) for x in op[1]], op[2], op[3], op[4])
                results.append(f"applied={applied};error={opt_text(error)}")
            elif op[0] == "delete_devices":
                backend.delete_devices(op[1])
                results.append("deleted")
            elif op[0] == "account_type":
                results.append(opt_text(backend.account_type(op[1])))
        cases.append({"supports_types": supports, "ops": ops,
                      "want": backend.summary() + ";results="
                      + "|".join(results)})
    chaos = []
    for draw in range(28):
        for newest in (False, True):
            chaos.append({"draw": draw, "newest": newest,
                          "want": chaos_action(draw, newest)})
    failures = []
    for preferred in ("None", "Session", "SenderKey"):
        for session_pending in (False, True):
            for sender_pending in (False, True):
                failures.append({
                    "preferred": preferred,
                    "session": session_pending,
                    "sender": sender_pending,
                    "want": failure_for_pending(
                        preferred, session_pending, sender_pending)})
    splitmix_cases = []
    state = 0
    for seed in (0, 1, 42, 2**63):
        next_state, value = splitmix(seed)
        splitmix_cases.append({"seed": seed,
                               "want": f"{next_state}:{value}"})
    return {"backend": cases, "chaos": chaos, "failures": failures,
            "splitmix": splitmix_cases}


def fixture():
    data = {}
    data.update(member_fixture())
    data.update(topology_fixture())
    data.update(registry_fixture())
    data.update(journal_fixture())
    data.update(backend_fixture())
    return data


def build_checks(fx):
    checks = []

    def add(kind, case, desc):
        checks.append({"kind": kind, "case": case, "desc": desc})

    add("10m.constants", None, "registry journal backend constants")
    for i in range(len(fx["member"])):
        add("10m.member", i, "member index probe")
    for i in range(len(fx["changed"])):
        add("10m.changed", i, "changed members filter")
    for i in range(len(fx["topology"])):
        add("10m.topology", i, "topology log scenario")
    for i in range(len(fx["memo"])):
        add("10m.memo", i, "memo validity decision")
    for i in range(len(fx["registry"])):
        add("10m.registry", i, "registry cache scenario")
    for i in range(len(fx["durable"])):
        add("10m.durable", i, "durable row read selection")
    for i in range(len(fx["classification"])):
        add("10m.classification", i, "backend error classification")
    for i in range(len(fx["has_device"])):
        add("10m.has_device", i, "registry has device")
    for i in range(len(fx["journal"])):
        add("10m.journal", i, "identity journal scenario")
    for i in range(len(fx["fingerprints"])):
        add("10m.fingerprint", i, "continuity fingerprint")
    for i in range(len(fx["bootstrap"])):
        add("10m.bootstrap", i, "bootstrap epoch unchanged")
    for i in range(len(fx["backend"])):
        add("10m.backend", i, "backend batch scenario")
    for i in range(len(fx["chaos"])):
        add("10m.chaos", i, "chaos action table")
    for i in range(len(fx["failures"])):
        add("10m.chaos_failure", i, "chaos failure selection")
    for i in range(len(fx["splitmix"])):
        add("10m.splitmix", i, "chaos splitmix step")
    add("10m.registry_effect", None, "registry store effect run")
    add("10m.backend_effect", None, "backend io effect run")
    add("invariant.10m.topology_restamp", None,
        "topology restamp invariant")
    add("invariant.10m.journal_replay", None,
        "journal replay invariant")
    add("invariant.10m.backend_roundtrip", None,
        "backend batch roundtrip invariant")
    return checks


def main() -> int:
    fx = fixture()
    write_json(CONTRACT / "fixtures" /
               "registry_journal_backend.json", fx)
    data = json.loads((CONTRACT / "checks.json").read_text())
    base = [c for c in data["checks"]
            if not c["kind"].startswith(("10m.", "invariant.10m."))]
    new = build_checks(fx)
    checks = base + new
    for i, c in enumerate(checks):
        c["id"] = f"P10-{i + 1:03d}"
    slice_name = data.get("slice", "10a")
    if "10m" not in slice_name:
        slice_name = slice_name + "+10m"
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
          f"({len(new)} in 10m), {len(entries)} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
