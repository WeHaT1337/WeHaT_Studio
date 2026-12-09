"""Preview 8 regression tests: semantic assets, devices, pacing, review."""
import copy
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

import assets158
import editor158
import effects158
import pacing158
import review158
import shorts_engine as engine

EVENT = {"kind": "fail", "t": 8., "interval": [7.6, 8.], "precise": True, "evidence": "two-pass"}
TIMES = [1., 3., 5., 7., 8.3, 10., 11.]
DECISION = {
    "accepted": True, "setup_frame": 2, "payoff_frame": 4, "event": 0,
    "before": "Player lines up a jump at the edge.", "after": "Player overshoots and falls in the gap.",
    "concept": "Let the careful lineup build confidence before the overshoot.",
    "caption": "Measured twice. Missed once.", "device": "freeze",
    "sound": {"description": "deflating buzzer", "meaning": "failure", "emotion": "disappointment", "intensity": "high"},
    "visual": {"description": "laughing reaction", "meaning": "mockery", "emotion": "joy", "intensity": "medium"},
    "music": {"description": "playful sneaky pizzicato", "meaning": "stealth", "emotion": "smug", "intensity": "low"},
    "music_after": {"description": "sad violin", "meaning": "sadness", "emotion": "sadness", "intensity": "low"},
}


def ff(*args):
    subprocess.run([engine.executable("ffmpeg"), "-nostdin", "-v", "error", "-y", *map(str, args)], check=True)


class Media:
    """Small generated library. No third-party assets."""

    def __init__(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = self.root = Path(self.tmp.name) / "media"
        (d / "Music").mkdir(parents=True)
        ff("-f", "lavfi", "-i", "sine=f=900:r=48000", "-af", "volume=0.9", "-t", "0.4", d / "Buzzer.wav")
        ff("-f", "lavfi", "-i", "sine=f=60:r=48000", "-af", "afade=t=out:st=0.05:d=0.6", "-t", "0.7", d / "Vine boom.wav")
        ff("-f", "lavfi", "-i", "sine=f=440:r=48000", "-t", "0.5", d / "x1.wav")
        ff("-f", "lavfi", "-i", "sine=f=330:r=48000", "-t", "3", d / "Music" / "Playful sneaky pizzicato.wav")
        ff("-f", "lavfi", "-i", "sine=f=220:r=48000", "-t", "3", d / "Music" / "Sad violin.wav")
        ff("-f", "lavfi", "-i", "sine=f=500:r=48000", "-t", "3", d / "Music" / "Clown circus laugh.wav")
        ff("-f", "lavfi", "-i", "testsrc2=s=160x120:r=10", "-t", "1.2", d / "Laughing cat.gif")
        ff("-f", "lavfi", "-i", "color=c=0x00ff00:s=160x160:r=10", "-f", "lavfi", "-i", "testsrc2=s=60x60:r=10",
           "-filter_complex", "[0][1]overlay=50:50", "-t", "1.2", "-c:v", "libx264", "-pix_fmt", "yuv420p",
           d / "Laughing cat green screen.mp4")
        ff("-f", "lavfi", "-i", "testsrc2=s=80x80:r=10", "-vf", "format=rgba,geq=r='r(X,Y)':g='g(X,Y)':b='b(X,Y)':a='if(lt(X,40),0,255)'",
           "-frames:v", "1", d / "Laughing skull.png")
        (d / "catalog.json").write_text(json.dumps({
            "x1.wav": {"meaning": ["failure"], "emotion": ["disappointment"], "intensity": "low"},
            "Music/Clown circus laugh.wav": {"avoid": ["sadness"]},
        }), encoding="utf-8")
        self.library = assets158.index(d, cache_path=Path(self.tmp.name) / "cache.json")

    def by_name(self, name):
        return next(a for a in self.library if a["name"] == name)


class AssetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.media = Media()

    @classmethod
    def tearDownClass(cls):
        cls.media.tmp.cleanup()

    def test_measured_visual_properties(self):
        green = self.media.by_name("Laughing cat green screen.mp4")["features"]
        self.assertTrue(green["green_screen"] and green["animated"])
        self.assertTrue(self.media.by_name("Laughing skull.png")["features"]["alpha"])
        opaque = self.media.by_name("Laughing cat.gif")["features"]
        self.assertTrue(opaque["animated"])
        self.assertFalse(opaque["alpha"] or opaque["green_screen"])

    def test_meaning_not_fixed_event_mapping(self):
        lib = self.media.library
        fail = assets158.find(lib, "sound", DECISION["sound"])
        boom = assets158.find(lib, "sound", {"meaning": "emphasis", "emotion": "shock", "intensity": "high",
                                             "description": "heavy bass hit"})
        self.assertEqual(Path(fail["path"]).name, "Buzzer.wav")
        self.assertEqual(Path(boom["path"]).name, "Vine boom.wav")
        # User tags make an unhelpfully named file retrievable.
        quiet = assets158.find(lib, "sound", {"meaning": "failure", "intensity": "low", "description": ""},
                               recent=[fail["path"]])
        self.assertEqual(Path(quiet["path"]).name, "x1.wav")
        self.assertIsNone(assets158.find(lib, "sound", "bicycle bell"))

    def test_avoid_and_recent_penalty(self):
        lib = self.media.library
        sad = assets158.rank(lib, "music", {"meaning": "sadness", "description": "sad laugh"})
        self.assertNotIn("Clown circus laugh.wav", [row[1]["name"] for row in sad])
        before = {a["path"]: s for s, a, _ in assets158.rank(lib, "music", "playful sneaky")}
        first = assets158.find(lib, "music", "playful sneaky")
        after = {a["path"]: s for s, a, _ in assets158.rank(lib, "music", "playful sneaky", recent=[first["path"]] * 2)}
        self.assertAlmostEqual(after[first["path"]], before[first["path"]] * .45 ** 2, places=3)

    def test_overlay_needs_transparency_or_key(self):
        lib = self.media.library
        overlay = {a[1]["name"] for a in assets158.rank(lib, "visual", "laughing", device="overlay")}
        self.assertEqual(overlay, {"Laughing cat green screen.mp4", "Laughing skull.png"})
        cutaway = {a[1]["name"] for a in assets158.rank(lib, "visual", "laughing", device="cutaway")}
        self.assertIn("Laughing cat.gif", cutaway)
        self.assertNotIn("Laughing skull.png", cutaway)

    def test_suggested_catalog_leaves_user_tags(self):
        suggested = assets158.suggest_catalog(self.media.library)
        self.assertNotIn("x1.wav", suggested)
        self.assertIn("failure", suggested["Buzzer.wav"]["meaning"])

    def test_apply_devices_by_style(self):
        lib = self.media.library
        cases = {
            "freeze": lambda c: (json.loads(c["freeze_frames"])[0]["sound"].endswith("Buzzer.wav")
                                 and c["extra_sounds"] == "[]"),
            "silence": lambda c: json.loads(c["silence_windows"]) and json.loads(c["extra_sounds"]),
            "overlay": lambda c: json.loads(c["visual_effects"])[0].get("chroma_key", "").startswith("#00f")
                                 or json.loads(c["visual_effects"])[0]["path"].endswith(".png"),
            "cutaway": lambda c: json.loads(c["visual_effects"])[0]["kind"] == "Cutaway",
            "music_change": lambda c: c["music_stop_at"] and json.loads(c["music_cues"])[0]["path"].endswith("Sad violin.wav"),
        }
        for device, check in cases.items():
            with self.subTest(device=device):
                story = editor158.story_decision(json.dumps(dict(DECISION, device=device)), TIMES, [EVENT], "brainrot")
                cand = {"story": story, "start": 0, "end": 14}
                cfg = editor158.apply({"music_volume": "15"}, cand, 2., 12., "brainrot", lib)
                self.assertTrue(check(cfg), cfg)
                self.assertTrue(cand["edit_review"]["why"])

    def test_competitive_and_cinematic_stay_distinct(self):
        lib = self.media.library
        comp = editor158.story_decision(json.dumps(dict(DECISION, device="ramp")), TIMES, [EVENT], "competitive")
        self.assertEqual([comp[k] for k in ("sound", "visual", "caption")], ["", "", ""])
        cfg = editor158.apply({}, {"story": comp}, 2., 12., "competitive", lib)
        self.assertTrue(json.loads(cfg["speed_ramp"]))
        self.assertNotIn("extra_sounds", cfg)
        cine = editor158.story_decision(json.dumps(dict(DECISION, device="freeze", music="clown circus laugh")),
                                        TIMES, [EVENT], "cinematic")
        self.assertEqual(cine["device"], "none")
        cfg = editor158.apply({}, {"story": cine}, 2., 12., "cinematic", lib)
        self.assertNotIn("Clown", cfg.get("music", ""))
        implied = {k: v for k, v in DECISION.items() if k != "device"}
        self.assertEqual(editor158.story_decision(json.dumps(implied), TIMES, [EVENT], "brainrot")["device"], "overlay")
        self.assertEqual(editor158.story_decision(json.dumps(implied), TIMES, [EVENT], "cinematic")["device"], "none")
        clean = editor158.story_decision(json.dumps(DECISION), TIMES, [EVENT], "clean")
        self.assertEqual((clean["device"], clean["music"]), ("none", ""))


class PacingTests(unittest.TestCase):
    story = {"setup": 5., "payoff": 8.3, "anchor": EVENT}

    def test_target_window(self):
        a, b = pacing158.interval(0., 60., self.story, "brainrot")
        self.assertGreaterEqual(b - a, 6 - 1e-6)
        self.assertLessEqual(b - a, 25 + 1e-6)
        self.assertLessEqual(a, 5.)
        self.assertGreaterEqual(b, 8.3)
        long = dict(self.story, setup=0.)
        a, b = pacing158.interval(0., 60., dict(long, payoff=40., anchor=dict(EVENT, t=40.)), "cinematic")
        self.assertAlmostEqual(b - a, 25.)

    def test_death_holds_on_player(self):
        events = [EVENT, {"kind": "death", "t": 9., "precise": True}]
        a, b = pacing158.interval(0., 30., dict(self.story, payoff=12., anchor=dict(EVENT, t=12.)), "brainrot", events)
        self.assertLessEqual(b, 9. + pacing158.DEATH_HOLD + 1e-6)
        self.assertLessEqual(a, 9. - pacing158.DEATH_LEAD + 1e-6)

    def test_downtime_head_trim(self):
        with tempfile.TemporaryDirectory() as work:
            src = Path(work) / "still.mp4"
            ff("-f", "lavfi", "-i", "color=c=gray:s=320x180:r=15:d=5", "-f", "lavfi", "-i", "testsrc2=s=320x180:r=15:d=8",
               "-filter_complex", "[0][1]concat=n=2:v=1:a=0", "-c:v", "libx264", src)
            a, b, report = pacing158.trim_downtime(src, 0., 13., {"setup": 7., "payoff": 10., "anchor": {"t": 10.}})
            self.assertGreater(a, 3.)
            self.assertEqual(b, 13.)
            self.assertGreater(report["removed_head"], 3.)


class EffectTests(unittest.TestCase):
    def test_ramp_segments_and_time_map(self):
        cfg = {"speed_ramp": json.dumps({"start": 3, "end": 5, "min_speed": .5})}
        speeds = [effects158.ramp_speed(cfg, 10, t, False) for t in (2.9, 3.1, 3.3, 4, 4.9, 5.1)]
        self.assertEqual(speeds[0], 1.)
        self.assertEqual(min(speeds), .5)
        self.assertEqual(speeds[-1], 1.)
        self.assertTrue(speeds[1] > speeds[2] > speeds[3])
        total = effects158.output_time(cfg, 10, 10)
        self.assertGreater(total, 10.)
        self.assertAlmostEqual(effects158.output_time(cfg, 10, 2), 2.)
        self.assertEqual(effects158.ramp_speed(cfg, 10, 4, True), 1.)  # manual slow-mo wins

    def test_validation(self):
        for cfg in ({"freeze_frames": json.dumps([{"at": 1, "duration": 3}])},
                    {"silence_windows": json.dumps([[1, 4]])},
                    {"speed_ramp": json.dumps({"start": 1, "end": 1.2})},
                    {"music_cues": json.dumps([{"path": "relative.wav", "start": 0, "end": 2}])}):
            with self.subTest(cfg=cfg), self.assertRaises(ValueError):
                effects158.freezes(cfg, 10)
                effects158.silences(cfg, 10)
                effects158.ramp(cfg, 10)
                effects158.music_cues(cfg, 10)
        row = effects158.overlay_options({}, {"chroma_key": "#00ff00"})
        self.assertIn("colorkey=0x00ff00", effects158.media_layer(dict(row, kind="Media overlay"), 3, 0, 300, 300, "[l]"))
        with self.assertRaises(ValueError):
            effects158.overlay_options({}, {"chroma_key": "green;drop"})

    def test_freeze_chain_order(self):
        cfg = {"freeze_frames": json.dumps([{"at": 1, "duration": .5}, {"at": 3, "duration": .5}])}
        chain = effects158.freeze_chain(cfg, 10, 30)
        self.assertLess(chain.index("start=90"), chain.index("start=30"))
        self.assertAlmostEqual(effects158.extra_duration(cfg, 10), 1.)


class RealSamplerTests(unittest.TestCase):
    """Contract tests on the real frame sampler. Preview 7 tests used a fake
    sampler and missed that every real story review raised."""

    def test_story_review_with_real_sampler(self):
        import brainrot156
        import semantic150
        from unittest.mock import patch

        class Backend:
            def infer(self, times, frames, prompt):
                assert len(times) == len(frames) and all(f.size[0] > 0 for f in frames)
                payoff = min(range(len(times)), key=lambda i: abs(times[i] - 8.2))
                return json.dumps(dict(DECISION, setup_frame=0, payoff_frame=payoff))

        with tempfile.TemporaryDirectory() as work:
            src = Path(work) / "raw.mp4"
            ff("-f", "lavfi", "-i", "testsrc2=s=640x360:r=15", "-t", "16", "-c:v", "libx264", src)
            times, frames = editor158.editor157.story_frames(src, 0., 14., [EVENT, dict(EVENT, t=12.)],
                                                             semantic150.sample_frames, "ffmpeg", lambda: False)
            self.assertEqual(len(times), 14)
            cand = {"start": 0., "end": 14., "verified_events": [dict(EVENT)]}
            with patch.object(brainrot156, "refine_events", return_value=([dict(EVENT)], [])):
                row, reason = editor158.evaluate(cand, {"source": str(src), "profile": "brainrot"}, Backend(),
                                                 semantic150.sample_frames, "ffmpeg", lambda: False)
            self.assertIsNone(reason)
            self.assertEqual(row["story"]["device"], "freeze")
            self.assertTrue(6 - 1e-6 <= row["end"] - row["start"] <= 25 + 1e-6)


class ReviewTests(unittest.TestCase):
    def test_obstruction_and_identity_jump(self):
        camera = {"track": [[i / 5, .45, .45, .55, .6] for i in range(25)] + [[5.2, .05, .05, .15, .2]]}
        cfg = {"start": "0", "end": "6", "visual_effects": json.dumps([
            {"kind": "Media overlay", "path": "/x.gif", "start": 1, "end": 2, "x": .5, "y": .5, "size": .3, "auto_reaction": True},
            {"kind": "Media overlay", "path": "/y.gif", "start": 1, "end": 2, "x": .2, "y": .8, "size": .2, "auto_reaction": True}])}
        faults, _, metrics = review158.geometry_checks(cfg, camera, 6)
        self.assertEqual(metrics["obstructing_overlays"], [0])
        self.assertTrue(any("jump" in f for f in faults))

    def test_revise_fixes_or_rejects(self):
        cfg = {"visual_effects": json.dumps([{"path": "a"}, {"path": "b"}]), "hud_overlays": "[1]",
               "extra_sounds": json.dumps([[1, "file:/s.wav", 60]])}
        report = {"faults": ["Overlay would obstruct the player or a relevant enemy (1)",
                             "Duplicate HUD: the pasted HUD panel is also visible in the gameplay crop",
                             "Sound effect much louder than the game mix (>14 LU jump)"],
                  "metrics": {"obstructing_overlays": [0]}}
        new, changes = review158.revise(cfg, report)
        self.assertEqual(json.loads(new["visual_effects"]), [{"path": "b"}])
        self.assertEqual(new["hud_overlays"], "[]")
        self.assertEqual(json.loads(new["extra_sounds"])[0][2], 27)
        self.assertEqual(len(changes), 3)
        new, reasons = review158.revise(cfg, {"faults": ["Downtime: still footage for over 2.5 s"], "metrics": {}})
        self.assertIsNone(new)
        self.assertTrue(reasons)


if __name__ == "__main__":
    unittest.main()
