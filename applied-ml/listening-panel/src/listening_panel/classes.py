"""Task definition: AudioSet labels -> five child-vocalization classes.

This file is the single source of truth for the label mapping. It is pure Python with no I/O,
so the rules are unit tested (tests/test_core.py) and cannot drift between the data
selection, the listener prompts and the metrics.

Rules (fixed before any model was run; see EVAL_PLAN.md):
  * A clip belongs to a child class when it carries exactly ONE of the four target labels.
  * Clips with two or more target labels are `ambiguous` and left out of the single-label task.
  * `other` = no target label AND no label from BLOCKED (child or crying sounds that would make
    a negative clip ambiguous). Adult speech and adult laughter stay in `other` on purpose:
    they are the hard negatives for child speech and baby laughter.
"""
from __future__ import annotations

CLASSES = ["babbling", "cry", "laughter", "child_speech", "other"]

TARGET = {
    "Babbling": "babbling",
    "Baby cry, infant cry": "cry",
    "Baby laughter": "laughter",
    "Child speech, kid speaking": "child_speech",
}

# Labels that make a clip unusable as a negative (other) example.
BLOCKED = {
    "Children shouting",
    "Children playing",
    "Child singing",
    "Whimper",
    "Crying, sobbing",
    "Wail, moan",
    "Music for children",
}

# Short, plain descriptions shared by the listener prompt and the docs.
DESCRIPTIONS = {
    "babbling": "an infant's pre-speech syllables or vocal play (ba-ba, da-da, coos, squeals) with no real words",
    "cry": "a baby or infant crying or fussing",
    "laughter": "a baby or infant laughing or giggling",
    "child_speech": "a child speaking real words or sentences",
    "other": "none of the above is the main sound (adult speech, adult laughter, music, animals, noise, silence)",
}


def task_class(labels: list[str]) -> str:
    """Return one of CLASSES, or 'ambiguous' / 'blocked' for clips outside the task."""
    hits = {TARGET[x] for x in labels if x in TARGET}
    if len(hits) > 1:
        return "ambiguous"
    if len(hits) == 1:
        return hits.pop()
    if any(x in BLOCKED for x in labels):
        return "blocked"
    return "other"


def is_speech_negative(labels: list[str]) -> bool:
    """True for `other` clips that carry speech or laughter: the hard negatives."""
    return any(("speech" in x.lower()) or ("laugh" in x.lower()) or x == "Conversation" for x in labels)
