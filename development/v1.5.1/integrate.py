"""Apply development-only outcome review to a copy of the stable application."""
from pathlib import Path
import shutil,sys
def apply(root):
    root=Path(root)
    shutil.copyfile(Path(__file__).with_name("quality151.py"),root/"quality151.py")
    def edit(n,a,b):
        p=root/n;s=p.read_text(encoding="utf-8")
        assert s.count(a)==1,(n,a)
        p.write_text(s.replace(a,b,1),encoding="utf-8")
    edit("model_runtime150.py","    import semantic150,retention150","    import semantic150,retention150,quality151")
    edit("model_runtime150.py",'a=semantic150.semantic_rank(a,backend,ffmpeg,limit,lambda i,n:print(f"Vision review {i}/{n}",flush=True))\n            a=retention150.refine(a)',
         'a=quality151.rank(a,backend,semantic150.sample_frames,ffmpeg,limit,lambda i,n:print(f"Outcome review {i}/{n}",flush=True))')
    edit("creator150.py","import caption150","import caption150\nimport quality151")
    edit("creator150.py",'word_caption_data="[]",creator_style=profile,ai_sound_mode="Automatic",','word_caption_data="[]",creator_style=profile,ai_sound_mode="Manual",')
    edit("creator150.py",'for e in sem.get("events",[])\n            if a<=float(e["t"])<b]','for e in quality151.sound_events(candidate)\n            if a<=float(e["t"])<b]')
    edit("creator150.py",'    c["visual_effects"]=json.dumps(visual150.automatic(candidate,a,b-a,profile))',
         '    # No automatic visual effects from unverified model labels.\n    if quality151.sound_events(candidate):c["visual_effects"]=json.dumps(visual150.automatic(candidate,a,b-a,profile))')
    edit("creator150.py",'    if model_dir or speech_model:\n        analysis=model_runtime150.review(analysis,model_dir,speech_model,ffmpeg,count,progress,cancel)',
         '    if model_dir or speech_model:\n        analysis=model_runtime150.review(analysis,model_dir,speech_model,ffmpeg,count,progress,cancel)\n    if not model_dir:analysis["manual_review_only"]=True')
    edit("creator150.py",'            template=app.config_data()\n            options=app.tracking.options() if use_tracking.get() else None',
         '            if not m:status.set("Automatic rendering requires a local vision model; activity-only results need manual review.");return\n            template=app.config_data()\n            options=app.tracking.options() if use_tracking.get() else None')
    edit("creator150.py",'status.set(f"{len(state[\'rows\'])} candidates across {len(v)} recordings; review before export. "+("All scans cached." if all(a["cached"] for a in v) else "Scan complete."))',
         'status.set(f"{len(state[\'rows\'])} candidates; {sum(len(a.get(\'rejected\',[])) for a in v)} rejected by outcome review. Requested count is a maximum, not a quota.")')
    for n in ("quality151.py","creator150.py","model_runtime150.py"):compile((root/n).read_bytes(),n,"exec")
if __name__=="__main__":apply(sys.argv[1])
