"""What the data means: when a cycle ends, which door needs a person, what belongs on the list. No drawing here."""
from collections import Counter, namedtuple
from datetime import timedelta

from .timefmt import about, at_clock, clock, day_of, midnight, when

# ---------- appliances ----------
AGREE_S = 30 * 60                   # a reported end time counts only this close to start + stated length
SILENT = "No Report"                # it was running when it was last heard of

Cycle = namedtuple("Cycle", "name running line share")      # share: 0 to 1, or None


def cycle(snap, item):
    """One appliance: running, the line to print, and the share done.

    `ends_at` is not believed by itself. One integration first reported end times without their whole hours, so a cycle
    of several hours read as "done in under an hour". Start plus stated length is the check. With a length and no known
    start nothing can be checked, so there is no end time. Only a machine that states no length is taken at its word.
    """
    state = snap.state(item["status"])
    active = item["running_states"] + item.get("paused_states", [])
    start = stop = None
    was_on = None
    for t, value in snap.series(item["status"]):
        on = value in active
        if on and was_on is False:                          # a series that begins "on" does not know its start
            start = t
        if was_on and not on:
            stop = t
        was_on = on
    gaps = snap.silences(item["status"])
    if start and any(end >= start for _, end in gaps):      # it began somewhere in the gap, or this is another cycle by now
        start = None
    if any(end == stop for _, end in gaps):                 # it ended somewhere in the gap, not when it was heard again
        stop = None
    if state not in active:         # some machines are "unavailable" when they are off: their last end is still worth a line
        if not snap.fresh:
            line = "--"
        elif state is None and was_on:
            line = SILENT
        elif state is None:
            line = "Silent, Done " + when(stop, snap.now) if stop else "--"
        else:
            line = "Done " + when(stop, snap.now) if stop else "Off"
        return Cycle(item["name"], False, line, None)

    total, reported = snap.number(item.get("total_min")), snap.time(item.get("ends_at"))
    expected = start + total * 60 if start and total else None
    if reported and total and (not expected or abs(reported - expected) > AGREE_S):
        reported = None
    end = reported or expected
    if end and end <= snap.now:
        end = None
    percent = snap.number(item.get("progress"))
    if percent is not None:
        share = min(max(percent / 100.0, 0.0), 1.0)
    else:
        share = (snap.now - start) / (end - start) if start and end else None
    place = snap.state(item.get("place"))
    if state in item.get("paused_states", []):
        line = "Paused"
    elif end:
        line = "Done About " + about(end)
    elif place:
        line = "In the " + place
    else:
        line = "Since " + when(start, snap.now) if start else "Running"
    return Cycle(item["name"], True, line, share)


# ---------- doors ----------
TIMER_MIN = (2, 180)                # an unlocked spell longer than this is a habit or a schedule, not a timer
TIMER_SPELLS = 6                    # this many spells of the same length, and at least half of all spells
LATE_S = 5 * 60
OVERNIGHT_S = 16 * 3600             # a daily lock further away than this means the door would stay unlocked all night
BOLT = ("locked", "unlocked")       # many locks also report "locking" and "unlocking" on the way; those are left out

Door = namedtuple("Door", "name state detail needs_person")


def learned_auto_lock(series):
    """Minutes after which a lock locks itself, read from its own past; None if no such habit shows.

    Many locks do not expose the setting. A timer leaves a trace: many unlocked spells of one length.
    """
    bolt = [p for p in series if p[1] in BOLT]
    spells = [round((b[0] - a[0]) / 60) for a, b in zip(bolt, bolt[1:]) if (a[1], b[1]) == ("unlocked", "locked")]
    timer_like = [m for m in spells if TIMER_MIN[0] <= m <= TIMER_MIN[1]]
    if not timer_like:
        return None
    usual = Counter(timer_like).most_common(1)[0][0]
    same = sum(abs(m - usual) <= 1 for m in spells)
    return usual if same >= TIMER_SPELLS and same * 2 >= len(spells) else None


def door(snap, item):
    """The lock's state, one line about what happens next, and whether a person has to do something."""
    def result(state, detail, needs_person=False):
        return Door(item["name"], state, detail, needs_person)

    state = snap.state(item["lock"])
    if state is None:
        return result("Unknown", "No Fresh Report")
    if state in ("jammed", "open"):                         # "open": the latch is pulled back, which is more than unlocked
        return result(state.title(), "Check the Door", True)
    if state not in BOLT:
        return result(state.title(), "")

    since = snap.since(item["lock"], BOLT)
    minutes, daily = item.get("auto_lock_min", "learn"), item.get("locks_daily_at")
    if minutes == "learn":
        minutes = None if daily else learned_auto_lock(snap.series(item["lock"], BOLT))
    # Not sure: heard again after a long silence, or changed after the last history read, as any restart does.
    sure = since and since <= snap.history_at and not any(end == since for _, end in snap.silences(item["lock"]))
    by_hand = "Since %s, Lock by Hand" % when(since, snap.now) if sure else "Lock by Hand"
    if minutes:
        if state == "locked":
            return result("Locked", "Auto-Lock After %d Min" % minutes)
        if since is None:
            return result("Unlocked", "Locks Itself After %d Min" % minutes)
        due = since + minutes * 60
        if snap.now <= due + LATE_S:
            return result("Unlocked", "Locks Itself About " + clock(due))
        return result("Unlocked", "Auto-Lock Is Late, Check", True)
    if daily:
        today = day_of(snap.now)
        due = [at_clock(today + timedelta(days=k), daily) for k in (-1, 0, 1)]
        missed = [t for t in due if since is not None and since < t <= snap.now - LATE_S]
        following = min(t for t in due if t > snap.now - LATE_S)
        if state == "locked":
            return result("Locked", "Daily Auto-Lock at " + clock(following))
        if missed:
            return result("Unlocked", "Missed Its %s Lock" % clock(missed[-1]), True)
        if following - snap.now < OVERNIGHT_S:
            return result("Unlocked", "Locks Itself at " + clock(following))
        return result("Unlocked", by_hand, True)
    if state == "unlocked":
        return result("Unlocked", by_hand, True)
    return result("Locked", "No Auto-Lock" if "auto_lock_min" in item else "No Auto-Lock Seen")    # told, or only not learned


def leaking(snap, cfg):
    return [item["name"] for item in cfg["leaks"] if snap.state(item["sensor"]) == "on"]


# ---------- air ----------
OUTDOOR_CO2 = 400                   # ppm; outdoor air has about this much, so the bars start here

Air = namedtuple("Air", "head rooms stale outdoors")


def air(snap, cfg):
    """The headline, [(monitor, ppm or None)], the rooms over the limit, and the outdoor air in words."""
    rooms = [(item, snap.number(item["co2"])) for item in cfg["air"]]
    known = [ppm for _, ppm in rooms if ppm is not None]
    stale = [item["name"] for item, ppm in rooms if ppm is not None and ppm >= cfg["co2_limit"]]
    aqi = snap.number(cfg["outdoor_aqi"])
    if not known:
        head = "No Reading"
    elif stale and cfg["outdoor_aqi"] and aqi is None:
        head = "Stale, Outdoor Air Unknown"
    elif stale:
        head = "Open a Window" if aqi is None or aqi <= 100 else "Stale, but Bad Air Outside"
    elif len(known) < len(rooms):                           # no all-clear for a room that nobody measured
        head = "%d of %d Rooms Report%s" % (len(known), len(rooms), "s" if len(known) == 1 else "")
    else:
        head = "Air Is Fine"
    outdoors = "--"
    if aqi is not None:
        outdoors = "%s (AQI %d)" % ("Good" if aqi <= 50 else "Moderate" if aqi <= 100 else "Unhealthy", aqi)
    return Air(head, rooms, stale, outdoors)


# ---------- batteries ----------
# value: percent, "OK", "Low", or None without a reading; job and note: its line on the list; order: a full sentence
Battery = namedtuple("Battery", "name value job note order")
BatteryGroup = namedtuple("BatteryGroup", "title kind hub rows")


def battery_value(snap, entity):
    """Percent; or OK / Low for a device that reports nothing finer."""
    if entity and entity.startswith("binary_sensor."):
        return {"off": "OK", "on": "Low"}.get(snap.state(entity))
    return snap.number(entity)


def is_low(value, limit):
    return value == "Low" or isinstance(value, float) and value <= limit


def emptiest_first(batteries):
    """A device that only says Low says so when it is nearly empty, so it goes first."""
    return sorted(batteries, key=lambda b: b.value if isinstance(b.value, float) else -1.0)


def percent(value):
    return "%d %%" % value if isinstance(value, float) else value or "--"


def battery_plan(cfg):
    """The locks, leak sensors and air monitors named elsewhere in the config, then its own battery groups."""
    named = [("DOOR LOCKS", "Lock", cfg["doors"]), ("LEAK SENSORS", "Leak Sensor", cfg["leaks"]),
             ("CO₂ MONITORS", "CO₂ Monitor", cfg["air"])]
    plan = [{"title": title, "kind": kind, "items": {i["name"]: i["battery"] for i in items if i.get("battery")}}
            for title, kind, items in named]
    return [group for group in plan + cfg["batteries"] if group["items"]]


BATTERY_COLUMNS = 3
BATTERY_TITLE = 1.2                 # the title of a group takes the height of this many batteries
BATTERY_LINES = 16                  # a column with more is no longer readable, so config.py refuses it


def battery_columns(sizes):
    """([group numbers of each column], lines in the longest). A group goes to the shortest column so far, never split."""
    columns, tall = [[] for _ in range(BATTERY_COLUMNS)], [0.0] * BATTERY_COLUMNS
    for number, size in enumerate(sizes):
        k = tall.index(min(tall))
        columns[k].append(number)
        tall[k] += size + BATTERY_TITLE
    return columns, max(tall)


def battery_groups(snap, cfg):
    out = []
    for group in battery_plan(cfg):
        kind, rows = group.get("kind", ""), []
        for name, entity in group["items"].items():
            full, value = ("%s %s" % (name, kind)).strip(), battery_value(snap, entity)
            if group.get("rechargeable"):
                rows.append(Battery(name, value, "Charge " + full, percent(value) + " Left", "Charge " + full))
            else:
                rows.append(Battery(name, value, full, "Battery " + percent(value), "Replace %s Battery" % full))
        out.append(BatteryGroup(group["title"], kind, group.get("hub"), rows))
    return out


# ---------- to do ----------
HUB_OFFLINE = 3                     # this many silent sensors behind one hub: look at the hub, not at each sensor


def todo(snap, cfg):
    """[(job, note)]. Every line comes from a sensor, so it goes away when the job is done; nothing needs a tick.

    Water and doors come first. A sensor that says nothing is a line too: an empty list means that all is known and done.
    """
    if not snap.fresh:
        return []
    urgent = [("Check the " + name, "Leak") for name in leaking(snap, cfg)]
    urgent += [("Check the " + d.name, d.state) for d in (door(snap, item) for item in cfg["doors"]) if d.needs_person]
    low, silent, supplies, unknown = [], [], [], []
    for group in battery_groups(snap, cfg):
        low += [b for b in group.rows if is_low(b.value, cfg["low_battery"])]
        gone = [b.name for b in group.rows if b.value is None]
        if group.hub and len(gone) >= HUB_OFFLINE:
            silent.append(("Check the " + group.hub, "%d Offline" % len(gone)))
        else:
            silent += [("Check %s %s" % (name, group.kind), "Offline") for name in gone]
    for kind, items, key in (("Lock", cfg["doors"], "lock"), ("Leak Sensor", cfg["leaks"], "sensor"),
                             ("CO₂ Monitor", cfg["air"], "co2")):
        gone = [("Check %s %s" % (item["name"], kind), "Offline") for item in items if snap.state(item[key]) is None]
        silent += [line for line in gone if line not in silent]                     # its battery may have said so already
    for item in cfg["todo"]:
        state, limit = snap.state(item["entity"]), item.get("below")
        value = snap.number(item["entity"])
        if state is None or limit is not None and value is None:
            unknown.append((item["job"] + "?", "No Reading"))
        elif limit is not None and value <= limit:
            unit = snap.attributes(item["entity"]).get("unit_of_measurement", "")
            supplies.append((item["job"], item["note"] if "note" in item else " ".join(("%g %s Left" % (value, unit)).split())))
        elif limit is None and state == item.get("is", "on"):
            supplies.append((item["job"], item.get("note", "")))
    return urgent + [(b.job, b.note) for b in emptiest_first(low)] + silent + supplies + unknown


# ---------- heating and cooling ----------
SHORT_H = 0.05                      # less than this prints as 0.0 hours, so it is not mentioned
HEARD = 0.98                        # a day counts only if the device was silent for at most 2 % of it, about half an hour
ACTIONS = {"heating": "heat", "preheating": "heat", "defrosting": "heat", "cooling": "cool", "drying": "cool",
           "fan": "fan", "idle": "idle", "off": "idle"}


def climate_word(state, attributes):
    """What a climate device does, not what it is set to: a heater that waits at its setpoint is idle, not heating."""
    if state in (None, "unavailable", "unknown"):
        return None
    if state == "off":
        return "off"
    if attributes.get("hvac_action"):
        return ACTIONS.get(attributes["hvac_action"], "on")
    return "fan" if state == "fan_only" else "on"           # "on": it does not say whether it runs, or in a word unknown here


def climate_now(snap, item, unit):
    """(tag, target text). HEAT, COOL and FAN run now; IDLE waits; ON does not say."""
    attributes = snap.attributes(item["entity"])
    word = climate_word(snap.state(item["entity"]), attributes)
    if word is None:
        return "--", "No Report"
    if word in ("off", "fan"):
        return word.upper(), ""
    single, low, high = (attributes.get(k) for k in ("temperature", "target_temp_low", "target_temp_high"))
    target = single if single is not None else {"heat": low, "cool": high}.get(word)
    if target is None and low is not None and high is not None:
        return word.upper(), "%.1f to %s" % (low, temperature(high, unit))
    return word.upper(), "To " + temperature(target, unit) if target is not None else ""


def temperature(value, unit):
    return "%.1f %s" % (value, unit) if isinstance(value, (int, float)) else "--"


def climate_end(snap, cfg):
    """(up to when the hours count, whether that is old). An old history ends somewhere inside a day; that day would look
    like a full one, so only the whole days before it count."""
    if snap.now - snap.as_of <= cfg["stale_after_min"] * 60:
        return snap.as_of, False
    return midnight(day_of(snap.as_of)), True


def hours_by_day(series, days, end):
    """{day: {"heat": h, "cool": h, "fan": h}}; None for a day that the history, which goes up to `end`, does not cover or on
    which the device was silent for long, because "0 hours" would be a statement, and for a day on which it was on without
    saying whether it ran."""
    out = {}
    for day in days:
        start, stop = midnight(day), min(midnight(day + timedelta(days=1)), end)
        if not series or end <= start:
            out[day] = None
            continue
        hours, heard = {"heat": 0.0, "cool": 0.0, "fan": 0.0}, 0.0
        for (t, word), following in zip(series, [p[0] for p in series[1:]] + [end]):
            share = max(0.0, min(following, stop) - max(t, start)) / 3600
            if word == "on" and share:
                hours = None
                break
            if word is not None:
                heard += share
            if word in hours:
                hours[word] += share
        out[day] = hours if heard >= HEARD * (stop - start) / 3600 else None
    return out


def climate_cost(item, hours):
    """Dollars for the hours of one day; None when nobody can know: no record of the day, or heating or cooling without a
    price. Fan hours without a price count as free."""
    prices = item.get("cost_per_hour", {})
    if hours is None or any(hours[word] >= SHORT_H and word not in prices for word in ("heat", "cool")):
        return None
    return sum(hours[word] * price for word, price in prices.items())


def climate_total(units, hours, days):
    """([dollars of each day], units left out), over the units whose cost is known on all of `days`; (None, ...) if no
    unit with a price is among them, because $0.00 would be a statement."""
    costs = [(unit, [climate_cost(unit, by_day[day]) for day in days]) for unit, by_day in zip(units, hours)]
    counted = [each for unit, each in costs if unit.get("cost_per_hour") and None not in each]
    return [sum(each) for each in zip(*counted)] or None, [unit["name"] for unit, each in costs if None in each]


# ---------- utilities ----------
OLD_DAYS = 4                        # a meter whose newest day is older than this is marked, and not in the estimate
WEEK = 7
BILL_DAYS = 30

# week, month: (average, the number of days it covers); per_day, fixed (a month): dollars; per_day is None without a whole
# week of present data
Meter = namedtuple("Meter", "name unit decimals step newest old week month per_day fixed costs")


def mean(values, days, end):
    """(average of the last `days` days up to `end`, how many of them have a value). A missing day is left out, not counted
    as zero, and the page must say how few days are left."""
    found = [values[d] for d in (end - timedelta(days=k) for k in range(days)) if d in values]
    return (sum(found) / len(found) if found else None), len(found)


def utilities(snap, cfg):
    """(the seven days, [Meter]). All meters share the days, up to the newest day that every current meter has. If that is
    today, it has a bar, but it is not over yet and the averages end with yesterday."""
    today = day_of(snap.now)
    items = [(m, snap.usage.get(m["name"], {})) for m in cfg["utilities"]["meters"]]
    newest = [max(values) for _, values in items if values]
    current = [d for d in newest if (today - d).days <= OLD_DAYS]
    end = min(current) if current else max(newest) if newest else today - timedelta(days=1)
    days = [end - timedelta(days=k) for k in range(WEEK - 1, -1, -1)]
    meters = []
    for m, values in items:
        last = max(values) if values else None
        old = last is not None and (today - last).days > OLD_DAYS
        upto = min(end, last or end, today - timedelta(days=1))
        week, month = mean(values, WEEK, upto), mean(values, BILL_DAYS, upto)
        per_day = week[0] * m["price"] if week[1] == WEEK and not old else None
        costs = [None if old or d not in values else max(0.0, values[d]) * m["price"] for d in days]
        meters.append(Meter(m["name"], m["unit"], m.get("decimals", 0), m.get("whole_steps", False), last, old, week, month,
                            per_day, m.get("fixed_per_month", 0), costs))
    return days, meters
