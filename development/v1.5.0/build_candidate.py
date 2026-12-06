"""Assemble a private integration test package; never publish a release."""
from pathlib import Path
import hashlib,json,zipfile,sys
BASE="8b8e05f81c01eed1d6eebc151f5e27e6ce44a2a880816dc86af42dd5bc9e8ca5"
VERSION="1.5.0"
ROOT=Path(__file__).resolve().parent
SOUNDS={
"fahhh":("meme_fahhh.wav","dcd3accb5237f10d912ccfc96595f30cfa67834921df2dbaa4874b4307900d51","3d9ed3a3fe173d66bfa635c29c274a0e1d03f004df9571c1f04234afe84e3283"),
"vine-boom":("meme_boom.wav","b10ba735099f57a7e6ec836f2c03f0ae0d70e85489695bdc953c39dd0d1f7847","bfa271abc097839b9b0be67e0fce632d3ea7529c1e05897241f8cdc3c0a85ab5"),
"bruh":("meme_bruh.wav","964b53ee50e960f9ae011de0ab2002f0dc1f93f82eac8a67897c483eed0f304d","f98dea5c83ffd00da9a593dba009433257ce6d41393f099f034e1e631379f291"),
"metal-pipe":("meme_pipe.wav","304fc2469ee0a371c2c9434e199a92a5252f4f8fb633514726e46d65e4792418","c5eaf656b2ede26da45393eb2e29a505a13c47d124989a4251c91c69bd625189")}
def sha(b):return hashlib.sha256(b).hexdigest()
def build(base,staged,out):
    base=Path(base).read_bytes();staged=Path(staged);out=Path(out)
    if sha(base)!=BASE:raise ValueError("Stable baseline mismatch")
    import io
    with zipfile.ZipFile(io.BytesIO(base)) as z:f={n:z.read(n) for n in z.namelist()}
    old=json.loads(f.pop("package_manifest.json"))
    assert old["version"]=="1.4.9.5" and set(f)==set(old["files"])
    assert all(sha(f[n])==h for n,h in old["files"].items())
    def replace(name,a,b):
        x=f[name].decode("utf-8")
        if x.count(a)!=1:raise ValueError("Expected unique integration anchor: "+name+" "+a[:60])
        f[name]=x.replace(a,b,1).encode()
    for n in ("highlights.py","meme_audio.py","production.py","semantic150.py","creator150.py","visual150.py","advanced150.py","retention150.py","model_runtime150.py","caption150.py"):
        f[n]=(ROOT/n).read_bytes()
    manifest=json.loads((staged/"manifest.json").read_text())
    for key,(name,source_hash,wav_hash) in SOUNDS.items():
        row=manifest["assets"][key];data=(staged/row["file"]).read_bytes()
        if row["source_sha256"]!=source_hash or sha(data)!=wav_hash or row["sha256"]!=wav_hash:
            raise ValueError("Asset changed since review: "+key)
        if not row["license"].startswith("CC0-1.0"):raise ValueError("Asset license mismatch")
        f["sounds/"+name]=data
        row["file"]=name
    f["sounds/meme-license.json"]=json.dumps(manifest,indent=2).encode()
    replace("shorts_engine.py","def executable(name):",
        "BUILTINS.update({'FAHHH (recreated)':'meme_fahhh.wav','Vine Boom-style (recreated)':'meme_boom.wav','Bruh (recreated)':'meme_bruh.wav','Metal pipe (recreated)':'meme_pipe.wav'})\ndef executable(name):")
    replace("studio.py","import workspace144","import workspace144\nimport creator150")
    replace("studio.py","extra_sounds='[]',ai_sound_mode='Automatic')","extra_sounds='[]',ai_sound_mode='Automatic',creator_style='brainrot',visual_effects='[]',word_caption_data='[]')")
    replace("studio.py","workspace143.clip_page(self,self.tabs[0])","workspace143.clip_page(self,self.tabs[0]);creator150.install(self,self.tabs[0])")
    replace("shorts_engine.py","        look=quality.color_filter(cfg)",
        "        import visual150\n        label,idx=visual150.apply(cfg,filters,cmd,label,idx,duration,t if preview else None)\n        look=quality.color_filter(cfg)")
    replace("studio.py","self.vars['extra_sounds'].set('[]');self.zoom.set(False)", "self.vars['extra_sounds'].set('[]');self.vars['visual_effects'].set('[]');self.vars['word_caption_data'].set('[]');self.zoom.set(False)")
    replace("preview_cache145.py","            values['_sound_inputs']=custom", "            values['_sound_inputs']=custom\n            import visual150\n            media=[]\n            for row in visual150.rows(values.get('visual_effects','[]'),float('inf')):\n                if row.get('path'):\n                    p=Path(row['path']);s=p.stat();media.append((str(p),s.st_size,s.st_mtime_ns,s.st_ctime_ns))\n            values['_visual_inputs']=media")
    replace("shorts_engine.py","        content+=f'Dialogue: 0,{ass_time(s)},{ass_time(e)},Hook,,0,0,0,,'+effect+r'\\N'.join(lines)+'\\n'",
        "        import caption150\n        word_line=caption150.ass_line(cfg,s,e,text)\n        content+=f'Dialogue: 0,{ass_time(s)},{ass_time(e)},Hook,,0,0,0,,'+(word_line if word_line is not None else effect+r'\\N'.join(lines))+'\\n'")
    replace("shorts_engine.py","dict(cfg,caption_animation='None') if preview else cfg","dict(cfg,caption_animation='None',_word_preview=t) if preview else cfg")
    replace("audio1495.py","    return select(candidates,duration,existing)",
        """    style=cfg.get('creator_style','competitive')
    if style=='clean':return []
    if style in ('brainrot','funny'):
        from shorts_engine import BUILTINS
        if BUILTINS.get('Vine Boom-style (recreated)'):
            candidates=[(p,t,'Vine Boom-style (recreated)' if n in ('Heartbeat','Dramatic hit','Bass boom') else n,v) for p,t,n,v in candidates]
    return select(candidates,duration,existing)""")
    # Keep old updater data directories for user preferences, projects and models.
    for name in ("studio.py","updater.py","tracking_ui140.py","ai_beta1.py","changelog_ui.py","release_preflight.py","START_HERE.txt","README.md"):
        if name in f:f[name]=f[name].replace(b"1.4.9.5",VERSION.encode())
    note="""1.5.0 — Highlight discovery and creator engine (internal verification)
- Long-recording motion/audio candidate scan, cached ranking and review workspace.
- Four staged CC0 recreated meme sounds; manual previews and contextual selection foundation.
- Existing camera/export engine integration, creator profiles, one-button analysis and local rendering, and resumable batch review.
- Optional isolated creator AI setup with pinned local models, cancellable inference, conservative event-aware trimming and duplicate detection.\n- Advanced multi-segment timeline with manual trims, replays, freeze frames, speed changes, captions, sound effects, music and aspect presets.\n- Timed visual meme effects and local media overlays; word-active speech captions, per-channel styles and multiple recording queues.
- Development verification only. Semantic accuracy, native Windows, real long footage, asset listening review and remaining roadmap features are not release-certified.

"""
    f["CHANGELOG.txt"]=note.encode()+f["CHANGELOG.txt"]
    f["README.md"]+=b"\n\nInternal integration verification package, not a published stable update. See sounds/meme-license.json for candidate sound provenance.\n"
    for n,b in f.items():
        if n.endswith((".py",".pyw")):compile(b,n,"exec")
    m={"version":VERSION,"files":{n:sha(b) for n,b in sorted(f.items())}}
    f["package_manifest.json"]=json.dumps(m,indent=2).encode()
    out.mkdir(parents=True,exist_ok=True)
    for n,b in f.items():
        p=out/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
    return m
if __name__=="__main__":
    build(*sys.argv[1:])
