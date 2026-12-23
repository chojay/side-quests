"""Metrics, all pure NumPy so they are easy to test and to read.

Primary metric (EVAL_PLAN.md): macro-F1 over the five classes, with a 95 % bootstrap
confidence interval (clip-level resampling; one clip per YouTube video in AudioSet).
Secondary: per-class precision/recall, balanced accuracy, Cohen's kappa between any two
raters (model vs label, model vs model), and expected calibration error (ECE) for models
that give probabilities.
"""
from __future__ import annotations

import numpy as np

from listening_panel.classes import CLASSES


def _idx(labels, classes=CLASSES) -> np.ndarray:
    pos = {c: i for i, c in enumerate(classes)}
    return np.array([pos.get(x, -1) for x in labels])


def confusion(y_true, y_pred, classes=CLASSES) -> np.ndarray:
    """Rows = true class, columns = predicted class. Predictions outside `classes`
    (refusals, parse errors) count as wrong for every class."""
    t, p = _idx(y_true, classes), _idx(y_pred, classes)
    k = len(classes)
    m = np.zeros((k, k + 1), dtype=int)  # last column = invalid prediction
    for a, b in zip(t, p):
        if a >= 0:
            m[a, b if b >= 0 else k] += 1
    return m


def per_class(y_true, y_pred, classes=CLASSES) -> dict[str, dict[str, float]]:
    m = confusion(y_true, y_pred, classes)
    out = {}
    for i, c in enumerate(classes):
        tp = m[i, i]
        fn = m[i].sum() - tp
        fp = m[:, i].sum() - tp
        prec = tp / (tp + fp) if tp + fp else 0.0
        rec = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
        out[c] = {"precision": prec, "recall": rec, "f1": f1, "support": int(m[i].sum())}
    return out


def macro_f1(y_true, y_pred, classes=CLASSES) -> float:
    return float(np.mean([v["f1"] for v in per_class(y_true, y_pred, classes).values()]))


def balanced_accuracy(y_true, y_pred, classes=CLASSES) -> float:
    pc = per_class(y_true, y_pred, classes)
    return float(np.mean([v["recall"] for v in pc.values() if v["support"]]))


def bootstrap_ci(y_true, y_pred, fn=macro_f1, n: int = 2000, seed: int = 0, alpha: float = 0.05):
    """Percentile bootstrap over clips. Returns (point, low, high)."""
    y_true, y_pred = np.asarray(y_true, dtype=object), np.asarray(y_pred, dtype=object)
    rng = np.random.default_rng(seed)
    stats = []
    for _ in range(n):
        i = rng.integers(0, len(y_true), len(y_true))
        stats.append(fn(list(y_true[i]), list(y_pred[i])))
    lo, hi = np.quantile(stats, [alpha / 2, 1 - alpha / 2])
    return fn(list(y_true), list(y_pred)), float(lo), float(hi)


def paired_bootstrap_diff(y_true, pred_a, pred_b, fn=macro_f1, n: int = 2000, seed: int = 0):
    """95 % interval of fn(a) - fn(b) on the same resampled clips."""
    y_true, a, b = (np.asarray(x, dtype=object) for x in (y_true, pred_a, pred_b))
    rng = np.random.default_rng(seed)
    d = []
    for _ in range(n):
        i = rng.integers(0, len(y_true), len(y_true))
        d.append(fn(list(y_true[i]), list(a[i])) - fn(list(y_true[i]), list(b[i])))
    lo, hi = np.quantile(d, [0.025, 0.975])
    return fn(list(y_true), list(a)) - fn(list(y_true), list(b)), float(lo), float(hi)


def cohen_kappa(a, b, classes=CLASSES) -> float:
    a, b = _idx(a, classes), _idx(b, classes)
    keep = (a >= 0) & (b >= 0)
    a, b = a[keep], b[keep]
    if len(a) == 0:
        return float("nan")
    k = len(classes)
    po = float(np.mean(a == b))
    pa = np.bincount(a, minlength=k) / len(a)
    pb = np.bincount(b, minlength=k) / len(b)
    pe = float(np.sum(pa * pb))
    return (po - pe) / (1 - pe) if pe < 1 else float("nan")


def ece(y_true, proba: np.ndarray, classes=CLASSES, bins: int = 10) -> float:
    """Expected calibration error of the top-class probability."""
    t = _idx(y_true, classes)
    conf = proba.max(axis=1)
    pred = proba.argmax(axis=1)
    edges = np.linspace(0, 1, bins + 1)
    total = 0.0
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (conf > lo) & (conf <= hi)
        if m.any():
            total += m.mean() * abs(float(np.mean(pred[m] == t[m])) - float(conf[m].mean()))
    return total
