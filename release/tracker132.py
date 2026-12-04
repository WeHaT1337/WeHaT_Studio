"""Small, dependency-free experimental local tracking foundation."""
import hashlib, json, math, os, subprocess, tempfile, time, zipfile
from pathlib import Path
from shorts_engine import executable

VERSION=1
RATE=5
PW,PH=108,192
MAX_SECONDS=60
DEFAULT={'smoothing':65,'sensitivity':60,'zoom':1.0,'cache':True}
MAX_CACHE=96*1024*1024

class Cancelled(Exception):pass

def settings(value):
    out=DEFAULT.copy()
    if not isinstance(value,dict):return out
    for k,lo,hi in [('smoothing',0,95),('sensitivity',0,100),('zoom',1,2.5)]:
        try:
            v=float(value.get(k,out[k]))
            if math.isfinite(v):out[k]=max(lo,min(hi,v))
        except (ValueError,TypeError):pass
    out['cache']=bool(value.get('cache',True));return out

def spec(path,start,end,width,height,options,roi=None):
    p=Path(path).resolve();s=p.stat()
    if not p.is_file():raise ValueError('Load a valid video first.')
    a,b=float(start),float(end)
    if not math.isfinite(a+b) or a<0 or not .25<=b-a<=MAX_SECONDS:raise ValueError('Select a trim between 0.25 and 60 seconds for experimental tracking.')
    scale=min(360/width,240/height)
    w=max(2,round(width*scale/2)*2);h=max(2,round(height*scale/2)*2)
    if min(w,h)<24:raise ValueError('Video aspect ratio is unsupported for tracking.')
    return dict(version=VERSION,path=str(p),size=s.st_size,mtime=s.st_mtime_ns,start=a,end=b,w=w,h=h,options=settings(options),roi=roi)

def cache_key(s):
    return hashlib.sha256(json.dumps(s,sort_keys=True,separators=(',',':')).encode()).hexdigest()

def verify_source(s):
    stat=Path(s['path']).stat()
    if (stat.st_size,stat.st_mtime_ns)!=(s['size'],s['mtime']):raise ValueError('Recording changed during analysis. Select it again.')

def atomic_json(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,name=tempfile.mkstemp(prefix='.tracking-',dir=path.parent)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:json.dump(data,f,ensure_ascii=False);f.flush();os.fsync(f.fileno())
        os.replace(name,path)
    finally:Path(name).unlink(missing_ok=True)

def cache_files(root):
    return [p for p in root.glob('*.trackzip') if p.is_file() and not p.is_symlink() and len(p.stem)==64 and all(c in '0123456789abcdef' for c in p.stem)]

def clean_cache(root,limit=MAX_CACHE):
    files=sorted(cache_files(root),key=lambda p:p.stat().st_mtime,reverse=True);total=0
    for i,p in enumerate(files):
        total+=p.stat().st_size
        if total>limit or i>=12:
            try:p.unlink()
            except OSError:pass

def load_cache(root,s):
    p=root/(cache_key(s)+'.trackzip')
    try:
        with zipfile.ZipFile(p) as z:
            if z.getinfo('result.json').file_size>100000 or z.getinfo('preview.rgb').file_size>RATE*MAX_SECONDS*PW*PH*3: return None
            result=json.loads(z.read('result.json'));raw=z.read('preview.rgb')
        n=result['frames']
        if result['key']!=cache_key(s) or not 1<=n<=RATE*MAX_SECONDS or len(raw)!=n*PW*PH*3:return None
        os.utime(p,None)
        return result,raw
    except (OSError,ValueError,KeyError,TypeError,zipfile.BadZipFile):return None

def save_cache(root,s,result,raw):
    root.mkdir(parents=True,exist_ok=True)
    fd,name=tempfile.mkstemp(prefix='.tracking-',dir=root);os.close(fd);p=Path(name)
    try:
        with zipfile.ZipFile(p,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=3) as z:
            z.writestr('result.json',json.dumps(result));z.writestr('preview.rgb',raw)
        os.replace(p,root/(cache_key(s)+'.trackzip'));clean_cache(root)
    finally:p.unlink(missing_ok=True)

def frames(s,cancel,first=False):
    """Read bounded RGB frames. Poll cancellation even if FFmpeg stalls."""
    import queue,threading
    w,h=s['w'],s['h'];size=w*h*3
    cmd=[executable('ffmpeg'),'-hide_banner','-loglevel','error','-nostdin','-threads','2','-ss',str(s['start']),'-i',s['path'],'-an','-sn','-dn','-t',str(s['end']-s['start']),'-vf',f'scale={w}:{h},fps={RATE}','-pix_fmt','rgb24','-threads','1','-f','rawvideo']
    if first:cmd+=['-frames:v','1']
    cmd+=['-'];kw={'creationflags':subprocess.CREATE_NO_WINDOW} if os.name=='nt' else {}
    p=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,**kw);q=queue.Queue(maxsize=3)
    def reader():
        try:
            while not cancel.is_set():
                b=p.stdout.read(size)
                if len(b)!=size:break
                while not cancel.is_set() and p.poll() is None:
                    try:q.put(b,timeout=.1);break
                    except queue.Full:pass
                else:
                    # FFmpeg may exit before its last buffered frame is consumed.
                    while not cancel.is_set():
                        try:q.put(b,timeout=.1);break
                        except queue.Full:pass
        except (OSError,ValueError):pass
        finally:
            while not cancel.is_set():
                try:q.put(None,timeout=.1);break
                except queue.Full:pass
    t=threading.Thread(target=reader,daemon=True);t.start();last=time.monotonic()
    try:
        while True:
            if cancel.is_set():raise Cancelled()
            try:b=q.get(timeout=.1)
            except queue.Empty:
                if time.monotonic()-last>30:raise RuntimeError('Video decoding timed out.')
                continue
            if b is None:break
            last=time.monotonic();yield b
        if p.wait(timeout=5):raise RuntimeError('FFmpeg could not decode the selected clip.')
    finally:
        if p.poll() is None:p.kill()
        p.wait()
        # A first-frame consumer may abandon the generator early.
        if not t.is_alive():p.stdout.close()
        else:
            cancel_reader=cancel
            # drain pending frames to let the reader exit, without cancelling the caller.
            deadline=time.monotonic()+1
            while t.is_alive() and time.monotonic()<deadline:
                try:q.get(timeout=.05)
                except queue.Empty:pass
            t.join(.2)
            if not t.is_alive():p.stdout.close()

def initial_frame(s,cancel):
    g=frames(s,cancel,True)
    try:return next(g)
    except StopIteration:raise ValueError('No video frame decoded.')
    finally:g.close()

def crop_position(x,y,w,h,zoom):
    cw=min(w,h*9/16)/zoom;ch=min(h,w*16/9)/zoom
    return (100*max(0,min(w-cw,x-cw/2))/max(1e-9,w-cw),100*max(0,min(h-ch,y-ch/2))/max(1e-9,h-ch))

def patch(frame,w,cx,cy,rx,ry):
    # Sparse RGB grid reduces work while retaining colour information.
    out=[]
    for j in range(7):
        y=cy+round((j-3)*ry/3)
        for i in range(7):
            x=cx+round((i-3)*rx/3);idx=(y*w+x)*3;out.extend(frame[idx:idx+3])
    return out

def score(a,b):return sum(abs(x-y) for x,y in zip(a,b))/len(a)

def match(frame,w,h,cx,cy,rx,ry,template,sensitivity,cancel):
    radius=round(14+sensitivity*.38);step=4
    lo=max(rx,cx-radius);hi=min(w-1-rx,cx+radius);top=max(ry,cy-radius);bottom=min(h-1-ry,cy+radius)
    candidates=[];seen=set()
    def evaluate(x,y):
        if (x,y) in seen:return
        seen.add((x,y));v=score(template,patch(frame,w,x,y,rx,ry));candidates.append((v,x,y))
    # Align the wide grid to the previous center, not the clipped search bounds.
    # A dense local search protects high-frequency textures from coarse-grid aliasing.
    for y in range(cy-radius//step*step,cy+radius+1,step):
        if cancel.is_set():raise Cancelled()
        if not top<=y<=bottom:continue
        for x in range(cx-radius//step*step,cx+radius+1,step):
            if lo<=x<=hi:evaluate(x,y)
    for y in range(max(top,cy-8),min(bottom,cy+8)+1):
        if cancel.is_set():raise Cancelled()
        for x in range(max(lo,cx-8),min(hi,cx+8)+1):evaluate(x,y)
    if not candidates:return cx,cy,False,255.
    # Refine multiple strong, spatially distinct coarse matches rather than just one.
    seeds=[]
    for v,x,y in sorted(candidates):
        if all(abs(x-xx)>4 or abs(y-yy)>4 for _,xx,yy in seeds):seeds.append((v,x,y))
        if len(seeds)>=5:break
    for _,x,y in seeds:
        for yy in range(max(top,y-3),min(bottom,y+3)+1):
            if cancel.is_set():raise Cancelled()
            for xx in range(max(lo,x-3),min(hi,x+3)+1):evaluate(xx,yy)
    best=min(candidates)
    v,x,y=best
    alt=min((a for a,xx,yy in candidates if abs(xx-x)>max(6,rx) or abs(yy-y)>max(6,ry)),default=255.)
    good=v<=26+sensitivity*.12 and (alt-v>=2.0 or v<7)
    return x,y,good,v

def reduce_points(points,duration,max_middle=8):
    # Greedy maximum deviation reduction, keeping endpoints and at most eight middle points.
    if len(points)<2:points=[points[0],(duration,*points[0][1:])]
    else:points=list(points);points.append((duration,*points[-1][1:])) if points[-1][0]<duration-1e-6 else None
    keep={0,len(points)-1}
    while len(keep)<max_middle+2:
        best=(0,None)
        for left,right in zip(sorted(keep),sorted(keep)[1:]):
            a,x,y=points[left];b,xx,yy=points[right]
            for i in range(left+1,right):
                t,u,v=points[i];f=(t-a)/max(1e-9,b-a);err=math.hypot(u-x-(xx-x)*f,v-y-(yy-y)*f)
                if err>best[0]:best=(err,i)
        if best[1] is None or best[0]<.75:break
        keep.add(best[1])
    return [list(points[i]) for i in sorted(keep)]

def position(points,t):
    for (a,x,y),(b,xx,yy) in zip(points,points[1:]):
        if t<=b:
            f=max(0,min(1,(t-a)/max(1e-9,b-a)));return x+(xx-x)*f,y+(yy-y)*f
    return points[-1][1:]

def vertical(frame,w,h,x,y,zoom):
    cw=min(w,h*9/16)/zoom;ch=min(h,w*16/9)/zoom
    left=(w-cw)*x/100;top=(h-ch)*y/100
    xs=[min(w-1,int(left+(i+.5)*cw/PW))*3 for i in range(PW)]
    out=bytearray()
    for j in range(PH):
        off=min(h-1,int(top+(j+.5)*ch/PH))*w*3
        out.extend(b''.join(frame[off+i:off+i+3] for i in xs))
    return out

def analyze(s,cancel,progress):
    verify_source(s);w,h=s['w'],s['h'];duration=s['end']-s['start'];opt=s['options'];roi=s['roi']
    if not roi or len(roi)!=4:raise ValueError('Select a subject box first.')
    l,t,r,b=roi;rx=max(4,round((r-l)*w/2));ry=max(4,round((b-t)*h/2))
    if rx>=w/2 or ry>=h/2:raise ValueError('Select a smaller subject box.')
    cx=max(rx,min(w-1-rx,round((l+r)*w/2)));cy=max(ry,min(h-1-ry,round((t+b)*h/2)))
    sx,sy=float(cx),float(cy);points=[];images=[];uncertain=[];lost=False;misses=0;template=None
    alpha=1-opt['smoothing']/100*.85
    for i,frame in enumerate(frames(s,cancel)):
        if cancel.is_set():raise Cancelled()
        if i>=RATE*MAX_SECONDS:break
        if template is None:
            template=patch(frame,w,cx,cy,rx,ry)
            # Refuse a flat or featureless patch.
            if max(template)-min(template)<30 or sum(abs(template[j]-template[j+3]) for j in range(len(template)-3))/max(1,len(template)-3)<4:
                raise ValueError('The selected subject has too little visible detail. Choose a textured area.')
        elif not lost:
            x,y,good,err=match(frame,w,h,cx,cy,rx,ry,template,opt['sensitivity'],cancel)
            if good:cx,cy=x,y;misses=0
            else:
                misses+=1;uncertain.append(round(i/RATE,3))
                if misses>=3:lost=True
        else:uncertain.append(round(i/RATE,3))
        if not misses:sx+=(cx-sx)*alpha;sy+=(cy-sy)*alpha
        x,y=crop_position(sx,sy,w,h,opt['zoom']);points.append((i/RATE,x,y));images.append(frame)
        progress(min(78,int(78*(i+1)/max(1,math.ceil(duration*RATE)))))
    if not images:raise ValueError('No video frames decoded.')
    if len(images)<max(1,math.floor(duration*RATE)-1):raise ValueError('Recording ended before the selected trim.')
    points=reduce_points(points,duration)
    raw=bytearray()
    for i,frame in enumerate(images):
        if cancel.is_set():raise Cancelled()
        x,y=position(points,i/RATE);raw.extend(vertical(frame,w,h,x,y,opt['zoom']))
        if i%5==0:progress(78+int(21*(i+1)/len(images)))
    verify_source(s)
    result={'key':cache_key(s),'points':points,'frames':len(images),'uncertain':uncertain,'lost':lost,'zoom':opt['zoom'],'duration':duration}
    progress(100);return result,bytes(raw)
