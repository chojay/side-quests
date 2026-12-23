"""Every page of every situation is drawn, and no text or bar may touch another one."""
import copy
import io
import unittest
from datetime import datetime, timedelta

from PIL import Image

import demo
from epaper_home import config, pages, rules
from epaper_home.draw import H, W, Canvas
from epaper_home.server import png
from epaper_home.snapshot import Snapshot
from epaper_home.timefmt import day_of

from tests.layout import faults

EXAMPLE = config.load(demo.HERE + "/config.example.json")


def everything_wrong(cfg, percent=3, **words):
    """Every entity at its worst at the same moment: more trouble than any one day has."""
    values = {e: words.get("other", percent) for e in config.state_entities(cfg)}
    for item in cfg["appliances"]:
        values.update({item["status"]: item["running_states"][0], item.get("progress"): 100, item.get("place"): "Upstairs Reading Room"})
    for item in cfg["doors"]:
        values[item["lock"]] = words.get("lock", "unlocked")
    for item in cfg["leaks"]:
        values[item["sensor"]] = "on"
    for item in cfg["air"]:
        values[item["co2"]] = 4999
    for group in cfg["batteries"]:
        values.update({e: "on" for e in group["items"].values() if e.startswith("binary_sensor.")})
    values.update({item["entity"]: item.get("is", percent) for item in cfg["todo"]})
    values.update({item["entity"]: "cool" for item in cfg["climate"]})
    values.update({cfg["weather"]: "lightning-rainy", cfg["outdoor_aqi"]: 431})
    attributes = {item["entity"]: {"hvac_action": "cooling", "current_temperature": -88.8, "target_temp_low": -88.8,
                                   "target_temp_high": -88.8} for item in cfg["climate"]}
    attributes[cfg["weather"]] = {"temperature": -88.8}
    good = demo.normal_day()
    locks = {item["lock"]: [(demo.at(-9, 0), "locked"), (demo.at(-6, 23, 58), "unlocked")] for item in cfg["doors"]}
    running = {item["entity"]: [(demo.at(-8, 0), "cool"), (demo.at(-3, 12), "fan")] for item in cfg["climate"]}
    return Snapshot(demo.NOW, demo.states(values, attributes), dict(good.history, **locks), running,
                    {m["name"]: {d: 9876.5 for d in good.usage["Water"]} for m in cfg["utilities"]["meters"]})


def bigger(doors, air, leaks, appliances=5, batteries=2):
    """The example household with other numbers of everything, long names and long notes."""
    cfg = copy.deepcopy(EXAMPLE)
    cfg["doors"] = [dict(EXAMPLE["doors"][k % 3], name="Upstairs Reading Room %d" % k) for k in range(doors)]
    cfg["air"] = [dict(EXAMPLE["air"][k % 2], name="Conservatory %d" % k) for k in range(air)]
    cfg["leaks"] = [dict(EXAMPLE["leaks"][k % 4], name="Upstairs Washing Machine %d" % k) for k in range(leaks)]
    cfg["climate"] = [dict(EXAMPLE["climate"][k % 3], name="Upstairs Reading Room %d" % k) for k in range(doors)]
    cfg["appliances"] = [dict(EXAMPLE["appliances"][k % 5], name="Laundry Room Washing Machine Number %d" % k) for k in range(appliances)]
    cfg["todo"] = [dict(item, note="Needs About Two Liters of Rain Water From the Barrel") for item in EXAMPLE["todo"]]
    cfg["batteries"] = [{"title": "GROUP %d" % g, "kind": "Sensor", "items": {"Conservatory %d" % k: "sensor.b_%d_%d" % (g, k) for k in range(4)}}
                        for g in range(batteries)]
    return config.prepare(cfg)


def silent(gone, snap=None):
    """`snap`, or a snapshot of nothing else, in which the entities of `gone` do not answer."""
    states = demo.states({e: "unavailable" for e in gone}, {})
    return Snapshot(demo.NOW, dict(snap.states, **states) if snap else states, snap.history if snap else {}, snap.climate if snap else {})


def quiet_day():
    """The normal day without its three jobs."""
    good = demo.normal_day()
    better = {"sensor.loft_blind_battery": 60, "sensor.water_softener_salt": 70, "sensor.fig_tree_soil_moisture": 55}
    return Snapshot(demo.NOW, dict(good.states, **demo.states(better, {})), good.history, good.climate, good.usage)


def ordinary_day(cfg):
    """A normal day for another household: its entities that the demo does not know have ordinary values."""
    good = demo.normal_day()
    more = {e: 88 for e in config.state_entities(cfg) if e not in good.states}
    return Snapshot(demo.NOW, dict(demo.states(more, {}), **good.states), good.history, good.climate, good.usage)


def labels(name, snap, cfg=EXAMPLE):
    return {b.label for b in pages.draw(name, snap, cfg).boxes}


class Layout(unittest.TestCase):
    def check(self, snap, cfg, situation):
        for name in config.PAGE_NAMES:
            with self.subTest(page=name, situation=situation):
                self.assertEqual(faults(pages.draw(name, snap, cfg)), [])

    def test_demo_sets(self):
        for name, make in demo.SETS:
            self.check(make(), EXAMPLE, name)
            for page in config.PAGE_NAMES:
                self.assertEqual([w for w in labels(page, make()) if w.endswith("...")], [], "a cut text on a page of the README")

    def test_everything_unavailable(self):
        self.check(silent(config.state_entities(EXAMPLE)), EXAMPLE, "unavailable")
        cfg = bigger(4, 3, 4, 7)
        self.check(silent(config.state_entities(cfg)), cfg, "unavailable, bigger")

    def test_everything_wrong(self):
        self.check(everything_wrong(EXAMPLE), EXAMPLE, "wrong")
        self.check(everything_wrong(EXAMPLE, lock="jammed"), EXAMPLE, "jammed")

    def test_every_weekday_and_two_digit_dates(self):
        """The heads over the columns change every day, and the demo's clock always stands on the same Wednesday."""
        good = demo.normal_day()
        for k in range(7):
            now = datetime(2030, 12, 21 + k, 18, 24).timestamp()
            usage = {name: {day_of(now): 4.0} for name in good.usage}               # a meter that has today's value already
            snap = Snapshot(now, good.states, climate=good.climate, usage=usage)
            self.check(snap, EXAMPLE, "Dec %d" % (21 + k))
            for name in ("climate", "utilities"):
                self.assertLessEqual({"Today", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"}, labels(name, snap))

    def test_other_households(self):
        most = tuple(config.ROOM_FOR[k] for k in ("doors", "air", "leaks", "appliances"))
        for sizes in ((0, 0, 0), (1, 1, 1), (2, 3, 3), (4, 2, 4, 6, 6), most + (6,)):
            cfg = bigger(*sizes)
            self.check(everything_wrong(cfg), cfg, "sizes %s" % (sizes,))
            self.check(ordinary_day(cfg), cfg, "sizes %s, a normal day" % (sizes,))
            self.check(demo.no_data(), cfg, "sizes %s, no data" % (sizes,))

    def test_as_many_batteries_as_the_config_allows(self):
        for groups, size in ((9, 4), (3, 14), (15, 2)):
            cfg = config.prepare({"batteries": [{"title": "GROUP %d" % g, "kind": "Sensor", "items": {
                "Conservatory %d" % k: "sensor.b_%d_%d" % (g, k) for k in range(size)}} for g in range(groups)]})
            for value in (3, 100, "unavailable"):
                snap = Snapshot(demo.NOW, demo.states({e: value for e in config.state_entities(cfg)}, {}))
                self.check(snap, cfg, "%d groups of %d at %s" % (groups, size, value))

    def test_empty_config(self):
        self.check(demo.no_data(), config.prepare({}), "empty config")

    def test_no_data_claims_nothing(self):
        """Without data no date, no "not running" and no "offline": each would be a statement about the home."""
        words = {b.label for name in config.PAGE_NAMES for b in pages.draw(name, demo.no_data(), EXAMPLE).boxes}
        self.assertIn("No Meter Data", words)
        self.assertIn("No Fresh Home Data", words)
        self.assertEqual(words & {"NOT RUNNING", "Offline", "Locked", "Unlocked", "Dry", "IDLE", "All Done", "All Batteries Are Fine"}, set())

    def test_an_all_clear_needs_every_reading(self):
        """One silent device in a section, or all of them, and no headline says that all is well."""
        fine = {"doors": "No Door Needs You", "batteries": "All Batteries Are Fine", "running": "All Done"}
        everything = config.state_entities(EXAMPLE)
        well = quiet_day()
        for name, words in fine.items():
            self.assertIn(words, labels(name, well))
        self.assertIn("Air Is Fine", labels("doors", well))

        for name, gone, head in (("doors", {"lock.darkroom"}, "1 Unknown"), ("doors", {"sensor.office_co2"}, "1 of 2 Rooms Reports"),
                                 ("batteries", {"sensor.attic_battery"}, "1 of 19 Offline"),
                                 ("running", {"sensor.water_softener_salt"}, "Refill Softener Salt?"),
                                 ("running", {"binary_sensor.print_room_leak"}, "Check Print Room Leak Sensor"),
                                 ("doors", everything, "3 Unknown"), ("batteries", everything, "19 of 19 Offline")):
            found = labels(name, silent(gone, well))
            self.assertIn(head, found)
            clear = "Air Is Fine" if gone == {"sensor.office_co2"} else fine[name]
            self.assertNotIn(clear, found)

    def test_silent_appliances_are_not_idle(self):
        gone = {item["status"] for item in EXAMPLE["appliances"]}
        found = labels("running", silent(gone))
        self.assertIn("5 of 5 Silent", found)
        self.assertNotIn("Nothing Is Running", found)

    def test_a_silent_appliance_with_an_earlier_end_is_not_idle_either(self):
        """The history knows the end of its last cycle. What it does now, nobody knows."""
        for cfg in (EXAMPLE, bigger(4, 3, 4, 7)):
            machines = {item["status"]: item for item in cfg["appliances"]}
            past = {s: [(demo.at(-2, 0), "off"), (demo.at(-1, 9), item["running_states"][0]), (demo.at(-1, 10, 15), "off")]
                    for s, item in machines.items()}
            idle = Snapshot(demo.NOW, dict(quiet_day().states, **demo.states({s: "off" for s in machines}, {})), past)
            found = labels("running", idle, cfg)
            self.assertLessEqual({"Nothing Is Running", "NOT RUNNING", "Done Tue 10:15 am"}, found)
            for gone in (sorted(machines)[:1], sorted(machines)):
                snap = silent(gone, idle)
                found = labels("running", snap, cfg)
                self.assertLessEqual({"NOT RUNNING, OR SILENT", "Silent, Done Tue 10:15 am"}, found)
                self.assertNotIn("Nothing Is Running", found)
                self.check(snap, cfg, "silent after a cycle")
            self.assertIn("%d of %d Silent" % ((len(cfg["appliances"]),) * 2), found)
            longest = {s: [(demo.at(-7, 9), "off"), (demo.at(-7, 10), item["running_states"][0]), (demo.at(-7, 22, 48), "off")]
                       for s, item in machines.items()}
            lines = {b.label for b in pages.draw("running", silent(machines, Snapshot(demo.NOW, idle.states, longest)), cfg).boxes}
            self.assertEqual([w for w in lines if w.startswith("Silent, ") and w.endswith("...")], [])

    def test_a_silent_heater_shows_no_hours_and_no_cost(self):
        """Home Assistant sends "unavailable" as a row of the history. It is not zero hours, "Not Used" or free."""
        good = demo.normal_day()
        snap = Snapshot(demo.NOW, good.states, climate=dict(good.climate, **{"climate.studio_heater": [(demo.at(-9, 0), None)]}))
        cfg = dict(EXAMPLE, climate=[u for u in EXAMPLE["climate"] if u["name"] == "Studio Heater"])
        self.assertFalse(labels("climate", snap, cfg) & {"0 h", "Not Used"})
        self.assertTrue([w for w in labels("climate", snap) if w.endswith(", Without Studio Heater")])

    def test_nothing_is_said_about_things_that_are_not_there(self):
        cfg = config.prepare({"weather": "weather.home"})
        snap = Snapshot(demo.NOW, demo.states({"weather.home": "sunny"}, {}))
        words = labels("doors", snap, cfg) | labels("batteries", snap, cfg) | labels("running", snap, cfg)
        self.assertEqual(words & {"No Door Needs You", "No Reading", "All Batteries Are Fine", "OK = Reports Only OK or Low",
                                  "Nothing Is Running", "All Done"}, set())

    def test_old_climate_history_is_marked_and_its_last_day_left_out(self):
        good = demo.normal_day()
        snap = Snapshot(demo.NOW, good.states, good.history, good.climate, good.usage, as_of=demo.at(0, 7))
        found = labels("climate", snap)
        self.assertIn("Old: Hours to May 14", found)
        self.assertFalse([w for w in found if "So Far Today" in w])
        end, old = rules.climate_end(snap, EXAMPLE)
        self.assertTrue(old)
        self.assertIsNone(rules.hours_by_day(snap.climate["climate.whole_house"], [demo.TODAY], end)[demo.TODAY])
        self.check(snap, EXAMPLE, "old climate history")

    def test_as_of_is_the_time_of_the_data(self):
        good = demo.normal_day()
        self.assertLessEqual({"as of", "6:05 pm"}, labels("doors", Snapshot(demo.NOW, good.states, read_at=demo.at(0, 18, 5))))
        for read_at, words in ((demo.at(0, 17, 40), {"last read", "5:40 pm"}), (demo.at(-1, 23), {"last read", "Tue 11:00 pm"}),
                               (demo.at(-20, 9), {"last read", "Apr 25"}), (None, {"No Reading Yet"})):
            snap = Snapshot(demo.NOW, read_at=read_at)
            self.assertLessEqual(words, labels("doors", snap))
            self.assertFalse(labels("doors", snap) & {"as of", "6:24 pm"}, "the time of the drawing says nothing about the data")
            self.check(snap, EXAMPLE, "read at %s" % read_at)

    def test_a_bar_that_does_not_start_at_zero_says_so(self):
        self.assertIn("AIR (CO₂ IN PPM, BARS FROM 400)", labels("doors", demo.normal_day()))

    def test_the_total_names_what_it_leaves_out(self):
        def total(**prices):
            cfg = dict(EXAMPLE, climate=[dict(u, cost_per_hour=prices.get(u["entity"][8:], u["cost_per_hour"])) for u in EXAMPLE["climate"]])
            self.check(demo.normal_day(), cfg, "prices %s" % prices)
            return [w for w in labels("climate", demo.normal_day(), cfg) if "So Far Today" in w]
        full, = total()
        self.assertNotIn("Without", full)
        self.assertRegex(total(studio_heater={})[0], ", Without Studio Heater$")
        self.assertRegex(total(whole_house={"cool": 2.0})[0], ", Without Whole House$")
        self.assertEqual(total(whole_house={}, studio_heater={}, loft_heat_pump={}), [], "no price is not a price of zero")

    def test_a_price_is_never_cut(self):
        """"All $1..." reads as one dollar. The first case is the widest text that this line can get."""
        start = demo.at(0, 0)
        for heat, cool, prices, words in ((0.4, 1.0, {"heat": 0.1, "cool": 0.0}, "0.4 h Heat, All $0.04"),
                                          (8.0, 10.0, {"heat": 1.0, "cool": 2.2}, "8.0 h Heat, All $30")):
            cfg = dict(EXAMPLE, climate=[{"name": "Studio", "entity": "climate.a", "cost_per_hour": prices}])
            past = [(start, "heat"), (start + heat * demo.HOUR, "cool"), (start + (heat + cool) * demo.HOUR, "idle")]
            snap = Snapshot(demo.NOW, demo.states({"climate.a": "off"}, {}), climate={"climate.a": past})
            self.assertIn(words, labels("climate", snap, cfg))
            self.check(snap, cfg, words)

    def test_the_footer_counts_the_pages_of_the_rotation(self):
        cfg = config.prepare({"rotation": {"pages": [["running", 4], ["doors", 4], ["running", 4], ["climate", 4]]}})
        for name, words in (("running", "1/3 · Green Button: Next Page"), ("climate", "3/3 · Green Button: Next Page"),
                            ("utilities", "Green Button: Next Page")):
            self.assertIn(words, labels(name, demo.no_data(), cfg))

    def test_a_short_meter_file_names_its_real_period(self):
        good = demo.normal_day()
        day = demo.TODAY - timedelta(days=1)
        snap = Snapshot(demo.NOW, good.states, usage=dict(good.usage, Electricity={day: 30.0}))
        found = labels("utilities", snap)
        self.assertIn("1-Day Avg. 30.0 kWh", found)
        self.assertIn("TWO BILLS, 30 DAYS AT THE LAST 7 DAYS' RATE, WITHOUT ELECTRICITY", found)
        self.check(snap, EXAMPLE, "one day of electricity")

    def test_a_meter_without_a_whole_day_this_week(self):
        """Its newest row is the unfinished day of today, the one before is ten days old."""
        good = demo.normal_day()
        rows = {demo.TODAY: 5.0, demo.TODAY - timedelta(days=10): 5.0}
        snap = Snapshot(demo.NOW, good.states, usage=dict(good.usage, Electricity=rows))
        found = labels("utilities", snap)
        self.assertIn("No 7-Day Average", found)
        self.assertNotIn("1-Day Avg. 5.0 kWh", found)
        self.check(snap, EXAMPLE, "no whole day of electricity")

    def test_page_that_cannot_be_drawn(self):
        self.assertEqual(faults(pages.failed("doors", demo.NOW, EXAMPLE)), [])


class TheCheckItself(unittest.TestCase):
    """An overlap test that finds nothing proves something only if it can find something."""

    def test_text_on_text(self):
        c = Canvas()
        c.text(100, 100, "One", "body")
        c.text(110, 104, "Two", "body")
        self.assertEqual(faults(c), [("meets", "One", "Two")])

    def test_text_that_only_touches_a_bar(self):
        c = Canvas()
        c.text(100, 100, "One", "body", anchor="lm")
        c.bar(100 + c.width("One", "body"), 92, 200, 108, 0.5)
        self.assertEqual(faults(c), [("meets", "One", "bar")])

    def test_two_texts_that_read_as_one_word(self):
        c = Canvas()
        c.text(100, 100, "Wed", "label")
        c.text(103 + c.width("Wed", "label"), 100, "Today", "label")
        self.assertEqual(faults(c), [("meets", "Wed", "Today")])

    def test_text_that_only_touches_a_box(self):
        c = Canvas()
        c.text(100, 100, "Avg.", "small")
        c.tag(100, c.boxes[0].y1, "Old", "small", True)
        self.assertEqual(faults(c), [("crosses the edge of", "Avg.", "Old")])

    def test_text_across_the_frame_of_a_white_tag(self):
        c = Canvas()
        c.tag(100, 100, "IDLE", "strong", False)
        c.text(100, 80, "Long Words Above", "title")
        self.assertIn(("crosses the edge of", "Long Words Above", "IDLE"), faults(c))

    def test_text_that_got_no_room_at_all(self):
        c = Canvas()
        c.fitted(100, 100, "Done 12:45 pm", 5, ("body", "tiny"))
        self.assertEqual(faults(c), [("lost", "Done 12:45 pm")])

    def test_text_that_leaves_its_black_box_or_the_canvas(self):
        c = Canvas()
        c.panel(100, 100, 130, 130, "row")
        c.text(105, 105, "Too Long for It", "body")
        c.text(W - 10, 200, "Outside", "body")
        self.assertEqual(faults(c), [("off canvas", "Outside"), ("crosses the edge of", "Too Long for It", "row")])


class Pictures(unittest.TestCase):
    def test_same_data_same_bytes(self):
        for _, make in demo.SETS:
            for name in config.PAGE_NAMES:
                first, second = (png(pages.draw(name, make(), EXAMPLE).image) for _ in range(2))
                self.assertEqual(first, second)

    def test_size_mode_and_no_metadata(self):
        data = png(pages.draw("doors", demo.normal_day(), EXAMPLE).image)
        image = Image.open(io.BytesIO(data))
        self.assertEqual((image.size, image.mode, image.info), ((W, H), "1", {}))

    def test_panel_bytes_are_the_picture_turned_over(self):
        picture = pages.draw("doors", demo.normal_day(), EXAMPLE).image
        panel = Image.open(io.BytesIO(png(picture, invert=True)))
        self.assertEqual(panel.mode, "1")
        self.assertTrue(all(a != b for a, b in zip(picture.tobytes(), panel.tobytes())))


if __name__ == "__main__":
    unittest.main()
