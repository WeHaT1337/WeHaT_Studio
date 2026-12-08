from pathlib import Path
import hashlib,json,zipfile,sys
ROOT=Path(__file__).resolve().parents[2]
BASE="81f3f62c7bad6a7379a8b515721ca570f942df6c33a3372a1d5fafaa5dab7e36"
VERSION="1.5.1-preview.5"
def sha(b):return hashlib.sha256(b).hexdigest()
def build(source,stage,dist):
    source,stage,dist=map(Path,(source,stage,dist));assert sha(source.read_bytes())==BASE
    with zipfile.ZipFile(source) as z:
        old=json.loads(z.read("package_manifest.json"))
        assert old["version"]=="1.5.1-preview.4" and set(z.namelist())==set(old["files"])|{"package_manifest.json"}
        original={n:z.read(n) for n in old["files"]}
        assert all(sha(original[n])==h for n,h in old["files"].items())
    stage.mkdir(parents=True,exist_ok=True);dist.mkdir(parents=True,exist_ok=True)
    for n,b in original.items():
        p=stage/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
    sys.path.insert(0,str(ROOT/"development/v1.5.1-preview4.1"))
    import integrate
    integrate.apply(stage)
    notes=Path(__file__).with_name("NOTES.md").read_text(encoding="utf-8")
    p=stage/"CHANGELOG.txt";p.write_text(VERSION+" — Preview 4.1 / Payoff presentation\n"+notes+"\n\n"+p.read_text(encoding="utf-8"),encoding="utf-8")
    names=sorted(set(original)|{"payoff1541.py"})
    f={n:(stage/n).read_bytes() for n in names}
    f["package_manifest.json"]=json.dumps({"version":VERSION,"files":{n:sha(b) for n,b in f.items()}},indent=2).encode()
    (stage/"package_manifest.json").write_bytes(f["package_manifest.json"])
    name="WEHAT_Studio_v"+VERSION+".zip";archive=dist/name
    with zipfile.ZipFile(archive,"w",compression=zipfile.ZIP_STORED) as z:
        for n in sorted(f):
            info=zipfile.ZipInfo(n,(2026,12,8,9,0,0));info.create_system=3;info.external_attr=0o600<<16
            z.writestr(info,f[n],compress_type=zipfile.ZIP_STORED)
    (dist/(name+".sha256")).write_text(f"{sha(archive.read_bytes())}  {name}\n",encoding="ascii")
    print(VERSION,sha(archive.read_bytes()),flush=True)
if __name__=="__main__":build(*sys.argv[1:])
