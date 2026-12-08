"""Short gameplay context: distinct event review, counter recovery, camera seeds.
Inference remains local; all output is validated. No training or remote API.
"""
import json, math, subprocess, io
import quality151, quality152, quality153, semantic150, highlights
PERSPECTIVE_PROMPT="""Classify camera perspective in the sampled gameplay frames.
Third-person means a player-controlled avatar seen behind or from side, e.g.
an avatar running/jumping through a 3D world. First-person means looking
through the player's eyes, often a centered crosshair. Top-down means
looking down on characters from above. Ignore menus, other players and HUD.
Return JSON only {"perspective":"third-person|first-person|top-down|unknown","confidence":0.0}.
Use unknown if not clear."""
SEED_VERIFY="""Locate the actual player-controlled avatar, not the enemy, HUD,
particles or a random character. Return a tight body box in normalized 0–1000
coordinates. If the camera relationship does not establish identity, abstain.
Return only {"confidence":0.0,"box":[left,top,right,bottom]}."""
def perspective(raw):
    x=quality151.obj(raw);p=x.get("perspective");c=x.get("confidence")
    return p if p in ("third-person","first-person","top-down") and type(c) in (float,int) and math.isfinite(c) and .85<=c<=1 else "unknown"
def overlap(a,b):
    if not a or not b:return 0.
    z=max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]))
    return z/max(1e-9,(a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-z)
def seed(source,t,backend,ffmpeg):
    from PIL import Image
    raw=subprocess.check_output([ffmpeg,"-nostdin","-v","error","-threads","2","-ss",str(t),"-i",source,
        "-frames:v","1","-vf","scale=960:540:force_original_aspect_ratio=decrease","-f","image2pipe","-vcodec","mjpeg","-threads","1","pipe:1"],timeout=25,**highlights.hidden_process())
    with Image.open(io.BytesIO(raw)) as im:
        im=im.convert("RGB")
        first=backend.infer([t],[im],semantic150.SEED_PROMPT)
        second=backend.infer([t],[im],SEED_VERIFY)
    a=semantic150.parse_seed(first);b=semantic150.parse_seed(second)
    if overlap(a,b)<.55:return None,{"first":str(first)[:2000],"second":str(second)[:2000],"reason":"seed proposals disagree"}
    # A small pad gives the existing SAM mask a little context.
    box=[min(a[0],b[0]),min(a[1],b[1]),max(a[2],b[2]),max(a[3],b[3])]
    return {"time":t,"box":box,"source":"two local model proposals; SAM validation still required"},{"first":str(first)[:2000],"second":str(second)[:2000],"iou":overlap(a,b)}
def seed_candidates(analysis,backend,ffmpeg="ffmpeg",progress=lambda *_:None,cancel=lambda:False):
    rows=list(analysis["candidates"])
    manual=analysis.get("manual_context")
    if manual:rows.append(manual)
    for i,c in enumerate(rows):
        if cancel():raise InterruptedError("Cancelled")
        if c.get("semantic",{}).get("perspective") not in ("third-person","top-down"):continue
        progress(i+1,len(rows))
        try:
            import camera154
            t=float(camera154.trimmed(c,float(analysis["duration"]))["start"])
            s,audit=seed(analysis["source"],t,backend,ffmpeg);c["seed_audit"]=audit
            if s:c["subject_seed"]=s
        except (ValueError,TypeError,KeyError,AttributeError,RuntimeError,OSError,subprocess.SubprocessError) as exc:c["seed_error"]=str(exc)[:180]
    return analysis

def counter_events(reads):
    """Short replay only. A repeated personal counter change is a factual event;
    a single unstable reading, reset or simultaneous kill/death is not."""
    states=quality153.stable_states(reads);out=[]
    for a,b in zip(states,states[1:]):
        x,y=a["kda"],b["kda"];lo,hi=a["last"],b["first"]
        if not 0<hi-lo<=5 or y[2]<x[2]:continue
        k,d=y[0]-x[0],y[1]-x[1]
        kind="kill" if (k,d)==(1,0) else "death" if (k,d)==(0,1) else None
        if not kind:continue
        # Reject any contradictory repeated counter in the gap.
        if any(r.get("kda") and r["t"]>lo and r["t"]<hi and
               (r["kda"][0]<x[0] or r["kda"][0]>y[0] or r["kda"][1]<x[1] or r["kda"][1]>y[1]) for r in reads):continue
        out.append({"kind":kind,"t":hi,"interval":[lo,hi],"precise":hi-lo<=1.5,
                    "counter_before":x,"counter_after":y,"evidence":"repeated personal counter change"})
    return out

def generic_windows(duration,score):
    if duration<=14:return [dict(start=0.,end=duration,score=score)]
    # Whole-context pass + up to four overlapping local windows. This catches
    # funny failures and secondary outcomes that a single broad pass misses.
    length=min(20.,max(12.,duration/3+3));n=min(4,max(2,math.ceil(duration/length)))
    starts=[(duration-length)*i/(n-1) for i in range(n)]
    return [dict(start=0.,end=duration,score=score)]+[dict(start=round(t,3),end=round(t+length,3),score=score) for t in starts]
def event_from(row):
    r=row.get("verified_outcome",{})
    kind={"death":"death","failure":"fail","funny_mistake":"fail","unexpected":"surprise","escape":"escape","elimination":"kill","outplay":"win"}.get(r.get("outcome"))
    if not kind:return None
    t=float(r["payoff"])
    return {"kind":kind,"t":t,"interval":[max(float(row["start"]),t-.45),t],
            "precise":True,"evidence":"two-pass visual outcome agreement",
            "observation":str(r.get("observation",""))[:160],"setup":float(r["setup"]),
            "confidence":min(float(r["confidence"]),float(r["first_pass"]["confidence"]))}
def merge_events(rows):
    # Higher confidence wins duplicate timing. Contradictions abstain rather than
    # attach a victory sound to a fail. Distinct outcomes can coexist in one clip.
    accepted=[];conflicts=[]
    for row in sorted(rows,key=lambda r:-r.get("editorial_score",0)):
        e=event_from(row)
        if not e:continue
        near=[v for v in accepted if abs(v["t"]-e["t"])<1.6]
        if near:
            if any(v["kind"]!=e["kind"] for v in near):
                conflicts.append(e["t"]);accepted=[v for v in accepted if abs(v["t"]-e["t"])>=1.6]
            continue
        if any(abs(t-e["t"])<1.6 for t in conflicts):continue
        accepted.append(e)
    return sorted(accepted,key=lambda e:e["t"]),conflicts
def group(events):
    groups=[]
    for e in events:
        if not groups or e["t"]-groups[-1][-1]["t"]>9 or e["t"]-groups[-1][0]["t"]>48:groups.append([e])
        else:groups[-1].append(e)
    return groups
def candidate_for(events,duration,perspective,score,method):
    a=max(0,min(e.get("setup",e["interval"][0]-3.5)-1.2 for e in events))
    b=min(duration,events[-1]["t"]+2.7)
    if b-a<5:a=max(0,b-5)
    if b-a<5:return None
    return {"start":round(a,3),"end":round(b,3),"score":score,
            "editorial_score":min(95,72+4*len(events)),
            "reason":method,"verified_events":events,
            "semantic":{"perspective":perspective,"confidence":0.,"summary":f"{len(events)} supported gameplay outcomes: "+", ".join(e["kind"] for e in events),"events":[],"caption":"","scores":{}}}
def generic(analysis,p,backend,sample,ffmpeg,limit,progress,cancel):
    d=float(analysis["duration"]);score=max([c["score"] for c in analysis["candidates"]] or [0])
    rows=[];rejected=[];records=[]
    windows=generic_windows(d,score)
    for i,w in enumerate(windows):
        if cancel():raise InterruptedError("Cancelled")
        progress(i,len(windows));audit=quality152.Audit(backend)
        r=quality151.rank({**analysis,"candidates":[w]},audit,sample,ffmpeg,1,cancel=cancel)
        rows.extend(r["candidates"]);rejected.extend(r.get("rejected",[]))
        records.append({"start":w["start"],"end":w["end"],"model_outputs":audit.records,"decision":"accepted" if r["candidates"] else "rejected","reasons":r.get("rejected",[])})
    events,conflicts=merge_events(rows)
    if p=="unknown":
        known=[r.get("semantic",{}).get("perspective") for r in rows if r.get("semantic",{}).get("perspective") in ("top-down","third-person","first-person")]
        if known and len(set(known))==1:p=known[0]
    candidates=[c for g in group(events) if (c:=candidate_for(g,d,p,score,"Multiple local outcome reviews"))]
    candidates.sort(key=lambda c:(-c["editorial_score"],c["start"]))
    manual={"start":0.,"end":d,"score":score,"manual_source":True,"keep_full_replay":True,
            "verified_events":events,"semantic":{"perspective":p,"summary":"User-selected full replay; only supported outcomes edited","events":[],"caption":""}}
    return {**analysis,"candidates":candidates[:limit],"semantic_review":True,"reviewed_count":len(windows),"qualified_count":len(candidates),
            "rejected":rejected,"diagnostics":records,"event_conflicts":conflicts,"manual_context":manual,"score_type":"outcome evidence heuristic"}
def review(analysis,backend,sample,ffmpeg,limit,progress,cancel):
    d=float(analysis["duration"]);short=5<=d<=quality152.SHORT_LIMIT;p="unknown";persp_raw=None
    if short and analysis["profile"] in ("brainrot","funny"):
        try:
            ts,frames=sample(analysis["source"],0,d,ffmpeg,count=4,cancel=cancel)
            persp_raw=backend.infer(ts,frames,PERSPECTIVE_PROMPT);p=perspective(persp_raw)
        except (ValueError,TypeError,KeyError,RuntimeError,OSError) as exc:persp_raw=str(exc)
    if p in ("third-person","first-person"):
        out=generic(analysis,p,backend,sample,ffmpeg,limit,progress,cancel)
    else:
        out=quality153.rank(analysis,backend,sample,ffmpeg,limit,progress,cancel)
        if short and not out["candidates"]:
            reads=next((x.get("hud_readings",[]) for x in out.get("diagnostics",[]) if x.get("hud_readings")),[])
            events=counter_events(reads)
            if events:
                score=max([c["score"] for c in analysis["candidates"]] or [0])
                candidates=[]
                for g in group(events):
                    c=candidate_for(g,d,"top-down",score,"Personal counter evidence in selected replay")
                    if c:
                        c["verified_counter_events"]=c.pop("verified_events");candidates.append(c)
                if candidates:
                    candidates.sort(key=lambda c:(-c["editorial_score"],c["start"]))
                    out.update(candidates=candidates[:limit],qualified_count=len(candidates),
                               counter_recovery="short replay counter evidence; not an outplay judgment")
            elif p=="unknown" and not any(r.get("kda") for r in reads) and analysis["profile"] in ("brainrot","funny"):
                # No stable HUD and no clear perspective: retry local outcome windows.
                out=generic(analysis,p,backend,sample,ffmpeg,limit,progress,cancel)
        if short and "manual_context" not in out:
            manual={"start":0.,"end":d,"score":0,"manual_source":True,"keep_full_replay":True,
                    "semantic":{"perspective":p,"summary":"User-selected replay; unverified moments left untouched","events":[],"caption":""}}
            if out["candidates"]:
                best=out["candidates"][0]
                manual={**best,"start":0.,"end":d,"manual_source":True,"keep_full_replay":True}
            out["manual_context"]=manual
    out["perspective_review"]={"perspective":p,"raw":str(persp_raw)[:2000] if persp_raw else None}
    return out
