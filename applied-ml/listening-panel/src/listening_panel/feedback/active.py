"""S5: simulated active learning on the frozen-encoder probe.

Start from a small seed set (2 clips per class), then add `step` labels per round from the
train pool, either at random or by uncertainty (smallest margin between the two most likely
classes). The AudioSet label plays the human annotator (a standard simulation). The probe's
layer and C are fixed to the values chosen for S2 on dev, so the curve measures label choice only.
Scored on test after every round; 5 seeds.

Usage:
    python -m listening_panel.feedback.active --features features --encoder wavlm \
        --layer 6 --C 0.03 --out results/active_wavlm.json
"""
from __future__ import annotations

import argparse
import json
import os

import numpy as np

from listening_panel.classes import CLASSES
from listening_panel.eval import metrics as M
from listening_panel.train.probe import fit, load_split


def run(Xtr, ytr, Xte, yte, C, strategy, seed, step=20, rounds=15):
    rng = np.random.default_rng(seed)
    ytr = np.array(ytr)
    labeled = []
    for c in CLASSES:  # seed set: 2 per class
        labeled += list(rng.choice(np.where(ytr == c)[0], 2, replace=False))
    curve = []
    for _ in range(rounds + 1):
        clf = fit(Xtr[labeled], ytr[labeled], C, seed)
        curve.append((len(labeled), M.macro_f1(yte, list(clf.predict(Xte)))))
        pool = np.setdiff1d(np.arange(len(ytr)), labeled)
        if len(pool) == 0:
            break
        k = min(step, len(pool))
        if strategy == "random":
            pick = rng.choice(pool, k, replace=False)
        else:
            p = np.sort(clf.predict_proba(Xtr[pool]), axis=1)
            margin = p[:, -1] - p[:, -2]
            pick = pool[np.argsort(margin)[:k]]
        labeled += list(pick)
    return curve


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--features", default="features")
    ap.add_argument("--encoder", default="wavlm")
    ap.add_argument("--layer", type=int, required=True)
    ap.add_argument("--C", type=float, required=True)
    ap.add_argument("--seeds", type=int, default=5)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    Xtr, _, ytr = load_split(a.features, a.encoder, "train")
    Xte, _, yte = load_split(a.features, a.encoder, "test")
    Xtr, Xte = Xtr[:, a.layer], Xte[:, a.layer]
    res = {"encoder": a.encoder, "layer": a.layer, "C": a.C, "n_train": len(ytr), "curves": {}}
    for strategy in ["random", "uncertainty"]:
        res["curves"][strategy] = [run(Xtr, ytr, Xte, yte, a.C, strategy, s) for s in range(a.seeds)]
    full = fit(Xtr, ytr, a.C)
    res["full_data_macro_f1"] = M.macro_f1(yte, list(full.predict(Xte)))
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    json.dump(res, open(a.out, "w"), indent=1)
    for s, curves in res["curves"].items():
        mean = np.mean([[f for _, f in c] for c in curves], axis=0)
        print(s, [(n, round(f, 3)) for (n, _), f in zip(curves[0], mean)])
    print("full data", round(res["full_data_macro_f1"], 3))


if __name__ == "__main__":
    main()
