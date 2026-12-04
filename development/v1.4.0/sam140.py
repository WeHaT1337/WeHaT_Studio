"""Optional SAM 2.1 video-memory backend for WEHAT Studio development.
No network access, installation, or model download is performed during inference.
"""
import contextlib, math, os, tempfile, time
from pathlib import Path
import tracking140 as tr

MODE='SAM 2.1 (box)'
AUTO_MODE='SAM 2.1 + detector'
CONFIGS={
    'sam2.1_hiera_tiny.pt':'configs/sam2.1/sam2.1_hiera_t.yaml',
    'sam2.1_hiera_small.pt':'configs/sam2.1/sam2.1_hiera_s.yaml',
}
WINDOW=48

def signature(options):
    p=Path(options['model']).expanduser().resolve()
    if p.name not in CONFIGS or not p.is_file():raise ValueError('Choose an official local SAM 2.1 tiny or small checkpoint (.pt).')
    st=p.stat()
    if not 0<st.st_size<=512*1024*1024:raise ValueError('Invalid SAM checkpoint size.')
    sig=[str(p),st.st_size,st.st_mtime_ns]
    if options['mode']==AUTO_MODE:
        sig.append(tr.model_signature(dict(options,mode='AI model',model=options['detector_model'])))
    return sig

def runtime(s):
    try:
        import torch
        from sam2.build_sam import build_sam2_video_predictor
    except ImportError as e:raise RuntimeError('Optional SAM 2.1 engine is not installed. See development setup instructions.') from e
    device='cpu'
    if s['options']['gpu'] and torch.cuda.is_available():
        try:
            # Exercise an actual kernel; device visibility alone is not enough.
            a=torch.ones(8,device='cuda');a.add_(1);torch.cuda.synchronize()
            device='cuda'
        except (RuntimeError,AssertionError):device='cpu'
    if device=='cpu':torch.set_num_threads(min(4,os.cpu_count() or 1))
    checkpoint=s['model_signature'][0];cfg=CONFIGS[Path(checkpoint).name]
    predictor=build_sam2_video_predictor(cfg,checkpoint,device=device,apply_postprocessing=False)
    return predictor,torch,device

def mask_array(logits,shape):
    cv,np=tr.libraries()
    if hasattr(logits,'detach'):logits=logits.detach().float().cpu().numpy()
    a=np.asarray(logits).squeeze()
    if a.ndim!=2 or not np.isfinite(a).all():return None
    h,w=shape
    if a.shape!=(h,w):a=cv.resize(a,(w,h),interpolation=cv.INTER_LINEAR)
    return a>0

def describe(image,mask):
    cv,np=tr.libraries();h,w=image.shape[:2]
    if mask is None or mask.shape!=(h,w):return None
    y,x=np.nonzero(mask)
    if len(x)<36 or len(x)>.42*w*h:return None
    box=(int(x.min()),int(y.min()),int(x.max()-x.min()+1),int(y.max()-y.min()+1))
    if min(box[2:])<6 or box[2]>w*.8 or box[3]>h*.95:return None
    hsv=cv.cvtColor(image,cv.COLOR_RGB2HSV)
    hist=cv.calcHist([hsv],[0,1],mask.astype(np.uint8),[18,8],[0,180,0,256])
    cv.normalize(hist,hist,alpha=1,norm_type=cv.NORM_L1)
    return box,len(x),hist

def scene_change(a,b):
    if a is None:return False
    cv,np=tr.libraries()
    x=cv.resize(a,(64,36),interpolation=cv.INTER_AREA);y=cv.resize(b,(64,36),interpolation=cv.INTER_AREA)
    diff=float(np.abs(x.astype(np.float32)-y.astype(np.float32)).mean())
    def hist(im):
        h=cv.calcHist([im],[0,1,2],None,[8,8,8],[0,256,0,256,0,256]);return cv.normalize(h,h,alpha=1,norm_type=cv.NORM_L1)
    return diff>45 and cv.compareHist(hist(x),hist(y),cv.HISTCMP_BHATTACHARYYA)>.52

def overlap(a,b):
    x,y,w,h=a;xx,yy,ww,hh=b
    i=max(0,min(x+w,xx+ww)-max(x,xx))*max(0,min(y+h,yy+hh)-max(y,yy))
    return i/max(1,w*h+ww*hh-i)

class Guard:
    """Conservative appearance/geometry consistency, not a trained re-ID model."""
    def __init__(self,w,h,sensitivity):
        self.w=w;self.h=h;self.sensitivity=sensitivity;self.reference=[];self.last=None;self.area=None;self.blocked=False
    def accept(self,image,mask,manual=False,cut=False):
        cv,np=tr.libraries()
        d=describe(image,mask)
        if cut:self.blocked=True
        if d is None:return None,'empty or implausible mask'
        box,area,hist=d
        if manual:
            self.reference=[hist.copy()];self.last=box;self.area=area;self.blocked=False
            return box,''
        if self.blocked:return None,'scene change: select subject again'
        if not self.reference:return None,'missing reference'
        distance=min(float(cv.compareHist(h,hist,cv.HISTCMP_BHATTACHARYYA)) for h in self.reference)
        limit=.40+self.sensitivity*.002
        if distance>limit:return None,'appearance changed'
        ratio=area/max(1,self.area)
        if not .25<=ratio<=4:return None,'mask area changed abruptly'
        x,y,w,h=box;xx,yy,ww,hh=self.last
        movement=math.hypot(x+w/2-xx-ww/2,y+h/2-yy-hh/2)
        if movement>max(self.w,self.h)*.22 and overlap(box,self.last)<.02:return None,'unexpected subject jump'
        if distance<.22 and len(self.reference)<5:self.reference.append(hist.copy())
        self.last=box;self.area=area
        return box,''

def analyze(s,cancel,progress=lambda _:None,preview=True,predictor_factory=runtime):
    """Use bounded 48-frame windows and pass only verified masks between windows.
    Each correction starts a new conditioning window. Uncertain frames cannot be applied.
    """
    tr.verify(s);cv,np=tr.libraries();w,h=s['w'],s['h'];duration=s['end']-s['start']
    count=max(1,math.ceil(duration*tr.RATE));opts=s['options'];roi=tr.box_pixels(s['roi'],w,h) if s['roi'] else None
    anchors={i:tr.box_pixels(box,w,h) for i,box in s['anchors']}
    if roi:anchors[0]=roi
    detector=None
    if opts['mode']==AUTO_MODE and not roi:
        detector=tr.Detector(dict(s,options=dict(opts,mode='AI model',model=opts['detector_model']),model_signature=s['model_signature'][3]))
    elif roi is None:raise ValueError('Select a subject box first.')
    if cancel.is_set():raise tr.Cancelled()
    predictor,torch,device=predictor_factory(s)
    guard=Guard(w,h,opts['sensitivity']);boxes=[];uncertain=[];reasons={};confidence=[];corrected=[];last_mask=None;last_image=None
    last_box=roi;batch=[];index=0
    def check():
        if cancel.is_set():raise tr.Cancelled()
    def append(image,mask,manual,cut):
        nonlocal last_box,last_mask,last_image
        box,reason=guard.accept(image,mask,manual,cut)
        if manual and box is not None:
            prompt=anchors[len(boxes)]
            if overlap(box,prompt)<.12:
                box=None;reason='mask does not match the selected box';guard.blocked=True
        if box is None:
            t=round(len(boxes)/tr.RATE,3);uncertain.append(t);reasons[str(t)]=reason;confidence.append(0.)
            last_mask=None
        else:last_box=box;last_mask=mask.copy();confidence.append(1.)
        boxes.append(last_box);last_image=image
        progress(min(78,int(78*len(boxes)/count)))
    def process(items,base):
        nonlocal last_mask
        if not items:return
        check()
        manual=base in anchors
        # A failed previous window cannot silently initialize from a stale box.
        if not manual and last_mask is None:
            for image in items:append(image,None,False,scene_change(last_image,image))
            return
        # Condition on the exact last accepted frame, never a stale mask on a different image.
        prefix=0 if manual else 1
        inference_items=([last_image]+items) if prefix else items
        with tempfile.TemporaryDirectory(prefix='wehat-sam-') as folder:
            for i,image in enumerate(inference_items):
                check()
                if not cv.imwrite(str(Path(folder)/f'{i:05d}.jpg'),cv.cvtColor(image,cv.COLOR_RGB2BGR),[cv.IMWRITE_JPEG_QUALITY,96]):raise OSError('Could not write temporary inference frame.')
            autocast=torch.autocast('cuda',dtype=torch.bfloat16) if device=='cuda' and torch.cuda.is_bf16_supported() else contextlib.nullcontext()
            state=None
            try:
                with torch.inference_mode(),autocast:
                    state=predictor.init_state(video_path=folder,offload_video_to_cpu=True,offload_state_to_cpu=True,async_loading_frames=False)
                    if manual:
                        x,y,bw,bh=anchors[base]
                        predictor.add_new_points_or_box(state,frame_idx=0,obj_id=1,box=np.array([x,y,x+bw,y+bh],dtype=np.float32))
                        if base:corrected.append(round(base/tr.RATE,3))
                    else:predictor.add_new_mask(state,frame_idx=0,obj_id=1,mask=last_mask)
                    seen=0
                    for frame_idx,ids,masks in predictor.propagate_in_video(state,start_frame_idx=0):
                        check()
                        if frame_idx!=seen or seen>=len(inference_items) or list(ids)!=[1]:raise RuntimeError('Unexpected SAM propagation result.')
                        if seen>=prefix:
                            mask=mask_array(masks[0],(h,w));image=inference_items[seen]
                            append(image,mask,manual and seen==0,scene_change(last_image,image))
                        seen+=1
                    if seen!=len(inference_items):raise RuntimeError('SAM did not return every requested frame.')
            finally:
                if state is not None:predictor.reset_state(state)
    try:
        # Use a one-frame overlap between windows so the carried mask belongs to the same image.
        # Avoid double-counting that overlap by using the last verified image as conditioning only.
        for i,raw in enumerate(tr.frames(s,cancel)):
            if i>=count:break
            check();image=np.frombuffer(raw,np.uint8).reshape(h,w,3).copy()
            if i==0 and detector:
                roi=tr.select_detection(detector.detect(image),w,h);anchors[0]=roi;last_box=roi
            if batch and (len(batch)>=WINDOW or i in anchors):
                process(batch,index);batch=[]
            if not batch:index=i
            batch.append(image)
        process(batch,index)
        if len(boxes)<max(1,math.floor(duration*tr.RATE)-1):raise ValueError('Recording ended before the selected trim.')
        points,zoom,framing=tr.camera_path(boxes,w,h,opts,duration)
        for t in framing:reasons.setdefault(str(t),'subject does not fit crop')
        result={'key':tr.cache_key(s),'points':points,'frames':len(boxes),'uncertain':sorted(set(uncertain+framing)),'lost':bool(uncertain),'zoom':zoom,'duration':duration,'boxes':[list(b) for b in boxes],'confidence':confidence,'corrected':corrected,'backend':'SAM 2.1 '+device.upper()+(' / '+detector.backend if detector else ''),'selection':opts['mode'],'failure_reasons':reasons}
        raw=tr.make_preview(s,points,zoom,len(boxes),cancel,progress) if preview else b''
        tr.verify(s);progress(100);return result,raw
    finally:
        del predictor
        if device=='cuda':torch.cuda.empty_cache()
