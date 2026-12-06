import json,sys,tempfile,zipfile
from pathlib import Path
base,new=map(lambda x:Path(x).resolve(),sys.argv[1:])
with tempfile.TemporaryDirectory() as d:
    p=Path(d);root=p/"old"
    with zipfile.ZipFile(base) as z:z.extractall(root)
    sys.path.insert(0,str(root))
    import updater
    old=json.loads((root/"package_manifest.json").read_text())
    stage=updater.extract_verified(new,p/"stage","1.5.0.1")
    incoming=json.loads((stage/"package_manifest.json").read_text())
    (root/"user-project.json").write_text("keep")
    applied=updater.install_files(root,stage,"1.5.0.1",p/"backup")
    assert (root/"user-project.json").read_text()=="keep"
    assert all(updater.digest(root/n)==h for n,h in incoming["files"].items())
    updater.rollback(root,p/"backup",applied)
    assert all(updater.digest(root/n)==h for n,h in old["files"].items())
    print("Upgrade and exact rollback verified")
