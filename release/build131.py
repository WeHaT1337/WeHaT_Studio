"""Build v1.3.1 from the verified published v1.3.0 package."""
import hashlib,json,zipfile,sys
from pathlib import Path
BASE='1.3.0';VERSION='1.3.1'
def sha(b):return hashlib.sha256(b).hexdigest()
def replace(s,a,b):
    if s.count(a)!=1:raise ValueError(('Unexpected baseline',a[:140],s.count(a)))
    return s.replace(a,b,1)
def build(source,out):
    source=Path(source);out=Path(out)
    assert sha(source.read_bytes())==source.with_name(source.name+'.sha256').read_text().split()[0]
    with zipfile.ZipFile(source) as z:
        raw=z.read('package_manifest.json');assert sha(raw)=='6e87b71dabe24917f5644f7958fb84c0e7ac21c93c5c648a7ea802e3b374a4b2'
        m=json.loads(raw);assert m['version']==BASE
        assert set(z.namelist())==set(m['files'])|{'package_manifest.json'}
        d={n:z.read(n) for n in m['files']};assert all(sha(d[n])==h for n,h in m['files'].items())
    d['refinement131.py']=Path(__file__).with_name('refinement131.py').read_text(encoding='utf-8').encode()
    d['preview_player.py']=Path(__file__).with_name('preview131.py').read_text(encoding='utf-8').encode()
    s=d['studio.py'].decode()
    s=replace(s,'import automation130\n','import automation130\nimport refinement131\n')
    s=replace(s,'        self.auto_recovery=tk.BooleanVar','        refinement131.init(self,prefs)\n        self.auto_recovery=tk.BooleanVar')
    s=replace(s,'editing_workflow.bind_shortcuts(self)','refinement131.bind_shortcuts(self)')
    s=replace(s,'auto_recovery=self.auto_recovery.get(),channel_presets','auto_recovery=self.auto_recovery.get(),cpu_threads=self.cpu_threads.get(),filter_threads=self.filter_threads.get(),shortcuts=self.shortcut_keys,channel_presets')
    s=replace(s,'c.update(gpu=self.gpu.get(),zoom_on','c.update(gpu=self.gpu.get(),cpu_threads=self.cpu_threads.get(),filter_threads=self.filter_threads.get(),zoom_on')
    s=replace(s,"Draft ready. Playing inside Studio (silent preview).","Draft ready. Preparing synchronized playback.")
    s=replace(s,'        self.timeline=tk.Canvas(panel,height=112','        refinement131.timeline_controls(self)\n        self.timeline=tk.Canvas(panel,height=112')
    # Fine-grained ruler ticks and click-and-drag scrubbing remain bounded by the existing timeline cache.
    s=replace(s,'        for i in range(6):\n            at=d*i/5;x=X(at);','        ticks=max(2,min(10,int(span/max(100,self.ui_font.measure("000.0")+25))))\n        for i in range(ticks+1):\n            at=d*i/ticks;x=X(at);')
    s=replace(s,"'e' if i==5 else 'center'","'e' if i==ticks else 'center'")
    d['studio.py']=s.encode()
    s=d['ui_polish.py'].decode()
    s=replace(s,'    if details:\n','    buttons=ttk.Frame(frame);buttons.pack(side="bottom",fill="x",pady=(16,0))\n    if details:\n')
    s=replace(s,"text.insert('1.0',details);text.configure(state='disabled')","text.insert('1.0',details);text.configure(state='disabled')\n        from refinement131 import scroll_text\n        scroll_text(top,text,sb)")
    s=replace(s,"    buttons=ttk.Frame(frame);buttons.pack(fill='x',pady=(16,0))\n",'')
    s=replace(s,"w=max(420,top.winfo_reqwidth());h=top.winfo_reqheight();","w=min(max(420,top.winfo_reqwidth()),app.winfo_screenwidth()-60);h=min(top.winfo_reqheight(),app.winfo_screenheight()-100);")
    s=replace(s,"top.deiconify();top.wait_visibility();top.grab_set();cancel.focus_set();app.wait_window(top)","top.deiconify();top.wait_visibility();top.grab_set();(text if details else cancel).focus_set();app.wait_window(top)")
    d['ui_polish.py']=s.encode()
    s=d['changelog_ui.py'].decode()
    s=replace(s,'import studio_theme\n','import studio_theme\nimport refinement131\n')
    s=replace(s,"text.insert('1.0',history(latest));text.configure(state='disabled')","text.insert('1.0',history(latest));text.configure(state='disabled')\n    refinement131.scroll_text(parent.winfo_toplevel(),text,scroll)")
    s=replace(s,"    ttk.Button(behaviour,text='Open recovery project',command=app.recovery.open).pack(anchor='w',pady=6)","    ttk.Button(behaviour,text='Open recovery project',command=app.recovery.open).pack(anchor='w',pady=6)\n    ttk.Button(behaviour,text='Performance and storage',command=lambda:refinement131.resources(app)).pack(anchor='w',pady=6)\n    ttk.Button(behaviour,text='Keyboard shortcuts',command=lambda:refinement131.shortcuts(app)).pack(anchor='w',pady=6)")
    d['changelog_ui.py']=s.encode()
    s=d['shorts_engine.py'].decode()
    s=replace(s,'def render(cfg,destination,preview=False,draft=False):','''def render(cfg,destination,preview=False,draft=False):
    cores=os.cpu_count() or 4
    def threads(key,default):
        try:return str(max(1,min(cores,int(cfg.get(key,default)))))
        except (ValueError,TypeError):return str(min(cores,default))
    cpu_threads=threads('cpu_threads',4);filter_threads=threads('filter_threads',2)''')
    s=s.replace("'-filter_complex_threads','2'","'-filter_complex_threads',filter_threads")
    s=s.replace("'-threads','4'","'-threads',cpu_threads")
    d['shorts_engine.py']=s.encode()
    d['updater.py']=replace(d['updater.py'].decode(),"VERSION = '1.3.0'","VERSION = '1.3.1'").encode()
    d['START_HERE.txt']=replace(d['START_HERE.txt'].decode(),'WEHAT STUDIO 1.3.0','WEHAT STUDIO 1.3.1').encode()+b'\nREFINEMENTS: Settings > Behaviour has Performance and storage and Keyboard shortcuts. Draft playback uses the Windows audio clock when an audio device is available; external playback remains available. Timeline buttons jump to either end or step by one frame or second. Update notes support wheel and Page Up/Down scrolling.\n'
    d['CHANGELOG.txt']=('1.3.1 — Playback and workflow refinements\n- Fix long update notes: mouse wheel, scrollbar, Page Up/Down and bounded dialog height; keep action buttons visible.\n- Draft player uses Windows audio clock with mixed soundtrack, pause/resume and clock-driven frame display; external fallback when audio is unavailable.\n- Timeline start/end, frame and second stepping; responsive tick marks.\n- Configure CPU encoding and FFmpeg filter threads; retain NVIDIA hardware encoding.\n- Storage information and safe cleanup of unused temporary drafts; recordings and project files untouched.\n- Customize or disable editor shortcuts, detect conflicts and reset defaults.\n\n').encode()+d['CHANGELOG.txt']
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
