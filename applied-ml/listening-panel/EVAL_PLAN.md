# Evaluation plan

Written and frozen on 2026-12-18, before any model output on this data was seen. Changes after
that date are listed in the change log at the end, with the reason, so a reader can tell which
choices were made before and after the results.

## 1. Question

How well do general audio-language models, used zero-shot as "listeners", sort infant and
child vocal sounds into five classes, compared with:

1. the human labels that come with the data,
2. small models trained on a few hundred human-labeled clips, and
3. the same small models trained on the listeners' own labels instead of human labels (learning from AI feedback)?

## 2. Data

* Source: AudioSet, balanced train and eval splits, through the Hugging Face mirror
  `agkphysics/AudioSet` (labels CC BY 4.0). 10 s clips from YouTube, labeled at the clip level by human raters.
* Classes and mapping: `src/listening_panel/classes.py` (single source of truth, unit tested).
  `babbling`, `cry`, `laughter`, `child_speech`, `other`. A clip with two or more child labels is
  left out (`ambiguous`); `other` excludes child-adjacent labels and is half hard negatives
  (adult speech or laughter) and half everything else.
* Splits (`src/listening_panel/data/select.py`, seed 20261218):
  * test = every child-class clip in the AudioSet eval split + 120 `other` clips;
  * train and dev = the balanced train split, 80/20 per class, + 240 `other` clips.
  AudioSet holds one clip per video, so no video is in two splits.
* No audio is stored in this repository. The manifests list clip ids; `fetch.py` downloads the audio.

## 3. Systems

| ID | System | Trained on |
|---|---|---|
| S0 | Majority class; stratified random | nothing |
| S1 | Zero-shot listeners: `openai/gpt-audio`, `google/gemini-4-neon`, `meta/muse-wonder` | nothing (prompt only) |
| S1v | Panel vote: majority of the S1 listeners, ties to the most confident | nothing |
| S1c | Low-cost listeners: `openai/gpt-audio-mini`, `google/gemini-3.5-flash-lite`, `mistralai/voxtral-small-24b-2507` | nothing |
| S2 | Frozen self-supervised encoder + logistic-regression probe | train labels |
| S3 | Same encoder fine-tuned with LoRA adapters | train labels |
| S4 | S2 trained on a listener's labels for the train clips (AI feedback) | listener labels |
| S5 | S2 with labels requested by active learning (uncertainty) vs at random | label budget curve |

Encoders for S2 to S5 are pretrained only on unlabeled speech (WavLM Base+, HuBERT Base), never on
AudioSet labels, so the test labels cannot leak in through the encoder. The probe layer is picked on dev.

## 4. Protocol

1. Prompt development uses dev clips only, at most three prompt versions, the cheapest listener first.
   The prompt is then frozen (`prompts/`) and the frozen version is the only one run on test.
2. Every system is run on test once in its frozen configuration. A rerun on test (for example after
   an API failure) is reported in the change log.
3. Budget rule: all S1 listeners run on test; on train and dev only the listeners whose measured
   cost fits the budget run, at least the best-value one (it supplies the S4 labels).

## 5. Metrics

* Primary: macro-F1 over the five classes on test, with a 95 % percentile bootstrap interval
  (2,000 clip resamples, seed 0).
* Secondary: per-class precision, recall and F1; balanced accuracy; invalid-answer rate (refusals and
  unreadable replies count as wrong); Cohen's kappa of each listener against the labels and against
  each other; expected calibration error (probes, and listeners from their stated confidence);
  cost per 1,000 clips and median latency.
* A difference between two systems "holds" only when the 95 % paired bootstrap interval of the
  macro-F1 difference excludes zero.

## 6. Hypotheses (directional, stated before the run)

Each hypothesis has its decision rule written next to it.

* H1: the best single zero-shot listener scores below the S2 probe trained on human labels.
  Supported when the paired interval of (listener - S2) lies below zero.
* H2: the panel vote (S1v) scores above the best single listener.
  Supported when the paired interval of (S1v - best listener) lies above zero.
* H3: the probe trained on listener labels (S4) comes within 0.05 macro-F1 of the probe trained on
  human labels (S2). Supported when the point estimate of (S2 - S4) is at most 0.05; the interval is reported.
* H4: `babbling` is the hardest class for the listeners, confused mostly with `cry` and `child_speech`.
  Supported when babbling has the lowest recall averaged over the S1 listeners and those two classes
  take most of its errors.
* H5: uncertainty sampling reaches the full-data probe's macro-F1 with fewer labels than random sampling.
  Supported when the label count at which the mean curve (5 seeds) first reaches 95 % of the
  full-data macro-F1 is smaller for uncertainty sampling.

## 7. Sanity checks

* Deaf control: each listener also hears 10 silent clips and 10 white-noise clips. Naming a child class
  on these is reported as a hallucination rate.
* Answer position: the class list order is fixed in the prompt; a second order is tried on dev only if
  a listener picks the first or last class far more than the label shares.

## 8. Human review (human feedback on the labels)

AudioSet labels are clip-level and known to be noisy. A human listener reviews, blind to the label
and to the models' answers:

* every test clip where all S1 listeners agree with each other and disagree with the label, and
* a random 30 test clips where the listeners agree with the label (control).

The reviewer picks one of the five classes or "unsure". Results report the estimated label-error
rate and the metrics on the original labels (primary) and on the corrected labels (secondary).
Correcting only clips picked by the listeners favours the listeners; the control sample sizes that bias.

## 9. Limits stated up front

* Weak labels: a 10 s clip with one infant laugh is "laughter" even if most of it is adult talk.
* Domain: consumer videos uploaded to YouTube, not research-grade recordings.
* Contamination: the listeners may have seen AudioSet clips or labels in training.
* Small classes: some test classes have well under 100 clips, so per-class intervals are wide.

## 10. Out of scope

* Finer babbling subtypes (for example canonical syllables): they are labeled only in restricted corpora
  and are not attempted.
* Any use on an individual child, and any developmental screening or diagnosis.

## Change log

* 2026-12-18: plan frozen.
* 2026-12-18 (before any test run): hypotheses H1 to H5 got explicit decision rules; no data had been scored.
* 2026-12-18, prompt development on dev (93 clips, `openai/gpt-audio` only, as the protocol allows):
  v0 asked for the most prominent child sound, macro-F1 0.650. v1 asks for any child voice anywhere in
  the clip, which is what an AudioSet clip-level label means, and separates crying from whines inside
  vocal play: macro-F1 0.698. Babbling recall stayed at 2 of 7 in both. **v1 is frozen** for every
  listener; no third version was tried, to keep the 93 dev clips from being overfit.
* 2026-12-18, S3 settings chosen on dev (the plan fixed none in advance): (A) last encoder layer,
  learning rate 3e-4, 12 epochs: best dev macro-F1 0.543, still under-trained (train loss 1.60 to 1.40,
  where a five-way guess is 1.61). (B) output of layer 6, the layer the S2 probe picked on dev, learning
  rate 1e-3, 20 epochs: best dev 0.590. **B is S3.** Honest note: A's test score (0.455) had been
  printed before B was run, so this second try is not blind to test; the A-or-B choice itself used
  dev only. Both results are in `results/s3_trials/`.
* 2026-12-18: the domain line in section 9 was reworded for the public copy; the plan itself did not change.
* 2026-12-18, before any main-listener test result existed: the first S4 teacher was `openai/gpt-audio-mini`
  (best value on the pilot). After the budget was raised, all three S1 listeners also labeled the train
  split, so S4 is reported for every teacher and for the S1 panel vote. No teacher is picked by its test score.
  H3 is tested on the panel-vote student; the single-teacher students are reported without a test.
* 2026-12-19, clarifications of how the code already worked (no change to any rule or number): the panel
  vote breaks a tie by the higher summed stated confidence, then by listener order; macro-F1 counts an
  invalid answer as wrong while Cohen's kappa leaves invalid answers out; the out-of-scope line in
  section 10 was reworded for the public copy.
* 2026-12-19, section 8: the human review was not done. The owner chose to have a fourth model that is not
  in the panel, `openai/gpt-6.3-astra`, hear the same 63 clips blind with prompt v1. A model adjudication
  is not a human check and can share the panel's errors, so it is reported as counts only and no metric
  is re-scored on its labels.
* 2026-12-19, reruns on test (entry added on 2026-12-23; section 4 asks for it): the API refused 255 calls
  (HTTP 402 and 403), 80 for `google/gemini-4-neon` and 175 for `meta/muse-wonder`, and these
  were repeated. A resumed run also asks again any empty reply: 16 clips (17 calls) where
  `google/gemini-4-neon` had used up its 2,048 reply tokens without writing anything. The last reply counts.
  Scoring the first reply instead gives `google/gemini-4-neon` 0.711 rather than 0.709 and the panel vote
  0.734 rather than 0.737, and changes no hypothesis outcome. The cost per 1,000 clips counts only the last
  call of a clip; counting every paid call, `google/gemini-4-neon` comes to 10.84 USD rather than 9.38.
  The train and control clips were completed the same way.
* 2026-12-22, corrections after an outside review (no change to any rule or number): the Makefile had
  kept the settings A for S3 and a single teacher for S4; it now runs the settings B and the panel-vote
  student that the published numbers come from. When that student is missing, the report says that H3 is
  not tested; before, it tested a single-teacher student without saying so. Section 2 now says that CC BY
  4.0 covers the labels.
