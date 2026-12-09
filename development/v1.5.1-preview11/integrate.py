"""Apply the Preview 11 delta to the verified published Preview 10 package."""
from pathlib import Path
import shutil

MODULES = ("camera1511.py", "director1511.py")
OLD, NEW = "1.5.1-preview.10", "1.5.1-preview.11"


def apply(root):
    root = Path(root)
    for name in MODULES:
        shutil.copyfile(Path(__file__).parent / name, root / name)

    def replace(name, old, new):
        path = root / name
        source = path.read_text(encoding="utf-8")
        if source.count(old) != 1:
            raise ValueError(f"{name}: expected one integration point for {old[:80]!r}")
        path.write_text(source.replace(old, new), encoding="utf-8")

    # Automatic camera: when the health-bar camera fails (low health, ultrawide,
    # moving camera), seed Smart Tracking from the player's own bar.
    replace("creator150.py", """    if perspective:opt["profile"]=perspective
    if perspective=="MOBA / Top-down" and opt["mode"] in""", """    seeded=candidate.get("subject_seed") or {}
    if perspective=="MOBA / Top-down" and opt.get("model") and abs(float(seeded.get("time",-1))-float(cfg["start"]))>=.02:
        try:
            import camera1511
            seed=camera1511.bar_seed(cfg["source"],float(cfg["start"]),float(cfg["end"]),meta,engine.executable("ffmpeg"))
        except (ValueError,RuntimeError,OSError,ImportError,subprocess.SubprocessError):seed=None
        if seed:
            cfg=camera1511.shift_timeline(cfg,seed["time"]-float(cfg["start"]));candidate["subject_seed"]=seed
            if opt["mode"] in ("Automatic visual","Click to track"):
                opt["mode"]="SAM 2.1 (box)"
    if perspective:opt["profile"]=perspective
    if perspective=="MOBA / Top-down" and opt["mode"] in""")
    # Health-bar camera: when the strict every-frame bar check fails, follow the
    # player's own bar frame instead (70% observed, gaps held up to 4 s).
    replace("camera154.py", """        result=path_from_rows(rows[:cut],enemies[:cut],w,h,span,budget=41)""",
            """        try:result=path_from_rows(rows[:cut],enemies[:cut],w,h,span,budget=41)
        except ValueError:
            import camera1511;result=camera1511.bar_track_path(cfg["source"],a,a+span,w,h,enemies[:cut],span,ffmpeg,41)""")
    replace("camera154.py", """    else:result=path_from_rows(rows,enemies,w,h,b-a)""",
            """    else:
        try:result=path_from_rows(rows,enemies,w,h,b-a)
        except ValueError:
            import camera1511;result=camera1511.bar_track_path(cfg["source"],a,b,w,h,enemies,b-a,ffmpeg)""")
    # No speech-recognition captions on gameplay stories: in-game voice lines
    # came out as random words. Captions come only from the director.
    replace("creator150.py", """    if candidate.get("speech") and not c["captions"] and not candidate.get("hud_evidence") and not candidate.get("verified_counter_events"):""",
            """    if candidate.get("speech") and not c["captions"] and not candidate.get("story") and not candidate.get("hud_evidence") and not candidate.get("verified_counter_events"):""")
    # Shorts are loudness-normalized by default (also when exported from the editor).
    replace("creator150.py", "    c.update(STYLES[profile])", '    c.update(STYLES[profile])\n    c["audio_normalize"]="On"')
    # Brainrot density: with fewer than three confirmed beats, add hits on the
    # strongest action peaks (estimates, at least 1.5 s apart, max 4 sounds).
    replace("brainrot159.py", """    cfg["extra_sounds"] = json.dumps(sorted(rows))""", """    if len(times) < 3 and cfg.get("source"):
        try:
            values, rate = pacing158.motion(cfg["source"], start, start + clip, "ffmpeg", rate=4)
        except (subprocess.SubprocessError, OSError, ValueError):
            values, rate = [], 4
        for i in sorted(range(len(values)), key=lambda k: -values[k]):
            at = round((i + 1) / rate + .05, 3)
            if len(times) >= 4:
                break
            if not .4 <= at < clip - .4 or any(abs(at - x) < 1.5 for x in times):
                continue
            taken = set(used) | {row[1][5:] for row in rows if str(row[1]).startswith("file:")}
            options = editor158.assets158.rank(library, "sound", brief("surprise", 0), list(recent), 1.2, embedder)
            sound = next((a for _, a, _ in options if a["path"] not in taken), None)
            if not sound:
                break
            used.append(sound["path"])
            rows.append([at, "file:" + sound["path"], editor158.sfx_volume(sound)])
            times.append(at)
    cfg["extra_sounds"] = json.dumps(sorted(rows))""")
    # The reviewer accepts every planned beat as an on-time effect.
    replace("creator150.py", """                if e.get("precise") and 0<float(e["t"])-float(c["start"])<clip]""",
            """                if e.get("precise") and 0<float(e["t"])-float(c["start"])<clip]
            at+=[float(x)-float(c.get("timeline_shift") or 0) for x in (job["candidate"].get("edit_review") or {}).get("beats",[])]""")
    # Loudness normalization emits odd-sized audio frames; the AAC track then
    # holds 1-sample packets and seeking lands in the wrong place (heard as a
    # dropout). Regroup into 1024-sample frames with continuous timestamps.
    replace("shorts_engine.py", "if normalization or fade:filters.append(mixed+(normalization or 'anull')+fade+'[afinal]')",
            "if normalization or fade:filters.append(mixed+(normalization or 'anull')+fade+',asetnsamples=n=1024:p=0,asetpts=N/SR/TB[afinal]')")
    # Director model choice: Qwen3-VL 2B / 4B (current runtime) and Qwen3.5 4B
    # (separate transformers 5 runtime). Pinned revisions, remote code off.
    replace("semantic150.py", """        from transformers import AutoProcessor,Qwen3VLForConditionalGeneration
""", """        import transformers
        from transformers import AutoProcessor
        self.model_type=json.loads((p/"config.json").read_text(encoding="utf-8")).get("model_type","")
        model_class=(transformers.Qwen3VLForConditionalGeneration if self.model_type=="qwen3_vl"
                     else transformers.AutoModelForImageTextToText)
        dtype_key="dtype" if int(transformers.__version__.split(".")[0])>=5 else "torch_dtype"
""")
    replace("semantic150.py", """        self.model=Qwen3VLForConditionalGeneration.from_pretrained(str(p),local_files_only=True,
            trust_remote_code=False,use_safetensors=True,
            torch_dtype=torch.bfloat16 if self.device=="cuda" and torch.cuda.is_bf16_supported() else
                torch.float16 if self.device=="cuda" else torch.float32,
            attn_implementation="sdpa").to(self.device).eval()""", """        self.model=model_class.from_pretrained(str(p),local_files_only=True,
            trust_remote_code=False,use_safetensors=True,
            **{dtype_key:torch.bfloat16 if self.device=="cuda" and torch.cuda.is_bf16_supported() else
                torch.float16 if self.device=="cuda" else torch.float32},
            attn_implementation="sdpa").to(self.device).eval()""")
    replace("semantic150.py", """        inputs=self.processor.apply_chat_template(messages,tokenize=True,add_generation_prompt=True,
                return_dict=True,return_tensors="pt").to(self.device)""", """        # Qwen3.5 thinks aloud by default; the director needs the JSON answer only.
        extra={"enable_thinking":False} if getattr(self,"model_type","")=="qwen3_5" else {}
        inputs=self.processor.apply_chat_template(messages,tokenize=True,add_generation_prompt=True,
                return_dict=True,return_tensors="pt",**extra).to(self.device)""")
    replace("semantic150.py", """        return self.processor.batch_decode(trimmed,skip_special_tokens=True,
            clean_up_tokenization_spaces=False)[0]""", """        text=self.processor.batch_decode(trimmed,skip_special_tokens=True,
            clean_up_tokenization_spaces=False)[0]
        if "</think>" in text:text=text.rsplit("</think>",1)[1]
        return text.strip()""")
    replace("model_runtime150.py", "def configured():", """def configured():
    import director1511
    return director1511.apply_active(base_configured())

def base_configured():""")
    replace("model_runtime150.py", """    py=cfg["python"] if cfg else sys.executable
""", """    py=cfg["python"] if cfg else sys.executable
    import director1511
    # Run the analysis in the runtime that matches the chosen model folder.
    py=next((r["python"] for r in director1511.installed().values()
             if vision and Path(r["vision"]).resolve()==Path(vision).resolve()),py)
""")
    # Creator setup buttons open the director model picker.
    replace("creator150.py", """    def setup_models(device):
        if state["busy"]:return
""", """    def setup_models(device):
        if state["busy"]:return
        import director1511
        key=director1511.choose(top,device)
        if not key:return
        if key in director1511.installed() and (model_runtime150.base_configured() or {}).get("device")==device:
            start_worker(lambda c,e:director1511.setup(key,device,c,e),"setup");return
""")
    replace("creator150.py", """        start_worker(lambda c,e:model_runtime150.setup(device,c,e),"setup")""",
            """        start_worker(lambda c,e:director1511.setup(key,device,c,e),"setup")""")
    replace("creator150.py", """status.set("Creator AI installed. Analyze a recording to use the local models.")""",
            """status.set(f"Creator AI ready with {v.get('director','qwen3-vl-2b')}. Analyze a recording to use it.")""")
    for name in ("studio.py", "updater.py", "release_preflight.py", "changelog_ui.py",
                 "START_HERE.txt", "tracking_ui140.py", "ai_beta1.py"):
        path = root / name
        text = path.read_text(encoding="utf-8")
        if OLD not in text:
            raise ValueError(f"{name}: version string not found")
        path.write_text(text.replace(OLD, NEW), encoding="utf-8")
    for path in root.glob("*.py"):
        compile(path.read_bytes(), str(path), "exec")
