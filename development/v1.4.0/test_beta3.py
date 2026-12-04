"""Beta 3 regression for sample rates, reverse recovery and synchronized source review."""
import contextlib, pathlib, sys, tempfile, threading, time, json
root=pathlib.Path(sys.argv[1]).resolve();sys.path.insert(0,str(root))
import numpy as np, cv2 as cv
import tracking140 as tr,sam140 as sam,bridge_beta3 as bridge,identity_beta2 as identity,ai_beta1 as ai
import studio,shorts_engine as engine
assert tr.VERSION==6 and studio.SETTINGS.parent.name=='WEHAT Studio Beta 3'
assert ai.ROOT.name=='WEHAT Studio Beta 1'
W,H=320,180
def fixture(i):
    image=np.full((H,W,3),(30,70,95),np.uint8)
    x=120+i//2;y=65
    cv.rectangle(image,(x,y),(x+31,y+48),(220,52,30),-1)
    cv.circle(image,(x+16,y+11),9,(250,220,165),-1)
    return image
def mask(i):
    a=np.zeros((H,W),bool);x=120+i//2;a[65:114,x:x+32]=True;return a
def prompt(i):
    x=120+i//2;return [x/W,65/H,(x+32)/W,114/H]
def pixel(i):return (120+i//2,65,32,49)
class TorchFixture:
    def inference_mode(self):return contextlib.nullcontext()
class PredictorFixture:
    def __init__(self):self.windows=[];self.resets=0
    def init_state(self,video_path,**kw):
        files=sorted(pathlib.Path(video_path).glob('*.jpg'));self.windows.append(len(files));return files
    def add_new_points_or_box(self,state,frame_idx,obj_id,box):pass
    def add_new_mask(self,state,frame_idx,obj_id,mask):pass
    def propagate_in_video(self,state,start_frame_idx):
        for i,p in enumerate(state):
            im=cv.cvtColor(cv.imread(str(p)),cv.COLOR_BGR2RGB);red=(im[:,:,0]>150)&(im[:,:,1]<100)&(im[:,:,2]<100)
            out=np.full((1,1,H,W),-8.,np.float32)
            if not (len(self.windows)==1 and i>=len(state)-3):
                y,x=np.where(red)
                if len(x):out[0,0,y.min():y.max()+1,x.min():x.max()+1]=8.
            yield i,[1],out
    def reset_state(self,state):self.resets+=1
with tempfile.TemporaryDirectory() as td:
    p=pathlib.Path(td).resolve();clip=p/'fixture.mp4';clip.write_bytes(b'placeholder')
    model=p/'sam2.1_hiera_tiny.pt';model.write_bytes(b'placeholder')
    opt=dict(tr.DEFAULT,mode=sam.MODE,model=str(model),gpu=False,smoothing=40,zoom=1.,rate=20)
    s=tr.spec(clip,0,2,W,H,opt,prompt(0),[[20,prompt(20)]])
    imgs=[fixture(i) for i in range(40)]
    original=tr.frames
    tr.frames=lambda s,cancel,first=False,offset=0:(im.tobytes() for im in (imgs[round(offset*tr.sample_rate(s)):round(offset*tr.sample_rate(s))+1] if first else imgs))
    predictor=PredictorFixture();r,raw=sam.analyze(s,threading.Event(),predictor_factory=lambda s:(predictor,TorchFixture(),'cpu'))
    assert predictor.windows==[20,5,20] and predictor.resets==3,predictor.windows
    assert r['frames']==40 and r['sample_rate']==20 and len(raw)==40*tr.PW*tr.PH*3
    assert r['bridged_seconds']==[.85,.9,.95] and not r['uncertain'],r
    assert len(r['review_sources'])==40 and r['corrected']==[1.]
    report=ai.report_data(r,1,False,str(model));assert report['sample_rate']==20 and report['bridged_seconds']==r['bridged_seconds'] and 'review_sources' not in report
    tr.save_cache(p/'cache',s,r,raw);assert tr.load_cache(p/'cache',s)==(r,raw)
    assert tr.load_cache(p/'cache',tr.spec(clip,0,2,W,H,dict(opt,rate=10),prompt(0))) is None
    assert tr.spec(clip,0,20,W,H,dict(opt,rate=30),prompt(0))
    try:tr.spec(clip,0,21,W,H,dict(opt,rate=30),prompt(0))
    except ValueError:pass
    else:raise AssertionError('Sample budget ignored')
    imgs_rev=[fixture(i) for i in [3,2,1,0]];masks_rev=[mask(i) for i in [3,2,1,0]]
    assert bridge.verify_bridge(imgs_rev,masks_rev,mask(0),pixel(3),60)
    assert bridge.verify_bridge(imgs_rev,masks_rev,np.roll(mask(0),100,axis=1),pixel(3),60) is None
    broken=list(imgs_rev);broken[1]=np.full((H,W,3),(240,230,20),np.uint8)
    assert bridge.verify_bridge(broken,masks_rev,mask(0),pixel(3),60) is None
    tr.frames=original
    try:engine.executable('ffmpeg');engine.executable('ffprobe');real=True
    except RuntimeError:real=False
    if real:
        rawfile=p/'source.rgb';rawfile.write_bytes(b''.join(im.tobytes() for im in imgs))
        engine.run([engine.executable('ffmpeg'),'-hide_banner','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r','20','-i',str(rawfile),'-c:v','libx264','-preset','ultrafast','-crf','0','-pix_fmt','yuv444p','-threads','1',str(clip)])
        for rate in tr.RATES:
            spec=tr.spec(clip,0,2,W,H,dict(opt,rate=rate),prompt(0))
            assert sum(1 for _ in tr.frames(spec,threading.Event()))==2*rate
        print('Actual FFmpeg decoding at all three sample rates passed.')
    # Actual Tk UI: review a flagged 20 FPS sample at the same timestamp as its crop.
    studio.SETTINGS=p/'settings.json';studio.Studio.enable_drop=lambda *a:None;studio.messagebox.showwarning=lambda *a,**k:None
    errors=[];studio.Studio.report_callback_exception=lambda self,*a:errors.append(str(a[1]))
    a=studio.Studio();a.update();a.meta={'duration':2.,'width':W,'height':H,'audio':False};a.loaded_source=str(clip);a.vars['source'].set(str(clip));a.vars['start'].set('0');a.vars['end'].set('2')
    a.tracking.remember(a.tracking.channel(),opt);t=a.tracking
    tr.frames=lambda s,cancel,first=False,offset=0:(im.tobytes() for im in (imgs[round(offset*20):round(offset*20)+1] if first else imgs))
    t.open()
    def wait():
        end=time.monotonic()+15
        while t.running:
            if time.monotonic()>end:raise AssertionError(('timeout',errors))
            a.update();time.sleep(.02)
        a.update()
    wait();assert t.seed_ready and t.rate==20
    t.result=dict(r,uncertain=[1.05]);t.raw=raw;t.result_spec=s;t.index=0;t.show_frame(21);a.update()
    assert t.shown_index==21 and '1.050' in t.preview_status.get() and not t.edit_frame
    t.review_warning();wait();assert t.frame_index==21 and t.edit_frame and t.paused
    assert t.shown_index==21 and t.seed_ready
    t.close();tr.frames=original;assert not errors,errors;a.on_close()
print('Beta 3 rates, memory bounds, reverse bridge, cut/identity rejection, cache, reports and synchronized warning review passed.')
