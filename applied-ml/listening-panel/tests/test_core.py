"""Unit tests for the parts that decide what is measured: label mapping, answer parsing, metrics."""
import csv
import json
import os

import numpy as np
import pytest

from listening_panel.classes import CLASSES, task_class, is_speech_negative
from listening_panel.listeners.base import normalise_label, parse_answer, render_prompt
from listening_panel.eval import metrics as M


# ---- label mapping --------------------------------------------------------------------------

@pytest.mark.parametrize("labels,expected", [
    (["Babbling", "Speech"], "babbling"),
    (["Baby cry, infant cry", "Crying, sobbing"], "cry"),
    (["Baby laughter"], "laughter"),
    (["Child speech, kid speaking", "Speech"], "child_speech"),
    (["Babbling", "Baby laughter"], "ambiguous"),
    (["Speech", "Male speech, man speaking"], "other"),
    (["Children playing", "Speech"], "blocked"),
    (["Whimper"], "blocked"),
    (["Music"], "other"),
    ([], "other"),
])
def test_task_class(labels, expected):
    assert task_class(labels) == expected


def test_hard_negative():
    assert is_speech_negative(["Female speech, woman speaking"])
    assert is_speech_negative(["Laughter", "Chuckle, chortle"])
    assert not is_speech_negative(["Dog", "Bark"])


# ---- answer parsing --------------------------------------------------------------------------

def test_parse_plain_json():
    r = parse_answer('{"label": "babbling", "confidence": 0.8, "heard": "ba ba"}')
    assert r == {"label": "babbling", "confidence": 0.8, "heard": "ba ba", "valid": True}


def test_parse_wrapped_and_synonym():
    r = parse_answer('Sure!\n```json\n{"label": "Crying", "confidence": "0.6", "heard": "wail"}\n```')
    assert r["label"] == "cry" and r["valid"] and r["confidence"] == 0.6


def test_parse_clamps_confidence():
    assert parse_answer('{"label": "other", "confidence": 7}')["confidence"] == 1.0


@pytest.mark.parametrize("text", ["", "no json here", '{"label": "dog"}', '{"label": 3}', "{broken"])
def test_parse_invalid(text):
    r = parse_answer(text)
    assert r["label"] == "invalid" and not r["valid"]


def test_adult_speech_is_not_child_speech():
    assert normalise_label("speech") == "invalid"


def test_prompt_lists_every_class():
    p = render_prompt("v0")
    for c in CLASSES:
        assert c in p
    assert "{" in p and "class_block" not in p


# ---- metrics ---------------------------------------------------------------------------------

def test_macro_f1_perfect_and_invalid():
    y = ["babbling", "cry", "laughter", "child_speech", "other"]
    assert M.macro_f1(y, y) == 1.0
    assert M.macro_f1(y, ["invalid"] * 5) == 0.0


def test_confusion_counts_invalid_column():
    m = M.confusion(["cry", "cry"], ["cry", "invalid"])
    assert m[1, 1] == 1 and m[1, -1] == 1


def test_per_class_known_values():
    y = ["cry", "cry", "other", "other"]
    p = ["cry", "other", "other", "other"]
    pc = M.per_class(y, p)
    assert pc["cry"]["precision"] == 1.0 and pc["cry"]["recall"] == 0.5
    assert pc["other"]["precision"] == pytest.approx(2 / 3)


def test_kappa_bounds():
    a = ["cry", "other", "cry", "laughter"]
    assert M.cohen_kappa(a, a) == pytest.approx(1.0)
    assert M.cohen_kappa(a, ["other", "cry", "laughter", "cry"]) < 0.1


def test_bootstrap_contains_point():
    rng = np.random.default_rng(1)
    y = list(rng.choice(CLASSES, 200))
    p = [t if rng.random() < 0.7 else rng.choice(CLASSES) for t in y]
    point, lo, hi = M.bootstrap_ci(y, p, n=300)
    assert lo <= point <= hi and hi - lo < 0.3


def test_ece_perfectly_calibrated_is_small():
    proba = np.array([[1.0, 0, 0, 0, 0]] * 50 + [[0, 1.0, 0, 0, 0]] * 50)
    y = ["babbling"] * 50 + ["cry"] * 50
    assert M.ece(y, proba) == pytest.approx(0.0)


# ---- panel vote ------------------------------------------------------------------------------

from listening_panel.eval.panel import vote


def _a(label, conf=0.5, valid=True):
    return {"label": label, "confidence": conf, "valid": valid}


def test_vote_majority():
    assert vote([_a("cry"), _a("cry"), _a("laughter")]) == "cry"


def test_vote_tie_breaks_on_confidence_then_order():
    assert vote([_a("cry", 0.6), _a("laughter", 0.9)]) == "laughter"
    assert vote([_a("cry", 0.5), _a("laughter", 0.5)]) == "cry"


def test_vote_ignores_invalid_and_missing():
    assert vote([_a("invalid", valid=False), None, _a("other")]) == "other"
    assert vote([None, _a("x", valid=False)]) == "invalid"


# ---- H3 tests the panel student only ---------------------------------------------------------

from listening_panel.eval.report import panel_student


def test_h3_never_falls_back_to_a_single_teacher():
    assert panel_student(["probe_wavlm_human", "distill_wavlm_gpt-audio", "distill_wavlm_panel"]) == "distill_wavlm_panel"
    assert panel_student(["probe_wavlm_human", "distill_wavlm_gpt-audio"]) is None


# ---- the label check is printed only for the answers it was made for ------------------------

from listening_panel.eval.report import MAIN, label_check, write_markdown

IDS, LABELS = ["a", "b", "c"], ["babbling", "cry", "other"]
SAID = {m: ["cry", "cry", "other"] for m in MAIN}               # all three dispute "a" and agree with the label on "b" and "c"
COUNTS = {"answered": 1, "sided_with_label": 0, "sided_with_models": 1, "unsure": 0, "other_answer": 0}
CLIPS = {"disputed": {"a": "cry"}, "control": {"b": "cry"}}


def _printed(tmp_path, preds, **check):
    path = tmp_path / "check.json"
    path.write_text(json.dumps(dict({"disputed": COUNTS, "control": COUNTS}, **check)))
    out = {"n_test": 3, "class_counts": {}, "systems": {}, "controls": {}, "hypotheses": {}}
    write_markdown(out, str(tmp_path / "R.md"), label_check(str(path), IDS, LABELS, preds))
    text = (tmp_path / "R.md").read_text()
    assert "Blind label check" in text
    assert ("NOT SHOWN" in text) != ("| disputed | 1 |" in text)
    return "NOT SHOWN" not in text


def test_label_check_is_shown_for_its_own_run_only(tmp_path):
    assert _printed(tmp_path, SAID, clips=CLIPS)
    one = MAIN[0]
    for other in (dict(SAID, **{one: ["babbling", "cry", "other"]}),    # "a" is no longer disputed
                  dict(SAID, **{one: ["cry", "laughter", "other"]}),    # "b" is no longer a control clip
                  {m: ["laughter", "cry", "other"] for m in MAIN},      # "a" is disputed with another answer
                  {m: ["cry", "cry", "laughter"] for m in MAIN},        # "c" is disputed too
                  {m: SAID[m] for m in MAIN[:2]}, {}):                  # a main listener is missing, or all of them
        assert not _printed(tmp_path, other, clips=CLIPS)
    assert not _printed(tmp_path, SAID)                                 # a file that does not say which clips it is about


def test_no_label_check_no_section(tmp_path):
    assert label_check(str(tmp_path / "none.json"), IDS, LABELS, SAID) is None


def test_the_published_label_check_fits_the_published_answers():
    root = os.path.join(os.path.dirname(__file__), "..", "results")
    with open(os.path.join(root, "predictions_test.csv"), newline="") as fh:
        rows = list(csv.DictReader(fh))
    preds = {m: [r[m] for r in rows] for m in MAIN}
    check = label_check(os.path.join(root, "astra_adjudication.json"), [r["clip_id"] for r in rows], [r["label"] for r in rows], preds)
    assert check["fits_this_run"]
    assert [len(check["clips"][g]) for g in ("disputed", "control")] == [check[g]["answered"] for g in ("disputed", "control")] == [33, 30]
