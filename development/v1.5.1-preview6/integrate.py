from pathlib import Path
import shutil,sys
def apply(root,cache):
    root=Path(root);here=Path(__file__).parent
    for n in ("brainrot156.py","context156.py"):shutil.copyfile(here/n,root/n)
    sys.path.insert(0,str(here))
    import assets156
    assets156.install(root,cache)
    def edit(n,a,b):
        p=root/n;s=p.read_text(encoding="utf-8");assert s.count(a)==1,(n,a[:100],s.count(a));p.write_text(s.replace(a,b,1),encoding="utf-8")
    edit("model_runtime150.py","    import semantic150,retention150,quality151,quality152,quality153","    import semantic150,retention150,quality151,quality152,quality153,brainrot156,context156")
    edit("model_runtime150.py","a=semantic150.seed_candidates(a,backend,ffmpeg","a=context156.seed_candidates(a,backend,ffmpeg")
    edit("model_runtime150.py","a=quality153.rank(a,backend,semantic150.sample_frames","a=brainrot156.rank(a,backend,semantic150.sample_frames")
    edit("creator150.py","import payoff1541","import payoff1541\nimport brainrot156")
    edit("creator150.py",'        c=payoff1541.prepare(c,candidate,a,b,profile)','        # Do not duplicate the original game announcement. Competitive styles\n        # keep the native payoff; Brainrot receives its own reaction plan below.\n        c=brainrot156.remove_unreviewed_title(c)')
    edit("creator150.py",'    if candidate.get("speech") and not c["captions"]:caption150.apply_speech(c,candidate["speech"],b-a)',
         '''    if profile in ("brainrot","funny"):
        c=brainrot156.apply(c,candidate,a,b,profile)
    if candidate.get("speech") and not c["captions"]:caption150.apply_speech(c,candidate["speech"],b-a)''')
    edit("camera154.py","import highlights,tracking140,tracker132,framing_beta64,combat_beta65,league_beta6,payoff1541","import highlights,tracking140,tracker132,framing_beta64,combat_beta65,league_beta6,payoff1541,brainrot156")
    edit("camera154.py","    cfg,result=payoff1541.camera_treatment(cfg,result)","    cfg,result=brainrot156.place(cfg,result)\n    cfg,result=payoff1541.camera_treatment(cfg,result)")
    edit("shorts_engine.py","BUILTINS.update(CREATOR_EFFECTS)","BUILTINS.update(CREATOR_EFFECTS)\nBUILTINS.update({'Brainrot laugh':'br_laugh.wav','Brainrot giggle':'br_giggle.wav'})")
    # Treat explicit death as distinct from elimination, never infer it from motion.
    edit("quality151.py",'OUTCOMES={"outplay","elimination","escape","failure","unexpected","funny_mistake"}','OUTCOMES={"outplay","elimination","escape","failure","death","unexpected","funny_mistake"}')
    p=root/"quality151.py";s=p.read_text(encoding="utf-8").replace("outplay|elimination|escape|failure|unexpected|funny_mistake","outplay|elimination|escape|failure|death|unexpected|funny_mistake")
    s=s.replace("An ordinary elimination without an interesting setup or payoff is ordinary.","An ordinary elimination without an interesting setup or payoff is ordinary. A visibly failed jump, fall, defeat or respawn can be a comic highlight. Distinguish the player-controlled avatar dying from an enemy being eliminated; require visible evidence.")
    s=s.replace('("failure","unexpected","funny_mistake")','("failure","death","unexpected","funny_mistake")')
    p.write_text(s,encoding="utf-8")
    # Manual replay retains the full duration and the seed computed at its actual start.
    edit("creator150.py",'        if analysis["candidates"]:\n            # Preserve the whole clip and reuse only existing, reviewed event suggestions.','        if analysis.get("manual_context"):\n            candidate=copy.deepcopy(analysis["manual_context"])\n        elif analysis["candidates"]:\n            # Preserve the whole clip and reuse only existing, reviewed event suggestions.')
    edit("creator150.py",'\n    if perspective=="MOBA / Top-down" and candidate.get("hud_evidence"):', '\n    if perspective=="MOBA / Top-down" and (candidate.get("hud_evidence") or candidate.get("verified_counter_events")):')
    edit("creator150.py",'            out,metrics=camera154.camera(cfg,meta,cancel,progress,engine.executable("ffmpeg"))','            out,metrics=camera154.camera(cfg,meta,cancel,progress,engine.executable("ffmpeg"),candidate=candidate)')
    edit("creator150.py",'        out=tracking140.apply_config(cfg,result)\n        out["mode"]="Fill / crop"','        if not result.get("uncertain"):\n            cfg,result=brainrot156.place(cfg,result)\n        out=tracking140.apply_config(cfg,result)\n        out["mode"]="Fill / crop"')
    # If personal-bar geometry fails, try the existing configured detector
    # or a verified subject seed, without accepting an uncertain camera path.
    edit("creator150.py",'            return cfg,"Automatic camera failed: "+str(exc)[:180]', '            if cancel.is_set():raise InterruptedError("Cancelled")\n            candidate["geometry_failure"]=str(exc)[:180]')
    edit("creator150.py",'        if opt["mode"]=="SAM 2.1 (box)" and opt.get("model") and abs(float(seed.get("time",-1))-float(cfg["start"]))<.02:', '        if (opt["mode"]=="Click to track" or (opt["mode"]=="SAM 2.1 (box)" and opt.get("model"))) and abs(float(seed.get("time",-1))-float(cfg["start"]))<.02:')
    edit("creator150.py",'        if not roi:return cfg,"Full-frame fallback; no verified automatic subject seed or detector"', '        if not roi:return cfg,"Full-frame fallback; no verified automatic subject seed or detector"')
    # Up to 40 middle camera keyframes, but only the automatic top-down planner
    # requests a higher budget. No extra decoder instances for continuous curves.
    edit("combat_beta65.py","    keep={0,len(raw)-1}","    budget=max(22,min(42,int(options.get('keyframe_budget',22))))\n    keep={0,len(raw)-1}")
    edit("combat_beta65.py","len(keep)+2<=22","len(keep)+2<=budget")
    edit("combat_beta65.py","while len(keep)<22:","while len(keep)<budget:")
    edit("shorts_engine.py","if len(cfg.get('focus_points',[]))>20:raise ValueError('Maximum 20 middle focus points per zoom region.')","if len(cfg.get('focus_points',[]))>40:raise ValueError('Maximum 40 middle focus points per zoom region.')")
    edit("studio.py","if len(points)>20:messagebox.showerror('Focus point','Maximum 20 middle keyframes per clip.'","if len(points)>40:messagebox.showerror('Focus point','Maximum 40 middle keyframes per clip.'")
    # Compare full-fill paths, retaining the best observed enemy cue coverage
    # among player-safe paths. No automatic letterbox/blur widening.
    edit("camera154.py",'    opt={"rate":RATE,"zoom":1.12,"combat_min_zoom":1.0,"smoothing":36}\n    points,zoom,flags,curve,extra=combat_beta65.plan(boxes,conf,w,h,opt,duration,observations=enemies,conservative_zoom=False)', '''    choices=[]
    for zoom_factor,smoothing in ((1.12,36),(1.0,55),(1.08,36)):
        opt={"rate":RATE,"zoom":zoom_factor,"combat_min_zoom":1.0,"smoothing":smoothing,"keyframe_budget":42}
        choice=combat_beta65.plan(boxes,conf,w,h,opt,duration,observations=enemies,conservative_zoom=False)
        choices.append(choice)
    maximum=max(1,sum(v>0 for v in conf)*.02)
    safe=[p for p in choices if len(p[2])<=maximum]
    points,zoom,flags,curve,extra=max(safe,key=lambda p:(-len(p[2]),p[4].get("enemy_bar_fit_percent",0))) if safe else min(choices,key=lambda p:len(p[2]))''')
    edit("camera154.py",'def camera(cfg,meta,cancel,progress,ffmpeg):','def camera(cfg,meta,cancel,progress,ffmpeg,candidate=None):')
    edit("camera154.py",'    result=path_from_rows(rows,enemies,w,h,b-a);progress(98)', '''    # Death is an intentional loss of the tracked subject, not a reason to
    # switch to another player. Track pre-death, hold the last verified camera
    # for the short reaction interval. Keep post-death confidence unobserved.
    death=next((float(e["t"])-a for e in (candidate or {}).get("verified_counter_events",[]) if e["kind"]=="death" and e.get("precise")),None)
    if death is not None and 2.5<=death<b-a and b-a-death<=3.5:
        cut=max(2,int((death-.4)*RATE));span=cut/RATE
        result=path_from_rows(rows[:cut],enemies[:cut],w,h,span)
        result["points"][-1][0]=span;result["zoom_curve"][-1][0]=span
        result["points"].append([b-a,*result["points"][-1][1:]])
        result["zoom_curve"].append([b-a,result["zoom_curve"][-1][1]])
        result["duration"]=b-a
        result["boxes"]+=([result["boxes"][-1]]*(len(rows)-cut))
        result["confidence"]+=[0.]*(len(rows)-cut)
        result["camera_review"]["death_hold_seconds"]=round(b-a-span,3)
    else:result=path_from_rows(rows,enemies,w,h,b-a)
    progress(98)''')
    edit("camera154.py",'if not region and candidate.get("hud_evidence"):','if not region and (candidate.get("hud_evidence") or candidate.get("verified_counter_events")):')
    edit("camera154.py",'if region and candidate.get("hud_evidence"):','if region and (candidate.get("hud_evidence") or candidate.get("verified_counter_events")):')
    # Still images start at zero and use the explicit visibility gate. A future
    # timestamp on a still input can make FFmpeg queue earlier full-size frames.
    edit("visual150.py","offset=0 if preview is not None else a","offset=0 if preview is not None or still else a")
    # Keep one terminal keyframe slot available for the intentional death hold.
    p=root/"camera154.py";v=p.read_text(encoding="utf-8");v=v.replace("def path_from_rows(rows,enemies,w,h,duration):","def path_from_rows(rows,enemies,w,h,duration,budget=42):").replace('"keyframe_budget":42','"keyframe_budget":budget').replace('path_from_rows(rows[:cut],enemies[:cut],w,h,span)','path_from_rows(rows[:cut],enemies[:cut],w,h,span,budget=41)');p.write_text(v,encoding="utf-8")
    # Do not reintroduce a duplicate announcement via the generic camera branch.
    edit("creator150.py",'                    if candidate["hud_evidence"].get("banner_count"):regions.append(hud141.preset(hud141.ANNOUNCEMENT,meta["width"],meta["height"]))','                    # Keep the scoreboard only; never duplicate the native announcement.')
    # Small entrance movement within the already-reviewed placement margin;
    # still previews use the same local animation clock.
    edit("visual150.py",'            filters.append(label+layer+f"overlay=x=\'{x}\':y=\'{y}\':enable=\'{enabled}\':eof_action={\'repeat\' if still else \'pass\'}:repeatlast={1 if still else 0}"+dst)', '''            if still and p.name.startswith("br_cat_"):
                clock=f"{preview-a:.6f}" if preview is not None else f"(t-{a:.6f})"
                # A 2% directional nudge settles in 160 ms; avoids covering combat.
                direction=-1 if r["x"]<.5 else 1
                x=f"max(0,min(main_w-overlay_w,main_w*{r['x']}-overlay_w/2+{direction}*main_w*.018*max(0,1-({clock})/.16)))"
                y=f"max(0,min(main_h-overlay_h,main_h*{r['y']}-overlay_h/2+main_h*.012*sin(18*({clock}))*exp(-7*max(0,{clock}))))"
            filters.append(label+layer+f"overlay=x='{x}':y='{y}':enable='{enabled}':eof_action={'repeat' if still else 'pass'}:repeatlast={1 if still else 0}"+dst)''')
    # Keep manual user edits intact. Original native announcer is not composited again.
    for n in ("studio.py","updater.py","release_preflight.py","changelog_ui.py","START_HERE.txt","tracking_ui140.py","ai_beta1.py"):
        p=root/n;s=p.read_text(encoding="utf-8");p.write_text(s.replace("1.5.1-preview.5","1.5.1-preview.6"),encoding="utf-8")
    for p in root.glob("*.py"):compile(p.read_bytes(),str(p),"exec")
if __name__=="__main__":apply(*sys.argv[1:])
