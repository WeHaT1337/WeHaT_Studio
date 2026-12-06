"""Isolated package, upgrade, rollback and Tk construction smoke test."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import zipfile

app_path=Path(sys.argv[1]).resolve()
baseline=Path(sys.argv[2]).resolve()
assert hashlib.sha256(baseline.read_bytes()).hexdigest()=="8b8e05f81c01eed1d6eebc151f5e27e6ce44a2a880816dc86af42dd5bc9e8ca5"
m=json.loads((app_path/"package_manifest.json").read_text(encoding="utf-8"))
assert m["version"]=="1.5.0"
with tempfile.TemporaryDirectory() as d:
    p=Path(d);install=p/"installed"
    with zipfile.ZipFile(baseline) as z:z.extractall(install)
    sys.path.insert(0,str(install))
    import updater
    old=json.loads((install/"package_manifest.json").read_text(encoding="utf-8"))
    archive=p/"new.zip"
    with zipfile.ZipFile(archive,"w",zipfile.ZIP_DEFLATED) as z:
        for n,h in sorted(m["files"].items()):
            assert hashlib.sha256((app_path/n).read_bytes()).hexdigest()==h,n
            z.write(app_path/n,n)
        z.write(app_path/"package_manifest.json","package_manifest.json")
    stage=updater.extract_verified(archive,p/"stage","1.5.0")
    (install/"user-project.json").write_text("preserve",encoding="utf-8")
    applied=updater.install_files(install,stage,"1.5.0",p/"backup")
    assert all(updater.digest(install/n)==h for n,h in m["files"].items())
    assert (install/"user-project.json").read_text(encoding="utf-8")=="preserve"
    updater.rollback(install,p/"backup",applied)
    assert all(updater.digest(install/n)==h for n,h in old["files"].items())
    assert json.loads((install/"package_manifest.json").read_text(encoding="utf-8"))["version"]=="1.4.9.5"
    assert not (install/"creator150.py").exists()
    sys.path.pop(0)
    del sys.modules["updater"]
print("Verified exact baseline upgrade, user file preservation, and rollback")
os.environ["WEHAT_UPDATE_TEST"]="1"
with tempfile.TemporaryDirectory() as home:
    os.environ["LOCALAPPDATA"]=home
    sys.path.insert(0,str(app_path))
    import studio, creator150
    app=studio.Studio()
    try:
        app.auto_updates.set(False)
        app.update_idletasks()
        window=creator150.open_workspace(app)
        app.update_idletasks()
        assert window.winfo_exists()
        def labels(w):
            out=[]
            try:out.append(str(w.cget("text")))
            except Exception:pass
            for child in w.winfo_children():out.extend(labels(child))
            return out
        assert "Analyze and render automatically" in labels(window)
        window.grab_release()
        window.destroy()
        print("Main editor and Creator workspace opened successfully")
    finally:app.destroy()
