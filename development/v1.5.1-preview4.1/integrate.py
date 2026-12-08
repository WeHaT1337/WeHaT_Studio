from pathlib import Path
import shutil,sys
def apply(root):
    root=Path(root);shutil.copyfile(Path(__file__).with_name("payoff1541.py"),root/"payoff1541.py")
    def edit(n,a,b):
        p=root/n;s=p.read_text(encoding="utf-8");assert s.count(a)==1,(n,a[:100],s.count(a))
        p.write_text(s.replace(a,b,1),encoding="utf-8")
    edit("creator150.py","import camera154","import camera154\nimport payoff1541")
    edit("creator150.py","        # The payoff audio is enough; don't zoom into an already cropped HUD.",'        c=payoff1541.prepare(c,candidate,a,b,profile)')
    edit("camera154.py","import highlights,tracking140,tracker132,framing_beta64,combat_beta65,league_beta6","import highlights,tracking140,tracker132,framing_beta64,combat_beta65,league_beta6,payoff1541")
    edit("camera154.py",'"confidence":conf,"boxes":boxes,"sample_rate":RATE,"analysis_resolution":[w,h],"frames":len(rows),','"confidence":conf,"boxes":boxes,"sample_rate":RATE,"analysis_resolution":[w,h],"frames":len(rows),"enemy_cues":extra.get("enemy_cues",[]),')
    edit("camera154.py",'    out=tracking140.apply_config(cfg,result);out["mode"]="Fill / crop"','    cfg,result=payoff1541.camera_treatment(cfg,result)\n    out=tracking140.apply_config(cfg,result);out["mode"]="Fill / crop"')
    edit("camera154.py",'    if candidate.get("hud_evidence",{}).get("banner_count"):\n        regions.append(hud141.preset(hud141.ANNOUNCEMENT,meta["width"],meta["height"]))','    # Creator payoff titles replace raw native announcement crops. Manual HUD options remain available.')
    edit("visual150.py",'KINDS=("Shake","Zoom punch","Monochrome","Focus box","Arrow","Fade in","Fade out","Media overlay")','import payoff1541\nKINDS=("Shake","Zoom punch","Monochrome","Focus box","Arrow","Fade in","Fade out","Media overlay",payoff1541.KIND)')
    edit("visual150.py",'        if kind=="Media overlay":','        if kind==payoff1541.KIND:\n            title=r.get("title","HIGHLIGHT")\n            if title not in payoff1541.TITLES:raise ValueError("Choose a supported payoff title")\n            v["title"]=title\n        if kind=="Media overlay":')
    edit("visual150.py",'        a,b,kind=r["start"],r["end"],r["kind"]','        a,b,kind=r["start"],r["end"],r["kind"]\n        if kind==payoff1541.KIND:continue # render after color correction and subtitles')
    edit("visual150.py",'"size":".25","path":""','"size":".25","path":"","title":"HIGHLIGHT"')
    edit("visual150.py",'    ttk.Entry(controls,textvariable=variables["path"]).grid(row=3,column=0,columnspan=4,sticky="ew",pady=6)','    ttk.Entry(controls,textvariable=variables["path"]).grid(row=3,column=0,columnspan=4,sticky="ew",pady=6)\n    ttk.Label(controls,text="Payoff title").grid(row=4,column=0,sticky="w")\n    ttk.Combobox(controls,textvariable=variables["title"],values=payoff1541.TITLES,state="readonly",width=18).grid(row=4,column=1,columnspan=3,sticky="ew")')
    edit("visual150.py",'for k,v in variables.items():v.set(str(r.get(k,"")))','for k,v in variables.items():v.set(str(r.get(k,"HIGHLIGHT" if k=="title" else "")))')
    edit("shorts_engine.py","        if preview:\n            filters.append(label+'scale=540:960:flags=lanczos[vout]');cmd+=","        import payoff1541\n        if payoff1541.ass(tmp,visual150.rows(cfg.get('visual_effects','[]'),duration),t if preview else None):\n            filters.append(label+'ass=payoff.ass[vpayoff]');label='[vpayoff]'\n        if preview:\n            filters.append(label+'scale=540:960:flags=lanczos[vout]');cmd+=")
    for n in ("studio.py","updater.py","release_preflight.py","changelog_ui.py","START_HERE.txt","tracking_ui140.py","ai_beta1.py"):
        p=root/n;s=p.read_text(encoding="utf-8");p.write_text(s.replace("1.5.1-preview.4","1.5.1-preview.5"),encoding="utf-8")
    for p in root.glob("*.py"):compile(p.read_bytes(),str(p),"exec")
if __name__=="__main__":apply(sys.argv[1])
