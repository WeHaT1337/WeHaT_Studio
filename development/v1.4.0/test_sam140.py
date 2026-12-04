"""Test SAM adapter invariants and, optionally, real official checkpoint inference.
Synthetic samples do not establish gameplay recognition accuracy.
"""
import contextlib, pathlib, sys, tempfile, threading, time, json
root=pathlib.Path(sys.argv[1]).resolve();sys.path.insert(0,str(root))
import numpy as np, cv2 as cv
import tracking140 as tr, sam140 as sam

W,H=320,180
def fixture(i,cut=False):
    image=np.full((H,W,3),(30,70,95) if not cut else (160,135,25),np.uint8)
    x=130+i//2;y=65
    cv.rectangle(image,(x,y),(x+31,y+48),(220,52,30),-1)
    cv.circle(image,(x+16,y+11),9,(250,220,165),-1)
    cv.line(image,(x+5,y+30),(x+26,y+43),(60,35,25),3)
    return image

def prompt(i):return [float(130+i//2)/W,65/H,float(162+i//2)/W,114/H]

def mask_fixture(i,empty=False):
    mask=np.full((1,1,H,W),-8.,np.float32)
    if not empty:
        x=130+i//2;mask[0,0,65:114,x:x+32]=8
    return mask

class TorchFixture:
    def inference_mode(self):return contextlib.nullcontext()

class PredictorFixture:
    def __init__(self):self.offset=0;self.windows=[];self.resets=0
    def init_state(self,video_path,**kw):
        files=sorted(pathlib.Path(video_path).glob('*.jpg'))
        assert 1<=len(files)<=sam.WINDOW+1 and kw['offload_state_to_cpu'] and kw['offload_video_to_cpu']
        state={'files':files};self.windows.append(state);return state
    def add_new_points_or_box(self,state,frame_idx,obj_id,box):state['manual']=True
    def add_new_mask(self,state,frame_idx,obj_id,mask):
        assert mask.dtype==np.bool_;state['manual']=False
    def propagate_in_video(self,state,start_frame_idx):
        for i,p in enumerate(state['files']):
            image=cv.cvtColor(cv.imread(str(p)),cv.COLOR_BGR2RGB)
            # Derive a synthetic mask from the fixture's red subject rather than actual AI.
            mask=(image[:,:,0]>150)&(image[:,:,1]<100)&(image[:,:,2]<100)
            ys,xs=np.where(mask)
            logits=np.full((1,1,H,W),-8.,np.float32)
            if len(xs):logits[0,0,ys.min():ys.max()+1,xs.min():xs.max()+1]=8.
            yield i,[1],logits
    def reset_state(self,state):self.resets+=1

with tempfile.TemporaryDirectory() as td:
    p=pathlib.Path(td);source=p/'source.mp4';source.write_bytes(b'fixture')
    ckpt=p/'sam2.1_hiera_tiny.pt';ckpt.write_bytes(b'fixture only')
    options=dict(tr.DEFAULT,mode=sam.MODE,model=str(ckpt),gpu=False,smoothing=40,zoom=1.)
    n=sam.WINDOW+4
    s=tr.spec(source,0,n/tr.RATE,W,H,options,prompt(0))
    imgs=[fixture(i) for i in range(n)]
    original=tr.frames
    tr.frames=lambda s,cancel,first=False,offset=0:(im.tobytes() for im in imgs)
    fake=PredictorFixture();progress=[]
    r,raw=sam.analyze(s,threading.Event(),progress.append,predictor_factory=lambda s:(fake,TorchFixture(),'cpu'))
    assert r['frames']==n and len(fake.windows)==2 and fake.resets==2
    assert len(raw)==n*tr.PW*tr.PH*3 and progress[-1]==100
    assert not r['uncertain'],r
    assert r['boxes'][-1][0]>r['boxes'][0][0]+15
    assert fake.windows[0]['manual'] and not fake.windows[1]['manual']
    tr.save_cache(p/'cache',s,r,raw);assert tr.load_cache(p/'cache',s)==(r,raw)
    # A hard cut must remain blocked until a later explicit prompt.
    imgs=[fixture(i,cut=i>=8) for i in range(20)]
    s=tr.spec(source,0,2,W,H,options,prompt(0),[[12,prompt(12)]])
    r,_=sam.analyze(s,threading.Event(),preview=False,predictor_factory=lambda s:(PredictorFixture(),TorchFixture(),'cpu'))
    assert .8 in r['uncertain'] and 1.1 in r['uncertain'],r
    assert 1.2 not in r['uncertain'] and r['corrected']==[1.2]
    try:tr.apply_config({},r)
    except ValueError:pass
    else:raise AssertionError('Scene cut uncertainty allowed unsafe apply')
    # Identity guard rejects a plausible-sized differently colored object.
    guard=sam.Guard(W,H,60);image=fixture(0);mask=sam.mask_array(mask_fixture(0)[0],(H,W))
    assert guard.accept(image,mask,manual=True)[0]
    other=image.copy();other[mask]=[30,230,60]
    assert guard.accept(other,mask)[0] is None
    e=threading.Event();e.set()
    try:sam.analyze(s,e,predictor_factory=lambda s:(_ for _ in ()).throw(AssertionError('model loaded after cancel')))
    except tr.Cancelled:pass
    else:raise AssertionError('Cancellation ignored')
    # Hybrid detector initialization and batch path, with deterministic detector fixture.
    model=p/'detector.onnx';model.write_bytes(b'fixture only')
    hybrid=dict(options,mode=sam.AUTO_MODE,detector_model=str(model))
    hs=tr.spec(source,0,2,W,H,hybrid)
    class DetectorFixture:
        backend='detector fixture'
        def __init__(self,s):assert s['model_signature'][0]==str(model.resolve())
        def detect(self,image):return [(0.99,(130,65,32,49))]
    imgs=[fixture(i) for i in range(20)]
    old_detector=tr.Detector;tr.Detector=DetectorFixture
    try:
        r,_=sam.analyze(hs,threading.Event(),preview=False,predictor_factory=lambda s:(PredictorFixture(),TorchFixture(),'cpu'))
        assert r['selection']==sam.AUTO_MODE and not r['uncertain'],r
        assert r['backend'].endswith('detector fixture')
        assert tr.apply_config({},r)['zoom_on']
        model.write_bytes(b'changed')
        try:tr.verify(hs)
        except ValueError:pass
        else:raise AssertionError('Changed detector not invalidated')
    finally:tr.Detector=old_detector
    tr.frames=original
    print('Hybrid initialization and dual-model cache invalidation passed with simulated detector.')
    print('SAM adapter fixture passed: exact-mask window overlap, preview, cache, scene-cut block, manual correction, identity guard and cancellation.')
    if len(sys.argv)>2:
        checkpoint=pathlib.Path(sys.argv[2]).resolve()
        options['model']=str(checkpoint)
        # 6 real inference frames, CPU smoke test. Never claim these are actual game characters.
        imgs=[fixture(i*4) for i in range(6)]
        s=tr.spec(source,0,.6,W,H,options,prompt(0))
        tr.frames=lambda s,cancel,first=False,offset=0:(im.tobytes() for im in imgs)
        started=time.perf_counter();r,raw=tr.analyze(s,threading.Event(),preview=True)
        assert r['frames']==6 and len(raw)==6*tr.PW*tr.PH*3
        assert r['backend']=='SAM 2.1 CPU' and r['confidence'][0]==1.,r
        print(json.dumps({'actual_pretrained_inference':True,'backend':r['backend'],'frames':r['frames'],'uncertain':r['uncertain'],'seconds':round(time.perf_counter()-started,2),'boxes':r['boxes']}))
