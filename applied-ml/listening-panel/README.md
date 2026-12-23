# Listening Panel: audio-language models as labelers for children's sounds

Audio-language models can now listen to a clip and say what they hear. That makes them tempting as
labelers: point a frontier model at thousands of clips instead of paying people to listen. This
project measures how far that goes on one narrow, hard task, sorting short clips into infant
babbling, crying, laughter, child speech or none of these, and compares the zero-shot models with
what a few hundred human labels can train. It is set up the way an applied-ML team would run it:
the evaluation plan was frozen before any result, the prompt was tuned on a dev split only, and every
comparison carries a confidence interval.

## Result in one paragraph

On 381 test clips, three frontier audio models used zero-shot as labelers reach macro-F1 0.70 to 0.74.
Each one beats the probe chosen on dev (0.53) by 0.17 to 0.21, and every model trained on 371 human
labels by at least 0.16, with every 95 % interval above zero. The plan predicted the opposite. Babbling
has the lowest F1 for every model. The useful part for practice: a small local probe trained on the three
models' majority-vote labels instead of human labels is not distinguishable from the probe trained on
human labels (0.55 against 0.53; difference +0.015, interval -0.040 to +0.071), so the expensive models
can label once and a free local model can run after them. It still needs a small human-labeled dev set
to choose its settings.

![macro-F1 of every system on test with 95 % bootstrap intervals: the three frontier zero-shot listeners and their panel vote sit at 0.70 to 0.74, the trained probes, the students of model labels and the LoRA fine-tune at 0.44 to 0.55, the low-cost listeners spread from 0.37 to 0.62, baselines below 0.2](docs/figures/macro_f1.png)

## The task

Five classes from AudioSet (10 s YouTube clips with human clip-level labels; the labels are
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), the recordings are not covered by that):
`babbling`, `cry`, `laughter`, `child_speech` and `other` (no child voice; half of these are adult
speech or adult laughter, the hard negatives). The mapping, the splits and the known weaknesses of
the labels are in [DATASET_CARD.md](DATASET_CARD.md). Test: 381 clips from the AudioSet eval split.
Train and dev: 371 and 93 clips from the balanced train split. No audio is stored here; clip ids are.

## How the project maps onto ML practice

| Stage | Practice | Where it lives here |
|---|---|---|
| Problem framing | Write the question, metrics, decision rules and hypotheses before seeing results; log every later change | [EVAL_PLAN.md](EVAL_PLAN.md) (frozen, with a change log) |
| Data | Data card, license, leakage control, fixed seeds | [DATASET_CARD.md](DATASET_CARD.md); one clip per video, so splits are video-disjoint; encoders never trained on AudioSet labels |
| Zero-shot models as labelers | Prompt tuned on dev only, then frozen; deaf controls; cost and latency recorded next to quality | `src/listening_panel/listeners/`, `prompts/` |
| Training: transfer learning | Frozen self-supervised encoder + linear probe; parameter-efficient fine-tuning (LoRA) with early stopping on dev | `train/probe.py`, `train/finetune.py` |
| Learning from AI feedback | Train a small student on a large model's labels instead of human labels (distillation, the classifier form of RLAIF) | `train/probe.py --labels` |
| Human feedback | Active learning (which clips are worth a human label), and a blind review of the labels the models dispute (the tool is built for a human listener; this run used a fourth model instead, see Results) | `feedback/active.py`, `feedback/review.py` |
| Evaluation | Macro-F1 with bootstrap intervals, paired tests, calibration (ECE), per-class recall, inter-rater kappa | `eval/metrics.py`, `eval/report.py` |
| Responsible use | Children's audio is not redistributed; not a screening tool; third-party API terms | [RESPONSIBLE_USE.md](RESPONSIBLE_USE.md) |
| Reproducibility | One command per stage, unit tests on everything that decides a number | `Makefile`, `tests/` |

**What about RLHF?** RLHF and its cousins (DPO, RLAIF) tune a *generative* model against a reward
learned from human or AI preferences. The systems here output one of five labels, so the matching
tools are supervised learning from human labels, distillation from a stronger model's labels, active
learning to spend human labels where they matter, and calibration. Preference tuning of an open audio
model on reviewer corrections would be the next step if a generative labeler were the goal; at a few
hundred clips it would mostly fit noise, so it is not attempted.

## Results

Full tables (per-class recall, kappa, calibration, cost, deaf controls): [results/RESULTS.md](results/RESULTS.md).
Per-clip predictions of every system: [results/predictions_test.csv](results/predictions_test.csv).

| System | Macro-F1 on test [95 % CI] | USD per 1,000 clips |
|---|---|---|
| `meta/muse-wonder`, zero-shot | 0.739 [0.686, 0.787] | 14.55 |
| Panel vote of `muse-wonder`, `gemini-4-neon` and `gpt-audio` | 0.737 [0.682, 0.788] | sum of the three |
| `google/gemini-4-neon`, zero-shot | 0.709 [0.653, 0.760] | 9.38 |
| `openai/gpt-audio`, zero-shot | 0.700 [0.643, 0.753] | 4.35 |
| `openai/gpt-audio-mini`, zero-shot | 0.616 [0.555, 0.672] | 0.34 |
| WavLM probe trained on the panel's labels (S4) | 0.549 [0.492, 0.602] | local |
| WavLM probe trained on human labels (S2, chosen on dev) | 0.533 [0.473, 0.587] | local |
| WavLM + LoRA fine-tune on human labels (S3) | 0.520 [0.465, 0.572] | local |
| `google/gemini-3.5-flash-lite`, zero-shot | 0.531 [0.474, 0.587] | 0.24 |
| `mistralai/voxtral-small-24b-2507`, zero-shot | 0.369 [0.311, 0.429] | 1.03 |
| Stratified random guess | 0.183 [0.144, 0.222] | - |

### The pre-registered hypotheses

| | Hypothesis | Outcome |
|---|---|---|
| H1 | The best zero-shot model scores below the probe trained on human labels | **Not supported, reversed.** Best model minus probe: +0.21 [0.14, 0.28]. Even the weakest of the three, gpt-audio: +0.17 [0.09, 0.24]. |
| H2 | The panel vote beats the best single model | **Not supported.** -0.002 [-0.041, 0.035]. The three agree with each other (kappa 0.74 to 0.77), so they share their mistakes and a vote adds nothing. |
| H3 | A probe trained on model labels comes within 0.05 of one trained on human labels | **Supported** by the plan's rule (point estimate). Panel-label probe minus human-label probe: +0.015 [-0.040, 0.071]; the interval still allows the student to be up to 0.04 worse. Single-teacher students reach 0.44 to 0.51. |
| H4 | Babbling is the hardest class, confused mostly with crying and child speech | **Supported.** Mean babbling recall of the three: 0.41 (other classes 0.74 to 0.86). Its errors: 27 to cry, 18 to child speech, 14 to laughter. |
| H5 | Uncertainty sampling needs fewer labels than random sampling | **Not supported.** Both reach 95 % of the full-data probe at about 130 labels. |

![Cost against macro-F1 for the zero-shot listeners on a log cost axis, with the locally trained probes as horizontal reference lines at 0.52 to 0.55](docs/figures/cost_vs_quality.png)

### What else the numbers say

* **Students inherit their teacher's blind spot, amplified.** Every probe trained on a main model's
  labels, or on their vote, nearly loses babbling (recall 0.03 to 0.14, against 0.34 to 0.49 for those
  teachers). The three teachers call only 20 to 24 of the 371 train clips babbling and are right on 11
  to 15 of them (30 are babbling; table in RESULTS.md), so the student sees few and noisy babbling
  examples and learns to avoid the class. Macro-F1 hides this; per-class recall shows it.
* **Stated confidence is not equally trustworthy.** Every model states more confidence than its accuracy
  on its valid answers: by +0.07 for Muse Wonder, +0.16 for Gemini 4 Neon, +0.17 for gpt-audio and
  +0.21 to +0.40 for the low-cost models (table in RESULTS.md).
* **Deaf controls.** On 10 silent and 10 white-noise clips, Gemini 4 Neon named a child voice 3 times,
  Muse Wonder 2 times, gpt-audio once; the three low-cost models never did. On 8 of them gpt-audio gave
  no class and asked for the audio instead (raw replies are not published), which counts as wrong here
  and is the more honest failure.
* **Fine-tuning did not pay at this size.** With 371 training clips the LoRA fine-tune (0.520) did not
  beat a logistic regression on frozen features (0.533).
* **Prompt wording mattered more than expected.** Saying "any child voice anywhere in the clip", which is
  what an AudioSet clip label means, moved dev macro-F1 from 0.650 to 0.698 for gpt-audio.
* **Total API spend:** $24.18 for every logged call, repeated ones included: $11.95 on test, $10.28 for the
  train-split labels, $1.58 for dev, controls and pilots, $0.38 for the fourth-model label check
  (table in RESULTS.md).

### Label check by a fourth model (in place of the human review)

The plan's blind human review of disputed labels (EVAL_PLAN.md section 8) was not done. The owner chose
to hand the same 63 clips to a fourth model that took no part in the panel, `openai/gpt-6.3-astra`, with
the frozen prompt and no labels or answers shown: 33 clips where all three main models agree with each
other and disagree with AudioSet, and 30 control clips where they agree with AudioSet. This is a model
adjudication, not a human check, and it can share the panel's blind spots, so it is reported as counts
only; no metric is re-scored on its labels.

* **Disputed clips:** it sided with the three models on 24 of 33, with AudioSet on 8, and gave a third
  answer on 1. **Control clips:** it agreed with both on 29 of 30.
* **Where it sided with the models:** all 6 clips that AudioSet has as `other` but the models hear as child
  speech, which look like child-speech labels AudioSet left out; also 4 of 5 `child_speech` clips the
  models heard as laughter.
* **Where it sided with AudioSet:** 4 of the 5 clips AudioSet calls `babbling` and the panel calls `cry`.
  That is the panel's own blind spot (hypothesis H4), not a label error.
* So part of the gap between the models and AudioSet is likely label noise in AudioSet, and part is a
  shared model error on babbling. A human listener is still the right check; the review tool
  (`feedback/review.py build` or `serve`) is built for one. Counts and clips: `results/astra_adjudication.json`;
  `make report` prints them only when the three main models gave the same answers on those clips.

## Reproduce

```bash
pip install -e ".[train,dev]"
export PYTHONPATH=src
make test                    # unit tests: label mapping, answer parsing, metrics, panel vote
make data                    # label index (no audio download), manifests, paced clip download, deaf controls
make embed probe             # S2: features and human-label probes (Apple Silicon MPS, CUDA or CPU)
make finetune                # S3: --layers 6 --lr 0.001 --epochs 20
make active LAYER=6 C=0.03   # S5: the layer and C the S2 probe chose on dev
make listen-dev              # prompts v0 and v1 on dev, gpt-audio only
make listen-test PROMPT=v1   # S1: six zero-shot listeners on test
make listen-controls PROMPT=v1
make listen-train distill    # S4: four teachers label train; one student each, then the panel student (H3)
make report                  # results/RESULTS.md, results/summary.json, docs/figures/
```

The defaults are the settings behind the published numbers. The `listen` targets need
`OPENROUTER_API_KEY` in the environment, and they cost money (see the API spend above). The spend cap
(`MAX_USD`, 10 per model on test and on train; less on dev and the controls) is soft: a clip's cost is
known only after its reply, so the cap is checked before each batch of 8 clips and a run can pass it by
one batch.

Run again on the same features and model replies with scikit-learn 1.10.0 and numpy 2.5.5, `probe`,
`distill`, `active` and `report` return the published numbers exactly. Other versions can move single
points of the active-learning curves: with scikit-learn 1.9.1 and numpy 2.4.6, by up to 0.046 macro-F1,
while every number in RESULTS.md stayed the same. A new fine-tune or new listener calls can differ.

One result has no target: for the fourth-model label check, `feedback/review.py` picked the 63 clips and
scored the answers, but the two short file conversions between it and the listener are not included.

The label index reads only the label columns of the Parquet mirror (a few seconds per file); the
clip download is paced, because the Hugging Face row service answers bursts with HTTP 429.

## AI-assisted build notes

Built with Claude Code in the loop: it wrote the pipeline, the tests and most of the prose, and ran
the jobs. What that bought, and where it went wrong:

* **Fast:** a label index of 35,824 AudioSet clips without downloading audio (only the label columns
  of each Parquet file are read over HTTP, about 3 s per file), the five-stage pipeline, the first 30
  unit tests, and the report generator, in one evening.
* **Wrong, caught by a check:** the first bulk download assumed every Parquet file holds exactly 500
  clips. 30 of the 35,824 index rows broke that assumption. The downloader compares each clip's
  YouTube id with the manifest before it writes anything, so no clip was mislabeled; the fix carries
  the file name and row number from the index instead of computing them.
* **Wrong, caught by the service:** four parallel downloads drew HTTP 429 from the Hugging Face row
  service after about 50 clips. Paced single requests with long back-off fixed it.
* **Wrong, caught in review before any run:** the label normaliser mapped a bare "speech" answer to
  `child_speech`, so a model saying "speech" about an adult would have scored as a child. Removed, with
  a test.
* **Wrong, caught by the dev set:** the first prompt asked for the *most prominent* child sound, but an
  AudioSet label means "present somewhere in the clip". Saying so in the prompt raised dev macro-F1 from
  0.650 to 0.698 (one model, 93 clips).
* **Wrong, caught in the report:** the first hypothesis check compared against whichever probe file
  sorted first (HuBERT), not the probe chosen on dev (WavLM). It now picks by dev score, so test never
  chooses a model.
* **Wrong, caught by looking at the picture:** the cost plot placed its reference labels before the log
  axis existed, so they rendered off the canvas. The text-overlap checker cannot see that; opening the
  PNG did.
* **Human calls:** the data route (public AudioSet now, restricted corpora only with a data-use
  agreement), the budget, and the choice to run the label check with a fourth model instead of a
  human listener.

## Limits

* AudioSet labels are clip-level and noisy; one infant laugh under adult talk makes a `laughter` clip.
* `babbling` and `cry` have 35 test clips each, so their per-class numbers carry wide intervals.
* The zero-shot models may have met AudioSet during training; their scores may be optimistic.
* Consumer videos uploaded to YouTube are not research recordings; nothing here transfers to other recording
  conditions or age ranges without a new test.
* Finer babbling subtypes (for example canonical syllables) are labeled only in restricted corpora and
  are not attempted.
* H1 names the best model after seeing test scores; the claim does not rest on that choice, since the
  weakest of the three main models also beats every human-label model.
* The students (S4) still use the 93 human-labeled dev clips to pick their layer and regularisation.
* The active-learning curves are scored on test after each round; no choice was made from them.
* Model ids are provider aliases, not pinned versions, and each listener ran once at temperature 0,
  apart from calls repeated after a refusal or an empty reply (EVAL_PLAN.md change log); a provider
  update can change the numbers.
* Macro-F1 counts an invalid answer as wrong; Cohen's kappa leaves invalid answers out.
