import hashlib,json,zipfile,sys
from pathlib import Path
BASE='1.2.6.2';VERSION='1.2.6.3'
def sha(b):return hashlib.sha256(b).hexdigest()
def replace(s,a,b):
    if s.count(a)!=1:raise ValueError('Unexpected baseline: '+a[:120])
    return s.replace(a,b,1)
def build(source,out):
    source=Path(source);out=Path(out)
    assert sha(source.read_bytes())==source.with_name(source.name+'.sha256').read_text().split()[0]
    with zipfile.ZipFile(source) as z:
        raw=z.read('package_manifest.json');assert sha(raw)=='44294a800d1cc146a911351a52ba0beab2287a5458271c96cbdcb4c4e3cd7c27'
        m=json.loads(raw);assert m['version']==BASE
        assert set(z.namelist())==set(m['files'])|{'package_manifest.json'}
        d={n:z.read(n) for n in m['files']};assert all(sha(d[n])==h for n,h in m['files'].items())
    d['desktop_integration.py']=Path(__file__).with_name('desktop_integration.py').read_bytes()
    s=d['START_STUDIO.pyw'].decode();s=replace(s,'import os, traceback','import os, sys, traceback\nsys.dont_write_bytecode=True');d['START_STUDIO.pyw']=s.encode()
    s=d['studio.py'].decode();s=replace(s,'from datetime import datetime\n','from datetime import datetime\nsys.dont_write_bytecode=True\nimport desktop_integration\n');s=replace(s,'        super().__init__();self.title',"        try:desktop_integration.shell_identity()\n        except OSError:pass\n        super().__init__();self.title");s=replace(s,'        self.show_changelog=tk.BooleanVar','        self.compact_files=tk.BooleanVar(value=prefs.get("compact_files",True))\n        self.show_changelog=tk.BooleanVar');s=replace(s,"        try:self.iconbitmap(str(Path(__file__).with_name('studio.ico')))\n        except tk.TclError:pass", "        try:\n            icon=str(Path(__file__).with_name('studio.ico'));self.iconbitmap(default=icon);self.iconbitmap(icon)\n        except tk.TclError:pass\n        self.after(1100,lambda:desktop_integration.startup(self))");s=replace(s,'show_changelog=self.show_changelog.get()','show_changelog=self.show_changelog.get(),compact_files=self.compact_files.get()');d['studio.py']=s.encode()
    s=d['changelog_ui.py'].decode();s=replace(s,'import studio_theme\n','import studio_theme\nimport desktop_integration\nimport os\n');s=replace(s,"    top.bind('<Escape>',lambda e:top.destroy())\n    def recolor", "    if os.name=='nt':\n        ttk.Button(about,text='Create desktop shortcut',command=lambda:desktop_integration.make_desktop(app)).pack(anchor='w',pady=6)\n        ttk.Checkbutton(about,text='Compact installation folder',variable=app.compact_files,command=lambda:desktop_integration.change_compact(app)).pack(anchor='w',pady=6)\n        ttk.Label(about,text='Hide internal files in Explorer. Files are retained and can be shown again.',wraplength=460).pack(anchor='w',pady=4)\n    top.bind('<Escape>',lambda e:top.destroy())\n    def recolor");d['changelog_ui.py']=s.encode()
    s=d['updater.py'].decode();s=replace(s,"VERSION = '1.2.6.2'","VERSION = '1.2.6.3'");s=replace(s,'        shutil.copy2(source,temp);os.replace(temp,target)', '''        shutil.copy2(source,temp)
        # Windows MoveFileEx may refuse replacing a hidden destination. Clear only
        # that attribute before replacement, restoring it if replacement fails.
        hidden=False
        if os.name=='nt' and target.exists():
            kernel=ctypes.WinDLL('kernel32',use_last_error=True)
            get=kernel.GetFileAttributesW;get.argtypes=[ctypes.c_wchar_p];get.restype=ctypes.c_uint32
            put=kernel.SetFileAttributesW;put.argtypes=[ctypes.c_wchar_p,ctypes.c_uint32];put.restype=ctypes.c_int
            attrs=get(str(target))
            if attrs==0xffffffff:raise ctypes.WinError(ctypes.get_last_error())
            hidden=bool(attrs&2)
            if hidden and not put(str(target),(attrs&~2) or 128):raise ctypes.WinError(ctypes.get_last_error())
        try:os.replace(temp,target)
        except Exception:
            if hidden:put(str(target),attrs)
            raise''');d['updater.py']=s.encode()
    s=d['START_HERE.txt'].decode();s=replace(s,'WEHAT STUDIO 1.2.6.2','WEHAT STUDIO 1.2.6.3');s=s.replace('3. Double-click START_STUDIO.pyw.','3. Double-click WEHAT Studio (the branded shortcut) if present, or START_STUDIO.pyw on the first launch. Settings > About > Create desktop shortcut adds a desktop icon. Compact installation folder hides internal managed files; it does not delete them.');d['START_HERE.txt']=s.encode()
    d['CHANGELOG.txt']=('1.2.6.3 — Windows launcher and folder polish\n- Set a dedicated Windows application identity and use the Studio icon for application windows.\n- Create branded folder and Start menu shortcuts; add a desktop shortcut button under Settings > About.\n- Compact installation folder hides managed internal files (reversible).\n- Stop writing Python bytecode on normal launches, remove known generated cache files, and archive obsolete compatibility backups in local app data.\n- Update file replacement handles hidden Windows files; rendering engine unchanged.\n\n').encode()+d['CHANGELOG.txt']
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
