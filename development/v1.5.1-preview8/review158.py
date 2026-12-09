"""Review the rendered vertical video, revise once, or reject.

Checks are measurements or explicit heuristics, reported as such:
- technical: decode, 9:16, duration, A/V alignment, silence (Preview 7)
- duplicate HUD: a pasted HUD panel that also appears in the gameplay crop
  (normalized template match on decoded output frames)
- obstruction: automatic overlays over the projected player/enemy boxes
- tracking: player box leaving the safe area, sudden jumps (possible switch)
- effects: timing against the story anchor, repetition within a clip and
  across recent renders
- mix: integrated loudness, true peak, effect level against the bed
- pacing: length outside 6-25 s (advisory), still stretches over 2.5 s
"""
from __future__ import annotations

import json
import math
import re
import subprocess

import effects158
import pacing158
import review157

try:
    from highlights import hidden_process
except ImportError:  # pragma: no cover
    def hidden_process():
        return {}

FIXABLE = ("obstruct", "duplicate hud", "effect much louder", "effect is inaudible", "repeated asset",
           "loudness", "true peak")


def _frames(path, ffmpeg, duration, rate=2, size=(540, 960)):
    import numpy as np
    w, h = size
    raw = subprocess.run([ffmpeg, "-nostdin", "-v", "error", "-i", str(path), "-an", "-vf",
                          f"fps={rate},scale={w}:{h}:flags=area,format=gray", "-f", "rawvideo", "-"],
                         capture_output=True, check=True, timeout=max(60, duration * 6), **hidden_process()).stdout
    n = len(raw) // (w * h)
    return np.frombuffer(raw, np.uint8)[: n * w * h].reshape(n, h, w), rate


def structured(image, cells=(4, 2), minimum=5):
    """True when strong edges spread over most grid cells. A plain step edge
    or a flat band matches anything and is not evidence of a duplicate HUD."""
    import cv2
    import numpy as np
    gx = cv2.Sobel(image, cv2.CV_32F, 1, 0)
    gy = cv2.Sobel(image, cv2.CV_32F, 0, 1)
    strong = np.hypot(gx, gy) > 60
    h, w = strong.shape
    cx, cy = cells
    hits = 0
    for i in range(cx):
        for j in range(cy):
            cell = strong[j * h // cy:(j + 1) * h // cy, i * w // cx:(i + 1) * w // cx]
            hits += cell.size > 0 and cell.mean() > .04
    return hits >= minimum


def duplicate_hud(frames, panels, threshold=.72):
    """Frames where a HUD panel also appears in the gameplay at a scale the
    camera geometry allows."""
    import cv2
    import numpy as np
    out = []
    for name, (ox, oy, ow, oh), (low, high) in panels:
        scale = frames.shape[2] / 1080 if len(frames) else 1
        x, y, w, h = (int(round(v * scale)) for v in (ox, oy, ow, oh))
        hits, best = 0, 0.
        for frame in frames:
            tpl = frame[y:y + h, x:x + w]
            if tpl.size == 0 or tpl.std() < 6 or w < 12 or h < 6:
                continue
            masked = frame.copy()
            masked[max(0, y - 2):y + h + 2, max(0, x - 2):x + w + 2] = int(frame.mean())
            score = 0.
            for s in np.geomspace(low * .85, high * 1.15, 12):
                tw, th = int(w * s), int(h * s)
                if tw < 24 or th < 8 or tw >= masked.shape[1] or th >= masked.shape[0]:
                    continue
                small = cv2.resize(tpl, (tw, th), interpolation=cv2.INTER_AREA)
                if small.std() < 4 or not structured(small):
                    continue
                score = max(score, float(cv2.matchTemplate(masked, small, cv2.TM_CCOEFF_NORMED).max()))
            best = max(best, score)
            hits += score >= threshold
        out.append({"panel": name, "frames_matched": hits, "frames": len(frames),
                    "best_score": round(best, 3)})
    return out


def zoom_range(cfg):
    values = [1.]
    if cfg.get("zoom_on"):
        values.append(float(cfg.get("zoom_factor", 1.5)))
        values += [float(v) for _, v in cfg.get("camera_zoom_curve") or []]
    return min(values), max(values)


def panels(cfg, meta):
    """Pasted HUD panels with the scale range at which the same source pixels
    can appear in the gameplay layer (full frame up to the tightest crop)."""
    try:
        import hud141
        regions = hud141.active_regions(hud141.parse(cfg.get("hud_overlays", "[]")))
        w, h = meta["width"], meta["height"]
        _, zmax = zoom_range(cfg)
        rows = []
        for r in regions:
            _, _, cw, _, ow, oh, ox, oy = hud141.geometry(r, w, h)
            panel = ow / cw  # output pixels per source pixel in the panel
            widest = 1080 / w  # whole source width visible
            tightest = 1080 * zmax / min(w, h * 9 / 16)
            rows.append((r["name"], (ox, oy, ow, oh), (widest / panel, tightest / panel)))
        return rows
    except (ImportError, ValueError, KeyError):
        return []


def loudness(path, ffmpeg, duration):
    run = subprocess.run([ffmpeg, "-nostdin", "-hide_banner", "-i", str(path), "-vn", "-af", "ebur128=peak=true",
                          "-f", "null", "-"], capture_output=True, text=True, errors="replace",
                         timeout=max(60, duration * 6), **hidden_process())
    text = run.stderr
    momentary = [(float(t), float(m)) for t, m in re.findall(r"t:\s*([\d.]+)\s+TARGET:\S+ LUFS\s+M:\s*(-?[\d.]+)", text)]
    summary = text[text.rfind("Summary:"):] if "Summary:" in text else ""
    integrated = re.search(r"I:\s*(-?[\d.]+) LUFS", summary)
    peak = re.search(r"Peak:\s*(-?[\d.]+|-inf) dBFS", summary)
    return {
        "integrated_lufs": float(integrated.group(1)) if integrated else None,
        "true_peak_dbfs": float(peak.group(1)) if peak and peak.group(1) != "-inf" else None,
        "momentary": momentary,
    }


def _window(momentary, a, b):
    vals = [m for t, m in momentary if a <= t <= b and m > -70]
    return vals


def effect_levels(momentary, cues):
    """Level of each effect. Isolated effects (alone in a freeze gap or a
    comedic silence) are judged by absolute loudness, others by the jump over
    the bed just before them."""
    rows = []
    for t, isolated in cues:
        after = _window(momentary, t + .1, t + .6)
        if not after:
            continue
        if isolated:
            rows.append({"t": round(t, 3), "isolated": True, "momentary_lufs": round(max(after), 2)})
            continue
        before = _window(momentary, t - 1.3, t - .2)
        if not before:
            continue
        before.sort()
        rows.append({"t": round(t, 3), "rise_lu": round(max(after) - before[len(before) // 2], 2)})
    return rows


def _boxes_out(track, clip, cfg, slow_on=False):
    """Camera samples mapped to edited output time (before freezes)."""
    out = []
    for t, x0, y0, x1, y1 in track:
        out.append((effects158.output_time(cfg, clip, t, slow_on), (x0, y0, x1, y1)))
    return out


def _area(r):
    return max(0., r[2] - r[0]) * max(0., r[3] - r[1])


def _inter(a, b):
    return _area((max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])))


def overlay_rect(row):
    s = row["size"]
    h = s if row.get("auto_reaction") else s * 1080 / 1920
    return (row["x"] - s / 2, row["y"] - h / 2, row["x"] + s / 2, row["y"] + h / 2)


def geometry_checks(cfg, camera, duration):
    faults, advisories, metrics = [], [], {}
    track = (camera or {}).get("track") or []
    enemies = (camera or {}).get("enemy_track") or []
    if not track:
        advisories.append("Tracking not reviewed: no camera path for this render")
        return faults, advisories, metrics
    clip = float(cfg["end"]) - float(cfg["start"])
    player = _boxes_out(track, clip, cfg)
    outside = 0
    for _, (x0, y0, x1, y1) in player:
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        outside += not (.05 <= cx <= .95 and .08 <= cy <= .92)
    share = outside / max(1, len(player))
    jumps = [round(a[0], 2) for a, b in zip(player, player[1:])
             if math.dist(((a[1][0] + a[1][2]) / 2, (a[1][1] + a[1][3]) / 2),
                          ((b[1][0] + b[1][2]) / 2, (b[1][1] + b[1][3]) / 2)) > .35]
    metrics.update(player_outside_safe_area_percent=round(100 * share, 1), sudden_jumps_at=jumps,
                   death_hold_seconds=(camera or {}).get("death_hold_seconds"))
    if share > .10:
        faults.append(f"Tracking: player outside the safe area for {100 * share:.0f}% of samples")
    if jumps:
        faults.append("Tracking: sudden camera-subject jump (possible identity switch) at " + ", ".join(map(str, jumps)) + " s")
    targets = player + _boxes_out(enemies, clip, cfg)
    try:
        rows = json.loads(cfg.get("visual_effects", "[]"))
    except ValueError:
        rows = []
    blocked = []
    for i, row in enumerate(rows):
        if row.get("kind") != "Media overlay":
            continue
        rect = overlay_rect(row)
        hits = [_inter(rect, box) / max(1e-6, _area(box)) for t, box in targets if row["start"] - .1 <= t <= row["end"] + .1]
        if hits and max(hits) > .15:
            blocked.append(i)
    if blocked:
        metrics["obstructing_overlays"] = blocked
        faults.append(f"Overlay would obstruct the player or a relevant enemy ({len(blocked)})")
    return faults, advisories, metrics


def cues(cfg, duration):
    """(edited time before freezes, final time, name, volume) for each effect."""
    import sound1494
    out = []
    try:
        for t, name, v in sound1494.rows(cfg.get("extra_sounds", "[]"), duration):
            out.append((float(t), _shift(cfg, duration, float(t)), name, float(v)))
    except (ValueError, TypeError, ImportError):
        pass
    extra = 0.
    for r in effects158.freezes(cfg, duration):
        if r["sound"]:
            out.append((r["at"], r["at"] + extra, "file:" + r["sound"], r["sound_volume"]))
        extra += r["duration"]
    return out


def silences_final(cfg, duration):
    """Freeze gaps and comedic-silence windows on the final timeline."""
    out, extra = [], 0.
    for r in effects158.freezes(cfg, duration):
        out.append((r["at"] + extra, r["at"] + extra + r["duration"]))
        extra += r["duration"]
    out += [(_shift(cfg, duration, a), _shift(cfg, duration, b)) for a, b in effects158.silences(cfg, duration)]
    return out


def _shift(cfg, duration, t):
    """Pre-freeze output time to final time."""
    return t + sum(r["duration"] for r in effects158.freezes(cfg, duration) if r["at"] < t)


def inspect(path, cfg, meta, expected, audio_expected, ffmpeg, ffprobe, camera=None, story_time=None, history=()):
    base_duration = expected - effects158.extra_duration(cfg, expected)
    report = review157.inspect(path, expected, audio_expected, ffmpeg, ffprobe)
    faults, advisories, metrics = list(report["faults"]), [], dict(report)
    metrics.pop("faults", None)
    if "Full video/audio decode failed" in faults:
        return {"faults": faults, "advisories": advisories, "metrics": metrics}
    # Duplicate HUD
    shown = panels(cfg, meta)
    if shown:
        try:
            frames, _ = _frames(path, ffmpeg, expected, rate=1, size=(1080, 1920))
            dup = duplicate_hud(frames, shown)
            metrics["duplicate_hud"] = dup
            if any(d["frames"] and d["frames_matched"] / d["frames"] >= .3 for d in dup):
                faults.append("Duplicate HUD: the pasted HUD panel is also visible in the gameplay crop")
        except (subprocess.SubprocessError, OSError, ValueError, ImportError) as exc:
            advisories.append("Duplicate-HUD check unavailable: " + str(exc)[:80])
    # Tracking and obstruction
    f, a, m = geometry_checks(cfg, camera, base_duration)
    faults += f
    advisories += a
    metrics.update(m)
    # Effects
    timeline = cues(cfg, base_duration)
    try:
        rows = json.loads(cfg.get("visual_effects", "[]"))
    except ValueError:
        rows = []
    used = [name[5:] for _, _, name, _ in timeline if name.startswith("file:")] + [r["path"] for r in rows if r.get("path")]
    if len(used) != len(set(used)):
        faults.append("Repeated asset inside one clip")
    recent = [p for job in list(history)[-3:] for p in job]
    stale = sorted({p for p in set(used) if recent.count(p) >= 2})
    if stale:
        metrics["repeated_assets"] = stale
        faults.append("Repeated asset across recent renders")
    if story_time is not None:
        late = [round(t - story_time, 2) for t, _, _, _ in timeline if abs(t - story_time) > .3]
        if late:
            faults.append("Effect is mistimed against the payoff by " + ", ".join(f"{d:+.2f}" for d in late) + " s")
    if len([r for r in rows if r.get("kind") in ("Media overlay", "Cutaway")]) + len(timeline) > 4:
        advisories.append("Many effects in one clip; check that the joke is not buried")
    # Mix
    if report["duration_seconds"]:
        try:
            loud = loudness(path, ffmpeg, expected)
            metrics.update(integrated_lufs=loud["integrated_lufs"], true_peak_dbfs=loud["true_peak_dbfs"])
            if audio_expected and loud["integrated_lufs"] is not None and not -24 <= loud["integrated_lufs"] <= -9:
                faults.append(f"Loudness {loud['integrated_lufs']:.1f} LUFS is outside -24..-9")
            if loud["true_peak_dbfs"] is not None and loud["true_peak_dbfs"] > -.5:
                faults.append(f"True peak {loud['true_peak_dbfs']:.1f} dBFS risks clipping")
            quiet = silences_final(cfg, base_duration)
            levels = effect_levels(loud["momentary"], [(final, any(a - .05 <= final <= b for a, b in quiet))
                                                       for _, final, _, _ in timeline])
            metrics["effect_levels"] = levels
            if any(r.get("rise_lu", 0) > 14 for r in levels):
                faults.append("Sound effect much louder than the game mix (>14 LU jump)")
            if any(r.get("rise_lu", 1) < .5 or r.get("momentary_lufs", 0) < -45 for r in levels):
                faults.append("Sound effect is inaudible over the mix")
        except (subprocess.SubprocessError, OSError, ValueError) as exc:
            advisories.append("Loudness check unavailable: " + str(exc)[:80])
    # Pacing
    if not pacing158.MIN_SECONDS - .05 <= expected <= pacing158.MAX_SECONDS + .05:
        advisories.append(f"Length {expected:.1f} s is outside the 6-25 s target")
    try:
        values, rate = pacing158.motion(path, 0., expected, ffmpeg, rate=4)
        held = [(_shift(cfg, base_duration, r["at"]), _shift(cfg, base_duration, r["at"]) + r["duration"])
                for r in effects158.freezes(cfg, base_duration)]
        still = [(a, b) for a, b in pacing158.quiet_runs(values, rate, 0., floor=.35)
                 if b - a >= 2.5 and not any(x - .2 <= a and b <= y + .2 for x, y in held)]
        metrics["still_seconds"] = [(round(a, 2), round(b, 2)) for a, b in still]
        if still:
            faults.append("Downtime: still footage for over 2.5 s")
    except (subprocess.SubprocessError, OSError, ValueError) as exc:
        advisories.append("Motion check unavailable: " + str(exc)[:80])
    return {"faults": faults, "advisories": advisories, "metrics": metrics}


def revise(cfg, report):
    """One automatic revision. Returns (new_cfg, changes) or (None, reasons)."""
    faults = [f.lower() for f in report["faults"]]
    blocking = [f for f in report["faults"] if not any(key in f.lower() for key in FIXABLE)]
    if blocking:
        return None, blocking
    new, changes = dict(cfg), []
    if any("obstruct" in f for f in faults):
        rows = json.loads(new.get("visual_effects", "[]"))
        bad = set(report["metrics"].get("obstructing_overlays", []))
        new["visual_effects"] = json.dumps([r for i, r in enumerate(rows) if i not in bad])
        changes.append("Removed overlays that covered the action")
    if any("duplicate hud" in f for f in faults):
        new["hud_overlays"] = "[]"
        changes.append("Removed the pasted HUD panel; the native HUD stays in the crop")
    if any("repeated asset" in f for f in faults):
        stale = set(report["metrics"].get("repeated_assets", []))
        rows = json.loads(new.get("extra_sounds", "[]"))
        seen, keep = set(), []
        for row in rows:
            p = row[1][5:] if str(row[1]).startswith("file:") else row[1]
            if p in stale or p in seen:
                continue
            seen.add(p)
            keep.append(row)
        new["extra_sounds"] = json.dumps(keep)
        vis = json.loads(new.get("visual_effects", "[]"))
        new["visual_effects"] = json.dumps([r for r in vis if r.get("path") not in stale])
        changes.append("Dropped repeated assets")
    level = next((f for f in faults if "louder" in f or "inaudible" in f), None)
    if level:
        factor = .45 if "louder" in level else 1.8
        rows = json.loads(new.get("extra_sounds", "[]"))
        new["extra_sounds"] = json.dumps([[t, n, int(max(5, min(100, v * factor)))] for t, n, v in rows])
        frz = json.loads(new.get("freeze_frames", "[]") or "[]")
        for r in frz:
            if r.get("sound"):
                r["sound_volume"] = int(max(5, min(100, r.get("sound_volume", 60) * factor)))
        new["freeze_frames"] = json.dumps(frz)
        changes.append("Rebalanced sound-effect level")
    if any("loudness" in f or "true peak" in f for f in faults):
        new["audio_normalize"] = "On"
        changes.append("Enabled loudness normalization")
    return new, changes
