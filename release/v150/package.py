"""Package the exact validated integration artifact; only text documentation changes."""
from pathlib import Path
import hashlib,json,zipfile,sys,re
VERSION="1.5.0"
BASE_HASH="8b8e05f81c01eed1d6eebc151f5e27e6ce44a2a880816dc86af42dd5bc9e8ca5"
MANIFEST_HASH="3fd8705ecd0a118f888c9d5fbe1b1b097a5b1a855cd5b44cad12b457fb969c11"
MANIFEST="package_manifest.json"
NAME="WEHAT_Studio_v"+VERSION+".zip"
def sha(b):return hashlib.sha256(b).hexdigest()
def build(source,dist,baseline):
    source,dist,baseline=map(Path,(source,dist,baseline))
    assert sha(baseline.read_bytes())==BASE_HASH
    raw=(source/MANIFEST).read_bytes()
    assert sha(raw)==MANIFEST_HASH,"Integration manifest does not match verified build"
    old=json.loads(raw);assert old["version"]==VERSION and len(old["files"])==99
    f={n:(source/n).read_bytes() for n in old["files"]}
    assert all(sha(f[n])==h for n,h in old["files"].items())
    def change(n,fn):f[n]=fn(f[n].decode("utf-8")).encode("utf-8")
    def changelog(s):
        s=s.replace("1.5.0 — Highlight discovery and creator engine (internal verification)","1.5.0 — Highlight Discovery & Creator Engine",1)
        s=s.replace("Four staged CC0 recreated meme sounds","Four built-in recreated meme sounds with provider-stated CC0 provenance",1)
        s=s.replace("- Development verification only. Semantic accuracy, native Windows, real long footage, asset listening review and remaining roadmap features are not release-certified.","- Linux and Windows integration checks, native updater rollback and separate CPU model inference passed. Semantic quality, long gameplay quality and fresh GPU inference still require validation. Automatic hook rewriting, narrative rearrangement and seamless looping are not included.",1)
        for a,b in (("League of Legends","MOBA"),("League","MOBA"),("Roblox","third-person"),("Minecraft","first-person"),("Zeri","reference character"),("Vayne","reference character")):
            s=re.sub(r"\b"+re.escape(a)+r"\b",b,s,flags=re.I)
        return s
    def readme(s):
        s=s.replace("No third-party meme recordings are bundled.","Four recreated meme effects are bundled with provider-stated CC0 provenance; original viral recordings are not bundled.")
        s=s.replace("Internal integration verification package, not a published stable update. See sounds/meme-license.json for candidate sound provenance.","See sounds/meme-license.json for sound provenance.")
        return s+"""
## Creator workspace (1.5.0)
Open Clip > Discover highlights. Choose one or more original recordings and a creator style.
Use Analyze recordings to review the candidates, or Analyze and render automatically to produce
local drafts. Save your channel style if desired. Set up AI (NVIDIA) or Set up AI (CPU) explicitly
once to install the separate pinned local vision and speech models (internet required and at least
15 GiB free space). Without those models, scanning ranks activity instead of understanding events.
Review every result before upload. Timed visual memes are available in Clip. Advanced timeline
uses a separate full-frame/center-crop renderer and does not preserve main-editor smart-camera/HUD paths.

Windows updater, GUI and renderer smoke tests passed. CPU model inference passed on test fixtures.
Real long gameplay quality, semantic classification, exact OCR, GPU performance, automatic
hook rewriting, narrative rearrangement and seamless looping are not established or not included.
"""
    def start(s):
        s=s.replace("WEHAT STUDIO 1.5.0 — INTELLIGENT AUDIO & AUTOMATION","WEHAT STUDIO 1.5.0 — HIGHLIGHT DISCOVERY & CREATOR ENGINE",1)
        return s+"""
New: Clip > Discover highlights. Choose recordings and a style, then Analyze recordings
or Analyze and render automatically. Optional Set up AI (NVIDIA/CPU) installs local models
once with explicit confirmation; allow at least 15 GiB free disk space. Inspect all outputs.
Clip also contains Timed visual memes and Advanced timeline (separate full-frame renderer).
"""
    change("README.md",readme);change("CHANGELOG.txt",changelog);change("START_HERE.txt",start)
    hashes={n:sha(b) for n,b in sorted(f.items())}
    assert {n for n in hashes if hashes[n]!=old["files"][n]}=={"README.md","CHANGELOG.txt","START_HERE.txt"}
    for n,b in f.items():
        if n.endswith((".py",".pyw")):compile(b,n,"exec")
    f[MANIFEST]=json.dumps({"version":VERSION,"files":hashes},indent=2).encode()
    dist.mkdir(parents=True,exist_ok=True)
    target=dist/NAME
    with zipfile.ZipFile(target,"w",compression=zipfile.ZIP_STORED) as z:
        for n in sorted(hashes)+[MANIFEST]:
            info=zipfile.ZipInfo(n,(2026,12,6,17,0,0));info.create_system=3;info.external_attr=0o600<<16
            z.writestr(info,f[n],compress_type=zipfile.ZIP_STORED)
    digest=sha(target.read_bytes())
    (dist/(NAME+".sha256")).write_text(f"{digest}  {NAME}\n",encoding="ascii")
    # Verify final package with the exact currently published updater.
    import tempfile,importlib.util
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)
        with zipfile.ZipFile(baseline) as z:z.extractall(p/"baseline")
        spec=importlib.util.spec_from_file_location("stable_updater",p/"baseline/updater.py")
        updater=importlib.util.module_from_spec(spec);spec.loader.exec_module(updater)
        stage=updater.extract_verified(target,p/"stage",VERSION)
        assert all(sha((stage/n).read_bytes())==h for n,h in hashes.items())
        applied=updater.install_files(p/"baseline",stage,VERSION,p/"backup")
        assert all(sha((p/"baseline"/n).read_bytes())==h for n,h in hashes.items())
        updater.rollback(p/"baseline",p/"backup",applied)
        old_manifest=json.loads((p/"baseline"/MANIFEST).read_bytes())
        assert old_manifest["version"]=="1.4.9.5"
        assert all(sha((p/"baseline"/n).read_bytes())==h for n,h in old_manifest["files"].items())
    print("Final package, checksum, exact application code and updater rollback verified",digest,flush=True)
if __name__=="__main__":build(*sys.argv[1:])
