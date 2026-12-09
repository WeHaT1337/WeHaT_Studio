"""Technical checks on complete Creator renders."""
import json
import re
import subprocess

from highlights import hidden_process


def inspect(path, expected, audio_expected, ffmpeg, ffprobe):
    """Report concrete faults before Creator marks a batch result ready."""
    probe = subprocess.run(
        [ffprobe, "-v", "error", "-show_streams", "-of", "json", str(path)],
        capture_output=True, check=True, timeout=30, **hidden_process(),
    )
    streams = json.loads(probe.stdout)["streams"]
    video = next((stream for stream in streams if stream["codec_type"] == "video"), {})
    audio = next((stream for stream in streams if stream["codec_type"] == "audio"), {})
    width, height = video.get("width", 0), video.get("height", 0)
    duration = float(video.get("duration") or 0)
    audio_duration = float(audio.get("duration") or 0)
    faults = []
    if not width or width * 16 != height * 9:
        faults.append("Rendered dimensions are not 9:16")
    if abs(duration - expected) > .12 or abs(audio_duration - duration) > .12:
        faults.append("Rendered duration or audio/video alignment differs from the timeline")
    rendered = subprocess.run(
        [ffmpeg, "-nostdin", "-hide_banner", "-xerror", "-threads", "2", "-i", str(path),
         "-map", "0:v:0", "-map", "0:a:0", "-af", "silencedetect=n=-50dB:d=0.25,volumedetect",
         "-f", "null", "-"],
        capture_output=True, text=True, errors="replace", timeout=max(45, expected * 4),
        **hidden_process(),
    )
    if rendered.returncode:
        faults.append("Full video/audio decode failed")
    silent = sum(float(value) for value in re.findall(r"silence_duration: ([\d.]+)", rendered.stderr))
    if audio_expected and silent >= .95 * expected:
        faults.append("The mix is nearly silent despite a selected audio source")
    peak = re.search(r"max_volume: ([^ ]+) dB", rendered.stderr)
    return {
        "duration_seconds": round(duration, 3), "audio_duration_seconds": round(audio_duration, 3),
        "dimensions": [width, height], "silence_seconds_below_minus_50_db": round(silent, 3),
        "sample_peak_dbfs": float(peak.group(1)) if peak else None, "faults": faults,
    }
