"""Score every system on test, test the pre-registered hypotheses, write tables and figures.

Inputs (all produced by the other modules):
  runs/listeners/test/<model-tag>.jsonl      frozen-prompt listener answers on test
  runs/listeners/control/<model-tag>.jsonl   the same listeners on the deaf-control clips
  results/probe_*.json, results/finetune_*.json, results/distill_*.json, results/active_*.json
  results/pred_<system>.jsonl                per-clip predictions of the trained systems
Outputs:
  results/summary.json, results/RESULTS.md, results/predictions_test.csv, docs/figures/*.png

Usage:
    python -m listening_panel.eval.report --manifest data/manifests/test.csv
"""
from __future__ import annotations

import argparse
import csv
import glob
import json
import os
import statistics

import numpy as np

from listening_panel.classes import CLASSES
from listening_panel.eval import metrics as M
from listening_panel.eval.panel import load_answers, panel_labels

MAIN = ["openai/gpt-audio", "google/gemini-4-neon", "meta/muse-wonder"]


def conf_ece(correct: list[bool], conf: list[float], bins: int = 10) -> float:
    c = np.array(conf, dtype=float)
    k = np.array(correct, dtype=float)
    edges = np.linspace(0, 1, bins + 1)
    total = 0.0
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (c > lo) & (c <= hi) if lo > 0 else (c >= lo) & (c <= hi)
        if m.any():
            total += m.mean() * abs(k[m].mean() - c[m].mean())
    return float(total)


def score(y, pred) -> dict:
    point, lo, hi = M.bootstrap_ci(y, pred)
    return {"macro_f1": point, "ci": [lo, hi], "balanced_accuracy": M.balanced_accuracy(y, pred),
            "invalid_rate": float(np.mean([p not in CLASSES for p in pred])),
            "kappa_vs_label": M.cohen_kappa(y, pred), "per_class": M.per_class(y, pred),
            "confusion": M.confusion(y, pred).tolist()}


def panel_student(names) -> str | None:
    """The student of the S1 panel vote: the only system H3 is tested on (fixed before the main
    listeners were scored). A single-teacher student is reported but never takes its place."""
    return next((k for k in names if k.startswith("distill_") and k.endswith("_panel")), None)


def label_check(path: str, ids: list[str], y: list[str], preds: dict) -> dict | None:
    """The blind label check of the disputed clips, and whether it belongs to this run; None without a file.

    Its counts hold for one set of listener answers. They belong to this run only when the main listeners
    dispute the same clips with the same answers here, and still agree with the label on the control clips.
    """
    if not os.path.exists(path):
        return None
    with open(path) as fh:
        check = json.load(fh)
    disputed, agreed = {}, {}
    if all(m in preds for m in MAIN):
        for clip, label, *said in zip(ids, y, *(preds[m] for m in MAIN)):
            if len(set(said)) == 1 and said[0] in CLASSES:
                (agreed if said[0] == label else disputed)[clip] = said[0]
    made_for = check.get("clips", {"disputed": None, "control": {}})
    check["fits_this_run"] = made_for["disputed"] == disputed and made_for["control"].items() <= agreed.items()
    return check


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--manifest", default="data/manifests/test.csv")
    ap.add_argument("--runs", default="runs/listeners")
    ap.add_argument("--results", default="results")
    ap.add_argument("--figures", default="docs/figures")
    a = ap.parse_args()

    with open(a.manifest, newline="") as fh:
        rows = list(csv.DictReader(fh))
    ids = [r["clip_id"] for r in rows]
    y = [r["task_class"] for r in rows]
    systems: dict[str, dict] = {}
    preds: dict[str, list[str]] = {}

    # S0 baselines
    preds["S0 majority class"] = [max(set(y), key=y.count)] * len(y)
    rng = np.random.default_rng(0)
    share = {c: y.count(c) / len(y) for c in CLASSES}
    preds["S0 stratified random"] = list(rng.choice(CLASSES, len(y), p=[share[c] for c in CLASSES]))

    # S1 listeners
    answers = {}
    for path in sorted(glob.glob(os.path.join(a.runs, "test", "*.jsonl"))):
        ans = load_answers(path)
        model = next(iter(ans.values()))["model"]
        answers[model] = ans
        preds[model] = [ans.get(c, {}).get("label", "invalid") for c in ids]
    for model, ans in answers.items():
        got = [ans[c] for c in ids if c in ans]
        costs = [g.get("cost") or 0.0 for g in got]
        lats = [g["latency_s"] for g in got if g.get("latency_s")]
        conf = [(g["label"] == g["true"], g["confidence"]) for g in got if g.get("valid") and g.get("confidence") is not None]
        valid = [g for g in got if g.get("valid") and g.get("confidence") is not None]
        mean_conf = float(np.mean([g["confidence"] for g in valid])) if valid else None
        acc_valid = float(np.mean([g["label"] == g["true"] for g in valid])) if valid else None
        systems[model] = {"kind": "zero-shot listener", "n_answered": len(got),
                          "mean_stated_confidence": mean_conf, "accuracy_of_valid_answers": acc_valid,
                          "usd_per_1000": 1000 * float(np.mean(costs)) if costs else None,
                          "median_latency_s": statistics.median(lats) if lats else None,
                          "confidence_ece": conf_ece([c for c, _ in conf], [p for _, p in conf]) if conf else None}
    main_present = [m for m in MAIN if m in answers]
    if len(main_present) >= 2:
        preds["S1v panel vote"] = panel_labels([answers[m] for m in main_present], ids)
        systems["S1v panel vote"] = {"kind": "panel vote", "members": main_present}

    # S2 to S4 trained systems
    for path in sorted(glob.glob(os.path.join(a.results, "pred_*.jsonl"))):
        name = os.path.basename(path)[5:-6]
        p = {json.loads(l)["clip_id"]: json.loads(l)["label"] for l in open(path)}
        preds[name] = [p.get(c, "invalid") for c in ids]
        meta = os.path.join(a.results, name + ".json")
        systems.setdefault(name, {"kind": "trained"})
        if os.path.exists(meta):
            m = json.load(open(meta))
            systems[name].update({k: m[k] for k in ("encoder", "train_labels", "layer", "C", "ece", "n_train") if k in m})

    for name, p in preds.items():
        systems.setdefault(name, {"kind": "baseline"}).update(score(y, p))

    # deaf controls
    controls = {}
    for path in sorted(glob.glob(os.path.join(a.runs, "control", "*.jsonl"))):
        ans = load_answers(path)
        model = next(iter(ans.values()))["model"]
        labs = [v["label"] for v in ans.values()]
        controls[model] = {"n": len(labs), "child_class_rate": float(np.mean([l in CLASSES[:-1] for l in labs])),
                           "labels": {l: labs.count(l) for l in sorted(set(labs))}}

    # hypotheses
    hyp = {}
    single = [m for m in answers if m in preds]
    best = max(single, key=lambda m: systems[m]["macro_f1"]) if single else None
    # S2 = the human-label probe whose encoder won on dev (model selection never looks at test)
    s2_cands = [k for k in preds if k.startswith("probe_") and k.endswith("_human")]
    s2 = max(s2_cands, key=lambda k: json.load(open(os.path.join(a.results, k + ".json")))["dev_macro_f1"]) if s2_cands else None
    s4 = panel_student(preds)
    if best and s2:
        d = M.paired_bootstrap_diff(y, preds[best], preds[s2])
        hyp["H1"] = {"best_listener": best, "s2": s2, "diff": d, "supported": d[2] < 0}
    if best and "S1v panel vote" in preds:
        d = M.paired_bootstrap_diff(y, preds["S1v panel vote"], preds[best])
        hyp["H2"] = {"best_listener": best, "diff": d, "supported": d[1] > 0}
    if s2 and s4:
        d = M.paired_bootstrap_diff(y, preds[s2], preds[s4])
        hyp["H3"] = {"s2": s2, "s4": s4, "diff_s2_minus_s4": d, "supported": d[0] <= 0.05}
    elif not s4:
        hyp["H3"] = {"supported": None, "not_tested": "the student of the panel vote is missing "
                     "(results/pred_distill_wavlm_panel.jsonl). Run `make listen-train distill`; a single-teacher "
                     "student does not take its place."}
    if main_present:
        rec = {c: float(np.mean([systems[m]["per_class"][c]["recall"] for m in main_present])) for c in CLASSES}
        bab = CLASSES.index("babbling")
        errs = np.sum([np.array(systems[m]["confusion"])[bab] for m in main_present], axis=0)
        errs[bab] = 0
        err_to = {(CLASSES + ["invalid"])[j]: int(errs[j]) for j in range(len(errs)) if errs[j]}
        top2 = sorted(err_to, key=err_to.get, reverse=True)[:2]
        hyp["H4"] = {"mean_recall": rec, "babbling_errors_to": err_to,
                     "supported": min(rec, key=rec.get) == "babbling" and set(top2) == {"cry", "child_speech"}}
    act = sorted(glob.glob(os.path.join(a.results, "active_*.json")))
    if act:
        A = json.load(open(act[0]))
        need = {}
        for s, curves in A["curves"].items():
            n = [x for x, _ in curves[0]]
            mean = np.mean([[f for _, f in c] for c in curves], axis=0)
            hit = [n[i] for i, f in enumerate(mean) if f >= 0.95 * A["full_data_macro_f1"]]
            need[s] = hit[0] if hit else None
        ok = need.get("uncertainty") is not None and (need.get("random") is None or need["uncertainty"] < need["random"])
        hyp["H5"] = {"labels_to_95pct": need, "full_data_macro_f1": A["full_data_macro_f1"], "supported": ok}

    pairwise = {}
    for i, m1 in enumerate(main_present):
        for m2 in main_present[i + 1:]:
            pairwise["%s vs %s" % (m1, m2)] = M.cohen_kappa(preds[m1], preds[m2])
    costs = {}
    for path in sorted(glob.glob(os.path.join(a.runs, "**", "*.jsonl"), recursive=True)):
        rel = os.path.relpath(path, a.runs)
        split = rel.split(os.sep)[0] if os.sep in rel else "pilot"
        lines = [json.loads(l) for l in open(path)]
        c = costs.setdefault(split, {"calls": 0, "usd": 0.0})
        c["calls"] += len(lines)
        c["usd"] += sum(r.get("cost") or 0.0 for r in lines)
    costs["total_usd"] = sum(v["usd"] for k, v in costs.items() if isinstance(v, dict))
    teachers = {}
    for path in sorted(glob.glob(os.path.join(a.runs, "train", "*.jsonl"))):
        ans = load_answers(path)
        m = next(iter(ans.values()))["model"]
        labs = [v["label"] for v in ans.values()]
        teachers[m] = {"label_counts": {c: labs.count(c) for c in CLASSES + ["invalid"]},
                       "babbling_said": labs.count("babbling"),
                       "babbling_right": sum(1 for v in ans.values() if v["label"] == "babbling" and v["true"] == "babbling"),
                       "babbling_true": sum(1 for v in ans.values() if v["true"] == "babbling")}
    devrun = {}
    for path in sorted(glob.glob(os.path.join(a.runs, "dev", "*.jsonl"))):
        ans = load_answers(path)
        yy = [v["true"] for v in ans.values()]
        pp = [v["label"] for v in ans.values()]
        devrun[os.path.basename(path)[:-6]] = {"n": len(yy), "macro_f1": M.macro_f1(yy, pp),
            "babbling_right": sum(1 for t, q in zip(yy, pp) if t == q == "babbling"), "babbling_true": yy.count("babbling")}
    human = [k for k in preds if (k.startswith("probe_") and k.endswith("_human")) or k.startswith("finetune_")]
    vs_human = {}
    for m in main_present:
        for h in human:
            vs_human["%s minus %s" % (m, h)] = M.paired_bootstrap_diff(y, preds[m], preds[h])
    os.makedirs(a.results, exist_ok=True)
    out = {"n_test": len(y), "zero_shot_minus_human_label_models": vs_human, "class_counts": {c: y.count(c) for c in CLASSES}, "systems": systems,
           "controls": controls, "hypotheses": hyp, "pairwise_kappa_main_listeners": pairwise,
           "api_costs_usd": costs, "train_teacher_labels": teachers, "dev_prompt_development": devrun}
    json.dump(out, open(os.path.join(a.results, "summary.json"), "w"), indent=1, default=float)
    with open(os.path.join(a.results, "predictions_test.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        names = list(preds)
        w.writerow(["clip_id", "youtube_id", "label"] + names)
        for i, r in enumerate(rows):
            w.writerow([r["clip_id"], r["video_id"], y[i]] + [preds[n][i] for n in names])
    write_markdown(out, os.path.join(a.results, "RESULTS.md"),
                   label_check(os.path.join(a.results, "astra_adjudication.json"), ids, y, preds))
    make_figures(out, preds, y, a.figures, act[0] if act else None)
    print(open(os.path.join(a.results, "RESULTS.md")).read())


ENCODER_NAME = {"wavlm": "WavLM", "hubert": "HuBERT"}


def display(k: str) -> str:
    """Readable system names for tables and figures; listener ids stay as provider/model."""
    parts = k.split("_")
    if k.startswith("probe_") and k.endswith("_human"):
        return "S2 %s probe, human labels" % ENCODER_NAME.get(parts[1], parts[1])
    if k.startswith("finetune_"):
        return "S3 %s + LoRA, human labels" % ENCODER_NAME.get(parts[1], parts[1])
    if k.startswith("distill_"):
        return "S4 %s probe, %s labels" % (ENCODER_NAME.get(parts[1], parts[1]), "_".join(parts[2:]))
    return k


def _fmt(x, nd=3):
    return "-" if x is None else ("%.*f" % (nd, x))


def write_markdown(out: dict, path: str, check: dict | None = None) -> None:
    S = out["systems"]
    order = sorted(S, key=lambda k: -S[k].get("macro_f1", -1))
    L = ["# Results on the test split", "",
         "%d clips: %s." % (out["n_test"], ", ".join("%s %d" % (c, n) for c, n in out["class_counts"].items())), "",
         "| System | Kind | Macro-F1 [95 % CI] | Balanced acc. | Invalid | Kappa vs label | USD / 1,000 clips | Median s |",
         "|---|---|---|---|---|---|---|---|"]
    for k in order:
        s = S[k]
        L.append("| %s | %s | %s [%s, %s] | %s | %s | %s | %s | %s |" % (
            display(k), s.get("kind", ""), _fmt(s["macro_f1"]), _fmt(s["ci"][0]), _fmt(s["ci"][1]),
            _fmt(s["balanced_accuracy"]), _fmt(s["invalid_rate"], 2), _fmt(s["kappa_vs_label"]),
            _fmt(s.get("usd_per_1000"), 2), _fmt(s.get("median_latency_s"), 1)))
    L += ["", "## Recall per class", "", "| System | " + " | ".join(CLASSES) + " |", "|---" * (len(CLASSES) + 1) + "|"]
    for k in order:
        L.append("| %s | " % display(k) + " | ".join(_fmt(S[k]["per_class"][c]["recall"], 2) for c in CLASSES) + " |")
    if out["controls"]:
        L += ["", "## Deaf controls (10 silent + 10 white-noise clips)", "", "| Listener | Named a child class | Answers |", "|---|---|---|"]
        for m, c in out["controls"].items():
            L.append("| %s | %.0f %% | %s |" % (m, 100 * c["child_class_rate"], ", ".join("%s %d" % kv for kv in c["labels"].items())))
    if out.get("pairwise_kappa_main_listeners"):
        L += ["", "## Agreement between the main listeners (Cohen's kappa; invalid answers left out)", "",
              "| Pair | Kappa |", "|---|---|"]
        L += ["| %s | %.3f |" % kv for kv in out["pairwise_kappa_main_listeners"].items()]
    lst = [k for k in S if S[k].get("mean_stated_confidence") is not None]
    if lst:
        L += ["", "## Stated confidence against accuracy (valid answers)", "",
              "| Listener | Mean stated confidence | Accuracy | Gap | ECE |", "|---|---|---|---|---|"]
        for k in sorted(lst):
            s_ = S[k]
            L.append("| %s | %.3f | %.3f | %+.3f | %s |" % (k, s_["mean_stated_confidence"], s_["accuracy_of_valid_answers"],
                     s_["mean_stated_confidence"] - s_["accuracy_of_valid_answers"], _fmt(s_.get("confidence_ece"))))
    if out.get("train_teacher_labels"):
        L += ["", "## Teacher labels on the train split (for S4)", "",
              "| Teacher | Said babbling | Of those, right | Babbling clips | Labels |", "|---|---|---|---|---|"]
        for m, t in out["train_teacher_labels"].items():
            L.append("| %s | %d | %d | %d | %s |" % (m, t["babbling_said"], t["babbling_right"], t["babbling_true"],
                     ", ".join("%s %d" % kv for kv in t["label_counts"].items() if kv[1])))
    if out.get("dev_prompt_development"):
        L += ["", "## Prompt development on dev", "", "| Run | Clips | Macro-F1 | Babbling right / total |", "|---|---|---|---|"]
        for k, d in out["dev_prompt_development"].items():
            L.append("| %s | %d | %.3f | %d / %d |" % (k, d["n"], d["macro_f1"], d["babbling_right"], d["babbling_true"]))
    if out.get("api_costs_usd"):
        c = out["api_costs_usd"]
        L += ["", "## API spend (every logged call, repeated ones included)", "", "| Part | Calls | USD |", "|---|---|---|"]
        L += ["| %s | %d | %.2f |" % (k, v["calls"], v["usd"]) for k, v in c.items() if isinstance(v, dict)]
        L.append("| total | | %.2f |" % c["total_usd"])
    if out.get("zero_shot_minus_human_label_models"):
        L += ["", "## Main listeners against every model trained on human labels (paired bootstrap, macro-F1)", "",
              "| Comparison | Difference [95 % CI] |", "|---|---|"]
        L += ["| %s | %+.3f [%+.3f, %+.3f] |" % ((k,) + tuple(v)) for k, v in out["zero_shot_minus_human_label_models"].items()]
    if check:
        L += ["", "## Blind label check of disputed clips by a fourth model (not a human review)", ""]
    if check and not check["fits_this_run"]:
        L.append("NOT SHOWN: results/astra_adjudication.json was made for other answers of the main listeners, so its "
                 "counts say nothing about this run.")
    elif check:
        L += ["| Group | Clips | Sided with AudioSet label | Sided with the three models | Other answer |", "|---|---|---|---|---|"]
        for g in ("disputed", "control"):
            v = check[g]
            L.append("| %s | %d | %d | %d | %d |" % (g, v["answered"], v["sided_with_label"], v["sided_with_models"], v["other_answer"]))
    L += ["", "## Pre-registered hypotheses", ""]
    for h, v in out["hypotheses"].items():
        if v.get("not_tested"):
            L.append("* **%s**: NOT TESTED, %s" % (h, v["not_tested"]))
            continue
        L.append("* **%s**: %s. `%s`" % (h, "supported" if v["supported"] else "not supported",
                                       json.dumps({k: v[k] for k in v if k != "supported"}, default=float)[:400]))
    open(path, "w").write("\n".join(L) + "\n")


def make_figures(out, preds, y, figdir, active_path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    check = None
    if os.environ.get("FIGCHECK_DIR"):  # optional external checker for overlapping text (not shipped)
        import sys
        sys.path.insert(0, os.environ["FIGCHECK_DIR"])
        import figcheck
        check = lambda fig, n: figcheck.report(fig, name=n, strict=True)
    os.makedirs(figdir, exist_ok=True)
    S = out["systems"]
    order = sorted(S, key=lambda k: S[k]["macro_f1"])
    kind_color = {"zero-shot listener": "#d1495b", "panel vote": "#8f2d56", "trained": "#00798c", "baseline": "#9a9a9a"}

    # 1. macro-F1 with 95 % intervals
    fig, ax = plt.subplots(figsize=(7.5, 0.38 * len(order) + 1.3))
    for i, k in enumerate(order):
        s = S[k]
        c = kind_color.get(s.get("kind"), "#555")
        ax.plot(s["ci"], [i, i], color=c, lw=2.2, solid_capstyle="round")
        ax.plot(s["macro_f1"], i, "o", color=c, ms=7)
    ax.set_yticks(range(len(order)), [display(k) for k in order])
    ax.set_xlabel("macro-F1 on test (5 classes), dot = point estimate, bar = 95 % bootstrap interval")
    ax.set_xlim(0, 1)
    ax.grid(axis="x", color="#e5e5e5")
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    handles = [plt.Line2D([], [], color=v, marker="o", lw=2, label=k) for k, v in kind_color.items()]
    ax.legend(handles=handles, loc="lower right", frameon=False, fontsize=8)
    fig.tight_layout()
    if check:
        check(fig, "macro_f1")
    fig.savefig(os.path.join(figdir, "macro_f1.png"), dpi=200, bbox_inches="tight")
    plt.close(fig)

    # 2. cost versus quality for the listeners, trained systems as reference lines
    L = [k for k in S if S[k].get("usd_per_1000") is not None]
    if L:
        from matplotlib.ticker import FuncFormatter
        fig, ax = plt.subplots(figsize=(7, 4.4))
        refs_y = [S[k]["macro_f1"] for k in S if S[k].get("kind") == "trained"]
        for k in L:
            s = S[k]
            x, y = s["usd_per_1000"], s["macro_f1"]
            ax.errorbar(x, y, yerr=[[y - s["ci"][0]], [s["ci"][1] - y]], fmt="o", color="#d1495b", ecolor="#e8a5ad", capsize=3)
            # a label to the right would cross a neighbour's error bar or a reference line: put it below
            crowded = any(x < S[j]["usd_per_1000"] < 2.5 * x and abs(S[j]["macro_f1"] - y) < 0.06 for j in L if j != k)
            on_line = any(abs(r - y) < 0.025 for r in refs_y)
            off = (6, -15) if (crowded or on_line) else (7, -3)
            ax.annotate(k.split("/")[-1], (x, y), xytext=off, textcoords="offset points", fontsize=8)
        ax.set_xscale("log")
        from matplotlib.ticker import LogLocator
        ax.xaxis.set_major_locator(LogLocator(base=10, subs=(1.0, 2.0, 5.0)))
        ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: ("$%g" % v)))
        ax.xaxis.set_minor_formatter(FuncFormatter(lambda v, _: ""))
        styles = ["--", ":", "-.", (0, (5, 2, 1, 2))]
        refs = [k for k in S if S[k].get("kind") == "trained" and (not k.startswith("distill_") or k.endswith("_panel"))]
        for i, k in enumerate(sorted(refs, key=lambda k: -S[k]["macro_f1"])):
            ax.axhline(S[k]["macro_f1"], color="#00798c", lw=1.2, ls=styles[i % len(styles)],
                       label="%s: %.2f" % (display(k), S[k]["macro_f1"]))
        lo, hi = ax.get_xlim()
        ax.set_xlim(lo / 1.5, hi * 3)
        ax.set_xlabel("USD per 1,000 ten-second clips (log scale)")
        ax.set_ylabel("macro-F1 on test")
        ax.set_ylim(0, 1)
        ax.legend(title="trained locally (no API cost)", frameon=False, fontsize=7.5, title_fontsize=8,
                  loc="upper center", bbox_to_anchor=(0.5, -0.17), ncol=2)
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
        fig.tight_layout()
        if check:
            check(fig, "cost_vs_quality")
        fig.savefig(os.path.join(figdir, "cost_vs_quality.png"), dpi=200, bbox_inches="tight")
        plt.close(fig)

    # 3. active-learning curves
    if active_path:
        A = json.load(open(active_path))
        fig, ax = plt.subplots(figsize=(6.5, 4))
        for s, col in (("random", "#9a9a9a"), ("uncertainty", "#00798c")):
            curves = A["curves"][s]
            n = [x for x, _ in curves[0]]
            F = np.array([[f for _, f in c] for c in curves])
            ax.plot(n, F.mean(0), color=col, lw=2, label="%s sampling" % s)
            ax.fill_between(n, F.min(0), F.max(0), color=col, alpha=0.15)
        ax.axhline(A["full_data_macro_f1"], color="#333", lw=1, ls="--", label="all %d train labels" % A.get("n_train", 0))
        ax.set_xlabel("human labels used for training")
        ax.set_ylabel("macro-F1 on test (mean of 5 seeds, band = min to max)")
        ax.legend(frameon=False, fontsize=8, loc="lower right")
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
        fig.tight_layout()
        if check:
            check(fig, "active_learning")
        fig.savefig(os.path.join(figdir, "active_learning.png"), dpi=200, bbox_inches="tight")
        plt.close(fig)


if __name__ == "__main__":
    main()
