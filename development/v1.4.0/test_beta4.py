"""Beta 4 synthetic regressions; no learned-model accuracy claims."""
import contextlib, pathlib, sys, tempfile, threading
root=pathlib.Path(sys.argv[1]).resolve();sys.path.insert(0,str(root))
import numpy as np,cv2 as cv
import tracking140 as tr,sam140 as sam,recovery_beta4 as r,ai_beta1 as ai
W,H=320,180
def fixture(x,y=64,extra=None):
    image=np.full((H,W,3),(30,70,95),np.uint8)
    mask=np.zeros((H,W),bool)
    def draw(px,py):
        mask[py:py+48,px:px+32]=True
        for yy in range(0,48,4):
            for xx in range(0,32,4):
                colour=(224,42,30) if (yy//4+xx//4)%2 else (138,26,18)
                image[py+yy:py+yy+4,px+xx:px+xx+4]=colour
    draw(x,y)
    if extra is not None:draw(extra,y)
    return image,mask
reference,old=fixture(20);search=r.Search();search.learn(reference,old)
assert search.hist is not None
prev,_=fixture(150);sequence=[fixture(x) for x in (154,158,162)]
assert r.optical_support(sequence[0][0],sequence[1][0],sequence[0][1],sequence[1][1])
assert not r.optical_support(sequence[0][0],sequence[1][0],sequence[0][1],np.roll(sequence[1][1],80,axis=1))
assert search.unique(prev,prev) is None,'static HUD must not qualify'
double,_=fixture(154,extra=240);doubleprev,_=fixture(150,extra=236)
assert len(search.proposals(double,doubleprev))>=2
assert search.unique(double,doubleprev) is None,'identical moving alternatives must be rejected'
proposals=search.sequence([f[0] for f in sequence],prev)
assert proposals is not None,search.proposals(sequence[0][0],prev)
assert search.confirm_mask(sequence[0][0],sequence[0][1],proposals[0]) is not None
assert search.confirm_mask(sequence[0][0],np.roll(sequence[0][1],80,axis=1),proposals[0]) is None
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
            im=cv.cvtColor(cv.imread(str(p)),cv.COLOR_BGR2RGB);red=(im[:,:,0]>110)&(im[:,:,1]<80)&(im[:,:,2]<80)
            out=np.full((1,1,H,W),-8.,np.float32)
            if not (len(self.windows)==1 and i>=5):
                y,x=np.where(red)
                if len(x):out[0,0,y.min():y.max()+1,x.min():x.max()+1]=8.
            yield i,[1],out
    def reset_state(self,state):self.resets+=1
# One forward window fails after sample 4; subsequent visible subjects are much
# farther away. Recovery must use a fresh conditioning window, never fill old gaps.
with tempfile.TemporaryDirectory() as td:
    p=pathlib.Path(td);clip=p/'fixture.mp4';clip.write_bytes(b'placeholder')
    model=p/'sam2.1_hiera_tiny.pt';model.write_bytes(b'placeholder')
    opt=dict(tr.DEFAULT,mode=sam.MODE,model=str(model),gpu=False,smoothing=40,zoom=1.,rate=20,auto_recovery=True)
    roi=[20/W,64/H,52/W,112/H]
    spec=tr.spec(clip,0,1.5,W,H,opt,roi)
    imgs=[fixture(20+i)[0] if i<5 else fixture(120+min(4*(i-5),100))[0] for i in range(30)]
    original=tr.frames
    tr.frames=lambda s,cancel,first=False,offset=0:(im.tobytes() for im in imgs)
    try:
        predictor=PredictorFixture()
        result,_=sam.analyze(spec,threading.Event(),preview=False,predictor_factory=lambda s:(predictor,TorchFixture(),'cpu'))
        assert result['frames']==30 and result['automatic_recovery_seconds'],(result,predictor.windows)
        assert result['uncertain'] and .25 in result['uncertain'],'earlier unknown frames must remain flagged'
        assert len(predictor.windows)>=3 and predictor.resets==len(predictor.windows)
        report=ai.report_data(result,1,False,str(model))
        assert report['automatic_recovery_seconds']==result['automatic_recovery_seconds']
        assert 0<report['recovery_model_calls']<=8 and report['recovery_probes']<=48
        disabled=tr.spec(clip,0,1.5,W,H,dict(opt,auto_recovery=False),roi)
        assert tr.cache_key(spec)!=tr.cache_key(disabled)
        off,_=sam.analyze(disabled,threading.Event(),preview=False,predictor_factory=lambda s:(PredictorFixture(),TorchFixture(),'cpu'))
        assert not off['automatic_recovery_seconds'] and off['recovery_probes']==0
    finally:tr.frames=original
print('Beta 4 motion, ambiguity, static-HUD rejection, three-frame reinitialization, bounded work and preserved uncertainty passed.')
