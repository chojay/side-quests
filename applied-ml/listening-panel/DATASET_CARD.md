# Dataset card: five-class child vocal sounds from AudioSet

## Source and license

* **Labels and clip ids.** AudioSet: 10 s segments of YouTube videos with clip-level labels from human
  raters (Gemmeke et al., "Audio Set: An ontology and human-labeled dataset for audio events", ICASSP
  2017). [Google releases it](https://research.google.com/audioset/download.html) under
  [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/); the label names come from its ontology,
  which is [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). The MIT license of this
  repository covers the code, not these labels.
* **Changes made here.** A subset of the clips was selected, and their labels were mapped to five task
  classes. The manifests keep the original labels in `human_labels` beside the derived `task_class`.
* **Recordings.** Those licenses cover the annotations. They grant no rights in the YouTube recordings
  underneath, which stay with their uploaders or other rights holders.
* **Mirror.** Ids, labels and audio were read through the Hugging Face dataset
  [`agkphysics/AudioSet`](https://huggingface.co/datasets/agkphysics/AudioSet), a copy whose audio was
  downloaded from YouTube in March 2023. Its page is tagged CC BY 4.0 and does not address the
  copyright of the recordings.
* This repository stores **no audio**. It stores clip ids (the YouTube id and the AudioSet split),
  the AudioSet labels, the derived task labels and the systems' predictions.
  `src/listening_panel/data/fetch.py` downloads the audio for local use; check that you may use it.

## Task labels

Mapped from AudioSet labels by `src/listening_panel/classes.py`:

| Class | AudioSet label | Meaning used in the prompts |
|---|---|---|
| `babbling` | Babbling | an infant's pre-speech syllables or vocal play, no real words |
| `cry` | Baby cry, infant cry | a baby or infant crying or fussing |
| `laughter` | Baby laughter | a baby or infant laughing or giggling |
| `child_speech` | Child speech, kid speaking | a child speaking real words or sentences |
| `other` | none of the four, and none of: Children shouting, Children playing, Child singing, Whimper, Crying sobbing, Wail moan, Music for children | no child or infant voice |

Clips with two or more of the four child labels are left out. Half of the `other` clips carry adult
speech or laughter (hard negatives); the other half are any remaining sound.

## Splits

| Split | Source | babbling | cry | laughter | child_speech | other | Total |
|---|---|---|---|---|---|---|---|
| test | AudioSet eval | 35 | 35 | 49 | 142 | 120 | 381 |
| train | AudioSet balanced train | 30 | 34 | 35 | 80 | 192 | 371 |
| dev | AudioSet balanced train | 7 | 9 | 9 | 20 | 48 | 93 |

Seed 20261218. AudioSet has one clip per YouTube video, so no video is in two splits.

## Known weaknesses

* **Clip-level labels.** A label says a sound occurs somewhere in the 10 s, not that it dominates.
  An infant laugh of half a second under adult talk is still `laughter`.
* **Label noise.** AudioSet's own quality estimates vary by class; some labels are simply wrong.
  How many is not measured here: the planned human review (EVAL_PLAN.md section 8) was not done. A fourth
  model, not a person, heard the 33 test clips the models dispute and 30 controls (counts in README.md).
* **Small classes.** 35 test clips for `babbling` and `cry` give wide per-class intervals.
* **Domain.** Consumer videos uploaded to YouTube: phone microphones, music, television, adults talking
  to the child. Results do not carry over to research-grade recordings or other devices without a new test.
* **Population.** Unknown ages, languages and recording conditions; no demographic balance can be claimed.
* **Training exposure.** The zero-shot models may have seen AudioSet clips or labels during training.
  The trained baselines use encoders pretrained on unlabeled speech only.
