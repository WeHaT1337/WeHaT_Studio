"""Create Beta 2 from the exact published Beta 1 archive; no changes to 1.3.3."""
import hashlib,sys,zipfile,shutil
from pathlib import Path
HERE=Path(__file__).resolve().parent
BASE='9c3e3cf2e1d9f2be864ea7f804d41f959790852de133cb479bf2eef89e17a0e9'
OLD='WEHAT_Studio_1.4.0_Beta_1';NEW='WEHAT_Studio_1.4.0_Beta_2'
def replace(s,a,b):
    if s.count(a)!=1:raise ValueError(('Unexpected Beta 1 source',a[:140],s.count(a)))
    return s.replace(a,b,1)
def build(source,stage,out):
    source,stage,out=map(Path,(source,stage,out))
    assert hashlib.sha256(source.read_bytes()).hexdigest()==BASE
    root=stage/NEW;root.mkdir(parents=True,exist_ok=False)
    with zipfile.ZipFile(source) as z:
        for i in z.infolist():
            p=Path(i.filename)
            if i.is_dir():continue
            if p.parts[0]!=OLD or '..' in p.parts or p.is_absolute() or len(p.parts)<2:raise ValueError('Unsafe archive entry')
            dest=root.joinpath(*p.parts[1:]);dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(z.read(i))
    for n in ('identity_beta2.py','runtime_beta2.py'):
        shutil.copyfile(HERE/n,root/n)
    def patch(name,fn):
        p=root/name;s=p.read_text(encoding='utf-8');p.write_text(fn(s),encoding='utf-8')
    def tracker(s):
        s=replace(s,'VERSION=4','VERSION=5')
        s=replace(s,'PW,PH=108,192','PW,PH=180,320')
        s=replace(s,'scale=min(640/width,360/height,1)','scale=min(960/width,540/height,1)')
        return s
    patch('tracking140.py',tracker)
    def sam(s):
        s=replace(s,'WINDOW=48','WINDOW=72\nfrom identity_beta2 import Guard as AdaptiveGuard, MAX_GAP')
        s=replace(s,'guard=Guard(w,h,opts[\'sensitivity\'])','guard=AdaptiveGuard(w,h,opts[\'sensitivity\'])')
        s=replace(s,'last_mask=None;last_image=None','last_mask=None;last_image=None;trusted_mask=None;trusted_image=None;gap=[]')
        s=replace(s,'        nonlocal last_box,last_mask,last_image','        nonlocal last_box,last_mask,last_image,trusted_mask,trusted_image,gap')
        s=replace(s,"            last_mask=None\n        else:last_box=box;last_mask=mask.copy();confidence.append(1.)","""            last_mask=None
            if trusted_mask is not None and len(gap)<=MAX_GAP:gap.append(image)
        else:
            last_box=box;last_mask=mask.copy();confidence.append(1.)
            trusted_mask=last_mask;trusted_image=image;gap=[]""")
        a=s.index('        # A failed previous window cannot silently initialize from a stale box.');b=s.index('        with tempfile.TemporaryDirectory',a)
        s=s[:a]+'''        # Carry the last verified mask on its exact frame, plus a bounded gap.
        # Earlier rejected samples remain flagged; no blind continuation after a cut.
        if not manual and (trusted_mask is None or len(gap)>MAX_GAP or guard.blocked):
            for image in items:append(image,None,False,scene_change(last_image,image))
            return
        prefix_frames=[] if manual else [trusted_image]+gap
        prefix=len(prefix_frames)
        inference_items=prefix_frames+items
'''+s[b:]
        s=replace(s,'mask=last_mask)','mask=trusted_mask)')
        s=replace(s,'        if box is None:\n            t=round(len(boxes)/tr.RATE,3);','        if box is None:\n            if manual:guard.blocked=True;trusted_mask=None;trusted_image=None;gap=[]\n            t=round(len(boxes)/tr.RATE,3);')
        s=replace(s,"'failure_reasons':reasons}","'failure_reasons':reasons,'adapted_seconds':[round(i/tr.RATE,3) for i in guard.adapted],'recovered_seconds':[round(i/tr.RATE,3) for i in guard.recovered],'analysis_resolution':[w,h],'memory_window':WINDOW}")
        # A rejected initial/correction prompt must not poison the trusted anchor.
        s=replace(s,"box=None;reason='mask does not match the selected box';guard.blocked=True","box=None;reason='mask does not match the selected box';guard.blocked=True;trusted_mask=None;trusted_image=None;gap=[]")
        # Export the new guard for tests and diagnostics, keep the old class only as reference.
        s=replace(s,'class Guard:\n','class LegacyGuard:\n')
        s += '\nGuard=AdaptiveGuard\n'
        return s
    patch('sam140.py',sam)
    def ai(s):
        s=replace(s,'from tkinter import ttk, messagebox, filedialog','from tkinter import ttk, messagebox, filedialog\nimport runtime_beta2\nimport studio_theme')
        # Shared AI resources live at Beta 1's existing location, while editor state is new.
        a=s.index("    lock=ENV/'install.lock'");b=s.index("    env=os.environ.copy()",a)
        s=s[:a]+"""    with runtime_beta2.install_lock(ENV,emit):
        return _install_locked(kind,cancel,emit)

def _install_locked(kind,cancel,emit):
    target=ENV/(kind+'-'+uuid.uuid4().hex[:12]);runner=Runner(cancel,emit)
"""+s[b:]
        s=replace(s,'    finally:lock.unlink(missing_ok=True)\n','')
        s=replace(s,"beta='1.4.0-beta.1'","beta='1.4.0-beta.2'")
        s=replace(s,"note='Uncertainty flags are not measured tracking accuracy. Review footage manually.')","adapted_seconds=result.get('adapted_seconds',[]),recovered_seconds=result.get('recovered_seconds',[]),analysis_resolution=result.get('analysis_resolution'),memory_window=result.get('memory_window'),note='Uncertainty flags are not measured tracking accuracy. Review footage manually.')")
        s=replace(s,"'WEHAT AI Engine — Beta 1'","'WEHAT AI Engine — Beta 2'")
        s=replace(s,"self.log=tk.Text(body,wrap='word',height=10,font=a.ui_font);","p=studio_theme.palette(a);self.log=tk.Text(body,wrap='word',height=10,font=a.ui_font,bg=p['field'],fg=p['fg'],insertbackground=p['fg'],selectbackground=p['accent'],relief='flat');")
        s=replace(s,"        for name in CHECKPOINTS:","        b=ttk.Button(body,text='Recover interrupted setup',command=self.recover_setup);b.pack(anchor='w',pady=4);self.buttons.append(b)\n        for name in CHECKPOINTS:")
        s=replace(s,'    def start_install(self,kind):',"""    def recover_setup(self):
        if self.busy:return
        if not messagebox.askyesno('Recover interrupted setup','Close ALL other Beta 1 and Beta 2 installers first. Remove only the interrupted setup lock? Installed environments and models are kept.',parent=self.window):return
        self.start(lambda c,e:'Interrupted setup lock cleared.' if runtime_beta2.recover_legacy(ENV) else 'No interrupted lock found.')
    def start_install(self,kind):""")
        return s
    patch('ai_beta1.py',ai)
    def studio(s):
        s=s.replace('WEHAT Studio Beta 1','WEHAT Studio Beta 2').replace('1.4.0 Beta 1','1.4.0 Beta 2').replace('Smart Tracking (Beta 1)','Smart Tracking (Beta 2)').replace('Beta 1: automatic','Beta 2: automatic')
        return s
    patch('studio.py',studio)
    patch('updater.py',lambda s:s.replace('WEHAT Studio Beta 1','WEHAT Studio Beta 2').replace('1.4.0-beta.1','1.4.0-beta.2'))
    patch('desktop_integration.py',lambda s:s.replace('WEHAT Studio Beta 1','WEHAT Studio Beta 2').replace('WeHaT.Studio.Beta1','WeHaT.Studio.Beta2'))
    patch('changelog_ui.py',lambda s:s.replace('1.4.0 Beta 1','1.4.0 Beta 2'))
    def ui(s):
        s=replace(s,"import time\n","import time\nimport traceback\n")
        s=replace(s,"try:self.preferences=json.loads((self.root/'tracking-preferences.json').read_text(encoding='utf-8'))","try:self.preferences=json.loads((self.root.parent/'WEHAT Studio Beta 1'/'tracking-v140-preferences.json').read_text(encoding='utf-8'))")
        s=replace(s,"'Smart Tracking — Beta 1'","'Smart Tracking — Beta 2'")
        s=replace(s,"top.geometry(f'{min(820,a.winfo_screenwidth()-60)}x{min(740,a.winfo_screenheight()-90)}');top.minsize(480,380)","top.geometry(f'{min(1320,a.winfo_screenwidth()-60)}x{min(860,a.winfo_screenheight()-90)}');top.minsize(min(1040,a.winfo_screenwidth()-60),min(600,a.winfo_screenheight()-90))")
        s=replace(s,"        scroll=tk.Canvas(body,highlightthickness=0,bg=studio_theme.palette(a)['bg']);scroll.pack(side='left',fill='both',expand=True)\n        sb=ttk.Scrollbar(body,command=scroll.yview);sb.pack(side='right',fill='y');scroll.configure(yscrollcommand=sb.set)","""        statusbar=ttk.Frame(body);statusbar.pack(side='bottom',fill='x',pady=6)
        self.progress=ttk.Progressbar(statusbar,maximum=100);self.progress.pack(fill='x',pady=3)
        self.status=tk.StringVar(master=top,value='Loading first frame…')
        ttk.Label(statusbar,textvariable=self.status,wraplength=min(1000,a.winfo_screenwidth()-130)).pack(anchor='w')
        self.speed=tk.StringVar(master=top,value='');ttk.Label(statusbar,textvariable=self.speed).pack(anchor='w')
        review=ttk.Frame(body,padding=(10,0));review.pack(side='right',fill='y')
        ttk.Label(review,text='VERTICAL PREVIEW',font=a.bold_font).pack(anchor='center',pady=5)
        self.preview=tk.Label(review,bg=studio_theme.palette(a)['bg'],text='Analyze to preview',fg=studio_theme.palette(a)['fg'],font=a.ui_font,width=24);self.preview.pack(pady=5)
        self.preview_status=tk.StringVar(master=top);ttk.Label(review,textvariable=self.preview_status,wraplength=260).pack(anchor='center')
        self.paused=False
        ttk.Button(review,text='Pause / resume preview',command=self.toggle_preview).pack(fill='x',pady=5)
        ttk.Button(review,text='Review first warning',command=self.review_warning).pack(fill='x',pady=4)
        left=ttk.Frame(body);left.pack(side='left',fill='both',expand=True)
        scroll=tk.Canvas(left,highlightthickness=0,bg=studio_theme.palette(a)['bg']);scroll.pack(side='left',fill='both',expand=True)
        sb=ttk.Scrollbar(left,command=scroll.yview);sb.pack(side='right',fill='y');scroll.configure(yscrollcommand=sb.set)""")
        s=replace(s,"        ttk.Label(panel,text='Automatic visual suggests a textured central region, not a recognized character. AI model uses a trusted local ONNX detector. SAM 2.1 follows a selected object using video memory; hybrid mode initializes it with your local recognition detector. Click to track uses template matching. All paths require review.',wraplength=460).pack(anchor='w',pady=6)","        ttk.Label(panel,text='For SAM box mode, draw a rectangle around your character. Hybrid mode needs a compatible local ONNX detector. Review all camera paths.',wraplength=560).pack(anchor='w',pady=5)")
        s=replace(s,"        self.canvas=tk.Canvas(panel,width=self.seed['w'],height=self.seed['h'],highlightthickness=0,bg='#181818');self.canvas.pack(pady=5)","        self.dw=min(640,self.seed['w'],max(240,min(1040,a.winfo_screenwidth()-60)-365));self.dh=max(1,round(self.seed['h']*self.dw/self.seed['w']))\n        self.canvas=tk.Canvas(panel,width=self.dw,height=self.dh,highlightthickness=0,bg='#181818');self.canvas.pack(pady=5)")
        a=s.index("        self.progress=ttk.Progressbar(panel,maximum=100);");b=s.index("        self.analyze_btn=",a)
        s=s[:a]+s[b:]
        s=replace(s,"        return max(0,min(self.seed['w'],e.x)),max(0,min(self.seed['h'],e.y))","        return max(0,min(self.dw,e.x)),max(0,min(self.dh,e.y))")
        s=replace(s,"w,h=self.seed['w'],self.seed['h'];box=[min(x,a)/w,min(y,b)/h,max(x,a)/w,max(y,b)/h]","w,h=self.dw,self.dh;box=[min(x,a)/w,min(y,b)/h,max(x,a)/w,max(y,b)/h]")
        s=replace(s,"self.seed_ready=True;self.seed_image=tk.PhotoImage(master=self.window,data=f\"P6\\n{self.seed['w']} {self.seed['h']}\\n255\\n\".encode()+data,format='PPM');","self.seed_ready=True;cv,np=tracker.libraries();small=cv.resize(np.frombuffer(data,np.uint8).reshape(self.seed['h'],self.seed['w'],3),(self.dw,self.dh),interpolation=cv.INTER_AREA);self.seed_image=tk.PhotoImage(master=self.window,data=f'P6\\n{self.dw} {self.dh}\\n255\\n'.encode()+small.tobytes(),format='PPM');")
        s=replace(s,"w,h=self.seed['w'],self.seed['h'];self.canvas.create_rectangle","w,h=self.dw,self.dh;self.canvas.create_rectangle")
        s=replace(s,"if event=='progress':self.progress.configure(value=data);continue","if event=='progress':\n                    self.progress.configure(value=data);self.speed.set(f'Analysis {data}% • {time.perf_counter()-self.analysis_started:.1f}s elapsed');continue")
        s=replace(s,"self.result,self.raw,cached=data;self.report=","self.result,self.raw,cached=data;self.paused=False;self.report=")
        s=replace(s,"                    uncertain=self.result['uncertain'];suffix=","                    self.speed.set(f\"{self.report['elapsed_seconds']:.2f}s • {self.result['backend']}\")\n                    uncertain=self.result['uncertain'];suffix=")
        s=replace(s,"        if not self.raw or not self.result or not self.window:return","        if not self.raw or not self.result or not self.window or self.paused:return")
        s=replace(s,"        self.photo=tk.PhotoImage(master=self.window,data=f'P6\\n{tracker.PW} {tracker.PH}\\n255\\n'.encode()+self.raw[i*size:(i+1)*size],format='PPM').zoom(2)","        cv,np=tracker.libraries();frame=np.frombuffer(self.raw[i*size:(i+1)*size],np.uint8).reshape(tracker.PH,tracker.PW,3);frame=cv.resize(frame,(270,480),interpolation=cv.INTER_LINEAR)\n        self.photo=tk.PhotoImage(master=self.window,data=b'P6\\n270 480\\n255\\n'+frame.tobytes(),format='PPM')")
        s=replace(s,"self.preview.configure(image=self.photo,text='')","self.preview.configure(image=self.photo,text='',width=270,height=480)")
        s=replace(s,"self.preview.configure(image='',text='Analyze to update the tracking preview.')","self.preview.configure(image='',text='Analyze to update the tracking preview.',width=24,height=0)")
        s=replace(s,"    def apply(self):","""    def toggle_preview(self):
        if not self.result:return
        self.paused=not self.paused
        if self.preview_job:self.window.after_cancel(self.preview_job);self.preview_job=None
        if not self.paused:self.play()
    def review_warning(self):
        if self.running or not self.result or not self.result['uncertain']:return
        self.seek_var.set(str(self.result['uncertain'][0]));self.load_correction()
    def apply(self):""")
        s=replace(s,"            except Exception as e:events.put(('error',kind,str(e)))","            except Exception as e:\n                try:\n                    self.root.mkdir(parents=True,exist_ok=True);(self.root/'tracking-error.log').write_text(traceback.format_exc(),encoding='utf-8')\n                except OSError:pass\n                events.put(('error',kind,str(e)))")
        return s
    patch('tracking_ui140.py',ui)
    (root/'START_BETA.pyw').write_text('''"""Beta 2 launcher: select installed AI environment and initialize windowless output."""
import os,sys,subprocess,traceback
from pathlib import Path
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
try:
    if not (HERE/'ai_beta1.py').is_file():raise RuntimeError('Extract the ENTIRE Beta 2 ZIP before launching.')
    import runtime_beta2
    data=Path(os.environ.get('LOCALAPPDATA',str(Path.home()/'.config')))/'WEHAT Studio Beta 2'
    runtime_beta2.ensure_streams(data)
    import ai_beta1
    env=ai_beta1.active_env()
    if env and Path(sys.prefix).resolve()!=env:
        exe=ai_beta1.python_for(env,windowed=True)
        if not exe.is_file():raise RuntimeError('Configured AI environment is missing its Python executable.')
        subprocess.Popen([str(exe),str(Path(__file__).resolve())],cwd=str(HERE));sys.exit(0)
    if not (3,10)<=sys.version_info[:2]<=(3,12) or sys.maxsize<2**32:
        raise RuntimeError('Use 64-bit Python 3.12 and START_BETA.cmd. No need to uninstall other Python versions.')
    from studio import Studio
    Studio().mainloop()
except Exception:
    import tkinter.messagebox as mb
    p=Path.home()/'WEHAT_Beta2_startup_error.txt';p.write_text(traceback.format_exc(),encoding='utf-8')
    mb.showerror('WEHAT Studio Beta 2','Startup failed. Details: '+str(p))
''',encoding='utf-8')
    (root/'START_BETA.cmd').write_text('@echo off\ncd /d "%~dp0"\nwhere py.exe >nul 2>nul\nif errorlevel 1 goto missing\npy -3.12 -c "import tkinter,sys; assert sys.maxsize>2**32" >nul 2>nul\nif errorlevel 1 goto missing\npy -3.12 "%~dp0START_BETA.pyw"\nexit /b\n:missing\necho Install 64-bit Python 3.12: py install 3.12\npause\n',encoding='utf-8')
    (root/'START_HERE.txt').write_text('''WEHAT STUDIO 1.4.0 BETA 2 — SEPARATE TEST BUILD

Extract this entire ZIP into a new folder. Close Beta 1 and open START_BETA.cmd.
Requires Python 3.12 64-bit and FFmpeg on PATH. If Beta 1 CUDA setup succeeded,
Beta 2 reuses the same optional AI runtime and verified Tiny/Small checkpoints.
Do NOT reinstall those. Settings > AI Engine > Check hardware.
Beta 2 has its own editor settings and cache; reads existing Beta 1 tracking preferences.
Do not run simultaneous AI installations in the two betas.

Test the same 34.58–44.58 second replay trim and SAM box selection as Beta 1.
The analysis now uses higher-resolution input (up to 960x540), 72-sample memory
windows, conservative adaptive appearance memory and short-gap recovery.
Earlier uncertain samples stay flagged. Automatic recognition still needs a compatible
trained detector; no trained game-specific model is bundled. Review every camera path.
Save local analysis reports from the tracking window. GPU speed and gameplay
accuracy of these changes require retesting. No automatic stable update.
''',encoding='utf-8')
    (root/'CHANGELOG.txt').write_text('1.4.0-beta.2 — Tracking recovery and usability\nAdaptive appearance memory, confirmed short-gap recovery, bounded verified-mask handoff, higher-resolution analysis and preview, side-by-side review, fixed progress, safe console streams, Python launcher and setup recovery. Reuses Beta 1 AI runtime/models. Separate settings; no stable update.\n\n'+(root/'CHANGELOG.txt').read_text(encoding='utf-8'),encoding='utf-8')
    for p in root.rglob('*'):
        if p.suffix in ('.py','.pyw'):compile(p.read_bytes(),str(p),'exec')
    out.mkdir(parents=True,exist_ok=True);target=out/(NEW+'.zip')
    with zipfile.ZipFile(target,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for p in sorted(root.rglob('*')):
            if p.is_file():z.write(p,Path(NEW)/p.relative_to(root))
    target.with_name(target.name+'.sha256').write_text(hashlib.sha256(target.read_bytes()).hexdigest()+'  '+target.name+'\n',encoding='ascii')
    print(target)
if __name__=='__main__':build(sys.argv[1],sys.argv[2],sys.argv[3])
