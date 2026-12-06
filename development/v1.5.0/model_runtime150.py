"""Opt-in managed creator AI runtime, isolated from the existing tracker.
The only network operations are explicit setup of dependencies and pinned
model repositories. Inference is offline and cancellable in a child process.
"""
from __future__ import annotations
import json,os,queue,shutil,subprocess,sys,tempfile,threading,time,uuid
from pathlib import Path
import highlights

ROOT=Path(os.environ.get("LOCALAPPDATA",str(Path.home()/".config")))/"WEHAT Studio 1.4"/"creator-ai"
MARKER=ROOT/"runtime.json"
VISION=("Qwen/Qwen3-VL-2B-Instruct","e2378df056d88153dc44616229fa371fcb87e236")
SPEECH=("Systran/faster-whisper-base","ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66")
TORCH="2.7.1"
TRANSFORMERS="4.57.6"
WHISPER="1.2.1"

def python_for(env):
    return Path(env)/("Scripts/python.exe" if os.name=="nt" else "bin/python")

def configured():
    try:
        data=json.loads(MARKER.read_text(encoding="utf-8"))
        name=data["environment"]
        if not isinstance(name,str) or not name.startswith("creator-") or Path(name).name!=name:return None
        env=(ROOT/name).resolve()
        if env.parent!=ROOT.resolve() or not (env/"pyvenv.cfg").is_file() or not python_for(env).is_file():return None
        v=env/"models"/"vision";s=env/"models"/"speech"
        if not (v/"config.json").is_file() or not any(v.glob("*.safetensors")) or not (s/"model.bin").is_file():return None
        return {"python":str(python_for(env)),"vision":str(v),"speech":str(s),"device":data["device"]}
    except (OSError,ValueError,TypeError,KeyError):return None

def download_models(dest):
    from huggingface_hub import snapshot_download
    p=Path(dest)
    for (repo,rev),name,allow in ((VISION,"vision",["*.json","*.safetensors","*.txt","*.md","*.model","*.jinja"]),
          (SPEECH,"speech",["*.json","model.bin","*.txt","*.md"])):
        print("Downloading verified-revision "+name,flush=True)
        snapshot_download(repo_id=repo,revision=rev,local_dir=str(p/name),allow_patterns=allow)
    if not any((p/"vision").glob("*.safetensors")) or not (p/"speech"/"model.bin").is_file():
        raise RuntimeError("Model snapshot incomplete")

def setup(device,cancel,progress=lambda *_:None):
    if device not in ("cuda","cpu"):raise ValueError("Invalid runtime")
    import ai_beta1,runtime_beta2
    if not (3,10)<=sys.version_info[:2]<=(3,12):raise RuntimeError("Use 64-bit Python 3.10–3.12 for managed AI setup.")
    ROOT.mkdir(parents=True,exist_ok=True)
    if shutil.disk_usage(ROOT).free<15*1024**3:raise OSError("Allow at least 15 GiB free disk space for creator AI setup.")
    with runtime_beta2.install_lock(ROOT,lambda *_:None):
        old=configured()
        if old and old["device"]==device:return old
        env=ROOT/("creator-"+uuid.uuid4().hex)
        runner=ai_beta1.Runner(cancel,lambda k,v:progress(str(v)[:180],0))
        safe_env=os.environ.copy()
        for k in ("PYTHONHOME","PYTHONPATH","PIP_INDEX_URL","PIP_EXTRA_INDEX_URL"):safe_env.pop(k,None)
        safe_env["PYTHONNOUSERSITE"]="1"
        try:
            progress("Creating isolated creator AI environment",0)
            runner.run([ai_beta1.base_python(),"-m","venv",env],safe_env)
            py=python_for(env)
            pip=[py,"-m","pip","--isolated","install","--no-cache-dir"]
            progress("Installing local PyTorch runtime",.1)
            runner.run(pip+[f"torch=={TORCH}","torchvision==0.22.1","--index-url",
                "https://download.pytorch.org/whl/"+("cu128" if device=="cuda" else "cpu")],safe_env)
            progress("Installing creator inference dependencies",.25)
            runner.run(pip+[f"transformers=={TRANSFORMERS}",f"faster-whisper=={WHISPER}","pillow<13","numpy<3"],safe_env)
            progress("Downloading pinned vision and speech models",.4)
            runner.run([py,Path(__file__).resolve(),"--download",env/"models"],safe_env)
            runner.run([py,"-c","import torch; from transformers import Qwen3VLForConditionalGeneration, AutoProcessor; from faster_whisper import WhisperModel; assert "+("torch.cuda.is_available()" if device=="cuda" else "True")],safe_env)
            if cancel.is_set():raise InterruptedError("Setup cancelled")
            highlights.atomic_json(MARKER,{"environment":env.name,"device":device,
                "vision_revision":VISION[1],"speech_revision":SPEECH[1]})
            progress("Creator AI configured",1)
            return configured()
        except BaseException:
            shutil.rmtree(env,ignore_errors=True)
            raise

def worker(request,output):
    import semantic150,retention150
    data=json.loads(Path(request).read_text(encoding="utf-8"))
    a=data["analysis"];ffmpeg=data["ffmpeg"];limit=data["limit"]
    if data["vision"] and a["candidates"]:
        print("Loading local visual model",flush=True)
        backend=semantic150.LocalVision(data["vision"],data["device"])
        try:
            a=semantic150.semantic_rank(a,backend,ffmpeg,limit,lambda i,n:print(f"Vision review {i}/{n}",flush=True))
            a=retention150.refine(a)
            a=semantic150.seed_candidates(a,backend,ffmpeg,lambda i,n:print(f"Camera seeds {i}/{n}",flush=True))
        finally:backend.close()
    if data["speech"]:
        for i,row in enumerate(a["candidates"]):
            print(f"Speech captions {i+1}/{len(a['candidates'])}",flush=True)
            try:row["speech"]=semantic150.transcribe_words(a["source"],row["start"],row["end"],data["speech"],ffmpeg)
            except Exception as exc:row["speech_error"]=str(exc)[:180]
    highlights.atomic_json(output,a)

def review(analysis,vision,speech,ffmpeg,count,progress,cancel):
    """Run model inference outside Studio; cancelling terminates its process.
    No internet access is requested by the worker or the inference adapters."""
    cfg=configured()
    py=cfg["python"] if cfg else sys.executable
    if os.name=="nt" and Path(py).name.lower()=="pythonw.exe":
        py=str(Path(py).with_name("python.exe"))
    device=cfg["device"] if cfg else "auto"
    with tempfile.TemporaryDirectory(prefix="wehat-creator-review-") as d:
        d=Path(d);inp=d/"request.json";out=d/"result.json"
        highlights.atomic_json(inp,{"analysis":analysis,"vision":vision,"speech":speech,"ffmpeg":ffmpeg,"limit":count,"device":device})
        env=os.environ.copy()
        for k in ("PYTHONHOME","PYTHONPATH"):env.pop(k,None)
        env.update(HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",HF_HUB_DISABLE_TELEMETRY="1",PYTHONUNBUFFERED="1",PYTHONNOUSERSITE="1")
        kw={"creationflags":subprocess.CREATE_NO_WINDOW} if os.name=="nt" else {}
        proc=subprocess.Popen([py,str(Path(__file__).resolve()),"--review",str(inp),str(out)],
            stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding="utf-8",errors="replace",env=env,**kw)
        mail=queue.Queue(maxsize=256);done=threading.Event()
        def read():
            try:
                for line in proc.stdout:
                    if done.is_set():break
                    try:mail.put(line.strip(),timeout=.1)
                    except queue.Full:pass
            finally:done.set()
        reader=threading.Thread(target=read,daemon=True);reader.start()
        last=[];start=time.monotonic()
        try:
            while proc.poll() is None or not done.is_set():
                if cancel():raise InterruptedError("AI analysis cancelled")
                if time.monotonic()-start>7200:raise RuntimeError("Local model review exceeded its two-hour limit")
                try:line=mail.get(timeout=.1)
                except queue.Empty:continue
                last=(last+[line])[-8:]
                if line:progress(line[:180],0)
            if proc.returncode or not out.is_file():
                raise RuntimeError("Local creator AI failed: "+" ".join(last)[-600:])
            return json.loads(out.read_text(encoding="utf-8"))
        finally:
            done.set()
            if proc.poll() is None:
                proc.terminate()
                try:proc.wait(timeout=5)
                except subprocess.TimeoutExpired:proc.kill();proc.wait()
            reader.join(timeout=2)
            proc.stdout.close()

if __name__=="__main__":
    if len(sys.argv)==3 and sys.argv[1]=="--download":download_models(sys.argv[2])
    elif len(sys.argv)==4 and sys.argv[1]=="--review":worker(sys.argv[2],sys.argv[3])
    else:raise SystemExit("Unknown creator AI operation")
