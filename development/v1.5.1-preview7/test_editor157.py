"""Regression cases for editorial decisions and assembled Creator entry points."""
import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import assets157
import brainrot156
import creator150
import editor157
import studio


EVENT = {"kind": "fail", "t": 8., "interval": [7.6, 8.], "precise": True,
         "evidence": "two-pass visual outcome agreement"}
DECISION = {
    "accepted": True, "setup_frame": 2, "payoff_frame": 4, "event": 0,
    "before": "Player lines up a jump at the edge.",
    "after": "Player overshoots and falls in the gap.",
    "concept": "Let the careful lineup build confidence before the overshoot.",
    "caption": "Measured twice. Missed once.",
    "sound": "short buzzer that deflates anticipation",
    "visual": "laughing cat",
    "music": "playful stealth pizzicato",
}
TIMES = [1., 3., 5., 7., 8.3, 10., 11.]


def fixture():
    return {"start": 0., "end": 14., "score": 75, "verified_events": [copy.deepcopy(EVENT)],
            "semantic": {"perspective": "top-down"}}


class Backend:
    def __init__(self, response):
        self.response = response

    def infer(self, times, frames, prompt):
        assert "event anchors" in prompt
        return json.dumps(self.response)


def sample(*args, **kwargs):
    return TIMES, [None] * len(TIMES)


class EditorTests(unittest.TestCase):
    def rank(self, raw, candidates=None):
        rows = [fixture()] if candidates is None else candidates
        analysis = {"source": "fixture.mp4", "duration": 14, "profile": "brainrot", "candidates": rows}
        with patch.object(editor157.context156, "review", return_value={
            **analysis, "manual_context": dict(fixture(), keep_full_replay=True),
        }):
            return editor157.rank(analysis, Backend(raw), sample)

    def test_selects_grounded_trim_and_retains_manual_replay(self):
        result = self.rank(DECISION)
        row, = result["candidates"]
        self.assertAlmostEqual(row["start"], 4.45)
        self.assertAlmostEqual(row["end"], 9.45)
        self.assertEqual(row["story"]["concept"], DECISION["concept"])
        self.assertEqual(result["manual_context"]["start"], 0)
        self.assertEqual(result["manual_context"]["end"], 14)

    def test_rejects_ordinary_outcome_and_invalid_indices(self):
        for response in ({"accepted": False}, dict(DECISION, event=4), dict(DECISION, payoff_frame=6)):
            with self.subTest(response=response):
                result = self.rank(response)
                self.assertEqual(result["qualified_count"], 0)
                self.assertNotIn("story", result["manual_context"])
                self.assertTrue(result["rejected"])

    def test_deduplicates_same_payoff(self):
        self.assertEqual(self.rank(DECISION, [fixture(), fixture()])["qualified_count"], 1)

    def test_story_frames_include_dense_bookends(self):
        requests = []

        def capture(path, start, end, ffmpeg, *, count, cancel):
            requests.append((start, end, count))
            times = [start + (end - start) * (i + .5) / count for i in range(count)]
            return times, [object() for _ in times]

        times, frames = editor157.story_frames("fixture.mp4", 0., 14., [EVENT, {**EVENT, "t": 12.}],
                                              capture, "ffmpeg", lambda: False)
        self.assertEqual([row[2] for row in requests], [8, 3, 3])
        self.assertTrue(any(7.6 < timestamp < 8.4 for timestamp in times))
        self.assertTrue(any(11.6 < timestamp < 12.4 for timestamp in times))
        self.assertEqual(len(times), len(frames))

    def test_cancel_is_not_recorded_as_a_rejection(self):
        candidate = fixture()
        with patch.object(editor157.brainrot156, "refine_events", side_effect=InterruptedError):
            with self.assertRaises(InterruptedError):
                editor157.evaluate(candidate, {"source": "fixture.mp4"}, None, sample, "ffmpeg", lambda: True)

    def test_distinct_styles_and_native_announcement(self):
        for style in ("competitive", "cinematic", "clean"):
            row = editor157.story_decision(json.dumps(DECISION), TIMES, [EVENT], style)
            self.assertEqual([row[key] for key in ("caption", "sound", "visual")], [""] * 3)
            self.assertEqual(bool(row["music"]), style != "clean")
        row = editor157.story_decision(json.dumps(dict(DECISION, caption="THAT'S A PENTA-KILL!")), TIMES, [EVENT], "brainrot")
        self.assertEqual(row["caption"], "")

    def test_index_retrieves_three_asset_types_and_ignores_unrelated(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            (folder / "Music").mkdir()
            (folder / "Music" / "Playful sneaky pizzicato.wav").touch()
            (folder / "clip.gif").touch()
            (folder / "Buzzer.wav").touch()
            (folder / "Computer error.wav").touch()
            (folder / "catalog.json").write_text(json.dumps({
                "clip.gif": {"description": "A cat laughing and pointing"},
            }), encoding="utf-8")
            library = assets157.index(folder)
            self.assertEqual(Path(assets157.find(library, "sound", DECISION["sound"])).name, "Buzzer.wav")
            self.assertEqual(Path(assets157.find(library, "visual", DECISION["visual"])).name, "clip.gif")
            self.assertEqual(Path(assets157.find(library, "music", DECISION["music"])).parent.name, "Music")
            self.assertIsNone(assets157.find(library, "sound", "bicycle"))

    def test_no_default_recipe_in_manual_or_unmatched_story(self):
        row = self.rank(DECISION)["candidates"][0]
        analysis = {"source": "fixture.mp4", "profile": "brainrot", "duration": 14}
        with patch.object(creator150.engine, "probe", return_value={"height": 720, "width": 1280}):
            for candidate in (row, fixture()):
                config = creator150.prepare_config(studio.DEFAULTS, analysis, candidate)
                self.assertEqual(config["visual_effects"], "[]")
                self.assertEqual(config["extra_sounds"], "[]")
                self.assertFalse(config["music"])

    def test_animated_reaction_keeps_path_after_camera_placement(self):
        rows = [{"kind": "Media overlay", "path": "/media/reaction.gif", "start": 1, "end": 2,
                 "x": .42, "y": .2, "size": .25, "auto_reaction": True}]
        config = {"visual_effects": json.dumps(rows)}
        result = {"points": [[0, .5, .5], [3, .5, .5]], "zoom": 1, "boxes": [(630, 330, 20, 40)] * 15,
                  "sample_rate": 5, "analysis_resolution": [1280, 720]}
        placed, _ = brainrot156.place(config, result)
        actual, = json.loads(placed["visual_effects"])
        self.assertEqual(actual["path"], rows[0]["path"])
        self.assertNotEqual(actual["y"], rows[0]["y"])
        tall = editor157.safe_full_frame(dict(config, mode="Full game + blurred background"), {"width": 720, "height": 1280})
        self.assertEqual(tall["visual_effects"], "[]")


if __name__ == "__main__":
    unittest.main()
