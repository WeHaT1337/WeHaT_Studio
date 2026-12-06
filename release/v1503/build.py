from pathlib import Path
import hashlib,json,zipfile,sys
from fixes import patch
VERSION="1.5.0.3"
BASE="d993e90e71ad64d2fc187c2716557654c7f7b08a5cb52d6f74a37322cdbf0ae2"
def sha(b):return hashlib.sha256(b).hexdigest()
def build(archive,out,dist):
    archive,out,dist=map(Path,(archive,out,dist))
    assert sha(archive.read_bytes())==BASE
    with zipfile.ZipFile(archive) as z:
        old=json.loads(z.read("package_manifest.json"))
        assert old["version"]=="1.5.0.2" and set(z.namelist())==set(old["files"])|{"package_manifest.json"}
        f={n:z.read(n) for n in old["files"]}
        assert all(sha(f[n])==h for n,h in old["files"].items())
    patch(f)
    for n in ("studio.py","updater.py","release_preflight.py","changelog_ui.py","START_HERE.txt","tracking_ui140.py","ai_beta1.py"):
        f[n]=f[n].decode("utf-8").replace("1.5.0.2",VERSION).encode()
    f["CHANGELOG.txt"]=("1.5.0.3 — Creator workspace usability\n"
        "- Prevent Windows console popups during recording discovery, frame sampling, speech decoding and advanced timeline rendering.\n"
        "- Reserve space for all Creator actions, split settings into two rows, and add scrollbars to results.\n"
        "- Keep the rounded Studio+ theme, previous resize optimizations, projects and installed AI models.\n\n").encode()+f["CHANGELOG.txt"]
    f["README.md"]+=b"\n1.5.0.3 keeps Creator analysis subprocesses hidden on Windows and reserves space for the action buttons.\n"
    for n,b in f.items():
        if n.endswith((".py",".pyw")):compile(b,n,"exec")
    hashes={n:sha(b) for n,b in sorted(f.items())}
    changed={n for n,h in hashes.items() if h!=old["files"][n]}
    assert changed <= {"highlights.py","semantic150.py","production.py","model_runtime150.py","creator150.py","studio.py","updater.py","release_preflight.py","changelog_ui.py","START_HERE.txt","tracking_ui140.py","ai_beta1.py","CHANGELOG.txt","README.md"},changed
    f["package_manifest.json"]=json.dumps({"version":VERSION,"files":hashes},indent=2).encode()
    out.mkdir(parents=True,exist_ok=True)
    for n,b in f.items():
        p=out/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
    dist.mkdir(parents=True,exist_ok=True)
    name="WEHAT_Studio_v"+VERSION+".zip";target=dist/name
    with zipfile.ZipFile(target,"w",compression=zipfile.ZIP_STORED) as z:
        for n in sorted(hashes)+["package_manifest.json"]:
            info=zipfile.ZipInfo(n,(2026,12,6,17,0,0));info.create_system=3;info.external_attr=0o600<<16
            z.writestr(info,f[n],compress_type=zipfile.ZIP_STORED)
    digest=sha(target.read_bytes())
    (dist/(name+".sha256")).write_text(f"{digest}  {name}\n",encoding="ascii")
    print("Changed files:",sorted(changed));print("Package SHA256:",digest)
if __name__=="__main__":build(*sys.argv[1:])
