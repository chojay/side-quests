"""The five pages. Each function draws one Snapshot on a Canvas; what the data means is decided in rules.py.

Rules for every chart here:
- a bar carries its number and its unit, and an average names its period;
- a column carries weekday and date, and all rows of a page share the same days and one scale;
- black needs a person (a row, a battery that is low or silent, "Old" data) or, as HEAT, COOL and FAN, runs right now;
- a value that is missing or too old is drawn as missing or marked as old;
- "all is well" is printed only when every reading behind it exists.
"""
from datetime import timedelta

from . import rules
from .config import button_order
from .draw import BLACK, MARGIN, W, WEATHER, WHITE, Canvas
from .timefmt import clock, day_of, local, short_date, when

LEFT, RIGHT = MARGIN, W - MARGIN
TOP, BOTTOM = 72, 444               # the content area, between the header and the footer line
MIDDLE = 400


def draw(name, snap, cfg):
    """The page as a Canvas."""
    c = Canvas()
    header(c, snap, cfg)
    note = PAGES[name](c, snap, cfg)
    footer(c, name, note if snap.fresh or name == "utilities" else "No Fresh Home Data", cfg)
    return c


def failed(name, now, cfg):
    """A page that cannot be drawn says so. Without this the panel keeps an old picture and nobody can tell."""
    c = Canvas()
    c.text(LEFT, 180, "This Page Could Not Be Drawn", "title")
    c.text(LEFT, 226, "The server log says why. Tried at %s." % clock(now), "body")
    footer(c, name, "", cfg)
    return c


def header(c, snap, cfg):
    c.panel(0, 0, W - 1, 57, "header")
    dt = local(snap.now)
    date_text = dt.strftime("%a, ") + short_date(dt)
    c.text(20, 29, date_text, "title", WHITE, "lm")
    if snap.fresh:                                          # the time of the data, not of the drawing
        lead, read_text = "as of", clock(snap.read_at)
    else:
        lead, read_text = ("last read", when(snap.read_at, snap.now)) if snap.read_at else ("", "No Reading Yet")
    right = W - 28 - c.text(W - 20, 29, read_text, "title", WHITE, "rm")
    c.text(right, 31, lead, "tiny", WHITE, "rm")

    condition = snap.state(cfg["weather"])
    if condition:
        degrees = snap.attributes(cfg["weather"]).get("temperature")
        words = "%s  %s" % (WEATHER.get(condition, ("", condition.title()))[1], rules.temperature(degrees, cfg["temperature_unit"]))
        x0, x1 = 20 + c.width(date_text, "title") + 18, right - c.width(lead, "tiny") - 18
        size = "body" if c.width(words, "body") + 42 <= x1 - x0 else "small"
        x = x0 + max(0, (x1 - x0 - 42 - c.width(words, size)) / 2)
        c.weather(x + 17, 28, condition)
        c.fitted(x + 42, 29, words, x1 - x - 42, (size, "tiny"), WHITE, "lm")


def footer(c, name, note, cfg):
    order = button_order(cfg["rotation"])                   # a page outside it (at night, for a leak) has no number
    place = "%d/%d · " % (order.index(name) + 1, len(order)) if name in order else ""
    c.text(LEFT, 462, place + "Green Button: Next Page", "tiny", anchor="lm")
    c.text(RIGHT, 462, note, "tiny", anchor="rm")


# ---------- running now and to do ----------
LINES = 7


def running(c, snap, cfg):
    c.rule(MIDDLE, TOP + 2, MIDDLE, BOTTOM, 2)
    right = MIDDLE - 24
    cycles = [rules.cycle(snap, item) for item in cfg["appliances"]]
    active = [x for x in cycles if x.running]
    big, rest = active[:2], active[2:] + [x for x in cycles if not x.running]
    silent = sum(snap.state(item["status"]) is None for item in cfg["appliances"])      # an earlier end is not a report
    c.text(LEFT, TOP, "RUNNING NOW", "label")
    y = TOP + 28
    if not big:
        words = "%d of %d Silent" % (silent, len(cycles)) if silent else "Nothing Is Running"
        c.text(LEFT, y, words if snap.fresh and cycles else "--", "head")
        y += 54
    for item in big:
        c.fitted(LEFT, y, item.name, right - LEFT, ("head", "strong"))
        c.fitted(LEFT, y + 36, item.line, right - LEFT, ("body", "small"))
        y += 68
        if item.share is not None:
            c.bar(LEFT, y, right - 62, y + 14, item.share)
            c.text(right, y + 7, "%d %%" % round(100 * item.share), "small", anchor="rm")
            y += 24
        y += 14
    if rest:
        c.rule(LEFT, y, right, y)
        head = "ALSO RUNNING, OR DONE" if len(active) > 2 else "NOT RUNNING"
        if not snap.fresh:
            head = "NO READING"
        elif silent:
            head += ", OR SILENT"
        c.text(LEFT, y + 10, head, "label")
        y += 32
        step = min(44, (BOTTOM - y) / len(rest))
        for k, item in enumerate(rest):
            middle, room = y + step * (k + 0.5), right - LEFT - 16
            least = min(c.width(item.line, "tiny"), room * 0.6)                     # a long name must leave this much
            used = c.fitted(LEFT, middle, item.name, room - least, ("body", "small", "tiny"), anchor="lm")
            c.fitted(right, middle, item.line, room - used, ("body", "small", "tiny"), anchor="rm")

    left, jobs = MIDDLE + 24, rules.todo(snap, cfg)
    c.text(left, TOP, "TO DO", "label")
    shown = jobs[:LINES]
    if not jobs:
        watched = any(cfg[k] for k in ("todo", "doors", "leaks", "air", "batteries"))
        c.text(left, TOP + 28, "All Done" if snap.fresh and watched else "--", "head")
        return ""
    c.text(RIGHT, TOP, "%d of %d" % (LINES, len(jobs)) if len(jobs) > LINES else str(len(jobs)), "label", anchor="ra")
    step, y = min(56, (BOTTOM - TOP - 24) / len(shown)), TOP + 24
    total = RIGHT - left - 34
    notes = [c.fit(note, total / 2, ("small", "tiny")) for _, note in shown]         # half the line stays for the job
    room = [total - c.width(*note) for note in notes]
    size = next((f for f in ("strong", "body", "small") if all(c.width(job, f) <= w for (job, _), w in zip(shown, room))), "tiny")
    for (job, _), note, width in zip(shown, notes, room):   # one size for the whole list
        middle = y + step / 2
        c.arrow(left, middle - 9)
        c.fitted(left + 22, middle, job, width, (size,), anchor="lm")
        c.text(RIGHT, middle, *note, anchor="rm")
        y += step
        c.rule(left, y, RIGHT, y)
    return "Lines Clear by Themselves"


# ---------- doors, air and leaks ----------
def level(c, snap, cfg, x, y, entity, ink=BLACK):
    """A battery picture and its reading; a low one stands in a black box (white on a black row)."""
    value = rules.battery_value(snap, entity)
    c.battery(x, y, value, ink)
    word = rules.percent(value)
    if rules.is_low(value, cfg["low_battery"]):
        c.panel(x + 43, y - 2, x + 52 + c.width(word, "tiny"), y + 16, "low", ink)
        ink = WHITE if ink == BLACK else BLACK
    c.text(x + 48, y + 7, word, "tiny", ink, "lm")


def doors(c, snap, cfg):
    c.rule(MIDDLE, TOP + 2, MIDDLE, BOTTOM, 2)
    needs_person = _door_rows(c, snap, cfg, MIDDLE - 24)
    y = _air(c, snap, cfg, MIDDLE + 24)
    needs_person |= _leak_rows(c, snap, cfg, MIDDLE + 24, y)
    return "Black Row = Needs a Person" if needs_person else ""


def _door_rows(c, snap, cfg, right):
    rows = [rules.door(snap, item) for item in cfg["doors"]]
    if not rows:
        return False
    waiting, unknown = sum(r.needs_person for r in rows), sum(r.state == "Unknown" for r in rows)
    c.text(LEFT, TOP, "DOORS", "label")
    if snap.fresh:
        words = ["%d Need%s a Person" % (waiting, "s" if waiting == 1 else "")] if waiting else []
        words += ["%d Unknown" % unknown] if unknown else []
        c.text(right, TOP, ", ".join(words) or "No Door Needs You", "label", anchor="ra")
    y, tall = TOP + 26, min(104, (BOTTOM - TOP - 26) / max(1, len(rows)))
    for row, item, following in zip(rows, cfg["doors"], rows[1:] + [None]):
        ink = WHITE if row.needs_person else BLACK
        if row.needs_person:
            c.panel(LEFT, y, right, y + tall - 8, row.name)
        elif following and not following.needs_person:
            c.rule(LEFT, y + tall - 4, right, y + tall - 4)
        top = y + (tall - 8 - 72) / 2                       # the three lines of a row are 72 high
        if row.state in ("Locked", "Unlocked"):
            c.padlock(LEFT + 14, top + 17, row.state == "Locked", ink)
        c.fitted(LEFT + 58, top, row.name, 150, ("strong", "small"), ink)
        c.text(right - 12, top, row.state, "strong", ink, "ra")
        c.fitted(LEFT + 58, top + 29, row.detail, right - 12 - LEFT - 58, ("body", "small", "tiny"), ink)
        if item.get("battery"):
            level(c, snap, cfg, LEFT + 59, top + 57, item["battery"], ink)
        y += tall
    return waiting > 0


def _air(c, snap, cfg, left):
    air, limit = rules.air(snap, cfg), cfg["co2_limit"]
    y = TOP
    if air.rooms:
        bars = any(ppm is not None for _, ppm in air.rooms)
        c.text(left, TOP, "AIR (CO₂ IN PPM%s)" % (", BARS FROM %d" % rules.OUTDOOR_CO2 if bars else ""), "label")
        line = "Over the %s Line = Stale, Open a Window" % format(limit, ",")
        if air.stale:
            names = " and ".join(air.stale)
            if c.width(names, "tiny") > 180:
                names = "%d Rooms Are" % len(air.stale)
            line = "%s Over %s = Stale Air" % (names, format(limit, ","))
        c.fitted(left, TOP + 20, air.head, RIGHT - left, ("head", "strong"))
        if bars:
            c.fitted(left, TOP + 55, line, RIGHT - left, ("small", "tiny"))
        y = TOP + 84
    for item, ppm in air.rooms:
        c.fitted(left, y + 14, item["name"], 82, ("body", "small", "tiny"), anchor="lm")
        if ppm is None:
            c.text(left + 246, y + 14, "--", "number", anchor="rm")
        else:
            scale = 2.0 * (limit - rules.OUTDOOR_CO2)
            c.bar(left + 90, y + 6, left + 184, y + 22, (ppm - rules.OUTDOOR_CO2) / scale, limit=0.5)
            c.text(left + 246, y + 14, "%d" % ppm, "number", anchor="rm")
        if item.get("battery"):
            level(c, snap, cfg, left + 260, y + 7, item["battery"])
        y += 34
    if cfg["outdoor_aqi"]:
        c.rule(left, y, RIGHT, y)
        c.text(left, y + 17, "Outdoor Air", "body", anchor="lm")
        c.fitted(RIGHT, y + 17, air.outdoors, RIGHT - left - 130, ("strong", "body", "small"), anchor="rm")
        y += 34
    return y


def _leak_rows(c, snap, cfg, left, y):
    if not cfg["leaks"]:
        return False
    c.rule(left, y + 4, RIGHT, y + 4, 2)
    c.text(left, y + 15, "WATER LEAKS", "label")
    y += 38
    tall = min(36, (BOTTOM + 2 - y) / len(cfg["leaks"]))
    leak = False
    for item in cfg["leaks"]:
        state, middle = snap.state(item["sensor"]), y + tall / 2 - 1
        wet = state == "on"
        ink = WHITE if wet else BLACK
        if wet:
            c.panel(left - 8, y, RIGHT + 8, y + tall - 3, item["name"])
        c.fitted(left, middle, item["name"], 170, ("body", "small"), ink, "lm")
        c.text(left + 246, middle, {"on": "Leak", "off": "Dry"}.get(state, "--"), "strong" if wet else "body", ink, "rm")
        if item.get("battery"):
            level(c, snap, cfg, left + 260, middle - 7, item["battery"], ink)
        leak |= wet
        y += tall
    return leak


# ---------- batteries ----------
BAR_AND_PERCENT = 114               # what they take from the width of a line


def batteries(c, snap, cfg):
    groups = rules.battery_groups(snap, cfg)
    if not groups:
        return ""
    values = [b.value for g in groups for b in g.rows]
    low = rules.emptiest_first(b for g in groups for b in g.rows if rules.is_low(b.value, cfg["low_battery"]))
    if low:
        first = low[0]
        c.panel(LEFT, 70, RIGHT, 112, "banner")
        word = "" if first.value == "Low" else rules.percent(first.value) + " Left"         # without a percent the order says it all
        used = c.text(RIGHT - 14, 91, word, "head", WHITE, "rm")
        x = RIGHT - 14 - (used + 24 if used else 0)
        more = "%d More Batter%s Low" % (len(low) - 1, "y" if len(low) == 2 else "ies") if len(low) > 1 else ""
        used = c.text(x, 91, more, "body", WHITE, "rm")
        c.fitted(LEFT + 14, 91, first.order, x - used - 24 - LEFT - 14, ("head", "strong", "small"), WHITE, "lm")
    else:
        silent = values.count(None)
        fine = "%d of %d Offline" % (silent, len(values)) if silent else "All Batteries Are Fine"
        c.text(LEFT, 74, fine if snap.fresh else "No Readings", "head")

    numbers, lines = rules.battery_columns([len(g.rows) for g in groups])
    columns = [[groups[k] for k in column] for column in numbers]
    step = min(30, (BOTTOM - 126) / lines)
    gap = 28
    wide = (RIGHT - LEFT - gap * (len(columns) - 1)) / len(columns)
    fits = all(c.width(b.name, "small") <= wide - BAR_AND_PERCENT for g in groups for b in g.rows)
    size = "small" if step >= 22 and fits else "tiny"       # one size for the whole page
    for k, column in enumerate(columns):
        x0 = LEFT + k * (wide + gap)
        if k:
            c.rule(x0 - gap / 2, 128, x0 - gap / 2, BOTTOM)
        y = 126
        for group in column:
            c.fitted(x0, y, group.title, wide, ("tiny",))
            y += step * 0.95
            for b in group.rows:
                _battery_line(c, x0, x0 + wide, y + step / 2, b, size, min(11, step / 2 - 1), cfg["low_battery"], snap.fresh)
                y += step
            y += step * 0.25
    return "OK = Reports Only OK or Low" if "OK" in values else ""


def _battery_line(c, x0, x1, middle, b, size, half, limit, fresh):
    offline = b.value is None and fresh                     # without any data the device is not the one to blame
    word = "Offline" if offline else rules.percent(b.value)
    if offline or rules.is_low(b.value, limit):
        c.panel(x1 - c.width(word, "tiny") - 11, middle - half, x1, middle + half, word)
        c.text(x1 - 5, middle, word, "tiny", WHITE, "rm")
    else:
        c.text(x1, middle, word, size, anchor="rm")
    if isinstance(b.value, float):
        c.bar(x1 - 106, middle - 6, x1 - 60, middle + 6, b.value / 100.0)
    c.fitted(x0, middle, b.name, x1 - x0 - BAR_AND_PERCENT, (size, "tiny"), anchor="lm")


# ---------- charts by day ----------
def day_heads(c, x0, wide, days, today):
    """Weekday and date over each column. "Today" gets the line above: next to a weekday it reads as one word with it."""
    for k, day in enumerate(days):
        x = x0 + (k + 0.5) * wide
        if day == today:
            c.text(x, 66, "Today", "tiny", anchor="ma")
        c.text(x, 84, day.strftime("%a"), "label", anchor="ma")
        c.text(x, 102, "%d/%d" % (day.month, day.day), "tiny", anchor="ma")


def day_bars(c, x0, wide, base, tall, values, top, label):
    """One row of bars. values = [(solid, striped) or None]; `top` is the highest bar on the page."""
    half = min(wide - 8, 38) / 2
    for k, value in enumerate(values):
        x = x0 + (k + 0.5) * wide
        if value is None:
            c.text(x, base - 4, "--", "tiny", anchor="mb")
            continue
        solid, striped = (v / top * tall for v in value)
        if solid >= 1:
            c.d.rectangle((x - half, base - solid, x + half, base), fill=BLACK)
        if striped >= 2:
            c.hatch(x - half, base - solid - striped, x + half, base - solid)
        if solid + striped >= 1:
            c.note("mark", "day bar", (x - half, base - solid - striped, x + half, base))
        c.text(x, base - solid - striped - 4, label(sum(value)), "tiny", anchor="mb")


def hours_text(v):
    return "0 h" if v < rules.SHORT_H else "%.1f h" % v if v < 9.95 else "%.0f h" % v


def dollars(v):
    return "$%.2f" % v if v < 9.995 else "$%.0f" % v


# ---------- heating and cooling ----------
def climate(c, snap, cfg):
    units, today = cfg["climate"], day_of(snap.now)
    days = [today - timedelta(days=k) for k in range(6, -1, -1)]
    end, old = rules.climate_end(snap, cfg)
    hours = [rules.hours_by_day(snap.climate.get(u["entity"]), days, end) for u in units]
    x_now, x_today, x_bars, wide = 201, 315, 470, 45        # "10/23" is 41 wide, and two dates need a gap between them
    c.text(x_bars + 3.5 * wide, 66, "HOURS EACH DAY", "tiny", anchor="ma")
    day_heads(c, x_bars, wide, days, today)
    for x, word in ((LEFT, "HEATING, COOLING"), (x_now, "NOW"), (x_today, "TODAY")):
        c.text(x, 102, word, "label")
    c.rule(LEFT, 123, RIGHT, 123, 2)

    top = max([sum(h.values()) for by_day in hours for h in by_day.values() if h] + [1.0])
    y, tall = 124, min(96, 284 / max(1, len(units)))
    for unit, by_day in zip(units, hours):
        room = snap.attributes(unit["entity"]).get("current_temperature") if snap.state(unit["entity"]) else None
        middle = y + tall / 2
        c.fitted(LEFT, middle - 27, unit["name"], x_now - LEFT - 12, ("strong", "body", "small"))
        if room is not None:
            c.text(LEFT, middle + 6, "Now " + rules.temperature(room, cfg["temperature_unit"]), "small")
        word, target = rules.climate_now(snap, unit, cfg["temperature_unit"])
        c.tag(x_now, middle - 30, word, "strong", word in ("HEAT", "COOL", "FAN"))
        c.fitted(x_now, middle + 6, target, x_today - x_now - 8, ("small", "tiny"))
        _today(c, x_today, middle, x_bars - x_today - 2, unit, by_day[today])
        day_bars(c, x_bars, wide, y + tall - 7, tall - 32, [(h["heat"] + h["cool"], h["fan"]) if h else None for h in by_day.values()],
                 top, hours_text)
        y += tall
        c.rule(LEFT, y, RIGHT, y)

    spent, without = rules.climate_total(units, hours, (today, days[-2]))
    if old and any(h for by_day in hours for h in by_day.values()):
        c.tag(LEFT, 412, "Old: Hours to " + short_date(day_of(end) - timedelta(days=1)), "strong", True)
    elif spent:
        words = "About $%.2f So Far Today, $%.2f Yesterday" % tuple(spent)
        c.fitted(LEFT, 418, words + (", Without " + " and ".join(without) if without else ""), RIGHT - LEFT, ("strong", "small", "tiny"))
    return "Solid = Heating or Cooling, Striped = Fan Only"


def _today(c, x, middle, width, unit, hours):
    if hours is None:
        return c.text(x, middle - 27, "--", "strong")
    parts = sorted(((h, word.title()) for word, h in hours.items() if h >= rules.SHORT_H), reverse=True)
    if not parts:
        return c.text(x, middle - 27, "Not Used", "strong")
    texts = ["%s %s" % (hours_text(h), word) for h, word in parts]
    c.fitted(x, middle - 27, texts[0], width, ("strong", "body", "small"))
    more = texts[1:2]
    spent = rules.climate_cost(unit, hours)
    if spent and spent >= 0.005:
        more.append(("All " if more else "About ") + dollars(spent))                # "All": heating and cooling together
    return c.fitted(x, middle + 6, ", ".join(more), width, ("small", "tiny"))


# ---------- utilities ----------
def utilities(c, snap, cfg):
    days, meters = rules.utilities(snap, cfg)
    x_cost, x_bars = 216, 330
    wide = (RIGHT + 6 - x_bars) / 7.0
    c.text(x_bars + 3.5 * wide, 66, "COST EACH DAY", "tiny", anchor="ma")
    day_heads(c, x_bars, wide, days, day_of(snap.now))
    c.text(LEFT, 102, "UTILITIES", "label")
    c.text(x_cost, 84, "7-DAY", "label")
    c.text(x_cost, 102, "AVERAGE", "label")
    c.rule(LEFT, 123, RIGHT, 123, 2)
    top = max([cost for m in meters for cost in m.costs if cost is not None] + [1.0])
    y, tall = 124, min(82, 246 / max(1, len(meters)))
    for m in meters:
        average = lambda mean: "%d-Day Avg. %.*f %s" % (mean[1], m.decimals, mean[0], m.unit) if mean[1] else "No 7-Day Average"
        c.fitted(LEFT, y + 6, m.name, x_cost - LEFT - 12, ("strong", "body"))
        if m.newest is None:
            c.text(LEFT, y + 34, "No Data", "small")
        else:
            c.fitted(LEFT, y + 34, average(m.week), x_cost - LEFT - 10, ("small", "tiny"))
            if m.old:
                c.tag(LEFT, y + 58, "Old: to " + short_date(m.newest), "tiny", True, 20)
            elif m.month[1] > rules.WEEK:
                c.fitted(LEFT, y + 57, average(m.month), x_cost - LEFT - 10, ("tiny",))
            if m.per_day is not None:
                c.fitted(x_cost, y + 10, dollars(m.per_day), x_bars - x_cost - 10, ("title", "head", "strong"))
                c.text(x_cost, y + 50, "a Day", "small")
        day_bars(c, x_bars, wide, y + tall - 6, tall - 32, [None if v is None else (v, 0.0) for v in m.costs], top, dollars)
        y += tall
        c.rule(LEFT, y, RIGHT, y)
    _bills(c, meters)
    stepped = [m for m in meters if m.step and m.newest is not None and not m.old]
    if stepped:
        return "The %s Meter Counts Whole %s, So Its Days Jump" % (stepped[0].name, stepped[0].unit)
    if all(m.newest is None for m in meters):
        return "No Meter Data"
    return "Newest Meter Data: %s %s" % (days[-1].strftime("%a"), short_date(days[-1]))


def _bills(c, meters):
    """One bill for each meter, thirty days at the present rate. Not "this month": bills run between two meter readings."""
    counted = [m for m in meters if m.per_day is not None]
    if not counted:
        return
    missing = [m.name.upper() for m in meters if m.per_day is None]
    label = "%s, 30 DAYS AT THE LAST 7 DAYS' RATE" % ("ONE BILL", "TWO BILLS", "THREE BILLS")[len(counted) - 1]
    c.fitted(LEFT, 380, label + (", WITHOUT " + " AND ".join(missing) if missing else ""), RIGHT - LEFT, ("label", "tiny"))
    tens = [int(round(m.per_day * rules.BILL_DAYS + m.fixed, -1)) for m in counted]     # rounded first, so that they add up
    total = "$" + format(sum(tens), ",")
    x = LEFT + c.text(LEFT, 400, total, "big") + 24
    c.fitted(x, 402, ", ".join("%s $%s" % (m.name, format(t, ",")) for m, t in zip(counted, tens)), RIGHT - x, ("small", "tiny"))
    fixed = sum(m.fixed for m in counted)
    c.fitted(x, 425, "Includes $%d in Fixed Charges" % fixed if fixed else "Without Fixed Charges", RIGHT - x, ("small", "tiny"))


PAGES = {"running": running, "doors": doors, "batteries": batteries, "climate": climate, "utilities": utilities}
