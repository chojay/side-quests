"""Times as people read them on the panel. Everything is in the time zone of the machine that draws the pages."""
from datetime import datetime, time, timedelta

DAY_S = 86400


def parse_time(value):
    """Epoch seconds of an ISO 8601 time, or None. A time without an offset is taken as local."""
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()
    except (AttributeError, TypeError, ValueError):
        return None


def local(t):
    return datetime.fromtimestamp(t)


def day_of(t):
    return local(t).date()


def midnight(day):
    """Epoch seconds at which a local calendar day begins."""
    return datetime.combine(day, time()).timestamp()


def at_clock(day, hhmm):
    """Epoch seconds of 'HH:MM' on a local calendar day."""
    hour, minute = (int(x) for x in hhmm.split(":"))
    return datetime.combine(day, time(hour, minute)).timestamp()


def clock(t):
    dt = local(t)
    return "%d:%02d %s" % ((dt.hour - 1) % 12 + 1, dt.minute, "am" if dt.hour < 12 else "pm")


def about(t):
    """Clock time rounded to 5 minutes, for estimates: more digits would claim more than we know."""
    dt = local(t).replace(second=0, microsecond=0)
    return clock((dt + timedelta(minutes=(-dt.minute + 2) % 5 - 2)).timestamp())


def short_date(day):
    return "%s %d" % (day.strftime("%b"), day.day)


def when(t, now):
    """'6:05 pm' today, 'Tue 6:05 pm' within the week, 'May 2' before that."""
    days = (day_of(now) - day_of(t)).days
    if days == 0:
        return clock(t)
    return local(t).strftime("%a ") + clock(t) if days < 7 else short_date(day_of(t))
