"""Beta 2 safety, recovery, launcher and layout checks."""
import contextlib,json,os,pathlib,subprocess,sys,tempfile,threading,time
root=pathlib.Path(sys.argv[1]).resolve();sys.path.insert(0,str(root))
import numpy as np, cv2 as cv
import tracking140 as tr,sam140 as sam,identity_beta2 as identity,runtime_beta2 as runtime,ai_beta1 as ai
import studio,updater
assert studio.SETTINGS.parent.name=='WEHAT Studio Beta 2' and ai.ROOT.name=='WEHAT Studio Beta 1'
assert updater.VERSION=='1.4.0-beta.2' and not (root/'package_manifest.json').exists()
assert tr.VERSION==5 and (tr.PW,tr.PH)==(180,320) and sam.WINDOW==72
W,H=320,180
def fixture(i,color=(220,52,30)):
    a=np.full((H,W,3),(30,70,95),np.uint8)
    x=120+i//4;y=65
    a[y:y+40,x:x+28]=color
    a[y+5:y+15,x+5:x+15]=[250,220,165]
    return a
def mask(i):
    m=np.zeros((H,W),bool);x=120+i//4;m[65:105,x:x+28]=True;return m
class Torch:
    def inference_mode(self):return contextlib.nullcontext()
class Predictor:
    def __init__(self):self.windows=[];self.reset=0
    def init_state(self,video_path,**kw):
        files=sorted(pathlib.Path(video_path).glob('*.jpg'));assert len(files)<=sam.WINDOW+identity.MAX_GAP+1
        self.windows.append(files);return files
    def add_new_points_or_box(self,state,frame_idx,obj_id,box):assert len(self.windows)==1
    def add_new_mask(self,state,frame_idx,obj_id,mask):
        assert len(self.windows)==2 and mask.dtype==np.bool_
        # Exact previous trusted frame is used, not the last rejected image.
        assert len(state)==(4+8)
    def propagate_in_video(self,state,start_frame_idx):
        for i,p in enumerate(state):
            im=cv.cvtColor(cv.imread(str(p)),cv.COLOR_BGR2RGB);red=(im[:,:,0]>150)&(im[:,:,1]<100)&(im[:,:,2]<100)
            out=np.full((1,1,H,W),-8.,np.float32)
            if not (len(self.windows)==1 and i>=sam.WINDOW-3):
                y,x=np.where(red)
                if len(x):out[0,0,y.min():y.max()+1,x.min():x.max()+1]=8
            yield i,[1],out
    def reset_state(self,state):self.reset+=1
with tempfile.TemporaryDirectory() as td:
    p=pathlib.Path(td).resolve();source=p/'source.mp4';source.write_bytes(b'fixture')
    ckpt=p/'sam2.1_hiera_tiny.pt';ckpt.write_bytes(b'fixture')
    opts=dict(tr.DEFAULT,mode=sam.MODE,model=str(ckpt),gpu=False,smoothing=40,zoom=1.)
    n=sam.WINDOW+8;roi=[120/W,65/H,148/W,105/H]
    s=tr.spec(source,0,n/tr.RATE,W,H,opts,roi);assert (s['w'],s['h'])==(W,H)
    large=tr.spec(source,0,1,3440,1440,opts,roi);assert large['w']==960 and large['h']>400
    imgs=[fixture(i) for i in range(n)]
    orig=tr.frames;tr.frames=lambda s,cancel,first=False,offset=0:(im.tobytes() for im in imgs)
    fake=Predictor();r,raw=sam.analyze(s,threading.Event(),predictor_factory=lambda s:(fake,Torch(),'cpu'))
    assert len(fake.windows)==2 and fake.reset==2 and len(raw)==n*tr.PW*tr.PH*3
    assert r['recovered_seconds'] and r['recovered_seconds'][0]<=7.4,r
    assert 6.9 in r['uncertain'] and 7.2 in r['uncertain'] and 7.5 not in r['uncertain'],r
    try:tr.apply_config({},r)
    except ValueError:pass
    else:raise AssertionError('Earlier unresolved warnings were cleared')
    assert r['analysis_resolution']==[W,H] and r['memory_window']==72
    tr.save_cache(p/'cache',s,r,raw);assert tr.load_cache(p/'cache',s)==(r,raw)
    tr.frames=orig
    g=identity.Guard(W,H,60);assert g.accept(fixture(0),mask(0),True)[0]
    anchor=g.anchor.copy()
    for i in range(1,8):assert g.accept(fixture(i,(220,52+i*2,30)),mask(i))[0]
    assert np.array_equal(anchor,g.anchor)
    assert g.accept(fixture(8,(30,230,60)),mask(8))[0] is None
    assert g.accept(fixture(9),mask(9))[0] is None
    assert g.accept(fixture(10),mask(10))[0] is not None
    assert g.accept(fixture(11),mask(11),cut=True)[0] is None
    assert g.accept(fixture(12),mask(12))[0] is None
    assert g.accept(fixture(13),mask(13),manual=True)[0] is not None
    # Crash-safe owned lock and explicit recovery of old empty locks.
    lock=p/'env';lock.mkdir();legacy=lock/'install.lock';legacy.write_text('')
    try:
        with runtime.install_lock(lock):raise AssertionError('Unknown legacy owner was removed')
    except RuntimeError:pass
    assert runtime.recover_legacy(lock)
    with runtime.install_lock(lock):
        assert json.loads(legacy.read_text())['pid']==os.getpid()
        try:runtime.recover_legacy(lock)
        except RuntimeError:pass
        else:raise AssertionError('Live lock removed')
    assert not legacy.exists()
    proc=subprocess.Popen([sys.executable,'-c','pass']);pid=proc.pid;proc.wait()
    legacy.write_text(json.dumps({'pid':pid}))
    with runtime.install_lock(lock):assert json.loads(legacy.read_text())['pid']==os.getpid()
    # Simulated pythonw streams; real writes succeed without a console.
    subprocess.run([sys.executable,'-c',"import sys;sys.path.insert(0,sys.argv[1]);import runtime_beta2 as r;sys.stdout=sys.stderr=None;r.ensure_streams(sys.argv[2]);print('stdout ok');sys.stderr.write('stderr ok\\n')",str(root),str(p/'logs')],check=True)
    assert 'stdout ok' in (p/'logs'/'AI_console.log').read_text() and 'stderr ok' in (p/'logs'/'AI_console.log').read_text()
    report=ai.report_data(r,1.23,False,str(ckpt));assert report['beta']=='1.4.0-beta.2' and report['recovered_seconds']==r['recovered_seconds']
    assert str(p) not in json.dumps(report)
    studio.SETTINGS=p/'settings.json';studio.Studio.enable_drop=lambda *a:None;studio.messagebox.showwarning=lambda *a,**k:None
    errors=[];studio.Studio.report_callback_exception=lambda self,*a:errors.append(str(a[1]))
    a=studio.Studio();a.update();a.check_updates(True);assert 'disabled' in a.update_status.get()
    top=a.open_settings();a.update();top.navigation.select('AI Engine');a.ai_manager.open();a.update()
    assert a.ai_manager.log.cget('background')==__import__('studio_theme').palette(a)['field']
    a.ai_manager.close();top.destroy()
    # Use a fake loaded source and actual GUI selection/preview even on hosted Windows without FFmpeg.
    a.meta={'duration':8.,'width':W,'height':H,'audio':False};a.loaded_source=str(source);a.vars['source'].set(str(source));a.vars['start'].set('0');a.vars['end'].set('8')
    a.tracking.remember(a.tracking.channel(),opts)
    tr.frames=lambda s,cancel,first=False,offset=0:(im.tobytes() for im in imgs[:1])
    t=a.tracking;t.open()
    deadline=time.monotonic()+15
    while t.running:
        if time.monotonic()>deadline:raise AssertionError(('seed timeout',errors))
        a.update();time.sleep(.02)
    assert t.seed_ready and t.analyze_btn.instate(['disabled'])
    assert t.dw==W and t.dh==H
    a.update_idletasks();a.update();assert t.canvas.winfo_ismapped(),('unmapped selection canvas',t.canvas.winfo_geometry(),t.window.winfo_geometry())
    assert all(t.canvas.bind(event) for event in ('<ButtonPress-1>','<B1-Motion>','<ButtonRelease-1>'))
    # Invoke the actual bound handlers; hosted CI does not reliably deliver synthetic pointer events.
    from types import SimpleNamespace
    t.press(SimpleNamespace(x=120,y=65));t.drag(SimpleNamespace(x=148,y=105));t.release(SimpleNamespace(x=148,y=105));a.update()
    assert t.roi==roi and not t.analyze_btn.instate(['disabled']),t.roi
    t.result=r;t.raw=raw;t.index=0;t.paused=False;t.play();a.update();assert t.photo.width()==270
    t.toggle_preview();assert t.paused;t.invalidate();a.update();assert int(t.preview.cget('width'))==24
    assert t.progress.winfo_ismapped() and t.status.get()
    t.close();tr.frames=orig;assert not errors,errors;a.on_close()
print('Beta 2 recovery across windows, preserved uncertainty, identity guard, cache, launch streams, locks, report and GUI passed.')
