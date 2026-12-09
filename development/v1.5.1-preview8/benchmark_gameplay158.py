"""Real-gameplay benchmark: discovery -> edit -> camera -> render -> review.

Run it on your own unseen raw recordings with the packaged app on PYTHONPATH.
Recordings, renders and reports stay on your machine; keep them out of Git.

    set PYTHONPATH=C:\\path\\to\\WEHAT Studio
    python benchmark_gameplay158.py cases.json out_dir --media-folder D:\\memes [--style brainrot] [--draft]

Manifest (one entry per raw recording, labels written BEFORE looking at edits):
  [{"name": "outplay 1", "category": "outplay", "source": "raw/outplay1.mp4",
    "profile": "brainrot", "events": [{"kind": "escape", "payoff": 13.4}]},
   {"name": "boring", "category": "boring", "source": "raw/boring.mp4", "events": []}]

Categories: outplay, multi_kill, failed_ability, death, close_escape, funny,
boring (must produce zero Shorts), long_multi (several distinct moments).
Event kinds: kill, win, fail, death, surprise, escape.

Measured results go in report.json. summary.md lists them, plus blank columns for
the judgments only a person can make (funny? worth uploading?). Contact sheets
show each render at the opening, setup, payoff and end, with the camera's
estimated player box (green) and enemy cues (red) drawn on.
"""
import os as _os
import sys as _sys
# The packaged app on PYTHONPATH must win over same-named development copies
# next to this script (Python puts the script folder first).
for _p in reversed([x for x in _os.environ.get("PYTHONPATH", "").split(_os.pathsep) if x]):
    _sys.path.insert(0, _os.path.abspath(_p))

import argparse
import json
import subprocess
import threading
import time
from pathlib import Path
from unittest.mock import patch

import creator150
import model_runtime150
import shorts_engine as engine
import studio

CATEGORIES = ("outplay", "multi_kill", "failed_ability", "death", "close_escape", "funny", "boring", "long_multi")


def frame_at(path, t, width=270, height=480):
    from PIL import Image
    import io
    raw = subprocess.check_output([engine.executable("ffmpeg"), "-nostdin", "-v", "error", "-ss", f"{max(0, t):.3f}",
                                   "-i", str(path), "-frames:v", "1", "-vf", f"scale={width}:{height}",
                                   "-f", "image2pipe", "-vcodec", "png", "-"], timeout=30)
    return Image.open(io.BytesIO(raw)).convert("RGB")


def contact_sheet(video, cfg, candidate, duration, out):
    from PIL import ImageDraw
    import effects158
    story = candidate.get("story") or {}
    start = float(cfg["start"])
    clip = float(cfg["end"]) - start
    marks = [("open", .2)]
    if story:
        marks += [("setup", effects158.output_time(cfg, clip, max(0, story["setup"] - start))),
                  ("payoff", effects158.output_time(cfg, clip, float(story["anchor"]["t"]) - start)),
                  ("after", effects158.output_time(cfg, clip, float(story["anchor"]["t"]) - start) + .6)]
    import review158
    marks = [(name, review158._shift(cfg, clip, t)) for name, t in marks]
    marks.append(("end", duration - .25))
    camera = (candidate.get("camera_preparation") or {}).get("camera") or {}
    track, enemies = camera.get("track") or [], camera.get("enemy_track") or []
    tiles = []
    for name, t in marks:
        im = frame_at(video, min(t, duration - .05))
        d = ImageDraw.Draw(im)
        for rows, color in ((track, (0, 255, 0)), (enemies, (255, 40, 40))):
            near = [r for r in rows if abs(effects158.output_time(cfg, clip, r[0]) - t) <= .2]
            for _, x0, y0, x1, y1 in near[:3]:
                d.rectangle((x0 * im.width, y0 * im.height, x1 * im.width, y1 * im.height), outline=color, width=2)
        d.rectangle((0, 0, im.width, 16), fill=(0, 0, 0))
        d.text((4, 2), f"{name} {t:.2f}s", fill=(255, 255, 255))
        tiles.append(im)
    from PIL import Image
    sheet = Image.new("RGB", (sum(t.width for t in tiles) + 4 * (len(tiles) - 1), tiles[0].height), (30, 30, 30))
    x = 0
    for tile in tiles:
        sheet.paste(tile, (x, 0))
        x += tile.width + 4
    sheet.save(out)


def matches(labels, start, end, events, tolerance=1.5):
    return [i for i, label in enumerate(labels)
            if start <= label["payoff"] <= end and any(
                e["kind"] == label["kind"] and abs(label["payoff"] - float(e["t"])) <= tolerance for e in events)]


def run_case(case, root, folder, vision, speech, tracking, style, draft):
    source = (root / case["source"]).resolve()
    meta = engine.probe(source)
    if meta["width"] <= meta["height"]:
        raise ValueError(f"{case['source']} is already portrait. Supply the original recording.")
    profile = style or case.get("profile", "brainrot")
    cancel = threading.Event()
    began = time.perf_counter()
    analysis = creator150.discover(str(source), profile, int(case.get("max_candidates", 5)), 2, vision, speech,
                                   lambda stage, _: print(" ", stage, flush=True), cancel.is_set)
    discover_s = time.perf_counter() - began
    labels = case.get("events", [])
    template = dict(studio.DEFAULTS, gpu=False, folder=str(folder), output_resolution="540x960" if draft else "1080x1920")
    found, rows, history = set(), [], []
    for index, candidate in enumerate(analysis["candidates"], 1):
        row = {"index": index}
        try:
            cfg = creator150.prepare_config(template, analysis, candidate)
            began = time.perf_counter()
            cfg, note = creator150.prepare_camera(cfg, candidate, tracking, cancel)
            row["camera_seconds"] = round(time.perf_counter() - began, 2)
            story = candidate.get("story")
            events = [story["anchor"]] + list(candidate.get("story_events", [])) if story else []
            start, end = float(cfg["start"]), float(cfg["end"])
            hit = matches(labels, start, end, events)
            found.update(hit)
            video = folder / f"{index:02}.mp4"
            began = time.perf_counter()
            engine.render(cfg, video, draft=draft)
            row["render_seconds"] = round(time.perf_counter() - began, 2)
            began = time.perf_counter()
            job = {"candidate": candidate}
            if hasattr(creator150, "review_render"):
                cfg, review, faults, note = creator150.review_render(cfg, job, video, note, history)
            else:  # Preview 7 comparison run
                import review157
                _, expected = engine.plan(cfg, meta)
                review = review157.inspect(video, expected, True, engine.executable("ffmpeg"), engine.executable("ffprobe"))
                faults = review["faults"]
            row["review_seconds"] = round(time.perf_counter() - began, 2)
            if not faults and hasattr(creator150, "assets_used"):
                history.append(creator150.assets_used(cfg))
            duration = float(subprocess.check_output([engine.executable("ffprobe"), "-v", "error", "-show_entries",
                                                      "format=duration", "-of", "csv=p=0", str(video)]).strip())
            contact_sheet(video, cfg, candidate, duration, folder / f"{index:02}-sheet.png")
            plan = candidate.get("edit_review", {})
            row.update(video=video.name, sheet=f"{index:02}-sheet.png", source_interval=[start, end],
                       output_seconds=round(duration, 2), labels_matched=hit, concept=story["concept"] if story else None,
                       device=plan.get("device"), assets=plan.get("assets", {}), why=plan.get("why", {}),
                       camera=note, camera_review={k: v for k, v in ((candidate.get("camera_preparation") or {})
                                                                     .get("camera") or {}).items()
                                                  if k not in ("track", "enemy_track")},
                       pacing=candidate.get("pacing"), review_faults=faults, review=review)
        except (ValueError, RuntimeError, OSError, subprocess.SubprocessError) as exc:
            row["error"] = str(exc)[:300]
        rows.append(row)
    result = {"case": case["name"], "category": case.get("category"), "profile": profile, "labels": labels,
              "candidate_count": len(analysis["candidates"]), "labels_found": sorted(found),
              "discover_seconds": round(discover_s, 1), "renders": rows,
              "rejections": analysis.get("rejected", [])[:40]}
    if case.get("category") == "boring":
        # Strict styles must reject. Brainrot/Funny edit a picked short clip by design
        # (Preview 9); there only rule-based forced edits are acceptable.
        result["pass"] = len(analysis["candidates"]) == 0 or bool(analysis.get("forced_brainrot"))
    else:
        result["pass"] = bool(labels) and len(found) == len(labels) and all(
            not r.get("review_faults") and not r.get("error") for r in rows)
    return result


def summary(report):
    lines = ["# Real-gameplay benchmark", "",
             "Measured: candidate counts, label matches (category within 1.5 s and inside the cut), render review "
             "faults, timings. Not measured: whether it is funny. Fill the right-hand columns yourself.", "",
             "| Case | Category | Pass (measured) | Shorts | Labels found | Review faults | "
             "Tracking OK? | HUD OK? | Mix OK? | Pacing OK? | Funny 1-5 | Upload? |", "|" + "---|" * 12]
    for r in report:
        faults = sum(len(x.get("review_faults") or []) + bool(x.get("error")) for x in r["renders"])
        lines.append(f"| {r['case']} | {r['category']} | {'yes' if r['pass'] else 'NO'} | {r['candidate_count']} | "
                     f"{len(r['labels_found'])}/{len(r['labels'])} | {faults} | | | | | | |")
    missing = [c for c in CATEGORIES if c not in {r["category"] for r in report}]
    if missing:
        lines += ["", "Missing categories (gate needs all): " + ", ".join(missing)]
    lines += ["", "Per render: see `case-XX/NN-sheet.png` and the `why` field for asset choices."]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--vision")
    parser.add_argument("--speech")
    parser.add_argument("--media-folder")
    parser.add_argument("--tracking-settings", type=Path)
    parser.add_argument("--style", choices=("brainrot", "funny", "competitive", "cinematic", "clean"))
    parser.add_argument("--draft", action="store_true", help="540x960 drafts (faster; HUD check is less sensitive)")
    args = parser.parse_args()
    managed = model_runtime150.configured() or {}
    vision = args.vision or managed.get("vision")
    if not vision:
        parser.error("Provide --vision or set up the managed Creator model")
    speech = args.speech or managed.get("speech", "")
    tracking = json.loads(args.tracking_settings.read_text(encoding="utf-8")) if args.tracking_settings else {}
    cases = json.loads(args.manifest.read_text(encoding="utf-8"))
    args.output.mkdir(parents=True, exist_ok=False)
    report = []
    for i, case in enumerate(cases, 1):
        folder = args.output / f"case-{i:02}"
        folder.mkdir()
        print(f"[{i}/{len(cases)}] {case['name']}", flush=True)
        media = patch.object(creator150, "asset_directory", return_value=args.media_folder) if args.media_folder else None
        try:
            if media:
                media.start()
            report.append(run_case(case, args.manifest.parent, folder, vision, speech, tracking, args.style, args.draft))
        except (ValueError, RuntimeError, OSError, subprocess.SubprocessError) as exc:
            report.append({"case": case["name"], "category": case.get("category"), "error": str(exc)[:300],
                           "pass": False, "candidate_count": 0, "labels": case.get("events", []),
                           "labels_found": [], "renders": []})
        finally:
            if media:
                media.stop()
        (args.output / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    (args.output / "summary.md").write_text(summary(report), encoding="utf-8")
    print(summary(report))


if __name__ == "__main__":
    main()
