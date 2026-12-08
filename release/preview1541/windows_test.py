import os,sys,json,zipfile,tempfile,importlib.util,hashlib
from pathlib import Path
from unittest.mock import patch
baseline,stable,archive=map(lambda x:Path(x).resolve(),sys.argv[1:])
def load(path,name):
    spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
def hashes(root):
    m=json.loads((root/"package_manifest.json").read_text())
    assert all(hashlib.sha256((root/n).read_bytes()).hexdigest()==h for n,h in m["files"].items())
    return m["version"]
def release(version,pre=False):
    name=f"WEHAT_Studio_v{version}.zip";url=f"https://github.com/WeHaT1337/WeHaT_Studio/releases/download/v{version}/"
    return dict(tag_name="v"+version,prerelease=pre,draft=False,assets=[dict(name=n,browser_download_url=url+n) for n in (name,name+".sha256")])
with tempfile.TemporaryDirectory() as tmp:
    p=Path(tmp);root=p/"app"
    with zipfile.ZipFile(baseline) as z:z.extractall(root)
    # A previously installed release predates the new download. Avoid
    # manufacturing a same-second, same-length Python bytecode cache collision.
    import time
    earlier=time.time()-120
    os.utime(root/"updater.py",(earlier,earlier))
    (root/"user-project.json").write_text("keep")
    u=load(root/"updater.py","preview1_updater")
    v="1.5.1-preview.5"
    def fake_fetch(url,*args):
        return json.dumps(release("1.5.0.4") if url.endswith("/latest") else [release(v,True),release("1.5.1-preview.3",True)]).encode()
    with patch.object(u,"fetch",fake_fetch):
        r=u.check_release();assert r["version"]==v and r["prerelease"]
    s=u.extract_verified(archive,p/"stage",v)
    u.install_files(root,s,v,p/"backup")
    assert hashes(root)==v and (root/"payoff1541.py").is_file()
    new=load(root/"updater.py","preview2_updater")
    assert new.VERSION==v, (new.VERSION,v)
    with patch.object(new,"fetch",fake_fetch):
        assert new.check_release() is None
        assert new.check_release(True)["version"]=="1.5.0.4"
    s=new.extract_verified(stable,p/"stable","1.5.0.4")
    applied=new.install_files(root,s,"1.5.0.4",p/"return",True)
    assert hashes(root)=="1.5.0.4" and not (root/"payoff1541.py").exists() and not (root/"quality151.py").exists() and not (root/"quality152.py").exists() and not (root/"camera154.py").exists() and not (root/"sounds/creator_payoff.wav").exists()
    assert (root/"user-project.json").read_text()=="keep"
    new.rollback(root,p/"return",applied)
    assert hashes(root)==v and (root/"payoff1541.py").is_file()
    print("Preview 3 to Preview 4.1 discovery, install, stable return, and rollback passed")
