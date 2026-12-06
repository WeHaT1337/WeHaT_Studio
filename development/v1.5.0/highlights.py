"""Local, bounded-memory highlight candidate discovery for WEHAT Studio.
Signal-based candidate scores are not semantic labels or predictions of views.
"""
from __future__ import annotations
import hashlib
import json
import math
import os
import statistics
import subprocess
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path

SCHEMA = 1
WIDTH, HEIGHT = 96, 54
MAX_SECONDS = 12 * 3600
PROFILES = {
    "brainrot": {"pre": 9, "post": 13, "style": "comedy", "max_effects": 3},
    "competitive": {"pre": 14, "post": 18, "style": "skill", "max_effects": 1},
    "funny": {"pre": 8, "post": 12, "style": "comedy", "max_effects": 2},
    "cinematic": {"pre": 12, "post": 16, "style": "cinematic", "max_effects": 1},
    "clean": {"pre": 10, "post": 14, "style": "clean", "max_effects": 0},
}

@dataclass(frozen=True)
class Sample:
    t: float
    motion: float
    audio: float = 0.0

@dataclass(frozen=True)
class Candidate:
    start: float
    end: float
    event: float
    score: int
    motion: float
    audio: float
    profile: str
    reason: str

def probe(path, ffprobe="ffprobe"):
    cmd = [ffprobe, "-v", "error", "-show_entries",
           "format=duration:stream=codec_type,width,height", "-of", "json", str(path)]
    data = json.loads(subprocess.check_output(cmd, timeout=30))
    duration = float(data["format"]["duration"])
    if not math.isfinite(duration) or not 0 < duration <= MAX_SECONDS:
        raise ValueError("Recording duration must be between zero and 12 hours")
    video = next((s for s in data["streams"] if s["codec_type"] == "video"), None)
    if video is None:
        raise ValueError("No video stream")
    return duration, any(s["codec_type"] == "audio" for s in data["streams"])

def fingerprint(path, rate, ffmpeg, ffprobe):
    p = Path(path).resolve()
    st = p.stat()
    h = hashlib.sha256()
    h.update(str((SCHEMA, str(p), st.st_size, st.st_mtime_ns, rate, ffmpeg, ffprobe)).encode())
    with p.open("rb") as f:
        h.update(f.read(65536))
        f.seek(max(0, st.st_size - 65536))
        h.update(f.read(65536))
    return h.hexdigest()

def blocks(cmd, size, cancel=lambda: False):
    """Read fixed-size records; never buffer an entire recording."""
    with tempfile.TemporaryFile() as err:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=err)
        try:
            while True:
                if cancel():
                    raise InterruptedError("Analysis cancelled")
                block = proc.stdout.read(size)
                if not block:
                    break
                yield block
            if proc.wait() != 0:
                err.seek(0)
                raise RuntimeError(err.read(4096).decode("utf-8", "replace"))
        finally:
            proc.stdout.close()
            if proc.poll() is None:
                proc.kill()
                proc.wait()

def scan(path, duration, has_audio, rate=2, ffmpeg="ffmpeg",
         progress=lambda stage, fraction: None, cancel=lambda: False):
    if rate not in (1, 2, 4):
        raise ValueError("Sample rate must be 1, 2 or 4")
    base = [ffmpeg, "-nostdin", "-v", "error", "-i", str(path)]
    video = base + ["-map", "0:v:0", "-an", "-vf",
                    f"fps={rate},scale={WIDTH}:{HEIGHT}:flags=area,format=gray",
                    "-f", "rawvideo", "-threads", "1", "pipe:1"]
    motion = []
    prev = None
    try:import numpy as np
    except ImportError:np=None
    for i, frame in enumerate(blocks(video, WIDTH * HEIGHT, cancel)):
        if len(frame) != WIDTH * HEIGHT:
            raise RuntimeError("Incomplete decoded video frame")
        # Exclude peripheral HUD and letterbox regions; approximate motion only.
        if prev is None:
            value = 0.0
        elif np is not None:
            current=np.frombuffer(frame,dtype=np.uint8).reshape(HEIGHT,WIDTH)[5:HEIGHT-8,8:WIDTH-8].astype(np.int16)
            before=np.frombuffer(prev,dtype=np.uint8).reshape(HEIGHT,WIDTH)[5:HEIGHT-8,8:WIDTH-8].astype(np.int16)
            value=float(np.abs(current-before).mean()/255)
        else:
            region = range(WIDTH * 5 + 8, WIDTH * (HEIGHT - 8) - 8)
            value = sum(abs(frame[j] - prev[j]) for j in region
                        if 8 <= j % WIDTH < WIDTH - 8) / ((HEIGHT - 13) * (WIDTH - 16) * 255)
        motion.append(value)
        prev = frame
        if i % (rate * 10) == 0:
            progress("video", min(1.0, i / rate / duration))
    if not motion:
        raise ValueError("No decoded frames")
    audio = []
    if has_audio:
        import array
        import sys
        hz = 8000
        audio_cmd = base + ["-map", "0:a:0", "-vn", "-ac", "1", "-ar", str(hz),
                            "-acodec", "pcm_s16le", "-f", "s16le", "pipe:1"]
        for i, block in enumerate(blocks(audio_cmd, hz // rate * 2, cancel)):
            samples = array.array("h")
            samples.frombytes(block[:len(block)//2*2])
            if sys.byteorder != "little":
                samples.byteswap()
            rms = math.sqrt(sum(x*x for x in samples) / max(1, len(samples))) / 32768
            audio.append(rms)
            if i % (rate * 10) == 0:
                progress("audio", min(1.0, i / rate / duration))
    progress("complete", 1.0)
    return [Sample(i/rate, m, audio[i] if i < len(audio) else 0.0)
            for i, m in enumerate(motion)]

def scale(values, floor):
    median = statistics.median(values)
    mad = statistics.median(abs(v-median) for v in values)
    return median, max(floor, mad * 1.4826)

def rank(samples, duration, profile="brainrot", count=10):
    if profile not in PROFILES or not 1 <= count <= 100:
        raise ValueError("Invalid profile or highlight count")
    if len(samples) < 3 or duration < 5:
        return []
    p = PROFILES[profile]
    mm, ms = scale([s.motion for s in samples], .012)
    am, aas = scale([s.audio for s in samples], .015)
    scores = []
    for i, s in enumerate(samples):
        m = max(0, (s.motion - mm)/ms)
        a = max(0, (s.audio - am)/aas)
        # Reject isolated hard cuts rather than assuming they are highlights.
        adjacent = [x.motion for x in samples[max(0,i-2):i]+samples[i+1:i+3]]
        if s.motion > .35 and adjacent and max(adjacent) < .06:
            m = 0
        score = min(10, m) * .68 + min(10, a) * .32
        if max(m, a) < 2.5 or score < 1.8:
            continue
        scores.append((score, s))
    accepted = []
    for score, s in sorted(scores, key=lambda x:(-x[0],x[1].t)):
        start = max(0, s.t-p["pre"])
        end = min(duration, s.t+p["post"])
        if end-start < 5:
            continue
        if any(start < c.end+2 and end+2 > c.start for c in accepted):
            continue
        accepted.append(Candidate(round(start,3), round(end,3), round(s.t,3),
            min(100, round(score*10)), round(s.motion,4), round(s.audio,4),
            profile, "Unusual motion and/or audio activity; review for context"))
        if len(accepted) >= count:
            break
    return accepted

def atomic_json(path, data):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".wehat-", dir=p.parent)
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as f:
            json.dump(data,f,indent=2,allow_nan=False)
        os.replace(tmp,p)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)

def analyze(path, cache_dir, profile="brainrot", count=10, rate=2,
            ffmpeg="ffmpeg", ffprobe="ffprobe", progress=lambda stage,fraction:None,
            cancel=lambda:False):
    if rate not in (1,2,4):
        raise ValueError("Unsupported sample rate")
    duration, has_audio = probe(path,ffprobe)
    key = fingerprint(path,rate,ffmpeg,ffprobe)
    cache = Path(cache_dir)/(key+".json")
    samples = None
    if cache.exists():
        try:
            data = json.loads(cache.read_text(encoding="utf-8"))
            if data["schema"] == SCHEMA and data["key"] == key:
                samples = [Sample(**x) for x in data["samples"]]
                if not samples or any(not all(math.isfinite(v) for v in (s.t,s.motion,s.audio))
                                      for s in samples):
                    samples = None
        except (OSError,ValueError,TypeError,KeyError):
            samples = None
    cached = samples is not None
    if not cached:
        samples = scan(path,duration,has_audio,rate,ffmpeg,progress,cancel)
        if cancel():
            raise InterruptedError("Analysis cancelled")
        if fingerprint(path,rate,ffmpeg,ffprobe) != key:
            raise RuntimeError("Recording changed during analysis")
        atomic_json(cache,{"schema":SCHEMA,"key":key,"samples":[asdict(s) for s in samples]})
    candidates = rank(samples,duration,profile,count)
    return {"schema":SCHEMA,"source":str(Path(path).resolve()),"duration":duration,
            "profile":profile,"sample_rate":rate,"cached":cached,
            "score_type":"signal salience, not predicted views",
            "candidates":[asdict(c) for c in candidates]}
