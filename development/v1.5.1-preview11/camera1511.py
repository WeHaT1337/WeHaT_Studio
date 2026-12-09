"""Automatic subject seed for top-down replays, including ultrawide.

The health-bar camera needs the player's own bar in nearly every frame, which
fails at low health, in red-tinted near-death frames and when the camera
moves. Smart Tracking (SAM 2.1 or click-to-track) follows the body instead and
only needs one good starting box. This finds the player's own green bar where
it is clearly visible and turns it into that box: the same thing a person does
by drawing the box in the editor.
"""
from __future__ import annotations

import math
import threading

import camera154

SEARCH_SECONDS = 3.0


def _center(b):
    return b[0] + b[2] / 2, b[1] + b[3] / 2


def bar_seed(source, start, end, meta, ffmpeg, search=SEARCH_SECONDS):
    """Return {"time","box","source"} or None. Box is normalized [l,t,r,b]."""
    w = min(meta["width"], 1720) // 2 * 2
    h = round(meta["height"] * w / meta["width"] / 2) * 2
    stop = min(end, start + search)
    if stop - start < .6 or h < 360:
        return None
    rows, _ = camera154.observations(source, start, stop, w, h, threading.Event(), lambda *_: None, ffmpeg)
    rate = camera154.RATE
    for i, row in enumerate(rows[:-2]):
        strong = [b for s, b in row if s >= .84]
        if len(strong) != 1:
            continue
        bar = strong[0]
        # The same bar must persist in the next two samples (not a particle or a single-frame match).
        follow = [any(s >= .78 and math.dist(_center(bar), _center(q)) < h * .08 for s, q in rows[j]) for j in (i + 1, i + 2)]
        if not all(follow):
            continue
        left, top, bw, bh = camera154.body(bar, w, h)
        # Bar plus the whole champion below it, with a margin for the tracker.
        bottom = min(h, bar[1] + bar[3] + bh * 1.55)
        top = max(0., bar[1] - bar[3])
        right = min(w, left + bw * 1.1)
        left = max(0., left - bw * .05)
        box = [round(left / w, 5), round(top / h, 5), round(right / w, 5), round(bottom / h, 5)]
        if not (0 <= box[0] < box[2] <= 1 and 0 <= box[1] < box[3] <= 1):
            continue
        return {"time": round(start + i / rate, 6), "box": box,
                "source": "player's own health bar, confirmed in 3 consecutive samples"}
    return None


def shift_timeline(cfg, delta):
    """Move the clip start later by delta seconds, keeping every timed edit on
    the same gameplay moment. Items that would fall before the new start go."""
    import json
    if delta <= 0:
        return cfg
    out = dict(cfg)
    out["start"] = f"{float(cfg['start']) + delta:.6f}"
    out["timeline_shift"] = round(float(cfg.get("timeline_shift") or 0) + delta, 6)

    def rows(key):
        try:
            value = json.loads(cfg.get(key) or "[]")
            return value if isinstance(value, list) else []
        except ValueError:
            return []
    out["extra_sounds"] = json.dumps([[round(t - delta, 4), n, v] for t, n, v in rows("extra_sounds") if t - delta >= .05])
    effects = []
    for r in rows("visual_effects"):
        a, b = r["start"] - delta, r["end"] - delta
        if b - max(a, 0.) >= .3:
            effects.append(dict(r, start=round(max(a, 0.), 4), end=round(b, 4)))
    out["visual_effects"] = json.dumps(effects)
    out["freeze_frames"] = json.dumps([dict(r, at=round(r["at"] - delta, 4)) for r in rows("freeze_frames") if r["at"] - delta >= .15])
    out["silence_windows"] = json.dumps([[round(a - delta, 4), round(b - delta, 4)] for a, b in rows("silence_windows") if a - delta >= 0])
    out["music_cues"] = json.dumps([dict(r, start=round(max(0., r["start"] - delta), 4), end=round(r["end"] - delta, 4))
                                    for r in rows("music_cues") if r["end"] - delta > .4])
    if cfg.get("music_stop_at"):
        stop = float(cfg["music_stop_at"]) - delta
        out["music_stop_at"] = f"{stop:.3f}" if stop >= .1 else ""
    if cfg.get("speed_ramp"):
        r = json.loads(cfg["speed_ramp"])
        out["speed_ramp"] = json.dumps(dict(r, start=round(r["start"] - delta, 4), end=round(r["end"] - delta, 4))) if r["start"] - delta >= 0 else ""
    lines = []
    for line in str(cfg.get("captions") or "").splitlines():
        try:
            a, b, text = line.split("|", 2)
            a, b = float(a) - delta, float(b) - delta
            if a >= 0:
                lines.append(f"{a:.3f} | {b:.6f} | {text.strip()}")
        except ValueError:
            continue
    out["captions"] = "\n".join(lines)
    return out


# ------------------------------------------------------------ bar tracking
MIN_CLEAN = .70   # the Smart Tracking confirmation threshold
MAX_HOLD = 4.0    # longest gap bridged by holding/interpolating, seconds
USE_OUTLINE = True
GLOBAL_AFTER = 1.0  # seconds lost before searching the whole frame


def _edges(gray):
    import cv2
    import numpy as np
    gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0)
    gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1)
    return np.hypot(gx, gy)


def _green(rgb):
    import numpy as np
    r, g, b = rgb.astype(np.int16).transpose(2, 0, 1)
    return (g >= 90) & (g - r >= 18) & (g - b >= 18)


def track_bar(frames, rate, w, h):
    """Follow the player's own bar frame (outline + level badge), which keeps
    its shape at any health. A match must show green fill at the bar's left
    edge (own bar: allies are blue, enemies red) and lie outside the static
    HUD. Lost for a moment: search nearby, then reacquire anywhere when exactly
    one own bar is visible. Returns [(bar or None, score or 0)] per frame."""
    import cv2
    import numpy as np
    import league_beta6
    start = None
    for i, f in enumerate(frames[:max(1, int(rate * 3))]):
        mine = [q for s, q in league_beta6.bars(f) if s >= .84]
        if len(mine) == 1:
            start, (x, y, bw, bh) = i, mine[0]
            break
    if start is None:
        return None
    pad = int(bh * 2.2)
    tx, ty = max(0, x - pad), max(0, y - bh)
    tw, th = bw + pad + 4, bh * 3 + 2
    dx, dy = x - tx, y - ty
    gray = lambda f: cv2.cvtColor(f, cv2.COLOR_RGB2GRAY)
    template = _edges(gray(frames[start])[ty:ty + th, tx:tx + tw])
    # Two views of the same bar: the full one (segment ticks help at similar
    # health) and one without the fill, whose edge moves as health changes.
    outline = template.copy()
    outline[max(0, dy - 1):dy + bh + 1, dx + 2:dx + bw - 1] = 0
    pos, lost = (tx, ty), 0
    out = [(None, 0.)] * start + [((x, y, bw, bh), 1.)]
    for f in frames[start + 1:]:
        radius = int(h * (.08 + .1 * min(1, lost / rate))) if lost < rate * GLOBAL_AFTER else w
        x0, y0 = max(0, pos[0] - radius), max(0, pos[1] - radius)
        x1, y1 = min(w, pos[0] + tw + radius), min(h, pos[1] + th + radius)
        area = f[y0:y1, x0:x1]
        found = None
        if area.shape[0] > th and area.shape[1] > tw:
            edge = _edges(gray(area))
            res = cv2.matchTemplate(edge, template, cv2.TM_CCOEFF_NORMED)
            if USE_OUTLINE:
                res = np.maximum(res, cv2.matchTemplate(edge, outline, cv2.TM_CCOEFF_NORMED))
            green = _green(area)
            for _ in range(12):
                _, score, _, loc = cv2.minMaxLoc(res)
                if score < .40:
                    break
                bx, by = loc[0] + dx, loc[1] + dy
                strip = green[by:by + bh, bx:bx + max(3, bw // 5)]
                gx, gy = x0 + bx, y0 + by
                if strip.size and strip.mean() >= .25 and gy < h * .80 and not league_beta6.blocked((gx, gy, bw, bh), w, h):
                    found = ((gx, gy, bw, bh), float(score))
                    break
                cv2.rectangle(res, (loc[0] - tw // 2, loc[1] - th // 2), (loc[0] + tw // 2, loc[1] + th // 2), -1, -1)
        if found is None and lost >= 2:
            mine = [q for s, q in league_beta6.bars(f) if s >= .84]
            if len(mine) == 1:
                found = (tuple(mine[0]), .84)
        if found:
            (bx, by, _, _), _ = found
            pos, lost = (max(0, bx - dx), max(0, by - dy)), 0
            out.append(found)
        else:
            lost += 1
            out.append((None, 0.))
    return out


def bar_track_path(source, start, end, w, h, enemies, duration, ffmpeg, budget=42):
    """Camera path for camera154 when its strict per-frame bar check fails."""
    import subprocess
    import numpy as np
    import combat_beta65
    rate = camera154.RATE
    raw = subprocess.run([ffmpeg, "-nostdin", "-v", "error", "-ss", f"{start:.3f}", "-i", str(source), "-t", f"{end - start:.3f}",
                          "-an", "-vf", f"fps={rate * 2},scale={w}:{h}:flags=area", "-pix_fmt", "rgb24", "-f", "rawvideo", "-"],
                         capture_output=True, check=True, timeout=600).stdout
    frames = np.frombuffer(raw, np.uint8)[: len(raw) // (w * h * 3) * w * h * 3].reshape(-1, h, w, 3)
    fine = track_bar(frames, rate * 2, w, h)
    if not fine:
        raise ValueError("Player's own health bar not found")
    # Back to the camera's sample rate: a sample is observed if either sub-frame matched.
    n = len(enemies)
    samples = []
    for i in range(n):
        pair = [fine[j] for j in (2 * i, 2 * i + 1) if j < len(fine)]
        best = max(pair, key=lambda r: r[1]) if pair else (None, 0.)
        samples.append(best[0])
    known = [i for i, b in enumerate(samples) if b]
    if not known or len(known) < MIN_CLEAN * n:
        raise ValueError(f"Player tracked in {100 * len(known) / max(1, n):.0f}% of samples (needs 70%)")
    gaps = [b - a for a, b in zip(known, known[1:])] + [known[0], n - 1 - known[-1]]
    if max(gaps) / rate > MAX_HOLD:
        raise ValueError("Player lost for too long for a safe automatic crop")
    boxes, confidence = [], []
    for i in range(n):
        if samples[i]:
            boxes.append(camera154.body(samples[i], w, h))
            confidence.append(1.)
            continue
        before = max((k for k in known if k < i), default=None)
        after = min((k for k in known if k > i), default=None)
        a, b = samples[before] if before is not None else None, samples[after] if after is not None else None
        if a and b:
            f = (i - before) / (after - before)
            bar = tuple(p + (q - p) * f for p, q in zip(a, b))
        else:
            bar = a or b  # hold the last (or first) position
        boxes.append(camera154.body(bar, w, h))
        confidence.append(0.)
    choices = []
    for zoom_factor, smoothing in ((1.12, 36), (1.0, 55), (1.08, 36)):
        opt = {"rate": rate, "zoom": zoom_factor, "combat_min_zoom": 1.0, "smoothing": smoothing, "keyframe_budget": budget}
        choices.append(combat_beta65.plan(boxes, confidence, w, h, opt, duration, observations=enemies, conservative_zoom=False))
    observed = sum(v > 0 for v in confidence)
    maximum = int(observed * .02)
    safe = [p for p in choices if len(p[2]) <= maximum]
    points, zoom, flags, curve, extra = (max(safe, key=lambda p: (p[4].get("enemy_bar_fit_percent") or 0, -len(p[2])))
                                         if safe else min(choices, key=lambda p: len(p[2])))
    fit = 1 - len(flags) / max(1, observed)
    if fit < .95:
        raise ValueError("Camera cannot keep the player inside the vertical crop")
    return {"points": points, "zoom": zoom, "zoom_curve": curve, "duration": duration, "uncertain": [],
            "confidence": confidence, "boxes": boxes, "sample_rate": rate, "analysis_resolution": [w, h],
            "frames": n, "enemy_cues": extra.get("enemy_cues", []),
            "camera_review": {"method": "player's own bar tracked by outline and green fill; gaps held",
                              "observed": observed, "total": n, "interpolated": n - observed,
                              "tracked_percent": round(100 * observed / n, 1), "longest_hold_seconds": round(max(gaps) / rate, 2),
                              "estimated_body_fit_percent": round(100 * fit, 2), "framing_flags": flags,
                              "enemy_bar_fit_percent": extra.get("enemy_bar_fit_percent"),
                              "min_zoom": min(z for _, z in curve)}}
