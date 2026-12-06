from pathlib import Path
import hashlib,json,zipfile,sys
from channel_patch import patch
ROOT=Path(__file__).resolve().parents[2]
BASE="c52b04cee9afc49ee4765978f98a728f834e85cc5c24d4617eee74b733e356f9"
def sha(b):return hashlib.sha256(b).hexdigest()
def build(source,stage,dist):
    source,stage,dist=map(Path,(source,stage,dist))
    assert sha(source.read_bytes())==BASE
    with zipfile.ZipFile(source) as z:
        old=json.loads(z.read("package_manifest.json"))
        assert old["version"]=="1.5.0.3" and set(z.namelist())==set(old["files"])|{"package_manifest.json"}
        original={n:z.read(n) for n in old["files"]}
        assert all(sha(original[n])==h for n,h in old["files"].items())
    dist.mkdir(parents=True,exist_ok=True)
    for version,preview in [("1.5.0.4",False),("1.5.1-preview.1",True)]:
        root=stage/version;root.mkdir(parents=True,exist_ok=True)
        for n,b in original.items():
            p=root/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
        patch(root,version)
        if preview:
            sys.path.insert(0,str(ROOT/"development/v1.5.1"))
            import integrate
            integrate.apply(root)
        message=("Experimental outcome-first creator review. Reject ordinary activity; require a visible player outcome and a second timing review. Scores are heuristic. Suppress unverified meme and visual effects; filter generic captions. Automatic tracking/HUD and scoreboard handling remain unfinished. Real gameplay quality is not yet validated." if preview else "Optional pre-release discovery, explicit warning and confirmation, and return-to-stable control for preview installations. No creator model changes.")
        p=root/"CHANGELOG.txt";p.write_text(f"{version} — {'Quality First preview' if preview else 'Optional release channel'}\n- {message}\n\n"+p.read_text(encoding="utf-8"),encoding="utf-8")
        p=root/"README.md";p.write_text(p.read_text(encoding="utf-8")+f"\n{version}: {message}\n",encoding="utf-8")
        names=sorted(set(original)|({"quality151.py"} if preview else set()))
        f={n:(root/n).read_bytes() for n in names}
        for n,b in f.items():
            if n.endswith((".py",".pyw")):compile(b,n,"exec")
        f["package_manifest.json"]=json.dumps({"version":version,"files":{n:sha(b) for n,b in f.items()}},indent=2).encode()
        (root/"package_manifest.json").write_bytes(f["package_manifest.json"])
        name="WEHAT_Studio_v"+version+".zip";archive=dist/name
        with zipfile.ZipFile(archive,"w",compression=zipfile.ZIP_STORED) as z:
            for n in sorted(f):
                info=zipfile.ZipInfo(n,(2026,12,6,18,0,0));info.create_system=3;info.external_attr=0o600<<16
                z.writestr(info,f[n],compress_type=zipfile.ZIP_STORED)
        (dist/(name+".sha256")).write_text(f"{sha(archive.read_bytes())}  {name}\n",encoding="ascii")
        print(version,sha(archive.read_bytes()),flush=True)
if __name__=="__main__":build(*sys.argv[1:])
