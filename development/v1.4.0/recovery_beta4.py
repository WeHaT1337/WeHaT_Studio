"""Experimental identity evidence for selected subjects. No learned detector or network calls.

Motion evidence supports an existing SAM mask; full-frame colour proposals are only
hypotheses and must be confirmed by SAM and consecutive independent proposals.
"""
import math
import tracking140 as tr

def optical_support(prev,image,old_mask,new_mask):
    cv,np=tr.libraries()
    if prev is None or old_mask is None or new_mask is None:return False
    if old_mask.shape!=new_mask.shape or prev.shape!=image.shape:return False
    from sam140 import describe
    a=describe(prev,old_mask);b=describe(image,new_mask)
    if a is None or b is None:return False
    box,n,_=a;new,m,_=b
    if not .18<=m/n<=5:return False
    x,y,w,h=box
    gray=cv.cvtColor(prev,cv.COLOR_RGB2GRAY);g=cv.cvtColor(image,cv.COLOR_RGB2GRAY)
    pts=cv.goodFeaturesToTrack(gray,maxCorners=80,qualityLevel=.015,minDistance=3,mask=old_mask.astype(np.uint8)*255,blockSize=3)
    if pts is None or len(pts)<8:return False
    kw=dict(winSize=(21,21),maxLevel=3,criteria=(cv.TERM_CRITERIA_EPS|cv.TERM_CRITERIA_COUNT,25,.03))
    p2,status,_=cv.calcOpticalFlowPyrLK(gray,g,pts,None,**kw)
    if p2 is None:return False
    p3,back,_=cv.calcOpticalFlowPyrLK(g,gray,p2,None,**kw)
    if p3 is None:return False
    p=pts.reshape(-1,2);q=p2.reshape(-1,2);r=p3.reshape(-1,2)
    ok=(status.ravel()==1)&(back.ravel()==1)&(np.linalg.norm(r-p,axis=1)<1.6)&np.isfinite(q).all(axis=1)
    if int(ok.sum())<8 or ok.mean()<.50:return False
    p=p[ok];q=q[ok]
    spread=np.ptp(p,axis=0)
    if min(spread)<3 or max(spread)<.35*max(w,h):return False
    H,W=new_mask.shape;xi=np.round(q[:,0]).astype(int);yi=np.round(q[:,1]).astype(int)
    valid=(xi>=0)&(xi<W)&(yi>=0)&(yi<H)
    inside=np.zeros(len(q),bool);inside[valid]=new_mask[yi[valid],xi[valid]]
    if int(inside.sum())<8 or inside.mean()<.80:return False
    # Similar mask support is necessary but not sufficient: disallow large discontinuities.
    shift=np.median(q-p,axis=0)
    if np.linalg.norm(shift)>max(W,H)*.18:return False
    return True

class Search:
    """Immutable foreground appearance from an explicit accepted selection."""
    def __init__(self):self.hist=None;self.lookup=None;self.size=None
    def learn(self,image,mask):
        from sam140 import describe
        from identity_beta2 import Guard
        cv,np=tr.libraries();d=describe(image,mask)
        if d is None:return
        box,area,hist=d
        hsv=cv.cvtColor(image,cv.COLOR_RGB2HSV)
        # Compare foreground to all pixels outside the selected mask, so uniform
        # background colours and large common UI colours carry less weight.
        bg=cv.calcHist([hsv],[0,1],(~mask).astype(np.uint8),[18,8],[0,180,0,256])
        bg=bg/max(1e-8,float(bg.sum()))
        self.hist=Guard.smooth(hist);fg=self.hist
        ratio=fg/(fg+3*bg+.001)
        self.lookup=np.where((fg>=.012)&(ratio>=.64),ratio,0).astype(np.float32)
        self.size=box[2:]
    def proposals(self,image,previous):
        from sam140 import describe
        from identity_beta2 import Guard
        cv,np=tr.libraries()
        if self.hist is None or previous is None:return []
        H,W=image.shape[:2];hsv=cv.cvtColor(image,cv.COLOR_RGB2HSV)
        hue=np.minimum(hsv[:,:,0]//10,17);sat=np.minimum(hsv[:,:,1]//32,7)
        evidence=self.lookup[hue,sat]>.0
        # Require actual image change, not a static scoreboard or other HUD.
        changed=np.max(np.abs(image.astype(np.int16)-previous.astype(np.int16)),axis=2)>18
        changed=cv.dilate(changed.astype(np.uint8),np.ones((3,3),np.uint8))>0
        joined=cv.morphologyEx(evidence.astype(np.uint8),cv.MORPH_CLOSE,np.ones((5,5),np.uint8))
        joined=cv.dilate(joined,np.ones((3,3),np.uint8))
        n,labels,stats,_=cv.connectedComponentsWithStats(joined,8)
        out=[];sw,sh=self.size
        # Limit the worst-case work on highly textured scenes.
        keys=sorted(range(1,n),key=lambda k:int(stats[k,4]),reverse=True)[:96]
        for k in keys:
            x,y,w,h,p=map(int,stats[k])
            if min(w,h)<7 or max(w,h)>min(max(W,H)*.24,max(sw,sh)*3.2) or p<30:continue
            if w*h<sw*sh*.10 or w*h>sw*sh*4:continue
            region=(labels==k)&evidence
            d=describe(image,region)
            if d is None:continue
            _,area,hist=d;dist=Guard.dist(self.hist,Guard.smooth(hist))
            if dist>.44 or float(changed[region].mean())<.18:continue
            pad=max(3,round(max(w,h)*.15));x2=min(W,x+w+pad);y2=min(H,y+h+pad);x=max(0,x-pad);y=max(0,y-pad)
            out.append((1-dist,(x,y,x2-x,y2-y)))
        return sorted(out,reverse=True)[:8]
    def unique(self,image,previous):
        from sam140 import overlap
        candidates=self.proposals(image,previous)
        if not candidates or candidates[0][0]<.64:return None
        score,box=candidates[0]
        if any(score-other<.09 and overlap(box,b)<.25 for other,b in candidates[1:]):return None
        return box
    def confirm_mask(self,image,mask,proposal):
        from sam140 import describe,overlap
        from identity_beta2 import Guard
        if self.hist is None:return None
        d=describe(image,mask)
        if d is None:return None
        box,area,hist=d
        if overlap(box,proposal)<.40 or Guard.dist(self.hist,Guard.smooth(hist))>.36:return None
        return box
    def sequence(self,images,previous):
        """Require distinct, independently found moving candidates across three frames."""
        from sam140 import overlap,scene_change
        if len(images)<3:return None
        boxes=[]
        for image in images[:3]:
            if scene_change(previous,image):return None
            b=self.unique(image,previous)
            if b is None:return None
            if boxes:
                x,y,w,h=b;xx,yy,ww,hh=boxes[-1]
                if overlap(b,boxes[-1])<.20 and math.hypot(x+w/2-xx-ww/2,y+h/2-yy-hh/2)>max(w,h,ww,hh)*.55:return None
            boxes.append(b);previous=image
        return boxes

def verify_sequence(predictor,torch,device,images,proposals,search,cancel):
    """Run a separate three-frame SAM conditioning window. Do not retain its state."""
    import contextlib,tempfile
    from pathlib import Path
    from sam140 import mask_array
    cv,np=tr.libraries()
    if len(images)!=3 or len(proposals)!=3:return None
    h,w=images[0].shape[:2]
    with tempfile.TemporaryDirectory(prefix='wehat-reacquire-') as folder:
        for i,image in enumerate(images):
            if cancel.is_set():raise tr.Cancelled()
            if not cv.imwrite(str(Path(folder)/f'{i:05d}.jpg'),cv.cvtColor(image,cv.COLOR_RGB2BGR),[cv.IMWRITE_JPEG_QUALITY,96]):raise OSError('Could not write recovery frame.')
        autocast=torch.autocast('cuda',dtype=torch.bfloat16) if device=='cuda' and torch.cuda.is_bf16_supported() else contextlib.nullcontext()
        state=None
        try:
            with torch.inference_mode(),autocast:
                state=predictor.init_state(video_path=folder,offload_video_to_cpu=True,offload_state_to_cpu=True,async_loading_frames=False)
                x,y,bw,bh=proposals[0]
                predictor.add_new_points_or_box(state,frame_idx=0,obj_id=1,box=np.array([x,y,x+bw,y+bh],dtype=np.float32))
                masks=[]
                for idx,ids,logits in predictor.propagate_in_video(state,start_frame_idx=0):
                    if cancel.is_set():raise tr.Cancelled()
                    if idx!=len(masks) or idx>=3 or list(ids)!=[1]:return None
                    mask=mask_array(logits[0],(h,w))
                    if search.confirm_mask(images[idx],mask,proposals[idx]) is None:return None
                    if idx and not optical_support(images[idx-1],images[idx],masks[-1],mask):return None
                    masks.append(mask)
                return masks if len(masks)==3 else None
        finally:
            if state is not None:predictor.reset_state(state)
