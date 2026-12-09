"""Compare local director models on the same held-out raw recordings.

Every model sees identical frames and identical event anchors taken from your
labels, so discovery differences cannot skew the comparison. Model load time,
per-decision inference time and peak GPU memory are reported separately from
camera tracking time.

    python benchmark_director.py cases.json out_dir \
        --model 2B=C:/models/Qwen3-VL-2B-Instruct \
        --model 4B=C:/models/Qwen3-VL-4B-Instruct \
        --model 4B-nf4=C:/models/Qwen3-VL-4B-Instruct:4bit [--tracking]

Manifest entries use the gameplay benchmark format. Mark routine moments that
the director must reject with "expect": "reject":
  {"name": "boring trade", "source": "raw/boring.mp4", "profile": "brainrot",
   "events": [{"kind": "kill", "payoff": 21.4, "expect": "reject"}]}

4-bit loading needs `bitsandbytes` in the managed Creator environment. The
default model is not changed by this script; it only reports.
"""
import os as _os
import sys as _sys
# The packaged app on PYTHONPATH must win over same-named development copies
# next to this script (Python puts the script folder first).
for _p in reversed([x for x in _os.environ.get("PYTHONPATH", "").split(_os.pathsep) if x]):
    _sys.path.insert(0, _os.path.abspath(_p))

import argparse
import json
import statistics
import subprocess
import threading
import time
from pathlib import Path

import editor157
import editor158
import semantic150
import shorts_engine as engine


class Quantized(semantic150.LocalVision):
    """LocalVision with 4-bit NF4 weights (bitsandbytes)."""

    def __init__(self, model_dir, device="cuda"):
        import torch
        from transformers import AutoProcessor, BitsAndBytesConfig, Qwen3VLForConditionalGeneration
        self.torch, self.device = torch, "cuda"
        p = Path(model_dir).resolve()
        self.processor = AutoProcessor.from_pretrained(str(p), local_files_only=True, trust_remote_code=False)
        self.model = Qwen3VLForConditionalGeneration.from_pretrained(
            str(p), local_files_only=True, trust_remote_code=False, use_safetensors=True,
            quantization_config=BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                                                   bnb_4bit_compute_dtype=torch.bfloat16),
            device_map="cuda", attn_implementation="sdpa").eval()


class GpuPoll:
    """Whole-process GPU memory from nvidia-smi (includes CUDA context)."""

    def __init__(self):
        self.peak, self.stop = 0, threading.Event()
        self.thread = threading.Thread(target=self.run, daemon=True)

    def run(self):
        while not self.stop.is_set():
            try:
                out = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                                     capture_output=True, text=True, timeout=5).stdout
                self.peak = max(self.peak, max(int(v) for v in out.split()))
            except (OSError, ValueError, subprocess.SubprocessError):
                return
            time.sleep(.25)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *_):
        self.stop.set()
        self.thread.join(timeout=2)


def windows(cases, root, ffmpeg):
    out = []
    for case in cases:
        source = (root / case["source"]).resolve()
        meta = engine.probe(source)
        for i, label in enumerate(case["events"]):
            t = float(label["payoff"])
            start, end = max(0., t - 12.), min(meta["duration"], t + 4.)
            event = {"kind": label["kind"], "t": t, "interval": [t - .4, t], "precise": True,
                     "evidence": "benchmark label"}
            times, frames = editor157.story_frames(source, start, end, [event], semantic150.sample_frames, ffmpeg,
                                                   lambda: False)
            out.append({"case": case["name"], "label": i, "source": str(source), "style": case.get("profile", "brainrot"),
                        "start": start, "end": end, "event": event, "times": times, "frames": frames,
                        "expect": label.get("expect", "accept")})
    return out


def _torch():
    try:
        import torch
        return torch if torch.cuda.is_available() else None
    except ImportError:
        return None


def evaluate(name, spec, items):
    torch = _torch()
    # Windows paths contain a drive colon; only a trailing ":4bit" selects quantization.
    path, mode = (spec[:-5], "4bit") if spec.endswith(":4bit") else (spec, "")
    if torch:
        torch.cuda.reset_peak_memory_stats()
    rows = []
    with GpuPoll() as poll:
        began = time.perf_counter()
        backend = Quantized(path) if mode == "4bit" else semantic150.LocalVision(path, "auto")
        load = time.perf_counter() - began
        try:
            for item in items:
                prompt = (editor158.PROMPT + "\nStyle: " + editor158.STYLES[item["style"]] + "\nAllowed devices: "
                          + ", ".join(sorted(editor158.DEVICES[item["style"]])) + "\nEvents: "
                          + json.dumps([{"id": 0, **{k: item["event"][k] for k in ("kind", "t", "interval", "evidence")}}]))
                began = time.perf_counter()
                raw = backend.infer(item["times"], item["frames"], prompt)
                seconds = time.perf_counter() - began
                try:
                    story = editor158.story_decision(raw, item["times"], [item["event"]], item["style"])
                    valid, error = True, None
                except (ValueError, KeyError, TypeError) as exc:
                    story, valid, error = None, False, str(exc)[:120]
                rows.append({
                    "case": item["case"], "label": item["label"], "expect": item["expect"], "seconds": round(seconds, 2),
                    "valid": valid, "error": error, "accepted": bool(story),
                    "payoff_error_seconds": round(abs(story["payoff"] - item["event"]["t"]), 2) if story else None,
                    "device": story.get("device") if story else None,
                    "concept": story.get("concept") if story else None, "raw": raw[:600],
                })
        finally:
            backend.close()
    peak = torch.cuda.max_memory_allocated() / 2 ** 30 if torch else None
    positives = [r for r in rows if r["expect"] == "accept"]
    negatives = [r for r in rows if r["expect"] == "reject"]
    times = [r["seconds"] for r in rows]
    return {
        "model": name, "path": path, "quantization": mode or "bf16/fp16",
        "load_seconds": round(load, 1),
        "inference_seconds_median": round(statistics.median(times), 2) if times else None,
        "inference_seconds_max": max(times) if times else None,
        "peak_torch_allocated_gib": round(peak, 2) if peak is not None else None,
        "peak_nvidia_smi_used_mib": poll.peak or None,
        "valid_json_rate": round(sum(r["valid"] for r in rows) / max(1, len(rows)), 3),
        "accepted_positive": f"{sum(r['accepted'] for r in positives)}/{len(positives)}",
        "rejected_routine": f"{sum(not r['accepted'] for r in negatives)}/{len(negatives)}",
        "payoff_error_median_seconds": statistics.median([r["payoff_error_seconds"] for r in positives if r["accepted"]])
        if any(r["accepted"] for r in positives) else None,
        "decisions": rows,
    }


def tracking(items):
    """Camera tracking time per window, separate from the model runtime."""
    import camera154
    out = []
    for item in items:
        if item["expect"] != "accept":
            continue
        meta = engine.probe(item["source"])
        import studio
        cfg = dict(studio.DEFAULTS, source=item["source"], start=str(item["start"]), end=str(item["end"]))
        began = time.perf_counter()
        try:
            _, review = camera154.camera(cfg, meta, threading.Event(), lambda *_: None, engine.executable("ffmpeg"),
                                         candidate={"story_events": [item["event"]]})
            status = f"{review['estimated_body_fit_percent']}% estimated body fit"
        except (ValueError, RuntimeError, OSError) as exc:
            status = "failed: " + str(exc)[:100]
        out.append({"case": item["case"], "label": item["label"], "seconds": round(time.perf_counter() - began, 2),
                    "status": status})
    return out


def markdown(report):
    lines = ["| Model | Quant | Load s | Infer s (median/max) | Peak torch GiB | Peak GPU MiB | Valid JSON | "
             "Accepted good | Rejected routine | Payoff err s |", "|" + "---|" * 10]
    for r in report["models"]:
        lines.append(f"| {r['model']} | {r['quantization']} | {r['load_seconds']} | {r['inference_seconds_median']}/"
                     f"{r['inference_seconds_max']} | {r['peak_torch_allocated_gib']} | {r['peak_nvidia_smi_used_mib']} | "
                     f"{r['valid_json_rate']} | {r['accepted_positive']} | {r['rejected_routine']} | "
                     f"{r['payoff_error_median_seconds']} |")
    if report.get("tracking"):
        secs = [t["seconds"] for t in report["tracking"]]
        lines.append(f"\nTracking (separate from model): median {statistics.median(secs):.1f} s per window, "
                     f"{sum('failed' in t['status'] for t in report['tracking'])} failed of {len(secs)}.")
    lines.append("\nRead the `concept` fields in report.json side by side: whether an idea is funny or apt is a human "
                 "judgment, not a metric.")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--model", action="append", required=True, help="NAME=PATH or NAME=PATH:4bit")
    parser.add_argument("--tracking", action="store_true")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    cases = json.loads(args.manifest.read_text(encoding="utf-8"))
    items = windows(cases, args.manifest.parent, engine.executable("ffmpeg"))
    report = {"windows": len(items), "models": []}
    for spec in args.model:
        name, _, path = spec.partition("=")
        print("Evaluating", name, flush=True)
        report["models"].append(evaluate(name, path, items))
        (args.output / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    if args.tracking:
        report["tracking"] = tracking(items)
    (args.output / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    (args.output / "report.md").write_text(markdown(report), encoding="utf-8")
    print(markdown(report))


if __name__ == "__main__":
    main()
