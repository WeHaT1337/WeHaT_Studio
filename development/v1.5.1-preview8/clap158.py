"""Optional CLAP-style text-to-audio similarity for the media index.

Opt-in only. The user points the Creator at a local CLAP checkpoint folder
(for example a downloaded Hugging Face ``ClapModel``). Nothing is downloaded
by the app. If torch/transformers or the folder are missing, the index keeps
working with tags alone.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

try:
    from highlights import hidden_process
except ImportError:  # pragma: no cover
    def hidden_process():
        return {}


def settings_path(data_dir):
    return Path(data_dir) / "clap-model.json"


def configured(data_dir):
    try:
        value = json.loads(settings_path(data_dir).read_text(encoding="utf-8"))
        folder = Path(value.get("model", "")) if isinstance(value, dict) else None
        return folder if folder and folder.is_dir() and (folder / "config.json").is_file() else None
    except (OSError, ValueError):
        return None


class ClapEmbedder:
    """Lazy wrapper. Audio embeddings are computed once per file per session."""

    def __init__(self, folder, ffmpeg="ffmpeg", device=None):
        import torch
        from transformers import ClapModel, ClapProcessor
        self.torch = torch
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.model = ClapModel.from_pretrained(str(folder), local_files_only=True).to(self.device).eval()
        self.processor = ClapProcessor.from_pretrained(str(folder), local_files_only=True)
        self.ffmpeg = ffmpeg
        self.audio = {}

    def _decode(self, path):
        import numpy as np
        raw = subprocess.run([self.ffmpeg, "-nostdin", "-v", "error", "-i", str(path), "-t", "10", "-ac", "1",
                              "-ar", "48000", "-f", "f32le", "-"], capture_output=True, check=True, timeout=30,
                             **hidden_process()).stdout
        return np.frombuffer(raw, dtype="<f4")

    def attach(self, library):
        rows = [a for a in library if a["kind"] in ("sound", "music") and a["path"] not in self.audio]
        for start in range(0, len(rows), 8):
            batch = rows[start:start + 8]
            waves = [self._decode(a["path"]) for a in batch]
            inputs = self.processor(audios=waves, sampling_rate=48000, return_tensors="pt", padding=True)
            with self.torch.no_grad():
                emb = self.model.get_audio_features(**{k: v.to(self.device) for k, v in inputs.items()})
            emb = self.torch.nn.functional.normalize(emb, dim=-1).cpu()
            for asset, vector in zip(batch, emb):
                self.audio[asset["path"]] = vector

    def similarities(self, text, assets):
        known = [a for a in assets if a["path"] in self.audio]
        if not known or not text:
            return {}
        inputs = self.processor(text=[text], return_tensors="pt", padding=True)
        with self.torch.no_grad():
            t = self.model.get_text_features(**{k: v.to(self.device) for k, v in inputs.items()})
        t = self.torch.nn.functional.normalize(t, dim=-1).cpu()[0]
        # Cosine similarity mapped to 0..1 for the ranker.
        return {a["path"]: float((self.audio[a["path"]] @ t + 1) / 2) for a in known}


def load(data_dir, ffmpeg="ffmpeg"):
    folder = configured(data_dir)
    if folder is None:
        return None
    try:
        return ClapEmbedder(folder, ffmpeg)
    except Exception:  # Missing optional packages or an incompatible checkpoint.
        return None
