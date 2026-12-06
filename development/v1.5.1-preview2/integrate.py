"""Patch exact preview 1 source, keeping stable updater and model environment intact."""
from pathlib import Path
import shutil,sys
def apply(root):
    root=Path(root)
    shutil.copyfile(Path(__file__).with_name("quality152.py"),root/"quality152.py")
    def edit(n,a,b):
        p=root/n;s=p.read_text(encoding="utf-8")
        assert s.count(a)==1,(n,a[:100],s.count(a))
        p.write_text(s.replace(a,b,1),encoding="utf-8")
    edit("model_runtime150.py","    import semantic150,retention150,quality151","    import semantic150,retention150,quality151,quality152")
    edit("model_runtime150.py",'if data["vision"] and a["candidates"]:', 'if data["vision"] and (a["candidates"] or 5<=a["duration"]<=quality152.SHORT_LIMIT):')
    edit("model_runtime150.py","a=quality151.rank(a,backend,semantic150.sample_frames", "a=quality152.rank(a,backend,semantic150.sample_frames")
    edit("model_runtime150.py",'print("Loading local visual model",flush=True)','print("Loading local visual model",flush=True)')
    edit("model_runtime150.py",'        backend=semantic150.LocalVision(data["vision"],data["device"])',
         '        backend=semantic150.LocalVision(data["vision"],data["device"])\n        print("Vision backend: "+backend.device.upper(),flush=True)\n        a["vision_backend"]=backend.device')
    edit("creator150.py","import quality151","import quality151\nimport quality152")
    edit("creator150.py",'count=tk.StringVar(master=top,value="10")','count=tk.StringVar(master=top,value="5")')
    edit("creator150.py",'["5","10","15","20","30"]','["1","2","3","5","10","15","20","30"]')
    edit("creator150.py",'("source","Recording",160),("start","Start",75),("end","End",75),("score","Score",55),("perspective","Perspective",110),("observation","Observation / review",280)',
         '("source","Recording",160),("start","Start",85),("end","End",85),("score","Score",80),("perspective","Perspective",155),("observation","Observation / review",350)')
    edit("creator150.py",'tree.column(key,width=w,stretch=key=="observation")','tree.column(key,width=w,minwidth=w,stretch=key=="observation")')
    edit("creator150.py",'    def selected():\n        return [state["rows"][int(i)] for i in tree.selection()]',
         '''    def selected():
        return [state["rows"][int(i)] for i in tree.selection() if i.isdigit()]
    def diagnostics():
        if not state["result"]:status.set("Analyze a recording first.");return
        target=filedialog.asksaveasfilename(parent=top,defaultextension=".json",initialfile="WEHAT_AI_analysis.json",filetypes=[("AI diagnostics","*.json")])
        if target:
            try:highlights.atomic_json(target,{"schema":2,"analyses":state["result"]});status.set("Saved local AI diagnostic report.")
            except Exception as exc:status.set(str(exc))
    def manual_clip():
        if state["busy"]:return
        if not state["result"] or len(state["result"])!=1:status.set("Analyze one short recording first.");return
        analysis=state["result"][0]
        try:candidate=quality152.manual(analysis)
        except ValueError as exc:status.set(str(exc));return
        if analysis["candidates"]:
            # Preserve the whole clip and reuse only existing, reviewed event suggestions.
            best=analysis["candidates"][0]
            candidate={**best,"start":0.,"end":analysis["duration"],"manual_source":True}
        state["rows"].append((analysis,candidate));i=str(len(state["rows"])-1)
        tree.insert("","end",iid=i,values=(Path(analysis["source"]).name,"0.00",f"{analysis['duration']:.2f}","Manual",
                    candidate.get("semantic",{}).get("perspective","unknown"),"User-selected full clip; review edits"))
        tree.selection_set(i);open_editor()
''')
    edit("creator150.py",'    go=ttk.Button(quick,text="Analyze and render automatically",style="Primary.TButton",command=lambda:scan(True));go.pack(fill="x");controls.append(go)',
         '''    go=ttk.Button(quick,text="Analyze and render automatically",style="Primary.TButton",command=lambda:scan(True));go.pack(fill="x");controls.append(go)
    extra=ttk.Frame(quick);extra.pack(fill="x",pady=(2,0))
    for label,cb in (("Edit full clip",manual_clip),("Save AI diagnostics",diagnostics)):
        b=ttk.Button(extra,text=label,command=cb);b.pack(side="left",fill="x",expand=True,padx=2);controls.append(b)''')
    edit("creator150.py",'                    status.set(f"{len(state[\\'rows\\'])} candidates; {sum(len(a.get(\\'rejected\\',[])) for a in v)} rejected by outcome review. Requested count is a maximum, not a quota.")',
         '''                    for analysis in v:
                        for j,r in enumerate(analysis.get("rejected",[])):
                            tree.insert("","end",iid=f"rejected-{uuid.uuid4().hex}",values=(Path(analysis["source"]).name,
                                f"{r['start']:.2f}",f"{r['end']:.2f}","Rejected","—",r["reason"]))
                    status.set(f"{len(state['rows'])} candidates; {sum(len(a.get('rejected',[])) for a in v)} rejected. Save AI diagnostics for model outputs and HUD readings.")''')
    edit("creator150.py",'    c["music"]=""','''    c["music"]=""
    if candidate.get("hud_evidence") and profile!="clean":
        ev=candidate["hud_evidence"];t=max(0,min(b-a-.3,float(ev["payoff"])-a))
        if ev["kills"]>=2:c["captions"]=f"{t:.3f} | {min(b-a,t+2):.3f} | {ev['kills']} IN A ROW"''')
    # Preserve existing preview fallback behavior; no unverified audio or camera.
    for n in ("quality152.py","creator150.py","model_runtime150.py"):compile((root/n).read_bytes(),n,"exec")
if __name__=="__main__":apply(sys.argv[1])
