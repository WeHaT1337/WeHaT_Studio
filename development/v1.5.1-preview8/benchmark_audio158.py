"""Known-sound recognition benchmark with hard negatives and degradations.

Recognition of a specific meme sound inside a recording stays OPT-IN. This
benchmark decides whether that can change. It inserts each target sound into
real backing audio under controlled conditions (clean, quieter, reverb, pitch,
tempo, overlap with another sound), inserts hard negatives that must not be
detected, and reports recall, precision and false positives per minute for the
Preview 7 matchers.

    python benchmark_audio158.py --targets faah1.wav faah2.wav \
        --negatives other_sounds/ --backings raw1.mp4 raw2.mp4 --out audio-report.json

Use your own files; nothing is uploaded. --synthetic runs a harness self-test
with generated tones (it validates the code path, not real-world accuracy).
"""
import argparse
import json
import random
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "v1.5.1-preview7"))
import benchmark_audio as p7  # noqa: E402

RATE = p7.RATE
AUDIO = {".wav", ".mp3", ".ogg", ".m4a", ".flac", ".aac", ".mp4", ".mkv", ".mov"}
CONDITIONS = {
    "clean": None,
    "quiet_-12dB": "volume=0.25",
    "reverb": "aecho=0.8:0.7:60|130:0.35|0.22",
    "pitch_+2st": "asetrate={r},aresample=8000,atempo={inv}".replace("{r}", str(round(RATE * 2 ** (2 / 12)))).replace("{inv}", f"{2 ** (-2 / 12):.5f}"),
    "pitch_-3st": "asetrate={r},aresample=8000,atempo={inv}".replace("{r}", str(round(RATE * 2 ** (-3 / 12)))).replace("{inv}", f"{2 ** (3 / 12):.5f}"),
    "tempo_0.87": "atempo=0.87",
    "tempo_1.15": "atempo=1.15",
    "overlap": "OVERLAP",
}
MATCH_SECONDS = .25


def files(paths):
    out = []
    for p in map(Path, paths):
        out += sorted(x for x in p.rglob("*") if x.suffix.lower() in AUDIO) if p.is_dir() else [p]
    return out


def level(cue, bed, db):
    return 10 ** (db / 20) * np.std(bed) / max(np.std(cue), 1e-6)


def build(target, negatives, backing, seed):
    """One 60 s track per target/backing pair, with known positive times."""
    rng = random.Random(seed)
    bed = np.resize(backing, 60 * RATE).astype(float)
    track = bed.copy()
    positives, hard = [], []
    slots = [2. + 3.4 * i for i in range(17)]
    rng.shuffle(slots)
    for name, chain in CONDITIONS.items():
        at = slots.pop()
        cue = target if chain in (None, "OVERLAP") else p7.transform(target, chain)
        cue = cue[: 3 * RATE]
        start = round(at * RATE)
        track[start:start + len(cue)] += level(cue, bed, -2) * cue[: len(track) - start]
        if chain == "OVERLAP" and negatives:
            other = rng.choice(negatives)[: 2 * RATE]
            track[start:start + len(other)] += level(other, bed, -2) * other[: len(track) - start]
        positives.append((at, name))
    for other in negatives:
        if not slots:
            break
        at = slots.pop()
        start = round(at * RATE)
        other = other[: 3 * RATE]
        track[start:start + len(other)] += level(other, bed, -2) * other[: len(track) - start]
        hard.append(at)
    return track, bed, positives, hard


def detectors(target):
    sound = target[: 2 * RATE]
    bank = [p7.speed_variant(sound, s) for s in (.84, .88, .92, .96, 1.04, 1.08, 1.12, 1.16)] + [sound]
    grid = (.85, .875, .9, .925, .95, .975, 1.025, 1.05, 1.075, 1.1, 1.125, 1.15, 1.175, 1.2)
    expanded = bank + [p7.transform(sound, f"atempo={s}") for s in grid] + [p7.pitch_variant(sound, s) for s in grid]
    spacing = min(.7, max(.4, len(sound) / RATE * .6))
    methods = {
        "waveform": (p7.waveform, [sound], 1, .22),
        "waveform_speed_and_pitch_grid": (p7.waveform, expanded, 1, .22),
        "spectral_onsets_speed_and_pitch_grid": (p7.spectral, expanded, p7.HOP, .16),
    }
    out = {}
    for name, (compare, templates, hop, threshold) in methods.items():
        out[name] = (lambda signal, c=compare, t=templates, h=hop, th=threshold:
                     p7.peaks([c(signal, x) for x in t], h, th, spacing, max_hits=60))
    return out


def score(hits, positives, hard):
    found, false, on_negative = {}, 0, 0
    for _, t in hits:
        near = [(abs(t - at), at, name) for at, name in positives if abs(t - at) <= MATCH_SECONDS]
        if near:
            found[min(near)[2]] = True
        else:
            false += 1
            on_negative += any(abs(t - at) <= 1.5 for at in hard)
    return {name: bool(found.get(name)) for _, name in positives}, false, on_negative


def run(targets, negatives, backings, seed=7):
    results = {}
    for ti, target in enumerate(targets):
        det = detectors(target)
        for bi, backing in enumerate(backings):
            track, bed, positives, hard = build(target, negatives, backing, seed + 31 * ti + bi)
            for method, detect in det.items():
                hit, false, on_negative = score(detect(track), positives, hard)
                background_false = len(detect(bed))
                row = results.setdefault(method, {"conditions": {c: [0, 0] for c in CONDITIONS},
                                                  "false_positives": 0, "false_on_hard_negatives": 0,
                                                  "false_on_unmodified_backing": 0, "minutes": 0.})
                for name, ok in hit.items():
                    row["conditions"][name][0] += ok
                    row["conditions"][name][1] += 1
                row["false_positives"] += false
                row["false_on_hard_negatives"] += on_negative
                row["false_on_unmodified_backing"] += background_false
                row["minutes"] += 2.  # mixed track + unmodified backing
    for row in results.values():
        tp = sum(a for a, _ in row["conditions"].values())
        n = sum(b for _, b in row["conditions"].values())
        fp = row["false_positives"] + row["false_on_unmodified_backing"]
        row["recall"] = round(tp / max(1, n), 3)
        row["precision"] = round(tp / max(1, tp + fp), 3)
        row["false_positives_per_minute"] = round(fp / max(1e-9, row["minutes"]), 3)
        row["recall_by_condition"] = {k: f"{a}/{b}" for k, (a, b) in row.pop("conditions").items()}
        # Bar for turning recognition on by default; otherwise it stays opt-in.
        # At least 40 insertions (e.g. 5 targets x 1 backing x 8 conditions).
        row["positives"] = n
        row["meets_default_on_bar"] = n >= 40 and row["recall"] >= .9 and row["false_positives_per_minute"] <= .1 and all(
            int(v.split("/")[0]) >= .8 * int(v.split("/")[1]) for v in row["recall_by_condition"].values())
    return results


def synthetic():
    t = np.arange(int(.9 * RATE)) / RATE
    falling = np.sin(2 * np.pi * np.cumsum(np.linspace(700, 260, t.size)) / RATE) * np.exp(-t * 1.2)
    target = falling + .4 * np.sin(2 * np.pi * np.cumsum(np.linspace(1400, 520, t.size)) / RATE) * np.exp(-t)
    rising = np.sin(2 * np.pi * np.cumsum(np.linspace(260, 700, t.size)) / RATE)
    burst = np.random.default_rng(1).normal(0, .5, int(.4 * RATE))
    tone = np.sin(2 * np.pi * 480 * np.arange(int(.6 * RATE)) / RATE)
    rng = np.random.default_rng(2)
    backing = np.convolve(rng.normal(0, 1, 30 * RATE), np.ones(12) / 12, "same") + .3 * np.sin(
        2 * np.pi * 110 * np.arange(30 * RATE) / RATE)
    return [target], [rising, burst, tone], [backing]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--targets", nargs="*", default=[])
    parser.add_argument("--negatives", nargs="*", default=[])
    parser.add_argument("--backings", nargs="*", default=[])
    parser.add_argument("--out", type=Path)
    parser.add_argument("--synthetic", action="store_true")
    args = parser.parse_args()
    if args.synthetic:
        targets, negatives, backings = synthetic()
        note = "SYNTHETIC SELF-TEST: validates the harness only; not evidence of real-world accuracy."
    else:
        if not args.targets or not args.backings:
            parser.error("Give --targets and --backings (and ideally --negatives), or --synthetic")
        targets = [p7.decode(p)[: 3 * RATE] for p in files(args.targets)]
        negatives = [p7.decode(p)[: 3 * RATE] for p in files(args.negatives)]
        backings = [p7.decode(p) for p in files(args.backings)]
        note = f"{len(targets)} targets, {len(negatives)} hard negatives, {len(backings)} backings"
    report = {"note": note, "match_window_seconds": MATCH_SECONDS, "methods": run(targets, negatives, backings)}
    text = json.dumps(report, indent=2)
    if args.out:
        args.out.write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
