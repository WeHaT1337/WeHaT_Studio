import os,sys,json,zipfile,tempfile,importlib.util
from pathlib import Path
from unittest.mock import patch
base,dist=map(lambda x:Path(x).resolve(),sys.argv[1:])
def load(path,name):
    spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
def hashes(root):
    m=json.loads((root/"package_manifest.json").read_text())
    import hashlib
    assert all(hashlib.sha256((root/n).read_bytes()).hexdigest()==h for n,h in m["files"].items())
    return m["version"]
def release(version,pre=False,draft=False,missing=False):
    name=f"WEHAT_Studio_v{version}.zip";url=f"https://github.com/WeHaT1337/WeHaT_Studio/releases/download/v{version}/"
    return dict(tag_name="v"+version,prerelease=pre,draft=draft,assets=[dict(name=n,browser_download_url=url+n) for n in ([name] if missing else [name,name+".sha256"])])
with tempfile.TemporaryDirectory() as tmp:
    p=Path(tmp);root=p/"app"
    with zipfile.ZipFile(base) as z:z.extractall(root)
    (root/"user-project.json").write_text("keep")
    old=load(root/"updater.py","old_updater")
    stable="1.5.0.4";preview="1.5.1-preview.1"
    def stage(u,v,k):return u.extract_verified(dist/f"WEHAT_Studio_v{v}.zip",p/k,v)
    old.install_files(root,stage(old,stable,"s1"),stable,p/"b1")
    assert hashes(root)==stable
    u=load(root/"updater.py","new_updater")
    assert u.version_tuple(preview)<u.version_tuple("1.5.1")
    assert u.version_tuple(stable)<u.version_tuple(preview)
    def fake_fetch(url,*args):
        return json.dumps(release(stable) if url.endswith("/latest") else [release("1.5.2-preview.1",True,True),release("1.5.3-preview.1",True,missing=True),release(preview,True),release(stable)]).encode()
    with patch.object(u,"fetch",fake_fetch):
        assert u.check_release()["version"]==preview and u.check_release()["prerelease"]
        assert u.check_release(True) is None
    u.install_files(root,stage(u,preview,"s2"),preview,p/"b2")
    assert hashes(root)==preview and (root/"quality151.py").is_file()
    v=load(root/"updater.py","preview_updater")
    with patch.object(v,"fetch",fake_fetch):
        assert v.check_release() is None
        assert v.check_release(True)["return_to_stable"] and v.check_release(True)["version"]==stable
    s=stage(v,stable,"s3")
    try:v.install_files(root,s,stable,p/"refused")
    except ValueError:pass
    else:raise AssertionError("Unexpected implicit downgrade")
    applied=v.install_files(root,s,stable,p/"b3",True)
    assert hashes(root)==stable and not (root/"quality151.py").exists() and (root/"user-project.json").read_text()=="keep"
    v.rollback(root,p/"b3",applied)
    assert hashes(root)==preview and (root/"quality151.py").is_file()
    v.install_files(root,s,stable,p/"b4",True)
    assert hashes(root)==stable and not (root/"quality151.py").exists()
    print("Stable bridge upgrade, preview detection, explicit stable return, preview-only file cleanup, exact rollback and user project preservation passed",flush=True)
