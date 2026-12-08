"""Preview 3 evidence recovery and conservative payoff editing."""
import json, math, subprocess
from pathlib import Path
import quality151, quality152, highlights

BANNER_PROMPT="""Inspect the numbered top-center announcement images. Read only an actually visible personal multi-elimination announcement, not a team score, or a guess from action. Return JSON {"rows":[{"row":0,"count":5,"text":"PENTAKILL","personal":true}]}. Counts must be 2,3,4,5, or null. Use null and personal=false when unreadable or unclear whose achievement it is. Read each image separately, never infer from other rows."""
LABELS={2:("double kill","doublekill"),3:("triple kill","triplekill"),4:("quadra kill","quadrakill"),5:("penta kill","pentakill")}

def read_hud(path,start,end,backend,ffmpeg="ffmpeg",cancel=lambda:False,progress=lambda *_:None,rate=1,frames=None):
    """Retry malformed responses and selectively reread missing strips. Never invent digits."""
    data=list(quality152.hud_frames(path,start,end,ffmpeg,cancel,rate=rate)) if frames is None else list(frames)
    values=[None]*len(data);attempts=[];budget=24
    def read(indices,stage):
        if cancel():raise InterruptedError("Cancelled")
        raw=""
        try:
            group=[data[i] for i in indices]
            raw=backend.infer([group[0][0]],[quality152.sheet(group)],quality152.HUD_PROMPT)
            result=quality152.read_rows(raw,len(group))
            for i,v in zip(indices,result):
                if v is not None:values[i]=list(v)
            attempts.append({"stage":stage,"times":[data[i][0] for i in indices],"raw":str(raw)[:12000],"missing":sum(v is None for v in result)})
            return True
        except (ValueError,TypeError,KeyError,RuntimeError) as exc:
            attempts.append({"stage":stage,"times":[data[i][0] for i in indices],"raw":str(raw)[:12000],"error":str(exc)[:180]})
            return False
    for a in range(0,len(data),quality152.GROUP):
        inds=list(range(a,min(a+quality152.GROUP,len(data))))
        if not read(inds,"initial"):
            for j in range(0,len(inds),2):
                if budget<=0:break
                budget-=1;read(inds[j:j+2],"malformed retry")
        progress(a,len(data))
    # A null may mean no HUD exists. Retry only bounded gaps with real reads on both sides.
    known=[i for i,v in enumerate(values) if v is not None]
    if known:
        for i in range(known[0],known[-1]+1):
            if budget<=0:break
            if values[i] is None:
                budget-=1;read([i],"missing-strip retry")
    return [{"t":t,"kda":v} for (t,_),v in zip(data,values)],attempts

def banner_rows(raw,n):
    x=quality151.obj(raw);rs=x.get("rows",[])
    out={};dupes=set()
    for r in rs:
        if not isinstance(r,dict):continue
        i=r.get("row");k=r.get("count")
        if type(i) is not int or not 0<=i<n:continue
        if i in out:dupes.add(i)
        if type(k) is not int or k not in LABELS or r.get("personal") is not True:continue
        s=str(r.get("text","")).strip().casefold().replace("-"," ").strip("!. ")
        if s in LABELS[k]:out[i]=k
    return {i:k for i,k in out.items() if i not in dupes}

def banner_review(path,start,end,backend,ffmpeg,cancel):
    from PIL import Image,ImageDraw
    import io
    # Native top-center crop before downscaling. The caller only samples near an observed payoff.
    times=[round(start+(end-start)*(i+.5)/6,3) for i in range(6)]
    frames=[]
    for t in times:
        if cancel():raise InterruptedError("Cancelled")
        raw=subprocess.check_output([ffmpeg,"-nostdin","-v","error","-threads","2","-ss",str(t),"-i",str(path),
            "-frames:v","1","-vf","crop=trunc(iw*0.52/2)*2:trunc(ih*0.24/2)*2:trunc(iw*0.24/2)*2:0,scale=720:-2",
            "-f","image2pipe","-vcodec","mjpeg","-threads","1","pipe:1"],timeout=20,**highlights.hidden_process())
        with Image.open(io.BytesIO(raw)) as im:frames.append((t,im.convert("RGB")))
    raw=backend.infer([times[0]],[quality152.sheet(frames)],BANNER_PROMPT)
    r=banner_rows(raw,len(times));counts=[r[i] for i in sorted(r)]
    agreed=counts[0] if len(counts)>=2 and len(set(counts))==1 else None
    return {"count":agreed,"readings":[{"t":times[i],"count":v} for i,v in r.items()],"raw":str(raw)[:12000]}

def stable_states(readings,rate=1):
    out=[];run=[]
    def flush():
        if len(run)>=2:out.append({"first":run[0]["t"],"last":run[-1]["t"],"kda":run[0]["kda"]})
    for r in readings:
        t=r["t"];v=r.get("kda")
        if not v or (run and (v!=run[-1]["kda"] or t-run[-1]["t"]>1.6/rate)):
            flush();run=[]
        if v:run.append(r)
    flush();return out

def recover(readings,base,banner):
    """Bridge a short gap only if a distinct visible announcement corroborates the exact total.
    Never turn endpoint deltas alone into a verified consecutive streak."""
    if not base or not banner or not banner.get("count"):return base
    states=stable_states(readings);n=banner["count"]
    for end in range(len(states)-1,-1,-1):
        seq=states[max(0,end-n):end+1]
        if len(seq)!=n+1 or seq[-1]["first"]!=base["states"][-1]["first"]:continue
        gaps=[];ok=True
        for a,b in zip(seq,seq[1:]):
            k,d,s=a["kda"];kk,dd,ss=b["kda"];gap=b["first"]-a["last"]
            if not (kk==k+1 and dd==d and ss>=s and 0<gap<=8):ok=False;break
            if gap>5:gaps.append([a["last"],b["first"]])
            for r in readings:
                if a["last"]<r["t"]<b["first"] and r.get("kda") and (r["kda"][1]!=d or not k<=r["kda"][0]<=kk):ok=False
        if ok and n>base["kills"] and gaps:
            return dict(base,kills=n,start=seq[0]["last"],payoff=seq[-1]["first"],states=seq,
                        recovered_gaps=gaps,method="repeated HUD readings plus matching announcement; model evidence, review required")
    return base

def exact_payoff(readings,last,before):
    """Only refine within a dense interval where old and new stable states both appear."""
    states=stable_states(readings,4)
    for a,b in zip(states,states[1:]):
        if a["kda"]==before and b["kda"]==last and 0<b["first"]-a["last"]<=.75:
            return {"time":b["first"],"interval":[a["last"],b["first"]],"resolution":"4 Hz HUD samples"}
    return None

def rank(analysis,backend,sample,ffmpeg="ffmpeg",limit=10,progress=lambda *_:None,cancel=lambda:False):
    kept=[];rejected=[];diagnostics=[];candidates=quality152.windows(analysis)
    for i,c in enumerate(candidates):
        if cancel():raise InterruptedError("Cancelled")
        progress(i,len(candidates));diag={"start":c["start"],"end":c["end"]}
        reads=[];attempts=[];e=None
        try:
            reads,attempts=read_hud(analysis["source"],c["start"],c["end"],backend,ffmpeg,cancel)
            e=quality152.streak(reads)
        except (ValueError,RuntimeError,OSError,subprocess.SubprocessError) as exc:
            diag["hud_error"]=str(exc)[:180]
        diag.update(hud_readings=reads,hud_attempts=attempts)
        if e:
            banner=None
            try:
                banner=banner_review(analysis["source"],max(c["start"],e["payoff"]-.5),min(c["end"],e["payoff"]+3.5),backend,ffmpeg,cancel)
                e=recover(reads,e,banner)
            except (ValueError,RuntimeError,OSError,TypeError,KeyError,subprocess.SubprocessError) as exc:diag["banner_error"]=str(exc)[:180]
            diag["banner"]=banner
            try:
                a=max(c["start"],e["payoff"]-1.5);b=min(c["end"],e["payoff"]+1.5)
                dense,log=read_hud(analysis["source"],a,b,backend,ffmpeg,cancel,rate=4)
                diag["payoff_readings"]=dense;diag["payoff_attempts"]=log
                precise=exact_payoff(dense,e["states"][-1]["kda"],e["states"][-2]["kda"])
                if precise:e["timing"]=precise;e["payoff"]=precise["time"]
            except (ValueError,RuntimeError,OSError,subprocess.SubprocessError) as exc:diag["payoff_error"]=str(exc)[:180]
            # Do not advertise a personal multikill name unless a matching banner was read.
            if banner and banner.get("count")==e["kills"]:e["banner_count"]=banner["count"]
            row=quality152.from_streak(c,e,analysis)
            if row:
                kept.append(row);diag["decision"]="HUD streak candidate";diag["hud_streak"]=e;diagnostics.append(diag);continue
        audit=quality152.Audit(backend)
        try:
            r=quality151.rank({**analysis,"candidates":[c]},audit,sample,ffmpeg,1,cancel=cancel)
            kept.extend(r["candidates"]);rejected.extend(r.get("rejected",[]));diag["decision"]="accepted" if r["candidates"] else "rejected";diag["reasons"]=r.get("rejected",[])
        except (ValueError,RuntimeError,OSError,subprocess.SubprocessError) as exc:
            r={"start":c["start"],"end":c["end"],"reason":str(exc)[:180]};rejected.append(r);diag["decision"]="analysis error";diag["reasons"]=[r]
        diag["model_outputs"]=audit.records;diagnostics.append(diag)
    progress(len(candidates),len(candidates));kept.sort(key=lambda c:(-c["editorial_score"],c["start"]))
    return {**analysis,"candidates":kept[:limit],"semantic_review":True,"rejected":rejected,"diagnostics":diagnostics,
            "reviewed_count":len(candidates),"qualified_count":len(kept),"score_type":"HUD evidence / outcome heuristic; not predicted views"}

def edit_plan(candidate,start,end,style):
    """Selective original effects. No generic chaos, no fabricated reaction."""
    if style=="clean":return {"captions":[],"sounds":[]}
    duration=end-start;ev=candidate.get("hud_evidence");caps=[];sounds=[]
    if ev:
        t=max(0,min(duration-.1,ev["payoff"]-start));k=ev["kills"]
        if style in ("brainrot","funny","competitive") and k>=2:
            text={2:"DOUBLE KILL",3:"TRIPLE KILL",4:"QUADRA KILL",5:"PENTAKILL"}.get(k) if ev.get("banner_count")==k else None
            # A factual count without a banner, not an asserted game multikill label.
            caps.append((t,min(duration,t+2),text or f"{k} IN A ROW"))
            if t>=5 and k>=3:
                prior=max(0,ev["states"][-2]["first"]-start)
                a=max(prior,t-4)
                if t-2.5-a>=.5:caps.insert(0,(a,t-2.5,"ONE MORE..." if k==5 else "THE STREAK IS ON"))
        reliable=bool(ev.get("timing")) or ev["states"][-1]["first"]-ev["states"][-2]["last"]<=1.5
        if reliable and k>=3 and t>=1.55 and style in ("brainrot","funny","cinematic"):
            sounds.append((round(t-1.5,3),"Creator tension rise",24))
        if reliable and k>=2 and duration-t>=.6:
            sounds.append((round(t,3),"Creator payoff impact" if style!="competitive" else "Creator victory sting",38))
    else:
        events=quality151.sound_events(candidate)
        mapping={"fail":"Creator comedy drop","awkward":"Creator record stop","surprise":"Creator deep boom"}
        for e in events[:1]:
            t=e["t"]-start
            if 0<=t<duration and style in ("brainrot","funny") and e["kind"] in mapping:
                sounds.append((round(t,3),mapping[e["kind"]],42))
        sem=candidate.get("semantic",{})
        if sounds and sem.get("caption"):
            t=sounds[0][0];caps.append((t,min(duration,t+2),sem["caption"][:55]))
    return {"captions":caps,"sounds":sounds}
