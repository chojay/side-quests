"""Human review of disputed labels (EVAL_PLAN.md section 8): build a blind listening page, then score it.

`build` picks
  * every test clip where all main listeners agree with each other and disagree with the label, and
  * a random sample of clips where they agree with the label (the control),
shuffles them, and writes ONE self-contained HTML page (audio embedded) that shows neither the label
nor any model's answer. The reviewer picks a class or "unsure" per clip; answers stay in the browser
and are downloaded as JSON with one button.

`score` reads that JSON and reports how often the reviewer sided with the label or with the models,
in the disputed set and in the control set, and writes corrected labels for a secondary analysis.

Usage:
    python -m listening_panel.feedback.review build --manifest data/manifests/test.csv \
        --runs runs/listeners/test --audio data/audio --out review/review_page.html --key review/key.csv
    python -m listening_panel.feedback.review score --key review/key.csv --answers review/answers.json \
        --out results/human_review.json
"""
from __future__ import annotations

import argparse
import base64
import csv
import glob
import html
import json
import os
import random

from listening_panel.classes import CLASSES, DESCRIPTIONS
from listening_panel.eval.panel import load_answers

MAIN = ["openai/gpt-audio", "google/gemini-4-neon", "meta/muse-wonder"]


def pick(manifest: str, runs: str, n_control: int, seed: int):
    with open(manifest, newline="") as fh:
        rows = list(csv.DictReader(fh))
    ans = {}
    for path in glob.glob(os.path.join(runs, "*.jsonl")):
        a = load_answers(path)
        m = next(iter(a.values()))["model"]
        if m in MAIN:
            ans[m] = a
    disputed, agreeing = [], []
    for r in rows:
        labs = [ans[m].get(r["clip_id"], {}).get("label") for m in ans]
        if len(labs) == len(ans) and len(set(labs)) == 1 and labs[0] in CLASSES:
            (agreeing if labs[0] == r["task_class"] else disputed).append((r, labs[0]))
    rng = random.Random(seed)
    control = rng.sample(agreeing, min(n_control, len(agreeing)))
    items = [(r, m, "disputed") for r, m in disputed] + [(r, m, "control") for r, m in control]
    rng.shuffle(items)
    return items, sorted(ans)


def embed_audio(path: str, aac: bool):
    """WAV as is, or AAC at 48 kbps through ffmpeg (about 8x smaller, plays in every browser)."""
    if aac:
        import subprocess
        out = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-c:a", "aac", "-b:a", "48k", "-f", "adts", "-"],
                             check=True, capture_output=True).stdout
        return base64.b64encode(out).decode(), "audio/aac"
    return base64.b64encode(open(path, "rb").read()).decode(), "audio/wav"


def render_page(cards: list[tuple[str, str]], save_url: str) -> str:
    """cards = [(item id, audio src)]. With save_url, every answer is also POSTed to the server."""
    opts = CLASSES + ["unsure"]
    html_cards = []
    for iid, src in cards:
        radios = "".join('<label><input type="radio" name="%s" value="%s"> %s</label>' % (iid, o, o) for o in opts)
        html_cards.append('<div class="card" id="%s"><b>%s</b><audio controls preload="none" src="%s"></audio>'
                          '<div class="opts">%s</div></div>' % (iid, iid, html.escape(src), radios))
    legend = "".join("<li><b>%s</b>: %s</li>" % (c, html.escape(DESCRIPTIONS[c])) for c in CLASSES)
    return """<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Listening review</title><style>
body{font:15px -apple-system,Segoe UI,Helvetica,Arial,sans-serif;max-width:760px;margin:20px auto;padding:0 12px;color:#222}
.card{border:1px solid #ddd;border-radius:8px;padding:10px;margin:10px 0}.card.done{background:#f1f8f4}
audio{width:100%%;margin:6px 0}.opts label{display:inline-block;margin:4px 10px 4px 0}
#bar{position:sticky;top:0;background:#fff;padding:8px 0;border-bottom:1px solid #eee}</style></head><body>
<h2>Listening review (%d clips)</h2>
<p>Listen to each clip and pick the class of the child or infant voice you hear anywhere in it, or <b>other</b> when there is none.
Pick <b>unsure</b> when you cannot tell. Labels and model answers are hidden on purpose.</p><ul>%s</ul>
<div id="bar"><span id="count"></span> <span id="saved"></span> <button onclick="dl()">Download answers (JSON)</button></div>
%s
<script>
const KEY="listening-review-v1", SAVE=%s;let A=JSON.parse(localStorage.getItem(KEY)||"{}");
function paint(){document.querySelectorAll('.card').forEach(c=>{const v=A[c.id];if(v){c.classList.add('done');
 const r=c.querySelector('input[value="'+v+'"]');if(r)r.checked=true}});
 document.getElementById('count').textContent=Object.keys(A).length+' of %d answered'}
function save(){if(!SAVE)return;fetch(SAVE,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(A)})
 .then(r=>{document.getElementById('saved').textContent=r.ok?'(saved)':'(not saved, will retry)'})
 .catch(()=>{document.getElementById('saved').textContent='(not saved, will retry)'})}
document.addEventListener('change',e=>{if(e.target.type==='radio'){A[e.target.name]=e.target.value;
 localStorage.setItem(KEY,JSON.stringify(A));paint();save()}});
function dl(){const b=new Blob([JSON.stringify(A,null,1)],{type:'application/json'});const u=URL.createObjectURL(b);
 const l=document.createElement('a');l.href=u;l.download='answers.json';document.body.appendChild(l);l.click();l.remove()}
paint();save();</script></body></html>""" % (len(html_cards), legend, "\n".join(html_cards), json.dumps(save_url), len(html_cards))


def write_key(items, path: str) -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["item", "clip_id", "label", "models_said", "group"])
        for i, (r, m, g) in enumerate(items):
            w.writerow(["R%03d" % (i + 1), r["clip_id"], r["task_class"], m, g])


def serve(a) -> None:
    """Serve the review page: this computer only by default (--host 0.0.0.0 opens it to the local network);
    a random token is required in every URL, and answers are saved to --answers on each tap."""
    import secrets
    import subprocess
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    from urllib.parse import parse_qs, urlparse

    if not os.path.exists(a.key):
        items, models = pick(a.manifest, a.runs, a.n_control, a.seed)
        write_key(items, a.key)
        print("picked %d clips from %s" % (len(items), models))
    with open(a.key, newline="") as fh:
        key = list(csv.DictReader(fh))
    cache = os.path.join(os.path.dirname(a.key), "audio")
    os.makedirs(cache, exist_ok=True)
    for k in key:  # AAC copies named by item id only: the URL never shows the clip id
        out = os.path.join(cache, k["item"] + ".aac")
        if not os.path.exists(out):
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", os.path.join(a.audio, k["clip_id"] + ".wav"),
                            "-c:a", "aac", "-b:a", "48k", "-f", "adts", out], check=True)
    token = a.token or secrets.token_urlsafe(12)
    page = render_page([(k["item"], "/audio/%s.aac?t=%s" % (k["item"], token)) for k in key],
                       save_url="/answers?t=" + token).encode()

    class H(BaseHTTPRequestHandler):
        def _ok(self):
            return parse_qs(urlparse(self.path).query).get("t", [""])[0] == token

        def do_GET(self):
            u = urlparse(self.path)
            if not self._ok():
                self.send_error(403); return
            if u.path == "/":
                body, ctype = page, "text/html; charset=utf-8"
            elif u.path.startswith("/audio/") and u.path.endswith(".aac"):
                f = os.path.join(cache, os.path.basename(u.path))
                if not os.path.exists(f):
                    self.send_error(404); return
                body, ctype = open(f, "rb").read(), "audio/aac"
            else:
                self.send_error(404); return
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            if not self._ok() or urlparse(self.path).path != "/answers":
                self.send_error(403); return
            n = int(self.headers.get("Content-Length", "0"))
            data = json.loads(self.rfile.read(min(n, 200000)) or b"{}")
            items = {k["item"] for k in key}
            clean = {k: v for k, v in data.items() if k in items and v in CLASSES + ["unsure"]}
            tmp = a.answers + ".part"
            json.dump(clean, open(tmp, "w"), indent=1)
            os.replace(tmp, a.answers)
            self.send_response(204); self.end_headers()

        def log_message(self, fmt, *args):
            pass

    srv = ThreadingHTTPServer((a.host, a.port), H)
    print("serving %d clips on port %d; open http://<this-computer>:%d/?t=%s" % (len(key), a.port, a.port, token), flush=True)
    srv.serve_forever()


def build(a) -> None:
    items, models = pick(a.manifest, a.runs, a.n_control, a.seed)
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    write_key(items, a.key)
    cards = []
    for i, (r, _, _) in enumerate(items):
        b64, mime = embed_audio(os.path.join(a.audio, r["clip_id"] + ".wav"), a.aac)
        cards.append(("R%03d" % (i + 1), "data:%s;base64,%s" % (mime, b64)))
    page = render_page(cards, save_url="")
    open(a.out, "w").write(page)
    n_d = sum(1 for _, _, g in items if g == "disputed")
    print("review page: %d clips (%d disputed, %d control) from %s -> %s" % (len(items), n_d, len(items) - n_d, models, a.out))


def score(a) -> None:
    with open(a.key, newline="") as fh:
        key = list(csv.DictReader(fh))
    ans = json.load(open(a.answers))
    out = {}
    for g in ("disputed", "control"):
        ks = [k for k in key if k["group"] == g and ans.get(k["item"])]
        n = len(ks)
        lab = sum(ans[k["item"]] == k["label"] for k in ks)
        mod = sum(ans[k["item"]] == k["models_said"] for k in ks)
        uns = sum(ans[k["item"]] == "unsure" for k in ks)
        out[g] = {"answered": n, "sided_with_label": lab, "sided_with_models": mod, "unsure": uns,
                  "other_answer": n - lab - mod - uns if g == "disputed" else n - lab - uns}
    # which clips the counts are about, with the models' answer: eval/report.py prints them only for a run that has the same
    out["clips"] = {g: {k["clip_id"]: k["models_said"] for k in key if k["group"] == g} for g in ("disputed", "control")}
    out["corrected_labels"] = {k["clip_id"]: ans[k["item"]] for k in key
                               if ans.get(k["item"]) in CLASSES and ans[k["item"]] != k["label"]}
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    json.dump(out, open(a.out, "w"), indent=1)
    print(json.dumps({k: v for k, v in out.items() if k in ("disputed", "control")}, indent=1),
          "\ncorrected labels:", len(out["corrected_labels"]))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--manifest", default="data/manifests/test.csv")
    b.add_argument("--runs", default="runs/listeners/test")
    b.add_argument("--audio", default="data/audio")
    b.add_argument("--out", default="review/review_page.html")
    b.add_argument("--key", default="review/key.csv")
    b.add_argument("--n-control", type=int, default=30)
    b.add_argument("--seed", type=int, default=7)
    b.add_argument("--aac", action="store_true", help="embed AAC instead of WAV (needs ffmpeg)")
    v = sub.add_parser("serve")
    v.add_argument("--manifest", default="data/manifests/test.csv")
    v.add_argument("--runs", default="runs/listeners/test")
    v.add_argument("--audio", default="data/audio")
    v.add_argument("--key", default="review/key.csv")
    v.add_argument("--answers", default="review/answers.json")
    v.add_argument("--n-control", type=int, default=30)
    v.add_argument("--seed", type=int, default=7)
    v.add_argument("--host", default="127.0.0.1", help="127.0.0.1 = this computer only; 0.0.0.0 = the local network")
    v.add_argument("--port", type=int, default=8791)
    v.add_argument("--token", default="")
    s = sub.add_parser("score")
    s.add_argument("--key", default="review/key.csv")
    s.add_argument("--answers", required=True)
    s.add_argument("--out", default="results/human_review.json")
    a = ap.parse_args()
    {"build": build, "serve": serve, "score": score}[a.cmd](a)


if __name__ == "__main__":
    main()
