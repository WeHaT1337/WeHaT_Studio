"""Apply the Preview 8 development delta to the verified Preview 7 package."""
from pathlib import Path
import shutil

MODULES = ("assets158.py", "clap158.py", "effects158.py", "pacing158.py", "editor158.py", "review158.py")
OLD, NEW = "1.5.1-preview.7", "1.5.1-preview.8"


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

    # Preview 7 asked the real sampler for 3 bookend frames, which it refused,
    # so every real story review failed. Synthetic tests used a fake sampler.
    replace("semantic150.py", "count not in (4,6,8,12)", "count not in (3,4,6,8,12)")
    # Director: structured briefs, style-gated devices, 6-25 s pacing.
    replace("model_runtime150.py", "quality153,editor157,context156", "quality153,editor158,context156")
    replace("model_runtime150.py", "a=editor157.rank(a,backend,", "a=editor158.rank(a,backend,")

    # Renderer: speed ramp, comedic silence, music changes, freeze frames.
    replace("shorts_engine.py", "import hud141\n", "import hud141\nimport effects158\n")
    replace("shorts_engine.py", "boundaries={0,d}; ranges={}",
            "boundaries={0,d}|effects158.ramp_bounds(cfg,d,slow); ranges={}")
    replace("shorts_engine.py", "sp=speed if sl else 1; od=(r-l)/sp",
            "sp=speed if sl else effects158.ramp_speed(cfg,d,mid,slow); od=(r-l)/sp")
    replace("shorts_engine.py", "+tags+'[vout]');audio=[]",
            "+effects158.freeze_chain(cfg,duration,30 if draft else 60)+tags+'[vout]');audio=[]")
    replace("shorts_engine.py", "n=len(segments);filters.append(''.join(f'[v{i}]' for i in range(n))+f'concat=n={n}:v=1:a=0[vbase]')",
            "n=len(segments);filters.append(effects158.segment_labels(filters,segments,cfg,float(cfg['end'])-float(cfg['start']))+f'concat=n={n}:v=1:a=0[vbase]')")
    replace("shorts_engine.py", "/100}[game]')", "/100}'+effects158.bed_gate(cfg,duration)+'[game]')")
    replace("shorts_engine.py", ",apad,atrim=duration={duration}[music]');idx+=1;audio.append('[music]')",
            "'+effects158.bed_gate(cfg,duration,True)+f',apad,atrim=duration={duration}[music]');idx+=1;audio.append('[music]')")
    replace("shorts_engine.py", "        sfx=cfg.get('sfx') or",
            "        idx=effects158.add_music_cues(cfg,cmd,filters,audio,idx,duration)\n        sfx=cfg.get('sfx') or")
    replace("shorts_engine.py", "beds=[x for x in audio if x in ('[game]','[music]')]",
            "beds=[x for x in audio if effects158.is_bed(x)]")
    replace("shorts_engine.py", "        fade=quality.audio_fade(cfg,duration)\n",
            "        mixed,idx=effects158.freeze_audio(cfg,filters,cmd,'[aout]',idx,duration)\n"
            "        total=duration+effects158.extra_duration(cfg,duration)\n"
            "        fade=quality.audio_fade(cfg,total)\n")
    replace("shorts_engine.py", "aresample=48000,apad,atrim=duration={duration}' if cfg.get('audio_normalize')",
            "aresample=48000,apad,atrim=duration={total}' if cfg.get('audio_normalize')")
    replace("shorts_engine.py", "if normalization or fade:filters.append('[aout]'+",
            "if normalization or fade:filters.append(mixed+")
    replace("shorts_engine.py", "'[afinal]' if fade or normalization else '[aout]','-t',str(duration)]",
            "'[afinal]' if fade or normalization else mixed,'-t',str(total)]")

    # Visual devices: chroma-keyed overlays and full-screen cutaways.
    replace("visual150.py", "import payoff1541\n", "import payoff1541\nimport effects158\n")
    replace("visual150.py", '"Media overlay",payoff1541.KIND)', '"Media overlay","Cutaway",payoff1541.KIND)')
    replace("visual150.py", '        if kind=="Media overlay":\n            p=Path(r.get("path",""))',
            '        if kind in ("Media overlay","Cutaway"):\n            p=Path(r.get("path",""))')
    replace("visual150.py", '            if r.get("auto_reaction") is True:v["auto_reaction"]=True',
            '            if r.get("auto_reaction") is True:v["auto_reaction"]=True\n            effects158.overlay_options(v,r)')
    replace("visual150.py",
            'filters.append(f"[{idx}:v:0]setpts=PTS-STARTPTS+{offset:.6f}/TB,scale={width}:{height}:force_original_aspect_ratio=decrease:force_divisible_by=2,format=rgba{layer}")',
            'filters.append(effects158.media_layer(r,idx,offset,width,height,layer))')

    # Camera: keep the projected player/enemy track for the render reviewer.
    replace("camera154.py", "    cfg,result=payoff1541.camera_treatment(cfg,result)\n",
            """    cfg,result=payoff1541.camera_treatment(cfg,result)
    rate=result["sample_rate"]
    result["camera_review"]["track"]=[[round(i/rate,3),*(round(v,4) for v in brainrot156.projected(result,i/rate,box))]
        for i,box in enumerate(result["boxes"]) if result["confidence"][i]>0]
    result["camera_review"]["enemy_track"]=[[round(t,3),*(round(v,4) for v in brainrot156.projected(result,t,box))]
        for t,box in result.get("enemy_cues",[])]
""")

    # Creator: semantic index, asset history, rendered review with one revision.
    replace("creator150.py", "import editor157\n", "import editor157\nimport editor158\nimport assets158\nimport clap158\nimport effects158\nimport review158\n")
    replace("creator150.py", 'ASSET_DIRECTORY=DATA/"asset-directory.json"\n', '''ASSET_DIRECTORY=DATA/"asset-directory.json"
ASSET_HISTORY=DATA/"asset-history.json"
ASSET_FEATURES=DATA/"asset-features.json"
BATCH_RECENT=[]
_EMBEDDER=[]

def embedder():
    if not _EMBEDDER:_EMBEDDER.append(clap158.load(DATA,engine.executable("ffmpeg")))
    return _EMBEDDER[0]

def assets_used(cfg):
    paths=[]
    try:
        paths+=[n[5:] for _,n,_ in json.loads(cfg.get("extra_sounds","[]") or "[]") if str(n).startswith("file:")]
        paths+=[r["path"] for r in json.loads(cfg.get("visual_effects","[]") or "[]") if r.get("path") and r.get("auto_device")]
        paths+=[r["sound"] for r in json.loads(cfg.get("freeze_frames","[]") or "[]") if r.get("sound")]
        paths+=[r["path"] for r in json.loads(cfg.get("music_cues","[]") or "[]")]
    except (ValueError,TypeError,KeyError):pass
    if cfg.get("music"):paths.append(cfg["music"])
    return paths

def recent_assets():
    try:
        rows=json.loads(ASSET_HISTORY.read_text(encoding="utf-8"))
        return [p for p in rows if isinstance(p,str)][-12:] if isinstance(rows,list) else []
    except (OSError,ValueError):return []

def remember_assets(cfg):
    used=assets_used(cfg)
    if used:highlights.atomic_json(ASSET_HISTORY,(recent_assets()+used)[-40:])

def review_render(cfg,job,output,note,history,progress=lambda *_:None,i=0,total=1):
    """Review the rendered vertical video; revise once, otherwise hold for review."""
    meta=engine.probe(cfg["source"]);ffmpeg=engine.executable("ffmpeg");ffprobe=engine.executable("ffprobe")
    camera=(job["candidate"].get("camera_preparation") or {}).get("camera") or {}
    story=job["candidate"].get("story")
    def check(c):
        expected=effects158.rendered_duration(c,meta,engine.plan)
        audio=meta["audio"] or bool(c.get("music") or json.loads(c.get("extra_sounds","[]")))
        at=None
        if story and story["anchor"].get("precise"):
            clip=float(c["end"])-float(c["start"])
            at=effects158.output_time(c,clip,float(story["anchor"]["t"])-float(c["start"]))+.08
        return review158.inspect(output,c,meta,expected,audio,ffmpeg,ffprobe,camera,at,history)
    try:
        report=check(cfg)
        if report["faults"]:
            revised,changes=review158.revise(cfg,report)
            if revised is None:
                report["rejected"]=True
                return cfg,report,["Rejected automatically: "+"; ".join(report["faults"])],note
            # The renderer never overwrites; render beside it, then swap.
            draft=Path(output).with_name(Path(output).stem+".revision.mp4")
            draft.unlink(missing_ok=True)
            engine.render(revised,draft,progress=lambda p:progress(f"Revise {i+1}/{total}",p/100))
            os.replace(draft,output)
            second=check(revised);second["revision"]={"changes":changes,"first_faults":report["faults"]}
            cfg,report=revised,second
            if report["faults"]:
                report["rejected"]=True
                return cfg,report,["Rejected after one revision: "+"; ".join(report["faults"])],note
            note+="; revised: "+"; ".join(changes)
        return cfg,report,[],note
    except (ValueError,RuntimeError,OSError,subprocess.SubprocessError) as exc:
        return cfg,{"faults":[]},["Render review could not finish: "+str(exc)[:180]],note
''')
    replace("creator150.py", '''    library=assets157.index(asset_directory(),sound1494.load_library()[0]) if candidate.get("story") else []
    c=editor157.apply(c,candidate,a,b,profile,library)''', '''    library=assets158.index(asset_directory(),sound1494.load_library()[0],ASSET_FEATURES,engine.executable("ffmpeg"),
        engine.executable("ffprobe"),embedder=embedder()) if candidate.get("story") else []
    c=editor158.apply(c,candidate,a,b,profile,library,recent_assets()+BATCH_RECENT,embedder())''')
    replace("creator150.py", '''        cfg=prepare_config(template,analysis,candidate)
        key=uuid.uuid4().hex[:16]''', '''        cfg=prepare_config(template,analysis,candidate)
        BATCH_RECENT.extend(assets_used(cfg))
        key=uuid.uuid4().hex[:16]''')
    replace("creator150.py", '''    highlights.atomic_json(path,{"schema":1,"jobs":jobs})
    return jobs

def create_batch_many''', '''    highlights.atomic_json(path,{"schema":1,"jobs":jobs})
    del BATCH_RECENT[:]
    return jobs

def create_batch_many''')
    replace("creator150.py", '''                meta=engine.probe(cfg["source"])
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
''', '''                history=[assets_used(j.get("rendered_config",{})) for j in jobs[:i] if j["state"]=="done"]
                cfg,job["render_review"],faults,note=review_render(cfg,job,output,note,history,progress,i,total)
                job["state"]="review" if faults else "done"
                job["note"]="; ".join(faults) if faults else note
                if not faults:remember_assets(cfg)
''')
    replace("creator150.py", '''            status.set("Creator media folder saved. Put backing tracks in its Music subfolder.")''',
            '''            status.set("Creator media folder saved. Indexing tags…")
            try:
                lib=assets158.index(path,(),ASSET_FEATURES,engine.executable("ffmpeg"),engine.executable("ffprobe"))
                suggested=assets158.suggest_catalog(lib)
                if suggested:highlights.atomic_json(Path(path)/"catalog.suggested.json",suggested)
                status.set(f"Creator media folder saved: {len(lib)} assets indexed. Review catalog.suggested.json and copy tags you agree with into catalog.json. Put backing tracks in its Music subfolder.")
            except (OSError,ValueError) as exc:
                status.set("Creator media folder saved. Indexing failed: "+str(exc)[:120])''')

    for name in ("studio.py", "updater.py", "release_preflight.py", "changelog_ui.py",
                 "START_HERE.txt", "tracking_ui140.py", "ai_beta1.py"):
        path = root / name
        text = path.read_text(encoding="utf-8")
        if OLD not in text:
            raise ValueError(f"{name}: version string not found")
        path.write_text(text.replace(OLD, NEW), encoding="utf-8")
    for path in root.glob("*.py"):
        compile(path.read_bytes(), str(path), "exec")
