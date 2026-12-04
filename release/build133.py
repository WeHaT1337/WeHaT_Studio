"""Build v1.3.3 against the verified v1.3.2 release."""
import hashlib,json,zipfile,sys
from pathlib import Path
BASE='1.3.2';VERSION='1.3.3'
def sha(b):return hashlib.sha256(b).hexdigest()
def replace(s,a,b):
    if s.count(a)!=1:raise ValueError(('Unexpected baseline',a[:140],s.count(a)))
    return s.replace(a,b,1)
def build(source,out):
    source=Path(source);out=Path(out)
    assert sha(source.read_bytes())==source.with_name(source.name+'.sha256').read_text().split()[0]
    with zipfile.ZipFile(source) as z:
        raw=z.read('package_manifest.json');assert sha(raw)=='f70e302cda1e769a27fc957b39341602e73f1e715f2452d38c1e3189736def78'
        m=json.loads(raw);assert m['version']==BASE
        assert set(z.namelist())==set(m['files'])|{'package_manifest.json'}
        d={n:z.read(n) for n in m['files']};assert all(sha(d[n])==h for n,h in m['files'].items())
    d['quality133.py']=Path(__file__).with_name('quality133.py').read_text(encoding='utf-8').encode()
    s=d['shorts_engine.py'].decode()
    s=replace(s,'import json, os, shutil, subprocess, tempfile, textwrap, math','import json, os, shutil, subprocess, tempfile, textwrap, math\nimport quality133 as quality\nfrom functools import lru_cache')
    s=replace(s,"width=v['width'],height=v['height'])","width=v['width'],height=v['height'],**{k:v.get(k) for k in ('codec_name','color_space','color_range','color_transfer','color_primaries','pix_fmt','r_frame_rate')})")
    s=replace(s,'def video_filters(idx,s,label):','def video_filters(idx,s,label,source_color=""):')
    s=replace(s,"base=f'[{idx}:v:0]setpts=PTS-STARTPTS,scale=trunc(iw*sar/2)*2:ih,setsar=1'","base=f'[{idx}:v:0]setpts=PTS-STARTPTS,scale=trunc(iw*sar/2)*2:ih,setsar=1'+source_color")
    s=s.replace('scale=1080:1920,setsar=1','scale=1080:1920:flags=lanczos,setsar=1')
    s=s.replace('scale=1080:1920:force_original_aspect_ratio=decrease:force_divisible_by=2','scale=1080:1920:force_original_aspect_ratio=decrease:force_divisible_by=2:flags=lanczos')
    s=replace(s,'def render(cfg,destination,preview=False,draft=False):','''@lru_cache(maxsize=4)
def encoder_list(binary,mtime):
    return run([binary,'-hide_banner','-encoders'])
def render(cfg,destination,preview=False,draft=False):''')
    s=replace(s,"path=Path(cfg['source']).resolve();meta=probe(path);segments,duration=plan(cfg,meta);rows=captions(cfg,duration);dest=str(Path(destination).resolve())","path=Path(cfg['source']).resolve();meta=probe(path);quality.validate(cfg,meta);source_color=quality.source_filter(meta);segments,duration=plan(cfg,meta);rows=captions(cfg,duration);dest=str(Path(destination).resolve())\n    if Path(dest)==path:raise ValueError('Output must not overwrite the source recording.')")
    s=replace(s,"cmd+=['-ss',str(seek),'-i',str(path)];filters.append(video_filters(0,s,'[vbase]'))","cmd+=['-threads','2','-ss',str(seek),'-i',str(path)];filters.append(video_filters(0,s,'[vbase]',source_color))")
    s=replace(s,"cmd+=['-ss',f\"{s['start']:.6f}\",'-t',f\"{s['length']:.6f}\",'-i',str(path)];filters.append(video_filters(i,s,f'[v{i}]'))","cmd+=['-threads',str(max(1,min(2,int(cpu_threads)//len(segments)))),'-ss',f\"{s['start']:.6f}\",'-t',f\"{s['length']:.6f}\",'-i',str(path)];filters.append(video_filters(i,s,f'[v{i}]',source_color))")
    s=replace(s,"        label='[vbase]'\n        if rows:","        label='[vbase]'\n        look=quality.color_filter(cfg)\n        if look:filters.append(label+look+'[vcolor]');label='[vcolor]'\n        if rows:")
    s=replace(s,"        filters.append(label+('scale=360:640,fps=30,format=yuv420p[vout]' if draft else 'fps=60,format=yuv420p[vout]'));audio=[];idx=len(segments)","        width,height=quality.output_size(cfg)\n        final_scale=f'scale={width}:{height}:flags=lanczos,' if width!=1080 else ''\n        tags='setparams=range=limited:color_primaries=bt709:color_trc=bt709:colorspace=bt709'\n        filters.append(label+('scale=360:640,fps=30,format=yuv420p,' if draft else final_scale+'fps=60,format=yuv420p,')+tags+'[vout]');audio=[];idx=len(segments)")
    s=replace(s,"        cmd+=['-filter_complex_threads',filter_threads,'-filter_complex',';'.join(filters),'-map','[vout]','-map','[aout]','-t',str(duration)]","        fade=quality.audio_fade(cfg,duration)\n        if fade:filters.append('[aout]anull'+fade+'[afinal]')\n        cmd+=['-filter_complex_threads',filter_threads,'-filter_complex',';'.join(filters),'-map','[vout]','-map','[afinal]' if fade else '[aout]','-t',str(duration)]")
    start=s.index("        tail=['-pix_fmt','yuv420p','-c:a','aac'");end=s.index('    return dest',start)
    s=s[:start]+'''        bitrate='192' if draft else quality.choice(cfg,'audio_bitrate',('192','256','320'))
        tail=['-pix_fmt','yuv420p','-color_range','tv','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-c:a','aac','-b:a',bitrate+'k','-ar','48000','-ac','2','-movflags','+faststart+write_colr',dest]
        binary=executable('ffmpeg')
        gpu,cpu=quality.encode_args(cfg,cpu_threads,encoder_list(binary,Path(binary).stat().st_mtime_ns) if not draft else '',draft)
        if gpu:
            try:run(cmd+gpu+tail,cwd=tmp)
            except RuntimeError as err:
                if not any(k in str(err).lower() for k in ('nvenc','cuda','nvidia','encoder','device')):raise
                if cpu is None:raise RuntimeError('Selected NVIDIA encoder unavailable and no same-codec CPU encoder is installed. '+str(err))
                run(cmd+cpu+tail,cwd=tmp)
        elif cpu:run(cmd+cpu+tail,cwd=tmp)
        else:raise RuntimeError('No encoder for the selected codec in this FFmpeg build. Choose H.264 or install a compatible FFmpeg build.')
'''+s[end:]
    d['shorts_engine.py']=s.encode()
    s=d['studio.py'].decode()
    s=replace(s,'import tracking_ui132\n','import tracking_ui132\nimport quality133 as quality\nimport quality_ui133\n')
    s=replace(s,"caption_position='Top')","caption_position='Top')\nDEFAULTS.update(quality.DEFAULTS)")
    s=replace(s,"self.vars['folder'].set(prefs.get('folder',DEFAULTS['folder']))","self.vars['folder'].set(prefs.get('folder',DEFAULTS['folder']))\n        for k,v in quality.DEFAULTS.items():self.vars[k].set(str(prefs.get('export_defaults',{}).get(k,v)))")
    s=replace(s,"shortcuts=self.shortcut_keys,channel_presets=","shortcuts=self.shortcut_keys,show_safe_area=self.show_safe_area.get(),export_defaults={k:self.vars[k].get() for k in quality.DEFAULTS},channel_presets=")
    s=replace(s,'        self.auto_recovery=tk.BooleanVar','        self.show_safe_area=tk.BooleanVar(value=bool(prefs.get("show_safe_area",False)))\n        self.auto_recovery=tk.BooleanVar')
    s=replace(s,'        self.make_timeline()','        quality_ui133.install(self,right)\n        self.make_timeline()')
    s=replace(s,'        resize_patch.redraw_preview(self)\n    def apply_theme','        resize_patch.redraw_preview(self)\n        quality_ui133.guide(self)\n    def apply_theme')
    a=s.index("        f=self.tabs[4];");b=s.index("        right=ttk.Frame(main);",a)
    s=s[:a]+'''        f=self.tabs[4];self.file_row(f,0,'Save folder','folder',self.choose_folder)
        ttk.Label(f,text='Video quality',font=self.heading_font).grid(row=1,column=0,columnspan=3,sticky='w',pady=(12,3))
        self.combo(f,2,'Video codec','export_codec',quality.CODECS);self.combo(f,3,'Quality profile','export_quality',quality.QUALITY);self.combo(f,4,'Resolution','export_resolution',quality.RESOLUTIONS)
        ttk.Checkbutton(f,text='Use NVIDIA encoder (same-codec CPU fallback)',variable=self.gpu).grid(row=5,column=0,columnspan=3,sticky='w',pady=8)
        self.hint(f,6,'60 FPS • SDR Rec.709 • MP4. H.264 is the recommended YouTube upload codec. 1440p is an upscale, not extra source detail. HEVC and AV1 may be slower on CPU.')
        ttk.Separator(f).grid(row=7,column=0,columnspan=3,sticky='ew',pady=10)
        ttk.Label(f,text='Colour finishing',font=self.heading_font).grid(row=8,column=0,columnspan=3,sticky='w')
        self.combo(f,9,'Colour look','color_look',quality.LOOKS)
        self.entry(f,10,'Custom saturation %','color_saturation');self.entry(f,11,'Custom contrast %','color_contrast');self.entry(f,12,'Custom brightness %','color_brightness')
        self.hint(f,13,'Custom only: saturation 50–150, contrast 80–120, brightness −10 to +10. Original preserves the look. Preview before exporting.')
        ttk.Separator(f).grid(row=14,column=0,columnspan=3,sticky='ew',pady=10)
        ttk.Label(f,text='Audio finishing',font=self.heading_font).grid(row=15,column=0,columnspan=3,sticky='w')
        self.combo(f,16,'AAC bitrate (kbps)','audio_bitrate',['192','256','320']);self.combo(f,17,'Fade in/out (seconds)','audio_fade',['0','0.1','0.25','0.5','1','2'])
        ttk.Button(f,text='Reset quality defaults',command=self.reset_quality).grid(row=18,column=0,columnspan=3,sticky='ew',pady=4)
        ttk.Button(f,text='Open output folder',command=self.open_folder).grid(row=19,column=0,columnspan=3,sticky='ew',pady=4)
'''+s[b:]
    s=replace(s,'    def entry(self,p,r,label,key):','    def reset_quality(self):\n        if self.busy:return\n        for k,v in quality.DEFAULTS.items():self.vars[k].set(v)\n        self.save_settings();self.status.set("Export quality defaults restored.")\n    def entry(self,p,r,label,key):')
    s=replace(s,"            _,duration=plan(cfg,self.meta);captions(cfg,duration)","            _,duration=plan(cfg,self.meta);captions(cfg,duration);quality.validate(cfg,self.meta)")
    s=replace(s,"'Rendering Short… NVIDIA falls back to CPU if unavailable.'","'Rendering '+cfg['export_codec']+' Short… Same-codec CPU fallback if available.'")
    s=replace(s,"            try:self.results.put((True,preview,render(cfg,dest,preview is True,draft=preview=='draft')))","            try:\n                output=render(cfg,dest,preview is True,draft=preview=='draft')\n                if not preview:\n                    try:\n                        m=probe(output);detail=f\"{m['width']} × {m['height']} • {m.get('codec_name','video').upper()} • {Path(output).stat().st_size/1048576:.1f} MiB\"\n                    except Exception:detail='Export complete'\n                    output=(output,detail)\n                self.results.put((True,preview,output))")
    s=replace(s,"            else:self.status.set('Saved: '+p);messagebox.showinfo('Short ready','Saved to:\\n'+p+'\\n\\nWatch the full exported video before uploading.')","            else:\n                p,detail=p;self.status.set('Saved: '+p+' • '+detail);messagebox.showinfo('Short ready','Saved to:\\n'+p+'\\n\\n'+detail+'\\n\\nWatch the full exported video before uploading.')")
    d['studio.py']=s.encode()
    d['quality_ui133.py']=Path(__file__).with_name('quality_ui133.py').read_text(encoding='utf-8').encode()
    s=d['settings132.py'].decode()
    s=replace(s,"        self.nav=ttk.Frame(body);self.nav.grid(row=0,column=0,sticky='nsw',padx=(0,12))","        self.nav=ttk.Frame(body);self.nav.grid(row=0,column=0,sticky='nsw',padx=(0,12))\n        ttk.Label(self.nav,text='SETTINGS',font=app.bold_font).pack(anchor='w',pady=(4,12))")
    s=replace(s,"button=ttk.Button(self.nav,text=name,command=lambda:self.select(name));button.pack(fill='x',pady=(0,4))","button=ttk.Button(self.nav,text=name,command=lambda:self.select(name));button.pack(fill='x',pady=(0,6))")
    s=replace(s,"self.buttons[self.active].configure(style='TButton')","self.buttons[self.active].configure(style='Navigation.TButton')")
    s=replace(s,"self.buttons[name].configure(style='Primary.TButton')","self.buttons[name].configure(style='NavigationSelected.TButton')")
    s=replace(s,"button=ttk.Button(self.nav,text=name,command=","button=ttk.Button(self.nav,text=name,style='Navigation.TButton',command=")
    s=replace(s,'    def recolor(self):\n','    def recolor(self):\n        p=studio_theme.palette(self.app);s=ttk.Style(self.app)\n        s.configure("Navigation.TButton",anchor="w",padding=(12,8),background=p["surface"])\n        s.configure("NavigationSelected.TButton",anchor="w",padding=(12,8),background="#be3269" if self.app.theme_choice.get()=="Studio+" else p["accent"],foreground="#ffffff")\n        s.map("NavigationSelected.TButton",background=[("active",p["accent"])],foreground=[("active","#ffffff")])\n')
    d['settings132.py']=s.encode()
    s=d['changelog_ui.py'].decode()
    s=replace(s,"    ttk.Button(performance,text='Open resource controls',command=lambda:refinement131.resources(app)).pack(anchor='w',pady=6)","    ttk.Button(performance,text='Open resource controls',command=lambda:refinement131.resources(app)).pack(anchor='w',pady=6)\n    def export_settings():\n        app.nb.select(4);top.destroy()\n    ttk.Button(performance,text='Open export quality settings',command=export_settings).pack(anchor='w',pady=6)")
    d['changelog_ui.py']=s.encode()
    d['updater.py']=replace(d['updater.py'].decode(),"VERSION = '1.3.2'","VERSION = '1.3.3'").encode()
    d['START_HERE.txt']=replace(d['START_HERE.txt'].decode(),'WEHAT STUDIO 1.3.2','WEHAT STUDIO 1.3.3').encode()+b'\nEXPORT QUALITY: H.264 is recommended for YouTube. HEVC and AV1 are optional. Same-codec CPU fallback requires the relevant FFmpeg software encoder. All exports remain SDR Rec.709. 1440p is optional upscaling. Original colour look is default. Test the preview before exporting. HDR input is not supported.\n'
    d['CHANGELOG.txt']=('1.3.3 — Export quality and efficiency\n- H.264, HEVC and AV1 export choices, quality presets and same-codec NVIDIA/CPU selection.\n- Optional 1440 x 2560 upscale, 60 FPS; default 1080 x 1920.\n- SDR Rec.709 colour tags, supported SDR colour conversion, optional subtle looks and custom colour controls. HDR input rejected with explanation.\n- AAC 192/256/320 kbps at 48 kHz, optional audio fades.\n- Lanczos crop scaling, cached encoder availability and bounded per-segment decoder threads.\n- Export settings saved locally and in projects/queue snapshots; reset defaults, output codec and size readout, grouped export controls.\n- Preview-only approximate Shorts safe-area guide, editor mouse-wheel scrolling and left-aligned Settings navigation.\n- Existing tracking, editor and Studio+ themes retained.\n\n').encode()+d['CHANGELOG.txt']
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
