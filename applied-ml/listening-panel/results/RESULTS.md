# Results on the test split

381 clips: babbling 35, cry 35, laughter 49, child_speech 142, other 120.

| System | Kind | Macro-F1 [95 % CI] | Balanced acc. | Invalid | Kappa vs label | USD / 1,000 clips | Median s |
|---|---|---|---|---|---|---|---|
| meta/muse-wonder | zero-shot listener | 0.739 [0.686, 0.787] | 0.771 | 0.00 | 0.718 | 14.55 | 9.7 |
| S1v panel vote | panel vote | 0.737 [0.682, 0.788] | 0.761 | 0.00 | 0.730 | - | - |
| google/gemini-4-neon | zero-shot listener | 0.709 [0.653, 0.760] | 0.721 | 0.02 | 0.687 | 9.38 | 6.7 |
| openai/gpt-audio | zero-shot listener | 0.700 [0.643, 0.753] | 0.723 | 0.00 | 0.680 | 4.35 | 1.4 |
| openai/gpt-audio-mini | zero-shot listener | 0.616 [0.555, 0.672] | 0.652 | 0.01 | 0.581 | 0.34 | 1.4 |
| S4 WavLM probe, panel labels | trained | 0.549 [0.492, 0.602] | 0.559 | 0.00 | 0.520 | - | - |
| S2 HuBERT probe, human labels | trained | 0.542 [0.479, 0.603] | 0.520 | 0.00 | 0.471 | - | - |
| S2 WavLM probe, human labels | trained | 0.533 [0.473, 0.587] | 0.533 | 0.00 | 0.455 | - | - |
| google/gemini-3.5-flash-lite | zero-shot listener | 0.531 [0.474, 0.587] | 0.579 | 0.00 | 0.493 | 0.24 | 1.4 |
| S3 WavLM + LoRA, human labels | trained | 0.520 [0.465, 0.572] | 0.556 | 0.00 | 0.414 | - | - |
| S4 WavLM probe, gpt-audio labels | trained | 0.512 [0.453, 0.568] | 0.519 | 0.00 | 0.455 | - | - |
| S4 WavLM probe, muse-wonder labels | trained | 0.510 [0.455, 0.563] | 0.526 | 0.00 | 0.454 | - | - |
| S4 WavLM probe, gemini-4-neon labels | trained | 0.510 [0.462, 0.556] | 0.531 | 0.00 | 0.513 | - | - |
| S4 WavLM probe, gpt-audio-mini labels | trained | 0.438 [0.390, 0.487] | 0.495 | 0.00 | 0.372 | - | - |
| mistralai/voxtral-small-24b-2507 | zero-shot listener | 0.369 [0.311, 0.429] | 0.371 | 0.01 | 0.285 | 1.03 | 1.3 |
| S0 stratified random | baseline | 0.183 [0.144, 0.222] | 0.187 | 0.00 | -0.027 | - | - |
| S0 majority class | baseline | 0.109 [0.098, 0.119] | 0.200 | 0.00 | 0.000 | - | - |

## Recall per class

| System | babbling | cry | laughter | child_speech | other |
|---|---|---|---|---|---|
| meta/muse-wonder | 0.49 | 0.89 | 0.86 | 0.71 | 0.92 |
| S1v panel vote | 0.40 | 0.89 | 0.84 | 0.77 | 0.91 |
| google/gemini-4-neon | 0.40 | 0.77 | 0.88 | 0.78 | 0.78 |
| openai/gpt-audio | 0.34 | 0.83 | 0.84 | 0.73 | 0.88 |
| openai/gpt-audio-mini | 0.23 | 0.83 | 0.76 | 0.56 | 0.88 |
| S4 WavLM probe, panel labels | 0.11 | 0.54 | 0.63 | 0.65 | 0.85 |
| S2 HuBERT probe, human labels | 0.31 | 0.34 | 0.45 | 0.61 | 0.88 |
| S2 WavLM probe, human labels | 0.23 | 0.49 | 0.57 | 0.51 | 0.87 |
| google/gemini-3.5-flash-lite | 0.34 | 0.31 | 0.96 | 0.38 | 0.90 |
| S3 WavLM + LoRA, human labels | 0.34 | 0.60 | 0.76 | 0.56 | 0.53 |
| S4 WavLM probe, gpt-audio labels | 0.14 | 0.43 | 0.61 | 0.54 | 0.88 |
| S4 WavLM probe, muse-wonder labels | 0.14 | 0.51 | 0.61 | 0.52 | 0.84 |
| S4 WavLM probe, gemini-4-neon labels | 0.03 | 0.43 | 0.67 | 0.73 | 0.79 |
| S4 WavLM probe, gpt-audio-mini labels | 0.03 | 0.60 | 0.67 | 0.33 | 0.84 |
| mistralai/voxtral-small-24b-2507 | 0.09 | 0.14 | 0.35 | 0.44 | 0.84 |
| S0 stratified random | 0.14 | 0.09 | 0.02 | 0.35 | 0.33 |
| S0 majority class | 0.00 | 0.00 | 0.00 | 1.00 | 0.00 |

## Deaf controls (10 silent + 10 white-noise clips)

| Listener | Named a child class | Answers |
|---|---|---|
| google/gemini-3.5-flash-lite | 0 % | other 20 |
| google/gemini-4-neon | 15 % | babbling 1, laughter 2, other 17 |
| meta/muse-wonder | 10 % | babbling 2, other 18 |
| mistralai/voxtral-small-24b-2507 | 0 % | other 20 |
| openai/gpt-audio-mini | 0 % | other 20 |
| openai/gpt-audio | 5 % | child_speech 1, invalid 8, other 11 |

## Agreement between the main listeners (Cohen's kappa; invalid answers left out)

| Pair | Kappa |
|---|---|
| openai/gpt-audio vs google/gemini-4-neon | 0.737 |
| openai/gpt-audio vs meta/muse-wonder | 0.754 |
| google/gemini-4-neon vs meta/muse-wonder | 0.765 |

## Stated confidence against accuracy (valid answers)

| Listener | Mean stated confidence | Accuracy | Gap | ECE |
|---|---|---|---|---|
| google/gemini-3.5-flash-lite | 0.959 | 0.609 | +0.350 | 0.355 |
| google/gemini-4-neon | 0.934 | 0.770 | +0.164 | 0.164 |
| meta/muse-wonder | 0.864 | 0.790 | +0.074 | 0.074 |
| mistralai/voxtral-small-24b-2507 | 0.900 | 0.497 | +0.403 | 0.403 |
| openai/gpt-audio | 0.937 | 0.764 | +0.173 | 0.178 |
| openai/gpt-audio-mini | 0.899 | 0.688 | +0.211 | 0.211 |

## Teacher labels on the train split (for S4)

| Teacher | Said babbling | Of those, right | Babbling clips | Labels |
|---|---|---|---|---|
| google/gemini-4-neon | 20 | 14 | 30 | babbling 20, cry 40, laughter 45, child_speech 98, other 160, invalid 8 |
| meta/muse-wonder | 24 | 15 | 30 | babbling 24, cry 43, laughter 41, child_speech 79, other 184 |
| openai/gpt-audio-mini | 6 | 4 | 30 | babbling 6, cry 54, laughter 54, child_speech 53, other 201, invalid 3 |
| openai/gpt-audio | 20 | 11 | 30 | babbling 20, cry 42, laughter 48, child_speech 73, other 188 |

## Prompt development on dev

| Run | Clips | Macro-F1 | Babbling right / total |
|---|---|---|---|
| gpt-audio_v0 | 93 | 0.650 | 2 / 7 |
| gpt-audio_v1 | 93 | 0.698 | 2 / 7 |

## API spend (every logged call, repeated ones included)

| Part | Calls | USD |
|---|---|---|
| control | 160 | 0.59 |
| dev | 186 | 0.80 |
| pilot | 33 | 0.19 |
| review | 63 | 0.38 |
| test | 2558 | 11.95 |
| train | 1768 | 10.28 |
| total | | 24.18 |

## Main listeners against every model trained on human labels (paired bootstrap, macro-F1)

| Comparison | Difference [95 % CI] |
|---|---|
| openai/gpt-audio minus finetune_wavlm | +0.180 [+0.106, +0.259] |
| openai/gpt-audio minus probe_hubert_human | +0.158 [+0.079, +0.239] |
| openai/gpt-audio minus probe_wavlm_human | +0.167 [+0.092, +0.243] |
| google/gemini-4-neon minus finetune_wavlm | +0.190 [+0.119, +0.261] |
| google/gemini-4-neon minus probe_hubert_human | +0.167 [+0.092, +0.243] |
| google/gemini-4-neon minus probe_wavlm_human | +0.176 [+0.112, +0.246] |
| meta/muse-wonder minus finetune_wavlm | +0.219 [+0.147, +0.290] |
| meta/muse-wonder minus probe_hubert_human | +0.197 [+0.121, +0.270] |
| meta/muse-wonder minus probe_wavlm_human | +0.206 [+0.137, +0.277] |

## Blind label check of disputed clips by a fourth model (not a human review)

| Group | Clips | Sided with AudioSet label | Sided with the three models | Other answer |
|---|---|---|---|---|
| disputed | 33 | 8 | 24 | 1 |
| control | 30 | 29 | 29 | 1 |

## Pre-registered hypotheses

* **H1**: not supported. `{"best_listener": "meta/muse-wonder", "s2": "probe_wavlm_human", "diff": [0.20565856667581794, 0.13681462940036365, 0.2773938877226852]}`
* **H2**: not supported. `{"best_listener": "meta/muse-wonder", "diff": [-0.0018228072083523728, -0.041312225187917245, 0.03490082181075051]}`
* **H3**: supported. `{"s2": "probe_wavlm_human", "s4": "distill_wavlm_panel", "diff_s2_minus_s4": [-0.015030861239440751, -0.0705333554187577, 0.03951741533877636]}`
* **H4**: supported. `{"mean_recall": {"babbling": 0.40952380952380957, "cry": 0.8285714285714286, "laughter": 0.8571428571428572, "child_speech": 0.7394366197183099, "other": 0.8583333333333333}, "babbling_errors_to": {"cry": 27, "laughter": 14, "child_speech": 18, "other": 2, "invalid": 1}}`
* **H5**: not supported. `{"labels_to_95pct": {"random": 130, "uncertainty": 130}, "full_data_macro_f1": 0.533477069358341}`
