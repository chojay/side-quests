"""Reading Home Assistant, the cache, old data, and the server's answers. No network: the client is a stand-in."""
import io
import json
import os
import re
import tempfile
import time
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

from PIL import Image

import demo
from epaper_home import __main__ as command
from epaper_home import config, rules
from epaper_home.homeassistant import HomeAssistant
from epaper_home.server import App
from epaper_home.snapshot import Snapshot, Store, join, read_usage

MIN = 60


def utc(t):
    return datetime.fromtimestamp(t, timezone.utc).isoformat()


class FakeClient:
    def __init__(self, states):
        self.answer, self.broken, self.calls = states, set(), []

    def _read(self, name, value):
        self.calls.append(name)
        if name in self.broken:
            raise OSError("no route to host")
        return value

    def states(self, ids):
        return self._read("states", {e: s for e, s in self.answer.items() if e in ids})

    def history(self, ids, start, end):
        return self._read("history", {"lock.archive": [[end - 3600, "locked"]]})

    def climate_history(self, ids, start, end):
        return self._read("climate", {})


class Parsing(unittest.TestCase):
    def client(self, answer):
        ha = HomeAssistant("http://ha.example/", "token")
        ha._get = lambda path, timeout: self.paths.append(path) or answer
        self.paths = []
        return ha

    def test_a_slash_at_the_end_of_the_address(self):
        self.assertEqual(HomeAssistant("http://ha.example/", "t").url + "/api/states", "http://ha.example/api/states")

    def test_states_are_filtered(self):
        rows = [{"entity_id": e, "state": "1", "attributes": {}, "last_changed": "x", "context": {}} for e in ("sensor.a", "sensor.b")]
        self.assertEqual(self.client(rows).states({"sensor.a"}), {"sensor.a": {"state": "1", "attributes": {}, "last_changed": "x"}})

    def test_history_times_carry_an_offset(self):
        ha = self.client([[{"entity_id": "lock.a", "state": "locked", "last_changed": utc(1000)}, {"state": "unlocked", "last_changed": utc(2000)}]])
        self.assertEqual(ha.history({"lock.a"}, 0, 3000), {"lock.a": [[1000.0, "locked"], [2000.0, "unlocked"]]})
        self.assertRegex(self.paths[0], r"/period/1970-01-01T00%3A00%3A00%2B00%3A00\?")
        self.assertIn("minimal_response", self.paths[0])

    def test_climate_history_follows_the_action_not_the_mode(self):
        rows = [{"entity_id": "climate.a", "state": "heat", "attributes": {"hvac_action": action}, "last_changed": utc(1000),
                 "last_updated": utc(t)} for t, action in ((1000, "idle"), (1500, "heating"), (1600, "heating"), (2500, "idle"))]
        ha = self.client([rows])
        self.assertEqual(ha.climate_history({"climate.a"}, 0, 3000), {"climate.a": [[1000.0, "idle"], [1500.0, "heat"], [2500.0, "idle"]]})
        self.assertIn("significant_changes_only=0", self.paths[0])


class Past(unittest.TestCase):
    def test_a_relock_between_two_long_reads_is_seen(self):
        """The long read ends with the door unlocked; meanwhile it locked itself and somebody opened it again."""
        long = [[demo.at(-1, 9), "locked"], [demo.NOW - 95 * MIN, "unlocked"]]
        recent = long[1:] + [[demo.NOW - 87 * MIN, "locked"], [demo.NOW - 3 * MIN, "unlocked"]]
        snap = Snapshot(demo.NOW, demo.states({"lock.d": "unlocked"}, {}), {"lock.d": join(long, recent)})
        self.assertEqual(snap.since("lock.d"), demo.NOW - 3 * MIN)

    def test_a_change_after_the_last_history_read_counts(self):
        """The history read fails for an hour; meanwhile the door locked itself and somebody opened it again."""
        openings = [demo.at(-6, hour) for hour in range(0, 18, 2)]
        past = [p for t in openings for p in ((t, "unlocked"), (t + 8 * MIN, "locked"))] + [(demo.NOW - 70 * MIN, "unlocked")]
        states = {"lock.d": {"state": "unlocked", "attributes": {}, "last_changed": utc(demo.NOW - 2 * MIN)}}
        snap = Snapshot(demo.NOW, states, {"lock.d": past}, history_at=demo.NOW - 65 * MIN)
        self.assertEqual(rules.door(snap, {"name": "Archive", "lock": "lock.d"})[1:], ("Unlocked", "Locks Itself About 6:30 pm", False))

    def test_a_number_that_is_not_a_number(self):
        snap = Snapshot(demo.NOW, demo.states({"sensor.a": "nan", "sensor.b": "inf", "sensor.c": "7.5"}, {}))
        self.assertEqual([snap.number("sensor." + n) for n in "abc"], [None, None, 7.5])

    def test_since_survives_a_home_assistant_restart(self):
        past = [(demo.at(0, 9), "locked"), (demo.at(0, 11), "unlocked"), (demo.at(0, 16), "unavailable"), (demo.at(0, 16, 1), "unlocked")]
        snap = Snapshot(demo.NOW, demo.states({"lock.d": "unlocked"}, {}), {"lock.d": past})
        self.assertEqual(snap.since("lock.d"), demo.at(0, 11))

    def test_two_reads_that_do_not_meet_leave_a_hole(self):
        """The long read keeps failing; the heater ran at the last good one. The days that nobody read are not hours of heat."""
        with tempfile.TemporaryDirectory() as folder:
            store = Store(config.prepare({}, folder))
            store.write("climate_long", {"t": demo.at(-4, 0), "data": {"climate.a": [[demo.at(-13, 0), "heat"]]}})
            store.write("climate_recent", {"t": demo.NOW, "data": {"climate.a": [[demo.NOW - 36 * 60 * MIN, "idle"]]}})
            series = store.snapshot(demo.NOW).climate["climate.a"]
        days = [demo.TODAY - timedelta(days=k) for k in range(6, -1, -1)]
        hours = rules.hours_by_day(series, days, demo.NOW).values()
        self.assertEqual([h and h["heat"] for h in hours], [24.0, 24.0, None, None, None, None, 0.0])

    def heat(self, long, recent, long_at=demo.NOW):
        """Hours of heat on each of the last four days; the recent read, made now, begins yesterday at 6:24 am."""
        with tempfile.TemporaryDirectory() as folder:
            store = Store(config.prepare({}, folder))
            store.write("climate_long", {"t": long_at, "data": {"climate.a": long}})
            store.write("climate_recent", {"t": demo.NOW, "data": recent})
            series = store.snapshot(demo.NOW).climate["climate.a"]
        days = [demo.TODAY - timedelta(days=k) for k in range(3, -1, -1)]
        return [h and round(h["heat"], 1) for h in rules.hours_by_day(series, days, demo.NOW).values()]

    def test_a_heater_that_the_recent_read_leaves_out_does_not_heat_on(self):
        """Home Assistant answers, but not about this heater: it was renamed or removed. Its last state is not today's."""
        running, other = [[demo.at(-9, 0), "heat"]], {"climate.b": [[demo.at(-1, 7), "idle"]]}
        for long_at in (demo.NOW, demo.NOW - 3 * 60 * MIN):
            self.assertEqual(self.heat(running, other, long_at), [24.0, 24.0, None, None])
            self.assertEqual(self.heat(running, {}, long_at), [24.0, 24.0, None, None])
        self.assertEqual(self.heat(running, {"climate.a": [[demo.NOW - 36 * 60 * MIN, "heat"]]}), [24.0, 24.0, 24.0, 18.4])

    def test_what_the_long_read_saw_later_still_counts(self):
        """The long read has rows from inside the time of the recent one. They hold up to the long read, not after it."""
        rows = [[demo.at(-9, 0), "heat"], [demo.at(0, 6), "idle"]]
        self.assertEqual(self.heat(rows, {}), [24.0, 24.0, 24.0, 6.0])
        self.assertEqual(self.heat(rows, {}, demo.at(0, 15)), [24.0, 24.0, 24.0, None])


class MeterFiles(unittest.TestCase):
    def read(self, data):
        with tempfile.TemporaryDirectory() as folder, mock.patch("builtins.print") as said:
            path = os.path.join(folder, "meter.csv")
            with open(path, "wb") as f:
                f.write(data)
            found = read_usage(path), read_usage(path)
        self.assertEqual(found[0], found[1])
        return {d.day: v for d, v in found[0].items()}, [str(c.args[0])[len(path) + 2:] for c in said.call_args_list]

    def test_bad_rows_are_left_out_and_logged_once(self):
        data = b"\xef\xbb\xbfdate,value\n2030-05-01,4\n,5\n2030-05-02,n/a\n2030-05-03,\"1,234.5\"\n2030-05-04,nan\n2030-05-05,6\n"
        self.assertEqual(self.read(data), ({1: 4.0, 5: 6.0}, ["rows not used: 4, the first is row 3"]))

    def test_a_half_written_row_and_a_zero_byte(self):
        self.assertEqual(self.read(b"value,date\n4,2030-05-01\n5\n"), ({1: 4.0}, ["rows not used: 1, the first is row 3"]))
        self.assertEqual(self.read(b"date,value\n2030-05-01,4\n2030-05-02,\x006\n")[0], {1: 4.0, 2: 6.0})

    def test_rows_of_one_day_add_up(self):
        self.assertEqual(self.read(b"date,value\n" + b"2030-05-01,0.5\n" * 24), ({1: 12.0}, []))

    def test_a_day_with_an_unreadable_row_is_left_out(self):
        data = b"date,value\n" + b"2030-05-01,1\n" * 24 + b"2030-05-02,1\n" * 12 + b"2030-05-02,n/a\n" * 12
        self.assertEqual(self.read(data), ({1: 24.0}, ["rows not used: 12, the first is row 38"]))

    def test_no_file(self):
        self.assertEqual(read_usage("/nowhere/meter.csv"), {})


class ServerCase(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        cfg = config.prepare({"doors": [{"name": "Archive", "lock": "lock.archive"}], "leaks": [{"name": "Boiler", "sensor": "binary_sensor.boiler"}],
                              "rotation": {"pages": [["running", 4], ["climate", 4]], "night": {"from": 0, "to": 0}}}, folder.name)
        self.client = FakeClient({"lock.archive": {"state": "locked", "attributes": {}, "last_changed": utc(time.time())},
                                  "binary_sensor.boiler": {"state": "off", "attributes": {}, "last_changed": utc(time.time())}})
        self.app = App(cfg, self.client)
        quiet = mock.patch("builtins.print")
        quiet.start()
        self.addCleanup(quiet.stop)
        self.refresh()

    def refresh(self):
        return self.app.refresh()

    def get(self, path, **query):
        return self.app.respond(path, {k: [v] for k, v in query.items()})


class Cache(ServerCase):
    def test_old_states_are_unknown_not_locked(self):
        now = time.time()
        self.assertEqual(self.app.store.snapshot(now).state("lock.archive"), "locked")
        self.assertIsNone(self.app.store.snapshot(now + 21 * MIN).state("lock.archive"))

    def test_one_failed_read_keeps_its_copy_and_stops_nothing(self):
        self.client.broken = {"history"}
        self.client.answer["lock.archive"]["state"] = "unlocked"
        self.assertEqual(list(self.refresh()), ["history_recent"])
        snap = self.app.store.snapshot(time.time())
        self.assertEqual(snap.state("lock.archive"), "unlocked")
        self.assertEqual(snap.history["lock.archive"][-1][1], "locked")

    def test_every_part_knows_when_it_was_read(self):
        start = time.time()
        self.client.broken = {"history", "climate"}
        with mock.patch("time.time", lambda: start + 10 * MIN):
            self.refresh()
        snap = self.app.store.snapshot(start + 15 * MIN)
        self.assertEqual([round((t - start) / MIN) for t in (snap.read_at, snap.history_at, snap.as_of)], [10, 0, 0])

    def test_old_states_keep_the_time_of_their_read(self):
        start = self.app.store.read("states")["t"]
        self.assertEqual(self.app.store.snapshot(start + 180 * MIN).read_at, start)
        os.remove(self.app.store.path("states"))
        self.assertIsNone(self.app.store.snapshot(start).read_at)

    def test_the_long_history_is_read_rarely(self):
        self.client.calls.clear()
        self.refresh()
        self.assertEqual(self.client.calls, ["states", "history", "climate"])

    def test_nothing_is_left_half_written(self):
        self.assertEqual([f for f in os.listdir(self.app.store.folder) if f.endswith(".tmp")], [])


class Answers(ServerCase):
    def test_looking_moves_nothing(self):
        self.get("/device/screen.png")
        before = dict(self.app.rotation.state)
        for path in ("/", "/pages/doors.png", "/health"):
            self.assertEqual(self.get(path)[0], 200)
        self.assertEqual(self.app.rotation.state, before)

    def test_the_panel_gets_the_picture_turned_over_and_a_number_of_seconds(self):
        self.app.draw = lambda name, now, snap=None: Image.new("1", (8, 1), 1)
        _, kind, body = self.get("/device/screen.png")
        self.assertEqual((kind, Image.open(io.BytesIO(body)).tobytes()), ("image/png", b"\x00"))
        self.assertTrue(re.fullmatch(rb"\d+", self.get("/device/sleep")[2]))

    def test_a_leak_takes_over_the_panel(self):
        self.client.answer["binary_sensor.boiler"]["state"] = "on"
        self.refresh()
        self.get("/device/screen.png")
        self.assertEqual(json.loads(self.get("/health")[2])["shown"], "doors")

    def test_a_page_that_fails_is_a_page_that_says_so(self):
        with mock.patch("epaper_home.pages.draw", side_effect=KeyError("x")):
            status, _, body = self.get("/pages/doors.png")
        self.assertEqual((status, Image.open(io.BytesIO(body)).size), (200, (800, 480)))

    def test_the_panel_always_gets_a_picture_and_a_sleep_time(self):
        with mock.patch.object(self.app.store, "snapshot", side_effect=TypeError("broken cache")), \
                mock.patch("epaper_home.rotation.write_json", side_effect=OSError("disk full")):
            _, kind, body = self.get("/device/screen.png")
            self.assertEqual((kind, Image.open(io.BytesIO(body)).size), ("image/png", (800, 480)))
            self.assertTrue(re.fullmatch(rb"\d+", self.get("/device/sleep")[2]))

    def test_health_has_no_numbers_before_there_are_any(self):
        self.assertEqual(json.loads(self.get("/health")[2]), {"data_age_s": 0, "shown": None, "next_wake_in_s": None})
        os.remove(self.app.store.path("states"))
        self.assertIsNone(json.loads(self.get("/health")[2])["data_age_s"])

    def test_unknown_address(self):
        self.assertEqual(self.get("/etc/passwd")[0], 404)


class Config(unittest.TestCase):
    def test_mistakes_are_named(self):
        for raw, words in (({"dors": []}, "unknown setting: dors"), ({"rotation": {"pages": [["attic", 4]]}}, "no page called 'attic'"),
                           ({"rotation": {"pages": []}}, "at least one page"), ({"doors": [{}] * 5}, "room for 4, the config lists 5"),
                           ({"appliances": [{}] * 8}, "room for 7"), ({"port": "8480"}, "'port' has the wrong type"),
                           ({"rotation": {"buton_hold_min": 9}}, "rotation: unknown setting: buton_hold_min"),
                           ({"rotation": {"night": {"from": "23:00"}}}, "'from' has the wrong type"),
                           ({"rotation": {"night": {"to": 24}}}, "whole hour from 0 to 23"),
                           ({"rotation": {"pages": ["doors"]}}, r"written \[name, minutes\]"),
                           ({"leaks": [{"name": "Boiler"}]}, r"leaks, entry 1 \(Boiler\): missing: sensor"),
                           ({"todo": [{"job": "Refill", "entity": "sensor.a", "belov": 5}]}, r"\(Refill\): unknown setting: belov"),
                           ({"doors": [{"name": "Archive", "lock": "lock.a", "locks_daily_at": "25:00"}]}, "'locks_daily_at' has the wrong type"),
                           ({"batteries": [{"title": "ROOMS"}]}, r"batteries, entry 1 \(ROOMS\): missing: items"),
                           ({"batteries": [{"title": "ROOMS", "items": {str(k): "sensor.a" for k in range(15)}}]}, "too many for the page"),
                           ({"climate": [{"name": "Den", "entity": "climate.den", "cost_per_hour": {"heating": 3.0}}]},
                            r"climate, entry 1 \(Den\): cost_per_hour: unknown setting: heating; it takes heat, cool, fan"),
                           ({"co2_limit": 400}, "above 400")):
            with self.subTest(words=words), self.assertRaisesRegex(config.ConfigError, words):
                config.prepare(raw)

    def test_no_pages_without_an_answer_from_home_assistant(self):
        client = FakeClient({})
        client.broken = {"states"}
        with tempfile.TemporaryDirectory() as folder, mock.patch("builtins.print"), \
                mock.patch.dict(os.environ, HASS_URL="http://ha.example", HASS_TOKEN="t"), \
                mock.patch("epaper_home.__main__.HomeAssistant", return_value=client):
            path = os.path.join(folder, "config.json")
            with open(path, "w") as f:
                f.write("{}")
            with mock.patch("sys.argv", ["epaper_home", "--config", path, "--once", folder + "/out"]), \
                    self.assertRaisesRegex(SystemExit, "No answer from Home Assistant.*no route to host"):
                command.main()

    def test_every_demo_value_belongs_to_the_example(self):
        self.assertEqual(set(demo.VALUES) - config.state_entities(config.load(demo.HERE + "/config.example.json")), set())


if __name__ == "__main__":
    unittest.main()
