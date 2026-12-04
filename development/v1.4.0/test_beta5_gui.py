"""Actual Tk review, FFmpeg decode and vertical export using a deterministic SAM fixture."""
import contextlib,pathlib,sys,tempfile,threading,time
root=pathlib.Path(sys.argv[1]).resolve();sys.path.insert(0,str(root))
import cv2 as cv,numpy as np
import tracking140 as tr,sam140 as sam,studio,shorts_engine as engine
assert tr.VERSION==8 and studio.SETTINGS.parent.name=='WEHAT Studio Beta 5'
W,H=320,180;cv.setNumThreads(2)
class TorchFixture:
    def inference_mode(self):return contextlib.nullcontext()
class Predictor:
    def init_state(self,video_path,**kw):return sorted(pathlib.Path(video_path).glob('*.jpg'))
    def add_new_points_or_box(self,state,frame_idx,obj_id,box):pass
    def add_new_mask(self,state,frame_idx,obj_id,mask):pass
    def propagate_in_video(self,state,start_frame_idx):
        for i,p in enumerate(state):
            im=cv.imread(str(p));red=(im[:,:,2]>150)&(im[:,:,1]<100)&(im[:,:,0]<100);out=np.full((1,1,H,W),-8.,np.float32);out[0,0][red]=8.;yield i,[1],out
    def reset_state(self,state):pass
with tempfile.TemporaryDirectory() as td:
    p=pathlib.Path(td).resolve();clip=p/'input.mp4';model=p/'sam2.1_hiera_tiny.pt';model.write_bytes(b'placeholder')
    frames=[]
    for i in range(40):
        im=np.full((H,W,3),(30,70,95),np.uint8);cv.rectangle(im,(100+i,66),(130+i,113),(220,52,30),-1);frames.append(im)
    rawfile=p/'source.rgb';rawfile.write_bytes(b''.join(im.tobytes() for im in frames))
    engine.run([engine.executable('ffmpeg'),'-hide_banner','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r','20','-i',str(rawfile),'-c:v','libx264','-preset','ultrafast','-crf','0','-pix_fmt','yuv444p','-threads','1',str(clip)])
    opt=dict(tr.DEFAULT,mode=sam.MODE,model=str(model),gpu=False,smoothing=40,zoom=1.,rate=20,auto_recovery=True)
    roi=[100/W,66/H,131/W,114/H];s=tr.spec(clip,0,2,W,H,opt,roi)
    r,raw=sam.analyze(s,threading.Event(),predictor_factory=lambda s:(Predictor(),TorchFixture(),'cpu'))
    assert r['frames']==40 and not r['uncertain'],r['uncertain']
    studio.SETTINGS=p/'settings.json';studio.Studio.enable_drop=lambda *a:None;studio.messagebox.showwarning=lambda *a,**k:None
    errors=[];studio.Studio.report_callback_exception=lambda self,*a:errors.append(str(a[1]))
    a=studio.Studio();a.update();a.meta=engine.probe(clip);a.loaded_source=str(clip);a.vars['source'].set(str(clip));a.vars['start'].set('0');a.vars['end'].set('2');a.tracking.remember(a.tracking.channel(),opt);t=a.tracking;t.open()
    def wait():
        end=time.monotonic()+15
        while t.running:
            if time.monotonic()>end:raise AssertionError(('timeout',errors))
            a.update();time.sleep(.02)
        a.update()
    wait();assert t.seed_ready and t.rate==20
    t.result=dict(r,uncertain=[1.05]);t.raw=raw;t.result_spec=s;t.index=0;t.show_frame(21);a.update();assert '1.050' in t.preview_status.get() and not t.edit_frame
    t.review_warning();wait();assert t.frame_index==21 and t.edit_frame and t.paused
    t.close();cfg=tr.apply_config(a.config_data(),r);cfg.update(gpu=False,export_codec='H.264',export_resolution='1080 × 1920',export_quality='Balanced',cpu_threads='2',filter_threads='1')
    # Use the app's validated defaults for option labels, not guessed literals.
    cfg.update({k:v for k,v in a.config_data().items() if k.startswith('export_')});cfg['gpu']=False
    out=p/'output.mp4';engine.render(cfg,out);meta=engine.probe(out);assert (meta['width'],meta['height'],meta['r_frame_rate'])==(1080,1920,'60/1'),meta
    assert abs(meta['duration']-2)<.1;assert not errors,errors;a.on_close()
print('Beta 5 real FFmpeg decode, synchronized Tk correction review, and 1080x1920 60fps CPU export passed.')
