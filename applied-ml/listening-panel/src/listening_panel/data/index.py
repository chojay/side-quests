"""Build a label index of the AudioSet mirror without downloading any audio.

Each Parquet shard of the Hugging Face mirror `agkphysics/AudioSet` holds 500 clips in row
groups of 100. Reading only the `video_id` and `human_labels` columns over HTTP range requests
takes a few seconds per shard, so the whole balanced train split and the eval split can be
indexed in minutes. The global row offset written here is the index that the Hugging Face
datasets-server `/rows` endpoint uses, which lets `fetch.py` download single clips later.

Usage:
    python -m listening_panel.data.index --out data/index.csv
"""
from __future__ import annotations

import argparse
import csv
import os
import sys
import time

REPO = "agkphysics/AudioSet"
# Mirror folder -> (datasets-server config, split) used for the /rows endpoint.
SPLITS = {"eval": ("balanced", "test"), "bal_train": ("balanced", "train")}


def list_shards(fs, folder: str) -> list[str]:
    paths = fs.ls("datasets/%s/data/%s" % (REPO, folder), detail=False)
    return sorted(p for p in paths if p.endswith(".parquet"))


def scan(folders: list[str], out: str, retries: int = 3) -> int:
    import pyarrow.parquet as pq
    from huggingface_hub import HfFileSystem

    fs = HfFileSystem()
    rows = 0
    tmp = out + ".part"
    with open(tmp, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["folder", "config", "split", "offset", "shard", "video_id", "human_labels"])
        for folder in folders:
            config, split = SPLITS[folder]
            offset = 0
            for shard in list_shards(fs, folder):
                for attempt in range(retries):
                    try:
                        with fs.open(shard, "rb", block_size=2**20) as f:
                            tab = pq.ParquetFile(f).read(columns=["video_id", "human_labels"])
                        break
                    except Exception as ex:  # network hiccup: retry the shard
                        if attempt == retries - 1:
                            raise
                        print("retry", shard, ex, file=sys.stderr)
                        time.sleep(5 * (attempt + 1))
                vids = tab.column("video_id").to_pylist()
                labels = tab.column("human_labels").to_pylist()
                name = os.path.basename(shard)
                for i, (v, lab) in enumerate(zip(vids, labels)):
                    w.writerow([folder, config, split, offset + i, name, v, "|".join(lab)])
                offset += len(vids)
                rows += len(vids)
                print("%s %s rows=%d" % (folder, name, offset), file=sys.stderr, flush=True)
    os.replace(tmp, out)
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default="data/index.csv")
    ap.add_argument("--folders", nargs="+", default=["eval", "bal_train"], choices=sorted(SPLITS))
    a = ap.parse_args()
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    n = scan(a.folders, a.out)
    print("indexed %d clips -> %s" % (n, a.out))


if __name__ == "__main__":
    main()
