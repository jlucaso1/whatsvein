#!/usr/bin/env python3
"""Independent models for parcel 10 slice 10m fixtures.

Rules transcribed from the whatsapp-rust oracle at
162a04aa152007cdb9f7fe817dfd8aa6381cc9d2
(src/client/device_registry.rs, src/client/device_topology.rs,
src/client/member_index.rs, wacore/src/store/signal_cache.rs
IdentityContinuity, wacore/src/store/traits.rs batch defaults,
wacore/src/store/signal_cache_durability_chaos.rs). The oracle
was read, not executed. Fingerprints are explicit inputs.
"""

from __future__ import annotations

MAX_U64 = 2**64 - 1
PRIMARY = 1 << 63
MASK = PRIMARY - 1


def member_index(fps):
    return sorted(set(fps))


def changed_is_large(members):
    return len(member_index(members)) >= 64


def changed_intersects(members, probe):
    return bool(set(member_index(members)) & set(member_index(probe)))


class Topology:
    def __init__(self, capacity=4096):
        self.generation = 0
        self.entries = []  # (generation, forget, [fps])
        self.fingerprints = 0
        self.floor = 0
        self.capacity = capacity

    def record_global(self):
        self.generation += 1
        self.entries = []
        self.fingerprints = 0
        self.floor = self.generation

    def _evict_oldest(self):
        gen, forget, touched = self.entries[0]
        self.floor = gen
        if forget:
            while self.entries and self.entries[0][1] \
                    and self.entries[0][0] == gen:
                self.fingerprints -= len(self.entries[0][2])
                self.entries.pop(0)
        else:
            self.fingerprints -= len(touched)
            self.entries.pop(0)

    def record(self, fps, forget=False):
        touched = member_index(fps)
        if len(touched) > self.capacity:
            self.record_global()
            return
        generation = self.generation + 1
        if touched:
            while self.fingerprints + len(touched) > self.capacity:
                self._evict_oldest()
            self.fingerprints += len(touched)
            if forget:
                for fp in touched:
                    self.entries.append((generation, True, [fp]))
            else:
                self.entries.append((generation, False, touched))
        self.generation = generation

    def unchanged_for(self, since, members):
        if self.floor > since:
            return False
        member_set = set(member_index(members))
        return all(not (set(t) & member_set)
                   for gen, _f, t in self.entries if gen > since)

    def touched_since(self, since, candidates):
        if self.floor > since:
            return None
        touched = set()
        for gen, forget, fps in self.entries:
            if gen > since and not forget:
                touched.update(fps)
        return [bool(set(member_index(c)) & touched)
                for c in candidates]

    def touch_count_since(self, since, members):
        if self.floor > since:
            return None
        member_set = set(member_index(members))
        return sum(1 for gen, _f, t in self.entries
                   if gen > since and set(t) & member_set)

    def summary(self):
        entries = ",".join(
            f"{gen}{'F' if forget else 'D'}:"
            + "+".join(str(x) for x in touched)
            for gen, forget, touched in self.entries)
        return (f"gen={self.generation};floor={self.floor};"
                f"fp={self.fingerprints};entries={entries}")


def group_memo(enabled, present, same_info, memo_gen, topo, members):
    if not enabled:
        return "Bypassed", memo_gen
    if not present:
        return "MissAbsent", memo_gen
    if not same_info:
        return "MissGroupInfo", memo_gen
    if memo_gen == topo.generation:
        return "Hit", memo_gen
    if topo.unchanged_for(memo_gen, members):
        return "Restamp", max(topo.generation, memo_gen)
    return "MissTopology", memo_gen


def dm_memo(refresh, enabled, present, same_id, memo_gen, topo, members):
    if refresh or not enabled:
        return "Bypassed", memo_gen
    if not present:
        return "MissAbsent", memo_gen
    if not same_id:
        return "MissIdentity", memo_gen
    if memo_gen == topo.generation:
        return "Hit", memo_gen
    if topo.unchanged_for(memo_gen, members):
        return "Restamp", max(topo.generation, memo_gen)
    return "MissTopology", memo_gen


class RegistryCache:
    def __init__(self):
        self.entries = []  # (key, device_count)
        self.suppressed = []
        self.topology = Topology()

    def _set(self, key, count):
        self.entries = [(k, count if k == key else c)
                        for k, c in self.entries]
        if key not in [k for k, _ in self.entries]:
            self.entries.append((key, count))
        self.suppressed = [k for k in self.suppressed if k != key]

    def _remove(self, key):
        self.entries = [(k, c) for k, c in self.entries if k != key]

    def summary(self):
        keys = ",".join(f"{k}:{c}" for k, c in self.entries)
        return (f"keys={keys};suppressed={','.join(self.suppressed)};"
                + self.topology.summary())


def durable_select(answers, kind, include_empty, checked, fill):
    """answers: (kind, user, device_count) or (kind, message, None)."""
    records, warnings = [], []
    if kind == "Batch":
        for ans in answers:
            if ans[0] == "Row":
                if ans[2]:
                    records.append(ans[1])
            elif ans[0] == "Failed":
                return [], [], ans[1], warnings
    else:
        for ans in answers:
            if ans[0] == "Row":
                if include_empty or ans[2]:
                    records.append(ans[1])
                    break
            elif ans[0] == "Failed":
                if checked:
                    return [], [], ans[1], warnings
                warnings.append(ans[1])
    promoted = list(records) if fill else []
    return records, promoted, None, warnings


CLASSIFICATION = {
    "Serialization": "serialization",
    "Validation": "validation",
    "InvalidMessageSecret": "invalid stored secret",
    "Connection": "connection",
    "Database": "database",
    "RetriesExhausted": "database contention",
    "Migration": "migration",
    "InvalidConfig": "invalid config",
    "DeviceNotFound": "device not found",
}


def classification(variant, io_kind):
    if variant == "Io":
        return f"io ({io_kind or 'Other'})"
    return CLASSIFICATION[variant]


def continuity_fingerprint(value):
    return max(value & MASK, 1)


class Journal:
    def __init__(self, capacity=1024):
        self.generation = 0
        self.floor = 0
        self.active = 0
        self.active_since = 0
        self.users = []  # (generation, tag)
        self.capacity = capacity

    @classmethod
    def unavailable(cls):
        journal = cls()
        journal.generation = MAX_U64
        return journal

    def snapshot(self):
        if self.generation == MAX_U64:
            return None
        return self.generation if self.active == 0 \
            else self.active_since

    def primary_snapshot(self):
        if self.generation == MAX_U64:
            return None
        for gen, tag in self.users:
            if tag == PRIMARY:
                return max(gen - 1, 0)
        return self.generation

    def primary_floor(self):
        if not self.users:
            return self.floor
        return self.users[0][0] if self.users[0][1] == 0 else 0

    def unchanged(self, snapshot, fps, primary_only):
        if snapshot is None:
            return False
        floor = self.primary_floor() if primary_only else self.floor
        if snapshot < floor or snapshot > self.generation \
                or self.generation == MAX_U64:
            return False
        for raw in fps:
            fingerprint = continuity_fingerprint(raw)
            for gen, changed in reversed(self.users):
                if gen <= snapshot:
                    break
                harmless = changed == 0 or changed == PRIMARY or (
                    primary_only and not changed & PRIMARY) or (
                    changed & MASK != fingerprint)
                if not harmless:
                    return False
        return True

    def _record(self, generation, fingerprint):
        if fingerprint != PRIMARY and fingerprint & PRIMARY:
            for gen, tag in reversed(self.users):
                if gen != generation:
                    break
                if tag == fingerprint:
                    return
        if not self.users and self.floor:
            self.users.insert(0, (self.floor, 0))
        while len(self.users) >= self.capacity:
            index = next((i for i, (_g, tag) in enumerate(self.users)
                          if tag not in (0, PRIMARY)), None)
            if index is None:
                self.generation = MAX_U64
                return
            evicted_gen, tag = self.users.pop(index)
            lost = min(evicted_gen + 1, MAX_U64)
            self.floor = max(self.floor, lost)
            if tag & PRIMARY:
                if self.users and self.users[0][1] == 0:
                    self.users[0] = (max(self.users[0][0], lost), 0)
                else:
                    self.users.insert(0, (lost, 0))
        self.users.append((generation, fingerprint))

    def changing(self, fps, primary):
        if self.active == 0:
            self.active_since = self.generation
        self.generation = min(self.generation + 1, MAX_U64)
        self.active += 1
        generation = self.generation
        guard = generation if primary else None
        if generation == MAX_U64:
            return guard
        if primary:
            self._record(generation, PRIMARY)
        for raw in fps:
            tag = continuity_fingerprint(raw) | (PRIMARY if primary
                                                 else 0)
            self._record(generation, tag)
        if not fps:
            self.floor = generation
            self.users = [u for u in self.users if u[1] == PRIMARY]
            if len(self.users) >= self.capacity:
                self.generation = MAX_U64
            elif self.users:
                self.users.insert(0, (generation, 0))
        return guard

    def drop_guard(self, guard):
        if guard is not None:
            for i, (gen, tag) in enumerate(self.users):
                if gen == guard and tag == PRIMARY:
                    self.users.pop(i)
                    break
        self.active = max(self.active - 1, 0)

    def checked_primary_change(self, epoch, subjects, changed):
        if not self.unchanged(epoch, subjects, True):
            return None, self.generation, False
        if not changed:
            return None, self.generation, \
                self.generation != MAX_U64
        guard = self.changing(changed, True)
        if self.generation == MAX_U64:
            self.drop_guard(guard)
            return None, MAX_U64, False
        return guard, self.generation, True

    def summary(self):
        users = ",".join(f"{g}:{t}" for g, t in self.users)
        return (f"gen={self.generation};floor={self.floor};"
                f"active={self.active};since={self.active_since};"
                f"users={users}")


class Backend:
    def __init__(self, supports_types=False):
        self.tables = {"identities": [], "sessions": [],
                       "sender_keys": [], "group_metadata": []}
        self.prekeys = []  # (id, bytes_hex, uploaded)
        self.device_lists = []  # (user, device_count)
        self.account_types = []
        self.supports_types = supports_types

    def _put(self, table, key, value):
        rows = self.tables[table]
        for i, (k, _v) in enumerate(rows):
            if k == key:
                rows[i] = (key, value)
                return
        rows.append((key, value))

    def _delete(self, table, key):
        self.tables[table] = [(k, v) for k, v in self.tables[table]
                              if k != key]

    def put_batch(self, table, items, mode, fail_at):
        applied = 0
        snapshot = list(self.tables[table])
        for i, (key, value) in enumerate(items):
            if fail_at == i:
                if mode == "Transactional":
                    self.tables[table] = snapshot
                    return 0, "database"
                return applied, "database"
            self._put(table, key, value)
            applied += 1
        return applied, None

    def delete_batch(self, table, keys, mode, fail_at):
        applied = 0
        snapshot = list(self.tables[table])
        for i, key in enumerate(keys):
            if fail_at == i:
                if mode == "Transactional":
                    self.tables[table] = snapshot
                    return 0, "database"
                return applied, "database"
            self._delete(table, key)
            applied += 1
        return applied, None

    def get_batch(self, table, keys):
        rows = dict(self.tables[table])
        return [(k, rows[k]) for k in keys if k in rows]

    def get_aligned(self, table, keys):
        rows = dict(self.tables[table])
        return [rows.get(k) for k in keys]

    def store_prekeys(self, keys, uploaded, mode, fail_at):
        applied = 0
        snapshot = list(self.prekeys)
        for i, (kid, value) in enumerate(keys):
            if fail_at == i:
                if mode == "Transactional":
                    self.prekeys = snapshot
                    return 0, "database"
                return applied, "database"
            self.prekeys = [(k, value if k == kid else v,
                             uploaded if k == kid else u)
                            for k, v, u in self.prekeys]
            if kid not in [k for k, _v, _u in self.prekeys]:
                self.prekeys.append((kid, value, uploaded))
            applied += 1
        return applied, None

    def mark_uploaded(self, ids):
        self.prekeys = [(k, v, True if k in ids else u)
                        for k, v, u in self.prekeys]

    def remove_prekeys(self, ids):
        self.prekeys = [r for r in self.prekeys if r[0] not in ids]

    def _apply_type(self, user, update):
        if not self.supports_types:
            return
        if update == "Preserve":
            return
        self.account_types = [(u, t) for u, t in self.account_types
                              if u != user]
        if update != "Clear":
            self.account_types.append((user, update.split(":", 1)[1]))

    def update_devices_typed(self, records, updates, mode, fail_at):
        if len(records) != len(updates):
            return 0, ("device list and account type counts differ "
                       f"(records: {len(records)}, "
                       f"updates: {len(updates)})")
        applied = 0
        snap_lists = list(self.device_lists)
        snap_types = list(self.account_types)
        for i, ((user, count), update) in enumerate(
                zip(records, updates)):
            if fail_at == i:
                if mode == "Transactional":
                    self.device_lists = snap_lists
                    self.account_types = snap_types
                    return 0, "database"
                return applied, "database"
            self.device_lists = [
                (u, count if u == user else c)
                for u, c in self.device_lists]
            if user not in [u for u, _c in self.device_lists]:
                self.device_lists.append((user, count))
            self._apply_type(user, update)
            applied += 1
        return applied, None

    def delete_devices(self, user):
        self.device_lists = [(u, c) for u, c in self.device_lists
                             if u != user]
        self._apply_type(user, "Clear")

    def account_type(self, user):
        if not self.supports_types:
            return None
        return dict(self.account_types).get(user)

    def summary(self):
        return (f"id={len(self.tables['identities'])};"
                f"sess={len(self.tables['sessions'])};"
                f"sk={len(self.tables['sender_keys'])};"
                f"pk={len(self.prekeys)};spk=0;"
                f"dev={len(self.device_lists)};"
                f"types={len(self.account_types)};"
                f"meta={len(self.tables['group_metadata'])}")


def chaos_action(draw, newest):
    table = {
        0: "DmSend:true", 7: "GroupSend:true", 14: "DmCancel",
        15: f"DeliverGroup:{str(newest).lower()}",
        16: "Flush", 17: "FailPendingFlush", 18: "CleanReload",
        19: "CrashReload", 20: "LossyClear", 21: "DeleteDm",
        22: "DeleteGroup", 23: "CheckoutDuringFlush",
        24: "RecoverGroup", 25: "DmRatchet",
        26: "DeleteGroupDurable", 27: "ColdDmReadAcrossFlush",
    }
    slot = draw % 28
    if slot in table:
        return table[slot]
    return "DmSend:false" if slot < 7 else "GroupSend:false"


def splitmix(state):
    state = (state + 0x9E3779B97F4A7C15) & MAX_U64
    value = state
    value = ((value ^ (value >> 30)) * 0xBF58476D1CE4E5B9) & MAX_U64
    value = ((value ^ (value >> 27)) * 0x94D049BB133111EB) & MAX_U64
    return state, value ^ (value >> 31)


def failure_for_pending(preferred, session_pending, sender_pending):
    if preferred == "None":
        return "None"
    if preferred == "Session":
        if session_pending:
            return "Session"
        return "SenderKey" if sender_pending else "None"
    if sender_pending:
        return "SenderKey"
    return "Session" if session_pending else "None"
