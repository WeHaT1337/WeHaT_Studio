"""Run a private, labeled raw-gameplay benchmark against an assembled Studio."""
import argparse
import json
import subprocess
import threading
from pathlib import Path
from unittest.mock import patch

import brainrot156
import creator150
import model_runtime150
import review157
import shorts_engine as engine
import studio


def check_case(case, manifest_dir, output, vision, speech, tracking_options):
    source = (manifest_dir / case["source"]).resolve()
    meta = engine.probe(source)
    if meta["width"] <= meta["height"]:
        raise ValueError(f"{case['source']} is already portrait. Supply the original recording.")
    profile = case.get("profile", "brainrot")
    cancel = threading.Event()
    analysis = creator150.discover(
        str(source), profile, int(case.get("max_candidates", 5)), 2, vision, speech,
        lambda stage, _: print(stage, flush=True), cancel.is_set,
    )
    labels = case["events"]
    template = dict(studio.DEFAULTS, gpu=False)
    found = set()
    rows = []
    for index, candidate in enumerate(analysis["candidates"], 1):
        try:
            cfg = creator150.prepare_config(template, analysis, candidate)
            cfg, camera = creator150.prepare_camera(cfg, candidate, tracking_options, cancel)
            start, end = float(cfg["start"]), float(cfg["end"])
            story = candidate.get("story")
            events = [story["anchor"]] if story else brainrot156.verified_events(candidate)
            matches = [
                i for i, label in enumerate(labels)
                if start <= label["payoff"] <= end and any(
                    event["kind"] == label["kind"] and abs(label["payoff"] - event["t"]) <= 1.5 for event in events
                )
            ]
            video = output / f"{index:02}.mp4"
            engine.render(cfg, video, draft=True)
            found.update(matches)
            _, duration = engine.plan(cfg, meta)
            review = review157.inspect(video, duration, meta["audio"] or bool(cfg["music"]),
                                       engine.executable("ffmpeg"), engine.executable("ffprobe"))
            rows.append({
                "video": video.name, "start": start, "end": end, "labels_matched": matches,
                "events": events, "concept": story["concept"] if story else None,
                "camera": camera, "camera_applied": bool(cfg.get("zoom_on")),
                "review": review, "asset_choices": candidate.get("edit_review", {}).get("assets", {}),
            })
        except (ValueError, RuntimeError, OSError, subprocess.SubprocessError) as exc:
            rows.append({"error": str(exc)})
    return {"case": case["name"], "expected_events": labels, "matched_event_indices": sorted(found),
            "candidate_count": len(analysis["candidates"]), "renders": rows,
            "rejection_reasons": analysis.get("rejected", [])}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--vision")
    parser.add_argument("--speech")
    parser.add_argument("--media-folder")
    parser.add_argument("--tracking-settings", type=Path)
    args = parser.parse_args()
    managed = model_runtime150.configured() or {}
    vision = args.vision or managed.get("vision")
    if not vision:
        parser.error("Provide --vision or set up the managed Creator model")
    speech = args.speech or managed.get("speech", "")
    options = json.loads(args.tracking_settings.read_text(encoding="utf-8")) if args.tracking_settings else {}
    cases = json.loads(args.manifest.read_text(encoding="utf-8"))
    args.output.mkdir(parents=True, exist_ok=False)
    report = []
    for i, case in enumerate(cases, 1):
        folder = args.output / f"case-{i:02}"
        folder.mkdir()
        if args.media_folder and hasattr(creator150, "asset_directory"):
            with patch.object(creator150, "asset_directory", return_value=args.media_folder):
                row = check_case(case, args.manifest.parent, folder, vision, speech, options)
        else:
            row = check_case(case, args.manifest.parent, folder, vision, speech, options)
        report.append(row)
        (args.output / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
