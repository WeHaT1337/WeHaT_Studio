from pathlib import Path
import shutil,sys
def apply(root):
    root=Path(root);shutil.copyfile(Path(__file__).with_name("camera154.py"),root/"camera154.py")
    def edit(n,a,b):
        p=root/n;s=p.read_text(encoding="utf-8")
        assert s.count(a)==1,(n,a[:100],s.count(a))
        p.write_text(s.replace(a,b,1),encoding="utf-8")
    edit("creator150.py","import quality153","import quality153\nimport camera154")
    edit("creator150.py",'    c=copy.deepcopy(template);profile=analysis["profile"]','    c=copy.deepcopy(template);profile=analysis["profile"]\n    candidate=camera154.trimmed(candidate,float(analysis["duration"]))')
    edit("creator150.py",'        c["caption_position"]="Bottom"','        c["caption_position"]="Bottom"\n        c["caption_size"]="70" if profile=="brainrot" else c["caption_size"]')
    edit("creator150.py",'    opt=tracking140.settings(options)\n    if perspective:opt["profile"]=perspective','''    opt=tracking140.settings(options)
    # HUD-confirmed top-down footage can use a locally verified geometric
    # camera independent of a small vision model's initial rectangle.
    if perspective=="MOBA / Top-down" and candidate.get("hud_evidence"):
        try:
            out,metrics=camera154.camera(cfg,meta,cancel,progress,engine.executable("ffmpeg"))
            out,hud=camera154.hud(out,candidate,meta,engine.executable("ffmpeg"))
            candidate["camera_preparation"]={"status":"applied","camera":metrics,"hud":hud}
            return out,f'Auto camera applied; {metrics["estimated_body_fit_percent"]:.1f}% estimated observed body fit; {len(hud["regions"])} HUD regions'
        except (ValueError,RuntimeError,ImportError,OSError) as exc:
            candidate["camera_preparation"]={"status":"failed","reason":str(exc)[:240]}
            return cfg,"Automatic camera failed: "+str(exc)[:180]
    if perspective:opt["profile"]=perspective''')
    edit("creator150.py",'            if cancel.is_set():raise InterruptedError("Cancelled")\n            engine.render(cfg,output','''            if cancel.is_set():raise InterruptedError("Cancelled")
            if job["tracking_options"] is not None and not cfg.get("zoom_on"):
                raise ValueError(note+"; automatic render blocked. Open in editor to review or explicitly disable tracking.")
            engine.render(cfg,output''')
    edit("creator150.py",'            candidate={**best,"start":0.,"end":analysis["duration"],"manual_source":True}','            candidate={**best,"start":0.,"end":analysis["duration"],"manual_source":True,"keep_full_replay":True}')
    edit("creator150.py",'        state["rows"].append((analysis,candidate));i=str(len(state["rows"])-1)','        candidate["keep_full_replay"]=True\n        state["rows"].append((analysis,candidate));i=str(len(state["rows"])-1)')
    edit("creator150.py",'                return out,note\n            start_worker(prepare,"editor")','                return out,note,candidate,options is not None\n            start_worker(prepare,"editor")')
    edit("creator150.py",'                    change_busy(False);cfg,note=v\n                    try:','''                    change_busy(False);cfg,note,candidate,requested=v
                    if requested and not cfg.get("zoom_on"):
                        status.set(note+" — crop not applied.")
                        if not dialog.confirm(app,"Automatic camera needs review",
                            note+". No verified automatic crop was produced. Open an untracked draft for manual correction, or cancel to keep the current editor.",
                            action="Open untracked draft"):continue
                    try:
                        # Preserve camera diagnostics even after the Creator workspace closes.
                        report=DATA/"diagnostics"/("camera-"+uuid.uuid4().hex+".json")
                        highlights.atomic_json(report,{"candidate":candidate,"note":note,"trim":[cfg["start"],cfg["end"]],"camera_applied":bool(cfg.get("zoom_on")),"hud_overlays":json.loads(cfg.get("hud_overlays","[]"))})
''')
    edit("creator150.py",'                        app.status.set(note+". Review draft before export.")','                        app.status.set(note+". Review draft before export. Camera report: "+str(report))')
    # Rebase existing general-purpose subject seed to the actual selected interval:
    # HUD candidates use the guarded geometric path, others keep original times.
    for n in ("studio.py","updater.py","release_preflight.py","changelog_ui.py","START_HERE.txt","tracking_ui140.py","ai_beta1.py"):
        p=root/n;s=p.read_text(encoding="utf-8");p.write_text(s.replace("1.5.1-preview.3","1.5.1-preview.4"),encoding="utf-8")
    for p in root.glob("*.py"):compile(p.read_bytes(),str(p),"exec")
if __name__=="__main__":apply(sys.argv[1])
