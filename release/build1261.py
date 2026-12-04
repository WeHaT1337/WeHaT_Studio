import hashlib,json,zipfile,sys
from pathlib import Path
BASE='1.2.6';VERSION='1.2.6.1'
def sha(b):return hashlib.sha256(b).hexdigest()
def replace(s,a,b):
    assert s.count(a)==1,a
    return s.replace(a,b,1)
SLIDER='''def size_slider(app,parent):
    """Move the thumb immediately; resize the UI only on release."""
    row=ttk.Frame(parent);row.pack(fill='x',pady=(8,4));value=ttk.Label(row,font=app.bold_font,width=6,anchor='e');value.pack(side='right',padx=(12,0))
    scale=tk.Canvas(row,height=38,width=180,highlightthickness=0,takefocus=True,cursor='hand2');scale.pack(side='left',fill='x',expand=True)
    pending=app.text_size.get();dragging=False
    def draw(*_):
        p=palette(app);w=max(36,scale.winfo_width());h=scale.winfo_height();x=12+(w-24)*(pending-10)/10;y=h/2
        scale.configure(bg=p['bg']);scale.delete('all')
        scale.create_line(12,y,w-12,y,fill=p['edge'],width=9,capstyle='round');scale.create_line(12,y,max(12.1,x),y,fill=p['accent'],width=9,capstyle='round')
        scale.create_oval(x-10,y-10,x+10,y+10,fill=p['accent'],outline=p['fg'],width=2)
        if scale.focus_get()==scale:scale.create_oval(x-15,y-15,x+15,y+15,outline=p['accent'],width=1)
        value.configure(text=f'{pending} pt')
    def change(n):
        nonlocal pending
        n=max(10,min(20,int(round(n))))
        if n!=pending:pending=n;draw()
    def commit():
        if pending!=app.text_size.get():app.set_text_size(pending)
    def pointer(e):
        change(10+10*max(0,min(1,(e.x-12)/max(1,scale.winfo_width()-24))))
    def press(e):
        nonlocal dragging
        dragging=True;scale.focus_set();pointer(e)
    def motion(e):
        if dragging:pointer(e)
    def release(e):
        nonlocal dragging
        if dragging:
            pointer(e);dragging=False;commit()
    def lose_focus(e):
        nonlocal dragging
        if dragging:dragging=False;commit()
        draw()
    for event in ('<Configure>','<FocusIn>','<<ThemeChanged>>'):scale.bind(event,draw)
    scale.bind('<FocusOut>',lose_focus)
    scale.bind('<Button-1>',press);scale.bind('<B1-Motion>',motion);scale.bind('<ButtonRelease-1>',release)
    for key,delta in [('Left',-1),('Down',-1),('Right',1),('Up',1)]:
        def step(e,d=delta):change(pending+d);commit();return 'break'
        scale.bind('<'+key+'>',step)
    def edge(e,n):change(n);commit();return 'break'
    scale.bind('<Home>',lambda e:edge(e,10));scale.bind('<End>',lambda e:edge(e,20))
    labels=ttk.Frame(parent);labels.pack(fill='x');ttk.Label(labels,text='10 pt · Small',style='Hint.TLabel').pack(side='left');ttk.Label(labels,text='20 pt · Extra large',style='Hint.TLabel').pack(side='right')
    draw();return scale
'''
def build(source,out):
    source=Path(source);out=Path(out)
    assert sha(source.read_bytes())==source.with_name(source.name+'.sha256').read_text().split()[0]
    with zipfile.ZipFile(source) as z:
        raw=z.read('package_manifest.json');assert sha(raw)=='ca09ff804815ee3a3dad908a9e7517a3258accb6221ebedcb164bbe4526f957e'
        m=json.loads(raw);assert m['version']==BASE
        assert set(z.namelist())==set(m['files'])|{'package_manifest.json'}
        d={n:z.read(n) for n in m['files']};assert all(sha(d[n])==h for n,h in m['files'].items())
    s=d['studio.py'].decode();s=replace(s,'self.text_sizes=(10,12,14,16,18,20)','self.text_sizes=tuple(range(10,21))');d['studio.py']=s.encode()
    s=d['studio_theme.py'].decode();s=s[:s.index('def size_slider(app,parent):')]+SLIDER;d['studio_theme.py']=s.encode()
    s=d['updater.py'].decode();s=replace(s,"VERSION = '1.2.6'","VERSION = '1.2.6.1'");s=replace(s,r"r'v?\d{1,4}\.\d{1,4}\.\d{1,4}'",r"r'v?\d{1,4}\.\d{1,4}\.\d{1,4}(?:\.\d{1,4})?'");s=replace(s,"Expected a stable version such as 1.2.3.","Expected a stable version such as 1.2.3 or 1.2.3.1.");s=replace(s,"return tuple(map(int, value.lstrip('v').split('.')))","parts=tuple(map(int, value.lstrip('v').split('.')))\n    return parts+(0,)*(4-len(parts))");d['updater.py']=s.encode()
    s=d['changelog_ui.py'].decode();s=replace(s,r'\d+\.\d+\.\d+\s+—',r'\d+\.\d+\.\d+(?:\.\d+)?\s+—');d['changelog_ui.py']=s.encode()
    d['START_HERE.txt']=replace(d['START_HERE.txt'].decode(),'WEHAT STUDIO 1.2.6','WEHAT STUDIO 1.2.6.1').encode()
    d['CHANGELOG.txt']=('1.2.6.1 — Font slider responsiveness\n- Text size changes in 1 pt steps (10 to 20 pt).\n- Slider thumb and value update during dragging; apply interface size on release to avoid repeated layout and preview redraws.\n- Keyboard arrows change size by 1 pt.\n- Support four-part patch versions in updater and changelog.\n- Rendering engine unchanged.\n\n').encode()+d['CHANGELOG.txt']
    for n,b in d.items():
        if n.endswith(('.py','.pyw')):compile(b,n,'exec')
    d['package_manifest.json']=json.dumps({'version':VERSION,'files':{n:sha(b) for n,b in sorted(d.items())}},indent=2).encode()
    assert sha(d['package_manifest.json'])=='43cf1fd61ad2dc67279b814be9a4f031378499399f51bc0863970540348ee63c'
    out.mkdir(parents=True,exist_ok=True);p=out/f'WEHAT_Studio_v{VERSION}.zip'
    with zipfile.ZipFile(p,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for n,b in sorted(d.items()):
            info=zipfile.ZipInfo(n,(2026,12,4,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;z.writestr(info,b,compresslevel=9)
    p.with_name(p.name+'.sha256').write_text(f'{sha(p.read_bytes())}  {p.name}\n',encoding='ascii')
    print(p,sha(d['package_manifest.json']))
if __name__=='__main__':build(sys.argv[1],sys.argv[2])
