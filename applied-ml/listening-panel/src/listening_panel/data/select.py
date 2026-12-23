"""Build the split manifests (test, train, dev) from the label index.

  * test  = AudioSet eval split: every child-class clip + a fixed-size sample of `other`
            (half hard negatives with adult speech or laughter, half everything else).
  * train / dev = AudioSet balanced train split, split 80/20 per class with a fixed seed.
AudioSet holds one 10 s clip per YouTube video, so a clip-level split is also a video-level
split: no video can sit in both train and test. The seed and the sizes live in EVAL_PLAN.md.

Usage:
    python -m listening_panel.data.select --index data/index.csv --outdir data/manifests
"""
from __future__ import annotations

import argparse
import csv
import os
import random
from collections import Counter

from listening_panel.classes import CLASSES, is_speech_negative, task_class

SEED = 20261218
OTHER_TEST = 120
OTHER_TRAIN = 240
DEV_SHARE = 0.2


def read_index(path: str) -> list[dict]:
    with open(path, newline="") as fh:
        rows = list(csv.DictReader(fh))
    start: dict[tuple, int] = {}
    for r in rows:
        k = (r["folder"], r["shard"])
        start[k] = min(start.get(k, 10**9), int(r["offset"]))
    for r in rows:
        r["labels"] = r["human_labels"].split("|") if r["human_labels"] else []
        r["task_class"] = task_class(r["labels"])
        r["row_in_shard"] = int(r["offset"]) - start[(r["folder"], r["shard"])]
    return rows


def sample_other(rows: list[dict], n: int, rng: random.Random) -> list[dict]:
    hard = [r for r in rows if is_speech_negative(r["labels"])]
    easy = [r for r in rows if not is_speech_negative(r["labels"])]
    k = min(n // 2, len(hard))
    return rng.sample(hard, k) + rng.sample(easy, min(n - k, len(easy)))


def build(rows: list[dict], seed: int = SEED) -> dict[str, list[dict]]:
    rng = random.Random(seed)
    out: dict[str, list[dict]] = {"test": [], "train": [], "dev": []}
    ev = [r for r in rows if r["folder"] == "eval"]
    tr = [r for r in rows if r["folder"] == "bal_train"]
    out["test"] = [r for r in ev if r["task_class"] in CLASSES[:-1]]
    out["test"] += sample_other([r for r in ev if r["task_class"] == "other"], OTHER_TEST, rng)
    pool = [r for r in tr if r["task_class"] in CLASSES[:-1]]
    pool += sample_other([r for r in tr if r["task_class"] == "other"], OTHER_TRAIN, rng)
    for c in CLASSES:
        group = sorted((r for r in pool if r["task_class"] == c), key=lambda r: r["video_id"])
        rng.shuffle(group)
        k = max(1, round(len(group) * DEV_SHARE))
        out["dev"] += group[:k]
        out["train"] += group[k:]
    for name in out:
        out[name].sort(key=lambda r: (r["task_class"], r["video_id"]))
    return out


def write(manifests: dict[str, list[dict]], outdir: str) -> None:
    os.makedirs(outdir, exist_ok=True)
    cols = ["clip_id", "video_id", "split", "config", "offset", "shard", "row_in_shard", "task_class",
            "hard_negative", "human_labels"]
    for name, rows in manifests.items():
        with open(os.path.join(outdir, name + ".csv"), "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(cols)
            for r in rows:
                w.writerow([
                    "%s-%s" % (r["folder"], r["video_id"]), r["video_id"], r["split"], r["config"], r["offset"],
                    r["shard"], r["row_in_shard"], r["task_class"], int(r["task_class"] == "other" and is_speech_negative(r["labels"])), r["human_labels"],
                ])


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--index", default="data/index.csv")
    ap.add_argument("--outdir", default="data/manifests")
    a = ap.parse_args()
    rows = read_index(a.index)
    print("index:", dict(Counter((r["folder"], r["task_class"]) for r in rows)))
    m = build(rows)
    write(m, a.outdir)
    for name, rs in m.items():
        print(name, len(rs), dict(Counter(r["task_class"] for r in rs)))


if __name__ == "__main__":
    main()
