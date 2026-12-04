"""Conservative adaptive identity guard for Beta 2. Not a trained re-ID network."""
import math
import tracking140 as tr

MAX_GAP=12
class Guard:
    def __init__(self,w,h,sensitivity):
        self.w=w;self.h=h;self.sensitivity=sensitivity
        self.reference=[];self.last=None;self.area=None;self.blocked=False
        self.recent=None;self.anchor=None;self.velocity=(0.,0.);self.misses=0;self.pending=None
        self.adapted=[];self.recovered=[];self.index=-1
    @staticmethod
    def smooth(hist):
        _,np=tr.libraries()
        # Hue is circular; soften the hard bins that punished minor lighting changes.
        h=hist.reshape(18,8).astype(np.float32)
        h=.65*h+.175*np.roll(h,1,axis=0)+.175*np.roll(h,-1,axis=0)
        return h/max(1e-8,float(h.sum()))
    @staticmethod
    def dist(a,b):
        cv,_=tr.libraries();return float(cv.compareHist(a,b,cv.HISTCMP_BHATTACHARYYA))
    @staticmethod
    def center(box):
        x,y,w,h=box;return x+w/2,y+h/2
    def reject(self,reason):
        self.misses+=1;self.pending=None
        return None,reason
    def accept(self,image,mask,manual=False,cut=False):
        # Import lazily to avoid a circular import when sam140 selects this guard.
        from sam140 import describe,overlap
        cv,np=tr.libraries();self.index+=1
        if cut:self.blocked=True
        d=describe(image,mask)
        if d is None:return self.reject('empty or implausible mask')
        box,area,hist=d;hist=self.smooth(hist)
        if manual:
            self.anchor=hist.copy();self.recent=hist.copy();self.reference=[hist.copy()]
            self.last=box;self.area=area;self.blocked=False;self.misses=0;self.pending=None;self.velocity=(0.,0.)
            return box,''
        if self.blocked:return self.reject('scene change: select subject again')
        if self.anchor is None:return self.reject('missing reference')
        anchor=self.dist(self.anchor,hist);recent=self.dist(self.recent,hist)
        gallery=min(self.dist(ref,hist) for ref in self.reference)
        limit=.40+self.sensitivity*.002
        ratio=area/max(1,self.area)
        if not .25<=ratio<=4:return self.reject('mask area changed abruptly')
        x,y=self.center(box);xx,yy=self.center(self.last)
        distance=math.hypot(x-xx,y-yy);predicted=math.hypot(x-xx-self.velocity[0],y-yy-self.velocity[1])
        size=max(self.last[2:]);iou=overlap(box,self.last)
        continuous=iou>=.22 or predicted<=max(5,size*.30)
        if distance>max(self.w,self.h)*.22 and iou<.02:return self.reject('unexpected subject jump')
        if self.misses:
            # Do not silently accept the first reappearance, or continue indefinitely from stale memory.
            if self.misses>MAX_GAP:return self.reject('subject lost: select correction frame')
            if anchor>min(.43,limit) or gallery>.38 or distance>max(size*.85,10):
                return self.reject('reacquisition identity uncertain')
            if self.pending is None:
                self.pending=(box,hist.copy());self.misses+=1
                return None,'reacquisition awaiting confirmation'
            old,oldhist=self.pending;px,py=self.center(old)
            if (overlap(old,box)<.22 and math.hypot(x-px,y-py)>max(6,size*.30)) or self.dist(oldhist,hist)>.22:
                return self.reject('reacquisition identity uncertain')
            self.recovered.append(self.index)
        else:
            trusted=anchor<=limit and gallery<=limit
            adaptive=continuous and recent<=.32 and anchor<=min(.67,limit+.12) and gallery<=min(.55,limit+.05)
            if not (trusted or adaptive):return self.reject('appearance changed')
            if not trusted:self.adapted.append(self.index)
        # Preserve the immutable initial reference. Only adapt with strong continuity and anchor agreement.
        if continuous and anchor<=.48 and recent<=.32:
            self.recent=(.85*self.recent+.15*hist).astype(np.float32)
            if gallery>.10 and anchor<=.40:
                self.reference.append(hist.copy())
                if len(self.reference)>8:self.reference=self.reference[:1]+self.reference[-7:]
        elif anchor<=.32:self.recent=hist.copy()
        self.velocity=(.65*self.velocity[0]+.35*(x-xx),.65*self.velocity[1]+.35*(y-yy)) if not self.misses else (0.,0.)
        self.last=box;self.area=area;self.misses=0;self.pending=None
        return box,''
