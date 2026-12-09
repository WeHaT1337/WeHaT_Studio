"""Search local user media by filename and optional editorial descriptions."""
from __future__ import annotations

import json
import re
from pathlib import Path

import sound1494
import visual150

STOP = set("a an and as at for in is it of on or that the to with this short sound music video reaction".split())
# Normalize vocabulary shared by filename search and the director's briefs.
VOCABULARY = {
    "laughs": "laugh", "laughing": "laugh", "laughter": "laugh", "giggle": "laugh",
    "giggling": "laugh", "cackling": "laugh", "chuckle": "laugh", "sneaky": "stealth",
    "sneaking": "stealth", "creeping": "stealth", "stealthy": "stealth",
    "startled": "surprise", "shocked": "surprise", "shock": "surprise", "screaming": "scream",
    "pointing": "point", "deflates": "deflate", "deflating": "deflate", "fail": "failure",
    "failed": "failure", "fahhh": "faaah", "faah": "faaah", "faaaah": "faaah",
}


def words(text):
    return {VOCABULARY.get(word, word) for word in re.findall(r"[^\W_]+", text.casefold()) if word not in STOP}


def index(directory, imports=()):
    """Keep user media in place. Put backing tracks in a local Music folder."""
    root = Path(directory).expanduser() if directory else None
    metadata = {}
    files = []
    if root is not None and root.is_dir():
        root = root.resolve()
        try:
            manifest = root / "catalog.json"
            if manifest.stat().st_size <= 256 * 1024:
                data = json.loads(manifest.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    metadata = data
        except (OSError, ValueError):
            pass
        files = [(path, path.relative_to(root)) for path in sorted(root.rglob("*")) if path.is_file()][:1000]
    files.extend((Path(name[5:]), None) for name in imports if name.startswith("file:"))
    result = []
    seen = set()
    for path, relative in files:
        suffix = path.suffix.casefold()
        if suffix not in sound1494.EXTS | visual150.MEDIA_EXTS or not path.is_file():
            continue
        entry = metadata.get(relative.as_posix(), {}) if relative else {}
        if not isinstance(entry, dict):
            entry = {}
        resolved = str(path.resolve())
        if resolved in seen:
            continue
        seen.add(resolved)
        music = relative and any(part.casefold() == "music" for part in relative.parts[:-1])
        kind = "music" if suffix in sound1494.EXTS and (music or entry.get("kind") == "music") else (
            "sound" if suffix in sound1494.EXTS else "visual"
        )
        description = entry.get("description", "")
        result.append((kind, resolved, words(path.stem), words(description) if isinstance(description, str) else set()))
    return result


def find(library, kind, query):
    wanted = words(query)
    matches = [
        (2 * len(wanted & name) + len(wanted & description), path)
        for category, path, name, description in library if category == kind
    ]
    score, path = max(matches, default=(0, ""))
    return path if score > 0 else None
