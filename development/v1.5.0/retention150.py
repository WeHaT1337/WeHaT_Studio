"""Conservative event-aware trimming and near-duplicate detection.
No view forecasts, invented event labels, or forced jump cuts."""
from __future__ import annotations
import copy
import math

def refine(analysis):
    out=copy.deepcopy(analysis)
    for c in out["candidates"]:
        sem=c.get("semantic",{})
        events=[e for e in sem.get("events",[]) if e.get("confidence",0)>=.88 and c["start"]<=e["t"]<c["end"]]
        if not events:continue
        profile=analysis["profile"]
        pre,post=(5,4) if profile in ("brainrot","funny") else (9,6)
        a,b=c["start"],c["end"]
        # Retain setup and payoff; avoid trimming a weakly classified moment.
        first=min(e["t"] for e in events);last=max(e["t"] for e in events)
        a2=max(a,first-pre);b2=min(b,last+post)
        if b2-a2>=8 and b2-a2<=b-a-2:
            c["original_interval"]=[a,b];c["start"]=round(a2,3);c["end"]=round(b2,3)
            c["retention_note"]="Trimmed outer context conservatively around classified event(s); review before export."
        if sem.get("scores",{}).get("hook",0)<45:
            c["retention_note"]=(c.get("retention_note","")+" Opening hook may need manual review.").strip()
    return out

def dhash(frame):
    from PIL import Image
    im=frame.convert("L").resize((9,8),Image.Resampling.BILINEAR)
    a=list(im.getdata())
    result=0
    for y in range(8):
        for x in range(8):result=(result<<1)|int(a[y*9+x]>a[y*9+x+1])
    return result

def duplicate(a,b):
    # Very conservative: require multiple corresponding near-identical frames
    # and enough temporal diversity to avoid equating generic static menus.
    if len(a)!=len(b) or len(a)<6:return False
    if len(set(a))<4 or len(set(b))<4:return False
    return sum((x^y).bit_count()<=3 for x,y in zip(a,b))>=math.ceil(.875*len(a))

def deduplicate(candidates):
    kept=[]
    for c in candidates:
        hashes=c.get("frame_hashes",[])
        if hashes and any(duplicate(hashes,d.get("frame_hashes",[])) for d in kept):continue
        kept.append(c)
    return kept
