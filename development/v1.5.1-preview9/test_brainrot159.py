"""Brainrot/Funny never leave a picked short clip unedited; strict styles may."""
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import assets158
import brainrot159
import editor157
import editor158
import semantic150
import shorts_engine as engine

KILLS = [{"kind": "kill", "t": t, "interval": [t - .4, t], "precise": True, "evidence": "counter"} for t in (8., 9.6, 12.)]


def ff(*args):
    subprocess.run([engine.executable("ffmpeg"), "-nostdin", "-v", "error", "-y", *map(str, args)], check=True)


class Stubborn:
    """A model that rejects everything, even when asked not to."""

    def __init__(self):
        self.forced = 0

    def infer(self, times, frames, prompt):
        self.forced += "Do not reject it" in prompt
        return '{"accepted":false}'


class BrainrotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        d = Path(cls.tmp.name)
        cls.src = d / "replay.mp4"
        ff("-f", "lavfi", "-i", "testsrc2=s=640x360:r=15", "-f", "lavfi", "-i", "sine=f=230:r=48000",
           "-t", "16", "-c:v", "libx264", "-c:a", "aac", cls.src)
        media = d / "media"
        media.mkdir()
        for name, f in (("Vine boom", 60), ("Bass boosted hit", 900), ("Epic boom", 120), ("FAAAH", 600)):
            ff("-f", "lavfi", "-i", f"sine=f={f}:r=48000", "-t", "0.6", media / f"{name}.wav")
        ff("-f", "lavfi", "-i", "testsrc2=s=160x120:r=10", "-t", "1.2", media / "cat laughing.gif")
        cls.library = assets158.index(media)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def rank(self, style, candidates):
        analysis = {"source": str(self.src), "duration": 16., "profile": style, "candidates": candidates}
        model = Stubborn()
        with patch.object(editor157.context156, "review", return_value=dict(analysis, rejected=[])), \
                patch.object(editor158.brainrot156, "refine_events", side_effect=lambda c, *_: (list(c["verified_events"]), [])):
            return editor158.rank(analysis, model, semantic150.sample_frames, "ffmpeg", 1), model

    def test_picked_clip_is_always_edited_with_the_whole_streak(self):
        out, model = self.rank("brainrot", [{"start": 0., "end": 16., "score": 40, "verified_events": KILLS}])
        row, = out["candidates"]
        self.assertTrue(out["forced_brainrot"] and row["story"]["forced"] and model.forced)
        self.assertEqual(row["story"]["anchor"]["t"], 12.)
        self.assertLessEqual(row["start"], 8. - 2.)
        self.assertGreaterEqual(row["end"], 12.)

    def test_no_events_uses_motion_peaks(self):
        out, _ = self.rank("brainrot", [])
        row, = out["candidates"]
        self.assertIn("estimate", row["story"]["anchor"]["evidence"])
        self.assertEqual(row["verified_events"], [])

    def test_strict_styles_still_reject(self):
        out, model = self.rank("competitive", [{"start": 0., "end": 16., "score": 40, "verified_events": KILLS}])
        self.assertEqual(out["candidates"], [])
        self.assertEqual(model.forced, 0)

    def test_each_kill_gets_a_different_sound_and_a_gif(self):
        out, _ = self.rank("brainrot", [{"start": 0., "end": 16., "score": 40, "verified_events": KILLS}])
        row, = out["candidates"]
        cfg = editor158.apply({"music_volume": "15"}, row, row["start"], row["end"], "brainrot", self.library)
        sounds = json.loads(cfg["extra_sounds"])
        self.assertEqual(len(sounds), 3)
        self.assertEqual(len({name for _, name, _ in sounds}), 3)
        visual, = json.loads(cfg["visual_effects"])
        self.assertTrue(visual["path"].endswith("cat laughing.gif"))
        self.assertTrue(visual["auto_reaction"])


if __name__ == "__main__":
    unittest.main()
