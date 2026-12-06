"""Word-active ASS captions for the main Studio renderer. Only matching,
validated caption rows are styled; stale metadata never adds text by itself."""
import json,math

def metadata(raw,duration):
    if isinstance(raw,str):raw=json.loads(raw or "[]")
    if not isinstance(raw,list) or len(raw)>2500:raise ValueError("Invalid word caption metadata")
    clean=[]
    for r in raw:
        try:
            a,b=float(r["start"]),float(r["end"])
            text=r["text"];active=r["active"]
            if not (math.isfinite(a) and math.isfinite(b) and 0<=a<b<=duration+.001 and isinstance(text,str) and len(text)<=60 and isinstance(active,int) and not isinstance(active,bool) and 0<=active<len(text.split())):continue
            clean.append({"start":a,"end":b,"text":text,"active":active})
        except (ValueError,TypeError,KeyError):continue
    return clean

def active_index(cfg,a,b,text,duration=180):
    try:
        for r in metadata(cfg.get("word_caption_data","[]"),duration):
            if r["text"]!=text:continue
            t=cfg.get("_word_preview")
            if t is not None:
                if r["start"]<=float(t)<r["end"]:return r["active"]
            elif abs(a-r["start"])<.002 and abs(b-r["end"])<.002:return r["active"]
    except (ValueError,TypeError):pass
    return None

def ass_line(cfg,a,b,text):
    idx=active_index(cfg,a,b,text)
    if idx is None:return None
    words=text.split();lines=[];current=[];length=0
    for i,w in enumerate(words):
        if current and length+1+len(w)>23:
            lines.append(" ".join(current));current=[];length=0
        clean=w.replace("\\","／").replace("{","(").replace("}",")")
        current.append(r"{\c&H0000FFFF&\fscx112\fscy112}"+clean+r"{\r}" if i==idx else clean)
        length+=len(w)+(1 if length else 0)
    if current:lines.append(" ".join(current))
    return r"\N".join(lines)

def apply_speech(cfg,speech,duration):
    rows=metadata(speech,duration)
    if not rows:return cfg
    rows.sort(key=lambda r:r["start"]);clean=[]
    for r in rows:
        if clean and r["start"]<clean[-1]["end"]-.001:continue
        clean.append(r)
    cfg["hook"]="";cfg["hook_seconds"]=""
    cfg["captions"]="\n".join(f"{r['start']:.3f} | {r['end']:.3f} | {r['text']}" for r in clean)
    cfg["word_caption_data"]=json.dumps(clean)
    cfg["caption_animation"]="None"
    return cfg
