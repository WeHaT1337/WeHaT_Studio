"""A detected top-down scoreboard overrides a wrong perspective guess."""
import unittest
from unittest.mock import patch

import context156
import hud147
import quality153
import shorts_engine


class Model:
    def __init__(self, guess):
        self.guess = guess

    def infer(self, times, frames, prompt):
        if prompt == context156.PERSPECTIVE_PROMPT:
            return '{"perspective":"%s","confidence":0.95}' % self.guess
        return '{"accepted":false}'


def sample(*_, **__):
    return [1., 2., 3., 4.], [None] * 4


class RoutingTests(unittest.TestCase):
    analysis = {"source": "replay.mp4", "duration": 44.5, "profile": "brainrot",
                "candidates": [{"start": 0., "end": 44.5, "score": 44}]}

    def route(self, guess, region):
        top = {**self.analysis, "candidates": [], "rejected": [], "diagnostics": []}
        with patch.object(shorts_engine, "probe", return_value={"width": 3440, "height": 1440}), \
                patch.object(hud147, "detect_score", return_value=region), \
                patch.object(quality153, "rank", return_value=top) as hud_path, \
                patch.object(context156, "generic", return_value={**top, "manual_context": {}}) as generic:
            out = context156.review(self.analysis, Model(guess), sample, "ffmpeg", 1, lambda *_: None, lambda: False)
        return out, hud_path.called, generic.called

    def test_scoreboard_overrides_wrong_guess(self):
        out, hud_path, generic = self.route("third-person", {"left": 85.})
        self.assertTrue(hud_path)
        self.assertFalse(generic)
        self.assertEqual(out["perspective_review"]["perspective"], "top-down")
        self.assertTrue(out["perspective_review"]["scoreboard_override"])

    def test_third_person_without_scoreboard_unchanged(self):
        out, hud_path, generic = self.route("third-person", None)
        self.assertTrue(generic)
        self.assertFalse(hud_path)
        self.assertIsNone(out["perspective_review"]["scoreboard_override"])


if __name__ == "__main__":
    unittest.main()
