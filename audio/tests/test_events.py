"""Which events are found, and that every clip keeps its own plot. All sound here is generated."""
import contextlib
import io
import sys
import tempfile
import unittest
import wave
from pathlib import Path
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import noise_monitor as nm  # noqa: E402

SECONDS = 60


def sound(begin, end):
    """A minute of quiet noise, loud from `begin` to `end`."""
    x = np.random.default_rng(1).normal(size=SECONDS * nm.SR) * 0.003
    x[begin * nm.SR:end * nm.SR] *= 60
    return x.astype(np.float32)


def events(begin, end):
    return nm.detect_events(*nm.dbfs_timeline(sound(begin, end)))


class Events(unittest.TestCase):
    def test_an_event_that_ends_with_the_clip_has_its_whole_length(self):
        for seconds in (3, 4, 10):              # 3 s is the shortest event that counts
            with self.subTest(seconds):
                (s, e, peak, mean), = events(SECONDS - seconds, SECONDS)
                (s2, e2, peak2, mean2), = events(20, 20 + seconds)
                self.assertEqual((e - s, e2 - s2), (seconds, seconds))
                self.assertAlmostEqual(peak, peak2, delta=0.5)
                self.assertAlmostEqual(mean, mean2, delta=0.5)

    def test_a_shorter_one_does_not_count_at_the_end_either(self):
        self.assertEqual(events(SECONDS - 2, SECONDS), [])
        self.assertEqual(events(20, 22), [])

    def test_a_pause_of_up_to_five_seconds_joins_two_events(self):
        for pause, found in ((5, 1), (6, 2)):
            x = sound(20, 24)
            x[(24 + pause) * nm.SR:(28 + pause) * nm.SR] *= 60
            self.assertEqual(len(nm.detect_events(*nm.dbfs_timeline(x))), found)


class Plots(unittest.TestCase):
    def test_two_clips_that_differ_only_in_the_ending_keep_two_plots(self):
        with tempfile.TemporaryDirectory() as folder:
            clips, report = Path(folder) / "clips", Path(folder) / "report"
            clips.mkdir()
            with wave.open(str(clips / "20260316_093000.wav"), "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(nm.SR)
                w.writeframes((np.clip(sound(20, 30), -1, 1) * 32767).astype("<i2").tobytes())
            (clips / "20260316_093000.mp4").write_bytes(b"read by the stand-in below")
            with mock.patch.object(nm, "extract_audio", lambda path: sound(40, 50)), \
                 mock.patch.object(sys, "argv", ["noise_monitor.py", "--input", str(clips), "--out", str(report)]), \
                 contextlib.redirect_stdout(io.StringIO()):
                nm.main()
            self.assertEqual(sorted(p.name for p in (report / "plots").iterdir()),
                             ["20260316_093000.mp4.png", "20260316_093000.wav.png"])


if __name__ == "__main__":
    unittest.main()
