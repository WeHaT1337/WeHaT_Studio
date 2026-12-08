"""Event-driven short-form director. Brainrot is a distinct style, not cinematic.
All effects derive from bounded gameplay evidence, with original/CC0 assets.
Model output can select recipes, never arbitrary paths, code or timing.
"""
from __future__ import annotations
import json, math, copy
from pathlib import Path
import quality151, quality153, tracker132, framing_beta64
ROOT=Path(__file__).resolve().parent
CATALOG={
    "taunt":("cat_point","Brainrot laugh",.95,42),
    "laugh":("cat_laugh","Brainrot giggle",.85,38),
    "shock":("cat_shock","Creator record stop",.75,35),
    "self_roast":("cat_sad","Creator comedy drop",1.10,44),
    "relief":("cat_laugh","Comedy rimshot",.80,32),
    "none":(None,None,0,0)}
ALLOWED={
    "kill":("taunt","laugh","shock","none"),
    "win":("taunt","laugh","shock","none"),
    "fail":("self_roast","shock","none"),
    "death":("self_roast","shock","none"),
    "surprise":("shock","laugh","none"),
    "escape":("relief","shock","none")}
HOOKS={
    "streak":("THEY KEPT COMING","ONE BY ONE","WAIT FOR IT"),
    "fail":("THE PLAN WAS PERFECT","THAT WAS NOT THE PLAN","IT WAS GOING SO WELL"),
    "surprise":("WAIT WHAT","THAT WAS NOT THE PLAN"),
    "escape":("HOW DID THAT WORK","WAY TOO CLOSE"),
    "win":("WAIT FOR IT","THAT ACTUALLY WORKED")}
DIRECTOR="""You are editing a funny short-form gameplay meme video, not a sports montage.
You have verified event IDs, event categories, time ranges, and gameplay frames.
Choose a brief reaction to each event using the supplied allowed recipe list.
Use playful taunting for enemy eliminations, self-deprecating humor for the
player's own failure, shock for genuinely unexpected events. Do not invent
a kill, death, character identity, dialogue or event. Never use a victory
reaction on a player failure. Leave uncertain events alone. Select a hook
from the supplied list, or null if none fits. Do not create a second game
announcement, do not request external assets. Return JSON ONLY:
{"hook":null,"reactions":[{"id":0,"recipe":"taunt"}]}.
Keep reactions short, vary the gag, escalate the final confirmed payoff.
"""
def hud_events(candidate):
    if candidate.get('verified_counter_events'):return copy.deepcopy(candidate['verified_counter_events'])
    e=candidate.get("hud_evidence",{});states=e.get("states",[])
    events=[]
    for i,(before,after) in enumerate(zip(states,states[1:])):
        a,b=before.get("kda"),after.get("kda")
        if not (isinstance(a,list) and isinstance(b,list) and len(a)==len(b)==3
                and b[0]==a[0]+1 and b[1]==a[1] and b[2]>=a[2]):continue
        lo,hi=float(before["last"]),float(after["first"])
        if not (0<hi-lo<=8):continue
        if i==len(states)-2:
            timing=e.get("timing",{})
            if timing.get("interval") and len(timing["interval"])==2:
                x,y=map(float,timing["interval"])
                if lo-.75<=x<y<=hi+.75 and y-x<=.75:lo,hi=x,y
        events.append({"kind":"kill","t":hi,"interval":[lo,hi],"ordinal":i+1,
            "evidence":"repeated personal counter increase","precise":hi-lo<=1.5})
    return events
def verified_events(candidate):
    ev=hud_events(candidate)
    if ev:return ev
    if candidate.get("verified_events"):return copy.deepcopy(candidate["verified_events"])
    r=candidate.get("verified_outcome",{})
    kind={"failure":"fail","death":"death","funny_mistake":"fail","unexpected":"surprise",
        "escape":"escape","elimination":"kill","outplay":"win"}.get(r.get("outcome"))
    try:
        if not kind or float(r["confidence"])<.88:return []
        t=float(r["payoff"])
        if not float(candidate["start"])<=t<=float(candidate["end"]):return []
        return [{"kind":kind,"t":t,"interval":[max(float(candidate["start"]),t-.5),t],
                 "precise":True,"evidence":"two-pass visual outcome agreement",
                 "observation":str(r.get("observation",""))[:160]}]
    except (ValueError,TypeError,KeyError):return []
def refine_events(candidate,source,backend,ffmpeg,cancel):
    events=verified_events(candidate);log=[]
    states=candidate.get("hud_evidence",{}).get("states",[])
    for ev in events:
        if not (ev.get("ordinal",0)>0 and states or ev.get("counter_before")) or (ev["precise"] and ev["interval"][1]-ev["interval"][0]<=.5):continue
        if cancel():raise InterruptedError("Cancelled")
        i=ev.get("ordinal",1);lo,hi=ev["interval"]
        a=max(candidate["start"],lo-.65);b=min(candidate["end"],hi+.65)
        try:
            reads,attempts=quality153.read_hud(source,a,b,backend,ffmpeg,cancel,rate=4)
            before=ev.get("counter_before") or states[i-1]["kda"];after=ev.get("counter_after") or states[i]["kda"]
            exact=quality153.exact_payoff(reads,after,before)
            log.append({"id":i,"readings":reads,"attempts":attempts,"refined":exact})
            if exact:
                ev["t"]=exact["time"];ev["interval"]=exact["interval"];ev["precise"]=True
        except (ValueError,RuntimeError,OSError) as exc:log.append({"id":i,"error":str(exc)[:180]})
    return events,log
def category(events):
    if len(events)>=2 and all(e["kind"]=="kill" for e in events):return "streak"
    kinds={e["kind"] for e in events}
    return "fail" if kinds&{"fail","death"} else "surprise" if "surprise" in kinds else "escape" if "escape" in kinds else "win"
def defaults(events):
    cat=category(events);reactions={}
    for i,e in enumerate(events):
        if not e["precise"]:continue
        k=e["kind"]
        if k=="kill":r=("taunt","laugh","shock","taunt","taunt")[i%5]
        elif k in ("fail","death"):r="self_roast"
        elif k=="escape":r="relief"
        else:r="shock" if k=="surprise" else "laugh"
        reactions[i]=r
    return {"hook":HOOKS[cat][0],"reactions":reactions,"method":"event-matched fallback"}
def parse_director(raw,events):
    x=quality151.obj(raw);cat=category(events);h=x.get("hook")
    if h is not None and h not in HOOKS[cat]:raise ValueError("Unsupported hook")
    reactions={};seen=set()
    rows=x.get("reactions")
    if not isinstance(rows,list) or len(rows)>len(events):raise ValueError("Invalid reaction rows")
    for r in rows:
        i=r.get("id");recipe=r.get("recipe")
        if type(i) is not int or not 0<=i<len(events) or i in seen:raise ValueError("Invalid event ID")
        seen.add(i)
        if recipe not in ALLOWED[events[i]["kind"]]:raise ValueError("Recipe contradicts outcome")
        if events[i]["precise"] and recipe!="none":reactions[i]=recipe
    return {"hook":h,"reactions":reactions,"method":"local vision director"}
def direct(candidate,analysis,backend,sample,ffmpeg,cancel):
    events,refinements=refine_events(candidate,analysis["source"],backend,ffmpeg,cancel)
    if not events:return
    plan=defaults(events);raw=None;error=None
    try:
        # A compact chronological sample, independent from the counter crops.
        times,frames=sample(analysis["source"],candidate["start"],candidate["end"],ffmpeg,count=12,cancel=cancel)
        evidence=[{"id":i,**e,"allowed":ALLOWED[e["kind"]]} for i,e in enumerate(events)]
        prompt=DIRECTOR+"\nEvidence: "+json.dumps(evidence)+"\nAllowed hooks: "+json.dumps(HOOKS[category(events)])
        raw=backend.infer(times,frames,prompt)
        plan=parse_director(raw,events)
    except (ValueError,RuntimeError,TypeError,KeyError,OSError) as exc:error=str(exc)[:180]
    candidate["director"]={"events":events,"plan":plan,"refinements":refinements,
                           "raw":str(raw)[:12000] if raw else None,"error":error}
def rank(analysis,backend,sample,ffmpeg="ffmpeg",limit=10,progress=lambda *_:None,cancel=lambda:False):
    import context156
    out=context156.review(analysis,backend,sample,ffmpeg,limit,progress,cancel)
    if analysis["profile"] in ("brainrot","funny"):
        candidates=list(out["candidates"])
        manual=out.get("manual_context")
        # A manually selected full clip should retain the same event-aware
        # creative plan where possible, not lose it when loaded into Studio.
        for i,c in enumerate(candidates):
            progress(i,len(candidates)+(1 if manual else 0))
            direct(c,analysis,backend,sample,ffmpeg,cancel)
        if manual:
            matching=next((c for c in candidates if c.get("hud_evidence") and c.get("hud_evidence")==manual.get("hud_evidence")),None)
            if matching and matching.get("director"):manual["director"]=copy.deepcopy(matching["director"])
            elif verified_events(manual):direct(manual,analysis,backend,sample,ffmpeg,cancel)
        progress(len(candidates)+(1 if manual else 0),len(candidates)+(1 if manual else 0))
    return out
def sticker(kind,side,t,end,size):
    return {"kind":"Media overlay","path":str(ROOT/"assets"/f"br_{kind}_{side}.png"),
            "start":round(t,3),"end":round(end,3),"x":.19 if side=="l" else .70,
            "y":.66,"size":size}
def choose_music(events):
    cat=category(events)
    return ROOT/"sounds"/("br_mischief.wav" if cat in ("fail","surprise") else "br_bounce.wav")
def make_plan(candidate,start,end,profile):
    duration=end-start
    ev=candidate.get("director",{}).get("events") or verified_events(candidate)
    if not ev:return None
    d=candidate.get("director",{}).get("plan") or defaults(ev)
    reactions=d.get("reactions",{});rows=[];sounds=[];captions=[];audit=[];last=-10
    # Hook promises a gag without announcing the outcome.
    first=min((float(e["t"])-start for e in ev if e["precise"]),default=2.)
    hook_end=min(1.65,duration,first-.15)
    if d.get("hook") in HOOKS[category(ev)] and hook_end>=.65:
        captions.append((.12,hook_end,d["hook"]))
    for i,e in enumerate(ev):
        recipe=reactions.get(str(i),reactions.get(i))
        if not e.get("precise") or recipe not in ALLOWED.get(e["kind"],()) or recipe=="none":
            audit.append({"event":i,"action":"abstain","reason":"uncertain timing or director omitted"});continue
        t=float(e["t"])-start+.08
        if not .2<=t<duration-.35 or t-last<1.6:continue
        name,sound,length,vol=CATALOG[recipe];stop=min(duration,t+length)
        if stop-t<.25:continue
        side="l" if i%2==0 else "r";size=.32 if profile=="brainrot" else .24
        final=i==len(ev)-1
        rows.append(sticker(name,side,t,stop,size+(0.04 if final else 0)))
        if profile=="brainrot" and final and len(ev)>=3 and recipe in ("taunt","laugh"):
            # One recurring visual gag escalates at the final kill, not another
            # textual announcement. Separate placement checked after tracking.
            rows.append(sticker("cat_laugh","r" if side=="l" else "l",t+.16,min(duration,stop+.20),.24))
        if sound and len(sounds)<8:sounds.append((round(t,3),sound,vol))
        if e["kind"] in ("fail","death"):
            captions.append((max(0,t+.12),min(duration,t+1.15),"WELL..."))
        elif profile=="brainrot" and e["kind"]=="kill" and i==1 and not final:
            captions.append((t,min(duration,t+.85),"ANOTHER ONE"))
        last=t;audit.append({"event":i,"recipe":recipe,"source_time":e["t"],"output_time":t})
    if not rows and not ev:return None
    # The legacy game announcement is never redrawn in this style. Keep native
    # announcements inside gameplay, not separate duplicate captions/overlays.
    return {"visuals":rows[:12],"sounds":sounds,"captions":captions,"music":str(choose_music(ev)),
            "music_volume":22 if profile=="brainrot" else 15,"audit":audit,
            "method":d.get("method","event-matched fallback")}
def apply(cfg,candidate,start,end,profile):
    cfg.update(visual_effects="[]",extra_sounds="[]",captions="",music="",word_caption_data="[]")
    plan=make_plan(candidate,start,end,profile)
    if not plan:
        # No verified event: don't create random sound effects or a false hook.
        return cfg
    cfg.update(visual_effects=json.dumps(plan["visuals"]),extra_sounds=json.dumps(plan["sounds"]),
               captions="\n".join(f"{a:.3f} | {b:.3f} | {t}" for a,b,t in plan["captions"] if b-a>=.08),
               music=plan["music"],music_volume=str(min(plan["music_volume"],10) if candidate.get("speech") else plan["music_volume"]),game_volume="86",audio_fade="0.12",audio_normalize="On",
               caption_position="Top",caption_size="70" if profile=="brainrot" else "64",
               caption_color="White",caption_animation="Pop")
    candidate["edit_review"]=plan
    return cfg
def is_sticker(r):
    return r.get("kind")=="Media overlay" and Path(r.get("path","")).name.startswith("br_cat_")
def projected(result,t,box):
    w,h=result["analysis_resolution"]
    x,y=tracker132.position(result["points"],t);z=framing_beta64.value(result["zoom_curve"],t)
    cl,ct,cw,ch=framing_beta64.geometry(w,h,x,y,z);l,top,bw,bh=box
    return ((l-cl)/cw,(top-ct)/ch,(l+bw-cl)/cw,(top+bh-ct)/ch)
def intersects(a,b,margin=.025):
    return not(a[2]<b[0]-margin or a[0]>b[2]+margin or a[3]<b[1]-margin or a[1]>b[3]+margin)
def place(cfg,result):
    """Place every reaction independently, away from player, enemy and native HUD.
    Avoid the upper announcement band and bottom platform controls. No title duplicates.
    """
    result=dict(result)
    result.setdefault("camera_review",{})
    if not result.get("zoom_curve"):result["zoom_curve"]=[[p[0],result.get("zoom",1.)] for p in result["points"]]
    raw=json.loads(cfg.get("visual_effects","[]"));out=[];skipped=0
    for r in raw:
        if not is_sticker(r):out.append(r);continue
        a,b=r["start"],r["end"];targets=[]
        for i,box in enumerate(result["boxes"]):
            t=i/result["sample_rate"]
            if a-.15<=t<=b+.15:targets.append(projected(result,t,box))
        if result.get("first_person_metrics"):targets.append((.30,.26,.70,.70))
        for t,box in result.get("enemy_cues",[]):
            if a-.15<=t<=b+.15:targets.append(projected(result,t,box))
        found=None
        for size in (r["size"],r["size"]*.85,r["size"]*.72):
            # Asset is square. The actual scaled image is width-limited.
            hh=size*1080/1920
            for x,y in [(r["x"],.69),(r["x"],.60),(.22,.72),(.68,.72),(.22,.54),(.68,.54),(.46,.73)]:
                rect=(x-size/2,y-hh/2,x+size/2,y+hh/2)
                if rect[0]<.025 or rect[2]>.85 or rect[1]<.29 or rect[3]>.81:continue
                if any(intersects(rect,p,.045) for p in targets):continue
                occupied=[]
                for prev in out:
                    if is_sticker(prev) and prev["start"]<b and prev["end"]>a:
                        s=prev["size"];hh2=s*1080/1920
                        occupied.append((prev["x"]-s/2,prev["y"]-hh2/2,prev["x"]+s/2,prev["y"]+hh2/2))
                if any(intersects(rect,p,.01) for p in occupied):continue
                found=dict(r,x=x,y=y,size=round(size,4))
                # Point into the screen, not towards the platform UI.
                stem=Path(r["path"]).stem.rsplit("_",1)[0]
                found["path"]=str(ROOT/"assets"/(stem+("_l.png" if x<.5 else "_r.png")))
                break
            if found:break
        if found:out.append(found)
        else:skipped+=1
    c=dict(cfg,visual_effects=json.dumps(out))
    result=dict(result,camera_review={**result["camera_review"],"reaction_stickers":sum(is_sticker(x) for x in out),
                                       "reaction_stickers_skipped":skipped})
    return c,result
def remove_unreviewed_title(cfg):
    """Native announcement is often already in the crop. Until actual visibility
    can be verified, do not automatically duplicate its text in any style."""
    rows=json.loads(cfg.get("visual_effects","[]"))
    cfg["visual_effects"]=json.dumps([r for r in rows if r.get("kind")!="Payoff title"])
    # Generic streak captions are also redundant with a recognized banner.
    if cfg.get("captions"):
        cfg["captions"]="\n".join(l for l in cfg["captions"].splitlines() if not l.rsplit("|",1)[-1].strip() in ("DOUBLE KILL","TRIPLE KILL","QUADRA KILL","PENTAKILL"))
    return cfg
