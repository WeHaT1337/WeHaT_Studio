"""Original short-form effects, generated at packaging time; no external samples."""
import math,random,wave,array,sys,json,hashlib
from pathlib import Path
RATE=48000
ASSETS={"Creator deep boom":"creator_deep_boom.wav","Creator tension rise":"creator_rise.wav",
        "Creator payoff impact":"creator_payoff.wav","Creator victory sting":"creator_victory.wav",
        "Creator comedy drop":"creator_comedy_drop.wav","Creator record stop":"creator_record_stop.wav"}
def generate(name):
    kind=ASSETS[name];duration=1.5 if kind=="creator_rise.wav" else 1.05 if kind in ("creator_payoff.wav","creator_victory.wav") else .68
    n=int(duration*RATE);rng=random.Random(137);out=[];low=0.;phase=0.;tau=math.tau
    for i in range(n):
        t=i/RATE;p=t/duration;noise=rng.uniform(-1,1);low=.92*low+.08*noise
        if kind=="creator_rise.wav":
            phase+=tau*(110+650*p*p)/RATE
            v=(.30*math.sin(phase)+.42*(noise-low)+.13*math.sin(phase*1.5))*p**2.5
        elif kind in ("creator_deep_boom.wav","creator_payoff.wav"):
            phase+=tau*(42+85*math.exp(-t*18))/RATE
            v=.67*math.sin(phase)*math.exp(-t*5.7)+.20*math.sin(2*phase)*math.exp(-t*11)+.24*low*math.exp(-t*9)+.16*(noise-low)*math.exp(-t*42)
            if kind=="creator_payoff.wav":
                v+=.14*sum(math.sin(tau*f*t) for f in (330,440,554))*math.exp(-t*4)*min(1,t/.028)
        elif kind=="creator_victory.wav":
            v=0
            for j,f in enumerate((392,494,587,784)):
                x=t-j*.12
                if x>=0:v+=.22*(math.sin(tau*f*x)+.22*math.sin(tau*2*f*x))*math.exp(-x*5)*min(1,x/.012)
        elif kind=="creator_comedy_drop.wav":
            phase+=tau*(240+550*math.exp(-t*8))/RATE
            v=(.7*math.sin(phase)+.18*math.sin(2*phase))*math.exp(-t*5)
        else:
            phase+=tau*(100+1150*(1-p)**3)/RATE
            v=(.42*math.sin(phase)+.44*(noise-low))*math.exp(-t*4)*(.6+.4*math.sin(tau*24*t)**2)
        fade=min(1,i/120,(n-1-i)/480)
        out.append(math.tanh(v*1.25)*fade)
    peak=max(abs(x) for x in out) or 1
    a=array.array("h",(round(x/peak*26000) for x in out))
    if sys.byteorder!="little":a.byteswap()
    return a.tobytes(),duration
def install(root):
    root=Path(root);root.mkdir(exist_ok=True,parents=True);meta={}
    for name,file in ASSETS.items():
        pcm,duration=generate(name)
        with wave.open(str(root/file),"wb") as w:w.setparams((1,2,RATE,0,"NONE","not compressed"));w.writeframes(pcm)
        meta[name]={"file":file,"source":"Original deterministic synthesis for Studio; no third-party samples","sha256":hashlib.sha256((root/file).read_bytes()).hexdigest(),"duration":duration}
    (root/"creator-effects.json").write_text(json.dumps(meta,indent=2),encoding="utf-8")
