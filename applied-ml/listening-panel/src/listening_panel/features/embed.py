"""Frozen-encoder features: mean-pooled hidden states of every layer, for every clip.

Encoders are self-supervised speech models pretrained on unlabeled audio only (no AudioSet
labels), so the evaluation labels cannot leak in through the features:
  * wavlm  = microsoft/wavlm-base-plus
  * hubert = facebook/hubert-base-ls960 (the pretrained base, not an ASR fine-tune)

Output: one .npz per encoder and split with X (clips, layers, dim), clip_id and y.

Usage:
    python -m listening_panel.features.embed --encoder wavlm --manifests data/manifests \
        --audio data/audio --out features/
"""
from __future__ import annotations

import argparse
import csv
import gc
import os

import numpy as np

ENCODERS = {"wavlm": "microsoft/wavlm-base-plus", "hubert": "facebook/hubert-base-ls960"}


def load(name: str, device: str):
    from transformers import AutoFeatureExtractor, AutoModel

    mid = ENCODERS[name]
    fe = AutoFeatureExtractor.from_pretrained(mid)
    model = AutoModel.from_pretrained(mid).to(device).eval()
    return fe, model


def embed_clip(path: str, fe, model, device: str) -> np.ndarray:
    import soundfile as sf
    import torch

    y, sr = sf.read(path, dtype="float32")
    assert sr == 16000, path
    inp = fe(y, sampling_rate=sr, return_tensors="pt")
    with torch.no_grad():
        out = model(inp["input_values"].to(device), output_hidden_states=True)
    hs = torch.stack(out.hidden_states)[:, 0]  # layers x frames x dim
    return hs.mean(dim=1).float().cpu().numpy()


def main() -> None:
    import torch

    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--encoder", choices=sorted(ENCODERS), required=True)
    ap.add_argument("--manifests", default="data/manifests")
    ap.add_argument("--splits", nargs="+", default=["train", "dev", "test"])
    ap.add_argument("--audio", default="data/audio")
    ap.add_argument("--out", default="features")
    a = ap.parse_args()
    device = "mps" if torch.backends.mps.is_available() else ("cuda" if torch.cuda.is_available() else "cpu")
    fe, model = load(a.encoder, device)
    os.makedirs(a.out, exist_ok=True)
    for split in a.splits:
        with open(os.path.join(a.manifests, split + ".csv"), newline="") as fh:
            rows = [r for r in csv.DictReader(fh) if os.path.exists(os.path.join(a.audio, r["clip_id"] + ".wav"))]
        feats = []
        for i, r in enumerate(rows):
            feats.append(embed_clip(os.path.join(a.audio, r["clip_id"] + ".wav"), fe, model, device))
            if device == "mps" and i % 50 == 0:  # keep the MPS cache from growing clip by clip
                gc.collect()
                torch.mps.empty_cache()
        X = np.stack(feats).astype("float32")
        np.savez_compressed(os.path.join(a.out, "%s_%s.npz" % (a.encoder, split)), X=X,
                            clip_id=np.array([r["clip_id"] for r in rows]),
                            y=np.array([r["task_class"] for r in rows]))
        print(split, X.shape)


if __name__ == "__main__":
    main()
