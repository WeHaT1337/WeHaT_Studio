"""Build workspace hotfix from exact v1.4.5 archive."""
from pathlib import Path
import hashlib, json, zipfile, io
BASE='fbd1c97b69bb5dbf703d2f091f687da610475d9d221bbbfe25e126a71adabbd5'
VERSION='1.4.5.1'; NAME=f'WEHAT_Studio_v{VERSION}.zip'; MANIFEST='package_manifest.json'
def sha(b):return hashlib.sha256(b).hexdigest()
def replace(s,old,new):
    if s.count(old)!=1:raise ValueError('Missing or repeated patch anchor: '+old[:100])
    return s.replace(old,new)
LAYOUT='''

class WorkspaceLayout:
    """Keep the editing pane visible unless explicitly collapsed."""
    DEFAULT=.61
    def __init__(self,app,prefs):
        self.app=app;self.p=app.workspace_panes;self.nb=app.nb
        self.collapsed=False;self.drag=None
        try:r=float(prefs.get('workspace_split',self.DEFAULT))
        except (ValueError,TypeError):r=self.DEFAULT
        self.ratio=r if .1<=r<=.9 else self.DEFAULT
        self.button=ttk.Button(app.expand_button.master,command=self.toggle,takefocus=True)
        self.button.pack(side='right',padx=(0,4));tooltip(app,self.button,'Hide / show editing panel')
        self.p.bind('<Configure>',self.schedule,add='+');self.p.bind('<Map>',self.schedule,add='+')
        self.p.bind('<Button-1>',self.press,add='+');self.p.bind('<B1-Motion>',self.motion,add='+');self.p.bind('<ButtonRelease-1>',self.release,add='+')
        self.nb.bind('<<NotebookTabChanged>>',self.reveal_selected,add='+')
        app.after_idle(self.apply)
    def refresh_icon(self):
        p=studio_theme.palette(self.app);sz=max(20,min(28,self.app.text_size.get()+7))
        key='pane_open' if self.collapsed else 'pane_close'
        self.button.configure(image=visual_controls.icon(self.app,key,p['fg'],sz))
    def bounds(self):
        w=max(1,self.p.winfo_width());usable=max(1,w-8)
        # Protect both panes at the minimum window size; scale down only if the OS forces a smaller area.
        left=min(480,int(usable*.6));right=min(275,int(usable*.4))
        return left,max(left,usable-right)
    def place(self,x):
        if self.collapsed or len(self.p.panes())!=2 or self.p.winfo_width()<100:return
        lo,hi=self.bounds();x=max(lo,min(hi,int(x)))
        if self.p.sashpos(0)!=x:self.p.sashpos(0,x)
    def apply(self):
        if not self.p.winfo_exists() or not self.p.winfo_ismapped():return
        self.place(self.p.winfo_width()*self.ratio)
    def schedule(self,*_):
        resize_patch.coalesce(self.app,'workspace-sash',16,self.apply)
    def press(self,e):
        if not self.collapsed and str(self.p.identify(e.x,e.y))=='0':
            self.drag=e.x-self.p.sashpos(0);return 'break'
    def motion(self,e):
        if self.drag is None:return
        self.place(e.x-self.drag);self.ratio=self.p.sashpos(0)/max(1,self.p.winfo_width());return 'break'
    def release(self,e):
        if self.drag is None:return
        self.motion(e);self.drag=None;self.app.save_settings();return 'break'
    def reveal_selected(self,*_):
        if self.collapsed:self.toggle()
    def toggle(self):
        self.drag=None
        if self.collapsed:
            self.p.insert(0,self.nb,weight=3);self.collapsed=False;self.app.after_idle(self.apply)
        else:
            self.collapsed=True;self.p.forget(self.nb)
        self.refresh_icon();self.app.save_settings()
    def reset(self):
        self.ratio=self.DEFAULT
        if self.collapsed:self.toggle()
        self.apply();self.app.save_settings();self.app.status.set('Workspace layout reset.')

visual_controls.PATHS.update({
    'pane_close':[[(3,4),(21,4),(21,20),(3,20),(3,4)],[(9,4),(9,20)],[(16,8),(12,12),(16,16)]],
    'pane_open':[[(3,4),(21,4),(21,20),(3,20),(3,4)],[(9,4),(9,20)],[(12,8),(16,12),(12,16)]]})
'''
def build(base):
    if sha(base)!=BASE:raise ValueError('Unexpected baseline ZIP')
    with zipfile.ZipFile(io.BytesIO(base)) as z:files={n:z.read(n) for n in z.namelist()}
    old=json.loads(files.pop(MANIFEST));assert old['version']=='1.4.5' and set(old['files'])==set(files)
    assert all(sha(files[n])==h for n,h in old['files'].items())
    s=files['studio.py'].decode()
    s=replace(s,"        def place_sash():\n            try:ratio=max(.4,min(.75,float(prefs.get('workspace_split',.61))))\n            except (TypeError,ValueError):ratio=.61\n            main.sashpos(0,int(main.winfo_width()*ratio))\n        self.after_idle(place_sash)","        self.workspace_layout=workspace144.WorkspaceLayout(self,prefs)")
    s=replace(s,'workspace_split=self.workspace_panes.sashpos(0)/max(1,self.workspace_panes.winfo_width())','workspace_split=self.workspace_layout.ratio')
    files['studio.py']=s.encode()
    s=files['workspace144.py'].decode()
    s=replace(s,"    a.caption_text.configure(highlightbackground=p['edge'],highlightcolor=p['accent'])","    a.caption_text.configure(highlightbackground=p['edge'],highlightcolor=p['accent'])\n    if hasattr(a,'workspace_layout'):a.workspace_layout.refresh_icon()")
    s=replace(s,"a.nb.bind('<Leave>',hide,add='+');","a.nb.bind('<Leave>',hide,add='+');a.nb.bind('<Unmap>',hide,add='+');")
    files['workspace144.py']=(s+LAYOUT).encode()
    s=files['changelog_ui.py'].decode()
    s=replace(s,"    studio_theme.size_slider(app,appearance)","    studio_theme.size_slider(app,appearance)\n    ttk.Button(appearance,text='Reset workspace layout',command=app.workspace_layout.reset).pack(anchor='w',pady=6)")
    files['changelog_ui.py']=s.encode()
    for n in ('studio.py','updater.py','tracking_ui140.py','ai_beta1.py','changelog_ui.py','release_preflight.py','START_HERE.txt','README.md'):
        s=files[n].decode();import re
        s,k=re.subn(r'(?<![\d.])1\.4\.5(?![\d.])',VERSION,s)
        if not k:raise ValueError('Missing version: '+n)
        files[n]=s.encode()
    files['CHANGELOG.txt']='''1.4.5.1 — Workspace visibility hotfix
- Editing tabs and preview open together by default, after actual window geometry is available.
- Added a dedicated hide/show editing-panel icon beside the preview expand button.
- Protect minimum panel widths while dragging; remember the preferred split, not accidental collapse.
- Reset workspace layout in Settings > Appearance.
- Preserve timeline, storage, HUD, AI tracking, cleanup and updater compatibility.

'''.encode()+files['CHANGELOG.txt']
    for n,b in files.items():
        if n.endswith(('.py','.pyw')):compile(b,n,'exec')
    hashes={n:sha(files[n]) for n in sorted(files)}
    files[MANIFEST]=json.dumps({'version':VERSION,'files':hashes},indent=2).encode()
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w',compression=zipfile.ZIP_STORED) as z:
        for n in sorted(hashes)+[MANIFEST]:
            info=zipfile.ZipInfo(n,(2026,12,5,23,55,0));info.create_system=3;info.external_attr=0o600<<16;z.writestr(info,files[n],compress_type=zipfile.ZIP_STORED)
    return out.getvalue()
if __name__=='__main__':
    import sys
    base=Path(sys.argv[1] if len(sys.argv)>1 else 'baseline/WEHAT_Studio_v1.4.5.zip');dist=Path(sys.argv[2] if len(sys.argv)>2 else 'dist');dist.mkdir(parents=True,exist_ok=True)
    result=build(base.read_bytes());(dist/NAME).write_bytes(result);(dist/(NAME+'.sha256')).write_text(f'{sha(result)}  {NAME}\n',encoding='ascii');print(sha(result),len(result))
