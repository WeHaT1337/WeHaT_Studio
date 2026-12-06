"""Curated meme-style pack staging and event-driven selection.
No download happens on end-user systems. Run the fetch explicitly at build time.
Staged assets require listening review and a pinned manifest before shipping.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import math
import os
import subprocess
import tempfile
import urllib.request
from pathlib import Path
from urllib.parse import urlparse
import wave
import array
import sys

ORIGIN = "https://voicechange.io"
CATALOG = {
    "fahhh": {"label":"FAHHH (recreated)", "events":["fail","death"], "gain":.82,"delay":0.0},
    "vine-boom": {"label":"Vine Boom-style (recreated)", "events":["surprise","reveal"], "gain":.72,"delay":.12},
    "bruh": {"label":"Bruh (recreated)", "events":["fail","awkward"], "gain":.76,"delay":.15},
    "metal-pipe": {"label":"Metal pipe (recreated)", "events":["impact","chaos"], "gain":.62,"delay":0.0},
}
LIMIT = 2*1024*1024

def fetch(url, max_bytes=LIMIT):
    p = urlparse(url)
    if p.scheme != "https" or p.hostname != "voicechange.io":
        raise ValueError("Unexpected sound source")
    with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"WEHAT-Studio-Asset-Review/1.0"}), timeout=20) as r:
        q=urlparse(r.geturl())
        if q.scheme!="https" or q.hostname!="voicechange.io":
            raise ValueError("Unexpected sound redirect")
        data=r.read(max_bytes+1)
        if len(data)>max_bytes:
            raise ValueError("Sound resource exceeds limit")
        return data

def normalize(src, dst, ffmpeg="ffmpeg"):
    subprocess.run([ffmpeg,"-nostdin","-v","error","-y","-i",str(src),
                    "-vn","-ac","1","-ar","48000","-c:a","pcm_s16le",str(dst)],
                    check=True,timeout=30)
    with wave.open(str(dst),"rb") as w:
        frames=w.getnframes()
        if not .1<=frames/w.getframerate()<=5:
            raise ValueError("Invalid effect duration")
        a=array.array("h",w.readframes(frames))
    if sys.byteorder!="little": a.byteswap()
    peak=max(abs(x) for x in a)
    if peak<100:
        raise ValueError("Silent effect")
    gain=0.88*32767/peak
    a=array.array("h",(round(x*gain) for x in a))
    if sys.byteorder!="little":a.byteswap()
    with wave.open(str(dst),"wb") as w:
        w.setparams((1,2,48000,0,"NONE","not compressed"))
        w.writeframes(a.tobytes())
    return round(frames/48000,3)

def stage_pack(destination, ffmpeg="ffmpeg"):
    out=Path(destination)
    out.mkdir(parents=True,exist_ok=True)
    records={}
    with tempfile.TemporaryDirectory() as d:
        temp=Path(d)
        for key,meta in CATALOG.items():
            page=ORIGIN+"/soundboard/memes/"+key
            url=ORIGIN+"/downloads/sounds/"+key+".mp3"
            html=fetch(page).decode("utf-8","replace")
            if "CC0" not in html or key+".mp3" not in html:
                raise ValueError("License or asset link not present on source page: "+key)
            raw=fetch(url)
            mp3=temp/(key+".mp3")
            wav=temp/(key+".wav")
            mp3.write_bytes(raw)
            duration=normalize(mp3,wav,ffmpeg)
            data=wav.read_bytes()
            # No publish or auto-import; preserve review evidence.
            (out/(key+".wav")).write_bytes(data)
            records[key]={**meta,"file":key+".wav","source":page,"download":url,
                "license":"CC0-1.0 (provider statement; recreated, not original)",
                "source_sha256":hashlib.sha256(raw).hexdigest(),
                "sha256":hashlib.sha256(data).hexdigest(),"duration":duration}
    (out/"manifest.json").write_text(json.dumps({"review_required":True,"assets":records},
        indent=2),encoding="utf-8")
    return records

def select_effects(events, available, style="brainrot", max_effects=3, duration=60):
    """Select only from independently classified events; motion peaks alone are not labels."""
    if style=="clean" or max_effects<=0: return []
    max_effects=min(max_effects, 8)
    if style in ("competitive","cinematic"):max_effects=min(max_effects,1)
    result=[]
    used=set()
    last=-100.
    # Chronological deterministic selection with a confidence floor and cooldown.
    for event in sorted(events,key=lambda e:float(e["t"])):
        t=float(event["t"])
        conf=float(event["confidence"])
        if not math.isfinite(t) or not math.isfinite(conf) or not 0<=t<duration or conf<.78:
            continue
        if t-last<4:continue
        options=[(k,v) for k,v in CATALOG.items() if k in available and k not in used
                 and event["kind"] in v["events"]]
        if not options:continue
        k,meta=options[0]
        when=t+meta["delay"]
        if when>=duration:continue
        result.append({"sound":k,"start":round(when,3),"gain":meta["gain"],
                       "event":event["kind"],"confidence":conf})
        used.add(k);last=when
        if len(result)>=max_effects:break
    return result

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--fetch",required=True)
    args=p.parse_args()
    print(json.dumps(stage_pack(args.fetch),indent=2))
