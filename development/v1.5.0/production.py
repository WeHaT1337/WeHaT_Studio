"""Versioned editable clip plans and review-only batch rendering.
The draft renderer is deliberately a full-frame fit/crop fallback. It does not
replace the stable editor's subject tracking or certify a short as upload-ready.
"""
from __future__ import annotations
import copy
import json
import math
import os
import subprocess
import tempfile
import uuid
from pathlib import Path
from highlights import PROFILES, atomic_json, probe
from meme_audio import select_effects

SCHEMA=1
ASPECTS={"vertical":(1080,1920),"horizontal":(1920,1080),"square":(1080,1080)}
VISUALS=("none","shake","focus box","monochrome","fade")

def number(value, lower, upper):
    x=float(value)
    if not math.isfinite(x) or not lower<=x<=upper:
        raise ValueError(f"Value outside range: {value}")
    return x

def output_duration(plan):
    return sum((s["end"]-s["start"])/s["speed"]+s.get("freeze",0) for s in plan["segments"])

def validate(plan):
    if plan.get("schema")!=SCHEMA or plan.get("profile") not in PROFILES:
        raise ValueError("Invalid edit plan")
    if plan.get("aspect") not in ASPECTS:
        raise ValueError("Invalid aspect")
    duration=number(plan["source_duration"],.01,43200)
    if not isinstance(plan["source"],str) or not plan["source"]:
        raise ValueError("Missing source")
    if not 1<=len(plan["segments"])<=100:
        raise ValueError("Invalid segment count")
    for s in plan["segments"]:
        start=number(s["start"],0,duration)
        end=number(s["end"],0,duration)
        if end-start<.1:raise ValueError("Segment too short")
        number(s["speed"],.5,2)
        number(s.get("zoom",1),1,2.5)
        number(s.get("freeze",0),0,3)
        if s.get("visual","none") not in VISUALS:raise ValueError("Invalid visual effect")
        if s.get("fit","fit") not in ("fit","crop"):
            raise ValueError("Invalid framing")
    length=output_duration(plan)
    number(length,.1,180)
    for c in plan.get("captions",[]):
        a,b=number(c["start"],0,length),number(c["end"],0,length)
        if b<=a or not isinstance(c["text"],str) or len(c["text"])>160:
            raise ValueError("Invalid caption")
    for e in plan.get("effects",[]):
        number(e["start"],0,length)
        number(e["gain"],0,1.5)
        if not isinstance(e["sound"],str) or not e["sound"]:
            raise ValueError("Invalid sound")
    if len(plan.get("effects",[]))>8:raise ValueError("Too many timed effects")
    if plan.get("music"):
        m=Path(plan["music"])
        if not m.is_absolute() or not m.is_file() or m.suffix.lower() not in (".wav",".mp3",".ogg",".m4a",".flac",".aac"):raise ValueError("Choose local background music")
        number(plan.get("music_gain",.15),0,1)
    return plan

def candidate_plan(analysis,candidate,events=(),available=()):
    """Events must come from a classifier or a user, not motion peaks."""
    start,end=float(candidate["start"]),float(candidate["end"])
    profile=analysis["profile"]
    p={"schema":SCHEMA,"source":analysis["source"],"source_duration":analysis["duration"],
       "profile":profile,"aspect":"vertical","segments":[
           {"start":start,"end":end,"speed":1.0,"zoom":1.0,"fit":"fit","freeze":0}],
       "captions":[],"effects":[],"score":candidate["score"],
       "review_required":True,"framing":"full-frame draft; smart tracking pending"}
    relative=[{**e,"t":float(e["t"])-start} for e in events if start<=float(e["t"])<end]
    p["effects"]=select_effects(relative,available,profile,
        PROFILES[profile]["max_effects"],end-start)
    return validate(p)

class Timeline:
    """Undoable manual model. Timing-changing edits invalidate existing timed cues."""
    def __init__(self,plan):
        self.plan=validate(copy.deepcopy(plan));self.past=[];self.future=[]
    def change(self,fn,retime=False):
        before=copy.deepcopy(self.plan)
        proposed=copy.deepcopy(self.plan)
        fn(proposed)
        if retime and (proposed.get("captions") or proposed.get("effects")):
            # Explicitly flag for review instead of silently shifting cues.
            proposed["captions"]=[];proposed["effects"]=[]
            proposed["timed_cues_need_review"]=True
        self.plan=validate(proposed)
        self.past=(self.past+[before])[-100:];self.future=[]
    def split(self,i,source_t):
        def fn(p):
            s=p["segments"][i]
            t=number(source_t,s["start"]+.1,s["end"]-.1)
            p["segments"][i:i+1]=[{**s,"end":t,"freeze":0},{**s,"start":t}]
        self.change(fn)
    def merge(self,i):
        def fn(p):
            a,b=p["segments"][i:i+2]
            if abs(a["end"]-b["start"])>1e-6 or a.get("freeze",0) or any(
                a.get(k)!=b.get(k) for k in ("speed","zoom","fit","grayscale","visual")):
                raise ValueError("Only adjacent segments with matching settings can be merged")
            p["segments"][i:i+2]=[{**b,"start":a["start"]}]
        self.change(fn)
    def ramp(self,i,first,last,steps=4):
        first=number(first,.5,2);last=number(last,.5,2)
        if not 2<=steps<=12:raise ValueError("Choose 2–12 ramp steps")
        def fn(p):
            s=p["segments"][i];length=s["end"]-s["start"]
            if length/steps<.1:raise ValueError("Segment too short for ramp")
            p["segments"][i:i+1]=[{**s,"start":s["start"]+length*j/steps,"end":s["start"]+length*(j+1)/steps,"speed":first+(last-first)*j/(steps-1),"freeze":s.get("freeze",0) if j==steps-1 else 0} for j in range(steps)]
        self.change(fn,retime=True)
    def trim(self,i,start,end):
        self.change(lambda p:p["segments"][i].update(start=start,end=end),retime=True)
    def move(self,i,offset):
        def fn(p):
            j=i+offset
            if not 0<=j<len(p["segments"]):raise ValueError("Already at boundary")
            p["segments"][i],p["segments"][j]=p["segments"][j],p["segments"][i]
        self.change(fn,retime=True)
    def delete(self,i):
        self.change(lambda p:p["segments"].pop(i),retime=True)
    def replay(self,i):
        self.change(lambda p:p["segments"].insert(i+1,copy.deepcopy(p["segments"][i])),retime=True)
    def adjust(self,i,**settings):
        allowed={"speed","zoom","fit","grayscale","freeze","visual"}
        if not set(settings)<=allowed:raise ValueError("Unsupported edit")
        self.change(lambda p:p["segments"][i].update(settings),
                    retime=bool(set(settings)&{"speed","freeze"}))
    def undo(self):
        if self.past:
            self.future.append(self.plan);self.plan=self.past.pop()
    def redo(self):
        if self.future:
            self.past.append(self.plan);self.plan=self.future.pop()

def ass_time(t):
    x=round(t*100)
    return f"{x//360000}:{(x//6000)%60:02}:{(x//100)%60:02}.{x%100:02}"

def ass_text(value):
    # Prevent captions from injecting ASS override tags.
    return value.replace("\\","＼").replace("{","｛").replace("}","｝").replace("\r","").replace("\n",r"\N")

def write_ass(path,captions,w,h):
    header=f"""[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial,{max(24,int(w*.05))},&H00FFFFFF,&H000000FF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,3,1,8,30,30,{int(h*.12)},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    def styled(c):
        words=c["text"].split()
        active=c.get("active")
        if isinstance(active,int) and 0<=active<len(words):
            return " ".join((r"{\c&H0000FFFF&\fscx110\fscy110}"+ass_text(w)+r"{\r}") if i==active else ass_text(w) for i,w in enumerate(words))
        return ass_text(c["text"])
    lines=[f"Dialogue: 0,{ass_time(c['start'])},{ass_time(c['end'])},Default,,0,0,0,,{styled(c)}" for c in captions]
    Path(path).write_text(header+"\n".join(lines)+"\n",encoding="utf-8")

def run(cmd,cwd=None,cancel=lambda:False):
    with tempfile.TemporaryFile() as err:
        proc=subprocess.Popen(cmd,cwd=cwd,stdout=subprocess.DEVNULL,stderr=err)
        try:
            while proc.poll() is None:
                if cancel():
                    proc.terminate()
                    try:proc.wait(timeout=3)
                    except subprocess.TimeoutExpired:proc.kill();proc.wait()
                    raise InterruptedError("Render cancelled")
                try:proc.wait(timeout=.2)
                except subprocess.TimeoutExpired:pass
            if proc.returncode:
                err.seek(0)
                raise RuntimeError(err.read(6000).decode("utf-8","replace"))
        finally:
            if proc.poll() is None:proc.kill();proc.wait()

def render_draft(plan,destination,assets=None,ffmpeg="ffmpeg",ffprobe="ffprobe",
                 resolution=None,fps=30,cancel=lambda:False):
    validate(plan)
    if fps not in (30,60):raise ValueError("Unsupported frame rate")
    src=Path(plan["source"]).resolve()
    actual,has_audio=probe(src,ffprobe)
    if abs(actual-plan["source_duration"])>.2:raise ValueError("Source duration changed")
    target=Path(destination).resolve()
    if target.exists() or target==src:raise FileExistsError(str(target))
    target.parent.mkdir(parents=True,exist_ok=True)
    w,h=resolution or ASPECTS[plan["aspect"]]
    if (w%2 or h%2 or not 180<=w<=2160 or not 180<=h<=2160):
        raise ValueError("Invalid output size")
    # Keep temporary files on the destination volume; remove even on cancellation.
    with tempfile.TemporaryDirectory(prefix=".wehat-draft-",dir=target.parent) as tmp:
        tmp=Path(tmp)
        for i,s in enumerate(plan["segments"]):
            d=s["end"]-s["start"]
            speed=s["speed"];freeze=s.get("freeze",0)
            length=d/speed+freeze
            z=s.get("zoom",1)
            # Even crop dimensions, preserve all content when no zoom and fit selected.
            vf=f"setpts=(PTS-STARTPTS)/{speed},crop=trunc(iw/{z}/2)*2:trunc(ih/{z}/2)*2"
            if s.get("fit")=="crop":
                vf+=f",scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}"
            else:
                vf+=f",scale={w}:{h}:force_original_aspect_ratio=decrease:force_divisible_by=2,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2"
            if s.get("grayscale"):vf+=",hue=s=0"
            visual=s.get("visual","none")
            if visual=="shake":
                sw=int(w*1.04)//2*2;sh=int(h*1.04)//2*2
                vf+=f",scale={sw}:{sh},crop={w}:{h}:x='(in_w-out_w)/2+if(lt(t,0.6),(in_w-out_w)*0.4*sin(t*110),0)':y='(in_h-out_h)/2+if(lt(t,0.6),(in_h-out_h)*0.4*cos(t*90),0)'"
            elif visual=="focus box":
                vf+=",drawbox=x=iw*0.25:y=ih*0.35:w=iw*0.5:h=ih*0.3:color=red@0.9:t=5:enable='lt(t,1.5)'"
            elif visual=="monochrome":vf+=",hue=s=0"
            elif visual=="fade":
                fade=min(.2,(d/speed)/4)
                vf+=f",fade=t=in:st=0:d={fade},fade=t=out:st={d/speed-fade}:d={fade}"
            if freeze:vf+=f",tpad=stop_mode=clone:stop_duration={freeze}"
            vf+=f",setsar=1,fps={fps},format=yuv420p"
            cmd=[ffmpeg,"-nostdin","-v","error","-y","-ss",str(s["start"]),"-t",str(d),"-i",str(src)]
            if not has_audio:cmd+=["-f","lavfi","-i","anullsrc=r=48000:cl=stereo"]
            cmd+=["-map","0:v:0","-map","0:a:0" if has_audio else "1:a:0",
                  "-vf",vf,"-af",f"atempo={speed},apad","-t",str(length),
                  "-c:v","libx264","-preset","veryfast","-crf","20","-threads","2",
                  "-c:a","aac","-ar","48000","-ac","2",str(tmp/f"seg{i:03}.mp4")]
            run(cmd,cancel=cancel)
        (tmp/"concat.txt").write_text("".join(f"file seg{i:03}.mp4\n" for i in range(len(plan["segments"]))),encoding="ascii")
        run([ffmpeg,"-nostdin","-v","error","-y","-f","concat","-safe","1","-i","concat.txt","-c","copy","base.mp4"],tmp,cancel)
        cmd=[ffmpeg,"-nostdin","-v","error","-y","-i","base.mp4"]
        filters=[];ducks=[];labels=[]
        assets=assets or {}
        bed="[0:a]";first=1
        if plan.get("music"):
            cmd+=["-stream_loop","-1","-i",str(Path(plan["music"]).resolve())]
            filters.append(f"[1:a]aresample=48000,aformat=channel_layouts=stereo,volume={plan.get('music_gain',.15)},atrim=duration={output_duration(plan)}[music]")
            filters.append("[0:a][music]amix=inputs=2:duration=first:normalize=0[bed]")
            bed="[bed]";first=2
        for i,e in enumerate(plan.get("effects",[]),first):
            if e["sound"] not in assets:raise ValueError("Missing approved effect "+e["sound"])
            item=assets[e["sound"]]
            path=Path(item["path"]).resolve()
            effect_len=number(item["duration"],.1,5)
            cmd+=["-i",str(path)]
            delay=round(e["start"]*1000)
            filters.append(f"[{i}:a]aresample=48000,aformat=channel_layouts=stereo,volume={e['gain']},adelay={delay}:all=1[s{i}]")
            labels.append(f"[s{i}]")
            ducks.append(f"volume=.55:enable='between(t,{e['start']},{e['start']+effect_len})'")
        if labels:
            filters.append(bed+",".join(ducks)+"[game]")
            filters.append("[game]"+"".join(labels)+f"amix=inputs={len(labels)+1}:duration=first:normalize=0,alimiter=limit=.9[aout]")
            cmd+=["-filter_complex",";".join(filters),"-map","0:v:0","-map","[aout]"]
        elif plan.get("music"):
            filters.append(bed+"alimiter=limit=.9[aout]")
            cmd+=["-filter_complex",";".join(filters),"-map","0:v:0","-map","[aout]"]
        else:cmd+=["-map","0:v:0","-map","0:a:0"]
        if plan.get("captions"):
            write_ass(tmp/"captions.ass",plan["captions"],w,h)
            cmd+=["-vf","ass=captions.ass","-c:v","libx264","-preset","veryfast","-crf","20"]
        else:cmd+=["-c:v","copy"]
        cmd+=["-c:a","aac","-ar","48000","-ac","2","-movflags","+faststart",
              "-t",str(output_duration(plan)),"draft.mp4"]
        run(cmd,tmp,cancel)
        got,_=probe(tmp/"draft.mp4",ffprobe)
        if abs(got-output_duration(plan))>.25:raise RuntimeError("Draft duration mismatch")
        if target.exists():raise FileExistsError(str(target))
        if os.name=="nt":os.rename(tmp/"draft.mp4",target)
        else:os.link(tmp/"draft.mp4",target)
    return target

class BatchQueue:
    """Durable local review queue; no silent publishing or overwriting."""
    def __init__(self,path):
        self.path=Path(path)
        self.rows=json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else []
        changed=False
        for row in self.rows:
            if row["state"]=="rendering":
                row["state"]="approved";changed=True
        if changed:self.save()
    def save(self):atomic_json(self.path,self.rows)
    def add(self,plan):
        validate(plan)
        key=uuid.uuid4().hex
        self.rows.append({"id":key,"plan":copy.deepcopy(plan),"state":"review"})
        self.save();return key
    def get(self,key):return next(r for r in self.rows if r["id"]==key)
    def approve(self,key):
        row=self.get(key)
        if row["state"] not in ("review","failed"):raise ValueError("Not reviewable")
        row["state"]="approved";self.save()
    def render(self,key,directory,**kwargs):
        row=self.get(key)
        if row["state"]!="approved":raise ValueError("Review and approve first")
        out=Path(directory)/("WEHAT_draft_"+key+".mp4")
        row["state"]="rendering";self.save()
        try:
            result=render_draft(row["plan"],out,**kwargs)
        except InterruptedError:
            row["state"]="approved";self.save();raise
        except Exception as exc:
            row["state"]="failed";row["error"]=str(exc);self.save();raise
        row["state"]="done";row["output"]=str(result);self.save()
        return result
