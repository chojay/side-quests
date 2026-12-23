"""The page order, the button, the night, a leak, and a restart in the middle."""
import os
import tempfile
import time
import unittest
from datetime import datetime
from unittest import mock

from demo import MIN, NOW, at
from epaper_home import config
from epaper_home.rotation import Rotation


class RotationCase(unittest.TestCase):
    PAGES = [["running", 4], ["doors", 6], ["climate", 4]]

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = os.path.join(folder.name, "rotation.json")
        self.rotation = self.new()

    def new(self):
        return Rotation(config.prepare({"rotation": {"pages": self.PAGES}})["rotation"], self.path)

    def rounds(self, t, count, alarm=False):
        """The panel's own habit: get a picture, 6 s later ask how long to sleep, sleep. [(page, seconds)] and the end time."""
        out = []
        for _ in range(count):
            page = self.rotation.device_page(t, alarm=alarm)
            seconds = self.rotation.sleep_s(t + 6, alarm=alarm)
            out.append((page, seconds))
            t += 8 + seconds
        return out, t


class Rotating(RotationCase):
    def test_order_and_times(self):
        got, _ = self.rounds(NOW, 5)
        self.assertEqual([p for p, _ in got], ["running", "doors", "climate", "running", "doors"])
        self.assertEqual([round(s / 60) for _, s in got], [4, 6, 4, 4, 6])

    def test_a_restart_keeps_the_place(self):
        _, t = self.rounds(NOW, 2)
        self.rotation = self.new()
        self.assertEqual(self.rounds(t, 1)[0][0][0], "climate")

    def test_a_damaged_state_file_is_a_fresh_start(self):
        with open(self.path, "w") as f:
            f.write('{"shown": "attic"}')
        self.assertEqual(self.new().device_page(NOW), "running")

    def test_no_page_shorter_than_three_minutes(self):
        fast = config.prepare({"rotation": {"pages": [["running", 0.5]]}})
        self.assertEqual(fast["rotation"]["pages"], [("running", 3)])


class Buttons(RotationCase):
    def test_green_goes_through_the_pages_of_the_rotation(self):
        """Batteries and utilities are not in this one, so the button skips them."""
        self.rotation.device_page(NOW)
        got = [self.rotation.device_page(NOW + k, next_page=True) for k in range(1, 5)]
        self.assertEqual(got, ["doors", "climate", "running", "doors"])

    def test_green_from_a_page_outside_the_rotation_starts_at_the_first(self):
        settings = config.prepare({"rotation": {"pages": [["climate", 4], ["utilities", 4]]}})["rotation"]
        rotation = Rotation(settings, self.path)
        self.assertEqual(rotation.device_page(at(0, 23, 30)), "doors", "the night page")
        self.assertEqual([rotation.device_page(at(0, 23, 30 + k), next_page=True) for k in (1, 2)], ["climate", "utilities"])

    def test_a_held_page_that_the_config_no_longer_lists_is_a_fresh_start(self):
        self.rotation.device_page(NOW)
        self.assertEqual(self.rotation.device_page(NOW + 1, next_page=True), "doors")
        settings = config.prepare({"rotation": {"pages": [["running", 4], ["climate", 4]]}})["rotation"]
        self.assertEqual(Rotation(settings, self.path).device_page(NOW + 2), "running")

    def test_a_picked_page_stays_and_then_the_rotation_goes_on(self):
        _, t = self.rounds(NOW, 1)
        self.assertEqual(self.rotation.device_page(t, next_page=True), "doors")
        self.assertEqual(self.rotation.device_page(t + 11 * MIN), "doors")
        self.assertLessEqual(self.rotation.sleep_s(t + 11 * MIN), 61)
        self.assertEqual(self.rotation.device_page(t + 12 * MIN), "doors", "after the first page comes the second")
        self.assertEqual(self.rotation.sleep_s(t + 12 * MIN), 6 * MIN)

    def test_a_held_page_still_gets_fresh_data(self):
        self.rotation.device_page(NOW, next_page=True)
        self.assertEqual(self.rotation.sleep_s(NOW), 4 * MIN)

    def test_refresh_button_shows_the_same_page_for_its_full_time(self):
        self.rounds(NOW, 1)
        self.assertEqual(self.rotation.device_page(NOW + 2 * MIN), "running")
        self.assertEqual(self.rotation.sleep_s(NOW + 2 * MIN), 4 * MIN)


class NightAndAlarm(RotationCase):
    def test_night_page_and_morning(self):
        got, t = self.rounds(at(0, 23, 1), 2)
        self.assertEqual(got, [("doors", 45 * MIN)] * 2)
        got, _ = self.rounds(at(1, 6, 50), 2)
        self.assertEqual(got[0][0], "doors")
        self.assertAlmostEqual(got[0][1], 10 * MIN, delta=10)
        self.assertEqual(got[1][0], "running")

    def test_a_leak_brings_the_doors_page_and_the_button_still_works(self):
        self.assertEqual(self.rounds(NOW, 2, alarm=True)[0], [("doors", 3 * MIN)] * 2)
        self.assertEqual(self.rotation.device_page(NOW + MIN, next_page=True, alarm=True), "climate")
        self.assertEqual(self.rounds(at(1, 2), 1, alarm=True)[0], [("doors", 3 * MIN)])

    def test_a_new_leak_does_not_wait_for_a_picked_page(self):
        self.rotation.device_page(NOW)
        self.assertEqual(self.rotation.device_page(NOW + MIN, next_page=True), "doors")
        self.assertEqual(self.rotation.device_page(NOW + 2 * MIN, next_page=True), "climate")
        self.assertEqual(self.rotation.device_page(NOW + 3 * MIN, next_page=True, alarm=True), "doors")
        self.assertEqual(self.rotation.device_page(NOW + 4 * MIN, next_page=True, alarm=True), "climate")

    @unittest.skipUnless(hasattr(time, "tzset"), "needs a system that can change the time zone of a process")
    def test_the_night_ends_at_seven_also_when_the_clocks_change(self):
        self.addCleanup(time.tzset)
        with mock.patch.dict(os.environ, TZ="CET-1CEST,M3.5.0,M10.5.0/3"):
            time.tzset()
            for month, day in ((3, 31), (10, 27), (6, 1)):
                end = self.rotation._night_end(datetime(2030, month, day, 0, 30).timestamp())
                self.assertEqual(datetime.fromtimestamp(end), datetime(2030, month, day, 7))


if __name__ == "__main__":
    unittest.main()
