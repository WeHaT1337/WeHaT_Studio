"""Build the 1.2.7 release from the signed-off 1.2.6.6 baseline and reviewed sources."""
import hashlib, json, zipfile, sys, tempfile, subprocess
from pathlib import Path
BASE='1.2.6.6';VERSION='1.2.7'
DEV=Path(__file__).resolve().parents[1]/'development'/'v1.2.7'
def sha(b):return hashlib.sha256(b).hexdigest()
def build(source,out):
    source=Path(source).resolve();out=Path(out).resolve()
    assert sha(source.read_bytes())==source.with_name(source.name+'.sha256').read_text().split()[0]
    with zipfile.ZipFile(source) as z:
        raw=z.read('package_manifest.json')
        assert sha(raw)=='6cb1d9465474596e203af2671a7c23cef5687fa7a73376b8b10f8e97b5887b77'
        m=json.loads(raw);assert m['version']==BASE
        assert set(z.namelist())==set(m['files'])|{'package_manifest.json'}
        d={n:z.read(n) for n in m['files']};assert all(sha(d[n])==h for n,h in m['files'].items())
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)/'stage';root.mkdir()
        for name,b in d.items():
            dest=root/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(b)
        (root/'package_manifest.json').write_bytes(raw)
        subprocess.run([sys.executable,str(DEV/'integrate_dev.py'),str(root)],check=True)
        for name in ('visual_controls.py','preview_player.py','drag_drop.py','editing_workflow.py'):
            (root/name).write_bytes((DEV/name).read_text(encoding='utf-8').encode('utf-8'))
        subprocess.run([sys.executable,str(DEV/'finish127.py'),str(root)],check=True)
        for name in ('studio.py','changelog_ui.py'):
            p=root/name;p.write_bytes(p.read_text(encoding='utf-8').encode('utf-8'))
        names=set(d)|{'visual_controls.py','preview_player.py','drag_drop.py','editing_workflow.py','sounds/blip.wav','sounds/power.wav','sounds/click.wav'}
        d={name:(root/name).read_bytes() for name in names}
    checked={
        'studio.py':'b09159f071eab0713dbf353b6756cf05274a9d43daebda4a2cfb6d79d28bc252',
        'studio_theme.py':'6262695abdc84b37a7ef3e957803406ba515918ed6ed2728c17b12519f62b6cd',
        'ui_polish.py':'3c548f03caf1f24a39cf58098db2e0de1468c482b44dc514a8bad54e7eca7c68',
        'channel_presets.py':'f8d36ef39009114e3676c35daaf83704b9b803cf590746d08d7764da50d6c512',
        'changelog_ui.py':'533825ddd564b64c942f7e823255b3389f299aa056ea0d2f33e3c4cd2da9b202',
        'editing_workflow.py':'782b4f233f5b1fa45c08a122238a6a9a7c818b980ec933e5338e85ecc87b53e1',
        'visual_controls.py':'1bd0d9918b25a9831833b11f8b182d0a5f61c7ca5d68ca21aa977df4ee2915f4',
        'preview_player.py':'8bec2b4a2c6b8353dbbc2d5b6d3297ac6de177c8b69450398d87b291f4ad3f53',
        'drag_drop.py':'d78c21a314a894948a5e53128aa740cf0b92ad7260a3b57142231bf4164d165b',
        'shorts_engine.py':'ff9eb7d00f17e9c6d25fb913f590b2a3592f21614db4c12b891ef9bb907b71af',
        'updater.py':'a1213a14b3470b8dfd6c8878427bc085e8841b15b6d9d7675b66e8b8b65dd363'}
    for n,h in checked.items():assert sha(d[n])==h,(n,sha(d[n]),h)
    for n,b in d.items():
        if n.endswith(('.py','.pyw')):compile(b,n,'exec')
    d['package_manifest.json']=json.dumps({'version':VERSION,'files':{n:sha(b) for n,b in sorted(d.items())}},indent=2).encode()
    out.mkdir(parents=True,exist_ok=True);p=out/f'WEHAT_Studio_v{VERSION}.zip'
    with zipfile.ZipFile(p,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for n,b in sorted(d.items()):
            info=zipfile.ZipInfo(n,(2026,12,4,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;z.writestr(info,b,compresslevel=9)
    p.with_name(p.name+'.sha256').write_text(f'{sha(p.read_bytes())}  {p.name}\n',encoding='ascii')
    print(p,sha(d['package_manifest.json']))
if __name__=='__main__':build(sys.argv[1],sys.argv[2])
