"""Timed visual effects for the existing Studio renderer.
User media is local and never redistributed. Effects use validated, bounded
coordinates and numeric times, not executable filter strings from projects.
"""
from __future__ import annotations
import json, math, copy
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog

KINDS=("Shake","Zoom punch","Monochrome","Focus box","Arrow","Fade in","Fade out","Media overlay")
MEDIA_EXTS={".png",".jpg",".jpeg",".webp",".gif",".mp4",".mov",".webm",".mkv"}
MAX_EFFECTS=12

def num(x,lo,hi):
    x=float(x)
    if not math.isfinite(x) or not lo<=x<=hi:
        raise ValueError(f"Value must be between {lo:g} and {hi:g}")
    return x

def rows(raw,duration):
    if isinstance(raw,str):raw=json.loads(raw or "[]")
    if not isinstance(raw,list) or len(raw)>MAX_EFFECTS:
        raise ValueError("Choose up to 12 visual effects.")
    result=[]
    for r in raw:
        if not isinstance(r,dict) or r.get("kind") not in KINDS:raise ValueError("Unknown visual effect")
        a=num(r["start"],0,duration);b=num(r["end"],0,duration)
        if b-a<.08:raise ValueError("Visual effect needs at least 0.08 seconds.")
        kind=r["kind"]
        v={"kind":kind,"start":a,"end":b,"x":num(r.get("x",.5),0,1),
           "y":num(r.get("y",.5),0,1),"size":num(r.get("size",.25),.08,.7)}
        if kind=="Media overlay":
            p=Path(r.get("path",""))
            if not p.is_absolute() or p.suffix.lower() not in MEDIA_EXTS or not p.is_file():
                raise ValueError("Choose an existing supported local overlay file.")
            v["path"]=str(p.resolve())
        result.append(v)
    return result

def automatic(candidate,offset,duration,profile):
    """Only high-confidence classified events, no raw audio/motion guesses."""
    if profile not in ("brainrot","funny","competitive"):return []
    events=candidate.get("semantic",{}).get("events",[])
    results=[]
    for e in sorted(events,key=lambda e:e["t"]):
        t=float(e["t"])-offset
        if not .25<=t<duration-.2 or e["confidence"]<.88:continue
        if any(abs(t-r["start"])<5 for r in results):continue
        kind={"fail":"Monochrome","death":"Monochrome","surprise":"Zoom punch",
              "reveal":"Zoom punch","impact":"Shake","chaos":"Shake","success":"Zoom punch"}.get(e["kind"])
        if not kind or profile=="competitive" and kind!="Zoom punch":continue
        # Low intensity, no strobing; screen-wide effects avoid arbitrary subject locations.
        results.append({"kind":kind,"start":round(t,3),"end":round(min(duration,t+(.45 if kind=="Shake" else .85)),3),"x":.5,"y":.5,"size":.25})
        if len(results)>=(2 if profile=="brainrot" else 1):break
    return rows(results,duration)

def expression(a,b,preview):
    if preview is None:return f"between(t,{a:.6f},{b:.6f})"
    return "1" if a<=preview<b else "0"

def apply(cfg,filters,cmd,label,idx,duration,preview=None):
    """Append validated FFmpeg filters to the existing full-resolution video chain.
    Preview uses the output playhead, not a second unrelated time base.
    """
    effects=rows(cfg.get("visual_effects","[]"),duration)
    for i,r in enumerate(effects):
        a,b,kind=r["start"],r["end"],r["kind"]
        if preview is not None and not a<=preview<b:continue
        enabled=expression(a,b,preview)
        dst=f"[vis150_{i}]"
        if kind in ("Shake","Zoom punch"):
            # Pad/crop keeps the same dimensions, and the inactive branch is untouched.
            # Do not use crop's unsupported timeline flag.
            active=f"[vis150_active{i}]";plain=f"[vis150_plain{i}]";scaled=f"[vis150_scaled{i}]"
            filters.append(label+f"split=2{plain}{active}")
            zoom=1.04 if kind=="Shake" else 1.12
            # 1080 x 1920 is the stable renderer's working surface.
            w,h=1080,1920;sw=int(w*zoom)//2*2;sh=int(h*zoom)//2*2
            ox=(sw-w)/2;oy=(sh-h)/2
            clock=f"{preview-a:.6f}" if preview is not None else f"(t-{a:.6f})"
            x=f"{ox}+{ox*.8}*sin({clock}*78)" if kind=="Shake" else f"{ox}"
            y=f"{oy}+{oy*.7}*cos({clock}*63)" if kind=="Shake" else f"{oy}"
            filters.append(active+f"scale={sw}:{sh},crop={w}:{h}:x='{x}':y='{y}'"+scaled)
            filters.append(plain+scaled+f"overlay=0:0:enable='{enabled}'"+dst)
        elif kind=="Monochrome":
            filters.append(label+f"hue=s=0:enable='{enabled}'"+dst)
        elif kind in ("Focus box","Arrow"):
            x=max(0,min(1-r["size"],r["x"]-r["size"]/2))
            y=max(0,min(1-r["size"],r["y"]-r["size"]/2))
            size=r["size"]
            if kind=="Focus box":
                vf=f"drawbox=x=iw*{x}:y=ih*{y}:w=iw*{size}:h=ih*{size/2}:color=red@0.9:t=8:enable='{enabled}'"
            else:
                # A right-pointing arrow, drawn from a shaft and stepped arrowhead.
                pieces=[(0,.42,.7,.15),(.55,.18,.13,.63),(.68,.30,.13,.4),(.81,.42,.19,.15)]
                vf=",".join(f"drawbox=x=iw*{x+dx*size}:y=ih*{y+dy*size}:w=iw*{w*size}:h=ih*{h*size}:color=red@0.9:t=fill:enable='{enabled}'" for dx,dy,w,h in pieces)
            filters.append(label+vf+dst)
        elif kind.startswith("Fade"):
            if preview is not None:
                level=(preview-a)/(b-a)
                if kind=="Fade out":level=1-level
                # Match fade-to-black in the still preview.
                filters.append(label+f"eq=brightness={level-1:.6f}"+dst)
            else:
                filters.append(label+f"fade=t={'in' if kind=='Fade in' else 'out'}:st={a:.6f}:d={b-a:.6f}"+dst)
                # fade holds black before/after its range, so blend only inside interval.
                # Fade effects intentionally act on a segment edge; for interior use,
                # retain the unaffected branch instead of a persistent black image.
                filters.pop()
                plain=f"[vis150_plain{i}]";active=f"[vis150_active{i}]";faded=f"[vis150_faded{i}]"
                filters.append(label+f"split=2{plain}{active}")
                filters.append(active+f"fade=t={'in' if kind=='Fade in' else 'out'}:st={a:.6f}:d={b-a:.6f}"+faded)
                filters.append(plain+faded+f"overlay=enable='{enabled}'"+dst)
        else:
            p=Path(r["path"])
            still=p.suffix.lower() in {".png",".jpg",".jpeg",".webp"}
            if preview is not None and not still:cmd+=["-ss",f"{max(0,preview-a):.6f}"]
            cmd+=["-threads","1","-i",str(p)]
            layer=f"[vis150_layer{i}]"
            width=max(2,int(1080*r["size"])//2*2);height=max(2,int(1920*r["size"])//2*2)
            offset=0 if preview is not None else a
            filters.append(f"[{idx}:v:0]setpts=PTS-STARTPTS+{offset:.6f}/TB,scale={width}:{height}:force_original_aspect_ratio=decrease:force_divisible_by=2,format=rgba{layer}")
            x=f"max(0,min(main_w-overlay_w,main_w*{r['x']}-overlay_w/2))"
            y=f"max(0,min(main_h-overlay_h,main_h*{r['y']}-overlay_h/2))"
            filters.append(label+layer+f"overlay=x='{x}':y='{y}':enable='{enabled}':eof_action={'repeat' if still else 'pass'}:repeatlast={1 if still else 0}"+dst)
            idx+=1
        label=dst
    return label,idx

def open_editor(app):
    if app.busy or not app.meta:return
    import shorts_engine as engine
    from studio_dialogs import confirm
    cfg=app.config_data()
    try:_,duration=engine.plan(cfg,app.meta);items=rows(cfg.get("visual_effects","[]"),duration)
    except Exception as exc:app.status.set(str(exc));return
    top=tk.Toplevel(app);top.title("Timed visual memes");top.transient(app);top.grab_set()
    top.geometry(f"{min(850,app.winfo_screenwidth()-60)}x{min(560,app.winfo_screenheight()-70)}")
    p=ttk.Frame(top,padding=14);p.pack(fill="both",expand=True)
    status=tk.StringVar(master=top,value="Effects use edited-output time. Use only media you have permission to publish.")
    listing=ttk.Treeview(p,columns=("kind","start","end","position"),show="headings",height=9)
    for key,label,w in (("kind","Effect",180),("start","Start",80),("end","End",80),("position","Position / size",180)):
        listing.heading(key,text=label);listing.column(key,width=w)
    listing.pack(fill="both",expand=True)
    controls=ttk.Frame(p);controls.pack(fill="x",pady=8)
    kind=tk.StringVar(master=top,value=KINDS[0])
    now=max(0,min(duration-.1,float(cfg.get("preview_time",0))))
    variables={k:tk.StringVar(master=top,value=v) for k,v in
               {"start":f"{now:.3f}","end":f"{min(duration,now+.65):.3f}","x":".5","y":".5","size":".25","path":""}.items()}
    ttk.Label(controls,text="Effect").grid(row=0,column=0,sticky="w")
    ttk.Combobox(controls,textvariable=kind,values=KINDS,state="readonly",width=18).grid(row=0,column=1,columnspan=3,sticky="ew")
    for j,k in enumerate(("start","end","x","y","size")):
        ttk.Label(controls,text=k.title()).grid(row=1,column=j,sticky="w",padx=3)
        ttk.Entry(controls,textvariable=variables[k],width=9).grid(row=2,column=j,sticky="ew",padx=3)
    ttk.Entry(controls,textvariable=variables["path"]).grid(row=3,column=0,columnspan=4,sticky="ew",pady=6)
    def browse():
        f=filedialog.askopenfilename(parent=top,filetypes=[("Visual media","*.png *.jpg *.jpeg *.webp *.gif *.mp4 *.mov *.webm *.mkv")])
        if f:variables["path"].set(f);kind.set("Media overlay")
    ttk.Button(controls,text="Media…",command=browse).grid(row=3,column=4)
    def refresh():
        listing.delete(*listing.get_children())
        for i,r in enumerate(items):
            listing.insert("","end",iid=str(i),values=(r["kind"],f"{r['start']:.2f}",f"{r['end']:.2f}",f"{r['x']:.2f}, {r['y']:.2f} / {r['size']:.2f}"))
    def selection(*_):
        if not listing.selection():return
        r=items[int(listing.selection()[0])];kind.set(r["kind"])
        for k,v in variables.items():v.set(str(r.get(k,"")))
    listing.bind("<<TreeviewSelect>>",selection)
    def edit(replace=False):
        try:
            row={k:v.get() for k,v in variables.items()};row["kind"]=kind.get()
            candidate=copy.deepcopy(items)
            if replace:
                if not listing.selection():raise ValueError("Select an effect first.")
                candidate[int(listing.selection()[0])]=row
            else:candidate.append(row)
            items[:]=rows(candidate,duration);refresh();status.set("Effect ready. Apply to save it to the clip.")
        except Exception as exc:status.set(str(exc))
    def remove():
        if listing.selection():items.pop(int(listing.selection()[0]));refresh()
    def save():
        app.vars["visual_effects"].set(json.dumps(items));app.record_history()
        app.status.set("Visual effects applied. Preview or export to review.");top.destroy()
    bar=ttk.Frame(p);bar.pack(fill="x")
    for label,cb in (("Add",edit),("Update",lambda:edit(True)),("Remove",remove),("Apply",save),("Cancel",top.destroy)):
        ttk.Button(bar,text=label,command=cb).pack(side="left",padx=3)
    ttk.Label(p,textvariable=status,wraplength=750).pack(anchor="w",pady=6)
    refresh();return top
