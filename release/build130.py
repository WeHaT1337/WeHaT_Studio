"""Build v1.3.0 from the verified published v1.2.7 package."""
import hashlib,json,zipfile,sys
from pathlib import Path
BASE='1.2.7';VERSION='1.3.0'
def sha(b):return hashlib.sha256(b).hexdigest()
def replace(s,a,b):
    if s.count(a)!=1:raise ValueError(('Unexpected baseline',a[:140],s.count(a)))
    return s.replace(a,b,1)
def build(source,out):
    source=Path(source);out=Path(out)
    assert sha(source.read_bytes())==source.with_name(source.name+'.sha256').read_text().split()[0]
    with zipfile.ZipFile(source) as z:
        raw=z.read('package_manifest.json');assert sha(raw)=='80cef4da751c6e959b6f5591a676df611c061c49231b56bcd9c6b21a64a90111'
        m=json.loads(raw);assert m['version']==BASE
        assert set(z.namelist())==set(m['files'])|{'package_manifest.json'}
        d={n:z.read(n) for n in m['files']};assert all(sha(d[n])==h for n,h in m['files'].items())
    assert sha(d['studio.py'])=='b09159f071eab0713dbf353b6756cf05274a9d43daebda4a2cfb6d79d28bc252'
    d['automation130.py']=Path(__file__).with_name('automation130.py').read_text(encoding='utf-8').encode()
    s=d['studio.py'].decode()
    s=replace(s,'import visual_controls, preview_player, drag_drop\n','import visual_controls, preview_player, drag_drop\nimport automation130\n')
    s=replace(s,"for name in ('Clip','Captions','Zoom & speed','Audio','Export'):","for name in ('Clip','Captions','Zoom & speed','Audio','Export','Library'):")
    s=replace(s,'        self.apply_theme();self.init_history()','        self.automation=automation130.Automation(self,self.tabs[5],SETTINGS.parent/"automation.json")\n        self.apply_theme();self.init_history()')
    s=replace(s,'        visual_controls.toolbar_icons(self)\n    def resize_tab','        visual_controls.toolbar_icons(self)\n        if hasattr(self,"automation"):self.automation.theme()\n    def resize_tab')
    s=replace(s,'self.text_size.set(size);self.apply_fonts();visual_controls.toolbar_icons(self);self.save_settings();self.draw_timeline();self.redraw_preview()','self.text_size.set(size);self.apply_fonts();visual_controls.toolbar_icons(self);self.save_settings();self.draw_timeline();self.redraw_preview()\n        if hasattr(self,"automation"):self.automation.theme()')
    s=replace(s,"        if self.player:self.player.close()\n        self.save_settings();","        if self.player:self.player.close()\n        if hasattr(self,'automation'):self.automation.close()\n        self.save_settings();")
    d['studio.py']=s.encode()
    d['updater.py']=replace(d['updater.py'].decode(),"VERSION = '1.2.7'","VERSION = '1.3.0'").encode()
    d['START_HERE.txt']=replace(d['START_HERE.txt'].decode(),'WEHAT STUDIO 1.2.7','WEHAT STUDIO 1.3.0').encode()+b'\nAUTOMATION: Open Library, choose your replay folder and enable automatic import. Files must remain unchanged for at least 4 seconds before appearing. Select clips, set a batch duration, and queue them. Queue edit preserves the current edit. Start runs one export at a time; stop after clip pauses the remaining queue. Keep your export folder separate from recordings. Queue state is stored locally. No files are uploaded or originals deleted.\n'
    d['CHANGELOG.txt']=('1.3.0 — Replay library and export automation\n- Optional background watch of a selected Streamlabs or OBS recording folder. Detect stable video files without copying or deleting recordings.\n- Persistent local clip library with manual import, open, multiple selection and removal.\n- Batch queue for the last selected number of seconds of each replay, using current channel, crop, hook, music and caption style. Timed effects reset in batch mode.\n- Queue current edit with its exact settings; sequential background exports, status, progress count, retry and stop after current clip.\n- Persist queue locally; interrupted jobs require manual retry. Partial outputs are not presented as completed exports.\n- Preserve 1080 x 1920 60 FPS exports, NVIDIA encoding and the existing interface.\n\n').encode()+d['CHANGELOG.txt']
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
