#!/usr/bin/env python3
"""Mediaconn refresh and signal-cache checkout/eviction fixtures
for slice 10j, computed from the oracle rules. Imported by
seal_10j.py."""

from __future__ import annotations


def opt(value):
    return "<none>" if value is None else str(value)


# --- Mediaconn refresh model ---

def mediaconn_expiry():
    cases = []
    for ttl, auth_ttl, fetched, now in [
        (3600, None, 1000, 1000), (3600, None, 1000, 3601000),
        (3600, None, 1000, 3601001), (3600, 60, 1000, 61000),
        (3600, 60, 1000, 61001), (60, 3600, 0, 60000),
        (60, 3600, 0, 60001), (0, None, 5000, 5000),
        (0, None, 5000, 5001), (100, 0, 0, 1),
        (100, None, 5000, 4000),
    ]:
        effective = ttl if auth_ttl is None else min(ttl, auth_ttl)
        elapsed = max(0, now - fetched)
        cases.append({
            "ttl": ttl, "auth_ttl": auth_ttl, "fetched": fetched,
            "now": now, "effective": effective,
            "expired": elapsed > effective * 1000,
        })
    return cases


def mediaconn_scenario(steps, generation):
    cached = None
    seq = 0
    flight = None
    conn_gen = generation
    log = []

    def expired(conn, now):
        effective = conn["ttl"] if conn["auth_ttl"] is None else \
            min(conn["ttl"], conn["auth_ttl"])
        return max(0, now - conn["fetched"]) > effective * 1000

    for step in steps:
        parts = step.split(":")
        op = parts[0]
        if op == "seed":
            cached = {"auth": parts[1], "ttl": int(parts[2]),
                      "auth_ttl": None if parts[3] == "-1"
                      else int(parts[3]),
                      "fetched": int(parts[4]),
                      "hosts": ["mmg.whatsapp.net"]}
            log.append("seeded")
        elif op == "invalidate":
            if cached is not None:
                cached = None
                seq = (seq + 1) % (1 << 64)
                flight = None
            log.append(f"seq={seq}")
        elif op == "advance_gen":
            conn_gen += 1
            log.append(f"gen={conn_gen}")
        elif op in ("begin", "claim"):
            if op == "begin":
                force, gen, now, fid = parts[1] == "1", int(parts[2]), \
                    int(parts[3]), int(parts[4])
                if not force and cached is not None and \
                        not expired(cached, now):
                    if conn_gen != gen:
                        log.append("err:NotConnected")
                        continue
                    log.append(f"Cached:{cached['auth']}")
                    continue
            else:
                gen, fid = int(parts[1]), int(parts[2])
            if conn_gen != gen:
                log.append("err:NotConnected")
                continue
            if flight is not None and flight["gen"] == gen:
                flight["waiters"] += 1
                log.append(f"Joined:{flight['id']}:{flight['waiters']}")
            else:
                flight = {"id": fid, "gen": gen, "waiters": 0}
                log.append(f"Leader:{fid}")
        elif op == "recheck":
            fid, force, gen, now = int(parts[1]), parts[2] == "1", \
                int(parts[3]), int(parts[4])
            if not force and cached is not None and \
                    not expired(cached, now):
                if conn_gen != gen:
                    log.append("err:NotConnected")
                    continue
                if flight is not None and flight["id"] == fid:
                    flight = None
                log.append(f"hit:{cached['auth']}")
            else:
                log.append("miss")
        elif op == "fetch_begin":
            gen = int(parts[1])
            if conn_gen != gen:
                log.append("err:NotConnected")
                continue
            log.append(f"seq_taken={seq}")
            seq = (seq + 1) % (1 << 64)
        elif op == "publish":
            gen, taken, auth = int(parts[1]), int(parts[2]), parts[3]
            ttl, fetched = int(parts[4]), int(parts[5])
            if conn_gen != gen:
                log.append("err:NotConnected")
                continue
            published = (taken + 1) % (1 << 64) == seq
            if published:
                cached = {"auth": auth, "ttl": ttl, "auth_ttl": None,
                          "fetched": fetched,
                          "hosts": ["mmg.whatsapp.net"]}
            log.append(f"published={str(published).lower()}")
        elif op in ("finish_ok", "finish_fail", "drop"):
            fid = int(parts[1])
            waiters = flight["waiters"] if flight is not None and \
                flight["id"] == fid else 0
            if flight is not None and flight["id"] == fid:
                flight = None
            if op == "drop":
                log.append("dropped")
            elif waiters > 0:
                kind = "Refreshed" if op == "finish_ok" else "Failed"
                log.append(f"waiter={kind}")
            else:
                log.append("waiter=<none>")
        elif op == "route":
            gen, now = int(parts[1]), int(parts[2])
            if conn_gen != gen:
                log.append("err:NotConnected")
            elif cached is not None and not expired(cached, now):
                log.append("route=" + ",".join(cached["hosts"]))
            else:
                log.append("route=<none>")
        else:
            raise ValueError(step)
    final = ";".join([
        "cached=" + (cached["auth"] if cached else "<none>"),
        f"seq={seq}",
        "flight=" + (f"{flight['id']}:{flight['gen']}:"
                     f"{flight['waiters']}" if flight else "<none>"),
        f"gen={conn_gen}",
    ])
    return ",".join(log) + "|" + final


def mediaconn_fixture():
    scenarios = [
        (7, ["seed:a1:3600:-1:1000", "begin:0:7:2000:41"]),
        (7, ["seed:a1:3600:60:1000", "begin:0:7:70000:41",
             "begin:0:7:70000:42", "finish_ok:41:a2"]),
        (7, ["begin:1:7:0:41", "begin:1:7:0:42", "begin:0:7:0:43",
             "finish_fail:41:timeout"]),
        (7, ["seed:a1:3600:-1:0", "invalidate", "invalidate"]),
        (7, ["invalidate", "begin:0:7:0:41", "invalidate",
             "begin:0:7:0:42"]),
        (7, ["begin:0:7:0:41", "fetch_begin:7", "publish:7:0:a2:3600:0",
             "finish_ok:41:a2", "begin:0:7:1000:43"]),
        (7, ["begin:0:7:0:41", "fetch_begin:7", "invalidate",
             "publish:7:0:a2:3600:0"]),
        (7, ["seed:a1:3600:-1:0", "begin:1:7:0:41", "fetch_begin:7",
             "seed:a9:3600:-1:0", "recheck:41:0:7:1000"]),
        (7, ["begin:0:7:0:41", "begin:0:7:0:42", "drop:41",
             "begin:0:7:0:43"]),
        (7, ["seed:a1:3600:-1:0", "advance_gen", "begin:0:7:0:41",
             "route:7:0", "route:8:0"]),
        (7, ["begin:0:7:0:41", "advance_gen", "begin:0:8:0:42",
             "finish_ok:42:a2"]),
        (7, ["fetch_begin:9", "publish:9:0:a1:60:0"]),
        (7, ["seed:a1:60:-1:0", "route:7:60000", "route:7:60001"]),
        (7, ["begin:0:7:0:41", "finish_ok:99:a2", "begin:0:7:0:42"]),
    ]
    failures = [
        ("timeout", 0, "", None, None, "", "TimedOut", "TimedOut",
         "timed out", True, False),
        ("transport", 0, "", None, None, "", "TransportGone",
         "NotConnected", "not connected", False, True),
        ("refused", 401, "unauthorized", "auth", 30, "node",
         "Refused", "Refused", "server error 401: unauthorized",
         False, False),
        ("other", 0, "boom", None, None, "", "Other", "SharedAttempt",
         "media_conn refresh failed on a shared attempt: boom",
         False, False),
    ]
    return {
        "expiry": mediaconn_expiry(),
        "scenarios": [{"generation": gen, "steps": steps,
                       "want": mediaconn_scenario(steps, gen)}
                      for gen, steps in scenarios],
        "failures": [{
            "kind": kind, "code": code, "text": text,
            "error_type": error_type, "backoff": backoff,
            "response": response, "want": ";".join([
                f"class={cls}", f"error={err}", f"message={message}",
                f"timeout={str(is_timeout).lower()}",
                f"gone={str(is_gone).lower()}"]),
        } for kind, code, text, error_type, backoff, response, cls,
            err, message, is_timeout, is_gone in failures],
    }


# --- Signal-cache checkout and eviction model ---

def high_watermark(max_entries):
    return max_entries + max(max_entries // 8, 16)


def eviction_candidates(entries, max_entries, session_kind):
    pinned = sum(1 for e in entries if e["dirty"] or e["deleted"])
    if len(entries) <= high_watermark(max_entries) or \
            pinned >= len(entries):
        return []
    overflow = max(0, len(entries) - max_entries)
    limit = min(overflow, len(entries) - pinned)
    keys = []
    negatives = 0
    for entry in entries:
        if entry["dirty"] or entry["deleted"]:
            continue
        if session_kind and entry["checked_out"]:
            continue
        if negatives == limit:
            break
        if len(keys) == limit:
            if not entry["negative"]:
                continue
            keys[negatives] = entry["key"]
        else:
            keys.append(entry["key"])
            if entry["negative"]:
                last = len(keys) - 1
                keys[negatives], keys[last] = keys[last], keys[negatives]
        if entry["negative"]:
            negatives += 1
        if negatives == limit:
            break
    return keys


class SignalSim:
    def __init__(self, max_entries):
        self.entries = []  # [address, code, record, had, token]
        self.dirty = []
        self.deleted = []
        self.reservation = []
        self.prekeys = []
        self.pending = []
        self.gen = 0
        self.recovery = 0
        self.next_token = 1
        self.max_entries = max_entries
        self.last = None  # (address, key_gen, token)

    def find(self, address):
        for entry in self.entries:
            if entry[0] == address:
                return entry
        return None

    def set_entry(self, address, code, record=None, had=False, token=0,
                  snapshot=None):
        entry = self.find(address)
        value = [address, code, record, had, token, snapshot]
        if entry is None:
            self.entries.append(value)
        else:
            entry[:] = value

    def evict(self):
        models = [{
            "key": e[0], "negative": e[1] == "Absent",
            "dirty": e[0] in self.dirty,
            "deleted": e[0] in self.deleted,
            "checked_out": e[1] == "CheckedOut",
        } for e in self.entries]
        for key in eviction_candidates(models, self.max_entries, True):
            self.entries = [e for e in self.entries if e[0] != key]

    def put(self, address, record, pending):
        if pending and address not in self.reservation:
            self.reservation.append(address)
        self.set_entry(address, "Present", record)
        if address in self.deleted:
            self.deleted.remove(address)
        if address not in self.dirty:
            self.dirty.append(address)
        self.evict()

    def checkout(self, address):
        token = self.next_token or 1
        self.next_token = (token + 1) % (1 << 64)
        if self.next_token == 0:
            self.next_token = 1
        entry = self.find(address)
        if entry is not None and entry[1] == "CheckedOut":
            return "Busy"
        self.last = (address, self.gen, token)
        if entry is None:
            return f"Missing:{self.gen}:{token}"
        if entry[1] == "Present":
            snapshot = entry[2] if address in self.reservation else None
            record = entry[2]
            self.set_entry(address, "CheckedOut", None, True, token,
                           snapshot)
            return f"Present:{record}:{self.gen}:{token}"
        self.set_entry(address, "CheckedOut", None, False, token)
        return f"Absent:{self.gen}:{token}"

    def restore_valid(self, address, key, had):
        if key[1] != self.gen:
            return False
        entry = self.find(address)
        return entry is not None and entry[1] == "CheckedOut" and \
            entry[3] == had and entry[4] == key[2]

    def run(self, steps):
        log = []
        for step in steps:
            parts = step.split(":")
            op = parts[0]
            if op == "put":
                self.put(parts[1], parts[2], parts[3] == "1")
                log.append("put")
            elif op == "install":
                record = None if parts[2] == "none" else parts[2]
                if record is None:
                    self.set_entry(parts[1], "Absent")
                else:
                    self.set_entry(parts[1], "Present", record)
                self.evict()
                log.append("installed")
            elif op == "delete":
                self.set_entry(parts[1], "Absent")
                if parts[1] not in self.deleted:
                    self.deleted.append(parts[1])
                if parts[1] in self.dirty:
                    self.dirty.remove(parts[1])
                log.append("deleted")
            elif op == "checkout":
                log.append(self.checkout(parts[1]))
            elif op == "restore":
                record, had, lock, pending = parts[1], \
                    parts[2] == "1", parts[3] == "1", parts[4] == "1"
                address, key = self.last[0], self.last
                if key[1] != self.recovery:
                    log.append("Rejected")
                elif lock:
                    if not self.restore_valid(address, key, had):
                        log.append("Rejected")
                    else:
                        self.put(address, record, pending)
                        log.append("Stored")
                else:
                    self.pending.append((address, record, key, had, True))
                    log.append("Pending")
            elif op == "cancel":
                lock = parts[1] == "1"
                address, key = self.last[0], self.last
                if key[1] != self.recovery:
                    log.append("cancelled")
                elif not lock:
                    self.pending.append((address, None, key, False,
                                         False))
                    log.append("queued")
                else:
                    if self.restore_valid(address, key, False):
                        self.set_entry(address, "Absent")
                        self.evict()
                    log.append("cancelled")
            elif op == "drain":
                completions = []
                pending, self.pending = self.pending, []
                for address, record, key, had, completion in pending:
                    valid = self.restore_valid(address, key, had)
                    if valid:
                        if record is not None:
                            self.put(address, record, False)
                        else:
                            self.set_entry(address, "Absent")
                    if completion:
                        completions.append(str(valid).lower())
                self.evict()
                log.append("drain=" + ",".join(completions))
            elif op == "peek":
                entry = self.find(parts[1])
                if entry is None:
                    log.append("peek=unknown")
                elif entry[1] == "Present":
                    log.append(f"peek={entry[2]}")
                else:
                    log.append("peek=<none>")
            elif op == "has":
                entry = self.find(parts[1])
                if entry is None:
                    log.append("has=unknown")
                else:
                    exists = entry[1] == "Present" or \
                        (entry[1] == "CheckedOut" and entry[3])
                    log.append(f"has={str(exists).lower()}")
            elif op == "clear":
                self.entries, self.dirty, self.deleted = [], [], []
                self.reservation = []
                log.append("cleared")
            elif op == "clear_clean":
                self.entries = [e for e in self.entries
                                if e[1] == "CheckedOut"]
                log.append("cleared_clean")
            elif op == "discard":
                self.entries, self.dirty, self.deleted = [], [], []
                self.reservation, self.prekeys = [], []
                self.gen = self.recovery = int(parts[2])
                log.append("discarded")
            elif op == "set_max":
                self.max_entries = int(parts[1])
                log.append("max_set")
            elif op == "set_token":
                self.next_token = int(parts[1])
                log.append("token_set")
            elif op == "evict":
                self.evict()
                log.append("evicted")
            else:
                raise ValueError(step)
        final = ";".join([
            "entries=" + ",".join(f"{e[0]}:{e[1]}"
                                   for e in self.entries),
            "dirty=" + ",".join(self.dirty),
            "deleted=" + ",".join(self.deleted),
            "reservation=" + ",".join(self.reservation),
            f"pending={len(self.pending)}",
            f"next_token={self.next_token}",
        ])
        return ",".join(log) + "|" + final


def signal_fixture():
    scenarios = [
        (10, ["put:a:aa:0", "checkout:a", "checkout:a",
              "restore:bb:1:1:0", "peek:a"]),
        (10, ["install:a:none", "checkout:a", "cancel:1", "has:a"]),
        (10, ["checkout:a", "install:a:aa", "checkout:a"]),
        (10, ["put:a:aa:1", "checkout:a", "peek:a", "has:a"]),
        (10, ["put:a:aa:0", "checkout:a", "restore:bb:0:1:0",
              "restore:bb:1:1:0"]),
        (10, ["put:a:aa:0", "checkout:a", "restore:bb:1:0:0",
              "drain", "peek:a"]),
        (10, ["install:a:none", "checkout:a", "cancel:0", "drain",
              "has:a"]),
        (10, ["put:a:aa:0", "delete:a", "checkout:a", "cancel:1"]),
        (10, ["put:a:aa:0", "put:b:bb:0", "checkout:a", "clear_clean",
              "peek:b"]),
        (10, ["put:a:aa:0", "discard:5:3", "checkout:a",
              "restore:bb:0:1:0"]),
        (10, ["set_token:18446744073709551615", "checkout:a",
              "checkout:b"]),
        (10, ["set_token:0", "checkout:a"]),
        (2, ["install:a:aa", "install:b:bb", "install:c:none",
              "install:d:dd"] +
         [f"install:k{i}:ee" for i in range(16)] + ["evict"]),
        (10, ["put:a:aa:0", "clear", "peek:a", "has:a"]),
    ]
    eviction_cases = []
    for count, max_entries, negatives, dirty, deleted, checked in [
        (20, 2, [19], [], [], []),
        (20, 2, [], [], [], []),
        (20, 2, [0, 1, 2], [], [], []),
        (20, 2, [18, 19], [0, 1], [], []),
        (20, 18, [19], [], [], []),
        (10, 2, [9], [], [], []),
        (30, 10, [25, 26, 27, 28, 29], [0], [1], [2]),
        (30, 10, [], list(range(30)), [], []),
        (5, 0, [4], [], [], []),
        (25, 5, [20, 21, 22, 23, 24], [], [], list(range(10))),
    ]:
        entries = [{
            "key": f"k{i}", "negative": i in negatives,
            "dirty": i in dirty, "deleted": i in deleted,
            "checked_out": i in checked,
        } for i in range(count)]
        eviction_cases.append({
            "count": count, "max": max_entries, "negatives": negatives,
            "dirty": dirty, "deleted": deleted, "checked": checked,
            "want": ",".join(eviction_candidates(entries, max_entries,
                                                 True)),
            "want_byte": ",".join(
                e["key"] for e in entries
                if e["key"] not in eviction_candidates(
                    entries, max_entries, False)),
        })
    cold = []
    for attempt, same, removed in [
            (0, True, False), (0, False, False), (0, True, True),
            (1, False, False), (1, True, True), (5, False, True)]:
        want = "Install" if same and not removed else \
            ("RetryUnlocked" if attempt + 1 < 2 else "LockedRead")
        cold.append({"attempt": attempt, "same": same,
                     "removed": removed, "want": want})
    return {
        "scenarios": [{"max": max_entries, "steps": steps,
                       "want": SignalSim(max_entries).run(steps)}
                      for max_entries, steps in scenarios],
        "eviction": eviction_cases,
        "cold": cold,
        "compact": [
            {"users": users, "entries": entries, "max": max_entries,
             "want": users > high_watermark(max_entries)
             and users > entries}
            for users, entries, max_entries in [
                (30, 10, 2), (18, 10, 2), (19, 25, 2), (100, 50, 10),
                (21, 20, 10), (22, 20, 10)]],
    }
