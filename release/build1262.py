import hashlib,json,zipfile,sys
from pathlib import Path
BASE='1.2.6.1';VERSION='1.2.6.2'
def sha(b):return hashlib.sha256(b).hexdigest()
def replace(s,a,b):
    assert s.count(a)==1,a
    return s.replace(a,b,1)
def build(source,out):
    source=Path(source);out=Path(out)
    assert sha(source.read_bytes())==source.with_name(source.name+'.sha256').read_text().split()[0]
    with zipfile.ZipFile(source) as z:
        raw=z.read('package_manifest.json');assert sha(raw)=='43cf1fd61ad2dc67279b814be9a4f031378499399f51bc0863970540348ee63c'
        m=json.loads(raw);assert m['version']==BASE
        assert set(z.namelist())==set(m['files'])|{'package_manifest.json'}
        d={n:z.read(n) for n in m['files']};assert all(sha(d[n])==h for n,h in m['files'].items())
    d['smooth_controls.py']=Path(__file__).with_name('smooth_controls.py').read_bytes()
    s=d['studio_theme.py'].decode();s=replace(s,'from tkinter import ttk, font as tkfont\n','from tkinter import ttk, font as tkfont\nfrom smooth_controls import shape_image, size_slider\n')
    a=s.index('def rounded(');b=s.index('def init_plus(',a)
    s=s[:a]+"def rounded(app,w,h,r,fill,border=None,thumb=None):\n    im=shape_image(app,w,h,r,fill,border,thumb)\n    app._theme_images.append(im);return im\n\n"+s[b:]
    s=s[:s.index('def size_slider(app,parent):')];d['studio_theme.py']=s.encode()
    s=d['studio.py'].decode();s=replace(s,'import studio_theme\n','import studio_theme\nfrom smooth_controls import percent_slider\n');s=replace(s,'ttk.Scale(p,from_=0,to=100,variable=self.vars[key],command=lambda v:self.vars[key].set(str(round(float(v)))))','percent_slider(p,self.vars[key])');d['studio.py']=s.encode()
    d['updater.py']=replace(d['updater.py'].decode(),"VERSION = '1.2.6.1'","VERSION = '1.2.6.2'").encode()
    d['START_HERE.txt']=replace(d['START_HERE.txt'].decode(),'WEHAT STUDIO 1.2.6.1','WEHAT STUDIO 1.2.6.2').encode()
    d['CHANGELOG.txt']=('1.2.6.2 — Smooth slider motion\n- Font slider follows the pointer continuously while displaying whole point sizes; applies the new size on release.\n- Antialiased Studio+ slider thumbs, switches and rounded control edges.\n- Crop and focus sliders move continuously without rounding feedback.\n- No new dependencies; rendering engine unchanged.\n\n').encode()+d['CHANGELOG.txt']
    for n,b in d.items():
        if n.endswith(('.py','.pyw')):compile(b,n,'exec')
    d['package_manifest.json']=json.dumps({'version':VERSION,'files':{n:sha(b) for n,b in sorted(d.items())}},indent=2).encode()
    assert sha(d['package_manifest.json'])=='44294a800d1cc146a911351a52ba0beab2287a5458271c96cbdcb4c4e3cd7c27'
    out.mkdir(parents=True,exist_ok=True);p=out/f'WEHAT_Studio_v{VERSION}.zip'
    with zipfile.ZipFile(p,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for n,b in sorted(d.items()):
            info=zipfile.ZipInfo(n,(2026,12,4,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;z.writestr(info,b,compresslevel=9)
    p.with_name(p.name+'.sha256').write_text(f'{sha(p.read_bytes())}  {p.name}\n',encoding='ascii')
    print(p,sha(d['package_manifest.json']))
if __name__=='__main__':build(sys.argv[1],sys.argv[2])
