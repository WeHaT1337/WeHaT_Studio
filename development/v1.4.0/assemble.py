"""Assemble an isolated 1.4.0 development build from the exact published 1.3.3."""
import hashlib,json,sys,zipfile
from pathlib import Path
HERE=Path(__file__).resolve().parent
def sha(data):return hashlib.sha256(data).hexdigest()
def replace(s,a,b):
    if s.count(a)!=1:raise ValueError(('Unexpected baseline',a[:140],s.count(a)))
    return s.replace(a,b,1)
def patch_ui(s):
    s=replace(s,'import tracker132 as tracker','import tracking140 as tracker\nfrom tkinter import filedialog')
    s=replace(s,"self.prefs=self.root/'tracking-preferences.json'","self.prefs=self.root/'tracking-v140-preferences.json'")
    s=replace(s,"except (OSError,ValueError):self.preferences={}","except (OSError,ValueError):\n            try:self.preferences=json.loads((self.root/'tracking-preferences.json').read_text(encoding='utf-8'))\n            except (OSError,ValueError):self.preferences={}")
    s=replace(s,'def live_spec(self,options,roi=None):','def live_spec(self,options,roi=None,anchors=None):')
    s=replace(s,"a.meta['height'],options,roi)","a.meta['height'],options,roi,anchors)")
    s=replace(s,'        try:self.seed=self.live_spec(opts)\n        except (OSError,ValueError) as e:',"        try:\n            tracker.libraries();self.seed=self.live_spec(dict(opts,mode='Click to track'))\n        except (OSError,ValueError,RuntimeError) as e:")
    s=replace(s,'self.seed_ready=False;self.roi=None;','self.frame_index=0;self.anchors={};self.seed_ready=False;self.roi=None;')
    s=replace(s,"'Smart Tracking — experimental'","'Smart Tracking — 1.4.0 development'")
    s=replace(s,"text='Select a subject in the first trimmed frame'","text='Choose automatic tracking or select a subject'")
    s=replace(s,"text='Drag a tight rectangle around a distinctive, textured part of your character. Analysis is local, with no recognition model or cloud service.'","text='Automatic visual suggests a textured central region, not a recognized character. AI model uses a trusted local ONNX detector. SAM 2.1 follows a selected object using video memory; hybrid mode initializes it with your local recognition detector. Click to track uses template matching. All paths require review.'")
    s=replace(s,"self.variables={};self.option_widgets=[]","""self.variables={};self.option_widgets=[]
        row=ttk.Frame(panel);row.pack(fill='x',pady=4)
        ttk.Label(row,text='Tracking mode').pack(side='left')
        mode=tk.StringVar(master=top,value=opts['mode']);self.variables['mode']=mode
        box=ttk.Combobox(row,textvariable=mode,values=tracker.MODES,state='readonly',width=19);box.pack(side='right');self.option_widgets.append(box);box.bind('<<ComboboxSelected>>',lambda e:self.invalidate())
        row=ttk.Frame(panel);row.pack(fill='x',pady=4)
        self.variables['model']=tk.StringVar(master=top,value=opts['model'])
        ttk.Label(row,text='Local model').pack(side='left')
        model_name=tk.StringVar(master=top,value=Path(opts['model']).name or 'None selected')
        ttk.Label(row,textvariable=model_name,wraplength=180).pack(side='left',padx=5)
        def model():
            p=filedialog.askopenfilename(parent=top,filetypes=[('Local ONNX / SAM model','*.onnx *.pt')])
            if p:self.variables['model'].set(p);model_name.set(Path(p).name);self.invalidate()
        choose=ttk.Button(row,text='Choose model',command=model);choose.pack(side='right');self.option_widgets.append(choose)
        row=ttk.Frame(panel);row.pack(fill='x',pady=4)
        self.variables['detector_model']=tk.StringVar(master=top,value=opts['detector_model'])
        ttk.Label(row,text='Hybrid detector').pack(side='left')
        detector_name=tk.StringVar(master=top,value=Path(opts['detector_model']).name or 'None selected')
        ttk.Label(row,textvariable=detector_name,wraplength=180).pack(side='left',padx=5)
        def detector():
            p=filedialog.askopenfilename(parent=top,filetypes=[('ONNX detection model','*.onnx')])
            if p:self.variables['detector_model'].set(p);detector_name.set(Path(p).name);self.invalidate()
        choose=ttk.Button(row,text='Choose detector',command=detector);choose.pack(side='right');self.option_widgets.append(choose)
        row=ttk.Frame(panel);row.pack(fill='x',pady=4)
        ttk.Label(row,text='Model class index (−1 = any)').pack(side='left')
        v=tk.StringVar(master=top,value=str(opts['class_id']));self.variables['class_id']=v
        ent=ttk.Entry(row,textvariable=v,width=6);ent.pack(side='right');self.option_widgets.append(ent);v.trace_add('write',lambda *_:self.invalidate())
        self.gpu=tk.BooleanVar(master=top,value=opts['gpu'])
        check=ttk.Checkbutton(panel,text='Prefer supported GPU tracking/inference',variable=self.gpu,command=self.invalidate);check.pack(anchor='w',pady=4);self.option_widgets.append(check)
        ttk.Label(panel,text='AI model format: raw YOLO detection, RGB float 1×3×640×640 input, output [1,4+classes,N], without NMS. SAM 2.1: official tiny/small .pt checkpoint, installed SAM/PyTorch. Hybrid mode also needs a game-compatible ONNX detector. No pretrained model is included. GPU needs a supported CUDA backend.',wraplength=460).pack(anchor='w',pady=4)
        row=ttk.Frame(panel);row.pack(fill='x',pady=4)
        ttk.Label(row,text='Correction time (trimmed sec)').pack(side='left')
        self.seek_var=tk.StringVar(master=top,value='0')
        entry=ttk.Entry(row,textvariable=self.seek_var,width=6);entry.pack(side='left',padx=5);self.option_widgets.append(entry)
        button=ttk.Button(row,text='Load frame',command=self.load_correction);button.pack(side='left');self.option_widgets.append(button)
        button=ttk.Button(panel,text='Clear selected correction',command=self.clear_correction);button.pack(anchor='w',pady=4);self.option_widgets.append(button)
        self.anchor_count=tk.StringVar(master=top,value='0 manual corrections')
        ttk.Label(panel,textvariable=self.anchor_count).pack(anchor='w')""")
    s=replace(s,"('Tracking zoom','zoom',[1,1.1,1.2,1.5,2,2.5])","('Maximum tracking zoom','zoom',[1,1.1,1.2,1.5,2,2.5]),('Camera dead zone %','deadzone',[0,5,12,20,30,40])")
    s=replace(s,"cache=self.use_cache.get()))","cache=self.use_cache.get(),gpu=self.gpu.get()))")
    s=replace(s,"        if self.roi and not self.running:self.analyze_btn.configure(state='normal')","        self.ready()")
    s=replace(s,"    def coords(self,e):","""    def ready(self):
        if not hasattr(self,'analyze_btn'):return
        ok=self.seed_ready and not self.running and (self.roi or self.variables['mode'].get() not in ('Click to track','SAM 2.1 (box)'))
        self.analyze_btn.configure(state='normal' if ok else 'disabled')
    def load_correction(self):
        if self.running:return
        try:
            t=float(self.seek_var.get())
            import math
            if not math.isfinite(t):raise ValueError()
            i=round(t*tracker.RATE)
            if not 0<=i<tracker.RATE*(self.seed['end']-self.seed['start']):raise ValueError()
        except ValueError:self.status.set('Choose a correction time within the trim.');return
        self.frame_index=i;self.seek_var.set(f'{i/tracker.RATE:.1f}');self.seed_ready=False
        self.canvas.delete('selection');self.status.set('Loading correction frame…')
        if self.preview_job:self.window.after_cancel(self.preview_job);self.preview_job=None
        self.run('seed',lambda cancel:tracker.initial_frame(self.seed,cancel,i/tracker.RATE))
    def clear_correction(self):
        if self.running:return
        if self.frame_index==0:self.roi=None
        else:self.anchors.pop(self.frame_index,None)
        self.anchor_count.set(f'{len(self.anchors)} manual corrections');self.canvas.delete('selection');self.invalidate()
    def coords(self,e):""")
    s=replace(s,"if abs(x-a)<8 or abs(y-b)<8:self.status.set('Drag a box at least 8 × 8 pixels.');self.roi=None;self.analyze_btn.configure(state='disabled');self.invalidate();return","if abs(x-a)<8 or abs(y-b)<8:self.status.set('Drag a box at least 8 × 8 pixels.');return")
    s=replace(s,"w,h=self.seed['w'],self.seed['h'];self.roi=[min(x,a)/w,min(y,b)/h,max(x,a)/w,max(y,b)/h];self.invalidate();self.status.set('Subject selected. Analyze clip to generate the preview.')","""w,h=self.seed['w'],self.seed['h'];box=[min(x,a)/w,min(y,b)/h,max(x,a)/w,max(y,b)/h]
        if self.frame_index==0:
            self.roi=box
            if self.variables['mode'].get() in ('SAM 2.1 (box)','SAM 2.1 + detector'):self.variables['mode'].set('SAM 2.1 (box)')
            else:self.variables['mode'].set('Click to track')
        else:
            if len(self.anchors)>=20 and self.frame_index not in self.anchors:self.status.set('Maximum 20 manual corrections.');return
            self.anchors[self.frame_index]=box
        self.anchor_count.set(f'{len(self.anchors)} manual corrections');self.invalidate();self.status.set('Selection saved. Analyze again to review the path.')""")
    s=replace(s,"if self.running or not self.roi:return","if self.running or not self.seed_ready or (not self.roi and self.variables['mode'].get() in ('Click to track','SAM 2.1 (box)')):return")
    s=replace(s,'s=self.live_spec(self.current_options(),self.roi)','s=self.live_spec(self.current_options(),self.roi,sorted(self.anchors.items()))')
    s=replace(s,'tracker.verify_source(s)','tracker.verify(s)')
    s=replace(s,"                if self.roi:self.analyze_btn.configure(state='normal')","                self.ready()")
    s=replace(s,"self.seed_ready=True;self.seed_image=tk.PhotoImage(master=self.window,data=f\"P6\\n{self.seed['w']} {self.seed['h']}\\n255\\n\".encode()+data,format='PPM');self.canvas.create_image(0,0,image=self.seed_image,anchor='nw');self.status.set('Drag a subject box on the frame.')","""self.seed_ready=True;self.seed_image=tk.PhotoImage(master=self.window,data=f"P6\\n{self.seed['w']} {self.seed['h']}\\n255\\n".encode()+data,format='PPM');self.canvas.delete('all');self.canvas.create_image(0,0,image=self.seed_image,anchor='nw')
                    box=self.roi if self.frame_index==0 else self.anchors.get(self.frame_index)
                    if box:
                        w,h=self.seed['w'],self.seed['h'];self.canvas.create_rectangle(box[0]*w,box[1]*h,box[2]*w,box[3]*h,outline='#ec4c89',width=2,tags='selection')
                    self.status.set('Choose automatic analysis or drag a subject box.' if not self.frame_index else 'Drag a correction box on this frame and analyze again.')
                    self.ready()
                    if self.result and not self.result['uncertain']:self.apply_btn.configure(state='normal')""")
    s=replace(s,"if uncertain:self.status.set(f\"Tracking uncertain at {uncertain[0]:.1f}s; {len(uncertain)} uncertain samples. Subject estimate held on uncertain frames. Select a different subject or use manual focus. Preview only.\"+suffix)","if uncertain:\n                        self.seek_var.set(f'{uncertain[0]:.1f}');self.status.set(f\"Tracking uncertain at {uncertain[0]:.1f}s; {len(uncertain)} flagged samples. Load that correction frame, select subject and reanalyze. Preview only.\"+suffix)")
    s=replace(s,"else:self.status.set('Tracking preview ready. Review before applying.'+suffix);self.apply_btn.configure(state='normal')","else:self.status.set('Review the path • '+self.result['backend']+suffix);self.apply_btn.configure(state='normal')")
    s=replace(s,"self.live_spec(s['options'],s['roi'])!=s","self.live_spec(s['options'],s['roi'],sorted(self.anchors.items()))!=s")
    start=s.index("            points=self.result['points'];c=a.config_data()");end=s.index('            from shorts_engine import plan',start)
    s=s[:start]+"            c=tracker.apply_config(a.config_data(),self.result)\n"+s[end:]
    return s

def assemble(source,output):
    source=Path(source);output=Path(output)
    assert sha(source.read_bytes())==source.with_name(source.name+'.sha256').read_text().split()[0]
    with zipfile.ZipFile(source) as z:
        raw=z.read('package_manifest.json');assert sha(raw)=='c0fa05897db0752b1573967949cffdacee17d6c0b42175b13b36c2dbfc8d996a'
        m=json.loads(raw);assert m['version']=='1.3.3'
        assert set(z.namelist())==set(m['files'])|{'package_manifest.json'}
        d={n:z.read(n) for n in m['files']};assert all(sha(d[n])==h for n,h in m['files'].items())
    for name in ('tracking140.py','camera140.py','sam140.py'):
        d[name]=(HERE/name).read_text(encoding='utf-8').encode()
    d['tracking_ui140.py']=patch_ui(d['tracking_ui132.py'].decode()).encode()
    s=d['studio.py'].decode()
    s=replace(s,'import tracking_ui132\n','import tracking_ui132\nimport tracking_ui140\n')
    s=replace(s,"        self.tracking=tracking_ui132.Tracking(self,SETTINGS.parent)","        self.legacy_tracking=tracking_ui132.Tracking(self,SETTINGS.parent)\n        self.tracking=tracking_ui140.Tracking(self,SETTINGS.parent)")
    s=replace(s,'text="Smart Tracking (experimental)"','text="Smart Tracking (development)"')
    s=replace(s,'        self.automation=automation130.Automation','        ttk.Button(self.tabs[2],text="Basic tracker (no extra dependencies)",command=self.legacy_tracking.open).grid(row=19,column=0,columnspan=3,sticky="ew",pady=6)\n        self.automation=automation130.Automation')
    s=replace(s,'        self.tracking.close()\n','        self.tracking.close();self.legacy_tracking.close()\n')
    s=replace(s,"self.title(f'WEHAT Studio — v{updater.VERSION}')","self.title('WEHAT Studio — 1.4.0 DEVELOPMENT')")
    # Development builds use a separate preferences directory and never check for production updates.
    s=replace(s,"self.auto_updates=tk.BooleanVar(value=prefs.get('auto_updates',True))","self.auto_updates=tk.BooleanVar(value=False)")
    s=replace(s,"/'Roblox Shorts Studio'/'settings.json'","/'WEHAT Studio Development'/'settings.json'")
    s=replace(s,"Path.home()/'Videos'/'WEHAT Studio'","Path.home()/'Videos'/'WEHAT Studio Development'")
    s=replace(s,"        self.after(1100,lambda:desktop_integration.startup(self))","        # No production shortcuts or compact-folder changes in development.")
    s=replace(s,"    def check_updates(self,manual=False):","    def check_updates(self,manual=False):\n        self.update_status.set('Development build: production updates disabled.');return\n    def _production_check_updates_disabled(self,manual=False):")
    d['studio.py']=s.encode()
    s=d['shorts_engine.py'].decode()
    s=replace(s,'import quality133 as quality','import quality133 as quality\nimport camera140')
    start=s.index('        x=f"({s[\'x0\']:.6f}');end=s.index('\n        return f"{base},crop',start)
    s=s[:start]+"        x=camera140.expression(s,'x');y=camera140.expression(s,'y')"+s[end:]
    s=replace(s,"        else:\n            for i,s in enumerate(segments):","        else:\n            segments=camera140.merge_segments(segments)\n            for i,s in enumerate(segments):")
    d['shorts_engine.py']=s.encode()
    s=d['automation130.py'].decode()
    s=replace(s,'def execute(job,renderer=None):','def execute(job,renderer=None,progress=lambda _:None):')
    s=replace(s,"    if job['mode']=='batch':c=batch_config(c,p,job['seconds'],engine.probe(p))","""    if job['mode']=='batch':
        meta=engine.probe(p);c=batch_config(c,p,job['seconds'],meta)
        if job.get('tracking_options'):
            import tracking140
            opt=job['tracking_options']
            if tracking140.model_signature(opt)!=job['model_signature']:raise ValueError('Tracking model changed since queueing. Requeue the clip.')
            c=tracking140.prepare_batch(c,meta,opt,threading.Event(),progress)""")
    s=replace(s,"        self.seconds=tk.StringVar(master=app,value=str(data.get('batch_seconds','25')))","        self.seconds=tk.StringVar(master=app,value=str(data.get('batch_seconds','25')))\n        self.batch_tracking=tk.BooleanVar(master=app,value=bool(data.get('batch_tracking',False)))")
    s=replace(s,"        self.table.bind('<<TreeviewSelect>>',self.show_detail)","        self.table.bind('<<TreeviewSelect>>',self.show_detail)\n        ttk.Checkbutton(p,text='AI tracking for batch (remember model in Tracking first)',variable=self.batch_tracking,command=self.save).grid(row=16,column=0,columnspan=3,sticky='w',pady=6)")
    s=replace(s,"'batch_seconds':self.seconds.get(),'clips'","'batch_seconds':self.seconds.get(),'batch_tracking':self.batch_tracking.get(),'clips'")
    s=replace(s,"        self.jobs.append(job)\n    def add_current","""        if mode=='batch' and self.batch_tracking.get():
            import tracking140
            opt=self.app.tracking.options(cfg['channel'])
            if opt['mode'] not in ('AI model','SAM 2.1 + detector'):raise ValueError('Remember a compatible local recognition model for this channel first.')
            job['tracking_options']=opt;job['model_signature']=tracking140.model_signature(opt)
        self.jobs.append(job)
    def add_current""")
    s=replace(s,"execute(work)))","execute(work,progress=lambda p:self.events.put(('tracking',work['id'],True,p)))))")
    s=replace(s,"                else:\n                    j=next(x for x in self.jobs if x['id']==ident)","                elif kind=='tracking':\n                    if ident==self.current:self.queue_status.set(f'AI tracking analysis: {result}%')\n                else:\n                    j=next(x for x in self.jobs if x['id']==ident)")
    d['automation130.py']=s.encode()
    s=d['changelog_ui.py'].decode()
    s=replace(s,"Experimental subject following. Select a subject in the first trimmed frame, analyze locally, and review the automatically generated silent vertical preview. Uncertain results cannot be applied.","Advanced local tracking development: visual suggestion, optional ONNX detector, click selection, manual correction anchors, smooth camera and review. Uncertain results cannot be applied. Use basic tracker without additional packages.")
    d['changelog_ui.py']=s.encode()
    for n,b in d.items():
        if n.endswith(('.py','.pyw')):compile(b,n,'exec')
        p=output/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
    print('Isolated development build assembled; production updater and release tag unchanged.')
if __name__=='__main__':assemble(sys.argv[1],sys.argv[2])
