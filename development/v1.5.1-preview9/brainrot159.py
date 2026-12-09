"""Brainrot/Funny: the clip the user picked is always edited.

Strict styles may reject a replay; comedic styles never leave a chosen short
replay unedited. Wins are joke material too (ironic hype, aura, overconfident
main-character energy), not only fails. Every confirmed beat can get its own
sound, and the user's animated GIFs can appear beside the action.
"""
from __future__ import annotations

import json
import subprocess

import editor158
import pacing158

SHORT_LIMIT = 90
FORCE = """The user picked this clip for this style. Do not reject it: return
accepted=true and find the funniest angle. A clean win, multi-kill or outplay
is valid material (ironic hype, aura, overconfident main-character energy),
not only fails. Choose the strongest supplied event as the payoff."""
# Natural-language briefs per kind of beat. The index decides the actual file.
BRIEFS = {
    "win": ({"meaning": "emphasis", "emotion": "hype", "intensity": "high", "description": "hype hit, aura"},
            {"meaning": "triumph", "emotion": "smug", "intensity": "high", "description": "smug cool reaction"}),
    "kill": ({"meaning": "emphasis", "emotion": "hype", "intensity": "high", "description": "boom hit"},
             {"meaning": "mockery", "emotion": "smug", "intensity": "high", "description": "laughing pointing reaction"}),
    "escape": ({"meaning": "relief", "emotion": "relief", "intensity": "medium", "description": "phew close call"},
               {"meaning": "surprise", "emotion": "shock", "intensity": "medium", "description": "shocked reaction"}),
    "fail": ({"meaning": "failure", "emotion": "disappointment", "intensity": "high", "description": "fail buzzer"},
             {"meaning": "mockery", "emotion": "joy", "intensity": "high", "description": "laughing reaction"}),
    "death": ({"meaning": "failure", "emotion": "disappointment", "intensity": "high", "description": "sad fail sound"},
              {"meaning": "mockery", "emotion": "joy", "intensity": "high", "description": "laughing at you"}),
    "surprise": ({"meaning": "surprise", "emotion": "shock", "intensity": "high", "description": "vine boom"},
                 {"meaning": "surprise", "emotion": "shock", "intensity": "high", "description": "shocked face"}),
}


def brief(kind, which):
    return dict(BRIEFS.get(kind, BRIEFS["surprise"])[which])


def motion_anchors(source, duration, ffmpeg, limit=3):
    """Busiest moments when no confirmed event exists. Marked as estimates."""
    try:
        values, rate = pacing158.motion(source, 0., duration, ffmpeg, rate=4)
    except (subprocess.SubprocessError, OSError, ValueError):
        return []
    order = sorted(range(len(values)), key=lambda i: -values[i])
    picked = []
    for i in order:
        t = (i + 1) / rate
        if 2. <= t <= duration - .8 and all(abs(t - p) >= 3 for p in picked):
            picked.append(t)
        if len(picked) == limit:
            break
    return [{"kind": "surprise", "t": round(t, 3), "interval": [round(t - .4, 3), round(t, 3)], "precise": True,
             "evidence": "motion peak (estimate, not a confirmed outcome)"} for t in sorted(picked)]


def fallback_story(events, start, end, style):
    """Deterministic edit when the model still declines a user-picked clip."""
    order = {"kill": 0, "win": 0, "death": 1, "fail": 1, "escape": 2, "surprise": 3}
    anchor = sorted(events, key=lambda e: (order.get(e["kind"], 4), -float(e["t"])))[0]
    t = float(anchor["t"])
    # Keep the whole run of beats leading into the payoff (e.g. every kill of a streak).
    chain = [float(e["t"]) for e in events if t - 12 <= float(e["t"]) <= t and "estimate" not in str(e.get("evidence"))]
    setup = max(start, min(chain or [t]) - 2.5)
    device = "freeze" if anchor["kind"] in ("death", "fail") else "overlay"
    sound, visual = brief(anchor["kind"], 0), brief(anchor["kind"], 1)
    return {"setup": min(setup, max(start, t - 3.)), "payoff": t, "anchor": anchor,
            "before": "Your selected moment builds up", "after": "The payoff lands",
            "concept": "Your pick, edited for " + style + " (model declined; rule-based edit)",
            "caption": "", "device": device, "sound": sound, "visual": visual, "music": "", "music_after": "",
            "forced": True}


def forced(analysis, events, backend, sample, ffmpeg, cancel):
    style = analysis["profile"]
    d = float(analysis["duration"])
    events = sorted({round(float(e["t"]), 2): e for e in events if 0 < float(e["t"]) < d}.values(),
                    key=lambda e: float(e["t"]))
    if not events:
        events = motion_anchors(analysis["source"], d, ffmpeg)
    if not events:
        return None, "No usable moment found"
    story = None
    try:
        times, frames = editor158.editor157.story_frames(analysis["source"], 0., d, events, sample, ffmpeg, cancel)
        evidence = [{"id": i, **{k: e[k] for k in ("kind", "t", "interval", "evidence")}} for i, e in enumerate(events)]
        prompt = (editor158.PROMPT + "\nStyle: " + editor158.STYLES[style] + "\n" + FORCE + "\nAllowed devices: "
                  + ", ".join(sorted(editor158.DEVICES[style])) + "\nEvents: " + json.dumps(evidence))
        story = editor158.story_decision(backend.infer(times, frames, prompt), times, events, style)
    except InterruptedError:
        raise
    except (ValueError, KeyError, TypeError, RuntimeError, OSError, subprocess.SubprocessError):
        story = None
    if story is None:
        story = fallback_story(events, 0., d, style)
    else:
        if not story.get("sound"):
            story["sound"] = brief(story["anchor"]["kind"], 0)
        if story.get("device") == "none":
            story["device"] = "overlay"
        if not story.get("visual"):
            story["visual"] = brief(story["anchor"]["kind"], 1)
    chain = [float(e["t"]) for e in events if float(story["anchor"]["t"]) - 12 <= float(e["t"]) <= float(story["anchor"]["t"])
             and "estimate" not in str(e.get("evidence"))]
    if chain:
        story["setup"] = min(story["setup"], max(0., min(chain) - 2.5))
    left, right = pacing158.interval(0., d, story, style, events)
    left, right, pacing = pacing158.trim_downtime(analysis["source"], left, right, story, ffmpeg)
    row = {"start": left, "end": right, "score": max([c.get("score", 0) for c in analysis.get("candidates", [])] or [0]),
           "story": story, "story_events": events, "story_window": [0., d], "pacing": pacing,
           "forced_brainrot": True, "verified_events": [e for e in events if "estimate" not in e["evidence"]],
           "semantic": {"perspective": "top-down", "summary": story["concept"], "events": [], "caption": ""}}
    return row, None


def extra_beats(cfg, candidate, start, clip, t, library, recent, used, embedder):
    """One distinct sound per other confirmed beat (e.g. each kill), max 3."""
    rows = json.loads(cfg.get("extra_sounds", "[]") or "[]")
    times = [t]
    for event in candidate.get("story_events", []):
        if len(times) >= 4 or not event.get("precise") or "estimate" in str(event.get("evidence", "")):
            continue
        at = round(editor158.effects158.output_time(cfg, clip, float(event["t"]) - start) + .08, 3)
        if not .2 <= at < clip - .3 or any(abs(at - x) < .7 for x in times):
            continue
        taken = set(used) | {row[1][5:] for row in rows if str(row[1]).startswith("file:")}
        options = editor158.assets158.rank(library, "sound", brief(event["kind"], 0), list(recent),
                                           max(.4, min(1.5, clip - at - .1)), embedder)
        sound = next((a for _, a, _ in options if a["path"] not in taken), None)
        if sound:
            used.append(sound["path"])
            rows.append([at, "file:" + sound["path"], editor158.sfx_volume(sound)])
            times.append(at)
    cfg["extra_sounds"] = json.dumps(sorted(rows))
    return times
