"""Manual multi-segment editing workspace. Exports a separate full-frame
production plan without silently replacing the main smart-camera project."""
from __future__ import annotations
import copy,json,os,queue,threading,uuid,tempfile,wave
from pathlib import Path
import tkinter as tk
from tkinter import ttk,filedialog,messagebox
import production as prod
import shorts_engine as engine
import sound1494
import highlights

def plan_from_config(cfg,meta):
    segs,duration=engine.plan(cfg,meta)
    segments=[]
    for s in segs:
        # Keep timing/speed; explicitly use separate center/full-frame renderer.
        segments.append({"start":s["start"],"end":s["start"]+s["length"],"speed":s["speed"],
            "zoom":min(2.5,max(1,s.get("zoom",1))),"fit":"crop" if s.get("fill") else "fit",
            "freeze":0,"visual":"none"})
    captions=[{"start":a,"end":b,"text":t} for a,b,t in engine.captions(cfg,duration)]
    effects=[{"start":t,"sound":name,"gain":vol/100} for t,name,vol in
        sound1494.rows(cfg.get("extra_sounds","[]"),duration)]
    plan={"schema":1,"source":str(Path(cfg["source"]).resolve()),"source_duration":meta["duration"],
          "profile":cfg.get("creator_style","brainrot"),"aspect":"vertical","segments":segments,
          "captions":captions,"effects":effects,"review_required":True}
    if cfg.get("music"):plan.update(music=str(Path(cfg["music"]).resolve()),music_gain=float(cfg.get("music_volume",15))/100)
    return prod.validate(plan)

def assets_for(plan,tmp):
    result={}
    for e in plan.get("effects",[]):
        name=e["sound"]
        if name in result:continue
        source=sound1494.resolve(name,tmp)
        dst=Path(tmp)/("effect-"+uuid.uuid4().hex+".wav")
        engine.run([engine.executable("ffmpeg"),"-v","error","-nostdin","-y","-i",str(source),"-t","5","-vn","-ac","1","-ar","48000",str(dst)])
        with wave.open(str(dst),"rb") as w:duration=w.getnframes()/w.getframerate()
        if duration<.1:raise ValueError("Sound effect is too short")
        result[name]={"path":dst,"duration":duration}
    return result

def render(plan,path,cancel,preview=False):
    with tempfile.TemporaryDirectory(prefix="wehat-plan-") as tmp:
        assets=assets_for(plan,tmp)
        w,h=prod.ASPECTS[plan["aspect"]]
        resolution=(w//3//2*2,h//3//2*2) if preview else None
        return prod.render_draft(plan,path,assets,engine.executable("ffmpeg"),engine.executable("ffprobe"),
            resolution=resolution,fps=30 if preview else 60,cancel=cancel)

def open_editor(app,initial=None):
    if app.busy or not app.meta and initial is None:return
    try:timeline=prod.Timeline(initial or plan_from_config(app.config_data(),app.meta))
    except Exception as exc:app.status.set(str(exc));return
    top=tk.Toplevel(app);top.title("Advanced timeline • Multi-segment editor");top.transient(app);top.grab_set()
    top.geometry(f"{min(1050,app.winfo_screenwidth()-60)}x{min(740,app.winfo_screenheight()-70)}")
    p=ttk.Frame(top,padding=12);p.pack(fill="both",expand=True)
    status=tk.StringVar(master=top,value="Separate edit plan: center/full-frame framing. Smart camera/HUD paths remain in the main project.")
    state={"busy":False,"cancel":threading.Event(),"preview":None}
    mailbox=queue.Queue();controls=[]
    summary=tk.StringVar(master=top)
    ttk.Label(p,textvariable=summary).pack(anchor="w")
    tree=ttk.Treeview(p,columns=("start","end","speed","freeze","zoom","visual"),show="headings",height=7,selectmode="browse")
    for k in ("start","end","speed","freeze","zoom","visual"):tree.heading(k,text=k.title());tree.column(k,width=100)
    tree.pack(fill="both",expand=True,pady=4)
    vars={k:tk.StringVar(master=top) for k in ("start","end","speed","freeze","zoom","fit","visual","split")}
    details=ttk.Frame(p);details.pack(fill="x")
    for i,k in enumerate(vars):
        ttk.Label(details,text=k.title()).grid(row=0,column=i,padx=2,sticky="w")
        if k in ("fit","visual"):
            values=("fit","crop") if k=="fit" else prod.VISUALS
            ttk.Combobox(details,textvariable=vars[k],values=values,state="readonly",width=11).grid(row=1,column=i,padx=2)
        else:ttk.Entry(details,textvariable=vars[k],width=9).grid(row=1,column=i,padx=2)
    aspect=tk.StringVar(master=top,value=timeline.plan["aspect"])
    caption=tk.StringVar(master=top);cue_start=tk.StringVar(master=top,value="0");cue_end=tk.StringVar(master=top,value="1")
    sound=tk.StringVar(master=top,value="FAHHH (recreated)");gain=tk.StringVar(master=top,value=".8")
    cue_list=tk.Listbox(p,height=4,exportselection=False);cue_list.pack(fill="x",pady=3)
    cuebar=ttk.Frame(p);cuebar.pack(fill="x")
    ttk.Label(cuebar,text="Cue times / text").pack(side="left")
    for v in (cue_start,cue_end):ttk.Entry(cuebar,textvariable=v,width=6).pack(side="left",padx=2)
    ttk.Entry(cuebar,textvariable=caption,width=23).pack(side="left",padx=2)
    ttk.Combobox(cuebar,textvariable=sound,values=[n for n in engine.BUILTINS if engine.BUILTINS[n]]+list(sound1494.EXTRA),state="readonly",width=24).pack(side="left",padx=2)
    ttk.Entry(cuebar,textvariable=gain,width=5).pack(side="left",padx=2)
    def selected():
        if not tree.selection():raise ValueError("Select a segment.")
        return int(tree.selection()[0])
    def select(*_):
        if not tree.selection():return
        s=timeline.plan["segments"][int(tree.selection()[0])]
        for k in vars:
            val=(s["start"]+s["end"])/2 if k=="split" else s.get(k,"none" if k=="visual" else 0)
            vars[k].set(str(val))
    tree.bind("<<TreeviewSelect>>",select)
    def refresh(i=0):
        tree.delete(*tree.get_children())
        for j,s in enumerate(timeline.plan["segments"]):
            tree.insert("","end",iid=str(j),values=(f"{s['start']:.3f}",f"{s['end']:.3f}",s["speed"],s.get("freeze",0),s.get("zoom",1),s.get("visual","none")))
        if timeline.plan["segments"]:
            i=max(0,min(i,len(timeline.plan["segments"])-1));tree.selection_set(str(i));select()
        cue_list.delete(0,"end")
        for r in timeline.plan.get("captions",[]):cue_list.insert("end",f"Caption {r['start']:.3f}–{r['end']:.3f}: {r['text']}")
        for e in timeline.plan.get("effects",[]):cue_list.insert("end",f"Sound {e['start']:.3f}: {e['sound']}")
        aspect.set(timeline.plan["aspect"])
        summary.set(f"{len(timeline.plan['segments'])} segments  •  {prod.output_duration(timeline.plan):.3f}s  •  {timeline.plan['aspect']}  •  Music: {Path(timeline.plan.get('music') or 'None').name}")
    def action(fn):
        if state["busy"]:return
        try:
            i=int(tree.selection()[0]) if tree.selection() else 0
            before=bool(timeline.plan.get("captions") or timeline.plan.get("effects"))
            fn()
            if before and timeline.plan.get("timed_cues_need_review") and not (timeline.plan.get("captions") or timeline.plan.get("effects")):
                status.set("Timing changed; previous timed cues cleared. Undo to restore, or add corrected cues.")
            else:status.set("Plan updated.")
            refresh(i)
        except Exception as exc:status.set(str(exc))
    def update():
        i=selected();start=float(vars["start"].get());end=float(vars["end"].get())
        values={k:float(vars[k].get()) for k in ("speed","freeze","zoom")};values.update(fit=vars["fit"].get(),visual=vars["visual"].get())
        old=timeline.plan["segments"][i]
        changed=any(old.get(k)!=v for k,v in {"start":start,"end":end,"speed":values["speed"],"freeze":values["freeze"]}.items())
        timeline.change(lambda plan:plan["segments"][i].update(start=start,end=end,**values),retime=changed)
    def ramp():
        from tkinter import simpledialog
        first=simpledialog.askfloat("Speed ramp","Starting speed (0.5–2×)",initialvalue=.6,minvalue=.5,maxvalue=2,parent=top)
        if first is None:return
        last=simpledialog.askfloat("Speed ramp","Ending speed (0.5–2×)",initialvalue=1.5,minvalue=.5,maxvalue=2,parent=top)
        if last is not None:timeline.ramp(selected(),first,last)
    def add_caption():
        r={"start":float(cue_start.get()),"end":float(cue_end.get()),"text":caption.get().strip()}
        if not r["text"]:raise ValueError("Enter caption text.")
        timeline.change(lambda p:p.setdefault("captions",[]).append(r))
    def add_sound():
        r={"start":float(cue_start.get()),"sound":sound.get(),"gain":float(gain.get())}
        timeline.change(lambda p:p.setdefault("effects",[]).append(r))
    def remove_cue():
        if not cue_list.curselection():raise ValueError("Select a cue.")
        i=cue_list.curselection()[0];n=len(timeline.plan.get("captions",[]))
        timeline.change(lambda p:p["captions"].pop(i) if i<n else p["effects"].pop(i-n))
    def music():
        path=filedialog.askopenfilename(parent=top,filetypes=[("Audio","*.wav *.mp3 *.m4a *.ogg *.flac *.aac")])
        if path:timeline.change(lambda p:p.update(music=str(Path(path).resolve()),music_gain=.15))
    def save():
        path=filedialog.asksaveasfilename(parent=top,defaultextension=".json",filetypes=[("WEHAT edit plan","*.json")])
        if path:highlights.atomic_json(path,timeline.plan);status.set("Edit plan saved.")
    def load():
        path=filedialog.askopenfilename(parent=top,filetypes=[("WEHAT edit plan","*.json")])
        if path:
            if Path(path).stat().st_size>1_000_000:raise ValueError("Plan file too large")
            data=prod.validate(json.loads(Path(path).read_text(encoding="utf-8")))
            timeline.change(lambda p:(p.clear(),p.update(data)));refresh()
    def change_busy(b):
        state["busy"]=b
        for button in controls:button.configure(state="disabled" if b else "normal")
        stop.configure(state="normal" if b else "disabled")
    def start_render(preview=False):
        if state["busy"]:return
        if preview:
            path=str(Path(app.tmp.name)/("plan-preview-"+uuid.uuid4().hex+".mp4"))
        else:
            path=filedialog.asksaveasfilename(parent=top,defaultextension=".mp4",filetypes=[("Video","*.mp4")])
            if not path:return
            if Path(path).exists():status.set("Choose a new filename; existing exports are never overwritten.");return
        plan=copy.deepcopy(timeline.plan);state["cancel"]=threading.Event();cancel=state["cancel"]
        change_busy(True);status.set("Rendering preview…" if preview else "Rendering export…")
        def work():
            try:mailbox.put((True,str(render(plan,path,cancel.is_set,preview)),preview))
            except Exception as exc:mailbox.put((False,str(exc),preview))
        threading.Thread(target=work,daemon=True).start()
    def open_media(path):
        if os.name=="nt":os.startfile(path)
        else:
            import subprocess
            subprocess.Popen(["xdg-open",path],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    def poll():
        if not top.winfo_exists():return
        try:
            ok,text,preview=mailbox.get_nowait();change_busy(False)
            if ok:
                status.set("Preview ready." if preview else "Export completed: "+text)
                if preview:
                    if state["preview"]:
                        try:Path(state["preview"]).unlink(missing_ok=True)
                        except OSError:pass
                    state["preview"]=text
                    try:open_media(text)
                    except OSError:status.set("Preview saved: "+text)
            else:status.set(text)
        except queue.Empty:pass
        top.after(150,poll)
    buttons=ttk.Frame(p);buttons.pack(fill="x",pady=3)
    def btn(parent,label,fn):
        b=ttk.Button(parent,text=label,command=fn);b.pack(side="left",padx=2,pady=2);controls.append(b);return b
    for name,fn in (("Apply segment",update),("Split",lambda:timeline.split(selected(),float(vars["split"].get()))),
        ("Merge next",lambda:timeline.merge(selected())),("Replay",lambda:timeline.replay(selected())),("Ramp",ramp),
        ("Delete",lambda:timeline.delete(selected())),("Up",lambda:timeline.move(selected(),-1)),
        ("Down",lambda:timeline.move(selected(),1)),("Undo",timeline.undo),("Redo",timeline.redo)):
        btn(buttons,name,lambda f=fn:action(f))
    row=ttk.Frame(p);row.pack(fill="x")
    for label,fn in (("Add caption",add_caption),("Add sound",add_sound),("Delete cue",remove_cue),
        ("Music…",music),("Clear music",lambda:timeline.change(lambda p:p.pop("music",None))),
        ("Save plan",save),("Open plan",load)):
        btn(row,label,lambda f=fn:action(f))
    exportbar=ttk.Frame(p);exportbar.pack(fill="x",pady=4)
    cb=ttk.Combobox(exportbar,textvariable=aspect,values=list(prod.ASPECTS),state="readonly",width=12);cb.pack(side="left")
    cb.bind("<<ComboboxSelected>>",lambda _:action(lambda:timeline.change(lambda p:p.update(aspect=aspect.get()))))
    btn(exportbar,"Preview video",lambda:start_render(True));btn(exportbar,"Export video",start_render)
    stop=ttk.Button(exportbar,text="Stop",command=lambda:state["cancel"].set(),state="disabled");stop.pack(side="left",padx=2)
    def close():
        if state["busy"]:state["cancel"].set();status.set("Stopping render…");return
        if timeline.past and not messagebox.askyesno("Close edit plan","Close this plan? Save it first if you need to reuse it.",parent=top):return
        top.grab_release();top.destroy()
    ttk.Button(exportbar,text="Close",command=close).pack(side="right")
    ttk.Label(p,textvariable=status,wraplength=950).pack(anchor="w")
    top.protocol("WM_DELETE_WINDOW",close);refresh();top.after(150,poll);return top
