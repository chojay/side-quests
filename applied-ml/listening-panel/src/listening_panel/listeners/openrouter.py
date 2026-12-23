"""Zero-shot audio-LLM listener through the OpenRouter chat API.

One request per clip, temperature 0, the clip sent as base64 WAV (`input_audio`). Results go
to a JSONL file, one line per call (its automatic retries are not listed), so a run can stop and resume. A resumed run asks again every
clip whose call failed or came back empty, and the last line of a clip counts. Every line records the
model's raw reply, the parsed label, cost (as reported by OpenRouter) and latency. The spend
cap is soft: a clip's cost is known only after its reply, so the cap is checked before each batch
of 4 x --workers clips (8 by default) and the total can pass it by up to one batch.

The key is read from the OPENROUTER_API_KEY environment variable and never written anywhere.

Usage:
    python -m listening_panel.listeners.openrouter --model openai/gpt-audio \
        --manifest data/manifests/dev.csv --audio data/audio --prompt v0 \
        --out runs/listeners/gpt-audio_v0_dev.jsonl --max-usd 2
"""
from __future__ import annotations

import argparse
import base64
import csv
import json
import os
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from listening_panel.listeners.base import parse_answer, render_prompt

URL = "https://openrouter.ai/api/v1/chat/completions"
SYSTEM = "You can hear the attached audio clip. Always answer from what you hear."


def build_body(model: str, wav_bytes: bytes, prompt: str, max_tokens: int) -> dict:
    body = {
        "model": model,
        "temperature": 0,
        "max_tokens": max_tokens,
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": [
                {"type": "input_audio", "input_audio": {"data": base64.b64encode(wav_bytes).decode(), "format": "wav"}},
                {"type": "text", "text": prompt},
            ]},
        ],
    }
    if model.startswith("openai/gpt-audio"):
        body["modalities"] = ["text"]
    return body


def ask(model: str, key: str, wav_path: str, prompt: str, max_tokens: int, retries: int = 3) -> dict:
    with open(wav_path, "rb") as fh:
        body = build_body(model, fh.read(), prompt, max_tokens)
    req = urllib.request.Request(URL, data=json.dumps(body).encode(), headers={
        "Authorization": "Bearer " + key, "Content-Type": "application/json", "X-Title": "listening-panel"})
    err = ""
    for attempt in range(retries):
        t0 = time.time()
        try:
            with urllib.request.urlopen(req, timeout=240) as r:
                d = json.loads(r.read().decode())
            msg = d["choices"][0]["message"].get("content") or ""
            if isinstance(msg, list):
                msg = " ".join(p.get("text", "") for p in msg if isinstance(p, dict))
            usage = d.get("usage") or {}
            res = parse_answer(msg)
            res.update({"raw": msg[:600], "cost": usage.get("cost"), "latency_s": round(time.time() - t0, 2),
                        "prompt_tokens": usage.get("prompt_tokens"), "completion_tokens": usage.get("completion_tokens"),
                        "served_model": d.get("model"), "error": ""})
            return res
        except urllib.error.HTTPError as ex:
            err = "HTTP %s %s" % (ex.code, ex.read().decode()[:200])
            if ex.code in (400, 401, 402, 403):
                break  # not worth retrying: bad request, auth or out of credit
        except Exception as ex:
            err = str(ex)[:200]
        time.sleep(3 * (attempt + 1))
    return {"label": "invalid", "valid": False, "confidence": None, "heard": "", "raw": "", "cost": None,
            "latency_s": None, "error": err}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--model", required=True)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--audio", default="data/audio")
    ap.add_argument("--prompt", default="v0")
    ap.add_argument("--out", required=True)
    ap.add_argument("--max-usd", type=float, required=True, help="start no new batch of clips (4 x workers) once this much is spent")
    ap.add_argument("--limit", type=int, default=0, help="only the first N clips (pilots)")
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--max-tokens", type=int, default=2048)
    a = ap.parse_args()
    key = os.environ.get("OPENROUTER_API_KEY")
    if not key:
        sys.exit("set OPENROUTER_API_KEY")
    prompt = render_prompt(a.prompt)
    with open(a.manifest, newline="") as fh:
        rows = [r for r in csv.DictReader(fh) if os.path.exists(os.path.join(a.audio, r["clip_id"] + ".wav"))]
    if a.limit:
        rows = rows[: a.limit]
    done, spent = set(), 0.0
    if os.path.exists(a.out):
        for line in open(a.out):
            r = json.loads(line)
            spent += r.get("cost") or 0.0
            if r.get("valid") or (r.get("raw") and not r.get("error")):
                done.add(r["clip_id"])
    todo = [r for r in rows if r["clip_id"] not in done]
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    print("%s: %d clips to do, %.4f USD already spent" % (a.model, len(todo), spent), file=sys.stderr)

    def work(row):
        return row, ask(a.model, key, os.path.join(a.audio, row["clip_id"] + ".wav"), prompt, a.max_tokens)

    with open(a.out, "a") as fh, ThreadPoolExecutor(a.workers) as ex:
        for i in range(0, len(todo), a.workers * 4):
            if spent >= a.max_usd:
                print("spend cap reached: %.4f USD" % spent, file=sys.stderr)
                break
            for row, res in ex.map(work, todo[i: i + a.workers * 4]):
                res.update({"clip_id": row["clip_id"], "model": a.model, "prompt": a.prompt, "true": row["task_class"]})
                spent += res.get("cost") or 0.0
                fh.write(json.dumps(res) + "\n")
                fh.flush()
                if res["error"]:
                    print(row["clip_id"], res["error"], file=sys.stderr, flush=True)
    print("done; total spend %.4f USD" % spent)


if __name__ == "__main__":
    main()
