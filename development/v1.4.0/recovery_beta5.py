"""Bounded multi-hypothesis recovery. Local classical evidence + SAM, not trained re-ID."""
import contextlib,math,tempfile
from pathlib import Path
import tracking140 as tr
from identity_beta2 import Guard
from recovery_beta4 import optical_support
from bridge_beta3 import mask_iou

MAX_PROBES=32
MAX_CALLS=12
MAX_CANDIDATES=3
MAX_BRIDGES=3
SPAN=5

def center(box):return Guard.center(box)
def distance(a,b):return math.dist(center(a),center(b))
def pad(box,W,H,f=.20):
    x,y,w,h=box;p=max(3,round(max(w,h)*f));l=max(0,x-p);t=max(0,y-p)
    return l,t,min(W,x+w+p)-l,min(H,y+h+p)-t

def overlap(a,b):
    from sam140 import overlap as iou
    return iou(a,b)

class Search:
    def __init__(self):self.hist=None;self.refs=[];self.lookup=None;self.size=None;self.area=None
    def learn(self,image,mask):
        from sam140 import describe
        cv,np=tr.libraries();d=describe(image,mask)
        if d is None:return
        b,self.area,hist=d;self.hist=Guard.smooth(hist);self.refs=[self.hist.copy()];self.size=b[2:];self.lookup=self.colours(image,mask,self.hist)
    @staticmethod
    def colours(image,mask,hist):
        cv,np=tr.libraries();hsv=cv.cvtColor(image,cv.COLOR_RGB2HSV)
        bg=cv.calcHist([hsv],[0,1],(~mask).astype(np.uint8),[18,8],[0,180,0,256]);bg/=max(1e-8,float(bg.sum()))
        # Seed salient saturated regions, not a whole-mask histogram match.
        ratio=hist/(hist+2*bg+.001);return np.where((hist>=.008)&(ratio>=.56),ratio,0).astype(np.float32)
    def observe(self,image,mask):
        from sam140 import describe
        cv,np=tr.libraries();d=describe(image,mask)
        if self.hist is None or d is None:return
        b,area,h=d;x,y,w,hgt=b;H,W=image.shape[:2];hist=Guard.smooth(h)
        if x<=2 or y<=2 or x+w>=W-2 or y+hgt>=H-2 or not .4<=area/self.area<=2.5:return
        if Guard.dist(self.hist,hist)>.36 or min(Guard.dist(r,hist) for r in self.refs)<.12:return
        self.refs=[self.refs[0]]+(self.refs[1:]+[hist])[-5:]
        self.lookup=np.maximum(self.lookup,self.colours(image,mask,hist))
    def appearance(self,image,mask):
        from sam140 import describe
        d=describe(image,mask)
        if d is None or self.hist is None:return None
        b,area,h=d;hist=Guard.smooth(h)
        return b,area,Guard.dist(self.hist,hist),min(Guard.dist(r,hist) for r in self.refs)
    def proposals(self,image,previous,last,age,rate,hint=None):
        cv,np=tr.libraries();H,W=image.shape[:2];extent=max(W,H)
        counts={'components':0,'geometry':0,'static':0,'position':0,'weak':0,'duplicates':0,'eligible':0}
        if self.hist is None or previous is None or last is None:return [],counts
        hsv=cv.cvtColor(image,cv.COLOR_RGB2HSV);sal=self.lookup[np.minimum(hsv[:,:,0]//10,17),np.minimum(hsv[:,:,1]//32,7)]
        # suppress neutral hue bins; they often describe grass shadows or HUD outlines.
        evidence=(sal>0)&(hsv[:,:,1]>=65)
        changed=np.max(np.abs(image.astype(np.int16)-previous.astype(np.int16)),axis=2)>14
        changed=cv.dilate(changed.astype(np.uint8),np.ones((5,5),np.uint8))>0
        sw,sh=self.size;size=max(last[2:]);radius=min(extent*.65,max(size*3,extent*.20)+age*max(3,extent*.012))
        out=[]
        def add(box,score,kind):
            if distance(box,last)>radius or age>rate*3:counts['position']+=1;return
            out.append((float(score),box,kind))
        # Include the rejected SAM prediction as a *proposal*, never as trusted identity.
        if hint is not None:
            if 6<=min(hint[2:]) and max(hint[2:])<=extent*.32:add(pad(hint,W,H,.12),.76,'prior SAM')
            else:counts['geometry']+=1
        for ksize in (3,7):
            joined=cv.morphologyEx(evidence.astype(np.uint8),cv.MORPH_CLOSE,np.ones((ksize,ksize),np.uint8));joined=cv.dilate(joined,np.ones((3,3),np.uint8))
            n,labels,stats,_=cv.connectedComponentsWithStats(joined,8)
            for k in sorted(range(1,n),key=lambda j:int(stats[j,4]),reverse=True)[:64]:
                counts['components']+=1;x,y,bw,bh,p=map(int,stats[k]);region=(labels[y:y+bh,x:x+bw]==k)&evidence[y:y+bh,x:x+bw];pixels=int(region.sum())
                if min(bw,bh)<4 or max(bw,bh)>min(extent*.30,max(sw,sh)*4) or pixels<12 or not .025<=bw*bh/(sw*sh)<=6:counts['geometry']+=1;continue
                if float(changed[y:y+bh,x:x+bw][region].mean())<.09:counts['static']+=1;continue
                strength=float(sal[y:y+bh,x:x+bw][region].mean())
                if strength<.53:counts['weak']+=1;continue
                box=pad((x,y,bw,bh),W,H,.28);near=1-min(1,distance(box,last)/max(radius,1));shape=min(1.,pixels/max(24,self.area*.12))
                add(box,.55*strength+.25*shape+.20*near,'foreground')
        selected=[]
        for score,box,kind in sorted(out,reverse=True):
            if any(overlap(box,b)>.38 or distance(box,b)<.25*max(b[2:]) for _,b,_ in selected):counts['duplicates']+=1;continue
            selected.append((score,box,kind))
        counts['eligible']=len(selected)
        if selected:
            # Keep comparably plausible alternatives; very weak seeds should not consume the whole model budget.
            floor=max(.55,selected[0][0]-.23)
            selected=[item for item in selected if item[0]>=floor]
        counts['retained']=min(len(selected),MAX_CANDIDATES)
        counts['unexamined']=max(0,len(selected)-MAX_CANDIDATES)
        return selected[:MAX_CANDIDATES],counts

@contextlib.contextmanager
def frame_folder(images,cancel):
    cv,np=tr.libraries()
    with tempfile.TemporaryDirectory(prefix='wehat-hypotheses-') as folder:
        for i,image in enumerate(images):
            if cancel.is_set():raise tr.Cancelled()
            if not cv.imwrite(str(Path(folder)/f'{i:05d}.jpg'),cv.cvtColor(image,cv.COLOR_RGB2BGR),[cv.IMWRITE_JPEG_QUALITY,96]):raise OSError('Could not write recovery frame.')
        yield folder

def propagate(predictor,torch,device,images,folder,cancel,box=None,mask=None):
    from sam140 import mask_array
    cv,np=tr.libraries();h,w=images[0].shape[:2];state=None
    amp=torch.autocast('cuda',dtype=torch.bfloat16) if device=='cuda' and torch.cuda.is_bf16_supported() else contextlib.nullcontext()
    try:
        with torch.inference_mode(),amp:
            state=predictor.init_state(video_path=folder,offload_video_to_cpu=True,offload_state_to_cpu=True,async_loading_frames=False)
            if mask is not None:predictor.add_new_mask(state,frame_idx=0,obj_id=1,mask=mask)
            else:
                x,y,bw,bh=box;predictor.add_new_points_or_box(state,frame_idx=0,obj_id=1,box=np.array([x,y,x+bw,y+bh],dtype=np.float32))
            masks=[]
            for idx,ids,logits in predictor.propagate_in_video(state,start_frame_idx=0):
                if cancel.is_set():raise tr.Cancelled()
                if idx!=len(masks) or idx>=len(images) or list(ids)!=[1]:return []
                masks.append(mask_array(logits[0],(h,w)))
            return masks if len(masks)==len(images) else []
    finally:
        if state is not None:predictor.reset_state(state)

def evaluate(images,masks,seed,search,last,age,rate,previous):
    """Score segmented tracklets, with independent motion/proposal evidence."""
    from sam140 import scene_change
    if len(masks)!=len(images) or len(images)<3:return None,'incomplete masks'
    data=[];flow=0;shape_links=0;support=0;prior=previous
    for i,(image,mask) in enumerate(zip(images,masks)):
        if scene_change(prior,image):return None,'scene cut'
        d=search.appearance(image,mask)
        if d is None:return None,'invalid mask'
        b,area,anchor,gallery=d;x,y,w,h=b;H,W=image.shape[:2];edge=x<=2 or y<=2 or x+w>=W-2 or y+h>=H-2
        if anchor>(.72 if edge else .60) or gallery>(.64 if edge else .53):return None,'segmented appearance mismatch'
        if not (.07 if edge else .13)<=area/search.area<=4.0:return None,'mask size mismatch'
        if i==0 and overlap(b,seed)<.24:return None,'prompt/mask mismatch'
        if i:
            prevbox,prevarea,*_=data[-1];delta=distance(b,prevbox);size=max(*b[2:],*prevbox[2:])
            if delta>max(size*.85,max(W,H)*.055) or not .20<=area/prevarea<=5:return None,'tracklet discontinuity'
            if optical_support(images[i-1],image,masks[i-1],mask):flow+=1
            # Translate the previous mask into the new centroid. This also supports low-texture avatars
            # where corner-based optical flow is too sparse, without comparing only their colours.
            cv,np=tr.libraries();dx,dy=(a-b for a,b in zip(center(b),center(prevbox)))
            moved=cv.warpAffine(masks[i-1].astype(np.uint8),np.float32([[1,0,dx],[0,1,dy]]),(W,H),flags=cv.INTER_NEAREST)>0
            if mask_iou(moved,mask)>=.42 and abs(data[-1][3]-gallery)<=.20:shape_links+=1
        props,_=search.proposals(image,prior,last,age+i,rate)
        if any(overlap(b,p)>.24 for _,p,_ in props):support+=1
        data.append(d);prior=image
    # Require independent support on multiple frames, plus either feature-flow or strong appearance.
    mean=sum(d[3] for d in data)/len(data);anchor=sum(d[2] for d in data)/len(data)
    if support<2:return None,'insufficient independent foreground support'
    strong_shape=shape_links>=len(data)-2 and support>=len(data)-1 and mean<=.43 and anchor<=.52
    if flow<1 and not strong_shape and (support<3 or mean>.30 or anchor>.38):return None,'insufficient motion/identity evidence'
    closeness=1-min(1,distance(data[0][0],last)/(max(images[0].shape[:2])*.65))
    score=.48*(1-mean)+.20*(1-anchor)+.14*(support/len(data))+.10*max(flow/(len(data)-1),.70*shape_links/(len(data)-1))+.08*closeness
    return (score,masks,[d[0] for d in data]),''

def choose(scored):
    """Never prefer the first same-colour object when alternatives remain plausible."""
    if not scored:return None,'no validated hypothesis'
    ranked=sorted(scored,key=lambda a:a[0],reverse=True);best=ranked[0]
    if best[0]<.60:return None,'low aggregate evidence'
    for other in ranked[1:]:
        if best[0]-other[0]<.09 and overlap(best[2][0],other[2][0])<.45:return None,'ambiguous segmented identities'
    return best,''

def reverse_bridge(predictor,torch,device,images,start_mask,end_mask,search,cancel):
    """Reverse from the exact accepted later mask and require exact earlier endpoint agreement."""
    from sam140 import describe,scene_change
    if not 3<=len(images)<=38:return None,'bridge length'
    reverse=list(reversed(images))
    with frame_folder(reverse,cancel) as folder:masks=propagate(predictor,torch,device,reverse,folder,cancel,mask=end_mask)
    if len(masks)!=len(images) or mask_iou(masks[0],end_mask)<.70 or mask_iou(masks[-1],start_mask)<.55:return None,'bridge endpoint disagreement'
    boxes=[];last=None;flow=0
    for i,(image,mask) in enumerate(zip(reverse,masks)):
        d=search.appearance(image,mask)
        if d is None or d[2]>.72 or d[3]>.62:return None,'bridge appearance/mask mismatch'
        b,area,_,_=d
        if last is not None:
            if scene_change(reverse[i-1],image) or distance(b,last)>max(max(b[2:]+last[2:])*.85,max(image.shape[:2])*.055):return None,'bridge discontinuity'
            if optical_support(reverse[i-1],image,masks[i-1],mask):flow+=1
        last=b;boxes.append(b)
    if flow<max(1,(len(images)-1)//5):return None,'bridge motion evidence insufficient'
    return list(reversed(boxes[1:-1])),''

def preview_boxes(boxes,confidence,rate,cuts=()):
    """Interpolate bounded unknown gaps only for review; do not modify flags or identities."""
    out=list(boxes);interpolated=[];i=0
    while i<len(out):
        if confidence[i]>0:i+=1;continue
        a=i
        while i<len(out) and confidence[i]<=0:i+=1
        if a==0 or i==len(out) or i-a>round(rate*1.25) or any(a<=cut<=i for cut in cuts):continue
        l,r=out[a-1],out[i]
        for k in range(a,i):
            f=(k-a+1)/(i-a+1);out[k]=tuple(max(1,round((1-f)*x+f*y)) if j>=2 else round((1-f)*x+f*y) for j,(x,y) in enumerate(zip(l,r)));interpolated.append(round(k/rate,3))
    return out,interpolated
