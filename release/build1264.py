import hashlib,json,zipfile,sys
from pathlib import Path
BASE='1.2.6.3';VERSION='1.2.6.4'
def sha(b):return hashlib.sha256(b).hexdigest()
def replace(s,a,b):
    if s.count(a)!=1:raise ValueError('Unexpected baseline: '+a[:120])
    return s.replace(a,b,1)
def build(source,out):
    source=Path(source);out=Path(out)
    assert sha(source.read_bytes())==source.with_name(source.name+'.sha256').read_text().split()[0]
    with zipfile.ZipFile(source) as z:
        raw=z.read('package_manifest.json');assert sha(raw) in ('46952fdebfa98afc40c7e962cf292ce268e323d3d1936a1b1e98ae2b661e678f','98f84e934ea26f36e05536a32dd730beefed5a3dffadb4e692b97e07375490ed')
        m=json.loads(raw);assert m['version']==BASE
        assert set(z.namelist())==set(m['files'])|{'package_manifest.json'}
        d={n:z.read(n) for n in m['files']};assert all(sha(d[n])==h for n,h in m['files'].items())
    d['resize_patch.py']=Path(__file__).with_name('resize_patch.py').read_bytes()
    s=d['studio.py'].decode();s=replace(s,'import studio_theme\n','import studio_theme\nimport resize_patch\n')
    s=replace(s,"f.bind('<Configure>',lambda e,c=scroll:c.configure(scrollregion=c.bbox('all')));scroll.bind('<Configure>',lambda e,c=scroll,w=win,f=f:self.resize_tab(c,w,f,e.width))","f.bind('<Configure>',lambda e,c=scroll:resize_patch.scroll_region(self,c));scroll.bind('<Configure>',lambda e,c=scroll,w=win,f=f:resize_patch.tab_resize(self,c,w,f,e.width))")
    s=replace(s,"self.canvas.bind('<Configure>',self.redraw_preview)","self.canvas.bind('<Configure>',self.queue_preview_resize)")
    s=replace(s,"footer.bind('<Configure>',lambda e:self.status_label.configure(wraplength=max(100,e.width-40)))","footer.bind('<Configure>',lambda e:resize_patch.footer_resize(self,e))")
    s=replace(s,"self.timeline.bind('<Configure>',lambda e:self.draw_timeline())","self.timeline.bind('<Configure>',lambda e:resize_patch.timeline_resize(self,e))")
    a=s.index('    def redraw_preview(');b=s.index('    def apply_theme(',a)
    s=s[:a]+'''    def queue_preview_resize(self,event):
        resize_patch.preview_resize(self,event)
    def redraw_preview(self,event=None):
        resize_patch.redraw_preview(self)
'''+s[b:]
    s=replace(s,'        canvas.itemconfigure(window,width=width)','        if int(float(canvas.itemcget(window,"width")))!=width:canvas.itemconfigure(window,width=width)')
    s=replace(s,'                    widget.configure(wraplength=max(60,int(width-35 if full else width*.44)))','                    wrap=max(60,int(width-35 if full else width*.44))\n                    if int(float(widget.cget("wraplength") or 0))!=wrap:widget.configure(wraplength=wrap)')
    s=replace(s,"        canvas.configure(scrollregion=canvas.bbox('all'))","        resize_patch.scroll_region(self,canvas)")
    d['studio.py']=s.encode()
    s=d['studio_theme.py'].decode()
    s=replace(s,'def box(fill,border=None):return rounded(app,28,28,8,fill,border)','def box(fill,border=None):return rounded(app,160,28,8,fill,border)')
    s=s.replace("border=9,sticky='nsew')","border=9,width=28,height=28,sticky='nsew')")
    d['studio_theme.py']=s.encode()
    d['updater.py']=replace(d['updater.py'].decode(),"VERSION = '1.2.6.3'","VERSION = '1.2.6.4'").encode()
    d['START_HERE.txt']=replace(d['START_HERE.txt'].decode(),'WEHAT STUDIO 1.2.6.3','WEHAT STUDIO 1.2.6.4').encode()
    d['CHANGELOG.txt']=('1.2.6.4 — Window resize performance\n- Coalesce rapid window resize events instead of rebuilding the timeline and settings on every event.\n- Reuse the preview image when its scale is unchanged and limit preview rescaling during dragging.\n- Avoid duplicate text wrapping and scroll region changes.\n- No rendering engine changes or new dependencies.\n\n').encode()+d['CHANGELOG.txt']
    for n,b in d.items():
        if n.endswith(('.py','.pyw')):compile(b,n,'exec')
    d['package_manifest.json']=json.dumps({'version':VERSION,'files':{n:sha(b) for n,b in sorted(d.items())}},indent=2).encode()
    # The published Windows baseline was built separately. Verify its known manifest
    # and every original file above, then pin the actual performance-patch files
    # to the locally regression-tested bytes. Preserve unrelated baseline files.
    reviewed={'studio.py':'630cc5324cb958f4dfaae5fdbfc2acb900b07777943761757a0cfd843d2958f9',
              'studio_theme.py':'a39d91be9a984a661ee4bcaaf80d28703b74155ef6cafa455d0f034bfa107e23',
              'resize_patch.py':'8a4b30f9201c6a558e5d4fcd74868c8b0810f8413918abd775329e07a334b128'}
    for n,h in reviewed.items():
        assert sha(d[n])==h, (n,sha(d[n]),h)
    out.mkdir(parents=True,exist_ok=True);p=out/f'WEHAT_Studio_v{VERSION}.zip'
    with zipfile.ZipFile(p,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for n,b in sorted(d.items()):
            info=zipfile.ZipInfo(n,(2026,12,4,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;z.writestr(info,b,compresslevel=9)
    p.with_name(p.name+'.sha256').write_text(f'{sha(p.read_bytes())}  {p.name}\n',encoding='ascii')
    print(p,sha(d['package_manifest.json']))
if __name__=='__main__':build(sys.argv[1],sys.argv[2])
