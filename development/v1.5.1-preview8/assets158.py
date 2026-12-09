"""Semantic index for the user's local media folder.

Each asset gets tags for meaning, emotion, intensity and context. Tags come
from the user's catalog.json first, then from words in the file name and
description, then from measured audio/visual features. Retrieval ranks assets
against a structured brief from the director. There is no fixed mapping from a
game event to a specific file: the brief describes the moment, and the index
finds the closest asset, with a penalty for recently used files.

Optional: a local CLAP-style embedder (see clap158.py) adds text-to-audio
similarity when the user has configured one. It is never required.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import subprocess
from pathlib import Path

try:  # The packaged app always has these; the tests import without the app.
    from highlights import hidden_process
except ImportError:  # pragma: no cover
    def hidden_process():
        return {}

AUDIO_EXTS = {".wav", ".mp3", ".ogg", ".m4a", ".flac", ".aac"}
STILL_EXTS = {".png", ".jpg", ".jpeg", ".webp"}
MOTION_EXTS = {".gif", ".mp4", ".mov", ".webm", ".mkv"}
VISUAL_EXTS = STILL_EXTS | MOTION_EXTS
MAX_FILES = 1000
FEATURE_VERSION = 3

# Concept vocabulary. Words in a file name, a catalog description or a
# director brief are mapped to shared concepts. This describes what words
# mean, not which asset belongs to which game event.
MEANING = {
    "failure": "fail failure failed fails mistake miss missed whiff wrong error buzzer oof bruh faaah fah fahh fahhh "
               "trombone wah flop blunder throw thrown choke choked clown",
    "triumph": "win won victory triumph epic hype legendary clutch ace champion fanfare anthem",
    "surprise": "surprise shock shocked startled wait reveal sudden unexpected plot twist gasp what huh",
    "emphasis": "boom vine impact hit punch slam bass drop thud",
    "mockery": "laugh laughing laughter giggle cackle chuckle haha mock mocking taunt point pointing clown troll",
    "panic": "panic scream screaming alarm siren run running chase flee scared",
    "stealth": "sneaky sneak stealth creeping creep tiptoe pizzicato quiet hidden",
    "awkward": "awkward cricket crickets silence cringe uhh",
    "chaos": "chaos chaotic crazy wild explosion explode mayhem glitch distorted earrape",
    "sadness": "sad violin cry crying tears pity rip sorrow lonely",
    "suspense": "suspense tension tense drumroll ticking build buildup riser",
    "confusion": "confused confusion what huh question bonk",
    "relief": "relief phew escape escaped survive survived close saved",
    "speed": "fast zoom whoosh swoosh speed dash rush",
}
EMOTION = {
    "disappointment": "fail failure oof bruh faaah fah trombone wah buzzer error wrong sad disappointing deflate deflates deflating letdown",
    "joy": "laugh laughing happy joy fun funny giggle haha celebrate",
    "shock": "shock shocked surprise startled gasp boom vine wait what",
    "smug": "smug cocky taunt mock sneaky troll cool sunglasses",
    "fear": "scared fear panic scream horror creepy",
    "tension": "suspense tension tense drumroll ticking riser",
    "embarrassment": "awkward cringe embarrassing cricket clown",
    "hype": "hype epic victory win clutch triumph anthem bass",
    "sadness": "sad violin cry tears rip pity",
    "relief": "relief phew escaped saved",
    "confusion": "confused confusion huh question bonk",
}
CONTEXT = {
    "setup": "setup buildup build riser intro sneaky stealth suspense tension calm before",
    "payoff": "payoff impact hit punchline boom reveal moment",
    "aftermath": "aftermath after reaction laugh outro ending rip",
    "transition": "transition whoosh swoosh cut cutaway",
}
INTENSITY_WORDS = {"low": .25, "soft": .25, "subtle": .25, "quiet": .2, "medium": .55, "mid": .55,
                   "high": .85, "loud": .85, "huge": .95, "extreme": 1., "earrape": 1.}
STOP = set("a an and as at for in is it of on or that the to with this short sound music video clip reaction".split())


def _invert(table):
    out = {}
    for tag, text in table.items():
        for word in text.split():
            out.setdefault(word, set()).add(tag)
    return out


_MEANING, _EMOTION, _CONTEXT = _invert(MEANING), _invert(EMOTION), _invert(CONTEXT)


def words(text):
    if not isinstance(text, str):
        return set()
    raw = re.findall(r"[^\W_]+", text.casefold())
    out = {w for w in raw if w not in STOP and len(w) > 1}
    # Stretched spellings such as "faaaah" or "boooom" normalize to the base.
    out |= {re.sub(r"(.)\1{2,}", r"\1\1", w) for w in out} | {re.sub(r"(.)\1+", r"\1", w) for w in out}
    return out


def concepts(text):
    found = words(text)
    tags = {"meaning": set(), "emotion": set(), "context": set()}
    for w in found:
        tags["meaning"] |= _MEANING.get(w, set())
        tags["emotion"] |= _EMOTION.get(w, set())
        tags["context"] |= _CONTEXT.get(w, set())
    levels = [INTENSITY_WORDS[w] for w in found if w in INTENSITY_WORDS]
    tags["intensity"] = max(levels) if levels else None
    tags["words"] = found
    return tags


def _intensity(value):
    if isinstance(value, (int, float)) and math.isfinite(value):
        return max(0., min(1., float(value)))
    if isinstance(value, str):
        return INTENSITY_WORDS.get(value.casefold().strip())
    return None


def _tag_list(value):
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, list):
        return set()
    return {v.casefold().strip() for v in value if isinstance(v, str) and v.strip()}


# ---------------------------------------------------------------- features
def _run(cmd, timeout=30, binary=False):
    return subprocess.run(cmd, capture_output=True, check=True, timeout=timeout,
                          text=not binary, **hidden_process())


def audio_features(path, ffmpeg="ffmpeg"):
    """Measured properties of a sound file. Signal facts, not semantic labels."""
    import numpy as np
    raw = _run([ffmpeg, "-nostdin", "-v", "error", "-i", str(path), "-t", "30", "-vn", "-ac", "1",
                "-ar", "16000", "-f", "f32le", "-"], binary=True).stdout
    x = np.frombuffer(raw, dtype="<f4").astype(float)
    if x.size < 160:
        return {"duration": round(x.size / 16000, 3), "silent": True}
    duration = x.size / 16000
    hop, win = 160, 512
    frames = np.lib.stride_tricks.sliding_window_view(np.pad(x, (0, win)), win)[::hop][: max(1, x.size // hop)]
    rms = np.sqrt((frames ** 2).mean(axis=1) + 1e-12)
    peak = float(np.abs(x).max())
    loud = rms > rms.max() * .1
    active = float(loud.mean())
    attack = int(np.argmax(rms >= .9 * rms.max())) * hop / 16000
    spec = np.abs(np.fft.rfft(frames * np.hanning(win), axis=1))
    freqs = np.fft.rfftfreq(win, 1 / 16000)
    centroid = (spec * freqs).sum(axis=1) / np.maximum(spec.sum(axis=1), 1e-9)
    c = centroid[loud] if loud.any() else centroid
    slope = 0.
    if c.size >= 6:
        t = np.arange(c.size) * hop / 16000
        slope = float(np.polyfit(t, c, 1)[0])  # Hz per second
    env = rms / max(rms.max(), 1e-9)
    onsets = int(((env[1:] > .5) & (env[:-1] <= .5)).sum())
    return {
        "duration": round(duration, 3),
        "peak_dbfs": round(20 * math.log10(max(peak, 1e-9)), 2),
        "rms_dbfs": round(20 * math.log10(max(float(np.sqrt((x ** 2).mean())), 1e-9)), 2),
        "crest_db": round(20 * math.log10(max(peak, 1e-9) / max(float(np.sqrt((x ** 2).mean())), 1e-9)), 2),
        "attack_seconds": round(attack, 3),
        "active_fraction": round(active, 3),
        "centroid_hz": round(float(np.median(c)), 1),
        "centroid_slope_hz_per_s": round(slope, 1),
        "onsets": onsets,
    }


def visual_features(path, ffmpeg="ffmpeg", ffprobe="ffprobe"):
    """Animation, transparency and green-screen evidence for a visual asset."""
    import numpy as np
    path = Path(path)
    out = {"animated": path.suffix.casefold() in MOTION_EXTS, "alpha": False, "green_screen": False}
    try:
        info = json.loads(_run([ffprobe, "-v", "error", "-select_streams", "v:0", "-show_entries",
                                "stream=width,height,pix_fmt,nb_frames,duration:format=duration",
                                "-of", "json", str(path)]).stdout)
        stream = (info.get("streams") or [{}])[0]
        out.update(width=int(stream.get("width") or 0), height=int(stream.get("height") or 0))
        fmt = str(stream.get("pix_fmt") or "")
        out["alpha"] = any(k in fmt for k in ("rgba", "argb", "bgra", "abgr", "yuva", "pal8", "ya8", "gbrap"))
        dur = stream.get("duration") or info.get("format", {}).get("duration")
        out["duration"] = round(float(dur), 3) if dur not in (None, "N/A") else 0.
    except (subprocess.SubprocessError, OSError, ValueError):
        pass
    if path.suffix.casefold() in {".gif", ".png", ".webp"}:
        try:
            from PIL import Image
            with Image.open(path) as im:
                frames = getattr(im, "n_frames", 1)
                out["animated"] = frames > 1
                out["alpha"] = im.mode in ("RGBA", "LA", "PA") or "transparency" in im.info
                if frames > 1 and not out.get("duration"):
                    total = 0
                    for i in range(min(frames, 400)):
                        im.seek(i)
                        total += im.info.get("duration", 100)
                    out["duration"] = round(total / 1000, 3)
        except (OSError, ValueError):
            pass
    # A keyable green screen fills the border with saturated green.
    if not out["alpha"]:
        try:
            seek = ["-ss", str(min(.5, max(0., out.get("duration", 0) / 2)))] if out["animated"] else []
            raw = _run([ffmpeg, "-nostdin", "-v", "error", *seek, "-i", str(path), "-frames:v", "1",
                        "-vf", "scale=64:64:flags=area", "-pix_fmt", "rgb24", "-f", "rawvideo", "-"],
                       binary=True).stdout
            if len(raw) == 64 * 64 * 3:
                im = np.frombuffer(raw, np.uint8).reshape(64, 64, 3).astype(int)
                border = np.concatenate([im[:4].reshape(-1, 3), im[-4:].reshape(-1, 3),
                                         im[:, :4].reshape(-1, 3), im[:, -4:].reshape(-1, 3)])
                r, g, b = border[:, 0], border[:, 1], border[:, 2]
                green = (g > 90) & (g > 1.35 * r) & (g > 1.35 * b)
                out["green_fraction"] = round(float(green.mean()), 3)
                out["green_screen"] = bool(green.mean() >= .6)
                if out["green_screen"]:
                    gr = border[green]
                    out["key_color"] = "#%02x%02x%02x" % tuple(int(v) for v in np.median(gr, axis=0))
        except (subprocess.SubprocessError, OSError, ValueError):
            pass
    return out


def derived_tags(kind, features):
    """Conservative tags from signal measurements only."""
    tags = {"meaning": set(), "emotion": set(), "context": set(), "intensity": None}
    if kind == "visual":
        return tags
    if features.get("silent"):
        return tags
    peak, crest = features.get("peak_dbfs", -60), features.get("crest_db", 0)
    attack, duration = features.get("attack_seconds", 1), features.get("duration", 0)
    # Fast attack and high crest read as a hit; loudness raises intensity.
    level = max(0., min(1., (peak + 30) / 30)) * .6 + (.4 if attack <= .06 and crest >= 9 else .15)
    tags["intensity"] = round(min(1., level), 2)
    if kind == "sound":
        if attack <= .06 and duration <= 1.6:
            tags["context"].add("payoff")
        if features.get("centroid_slope_hz_per_s", 0) < -350 and duration >= .4:
            # A falling tone often reads as deflation; kept as a weak hint.
            tags["emotion"].add("disappointment")
    if kind == "music" and features.get("onsets", 0) >= 8:
        tags["context"].add("setup")
    return tags


# ------------------------------------------------------------------- index
def _cache_key(path):
    s = path.stat()
    return hashlib.sha1(f"{FEATURE_VERSION}|{path}|{s.st_size}|{s.st_mtime_ns}".encode()).hexdigest()


def _load_cache(cache_path):
    try:
        data = json.loads(Path(cache_path).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError, TypeError):
        return {}


def _save_cache(cache_path, data):
    if not cache_path:
        return
    path = Path(cache_path)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data), encoding="utf-8")
        tmp.replace(path)
    except OSError:
        pass


def index(directory, imports=(), cache_path=None, ffmpeg="ffmpeg", ffprobe="ffprobe", measure=True, embedder=None):
    """Index files under the media folder in place. Never copies or uploads media."""
    root = Path(directory).expanduser() if directory else None
    catalog, files = {}, []
    if root is not None and root.is_dir():
        root = root.resolve()
        try:
            manifest = root / "catalog.json"
            if manifest.stat().st_size <= 512 * 1024:
                data = json.loads(manifest.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    catalog = data
        except (OSError, ValueError):
            pass
        files = [(p, p.relative_to(root)) for p in sorted(root.rglob("*")) if p.is_file()][:MAX_FILES]
    files.extend((Path(name[5:]), None) for name in imports if isinstance(name, str) and name.startswith("file:"))
    cache = _load_cache(cache_path) if cache_path else {}
    result, seen, changed = [], set(), False
    for path, relative in files:
        suffix = path.suffix.casefold()
        if suffix not in AUDIO_EXTS | VISUAL_EXTS or not path.is_file():
            continue
        resolved = path.resolve()
        if str(resolved) in seen:
            continue
        seen.add(str(resolved))
        entry = catalog.get(relative.as_posix(), {}) if relative else {}
        entry = entry if isinstance(entry, dict) else {}
        in_music = bool(relative) and any(part.casefold() == "music" for part in relative.parts[:-1])
        if suffix in AUDIO_EXTS:
            kind = "music" if in_music or entry.get("kind") == "music" else "sound"
        else:
            kind = "visual"
        features = {}
        if measure:
            key = _cache_key(resolved)
            features = cache.get(key)
            if not isinstance(features, dict):
                try:
                    features = audio_features(resolved, ffmpeg) if kind != "visual" else visual_features(resolved, ffmpeg, ffprobe)
                except (subprocess.SubprocessError, OSError, ValueError):
                    features = {}
                cache[key] = features
                changed = True
        description = entry.get("description", "") if isinstance(entry.get("description", ""), str) else ""
        text = concepts(path.stem + " " + description)
        measured = derived_tags(kind, features)
        explicit = {k: _tag_list(entry.get(k)) for k in ("meaning", "emotion", "context", "avoid")}
        tags = {}
        for dim in ("meaning", "emotion", "context"):
            # User tags replace inferred ones in that dimension.
            tags[dim] = explicit[dim] or (text[dim] | measured[dim])
        intensity = _intensity(entry.get("intensity"))
        tags["intensity"] = intensity if intensity is not None else (
            text["intensity"] if text["intensity"] is not None else measured["intensity"])
        result.append({
            "kind": kind, "path": str(resolved), "name": path.name,
            "relative": relative.as_posix() if relative else None,
            "words": text["words"], "tags": tags, "avoid": explicit["avoid"],
            "tagged_by_user": any(explicit[d] for d in ("meaning", "emotion", "context")) or intensity is not None,
            "features": features,
        })
    if changed:
        _save_cache(cache_path, cache)
    if embedder is not None:
        try:
            embedder.attach(result)
        except Exception:  # Optional model; retrieval works without it.
            pass
    return result


def brief(value):
    """Accept a structured director brief or a natural-language description."""
    if isinstance(value, dict):
        text = " ".join(str(value.get(k, "")) for k in ("description", "meaning", "emotion", "context"))
        tags = concepts(text)
        for dim in ("meaning", "emotion", "context"):
            for item in _tag_list(value.get(dim)):
                if item in (MEANING if dim == "meaning" else EMOTION if dim == "emotion" else CONTEXT):
                    tags[dim].add(item)
        level = _intensity(value.get("intensity"))
        if level is not None:
            tags["intensity"] = level
        tags["text"] = " ".join(str(value.get("description", "")).split())[:160]
        return tags
    tags = concepts(value if isinstance(value, str) else "")
    tags["text"] = " ".join(str(value or "").split())[:160]
    return tags


def _overlap(a, b):
    return len(a & b) / len(a | b) if a and b else 0.


def score(asset, wanted, recent=(), max_duration=None, embedder_score=None):
    """Return (score, reasons). Score 0 means the asset does not fit the brief."""
    tags = asset["tags"]
    if asset["avoid"] & (wanted["meaning"] | wanted["emotion"] | wanted["context"]):
        return 0., ["excluded by catalog avoid"]
    parts = {
        "meaning": 3. * _overlap(tags["meaning"], wanted["meaning"]),
        "emotion": 2. * _overlap(tags["emotion"], wanted["emotion"]),
        "context": .75 * _overlap(tags["context"], wanted["context"]),
        "words": 2. * min(1., len(asset["words"] & wanted["words"])),
    }
    if embedder_score is not None:
        parts["embedding"] = 2. * max(0., min(1., embedder_score))
    semantic = sum(parts.values())
    if semantic <= .2:
        return 0., ["no semantic match"]
    if tags["intensity"] is not None and wanted["intensity"] is not None:
        parts["intensity"] = 1. - abs(tags["intensity"] - wanted["intensity"])
    total = sum(parts.values())
    duration = asset["features"].get("duration")
    if max_duration and duration and duration > max_duration:
        total *= .35
        parts["too_long"] = round(duration, 2)
    uses = sum(1 for item in recent if item == asset["path"])
    if uses:
        total *= .45 ** uses
        parts["recent_uses"] = uses
    return round(total, 4), [f"{k}={v:.2f}" if isinstance(v, float) else f"{k}={v}" for k, v in parts.items() if v]


def rank(library, kind, query, recent=(), max_duration=None, embedder=None, device=None):
    wanted = brief(query)
    if not (wanted["meaning"] or wanted["emotion"] or wanted["words"]):
        return []
    sims = {}
    if embedder is not None and wanted.get("text"):
        try:
            sims = embedder.similarities(wanted["text"], [a for a in library if a["kind"] == kind])
        except Exception:
            sims = {}
    out = []
    for asset in library:
        if asset["kind"] != kind:
            continue
        if kind == "visual" and device:
            fits = device_fit(asset, device)
            if not fits:
                continue
        value, why = score(asset, wanted, recent, max_duration, sims.get(asset["path"]))
        if value > 0:
            out.append((value, asset, why))
    out.sort(key=lambda row: (-row[0], row[1]["path"]))
    return out


def device_fit(asset, device):
    """Overlay needs transparency or a keyable screen; opaque video is a cutaway."""
    f = asset["features"]
    if device == "overlay":
        # Opaque rectangles over gameplay are the "random sticker" look.
        return bool(f.get("alpha") or f.get("green_screen"))
    if device == "cutaway":
        return bool(f.get("animated"))
    return True


def find(library, kind, query, recent=(), max_duration=None, embedder=None, device=None):
    rows = rank(library, kind, query, recent, max_duration, embedder, device)
    return rows[0][1] if rows else None


def suggest_catalog(library):
    """Suggested tags for the user to review. Never overwrites catalog.json."""
    out = {}
    for asset in library:
        if asset["relative"] is None or asset["tagged_by_user"]:
            continue
        t = asset["tags"]
        out[asset["relative"]] = {
            "kind": asset["kind"],
            "meaning": sorted(t["meaning"]), "emotion": sorted(t["emotion"]), "context": sorted(t["context"]),
            "intensity": t["intensity"], "description": "",
            "measured": {k: v for k, v in asset["features"].items() if k in (
                "duration", "peak_dbfs", "attack_seconds", "animated", "alpha", "green_screen")},
        }
    return out
