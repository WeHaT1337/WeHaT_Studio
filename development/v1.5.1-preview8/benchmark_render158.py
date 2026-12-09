"""Synthetic end-to-end renders for every Preview 8 device and review check.

Generated media only. This proves the render paths and the reviewer react to
measured output. It says nothing about editing taste or model accuracy.
"""
import os as _os
import sys as _sys
# The packaged app on PYTHONPATH must win over same-named development copies
# next to this script (Python puts the script folder first).
for _p in reversed([x for x in _os.environ.get("PYTHONPATH", "").split(_os.pathsep) if x]):
    _sys.path.insert(0, _os.path.abspath(_p))

import json
import subprocess
import sys
import threading
from pathlib import Path
from unittest.mock import patch

import numpy as np

import creator150
import editor157
import editor158
import effects158
import hud141
import review158
import shorts_engine as engine
import studio

EVENT = {"kind": "fail", "t": 8., "interval": [7.6, 8.], "precise": True, "evidence": "two-pass visual outcome agreement"}
TIMES = [1., 3., 5., 7., 8.3, 10., 11.]
BASE = {
    "accepted": True, "setup_frame": 2, "payoff_frame": 4, "event": 0,
    "before": "Player lines up a jump at the edge.", "after": "Player overshoots and falls in the gap.",
    "concept": "Let the careful lineup build confidence before the overshoot.", "caption": "",
    "sound": {"description": "deflating buzzer", "meaning": "failure", "emotion": "disappointment", "intensity": "high"},
    "visual": {"description": "laughing reaction", "meaning": "mockery", "emotion": "joy"},
    "music": {"description": "playful sneaky pizzicato", "meaning": "stealth"},
    "music_after": {"description": "sad violin", "meaning": "sadness"},
}


class Backend:
    def __init__(self, response):
        self.response = response

    def infer(self, times, frames, prompt):
        assert "Allowed devices" in prompt
        return json.dumps(self.response)


def sample(*_, **__):
    return TIMES, [None] * len(TIMES)


def fixture():
    return {"start": 0., "end": 14., "score": 75, "verified_events": [dict(EVENT)],
            "semantic": {"perspective": "top-down"}}


def ff(*args):
    subprocess.run([engine.executable("ffmpeg"), "-nostdin", "-v", "error", "-y", *map(str, args)], check=True)


def pcm(path, start, length):
    raw = subprocess.check_output([engine.executable("ffmpeg"), "-nostdin", "-v", "error", "-ss", f"{start:.3f}",
                                   "-i", str(path), "-t", f"{length:.3f}", "-vn", "-ac", "1", "-ar", "16000",
                                   "-f", "f32le", "-"])
    return np.frombuffer(raw, dtype="<f4")


def band(path, start, frequency, length=.15):
    x = pcm(path, start, length)
    return float(abs(x @ np.exp(-2j * np.pi * frequency * np.arange(len(x)) / 16000)) / max(1, len(x)))


def frame(path, t, size=(270, 480)):
    w, h = size
    raw = subprocess.check_output([engine.executable("ffmpeg"), "-nostdin", "-v", "error", "-ss", f"{t:.3f}", "-i", str(path),
                                   "-frames:v", "1", "-vf", f"scale={w}:{h}", "-pix_fmt", "rgb24", "-f", "rawvideo", "-"])
    return np.frombuffer(raw, np.uint8).reshape(h, w, 3).astype(int)


def hud_strip(path, width, height):
    """A scoreboard-like strip (text and icons) where the HUD preset expects it."""
    from PIL import Image, ImageDraw
    w, h = int(width * .36 * height / width) // 2 * 2 + 40, int(height * .032) // 2 * 2 + 2
    im = Image.new("RGB", (w, h), (12, 14, 18))
    d = ImageDraw.Draw(im)
    for i, color in enumerate(((200, 60, 60), (60, 160, 220), (230, 200, 60), (120, 220, 120))):
        d.rectangle((6 + i * 18, 4, 18 + i * 18, h - 5), fill=color)
    d.text((86, (h - 11) // 2), "12 / 3 / 7   CS 154   23:41", fill=(235, 235, 235))
    im.save(path)
    return path


def media(root):
    (root / "Music").mkdir(parents=True)
    ff("-f", "lavfi", "-i", "sine=f=700:r=48000", "-t", "0.35", root / "Buzzer.wav")
    ff("-f", "lavfi", "-i", "sine=f=360:r=48000", "-t", "3", root / "Music" / "Playful sneaky pizzicato.wav")
    ff("-f", "lavfi", "-i", "sine=f=520:r=48000", "-t", "3", root / "Music" / "Sad violin.wav")
    # Opaque animated meme (cutaway) and a green-screen meme (keyed overlay).
    ff("-f", "lavfi", "-i", "color=c=0xff00ff:s=200x120:r=10", "-t", "1.5", root / "Laughing crowd.gif")
    ff("-f", "lavfi", "-i", "color=c=0x00ff00:s=200x200:r=10", "-f", "lavfi", "-i", "color=c=0xff8800:s=80x80:r=10",
       "-filter_complex", "[0][1]overlay=x='10+60*t':y=60", "-t", "1.5", "-c:v", "libx264", "-pix_fmt", "yuv420p",
       root / "Laughing face green screen.mp4")


def story_selection(source, device, style="brainrot"):
    analysis = {"source": str(source), "duration": 14, "profile": style, "candidates": [fixture()],
                "signature": creator150.signature(source)}
    with patch.object(editor157.context156, "review", return_value=analysis):
        selection = editor158.rank(analysis, Backend(dict(BASE, device=device)), sample)
    return selection


def run(directory):
    directory.mkdir(parents=True, exist_ok=False)
    lib = directory / "media"
    media(lib)
    source = directory / "synthetic.mp4"
    hud = hud_strip(directory / "hud.png", 1280, 720)
    ff("-f", "lavfi", "-i", "testsrc2=s=1280x720:r=15", "-i", hud, "-f", "lavfi", "-i", "sine=f=230:r=48000",
       "-filter_complex", f"[0][1]overlay=W-w:0", "-map", "2:a", "-t", "14", "-c:v", "libx264", "-threads", 2,
       "-c:a", "aac", source)
    meta = engine.probe(source)
    ffmpeg, ffprobe = engine.executable("ffmpeg"), engine.executable("ffprobe")
    template = dict(studio.DEFAULTS, folder=str(directory), gpu=False, output_resolution="540x960")
    results = {}

    def prepare(device, style="brainrot"):
        selection = story_selection(source, device, style)
        candidate, = selection["candidates"]
        with patch.object(creator150, "asset_directory", return_value=str(lib)), \
                patch.object(creator150, "recent_assets", return_value=[]):
            cfg = creator150.prepare_config(template, selection, candidate)
        return selection, candidate, cfg

    def render(name, cfg):
        out = directory / f"{name}.mp4"
        engine.render(cfg, out, draft=True)
        return out

    def review(out, cfg, candidate, camera=None):
        expected = effects158.rendered_duration(cfg, meta, engine.plan)
        clip = float(cfg["end"]) - float(cfg["start"])
        at = effects158.output_time(cfg, clip, float(candidate["story"]["anchor"]["t"]) - float(cfg["start"])) + .08
        return review158.inspect(out, cfg, meta, expected, True, ffmpeg, ffprobe, camera, at)

    # 0. An ordinary replay yields zero Shorts in a strict style. From Preview 9,
    # Brainrot/Funny always edit a picked short clip (rule-based when declined).
    for style in ("competitive", "brainrot"):
        analysis = {"source": str(source), "duration": 14, "profile": style, "candidates": [fixture()],
                    "signature": creator150.signature(source)}
        with patch.object(editor157.context156, "review", return_value=analysis):
            ordinary = editor158.rank(analysis, Backend({"accepted": False}), sample)
        if style == "competitive" or not ordinary.get("forced_brainrot"):
            assert not ordinary["candidates"] and ordinary["rejected"], ordinary
        else:
            assert ordinary["candidates"] and ordinary["forced_brainrot"], ordinary
        results[f"ordinary_{style}"] = len(ordinary["candidates"])

    # 1. Freeze frame with a sting in the gap.
    _, cand, cfg = prepare("freeze")
    frz, = json.loads(cfg["freeze_frames"])
    assert frz["sound"].endswith("Buzzer.wav"), frz
    out = render("freeze", cfg)
    _, base = engine.plan(cfg, meta)
    rep = review(out, cfg, cand)
    assert abs(rep["metrics"]["duration_seconds"] - (base + .7)) < .12, rep
    a, b = frame(out, frz["at"] + .1), frame(out, frz["at"] + .55)
    before = frame(out, frz["at"] - .5)
    assert np.abs(a - b).mean() < 1.5 and np.abs(a - before).mean() > 3, "Freeze did not hold the frame"
    assert band(out, frz["at"] + .4, 230) < .2 * band(out, 1., 230), "Game audio not silent in freeze gap"
    assert band(out, frz["at"] + .05, 700) > .005, "Sting missing in freeze gap"
    assert not rep["faults"], rep
    results["freeze"] = {"faults": rep["faults"], "duration": rep["metrics"]["duration_seconds"], "base": round(base, 3)}

    # 2. Comedic silence after the payoff, effect still audible.
    _, cand, cfg = prepare("silence")
    (s0, s1), = json.loads(cfg["silence_windows"])
    out = render("silence", cfg)
    assert band(out, s0 + .3, 230) < .1 * band(out, 1., 230), "Bed not muted in silence window"
    assert band(out, s1 + .3, 230) > .5 * band(out, 1., 230), "Bed did not return after silence"
    assert band(out, s0 + .05, 700) > .005, "Effect missing during silence"
    results["silence"] = {"window": [s0, s1], "faults": review(out, cfg, cand)["faults"]}

    # 3. Music change at the payoff.
    _, cand, cfg = prepare("music_change")
    stop = float(cfg["music_stop_at"])
    out = render("music_change", cfg)
    assert band(out, stop - 1., 360) > 3 * band(out, stop + .8, 360), "First music did not stop"
    assert band(out, stop + .8, 520) > 3 * band(out, stop - 1., 520), "Second music did not start"
    results["music_change"] = {"stop": stop, "faults": review(out, cfg, cand)["faults"]}

    # 4. Green-screen overlay keyed out.
    _, cand, cfg = prepare("overlay")
    row, = json.loads(cfg["visual_effects"])
    assert row.get("chroma_key"), row
    out = render("overlay", cfg)
    im = frame(out, row["start"] + .3)
    size = row["size"] * 270  # square asset, width-limited, on a 270 x 480 decode
    x0, y0 = int(row["x"] * 270 - size / 2), int(row["y"] * 480 - size / 2)
    im = im[max(0, y0):y0 + int(size), max(0, x0):x0 + int(size)]
    r, g, b = im[..., 0], im[..., 1], im[..., 2]
    green = ((g > 200) & (r < 60) & (b < 60)).mean()
    orange = ((r > 200) & (g > 90) & (g < 170) & (b < 60)).mean()
    assert green < .01 and orange > .03, (green, orange)
    later = frame(out, row["start"] + .9)[max(0, y0):y0 + int(size), max(0, x0):x0 + int(size)]
    moved = float(np.abs(later - im).mean())
    assert moved > 4, "Animated overlay did not change between decoded frames"
    results["chroma_overlay"] = {"green_fraction": round(float(green), 5), "subject_fraction": round(float(orange), 5),
                                 "animation_change": round(moved, 2)}

    # 5. Full-screen cutaway.
    _, cand, cfg = prepare("cutaway")
    row, = json.loads(cfg["visual_effects"])
    assert row["kind"] == "Cutaway"
    out = render("cutaway", cfg)
    im = frame(out, row["start"] + .2)
    magenta = ((im[..., 0] > 200) & (im[..., 1] < 60) & (im[..., 2] > 200)).mean()
    assert magenta > .25, magenta
    results["cutaway"] = {"magenta_fraction": round(float(magenta), 3)}

    # 6. Competitive speed ramp: longer output, no memes.
    _, cand, cfg = prepare("ramp", "competitive")
    assert cfg.get("speed_ramp") and cfg["extra_sounds"] == "[]" and cfg["visual_effects"] == "[]"
    segments, base = engine.plan(cfg, meta)
    assert min(s["speed"] for s in segments) == .5 and base > float(cfg["end"]) - float(cfg["start"])
    out = render("ramp", cfg)
    rep = review(out, cfg, cand)
    assert not [f for f in rep["faults"] if "duration" in f.lower()], rep
    results["ramp"] = {"edited_seconds": round(base, 3), "faults": rep["faults"]}

    # 7. Reviewer: duplicate HUD in full-frame mode, then the revision.
    _, cand, cfg = prepare("none")
    region = hud141.preset(hud141.SCORE, meta["width"], meta["height"])
    cfg["hud_overlays"] = json.dumps(hud141.parse([region]))
    out = render("hud_duplicate", cfg)
    rep = review(out, cfg, cand)
    assert any("Duplicate HUD" in f for f in rep["faults"]), rep
    fixed, changes = review158.revise(cfg, rep)
    out = render("hud_fixed", fixed)
    rep2 = review(out, fixed, cand)
    assert not any("Duplicate HUD" in f for f in rep2["faults"]), rep2
    # Negative: crop on the left edge does not show the top-right HUD.
    crop = dict(cfg, mode="Fill / crop", position="0", zoom_on=False)
    rep3 = review(render("hud_cropped", crop), crop, cand)
    assert not any("Duplicate HUD" in f for f in rep3["faults"]), rep3
    results["duplicate_hud"] = {"detected": rep["metrics"]["duplicate_hud"], "revision": changes,
                                "crop_negative": rep3["metrics"].get("duplicate_hud")}

    # 8. Reviewer: an over-loud effect, then the revision.
    _, cand, cfg = prepare("none")
    cue = round(EVENT["t"] - float(cfg["start"]) + .08, 3)
    quiet = dict(cfg, game_volume="2", audio_normalize="Off", extra_sounds=json.dumps([[cue, "file:" + str(lib / "Buzzer.wav"), 100]]))
    rep = review(render("loud", quiet), quiet, cand)
    assert any("louder" in f for f in rep["faults"]), rep
    fixed, _ = review158.revise(quiet, rep)
    rep2 = review(render("loud_fixed", fixed), fixed, cand)
    results["effect_level"] = {"before": rep["metrics"]["effect_levels"], "after": rep2["metrics"]["effect_levels"]}

    # 9. Reviewer: downtime in a still source is rejected, not revised.
    still = directory / "still_source.mp4"
    ff("-f", "lavfi", "-i", "color=c=gray:s=640x360:r=15", "-f", "lavfi", "-i", "sine=f=230:r=48000",
       "-t", "14", "-c:v", "libx264", "-c:a", "aac", still)
    smeta = engine.probe(still)
    scfg = dict(template, source=str(still), start="2", end="10", mode="Full game + blurred background")
    sout = render("still", scfg)
    srep = review158.inspect(sout, scfg, smeta, 8., True, ffmpeg, ffprobe)
    assert any("Downtime" in f for f in srep["faults"]), srep
    assert review158.revise(scfg, srep)[0] is None
    results["downtime"] = srep["metrics"]["still_seconds"]

    # 10. Batch path with review, one automatic revision, and asset history.
    selection = story_selection(source, "freeze")
    candidate, = selection["candidates"]
    queue = directory / "queue.json"
    with patch.object(creator150, "asset_directory", return_value=str(lib)), \
            patch.object(creator150, "ASSET_HISTORY", directory / "history.json"):
        creator150.create_batch(queue, template, selection, [candidate])
        result = creator150.process_batch(queue, threading.Event())
        job, = result["jobs"]
        assert job["state"] == "done", job["note"]
        assert not job["render_review"]["faults"], job["render_review"]
        assert json.loads((directory / "history.json").read_text())
    results["batch"] = {"state": job["state"], "advisories": job["render_review"]["advisories"]}
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    run(Path(sys.argv[1]).resolve())
