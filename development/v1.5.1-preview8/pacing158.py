"""Short-form pacing: keep the setup and payoff, cut dead air, aim for 6-25 s.

A 30-second target is not forced. When the player dies, the clip ends shortly
after the death so the camera holds on the player instead of following
someone else.
"""
from __future__ import annotations

import subprocess

try:
    from highlights import hidden_process
except ImportError:  # pragma: no cover
    def hidden_process():
        return {}

MIN_SECONDS = 6.
MAX_SECONDS = 25.
LEAD = {"brainrot": .7, "funny": .8, "competitive": 1., "cinematic": 1.6, "clean": .9}
TAIL = {"brainrot": 1.1, "funny": 1.1, "competitive": .9, "cinematic": 1.6, "clean": .9}
DEATH_HOLD = 2.2
DEATH_LEAD = 3.0


def interval(start, end, story, style, events=()):
    anchor = float(story["anchor"]["t"])
    left = story["setup"] - LEAD.get(style, .8)
    right = max(story["payoff"], anchor) + TAIL.get(style, 1.)
    deaths = [float(e["t"]) for e in events if e.get("kind") == "death" and e.get("precise")
              and start < float(e["t"]) < end]
    death = next((d for d in sorted(deaths) if d >= story["setup"]), None)
    if death is not None:
        # The tracked player is gone; hold briefly, never switch subject.
        right = min(right, death + DEATH_HOLD)
        left = min(left, death - DEATH_LEAD)
    left, right = max(start, left), min(end, right)
    if right - left < MIN_SECONDS:
        need = MIN_SECONDS - (right - left)
        grow = min(need, left - start)
        left -= grow
        need -= grow
        cap = end if death is None else min(end, death + DEATH_HOLD)
        right = min(cap, right + need)
    if right - left > MAX_SECONDS:
        left = right - MAX_SECONDS
    return round(left, 6), round(right, 6)


def motion(source, left, right, ffmpeg="ffmpeg", rate=4):
    """Mean absolute frame difference per sample on a tiny grey decode."""
    import numpy as np
    w, h = 96, 54
    raw = subprocess.run([ffmpeg, "-nostdin", "-v", "error", "-ss", f"{left:.3f}", "-i", str(source),
                          "-t", f"{right - left:.3f}", "-an", "-vf", f"fps={rate},scale={w}:{h}:flags=area,format=gray",
                          "-f", "rawvideo", "-"], capture_output=True, check=True, timeout=120,
                         **hidden_process()).stdout
    frames = np.frombuffer(raw, np.uint8)[: len(raw) // (w * h) * w * h].reshape(-1, h, w).astype(float)
    if len(frames) < 3:
        return [], rate
    diff = np.abs(np.diff(frames, axis=0)).mean(axis=(1, 2))
    return [float(v) for v in diff], rate


def quiet_runs(values, rate, offset, floor=None):
    if not values:
        return []
    ordered = sorted(values)
    active = ordered[int(len(ordered) * .75)] or 1.
    floor = floor if floor is not None else max(.35, .12 * active)
    runs, begin = [], None
    for i, v in enumerate(values + [floor + 1]):
        if v < floor and begin is None:
            begin = i
        elif v >= floor and begin is not None:
            runs.append((offset + (begin + 1) / rate, offset + (i + 1) / rate))
            begin = None
    return runs


def trim_downtime(source, left, right, story, ffmpeg="ffmpeg"):
    """Trim still footage at the head and tail. Inner stillness is reported,
    not cut, because a jump cut would break the setup-to-payoff continuity."""
    try:
        values, rate = motion(source, left, right, ffmpeg)
    except (subprocess.SubprocessError, OSError, ValueError):
        return left, right, {"downtime": "not measured"}
    runs = quiet_runs(values, rate, left)
    keep_from = story["setup"] - .3
    keep_to = max(story["payoff"], float(story["anchor"]["t"])) + .6
    new_left, new_right = left, right
    for a, b in runs:
        if a <= left + .3 and b > left + 1. and b <= keep_from:
            new_left = max(new_left, b - .4)
        if b >= right - .3 and a < right - 1. and a >= keep_to:
            new_right = min(new_right, a + .4)
    if new_right - new_left < MIN_SECONDS:
        new_left, new_right = left, right
    inner = [(round(a, 2), round(b, 2)) for a, b in runs
             if b - a >= 2.5 and a > new_left + .3 and b < new_right - .3]
    report = {"removed_head": round(new_left - left, 3), "removed_tail": round(right - new_right, 3),
              "inner_still_seconds": inner}
    return round(new_left, 6), round(new_right, 6), report
