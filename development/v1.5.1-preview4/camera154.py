"""Preview 4: evidence-gated short editing and automatic camera.
The self-bar path is a heuristic, not a trained identity recognizer.
Never render an unapproved automatic blurred fallback.
"""
import math,statistics,json,subprocess
import highlights,tracking140,tracker132,framing_beta64,combat_beta65,league_beta6

RATE=5
def trimmed(candidate,source_duration):
    """Preserve first-kill setup and complete streak; explicit full replay stays full."""
    c=dict(candidate);ev=c.get("hud_evidence")
    if not ev or c.get("keep_full_replay"):return c
    states=ev.get("states",[])
    if len(states)<3:return c
    a,b=float(c["start"]),float(c["end"])
    first=float(states[0]["last"]);payoff=float(ev["payoff"])
    if not a<=first<=payoff<=b:return c
    left=max(a,first-5.5);right=min(b,payoff+3.5,source_duration)
    if right-left<5:return c
    c.update(start=round(left,3),end=round(right,3),original_interval=[a,b],
             pacing={"policy":"retain continuous setup and complete streak","removed_head":round(left-a,3),"removed_tail":round(b-right,3)})
    return c

def observations(path,start,end,w,h,cancel,progress,ffmpeg):
    cv,np=tracking140.libraries();cv.setNumThreads(2)
    cmd=[ffmpeg,"-v","error","-nostdin","-threads","3","-filter_threads","2","-ss",str(start),"-i",str(path),"-t",str(end-start),
         "-an","-sn","-vf",f"fps={RATE},scale={w}:{h}:flags=area","-pix_fmt","rgb24","-threads","1","-f","rawvideo","pipe:1"]
    rows=[];enemies=[]
    for i,raw in enumerate(highlights.blocks(cmd,w*h*3,cancel.is_set)):
        if len(raw)!=w*h*3:break
        im=np.frombuffer(raw,np.uint8).reshape(h,w,3)
        rows.append(league_beta6.bars(im))
        enemies.append(combat_beta65.enemy_bars(im))
        if i%5==0:progress(min(92,100*i/(RATE*(end-start))))
    if abs(len(rows)-math.ceil((end-start)*RATE))>2:raise ValueError("Incomplete camera decode")
    return rows,enemies

def body(bar,w,h):
    x,y,bw,bh=bar
    # Estimated body bounds relative to the personal health/resource bar;
    # not a SAM segmentation mask.
    width=max(bw*1.35,h*.085);height=max(bw*1.18,h*.085)
    cx=x+bw/2;top=y+bh
    left=max(0,min(w-width,cx-width/2));top=max(0,min(h-height,top))
    return (left,top,width,height)

def choose(rows,w,h):
    """Require a dominant, repeated, self-specific bar shape.
    Reject ambiguous samples and isolated spatial jumps; only interpolate camera
    through short bounded holes, never fabricate a detection or switch identity."""
    strong=[b[2] for r in rows if len(r)==1 for score,b in r if score>=.86 and h*.045<=b[2]<=h*.16]
    if len(strong)<max(5,len(rows)*.65):raise ValueError("No dominant personal health-bar evidence")
    width=statistics.median(strong);raw=[]
    for row in rows:
        possible=[(s,b) for s,b in row if s>=.84 and .80*width<=b[2]<=1.15*width]
        raw.append(possible[0][1] if len(possible)==1 else None)
    def center(b):return (b[0]+b[2]/2,b[1]+b[3]/2)
    out=raw[:]
    for i,b in enumerate(raw):
        if b is None:continue
        # A one-frame jump followed by the original position is an outlier,
        # not a new identity. Persistent camera pans remain possible.
        if 0<i<len(raw)-1 and raw[i-1] and raw[i+1]:
            a,c=center(raw[i-1]),center(raw[i+1]);v=center(b)
            if math.dist(a,c)<h*.13 and min(math.dist(a,v),math.dist(c,v))>h*.20:out[i]=None
    known=[i for i,b in enumerate(out) if b]
    if len(known)<len(rows)*.92 or not known or known[0]>2 or len(rows)-1-known[-1]>2:
        raise ValueError("Insufficient continuous personal-bar evidence")
    if any(b-a>RATE for a,b in zip(known,known[1:])):
        raise ValueError("Player missing too long for safe automatic crop")
    boxes=[];confidence=[]
    for i,b in enumerate(out):
        if b:boxes.append(body(b,w,h));confidence.append(1.0);continue
        a=max((j for j in known if j<i),default=known[0]);z=min((j for j in known if j>i),default=known[-1])
        if math.dist(center(out[a]),center(out[z]))>h*.65:raise ValueError("Ambiguous player reacquisition")
        f=(i-a)/max(1,z-a)
        boxes.append(body(tuple(x+(y-x)*f for x,y in zip(out[a],out[z])),w,h));confidence.append(0.)
    return boxes,confidence

def path_from_rows(rows,enemies,w,h,duration):
    boxes,conf=choose(rows,w,h)
    opt={"rate":RATE,"zoom":1.12,"combat_min_zoom":1.0,"smoothing":36}
    points,zoom,flags,curve,extra=combat_beta65.plan(boxes,conf,w,h,opt,duration,observations=enemies,conservative_zoom=False)
    # Retry with wider full-fill crop if combat planner cannot fit player.
    if len(flags)>max(1,sum(v>0 for v in conf)*.02):
        opt.update(zoom=1.,smoothing=20)
        points,zoom,flags,curve,extra=combat_beta65.plan(boxes,conf,w,h,opt,duration,observations=enemies,conservative_zoom=True)
    observed=sum(v>0 for v in conf);fit=1-len(flags)/max(1,observed)
    if fit<.98:raise ValueError("Camera cannot keep player inside vertical crop with current keyframe budget")
    # Keep automatic edits stricter than manual apply: uncertain samples are
    # short interpolated camera-only holes, not claimed verified identity.
    return {"points":points,"zoom":zoom,"zoom_curve":curve,"duration":duration,"uncertain":[],
            "confidence":conf,"boxes":boxes,"sample_rate":RATE,"analysis_resolution":[w,h],"frames":len(rows),
            "camera_review":{"method":"dominant personal health/resource-bar geometry; not identity ground truth",
              "observed":observed,"total":len(rows),"interpolated":len(rows)-observed,
              "estimated_body_fit_percent":round(100*fit,2),"framing_flags":flags,"enemy_bar_fit_percent":extra.get("enemy_bar_fit_percent"),
              "enemy_cue_samples":extra.get("enemy_cue_samples"),"min_zoom":min(z for _,z in curve)}}

def camera(cfg,meta,cancel,progress,ffmpeg):
    a,b=float(cfg["start"]),float(cfg["end"]);w=min(meta["width"],1720);w=w//2*2;h=round(meta["height"]*w/meta["width"]/2)*2
    if not 5<=b-a<=75 or h<360 or w/h<1.3:raise ValueError("Unsupported source for automatic top-down camera")
    rows,enemies=observations(cfg["source"],a,b,w,h,cancel,progress,ffmpeg)
    if cancel.is_set():raise InterruptedError("Cancelled")
    result=path_from_rows(rows,enemies,w,h,b-a);progress(98)
    out=tracking140.apply_config(cfg,result);out["mode"]="Fill / crop"
    return out,result["camera_review"]

def hud(cfg,candidate,meta,ffmpeg):
    import hud141,hud147
    region=hud147.detect_score(cfg["source"],float(cfg["start"]),float(cfg["end"]),meta["width"],meta["height"],ffmpeg)
    if not region and candidate.get("hud_evidence"):
        # The same source strip was read repeatedly during discovery. Preserve
        # the known native strip rather than claim detector success.
        region=hud141.preset(hud141.SCORE,meta["width"],meta["height"])
        region.update(left=max(0,100-52*meta["height"]/meta["width"]),bottom=4.5)
        method="counter-evidence source strip"
    else:method="detected scoreboard" if region else "no fitted scoreboard"
    if region and candidate.get("hud_evidence"):
        # A teal separator does not necessarily extend under the team score.
        # Include the complete known score strip, with a small left safety margin.
        region["left"]=min(region["left"],max(0,100-38*meta["height"]/meta["width"]))
    regions=[region] if region else []
    if candidate.get("hud_evidence",{}).get("banner_count"):
        regions.append(hud141.preset(hud141.ANNOUNCEMENT,meta["width"],meta["height"]))
    out=dict(cfg);out["hud_overlays"]=json.dumps(hud141.parse(regions))
    return out,{"method":method,"regions":[r["name"] for r in regions]}
