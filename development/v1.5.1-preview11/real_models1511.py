"""Load a real pinned director model through Studio's loader and ask it the
real director prompt on video frames. CPU is enough; this checks loading,
the chat template (thinking off for Qwen3.5) and that the answer is valid JSON
the director can read. It does not measure editing quality.

    python real_models1511.py APP_DIR KEY WORK_DIR
"""
import json
import subprocess
import sys
import time
from pathlib import Path

app, key, work = Path(sys.argv[1]).resolve(), sys.argv[2], Path(sys.argv[3]).resolve()
sys.path.insert(0, str(app))
import director1511  # noqa: E402

SPECS = dict(director1511.MODELS)
# CI-sized stand-in for Qwen3.5-4B: same architecture and loading path, fits a CPU runner.
SPECS["qwen3.5-2b"] = {"repo": "Qwen/Qwen3.5-2B", "revision": "15852e8c16360a2fea060d615a32b45270f8a8fc", "family": "qwen35"}
spec = SPECS[key]
work.mkdir(parents=True, exist_ok=True)
model_dir = work / key
if not director1511._valid_vision(model_dir):
    director1511.download_one(spec["repo"], spec["revision"], model_dir)

import editor158  # noqa: E402
import quality151  # noqa: E402
import semantic150  # noqa: E402

video = work / "clip.mp4"
subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=640x360:r=15", "-t", "12", str(video)],
               check=True)
times, frames = semantic150.sample_frames(str(video), 0., 12., "ffmpeg", count=4)
event = {"id": 0, "kind": "fail", "t": 9.0, "interval": [8.6, 9.0], "evidence": "test"}
prompt = (editor158.PROMPT + "\nStyle: " + editor158.STYLES["brainrot"] + "\nAllowed devices: "
          + ", ".join(sorted(editor158.DEVICES["brainrot"])) + "\nEvents: " + json.dumps([event]))
began = time.perf_counter()
backend = semantic150.LocalVision(str(model_dir), "cpu")
loaded = time.perf_counter() - began
began = time.perf_counter()
raw = backend.infer(times, frames, prompt)
answered = time.perf_counter() - began
print("model_type:", backend.model_type, "| load s:", round(loaded, 1), "| answer s:", round(answered, 1))
print("raw answer:", raw[:800])
assert "<think>" not in raw, "Thinking text leaked into the answer"
decision = quality151.obj(raw)  # must be a JSON object the director can read
assert isinstance(decision, dict) and "accepted" in decision, decision
try:
    story = editor158.story_decision(raw, times, [dict(event, precise=True)], "brainrot")
    print("director parse:", "declined" if story is None else {k: story[k] for k in ("device", "payoff")})
except ValueError as exc:
    # A valid JSON answer that fails a content check is fine here; Studio rejects it safely.
    print("director parse: rejected safely:", exc)
print(f"OK {key}: loaded via {type(backend.model).__name__}, valid JSON answer")
