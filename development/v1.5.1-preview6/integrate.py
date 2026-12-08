from pathlib import Path
import shutil,sys
def apply(root,cache):
    root=Path(root);here=Path(__file__).parent
    shutil.copyfile(here/"brainrot156.py",root/"brainrot156.py")
    sys.path.insert(0,str(here))
    import assets156
    assets156.install(root,cache)
    def edit(n,a,b):
        p=root/n;s=p.read_text(encoding="utf-8");assert s.count(a)==1,(n,a[:100],s.count(a));p.write_text(s.replace(a,b,1),encoding="utf-8")
    edit("model_runtime150.py","    import semantic150,retention150,quality151,quality152,quality153","    import semantic150,retention150,quality151,quality152,quality153,brainrot156")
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
    # Keep manual user edits intact. Original native announcer is not composited again.
    for n in ("studio.py","updater.py","release_preflight.py","changelog_ui.py","START_HERE.txt","tracking_ui140.py","ai_beta1.py"):
        p=root/n;s=p.read_text(encoding="utf-8");p.write_text(s.replace("1.5.1-preview.5","1.5.1-preview.6"),encoding="utf-8")
    for p in root.glob("*.py"):compile(p.read_bytes(),str(p),"exec")
if __name__=="__main__":apply(*sys.argv[1:])
