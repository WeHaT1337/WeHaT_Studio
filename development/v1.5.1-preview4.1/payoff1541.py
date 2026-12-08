"""Preview 4.1: original event typography; no copied native announcer art.
ASS is generated from a bounded enum, never arbitrary subtitle markup.
"""
import json, math, copy
from pathlib import Path
import framing_beta64 as framing
import tracker132
KIND="Payoff title"
TITLES=("HIGHLIGHT","DOUBLE KILL","TRIPLE KILL","QUADRA KILL","PENTAKILL","2 IN A ROW","3 IN A ROW","4 IN A ROW","5 IN A ROW")
BANNERS={2:"DOUBLE KILL",3:"TRIPLE KILL",4:"QUADRA KILL",5:"PENTAKILL"}

def title_for(e):
    k=e.get("kills")
    if type(k) is not int or not 2<=k<=5:return None
    return BANNERS[k] if e.get("banner_count")==k else f"{k} IN A ROW"

def prepare(cfg,candidate,start,end,profile):
    """Replace duplicate payoff caption with one editable graphic only when supported."""
    e=candidate.get("hud_evidence",{})
    title=title_for(e)
    if not title or profile=="clean":return cfg
    t=float(e["payoff"])-start;duration=end-start
    if not math.isfinite(t) or not 0<=t<duration-.4:return cfg
    rows=json.loads(cfg.get("visual_effects","[]"))
    rows.append({"kind":KIND,"start":round(t,3),"end":round(min(duration,t+2.25),3),
                 "x":.5,"y":.68,"size":.68,"title":title})
    cfg["visual_effects"]=json.dumps(rows)
    # Keep the buildup caption, remove only the duplicated payoff line.
    kept=[]
    for line in cfg.get("captions","").splitlines():
        try:a,b,text=line.split("|",2)
        except ValueError:kept.append(line);continue
        if text.strip()==title and abs(float(a)-t)<.005:continue
        kept.append(line)
    cfg["captions"]="\n".join(kept)
    return cfg

def coverage(result,t,box,points=None,curve=None):
    w,h=result["analysis_resolution"]
    x,y=tracker132.position(points or result["points"],t)
    return framing.coverage(box,w,h,x,y,framing.value(curve or result["zoom_curve"],t))

def pulse(result,t):
    """Small source-camera punch; preserve all sampled player fit and nearby enemy fit.
    Keep the existing 22-point renderer budget. Abstain on any risky crop.
    """
    pts=result["points"];curve=result["zoom_curve"];duration=result["duration"]
    if not .25<t<duration-.8 or not curve:return result,False
    times=[t-.18,t+.10,t+.72]
    times=[round(x,4) for x in times]
    if any(abs(a-b)<.002 for a in times for b,*_ in pts):return result,False
    w,h=result["analysis_resolution"]
    def original(t):
        x,y=tracker132.position(pts,t);z=framing.value(curve,t)
        return [t,x,y,z]
    entries=[list(p)+[z[1]] for p,z in zip(pts,curve)]
    for i,tt in enumerate(times):
        p=original(tt)
        if i==1:
            cl,ct,cw,ch=framing.geometry(w,h,*p[1:])
            z=min(1.20,p[3]*1.075)
            if z<=p[3]+.025:return result,False
            nw=min(w,h*9/16)/z;nh=min(h,w*16/9)/z
            p[1]=max(0,min(100,100*(cl+cw/2-nw/2)/max(1e-9,w-nw)))
            p[2]=max(0,min(100,100*(ct+ch/2-nh/2)/max(1e-9,h-nh)))
            p[3]=z
        entries.append(p)
    entries.sort()
    # Reserve the three pulse points. Remove least-disruptive existing interior knots.
    while len(entries)>22:
        choices=[]
        for i in range(1,len(entries)-1):
            a,p,b=entries[i-1:i+2]
            if p[0] in times:continue
            f=(p[0]-a[0])/(b[0]-a[0]);interp=[u+(v-u)*f for u,v in zip(a[1:],b[1:])]
            error=sum(abs(u-v) for u,v in zip(framing.geometry(w,h,*p[1:]),framing.geometry(w,h,*interp)))/h
            choices.append((error,i))
        if not choices:return result,False
        entries.pop(min(choices)[1])
    points=[p[:3] for p in entries];newcurve=[[p[0],p[3]] for p in entries]
    for i,box in enumerate(result["boxes"]):
        tt=i/result["sample_rate"]
        if result["confidence"][i]<=0 and abs(tt-t)<1:return result,False
        if result["confidence"][i]>0:
            old=coverage(result,tt,box)
            new=coverage(result,tt,box,points,newcurve)
            if new<min(.88,old)-.001 or abs(tt-t)<1 and new<.98:return result,False
    for tt,box in result.get("enemy_cues",[]):
        if abs(tt-t)<1 and coverage(result,tt,box,points,newcurve)+.02<coverage(result,tt,box):
            return result,False
    out=dict(result,points=points,zoom_curve=newcurve,zoom=max(z for _,z in newcurve))
    return out,True

def place(result,row):
    """Choose one clear safe-area band over the whole title interval."""
    w,h=result["analysis_resolution"];a,b=row["start"],row["end"]
    width=row["size"];height=width*184/760*1080/1920
    targets=[]
    for i,box in enumerate(result["boxes"]):
        t=i/result["sample_rate"]
        if not a-.15<=t<=b+.15:continue
        x,y=tracker132.position(result["points"],t);z=framing.value(result["zoom_curve"],t)
        cl,ct,cw,ch=framing.geometry(w,h,x,y,z);l,top,bw,bh=box
        targets.append(((l-cl)/cw,(top-ct)/ch,(l+bw-cl)/cw,(top+bh-ct)/ch))
    # Also avoid the nearby combat cues when available.
    for t,box in result.get("enemy_cues",[]):
        if a-.15<=t<=b+.15:
            x,y=tracker132.position(result["points"],t);z=framing.value(result["zoom_curve"],t)
            cl,ct,cw,ch=framing.geometry(w,h,x,y,z);l,top,bw,bh=box
            targets.append(((l-cl)/cw,(top-ct)/ch,(l+bw-cl)/cw,(top+bh*3-ct)/ch))
    for scale in (width,width*.85,width*.72):
        hh=height*scale/width
        for y in (.68,.26,.59,.35,.74):
            l,r=.5-scale/2,.5+scale/2;top,bottom=y-hh/2,y+hh/2
            if all(r<x0-.025 or l>x1+.025 or bottom<y0-.035 or top>y1+.035 for x0,y0,x1,y1 in targets):
                return dict(row,x=.5,y=y,size=round(scale,4))
    return None

def camera_treatment(cfg,result):
    effects=json.loads(cfg.get("visual_effects","[]"));title=next((x for x in effects if x.get("kind")==KIND),None)
    if not title:return cfg,result
    revised,punched=pulse(result,title["start"]);placed=place(revised,title)
    c=dict(cfg)
    if placed is None:
        # Never cover the action just to force a graphic. Preserve camera/audio.
        effects=[x for x in effects if x is not title]
    else:effects=[placed if x is title else x for x in effects]
    c["visual_effects"]=json.dumps(effects)
    revised=dict(revised,camera_review={**revised["camera_review"],"payoff_punch":punched,
       "payoff_title":"placed in clear safe band" if placed else "omitted: no clear safe band",
       "payoff_title_position":[placed["x"],placed["y"]] if placed else None})
    return c,revised

def stamp(t):
    cs=max(0,round(t*100));h,cs=divmod(cs,360000);m,cs=divmod(cs,6000);s,cs=divmod(cs,100)
    return f"{h}:{m:02}:{s:02}.{cs:02}"

HEADER="""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
ScaledBorderAndShadow: yes
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Event,Arial,90,&H00FFFFFF,&H00FFFFFF,&H00141824,&H00141824,-1,0,0,0,100,100,0,0,1,0,0,5,0,0,0,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
def ass(folder,effects,preview=None):
    content=HEADER;total=0
    for row in effects:
        if row["kind"]!=KIND:continue
        a,b=row["start"],row["end"]
        if preview is not None and not a<=preview<b:continue
        title=row["title"];scale=row["size"]*1080/760
        width=760*scale;height=184*scale
        x=max(width/2+12,min(1080-width/2-12,1080*row["x"]))
        y=max(height/2+130,min(1920-height/2-260,1920*row["y"]))
        dur=b-a;fadein=min(120,round(dur*220));fadeout=min(220,round(dur*270))
        if preview is None:
            start,end=a,b
            anim=r"\fad("+str(fadein)+","+str(fadeout)+")"
            pop=r"\fscx92\fscy92\t(0,"+str(min(170,round(dur*500)))+r",\fscx100\fscy100)"
        else:
            start,end=0,1
            opacity=min(1,(preview-a)*1000/max(1,fadein),(b-preview)*1000/max(1,fadeout))
            anim=r"\alpha&H"+f"{round(255*(1-opacity)):02X}&"
            pop=""
        def emit(layer,style,text):
            nonlocal content,total
            content+=f"Dialogue: {layer},{stamp(start)},{stamp(end)},Event,,0,0,0,,{{{style}}}{text}\n";total+=1
        def draw(layer,points,color,alpha="00",border=0,bc="26364D"):
            path="m "+" ".join(f"{round(x0)} {round(y0)}" for x0,y0 in points[:1])+" l "+" ".join(f"{round(x0)} {round(y0)}" for x0,y0 in points[1:])
            # Independent per-layer alpha in the still and animated exports.
            if preview is not None:
                v=round(255-(255-int(alpha,16))*opacity);a_tag=r"\1a&H"+f"{v:02X}&";anim2=""
            else:a_tag=r"\1a&H"+alpha+"&";anim2=anim
            emit(layer,r"\an7\pos(0,0)\p1\shad0\bord"+str(border)+r"\3c&H"+bc+r"&\1c&H"+color+"&"+a_tag+anim2,path)
        # Compact beveled, translucent plate, with gold edges instead of native pixels.
        l,r=x-width/2,x+width/2;top,bottom=y-height/2,y+height/2;q=24*scale
        draw(0,[(l+q,top+7),(r-q,top+7),(r,bottom-q+7),(r-q,bottom+7),(l+q,bottom+7),(l,top+q+7)],"101014","95")
        draw(1,[(l+q,top),(r-q,top),(r,top+q),(r,bottom-q),(r-q,bottom),(l+q,bottom),(l,bottom-q),(l,top+q)],"211A14","24",1.3,"627C99")
        draw(2,[(x-width*.28,top),(x+width*.28,top),(x+width*.24,top+3*scale),(x-width*.24,top+3*scale)],"72DAF5","00")
        def txt(layer,s,yy,size,color,spacing=0,extra=""):
            emit(layer,r"\an5\pos("+f"{x:.2f},{yy:.2f}"+r")\fs"+f"{size*scale:.1f}"+r"\fsp"+str(spacing*scale)+r"\1c&H"+color+r"&\bord0\shad0"+anim+extra,s)
        txt(3,"STREAK COMPLETE" if title!="HIGHLIGHT" else "HIGHLIGHT",y-57*scale,24,"B6CDD9",3)
        size=94 if len(title)<=10 else 78
        txt(4,title,y+2*scale,size,"C5E9FF",0,pop)
        k=next((n for n in BANNERS if title in (BANNERS[n],f"{n} IN A ROW")),0)
        if k:
            for i in range(k):
                xx=x+(i-(k-1)/2)*28*scale;yy=y+62*scale;d=6*scale
                draw(5,[(xx,yy-d),(xx+d,yy),(xx,yy+d),(xx-d,yy)],"72DAF5")
    if not total:return False
    (Path(folder)/"payoff.ass").write_text(content,encoding="utf-8")
    return True
