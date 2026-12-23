"""Download the clips named in the manifests, one at a time, into a local cache.

Each clip is requested from the Hugging Face datasets-server `/rows` endpoint by its global
row offset, checked against the expected YouTube id, decoded and stored as 16 kHz mono WAV.
Audio never leaves the cache folder: the repo publishes clip ids and results, not audio.

Usage:
    python -m listening_panel.data.fetch --manifests data/manifests --cache data/audio
"""
from __future__ import annotations

import argparse
import csv
import glob
import io
import json
import os
import sys
import time
import urllib.parse
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

SR = 16000
ROWS = "https://datasets-server.huggingface.co/rows?"
UA = {"User-Agent": "listening-panel/0.1 (research evaluation script)"}


def _get(url: str, timeout: int = 90) -> bytes:
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def fetch_one(row: dict, cache: str, retries: int = 6, pace: float = 1.5) -> str:
    """Light path: one clip per request through the datasets-server, paced, with long back-off
    on HTTP 429 (the service rate-limits bursts)."""
    out = os.path.join(cache, row["clip_id"] + ".wav")
    if os.path.exists(out):
        return "cached"
    import soundfile as sf

    q = urllib.parse.urlencode({"dataset": "agkphysics/AudioSet", "config": row["config"], "split": row["split"],
                                "offset": int(row["offset"]), "length": 1})
    err = ""
    for attempt in range(retries):
        time.sleep(pace)
        try:
            d = json.loads(_get(ROWS + q))
            got = d["rows"][0]["row"]
            if got["video_id"] != row["video_id"]:
                return "MISMATCH %s != %s" % (got["video_id"], row["video_id"])
            audio = got["audio"]
            src = audio[0]["src"] if isinstance(audio, list) else audio["src"]
            y, sr = sf.read(io.BytesIO(_get(src)), dtype="float32", always_2d=True)
            _save(y, sr, out)
            return "ok"
        except urllib.error.HTTPError as ex:
            err = "HTTP %s" % ex.code
            time.sleep(60 * (attempt + 1) if ex.code == 429 else 5 * (attempt + 1))
        except Exception as ex:  # network error: back off and retry
            err = str(ex)[:160]
            time.sleep(5 * (attempt + 1))
    return "FAIL " + err


def _save(y, sr, out: str) -> None:
    import numpy as np
    import soundfile as sf
    from scipy.signal import resample_poly

    y = y.mean(axis=1) if y.ndim == 2 else y
    if sr != SR:
        g = np.gcd(int(sr), SR)
        y = resample_poly(y, SR // g, int(sr) // g).astype("float32")
    tmp = out + ".part.wav"
    sf.write(tmp, y, SR, subtype="PCM_16")
    os.replace(tmp, out)


def fetch_parquet(rows: list[dict], cache: str) -> dict[str, str]:
    """Bulk path: read only the row groups that hold wanted clips, straight from the Hub files.

    Each mirror shard has 500 clips in row groups of 100, so the shard and row group follow from
    the global offset. Only the `video_id` and `audio` columns of those row groups are transferred.
    """
    import pyarrow.parquet as pq
    import soundfile as sf
    from huggingface_hub import HfFileSystem

    fs = HfFileSystem()
    folder_of = {("balanced", "test"): "eval", ("balanced", "train"): "bal_train"}
    groups: dict[tuple, list[dict]] = {}
    status = {}
    for r in rows:
        if os.path.exists(os.path.join(cache, r["clip_id"] + ".wav")):
            status[r["clip_id"]] = "cached"
            continue
        i = int(r["row_in_shard"])
        key = (folder_of[(r["config"], r["split"])], r["shard"], i // 100)
        groups.setdefault(key, []).append(r)
    print("row groups to read:", len(groups), file=sys.stderr, flush=True)
    for n, ((folder, shard, rg), want) in enumerate(sorted(groups.items())):
        path = "datasets/agkphysics/AudioSet/data/%s/%s" % (folder, shard)
        for attempt in range(4):
            try:
                with fs.open(path, "rb", block_size=2**22) as fh:
                    tab = pq.ParquetFile(fh).read_row_group(rg, columns=["video_id", "audio"])
                break
            except Exception as ex:
                if attempt == 3:
                    for r in want:
                        status[r["clip_id"]] = "FAIL " + str(ex)[:120]
                    tab = None
                time.sleep(10 * (attempt + 1))
        if tab is None:
            continue
        vids = tab.column("video_id").to_pylist()
        audio = tab.column("audio").to_pylist()
        for r in want:
            i = int(r["row_in_shard"]) % 100
            if vids[i] != r["video_id"]:
                status[r["clip_id"]] = "MISMATCH %s" % vids[i]
                continue
            y, sr = sf.read(io.BytesIO(audio[i]["bytes"]), dtype="float32", always_2d=True)
            _save(y, sr, os.path.join(cache, r["clip_id"] + ".wav"))
            status[r["clip_id"]] = "ok"
        print("%d/%d row groups" % (n + 1, len(groups)), file=sys.stderr, flush=True)
    return status


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--manifests", default="data/manifests")
    ap.add_argument("--cache", default="data/audio")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--method", choices=["parquet", "rows"], default="parquet")
    a = ap.parse_args()
    os.makedirs(a.cache, exist_ok=True)
    rows = []
    for path in sorted(glob.glob(os.path.join(a.manifests, "*.csv"))):
        with open(path, newline="") as fh:
            rows += list(csv.DictReader(fh))
    print("clips to fetch:", len(rows), file=sys.stderr)
    status: dict[str, str] = {}
    if a.method == "parquet":
        status = fetch_parquet(rows, a.cache)
        rows = []
    with ThreadPoolExecutor(a.workers) as ex:
        for i, (row, s) in enumerate(zip(rows, ex.map(lambda r: fetch_one(r, a.cache), rows))):
            status[row["clip_id"]] = s
            if not s.startswith(("ok", "cached")):
                print(row["clip_id"], s, file=sys.stderr, flush=True)
            if i % 50 == 0:
                print("%d/%d" % (i, len(rows)), file=sys.stderr, flush=True)
    with open(os.path.join(a.cache, "_fetch_status.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["clip_id", "status"])
        w.writerows(sorted(status.items()))
    bad = [k for k, v in status.items() if not v.startswith(("ok", "cached"))]
    print("fetched %d, failed %d" % (len(status) - len(bad), len(bad)))


if __name__ == "__main__":
    main()
