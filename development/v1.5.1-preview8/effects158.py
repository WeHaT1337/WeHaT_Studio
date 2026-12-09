"""Timeline devices for Preview 8: freeze frames, comedic silence, music
changes, stepped speed ramps, chroma-keyed overlays and full-screen cutaways.

Every value is validated and bounded. Project files never provide filter
strings. Output-time values refer to the edited timeline before any freeze is
inserted; freezes extend the final video by their own length.
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

AUDIO_EXTS = {".wav", ".mp3", ".ogg", ".m4a", ".flac", ".aac"}
MAX_FREEZES = 2
MAX_SILENCES = 3
MAX_MUSIC_CUES = 3
RAMP_STEPS = (.82, .65)


def _num(value, lo, hi, label):
    try:
        v = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{label} must be a number") from None
    if not math.isfinite(v) or not lo <= v <= hi:
        raise ValueError(f"{label} must be between {lo:g} and {hi:g}")
    return v


def _json(cfg, key, default):
    raw = cfg.get(key, default)
    if isinstance(raw, str):
        raw = json.loads(raw or json.dumps(default))
    return raw


def _audio_path(value, label):
    p = Path(str(value or ""))
    if not p.is_absolute() or p.suffix.casefold() not in AUDIO_EXTS or not p.is_file():
        raise ValueError(f"{label} must be an existing local audio file")
    return str(p.resolve())


def freezes(cfg, duration):
    rows = _json(cfg, "freeze_frames", [])
    if not isinstance(rows, list) or len(rows) > MAX_FREEZES:
        raise ValueError(f"Use up to {MAX_FREEZES} freeze frames")
    out = []
    for r in rows:
        if not isinstance(r, dict):
            raise ValueError("Invalid freeze frame")
        at = _num(r.get("at"), .1, max(.1, duration - .05), "Freeze time")
        d = _num(r.get("duration"), .2, 1.5, "Freeze length")
        row = {"at": round(at, 4), "duration": round(d, 4), "sound": None, "sound_volume": 60.}
        if r.get("sound"):
            row["sound"] = _audio_path(r["sound"], "Freeze sound")
            row["sound_volume"] = _num(r.get("sound_volume", 60), 0, 100, "Freeze sound volume")
        out.append(row)
    out.sort(key=lambda r: r["at"])
    if any(b["at"] - a["at"] < .5 for a, b in zip(out, out[1:])):
        raise ValueError("Freeze frames must be at least 0.5 s apart")
    return out


def extra_duration(cfg, duration):
    return round(sum(r["duration"] for r in freezes(cfg, duration)), 6)


def silences(cfg, duration):
    rows = _json(cfg, "silence_windows", [])
    if not isinstance(rows, list) or len(rows) > MAX_SILENCES:
        raise ValueError(f"Use up to {MAX_SILENCES} silence windows")
    out = []
    for r in rows:
        a = _num(r[0], 0, duration, "Silence start")
        b = _num(r[1], 0, duration, "Silence end")
        if not .1 <= b - a <= 1.5:
            raise ValueError("Comedic silence must last 0.1–1.5 s")
        out.append((round(a, 4), round(b, 4)))
    return sorted(out)


def music_cues(cfg, duration):
    rows = _json(cfg, "music_cues", [])
    if not isinstance(rows, list) or len(rows) > MAX_MUSIC_CUES:
        raise ValueError(f"Use up to {MAX_MUSIC_CUES} music changes")
    out = []
    for r in rows:
        if not isinstance(r, dict):
            raise ValueError("Invalid music change")
        a = _num(r.get("start"), 0, duration, "Music change start")
        b = _num(r.get("end", duration), 0, duration, "Music change end")
        if b - a < .3:
            raise ValueError("Music change must last at least 0.3 s")
        out.append({"path": _audio_path(r.get("path"), "Music change"), "start": round(a, 4), "end": round(b, 4),
                    "volume": _num(r.get("volume", 15), 0, 100, "Music change volume"),
                    "fade": _num(r.get("fade", .15), 0, 2, "Music change fade")})
    return out


def music_stop(cfg, duration):
    value = cfg.get("music_stop_at", "")
    if value in ("", None):
        return None
    return round(_num(value, .1, duration, "Music stop"), 4)


def ramp(cfg, clip_length):
    raw = cfg.get("speed_ramp", "")
    if not raw:
        return None
    r = json.loads(raw) if isinstance(raw, str) else raw
    if not isinstance(r, dict):
        raise ValueError("Invalid speed ramp")
    a = _num(r.get("start"), 0, clip_length, "Ramp start")
    b = _num(r.get("end"), 0, clip_length, "Ramp end")
    low = _num(r.get("min_speed", .5), .5, .95, "Ramp speed")
    if not .6 <= b - a <= 6:
        raise ValueError("Speed ramp must cover 0.6–6 s of source")
    return {"start": a, "end": b, "min_speed": low}


def ramp_bounds(cfg, clip_length, slow_on):
    r = None if slow_on else ramp(cfg, clip_length)
    if not r:
        return set()
    a, b = r["start"], r["end"]
    edge = min(.45, (b - a) * .3) / len(RAMP_STEPS)
    points = {a, b}
    for i in range(1, len(RAMP_STEPS) + 1):
        points |= {a + i * edge, b - i * edge}
    return {round(p, 6) for p in points}


def ramp_speed(cfg, clip_length, t, slow_on):
    """Stepped ease: 1 -> .82 -> .65 -> min -> .65 -> .82 -> 1."""
    r = None if slow_on else ramp(cfg, clip_length)
    if not r or not r["start"] <= t < r["end"]:
        return 1.
    a, b = r["start"], r["end"]
    edge = min(.45, (b - a) * .3) / len(RAMP_STEPS)
    steps = [max(r["min_speed"], s) for s in RAMP_STEPS]
    for i, s in enumerate(steps):
        if t < a + (i + 1) * edge or t >= b - (i + 1) * edge:
            return s
    return r["min_speed"]


def output_time(cfg, clip_length, t, slow_on=False):
    """Map clip-relative source time to edited output time (ramp only)."""
    bounds = sorted({0., clip_length} | ramp_bounds(cfg, clip_length, slow_on))
    out = 0.
    for left, right in zip(bounds, bounds[1:]):
        speed = ramp_speed(cfg, clip_length, (left + right) / 2, slow_on)
        if t <= right:
            return out + max(0., t - left) / speed
        out += (right - left) / speed
    return out


# ------------------------------------------------------------- filters
def bed_gate(cfg, duration, music=False):
    """Mute game (and music) during comedic silence; stop the main music."""
    parts = []
    windows = silences(cfg, duration)
    if windows:
        expr = "+".join(f"between(t,{a:.4f},{b:.4f})" for a, b in windows)
        parts.append(f",volume=0:enable='{expr}'")
    stop = music_stop(cfg, duration) if music else None
    if stop is not None:
        fade = min(.15, stop)
        parts.append(f",afade=t=out:st={stop - fade:.4f}:d={fade:.4f}")
    return "".join(parts)


def add_music_cues(cfg, cmd, filters, audio, idx, duration):
    for j, cue in enumerate(music_cues(cfg, duration)):
        length = cue["end"] - cue["start"]
        fade = min(cue["fade"], length / 2)
        cmd += ["-stream_loop", "-1", "-i", cue["path"]]
        tag = f"[mcue{j}]"
        chain = (f"[{idx}:a:0]aresample=48000,aformat=channel_layouts=stereo,atrim=duration={length:.4f},"
                 f"asetpts=PTS-STARTPTS,volume={cue['volume'] / 100:.4f}")
        if fade:
            chain += f",afade=t=in:st=0:d={fade:.4f},afade=t=out:st={length - fade:.4f}:d={fade:.4f}"
        chain += f",adelay={round(cue['start'] * 1000)}:all=1,apad,atrim=duration={duration:.6f}{tag}"
        filters.append(chain)
        audio.append(tag)
        idx += 1
    return idx


def is_bed(tag):
    return tag in ("[game]", "[music]") or tag.startswith("[mcue")


def freeze_chain(cfg, duration, fps):
    """FFmpeg loop filters that hold one frame. Later freezes first, so
    earlier frame indices are not shifted."""
    chain = ""
    for r in sorted(freezes(cfg, duration), key=lambda r: -r["at"]):
        frame = max(0, round(r["at"] * fps))
        count = max(1, round(r["duration"] * fps))
        chain += f"loop=loop={count}:size=1:start={frame},"
    if chain:
        chain += "setpts=N/FRAME_RATE/TB,"
    return chain


def freeze_audio(cfg, filters, cmd, label, idx, duration):
    """Insert a silent gap (or a chosen sting) into the mix at each freeze."""
    rows = freezes(cfg, duration)
    if not rows:
        return label, idx
    pieces, edges = [], [0.] + [r["at"] for r in rows] + [duration]
    filters.append(f"{label}asplit={len(rows) + 1}" + "".join(f"[fzsrc{i}]" for i in range(len(rows) + 1)))
    for i, (a, b) in enumerate(zip(edges, edges[1:])):
        filters.append(f"[fzsrc{i}]atrim=start={a:.6f}:end={b:.6f},asetpts=PTS-STARTPTS[fzpart{i}]")
        pieces.append(f"[fzpart{i}]")
        if i < len(rows):
            r = rows[i]
            gap = f"[fzgap{i}]"
            if r["sound"]:
                cmd += ["-i", r["sound"]]
                filters.append(f"[{idx}:a:0]aresample=48000,aformat=channel_layouts=stereo,"
                               f"volume={r['sound_volume'] / 100:.4f},apad,atrim=duration={r['duration']:.6f}{gap}")
                idx += 1
            else:
                filters.append(f"anullsrc=r=48000:cl=stereo,atrim=duration={r['duration']:.6f}{gap}")
            pieces.append(gap)
    filters.append("".join(pieces) + f"concat=n={len(pieces)}:v=0:a=1[fzout]")
    return "[fzout]", idx


# ------------------------------------------------------------ overlays
HEX = re.compile(r"#[0-9a-fA-F]{6}")


def overlay_options(row, source):
    """Validated extra fields for Media overlay and Cutaway rows."""
    out = {}
    key = source.get("chroma_key")
    if key:
        if not isinstance(key, str) or not HEX.fullmatch(key):
            raise ValueError("Chroma key must be a #RRGGBB colour")
        out["chroma_key"] = key.lower()
        out["chroma_similarity"] = _num(source.get("chroma_similarity", .3), .05, .6, "Key similarity")
    if source.get("auto_device") in ("overlay", "cutaway"):
        out["auto_device"] = source["auto_device"]
    row.update(out)
    return row


def media_layer(row, idx, offset, width, height, layer):
    head = f"[{idx}:v:0]setpts=PTS-STARTPTS+{offset:.6f}/TB,"
    if row["kind"] == "Cutaway":
        # Fill the frame: blurred cover behind the full meme, so a landscape
        # meme does not sit in black bars.
        return (head + f"split=2[{layer[1:-1]}bg][{layer[1:-1]}fg];"
                f"[{layer[1:-1]}bg]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=24:2,"
                f"format=rgba[{layer[1:-1]}bgb];"
                f"[{layer[1:-1]}fg]scale=1080:1920:force_original_aspect_ratio=decrease:force_divisible_by=2,format=rgba[{layer[1:-1]}fgs];"
                f"[{layer[1:-1]}bgb][{layer[1:-1]}fgs]overlay=(W-w)/2:(H-h)/2,format=rgba{layer}")
    key = ""
    if row.get("chroma_key"):
        r, g, b = (int(row["chroma_key"][i:i + 2], 16) for i in (1, 3, 5))
        spill = ",despill=type=green" if g > max(r, b) else ",despill=type=blue" if b > max(r, g) else ""
        key = f",colorkey=0x{row['chroma_key'][1:]}:{row['chroma_similarity']:.3f}:0.08{spill}"
    return (head + f"format=rgba{key},scale={width}:{height}:force_original_aspect_ratio=decrease:"
            f"force_divisible_by=2,format=rgba{layer}")


def rendered_duration(cfg, meta, plan):
    """Edited timeline length plus inserted freeze frames."""
    _, duration = plan(cfg, meta)
    return duration + extra_duration(cfg, duration)


def segment_labels(filters, segments, cfg, clip_length):
    """Concat inputs. With a speed ramp, pin every segment's video to its
    exact edited length so short slow segments cannot drift from the audio."""
    if not ramp_bounds(cfg, clip_length, bool(cfg.get("slow_on"))):
        return "".join(f"[v{i}]" for i in range(len(segments)))
    labels = []
    for i, s in enumerate(segments):
        filters.append(f"[v{i}]tpad=stop_mode=clone:stop_duration=0.2,trim=duration={s['duration']:.6f},"
                       f"setpts=PTS-STARTPTS[v{i}x]")
        labels.append(f"[v{i}x]")
    return "".join(labels)
