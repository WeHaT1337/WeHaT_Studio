"""Build original soundtrack loops and CC0 photo/recorded laugh reactions.
Source files fetched only at packaging, with content verification; offline at use.
"""
import array,hashlib,io,json,math,random,subprocess,tempfile,urllib.request,wave
from pathlib import Path
from PIL import Image,ImageDraw,ImageFilter,ImageOps
SOURCES={
 "cat":("https://upload.wikimedia.org/wikipedia/commons/6/6a/Ehrenbach_cat_laughing.jpg","fdb6dcc933b96e81d957033eeed4429e008814f8","Gerda Arendt","https://commons.wikimedia.org/wiki/File:Ehrenbach_cat_laughing.jpg"),
 "laugh":("https://upload.wikimedia.org/wikipedia/commons/c/cb/Cartoon_Laugh.ogg","cea2e46a98020b391ad2499163d355bd67e698f2","JohnsonBrandEditing","https://commons.wikimedia.org/wiki/File:Cartoon_Laugh.ogg")}
RATE=32000
def fetch(key,folder):
    url,digest,_,_=SOURCES[key];p=Path(folder)/(key+(".jpg" if key=="cat" else ".ogg"))
    if not p.exists():
        req=urllib.request.Request(url,headers={"User-Agent":"WEHATStudio/1.5 (redistribution of verified CC0 assets; github.com/WeHaT1337/WeHaT_Studio)"})
        with urllib.request.urlopen(req,timeout=35) as f:
            data=f.read(4*1024*1024)
        if hashlib.sha1(data).hexdigest()!=digest:raise ValueError("Source asset checksum mismatch: "+key)
        p.write_bytes(data)
    if hashlib.sha1(p.read_bytes()).hexdigest()!=digest:raise ValueError("Cached source checksum mismatch: "+key)
    return p
def wavewrite(path,samples,rate=RATE,peak=.77):
    samples=list(samples);mx=max(1e-8,max(abs(v) for v in samples))
    out=array.array("h",(int(max(-1,min(1,v/mx*peak))*32767) for v in samples))
    import sys
    if sys.byteorder!="little":out.byteswap()
    with wave.open(str(path),"wb") as w:w.setparams((1,2,rate,0,"NONE","not compressed"));w.writeframes(out.tobytes())
def laughter(src,dest):
    pcm=subprocess.check_output(["ffmpeg","-v","error","-i",str(src),"-ac","1","-ar",str(RATE),"-f","s16le","pipe:1"],timeout=30)
    a=array.array("h");a.frombytes(pcm)
    import sys
    if sys.byteorder!="little":a.byteswap()
    # Find a strong section, preserving actual recorded laughter, not synthetic beeps.
    hop=RATE//10;n=int(.95*RATE);candidates=[]
    for i in range(0,len(a)-n,hop):
        seg=a[i:i+n];rms=math.sqrt(sum(v*v for v in seg)/n)
        candidates.append((rms,i))
    if not candidates or max(candidates)[0]<300:raise ValueError("Laugh recording silent")
    best=max(candidates)[1]
    second=max((r for r in candidates if abs(r[1]-best)>2*RATE),default=(0,best))[1]
    for name,i in (("br_laugh.wav",best),("br_giggle.wav",second)):
        seg=a[i:i+n];wavewrite(dest/name,(v*min(1,j/(RATE*.025),(n-1-j)/(RATE*.09)) for j,v in enumerate(seg)))
def cutout(src):
    im=Image.open(src).convert("RGB");w,h=im.size
    # Polygon annotated against the licensed original photograph. Keep face
    # and white chest, not the rectangular background.
    coords=[(.35,.52),(.395,.49),(.414,.405),(.443,.466),(.474,.454),(.492,.466),(.516,.483),(.535,.511),(.542,.544),(.528,.575),(.502,.604),(.473,.607),(.443,.591),(.414,.574),(.388,.554)]
    mask=Image.new("L",im.size);ImageDraw.Draw(mask).polygon([(round(x*w),round(y*h)) for x,y in coords],fill=255)
    mask=mask.filter(ImageFilter.GaussianBlur(1.3));im=im.convert("RGBA");im.putalpha(mask)
    head=im.crop(mask.getbbox()).rotate(-24,resample=Image.Resampling.BICUBIC,expand=True)
    return head.crop(head.getchannel("A").getbbox())
def sticker(src,kind,side):
    im=Image.new("RGBA",(512,512));d=ImageDraw.Draw(im)
    head=cutout(src);head.thumbnail((378,385),Image.Resampling.LANCZOS)
    # Photo + original pointing cartoon glove; strong white sticker outline.
    if kind=="cat_point":x,y=18,30
    else:x,y=(512-head.width)//2,(512-head.height)//2-10
    im.alpha_composite(head,(x,y))
    d=ImageDraw.Draw(im)
    if kind=="cat_point":
        # Point to the right (mirrored for the opposite side).
        pts=[(300,315),(342,291),(365,252),(388,248),(398,269),(377,298),(477,285),(493,294),(490,312),(402,336),(410,351),(399,367),(403,384),(385,402),(379,420),(338,421),(310,389),(290,367)]
        d.polygon(pts,fill=(255,231,197),outline=(35,27,34),width=8)
        d.line([(378,299),(365,330),(376,350)],fill=(119,75,63),width=7)
        d.line([(404,337),(378,342)],fill=(119,75,63),width=5)
    elif kind=="cat_laugh":
        for x,y in ((62,100),(390,124)):
            d.polygon([(x,y),(x-22,y-45),(x+8,y-28),(x+34,y-12)],fill=(255,226,65),outline=(36,28,40),width=5)
    elif kind=="cat_shock":
        for x,y in ((62,90),(400,90)):
            d.rounded_rectangle((x,y,x+21,y+78),radius=8,fill=(255,235,83),outline=(35,27,34),width=4)
            d.ellipse((x,y+90,x+21,y+111),fill=(255,235,83),outline=(35,27,34),width=4)
    else:
        # Self-roast variant: stylized blue tears and a small broken heart.
        for x,y in ((145,238),(218,253)):
            d.polygon([(x,y-15),(x-12,y+15),(x+13,y+15)],fill=(111,215,255),outline=(30,72,100))
            d.ellipse((x-12,y+7,x+13,y+31),fill=(111,215,255))
        d.polygon([(367,330),(341,304),(321,319),(324,350),(367,388),(410,350),(413,319),(393,304)],fill=(252,78,101),outline=(35,27,34),width=5)
        d.line([(367,329),(357,348),(377,358),(366,385)],fill=(35,27,34),width=5)
    alpha=im.getchannel("A");outline=alpha.filter(ImageFilter.MaxFilter(17))
    base=Image.new("RGBA",im.size,(255,255,255,0));base.putalpha(outline);base.alpha_composite(im)
    if side=="r":base=ImageOps.mirror(base)
    tight=base.crop(base.getchannel("A").getbbox());tight.thumbnail((490,490),Image.Resampling.LANCZOS)
    canvas=Image.new("RGBA",(512,512));canvas.alpha_composite(tight,((512-tight.width)//2,(512-tight.height)//2))
    return canvas
def music(path,variant):
    """Original eight-bar rhythm, plucked syncopation, bass, drums, turnaround.
    Designed as a low-level background bed, not a copy of an existing tune.
    """
    import numpy as np
    bpm=142 if variant=="bounce" else 126;beat=60/bpm
    n=round(32*beat*RATE);a=np.zeros(n,dtype=np.float32);rng=np.random.default_rng(132 if variant=="bounce" else 142)
    def add(t,v):
        i=round(t*RATE)
        if i>=n:return
        a[i:i+min(len(v),n-i)]+=v[:n-i]
    def env(t,d):return np.minimum(1,t/.008)*np.exp(-t/d)
    def note(midi,duration,kind,gain,at):
        t=np.arange(round(duration*RATE))/RATE;f=440*2**((midi-69)/12)
        if kind=="bass":v=np.sin(2*np.pi*f*t)+.26*np.sin(4*np.pi*f*t)
        else:v=np.sin(2*np.pi*f*t)+.35*np.sin(4*np.pi*f*t)*np.exp(-t*12)+.12*np.sin(6*np.pi*f*t)*np.exp(-t*18)
        add(at,v*env(t,.11 if kind=="pluck" else .20)*gain)
    roots=(48,48,53,55,48,48,51,55) if variant=="bounce" else (45,45,48,43,45,45,41,43)
    melody=(0,7,12,10,7,3,5,7) if variant=="mischief" else (0,7,12,7,9,7,4,2)
    for bar,root in enumerate(roots):
        for j in range(4):
            at=(bar*4+j)*beat
            if j in (0,2):
                t=np.arange(round(.16*RATE))/RATE;phase=2*np.pi*(44*t+80*(1-np.exp(-t*35))/35)
                add(at,.31*np.sin(phase)*np.exp(-t*26))
            if j in (1,3):
                t=np.arange(round(.12*RATE))/RATE
                noise=rng.uniform(-1,1,len(t));add(at,(noise*.15+.10*np.sin(2*np.pi*175*t))*np.exp(-t*35))
            for sub in (0,.5):
                t=np.arange(round(.045*RATE))/RATE;noise=rng.uniform(-1,1,len(t))
                add(at+sub*beat,.075*np.r_[0,np.diff(noise)]*np.exp(-t*100))
            note(root-12+(7 if j==3 else 0),beat*.8,"bass",.20,at+.08*beat)
            if (j+bar)%3!=1:
                note(root+12+melody[(2*j+bar)%8],.29,"pluck",.15,at+.52*beat)
            if j==3 and bar%2:
                note(root+12+melody[(bar+5)%8],.18,"pluck",.12,at+.82*beat)
    a*=np.minimum(1,np.minimum(np.arange(n)/(RATE*.008),(n-1-np.arange(n))/(RATE*.045)))
    wavewrite(path,a,peak=.72)
def install(root,cache):
    root,cache=Path(root),Path(cache);cache.mkdir(parents=True,exist_ok=True)
    (root/"sounds").mkdir(exist_ok=True);(root/"assets").mkdir(exist_ok=True)
    cat=fetch("cat",cache);laugh=fetch("laugh",cache)
    for kind in ("cat_point","cat_laugh","cat_shock","cat_sad"):
        for side in ("l","r"):sticker(cat,kind,side).save(root/"assets"/f"br_{kind}_{side}.png")
    laughter(laugh,root/"sounds")
    for variant in ("bounce","mischief"):music(root/"sounds"/f"br_{variant}.wav",variant)
    meta={"license":"CC0 1.0; original compositions and original graphic additions",
          "sources":{k:{"url":v[0],"sha1":v[1],"author":v[2],"license_page":v[3],"license":"CC0 1.0"} for k,v in SOURCES.items()},
          "changes":"Photo isolated, outlined and combined with original pointing/expressive artwork; recorded laugh excerpt trimmed and faded; original instrumental loops."}
    (root/"sounds"/"brainrot-credits.json").write_text(json.dumps(meta,indent=2),encoding="utf-8")
