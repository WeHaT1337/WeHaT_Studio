import hashlib,json,zipfile,sys
from pathlib import Path
from patch1266 import patch
BASE='1.2.6.5';VERSION='1.2.6.6'
def sha(b):return hashlib.sha256(b).hexdigest()
def build(source,out):
    source=Path(source);out=Path(out)
    assert sha(source.read_bytes())==source.with_name(source.name+'.sha256').read_text().split()[0]
    with zipfile.ZipFile(source) as z:
        raw=z.read('package_manifest.json');assert sha(raw) in ('fb794cf297d5c938a86be82eaf9bc97152de8a95bdf61988069841246e9a835d')
        m=json.loads(raw);assert m['version']==BASE
        assert set(z.namelist())==set(m['files'])|{'package_manifest.json'}
        d={n:z.read(n) for n in m['files']};assert all(sha(d[n])==h for n,h in m['files'].items())
    d=patch(d)
    checked={'studio.py':'176471da474f67c761fec1bb5ed4c7c6cc4d3195a47df77345185657d991fa82','channel_presets.py':'f1190b1e60a1c25e000ffba7b1884dc9fc10b3a760d8a2cf838ca2bd4bf06cb6','changelog_ui.py':'7eefe1362cb5dd792832c201fdd4c67780222abe6e1581c034797bd1b48f3a2d','studio_theme.py':'28deba53c12ee2fe7eeb19d4800eec046e66b88b678274a12a52c7796e47126c','ui_polish.py':'7ed35ed00c0ff4234534659d2f34bed9828153153f9a498869f25aafc906783f'}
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
