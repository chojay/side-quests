"""S3: fine-tune a self-supervised speech encoder with LoRA adapters and a small classification head.

Only the LoRA adapters (attention query and value projections) and the head are trained; the
encoder weights stay frozen. The epoch with the best dev macro-F1 is kept (early stopping on
dev), then scored once on test. Class-balanced loss weights offset the uneven class sizes.

Usage (the published S3; the defaults are the discarded first try, see the EVAL_PLAN.md change log):
    python -m listening_panel.train.finetune --encoder wavlm --layers 6 --lr 0.001 --epochs 20 \
        --out results/finetune_wavlm.json
"""
from __future__ import annotations

import argparse
import csv
import gc
import json
import os
import random

import numpy as np

from listening_panel.classes import CLASSES
from listening_panel.eval import metrics as M
from listening_panel.features.embed import ENCODERS

CLIP_S = 10.0
SR = 16000


def read(manifests: str, split: str, audio: str):
    import soundfile as sf

    with open(os.path.join(manifests, split + ".csv"), newline="") as fh:
        rows = [r for r in csv.DictReader(fh) if os.path.exists(os.path.join(audio, r["clip_id"] + ".wav"))]
    n = int(CLIP_S * SR)
    X = np.zeros((len(rows), n), dtype="float32")
    for i, r in enumerate(rows):
        y, _ = sf.read(os.path.join(audio, r["clip_id"] + ".wav"), dtype="float32")
        y = y[:n]
        X[i, : len(y)] = (y - y.mean()) / (y.std() + 1e-6)
    return X, [r["clip_id"] for r in rows], [CLASSES.index(r["task_class"]) for r in rows]


def main() -> None:
    import torch
    from peft import LoraConfig, get_peft_model
    from transformers import AutoModel

    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--encoder", choices=sorted(ENCODERS), default="wavlm")
    ap.add_argument("--manifests", default="data/manifests")
    ap.add_argument("--audio", default="data/audio")
    ap.add_argument("--out", required=True)
    ap.add_argument("--pred-out", default="")
    ap.add_argument("--epochs", type=int, default=12)
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--lr", type=float, default=3e-4)
    ap.add_argument("--rank", type=int, default=8)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--layers", type=int, default=0,
                    help="keep only the first N transformer layers (0 = all); the probe picks this layer on dev")
    a = ap.parse_args()
    torch.manual_seed(a.seed); random.seed(a.seed); np.random.seed(a.seed)
    device = "mps" if torch.backends.mps.is_available() else ("cuda" if torch.cuda.is_available() else "cpu")

    Xtr, _, ytr = read(a.manifests, "train", a.audio)
    Xdv, _, ydv = read(a.manifests, "dev", a.audio)
    Xte, idte, yte = read(a.manifests, "test", a.audio)

    enc = AutoModel.from_pretrained(ENCODERS[a.encoder])
    if a.layers:  # read the representation the dev-selected probe used: output of layer N
        enc.encoder.layers = enc.encoder.layers[: a.layers]
        enc.config.num_hidden_layers = a.layers
    enc = get_peft_model(enc, LoraConfig(r=a.rank, lora_alpha=2 * a.rank, lora_dropout=0.1,
                                         target_modules=["q_proj", "v_proj"]))
    head = torch.nn.Sequential(torch.nn.Dropout(0.2), torch.nn.Linear(enc.config.hidden_size, len(CLASSES)))
    enc.to(device); head.to(device)
    counts = np.bincount(ytr, minlength=len(CLASSES))
    w = torch.tensor(len(ytr) / (len(CLASSES) * np.maximum(counts, 1)), dtype=torch.float32, device=device)
    loss_fn = torch.nn.CrossEntropyLoss(weight=w)
    params = [p for p in enc.parameters() if p.requires_grad] + list(head.parameters())
    opt = torch.optim.AdamW(params, lr=a.lr, weight_decay=0.01)

    def logits(xb):
        h = enc(xb).last_hidden_state.mean(dim=1)
        return head(h)

    def predict(X):
        enc.eval(); head.eval()
        out = []
        with torch.no_grad():
            for i in range(0, len(X), a.batch):
                out.append(torch.softmax(logits(torch.from_numpy(X[i: i + a.batch]).to(device)), -1).cpu().numpy())
        return np.concatenate(out)

    best, history, best_state = -1.0, [], None
    for ep in range(a.epochs):
        enc.train(); head.train()
        order = np.random.permutation(len(Xtr))
        total = 0.0
        for i in range(0, len(order), a.batch):
            idx = order[i: i + a.batch]
            xb = torch.from_numpy(Xtr[idx]).to(device)
            yb = torch.tensor([ytr[j] for j in idx], device=device)
            loss = loss_fn(logits(xb), yb)
            opt.zero_grad(); loss.backward(); opt.step()
            total += float(loss) * len(idx)
        pdv = predict(Xdv)
        f1 = M.macro_f1([CLASSES[i] for i in ydv], [CLASSES[i] for i in pdv.argmax(1)])
        history.append({"epoch": ep + 1, "train_loss": total / len(Xtr), "dev_macro_f1": f1})
        print(history[-1], flush=True)
        if f1 > best:
            best = f1
            best_state = ({k: v.detach().cpu().clone() for k, v in enc.state_dict().items() if "lora" in k},
                          {k: v.detach().cpu().clone() for k, v in head.state_dict().items()})
        if device == "mps":
            gc.collect(); torch.mps.empty_cache()

    enc.load_state_dict({k: v.to(device) for k, v in best_state[0].items()}, strict=False)
    head.load_state_dict({k: v.to(device) for k, v in best_state[1].items()})
    pte = predict(Xte)
    yt = [CLASSES[i] for i in yte]
    pred = [CLASSES[i] for i in pte.argmax(1)]
    point, lo, hi = M.bootstrap_ci(yt, pred)
    res = {"system": "finetune_lora", "encoder": a.encoder, "rank": a.rank, "epochs": a.epochs, "seed": a.seed,
           "lr": a.lr, "layers": a.layers,
           "best_dev_macro_f1": best, "history": history, "test_macro_f1": point, "test_macro_f1_ci": [lo, hi],
           "balanced_accuracy": M.balanced_accuracy(yt, pred), "ece": M.ece(yt, pte), "per_class": M.per_class(yt, pred)}
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    json.dump(res, open(a.out, "w"), indent=1)
    if a.pred_out:
        with open(a.pred_out, "w") as fh:
            for c, t, p, pr in zip(idte, yt, pred, pte):
                fh.write(json.dumps({"clip_id": c, "true": t, "label": p, "proba": [round(float(x), 4) for x in pr]}) + "\n")
    print(json.dumps({k: v for k, v in res.items() if k not in ("per_class", "history")}, indent=1))


if __name__ == "__main__":
    main()
