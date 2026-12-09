"""Apply the Preview 7 development delta to the verified Preview 6 package."""
from pathlib import Path
import shutil

MODULES = ("editor157.py", "assets157.py", "review157.py")


def apply(root):
    root = Path(root)
    here = Path(__file__).parent
    for name in MODULES:
        shutil.copyfile(here / name, root / name)

    def replace(name, old, new):
        path = root / name
        source = path.read_text(encoding="utf-8")
        if source.count(old) != 1:
            raise ValueError(f"{name}: expected one integration point for {old[:80]!r}")
        path.write_text(source.replace(old, new), encoding="utf-8")

    replace("model_runtime150.py", "quality153,brainrot156,context156", "quality153,editor157,context156")
    replace("model_runtime150.py", "a=brainrot156.rank(a,backend,semantic150.sample_frames",
            "a=editor157.rank(a,backend,semantic150.sample_frames")
    replace("model_runtime150.py", "        for i,row in enumerate(a[\"candidates\"]):\n            if row.get(\"hud_evidence\"):continue # Gameplay announcements are not spoken narration.\n            print(f\"Speech {device.upper()} {i+1}/{len(a['candidates'])}\",flush=True)",
            """        rows=list(a["candidates"])
        if a.get("manual_context"):
            rows.append(a["manual_context"])
        for i,row in enumerate(rows):
            print(f"Speech {device.upper()} {i+1}/{len(rows)}",flush=True)""")
    # Keep optional local speech results for music balance. HUD-bearing footage
    # uses native announcements and does not automatically caption an ASR guess.
    replace("creator150.py", "import os\n", "import os\nimport subprocess\n")
    replace("creator150.py", "import brainrot156\n", "import brainrot156\nimport editor157\nimport assets157\nimport sound1494\nimport review157\n")
    replace("creator150.py", 'DATA=storage145.DATA/"creator150"', '''DATA=storage145.DATA/"creator150"
ASSET_DIRECTORY=DATA/"asset-directory.json"

def asset_directory():
    try:
        path=json.loads(ASSET_DIRECTORY.read_text(encoding="utf-8"))
        return path if isinstance(path,str) else ""
    except (OSError,ValueError):
        return ""
''')
    replace("creator150.py", '''    if profile in ("brainrot","funny"):
        c=brainrot156.apply(c,candidate,a,b,profile)
    if candidate.get("speech") and not c["captions"]:caption150.apply_speech(c,candidate["speech"],b-a)
    return c''', '''    library=assets157.index(asset_directory(),sound1494.load_library()[0]) if candidate.get("story") else []
    c=editor157.apply(c,candidate,a,b,profile,library)
    if candidate.get("speech") and not c["captions"] and not candidate.get("hud_evidence") and not candidate.get("verified_counter_events"):
        caption150.apply_speech(c,candidate["speech"],b-a)
    if any(row.get("auto_reaction") for row in json.loads(c["visual_effects"])):
        c=editor157.safe_full_frame(c,engine.probe(c["source"]))
    return editor157.suppress_announcement(c)''')
    replace("creator150.py", '    if perspective=="MOBA / Top-down" and (candidate.get("hud_evidence") or candidate.get("verified_counter_events")):',
            '    if perspective=="MOBA / Top-down" and (candidate.get("hud_evidence") or candidate.get("verified_counter_events") or candidate.get("story")):')
    replace("creator150.py", '    edits=quality153.edit_plan(candidate,a,b,profile)',
            '    edits={"captions":[],"sounds":[]} if candidate.get("story") else quality153.edit_plan(candidate,a,b,profile)')
    replace("creator150.py", '                job["state"]="done";job["note"]=note\n',
            '''                meta=engine.probe(cfg["source"])
                _,expected=engine.plan(cfg,meta)
                try:
                    job["render_review"]=review157.inspect(
                        output,expected,meta["audio"] or bool(cfg.get("music") or json.loads(cfg.get("extra_sounds","[]"))),
                        engine.executable("ffmpeg"),engine.executable("ffprobe"),
                    )
                    faults=job["render_review"]["faults"]
                except (ValueError,RuntimeError,OSError,subprocess.SubprocessError) as exc:
                    faults=["Render review could not finish: "+str(exc)[:180]]
                job["state"]="review" if faults else "done"
                job["note"]="; ".join(faults) if faults else note
''')
    replace("creator150.py", '    line("Local speech model",speech,lambda:choose_model(speech))',
            '''    line("Local speech model",speech,lambda:choose_model(speech))
    def choose_assets():
        path=filedialog.askdirectory(parent=top,initialdir=asset_directory() or None)
        if path:
            highlights.atomic_json(ASSET_DIRECTORY,path)
            status.set("Creator media folder saved. Put backing tracks in its Music subfolder.")
    asset_button=ttk.Button(settings,text="Creator media folder…",command=choose_assets)
    asset_button.grid(row=1,column=1,sticky="e",padx=2)
''')
    replace("creator150.py", "    controls=[]", "    controls=[asset_button]")
    replace("creator150.py", 'variable=use_tracking).grid(row=1,column=0,columnspan=2,sticky="w",pady=2)',
            'variable=use_tracking).grid(row=1,column=0,sticky="w",pady=2)')
    replace("camera154.py", '    if not ev or c.get("keep_full_replay"):return c',
            '    if not ev or c.get("keep_full_replay") or c.get("story"):return c')
    replace("camera154.py", '    maximum=max(1,sum(v>0 for v in conf)*.02)',
            '    maximum=math.floor(sum(v>0 for v in conf)*.02+1e-9)')
    replace("camera154.py", 'max(safe,key=lambda p:(-len(p[2]),p[4].get("enemy_bar_fit_percent",0)))',
            'max(safe,key=lambda p:(p[4].get("enemy_bar_fit_percent") or 0,-len(p[2])))')
    replace("camera154.py", "    if len(flags)>max(1,sum(v>0 for v in conf)*.02):",
            "    if len(flags)>maximum:")
    replace("camera154.py", '    death=next((float(e["t"])-a for e in (candidate or {}).get("verified_counter_events",[]) if e["kind"]=="death" and e.get("precise")),None)',
            '''    evidence=candidate or {}
    events=evidence.get("story_events") or evidence.get("verified_counter_events",[])
    death=next((float(e["t"])-a for e in events if e["kind"]=="death" and e.get("precise") and a<float(e["t"])<b),None)''')
    replace("brainrot156.py", '    return r.get("kind")=="Media overlay" and Path(r.get("path","")).name.startswith("br_cat_")',
            '    return r.get("kind")=="Media overlay" and (r.get("auto_reaction") or Path(r.get("path","")).name.startswith("br_cat_"))')
    replace("brainrot156.py", "            hh=size*1080/1920",
            '            hh=size if r.get("auto_reaction") else size*1080/1920')
    replace("brainrot156.py", '                        s=prev["size"];hh2=s*1080/1920',
            '                        s=prev["size"];hh2=s if prev.get("auto_reaction") else s*1080/1920')
    replace("brainrot156.py", '''                stem=Path(r["path"]).stem.rsplit("_",1)[0]
                found["path"]=str(ROOT/"assets"/(stem+("_l.png" if x<.5 else "_r.png")))''',
            '''                if not r.get("auto_reaction"):
                    stem=Path(r["path"]).stem.rsplit("_",1)[0]
                    found["path"]=str(ROOT/"assets"/(stem+("_l.png" if x<.5 else "_r.png")))''')
    replace("visual150.py", '            v["path"]=str(p.resolve())',
            '''            v["path"]=str(p.resolve())
            if r.get("auto_reaction") is True:v["auto_reaction"]=True''')

    for name in ("studio.py", "updater.py", "release_preflight.py", "changelog_ui.py",
                 "START_HERE.txt", "tracking_ui140.py", "ai_beta1.py"):
        path = root / name
        path.write_text(path.read_text(encoding="utf-8").replace("1.5.1-preview.6", "1.5.1-preview.7"), encoding="utf-8")
    for path in root.glob("*.py"):
        compile(path.read_bytes(), str(path), "exec")
