from pathlib import Path
import hashlib,json,zipfile,sys
ROOT=Path(__file__).resolve().parents[2]
BASE="8cdc7724c1899fde109d6e7aba53010301e0ff4b51bc103b68ab5698f38e86fc"
VERSION="1.5.1-preview.2"
def sha(b):return hashlib.sha256(b).hexdigest()
def build(source,stage,dist):
    source,stage,dist=map(Path,(source,stage,dist));assert sha(source.read_bytes())==BASE
    with zipfile.ZipFile(source) as z:
        old=json.loads(z.read("package_manifest.json"))
        assert old["version"]=="1.5.1-preview.1" and set(z.namelist())==set(old["files"])|{"package_manifest.json"}
        original={n:z.read(n) for n in old["files"]}
        assert all(sha(original[n])==h for n,h in old["files"].items())
    stage.mkdir(parents=True,exist_ok=True);dist.mkdir(parents=True,exist_ok=True)
    for n,b in original.items():
        p=stage/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
    sys.path.insert(0,str(ROOT/"development/v1.5.1-preview2"))
    import integrate
    integrate.apply(stage)
    for n in ("studio.py","updater.py","release_preflight.py","changelog_ui.py","START_HERE.txt","tracking_ui140.py","ai_beta1.py"):
        p=stage/n;s=p.read_text(encoding="utf-8");p.write_text(s.replace("1.5.1-preview.1",VERSION),encoding="utf-8")
    notes=(Path(__file__).with_name("NOTES.md")).read_text(encoding="utf-8")
    p=stage/"CHANGELOG.txt";p.write_text(VERSION+" — Continuous evidence review\n"+notes+"\n\n"+p.read_text(encoding="utf-8"),encoding="utf-8")
    names=sorted(set(original)|{"quality152.py"})
    f={n:(stage/n).read_bytes() for n in names}
    for n,b in f.items():
        if n.endswith((".py",".pyw")):compile(b,n,"exec")
    f["package_manifest.json"]=json.dumps({"version":VERSION,"files":{n:sha(b) for n,b in f.items()}},indent=2).encode()
    (stage/"package_manifest.json").write_bytes(f["package_manifest.json"])
    name="WEHAT_Studio_v"+VERSION+".zip";archive=dist/name
    with zipfile.ZipFile(archive,"w",compression=zipfile.ZIP_STORED) as z:
        for n in sorted(f):
            info=zipfile.ZipInfo(n,(2026,12,6,18,0,0));info.create_system=3;info.external_attr=0o600<<16
            z.writestr(info,f[n],compress_type=zipfile.ZIP_STORED)
    (dist/(name+".sha256")).write_text(f"{sha(archive.read_bytes())}  {name}\n",encoding="ascii")
    print(VERSION,sha(archive.read_bytes()),flush=True)
if __name__=="__main__":build(*sys.argv[1:])
