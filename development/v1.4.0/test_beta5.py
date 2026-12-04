"""Synthetic regression tests for Beta 5, plus actual OpenCV and FFmpeg integration."""
import contextlib,pathlib,sys,tempfile,threading
root=pathlib.Path(sys.argv[1]).resolve();sys.path.insert(0,str(root))
import cv2 as cv,numpy as np
import tracking140 as tr,sam140 as sam,recovery_beta5 as r,ai_beta1 as ai
W,H=320,180
cv.setNumThreads(2)
def fixture(x,y=64,extra=None):
    image=np.full((H,W,3),(30,70,95),np.uint8);mask=np.zeros((H,W),bool)
    def draw(px,py):
        mask[py:py+48,px:px+32]=True
        for yy in range(0,48,4):
            for xx in range(0,32,4):
                colour=(224,42,30) if (yy//4+xx//4)%2 else (138,26,18)
                image[py+yy:py+yy+4,px+xx:px+xx+4]=colour
    draw(x,y)
    if extra is not None:draw(extra,y)
    return image,mask
image,mask=fixture(20);search=r.Search();search.learn(image,mask);assert search.hist is not None
prev,_=fixture(120);frames=[fixture(x) for x in (122,124,126,128,130)]
proposals,counts=search.proposals(frames[0][0],prev,(20,64,32,48),10,20)
assert proposals and counts['eligible']>0,(proposals,counts)
assert not search.proposals(prev,prev,(20,64,32,48),10,20)[0]
images=[i for i,m in frames];masks=[m for i,m in frames]
h,reason=r.evaluate(images,masks,proposals[0][1],search,(20,64,32,48),10,20,prev)
assert h is not None,reason
assert r.choose([h])[0] is not None
competitor=[(b[0]+70,b[1],b[2],b[3]) for b in h[2]]
assert r.choose([h,(h[0]-.01,masks,competitor)])[0] is None
# Both moving lookalikes must reach segmentation-stage comparison, not be filtered out at proposal stage.
double_prev,_=fixture(90,extra=150);double=[fixture(x,extra=x+60) for x in (92,94,96,98,100)]
double_images=[im for im,m in double];proposals,_=search.proposals(double_images[0],double_prev,(110,64,32,48),10,20)
assert len(proposals)>=2,proposals
validated=[]
for _,seed,_ in proposals:
    side=r.center(seed)[0]>140;ms=[]
    for i,(_,both) in enumerate(double):
        m=both.copy()
        if side:m[:,:140]=False
        else:m[:,140:]=False
        ms.append(m)
    candidate,why=r.evaluate(double_images,ms,seed,search,(110,64,32,48),10,20,double_prev)
    if candidate:validated.append(candidate)
assert len(validated)==2 and r.choose(validated)[0] is None,[(x[0],x[2][0]) for x in validated]
assert r.evaluate(images,[None]*5,proposals[0][1],search,(20,64,32,48),10,20,prev)[0] is None
cut=list(images);cut[2]=np.full((H,W,3),255,np.uint8)
assert r.evaluate(cut,masks,proposals[0][1],search,(20,64,32,48),10,20,prev)[0] is None
# Preview smoothing is explicitly separate from identity evidence.
conf=[1.,0.,0.,1.];boxes=[(0,0,20,40)]*3+[(30,0,20,40)]
review,t=r.preview_boxes(boxes,conf,20)
assert review[1][0]==10 and review[2][0]==20 and t==[.05,.1] and conf==[1.,0.,0.,1.] and boxes[1][0]==0
assert r.preview_boxes(boxes,conf,20,[2])==(boxes,[])
class TorchFixture:
    def inference_mode(self):return contextlib.nullcontext()
class PredictorFixture:
    def __init__(self,fail_after=5,reverse_fail=False):self.windows=[];self.resets=0;self.fail_after=fail_after;self.reverse_fail=reverse_fail
    def init_state(self,video_path,**kw):
        files=sorted(pathlib.Path(video_path).glob('*.jpg'));self.windows.append(len(files));return files
    def add_new_points_or_box(self,state,frame_idx,obj_id,box):pass
    def add_new_mask(self,state,frame_idx,obj_id,mask):pass
    def propagate_in_video(self,state,start_frame_idx):
        for i,p in enumerate(state):
            im=cv.cvtColor(cv.imread(str(p)),cv.COLOR_BGR2RGB);red=(im[:,:,0]>110)&(im[:,:,1]<80)&(im[:,:,2]<80)
            out=np.full((1,1,H,W),-8.,np.float32)
            if not (len(self.windows)==1 and i>=self.fail_after):
                y,x=np.where(red)
                if len(x):out[0,0,y.min():y.max()+1,x.min():x.max()+1]=8.
            if self.reverse_fail and i==len(state)-1:out[:]=-8
            yield i,[1],out
    def reset_state(self,state):self.resets+=1
# Exact mask bridge: verify old and new endpoints, plus independent reverse motion.
bridgeframes=[fixture(x) for x in (120,122,124,126,128)]
p=PredictorFixture(fail_after=100);repaired,why=r.reverse_bridge(p,TorchFixture(),'cpu',[i for i,m in bridgeframes],bridgeframes[0][1],bridgeframes[-1][1],search,threading.Event())
assert repaired is not None and len(repaired)==3,why
p=PredictorFixture(fail_after=100,reverse_fail=True);repaired,why=r.reverse_bridge(p,TorchFixture(),'cpu',[i for i,m in bridgeframes],bridgeframes[0][1],bridgeframes[-1][1],search,threading.Event())
assert repaired is None and 'endpoint' in why
cancel=threading.Event();cancel.set()
try:
    with r.frame_folder(images,cancel):pass
except tr.Cancelled:pass
else:raise AssertionError('Cancellation ignored')
with tempfile.TemporaryDirectory() as td:
    p=pathlib.Path(td).resolve();clip=p/'fixture.mp4';clip.write_bytes(b'placeholder');model=p/'sam2.1_hiera_tiny.pt';model.write_bytes(b'placeholder')
    opt=dict(tr.DEFAULT,mode=sam.MODE,model=str(model),gpu=False,smoothing=40,zoom=1.,rate=20,auto_recovery=True)
    roi=[20/W,64/H,52/W,112/H];spec=tr.spec(clip,0,3,W,H,opt,roi)
    imgs=[fixture(20+i*2)[0] if i<5 else fixture(100+2*(i-5))[0] for i in range(60)]
    original=tr.frames;tr.frames=lambda s,cancel,first=False,offset=0:(im.tobytes() for im in imgs)
    try:
        predictor=PredictorFixture();res,raw=sam.analyze(spec,threading.Event(),preview=True,predictor_factory=lambda s:(predictor,TorchFixture(),'cpu'))
        print('Fixture recovery:',res['automatic_recovery_seconds'],'flags:',len(res['uncertain']),'calls:',res['recovery_model_calls'])
        assert res['frames']==60 and res['automatic_recovery_seconds'],(res['recovery_diagnostics'],predictor.windows)
        assert res['recovery_diagnostics'] and 0<res['recovery_model_calls']<=r.MAX_CALLS and res['recovery_probes']<=r.MAX_PROBES
        assert res['boxes'][:5]==[[20+i*2,64,32,48] for i in range(5)],res['boxes'][:5]
        assert len(predictor.windows)==predictor.resets and len(res['review_sources'])==60 and len(raw)==60*tr.PW*tr.PH*3
        rep=ai.report_data(res,1,False,str(model));assert rep['beta']=='1.4.0-beta.5' and rep['recovery_diagnostics']==res['recovery_diagnostics']
        tr.save_cache(p/'cache',spec,res,raw);assert tr.load_cache(p/'cache',spec)==(res,raw)
        disabled=tr.spec(clip,0,3,W,H,dict(opt,auto_recovery=False),roi)
        off,_=sam.analyze(disabled,threading.Event(),preview=False,predictor_factory=lambda s:(PredictorFixture(),TorchFixture(),'cpu'))
        assert not off['automatic_recovery_seconds'] and off['recovery_probes']==0 and off['uncertain']
        assert tr.cache_key(spec)!=tr.cache_key(disabled)
        # Fail all candidate mask calls: no accepted recovery and warnings retained.
        class Failed(PredictorFixture):
            def propagate_in_video(self,state,start_frame_idx):
                if len(self.windows)>1:
                    for i,p in enumerate(state):yield i,[1],np.full((1,1,H,W),-8.,np.float32)
                else:yield from super().propagate_in_video(state,start_frame_idx)
        failed,_=sam.analyze(spec,threading.Event(),preview=False,predictor_factory=lambda s:(Failed(),TorchFixture(),'cpu'))
        assert not failed['automatic_recovery_seconds'] and .25 in failed['uncertain'] and failed['recovery_model_calls']>0
        try:tr.apply_config({},failed)
        except ValueError:pass
        else:raise AssertionError('Unresolved camera path applied')
    finally:tr.frames=original
print('Beta 5 proposals, tracklets, competing identities, reverse endpoints, cancellation, restart, cache, report and preserved uncertainty passed.')
