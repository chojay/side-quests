"""Panel vote (S1v): combine several listeners' answers for the same clip.

Majority over valid answers; a tie goes to the tied label with the highest summed stated
confidence, then to the label of the listener listed first (fixed order, so the vote is
deterministic). Invalid answers do not vote; a clip with no valid answer stays invalid.
"""
from __future__ import annotations

import json
from collections import defaultdict


def load_answers(path: str) -> dict[str, dict]:
    out = {}
    for line in open(path):
        r = json.loads(line)
        out[r["clip_id"]] = r
    return out


def vote(answers: list[dict | None]) -> str:
    counts: dict[str, int] = defaultdict(int)
    conf: dict[str, float] = defaultdict(float)
    first: dict[str, int] = {}
    for i, a in enumerate(answers):
        if not a or not a.get("valid"):
            continue
        lab = a["label"]
        counts[lab] += 1
        conf[lab] += a.get("confidence") or 0.0
        first.setdefault(lab, i)
    if not counts:
        return "invalid"
    return sorted(counts, key=lambda k: (-counts[k], -conf[k], first[k]))[0]


def panel_labels(runs: list[dict[str, dict]], clip_ids: list[str]) -> list[str]:
    return [vote([r.get(c) for r in runs]) for c in clip_ids]
