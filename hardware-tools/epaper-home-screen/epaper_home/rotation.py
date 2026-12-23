"""Which page is on the panel, and how long it sleeps.

The panel keeps no state: it wakes, downloads one picture, asks how long to sleep, and sleeps. The place in the rotation
lives here, moves only on the panel's own requests, and is kept on disk, so a restarted server knows which page is up.
"""
import json
import threading
from datetime import timedelta

from .config import PAGE_NAMES, button_order
from .snapshot import write_json
from .timefmt import at_clock, day_of, local

SLEEP_RANGE_S = (60, 7200)          # the firmware accepts the same range
WAKE_SLACK_S = 30                   # the panel wakes a little early or late; do not make it wait a whole round for that
EARLY_S = 60                        # a request this long before the agreed wake time means that somebody pressed a button
ALARM_PAGE = "doors"                # the leak sensors are on this page

START = {"step": -1, "step_since": 0.0, "shown": None, "held": None, "held_until": 0.0, "wake_at": 0.0, "alarm": False}


class Rotation:
    def __init__(self, settings, path):
        self.pages, self.night, self.path = settings["pages"], settings["night"], path
        self.order = button_order(settings)
        self.hold_s = settings["button_hold_min"] * 60
        self.alarm_s = settings["alarm_refresh_min"] * 60
        self.lock = threading.Lock()
        self.state = dict(START, **self._saved())

    def _saved(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                saved = json.load(f)
            known = {k: saved[k] for k in START if k in saved}
            return known if known.get("shown") in PAGE_NAMES + (None,) and known.get("held") in self.order + [None] else {}
        except (OSError, ValueError, TypeError):
            return {}

    def _save(self):
        try:
            write_json(self.path, self.state)
        except OSError as error:                            # a full disk must not cost the panel its picture
            print("page state not saved: %r" % error, flush=True)

    def is_night(self, now):
        start, end, hour = self.night["from"], self.night["to"], local(now).hour
        return start <= hour < end if start <= end else hour >= start or hour < end

    def _night_end(self, now):
        """The next time the clock reads night["to"], also on the two days a year that do not have 24 hours."""
        times = (at_clock(day_of(now) + timedelta(days=k), "%d:00" % self.night["to"]) for k in (0, 1))
        return next(t for t in times if t > now)

    def device_page(self, now, next_page=False, alarm=False):
        """The page for a request of the panel itself. `next_page`: it was woken by the green button."""
        with self.lock:
            s = self.state
            woken_early, new_alarm = s["wake_at"] - now > EARLY_S, alarm and not s["alarm"]
            if s["held_until"] and now >= s["held_until"] or new_alarm:
                s.update(held=None, held_until=0.0, step_since=0.0)         # the hold is over: on with the rotation
            s["alarm"] = alarm
            if next_page and not new_alarm:                                 # a leak that nobody has seen yet comes first
                after = self.order.index(s["shown"]) + 1 if s["shown"] in self.order else 0
                s.update(held=self.order[after % len(self.order)], held_until=now + self.hold_s)
            if s["held"]:
                page = s["held"]
            elif alarm:
                page = ALARM_PAGE
            elif self.is_night(now):
                page = self.night["page"]
                s.update(step=-1, step_since=0.0)                           # the morning begins with the first page
            else:
                page = self._turn(now, woken_early)
            s["shown"] = page
            self._save()
            return page

    def _turn(self, now, woken_early):
        s = self.state
        minutes = self.pages[s["step"] % len(self.pages)][1]
        if woken_early and s["step_since"]:
            s["step_since"] = now                           # the refresh button: the same page, for its full time again
        elif now >= s["step_since"] + minutes * 60 - WAKE_SLACK_S:
            s.update(step=(s["step"] + 1) % len(self.pages), step_since=now)
        return self.pages[s["step"] % len(self.pages)][0]

    def sleep_s(self, now, alarm=False):
        """Seconds the panel should sleep after the picture it just got."""
        with self.lock:
            s = self.state
            turn_s = self.pages[s["step"] % len(self.pages)][1] * 60
            if alarm:
                seconds = self.alarm_s
            elif s["held"]:
                seconds = min(s["held_until"] - now + 1, turn_s)            # a held page still gets fresh data
            elif self.is_night(now):
                seconds = min(self.night["sleep_min"] * 60, self._night_end(now) - now + 5)
            else:
                seconds = s["step_since"] + turn_s - now
            seconds = int(min(max(seconds, SLEEP_RANGE_S[0]), SLEEP_RANGE_S[1]))
            s["wake_at"] = now + seconds
            self._save()
            return seconds
