"""What one picture is drawn from, and the disk cache behind it.

Pages never touch the network: a background thread refreshes the cache and a request draws from it, so a slow Home
Assistant cannot keep the panel awake. A Snapshot is plain data, which is also what lets demo.py and the tests draw
every page without a home.
"""
import csv
import json
import math
import os
import tempfile
import time
from datetime import date
from functools import lru_cache

from .timefmt import DAY_S, parse_time

MISSING = (None, "", "unavailable", "unknown")
LONG_DAYS = 9                       # look back this far for auto-lock times, last cycles and a week of heating
LONG_EVERY_S = 4 * 3600             # the long read is big, so it is rare ...
RECENT_S = 36 * 3600                # ... and every refresh reads the last hours again
SILENCE_S = 30 * 60                 # a gap up to this is a restart; in a longer one a state may have changed, and back


def changes(series, only=None):
    """A state history without gaps (unavailable, unknown), without repeats and, with `only`, without any other state."""
    out = []
    for t, state in series:
        if state not in MISSING and (not only or state in only) and (not out or out[-1][1] != state):
            out.append((t, state))
    return out


def join(long, recent):
    """The rare long read and the fresh short one as one series; where they overlap they hold the same rows."""
    return sorted({(t, state) for t, state in long + recent}, key=lambda p: (p[0], str(p[1])))


class Snapshot:
    def __init__(self, now, states=None, history=None, climate=None, usage=None, read_at=None, history_at=None, as_of=None):
        self.now = now
        self.states = states or {}          # {entity: {"state", "attributes", "last_changed"}}
        self.history = history or {}        # {entity: [(epoch, state)]}
        self.climate = climate or {}        # {entity: [(epoch, "heat" | "cool" | "fan" | "idle" | "off" | None)]}
        self.usage = usage or {}            # {meter name: {date: amount}}
        # When each part was read. A value from the cache is as old as its read, not as old as the picture.
        self.read_at = now if read_at is None and self.states else read_at  # the states; None = there never was a read
        self.history_at = now if history_at is None else history_at
        self.as_of = now if as_of is None else as_of                        # the climate history

    @property
    def fresh(self):
        return bool(self.states)

    def state(self, entity):
        value = self.states.get(entity, {}).get("state")
        return None if value in MISSING else value

    def number(self, entity):
        try:
            value = float(self.state(entity))
        except (TypeError, ValueError):
            return None
        return value if math.isfinite(value) else None

    def time(self, entity):
        return parse_time(self.state(entity))

    def attributes(self, entity):
        return self.states.get(entity, {}).get("attributes") or {}

    def changed(self, entity):
        return parse_time(self.states.get(entity, {}).get("last_changed"))

    def series(self, entity, only=None):
        """The history ending in the present state. `only` leaves out all other states."""
        out, state = changes(self.history.get(entity, []), only), self.state(entity)
        if state and (not out or out[-1][1] != state) and self.changed(entity):
            out.append((self.changed(entity), state))
        return out

    def since(self, entity, only=None):
        """When the entity got its present state. After a Home Assistant restart last_changed is the restart; the
        history still knows the real moment, because the short gap in it is skipped. After a long gap only the time since
        then is sure. A change after the last history read is different: the history cannot know it, so last_changed counts."""
        series, changed = self.series(entity, only), self.changed(entity)
        if not series or series[-1][1] != self.state(entity):
            return None
        if changed and changed > self.history_at:
            return changed
        return max([series[-1][0]] + [end for _, end in self.silences(entity)])

    def silences(self, entity):
        """[(begin, end)] of the long gaps in the history, in which nobody knows what the entity did. A later last_changed
        ends a gap that was still open at the last history read; without one, the time since that read is a gap too."""
        gaps, begin = [], None
        for t, state in self.history.get(entity, []):
            if state in MISSING:
                begin = t if begin is None else begin
            elif begin is not None:
                gaps.append((begin, t))
                begin = None
        gaps.append((self.history_at if begin is None else begin, self.changed(entity) or 0))
        return [(begin, end) for begin, end in gaps if end - begin > SILENCE_S]


class Store:
    """The cache: one JSON file per read, each with the time it was made."""

    def __init__(self, cfg, client=None):
        self.cfg, self.client, self.folder = cfg, client, cfg["data_dir"]
        os.makedirs(self.folder, exist_ok=True)

    def path(self, name):
        return os.path.join(self.folder, name + ".json")

    def read(self, name):
        try:
            with open(self.path(name), encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return {"t": 0, "data": {}}

    def write(self, name, value):
        write_json(self.path(name), value)

    def refresh(self, ids, history_ids, climate_ids):
        """All network reads. Each one fails alone and keeps its last good copy. Returns {read: error}."""
        now, failed = time.time(), {}

        def part(name, get):
            try:
                self.write(name, {"t": now, "data": get()})
            except Exception as error:                  # any broken answer must not stop the other reads
                failed[name] = error
                print("%s refresh failed: %r" % (name, error), flush=True)

        part("states", lambda: self.client.states(ids))
        for name, read, wanted in (("history", self.client.history, history_ids),
                                   ("climate", self.client.climate_history, climate_ids)):
            part(name + "_recent", lambda: read(wanted, now - RECENT_S, now))
            if now - self.read(name + "_long")["t"] > LONG_EVERY_S:
                part(name + "_long", lambda: read(wanted, now - LONG_DAYS * DAY_S, now))
        return failed

    def joined(self, name):
        """({entity: series}, when the newer read was made; 0 if there was none)."""
        reads = self.read(name + "_long"), self.read(name + "_recent")
        (end, long), (read_at, recent) = ((r["t"], r["data"]) for r in reads)
        begin, known = read_at - RECENT_S, {}               # the recent read tells about the time from `begin` to `read_at`
        for entity, rows in long.items():
            # Home Assistant starts each answer with the state at its begin. An entity that is not in the newer answer has no
            # known state from there on, and if the two reads do not meet, none after the long one: its last state must not go on.
            if rows and (end < begin or (entity not in recent and end <= read_at)):
                rows = rows + [[end if rows[-1][0] > begin else min(end, begin), None]]
            known[entity] = rows
        long = known
        return {e: join(long.get(e, []), recent.get(e, [])) for e in set(long) | set(recent)}, max(r["t"] for r in reads)

    def snapshot(self, now):
        states = self.read("states")
        fresh = now - states["t"] <= self.cfg["stale_after_min"] * 60
        history, history_at = self.joined("history")
        climate, climate_at = self.joined("climate")
        return Snapshot(now, states["data"] if fresh else {}, history, climate,
                        {m["name"]: read_usage(m["csv"]) for m in self.cfg["utilities"]["meters"]},
                        read_at=states["t"] or None, history_at=history_at, as_of=climate_at or now)


def write_json(path, value):
    """Replace the file in one step, so a reader never sees half of it."""
    handle, temporary = tempfile.mkstemp(dir=os.path.dirname(path), suffix=".tmp")
    with os.fdopen(handle, "w", encoding="utf-8") as f:
        json.dump(value, f)
    os.replace(temporary, path)


def read_usage(path):
    """{date: amount} from a CSV with the columns date and value; {} without a usable file."""
    try:
        return _parse_usage(path, os.stat(path).st_mtime_ns)
    except OSError:
        return {}


@lru_cache(maxsize=16)
def _parse_usage(path, changed):
    """Rows of one date add up. A row that cannot be read is logged, once for each version of the file, and its day is left
    out: the sum of the other rows would look like a whole day."""
    out, bad, broken = {}, [], set()
    with open(path, encoding="utf-8-sig", errors="replace", newline="") as f:
        try:
            for number, row in enumerate(csv.DictReader(line.replace("\0", "") for line in f), 2):
                day, value = None, math.nan
                try:
                    day = date.fromisoformat(row["date"])
                    value = float(row["value"])
                except (KeyError, TypeError, ValueError):
                    pass
                if math.isfinite(value):
                    out[day] = out.get(day, 0.0) + value
                else:
                    bad.append(number)
                    broken.add(day)
        except csv.Error as error:
            print("%s: reading stopped: %s" % (path, error), flush=True)
    if bad:
        print("%s: rows not used: %d, the first is row %d" % (path, len(bad), bad[0]), flush=True)
    return {day: value for day, value in out.items() if day not in broken}
