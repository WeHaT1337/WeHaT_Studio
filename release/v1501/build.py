from pathlib import Path
import hashlib,json,zipfile,sys
VERSION="1.5.0.1"
BASE="c2c62c98f5757e39fca33d05ff9cd9fd68a91d8c55e3eb0d10aea51ba3b3522d"
def sha(b):return hashlib.sha256(b).hexdigest()
def patch(root):
    def edit(n,a,b):
        p=root/n;s=p.read_text(encoding="utf-8")
        assert s.count(a)==1,(n,a[:80])
        p.write_text(s.replace(a,b,1),encoding="utf-8")
    def section(n,a,b,replacement):
        p=root/n;s=p.read_text(encoding="utf-8")
        i=s.index(a);j=s.index(b,i)
        p.write_text(s[:i]+replacement+s[j:],encoding="utf-8")
    section("studio_theme.py","    # Small nine-slice","    return theme_name",
        "    # Native solid-colour elements scale without repeated alpha image tiling.\n    # Keep Studio+ colours, switches and slider handles.\n")
    edit("studio_theme.py","s.configure(name,background=bg);s.map(name,background=[('disabled',bg),('pressed',bg),('active',bg),('selected',bg)])",
        "s.configure(name,background=surface);s.map(name,background=[('disabled',bg),('pressed',p['hover']),('active',p['hover']),('selected',p['hover'])])")
    edit("studio_theme.py","s.configure('TCombobox',background=field,arrowsize=12)",
        "s.configure('Primary.TButton',background=accent if accent!=ACCENTS['Rose'] else '#be3269');s.configure('Preview.TButton',background='#34557c');s.configure('Play.TButton',background='#24675e');s.configure('TCombobox',background=field,arrowsize=12)")
    section("visual_controls.py","        if 'Toolbar.round' not in s.element_names():","        s.configure('Toolbar.TButton'","")
    edit("visual_controls.py","padding=(9,7),background=p['bg']","padding=(9,7),background=p['surface']")
    edit("workspace144.py","        if int(float(canvas.itemcget(window,'width')))!=w:canvas.itemconfigure(window,width=w)\n","")
    edit("workspace144.py","    def schedule(*_):resize_patch.coalesce(app,('panel',canvas),16,sync)",
        """    def width_sync():
        if not canvas.winfo_exists() or not canvas.winfo_ismapped():return
        w=max(1,canvas.winfo_width())
        if getattr(canvas,'_applied_panel_width',None)!=w:
            canvas._applied_panel_width=w;canvas.itemconfigure(window,width=w)
        resize_patch.later(app,('panel-region',canvas),120,sync)
    def schedule(*_):
        if not canvas.winfo_ismapped():return
        resize_patch.later(app,('panel-width',canvas),160,width_sync)
    canvas.master.columnconfigure(1,minsize=bar.winfo_reqwidth())""")
    edit("workspace144.py","        resize_patch.coalesce(self.app,'workspace-sash',16,self.apply)",
        """        w=self.p.winfo_width()
        if w==getattr(self,'_last_scheduled_width',None):return
        self._last_scheduled_width=w
        resize_patch.later(self.app,'workspace-sash',180,self.apply)""")
    edit("workspace144.py","        if not self.p.winfo_exists() or not self.p.winfo_ismapped():return\n        self.place(self.p.winfo_width()*self.ratio)",
        "        if not self.p.winfo_exists() or not self.p.winfo_ismapped() or self.drag is not None:return\n        self.place(self.p.winfo_width()*self.ratio)")
    edit("resize_patch.py","later(app,'preview',100,settled)","later(app,'preview',180,settled)")
    edit("quality_ui133.py","    c=app.canvas;c.delete('safe_area')","    c=app.canvas\n    if getattr(c,'_resizing',False):return\n    c.delete('safe_area')")
    edit("studio.py","self.render_progress=queue.SimpleQueue()","self.render_progress=resize_patch.LatestProgress()")
    edit("studio.py","        latest=None\n        try:\n            while True:latest=self.render_progress.get_nowait()\n        except queue.Empty:pass","        latest=self.render_progress.take()")
    p=root/"resize_patch.py";p.write_text(p.read_text(encoding="utf-8")+'''

class LatestProgress:
    """Bound intermediate progress to one value; terminal results stay separate."""
    def __init__(self):
        from threading import Lock
        self._lock=Lock();self._value=None
    def put(self,value):
        with self._lock:self._value=value
    def take(self):
        with self._lock:
            value=self._value;self._value=None;return value
''',encoding="utf-8")
    edit("creator150.py","    mailbox=queue.Queue()","    mailbox=queue.Queue()\n    from resize_patch import LatestProgress\n    progress_slot=LatestProgress()")
    edit("creator150.py",'        def emit(s,f):mailbox.put(("progress",(s,f)))','        progress_slot.take()\n        def emit(s,f):progress_slot.put((s,f))')
    edit("creator150.py",'''        try:
            while True:
                k,v=mailbox.get_nowait()
                if k=="progress":
                    s,f=v;bar["value"]=100*max(0,min(1,f));status.set(s)
                elif k=="scan":''','''        progress=progress_slot.take()
        if progress is not None and state["busy"]:
            s,f=progress;value=100*max(0,min(1,f))
            if float(bar["value"])!=value:bar["value"]=value
            if status.get()!=s:status.set(s)
        try:
            for _ in range(4):
                k,v=mailbox.get_nowait()
                if k=="scan":''')
    edit("creator150.py",'    ttk.Label(body,textvariable=status,wraplength=900).pack(anchor="w")',
        '    status_host=ttk.Frame(body,height=58);status_host.pack(fill="x");status_host.pack_propagate(False)\n    ttk.Label(status_host,textvariable=status,wraplength=900).pack(anchor="nw",fill="x")')
    edit("creator150.py",'''    for label,cb in (("Analyze recordings",scan),("Select all",lambda:tree.selection_set(tree.get_children())),("Open in editor",open_editor),
                     ("Render selected",batch),("Resume batch",resume),("Set up AI (NVIDIA)",lambda:setup_models("cuda")),("Set up AI (CPU)",lambda:setup_models("cpu"))):
        b=ttk.Button(buttons,text=label,command=cb);b.pack(side="left",padx=3);controls.append(b)
    stop=ttk.Button(buttons,text="Stop",command=lambda:state["cancel"].set(),state="disabled");stop.pack(side="left",padx=3)
    ttk.Button(buttons,text="Close",command=close).pack(side="right")''','''    for i,(label,cb) in enumerate((("Analyze recordings",scan),("Select all",lambda:tree.selection_set(tree.get_children())),("Open in editor",open_editor),
                     ("Render selected",batch),("Resume batch",resume),("Set up AI (NVIDIA)",lambda:setup_models("cuda")),("Set up AI (CPU)",lambda:setup_models("cpu")))):
        buttons.columnconfigure(i%4,weight=1);b=ttk.Button(buttons,text=label,command=cb);b.grid(row=i//4,column=i%4,sticky="ew",padx=3,pady=2);controls.append(b)
    stop=ttk.Button(buttons,text="Stop",command=lambda:state["cancel"].set(),state="disabled");stop.grid(row=1,column=3,sticky="ew",padx=3,pady=2)
    ttk.Button(buttons,text="Close",command=close).grid(row=2,column=3,sticky="ew",padx=3,pady=2)''')
def build(archive,out,dist):
    archive,out,dist=map(Path,(archive,out,dist))
    assert sha(archive.read_bytes())==BASE
    with zipfile.ZipFile(archive) as z:
        old=json.loads(z.read("package_manifest.json"))
        assert old["version"]=="1.5.0" and set(z.namelist())==set(old["files"])|{"package_manifest.json"}
        assert all(sha(z.read(n))==h for n,h in old["files"].items())
        z.extractall(out)
    patch(out)
    for n in ("studio.py","updater.py","release_preflight.py","changelog_ui.py","START_HERE.txt","tracking_ui140.py","ai_beta1.py"):
        p=out/n;s=p.read_text(encoding="utf-8");p.write_text(s.replace("1.5.0",VERSION),encoding="utf-8")
    p=out/"CHANGELOG.txt"
    p.write_text("""1.5.0.1 — Studio+ responsiveness hotfix
- Replace expensive stretchable image backgrounds with native solid-colour controls while retaining Studio+ colours and switches. Buttons and fields have flatter corners.
- Defer forced pane-ratio changes and editing-panel geometry until resize settles.
- Separate scrollbar recalculation; keep existing preview during resize.
- Coalesce renderer and creator setup progress without dropping terminal results.
- Compact creator workspace buttons and stabilize status geometry.
- Existing models, projects and editing/rendering engines preserved.

"""+p.read_text(encoding="utf-8"),encoding="utf-8")
    p=out/"README.md";p.write_text(p.read_text(encoding="utf-8")+"\n1.5.0.1 focuses on Studio+ responsiveness; no creator-model reinstall is required.\n",encoding="utf-8")
    files={n:(out/n).read_bytes() for n in old["files"]}
    for n,b in files.items():
        if n.endswith((".py",".pyw")):compile(b,n,"exec")
    hashes={n:sha(b) for n,b in sorted(files.items())}
    changed={n for n,h in hashes.items() if h!=old["files"][n]}
    assert changed <= {"studio.py","updater.py","release_preflight.py","changelog_ui.py","START_HERE.txt","tracking_ui140.py","ai_beta1.py","CHANGELOG.txt","README.md","workspace144.py","resize_patch.py","quality_ui133.py","creator150.py","studio_theme.py","visual_controls.py"},changed
    files["package_manifest.json"]=json.dumps({"version":VERSION,"files":hashes},indent=2).encode()
    (out/"package_manifest.json").write_bytes(files["package_manifest.json"])
    dist.mkdir(parents=True,exist_ok=True)
    name="WEHAT_Studio_v"+VERSION+".zip";target=dist/name
    with zipfile.ZipFile(target,"w",compression=zipfile.ZIP_STORED) as z:
        for n in sorted(hashes)+["package_manifest.json"]:
            info=zipfile.ZipInfo(n,(2026,12,6,17,0,0));info.create_system=3;info.external_attr=0o600<<16
            z.writestr(info,files[n],compress_type=zipfile.ZIP_STORED)
    digest=sha(target.read_bytes())
    (dist/(name+".sha256")).write_text(f"{digest}  {name}\n",encoding="ascii")
    print("Changed files:",sorted(changed));print("Package SHA256:",digest)
if __name__=="__main__":build(*sys.argv[1:])
