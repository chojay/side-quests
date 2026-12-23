# Applied ML

Measurement projects run the way an applied-ML team would run them: the question, metrics and
decision rules are written down before any result, tuning touches a dev split only, every number on
test carries a confidence interval, and the write-up says which hypotheses failed.

| Project | What it does | Docs |
|---|---|---|
| [listening-panel/](listening-panel/) | Audio-language models used zero-shot as labelers on five fine-grained AudioSet vocal classes (babbling, crying, laughter, child speech, none), compared on public clips with small models trained on a few hundred human labels, with probes trained on the models' own labels (learning from AI feedback), an active-learning curve, deaf controls and a blind check of the disputed labels by a fourth model. | [README](listening-panel/README.md), [EVAL_PLAN](listening-panel/EVAL_PLAN.md) |
