"""Restore the original rounded controls using opaque, precomposited tiles."""
from pathlib import Path
import hashlib,json,zipfile,sys
VERSION="1.5.0.2"
BASE="134de73448d34f6d88b12ffcc72065b48dc983dddd6721d38e81b19a33990a61"
ORIGINAL="c2c62c98f5757e39fca33d05ff9cd9fd68a91d8c55e3eb0d10aea51ba3b3522d"
def sha(b):return hashlib.sha256(b).hexdigest()
def verified(archive,digest,version):
    assert sha(archive.read_bytes())==digest
    with zipfile.ZipFile(archive) as z:
        old=json.loads(z.read("package_manifest.json"))
        assert old["version"]==version and set(z.namelist())==set(old["files"])|{"package_manifest.json"}
        f={n:z.read(n) for n in old["files"]}
        assert all(sha(f[n])==h for n,h in old["files"].items())
    return f,old
def edit(s,a,b):
    assert s.count(a)==1,a
    return s.replace(a,b,1)
def build(base,original,out,dist):
    base,original,out,dist=map(Path,(base,original,out,dist))
    files,old=verified(base,BASE,"1.5.0.1")
    source,_=verified(original,ORIGINAL,"1.5.0")
    # Keep the hotfix's deferred layouts, preview, progress slot, and all engine code.
    s=source["studio_theme.py"].decode("utf-8")
    s=edit(s,'    big=tk.PhotoImage(master=app,width=256,height=64)',"""    # Compose anti-aliased corners onto the theme background once. All pixels
    # are opaque, enabling the Tk image-copy fast path instead of alpha blending
    # the nine-slice surface on every geometry change.
    opaque=tk.PhotoImage(master=app,width=24,height=24)
    opaque.put(palette(app)['bg'],to=(0,0,24,24))
    opaque.tk.call(str(opaque),'copy',str(small),'-compositingrule','overlay')
    small=opaque
    big=tk.PhotoImage(master=app,width=256,height=64)""")
    files["studio_theme.py"]=s.encode()
    s=source["visual_controls.py"].decode("utf-8")
    s=edit(s,"im=shape_image(app,220,48,9,p['surface'],p['edge']);hover=shape_image(app,220,48,9,p['hover'],p['accent']);app._toolbar_images=(im,hover)","from studio_theme import wide_round\n            im=wide_round(app,p['surface'],p['edge']);hover=wide_round(app,p['hover'],p['accent']);app._toolbar_images=(im,hover)")
    # Each accent has a separate Tk theme: keep cached images alive in
    # app._theme_images through wide_round, not just the current toolbar tuple.
    files["visual_controls.py"]=s.encode()
    for n in ("studio.py","updater.py","release_preflight.py","changelog_ui.py","START_HERE.txt","tracking_ui140.py","ai_beta1.py"):
        files[n]=files[n].decode("utf-8").replace("1.5.0.1",VERSION).encode()
    files["CHANGELOG.txt"]=("1.5.0.2 — Rounded Studio+ rendering\n"
        "- Restore rounded buttons, input fields, tabs and toolbar surfaces.\n"
        "- Pre-composite anti-aliased corners onto the Studio+ background once; stretch opaque tiles rather than alpha blending every redraw.\n"
        "- Retain the previous resize, progress and layout optimizations; no AI model changes or reinstall.\n\n").encode()+files["CHANGELOG.txt"]
    files["README.md"]+=b"\n1.5.0.2 restores rounded Studio+ controls with precomposited opaque tiles.\n"
    for n,b in files.items():
        if n.endswith((".py",".pyw")):compile(b,n,"exec")
    hashes={n:sha(b) for n,b in sorted(files.items())}
    changed={n for n,h in hashes.items() if h!=old["files"][n]}
    assert changed <= {"studio_theme.py","visual_controls.py","studio.py","updater.py","release_preflight.py","changelog_ui.py","START_HERE.txt","tracking_ui140.py","ai_beta1.py","CHANGELOG.txt","README.md"},changed
    files["package_manifest.json"]=json.dumps({"version":VERSION,"files":hashes},indent=2).encode()
    out.mkdir(parents=True,exist_ok=True)
    for n,b in files.items():
        p=out/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
    dist.mkdir(parents=True,exist_ok=True)
    name="WEHAT_Studio_v"+VERSION+".zip";target=dist/name
    with zipfile.ZipFile(target,"w",compression=zipfile.ZIP_STORED) as z:
        for n in sorted(hashes)+["package_manifest.json"]:
            info=zipfile.ZipInfo(n,(2026,12,6,17,0,0));info.create_system=3;info.external_attr=0o600<<16
            z.writestr(info,files[n],compress_type=zipfile.ZIP_STORED)
    digest=sha(target.read_bytes())
    (dist/(name+".sha256")).write_text(f"{digest}  {name}\n",encoding="ascii")
    print("Changed files:",sorted(changed));print("Package SHA256:",digest)
if __name__=="__main__":build(*sys.argv[1:])
