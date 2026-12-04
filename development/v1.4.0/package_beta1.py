"""Package a separate beta; never create a stable updater-compatible archive."""
import hashlib,sys,zipfile,shutil
from pathlib import Path
import assemble
HERE=Path(__file__).resolve().parent
NAME='WEHAT_Studio_1.4.0_Beta_1'
def replace(s,a,b):
    if s.count(a)!=1:raise ValueError(('Unexpected beta baseline',a[:120],s.count(a)))
    return s.replace(a,b,1)
def patch(p,fn):p.write_text(fn(p.read_text(encoding='utf-8')),encoding='utf-8')
def build(baseline,stage,out):
    stage=Path(stage);root=stage/NAME;out=Path(out)
    if root.exists():raise FileExistsError(root)
    assemble.assemble(baseline,root)
    for n in ('ai_beta1.py','benchmark140.py'):
        shutil.copyfile(HERE/n,root/n)
    # No production manifest or updater launcher in beta. Stable installer cannot consume it.
    (root/'package_manifest.json').unlink(missing_ok=True)
    (root/'START_STUDIO.pyw').unlink(missing_ok=True)
    (root/'START_STUDIO.vbs').unlink(missing_ok=True)
    def studio(s):
        s=replace(s,'import tracking_ui140\n','import tracking_ui140\nimport ai_beta1\n')
        s=replace(s,"/'WEHAT Studio Development'/'settings.json'","/'WEHAT Studio Beta 1'/'settings.json'")
        s=replace(s,"/'Videos'/'WEHAT Studio Development'","/'Videos'/'WEHAT Studio Beta 1'")
        s=replace(s,"self.title('WEHAT Studio — 1.4.0 DEVELOPMENT')","self.title('WEHAT Studio — 1.4.0 Beta 1')")
        s=replace(s,'        self.tracking=tracking_ui140.Tracking(self,SETTINGS.parent)','        self.tracking=tracking_ui140.Tracking(self,SETTINGS.parent)\n        self.ai_manager=ai_beta1.Manager(self)')
        s=replace(s,'text="Smart Tracking (development)"','text="Smart Tracking (Beta 1)"')
        s=replace(s,'        if self.player:self.player.close()\n        self.tracking.close();','        if self.ai_manager.busy:messagebox.showinfo("AI setup","Cancel setup and let it stop before closing.");return\n        if self.player:self.player.close()\n        self.tracking.close();')
        s=replace(s,"        self.update_status.set('Development build: production updates disabled.');return","        self.update_status.set('Beta 1: automatic stable updates are disabled.');return")
        # No production update startup marker or helper actions.
        a=s.index("        if os.environ.get('WEHAT_STARTUP_MARKER'):");b=s.index("        try:executable('ffmpeg')",a)
        s=s[:a]+s[b:]
        return s
    patch(root/'studio.py',studio)
    def desktop(s):
        s=replace(s,"APP_ID='WeHaT.Studio.Editor'","APP_ID='WeHaT.Studio.Beta1'")
        s=replace(s,"/'WEHAT Studio'\n","/'WEHAT Studio Beta 1'\n")
        s=replace(s,"LINK='WEHAT Studio.lnk'","LINK='WEHAT Studio Beta 1.lnk'")
        return s
    patch(root/'desktop_integration.py',desktop)
    def settings(s):
        s=replace(s,"appearance,behaviour,performance,shortcuts,tracking,updates,log,about=[nav.page(name,scroll=name!='Changelog') for name in ('Appearance','Behaviour','Performance & storage','Shortcuts','Tracking','Updates','Changelog','About')]","appearance,behaviour,performance,shortcuts,tracking,ai,updates,log,about=[nav.page(name,scroll=name!='Changelog') for name in ('Appearance','Behaviour','Performance & storage','Shortcuts','Tracking','AI Engine','Updates','Changelog','About')]")
        s=replace(s,"    ttk.Label(updates,text='Updates — v'+updater.VERSION,font=app.heading_font).pack(anchor='w')","    ttk.Label(ai,text='WEHAT AI Engine',font=app.heading_font).pack(anchor='w')\n    ttk.Label(ai,text='Install an isolated local CPU or CUDA runtime, verify official SAM checkpoints, choose a model and run a hardware diagnostic.',wraplength=380).pack(anchor='w',pady=8)\n    ttk.Button(ai,text='Open AI Engine manager',command=app.ai_manager.open).pack(anchor='w',pady=6)\n    ttk.Label(updates,text='1.4.0 Beta 1 — separate installation',font=app.heading_font).pack(anchor='w')")
        a=s.index("    ttk.Checkbutton(updates,text='Check for updates at startup'");b=s.index("    ttk.Label(log",a)
        s=s[:a]+"    ttk.Label(updates,text='This beta never updates or replaces your stable installation. Return to your original Studio folder to use the stable version.',wraplength=380).pack(anchor='w',pady=8)\n"+s[b:]
        s=replace(s,"    ttk.Label(about,text='Version '+updater.VERSION+' — Play. Capture. Create.',wraplength=460).pack(anchor='w',pady=8)","    ttk.Label(about,text='Version 1.4.0 Beta 1 — Play. Capture. Create.',wraplength=460).pack(anchor='w',pady=8)")
        a=s.index("    if os.name=='nt':\n        ttk.Button(about");b=s.index("    top.bind('<Escape>'",a)
        s=s[:a]+s[b:]
        return s
    patch(root/'changelog_ui.py',settings)
    def ui(s):
        s=replace(s,'import tracking140 as tracker','import tracking140 as tracker\nimport ai_beta1\nimport time')
        s=replace(s,"        except (OSError,ValueError,RuntimeError) as e:a.status.set(str(e));return","        except (OSError,ValueError,RuntimeError) as e:\n            a.status.set(str(e));a.ai_manager.open();return")
        s=replace(s,"'Smart Tracking — 1.4.0 development'","'Smart Tracking — Beta 1'")
        s=replace(s,"        self.progress=ttk.Progressbar(panel,maximum=100);","        ttk.Button(panel,text='Save local analysis report',command=self.save_report).pack(anchor='w',pady=4)\n        self.progress=ttk.Progressbar(panel,maximum=100);")
        s=replace(s,"self.invalidate();self.result_spec=s;self.progress.configure(value=0);","self.invalidate();self.result_spec=s;self.analysis_started=time.perf_counter();self.report=None;self.progress.configure(value=0);")
        s=replace(s,"self.result,self.raw,cached=data;self.progress.configure(value=100);self.index=0","self.result,self.raw,cached=data;self.report=ai_beta1.report_data(self.result,time.perf_counter()-self.analysis_started,cached,self.result_spec['options']['model']);self.progress.configure(value=100);self.index=0")
        s=replace(s,"    def stop(self):","    def save_report(self):\n        if not self.result or not getattr(self,'report',None):self.status.set('Analyze a clip first.');return\n        p=filedialog.asksaveasfilename(parent=self.window,defaultextension='.json',initialfile='WEHAT_AI_tracking.json',filetypes=[('JSON report','*.json')])\n        if p:\n            try:Path(p).write_text(json.dumps(self.report,indent=2),encoding='utf-8');self.status.set('Local tracking report saved.')\n            except OSError as e:self.status.set(str(e))\n    def stop(self):")
        return s
    patch(root/'tracking_ui140.py',ui)
    def sam(s):
        s=replace(s,"    checkpoint=s['model_signature'][0];cfg=CONFIGS[Path(checkpoint).name]","    checkpoint=s['model_signature'][0]\n    from ai_beta1 import verify_model\n    verify_model(checkpoint);cfg=CONFIGS[Path(checkpoint).name]")
        s=replace(s,"    predictor,torch,device=predictor_factory(s)","    predictor,torch,device=predictor_factory(s)\n    if device=='cuda':torch.cuda.reset_peak_memory_stats()")
        s=replace(s,"        raw=tr.make_preview(s,points,zoom,len(boxes),cancel,progress) if preview else b''","        if device=='cuda':\n            result['peak_cuda_allocated_mib']=round(torch.cuda.max_memory_allocated()/2**20,1)\n            result['peak_cuda_reserved_mib']=round(torch.cuda.max_memory_reserved()/2**20,1)\n        raw=tr.make_preview(s,points,zoom,len(boxes),cancel,progress) if preview else b''")
        return s
    patch(root/'sam140.py',sam)
    # No stable version claims in project metadata or recovery header; beta updater remains disabled.
    def updater(s):
        s=replace(s,"VERSION = '1.3.3'","VERSION = '1.4.0-beta.1'")
        s=replace(s," / 'WEHAT Studio'"," / 'WEHAT Studio Beta 1'")
        return s
    patch(root/'updater.py',updater)
    (root/'START_BETA.pyw').write_text('''"""Separate Beta 1 launcher; optional runtime is selected on restart."""
import os,sys,subprocess,traceback
from pathlib import Path
sys.dont_write_bytecode=True
try:
    import ai_beta1
    env=ai_beta1.active_env()
    if env and Path(sys.prefix).resolve()!=env:
        exe=ai_beta1.python_for(env,windowed=True)
        if exe.is_file():
            subprocess.Popen([str(exe),str(Path(__file__).resolve())],cwd=str(Path(__file__).resolve().parent))
            sys.exit(0)
    from studio import Studio
    Studio().mainloop()
except Exception:
    import tkinter.messagebox as mb
    p=Path.home()/'WEHAT_Beta1_startup_error.txt'
    p.write_text(traceback.format_exc(),encoding='utf-8')
    mb.showerror('WEHAT Studio Beta 1','Startup failed. Details: '+str(p))
''',encoding='utf-8')
    (root/'START_BETA.cmd').write_text('@echo off\ncd /d "%~dp0"\nwhere pyw.exe >nul 2>nul\nif errorlevel 1 goto fallback\npy.exe -3.12 -c "import tkinter" >nul 2>nul\nif errorlevel 1 goto fallback\nstart "" pyw.exe -3.12 "%~dp0START_BETA.pyw"\nexit /b\n:fallback\nstart "" pythonw.exe "%~dp0START_BETA.pyw"\n',encoding='utf-8')
    (root/'START_HERE.txt').write_text('''WEHAT STUDIO 1.4.0 BETA 1 — SEPARATE TEST BUILD

1. Extract the entire named beta folder into a NEW location. Never extract it over 1.3.3.
2. Use 64-bit Python 3.12 (with Tcl/Tk) and FFmpeg/FFprobe on PATH.
3. Double-click START_BETA.cmd (Python 3.12) or START_BETA.pyw (compatible Python).
4. Settings > AI Engine > Open AI Engine manager.
5. Install NVIDIA CUDA (requires adequate driver and free disk space) or CPU runtime.
   Only beta-local virtual environments are modified. Downloads can be several GB.
   Allow at least 12 GiB free for CUDA, 5 GiB for CPU; additional space may be needed.
6. Download/verify SAM 2.1 Tiny. Use for channel, then close and reopen Beta 1.
7. Check hardware in AI Engine. Save the hardware report if desired.
8. Load a short replay, trim to 5–10 seconds initially, Zoom & Speed > Smart Tracking.
9. Choose SAM 2.1 (box), drag a tight subject rectangle in the first trimmed frame, analyze.
   If a tracking warning appears, load the flagged correction frame and select the target again.
   Uncertain paths are blocked; review successful paths before applying.
10. Save the local analysis report from Smart Tracking. Compare Tiny with Small if needed.
    Report is diagnostic, not measured accuracy. No recordings are uploaded.
11. Preview the actual edit, export using existing H.264/HEVC/AV1 options.

Native Windows CUDA and actual game accuracy are experimental. A trained game-specific
recognition detector is NOT included. Hybrid mode needs your compatible trusted ONNX detector.
SAM code and weights are Apache 2.0; upstream source and licenses:
https://github.com/facebookresearch/sam2
https://github.com/facebookresearch/sam2/blob/main/INSTALL.md
https://pytorch.org/get-started/previous-versions/
The optional runtime installs pinned PyTorch 2.7.1/torchvision 0.22.1 and SAM source revision
2b90b9f5ceec907a1c18123530e92e794ad901a4, plus OpenCV and dependencies.
The optional SAM CUDA postprocessing extension is disabled. GPU inference uses PyTorch CUDA.
No administrator privileges should be required. Installing Python/FFmpeg is separate.
Beta data: %LOCALAPPDATA%\\WEHAT Studio Beta 1. Stable data is separate.
If setup fails, retry or use CPU. Previous successful runtime remains configured; old runtime
folders are retained for rollback and may consume several GB. Close beta before removing
unused beta-only environments. Do not remove any stable Studio data.
No automatic updates. Return to your existing 1.3.3 folder for daily use.
''',encoding='utf-8')
    (root/'CHANGELOG.txt').write_text('1.4.0-beta.1 — Separate AI testing build\nLocal optional AI runtime setup, verified Tiny/Small checkpoints, CUDA diagnostics, SAM 2.1 tracking, hybrid detector support, manual correction anchors, camera smoothing and local reports. No automatic stable update.\n\n'+(root/'CHANGELOG.txt').read_text(encoding='utf-8'),encoding='utf-8')
    for p in root.rglob('*'):
        if p.suffix in ('.py','.pyw'):compile(p.read_bytes(),str(p),'exec')
    out.mkdir(parents=True,exist_ok=True);target=out/(NAME+'.zip')
    with zipfile.ZipFile(target,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for p in sorted(root.rglob('*')):
            if p.is_file() and '__pycache__' not in p.parts:z.write(p,Path(NAME)/p.relative_to(root))
    target.with_name(target.name+'.sha256').write_text(hashlib.sha256(target.read_bytes()).hexdigest()+'  '+target.name+'\n',encoding='ascii')
    print(target)
if __name__=='__main__':build(sys.argv[1],sys.argv[2],sys.argv[3])
