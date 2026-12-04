"""Build v1.3.2 from the verified v1.3.1 release."""
import hashlib,json,zipfile,sys
from pathlib import Path
BASE='1.3.1';VERSION='1.3.2'
def sha(b):return hashlib.sha256(b).hexdigest()
def replace(s,a,b):
    if s.count(a)!=1:raise ValueError(('Unexpected baseline',a[:140],s.count(a)))
    return s.replace(a,b,1)
def build(source,out):
    source=Path(source);out=Path(out)
    assert sha(source.read_bytes())==source.with_name(source.name+'.sha256').read_text().split()[0]
    with zipfile.ZipFile(source) as z:
        raw=z.read('package_manifest.json');assert sha(raw)=='604b3ac29b524cd2ecd410413becc25e08fb53b50b2d1d6f21a5ecc5af369a49'
        m=json.loads(raw);assert m['version']==BASE
        assert set(z.namelist())==set(m['files'])|{'package_manifest.json'}
        d={n:z.read(n) for n in m['files']};assert all(sha(d[n])==h for n,h in m['files'].items())
    for name in ('tracker132.py','tracking_ui132.py','settings132.py'):
        d[name]=Path(__file__).with_name(name).read_text(encoding='utf-8').encode()
    s=d['studio.py'].decode()
    s=replace(s,'import refinement131\n','import refinement131\nimport tracking_ui132\n')
    s=replace(s,'        self.automation=automation130.Automation','        self.tracking=tracking_ui132.Tracking(self,SETTINGS.parent)\n        ttk.Button(self.tabs[2],text="Smart Tracking (experimental)",command=self.tracking.open).grid(row=18,column=0,columnspan=3,sticky="ew",pady=6)\n        self.automation=automation130.Automation')
    s=replace(s,'        if self.player:self.player.close()\n        if hasattr(self,\'automation\')','        if self.player:self.player.close()\n        self.tracking.close()\n        if hasattr(self,\'automation\')')
    d['studio.py']=s.encode()
    s=d['changelog_ui.py'].decode()
    s=replace(s,'import refinement131\n','import refinement131\nimport settings132\n')
    s=replace(s,"    tabs=ttk.Notebook(frame);tabs.pack(fill='both',expand=True)\n    appearance,behaviour,updates,log,about=[ttk.Frame(tabs,padding=12) for _ in range(5)]\n    for panel,name in zip((appearance,behaviour,updates,log,about),('Appearance','Behaviour','Updates','Changelog','About')):tabs.add(panel,text=name)",'''    nav=settings132.Navigation(frame,app);top.navigation=nav
    appearance,behaviour,performance,shortcuts,tracking,updates,log,about=[nav.page(name,scroll=name!='Changelog') for name in ('Appearance','Behaviour','Performance & storage','Shortcuts','Tracking','Updates','Changelog','About')]
    nav.select('Appearance')''')
    s=replace(s,"    ttk.Button(behaviour,text='Performance and storage',command=lambda:refinement131.resources(app)).pack(anchor='w',pady=6)\n    ttk.Button(behaviour,text='Keyboard shortcuts',command=lambda:refinement131.shortcuts(app)).pack(anchor='w',pady=6)",'''    ttk.Label(performance,text='Performance and storage',font=app.heading_font).pack(anchor='w')
    ttk.Label(performance,text='Manage CPU and filter threads, NVIDIA encoding, output disk space and temporary drafts.',wraplength=380).pack(anchor='w',pady=8)
    ttk.Button(performance,text='Open resource controls',command=lambda:refinement131.resources(app)).pack(anchor='w',pady=6)
    ttk.Label(shortcuts,text='Keyboard shortcuts',font=app.heading_font).pack(anchor='w')
    ttk.Label(shortcuts,text='Customize editor shortcuts or reset defaults.',wraplength=380).pack(anchor='w',pady=8)
    ttk.Button(shortcuts,text='Edit shortcuts',command=lambda:refinement131.shortcuts(app)).pack(anchor='w',pady=6)
    ttk.Label(tracking,text='Smart Tracking',font=app.heading_font).pack(anchor='w')
    ttk.Label(tracking,text='Experimental subject following. Select a subject in the first trimmed frame, analyze locally, and review the automatically generated silent vertical preview. Uncertain results cannot be applied.',wraplength=380).pack(anchor='w',pady=8)
    ttk.Label(tracking,text='Preferences can be remembered per channel from the tracking dialog. Cached results are limited to 12 entries and 96 MiB.',wraplength=380).pack(anchor='w',pady=8)
    ttk.Button(tracking,text='Open Smart Tracking',command=app.tracking.open).pack(anchor='w',pady=6)
    ttk.Button(tracking,text='Clear tracking cache',command=app.tracking.clear_cache).pack(anchor='w',pady=6)''')
    s=replace(s,'        text.configure(bg=bg,fg=fg)','        text.configure(bg=bg,fg=fg);nav.recolor()')
    s=replace(s,"    text=notes_widget(app,log)","    text=notes_widget(app,log)\n    # Notes widget owns wheel input only while its page is selected.\n    top.unbind('<MouseWheel>');top.unbind('<Button-4>');top.unbind('<Button-5>')\n    for event in ('<MouseWheel>','<Button-4>','<Button-5>'):top.bind(event,nav.wheel)")
    d['changelog_ui.py']=s.encode()
    d['updater.py']=replace(d['updater.py'].decode(),"VERSION = '1.3.1'","VERSION = '1.3.2'").encode()
    d['START_HERE.txt']=replace(d['START_HERE.txt'].decode(),'WEHAT STUDIO 1.3.1','WEHAT STUDIO 1.3.2').encode()+b'\nSMART TRACKING: Load a clip, trim to at most 60 seconds, choose Zoom & speed > Smart Tracking (experimental). Drag a tight subject box on the first frame and analyze. Review the silent sampled vertical preview. Uncertain results cannot be applied. Successful results may be applied as existing camera keyframes, replacing the current zoom region only. Tracking preferences and cache are local. Settings has categorized navigation.\n'
    d['CHANGELOG.txt']=('1.3.2 — Smart Tracking foundation\n- Experimental local subject-box tracking and automatic sampled vertical preview (silent, before effects).\n- Background analysis with progress and cancellation; no changes to edits without explicit confirmation.\n- Confidence checks flag uncertainty and stop following after repeated misses; uncertain paths are preview-only.\n- Matching analysis cache and per-channel tracking preferences, with bounded storage and manual cache cleanup.\n- Apply reviewed successful paths as editable existing zoom keyframes. Maximum 60-second trim; no character recognition or GPU tracking yet.\n- Organized Settings sidebar with dedicated Tracking, Performance and Shortcuts categories.\n\n').encode()+d['CHANGELOG.txt']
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
