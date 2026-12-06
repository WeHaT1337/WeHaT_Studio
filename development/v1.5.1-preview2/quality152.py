"""Preview 2: native HUD evidence and full-clip review.
No claims of OCR accuracy; all model readings are exposed in local diagnostics.
"""
from __future__ import annotations
import json, math, subprocess, tempfile
from pathlib import Path
import quality151
import highlights

HUD_PROMPT="""Read ONLY the visible player K/D/A (kills/deaths/assists) counter in each numbered HUD strip.
The strip may be from any gameplay or may have no personal K/D/A counter.
A team score, creep score, time, FPS or ping is NOT personal K/D/A.
A valid personal counter is three integers separated by slashes, e.g. 12/3/7.
Read every row separately. Do not interpolate, guess or copy values from other rows.
If the digits are unclear or there is no K/D/A, use null.
Return JSON only: {"rows":[{"row":0,"kda":[12,3,7]},{"row":1,"kda":null}]}.
Include one row per numbered strip. No extra text."""
SHORT_LIMIT=90
GROUP=6

def windows(analysis):
    """Short input has one continuous context; merge nearby proposals for long recordings."""
    d=float(analysis["duration"]);rows=analysis["candidates"]
    if 5<=d<=SHORT_LIMIT:
        return [dict(start=0.,end=d,score=max([c["score"] for c in rows] or [0]),
                     reason="Full short recording; continuous context",manual_source=True)]
    merged=[]
    for c in sorted(rows,key=lambda x:x["start"]):
        c=dict(c)
        if merged and c["start"]<=merged[-1]["end"]+12 and max(c["end"],merged[-1]["end"])-merged[-1]["start"]<=75:
            last=merged[-1];last["end"]=max(last["end"],c["end"]);last["score"]=max(last["score"],c["score"])
        else:merged.append(c)
    return merged

def read_rows(raw,n):
    x=quality151.obj(raw);rows=x.get("rows")
    if not isinstance(rows,list):raise ValueError("Missing HUD rows")
    out=[None]*n;seen=set()
    for r in rows:
        if not isinstance(r,dict):continue
        i=r.get("row");v=r.get("kda")
        if type(i) is not int or not 0<=i<n:continue
        if i in seen:out[i]=None;continue
        seen.add(i)
        if isinstance(v,list) and len(v)==3 and all(type(a) is int and 0<=a<=99 for a in v):
            out[i]=tuple(v)
    return out

def hud_frames(path,start,end,ffmpeg="ffmpeg",cancel=lambda:False):
    """Decode one continuous span at 1Hz. Native pixels before enlarging for the model."""
    from PIL import Image
    # Width scales with source height, so ultrawide sources preserve the HUD area.
    # Top 4.5% captures the player's score strip; use a wider margin than the preset.
    vf="fps=1,crop=min(iw\\,trunc(ih*0.52/2)*2):max(2\\,trunc(ih*0.045/2)*2):iw-ow:0,scale=960:-2:flags=lanczos"
    cmd=[ffmpeg,"-nostdin","-v","error","-threads","2","-ss",str(start),"-i",str(path),
         "-t",str(end-start),"-an","-vf",vf,"-f","image2pipe","-vcodec","mjpeg","-threads","1","pipe:1"]
    # Bounded by the candidate window, not the full recording.
    import io
    with tempfile.TemporaryFile() as err:
        p=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=err,**highlights.hidden_process())
        try:
            buf=b"";i=0
            while True:
                if cancel():raise InterruptedError("Cancelled")
                chunk=p.stdout.read(65536)
                if not chunk:break
                buf+=chunk
                if len(buf)>8*1024*1024:raise ValueError("Oversized HUD image")
                while True:
                    a=buf.find(b"\xff\xd8");b=buf.find(b"\xff\xd9",a+2) if a>=0 else -1
                    if a<0 or b<0:break
                    data=buf[a:b+2];buf=buf[b+2:]
                    t=start+i+.5;i+=1
                    if t>=end:continue
                    with Image.open(io.BytesIO(data)) as im:yield round(t,3),im.convert("RGB")
            if p.wait(timeout=15)!=0:raise RuntimeError("HUD decode failed")
        finally:
            if p.poll() is None:p.kill();p.wait()
            p.stdout.close()

def sheet(group):
    from PIL import Image,ImageDraw
    w=max(im.width for _,im in group);h=max(im.height for _,im in group)+8
    out=Image.new("RGB",(w+64,h*len(group)),(21,23,29));draw=ImageDraw.Draw(out)
    for i,(_,im) in enumerate(group):
        y=i*h;draw.text((8,y+12),str(i),fill="white")
        out.paste(im,(64,y))
    return out

def read_hud(path,start,end,backend,ffmpeg="ffmpeg",cancel=lambda:False,progress=lambda *_:None):
    all_reads=[];errors=[];group=[]
    def flush():
        if not group:return
        if cancel():raise InterruptedError("Cancelled")
        try:
            raw=backend.infer([group[0][0]],[sheet(group)],HUD_PROMPT)
            readings=read_rows(raw,len(group))
            all_reads.extend({"t":t,"kda":list(v) if v else None} for (t,_),v in zip(group,readings))
        except (ValueError,TypeError,KeyError,RuntimeError) as exc:
            errors.append({"start":group[0][0],"error":str(exc)[:180]})
            all_reads.extend({"t":t,"kda":None} for t,_ in group)
        group.clear()
    for t,im in hud_frames(path,start,end,ffmpeg,cancel):
        group.append((t,im))
        if len(group)==GROUP:flush();progress(t-start,end-start)
    flush()
    return all_reads,errors

def streak(readings):
    """Require consecutive identical states, then multiple distinct +1 kill steps.
    Null or unstable readings never count as a kill. Do not bridge long gaps or deaths.
    """
    states=[];run=[]
    def flush():
        if len(run)>=2:states.append({"first":run[0]["t"],"last":run[-1]["t"],"kda":run[0]["kda"]})
    for r in readings:
        t=r["t"];v=r.get("kda")
        if not v or (run and (v!=run[-1]["kda"] or t-run[-1]["t"]>1.6)):
            flush();run=[]
        if v:run.append(r)
    flush()
    best=[];chain=[]
    for a,b in zip(states,states[1:]):
        k,d,s=a["kda"];kk,dd,ss=b["kda"]
        gap=b["first"]-a["last"]
        if 0<gap<=5 and kk==k+1 and dd==d and ss>=s:
            if not chain:chain=[a]
            chain.append(b)
            if len(chain)>len(best):best=chain[:]
        else:
            chain=[]
    if len(best)<3:return None
    return {"kills":len(best)-1,"start":best[0]["last"],"payoff":best[-1]["first"],
            "states":best,"method":"repeated HUD readings; same local model; needs review"}

def from_streak(c,e,analysis):
    # Preserve the full manually selected source. For long windows retain setup
    # and final payoff, with no gaps inside the streak.
    start=c["start"] if c.get("manual_source") else max(c["start"],e["start"]-5)
    end=c["end"] if c.get("manual_source") else min(c["end"],e["payoff"]+4)
    if end-start<5:return None
    row=dict(c,start=round(start,3),end=round(end,3),editorial_score=min(98,72+4*e["kills"]),
             hud_evidence=e)
    row["semantic"]={"perspective":"top-down","summary":f'{e["kills"]} consecutive personal kill-counter increases; no deaths observed. Review HUD evidence.',
                     "confidence":0.0,"events":[],"caption":"","scores":{}}
    # This is evidence of a streak, not proof of a comic event. No meme sounds.
    return row

class Audit:
    def __init__(self,backend):self.backend=backend;self.records=[]
    def infer(self,times,frames,prompt):
        raw=self.backend.infer(times,frames,prompt)
        self.records.append({"stage":"dense" if prompt==quality151.VERIFY else "outcome",
                             "times":times,"raw":str(raw)[:12000]})
        return raw

def rank(analysis,backend,sample,ffmpeg="ffmpeg",limit=10,progress=lambda *_:None,cancel=lambda:False):
    candidates=windows(analysis);kept=[];rejected=[];diagnostics=[]
    total=len(candidates)
    for i,c in enumerate(candidates):
        if cancel():raise InterruptedError("Cancelled")
        progress(i,total)
        reads=[];errors=[];e=None
        try:
            reads,errors=read_hud(analysis["source"],c["start"],c["end"],backend,ffmpeg,cancel)
            e=streak(reads)
        except (ValueError,RuntimeError,subprocess.SubprocessError,OSError) as exc:
            errors.append({"error":str(exc)[:180]})
        diag={"start":c["start"],"end":c["end"],"signal_score":c["score"],
              "hud_readings":reads,"hud_errors":errors,"hud_streak":e}
        if e and (row:=from_streak(c,e,analysis)):
            kept.append(row);diag["decision"]="HUD streak candidate";diagnostics.append(diag);continue
        audit=Audit(backend)
        try:
            r=quality151.rank({**analysis,"candidates":[c]},audit,sample,ffmpeg,1,cancel=cancel)
            kept.extend(r["candidates"]);rejected.extend(r.get("rejected",[]))
            diag["decision"]="accepted" if r["candidates"] else "rejected"
            diag["reasons"]=r.get("rejected",[])
        except (ValueError,RuntimeError,subprocess.SubprocessError,OSError) as exc:
            reject={"start":c["start"],"end":c["end"],"reason":str(exc)[:180]}
            rejected.append(reject);diag["decision"]="analysis error";diag["reasons"]=[reject]
        diag["model_outputs"]=audit.records;diagnostics.append(diag)
    progress(total,total)
    kept.sort(key=lambda c:(-c["editorial_score"],c["start"]))
    return {**analysis,"candidates":kept[:limit],"semantic_review":True,"rejected":rejected,
            "reviewed_count":total,"qualified_count":len(kept),"diagnostics":diagnostics,
            "score_type":"HUD evidence / outcome heuristic; not predicted views"}

def manual(analysis):
    """Manual short clips are not automatic recommendations. Explicit review only."""
    d=float(analysis["duration"])
    if not 5<=d<=SHORT_LIMIT:raise ValueError("Use a selected recording between 5 and 90 seconds.")
    return {"start":0.,"end":d,"score":0,"reason":"Manually selected clip; no automatic recommendation",
            "manual_source":True,"semantic":{"perspective":"unknown","events":[],"caption":"","summary":"Manual clip; AI abstained from effects"}}
