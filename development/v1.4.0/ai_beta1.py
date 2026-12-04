"""Beta-only AI setup. No downloads unless the user chooses an install/download action."""
import hashlib, json, os, platform, queue, shutil, subprocess, sys, tempfile, threading, time, urllib.request, uuid
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

ROOT=Path(os.environ.get('LOCALAPPDATA',str(Path.home()/'.config')))/'WEHAT Studio Beta 1'
MODELS=ROOT/'models'
ENV=ROOT/'ai-environments'
MARKER=ROOT/'ai-runtime.json'
CHECKPOINTS={
    'Tiny':('sam2.1_hiera_tiny.pt','7402e0d864fa82708a20fbd15bc84245c2f26dff0eb43a4b5b93452deb34be69'),
    'Small':('sam2.1_hiera_small.pt','6d1aa6f30de5c92224f8172114de081d104bbd23dd9dc5c58996f0cad5dc4d38'),
}
MODEL_BASE='https://dl.fbaipublicfiles.com/segment_anything_2/092824/'
SAM_SOURCE='https://github.com/facebookresearch/sam2/archive/2b90b9f5ceec907a1c18123530e92e794ad901a4.zip'
TORCH='2.7.1';VISION='0.22.1'
def digest(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()
def model_path(name):return MODELS/CHECKPOINTS[name][0]
def verify_model(path):
    p=Path(path);expected=next((v[1] for v in CHECKPOINTS.values() if v[0]==p.name),None)
    if not expected or not p.is_file() or not 0<p.stat().st_size<=512*1024**2:raise ValueError('Choose an official Tiny or Small checkpoint.')
    if digest(p)!=expected:raise ValueError('Checkpoint SHA-256 mismatch. Download the official model in Settings → AI Engine.')
    return p
def atomic_json(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,name=tempfile.mkstemp(prefix='.wehat-',dir=path.parent)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:json.dump(data,f,indent=2);f.flush();os.fsync(f.fileno())
        os.replace(name,path)
    finally:Path(name).unlink(missing_ok=True)
def active_env():
    try:
        data=json.loads(MARKER.read_text(encoding='utf-8'))
        name=data['environment']
        if not isinstance(name,str) or not name.startswith(('cpu-','cuda-')) or Path(name).name!=name:return None
        p=(ENV/name).resolve()
        if p.parent!=ENV.resolve() or not (p/'pyvenv.cfg').is_file():return None
        return p
    except (OSError,ValueError,TypeError,KeyError):return None
def python_for(p,windowed=False):
    return p/('Scripts' if os.name=='nt' else 'bin')/('pythonw.exe' if os.name=='nt' and windowed else 'python.exe' if os.name=='nt' else 'python')
def base_python():
    p=Path(getattr(sys,'_base_executable',sys.executable))
    if os.name=='nt' and p.name.lower()=='pythonw.exe':p=p.with_name('python.exe')
    return p
def download(name,cancel,emit):
    p=model_path(name);MODELS.mkdir(parents=True,exist_ok=True)
    if p.exists():
        try:verify_model(p);emit('status',name+' already verified.');return p
        except ValueError:pass
    if shutil.disk_usage(MODELS).free<600*1024**2:raise OSError('Need at least 600 MiB free for model download.')
    fd,tmp=tempfile.mkstemp(prefix='.download-',dir=MODELS);os.close(fd);tmp=Path(tmp)
    try:
        req=urllib.request.Request(MODEL_BASE+p.name,headers={'User-Agent':'WEHAT-Studio-Beta'})
        with urllib.request.urlopen(req,timeout=30) as r,tmp.open('wb') as f:
            total=int(r.headers.get('Content-Length') or 0);n=0;last=0
            while True:
                if cancel.is_set():raise InterruptedError('Cancelled.')
                b=r.read(1024*1024)
                if not b:break
                n+=len(b)
                if n>512*1024**2:raise ValueError('Model exceeds download limit.')
                f.write(b)
                if time.monotonic()-last>.25:
                    emit('status',f'Downloading {name}: {n/1048576:.1f} MiB'+(f' / {total/1048576:.1f} MiB' if total else ''));last=time.monotonic()
        if cancel.is_set():raise InterruptedError('Cancelled.')
        if digest(tmp)!=CHECKPOINTS[name][1]:raise ValueError('Download checksum mismatch; existing model untouched.')
        os.replace(tmp,p);return p
    finally:tmp.unlink(missing_ok=True)

class Runner:
    def __init__(self,cancel,emit):self.cancel=cancel;self.emit=emit;self.process=None
    def run(self,args,env=None):
        if self.cancel.is_set():raise InterruptedError('Cancelled.')
        kw={'creationflags':subprocess.CREATE_NO_WINDOW} if os.name=='nt' else {'start_new_session':True}
        p=subprocess.Popen([str(x) for x in args],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace',env=env,**kw);self.process=p
        lines=queue.Queue(maxsize=256);done=threading.Event()
        def read():
            try:
                for line in p.stdout:
                    if done.is_set():break
                    try:lines.put(line.rstrip(),timeout=.1)
                    except queue.Full:pass
            finally:done.set()
        t=threading.Thread(target=read,daemon=True);t.start();last=[]
        try:
            while p.poll() is None or not done.is_set() or not lines.empty():
                if self.cancel.is_set():raise InterruptedError('Cancelled.')
                try:line=lines.get(timeout=.1)
                except queue.Empty:continue
                last.append(line);last=last[-20:];self.emit('log',line)
            if p.wait()!=0:raise RuntimeError('Setup command failed:\n'+'\n'.join(last[-8:]))
            return '\n'.join(last)
        finally:
            if p.poll() is None:
                if os.name=='nt':subprocess.run(['taskkill','/PID',str(p.pid),'/T','/F'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW)
                else:
                    import signal
                    try:os.killpg(p.pid,signal.SIGTERM)
                    except ProcessLookupError:pass
                try:p.wait(timeout=10)
                except subprocess.TimeoutExpired:p.kill();p.wait()
            done.set();t.join(2)
            if not t.is_alive():p.stdout.close()
            self.process=None

def install(kind,cancel,emit):
    if kind not in ('cpu','cuda'):raise ValueError('Unknown runtime type.')
    if not (3,10)<=sys.version_info[:2]<=(3,12):raise RuntimeError('Beta setup requires 64-bit Python 3.10–3.12. Install Python 3.12 and launch the beta with it.')
    if sys.maxsize<2**32:raise RuntimeError('64-bit Python required.')
    ENV.mkdir(parents=True,exist_ok=True)
    required=12 if kind=='cuda' else 5
    if shutil.disk_usage(ENV).free<required*1024**3:raise OSError(f'Need at least {required} GiB free in the beta data drive.')
    lock=ENV/'install.lock'
    try:fd=os.open(lock,os.O_CREAT|os.O_EXCL|os.O_WRONLY)
    except FileExistsError:raise RuntimeError('Another setup is running, or a previous setup was interrupted. Close all beta windows before removing the beta install.lock file.')
    os.close(fd);target=ENV/(kind+'-'+uuid.uuid4().hex[:12]);runner=Runner(cancel,emit)
    env=os.environ.copy();env['SAM2_BUILD_CUDA']='0';env['PYTHONNOUSERSITE']='1';env['PIP_DISABLE_PIP_VERSION_CHECK']='1'
    env.pop('PYTHONPATH',None);env.pop('PYTHONHOME',None)
    try:
        emit('status','Creating isolated beta AI environment…')
        runner.run([base_python(),'-m','venv',target],env)
        py=python_for(target)
        pip=[py,'-m','pip','--isolated','install','--no-cache-dir']
        runner.run(pip+['setuptools','wheel'],env)
        emit('status','Installing PyTorch and torchvision (large download)…')
        runner.run(pip+[f'torch=={TORCH}',f'torchvision=={VISION}','--index-url','https://download.pytorch.org/whl/'+('cu128' if kind=='cuda' else 'cpu')],env)
        emit('status','Installing computer vision and pinned SAM 2 runtime…')
        runner.run(pip+['numpy<3','opencv-python<5'],env)
        runner.run(pip+['--no-build-isolation',SAM_SOURCE],env)
        runner.run([py,'-m','pip','check'],env)
        emit('status','Checking actual runtime imports and GPU kernel…')
        result=runner.run([py,Path(__file__).resolve(),'--probe'],env)
        data=json.loads(next(l[6:] for l in result.splitlines() if l.startswith('PROBE:')))
        if not data['sam_ready']:raise RuntimeError('SAM import failed: '+str(data.get('error','unknown error')))
        if kind=='cuda' and not data['cuda_kernel']:emit('log','CUDA kernel failed; CPU tracking may still be available. Check hardware diagnostics.')
        if cancel.is_set():raise InterruptedError('Cancelled.')
        atomic_json(MARKER,dict(environment=target.name,kind=kind))
        return data
    except BaseException:
        shutil.rmtree(target,ignore_errors=True);raise
    finally:lock.unlink(missing_ok=True)

def probe():
    info={'python':platform.python_version(),'platform':platform.system(),'sam_ready':False,'cuda_kernel':False,'gpu':None,'vram_gib':None,'torch':None,'torch_cuda':None,'error':None}
    try:
        import cv2, numpy, torch
        from sam2.build_sam import build_sam2_video_predictor
        info.update(sam_ready=True,torch=torch.__version__,torch_cuda=torch.version.cuda,opencv=cv2.__version__)
        if torch.cuda.is_available():
            props=torch.cuda.get_device_properties(0);info['gpu']=props.name;info['vram_gib']=round(props.total_memory/2**30,2)
            a=torch.ones((64,64),device='cuda');b=a@a;torch.cuda.synchronize()
            info['cuda_kernel']=float(b[0,0].item())==64.
        else:info['error']='CUDA not available. CPU inference remains possible.'
    except Exception as e:info['error']=str(e)
    return info

def report_data(result,elapsed,cached,model):
    # No source paths, project names, account names, frames, or personal identifiers.
    return dict(beta='1.4.0-beta.1',backend=result.get('backend'),mode=result.get('selection'),model=Path(model).name if model else None,
                samples=result.get('frames'),sample_rate=10,duration_seconds=result.get('duration'),elapsed_seconds=round(elapsed,2),cached=bool(cached),
                uncertain_seconds=result.get('uncertain',[]),failure_reasons=result.get('failure_reasons',{}),corrected_seconds=result.get('corrected',[]),
                zoom=result.get('zoom'),peak_cuda_allocated_mib=result.get('peak_cuda_allocated_mib'),peak_cuda_reserved_mib=result.get('peak_cuda_reserved_mib'),
                note='Uncertainty flags are not measured tracking accuracy. Review footage manually.')

class Manager:
    def __init__(self,app):
        self.app=app;self.thread=None;self.cancel=threading.Event();self.events=queue.Queue();self.window=None;self.diagnostics=None
    @property
    def busy(self):return self.thread is not None and self.thread.is_alive()
    def open(self):
        if self.window and self.window.winfo_exists():self.window.lift();return
        a=self.app;top=self.window=tk.Toplevel(a);top.title('WEHAT AI Engine — Beta 1');top.transient(a)
        top.geometry(f'{min(800,a.winfo_screenwidth()-60)}x{min(700,a.winfo_screenheight()-90)}');top.minsize(480,380)
        body=ttk.Frame(top,padding=14);body.pack(fill='both',expand=True)
        ttk.Label(body,text='Local AI Engine',font=a.heading_font).pack(anchor='w')
        ttk.Label(body,text='Optional runtime. Installs only into the beta data folder. No video uploads. Choose CUDA for NVIDIA, CPU if needed. CUDA download may be several GB; restart beta after setup.',wraplength=620).pack(anchor='w',pady=8)
        row=ttk.Frame(body);row.pack(fill='x')
        self.buttons=[]
        for label,fn in [('Install NVIDIA CUDA',lambda:self.start_install('cuda')),('Install CPU',lambda:self.start_install('cpu')),('Check hardware',self.check)]:
            b=ttk.Button(row,text=label,command=fn);b.pack(side='left',padx=3);self.buttons.append(b)
        for name in CHECKPOINTS:
            row=ttk.Frame(body);row.pack(fill='x',pady=5)
            ttk.Label(row,text='SAM 2.1 '+name).pack(side='left')
            b=ttk.Button(row,text='Download / verify',command=lambda n=name:self.start_model(n));b.pack(side='right');self.buttons.append(b)
            b=ttk.Button(row,text='Use for channel',command=lambda n=name:self.use_model(n));b.pack(side='right',padx=4);self.buttons.append(b)
        self.status=tk.StringVar(master=top,value='AI runtime: '+('configured' if active_env() else 'not installed')+' • Check hardware to verify.')
        ttk.Label(body,textvariable=self.status,wraplength=620).pack(anchor='w',pady=8)
        self.bar=ttk.Progressbar(body,mode='indeterminate');self.bar.pack(fill='x',pady=4)
        foot=ttk.Frame(body);foot.pack(side='bottom',fill='x',pady=(8,0))
        self.cancel_btn=ttk.Button(foot,text='Cancel',command=lambda:self.cancel.set(),state='disabled');self.cancel_btn.pack(side='left')
        ttk.Button(foot,text='Save hardware report',command=self.save_report).pack(side='left',padx=5)
        ttk.Button(foot,text='Close',command=self.close).pack(side='right')
        self.log=tk.Text(body,wrap='word',height=10,font=a.ui_font);sb=ttk.Scrollbar(body,command=self.log.yview);self.log.configure(yscrollcommand=sb.set);sb.pack(side='right',fill='y');self.log.pack(fill='both',expand=True);self.log.configure(state='disabled')
        top.protocol('WM_DELETE_WINDOW',self.close);top.bind('<Escape>',lambda e:self.close())
    def start(self,fn):
        if self.busy or self.app.busy:return
        self.cancel=threading.Event();self.events=queue.Queue();cancel=self.cancel;events=self.events
        for b in self.buttons:b.configure(state='disabled')
        self.cancel_btn.configure(state='normal');self.bar.start(12)
        def work():
            try:events.put(('done',fn(cancel,lambda k,v:events.put((k,v)))))
            except Exception as e:events.put(('error',str(e)))
        self.thread=threading.Thread(target=work,daemon=True);self.thread.start();self.poll()
    def start_install(self,kind):
        if not messagebox.askyesno('Install AI runtime',f'Install {kind.upper()} AI libraries into a separate beta-only environment? This downloads several GB, requires free disk space, and does not change stable Studio.',parent=self.window):return
        self.start(lambda c,e:install(kind,c,e))
    def start_model(self,name):
        if not messagebox.askyesno('Download official model',f'Download and verify SAM 2.1 {name} from Meta? The model will be stored locally in the beta folder.',parent=self.window):return
        self.start(lambda c,e:str(download(name,c,e).name)+' verified. Use for channel to select it.')
    def check(self):
        def work(c,e):
            p=active_env()
            if p:
                text=Runner(c,e).run([python_for(p),Path(__file__).resolve(),'--probe'])
                return json.loads(next(l[6:] for l in text.splitlines() if l.startswith('PROBE:')))
            return dict(sam_ready=False,cuda_kernel=False,error='Install AI runtime first.')
        self.start(work)
    def use_model(self,name):
        if self.busy:return
        def work(c,e):
            verify_model(model_path(name));return ('model',name)
        self.start(work)
    def poll(self):
        if not self.window or not self.window.winfo_exists():return
        finished=False
        for _ in range(100):
            try:k,v=self.events.get_nowait()
            except queue.Empty:break
            if k=='log':
                self.log.configure(state='normal');self.log.insert('end',str(v)+'\n')
                if int(self.log.index('end-1c').split('.')[0])>500:self.log.delete('1.0','101.0')
                self.log.see('end');self.log.configure(state='disabled')
            elif k=='status':self.status.set(v)
            elif k in ('done','error'):
                finished=True
                if k=='error':self.status.set(v)
                elif isinstance(v,tuple) and v[0]=='model':
                    t=self.app.tracking;opts=t.options();opts.update(mode='SAM 2.1 (box)',model=str(model_path(v[1])));t.remember(t.channel(),opts)
                    self.status.set('Selected '+v[1]+' for the current channel. Restart beta after runtime installation; open Smart Tracking.')
                elif isinstance(v,dict):
                    self.diagnostics=v;self.status.set(f"SAM: {'ready' if v.get('sam_ready') else 'not ready'} | CUDA kernel: {'passed' if v.get('cuda_kernel') else 'not verified'} | {v.get('gpu') or 'CPU'} | {v.get('vram_gib') or '—'} GiB. {v.get('error') or 'Restart beta to load the installed runtime.'}")
                else:self.status.set(str(v))
        if finished:
            self.bar.stop();self.cancel_btn.configure(state='disabled')
            for b in self.buttons:b.configure(state='normal')
        else:self.window.after(100,self.poll)
    def save_report(self):
        if self.diagnostics is None:messagebox.showinfo('Hardware report','Check hardware first.',parent=self.window);return
        p=filedialog.asksaveasfilename(parent=self.window,defaultextension='.json',initialfile='WEHAT_AI_hardware.json',filetypes=[('JSON report','*.json')])
        if p:
            try:Path(p).write_text(json.dumps(self.diagnostics,indent=2),encoding='utf-8')
            except OSError as e:messagebox.showerror('Report',str(e),parent=self.window)
    def close(self):
        if self.busy:messagebox.showinfo('AI setup','Cancel setup and let it stop before closing.',parent=self.window);return
        self.window.destroy();self.window=None

if __name__=='__main__' and '--probe' in sys.argv:print('PROBE:'+json.dumps(probe()))
