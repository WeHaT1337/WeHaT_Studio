"""Apply the Preview 9 delta to the verified published Preview 8 package.

Fix: on short replays the vision model's perspective guess decided the route.
A top-down recording labelled "third-person" skipped the scoreboard counter
and multi-kill banner review entirely, so a real triple kill was rejected.
The deterministic scoreboard detector now overrides that guess.
"""
from pathlib import Path

MODULES = ("brainrot159.py",)
OLD, NEW = "1.5.1-preview.8", "1.5.1-preview.9"


def apply(root):
    root = Path(root)
    import shutil
    for name in MODULES:
        shutil.copyfile(Path(__file__).parent / name, root / name)

    def replace(name, old, new):
        path = root / name
        source = path.read_text(encoding="utf-8")
        if source.count(old) != 1:
            raise ValueError(f"{name}: expected one integration point for {old[:80]!r}")
        path.write_text(source.replace(old, new), encoding="utf-8")

    replace("context156.py", """        except (ValueError,TypeError,KeyError,RuntimeError,OSError) as exc:persp_raw=str(exc)
    if p in ("third-person","first-person"):""", """        except (ValueError,TypeError,KeyError,RuntimeError,OSError) as exc:persp_raw=str(exc)
    scoreboard=scoreboard_override(analysis["source"],d,ffmpeg) if short and p!="top-down" else None
    if scoreboard:p="top-down"
    if p in ("third-person","first-person"):""")
    replace("context156.py", """    out["perspective_review"]={"perspective":p,"raw":str(persp_raw)[:2000] if persp_raw else None}""",
            """    out["perspective_review"]={"perspective":p,"raw":str(persp_raw)[:2000] if persp_raw else None,
        "scoreboard_override":scoreboard}""")
    replace("context156.py", "def review(analysis,backend,sample,ffmpeg,limit,progress,cancel):", '''def scoreboard_override(source,duration,ffmpeg):
    """A detected top-down scoreboard strip is deterministic evidence of the
    perspective; a single small-model guess from four frames is not."""
    try:
        import hud147,shorts_engine
        meta=shorts_engine.probe(source)
        region=hud147.detect_score(source,0,duration,meta["width"],meta["height"],ffmpeg)
        return {"method":"detected top-down scoreboard strip","left":round(region["left"],2)} if region else None
    except (ValueError,TypeError,KeyError,RuntimeError,OSError,ImportError,subprocess.SubprocessError):
        return None
def review(analysis,backend,sample,ffmpeg,limit,progress,cancel):''')
    # Brainrot/Funny: wins are joke material, a picked short clip is always
    # edited, each confirmed beat gets a sound, and opaque GIFs may appear
    # beside the action when no keyed or transparent reaction exists.
    replace("editor158.py", 'mistake. A freeze, cutaway, abrupt silence or meme sound may sell it. Do not explain the joke.",',
            'mistake. A freeze, cutaway, abrupt silence or meme sound may sell it. Do not explain the joke. "\n'
            '                "Wins count too: ironic hype, aura or overconfidence; a clean kill or outplay is not routine here.",')
    replace("editor158.py", '"funny": "Find a specific visual joke and let the gameplay deliver most of it. At most one light device.",',
            '"funny": "Find a specific visual joke and let the gameplay deliver most of it. At most one light device. "\n'
            '             "A win can be the joke too (ironic hype, overconfidence).",')
    replace("editor158.py", """    original = editor157.evaluate
    editor157.evaluate = evaluate
    try:
        return editor157.rank(analysis, backend, sample, ffmpeg, limit, progress, cancel)
    finally:
        editor157.evaluate = original""", """    original = editor157.evaluate
    seen = []

    def collect(candidate, *args):
        try:
            seen.extend(brainrot156.verified_events(candidate))
        except (ValueError, KeyError, TypeError):
            pass
        return evaluate(candidate, *args)

    editor157.evaluate = collect
    try:
        out = editor157.rank(analysis, backend, sample, ffmpeg, limit, progress, cancel)
    finally:
        editor157.evaluate = original
    import brainrot159
    if (analysis["profile"] in COMEDY and not out["candidates"]
            and float(analysis.get("duration", 0)) <= brainrot159.SHORT_LIMIT):
        # The user picked this clip for a comedic edit: never leave it unedited.
        row, reason = brainrot159.forced(analysis, seen, backend, sample, ffmpeg, cancel)
        if row:
            seen_as = (out.get("perspective_review") or {}).get("perspective", "unknown")
            row["semantic"]["perspective"] = seen_as if seen_as != "unknown" else "top-down" if seen else "unknown"
            out = {**out, "candidates": [row], "qualified_count": 1, "forced_brainrot": True}
            if out.get("manual_context") is not None:
                manual = out["manual_context"]
                out["manual_context"] = {**row, "start": manual["start"], "end": manual["end"],
                                         "manual_source": True, "keep_full_replay": True}
        else:
            out.setdefault("rejected", []).append({"start": 0., "end": analysis["duration"],
                                                   "reason": "Comedic fallback: " + reason})
    return out""")
    replace("editor158.py", """        if sound:
            plan["assets"]["sound"], plan["why"]["sound"] = sound["name"], why
""", """        if sound:
            plan["assets"]["sound"], plan["why"]["sound"] = sound["name"], why
        if style == "brainrot":
            import brainrot159
            beats = brainrot159.extra_beats(cfg, candidate, start, clip, t, library, recent, used, embedder)
            if len(beats) > 1:
                plan["beats"] = beats
""")
    replace("editor158.py", """        if device in ("overlay", "cutaway"):
            visual, why = _pick(library, "visual", story.get("visual"), recent, used, device=device, embedder=embedder)
            if visual:""", """        shown = device in ("overlay", "cutaway") or (style == "brainrot" and bool(story.get("visual")))
        if shown:
            after = device not in ("overlay", "cutaway")
            device = device if not after else "overlay"
            visual, why = _pick(library, "visual", story.get("visual"), recent, used, device=device, embedder=embedder)
            if not visual and style == "brainrot" and device == "overlay":
                # The user's own opaque GIFs, placed away from the action by the camera step.
                visual, why = _pick(library, "visual", story.get("visual"), recent, used, device="inset", embedder=embedder)
            if visual:""")
    replace("editor158.py", """                begin = t if device == "overlay" else round(t + .35, 3)""",
            """                begin = (round(t + .15, 3) if after else t) if device == "overlay" else round(t + .35, 3)""")
    # Keep the edit plan on the caller's candidate (trimmed() returns a copy).
    replace("creator150.py", """    candidate=camera154.trimmed(candidate,float(analysis["duration"]))""",
            """    original=candidate;candidate=camera154.trimmed(candidate,float(analysis["duration"]))""")
    replace("creator150.py", """    c=editor158.apply(c,candidate,a,b,profile,library,recent_assets()+BATCH_RECENT,embedder())""",
            """    c=editor158.apply(c,candidate,a,b,profile,library,recent_assets()+BATCH_RECENT,embedder())
    if candidate.get("edit_review"):original["edit_review"]=candidate["edit_review"]""")
    # Correct each effect toward ~10 LU over the bed instead of one global factor.
    replace("review158.py", """        factor = .45 if "louder" in level else 1.8
        rows = json.loads(new.get("extra_sounds", "[]"))
        new["extra_sounds"] = json.dumps([[t, n, int(max(5, min(100, v * factor)))] for t, n, v in rows])""",
            """        factor = .45 if "louder" in level else 1.8
        levels = report["metrics"].get("effect_levels") or []
        span = float(report["metrics"].get("duration_seconds") or 180)

        def gain(t):
            final = _shift(new, span, float(t))
            near = [r for r in levels if "rise_lu" in r and abs(r["t"] - final) < .12]
            if not near:
                return 1. if levels else factor
            return max(.2, min(2.5, 10 ** ((10 - near[0]["rise_lu"]) / 20)))
        rows = json.loads(new.get("extra_sounds", "[]"))
        new["extra_sounds"] = json.dumps([[t, n, int(max(5, min(100, round(v * gain(t)))))] for t, n, v in rows])""")
    # Event anchors come from the scoreboard or two-pass review. When a small
    # model accepts a story but points at the wrong frame, snap the timing to the
    # confirmed anchor instead of rejecting the whole story.
    replace("editor158.py", """    base = editor157.story_decision(json.dumps(flat), times, events, style)
    if base is None:
        return None""", """    snapped = snap_to_anchor(flat, times, events)
    base = editor157.story_decision(json.dumps(flat), times, events, style)
    if base is None:
        return None
    if snapped:
        base["timing_snapped"] = snapped""")
    replace("editor158.py", "def story_decision(raw, times, events, style):", '''def snap_to_anchor(flat, times, events):
    """Return what was corrected, or None. Never invents an event."""
    if flat.get("accepted") is not True or not events or not times:
        return None
    fixed = []
    payoff, setup, event = (flat.get(k) for k in ("payoff_frame", "setup_frame", "event"))
    if type(event) is not int or not 0 <= event < len(events):
        at = times[payoff] if type(payoff) is int and 0 <= payoff < len(times) else None
        event = (min(range(len(events)), key=lambda i: abs(float(events[i]["t"]) - at)) if at is not None
                 else len(events) - 1)
        flat["event"] = event
        fixed.append("event")
    anchor = events[event]
    lo, hi = float(anchor["interval"][0]) - .35, float(anchor["t"]) + 2.
    if type(payoff) is not int or not 0 <= payoff < len(times) or not lo <= times[payoff] <= hi:
        inside = [i for i, t in enumerate(times) if lo <= t <= hi]
        if not inside:
            return None
        payoff = min(inside, key=lambda i: abs(times[i] - float(anchor["t"]) - .3))
        flat["payoff_frame"] = payoff
        fixed.append("payoff")
    if type(setup) is not int or not 0 <= setup < payoff or times[setup] >= float(anchor["t"]) - .15:
        earlier = [i for i in range(payoff) if times[i] < float(anchor["t"]) - .15]
        if not earlier:
            return None
        flat["setup_frame"] = earlier[0]
        fixed.append("setup")
    return fixed or None


def story_decision(raw, times, events, style):''')
    # Never cut a streak mid-way: confirmed beats chained within 6 s after the
    # payoff stay in the Short (still capped at 25 s, still ending at a death).
    replace("pacing158.py", """    right = max(story["payoff"], anchor) + TAIL.get(style, 1.)
""", """    last = max(story["payoff"], anchor)
    for t in sorted(float(e["t"]) for e in events if e.get("precise") and e.get("kind") != "death"):
        if last < t <= last + 6. and t < end:
            last = t
    right = last + TAIL.get(style, 1.)
""")
    # The reviewer checks effect timing against every confirmed beat, not one.
    replace("review158.py", """    if story_time is not None:
        late = [round(t - story_time, 2) for t, _, _, _ in timeline if abs(t - story_time) > .3]""",
            """    if story_time is not None:
        beats = story_time if isinstance(story_time, (list, tuple)) else [story_time]
        late = [round(min((t - b for b in beats), key=abs), 2) for t, _, _, _ in timeline
                if min(abs(t - b) for b in beats) > .3]""")
    replace("creator150.py", """            at=effects158.output_time(c,clip,float(story["anchor"]["t"])-float(c["start"]))+.08""",
            """            at=[effects158.output_time(c,clip,float(e["t"])-float(c["start"]))+.08
                for e in [story["anchor"],*job["candidate"].get("story_events",[])]
                if e.get("precise") and 0<float(e["t"])-float(c["start"])<clip]""")
    for name in ("studio.py", "updater.py", "release_preflight.py", "changelog_ui.py",
                 "START_HERE.txt", "tracking_ui140.py", "ai_beta1.py"):
        path = root / name
        text = path.read_text(encoding="utf-8")
        if OLD not in text:
            raise ValueError(f"{name}: version string not found")
        path.write_text(text.replace(OLD, NEW), encoding="utf-8")
    for path in root.glob("*.py"):
        compile(path.read_bytes(), str(path), "exec")
