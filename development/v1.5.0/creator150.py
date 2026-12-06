"""Highlight discovery workspace integrated with the verified Studio renderer.
Model-assisted suggestions remain reviewable. No uploads or automatic publishing.
"""
from __future__ import annotations
import copy
import json
import math
import os
import queue
import threading
import uuid
from pathlib import Path
import tkinter as tk
from tkinter import ttk,filedialog
import highlights
import meme_audio
import semantic150
import visual150
import retention150
import model_runtime150
import caption150
import shorts_engine as engine
import storage145
import channel_presets
import studio_dialogs as dialog

BUILTIN_MEMES={"fahhh":("FAHHH (recreated)","meme_fahhh.wav"),
    "vine-boom":("Vine Boom-style (recreated)","meme_boom.wav"),
    "bruh":("Bruh (recreated)","meme_bruh.wav"),
    "metal-pipe":("Metal pipe (recreated)","meme_pipe.wav")}
STYLES={
    "brainrot":dict(caption_font="Impact",caption_size="76",caption_color="Yellow",caption_animation="Pop",color_look="Vibrant"),
    "funny":dict(caption_font="Impact",caption_size="70",caption_color="White",caption_animation="Pop",color_look="Original"),
    "competitive":dict(caption_font="Arial",caption_size="64",caption_color="White",caption_animation="Fade",color_look="Original"),
    "cinematic":dict(caption_font="Arial",caption_size="54",caption_color="White",caption_animation="Fade",color_look="Soft contrast"),
    "clean":dict(caption_font="Arial",caption_size="54",caption_color="White",caption_animation="None",color_look="Original")}
PERSPECTIVE={"first-person":"First-person","third-person":"Third-person","top-down":"MOBA / Top-down"}
DATA=storage145.DATA/"creator150"

def signature(path):
    p=Path(path).resolve();s=p.stat()
    return [str(p),s.st_size,s.st_mtime_ns,s.st_ctime_ns]

def available_memes():
    return [k for k,(label,name) in BUILTIN_MEMES.items()
            if engine.BUILTINS.get(label)==name and (engine.ROOT/"sounds"/name).is_file()]

def prepare_config(template,analysis,candidate):
    """Preserve export/style preferences but never reuse clip-specific edits."""
    c=copy.deepcopy(template);profile=analysis["profile"]
    a,b=float(candidate["start"]),float(candidate["end"])
    if not 0<=a<b<=float(analysis["duration"])+.001 or b-a>180:
        raise ValueError("Invalid candidate interval")
    c.update(source=analysis["source"],start=f"{a:.6f}",end=f"{b:.6f}",
             preview_time="0",position="50",mode="Full game + blurred background",
             zoom_on=False,slow_on=False,focus_points=[],camera_zoom_curve=[],
             hud_overlays="[]",captions="",hook="",hook_seconds="",builtin="None",
             sfx="",extra_sounds="[]",visual_effects="[]",word_caption_data="[]",creator_style=profile,ai_sound_mode="Automatic",
             caption_position="Top")
    c.update(STYLES[profile])
    # Never carry a soundtrack from an unrelated clip unless the user selects it later.
    c["music"]=""
    sem=candidate.get("semantic",{})
    events=[{**e,"t":float(e["t"])-a} for e in sem.get("events",[])
            if a<=float(e["t"])<b]
    if sem:
        # A reviewed semantic pass, even an abstention, should not be overridden
        # by unrelated generic transient effects.
        c["ai_sound_mode"]="Manual"
        selected=meme_audio.select_effects(events,available_memes(),profile,
            highlights.PROFILES[profile]["max_effects"],b-a)
        c["extra_sounds"]=json.dumps([(e["start"],BUILTIN_MEMES[e["sound"]][0],
            round(100*e["gain"])) for e in selected])
        if profile in ("brainrot","funny","competitive") and sem.get("caption") and events:
            # Put contextual text near the event, not an invented opening promise.
            t=max(0,min(b-a-.3,events[0]["t"]))
            end=min(b-a,t+2)
            if end>t:
                txt=sem["caption"].replace("|","/").replace("\n"," ")[:55]
                c["captions"]=f"{t:.3f} | {end:.3f} | {txt}"
    c["visual_effects"]=json.dumps(visual150.automatic(candidate,a,b-a,profile))
    if candidate.get("speech"):caption150.apply_speech(c,candidate["speech"],b-a)
    if profile=="clean":c["ai_sound_mode"]="Manual";c["extra_sounds"]="[]"
    return c

def discover(path,profile,count,rate,model_dir="",speech_model="",progress=lambda *_:None,cancel=lambda:False):
    if not 1<=count<=30:raise ValueError("Choose 1–30 highlights")
    cache=storage145.tracking_directory(DATA/"analysis-cache")
    ffmpeg=engine.executable("ffmpeg");ffprobe=engine.executable("ffprobe")
    sig=signature(path)
    analysis=highlights.analyze(path,cache,profile,min(100,count*3) if model_dir else count,
        rate,ffmpeg,ffprobe,lambda stage,p:progress(stage,p),cancel)
    if model_dir or speech_model:
        analysis=model_runtime150.review(analysis,model_dir,speech_model,ffmpeg,count,progress,cancel)
    if signature(path)!=sig:raise ValueError("Source changed during discovery")
    analysis["signature"]=sig
    return analysis

def prepare_camera(cfg,candidate,options,cancel,progress=lambda _:None):
    """Reuse stable tracking and never silently accept an uncertain path."""
    import tracking140
    meta=engine.probe(cfg["source"]);sem=candidate.get("semantic",{})
    perspective=PERSPECTIVE.get(sem.get("perspective"))
    opt=tracking140.settings(options)
    if perspective:opt["profile"]=perspective
    if not perspective and not options:
        return cfg,"Full-frame fallback; perspective not verified"
    length=float(cfg["end"])-float(cfg["start"])
    cap=max(1,int(tracking140.MAX_SAMPLES/max(.1,length)))
    choices=[r for r in tracking140.RATES if r<=cap and r<=opt["rate"]]
    if not choices:return cfg,"Clip exceeds tracking sample budget"
    opt["rate"]=max(choices)
    roi=None
    if opt["profile"]!="First-person" and opt["mode"] not in ("AI model","SAM 2.1 + detector"):
        seed=candidate.get("subject_seed",{})
        if opt["mode"]=="SAM 2.1 (box)" and opt.get("model") and abs(float(seed.get("time",-1))-float(cfg["start"]))<.02:
            roi=seed.get("box")
        if not roi:return cfg,"Full-frame fallback; no verified automatic subject seed or detector"
    try:
        s=tracking140.spec(cfg["source"],cfg["start"],cfg["end"],meta["width"],meta["height"],opt,roi)
        result,_=tracking140.analyze(s,cancel,progress,preview=False)
        if cancel.is_set():raise InterruptedError("Cancelled")
        out=tracking140.apply_config(cfg,result)
        return out,"Camera path accepted by existing tracking checks"
    except (tracking140.Cancelled,InterruptedError):raise InterruptedError("Cancelled")
    except (ValueError,RuntimeError,ImportError,OSError) as exc:
        if cancel.is_set():raise InterruptedError("Cancelled")
        return cfg,"Full-frame fallback: "+str(exc)[:160]

def saved_profile(channel):
    try:
        data=json.loads((DATA/"channel-profiles.json").read_text(encoding="utf-8"))
        p=data.get(channel,"brainrot")
        return p if p in STYLES else "brainrot"
    except (OSError,ValueError,TypeError,AttributeError):return "brainrot"

def save_profile(channel,profile):
    if profile not in STYLES:raise ValueError("Choose a creator style")
    path=DATA/"channel-profiles.json"
    try:data=json.loads(path.read_text(encoding="utf-8"))
    except (OSError,ValueError):data={}
    if not isinstance(data,dict):data={}
    data[channel]=profile;highlights.atomic_json(path,data)

def discover_many(paths,profile,count,rate,model="",speech="",progress=lambda *_:None,cancel=lambda:False):
    if not 1<=len(paths)<=20:raise ValueError("Choose 1–20 recordings per queue")
    results=[]
    for i,p in enumerate(paths):
        if cancel():raise InterruptedError("Cancelled")
        results.append(discover(p,profile,count,rate,model,speech,
            lambda s,f:progress(f"Recording {i+1}/{len(paths)} · {s}",(i+f)/len(paths)),cancel))
    return results

def create_batch(path,template,analysis,candidates,tracking_options=None):
    if not candidates:raise ValueError("Select candidates")
    if signature(analysis["source"])!=analysis["signature"]:raise ValueError("Source changed")
    path=Path(path)
    folder=channel_presets.export_folder(template["folder"],template["channel"]).resolve()
    folder.mkdir(parents=True,exist_ok=True)
    jobs=[]
    for candidate in candidates:
        cfg=prepare_config(template,analysis,candidate)
        key=uuid.uuid4().hex[:16]
        jobs.append({"id":key,"config":cfg,"candidate":candidate,"state":"approved",
            "output":str(folder/("WEHAT_"+key+".mp4")),"signature":analysis["signature"],
            "tracking_options":copy.deepcopy(tracking_options),"review_required":True})
    highlights.atomic_json(path,{"schema":1,"jobs":jobs})
    return jobs

def create_batch_many(path,template,selections,tracking_options=None):
    import tempfile
    jobs=[]
    with tempfile.TemporaryDirectory(prefix="wehat-queue-") as tmp:
        for i,(analysis,candidates) in enumerate(selections):
            jobs.extend(create_batch(Path(tmp)/f"{i}.json",template,analysis,candidates,tracking_options))
    if not jobs:raise ValueError("Select candidates")
    highlights.atomic_json(path,{"schema":1,"jobs":jobs})
    return jobs

def process_batch(path,cancel,progress=lambda *_:None):
    path=Path(path);data=json.loads(path.read_text(encoding="utf-8"))
    if data.get("schema")!=1:raise ValueError("Invalid batch")
    jobs=data["jobs"];total=len(jobs)
    for i,job in enumerate(jobs):
        if cancel.is_set():break
        if job["state"]=="done":continue
        output=Path(job["output"]);cfg=job["config"]
        if job["state"]=="rendering":
            if output.exists():
                job["state"]="review";job["note"]="Previous render ended before completion was recorded. Inspect existing output."
                highlights.atomic_json(path,data);continue
            job["state"]="approved"
        if job["state"] not in ("approved","failed"):continue
        try:
            if signature(cfg["source"])!=job["signature"]:raise ValueError("Source changed; rediscover highlights")
            job["state"]="rendering";highlights.atomic_json(path,data)
            if job["tracking_options"] is not None:
                cfg,note=prepare_camera(cfg,job["candidate"],job["tracking_options"],cancel,
                    lambda p:progress(f"Camera {i+1}/{total}",p/100))
            else:note="Full-frame draft; smart tracking not selected"
            if cancel.is_set():raise InterruptedError("Cancelled")
            engine.render(cfg,output,progress=lambda p:progress(f"Render {i+1}/{total}",p/100))
            if signature(cfg["source"])!=job["signature"]:
                job["state"]="review";job["note"]="Source changed during render; verify output."
            else:
                job["state"]="done";job["note"]=note
            job["rendered_config"]=cfg
        except InterruptedError:
            job["state"]="approved";highlights.atomic_json(path,data);break
        except Exception as exc:
            job["state"]="failed";job["note"]=str(exc)[:600]
        highlights.atomic_json(path,data)
    return data

def install(app,parent):
    app.combo(parent,8,"Creator style","creator_style",list(STYLES))
    ttk.Button(parent,text="Discover highlights • Creator workspace",style="Primary.TButton",
               command=lambda:open_workspace(app)).grid(row=9,column=0,columnspan=3,sticky="ew",pady=6)
    tools=ttk.Frame(parent);tools.grid(row=10,column=0,columnspan=3,sticky="ew",pady=3)
    import advanced150
    ttk.Button(tools,text="Timed visual memes",command=lambda:visual150.open_editor(app)).pack(side="left",fill="x",expand=True,padx=2)
    ttk.Button(tools,text="Advanced timeline",command=lambda:advanced150.open_editor(app)).pack(side="left",fill="x",expand=True,padx=2)

def open_workspace(app):
    existing=getattr(app,"creator150_window",None)
    if existing is not None and existing.winfo_exists():existing.lift();return existing
    if app.busy:return None
    top=app.creator150_window=tk.Toplevel(app);top.title("WEHAT Studio — Highlight discovery")
    top.transient(app);top.geometry(f"{min(1050,app.winfo_screenwidth()-60)}x{min(700,app.winfo_screenheight()-70)}")
    top.minsize(min(760,app.winfo_screenwidth()-60),min(500,app.winfo_screenheight()-70))
    body=ttk.Frame(top,padding=14);body.pack(fill="both",expand=True)
    top.grab_set()
    path=tk.StringVar(master=top,value=app.vars["source"].get())
    profile=tk.StringVar(master=top,value=saved_profile(app.vars["channel"].get()) if (DATA/"channel-profiles.json").exists() else app.vars["creator_style"].get())
    count=tk.StringVar(master=top,value="10");rate=tk.StringVar(master=top,value="2")
    managed=model_runtime150.configured() or {}
    model=tk.StringVar(master=top,value=managed.get("vision",""));speech=tk.StringVar(master=top,value=managed.get("speech",""))
    use_tracking=tk.BooleanVar(master=top,value=True)
    status=tk.StringVar(master=top,value="Choose a full recording. Results are candidates, not predicted views.")
    state={"result":None,"busy":False,"cancel":threading.Event(),"batch":None,"paths":[],"rows":[]}
    mailbox=queue.Queue()
    def choose_file():
        paths=filedialog.askopenfilenames(parent=top,filetypes=[("Video","*.mp4 *.mkv *.mov *.webm *.avi"),("All files","*.*")])
        if paths:
            state["paths"]=list(paths)
            path.set(paths[0] if len(paths)==1 else f"{len(paths)} recordings selected")
    def choose_model(v):
        p=filedialog.askdirectory(parent=top)
        if p:v.set(p)
    def line(label,var,command):
        row=ttk.Frame(body);row.pack(fill="x",pady=2);ttk.Label(row,text=label,width=19).pack(side="left")
        e=ttk.Entry(row,textvariable=var);e.pack(side="left",fill="x",expand=True)
        ttk.Button(row,text="Browse",command=command).pack(side="right",padx=(4,0));return e
    source_entry=line("Recording(s)",path,choose_file)
    def path_changed(*_):
        if Path(path.get()).is_file():state["paths"]=[path.get()]
        elif path.get()!=f"{len(state['paths'])} recordings selected":state["paths"]=[]
    path.trace_add("write",path_changed)
    settings=ttk.Frame(body);settings.pack(fill="x",pady=5)
    for label,var,values in (("Style",profile,list(STYLES)),("Target clips",count,["5","10","15","20","30"]),
                            ("Scan FPS",rate,["1","2","4"])):
        ttk.Label(settings,text=label).pack(side="left",padx=(0,4))
        ttk.Combobox(settings,textvariable=var,values=values,state="readonly",width=12).pack(side="left",padx=(0,12))
    ttk.Checkbutton(settings,text="Try smart tracking",variable=use_tracking).pack(side="left")
    ttk.Button(settings,text="Save channel style",command=lambda:(save_profile(app.vars["channel"].get(),profile.get()),status.set("Creator style saved for this channel."))).pack(side="left",padx=4)
    line("Local vision model",model,lambda:choose_model(model))
    line("Local speech model",speech,lambda:choose_model(speech))
    ttk.Label(body,text="Optional installed models only. Without them, the scan uses motion/audio salience and does not invent semantic events.",wraplength=850,style="Hint.TLabel").pack(anchor="w",pady=(0,5))
    tree=ttk.Treeview(body,columns=("source","start","end","score","perspective","observation"),show="headings",selectmode="extended",height=9)
    for key,label,w in (("source","Recording",160),("start","Start",75),("end","End",75),("score","Score",55),("perspective","Perspective",110),("observation","Observation / review",280)):
        tree.heading(key,text=label);tree.column(key,width=w,stretch=key=="observation")
    tree.pack(fill="both",expand=True,pady=4)
    bar=ttk.Progressbar(body,maximum=100);bar.pack(fill="x",pady=4)
    ttk.Label(body,textvariable=status,wraplength=900).pack(anchor="w")
    buttons=ttk.Frame(body);buttons.pack(fill="x",pady=6)
    controls=[]
    def change_busy(b):
        state["busy"]=b
        for x in controls:x.configure(state="disabled" if b else "normal")
        stop.configure(state="normal" if b else "disabled")
    def start_worker(fn,kind):
        if state["busy"]:return
        state["cancel"]=threading.Event();cancel=state["cancel"];change_busy(True);bar["value"]=0
        def emit(s,f):mailbox.put(("progress",(s,f)))
        def work():
            try:mailbox.put((kind,fn(cancel,emit)))
            except Exception as exc:mailbox.put(("error",str(exc)))
        threading.Thread(target=work,daemon=True).start()
    def setup_models(device):
        if state["busy"]:return
        if not dialog.confirm(app,"Set up creator AI",
            "Install the separate local creator AI runtime and download pinned vision and speech models? This can use several GB of data and at least 15 GiB of free disk space. Gameplay stays on your computer. Existing tracking setup is not replaced.",action="Install"):return
        start_worker(lambda c,e:model_runtime150.setup(device,c,e),"setup")
    def scan(auto=False):
        p=path.get();pro=profile.get();m=model.get();sp=speech.get()
        try:n=int(count.get());r=int(rate.get())
        except ValueError:status.set("Choose a valid count and scan rate.");return
        paths=state["paths"] or ([p] if Path(p).is_file() else [])
        if not paths or any(not Path(x).is_file() for x in paths):status.set("Choose valid recordings.");return
        if auto:
            if not dialog.confirm(app,"Analyze and render",
                f"Analyze {len(paths)} recording(s) and render up to {n} selected candidates per recording? Review all resulting clips before publishing. Without local vision, selections are activity-based only.",action="Analyze and render"):return
            template=app.config_data()
            options=app.tracking.options() if use_tracking.get() else None
            p=DATA/"batches"/(uuid.uuid4().hex+".json")
            state["batch"]=p
        state["result"]=None;state["rows"]=[];tree.delete(*tree.get_children())
        if auto:
            def work(c,e):
                results=discover_many(paths,pro,n,r,m,sp,e,c.is_set)
                if c.is_set():raise InterruptedError("Cancelled")
                selections=[(a,a["candidates"]) for a in results if a["candidates"]]
                if not selections:raise ValueError("No suitable candidates. Nothing was rendered.")
                create_batch_many(p,template,selections,options)
                return process_batch(p,c,e)
            start_worker(work,"batch")
        else:
            start_worker(lambda c,e:discover_many(paths,pro,n,r,m,sp,e,c.is_set),"scan")
    def selected():
        return [state["rows"][int(i)] for i in tree.selection()]
    def open_editor():
        if state["busy"]:return
        rows=selected()
        if len(rows)!=1:status.set("Select exactly one candidate.");return
        if app.meta and not dialog.confirm(app,"Open candidate","Replace the current editing view with this candidate? Save your project first if needed.",action="Open candidate"):return
        try:
            analysis,candidate=rows[0]
            cfg=prepare_config(app.config_data(),analysis,candidate)
            app.recovery.safe_flush();app.recovery.new_session()
            app.restore(cfg);app.record_history()
            app.status.set("Candidate loaded. Review framing, captions and sounds before final export.")
            close()
        except Exception as exc:status.set(str(exc))
    def batch():
        rows=selected()
        if not rows:status.set("Select one or more candidates.");return
        if not dialog.confirm(app,"Render selected highlights",
            f"Render {len(rows)} selected clips to your current output folder? Outputs remain for review, not automatic uploads.",action="Render"):return
        template=app.config_data();groups={}
        for analysis,candidate in rows:
            key=analysis["source"]
            if key not in groups:groups[key]=(analysis,[])
            groups[key][1].append(candidate)
        selections=copy.deepcopy(list(groups.values()))
        options=app.tracking.options() if use_tracking.get() else None
        p=DATA/"batches"/(uuid.uuid4().hex+".json")
        try:create_batch_many(p,template,selections,options)
        except Exception as exc:status.set(str(exc));return
        state["batch"]=p
        start_worker(lambda c,e:process_batch(p,c,e),"batch")
    def resume():
        p=filedialog.askopenfilename(parent=top,initialdir=str(DATA/"batches"),filetypes=[("Creator batch","*.json")])
        if not p:return
        # Only resume app-owned queues, never arbitrary imported commands.
        path=Path(p).resolve()
        if path.parent!=(DATA/"batches").resolve():status.set("Choose a Studio-created batch.");return
        if not dialog.confirm(app,"Resume batch","Retry unfinished jobs in this batch?",action="Resume"):return
        state["batch"]=path
        start_worker(lambda c,e:process_batch(path,c,e),"batch")
    def close():
        if state["busy"]:
            state["cancel"].set();status.set("Stopping analysis or finishing the current render…");return
        top.grab_release();top.destroy()
    quick=ttk.Frame(body);quick.pack(fill="x",pady=3)
    go=ttk.Button(quick,text="Analyze and render automatically",style="Primary.TButton",command=lambda:scan(True));go.pack(side="left");controls.append(go)
    ttk.Label(quick,text="  Local drafts only — inspect before upload.",style="Hint.TLabel").pack(side="left")
    for label,cb in (("Analyze recordings",scan),("Select all",lambda:tree.selection_set(tree.get_children())),("Open in editor",open_editor),
                     ("Render selected",batch),("Resume batch",resume),("Set up AI (NVIDIA)",lambda:setup_models("cuda")),("Set up AI (CPU)",lambda:setup_models("cpu"))):
        b=ttk.Button(buttons,text=label,command=cb);b.pack(side="left",padx=3);controls.append(b)
    stop=ttk.Button(buttons,text="Stop",command=lambda:state["cancel"].set(),state="disabled");stop.pack(side="left",padx=3)
    ttk.Button(buttons,text="Close",command=close).pack(side="right")
    def poll():
        if not top.winfo_exists():return
        try:
            while True:
                k,v=mailbox.get_nowait()
                if k=="progress":
                    s,f=v;bar["value"]=100*max(0,min(1,f));status.set(s)
                elif k=="scan":
                    state["result"]=v;change_busy(False);state["rows"]=[]
                    for analysis in v:
                        for c in analysis["candidates"]:
                            i=len(state["rows"]);state["rows"].append((analysis,c));sem=c.get("semantic",{})
                            tree.insert("","end",iid=str(i),values=(Path(analysis["source"]).name,f"{c['start']:.2f}",f"{c['end']:.2f}",
                                c.get("editorial_score",c["score"]),sem.get("perspective","unverified"),
                                sem.get("summary",c["reason"])))
                    status.set(f"{len(state['rows'])} candidates across {len(v)} recordings; review before export. "+("All scans cached." if all(a["cached"] for a in v) else "Scan complete."))
                elif k=="setup":
                    change_busy(False)
                    if v:
                        model.set(v["vision"]);speech.set(v["speech"]);status.set("Creator AI installed. Analyze a recording to use the local models.")
                    else:status.set("Creator AI setup could not be verified.")
                elif k=="batch":
                    change_busy(False);jobs=v["jobs"];done=sum(j["state"]=="done" for j in jobs)
                    status.set(f"{done}/{len(jobs)} rendered; inspect outputs and remaining jobs. Queue: {state['batch']}")
                else:change_busy(False);status.set(str(v))
        except queue.Empty:pass
        top.after(100,poll)
    top.protocol("WM_DELETE_WINDOW",close);top.after(100,poll)
    return top
