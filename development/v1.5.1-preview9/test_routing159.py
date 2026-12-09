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


class SnapTests(unittest.TestCase):
    """A small model that accepts but points at the wrong frame is corrected,
    not rejected ("Payoff frame does not corroborate the event")."""
    times = [29., 30.5, 32., 33.5, 34.8, 35.5, 36.2, 37.]
    events = [{"kind": "kill", "t": 34.5, "interval": [34., 34.5], "precise": True, "evidence": "counter"},
              {"kind": "kill", "t": 36.5, "interval": [36., 36.5], "precise": True, "evidence": "counter"}]
    base = {"accepted": True, "before": "Low health and outnumbered three to one",
            "after": "Two enemies are down and the player survives",
            "concept": "Outnumbered fight turns into a clean double kill", "device": "ramp"}

    def decide(self, **fields):
        import json
        import editor158
        return editor158.story_decision(json.dumps({**self.base, **fields}), self.times, self.events, "competitive")

    def test_wrong_payoff_frame_is_snapped(self):
        story = self.decide(setup_frame=0, payoff_frame=1, event=1)
        self.assertEqual(story["timing_snapped"], ["payoff"])
        self.assertTrue(36. - .35 <= story["payoff"] <= 36.5 + 2)

    def test_bad_event_and_setup_are_snapped(self):
        story = self.decide(setup_frame=6, payoff_frame=4, event=9)
        self.assertIn("event", story["timing_snapped"])
        self.assertEqual(story["anchor"]["t"], 34.5)
        self.assertLess(story["setup"], 34.5)

    def test_decline_still_declines(self):
        import json
        import editor158
        self.assertIsNone(editor158.story_decision(json.dumps({"accepted": False}), self.times, self.events, "competitive"))


class StreakPacingTests(unittest.TestCase):
    def test_streak_is_not_cut_mid_way(self):
        import pacing158
        kills = [{"kind": "kill", "t": t, "interval": [t - .4, t], "precise": True} for t in (34.5, 36.5, 40.6)]
        story = {"setup": 30., "payoff": 34.7, "anchor": kills[0]}
        a, b = pacing158.interval(0., 44.5, story, "competitive", kills)
        self.assertGreaterEqual(b, 40.6)
        self.assertLessEqual(b - a, 25 + 1e-6)
        far = kills + [{"kind": "kill", "t": 47.5, "interval": [47.1, 47.5], "precise": True}]
        a, b = pacing158.interval(0., 60., story, "competitive", far)
        self.assertLess(b, 47.5)
