"""Choice of local director (vision) model for the Creator.

Every model is downloaded from a pinned commit and loaded with remote code
disabled. Qwen3-VL models share the existing Creator AI environment. Qwen3.5
needs a newer transformers release, so it gets its own environment and the
existing one is not modified. Speech stays where it was installed.
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import uuid
from pathlib import Path

MODELS = {
    "qwen3-vl-2b": {"repo": "Qwen/Qwen3-VL-2B-Instruct", "revision": "e2378df056d88153dc44616229fa371fcb87e236",
                    "family": "qwen3vl", "label": "Qwen3-VL 2B — fastest, lowest memory (about 4.3 GB)"},
    "qwen3-vl-4b": {"repo": "Qwen/Qwen3-VL-4B-Instruct", "revision": "ebb281ec70b05090aa6165b016eac8ec08e71b17",
                    "family": "qwen3vl", "label": "Qwen3-VL 4B — better judgement, same runtime (about 8.9 GB)"},
    "qwen3.5-4b": {"repo": "Qwen/Qwen3.5-4B", "revision": "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a",
                   "family": "qwen35", "label": "Qwen3.5 4B — strongest video understanding that fits 12 GB (about 9 GB)"},
}
DEFAULT = "qwen3-vl-2b"
# Qwen3.5 runtime: transformers 5.x on the same CUDA 12.8 torch build that supports current NVIDIA cards.
QWEN35_TRANSFORMERS = "5.27.0"
ALLOW = ["*.json", "*.safetensors", "*.txt", "*.md", "*.model", "*.jinja", "*.tiktoken"]


def _root():
    import model_runtime150
    return model_runtime150.ROOT


def registry_path():
    return _root() / "directors.json"


def registry():
    try:
        data = json.loads(registry_path().read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _save(data):
    import highlights
    highlights.atomic_json(registry_path(), data)


def _valid_vision(path):
    p = Path(path)
    return (p / "config.json").is_file() and any(p.glob("*.safetensors"))


def _inside_root(path):
    root = _root().resolve()
    try:
        return Path(path).resolve().is_relative_to(root)
    except OSError:
        return False


def installed():
    """{key: {"python", "vision"}} for models whose files are present."""
    import model_runtime150
    out = {}
    base = model_runtime150.base_configured() if hasattr(model_runtime150, "base_configured") else None
    if base and _valid_vision(base["vision"]):
        out[DEFAULT] = {"python": base["python"], "vision": base["vision"]}
    for key, row in (registry().get("installed") or {}).items():
        if key not in MODELS or not isinstance(row, dict):
            continue
        py, vision = row.get("python", ""), row.get("vision", "")
        if _inside_root(py) and _inside_root(vision) and Path(py).is_file() and _valid_vision(vision):
            out[key] = {"python": py, "vision": vision}
    return out


def active():
    key = registry().get("active", DEFAULT)
    return key if key in MODELS else DEFAULT


def apply_active(cfg):
    """Point a configured base runtime at the active director model."""
    if not cfg:
        return cfg
    key = active()
    row = installed().get(key)
    if key == DEFAULT or not row:
        return dict(cfg, director=DEFAULT if key == DEFAULT or not row else key)
    return dict(cfg, python=row["python"], vision=row["vision"], director=key)


def set_active(key):
    if key not in MODELS:
        raise ValueError("Unknown director model")
    if key not in installed():
        raise ValueError("Install that model first")
    data = registry()
    data["active"] = key
    _save(data)


def setup(key, device, cancel, progress=lambda *_: None):
    """Install (if needed) and activate a director model. Returns configured()."""
    import model_runtime150
    import ai_beta1
    if key not in MODELS:
        raise ValueError("Unknown director model")
    spec = MODELS[key]
    base = model_runtime150.base_configured()
    if not base or base["device"] != device:
        progress("Setting up the Creator AI runtime", 0)
        model_runtime150.setup(device, cancel, progress)
        base = model_runtime150.base_configured()
        if not base:
            raise RuntimeError("Creator AI runtime could not be verified")
    have = installed()
    if key in have:
        set_active(key)
        return model_runtime150.configured()
    runner = ai_beta1.Runner(cancel, lambda k, v: progress(str(v)[:180], 0))
    env_vars = os.environ.copy()
    for k in ("PYTHONHOME", "PYTHONPATH", "PIP_INDEX_URL", "PIP_EXTRA_INDEX_URL"):
        env_vars.pop(k, None)
    env_vars["PYTHONNOUSERSITE"] = "1"
    here = Path(__file__).resolve()
    if spec["family"] == "qwen3vl":
        env = Path(base["python"]).resolve().parents[1]
        python = base["python"]
        dest = env / "models" / ("vision-" + key)
        created = None
    else:
        if sys.version_info[:2] < (3, 11):
            raise RuntimeError("Qwen3.5 needs 64-bit Python 3.11 or 3.12.")
        if shutil.disk_usage(_root()).free < 20 * 1024 ** 3:
            raise OSError("Allow at least 20 GiB of free disk space for the Qwen3.5 runtime.")
        env = _root() / ("creator-q35-" + uuid.uuid4().hex)
        created = env
        progress("Creating a separate Qwen3.5 runtime (your current one is not changed)", .05)
        runner.run([ai_beta1.base_python(), "-m", "venv", env], env_vars)
        python = str(model_runtime150.python_for(env))
        pip = [python, "-m", "pip", "--isolated", "install", "--no-cache-dir"]
        progress("Installing PyTorch for the Qwen3.5 runtime", .15)
        runner.run(pip + [f"torch=={model_runtime150.TORCH}", "torchvision==0.22.1", "--index-url",
                          "https://download.pytorch.org/whl/" + ("cu128" if device == "cuda" else "cpu")], env_vars)
        progress("Installing transformers " + QWEN35_TRANSFORMERS, .35)
        runner.run(pip + [f"transformers=={QWEN35_TRANSFORMERS}", f"faster-whisper=={model_runtime150.WHISPER}",
                          "pillow<13", "numpy<3", "accelerate>=1.1"], env_vars)
        dest = env / "models" / "vision"
    try:
        progress("Downloading " + spec["repo"] + " at a pinned revision", .5)
        runner.run([python, here, "--download-one", spec["repo"], spec["revision"], dest], env_vars)
        progress("Checking the model loads", .9)
        check = ("import torch,transformers;from transformers import AutoConfig;"
                 f"c=AutoConfig.from_pretrained(r'{dest}',local_files_only=True,trust_remote_code=False);print(c.model_type)"
                 + (";assert torch.cuda.is_available()" if device == "cuda" else ""))
        runner.run([python, "-c", check], env_vars)
        if cancel():
            raise InterruptedError("Setup cancelled")
    except BaseException:
        if created:
            shutil.rmtree(created, ignore_errors=True)
        else:
            shutil.rmtree(dest, ignore_errors=True)
        raise
    data = registry()
    data.setdefault("installed", {})[key] = {"python": str(python), "vision": str(dest), "revision": spec["revision"]}
    data["active"] = key
    _save(data)
    progress("Director model ready", 1)
    return model_runtime150.configured()


def choose(parent, device):
    """Small picker window. Returns the chosen key, or None when cancelled."""
    import tkinter as tk
    from tkinter import ttk
    have, current = installed(), active()
    top = tk.Toplevel(parent)
    top.title("Director model")
    top.transient(parent)
    top.resizable(False, False)
    body = ttk.Frame(top, padding=16)
    body.pack(fill="both", expand=True)
    ttk.Label(body, text="Choose the local model that judges your clips").pack(anchor="w", pady=(0, 8))
    var = tk.StringVar(value=current if current in MODELS else DEFAULT)
    for key, spec in MODELS.items():
        state = " · active" if key == current and key in have else " · installed" if key in have else ""
        ttk.Radiobutton(body, text=spec["label"] + state, variable=var, value=key).pack(anchor="w", pady=2)
    ttk.Label(body, wraplength=560, justify="left", text=(
        "Installed models switch instantly. A new model is downloaded once from a pinned version. "
        "Qwen3.5 installs in its own runtime and needs Python 3.11 or 3.12 and about 20 GB of free disk space. "
        "Sizes are model weights; the GPU also needs room for the frames.")).pack(anchor="w", pady=(10, 4))
    result = {"key": None}
    row = ttk.Frame(body)
    row.pack(fill="x", pady=(10, 0))

    def accept():
        result["key"] = var.get()
        top.destroy()
    ttk.Button(row, text="Cancel", command=top.destroy).pack(side="right")
    ttk.Button(row, text="Continue", command=accept).pack(side="right", padx=6)
    top.grab_set()
    top.wait_window()
    return result["key"]


def download_one(repo, revision, dest):
    from huggingface_hub import snapshot_download
    snapshot_download(repo_id=repo, revision=revision, local_dir=str(dest), allow_patterns=ALLOW)
    if not _valid_vision(dest):
        raise RuntimeError("Model snapshot incomplete")


if __name__ == "__main__":
    if len(sys.argv) == 5 and sys.argv[1] == "--download-one":
        download_one(sys.argv[2], sys.argv[3], sys.argv[4])
    else:
        raise SystemExit("Unknown director operation")
