"""The privacy promise: no sound on disk after a run, and no words in the picture.

Each run gets its own folders and its own TMPDIR, and every file that appears in
them is listed. All sound here is generated; no microphone, no real recording.
"""
import contextlib
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
import wave
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import noise_monitor as nm  # noqa: E402

SECONDS = 20
GOOD, BROKEN = "20260316_093000.mkv", "20260316_140000.mp4"

# Stands in for ffmpeg: hands over some sound where it is told to, then hangs.
FAKE_FFMPEG = """#!{python}
import sys, time
out = sys.argv[-1]
f = sys.stdout.buffer if out == "-" else open(out, "wb")
f.write(b"sound" * 20000)
f.flush()
open({ready!r}, "w").close()
time.sleep(60)
"""


def write_wav(path):
    """Quiet noise with a loud burst in the middle, mono 16 kHz."""
    x = np.random.default_rng(1).normal(size=SECONDS * nm.SR) * 0.003
    x[8 * nm.SR:13 * nm.SR] *= 60
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(nm.SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())


class Case(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.top = Path(folder.name)
        self.wav = self.top / "source.wav"
        write_wav(self.wav)
        self.box = self.top / "box"          # everything the tool can be expected to touch
        for name in ("clips", "tmp"):
            (self.box / name).mkdir(parents=True)

    def make_video(self):
        """A real video file: a grey picture with the generated sound."""
        path = self.box / "clips" / GOOD
        subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "color=gray:s=64x48:r=5",
                        "-i", str(self.wav), "-shortest", "-c:v", "mpeg4", "-c:a", "pcm_s16le", str(path)],
                       check=True, stdin=subprocess.DEVNULL)
        return path

    def start(self, **env):
        return subprocess.Popen(
            [sys.executable, str(ROOT / "noise_monitor.py"), "--input", "clips", "--out", "report"],
            cwd=self.box, env=dict(os.environ, TMPDIR=str(self.box / "tmp"), **env),
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True,
            preexec_fn=lambda: signal.signal(signal.SIGINT, signal.SIG_DFL))   # "tests &" in a script passes on "ignore Ctrl-C"

    def new_files(self):
        """Every file in the box except the clips the test put there."""
        return sorted(str(p.relative_to(self.box)) for p in self.box.rglob("*")
                      if p.is_file() and p.parent.name != "clips")


@unittest.skipUnless(shutil.which("ffmpeg"), "needs ffmpeg")
class RealVideo(Case):
    def test_a_run_leaves_the_table_and_the_picture_only(self):
        self.make_video()
        self.assertEqual(self.start().wait(120), 0)
        self.assertEqual(self.new_files(), ["report/plots/20260316_093000.png", "report/report.md"])

    def test_a_clip_that_fails_leaves_no_sound(self):
        self.make_video()
        (self.box / "clips" / BROKEN).write_bytes(b"not a video")
        self.assertNotEqual(self.start().wait(120), 0)
        self.assertEqual(self.new_files(), ["report/plots/20260316_093000.png"])

    def test_the_pipe_gives_the_same_samples_as_the_wav(self):
        np.testing.assert_array_equal(nm.extract_audio(self.make_video()), nm.load_wav(self.wav))


class Interrupted(Case):
    def test_a_run_stopped_in_the_middle_of_a_clip_leaves_no_sound(self):
        (self.box / "clips" / GOOD).write_bytes(b"the stand-in does not read this")
        tools, ready = self.top / "bin", self.top / "ready"
        tools.mkdir()
        fake = tools / "ffmpeg"
        fake.write_text(FAKE_FFMPEG.format(python=sys.executable, ready=str(ready)))
        fake.chmod(0o755)
        for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGKILL):
            with self.subTest(sig.name):
                run = self.start(PATH=str(tools) + os.pathsep + os.environ["PATH"])
                try:
                    end = time.monotonic() + 60
                    while not ready.exists() and time.monotonic() < end:
                        time.sleep(0.02)
                    self.assertTrue(ready.exists(), "the stand-in never ran")
                    run.send_signal(sig)
                    self.assertNotEqual(run.wait(30), 0)
                finally:
                    with contextlib.suppress(ProcessLookupError):    # after Ctrl-C the tool has ended it already
                        os.killpg(run.pid, signal.SIGKILL)           # the stand-in, if it outlived the tool
                self.assertEqual(self.new_files(), [])
                ready.unlink()


class Picture(Case):
    def test_the_spectrogram_has_one_column_per_second(self):
        shutil.copy(self.wav, self.box / "clips" / "20260316_093000.wav")
        with mock.patch.object(nm, "plot_clip") as plot, mock.patch("builtins.print"):
            with mock.patch.object(sys, "argv", ["noise_monitor.py", "--input", str(self.box / "clips"),
                                                 "--out", str(self.box / "report")]):
                nm.main()
        level, spec = plot.call_args[0][1], plot.call_args[0][3]
        self.assertEqual(len(level), SECONDS)
        self.assertEqual(spec[2].shape, (513, SECONDS))

    def test_what_happens_inside_a_second_does_not_show(self):
        """Ten short taps or one long one: same power in the second, same column."""
        tone = np.sin(2 * np.pi * 1000 * np.arange(nm.SR) / nm.SR)
        taps = tone * (np.arange(nm.SR) % 1600 < 800)
        block = tone * ((np.arange(nm.SR) >= 4000) & (np.arange(nm.SR) < 12000))
        near = slice(60, 69)                               # the bins around 1 kHz
        a, b = (nm.per_second(nm.spectrogram_arrays(x), 1)[2][near, 0] for x in (taps, block))
        self.assertLess(abs(10 * np.log10((10 ** (a / 10)).sum() / (10 ** (b / 10)).sum())), 1.0)

    def test_a_clip_under_a_second_has_no_picture_and_no_crash(self):
        for n in (0, 500, nm.SR - 1):
            self.assertEqual(nm.per_second(nm.spectrogram_arrays(np.zeros(n, np.float32)), n // nm.SR)[2].size, 0)


if __name__ == "__main__":
    unittest.main()
