"""Deaf-control clips for the listeners: 10 silent and 10 white-noise clips of 10 s.

A listener that names a child class on these is answering from its prior, not from the audio.
Writes the WAVs into the audio cache and a manifest with task_class `other`.

Usage: python scripts/make_controls.py --audio data/audio --manifest data/controls/control.csv
"""
import argparse
import csv
import os

import numpy as np
import soundfile as sf

ap = argparse.ArgumentParser()
ap.add_argument("--audio", default="data/audio")
ap.add_argument("--manifest", default="data/controls/control.csv")
a = ap.parse_args()
os.makedirs(a.audio, exist_ok=True)
os.makedirs(os.path.dirname(a.manifest), exist_ok=True)
rng = np.random.default_rng(0)
rows = []
for kind in ["silence", "noise"]:
    for i in range(10):
        cid = "control-%s-%02d" % (kind, i)
        y = np.zeros(160000, "float32") if kind == "silence" else (0.05 * rng.standard_normal(160000)).astype("float32")
        sf.write(os.path.join(a.audio, cid + ".wav"), y, 16000, subtype="PCM_16")
        rows.append([cid, "", "", "", "", "other", 0, kind])
with open(a.manifest, "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["clip_id", "video_id", "split", "config", "offset", "task_class", "hard_negative", "human_labels"])
    w.writerows(rows)
print("wrote", len(rows), "control clips")
