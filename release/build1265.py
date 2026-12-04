import hashlib,json,zipfile,sys
from pathlib import Path
BASE='1.2.6.4';VERSION='1.2.6.5'
def sha(b):return hashlib.sha256(b).hexdigest()
def replace(s,a,b):
    if s.count(a)!=1:raise ValueError('Unexpected baseline: '+a[:120])
    return s.replace(a,b,1)
def patch(d):
    d['channel_presets.py']=Path(__file__).with_name('channel_presets.py').read_text(encoding='utf-8').encode('utf-8')
    s=d['studio.py'].decode();s=replace(s,'import resize_patch\n','import resize_patch\nimport channel_presets\n');s=replace(s,"channel='The Oofice'","channel=''")
    s=replace(s,"self.vars['folder'].set(prefs.get('folder',DEFAULTS['folder']))","self.vars['folder'].set(prefs.get('folder',DEFAULTS['folder']))\n        self.channel_names,selected=channel_presets.load(prefs,PRESETS);self.vars['channel'].set(selected)")
    s=replace(s,"self.combo(f,2,'Channel preset','channel',list(PRESETS))","channel_presets.row(self,f,2)")
    s=replace(s,'compact_files=self.compact_files.get()','compact_files=self.compact_files.get(),channel_presets=self.channel_names,selected_channel=self.vars[\'channel\'].get() if self.vars[\'channel\'].get() in self.channel_names else \'\'')
    s=replace(s,"folder=Path(cfg['folder']).expanduser()/cfg['channel']","folder=channel_presets.export_folder(cfg['folder'],cfg['channel'])")
    s=replace(s,'            self.focus_points=copy.deepcopy(c.get(\'focus_points\',[]))','            channel_presets.restore(self,self.vars[\'channel\'].get())\n            self.focus_points=copy.deepcopy(c.get(\'focus_points\',[]))')
    d['studio.py']=s.encode()
    # No image tiling for controls that stretch across the window. Keep small fixed-size
    # antialiased switch and slider thumbs; draw all wide backgrounds in Tk's C theme.
    s=d['studio_theme.py'].decode();a=s.index('    def box(fill');b=s.index("    elem('Plus.switch'",a)
    s=s[:a]+"    def elem(name,normal,*states,**kw):s.element_create(name,'image',normal,*states,**kw)\n"+s[b:]
    s=replace(s,"    elem('Plus.trough',rounded(app,24,10,5,'#41414b'),border=5,sticky='ew')\n",'')
    a=s.index('    for style,old,new in');b=s.index('\ndef apply(app):',a)
    s=s[:a]+'''    s.layout('TCheckbutton',swap(s.layout('TCheckbutton'),'Checkbutton.indicator','Plus.switch'))
    s.layout('Horizontal.TScale',swap(s.layout('Horizontal.TScale'),'Horizontal.Scale.slider','Plus.thumb'))
    s.layout('Primary.TButton',s.layout('TButton'))
'''+s[b:]
    s=replace(s,"background=bg if plus else surface,foreground='#ffffff' if plus else fg","background='#be3269' if plus else surface,foreground='#ffffff' if plus else fg")
    s=replace(s,"    app.caption_text.configure(bg=field",'''    if plus:
        # Solid native rendering avoids expensive repeated alpha-image tiling on Windows.
        for name in ('TButton','Primary.TButton','TEntry','TCombobox','TNotebook.Tab'):
            s.configure(name,relief='flat',borderwidth=1,lightcolor=edge,darkcolor=edge)
        s.map('Primary.TButton',background=[('disabled',bg),('pressed','#a62b5b'),('active','#cf407a')])
        s.configure('Horizontal.TScale',troughcolor='#41414b',borderwidth=0)
        s.map('TNotebook.Tab',background=[('selected','#48283d'),('active',p['hover'])])
    app.caption_text.configure(bg=field''')
    d['studio_theme.py']=s.encode()
    s=d['shorts_engine.py'].decode();s=replace(s,'font,size,color,outline=PRESETS[channel]',"font,size,color,outline=PRESETS.get(channel,PRESETS['General Gaming'])");d['shorts_engine.py']=s.encode()
    d['updater.py']=replace(d['updater.py'].decode(),"VERSION = '1.2.6.4'","VERSION = '1.2.6.5'").encode()
    d['START_HERE.txt']=replace(d['START_HERE.txt'].decode(),'WEHAT STUDIO 1.2.6.4','WEHAT STUDIO 1.2.6.5').encode()
    d['CHANGELOG.txt']=('1.2.6.5 — Studio+ performance and local channel presets\n- Use lightweight native drawing for expanding buttons, tabs, fields and slider tracks instead of stretching/tile-painting transparent images. Keep berry accents and antialiased round switches and thumbs. Wide controls are flatter.\n- Fresh installs begin with no channel presets. Type a name and Add preset; the dropdown appears once saved.\n- Existing installations migrate their previous preset list to local settings; selected custom presets are remembered.\n- Remove a preset without removing projects or videos. Blank preset uses the standard caption style and exports directly into the selected folder. Custom names use the standard style.\n- No additional dependencies or video encoding changes.\n\n').encode()+d['CHANGELOG.txt']
    return d

def build(source,out):
    source=Path(source);out=Path(out)
    assert sha(source.read_bytes())==source.with_name(source.name+'.sha256').read_text().split()[0]
    with zipfile.ZipFile(source) as z:
        raw=z.read('package_manifest.json')
        assert sha(raw) in ('aaf5bd01f3603064acbba56d47b67e4dcc1330d95d76b349233acb1963aa6785','47d9b0b74c23eccb37873717524e0d877a103c23b29d19195f3a7bd781a6adaa')
        m=json.loads(raw);assert m['version']==BASE
        assert set(z.namelist())==set(m['files'])|{'package_manifest.json'}
        d={n:z.read(n) for n in m['files']};assert all(sha(d[n])==h for n,h in m['files'].items())
        reviewed={'studio.py':'630cc5324cb958f4dfaae5fdbfc2acb900b07777943761757a0cfd843d2958f9','studio_theme.py':'a39d91be9a984a661ee4bcaaf80d28703b74155ef6cafa455d0f034bfa107e23','resize_patch.py':'8a4b30f9201c6a558e5d4fcd74868c8b0810f8413918abd775329e07a334b128'}
        for n,h in reviewed.items():assert sha(d[n])==h,(n,sha(d[n]))
    d=patch(d)
    checked={'studio.py':'59c61b81a25fec84358ee872630237c0ca189f3da7bee08003933d6b93461b91','studio_theme.py':'d06bbd51b33617fa28ac8c30fb12b5c2379b416893d12b02e677481b2cf79fd0','shorts_engine.py':'d6a48e62639aea82360d1a8c1b4a815e524f0d25a9e9d481544dae48c21c3482','channel_presets.py':'ad92541d82869ba0ab67d655219e39e9ddd84a2606e99edf5724b5d8c49f76c8'}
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
