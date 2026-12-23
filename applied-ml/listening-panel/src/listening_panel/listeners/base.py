"""Prompt rendering and answer parsing shared by every listener.

A listener is any model that takes one audio clip plus a text prompt and returns text.
Parsing is strict but forgiving about wrapping: the first JSON object in the reply is read,
the label is normalised (case, spaces, a few synonyms), and anything that does not map to
one of the five classes is kept as `invalid` so that refusals and format errors count
against the model instead of silently disappearing.
"""
from __future__ import annotations

import json
import os
import re

from listening_panel.classes import CLASSES, DESCRIPTIONS

SYNONYMS = {
    "babble": "babbling", "baby_babbling": "babbling", "vocal_play": "babbling",
    "crying": "cry", "baby_cry": "cry", "infant_cry": "cry", "fussing": "cry",
    "laugh": "laughter", "baby_laughter": "laughter", "giggle": "laughter",
    "child speech": "child_speech", "kid_speech": "child_speech",
    "none": "other", "no_child": "other", "background": "other",
}

PROMPT_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "..", "prompts")


def render_prompt(version: str = "v0") -> str:
    with open(os.path.join(PROMPT_DIR, version + ".md")) as fh:
        tmpl = fh.read()
    block = "\n".join("- %s: %s" % (c, DESCRIPTIONS[c]) for c in CLASSES)
    return tmpl.format(class_block=block, class_list=", ".join(CLASSES))


def normalise_label(raw) -> str:
    if not isinstance(raw, str):
        return "invalid"
    s = raw.strip().lower().replace("-", "_")
    s = re.sub(r"\s+", "_", s)
    if s in CLASSES:
        return s
    s2 = SYNONYMS.get(s) or SYNONYMS.get(s.replace("_", " "))
    return s2 if s2 else "invalid"


def parse_answer(text: str) -> dict:
    """Return {label, confidence, heard, valid}. Never raises."""
    out = {"label": "invalid", "confidence": None, "heard": "", "valid": False}
    if not text:
        return out
    m = re.search(r"\{.*?\}", text, flags=re.S)
    if not m:
        return out
    try:
        d = json.loads(m.group(0))
    except ValueError:
        return out
    out["label"] = normalise_label(d.get("label"))
    try:
        c = float(d.get("confidence"))
        out["confidence"] = min(max(c, 0.0), 1.0)
    except (TypeError, ValueError):
        pass
    out["heard"] = str(d.get("heard", ""))[:200]
    out["valid"] = out["label"] != "invalid"
    return out
