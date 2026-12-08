"""Integrate preview 3 with the exact published preview 2 package."""
from pathlib import Path
import shutil,sys
def apply(root):
    root=Path(root)
    here=Path(__file__).parent
    for n in ("quality153.py","sounds153.py","update153.py"):
        shutil.copyfile(here/n,root/n)
    sys.path.insert(0,str(here))
    import sounds153
    sounds153.install(root/"sounds")
    def edit(n,a,b):
        p=root/n;s=p.read_text(encoding="utf-8")
        assert s.count(a)==1,(n,a[:100],s.count(a))
        p.write_text(s.replace(a,b,1),encoding="utf-8")
    def section(n,a,b,new):
        p=root/n;s=p.read_text(encoding="utf-8");i=s.index(a);j=s.index(b,i)
        p.write_text(s[:i]+new+s[j:],encoding="utf-8")
    edit("quality152.py",'def hud_frames(path,start,end,ffmpeg="ffmpeg",cancel=lambda:False):','def hud_frames(path,start,end,ffmpeg="ffmpeg",cancel=lambda:False,rate=1):')
    edit("quality152.py",'vf="fps=1,crop=', 'if rate not in (1,4):raise ValueError("Unsupported HUD sample rate")\n    vf=f"fps={rate},crop=')
    edit("quality152.py","t=start+i+.5;i+=1","t=start+(i+.5)/rate;i+=1")
    edit("model_runtime150.py","    import semantic150,retention150,quality151,quality152","    import semantic150,retention150,quality151,quality152,quality153")
    edit("model_runtime150.py","a=quality152.rank(a,backend,semantic150.sample_frames", "a=quality153.rank(a,backend,semantic150.sample_frames")
    section("model_runtime150.py",'    if data["speech"]:\n','    highlights.atomic_json(output,a)', '''    if data["speech"]:
        device="cuda" if a.get("vision_backend",data["device"])=="cuda" else "cpu"
        for i,row in enumerate(a["candidates"]):
            if row.get("hud_evidence"):continue # Gameplay announcements are not spoken narration.
            print(f"Speech {device.upper()} {i+1}/{len(a['candidates'])}",flush=True)
            try:
                row["speech"]=semantic150.transcribe_words(a["source"],row["start"],row["end"],data["speech"],ffmpeg,device=device)
                row["speech_backend"]=device
            except Exception as exc:
                row["speech_error"]=str(exc)[:180]
                if device=="cuda":
                    device="cpu"
                    print("Speech CUDA unavailable; using CPU",flush=True)
                    try:
                        row["speech"]=semantic150.transcribe_words(a["source"],row["start"],row["end"],data["speech"],ffmpeg,device="cpu")
                        row["speech_backend"]="cpu fallback"
                    except Exception as fallback:row["speech_fallback_error"]=str(fallback)[:180]
''')
    edit("semantic150.py",'raw=subprocess.check_output([ffmpeg,"-nostdin","-v","error","-ss",str(t),"-i",str(path),',
         'raw=subprocess.check_output([ffmpeg,"-nostdin","-v","error","-threads","2","-filter_threads","1","-ss",str(t),"-i",str(path),')
    edit("semantic150.py",'model=WhisperModel(str(p),device=device,compute_type="int8" if device=="cpu" else "float16",local_files_only=True)',
         'model=WhisperModel(str(p),device=device,compute_type="int8" if device=="cpu" else "float16",local_files_only=True,cpu_threads=4,num_workers=1)')
    edit("highlights.py","         progress=lambda stage, fraction: None, cancel=lambda: False):","         progress=lambda stage, fraction: None, cancel=lambda: False, hardware=False):")
    edit("highlights.py",'    base = [ffmpeg, "-nostdin", "-v", "error", "-i", str(path)]',
         '    base = [ffmpeg, "-nostdin", "-v", "error", "-threads", "4", "-filter_threads", "2", "-i", str(path)]\n    video_base=base[:1]+["-hwaccel","cuda"]+base[1:] if hardware else base')
    edit("highlights.py",'    video = base + ["-map", "0:v:0"','    video = video_base + ["-map", "0:v:0"')
    edit("highlights.py",'            progress("video", min(1.0, i / rate / duration))','            progress("Video NVDEC" if hardware else "Video CPU (4 threads)", min(1.0, i / rate / duration))')
    edit("highlights.py","            cancel=lambda:False):\n    if rate not in (1,2,4):","            cancel=lambda:False, hardware=False):\n    if rate not in (1,2,4):")
    edit("highlights.py",'    if not cached:\n        samples = scan(path,duration,has_audio,rate,ffmpeg,progress,cancel)',
         '''    backend="cached"
    if not cached:
        backend="nvdec" if hardware else "cpu"
        try:
            samples = scan(path,duration,has_audio,rate,ffmpeg,progress,cancel,hardware=hardware)
        except (RuntimeError,ValueError):
            if not hardware:raise
            if cancel():raise InterruptedError("Cancelled")
            backend="cpu fallback";progress("NVIDIA decode unavailable; CPU fallback",0)
            samples = scan(path,duration,has_audio,rate,ffmpeg,progress,cancel,hardware=False)''')
    edit("highlights.py",'"profile":profile,"sample_rate":rate,"cached":cached,','"profile":profile,"sample_rate":rate,"cached":cached,"scan_backend":backend,')
    edit("shorts_engine.py","BUILTINS.update({'FAHHH (recreated)'","from sounds153 import ASSETS as CREATOR_EFFECTS\nBUILTINS.update(CREATOR_EFFECTS)\nBUILTINS.update({'FAHHH (recreated)'")
    edit("creator150.py","import quality152","import quality152\nimport quality153")
    section("creator150.py",'    if candidate.get("hud_evidence") and profile!="clean":','    return c\n\ndef discover(','''    edits=quality153.edit_plan(candidate,a,b,profile)
    c["captions"]="\\n".join(f"{x:.3f} | {y:.3f} | {text}" for x,y,text in edits["captions"] if y-x>=.08)
    c["extra_sounds"]=json.dumps(edits["sounds"])
    if candidate.get("hud_evidence"):
        # Keep the scoreboard and native announcement area clear of our captions.
        c["caption_position"]="Bottom"
        # The payoff audio is enough; don't zoom into an already cropped HUD.
    elif quality151.sound_events(candidate):
        c["visual_effects"]=json.dumps(visual150.automatic(candidate,a,b-a,profile))
    if candidate.get("speech") and not c["captions"]:caption150.apply_speech(c,candidate["speech"],b-a)
''')
    edit("creator150.py",'rate,ffmpeg,ffprobe,lambda stage,p:progress(stage,p),cancel)',
         'rate,ffmpeg,ffprobe,lambda stage,p:progress(stage,p),cancel,hardware=bool((model_runtime150.configured() or {}).get("device")=="cuda"))')
    edit("creator150.py",'    if perspective:opt["profile"]=perspective',
         '''    if perspective:opt["profile"]=perspective
    if perspective=="MOBA / Top-down" and opt["mode"] in ("SAM 2.1 (box)","SAM 2.1 + detector"):
        # Reuse existing recovery mechanisms, keeping the strict automatic apply gate.
        opt.update(auto_recovery=True,backfill=True,league_dense_gallery=True,localized_bridge=True)''')
    edit("creator150.py",'        out=tracking140.apply_config(cfg,result)\n        return out,"Camera path accepted by existing tracking checks"',
         '''        out=tracking140.apply_config(cfg,result)
        out["mode"]="Fill / crop"
        note="Camera path accepted by existing tracking checks"
        if perspective=="MOBA / Top-down" and candidate.get("hud_evidence"):
            import hud141,hud147
            try:
                region=hud147.detect_score(cfg["source"],float(cfg["start"]),float(cfg["end"]),meta["width"],meta["height"],engine.executable("ffmpeg"))
                if region:
                    regions=[region]
                    if candidate["hud_evidence"].get("banner_count"):regions.append(hud141.preset(hud141.ANNOUNCEMENT,meta["width"],meta["height"]))
                    out["hud_overlays"]=json.dumps(hud141.parse(regions));note+="; source HUD layout fitted"
                else:note+="; HUD fit unavailable (not guessed)"
            except (ValueError,RuntimeError,ImportError,OSError) as exc:note+="; HUD fit failed: "+str(exc)[:80]
        return out,note''')
    edit("creator150.py",'        if not state["result"] or len(state["result"])!=1:status.set("Analyze one short recording first.");return',
         '''        paths=state["paths"] or ([path.get()] if Path(path.get()).is_file() else [])
        if len(paths)!=1 or not Path(paths[0]).is_file():status.set("Choose one replay clip first.");return
        if not state["result"] or len(state["result"])!=1 or Path(state["result"][0]["source"]).resolve()!=Path(paths[0]).resolve() or signature(paths[0])!=state["result"][0]["signature"]:
            try:
                d,_=highlights.probe(paths[0],engine.executable("ffprobe"))
                if not 5<=d<=quality152.SHORT_LIMIT:raise ValueError("Choose a 5–90 second replay clip.")
                pro=profile.get();m=model.get();sp=speech.get();r=int(rate.get())
            except Exception as exc:status.set(str(exc));return
            state["result"]=None;state["rows"]=[];tree.delete(*tree.get_children())
            start_worker(lambda c,e:discover_many(paths,pro,1,r,m,sp,e,c.is_set),"manual-scan")
            return''')
    section("creator150.py",'        try:\n            analysis,candidate=rows[0]\n','    def batch():','''        try:
            analysis,candidate=rows[0]
            if signature(analysis["source"])!=analysis["signature"]:raise ValueError("Recording changed; analyze again.")
            cfg=prepare_config(app.config_data(),analysis,candidate)
            options=app.tracking.options() if use_tracking.get() else None
            def prepare(c,e):
                out,note=(prepare_camera(cfg,candidate,options,c,lambda p:e("Preparing smart camera",p/100)) if options is not None
                          else (cfg,"Full-frame draft; smart tracking disabled"))
                if c.is_set():raise InterruptedError("Cancelled")
                return out,note
            start_worker(prepare,"editor")
        except Exception as exc:status.set(str(exc))
''')
    edit("creator150.py",'                if k=="scan":','                if k in ("scan","manual-scan"):')
    edit("creator150.py",'                    status.set(f"{len(state[\'rows\'])} candidates; {sum(len(a.get(\'rejected\',[])) for a in v)} rejected. Save AI diagnostics for model outputs and HUD readings.")',
         '''                    status.set(f"{len(state['rows'])} candidates; {sum(len(a.get('rejected',[])) for a in v)} rejected. Save AI diagnostics for model outputs and HUD readings.")
                    if k=="manual-scan":manual_clip()
                elif k=="editor":
                    change_busy(False);cfg,note=v
                    try:
                        app.recovery.safe_flush();app.recovery.new_session()
                        app.restore(cfg);app.record_history()
                        app.status.set(note+". Review draft before export.")
                        close();return
                    except Exception as exc:status.set(str(exc))''')
    edit("creator150.py",'("Edit full clip",manual_clip)','("Edit full replay clip",manual_clip)')
    edit("studio.py","import updater\n","import updater\nimport update153\n")
    section("studio.py",'                        warning=("This is an experimental pre-release.','                            self.download_update(data)',
         '''                        self.update_status.set(title+": "+data["version"])
                        if update153.confirm(self,data,updater.VERSION):
''')
    edit("studio.py","                self.update_checking=False;self.busy=False;self.bar.stop()",
         "                self.update_checking=False;self.busy=False;self.bar.stop()\n                window=getattr(self,'update_progress_window',None)\n                if window is not None and window.winfo_exists():window.destroy()")
    edit("studio.py","        for b in (self.preview_button,self.draft_button,self.export_button):b.config(state='disabled')\n        def worker():\n            try:self.update_results.put(('downloaded',",
         "        for b in (self.preview_button,self.draft_button,self.export_button):b.config(state='disabled')\n        self.update_progress_window=update153.progress(self,release)\n        def worker():\n            try:self.update_results.put(('downloaded',")
    for n in ("studio.py","updater.py","release_preflight.py","changelog_ui.py","START_HERE.txt","tracking_ui140.py","ai_beta1.py"):
        p=root/n;s=p.read_text(encoding="utf-8");p.write_text(s.replace("1.5.1-preview.2","1.5.1-preview.3"),encoding="utf-8")
    for p in root.glob("*.py"):compile(p.read_bytes(),str(p),"exec")
if __name__=="__main__":apply(sys.argv[1])
