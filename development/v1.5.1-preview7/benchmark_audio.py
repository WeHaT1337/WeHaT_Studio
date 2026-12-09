"""Compare offline matching using a local sound reference and mixed audio."""
import argparse
import json
import subprocess

import numpy as np

RATE = 8000
HOP = 80
WINDOW = 320


def decode(path):
    result = subprocess.run(
        ["ffmpeg", "-nostdin", "-v", "error", "-i", str(path), "-t", "90", "-vn",
         "-ac", "1", "-ar", str(RATE), "-f", "f32le", "-"],
        check=True, capture_output=True,
    )
    return np.frombuffer(result.stdout, dtype="<f4").astype(float)


def transform(audio, chain):
    result = subprocess.run(
        ["ffmpeg", "-nostdin", "-v", "error", "-f", "f32le", "-ar", str(RATE), "-ac", "1",
         "-i", "-", "-af", chain, "-ar", str(RATE), "-f", "f32le", "-"],
        input=audio.astype("<f4").tobytes(), check=True, capture_output=True,
    )
    return np.frombuffer(result.stdout, dtype="<f4").astype(float)


def waveform(target, template):
    size = len(template)
    if not 0 < size <= len(target):
        return np.empty(0)
    template = template - template.mean()
    fft_size = 1 << (len(target) + size - 2).bit_length()
    product = np.fft.rfft(target, fft_size) * np.fft.rfft(template[::-1], fft_size)
    cross = np.fft.irfft(product, fft_size)[size - 1:len(target)]
    total = np.r_[0., target.cumsum()]
    power = np.r_[0., (target ** 2).cumsum()]
    variance = power[size:] - power[:-size] - (total[size:] - total[:-size]) ** 2 / size
    normalizer = np.linalg.norm(template) * np.sqrt(np.maximum(variance, 1e-14))
    return cross / np.maximum(normalizer, 1e-12)


def spectrum(audio):
    windows = np.lib.stride_tricks.sliding_window_view(audio, WINDOW)[::HOP]
    energy = np.abs(np.fft.rfft(windows * np.hanning(WINDOW))) ** 2
    edges = [3, 5, 7, 9, 12, 16, 20, 25, 32, 40, 51, 65, 81, 103, 128, 160]
    bands = np.stack([energy[:, a:b].mean(axis=1) for a, b in zip(edges, edges[1:])], axis=-1)
    log = np.log(np.maximum(bands, 1e-7))
    # Onsets and band changes are more useful than stationary background tones.
    return np.diff(log, axis=0)


def spectral(target, template):
    x, y = spectrum(target), spectrum(template)
    if len(x) < len(y):
        return np.empty(0)
    windows = np.lib.stride_tricks.sliding_window_view(x, len(y), axis=0)
    vector = y.T
    cross = np.einsum("wft,ft->w", windows, vector)
    norm = np.sqrt(np.einsum("wft,wft->w", windows, windows)) * np.linalg.norm(vector)
    return cross / np.maximum(norm, 1e-12)


def peaks(runs, hop, threshold, spacing, max_hits=25):
    candidates = []
    for scores in runs:
        if len(scores) < 3:
            continue
        indices = np.flatnonzero((scores[1:-1] >= threshold) & (scores[1:-1] >= scores[:-2])
                                 & (scores[1:-1] >= scores[2:])) + 1
        strongest = sorted(indices, key=lambda index: -scores[index])[:1000]
        candidates.extend((float(scores[index]), index * hop / RATE) for index in strongest)
    selected = []
    for score, timestamp in sorted(candidates, reverse=True):
        if all(abs(timestamp - time) >= spacing for _, time in selected):
            selected.append((score, timestamp))
        if len(selected) == max_hits:
            break
    return selected


def speed_variant(sound, speed):
    return transform(sound, f"asetrate={round(RATE * speed)},aresample={RATE}")


def pitch_variant(sound, pitch):
    return transform(sound, f"asetrate={round(RATE * pitch)},aresample={RATE},atempo={1 / pitch}")


def evidence(hits, expected):
    pending = list(expected)
    incorrect = []
    for score, time in hits:
        closest = min(pending, key=lambda t: abs(t - time), default=-100)
        if abs(closest - time) <= .16:
            pending.remove(closest)
        else:
            incorrect.append([round(time, 3), round(score, 3)])
    return {"true_positives": len(expected) - len(pending), "false_positives": incorrect, "missed": pending}


def report(sound, background, reference=None):
    if len(sound) < WINDOW * 3 or len(background) < RATE * 9:
        raise ValueError("Use a sound longer than 0.12 s and a backing clip of at least 9 s")
    if np.max(np.abs(sound)) < 1e-4:
        raise ValueError("Reference sound is silent")
    sound = sound[:2 * RATE]
    background = background[:12 * RATE].copy()
    mixed = background.copy()
    # Known insertion times with independent tempo and pitch shifts and a
    # pitch+tempo change between points in the matching grid.
    variants = [
        sound, speed_variant(sound, .88),
        transform(sound, "atempo=1.173"),
        pitch_variant(sound, 1.147),
    ]
    expected = [1., 2.7, 4.4, 6.1]
    for at, cue in zip(expected, variants):
        offset = round(at * RATE)
        level = .65 * np.std(background) / max(np.std(cue), 1e-5)
        mixed[offset:offset + len(cue)] += level * cue
    bank = [speed_variant(sound, speed) for speed in (.84, .88, .92, .96, 1.04, 1.08, 1.12, 1.16)] + [sound]
    grid = (.85, .875, .9, .925, .95, .975, 1.025, 1.05, 1.075, 1.1, 1.125, 1.15, 1.175, 1.2)
    expanded = bank + [transform(sound, f"atempo={speed}") for speed in grid] + [
        pitch_variant(sound, pitch) for pitch in grid
    ]
    methods = {
        "waveform": (waveform, [sound], 1, .22),
        "waveform_speed_grid": (waveform, bank, 1, .22),
        "spectral_onsets_speed_grid": (spectral, bank, HOP, .16),
        "waveform_speed_and_pitch_grid": (waveform, expanded, 1, .22),
        "spectral_onsets_speed_and_pitch_grid": (spectral, expanded, HOP, .16),
    }
    spacing = min(.7, max(.4, len(sound) / RATE * .6))
    result = {}
    for name, (compare, templates, hop, threshold) in methods.items():
        def detect(signal):
            return peaks([compare(signal, template) for template in templates], hop, threshold, spacing)
        row = {"threshold": threshold, "injected": evidence(detect(mixed), expected),
               "unmodified_background": evidence(detect(background), [])}
        if reference is not None:
            row["unlabelled_reference_candidates"] = [
                [round(time, 3), round(score, 3)] for score, time in detect(reference)[:8]
            ]
        result[name] = row
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sound")
    parser.add_argument("background")
    parser.add_argument("--reference")
    args = parser.parse_args()
    print(json.dumps(report(decode(args.sound), decode(args.background),
                            decode(args.reference) if args.reference else None), indent=2))
