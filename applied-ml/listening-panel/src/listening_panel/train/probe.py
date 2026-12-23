"""S2 and S4: logistic-regression probe on frozen-encoder features.

Model selection (layer and regularisation C) uses dev macro-F1 only. The chosen probe is
trained on the train split and scored once on test. `--labels` swaps the training targets:
`human` = the AudioSet-derived labels (S2); a listener JSONL = that listener's answers for the
same train clips (S4, learning from AI feedback). Dev selection always uses human labels, so
S2 and S4 differ only in where their training labels came from.

Usage:
    python -m listening_panel.train.probe --encoder wavlm --out results/probe_wavlm_human.json
    python -m listening_panel.train.probe --encoder wavlm --label-name gpt-audio \
        --labels runs/listeners/train/openai_gpt-audio.jsonl --out results/distill_wavlm_gpt-audio.json
"""
from __future__ import annotations

import argparse
import json
import os

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from listening_panel.classes import CLASSES
from listening_panel.eval import metrics as M

C_GRID = [0.01, 0.03, 0.1, 0.3, 1.0]


def load_split(features: str, encoder: str, split: str):
    d = np.load(os.path.join(features, "%s_%s.npz" % (encoder, split)), allow_pickle=False)
    return d["X"], list(d["clip_id"]), list(d["y"])


def listener_labels(path: str) -> dict[str, str]:
    """One listener JSONL, or several joined by commas (their panel vote is used)."""
    from listening_panel.eval.panel import load_answers, vote

    runs = [load_answers(p) for p in path.split(",")]
    ids = set().union(*runs)
    return {c: vote([r.get(c) for r in runs]) for c in ids}


def fit(X, y, C: float, seed: int = 0):
    clf = make_pipeline(StandardScaler(), LogisticRegression(C=C, max_iter=3000, random_state=seed))
    clf.fit(X, y)
    return clf


def proba_in_class_order(clf, X) -> np.ndarray:
    p = clf.predict_proba(X)
    cols = list(clf.classes_)
    out = np.zeros((len(X), len(CLASSES)))
    for j, c in enumerate(CLASSES):
        if c in cols:
            out[:, j] = p[:, cols.index(c)]
    return out


def select(Xtr, ytr, Xdv, ydv):
    """Grid over layers and C on dev macro-F1. Returns (layer, C, dev_f1, table)."""
    best, table = None, []
    for layer in range(Xtr.shape[1]):
        for C in C_GRID:
            clf = fit(Xtr[:, layer], ytr, C)
            f1 = M.macro_f1(ydv, list(clf.predict(Xdv[:, layer])))
            table.append((layer, C, f1))
            if best is None or f1 > best[2]:
                best = (layer, C, f1)
    return best[0], best[1], best[2], table


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--features", default="features")
    ap.add_argument("--encoder", default="wavlm")
    ap.add_argument("--labels", default="human",
                    help="'human', a listener JSONL for the train clips, or several JSONLs joined by commas (panel vote)")
    ap.add_argument("--label-name", default="", help="short name of the label source for the results file")
    ap.add_argument("--out", required=True)
    ap.add_argument("--pred-out", default="")
    a = ap.parse_args()
    Xtr, idtr, ytr = load_split(a.features, a.encoder, "train")
    Xdv, _, ydv = load_split(a.features, a.encoder, "dev")
    Xte, idte, yte = load_split(a.features, a.encoder, "test")
    source = "human"
    if a.labels != "human":
        lab = listener_labels(a.labels)
        keep = [i for i, c in enumerate(idtr) if lab.get(c) in CLASSES]
        Xtr, ytr = Xtr[keep], [lab[idtr[i]] for i in keep]
        source = a.label_name or os.path.basename(a.labels)
    layer, C, dev_f1, _ = select(Xtr, ytr, Xdv, ydv)
    clf = fit(Xtr[:, layer], ytr, C)
    pred = list(clf.predict(Xte[:, layer]))
    proba = proba_in_class_order(clf, Xte[:, layer])
    point, lo, hi = M.bootstrap_ci(yte, pred)
    res = {
        "system": "probe", "encoder": a.encoder, "train_labels": source, "n_train": len(ytr),
        "layer": int(layer), "C": C, "dev_macro_f1": dev_f1,
        "test_macro_f1": point, "test_macro_f1_ci": [lo, hi],
        "balanced_accuracy": M.balanced_accuracy(yte, pred), "ece": M.ece(yte, proba),
        "per_class": M.per_class(yte, pred),
    }
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    json.dump(res, open(a.out, "w"), indent=1)
    if a.pred_out:
        with open(a.pred_out, "w") as fh:
            for c, t, p, pr in zip(idte, yte, pred, proba):
                fh.write(json.dumps({"clip_id": c, "true": t, "label": p, "proba": [round(x, 4) for x in pr]}) + "\n")
    print(json.dumps({k: v for k, v in res.items() if k != "per_class"}, indent=1))


if __name__ == "__main__":
    main()
