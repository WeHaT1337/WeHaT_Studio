"""Run a reproducible synthetic render via the assembled Creator and FFmpeg path."""
import json
import subprocess
import sys
import threading
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PIL import Image, ImageDraw

import creator150
import editor157
import review157
import shorts_engine as engine
import studio
from test_editor157 import Backend, DECISION, fixture, sample


def ffmpeg(*args):
    subprocess.run([engine.executable("ffmpeg"), "-nostdin", "-v", "error", *map(str, args)], check=True)


def audio_band(path, second, frequency):
    raw = subprocess.check_output([
        engine.executable("ffmpeg"), "-nostdin", "-v", "error", "-ss", str(second),
        "-i", str(path), "-t", "0.12", "-vn", "-ac", "1", "-ar", "16000", "-f", "f32le", "-",
    ])
    samples = np.frombuffer(raw, dtype="<f4")
    return abs(samples @ np.exp(-2j * np.pi * frequency * np.arange(len(samples)) / 16000)) / len(samples)


def run(directory):
    directory.mkdir(parents=True, exist_ok=False)
    media = directory / "media"
    (media / "Music").mkdir(parents=True)
    source = directory / "synthetic.mp4"
    ffmpeg("-f", "lavfi", "-i", "testsrc2=s=640x360:r=15", "-f", "lavfi", "-i", "sine=f=230:r=48000",
           "-t", "14", "-c:v", "libx264", "-threads", 2, "-c:a", "aac", source)
    ffmpeg("-f", "lavfi", "-i", "sine=f=700:r=48000", "-t", "0.35", media / "Buzzer.wav")
    ffmpeg("-f", "lavfi", "-i", "sine=f=360:r=48000", "-t", "2", media / "Music" / "Playful pizzicato.wav")
    frames = []
    for color, x in (("red", 5), ("blue", 25), ("lime", 45), ("yellow", 60)):
        frame = Image.new("RGB", (96, 96), "black")
        ImageDraw.Draw(frame).rectangle((x, 18, x + 24, 76), fill=color)
        frames.append(frame)
    frames[0].save(media / "Laughing cat.gif", save_all=True, append_images=frames[1:], duration=300, loop=0)
    analysis = {"source": str(source), "duration": 14, "profile": "brainrot", "candidates": [fixture()],
                "signature": creator150.signature(source)}
    with patch.object(editor157.context156, "review", return_value=analysis):
        selection = editor157.rank(analysis, Backend(DECISION), sample)
        ordinary = editor157.rank(analysis, Backend({"accepted": False}), sample)
    assert not ordinary["candidates"], "An ordinary source should yield zero automatic candidates"
    candidate, = selection["candidates"]
    template = dict(studio.DEFAULTS, folder=str(directory), gpu=False, output_resolution="540x960")
    with patch.object(creator150, "asset_directory", return_value=str(media)):
        cfg = creator150.prepare_config(template, selection, candidate)
        assert cfg["music"] and len(json.loads(cfg["extra_sounds"])) == 1
        overlay, = json.loads(cfg["visual_effects"])
        assert overlay["path"].endswith(".gif")
        cfg["preview_time"] = str(overlay["start"] + .18)
        engine.render(cfg, directory / "preview.png", preview=True)
        engine.render(cfg, directory / "draft.mp4", draft=True)
        report = review157.inspect(directory / "draft.mp4", 5, True, engine.executable("ffmpeg"), engine.executable("ffprobe"))
        assert not report["faults"], report
        assert report["dimensions"] == [540, 960]
        # Distinct exact-color patches confirm that the animated overlay has
        # different decoded frames on the rendered output timeline.
        ffmpeg("-ss", str(overlay["start"] + .12), "-i", directory / "draft.mp4", "-frames:v", 1, directory / "reaction-start.png")
        ffmpeg("-ss", str(overlay["start"] + .53), "-i", directory / "draft.mp4", "-frames:v", 1, directory / "reaction-later.png")
        with Image.open(directory / "reaction-start.png") as first, Image.open(directory / "reaction-later.png") as later:
            a = first.getpixel((190, 185))
            b = later.getpixel((190, 185))
            assert a[0] > a[2] + 30 and b[0] < 40, (a, b)
        cue = overlay["start"]
        draft = directory / "draft.mp4"
        assert audio_band(draft, cue + .08, 700) > max(.005, 5 * audio_band(draft, cue - .35, 700))
        assert audio_band(draft, .65, 360) > .003
        assert audio_band(draft, .65, 230) > .015
        queue = directory / "queue.json"
        creator150.create_batch(queue, template, selection, [candidate])
        result = creator150.process_batch(queue, threading.Event())
        job, = result["jobs"]
        assert job["state"] == "done", job["note"]
        assert not job["render_review"]["faults"]
    silent = directory / "silent.mp4"
    ffmpeg("-f", "lavfi", "-i", "color=s=640x360:r=15", "-f", "lavfi", "-i", "anullsrc=r=48000",
           "-t", "1", "-c:v", "libx264", "-threads", 2, "-c:a", "aac", silent)
    silent_report = review157.inspect(silent, 1, True, engine.executable("ffmpeg"), engine.executable("ffprobe"))
    assert len(silent_report["faults"]) == 2, silent_report
    print(json.dumps({"draft": report, "batch": job["render_review"], "ordinary_candidates": 0,
                      "selected_trim_seconds": [candidate["start"], candidate["end"]]}, indent=2))


if __name__ == "__main__":
    run(Path(sys.argv[1]).resolve())
