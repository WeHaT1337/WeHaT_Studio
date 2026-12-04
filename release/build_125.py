import hashlib,json,zipfile,sys
from pathlib import Path
BASE='1.2.4'
VERSION='1.2.5'
NOTES='1.2.5 — Changelog and settings\n- Show release notes after a successful automatic update (optional).\n- Add offline version history in Settings > Changelog.\n- Organize Settings into Appearance, Updates, Changelog and About tabs.\n- Preserve font size, theme, projects and rendering behavior.\n\n'
def sha(b):return hashlib.sha256(b).hexdigest()
def replace(s,a,b):
    if s.count(a)!=1:raise ValueError('Unexpected baseline: '+a[:80])
    return s.replace(a,b,1)
def build(source,out):
    source=Path(source);out=Path(out)
    if sha(source.read_bytes())!=source.with_name(source.name+'.sha256').read_text().split()[0]:raise ValueError('Baseline checksum mismatch')
    with zipfile.ZipFile(source) as z:
        raw=z.read('package_manifest.json')
        assert sha(raw)=='e179f833d97b6df1ac8bdf55cf8b569a5b478989fece9ec628604a59d98b467f'
        m=json.loads(raw);assert m['version']==BASE
        assert set(z.namelist())==set(m['files'])|{'package_manifest.json'}
        d={n:z.read(n) for n in m['files']};assert all(sha(d[n])==h for n,h in m['files'].items())
    s=d['studio.py'].decode();s=replace(s,'import updater\n','import updater\nimport changelog_ui\n')
    s=replace(s,'self.text_sizes=(10,12,14,16,18,20)','self.show_changelog=tk.BooleanVar(value=prefs.get("show_changelog",True))\n        self.text_sizes=(10,12,14,16,18,20)')
    s=replace(s,"if self.auto_updates.get() and not os.environ.get('WEHAT_STARTUP_MARKER'):self.after(1400,self.check_updates)","if os.environ.get('WEHAT_STARTUP_MARKER'):\n            self.after(500,lambda:changelog_ui.show_latest(self))\n        elif self.auto_updates.get():self.after(1400,self.check_updates)")
    start=s.index('    def open_settings(self):');end=s.index('    def check_updates(self,manual=False):',start)
    s=s[:start]+'    def open_settings(self):\n        return changelog_ui.settings(self)\n'+s[end:]
    s=replace(s,'auto_updates=self.auto_updates.get()','auto_updates=self.auto_updates.get(),show_changelog=self.show_changelog.get()')
    d['studio.py']=s.encode();d['changelog_ui.py']=Path(__file__).with_name('changelog_ui.py').read_bytes()
    assert sha(d['changelog_ui.py'])=='2d689f7a513332a023ee3a79984a57626268137ce23600cef2dc44211571a74b'
    d['updater.py']=replace(d['updater.py'].decode(),"VERSION = '1.2.4'","VERSION = '1.2.5'").encode()
    d['START_HERE.txt']=replace(d['START_HERE.txt'].decode(),'WEHAT STUDIO 1.2.4','WEHAT STUDIO 1.2.5').encode()
    d['CHANGELOG.txt']=NOTES.encode()+d['CHANGELOG.txt']
    for n,b in d.items():
        if n.endswith(('.py','.pyw')):compile(b,n,'exec')
    d['package_manifest.json']=json.dumps({'version':VERSION,'files':{n:sha(b) for n,b in sorted(d.items())}},indent=2).encode()
    assert sha(d['package_manifest.json'])=='9ad15c012494513dc1ca4f47aadf7cd9234720cac34fd61162a240a7c7298811'
    out.mkdir(parents=True,exist_ok=True);p=out/f'WEHAT_Studio_v{VERSION}.zip'
    with zipfile.ZipFile(p,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for n,b in sorted(d.items()):
            info=zipfile.ZipInfo(n,(2026,12,4,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;z.writestr(info,b,compresslevel=9)
    p.with_name(p.name+'.sha256').write_text(f'{sha(p.read_bytes())}  {p.name}\n',encoding='ascii')
    print(p)
if __name__=='__main__':build(sys.argv[1],sys.argv[2])
