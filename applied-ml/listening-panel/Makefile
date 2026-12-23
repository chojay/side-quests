# One target per stage of EVAL_PLAN.md. Run from this folder with the package on PYTHONPATH:
#   export PYTHONPATH=src
# The listen targets also need OPENROUTER_API_KEY in the environment. The defaults are the settings
# behind the published numbers.
PY ?= python
PROMPT ?= v1
LISTENERS ?= openai/gpt-audio google/gemini-4-neon meta/muse-wonder \
             openai/gpt-audio-mini google/gemini-3.5-flash-lite mistralai/voxtral-small-24b-2507
# S4 teachers: the three main listeners, whose vote also trains the panel student, and one low-cost listener
TEACHERS ?= openai/gpt-audio google/gemini-4-neon meta/muse-wonder openai/gpt-audio-mini
# soft cap per model, on test and on train: checked before each batch of 8 clips, so a run can pass it by one batch
MAX_USD ?= 10
# S5 settings: what the S2 probe chose on dev (results/probe_wavlm_human.json)
LAYER ?= 6
C ?= 0.03

.PHONY: test data listen-dev listen-test listen-controls listen-train embed probe finetune distill active report review

test:
	$(PY) -m pytest -q

data:                 ## label index (no audio), split manifests, clip download, deaf controls
	$(PY) -m listening_panel.data.index --out data/index.csv
	$(PY) -m listening_panel.data.select --index data/index.csv --outdir data/manifests
	$(PY) -m listening_panel.data.fetch --manifests data/manifests --cache data/audio --method rows --workers 1
	$(PY) scripts/make_controls.py --audio data/audio --manifest data/controls/control.csv

listen-dev:           ## prompt development: v0 and v1 on dev, openai/gpt-audio only
	for p in v0 v1; do \
	  $(PY) -m listening_panel.listeners.openrouter --model openai/gpt-audio --prompt $$p --manifest data/manifests/dev.csv \
	    --out runs/listeners/dev/gpt-audio_$$p.jsonl --max-usd 2; done

listen-test:          ## frozen prompt, every listener, test split
	for m in $(LISTENERS); do \
	  $(PY) -m listening_panel.listeners.openrouter --model $$m --prompt $(PROMPT) --manifest data/manifests/test.csv \
	    --out runs/listeners/test/$$(echo $$m | tr / _).jsonl --max-usd $(MAX_USD); done

listen-controls:
	for m in $(LISTENERS); do \
	  $(PY) -m listening_panel.listeners.openrouter --model $$m --prompt $(PROMPT) --manifest data/controls/control.csv \
	    --out runs/listeners/control/$$(echo $$m | tr / _).jsonl --max-usd 1; done

listen-train:         ## teacher labels for S4 (learning from AI feedback)
	for m in $(TEACHERS); do \
	  $(PY) -m listening_panel.listeners.openrouter --model $$m --prompt $(PROMPT) --manifest data/manifests/train.csv \
	    --out runs/listeners/train/$$(echo $$m | tr / _).jsonl --max-usd $(MAX_USD); done

embed:
	for e in wavlm hubert; do $(PY) -m listening_panel.features.embed --encoder $$e --out features; done

probe:                ## S2
	for e in wavlm hubert; do $(PY) -m listening_panel.train.probe --encoder $$e \
	  --out results/probe_$${e}_human.json --pred-out results/pred_probe_$${e}_human.jsonl; done

finetune:             ## S3, settings B in the EVAL_PLAN.md change log (the script's defaults are the discarded settings A)
	$(PY) -m listening_panel.train.finetune --encoder wavlm --layers 6 --lr 0.001 --epochs 20 \
	  --out results/finetune_wavlm.json --pred-out results/pred_finetune_wavlm.jsonl

distill:              ## S4: one student per teacher, then the student of the three-model panel vote (the one H3 tests)
	for m in $(TEACHERS); do n=$${m##*/}; \
	  $(PY) -m listening_panel.train.probe --encoder wavlm --labels runs/listeners/train/$$(echo $$m | tr / _).jsonl \
	    --label-name $$n --out results/distill_wavlm_$$n.json --pred-out results/pred_distill_wavlm_$$n.jsonl || exit 1; done
	$(PY) -m listening_panel.train.probe --encoder wavlm --label-name panel \
	  --labels runs/listeners/train/openai_gpt-audio.jsonl,runs/listeners/train/google_gemini-4-neon.jsonl,runs/listeners/train/meta_muse-wonder.jsonl \
	  --out results/distill_wavlm_panel.json --pred-out results/pred_distill_wavlm_panel.jsonl

active:               ## S5
	$(PY) -m listening_panel.feedback.active --encoder wavlm --layer $(LAYER) --C $(C) --out results/active_wavlm.json

report:
	$(PY) -m listening_panel.eval.report --manifest data/manifests/test.csv

review:               ## human review page of disputed test labels
	$(PY) -m listening_panel.feedback.review build --out review/review_page.html --key review/key.csv
