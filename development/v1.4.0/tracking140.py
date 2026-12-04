"""Development engine for 1.4.0. Local, optional OpenCV/ONNX; never downloads models."""
import hashlib, json, math, os, queue, subprocess, threading, time
from pathlib import Path
import tracker132 as legacy
from shorts_engine import executable

VERSION=4
RATE=10
PW,PH=108,192
MAX_SECONDS=60
MODES=('Automatic visual','AI model','Click to track','SAM 2.1 (box)','SAM 2.1 + detector')
DEFAULT=dict(legacy.DEFAULT,mode='Click to track',model='',detector_model='',class_id=0,gpu=True,deadzone=12)
Cancelled=legacy.Cancelled
atomic_json=legacy.atomic_json
cache_files=legacy.cache_files
clean_cache=legacy.clean_cache
save_cache=legacy.save_cache

def libraries():
    try:import cv2;import numpy as np
    except ImportError as e:raise RuntimeError('Advanced tracking needs OpenCV and NumPy. Install with: python -m pip install opencv-python numpy') from e
    return cv2,np

def settings(value):
    out=legacy.settings(value);value=value if isinstance(value,dict) else {}
    out.update(mode=value.get('mode','Click to track'),model=str(value.get('model','')),detector_model=str(value.get('detector_model','')),gpu=bool(value.get('gpu',True)))
    if out['mode'] not in MODES:out['mode']='Click to track'
    try:out['class_id']=max(-1,min(255,int(value.get('class_id',0))))
    except (ValueError,TypeError):out['class_id']=0
    try:out['deadzone']=max(0,min(40,int(value.get('deadzone',12))))
    except (ValueError,TypeError):out['deadzone']=12
    return out

def validate_box(box):
    if not isinstance(box,(list,tuple)) or len(box)!=4:raise ValueError('Select a subject rectangle.')
    l,t,r,b=map(float,box)
    if not all(math.isfinite(x) for x in (l,t,r,b)) or not (0<=l<r<=1 and 0<=t<b<=1):raise ValueError('Invalid subject rectangle.')
    return [l,t,r,b]

def model_signature(options):
    if options['mode'] in ('SAM 2.1 (box)','SAM 2.1 + detector'):
        import sam140
        return sam140.signature(options)
    if options['mode']!='AI model':return None
    p=Path(options['model']).expanduser().resolve()
    if not p.is_file() or p.suffix.lower()!='.onnx':raise ValueError('Choose a trusted local ONNX detection model first.')
    st=p.stat()
    if not 0<st.st_size<=300*1024*1024:raise ValueError('Model file must be between 1 byte and 300 MiB.')
    return [str(p),st.st_size,st.st_mtime_ns]

def spec(path,start,end,width,height,options,roi=None,anchors=None):
    s=legacy.spec(path,start,end,width,height,options,roi)
    opt=settings(options);scale=min(640/width,360/height,1)
    s.update(version=VERSION,w=max(2,round(width*scale/2)*2),h=max(2,round(height*scale/2)*2),options=opt,roi=validate_box(roi) if roi else None,anchors=[])
    if min(s['w'],s['h'])<24:raise ValueError('Unsupported tracking dimensions.')
    s['model_signature']=model_signature(opt)
    count=max(1,math.ceil((s['end']-s['start'])*RATE))
    seen=set()
    for i,box in (anchors or []):
        i=int(i)
        if not 0<i<count or i in seen:raise ValueError('Correction frames must be distinct and inside the trim.')
        seen.add(i);s['anchors'].append([i,validate_box(box)])
    s['anchors'].sort()
    if len(seen)>20:raise ValueError('Use at most 20 tracking corrections.')
    return s

def verify(s):
    legacy.verify_source(s)
    if model_signature(s['options'])!=s['model_signature']:raise ValueError('Recognition model changed during analysis.')

def cache_key(s):
    return hashlib.sha256(json.dumps(s,sort_keys=True,separators=(',',':')).encode()).hexdigest()

def load_cache(root,s):
    import zipfile
    p=Path(root)/(cache_key(s)+'.trackzip')
    try:
        with zipfile.ZipFile(p) as z:
            if z.getinfo('result.json').file_size>512000 or z.getinfo('preview.rgb').file_size>RATE*MAX_SECONDS*PW*PH*3:return None
            result=json.loads(z.read('result.json'));raw=z.read('preview.rgb')
        n=result['frames']
        if result['key']!=cache_key(s) or not 1<=n<=RATE*MAX_SECONDS or len(raw)!=n*PW*PH*3:return None
        os.utime(p,None);return result,raw
    except (OSError,ValueError,KeyError,TypeError,zipfile.BadZipFile):return None

def frames(s,cancel,first=False,offset=0):
    """Bounded decode queue, cancellation and timeout. No full-size frame retention."""
    w,h=s['w'],s['h'];size=w*h*3;length=s['end']-s['start']-offset
    if length<=0:raise ValueError('Requested frame lies outside the clip.')
    cmd=[executable('ffmpeg'),'-hide_banner','-loglevel','error','-nostdin','-threads','2','-ss',str(s['start']+offset),'-i',s['path'],'-an','-sn','-dn','-t',str(length),'-vf',f'scale={w}:{h},fps={RATE}','-pix_fmt','rgb24','-threads','1','-f','rawvideo']
    if first:cmd+=['-frames:v','1']
    kw={'creationflags':subprocess.CREATE_NO_WINDOW} if os.name=='nt' else {}
    p=subprocess.Popen(cmd+['-'],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,**kw)
    q=queue.Queue(maxsize=3);stop=threading.Event()
    def put(b):
        while not stop.is_set() and not cancel.is_set():
            try:q.put(b,timeout=.05);return True
            except queue.Full:pass
        return False
    def read():
        try:
            while not stop.is_set() and not cancel.is_set():
                b=p.stdout.read(size)
                if len(b)!=size:break
                if not put(b):break
        except (OSError,ValueError):pass
        finally:put(None)
    t=threading.Thread(target=read,daemon=True);t.start();last=time.monotonic()
    try:
        while True:
            if cancel.is_set():raise Cancelled()
            try:b=q.get(timeout=.1)
            except queue.Empty:
                if time.monotonic()-last>30:raise RuntimeError('Video decode timed out.')
                continue
            if b is None:break
            last=time.monotonic();yield b
        if p.wait(timeout=5):raise RuntimeError('FFmpeg could not decode the video.')
    finally:
        stop.set()
        if p.poll() is None:p.kill()
        p.wait();t.join(2)
        if not t.is_alive():p.stdout.close()

def initial_frame(s,cancel,offset=0):
    g=frames(s,cancel,True,offset)
    try:return next(g)
    except StopIteration:raise ValueError('No frame decoded at the selected time.')
    finally:g.close()

def box_pixels(box,w,h):
    l,t,r,b=validate_box(box)
    x=max(0,min(w-2,round(l*w)));y=max(0,min(h-2,round(t*h)))
    x2=max(x+1,min(w,round(r*w)));y2=max(y+1,min(h,round(b*h)))
    if min(x2-x,y2-y)<8 or x2-x>w*.75 or y2-y>h*.85:raise ValueError('Select a distinct subject box, at least 8 pixels and smaller than the screen.')
    return x,y,x2-x,y2-y

def normalized(box,w,h):
    x,y,bw,bh=box;return [x/w,y/h,(x+bw)/w,(y+bh)/h]

def visual_suggestion(image):
    """Central texture heuristic, NOT trained character recognition."""
    cv,np=libraries();h,w=image.shape[:2];gray=cv.cvtColor(image,cv.COLOR_RGB2GRAY)
    edge=cv.Laplacian(gray,cv.CV_32F)
    bw=max(16,round(h*.15));bh=max(18,round(h*.22));candidates=[]
    for y in range(round(h*.25),round(h*.76),max(4,bh//4)):
        for x in range(round(w*.30),round(w*.71),max(4,bw//4)):
            l=x-bw//2;t=y-bh//2
            if l<0 or t<0 or l+bw>w or t+bh>h:continue
            texture=float(np.mean(np.abs(edge[t:t+bh,l:l+bw])))
            center=math.exp(-((x/w-.50)**2/.035+(y/h-.53)**2/.05))
            candidates.append((texture*center,texture,(l,t,bw,bh)))
    if not candidates:raise ValueError('Could not suggest a subject. Use Click to track.')
    best=max(candidates)
    if best[1]<5:raise ValueError('No distinctive visual subject found. Use Click to track.')
    return best[2]

def decode_detections(output,w,h,scale,padx,pady,class_id,confidence):
    """Raw YOLOv8/11-like [1,4+classes,N], cxcywh in 640x640 input pixels."""
    _,np=libraries()
    a=np.asarray(output)
    if a.ndim!=3 or a.shape[0]!=1 or not 5<=a.shape[1]<=260 or a.shape[2]<1:
        raise ValueError('Unsupported ONNX output. Use raw YOLO detection output [1,4+classes,N], without NMS.')
    a=a[0].T
    if not np.isfinite(a).all():raise ValueError('Non-finite model output.')
    if class_id>=a.shape[1]-4:raise ValueError('Class index exceeds the model class count.')
    scores=a[:,4:].max(axis=1) if class_id<0 else a[:,4+class_id]
    boxes=[]
    for i in np.flatnonzero((scores>=confidence)&(scores<=1.0001)):
        cx,cy,bw,bh=map(float,a[i,:4])
        l=max(0,min(w,(cx-bw/2-padx)/scale));r=max(0,min(w,(cx+bw/2-padx)/scale))
        t=max(0,min(h,(cy-bh/2-pady)/scale));b=max(0,min(h,(cy+bh/2-pady)/scale))
        if r-l>=8 and b-t>=8 and r-l<=w*.75 and b-t<=h*.85:
            boxes.append((float(scores[i]),(round(l),round(t),round(r-l),round(b-t))))
    return boxes

class Detector:
    def __init__(self,s):
        cv,np=libraries();self.cv=cv;self.np=np;self.opt=s['options'];self.path=s['model_signature'][0]
        self.backend='OpenCV DNN CPU';self.session=None;self.net=None;self.want_gpu=self.opt['gpu']
        if self.want_gpu:
            try:
                import onnxruntime as ort
                if 'CUDAExecutionProvider' in ort.get_available_providers():
                    so=ort.SessionOptions();so.intra_op_num_threads=2;so.inter_op_num_threads=1
                    session=ort.InferenceSession(self.path,sess_options=so,providers=['CUDAExecutionProvider','CPUExecutionProvider'])
                    if 'CUDAExecutionProvider' in session.get_providers():
                        self.session=session;self.backend='ONNX Runtime CUDA provider'
            except (ImportError,RuntimeError,ValueError,OSError):pass
            except Exception:pass
        if self.session is None:self.cpu()
    def cpu(self):
        self.session=None
        self.net=self.cv.dnn.readNetFromONNX(self.path)
        self.net.setPreferableBackend(self.cv.dnn.DNN_BACKEND_OPENCV);self.net.setPreferableTarget(self.cv.dnn.DNN_TARGET_CPU)
        self.backend='OpenCV DNN CPU'
    def detect(self,image):
        cv,np=self.cv,self.np;h,w=image.shape[:2];scale=min(640/w,640/h)
        nw,nh=round(w*scale),round(h*scale);padx=(640-nw)//2;pady=(640-nh)//2
        canvas=np.full((640,640,3),114,np.uint8);canvas[pady:pady+nh,padx:padx+nw]=cv.resize(image,(nw,nh))
        blob=cv.dnn.blobFromImage(canvas,1/255.,(640,640),swapRB=False,crop=False)
        if self.session:
            try:
                inputs=self.session.get_inputs()
                if len(inputs)!=1:raise ValueError('Model must have one image input.')
                outputs=self.session.run(None,{inputs[0].name:blob})
                if len(outputs)!=1:raise ValueError('Model must have one raw detection output.')
                raw=outputs[0]
                if 'CUDAExecutionProvider' not in self.session.get_providers():self.backend='ONNX Runtime CPU fallback'
            except Exception:self.cpu();self.net.setInput(blob);raw=self.net.forward()
        else:self.net.setInput(blob);raw=self.net.forward()
        return decode_detections(raw,w,h,scale,padx,pady,self.opt['class_id'],.60-self.opt['sensitivity']*.0025)

def select_detection(detections,w,h):
    if not detections:raise ValueError('AI model did not detect a suitable subject. Try a different model/class or Click to track.')
    def rank(d):
        score,(x,y,bw,bh)=d;dist=math.hypot((x+bw/2)/w-.5,(y+bh/2)/h-.53)
        return score-.40*dist
    ranked=sorted(detections,key=rank,reverse=True);score,box=ranked[0]
    x,y,bw,bh=box
    for other in ranked[1:]:
        xx,yy,ww,hh=other[1]
        if math.hypot(xx+ww/2-x-bw/2,yy+hh/2-y-bh/2)>max(bw,bh) and rank(ranked[0])-rank(other)<.035:
            raise ValueError('Multiple similar subjects detected. Choose Click to track for this clip.')
    return box

class Matcher:
    def __init__(self,gpu):
        self.cv,self.np=libraries();self.backend='OpenCV CPU';self.cuda=None
        if gpu:
            try:
                if self.cv.cuda.getCudaEnabledDeviceCount()>0 and hasattr(self.cv.cuda,'createTemplateMatching'):
                    self.cuda=self.cv.cuda.createTemplateMatching(self.cv.CV_8UC3,self.cv.TM_CCOEFF_NORMED)
                    self.backend='OpenCV CUDA template matching'
            except Exception:self.cuda=None
    def map(self,area,template):
        cv=self.cv
        if self.cuda is not None:
            try:
                a=cv.cuda_GpuMat();b=cv.cuda_GpuMat();a.upload(area);b.upload(template)
                return self.cuda.match(a,b).download()
            except Exception:self.cuda=None;self.backend='OpenCV CPU fallback'
        return cv.matchTemplate(area,template,cv.TM_CCOEFF_NORMED)

def template_for(image,box):
    x,y,w,h=box;patch=image[y:y+h,x:x+w].copy()
    if min(patch.shape[:2])<8 or float(patch.std(axis=(0,1)).max())<8:raise ValueError('Selected region has too little texture. Choose a more distinctive subject.')
    return patch

def locate(matcher,image,reference,box,velocity,misses,sensitivity,cancel):
    cv,np=matcher.cv,matcher.np;h,w=image.shape[:2];x,y,bw,bh=box
    px=x+velocity[0];py=y+velocity[1]
    radius=min(max(w,h),round(24+sensitivity*.48+misses*24))
    # Search around predicted position; widen after misses, never accept a weak reappearance.
    l=max(0,round(px-radius));t=max(0,round(py-radius));r=min(w,round(px+bw+radius));b=min(h,round(py+bh+radius))
    if r-l<8 or b-t<8:return None,0.
    area=image[t:b,l:r];candidates=[]
    for scale in (.80,.90,1.,1.10,1.25):
        if cancel.is_set():raise Cancelled()
        tw=max(8,round(bw*scale));th=max(8,round(bh*scale))
        if tw>area.shape[1] or th>area.shape[0]:continue
        if not .45<=tw/reference.shape[1]<=2.2 or not .45<=th/reference.shape[0]<=2.2:continue
        temp=cv.resize(reference,(tw,th),interpolation=cv.INTER_LINEAR)
        corr=matcher.map(area,temp)
        if corr.size==0:continue
        corr=np.nan_to_num(corr,nan=-1.,posinf=-1.,neginf=-1.)
        _,best,_,pt=cv.minMaxLoc(corr);xx,yy=pt
        # Compare with spatially distinct alternatives to detect duplicate subjects.
        mask=corr.copy();dx=max(3,tw//2);dy=max(3,th//2)
        mask[max(0,yy-dy):yy+dy+1,max(0,xx-dx):xx+dx+1]=-1
        alt=float(mask.max())
        candidate=(l+xx,t+yy,tw,th)
        displacement=math.hypot(candidate[0]-px,candidate[1]-py)/max(1,radius)
        score=float(best)-.035*displacement-.025*abs(math.log(scale))
        candidates.append((score,float(best),alt,candidate))
    if not candidates:return None,0.
    score,confidence,alt,best=max(candidates)
    for _,v,_,other in candidates:
        if math.hypot(other[0]+other[2]/2-best[0]-best[2]/2,other[1]+other[3]/2-best[1]-best[3]/2)>max(best[2],best[3]):
            alt=max(alt,v)
    threshold=.86-sensitivity*.002
    if misses:threshold=max(.82,threshold)
    if confidence<threshold or (confidence-alt<.055 and alt>.55):return None,confidence
    return best,confidence

def camera_path(boxes,w,h,options,duration):
    """Constant zoom fits subject across the clip; dead-zone and forward/backward smoothing."""
    maxwidth=max(b[2] for b in boxes);maxheight=max(b[3] for b in boxes)
    basew=min(w,h*9/16);baseh=min(h,w*16/9)
    zoom=max(1.,min(options['zoom'],basew/max(1,maxwidth*1.25),baseh/max(1,maxheight*1.25)))
    cw,ch=basew/zoom,baseh/zoom;dead=options['deadzone']/100
    alpha=max(.12,1-options['smoothing']*.009)
    centers=[(b[0]+b[2]/2,b[1]+b[3]/2) for b in boxes]
    def smooth(seq):
        x,y=seq[0];out=[]
        for xx,yy in seq:
            dx=xx-x;dy=yy-y
            if abs(dx)>cw*dead:x+=alpha*(dx-math.copysign(cw*dead,dx))
            if abs(dy)>ch*dead:y+=alpha*(dy-math.copysign(ch*dead,dy))
            out.append((x,y))
        return out
    f=smooth(centers);b=list(reversed(smooth(list(reversed(centers)))))
    points=[]
    for i,((x,y),(xx,yy),box) in enumerate(zip(f,b,boxes)):
        cx=(x+xx)/2;cy=(y+yy)/2
        # Keep the tracked box inside the crop whenever geometrically possible.
        l,t,bw,bh=box
        if bw<cw:cx=max(l+bw-cw/2,min(l+cw/2,cx))
        if bh<ch:cy=max(t+bh-ch/2,min(t+ch/2,cy))
        px,py=legacy.crop_position(cx,cy,w,h,zoom);points.append((i/RATE,px,py))
    reduced=legacy.reduce_points(points,duration,max_middle=20)
    # Detect path simplification which would crop a substantial part of the subject.
    framing=[]
    for i,(l,t,bw,bh) in enumerate(boxes):
        px,py=legacy.position(reduced,i/RATE);cl=(w-cw)*px/100;ct=(h-ch)*py/100
        coverage=max(0,min(l+bw,cl+cw)-max(l,cl))*max(0,min(t+bh,ct+ch)-max(t,ct))/(bw*bh)
        if coverage<.88:framing.append(round(i/RATE,3))
    return reduced,zoom,framing

def analyze(s,cancel,progress=lambda _:None,preview=True):
    if s['options']['mode'] in ('SAM 2.1 (box)','SAM 2.1 + detector'):
        import sam140
        return sam140.analyze(s,cancel,progress,preview)
    verify(s);cv,np=libraries();cv.setNumThreads(2);w,h=s['w'],s['h'];opt=s['options'];duration=s['end']-s['start']
    count=max(1,math.ceil(duration*RATE));matcher=Matcher(opt['gpu']);detector=Detector(s) if opt['mode']=='AI model' else None
    anchors={i:box for i,box in s['anchors']};reference=None;box=None;velocity=(0.,0.);misses=0;uncertain=[];boxes=[];confidences=[];corrected=[];lost=False
    for i,raw in enumerate(frames(s,cancel)):
        if cancel.is_set():raise Cancelled()
        if i>=count:break
        image=np.frombuffer(raw,np.uint8).reshape(h,w,3)
        if i==0 or i in anchors:
            if i in anchors:box=box_pixels(anchors[i],w,h);corrected.append(round(i/RATE,3))
            elif opt['mode']=='Click to track':box=box_pixels(s['roi'],w,h)
            elif detector:box=select_detection(detector.detect(image),w,h)
            else:box=visual_suggestion(image)
            reference=template_for(image,box);velocity=(0.,0.);misses=0;confidence=1.
        else:
            candidate,confidence=locate(matcher,image,reference,box,velocity,misses,opt['sensitivity'],cancel)
            # On repeated misses, use the detector to propose reacquisition candidates.
            # Accept only when appearance still matches the originally selected subject.
            if candidate is None and detector and misses>=1 and misses%3==1:
                proposals=[]
                for det_score,proposal in detector.detect(image):
                    if cancel.is_set():raise Cancelled()
                    x,y,bw,bh=proposal
                    patch=cv.resize(image[y:y+bh,x:x+bw],(reference.shape[1],reference.shape[0]))
                    if patch.size and float(patch.std(axis=(0,1)).max())>=8:
                        similarity=float(cv.matchTemplate(patch,reference,cv.TM_CCOEFF_NORMED)[0,0])
                        if math.isfinite(similarity):proposals.append((similarity,proposal))
                proposals.sort(reverse=True)
                if proposals and proposals[0][0]>=.87 and (len(proposals)==1 or proposals[0][0]-proposals[1][0]>.08):
                    confidence,candidate=proposals[0]
            if candidate is None:
                misses+=1;lost=lost or misses>=3;uncertain.append(round(i/RATE,3));velocity=(0.,0.)
            else:
                velocity=(candidate[0]-box[0],candidate[1]-box[1]);box=candidate;misses=0
        boxes.append(tuple(box));confidences.append(round(float(confidence),3))
        progress(min(78,int(78*(i+1)/count)))
    if not boxes or len(boxes)<max(1,math.floor(duration*RATE)-1):raise ValueError('Recording ended before the selected trim.')
    points,zoom,framing=camera_path(boxes,w,h,opt,duration)
    result={'key':cache_key(s),'points':points,'frames':len(boxes),'uncertain':sorted(set(uncertain+framing)),'lost':lost,'zoom':zoom,'duration':duration,'boxes':[list(b) for b in boxes],'confidence':confidences,'corrected':corrected,'backend':matcher.backend+(' / '+detector.backend if detector else ''),'selection':opt['mode']}
    raw=make_preview(s,points,zoom,len(boxes),cancel,progress) if preview else b''
    verify(s);progress(100);return result,raw

def make_preview(s,points,zoom,count,cancel,progress):
    cv,np=libraries();w,h=s['w'],s['h'];raw=bytearray()
    grid_x,grid_y=np.meshgrid(np.arange(PW,dtype=np.float32)+.5,np.arange(PH,dtype=np.float32)+.5)
    cw=min(w,h*9/16)/zoom;ch=min(h,w*16/9)/zoom
    for i,frame in enumerate(frames(s,cancel)):
        if i>=count:break
        if cancel.is_set():raise Cancelled()
        x,y=legacy.position(points,i/RATE)
        image=np.frombuffer(frame,np.uint8).reshape(h,w,3)
        mx=grid_x*(cw/PW)+(w-cw)*x/100-.5;my=grid_y*(ch/PH)+(h-ch)*y/100-.5
        raw.extend(cv.remap(image,mx,my,cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE).tobytes())
        if i%5==0:progress(78+int(21*(i+1)/count))
    if len(raw)!=count*PW*PH*3:raise ValueError('Preview decode length changed.')
    return bytes(raw)

def apply_config(cfg,result):
    if result['uncertain']:raise ValueError('Tracking needs review/corrections. No automatic crop applied.')
    points=result['points'];c=dict(cfg)
    c.update(zoom_on=True,zoom_start='0',zoom_end=str(result['duration']),zoom_factor=str(result['zoom']),zoom_x=str(points[0][1]),zoom_y=str(points[0][2]),zoom_x_end=str(points[-1][1]),zoom_y_end=str(points[-1][2]),focus_points=points[1:-1])
    return c

def prepare_batch(cfg,meta,options,cancel,progress=lambda _:None):
    opt=settings(options)
    if opt['mode'] not in ('AI model','SAM 2.1 + detector'):raise ValueError('Automatic batch tracking requires a compatible recognition model. Use normal batch export or review box tracking individually.')
    s=spec(cfg['source'],cfg['start'],cfg['end'],meta['width'],meta['height'],opt)
    result,_=analyze(s,cancel,progress,preview=False)
    return apply_config(cfg,result)
