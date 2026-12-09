"""The bar tracker follows the player's own bar, never an enemy bar or the HUD."""
import unittest

import numpy as np

import camera1511
import league_beta6

W, H = 1720, 720


def draw_bar(img, x, y, fill, colour):
    """Health bar like the game's: dark frame, level badge, coloured fill, resource line."""
    bw, bh = 60, 7
    img[y - 2:y + bh + 6, x - 16:x + bw + 2] = (14, 14, 18)          # frame
    img[y - 1:y + bh + 1, x - 15:x - 3] = (40, 40, 48)               # level badge
    img[y + 2:y + 5, x - 12:x - 6] = (230, 230, 230)                 # badge digit
    img[y:y + bh, x:x + int(bw * fill)] = colour                     # health fill
    img[y + bh + 1:y + bh + 3, x:x + bw] = (40, 120, 230)            # resource line


def scene(t):
    img = np.full((H, W, 3), (52, 64, 82), np.uint8)
    noise = np.random.default_rng(int(t * 100)).integers(0, 18, (H, W, 1), dtype=np.uint8)
    img = (img + noise).astype(np.uint8)
    me = (int(500 + 220 * t), int(300 + 40 * np.sin(t)))
    hp = max(.12, 1 - t / 3)                                         # health drains to a sliver
    draw_bar(img, *me, hp, (40, 200, 60))
    enemy = (me[0] + 90 - int(60 * t), me[1] + 24)                   # crosses just beneath us
    draw_bar(img, *enemy, .8, (210, 40, 40))
    draw_bar(img, 800, 660, 1., (40, 200, 60))                       # bottom HUD bar
    return img, me


class BarTrackTests(unittest.TestCase):
    def test_stays_on_own_bar(self):
        rate = 10
        frames, truth = zip(*(scene(i / rate) for i in range(40)))
        seeds = [q for s, q in league_beta6.bars(frames[0]) if s >= .84]
        self.assertEqual(len(seeds), 1, "synthetic bar must look like an own bar to the detector")
        out = camera1511.track_bar(np.stack(frames), rate, W, H)
        matched = [(bar, me) for (bar, _), me in zip(out, truth) if bar]
        self.assertGreaterEqual(len(matched), .7 * len(out))
        for bar, me in matched:
            self.assertLess(abs(bar[0] - me[0]) + abs(bar[1] - me[1]), 12, (bar, me))

    def test_shift_timeline_keeps_moments(self):
        import json
        cfg = {"start": "10", "end": "20", "extra_sounds": json.dumps([[1.0, "file:a.wav", 50], [3.0, "file:b.wav", 50]]),
               "visual_effects": json.dumps([{"kind": "Media overlay", "start": 2.5, "end": 3.5, "path": "x"}]),
               "captions": "0.500 | 1.000 | early\n4.000 | 5.000 | late"}
        out = camera1511.shift_timeline(cfg, 1.5)
        self.assertEqual(out["start"], "11.500000")
        self.assertEqual(json.loads(out["extra_sounds"]), [[1.5, "file:b.wav", 50]])
        self.assertEqual(json.loads(out["visual_effects"])[0]["start"], 1.0)
        self.assertEqual(out["captions"], "2.500 | 3.500000 | late")
        self.assertEqual(out["timeline_shift"], 1.5)


if __name__ == "__main__":
    unittest.main()
