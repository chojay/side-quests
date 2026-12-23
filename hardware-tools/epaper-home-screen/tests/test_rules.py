"""The decisions behind the pages: cycles, doors, batteries, the list, heating hours and meters."""
import unittest
from datetime import date, timedelta

from demo import MIN, NOW, TODAY, at, iso
from epaper_home import config, rules
from epaper_home.snapshot import Snapshot


def snapshot(values=None, history=None, attributes=None, changed=NOW - 600, **more):
    states = {e: {"state": str(v), "attributes": (attributes or {}).get(e, {}), "last_changed": iso(changed)}
              for e, v in (values or {}).items()}
    return Snapshot(NOW, states, history, **more)


class Cycles(unittest.TestCase):
    ITEM = {"name": "Oven", "status": "s", "running_states": ["heating", "holding"], "paused_states": ["paused"],
            "total_min": "total", "ends_at": "end"}

    def cycle(self, started_min, total, reported_min=None, status="heating", history=None):
        start = NOW - started_min * MIN
        values = {"s": status, "total": total}
        if reported_min is not None:
            values["end"] = iso(NOW + reported_min * MIN)
        return rules.cycle(snapshot(values, {"s": history or [(at(-2, 0), "off"), (start, "heating")]}), self.ITEM)

    def test_reported_end_that_lost_its_hours_is_not_used(self):
        self.assertEqual(self.cycle(20, 200, reported_min=60).line, "Done About 9:25 pm")

    def test_reported_end_that_agrees_is_used(self):
        self.assertEqual(self.cycle(20, 200, reported_min=195).line, "Done About 9:40 pm")

    def test_reported_end_alone_is_used_when_the_length_is_unknown(self):
        self.assertEqual(self.cycle(20, "unknown", reported_min=61).line, "Done About 7:25 pm")

    def test_reported_end_without_a_known_start_is_not_used(self):
        """An hour short, as above. A long silence hides the start, so nothing can tell; a history that begins "on" is no better."""
        started = [(at(-2, 0), "off"), (at(0, 17, 35), "heating")]
        silent = started + [(at(0, 17, 45), "unavailable"), (at(0, 18, 17), "heating")]
        off_is_silent = [(at(-2, 0), "off"), (at(-1, 9), "unavailable"), (at(0, 17, 35), "heating")]
        self.assertEqual(self.cycle(0, 165, reported_min=56, history=started).line, "Done About 8:20 pm")
        for past in (silent, off_is_silent, started[1:]):
            self.assertEqual(self.cycle(0, 165, reported_min=56, history=past)[2:], ("Running", None))
        self.assertEqual(self.cycle(0, "unknown", reported_min=56, history=off_is_silent)[2:], ("Done About 7:20 pm", None))

    def test_overdue_cycle_gives_no_end(self):
        self.assertEqual(self.cycle(200, 120).line, "Since 3:04 pm")

    def test_a_new_phase_is_not_a_new_start(self):
        past = [(at(-2, 0), "off"), (NOW - 60 * MIN, "heating"), (NOW - 5 * MIN, "holding")]
        found = self.cycle(0, 120, status="holding", history=past)
        self.assertEqual((found.line, found.share), ("Done About 7:25 pm", 0.5))

    def test_paused(self):
        past = [(at(-2, 0), "off"), (NOW - 60 * MIN, "heating"), (NOW - 5 * MIN, "paused")]
        self.assertEqual(self.cycle(0, 120, status="paused", history=past).line, "Paused")

    def test_not_running(self):
        past = [(at(-2, 0), "off"), (at(-1, 9), "heating"), (at(-1, 10, 15), "off")]
        self.assertEqual(self.cycle(0, 0, status="off", history=past)[1:3], (False, "Done Tue 10:15 am"))
        self.assertEqual(self.cycle(0, 0, status="unavailable", history=past).line, "Silent, Done Tue 10:15 am")
        self.assertEqual(self.cycle(0, 0, status="unavailable", history=past[:1]).line, "--")
        self.assertEqual(rules.cycle(snapshot(history={"s": past}), self.ITEM).line, "--", "Home Assistant itself is silent")

    def test_silent_in_the_middle_of_a_cycle(self):
        past = [(at(-2, 0), "off"), (at(-1, 9), "heating"), (at(-1, 10), "off"), (at(0, 17), "heating")]
        self.assertEqual(self.cycle(0, 0, status="unavailable", history=past)[1:3], (False, "No Report"))

    def test_a_long_silence_hides_the_start_and_the_end(self):
        """Silent from Monday to today, 5 pm. A restart of a minute hides nothing."""
        past = [(at(-3, 0), "off"), (at(-2, 9), "heating"), (at(-2, 11), "unavailable")]
        self.assertEqual(self.cycle(0, 120, status="off", history=past + [(at(0, 17), "off")]).line, "Off")
        self.assertEqual(self.cycle(0, 120, history=past + [(at(0, 17), "heating")])[2:], ("Running", None))
        began_unheard = [(at(-2, 0), "off"), (at(0, 15), "unavailable"), (at(0, 17), "heating")]
        self.assertEqual(self.cycle(0, 120, history=began_unheard)[2:], ("Running", None))
        restart = [(at(-2, 0), "off"), (at(0, 17), "heating"), (at(0, 17, 30), "unavailable"), (at(0, 17, 31), "heating")]
        self.assertEqual(self.cycle(0, 120, history=restart).line, "Done About 7:00 pm")
        self.assertEqual(self.cycle(0, 120, status="off", history=restart + [(at(0, 18), "off")]).line, "Done 6:00 pm")

    def test_a_start_that_the_history_did_not_see(self):
        """No history read for five hours, and the state changed ten minutes ago: this is not the run that began at noon."""
        snap = snapshot({"s": "heating", "total": 120}, {"s": [(at(-2, 0), "off"), (at(0, 12), "heating")]}, history_at=at(0, 13))
        self.assertEqual(rules.cycle(snap, self.ITEM).line, "Running")

    def test_a_silence_that_ends_after_the_last_history_read(self):
        """Silent since 2:30 pm in a history read five minutes ago, heard again three minutes ago: silent for hours, not for two minutes."""
        past = [(at(-2, 0), "off"), (at(0, 14), "heating"), (at(0, 14, 30), "unavailable")]
        for state, line in (("heating", "Running"), ("off", "Off")):
            snap = snapshot({"s": state, "total": 300}, {"s": past}, changed=NOW - 3 * MIN, history_at=NOW - 5 * MIN)
            self.assertEqual(rules.cycle(snap, self.ITEM)[2:], (line, None))


class Doors(unittest.TestCase):
    def spells(self, minutes, count=9):
        out = [(at(-8, 0), "locked")]
        for k in range(count):
            out += [(at(-7, 0) + k * 5 * 3600, "unlocked"), (at(-7, 0) + k * 5 * 3600 + minutes * MIN, "locked")]
        return out

    def door(self, state, ago_min, past=(), **item):
        history = {"lock.d": list(past or [(at(-8, 0), "locked")]) + [(NOW - ago_min * MIN, state)]}
        return rules.door(snapshot({"lock.d": state}, history), dict({"name": "Archive", "lock": "lock.d"}, **item))[1:]

    def test_auto_lock_is_learned_from_the_past(self):
        self.assertEqual(rules.learned_auto_lock(self.spells(12)), 12)
        self.assertIsNone(rules.learned_auto_lock(self.spells(12, count=5)), "five spells may be chance")
        self.assertIsNone(rules.learned_auto_lock([]))

    def test_a_daily_schedule_is_not_a_long_timer(self):
        self.assertIsNone(rules.learned_auto_lock(self.spells(4 * 60, count=8)))

    def test_locking_and_unlocking_are_only_on_the_way(self):
        past = []
        for t, state in self.spells(12):
            past += [(t - 2, state[:-2] + "ing"), (t, state)]
        self.assertEqual(rules.learned_auto_lock(past), 12)
        self.assertEqual(self.door("unlocked", 9, past), ("Unlocked", "Locks Itself About 6:27 pm", False))
        self.assertEqual(self.door("unlocking", 0, past), ("Unlocking", "", False))

    def test_inside_and_after_the_learned_time(self):
        self.assertEqual(self.door("unlocked", 9, self.spells(12)), ("Unlocked", "Locks Itself About 6:27 pm", False))
        self.assertEqual(self.door("unlocked", 20, self.spells(12)), ("Unlocked", "Auto-Lock Is Late, Check", True))
        self.assertEqual(self.door("locked", 20, self.spells(12)), ("Locked", "Auto-Lock After 12 Min", False))

    def test_no_timer_means_a_person(self):
        self.assertEqual(self.door("unlocked", 104), ("Unlocked", "Since 4:40 pm, Lock by Hand", True))
        self.assertEqual(self.door("locked", 104, auto_lock_min=None), ("Locked", "No Auto-Lock", False))

    def test_not_learned_is_not_no_auto_lock(self):
        for past in ((), self.spells(12, count=3)):
            self.assertEqual(self.door("locked", 104, past), ("Locked", "No Auto-Lock Seen", False))

    def test_a_long_silence_is_not_a_late_lock(self):
        """Unlocked on Monday, silent for two days, back as unlocked four minutes ago: it may have locked in between."""
        past = [(at(-3, 0), "locked"), (at(-2, 9), "unlocked"), (at(-2, 10), "unavailable")]
        self.assertEqual(self.door("unlocked", 4, past, auto_lock_min=12), ("Unlocked", "Locks Itself About 6:32 pm", False))
        self.assertEqual(self.door("unlocked", 104, past, auto_lock_min=12), ("Unlocked", "Auto-Lock Is Late, Check", True))
        self.assertEqual(self.door("unlocked", 4, past, auto_lock_min=None), ("Unlocked", "Lock by Hand", True), "nobody knows since when")

    def test_a_lock_heard_again_after_the_last_history_read(self):
        past = [(at(-3, 0), "locked"), (at(-2, 9), "unlocked"), (at(-2, 10), "unavailable")]
        snap = snapshot({"lock.d": "unlocked"}, {"lock.d": past}, changed=NOW - 3 * MIN, history_at=NOW - 5 * MIN)
        self.assertEqual(rules.door(snap, {"name": "Archive", "lock": "lock.d", "auto_lock_min": None}).detail, "Lock by Hand")

    def test_a_restart_after_the_last_history_read(self):
        """Unlocked since 9 am. The history read fails, and a restart moves last_changed: the restart is not the start."""
        states, past = {"lock.d": "unlocked"}, {"lock.d": [(at(-3, 0), "locked"), (at(0, 9), "unlocked")]}
        for read_ago, detail in ((15, "Lock by Hand"), (0, "Since 9:00 am, Lock by Hand")):
            snap = snapshot(states, past, history_at=NOW - read_ago * MIN)
            self.assertEqual(rules.door(snap, {"name": "Archive", "lock": "lock.d", "auto_lock_min": None}).detail, detail)

    def test_daily_lock(self):
        self.assertEqual(self.door("unlocked", 300, locks_daily_at="23:30"), ("Unlocked", "Locks Itself at 11:30 pm", False))
        self.assertEqual(self.door("locked", 300, locks_daily_at="13:30"), ("Locked", "Daily Auto-Lock at 1:30 pm", False))
        self.assertEqual(self.door("unlocked", 300, locks_daily_at="16:30"), ("Unlocked", "Missed Its 4:30 pm Lock", True))
        self.assertEqual(self.door("unlocked", 30, locks_daily_at="16:30"), ("Unlocked", "Since 5:54 pm, Lock by Hand", True))

    def test_unknown_and_jammed(self):
        self.assertEqual(self.door("unavailable", 0), ("Unknown", "No Fresh Report", False))
        self.assertEqual(self.door("jammed", 0), ("Jammed", "Check the Door", True))
        self.assertEqual(self.door("open", 0), ("Open", "Check the Door", True))


class Lists(unittest.TestCase):
    CFG = config.prepare({
        "doors": [{"name": "Archive", "lock": "lock.d", "battery": "sensor.d"}],
        "batteries": [{"title": "ROOMS", "kind": "Sensor", "hub": "Radio Hub", "items": {n: "sensor." + n for n in "ABCDE"}},
                      {"title": "BLINDS", "kind": "Blind", "rechargeable": True, "items": {"Den": "sensor.den"}},
                      {"title": "REMOTES", "kind": "Remote", "items": {"Lamp": "binary_sensor.lamp"}}],
        "todo": [{"job": "Refill Salt", "entity": "sensor.salt", "below": 10}, {"job": "Empty Tank", "entity": "binary_sensor.tank", "note": "Full"}]})
    FINE = dict({"sensor." + n: 80 for n in "ABCDE"}, **{"lock.d": "locked", "sensor.d": 80, "sensor.den": 80,
                "binary_sensor.lamp": "off", "sensor.salt": 60, "binary_sensor.tank": "off"})

    def todo(self, unit="%", **changes):
        values = dict(self.FINE, **{k.replace("__", "."): v for k, v in changes.items()})
        return rules.todo(snapshot(values, attributes={"sensor.salt": {"unit_of_measurement": unit}}), self.CFG)

    def test_nothing_to_do(self):
        self.assertEqual(self.todo(), [])
        self.assertEqual(rules.todo(snapshot(), self.CFG), [], "no data is not a list of broken sensors")

    def test_emptiest_first_then_supplies(self):
        self.assertEqual(self.todo(sensor__d=14, sensor__den=9, binary_sensor__lamp="on", sensor__salt=10, binary_sensor__tank="on"),
                         [("Lamp Remote", "Battery Low"), ("Charge Den Blind", "9 % Left"), ("Archive Lock", "Battery 14 %"),
                          ("Refill Salt", "10 % Left"), ("Empty Tank", "Full")])

    def test_water_and_doors_come_first(self):
        cfg = dict(self.CFG, leaks=[{"name": "Boiler", "sensor": "binary_sensor.boiler"}])
        found = rules.todo(snapshot(dict(self.FINE, **{"binary_sensor.boiler": "on", "lock.d": "jammed", "sensor.den": 3})), cfg)
        self.assertEqual(found, [("Check the Boiler", "Leak"), ("Check the Archive", "Jammed"), ("Charge Den Blind", "3 % Left")])

    def test_a_number_keeps_the_unit_of_its_sensor(self):
        self.assertEqual(self.todo(unit="d", sensor__salt=9), [("Refill Salt", "9 d Left")])

    def test_a_silent_sensor_is_a_line_not_an_all_clear(self):
        self.assertEqual(self.todo(sensor__salt="unavailable"), [("Refill Salt?", "No Reading")])
        self.assertEqual(self.todo(sensor__salt="n/a"), [("Refill Salt?", "No Reading")])
        self.assertEqual(self.todo(lock__d="unavailable"), [("Check Archive Lock", "Offline")])
        self.assertEqual(self.todo(lock__d="unavailable", sensor__d="unavailable"), [("Check Archive Lock", "Offline")])

    def test_many_silent_sensors_are_one_job(self):
        two = self.todo(sensor__A="unavailable", sensor__B="unavailable")
        self.assertEqual(two, [("Check A Sensor", "Offline"), ("Check B Sensor", "Offline")])
        four = self.todo(**{"sensor__" + n: "unavailable" for n in "ABCD"})
        self.assertEqual(four, [("Check the Radio Hub", "4 Offline")])


class Air(unittest.TestCase):
    def test_no_open_window_without_a_word_about_the_outdoor_air(self):
        cfg = config.prepare({"air": [{"name": "Den", "co2": "co2"}], "outdoor_aqi": "aqi"})
        for aqi, head in ((40, "Open a Window"), (160, "Stale, but Bad Air Outside"), ("unavailable", "Stale, Outdoor Air Unknown")):
            self.assertEqual(rules.air(snapshot({"co2": 1500, "aqi": aqi}), cfg).head, head)
        self.assertEqual(rules.air(snapshot({"co2": 1500}), dict(cfg, outdoor_aqi=None)).head, "Open a Window")


class Climate(unittest.TestCase):
    def now(self, state, **attributes):
        return rules.climate_now(snapshot({"c": state}, attributes={"c": attributes}), {"entity": "c"}, "°C")

    def test_waiting_is_not_heating(self):
        self.assertEqual(self.now("heat", hvac_action="heating", temperature=20.5), ("HEAT", "To 20.5 °C"))
        self.assertEqual(self.now("heat", hvac_action="idle", temperature=20.5), ("IDLE", "To 20.5 °C"))
        self.assertEqual(self.now("heat", temperature=20.5), ("ON", "To 20.5 °C"))
        self.assertEqual(self.now("heat", hvac_action="boosting", temperature=20.5), ("ON", "To 20.5 °C"), "a word not known here")
        self.assertEqual(self.now("off", hvac_action="off"), ("OFF", ""))
        self.assertEqual(self.now("unavailable"), ("--", "No Report"))

    def test_two_setpoints(self):
        both = {"temperature": None, "target_temp_low": 18.0, "target_temp_high": 26.0}
        self.assertEqual(self.now("heat_cool", hvac_action="cooling", **both), ("COOL", "To 26.0 °C"))
        self.assertEqual(self.now("heat_cool", hvac_action="idle", **both), ("IDLE", "18.0 to 26.0 °C"))

    def test_hours_are_split_at_midnight_and_short_gaps_count_nothing(self):
        series = [(at(-1, 0), "idle"), (at(-1, 23), "heat"), (at(0, 1, 30), None), (at(0, 1, 40), "idle"), (at(0, 17, 24), "cool")]
        days = [TODAY - timedelta(days=k) for k in (2, 1, 0)]
        found = rules.hours_by_day(series, days, NOW)
        self.assertIsNone(found[days[0]])
        self.assertEqual(found[days[1]], {"heat": 1.0, "cool": 0.0, "fan": 0.0})
        self.assertEqual(found[days[2]], {"heat": 1.5, "cool": 1.0, "fan": 0.0})
        self.assertIsNone(rules.hours_by_day(series, days, at(-1, 23, 30))[TODAY], "the last read was yesterday")

    def test_a_silent_device_has_no_hours(self):
        """Unavailable all the time, half a day or an hour, or not in the history before the evening: "--", not zero hours."""
        yesterday = TODAY - timedelta(days=1)
        for series in ([(at(-9, 0), None)], [(at(-1, 0), "idle"), (at(-1, 6), None), (at(-1, 18), "heat")],
                       [(at(-1, 0), "heat"), (at(-1, 6), None), (at(-1, 7), "idle")], [(at(-1, 20), "idle")]):
            self.assertIsNone(rules.hours_by_day(series, [yesterday], NOW)[yesterday])
        self.assertEqual(rules.hours_by_day([(at(-9, 0), None)], [yesterday, TODAY], NOW), {yesterday: None, TODAY: None})

    def test_on_without_an_action_is_not_zero_hours(self):
        yesterday = TODAY - timedelta(days=1)
        found = rules.hours_by_day([(at(-1, 0), "idle"), (at(0, 9), "on")], [yesterday, TODAY], NOW)
        self.assertEqual((found[yesterday]["cool"], found[TODAY]), (0.0, None))

    def test_hours_without_a_price_are_not_free(self):
        hours = {"heat": 2.0, "cool": 0.0, "fan": 1.0}
        for prices, cost in (({"heat": 0.5}, 1.0), ({"heat": 0.5, "fan": 0.1}, 1.1), ({"cool": 0.5}, None), ({}, None)):
            self.assertEqual(rules.climate_cost({"cost_per_hour": prices}, hours), cost)
        self.assertIsNone(rules.climate_cost({"cost_per_hour": {"heat": 0.5}}, None), "no record of the day")

    def test_a_total_needs_at_least_one_known_cost(self):
        priced, plain = {"name": "A", "cost_per_hour": {"heat": 0.5}}, {"name": "B"}
        ran, waited = {"heat": 2.0, "cool": 0.0, "fan": 0.0}, {"heat": 0.0, "cool": 0.0, "fan": 0.0}
        self.assertEqual(rules.climate_total([priced, plain], [{1: ran}, {1: ran}], [1]), ([1.0], ["B"]))
        self.assertEqual(rules.climate_total([priced, plain], [{1: None}, {1: waited}], [1]), (None, ["A"]))


class Meters(unittest.TestCase):
    CFG = config.prepare({"utilities": {"meters": [{"name": n, "unit": "u", "csv": "x", "price": 0.5} for n in ("A", "B")]}})

    def meters(self, a, b):
        return rules.utilities(snapshot(usage={"A": a, "B": b}), self.CFG)

    @staticmethod
    def daily(last_back, value=4.0, count=40):
        return {TODAY - timedelta(days=last_back + k): value for k in range(count)}

    def test_all_rows_share_the_days_up_to_the_newest_common_one(self):
        days, (a, b) = self.meters(self.daily(1), self.daily(3))
        self.assertEqual((days[0], days[-1]), (date(2030, 5, 6), date(2030, 5, 12)))
        self.assertEqual((a.per_day, a.costs, b.costs), (2.0, [2.0] * 7, [2.0] * 7))

    def test_a_dead_feed_does_not_hold_back_the_others(self):
        days, (a, b) = self.meters(self.daily(1), self.daily(20))
        self.assertEqual(days[-1], TODAY - timedelta(days=1))
        self.assertEqual((a.old, b.old, b.per_day, b.costs), (False, True, None, [None] * 7))

    def test_a_missing_day_is_not_a_zero(self):
        values = self.daily(1)
        del values[TODAY - timedelta(days=3)]
        _, (a, _) = self.meters(values, {})
        self.assertEqual((a.week, a.costs.count(None), a.per_day), ((4.0, 6), 1, None))

    def test_one_reading_is_not_a_week(self):
        """The file is seven weeks old, but only its first day and yesterday have a value."""
        _, (a, _) = self.meters({TODAY - timedelta(days=49): 4.0, TODAY - timedelta(days=1): 30.0}, self.daily(1))
        self.assertEqual((a.week, a.month, a.per_day), ((30.0, 1), (30.0, 1), None))

    def test_today_is_not_over_and_not_in_the_average(self):
        days, (a, _) = self.meters({**self.daily(1), TODAY: 0.2}, {})
        self.assertEqual((days[-1], a.costs[-1]), (TODAY, 0.1))
        self.assertEqual((a.week, a.month, a.per_day), ((4.0, 7), (4.0, 30), 2.0))

    def test_a_short_file_gives_no_weekly_rate(self):
        _, (a, b) = self.meters(self.daily(1, count=3), self.daily(1, count=10))
        self.assertEqual((a.week, a.per_day), ((4.0, 3), None))
        self.assertEqual((b.week, b.month, b.per_day), ((4.0, 7), (4.0, 10), 2.0))


if __name__ == "__main__":
    unittest.main()
